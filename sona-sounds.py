# sona-sounds.py: the desktop's sounds, from the sound pack chosen in Sona
# Manager's Sound category (Sound pack).
#
#   sona-sounds play EVENT...   play the first of these sounds the pack has
#   sona-sounds login           the log in sound
#   sona-sounds session         stays running while you are logged in: plays
#                               a sound when a USB device is plugged in or
#                               pulled out, and the log out sound when you log
#                               out, restart or shut down
#
# On December 25 "sona-sounds session" also says Sona's Christmas greeting,
# on every desktop (christmasStep).
#
# In MATE the power cable sounds, and the moo pack on April 1st, are done by
# "sona-sounds session" too. On the Sona desktop its settings program
# (sona-settings) does both, so they are left out here there.
#
# Event names are the standard Linux ones (desktop-login, device-added...).
# A pack that has no sound for an event falls back to the pack it is based
# on (Inherits= in its index.theme), and last of all to freedesktop.

import configparser
import json
import os
import random
import socket
import subprocess
import sys
import time

PLAYER = os.environ.get("SONA_SOUND_PLAYER", "paplay")
DCONF = os.environ.get("SONA_DCONF", "dconf")
EXTENSIONS = (".oga", ".ogg", ".wav")

LOGIN = ["desktop-login", "service-login", "system-bootup"]
# Yaru calls its log out sound desktop-logoff.
LOGOUT = ["desktop-logout", "desktop-logoff", "service-logout", "system-shutdown"]


# Where an account that has chosen nothing starts (the same as Sona's
# defaults in sona-desktop.nix).
STARTS_AS = {"theme-name": "oxygen", "event-sounds": "true"}


def onSonaDesktop():
	"""True on the Sona desktop (and in Sona Kids), False in MATE."""
	return os.environ.get("XDG_CURRENT_DESKTOP") == "Sona"


# Where the desktop keeps its sound settings: the Sona desktop in
# org.sona.desktop.sound, MATE in org.mate.sound (the same key names).
SOUND_PLACE = "/org/sona/desktop/sound" if onSonaDesktop() else "/org/mate/desktop/sound"


def setting(key):
	"""A value from the desktop's sound settings (SOUND_PLACE)."""
	try:
		out = subprocess.run(
			[DCONF, "read", f"{SOUND_PLACE}/{key}"],
			capture_output=True, text=True, timeout=5,
		).stdout.strip()
	except Exception:
		out = ""
	return out.strip("'") if out else STARTS_AS.get(key)


def soundDirs():
	home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
	dirs = [home] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
	seen = []
	for d in dirs:
		d = os.path.join(d, "sounds")
		if d not in seen and os.path.isdir(d):
			seen.append(d)
	return seen


def themeFolders(theme, dirs):
	"""The folders that hold a theme's sounds, and the themes it inherits."""
	folders, inherits = [], []
	for d in dirs:
		index = os.path.join(d, theme, "index.theme")
		if not os.path.isfile(index):
			continue
		parser = configparser.ConfigParser(interpolation=None, strict=False)
		try:
			parser.read(index, encoding="utf-8")
		except Exception:
			continue
		section = parser["Sound Theme"] if parser.has_section("Sound Theme") else {}
		subdirs = [s.strip() for s in section.get("Directories", "stereo").split(",") if s.strip()]
		folders += [os.path.join(d, theme, s) for s in subdirs]
		inherits += [s.strip() for s in section.get("Inherits", "").split(",") if s.strip()]
	return folders, inherits


def findSound(events):
	dirs = soundDirs()
	themes, done = [setting("theme-name") or "freedesktop"], set()
	while themes:
		theme = themes.pop(0)
		if theme in done:
			continue
		done.add(theme)
		folders, inherits = themeFolders(theme, dirs)
		for event in events:
			for folder in folders:
				for ext in EXTENSIONS:
					path = os.path.join(folder, event + ext)
					if os.path.exists(path):
						return path
		themes += inherits
		if not themes and "freedesktop" not in done:
			themes.append("freedesktop")
	return None


# April 1st: on that day every sound effect is a cow's moo instead (see
# sound-packs/april/SOURCES.txt). The date is read at every sound, so it
# ends by itself at midnight. SONA_MOO_DATE (month-day, "04-01") pretends
# another date, for tests.
APRIL_THEME = "sona-april"


def aprilMoo():
	"""On April 1st, one of the moos at random; any other day None."""
	day = os.environ.get("SONA_MOO_DATE") or time.strftime("%m-%d")
	if day != "04-01":
		return None
	for d in soundDirs():
		folder = os.path.join(d, APRIL_THEME, "moos")
		try:
			moos = sorted(f for f in os.listdir(folder) if f.endswith(EXTENSIONS))
		except OSError:
			continue
		if moos:
			return os.path.join(folder, random.choice(moos))
	return None


# Sona Manager's Sound category can switch these off one by one:
# {"login": false, "logout": false, "usb": false}
SWITCHES = os.path.expanduser("~/.config/sona/sounds.json")


# Off unless switched on.
OFF_BY_DEFAULT = {"windows", "captions"}
# Captions (Sona Manager, Sound: "Show a note on screen for Sona's
# sounds"), for deaf and hard of hearing people: what a sound means, as a
# short notice. Shown even while event sounds are off.
CAPTIONS = {
	"desktop-login": "You are logged in",
	"desktop-logout": "Logging out",
	"device-added": "A USB device was plugged in",
	"device-removed": "A USB device was pulled out",
	"power-plug": "The power cable is plugged in",
	"power-unplug": "The power cable was pulled out",
}
NOTIFY = os.environ.get("SONA_NOTIFY_SEND", "notify-send")
# Few packs have window open and close sounds, so the nearest ones they
# have stand in (XP: Restore and Minimize).
WINDOW_OPEN = ["window-new", "window-open", "window-unminimized", "window-maximized"]
WINDOW_CLOSE = ["window-close", "window-minimized"]


def enabled(kind):
	default = kind not in OFF_BY_DEFAULT
	try:
		import json
		with open(SWITCHES) as f:
			value = json.load(f).get(kind, default)
		return value is not False if default else value is True
	except Exception:
		return default


def caption(events):
	"""The caption for these sounds, when captions are on."""
	text = next((CAPTIONS[e] for e in events if e in CAPTIONS), None)
	if not text or not enabled("captions"):
		return
	try:
		subprocess.Popen([NOTIFY, "-a", "Sona", "-t", "4000", text],
			stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	except Exception:
		pass


def play(events, wait=True, limit=8):
	caption(events)
	if setting("event-sounds") == "false":
		return
	path = findSound(events)
	if not path:
		return
	path = aprilMoo() or path
	try:
		if wait:
			# Never hold anything up for long, even if the sound system is stuck.
			# The log in sound holds nothing up, so it gets longer: some packs'
			# log in sounds are over 8 seconds (Oxygen's is 13).
			subprocess.run([PLAYER, path], timeout=limit)
		else:
			subprocess.Popen([PLAYER, path])
	except Exception:
		pass


# April 1st for all of the desktop's sounds: programs play the sound pack
# MATE hands them (its sound pack setting), so on that day the setting is
# the moo pack, and the day after the person's own pack is put back. A
# pack the person picks themselves on April 1st is left alone. (Until
# December 18, 2026 Sona's own desktop swapped the pack only in what it
# handed to programs.)
APRIL_KEY = SOUND_PLACE + "/theme-name"


def aprilStateFile():
	state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
	return os.path.join(state, "sona", "april-sound-pack")


def aprilThemeThere():
	return any(os.path.isfile(os.path.join(d, APRIL_THEME, "index.theme")) for d in soundDirs())


def dconfRead():
	return subprocess.run([DCONF, "read", APRIL_KEY], capture_output=True, text=True,
		timeout=10).stdout.strip()


def dconfWrite(value):
	"""Sets the sound pack setting; None puts it back to where it starts."""
	cmd = [DCONF, "reset", APRIL_KEY] if value is None else [DCONF, "write", APRIL_KEY, value]
	subprocess.run(cmd, capture_output=True, timeout=10)


def aprilStep(read, write, today, state, there=None):
	"""One look at the date. read() gives the setting as dconf prints it
	("'oxygen'", or "" when the person never chose one); write(value) sets
	it, write(None) resets it. state is the file that remembers the
	person's own pack during the day. Returns "moo", "back" or None."""
	if there is None:
		there = aprilThemeThere()
	now = read()
	if today == "04-01":
		if os.path.exists(state) or now.strip("'") == APRIL_THEME or not there:
			return None
		os.makedirs(os.path.dirname(state), exist_ok=True)
		with open(state, "w") as f:
			f.write(now)
		write("'" + APRIL_THEME + "'")
		return "moo"
	if not os.path.exists(state):
		return None
	with open(state) as f:
		saved = f.read().strip()
	os.remove(state)
	if now.strip("'") != APRIL_THEME:
		return None
	write(saved or None)
	return "back"



# ----- December 25 -----
# On Christmas Day, by the computer's own clock, Sona says this once, in the
# screen reader's own voice (or speech-dispatcher's, if no screen reader takes
# it): about a minute after you log in or, if you were already logged in
# before the day began, once it is 8 in the morning, so nobody misses it at
# midnight. Once a year for each person: ~/.local/state/sona/christmas holds
# the year it was said. SONA_XMAS_DATE (month-day) and SONA_XMAS_HOUR pretend
# another day and hour, for tests (checks/christmas-test.py).
CHRISTMAS = "Ho ho ho! Merry Christmas from the Sona team!"
CHRISTMAS_FIRST_LOOK = 45	# seconds after login, after the screen reader's own start
CHRISTMAS_MORNING = 8		# the hour a session that went on through the night says it


def christmasStateFile():
	state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
	return os.path.join(state, "sona", "christmas")


def christmasDue(today, hour, year, startedToday, state):
	"""Whether to say it now. today is month-day, startedToday whether this
	session began today, state the file with the year it was last said."""
	if today != "12-25":
		return False
	if not startedToday and hour < CHRISTMAS_MORNING:
		return False
	try:
		with open(state) as f:
			if f.read().strip() == str(year):
				return False
	except OSError:
		pass
	return True


def toReader(text):
	"""Hands the text to the screen reader, which says it in its own voice
	(Linda's agentSpeech add-on, as sona-notify does). False if none took it."""
	folder = os.environ.get("XDG_RUNTIME_DIR")
	if not folder:
		return False
	request = json.dumps({"kind": "alert", "text": text, "source": "Sona",
		"pids": []}).encode() + b"\n"
	try:
		with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
			s.settimeout(1.0)
			s.connect(os.path.join(folder, "sona-agent-speech.sock"))
			s.sendall(request)
			return s.recv(16) == b"ok\n"
	except OSError:
		return False


def christmasStep(started, state=None):
	"""One look at the clock; started is when this session began (time.time()).
	Says the greeting and returns True when it is due."""
	state = state or christmasStateFile()
	now = time.localtime()
	today = os.environ.get("SONA_XMAS_DATE") or time.strftime("%m-%d", now)
	hour = int(os.environ.get("SONA_XMAS_HOUR") or now.tm_hour)
	startedToday = time.strftime("%Y-%m-%d", time.localtime(started)) == time.strftime("%Y-%m-%d", now)
	if not christmasDue(today, hour, now.tm_year, startedToday, state):
		return False
	# Noted first, so it is never said twice, even if speaking fails.
	os.makedirs(os.path.dirname(state), exist_ok=True)
	with open(state, "w") as f:
		f.write(f"{now.tm_year}\n")
	if not toReader(CHRISTMAS):
		subprocess.run(["spd-say", "-P", "important", "--", CHRISTMAS], capture_output=True,
			timeout=15)
	return True


def session():
	from gi.repository import Gio, GLib

	loop = GLib.MainLoop()

	def startAprilAndPower():
		# ----- April 1st -----
		# The moo pack is the sound pack for the day, and the person's own comes
		# back the next day (aprilStep). Looked at now and every minute.
		def aprilNow():
			try:
				aprilStep(dconfRead, dconfWrite, time.strftime("%m-%d"), aprilStateFile())
			except Exception as e:
				print(f"sona-sounds: April sounds: {e}", file=sys.stderr)
			return True
		aprilNow()
		GLib.timeout_add_seconds(60, aprilNow)

		# ----- The power cable -----
		# A sound when it is plugged in or pulled out (UPower's OnBattery).
		power = {"on_battery": None}

		def powerChanged(*_):
			try:
				got = system.call_sync("org.freedesktop.UPower", "/org/freedesktop/UPower",
					"org.freedesktop.DBus.Properties", "Get",
					GLib.Variant("(ss)", ("org.freedesktop.UPower", "OnBattery")),
					None, Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
			except Exception:
				return
			if power["on_battery"] is not None and got != power["on_battery"]:
				play(["power-unplug" if got else "power-plug"], wait=False)
			power["on_battery"] = got

		try:
			system = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
			system.signal_subscribe("org.freedesktop.UPower", "org.freedesktop.DBus.Properties",
				"PropertiesChanged", "/org/freedesktop/UPower", None,
				Gio.DBusSignalFlags.NONE, powerChanged)
			powerChanged()
		except Exception as e:
			print(f"sona-sounds: no power cable sounds: {e}", file=sys.stderr)


	# On the Sona desktop sona-settings does these two itself.
	if not onSonaDesktop():
		startAprilAndPower()

	# ----- December 25 -----
	# Sona's Christmas greeting (christmasStep): a first look soon after login,
	# then one a minute.
	started = time.time()

	def christmasNow():
		try:
			christmasStep(started)
		except Exception as e:
			print(f"sona-sounds: Christmas greeting: {e}", file=sys.stderr)
		return True

	def christmasFirst():
		christmasNow()
		GLib.timeout_add_seconds(60, christmasNow)
		return False
	GLib.timeout_add_seconds(CHRISTMAS_FIRST_LOOK, christmasFirst)

	# ----- USB devices -----
	# One sound per device, not one per part of it, and not a burst of them
	# when a hub with several devices on it comes or goes.
	try:
		import pyudev

		monitor = pyudev.Monitor.from_netlink(pyudev.Context())
		monitor.filter_by(subsystem="usb", device_type="usb_device")
		monitor.start()
		last = [0.0]

		def onUdev(_fd, _cond):
			device = monitor.poll(timeout=0)
			while device is not None:
				if (device.action in ("add", "remove") and time.monotonic() - last[0] > 1.0
						and enabled("usb")):
					last[0] = time.monotonic()
					play(["device-added"] if device.action == "add" else ["device-removed"], wait=False)
				device = monitor.poll(timeout=0)
			return True

		GLib.io_add_watch(monitor.fileno(), GLib.IO_IN, onUdev)
	except Exception as e:
		print(f"sona-sounds: no USB sounds: {e}", file=sys.stderr)

	# ----- Windows opening and closing (like i38) -----
	# Watches the desktop's list of windows; a window that joins it plays the
	# open sound, one that leaves it the close sound. Only ordinary windows
	# and dialogs count, not menus or tooltips.
	try:
		from Xlib import X, display as xdisplay

		dpy = xdisplay.Display()
		root = dpy.screen().root
		root.change_attributes(event_mask=X.PropertyChangeMask)
		clientList = dpy.intern_atom("_NET_CLIENT_LIST")
		wmType = dpy.intern_atom("_NET_WM_WINDOW_TYPE")
		kinds = {dpy.intern_atom("_NET_WM_WINDOW_TYPE_NORMAL"),
				 dpy.intern_atom("_NET_WM_WINDOW_TYPE_DIALOG")}

		def windows():
			prop = root.get_full_property(clientList, X.AnyPropertyType)
			return set(prop.value) if prop else set()

		def counts(wid):
			try:
				prop = dpy.create_resource_object("window", wid).get_full_property(
					wmType, X.AnyPropertyType)
			except Exception:
				return False
			return not prop or bool(set(prop.value) & kinds)

		known = [windows()]
		lastSound = [0.0]

		def onX(_fd, _cond):
			changed = False
			while dpy.pending_events():
				event = dpy.next_event()
				if event.type == X.PropertyNotify and event.atom == clientList:
					changed = True
			if changed:
				now = windows()
				opened = [w for w in now - known[0] if counts(w)]
				closed = known[0] - now
				known[0] = now
				if (opened or closed) and enabled("windows") and time.monotonic() - lastSound[0] > 0.3:
					lastSound[0] = time.monotonic()
					play(WINDOW_OPEN if opened else WINDOW_CLOSE, wait=False)
			return True

		dpy.flush()
		GLib.io_add_watch(dpy.fileno(), GLib.IO_IN, onX)
	except Exception as e:
		print(f"sona-sounds: no window sounds: {e}", file=sys.stderr)

	# ----- Log out, restart and shut down -----
	# Signed up with the session (sona-session) as a program that wants to
	# know when the session ends. The session asks such programs before
	# anything is stopped, so the sound plays while the sound system still
	# works, and the session waits for it to finish.
	try:
		bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

		def call(path, interface, method, args):
			return bus.call_sync(
				"org.gnome.SessionManager", path, interface, method, args,
				None, Gio.DBusCallFlags.NONE, -1, None,
			)

		def register(startupId):
			return call(
				"/org/gnome/SessionManager", "org.gnome.SessionManager", "RegisterClient",
				GLib.Variant("(ss)", ("sona-sounds", startupId)),
			).unpack()[0]

		# The session gives a program it starts an ID to sign up with. Started
		# some other way, the ID may be another program's, so sign up without one.
		try:
			client = register(os.environ.get("DESKTOP_AUTOSTART_ID", ""))
		except GLib.Error:
			client = register("")
		private = "org.gnome.SessionManager.ClientPrivate"

		def answer():
			call(client, private, "EndSessionResponse", GLib.Variant("(bs)", (True, "")))

		def onSignal(_bus, _sender, _path, _interface, signal, _params):
			if signal == "QueryEndSession":
				answer()
			elif signal == "EndSession":
				if enabled("logout"):
					play(LOGOUT)
				answer()
				loop.quit()
			elif signal == "Stop":
				loop.quit()

		bus.signal_subscribe(
			"org.gnome.SessionManager", private, None, client, None,
			Gio.DBusSignalFlags.NONE, onSignal,
		)
	except Exception as e:
		print(f"sona-sounds: no log out sound: {e}", file=sys.stderr)

	loop.run()


def main():
	args = sys.argv[1:]
	if not args:
		print(__doc__ if __doc__ else "usage: sona-sounds play EVENT... | login | session")
		return 2
	if args[0] == "play" and len(args) > 1:
		play(args[1:])
	elif args[0] == "login":
		if enabled("login"):
			play(LOGIN, limit=60)
	elif args[0] == "session":
		session()
	elif args[0] == "find" and len(args) > 1:
		print(findSound(args[1:]) or "none")
	else:
		print("usage: sona-sounds play EVENT... | login | session | find EVENT...", file=sys.stderr)
		return 2
	return 0


if __name__ == "__main__":
	sys.exit(main())

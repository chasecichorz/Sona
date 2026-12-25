# checks/tray-status-test.py: the System Tray window's lines about the
# computer itself (sona-tools/sona-tray): the network, the volume, the
# microphone, the battery, Bluetooth and the time, after the programs,
# read through the accessibility layer as a screen reader reads them, on a
# hidden display.
#
#     nix build -L .#checks.x86_64-linux.tray-status
#
#     dbus-run-session -- python3 checks/tray-status-test.py SONA-TRAY XVFB XDOTOOL \
#         DBUS-DAEMON AT-SPI2-CORE FOLDER [wm=MARCO]
#
# This Python needs pygobject3 and pyatspi. Everything is private: an Xvfb
# display Xvfb chooses itself, an accessibility bus of its own (a
# dbus-daemon with at-spi's settings), and the session bus dbus-run-session
# gives, which the window also takes for the system bus: stand-ins for
# UPower (a battery) and BlueZ (an adapter and headphones) answer there.
# nmcli, pactl, sona and spd-say are stand-ins that only write down what
# they were asked, and keep the made-up Wi-Fi and sound in files of FOLDER.
# Nothing is spoken and nothing of the computer is read or changed.
#
# A listener writes down every focus change, every change of a name and
# every announcement, the way the screen reader hears them; keys are typed
# with xdotool. Checked: each line and its words; Left and Right Arrow on
# the volume and the microphone (and that they unmute); Mute, Turn
# Bluetooth off, Turn Wi-Fi off and on from a line's menu, the window
# staying open on the line; Super+B again reading afresh; a line's page in
# Sona Manager; the buttons that do not fit a line switched off; and, in a
# second run, that a program that never answers (nmcli) and missing ones
# (pactl, UPower, BlueZ) leave their lines out without holding the window.

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

if sys.argv[1:2] == ["listen"]:
    # The listener: what the screen reader would hear, one JSON line each.
    import pyatspi
    out = sys.argv[2]

    def write(data):
        fd = os.open(out, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        os.write(fd, (json.dumps(data) + "\n").encode())
        os.close(fd)

    def heard(event):
        try:
            if event.type.startswith("object:announcement"):
                write({"kind": "announced", "text": str(event.any_data)})
            elif event.type.startswith("object:property-change:accessible-name"):
                write({"kind": "name", "name": str(event.any_data or ""),
                       "role": event.source.getRoleName()})
            elif event.detail1 == 1:
                acc = event.source
                write({"kind": "focus", "name": acc.name or "", "role": acc.getRoleName(),
                       "description": acc.description or ""})
        except Exception as e:  # the window can go away in the middle
            write({"kind": "error", "text": str(e)})
    pyatspi.Registry.registerEventListener(heard, "object:state-changed:focused",
                                           "object:announcement",
                                           "object:property-change:accessible-name")
    write({"kind": "listening"})
    pyatspi.Registry.start()
    sys.exit(0)

if sys.argv[1:2] == ["services"]:
    # UPower and BlueZ as the window asks them, on this session bus.
    from gi.repository import Gio, GLib
    log = sys.argv[2]

    def note(text):
        fd = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        os.write(fd, (text + "\n").encode())
        os.close(fd)

    def iface(xml):
        return Gio.DBusNodeInfo.new_for_xml(f"<node>{xml}</node>").interfaces[0]

    powered = [True]
    battery = {"Type": GLib.Variant("u", 2), "IsPresent": GLib.Variant("b", True),
               "Percentage": GLib.Variant("d", 64.0), "State": GLib.Variant("u", 2),
               "TimeToEmpty": GLib.Variant("x", 7800), "TimeToFull": GLib.Variant("x", 0),
               "WarningLevel": GLib.Variant("u", 1)}
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    bus.register_object(
        "/org/freedesktop/UPower",
        iface('<interface name="org.freedesktop.UPower">'
              '<property name="OnBattery" type="b" access="read"/></interface>'),
        None, lambda *a: GLib.Variant("b", True), None)
    bus.register_object(
        "/org/freedesktop/UPower/devices/DisplayDevice",
        iface('<interface name="org.freedesktop.UPower.Device">'
              + "".join(f'<property name="{n}" type="{v.get_type_string()}" access="read"/>'
                        for n, v in battery.items()) + "</interface>"),
        None, lambda c, s, p, i, prop: battery.get(prop), None)

    def objects():
        on = powered[0]
        return {
            "/org/bluez/hci0": {"org.bluez.Adapter1": {
                "Powered": GLib.Variant("b", on), "Alias": GLib.Variant("s", "stand-in")}},
            "/org/bluez/hci0/dev_1": {
                "org.bluez.Device1": {"Connected": GLib.Variant("b", on),
                                      "Alias": GLib.Variant("s", "Stand-in Headphones")},
                "org.bluez.Battery1": {"Percentage": GLib.Variant("y", 80)}}}

    bus.register_object(
        "/", iface('<interface name="org.freedesktop.DBus.ObjectManager">'
                   '<method name="GetManagedObjects">'
                   '<arg type="a{oa{sa{sv}}}" direction="out"/></method></interface>'),
        lambda c, s, p, i, m, params, inv: inv.return_value(
            GLib.Variant("(a{oa{sa{sv}}})", (objects(),))), None, None)

    def set_adapter(c, s, p, i, prop, value):
        if prop != "Powered":
            return False
        powered[0] = value.unpack()
        note(f"powered {powered[0]}")
        return True
    bus.register_object(
        "/org/bluez/hci0",
        iface('<interface name="org.bluez.Adapter1">'
              '<property name="Powered" type="b" access="readwrite"/></interface>'),
        None, lambda c, s, p, i, prop: GLib.Variant("b", powered[0]), set_adapter)
    for name in ("org.freedesktop.UPower", "org.bluez"):
        Gio.bus_own_name_on_connection(bus, name, Gio.BusNameOwnerFlags.NONE,
                                       lambda *a: note(f"named {a[1]}"), None)
    GLib.MainLoop().run()
    sys.exit(0)

SONA_TRAY, XVFB, XDOTOOL, DBUS, ATSPI, WORK = sys.argv[1:7]
WM = next((a[3:] for a in sys.argv[7:] if a.startswith("wm=")), None)
OUT = os.path.join(WORK, "out")
for folder in ("out", "bin", "bin-few", "home", "run", "state"):
    os.makedirs(os.path.join(WORK, folder), exist_ok=True)
os.chmod(os.path.join(WORK, "run"), 0o700)
NET = os.path.join(WORK, "state", "net.json")
SOUND = os.path.join(WORK, "state", "sound.json")

failures = []
count = 0
children = []


def check(what, ok, detail=""):
    global count
    count += 1
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else f"\n      {detail}"),
          flush=True)
    if not ok:
        failures.append(what)
        for e in events()[-10:]:
            print("      heard: " + json.dumps(e)[:300], flush=True)
    return ok


def start(cmd, **kw):
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, **kw)
    children.append(p)
    return p


def stop(p):
    if p.poll() is None:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)


# ---------- the stand-ins ----------

LOGGER = f'''#!{sys.executable}
import os, sys
fd = os.open({os.path.join(OUT, "%s")!r}, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
os.write(fd, (" ".join(sys.argv[1:]) + "\\n").encode())
os.close(fd)
'''

NMCLI = LOGGER % "nmcli" + f'''
import json
state = {NET!r}
s = json.load(open(state))
args = sys.argv[1:]
if s.get("hang"):
    import time
    time.sleep(60)
if args[:2] == ["radio", "wifi"]:
    s["wifi"] = "enabled" if args[2] == "on" else "disabled"
    open(state + ".new", "w").write(json.dumps(s))
    os.replace(state + ".new", state)
    sys.exit(0)
on = s["wifi"] == "enabled"
if args[-1] == "general":
    print(f"running:{{'connected' if on else 'disconnected'}}:{{'full' if on else 'none'}}:"
          f"{{s['wifi']}}:enabled")
elif args[-1] == "device":
    print("wlan0:wifi:connected:Home Net" if on else "wlan0:wifi:unavailable:")
    print("lo:loopback:connected (externally):lo")
elif "list" in args:
    if on:
        print(" :Neighbour\\\\:5G:80:wlan0")
        print("*:Home Net:53:wlan0")
else:
    sys.exit(2)
'''

PACTL = LOGGER % "pactl" + f'''
import json
state = {SOUND!r}
s = json.load(open(state))
args = sys.argv[1:]


def device(d, monitor=""):
    level = f"{{d['level']}}%"
    return {{"name": d["name"], "description": d["description"], "mute": d["mute"],
            "monitor_source": monitor,
            "volume": {{"front-left": {{"value_percent": level}},
                       "front-right": {{"value_percent": level}}}}}}


if args[:2] == ["-f", "json"]:
    what = args[2:]
    if what == ["info"]:
        print(json.dumps({{"default_sink_name": s["sink"]["name"],
                          "default_source_name": s["source"]["name"]}}))
    elif what == ["list", "sinks"]:
        print(json.dumps([device(s["sink"])]))
    elif what == ["list", "sources"]:
        print(json.dumps([device(s["source"]),
                          device(dict(s["sink"], name=s["sink"]["name"] + ".monitor"),
                                 s["sink"]["name"])]))
    else:
        sys.exit(1)
    sys.exit(0)
kind = "sink" if "-sink-" in args[0] else "source"
if len(args) != 3 or args[1] != s[kind]["name"]:
    sys.exit(1)
if args[0].endswith("-volume"):
    s[kind]["level"] = int(args[2].rstrip("%"))
elif args[0].endswith("-mute"):
    s[kind]["mute"] = args[2] == "1"
open(state + ".new", "w").write(json.dumps(s))
os.replace(state + ".new", state)
'''

for folder, programs in (("bin", {"nmcli": NMCLI, "pactl": PACTL, "sona": LOGGER % "sona",
                                  "spd-say": LOGGER % "said"}),
                         ("bin-few", {"nmcli": NMCLI, "sona": LOGGER % "sona",
                                      "spd-say": LOGGER % "said"})):
    for name, text in programs.items():
        path = os.path.join(WORK, folder, name)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)


def set_state(path, data):
    with open(path + ".new", "w") as f:
        json.dump(data, f)
    os.replace(path + ".new", path)


def state(path):
    with open(path) as f:
        return json.load(f)


def logged(name):
    try:
        with open(os.path.join(OUT, name)) as f:
            return f.read().splitlines()
    except OSError:
        return []


# ---------- the private display and accessibility bus ----------

r, w = os.pipe()
start([XVFB, "-displayfd", str(w), "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
      pass_fds=(w,), stderr=subprocess.DEVNULL)
os.close(w)
number = b""
while not number.endswith(b"\n"):
    chunk = os.read(r, 16)
    if not chunk:
        break
    number += chunk
a11y = os.path.join(WORK, "run", "a11y")
start([DBUS, "--config-file", os.path.join(ATSPI, "share/defaults/at-spi2/accessibility.conf"),
       "--address", f"unix:path={a11y}", "--nofork", "--nopidfile"])
for _ in range(100):
    if os.path.exists(a11y):
        break
    time.sleep(0.1)

SESSION = os.environ["DBUS_SESSION_BUS_ADDRESS"]
env = {
    "PATH": os.path.join(WORK, "bin") + ":" + os.path.dirname(sys.executable),
    "HOME": os.path.join(WORK, "home"),
    "XDG_RUNTIME_DIR": os.path.join(WORK, "run"),
    "XDG_CONFIG_HOME": os.path.join(WORK, "home", ".config"),
    "DISPLAY": ":" + number.decode().strip(),
    "DBUS_SESSION_BUS_ADDRESS": SESSION,
    # The window's system bus is this session bus, where the stand-ins
    # for UPower and BlueZ are: nothing reaches the computer's own.
    "DBUS_SYSTEM_BUS_ADDRESS": SESSION,
    "AT_SPI_BUS_ADDRESS": f"unix:path={a11y}",
    "PULSE_SERVER": "unix:/nonexistent",
    "GSETTINGS_BACKEND": "memory",
    "GIO_USE_VFS": "local",
    "GDK_BACKEND": "x11",
    "LANG": "C.UTF-8",
}
for name in ("GI_TYPELIB_PATH", "PYTHONPATH", "XDG_DATA_DIRS", "GDK_PIXBUF_MODULE_FILE"):
    if name in os.environ:
        env[name] = os.environ[name]
for program in ("nmcli", "pactl", "sona", "spd-say"):
    found = shutil.which(program, path=env["PATH"]) or ""
    if not check(f"the stand-in {program} is the one found",
                 found == os.path.join(WORK, "bin", program), found):
        sys.exit("A real program would be used. Nothing was started.")
os.environ.update(env)

start([os.path.join(ATSPI, "libexec", "at-spi2-registryd")], stderr=subprocess.DEVNULL)
if WM:
    start([WM, "--no-composite", "--replace"], stderr=subprocess.DEVNULL)
time.sleep(1)

EVENTS = os.path.join(WORK, "events.jsonl")
start([sys.executable, __file__, "listen", EVENTS])
for _ in range(100):
    if os.path.exists(EVENTS) and "listening" in open(EVENTS).read():
        break
    time.sleep(0.1)


def events():
    out = []
    try:
        with open(EVENTS) as f:
            for line in f:
                if line.endswith("\n"):
                    out.append(json.loads(line))
    except OSError:
        pass
    return out


mark = 0


def since():
    return events()[mark:]


def wait_heard(test, limit=10):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        for e in since():
            if test(e):
                return e
        time.sleep(0.1)
    return None


def heard(name, kinds=("focus", "name"), limit=10):
    """Waits until something called name has the focus, or the line with
    the focus is renamed to it; what comes after is looked at next."""
    global mark
    found = wait_heard(lambda e: e["kind"] in kinds and (
        name.match(e["name"]) if hasattr(name, "match") else e["name"] == name), limit)
    if found is not None:
        mark = len(events())
    return found


def key(*keys):
    global mark
    mark = len(events())
    subprocess.run([XDOTOOL, "key", "--clearmodifiers", *keys], timeout=30)
    time.sleep(0.3)


def buttons():
    """The window's buttons, by name: whether each can be pressed."""
    import pyatspi
    for app in pyatspi.Registry.getDesktop(0):
        if app is None:
            continue
        found = pyatspi.findAllDescendants(
            app, lambda a: a is not None and a.getRoleName() in ("push button", "button"))
        names = {b.name: b.getState().contains(pyatspi.STATE_SENSITIVE) for b in found}
        if "Quit completely" in names:
            return names
    return {}


def wait_for(test, limit=10):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.1)
    return bool(test())


# ---------- the made-up computer ----------

set_state(NET, {"wifi": "enabled"})
set_state(SOUND, {"sink": {"name": "out_1", "description": "Stand-in Speakers", "mute": False,
                           "level": 80},
                  "source": {"name": "in_1", "description": "Stand-in Microphone", "mute": False,
                             "level": 20}})
services = start([sys.executable, __file__, "services", os.path.join(OUT, "services")])
check("the stand-ins for UPower and BlueZ are on the bus",
      wait_for(lambda: logged("services").count("named org.bluez") == 1
               and "named org.freedesktop.UPower" in logged("services")))
# The tray itself, as sona-session starts it, so that the window has no
# need to.
daemon_log = open(os.path.join(WORK, "daemon.log"), "w")
daemon = start([sys.executable, SONA_TRAY, "daemon"], stdout=daemon_log, stderr=daemon_log)
time.sleep(1)

WIFI = "Wi-Fi: connected to Home Net, signal 53 percent, internet access"
CLOCK = re.compile(r"^\d{1,2}:\d\d (AM|PM), [A-Z][a-z]+day, [A-Z][a-z]+ \d{1,2}, \d{4}$")
window_log = open(os.path.join(WORK, "window.log"), "w")
try:
    began = time.monotonic()
    window = start([sys.executable, SONA_TRAY, "show"], stdout=window_log, stderr=window_log)
    if not WM:
        time.sleep(2)
        win = subprocess.run([XDOTOOL, "search", "--sync", "--name", "^System Tray$"],
                             capture_output=True, text=True, timeout=30).stdout.split()
        if win:
            subprocess.run([XDOTOOL, "windowfocus", "--sync", win[0]], timeout=30)
    first = heard("No programs are in the system tray.", ("focus",), 20)
    check("the window opens on the programs' line", first is not None)
    print(f"      (it took {time.monotonic() - began:.1f} seconds)", flush=True)

    key("Down")
    check("then the network", heard(WIFI, ("focus",)))
    key("Down")
    volume = heard("Volume: 80 percent, Stand-in Speakers", ("focus",))
    check("then the volume, and the device", volume is not None)
    check("which says its keys", volume and volume["description"]
          == "Left and Right Arrow make it quieter or louder.", repr(volume))
    got = buttons()
    check("on it, a program's buttons are off",
          got.get("Exit") is False and got.get("Quit completely") is False
          and got.get("Context menu") is True and got.get("Open") is True, repr(got))

    key("Right")
    check("Right Arrow: louder, and the line says so",
          heard("Volume: 85 percent, Stand-in Speakers", ("name",)))
    check("the sound is louder", state(SOUND)["sink"]["level"] == 85, repr(state(SOUND)))
    key("Left")
    key("Left")
    check("Left Arrow: quieter", heard("Volume: 75 percent, Stand-in Speakers", ("name",)))
    check("the sound is quieter", state(SOUND)["sink"]["level"] == 75, repr(state(SOUND)))

    key("Return")
    check("Enter opens the volume's menu, on Mute", heard("Mute", ("focus",)))
    key("Return")
    muted = heard("Volume: muted, Stand-in Speakers")
    check("Mute: muted, and the line says so", muted is not None)
    check("the sound is muted", state(SOUND)["sink"]["mute"] is True, repr(state(SOUND)))
    check("the window stays open", window.poll() is None)
    after = [e for e in events() if e["kind"] in ("focus", "name")][-4:]
    print("      (heard after Mute: " + "; ".join(f"{e['kind']} {e['name']}" for e in after)
          + ")", flush=True)
    key("Right")
    check("Right Arrow on a muted sound unmutes it",
          heard("Volume: 80 percent, Stand-in Speakers", ("name",)))
    check("unmuted and louder", state(SOUND)["sink"]["mute"] is False
          and state(SOUND)["sink"]["level"] == 80, repr(state(SOUND)))

    key("Down")
    check("then the microphone", heard("Microphone: 20 percent, Stand-in Microphone", ("focus",)))
    key("Left")
    check("Left Arrow: the microphone quieter",
          heard("Microphone: 15 percent, Stand-in Microphone", ("name",)))
    check("the microphone is quieter", state(SOUND)["source"]["level"] == 15, repr(state(SOUND)))

    key("Down")
    check("then the battery", heard("Battery: 64 percent, 2 hours 10 minutes left", ("focus",)))
    key("Right")
    check("Right Arrow does nothing on the battery", state(SOUND)["sink"]["level"] == 80
          and state(SOUND)["source"]["level"] == 15, repr(state(SOUND)))
    key("Down")
    check("then Bluetooth, with the headphones' battery",
          heard("Bluetooth: on, connected to Stand-in Headphones, battery 80 percent",
                ("focus",)))
    key("Return")
    check("Enter opens Bluetooth's menu", heard("Turn Bluetooth off", ("focus",)))
    key("Return")
    check("Turn Bluetooth off: off, and the line says so", heard("Bluetooth: off"))
    check("BlueZ was told", logged("services")[-1:] == ["powered False"], repr(logged("services")))

    key("Down")
    check("then the time and date", heard(CLOCK, ("focus",)))

    key("Up", "Up", "Up", "Up", "Up")
    check("back on the network", heard(WIFI, ("focus",)))
    key("Return")
    check("Enter opens the network's menu", heard("Turn Wi-Fi off", ("focus",)))
    key("Return")
    check("Turn Wi-Fi off: off, and the line says so", heard("Wi-Fi: off"))
    check("nmcli was told", "radio wifi off" in logged("nmcli"))
    key("Return")
    check("its menu now turns it on", heard("Turn Wi-Fi on", ("focus",)))
    key("Return")
    check("Turn Wi-Fi on: the line says it is connected again", heard(WIFI))

    # Super+B again, the window open: what is read is what is so now.
    sound = state(SOUND)
    sound["sink"]["level"] = 30
    set_state(SOUND, sound)
    subprocess.run([sys.executable, SONA_TRAY, "show"], stdout=window_log, stderr=window_log,
                   timeout=30)
    check("Super+B again reads the volume afresh",
          heard("Volume: 30 percent, Stand-in Speakers", ("name",)))
    check("still one window", window.poll() is None)

    key("Return")
    check("the network's menu offers its page in Sona Manager", heard("Turn Wi-Fi off", ("focus",)))
    key("Down")
    check("Network settings", heard("Network settings", ("focus",)))
    key("Return")
    check("which opens Sona Manager on Network",
          wait_for(lambda: "gui --tab network" in logged("sona")), repr(logged("sona")))
    check("and the window closes", wait_for(lambda: window.poll() is not None))
    check("cleanly", window.poll() == 0, repr(window.poll()))
    check("nothing was said aloud in all that (spd-say)", logged("said") == [], repr(logged("said")))

    # ----- A program that never answers, and missing ones -----
    stop(services)
    set_state(NET, {"wifi": "enabled", "hang": True})
    few = dict(env, PATH=os.path.join(WORK, "bin-few") + ":" + os.path.dirname(sys.executable))
    mark = len(events())
    began = time.monotonic()
    window = start([sys.executable, SONA_TRAY, "show"], env=few, stdout=window_log,
                   stderr=window_log)
    if not WM:
        time.sleep(2)
        win = subprocess.run([XDOTOOL, "search", "--sync", "--name", "^System Tray$"],
                             capture_output=True, text=True, timeout=30).stdout.split()
        if win:
            subprocess.run([XDOTOOL, "windowfocus", "--sync", win[0]], timeout=30)
    first = heard("No programs are in the system tray.", ("focus",), 20)
    took = time.monotonic() - began
    check("a hanging nmcli does not hold the window up", first is not None and took < 8,
          f"{took:.1f} seconds")
    key("Down")
    check("the lines it has no answer for are left out: the time is next", heard(CLOCK, ("focus",)))
    key("Escape")
    check("Escape closes it", wait_for(lambda: window.poll() is not None, 15))
finally:
    for p in reversed(children):
        stop(p)
    window_log.close()
    daemon_log.close()

if failures:
    for name in ("window.log", "daemon.log"):
        print(f"--- {name}:\n" + open(os.path.join(WORK, name)).read())
    print(f"{len(failures)} of {count} checks failed.")
    sys.exit(1)
print(f"All {count} System Tray status checks passed.")

#!/usr/bin/env python3
"""checks/installer-wifi-window-test.py SONA-FOLDER XVFB WORK

The window of the live disc's "Install Sona" step
(installer/sona-start-installer.py), on the ordinary disc and on the big one,
where Sona can be installed without the internet. It is a real window, on a
hidden display of its own (XVFB), and its keys are pressed from inside. The
network, the installer and speech are stand-ins, and WORK is an empty
folder. What the network part does is in checks/installer-wifi-test.py."""

import importlib.util
import os
import signal
import subprocess
import sys

SONA, XVFB, WORK = sys.argv[1:4]
BIN, RUN, HOME = (os.path.join(WORK, name) for name in ("bin", "run", "home"))
for folder in (BIN, RUN, HOME):
    os.makedirs(folder)
os.chmod(RUN, 0o700)
read, write = os.pipe()
display = subprocess.Popen([XVFB, "-displayfd", str(write), "-screen", "0", "800x600x24", "-nolisten", "tcp"],
                           pass_fds=(write,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.close(write)
number = os.read(read, 32).decode().strip()
# (It takes a number that no other display has.)
assert number.isdigit(), f"no hidden display: {number!r}"
# Nothing of the person's own session: no display, no message bus, no speech.
for name in ("WAYLAND_DISPLAY", "AT_SPI_BUS_ADDRESS", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XAUTHORITY"):
    os.environ.pop(name, None)
os.environ.update(DISPLAY=f":{number}", HOME=HOME, XDG_RUNTIME_DIR=RUN, PATH=BIN, NO_AT_BRIDGE="1",
                  DBUS_SESSION_BUS_ADDRESS="unix:path=" + os.path.join(RUN, "none"), GDK_BACKEND="x11",
                  GSETTINGS_BACKEND="memory", GTK_IM_MODULE="gtk-im-context-simple")

import gi  # noqa: E402
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("start", os.path.join(SONA, "installer", "sona-start-installer.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

real_timeout = GLib.timeout_add
GLib.timeout_add = lambda ms, *more: real_timeout(max(1, ms // 10), *more)
started, joins, forgotten, failures = [], [], [], []
m.online = lambda: False
m.wifi_state = lambda: "disconnected"
m.start = lambda installer: started.append(installer) or 0
m.run = lambda command, **more: forgotten.append(command[-1]) or (0, "", "")
HOME_NET = ("Home", 90, "WPA2")


def join(name, security, password, progress, job):
    """A join that takes until it is called off."""
    job.profile = name
    joins.append((name, password, job))
    progress(f"Joining {name}. This can take up to 45 seconds.")
    while not job.cancelled:
        m.sleep(0.02)
    progress("Something late.")
    job.forget()
    return m.Result(False, "other", "Stopped.")


m.connect = join


NO_CARD = "This computer has no Wi-Fi card that Sona can use. " + m.CABLE + m.LATER


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": {more}"))
    if not ok:
        failures.append(what)


def alt(window, letter):
    return window.mnemonic_activate(Gdk.keyval_from_name(letter), Gdk.ModifierType.MOD1_MASK)


def open_window(full, nets, *steps):
    """Opens the window, and does STEPS in it, one each time the one before
    has nothing left to wait for (it returned True). Returns what was said."""
    said, todo = [], list(steps)
    m.FULL_DISC = WORK if full else os.path.join(WORK, "none")
    m.scan = lambda progress=None: nets
    m.trouble = lambda: NO_CARD
    started.clear(), joins.clear(), forgotten.clear()

    def window():
        return next((w for w in Gtk.Window.list_toplevels()
                     if (w.get_title() or "").startswith("Connect to the internet")), None)

    def listen():
        window().get_accessible().connect("announcement", lambda _w, text: said.append(text))
        return False

    def step():
        if not todo:
            return False
        if todo[0](window(), said):
            todo.pop(0)
        return True

    def too_long():
        late.clear()
        said.append("the test waited too long")
        Gtk.main_quit()
        return False

    real_timeout(1, listen)
    real_timeout(50, step)
    late = [real_timeout(20000, too_long)]
    code = m.window_main(["the installer"])
    for source in late:
        GLib.source_remove(source)
    # What a thread still has to say comes now, if ever.
    until = GLib.get_monotonic_time() + 300000
    while GLib.get_monotonic_time() < until:
        Gtk.main_iteration_do(False)
    if window():
        window().destroy()
    if todo or code != 0:
        said.append(f"{len(todo)} steps were left, and it ended with {code}")
    return said


GO = "Installing without the internet. Starting the installer."
try:
    print("The ordinary disc:")
    seen = {}

    def leave(window, said):
        if not any("Found 1" in text for text in said):
            return False
        seen.update(title=window.get_title(), alt=alt(window, "i"), started=list(started))
        Gtk.main_quit()
        return True
    said = open_window(False, [HOME_NET], leave)
    check("it needs the internet, and says so", said[:1] == [m.INTRO]
          and seen["title"] == "Connect to the internet to install Sona", (seen, said))
    check("there is no other way on", not seen["alt"] and not started, (seen, started))

    print("The big disc:")
    said = open_window(True, [HOME_NET], lambda window, said: any("Found 1" in text for text in said)
                       and (seen.update(title=window.get_title()), alt(window, "i"))[1])
    check("it says at once how to go on without the internet", said[:1] == [m.INTRO_FULL]
          and "press Alt+I" in m.INTRO_FULL
          and seen["title"] == "Connect to the internet, or install Sona without it", (seen, said))
    check("Alt+I goes on to the installer", said[-1:] == [GO] and started == [["the installer"]], (said, started))
    m.wifi_state = lambda: ""
    said = open_window(True, [], lambda window, said: any("no Wi-Fi card" in text for text in said)
                       and (seen.update(width=window.get_preferred_width().minimum_width), alt(window, "i"))[1])
    check("without a Wi-Fi card it says so again", NO_CARD + " Or press Alt+I to install without the internet."
          in said and said[-1] == GO and len(started) == 1, said)
    check("and the long line about it doesn't make the window wider than a small screen",
          seen["width"] <= 800, seen["width"])
    m.wifi_state = lambda: "disconnected"

    def type_password(window, said):
        if not any("Found 1" in text for text in said):
            return False
        window.password.set_text("a password")
        return alt(window, "c")
    said = open_window(True, [HOME_NET], type_password, lambda window, said: any(
        "Joining Home" in text for text in said) and alt(window, "i"))
    check("also in the middle of joining a network, which is then forgotten",
          [join[:2] for join in joins] == [("Home", "a password")] and joins[0][2].cancelled
          and forgotten == ["Home"] and started == [["the installer"]], (joins, forgotten, started, said))
    check("and nothing is said after that", said[-1:] == [GO], said)
finally:
    display.send_signal(signal.SIGTERM)
    display.wait(10)
if failures:
    sys.exit(f"{len(failures)} failed")
print("Installing goes on without the internet where the disc has all of Sona.")

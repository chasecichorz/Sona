#!/usr/bin/env python3
"""checks/program-starts-test.py: does a program really start?

    program-starts-test.py PACKAGE XVFB SPEECH-DISPATCHER PULSEAUDIO WORK

That a program can be put together says little about it: Gypsy Princess
Rescue 3 was built without a word although three of its files were missing,
and would have ended at once on everybody's computer. So this starts every
menu entry of PACKAGE (share/applications), as the Main Menu does:

- a program with a window gets a hidden display of its own (Xvfb), and must
  show a window with a name within a minute (and not the name of an error),
  and still be there some seconds later;
- a web browser (its category in the menu says so) opens a small page as
  well, and a screen reader must find what is on it;
- a program in a text window (Terminal=true) gets a pretend terminal, and
  must write something and still be there some seconds later.

It fails when the menu entry names a program that is not there (three of
them named the home folder of the person who wrote the program), when the
program ends by itself, when no window comes, and when the program writes a
Python traceback or a JavaScript error.

The program finds what is on every Sona computer, all of it its own: HOME, a
runtime folder, a session bus, an accessibility bus, and a speech service
and a sound server that nobody hears (NVGT games end when there is none).
On the bus for the computer's own services is none of them, as on a computer
without Bluetooth. It has no network. Run it only through Nix, which shuts
it off from the computer (program-starts.nix). It does not start anything on
a desktop: a program may talk, or take the keyboard.
"""

import os
import pty
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import time

WINDOW_SECONDS = 60       # as long as the first window may take
STAYS_SECONDS = 4         # and as long as the program must still be there
# What a program writes when a part of it fell over although its window
# may be there: Python, and the two ways of GJS.
ERRORS = re.compile(r"^(?:.*Traceback \(most recent call last\):"
                    r"|.*JS ERROR: .*"
                    r"|.*Gjs-CRITICAL.*JS .*rror.*)$", re.M)

# The names of the windows that tell of a fault: NVGT's "Compilation error".
WRONG_NAME = re.compile(r"\b(error|exception|crash(ed)?|fail(ed|ure))\b", re.I)

# What a web browser opens, and what a screen reader must find there: the
# kinds and names of its parts, as the accessibility bus says them.
PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><title>News of the day</title>
<h1>Good morning</h1>
<p>Here is <a href="#more">one more story</a>.</p>
<form><label>Your name <input type="text"></label> <button type="button">Send it</button></form>
</html>
"""
PAGE_PARTS = (("heading", "Good morning"), ("link", "one more story"), ("entry", "Your name"),
              ("button", "Send it"))


def entries(package):
    """[(name, command, "text", "browser" or "window")] of PACKAGE's menu
    entries."""
    folder = os.path.join(package, "share", "applications")
    found = []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not name.endswith(".desktop"):
            continue
        fields, inside = {}, False
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            for line in f:
                if line.startswith("["):
                    inside = line.strip() == "[Desktop Entry]"
                elif inside and "=" in line:
                    key, value = line.split("=", 1)
                    fields.setdefault(key.strip(), value.strip())
        if fields.get("NoDisplay", "").lower() == "true" or not fields.get("Exec"):
            continue
        # %U and its like stand for the files to open; there are none.
        command = [part.replace("%%", "%") for part in shlex.split(fields["Exec"])
                   if not re.fullmatch(r"%[a-zA-Z]", part)]
        found.append((fields.get("Name", name), command,
                      "text" if fields.get("Terminal", "").lower() == "true" else
                      "browser" if "WebBrowser" in fields.get("Categories", "").split(";") else "window"))
    return found


def screen_reader_on():
    """Do what a screen reader does as it starts: ask to be told what happens
    in the programs. The accessibility bus then tells every program that
    somebody listens (IsEnabled), and a browser looks for that once, at its
    start. Returns what must be kept for as long as the programs run."""
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio, GLib
    Atspi.init()
    listener = Atspi.EventListener.new(lambda event: None)
    listener.register("object:state-changed:focused")

    def told():
        return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            "org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", ("org.a11y.Status", "IsEnabled")),
            None, Gio.DBusCallFlags.NONE, 20000).unpack()[0]
    wait_for(told, 20, "the accessibility bus")
    return listener


def not_read():
    """What a screen reader doesn't find of PAGE, asking for a while."""
    from gi.repository import Atspi
    # Ask the program itself each time: what is remembered from the first
    # look has no page in it yet.
    Atspi.get_desktop(0).set_cache_mask(Atspi.Cache.NONE)

    def look(node, found, depth=0):
        try:
            # Brave and all others made of Chromium show what is in their
            # windows only once somebody has asked for the attributes of a
            # part, as nobody but a screen reader does.
            node.get_attributes()
            found.add((node.get_role_name().removeprefix("push "), (node.get_name() or "").strip()))
            for i in range(node.get_child_count() if depth < 60 else 0):
                if child := node.get_child_at_index(i):
                    look(child, found, depth + 1)
        except Exception:  # noqa: BLE001  (a part that went away meanwhile)
            pass
    end = time.monotonic() + WINDOW_SECONDS
    while True:
        found = set()
        look(Atspi.get_desktop(0), found)
        missing = [f"the {kind} \"{name}\"" for kind, name in PAGE_PARTS if (kind, name) not in found]
        if not missing:
            return []
        if time.monotonic() > end:
            print("     what a screen reader finds: "
                  + "; ".join(f"{kind} \"{name}\"" for kind, name in sorted(found)))
            return missing
        time.sleep(0.5)


def windows(display):
    """The names of the windows that are on the screen."""
    from Xlib import X, error
    names = []

    def look(window, depth):
        try:
            for child in window.query_tree().children:
                there = child.get_attributes().map_state == X.IsViewable
                size = child.get_geometry()
                name = child.get_full_text_property(display.intern_atom("_NET_WM_NAME")) \
                    or child.get_wm_name()
                if there and name and size.width > 20 and size.height > 20:
                    names.append(name if isinstance(name, str) else name.decode(errors="replace"))
                if depth:
                    look(child, depth - 1)
        except error.XError:
            pass              # it closed while this looked
    look(display.screen().root, 2)
    return names


def run(command, env, **more):
    """Starts COMMAND in a group of its own, so that all of it can be stopped."""
    return subprocess.Popen(command, env=env, cwd=env["HOME"], start_new_session=True, **more)


def stop(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def ended(process):
    code = process.poll()
    return f"it ended by itself (exit code {code})"


def wait_for(there, seconds, what):
    end = time.monotonic() + seconds
    while not there():
        if time.monotonic() > end:
            sys.exit(f"The test itself failed: {what} did not come up")
        time.sleep(0.05)


def speech(program, env, here):
    """A speech service for the program, which only pretends to speak."""
    conf = os.path.join(here, "speech")
    os.makedirs(conf)
    with open(os.path.join(conf, "speechd.conf"), "w") as f:
        f.write('LogLevel 1\nLogDir "default"\nAddModule "dummy" "sd_dummy" ""\n'
                'DefaultModule dummy\nAudioOutputMethod "libao"\n')
    process = run([program, "--run-single", "--timeout", "0", "--config-dir", conf], env,
                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL)
    socket = os.path.join(env["XDG_RUNTIME_DIR"], "speech-dispatcher", "speechd.sock")
    wait_for(lambda: os.path.exists(socket), 20, "the speech service")
    return process


def sound(program, env):
    """A sound server for the program, with an output that nobody hears."""
    socket = os.path.join(env["XDG_RUNTIME_DIR"], "pulse", "native")
    process = run([program, "-n", "--daemonize=no", "--use-pid-file=no", "--exit-idle-time=-1",
                   "--load=module-null-sink sink_name=silent",
                   f"--load=module-native-protocol-unix auth-anonymous=1 socket={socket}"], env,
                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL)
    wait_for(lambda: os.path.exists(socket), 20, "the sound server")
    return process


def in_a_window(command, env, log, display, reads=False):
    """What is wrong with a program that shows windows, or None. reads: it is
    a web browser, and COMMAND opens PAGE."""
    with open(log, "wb") as out:
        process = run(command, env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    try:
        end = time.monotonic() + WINDOW_SECONDS
        while not (names := windows(display)):
            if process.poll() is not None:
                return ended(process) + " before it showed a window"
            if time.monotonic() > end:
                return f"it showed no window in {WINDOW_SECONDS} seconds"
            time.sleep(0.2)
        time.sleep(STAYS_SECONDS)
        if process.poll() is not None:
            return ended(process) + f" soon after its window \"{names[0]}\" came"
        names = windows(display)
        if not names:
            return "its window went away again"
        if wrong := [name for name in names if WRONG_NAME.search(name)]:
            return f"its window is \"{wrong[0]}\""
        print(f"     its window: {names[0]}")
        if reads:
            if missing := not_read():
                return "a screen reader does not find what is on a web page: " + ", ".join(missing)
            print("     a screen reader finds what is on a web page")
    finally:
        stop(process)
    return None


def in_a_terminal(command, env, log):
    """What is wrong with a program for a text window, or None."""
    ours, theirs = pty.openpty()
    process = run(command, dict(env, TERM="xterm-256color"),
                  stdin=theirs, stdout=theirs, stderr=theirs)
    os.close(theirs)
    written = b""
    try:
        end, first = time.monotonic() + WINDOW_SECONDS, None
        while time.monotonic() < (first + STAYS_SECONDS if first else end):
            if select.select([ours], [], [], 0.2)[0]:
                try:
                    written += os.read(ours, 65536)
                except OSError:
                    pass      # the program is gone, and its side is closed
                if written.strip() and first is None:
                    first = time.monotonic()
            if process.poll() is not None:
                return ended(process)
        if first is None:
            return f"it wrote nothing in {WINDOW_SECONDS} seconds"
    finally:
        stop(process)
        os.close(ours)
        with open(log, "wb") as out:
            out.write(written)
    return None


def main():
    package, xvfb, speechd, pulseaudio, work = sys.argv[1:6]
    if "NIX_BUILD_TOP" not in os.environ or os.environ.get("DISPLAY") \
            or os.environ.get("WAYLAND_DISPLAY"):
        sys.exit("This starts programs that may talk or take the keyboard. "
                 "Run it only through Nix (program-starts.nix).")
    found = entries(package)
    if not found:
        print(f"{package} has no menu entry, so there is nothing to start.")
    from Xlib.display import Display
    bad, reader = [], None
    for number, (name, command, kind) in enumerate(found):
        here = os.path.join(work, str(number))
        for folder in ("home", "run"):
            os.makedirs(os.path.join(here, folder), mode=0o700)
        env = {key: value for key, value in os.environ.items()
               if key in ("LANG", "PATH", "DBUS_SESSION_BUS_ADDRESS", "XDG_DATA_DIRS")
               or key.startswith("NIX_LD")}
        env.update(HOME=os.path.join(here, "home"), USER="sona", LOGNAME="sona",
                   DBUS_SYSTEM_BUS_ADDRESS=env.get("DBUS_SESSION_BUS_ADDRESS", ""),
                   XDG_RUNTIME_DIR=os.path.join(here, "run"), GDK_BACKEND="x11",
                   GSK_RENDERER="cairo", LIBGL_ALWAYS_SOFTWARE="1", SDL_VIDEODRIVER="x11")
        # The entry says "gypsy-princess-rescue"; on a computer that is
        # found because the program is installed.
        env["PATH"] = os.path.join(package, "bin") + ":" + env["PATH"]
        log = os.path.join(here, "log")
        print(f"{name}: {' '.join(command)}", flush=True)
        # A display and a speech service for each: those of the program
        # before are gone, and all that talked to them.
        read, write = os.pipe()
        servers = [run([xvfb, "-displayfd", str(write), "-screen", "0", "1280x900x24",
                        "-nolisten", "tcp"], env, pass_fds=[write], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
        os.close(write)
        try:
            with os.fdopen(read) as f:
                env["DISPLAY"] = ":" + f.readline().strip()
            servers.append(sound(pulseaudio, env))
            servers.append(speech(speechd, env, here))
            if not shutil.which(command[0], path=env["PATH"]):
                wrong = f"its menu entry starts {command[0]}, which is not there"
            elif kind == "text":
                wrong = in_a_terminal(command, env, log)
            else:
                if kind == "browser":
                    page = os.path.join(here, "page.html")
                    with open(page, "w", encoding="utf-8") as f:
                        f.write(PAGE)
                    reader = reader or screen_reader_on()
                    command = [*command, "--no-first-run", "file://" + page]
                display = Display(env["DISPLAY"])
                wrong = in_a_window(command, env, log, display, kind == "browser")
                display.close()
        finally:
            for server in servers:
                stop(server)
        said = ""
        if os.path.exists(log):
            with open(log, encoding="utf-8", errors="replace") as f:
                said = f.read()
        if wrong is None and (error := ERRORS.search(said)):
            wrong = "it wrote an error: " + error.group().strip()
        if wrong:
            bad.append(name)
            print(said[-6000:])
            print(f"FAIL {name}: {wrong}", flush=True)
        else:
            print(f"ok   {name} starts", flush=True)
    if bad:
        sys.exit("Does not start: " + ", ".join(bad))


if __name__ == "__main__":
    main()

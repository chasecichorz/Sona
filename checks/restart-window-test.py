#!/usr/bin/env python3
"""checks/restart-window-test.py: after an update, Sona Manager's window
puts the new versions in use (sona-tools/sona, restart_after_update), typed
with the keyboard on a hidden display under Marco, read from where the
focus goes and what is said (SONA_DEBUG_FOCUS):

- Updates: "Restart the screen reader by itself after it updates" is a
  check box with its explanation, on at first; Space turns it off, for this
  person only, and on again.
- An update (sona gui --update; the update itself is a stand-in) while a
  made-up Linda of an older build runs and a program of an older build is
  open: the screen reader is told to say "Linda was updated. Restarting."
  before sona-reader restart-running is asked, and both before the update's
  report opens; the new Linda runs afterwards. The report names the open
  program, and its Restart them now button (Alt+R) closes it the polite way
  and starts its new version.
- The same update with Not now: the Updates page then has a Restart them now
  button, which Tab reaches and Space presses.

It is the restart-window check (flake.nix), which runs it in Nix's sandbox:

    nix build -L .#checks.x86_64-linux.restart-window

    bwrap --bind ETC /etc ... dbus-run-session -- PYTHON checks/restart-window-test.py \
        SONA XVFB XDOTOOL MARCO WORK STANDINS ETC LINDA-OLD LINDA-NEW APP-OLD APP-NEW

Sona Manager puts /run/wrappers/bin and /run/current-system/sw/bin first on
its own PATH, so stand-ins on PATH are not enough: as in
checks/manager-no-terminal-test.py, the test stops at once unless every
real program it could reach is a stand-in (checks/manager-standin.py),
and /etc is a private folder (bubblewrap) that says NixOS.
LINDA-OLD and LINDA-NEW are two made-up Linda packages in the store (each
with share/linda/linda.py), APP-OLD and APP-NEW two builds of
checks/restart-test-app.nix. The programs "installed now" are the new ones
(SONA_INSTALLED_PATH).
"""

import os
import shutil
import signal
import subprocess
import sys
import time

(SONA, XVFB, XDOTOOL, MARCO, WORK, STANDINS, ETC,
 LINDA_OLD, LINDA_NEW, APP_OLD, APP_NEW) = sys.argv[1:12]
SONA_BIN = os.path.join(SONA, "sona-tools", "sona")
OUT, HOME, RUN = (os.path.join(WORK, n) for n in ("out", "home", "run"))
for folder in (OUT, HOME, RUN):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
CALLS = os.path.join(WORK, "calls")
open(CALLS, "w").close()

GUARDED = ["sudo", "sona", "systemctl", "sona-session", "sona-sound", "sona-tray",
           "sona-wifi", "pkexec", "spd-say", "linda", "sona-reader", "loginctl", "gdbus",
           "xdg-open"]
for folder in ("/run/wrappers/bin", "/run/current-system/sw/bin", STANDINS):
    for name in GUARDED:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            with open(os.path.realpath(path), "rb") as f:
                head = f.read(200)
            if b"# SONA-STANDIN" not in head:
                sys.exit(f"Not a stand-in, so the test does not start: {path}")
for name in ("sudo", "pkexec", "sona-reader", "spd-say", "linda"):
    if not shutil.which(name, path=STANDINS):
        sys.exit(f"No stand-in for {name}")
os.makedirs(os.path.join(ETC, "sona"), exist_ok=True)
marker = os.path.join(ETC, "sona", "private-etc-for-the-test")
open(marker, "w").close()
if not os.path.exists("/etc/sona/private-etc-for-the-test"):
    sys.exit("/etc is not the private folder, so the test does not start: " + ETC)
with open(os.path.join(ETC, "sona", "flake"), "w") as f:
    f.write("/etc/nixos#sona\n")

# What is installed now: the new Linda and the new program.
INSTALLED = os.path.join(WORK, "installed")
os.makedirs(INSTALLED, exist_ok=True)
for name, target in (("linda", os.path.join(LINDA_NEW, "bin", "linda")),
                     ("sona-restart-test-app", os.path.join(APP_NEW, "bin",
                                                            "sona-restart-test-app"))):
    if not os.path.lexists(os.path.join(INSTALLED, name)):
        os.symlink(target, os.path.join(INSTALLED, name))
SHARE = os.path.join(WORK, "share", "applications")
os.makedirs(SHARE, exist_ok=True)
shutil.copy(os.path.join(APP_NEW, "share", "applications", "sona-restart-test-app.desktop"),
            SHARE)

failures = []


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""),
          flush=True)
    if not ok:
        failures.append(what)


def wait(test, seconds=20.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = test()
        if got:
            return got
        time.sleep(0.2)
    return test()


started = []


def start(args, env, **kw):
    p = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, **kw)
    started.append(p)
    return p


def stop(p):
    if p.poll() is None:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def calls():
    with open(CALLS) as f:
        return f.read()


PATH = STANDINS + ":" + os.path.dirname(sys.executable) + ":" + os.path.dirname(XDOTOOL)
try:
    read_fd, write_fd = os.pipe()
    start([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
          {"PATH": PATH}, pass_fds=(write_fd,), stdout=subprocess.DEVNULL,
          stderr=open(os.path.join(OUT, "xvfb.log"), "w"))
    os.close(write_fd)
    number = os.read(read_fd, 32).decode().strip()
    os.close(read_fd)
    assert number.isdigit() and (number != "0" or os.environ.get("NIX_BUILD_TOP")), \
        f"Xvfb gave display {number!r}"
    display = f":{number}"
    env = {
        "PATH": PATH, "HOME": HOME, "XDG_RUNTIME_DIR": RUN, "USER": "tester",
        "XDG_CONFIG_HOME": os.path.join(HOME, ".config"),
        "XDG_STATE_HOME": os.path.join(HOME, ".local", "state"),
        "XDG_CACHE_HOME": os.path.join(HOME, ".cache"),
        "DISPLAY": display, "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
        "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory",
        "LANG": "C.UTF-8", "SONA_DEBUG_FOCUS": "1", "XDG_CURRENT_DESKTOP": "Sona",
        "STANDIN_CALLS": CALLS, "STANDIN_LINDA_NEW": os.path.join(LINDA_NEW, "share", "linda",
                                                                   "linda.py"),
        "STANDIN_ORDER_LOG": os.path.join(OUT, "sona.log"),
        "SONA_INSTALLED_PATH": INSTALLED, "SONA_TEST_APP_LOG": WORK,
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.path.join(WORK, "share") + ":" + os.environ.get("XDG_DATA_DIRS", ""),
        "PULSE_SERVER": "unix:/nonexistent",
        "DBUS_SYSTEM_BUS_ADDRESS": "unix:path=" + os.path.join(RUN, "no-system-bus"),
    }
    for name in ("HOME", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        assert env[name].startswith(WORK), (name, env[name])
    LOG = os.path.join(OUT, "sona.log")
    open(LOG, "w").close()

    def log():
        with open(LOG, errors="replace") as f:
            return f.read()

    def focus_lines(text=None):
        return [x for x in (text or log()).splitlines() if x.startswith("focus:")]

    def last_focus():
        lines = focus_lines()
        return lines[-1] if lines else ""

    def name_of(line):
        return line.split("|")[1].strip() if "|" in line else line

    def xdo(*args):
        assert display != ":0" or os.environ.get("NIX_BUILD_TOP")
        out = subprocess.run([XDOTOOL, *args], env={"DISPLAY": display, "PATH": PATH},
                             capture_output=True, text=True)
        time.sleep(0.35)
        return out.stdout

    def key(*keys):
        for k in keys:
            xdo("key", "--clearmodifiers", k)

    def said_since(mark):
        return [x[len("said: "):] for x in log()[mark:].splitlines() if x.startswith("said:")]

    def tab_to(name, tries=40, back=False):
        for _ in range(tries):
            if name_of(last_focus()) == name:
                return True
            key("shift+Tab" if back else "Tab")
        return name_of(last_focus()) == name

    def window(title):
        return xdo("search", "--name", title).split()

    # A window manager, so windows are listed (_NET_CLIENT_LIST) and get
    # the keyboard, as on a desktop.
    start([MARCO, "--no-composite", "--replace"], env, stdout=open(os.path.join(OUT, "marco.log"), "w"),
          stderr=subprocess.STDOUT)
    time.sleep(3)

    def open_manager(args):
        with open(LOG, "a") as f:
            f.write("=== " + " ".join(args) + "\n")
        mark = len(log())
        p = start([sys.executable, "-I", "-B", SONA_BIN, *args], env,
                  stdout=open(LOG, "a"), stderr=subprocess.STDOUT)
        wait(lambda: focus_lines(log()[mark:]), 40)
        wid = wait(lambda: window("^Sona Manager$"), 20)
        if wid:
            xdo("windowactivate", "--sync", wid[0])
        return p, mark

    def old_programs():
        """A made-up Linda of an older build, and the program, open."""
        linda = start([sys.executable, os.path.join(LINDA_OLD, "share", "linda", "linda.py")],
                      env, start_new_session=True)
        app = start([os.path.join(APP_OLD, "bin", "sona-restart-test-app")], env,
                    start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        check(bool(wait(lambda: window("Restart Test App one"), 30)), "the older program's window is open")
        return linda, app

    # ----- the switch -----
    m, mark = open_manager(["gui", "--tab", "update"])
    check(tab_to("Restart the screen reader by itself after it updates"),
          "Updates: Tab reaches Restart the screen reader by itself after it updates",
          repr(focus_lines()[-8:]))
    check("check" in last_focus().lower(), "it is a check box", last_focus())
    mark = len(log())
    key("space")
    check(wait(lambda: any("keep the old version until you log out" in x for x in said_since(mark))),
          "Space turns it off, and says what that means", repr(said_since(mark)))
    check(os.path.exists(os.path.join(HOME, ".config", "sona", "restart-after-update-off")),
          "off is kept in the person's own settings, with no password")
    check("sudo" not in calls() and "pkexec" not in calls(), "no password was asked for")
    mark = len(log())
    key("space")
    check(wait(lambda: any("start again by themselves" in x for x in said_since(mark))),
          "Space turns it on again", repr(said_since(mark)))
    check(not os.path.exists(os.path.join(HOME, ".config", "sona", "restart-after-update-off")),
          "on: the file is gone")
    stop(m)

    # ----- an update: the screen reader, then the report, then Restart them now -----
    linda, app = old_programs()
    open(CALLS, "w").close()
    m, mark = open_manager(["gui", "--update"])
    report = wait(lambda: [x for x in said_since(mark) if x.startswith("The update is done")], 120)
    said = said_since(mark)
    print("     said:", said, flush=True)
    print("     calls:", calls(), flush=True)
    check(bool(report), "the update's report opens", repr(said))
    check("sona-reader restart-running" in calls(), "sona-reader restart-running was asked")
    check("restart-running: told first: yes; report already: no" in calls(),
          "\"Linda was updated. Restarting.\" is said first, and the report comes after",
          calls())
    check(linda.poll() is not None, "the older Linda stopped")

    def runs(path):
        for pid in os.listdir("/proc"):
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if path.encode() in f.read():
                        return True
            except OSError:
                pass
        return False
    check(runs(os.path.join(LINDA_NEW, "share", "linda", "linda.py")), "the new Linda runs")
    text = report[0] if report else ""
    check("Linda was updated, and was started again with the new version." in text,
          "the report says Linda was started again with the new version", text)
    check("Restart Test App is open and has a newer version now." in text,
          "the report names the open program with a newer version", text)
    # The report has the keyboard; Alt+R is Restart them now.
    time.sleep(2)
    mark = len(log())
    key("alt+r")
    check(wait(lambda: app.poll() is not None, 30), "Restart them now closes the program")
    check(bool(wait(lambda: window("Restart Test App two"), 30)),
          "and starts its new version")
    check(wait(lambda: any("Started again with the new version: Restart Test App." in x
                           for x in said_since(mark)), 30),
          "and says so", repr(said_since(mark)))
    logs = [f for f in os.listdir(WORK) if f.startswith("test-app-")]
    check(any(open(os.path.join(WORK, f)).read() == "two" for f in logs),
          "the program started again is the new one", repr(logs))
    time.sleep(1)
    key("Return")
    time.sleep(1)
    stop(m)
    for w in window("Restart Test App two"):
        xdo("windowclose", w)

    # ----- Not now, then the button on the Updates page -----
    linda, app = old_programs()
    m, mark = open_manager(["gui", "--update"])
    wait(lambda: [x for x in said_since(mark) if x.startswith("The update is done")], 120)
    time.sleep(2)
    key("Escape")
    time.sleep(1)
    check(app.poll() is None, "Not now: the program stays open")
    # The update opened Sona Manager on Find New Software: Alt+T is Updates.
    key("alt+t")
    check(tab_to("Restart them now (open programs with a newer version: Restart Test App)"),
          "the Updates page has Restart them now, which Tab reaches", repr(focus_lines()[-10:]))
    mark = len(log())
    key("space")
    check(wait(lambda: app.poll() is not None, 30), "the button closes the program")
    check(bool(wait(lambda: window("Restart Test App two"), 30)), "and starts its new version")
    time.sleep(1)
    key("Return")
    stop(m)
finally:
    for p in reversed(started):
        stop(p)
    # The made-up programs this test started, by their own numbers.
    for f in os.listdir(RUN):
        if f == "fake-linda.pid":
            try:
                os.kill(int(open(os.path.join(RUN, f)).read()), signal.SIGTERM)
            except (OSError, ValueError):
                pass

if failures:
    print(f"FAILED: {len(failures)}")
    sys.exit(1)
print("ALL PASSED")

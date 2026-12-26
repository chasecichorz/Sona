#!/usr/bin/env python3
"""checks/all-software-arch-test.py: Sona Manager's All Software page on Arch,
on a computer that has no lists of Arch's programs yet (as the install disc
leaves it), typed on a hidden display:

- the first line of Programs gets the lists, and Sona's picks after it are not
  called unavailable;
- Enter on that line runs "sona repo lists" through the password window, says
  that the lists are there, and the line is gone;
- when the lists came by themselves meanwhile (sona-package-lists.service),
  the page has no such line when it is opened again, and Enter on a line that
  still stands there asks for no password;
- a list of another source that comes later is noticed too, and a search that
  is still going on when the page is left and opened again keeps its answer.

It is part of the manager-window check (flake.nix), which runs it in Nix's
sandbox, with a private /etc (bubblewrap) whose os-release says Arch:

    nix build -L .#checks.x86_64-linux.manager-window

    bwrap --bind ETC /etc ... dbus-run-session -- PYTHON checks/all-software-arch-test.py SONA XVFB XDOTOOL WORK

On Arch, Sona Manager looks for programs only where PATH says. Here that is a
folder of stand-ins, so there is no real pacman, sudo or pkexec to find: the
lists are empty files in WORK. Everything has its own HOME and
XDG_RUNTIME_DIR, with no accessibility bus.
"""

import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time

SONA, XVFB, XDOTOOL, WORK = sys.argv[1:5]
if platform.freedesktop_os_release().get("ID") != "arch" or os.geteuid() == 0:
    sys.exit("Run this as a user, where /etc/os-release says Arch (see the top of this file).")
if os.environ.get("DISPLAY") or "/run/user/" in os.environ.get("DBUS_SESSION_BUS_ADDRESS", "/run/user/"):
    sys.exit("Run this inside dbus-run-session, with DISPLAY unset.")
OUT, BIN, HOME, RUN, LISTS = (os.path.join(WORK, n) for n in ("out", "bin", "home", "run", "db/sync"))
for folder in (OUT, BIN, HOME, RUN, LISTS):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
CALLS, LOG = os.path.join(OUT, "calls"), os.path.join(OUT, "sona.log")
SOURCES = {"core": ["bash"], "extra": ["vlc"], "sona": ["zz-test-radio", "zz-test-synth"]}
SLOW = os.path.join(WORK, "slow")

# ----- Sona Manager as Arch has it: its data beside it, and made-up programs -----
TREE = os.path.join(WORK, "sona-manager")
shutil.copytree(os.path.join(SONA, "sona-tools"), TREE, copy_function=shutil.copyfile, dirs_exist_ok=True)
for name, data in (("catalog.json", []),
                   ("popular.json", [["Sound", "vlc", "VLC", "plays videos and music"],
                                     ["Sound", "zz-test-synth", "Test Synth", "makes music"]]),
                   ("team.json", {"zz-test-radio": {"name": "Test Radio", "about": "plays stations", "by": "Test"}})):
    with open(os.path.join(TREE, name), "w") as f:
        json.dump(data, f)
STANDIN = f"""#!{sys.executable} -I
import os, sys, time
name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
if name == "pacman-conf" and os.path.exists({SLOW!r}):
    time.sleep(1.5)
lists, sources = {LISTS!r}, {SOURCES!r}
there = [n for n in sources if os.path.exists(os.path.join(lists, n + ".db"))]
if name == "pacman-conf":
    known = {{"DBPath": [os.path.dirname(lists) + "/"], "--repo-list": sources}}
    print("\\n".join(known.get(args[0], [])))
elif name == "pacman" and args[0] == "-Q":
    print("bash 5-1")
elif name == "pacman" and args[0] in ("-Qq", "-Qqe"):
    print("bash")
elif name == "pacman" and args[0] in ("-Slq", "-Sl"):  # without any list: nothing, and no error
    for n in there:
        for p in sources[n]:
            print(p if args[0] == "-Slq" else f"{{n}} {{p}} 1-1")
elif name == "pkexec":
    with open({CALLS!r}, "a") as f:
        f.write(" ".join(args) + "\\n")
    if args[-1] == "lists":
        for n in sources:
            open(os.path.join(lists, n + ".db"), "w").close()
        print("This computer has the lists of programs of its software sources now.")
elif name not in ("spd-say", "systemctl"):
    sys.exit(1)  # sudo -n true: this account needs its password
"""
for name in ("pacman", "pacman-conf", "pkexec", "sudo", "spd-say", "systemctl"):
    with open(os.path.join(BIN, name), "w") as f:
        f.write(STANDIN)
    os.chmod(os.path.join(BIN, name), 0o755)
open(CALLS, "w").close()
open(LOG, "w").close()
FIRST = "Get the lists of Arch's programs"
failures = []


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(what)


patience = 120.0


def wait(test):
    """What test gives, as soon as it is something. That may take minutes while the disk is busy (a
    window took more than 40 seconds to open), but only seconds once one wait was in vain."""
    global patience
    end = time.monotonic() + patience
    while not (got := test()):
        if time.monotonic() > end:
            patience = 10.0
            break
        time.sleep(0.2)
    return got


def log():
    with open(LOG, errors="replace") as f:
        return f.read()


def focus():
    lines = [line for line in log().splitlines() if line.startswith("focus:")]
    return lines[-1].split("|")[1].strip() if lines else ""


def a_program():
    """Whether the line with the focus is a program that can be installed."""
    return "not installed" in focus() and "not available" not in focus() and FIRST not in focus()


def xdo(*args):
    got = subprocess.run([XDOTOOL, *args], env={"DISPLAY": display}, capture_output=True, text=True)
    time.sleep(0.3)
    return got.stdout.split()


def key(*keys):
    for k in keys:
        xdo("key", "--clearmodifiers", k)


def lists(there, sources=tuple(SOURCES)):
    """The lists come, or this is a computer without them again."""
    for name in sources:
        path = os.path.join(LISTS, name + ".db")
        if there:
            open(path, "w").close()
        elif os.path.exists(path):
            os.unlink(path)


def top(test):
    """Go to the first line of Programs, and whether it is as test wants it. The page fills itself
    in the background, and Tab passes the list by while it is empty: so again until it is."""
    def look():
        if not (a_program() or focus().startswith(FIRST)):
            for _ in range(15):
                if focus() == "Recommended: Sona's own picks":
                    break
                key("Tab")
            key("Tab", "Tab")  # over the search box
        key("Home")
        return test()
    return wait(look)


def lines(wanted):
    """Every line of Programs from the top, once the one that is wanted is among them."""
    def read():
        top(lambda: a_program() or focus().startswith(FIRST))
        seen.clear()
        while focus() not in seen:
            seen.append(focus())
            key("Down")
        return any(wanted in line for line in seen)
    seen = []
    wait(read)
    return seen


def leave_and_come_back():
    key("alt+i")
    check(wait(lambda: focus() == "Installed Programs"), "Alt+I goes to Installed Programs", focus())
    key("alt+l")
    check(wait(lambda: focus() == "All Software"), "Alt+L comes back to All Software", focus())


def opened():
    """Sona Manager, opened on All Software."""
    before = len(log())
    window = subprocess.Popen([sys.executable, "-X", "faulthandler", "-I", "-B", os.path.join(TREE, "sona"),
                               "gui", "--tab", "all-software"],
                              env=env, stdin=subprocess.DEVNULL, stdout=open(LOG, "a"), stderr=subprocess.STDOUT)
    started.append(window)
    wait(lambda: "| All Software |" in log()[before:] or window.poll() is not None)
    if "| All Software |" not in log()[before:] or window.poll() is not None:
        window.send_signal(signal.SIGABRT)  # it writes down where it hangs
        sys.exit(f"Sona Manager did not open on All Software (it ended with {window.wait(20)}):\n" + log()[before:])
    for wid in wait(lambda: xdo("search", "--name", "^Sona Manager$"))[:1]:
        xdo("windowfocus", "--sync", wid)
    return window


def close(window):
    window.terminate()
    window.wait(60)


started = []
try:
    read_fd, write_fd = os.pipe()
    started.append(subprocess.Popen(
        [XVFB, "-displayfd", str(write_fd), "-screen", "0", "1280x900x24", "-nolisten", "tcp"], env={},
        pass_fds=(write_fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    os.close(write_fd)
    display = ":" + os.read(read_fd, 32).decode().strip()
    env = {"PATH": BIN, "HOME": HOME, "XDG_RUNTIME_DIR": RUN, "DISPLAY": display, "NO_AT_BRIDGE": "1",
           "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"], "GDK_BACKEND": "x11",
           "GSETTINGS_BACKEND": "memory", "LANG": "C.UTF-8", "SONA_DEBUG_FOCUS": "1",
           **{n: os.environ.get(n, "") for n in ("GI_TYPELIB_PATH", "XDG_DATA_DIRS")}}

    # ----- no lists: the first line gets them -----
    window = opened()
    check(top(lambda: focus().startswith(FIRST)), "without the lists, the first line of Programs gets them", focus())
    key("Down")
    picks = [focus()]
    key("Down")
    picks.append(focus())
    check("Test Radio" in picks[0] and "not installed" in picks[0] and "not available" not in " ".join(picks),
          "and no pick of Sona's is called unavailable", repr(picks))
    key("Home")
    check(focus().startswith(FIRST), "Home goes back to that line", focus())
    key("Return")
    with open(CALLS) as f:
        asked = wait(lambda: f.read())
    check(asked.count("\n") == 1 and asked.endswith(" repo --confirmed lists\n"),
          "Enter on it runs sona repo lists through the password window", repr(asked))
    check(wait(lambda: "said: This computer has the lists of programs" in log()), "and says that they are there",
          log()[-600:])
    time.sleep(1)
    key("Return")  # OK
    check(top(a_program), "then that line is gone", focus())
    close(window)

    # ----- they come by themselves while the window is open -----
    for what in ("the page, opened again, has them", "Enter on the line that still stands there asks for no password"):
        lists(False)
        window = opened()
        check(top(lambda: focus().startswith(FIRST)), "a computer without the lists again", focus())
        lists(True)
        if "Enter" in what:
            before = len(log())
            key("Return")
            check(wait(lambda: "said: This computer has the lists of Arch's programs now." in log()[before:]
                       or "said: Getting the lists" in log()[before:]) and "Getting" not in log()[before:],
                  what, log()[before:][-600:])
            time.sleep(1)
            key("Return")  # OK
        else:
            leave_and_come_back()
        check(top(a_program), what + ": its first line is a program", focus())
        close(window)

    # ----- Arch's own lists are there, and the one of another source comes later -----
    lists(False)
    lists(True, ("core", "extra"))
    window = opened()
    seen = lines("VLC")
    check(any("VLC" in x for x in seen) and not any("Test Synth" in x or FIRST in x for x in seen),
          "without the list of one source, the programs of the others are there", repr(seen))
    lists(True, ("sona",))
    leave_and_come_back()
    seen = lines("Test Synth")
    check(any("Test Synth" in x for x in seen), "once it came, its programs are there too", repr(seen))
    close(window)

    # ----- a search goes on while the page is left -----
    lists(False)
    window = opened()
    for words in ("synth", "radio"):  # the first one reads the lists (there are none)
        key("ctrl+f")
        wait(lambda: focus() == "Search all software")
        key("ctrl+a")
        xdo("type", words)
        before = len(log())
        if words == "radio":
            open(SLOW, "w").close()
        key("Return")
        if words == "radio":
            leave_and_come_back()
            os.unlink(SLOW)
        said = wait(lambda: [x for x in log()[before:].splitlines() if x.startswith("said: ")
                             and (" program" in x or "missing here" in x)])
        check(said, f"a search for {words} answers" +
              (", though the page was left meanwhile" if words == "radio" else ""), log()[before:][-700:])
        time.sleep(1)
    close(window)
    with open(CALLS) as f:
        check(f.read() == asked, "no password was asked for but the first time")
    check("Traceback" not in log(), "no errors in Sona Manager's output", log()[-3000:])
finally:
    for p in reversed(started):
        if p.poll() is None:
            p.terminate()
            p.wait(10)
if failures:
    print(f"{len(failures)} failed: " + "; ".join(failures))
    sys.exit(1)
print("All Software on Arch: all checks passed.")

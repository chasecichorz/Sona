#!/usr/bin/env python3
"""checks/all-software-page-test.py: Sona Manager's All Software page (the app
store that took the place of Popular Software), on a hidden display:

- "sona gui --tab all-software" opens on it, and "--tab popular" does too;
- the page's Tab stops are named, in order: Software categories, the search
  box, Programs, the buttons, the core packages check box, Install picked
  programs;
- the arrow keys choose a category (Games), Enter goes to its programs, Sona's
  picks first and marked Recommended, then the others (from a small made-up
  nixpkgs); how many is said;
- Made by the Sona team lists the team's programs, and Enter on one says
  what it is, in a window that gets the keyboard;
- a search for a library finds it, though it is in no category;
- Alt+P (Popular Software's letter) and Alt+L go to All Software, and
  Control+J finds it by "app store";
- nothing is installed: no key that installs, removes or tries is pressed.

    env -u DISPLAY -u WAYLAND_DISPLAY dbus-run-session -- \\
        PYTHON checks/all-software-page-test.py SONA-FOLDER XVFB XDOTOOL WORK

PYTHON has GTK 3's pygobject (and GI_TYPELIB_PATH set for it). WORK is an
empty scratch folder. Everything runs on a hidden display of its own (Xvfb
picks a free number), with its own HOME, XDG_CONFIG_HOME, XDG_CACHE_HOME and
XDG_RUNTIME_DIR, on the session bus dbus-run-session gives it, with
NO_AT_BRIDGE=1 (no accessibility bus) and a stand-in spd-say. nixpkgs is not
read: the test puts a small made-up one in the private HOME's cache, which
Sona Manager takes for this system's (it also proves the page works from
what is kept, without nix). xdotool types only into that display. Only the
processes this test started are stopped.
"""

import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time

SONA, XVFB, XDOTOOL, WORK = sys.argv[1:5]
SONA_BIN = os.path.join(SONA, "sona-tools", "sona")

OUT, BIN = os.path.join(WORK, "out"), os.path.join(WORK, "bin")
HOME, RUN = os.path.join(WORK, "home"), os.path.join(WORK, "run")
CACHE = os.path.join(HOME, ".cache")
for folder in (OUT, BIN, HOME, RUN, os.path.join(CACHE, "sona-manager")):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
SAID = os.path.join(OUT, "said")
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({SAID!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)
PATH = BIN + ":" + os.path.dirname(sys.executable) + ":" + os.path.dirname(XDOTOOL)
assert shutil.which("spd-say", path=PATH) == os.path.join(BIN, "spd-say")
for name in ("linda", "orca", "speech-dispatcher"):
    assert shutil.which(name, path=PATH) is None, name
assert not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"), \
    "unset DISPLAY and WAYLAND_DISPLAY first"
assert "/run/user/" not in os.environ.get("DBUS_SESSION_BUS_ADDRESS", "/run/user/"), \
    "run this inside dbus-run-session"

# The made-up nixpkgs, under the key Sona Manager will look for.
os.environ["HOME"] = HOME
loader = importlib.machinery.SourceFileLoader("sona_manager", SONA_BIN)
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
KEY = m.NixSoftware.nixpkgs_key()
assert KEY, "this computer's nixpkgs has no key"
PACKAGES = [
    ["supertux", "0.6.3", "Classic 2D jump'n run sidescroller game"],
    ["zz-test-arcade", "1.0", "Arcade game made up for this test"],
    ["audacity", "3.7", "Sound editor with graphical UI"],
    ["zz-test-player", "1.0", "Plays your music collection"],
    ["libpng", "1.6", "Official reference implementation for the PNG file format"],
    ["python3Packages.zz-test-lib", "1.0", "HTTP library for Python made up for this test"],
    ["hello", "2.12", "Program that produces a familiar, friendly greeting"],
]
INDEX = {
    "supertux": ["pkgs/by-name", "", True, False],
    "zz-test-arcade": ["pkgs/by-name", "Game;ArcadeGame;", True, True],
    "audacity": ["pkgs/by-name", "", True, True],
    "zz-test-player": ["pkgs/by-name", "", True, False],
    "libpng": ["pkgs/by-name", "", False, False],
    "hello": ["pkgs/by-name", "", True, False],
}
with open(os.path.join(CACHE, "sona-manager", "nixpkgs-all.json"), "w") as f:
    json.dump({"key": KEY, "packages": PACKAGES}, f)
with open(os.path.join(CACHE, "sona-manager", "nixpkgs-categories.json"), "w") as f:
    json.dump({"key": KEY, "index": INDEX}, f)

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


try:
    read_fd, write_fd = os.pipe()
    start([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
          {"PATH": PATH}, pass_fds=(write_fd,), stdout=subprocess.DEVNULL,
          stderr=open(os.path.join(OUT, "xvfb.log"), "w"))
    os.close(write_fd)
    number = os.read(read_fd, 32).decode().strip()
    os.close(read_fd)
    assert number.isdigit() and number != "0", f"Xvfb gave display {number!r}"
    display = f":{number}"

    env = {
        "PATH": PATH, "HOME": HOME, "XDG_RUNTIME_DIR": RUN,
        "XDG_CONFIG_HOME": os.path.join(HOME, ".config"),
        "XDG_STATE_HOME": os.path.join(HOME, ".local", "state"),
        "XDG_CACHE_HOME": CACHE,
        "DISPLAY": display, "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
        "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory",
        "LANG": "C.UTF-8", "SONA_DEBUG_FOCUS": "1", "SONA_SW_LIMIT": "3", "XDG_CURRENT_DESKTOP": "Sona",
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.environ.get("XDG_DATA_DIRS", ""),
    }
    for name in ("HOME", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        assert env[name].startswith(WORK), (name, env[name])
    assert "/run/user/" not in env["DBUS_SESSION_BUS_ADDRESS"], env["DBUS_SESSION_BUS_ADDRESS"]

    LOG = os.path.join(OUT, "sona.log")

    def open_manager(tab):
        with open(LOG, "a") as f:
            f.write(f"=== sona gui --tab {tab}\n")
        p = start([sys.executable, "-I", "-B", SONA_BIN, "gui", "--tab", tab], env,
                  stdout=open(LOG, "a"), stderr=subprocess.STDOUT)
        return p

    def log():
        with open(LOG, errors="replace") as f:
            return f.read()

    def focus_lines():
        return [line for line in log().splitlines() if line.startswith("focus:")]

    def xdo(*args):
        subprocess.run([XDOTOOL, *args], env={"DISPLAY": display, "PATH": PATH}, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.3)

    def key(*keys):
        for k in keys:
            xdo("key", "--clearmodifiers", k)

    def typed(text):
        xdo("type", "--delay", "8", text)

    def last_focus():
        lines = focus_lines()
        return lines[-1] if lines else ""

    def name_of(line):
        return line.split("|")[1].strip() if "|" in line else line

    def page_of(line):
        return line.rsplit("page:", 1)[-1].strip() if "page:" in line else ""

    def activate():
        wid = wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^Sona Manager$"],
                                          env={"DISPLAY": display}, capture_output=True,
                                          text=True).stdout.split(), 20)
        if wid:
            xdo("windowactivate", "--sync", wid[0])
            xdo("windowfocus", "--sync", wid[0])
        return wid

    # ----- the old link, --tab popular, lands here -----
    old = open_manager("popular")
    check(wait(lambda: focus_lines(), 40), "Sona Manager opens on the hidden display",
          log()[-2000:])
    # (The page a focus line names is the one before: the focus moves first.)
    check(wait(lambda: "| All Software |" in log(), 10),
          "sona gui --tab popular opens All Software", last_focus())
    stop(old)
    time.sleep(1)

    manager = open_manager("all-software")
    check(wait(lambda: log().count("| All Software |") >= 2, 40),
          "sona gui --tab all-software opens on All Software, its name read", last_focus())
    activate()

    # ----- the Tab stops, from the category's name -----
    seen = []
    for _ in range(12):
        key("Tab")
        seen.append(name_of(last_focus()))
    want_start = ["Recommended: Sona's own picks", "Search all software"]
    check(seen[:2] == want_start, "Tab goes to Software categories, then the search box",
          repr(seen[:3]))
    want_after = ["Install the selected one", "Pick or unpick the selected one",
                  "Remove the selected one", "Try it", "What it needs, and what needs it",
                  "Show core system packages (advanced)", "Install picked programs"]
    check(seen[3:10] == want_after, "then Programs, then the buttons, all named, in order",
          repr(seen))
    check(", Recommended, " in seen[2] or ", Made by the Sona team, " in seen[2],
          "Programs starts with one of Sona's picks, marked", seen[2])
    check(all(page_of(line) == "all-software" for line in focus_lines()[-12:-2]),
          "Tab stays on the page", repr([page_of(x) for x in focus_lines()[-12:]]))

    # ----- browse a category: down to Games, Enter -----
    for _ in range(14):
        if name_of(last_focus()).startswith("Recommended"):
            break
        key("Tab")
    found_games = False
    for _ in range(14):
        key("Down")
        if name_of(last_focus()) == "Games":
            found_games = True
            break
    check(found_games, "the Down arrow goes down Software categories to Games", last_focus())
    before = len(log())
    key("Return")
    got = wait(lambda: "said:" in log()[before:] and ", Recommended, " in last_focus(), 30)
    said = [line for line in log()[before:].splitlines() if line.startswith("said:")]
    check(got, "Enter on Games goes to its programs, a pick of Sona's first",
          repr((said[-3:], last_focus())))
    check(any(" programs." in line or " program." in line for line in said),
          "and says how many", repr(said[-3:]))
    games = []
    more_lines = 0
    for _ in range(40):
        here = name_of(last_focus())
        if here.startswith("Show more: "):
            # Three programs a page in this test (SONA_SW_LIMIT): Enter on the
            # last line shows the next ones, and the keyboard goes to the
            # first new one.
            more_lines += 1
            key("Return")
            time.sleep(1)
            continue
        games.append(here)
        key("Down")
        if name_of(last_focus()) == games[-1]:
            break
    check(more_lines >= 1, "a long list ends in Show more, and Enter on it shows the next programs",
          repr(games))
    picks = [g for g in games if ", Recommended, " in g or ", Made by the Sona team, " in g]
    rest = [g for g in games if ", nixpkgs" in g]
    first_nix = games.index(rest[0]) if rest else len(games)
    check(picks and games[0] in picks and all(g not in picks for g in games[first_nix:]),
          "Sona's picks come first, nixpkgs' after", repr(games))
    check(any(g.startswith("supertux 0.6.3, nixpkgs") for g in rest)
          and any(g.startswith("zz-test-arcade 1.0, nixpkgs") for g in rest),
          "then nixpkgs' games: by its words (supertux) and by its menu entry (zz-test-arcade)",
          repr(rest))
    check(not any("libpng" in g or "hello" in g for g in games), "and nothing that is not a game",
          repr(rest))

    # ----- Made by the Sona team, and Enter on a program -----
    key("shift+Tab", "shift+Tab")
    for _ in range(12):
        if name_of(last_focus()) in ("Games", "Recommended: Sona's own picks") or \
                name_of(last_focus()).startswith("Recommended"):
            break
        key("shift+Tab")
    for _ in range(14):
        if name_of(last_focus()) == "Made by the Sona team":
            break
        key("Up")
    check(name_of(last_focus()) == "Made by the Sona team",
          "Up goes back to Made by the Sona team", last_focus())
    key("Return")
    got = wait(lambda: ", Made by the Sona team, " in last_focus(), 20)
    check(got, "its programs are the team's, marked Made by the Sona team", last_focus())
    program = name_of(last_focus()).split(",")[0]
    before = len(log())
    key("Return")
    got = wait(lambda: "page: None" in last_focus() or "| What " in last_focus()
               or "Looking at what" in log()[before:], 20)
    time.sleep(2)
    check("Traceback" not in log()[before:], "Enter on a team program says what it is",
          log()[before:][-1200:])
    check("Looking at what" in log()[before:], "it says it is looking", log()[before:][-600:])
    window = wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^What .* needs$"],
                                         env={"DISPLAY": display}, capture_output=True,
                                         text=True).stdout.split(), 15)
    check(window and "said: Error" not in log()[before:],
          f"and a window says what {program} is, without an error", log()[before:][-600:])
    key("Escape")
    time.sleep(1)

    # ----- a search finds a library that is in no category -----
    key("ctrl+f")
    check(wait(lambda: name_of(last_focus()) == "Search all software", 5),
          "Control+F goes to the search box", last_focus())
    typed("zz-test-lib")
    before = len(log())
    key("Return")
    got = wait(lambda: "python3Packages.zz-test-lib" in last_focus(), 30)
    check(got, "a search finds the library and reads it", repr((log()[before:][-600:],
                                                                 last_focus())))
    check("library" in last_focus(), "and says it is a library", last_focus())

    # ----- keys that lead here -----
    key("alt+i")
    check(wait(lambda: name_of(last_focus()) == "Installed Programs", 5),
          "Alt+I goes to Installed Programs", last_focus())
    key("alt+p")
    check(wait(lambda: name_of(last_focus()) == "All Software", 5),
          "Alt+P (Popular Software's letter) goes to All Software", last_focus())
    key("alt+i")
    wait(lambda: name_of(last_focus()) == "Installed Programs", 5)
    key("alt+l")
    check(wait(lambda: name_of(last_focus()) == "All Software", 5),
          "Alt+L goes to All Software", last_focus())
    key("alt+i")
    wait(lambda: name_of(last_focus()) == "Installed Programs", 5)
    key("ctrl+j")
    time.sleep(0.8)
    typed("app store")
    time.sleep(0.5)
    key("Return")
    check(wait(lambda: "| All Software |" in last_focus(), 8),
          "Control+J, app store, finds All Software", "\n".join(focus_lines()[-3:]))

    check(manager.poll() is None, "Sona Manager is still running")
    errors = [line for line in log().splitlines() if "Traceback" in line]
    check(not errors, "no errors in Sona Manager's output", log()[-2500:])
finally:
    for p in reversed(started):
        stop(p)

if failures:
    print(f"{len(failures)} FAILED: " + "; ".join(failures))
    sys.exit(1)
print("All Software page checks passed.")

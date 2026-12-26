#!/usr/bin/env python3
"""checks/community-window-test.py: Sona Manager's Community Programs page
on a hidden display, with a catalog in a scratch folder and stand-ins for
nix, gh and spd-say (checks/community-standins.py).

    env -u DISPLAY -u WAYLAND_DISPLAY XDG_RUNTIME_DIR=FOLDER/run HOME=FOLDER/home \\
        dbus-run-session -- PYTHON checks/community-window-test.py XVFB XDOTOOL FOLDER

PYTHON has GTK 3's pygobject (and GI_TYPELIB_PATH set for it), XVFB and
XDOTOOL are the programs, FOLDER an empty scratch folder. The window runs
on a display of its own (Xvfb picks a free number), with its own HOME,
XDG_RUNTIME_DIR and session bus, without the accessibility bus
(NO_AT_BRIDGE=1), and xdotool only ever types on that display. Nothing is
spoken: spd-say is a stand-in, and the window is told no screen reader is
running. Only the processes this test started are stopped.

It proves, from where the keyboard focus goes (SONA_DEBUG_FOCUS=1): Tab
goes search box, list, then each button; every line says it is not
checked by the Sona team; Enter on a program asks the first-time question
and installs it; a program that was taken down is warned about and
removed; and Submit a program goes form, checks, GitHub sign-in (the
one-time code in a read-only box), the pull request, and its address in
a read-only box. And from the Updates page, in a second window: Check for
updates says that a community program has a newer version, also when the
answer to the updates themselves is Not now.
"""

import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

if len(sys.argv) > 1 and sys.argv[1] == "--window":
    # The window itself, in its own process.
    loader = importlib.machinery.SourceFileLoader("sona_manager",
                                                  os.path.join(TOP, "sona-tools", "sona"))
    spec = importlib.util.spec_from_loader("sona_manager", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    # No screen reader here: nothing is said through Speech Dispatcher.
    m.linda_running = m.orca_running = m.cthulhu_running = lambda: False
    if shutil.which("spd-say") != os.path.join(os.environ["STANDIN_BIN"], "spd-say"):
        sys.exit("spd-say is not the stand-in; stopping.")
    C = m.community_module()
    C.is_public = lambda owner, repo: os.path.isdir(
        os.path.join(os.environ["STANDIN_DIR"], "repos", f"{owner}__{repo}"))
    sys.stdout.reconfigure(line_buffering=True)
    # Sona Manager's SONA_DEBUG_FOCUS says where the focus goes in its own
    # window; this says it for its dialogs too, and what each one says.
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    watched = set()

    def dialog_focus(win, widget):
        if widget is not None:
            acc = widget.get_accessible()
            text = widget.get_text() if isinstance(widget, Gtk.Entry) else ""
            print("focus:", acc.get_role().value_nick if acc else "", "|",
                  acc.get_name() if acc else "", "| dialog:", win.get_title() or "",
                  "| text:", text, flush=True)

    def scan():
        for win in Gtk.Window.list_toplevels():
            if isinstance(win, Gtk.Dialog) and win not in watched and win.get_visible():
                watched.add(win)
                words = win.get_property("text") if isinstance(win, Gtk.MessageDialog) else ""
                print("dialog:", win.get_title() or "", "|", words, flush=True)
                win.connect("set-focus", dialog_focus)
                focus = win.get_focus()
                if focus is not None:
                    dialog_focus(win, focus)
        return True
    GLib.timeout_add(150, scan)
    if sys.argv[2:] == ["update"]:
        # GitHub isn't asked, and nothing is installed: the test says Not now.
        m.flake = lambda: "/etc/nixos#sona"
        m.backend.updates = lambda: ["Sona"]
    sys.exit(m.run_gui(tab=(sys.argv[2:] or ["community"])[0]))

XVFB, XDOTOOL, WORK = sys.argv[1:4]
WORK = os.path.abspath(WORK)
HOME = os.path.join(WORK, "home")
RUN = os.path.join(WORK, "run")
SD = os.path.join(WORK, "standins")
BIN = os.path.join(WORK, "bin")
CAT = os.path.join(WORK, "catalog")
for d in (HOME, RUN, SD, BIN, CAT, os.path.join(SD, "repos")):
    os.makedirs(d, exist_ok=True)
os.chmod(RUN, 0o700)
if os.environ.get("XDG_RUNTIME_DIR") != RUN or os.environ.get("HOME") != HOME:
    sys.exit(f"Run this with XDG_RUNTIME_DIR={RUN} and HOME={HOME} (see the top of the file).")
if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") or "DISPLAY" in os.environ:
    sys.exit("Run this under dbus-run-session, without DISPLAY (see the top of the file).")

STANDINS = os.path.join(TOP, "checks", "community-standins.py")
for who in ("nix", "gh"):
    with open(os.path.join(BIN, who), "w") as f:
        f.write(f"#!{sys.executable}\nimport os, sys\n"
                f"os.execv({sys.executable!r}, [{sys.executable!r}, '-I', {STANDINS!r}, "
                f"{who!r}] + sys.argv[1:])\n")
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({os.path.join(WORK, 'said')!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
for who in ("nix", "gh", "spd-say"):
    os.chmod(os.path.join(BIN, who), 0o755)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=2))


HELLO = {"name": "hello-talk", "about": "Says hello aloud", "author": "Pat Example",
         "homepage": "https://github.com/pat/hello-talk", "license": "MIT",
         "source": "https://github.com/pat/hello-talk", "rev": "e" * 40}
write(os.path.join(CAT, "index.json"), {"format": 1, "catalogRev": "1" * 40, "programs": [HELLO]})
write(os.path.join(CAT, "takedowns.json"), {"takedowns": []})
for f in ("flake.nix", "flake.lock", "build.nix"):
    write(os.path.join(CAT, f), "# stand-in\n")
repo = os.path.join(SD, "repos", "pat__my-tool")
write(os.path.join(repo, "LICENSE"), "MIT License\n\nPermission is hereby granted, free of "
      "charge, to any person obtaining a copy of this software")
write(os.path.join(repo, "package.nix"), "{ stdenv }: stdenv.mkDerivation { }\n")

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else f" ({detail})"),
          flush=True)
    if not ok:
        failures.append(what)


# A hidden display of its own.
r_fd, w_fd = os.pipe()
xvfb = subprocess.Popen([XVFB, "-displayfd", str(w_fd), "-screen", "0", "1280x1024x24",
                         "-nolisten", "tcp"], pass_fds=(w_fd,),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.close(w_fd)
number = os.read(r_fd, 20).decode().strip()
os.close(r_fd)
DISPLAY = ":" + number
if not number or DISPLAY == ":0":
    xvfb.terminate()
    sys.exit("Xvfb didn't give a display of its own.")

env = dict(os.environ, DISPLAY=DISPLAY, NO_AT_BRIDGE="1", GTK_A11Y="none",
           SONA_DEBUG_FOCUS="1", STANDIN_DIR=SD, STANDIN_BIN=BIN,
           SONA_COMMUNITY_URL=CAT, SONA_COMMUNITY_FLAKE="path:" + CAT,
           SONA_COMMUNITY_NIX=os.path.join(BIN, "nix"),
           SONA_COMMUNITY_GH=os.path.join(BIN, "gh"),
           XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
           XDG_CACHE_HOME=os.path.join(HOME, ".cache"),
           XDG_STATE_HOME=os.path.join(HOME, ".local", "state"),
           XDG_DATA_HOME=os.path.join(HOME, ".local", "share"),
           PATH=BIN + os.pathsep + os.environ.get("PATH", ""))
env.pop("WAYLAND_DISPLAY", None)
LOG = os.path.join(WORK, "window.log")
log = open(LOG, "w")
window = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--window"], env=env,
                          stdout=log, stderr=subprocess.STDOUT)


def key(*keys):
    assert env["DISPLAY"] == DISPLAY != ":0"
    subprocess.run([XDOTOOL, "key", "--clearmodifiers", *keys], env=env, check=False)
    time.sleep(0.4)


def type_text(text):
    assert env["DISPLAY"] == DISPLAY != ":0"
    subprocess.run([XDOTOOL, "type", "--delay", "20", text], env=env, check=False)
    time.sleep(0.3)


def focus_lines():
    with open(LOG, errors="replace") as f:
        return [line.strip() for line in f if line.startswith(("focus:", "dialog:"))]


def wait(test, seconds=20.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = test()
        if got:
            return got
        time.sleep(0.25)
    return test()


def last_focus():
    lines = focus_lines()
    return lines[-1] if lines else ""


def focus_after(n, words, seconds=20.0):
    """Wait for a focus line after the first n that has words in it."""
    return wait(lambda: next((l for l in focus_lines()[n:] if words in l), None), seconds)


def tab_to(words, most=25):
    for _ in range(most):
        if words in last_focus():
            return True
        key("Tab")
    return words in last_focus()


def profile():
    try:
        with open(os.path.join(SD, "profile.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


try:
    check("the window opens on Community Programs",
          bool(wait(lambda: any("Community Programs" in l for l in focus_lines()), 60)),
          open(LOG).read()[-2000:])
    time.sleep(3)
    # Round the page once with Tab.
    n = len(focus_lines())
    for _ in range(12):
        key("Tab")
    order = [l.split("|")[1].strip() for l in focus_lines()[n:] if l.startswith("focus:")]
    print("Tab order:", order, flush=True)
    want = ["Search community programs", "Install the selected one", "Remove the selected one",
            "Update the selected one", "Update all that have an update", "Open its home page",
            "Read the list again", "Submit a program..."]
    seen = [o for o in order if o in want]
    check("Tab goes search box, list, then each button in order",
          seen[:len(want)] == want or seen[seen.index(want[0]):][:len(want)] == want, order)
    row = next((o for o in order if o.startswith("hello-talk")), "")
    check("Tab reaches the list, between the search box and the buttons",
          bool(row) and order.index(row) == order.index("Search community programs") + 1, order)
    check("the program's line says it is not checked by the Sona team",
          "Community program, not checked by the Sona team" in row, row)

    # Enter on it: the first-time question, then the install.
    check("Tab to the program's line", tab_to("hello-talk"))
    n = len(focus_lines())
    key("Return")
    check("the first install asks, once", bool(focus_after(n, "dialog:  | Community programs are made")),
          focus_lines()[n:])
    n = len(focus_lines())
    key("alt+y")
    check("yes installs it, with the stand-in nix", bool(wait(lambda: "hello-talk" in profile())))
    check("a message says it is installed", bool(focus_after(n, "dialog:  | Installed hello-talk")),
          focus_lines()[n:])
    key("Return")
    time.sleep(1.5)
    check("the line now says Installed", bool(wait(lambda: any(
        "hello-talk" in l and "Installed." in l for l in focus_lines()[n:]) or (
        tab_to("hello-talk") and "Installed." in last_focus()), 10)), last_focus())

    # Taken down: a warning, and an offer to remove it.
    write(os.path.join(CAT, "index.json"), {"format": 1, "catalogRev": "2" * 40, "programs": []})
    write(os.path.join(CAT, "takedowns.json"),
          {"takedowns": [{"name": "hello-talk", "reason": "it sent files away"}]})
    check("Tab to Read the list again", tab_to("Read the list again"))
    n = len(focus_lines())
    key("space")
    check("the taken-down program is warned about, with the reason",
          bool(focus_after(n, "was taken down from Sona Community by its maintainers: it sent")),
          focus_lines()[n:])
    n = len(focus_lines())
    key("alt+y")
    check("yes removes it", bool(wait(lambda: "hello-talk" not in profile())))
    check("a message says it is removed", bool(focus_after(n, "dialog:  | Removed hello-talk")))
    key("Return")
    write(os.path.join(CAT, "index.json"), {"format": 1, "catalogRev": "3" * 40,
                                            "programs": [HELLO]})
    write(os.path.join(CAT, "takedowns.json"), {"takedowns": []})

    # Submit a program.
    check("Tab to Submit a program...", tab_to("Submit a program..."))
    n = len(focus_lines())
    key("space")
    check("the form opens on its name box", bool(focus_after(n, "Name of the program")),
          focus_lines()[n:])
    type_text("my-tool")
    key("Tab")
    type_text("A tool of mine")
    key("Tab")
    type_text("Pat Example")
    key("Tab")
    key("ctrl+a")
    type_text("https://github.com/pat/my-tool")
    key("Tab")
    check("Tab goes through the form's boxes to the branch box",
          "Branch or tag" in last_focus(), last_focus())
    n = len(focus_lines())
    key("Return")
    check("not signed in to GitHub: the Sign in button",
          bool(focus_after(n, "button | Sign in to GitHub", 60)), focus_lines()[n:])
    built = os.path.join(SD, "built.json")
    check("the build was tried with the program's file",
          os.path.exists(built) and json.load(open(built))["name"] == "my-tool")
    n = len(focus_lines())
    key("alt+s")
    got = focus_after(n, "text | One-time code", 60)
    check("the one-time code is in a read-only box", bool(got) and "text: ABCD-1234" in got,
          focus_lines()[n:])
    key("Tab")
    check("Copy the code is after it", "Copy the code" in last_focus(), last_focus())
    calls = open(os.path.join(SD, "calls")).read()
    check("gh auth login --web ran (in a terminal, on the hidden display)",
          '"auth", "login", "--web"' in calls)
    n = len(focus_lines())
    write(os.path.join(SD, "gh-approve"), "")
    check("once signed in, it asks before opening the pull request",
          bool(focus_after(n, "Open a pull request on Sona Community", 40)), focus_lines()[n:])
    key("alt+y")
    n2 = len(focus_lines())
    got = focus_after(n2, "Pull request address", 40)
    check("the pull request's address is in a read-only box",
          bool(got) and "sona-community/pull/7" in got, focus_lines()[n2:])
    pr = os.path.join(SD, "pr.json")
    check("the pull request was opened on sona-community (with the stand-in gh)",
          os.path.exists(pr) and json.load(open(pr))["--repo"] == "sona-linux/sona-community")
    pr_file = os.path.join(SD, "pr-file.json")
    check("with the program's one file",
          os.path.exists(pr_file) and json.load(open(pr_file))["name"] == "my-tool"
          and json.load(open(pr_file))["license"] == "MIT")
    key("Tab")
    check("Open it and Copy it are after the box",
          "Open it" in last_focus() and (key("Tab") or "Copy it" in last_focus()), last_focus())
    key("Escape")

    # The Updates page. A newer version of a community program waits for the
    # person's word, and the updates aren't wanted now: both are said.
    window.terminate()
    window.wait(10)
    write(os.path.join(SD, "profile.json"), {"hello-talk": {"originalUrl": "path:" + CAT}})
    write(os.path.join(HOME, ".local", "state", "sona", "community.json"),
          {"installed": {"hello-talk": {"rev": "d" * 40}}})
    n = len(focus_lines())
    window = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--window", "update"],
                              env=env, stdout=log, stderr=subprocess.STDOUT)
    check("a window opens on Updates", bool(focus_after(n, "Updates", 60)),
          open(LOG).read()[-2000:])
    time.sleep(3)
    check("Tab to Check for updates", tab_to("Check for updates"), last_focus())
    n = len(focus_lines())
    key("space")
    check("it asks about the updates", bool(focus_after(n, "| Updates are available.")),
          focus_lines()[n:])
    n = len(focus_lines())
    key("alt+n")
    got = focus_after(n, "| The updates were not installed.") or ""
    check("Not now: what waits for the person's word is said too",
          "press Install pending updates" in got and "Sona Community has a newer version of "
          "hello-talk. You can update it in Sona Manager, Community Programs." in got,
          focus_lines()[n:])
    key("Return")
    said = open(os.path.join(WORK, "said")).read() if os.path.exists(
        os.path.join(WORK, "said")) else ""
    check("nothing went to Speech Dispatcher", said == "", said)
finally:
    window.terminate()
    try:
        window.wait(10)
    except subprocess.TimeoutExpired:
        window.kill()
    xvfb.terminate()
    xvfb.wait(10)
    log.close()

if failures:
    print(f"\n{len(failures)} FAILED. The window's own output: {LOG}")
    sys.exit(1)
print("\nAll Community Programs window tests passed.")

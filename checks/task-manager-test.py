# checks/task-manager-test.py: Sona Task Manager (sona-tools/sona-task-manager)
# on a hidden display: stand-in programs with windows are listed, End task
# ends one, a stand-in that will not end is said to be still running and
# Force close stops it (and the helper it started), a stand-in that stops
# answering is "not responding", a stand-in named like the screen reader is
# refused, and a program without a window is listed and ended in the
# Background programs tab. The selected line stays where it is while the
# list is brought up to date.
#
#     dbus-run-session -- python3 checks/task-manager-test.py TASK-MANAGER XVFB XDOTOOL FOLDER [wm=MARCO]
#
# TASK-MANAGER is the sona-task-manager program (run with this Python,
# which needs pygobject3, GTK 3 and python-xlib), XVFB and XDOTOOL the
# programs, FOLDER an empty scratch folder. Everything runs on a hidden
# display of its own (Xvfb picks a free number), with its own HOME and
# XDG_RUNTIME_DIR, on the session bus dbus-run-session gives it. Nothing is
# spoken (spd-say is a stand-in), no screen reader is started, and only
# the stand-ins this test started are ended. flake.nix runs it in the
# build's sandbox (checks.task-manager), where nothing else is running.

import os
import signal
import subprocess
import sys
import time
import importlib.machinery
import importlib.util

TM, XVFB, XDOTOOL, WORK = sys.argv[1:5]
WM = next((a[3:] for a in sys.argv[5:] if a.startswith("wm=")), None)

OUT = os.path.join(WORK, "out")
BIN = os.path.join(WORK, "bin")
READER_DIR = os.path.join(WORK, "reader")
for folder in (OUT, BIN, READER_DIR, os.path.join(WORK, "home"), os.path.join(WORK, "run")):
    os.makedirs(folder, exist_ok=True)
os.chmod(os.path.join(WORK, "run"), 0o700)
LOG = os.path.join(OUT, "task-manager.log")

with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({os.path.join(OUT, 'said')!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)

# The stand-in programs: one GTK window each.
#   plain     closes when asked (End task)
#   stubborn  ignores Alt+F4 and SIGTERM, and starts a helper of its own
#             kind that ignores SIGTERM too
#   hang      stops answering (its main loop sleeps) on SIGUSR1
APP = r'''
import os, signal, subprocess, sys, time
title, mode, out = sys.argv[1:4]
if mode == "child":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    while True:
        time.sleep(1)
import gi
from gi.repository import GLib
GLib.set_prgname(title)
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
w = Gtk.Window(title=title)
w.set_default_size(240, 120)
w.add(Gtk.Label(label=title))
if mode == "stubborn":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    w.connect("delete-event", lambda *a: True)
    child = subprocess.Popen([sys.executable, "-I", "-B", sys.argv[0], title, "child", out])
    with open(os.path.join(out, "stubborn-child"), "w") as f:
        f.write(str(child.pid))
else:
    w.connect("destroy", Gtk.main_quit)
if mode == "hang":
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (time.sleep(600), True)[1])
w.show_all()
Gtk.main()
'''
app = os.path.join(WORK, "standin-app")
with open(app, "w") as f:
    f.write(APP)
# Named as Linda's program is: python3 runs a file called linda.
reader_app = os.path.join(READER_DIR, "linda")
with open(reader_app, "w") as f:
    f.write(APP)

failures = []
count = 0


def check(name, ok, detail=""):
    global count
    count += 1
    if not ok:
        failures.append(f"{name} {detail}".strip())
        print(f"FAIL: {name} {detail}", flush=True)
    else:
        print(f"ok: {name}", flush=True)


def wait(test, seconds=15.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = test()
        if got:
            return got
        time.sleep(0.2)
    return test()


# ----- the parts that need no display -----

loader = importlib.machinery.SourceFileLoader("sona_task_manager", TM)
spec = importlib.util.spec_from_loader("sona_task_manager", loader)
tm = importlib.util.module_from_spec(spec)
loader.exec_module(tm)


class FakeProc:
    def __init__(self, pid, ppid, cmdline, comm, exe=""):
        self.pid, self.ppid, self.cmdline, self.comm, self.exe = pid, ppid, cmdline, comm, exe
        self.name = tm.normal_name(tm.program_word(cmdline, comm)) or tm.normal_name(comm)
        self.label = tm.shown_name(tm.program_word(cmdline, comm)) or tm.shown_name(comm)


fakes = {p.pid: p for p in (
    FakeProc(100, 1, ["/nix/store/x-python3/bin/python3", "-I", "-B",
                      "/nix/store/x-linda/share/linda/linda.py"], "python3.13"),
    FakeProc(101, 100, ["/nix/store/x-python3/bin/python3", "-I", "-c", "import json"],
             "python3.13"),
    FakeProc(102, 1, ["/x/bin/python3", "/x/bin/.sona-session-wrapped"], "python3.14"),
    FakeProc(103, 102, ["/run/current-system/sw/bin/marco"], ".marco-wrapped",
             "/nix/store/x-marco/bin/.marco-wrapped"),
    FakeProc(104, 1, ["/x/libexec/speech-dispatcher-modules/sd_openevv", "x.conf"],
             "sd_openevv"),
    FakeProc(105, 102, ["nano", "linda.txt"], "nano"),
    FakeProc(106, 102, ["/x/bin/firefox"], "firefox"),
    FakeProc(107, 106, ["/x/bin/firefox", "-contentproc"], "Isolated Web Co",
             "/x/bin/firefox"),
    FakeProc(108, 106, ["/x/bin/bash"], "bash"),
    FakeProc(109, 1, ["/x/bin/orca", "--replace"], "orca"),
    FakeProc(110, 1, ["pipewire"], "pipewire"),
    FakeProc(111, 1, ["/x/libexec/at-spi-bus-launcher"], ".at-spi-bus-lau",
             "/x/libexec/.at-spi-bus-launcher-wrapped"),
    FakeProc(112, 1, ["/usr/lib/systemd/systemd", "--user"], "systemd"),
)}
reason = tm.protected_reason
check("Linda (python3 running linda.py) is protected",
      "screen reader" in (reason(fakes, 100) or ""), repr(reason(fakes, 100)))
check("Linda's own helper is protected", "linda" in (reason(fakes, 101) or "").lower(),
      repr(reason(fakes, 101)))
check("sona-session (a Nix wrapper run by python3) is protected",
      reason(fakes, 102) == tm.DESKTOP, repr(reason(fakes, 102)))
check("Marco is protected", reason(fakes, 103) == tm.DESKTOP, repr(reason(fakes, 103)))
check("a Speech Dispatcher voice is protected", reason(fakes, 104) == tm.SPEECH)
check("Orca, PipeWire, the accessibility bus and systemd --user are protected",
      all(reason(fakes, p) for p in (109, 110, 111, 112)))
check("a program that only has linda in its words is not", reason(fakes, 105) is None)
check("Firefox is not protected", reason(fakes, 106) is None)
check("Force close takes a program's own helpers with it, not others",
      sorted(tm.same_program_tree(fakes, 106)) == [106, 107],
      repr(tm.same_program_tree(fakes, 106)))
check("memory in words", tm.plain_memory(150 * 1024 * 1024) == "memory 150 megabytes"
      and tm.plain_memory(3 * 1024 ** 3).endswith("3.0 gigabytes"))
check("only this account's programs are read",
      all(p.uid == os.getuid() for p in tm.read_procs().values()))

# ----- the window, on a hidden display -----

started = []


def start(args, **kw):
    p = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, **kw)
    started.append(p)
    return p


read_fd, write_fd = os.pipe()
xvfb = subprocess.Popen([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1024x768x24",
                         "-nolisten", "tcp"], pass_fds=(write_fd,),
                        stdout=subprocess.DEVNULL, stderr=open(os.path.join(WORK, "xvfb.log"), "w"))
os.close(write_fd)
number = os.read(read_fd, 32).decode().strip()
os.close(read_fd)
if not number.isdigit():
    print("Xvfb did not start", file=sys.stderr)
    sys.exit(1)

env = {
    "PATH": BIN + ":" + os.path.dirname(sys.executable) + ":" + os.environ.get("PATH", ""),
    "HOME": os.path.join(WORK, "home"),
    "XDG_RUNTIME_DIR": os.path.join(WORK, "run"),
    "XDG_CONFIG_HOME": os.path.join(WORK, "home", ".config"),
    "DISPLAY": f":{number}",
    "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
    "NO_AT_BRIDGE": "1",
    "GDK_BACKEND": "x11",
    "GTK_A11Y": "none",
    "GSETTINGS_BACKEND": "memory",
    "LANG": "C.UTF-8",
    "SONA_TASK_MANAGER_LOG": LOG,
}
for name in ("GI_TYPELIB_PATH", "PYTHONPATH", "XDG_DATA_DIRS", "GDK_PIXBUF_MODULE_FILE"):
    if name in os.environ:
        env[name] = os.environ[name]
# (Xvfb took a display number nobody else had: in the build's sandbox,
# which has a display folder of its own, that is often :0.)
found = subprocess.run(["sh", "-c", "command -v spd-say"], env=env, capture_output=True,
                       text=True).stdout.strip()
check("the stand-in spd-say is the one found", found == os.path.join(BIN, "spd-say"), found)
if failures:
    print("Stopping: the test is not set up safely.")
    xvfb.terminate()
    sys.exit(1)


def lines(prefix):
    try:
        with open(LOG, encoding="utf-8") as f:
            return [ln[len(prefix):].strip() for ln in f.read().splitlines()
                    if ln.startswith(prefix)]
    except OSError:
        return []


def last(prefix):
    got = lines(prefix)
    return got[-1] if got else ""


def row(prefix, title):
    """The line of the list that names this title."""
    return next((r for r in last(prefix).split(" | ") if title in r), "")


def keys(*names):
    for name in names:
        subprocess.run([XDOTOOL, "key", "--clearmodifiers", name], env=env, check=False)
        time.sleep(0.3)


def select(title, tries=40):
    """Moves down the list to the line with this title."""
    keys("Home")
    for _ in range(tries):
        if title in last("selected:"):
            return True
        keys("Down")
    return title in last("selected:")


def status_since(n, *words, seconds=15.0):
    def got():
        new = lines("status:")[n:]
        return next((s for s in new if all(w in s for w in words)), None)
    return wait(got, seconds)


def windows_named(name):
    out = subprocess.run([XDOTOOL, "search", "--onlyvisible", "--name", name], env=env,
                         capture_output=True, text=True).stdout.split()
    return out


tm_log = open(os.path.join(WORK, "task-manager.out"), "w")
try:
    if WM:
        wm_log = open(os.path.join(WORK, "wm.log"), "w")
        start([WM, "--no-composite"] if WM.endswith("marco") else [WM],
              stdout=wm_log, stderr=wm_log)
        time.sleep(2)
    app_log = open(os.path.join(WORK, "apps.log"), "w")
    plain = start([sys.executable, "-I", "-B", app, "Plain stand-in", "plain", OUT],
                  stdout=app_log, stderr=app_log)
    stubborn = start([sys.executable, "-I", "-B", app, "Stubborn stand-in", "stubborn", OUT],
                     stdout=app_log, stderr=app_log)
    hang = start([sys.executable, "-I", "-B", app, "Hanging stand-in", "hang", OUT],
                 stdout=app_log, stderr=app_log)
    reader = start([sys.executable, "-I", "-B", reader_app, "Stand-in reader", "plain", OUT],
                   stdout=app_log, stderr=app_log)
    sleeper = start(["sleep", "600"])
    for title in ("Plain stand-in", "Stubborn stand-in", "Hanging stand-in", "Stand-in reader"):
        check(f"{title} has a window", wait(lambda: windows_named(f"^{title}$")))
    child = int(wait(lambda: open(os.path.join(OUT, "stubborn-child")).read()
                     if os.path.exists(os.path.join(OUT, "stubborn-child")) else "") or 0)

    # The program the person was in is the line chosen first.
    stub_window = windows_named("^Stubborn stand-in$")
    if stub_window:
        subprocess.run([XDOTOOL, "windowactivate", "--sync", stub_window[0]], env=env,
                       check=False)
        time.sleep(1)
    window = start([sys.executable, TM], stdout=tm_log, stderr=tm_log)
    shown = wait(lambda: windows_named("^Task Manager$"))
    check("the Task Manager window opens", shown)
    if not shown:
        raise RuntimeError("no window")
    subprocess.run([XDOTOOL, "windowactivate", "--sync", shown[0]], env=env, check=False)
    time.sleep(1)
    check("it opens on the program that was in front",
          wait(lambda: "Stubborn stand-in" in last("selected:"), 5), last("selected:"))

    every = ("Plain stand-in", "Stubborn stand-in", "Hanging stand-in", "Stand-in reader")
    check("every stand-in is listed in Programs",
          wait(lambda: all(t in last("programs:") for t in every)), last("programs:"))
    check("the Task Manager lists itself", "Task Manager" in last("programs:"))
    check("a line says the memory it uses", "memory" in row("programs:", "Plain stand-in"),
          row("programs:", "Plain stand-in"))
    check("the processor is said after a refresh",
          wait(lambda: "processor" in row("programs:", "Plain stand-in")),
          row("programs:", "Plain stand-in"))
    check("a program that answers is not 'not responding'",
          "not responding" not in row("programs:", "Plain stand-in"))

    # A second Control+Shift+Escape: the same window, brought forward.
    again = start([sys.executable, TM], stdout=tm_log, stderr=tm_log)
    check("opened again, the second one hands over and ends",
          wait(lambda: again.poll() is not None) and again.returncode == 0, repr(again.poll()))
    check("there is still one Task Manager window", len(windows_named("^Task Manager$")) == 1)

    # Stops answering.
    os.kill(hang.pid, signal.SIGUSR1)
    check("a program that stops answering is 'not responding'",
          wait(lambda: "not responding" in row("programs:", "Hanging stand-in"), 25),
          row("programs:", "Hanging stand-in"))

    # End task on the plain one: it closes.
    check("the plain stand-in can be selected", select("Plain stand-in"), last("selected:"))
    n = len(lines("status:"))
    keys("Delete")
    check("Delete: it is asked to close", status_since(n, "Asking", "Plain stand-in"))
    check("and it has ended, said", status_since(n, "Plain stand-in has ended"),
          repr(lines("status:")[n:]))
    check("the plain stand-in has really ended", wait(lambda: plain.poll() is not None))
    check("its line is gone", wait(lambda: "Plain stand-in" not in last("programs:")),
          last("programs:"))

    # The stubborn one: still running, then Force close.
    check("the stubborn stand-in can be selected", select("Stubborn stand-in"),
          last("selected:"))
    n = len(lines("status:"))
    keys("Delete")
    check("after five seconds: still running, and Force close offered",
          status_since(n, "Stubborn stand-in is still running", "Force close", seconds=12),
          repr(lines("status:")[n:]))
    check("the stubborn stand-in is still there", stubborn.poll() is None)
    keys("Delete")
    check("End task again asks it to stop",
          status_since(n, "Asking Stubborn stand-in to stop", seconds=5),
          repr(lines("status:")[n:]))
    check("and says again that it is still running",
          wait(lambda: len([s for s in lines("status:")[n:] if "still running" in s]) >= 2, 12),
          repr(lines("status:")[n:]))
    n = len(lines("status:"))
    keys("shift+Delete")
    check("Shift+Delete force closes it, said",
          status_since(n, "Stubborn stand-in was force closed"), repr(lines("status:")[n:]))
    check("the stubborn stand-in has stopped", wait(lambda: stubborn.poll() is not None))
    check("and the helper it started too", child and wait(lambda: not tm.alive(child)),
          repr(child))

    # The one that does not answer: Alt+E asks it to stop at once.
    check("the hanging stand-in can be selected", select("Hanging stand-in"),
          last("selected:"))
    n = len(lines("status:"))
    keys("alt+e")
    check("Alt+E on a program that does not answer asks it to stop",
          status_since(n, "Asking Hanging stand-in to stop"), repr(lines("status:")[n:]))
    check("and it has ended", wait(lambda: hang.poll() is not None))

    # The screen reader is refused.
    check("the stand-in reader can be selected", select("Stand-in reader"),
          last("selected:"))
    n = len(lines("status:"))
    keys("Delete")
    check("End task on a program named linda says why not",
          status_since(n, "is not ended", "screen reader"), repr(lines("status:")[n:]))
    keys("shift+Delete")
    check("Force close too", wait(lambda: len([s for s in lines("status:")[n:]
                                              if "screen reader" in s]) >= 2))
    time.sleep(6)
    check("the stand-in reader is still running", reader.poll() is None)
    check("the selected line stayed where it was through the refreshes",
          "Stand-in reader" in last("selected:"), last("selected:"))
    check("its line is still there", "Stand-in reader" in last("programs:"))

    # Background programs.
    keys("alt+b")
    check("Alt+B: the Background programs tab, with a program with no window",
          wait(lambda: "sleep" in last("background:")), last("background:"))
    check("the X server is listed there too", "xvfb" in last("background:").lower(),
          last("background:"))
    check("a background line says memory and processor",
          "memory" in row("background:", "sleep") and
          wait(lambda: "processor" in row("background:", "sleep")),
          row("background:", "sleep"))
    check("the sleeper can be selected", select("sleep"), last("selected:"))
    n = len(lines("status:"))
    keys("Delete")
    check("Delete ends it, said", status_since(n, "sleep has ended"),
          repr(lines("status:")[n:]))
    check("the sleeper has ended", wait(lambda: sleeper.poll() is not None))

    keys("Escape")
    check("Escape closes the Task Manager", wait(lambda: window.poll() is not None))
finally:
    for p in reversed(started):
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
    xvfb.terminate()
    xvfb.wait(5)
    tm_log.close()

if failures:
    for name in ("task-manager.out", "apps.log", "wm.log"):
        path = os.path.join(WORK, name)
        if os.path.exists(path):
            print(f"--- {name}:\n" + open(path).read())
    if os.path.exists(LOG):
        print("--- the Task Manager's log:\n" + open(LOG).read()[-6000:])
    print(f"{len(failures)} of {count} checks failed.")
    sys.exit(1)
print(f"All {count} Task Manager checks passed.")

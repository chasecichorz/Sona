# checks/restart-after-update-test.py: after an update, the new versions in
# use at once (sona-tools/sona, restart_after_update), without a virtual
# machine or a desktop.
#
#     python3 checks/restart-after-update-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# The processes, the store, the screen and every program that would start or
# stop something (gdbus, systemctl, sona-reader, spd-say) are stand-ins in a
# scratch folder; nothing real is read, started or stopped.
#
# What it proves:
#   - Which program a process runs: a wrapped Python program, a shell script
#     started by a path that moves with each update (the file it keeps
#     open), a program of its own; code on the command line is none.
#   - Newer or not, on NixOS: another place in the store is a new version for
#     the screen reader and open programs; for a background helper only a
#     real change counts (the file or its launcher, apart from the store
#     hashes). On Arch: the file was replaced since the process started.
#   - Which process is the screen reader (not "linda -k").
#   - The plan: the screen reader running an older version; helpers to start
#     again through the Sona session or their service, and ones that can't
#     be (another desktop's); what must wait for the next log in (the sound
#     system, Speech Dispatcher, the window manager); open programs with a
#     newer version, by their menu entry's name; a helper with a window open
#     counts as an open program; Postroom's window is a program, its
#     background check a helper.
#   - Doing it: helpers started again quietly; the screen reader says it is
#     restarting, then sona-reader restart-running; one that does not come
#     back is started once more, and then Speech Dispatcher says what to
#     do; one the person quit is never started; with someone typing for too
#     long it is left, with the advice; an older sona-reader still works;
#     with the switch off nothing is started, and the advice is said.
#   - Restart them now: a program is asked to close, and started again
#     with its new version once it closed; one that stays open is left.
#   - Recent Changes shows what was started again with the update's change.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="restart-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
HOME = os.path.join(scratch, "home")
os.makedirs(HOME)
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local", "state"),
                  XDG_RUNTIME_DIR=os.path.join(scratch, "run"))
os.makedirs(os.environ["XDG_RUNTIME_DIR"], mode=0o700)
for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
    os.environ.pop(name, None)

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else f"  ({detail})"))
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


m = load("sona_manager", os.path.join(TOP, "sona-tools", "sona"))

# ----- a made-up store -----

STORE = os.path.join(scratch, "store") + "/"
m.STORE_DIR = STORE
m.STORE_ITEM_PATH = re.compile("^" + re.escape(STORE) + r"[0-9a-z]{32}-[^/]+")
m.STORE_HASH = re.compile(re.escape(STORE).encode() + rb"[0-9a-z]{32}-")
counter = [0]


def item(name):
    """A new place in the made-up store for a package."""
    counter[0] += 1
    path = STORE + f"{counter[0]:032d}"[-32:].replace("0", "a") + "-" + name
    os.makedirs(path)
    return path


def put(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)
    return path


def wrapped(pkg, name, body, env="python3-3.14-env"):
    """A Python program as Nix wraps it: bin/NAME, a launcher that names the
    store, and bin/.NAME-wrapped, the program."""
    put(f"{pkg}/bin/.{name}-wrapped", f"#!{STORE}{'b' * 32}-{env}/bin/python3\n{body}\n")
    put(f"{pkg}/bin/{name}", f"launcher for {pkg}/bin/.{name}-wrapped\n")
    return f"{pkg}/bin/.{name}-wrapped"


INSTALLED = os.path.join(scratch, "sw-bin")
os.makedirs(INSTALLED)


def install(name, path):
    link = os.path.join(INSTALLED, name)
    if os.path.lexists(link):
        os.remove(link)
    os.symlink(path, link)


os.environ["SONA_INSTALLED_PATH"] = INSTALLED
UID = os.getuid()
PROC = os.path.join(scratch, "proc")


def proc(pid, argv, exe="", ppid=1, uid=UID, cgroup="/user.slice/session-2.scope", tty=False,
         started=1000.0, fds=()):
    where = os.path.join(PROC, str(pid))
    os.makedirs(os.path.join(where, "fd"), exist_ok=True)
    for i, target in enumerate(fds):
        os.symlink(target, os.path.join(where, "fd", str(250 + i)))
    return {"pid": pid, "ppid": ppid, "uid": uid, "argv": argv, "exe": exe, "tty": tty,
            "cgroup": cgroup, "dir": where, "started": started}


PY = f"{STORE}{'c' * 32}-python3-3.14.10/bin/python3.14"
BASH = f"{STORE}{'d' * 32}-bash-5.3/bin/bash"

# ----- which program a process runs -----

tray_a = item("sona-tray-1")
tray_file = wrapped(tray_a, "sona-tray", "print('tray one')")
reader_a = item("sona-reader")
put(f"{reader_a}/bin/sona-reader", "#!/bin/bash\necho guard one\n")
p = proc(10, [PY, tray_file, "daemon"], exe=PY)
check("a wrapped Python program is known by its name", m.program_file(p) == ("sona-tray", tray_file),
      m.program_file(p))
p = proc(11, [BASH, "/run/current-system/sw/bin/sona-reader", "guard"], exe=BASH,
         fds=[f"{reader_a}/bin/sona-reader"])
check("a shell script started through a moving path: the file it has open",
      m.program_file(p) == ("sona-reader", f"{reader_a}/bin/sona-reader"), m.program_file(p))
sx = item("sxhkd-0.6")
put(f"{sx}/bin/sxhkd", "binary sxhkd one")
p = proc(12, ["/run/current-system/sw/bin/sxhkd", "-c", "/etc/sona/keys"], exe=f"{sx}/bin/sxhkd")
check("a program of its own: the program the kernel started",
      m.program_file(p) == ("sxhkd", f"{sx}/bin/sxhkd"), m.program_file(p))
check("code on the command line is no program",
      m.program_file(proc(13, [PY, "-I", "-c", "import x"], exe=PY)) is None)

# ----- newer or not (NixOS) -----

m.on_arch = lambda: False
install("sona-tray", f"{tray_a}/bin/sona-tray")
p = proc(20, [PY, tray_file, "daemon"], exe=PY)
check("the same place in the store: not newer", not m.program_changed(p))
tray_b = item("sona-tray-1")
wrapped(tray_b, "sona-tray", "print('tray one')")
install("sona-tray", f"{tray_b}/bin/sona-tray")
check("only the store hash moved: a helper is not started again", not m.program_changed(p))
check("only the store hash moved: for the screen reader or a program, newer",
      m.program_changed(p, strict=True))
tray_c = item("sona-tray-1")
wrapped(tray_c, "sona-tray", "print('tray two')")
install("sona-tray", f"{tray_c}/bin/sona-tray")
check("the program itself changed: newer", m.program_changed(p))
tray_d = item("sona-tray-1")
wrapped(tray_d, "sona-tray", "print('tray one')", env="python3-3.15-env")
install("sona-tray", f"{tray_d}/bin/sona-tray")
check("its Python changed version: newer", m.program_changed(p))
install("sona-tray", f"{tray_a}/bin/sona-tray")
os.remove(os.path.join(INSTALLED, "sona-tray"))
check("a program no longer installed: nothing to start again", not m.program_changed(p))
install("sona-tray", f"{tray_a}/bin/sona-tray")

# ----- newer or not (Arch) -----

m.on_arch = lambda: True
arch = os.path.join(scratch, "usr-bin")
put(os.path.join(arch, "sona-notify"), "#!/usr/bin/python3\nprint(1)\n")
APY = put(os.path.join(arch, "python3.14"), "python")
now = time.time()
p = proc(30, ["/usr/bin/python3", os.path.join(arch, "sona-notify"), "daemon"],
         exe=APY, started=now + 5)
check("Arch: started after its file was written: not newer", not m.program_changed(p))
p["started"] = now - 60
check("Arch: its file was written after it started: newer", m.program_changed(p))
p = proc(31, ["/usr/bin/python3", os.path.join(arch, "sona-notify")],
         exe=APY + " (deleted)", started=now + 5)
check("Arch: its Python was replaced: newer", m.program_changed(p))
p = proc(32, ["/usr/bin/python3", os.path.join(arch, "gone")], exe=APY,
         started=now + 5)
check("Arch: its file is gone: newer", m.program_changed(p))
m.on_arch = lambda: False

# ----- which is the screen reader -----

linda_a = item("linda-2026.3.1")
put(f"{linda_a}/share/linda/linda.py", "linda one")
put(f"{linda_a}/bin/linda", "launcher")
install("linda", f"{linda_a}/bin/linda")
LPY = f"{STORE}{'e' * 32}-python3-3.13-env/bin/python3"
linda_p = proc(40, [LPY, "-I", "-B", f"{linda_a}/share/linda/linda.py"], exe=LPY)
check("Linda is the screen reader", m.reader_of(linda_p) == "linda")
check("linda -k, asking whether Linda runs, is not",
      m.reader_of(proc(41, [LPY, "-I", "-B", f"{linda_a}/share/linda/linda.py", "-k"], exe=LPY))
      is None)
orca_a = item("orca-49")
wrapped(orca_a, "orca", "orca")
check("Orca is the screen reader",
      m.reader_of(proc(42, [PY, f"{orca_a}/bin/.orca-wrapped", "--replace"], exe=PY)) == "orca")

# ----- the plan -----

session_a = item("sona-manager-1")
session_file = wrapped(session_a, "sona-session", "session one")
notify_file = wrapped(session_a, "sona-notify", "notify one")
switch_file = wrapped(session_a, "sona-switch", "switch one")
desktop_file = wrapped(session_a, "sona-desktop", "desktop one")
settings_file = wrapped(session_a, "sona-settings", "settings one")
pw_a = item("pipewire-1.6")
put(f"{pw_a}/bin/pipewire", "pipewire one")
marco_a = item("marco-1.28")
put(f"{marco_a}/bin/marco", "marco one")
post_a = item("postroom-1")
post_file = wrapped(post_a, "postroom", "postroom one")
app_a = item("calculator-1")
put(f"{app_a}/bin/gnome-calculator", "calculator one")
same_a = item("editor-1")
put(f"{same_a}/bin/pluma", "editor one")
mate_a = item("mate-session-1")
put(f"{mate_a}/bin/mate-session", "mate one")
mic_a = item("sona-mic-1")
mic_file = wrapped(mic_a, "sona-mic-effects", "mic one")

# The newer system: Linda, the tray, notifications and PipeWire changed; the
# switcher only moved in the store; the calculator and Postroom are new
# builds; the editor is the same.
session_b = item("sona-manager-1")
wrapped(session_b, "sona-session", "session one")
wrapped(session_b, "sona-notify", "notify two")
wrapped(session_b, "sona-switch", "switch one")
wrapped(session_b, "sona-desktop", "desktop two")
wrapped(session_b, "sona-settings", "settings one")
for name in ("sona-session", "sona-notify", "sona-switch", "sona-desktop", "sona-settings"):
    install(name, f"{session_b}/bin/{name}")
tray_new = item("sona-tray-1")
wrapped(tray_new, "sona-tray", "print('tray two')")
install("sona-tray", f"{tray_new}/bin/sona-tray")
linda_b = item("linda-2026.3.1")
put(f"{linda_b}/share/linda/linda.py", "linda one")
put(f"{linda_b}/bin/linda", "launcher")
install("linda", f"{linda_b}/bin/linda")
pw_b = item("pipewire-1.7")
put(f"{pw_b}/bin/pipewire", "pipewire two")
install("pipewire", f"{pw_b}/bin/pipewire")
install("marco", f"{marco_a}/bin/marco")
post_b = item("postroom-1")
wrapped(post_b, "postroom", "postroom two")
install("postroom", f"{post_b}/bin/postroom")
app_b = item("calculator-1")
put(f"{app_b}/bin/gnome-calculator", "calculator one")
install("gnome-calculator", f"{app_b}/bin/gnome-calculator")
install("pluma", f"{same_a}/bin/pluma")
mic_b = item("sona-mic-1")
wrapped(mic_b, "sona-mic-effects", "mic two")
install("sona-mic-effects", f"{mic_b}/bin/sona-mic-effects")

SESSION = 100
procs = [
    proc(SESSION, [PY, session_file], exe=PY),
    proc(101, [PY, tray_file, "daemon"], exe=PY, ppid=SESSION),
    proc(102, [PY, notify_file, "daemon", "--replace"], exe=PY, ppid=SESSION),
    proc(103, [PY, switch_file, "daemon"], exe=PY, ppid=SESSION),
    proc(104, [f"{pw_a}/bin/pipewire"], exe=f"{pw_a}/bin/pipewire",
         cgroup="/user.slice/user-1000.slice/user@1000.service/session.slice/pipewire.service"),
    proc(105, [f"{marco_a}/bin/marco"], exe=f"{marco_a}/bin/marco", ppid=SESSION),
    proc(106, [PY, desktop_file], exe=PY, ppid=SESSION),
    proc(107, [PY, settings_file, "daemon"], exe=PY, ppid=SESSION),
    proc(108, [LPY, "-I", "-B", f"{linda_a}/share/linda/linda.py"], exe=LPY),
    proc(109, [PY, post_file, "--background"], exe=PY, ppid=SESSION),
    proc(110, [f"{app_a}/bin/gnome-calculator"], exe=f"{app_a}/bin/gnome-calculator"),
    proc(111, [f"{same_a}/bin/pluma", "notes.txt"], exe=f"{same_a}/bin/pluma"),
    proc(112, [PY, mic_file], exe=PY,
         cgroup="/user.slice/user-1000.slice/user@1000.service/app.slice/sona-mic-effects.service"),
    # Someone else's: never looked at.
    proc(113, [PY, tray_file, "daemon"], exe=PY, uid=UID + 1),
]
windows = {0x400001: 106, 0x500001: 110, 0x600001: 111}
entries = {"gnome-calculator": {"label": "Calculator", "exec": ["gnome-calculator"]}}
plan = m.after_update_plan(procs, windows=windows, entries=lambda: entries)
print("     plan:", {k: v for k, v in plan.items() if k != "apps"},
      [a["label"] for a in plan["apps"]])
check("the plan: Linda runs an older version", plan["reader"] == "linda" and
      plan["reader_running"] == "linda")
helpers = {h["name"]: h for h in plan["helpers"]}
check("the plan: the tray, notifications and Postroom's check are started again, by the session",
      set(helpers) == {"sona-tray", "sona-notify", "postroom"}
      and all(h["how"] == "session" for h in helpers.values()), helpers)
check("the plan: the window switcher only moved in the store, so it is left",
      "sona-switch" not in helpers)
check("the plan: someone else's tray is not this person's", all(h["pid"] != 113 for h in helpers.values()))
check("the plan: the sound system, the Desktop and the microphone effects wait for the next log in",
      set(plan["later"]) == {"the sound system", "the Desktop", "the microphone effects"},
      plan["later"])
check("the plan: the window manager and the settings did not change, so they are not named",
      "the window manager" not in plan["later"] and "the desktop's settings" not in plan["later"])
apps = {a["name"]: a for a in plan["apps"]}
check("the plan: the open calculator has a newer build, named by its menu entry",
      set(apps) == {"gnome-calculator"} and apps["gnome-calculator"]["label"] == "Calculator"
      and apps["gnome-calculator"]["windows"] == [0x500001], plan["apps"])
check("the plan: the editor is the same version, so it is not named", "pluma" not in apps)

# Postroom with its window open is a program, not a helper; its window
# belongs to the same process.
windows2 = {**windows, 0x700001: 109}
plan2 = m.after_update_plan(procs, windows=windows2, entries=lambda: entries)
check("Postroom with its window open: a program to restart, not a helper",
      "postroom" in {a["name"] for a in plan2["apps"]}
      and "postroom" not in {h["name"] for h in plan2["helpers"]})
# A helper of another desktop (MATE's session started it): not started again
# from here, but named for the next log in.
procs3 = [proc(200, [f"{mate_a}/bin/mate-session"], exe=f"{mate_a}/bin/mate-session"),
          proc(201, [PY, tray_file, "daemon"], exe=PY, ppid=200)]
plan3 = m.after_update_plan(procs3, windows={}, entries=lambda: {})
check("another desktop's helper: used after the next log in",
      plan3["helpers"] == [] and plan3["later"] == ["the system tray"], plan3)
# A Sona service of its own: try-restart.
procs4 = [proc(300, [PY, tray_file, "daemon"], exe=PY,
               cgroup="/user.slice/user-1000.slice/user@1000.service/app.slice/sona-tray.service")]
plan4 = m.after_update_plan(procs4, windows={}, entries=lambda: {})
check("a Sona service: started again with try-restart",
      [h["how"] for h in plan4["helpers"]] == ["sona-tray.service"], plan4)
# Linda not running: nothing for her.
plan5 = m.after_update_plan([p for p in procs if p["pid"] != 108], windows=windows,
                            entries=lambda: entries)
check("Linda quit: no screen reader to start again",
      plan5["reader"] is None and plan5["reader_running"] is None)

# ----- doing it, with stand-ins -----

BIN = os.path.join(scratch, "bin")
LOG = os.path.join(scratch, "ran.log")
os.makedirs(BIN)


def standin(name, body=""):
    put(os.path.join(BIN, name), f"#!{shutil.which('bash')}\n"
        f"echo \"{name} $*\" >> {LOG}\n{body}\n")


standin("gdbus", "echo \"(['the system tray', 'notifications'],)\"")
standin("systemctl")
standin("spd-say")
standin("sona-reader", 'case "$1" in restart-running) exit "${READER_CODE:-0}" ;; esac')
os.environ["PATH"] = BIN + ":" + os.environ["PATH"]


def ran():
    try:
        with open(LOG) as f:
            lines = f.read().splitlines()
        os.remove(LOG)
        return lines
    except OSError:
        return []


said, logged = [], []
m.time_sleep = None
real_sleep = time.sleep
time.sleep = lambda s: None  # the waits of restart_reader, in this test only
back = {"value": True}
m.reader_back = lambda key, since, limit=45: back["value"]
running = {"value": linda_p}
m.find_reader = lambda key, procs=None: running["value"]
m.to_screen_reader = lambda text: False


def go(plan, wait=lambda log: True):
    said.clear()
    logged.clear()
    return m.restart_after_update(logged.append, since=0, say=said.append, plan=plan, wait=wait)


fresh = lambda: m.after_update_plan(procs, windows=windows, entries=lambda: entries)  # noqa: E731
after = go(fresh())
lines = ran()
print("     ran:", lines)
print("     words:", after["words"])
check("on: the helpers are asked of the session, by their process numbers",
      any(line.startswith("gdbus call --session") and "RestartParts" in line and "uint32 101" in line
          and "uint32 102" in line and "uint32 109" in line for line in lines), lines)
check("on: the screen reader said it was updated and restarting, before it was restarted",
      said == ["Linda was updated. Restarting."] and "sona-reader restart-running" in lines)
check("on: the report says what was started again",
      any("Started again with their new version" in w for w in after["words"])
      and any("Linda was updated, and was started again with the new version." == w
              for w in after["words"]), after["words"])
check("on: the open program is named, with Restart them now",
      any(w.startswith("Calculator is open and has a newer version now.") for w in after["words"]))
check("on: Linda's advice is not given again", m.reader_left_old(after) is None)
check("on: the sound system still waits for the next log in", "the sound system" in after["later"])

running["value"] = None
after = go(m.after_update_plan(procs, windows=windows, entries=lambda: entries))
lines = ran()
check("Linda quit meanwhile: she is not started", "sona-reader restart-running" not in lines
      and not any(line.startswith("sona-reader") for line in lines), lines)
running["value"] = linda_p

back["value"] = False
after = go(fresh())
lines = ran()
check("Linda does not come back: started once more, then Speech Dispatcher says what to do",
      "sona-reader restart-running" in lines and "sona-reader linda" in lines
      and any(line.startswith("spd-say") and "Control+Alt+N" in line for line in lines), lines)
back["value"] = True

after = go(fresh(), wait=lambda log: False)
lines = ran()
check("someone kept typing: Linda is left as she is, with the advice",
      not any(line.startswith("sona-reader") for line in lines)
      and any("You kept typing" in w for w in after["words"]), lines)

os.environ["READER_CODE"] = "2"
after = go(fresh())
lines = ran()
check("an older sona-reader without restart-running: restart, asked a moment before",
      "sona-reader restart-running" in lines and "sona-reader restart" in lines, lines)
os.environ["READER_CODE"] = "3"
after = go(fresh())
lines = ran()
check("sona-reader finds none running: none started",
      lines.count("sona-reader linda") == 0 and any("had stopped" in w for w in after["words"]),
      after["words"])
del os.environ["READER_CODE"]

print("    ", m.do_restart_after_update(False))
check("the switch: off is kept in the person's own settings",
      os.path.exists(m.RESTART_AFTER_UPDATE_OFF) and not m.restart_after_update_on())
after = go(fresh())
lines = ran()
check("off: nothing is started again", not any(line.startswith(("gdbus", "sona-reader", "systemctl"))
                                               for line in lines) and said == [], lines)
check("off: the helpers wait for the next log in, and Linda's advice is given",
      {"the system tray", "notifications"} <= set(after["later"]) and m.reader_left_old(after) == "linda")
m.restart_needed = lambda: ""
m.logout_needed = lambda: ""
kind, words = m.finish_advice(after)
check("off: the report says to log out, and how to start the new Linda now",
      kind == "logout" and "Control+Alt+N" in words and "the system tray" in words, (kind, words))
m.do_restart_after_update(True)
check("the switch: on again", m.restart_after_update_on())

# ----- Restart them now -----


class Screen:
    """A stand-in X display: closing a window ends (or not) its program."""
    def __init__(self, ends):
        self.ends, self.asked = ends, []

    def close(self, window):
        self.asked.append(window)
        child = self.ends.get(window)
        if child is not None:
            child.terminate()
            child.wait()
        return True


app_bin = os.path.join(scratch, "app-bin")
marker = os.path.join(scratch, "started")
put(os.path.join(app_bin, "calc-new"), f"#!{shutil.which('bash')}\necho \"$0 $*\" > {marker}\n")
install("calc", os.path.join(app_bin, "calc-new"))
polite = subprocess.Popen(["sleep", "60"])
stubborn = subprocess.Popen(["sleep", "60"])
atexit.register(lambda: [c.kill() for c in (polite, stubborn)])
real_procs = os.path.join("/proc")
apps_plan = {"apps": [
    {"name": "calc", "label": "Calculator", "pids": [polite.pid], "windows": [1],
     "argv": ["calc-old", "--big"], "cwd": f"/proc/{polite.pid}", "exec": ["calc"]},
    {"name": "editor", "label": "Text Editor", "pids": [stubborn.pid], "windows": [2],
     "argv": ["editor-old"], "cwd": f"/proc/{stubborn.pid}", "exec": None}]}
screen = Screen({1: polite})
m.x_display = lambda: screen
time.sleep = real_sleep
text = m.restart_apps(logged.append, plan=apps_plan, wait_closed=2)
real_sleep(1)
print("    ", text)
check("Restart them now: each window is asked to close", screen.asked == [1, 2], screen.asked)
check("Restart them now: the one that closed is started again, with its new version",
      os.path.exists(marker) and open(marker).read().startswith(os.path.join(INSTALLED, "calc"))
      and "Started again with the new version: Calculator." in text, text)
check("Restart them now: the one that stayed open is left as it is",
      stubborn.poll() is None and "Text Editor is still open" in text, text)

# ----- Recent Changes -----

m.HISTORY = os.path.join(scratch, "history.json")
with open(m.HISTORY, "w") as f:
    json.dump([{"id": 7, "time": time.time() - 3600, "text": "Older."},
               {"id": 8, "time": time.time(), "text": "The update is done."}], f)
m.note_after_update("Linda was updated, and was started again with the new version.",
                    since=time.time() - 60)
lines = [m.change_line(h) for h in m.recent_changes()]
print("    ", lines[0])
check("Recent Changes: the update's change says what was started again after it",
      lines[0].endswith("The update is done. Afterwards: Linda was updated, and was started "
                        "again with the new version.") and "Afterwards" not in lines[1], lines)

if failures:
    print(f"FAILED: {len(failures)}")
    sys.exit(1)
print("ALL PASSED")

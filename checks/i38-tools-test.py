# checks/i38-tools-test.py: Storm Dragon's I38 programs that Sona gives
# everyone (i38-tools.nix and the others like it) start, open a window of
# their own and stay open, on a hidden display.
#
#     dbus-run-session -- python3 checks/i38-tools-test.py XVFB FOLDER [wm=MARCO] PROGRAM=TITLE...
#
# XVFB is the Xvfb program, FOLDER an empty scratch folder, and each
# PROGRAM=TITLE a program to start (a full path) and words its window's
# title must have ("(no title)" for a window without one, such as a
# message box). wm=MARCO runs that window manager first, for a window
# that hides when it loses the keyboard. Everything runs on a hidden display of its own (Xvfb
# picks a free number), with its own HOME, XDG_CONFIG_HOME and
# XDG_RUNTIME_DIR, on the session bus dbus-run-session gives it, with no
# accessibility bus (NO_AT_BRIDGE=1). Nothing is spoken (spd-say is a
# stand-in), no sound server is reached or started (PULSE_SERVER points
# nowhere and autospawn is off), and only what this test started is
# ended (its process group, and processes with this test's own
# XDG_RUNTIME_DIR). flake.nix runs it in the build's sandbox (checks.i38-tools),
# where nothing else is running.

import os
import signal
import subprocess
import sys
import time

from Xlib import X, display as xdisplay

XVFB, WORK = sys.argv[1:3]
WM = next((a[3:] for a in sys.argv[3:] if a.startswith("wm=")), None)
PROGRAMS = [a.split("=", 1) for a in sys.argv[3:] if not a.startswith("wm=")]

BIN = os.path.join(WORK, "bin")
OUT = os.path.join(WORK, "out")
HOME = os.path.join(WORK, "home")
RUN = os.path.join(WORK, "run")
for folder in (BIN, OUT, HOME, RUN):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)

with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({os.path.join(OUT, 'said')!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)
with open(os.path.join(WORK, "pulse-client.conf"), "w") as f:
    f.write("autospawn = no\n")

read_end, write_end = os.pipe()
xvfb = subprocess.Popen([XVFB, "-displayfd", str(write_end), "-screen", "0", "1024x768x24",
                         "-nolisten", "tcp"], pass_fds=(write_end,),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.close(write_end)
number = os.read(read_end, 16).decode().strip()
os.close(read_end)
DISPLAY = f":{number}"

env = dict(os.environ)
env.update({
    "DISPLAY": DISPLAY, "HOME": HOME, "XDG_CONFIG_HOME": os.path.join(HOME, ".config"),
    "XDG_DATA_HOME": os.path.join(HOME, ".local", "share"), "XDG_RUNTIME_DIR": RUN,
    "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GTK_A11Y": "none",
    "PULSE_SERVER": "unix:" + os.path.join(WORK, "no-pulse"),
    "PULSE_CLIENTCONFIG": os.path.join(WORK, "pulse-client.conf"),
    "PATH": BIN + ":" + os.environ.get("PATH", ""),
})
env.pop("WAYLAND_DISPLAY", None)


def titles():
    d = xdisplay.Display(DISPLAY)
    found = []

    def walk(window, top):
        try:
            name = window.get_wm_name()
            if window.get_attributes().map_state == X.IsViewable:
                if name:
                    found.append(name if isinstance(name, str) else name.decode("utf-8", "replace"))
                elif top:
                    found.append("(no title)")
            for child in window.query_tree().children:
                walk(child, False)
        except Exception:  # noqa: BLE001 (a window that went away meanwhile)
            pass

    for child in d.screen().root.query_tree().children:
        walk(child, True)
    d.close()
    return found


def end_ours():
    mark = ("XDG_RUNTIME_DIR=" + RUN).encode()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            with open(f"/proc/{pid}/environ", "rb") as f:
                if mark in f.read().split(b"\0"):
                    os.kill(int(pid), signal.SIGKILL)
        except OSError:
            pass


failed = []
wm = None
try:
    if WM:
        wm = subprocess.Popen([WM, "--no-composite"] if WM.endswith("marco") else [WM],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True)
        time.sleep(2)
    for program, title in PROGRAMS:
        log = open(os.path.join(OUT, os.path.basename(program) + ".log"), "w")
        proc = subprocess.Popen([program], env=env, cwd=HOME, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        seen = []
        for _ in range(60):
            time.sleep(0.5)
            seen = titles()
            if proc.poll() is not None or any(title.lower() in t.lower() for t in seen):
                break
        time.sleep(2)   # and it stays open
        alive = proc.poll() is None
        seen = titles()
        # (One that hands its window to a program of its own, and ends
        # with 0, counts too: Super+V's Clipboard History.)
        if (alive or proc.returncode == 0) and any(title.lower() in t.lower() for t in seen):
            print(f"ok: {os.path.basename(program)} is open: {seen}")
        else:
            failed.append(program)
            log.flush()
            print(f"FAILED: {os.path.basename(program)}: "
                  f"{'running' if alive else f'ended with {proc.returncode}'}, windows {seen}")
            with open(log.name) as f:
                print(f.read()[-3000:])
        # Only what this test started: its own process group.
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
                proc.wait(timeout=5)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
        # And what it started in a session of its own: only processes
        # with this test's own XDG_RUNTIME_DIR.
        end_ours()
        log.close()
finally:
    if wm:
        wm.terminate()
        wm.wait()
    xvfb.terminate()
    xvfb.wait()

if failed:
    sys.exit(f"{len(failed)} of {len(PROGRAMS)} did not stay open: {', '.join(failed)}")
print(f"All {len(PROGRAMS)} started and stayed open.")

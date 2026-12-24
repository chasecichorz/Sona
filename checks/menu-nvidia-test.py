#!/usr/bin/env python3
"""checks/menu-nvidia-test.py: the Main Menu's "Open on the NVIDIA card"
(sona-tools/sona-menu), typed with the keyboard on a hidden display, with a
made-up program that writes down how it was started:

  - on a laptop whose NVIDIA card is set up for it (nvidia-offload is
    there), the program's own menu (Shift+F10) has Open on the NVIDIA card
    (C), which starts the program with what nvidia-offload sets, and says
    so;
  - Open (O) starts it as always, without those;
  - on a computer without it, the menu has no such line: C does nothing
    there, and O after it still opens the program as always.

    dbus-run-session -- PYTHON checks/menu-nvidia-test.py SONA XVFB XDOTOOL WORK

It is the menu-nvidia check (flake.nix), which runs it in Nix's sandbox:
    nix build -L .#checks.x86_64-linux.menu-nvidia
spd-say and nvidia-offload are stand-ins in WORK/bin; the test stops at
once unless the ones found first are those.
"""

import os
import signal
import shutil
import subprocess
import sys
import time

SONA, XVFB, XDOTOOL, WORK = sys.argv[1:5]
MENU = os.path.join(SONA, "sona-tools", "sona-menu")
BIN, NO_GPU, HOME, RUN = (os.path.join(WORK, n) for n in ("bin", "bin-plain", "home", "run"))
APPS = os.path.join(WORK, "share", "applications")
for folder in (BIN, NO_GPU, HOME, RUN, APPS):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
STARTED = os.path.join(WORK, "started")
SAID = os.path.join(WORK, "said")

# Stand-ins: spd-say writes what it was asked to say; nvidia-offload is only
# there (the menu looks for it, and never runs it).
for folder, names in ((BIN, ("spd-say", "nvidia-offload")), (NO_GPU, ("spd-say",))):
    for name in names:
        path = os.path.join(folder, name)
        with open(path, "w") as f:
            f.write(f"#!{sys.executable}\n# SONA-STANDIN\nimport sys\n"
                    f"open({SAID!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
        os.chmod(path, 0o755)
game = os.path.join(WORK, "space-game")
with open(game, "w") as f:
    f.write(f"#!{sys.executable}\nimport os\n"
            f"open({STARTED!r}, 'a').write(os.environ.get('__NV_PRIME_RENDER_OFFLOAD', 'plain')"
            " + ' ' + os.environ.get('__GLX_VENDOR_LIBRARY_NAME', '-') + '\\n')\n")
os.chmod(game, 0o755)
with open(os.path.join(APPS, "space-game.desktop"), "w") as f:
    f.write("[Desktop Entry]\nType=Application\nName=Space Game\nComment=A game\n"
            f"Exec={game}\nCategories=Game;\n")

failures = []
started = []


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""),
          flush=True)
    if not ok:
        failures.append(what)


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def wait(test, seconds=15.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = test()
        if got:
            return got
        time.sleep(0.2)
    return test()


def stop(p):
    if p.poll() is None:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


try:
    read_fd, write_fd = os.pipe()
    xvfb = subprocess.Popen([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1280x900x24",
                             "-nolisten", "tcp"], pass_fds=(write_fd,),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    started.append(xvfb)
    os.close(write_fd)
    number = os.read(read_fd, 32).decode().strip()
    os.close(read_fd)
    # Inside Nix's sandbox Xvfb often gets :0, which there is the sandbox's
    # own (LESSONS.md, section 4); anywhere else never :0.
    assert number.isdigit() and (number != "0" or os.environ.get("NIX_BUILD_TOP")), number
    display = f":{number}"

    def xdo(*args):
        subprocess.run([XDOTOOL, *args], env={"DISPLAY": display}, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.4)

    def run_menu(path_first, keys):
        """Open the search window, find Space Game, open its own menu
        (Shift+F10), and press keys there."""
        path = path_first + ":" + os.path.dirname(sys.executable)
        for name in ("spd-say", "nvidia-offload"):
            found = shutil.which(name, path=path)
            if found and b"# SONA-STANDIN" not in open(found, "rb").read(300):
                sys.exit(f"Not a stand-in, so the test does not start: {found}")
        env = {"PATH": path, "HOME": HOME, "XDG_RUNTIME_DIR": RUN, "DISPLAY": display,
               "XDG_CONFIG_HOME": os.path.join(HOME, ".config"),
               "XDG_DATA_HOME": os.path.join(HOME, ".local", "share"),
               "XDG_DATA_DIRS": os.path.join(WORK, "share") + ":"
               + os.environ.get("XDG_DATA_DIRS", ""),
               "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
               "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
               "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory",
               "LANG": "C.UTF-8", "XDG_CURRENT_DESKTOP": "Sona"}
        menu = subprocess.Popen([sys.executable, "-I", "-B", MENU, "--search"], env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=open(os.path.join(WORK, "menu.log"), "a"))
        started.append(menu)
        wid = wait(lambda: subprocess.run([XDOTOOL, "search", "--onlyvisible", "--name",
                                           "Sona Main Menu"], env={"DISPLAY": display},
                                          capture_output=True, text=True).stdout.split(), 30)
        if wid:
            xdo("windowfocus", "--sync", wid[-1])
        xdo("type", "--delay", "40", "space game")
        time.sleep(1.5)
        xdo("key", "Down")
        xdo("key", "shift+F10")
        time.sleep(1)
        for k in keys:
            xdo("key", k)
        time.sleep(2)
        stop(menu)
        return bool(wid)

    opened = run_menu(BIN, ["c"])
    check(opened, "the Main Menu's search window opens on the hidden display")
    check(wait(lambda: read(STARTED).splitlines()[-1:] == ["1 nvidia"], 10),
          "Shift+F10, then C (Open on the NVIDIA card) starts the program on the NVIDIA card",
          read(STARTED))
    check("Starting Space Game on the NVIDIA card." in read(SAID), "and says so", read(SAID))

    open(STARTED, "w").close()
    run_menu(BIN, ["o"])
    check(wait(lambda: read(STARTED).splitlines()[-1:] == ["plain -"], 10),
          "O (Open) starts it as always, not on the NVIDIA card", read(STARTED))

    open(STARTED, "w").close()
    run_menu(NO_GPU, ["c", "o"])
    time.sleep(1)
    check(read(STARTED) == "plain -\n",
          "without nvidia-offload there is no such line: C does nothing, and O, after it, "
          "still opens the program as always", read(STARTED))
finally:
    for p in reversed(started):
        stop(p)

if failures:
    print("\nThe menu's own messages:\n" + read(os.path.join(WORK, "menu.log"))[-3000:])
print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

#!/usr/bin/env python3
"""checks/manager-no-terminal-test.py: the things Sona Manager now does in its
own window that used to need a terminal, typed with the keyboard on a hidden
display, read from where the focus goes and what is said (SONA_DEBUG_FOCUS):

- Sign-in and Security: the buttons are named, in order; Test my fingerprint
  and Set up fingerprint say each step of the fingerprint program, with no
  terminal window; Remove my fingerprints asks first, and Escape keeps them;
- Sound: the Sounds list has "Switch to the speakers when headphones are
  pulled out", and Enter turns it off (sona-sound follow off);
- Desktops: "Offer programs the System Tray" is a check box, and Space
  turns the tray off (sona-tray off);
- Speech: "Dictation's speech model" chooses Small, which is written for
  sona-dictate;
- Network: Check for Wi-Fi drops says sona-wifi check's answer;
- Updates: App update status says whether apps update by themselves;
- Family: Log out and show the list of people asks first; No logs nobody
  out, Yes runs sona-session logout;
- Recommended Services: Sign in to Tailscale lets this account sign
  Tailscale in (sona tailscale-operator, through the password window), runs
  tailscale up, opens the address it gives in the web browser and shows it
  with Open and Copy buttons.
- Sign-in and Security: Make a key for Password Manager makes a real GnuPG
  key in the test's home folder, locked with the passphrase typed twice,
  sets Password Manager's store to use it, and says so; asked again, it
  says there is a key already;
- Disk Space: Drives lists a USB stick, each drive inside the computer
  (its model, size and parts, and whether the computer runs from it) and
  each part (file system, name, how full, open or not, opens at every
  start), and never the computer's own parts; the buttons go in order, Use
  this drive as it is first; Use this drive as it is asks the folder's name
  and runs sona drive-use; Erase and format refuses the drive the computer
  runs from and one that is open, and for another one looks at what is on
  it (sona drive-look), asks, and asks for the word erase: No, or a wrong
  word, erases nothing, and the last warning is said; then it erases it as
  root (sona drive-erase) and offers to open it at every start; Stop
  opening it at start runs sona drive-stop; Check closes the open stick,
  checks it as root and opens it again; Repair asks first; Format, for the
  stick, asks the file system and name, then whether to erase it: No does
  nothing, Yes formats it as root;
- Accounts: Terminal shell: Zsh or Bash asks which, with Zsh as the usual,
  and runs sona user-shell through the password window;
- Family: Choose the tiles for the selected account reads the child's
  tiles (sona kids tiles NAME, through the password window), names its
  lines and buttons in order, turns a tile off, moves one, adds a program
  from the menu (with its field codes left out) and refuses one that needs
  a terminal, saves them as the child's own list, and puts Sona's back.

It is the manager-window check (flake.nix), which runs it in Nix's sandbox:

    nix build -L .#checks.x86_64-linux.manager-window

    bwrap --bind ETC /etc ... dbus-run-session -- PYTHON checks/manager-no-terminal-test.py SONA XVFB XDOTOOL WORK STANDINS ETC

ETC is a private folder bound over /etc, where the test writes the made-up
accounts (people.json, sona-users.json, Sona Kids' lists); it checks that
/etc really is that folder before it writes anything.

Sona Manager puts /run/wrappers/bin and /run/current-system/sw/bin first on
its own PATH, so stand-ins on PATH are not enough: run this in bubblewrap,
with STANDINS (a folder of stand-ins, each starting with the line
"# SONA-STANDIN") bound over the real sudo, sona, systemctl, sona-session,
sona-sound, sona-tray, sona-wifi, fprintd-*, pkexec, spd-say, linda,
sona-reader, tailscale and xdg-open. The test stops at once unless every one of those that exists is
a stand-in. Each stand-in writes its name and arguments to WORK/calls.
"""

import os
import shutil
import signal
import subprocess
import sys
import time

SONA, XVFB, XDOTOOL, WORK, STANDINS, ETC = sys.argv[1:7]
SONA_BIN = os.path.join(SONA, "sona-tools", "sona")
OUT, HOME, RUN = (os.path.join(WORK, n) for n in ("out", "home", "run"))
for folder in (OUT, HOME, RUN):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
CALLS = os.path.join(WORK, "calls")
open(CALLS, "w").close()

# ----- nothing real may run: every real program here must be a stand-in -----
GUARDED = ["sudo", "sona", "systemctl", "sona-session", "sona-sound", "sona-tray",
           "sona-wifi", "fprintd-enroll", "fprintd-verify", "fprintd-delete", "pkexec",
           "spd-say", "linda", "sona-reader", "loginctl", "terminator", "tailscale",
           "xdg-open", "lsblk", "udisksctl", "mkfs.ext4", "mkfs.btrfs", "mkfs.exfat",
           "mkfs.ntfs"]
for folder in ("/run/wrappers/bin", "/run/current-system/sw/bin", STANDINS):
    for name in GUARDED:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            with open(os.path.realpath(path), "rb") as f:
                head = f.read(200)
            if b"# SONA-STANDIN" not in head:
                sys.exit(f"Not a stand-in, so the test does not start: {path}")
for name in ("sona-session", "sona-sound", "sona-tray", "sona-wifi", "fprintd-verify", "sudo",
             "tailscale", "xdg-open"):
    if not shutil.which(name, path=STANDINS):
        sys.exit(f"No stand-in for {name}")

# ----- the made-up accounts, in the private /etc -----
import json
import pwd
ME = pwd.getpwuid(os.getuid()).pw_name
for folder in ("sona", "nixos"):
    os.makedirs(os.path.join(ETC, folder), exist_ok=True)
marker = os.path.join(ETC, "sona", "private-etc-for-the-test")
open(marker, "w").close()
if not os.path.exists("/etc/sona/private-etc-for-the-test"):
    sys.exit("/etc is not the private folder, so the test does not start: " + ETC)
SONA_TILES = [
    {"label": "Learn and Play", "command": "gcompris-qt --fullscreen", "icon": "gcompris",
     "color": "#1565c0"},
    {"label": "Draw", "command": "tuxpaint", "icon": "tuxpaint", "color": "#2e7d32"},
    {"label": "Music", "command": "sona-kids music", "icon": "folder-music",
     "color": "#e65100"},
]
for path, data in (
        ("sona/people.json", [{"name": ME, "description": "Parent", "admin": True},
                              {"name": "conner", "description": "Conner", "admin": False}]),
        ("nixos/sona-users.json", {"conner": {"kids": True}}),
        # A drive inside the computer that Sona Manager opens at every start.
        ("nixos/sona-hardware.json", {"drives": {"55555555BBBB0005": {
            "folder": "/media/Backup", "kind": "ntfs3", "name": "Backup", "check": False,
            "options": ["nofail", "x-systemd.device-timeout=10s", "x-gvfs-show", "uid=1000",
                        "gid=100", "umask=022"]}}}),
        ("sona/kids.json", {"parent": ME, "tiles": SONA_TILES})):
    with open(os.path.join(ETC, path), "w") as f:
        json.dump(data, f)
with open(os.path.join(ETC, "sona", "kids-users"), "w") as f:
    f.write("conner\n")
# An installed Sona, not the live disc (Sona Manager's flake()).
with open(os.path.join(ETC, "sona", "flake"), "w") as f:
    f.write("/etc/nixos#sona\n")
# Programs in the menu, for Add a program: one with a field code, one that
# opens in a terminal.
APPS = os.path.join(WORK, "share", "applications")
os.makedirs(APPS, exist_ok=True)
for file, text in (
        ("calc.desktop", "[Desktop Entry]\nType=Application\nName=Calculator\n"
                         "Exec=gnome-calculator %U\nIcon=accessories-calculator\n"),
        ("top.desktop", "[Desktop Entry]\nType=Application\nName=Task Watcher\n"
                        "Exec=top\nTerminal=true\n")):
    with open(os.path.join(APPS, file), "w") as f:
        f.write(text)
KIDS_HOMES = os.path.join(WORK, "kids-homes")
os.makedirs(os.path.join(KIDS_HOMES, "conner"), exist_ok=True)
CHILD_TILES = os.path.join(KIDS_HOMES, "conner", ".config", "sona", "kids-tiles.json")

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


# sona-kids itself (not a stand-in: it only changes the made-up child's
# home folder), so that the Music tile's program is there.
BIN = os.path.join(WORK, "bin")
os.makedirs(BIN, exist_ok=True)
if not os.path.lexists(os.path.join(BIN, "sona-kids")):
    os.symlink(os.path.join(SONA, "sona-tools", "sona-kids"), os.path.join(BIN, "sona-kids"))
PATH = (STANDINS + ":" + BIN + ":" + os.path.dirname(sys.executable) + ":"
        + os.path.dirname(XDOTOOL))
# Real programs that only change the test's own home folder (GnuPG, for
# Password Manager's key), from SONA_TEST_EXTRA_PATH.
if os.environ.get("SONA_TEST_EXTRA_PATH"):
    PATH += ":" + os.environ["SONA_TEST_EXTRA_PATH"]
GPG = shutil.which("gpg", path=PATH)
try:
    read_fd, write_fd = os.pipe()
    start([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
          {"PATH": PATH}, pass_fds=(write_fd,), stdout=subprocess.DEVNULL,
          stderr=open(os.path.join(OUT, "xvfb.log"), "w"))
    os.close(write_fd)
    number = os.read(read_fd, 32).decode().strip()
    os.close(read_fd)
    # Inside Nix's sandbox Xvfb often gets :0, which there is the
    # sandbox's own (LESSONS.md, section 4); anywhere else never :0.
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
        "STANDIN_CALLS": CALLS,
        "STANDIN_SONA_KIDS": os.path.join(SONA, "sona-tools", "sona-kids"),
        "STANDIN_KIDS_HOMES": KIDS_HOMES,
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.path.join(WORK, "share") + ":" + os.environ.get("XDG_DATA_DIRS", ""),
        "PULSE_SERVER": "unix:/nonexistent",
        "DBUS_SYSTEM_BUS_ADDRESS": "unix:path=" + os.path.join(RUN, "no-system-bus"),
    }
    for name in ("HOME", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        assert env[name].startswith(WORK), (name, env[name])
    assert "/run/user/" not in env["DBUS_SESSION_BUS_ADDRESS"], env["DBUS_SESSION_BUS_ADDRESS"]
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
        subprocess.run([XDOTOOL, *args], env={"DISPLAY": display, "PATH": PATH}, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.35)

    def key(*keys):
        for k in keys:
            xdo("key", "--clearmodifiers", k)

    def said_since(mark):
        return [x[len("said: "):] for x in log()[mark:].splitlines() if x.startswith("said:")]

    def open_on(tab):
        with open(LOG, "a") as f:
            f.write(f"=== {tab}\n")
        mark = len(log())
        p = start([sys.executable, "-I", "-B", SONA_BIN, "gui", "--tab", tab], env,
                  stdout=open(LOG, "a"), stderr=subprocess.STDOUT)
        wait(lambda: focus_lines(log()[mark:]), 40)
        wid = wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^Sona Manager$"],
                                          env={"DISPLAY": display}, capture_output=True,
                                          text=True).stdout.split(), 20)
        if wid:
            xdo("windowactivate", "--sync", wid[0])
            xdo("windowfocus", "--sync", wid[0])
        return p

    def tab_to(name, tries=25, back=False):
        for _ in range(tries):
            if name_of(last_focus()) == name:
                return True
            key("shift+Tab" if back else "Tab")
        return name_of(last_focus()) == name

    def down_to(start_words, tries=40):
        for _ in range(tries):
            if name_of(last_focus()).startswith(start_words):
                return True
            key("Down")
        return name_of(last_focus()).startswith(start_words)

    # ----- Sign-in and Security -----
    m = open_on("security")
    check(bool(focus_lines()), "Sona Manager opens on the hidden display", log()[-1500:])
    names = []
    for _ in range(8):
        key("Tab")
        names.append(name_of(last_focus()))
    want = ["Set up fingerprint", "Test my fingerprint", "Remove my fingerprints",
            "Set up face recognition"]
    at = names.index(want[0]) if want[0] in names else -1
    check(at >= 0 and names[at:at + 4] == want,
          "Sign-in and Security: Set up, Test and Remove fingerprint, then face, named in order",
          repr(names))
    mark = len(log())
    check(tab_to("Test my fingerprint"), "Tab reaches Test my fingerprint")
    key("space")
    check(wait(lambda: any("It worked: that's your fingerprint." in x for x in said_since(mark)),
               30), "Test my fingerprint says the fingerprint program's answer, in the window",
          repr(said_since(mark)))
    check("fprintd-verify" in calls(), "it ran fprintd-verify")
    # The answer is also in a dialog, which has the keyboard: OK closes it.
    time.sleep(1.5)
    key("Return")
    time.sleep(1)
    mark = len(log())
    check(tab_to("Set up fingerprint", back=True), "Shift+Tab goes back to Set up fingerprint")
    key("space")
    got = wait(lambda: any("instead of typing your" in x for x in said_since(mark)), 40)
    said = said_since(mark)
    check(got and any("Good. Lift your finger" in x for x in said)
          and any("Done. Your fingerprint is saved." in x for x in said),
          "Set up fingerprint says each step as it comes", repr(said))
    time.sleep(1.5)
    key("Return")
    time.sleep(1)
    check("terminator" not in calls(), "no terminal window was opened")
    check(tab_to("Remove my fingerprints"), "Tab reaches Remove my fingerprints")
    key("space")
    time.sleep(1.5)
    key("Escape")
    time.sleep(1)
    check("fprintd-delete" not in calls(), "Remove my fingerprints asks first; Escape keeps them")
    stop(m)

    # ----- Sound: follow the speakers -----
    m = open_on("sound")
    found = False
    for _ in range(40):
        key("Tab")
        if name_of(last_focus()).startswith(("Sound pack", "Event sounds")):
            found = True
            break
    check(found, "Tab reaches the Sounds list", last_focus())
    check(down_to("Switch to the speakers when headphones are pulled out: on"),
          "the Sounds list has Switch to the speakers when headphones are pulled out: on",
          last_focus())
    mark = len(log())
    key("Return")
    check(wait(lambda: "sona-sound follow off" in calls(), 10),
          "Enter turns it off with sona-sound follow off", calls()[-300:])
    check(wait(lambda: any("pulled out: off" in x for x in said_since(mark)), 10),
          "and says it is off", repr(said_since(mark)))
    stop(m)

    # ----- Desktops: the System Tray -----
    m = open_on("desktops")
    check(tab_to("Offer programs the System Tray (Super+B)"),
          "Desktops: Tab reaches Offer programs the System Tray (Super+B)", last_focus())
    key("space")
    check(wait(lambda: "sona-tray off" in calls(), 10), "Space turns the tray off (sona-tray off)",
          calls()[-300:])
    stop(m)

    # ----- Speech: dictation's model -----
    m = open_on("speech")
    found = False
    for _ in range(30):
        key("Tab")
        if name_of(last_focus()).startswith("Screen reader:"):
            found = True
            break
    check(found, "Tab reaches the Speech list", last_focus())
    check(down_to("Dictation's speech model: More accurate"),
          "Speech has Dictation's speech model: More accurate (the usual)", last_focus())
    key("Return")
    time.sleep(1.5)
    xdo("type", "--delay", "20", "small")
    key("Return")
    time.sleep(0.8)
    key("Return")
    model = os.path.join(HOME, ".config", "sona", "dictate-model")
    check(wait(lambda: os.path.exists(model) and open(model).read().strip() == "small", 10),
          "choosing Small writes small for sona-dictate")
    check(wait(lambda: name_of(last_focus()).startswith("Dictation's speech model: Small"), 10),
          "and the line says Small", last_focus())
    stop(m)

    # ----- Network: Wi-Fi drops -----
    m = open_on("network")
    mark = len(log())
    check(tab_to("Check for Wi-Fi drops", 40), "Network: Tab reaches Check for Wi-Fi drops",
          last_focus())
    key("space")
    check(wait(lambda: any("No Wi-Fi drops" in x for x in said_since(mark)), 20),
          "it says sona-wifi check's answer", repr(said_since(mark)))
    stop(m)

    # ----- Updates: app update status -----
    m = open_on("update")
    mark = len(log())
    check(tab_to("App update status", 30), "Updates: Tab reaches App update status", last_focus())
    key("space")
    check(wait(lambda: any(x.startswith("Apps update") for x in said_since(mark)), 10),
          "it says whether apps update by themselves", repr(said_since(mark)))
    stop(m)

    # ----- Family: log out to the list of people -----
    m = open_on("family")
    check(tab_to("Log out and show the list of people", 30),
          "Family: Tab reaches Log out and show the list of people", last_focus())
    key("space")
    time.sleep(1.5)
    key("Escape")
    time.sleep(1)
    check("sona-session" not in calls(), "it asks first; No logs nobody out")
    key("space")
    time.sleep(1.5)
    key("alt+y")
    check(wait(lambda: "sona-session logout" in calls(), 10), "Yes runs sona-session logout")
    stop(m)

    # ----- Recommended Services: Sign in to Tailscale -----
    m = open_on("recommended")
    mark = len(log())
    check(tab_to("Sign in to Tailscale", 30), "Recommended Services: Tab reaches Sign in to Tailscale",
          last_focus())
    key("space")
    url = "https://login.tailscale.com/a/1a2b3c4d"
    import pwd
    me = pwd.getpwuid(os.getuid()).pw_name
    check(wait(lambda: "tailscale-operator " + me in calls(), 20),
          "it lets this account sign Tailscale in, through the password window", calls()[-400:])
    check(wait(lambda: "tailscale up" in calls(), 20), "it runs tailscale up as this account")
    check(wait(lambda: "xdg-open " + url in calls(), 20),
          "it opens Tailscale's sign-in page in the web browser", calls()[-400:])
    check(wait(lambda: any(url in x for x in said_since(mark)), 10),
          "and says where to sign in, with the address", repr(said_since(mark)))
    check(wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^Sign in to Tailscale$"],
                                      env={"DISPLAY": display}, capture_output=True,
                                      text=True).stdout.strip(), 10),
          "a window shows the address, to open or copy")
    check("terminator" not in calls(), "no terminal window was opened for Tailscale")
    key("Escape")
    stop(m)

    # ----- Sign-in and Security: Password Manager's key -----
    if GPG:
        m = open_on("security")
        check(tab_to("Make a key for Password Manager...", 30),
              "Sign-in and Security: Tab reaches Make a key for Password Manager", last_focus())
        mark = len(log())
        key("space")
        time.sleep(1.5)
        key("ctrl+a")
        xdo("type", "--delay", "20", "Pat Tester")
        key("Tab")
        xdo("type", "--delay", "20", "pat@example.com")
        key("Tab")
        xdo("type", "--delay", "20", "correct horse")
        key("Tab")
        xdo("type", "--delay", "20", "correct horse")
        key("Return")
        gpg_id = os.path.join(HOME, ".password-store", ".gpg-id")
        check(wait(lambda: any("Made your key, for Pat Tester <pat@example.com>" in x
                               for x in said_since(mark)), 60),
              "it makes the key and says so", repr(said_since(mark)))
        fingerprint = open(gpg_id).read().strip() if os.path.exists(gpg_id) else ""
        check(len(fingerprint) >= 40 and all(c in "0123456789ABCDEF" for c in fingerprint),
              "Password Manager's store is locked with the new key (.gpg-id)", fingerprint)
        check(oct(os.stat(gpg_id).st_mode & 0o777) == "0o600" if fingerprint else False,
              "and only its owner can read which key it is")
        genv = {"HOME": HOME, "PATH": PATH, "GNUPGHOME": os.path.join(HOME, ".gnupg")}

        def gpg(*args, given=None):
            return subprocess.run([GPG, "--batch", *args], env=genv, input=given,
                                  capture_output=True, text=True, timeout=60)
        listed = gpg("--with-colons", "--list-secret-keys").stdout
        check("Pat Tester <pat@example.com>" in listed, "the key has the name and email typed")
        # The passphrase is the one typed: with GnuPG's agent stopped (so it
        # remembers nothing), it opens a message locked with the key, and
        # another passphrase does not.
        locked = gpg("--armor", "--trust-model", "always", "-e", "-r", fingerprint,
                     given="a secret\n").stdout
        subprocess.run([os.path.join(os.path.dirname(GPG), "gpgconf"), "--kill", "gpg-agent"],
                       env=genv, capture_output=True)
        wrong = gpg("--pinentry-mode", "loopback", "--passphrase-fd", "0", "-d",
                    given="wrong words\n" + locked)
        subprocess.run([os.path.join(os.path.dirname(GPG), "gpgconf"), "--kill", "gpg-agent"],
                       env=genv, capture_output=True)
        right = gpg("--pinentry-mode", "loopback", "--passphrase-fd", "0", "-d",
                    given="correct horse\n" + locked)
        check(locked and "a secret" in right.stdout and "a secret" not in wrong.stdout,
              "the passphrase typed unlocks it, and another does not", right.stderr[-300:])
        time.sleep(1)
        key("Return")
        time.sleep(1)
        check(tab_to("Make a key for Password Manager...", 30), "Tab reaches the button again")
        mark = len(log())
        key("space")
        check(wait(lambda: any("Password Manager has a key already: Pat Tester <pat@example.com>"
                               in x for x in said_since(mark)), 20),
              "asked again, it says there is a key already, by its name", repr(said_since(mark)))
        time.sleep(1)
        key("Return")
        stop(m)
        subprocess.run([os.path.join(os.path.dirname(GPG), "gpgconf"), "--kill", "gpg-agent"],
                       env=genv, capture_output=True)
    else:
        check(False, "GnuPG is there for Password Manager's key (SONA_TEST_EXTRA_PATH)")

    # ----- Disk Space: Drives -----
    m = open_on("disk")
    check(tab_to("Drives: use, check, repair or format...", 40),
          "Disk Space: Tab reaches Drives: use, check, repair or format", last_focus())
    key("space")
    stick = "USB drive SanDisk Ultra, sda1: exFAT, named STICK"
    system = ("Drive inside the computer: WD Green SN3000 1TB, nvme0n1, 931.5 GB. This computer "
              "runs from it.")
    windows = "nvme0n1p3 on the WD Green SN3000 1TB: NTFS, for Windows, named Windows"
    photos_drive = "Drive inside the computer: WDC WD20EZRZ, sdb, 1.8 TB. 1 part, none open."
    photos = "sdb1 on the WDC WD20EZRZ: ext4, named Photos, 1.8 TB, not open"
    backup = ("sdc1 on the ST2000DM008: NTFS, for Windows, named Backup, 1.8 TB, 465.7 GB used, "
              "open at /media/Backup, opens at every start, set up by Sona Manager")
    empty = ("Drive inside the computer: Samsung SSD 870, sdd, 465.8 GB. Empty: it has no parts "
             "and no file system.")
    check(wait(lambda: name_of(last_focus()).startswith(stick), 15),
          "the Drives window opens on the USB stick, with its file system, name and that it "
          "is open", last_focus())
    listed = [name_of(last_focus())]
    for _ in range(7):
        key("Down")
        listed.append(name_of(last_focus()))
    check(listed[1:2] == [system], "Down reads the drive the computer runs from, with its model "
          "and size, and that the computer runs from it", repr(listed))
    check(len(listed) > 2 and listed[2].startswith(windows) and listed[2].endswith("not open"),
          "then the Windows part of that drive", repr(listed))
    check(listed[3:5] == [photos_drive, photos],
          "a drive inside with its part: model, size, file system, name, and that it is not "
          "open", repr(listed))
    check(listed[6:7] == [backup], "a part Sona Manager opens at every start: how full it is, "
          "where it is open, and that it opens at every start", repr(listed))
    check(listed[7:8] == [empty], "an empty drive says it is empty", repr(listed))
    check(not any("nvme0n1p1" in x or "nvme0n1p2" in x or "zram" in x for x in focus_lines()),
          "the computer's own parts (start-up, system, swap) are not listed")
    names = [name_of(last_focus())]
    for _ in range(7):
        key("Tab")
        names.append(name_of(last_focus()))
    check(names[1:] == ["Use this drive as it is...", "Stop opening it at start",
                        "Check the selected drive", "Repair the selected drive",
                        "Erase and format the selected drive...", "Look again", "Close"],
          "Tab goes through each button, by name, Use this drive as it is first", repr(names))
    key("Tab")
    check(name_of(last_focus()) == empty, "and from Close back to the list, on the same drive",
          last_focus())

    def is_row(line):
        return line.split("|")[0].removeprefix("focus:").strip() in ("list item", "list-item")

    def to_row(prefix):
        """Back to the list of drives (Shift+Tab), then to the row."""
        for _ in range(9):
            if is_row(last_focus()):
                break
            key("shift+Tab")
        key("Home")
        for _ in range(10):
            if name_of(last_focus()).startswith(prefix):
                return True
            key("Down")
        return name_of(last_focus()).startswith(prefix)

    def dismiss():
        time.sleep(1)
        key("Return")
        time.sleep(1)

    # Use this drive as it is: the folder is named after the drive.
    check(to_row(photos), "the Photos part is selected", last_focus())
    check(tab_to("Use this drive as it is..."), "Tab reaches Use this drive as it is")
    mark = len(log())
    key("space")
    check(wait(lambda: name_of(last_focus()) == "Folder name, in /media", 10),
          "Use this drive as it is asks the folder's name", last_focus())
    key("Return")
    check(wait(lambda: "drive-use /dev/sdb1 Photos" in calls(), 15),
          "Open at every start runs sona drive-use, with the drive's own name for the folder, "
          "through the password window", calls()[-300:])
    check(wait(lambda: any("Photos opens at every start now" in x for x in said_since(mark)), 10),
          "and says it is done", repr(said_since(mark)))
    dismiss()

    # Erase and format: never the drive the computer runs from, nor one in use.
    for row, why, what in (
            (system, "This computer runs from the WD Green SN3000 1TB (nvme0n1, 931.5 GB), so "
             "Sona Manager never erases it.", "the drive the computer runs from"),
            (windows, "This computer runs from the WD Green SN3000 1TB", "a part of it"),
            (backup, "sdc1 is open, at /media/Backup.", "a drive that is open")):
        check(to_row(row), f"{what} is selected", last_focus())
        check(tab_to("Erase and format the selected drive..."),
              "Tab reaches Erase and format the selected drive")
        mark = len(log())
        key("space")
        check(wait(lambda: any(why in x for x in said_since(mark)), 10),
              f"Erase and format: {what} is never erased, and it says why",
              repr(said_since(mark)))
        dismiss()
    check("drive-look" not in calls() and "drive-erase" not in calls(),
          "and root is not even asked to look")

    def erase_photos(first, word=None):
        """Erase the Photos drive: answer first at the first question, then
        choose ext4, name it Data and type word at the last warning."""
        to_row(photos_drive)
        tab_to("Erase and format the selected drive...")
        looks = calls().count("drive-look /dev/sdb")
        mark = len(log())
        key("space")
        wait(lambda: calls().count("drive-look /dev/sdb") > looks, 15)
        time.sleep(2)
        key(first)
        time.sleep(1.5)
        if word is None:
            return mark
        xdo("type", "--delay", "30", "ext4")
        key("Return")
        time.sleep(0.8)
        key("Return")
        check(wait(lambda: name_of(last_focus()) == "Name for the drive", 10),
              "Erase asks the file system, then the drive's name", last_focus())
        key("ctrl+a")
        xdo("type", "--delay", "30", "Data")
        key("Return")
        check(wait(lambda: name_of(last_focus()) == "Type the word erase to erase it", 10),
              "then asks for the word erase", last_focus())
        xdo("type", "--delay", "30", word)
        key("Return")
        time.sleep(1.5)
        return mark
    mark = erase_photos("Escape")
    check(any("Nothing was erased." in x for x in said_since(mark)),
          "Erase first says what is on the drive and asks; No erases nothing",
          repr(said_since(mark)))
    check("drive-look /dev/sdb" in calls(), "(what is on it is looked at by root, read only: "
          "sona drive-look)")
    mark = erase_photos("alt+y", "delete")
    check(any("Last warning: everything on the WDC WD20EZRZ (sdb, 1.8 TB) is erased, for good."
              in x for x in said_since(mark)), "a last warning is said", repr(said_since(mark)))
    check(any("That wasn't the word erase, so nothing was erased." in x
              for x in said_since(mark)), "a wrong word erases nothing, and says so",
          repr(said_since(mark)))
    check("drive-erase" not in calls(), "(sona drive-erase was not run)")
    dismiss()
    mark = erase_photos("alt+y", "erase")
    check(wait(lambda: "drive-erase /dev/sdb ext4 Data WD-WCC4M0000001-2000398934016" in calls(), 15),
          "Yes, then the word erase, erases it as ext4 named Data (sona drive-erase, with the "
          "serial number of the drive that was shown)", calls()[-300:])
    time.sleep(2)
    key("alt+y")
    check(wait(lambda: calls().count("drive-use /dev/sdb1 Photos") == 2, 15),
          "then it offers to open the new drive at every start, and Yes does (sona drive-use)",
          calls()[-300:])
    dismiss()

    # Stop opening it at start.
    check(to_row(backup), "the Backup part is selected", last_focus())
    check(tab_to("Stop opening it at start"), "Tab reaches Stop opening it at start")
    mark = len(log())
    key("space")
    time.sleep(1.5)
    key("alt+y")
    check(wait(lambda: "drive-stop 55555555BBBB0005" in calls(), 15),
          "Stop opening it at start asks first, then runs sona drive-stop with its UUID",
          calls()[-300:])
    check(wait(lambda: any("doesn't open at start any more" in x for x in said_since(mark)), 10),
          "and says it is done", repr(said_since(mark)))
    dismiss()

    # Check, Repair and Format, as before, for the USB stick and the Windows part.
    check(to_row(stick), "back on the stick", last_focus())
    check(tab_to("Check the selected drive"), "Tab reaches Check the selected drive")
    mark = len(log())
    key("space")
    time.sleep(1.5)
    key("alt+y")
    check(wait(lambda: "drive-check /dev/sda1" in calls(), 15),
          "Check runs sona drive-check through the password window", calls()[-300:])
    check("udisksctl unmount -b /dev/sda1" in calls(), "after closing the open stick")
    check(wait(lambda: any("No problems found on sda1." in x for x in said_since(mark)), 10),
          "and says what the check found", repr(said_since(mark)))
    check(wait(lambda: "udisksctl mount -b /dev/sda1" in calls(), 10),
          "and opens the stick again")
    dismiss()
    check(to_row(windows), "the Windows part is selected", last_focus())
    check(tab_to("Repair the selected drive"), "Tab reaches Repair the selected drive")
    mark = len(log())
    key("space")
    time.sleep(1.5)
    key("alt+y")
    check(wait(lambda: "drive-repair /dev/nvme0n1p3" in calls(), 15),
          "Repair asks first, then runs sona drive-repair", calls()[-300:])
    check(wait(lambda: any("Repaired nvme0n1p3." in x for x in said_since(mark)), 10),
          "and says it is repaired", repr(said_since(mark)))
    dismiss()
    check(to_row(stick), "the stick is selected again", last_focus())

    def format_stick(answer):
        tab_to("Erase and format the selected drive...")
        key("space")
        time.sleep(1.5)
        xdo("type", "--delay", "30", "exfat")
        key("Return")
        time.sleep(0.8)
        key("Return")
        check(wait(lambda: name_of(last_focus()) == "Name for the drive (can be left empty)", 10),
              "Format asks the file system, then the name for the drive", last_focus())
        key("ctrl+a")
        xdo("type", "--delay", "30", "PHOTOS")
        key("Return")
        time.sleep(1.5)
        key(answer)
        time.sleep(1.5)
    format_stick("Escape")
    check("drive-format" not in calls(), "Format asks first, and No erases nothing")
    mark = len(log())
    format_stick("alt+y")
    check(wait(lambda: "drive-format /dev/sda1 exfat PHOTOS" in calls(), 15),
          "Yes formats the stick as exFAT, named PHOTOS (sona drive-format)", calls()[-300:])
    check(wait(lambda: any("Formatted sda1 as exfat, named PHOTOS." in x
                           for x in said_since(mark)), 10),
          "and says it is formatted", repr(said_since(mark)))
    time.sleep(1)
    key("Return")
    stop(m)

    # ----- Accounts: the terminal shell -----
    m = open_on("accounts")
    check(tab_to("Terminal shell: Zsh or Bash...", 30),
          "Accounts: Tab reaches Terminal shell: Zsh or Bash", last_focus())
    mark = len(log())
    key("space")
    time.sleep(1.5)
    xdo("type", "--delay", "30", "bash")
    key("Return")
    time.sleep(0.8)
    key("Return")
    check(wait(lambda: f"user-shell {ME} bash" in calls(), 15),
          "choosing Bash runs sona user-shell through the password window", calls()[-300:])
    check(wait(lambda: any("terminal shell is Bash now" in x for x in said_since(mark)), 15),
          "and says the terminal shell is Bash now", repr(said_since(mark)))
    check("chsh" not in calls() and "usermod" not in calls(),
          "and changes no account itself (that is root's part)")
    time.sleep(1)
    key("Return")
    stop(m)

    # ----- Family: Sona Kids' tiles -----
    def child_tiles():
        try:
            with open(CHILD_TILES) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def focus_is(words, seconds=10):
        return wait(lambda: name_of(last_focus()) == words, seconds)

    m = open_on("family")
    choose = "Choose the tiles for the selected account..."
    check(tab_to(f"Parent ({ME}): normal account", 30), "Family: Tab reaches the list of accounts",
          last_focus())
    mark = len(log())
    check(tab_to(choose), "Tab reaches Choose the tiles for the selected account", last_focus())
    key("space")
    check(wait(lambda: any("Parent is not a kids account" in x for x in said_since(mark)), 10),
          "for a grown-up's account it says it is not a kids account", repr(said_since(mark)))
    check(tab_to(f"Parent ({ME}): normal account", back=True), "Shift+Tab goes back to the list")
    key("Down")
    check(focus_is("Conner (conner): Sona Kids account, screen reader off"),
          "Down selects Conner, a Sona Kids account", last_focus())
    check(tab_to(choose), "Tab reaches Choose the tiles again")
    key("space")
    first = "Learn and Play: on, not installed, so it can't be opened"
    check(focus_is(first, 20), "the tiles window opens on Sona's first tile, on", last_focus())
    check("pkexec" in calls() and "kids tiles conner" in calls(),
          "it read Conner's tiles through the password window (sona kids tiles conner)",
          calls()[-300:])
    names = [name_of(last_focus())]
    for _ in range(8):
        key("Tab")
        names.append(name_of(last_focus()))
    want = [first, "Turn the selected tile on or off", "Move up", "Move down", "Add a program...",
            "Remove the selected tile", "Put back Sona's tiles", "Cancel", "Save"]
    check(names == want, "Tab goes through the tiles, then each button, by name, in order",
          repr(names))
    key("Tab")
    check(focus_is(first), "and Tab after Save comes back to the tiles", last_focus())
    mark = len(log())
    key("Down")
    check(focus_is("Draw: on, not installed, so it can't be opened"), "Down reads Draw: on",
          last_focus())
    key("space")
    check(wait(lambda: any(x.startswith("Draw: off") for x in said_since(mark)), 10),
          "Space turns Draw off, and says so", repr(said_since(mark)))
    key("Down")
    check(focus_is("Music: on"), "Down reads Music: on (its program is there)", last_focus())
    check(tab_to("Move up"), "Tab reaches Move up")
    mark = len(log())
    key("space")
    check(wait(lambda: any("Music is number 2 of 3 now." in x for x in said_since(mark)), 10),
          "Move up moves Music up, and says where it is now", repr(said_since(mark)))
    check(tab_to("Add a program..."), "Tab reaches Add a program")
    key("space")
    time.sleep(1.5)
    xdo("type", "--delay", "30", "watcher")
    key("Return")
    time.sleep(0.8)
    mark = len(log())
    key("Return")
    check(wait(lambda: any("opens in a terminal" in x for x in said_since(mark)), 10),
          "a program that opens in a terminal can't be a tile, and it says why",
          repr(said_since(mark)))
    time.sleep(1)
    key("Return")
    time.sleep(1)
    check(tab_to("Add a program..."), "the focus comes back to the tiles window")
    key("space")
    time.sleep(1.5)
    xdo("type", "--delay", "30", "calculator")
    key("Return")
    time.sleep(0.8)
    mark = len(log())
    key("Return")
    check(wait(lambda: any("Added Calculator, at the end, on." in x for x in said_since(mark)), 10),
          "Add a program adds Calculator from the menu, at the end", repr(said_since(mark)))
    check(child_tiles() is None, "nothing is saved before Save")
    check(tab_to("Save"), "Tab reaches Save")
    mark = len(log())
    key("space")
    saved = wait(lambda: child_tiles(), 20)
    check([t.get("label") for t in saved or []] == ["Learn and Play", "Music", "Calculator"],
          "Save makes Conner's own list: Learn and Play, Music, Calculator (Draw is off)",
          repr(saved))
    calc = [t for t in saved or [] if t.get("label") == "Calculator"]
    check(calc and calc[0].get("command") == "gnome-calculator"
          and calc[0].get("icon") == "accessories-calculator",
          "the added tile runs the program without its field code, with its icon", repr(calc))
    check(wait(lambda: any("Saved. Conner's Sona Kids shows 3 tiles: Learn and Play, Music and "
                           "Calculator." in x for x in said_since(mark)), 10),
          "and says which tiles Conner has now", repr(said_since(mark)))
    time.sleep(1)
    key("Return")
    time.sleep(1)
    check(tab_to(choose), "the focus is back on the Family page", last_focus())
    key("space")
    check(focus_is("Learn and Play: on, not installed, so it can't be opened", 20),
          "opened again, it shows Conner's own list", last_focus())
    key("Down")
    key("Down")
    check(focus_is("Calculator: on, added by you, not installed, so it can't be opened"),
          "the added one says added by you", last_focus())
    key("Down")
    check(focus_is("Draw: off, not installed, so it can't be opened"),
          "and Draw, turned off, is still offered at the end", last_focus())
    key("Up")
    mark = len(log())
    key("Delete")
    check(wait(lambda: any("Took Calculator off." in x for x in said_since(mark)), 10),
          "Delete takes an added tile off", repr(said_since(mark)))
    check(tab_to("Put back Sona's tiles"), "Tab reaches Put back Sona's tiles")
    key("space")
    check(tab_to("Save"), "Tab reaches Save")
    mark = len(log())
    key("space")
    check(wait(lambda: not os.path.exists(CHILD_TILES), 20),
          "Sona's tiles back takes Conner's own list away (sona kids tiles conner reset)")
    check(wait(lambda: any("Conner has Sona's tiles again: Learn and Play, Draw and Music." in x
                           for x in said_since(mark)), 10),
          "and says Conner has Sona's tiles again", repr(said_since(mark)))
    time.sleep(1)
    key("Return")
    check("kids tiles conner reset" in calls(), "through sona kids tiles conner reset")
    stop(m)
finally:
    for p in reversed(started):
        stop(p)
    with open(os.path.join(OUT, "calls-copy"), "w") as f:
        f.write(calls())

if failures:
    try:
        with open(os.path.join(OUT, "sona.log"), errors="replace") as f:
            print("\nSona Manager's output:\n" + f.read()[-30000:])
    except OSError:
        pass
print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

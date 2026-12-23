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

    bwrap ... dbus-run-session -- PYTHON checks/manager-no-terminal-test.py SONA XVFB XDOTOOL WORK STANDINS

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

SONA, XVFB, XDOTOOL, WORK, STANDINS = sys.argv[1:6]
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
           "xdg-open"]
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
    assert number.isdigit() and number != "0", f"Xvfb gave display {number!r}"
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
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.environ.get("XDG_DATA_DIRS", ""),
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
        assert display != ":0"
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
finally:
    for p in reversed(started):
        stop(p)
    with open(os.path.join(OUT, "calls-copy"), "w") as f:
        f.write(calls())

print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

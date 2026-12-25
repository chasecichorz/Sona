#!/usr/bin/env python3
"""checks/clock-sounds-page-test.py: Sona Manager's Clock Sounds category
(the Talking Clock's recorded voices and chimes), on a hidden display, with
this folder's sona-clock (SONA_CLOCK) and a scratch home:

- Control+J finds Clock Sounds by "steve's talking clock";
- "Add a sound pack from a file" adds a zip as Steve's site has them,
  typed into the file chooser with the keyboard, and the list shows it;
- Enter on it says the time in its voice (a stand-in paplay keeps what was
  played, which must be the pack's own words);
- "Use the selected pack" makes the clock use it (clock.json), and the list
  says "in use";
- Delete asks first, with No as Enter's answer; Alt+Y removes it, and the
  clock is back on speech;
- "Get the list from Steve's Talking Clock" lists the packs on his page (a
  stand-in of it on 127.0.0.1, SONA_STEVE_VOICES), and Enter on one
  downloads and adds it, named as on his site.

    dbus-run-session -- python3 checks/clock-sounds-page-test.py SONA-FOLDER XVFB XDOTOOL WORK

As checks/feedback-page-test.py: a hidden display of its own (Xvfb picks a
free number), its own HOME, XDG_CONFIG_HOME and XDG_RUNTIME_DIR, the
session bus dbus-run-session gives it, NO_AT_BRIDGE=1 and stand-ins for
spd-say and paplay. xdotool types only into that display. Only the
processes this test started are stopped. The Python running it needs
pygobject3 and GTK 3.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import time
import wave
import zipfile

SONA, XVFB, XDOTOOL, WORK = sys.argv[1:5]
SONA_BIN = os.path.join(SONA, "sona-tools", "sona")
CLOCK = os.path.join(SONA, "sona-tools", "sona-clock")
OUT, BIN = os.path.join(WORK, "out"), os.path.join(WORK, "bin")
HOME, RUN = os.path.join(WORK, "home"), os.path.join(WORK, "run")
for folder in (OUT, BIN, HOME, RUN):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
SAID = os.path.join(OUT, "said")
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({SAID!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
with open(os.path.join(BIN, "paplay"), "w") as f:
    f.write(f"#!{sys.executable}\nimport os, shutil, sys\n"
            f"n = sum(1 for x in os.listdir({OUT!r}) if x.startswith('played'))\n"
            f"shutil.copyfile(sys.argv[1], os.path.join({OUT!r}, f'played-{{n}}.wav'))\n")
# sona-clock, run by Sona Manager, finds python3 by its first line: this one.
with open(os.path.join(BIN, "sona-clock"), "w") as f:
    f.write(f"#!/bin/sh\nPATH={BIN}:$PATH exec {sys.executable} {CLOCK} \"$@\"\n")
for name in ("spd-say", "paplay", "sona-clock"):
    os.chmod(os.path.join(BIN, name), 0o755)
PATH = BIN + ":" + os.path.dirname(sys.executable) + ":" + os.path.dirname(XDOTOOL)
assert shutil.which("spd-say", path=PATH) == os.path.join(BIN, "spd-say")
for name in ("linda", "orca", "speech-dispatcher"):
    assert shutil.which(name, path=PATH) is None, name

# A pack as Steve's site has them: every word its own value, so what was
# played can be read back.
WORDS = ([f"{n}.wav" for n in range(0, 21)] + ["30.wav", "40.wav", "50.wav", "o.wav", "00.wav",
                                               "its.wav", "AM.wav", "PM.wav"])
ZIP = os.path.join(WORK, "Test Voice.zip")
values = {}
with zipfile.ZipFile(ZIP, "w") as z:
    for i, name in enumerate(WORDS):
        part = os.path.join(WORK, "w.wav")
        with wave.open(part, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes((200 + i).to_bytes(2, "little") * 40)
        values[200 + i] = name.lower()
        z.write(part, f"Program Files/StevesClock/Test Voice/{name}")

# A stand-in for Steve's page of voices, with a Big Ben pack.
SITE = os.path.join(WORK, "site", "voices")
os.makedirs(SITE)
with zipfile.ZipFile(os.path.join(SITE, "Big Ben.zip"), "w") as z:
    for name in ("00.wav", "15.wav", "30.wav", "45.wav", "chime.wav"):
        z.write(os.path.join(WORK, "w.wav"), f"Program Files/StevesClock/Big Ben/{name}")
with open(os.path.join(SITE, "index.html"), "w") as f:
    f.write('<a href="mailto:steve@example.invalid">mail</a>\n'
            '<a href="Big%20Ben.zip">Big Ben</a>\n<a href="../index.php">Back</a>\n')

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


def stop_all():
    for p in reversed(started):
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


def heard(path):
    with wave.open(path) as w:
        data = w.readframes(w.getnframes())
    out, last = [], None
    for i in range(0, len(data), 2):
        v = int.from_bytes(data[i:i + 2], "little")
        if v != last:
            out.append(values.get(v, f"?{v}"))
            last = v
    return out


CONFIG = os.path.join(HOME, ".config", "sona", "clock.json")


def clock_setting(key):
    try:
        with open(CONFIG) as f:
            return json.load(f).get(key)
    except (OSError, ValueError):
        return None


try:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    start([sys.executable, "-m", "http.server", "--bind", "127.0.0.1", str(port)],
          {"PATH": PATH}, cwd=os.path.join(WORK, "site"), stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL)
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
        "XDG_DATA_HOME": os.path.join(HOME, ".local", "share"),
        "XDG_STATE_HOME": os.path.join(HOME, ".local", "state"),
        "XDG_CACHE_HOME": os.path.join(HOME, ".cache"),
        "DISPLAY": display, "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
        "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory",
        "LANG": "C.UTF-8", "SONA_DEBUG_FOCUS": "1", "XDG_CURRENT_DESKTOP": "Sona",
        "SONA_CLOCK": os.path.join(BIN, "sona-clock"),
        "SONA_STEVE_VOICES": f"http://127.0.0.1:{port}/voices/",
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.environ.get("XDG_DATA_DIRS", ""),
    }
    real = os.environ.get("REAL_DBUS", "")
    assert not real or env["DBUS_SESSION_BUS_ADDRESS"] != real, "the real session bus"
    assert "/run/user/" not in env["DBUS_SESSION_BUS_ADDRESS"], env["DBUS_SESSION_BUS_ADDRESS"]
    LOG = os.path.join(OUT, "sona.log")
    start([sys.executable, "-I", "-B", SONA_BIN, "gui"], env,
          stdout=open(LOG, "w"), stderr=subprocess.STDOUT)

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

    def focus_to(name, tries=20):
        for _ in range(tries):
            if name in last_focus():
                return True
            key("Tab")
        return name in last_focus()

    check(wait(lambda: focus_lines(), 40), "Sona Manager opens on the hidden display",
          log()[-2000:])
    wid = wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^Sona Manager$"],
                                      env={"DISPLAY": display}, capture_output=True,
                                      text=True).stdout.split(), 20)
    if wid:
        xdo("windowactivate", "--sync", wid[0])
        xdo("windowfocus", "--sync", wid[0])

    # ----- Control+J finds it -----
    before = len(focus_lines())
    key("ctrl+j")
    time.sleep(0.8)
    typed("steve's talking clock")
    time.sleep(0.5)
    key("Return")
    check(wait(lambda: any("| Clock Sounds |" in line or "page: clocksounds" in line
                           for line in focus_lines()[before:]), 8),
          "Control+J finds Clock Sounds by \"steve's talking clock\"", "\n".join(focus_lines()[-4:]))
    time.sleep(1.5)

    # ----- adding a pack from a file -----
    check(focus_to("Add a sound pack from a file"), "Tab reaches Add a sound pack from a file",
          last_focus())
    key("space")
    time.sleep(1.5)
    key("ctrl+l")
    typed(ZIP)
    key("Return")
    check(wait(lambda: "Added Test Voice, a talking voice" in log(), 30),
          "the zip is added, and that is said", log()[-1500:])
    folder = os.path.join(HOME, ".local", "share", "sona-clock", "voices", "test-voice")
    check(os.path.isdir(folder), "the pack is in the person's own folder")
    key("Return")              # the message
    time.sleep(0.5)

    # ----- Enter on it says the time in its voice -----
    check(focus_to("Test Voice, a talking voice"), "the list shows the pack", last_focus())
    key("Return")
    got = wait(lambda: [n for n in os.listdir(OUT) if n.startswith("played")], 15)
    words = heard(os.path.join(OUT, got[0])) if got else []
    check(words[:1] == ["its.wav"] and words[-1] in ("am.wav", "pm.wav") and len(words) >= 4,
          "Enter says the time in the pack's own words", words)

    # ----- Use it -----
    check(focus_to("Use the selected pack"), "Tab reaches Use the selected pack", last_focus())
    key("space")
    check(wait(lambda: clock_setting("voice") == "test-voice", 15),
          "Use the selected pack sets the clock's voice", clock_setting("voice"))
    check(wait(lambda: "in Test Voice's voice" in log(), 10), "and says so", log()[-800:])
    key("Return")
    time.sleep(0.5)
    check(focus_to("Test Voice, a talking voice, in use"), "the list says it is in use",
          last_focus())

    # ----- Delete asks, No first -----
    key("Delete")
    time.sleep(1)
    key("Return")              # Enter is No
    time.sleep(1)
    check(os.path.isdir(folder), "Enter at the question keeps the pack")
    check(focus_to("Test Voice, a talking voice, in use"), "back on the list", last_focus())
    key("Delete")
    time.sleep(1)
    key("alt+y")
    check(wait(lambda: not os.path.isdir(folder), 15), "Alt+Y removes it")
    check(wait(lambda: clock_setting("voice") == "speech", 10), "the clock is back on speech",
          clock_setting("voice"))

    key("Return")              # the message
    time.sleep(0.5)

    # ----- Steve's list -----
    check(focus_to("Get the list from Steve's Talking Clock", 30),
          "Tab reaches Get the list from Steve's Talking Clock", last_focus())
    key("space")
    check(wait(lambda: "1 packs on Steve's Talking Clock's site" in log(), 15),
          "the list is got, and how many is said", log()[-800:])
    check(focus_to("| Big Ben |", 30), "the site's pack is in the list", last_focus())
    key("Return")
    big = os.path.join(HOME, ".local", "share", "sona-clock", "voices", "big-ben")
    check(wait(lambda: os.path.isdir(big), 20), "Enter downloads and adds it", log()[-800:])
    check(wait(lambda: "Added Big Ben, a Big Ben chime" in log(), 10), "and says so")
finally:
    stop_all()

if failures:
    print(f"clock-sounds-page-test: {len(failures)} FAILED")
    sys.exit(1)
print("clock-sounds-page-test: all passed")

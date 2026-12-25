# checks/christmas-test.py: Sona's Christmas greeting (sona-sounds.py,
# christmasStep): said on December 25 only, once a year for each person, in
# the screen reader's voice when one takes it (Linda's agentSpeech socket),
# else by speech-dispatcher, and never in the middle of the night to a
# session that was already running.
#
#     python3 checks/christmas-test.py [FOLDER]
#
# FOLDER is Sona's source (the default: the folder above this one). Nothing
# real is spoken: spd-say is a stand-in on PATH, and the screen reader is a
# stand-in socket in a scratch XDG_RUNTIME_DIR.

import importlib.machinery
import importlib.util
import os
import shutil
import socket
import sys
import tempfile
import threading
import time

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failed = 0


def check(what, got, want):
    global failed
    if got == want:
        print(f"ok   {what}")
    else:
        failed += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


TMP = tempfile.mkdtemp(prefix="sona-xmas-")
# A short folder for the socket (a socket's path may be 108 characters at most).
RUN = tempfile.mkdtemp(prefix="x", dir="/tmp")
BIN = os.path.join(TMP, "bin")
SAID = os.path.join(TMP, "spd-said")
os.makedirs(BIN)
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{SAID}"\n')
os.chmod(os.path.join(BIN, "spd-say"), 0o755)
os.environ.update(PATH=BIN + ":" + os.environ.get("PATH", "/usr/bin:/bin"),
                  XDG_STATE_HOME=os.path.join(TMP, "state"), XDG_RUNTIME_DIR=RUN)
for name in ("SONA_XMAS_DATE", "SONA_XMAS_HOUR"):
    os.environ.pop(name, None)

path = os.path.join(ROOT, "sona-sounds.py")
loader = importlib.machinery.SourceFileLoader("sona_sounds", path)
spec = importlib.util.spec_from_loader("sona_sounds", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)


def spd_said():
    try:
        with open(SAID) as f:
            return f.read().splitlines()
    except OSError:
        return []


def fresh():
    for p in (SAID, m.christmasStateFile()):
        if os.path.exists(p):
            os.remove(p)


def step(date, hour, started=None):
    os.environ["SONA_XMAS_DATE"], os.environ["SONA_XMAS_HOUR"] = date, str(hour)
    return m.christmasStep(time.time() if started is None else started)


GREETING = "Ho ho ho! Merry Christmas from the Sona team!"
check("the greeting", m.CHRISTMAS, GREETING)

# christmasDue alone.
state = os.path.join(TMP, "due-state")
check("due on 12-25 after login", m.christmasDue("12-25", 3, 2026, True, state), True)
for day in ("12-24", "12-26", "01-01", "04-01"):
    check(f"not due on {day}", m.christmasDue(day, 12, 2026, True, state), False)
check("not at 3 in the morning to a session from the night before",
      m.christmasDue("12-25", 3, 2026, False, state), False)
check("at 8 in the morning to a session from the night before",
      m.christmasDue("12-25", 8, 2026, False, state), True)
with open(state, "w") as f:
    f.write("2026\n")
check("not again the same year", m.christmasDue("12-25", 12, 2026, True, state), False)
check("again the next year", m.christmasDue("12-25", 12, 2027, True, state), True)

# christmasStep, with no screen reader: speech-dispatcher says it, once.
fresh()
check("12-24: nothing said", (step("12-24", 12), spd_said()), (False, []))
check("12-25 after login: said", step("12-25", 12), True)
check("by speech-dispatcher, as important, word for word", spd_said(),
      [f"-P important -- {GREETING}"])
check("12-25 a minute later: not said again", (step("12-25", 12), len(spd_said())), (False, 1))
check("the year is noted", open(m.christmasStateFile()).read().strip(), str(time.localtime().tm_year))

# A session that began the day before: not before 8.
fresh()
yesterday = time.time() - 86400
check("running since yesterday, 2 in the morning: not yet",
      (step("12-25", 2, yesterday), spd_said()), (False, []))
check("running since yesterday, 9 in the morning: said",
      (step("12-25", 9, yesterday), len(spd_said())), (True, 1))

# With a screen reader: it gets the greeting, and speech-dispatcher says nothing.
fresh()
got = []
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(os.path.join(RUN, "sona-agent-speech.sock"))
server.listen(1)


def reader():
    conn, _ = server.accept()
    with conn:
        got.append(conn.recv(4096).decode())
        conn.sendall(b"ok\n")


t = threading.Thread(target=reader, daemon=True)
t.start()
check("with a screen reader: said", step("12-25", 12), True)
t.join(5)
server.close()
check("the screen reader got it as an alert from Sona",
      bool(got) and '"kind": "alert"' in got[0] and GREETING in got[0] and '"source": "Sona"' in got[0],
      True)
check("speech-dispatcher stayed quiet", spd_said(), [])

# The session starts it: a first look soon after login, then every minute.
src = open(path).read()
check("the session looks soon after login",
      "GLib.timeout_add_seconds(CHRISTMAS_FIRST_LOOK, christmasFirst)" in src, True)
check("then every minute", "GLib.timeout_add_seconds(60, christmasNow)" in src, True)
check("on every desktop (not only MATE)",
      src.index("christmasFirst)") > src.index("if not onSonaDesktop():\n\t\tstartAprilAndPower()"), True)

shutil.rmtree(TMP, ignore_errors=True)
shutil.rmtree(RUN, ignore_errors=True)
print("christmas-test: " + ("all passed" if not failed else f"{failed} FAILED"))
sys.exit(1 if failed else 0)

#!/usr/bin/env python3
"""checks/chat-window-test.py: Sona Chat's window (sona-barnard) opened
straight into a server and a channel, as Get Support's "Talk to a Sona
helper by voice" opens it.

The real window on a hidden display of the check's own, driving the real
Sona Chat in tone-test mode (no sound card), on a Mumble server of the
check's own on 127.0.0.1 with the channels Support and Quiet:

- sona-barnard --server ... --username "Ann Smith" --channel Support
  connects as Ann Smith (no name is set) and goes into Support;
- the server is put in the list once, under Sona's name;
- started again with --channel Quiet, the window already open moves there
  (and the second start ends at once);
- a wrong option is refused.

    python3 checks/chat-window-test.py WINDOW BARNARD MUMBLE-SERVER XVFB SCRATCH

Run it inside dbus-run-session, with HOME set to a scratch folder. Only its
own processes are stopped.
"""

import os
import re
import signal
import sqlite3
import subprocess
import sys
import time

WINDOW, BARNARD, MURMUR, XVFB, T = sys.argv[1:6]
PORT = 64911
procs = []
fails = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        fails.append(what)


def stop_all():
    for p in reversed(procs):
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()


def server_log():
    try:
        with open(T + "/m/murmur.log") as f:
            return f.read()
    except OSError:
        return ""


def wait_log(pattern, secs):
    end = time.time() + secs
    while time.time() < end:
        if re.search(pattern, server_log()):
            return True
        time.sleep(0.3)
    return False


# The server, with its two channels put in its database before it starts.
os.makedirs(T + "/m", exist_ok=True)
ini = T + "/m/murmur.ini"
with open(ini, "w") as f:
    f.write(f"database={T}/m/db.sqlite\nlogfile={T}/m/murmur.log\npidfile=\n"
            f"host=127.0.0.1\nport={PORT}\nusers=20\nbonjour=false\n")
subprocess.run([MURMUR, "-ini", ini, "-supw", "supersecret"], capture_output=True, timeout=30)
first = subprocess.Popen([MURMUR, "-fg", "-ini", ini], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
time.sleep(2)
first.terminate()
first.wait(10)
db = sqlite3.connect(T + "/m/db.sqlite")
for cid, name in ((1, "Support"), (2, "Quiet")):
    db.execute("insert into channels (server_id, channel_id, parent_id, name, inheritacl) "
               "values (1, ?, 0, ?, 1)", (cid, name))
db.commit()
db.close()
# In the foreground it writes its log to its output, not to logfile.
murmur = subprocess.Popen([MURMUR, "-fg", "-ini", ini], stdout=open(T + "/m/murmur.log", "w"),
                          stderr=subprocess.STDOUT)
procs.append(murmur)

xvfb = subprocess.Popen([XVFB, ":61", "-nolisten", "tcp", "-screen", "0", "1024x768x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
procs.append(xvfb)
time.sleep(2)

home = os.environ["HOME"]
with open(home + "/.barnard.toml", "w") as f:
    f.write("NotifyCommand = ''\n")
env = dict(os.environ, DISPLAY=":61", GDK_BACKEND="x11", NO_AT_BRIDGE="1",
           SONA_BARNARD_BIN=BARNARD,
           # The check's server has a certificate of its own making.
           SONA_BARNARD_EXTRA_ARGS=f"-insecure --tone-test --tone-out {T}/in.pcm",
           SONA_CHAT_SERVER=f"127.0.0.1:{PORT}")
env.pop("WAYLAND_DISPLAY", None)
address = f"127.0.0.1:{PORT}"

try:
    window = subprocess.Popen([WINDOW, "--server", address, "--username", "Ann Smith",
                               "--channel", "Support"], env=env,
                              stdout=open(T + "/window.out", "w"), stderr=subprocess.STDOUT)
    procs.append(window)
    check(wait_log(r"Moved Ann Smith:\d+\(-1\) to Support\[1:0\]", 40),
          "the window connects as Ann Smith and goes into Support")

    with open(home + "/.config/barnard/servers.conf") as f:
        servers = f.read()
    check(servers.count("127.0.0.1") == 1, "the server is in the list once")
    check("Sona Community" in servers, "it is listed under Sona's server name")

    again = subprocess.run([WINDOW, "--server", address, "--channel", "Quiet"], env=env,
                           capture_output=True, text=True, timeout=30)
    check(again.returncode == 0, "the second start hands its options over and ends")
    check(wait_log(r"Moved Ann Smith:\d+\(-1\) to Quiet\[2:0\]", 20),
          "the window already open moves to Quiet")
    check(len(re.findall(r"Authenticated", server_log())) == 1,
          "it stays on the same connection")
    check(window.poll() is None, "the window is still open")

    bad = subprocess.run([WINDOW, "--bogus"], env=env, capture_output=True, text=True,
                         timeout=30)
    check(bad.returncode == 2 and "unknown option --bogus" in bad.stderr,
          "a wrong option is refused")
    lonely = subprocess.run([WINDOW, "--channel", "Support"], env=env, capture_output=True,
                            text=True, timeout=30)
    check(lonely.returncode == 2, "--channel without --server is refused")
finally:
    stop_all()

if fails:
    print("--- window output ---")
    print(open(T + "/window.out").read())
    print("--- server log ---")
    print(server_log())
    sys.exit(1)
print("ALL PASSED")

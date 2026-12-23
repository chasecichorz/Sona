#!/usr/bin/env python3
"""checks/session-tell-test.py: a part of the Sona desktop that keeps
stopping is said aloud, not only logged (sona-tools/sona-session).

- A part that stops five times in a minute is left stopped, and the person
  is told which part, how to start it again and where to get help.
- One that stops less often is started again, and nothing is said.
- What is told goes to the screen reader (the agent speech socket in
  XDG_RUNTIME_DIR) when notifications can't be sent, and only when that
  is not there either to speech-dispatcher (a stand-in spd-say here).

    python3 checks/session-tell-test.py SONA

Needs PyGObject. Nothing real is reached: there is no session bus (its
address is a path that does not exist), the runtime folder is a scratch
folder, and spd-say is a stand-in that only writes down what it was given.
"""

import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
import sys
import tempfile
import threading

TOP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..")
scratch = tempfile.mkdtemp(prefix="sst-", dir="/tmp")
failures = []


def check(ok, what, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + (f" ({detail})" if detail and not ok else ""))
    if not ok:
        failures.append(what)


try:
    run = os.path.join(scratch, "run")
    os.makedirs(run, mode=0o700)
    bindir = os.path.join(scratch, "bin")
    os.makedirs(bindir)
    said_file = os.path.join(scratch, "spd-say.log")
    with open(os.path.join(bindir, "spd-say"), "w") as f:
        f.write(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {said_file}\n")
    os.chmod(os.path.join(bindir, "spd-say"), 0o755)
    os.environ.update(
        PATH=bindir + ":" + os.environ.get("PATH", ""),
        XDG_RUNTIME_DIR=run,
        DBUS_SESSION_BUS_ADDRESS="unix:path=" + os.path.join(scratch, "no-bus"),
        HOME=os.path.join(scratch, "home"))
    assert shutil.which("spd-say") == os.path.join(bindir, "spd-say")

    loader = importlib.machinery.SourceFileLoader(
        "sona_session", os.path.join(TOP, "sona-tools", "sona-session"))
    spec = importlib.util.spec_from_loader("sona_session", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)

    # ----- five stops in a minute: left stopped, and said -----
    told = []
    real_tell = m.tell
    m.tell = told.append
    timeouts = []
    m.GLib.timeout_add = lambda ms, fn, *a: timeouts.append((ms, fn, a))

    class Process:
        pid = 4242

        def wait(self, timeout=None):
            return 0

    class FakeSession:
        ending = False
        start_again = None

    part = m.Part("the keys", ["sona-keys"], restart=True)
    part.process = Process()
    part.starts = [m.time.monotonic()] * 2
    m.Session.stopped(FakeSession(), 4242, 1, part)
    check(not part.gave_up and timeouts and not told,
          "a part that stopped twice is started again, and nothing is said")
    part.starts = [m.time.monotonic()] * 5
    timeouts.clear()
    m.Session.stopped(FakeSession(), 4242, 1, part)
    check(part.gave_up and not timeouts, "a part that stopped five times in a minute is left stopped")
    check(len(told) == 1 and "the keys" in told[0] and "keeps stopping" in told[0]
          and "Logging out and back in" in told[0] and "Control+Alt+H" in told[0],
          "and the person is told which part, how to get it back, and where to get help",
          repr(told))
    m.tell = real_tell

    # ----- where it is said -----
    got = []

    def reader():
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(os.path.join(run, "sona-agent-speech.sock"))
        srv.listen(1)
        conn, _ = srv.accept()
        got.append(json.loads(conn.recv(4096).decode()))
        conn.sendall(b"ok\n")
        conn.close()
        srv.close()
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    while not os.path.exists(os.path.join(run, "sona-agent-speech.sock")):
        pass
    m.tell("Test one.")
    t.join(5)
    check(got and got[0].get("text") == "Test one." and got[0].get("kind") == "alert",
          "with no notifications, the screen reader is told, as an alert", repr(got))
    check(not os.path.exists(said_file), "and speech-dispatcher says nothing as well")
    os.remove(os.path.join(run, "sona-agent-speech.sock"))
    m.tell("Test two.")
    said = open(said_file).read() if os.path.exists(said_file) else ""
    check("Test two." in said, "with no screen reader either, speech-dispatcher says it", said)
finally:
    shutil.rmtree(scratch, ignore_errors=True)

print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

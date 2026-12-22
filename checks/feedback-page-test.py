#!/usr/bin/env python3
"""checks/feedback-page-test.py: Sona Manager's Feedback category, on a
hidden display, sending to the real feedback service run here on
127.0.0.1 (feedback-server/sona-feedback-server) with a scratch database:

- Control+J finds Feedback by "feature request" and by "report a problem";
- the page's Tab stops are named, in order: the two kinds, Title,
  Description, the details check box, the read-only box with exactly what
  is sent about this computer, the private check box, Send, Result;
- a problem report typed with the keyboard is sent, with the details shown
  in the box (and no computer name), and is public on the server;
- a feature request sent with "This is private" checked is private there;
- a title that is too short is refused at once, and nothing is sent;
- each answer is said (SONA_DEBUG_FOCUS prints what is said) and the focus
  goes to the Result box.

    dbus-run-session -- python3 checks/feedback-page-test.py SONA-FOLDER XVFB XDOTOOL WORK

Everything runs on a hidden display of its own (Xvfb picks a free number),
with its own HOME, XDG_CONFIG_HOME and XDG_RUNTIME_DIR, on the session bus
dbus-run-session gives it, with NO_AT_BRIDGE=1 (no accessibility bus) and a
stand-in spd-say. xdotool types only into that display. Only the processes
this test started are stopped. The Python running it needs pygobject3 and
GTK 3.
"""

import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time

SONA, XVFB, XDOTOOL, WORK = sys.argv[1:5]
SONA_BIN = os.path.join(SONA, "sona-tools", "sona")
SERVER = os.path.join(SONA, "feedback-server", "sona-feedback-server")

OUT, BIN = os.path.join(WORK, "out"), os.path.join(WORK, "bin")
HOME, RUN = os.path.join(WORK, "home"), os.path.join(WORK, "run")
for folder in (OUT, BIN, HOME, RUN, os.path.join(WORK, "state"), os.path.join(WORK, "cred")):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
SAID = os.path.join(OUT, "said")
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({SAID!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)
# Nothing that talks may be found but the stand-in.
PATH = BIN + ":" + os.path.dirname(sys.executable) + ":" + os.path.dirname(XDOTOOL)
assert shutil.which("spd-say", path=PATH) == os.path.join(BIN, "spd-say")
for name in ("linda", "orca", "speech-dispatcher"):
    assert shutil.which(name, path=PATH) is None, name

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


try:
    # ----- the feedback service, as on the server, with a scratch database -----
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with open(os.path.join(WORK, "cred", "feed-secret"), "w") as f:
        f.write("x" * 40)
    db_path = os.path.join(WORK, "state", "feedback.sqlite")
    server_env = {"PATH": PATH, "HOME": HOME, "SONA_FEEDBACK_PORT": str(port),
                  "SONA_FEEDBACK_DB": db_path, "CREDENTIALS_DIRECTORY": os.path.join(WORK, "cred"),
                  "NTFY_URLS": "http://127.0.0.1:9"}
    start([sys.executable, "-I", "-B", SERVER], server_env,
          stdout=subprocess.DEVNULL, stderr=open(os.path.join(OUT, "server.log"), "w"))

    def answers():
        try:
            with socket.create_connection(("127.0.0.1", port), 1):
                return True
        except OSError:
            return False
    check(wait(answers), "the stand-in feedback service answers")

    # ----- a hidden display -----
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
        "XDG_STATE_HOME": os.path.join(HOME, ".local", "state"),
        "XDG_CACHE_HOME": os.path.join(HOME, ".cache"),
        "DISPLAY": display, "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
        "NO_AT_BRIDGE": "1", "GDK_BACKEND": "x11", "GSETTINGS_BACKEND": "memory",
        "LANG": "C.UTF-8", "SONA_DEBUG_FOCUS": "1", "XDG_CURRENT_DESKTOP": "Sona",
        "SONA_FEEDBACK_URL": f"http://127.0.0.1:{port}/feedback",
        "GI_TYPELIB_PATH": os.environ.get("GI_TYPELIB_PATH", ""),
        "XDG_DATA_DIRS": os.environ.get("XDG_DATA_DIRS", ""),
    }
    # The real bus must not be the one in use.
    real = os.environ.get("REAL_DBUS", "")
    assert not real or env["DBUS_SESSION_BUS_ADDRESS"] != real, "the real session bus"
    assert "/run/user/" not in env["DBUS_SESSION_BUS_ADDRESS"], env["DBUS_SESSION_BUS_ADDRESS"]
    LOG = os.path.join(OUT, "sona.log")
    manager = start([sys.executable, "-I", "-B", SONA_BIN, "gui"], env,
                    stdout=open(LOG, "w"), stderr=subprocess.STDOUT)

    def log():
        with open(LOG, errors="replace") as f:
            return f.read()

    def focus_lines():
        return [line for line in log().splitlines() if line.startswith("focus:")]

    def xdo(*args):
        subprocess.run([XDOTOOL, *args], env={"DISPLAY": display, "PATH": PATH}, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.25)

    def key(*keys):
        for k in keys:
            xdo("key", "--clearmodifiers", k)

    def typed(text):
        xdo("type", "--delay", "8", text)

    def last_focus():
        lines = focus_lines()
        return lines[-1] if lines else ""

    def focus_to(name, tries=14):
        for _ in range(tries):
            if f"| {name} |" in last_focus():
                return True
            key("Tab")
        return f"| {name} |" in last_focus()

    def rows():
        if not os.path.exists(db_path):
            return []
        db = sqlite3.connect(db_path)
        db.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in db.execute("SELECT * FROM items ORDER BY id")]
        finally:
            db.close()

    check(wait(lambda: focus_lines(), 40), "Sona Manager opens on the hidden display",
          log()[-2000:])
    wid = wait(lambda: subprocess.run([XDOTOOL, "search", "--name", "^Sona Manager$"],
                                      env={"DISPLAY": display}, capture_output=True,
                                      text=True).stdout.split(), 20)
    if wid:
        xdo("windowactivate", "--sync", wid[0])
        xdo("windowfocus", "--sync", wid[0])

    # ----- Control+J finds it by its other names -----
    def jump(words):
        before = len(focus_lines())
        key("ctrl+j")
        time.sleep(0.8)
        typed(words)
        time.sleep(0.5)
        key("Return")
        return before

    for words in ("feature request", "report a problem", "bug", "suggest"):
        jump("log")
        time.sleep(1.0)
        before = jump(words)
        got = wait(lambda: any("| Feedback |" in line for line in focus_lines()[before:]), 8)
        check(got, f"Control+J, {words!r}, finds Feedback", "\n".join(focus_lines()[-4:]))

    # ----- the page's stops, in order -----
    focus_to("Report a problem")
    seen = []
    for _ in range(9):
        line = last_focus()
        seen.append(line.split("|")[1].strip() if "|" in line else line)
        key("Tab")
    want = ["Report a problem", "Request a feature", "Title", "Description",
            "Include basic details about this computer", "What will be sent about this computer",
            "This is private: send it only to the Sona team", "Send", "Result"]
    check(seen == want, "the Tab stops are named and in order", repr(seen))

    # ----- a problem report -----
    focus_to("Title")
    typed("Feedback page test report")
    key("Tab")
    typed("This is a test report typed into the Feedback page on a hidden display.")
    key("Return")
    typed("A second line.")
    check(focus_to("Send"), "Tab reaches Send")
    key("space")
    got = wait(lambda: rows(), 20)
    row = got[0] if got else {}
    check(row.get("state") == "approved" and row.get("kind") == "problem",
          "the report is sent and is public on the server", repr(row)[:400])
    check(row.get("text", "").endswith("A second line.") and "\n" in row.get("text", ""),
          "the description keeps its lines", repr(row.get("text")))
    details = row.get("details", "")
    check("Linux kernel:" in details and "Processor:" in details,
          "the basic details went with it", repr(details))
    check(socket.gethostname() not in details and "Computer name" not in details,
          "the computer's name is not among them", repr(details))
    check(wait(lambda: "| Result |" in last_focus(), 5), "the focus goes to the Result box",
          last_focus())
    check(wait(lambda: "said: Thank you. It will be on GitHub" in log(), 5),
          "the answer is said", log()[-800:])

    # ----- a private feature request, without the details -----
    focus_to("Request a feature")
    key("space")
    focus_to("Title")
    typed("Private feature request from the page test")
    key("Tab")
    typed("Please keep this one private, it is only a test of the check box.")
    focus_to("Include basic details about this computer")
    key("space")
    focus_to("This is private: send it only to the Sona team")
    key("space")
    focus_to("Send")
    key("space")
    got = wait(lambda: len(rows()) >= 2, 20)
    row = rows()[1] if got else {}
    check(row.get("state") == "private" and row.get("why") == "asked"
          and row.get("kind") == "feature", "a private feature request is private",
          repr(row)[:400])
    check(row.get("details") == "", "with the check box off, no details are sent",
          repr(row.get("details")))

    # ----- too short: refused at once -----
    focus_to("Title")
    typed("Hi")
    key("Tab")
    typed("This description is long enough to be taken.")
    focus_to("Send")
    key("space")
    time.sleep(2)
    check(len(rows()) == 2, "a title that is too short is not sent")
    check("said: The title is too short" in log(), "and the person is told why",
          log()[-800:])
    check(manager.poll() is None, "Sona Manager is still running")
    errors = [line for line in log().splitlines() if "Traceback" in line]
    check(not errors, "no errors in Sona Manager's output", log()[-2000:])
finally:
    stop_all()

if failures:
    print(f"{len(failures)} FAILED: " + "; ".join(failures))
    sys.exit(1)
print("All Feedback page checks passed.")

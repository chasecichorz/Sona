#!/usr/bin/env python3
"""checks/kids-password-test.py: the parent's password check that leaves
Sona Kids (check_password in sona-tools/sona-kids), against stand-ins for
su, so no real account is asked.

Until December 22, 2026 the check typed the password 0.4 seconds after
starting su. When su was slower to ask, the password was thrown away (su
clears what was typed before it asks), the window froze for up to 15
seconds and then said the password was wrong. Now:
  - a su that takes two seconds to ask still gets the password: right is yes
  - the same slow su with a wrong password: no
  - a su that never asks: no, and the password is never typed
  - a su that asks but never answers: no, within the time allowed
  - a su that stops before asking: no

    python3 checks/kids-password-test.py [SONA]   (part of the programs check)
"""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import time
import types

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
sys.dont_write_bytecode = True


# sona-kids is a GTK program; the check itself needs none of GTK, so a
# stand-in for gi lets it load where GTK is not installed.
class _Anything:
    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return _Anything


gi = types.ModuleType("gi")
gi.require_version = lambda *args: None
repo = types.ModuleType("gi.repository")
for name in ("Gdk", "GLib", "Gtk", "Pango"):
    setattr(repo, name, _Anything())
gi.repository = repo
sys.modules["gi"] = gi
sys.modules["gi.repository"] = repo

loader = importlib.machinery.SourceFileLoader(
    "sona_kids", os.path.join(TOP, "sona-tools", "sona-kids"))
kids = importlib.util.module_from_spec(importlib.util.spec_from_loader("sona_kids", loader))
loader.exec_module(kids)

failures = passes = 0


def check(ok, what):
    global failures, passes
    if ok:
        passes += 1
    else:
        failures += 1
    print(("ok   " if ok else "FAIL ") + what, flush=True)


folder = tempfile.mkdtemp(prefix="kids-password-test-")
typed_log = os.path.join(folder, "typed")

# A stand-in su: "su USER -c true". It waits DELAY seconds, throws away
# anything typed so far (as the real su does when it turns echo off), asks
# "Password: ", and succeeds only for "right". MODE "silent" never asks,
# "hang" asks and never answers, "quit" stops before asking.
STAND_IN = f"""#!{sys.executable}
import os, sys, termios, time
mode, delay = os.environ["SU_MODE"], float(os.environ["SU_DELAY"])
time.sleep(delay)
if mode == "quit":
    sys.exit(1)
if mode == "silent":
    time.sleep(60)
    sys.exit(1)
termios.tcflush(0, termios.TCIFLUSH)
sys.stdout.write("Password: ")
sys.stdout.flush()
line = sys.stdin.readline().rstrip("\\n")
with open({typed_log!r}, "a") as f:
    f.write(line + "\\n")
if mode == "hang":
    time.sleep(60)
time.sleep(0.2)
sys.exit(0 if line == "right" and sys.argv[1:] == ["parent", "-c", "true"] else 1)
"""
su = os.path.join(folder, "su")
with open(su, "w") as f:
    f.write(STAND_IN)
os.chmod(su, 0o755)


def run(mode, delay, password, **waits):
    os.environ["SU_MODE"], os.environ["SU_DELAY"] = mode, str(delay)
    if os.path.exists(typed_log):
        os.remove(typed_log)
    began = time.monotonic()
    answer = kids.check_password("parent", password, su=su, **waits)
    typed = open(typed_log).read() if os.path.exists(typed_log) else None
    return answer, time.monotonic() - began, typed


answer, took, typed = run("ask", 0, "right")
check(answer is True, "a quick su and the right password: yes")

answer, took, typed = run("ask", 2, "right")
check(answer is True and typed == "right\n",
      f"a su that takes 2 seconds to ask still gets the password (took {took:.1f} s)")

answer, took, typed = run("ask", 2, "wrong")
check(answer is False, "a slow su and a wrong password: no")

answer, took, typed = run("silent", 0, "right", prompt_wait=2, answer_wait=2)
check(answer is False and typed is None and took < 10,
      f"a su that never asks: no, nothing typed, gave up in {took:.1f} s")

answer, took, typed = run("hang", 0, "right", prompt_wait=2, answer_wait=2)
check(answer is False and took < 10,
      f"a su that asks and never answers: no, gave up in {took:.1f} s")

answer, took, typed = run("quit", 0, "right")
check(answer is False and typed is None, "a su that stops before asking: no")

check(kids.check_password("parent", "", su=su) is False, "no password: no")
check(kids.check_password("", "right", su=su) is False, "no grown-up: no")

check(kids._su_prompt(b"Password: ") and kids._su_prompt(b"\r\nPassword:")
      and not kids._su_prompt(b"Last login: today\r\n"),
      "su's question is recognised, other lines are not")

print(f"{passes} passed, {failures} failed")
sys.exit(1 if failures else 0)

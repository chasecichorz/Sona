# checks/first-start-door-test.py: the root part of the graphical first-start
# setup (sona-tools/sona-first-start-graphical serve), without a virtual
# machine.
#
#     python3 checks/first-start-door-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Everything happens in a scratch folder that stands in for /run,
# /var/lib/sona and the setup account's home; systemctl, loginctl, making
# the account and building are stand-ins, and the window is a small client
# talking through the real door (a Unix socket in the scratch folder).
#
# What it proves:
#   - When the text setup takes over: the login screen failing or started
#     again twice, no window in time, the setup's session ending twice
#     (once it is started again), the window asking; and that nothing
#     takes over while the account is being made.
#   - Getting ready: the automatic login file names the setup account and
#     its session, the door only opens for root and the setup account, and
#     the setup account's home is emptied without following a link out.
#   - The door: the speed is kept for a restart, the answers are applied
#     once (a second try is refused), the build's progress comes through,
#     another account's call is refused, and the password typed is in no
#     output and no file.
#   - Falling back: the login screen stops, the text marks are written,
#     the automatic login is gone, it is said aloud, and the text setup
#     starts. A computer where the graphical setup failed before goes
#     straight to text.
#   - Finishing: only after the account is made, then the automatic login,
#     the speed note and the home are gone, and the computer restarts.
#   - A setup account made before December 24, 2026 gets the number the
#     login screen's automatic login needs.

import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
ROOT = tempfile.mkdtemp(prefix="fs-door-")
os.environ.update(SONA_FIRST_START_ROOT=ROOT,
                  SONA_FIRST_START_PROGRAM=os.path.join(TOP, "sona-tools", "sona-first-start"),
                  SONA_FIRST_START_READY_WAIT="0.6", SONA_FIRST_START_FINISH_WAIT="0.6",
                  SONA_FIRST_START_TICK="0.05")
PASSWORD = "pw-Secret-4711"
failures = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def inside(path):
    return os.path.join(ROOT, path.lstrip("/"))


g = load("sona_first_start_graphical", os.path.join(TOP, "sona-tools", "sona-first-start-graphical"))
fs = g.fs

# ---------- stand-ins ----------

ran = []
state = {"login": "active", "restarts": 0, "alive": True}
g.systemctl = lambda *a: ran.append(("systemctl",) + a) or 0
g.run = lambda cmd, timeout=60: ran.append(tuple(cmd)) or 0
g.login_state = lambda: (state["login"], state["restarts"])
g.setup_session_alive = lambda: state["alive"]
g.setup_ids = lambda: (os.getuid(), os.getgid())
g.processes_of = lambda uid: 0
made, written, finished, said = [], [], [], []
fs.make_account = lambda a, pw: made.append((a["account"], pw))
fs.write_setup = lambda a: written.append(dict(a))
fs.remove_account = lambda name: None
fs.finished = lambda restart: finished.append(restart)


def build(say):
    say("Still setting up, half a minute so far.", interrupt=False)
    return "/nix/store/kims-system", ""


fs.build_system = build


class Voice:
    def start(self):
        pass

    def say(self, text, interrupt=True):
        said.append(text)

    def wait(self, limit):
        pass


# Everything logged goes here too, to look for the password in it.
logged = io.StringIO()
real_stderr = sys.stderr


class Both(io.TextIOBase):
    def write(self, text):
        logged.write(text)
        return real_stderr.write(text)

    def flush(self):
        real_stderr.flush()


sys.stderr = Both()

# ---------- when the text setup takes over ----------

B = g.Brain
b = B(0)
check("nothing happens while the window is coming", b.tick(0.3, "active", 0, False) is None)
check("no window in time: the text setup", (b.tick(0.7, "active", 0, False) or "").startswith("text:"))
b = B(0)
check("the login screen failing: the text setup at once",
      (b.tick(0.1, "failed", 0, False) or "").startswith("text:"))
b = B(0)
check("the login screen started again twice by systemd: the text setup",
      (b.tick(0.1, "activating", 2, False) or "").startswith("text:"))
b = B(0)
b.ready = True
first = b.tick(1, "active", 0, False)
b.ready = True
second = b.tick(2, "active", 0, False)
check("the setup's session ending: started once more, then the text setup",
      first == "restart" and (second or "").startswith("text:"))
b = B(0)
b.applying = True
check("nothing takes over while the account is being made",
      b.tick(99, "failed", 5, False) is None)
b = B(0)
b.applied_at = 0
check("once the account is made, the setup ends when asked, or by itself after a while",
      b.tick(0.1, "active", 0, True) is None and b.tick(0.7, "active", 0, True) == "finish")
b = B(0)
b.text_asked = "asked for"
check("the window asking for the text setup", b.tick(0, "active", 0, True) == "text: asked for")

# ---------- getting ready ----------

home = inside(g.SETUP_HOME)
os.makedirs(os.path.join(home, ".config", "linda"))
with open(os.path.join(home, ".config", "linda", "nvda.log"), "w") as f:
    f.write("old\n")
outside = os.path.join(ROOT, "precious")
os.makedirs(outside)
with open(os.path.join(outside, "file"), "w") as f:
    f.write("keep\n")
os.symlink(outside, os.path.join(home, "link-out"))
os.makedirs(inside("/var/lib/sona"))
with open(inside(fs.FLAG), "w") as f:
    f.write("Remove everything\n")

gr = g.Graphical(Voice)
check("getting ready works", gr.prepare() is True)
with open(inside(g.LIGHTDM_FILE)) as f:
    lightdm = f.read()
check("the automatic login names the setup account and its session",
      "autologin-user=sona-setup\n" in lightdm and "autologin-session=sona-first-start\n" in lightdm
      and "[Seat:*]" in lightdm)
check("the door is there, for root and the setup account only",
      os.stat(inside(g.RUN)).st_mode & 0o777 == 0o750
      and os.stat(inside(g.DOOR)).st_mode & 0o777 == 0o660)
check("the setup account's home is emptied", os.listdir(home) == [])
check("without following a link out of it", os.path.exists(os.path.join(outside, "file")))


def ask(request, uid_ok=True):
    """A request through the door; the answers, one per line."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(10)
        s.connect(inside(g.DOOR))
        try:
            s.sendall((json.dumps(request) + "\n").encode())
        except (BrokenPipeError, ConnectionResetError):
            # Refused: the door closed before the request was sent.
            return []
        data = b""
        while True:
            try:
                chunk = s.recv(65536)
            except (socket.timeout, ConnectionResetError):
                break
            if not chunk:
                break
            data += chunk
    return [json.loads(line) for line in data.decode().splitlines() if line.strip()]


hello = ask({"do": "hello"})
check("hello: no speed chosen yet", hello and hello[0].get("ok") and hello[0].get("rate") is None)
check("the speed is kept for a restart",
      ask({"do": "rate", "rate": {"percent": 30, "linda_rate": 30, "speechd_rate": -40}})[0]["ok"]
      and ask({"do": "hello"})[0]["rate"] == {"percent": 30, "linda_rate": 30, "speechd_rate": -40})
check("a speed that makes no sense is not kept",
      ask({"do": "rate", "rate": {"percent": 500}})[0]["ok"] is False)
check("finishing before the account is made is refused", ask({"do": "finish"})[0]["ok"] is False)
ask({"do": "ready"})
check("ready is noted", gr.brain.ready is True)

answers = {"name": "Kim Lee", "account": "kim", "autologin": True, "hostname": "kims-pc",
           "rate": {"percent": 30, "linda_rate": 30, "speechd_rate": -40}, "extra": "dropped"}
lines = ask({"do": "apply", "answers": answers, "password": PASSWORD})
check("the build's progress comes through the door",
      any(line.get("progress", "").startswith("Still setting up") for line in lines))
check("and then that it worked", lines and lines[-1] == {"ok": True})
check("the account is made with the password typed", made == [("kim", PASSWORD)])
check("the answers are written as the text setup writes them, and nothing else",
      written == [{k: answers[k] for k in ("name", "account", "autologin", "hostname", "rate")}])
with open(inside(fs.STATE)) as f:
    check("the system made is noted, for a power cut", json.load(f).get("system") == "/nix/store/kims-system")
check("a second try is refused", ask({"do": "apply", "answers": answers,
                                      "password": PASSWORD})[-1]["ok"] is False and len(made) == 1)

# Another account's call: no answer at all.
gr.ids = (os.getuid() + 4242, os.getgid())
if os.getuid() != 0:
    check("another account's call is refused", ask({"do": "hello"}) == [])
gr.ids = (os.getuid(), os.getgid())

# ---------- finishing ----------

check("finishing is said yes to, now that the account is made", ask({"do": "finish"})[0]["ok"])
with open(os.path.join(home, "left-over"), "w") as f:
    f.write("x\n")
runner = threading.Thread(target=gr.watch, daemon=True)
runner.start()
runner.join(10)
check("the setup ends, in the watching part", not runner.is_alive() and finished == [True])
check("the automatic login and the speed note are gone",
      not os.path.exists(inside(g.LIGHTDM_FILE)) and not os.path.exists(inside(g.RATE_FILE)))
check("the login screen and the setup account's programs are stopped",
      ("systemctl", "stop", g.LOGIN_UNIT) in ran and ("loginctl", "terminate-user", "sona-setup") in ran)
check("the setup account's home is emptied again", os.listdir(home) == [])
check("the door is closed", not os.path.exists(inside(g.DOOR)))

# ---------- falling back ----------

ran.clear()
said.clear()
gr = g.Graphical(Voice)
gr.prepare()
runner = threading.Thread(target=gr.watch, daemon=True)
runner.start()
runner.join(10)
check("no window in time: the text setup takes over", not runner.is_alive())
check("the text setup's marks are written",
      os.path.exists(inside(g.TEXT_MARK)) and os.path.exists(inside(g.TEXT_LATER)))
check("the automatic login is gone", not os.path.exists(inside(g.LIGHTDM_FILE)))
check("the login screen stops, then the text setup starts",
      ("systemctl", "stop", g.LOGIN_UNIT) in ran
      and ("systemctl", "start", "--no-block", g.TEXT_UNIT) in ran
      and ran.index(("systemctl", "stop", g.LOGIN_UNIT))
      < ran.index(("systemctl", "start", "--no-block", g.TEXT_UNIT)))
check("it is said aloud", said == [g.FELL_BACK])
check("a computer where it failed before goes straight to text", g.Graphical(Voice).prepare() is False)
os.remove(inside(g.TEXT_LATER))

ran.clear()
gr = g.Graphical(Voice)
gr.prepare()
runner = threading.Thread(target=gr.watch, daemon=True)
runner.start()
ask({"do": "text", "why": "reader"})
runner.join(10)
check("the window can hand over to the text setup (Alt+T, or no screen reader)",
      not runner.is_alive() and ("systemctl", "start", "--no-block", g.TEXT_UNIT) in ran)
with open(inside(g.TEXT_MARK)) as f:
    check("and why is noted", "screen reader" in f.read())

# ---------- an older setup account ----------

# Made before December 24, 2026, it has a small number, which the login
# screen won't log in by itself: it gets 29999 before anything else.
os.remove(inside(g.TEXT_LATER))
calls = []
numbers = iter([(500, os.getgid()), (29999, os.getgid())])
g.setup_ids = lambda: next(numbers)
g.run = lambda cmd, timeout=60: calls.append(tuple(cmd)) or 0
gr = g.Graphical(Voice)
check("an older setup account gets the number 29999 first",
      gr.prepare() is True and ("usermod", "--uid", "29999", "sona-setup") in calls
      and gr.ids[0] == 29999)
gr.close_door()
g.setup_ids = lambda: (os.getuid(), os.getgid())

# ---------- the text setup keeps the speed chosen here ----------

g.keep_rate({"percent": 30, "linda_rate": 30, "speechd_rate": -40})
check("the text setup takes the speed chosen in the window", fs.known_speed() == 30)
with open(inside(g.RATE_FILE), "w") as f:
    f.write('{"percent": 0}')
check("but not a speed that makes no sense", fs.known_speed() is None)
os.remove(inside(g.RATE_FILE))
check("and with none, it asks", fs.known_speed() is None)

# ---------- no password anywhere ----------

sys.stderr = real_stderr
check("the password is in nothing logged", PASSWORD not in logged.getvalue())
found = []
for folder, _dirs, files in os.walk(ROOT):
    for name in files:
        try:
            with open(os.path.join(folder, name), errors="replace") as f:
                if PASSWORD in f.read():
                    found.append(name)
        except OSError:
            pass
check("the password is in no file", found == [])

shutil.rmtree(ROOT, ignore_errors=True)
print()
if failures:
    print(f"{len(failures)} FAILED:")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("The graphical first-start setup's root part: all checks passed.")

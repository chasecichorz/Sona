# checks/first-start-window-test.py: the graphical first-start setup's window
# (sona-first-start-graphical window --demo), read through the accessibility
# layer as a screen reader reads it, on a hidden display.
#
#     nix build -L .#checks.x86_64-linux.first-start-window
#
#     python3 checks/first-start-window-test.py SONA-FOLDER XVFB XDOTOOL \
#         DBUS-DAEMON AT-SPI2-CORE WORK-FOLDER [MARCO]
#
# Everything is private: an Xvfb display chosen by Xvfb itself, an
# accessibility bus of its own (a dbus-daemon with at-spi's settings, on a
# socket in WORK-FOLDER), and a session bus from dbus-run-session around it.
# Nothing speaks (the demo's voice only writes down what it would say), and
# nothing is made (the demo's door only writes down what it was handed).
# A listener writes down every focus change and announcement, the way the
# screen reader hears them; keys are typed with xdotool, and buttons are
# pressed through the accessibility layer, as a click would.
#
# Three runs:
#   1. Online: the speed chooser by its keys, every question with Enter,
#      Escape, F1 and the Back, Next and Repeat question buttons, a name and
#      passwords that are turned down, the Ready page's Change button, and
#      the account made; the answers reach the door, the password only as
#      its length, and the password is never in what was read out.
#   2. Offline, with a made-up failure: the usual speed (Escape), the Wi-Fi
#      page (a wrong password, then the right one), the build failing once,
#      and Try again.
#   3. Use the text setup (Alt+T), and its question.

import json
import os
import signal
import subprocess
import sys
import time

if sys.argv[1:2] == ["listen"]:
    # The listener: every focus change and announcement, one JSON line each.
    import pyatspi
    out = open(sys.argv[2], "a", buffering=1)

    def text_of(acc):
        try:
            t = acc.queryText()
            return t.getText(0, t.characterCount)
        except Exception:
            return ""

    def heard(event):
        try:
            if event.type.startswith("object:announcement"):
                out.write(json.dumps({"kind": "announced", "text": str(event.any_data)}) + "\n")
            elif event.detail1 == 1:
                acc = event.source
                out.write(json.dumps({"kind": "focus", "name": acc.name or "",
                                      "role": acc.getRoleName(),
                                      "description": acc.description or "",
                                      "text": text_of(acc)}) + "\n")
        except Exception as e:  # the window can go away in the middle
            out.write(json.dumps({"kind": "error", "text": str(e)}) + "\n")
    pyatspi.Registry.registerEventListener(heard, "object:state-changed:focused",
                                           "object:announcement")
    out.write(json.dumps({"kind": "listening"}) + "\n")
    pyatspi.Registry.start()
    sys.exit(0)

TOP, XVFB, XDOTOOL, DBUS, ATSPI, WORK = sys.argv[1:7]
# The window manager the setup's session has (Marco), so that a question
# window gets the keyboard, as it does there.
MARCO = sys.argv[7] if len(sys.argv) > 7 else None
PROGRAM = os.path.join(TOP, "sona-tools", "sona-first-start-graphical")
PASSWORD = "pw-Secret-4711"
os.makedirs(WORK, exist_ok=True)
failures = []
children = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else f"\n      {detail}"),
          flush=True)
    if not ok:
        failures.append(what)
        for e in events()[-8:]:
            print("      heard: " + json.dumps(e)[:300], flush=True)


def start(cmd, **kw):
    p = subprocess.Popen(cmd, **kw)
    children.append(p)
    return p


def stop_all():
    for p in reversed(children):
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


# ---------- the private display and accessibility bus ----------

r, w = os.pipe()
start([XVFB, "-displayfd", str(w), "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
      pass_fds=(w,), stderr=subprocess.DEVNULL)
os.close(w)
number = b""
while not number.endswith(b"\n"):
    chunk = os.read(r, 16)
    if not chunk:
        break
    number += chunk
os.environ["DISPLAY"] = ":" + number.decode().strip()
bus = os.path.join(WORK, "a11y")
start([DBUS, "--config-file", os.path.join(ATSPI, "share/defaults/at-spi2/accessibility.conf"),
       "--address", f"unix:path={bus}", "--nofork", "--nopidfile"])
for _ in range(100):
    if os.path.exists(bus):
        break
    time.sleep(0.1)
os.environ["AT_SPI_BUS_ADDRESS"] = f"unix:path={bus}"
start([os.path.join(ATSPI, "libexec", "at-spi2-registryd")], stderr=subprocess.DEVNULL)
if MARCO:
    start([MARCO, "--no-composite", "--replace"], env=dict(os.environ, GSETTINGS_BACKEND="memory"),
          stderr=subprocess.DEVNULL)
time.sleep(1)

share = os.path.join(WORK, "share")
os.makedirs(share, exist_ok=True)
link = os.path.join(share, "sona_start_installer.py")
if not os.path.lexists(link):
    os.symlink(os.path.join(TOP, "installer", "sona-start-installer.py"), link)

EVENTS = os.path.join(WORK, "events.jsonl")
start([sys.executable, __file__, "listen", EVENTS])
for _ in range(100):
    if os.path.exists(EVENTS) and "listening" in open(EVENTS).read():
        break
    time.sleep(0.1)


def events():
    out = []
    try:
        with open(EVENTS) as f:
            for line in f:
                if line.endswith("\n"):
                    out.append(json.loads(line))
    except OSError:
        pass
    return out


class Run:
    def __init__(self, name, **env):
        self.log = os.path.join(WORK, f"demo-{name}.log")
        self.mark = len(events())
        e = dict(os.environ, HOME=os.path.join(WORK, "home"), SONA_FIRST_START_DEMO_LOG=self.log,
                 SONA_FIRST_START_DEMO_VOICE="1", SONA_FIRST_START_SHARE=share,
                 SONA_FIRST_START_DEMO_STEP="1", SONA_FIRST_START_SPEECH_RATE_PAUSE="60",
                 GSETTINGS_BACKEND="memory", **env)
        os.makedirs(e["HOME"], exist_ok=True)
        self.proc = start([sys.executable, PROGRAM, "window", "--demo"], env=e)
        self.wait_log("ready")
        out = subprocess.run([XDOTOOL, "search", "--sync", "--name", "Sona first-start setup"],
                             capture_output=True, text=True, timeout=30).stdout.split()
        self.window = out[0] if out else None
        subprocess.run([XDOTOOL, "windowfocus", "--sync", self.window], timeout=30)

    def lines(self):
        try:
            with open(self.log) as f:
                return f.read().splitlines()
        except OSError:
            return []

    def wait_log(self, text, limit=30):
        end = time.time() + limit
        while time.time() < end:
            if any(text in line for line in self.lines()):
                return True
            time.sleep(0.1)
        return False

    def heard(self):
        return events()[self.mark:]

    def wait_heard(self, test, limit=20):
        end = time.time() + limit
        while time.time() < end:
            for e in self.heard():
                if test(e):
                    return e
            time.sleep(0.1)
        return None

    def focus(self, name, limit=20):
        """Waits until the focus moves to something called name."""
        found = self.wait_heard(lambda e: e["kind"] == "focus" and e["name"] == name, limit)
        self.mark = len(events())
        return found

    def announced(self, words, limit=20):
        found = self.wait_heard(lambda e: e["kind"] == "announced" and words in e["text"], limit)
        return found

    def key(self, *keys):
        subprocess.run([XDOTOOL, "key", "--clearmodifiers"] + list(keys), timeout=30)
        time.sleep(0.4)

    def type(self, text):
        subprocess.run([XDOTOOL, "type", "--delay", "40", text], timeout=60)
        time.sleep(0.3)

    def press(self, name):
        """A button, by its name, through the accessibility layer (a click)."""
        import pyatspi
        names = []
        for app in pyatspi.Registry.getDesktop(0):
            if app is None:
                continue
            names.append(app.name)
            found = pyatspi.findDescendant(
                app, lambda a: a is not None and a.name == name
                and a.getRoleName() in ("push button", "button")
                and a.getState().contains(pyatspi.STATE_SHOWING))
            if found:
                found.queryAction().doAction(0)
                time.sleep(0.5)
                return True
        print(f"      no button {name!r} showing in {names}", flush=True)
        return False

    def end(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


try:
    # ---------- 1. online ----------
    run = Run("online")
    check("the speed page comes first, said by the voice before the screen reader",
          run.wait_log("page: speed") and run.wait_log("said: Welcome to Sona."))
    check("the samples start after the introduction", run.wait_log("said: Speech rate 10 percent"))
    run.key("Right")
    run.key("Right")
    check("Right arrow: faster", run.wait_log("said: Speech rate 30 percent"))
    run.key("Left")
    check("Left arrow: slower", run.wait_log("said: Speech rate 20 percent", 5))
    run.key("Return")
    check("Enter picks the speed heard, and it is kept for a restart",
          run.wait_log('"percent": 20') and run.wait_log("said: Speech speed 20 percent."))
    f = run.focus("Your name")
    check("then the name, with the question for the screen reader to read",
          f is not None and "What is your name?" in f["description"] and f["role"] == "text",
          str(f))
    run.key("Return")
    check("an empty name is turned down, said, and the focus stays",
          run.announced("Type your name first.") is not None)
    run.key("F1")
    check("F1 says the question again", run.announced("What is your name?") is not None)
    run.press("Repeat question")
    check("so does the Repeat question button",
          len([e for e in run.heard() if e["kind"] == "announced"
               and "What is your name?" in e["text"]]) >= 2)
    run.type("Kim Lee")
    run.key("Return")
    f = run.focus("Account name")
    check("the account name is suggested from the name",
          f is not None and f["text"] == "kim" and "I suggest kim" in f["description"], str(f))
    run.key("Escape")
    f = run.focus("Your name")
    check("Escape goes back, and the name is still there", f is not None and f["text"] == "Kim Lee",
          str(f))
    run.press("Next")
    check("the Next button goes on", run.focus("Account name") is not None)
    run.key("BackSpace", "BackSpace", "BackSpace")
    run.type("K")
    run.key("Return")
    check("a bad account name is turned down", run.announced("small letter") is not None)
    run.key("BackSpace")
    run.type("kim")
    run.key("Return")
    f = run.focus("Password")
    check("the password: a protected field", f is not None and "password" in f["role"], str(f))
    run.type(PASSWORD)
    run.key("Return")
    check("Enter in the first goes on to the second", run.focus("Password again") is not None)
    run.type("something else")
    run.key("Return")
    check("two passwords that differ are turned down",
          run.announced("The two passwords were not the same.") is not None)
    check("and the focus is back in the first", run.focus("Password") is not None)
    run.key("ctrl+a", "BackSpace")
    run.type(PASSWORD)
    run.key("Return")
    run.type(PASSWORD)
    run.key("Return")
    f = run.focus("Yes, log me in by itself")
    check("log in by itself: Yes is chosen at first", f is not None, str(f))
    run.key("n")
    check("N chooses No", run.focus("No, ask for my password") is not None)
    run.key("Return")
    f = run.focus("Computer name")
    check("online, so no Wi-Fi page: the computer's name comes next", f is not None, str(f))
    run.press("Back")
    check("the Back button goes back", run.focus("No, ask for my password") is not None)
    run.key("Return")
    run.focus("Computer name")
    run.key("ctrl+a", "BackSpace")
    run.type("kims-pc")
    run.key("Return")
    f = run.focus("Make my account")
    check("Ready: the focus on Make my account", f is not None, str(f))
    a = run.announced("Ready. Your name: Kim Lee. Your account: kim, an administrator.")
    check("and the answers are read out",
          a is not None and "asks for your password" in a["text"] and "20 percent" in a["text"],
          str(a))
    check("each answer has a Change button", run.press("Change your name"))
    check("which goes to that question", run.focus("Your name") is not None)
    run.key("Return")
    check("and Next comes back to Ready", run.focus("Make my account") is not None)
    run.key("Return")
    check("making the account is said (its words take the focus)",
          run.focus("Making your account, and the system for it. This takes a few minutes. "
                    "Don't switch the computer off.") is not None)
    check("with the build's progress", run.announced("Still setting up, half a minute so far.")
          is not None)
    check("then that it is done",
          run.focus("All done. The computer restarts now, and then the talking login screen "
                    "asks for your password.", 30) is not None)
    check("and the screen reader never hears a button that went away",
          not any(e["kind"] == "focus" and e["name"] == "Next" for e in run.heard()))
    applied = [line for line in run.lines() if '"do": "apply"' in line]
    sent = json.loads(applied[0].split("door: ", 1)[1]) if applied else {}
    check("the answers reach the door",
          sent.get("answers", {}).get("name") == "Kim Lee"
          and sent["answers"].get("account") == "kim"
          and sent["answers"].get("autologin") is False
          and sent["answers"].get("hostname") == "kims-pc"
          and sent["answers"].get("rate", {}).get("percent") == 20, str(sent))
    check("the password reaches it too (written down here only as its length)",
          sent.get("password_letters") == len(PASSWORD))
    check("and the setup is ended through the door", run.wait_log('"do": "finish"', 20))
    check("the password was never read out",
          not any(PASSWORD in json.dumps(e) for e in events()))
    run.end()

    # ---------- 2. offline, and a failure ----------
    run = Run("offline", SONA_FIRST_START_DEMO_OFFLINE="1")
    run.wait_log("page: speed")
    run.key("Escape")
    check("Escape on the speed page keeps the usual speed",
          run.wait_log('"percent": 50') and run.focus("Your name") is not None)
    run.type("Fail Once")
    run.key("Return")
    run.focus("Account name")
    run.key("Return")
    run.focus("Password")
    run.type(PASSWORD)
    run.key("Return")
    run.type(PASSWORD)
    run.key("Return")
    run.focus("Yes, log me in by itself")
    run.key("Return")
    check("offline: the Wi-Fi page, with the networks found",
          run.announced("Found 2 Wi-Fi networks.") is not None)
    f = run.focus("Home, secured")
    check("the strongest network has the focus", f is not None, str(f))
    run.key("Return")
    check("Enter on a secured network asks for its password", run.focus("Wi-Fi password") is not None)
    run.type("wrong")
    run.key("Return")
    check("a wrong Wi-Fi password is said", run.announced("was not accepted") is not None)
    run.type("right")
    run.key("Return")
    check("the right one joins, and the setup goes on",
          run.announced("Connected to Home.") is not None and run.focus("Computer name") is not None)
    run.key("Return")
    run.focus("Make my account")
    run.key("Return")
    check("a failed build is said, with what to do",
          run.announced("Making the system didn't work.", 30) is not None)
    check("and Try again has the focus", run.focus("Try again") is not None)
    run.key("Return")
    f = run.wait_heard(lambda e: e["kind"] == "focus" and e["name"].startswith("All done."), 30)
    check("Try again makes it", f is not None)
    check("this time logging in by itself", f is not None and f["name"].endswith("logs you in."))
    check("the Wi-Fi password was never read out",
          not any('"right"' in json.dumps(e) or "wrong" == e.get("text") for e in run.heard()))
    run.end()

    # ---------- 3. the text setup instead ----------
    run = Run("text")
    run.wait_log("page: speed")
    run.key("Escape")
    run.focus("Your name")
    run.key("alt+t")
    f = run.focus("No, stay here")
    check("Alt+T asks first, with No chosen", f is not None, str(f))
    run.key("Escape")
    check("No stays", not run.wait_log('"do": "text"', 2) and run.focus("Your name") is not None)
    run.press("Use the text setup")
    run.focus("No, stay here")
    run.key("Tab")
    run.key("Return")
    check("Yes hands over to the text setup", run.wait_log('"do": "text"', 10))
    run.end()
finally:
    stop_all()

print()
if failures:
    print(f"{len(failures)} FAILED:")
    for f in failures:
        print("  " + f)
    print("What was heard:")
    for e in events()[-60:]:
        print("  " + json.dumps(e))
    sys.exit(1)
print("The graphical first-start setup's window: all checks passed.")

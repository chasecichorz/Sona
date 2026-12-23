"""checks/orca-extension-test.py: Sona's Orca extension
(orca/extensions/sona_agent_speech.py), with stand-ins for Orca's own
modules, so that it runs without Orca or a desktop:

- the spinning circles and the spinner's title are left out in a
  terminal, and only there;
- a reply whose end is on the screen of the focused terminal it came
  from is kept quiet; any other reply is spoken; an alert cuts in;
- a notification does not cut in, and goes into Orca's own list of
  notifications;
- Orca+Alt+A says the last reply;
- the socket is the person's alone, answers "ok" to a good request and
  nothing to a bad one, and when Orca stops only its own socket is
  removed (Linda may already be listening at the same place).

    python3 checks/orca-extension-test.py SONA_FOLDER
"""

import importlib.util
import json
import os
import socket
import sys
import tempfile
import time
import types

SONA = sys.argv[1] if len(sys.argv) > 1 else "."
SAID = []
LISTED = []
FOCUS = types.SimpleNamespace(terminal=True, pid=42, text="")
FAILED = []


def check(name, passed, detail=""):
    print(f"{'PASS' if passed else 'FAIL'}: {name}" + ("" if passed else f" ({detail})"))
    if not passed:
        FAILED.append(name)


# ----- stand-ins for gi and Orca -----

class Result:
    def __init__(self, text=None, consume=False):
        self.text, self.consume = text, consume

    @classmethod
    def replace(cls, text):
        return cls(text=text)

    @classmethod
    def consume_output(cls):
        return cls(consume=True)


class Extension:
    def __init__(self):
        self.settings = types.SimpleNamespace(get=lambda key, default=None: default)


class Preference:
    @staticmethod
    def boolean(*args):
        return args


class Manager:
    def interrupt_presentation(self):
        SAID.append("(interrupt)")

    def present_message(self, text):
        SAID.append(text)


def module(name, **parts):
    made = types.ModuleType(name)
    made.__dict__.update(parts)
    sys.modules[name] = made
    return made


gi = module("gi", require_version=lambda *a: None)
gi.repository = module("gi.repository",
                       GLib=types.SimpleNamespace(idle_add=lambda f, *a: f(*a)),
                       Gtk=types.SimpleNamespace(), Gdk=types.SimpleNamespace())
orca = module("orca")
for name, parts in {
    "debug": dict(print_message=lambda *a: None, print_exception=lambda *a: None,
                  LEVEL_INFO=0, LEVEL_WARNING=0),
    "focus_manager": dict(get_manager=lambda: types.SimpleNamespace(
        get_locus_of_focus=lambda: FOCUS)),
    "keybindings": dict(KeyBinding=lambda *a, **k: (a, k), ORCA_ALT_MODIFIER_MASK=1),
    "presentation_manager": dict(get_manager=Manager),
    "notification_presenter": dict(get_presenter=lambda: types.SimpleNamespace(
        save_notification=LISTED.append)),
    "ax_object": dict(AXObject=types.SimpleNamespace(get_process_id=lambda o: o.pid)),
    "ax_text": dict(AXText=types.SimpleNamespace(get_all_text=lambda o: o.text)),
    "ax_utilities_role": dict(AXUtilitiesRole=types.SimpleNamespace(
        is_terminal=lambda o: o.terminal)),
    "command": dict(KeyboardCommand=lambda name, *a, **k: (name, k)),
    "extension": dict(Extension=Extension, ExtensionPreference=Preference,
                      SpeechOutputResult=Result),
}.items():
    setattr(orca, name, module("orca." + name, **parts))

spec = importlib.util.spec_from_file_location(
    "sona_agent_speech", os.path.join(SONA, "orca/extensions/sona_agent_speech.py"))
ext = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ext)
speech = ext.SonaAgentSpeech()


def heard(fn, *args):
    SAID.clear()
    fn(*args)
    return list(SAID)


def out(text):
    return speech.on_speech_output(types.SimpleNamespace(text=text, obj=None))


# ----- the spinner -----

check("the spinner's title is not read", out("◐ my-session").consume)
check("the finished title is not read", out("✳ my-session").consume)
check("a circle alone is not read", out("◓").consume)
result = out("Thinking ◑ hard")
check("a circle in a line is left out", result.text == "Thinking  hard", result and result.text)
check("other words are left alone", out("hello") is None)
FOCUS.terminal = False
check("outside a terminal the circles are left alone", out("◐ x") is None)
FOCUS.terminal = True

# ----- replies and alerts -----

reply = "Here is the long reply.\nIt ends with these words on the screen now."
FOCUS.text = "$ claude\nHere is the long reply.\nIt ends with these words on\nthe screen now.\n> "
said = heard(speech.present_now, "reply", reply, "Claude", {42})
check("a reply read in the focused terminal is kept quiet", said == [], said)
said = heard(speech.present_now, "reply", reply, "Claude", {7})
check("a reply from another program is spoken", said == [reply], said)
FOCUS.text = "something else"
said = heard(speech.present_now, "reply", reply, "Claude", {42})
check("a reply not on the screen is spoken", said == [reply], said)
said = heard(speech.present_now, "reply", "Done.", "Claude", {42})
check("a reply too short to find is spoken", said == ["Done."], said)
said = heard(speech.present_now, "alert", "Action required.", "Claude", {42})
check("an alert cuts in", said == ["(interrupt)", "Action required."], said)
said = heard(speech.present_now, "alert", "Firefox: Download finished.", "Notifications", set())
check("a notification does not cut in", said == ["Firefox: Download finished."], said)
check("a notification goes into Orca's list", LISTED == ["Firefox: Download finished."], LISTED)
said = heard(speech.repeat_reply)
check("Orca+Alt+A says the last reply", said == ["(interrupt)", "Done."], said)
commands = dict(speech._get_commands())
check("Orca+Alt+A, and twice", set(commands) == {"sona_repeat_reply", "sona_show_reply"}, commands)

# ----- the socket -----

folder = tempfile.mkdtemp(prefix="orca-ext-")
os.environ["XDG_RUNTIME_DIR"] = folder
path = os.path.join(folder, "sona-agent-speech.sock")


def ask(request):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(3)
        s.connect(path)
        s.sendall(request + b"\n")
        return s.recv(16)


speech.listen()
check("the socket is the person's alone", os.stat(path).st_mode & 0o777 == 0o600,
      oct(os.stat(path).st_mode))
SAID.clear()
answer = ask(json.dumps({"kind": "alert", "text": "Hello", "source": "Test", "pids": []}).encode())
time.sleep(0.2)
check("a good request is answered and said", answer == b"ok\n" and "Hello" in SAID, (answer, SAID))
check("an unknown kind gets no answer", ask(json.dumps({"kind": "shout", "text": "x"}).encode()) == b"")
check("broken JSON gets no answer", ask(b"{not json") == b"")
check("an empty text gets no answer", ask(json.dumps({"kind": "alert", "text": " "}).encode()) == b"")
os.unlink(path)
linda = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
linda.bind(path)
speech.stop()
check("stopping leaves a socket that isn't Orca's", os.path.exists(path))
linda.close()
os.unlink(path)
again = ext.SonaAgentSpeech()
again.listen()
again.stop()
check("stopping removes Orca's own socket", not os.path.exists(path))

print(f"{'All' if not FAILED else len(FAILED)} {'passed' if not FAILED else 'failed'}.")
sys.exit(1 if FAILED else 0)

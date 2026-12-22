# checks/acp-windows-test.py: tests the Gemini Window (sona-tools/sona-gemini),
# the GPT Window (sona-tools/sona-gpt) and the Grok Window (sona-tools/sona-grok),
# and their common part for the Agent Client Protocol (sona-tools/sonaagent/acp.py),
# against stand-ins for Gemini CLI, codex-acp, Codex and OpenCode
# (checks/acp-standin.py) and for xAI's API (in this file).
#
#     python3 checks/acp-windows-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only: no
# screen, no sound, no network and no account. The window itself is
# replaced by a stand-in that writes down what it is told and answers dialogs
# as told. Nothing outside a scratch folder is read or written, and nothing
# is spoken.
#
# Why it matters: what the agent says is turned into what a blind person
# hears and the buttons they press. A permission answered wrong lets the
# agent do what the person refused; a conversation opened the wrong way is
# lost (Gemini CLI 0.47 loses one it is asked to load).

import atexit
import importlib.machinery
import importlib.util
import json
import os
import queue
import shutil
import stat
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
SCRATCH = tempfile.mkdtemp(prefix="sona-acp-windows-test-")
if not os.environ.get("KEEP_SCRATCH"):
    atexit.register(shutil.rmtree, SCRATCH, ignore_errors=True)
HOME = os.path.join(SCRATCH, "home")
BIN = os.path.join(SCRATCH, "bin")
WORK = os.path.join(HOME, "work")
for folder in (HOME, BIN, WORK):
    os.makedirs(folder)
LOG = os.path.join(SCRATCH, "standin.jsonl")
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_CACHE_HOME=os.path.join(HOME, ".cache"),
                  XDG_RUNTIME_DIR=os.path.join(SCRATCH, "run"), STANDIN_LOG=LOG,
                  STANDIN_STATE=os.path.join(SCRATCH, "state.json"))
os.makedirs(os.environ["XDG_RUNTIME_DIR"])
for name in ("GEMINI_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "CODEX_PATH",
             "OPENCODE_CONFIG_CONTENT", "GOOGLE_GEMINI_BASE_URL"):
    os.environ.pop(name, None)
# The stand-ins are the only gemini, codex-acp, codex and opencode there are.
for name in ("gemini", "codex-acp", "codex", "opencode"):
    path = os.path.join(BIN, name)
    with open(path, "w") as f:
        f.write(f"#!{sys.executable}\nimport runpy, sys\nsys.argv[0] = {name!r}\n"
                f"runpy.run_path({os.path.join(ROOT, 'checks', 'acp-standin.py')!r}, "
                f"init_globals={{'STANDIN_AS': {name!r}}}, run_name='__main__')\n")
    os.chmod(path, stat.S_IRWXU)
# And a stand-in terminal that opens nothing.
terminal = os.path.join(BIN, "terminator")
with open(terminal, "w") as f:
    f.write(f"#!{sys.executable}\nimport json, sys\n"
            f"open({os.path.join(SCRATCH, 'terminal.log')!r}, 'a').write("
            "json.dumps(sys.argv[1:]) + '\\n')\n")
os.chmod(terminal, stat.S_IRWXU)
os.environ["PATH"] = BIN + os.pathsep + os.environ.get("PATH", "")
sys.dont_write_bytecode = True


# ---------- a stand-in for xAI's API, for the Grok Window ----------

class XaiStandIn(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self, code, data):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def key_ok(self):
        return self.headers.get("Authorization") == "Bearer xai-test-key"

    def do_GET(self):
        if not self.key_ok():
            return self.answer(401, {"error": "Incorrect API key provided"})
        if self.path.endswith("/api-key"):
            return self.answer(200, {"name": "Test key", "redacted_api_key": "xai-...key",
                                     "api_key_blocked": False, "api_key_disabled": False,
                                     "team_blocked": False})
        self.answer(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        if not self.key_ok():
            return self.answer(401, {"error": "Incorrect API key provided"})
        with open(os.path.join(SCRATCH, "xai.jsonl"), "a") as f:
            f.write(json.dumps({"path": self.path, "model": body.get("model")}) + "\n")
        self.answer(200, {"choices": [{"message": {"role": "assistant", "content":
                                                   "Write the tests for it\n"
                                                   "Explain the plan in more detail\n"
                                                   "Show me the changes"}}]})


xai = ThreadingHTTPServer(("127.0.0.1", 0), XaiStandIn)
threading.Thread(target=xai.serve_forever, daemon=True).start()
os.environ["SONA_GROK_BASE_URL"] = f"http://127.0.0.1:{xai.server_address[1]}/v1"

failures = []
passed = [0]


def check(what, ok, more=""):
    if ok:
        passed[0] += 1
    else:
        failures.append(what)
        print(f"FAIL: {what} {more}")


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def log_lines():
    """The stand-ins' log. A line being written as it is read waits."""
    try:
        with open(LOG) as f:
            for line in f:
                if not line.endswith("\n"):
                    break
                yield json.loads(line)
    except OSError:
        return


def ran(command):
    return any(m["what"] == "ran" and m.get("command") == command for m in log_lines())


def refused(command):
    return any(m["what"] == "refused" and m.get("command") == command for m in log_lines())


def asked(who, method):
    return [m for m in log_lines() if m["who"] == who and m["what"] == "asked"
            and m["method"] == method]


GEMINI = load("sona_gemini", os.path.join(ROOT, "sona-tools", "sona-gemini"))
GPT = load("sona_gpt", os.path.join(ROOT, "sona-tools", "sona-gpt"))
GROK = load("sona_grok", os.path.join(ROOT, "sona-tools", "sona-grok"))
from sonaagent import window as agent_window  # noqa: E402  (found by the programs)
from sonaagent.common import end_all  # noqa: E402


# ---------- a stand-in for the window ----------

class ResponseType:
    NONE, OK, CANCEL = -1, -5, -6


class FakeGtk:
    ResponseType = ResponseType


class Window:
    """What the window does, as far as a backend sees it. It writes down
    what it is told, and answers dialogs as the test says."""

    Gtk = FakeGtk

    def __init__(self, agent):
        self.agent = agent
        self.folder = WORK
        self.settings = agent_window.load_settings(agent)
        self.models = list(agent.models)
        self.signed_in = None
        self.busy = self.loading = self.stopping = False
        self.session = None
        self.mode_now = self.settings["mode"]
        self.q = queue.Queue()
        self.events = []
        self.permission = 1         # Allow
        self.confirming = True
        self.last_prompt = ""
        self.sign_in_button = None
        self.backend = agent.backend(self)

    def post(self, fn, *args):
        self.q.put((fn, args))

    def told(self, kind, *data):
        self.events.append((kind, data))

    def note(self, text, speak=True):
        self.told("note", text)

    def announce(self, text):
        self.told("announce", text)

    def tell(self, text):
        self.told("tell", text)

    def entry(self, text):
        self.told("entry", text)

    def show_text(self, title, text, name, buttons=()):
        self.told("show", title, text)

    def exited(self, code, said, lost):
        self.busy = False
        self.told("exited", code, said, lost)

    def turn_done(self, problem=None, signed_out=False):
        self.busy = False
        self.told("done", problem, signed_out)

    def sign_in_known(self, state):
        before, self.signed_in = self.signed_in, state
        self.told("signed_in", state)
        if state is False and before is not False:
            self.told("not_signed_in", self.agent.not_signed_in_words)

    def session_started(self, ident):
        self.session = ident
        self.told("session", ident)

    def mode_changed(self, mode):
        self.mode_now = mode
        self.told("mode_now", mode)

    def relabel(self):
        pass

    def reply_piece(self, text):
        pass

    def finish_reply(self, text, aborted):
        self.told("reply", text, aborted)

    def tool_line(self, words, ident=None, background=False):
        self.told("tool", words)

    def tool_finished(self, ident, failed):
        self.told("tool_end", failed)

    def request(self, m):
        self.backend.handle_request(m)

    def withdraw(self, number):
        self.told("withdraw", number)

    def changed(self, kind, value, ok, why=None):
        if ok:
            self.settings[kind] = value
            if kind == "mode":
                self.mode_now = value
        self.told("changed", kind, value, ok, why)

    def permission_dialog(self, number, head, details, yes, no, other, title, always, command):
        self.told("permission", head, details, always)
        return self.permission

    def ask_question(self, number, question, options, many, n, total, secret=False,
                     other=True, heard=None):
        self.told("question", question)
        return options[0][0] if options else "fine"

    def ask_text(self, title, label, text="", note=None):
        return ""

    def confirm(self, text):
        self.told("confirm", text)
        return self.confirming

    def open_link(self, url):
        self.told("link", url)

    def speaking(self):
        return "off"

    def model_name(self):
        return dict(self.models).get(self.settings["model"], self.settings["model"]).split(":")[0]

    def mode_name(self):
        return {k: s for k, s, _l in self.agent.modes}.get(self.mode_now, self.mode_now)

    def save(self):
        pass

    def begin(self, resume=None):
        self.backend.end()
        self.mode_now = self.settings["mode"]
        wrong = self.backend.start(self.folder, resume)
        if wrong:
            self.told("not_running", wrong)
            return False
        return True

    def send(self, text):
        if not self.backend.running() and not self.begin(self.session):
            return False
        self.busy = True
        self.last_prompt = text
        return self.backend.send(text)

    def change(self, kind, value):
        how = self.backend.change(kind, value)
        if how == "done":
            self.changed(kind, value, True)
        elif how is None:
            self.settings[kind] = value

    def pump(self, until, timeout=30):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if until():
                return True
            try:
                fn, args = self.q.get(timeout=0.1)
            except queue.Empty:
                continue
            fn(*args)
        return until()

    def kinds(self, kind):
        return [d for k, d in self.events if k == kind]

    def last(self, kind):
        found = self.kinds(kind)
        return found[-1] if found else None

    def ask(self, text):
        """Sends a message and waits until the work on it is done."""
        before = len(self.kinds("done"))
        self.send(text)
        return self.pump(lambda: len(self.kinds("done")) > before)


def started(w):
    return w.backend.session is not None and not w.backend.setting_up


def common(name, w):
    """What every one of the windows must do."""
    agent = w.agent
    help_text = agent_window.help_text(agent)
    check(f"{name}: F1 names its own keys",
          all(a.keys in help_text for a in agent.actions if a.keys))
    keys = [a.keys for a in agent.actions if a.keys]
    check(f"{name}: no key is used twice", len(keys) == len(set(keys)), str(keys))
    check(f"{name}: Control+Shift+E only for Reasoning effort",
          all(a.key == "effort" for a in agent.actions if a.keys == "Control+Shift+E"))
    rows = w.backend.command_rows()
    check(f"{name}: Commands lists all of its own things",
          all(any(r[1].startswith(a.name + ":") for r in rows) for a in agent.actions))
    # A message, and its reply.
    w.ask("hello there")
    reply = w.last("reply")
    check(f"{name}: a reply comes", bool(reply)
          and reply[0] == "Hello from the stand-in. You said: hello there", str(reply))
    check(f"{name}: no problem with it", w.last("done") == (None, False), str(w.last("done")))
    # A command: asked about, then run only when allowed.
    target = os.path.join(WORK, f"{name}-allowed")
    w.permission = 1
    w.ask(f"please RUNCMD touch {target}")
    perm = w.last("permission")
    check(f"{name}: a command is asked about", bool(perm)
          and perm[0] == f"{agent.name} wants to run a command."
          and f"Command: touch {target}" in perm[1], str(perm))
    check(f"{name}: Allow lets it run", ran(f"touch {target}"))
    check(f"{name}: what it did is said",
          any(d[0] == f"running the command: touch {target}" for d in w.kinds("tool")),
          str(w.kinds("tool")[-2:]))
    denied = os.path.join(WORK, f"{name}-denied")
    w.permission = 3
    w.ask(f"please RUNCMD touch {denied}")
    check(f"{name}: Deny keeps it from running",
          refused(f"touch {denied}") and not ran(f"touch {denied}"))
    w.permission = 1
    # Another model.
    others = [m for m, _w in w.models if m != "default"]
    check(f"{name}: its models are listed", len(others) >= 2, str(w.models))
    if others:
        w.change("model", others[-1])
        w.pump(lambda: any(d[0] == "model" for d in w.kinds("changed")))
        ch = [d for d in w.kinds("changed") if d[0] == "model"]
        check(f"{name}: the model is changed", bool(ch) and ch[-1][2] is True, str(ch))


def resume(name, w, carried=False):
    """Resume: the list, what was said, and carrying on."""
    session = w.session
    found = []
    w.backend.list_conversations(lambda f: found.append(f))
    w.pump(lambda: found)
    mine = next((c for c in (found[0] if found else []) if c["id"] == session), None)
    check(f"{name}: Resume lists the conversation", mine is not None,
          str([(c["id"], c["title"]) for c in (found[0] if found else [])]))
    check(f"{name}: by its first message", bool(mine) and mine["title"] == "hello there",
          str(mine))
    if not mine:
        return
    w.backend.end()
    said = []
    w.backend.conversation_text(mine, lambda s: said.append(s))
    w.pump(lambda: said)
    words = said[0] if said else []
    check(f"{name}: what was said comes back",
          ("you", "hello there") in words and
          ("agent", "Hello from the stand-in. You said: hello there") in words, str(words[:4]))
    if carried:
        w.backend.restart = True        # as when the window was closed and opened again
    w.begin(session)
    w.pump(lambda: started(w))
    if carried:
        check(f"{name}: carried on in a new conversation", w.backend.session not in
              (None, session), str(w.backend.session))
    else:
        check(f"{name}: the same conversation goes on", w.backend.session == session,
              str(w.backend.session))
    w.ask("hello again")
    check(f"{name}: and answers in it", (w.last("reply") or ("",))[0]
          == "Hello from the stand-in. You said: hello again", str(w.last("reply")))
    return session


# ---------- the Gemini Window ----------

w = Window(GEMINI.GEMINI)
check("gemini: not signed in at first", GEMINI.sign_in_state() is False)
w.begin()
w.pump(lambda: w.kinds("not_signed_in"))
check("gemini: says how to sign in, and nothing else",
      w.kinds("not_signed_in") and not w.kinds("note"), str(w.events))
got = []
w.backend.authenticate("gemini-api-key", {"api-key": "test-key"},
                       lambda ok, why: got.append((ok, why)))
w.pump(lambda: got)
check("gemini: signs in with an API key", got == [(True, None)], str(got))
w.begin()
check("gemini: a conversation starts", w.pump(lambda: started(w)), str(w.events[-3:]))
check("gemini: model Default is Gemini's own Auto",
      w.models[0][0] == "default" and "auto" in dict(w.models), str(w.models))
common("gemini", w)
check("gemini: the model goes by session/set_model", asked("gemini", "session/set_model"))
# Accept edits needs a trusted folder: asked, trusted, started again in it.
starts = len([m for m in log_lines() if m["who"] == "gemini" and m["what"] == "started"])
w.change("mode", "autoEdit")
w.pump(lambda: any(d[0] == "mode" for d in w.kinds("changed")))
check("gemini: asks before trusting the folder", any("Trust" in d[0] for d in w.kinds("confirm")))
trusted = json.load(open(os.path.join(HOME, ".gemini", "trustedFolders.json")))
check("gemini: the folder is trusted in Gemini CLI's own list",
      trusted.get(WORK) == "TRUST_FOLDER", str(trusted))
w.ask("hello after trusting")
check("gemini: Gemini started again, in Accept edits",
      len([m for m in log_lines() if m["who"] == "gemini" and m["what"] == "started"]) > starts
      and any(m["params"].get("modeId") == "autoEdit" for m in asked("gemini", "session/set_mode")[-2:]),
      str(asked("gemini", "session/set_mode")[-2:]))
check("gemini: and answers there", (w.last("reply") or ("",))[0]
      == "Hello from the stand-in. You said: hello after trusting", str(w.last("reply")))
w.backend.restart = True
w.begin()
w.pump(lambda: started(w))
w.ask("hello there")
first = w.session
resume("gemini", w, carried=True)
check("gemini: what was said before went with the first message",
      any("Sona's Gemini Window" in m["text"] and "hello there" in m["text"]
          for m in log_lines() if m["what"] == "prompt" and m["who"] == "gemini"))
check("gemini: Gemini CLI is never asked to load a conversation (it would lose it)",
      not asked("gemini", "session/load"), str(asked("gemini", "session/load")))
listed = GEMINI.gemini_conversations()
check("gemini: Resume lists the new one, not the one it carries on",
      any(c["id"] == w.session for c in listed) and not any(c["id"] == first for c in listed),
      str([(c["id"], c["title"]) for c in listed]))
said = GEMINI.conversation_said(w.session)
check("gemini: the new one shows all that was said, without what was carried",
      ("you", "hello there") in said and ("you", "hello again") in said
      and not any("Sona's Gemini Window" in t for _w, t in said), str(said))
check("gemini: follow-ups come", GEMINI.suggestions_for("make a plan", "Here it is.", [None])
      == ["Write the tests for it", "Explain the plan in more detail", "Show me the changes"])
shorts = [short for short, folder in GEMINI.projects().items()
          if os.path.realpath(folder) == os.path.realpath(GEMINI.FOLLOW_UPS)]
left = [n for short in shorts
        for n in os.listdir(os.path.join(HOME, ".gemini", "tmp", short, "chats"))
        if n.startswith("session-")]
check("gemini: the follow-ups' own records are taken away", shorts and not left,
      f"{shorts} {left}")
ok, text = w.backend.run([shutil.which("gemini"), "mcp", "add", "-s", "user", "files",
                          "npx", "server-files"])
check("gemini: a tool server is added", ok, text)
check("gemini: Tool servers lists it", ("files", "stdio", "npx server-files", "user")
      in GEMINI.mcp_listing(WORK), str(GEMINI.mcp_listing(WORK)))
check("gemini: Usage and account says how it is signed in",
      any("API key" in line for line in w.backend.account_lines()))
w.backend.end()

# ---------- the GPT Window ----------

w = Window(GPT.GPT)
check("gpt: not signed in at first", GPT.sign_in_state() is False)
w.begin()
w.pump(lambda: w.kinds("not_signed_in"))
check("gpt: says how to sign in, and nothing else",
      w.kinds("not_signed_in") and not w.kinds("note"), str(w.events))
got = []
w.backend.authenticate("api-key", {"api-key": {"apiKey": "sk-test"}},
                       lambda ok, why: got.append((ok, why)))
w.pump(lambda: got)
check("gpt: signs in with an API key", got == [(True, None)], str(got))
check("gpt: and Codex says so", GPT.sign_in_state() is True)
w.begin()
check("gpt: a conversation starts", w.pump(lambda: started(w)), str(w.events[-3:]))
check("gpt: its models are GPT's", any(m == "gpt-6.2-sol" for m, _w in w.models)
      and any(words.startswith("GPT-6.2 Sol") for _m, words in w.models), str(w.models))
common("gpt", w)
w.change("effort", "high")
w.pump(lambda: any(d[0] == "effort" for d in w.kinds("changed")))
check("gpt: reasoning effort is set", any(
    m["params"].get("configId") == "reasoning_effort" and m["params"].get("value") == "high"
    for m in asked("codex-acp", "session/set_config_option")))
w.backend.toggle_fast()
w.pump(lambda: any(m["params"].get("configId") == "fast-mode"
                   for m in asked("codex-acp", "session/set_config_option")))
check("gpt: Fast mode is set", w.settings.get("fast") is True and any(
    m["params"].get("configId") == "fast-mode" and m["params"].get("value") == "on"
    for m in asked("codex-acp", "session/set_config_option")))
w.change("mode", "read-only")
w.pump(lambda: any(d[0] == "mode" for d in w.kinds("changed")))
check("gpt: the permission mode is set", any(
    m["params"].get("modeId") == "read-only" for m in asked("codex-acp", "session/set_mode")))
resume("gpt", w)
check("gpt: a conversation being closed is opened only once it is closed",
      not w.kinds("exited"), str(w.kinds("exited")))
check("gpt: follow-ups come", GPT.suggestions_for("make a plan", "Here it is.", [None])
      == ["Write the tests for it", "Explain the plan in more detail", "Show me the changes"])
ok, text = GPT.run_codex(["mcp", "add", "files", "--", "npx", "server-files"])
ok2, listing = GPT.run_codex(["mcp", "list", "--json"])
check("gpt: Tool servers lists Codex's, with a warning after the list",
      ("files", "stdio", True, "npx server-files") in GPT.mcp_servers_in(listing),
      listing[-200:])
check("gpt: Usage and account says how Codex is signed in",
      any("API key" in line for line in w.backend.account_lines()))
w.confirming = True
w.backend.sign_out()
w.pump(lambda: w.signed_in is False)
check("gpt: Sign out signs Codex out", GPT.sign_in_state() is False)
w.backend.end()

# ---------- the Grok Window ----------

w = Window(GROK.GROK)
check("grok: no key at first", GROK.GROK.sign_in_state() is False)
w.begin()
w.pump(lambda: w.kinds("not_signed_in") or w.kinds("note"), 15)
check("grok: says how to sign in, and nothing else (no \"No models are available\")",
      not w.kinds("note"), str(w.events))
check("grok: a wrong key is not taken", bool(GROK.key_problem("xai-wrong")))
check("grok: the right key is taken", GROK.key_problem("xai-test-key") is None)
GROK.keep_key("xai-test-key")
check("grok: the key is kept for its owner only",
      oct(os.stat(GROK.KEY_FILE).st_mode & 0o777) == "0o600")
w.backend.restart = True
w.signed_in = True
w.begin()
check("grok: a conversation starts", w.pump(lambda: started(w)), str(w.events[-3:]))
config = [m["config"] for m in log_lines() if m["who"] == "opencode" and m["what"] == "started"][-1]
check("grok: OpenCode is told xAI only", config.get("enabled_providers") == ["xai"], str(config))
check("grok: and Sona's rules and the window's own words",
      any(p.endswith("grok-window.md") for p in config.get("instructions", [])), str(config))
check("grok: only Grok's models are offered, by their own names",
      all(m.startswith("xai/") for m, _w in w.models if m != "default")
      and any(words.startswith("Grok 4.7") for _m, words in w.models), str(w.models))
common("grok", w)
w.change("effort", "high")
w.pump(lambda: any(d[0] == "effort" for d in w.kinds("changed")))
check("grok: reasoning effort is set", any(
    m["params"].get("configId") == "effort" and m["params"].get("value") == "high"
    for m in asked("opencode", "session/set_config_option")))
# Allow all is a setting of OpenCode's: it is started again with it, in the
# same conversation, and asks no more.
w.change("mode", "all")
target = os.path.join(WORK, "grok-allow-all")
asked_before = len(w.kinds("permission"))
w.ask(f"please RUNCMD touch {target}")
config = [m["config"] for m in log_lines() if m["who"] == "opencode" and m["what"] == "started"][-1]
check("grok: Allow all starts OpenCode again with everything allowed",
      config.get("permission") == "allow", str(config.get("permission")))
check("grok: and the command runs without asking",
      len(w.kinds("permission")) == asked_before and ran(f"touch {target}"))
w.change("mode", "plan")
# From Allow all to Plan, OpenCode starts again (what it may do changes),
# and the new one is put in its plan agent.
plan_set = (lambda: any(m["params"].get("configId") == "mode" and m["params"].get("value") == "plan"
                        for m in asked("opencode", "session/set_config_option")))
w.pump(lambda: plan_set() and started(w))
check("grok: Plan is OpenCode's plan agent", plan_set())
w.change("mode", "ask")
w.pump(lambda: any(d[:2] == ("mode", "ask") for d in w.kinds("changed")))
w.ask("hello there")
resume("grok", w)
listed = []
w.backend.list_conversations(lambda f: listed.append(f))
w.pump(lambda: listed)
check("grok: Resume leaves out OpenCode's empty \"New session\" ones",
      not any(c["title"].startswith("New session - ") for c in listed[0]), str(listed))
models = list(w.models)
check("grok: follow-ups come from xAI, with a quick model",
      GROK.suggestions_for("make a plan", "Here it is.", [None], models, None)
      == ["Write the tests for it", "Explain the plan in more detail", "Show me the changes"])
check("grok: Usage and account names the key",
      any("Test key" in line for line in w.backend.account_lines()))
w.settings["mcp"] = {"files": {"type": "local", "command": ["npx", "server-files"],
                               "enabled": True}}
check("grok: tool servers go to OpenCode",
      "files" in GROK.opencode_config(w.settings).get("mcp", {}))
w.confirming = True
w.backend.sign_out()
w.pump(lambda: w.signed_in is False)
check("grok: Sign out forgets the key", not os.path.exists(GROK.KEY_FILE))
w.backend.end()

end_all()
xai.shutdown()
print(f"{passed[0]} passed, {len(failures)} failed"
      + (": " + "; ".join(failures) if failures else ""))
sys.exit(1 if failures else 0)

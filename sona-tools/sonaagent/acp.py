"""The common part of the agent windows for AI helpers that speak the
Agent Client Protocol (ACP) the way most of them do: the Gemini Window
(sona-gemini), the GPT Window (sona-gpt) and the Grok Window (sona-grok).
(The Antigravity Window has its own, older copy of the same, in
sona-antigravity.)

    AcpServer       one running ACP program: a line of JSON-RPC each way
                    on its standard input and output
    AcpBackend      the Backend for it (agent.py): conversations (new,
                    resume, load, list), messages, what the helper does,
                    permission requests and questions, models, reasoning
                    effort and permission modes, and the buttons every ACP
                    window has (Show changes, Shorten conversation, Usage
                    and account, Attach files, Commands and skills,
                    Workspace folders, Continue last conversation, Open in
                    a terminal)
    AcpAgent        the Agent for it (agent.py): the buttons and keys made
                    from the window's list of actions, and F1's lists
    Action          one of those actions: its name, words, key and button

Each window is a program of its own that fills in what is its helper's
own: the program and how it is started, signing in and out, its
permission modes, tool servers, suggested follow-ups, and its own buttons.
The rules in __init__.py hold here too."""

import base64
import calendar
import collections
import difflib
import json
import os
import shlex
import shutil
import signal
import subprocess
import threading
import time

from .agent import Agent, Backend
from .common import (clip, command_words, effort_name, file_words, names, one_line, reap,
                     save_json, short_path, started, wanted)

__all__ = ["AcpServer", "AcpBackend", "AcpAgent", "Action", "tool_words", "error_words",
           "permission_words", "diff_text", "iso_seconds", "choices_of", "flat_options",
           "secret_dialog", "env_file_value", "set_env_file_value", "LIMIT", "OPEN_LIMIT"]

# How long a program that only lists or changes something may take.
LIMIT = 30
# How long the helper may take to open an earlier conversation.
OPEN_LIMIT = 90


# ---------- what the helper does, in words ----------

def raw_command(raw):
    """The command in a tool's input, if there is one."""
    if not isinstance(raw, dict):
        return None
    for key in ("command", "CommandLine", "commandLine", "cmd"):
        value = raw.get(key)
        if isinstance(value, list) and value:
            value = " ".join(str(v) for v in value)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def raw_path(raw, locations=None):
    """The file a tool works on: from its input, else its locations."""
    if isinstance(raw, dict):
        for key in ("path", "file_path", "filePath", "absolute_path", "AbsolutePath",
                    "TargetFile", "file"):
            if isinstance(raw.get(key), str) and raw[key]:
                return raw[key]
    for loc in locations or []:
        if isinstance(loc, dict) and isinstance(loc.get("path"), str) and loc["path"]:
            return loc["path"]
    return None


def lower_first(text):
    text = str(text or "").strip()
    return text[:1].lower() + text[1:] if text[:2] != text[:2].upper() else text


def tool_words(tool):
    """What the helper is doing (an ACP tool call), to follow "Grok is ".
    None when it has nothing to say yet."""
    kind = tool.get("kind") or "other"
    raw = tool.get("rawInput")
    title = str(tool.get("title") or "").strip()
    path = raw_path(raw, tool.get("locations"))
    if kind == "execute":
        command = raw_command(raw)
        if not command and title and title.lower() not in ("shell", "bash", "terminal",
                                                           "run_shell_command", "exec_command"):
            command = title
        return command_words({"command": command, "description": raw.get("description")
                              if isinstance(raw, dict) else None}) if command else None
    if kind == "edit":
        diffs = [c for c in tool.get("content") or [] if isinstance(c, dict)
                 and c.get("type") == "diff"]
        if diffs and diffs[0].get("path") and (
                diffs[0].get("oldText") is None
                or (diffs[0].get("_meta") or {}).get("kind") == "add"):
            return "creating " + file_words(diffs[0]["path"])
        if path:
            return "editing " + file_words(path)
    if kind == "delete" and path:
        return "deleting " + file_words(path)
    if kind == "move" and path:
        return "moving " + file_words(path)
    if kind == "read" and path:
        return "reading " + file_words(path)
    if kind == "fetch":
        url = (raw.get("url") or raw.get("Url")) if isinstance(raw, dict) else None
        if isinstance(raw, dict) and not url and isinstance(raw.get("query"), str):
            return "looking on the web: " + one_line(raw["query"], 200)
        return f"opening the web page {url}" if url else (
            "looking on the web: " + one_line(title, 200) if title else "looking on the web")
    if kind == "search":
        query = None
        if isinstance(raw, dict):
            query = raw.get("pattern") or raw.get("query") or raw.get("regex")
        if isinstance(query, str) and query.strip():
            where = raw.get("path") or raw.get("dir_path") if isinstance(raw, dict) else None
            return ("searching for " + one_line(query, 200)
                    + (f", in {short_path(str(where))}" if where else ""))
        first, _, rest = title.partition(" ")
        if rest and first.lower() in ("search", "searching", "grep", "find", "glob"):
            return "searching " + one_line(rest, 200)
        return "searching: " + one_line(title, 200) if title else "searching"
    if kind == "think":
        return "thinking" + (": " + one_line(title, 200) if title else "")
    if kind == "switch_mode":
        return "asking to change its mode" + (": " + one_line(title, 200) if title else "")
    if title:
        return one_line(lower_first(title), 300)
    return None


def diff_text(diffs):
    """ACP diffs ({path, oldText, newText}) as one unified diff."""
    out = []
    for d in diffs:
        path = str(d.get("path") or "")
        old = d.get("oldText")
        new = d.get("newText") or ""
        out.extend(difflib.unified_diff(
            (old or "").splitlines(keepends=True), str(new).splitlines(keepends=True),
            "/dev/null" if old is None else f"a/{path}", f"b/{path}"))
        if out and not out[-1].endswith("\n"):
            out[-1] += "\n"
    return "".join(out)


def permission_words(tool, name):
    """A permission request in words: (what it wants, the details, the
    command if it is one). name: whose request it is ("Grok")."""
    kind = tool.get("kind") or "other"
    raw = tool.get("rawInput")
    title = str(tool.get("title") or "").strip()
    lines = []
    command = None
    if kind == "execute":
        command = raw_command(raw) or (title if title.lower() not in (
            "", "shell", "bash", "terminal", "run_shell_command", "exec_command") else None)
        head = (f"{name} wants to " + wanted(command_words({"command": command})) + "."
                if command else f"{name} wants to run a command.")
        if command:
            lines.append("Command: " + clip(command, 4000))
        if isinstance(raw, dict):
            if isinstance(raw.get("description"), str) and raw["description"].strip():
                lines.append("What it is for: " + clip(raw["description"].strip(), 600))
            folder = raw.get("cwd") or raw.get("Cwd") or raw.get("directory") or raw.get("workdir")
            if isinstance(folder, str) and folder:
                lines.append("In the folder: " + short_path(folder))
    else:
        words = tool_words(tool)
        if words and kind in ("edit", "delete", "move", "read", "fetch"):
            head = f"{name} wants to " + wanted(
                words.replace("creating", "create", 1).replace("editing", "edit", 1)
                .replace("reading", "read", 1).replace("opening", "open", 1)
                .replace("looking", "look", 1)) + "."
        elif title:
            head = f"{name} wants to: " + one_line(title, 300) + "."
        else:
            head = f"{name} asks for permission."
        diffs = [c for c in tool.get("content") or [] if isinstance(c, dict)
                 and c.get("type") == "diff"]
        for d in diffs[:8]:
            lines.append("File: " + str(d.get("path", "")))
            lines.append("The change:\n" + clip(diff_text([d]), 3000))
        if not diffs and raw_path(raw, tool.get("locations")):
            lines.append("File: " + raw_path(raw, tool.get("locations")))
        if not diffs and isinstance(raw, dict) and isinstance(raw.get("content"), str) \
                and kind == "edit":
            lines.append("What it would write:\n" + clip(raw["content"], 3000))
    for c in tool.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "content":
            inner = c.get("content") if isinstance(c.get("content"), dict) else {}
            if inner.get("type") == "text" and str(inner.get("text", "")).strip():
                lines.append(clip(str(inner["text"]).strip(), 1500))
    return head, "\n".join(lines), command


def iso_seconds(stamp):
    """An ISO 8601 time (2026-12-07T19:38:08Z) in seconds since 1970."""
    if isinstance(stamp, (int, float)):
        return stamp / 1000 if stamp > 1e11 else stamp
    try:
        return calendar.timegm(time.strptime(str(stamp)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return 0


def error_words(error, limit=600):
    """What a JSON-RPC error says: its message, and its details when the
    message alone says little ("Internal error")."""
    if not isinstance(error, dict):
        return clip(str(error or "it did not say why"), limit)
    message = str(error.get("message") or "").strip()
    data = error.get("data")
    detail = ""
    if isinstance(data, dict):
        detail = str(data.get("details") or data.get("message") or data.get("error") or "")
    elif isinstance(data, str):
        detail = data
    detail = detail.strip()
    if detail and detail not in message:
        message = f"{message}: {detail}" if message and message.lower() not in (
            "internal error", "error") else detail
    return clip(message or "it did not say why", limit)


def bare(name):
    return "".join(c for c in str(name).lower() if c.isalnum())


def choices_of(field):
    """A form field's choices: [(value, its name)], or []."""
    if not isinstance(field, dict):
        return []
    if field.get("type") == "array" and isinstance(field.get("items"), dict):
        return choices_of(field["items"])
    for key in ("oneOf", "anyOf"):
        if isinstance(field.get(key), list):
            out = [(o.get("const"), str(o.get("title") or o.get("const")))
                   for o in field[key] if isinstance(o, dict) and "const" in o]
            if out:
                return out
    if isinstance(field.get("enum"), list):
        labels = field.get("enumNames") if isinstance(field.get("enumNames"), list) else []
        return [(v, str(labels[i]) if i < len(labels) else str(v))
                for i, v in enumerate(field["enum"])]
    return []


def flat_options(options):
    """A config option's choices, with groups opened up."""
    out = []
    for o in options or []:
        if isinstance(o, dict) and isinstance(o.get("options"), list):
            out.extend(flat_options(o["options"]))
        elif isinstance(o, dict) and "value" in o:
            out.append(o)
    return out


# ---------- small files of KEY=value lines (.env) ----------

def env_file_value(path, key):
    """The value of key in a file of KEY=value lines, or None."""
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("export "):
                    line = line[7:].strip()
                name, eq, value = line.partition("=")
                if eq and name.strip() == key:
                    value = value.strip()
                    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1]
                    return value or None
    except OSError:
        pass
    return None


def set_env_file_value(path, key, value):
    """Sets (or, with value None, takes out) key in a file of KEY=value
    lines, keeping every other line as it was. Only its owner can read it."""
    lines = []
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        pass
    kept = []
    for line in lines:
        bare_line = line.strip()
        if bare_line.startswith("export "):
            bare_line = bare_line[7:].strip()
        if bare_line.partition("=")[0].strip() == key:
            continue
        kept.append(line)
    if value is not None:
        kept.append(f"{key}={value}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(kept) + ("\n" if kept else ""))
    os.replace(tmp, path)


# ---------- a dialog for a key, typed without being shown ----------

def secret_dialog(ui, title, label, note):
    """Asks for a secret (an API key): what was typed, or None. The text
    is not shown on the screen; the screen reader says each character as
    a star."""
    Gtk = ui.Gtk
    d = Gtk.Dialog(title=title, transient_for=ui, modal=True)
    d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
    d.add_button("_OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    area = d.get_content_area()
    area.set_spacing(6)
    area.set_border_width(10)
    words = Gtk.Label(label=note, xalign=0)
    words.set_line_wrap(True)
    words.set_max_width_chars(70)
    words.set_selectable(True)
    area.pack_start(words, False, False, 0)
    entry = Gtk.Entry()
    entry.set_visibility(False)
    entry.set_activates_default(True)
    caption = Gtk.Label.new_with_mnemonic(label)
    caption.set_xalign(0)
    caption.set_mnemonic_widget(entry)
    area.pack_start(caption, False, False, 0)
    area.pack_start(entry, False, False, 0)
    entry.get_accessible().set_description(note)
    d.show_all()
    entry.grab_focus()
    got = entry.get_text().strip() if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return got or None


# ---------- one running ACP program ----------

class AcpServer:
    """One running ACP program. Requests go in on its standard input, a
    line of JSON-RPC each; answers, notifications and its own requests come
    out on its standard output.

    post(function, ...) must run the function in the window's own thread:
    the lines are read in another one."""

    def __init__(self, post, on_message, on_exit, client):
        self.post, self.on_message, self.on_exit = post, on_message, on_exit
        self.client = client            # (name, title, capabilities)
        self.proc = None
        self.count = 0
        self.answers = {}           # our requests not yet answered: number -> function
        self.ready = False          # it has answered "initialize"
        self.backlog = []           # what waits for that
        self.errors = collections.deque(maxlen=30)
        self.closing = False
        self.hello = {}             # its answer to initialize
        self.hello_error = None
        self.on_ready = []          # functions to call once it has answered

    def start(self, argv, folder, env):
        """Starts it. Returns None, or what went wrong in words."""
        try:
            # A session of its own, so that stopping it also stops the
            # commands it started, and nothing else.
            self.proc = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         start_new_session=True)
        except OSError as e:
            return f"It could not be started in {short_path(folder)}: {e.strerror or e}."
        started(self.proc)
        threading.Thread(target=self.read, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self.read_errors, args=(self.proc,), daemon=True).start()
        name, title, capabilities = self.client
        self.count += 1
        self.answers[self.count] = self.hello_answer
        self.write({"jsonrpc": "2.0", "id": self.count, "method": "initialize", "params": {
            "protocolVersion": 1, "clientCapabilities": capabilities,
            "clientInfo": {"name": name, "title": title, "version": "1"}}}, now=True)
        return None

    def hello_answer(self, result, error):
        self.hello = result
        self.hello_error = error
        self.ready = True
        backlog, self.backlog = self.backlog, []
        for message in backlog:
            self.write(message, now=True)
        waiting, self.on_ready = self.on_ready, []
        for function in waiting:
            function()

    def capability(self, name):
        """Whether it can do something with conversations (ACP's
        sessionCapabilities: list, resume, close, additionalDirectories)."""
        caps = self.hello.get("agentCapabilities") if isinstance(
            self.hello.get("agentCapabilities"), dict) else {}
        session = caps.get("sessionCapabilities") if isinstance(
            caps.get("sessionCapabilities"), dict) else {}
        return name in session

    def read(self, proc):
        for raw in proc.stdout:
            if not raw.lstrip().startswith(b"{"):
                continue
            try:
                message = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            if isinstance(message, dict):
                self.post(self.take, proc, message)
        code = proc.wait()
        self.post(self.on_exit, self, code)

    def read_errors(self, proc):
        for raw in proc.stderr:
            line = raw.decode("utf-8", errors="replace").strip()
            if line:
                self.errors.append(line)

    def take(self, proc, m):
        if proc is not self.proc:
            return
        if "method" in m and "id" in m:
            self.on_message(self, "request", m)
        elif "method" in m:
            self.on_message(self, "notify", m)
        elif "id" in m:
            answer = self.answers.pop(m["id"], None)
            if answer is not None:
                error = m.get("error")
                if error is not None and not isinstance(error, dict):
                    error = {"message": str(error)}
                answer(m.get("result") if isinstance(m.get("result"), dict) else {}, error)

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def write(self, message, now=False):
        if not now and not self.ready:
            self.backlog.append(message)
            return True
        try:
            self.proc.stdin.write(json.dumps(message).encode() + b"\n")
            self.proc.stdin.flush()
            return True
        except (OSError, ValueError, AttributeError):
            return False

    def request(self, method, params, answer=None):
        """Asks it. answer(result, error) comes in the window's thread;
        error is None, or a dict with its message. Returns the request's
        number, or None if it could not be sent."""
        self.count += 1
        number = self.count
        if answer is not None:
            self.answers[number] = answer
        if not self.write({"jsonrpc": "2.0", "id": number, "method": method,
                           "params": params}):
            self.answers.pop(number, None)
            return None
        return number

    def notify(self, method, params):
        return self.write({"jsonrpc": "2.0", "method": method, "params": params})

    def respond(self, number, result):
        return self.write({"jsonrpc": "2.0", "id": number, "result": result})

    def fail(self, number, why):
        return self.write({"jsonrpc": "2.0", "id": number,
                           "error": {"code": -32601, "message": why}})

    def stop(self):
        """Ends it, and the commands it started. Only this program's own
        process group is signalled, by its number."""
        self.closing = True
        proc = self.proc
        if proc is None:
            return
        try:
            proc.stdin.close()
        except OSError:
            pass
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except OSError:
                pass
            threading.Thread(target=reap, args=(proc,), daemon=True).start()


# ---------- what a window can do: the buttons and their keys ----------

Action = collections.namedtuple("Action", "key name words keys function label")
Action.__doc__ = """One thing the window can do: key (for Commands), its
name and what it does in words (Commands and F1), its key ("Control+Shift+D",
or ""), the function (called with the backend), and the button's label (with
its Alt letter), or None for no button (only in Commands)."""


# ---------- the backend ----------

class AcpBackend(Backend):
    """An ACP helper for the window (sonaagent.agent.Backend): one running
    ACP program, kept while the window is open (it is started again when it
    ends, or when a setting that is part of how it is started changes), and
    one of its conversations ("sessions") at a time in it.

    A window's own backend says how its program is started (argv, env,
    wanted_flags) and adds what is its own."""

    # The window's name for the program, for errors: "Gemini CLI".
    client_name = "sona_acp_window"
    # The slash command that sums up the conversation, if the helper has one.
    compact_command = "compact"

    def __init__(self, ui):
        self.ui = ui
        self.agent = ui.agent
        self.server = None
        self.flags = None           # what the running server was started with
        self.session = None         # the conversation, once the helper has said its number
        self.attached = False       # a conversation is started or being started
        self.turn = None            # the number of the prompt being worked on
        self.mine = False           # ... sent from this window
        self.unsent = []            # messages that wait for the conversation to start
        self.tools = {}             # what the helper does in this piece of work
        self.stream = ""            # the reply being written
        self.problem = None
        self.stop_wanted = False
        self.attachments = []       # files and pictures for the next message
        self.options = {}           # its settings (ACP config options), by id
        self.model_list = None      # its models when it has no config option for them
        self.commands = []          # its commands and skills: (name, what, hint)
        self.diffs = []             # the files it changed in its last piece of work
        self.usage = None
        self.plan = []
        self.title = ""
        self.restart = False        # start the program afresh (it was signed out, say)
        self.reopen = False         # open the conversation afresh (new workspace folders)
        self.replay = None          # an earlier conversation being read
        self.loaded = None          # ... and opened by that
        self.asking = {}            # our open dialogs for its requests: number -> True
        self.early = []             # what it said of a conversation before saying its number
        self.setting_up = False     # what was chosen is being set in a new conversation
        self.opening = None
        self.authenticating = None
        self.folder = None
        self.closing = {}           # conversations being closed: number -> what waits for it

    # ----- what a window's own backend fills in -----
    @property
    def N(self):
        return self.agent.name

    @property
    def P(self):
        return self.agent.program

    def argv(self):
        """The ACP program and its arguments, or None when it is missing."""
        raise NotImplementedError

    def missing(self):
        """What is said when the program is missing."""
        return f"{self.P} is not installed on this computer."

    def env(self):
        """The program's surroundings: Sona's speech hooks for the
        terminal keep quiet, as this window reads the replies itself."""
        return dict(os.environ, SONA_AGENT_SPEECH_OFF="1")

    def wanted_flags(self):
        """What the program is started with that a setting can change
        (flags, or the parts of env that matter): when it differs from
        what the running one has, it is started again."""
        return []

    def capabilities(self):
        return {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False,
                "elicitation": {"form": {}, "url": {}}}

    def after_start(self, server):
        """The program was started (an API key to hand it, say)."""

    def session_params(self, folder):
        """What session/new, session/load and session/resume are given
        besides the conversation's number."""
        params = {"cwd": folder, "mcpServers": self.mcp_servers()}
        if self.server is not None and self.server.capability("additionalDirectories"):
            params["additionalDirectories"] = [d for d in self.ui.settings.get("dirs") or []
                                               if os.path.isdir(d) and d != folder]
        return params

    def mcp_servers(self):
        """Tool servers the window hands to every conversation (ACP's
        mcpServers). Most helpers read their own settings instead."""
        return []

    def model_wanted(self, value):
        """Whether one of the helper's models is offered in the list."""
        return True

    def model_words(self, value, name, description):
        """A model as it is listed: "Name: what it is"."""
        return str(name or value) + (f": {description}" if description else "")

    def mode_steps(self, session, mode):
        """The requests that put a new conversation in the permission mode
        chosen: [(method, params)]."""
        return [("session/set_mode", {"sessionId": session, "modeId": mode})]

    def mode_from_option(self, value):
        """A mode the helper says it is in (its "mode" config option), as
        one of the window's, or None."""
        return value if value in names(self.agent.modes) else None

    def signed_out(self, error):
        words = error_words(error).lower()
        return (error.get("code") == -32000 and "authentic" in words) or \
            any(w in words for w in ("authentication required", "not authenticated",
                                     "sign in", "signed in", "logged in", "log in to",
                                     "log in.", "log in,", "unauthorized",
                                     "unauthenticated", "no credential", "login required",
                                     "api key is missing", "invalid api key",
                                     "incorrect api key", "api key not valid",
                                     "api_key_invalid"))

    def terminal_command(self, session):
        """The command that opens the helper in a terminal, carrying on
        session when it is not None: a list, or None."""
        return None

    def account_lines(self):
        """Usage and account: lines about the account and what was used.
        Runs in a thread of its own."""
        return []

    # ----- the ACP program -----
    def ensure_server(self, folder=None):
        """The ACP server, started if it is not running (or if what it is
        started with is no longer what is chosen). None if it can't start."""
        flags = self.wanted_flags()
        if self.server is not None and self.server.alive() and not self.restart \
                and flags == self.flags:
            return self.server
        if self.server is not None:
            self.server.stop()
        self.restart = False
        argv = self.argv()
        if not argv:
            self.server = None
            return None
        server = AcpServer(self.ui.post, self.on_message, self.on_exit,
                           (self.client_name, self.agent.title, self.capabilities()))
        self.server = server
        self.flags = flags
        folder = folder or self.ui.folder
        if not os.path.isdir(folder):
            folder = os.path.expanduser("~")
        wrong = server.start(argv, folder, self.env())
        if wrong:
            self.server = None
            self.ui.note(f"{self.P}: {wrong}", speak=False)
            return None
        self.after_start(server)
        waiting, self.closing = self.closing, {}
        for functions in waiting.values():
            for function in functions:
                self.ui.post(function)
        return server

    def live_server(self):
        """The ACP server as it is, if it runs (for signing in: it need not
        be started afresh for that); else a new one."""
        if self.server is not None and self.server.alive():
            return self.server
        return self.ensure_server()

    def start(self, folder, resume=None):
        if self.server is None or not self.server.alive() or self.restart \
                or self.wanted_flags() != self.flags:
            if not self.argv():
                return self.missing()
            if self.ensure_server(folder) is None:
                return f"{self.P} could not be started in {short_path(folder)}."
        self.folder = folder
        self.session, self.attached, self.turn, self.mine = None, True, None, False
        self.unsent, self.tools, self.stream, self.problem = [], {}, "", None
        self.diffs, self.usage, self.plan, self.title = [], None, [], ""
        self.early, self.setting_up = [], False
        self.opening = object()     # this start, for deadline()
        server = self.server
        if not server.ready:
            # Its capabilities are needed to choose how to open a
            # conversation: that waits for its answer to initialize.
            opening = self.opening
            server.on_ready.append(lambda: self.open_session(server, folder, resume, opening))
        else:
            self.open_session(server, folder, resume, self.opening)
        return None

    def open_session(self, server, folder, resume, opening):
        if server is not self.server or opening is not self.opening or not self.attached:
            return
        if server.hello_error:
            self.attached = False
            why = error_words(server.hello_error)
            self.ui.note(f"{self.P} could not start: {why}.")
            return
        if resume and resume in self.closing:
            self.closing[resume].append(
                lambda: self.open_session(self.server, folder, resume, opening))
            return
        params = self.session_params(folder)
        if resume and self.loaded == resume:
            # Opened already, when what was said in it was read (Resume).
            self.loaded = None
            self.on_session(server, {}, None, resume, opened=True)
        elif resume and server.capability("resume"):
            server.request("session/resume", {"sessionId": resume, **params},
                           lambda r, e: self.on_session(server, r, e, resume))
            self.deadline(server)
        elif resume:
            # No resume: it is loaded, and what it says again of it is
            # not shown (it is in the window already).
            self.replay = {"id": resume, "said": [], "done": None, "quiet": True}
            server.request("session/load", {"sessionId": resume, **params},
                           lambda r, e: self.on_session(server, r, e, resume, opened=True))
            self.deadline(server)
        else:
            server.request("session/new", params, lambda r, e: self.on_session(server, r, e))

    def deadline(self, server):
        """If the helper has not opened the conversation after OPEN_LIMIT
        seconds, the window starts a new one, as when one is not found (and
        the message is not lost: Alt+Up)."""
        opening = self.opening

        def check():
            if server is self.server and self.attached and self.session is None \
                    and self.opening is opening:
                self.attached = False
                self.unsent = []
                self.ui.exited(0, f"{self.N} did not open it in time", True)
        timer = threading.Timer(OPEN_LIMIT, lambda: self.ui.post(check))
        timer.daemon = True
        timer.start()

    def on_session(self, server, result, error, resume=None, opened=False):
        if server is not self.server or not self.attached:
            return
        if error and resume and not opened and "load" in str(error.get("message", "")).lower():
            # It says to load it instead (it is not in its memory).
            self.replay = {"id": resume, "said": [], "done": None, "quiet": True}
            server.request("session/load", {"sessionId": resume,
                                            **self.session_params(self.folder)},
                           lambda r, e: self.on_session(server, r, e, resume, opened=True))
            return
        session = resume if (resume and not error) else result.get("sessionId")
        if error or not isinstance(session, str):
            if self.replay and self.replay.get("quiet"):
                self.replay = None
            why = error_words(error or {})
            self.attached = False
            unsent, self.unsent = self.unsent, []
            if self.signed_out(error or {}):
                self.restart = True
                if unsent:
                    self.ui.turn_done(why, signed_out=True)
                else:
                    self.ui.sign_in_known(False)
            elif resume:
                # As when Claude Code can't find one: the window starts
                # afresh, and the message is not lost (Alt+Up).
                self.ui.exited(0, why, True)
            elif unsent:
                self.ui.turn_done(f"{self.N} could not start a conversation: {why}")
            else:
                self.ui.note(f"{self.N} could not start a conversation: {why}.")
            return
        if self.replay and self.replay.get("quiet"):
            self.replay = None
        self.take_result(result)
        self.session = session
        self.setting_up = True
        self.ui.session_started(session)
        # What it said of this conversation before it said its number.
        early, self.early = self.early, []
        for m in early:
            if (m.get("params") or {}).get("sessionId") == session:
                self.on_message(server, "notify", m)
        if self.ui.signed_in is False:
            # It answers, so it is signed in after all: the Sign in button
            # goes, quietly.
            self.ui.signed_in = True
            if getattr(self.ui, "sign_in_button", None) is not None:
                self.ui.sign_in_button.hide()
        self.setup(server, self.setup_steps(session))

    def setup_steps(self, session):
        """What was chosen in the window, set in a new conversation:
        [(method, params, kind)]."""
        s = self.ui.settings
        steps = [(method, params, "mode") for method, params in self.mode_steps(session,
                                                                                s["mode"])]
        if s.get("model", "default") != "default":
            steps.append(self.model_request(session, s["model"]) + ("model",))
        if self.agent.effort and s.get("effort", "default") != "default" and \
                self.effort_option():
            steps.append(("session/set_config_option", {
                "sessionId": session, "configId": self.effort_option(),
                "value": s["effort"]}, "effort"))
        return steps

    def setup(self, server, steps):
        """The settings one after another, then the messages that waited."""
        if server is not self.server or not self.attached:
            return
        if not steps:
            self.setting_up = False
            unsent, self.unsent = self.unsent, []
            if not unsent and (self.restart or self.wanted_flags() != self.flags):
                # Something it is started with was changed while it was
                # starting: again, with it.
                self.restart_soon()
                return
            for text, attachments in unsent:
                self.begin_turn(text, attachments)
            if self.stop_wanted and not self.turn:
                self.stop_wanted = False
            return
        method, params, kind = steps[0]

        def done(result, error):
            if error:
                why = error_words(error)
                if kind == "mode":
                    first = self.agent.default_mode or self.agent.modes[0][0]
                    self.ui.mode_changed(first)
                    self.ui.note(f"{self.N} did not take the permission mode "
                                 f"{names(self.agent.modes).get(self.ui.settings['mode'])}: "
                                 f"{why}. It is in the mode "
                                 f"{names(self.agent.modes).get(first)} in this conversation.",
                                 speak=False)
                elif kind == "effort":
                    pass    # the model in use has no such level: its own is used
                else:
                    self.ui.note(f"{self.N} did not take the {kind} chosen: {why}.",
                                 speak=False)
            else:
                self.take_result(result)
            self.setup(server, steps[1:])
        server.request(method, params, done)

    # ----- its settings: models, effort, modes -----
    def take_result(self, result):
        """What an answer says of its settings: config options, models,
        modes."""
        if not isinstance(result, dict):
            return
        if isinstance(result.get("configOptions"), list):
            self.take_options(result["configOptions"])
        models = result.get("models")
        if isinstance(models, dict) and isinstance(models.get("availableModels"), list) \
                and not self.option("model"):
            self.model_list = [m for m in models["availableModels"] if isinstance(m, dict)
                               and m.get("modelId")]
            self.relist_models()
        modes = result.get("modes")
        if isinstance(modes, dict) and isinstance(modes.get("currentModeId"), str) \
                and modes["currentModeId"] in names(self.agent.modes) and self.session is None:
            pass    # the window sets its own choice right after

    def take_options(self, options):
        self.options = {o["id"]: o for o in options if isinstance(o, dict) and o.get("id")}
        mode = self.option("mode")
        if mode and isinstance(mode.get("currentValue"), str):
            ours = self.mode_from_option(mode["currentValue"])
            if ours and not self.setting_up and self.session:
                self.ui.mode_changed(ours)
        self.relist_models()

    def option(self, category):
        """The config option for model, thought_level (reasoning effort),
        mode or speed, by its category (or its usual id)."""
        ids = {"model": ("model",), "thought_level": ("effort", "reasoning_effort",
                                                      "thought_level"),
               "mode": ("mode",), "speed": ("fast-mode", "fast_mode", "speed")}
        for o in self.options.values():
            if o.get("category") == category:
                return o
        for key in ids.get(category, ()):
            if key in self.options:
                return self.options[key]
        return None

    def effort_option(self):
        o = self.option("thought_level")
        return o["id"] if o else None

    def relist_models(self):
        model = self.option("model")
        base = list(self.agent.models)
        if model and isinstance(model.get("options"), list):
            listed = [(str(o.get("value")), self.model_words(str(o.get("value")), o.get("name"),
                                                             o.get("description")))
                      for o in flat_options(model["options"])
                      if self.model_wanted(str(o.get("value")))]
        elif self.model_list:
            listed = [(str(m["modelId"]), self.model_words(str(m["modelId"]), m.get("name"),
                                                           m.get("description")))
                      for m in self.model_list if self.model_wanted(str(m["modelId"]))]
        else:
            listed = []
        if listed:
            self.ui.models = base + [row for row in listed if row[0] != "default"]
        self.ui.relabel()

    def model_request(self, session, value):
        """(method, params) that changes the model."""
        model = self.option("model")
        if model:
            return ("session/set_config_option", {"sessionId": session,
                                                  "configId": model["id"], "value": value})
        return ("session/set_model", {"sessionId": session, "modelId": value})

    def effort_rows(self):
        o = self.option("thought_level")
        rows = []
        if o and isinstance(o.get("options"), list):
            for v in flat_options(o["options"]):
                value = str(v.get("value"))
                if value == "default":
                    continue
                name = str(v.get("name") or value)
                rows.append((value, effort_name(value) if name.lower() == value.lower()
                             else name))
        return rows or [(e, effort_name(e)) for e in ("low", "medium", "high")]

    def running(self):
        return self.attached and self.server is not None and self.server.alive()

    def token(self):
        return self.server

    # ----- messages -----
    def send(self, text):
        self.problem = None
        attachments, self.attachments = self.attachments, []
        if attachments:
            labels = [a.get("name") or a.get("uri", "").rsplit("/", 1)[-1]
                      for a in attachments]
            self.ui.post(self.ui.note, "With it: " + "; ".join(labels) + ".", False)
        if self.session and not self.setting_up and \
                (self.restart or self.reopen or self.wanted_flags() != self.flags):
            # Something it is started with changed while it worked (the
            # permission mode, say): it is started again with it first,
            # carrying on the conversation, and the message goes then.
            session = self.session
            self.reopen = False
            if self.start(self.folder or self.ui.folder, resume=session):
                return False
            self.mine = True
            self.unsent = [(text, attachments)]
            return True
        self.mine = True
        if self.session is None or self.setting_up:
            self.unsent.append((text, attachments))
            return True
        return self.begin_turn(text, attachments)

    def begin_turn(self, text, attachments=()):
        blocks = [{"type": "text", "text": text}]
        for a in attachments:
            # The name is for the window's own words; ACP's picture has none.
            blocks.append({k: v for k, v in a.items()
                           if k != "path" and not (k == "name" and a["type"] == "image")})
        self.tools, self.diffs, self.plan, self.stream, self.problem = {}, [], [], "", None
        server = self.server
        holder = [None]
        number = server.request("session/prompt", {"sessionId": self.session, "prompt": blocks},
                                lambda r, e: self.on_prompt_done(server, holder[0], r, e))
        holder[0] = number
        self.turn = number
        if number is None:
            self.mine = False
            return False
        return True

    def on_prompt_done(self, server, number, result, error):
        if server is not self.server or number != self.turn:
            return
        self.turn = None
        self.withdraw_all()
        mine, self.mine = self.mine, False
        reply, self.stream = self.stream, ""
        if not mine:
            return
        stop = result.get("stopReason")
        if reply.strip():
            self.ui.finish_reply(reply, stop == "cancelled")
        if error:
            why = error_words(error)
            out = self.signed_out(error)
            if out:
                self.restart = True
            self.ui.turn_done(why, signed_out=out)
        elif self.problem:
            problem, self.problem = self.problem, None
            self.ui.turn_done(problem, signed_out=self.signed_out({"message": problem}))
        elif stop == "refusal":
            self.ui.turn_done(f"{self.N} refused to do this.")
        elif stop in ("max_tokens", "max_turn_requests"):
            self.ui.turn_done(f"{self.N} stopped: it reached its limit for one message. "
                              "Send \"go on\" to let it carry on.")
        else:
            self.ui.turn_done()

    def interrupt(self):
        if self.turn is not None and self.session:
            self.server.notify("session/cancel", {"sessionId": self.session})
        elif self.unsent:
            # Not sent yet: nothing to stop but the waiting.
            self.unsent = []
            self.mine = False
            self.ui.turn_done()
        else:
            self.stop_wanted = True

    def end(self):
        """The conversation is let go. The ACP server is kept for the next
        one, unless it is working: then it is ended, and what it started."""
        if self.server is not None and (self.turn is not None or self.unsent
                                        or not self.server.alive()):
            self.server.stop()
            self.server = None
        elif self.server is not None and self.session and self.session != self.loaded \
                and self.server.capability("close"):
            # Opening it again waits for this (the helper refuses while it closes).
            ident, server = self.session, self.server
            self.closing.setdefault(ident, [])

            def closed(_result, _error):
                if server is self.server:
                    for function in self.closing.pop(ident, []):
                        function()
            server.request("session/close", {"sessionId": ident}, closed)
        self.session, self.attached, self.turn, self.mine = None, False, None, False
        self.unsent, self.stream, self.stop_wanted = [], "", False
        self.asking, self.early, self.setting_up = {}, [], False

    def change(self, kind, value):
        """The model, reasoning effort and permission mode are changed in
        the conversation; the workspace folders with the conversation
        opened again (or the program started again, when they are part of
        how it is started)."""
        if kind == "dirs":
            self.restart_soon(process=self.dirs_need_restart())
            return "done"
        if not (self.running() and self.session):
            return None
        if kind == "mode":
            steps = self.mode_steps(self.session, value)
            if not steps:
                return "done"
            method, params = steps[0]
            rest = steps[1:]
        elif kind == "model":
            if value == "default":
                return "done"       # its own choice comes back with a new conversation
            method, params = self.model_request(self.session, value)
            rest = []
        elif kind == "effort":
            if value == "default" or not self.effort_option():
                return "done"
            method, params = "session/set_config_option", {
                "sessionId": self.session, "configId": self.effort_option(), "value": value}
            rest = []
        else:
            return "done"
        server = self.server

        def answered(result, error):
            if server is not self.server:
                return
            self.take_result(result)
            for m, p in rest:
                server.request(m, p, lambda r, e: self.take_result(r))
            self.ui.changed(kind, value, not error, error_words(error) if error else None)
            if not error and kind == "model" and self.agent.effort and \
                    self.ui.settings.get("effort", "default") in dict(self.effort_rows()) \
                    and self.effort_option():
                server.request("session/set_config_option", {
                    "sessionId": self.session, "configId": self.effort_option(),
                    "value": self.ui.settings["effort"]},
                    lambda r, e: self.take_result(r))
        server.request(method, params, answered)
        return "asked"

    def dirs_need_restart(self):
        """Whether more workspace folders need the program started again."""
        return False

    def restart_soon(self, process=True):
        """The conversation is opened again (or, with process, the program
        is started again too), carrying on the conversation, as soon as it
        is not working. While it works, that waits for the next message
        (send)."""
        if process:
            self.restart = True
        else:
            self.reopen = True
        self.ui.post(self.restart_now)

    def restart_now(self):
        """restart_soon's work, if it is still to do: a message sent
        meanwhile may have done it already."""
        if self.ui.busy or self.ui.loading or not self.session or not self.running() \
                or self.setting_up:
            return
        if self.restart or self.reopen or self.wanted_flags() != self.flags:
            self.reopen = False
            self.ui.begin(self.session)

    def request_id(self, request):
        return request.get("id")

    def withdraw_all(self):
        for number in list(self.asking):
            self.ui.withdraw(number)
        self.asking = {}

    # ----- earlier conversations -----
    def title_wanted(self, title):
        """Whether a conversation with this title is listed in Resume."""
        return bool(title)

    def list_conversations(self, done):
        server = self.ensure_server()
        if server is None:
            done([])
            return
        if not server.ready:
            server.on_ready.append(lambda: self.list_conversations(done))
            return
        if not server.capability("list"):
            done([])
            return
        out = []

        def listed(result, error, pages=1):
            for s in result.get("sessions") or []:
                if not isinstance(s, dict) or not isinstance(s.get("sessionId"), str):
                    continue
                title = str(s.get("title") or "").strip()
                if not self.title_wanted(title):
                    continue
                out.append({"id": s["sessionId"], "time": iso_seconds(s.get("updatedAt")),
                            "folder": s.get("cwd"), "title": one_line(title, 100)})
            cursor = result.get("nextCursor")
            if cursor and pages < 6 and not error:
                server.request("session/list", {"cursor": cursor},
                               lambda r, e: listed(r, e, pages + 1))
                return
            if error and self.signed_out(error):
                self.ui.sign_in_known(False)
            out.sort(key=lambda c: c["time"], reverse=True)
            done(out)
        if server.request("session/list", {}, listed) is None:
            done([])

    def conversation_text(self, conversation, done):
        """What was said in it: the helper opens it (session/load) and says
        it all again first. The window then carries on in it."""
        server = self.ensure_server()
        if server is None:
            done([])
            return
        if not server.ready:
            server.on_ready.append(lambda: self.conversation_text(conversation, done))
            return
        ident = conversation["id"]
        if ident in self.closing:
            self.closing[ident].append(lambda: self.conversation_text(conversation, done))
            return
        replay = {"id": ident, "said": [], "done": done, "last": time.monotonic()}
        self.replay = replay
        self.loaded = None

        def finish(ok=True):
            if replay.get("done") is None:
                return
            got, replay["done"] = replay["done"], None
            if self.replay is replay:
                self.replay = None
            self.loaded = ident if ok else None
            got(replay["said"][-400:])

        def loaded(result, error):
            if server is not self.server:
                return
            if error:
                if replay.get("done") is None and self.session == ident:
                    # It was being carried on already: it can't be after all.
                    self.attached = False
                    self.ui.exited(0, error_words(error), True)
                finish(False)
                return
            self.take_result(result)
            finish(True)
        folder = conversation.get("folder") or self.ui.folder
        if server.request("session/load", {
                "sessionId": ident,
                **self.session_params(folder if folder and os.path.isdir(folder)
                                      else self.ui.folder)}, loaded) is None:
            finish(False)
            return

        # The helper may take long to answer once it has said it all
        # again: what was said is shown when nothing more has come for a
        # while.
        def watch():
            while replay.get("done") is not None:
                time.sleep(0.5)
                quiet = time.monotonic() - replay["last"]
                if quiet > (4 if replay["said"] else 30):
                    self.ui.post(finish, True)
                    return
        threading.Thread(target=watch, daemon=True).start()

    def take_replay(self, kind, text):
        replay = self.replay
        who = "you" if kind == "user_message_chunk" else "agent"
        replay["last"] = time.monotonic()
        if replay["said"] and replay["said"][-1][0] == who:
            replay["said"][-1] = (who, replay["said"][-1][1] + text)
        else:
            replay["said"].append((who, text))

    # ----- Commands -----
    def command_rows(self):
        rows = [(a.key, f"{a.name}: {a.words}" + (f" ({a.keys})" if a.keys else ""))
                for a in self.agent.actions]
        rows += [("/" + name, f"/{name}: {one_line(what, 200)}")
                 for name, what, _hint in self.commands]
        return rows

    def command_chosen(self, key):
        if key.startswith("/"):
            self.put_slash(key[1:])
            return
        for a in self.agent.actions:
            if a.key == key:
                a.function(self)
                return

    def put_slash(self, name):
        hint = next((h for n, _w, h in self.commands if n == name), "")
        self.ui.put_command(f"/{name} ", f"Slash {name} is in the message box. Add "
                            + (f"{hint}, " if hint else "what it is for, ")
                            + "then press Enter.")

    # ----- what the helper says -----
    def on_message(self, server, kind, m):
        if server is not self.server:
            return
        if kind == "request":
            params = m.get("params") if isinstance(m.get("params"), dict) else {}
            if params.get("sessionId") not in (None, self.session) and \
                    m.get("method") in ("session/request_permission",):
                server.respond(m["id"], {"outcome": {"outcome": "cancelled"}})
                return
            if m.get("method") not in ("session/request_permission", "elicitation/create"):
                # Something this window has no part in (reading files for
                # it, terminals). An answer must come all the same.
                server.fail(m["id"], f"The {self.agent.title} can't do that.")
                return
            self.asking[m["id"]] = True
            self.ui.request(m)
            return
        method = m.get("method")
        p = m.get("params") if isinstance(m.get("params"), dict) else {}
        if method != "session/update":
            self.other_notice(method, p)
            return
        update = p.get("update") if isinstance(p.get("update"), dict) else {}
        what = update.get("sessionUpdate")
        sid = p.get("sessionId")
        if self.replay is not None and sid == self.replay["id"]:
            if what in ("user_message_chunk", "agent_message_chunk"):
                content = update.get("content") if isinstance(update.get("content"),
                                                              dict) else {}
                if content.get("type") == "text" and not self.replay.get("quiet"):
                    self.take_replay(what, str(content.get("text", "")))
                elif not self.replay.get("quiet"):
                    self.replay["last"] = time.monotonic()
                return
            if what in ("tool_call", "tool_call_update", "agent_thought_chunk", "plan"):
                if not self.replay.get("quiet"):
                    self.replay["last"] = time.monotonic()
                return
        if self.session is None and self.attached and sid:
            self.early.append(m)        # kept until it says which conversation is ours
            return
        if sid != self.session:
            return      # another conversation (one let go)
        ui = self.ui
        if what == "agent_message_chunk":
            content = update.get("content") if isinstance(update.get("content"), dict) else {}
            text = str(content.get("text", "")) if content.get("type") == "text" else ""
            if not self.mine or not text:
                return
            self.stream += text
            ui.reply_piece(text)
        elif what == "tool_call":
            self.tool_started(update)
        elif what == "tool_call_update":
            self.tool_updated(update)
        elif what == "plan":
            self.plan_updated(update)
        elif what == "available_commands_update":
            self.commands = [(str(c["name"]).lstrip("/"), str(c.get("description") or ""),
                              str((c.get("input") or {}).get("hint") or "")
                              if isinstance(c.get("input"), dict) else "")
                             for c in update.get("availableCommands") or []
                             if isinstance(c, dict) and c.get("name")]
        elif what == "current_mode_update":
            mode = update.get("currentModeId") or update.get("modeId")
            if isinstance(mode, str) and mode in names(self.agent.modes):
                ui.mode_changed(mode)
        elif what == "config_option_update":
            if isinstance(update.get("configOptions"), list):
                self.take_options(update["configOptions"])
        elif what == "usage_update":
            self.usage = update
        elif what == "session_info_update":
            if isinstance(update.get("title"), str):
                self.title = update["title"]

    def other_notice(self, method, params):
        """A notification that is not about a conversation (signing in,
        say)."""

    def tool_started(self, update):
        ident = update.get("toolCallId")
        if not ident:
            return
        self.tools[ident] = dict(update)
        self.keep_diffs(update)
        if not self.mine:
            return
        if self.stream.strip():
            # What it said before it set to work is a reply of its own.
            reply, self.stream = self.stream, ""
            self.ui.finish_reply(reply, False)
        words = tool_words(update)
        if words:
            self.tools[ident]["said"] = True
            self.ui.tool_line(words, ident, False)

    def tool_updated(self, update):
        ident = update.get("toolCallId")
        tool = self.tools.setdefault(ident, {"toolCallId": ident})
        tool.update({k: v for k, v in update.items() if v is not None})
        self.keep_diffs(update)
        if not self.mine:
            return
        if not tool.get("said"):
            words = tool_words(tool)
            if words:
                if self.stream.strip():
                    reply, self.stream = self.stream, ""
                    self.ui.finish_reply(reply, False)
                tool["said"] = True
                self.ui.tool_line(words, ident, False)
        if update.get("status") in ("completed", "failed"):
            self.ui.tool_finished(ident, update["status"] == "failed")

    def keep_diffs(self, update):
        for c in update.get("content") or []:
            if isinstance(c, dict) and c.get("type") == "diff" and c.get("path"):
                self.diffs = [d for d in self.diffs if d.get("path") != c["path"]
                              or d.get("tool") != update.get("toolCallId")]
                self.diffs.append({**c, "tool": update.get("toolCallId")})

    def plan_updated(self, update):
        entries = [e for e in update.get("entries") or [] if isinstance(e, dict)]
        plan = [(str(e.get("content", "")), str(e.get("status", ""))) for e in entries]
        if not plan or plan == self.plan or not self.mine:
            self.plan = plan
            return
        self.plan = plan
        state = {"completed": "done", "in_progress": "doing now", "pending": "to do"}
        lines = [f"{n}. {step} ({state.get(status, status)})"
                 for n, (step, status) in enumerate(plan, 1)]
        self.ui.entry(f"{self.N}'s plan:\n" + "\n".join(lines) + "\n")
        if self.ui.speaking() == "all" and not self.ui.stopping:
            now = next((step for step, status in plan if status == "in_progress"), None)
            self.ui.announce(f"{self.N}'s plan has changed." + (f" Now: {now}." if now else ""))

    def on_exit(self, server, code):
        """The ACP program ended."""
        if server is not self.server:
            return
        self.server = None
        was = self.attached
        self.session, self.attached, self.turn, self.mine = None, False, None, False
        self.unsent = []
        if server.closing or not was:
            return
        self.ui.exited(code, " ".join(server.errors)[-600:], False)

    # ----- permission, questions -----
    def handle_request(self, m):
        method = m.get("method")
        number = m.get("id")
        params = m.get("params") if isinstance(m.get("params"), dict) else {}
        if number not in self.asking:
            return          # withdrawn meanwhile
        try:
            if method == "session/request_permission":
                self.ask_permission(number, params)
            elif method == "elicitation/create":
                self.ask_elicitation(number, params)
            elif self.server is not None:
                self.server.fail(number, f"The {self.agent.title} can't do that.")
        finally:
            self.asking.pop(number, None)

    def ask_permission(self, number, params):
        ui, server = self.ui, self.server
        tool = dict(self.tools.get((params.get("toolCall") or {}).get("toolCallId"), {}))
        tool.update({k: v for k, v in (params.get("toolCall") or {}).items() if v is not None})
        head, details, _command = permission_words(tool, self.N)
        options = [o for o in params.get("options") or [] if isinstance(o, dict)]
        by_kind = {}
        for o in options:
            by_kind.setdefault(o.get("kind"), o)
        allow = by_kind.get("allow_once") or by_kind.get("allow_always")
        always = by_kind.get("allow_always")
        deny = by_kind.get("reject_once") or by_kind.get("reject_always")
        if allow is None or deny is None:
            # Not the usual kinds: go by what each choice says.
            for o in options:
                words = str(o.get("name") or o.get("title") or "").lower()
                if allow is None and ("allow" in words or "always" in words
                                      or "yes" in words or "proceed" in words):
                    allow = o
                if deny is None and ("deny" in words or "reject" in words
                                     or "never" in words or "no" == words.strip()
                                     or "cancel" in words):
                    deny = o
        if always is not None and always is not allow:
            what = str(always.get("name") or "").strip()
            always_words = (f"allow it the way {self.N} puts it: " + what) if what and \
                what.lower() not in ("always allow", "allow always") else \
                "allow this kind of thing for the rest of this conversation"
        else:
            always_words = ""
        answer = ui.permission_dialog(number, head, details, "_Allow", "_Deny",
                                      "Deny and say wh_y...", f"{self.N} asks for permission",
                                      always_words, None)
        if server is not self.server:
            return
        chosen = {1: allow, 2: always, 3: deny, 4: deny}.get(answer)
        if answer == ui.Gtk.ResponseType.NONE or chosen is None:
            server.respond(number, {"outcome": {"outcome": "cancelled"}})
            return
        server.respond(number, {"outcome": {"outcome": "selected",
                                            "optionId": chosen.get("optionId")}})
        if answer == 4:
            why = (ui.ask_text(f"{self.N} asks for permission",
                               f"_What should {self.N} do instead?") or "").strip()
            if why and server is self.server:
                # ACP can't add to the work going on: it goes as the next
                # message, queued, as one typed now would.
                ui.send("I said no to that. " + why)

    def ask_elicitation(self, number, params):
        """The helper (or a tool server) asks something: to open a web page
        (with a code to enter there, when signing in), or questions with
        choices, as a form."""
        ui, server = self.ui, self.server
        message = str(params.get("message") or "")
        if params.get("mode") == "url":
            answer = ui.permission_dialog(number, f"{self.N} asks you to open a web page.",
                                          message + "\nAddress: " + str(params.get("url", "")),
                                          "_Open the page", "_No", None, f"{self.N} asks",
                                          "", None)
            if server is not self.server or answer == ui.Gtk.ResponseType.NONE:
                if server is self.server:
                    server.respond(number, {"action": "cancel"})
                return
            if answer == 1 and params.get("url"):
                ui.open_link(str(params["url"]))
                if message:
                    ui.note(message, speak=False)
            server.respond(number, {"action": "accept" if answer == 1 else "decline"})
            return
        schema = params.get("requestedSchema") if isinstance(params.get("requestedSchema"),
                                                             dict) else {}
        fields = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        field_names = list(fields)
        if not field_names:
            answer = ui.permission_dialog(number, message or f"{self.N} asks.", "",
                                          "_Yes", "_No", None, f"{self.N} asks", "", None)
            if server is self.server:
                server.respond(number, {"action": "cancel" if answer == ui.Gtk.ResponseType.NONE
                                        else "accept" if answer == 1 else "decline"})
            return
        # A choice with a field beside it for an answer of one's own (its
        # name says "write in" or "other") is asked as one question.
        own = {}
        for name in field_names:
            low = bare(name)
            marker = next((w for w in ("writein", "other", "custom", "freeform")
                           if w in low), None)
            if marker:
                for base in field_names:
                    if base != name and choices_of(fields[base]) and \
                            bare(base) == low.replace(marker, ""):
                        own[base] = name
                        break
        asked = [n for n in field_names if n not in own.values()]
        content = {}
        for n, name in enumerate(asked):
            field = fields[name] if isinstance(fields[name], dict) else {}
            choices = choices_of(field)
            many = field.get("type") == "array"
            question = (message + "\n" if n == 0 and message else "") + (
                str(field.get("title") or name) + (
                    f": {field['description']}" if field.get("description") else ""))
            if field.get("type") == "boolean":
                choices = [("yes", "Yes"), ("no", "No")]
            got = ui.ask_question(number, question, [(label, "") for _v, label in choices],
                                  many, n + 1, len(asked),
                                  other=not choices or name in own or many)
            if server is not self.server:
                return
            if got is None:
                server.respond(number, {"action": "cancel"})
                return
            labels = {label: value for value, label in choices}
            kind = field.get("type")
            if many:
                content[name] = [labels.get(x.strip(), x.strip()) for x in got.split(",")
                                 if x.strip()]
            elif got in labels:
                content[name] = labels[got] if kind != "boolean" else got == "yes"
            elif name in own:
                content[own[name]] = got
            else:
                try:
                    content[name] = (int(got) if kind == "integer" else float(got)
                                     if kind == "number" else got)
                except ValueError:
                    content[name] = got
        server.respond(number, {"action": "accept", "content": content})

    # ----- signing in through the helper itself (ACP authenticate) -----
    def auth_methods(self):
        server = self.live_server()
        return [m for m in (server.hello.get("authMethods") if server else None) or []
                if isinstance(m, dict) and (m.get("id") or m.get("methodId"))]

    def authenticate(self, method, meta=None, then=None):
        """Signs in through the helper (ACP authenticate). then(ok, why)
        comes when it answers."""
        server = self.live_server()
        if server is None:
            self.ui.note(f"{self.P} is not running, so it can't sign in now.")
            return
        if not server.ready:
            server.on_ready.append(lambda: self.authenticate(method, meta, then))
            return
        if self.authenticating is not None:
            server.notify("$/cancel_request", {"requestId": self.authenticating})

        def done(result, error):
            if self.authenticating != number or server is not self.server:
                return      # a later Sign in took its place, or it was started again
            self.authenticating = None
            if error:
                why = error_words(error)
                if then:
                    then(False, why)
                else:
                    self.ui.note(f"Signing in to {self.N} did not work: {why}.")
                return
            self.restart = False        # this program is signed in now: it is kept
            if then:
                then(True, None)
            else:
                self.ui.sign_in_known(True)
        params = {"methodId": method}
        if meta:
            params["_meta"] = meta
        number = server.request("authenticate", params, done)
        self.authenticating = number

    # ----- the buttons every ACP window has -----
    def ready(self):
        """True when there is a conversation to work in; else says why."""
        if self.session and self.server is not None and self.server.alive():
            return True
        if not self.running() and not self.ui.loading:
            self.ui.begin(self.ui.session)
        self.ui.announce(f"{self.N} is starting. Try again in a moment.")
        return False

    def idle(self):
        if self.ui.busy:
            self.ui.announce(f"{self.N} is working. Wait until it has finished, or press "
                             "Escape to stop it.")
            return False
        return self.ready()

    def in_thread(self, work, then):
        """work() in a thread of its own (it takes a moment); then(result)
        in the window's."""
        threading.Thread(target=lambda: self.ui.post(then, work()), daemon=True).start()

    def run(self, argv, timeout=LIMIT, folder=None, stdin_text=None, env=None):
        """Runs a program of the helper's, to list or change something:
        (worked, what it wrote)."""
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE if stdin_text is not None
                                    else subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    env=env or self.env(),
                                    cwd=folder if folder and os.path.isdir(folder)
                                    else os.path.expanduser("~"),
                                    start_new_session=True)
        except OSError as e:
            return False, f"{os.path.basename(argv[0])} could not be started: {e.strerror or e}."
        started(proc)
        try:
            out, _ = proc.communicate(stdin_text.encode() if stdin_text is not None else None,
                                      timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except OSError:
                pass
            reap(proc, 2)
            return False, f"{os.path.basename(argv[0])} did not finish within {timeout} seconds."
        return proc.returncode == 0, out.decode("utf-8", errors="replace").strip()

    def show_changes(self):
        def show(diff, what):
            if not diff.strip():
                self.ui.tell(f"There are no changes to show: {self.N} changed no files in its "
                             "last piece of work here, and Git knows of no changes in "
                             f"{short_path(self.ui.folder)}.")
                return
            self.ui.show_text(what, diff, what, buttons=[
                ("Cop_y", lambda: self.ui.copy(diff)),
                ("_Save...", lambda: self.ui.save_text(diff, "Save the changes",
                                                      f"{self.N} changes.diff",
                                                      "The changes"))])
        if self.diffs:
            show(diff_text(self.diffs), f"What {self.N} changed in its last piece of work")
            return
        folder = self.ui.folder

        def git():
            try:
                r = subprocess.run(["git", "diff", "HEAD"], cwd=folder, capture_output=True,
                                   text=True, timeout=20, stdin=subprocess.DEVNULL)
                return r.stdout if r.returncode == 0 else ""
            except (OSError, subprocess.TimeoutExpired):
                return ""
        self.in_thread(git, lambda diff: show(diff, "The changes in the folder, from Git"))

    def compact(self):
        if not self.idle():
            return
        command = self.compact_command
        known = [n for n, _w, _h in self.commands]
        if known and command not in known:
            self.ui.tell(f"{self.N} has no command to shorten the conversation in this "
                         "version.")
            return
        self.ui.work(f"You asked {self.N} to shorten the conversation so far to a summary.")
        self.ui.last_prompt = ""
        self.mine = True
        if not self.begin_turn("/" + command):
            self.mine = False
            self.ui.turn_done(f"{self.N} did not start on it.")

    def usage_and_account(self):
        ui = self.ui

        def show(lines):
            lines = list(lines or [])
            effort = (f" Reasoning effort: {effort_name(ui.settings.get('effort'))}."
                      if self.agent.effort else "")
            lines.append(f"Model: {ui.model_name()}.{effort} Permission mode: "
                         f"{ui.mode_name()}.")
            dirs = ui.settings.get("dirs") or []
            if dirs:
                lines.append("More workspace folders: " + "; ".join(short_path(d)
                                                                     for d in dirs) + ".")
            usage = self.usage if isinstance(self.usage, dict) else {}
            if isinstance(usage.get("used"), (int, float)) and usage.get("size"):
                lines.append(f"{self.N}'s memory of this conversation is "
                             f"{round(100 * usage['used'] / usage['size'])} percent full.")
            cost = usage.get("cost") if isinstance(usage.get("cost"), dict) else {}
            if isinstance(cost.get("amount"), (int, float)) and cost.get("amount"):
                lines.append(f"This conversation has cost about {cost['amount']:.2f} "
                             f"{cost.get('currency') or 'USD'} so far.")
            ui.show_text("Usage and account", "\n".join(lines), "Usage and account")
        self.in_thread(self.account_lines, show)

    def attach(self):
        Gtk = self.ui.Gtk
        d = Gtk.FileChooserDialog(title="Files and pictures to go with your next message",
                                  transient_for=self.ui, action=Gtk.FileChooserAction.OPEN)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Add", Gtk.ResponseType.OK)
        d.set_select_multiple(True)
        d.set_current_folder(self.ui.folder)
        paths = d.get_filenames() if d.run() == Gtk.ResponseType.OK else []
        d.destroy()
        self.add_files(paths)
        self.ui.box.grab_focus()

    def add_files(self, paths):
        pictures = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                    ".gif": "image/gif", ".webp": "image/webp"}
        too_big = []
        for path in paths:
            kind = pictures.get(os.path.splitext(path)[1].lower())
            if kind:
                try:
                    if os.path.getsize(path) > 20 * 1024 * 1024:
                        too_big.append(os.path.basename(path))
                        continue
                    with open(path, "rb") as f:
                        data = base64.b64encode(f.read()).decode()
                except OSError:
                    too_big.append(os.path.basename(path))
                    continue
                self.attachments.append({"type": "image", "mimeType": kind, "data": data,
                                         "uri": "file://" + path,
                                         "name": os.path.basename(path)})
            else:
                self.attachments.append({"type": "resource_link", "uri": "file://" + path,
                                         "name": os.path.basename(path)})
        if too_big:
            self.ui.note("These could not be added (too big, or not readable): "
                         + "; ".join(too_big) + ".")
        if paths:
            n = len(self.attachments)
            self.ui.announce(("1 file goes" if n == 1 else f"{n} files go")
                             + " with your next message.")

    def choose_effort(self):
        self.ui.choose_effort()

    def skills(self):
        if not self.commands:
            self.ui.tell(f"{self.N} has not said what commands and skills it has yet. It "
                         "says so when a conversation starts; try again in a moment.")
            return
        got = self.ui.choose(f"{self.N}'s commands and skills",
                             [(name, f"/{name}: {one_line(what, 200)}")
                              for name, what, _h in self.commands],
                             ok="_Put in the message box")
        if got:
            self.put_slash(got)

    def workspace_folders(self):
        while True:
            dirs = list(self.ui.settings.get("dirs") or [])
            rows = [(("remove", d), f"{short_path(d)}: remove it from the workspace")
                    for d in dirs] + [(("add",), "Add a folder...")]
            got = self.ui.choose("More workspace folders, besides "
                                 + short_path(self.ui.folder), rows, ok="_Choose")
            if not got:
                return
            if got[0] == "remove":
                dirs.remove(got[1])
            else:
                Gtk = self.ui.Gtk
                d = Gtk.FileChooserDialog(title=f"A folder {self.N} may work in too",
                                          transient_for=self.ui,
                                          action=Gtk.FileChooserAction.SELECT_FOLDER)
                d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
                d.add_button("_Add this folder", Gtk.ResponseType.OK)
                d.set_current_folder(os.path.expanduser("~"))
                path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
                d.destroy()
                if not path or path in dirs or path == self.ui.folder:
                    continue
                dirs.append(path)
            self.ui.change("dirs", dirs)

    def continue_last(self):
        if self.ui.busy:
            self.idle()
            return

        def listed(found):
            found = [c for c in found if c["id"] != self.ui.session]
            here = [c for c in found if c["folder"] == self.ui.folder] or found
            if not here:
                self.ui.tell("There are no earlier conversations yet.")
                return
            self.ui.carry_on(here[0])
        self.list_conversations(listed)

    def open_terminal(self):
        ui = self.ui
        rows = [("here", f"{self.N} in {short_path(ui.folder)}")]
        if ui.session and self.terminal_command(ui.session):
            rows.insert(1, ("this", "This conversation, to carry it on in the terminal"))
        got = ui.choose(f"Open {self.N} in a terminal", rows, ok="_Open")
        if not got:
            return
        command = self.terminal_command(ui.session if got == "this" else None)
        if command:
            self.terminal(self.P, command)

    def terminal(self, title, command, env=None):
        folder = self.ui.folder
        script = (shlex.join(command) + '; echo; echo "Press Enter to close this window."; '
                  "read -r _")
        if shutil.which("terminator"):
            argv = ["terminator", "--title", title, "-x", "sh", "-c", script]
        elif shutil.which("mate-terminal"):
            argv = ["mate-terminal", "--disable-factory", "-t", title,
                    "--working-directory", folder, "-e", "sh -c " + shlex.quote(script)]
        else:
            self.ui.note("No terminal program is installed. Terminator is in Sona Manager, "
                         "All Software, and puts this back.")
            return False
        try:
            subprocess.Popen(argv, start_new_session=True, env=env or self.env(), cwd=folder,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            self.ui.note(f"The terminal could not be opened: {e.strerror or e}.")
            return False
        self.ui.announce(f"A terminal opened with {title}.")
        return True


# ---------- the agent ----------

class AcpAgent(Agent):
    """An ACP window's words, files and buttons (sonaagent.agent.Agent),
    with its buttons and keys made from its actions (see Action)."""

    actions = []        # [Action]
    rows = []           # the rows of buttons: [[action key, ...], ...]
    # Modes that let the helper do anything, asked about first:
    # {mode: the question}.
    dangerous = {}

    @property
    def help_keys(self):
        return "\n" + "\n".join(f"{a.keys}: {a.name}." for a in self.actions if a.keys)

    def more_rows(self, ui):
        b = ui.backend
        by_key = {a.key: a for a in self.actions}
        out = []
        for row in self.rows:
            buttons = []
            for key in row:
                a = by_key[key]
                widget = ui.button(a.label or a.name, lambda a=a: a.function(b))
                if a.keys:
                    widget.get_accessible().set_description(a.keys)
                buttons.append(widget)
            out.append(buttons)
        return out

    def window_key(self, ui, name, held):
        Gdk = ui.Gdk
        if held != Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK:
            return False
        for a in self.actions:
            if a.keys.startswith("Control+Shift+") and \
                    a.keys.rsplit("+", 1)[1].lower() == name.lower():
                a.function(ui.backend)
                return True
        return False

    def mode_allowed(self, ui, mode):
        question = self.dangerous.get(mode)
        return question is None or ui.confirm(question)

    def changed_words(self, ui, kind):
        if kind == "dirs":
            n = len(ui.settings.get("dirs") or [])
            return ("No more workspace folders." if not n else "1 more workspace folder."
                    if n == 1 else f"{n} more workspace folders.")
        return super().changed_words(ui, kind)

    def status_extra(self, ui):
        return (f"Permission mode: {ui.mode_name()}. "
                + (f"{len(ui.settings['dirs'])} more workspace folders. "
                   if ui.settings.get("dirs") else ""))

    def working_extra(self, ui):
        plan = ui.backend.plan
        now = [n for n, (_step, status) in enumerate(plan) if status == "in_progress"]
        if not now:
            return ""
        return f" Its plan: step {now[0] + 1} of {len(plan)}, {plan[now[0]][0]}."

    def buttons_help(self, intro=""):
        """F1's lines for the buttons: the common ones, then each action."""
        n = self.name
        modes = "; ".join(line for _k, _s, line in self.modes)
        effort = "Reasoning effort, " if self.effort else ""
        lines = [
            "Send, and Stop.",
            "New conversation starts afresh. The one you leave is kept.",
            "Resume lists earlier conversations, from this window and from the terminal, to "
            "carry on with one.",
            "My messages lists what you sent before, to put one back in the message box.",
            f"Model, {effort}Permission mode and Folder show what is chosen, and change it. "
            f"The folder is where {n} works: the files it sees first, and where commands "
            f"run. Changing the folder starts a new conversation. The permission modes are: "
            f"{modes}.",
            f"Commands lists everything {n} can do here, each with its key, and after them "
            f"{n}'s own slash commands.",
            f"Copy last reply puts {n}'s last reply on the clipboard.",
            "Save conversation writes the conversation to a text file.",
            f"Read aloud chooses what is spoken: {n}'s replies, also each thing it does, or "
            "nothing.",
            "Suggest follow-ups switches the suggested follow-ups on or off."]
        if intro:
            lines.append(intro)
        for a in self.actions:
            where = "" if a.label else " It is in Commands."
            lines.append(f"{a.name}: {a.words}.{where}")
        lines.append(f"Sign in is there when {n} is not signed in yet.")
        return "\n".join(lines)


def save_private(path, data):
    """A settings file only its owner can read (it may hold a key)."""
    save_json(path, data, private=True)

#!/usr/bin/env python3
"""Does the real Codex still understand Sona's Codex Window?

    codex-real-test.py ROOT CODEX [SETTINGS]

ROOT is Sona's folder, CODEX a codex program, and SETTINGS Sona's settings
for it (/etc/codex/config.toml). Run by Nix as the check "codex-window",
without a network and without an account.

Codex moves to its newest version by itself (program-versions.json, the
daily version refresh), and its app server, the language the Codex Window
(sona-tools/sona-codex) speaks with it, still changes. The window's other
tests use a stand-in Codex, which never changes. So here the window's own
code starts the real one and asks it everything the window ever asks. What
needs an account may be refused; a question Codex does not know, or does
not understand, stops the new version. Then Codex answers a message and
asks to run a command, with a make-believe model on this computer."""

import http.server
import importlib.machinery
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT, CODEX = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
settings = ""
if len(sys.argv) > 3:
    with open(sys.argv[3], encoding="utf-8") as settings_file:
        settings = settings_file.read()
# Not in the system's folder for temporary files: Codex refuses to put its
# helpers there.
SCRATCH = tempfile.mkdtemp(prefix="codex-real-test-", dir=os.getcwd())
HOME = os.path.join(SCRATCH, "home")
BIN = os.path.join(SCRATCH, "bin")
WORK = os.path.join(SCRATCH, "work")
for folder in (os.path.join(HOME, ".codex"), BIN, WORK):
    os.makedirs(folder)
os.symlink(CODEX, os.path.join(BIN, "codex"))
for name in list(os.environ):
    if name.startswith(("CODEX_", "OPENAI_", "SONA_")):
        del os.environ[name]
os.environ.update(HOME=HOME, CODEX_HOME=os.path.join(HOME, ".codex"),
                  XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  PATH=BIN + os.pathsep + os.environ.get("PATH", ""))
sys.dont_write_bytecode = True

PROGRAM = os.path.join(ROOT, "sona-tools", "sona-codex")
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"), flush=True)
    if not ok:
        failures.append(what)


def not_understood(error):
    """Did Codex not know the question, or a word in it? (Any other error is
    an answer: "you are not signed in", "there is nothing to compact".)"""
    return error.get("code") in (-32700, -32601, -32602) or bool(re.search(
        r"^invalid request|unknown variant|unknown field|missing field|invalid type",
        str(error.get("message")), re.I))


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


version = subprocess.run(["codex", "--version"], stdin=subprocess.DEVNULL, capture_output=True,
                         text=True, timeout=120)
print(version.stdout.strip())
check("codex starts and says its version", version.returncode == 0
      and re.search(r"\d+\.\d+\.\d+", version.stdout), version.stderr[-500:])

# ----- the words both sides use -----
# Codex writes down its whole language. Every word of it in the window's
# program must still be there.
schema = os.path.join(SCRATCH, "schema")
made = subprocess.run(["codex", "app-server", "generate-json-schema", "--experimental", "--out", schema],
                      stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
if made.returncode:
    made = subprocess.run(["codex", "app-server", "generate-json-schema", "--out", schema],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
check("codex writes down its language", made.returncode == 0, made.stderr[-500:])


def words(name):
    """The methods in one of the schema's files."""
    with open(os.path.join(schema, name + ".json"), encoding="utf-8") as f:
        text = json.load(f)
    found = set()

    def walk(x):
        if isinstance(x, dict):
            method = (x.get("properties") or {}).get("method") if isinstance(x.get("properties"), dict) else None
            if isinstance(method, dict):
                found.update(method.get("enum") or ([method["const"]] if "const" in method else []))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(text)
    return found


with open(PROGRAM, encoding="utf-8") as f:
    source = f.read()
asked = set(re.findall(r"\.request\(\s*\"([A-Za-z/]+)\"", source))     # each is tried below
heard = set(re.findall(r"method (?:==|in) \(?\"([A-Za-z]+/[A-Za-z/]+)\"", source))
heard |= {w for group in re.findall(r"method in \(([^)]*)\)", source)
          for w in re.findall(r"\"([A-Za-z]+/[A-Za-z/]+)\"", group)}
check("this test finds the window's words", len(asked) > 15 and len(heard) > 12, f"{len(asked)}, {len(heard)}")
says = words("ServerNotification") | words("ServerRequest")
check("Codex still says everything the window listens for", not heard - says,
      ", ".join(sorted(heard - says)))
# The kinds of things Codex does while it works ("commandExecution").
kinds = set(re.findall(r"kind == \"([a-z]+[A-Z][A-Za-z]+)\"", source))
with open(os.path.join(schema, "ServerNotification.json"), encoding="utf-8") as f:
    text = f.read()
gone = sorted(k for k in kinds if f'"{k}"' not in text)
check("Codex still does every kind of thing the window has words for", len(kinds) > 8 and not gone,
      ", ".join(gone) or str(len(kinds)))

# ----- a make-believe model -----


class Model(http.server.BaseHTTPRequestHandler):
    """Answers as OpenAI's Responses API does. To "Say hello" it says so; to
    "Make a file" it first asks for a command that Codex may only run when
    the person allows it."""
    protocol_version = "HTTP/1.1"
    COMMAND = "touch made-by-codex"

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        talk = json.dumps(body.get("input"))
        tools = [t.get("name") for t in body.get("tools") or []]
        message = {"type": "message", "role": "assistant", "id": "msg-1", "content": [
            {"type": "output_text", "text": "Hello from the make-believe model."}]}
        if "Make a file" in talk and "function_call_output" not in talk:
            if "exec_command" in tools:
                call = "exec_command", {"cmd": self.COMMAND, "sandbox_permissions": "require_escalated",
                                        "justification": "To make the file."}
            else:
                call = "shell_command", {"command": self.COMMAND, "sandbox_permissions": "require_escalated",
                                         "justification": "To make the file."}
            message = {"type": "function_call", "call_id": "call-1", "name": call[0],
                       "arguments": json.dumps(call[1])}
        usage = {"input_tokens": 1, "input_tokens_details": None, "output_tokens": 1,
                 "output_tokens_details": None, "total_tokens": 2}
        events = [{"type": "response.created", "response": {"id": "r-1"}}]
        if message["type"] == "message":
            events += [{"type": "response.output_item.added", "item": {**message, "content": []}},
                       {"type": "response.output_text.delta", "item_id": "msg-1",
                        "delta": message["content"][0]["text"]}]
        events += [{"type": "response.output_item.done", "item": message},
                   {"type": "response.completed", "response": {"id": "r-1", "usage": usage}}]
        said = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(said)))
        self.end_headers()
        self.wfile.write(said)

    def do_GET(self):
        self.send_error(404)

    def log_message(self, *a):
        pass


model = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
threading.Thread(target=model.serve_forever, daemon=True).start()
with open(os.path.join(HOME, ".codex", "config.toml"), "w", encoding="utf-8") as f:
    f.write(f"""model = "make-believe"
model_provider = "here"
{settings}
[model_providers.here]
name = "This computer"
base_url = "http://127.0.0.1:{model.server_port}/v1"
wire_api = "responses"
""")
# A project of Git's, with a copy "on the internet" to compare with.
for command in (["init", "-q", "-b", "main"], ["config", "user.name", "Test"],
                ["config", "user.email", "test@localhost"], ["commit", "-q", "--allow-empty", "-m", "First"],
                ["init", "-q", "--bare", "../far.git"], ["remote", "add", "origin", "../far.git"],
                ["push", "-q", "-u", "origin", "main"]):
    subprocess.run(["git", *command], cwd=WORK, check=True, stdin=subprocess.DEVNULL)

# ----- a real talk -----
cx = load("sona_codex", PROGRAM)
inbox = queue.Queue()
told, everything = [], []


def on_message(server, kind, message):
    told.append((kind, message))
    everything.append((kind, message))


server = cx.AppServer(lambda function, *a: inbox.put((function, a)), on_message, lambda s, code: None)


def wait(done, seconds=60):
    """Runs what the app server posts, as the window's own loop does."""
    end = time.time() + seconds
    while not done():
        left = end - time.time()
        if left <= 0:
            return False
        try:
            function, a = inbox.get(timeout=min(left, 1))
        except queue.Empty:
            if not server.alive() and inbox.empty():
                return done()
            continue
        function(*a)
    return True


def ask(method, params, seconds=60):
    """(answer, error) of one request, or (None, why) when none came."""
    got = []
    server.request(method, params, lambda result, error: got.append((result, error)))
    if not wait(lambda: got, seconds):
        return None, {"message": "no answer. " + " ".join(list(server.errors)[-3:])}
    return got[0]


tried = set()


def understood(method, params, must=False, what=""):
    """Asks, and checks that Codex understood. must: it must also work."""
    tried.add(method)
    result, error = ask(method, params)
    ok = result is not None and (error is None or (not must and not not_understood(error)))
    check(f"{method}{what} " + ("works" if must else "is understood"), ok, json.dumps(error)[:600])
    return result or {}


wrong = server.start(WORK)
check("the app server starts", wrong is None, wrong)
check("it answers the window's greeting", wait(lambda: server.ready), " ".join(server.errors))

_, error = ask("sona/nonsense", {})
check("a question Codex does not know is told apart", error is not None and not_understood(error),
      json.dumps(error)[:300])
understood("account/read", {}, must=True)
models = understood("model/list", {}, must=True).get("data") or []
check("each model has a name and its reasoning efforts", models and all(
    isinstance(m.get("model"), str) and isinstance(m.get("displayName"), str)
    and all(isinstance(e.get("reasoningEffort"), str) for e in m["supportedReasoningEfforts"])
    for m in models) and any(m.get("isDefault") for m in models), json.dumps(models)[:400])
understood("account/rateLimits/read", None)
thread = None
for mode, (policy, sandbox) in cx.POLICY.items():
    result = understood("thread/start", {
        "cwd": WORK, "approvalPolicy": policy, "sandbox": sandbox, "serviceTier": "priority",
        "config": {"model_reasoning_effort": "low", "web_search": "disabled",
                   **({"sandbox_workspace_write.writable_roots": [HOME]}
                      if sandbox == "workspace-write" else {})}},
        must=True, what=f" ({mode})")
    thread = (result.get("thread") or {}).get("id") or thread
check("a conversation has a number", isinstance(thread, str), str(thread))

understood("skills/list", {"cwds": [WORK]}, must=True)
understood("mcpServerStatus/list", {"detail": "toolsAndAuthOnly", "threadId": thread}, must=True)
understood("thread/name/set", {"threadId": thread, "name": "A test"}, must=True)
del told[:]
understood("thread/shellCommand", {"threadId": thread, "command": "echo hello"})
wait(lambda: any(m.get("method") == "turn/completed" for _, m in told))
mine = [m["params"]["item"] for _, m in told if m.get("method") == "item/completed"]
check("a command the person runs is told apart from Codex's own", len(mine) == 1
      and mine[0].get("type") == "commandExecution" and mine[0].get("aggregatedOutput") == "hello\n"
      and cx.item_words(mine[0]) is None, json.dumps(mine)[:600])
policy, sandbox = cx.POLICY["auto"]


def turn(text):
    """One message to Codex, until it is done: what it said meanwhile."""
    del told[:]
    result = understood("turn/start", {
        "threadId": thread, "input": [{"type": "text", "text": text, "text_elements": []}],
        "approvalPolicy": policy, "sandboxPolicy": cx.SANDBOX[sandbox]}, must=True, what=f" ({text})")
    number = (result.get("turn") or {}).get("id") or "none"
    answered = set()

    def finished():
        return [m["params"]["turn"] for _, m in told if m.get("method") == "turn/completed"
                and m["params"]["turn"].get("id") == number]

    def done():
        for kind, m in list(told):
            if kind == "request" and m["id"] not in answered:
                answered.add(m["id"])
                server.respond(m["id"], {"decision": "accept"})
        return finished()
    ended = wait(done, 120)
    check(f"the turn is completed ({text})", ended and finished()[0].get("status") == "completed",
          json.dumps([m for _, m in told][-3:])[:1200])
    return number


def items(method):
    return [m["params"]["item"] for _, m in told if m.get("method") == method]


number = turn("Say hello")
replies = [i for i in items("item/completed") if i.get("type") == "agentMessage"]
check("Codex's reply comes as the window reads it", [r.get("text") for r in replies]
      == ["Hello from the make-believe model."], json.dumps(replies)[:400])
check("and piece by piece before that", any(
    m.get("method") == "item/agentMessage/delta" and m["params"].get("delta")
    and m["params"].get("itemId") for _, m in told))

made_file = turn("Make a file")
wishes = [m for kind, m in told if kind == "request"]
check("Codex asks before it runs a command", [m["method"] for m in wishes]
      == ["item/commandExecution/requestApproval"], json.dumps(wishes)[:600])
if wishes:
    head, details = cx.request_words(wishes[0]["method"], wishes[0]["params"])
    print("     It asks: " + head + " " + " | ".join(details.splitlines()))
    check("and the window can say what it wants", Model.COMMAND in details and "To make the file." in details,
          details)
check("allowed, it runs", os.path.exists(os.path.join(WORK, "made-by-codex")))
commands = [i for i in items("item/completed") if i.get("type") == "commandExecution"]
check("and the window hears that it worked", len(commands) == 1 and commands[0].get("status") == "completed"
      and commands[0].get("exitCode") == 0 and cx.item_words(commands[0]), json.dumps(commands)[:600])

understood("turn/steer", {"threadId": thread, "expectedTurnId": number,
                          "input": [{"type": "text", "text": "More", "text_elements": []}]})
understood("turn/interrupt", {"threadId": thread, "turnId": number})
for target in ({"type": "uncommittedChanges"}, {"type": "baseBranch", "branch": "main"},
               {"type": "commit", "sha": "HEAD", "title": None},
               {"type": "custom", "instructions": "Look at everything"}):
    understood("review/start", {"threadId": thread, "target": target}, what=f" ({target['type']})")
understood("gitDiffToRemote", {"cwd": WORK}, must=True)
understood("thread/compact/start", {"threadId": thread})
understood("thread/revert", {"threadId": thread, "beforeTurnId": made_file}, must=True)
kept = [t for t in understood("thread/list", {"limit": 150, "sortKey": "updated_at"}, must=True).get("data") or []
        if t.get("id") == thread]
check("the conversation is listed, by its name", len(kept) == 1 and kept[0].get("name") == "A test",
      json.dumps(kept)[:400])
whole = json.dumps(understood("thread/read", {"threadId": thread, "includeTurns": True}, must=True)
                   .get("thread", {}).get("turns"))
check("and can be read again, both sides of it", all(words in whole for words in (
    '"userMessage"', "Say hello", '"agentMessage"', "Hello from the make-believe model.")), whole[:600])
copy = understood("thread/fork", {"threadId": thread, "excludeTurns": True}, must=True).get("thread") or {}
check("a copy is a conversation of its own", copy.get("id") not in (None, thread), json.dumps(copy)[:300])
understood("thread/unsubscribe", {"threadId": thread}, must=True)
back = understood("thread/resume", {"threadId": thread, "excludeTurns": True, "cwd": WORK,
                                    "approvalPolicy": policy, "sandbox": sandbox}, must=True)
check("it can be carried on later", (back.get("thread") or {}).get("id") == thread, json.dumps(back)[:300])
understood("thread/archive", {"threadId": thread}, must=True)
understood("account/login/start", {"type": "chatgpt"})
understood("account/logout", None)
check("everything the window asks was tried here", not asked - tried, ", ".join(sorted(asked - tried)))
server.stop()
for words in dict.fromkeys(m["params"].get("message") or m["params"].get("summary") or ""
                           for _, m in everything if m.get("method") in (
                               "warning", "configWarning", "deprecationNotice", "guardianWarning")):
    print("     Codex warns: " + words)
# (That it can't find bubblewrap is right here: on a computer, sona.nix puts it there.)
bad = [m["params"].get("summary") or json.dumps(m["params"]) for _, m in everything
       if m.get("method") == "configWarning"]
bad = [words for words in bad if "bubblewrap" not in words]
check("Codex has nothing to say against Sona's settings", not bad, " ".join(bad)[:600])

# ----- what it is started with otherwise -----
if settings:
    listed = subprocess.run(["codex", "features", "list"], stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=120).stdout
    switches = re.findall(r"^(\w+) = false$", settings, re.M)
    check("Codex knows the switches Sona turns off, and they are off", switches and all(
        re.search(rf"^{name}\s.*\sfalse\s*$", listed, re.M) for name in switches),
        "\n".join(line for line in listed.splitlines() if line.split()[:1] and line.split()[0] in switches)
        or "not in its list: " + ", ".join(switches))
helped = subprocess.run(["codex", "exec", "--help"], stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, timeout=120).stdout
start = source[source.index("def suggestions_for"):]
options = set(re.findall(r"\"(--[a-z-]+)\"", start[:start.index("\ndef ", 10)]))
check("codex exec knows the window's options for follow-ups", options and all(o in helped for o in options),
      ", ".join(sorted(o for o in options if o not in helped)))
status = subprocess.run(["codex", "login", "status"], stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, timeout=120)
check("codex login status says that nobody is signed in", status.returncode != 0
      and "not logged in" in (status.stdout + status.stderr).lower(), status.stdout + status.stderr)

shutil.rmtree(SCRATCH, ignore_errors=True)
print()
if failures:
    print(f"{len(failures)} failed:")
    for what in failures:
        print("  " + what)
    sys.exit(1)
print("Codex and the Codex Window understand each other.")

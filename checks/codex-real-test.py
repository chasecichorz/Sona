#!/usr/bin/env python3
"""Does the real Codex still understand Sona's Codex Window and GPT Window?

    codex-real-test.py ROOT CODEX [SETTINGS [CODEX_ACP]]

ROOT is Sona's folder, CODEX the command codex of a Sona computer (Codex
Access, with the real Codex behind it), SETTINGS Sona's settings for it
(/etc/codex/config.toml), and CODEX_ACP the program that the GPT Window
talks with Codex by. Run by Nix as the check "codex-window", without a
network and without an account.

Codex moves to its newest version by itself (program-versions.json, the
daily version refresh), and its app server, the language the Codex Window
(sona-tools/sona-codex) speaks with it, still changes. The window's other
tests use a stand-in Codex, which never changes. So here the window's own
code starts the real one, and this asks it each question that is in the
window. What needs an account may be refused; a question Codex does not
know, or does not understand, stops the new version. Codex says nothing
about a field it does not know, so those are looked up in its own
description, and the permission mode must be the one in force. The settings
Sona and the windows give it are read once more in its strict way, which
stops at an unknown one. Then Codex answers a message and asks to run a
command, with a make-believe model on this computer; once more by way of
the GPT Window; and once more in a terminal, where Codex Access has the
screen reader say it. (That last part only with CODEX_TEST_TERMINAL set, as
in Nix's sandbox: without an answer from the screen reader, which is a
stand-in here, Codex Access would speak through the real spd-say.)"""

import ast
import http.server
import importlib.machinery
import importlib.util
import json
import os
import pty
import queue
import re
import shutil
import signal
import socket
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
IN_A_TERMINAL = "CODEX_TEST_TERMINAL" in os.environ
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


def finish():
    shutil.rmtree(SCRATCH, ignore_errors=True)
    print()
    if failures:
        print(f"{len(failures)} failed:")
        for what in failures:
            print("  " + what)
        sys.exit(1)
    print("Codex and Sona's windows for it understand each other.")
    sys.exit()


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
with open(os.path.join(ROOT, "program-versions.json"), encoding="utf-8") as f:
    newest = json.load(f)["codex"]["version"]
check("it is the version that Sona brings", version.stdout.split()[-1:] == [newest], f"{version.stdout}, not {newest}")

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


def described(name):
    """One of the files of that description."""
    with open(os.path.join(schema, name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def words(name):
    """The methods in one of the schema's files."""
    text = described(name)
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
# The fields of its questions. (With "approvalPolicy" misspelled, Codex went
# on in a permission mode of its own, and said nothing.)
language = described("ClientRequest")
shapes = {question["properties"]["method"]["enum"][0]: question["properties"].get("params") or {}
          for question in language["oneOf"]}


def fields_known(shape):
    while "$ref" in shape:
        shape = language["definitions"][shape["$ref"].split("/")[-1]]
    return set(shape.get("properties") or {}).union(
        *(fields_known(x) for key in ("allOf", "anyOf", "oneOf") for x in shape.get(key) or []))


program = ast.parse(source)


def fields_in(node, place):
    """The fields of a dict in the window's program: written out, or put
    into it by name (params["model"] = ...)."""
    if isinstance(node, ast.Dict):
        return set().union(*(fields_in(value, place) if key is None else {key.value}
                             for key, value in zip(node.keys, node.values)))
    found, name = set(), ast.unparse(node)
    if isinstance(node, (ast.Name, ast.Attribute)):
        for x in ast.walk(program if isinstance(node, ast.Attribute) else place):
            for target in x.targets if isinstance(x, ast.Assign) else []:
                if ast.unparse(target) == name and isinstance(x.value, ast.Dict):
                    found |= fields_in(x.value, place)
                elif isinstance(target, ast.Subscript) and ast.unparse(target.value) == name:
                    found.add(target.slice.value)
    return found


sent = {}
for place in ast.walk(program):
    for call in ast.walk(place) if isinstance(place, ast.FunctionDef) else []:
        if isinstance(call, ast.Call) and ast.unparse(call.func).endswith("server.request") and len(call.args) > 1:
            sent.setdefault(call.args[0].value, set()).update(fields_in(call.args[1], place))
check("this test finds the fields the window sends", set(sent) == asked
      and {"approvalPolicy", "sandbox", "model", "excludeTurns", "config"} <= sent["thread/resume"]
      and {"approvalPolicy", "sandboxPolicy", "effort", "input"} <= sent["turn/start"], str(sent))
unknown = [f"{field} in {method}" for method, fields in sorted(sent.items()) if method in shapes
           for field in sorted(fields - fields_known(shapes[method]))]
check("Codex still knows every field the window sends", not unknown, ", ".join(unknown))
# (An old question that Codex answers and does not describe: it is asked below.)
check("and describes the questions with them", set(sent) - set(shapes) <= {"gitDiffToRemote"},
      ", ".join(sorted(set(sent) - set(shapes))))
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
config = f"""model = "make-believe"
model_provider = "here"
{settings}
[model_providers.here]
name = "This computer"
base_url = "http://127.0.0.1:{model.server_port}/v1"
wire_api = "responses"
"""
with open(os.path.join(HOME, ".codex", "config.toml"), "w", encoding="utf-8") as f:
    f.write(config)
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


# How long to wait for something that Codex does. It writes its databases
# through to the disk, 45 times before its first answer: while an install disc
# was packed on the same computer, a minute was not enough. After one wait in
# vain the next ones are short, so a Codex that is really broken is soon told.
patience = 300


def in_vain():
    global patience
    patience = 30
    return False


def wait(done, alive=lambda: server.alive()):
    """Runs what the app server posts, as the window's own loop does."""
    end = time.time() + patience
    while not done():
        left = end - time.time()
        if left <= 0:
            return in_vain()
        try:
            function, a = inbox.get(timeout=min(left, 1))
        except queue.Empty:
            if not alive() and inbox.empty():
                return done()
            continue
        function(*a)
    return True


def ask(method, params):
    """(answer, error) of one request, or (None, why) when none came."""
    got = []
    server.request(method, params, lambda result, error: got.append((result, error)))
    if not wait(lambda: got):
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


# Codex Access, the command codex in a terminal, asks this before the greeting.
# It is refused, and so Codex Access knows that the server is there.
early = subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, cwd=WORK)
late = threading.Timer(patience, early.kill)
late.start()
early.stdin.write('{"id": "sona-ready", "method": "thread/loaded/list", "params": {}}\n')
early.stdin.flush()
answer = early.stdout.readline()
early.stdin.close()     # that ends it
early.wait()
late.cancel()
check("a question before the greeting is refused", '"sona-ready"' in answer and '"error"' in answer, answer[:300])

wrong = server.start(WORK)
check("the app server starts", wrong is None, wrong)
check("it answers the window's greeting", wait(lambda: server.ready), " ".join(server.errors))
if not server.ready:
    # (Every question below would wait for its answer.)
    server.stop()
    finish()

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


def in_force(answer, mode, how):
    """The permission mode that Codex says it is in must be the chosen one.
    (A new Codex may say more about it than the window's words.)"""
    policy, sandbox = cx.POLICY[mode]
    wanted = {"approvalPolicy": policy, "sandbox": cx.sandbox_policy(sandbox, {"dirs": [HOME]})}
    got = {name: answer.get(name) for name in wanted}
    same = {**got, "sandbox": {k: v for k, v in (got["sandbox"] or {}).items() if k in wanted["sandbox"]}}
    check(f"{how}, Codex is in the permission mode chosen ({mode})", same == wanted, f"{got}, not {wanted}")


thread = None
webs = [web for web, *_ in cx.WEB if web != "default"]
check("this test finds the window's choices for searching the web", 1 < len(webs) <= len(cx.POLICY), str(webs))
for number, (mode, (policy, sandbox)) in enumerate(cx.POLICY.items()):
    result = understood("thread/start", {
        "cwd": WORK, "approvalPolicy": policy, "sandbox": sandbox, "serviceTier": "priority",
        "config": {"model_reasoning_effort": "low", "web_search": webs[number % len(webs)],
                   **({"sandbox_workspace_write.writable_roots": [HOME]}
                      if sandbox == "workspace-write" else {})}},
        must=True, what=f" ({mode})")
    in_force(result, mode, "from the start")
    thread = (result.get("thread") or {}).get("id") or thread
check("a conversation has a number", isinstance(thread, str), str(thread))
check("and thinks as long as was chosen", result.get("reasoningEffort") == "low", str(result.get("reasoningEffort")))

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


def turn(text, mode="auto"):
    """One message to Codex, until it is done: what it said meanwhile."""
    del told[:]
    policy, sandbox = cx.POLICY[mode]
    result = understood("turn/start", {
        "threadId": thread, "input": [{"type": "text", "text": text, "text_elements": []}],
        "approvalPolicy": policy, "sandboxPolicy": cx.sandbox_policy(sandbox, {"dirs": [HOME]})},
        must=True, what=f" ({text}, {mode})")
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
    ended = wait(done)
    check(f"the turn is completed ({text})", ended and finished()[0].get("status") == "completed",
          json.dumps([m for _, m in told][-3:])[:1200])
    return number


def items(method):
    return [m["params"]["item"] for _, m in told if m.get("method") == method]


for mode in cx.POLICY:
    number = turn("Say hello", mode)
    in_force(understood("thread/resume", {"threadId": thread, "excludeTurns": True}, must=True, what=f" ({mode})"),
             mode, "with a message")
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
policy, sandbox = cx.POLICY["read-only"]
back = understood("thread/resume", {"threadId": thread, "excludeTurns": True, "cwd": WORK,
                                    "approvalPolicy": policy, "sandbox": sandbox}, must=True)
check("it can be carried on later", (back.get("thread") or {}).get("id") == thread, json.dumps(back)[:300])
in_force(back, "read-only", "carried on")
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
def strictly(*more):
    """Codex answers a message, and would stop at a setting it doesn't know."""
    return subprocess.run(["codex", "exec", "--strict-config", "--ephemeral", "--skip-git-repo-check",
                           *(word for setting in more for word in ("-c", setting)), "Say hello"], cwd=WORK,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)


# What the two windows hand to Codex, in its questions and when they start it.
values = {"notify": "[]", "model_reasoning_effort": '"low"', "web_search": '"disabled"',
          "sandbox_workspace_write.writable_roots": json.dumps([HOME])}
with open(os.path.join(ROOT, "sona-tools", "sona-gpt"), encoding="utf-8") as f:
    both = source + f.read()
handed = set(re.findall(r"\"-c\", [\"']([\w.]+)=", both)) | set(re.findall(r"\bconfig\[\"([\w.]+)\"\] =", both))
check("this test knows every setting the windows hand to Codex", handed == set(values), str(sorted(handed)))
ran = strictly("sona_nonsense=1")
check("a setting Codex does not know is told apart", ran.returncode != 0 and "sona_nonsense" in ran.stderr,
      ran.stderr[-600:])
ran = strictly(*(f"{name}={value}" for name, value in values.items()))
check("Codex knows these" + (", and each of Sona's own settings for it" if settings else ""),
      ran.returncode == 0 and "Hello from the make-believe model." in ran.stdout, ran.stderr[-600:])
if settings:
    listed = subprocess.run(["codex", "features", "list"], stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=120).stdout
    switches = re.findall(r"^(\w+) = false$", settings.partition("[features]")[2].partition("\n[")[0], re.M)
    check("the parts of Codex that Sona turns off are off", switches and all(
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


# ----- the GPT Window -----
# It talks with Codex by way of codex-acp, which brings an older Codex of
# its own. The window must have it use this one, and the two must get along.
class Window:
    """The window, as far as the part that talks with Codex sees it. It
    writes down what it is told, and allows what it is asked."""

    class Gtk:
        class ResponseType:
            NONE = -1

    def __init__(self, agent):
        self.agent, self.folder, self.settings = agent, WORK, agent_window.load_settings(agent)
        self.models, self.session, self.busy, self.last_prompt = list(agent.models), None, False, ""
        self.mode_now, self.told = self.settings["mode"], []
        self.backend = agent.backend(self)

    def post(self, function, *a):
        inbox.put((function, a))

    def request(self, message):
        self.backend.handle_request(message)

    def session_started(self, number):
        self.session = number

    def permission_dialog(self, _number, head, details, *_):
        self.told.append(("asks", f"{head} {details}"))
        return 1

    def __getattr__(self, name):
        return lambda *a, **_: self.told.append((name, *a))

    def heard(self, kind):
        return [t[1:] for t in self.told if t[0] == kind]


if len(sys.argv) > 4:
    calls = os.path.join(SCRATCH, "calls")
    os.remove(os.path.join(BIN, "codex"))
    with open(os.path.join(BIN, "codex"), "w", encoding="utf-8") as f:
        f.write(f"#!/bin/sh\necho \"$1\" >> '{calls}'\nexec '{CODEX}' \"$@\"\n")
    os.chmod(os.path.join(BIN, "codex"), 0o755)
    os.symlink(os.path.abspath(sys.argv[4]), os.path.join(BIN, "codex-acp"))
    gpt = load("sona_gpt", os.path.join(ROOT, "sona-tools", "sona-gpt"))
    from sonaagent import window as agent_window
    w = Window(gpt.GPT)

    def wait_for(done):
        return wait(done, lambda: w.backend.running() or not w.session)

    wrong = w.backend.start(WORK)
    check("GPT Window: codex-acp opens a conversation", wrong is None and wait_for(lambda: w.session),
          f"{wrong} {w.told[-5:]} {list(w.backend.server.errors)[-3:] if w.backend.server else ''}")
    called = ""
    if os.path.exists(calls):
        with open(calls, encoding="utf-8") as f:
            called = f.read()
    check("GPT Window: it uses the Codex that is on the computer", "app-server" in called, called or "never called")
    for text in ("Say hello", "Make a file"):
        if os.path.exists(os.path.join(WORK, "made-by-codex")):
            os.remove(os.path.join(WORK, "made-by-codex"))
        del w.told[:]
        w.busy = True
        w.backend.send(text)
        done = wait_for(lambda: w.heard("turn_done"))
        check(f"GPT Window: the turn is completed ({text})", done and w.heard("turn_done") == [()], str(w.told[-6:]))
        # (Before it, codex-acp warns that it does not know the model.)
        said = "".join(r[0] for r in w.heard("finish_reply"))
        check(f"GPT Window: the reply is read ({text})", said.endswith("Hello from the make-believe model."), said)
    asks = w.heard("asks")
    check("GPT Window: the person is asked before the command runs", len(asks) == 1 and Model.COMMAND in asks[0][0],
          str(asks))
    print("     It asks: " + " | ".join(" ".join(a).replace("\n", " | ") for a in asks))
    check("GPT Window: allowed, it runs", os.path.exists(os.path.join(WORK, "made-by-codex")))
    w.backend.server.stop()

# ----- in a terminal -----
if not IN_A_TERMINAL:
    print("     Codex in a terminal was not tried (CODEX_TEST_TERMINAL).")
else:
    if os.path.exists(os.path.join(WORK, "made-by-codex")):
        os.remove(os.path.join(WORK, "made-by-codex"))
    # A home of its own, so that nothing from above is there. Codex asks for
    # each new folder whether it may be trusted.
    own = os.path.join(HOME, "terminal")
    os.makedirs(own)
    with open(os.path.join(own, "config.toml"), "w", encoding="utf-8") as f:
        f.write(f"{config}[projects.{json.dumps(WORK)}]\ntrust_level = \"trusted\"\n")
    # The screen reader's stand-in, which hears what Codex Access says.
    run = tempfile.mkdtemp(prefix="codex-run-")
    spoken, heard_to, reader = [], 0, socket.socket(socket.AF_UNIX)
    reader.bind(os.path.join(run, "sona-agent-speech.sock"))
    reader.listen()

    def listen():
        while True:
            caller, _ = reader.accept()
            with caller, caller.makefile(encoding="utf-8") as said:
                spoken.append(json.loads(said.readline())["text"])
                caller.sendall(b"ok\n")

    threading.Thread(target=listen, daemon=True).start()
    ours, theirs = pty.openpty()
    codex = subprocess.Popen(
        [CODEX, "Say hello"], stdin=theirs, stdout=theirs, stderr=theirs, cwd=WORK, start_new_session=True,
        env={**{k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")},
             "CODEX_HOME": own, "XDG_RUNTIME_DIR": run, "TERM": "xterm-256color", "SONA_CODEX_OVERLAY": "0"})
    os.close(theirs)
    screen = [b""]

    def show():
        """Reads what Codex writes, and answers what it asks a terminal."""
        while True:
            try:
                part = os.read(ours, 65536)
            except OSError:
                return
            screen[0] = (screen[0] + part)[-20000:]
            for question, answer in ((b"\x1b[6n", b"\x1b[1;1R"), (b"\x1b[c", b"\x1b[?62c"), (b"\x1b[?u", b"\x1b[?0u")):
                os.write(ours, answer * part.count(question))

    threading.Thread(target=show, daemon=True).start()

    def hears(words, *keys):
        """Types the keys, a few times if need be, until that is said, after
        what was heard before."""
        global heard_to
        for tries_left in range(3 if keys else 0, -1, -1):
            for key in keys:
                os.write(ours, key)
                time.sleep(1)       # Codex takes fast keys for a paste
            end = time.time() + (15 if tries_left else patience)
            while time.time() < end:
                for number in range(heard_to, len(spoken)):
                    if words in spoken[number]:
                        heard_to = number + 1
                        return True
                time.sleep(0.05)
        return in_vain()

    def last_seen():
        text = re.sub(rb"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b.", b" ", screen[0])
        return f"{spoken}; on the screen: {' '.join(text.decode('utf-8', 'replace').split())[-900:]}"

    check("Terminal: Codex's reply is spoken", hears("Hello from the make-believe model."), last_seen())
    check("Terminal: Shift+3 speaks more", hears("Speak all", b"#"), last_seen())
    check("Terminal: what Codex wants to run is spoken", hears("Codex needs your input. To make the file. Command.",
                                                               b"Make a file", b"\r"), last_seen())
    check("Terminal: Shift+1 says the keys to answer with", hears("Press Y for yes.", b"!"), last_seen())
    check("Terminal: and it has not run yet", not os.path.exists(os.path.join(WORK, "made-by-codex")))
    check("Terminal: allowed, it runs", hears("Response sent", b"y") and hears("Hello from the make-believe model.")
          and os.path.exists(os.path.join(WORK, "made-by-codex")), last_seen())
    os.killpg(codex.pid, signal.SIGTERM)
    try:
        codex.wait(10)
    except subprocess.TimeoutExpired:
        os.killpg(codex.pid, signal.SIGKILL)
    shutil.rmtree(run, ignore_errors=True)

finish()

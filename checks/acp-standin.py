#!/usr/bin/env python3
"""A stand-in for the agents behind the Gemini, GPT and Grok Windows
(sona-tools/sona-gemini, sona-gpt, sona-grok), for testing them without an
account, a network or a real model. What it is depends on the name it is
started by:

    gemini --acp          Google's Gemini CLI 0.47 as an ACP server
    gemini -p PROMPT ...  print mode: suggested follow-ups
    gemini mcp add|remove|enable|disable, gemini extensions ...
    codex-acp             OpenAI's Codex for ACP (codex-acp 2.9)
    codex login status|logout, codex mcp list --json|add|remove|get,
    codex exec ... --output-last-message FILE -
    opencode acp          OpenCode 2.3 as an ACP server, with xAI's models
                          when XAI_API_KEY is set

The ACP shapes (initialize, session/new and the rest) are copied from real
runs of those versions, and so is what goes wrong in them: Gemini CLI
0.47's session/load starts the conversation's record afresh before it
reads it, so the conversation is lost and it answers "No previous sessions
found for this project."; codex-acp refuses to open a conversation while
it is closing it; OpenCode with no xAI key has "No models are available."

What it does in a conversation depends on words in the message:
    RUNCMD COMMAND      asks to run COMMAND (it is never run: "ran" is logged)
    WRITEFILE PATH      asks to write PATH (it is never written)
    PLAN                sends a plan
    SLOW                works until it is stopped (session/cancel)
anything else is answered "Hello from the stand-in. You said: ...".
Whether it asks first follows the permission mode, as the real one does.

Everything it is asked and told is written to $STANDIN_LOG, a line of JSON
each. What lasts between runs (sign-ins, conversations, tool servers) is
kept in $STANDIN_STATE. As the real Gemini CLI does, it also writes its
conversations under ~/.gemini (in the test's scratch home). It reads and
writes no other file, and runs nothing."""

import json
import os
import sys
import threading
import time
import uuid

LOG = os.environ.get("STANDIN_LOG", "/dev/null")
STATE = os.environ.get("STANDIN_STATE", "")
# The name it was started by: runpy puts this file's own name in
# sys.argv[0], so the test's launcher hands it over as STANDIN_AS.
NAME = globals().get("STANDIN_AS") or os.path.basename(sys.argv[0])
args = sys.argv[1:]
lock = threading.Lock()
HOME = os.path.expanduser("~")


def log(kind, **more):
    line = (json.dumps({"what": kind, "who": NAME, "pid": os.getpid(), **more}) + "\n").encode()
    with lock:
        fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)


def state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def keep(data):
    if STATE:
        with open(STATE + ".tmp", "w") as f:
            json.dump(data, f)
        os.replace(STATE + ".tmp", STATE)


def change(function):
    with lock:
        data = state()
        function(data)
        keep(data)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())


# ---------- the programs' other commands ----------

def gemini_settings_path():
    return os.path.join(HOME, ".gemini", "settings.json")


def gemini_settings():
    try:
        with open(gemini_settings_path()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_gemini_settings(data):
    os.makedirs(os.path.dirname(gemini_settings_path()), exist_ok=True)
    with open(gemini_settings_path(), "w") as f:
        json.dump(data, f, indent=2)


def gemini_command():
    """gemini's commands other than --acp."""
    log("command", args=args)
    if "-p" in args:
        # Print mode, as the window uses it for follow-ups. Like the real
        # one, it leaves a record of the run in the folder it ran in.
        cwd, session = os.getcwd(), str(uuid.uuid4())
        record_start(cwd, session)
        record_message(cwd, session, "user", args[args.index("-p") + 1])
        answer = "Write the tests for it\nExplain the plan in more detail\nShow me the changes"
        record_message(cwd, session, "gemini", answer)
        print(answer)
        return 0
    if args[:2] == ["mcp", "add"]:
        rest = args[2:]
        scope, kind, headers = "project", "stdio", []
        while rest and rest[0].startswith("-"):
            flag = rest.pop(0)
            value = rest.pop(0)
            if flag in ("-s", "--scope"):
                scope = value
            elif flag in ("-t", "--transport", "--type"):
                kind = value
            elif flag in ("-H", "--header"):
                headers.append(value)
        name, where, extra = rest[0], rest[1], rest[2:]
        data = gemini_settings()
        servers = data.setdefault("mcpServers", {})
        servers[name] = ({"httpUrl": where} if kind == "http" else
                         {"command": where, "args": extra})
        save_gemini_settings(data)
        print(f'MCP server "{name}" added to {scope} settings. ({kind})')
        return 0
    if args[:2] == ["mcp", "remove"]:
        name = args[-1]
        data = gemini_settings()
        if name in data.get("mcpServers", {}):
            data["mcpServers"].pop(name)
            save_gemini_settings(data)
            print(f'Server "{name}" removed.')
            return 0
        print(f'Server "{name}" not found.')
        return 1
    if args[:1] in (["mcp"], ["extensions"]):
        print("Done.")
        return 0
    return 2


def codex_command():
    """codex's commands the GPT Window uses."""
    log("command", args=args)
    signed_in = bool(state().get("codex-signed-in") or os.environ.get("OPENAI_API_KEY"))
    if args[:2] == ["login", "status"]:
        if signed_in:
            print("Logged in using an API key - sk-test...1234")
            return 0
        print("Not logged in", file=sys.stderr)
        return 1
    if args[:1] == ["logout"]:
        change(lambda d: d.pop("codex-signed-in", None))
        print("Successfully logged out")
        return 0
    if args[:3] == ["mcp", "list", "--json"]:
        servers = state().get("codex-mcp", {})
        print(json.dumps([{"name": n, "enabled": True, "transport": s}
                          for n, s in sorted(servers.items())], indent=2))
        print("WARNING: a warning written after the list, as Codex does", file=sys.stderr)
        return 0
    if args[:2] == ["mcp", "add"]:
        name = args[2]
        if "--url" in args:
            spec = {"type": "streamable_http", "url": args[args.index("--url") + 1]}
        else:
            words = args[args.index("--") + 1:]
            spec = {"type": "stdio", "command": words[0], "args": words[1:]}
        change(lambda d: d.setdefault("codex-mcp", {}).__setitem__(name, spec))
        print(f"Added global MCP server '{name}'.")
        return 0
    if args[:2] == ["mcp", "remove"]:
        change(lambda d: d.setdefault("codex-mcp", {}).pop(args[2], None))
        print(f"Removed global MCP server '{args[2]}'.")
        return 0
    if args[:2] == ["mcp", "get"]:
        print(json.dumps(state().get("codex-mcp", {}).get(args[2], {})))
        return 0
    if args[:1] == ["exec"]:
        sys.stdin.read()
        path = args[args.index("--output-last-message") + 1]
        with open(path, "w") as f:
            f.write("Write the tests for it\nExplain the plan in more detail\n"
                    "Show me the changes\n")
        return 0
    return 2


# ---------- Gemini CLI's own record of its conversations ----------

def project_short(cwd):
    path = os.path.join(HOME, ".gemini", "projects.json")
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"projects": {}}
    projects = data.setdefault("projects", {})
    if cwd not in projects:
        base = os.path.basename(cwd.rstrip("/")) or "root"
        short, n = base, 1
        while short in projects.values():
            n += 1
            short = f"{base}-{n}"
        projects[cwd] = short
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
    return projects[cwd]


def record_path(cwd, session):
    chats = os.path.join(HOME, ".gemini", "tmp", project_short(cwd), "chats")
    os.makedirs(chats, exist_ok=True)
    for name in os.listdir(chats):
        if name.endswith(f"-{session[:8]}.jsonl"):
            return os.path.join(chats, name)
    stamp = time.strftime("%Y-%m-%dT%H-%M", time.gmtime())
    return os.path.join(chats, f"session-{stamp}-{session[:8]}.jsonl")


def record(path, *records):
    with open(path, "a") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def record_start(cwd, session):
    """What Gemini CLI writes when it sets a conversation up: its details,
    and its own first message. Done for a new one, and (its mistake) for
    one being loaded too: the "$set" of messages starts them afresh."""
    path = record_path(cwd, session)
    setup = {"id": uuid.uuid4().hex, "timestamp": now_iso(), "type": "user",
             "content": [{"text": "<session_context>\nThis is the Gemini CLI.\n</session_context>"}]}
    record(path, {"sessionId": session, "projectHash": "0" * 64, "startTime": now_iso(),
                  "lastUpdated": now_iso(), "kind": "main"},
           {"$set": {"messages": [setup], "lastUpdated": now_iso()}})
    return path


def record_message(cwd, session, kind, text):
    record(record_path(cwd, session),
           {"id": uuid.uuid4().hex, "timestamp": now_iso(), "type": kind,
            "content": [{"text": text}] if kind == "user" else text},
           {"$set": {"lastUpdated": now_iso()}})


def record_said(cwd, session):
    """[(who, text)] from the record, as Gemini CLI reads it."""
    messages = {}
    try:
        with open(record_path(cwd, session)) as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    for line in lines:
        r = json.loads(line)
        if isinstance(r.get("$set"), dict) and isinstance(r["$set"].get("messages"), list):
            messages = {m["id"]: m for m in r["$set"]["messages"]}
        elif "id" in r and "type" in r:
            messages[r["id"]] = r
    out = []
    for m in messages.values():
        c = m.get("content")
        text = "".join(p.get("text", "") for p in c) if isinstance(c, list) else str(c)
        if m["type"] == "user" and not text.startswith(("<session_context>", "/")):
            out.append(("you", text))
        elif m["type"] == "gemini":
            out.append(("agent", text))
    return out


# ---------- the ACP server ----------

out_lock = threading.Lock()
answers = {}            # our requests to the window: number -> [event, result]
counter = [0]
sessions = {}           # this process's open conversations
cancelled = set()
trusted_at_start = None


def out(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def call(method, params):
    """A request to the window, and its answer."""
    counter[0] += 1
    number = counter[0]
    event = threading.Event()
    answers[number] = [event, None]
    out({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
    event.wait(120)
    return answers.pop(number)[1] or {}


def update(session, what, **fields):
    out({"jsonrpc": "2.0", "method": "session/update",
         "params": {"sessionId": session, "update": {"sessionUpdate": what, **fields}}})


def say(session, text):
    for piece in (text[:len(text) // 2], text[len(text) // 2:]):
        update(session, "agent_message_chunk", content={"type": "text", "text": piece})


def signed_in():
    s = state()
    if NAME == "gemini":
        settings = gemini_settings()
        kind = ((settings.get("security") or {}).get("auth") or {}).get("selectedType")
        if kind == "oauth-personal":
            return os.path.exists(os.path.join(HOME, ".gemini", "oauth_creds.json"))
        return bool(os.environ.get("GEMINI_API_KEY") or s.get("gemini-key"))
    if NAME == "codex-acp":
        return bool(os.environ.get("OPENAI_API_KEY") or s.get("codex-signed-in"))
    return bool(os.environ.get("XAI_API_KEY"))


def opencode_config():
    try:
        return json.loads(os.environ.get("OPENCODE_CONFIG_CONTENT") or "{}")
    except ValueError:
        return {}


def config_options(session):
    s = sessions[session]
    if NAME == "codex-acp":
        return [
            {"id": "model", "name": "Model", "category": "model", "type": "select",
             "currentValue": s["model"], "options": [
                 {"value": "gpt-6.2-sol", "name": "6.2 Sol",
                  "description": "Fast, go-to model for coding and everyday work."},
                 {"value": "gpt-6.2-astra", "name": "6.2 Astra",
                  "description": "Our most capable model for complex coding and professional work."}]},
            {"id": "reasoning_effort", "name": "Reasoning effort", "category": "thought_level",
             "type": "select", "currentValue": s["effort"], "options": [
                 {"value": v, "name": v.capitalize()} for v in ("low", "medium", "high", "xhigh")]},
            {"id": "fast-mode", "name": "Fast mode", "category": "speed", "type": "select",
             "currentValue": s["fast"], "options": [{"value": "off", "name": "Off"},
                                                    {"value": "on", "name": "On"}]},
            {"id": "mode", "name": "Mode", "category": "mode", "type": "select",
             "currentValue": s["mode"], "options": [
                 {"value": v, "name": v} for v in ("read-only", "workspace-write", "agent",
                                                    "agent-full-access")]}]
    models = [{"value": "xai/grok-4.20-0309-non-reasoning", "name": "xai/Grok 4.20 (Non-Reasoning)"},
              {"value": "xai/grok-4.7", "name": "xai/Grok 4.7"}]
    if opencode_config().get("enabled_providers") != ["xai"]:
        models.insert(0, {"value": "opencode/big-pickle", "name": "opencode/Big Pickle"})
    return [
        {"id": "model", "name": "Model", "category": "model", "type": "select",
         "currentValue": s["model"], "options": models},
        {"id": "effort", "name": "Effort", "category": "thought_level", "type": "select",
         "currentValue": s["effort"], "options": [
             {"value": "low", "name": "Low"}, {"value": "high", "name": "High"},
             {"value": "default", "name": "Default"}]},
        {"id": "mode", "name": "Session Mode", "category": "mode", "type": "select",
         "currentValue": s["mode"], "options": [
             {"value": "build", "name": "Build"}, {"value": "plan", "name": "Plan"}]}]


def session_answer(session):
    s = sessions[session]
    if NAME == "gemini":
        return {"modes": {"availableModes": [
                    {"id": "default", "name": "Default", "description": "Prompts for approval"},
                    {"id": "autoEdit", "name": "Auto Edit", "description": "Auto-approves edit tools"},
                    {"id": "yolo", "name": "YOLO", "description": "Auto-approves all tools"},
                    {"id": "plan", "name": "Plan", "description": "Read-only mode"}],
                    "currentModeId": s["mode"]},
                "models": {"availableModels": [
                    {"modelId": "auto", "name": "Auto", "description": "Let Gemini CLI decide"},
                    {"modelId": "gemini-2.5-pro", "name": "gemini-2.5-pro"},
                    {"modelId": "gemini-3.5-flash", "name": "gemini-3.5-flash"}],
                    "currentModelId": s["model"]}}
    if NAME == "codex-acp":
        return {"models": {"availableModels": [
                    {"modelId": "gpt-6.2-sol[low]", "name": "6.2 Sol (low)"}],
                    "currentModelId": "gpt-6.2-sol[low]"},
                "modes": {"availableModes": [{"id": m, "name": m} for m in (
                    "read-only", "workspace-write", "agent", "agent-full-access")],
                    "currentModeId": s["mode"]},
                "configOptions": config_options(session)}
    return {"configOptions": config_options(session)}


def commands(session):
    names = {"gemini": [("compress", "Compresses the context"), ("memory", "Manage memory"),
                        ("init", "Analyzes the project")],
             "codex-acp": [("compact", "Summarize the conversation"), ("review", "Review changes"),
                           ("init", "Create an AGENTS.md")],
             "opencode": [("init", "guided AGENTS.md setup"), ("review", "review changes"),
                          ("compact", "Compact the session")]}[NAME]
    update(session, "available_commands_update",
           availableCommands=[{"name": n, "description": d} for n, d in names])


def opened(session, cwd, mode=None, said=None):
    sessions[session] = {"cwd": cwd, "mode": mode or {"gemini": "default", "codex-acp": "agent",
                                                      "opencode": "build"}[NAME],
                         "model": {"gemini": "auto", "codex-acp": "gpt-6.2-sol",
                                   "opencode": "xai/grok-4.7"}[NAME],
                         "effort": {"codex-acp": "low"}.get(NAME, "default"), "fast": "off"}
    threading.Timer(0.05, commands, args=(session,)).start()


def keep_conversation(session, who, text):
    s = sessions[session]
    if NAME == "gemini":
        record_message(s["cwd"], session, "user" if who == "you" else "gemini", text)
        return

    def put(d):
        c = d.setdefault("conversations", {}).setdefault(
            session, {"cwd": s["cwd"], "said": [], "title": ""})
        c["said"].append([who, text])
        if who == "you" and not c["title"]:
            c["title"] = text[:60]
        c["updated"] = now_iso()
    change(put)


def must_ask(session, kind):
    """Whether the real one asks before this kind of tool, in this mode."""
    s = sessions[session]
    if NAME == "gemini":
        return not (s["mode"] == "yolo" or (s["mode"] == "autoEdit" and kind == "edit"))
    if NAME == "codex-acp":
        return s["mode"] != "agent-full-access"
    permission = opencode_config().get("permission", "ask")
    if permission == "allow":
        return False
    if isinstance(permission, dict):
        return permission.get("edit" if kind == "edit" else "bash", "ask") == "ask"
    return True


def turn(number, session, prompt):
    text = "".join(b.get("text", "") for b in prompt if isinstance(b, dict))
    log("prompt", session=session, text=text)
    mine = text.split("\n\n[Sona's Gemini Window", 1)[0]

    def done(stop="end_turn"):
        out({"jsonrpc": "2.0", "id": number, "result": {"stopReason": stop}})

    keep_conversation(session, "you", text)
    if "SLOW" in mine:
        for _ in range(100):
            if session in cancelled:
                cancelled.discard(session)
                done("cancelled")
                return
            time.sleep(0.1)
    if "PLAN" in mine:
        update(session, "plan", entries=[
            {"content": "Read the code", "status": "completed", "priority": "high"},
            {"content": "Change it", "status": "in_progress", "priority": "high"}])
    for word, kind in (("RUNCMD ", "execute"), ("WRITEFILE ", "edit")):
        if word in mine:
            what = mine.split(word, 1)[1].strip().split("\n")[0]
            tool = f"call_{uuid.uuid4().hex[:8]}"
            if kind == "execute":
                fields = {"title": what, "kind": "execute",
                          "rawInput": {"command": what, "description": "Runs " + what}}
            else:
                fields = {"title": f"Writing to {os.path.basename(what)}", "kind": "edit",
                          "locations": [{"path": what}],
                          "content": [{"type": "diff", "path": what, "oldText": None,
                                       "newText": "written by the stand-in\n"}]}
            update(session, "tool_call", toolCallId=tool, status="pending", **fields)
            allowed = True
            if must_ask(session, kind):
                answer = call("session/request_permission", {
                    "sessionId": session, "toolCall": {"toolCallId": tool, **fields},
                    "options": [{"optionId": "proceed_always", "name": "Allow for this session",
                                 "kind": "allow_always"},
                                {"optionId": "proceed_once", "name": "Allow", "kind": "allow_once"},
                                {"optionId": "cancel", "name": "Reject", "kind": "reject_once"}]})
                outcome = answer.get("outcome") or {}
                allowed = outcome.get("outcome") == "selected" and \
                    outcome.get("optionId") in ("proceed_always", "proceed_once")
            log("ran" if allowed else "refused", command=what, tool=kind)
            update(session, "tool_call_update", toolCallId=tool,
                   status="completed" if allowed else "failed",
                   content=[{"type": "content", "content": {
                       "type": "text", "text": "done" if allowed else "refused"}}])
            reply = f"Done: {'ran' if allowed else 'was refused'} {what}"
            keep_conversation(session, "agent", reply)
            say(session, reply)
            done()
            return
    reply = "Hello from the stand-in. You said: " + mine.strip()[:200]
    keep_conversation(session, "agent", reply)
    say(session, reply)
    update(session, "usage_update", used=1500, size=100000,
           **({"cost": {"amount": 0.02, "currency": "USD"}} if NAME == "opencode" else {}))
    done()


def handle(m):
    method = m.get("method")
    params = m.get("params") if isinstance(m.get("params"), dict) else {}
    number = m.get("id")
    if method is None:          # an answer to our request
        if number in answers:
            answers[number][1] = m.get("result")
            answers[number][0].set()
        return
    log("asked", method=method, params=params)
    if method == "session/cancel":
        cancelled.add(params.get("sessionId"))
        return

    def reply(result):
        out({"jsonrpc": "2.0", "id": number, "result": result})

    def error(code, message, details=None):
        e = {"code": code, "message": message}
        if details:
            e["data"] = {"details": details}
        out({"jsonrpc": "2.0", "id": number, "error": e})

    if method == "initialize":
        caps = {"loadSession": True, "promptCapabilities": {"image": True, "embeddedContext": True}}
        if NAME == "gemini":
            methods = [{"id": "oauth-personal", "name": "Log in with Google"},
                       {"id": "gemini-api-key", "name": "Gemini API key"},
                       {"id": "vertex-ai", "name": "Vertex AI"},
                       {"id": "gateway", "name": "AI API Gateway"}]
        elif NAME == "codex-acp":
            caps["sessionCapabilities"] = {"resume": {}, "list": {}, "close": {}, "delete": {},
                                           "fork": {}, "additionalDirectories": {}}
            methods = [{"id": "api-key", "name": "API Key"}, {"id": "chat-gpt", "name": "ChatGPT"}]
            client = params.get("clientCapabilities") or {}
            if "url" in (client.get("elicitation") or {}):
                methods.append({"id": "chat-gpt-device-code", "name": "ChatGPT (device code)"})
        else:
            caps["sessionCapabilities"] = {"additionalDirectories": {}, "close": {}, "delete": {},
                                           "fork": {}, "list": {}, "resume": {}}
            methods = [{"id": "opencode-login", "name": "Login with opencode"}]
        reply({"protocolVersion": 1, "agentCapabilities": caps, "authMethods": methods})
    elif method == "authenticate":
        method_id = params.get("methodId")
        meta = params.get("_meta") or {}
        if NAME == "gemini" and method_id == "gemini-api-key":
            key = meta.get("api-key")
            change(lambda d: d.__setitem__("gemini-key", key))
            settings = gemini_settings()
            settings.setdefault("security", {}).setdefault("auth", {})["selectedType"] = method_id
            save_gemini_settings(settings)
            reply({})
        elif NAME == "codex-acp" and method_id == "api-key":
            key = (meta.get("api-key") or {}).get("apiKey") or os.environ.get("OPENAI_API_KEY")
            if not key:
                error(-32603, "Internal error: CODEX_API_KEY or OPENAI_API_KEY is not set")
                return
            change(lambda d: d.__setitem__("codex-signed-in", True))
            reply({})
        elif NAME == "codex-acp" and method_id == "chat-gpt-device-code":
            def device():
                got = call("elicitation/create", {
                    "mode": "url", "url": "https://auth.openai.com/codex/device",
                    "message": "Enter the code ABCD-1234 on that page."})
                if got.get("action") == "accept":
                    change(lambda d: d.__setitem__("codex-signed-in", True))
                    reply({})
                else:
                    error(-32000, "Sign-in was cancelled")
            threading.Thread(target=device, daemon=True).start()
        else:
            error(-32000, "That way of signing in needs a web browser")
    elif method == "session/new":
        if not signed_in():
            if NAME == "gemini":
                error(-32000, "Gemini API key is missing or not configured.")
            elif NAME == "codex-acp":
                error(-32000, "Authentication required")
            else:
                error(-32603, "Internal error", "No models are available.")
            return
        session = (str(uuid.uuid4()) if NAME != "opencode"
                   else "ses_" + uuid.uuid4().hex[:24])
        opened(session, params.get("cwd") or os.getcwd())
        if NAME == "gemini":
            record_start(sessions[session]["cwd"], session)
        reply({"sessionId": session, **session_answer(session)})
    elif method == "session/list":
        found = []
        for ident, c in (state().get("conversations") or {}).items():
            found.append({"sessionId": ident, "cwd": c["cwd"],
                          "title": c["title"] or f"New session - {c.get('updated', '')}",
                          "updatedAt": c.get("updated") or now_iso()})
        if NAME == "opencode":
            found.append({"sessionId": "ses_empty", "cwd": HOME,
                          "title": "New session - 2026-12-22T21:24:01.143Z",
                          "updatedAt": now_iso()})
        reply({"sessions": found, "nextCursor": None})
    elif method in ("session/load", "session/resume"):
        session = params.get("sessionId")
        cwd = params.get("cwd") or os.getcwd()
        if NAME == "gemini":
            # Gemini CLI 0.47: the record is started afresh first, so the
            # conversation is gone by the time it is looked for.
            record_start(cwd, session)
            error(-32603, "Internal error", "No previous sessions found for this project.")
            return
        if session in (state().get("closing") or {}):
            error(-32600, f"Invalid request: Session {session} is closing")
            return
        c = (state().get("conversations") or {}).get(session)
        if c is None:
            error(-32602, f"Session not found: {session}")
            return
        if method == "session/load":
            for who, text in c["said"]:
                update(session, "user_message_chunk" if who == "you" else "agent_message_chunk",
                       content={"type": "text", "text": text})
        opened(session, cwd)
        reply(session_answer(session))
    elif method == "session/close":
        session = params.get("sessionId")
        sessions.pop(session, None)
        change(lambda d: d.setdefault("closing", {}).__setitem__(session, True))

        def closed():
            change(lambda d: d.setdefault("closing", {}).pop(session, None))
            reply({})
        threading.Timer(0.5, closed).start()
    elif method == "session/set_mode":
        session = params.get("sessionId")
        mode = params.get("modeId")
        if session not in sessions:
            error(-32602, f"Session not found: {session}")
            return
        if NAME == "gemini" and mode in ("autoEdit", "yolo") and not trusted(sessions[session]["cwd"]):
            error(-32603, "Internal error",
                  "Cannot enable privileged approval modes in an untrusted folder.")
            return
        sessions[session]["mode"] = mode
        reply({})
    elif method == "session/set_model":
        sessions[params["sessionId"]]["model"] = params.get("modelId")
        reply({})
    elif method == "session/set_config_option":
        session = params.get("sessionId")
        key = {"model": "model", "reasoning_effort": "effort", "effort": "effort",
               "fast-mode": "fast", "mode": "mode"}.get(params.get("configId"))
        if session not in sessions or key is None:
            error(-32602, "Unknown option")
            return
        sessions[session][key] = params.get("value")
        reply({"configOptions": config_options(session)})
    elif method == "session/prompt":
        session = params.get("sessionId")
        if session not in sessions:
            error(-32602, f"Session not found: {session}")
            return
        threading.Thread(target=turn, args=(number, session, params.get("prompt") or []),
                         daemon=True).start()
    else:
        error(-32601, f"Method not found: {method}")


def trusted(cwd):
    """Whether Gemini CLI trusts the folder: its trusted folders are read
    once, when it starts, as the real one reads them."""
    global trusted_at_start
    if trusted_at_start is None:
        try:
            with open(os.path.join(HOME, ".gemini", "trustedFolders.json")) as f:
                trusted_at_start = json.load(f)
        except (OSError, ValueError):
            trusted_at_start = {}
    return trusted_at_start.get(os.path.abspath(cwd)) == "TRUST_FOLDER"


if NAME == "gemini" and "--acp" not in args:
    sys.exit(gemini_command())
if NAME == "codex":
    sys.exit(codex_command())
if NAME == "opencode" and args[:1] != ["acp"]:
    log("command", args=args)
    sys.exit(2)
log("started", args=args, config=opencode_config() if NAME == "opencode" else None)
if NAME == "gemini":
    trusted("/")        # read now, at the start, as the real one does
for raw in sys.stdin:
    try:
        message = json.loads(raw)
    except ValueError:
        continue
    if isinstance(message, dict):
        handle(message)

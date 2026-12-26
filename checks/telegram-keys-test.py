# checks/telegram-keys-test.py: Sona Telegram by keyboard, in a virtual
# machine nobody sees, while the screen reader runs.
#
# Sona Telegram's own tests (in its repository) go through the whole window
# with no screen reader running, and tools/test-fedora-speech.py there with
# Orca. This is the part they can't see: that the keys arrive while Linda
# runs, and what Linda says.
#
# The same way as checks/studio-keys-test.py: each key is typed on the
# machine's own keyboard (kernel, X server, Linda, program), and two things
# are looked for:
#
#   - what Sona Telegram wrote in its own log for tests (where the keyboard
#     is now, what it had said);
#   - what Linda spoke (Linda's log, which holds each "Speaking [...]").
#
# Telegram itself is a stand-in inside the machine (standin_td.py in Sona
# Telegram's repository), and so is the sound of a call or a voice chat
# (standin_engine.py): made-up people, and nothing goes to the internet.
#
# Every step is tried even when one before it failed; the list of what
# passed and what failed is printed at the end, and the test fails if
# anything did.
#
#     nix build -L .#sona-telegram-keys-test
#
# Keys are named as QEMU names them: ret is Enter, spc is Space, esc is
# Escape, compose is the menu key.

import base64
import datetime
import json
import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"
WORK = "/tmp/keys-test"
APP_LOG = WORK + "/said.log"
INBOX = WORK + "/inject.json"
ROOM = WORK + "/room.txt"
PID = WORK + "/telegram.pid"
TESTS = "/etc/sona-telegram-tests"
RESULTS = []
KEY = {"+": "shift-equal", " ": "spc"}


def secs(n):
    return datetime.timedelta(seconds=n)


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def background(command):
    machine.execute(person(command) + " >/dev/null 2>&1 &")


def size(path):
    return int(machine.execute(f"stat -c %s {path} 2>/dev/null || echo 0")[1].strip() or 0)


def since(path, start):
    return machine.execute(f"tail -c +{start + 1} {path} 2>/dev/null || true")[1]


def press(*keys, pause=0.4):
    for k in keys:
        machine.send_key(k, log=False)
        time.sleep(pause)


def type_words(words):
    for letter in words:
        press(KEY.get(letter, letter), pause=0.12)


# ----- what Linda got and said -----

def spoken(start):
    said_now = []
    for line in since(LOG, start).splitlines():
        if line.startswith("Speaking ["):
            said_now.extend(re.findall(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", line))
    return " | ".join(a or b for a, b in said_now if not re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}", a or b))


def linda_keys(start):
    return ", ".join(re.findall(r"^Input: kb\([^)]*\):(.+)$", since(LOG, start), re.M))


# ----- one step -----

SHOTS = [0]


def step(name, do, log=(), linda=(), never=(), timeout=20):
    """Does something (keys, or a function). Sona Telegram must write each
    of "log", and Linda speak each of "linda" and none of "never" (any
    case)."""
    print(f"=== {name}", flush=True)
    ma, ml = size(APP_LOG), size(LOG)
    press(*do) if isinstance(do, (tuple, list)) else do()
    deadline = time.time() + timeout
    while True:
        wrote, heard = since(APP_LOG, ma), spoken(ml)
        missing = [f"Sona Telegram did not write {w!r}" for w in log if w.lower() not in wrote.lower()]
        missing += [f"Linda did not say {w!r}" for w in linda if w.lower() not in heard.lower()]
        if not missing or time.time() > deadline:
            break
        time.sleep(0.4)
    time.sleep(0.6)
    heard = spoken(ml)
    missing += [f"Linda said {w!r}" for w in never if w.lower() in heard.lower()]
    detail = f"Linda: {heard[:300] or 'nothing'}"
    if missing:
        SHOTS[0] += 1
        shot = f"fail-{SHOTS[0]:02d}"
        try:
            machine.screenshot(shot)
        except Exception:  # noqa: BLE001
            pass
        detail = (f"{'; '.join(missing)}. {detail}. Linda got the keys: {linda_keys(ml) or 'none'}. "
                  f"Sona Telegram wrote: {' / '.join(since(APP_LOG, ma).splitlines())[:500] or 'nothing'}")
    RESULTS.append((name, not missing, detail))
    print(f"{'PASS' if not missing else 'FAIL'} {name}: {detail}", flush=True)
    return not missing


def arrives(**update):
    """Something that comes from Telegram (the stand-in reads this file)."""
    line = json.dumps(update).replace("'", "'\\''")
    machine.succeed(person(f"echo '{line}' >> {INBOX}"))


def call(what, **more):
    """What becomes of a call at the other side: it comes, rings, answers or
    ends."""
    arrives(**dict({"@type": "standinCall", "what": what}, **more))


def their_sound(words, number):
    """What the sound of a call says (standin_engine.py)."""
    arrives(**{"@type": "updateNewCallSignalingData", "call_id": number,
               "data": base64.b64encode(words.encode()).decode()})


def voice(what, **more):
    """What becomes of the voice chat of the group Book Club, and of who is
    there (standin_voice.py)."""
    arrives(**dict({"@type": "standinVoice", "chat_id": -100, "what": what}, **more))


def room(words):
    """What the sound of the voice chat says (standin_engine.py)."""
    machine.succeed(person(f"echo '{words}' >> {ROOM}"))


def telegram():
    names = {"SONA_TELEGRAM_TD_STANDIN": f"{TESTS}/standin_td.py", "SONA_TELEGRAM_API": f"{TESTS}/made-up-api.json",
             "SONA_TELEGRAM_CALL_STANDIN": f"{TESTS}/standin_engine.py",
             "SONA_TELEGRAM_TEST_LOG": APP_LOG, "STANDIN_INJECT": INBOX, "STANDIN_ROOM": ROOM,
             "XDG_DATA_HOME": WORK + "/data",
             "XDG_CONFIG_HOME": WORK + "/config", "XDG_STATE_HOME": WORK + "/state"}
    settings = " ".join(f"{k}={v}" for k, v in names.items())
    machine.execute(person(f"env {settings} sona-telegram > {WORK}/out 2>&1 & echo $! > {PID}") + " >/dev/null 2>&1 &")
    machine.wait_for_file(PID, timeout=secs(30))


def log_in(number):
    for words in (number, "12345", "banana"):
        type_words(words)
        press("ret")
        time.sleep(2.5)


# ===================================================================

start_all()
machine.wait_for_unit("multi-user.target")
machine.wait_for_x()
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=secs(180))
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?marco'", timeout=secs(180))
machine.wait_until_succeeds(person("linda -k"), timeout=secs(240))
machine.wait_for_file("/home/sona/.Xauthority")
machine.succeed("xauth merge /home/sona/.Xauthority")
machine.wait_for_window("Sona tour", timeout=secs(240))
time.sleep(12)
press("esc")
time.sleep(3)
machine.succeed(f"mkdir -p {WORK} && chmod 777 {WORK}")

# Linda writes down what it says and the keys it gets (--debug-logging).
# A second Linda takes over from a first (inside this machine only).
background("linda --debug-logging")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=secs(120))
time.sleep(5)

step("It starts at the login page, and Linda says what to type", telegram,
     log=["PAGE login", "FOCUS text|Phone number"], linda=["phone number"], timeout=60)
time.sleep(1)
step("Logged in: the chats, at the first one", lambda: log_in("+15555550100"),
     log=["PAGE main", "FOCUS list item|Book Club"], linda=["Book Club"], timeout=30)

# The list of chats: Linda's own search by first letter works there.
step("Down: the next chat", ["down"], log=["FOCUS list item|Alice Example"], linda=["Alice Example"])
step("Up: the one before", ["up"], log=["FOCUS list item|Book Club"], linda=["Book Club"])
step("Enter opens a chat, at its first unread message", lambda: press("down", "ret"),
     log=["PAGE chat", "FOCUS list item|"], linda=["Alice Example"])

# The messages.
step("Alt+2: the last message", ["alt-2"], log=["FOCUS list item|"], linda=["reading-list.txt"])
step("Up: the message before it", ["up"], log=["FOCUS list item|"], linda=["Voice message"])
step("Enter: a reply to it", ["ret"], log=["FOCUS text|Message"], linda=["Alice Example"])
step("Escape stops the reply", ["esc"], log=["SAY"], linda=["stopped"])
step("Alt+D: back in the messages", ["alt-d"], log=["FOCUS list item|"], linda=["Alice Example"])
step("Alt+W: when it was sent", ["alt-w"], log=["SAY "], linda=["Received"])
step("F2: the message again", ["f2"], log=["SAY "], linda=[])

# Menus: from the first entry on (they opened in silence once).
step("The menu key: the message's menu, its first entry", ["compose"], log=["FOCUS menu item|React"], linda=["React"])
step("Down: the next entry", ["down"], log=["FOCUS menu item|Reply"], linda=["Reply"])
step("Escape: back at the message", ["esc"], log=["MENU closed"], linda=["Alice Example"])
step("F10: the main menu, its first entry", ["f10"], log=["FOCUS menu item|My profile"], linda=["My profile"])
step("Down: the second", ["down"], log=["FOCUS menu item|Add an account"], linda=["Add an account"])
step("Down: the third, with its key", ["down"], log=["FOCUS menu item|New message"], linda=["New message", "Control+N"])
step("Escape: back at the message", ["esc"], log=["MENU closed"], linda=["Alice Example"])

# Writing.
step("Alt+D: the message box", ["alt-d"], log=["FOCUS text|Message"], linda=["Message"])
step("Words and Enter: a message is sent", lambda: (type_words("hello from linda"), press("ret")),
     log=["SAY Sent."], linda=["Sent"])
step("Up in the empty box: your last message, to edit", ["up"], log=["SAY "], linda=["hello from linda"])
step("Escape stops that", ["esc"], linda=["stopped"])
step("Alt+2: what you sent, in the messages", ["alt-2"], log=["FOCUS list item|"], linda=["hello from linda"])
step("Backspace, in the list: edit it", ["backspace"], log=["FOCUS text|Message"], linda=["hello from linda"])
step("Escape stops that again", ["esc"], linda=["stopped"])
step("Alt+T: which chat this is", ["alt-t"], log=["SAY "], linda=["Alice Example"])

step("Tab, from the message box: Attach file, a button of its own", ["tab"], log=["FOCUS button|Attach file"], linda=["Attach file"])
step("Alt+2: back in the messages", ["alt-2"], log=["FOCUS list item|"], linda=["hello from linda"])

# What comes in.
step("A new message in the open chat is read out",
     lambda: arrives(**{"@type": "standinNewMessage", "chat_id": 2, "id": 1990 << 20, "sender": 2,
                        "text": "Are you still there"}), linda=["Are you still there"])
step("Escape: the chats, at this one", ["esc"], log=["FOCUS list item|Alice Example"], linda=["Alice Example"])

# Search, folders, settings.
step("Control+E: the Search box", ["ctrl-e"], log=["FOCUS text|Search"], linda=["Search"])
step("What is found is said", lambda: type_words("bob"), log=["SAY "], linda=["found"])
step("Escape empties it, and once more goes to the chats", lambda: press("esc", "esc", pause=1),
     log=["FOCUS list item|"], linda=[])
step("Control+Shift+Down: the next folder", ["ctrl-shift-down"], log=["Family"], linda=["Family"])
step("Control+1: all chats", ["ctrl-1"], log=["FOCUS list item|"], linda=[])
step("Control+comma: the settings", ["ctrl-comma"], log=["FOCUS list item|"], linda=["settings"])
step("A letter in the settings goes to the page that starts with it", ["n"], log=["FOCUS list item|Notifications"],
     linda=["Notifications"])
step("Enter opens the page", ["ret"], log=["TITLE Notifications"], linda=["Notifications"])
step("Escape: back in the list", ["esc"], log=["FOCUS list item|Notifications"], linda=["Notifications"])
step("Escape: the chats", ["esc"], log=["FOCUS list item|"], linda=[])

# Calls.
step("Somebody calls: who it is, and the way to answer", lambda: call("comes"),
     log=["CALL Alice Example is calling you", "FOCUS button|Answer"],
     linda=["Alice Example is calling you", "Answer", "Alt+Y"], timeout=30)
time.sleep(2)
step("Alt+Y takes the call", ["alt-y"], log=["CALL connecting", "FOCUS button|Mute"], linda=["Mute"])
their_sound("state connected", 1)
time.sleep(3)
step("F2: how the call is", ["f2"], log=["SAY Call with Alice Example"],
     linda=["Call with Alice Example", "microphone is on"])
step("While you talk, nothing is said by itself", lambda: time.sleep(5), never=["seconds", "Alice"])
step("Alt+A: the microphone is off", ["alt-a"], log=["SAY Microphone off."], linda=["Microphone off"])
step("Alt+V: your camera is on", ["alt-v"], log=["SAY Camera on."], linda=["Camera on"])
step("Alt+V: and off again", ["alt-v"], log=["SAY Camera off."], linda=["Camera off"])
step("Escape: the chats, and the call goes on", ["esc"], log=["FOCUS list item|"], linda=["Example"])
step("Alt+N hangs up", ["alt-n"], log=["CALL over", "SAY The call took"], linda=["The call took"])
step("Alt+Shift+C calls the person of a chat", lambda: press("down", "alt-shift-c"),
     log=["CALL Calling Alice Example", "FOCUS button|Hang up"], linda=["Calling Alice Example", "Hang up"])
call("rings")
time.sleep(3)
step("Nobody answers there", lambda: call("ends", reason="Missed"), log=["SAY Alice Example did not answer."],
     linda=["Alice Example did not answer"])

# A voice chat.
step("A voice chat starts in a group", lambda: (voice("starts", people=[2, 3]), voice("is", who=2, mic="on")),
     log=["SAY Book Club: Alice Example started a voice chat"], linda=["Alice Example started a voice chat"])
step("The row of the group says so", ["up"], log=["FOCUS list item|Book Club"], linda=["Book Club", "voice chat now"])
step("Alt+Shift+C takes you in, with your microphone off", ["alt-shift-c"],
     log=["VOICE joins Voice chat of Book Club", "FOCUS button|Unmute"],
     linda=["You are in", "3 people", "microphone is off", "Alt+A"], timeout=30)
time.sleep(2)
step("Alt+A: your microphone is on", ["alt-a"], log=["SAY Microphone on."], linda=["Microphone on"])
step("Tab goes to the people", ["tab", "tab", "tab"], log=["FOCUS list item|You, microphone on"],
     linda=["You, microphone on"])
step("Down: Alice", ["down"], log=["FOCUS list item|Alice Example"], linda=["Alice Example, microphone on"])
step("While you are on Alice, it is not said that she speaks", lambda: (room("speaks 2001 yes"), time.sleep(3)),
     never=["speaks", "Alice"])
step("F2 says it", ["f2"], log=["SAY Voice chat of Book Club"], linda=["3 people", "Alice Example speaks now"])
step("Left arrow: quieter, for you", ["left"], log=["SAY 90 percent."], linda=["90 percent"])
step("Somebody writes a message there", lambda: voice("says", who=3, text="Can you all hear me"),
     log=["SAY Bob Example: Can you all hear me"], linda=["Bob Example", "Can you all hear me"])
step("Escape: the chats, and the voice chat goes on", ["esc"], log=["FOCUS list item|Book Club"], linda=["Book Club"])
step("Somebody comes there", lambda: voice("comes", who=4), log=["SAY Carol Sample came."],
     linda=["Carol Sample came"])
step("Alt+N leaves", ["alt-n"], log=["VOICE over", "SAY You left the voice chat."], linda=["You left the voice chat"])
step("It ends for everybody", lambda: voice("ends"), log=["ended the voice chat"], linda=["ended the voice chat"])
step("Somebody sends a live stream with another program", lambda: voice("starts", people=[2], is_rtmp_stream=True),
     log=["SAY Book Club: Alice Example started a voice chat"], linda=["Alice Example started a voice chat"])
step("Alt+Shift+C: you are in, and there is no button for your microphone", ["alt-shift-c"],
     log=["VOICE joins Voice chat of Book Club", "FOCUS button|Say how it is"],
     linda=["You are in", "2 people", "You only listen", "Say how it is"], timeout=30)
step("Alt+A says why", ["alt-a"], log=["SAY Nobody can speak here."],
     linda=["Nobody can speak here", "Another program sends what you hear"])
step("Alt+N leaves it", ["alt-n"], log=["VOICE over", "SAY You left the voice chat."], linda=["You left the voice chat"])
voice("ends")
time.sleep(3)
press("down")
time.sleep(1)

# Two accounts.
step("The main menu adds an account: a login page", lambda: press("f10", "down", "ret", pause=1),
     log=["PAGE login", "FOCUS text|Phone number"], linda=["phone number"])
step("The second account's chats", lambda: log_in("+15555550202"), log=["PAGE main", "FOCUS list item|"],
     linda=["Alice Example"], timeout=30)
step("Control+Shift+1: the first account, by its name", ["ctrl-shift-1"], log=["SAY Sam Tester"],
     linda=["Sam Tester"])
step("Control+Shift+2: the second", ["ctrl-shift-2"], log=["SAY Sam Work"], linda=["Sam Work"])
step("A message to the other account: whose it is",
     lambda: arrives(**{"@type": "standinNewMessage", "chat_id": 2, "id": 2000 << 20, "sender": 2,
                        "text": "The train is late"}), linda=["For Sam Tester", "The train is late"])

# With the window closed.
step("Control+W closes the window", ["ctrl-w"], linda=["running"])
time.sleep(3)
step("With the window closed, a new message is said",
     lambda: arrives(**{"@type": "standinNewMessage", "chat_id": 2, "id": 2010 << 20, "sender": 2,
                        "text": "Merry Christmas from Alice"}), linda=["Merry Christmas from Alice"])
step("With the window closed, somebody calls: a window comes to the front", lambda: call("comes"),
     log=["CALL Alice Example is calling you", "FOCUS button|Answer"],
     linda=["Alice Example is calling you", "Answer"], timeout=30)
time.sleep(2)
step("Alt+N: not now", ["alt-n"], log=["CALL over"])

errors = machine.execute(f"grep -E 'Traceback|Error|CRITICAL' {WORK}/out || true")[1].strip()
RESULTS.append(("No error while all that was done", "Traceback" not in errors, errors[:600] or "none"))
machine.copy_from_machine(APP_LOG)
machine.copy_from_machine(LOG)
machine.execute(f"kill $(cat {PID}) 2>/dev/null")

print("\n===== Sona Telegram with Linda =====")
for name, good, detail in RESULTS:
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail else ""))
failed = [name for name, good, _ in RESULTS if not good]
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
if failed:
    raise Exception("Failed: " + "; ".join(failed))

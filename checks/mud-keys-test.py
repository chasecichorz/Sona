# checks/mud-keys-test.py: Sona MUD's keys, typed in a virtual machine
# nobody sees, while the screen reader runs.
#
# Why: Control+Left and Control+Right once read Sona MUD's channel history
# instead of moving by word in the command box, so Linda read the same
# word again and the cursor never moved. A window test with no screen
# reader can see the cursor move, but not what Linda does with a key
# (Linda keeps some keys for itself, and reads after others). So here
# every key is typed on the machine's own keyboard, with Linda running,
# and three things are checked: that Sona MUD got the key (it writes
# each key, and each thing it has said, when started with
# SONA_MUD_DEBUG=1), what it did, and what Linda said.
#
# A made-up game (checks/mud-keys-server.py) runs inside the machine, and
# a made-up soundpack (checks/mud-keys-pack.xml) sets keys of its own.
#
#     nix build -L .#sona-mud-keys-test
#
# Linda's sonaMud add-on (linda/addons/sonaMud) must be what makes Alt+Up
# and Alt+Down say only the message: without it Linda says "blank" first.
#
# Keys are named as QEMU names them: ret is Enter, spc is Space.

import datetime
import json
import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"
WORK = "/tmp/mud-keys-test"
MUD_LOG = WORK + "/mud.log"
GAME_LOG = WORK + "/game.log"
PORT = 47123
RESULTS = []


def secs(n):
    return datetime.timedelta(seconds=n)


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def run(command, timeout=60):
    return machine.succeed(person(command), timeout=secs(timeout))


def background(command):
    machine.execute(person(command) + " >/dev/null 2>&1 &")


def size(path):
    return int(machine.execute(f"stat -c %s {path} 2>/dev/null || echo 0")[1].strip() or 0)


def since(path, start):
    return machine.execute(f"tail -c +{start + 1} {path} 2>/dev/null || true")[1]


def press(*keys, pause=0.5):
    for k in keys:
        machine.send_key(k, log=False)
        time.sleep(pause)


def type_words(words):
    for letter in words:
        press("spc" if letter == " " else letter, pause=0.25)


def spoken(start):
    said_now = []
    for line in since(LOG, start).splitlines():
        if line.startswith("Speaking ["):
            said_now.extend(re.findall(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", line))
    return " | ".join(a or b for a, b in said_now if not re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}", a or b))


def linda_said(start, *words, timeout=15):
    deadline = time.time() + timeout
    text = ""
    while time.time() < deadline:
        text = spoken(start)
        if text and all(w.lower() in text.lower() for w in words):
            return text
        time.sleep(0.4)
    missing = [w for w in words if w.lower() not in text.lower()]
    raise AssertionError(f"Linda did not say {missing or 'anything'}; it said: {text or 'nothing'}")


def mud_since(start):
    keys, words = [], []
    for line in since(MUD_LOG, start).splitlines():
        if line.startswith("key "):
            keys.append(line[4:])
        elif line.startswith("say "):
            words.append(line[4:])
    return keys, words


def mud_got(start, key, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        keys, words = mud_since(start)
        if key in keys:
            return words
        time.sleep(0.3)
    raise AssertionError(f"Sona MUD never got {key!r}; it got {mud_since(start)[0]}")


def game_got(line, timeout=10):
    machine.wait_until_succeeds(f"grep -qx '{line}' {GAME_LOG}", timeout=secs(timeout))


def marks():
    return size(LOG), size(MUD_LOG)


def check(name, fn):
    print(f"=== {name}", flush=True)
    try:
        detail = fn()
        RESULTS.append((name, True, detail or ""))
        print(f"PASS {name}: {detail or ''}", flush=True)
    except Exception as e:  # noqa: BLE001
        shot = f"fail-{len(RESULTS) + 1:02d}"
        try:
            machine.screenshot(shot)
        except Exception:  # noqa: BLE001
            pass
        RESULTS.append((name, False, f"{e} [picture {shot}.png]"))
        print(f"FAIL {name}: {e}", flush=True)
    time.sleep(0.3)


# ===================================================================

start_all()
machine.wait_for_unit("multi-user.target")
machine.wait_for_x()
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=secs(180))
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?metacity'", timeout=secs(180))
machine.wait_until_succeeds(person("linda -k"), timeout=secs(240))
machine.wait_for_file("/home/sona/.Xauthority")
machine.succeed("xauth merge /home/sona/.Xauthority")
machine.wait_for_window("Sona tour", timeout=secs(240))
time.sleep(15)
press("esc")
time.sleep(3)

machine.succeed(f"mkdir -p {WORK} && chmod 777 {WORK} && touch {GAME_LOG} && chmod 666 {GAME_LOG}")
machine.succeed(f"sona-test-mud-server {PORT} {GAME_LOG} >/dev/null 2>&1 &")
machine.wait_for_open_port(PORT)
pack = machine.succeed("readlink -f /run/current-system/sw/share/sona-test-mud-pack").strip()
worlds = {
    "version": 2,
    "dismissed_presets": [],
    "worlds": [{
        "id": "testworld", "name": "Test World", "host": "127.0.0.1", "port": PORT,
        "soundpack_path": pack, "soundpack_checked": True, "hrtf": False,
    }],
}
run("mkdir -p ~/.config/sona-mud && cat > ~/.config/sona-mud/worlds.json << 'EOF'\n"
    + json.dumps(worlds) + "\nEOF")

# From here on Linda writes down what it says (--debug-logging). A second
# Linda takes over from a first.
background("linda --debug-logging")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=secs(120))
time.sleep(5)

background(f"env SONA_MUD_DEBUG=1 sona-mud --world testworld > {MUD_LOG} 2> {MUD_LOG}.errors")
machine.wait_until_succeeds(f"grep -q '^say Connected to 127.0.0.1' {MUD_LOG}", timeout=secs(90))
machine.wait_until_succeeds(f"grep -q '^say A bell rings.' {MUD_LOG}", timeout=secs(30))
time.sleep(4)

type_words("go north now")
time.sleep(1)


def word_left(expect):
    def go():
        l, m = marks()
        press("ctrl-left")
        words = mud_got(m, "control Left")
        assert not words, f"Sona MUD said {words} instead of letting the cursor move"
        return linda_said(l, expect)
    return go


check("Control+Left: Linda reads the word 'now'", word_left("now"))
check("Control+Left again: Linda reads 'north'", word_left("north"))


def word_right():
    l, m = marks()
    press("ctrl-right")
    words = mud_got(m, "control Right")
    assert not words, f"Sona MUD said {words}"
    press("ctrl-right")
    return linda_said(l, "now")


check("Control+Right moves on by word", word_right)


def end_and_clear():
    press("end")
    for _ in range(12):
        press("backspace", pause=0.15)
    l, m = marks()
    press("ctrl-up")
    press("ctrl-down")
    keys, words = mud_since(m)
    assert "control Up" in keys, keys
    assert not words, f"Control+Up or Down made Sona MUD say {words}"
    status, out = machine.execute(person("xdotool getactivewindow getwindowname"))
    assert "Sona MUD" in out, out
    return f"Linda said: {spoken(l) or 'nothing'}"


check("Control+Up and Down are left to the screen reader", end_and_clear)


def history(key, mud_key, expect):
    def go():
        l, m = marks()
        press(key)
        words = mud_got(m, mud_key)
        assert words and words[-1] == expect, f"Sona MUD said {words}, not {expect!r}"
        heard = linda_said(l, expect.rstrip("."))
        if key in ("alt-up", "alt-down"):
            # Linda's own Alt+Up/Down (by sentence) is left to Sona MUD
            # there (linda/addons/sonaMud): nothing but the message is said.
            time.sleep(1)
            heard = spoken(l)
            assert "blank" not in heard.lower(), f"Linda read by sentence as well: {heard}"
        return f"Linda said: {heard}"
    return go


check("Alt+Up reads the newest message", history("alt-up", "alt Up", "A bell rings."))
check("Alt+Up again: the message before", history("alt-up", "alt Up", "[Chat] Bob: hello there"))
check("Alt+Home: the oldest message", history("alt-home", "alt Home", "Welcome to the test game."))
check("Alt+Up at the oldest says Top", history("alt-up", "alt Up", "Top."))
check("Alt+End: the newest message", history("alt-end", "alt End", "A bell rings."))
check("Alt+Down at the newest says Bottom", history("alt-down", "alt Down", "Bottom."))
check("Alt+Right: the Chat buffer", history("alt-right", "alt Right", "Chat, 1 message."))
check("Alt+Left: back to All", history("alt-left", "alt Left", "All, 4 messages."))


def command():
    type_words("look")
    press("ret")
    game_got("look")
    l, m = marks()
    press("up")
    mud_got(m, "Up")
    return linda_said(l, "look")


check("Enter sends, Up brings the command back and Linda reads it", command)


def numpad():
    press("end")
    for _ in range(6):
        press("backspace", pause=0.15)
    m = size(MUD_LOG)
    press("num_lock")  # MUSHclient's Numpad keys are the digits: Num Lock on
    press("kp_8")
    deadline = time.time() + 10
    while "soundpack key numpad8: north" not in since(MUD_LOG, m) and time.time() < deadline:
        time.sleep(0.3)
    game_got("north")
    return "the game got north"


check("The soundpack's key Numpad 8 walks north", numpad)


def f9():
    press("f9")
    game_got("volume down")
    return "the soundpack's script ran"


check("The soundpack's key F9 runs its script", f9)

print("\n=== Sona MUD keys with Linda", flush=True)
for name, ok, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)
failed = [n for n, ok, _ in RESULTS if not ok]
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed", flush=True)
if failed:
    raise Exception("These failed: " + "; ".join(failed))

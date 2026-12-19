# checks/sound-editor-keys-test.py: the keys of Sona Sound Editor, typed
# in a virtual machine nobody sees, while the screen reader runs.
#
# The same way as checks/studio-keys-test.py: each key is typed on the
# machine's own keyboard (kernel, X server, Linda, program), with Linda
# running, and two things are checked for it:
#
#   - it arrived: Sona Sound Editor, started with SONA_SOUND_EDITOR_DEBUG=1,
#     writes down each key it gets;
#   - it did what it is for: what Sona Sound Editor then said (it writes
#     that down too), and that Linda spoke it (Linda's log).
#
# The sound is a made-up file (flake.nix): five seconds, mono, a second of
# silence, a second of 440 Hz, a second of silence, a second of 660 Hz, a
# second of silence. So "the next sound" is at 1 second and "the next
# silence" after it at 2 seconds.
#
# Then S is typed on Sona Sound Editor as it would be if its sound's list
# were a list box Linda searches by letter (Sona Studio's package as it was
# before own_letter_keys, made by flake.nix for this test only): there S
# must be lost. If it arrives, this test no longer proves what it is for.
#
# Every check is tried even when one before it failed; the list of what
# passed and what failed is printed at the end, and the test fails if
# anything did.
#
#     nix build -L .#sona-sound-editor-keys-test
#
# Keys are named as QEMU names them: ret is Enter, spc is Space, esc is
# Escape.

import datetime
import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"
WORK = "/tmp/keys-test"
EDITOR_LOG = WORK + "/editor.log"
EDITOR_PID = WORK + "/editor.pid"
SOUND = WORK + "/test.wav"
MAIN = r"test\.wav.* - Sona Sound Editor$"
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


def press(*keys, pause=0.4):
    for k in keys:
        machine.send_key(k, log=False)
        time.sleep(pause)


# ----- what Linda got and said -----

def mark():
    return size(LOG)


def spoken(start):
    said_now = []
    for line in since(LOG, start).splitlines():
        if line.startswith("Speaking ["):
            said_now.extend(re.findall(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", line))
    return " | ".join(a or b for a, b in said_now if not re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}", a or b))


def linda_keys(start):
    return ", ".join(re.findall(r"^Input: kb\([^)]*\):(.+)$", since(LOG, start), re.M))


def said(start, *words, timeout=20):
    deadline = time.time() + timeout
    text = ""
    while time.time() < deadline:
        text = spoken(start)
        if all(w.lower() in text.lower() for w in words) and text:
            return text
        time.sleep(0.4)
    missing = [w for w in words if w.lower() not in text.lower()]
    raise AssertionError(f"Linda did not say {missing or 'anything'}; it said: {text or 'nothing'}")


# ----- windows (their names only: no key is typed with xdotool) -----

def active():
    status, out = machine.execute(person("xdotool getactivewindow getwindowname 2>/dev/null"))
    return out.strip() if status == 0 else ""


def wait_active(pattern, timeout=30):
    deadline = time.time() + timeout
    now = ""
    while time.time() < deadline:
        now = active()
        if re.search(pattern, now, re.I):
            return now
        time.sleep(0.4)
    raise AssertionError(f"The keyboard is on {now!r}, not on a window like {pattern!r}")


def look(*words):
    quoted = " ".join("'" + w.replace("'", "'\\''") + "'" for w in words)
    status, out = machine.execute(person(f"sona-test-look {quoted}"), timeout=secs(60))
    return out.strip() if status == 0 else ""


SHOTS = [0]


def check(name, fn):
    print(f"=== {name}", flush=True)
    try:
        detail = fn()
        RESULTS.append((name, True, detail or ""))
        print(f"PASS {name}: {detail or ''}", flush=True)
    except Exception as e:  # noqa: BLE001
        SHOTS[0] += 1
        shot = f"fail-{SHOTS[0]:02d}"
        try:
            machine.screenshot(shot)
        except Exception:  # noqa: BLE001
            pass
        detail = f"{e} [keyboard on {active()!r}; picture {shot}.png]"
        RESULTS.append((name, False, detail))
        print(f"FAIL {name}: {detail}", flush=True)
    time.sleep(0.3)


# ----- Sona Sound Editor -----

KEY_LINE = re.compile(r"^key (\S+) ctrl=(True|False) shift=(True|False) playing=(True|False) "
                      r"auditioning=(True|False) lag=(\d+) at=([\d.]+)$")


def editor_since(start):
    keys, words = [], []
    for line in since(EDITOR_LOG, start).splitlines():
        m = KEY_LINE.match(line)
        if m:
            keys.append({"name": m[1], "ctrl": m[2] == "True", "shift": m[3] == "True", "lag": int(m[6])})
        elif line.startswith("say "):
            words.append(line[4:])
    return keys, words


def editor_start(command="sona-sound-editor"):
    machine.succeed(f"mkdir -p {WORK} && chmod 777 {WORK} && rm -f {EDITOR_LOG} {EDITOR_LOG}.errors {EDITOR_PID}")
    machine.succeed(f"cp /etc/sona-sound-editor-test/test.wav {SOUND} && chmod 666 {SOUND}")
    machine.execute(person(f"env SONA_SOUND_EDITOR_DEBUG=1 SONA_STUDIO_AUDIO=null SONA_STUDIO_OPEN=true "
                           f"{command} {SOUND} > {EDITOR_LOG} 2> {EDITOR_LOG}.errors & echo $! > {EDITOR_PID}")
                    + " >/dev/null 2>&1 &")
    machine.wait_for_file(EDITOR_PID, timeout=secs(30))
    wait_active(MAIN, timeout=90)
    machine.wait_until_succeeds(f"grep -q '^say Opened test.wav' {EDITOR_LOG}", timeout=secs(120))
    time.sleep(3)


def ended(timeout=30):
    machine.execute(f"kill $(cat {EDITOR_PID}) 2>/dev/null")
    machine.wait_until_fails(f"kill -0 $(cat {EDITOR_PID}) 2>/dev/null", timeout=secs(timeout))


class Lost(AssertionError):
    """A key that was typed and never reached the program."""


def arrived(start, name, ctrl, shift, wait):
    names = (name,) if isinstance(name, str) else name
    deadline = time.time() + wait
    while True:
        keys, _ = editor_since(start)
        for k in keys:
            if k["name"] in names and (k["ctrl"], k["shift"]) == (ctrl, shift):
                return k
        if time.time() > deadline:
            return None
        time.sleep(0.15)


def typed(key, name, says=(), ctrl=False, shift=False, linda=None, wait=6.0, timeout=25):
    """Types one key. Sona Sound Editor must get it (name is what GTK calls
    the key), say each of "says", and Linda must speak each of "linda"
    (the same words, unless given)."""
    ms, ml = size(EDITOR_LOG), mark()
    machine.send_key(key, log=False)
    got = arrived(ms, name, ctrl, shift, wait)
    if got is None:
        keys, words = editor_since(ms)
        raise Lost(f"{key} never reached Sona Sound Editor. It got {[k['name'] for k in keys] or 'no key'}"
                   f" and said {words or 'nothing'}. Linda got: {linda_keys(ml) or 'no key'}; "
                   f"Linda said: {spoken(ml) or 'nothing'}. "
                   f"The keyboard is on: {look('focus', 'sound-editor') or 'nothing in Sona Sound Editor'}")
    deadline = time.time() + timeout
    while True:
        _, words = editor_since(ms)
        text = " / ".join(words)
        missing = [w for w in says if w.lower() not in text.lower()]
        if not missing:
            break
        if time.time() > deadline:
            raise AssertionError(f"{key} arrived, but Sona Sound Editor did not say {missing}; "
                                 f"it said: {text or 'nothing'}")
        time.sleep(0.2)
    heard = ""
    if linda is None:
        linda = says
    if linda:
        heard = said(ml, *linda)
    time.sleep(0.3)
    return f"arrived in {got['lag']} ms; said: {text[:160] or 'nothing'}" + (f"; Linda: {heard[:160]}" if heard else "")


def key_check(title, key, name, says=(), **more):
    check(title, lambda: typed(key, name, says, **more))


def to_main():
    for _ in range(3):
        if re.search(MAIN, active()):
            return
        press("esc")
        time.sleep(0.7)


# ===================================================================

start_all()
machine.wait_for_unit("multi-user.target")
machine.wait_for_x()
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?mate-session'", timeout=secs(180))
machine.wait_until_succeeds("pgrep -u sona -f marco", timeout=secs(180))
machine.wait_until_succeeds(person("linda -k"), timeout=secs(240))
machine.wait_for_file("/home/sona/.Xauthority")
machine.succeed("xauth merge /home/sona/.Xauthority")
machine.wait_for_window("Sona tour", timeout=secs(240))
time.sleep(15)
press("esc")
time.sleep(3)
machine.succeed(f"mkdir -p {WORK} && chmod 777 {WORK}")

# Linda writes down what it says and the keys it gets (--debug-logging).
# A second Linda takes over from a first (inside this machine only).
background("linda --debug-logging")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=secs(120))
time.sleep(5)

check("--help lists the keys without a window",
      lambda: (lambda out: f"{len(out.splitlines())} lines" if "Control+R" in out and "Alt+Shift+Right" in out
               else (_ for _ in ()).throw(AssertionError(out[:300])))(run("sona-sound-editor --help")))

editor_start()


def focus_on_sound():
    where = look("focus", "sound-editor")
    assert where.startswith("list item | test.wav") and "| list | Sound" in where, where
    return where


check("The window opens on the sound: a plain list (not a list box Linda searches)", focus_on_sound)

key_check("Slash: where the cursor is", "slash", "slash", ["0 seconds of 5 seconds"])
key_check("Right: a tenth of a second on", "right", "Right", ["100 milliseconds"])
key_check("Control+Right: a second on", "ctrl-right", "Right", ["1.1 seconds"], ctrl=True)
key_check("Home: the start", "home", "Home", ["0 seconds, the start"])
key_check("Alt+Right: the next sound, found by the engine", "alt-right", "Right", ["Sound at 1 second"])
key_check("[ : the start of the selection", "bracket_left", "bracketleft", ["Start of the selection at 1 second"])
key_check("Alt+Shift+Right: the next silence", "alt-shift-right", "Right", ["Silence at 2 seconds"], shift=True)
key_check("] : the end of the selection, and how long it is", "bracket_right", "bracketright",
          ["End of the selection at 2 seconds", "Selected 1 second"])
key_check("S: says the selection (a letter, on the list)", "s", "s", ["Selected 1 second, from 1 second to 2 seconds"])
key_check("Control+Space: plays the selection", "ctrl-spc", "space", (), ctrl=True)
key_check("Control+C: copy", "ctrl-c", "c", ["Copied 1 second"], ctrl=True)
key_check("Delete: the gap closes", "delete", "Delete", ["Deleted 1 second"])
key_check("Control+Z: undo, in words", "ctrl-z", "z", ["Undid: delete 1 second"], ctrl=True)
key_check("Control+Y: redo, in words", "ctrl-y", "y", ["Redid: delete 1 second"], ctrl=True)
key_check("End: the end", "end", "End", ["4 seconds, the end"])
key_check("Control+V: paste at the cursor", "ctrl-v", "v", ["Pasted 1 second at 4 seconds"], ctrl=True)
key_check("Control+A: select all", "ctrl-a", "a", ["Selected all of it, 5 seconds"], ctrl=True)
time.sleep(2)      # (the moment heard round the paste has ended: Escape would not stop it)
key_check("Escape: clear the selection", "esc", "Escape", ["Selection cleared"])
key_check("Comma: ten milliseconds back (from 4 seconds, where it pasted)", "comma", "comma", ["3.99 seconds"])
key_check("Page Up: ten seconds back", "pgup", ("Page_Up", "Prior"), ["0 seconds, the start"])
key_check("Period: ten milliseconds on", "dot", "period", ["10 milliseconds"])
key_check("Space: play", "spc", "space", ())
key_check("Space: stop", "spc", "space", ())


def record():
    out = typed("ctrl-r", "r", ["Recording at 10 milliseconds"], ctrl=True)
    time.sleep(2)
    out += " // " + typed("ctrl-r", "r", ["Recorded"], ctrl=True, linda=("Recorded",))
    return out


check("Control+R records from the machine's microphone, Control+R stops and puts it in", record)


def menu(key, name, first, title):
    def go():
        ml = mark()
        press(key)
        heard = said(ml, first)
        press("esc", "esc", pause=0.7)
        to_main()
        return f"{title}: Linda said {heard[:160]}"
    return go


check("F10: the menu bar, File first", menu("f10", "F10", "File", "F10"))
check("Alt+C: the Effects menu", menu("alt-c", "c", "Volume", "Alt+C"))


def keys_window():
    ml = mark()
    press("shift-f1")
    now = wait_active("^Sona Sound Editor keys$", timeout=15)
    heard = said(ml, "Sona Sound Editor keys")
    press("esc")
    wait_active(MAIN, timeout=15)
    return f"window {now!r}, closed with Escape; Linda: {heard[:120]}"


check("Shift+F1: the key list, in a window of its own", keys_window)


def parts():
    ml = mark()
    press("alt-a")
    a = said(ml, "Messages")
    ml = mark()
    press("alt-s")
    s = said(ml, "test.wav")
    focus_on_sound()
    return f"Alt+A: {a[:80]}; Alt+S: {s[:80]}"


check("Alt+A goes to Messages, Alt+S back to the sound", parts)


def save_question():
    ms, ml = size(EDITOR_LOG), mark()
    press("ctrl-s")
    heard = said(ml, "Save writes the changes over test.wav")
    press("esc")
    machine.wait_until_succeeds(f"tail -c +{ms + 1} {EDITOR_LOG} | grep -q '^say Not saved'", timeout=secs(15))
    to_main()
    return f"asked once, Escape: not saved; Linda: {heard[:120]}"


check("Control+S asks once before writing over the file; Escape saves nothing", save_question)


def quit_question():
    ml = mark()
    press("ctrl-q")
    heard = said(ml, "Save the changes to test.wav")
    press("esc")
    wait_active(MAIN, timeout=15)
    return f"asked, Escape: stays open; Linda: {heard[:120]}"


check("Control+Q with changes asks first; Escape keeps it open", quit_question)
errors = machine.execute(f"grep -E 'Traceback|Error' {EDITOR_LOG}.errors || true")[1].strip()
check("No Python error while all that was done", lambda: (_ for _ in ()).throw(AssertionError(errors[:600]))
      if "Traceback" in errors else "none")
ended()

# ----- as it would be with a list box Linda searches -----

editor_start("sona-test-sound-editor-before")


def s_lost():
    try:
        out = typed("s", "s", ["Selected"], wait=4.0)
    except Lost as e:
        return f"lost, as it must be: {str(e)[:200]}"
    raise AssertionError(f"S arrived on the list box Linda searches ({out}): this test no longer proves anything")


check("Before own_letter_keys: S is lost (Linda takes it), so this test can tell", s_lost)
ended()

print("\n===== Sona Sound Editor keys with Linda =====")
for name, good, detail in RESULTS:
    print(("PASS " if good else "FAIL ") + name + (f": {detail}" if detail else ""))
failed = [name for name, good, _ in RESULTS if not good]
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
if failed:
    raise Exception("Failed: " + "; ".join(failed))

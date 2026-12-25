# checks/clock-voice-test.py: the Talking Clock's recorded voices and chimes,
# from Steve's Talking Clock's packs (sona-tools/sona-clock, "recorded voices").
#
#     python3 checks/clock-voice-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Nothing is played or said: paplay and spd-say are stand-ins that write down
# what they were given, and every folder is a scratch folder.
#
# It proves:
#   - each of Steve's ten methods is told apart by its files, as his
#     concatenation.txt says, and a folder of other sounds is no pack;
#   - the words for many times, in 12- and 24-hour time, for every method
#     (and Big Ben, the cuckoo and the hourly chimes);
#   - a complete pack (the files concatenation.txt lists) has every word
#     for every minute of the day, and one file less is found missing;
#   - adding a pack from a zip as Steve's site has them (in Program
#     Files/StevesClock/NAME, AM.wav in capitals): only its .wav files are
#     kept, nothing is written outside the folder (../ and links), and a
#     zip with no pack, or an incomplete one, is turned away with a reason;
#   - with a voice chosen, the chime, Control+Alt+K and the alarm's
#     announcement play exactly the pack's words, joined into one sound,
#     with hour1/hour2/announcement/alarm.wav where Steve's clock plays them;
#     the date still comes in speech;
#   - a pack that is gone, or lacks a word, leaves it to speech, and the
#     setting is kept; removing a pack puts the clock back on speech.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import stat
import sys
import tempfile
import time
import wave
import zipfile
from datetime import datetime

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-clock-voice-test-")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
LOG = os.path.join(TMP, "log")
BIN = os.path.join(TMP, "bin")
os.makedirs(BIN)
os.makedirs(LOG)

count = 0
failures = []


def check(name, got, want):
    global count
    count += 1
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


# ---------- stand-ins and a scratch home, before the clock is loaded ----------

with open(os.path.join(BIN, "paplay"), "w") as f:
    f.write(f"#!{sys.executable}\nimport os, shutil, sys\n"
            f"n = sum(1 for x in os.listdir({LOG!r}) if x.startswith('played'))\n"
            f"shutil.copyfile(sys.argv[1], os.path.join({LOG!r}, f'played-{{n}}.wav'))\n")
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"words = [a for a in sys.argv[1:] if not a.startswith('-') and a != 'important']\n"
            f"open({LOG!r} + '/said', 'a').write(' '.join(words) + chr(10))\n")
for name in ("paplay", "spd-say"):
    os.chmod(os.path.join(BIN, name), 0o755)
# (No sox, 7-Zip or dconf here: the clock must manage without them.)
os.environ.update(PATH=BIN, HOME=os.path.join(TMP, "home"),
                  XDG_DATA_HOME=os.path.join(TMP, "data"),
                  XDG_CACHE_HOME=os.path.join(TMP, "cache"), XDG_DATA_DIRS=os.path.join(TMP, "none"))
loader = importlib.machinery.SourceFileLoader("sona_clock", os.path.join(ROOT, "sona-tools", "sona-clock"))
spec = importlib.util.spec_from_loader("sona_clock", loader)
clock = importlib.util.module_from_spec(spec)
loader.exec_module(clock)
clock.CACHE = os.path.join(TMP, "cache", "sona-clock")


# ---------- each word a sound of its own ----------
# Every word file holds one value over and over (its number), so what was
# played can be read back as the words, in order.

def wav(path, value, frames=40, rate=8000):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(int(value).to_bytes(2, "little", signed=True) * frames)


def make_pack(folder, names, base=100, tag=""):
    values = {}
    for i, name in enumerate(sorted(names)):
        values[base + i] = tag + name.lower()
        wav(os.path.join(folder, name), base + i)
    return values


def heard(path, values):
    with wave.open(path) as w:
        data = w.readframes(w.getnframes())
    out, last = [], None
    for i in range(0, len(data), 2):
        v = int.from_bytes(data[i:i + 2], "little", signed=True)
        if v != last:
            out.append(values.get(v, f"?{v}"))
            last = v
    return out


def played():
    """The sounds played since the last look, read back as words; and what
    was said."""
    got = []
    for name in sorted(n for n in os.listdir(LOG) if n.startswith("played")):
        got.append(os.path.join(LOG, name))
    said_file = os.path.join(LOG, "said")
    said = open(said_file).read().splitlines() if os.path.exists(said_file) else []
    return got, said


def clear():
    for name in os.listdir(LOG):
        os.remove(os.path.join(LOG, name))


# ---------- the files of each method (Steve's concatenation.txt) ----------

D = [f"{n}.wav" for n in range(10)]
EXTRA = ["o.wav", "00.wav", "its.wav", "AM.wav", "PM.wav"]
PIECES = ["thir.wav", "for.wav", "fif.wav", "six.wav", "seven.wav", "eight.wav", "nine.wav",
          "teen.wav", "twen.wav", "ty.wav"] + [f"ty{n}.wav" for n in range(1, 10)]
METHODS = {
    1: D + [f"{n}.wav" for n in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 30, 40, 50)] + EXTRA,
    2: D + ["10.wav", "11.wav", "12.wav"] + PIECES + EXTRA,
    3: D + EXTRA,
    4: [f"{n}.wav" for n in range(60)] + EXTRA,
    5: D + ["10.wav", "11.wav", "12.wav"] + [f"{n}a.wav" for n in range(1, 13)] + PIECES + EXTRA,
    9: D + ["10.wav", "11.wav", "12.wav"] + [f"{n}a.wav" for n in range(1, 13)] + PIECES
    + ["teena.wav", "tya.wav"] + [f"ty{n}a.wav" for n in range(1, 10)] + EXTRA,
    10: D + [f"{n}.wav" for n in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 30, 40, 50)]
    + ["and.wav"] + EXTRA,
    6: ["00.wav", "15.wav", "30.wav", "45.wav", "chime.wav"],
    7: ["cuckoo.wav"],
    8: [f"hour{n:02d}.wav" for n in range(1, 13)],
}

for method, names in METHODS.items():
    files = {n.lower(): n for n in names}
    check(f"method {method} is told apart", clock.voice_method(files), method)
    if method in clock.TALKING:
        check(f"method {method}: every word of the day, 12-hour", clock.voice_missing(files, method),
              [])
        less = dict(files)
        less.pop("7.wav")
        check(f"method {method}: a missing word is found", "7.wav" in clock.voice_missing(less, method),
              True)
check("a folder of other sounds is no pack", clock.voice_method({"bell.wav": 1, "1.wav": 1}), None)
check("method 4 has every 24-hour word", clock.voice_missing({n.lower(): n for n in METHODS[4]}, 4,
                                                             True), [])


def words(method, h, m, h24=False):
    return [{"@00": "00.wav"}.get(w, w) for w in clock.voice_words(method, h, m, h24)
            if w not in ("@h", "@m")]


WANT = [
    (1, 16, 30, False, ["its", "4", "30", "pm"]),
    (1, 9, 5, False, ["its", "9", "o", "5", "am"]),
    (1, 0, 0, False, ["its", "12", "00", "am"]),
    (1, 12, 47, False, ["its", "12", "40", "7", "pm"]),
    (1, 23, 15, True, ["its", "20", "3", "15"]),
    (1, 8, 13, False, ["its", "8", "13", "am"]),
    (2, 7, 14, False, ["its", "7", "for", "teen", "am"]),
    (2, 7, 31, False, ["its", "7", "thir", "ty", "ty1", "am"]),
    (2, 7, 50, False, ["its", "7", "fif", "ty", "am"]),
    (2, 13, 20, True, ["its", "thir", "teen", "twen", "ty"]),
    (2, 22, 11, True, ["its", "twen", "ty", "ty2", "11"]),
    (3, 10, 45, False, ["its", "1", "0", "4", "5", "am"]),
    (3, 3, 7, False, ["its", "3", "o", "7", "am"]),
    (4, 18, 59, True, ["its", "18", "59"]),
    (4, 6, 0, False, ["its", "6", "00", "am"]),
    (5, 11, 9, False, ["its", "11", "o", "9a", "am"]),
    (5, 11, 12, False, ["its", "11", "12a", "am"]),
    (5, 11, 16, False, ["its", "11", "six", "teen", "am"]),
    (9, 2, 25, False, ["its", "2", "twen", "tya", "ty5a", "am"]),
    (9, 2, 17, False, ["its", "2", "seven", "teena", "am"]),
    (9, 14, 3, True, ["its", "for", "teen", "o", "3a"]),
    (10, 21, 34, True, ["its", "1", "and", "20", "4", "and", "30"]),
    (10, 5, 0, False, ["its", "5", "am"]),
    (10, 5, 40, False, ["its", "5", "40", "am"]),
]
for method, h, m, h24, want in WANT:
    check(f"method {method} at {h}:{m:02d}{' (24)' if h24 else ''}",
          [w[:-4] for w in words(method, h, m, h24)], want)
check("Big Ben at three", clock.chime_words(6, 15, 0), ["00.wav"] + ["chime.wav"] * 3)
check("Big Ben at a quarter past", clock.chime_words(6, 15, 15), ["15.wav"])
check("Big Ben at half past", clock.chime_words(6, 15, 30), ["30.wav"])
check("the cuckoo at noon", clock.chime_words(7, 12, 0), ["cuckoo.wav"] * 12)
check("the hourly chime at 1 PM", clock.chime_words(8, 13, 0), ["hour01.wav"])


# ---------- adding packs from zips ----------

def zip_of(path, entries, links=()):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries:
            z.writestr(name, data)
        for name, target in links:
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, target)
    return path


SRC = os.path.join(TMP, "src")
plain = make_pack(os.path.join(SRC, "voice"), [n for n in METHODS[1] if n not in ("AM.wav", "PM.wav")]
                  + ["AM.wav", "pm.wav", "hour1.wav", "hour2.wav", "announcement.wav", "alarm.wav",
                     "h.wav"])
entries = [(f"Program Files/StevesClock/Test Voice/{n}", open(os.path.join(SRC, "voice", n), "rb").read())
           for n in os.listdir(os.path.join(SRC, "voice"))]
entries += [("Program Files/StevesClock/Test Voice/readme.txt", b"hello"),
            ("../escaped.wav", b"RIFF"), ("/tmp/absolute.wav", b"RIFF")]
z = zip_of(os.path.join(TMP, "Test Voice.zip"), entries,
           links=[("Program Files/StevesClock/Test Voice/link.wav", "/etc/passwd")])
added = clock.add_voice(z)
check("a zip as Steve's site has it is added", [(k, n, m) for k, n, m, _ in added],
      [("test-voice", "Test Voice", 1)])
kept = sorted(os.listdir(os.path.join(clock.VOICE_DIR, "test-voice")))
check("only the .wav files are kept, in small letters, and the name",
      [n for n in kept if not n.endswith(".wav")], ["pack.json"])
check("AM.wav is kept as am.wav", "am.wav" in kept, True)
check("a link in the zip is not kept", "link.wav" in kept, False)
check("nothing was written beside the folder",
      [n for n in ("escaped.wav",) if os.path.exists(os.path.join(TMP, n))]
      + [n for n in ("/tmp/absolute.wav",) if os.path.exists(n) and os.path.getsize(n) == 4], [])
check("the pack is listed", clock.voice_list(), [("test-voice", "Test Voice", 1)])
check("it is a Voice choice", clock.voice_choices()[-1], ("test-voice", "Test Voice"))
check("added again, it replaces itself", [k for k, *_ in clock.add_voice(z)], ["test-voice"])

for label, zentries, reason in [
        ("a zip with no pack", [("a/bell.wav", b"x")], "no clock voice or chime"),
        ("an incomplete pack", [(f"b/{n}", b"x") for n in METHODS[1] if n != "13.wav"],
         "not complete: it has no 13.wav")]:
    try:
        clock.add_voice(zip_of(os.path.join(TMP, "bad.zip"), zentries))
        check(f"{label} is turned away", "added", "refused")
    except clock.VoiceError as e:
        check(f"{label} is turned away with the reason", reason in str(e), True)
try:
    clock.add_voice(os.path.join(TMP, "nothing.exe"))
except clock.VoiceError as e:
    check("a file that is not there is said", "not there" in str(e), True)

# A Big Ben pack, from a folder.
bigben = make_pack(os.path.join(SRC, "Big Ben"), METHODS[6], base=1000, tag="bigben-")
check("a chime pack from a folder", [(k, m) for k, _, m, _ in clock.add_voice(os.path.join(SRC, "Big Ben"))],
      [("big-ben", 6)])
check("it is a chime sound, not a voice", (("voice:big-ben", "Big Ben") in clock.all_chime_sounds(),
                                           "big-ben" in dict(clock.voice_choices())), (True, False))
values = dict(plain)
values.update(bigben)


# ---------- what is heard ----------

def settings(**over):
    data = clock.load()
    data.update(over)
    clock.save(data)
    return clock.load()


def sounds_now():
    got, said = played()
    return [heard(p, values) for p in got], said


at = datetime(2026, 12, 25, 16, 30)
clear()
data = settings(voice="test-voice", style="speak")
clock.say_time(data, at)
check("Control+Alt+K's time in the voice", sounds_now(), ([["its.wav", "4.wav", "h.wav", "30.wav",
                                                             "pm.wav"]], []))
clear()
clock.do_chime(data, at)
check("the half-hour: announcement.wav first", sounds_now(),
      ([["announcement.wav", "its.wav", "4.wav", "h.wav", "30.wav", "pm.wav"]], []))
clear()
clock.do_chime(data, datetime(2026, 12, 25, 9, 0))
check("on the hour: hour1.wav before, hour2.wav after", sounds_now(),
      ([["hour1.wav", "its.wav", "9.wav", "h.wav", "00.wav", "am.wav", "hour2.wav"]], []))
clear()
check("the alarm: announcement.wav, the time, alarm.wav",
      [os.path.basename(p) for p in clock.voice_sounds("test-voice", datetime(2026, 1, 1, 7, 15),
                                                       False, "alarm")],
      ["announcement.wav", "its.wav", "7.wav", "h.wav", "15.wav", "am.wav", "alarm.wav"])

# A pack with no 00.wav ("o'clock"), as Steve's Vox Clocks: "It's 9 AM".
os.rename(os.path.join(clock.VOICE_DIR, "test-voice", "00.wav"), os.path.join(TMP, "00.wav"))
check("no 00.wav: the hour without o'clock",
      [os.path.basename(p) for p in clock.voice_sounds("test-voice", datetime(2026, 1, 1, 9, 0),
                                                       False)],
      ["its.wav", "9.wav", "h.wav", "am.wav"])
check("no 00.wav: still a complete pack",
      clock.voice_missing(clock.voice_files(os.path.join(clock.VOICE_DIR, "test-voice")), 1), [])
os.rename(os.path.join(TMP, "00.wav"), os.path.join(clock.VOICE_DIR, "test-voice", "00.wav"))

# Two packs in one zip (Vox Clock III has a voice and a chime): each named.
two = [(f"III/{n}", open(os.path.join(SRC, "voice", n), "rb").read())
       for n in os.listdir(os.path.join(SRC, "voice"))]
two += [(f"chimes/{n}", open(os.path.join(SRC, "voice", "1.wav"), "rb").read())
        for n in METHODS[6]]
got = clock.add_voice(zip_of(os.path.join(TMP, "Vox ClockIII.zip"), two))
check("two packs in one zip, each named", sorted((k, n, m) for k, n, m, _ in got),
      [("vox-clockiii-chimes", "Vox ClockIII, chimes", 6), ("vox-clockiii-iii", "Vox ClockIII, III", 1)])
for k, *_ in got:
    clock.remove_voice(k)

# Control+Alt+K: the date in speech after the voice.
clear()
real_now = clock.datetime


class Fixed(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 25, 16, 30)


clock.datetime = Fixed
clock.say_now()
clock.datetime = real_now
for _ in range(50):                  # the date is said without waiting
    if os.path.exists(os.path.join(LOG, "said")):
        break
    time.sleep(0.1)
time.sleep(0.2)
got, said = sounds_now()
check("Control+Alt+K: the time in the voice, then the date in speech",
      (got, said), ([["its.wav", "4.wav", "h.wav", "30.wav", "pm.wav"]], ["Friday, December 25."]))

# A word missing for this time: speech, and the setting is kept.
os.remove(os.path.join(clock.VOICE_DIR, "test-voice", "30.wav"))
clear()
clock.say_time(clock.load(), at)
check("a missing word: speech says it instead", sounds_now(), ([], ["It's 4:30 PM."]))
check("the voice setting is kept", clock.load()["voice"], "test-voice")

# Big Ben chosen as the chime sound.
clear()
data = settings(voice="speech", style="chime", chime_sound="voice:big-ben")
clock.do_chime(data, datetime(2026, 12, 25, 15, 0))
check("Big Ben on the hour: the song and three strikes", sounds_now(),
      ([["bigben-00.wav", "bigben-chime.wav"]], []))
with wave.open(os.path.join(LOG, "played-0.wav")) as w:
    check("Big Ben on the hour is the song and three strikes long", w.getnframes(), 40 * 4)
clear()
clock.do_chime(data, datetime(2026, 12, 25, 15, 45))
check("Big Ben at a quarter to", sounds_now(), ([["bigben-45.wav"]], []))

# A pack that is gone: the setting stays, the clock speaks and chimes as before.
clock.remove_voice("big-ben")
check("removing the chime pack puts the chime back on Westminster", clock.load()["chime_sound"],
      "westminster")
settings(voice="gone-voice")
check("a voice that is not here is kept in the settings", clock.load()["voice"], "gone-voice")
check("the window says it is gone", "no longer on this computer" in clock.voice_label("gone-voice"), True)
clear()
clock.say_time(clock.load(), at)
check("a voice that is not here: speech", sounds_now(), ([], ["It's 4:30 PM."]))
settings(voice="test-voice")
clock.remove_voice("test-voice")
check("removing the chosen voice puts the clock back on speech", clock.load()["voice"], "speech")
try:
    clock.remove_voice("../home")
    check("a path is not removed", "removed", "refused")
except clock.VoiceError:
    check("a path is not removed", True, True)

# The commands Sona Manager uses.
clock.add_voice(z)
old = sys.stdout
sys.stdout = open(os.path.join(TMP, "out.json"), "w")
clock.voices_command(["voices", "--json"])
sys.stdout.close()
sys.stdout = old
check("voices --json", json.load(open(os.path.join(TMP, "out.json"))),
      [{"key": "test-voice", "name": "Test Voice", "method": 1, "talking": True,
        "kind": "a talking voice", "in_use": False}])

if failures:
    print("clock-voice-test: FAILED")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print(f"clock-voice-test: all {count} checks passed")

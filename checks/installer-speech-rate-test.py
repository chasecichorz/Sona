#!/usr/bin/env python3
"""checks/installer-speech-rate-test.py SONA-FOLDER

Checks the live install disc's initial speech speed prompt, that Linda then
speaks as fast as the sample that was picked, carry-over into a fresh home
directory, and the live disc's default 70% speaker volume setting. Runs entirely in a
scratch folder with stand-ins; never touches the running desktop's Linda,
Speech Dispatcher, or real home folder.
"""

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap

TOP = os.path.abspath(
    sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..")
)
scratch = tempfile.mkdtemp(prefix="sona-speech-rate-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + (f" ({detail})" if not ok and detail else ""))
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


# 1. installer/sona-start-installer.py speech rate cycle logic.
home1 = os.path.join(scratch, "home1")
os.makedirs(home1)
os.environ["HOME"] = home1
os.environ.pop("SONA_SKIP_SPEECH_RATE", None)

inst = load("sona_start_installer", os.path.join(TOP, "installer", "sona-start-installer.py"))

check("cycle starts at 10% and increments by 10% up to 100% (never 0%)",
      inst.SPEECH_RATES == (10, 20, 30, 40, 50, 60, 70, 80, 90, 100),
      repr(inst.SPEECH_RATES))


# The voices' own numbers, as they work them out. Speech Dispatcher, which
# says the samples: speechd/openevv.c of OpenEVV (0, 50, 140), espeak-ng.conf
# (80, 170, 449). Linda: nvda/openevv.py of OpenEVV (40 to 156, and 1.6 times
# that with the rate boost), Linda's own _espeak.py (80 to 449).
def sample(rate, low, usual, top):
    if rate < 0:
        return (rate + 100) * (usual - low) // 100 + low
    return usual + rate * (top - usual) // 100


def linda(percent, low, top, boost=1.0):
    return round(round(percent / 100 * (top - low) + low) * boost)


off, steps = [], []
for pct in inst.SPEECH_RATES:
    old_linda, rate = inst.speech_rate_values(pct)
    rates = inst.reader_rates(rate)
    heard = sample(rate, 0, 50, 140)
    steps.append(heard)
    if abs(linda(rates["openevv"], 40, 156) - heard) > 1:
        off.append(f"{pct}%: OpenEVV {linda(rates['openevv'], 40, 156)}, heard {heard}")
    words = sample(rate, 80, 170, 449)
    if abs(linda(rates["espeak"], 80, 449) - words) > 3:
        off.append(f"{pct}%: eSpeak {linda(rates['espeak'], 80, 449)}, heard {words}")
    # What a Sona from before December 25, 2026 makes of it: as near as it can.
    if abs(linda(old_linda, 40, 156, 1.6) - max(heard, linda(10, 40, 156, 1.6))) > 2 or old_linda < 10:
        off.append(f"{pct}%: an older Sona {linda(old_linda, 40, 156, 1.6)}, heard {heard}")
check("Linda speaks as fast as the sample that was picked, at every step", not off, "; ".join(off))
check("every step can be heard to be faster than the one before",
      all(b >= a + 6 for a, b in zip(steps, steps[1:])), repr(steps))
check("10% is the slowest that Linda can speak, 100% the fastest of Speech Dispatcher",
      inst.reader_rates(inst.speech_rate_values(10)[1])["openevv"] == 0
      and inst.speech_rate_values(100)[1] == 100)
check("the usual speed is one of the steps", inst.SPEECH_RATE_USUAL in inst.SPEECH_RATES)

bad_rejected = True
for bad in (0, 5, -10, 101):
    try:
        inst.speech_rate_values(bad)
        bad_rejected = False
    except ValueError:
        pass
check("0% and out-of-range percentages are rejected", bad_rejected)

check("step faster advances and clamps at 100%",
      inst.step_speech_rate(0, 1) == 1 and inst.step_speech_rate(9, 1) == 9)
check("step slower decreases and clamps at 10%",
      inst.step_speech_rate(5, -1) == 4 and inst.step_speech_rate(0, -1) == 0)
check("sample asks if speed is too slow or too fast",
      "30 percent" in inst.speech_rate_sample(30)
      and "too slow" in inst.speech_rate_sample(30).lower()
      and "too fast" in inst.speech_rate_sample(30).lower())

# Enter during the introduction, before any sample, picked 10 percent and
# the installed system kept it (bug hunt, December 18, 2026). Now nothing
# is picked then.
check("Enter during the introduction picks no speed",
      inst.speech_rate_pick(-1, -1, False, 0.0, 100.0) is None)
check("Enter picks the sample being heard",
      inst.speech_rate_pick(3, 2, True, 100.0, 105.0) == 3
      and inst.speech_rate_pick(3, 2, False, 100.0, 100.1) == 3)
check("Enter just after an automatic step picks the one before",
      inst.speech_rate_pick(3, 2, True, 100.0, 100.2) == 2)
check("the installer's window goes to the first sample on an early Enter",
      "if idx is None:" in open(os.path.join(TOP, "installer", "sona-start-installer.py"),
                                encoding="utf-8").read())

check("prompt runs once on a fresh live session", inst.should_ask_speech_rate())
inst.mark_speech_rate_asked()
check("prompt does not ask again once answered", not inst.should_ask_speech_rate())
os.remove(inst.speech_rate_asked_path())
os.environ["SONA_SKIP_SPEECH_RATE"] = "1"
check("SONA_SKIP_SPEECH_RATE=1 skips prompt", not inst.should_ask_speech_rate())
os.environ.pop("SONA_SKIP_SPEECH_RATE", None)

# 2. sona-tools/sona set_default_speech_rate writes Linda, Speech Dispatcher,
#    and install-speech-rate.json cleanly in a scratch folder.
home2 = os.path.join(scratch, "home2")
os.makedirs(os.path.join(home2, ".config", "linda"))
shutil.copy(os.path.join(TOP, "linda", "nvda.ini"),
            os.path.join(home2, ".config", "linda", "nvda.ini"))
sys_speechd = os.path.join(scratch, "sys-speechd.conf")
with open(sys_speechd, "w", encoding="utf-8") as f:
    f.write('DefaultModule openevv\nDefaultLanguage "en"\nDefaultRate 50\n')

os.environ["HOME"] = home2
sm = load("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
sm.LINDA_INI = os.path.join(home2, ".config", "linda", "nvda.ini")
sm.SPEECHD_SYSTEM = sys_speechd
sm.SPEECHD_USER = os.path.join(home2, ".config", "speech-dispatcher", "speechd.conf")
sm.SPEECHD_CHOICES = os.path.join(home2, ".config", "sona", "speechd.json")
sm.INSTALL_SPEECH_RATE = os.path.join(home2, ".config", "sona", "install-speech-rate.json")
# Never touch real Linda or real Speech Dispatcher on the host.
sm.shutil.which = lambda cmd: None if cmd == "linda" else shutil.which(cmd)
orig_subproc_run = sm.subprocess.run
sm.subprocess.run = lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, "", "")
try:
    msg = sm.set_default_speech_rate(40, lambda _t: None)
finally:
    sm.subprocess.run = orig_subproc_run

check("Sona Manager and the install disc work the speeds out alike",
      all(sm.speech_rate_values(p) == inst.speech_rate_values(p) for p in range(10, 101))
      and all(sm.reader_rates(r) == inst.reader_rates(r) for r in range(-100, 101))
      and sm.SPEECH_RATES == inst.SPEECH_RATES)
check("set_default_speech_rate reports 40 percent", "40 percent" in msg, msg)
for voice, want in inst.reader_rates(20).items():
    got = [sm.ini_get(["speech", voice], key) for key in ("rate", "rateBoost")]
    check(f"Linda's {voice} gets the speed of the sample, with the rate boost off",
          got == [str(want), "False"], repr(got))
with open(sm.SPEECHD_CHOICES, encoding="utf-8") as f:
    sd_choices = json.load(f)
check("speechd.json sets DefaultRate to 20 for 40%",
      sd_choices.get("DefaultRate") == "20", repr(sd_choices))
with open(sm.SPEECHD_USER, encoding="utf-8") as f:
    sd_conf = f.read()
check("user speechd.conf has DefaultRate 20 and Sona marker",
      "DefaultRate 20" in sd_conf and sm.SPEECHD_MARK in sd_conf)
with open(sm.INSTALL_SPEECH_RATE, encoding="utf-8") as f:
    carried = json.load(f)
check("install-speech-rate.json records percent, linda_rate, and speechd_rate",
      carried == {"percent": 40, "linda_rate": 10, "speechd_rate": 20}, repr(carried))
sm.ini_set(["speech"], "synth", "another")
sm.subprocess.run = lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, "", "")
try:
    sm.set_default_speech_rate("60", lambda _t: None)
finally:
    sm.subprocess.run = orig_subproc_run
check("a voice that counts in its own way gets the percentage itself",
      sm.ini_get(["speech", "another"], "rate") == "60")
sm.ini_set(["speech"], "synth", "openevv")

# 2b. Linda's volume and speed never go below 10 (at 0 Linda restarts
#     silent), and Speech Dispatcher's preview uses the saved scale.
orig_restart = sm.restart_linda
sm.restart_linda = lambda change, log: change()
try:
    sm.set_linda_speech({"volume": 0, "rate": 3, "pitch": 0}, lambda _t: None)
finally:
    sm.restart_linda = orig_restart
synth = sm.ini_get(["speech"], "synth", "openevv")
check("Linda volume 0 is raised to 10",
      sm.ini_get(["speech", synth], "volume") == "10",
      repr(sm.ini_get(["speech", synth], "volume")))
check("Linda rate 3 is raised to 10",
      sm.ini_get(["speech", synth], "rate") == "10",
      repr(sm.ini_get(["speech", synth], "rate")))
check("Linda pitch 0 is kept", sm.ini_get(["speech", synth], "pitch") == "0")
said = []
orig_popen = sm.subprocess.Popen
sm.subprocess.run = lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, "", "")
sm.subprocess.Popen = lambda cmd, *a, **kw: said.append(cmd)
try:
    sm.speechd_say("test", DefaultVolume=40)
finally:
    sm.subprocess.Popen = orig_popen
    sm.subprocess.run = orig_subproc_run
check("Speech Dispatcher preview plays volume 40 as 40 (same scale as speechd.conf)",
      said and said[0][said[0].index("-i") + 1] == "40", repr(said))

# 3. Verify sona-home.nix carry-over snippet works on a fresh home folder and
#    never touches an existing user's files.
with open(os.path.join(TOP, "sona-home.nix"), encoding="utf-8") as f:
    home_nix = f.read()
check("sona-home.nix reads /etc/nixos/sona-speech-rate.json only when nvda.ini is new",
      "/etc/nixos/sona-speech-rate.json" in home_nix
      and 'if [ ! -e "$HOME/.config/linda/nvda.ini" ]; then' in home_nix)
snippet = home_nix.split("${./installer/sona-start-installer.py} <<'EOF' || true\n", 1)[-1]
snippet = textwrap.dedent(snippet.split("\n    EOF\n", 1)[0]) + "\n"
with open(os.path.join(TOP, "linda", "nvda.ini"), newline="") as f:
    starting = f.read()


def new_account(name, rate_text):
    """(Linda's settings, Speech Dispatcher's choices) of a new account, with
    this in /etc/nixos/sona-speech-rate.json: the part of sona-home.nix, run."""
    home = os.path.join(scratch, name)
    ini = os.path.join(home, ".config", "linda", "nvda.ini")
    os.makedirs(os.path.dirname(ini))
    with open(ini, "w", newline="") as f:
        f.write(starting)
    rate_file = os.path.join(scratch, name + ".json")
    with open(rate_file, "w") as f:
        f.write(rate_text)
    done = subprocess.run([sys.executable, "-I", "-", home, rate_file, sys_speechd,
                           os.path.join(TOP, "installer", "sona-start-installer.py")],
                          input=snippet, text=True, capture_output=True)
    if done.returncode or done.stderr:
        print(done.stderr)
    with open(ini, newline="") as f:
        text = f.read()
    choices = os.path.join(home, ".config", "sona", "speechd.json")
    return text, json.load(open(choices)) if os.path.exists(choices) else None


def voice_part(text, voice):
    return text.split(f"\t[[{voice}]]", 1)[1].split("\t[[", 1)[0]


text, choices = new_account("home3", json.dumps(carried))
check("a new account starts with the speed that was heard, for Linda and the rest",
      f"\t\trate = {inst.reader_rates(20)['openevv']}\r\n" in voice_part(text, "openevv")
      and "\t\trateBoost = False\r\n" in voice_part(text, "openevv")
      and f"\t\trate = {inst.reader_rates(20)['espeak']}\r\n" in voice_part(text, "espeak")
      and choices == {"DefaultRate": "20"}, voice_part(text, "openevv") + repr(choices))
changed = [(a, b) for a, b in zip(starting.splitlines(), text.splitlines()) if a != b]
check("and nothing else in Linda's settings is changed",
      len(starting.splitlines()) == len(text.splitlines())
      and all(a.split("=")[0].strip() in ("rate", "rateBoost") for a, _ in changed), repr(changed))
# The file of a disc from before: 40 percent was a sample at -20.
text, choices = new_account("home4", '{"percent": 40, "linda_rate": 40, "speechd_rate": -20}')
check("a speed chosen on an older disc is the one that was heard, too",
      "\t\trate = 0\r\n" in voice_part(text, "openevv")
      and "\t\trateBoost = False\r\n" in voice_part(text, "openevv") and choices == {"DefaultRate": "-20"})
text, choices = new_account("home5", '{"percent": 40}')
check("a file that says no speed changes nothing", text == starting and choices is None)

# 4. Verify patch-calamares.py carries over install-speech-rate.json.
with open(os.path.join(TOP, "installer", "patch-calamares.py"), encoding="utf-8") as f:
    patch_py = f.read()
check("patch-calamares.py carries over install-speech-rate.json to /etc/nixos/sona-speech-rate.json",
      "install-speech-rate.json" in patch_py and "sona-speech-rate.json" in patch_py)

# 5. Verify iso.nix raises live disc default volume to 70% (0.343 cubic).
with open(os.path.join(TOP, "iso.nix"), encoding="utf-8") as f:
    iso_nix = f.read()
check("iso.nix raises WirePlumber default sink volume to 70% (0.343)",
      '"device.routes.default-sink-volume" = 0.343;' in iso_nix
      and "sona-iso-volume" in iso_nix)

# 6. Verify Sona Manager Speech category exposes the listening picker too.
with open(os.path.join(TOP, "sona-tools", "sona"), encoding="utf-8") as f:
    sona_src = f.read()
check("Sona Manager's speed picker picks no speed during its introduction",
      sm.speech_rate_pick(-1, -1, False, 0.0, 100.0) is None
      and sm.speech_rate_pick(4, 3, True, 100.0, 100.2) == 3
      and sm.speech_rate_pick(4, 3, True, 100.0, 105.0) == 4
      and "if idx is None:" in sona_src)
check("Sona Manager Speech category has Choose speech speed by listening",
      "Choose speech speed by listening" in sona_src
      and "def speech_rate_picker():" in sona_src
      and 'argv[1] == "pick"' in sona_src)

if failures:
    print(f"{len(failures)} failed.")
    sys.exit(1)
print("All installer speech rate and live volume checks passed.")

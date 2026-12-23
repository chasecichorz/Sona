"""checks/speechd-own-modules-test.py SONA-FOLDER

Speech engines a person installs in their own modules folder (the Retro
TTS Pack, December 21, 2026) must reach Speech Dispatcher. It only finds
such engines by itself when its settings name no engine, and Sona's name
its own (AddModule), so Sona names them too:
- in the personal settings file Sona Manager writes, next to Sona's own;
- in a settings file the person made (or an installer copied), only in a
  block between Sona's two lines, nothing else in it changed;
- and Sona Manager's Speech page lists them.
DECtalk PC's sixteen engines (dectalk-pc.nix) have names on the Speech
page, and its speakers as their voices. And a running Speech Dispatcher
reads its settings again when its engines changed since it started (a
voice program added or taken away), never when it isn't running, and only
once for the same engines.
Runs in a scratch folder; never touches the real Speech Dispatcher
(systemctl and spd-say are stand-ins inside this check).
"""

import atexit
import importlib.machinery
import importlib.util
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                      os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="sona-speechd-modules-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
home = os.path.join(scratch, "home")
os.makedirs(home)
os.environ["HOME"] = home

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + (f" ({detail})" if not ok and detail else ""))
    if not ok:
        failures.append(what)


loader = importlib.machinery.SourceFileLoader("sona_manager",
                                              os.path.join(TOP, "sona-tools", "sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
sm = importlib.util.module_from_spec(spec)
loader.exec_module(sm)

system = os.path.join(scratch, "speechd.conf")
with open(system, "w") as f:
    f.write('AudioOutputMethod "pulse"\n'
            'AddModule "openevv" "/x/sd_openevv" "openevv.conf"\n'
            'AddModule "espeak-ng" "sd_espeak-ng" "espeak-ng.conf"\n'
            "DefaultModule openevv\n")
sm.SPEECHD_SYSTEM = system
sm.SPEECHD_USER = os.path.join(home, ".config", "speech-dispatcher", "speechd.conf")
sm.SPEECHD_CHOICES = os.path.join(home, ".config", "sona", "speechd.json")
sm.SPEECHD_OWN_MODULES = os.path.join(home, ".config", "speech-dispatcher", "modules")
sm.SPEECHD_OWN_BINARIES = os.path.join(home, ".local", "libexec", "speech-dispatcher-modules")


def user_lines():
    with open(sm.SPEECHD_USER) as f:
        return f.read().splitlines()


# Nothing of their own: no personal file is made.
sm.speechd_refresh()
check("no engines of your own and no choices: no personal file", not os.path.exists(sm.SPEECHD_USER))

# The Retro TTS Pack's engines (generic), one with its own binary, one
# without, and a copy of one of Sona's own.
os.makedirs(sm.SPEECHD_OWN_MODULES)
for name in ("sam-generic.conf", "microsoft-sapi5-generic.conf", "mine.conf", "orphan.conf",
             "espeak-ng.conf", "notes.txt"):
    open(os.path.join(sm.SPEECHD_OWN_MODULES, name), "w").close()
os.makedirs(sm.SPEECHD_OWN_BINARIES)
binary = os.path.join(sm.SPEECHD_OWN_BINARIES, "sd_mine")
open(binary, "w").close()
os.chmod(binary, os.stat(binary).st_mode | stat.S_IXUSR)

sm.speechd_refresh()
lines = user_lines()
check("a personal file is written for them", sm.SPEECHD_MARK in lines)
check("Sona's own engines are still named", 'AddModule "openevv" "/x/sd_openevv" "openevv.conf"' in lines)
check("the pack's engines are named through the generic module",
      'AddModule "sam-generic" "sd_generic" "sam-generic.conf"' in lines
      and 'AddModule "microsoft-sapi5-generic" "sd_generic" "microsoft-sapi5-generic.conf"' in lines)
check("an engine with its own program is named with it",
      f'AddModule "mine" "{binary}" "mine.conf"' in lines)
check("an engine without a program, and Sona's own copy, are not named twice",
      not any('"orphan"' in ln for ln in lines)
      and sum('"espeak-ng"' in ln for ln in lines) == 1)
check("the Speech page lists them",
      {"openevv", "espeak-ng", "sam-generic", "microsoft-sapi5-generic", "mine"}
      <= set(sm.speechd_engines()))

# A choice made on the Speech page keeps them.
sm.write_speechd({"DefaultRate": "20"})
lines = user_lines()
check("a speech choice keeps them", 'AddModule "sam-generic" "sd_generic" "sam-generic.conf"' in lines
      and "DefaultRate 20" in lines)

# A file the person made (the pack's installer copies the system one).
with open(sm.SPEECHD_USER, "w") as f:
    f.write(open(system).read() + "DefaultRate 33\n# my own note\n")
mine_before = user_lines()
check("their own file is recognised as theirs", sm.speechd_own_file())
sm.speechd_refresh()
lines = user_lines()
check("nothing of theirs changes", lines[:len(mine_before)] == mine_before)
check("the engines are named between Sona's two lines",
      sm.SPEECHD_BLOCK_START in lines and sm.SPEECHD_BLOCK_END in lines
      and 'AddModule "sam-generic" "sd_generic" "sam-generic.conf"' in lines)
check("it is still their own file", sm.speechd_own_file())
sm.speechd_refresh()
check("refreshing again changes nothing", user_lines() == lines)
os.remove(os.path.join(sm.SPEECHD_OWN_MODULES, "sam-generic.conf"))
sm.speechd_refresh()
lines = user_lines()
check("an engine taken away is no longer named",
      not any('"sam-generic"' in ln for ln in lines) and lines[:len(mine_before)] == mine_before)

# DECtalk PC: each engine dectalk-pc.nix makes has a name on the Speech
# page, and its voices are the card's speakers.
with open(os.path.join(TOP, "dectalk-pc.nix")) as f:
    nix = f.read()
block = nix[nix.index("passthru.modules = ["):]
modules = re.findall(r'"([^"]+)"', block[:block.index("];")])
check("dectalk-pc.nix makes sixteen engines", len(modules) == 16, str(modules))
check("each DECtalk PC engine has a name on the Speech page",
      all(sm.SPEECHD_ENGINES.get(n, "").startswith("DECtalk PC 4.") for n in modules),
      str([n for n in modules if n not in sm.SPEECHD_ENGINES]))
check("and the Speech page names no DECtalk PC engine that isn't made",
      {n for n in sm.SPEECHD_ENGINES if n.startswith("dtpc1-")} == set(modules))
voices = dict(sm.speechd_voices("dtpc1-46-us"))
check("DECtalk PC's voices are its speakers",
      len(voices) == 8 and voices.get("MALE1") == "Paul" and voices.get("FEMALE1") == "Betty",
      str(voices))
check("a voice type is called by its speaker",
      sm.speechd_voice_label("dtpc1-46-gr", "CHILD_FEMALE") == "Kit")

# A running Speech Dispatcher reads its settings again when its engines
# changed. systemctl and spd-say are stand-ins here: no real command runs.
unknown = []


class Commands:
    TimeoutExpired = subprocess.TimeoutExpired

    def __init__(self, active=True, loaded=(), answers=True):
        self.active, self.loaded, self.answers = active, list(loaded), answers
        self.ran = []

    def run(self, cmd, **_how):
        self.ran.append(list(cmd))
        done = subprocess.CompletedProcess
        if cmd == ["systemctl", "--user", "--quiet", "is-active", "speech-dispatcher.service"]:
            return done(cmd, 0 if self.active else 3, "", "")
        if cmd == ["spd-say", "-O"]:
            return done(cmd, 0, "OUTPUT MODULES\n" + "".join(n + "\n" for n in self.loaded)
                        if self.answers else "", "")
        if cmd == ["systemctl", "--user", "reload", "speech-dispatcher.service"]:
            return done(cmd, 0, "", "")
        unknown.append(list(cmd))
        return done(cmd, 127, "", "")

    def reloads(self):
        return sum(c[2:3] == ["reload"] for c in self.ran)


def reload_with(commands):
    sm.subprocess = commands
    try:
        return sm.speechd_reload_changed()
    finally:
        sm.subprocess = subprocess


os.remove(sm.SPEECHD_USER)       # no personal file: the system's settings count
shutil.rmtree(sm.SPEECHD_OWN_MODULES)
sm.SPEECHD_RELOADED = os.path.join(home, ".local", "state", "sona", "speechd-reloaded")
sona_engines = ('AddModule "openevv" "/x/sd_openevv" "openevv.conf"\n'
                'AddModule "espeak-ng" "sd_espeak-ng" "espeak-ng.conf"\n')
with open(system, "w") as f:
    f.write(sona_engines
            + 'AddModule "dtpc1-46-us" "/x/sd_dtpc1" "dtpc1-46-us.conf"\n'
            + 'AddModule "dtpc1-46-gr" "/x/sd_dtpc1" "dtpc1-46-gr.conf"\n')
c = Commands(active=False)
check("not running: left alone, and not started to ask it",
      reload_with(c) is False and c.reloads() == 0 and ["spd-say", "-O"] not in c.ran)
c = Commands(loaded=["openevv", "espeak-ng", "dtpc1-46-us", "dtpc1-46-gr"])
check("running with the engines its settings name: nothing is done",
      reload_with(c) is False and c.reloads() == 0)
c = Commands(loaded=["openevv", "espeak-ng", "espeak-ng-fallback"])
check("running without DECtalk PC, added since it started: it reads its settings again",
      reload_with(c) is True and c.reloads() == 1)
c = Commands(loaded=["openevv", "espeak-ng", "dtpc1-46-us"])
check("told once for these engines, it is not told again (one that didn't load)",
      reload_with(c) is False and c.reloads() == 0)
with open(system, "w") as f:
    f.write(sona_engines)
c = Commands(loaded=["openevv", "espeak-ng", "dtpc1-46-us", "dtpc1-46-gr"])
check("DECtalk PC taken away since it started: it reads its settings again",
      reload_with(c) is True and c.reloads() == 1)
with open(system, "a") as f:
    f.write('AddModule "dectalk-generic" "sd_generic" "dectalk-generic.conf"\n')
c = Commands(answers=False)
check("no answer from it: nothing is done", reload_with(c) is False and c.reloads() == 0)
with open(sm.SPEECHD_USER, "w") as f:
    f.write('AddModule "espeak-ng" "sd_espeak-ng" "espeak-ng.conf"\n'
            "# Set by Sona Manager's Speech category\n")
c = Commands(loaded=["espeak-ng"])
check("the personal settings file is the one compared, when there is one",
      reload_with(c) is False and c.reloads() == 0)
with open(sm.SPEECHD_USER, "w") as f:
    f.write("DefaultRate 20\n")
c = Commands(loaded=["espeak-ng"])
check("settings that name no engine: nothing is asked or done",
      reload_with(c) is False and c.ran == [])
check("no other command was run", unknown == [], str(unknown))
check("the real commands are back afterwards", sm.subprocess is subprocess)

print()
if failures:
    print(f"{len(failures)} failed")
    sys.exit(1)
print("All the speech engine checks passed.")

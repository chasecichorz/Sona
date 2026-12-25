#!/usr/bin/env python3
# Sounds shown on screen, for deaf and hard of hearing people (Sona Manager,
# Sound). In a scratch folder, with stand-ins for notify-send, the sound
# player and dconf:
#   - Captions are off unless switched on: no notice is shown then.
#   - Switched on, the log in, log out, USB and power sounds each show a
#     short notice in plain words, also while event sounds are off. Other
#     sounds (windows opening) show none.
#   - The visual bell: sona-settings shares Sona's setting with Marco's
#     own (visual-bell, and the frame flash), through share_setting, only
#     where the setting exists.
#   - Sona Manager's Sound list has both rows, and captions start off.
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time
import types

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-see-sounds-")
failed = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


BIN = os.path.join(TMP, "bin")
SHOWN = os.path.join(TMP, "shown")
PLAYED = os.path.join(TMP, "played")
os.makedirs(BIN)
for name, out in (("notify-send", SHOWN), ("paplay", PLAYED)):
    with open(os.path.join(BIN, name), "w") as f:
        f.write(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{out}"\n')
    os.chmod(os.path.join(BIN, name), 0o755)
# Event sounds off, as dconf says.
with open(os.path.join(BIN, "dconf"), "w") as f:
    f.write("#!/bin/sh\necho false\n")
os.chmod(os.path.join(BIN, "dconf"), 0o755)
HOME = os.path.join(TMP, "home")
os.makedirs(os.path.join(HOME, ".config", "sona"))
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local/state"),
                  SONA_NOTIFY_SEND=os.path.join(BIN, "notify-send"),
                  SONA_SOUND_PLAYER=os.path.join(BIN, "paplay"),
                  SONA_DCONF=os.path.join(BIN, "dconf"),
                  PATH=BIN + ":" + os.environ.get("PATH", "/usr/bin:/bin"))

loader = importlib.machinery.SourceFileLoader("sona_sounds", os.path.join(ROOT, "sona-sounds.py"))
spec = importlib.util.spec_from_loader("sona_sounds", loader)
snd = importlib.util.module_from_spec(spec)
loader.exec_module(snd)
check("the sounds switches file is the scratch one", snd.SWITCHES.startswith(HOME))


def shown():
    time.sleep(0.5)
    try:
        with open(SHOWN) as f:
            return f.read()
    except OSError:
        return ""


snd.play(["device-added"], wait=True)
check("captions are off unless switched on", shown() == "")

with open(snd.SWITCHES, "w") as f:
    json.dump({"captions": True}, f)
for events in (snd.LOGIN, ["device-added"], ["device-removed"], ["power-unplug"], snd.LOGOUT):
    snd.play(events, wait=True)
text = shown()
print(text.strip())
for words in ("You are logged in", "A USB device was plugged in", "A USB device was pulled out",
              "The power cable was pulled out", "Logging out"):
    check(f"switched on, the notice says: {words}", words in text)
check("the notices come from Sona", text.count("-a Sona") == 5)
check("event sounds off: nothing was played, but the notices were shown",
      not os.path.exists(PLAYED) and text)
os.remove(SHOWN)
snd.play(snd.WINDOW_OPEN, wait=True)
check("a window opening shows no notice", shown() == "")

# Sona Manager: both rows, captions off to begin with.
loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(ROOT, "sona-tools/sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
keys = [k for k, _, _ in m.SOUND_ROWS]
check("the Sound list has the visual bell and the captions", "visual-bell" in keys and "captions" in keys)
check("captions start off in Sona Manager as in the sound player",
      "captions" in m.SOUNDS_OFF_BY_DEFAULT and "captions" in snd.OFF_BY_DEFAULT)
check("the visual bell is one of the desktop's own sound settings", "visual-bell" in m.SOUND_SETTINGS)

# sona-settings: the visual bell is shared with Marco's.
gi = types.ModuleType("gi")
gi.require_version = lambda *a: None
repo = types.ModuleType("gi.repository")
repo.Gio = repo.GLib = types.SimpleNamespace()
gi.repository = repo
sys.modules["gi"], sys.modules["gi.repository"] = gi, repo
loader = importlib.machinery.SourceFileLoader("sona_settings", os.path.join(ROOT, "sona-tools/sona-settings"))
spec = importlib.util.spec_from_loader("sona_settings", loader)
s = importlib.util.module_from_spec(spec)
loader.exec_module(s)
shared = {}
s.share_setting = lambda path, value, source: shared.__setitem__(path, value)
s.run = lambda *a, **k: ""


def schema_defaults(group):
    import ast
    import xml.etree.ElementTree as ET
    root = ET.parse(os.path.join(ROOT, "sona-tools/org.sona.desktop.gschema.xml")).getroot()
    for schema in root.iter("schema"):
        if schema.get("id") == f"org.sona.desktop.{group}":
            out = {}
            for key in schema.iter("key"):
                text = key.find("default").text.strip()
                text = {"true": "True", "false": "False"}.get(text, text)
                try:
                    out[key.get("name")] = ast.literal_eval(text)
                except (ValueError, SyntaxError):
                    out[key.get("name")] = text.strip("'")
            return out
    raise KeyError(group)


class Value:
    def __init__(self, v):
        self.v = v

    def unpack(self):
        return self.v


class Group:
    def __init__(self, values):
        self.values = values
        self.props = types.SimpleNamespace(settings_schema=types.SimpleNamespace(
            has_key=lambda k: k in values))

    def get_value(self, key):
        return Value(self.values[key])


def look_with(bell):
    shared.clear()
    daemon = s.Daemon.__new__(s.Daemon)
    sound = schema_defaults("sound")
    if bell is None:
        del sound["visual-bell"]
    else:
        sound["visual-bell"] = bell
    daemon.groups = {"interface": Group(schema_defaults("interface")),
                     "mouse": Group(schema_defaults("mouse")), "sound": Group(sound)}
    daemon.xsettingsd = None
    daemon.start_xsettingsd = lambda path: None
    daemon.look()
    return dict(shared)


check("the visual bell starts off", schema_defaults("sound").get("visual-bell") is False)
got = look_with(True)
check("switched on, Marco's visual bell is on, with the frame flash",
      got.get("/org/mate/marco/general/visual-bell") == "true"
      and got.get("/org/mate/marco/general/visual-bell-type") == "'frame-flash'")
got = look_with(False)
check("switched off, Marco's visual bell is off",
      got.get("/org/mate/marco/general/visual-bell") == "false")
got = look_with(None)
check("with no such setting (MATE's), Marco's bell is left alone",
      "/org/mate/marco/general/visual-bell" not in got)

shutil.rmtree(TMP, ignore_errors=True)
if failed:
    print(f"{len(failed)} failed")
    sys.exit(1)
print("all passed")

#!/usr/bin/env python3
# Night light (Sona Manager, Display, Look; sona-tools/sona-settings), with
# stand-ins for xrandr and the settings, in a scratch folder:
#   - Off (as every account starts), the screens' colors are never touched.
#   - In its hours, every connected screen is made warmer; at the end of
#     them, its own colors come back; hours past midnight work.
#   - The warmer the choice, the less blue; the screen's own is 6500 K.
#   - Nothing is set again and again while nothing changed.
#   - Sona Manager says the rows in plain words.
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import types

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-night-")
HOME = os.path.join(TMP, "home")
os.makedirs(HOME)
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local/state"), XDG_RUNTIME_DIR=TMP)
failed = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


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

XRANDR = ("Screen 0: minimum 8 x 8, current 3840 x 1080, maximum 32767 x 32767\n"
          "DP-1 connected primary 1920x1080+0+0 (normal left inverted right) 527mm x 296mm\n"
          "   1920x1080     60.00*+\n"
          "HDMI-1 connected 1920x1080+1920+0 (normal left inverted right) 527mm x 296mm\n"
          "DP-2 disconnected (normal left inverted right x axis y axis)\n")
calls = []
s.run = lambda cmd, **k: XRANDR if cmd == ["xrandr"] else ""
s.ok = lambda cmd, **k: calls.append(cmd) or True
s.log = lambda *a: None

check("the connected screens are found", s.connected_outputs(XRANDR) == ["DP-1", "HDMI-1"])
check("6500 K is the screen's own colors", s.night_gamma(6500) == (1.0, 1.0, 1.0))
warm, warmer = s.night_gamma(5000), s.night_gamma(3000)
check("warmer means less blue and less green",
      warmer[2] < warm[2] < 1.0 and warmer[1] < warm[1] < 1.0 and warm[0] == warmer[0] == 1.0)
check("between two points, in between", s.night_gamma(3250)[2] == round((0.43 + 0.53) / 2, 2))
check("off is never on", not any(s.night_now("off", h, 20, 7) for h in range(24)))
check("always is always on", all(s.night_now("always", h, 20, 7) for h in range(24)))
check("8 PM to 7 AM: on at 23 and 3, off at 7 and 12",
      s.night_now("night", 23, 20, 7) and s.night_now("night", 3, 20, 7)
      and not s.night_now("night", 7, 20, 7) and not s.night_now("night", 12, 20, 7))


class Value:
    def __init__(self, v):
        self.v = v

    def unpack(self):
        return self.v


class Group:
    def __init__(self, values):
        self.values = values

    def get_value(self, key):
        return Value(self.values[key])


night = {"when": "off", "warmth": 4000, "from-hour": 20, "to-hour": 7}
daemon = s.Daemon.__new__(s.Daemon)
daemon.groups = {"night-light": Group(night)}
daemon.night = None
hour = [21]
s.time = types.SimpleNamespace(localtime=lambda *a: types.SimpleNamespace(tm_hour=hour[0]))

daemon.night_light()
daemon.night_light(again=True)
check("off, the screens' colors are never touched", calls == [])

night["when"] = "night"
daemon.night_light()
want = "%g:%g:%g" % s.night_gamma(4000)
check("at 9 PM with Evenings and nights, both screens are made warmer",
      calls == [["xrandr", "--output", o, "--gamma", want] for o in ("DP-1", "HDMI-1")])
calls.clear()
daemon.night_light()
check("nothing is set again while nothing changed", calls == [])
daemon.night_light(again=True)
check("every ten minutes it is set again, in case the screens were set up anew", len(calls) == 2)
calls.clear()
hour[0] = 8
daemon.night_light()
check("at 8 AM the screens' own colors come back",
      calls == [["xrandr", "--output", o, "--gamma", "1:1:1"] for o in ("DP-1", "HDMI-1")])
calls.clear()
daemon.night_light(again=True)
check("and are then left alone", calls == [])
night["when"] = "always"
daemon.night_light()
check("Always on, even in the morning", len(calls) == 2)

# Sona Manager's words.
loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(ROOT, "sona-tools/sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)


class Night:
    def __init__(self, values):
        self.values = values

    def get_string(self, key):
        return self.values[key]

    def get_int(self, key):
        return self.values[key]


check("the night light rows are in the Look list",
      {"night-when", "night-warmth"} <= {k for k, _ in m.LOOK_ROWS})
check("Night light says its hours",
      m.night_words("night-when", Night({"when": "night", "from-hour": 20, "to-hour": 7}))
      == "Evenings and nights, 8 PM to 7 AM")
check("Night light off says Off", m.night_words("night-when", Night({"when": "off"})) == "Off")
check("the warmth is said in words", m.night_words("night-warmth", Night({"warmth": 3000})) == "Very warm")
check("midnight and noon are said so", m.hour_words(0) == "midnight" and m.hour_words(12) == "noon")
os.environ["XDG_CURRENT_DESKTOP"] = "MATE"
check("outside the Sona desktop there are no night light rows", m.night_settings() is None)

shutil.rmtree(TMP, ignore_errors=True)
if failed:
    print(f"{len(failed)} failed")
    sys.exit(1)
print("all passed")

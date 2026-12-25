#!/usr/bin/env python3
# A whole look in one choice, and the scaling rows (Sona Manager, Display,
# Look, "Whole look", "Make everything bigger", "Text scale", "Pointer";
# sona-tools/sona: WHOLE_LOOKS). In a scratch folder, with made-up themes:
#   - Only the whole looks whose themes are all installed are offered.
#   - The settings are named by their whole look, or "a mix of your own".
#   - Choosing one sets buttons and menus, icons and window borders
#     together, and the light or dark setting where there is one (Sona's
#     own settings), and leaves it out where there is none (MATE).
#   - sona-settings tells programs light or dark (GNOME's color-scheme,
#     which web browsers and GTK 4 programs read), through share_setting,
#     so a person's own choice in GNOME is never written over.
import atexit
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import types

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="whole-look-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
HOME = os.path.join(scratch, "home")
SHARE = os.path.join(scratch, "share")
os.makedirs(HOME)
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local/state"),
                  XDG_DATA_HOME=os.path.join(HOME, ".local/share"),
                  XDG_DATA_DIRS=SHARE, XDG_RUNTIME_DIR=scratch)

failed = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


def theme(name, gtk=True, window=True):
    base = os.path.join(SHARE, "themes", name)
    if gtk:
        os.makedirs(os.path.join(base, "gtk-3.0"), exist_ok=True)
        open(os.path.join(base, "gtk-3.0", "gtk.css"), "w").close()
    if window:
        os.makedirs(os.path.join(base, "metacity-1"), exist_ok=True)


def icons(name):
    base = os.path.join(SHARE, "icons", name)
    os.makedirs(base, exist_ok=True)
    with open(os.path.join(base, "index.theme"), "w") as f:
        f.write(f"[Icon Theme]\nName={name}\nDirectories=48x48/apps\n")


# Everything but BlackMATE's buttons and menus: the dark look is not
# offered. (HighContrast and HighContrastInverse buttons and menus are part
# of GTK itself, with no folder.)
for name in ("Windows XP Luna", "Menta"):
    theme(name)
theme("BlackMATE", gtk=False)
theme("HighContrast", gtk=False)
theme("HighContrastInverse", gtk=False)
for name in ("Windows XP", "menta", "mate", "HighContrast"):
    icons(name)

loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(TOP, "sona-tools/sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

offered = [name for _, name, _ in m.whole_looks()]
print("offered:", offered)
check("the Windows XP, light and both high contrast looks are offered",
      offered == ["Windows XP", "Light", "High contrast, black on white",
                  "High contrast, white on black"])
check("a look whose theme is missing is not offered", "Dark" not in offered)
check("the first row of the Look list is the whole look", m.LOOK_ROWS[0][0] == "whole-look")


class Schema:
    def __init__(self, keys):
        self.keys = keys

    def has_key(self, key):
        return key in self.keys


class SonaSettings:
    """A stand-in for Gio.Settings of org.sona.desktop.interface."""

    def __init__(self, values, keys):
        self.values = dict(values)
        self.props = types.SimpleNamespace(settings_schema=Schema(keys))

    def get_string(self, key):
        return self.values[key]

    def set_string(self, key, value):
        assert self.props.settings_schema.has_key(key), f"no setting {key}"
        self.values[key] = value


xp = dict(m.WHOLE_LOOKS[0][2])
sona = SonaSettings(xp, set(xp) | {"font-name"})
check("Sona's first look is called Windows XP", m.whole_look_now(sona.get_string) == "Windows XP")
sona.set_string("icon-theme", "menta")
check("a mix of the person's own has no whole look's name", m.whole_look_now(sona.get_string) == "")

looks = dict((n, v) for _, n, v in m.WHOLE_LOOKS)
m.set_whole_look(sona, looks["High contrast, white on black"])
check("choosing a whole look sets the three theme settings together",
      (sona.values["gtk-theme"], sona.values["icon-theme"], sona.values["window-theme"])
      == ("HighContrastInverse", "HighContrast", "HighContrastInverse"))
check("a dark whole look asks programs for their dark style",
      sona.values["color-scheme"] == "prefer-dark")
check("the whole look is named afterwards",
      m.whole_look_now(sona.get_string) == "High contrast, white on black")

# MATE: no light or dark setting there (MateLook); the rest is set.
mate = SonaSettings(xp, set(m.THEME_KEYS))
m.set_whole_look(mate, looks["Light"])
check("in MATE, the themes are set and the missing light or dark setting is left out",
      mate.values["gtk-theme"] == "Menta" and mate.values["color-scheme"] == "default")

# Make everything bigger, and the text scale (Display, Look): their words,
# and that they are only offered where the settings have them.
check("the scaling rows are in the Look list",
      {"window-scaling-factor", "font-dpi"} <= {k for k, _ in m.LOOK_ROWS})
check("scaling 0 is said as Automatic", m.scale_name("window-scaling-factor", 0) == "Automatic")
check("scaling 2 is said as Twice as big",
      m.scale_name("window-scaling-factor", 2) == "Twice as big")
check("text at 96 dots per inch, or 0, is normal",
      m.scale_name("font-dpi", 96.0) == m.scale_name("font-dpi", 0.0) == "Normal, 100 percent")
check("text at 144 dots per inch is 150 percent", m.scale_name("font-dpi", 144.0) == "150 percent")
check("an unusual text scale is still said as a percentage",
      m.scale_name("font-dpi", 110.0) == "115 percent")
check("Sona's own settings have the scaling rows",
      m.has_setting(SonaSettings({}, {"window-scaling-factor", "font-dpi"}), "font-dpi"))
check("MATE's settings (MateLook) have no scaling rows here",
      not m.has_setting(m.MateLook(None, None), "font-dpi"))

# The pointer (Display, Look, Pointer): installed pointers only, in words.
for name in ("Bibata-Modern-Amber", "Adwaita"):
    os.makedirs(os.path.join(SHARE, "icons", name, "cursors"), exist_ok=True)
check("the pointer row is in the Look list", "cursor-theme" in {k for k, _ in m.LOOK_ROWS})
pointers = m.pointer_choices()
check("only icon themes with pointers are offered as pointers",
      pointers == ["Adwaita", "Bibata-Modern-Amber"])
check("a pointer is said by its color", m.pointer_name("Bibata-Modern-Amber") == "Bibata, amber, rounded")
check("no pointer chosen is the standard one", m.pointer_name("") == "the standard one")

# sona-settings: light or dark goes to GNOME's color-scheme, by share_setting.
gi = types.ModuleType("gi")
gi.require_version = lambda *a: None
repo = types.ModuleType("gi.repository")
repo.Gio = repo.GLib = types.SimpleNamespace()
gi.repository = repo
sys.modules["gi"], sys.modules["gi.repository"] = gi, repo
loader = importlib.machinery.SourceFileLoader("sona_settings", os.path.join(TOP, "sona-tools/sona-settings"))
spec = importlib.util.spec_from_loader("sona_settings", loader)
s = importlib.util.module_from_spec(spec)
loader.exec_module(s)

shared = {}
s.share_setting = lambda path, value, source: shared.__setitem__(path, value)
s.run = lambda *a, **k: ""


def schema_defaults(group):
    """The real defaults of one group of Sona's settings, from the schema."""
    import ast
    import xml.etree.ElementTree as ET
    root = ET.parse(os.path.join(TOP, "sona-tools/org.sona.desktop.gschema.xml")).getroot()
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
        self.props = types.SimpleNamespace(settings_schema=Schema(set(values)))

    def get_value(self, key):
        if key not in self.values:
            raise KeyError(key)
        return Value(self.values[key])


def look_with(scheme):
    shared.clear()
    daemon = s.Daemon.__new__(s.Daemon)
    interface = schema_defaults("interface")
    interface.update({"gtk-theme": "HighContrastInverse", "icon-theme": "HighContrast",
                      "window-theme": "HighContrastInverse", "window-scaling-factor": 1})
    if scheme is None:
        del interface["color-scheme"]
    else:
        interface["color-scheme"] = scheme
    daemon.groups = {"interface": Group(interface),
                     "mouse": Group(schema_defaults("mouse")),
                     "sound": Group(schema_defaults("sound"))}
    daemon.xsettingsd = None
    daemon.start_xsettingsd = lambda path: None
    daemon.look()
    return shared


got = look_with("prefer-dark")
check("sona-settings tells programs to use their dark style",
      got.get("/org/gnome/desktop/interface/color-scheme") == "'prefer-dark'")
got = look_with(None)
check("with no light or dark setting (MATE's settings), nothing is said about it",
      "/org/gnome/desktop/interface/color-scheme" not in got)

if failed:
    print(f"{len(failed)} failed")
    sys.exit(1)
print("all passed")

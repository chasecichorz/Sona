#!/usr/bin/env python3
# The accent color (Sona Manager, Display, Look, Accent color;
# sona-tools/sona-settings), in a scratch home folder:
#   - The theme's own (as every account starts): no style file is made.
#   - A color: Sona's few lines go into ~/.config/gtk-3.0/gtk.css, and
#     what the person wrote there themselves stays, before and after.
#   - Another color changes only Sona's lines; the theme's own takes them
#     out again, and the person's lines are as they were.
#   - The newer programs are told too: GNOME's accent-color, through
#     share_setting (never over a GNOME choice of the person's own).
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import types

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-accent-")
CONFIG = os.path.join(TMP, "config")
os.environ.update(HOME=TMP, XDG_CONFIG_HOME=CONFIG, XDG_RUNTIME_DIR=TMP,
                  XDG_STATE_HOME=os.path.join(TMP, "state"))
CSS = os.path.join(CONFIG, "gtk-3.0", "gtk.css")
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


def css():
    try:
        with open(CSS) as f:
            return f.read()
    except OSError:
        return None


s.write_accent_css("default")
check("the theme's own color makes no style file", css() is None)
s.write_accent_css("green")
check("a color makes the style file with Sona's lines", "#3a944a" in (css() or ""))
s.write_accent_css("default")
check("back to the theme's own, the file Sona made goes again", css() is None)

OWN = "/* my own */\n.titlebar { padding: 2px; }\n"
with open(CSS, "w") as f:
    f.write(OWN)
s.write_accent_css("orange")
text = css()
check("a color is added after the person's own lines", text.startswith(OWN) and "#ed5b00" in text)
s.write_accent_css("purple")
text = css()
check("another color changes only Sona's lines",
      text.startswith(OWN) and "#9141ac" in text and "#ed5b00" not in text
      and text.count(s.ACCENT_START) == 1)
s.write_accent_css("default")
check("the theme's own again leaves the person's file as they wrote it", css() == OWN)

# The newer programs: GNOME's accent-color, by share_setting.
shared = {}
s.share_setting = lambda path, value, source: shared.__setitem__(path, value)
s.run = lambda *a, **k: ""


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


def defaults(group):
    import ast
    import xml.etree.ElementTree as ET
    root = ET.parse(os.path.join(ROOT, "sona-tools/org.sona.desktop.gschema.xml")).getroot()
    for schema in root.iter("schema"):
        if schema.get("id") == f"org.sona.desktop.{group}":
            out = {}
            for key in schema.iter("key"):
                t = key.find("default").text.strip()
                t = {"true": "True", "false": "False"}.get(t, t)
                try:
                    out[key.get("name")] = ast.literal_eval(t)
                except (ValueError, SyntaxError):
                    out[key.get("name")] = t.strip("'")
            return out
    raise KeyError(group)


check("every account starts with the theme's own", defaults("interface")["accent-color"] == "default")
interface = defaults("interface")
interface["accent-color"] = "teal"
daemon = s.Daemon.__new__(s.Daemon)
daemon.groups = {"interface": Group(interface), "mouse": Group(defaults("mouse")),
                 "sound": Group(defaults("sound"))}
daemon.xsettingsd = None
daemon.start_xsettingsd = lambda path: None
daemon.look()
check("newer programs are told: GNOME's accent-color is teal",
      shared.get("/org/gnome/desktop/interface/accent-color") == "'teal'")
check("and older ones get it in their style file", "#2190a4" in (css() or ""))

loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(ROOT, "sona-tools/sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
check("Sona Manager offers the same colors as sona-settings knows",
      {c for c, _ in m.ACCENT_CHOICES} == set(s.ACCENTS) | {"default"})
check("the accent row is in the Look list", "accent-color" in {k for k, _ in m.LOOK_ROWS})

shutil.rmtree(TMP, ignore_errors=True)
if failed:
    print(f"{len(failed)} failed")
    sys.exit(1)
print("all passed")

#!/usr/bin/env python3
# The Sona desktop's look is shared with GNOME's, Metacity's and Marco's settings at login, so programs
# that read those look the same (sona-tools/sona-settings: share_setting). Where Sona is one
# desktop among others (Arch), a person's own GNOME theme, icons or font must never be
# overwritten. This checks the rule against a stand-in for the settings store (dconf), in a
# scratch home folder:
#   nobody set it            -> Sona's value is written
#   it holds Sona's last one -> Sona's new value is written
#   the person set their own -> left alone, at every login
#   the person then changes the Sona setting in Sona Manager -> written (they asked for it)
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
scratch = tempfile.mkdtemp(prefix="shared-settings-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
HOME = os.path.join(scratch, "home")
os.makedirs(HOME)
os.environ.update(HOME=HOME, XDG_STATE_HOME=os.path.join(HOME, ".local/state"),
                  XDG_RUNTIME_DIR=scratch)

# sona-settings needs GTK's Python modules only for its windows; a stand-in is enough here.
gi = types.ModuleType("gi")
gi.require_version = lambda *a: None
repo = types.ModuleType("gi.repository")
repo.Gio = repo.GLib = types.SimpleNamespace()
gi.repository = repo
sys.modules["gi"], sys.modules["gi.repository"] = gi, repo

loader = importlib.machinery.SourceFileLoader("sona_settings", os.path.join(TOP, "sona-tools/sona-settings"))
spec = importlib.util.spec_from_loader("sona_settings", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
assert m.SHARED_RECORD.startswith(HOME), "the record is not the scratch one"

# The settings store: path -> value as "dconf read" prints it ("" when unset).
store = {}
written = []
m.run = lambda argv, *a, **k: (store.get(argv[2], "") + "\n") if argv[:2] == ["dconf", "read"] else ""


def fake_write(path, value):
    store[path] = value
    written.append(path)


m.dconf_write = fake_write
m.log = lambda *words: None
failed = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


THEME = "/org/gnome/desktop/interface/gtk-theme"
FONT = "/org/gnome/desktop/interface/font-name"

# 1. Nobody set it: Sona's is written.
m.share_setting(THEME, "'Sona'", "Sona")
check("unset: Sona's value is written", store.get(THEME) == "'Sona'")

# 2. It holds what Sona wrote, and the person picks another look in Sona Manager: written.
m.share_setting(THEME, "'Sona-dark'", "Sona-dark")
check("Sona's own earlier value: the new one is written", store.get(THEME) == "'Sona-dark'")

# 3. The person sets their own in GNOME: left alone, now and at the next logins.
store[THEME] = "'Adwaita-dark'"
written.clear()
for _ in range(3):
    m.share_setting(THEME, "'Sona-dark'", "Sona-dark")
check("the person's own GNOME theme is left alone at every login",
      store.get(THEME) == "'Adwaita-dark'" and not written)

# 4. Then they change the Sona setting in Sona Manager: they asked for it, so it is written.
m.share_setting(THEME, "'HighContrast'", "HighContrast")
check("a change in Sona Manager is written over it", store.get(THEME) == "'HighContrast'")

# 5. A person who had their own font before Sona's first login keeps it.
store[FONT] = "'Cantarell 14'"
m.share_setting(FONT, "'Sans 11'", "Sans 11")
m.share_setting(FONT, "'Sans 11'", "Sans 11")
check("a font set before Sona's first login is kept", store.get(FONT) == "'Cantarell 14'")

# 6. Nothing is written when it already holds Sona's value.
written.clear()
m.share_setting(THEME, "'HighContrast'", "HighContrast")
check("no write when it already holds the value", not written)

if failed:
    sys.exit(f"shared-settings-test: {len(failed)} failed")
print("shared-settings-test: all passed")

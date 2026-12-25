#!/usr/bin/env python3
# The Sona Main Menu's search finds Sona Manager's categories by everyday
# words (sona-tools/sona-menu: manager_topics, read from MANAGER_TOPICS in
# sona-tools/sona without running it). With a stand-in for GLib's list of
# programs (none), in a scratch folder:
#   - Every Sona Manager category is there, said as "..., in Sona Manager".
#   - Everyday words find the right one first, and Enter would open Sona
#     Manager on it (sona gui --tab ID).
#   - They are only in the search: the classic menu's Programs and
#     Settings are made of programs, and stay so.
#   - No Sona Manager to be found: the menu still works, without them.
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import types

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-menu-topics-")
os.environ.update(HOME=TMP, XDG_CONFIG_HOME=os.path.join(TMP, ".config"),
                  SONA_MANAGER_FILE=os.path.join(ROOT, "sona-tools/sona"))
failed = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failed.append(what)


gi = types.ModuleType("gi")
gi.require_version = lambda *a: None
repo = types.ModuleType("gi.repository")
repo.Gio = types.SimpleNamespace(AppInfo=types.SimpleNamespace(get_all=lambda: []))
gi.repository = repo
sys.modules["gi"], sys.modules["gi.repository"] = gi, repo


def load(name):
    module = name.replace("-", "_")
    loader = importlib.machinery.SourceFileLoader(module, os.path.join(ROOT, "sona-tools", name))
    spec = importlib.util.spec_from_loader(module, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


menu = load("sona-menu")
manager = load("sona")
items = menu.load_items()
topics = [i for i in items if i.name.endswith(", in Sona Manager")]
check("every Sona Manager category is in the menu's search",
      len(topics) == len(manager.MANAGER_TOPICS) > 30)


def first(words):
    found = menu.search(items, words)
    return found[0] if found else None


for words, title, tab in (("night light", "Display", "display"),
                          ("uninstall", "Installed Programs", "installed"),
                          ("dark mode", "Display", "display"),
                          ("captions", "Sound", "sound"),
                          ("bluetooth", "Bluetooth", "bluetooth")):
    got = first(words)
    check(f'"{words}" finds {title} first, and opens Sona Manager there',
          got is not None and got.name == f"{title}, in Sona Manager"
          and got.command == ["sona", "gui", "--tab", tab])
programs, settings = menu.classic_tree(items)
in_tree = [i for _, _, group in programs for i in group] + settings
check("the classic menu's Programs and Settings have no Sona Manager categories",
      not any(i.name.endswith(", in Sona Manager") for i in in_tree))

menu._TOPICS = None
os.environ["SONA_MANAGER_FILE"] = os.path.join(TMP, "no-such-file")
check("with no Sona Manager, the menu still loads, without its categories",
      not any(i.name.endswith(", in Sona Manager") for i in menu.load_items()))

if failed:
    print(f"{len(failed)} failed")
    sys.exit(1)
print("all passed")

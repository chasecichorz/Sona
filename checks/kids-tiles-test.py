#!/usr/bin/env python3
"""checks/kids-tiles-test.py: choosing a child's Sona Kids tiles without a
terminal. Sona Manager's Family page reads and saves them through
"sona kids tiles NAME [save | reset]", which root runs as the child, and
sona-kids itself does the reading and writing ("sona-kids tiles").

What is checked:
  - sona-kids: Sona's tiles come from /etc/sona/kids.json, or the built-in
    ones; the child's own list wins over them; "tiles" says both as JSON;
    "tiles save" writes the child's own list in one step and refuses an
    empty list, too many tiles, a colour or words that are not right;
    "tiles reset" takes the own list away.
  - Sona Manager: a menu entry's Exec line loses its field codes; two
    tiles are the same when their program is; and do_kids_tiles refuses
    when it is not root or the account is not a kids account, and runs
    sona-kids as the child (the child's user and group, no other groups,
    the child's home folder), never as root.

    python3 checks/kids-tiles-test.py [SONA]   (part of the programs check)
"""
import importlib.machinery
import importlib.util
import io
import json
import os
import pwd
import runpy
import subprocess
import sys
import tempfile
import types
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
sys.dont_write_bytecode = True


# sona-kids is a GTK program; what is checked here needs none of GTK, so a
# stand-in for gi lets it load where GTK is not installed.
class _Anything:
    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return _Anything


gi = types.ModuleType("gi")
gi.require_version = lambda *args: None
repo = types.ModuleType("gi.repository")
for name in ("Gdk", "GLib", "Gtk", "Pango"):
    setattr(repo, name, _Anything())
gi.repository = repo
sys.modules["gi"] = gi
sys.modules["gi.repository"] = repo

loader = importlib.machinery.SourceFileLoader(
    "sona_kids", os.path.join(TOP, "sona-tools", "sona-kids"))
kids = importlib.util.module_from_spec(importlib.util.spec_from_loader("sona_kids", loader))
loader.exec_module(kids)

failures = 0


def check(ok, what, detail=""):
    global failures
    if not ok:
        failures += 1
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""),
          flush=True)


folder = tempfile.mkdtemp(prefix="kids-tiles-test-")
home = os.path.join(folder, "home")
os.makedirs(home)
os.environ["HOME"] = home
os.environ.pop("XDG_CONFIG_HOME", None)
own = os.path.join(home, ".config", "sona", "kids-tiles.json")
check(kids.own_tiles_path() == own, "the child's own list is ~/.config/sona/kids-tiles.json")

# ----- Sona's tiles -----
kids.SYSTEM_CONFIG = os.path.join(folder, "missing.json")
check(kids.sona_tiles() == kids.DEFAULT_TILES, "with no /etc/sona/kids.json, the built-in tiles")
system = os.path.join(folder, "kids.json")
with open(system, "w") as f:
    json.dump({"parent": "adult", "tiles": [
        {"label": "Draw", "command": "tuxpaint"},
        {"label": "No program"},
        {"label": "Music", "command": "sona-kids music"}]}, f)
kids.SYSTEM_CONFIG = system
check([t["label"] for t in kids.sona_tiles()] == ["Draw", "Music"],
      "Sona's tiles come from /etc/sona/kids.json, without a tile that has no program",
      repr(kids.sona_tiles()))
check(kids.tiles() == kids.sona_tiles(), "with no own list, the child has Sona's tiles")


def run(args, given=""):
    out, err = io.StringIO(), io.StringIO()
    with patch.object(sys, "stdin", io.StringIO(given)), redirect_stdout(out), \
            redirect_stderr(err):
        code = kids.tiles_command(args)
    return code, out.getvalue(), err.getvalue()


code, out, _ = run([])
said = json.loads(out)
check(code == 0 and said["own"] is None and [t["label"] for t in said["sona"]] == ["Draw", "Music"],
      "sona-kids tiles says there is no own list, and Sona's tiles", out)

# ----- saving -----
code, out, err = run(["save"], json.dumps([
    {"label": " Calculator ", "command": ["gnome-calculator"], "icon": "accessories-calculator",
     "color": "#00838f", "extra": "left out"},
    {"label": "Draw", "command": "tuxpaint"}]))
check(code == 0, "sona-kids tiles save takes a list", err)
with open(own) as f:
    written = json.load(f)
check(written == [{"label": "Calculator", "command": "gnome-calculator",
                   "icon": "accessories-calculator", "color": "#00838f"},
                  {"label": "Draw", "command": "tuxpaint"}],
      "it writes the child's own list: words trimmed, a list of words made a command, "
      "anything else left out", repr(written))
check(not os.path.exists(own + ".new"), "and leaves no half-written file beside it")
check([t["label"] for t in kids.tiles()] == ["Calculator", "Draw"],
      "the child's own list wins over Sona's")
code, out, _ = run([])
said = json.loads(out)
check([t["label"] for t in said["own"]] == ["Calculator", "Draw"],
      "sona-kids tiles says the own list", out)

for given, what in (
        ("[]", "an empty list (the child would have nothing to open)"),
        (json.dumps([{"label": "A", "command": "a"}] * 31), "more than 30 tiles"),
        (json.dumps([{"label": "A", "command": "a", "color": "red; x"}]), "a colour that isn't one"),
        (json.dumps([{"label": "A\nB", "command": "a"}]), "a name of two lines"),
        (json.dumps([{"label": "A"}]), "a tile with no program"),
        (json.dumps([{"label": "A", "command": "   "}]), "a program of only spaces"),
        (json.dumps([{"label": "A", "command": 5}]), "a program that is not words"),
        ("not json", "something that is not a list of tiles")):
    code, _, err = run(["save"], given)
    with open(own) as f:
        kept = json.load(f)
    check(code == 1 and err.strip() and [t["label"] for t in kept] == ["Calculator", "Draw"],
          f"save refuses {what}, says why, and keeps the list", err)

# ----- Sona's tiles back -----
code, out, _ = run(["reset"])
check(code == 0 and not os.path.exists(own) and json.loads(out)["own"] is None,
      "sona-kids tiles reset takes the own list away")
code, _, _ = run(["reset"])
check(code == 0, "and again, with none there, is fine")
code, _, err = run(["other"])
check(code == 2 and "tiles save" in err, "anything else says how it is used")

# ----- Sona Manager's side -----
cli = runpy.run_path(os.path.join(TOP, "sona-tools", "sona"))["cli"]
manager = cli.__globals__
ex = manager["exec_command"]
for line, want in (("gnome-calculator %U", "gnome-calculator"),
                   ("tuxpaint --fullscreen %f", "tuxpaint --fullscreen"),
                   ('env A=1 "my game" --file=%u', "env A=1 'my game' --file="),
                   ("printf 100%%", "printf 100%"),
                   ("%U", ""), ("", ""), ('bad "quote', "")):
    check(ex(line) == want, f"Exec {line!r} becomes {want!r}", repr(ex(line)))
words = manager["tile_words"]
check(words({"command": "tuxpaint  --x"}) == words({"command": ["tuxpaint", "--x"]}),
      "a tile's program is the same written as words or as a list")

do = manager["do_kids_tiles"]


def refused(what, **kw):
    try:
        do("conner", None)
    except RuntimeError as e:
        return str(e)
    return ""


with patch("os.geteuid", return_value=1000):
    check("root" in refused("not root"), "do_kids_tiles needs root")
with patch("os.geteuid", return_value=0), \
        patch.dict(manager, {"kids_users": lambda: [], "kids_accounts": lambda: {}}):
    check("not a kids account" in refused("no kid"), "and a kids account")

child = pwd.struct_passwd(("conner", "x", 1234, 1234, "Conner", "/home/conner", "/bin/sh"))
ran = []


def fake_run(argv, **kw):
    ran.append((argv, kw))
    if kw.get("input", "").startswith("bad"):
        return subprocess.CompletedProcess(argv, 1, "", "(sona-kids:1): Gtk-WARNING noise\n"
                                           "Choose at least one tile.\n")
    return subprocess.CompletedProcess(argv, 0, "warming up\n{\"own\": null, \"sona\": []}\n", "")


with patch("os.geteuid", return_value=0), \
        patch.dict(manager, {"kids_users": lambda: ["conner"], "kids_accounts": lambda: {}}), \
        patch.object(pwd, "getpwnam", return_value=child), \
        patch("shutil.which", return_value="/run/current-system/sw/bin/sona-kids"), \
        patch("subprocess.run", side_effect=fake_run):
    got = do("conner", None)
    check(got == '{"own": null, "sona": []}', "it gives back what sona-kids says", got)
    argv, kw = ran[-1]
    check(argv == ["/run/current-system/sw/bin/sona-kids", "tiles"], "it asks sona-kids tiles",
          repr(argv))
    check(kw.get("user") == 1234 and kw.get("group") == 1234 and kw.get("extra_groups") == [],
          "as the child: the child's user and group, and no other groups", repr(kw))
    check(kw["env"].get("HOME") == "/home/conner" and kw["env"].get("USER") == "conner"
          and "XDG_CONFIG_HOME" not in kw["env"] and kw.get("cwd") == "/",
          "in the child's home folder, with nothing of root's around it", repr(kw["env"]))
    do("conner", "save", '[{"label": "A", "command": "a"}]')
    argv, kw = ran[-1]
    check(argv[-1] == "save" and kw.get("input", "").startswith("[{"),
          "save hands the list to sona-kids on its input")
    try:
        do("conner", "save", "bad")
        error = ""
    except RuntimeError as e:
        error = str(e)
    check(error == "Choose at least one tile.",
          "when sona-kids refuses, its reason is said, not GTK's warnings", error)
with patch("os.geteuid", return_value=0), \
        patch.dict(manager, {"kids_users": lambda: ["conner"], "kids_accounts": lambda: {}}), \
        patch.object(pwd, "getpwnam", return_value=child), \
        patch("shutil.which", return_value=None):
    check("not on this computer yet" in refused("no sona-kids"),
          "without sona-kids it says Sona Kids is not there yet")

print(f"\n{failures} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

#!/usr/bin/env python3
"""checks/offline-parts-test.py [SONA-FOLDER]

What the big disc must carry so that Sona installs without the internet
(installer/offline-parts.py), with small made-up recipes: which parts an
installation makes itself, and that all that goes into those is found, and
nothing else. And that the computers it is worked out for (offline-install.nix)
have every kind of hardware that the installer sets up. (What the installer
writes for them: checks/without-window-test.py.)"""

import functools
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

TOP = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(TOP, "installer", "offline-parts.py")
FOLDER = tempfile.TemporaryDirectory(prefix="sona-offline-")     # gone when the test ends
STORE = FOLDER.name
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


def text(words):
    return json.dumps(words)        # as Nix quotes it, for these letters


def recipe(name, parts=(), outputs=("out",), here=False, old=False, download=False, mark=""):
    """Writes one, as Nix does, and gives its path. PARTS: (recipe, output...);
    HERE: NixOS never fetches it, said in the OLD way or in today's."""
    path = os.path.join(STORE, f"{len(os.listdir(STORE)):032d}-{name}.drv")
    told = {} if not here else {"allowSubstitutes": "" if old else False}
    told = {**told, "name": name, "mark": mark} if old else {"__json": json.dumps({**told, "name": name, "mark": mark})}
    lists = [
        ",".join(f"({text(o)},{text(path[:-4] + ('' if o == 'out' else '-' + o))},"
                 + ('"sha256","00")' if download else '"","")') for o in outputs),
        ",".join(f"({text(p)},[{','.join(map(text, wanted))}])" for p, *wanted in parts),
        text("/nix/store/a-builder.sh")]
    with open(path, "w") as f:
        f.write(f"Derive([{lists[0]}],[{lists[1]}],[{lists[2]}],\"x86_64-linux\",\"/bin/sh\",[\"-e\"],["
                + ",".join(f"({text(k)},{text(v)})" for k, v in sorted(told.items())) + "])")
    return path


def ask(*systems):
    done = subprocess.run([sys.executable, "-I", PROGRAM], input=json.dumps(systems), capture_output=True, text=True)
    return done, {(os.path.basename(p)[33:-4], o) for p, o, _ in json.loads(done.stdout)} if done.returncode == 0 else set()


print("What an installation needs:")
compiler_source = recipe("compiler-source", download=True)
compiler = recipe("compiler", [(compiler_source, "out")])
editor_source = recipe("source", download=True)
editor = recipe("editor", [(compiler, "out"), (editor_source, "out")], outputs=("out", "man", "doc"))
library = recipe("library", [(compiler, "out")], outputs=("out", "dev"))
shell = recipe("shell", [(compiler, "out")])
driver = recipe("driver", [(compiler, "out")])
packer = recipe("packer", [(compiler, "out")])
service = recipe("service", [(shell, "out"), (library, "out")], here=True, old=True)    # everyone's
# Names say little: this is no download, as another "picture" is, and that is one.
frame = recipe("picture", [(packer, "out")], outputs=("frame",))
film = recipe("game-folder", download=True, outputs=("film",))


@functools.lru_cache(None)
def game(kind):
    return recipe("game-folder", [(packer, "out")], mark=kind)


@functools.lru_cache(None)
def drawing(what):
    return recipe("picture", download=True, mark=what)


def system(person, *more, kind="plain", picture="flower"):
    words = recipe("languages", [(compiler, "out"), (library, "dev")], mark=person)
    settings = recipe("settings", [(shell, "out")], here=True, mark=person)
    programs = recipe("programs", [(editor, "out", "man")] + [(m, "out") for m in more], here=True)
    return recipe("system", [(p, "out") for p in (words, settings, service, programs, game(kind), drawing(picture))]
                  + [(frame, "frame"), (film, "film")], here=True, mark=person)


anna, otto = system("anna"), system("otto")
plain = {("compiler", "out"), ("library", "dev"), ("library", "out"), ("shell", "out"), ("editor", "out"), ("editor", "man"),
         ("game-folder", "out"), ("game-folder", "film"), ("picture", "out"), ("picture", "frame")}
done, needed = ask(anna, otto)
check("it is found", done.returncode == 0, done.stderr)
check("all that goes into the parts made there, and only the outputs that are asked for", needed == plain, sorted(needed))
check("not what is made there itself", not needed & {(n, "out") for n in ("languages", "settings", "service", "programs")})
check("nor what only a package is made of", not needed & {("source", "out"), ("compiler-source", "out"), ("packer", "out")})
first = json.loads(done.stdout)[0]
check("each with its recipe and its path", len(first) == 3 and os.path.exists(first[0]) and first[2].startswith(STORE), first)
done, needed = ask(anna, otto, system("anna", driver))
check("what another kind of computer needs is there too", needed == plain | {("driver", "out")}, sorted(needed))
done, needed = ask(anna, otto, system("anna", kind="with another card"))
check("what each kind has in a form of its own is made there", needed == plain - {("game-folder", "out")} | {("packer", "out")},
      sorted(needed))
done, needed = ask(anna, otto, system("anna", picture="tree"))
check("but a download is not, although there are two of one name", needed == plain, sorted(needed))

print("What can't be right:")
done, _ = ask(anna, anna)
check("computers that are all the same", done.returncode != 0 and "are all the same" in done.stderr, done.stderr)
fetched = recipe("film", download=True, here=True)
done, _ = ask(anna, otto, system("anna", fetched))
check("something that each installation downloads", done.returncode != 0
      and "each installation downloads film itself" in done.stderr, done.stderr)

print("The computers it is worked out for:")
with open(os.path.join(TOP, "offline-install.nix")) as f:
    computers = f.read()
spec = importlib.util.spec_from_file_location("hardware", os.path.join(TOP, "installer", "sona-hardware.py"))
hardware = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hardware)
kinds = " ".join(re.findall(r"kinds = \[(.*)\];", computers))
check("virtual machines, and all that NixOS finds in a computer", "virtualMachines" in kinds and "everyHardware" in kinds, kinds)
drivers = {hardware.nvidia_driver(card) for card in range(0x10000)} - {None}
have = {hardware.nvidia_driver(int(card)) for card in re.findall(r"\(nvidia (\d+) ", kinds)}
check("NVIDIA's drivers", len(drivers) > 1 and have == drivers, f"{have}, and not {drivers}")
with open(os.path.join(TOP, "installer", "examples", "broadcom", "sona-hardware.json")) as f:
    check("Broadcom's Wi-Fi driver", json.load(f) == {"broadcom-wl": True})

print(f"{len(failures)} failed" if failures else "The big disc carries what an installation without the internet needs.")
sys.exit(1 if failures else 0)

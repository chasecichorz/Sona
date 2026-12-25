# checks/refresh-programs-test.py: the daily version refresh
# (tools/refresh-programs.py, refresh.nix) looks after every program in
# Sona, moves each to its newest version, and lets no program hold back
# another.
#
#     python3 checks/refresh-programs-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only:
# GitHub, Nix and the building are stand-ins, and everything is written in
# a scratch folder.
#
# What it proves:
#   - Nothing is left out: every recipe with a fingerprint typed in it is
#     one that a person looks after on purpose, every program in
#     program-versions.json says where newer versions come from, every
#     recipe reads the version it is named for, and every team program
#     moves. (Flake inputs: refresh.nix, "unproven", in flake.nix.)
#   - A program from outside the team's own repositories never moves by
#     itself: a person reads each new version first (CONTRIBUTING.txt).
#   - Versions: which of two is newer; which tags are versions; what a
#     program's own source calls itself.
#   - Each kind of program moves in the right file, with the right version
#     and fingerprint, and nothing else in the file changes.
#   - One run: all at once when all is well; a program that does not build
#     is put back and the rest goes in; a new version that breaks Sona is
#     found among many; when Sona itself is broken nothing moves; one that
#     can't be looked up or downloaded holds back nobody; out of time, the
#     rest waits. What stays was always proven together.
#   - The report says what moved, and what was held back and why.
#   - The workflow runs this tool for both parts, and the core's part does
#     not depend on the programs' part going well. (What it then puts on
#     GitHub: checks/publish-refresh-test.sh.)

import atexit
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="refresh-programs-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
failures = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


def tool(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), os.path.join(TOP, "tools", name + ".py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


sys.dont_write_bytecode = True
m = tool("refresh-programs")
contributed = tool("contributed-program-check")


def real(path):
    with open(os.path.join(TOP, path), encoding="utf-8") as f:
        return f.read()


# ----- nothing is left out -----

versions = json.loads(real("program-versions.json"))
catalog = json.loads(real("team-software/catalog.json"))
recipes, with_typed = {}, []
for folder, folders, files in os.walk(TOP):
    # The programs with repositories of their own are only here for the
    # other checks (sonaTestRoot in flake.nix); their versions are inputs.
    folders[:] = [d for d in folders if not d.startswith(".") and d != "checks"
                  and (folder != TOP or d not in json.loads(real("flake.lock"))["nodes"])]
    for name in files:
        if name.endswith(".nix"):
            path = os.path.relpath(os.path.join(folder, name), TOP)
            recipes[path] = real(path)
            # A team program's own recipe may have the fingerprint of the
            # parts it is built with. The program itself moves in the
            # catalog; should its parts change, it is held back, and the
            # reason says the right fingerprint.
            own = catalog.get(name[:-4], {}).get("rev") and path == f"team-software/{name}"
            if contributed.typed_download(recipes[path]) if own else contributed.TYPED.search(recipes[path]):
                with_typed.append(path)
left_out = sorted(set(with_typed) - set(m.BY_HAND))
check("every recipe with a typed fingerprint is one a person looks after on purpose", not left_out,
      ", ".join(left_out) + ". Put its version in program-versions.json, so that the daily refresh "
      "keeps it new; or, if nothing says when there is a newer one, name it in BY_HAND in "
      "tools/refresh-programs.py, with the reason")
gone = sorted(set(m.BY_HAND) - set(with_typed))
check("and every one of those is still there", not gone, ", ".join(gone))

NEEDS = {"releases": {"repo", "tag"}, "tags": {"repo", "tag", "rev"}, "commits": {"repo", "branch", "rev"},
         "bearware": {"folder", "file"}, "antigravity": {"build"}, "hand": {"why"}}
for name, e in versions.items():
    wrong = []
    if not {"from", "version", "hash"} <= set(e):
        wrong.append("from, version and hash are needed")
    elif e["from"] not in NEEDS:
        wrong.append(f"\"{e['from']}\" is no way to look")
    elif not NEEDS[e["from"]] <= set(e):
        wrong.append(f"{', '.join(sorted(NEEDS[e['from']] - set(e)))} is missing")
    if "repo" in e and not re.match(r"(sona-linux|sona-groop)/", e["repo"]):
        wrong.append("Sona downloads only from sona-linux and sona-groop (AGENTS.md)")
    if e.get("part", "core") != "core":
        wrong.append("part can only be core")
    if m.FAKE in json.dumps(e):
        wrong.append("a fingerprint was not filled in")
    check(f"program-versions.json, {name}: says where newer versions come from", not wrong, "; ".join(wrong))
used = {n for text in recipes.values() for n in re.findall(r"sonaVersions\.([a-z0-9-]+)", text)}
check("every version in program-versions.json is used by a recipe", set(versions) <= used,
      ", ".join(sorted(set(versions) - used)))
check("and every version a recipe asks for is there",
      used <= set(versions) | {"claude-code", "open-world"},
      ", ".join(sorted(used - set(versions) - {"claude-code", "open-world"})))
os.chdir(TOP)
own, outside = m.team_programs()
stuck = sorted(set(catalog) - {p.name for p in own} - set(outside) - set(versions) - {"accessible-waydroid"})
check("every team program moves by itself, or is read by a person first", not stuck, ", ".join(stuck))
differ = [n for n in versions if n in catalog and catalog[n]["version"] != versions[n]["version"]]
check("a team program with a recipe here has one version, not two", not differ, ", ".join(differ))


# ----- versions -----

for a, b in (("1.10", "1.9"), ("5.23a", "5.23"), ("5.23.1", "5.23a"), ("1.5.0", "1.5"),
             ("2026.12.01", "2026.10.31"), ("1.95.0-20261224.1", "1.95.0-20261217.12")):
    check(f"{a} is newer than {b}", m.newer(a, b) and not m.newer(b, a))
check("a version is not newer than itself", not m.newer("1.2.3", "1.2.3"))
refs = {"refs/tags/v1.4.0": "a" * 40, "refs/tags/v1.4.2": "b" * 40, "refs/tags/v1.4.2^{}": "c" * 40,
        "refs/tags/v1.0-android": "d" * 40, "refs/tags/v2.0.0-rc1": "e" * 40, "refs/heads/v9.9": "f" * 40}
check("only plain version tags count, and the commit behind a tag",
      m.tagged_versions(refs, "v@VERSION@") == {"1.4.0": "a" * 40, "1.4.2": "c" * 40})
check("tags written another way", m.tagged_versions({"refs/tags/release/3.3.0": "a" * 40},
                                                    "release/@VERSION@") == {"3.3.0": "a" * 40})


def tree(name, files):
    for path, text in files.items():
        full = os.path.join(scratch, name, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)
    return os.path.join(scratch, name)


old = tree("old", {"game.py": 'import os\nVERSION = "1.4.1"\nBUTTONS = "1.4.1"\n',
                   "default.nix": '{ }:\n  version = "1.4.1";\n', "README": "Version 1.4.1 of 2026\n",
                   "mobile/app.json": '"version": "3.0.0"\n'})
new = tree("new", {"game.py": 'import os, sys\nVERSION = "1.4.2"\nBUTTONS = "1.4.1"\n',
                   "default.nix": '{ }:\n  version = "1.4.2";\n', "README": "Version 1.4.2 of 2026\n",
                   "mobile/app.json": '"version": "9.0.0"\n'})
check("a program's own source says its new version", m.said_version(old, new, "1.4.1") == "1.4.2")
check("the same source says the same version", m.said_version(old, old, "1.4.1") == "1.4.1")
check("1.4 is not found in 1.4.1", m.said_version(old, new, "1.4") is None)
check("no version anywhere is no version", m.said_version(old, new, "7.7.7") is None)
half = tree("half", {"game.py": 'VERSION = "1.4.2"\n', "default.nix": '{ }:\n  version = "1.4.1";\n'})
check("when it forgot to change one of two places, the newer counts",
      m.said_version(old, half, "1.4.1") == "1.4.2")

check("a failed build: the reason is the error, not the last line",
      m.last_words("building\nerror: it broke\nnote: more\n") == "error: it broke")
check("a failed virtual machine test: what it marked",
      "!!! Linda said nothing" in m.last_words("x\n!!! Linda said nothing\ncleanup\nerror: builder failed\n", 30))


# ----- each kind of program moves -----

box = os.path.join(scratch, "sona")
os.makedirs(os.path.join(box, "team-software"))
os.chdir(box)


def lock_of(revs):
    return {"nodes": {**{n: {"locked": {"type": "github", "owner": "sona-linux", "repo": n, "rev": r,
                                        "narHash": "sha256-x", "lastModified": 1790000000},
                             "original": {"type": "github", "owner": "sona-linux", "repo": n}}
                         for n, r in revs.items()}, "root": {"inputs": {n: n for n in revs}}},
            "root": "root", "version": 7}


m.write_json(m.CATALOG, {"ours": {"repo": "sona-groop/ours", "rev": "1" * 40, "hash": "sha256-x"},
                         "theirs": {"repo": "someone/theirs", "rev": "1" * 40, "hash": "sha256-x"},
                         "lookalike": {"repo": "sona-linux-evil/x", "rev": "1" * 40, "hash": "sha256-x"},
                         "recipe-here": {"version": "1.0"}})
own, outside = m.team_programs()
check("a program in somebody else's repository does not move by itself",
      [p.name for p in own] == ["ours"] and outside == ["theirs", "lookalike"])


def fresh():
    m.write_json(m.LOCK, lock_of({"studio": "1" * 40}))
    m.write_json(m.CATALOG, {"dice": {"name": "Dice", "repo": "sona-groop/dice", "rev": "1" * 40,
                                      "hash": "sha256-old", "version": "1.4.1", "about": "Éclair"},
                             "plain": {"name": "Plain", "repo": "sona-groop/plain", "rev": "1" * 40,
                                       "hash": "sha256-old", "version": "1111111"},
                             "arrows": {"name": "Arrows", "version": "1.5.0"}})
    m.write_json(m.VERSIONS, {
        "arrows": {"from": "releases", "repo": "sona-groop/arrows", "tag": "v@VERSION@",
                   "version": "1.5.0", "hash": "sha256-old"},
        "speech": {"from": "commits", "repo": "sona-linux/speech", "branch": "master", "part": "core",
                   "version": "2026.10.31-unstable-2026-11-08", "rev": "1" * 40, "hash": "sha256-old",
                   "vendorHash": "sha256-old"},
        "card": {"from": "tags", "repo": "sona-linux/card", "tag": "v@VERSION@", "part": "core",
                 "version": "0.8.2", "rev": "1" * 40, "hash": "sha256-old"},
        "talk": {"from": "bearware", "folder": "teamtalk", "file": "talk-v@VERSION@.tgz",
                 "version": "5.23", "hash": "sha256-old"},
        "agy": {"from": "antigravity", "version": "1.6.5", "build": "11", "hash": "sha256-old"},
        "game": {"from": "hand", "why": "With its server.", "version": "1.0", "hash": "sha256-old"}})
    m.write_json(m.CLAUDE, {"version": "2.1.0"})
    m.write_json(m.WORLD, {"version": "2.38.0", "rev": "1" * 40})


GITHUB = {
    "sona-linux/studio": {"HEAD": "2" * 40},
    "sona-groop/dice": {"HEAD": "2" * 40},
    "sona-groop/plain": {"HEAD": "2" * 40},
    "sona-groop/arrows": {"refs/tags/v1.5.0": "1" * 40, "refs/tags/v1.10.0": "2" * 40,
                          "refs/tags/v1.9.0": "3" * 40},
    "sona-linux/speech": {"refs/heads/master": "2" * 40, "refs/tags/2026.10.31": "1" * 40,
                          "refs/tags/2026.12.01": "3" * 40},
    "sona-linux/card": {"refs/tags/v0.8.2": "1" * 40, "refs/tags/v0.9.0": "2" * 40},
}
asked_nix = []


def nix(args, timeout=0):
    asked_nix.append(args)
    if args[:2] == ["flake", "update"]:
        lock = m.read_json(m.LOCK)
        lock["nodes"][args[2]]["locked"].update(rev="2" * 40, lastModified=1790100000)
        m.write_json(m.LOCK, lock)
        return m.Said(True, "", "")
    if args[0] == "build":
        # Nix finds the download to be another than the made-up fingerprint.
        name = args[-1].rsplit(".", 1)[1]
        e = m.read_json(m.VERSIONS)[name]
        which = [k for k in ("hash", "vendorHash") if e.get(k) == m.FAKE]
        if name == "arrows" and e["version"] == "1.10.0" and which == ["hash"] or name != "arrows":
            return m.Said(False, "", "error: hash mismatch in fixed-output derivation '/nix/x.drv':\n"
                          f"         specified: {m.FAKE}\n            got:    sha256-new-{which[0]}\n")
        return m.Said(False, "", "error: cannot download it from any mirror\n")
    raise AssertionError(args)


m.ls_remote = lambda repo: GITHUB[repo]
m.fetch = lambda repo, rev: ("sha256-" + rev[:4], old if rev[0] == "1" else new, 1796515200)
google = {"latest": "1.6.10\n", "file": m.ANTIGRAVITY + "/1.6.10-22/linux-x64/cli_linux_x64.tar.gz"}


def web(url, only_ask=False):
    if only_ask:
        return url.endswith("/v5.24/talk-v5.24.tgz")
    if url == m.ANTIGRAVITY + "/latest":
        return google["latest"]
    if url == m.ANTIGRAVITY + "/1.6.10/manifest.json":
        return json.dumps({"version": "1.6.10", "platforms": {"linux-x64": {"url": google["file"]}}})
    return '<a href="v5.9/"><a href="v5.23/"><a href="v5.24/"><a href="v5.25/">'


m.web = web
m.nix = nix
fresh()
start = m.snapshot()


def moves(p, want, file):
    """p moves to want (part of its new entry), only in file, and a second
    time to the same without asking anyone."""
    fresh()
    target = p.newest()
    words = p.move(target)
    after = m.snapshot()
    changed = sorted(f for f in after if after[f] != start[f])
    ok = target is not None and words and "→" in words and changed == sorted(file)
    data = m.read_json(file[0])
    entry = (data["nodes"][p.name]["locked"] if file[0] == m.LOCK else
             data if file[0] in (m.CLAUDE, m.WORLD) else data[p.name])
    ok = ok and all(entry[k] == v for k, v in want.items())
    others = json.loads(start[file[0]])
    if file[0] in (m.CATALOG, m.VERSIONS):
        ok = ok and all(data[n] == e for n, e in others.items() if n != p.name)
    check(f"{type(p).__name__} {p.name}: moves, in its file only", ok, f"{words}; {changed}; {entry}")
    m.put_back(start)
    check(f"{type(p).__name__} {p.name}: put back, it is as it was", m.snapshot() == start)
    asked_nix.clear()
    p.move(target)
    again = m.snapshot() == after and (file[0] == m.LOCK or not asked_nix)
    check(f"{type(p).__name__} {p.name}: a second time the same, with no download", again)


moves(m.Input("studio", "programs"), {"rev": "2" * 40}, [m.LOCK])
moves(m.TeamProgram("dice"), {"rev": "2" * 40, "hash": "sha256-2222", "version": "1.4.2", "about": "Éclair"},
      [m.CATALOG])
moves(m.TeamProgram("plain"), {"rev": "2" * 40, "version": "2222222"}, [m.CATALOG])
moves(m.Recipe("arrows"), {"version": "1.10.0", "hash": "sha256-new-hash"}, [m.VERSIONS, m.CATALOG])
check("and its version in the catalog moves with it", m.read_json(m.CATALOG)["arrows"]["version"] == "1.10.0")
moves(m.Recipe("speech"), {"rev": "2" * 40, "version": "2026.12.01-unstable-2026-12-06",
                           "hash": "sha256-new-hash", "vendorHash": "sha256-new-vendorHash"}, [m.VERSIONS])
moves(m.Recipe("card"), {"rev": "2" * 40, "version": "0.9.0", "hash": "sha256-new-hash"}, [m.VERSIONS])
moves(m.Recipe("talk"), {"version": "5.24", "hash": "sha256-new-hash"}, [m.VERSIONS])
moves(m.Recipe("agy"), {"version": "1.6.10", "build": "22", "hash": "sha256-new-hash"}, [m.VERSIONS])
fresh()
for file in (m.ANTIGRAVITY + "/1.6.10-22/linux64/cli.zip", "https://elsewhere.example/1.6.10-22/linux-x64/x", None):
    google["file"] = file
    try:
        said = str(m.Recipe("agy").newest())
    except m.Trouble as e:
        said = "Trouble: " + str(e)
    check(f"Antigravity at an address of another form is trouble, in words ({file})",
          said.startswith("Trouble: ") and "another form" in said, said)
google["latest"] = "1.6.5\n"
check("and Antigravity at its newest version stays", m.Recipe("agy").newest() is None)
google["latest"] = "<html>Sorry</html>"
try:
    said = str(m.Recipe("agy").newest())
except m.Trouble as e:
    said = "Trouble: " + str(e)
check("something that is no version is trouble", said.startswith("Trouble: "), said)
check("one that a person moves stays", m.Recipe("game").newest() is None)
check("the speech programs belong to the core", m.Recipe("speech").part == "core"
      and m.Recipe("arrows").part == "programs")
GITHUB["sona-groop/arrows"] = {"refs/tags/v1.4.0": "1" * 40}
check("it never goes back to an older version", m.Recipe("arrows").newest() is None)
GITHUB["sona-groop/arrows"] = {"refs/tags/v1.11.0": "2" * 40}
p = m.Recipe("arrows")
try:
    p.move(p.newest())
    said = ""
except m.Trouble as e:
    said = str(e)
check("a release whose file is not there yet is trouble, in words", "1.11.0 could not be downloaded" in said, said)
m.put_back(start)


def script(cmd, timeout=0):
    m.write_json(m.CLAUDE, {"version": "2.2.0"})
    return m.Said(True, "", "")


m.command = script
moves(m.Script("claude-code", m.CLAUDE, "x", lambda: "2.2.0"), {"version": "2.2.0"}, [m.CLAUDE])


# ----- one run -----

class Made(m.Program):
    """A made-up program: its version is a number in program-versions.json."""

    def __init__(self, name, trouble=None):
        super().__init__(name)
        self.trouble = trouble

    def now(self):
        return m.read_json(m.VERSIONS)[self.name]

    def newest(self):
        if self.trouble == "look":
            raise m.Trouble("GitHub did not answer")
        return None if self.now() == 2 else 2

    def move(self, target):
        d = m.read_json(m.VERSIONS)
        d[self.name] = target
        m.write_json(m.VERSIONS, d)
        if self.trouble == "move":
            raise m.Trouble("the download did not work")
        return f"1 → {target}"


def one_run(names, no_build=(), breaks=(), sona_broken=False, trouble=None, until=None, together=()):
    """A run with made-up programs a, b, c...: no_build fail their own proof,
    breaks break Sona as a whole, together break it only with one another."""
    m.write_json(m.VERSIONS, {n: 1 for n in names})
    proofs, proven = [], []

    def prove(moved):
        proofs.append(list(moved))
        now = m.read_json(m.VERSIONS)
        for n in moved:
            if n in no_build:
                return m.Failure(f"{n} does not build", n)
        if sona_broken or any(now[n] == 2 for n in breaks) or (
                together and all(now[n] == 2 for n in together)):
            return m.Failure("Linda said nothing", None)
        proven.append(dict(now))
        return None
    r = m.refresh([Made(n, (trouble or {}).get(n)) for n in names], lambda _: prove, say=lambda s: None,
                  until=until)
    now = m.read_json(m.VERSIONS)
    # Whatever stays was proven, exactly as it stays.
    check("  what stays is what was proven", not r.moved or now in proven, str(now))
    check("  what moved is in the file, what did not is as it was",
          all(now[n] == (2 if n in r.moved else 1) for n in names), str(now))
    return r, proofs


r, proofs = one_run("abc")
check("all is well: everything moves, proven once",
      list(r.moved) == ["a", "b", "c"] and not r.held and proofs == [["a", "b", "c"]])
r, proofs = one_run("abcd", no_build="b")
check("one does not build: the others go in, and it is named with the reason",
      list(r.moved) == ["a", "c", "d"] and r.held == {"b": "b does not build"} and len(proofs) == 2, str(proofs))
r, proofs = one_run("abcdefgh", breaks="f")
check("one of eight breaks Sona: it is found, the other seven go in",
      sorted(r.moved) == list("abcdegh") and list(r.held) == ["f"] and "Linda" in r.held["f"], str(r))
check("  and that took fewer tries than one for each", len(proofs) < 9, str(len(proofs)))
r, proofs = one_run("abcdefgh", breaks="ah", no_build="c")
check("three bad ones of eight: five go in", sorted(r.moved) == list("bdefg") and sorted(r.held) == list("ach"), str(r))
r, proofs = one_run("abcd", together="ad")
check("two that don't go together: one of them stays behind, the rest goes in",
      len(r.moved) == 3 and len(r.held) == 1 and set("bc") <= set(r.moved), str(r))
r, proofs = one_run("abc", sona_broken=True)
check("Sona itself is broken: nothing moves, and that is what it says",
      not r.moved and not r.held and "Linda" in r.sona_fault and len(proofs) == 2, str(r))
r, proofs = one_run("a", breaks="a")
check("a single one that breaks Sona is held back, and Sona was asked first",
      not r.moved and list(r.held) == ["a"] and not r.sona_fault and proofs == [["a"], []])
r, proofs = one_run("abc", trouble={"a": "look", "b": "move"})
check("one that can't be looked up and one that can't be downloaded hold back nobody",
      list(r.moved) == ["c"] and sorted(r.held) == ["a", "b"])
r, proofs = one_run("abc", until=time.time() - 1)
check("out of time: nothing is tried, and each one waits for tomorrow",
      not r.moved and not proofs and sorted(r.held) == list("abc") and "tomorrow" in r.held["a"])
m.write_json(m.VERSIONS, {"a": 2})
r = m.refresh([Made("a")], lambda _: 1 / 0, say=lambda s: None)
check("nothing newer: nothing is built", r == m.Result({}, {}, None))
for fails in (False, True):
    asked = []
    r = m.refresh([Made("a")], lambda _: lambda names: asked.append(names) or (
        m.Failure("Linda said nothing", None) if fails else None), say=lambda s: None, anyway=True)
    check("nothing newer, but asked to try it anyway: Sona as it is, is proven, " +
          ("and its fault is said" if fails else "and all is well"),
          asked == [[]] and r == m.Result({}, {}, "Linda said nothing" if fails else None), str(r))


# ----- the report -----

def reported(result, part="programs"):
    folder = tempfile.mkdtemp(dir=scratch)
    m.report(folder, result, part)
    out = {}
    for name in os.listdir(folder):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            out[name] = f.read()
    return out


out = reported(m.Result({"dice": "1.4.1 → 1.4.2"}, {"arrows": "arrows does not build"}, None))
check("the report: what moved, and what was held back and why",
      out["changed"] == "yes" and "dice: 1.4.1 → 1.4.2" in out["body.md"]
      and "Held back: arrows" in out["body.md"] and "arrows does not build" in out["held.md"])
out = reported(m.Result({"dice": "1 → 2"}, {}, None))
check("nothing held back: no word of it", "held.md" not in out and "Held back" not in out["body.md"])
out = reported(m.Result({}, {}, "Linda said nothing"), "core")
check("Sona's own fault is said as that", out["changed"] == "no" and "Sona itself does not pass" in out["held.md"])


# ----- the workflow -----

flow = real(".github/workflows/refresh-versions.yml")
check("the workflow runs this tool for both parts",
      "tools/refresh-programs.py run --part programs" in flow and "tools/refresh-programs.py run --part core" in flow)
check("and has no list of names of its own", "flake update" not in flow)
core = flow[flow.index("\n  system:"):] if "\n  system:" in flow else ""
check("the core is refreshed even when the programs' part failed", re.search(r"if:.*!cancelled\(\)", core))
check("and what each part found is put on GitHub",
      all(f"tools/publish-refresh.sh {part} report" in flow for part in ("programs", "core")))
publish = real("tools/publish-refresh.sh")
check("every file the tool writes goes into the pull request",
      all(f in publish for f in m.FILES), ", ".join(f for f in m.FILES if f not in publish))

if failures:
    print(f"\n{len(failures)} failed.")
    sys.exit(1)
print("\nAll good.")

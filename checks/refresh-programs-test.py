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
#   - A program by somebody outside the team never moves by itself, also not
#     when Sona has a copy of it: a person reads each new version first
#     (CONTRIBUTING.txt), and the report says when one is waiting.
#   - Versions: which of two is newer; which tags are versions; what a
#     program's own source calls itself. When the place to look no longer
#     has the version Sona has, that is trouble, not "nothing newer".
#   - Each kind of program moves in the right file, with the right version
#     and fingerprint, and nothing else in the file changes.
#   - The proof: only what changed is built, for every program it changes,
#     and with Sona's checks for both parts; a failure is tried a second
#     time, alone; a program that did not move is not blamed on the ones
#     that did when it was broken before; out of time says nothing about
#     anybody.
#   - One run: all at once when all is well; a program that does not build
#     is put back and the rest goes in; a new version that breaks Sona is
#     found among many; one that failed for the fault of another gets a
#     second chance; when Sona itself is broken nothing moves; one that
#     can't be looked up or downloaded holds back nobody; out of time, the
#     rest waits. What stays was always proven together.
#   - The report says what moved, what was held back and why, and what is
#     broken in Sona now, and it fits into an issue on GitHub.
#   - A copy of somebody else's work that has fallen behind is seen.
#   - The workflow runs this tool for both parts, and the core's part does
#     not depend on the programs' part going well. (What it then puts on
#     GitHub: checks/publish-refresh-test.sh.)

import atexit
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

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
         "bearware": {"folder", "file"}, "antigravity": {"build"}, "brave": set(),
         "hand": {"why"}}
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
team = m.team_programs()
stuck = sorted(set(catalog) - {p.name for p in team} - set(versions) - {"accessible-waydroid"})
check("every team program moves by itself, or is read by a person first", not stuck, ", ".join(stuck))
copies = {line.split()[1] for line in real("tools/mirrors.conf").splitlines() if re.match(r"(git|release)\s", line)}
check("tools/mirrors.conf is read whole", copies and {"sona-linux/" + n for n in copies} == set(m.mirrors()))
unread = sorted(p.name for p in team if catalog[p.name]["repo"].removeprefix("sona-linux/") in copies)
check("a team program that is Sona's copy of somebody else's is read by a person first",
      unread and all(p.read_first for p in team if p.name in unread), ", ".join(unread))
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

check("a failed build in one line: the error, not the last line",
      m.last_words("building\nerror: it broke\nnote: more\n") == "error: it broke")
log = ("made-up> building\n" * 500 + "vm-test-run-sona-login> [ 41.05s] \x1b[1m!!! Linda said nothing\x1b[0m\n"
       "other> noise\nvm-test-run-sona-login> On the screen: Could not load\n"
       + "vm-test-run-sona-login> cleaning up\n" * 500 + "error: builder for '/nix/store/x.drv' failed\n")
why = m.reason(log)
check("a failed virtual machine test: what it marked, and what was on the screen",
      "!!! Linda said nothing\nOn the screen: Could not load\n" in why and "noise" not in why, why[:300])
check("and how it ended, but not all of it",
      why.endswith("error: builder for '/nix/store/x.drv' failed") and why.count("\n") < 90)
check("a short log is all there", m.reason("a\n\nb\n") == "a\nb" and m.reason("") == "no reason given")


# ----- each kind of program moves -----

box = os.path.join(scratch, "sona")
for folder in ("team-software", "tools", "secure-boot"):
    os.makedirs(os.path.join(box, folder))
os.chdir(box)


def lock_of(revs):
    return {"nodes": {**{n: {"locked": {"type": "github", "owner": "sona-linux", "repo": n, "rev": r,
                                        "narHash": "sha256-x", "lastModified": 1790000000},
                             "original": {"type": "github", "owner": "sona-linux", "repo": n}}
                         for n, r in revs.items()}, "root": {"inputs": {n: n for n in revs}}},
            "root": "root", "version": 7}


m.write_text(m.MIRRORS, """# Copies.
git radio https://github.com/someone/radio.git   # a word about it
git speech https://git.example.org/speech.git master
release player-releases player v@VERSION@ https://github.com/someone/player/releases/download/v@VERSION@/p-@VERSION@.zip file
""")
m.write_json(m.CATALOG, {"ours": {"repo": "sona-groop/ours", "rev": "1" * 40, "hash": "sha256-x"},
                         "theirs": {"repo": "someone/theirs", "rev": "1" * 40, "hash": "sha256-x"},
                         "lookalike": {"repo": "sona-linux-evil/x", "rev": "1" * 40, "hash": "sha256-x"},
                         "copy": {"repo": "sona-linux/radio", "rev": "1" * 40, "hash": "sha256-x"},
                         "recipe-here": {"version": "1.0"}})
team = m.team_programs()
names = lambda programs: [p.name for p in programs]                                      # noqa: E731
check("a program by somebody else does not move by itself, also not from Sona's copy of it",
      names(m.these(team, None)) == ["ours"], str(names(m.these(team, None))))
check("it is looked up, and it moves when it is named",
      names(m.these(team, None, looking=True)) == ["ours", "theirs", "lookalike", "copy"]
      and names(m.these(team, ["copy"])) == ["copy"])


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
        "lion": {"from": "brave", "version": "1.101.67", "hash": "sha256-old"},
        "game": {"from": "hand", "why": "With its server.", "version": "1.0", "hash": "sha256-old"}})
    m.write_json(m.CLAUDE, {"version": "2.1.0"})
    m.write_json(m.WORLD, {"version": "2.38.0", "rev": "1" * 40})
    m.write_json(m.UBUNTU, {"version": "kernel 7.0.0-9.9"})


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


real_ls_remote, m.ls_remote = m.ls_remote, lambda repo: GITHUB[repo]
m.fetch = lambda repo, rev: ("sha256-" + rev[:4], old if rev[0] == "1" else new, 1796515200)
google = {"latest": "1.6.10\n", "file": m.ANTIGRAVITY + "/1.6.10-22/linux-x64/cli_linux_x64.tar.gz"}


def brave_list(*packages):
    """Brave's list for Debian, with these (package, version)."""
    return "\n".join(f"Package: {name}\nPriority: optional\nVersion: {version}\n"
                     f"Filename: pool/main/b/{name}/{name}_{version}_amd64.deb\nDescription: The web browser from Brave\n"
                     " Browse faster by blocking ads.\n" for name, version in packages)


brave = {"list": brave_list(("brave-browser", "1.101.67"), ("brave-browser", "1.101.110"), ("brave-browser", "1.101.68"),
                            ("brave-origin", "1.102.1"), ("brave-keyring", "1.19"))}


def web(url, only_ask=False):
    if only_ask:
        return url.endswith("/v5.24/talk-v5.24.tgz")
    if url == m.ANTIGRAVITY + "/latest":
        return google["latest"]
    if url == f"{m.ANTIGRAVITY}/{google['latest'].strip()}/manifest.json":
        return json.dumps({"platforms": {"linux-x64": {"url": google["file"]}}})
    if url == m.BRAVE + "/dists/stable/main/binary-amd64/Packages":
        return brave["list"]
    if "claude" in url:
        return "2.1.9\n"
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
             data if file[0] in (m.CLAUDE, m.WORLD, m.UBUNTU) else data[p.name])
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
google.update(latest="1.6.5\n", file=m.ANTIGRAVITY + "/1.6.5-11/linux-x64/cli_linux_x64.tar.gz")
check("and Antigravity at its newest version stays", m.Recipe("agy").newest() is None)
google["file"] = m.ANTIGRAVITY + "/1.6.5-12/linux-x64/cli_linux_x64.tar.gz"
moves(m.Recipe("agy"), {"version": "1.6.5", "build": "12", "hash": "sha256-new-hash"}, [m.VERSIONS])
m.put_back(start)
p = m.Recipe("agy")
check("another build of the same version is one to move to, and is called that",
      "another build of 1.6.5" in p.move(p.newest()))
m.put_back(start)
for latest, words in (("<html>Sorry</html>", "could not be read"), ("1.6.4\n", "Google took 1.6.5 back")):
    google["latest"] = latest
    try:
        said = str(m.Recipe("agy").newest())
    except m.Trouble as e:
        said = "Trouble: " + str(e)
    check(f"trouble, in words: {words}", said.startswith("Trouble: ") and words in said, said)
for listed in (brave["list"], brave_list(("brave-browser", "1.101.66"), ("brave-browser", "1.101.110"))):
    brave["list"] = listed        # the second time without the version that Sona has
    moves(m.Recipe("lion"), {"version": "1.101.110", "hash": "sha256-new-hash"}, [m.VERSIONS])
    m.put_back(start)
for listed, words in ((brave_list(("brave-browser", "1.101.67"), ("brave-origin", "1.102.1")), "None"),
                      (brave_list(("brave-browser", "1.101.66")), "Did Brave take it back"),
                      ("<html>Sorry</html>", "written another way now"),
                      (brave_list(("brave-browser", "1.101.67"), ("brave-browser", "1.101.68")).replace("_amd64", "_x64"),
                       "an address of another form")):
    brave["list"] = listed
    try:
        said = str(m.Recipe("lion").newest())
    except m.Trouble as e:
        said = "Trouble: " + str(e)
    check(f"Brave: {'its newest version stays' if words == 'None' else 'trouble, in words: ' + words}",
          said == words if words == "None" else said.startswith("Trouble: ") and words in said, said)
check("one that a person moves stays", m.Recipe("game").newest() is None)
check("the speech programs belong to the core", m.Recipe("speech").part == "core"
      and m.Recipe("arrows").part == "programs")


def trouble(do):
    """What it says when it goes wrong."""
    try:
        return f"nothing went wrong: {do()}"
    except m.Trouble as e:
        return str(e)


m.write_json(m.CLAUDE, {"version": "2.1.8"})
check("a newer Claude Code is found", m.newest_claude() == "2.1.9")
m.write_json(m.CLAUDE, {"version": "2.1.9"})
check("the newest Claude Code stays", m.newest_claude() is None)
m.write_json(m.CLAUDE, {"version": "2.1.10"})
said = trouble(m.newest_claude)
check("a Claude Code that Anthropic took back is trouble, not \"nothing newer\"",
      "names 2.1.9 as the newest, but Sona has 2.1.10" in said, said)
m.put_back(start)
GITHUB["sona-groop/arrows"] = {"refs/tags/v1.4.0": "1" * 40, "refs/tags/v1.5.0": "1" * 40}
check("it never goes back to an older version", m.Recipe("arrows").newest() is None)
GITHUB["sona-groop/arrows"] = {"refs/tags/release-1.6.0": "1" * 40}
said = trouble(m.Recipe("arrows").newest)
check("tags that are written another way now are trouble, not \"nothing newer\"",
      "does not list version 1.5.0" in said and "v@VERSION@" in said, said)
page, m.web = m.web, lambda url, only_ask=False: "<html>We have moved.</html>"
said = trouble(m.Recipe("talk").newest)
check("and so is a page that is written another way", "does not list version 5.23" in said, said)
m.web = page
GITHUB["sona-groop/arrows"] = {"refs/tags/v1.5.0": "1" * 40, "refs/tags/v1.11.0": "2" * 40}
p = m.Recipe("arrows")
said = trouble(lambda: p.move(p.newest()))
check("a release whose file is not there yet is trouble, in words", "1.11.0 could not be downloaded" in said, said)
m.put_back(start)


def script(cmd, timeout=0):
    m.write_json(m.CLAUDE, {"version": "2.2.0"})
    return m.Said(True, "", "")


real_command, m.command = m.command, script
moves(m.Script("claude-code", m.CLAUDE, "x", lambda: "2.2.0"), {"version": "2.2.0"}, [m.CLAUDE])


# Ubuntu's signed files have a script that also looks (secure-boot/refresh.py).
def ubuntu_script(cmd, timeout=0):
    if cmd[1:] == ["--look"]:
        return ubuntu
    m.write_json(m.UBUNTU, {"version": "kernel 7.0.0-10.10"})
    return m.Said(True, "", "")


fresh()
m.nix, m.command = lambda args, timeout=0: m.Said(True, '{"core": [], "programs": []}', ""), ubuntu_script
scripts = [p for p in m.everything() if isinstance(p, m.Script)]
m.nix = nix
signed = next(p for p in scripts if p.name == "ubuntu-signed")
check("what computers with Secure Boot start with belongs to the core", signed.part == "core"
      and all(p.part == "programs" for p in scripts if p is not signed))
ubuntu = m.Said(True, "kernel 7.0.0-10.10\n", "secure-boot/refresh.py: it keeps the old shim\n")
moves(signed, {"version": "kernel 7.0.0-10.10"}, [m.UBUNTU])
ubuntu = m.Said(True, "", "secure-boot/refresh.py: Sona has the newest already\n")
check("with nothing newer from Ubuntu, it stays", signed.newest() is None)
ubuntu = m.Said(False, "", "warning: Git tree is dirty\nsecure-boot/refresh.py: error: Ubuntu's list is of 2026-12-01\n")
said = trouble(signed.newest)
check("trouble with Ubuntu's lists is said", said.endswith("Ubuntu's list is of 2026-12-01"), said)
# (Flake inputs and program-versions.json: "unproven" in refresh.nix.)
unproven = [p.name for p in scripts if not re.search(rf"^ *{re.escape(p.name)} = ", real("refresh.nix"), re.M)]
check("each program with a script of its own has a proof", not unproven, f"{unproven} (refresh.nix)")
gone = [p.script for p in scripts if not os.access(os.path.join(TOP, p.script), os.X_OK)]
check("and its script is there, and can be run", not gone, str(gone))


# ----- the proof -----

class Store:
    """A stand-in for Nix. proofs: what refresh.nix says; bad: what does not
    build, {name of the .drv: how many times}; no_eval: programs that can't
    be worked out, the same way; slow: every question takes an hour."""

    def __init__(self, proofs, bad=None, no_eval=None, slow=False):
        self.proofs, self.bad, self.no_eval, self.slow = proofs, dict(bad or {}), dict(no_eval or {}), slow
        self.built, self.evaluated, self.now = [], [], time.time()

    def fails(self, which, names):
        found = [n for n in names if which.get(n)]
        for n in found:
            which[n] -= 1
        return found

    def nix(self, args, timeout=0):
        self.now += 3600 if self.slow else 1
        if args[0] == "eval" and args[2] == ".#lib.refresh.proofs":
            asked = re.findall(r'"([a-z]+)" = 1;', args[-1])
            names = asked if "intersectAttrs" in args[-1] else list(self.proofs)
            if wrong := self.fails(self.no_eval, names):
                return m.Said(False, "", f"error: {wrong[0]} asks for something that is gone\n")
            return m.Said(True, json.dumps({n: self.proofs[n] for n in names if n in self.proofs}), "")
        if args[0] == "eval":
            self.evaluated.append(args[-1])
            return m.Said(not self.fails(self.bad, args[-1:]), "", "error: no\n")
        assert args[0] == "build", args
        what = [a.removesuffix("^*") for a in args if not a.startswith("--")][1:]
        self.built.append(what)
        wrong = self.fails(self.bad, what)
        return m.Said(not wrong, "", "".join(f"error: {w} did not work\n" for w in wrong))


def proof(name, version, *more):
    return {"packages": [f"{name}-{version}"], "tests": [f"{name}-{version}-starts", *more]}


BEFORE = {"dice": proof("dice", 1), "chat": proof("chat", 1), "plain": proof("plain", 1), "voice": proof("voice", 1)}
AFTER = {"dice": proof("dice", 2), "chat": proof("chat", 2),
         "plain": {"packages": ["plain-1"], "tests": ["plain-1-starts-in-another-sona"]}, "voice": proof("voice", 1)}
# dice moved, and chat is made with it. The test of plain has all of Sona in
# it, so it looks new, but plain is the same.
MORE = 10 ** 9       # it never works


def proven(part, moved, after=None, core=("voice",), until=None, prepare=None, **store):
    """One proof: the Failure or None, the prover, and what Nix was asked."""
    nix = Store(BEFORE)
    m.nix = nix.nix
    m.time.time = lambda: nix.now
    try:
        prover = m.Prover(part, core, until=until and nix.now + until)
        nix = Store(after or AFTER, **store)
        m.nix = nix.nix
        if prepare:
            prepare(prover)
        with contextlib.redirect_stdout(io.StringIO()) as words:
            failure = prover(moved)
        nix.words = words.getvalue()
        return failure, prover, nix
    finally:
        m.time.time = real_time


real_time = time.time
new_ones = ["chat-2", "chat-2-starts", "dice-2", "dice-2-starts"]
for part in ("programs", "core"):
    failure, prover, nix = proven(part, ["dice"])
    check(f"the proof for the {part}: all that changed is tried at once, whoever moved",
          failure is None and sorted(nix.built[0]) == new_ones, str(nix.built))
    check("  with the checks that every pull request must pass",
          nix.built[1] == m.CHECKS and nix.evaluated[:1] == m.EVALUATED)
    check("  and " + ("no more than that" if part == "programs" else
                      "a whole Sona that starts and talks, and the install disc"),
          nix.built[2:] == ([] if part == "programs" else [m.CORE_BUILDS, m.CORE_TALKS, m.INSTALLER_BUILDS])
          and nix.evaluated[1:] == ([] if part == "programs" else m.DISC), f"{nix.built} {nix.evaluated}")
failure, _, nix = proven("programs", ["dice"], bad={"dice-2-starts": 1})
check("a program that fails once is tried again, alone, and passes",
      failure is None and ["dice-2-starts"] in nix.built, str(nix.built))
failure, _, nix = proven("programs", ["dice"], bad={"dice-2-starts": MORE})
check("one that fails twice is the culprit, and the reason is its own",
      failure and failure.culprit == "dice" and "dice-2-starts did not work" in failure.why
      and "start" in failure.why, str(failure))
check("  the log tells all of it", "error: dice-2-starts did not work" in nix.words)
failure, _, nix = proven("programs", ["dice", "chat"], bad={"chat-2": MORE, "chat-2-starts": MORE})
check("of two that moved, the one that fails is named", failure and failure.culprit == "chat", str(failure))
for part, name, what, counts in (("programs", "chat", "chat-2", True), ("programs", "chat", "chat-2-starts", True),
                                 ("core", "chat", "chat-2", True), ("core", "chat", "chat-2-starts", False),
                                 ("core", "voice", "voice-2-starts", True)):
    failure, prover, nix = proven(part, ["dice"], after={**AFTER, name: proof(name, 2)}, bad={what: MORE})
    ok = (failure and failure.other == name and not failure.culprit) if counts else (
        failure is None and list(prover.notes) == [name] and m.CORE_TALKS in nix.built)
    check(f"in the {part} part, {name}, which did not move, fails at {what}: " +
          ("that counts" if counts else "that is noted, and holds back nobody"), ok, f"{failure} {prover.notes}")
m.NEEDED, needed = ("chat",), m.NEEDED
failure, prover, _ = proven("core", ["dice"], bad={"chat-2-starts": MORE})
check("in the core part, a program that nobody can do without fails its tests: that counts",
      failure and failure.other == "chat" and not prover.notes, f"{failure} {prover.notes}")
m.NEEDED = needed
check("Sona's web browser is such a program", "brave" in needed and set(needed) <= set(m.read_json(
    os.path.join(TOP, m.VERSIONS))), str(needed))
failure, prover, nix = proven("programs", ["dice"], bad={"chat-2": MORE},
                              prepare=lambda p: p.broken.update(chat="it was broken before"))
check("one that is known to be broken is not tried, but noted",
      failure is None and prover.notes == {"chat": "it was broken before"} and sorted(nix.built[0]) == new_ones[2:],
      f"{failure} {nix.built}")
failure, _, _ = proven("programs", ["dice", "plain"], no_eval={"plain": MORE})
check("one that can't even be worked out is the culprit",
      failure and failure.culprit == "plain" and "is gone" in failure.why, str(failure))
failure, _, _ = proven("programs", ["dice", "plain"], no_eval={"plain": 1})
check("but not when that was only once", failure is None, str(failure))
failure, _, _ = proven("programs", ["dice"], no_eval={"voice": MORE})
check("when none of them is at fault, none is named",
      failure and not failure.culprit and "is gone" in failure.why, str(failure))
for what in (m.CHECKS[1], m.EVALUATED[0]):
    failure, _, _ = proven("programs", ["dice"], bad={what: 1})
    check(f"{what} fails once: tried again, all is well", failure is None, str(failure))
    failure, _, _ = proven("programs", ["dice"], bad={what: MORE})
    check(f"{what} fails: Sona does not work, and nobody is named",
          failure and not (failure.culprit or failure.other or failure.late), str(failure))
failure, _, _ = proven("core", ["dice"], bad={m.CORE_TALKS[0]: MORE})
check("a Sona that does not talk fails the core", failure and "talk" in failure.why, str(failure))
failure, _, nix = proven("core", [])
check("Sona as it is: its checks, a whole Sona, and that it talks",
      failure is None and nix.built[:3] == [m.CHECKS, m.CORE_BUILDS, m.CORE_TALKS], str(nix.built))
for what in m.INSTALLER_BUILDS + m.DISC:
    failure, prover, _ = proven("core", ["dice"], bad={what: MORE})
    check(f"{what} fails: that is noted, and holds back nobody", failure is None
          and list(prover.notes) == [m.INSTALLER] and re.search("did not work|error: no", prover.notes[m.INSTALLER]),
          f"{failure} {prover.notes}")
failure, prover, _ = proven("core", ["dice"], bad={m.INSTALLER_BUILDS[0]: 1})
check("the installer fails once: tried again, all is well", failure is None and not prover.notes, str(prover.notes))
failure, prover, _ = proven("core", ["dice"], until=6.01 * 3600, slow=True)     # six questions come before it
check("no time left for the installer: the core goes in, and it is asked again tomorrow",
      failure is None and prover.notes == {m.INSTALLER: m.NO_TIME}, f"{failure} {prover.notes}")
with contextlib.redirect_stdout(io.StringIO()):
    _, prover, nix = proven("core", ["dice"])
    m.nix = Store(AFTER, bad={m.INSTALLER_BUILDS[1]: 2}).nix
    said = [prover.as_it_is(m.INSTALLER) for _ in range(2)]
check("the installer is asked by its name, until it is mended", "did not work" in (said[0] or "") and said[1] is None,
      str(said))
failure, _, nix = proven("programs", [m.WINDOWS])
check("the installer for Windows moves: the disc it is on must be worked out with it",
      failure is None and nix.evaluated == m.EVALUATED + m.DISC, f"{failure} {nix.evaluated}")
failure, _, _ = proven("programs", ["dice", m.WINDOWS], bad={m.DISC[1]: MORE})
check("  and if it can't, that is the culprit", failure and failure.culprit == m.WINDOWS, str(failure))
with contextlib.redirect_stdout(io.StringIO()):
    _, prover, nix = proven("programs", ["dice"])
    m.nix = Store(AFTER, bad={m.DISC[0]: 2}).nix
    said = [prover.as_it_is(m.WINDOWS) for _ in range(2)]
check("  unless it can't with the one Sona has either", "error: no" in (said[0] or "") and said[1] is None, str(said))
check("no automatic job lets the installer or the disc hold back what computers get",
      not any(re.search(r"\.installer\b|sona-iso|from-windows", text) for text in
              (" ".join(m.CHECKS + m.EVALUATED + m.CORE_BUILDS + m.CORE_TALKS),
               real("tools/promote-stable.sh"), real("tools/publish-app-pins.sh"))))
nix = real("flake.nix")
check("  nor the tests of the disc's own programs, which open windows, ask the real Nix and have to be in time",
      all(nix.count(f"checks/installer-{name}-test.py}}") == 1
          and nix.index(f"checks/installer-{name}-test.py}}") > nix.index('runCommand "sona-installer-check"')
          for name in ("wifi-window", "speech", "newest")))
check("but every pull request has to pass both", ".#checks.x86_64-linux.installer" in real("AGENTS.md")
      and "sona-iso" in real("AGENTS.md"))
failure, _, _ = proven("programs", ["dice"], until=1.5 * 3600, slow=True, bad={n: MORE for n in new_ones})
check("out of time: that says nothing about any of them",
      failure and failure.late and not failure.culprit and failure.why == m.NO_TIME, str(failure))
_, prover, nix = proven("programs", ["dice"], bad={"voice-1-starts": MORE})
with contextlib.redirect_stdout(io.StringIO()):
    said = [prover.as_it_is(n) for n in ("voice", "plain", "gone")]
check("why a program's proof fails as it is", "voice-1-starts did not work" in (said[0] or "") and said[1:] == [None, None],
      str(said))

free, cleaned = 0, []
m.command = lambda cmd, timeout=0: cleaned.append(cmd[0]) or m.Said(True, "", "")
real_usage, m.shutil.disk_usage = m.shutil.disk_usage, lambda path: types.SimpleNamespace(free=free)
for clean, free, want in ((True, 90e9, 0), (True, 20e9, 1), (False, 20e9, 0)):
    cleaned.clear()
    proven("core", ["dice"], prepare=lambda p, c=clean: setattr(p, "clean", c))
    check(f"with {free / 1e9:.0f} GB free, " + ("on GitHub: " if clean else "on a person's computer: ")
          + ("the store is cleaned" if want else "nothing is deleted"), len(cleaned) == want, str(cleaned))
m.shutil.disk_usage = real_usage
m.command = script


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
        if self.trouble == "surprise":
            raise KeyError("nobody thought of this")
        return None if self.now() == 2 else 2

    def move(self, target):
        d = m.read_json(m.VERSIONS)
        d[self.name] = target
        m.write_json(m.VERSIONS, d)
        if self.trouble == "move":
            raise m.Trouble("the download did not work")
        if self.trouble == "surprise in move":
            raise ValueError("nor of this")
        return f"1 → {target}"


class MadeProver:
    """judge(new) says how Sona does with the made-up programs in new (a
    text of their names) at their new version: None, or a Failure.
    broken_proof: programs whose own proof fails whatever happens."""

    def __init__(self, judge, broken_proof=()):
        self.judge, self.broken_proof = judge, broken_proof
        self.broken, self.notes, self.asked, self.good = {}, {}, [], []

    def __call__(self, moved):
        self.asked.append("".join(moved))
        now = m.read_json(m.VERSIONS)
        failure = self.judge("".join(n for n in now if now[n] == 2))
        if failure and failure.culprit and failure.culprit not in moved:
            failure = m.Failure(failure.why, other=failure.culprit)
        self.notes = {}
        if failure and failure.other and failure.other in self.broken:
            self.notes = {failure.other: self.broken[failure.other]}
            failure = None
        if failure is None:
            self.good.append(now)
        return failure

    def as_it_is(self, name):
        if name == "late":
            raise m.OutOfTime
        return f"the proof of {name} is broken" if name in self.broken_proof else None


def one_run(names, judge=lambda new: None, trouble=None, until=None, broken_proof=(), noted=()):
    m.write_json(m.VERSIONS, {n: 1 for n in names})
    prover = MadeProver(judge, broken_proof)
    r = m.refresh([Made(n, (trouble or {}).get(n)) for n in names], lambda: prover, say=lambda s: None,
                  until=until, noted=noted)
    now = m.read_json(m.VERSIONS)
    # Whatever stays was proven, exactly as it stays.
    check("  what stays is what was proven", not r.moved or now in prover.good, str(now))
    check("  what moved is in the file, what did not is as it was",
          all(now[n] == (2 if n in r.moved else 1) for n in names), str(now))
    return r, prover


def no_build(bad):
    return lambda new: next((m.Failure(f"{n} does not build", n) for n in new if n in bad), None)


def breaks(bad):
    return lambda new: m.Failure("Linda said nothing") if set(new) & set(bad) else None


r, prover = one_run("abc")
check("all is well: everything moves, proven once",
      list(r.moved) == ["a", "b", "c"] and not r.held and prover.asked == ["abc"])
r, prover = one_run("abcd", no_build("b"))
check("one does not build: the others go in, and it is named with the reason",
      list(r.moved) == ["a", "c", "d"] and r.held == {"b": "b does not build"}, str(r))
check("  what was tried once is not tried again: with the others, it had failed", prover.asked == ["abcd", "acd"],
      str(prover.asked))
r, prover = one_run("abcdefgh", breaks("f"))
check("one of eight breaks Sona: it is found, the other seven go in",
      sorted(r.moved) == list("abcdegh") and list(r.held) == ["f"] and "Linda" in r.held["f"], str(r))
check("  in few tries, and none of them twice", len(prover.asked) == 7, str(prover.asked))
r, _ = one_run("abcdefgh", lambda new: no_build("c")(new) or breaks("ah")(new))
check("three bad ones of eight: five go in", sorted(r.moved) == list("bdefg") and sorted(r.held) == list("ach"), str(r))
r, _ = one_run("abcd", lambda new: breaks("d")(new) if "a" in new else None)
check("two that don't go together: one of them stays behind, the rest goes in",
      len(r.moved) == 3 and len(r.held) == 1 and set("bc") <= set(r.moved), str(r))


def chat(new):
    """The window a needs the new engine b, and c spoils b."""
    if "b" in new and "c" in new:
        return m.Failure("b fails, for c's fault", "b")
    if "a" in new and "b" not in new:
        return m.Failure("a needs the new b", "a")
    return no_build("c")(new)


r, prover = one_run("abc", chat)
check("two that failed for the fault of a third go in at the end",
      sorted(r.moved) == ["a", "b"] and list(r.held) == ["c"], f"{r} {prover.asked}")
r, _ = one_run("ab", no_build("b"), broken_proof="b")
check("one whose proof fails with the version Sona has too: the report says it can't be judged",
      list(r.moved) == ["a"] and "says nothing" in r.held["b"] and "the proof of b is broken" in r.held["b"], str(r))


def spoils(new):
    """The new b breaks x, which did not move."""
    return m.Failure("x does not work with it", other="x") if "b" in new else None


r, _ = one_run("abc", spoils)
check("one that breaks a program that did not move is found, and stays behind",
      sorted(r.moved) == ["a", "c"] and list(r.held) == ["b"] and not r.notes, str(r))
r, _ = one_run("abc", spoils, broken_proof="x")
check("but not when that program was broken before: then all go in, and it is noted",
      sorted(r.moved) == ["a", "b", "c"] and not r.held and r.notes == {"x": "the proof of x is broken"}, str(r))
r, prover = one_run("abc", lambda new: m.Failure("Linda said nothing"))
check("Sona itself is broken: nothing moves, and that is what it says",
      not r.moved and not r.held and "Linda" in r.sona_fault and prover.asked == ["abc", ""], str(r))
r, prover = one_run("a", breaks("a"))
check("a single one that breaks Sona is held back, and Sona was asked first",
      not r.moved and list(r.held) == ["a"] and not r.sona_fault and prover.asked == ["a", ""], str(prover.asked))
r, _ = one_run("abcde", trouble={"a": "look", "b": "move", "c": "surprise", "d": "surprise in move"})
check("those that can't be looked up or downloaded hold back nobody, whatever went wrong",
      list(r.moved) == ["e"] and sorted(r.held) == list("abcd") and "nobody thought of this" in r.held["c"]
      and "nor of this" in r.held["d"], str(r))
r, prover = one_run("abc", until=time.time() - 1)
check("out of time before the start: nothing is tried, and each one waits for tomorrow",
      not r.moved and not prover.asked and sorted(r.held) == list("abc") and "tomorrow" in r.held["a"])
r, _ = one_run("abc", lambda new: no_build("b")(new) or m.Failure(m.NO_TIME, late=True))
check("out of time in the middle: that is said of the ones it is true of",
      not r.moved and r.held == {"a": m.NO_TIME, "b": "b does not build", "c": m.NO_TIME}, str(r))
m.write_json(m.VERSIONS, {"a": 2})
r = m.refresh([Made("a")], lambda: 1 / 0, say=lambda s: None)
check("nothing newer: nothing is built", r == m.Result({}, {}, None))
for fails in (False, True):
    prover = MadeProver(lambda new, f=fails: m.Failure("Linda said nothing") if f else None)
    r = m.refresh([Made("a")], lambda p=prover: p, say=lambda s: None, anyway=True)
    check("nothing newer, but asked to try it anyway: Sona as it is, is proven, " +
          ("and its fault is said" if fails else "and all is well"),
          prover.asked == [""] and r == m.Result({}, {}, "Linda said nothing" if fails else None), str(r))
prover = MadeProver(lambda new: None, broken_proof="x")
r = m.refresh([Made("a")], lambda: prover, say=lambda s: None, noted=["x", "y", "late"])
check("those that did not pass their tests last time are asked again, also when nothing is newer",
      sorted(r.notes) == ["late", "x"] and "broken" in r.notes["x"] and "no time" in r.notes["late"]
      and not prover.asked, str(r))


# ----- the report -----

def reported(result, part="programs", **more):
    folder = tempfile.mkdtemp(dir=scratch)
    m.report(folder, result, part, **more)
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
publish = real("tools/publish-refresh.sh")
out = reported(m.Result({"nixpkgs": "1 → 2"}, {}, None, {"dice": "it ended at once"}), "core")
check("a program that is broken now is named, in the words the next run looks for",
      re.search(r"^\*\*dice\*\* does not pass its own tests ", out["held.md"], re.M)
      and "does not pass its own tests " in publish and "it ended at once" in out["held.md"]
      and "dice" in out["body.md"], out["held.md"])
out = reported(m.Result({"nixpkgs": "1 → 2"}, {}, None, {m.INSTALLER: "a line has moved"}), "core")
check("an installer that no longer fits is said as that, and is named for the next run too",
      re.search(r"^\*\*installer\*\* does not pass its own tests .* no new install disc can be made", out["held.md"], re.M)
      and "a line has moved" in out["held.md"], out["held.md"])
names = [f"program-{i:02}" for i in range(80)]
out = reported(m.Result({}, {n: f"{n} began\n" + "x" * 90000 + f"\n{n} ended" for n in names}, "y" * 90000,
                        {"dice": "z" * 90000}), "core")
check("many long reasons still fit into one issue on GitHub, each with its beginning and its end",
      len(out["held.md"]) < 65000 and all(f"**{n}** stays" in out["held.md"] and f"{n} began" in out["held.md"]
                                          and f"{n} ended" in out["held.md"] for n in names), str(len(out["held.md"])))

fresh()
radio = m.TeamProgram("dice")
found = m.unread_versions([radio])
check("a newer version that a person has to read: what changed, and what to do then",
      f"/sona-groop/dice/compare/{'1' * 40}...{'2' * 40}" in found["dice"] and "--only dice" in found["dice"], str(found))
out = reported(m.Result({}, {}, None), unread=found, copies={"radio": "It is old."})
check("the report says that, and which copies are behind",
      "**dice** has a newer version that nobody" in out["held.md"] and "**radio**: It is old." in out["held.md"])

DAY = 86400
age = {"https://github.com/someone/radio.git": 5 * DAY, "https://github.com/someone/player": 5 * DAY}
there = {"sona-linux/radio": {"HEAD": "1" * 40}, "https://github.com/someone/radio.git": {"HEAD": "1" * 40},
         "sona-linux/speech": {"HEAD": "7" * 40, "refs/heads/master": "3" * 40},
         "https://git.example.org/speech.git": {"HEAD": "3" * 40},
         "sona-linux/player-releases": {"refs/tags/v1.0": "1" * 40},
         "https://github.com/someone/player": {"refs/tags/v1.0": "1" * 40}}
m.ls_remote = lambda repo: there[repo]
m.commit_time = lambda where, ref: time.time() - age[where]
files = {f"https://github.com/someone/player/releases/download/v{v}/p-{v}.zip" for v in ("1.0", "1.1")}
m.web = lambda url, only_ask=False: url in files
check("copies that have what their originals have are fine", m.behind() == {}, str(m.behind()))
files.clear()
check("a version that its maker took back, though the copy has it, is named",
      list(m.behind()) == ["player-releases"] and "take it back?" in m.behind()["player-releases"], str(m.behind()))
files |= {f"https://github.com/someone/player/releases/download/v{v}/p-{v}.zip" for v in ("0.9", "1.0", "1.1")}
there["https://github.com/someone/player"] = {"refs/tags/v0.9": "1" * 40}
check("also when it took the version's name away with it",
      list(m.behind()) == ["player-releases"] and "version 1.0 any more" in m.behind()["player-releases"], str(m.behind()))
there["https://github.com/someone/player"] = {"refs/tags/v1.0": "1" * 40}
there["https://github.com/someone/radio.git"] = {"HEAD": "2" * 40}
there["https://github.com/someone/player"]["refs/tags/v1.2"] = "3" * 40
check("a copy that is five days behind is named; a release whose file is not out yet is not",
      list(m.behind()) == ["radio"] and "does not have the newest" in m.behind()["radio"], str(m.behind()))
there["https://github.com/someone/player"]["refs/tags/v1.1"] = "2" * 40
check("a release that was not copied is named", sorted(m.behind()) == ["player-releases", "radio"], str(m.behind()))
age = {n: 0.5 * DAY for n in age}
check("what came out today is not late", m.behind() == {}, str(m.behind()))
del there["https://git.example.org/speech.git"]
check("an original that can't be read is said", "could not be seen" in m.behind().get("speech", ""), str(m.behind()))

git = os.path.join(scratch, "git")
quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
             env={**os.environ, "HOME": scratch, "GIT_CONFIG_NOSYSTEM": "1", "GIT_COMMITTER_DATE": "1790000000 +0000"})
subprocess.run(["git", "init", "-q", git], **quiet)
subprocess.run(["git", "-C", git, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-q",
                "--allow-empty", "-m", "Made up"], **quiet)
m.command = real_command
again = tool("refresh-programs")
check("when a commit was made is read from its repository", again.commit_time("file://" + git, "HEAD") == 1790000000)
check("and so are its branches and tags", "HEAD" in real_ls_remote("file://" + git))


# ----- the workflow -----

flow = real(".github/workflows/refresh-versions.yml")
check("the workflow runs this tool for both parts",
      "tools/refresh-programs.py run --part programs" in flow and "tools/refresh-programs.py run --part core" in flow)
check("and has no list of names of its own", "flake update" not in flow)
core = flow[flow.index("\n  system:"):] if "\n  system:" in flow else ""
check("the core is refreshed even when the programs' part failed", re.search(r"if:.*!cancelled\(\)", core))
check("and what each part found is put on GitHub",
      all(f"tools/publish-refresh.sh {part} report" in flow for part in ("programs", "core")))
check("both parts get a computer that can start programs, and ask again about what did not pass",
      flow.count("uses: ./.github/actions/nix-computer") == 2 and flow.count("--noted $noted") == 2)
check("what computers would have to build is built after each merge, as a merge by GitHub's token starts nothing",
      flow.count("gh workflow run ready-built.yml") == 2 and "workflow_run" not in real(".github/workflows/ready-built.yml"))
check("every file the tool writes goes into the pull request",
      all(f in publish for f in m.FILES), ", ".join(f for f in m.FILES if f not in publish))

if failures:
    print(f"\n{len(failures)} failed.")
    sys.exit(1)
print("\nAll good.")

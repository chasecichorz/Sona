#!/usr/bin/env python3
"""checks/community-test.py: Sona Community's side in Sona
(sona-tools/sona_community.py, "sona community", and its tab completion),
with a catalog in a scratch folder and stand-ins for nix and gh
(checks/community-standins.py). Nothing is built, installed or sent:
HOME is a scratch folder, and nothing reaches GitHub.

    python3 checks/community-test.py [SONA-REPO-FOLDER]

It proves: the list is read, kept, and still shown (with a note) when
the catalog can't be reached; every line says it is not checked by the
Sona team; the first install asks once, and "no" installs nothing; a
program is installed with nix profile add from the catalog's flake, and
remembered; an update is offered only when the program's commit changed,
and is built before the old version goes, so that one that fails takes
nothing away; if putting it in fails, the old version comes back; Nix
goes without the stores that are down; what is installed isn't forgotten
while nix can't say it, or while an update runs; a program that was taken
down is warned about and can't be installed; search and remove work;
submitting finds the license (and stops without one), the commit, the
hash, the recipe and a go or rust program's hash, tries the build, and
opens the pull request (fork, one file on a branch, pull request on
sona-community); GitHub's one-time code is read from gh; and "sona
community" runs the same, with the stand-ins found first on PATH.
"""

import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
STANDINS = os.path.join(TOP, "checks", "community-standins.py")
work = tempfile.mkdtemp(prefix="community-test-")
HOME = os.path.join(work, "home")
SD = os.path.join(work, "standins")
BIN = os.path.join(work, "bin")
CAT = os.path.join(work, "catalog")
for d in (HOME, SD, BIN, CAT, os.path.join(SD, "repos")):
    os.makedirs(d)
os.environ.update(HOME=HOME, XDG_CACHE_HOME=os.path.join(HOME, ".cache"),
                  XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local", "state"),
                  XDG_DATA_HOME=os.path.join(HOME, ".local", "share"),
                  STANDIN_DIR=SD, SONA_COMMUNITY_URL=CAT, SONA_COMMUNITY_FLAKE="path:" + CAT,
                  SONA_COMMUNITY_NIX=os.path.join(BIN, "nix"),
                  SONA_COMMUNITY_GH=os.path.join(BIN, "gh"),
                  PATH=BIN + os.pathsep + os.environ.get("PATH", ""))
for who in ("nix", "gh"):
    with open(os.path.join(BIN, who), "w") as f:
        f.write(f"#!{sys.executable}\nimport os, sys\n"
                f"os.execv({sys.executable!r}, [{sys.executable!r}, '-I', {STANDINS!r}, "
                f"{who!r}] + sys.argv[1:])\n")
    os.chmod(os.path.join(BIN, who), 0o755)

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else f" ({detail})"),
          flush=True)
    if not ok:
        failures.append(what)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=2))


def remembered():
    with open(os.path.join(HOME, ".local", "state", "sona", "community.json")) as f:
        return {name: entry["rev"] for name, entry in json.load(f)["installed"].items()}


def calls(who=None):
    try:
        with open(os.path.join(SD, "calls")) as f:
            got = [json.loads(line) for line in f]
    except OSError:
        return []
    return [c[1:] for c in got if who is None or c[0] == who]


def index(programs, rev="1" * 40):
    write(os.path.join(CAT, "index.json"), {"format": 1, "catalogRev": rev, "programs": programs})


def takedowns(items):
    write(os.path.join(CAT, "takedowns.json"), {"takedowns": items})


HELLO = {"name": "hello-talk", "about": "Says hello aloud", "author": "Pat Example",
         "homepage": "https://github.com/pat/hello-talk", "license": "MIT",
         "source": "https://github.com/pat/hello-talk", "rev": "e" * 40}
CLOCK = {"name": "big-clock", "about": "A talking clock for the terminal", "author": "Sam",
         "homepage": "https://github.com/sam/big-clock", "license": "GPL-3.0-or-later",
         "source": "https://github.com/sam/big-clock", "rev": "f" * 40}
index([HELLO, CLOCK])
takedowns([])
for f in ("flake.nix", "flake.lock", "build.nix"):
    write(os.path.join(CAT, f), "# stand-in\n")

loader = importlib.machinery.SourceFileLoader(
    "sona_community", os.path.join(TOP, "sona-tools", "sona_community.py"))
spec = importlib.util.spec_from_loader("sona_community", loader)
C = importlib.util.module_from_spec(spec)
loader.exec_module(C)
C.NIX = [os.path.join(BIN, "nix")]
C.GH = [os.path.join(BIN, "gh")]
C.is_public = lambda owner, repo: os.path.isdir(os.path.join(SD, "repos", f"{owner}__{repo}"))


def run_cli(args, answers=()):
    out, asked = [], []
    answers = list(answers)

    def ask(q):
        asked.append(q)
        return answers.pop(0) if answers else False
    code = C.cli(args, out.append, ask)
    return code, "\n".join(out), asked


# ----- the list -----
code, out, _ = run_cli(["list"])
check("list shows both programs", code == 0 and "hello-talk: Says hello aloud" in out
      and "big-clock" in out, out)
check("every line says it is not checked by the Sona team",
      all(C.NOT_CHECKED in line for line in out.splitlines()), out)
check("the list is kept in the cache",
      os.path.exists(os.path.join(HOME, ".cache", "sona", "community", "index.json")))

C.INDEX_URL = os.path.join(work, "nowhere")
code, out, _ = run_cli(["list"])
check("without the catalog, the kept list is shown, with a note",
      code == 0 and "couldn't be reached" in out and "hello-talk" in out, out)
shutil.rmtree(os.path.join(HOME, ".cache"))
code, out, _ = run_cli(["list"])
check("without the catalog and without a kept list, it says so plainly",
      code == 1 and "couldn't be downloaded" in out and "Traceback" not in out, out)
C.INDEX_URL = CAT

# ----- installing -----
code, out, asked = run_cli(["install", "hello-talk"], [False])
check("the first install asks once, and no installs nothing",
      code == 1 and len(asked) == 1 and "not check" in asked[0]
      and not any(c[:2] == ["profile", "add"] for c in calls("nix")), out)
code, out, asked = run_cli(["install", "hello-talk"], [True])
adds = [c for c in calls("nix") if c[:2] == ["profile", "add"]]
check("yes installs it with nix profile add from the catalog's flake",
      code == 0 and adds and adds[-1][2] == f"path:{CAT}#hello-talk", f"{out} {adds}")
state = json.load(open(os.path.join(HOME, ".local", "state", "sona", "community.json")))
check("what was installed, and at which commit, is remembered",
      state["installed"]["hello-talk"]["rev"] == "e" * 40, state)
code, out, asked = run_cli(["install", "big-clock"], [])
check("the question is asked only the first time", code == 0 and not asked, out)
code, out, _ = run_cli(["install", "hello-talk"])
check("installing it again says it is there", "already installed" in out, out)
code, out, _ = run_cli(["install", "no-such"])
check("an unknown name is said plainly", code == 1 and "no community program called" in out,
      out)
check("Sona Community lives at sona-linux/sona-community, Sona's home since December 23, 2026",
      C.CATALOG_REPO == "sona-linux/sona-community")
C.FLAKE = "github:sona-linux/sona-community"
check("from GitHub, the flake is pinned to the catalog's commit",
      C.flake_ref(C.load_catalog(), "x") == "github:sona-linux/sona-community/" + "1" * 40
      + "#x")
C.FLAKE = "path:" + CAT
code, out, _ = run_cli(["list"])
check("the list says which ones are installed", "hello-talk: Says hello aloud. By Pat Example."
      " Installed." in out, out)

# ----- updates -----
code, out, _ = run_cli(["update"])
check("nothing to update while the commits are the same", "up to date" in out, out)
# From GitHub, so that each catalog commit has an address of its own.
# Installed before Sona moved to sona-linux (December 23, 2026), from the
# old address, which GitHub sends on; the update uses the new one.
C.FLAKE = "github:chasecichorz/sona-community"
run_cli(["remove", "hello-talk"])
run_cli(["install", "hello-talk"])
C.FLAKE = "github:sona-linux/sona-community"
index([dict(HELLO, rev="9" * 40), CLOCK], rev="2" * 40)
code, out, _ = run_cli(["list"])
check("a new commit is offered as an update, not made", "an update is available" in out
      and json.load(open(os.path.join(HOME, ".local", "state", "sona", "community.json")))
      ["installed"]["hello-talk"]["rev"] == "e" * 40, out)
waits = C.waiting(C.load_catalog())
check("Sona Manager says so without its page open", waits == [(
      ["hello-talk " + "9" * 40], "Sona Community has a newer version of hello-talk. You can "
      "update it in Sona Manager, Community Programs.", False)], waits)
write(os.path.join(SD, "fail-list"), "")
check("nix can't say what is installed: nothing is forgotten",
      set(C.installed()) == {"hello-talk", "big-clock"} == set(remembered()), remembered())
os.remove(os.path.join(SD, "fail-list"))
# The new one is built while the old one is still there.
write(os.path.join(SD, "fail-build-" + "2" * 40), "")
before = len(calls("nix"))
code, out, _ = run_cli(["update", "hello-talk"])
os.remove(os.path.join(SD, "fail-build-" + "2" * 40))
check("a new version that can't be downloaded or built takes nothing away",
      code == 1 and "you still have the version you had: error: unable to download" in out
      and not [c for c in calls("nix")[before:] if c[:2] == ["profile", "remove"]]
      and remembered().get("hello-talk") == "e" * 40, out)
# While they are exchanged, a program is out of the profile for a moment, and
# something can look just then: a notice, or the list in another window.
real, seen = C._nix, []


def looked_at(args, **kw):
    if args[:2] == ["profile", "add"]:
        seen.append((sorted(C.installed(forget=False)), sorted(remembered())))
        C.installed()
    return real(args, **kw)


write(os.path.join(SD, "fail-add-" + "2" * 40), "")
C._nix = looked_at
before = len(calls("nix"))
code, out, _ = run_cli(["update", "hello-talk"])
C._nix = real
steps = [c[:2] for c in calls("nix")[before:] if c[0] == "build" or c[:2] == ["profile", "remove"]]
check("it is built first", steps == [["build", "--no-link"], ["profile", "remove"]], steps)
os.remove(os.path.join(SD, "fail-add-" + "2" * 40))
check("a notice that looks while an update runs forgets nothing",
      seen[0] == (["big-clock"], ["big-clock", "hello-talk"]), seen)
check("nor does the update forget it, whatever else looked", remembered().get("hello-talk") == "e" * 40,
      remembered())
check("a failed update says so, and the version from before is back",
      code == 1 and "the version you had is back" in out
      and json.load(open(os.path.join(SD, "profile.json")))["hello-talk"]["originalUrl"]
      == "github:chasecichorz/sona-community/" + "1" * 40 + "#hello-talk", out)
# Sona Manager's nix_env says which stores answer (checks/updates-connection-test.py).
run_it, given = subprocess.run, []
C.nix_env = lambda: dict(os.environ, NIX_CONFIG="substituters = https://there.example")
C.subprocess.run = lambda cmd, **kw: (given.append((cmd[1:3], (kw.get("env") or {}).get("NIX_CONFIG"))),
                                      run_it(cmd, **kw))[1]
code, out, _ = run_cli(["update"])
C.subprocess.run, C.nix_env = run_it, None
check("Nix builds without the stores that are down, and is asked as always",
      {(" ".join(c), bool(e)) for c, e in given} == {("build --no-link", True), ("profile add", True),
                                                     ("profile remove", False), ("profile list", False)}, given)
check("update brings the new commit, from the new address", code == 0 and "Updated hello-talk" in out
      and json.load(open(os.path.join(HOME, ".local", "state", "sona", "community.json")))
      ["installed"]["hello-talk"]["rev"] == "9" * 40
      and json.load(open(os.path.join(SD, "profile.json")))["hello-talk"]["originalUrl"]
      == "github:sona-linux/sona-community/" + "2" * 40 + "#hello-talk", out)
check("and then nothing waits any more", C.waiting(C.load_catalog()) == [])
C.FLAKE = "path:" + CAT

# ----- search, remove -----
code, out, _ = run_cli(["search", "talking", "clock"])
check("search finds by its words", "big-clock" in out and "hello-talk" not in out, out)
code, out, _ = run_cli(["search", "nothing-like-this"])
check("search with no match says so", "No community programs found" in out, out)
code, out, _ = run_cli(["remove", "big-clock"])
check("remove takes it out of the profile",
      code == 0 and "big-clock" not in json.load(open(os.path.join(SD, "profile.json"))), out)
code, out, _ = run_cli(["remove", "big-clock"])
check("removing one that isn't installed says so", code == 1 and "isn't installed" in out, out)

# ----- taken down -----
index([CLOCK], rev="3" * 40)
takedowns([{"name": "hello-talk", "reason": "it sent your files away"}])
code, out, _ = run_cli(["list"])
check("a program that was taken down is warned about, with how to remove it",
      "Warning: hello-talk was taken down" in out and "sona community remove hello-talk" in out
      and "TAKEN DOWN" in out, out)
waits = C.waiting(C.load_catalog())
check("and that is a warning, which comes at once", len(waits) == 1 and waits[0][2]
      and "Warning: hello-talk was taken down" in waits[0][1]
      and "it sent your files away. You can remove it in Sona Manager" in waits[0][1], waits)
code, out, _ = run_cli(["install", "hello-talk"])
check("and it can't be installed", code == 1 and "taken down" in out, out)
code, out, _ = run_cli(["update", "hello-talk"])
check("nor updated", code == 1 and "taken down" in out, out)
code, out, _ = run_cli(["remove", "hello-talk"])
check("but it can be removed", code == 0 and "Removed hello-talk" in out, out)
takedowns([])

# A program removed another way (nix profile remove) is forgotten here.
index([HELLO, CLOCK])
run_cli(["install", "hello-talk"])
prof = json.load(open(os.path.join(SD, "profile.json")))
del prof["hello-talk"]
write(os.path.join(SD, "profile.json"), prof)
check("one removed some other way is forgotten", "hello-talk" not in C.installed())
write(os.path.join(SD, "fail-list"), "")
code, out, _ = run_cli(["install", "big-clock"])
os.remove(os.path.join(SD, "fail-list"))
check("installing works when nix can't list what there is",
      code == 0 and "Installed big-clock" in out, out)
run_cli(["remove", "big-clock"])
write(os.path.join(SD, "profile.json"), {"big-clock": {"originalUrl": "flake:other"}})
code, out, _ = run_cli(["install", "big-clock"])
check("a program of the same name from elsewhere isn't replaced",
      code == 1 and "Something else called big-clock" in out, out)
write(os.path.join(SD, "profile.json"), {})

# ----- submitting -----
MIT = ("MIT License\n\nCopyright (c) 2026 Pat\n\nPermission is hereby granted, free of "
       "charge, to any person obtaining a copy of this software...")
GPL = "GNU GENERAL PUBLIC LICENSE\n   Version 3, 29 June 2007\n..."
repo = os.path.join(SD, "repos", "pat__hello-talk")
write(os.path.join(repo, "LICENSE"), MIT)
write(os.path.join(repo, "package.nix"), "{ stdenv }: stdenv.mkDerivation { }\n")
logged = []
entry, path = C.make_entry("https://github.com/pat/hello-talk", "Hello-Talk", "Says hello aloud.",
                           "Pat Example", "", logged.append)
check("submit: the license is read from LICENSE", entry["license"] == "MIT", entry)
check("submit: the full commit and the hash are worked out",
      entry["source"]["rev"] == "a" * 40 and entry["source"]["hash"].startswith("sha256-"), entry)
check("submit: the recipe is the program's package.nix", entry["recipe"] == {"kind": "package.nix"})
check("submit: the name is in small letters, and the about without its full stop",
      entry["name"] == "hello-talk" and entry["about"] == "Says hello aloud")
check("submit: the build was tried with exactly this file",
      json.load(open(os.path.join(SD, "built.json"))) == entry)
check("submit: progress is said along the way",
      sum(1 for line in logged if line.startswith("Progress: ")) >= 4, logged)
check("submit: the file is kept", json.load(open(path)) == entry)
entry2, _ = C.make_entry("pat/hello-talk", "hello-talk", "Says hello", "Pat", "v1.0",
                         lambda s: None)
check("submit: a branch or tag gives that commit", entry2["source"]["rev"] == "b" * 40)

os.remove(os.path.join(repo, "LICENSE"))
try:
    C.make_entry("https://github.com/pat/hello-talk", "hello-talk", "x", "Pat", "", lambda s: None)
    check("submit stops without a license", False)
except RuntimeError as e:
    check("submit stops plainly without a license", "No license was found" in str(e), e)

write(os.path.join(repo, "COPYING"), GPL)
write(os.path.join(repo, "main.c"), "/* This program is free software ... either version 3 of "
      "the License, or (at your option) any later version. */\n")
check("submit: GPL with \"any later version\" is GPL-3.0-or-later",
      C.find_license(repo) == "GPL-3.0-or-later", C.find_license(repo))
os.remove(os.path.join(repo, "main.c"))
check("submit: GPL without it is GPL-3.0-only", C.find_license(repo) == "GPL-3.0-only")

rust = os.path.join(SD, "repos", "sam__rusty")
write(os.path.join(rust, "LICENSE"), MIT)
write(os.path.join(rust, "Cargo.toml"), "[package]\nname = \"rusty\"\n")
entry3, _ = C.make_entry("https://github.com/sam/rusty", "rusty", "A rust program", "Sam", "",
                         lambda s: None)
check("submit: a rust program gets its cargoHash from the first build",
      entry3["recipe"] == {"kind": "builder", "builder": "rust",
                           "cargoHash": "sha256-" + "B" * 43 + "="}, entry3)
py = os.path.join(SD, "repos", "sam__pyprog")
write(os.path.join(py, "LICENSE"), MIT)
write(os.path.join(py, "pyproject.toml"), "[build-system]\nrequires = [\"hatchling\"]\n\n"
      "[project]\nname = \"pyprog\"\ndependencies = [\"Requests>=2\", \"pyte\"]\n")
entry4, _ = C.make_entry("https://github.com/sam/pyprog", "pyprog", "A python one", "Sam", "",
                         lambda s: None)
check("submit: a Python program uses Python's builder with its dependencies",
      entry4["recipe"] == {"kind": "builder", "builder": "python", "buildSystem": ["hatchling"],
                           "pythonDependencies": ["requests", "pyte"]}, entry4)
bare = os.path.join(SD, "repos", "sam__bare")
write(os.path.join(bare, "LICENSE"), MIT)
write(os.path.join(bare, "notes.txt"), "hello")
try:
    C.make_entry("https://github.com/sam/bare", "bare", "x", "Sam", "", lambda s: None)
    check("submit stops when it can't tell how to build it", False)
except RuntimeError as e:
    check("submit stops plainly when it can't tell how to build it", "can't tell how" in str(e))
write(os.path.join(SD, "fail-build"), "")
try:
    C.make_entry("https://github.com/pat/hello-talk", "hello-talk", "x", "Pat", "",
                 lambda s: None)
    check("submit stops when it doesn't build", False)
except RuntimeError as e:
    check("submit says plainly that it doesn't build, with Nix's last lines",
          "It does not build" in str(e) and "No rule to make target" in str(e), e)
os.remove(os.path.join(SD, "fail-build"))
for bad, words in (("https://gitlab.com/pat/x", "isn't the address of a GitHub repository"),
                   ("https://github.com/nobody/missing", "is not public")):
    try:
        C.make_entry(bad, "xx", "x", "Pat", "", lambda s: None)
        check(f"submit refuses {bad}", False)
    except RuntimeError as e:
        check(f"submit refuses {bad} plainly", words in str(e), e)
for name in ("A", "has space", "-dash", "x" * 41):
    try:
        C.make_entry("pat/hello-talk", name, "x", "Pat", "", lambda s: None)
        check(f"submit refuses the name {name!r}", False)
    except RuntimeError as e:
        check(f"submit refuses the name {name!r}", "The name must be" in str(e))

check("gh: not signed in is seen", not C.gh_signed_in())
proc, code, url = C.gh_sign_in()
check("gh: the one-time code and its page are read from gh auth login --web",
      code == "ABCD-1234" and url.startswith("https://github.com/login/device"), (code, url))
write(os.path.join(SD, "gh-approve"), "")
proc.wait(timeout=10)
check("gh: signed in once the code was typed", C.gh_signed_in())
logged = []
url = C.open_pull_request(entry, logged.append)
check("pull request: its address is given", url == "https://github.com/sona-linux/sona-community/pull/7")
gh_calls = calls("gh")
check("pull request: Sona Community is forked to the person's account",
      ["repo", "fork", "sona-linux/sona-community", "--clone=false"] in gh_calls, gh_calls)
check("pull request: the fork asks for no --remote (gh 2.108 refuses it with a name)",
      not any(c[:2] == ["repo", "fork"] and any(a.startswith("--remote") for a in c) for c in gh_calls))
old_way = C._gh(["repo", "fork", "sona-linux/sona-community", "--clone=false", "--remote=false"])
check("stand-in gh refuses --remote with a name, as gh 2.108 does",
      old_way.returncode != 0 and "unsupported" in old_way.stderr, old_way.stderr[:120])
write(os.path.join(SD, "gh-fork-fail"), "")
try:
    C.open_pull_request(entry, lambda s: None)
    check("pull request: a failed fork is reported", False)
except RuntimeError as e:
    check("pull request: a failed fork says gh's real error, not the end of its help",
          "HTTP 403" in str(e) and "Usage" not in str(e) and "fork-name" not in str(e), e)
os.remove(os.path.join(SD, "gh-fork-fail"))
put = json.load(open(os.path.join(SD, "pr-put.json")))
check("pull request: exactly the one file, in the fork, on a new branch",
      put["where"] == "repos/tester/sona-community/contents/programs/hello-talk.json"
      and put["branch"].startswith("add-hello-talk-")
      and json.load(open(os.path.join(SD, "pr-file.json"))) == entry, put)
pr = json.load(open(os.path.join(SD, "pr.json")))
check("pull request: on sona-community's main, from the fork's branch",
      pr["--repo"] == "sona-linux/sona-community" and pr["--base"] == "main"
      and pr["--head"] == "tester:" + put["branch"], pr)
check("pull request: only these gh calls, all to the stand-in",
      all(c[0] in ("auth", "api", "repo", "pr") for c in gh_calls))

# ----- promoted into Sona's own programs -----
TEAM = os.path.join(work, "programs.json")
C.TEAM_FILE = TEAM
write(TEAM, {"programs": [{"id": "brave", "name": "Brave", "installed": True}]})
write(os.path.join(SD, "profile.json"), {})
run_cli(["install", "hello-talk"])
check("not promoted: nothing about Sona's own programs",
      C.switches(C.load_catalog()) == [] and "Sona's own" not in run_cli(["list"])[1])
index([dict(HELLO, promoted_to="team", team_id="hello"), CLOCK], rev="5" * 40)
code, out, _ = run_cli(["list"])
check("promoted, but this Sona doesn't have it yet: still a community program",
      "hello-talk: Says hello aloud. By Pat Example. Installed." in out, out)
write(TEAM, {"programs": [{"id": "hello", "name": "Hello Talk", "installed": False}]})
code, out, _ = run_cli(["list"])
check("promoted: the line says it is one of Sona's own now, and offers the switch",
      "Now one of Sona's own programs, checked by the Sona team, called Hello Talk. You have "
      "the community copy" in out and "To switch: sona add hello, then sona community "
      "remove hello-talk" in out, out)
waits = C.waiting(C.load_catalog())
check("promoted: Sona Manager says so without its page open", len(waits) == 1
      and "hello-talk is now one of Sona's own programs" in waits[0][1] and not waits[0][2], waits)
# The list can still have a program that was taken down, also at a new commit.
index([dict(HELLO, promoted_to="team", team_id="hello", rev="8" * 40), CLOCK], rev="5" * 40)
takedowns([{"name": "hello-talk", "reason": "it sent your files away"}])
waits = C.waiting(C.load_catalog())
check("taken down as well: to remove it is all that is said", len(waits) == 1 and waits[0][2]
      and "taken down" in waits[0][1] and "You can remove it" in waits[0][1], waits)
takedowns([])
run_cli(["remove", "hello-talk"])
code, out, _ = run_cli(["install", "hello-talk"])
check("promoted: installing it points to Sona's own one",
      code == 1 and "sona add hello" in out and "hello-talk" not in
      json.load(open(os.path.join(SD, "profile.json"))), out)
index([HELLO, CLOCK], rev="6" * 40)
write(TEAM, {"programs": [{"id": "hello", "name": "Hello Talk", "fromCommunity": "hello-talk",
                           "installed": True}]})
check("Sona's own entry saying fromCommunity is enough",
      C.promoted(C.load_catalog(), "hello-talk")["id"] == "hello")
C.TEAM_FILE = os.path.join(work, "no-such-file.json")
index([HELLO, CLOCK])
write(os.path.join(SD, "profile.json"), {})

# ----- "sona community", as a program -----
env = dict(os.environ)
# Sona Manager puts NixOS's folders first on PATH: the stand-ins are
# handed over by name, and that is what it uses.
r = subprocess.run([sys.executable, "-I", "-c",
                    "import importlib.machinery as m, sys; "
                    "c = m.SourceFileLoader('c', sys.argv[1]).load_module(); "
                    "print(c.NIX[0]); print(c.gh_command()[0])",
                    os.path.join(TOP, "sona-tools", "sona_community.py")],
                   env=env, capture_output=True, text=True)
check("the stand-ins are the nix and gh that are used",
      r.stdout.split() == [os.path.join(BIN, "nix"), os.path.join(BIN, "gh")], r.stdout + r.stderr)
index([HELLO, CLOCK], rev="4" * 40)
n_before = len(calls("nix"))
r = subprocess.run([sys.executable, os.path.join(TOP, "sona-tools", "sona"), "community", "list"],
                   env=env, capture_output=True, text=True, timeout=120)
check("sona community list runs", r.returncode == 0 and "hello-talk" in r.stdout
      and len(calls("nix")) > n_before, r.stdout + r.stderr)
r = subprocess.run([sys.executable, os.path.join(TOP, "sona-tools", "sona"), "community",
                    "install", "big-clock"], env=env, capture_output=True, text=True,
                   timeout=120, input="")
check("sona community install works from the terminal (asked before, so not again)",
      r.returncode == 0 and "Installed big-clock" in r.stdout, r.stdout + r.stderr)
r = subprocess.run([sys.executable, os.path.join(TOP, "sona-tools", "sona"), "community",
                    "frobnicate"], env=env, capture_output=True, text=True, timeout=120)
check("sona community with something unknown shows how to use it",
      r.returncode == 2 and "sona community submit REPO" in r.stdout, r.stdout)

# ----- tab completion -----
bash = shutil.which("bash")
script = (f"source {os.path.join(TOP, 'sona-tools', 'completions', 'sona.bash')}\n"
          "COMP_WORDS=(sona community ''); COMP_CWORD=2; _sona_complete; echo \"${COMPREPLY[*]}\"\n"
          "COMP_WORDS=(sona community install ''); COMP_CWORD=3; _sona_complete; "
          "echo \"${COMPREPLY[*]}\"\n"
          "COMP_WORDS=(sona comm); COMP_CWORD=1; _sona_complete; echo \"${COMPREPLY[*]}\"\n")
write(os.path.join(work, "complete.sh"), script)
r = subprocess.run([bash, "--norc", "--noprofile", os.path.join(work, "complete.sh")], env=env,
                   capture_output=True, text=True)
lines = r.stdout.splitlines()
check("bash completes sona community's words, the names, and the command",
      len(lines) == 3 and lines[0].split() == ["list", "search", "install", "remove", "update",
                                               "submit"]
      and sorted(lines[1].split()) == ["big-clock", "hello-talk"] and lines[2] == "community",
      r.stdout + r.stderr)
zsh = shutil.which("zsh")
if zsh:
    r = subprocess.run([zsh, "-n", os.path.join(TOP, "sona-tools", "completions", "_sona")],
                       capture_output=True, text=True)
    check("the zsh completion reads cleanly", r.returncode == 0, r.stderr)

shutil.rmtree(work, ignore_errors=True)
if failures:
    print(f"\n{len(failures)} FAILED:")
    for f in failures:
        print("  " + f)
    sys.exit(1)
print("\nAll Sona Community tests passed.")

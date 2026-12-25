# checks/contributed-program-test.py: the Contributed program check
# (tools/contributed-program-check.py) on made-up pull requests.
#
#     python3 checks/contributed-program-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python and
# git. Everything happens in a scratch git repository with a copy of the
# program lists; nix and GitHub are stand-ins, so nothing is fetched,
# built or merged.
#
# What it proves: a pull request that adds one program with a recipe
# passes; one that also changes a file of Sona itself is sent to a
# maintainer, but only noted on a branch of Sona's own repository; a
# short rev, a hash in the wrong form, a missing field or an unknown one,
# a taken id or command, an orphan recipe, a recipe that downloads
# something else (however its fingerprint is written) and a program moved to
# another repository are each caught; a wrong hash, no license file, an unfree
# license and a failed build are each caught with what to fix; and the
# merge gate merges a fork's pull request only when the check passed on
# its newest commit, a trusted reviewer approved that very commit, nobody
# trusted asks for changes, and it touches nothing but allowed paths.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="contributed-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
os.environ.update(HOME=scratch, GIT_CONFIG_NOSYSTEM="1",
                  GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                  GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

failures = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


loader = importlib.machinery.SourceFileLoader(
    "cpc", os.path.join(TOP, "tools", "contributed-program-check.py"))
spec = importlib.util.spec_from_loader("cpc", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

REPO = os.path.join(scratch, "sona")
os.makedirs(os.path.join(REPO, "team-software"))
os.makedirs(os.path.join(REPO, "sona-tools"))
shutil.copyfile(os.path.join(TOP, "team-software", "catalog.json"), os.path.join(REPO, "team-software", "catalog.json"))
shutil.copyfile(os.path.join(TOP, "sona-tools", "catalog.json"), os.path.join(REPO, "sona-tools", "catalog.json"))
with open(os.path.join(REPO, "WHATS-NEW.txt"), "w") as f:
    f.write("What's new\n")
with open(os.path.join(REPO, "sona.nix"), "w") as f:
    f.write("{ }\n")
os.chdir(REPO)


def git(*args):
    subprocess.run(["git", "-c", "init.defaultBranch=main", *args], check=True,
                   capture_output=True)


git("init", "-q")
git("add", "-A")
git("commit", "-q", "-m", "base")
git("tag", "base")

GOOD = {
    "name": "Talking Dice",
    "about": "roll dice and hear them",
    "by": "A Contributor",
    "version": "1.0.0",
    "repo": "someone/talking-dice",
    "rev": "0123456789abcdef0123456789abcdef01234567",
    "hash": "sha256-" + "A" * 43 + "=",
    "commands": ["talking-dice"],
}
RECIPE = "{ stdenvNoCC, src, app }: stdenvNoCC.mkDerivation { pname = \"talking-dice\"; inherit (app) version; inherit src; }\n"

# What the stand-in nix answers. Each scenario changes it.
nix = {}


def reset_nix():
    nix.clear()
    nix.update(hash=GOOD["hash"], license="GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007",
               meta=[], builds=True, programs=True, system=True, prefetch=True,
               names=None)


def stand_in_run(cmd, timeout=None):
    args = " ".join(cmd)
    if cmd[:3] == ["nix", "flake", "prefetch"]:
        if not nix["prefetch"]:
            return False, "", "error: not found"
        store = os.path.join(scratch, "store-src")
        shutil.rmtree(store, ignore_errors=True)
        os.makedirs(store)
        if nix["license"] is not None:
            with open(os.path.join(store, "LICENSE"), "w") as f:
                f.write(nix["license"])
        return True, json.dumps({"hash": nix["hash"], "storePath": store}), ""
    if "systemPackages" in args:
        return True, json.dumps(["linda", "brave", "firefox"]), ""
    if "builtins.attrNames" in args:
        with open(os.path.join(REPO, "team-software", "catalog.json")) as f:
            names = list(json.load(f))
        if nix["names"] is not None:
            names = nix["names"]
        return True, json.dumps(names), ""
    if "meta.license" in args:
        return True, json.dumps(nix["meta"]), ""
    if "lib.teamPrograms." in args and cmd[1] == "build":
        return nix["builds"], "/nix/store/x", "" if nix["builds"] else "error: builder failed\ncannot find gtk"
    if "checks.x86_64-linux.programs" in args:
        return nix["programs"], "", "" if nix["programs"] else "FAIL something"
    if "systemWithPrograms" in args:
        return nix["system"], "/nix/store/y.drv", "" if nix["system"] else "error: option does not exist"
    raise AssertionError("unexpected command: " + args)


m.run = stand_in_run


def scenario(change, same_repo=False, offline=False):
    """Make the change on a fresh branch, run check, return (exit, report)."""
    git("checkout", "-q", "-f", "base")
    git("clean", "-qfdx")
    reset_nix()
    with open("team-software/catalog.json") as f:
        cat = json.load(f)
    change(cat)
    with open("team-software/catalog.json", "w") as f:
        json.dump(cat, f, indent=2)
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", "change")
    report = os.path.join(scratch, "report.md")
    result = os.path.join(scratch, "result.json")
    args = types.SimpleNamespace(base="base", same_repo=same_repo, report=report,
                                 result=result, offline=offline, quiet=True)
    code = m.check(args)
    with open(report) as f:
        text = f.read()
    with open(result) as f:
        json.load(f)
    return code, text


def add(entry=None, recipe=RECIPE, pid="talking-dice"):
    def change(cat):
        cat[pid] = dict(GOOD if entry is None else entry)
        if recipe is not None:
            with open(f"team-software/{pid}.nix", "w") as f:
                f.write(recipe)
    return change


def but(**kw):
    e = dict(GOOD)
    for k, v in kw.items():
        if v is None:
            e.pop(k, None)
        else:
            e[k] = v
    return e


# Scope by itself.
ok, bad, ids = m.scope(["team-software/catalog.json", "team-software/talking-dice.nix", "WHATS-NEW.txt"])
check("scope: the catalog, one recipe and WHATS-NEW.txt are allowed", ok and ids == ["talking-dice"])
for path in ["team-software/packages.nix", "flake.nix", ".github/workflows/x.yml",
             "team-software/virtual-machines/vmctl.nix", "tools/contributed-program-check.py",
             "team-software/Big.nix", "team-software/a.nix", "team-software/x/../flake.nix"]:
    check(f"scope: {path} needs a maintainer", not m.scope(["team-software/catalog.json", path])[0])

# A good new program.
code, text = scenario(add())
check("a new program with a recipe passes", code == 0 and "passed" in text.splitlines()[0]
      and "Problem" not in text and "it builds" in text and "evaluates" in text
      and "license is free" in text)

# Also WHATS-NEW.txt.
def with_news(cat):
    add()(cat)
    with open("WHATS-NEW.txt", "a") as f:
        f.write("Talking Dice is new.\n")
code, text = scenario(with_news)
check("WHATS-NEW.txt may change too", code == 0)

# Sona itself.
def touches_sona(cat):
    add()(cat)
    with open("sona.nix", "w") as f:
        f.write("{ evil = true; }\n")
code, text = scenario(touches_sona)
check("a change to Sona itself is for a maintainer", code == 1
      and "a maintainer must review this" in text.splitlines()[0]
      and "This change touches Sona itself; a maintainer must review it." in text
      and "sona.nix" in text and "it builds" not in text)
code, text = scenario(touches_sona, same_repo=True)
check("on Sona's own branch it is only a note, and the program is still tried",
      code == 0 and "Note: This change touches Sona itself" in text and "it builds" in text)

# The catalog entry's fields.
cases = [
    ("a short rev", but(rev="0123456"), '"rev" must be the full commit id'),
    ("a hash in the wrong form", but(hash="0123abc"), '"hash" must look like sha256-'),
    ("a missing about", but(about=None), '"about" is missing'),
    ("an empty name", but(name=" "), '"name" is missing or empty'),
    ("a missing version", but(version=None), '"version" is missing'),
    ("a repo that is a link", but(repo="https://github.com/someone/x"), '"repo" must be'),
    ("an unknown field", but(postInstall="rm -rf /"), '"postInstall" is not a field'),
    ("a command of another program", but(commands=["sona-arcade"]), "already belongs to"),
    ("commands that are not a list", but(commands="talking-dice"), '"commands" must be a list'),
]
for what, entry, words in cases:
    code, text = scenario(add(entry), offline=True)
    check(f"caught: {what}", code == 1 and words in text and "needs fixing" in text.splitlines()[0])

# "fromCommunity" (a program promoted from Sona Community, sona_community.py):
# an author's update may keep it as it was, but only a maintainer sets,
# changes or drops it, because it hides that community program's own entry.
promoted = dict(GOOD, fromCommunity="talking-dice")
check("an update that keeps fromCommunity as it was is fine",
      m.entry_problems("talking-dice", dict(promoted, version="1.0.1"), promoted, {}) == [])
new_promoted = m.entry_problems("talking-dice", promoted, None, {})
check("a new fromCommunity needs a maintainer",
      len(new_promoted) == 1 and "needs a maintainer" in new_promoted[0])
dropped = m.entry_problems("talking-dice", GOOD, promoted, {})
check("dropping fromCommunity needs a maintainer",
      len(dropped) == 1 and "needs a maintainer" in dropped[0])
code, text = scenario(add(promoted), offline=True)
check("a new program with fromCommunity goes to a maintainer, not back to its author",
      code == 1 and "a maintainer must review this" in text.splitlines()[0]
      and "is not a field" not in text)

code, text = scenario(add(pid="spell-buddy"), offline=True)
check("caught: changing an existing program to another repository needs a maintainer",
      code == 1 and "Moving a program to another repository needs a maintainer" in text
      and "a maintainer must review this" in text.splitlines()[0])
code, text = scenario(add(pid="brave"), offline=True)
check("caught: an id Sona Manager already uses", code == 1 and "already used by" in text)
code, text = scenario(add(pid="linda"))
check("caught: an id that is the name of one of Sona's packages", code == 1
      and "already the name of a package in Sona" in text)
code, text = scenario(add(but(commands=["firefox"])))
check("caught: a command that is the name of one of Sona's packages", code == 1
      and "firefox is already the name" in text)
code, text = scenario(add(pid="Talking_Dice"), offline=True)
check("caught: an id with capitals is not a recipe name", code == 1)

code, text = scenario(lambda cat: None, offline=True)
check("caught: a pull request that changes no program", code == 1 and "changes or removes no program" in text)

def orphan(cat):
    with open("team-software/talking-dice.nix", "w") as f:
        f.write(RECIPE)
code, text = scenario(orphan, offline=True)
check("caught: a recipe without its catalog entry", code == 1 and "has no new or changed entry" in text)

SRI, NIX32 = "sha256-" + "A" * 43 + "=", "0" * 52
for line, ok in ((f'hash = "{SRI}";', False), (f'sha256 = "{NIX32}";', False), (f'"hash" = "{SRI}";', False),
                 (f"hash = ''{SRI}'';", False), (f'let print = "{NIX32}"; in {{ sha256 = print; }}', False),
                 (f'sha1 = "{"0a" * 20}";', False), (f'fetchurl "x" "{SRI}"', False),
                 (f'vendorHash = "{SRI}";', True), (f'"cargoHash" = "{SRI}";', True),
                 ("inherit (app) hash;", True), ('version = "1.2.3"; about = "sha256 is a sum";', True)):
    code, text = scenario(add(recipe=RECIPE + "\n# " + line + "\n"), offline=True)
    check(f"{'fine' if ok else 'caught'}: a recipe with {line[:24]}... in it",
          (code == 0) == ok and ("downloads something besides" in text) != ok)

def update(cat):
    cat["spell-buddy"]["rev"] = "f" * 40
    cat["spell-buddy"]["hash"] = "sha256-" + "B" * 43 + "="
code, text = scenario(update, offline=True)
check("an update with a new rev and hash passes the entry check", code == 0)

def take_down(cat):
    del cat["spell-buddy"]
code, text = scenario(take_down, offline=True)
check("taking a program down is allowed, and said", code == 0 and "is taken out of Sona" in text)

# What needs nix and GitHub (stand-ins).
def scenario_nix(**kw):
    git("checkout", "-q", "-f", "base")
    git("clean", "-qfdx")
    with open("team-software/catalog.json") as f:
        cat = json.load(f)
    add()(cat)
    with open("team-software/catalog.json", "w") as f:
        json.dump(cat, f, indent=2)
    git("add", "-A")
    git("commit", "-q", "-m", "change")
    reset_nix()
    nix.update(kw)
    report = os.path.join(scratch, "report.md")
    code = m.check(types.SimpleNamespace(base="base", same_repo=False, report=report,
                                         result=None, offline=False, quiet=True))
    with open(report) as f:
        return code, f.read()

code, text = scenario_nix(hash="sha256-" + "C" * 43 + "=")
check("caught: a wrong hash, with the right one", code == 1
      and "should be \"sha256-" + "C" * 43 + "=\"" in text)
code, text = scenario_nix(prefetch=False)
check("caught: a commit that cannot be fetched", code == 1 and "Is the repository public" in text)
code, text = scenario_nix(license=None)
check("caught: no license file", code == 1 and "has no license file" in text)
code, text = scenario_nix(license="All rights reserved. You may not copy this.")
check("caught: a license file this check cannot read, without meta.license",
      code == 1 and "Could not tell which license" in text)
code, text = scenario_nix(meta=[{"free": False, "spdxId": None, "shortName": "unfree"}])
check("caught: an unfree meta.license", code == 1 and "not free software" in text)
code, text = scenario_nix(license="Some text", meta=[{"free": True, "spdxId": "GPL-3.0-or-later"}])
check("a free meta.license is enough with any license file", code == 0)
code, text = scenario_nix(license="Permission is hereby granted, free of charge, to any person")
check("an MIT license file is free", code == 0 and "license is free" in text)
code, text = scenario_nix(builds=False)
check("caught: a failed build, with the end of its log", code == 1 and "does not build" in text
      and "cannot find gtk" in text)
code, text = scenario_nix(names=[])
check("caught: no recipe", code == 1 and "there is no recipe" in text)
code, text = scenario_nix(programs=False)
check("caught: Sona's programs check fails", code == 1 and "programs check fails" in text)
code, text = scenario_nix(system=False)
check("caught: the system does not evaluate", code == 1 and "does not evaluate" in text)

# Licenses by their text.
for text_, spdx in [("GNU AFFERO GENERAL PUBLIC LICENSE Version 3", "AGPL-3.0"),
                    ("GNU LESSER GENERAL PUBLIC LICENSE Version 2.1", "LGPL-2.1"),
                    ("GNU GENERAL PUBLIC LICENSE Version 2, June 1991", "GPL-2.0"),
                    ("Apache License Version 2.0, January 2004", "Apache-2.0"),
                    ("Redistribution and use in source and binary forms ... Neither the name", "BSD-3-Clause"),
                    ("SPDX-License-Identifier: MPL-2.0", "MPL-2.0"),
                    ("This is free and unencumbered software released into the public domain.", "Unlicense")]:
    check(f"license text: {spdx}", m.license_from_text(text_) == spdx)

# The merge gate, against a stand-in for GitHub's API.
SHA = "a" * 40


def github(files=None, runs=None, reviews=None, **pr):
    p = {"head": {"sha": SHA}, "user": {"login": "newcomer"}, "state": "open",
         "draft": False, "base": {"ref": "main"}}
    p.update(pr)
    files = files if files is not None else [{"filename": "team-software/catalog.json"},
                                             {"filename": "team-software/talking-dice.nix"}]
    runs = runs if runs is not None else [{"path": ".github/workflows/contributed-program-check.yml",
                                           "head_sha": SHA, "run_number": 3, "run_attempt": 1,
                                           "status": "completed", "conclusion": "success"}]
    reviews = reviews if reviews is not None else [
        {"user": {"login": "jhdrummer3"}, "state": "APPROVED", "commit_id": SHA,
         "author_association": "COLLABORATOR"}]

    def api(path):
        if path.endswith("/pulls/7"):
            return p
        if "/pulls/7/files" in path:
            return files if "page=1" in path else []
        if "/actions/workflows/" in path:
            assert "head_sha=" + SHA in path and "event=pull_request" in path
            return {"workflow_runs": runs}
        if "/pulls/7/reviews" in path:
            return reviews if "page=1" in path else []
        raise AssertionError(path)
    return api


ASKED = []


def gate(repo="sona-linux/Sona", **kw):
    api = github(**kw)
    ASKED.clear()

    def asked(path, *a, **k):
        ASKED.append(path)
        return api(path, *a, **k)
    return m.gate(7, repo, asked)


sha, why = gate()
check("gate: approved, checked, allowed paths: merged at that commit", sha == SHA and not why
      and ASKED and all(p.startswith("repos/sona-linux/Sona/") for p in ASKED))
# GH_REPO is the repository the job runs in: sona-linux/Sona since December
# 23, 2026; its old name, which GitHub sends on, gets the same answer.
sha, why = gate("chasecichorz/Sona")
check("gate: the same under Sona's old name, chasecichorz/Sona", sha == SHA and not why
      and ASKED and all(p.startswith("repos/chasecichorz/Sona/") for p in ASKED))
sha, why = gate(draft=True)
check("gate: a draft is not merged", sha is None and "it is a draft" in why)
sha, why = gate(files=[{"filename": "team-software/catalog.json"}, {"filename": "flake.nix"}])
check("gate: a change to Sona itself is not merged", sha is None and any("flake.nix" in w for w in why))
sha, why = gate(files=[{"filename": "team-software/x.nix", "previous_filename": "sona.nix"}])
check("gate: a rename out of Sona's own files is not merged", sha is None)
sha, why = gate(runs=[])
check("gate: no check run, not merged", sha is None)
failed = {"path": ".github/workflows/contributed-program-check.yml", "head_sha": SHA,
          "run_number": 4, "run_attempt": 1, "status": "completed", "conclusion": "failure"}
ok_old = {"path": ".github/workflows/contributed-program-check.yml", "head_sha": SHA,
          "run_number": 3, "run_attempt": 1, "status": "completed", "conclusion": "success"}
sha, why = gate(runs=[ok_old, failed])
check("gate: the newest check run failed, not merged", sha is None)
sha, why = gate(runs=[dict(ok_old, path=".github/workflows/other.yml")])
check("gate: a run of another workflow does not count", sha is None)
sha, why = gate(reviews=[{"user": {"login": "jhdrummer3"}, "state": "APPROVED",
                          "commit_id": "b" * 40, "author_association": "COLLABORATOR"}])
check("gate: an approval of an older commit does not count", sha is None
      and "no trusted reviewer approved its newest commit" in why)
sha, why = gate(reviews=[{"user": {"login": "stranger"}, "state": "APPROVED",
                          "commit_id": SHA, "author_association": "CONTRIBUTOR"}])
check("gate: an approval by someone untrusted does not count", sha is None)
sha, why = gate(reviews=[
    {"user": {"login": "jhdrummer3"}, "state": "APPROVED", "commit_id": SHA, "author_association": "COLLABORATOR"},
    {"user": {"login": "kcrpine"}, "state": "CHANGES_REQUESTED", "commit_id": SHA, "author_association": "COLLABORATOR"}])
check("gate: a trusted request for changes stops it", sha is None
      and "a trusted reviewer asked for changes" in why)
sha, why = gate(reviews=[
    {"user": {"login": "kcrpine"}, "state": "CHANGES_REQUESTED", "commit_id": SHA, "author_association": "COLLABORATOR"},
    {"user": {"login": "kcrpine"}, "state": "APPROVED", "commit_id": SHA, "author_association": "COLLABORATOR"}])
check("gate: a later approval by the same reviewer replaces their request", sha == SHA)
sha, why = gate(state="closed")
check("gate: a closed one is not merged", sha is None)
sha, why = gate(base={"ref": "testing"})
check("gate: one for another branch is not merged", sha is None)

if failures:
    print(f"\n{len(failures)} failed.")
    sys.exit(1)
print("\nAll passed.")

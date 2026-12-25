#!/usr/bin/env python3
# tools/contributed-program-check.py: the "Contributed program check".
#
# Anyone may offer Sona a program by pull request (CONTRIBUTING.txt): one
# entry in team-software/catalog.json and, if it needs one, one recipe
# file, team-software/ID.nix. This decides, without a person, whether such
# a pull request is ready for a trusted reviewer to approve. GitHub runs it
# on every pull request that touches team-software/
# (.github/workflows/contributed-program-check.yml), and anyone can run it
# in their own copy of Sona:
#
#     python3 tools/contributed-program-check.py check --base origin/main   (or upstream/main in a fork)
#
# It needs Python, git and Nix. Three commands:
#
#   scope PATH...    only says whether these changed paths are ones a
#                    contributed program may change. Exit 0 if so.
#
#   check --base REF [--same-repo] [--report FILE] [--result FILE] [--offline] [--quiet]
#                    the whole check of the changes since REF (a commit):
#                    1. scope: only team-software/catalog.json, recipe
#                       files team-software/ID.nix and WHATS-NEW.txt
#                       changed. Anything else is Sona itself, and needs a
#                       maintainer. (--same-repo: a branch of Sona's own
#                       repository; then that is only a note.)
#                    2. each new or changed catalog entry has the right
#                       fields: name, about, by, version, repo, a full
#                       40-character rev, and hash; and no recipe
#                       downloads anything besides the program.
#                    3. the commit can be fetched from GitHub and its
#                       fingerprint is the hash given.
#                    4. its id and commands are not names of packages
#                       Sona already has (sona remove takes those too).
#                    5. the program's repository has a license file, and
#                       the license is free.
#                    6. the program builds (nix build .#lib.teamPrograms.ID).
#                    7. Sona's programs check passes.
#                    8. a whole Sona computer with the program installed
#                       still evaluates (lib.systemWithPrograms).
#                    It writes a plain-English report (--report, Markdown)
#                    and {"passed": true|false, "scope": true|false}
#                    (--result). Exit 0 when everything passed.
#                    --offline: steps 1 and 2 only.
#
#   gate PR          for the job that merges approved pull requests
#                    (.github/workflows/merge-approved-prs.yml). It reads
#                    pull request PR of the repository in GH_REPO through
#                    GitHub's API ("gh api"), and runs none of its code.
#                    Exit 0, and the head commit printed, only when: the
#                    pull request is open, not a draft, and for main; it
#                    changes only the paths "scope" allows; the
#                    "Contributed program check" passed on its newest
#                    commit; a trusted reviewer (owner, collaborator or
#                    member) approved that very commit; and no trusted
#                    reviewer still asks for changes.
#
# checks/contributed-program-test.py tries all three on made-up changes.

import argparse
import json
import os
import re
import subprocess
import sys

CATALOG = "team-software/catalog.json"
WHATS_NEW = "WHATS-NEW.txt"
RECIPE = re.compile(r"^team-software/([a-z0-9][a-z0-9-]{1,39})\.nix$")
NOT_RECIPES = {"packages"}
ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
REV = re.compile(r"^[0-9a-f]{40}$")
HASH = re.compile(r"^sha256-[A-Za-z0-9+/]{43}=$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_~-]{0,39}$")
COMMAND = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
FIELDS = {"name": 60, "about": 300, "by": 100}
OPTIONAL = {"commands", "with"}
# fromCommunity: the program's name in Sona Community, when it was promoted
# from there (sona_community.py). Only a maintainer sets, changes or drops it.
KNOWN = set(FIELDS) | {"version", "repo", "rev", "hash", "fromCommunity"} | OPTIONAL
RECIPE_MAX = 20000
# A fingerprint typed in a recipe: a download that nothing would ever move
# to a newer version. It is known by how it looks, so it is found whatever
# it is called and however it is quoted. The fingerprint of the parts a
# program is built with (a Go, Rust or Node program's) is another thing: it
# goes with the program's own version. checks/refresh-programs-test.py uses
# this too.
TYPED = re.compile(r"""(?:"?([\w-]+)"?\s*=\s*)?       # its name, if it has one here
                       (?:"|'')\s*(?:
                         (?:sha(?:1|256|512)|md5)[-:][A-Za-z0-9+/=]{16,}
                         | [0-9a-f]{40} | [0-9a-f]{64} | [0-9a-f]{128}     # as sha1sum and the like say it
                         | [0-9a-df-np-sv-z]{52}                          # Nix's own way
                       )\s*(?:"|'')""", re.X)
PARTS = {"vendorHash", "cargoHash", "npmDepsHash", "pnpmDepsHash"}
WORKFLOW = "contributed-program-check.yml"
TRUSTED = {"OWNER", "COLLABORATOR", "MEMBER"}
NOTHING = "This pull request adds, changes or removes no program"
MAINTAINER = "This change touches Sona itself; a maintainer must review it."

# Free licenses this check knows by their text. An SPDX id that starts
# with one of these is free. Anything else needs meta.license in the
# recipe (from nixpkgs' lib.licenses, which knows which are free).
FREE_SPDX = ("MIT", "Apache-2.0", "AGPL-3.0", "GPL-2.0", "GPL-3.0", "LGPL-2.1",
             "LGPL-3.0", "MPL-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD",
             "Unlicense", "CC0-1.0", "Zlib", "BSL-1.0", "EUPL-1.2", "Artistic-2.0")
# Download progress in a build log says nothing about what went wrong.
NOISE = re.compile(r"% Total|Dload|^\S*>\s+[0-9]+\s+[0-9.]+[kMG]?\s|^\S*>\s*$")
LICENSE_FILE = re.compile(r"^(LICEN[CS]E|COPYING|UNLICENSE)([._-].*)?$", re.I)


def typed_download(recipe):
    """Whether a team program's recipe downloads something besides it."""
    return any(m.group(1) not in PARTS for m in TYPED.finditer(recipe))


# 1. Scope

def scope(paths):
    """(ok, bad paths, recipe ids) for a list of changed paths."""
    bad, recipes = [], []
    for p in paths:
        m = RECIPE.match(p)
        if p in (CATALOG, WHATS_NEW):
            continue
        if m and m.group(1) not in NOT_RECIPES:
            recipes.append(m.group(1))
            continue
        bad.append(p)
    return not bad, bad, sorted(set(recipes))


def git(*args, check=True):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check).stdout


def changed_paths(base):
    """Every path changed since base; a rename counts as both its names."""
    out = git("diff", "--name-status", "--no-renames", "-z", base, "HEAD")
    parts = [p for p in out.split("\0") if p]
    return [parts[i + 1] for i in range(0, len(parts) - 1, 2)]


# 2. The catalog entries

def load_catalog(text, where, problems):
    try:
        data = json.loads(text)
    except ValueError as e:
        problems.append(f"{CATALOG} is not valid JSON {where}: {e}. "
                        "Check for a missing comma or quote near that line.")
        return None
    if not isinstance(data, dict):
        problems.append(f"{CATALOG} must be one object of programs {where}.")
        return None
    return data


def entry_problems(pid, app, base_app, others):
    """What is wrong with one new or changed catalog entry, as sentences."""
    p = []
    say = lambda s: p.append(f"{pid}: {s}")  # noqa: E731
    if not ID.match(pid):
        say("the id must be 2 to 40 small letters, digits or dashes, "
            "starting with a letter or digit, like my-program.")
    if not isinstance(app, dict):
        say("the entry must be an object with name, about, by, version, repo, rev and hash.")
        return p
    for key in sorted(set(app) - KNOWN):
        say(f'"{key}" is not a field Sona knows. Allowed: {", ".join(sorted(KNOWN))}.')
    for key, most in FIELDS.items():
        v = app.get(key)
        if not isinstance(v, str) or not v.strip():
            say(f'"{key}" is missing or empty.')
        elif len(v) > most:
            say(f'"{key}" is longer than {most} characters.')
    v = app.get("version")
    if not isinstance(v, str) or not VERSION.match(v):
        say('"version" is missing, or has spaces or unusual characters (like 1.2.0).')
    v = app.get("repo")
    if not isinstance(v, str) or not REPO.match(v):
        say('"repo" must be the GitHub repository as OWNER/NAME, like someone/my-program.')
    v = app.get("rev")
    if not isinstance(v, str) or not REV.match(v):
        say('"rev" must be the full commit id: 40 characters of 0 to 9 and a to f. '
            "A tag, a branch or a short commit id is not enough.")
    v = app.get("hash")
    if not isinstance(v, str) or not HASH.match(v):
        say('"hash" must look like sha256- and 44 more characters. '
            "nix flake prefetch prints it (CONTRIBUTING.txt).")
    cmds = app.get("commands", [])
    if not isinstance(cmds, list) or not all(isinstance(c, str) and COMMAND.match(c) for c in cmds):
        say('"commands" must be a list of command names, like ["my-program"].')
    else:
        for c in cmds:
            if c in others:
                say(f'the command "{c}" already belongs to {others[c]}.')
    if "with" in app and (not isinstance(app["with"], str) or len(app["with"]) > 300):
        say('"with" must be one short sentence.')
    before = base_app if isinstance(base_app, dict) else {}
    if app.get("fromCommunity") != before.get("fromCommunity"):
        say('"fromCommunity" says this program replaces one in Sona Community, which then '
            "points people here. Setting, changing or removing it needs a maintainer.")
    if base_app is not None and isinstance(base_app, dict) and base_app.get("repo") != app.get("repo"):
        say(f'the repository changed from {base_app.get("repo")} to {app.get("repo")}. '
            "Moving a program to another repository needs a maintainer.")
    return p


def owners(sona_catalog, team, skip):
    """Every id and command already taken, and by what."""
    taken = {}
    for item in sona_catalog:
        taken[item["id"]] = item.get("name", item["id"])
        for c in item.get("commands", []):
            taken[c] = item.get("name", item["id"])
    for pid, app in team.items():
        if pid in skip or not isinstance(app, dict):
            continue
        taken[pid] = app.get("name", pid)
        for c in app.get("commands", []) if isinstance(app.get("commands"), list) else []:
            taken[c] = app.get("name", pid)
    return taken


def compare(base_text, head_text, sona_catalog, recipe_files):
    """Step 2: (problems, maintainer, new or changed ids, removed ids, notes).

    recipe_files maps each changed recipe id to its text, or None when the
    file was deleted or is not a plain file."""
    problems, maintainer, notes = [], [], []
    base = load_catalog(base_text, "before this change", problems) if base_text else {}
    head = load_catalog(head_text, "in this change", problems)
    if base is None or head is None:
        return problems, maintainer, [], [], notes
    changed = sorted(i for i in head if head[i] != base.get(i))
    removed = sorted(set(base) - set(head))
    for pid in changed:
        taken = owners(sona_catalog, head, {pid})
        if pid in taken and pid not in base:
            problems.append(f"{pid}: that id is already used by {taken[pid]}. Choose another.")
        for s in entry_problems(pid, head[pid], base.get(pid), taken):
            (maintainer if "needs a maintainer" in s else problems).append(s)
    for pid in removed:
        notes.append(f"{pid} ({base[pid].get('name', pid)}) is taken out of Sona.")
    for pid, text in sorted(recipe_files.items()):
        if pid not in changed and pid not in removed:
            problems.append(f"team-software/{pid}.nix changed, but the catalog has no new or "
                            f"changed entry {pid}. A recipe goes with the program of the same id.")
        if text is None:
            if pid in head:
                problems.append(f"team-software/{pid}.nix was removed, but {pid} is still in the catalog.")
        elif len(text) > RECIPE_MAX:
            problems.append(f"team-software/{pid}.nix is longer than {RECIPE_MAX} characters. "
                            "Keep the build in the program's own repository instead.")
        elif typed_download(text):
            problems.append(f"team-software/{pid}.nix downloads something besides the program (it has a "
                            "fingerprint typed in it). Nothing would tell Sona when there is a newer one. "
                            "Put that file in the program's own repository instead.")
    if not changed and not removed:
        problems.append(f"{NOTHING} in {CATALOG}. There is nothing for this check to try.")
    return problems, maintainer, changed, removed, notes


# 3 to 8. Fetch, license, build, Sona's checks, the whole system

def run(cmd, timeout=None):
    """(ok, stdout, last lines of stderr)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "", f"It took longer than {timeout // 60} minutes and was stopped."
    except OSError as e:
        return False, "", str(e)
    lines = [line for line in (r.stderr or "").strip().splitlines()
             if not NOISE.search(line)]
    tail = "\n".join(lines[-30:])
    return r.returncode == 0, r.stdout, tail


def prefetch(app):
    """(store path or None, problem or None)."""
    ok, out, err = run(["nix", "flake", "prefetch", "--json",
                        f"github:{app['repo']}/{app['rev']}"], timeout=600)
    if not ok:
        return None, (f"Could not fetch commit {app['rev']} of github.com/{app['repo']}. "
                      "Is the repository public, and is that commit pushed to it?")
    got = json.loads(out)
    if got.get("hash") != app["hash"]:
        return got.get("storePath"), (f'The hash does not match that commit. It should be "{got.get("hash")}".')
    return got.get("storePath"), None


def license_from_text(text):
    t = " ".join(text.lower().split())
    m = re.search(r"spdx-license-identifier:\s*([a-z0-9.+-]+)", t)
    if m:
        for s in FREE_SPDX:
            if m.group(1).startswith(s.lower()):
                return s
        return m.group(1)
    rules = [
        ("gnu affero general public license", "AGPL-3.0"),
        ("gnu lesser general public license", "LGPL-3.0" if "version 3" in t else "LGPL-2.1"),
        ("gnu general public license", "GPL-3.0" if "version 3" in t else "GPL-2.0"),
        ("mozilla public license", "MPL-2.0"),
        ("apache license", "Apache-2.0"),
        ("permission is hereby granted, free of charge", "MIT"),
        ("redistribution and use in source and binary forms",
         "BSD-3-Clause" if "neither the name" in t else "BSD-2-Clause"),
        ("permission to use, copy, modify, and/or distribute this software", "ISC"),
        ("this is free and unencumbered software released into the public domain", "Unlicense"),
        ("cc0 1.0 universal", "CC0-1.0"),
        ("boost software license", "BSL-1.0"),
        ("european union public licence", "EUPL-1.2"),
        ("the artistic license 2.0", "Artistic-2.0"),
        ("this software is provided 'as-is', without any express or implied warranty", "Zlib"),
    ]
    for words, spdx in rules:
        if words in t:
            return spdx
    return None


def license_in(folder):
    """(license file name or None, SPDX id found in it or None)."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return None, None
    files = [n for n in names if LICENSE_FILE.match(n) and os.path.isfile(os.path.join(folder, n))]
    if not files and os.path.isdir(os.path.join(folder, "LICENSES")):
        files = ["LICENSES/" + n for n in sorted(os.listdir(os.path.join(folder, "LICENSES")))]
    for name in files:
        try:
            with open(os.path.join(folder, name), errors="replace") as f:
                spdx = license_from_text(f.read(200000))
        except OSError:
            continue
        if spdx:
            return name, spdx
    return (files[0] if files else None), None


def is_free_spdx(spdx):
    return bool(spdx) and any(spdx.startswith(s) for s in FREE_SPDX)


def license_problem(file_name, spdx, meta):
    """meta: nixpkgs license attribute sets from the recipe, or []."""
    if not file_name:
        return ("The program's repository has no license file (LICENSE or COPYING) at its top. "
                "Add one with a free license, such as GPL-3.0 or MIT.")
    if any(m.get("free") is False for m in meta):
        names = ", ".join(m.get("spdxId") or m.get("shortName") or "?" for m in meta)
        return (f"The recipe says the license is {names}, which is not free software. "
                "Sona's team programs must have a free license.")
    if meta:
        return None
    if spdx is None:
        return (f"Could not tell which license {file_name} is. Add meta.license to the recipe, "
                "for example meta.license = lib.licenses.gpl3Plus;")
    if not is_free_spdx(spdx):
        return (f"{file_name} looks like {spdx}, which this check does not know as free. "
                "Add meta.license to the recipe from nixpkgs' lib.licenses.")
    return None


def meta_licenses(pid):
    ok, out, _ = run(["nix", "eval", "--json", f".#lib.teamPrograms.{pid}.meta.license"], timeout=900)
    if not ok:
        return []
    v = json.loads(out or "null")
    v = v if isinstance(v, list) else [v]
    return [m for m in v if isinstance(m, dict)]


def nix_list(ids):
    return "[ " + " ".join(json.dumps(i) for i in ids) + " ]"


# The report

class Report:
    def __init__(self):
        self.lines = []
        self.failed = False

    def ok(self, s):
        self.lines.append(f"- Passed: {s}")

    def bad(self, s, detail=""):
        self.failed = True
        self.lines.append(f"- Problem: {s}")
        if detail:
            self.lines.append("")
            self.lines.append("  ```")
            self.lines += ["  " + line for line in detail.splitlines()]
            self.lines.append("  ```")

    def note(self, s):
        self.lines.append(f"- Note: {s}")

    def text(self, headline):
        return "\n".join([f"## Contributed program check: {headline}", ""] + self.lines + [""])


def check(args):
    rep = Report()
    paths = changed_paths(args.base)
    in_scope, bad, recipe_ids = scope(paths)
    maintainer = False
    if in_scope:
        rep.ok("This pull request changes only the program list, recipe files "
               "and WHATS-NEW.txt.")
    elif args.same_repo:
        rep.note(f"{MAINTAINER} It changes: {', '.join(bad)}. (A branch of Sona's own "
                 "repository, so the program list is still checked.)")
    else:
        maintainer = True
        rep.bad(f"{MAINTAINER} A contributed program may change only {CATALOG}, "
                f"team-software/ID.nix and {WHATS_NEW}. This one also changes: {', '.join(bad)}.")

    if not maintainer:
        base_text = git("show", f"{args.base}:{CATALOG}", check=False)
        with open(CATALOG) as f:
            head_text = f.read()
        with open("sona-tools/catalog.json") as f:
            sona_catalog = json.load(f)
        recipe_files = {}
        for pid in recipe_ids:
            path = f"team-software/{pid}.nix"
            mode = git("ls-files", "-s", "--", path, check=False).split(" ")[0]
            if os.path.isfile(path) and not os.path.islink(path) and mode in ("100644", "100755", ""):
                with open(path, errors="replace") as f:
                    recipe_files[pid] = f.read()
            elif os.path.lexists(path):
                recipe_files[pid] = ""
                rep.bad(f"{path} must be a plain file, not a link.")
            else:
                recipe_files[pid] = None
        problems, moved, changed, removed, notes = compare(
            base_text, head_text, sona_catalog, recipe_files)
        if args.same_repo and not changed and not removed:
            problems = [s for s in problems if not s.startswith(NOTHING)]
            rep.note("It changes no program, so there is nothing more to try.")
        for s in moved:
            maintainer = True
            rep.bad(f"{s} {MAINTAINER}")
        for s in problems:
            rep.bad(s)
        for s in notes:
            rep.note(s)
        if changed and not problems and not moved:
            rep.ok(f"The catalog entries are complete: {', '.join(changed)}.")
        if not args.offline and changed and not rep.failed:
            online(rep, json.loads(head_text), changed)

    if rep.failed and maintainer:
        headline = "a maintainer must review this"
    elif rep.failed:
        headline = "needs fixing"
    else:
        headline = "passed"
    text = rep.text(headline)
    if rep.failed and not maintainer:
        text += ("\nFix each problem above in your fork and push again; this check runs "
                 "again by itself. CONTRIBUTING.txt explains each step.\n")
    elif not rep.failed:
        text += ("\nNext, a trusted Sona reviewer reads the change and approves it. Then it "
                 "is merged by itself, and Sona computers can install it with their next update.\n")
    if not args.quiet:
        print(text)
    if args.report:
        with open(args.report, "w") as f:
            f.write(text)
    if args.result:
        with open(args.result, "w") as f:
            json.dump({"passed": not rep.failed, "scope": in_scope}, f)
    return 1 if rep.failed else 0


def online(rep, head, changed):
    ok, out, err = run(["nix", "eval", "--json", ".#lib.teamPrograms", "--apply", "builtins.attrNames"],
                       timeout=900)
    if not ok:
        rep.bad("Sona's list of team programs does not evaluate with this change.", err)
        return
    have = set(json.loads(out))
    # "sona remove ID" also takes out any other package of that name
    # (sona-programs.nix), so an id must not be the name of one of Sona's.
    ok, out, err = run(["nix", "eval", "--json", ".#lib.systemWithPrograms", "--apply",
                        "f: map (p: p.pname or p.name or \"\") (f [ ]).config.environment.systemPackages"],
                       timeout=60 * 60)
    if not ok:
        rep.bad("Sona's own list of packages does not evaluate with this change.", err)
        return
    packages = set(json.loads(out))
    for pid in changed:
        app = head[pid]
        clash = sorted(({pid} | set(app.get("commands", []))) & packages)
        if clash:
            rep.bad(f"{pid}: {', '.join(clash)} is already the name of a package in Sona. "
                    "Choose another id or command name.")
            continue
        if pid not in have:
            rep.bad(f"{pid}: there is no recipe. Add team-software/{pid}.nix (CONTRIBUTING.txt "
                    "has a short one for a repository with its own package.nix).")
            continue
        store, problem = prefetch(app)
        if problem:
            rep.bad(f"{pid}: {problem}")
            if store is None:
                continue
            # With a wrong hash it cannot build; the license is still read.
            hash_wrong = True
        else:
            hash_wrong = False
            rep.ok(f"{pid}: commit {app['rev'][:12]} of {app['repo']} was fetched, and its hash matches.")
        file_name, spdx = license_in(store)
        problem = license_problem(file_name, spdx, meta_licenses(pid))
        if problem:
            rep.bad(f"{pid}: {problem}")
        else:
            rep.ok(f"{pid}: it has a license file ({file_name}), and the license is free.")
        if hash_wrong:
            continue
        ok, out, err = run(["nix", "build", "--no-link", "--print-out-paths", "-L",
                            f".#lib.teamPrograms.{pid}"], timeout=45 * 60)
        if ok:
            rep.ok(f"{pid}: it builds.")
        else:
            rep.bad(f"{pid}: it does not build. The end of the build log:", err)
    if rep.failed:
        return
    ok, _, err = run(["nix", "build", "--no-link", "-L", ".#checks.x86_64-linux.programs"],
                     timeout=60 * 60)
    if ok:
        rep.ok("Sona's programs check passes.")
    else:
        rep.bad("Sona's programs check fails. The end of its log:", err)
    ok, _, err = run(["nix", "eval", "--raw", ".#lib.systemWithPrograms", "--apply",
                      f"f: (f {nix_list(changed)}).config.system.build.toplevel.drvPath"],
                     timeout=60 * 60)
    if ok:
        rep.ok("A whole Sona computer with the program installed still evaluates.")
    else:
        rep.bad("A Sona computer with the program installed does not evaluate. The end of the message:", err)


# gate: may the merge job merge this pull request from a fork?

def api_pages(api, path):
    items, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        got = api(f"{path}{sep}per_page=100&page={page}")
        items += got
        if len(got) < 100:
            return items
        page += 1


def gate(pr, repo, api):
    """(head sha or None, reasons)."""
    p = api(f"repos/{repo}/pulls/{pr}")
    sha = p["head"]["sha"]
    author = p["user"]["login"]
    reasons = []
    if p["state"] != "open":
        reasons.append("it is not open")
    if p.get("draft"):
        reasons.append("it is a draft")
    if p["base"]["ref"] != "main":
        reasons.append("it is not for main")
    files = api_pages(api, f"repos/{repo}/pulls/{pr}/files")
    paths = [f["filename"] for f in files] + [f["previous_filename"] for f in files
                                               if f.get("previous_filename")]
    if not paths or len(files) >= 3000:
        reasons.append("GitHub did not list its changed files")
    ok, bad, _ = scope(paths)
    if not ok:
        reasons.append("it changes Sona itself: " + ", ".join(bad))
    runs = api(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?head_sha={sha}&event=pull_request"
               "&per_page=100")["workflow_runs"]
    runs = [r for r in runs if r.get("path", "").endswith(f".github/workflows/{WORKFLOW}")
            and r.get("head_sha") == sha]
    newest = max(runs, key=lambda r: (r.get("run_number", 0), r.get("run_attempt", 0)), default=None)
    if newest is None:
        reasons.append("the Contributed program check has not run on its newest commit")
    elif newest.get("status") != "completed" or newest.get("conclusion") != "success":
        reasons.append("the Contributed program check has not passed on its newest commit")
    latest = {}
    for r in api_pages(api, f"repos/{repo}/pulls/{pr}/reviews"):
        if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED") and r.get("user"):
            latest[r["user"]["login"]] = r
    trusted = {u: r for u, r in latest.items()
               if r.get("author_association") in TRUSTED and u != author}
    if any(r["state"] == "CHANGES_REQUESTED" for r in trusted.values()):
        reasons.append("a trusted reviewer asked for changes")
    if not any(r["state"] == "APPROVED" and r.get("commit_id") == sha for r in trusted.values()):
        reasons.append("no trusted reviewer approved its newest commit")
    return (None if reasons else sha), reasons


def gh_api(path):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser(description="The Contributed program check (CONTRIBUTING.txt).")
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scope")
    s.add_argument("paths", nargs="+")
    c = sub.add_parser("check")
    c.add_argument("--base", required=True)
    c.add_argument("--same-repo", action="store_true")
    c.add_argument("--report")
    c.add_argument("--result")
    c.add_argument("--offline", action="store_true")
    c.add_argument("--quiet", action="store_true", help="do not print the report")
    g = sub.add_parser("gate")
    g.add_argument("pr", type=int)
    args = ap.parse_args()
    if args.command == "scope":
        ok, bad, _ = scope(args.paths)
        print("Only allowed paths." if ok else f"{MAINTAINER} {', '.join(bad)}")
        return 0 if ok else 1
    if args.command == "check":
        return check(args)
    sha, reasons = gate(args.pr, os.environ["GH_REPO"], gh_api)
    if sha:
        print(sha)
        return 0
    print(f"Pull request #{args.pr} is not merged by itself: {'; '.join(reasons)}.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""tools/refresh-programs.py: brings what Sona is made of to its newest
versions, and lets no program hold back another.

    refresh-programs.py list
        Everything it looks after: where newer versions come from, and the
        version now.
    refresh-programs.py look [NAME ...]
        What has a newer version. Changes nothing.
    refresh-programs.py run --part programs|core [--only NAME ...]
                            [--report DIR] [--hours N] [--clean] [--anyway]
        Bring that part up to date, here in this checkout. Commits nothing.

GitHub runs it every day (.github/workflows/refresh-versions.yml). It can be
run by hand in a checkout too; "git diff" then shows what moved.

What it moves:
    the flake inputs                      flake.lock
    the team's programs                   team-software/catalog.json
    the programs with a recipe here       program-versions.json,
                                          claude-code.json, open-world.json
refresh.nix says which part each belongs to and what proves that it works.
One kind of program never moves by itself: a team program in the repository
of somebody outside the team. A person reads each new version of it first
(CONTRIBUTING.txt, "Updating your program"); "list" names them.
Nothing can be left out by accident: checks/refresh-programs-test.py stops
a program that is in Sona and not in here.

Where a program in program-versions.json gets newer versions ("from"):
    releases   the newest version tag of "repo" ("tag" says how its tags are
               written); the recipe downloads that release's file
    tags       the same, but the source at that tag ("rev")
    commits    the newest commit of "branch" in "repo"
    bearware   the newest folder on bearware.dk ("folder") that has "file"
    antigravity  the version Google's download address names as the newest,
               with its number there ("build")
    hand       a person moves it; "why" says why

How one run goes:
    1. Everything that has a newer version is moved, and all of it is
       proven together. That is the usual day, and the end of it.
    2. A program that does not build, or fails its own tests, is put back
       at once, and the rest is proven without it.
    3. If Sona as a whole does not work with the new versions, they are put
       back, and Sona as it is, is proven. If that fails too, the fault is
       Sona's own: no new version can be judged, nothing more moves, and
       the report says so. Otherwise the new versions are tried in halves,
       and halves of halves, until the one at fault is found and put back.
    Each version that stays was proven together with all the others that
    stay. The report names each one held back, with the reason.

Proven, for the programs: they build, their own tests pass, the checks every
pull request must pass do too, and a Sona computer and the install disc can
still be worked out. For the core (NixOS, Linda, Home Manager, and the
speech programs): a whole Sona is built and started in a virtual machine,
and it must talk (checks/vm-test.py, checks/login-test.py). A system that
builds can still be silent. Do not weaken that.

--report writes for the workflow: changed (yes or no), body.md (the pull
request), held.md (only when something was held back).
--hours stops trying after that many hours, so that there is always a
report; what was not tried waits for the next day.
--clean deletes what is no longer needed from the Nix store between tries.
Only for GitHub's computers, which are thrown away afterwards.
--anyway proves Sona as it is when nothing is newer (to try this job out).
"""

import argparse
import collections
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time

LOCK = "flake.lock"
CATALOG = "team-software/catalog.json"
VERSIONS = "program-versions.json"
CLAUDE = "claude-code.json"
WORLD = "open-world.json"
FILES = (LOCK, CATALOG, VERSIONS, CLAUDE, WORLD)

# The checks every pull request must pass (AGENTS.md).
CHECKS = [".#checks.x86_64-linux." + c
          for c in ("programs", "hardware", "installer", "linda-sources")]
# What must still be worked out (not built): a Sona computer, the install
# disc, and what the installer for Windows takes from it.
EVALUATED = [".#sona-system.drvPath",
             ".#nixosConfigurations.sona-iso.config.system.build.toplevel.drvPath",
             ".#sona-from-windows-files.drvPath"]
# The core's proof: a whole Sona, and Sona started and heard.
CORE_BUILDS = [".#sona-system", ".#checks.x86_64-linux.linda-sources"]
CORE_TALKS = [".#sona-vm-test", ".#sona-login-test"]

# Recipes with a fingerprint typed in them on purpose: nothing says when
# there is a newer one, or there never is one. A person looks after these.
# (checks/refresh-programs-test.py stops any other recipe that has one.)
BY_HAND = {
    "audio-game-ports.nix": "Four games that players brought to Linux. Their newer builds are only "
                            "listed in Linux Game Manager's own pages.",
    "team-software/fun-with-language.nix": "The list of how English words sound, which the program "
                                           "was made with.",
    "team-software/virtual-machines/waydroid.nix": "BackTalk and eSpeak for Android. A person hears "
                                                   "each BackTalk and puts it on sonalinux.com.",
    "teamtalk.nix": "Ubuntu's Qt, exactly the one TeamTalk was made for.",
    "xp-theme.nix": "The look and sounds of Windows XP, which don't change any more.",
}

# The team's own places on GitHub: what is in them, the team put there.
OWN = ("sona-linux/", "sona-groop/")

# Where Google keeps Antigravity's command line, and says which is newest.
ANTIGRAVITY = "https://storage.googleapis.com/antigravity-public/antigravity-cli"

# A fingerprint that is never right: Nix answers with the right one.
FAKE = "sha256-" + "A" * 43 + "="
SYSTEM = "x86_64-linux"


class Trouble(Exception):
    """A program could not be looked up or moved; the reason, in words."""


# ----- the outside world (the test puts stand-ins here) -----

# ok: did it work; out: its answer; log: what it said besides.
Said = collections.namedtuple("Said", "ok out log")


def command(cmd, timeout=600):
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           errors="replace", timeout=timeout,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except subprocess.TimeoutExpired as e:
        log = e.stderr or ""
        log = log.decode(errors="replace") if isinstance(log, bytes) else log
        return Said(False, "", log + f"\nerror: stopped after {timeout // 60} minutes")
    return Said(r.returncode == 0, r.stdout, r.stderr)


def nix(args, timeout=600):
    return command(["nix", "--extra-experimental-features", "nix-command flakes", *args], timeout)


def ls_remote(repo):
    """{ref: commit} of a GitHub repository. Git asks GitHub's git address,
    which has no hourly limit; its API has one."""
    for wait in (5, 20, None):
        said = command(["git", "ls-remote", f"https://github.com/{repo}"], timeout=120)
        if said.ok:
            refs = {}
            for line in said.out.splitlines():
                m = re.fullmatch(r"([0-9a-f]{40})\s+(\S+)", line)
                if m:
                    refs[m[2]] = m[1]
            return refs
        if wait:
            time.sleep(wait)
    raise Trouble(f"github.com/{repo} could not be read: {last_words(said.log)}")


def web(url, only_ask=False):
    """A web page's text, or with only_ask whether the address is there."""
    said = command(["curl", "-fsSL", "--retry", "3", "--max-time", "120",
                    *(["--head", "-o", os.devnull] if only_ask else []), url], timeout=400)
    if only_ask:
        return said.ok
    if not said.ok:
        raise Trouble(f"{url} could not be read: {last_words(said.log)}")
    return said.out


def fetch(repo, rev):
    """One commit of a GitHub repository: its fingerprint, its folder in the
    Nix store, and its time."""
    said = nix(["flake", "prefetch", "--json", f"github:{repo}/{rev}"], timeout=1800)
    try:
        d = json.loads(said.out)
        return d["hash"], d["storePath"], d["locked"]["lastModified"]
    except (ValueError, KeyError, TypeError):
        raise Trouble(f"github.com/{repo} at {rev[:7]} could not be downloaded: "
                      f"{last_words(said.log)}") from None


# ----- small helpers -----

def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_json(path):
    return json.loads(read_text(path))


def write_json(path, data):
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def last_words(said, lines=1):
    """The part of a log that says what went wrong."""
    kept = [re.sub(r"\x1b\[[0-9;]*m", "", s).rstrip() for s in said.splitlines() if s.strip()]
    # A virtual machine test marks what failed with exclamation marks.
    marked = [s for s in kept if "!!!" in s]
    if marked:
        return "\n".join(marked[-max(lines, 6):])
    errors = [i for i, s in enumerate(kept) if re.search(r"\berror\b", s, re.I)]
    if lines == 1:
        return (kept[errors[-1]].strip() if errors else kept[-1].strip()) if kept else "no reason given"
    return "\n".join(kept[-lines:])


def version_key(version):
    """For putting versions in order: 1.10 after 1.9, 5.23a after 5.23."""
    return [(1, int(x), "") if x.isdigit() else (0, 0, x)
            for x in re.findall(r"\d+|[a-z]+", version.lower())]


def newer(a, b):
    """Is version a newer than version b?"""
    ka, kb = version_key(a), version_key(b)
    # 5.23a comes after 5.23, though a letter alone sorts before a number.
    size = max(len(ka), len(kb))
    pad = (-1, 0, "")
    return ka + [pad] * (size - len(ka)) > kb + [pad] * (size - len(kb))


def day(seconds):
    return time.strftime("%Y-%m-%d", time.gmtime(seconds))


def tagged_versions(refs, tag):
    """{version: commit} of the tags written like tag ("v@VERSION@"). Only
    plain versions: no release candidates, no "-android"."""
    pattern = re.escape("refs/tags/" + tag).replace("@VERSION@", r"(\d+(?:\.\d+)*[a-z]?)")
    found = {}
    for ref, commit in refs.items():
        m = re.fullmatch(pattern + r"(\^\{\})?", ref)
        # REF^{} is the commit behind a tag that has a message of its own.
        if m and (m[2] or m[1] not in found):
            found[m[1]] = commit
    return found


def said_version(old, new, version):
    """The version a program's new source gives itself: what now stands where
    its old source said `version`. None if it said it nowhere."""
    found = collections.Counter()
    word = re.compile(r"(?<![\w.])" + re.escape(version) + r"(?![\w]|\.\d)")
    for folder, folders, files in os.walk(old):
        folders[:] = [d for d in folders if d not in ("node_modules", "mobile", "android")]
        for name in files:
            path = os.path.join(folder, name)
            other = os.path.join(new, os.path.relpath(path, old))
            if os.path.islink(path) or os.path.getsize(path) > 2_000_000 or not os.path.isfile(other):
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    lines = [s for s in f if re.search("version", s, re.I) and word.search(s)]
                if not lines:
                    continue
                with open(other, encoding="utf-8") as f:
                    now = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            for line in lines:
                around = word.split(line.rstrip("\n"), maxsplit=1)
                m = re.search("^" + r"(\d+(?:\.\d+)+[a-z]?)".join(map(re.escape, around)) + "$",
                              now, re.M)
                if m:
                    found[m[1]] += 1
    if not found:
        return None
    best = found.most_common(1)[0][0]
    for v in found:
        if newer(v, best):
            best = v
    return best


# ----- the kinds of programs -----

class Program:
    """One thing that can move. newest() says what it could move to (None if
    it is at the newest already); move(target) writes that into its file and
    returns what changed, in words (None if nothing did)."""
    part = "programs"
    source = ""

    def __init__(self, name):
        self.name = name
        self.known = None     # what move() worked out, for a second time

    def now(self):
        raise NotImplementedError

    def newest(self):
        raise NotImplementedError

    def move(self, target):
        raise NotImplementedError


class Input(Program):
    """A flake input, at the newest commit of its branch."""

    def __init__(self, name, part):
        super().__init__(name)
        self.part = part

    def node(self):
        lock = read_json(LOCK)
        return lock["nodes"][lock["nodes"][lock["root"]]["inputs"][self.name]]

    def now(self):
        locked = self.node()["locked"]
        return f"{locked['rev'][:7]} of {day(locked['lastModified'])}"

    @property
    def source(self):
        o = self.node()["original"]
        return f"github.com/{o['owner']}/{o['repo']}" + (f", branch {o['ref']}" if o.get("ref") else "")

    def newest(self):
        o = self.node()["original"]
        if o.get("type") != "github":
            raise Trouble(f"its address is not on GitHub ({o.get('type')})")
        ref = f"refs/heads/{o['ref']}" if o.get("ref") else "HEAD"
        commit = ls_remote(f"{o['owner']}/{o['repo']}").get(ref)
        if not commit:
            raise Trouble(f"github.com/{o['owner']}/{o['repo']} has no {ref}")
        return None if commit == self.node()["locked"]["rev"] else commit

    def move(self, target):
        before = self.now()
        said = nix(["flake", "update", self.name], timeout=1800)
        if not said.ok:
            raise Trouble("it could not be moved: " + last_words(said.log))
        after = self.now()
        return None if after == before else f"{before} → {after}"


class TeamProgram(Program):
    """A program of team-software/catalog.json that is built from a commit of
    its own repository: the newest commit."""

    def entry(self):
        return read_json(CATALOG)[self.name]

    def now(self):
        e = self.entry()
        return f"{e['version']} ({e['rev'][:7]})"

    @property
    def source(self):
        return f"github.com/{self.entry()['repo']}"

    def newest(self):
        e = self.entry()
        commit = ls_remote(e["repo"]).get("HEAD")
        if not commit:
            raise Trouble(f"github.com/{e['repo']} has no commits")
        return None if commit == e["rev"] else commit

    def move(self, target):
        catalog = read_json(CATALOG)
        e = catalog[self.name]
        before = self.now()
        if self.known is None:
            _, old, _ = fetch(e["repo"], e["rev"])
            sri, new, _ = fetch(e["repo"], target)
            if e["version"] == e["rev"][:7]:
                version = target[:7]          # it has no version of its own
            else:
                version = said_version(old, new, e["version"])
                if version is None:
                    tags = tagged_versions(ls_remote(e["repo"]), "v@VERSION@")
                    version = next((v for v, c in tags.items() if c == target), e["version"])
            self.known = {"rev": target, "hash": sri, "version": version}
        e.update(self.known)
        write_json(CATALOG, catalog)
        return f"{before} → {self.now()}"


class Recipe(Program):
    """A program with a recipe in Sona (program-versions.json)."""

    def __init__(self, name):
        super().__init__(name)
        self.part = "core" if self.entry().get("part") == "core" else "programs"

    def entry(self):
        return read_json(VERSIONS)[self.name]

    def now(self):
        e = self.entry()
        return e["version"] + (f" ({e['rev'][:7]})" if "rev" in e else "")

    @property
    def source(self):
        e = self.entry()
        kind = e["from"]
        if kind == "hand":
            return "a person moves it. " + e["why"]
        if kind == "bearware":
            return f"bearware.dk/{e['folder']}"
        if kind == "antigravity":
            return "Google's own list of versions"
        return {"releases": "the releases of ", "tags": "the version tags of ",
                "commits": f"branch {e.get('branch')} of "}[kind] + f"github.com/{e['repo']}"

    def newest(self):
        e = self.entry()
        kind = e["from"]
        if kind == "hand":
            return None
        if kind == "bearware":
            page = web(f"https://bearware.dk/{e['folder']}/")
            versions = set(re.findall(r'href="v(\d+(?:\.\d+)*[a-z]?)/"', page))
            for v in sorted(versions, key=version_key, reverse=True):
                if not newer(v, e["version"]):
                    break
                file = e["file"].replace("@VERSION@", v)
                if web(f"https://bearware.dk/{e['folder']}/v{v}/{file}", only_ask=True):
                    return {"version": v}
            return None
        if kind == "antigravity":
            return newest_antigravity(e["version"])
        refs = ls_remote(e["repo"])
        if kind == "commits":
            commit = refs.get("refs/heads/" + e["branch"])
            if not commit:
                raise Trouble(f"github.com/{e['repo']} has no branch {e['branch']}")
            if commit == e["rev"]:
                return None
            # NixOS's way to name a commit between versions:
            # LASTVERSION-unstable-DATE.
            base = e["version"].split("-unstable-")[0]
            tags = [v for v in tagged_versions(refs, "@VERSION@") if newer(v, base)]
            return {"rev": commit, "base": max(tags, key=version_key) if tags else base}
        if kind in ("releases", "tags"):
            versions = tagged_versions(refs, e["tag"])
            best = max(versions, key=version_key, default=None)
            if best is None or not newer(best, e["version"]):
                return None
            return {"version": best, **({"rev": versions[best]} if kind == "tags" else {})}
        raise Trouble(f"program-versions.json: nobody knows how to look for \"{kind}\"")

    def move(self, target):
        before = self.now()
        versions = read_json(VERSIONS)
        e = versions[self.name]
        if self.known is None:
            if e["from"] == "commits":
                _, _, when = fetch(e["repo"], target["rev"])
                e.update(rev=target["rev"], version=f"{target['base']}-unstable-{day(when)}")
            else:
                e.update(target)
            # One fingerprint after the other: the second download (a Go
            # program's own parts) can only be tried once the first is right.
            for key in ("hash", "vendorHash"):
                if key in e:
                    e[key] = FAKE
                    write_json(VERSIONS, versions)
                    e[key] = fingerprint(self.name, e["version"])
            self.known = dict(e)
        e.update(self.known)
        write_json(VERSIONS, versions)
        # A team program with a recipe here says its version in the catalog
        # too, where Sona Manager reads it.
        catalog = read_json(CATALOG)
        if self.name in catalog:
            catalog[self.name]["version"] = e["version"]
            write_json(CATALOG, catalog)
        return f"{before} → {self.now()}"


class Script(Program):
    """A program with a script of its own that brings its file up to date."""

    def __init__(self, name, file, script, newest):
        super().__init__(name)
        self.file, self.script, self._newest = file, script, newest

    def now(self):
        d = read_json(self.file)
        return d["version"]

    @property
    def source(self):
        return self.script

    def newest(self):
        return self._newest()

    def move(self, target):
        before = self.now(), read_text(self.file)
        if self.known is None:
            said = command([self.script], timeout=3600)
            if not said.ok:
                raise Trouble("it could not be moved: " + last_words(said.log))
            self.known = read_text(self.file)
        write_text(self.file, self.known)
        return None if self.known == before[1] else f"{before[0]} → {self.now()}"


def newest_claude():
    version = web("https://downloads.claude.ai/claude-code-releases/latest").strip()
    if not re.fullmatch(r"\d+(\.\d+)+", version):
        raise Trouble("the newest version could not be read")
    return version if newer(version, read_json(CLAUDE)["version"]) else None


def newest_antigravity(now):
    version = web(f"{ANTIGRAVITY}/latest").strip()
    if not re.fullmatch(r"\d+(\.\d+)+", version):
        raise Trouble("the newest version could not be read")
    if not newer(version, now):
        return None
    try:
        url = json.loads(web(f"{ANTIGRAVITY}/{version}/manifest.json"))["platforms"]["linux-x64"]["url"]
    except (ValueError, KeyError, TypeError):
        raise Trouble(f"Google's list of the files of version {version} could not be read") from None
    # The address is made from the version and its number (sona.nix).
    m = re.fullmatch(re.escape(f"{ANTIGRAVITY}/{version}-") + r"(\d+)/linux-x64/cli_linux_x64\.tar\.gz", str(url))
    if not m:
        raise Trouble(f"Google keeps version {version} at an address of another form now ({str(url)[:200]}). "
                      "Mend antigravity-cli in sona.nix, and newest_antigravity in tools/refresh-programs.py")
    return {"version": version, "build": m[1]}


def newest_world():
    commit = ls_remote("sona-groop/open-world").get("refs/heads/main")
    if not commit:
        raise Trouble("github.com/sona-groop/open-world has no branch main")
    return None if commit == read_json(WORLD)["rev"] else commit


def fingerprint(name, version):
    """The fingerprint of a download whose fingerprint is FAKE: Nix builds
    the program, finds the download to be another, and says which."""
    said = nix(["build", "--no-link", f".#lib.refresh.recipes.{name}"], timeout=3600)
    for wrong, right in re.findall(r"specified:\s*(\S+)\s+got:\s*(\S+)", said.log):
        if wrong == FAKE:
            return right
    raise Trouble(f"version {version} could not be downloaded: {last_words(said.log)}")


def team_programs():
    """The programs of the catalog that are built from their own repository:
    those that move by themselves, and the names of those that a person
    reads first."""
    pinned = {n: e for n, e in read_json(CATALOG).items() if e.get("repo") and e.get("rev") and e.get("hash")}
    return ([TeamProgram(n) for n, e in pinned.items() if e["repo"].startswith(OWN)],
            [n for n, e in pinned.items() if not e["repo"].startswith(OWN)])


def everything():
    """Every program Sona has, the core's first by weight: NixOS brings the
    security fixes, so it is tried before the rest."""
    said = nix(["eval", "--json", ".#lib.refresh.inputs"], timeout=900)
    try:
        inputs = json.loads(said.out)
    except ValueError:
        sys.exit("refresh-programs: Sona's inputs could not be read:\n" + last_words(said.log, 20))
    first = ["nixpkgs", "linda", "home-manager"]
    order = {n: i for i, n in enumerate(first)}
    found = [Input(n, part) for part in ("core", "programs")
             for n in sorted(inputs[part], key=lambda n: (order.get(n, 9), n))]
    found += team_programs()[0]
    found += [Recipe(n) for n in read_json(VERSIONS)]
    found.append(Script("claude-code", CLAUDE, "tools/update-claude-code.sh", newest_claude))
    found.append(Script("open-world", WORLD, "tools/update-open-world.sh", newest_world))
    return found


# ----- proving that it works -----

def proof(names):
    """The .drv files of what proves these programs work (refresh.nix)."""
    if not names:
        return set()
    listed = " ".join(json.dumps(n) for n in names)
    said = nix(["eval", "--json", ".#lib.refresh.proof", "--apply",
                f"p: builtins.concatMap (n: map (d: d.drvPath) p.${{n}}) [ {listed} ]"], timeout=900)
    if not said.ok:
        raise Trouble("Sona can't be worked out with it.\n" + last_words(said.log, 30))
    return set(json.loads(said.out))


# What went wrong, and which program is to blame (None: Sona as a whole
# does not work, and it could be any of them).
Failure = collections.namedtuple("Failure", "why culprit")


class Prover:
    """Builds and tests. `before` is what each program's proof was before
    anything moved: only what differs from it is built."""

    def __init__(self, part, names, clean=False):
        self.part, self.clean = part, clean
        self.before = {}
        for name in names:
            try:
                self.before[name] = proof([name])
            except Trouble:
                pass          # then all of it is built

    def step(self, what, args, timeout):
        print(f"  {what}", flush=True)
        start = time.time()
        said = nix(args, timeout)
        print(f"    {'Yes' if said.ok else 'NO'}, after {int(time.time() - start) // 60} minutes.",
              flush=True)
        if not said.ok:
            print(last_words(said.log, 300), flush=True)
            raise Trouble(f"{what} No.\n{last_words(said.log, 30)}")

    def __call__(self, names):
        """None if Sona works with the files as they are, or the Failure."""
        if self.clean:
            command(["nix-collect-garbage", "-d"], timeout=1800)
        build = ["build", "--no-link", "--print-build-logs"]
        for name in names:
            try:
                parts = sorted(proof([name]) - self.before.get(name, set()))
                if parts:
                    self.step(f"Does {name} build and pass its own tests?",
                              build + [d + "^*" for d in parts], 3 * 3600)
            except Trouble as e:
                return Failure(str(e), name)
        try:
            if self.part == "core":
                self.step("Does a whole Sona build?", build + CORE_BUILDS, 4 * 3600)
                self.step("Does it start and talk?", build + CORE_TALKS, 2 * 3600)
            else:
                self.step("Do Sona's own checks pass?", build + CHECKS, 2 * 3600)
                for what in EVALUATED:
                    self.step(f"Can {what[2:].removesuffix('.drvPath')} be worked out?",
                              ["eval", "--raw", what], 1800)
        except Trouble as e:
            return Failure(str(e), None)
        return None


# ----- one run -----

def snapshot():
    return {f: read_text(f) for f in FILES}


def put_back(files):
    for path, text in files.items():
        if read_text(path) != text:
            write_text(path, text)


def look(programs):
    """What has a newer version, and what could not be looked up. All at
    once: it is mostly waiting for GitHub."""
    targets, trouble = {}, {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        asked = {p.name: pool.submit(p.newest) for p in programs}
        for name, answer in asked.items():
            try:
                target = answer.result()
                if target is not None:
                    targets[name] = target
            except Trouble as e:
                trouble[name] = str(e)
    return targets, trouble


Result = collections.namedtuple("Result", "moved held sona_fault")


def refresh(programs, prover_for, say=print, until=None, anyway=False):
    """Bring these programs up to date (the top of this file says how).
    until: after that time (time.time()) nothing more is tried.
    anyway: with nothing newer, prove Sona as it is.
    Result: moved {name: what changed}, held {name: why}, and sona_fault:
    why Sona itself does not work, if that is what stopped it."""
    say("Looking for newer versions.")
    targets, held = look(programs)
    for name, why in held.items():
        say(f"  {name} could not be looked up: {why}")
    waiting = [p for p in programs if p.name in targets]
    moved, fault = {}, []
    if not waiting:
        say("Everything is at its newest version.")
        failure = prover_for([])([]) if anyway else None
        return Result(moved, held, failure and failure.why)
    prove = prover_for([p.name for p in waiting])

    def move(p):
        """What changed, or None (and then its files are as they were)."""
        before = snapshot()
        try:
            words = p.move(targets[p.name])
        except Trouble as e:
            put_back(before)
            held[p.name] = str(e)
            say(f"  {p.name} stays at the version it has: {e}")
            return None
        if words:
            say(f"  {p.name}: {words}")
        return words

    def settle(group):
        """Move these, on top of what stayed already, and keep what works."""
        if fault or not group:
            return
        if until and time.time() > until:
            for p in group:
                held[p.name] = "There was no time left to try it. It is tried again tomorrow."
            return
        before = snapshot()
        say("Moving to the newer versions.")
        words = {p.name: w for p in group if (w := move(p))}
        if not words:
            return
        say(f"Does Sona work with {'it' if len(words) == 1 else 'them'}?")
        failure = prove(list(words))
        if failure is None:
            moved.update(words)
            return
        put_back(before)
        group = [p for p in group if p.name in words]
        if failure.culprit:
            held[failure.culprit] = failure.why
            say(f"{failure.culprit} does not work, and stays at the version it has.")
            settle([p for p in group if p.name != failure.culprit])
            return
        if not asked:
            say("No. Does Sona work as it is?")
            asked.append(True)
            as_it_is = prove([])
            if as_it_is is not None:
                say("No. The fault is Sona's own, so no new version can be judged.")
                fault.append(as_it_is.why)
                return
            say("Yes, so it is one of the new versions.")
        if len(group) == 1:
            held[group[0].name] = failure.why
            say(f"{group[0].name} stays at the version it has.")
            return
        half = len(group) // 2
        settle(group[:half])
        settle(group[half:])

    asked = []
    settle(waiting)
    return Result(moved, held, fault[0] if fault else None)


def report(folder, result, part):
    """What the workflow puts on GitHub."""
    os.makedirs(folder, exist_ok=True)

    def put(name, text):
        write_text(os.path.join(folder, name), text)
    put("changed", "yes" if result.moved else "no")
    names = {"programs": "Sona's programs", "core": "what Sona's system is built from"}[part]
    body = [f"The daily look for newer versions of {names} found these:", ""]
    body += [f"- {name}: {words}" for name, words in result.moved.items()]
    body += ["", {
        "programs": "They build, their own tests and Sona's checks pass, and a Sona computer and the "
                    "install disc can be worked out with them, so this is merged by itself.",
        "core": "A whole Sona system builds with them. Started in a virtual machine, it reached the "
                "desktop by itself, the screen reader was running, and speech came out of the screen "
                "reader and of every Speech Dispatcher voice. So this is merged by itself. Real sound "
                "cards and graphics cards were not tried."}[part]]
    if result.held:
        body += ["", "Held back: " + ", ".join(sorted(result.held)) + ". The issue about versions held "
                 "back says why."]
    put("body.md", "\n".join(body) + "\n")

    held = []
    if result.sona_fault:
        held += ["**Sona itself does not pass, whatever the versions.** So no new version of "
                 f"{names} can be judged, and none goes in until that is mended. The end of the log:",
                 "", "```", result.sona_fault[-6000:], "```", ""]
    for name, why in sorted(result.held.items()):
        held += [f"**{name}** stays at the version it has.", "", "```", why[-3000:], "```", ""]
    if held:
        held = [f"The daily version refresh could not bring everything among {names} up to date. What "
                "works went in; this did not:", ""] + held + [
            "It is tried again every day, and this issue closes by itself once it works. To try it on "
            f"a Sona computer, in a checkout: tools/refresh-programs.py run --part {part} --only NAME"]
        put("held.md", "\n".join(held) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    do = parser.add_subparsers(dest="do", required=True)
    do.add_parser("list")
    asked = do.add_parser("look")
    asked.add_argument("names", nargs="*", metavar="NAME")
    run = do.add_parser("run")
    run.add_argument("--part", choices=("programs", "core"), required=True)
    run.add_argument("--only", nargs="+", metavar="NAME")
    run.add_argument("--report", metavar="DIR")
    run.add_argument("--hours", type=float, metavar="N")
    run.add_argument("--clean", action="store_true")
    run.add_argument("--anyway", action="store_true")
    a = parser.parse_args()

    # A run takes hours: each line should reach the log when it happens.
    sys.stdout.reconfigure(line_buffering=True)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    programs = everything()
    if a.do == "list":
        for p in programs:
            print(f"{p.name}: {p.now()}. {p.source.rstrip('.')}. Part: {p.part}.")
        for name in team_programs()[1]:
            print(f"{name}: by hand. Its author offers each new version in a pull request, and a person "
                  "reads it.")
        for file, why in BY_HAND.items():
            print(f"{file}: by hand. {why}")
        return 0

    chosen = a.names if a.do == "look" else a.only
    unknown = set(chosen or ()) - {p.name for p in programs}
    if unknown:
        sys.exit("refresh-programs: Sona has no program called " + ", ".join(sorted(unknown)))
    programs = [p for p in programs if not chosen or p.name in chosen]

    if a.do == "look":
        targets, trouble = look(programs)
        for p in programs:
            if p.name in targets:
                t = targets[p.name]
                t = t if isinstance(t, str) else t.get("version") or f"{t['rev'][:7]}"
                print(f"{p.name}: {p.now()} → {t[:7] if re.fullmatch('[0-9a-f]{40}', t) else t}")
            elif p.name in trouble:
                print(f"{p.name}: {trouble[p.name]}")
        print(f"{len(targets)} of {len(programs)} have a newer version.")
        return 1 if trouble else 0

    programs = [p for p in programs if p.part == a.part]
    result = refresh(programs, lambda names: Prover(a.part, names, a.clean),
                     until=time.time() + a.hours * 3600 if a.hours else None, anyway=a.anyway)
    print()
    for name, words in result.moved.items():
        print(f"Moved: {name}, {words}")
    for name in sorted(result.held):
        print(f"Held back: {name}")
    if result.sona_fault:
        print("Sona itself does not pass, so nothing moved.")
    if not (result.moved or result.held or result.sona_fault):
        print("Nothing to do.")
    if a.report:
        report(a.report, result, a.part)
    return 0


if __name__ == "__main__":
    sys.exit(main())

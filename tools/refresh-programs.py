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
    what Ubuntu signed for Secure Boot    secure-boot/ubuntu.json
refresh.nix says which part each belongs to and what proves that it works.
One kind of program never moves by itself: a team program by somebody
outside the team. A person reads each new version of it first
(CONTRIBUTING.txt, "Updating your program"); the report says when one is
waiting. Who has read it moves it with: run --part programs --only NAME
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
    brave      the newest stable version in the list that Brave keeps for
               Debian's and Ubuntu's users
    hand       a person moves it; "why" says why

How one run goes:
    1. Everything that has a newer version is moved, and all of it is
       proven together. That is the usual day, and the end of it.
    2. A program that does not build, does not start, or fails its own
       tests is put back, and the rest is proven without it.
    3. If Sona as a whole does not work with the new versions, they are put
       back, and Sona as it is, is proven. If that fails too, the fault is
       Sona's own: no new version can be judged, nothing more moves, and
       the report says so. Otherwise the new versions are tried in halves,
       and halves of halves, until the one at fault is found and put back.
    4. So that nobody is held back for the fault of another, a program that
       was put back is tried once more at the end, if what stands beside it
       has changed since. (Two that go together, such as Sona Chat's engine
       and its window, fail together, and only one of them is at fault.)
       And its proof is made with the version Sona has: if that fails too,
       the proof is broken, not the new version, and the report says so.
    5. A program that did not move, and does not work with the new versions,
       holds them back only if it works without them.
    Nothing is judged by one failure: it is tried a second time, alone.
    Each version that stays was proven together with all the others that
    stay. The report names each one held back, with the reason.

Proven, for the programs: they build, they start, their own tests pass, the
checks every pull request must pass do too, and a Sona computer and the
install disc can still be worked out. For the core (NixOS, Linda, Home
Manager, the speech programs, and Ubuntu's kernel for Secure Boot) all of
that, for every program in Sona that it changes; and a whole Sona is built and
started in a virtual machine, and it must talk (checks/vm-test.py,
checks/login-test.py). A system that builds can still be silent. Do not weaken
that.
Two things do not hold back the core, only because so much more depends on
it (the web browsers' security fixes come with NixOS): a program outside the
core that still builds, but fails a test of its own with the new core; and
the install disc, which no computer that runs Sona has in it: when Sona's
changes no longer fit a newer installer of NixOS, or the disc can't be worked
out. The report names them, every day until they are mended (--noted: the
ones that the last report named).

--report writes for the workflow: changed (yes or no), body.md (the pull
request), held.md (only when something was held back, or needs a person).
--hours stops trying after that many hours, so that there is always a
report; what was not tried waits for the next day.
--clean deletes what is no longer needed from the Nix store when the disk
gets full. Only for GitHub's computers, which are thrown away afterwards.
--anyway proves Sona as it is when nothing is newer (to try this job out).
"""

import argparse
import collections
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

LOCK = "flake.lock"
CATALOG = "team-software/catalog.json"
VERSIONS = "program-versions.json"
CLAUDE = "claude-code.json"
WORLD = "open-world.json"
UBUNTU = "secure-boot/ubuntu.json"
UBUNTU_SCRIPT = "secure-boot/refresh.py"
FILES = (LOCK, CATALOG, VERSIONS, CLAUDE, WORLD, UBUNTU)
MIRRORS = "tools/mirrors.conf"

# The checks every pull request must pass (AGENTS.md), but for one.
CHECKS = [".#checks.x86_64-linux." + c for c in ("programs", "hardware", "linda-sources")]
# That one: the installer still takes Sona's changes, and it can be built.
# They are fitted to single lines of NixOS's installer, which may move with
# any new NixOS. No computer that runs Sona has it in it, so it is asked
# when the core moves, and told, and holds back nobody.
INSTALLER = "installer"
INSTALLER_BUILDS = [".#checks.x86_64-linux.installer", ".#nixosConfigurations.sona-iso.pkgs.calamares-nixos"]
# What must still be worked out (not built): a Sona computer.
EVALUATED = [".#sona-system.drvPath"]
# The same for the install disc, and for what the installer for Windows takes
# from it. Asked with the installer, or when that program itself moves: it is
# in nothing else.
DISC = [".#nixosConfigurations.sona-iso.config.system.build.toplevel.drvPath",
        ".#sona-from-windows-files.drvPath"]
WINDOWS = "sona-linux-installer"
# The core's proof: a whole Sona, and Sona started and heard.
CORE_BUILDS = [".#sona-system", ".#checks.x86_64-linux.linda-sources"]
CORE_TALKS = [".#sona-vm-test", ".#sona-login-test"]
# Programs that nobody can do without. When the core moves and one of the
# others no longer passes its tests, that is only told. Not with these: a
# NixOS with which a screen reader can't read a web page has to wait.
NEEDED = ("brave",)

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

# The team's own places on GitHub: what is in them, the team put there,
# except Sona's copies of other people's work (tools/mirrors.conf).
OWN = ("sona-linux/", "sona-groop/")
# How long a copy may lag behind its original. It is synced twice a day.
LATE = 36 * 3600
NO_TIME = "There was no time left to try it. It is tried again tomorrow."
# GitHub takes 65,536 characters in an issue.
ISSUE_MAX = 60000

# Where Google keeps Antigravity's command line, and says which is newest.
ANTIGRAVITY = "https://storage.googleapis.com/antigravity-public/antigravity-cli"
BRAVE = "https://brave-browser-apt-release.s3.brave.com"

# A fingerprint that is never right: Nix answers with the right one.
FAKE = "sha256-" + "A" * 43 + "="
SYSTEM = "x86_64-linux"


class Trouble(Exception):
    """A program could not be looked up, moved or proven; why, in words."""


class OutOfTime(Exception):
    """The hours this run may take are over, so nothing was judged."""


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
    """{ref: commit} of a GitHub repository, or of one at another address
    (https://...). Git asks GitHub's git address, which has no hourly limit;
    its API has one."""
    where = repo if "://" in repo else f"https://github.com/{repo}"
    for wait in (5, 20, None):
        said = command(["git", "ls-remote", where], timeout=120)
        if said.ok:
            refs = {}
            for line in said.out.splitlines():
                m = re.fullmatch(r"([0-9a-f]{40})\s+(\S+)", line)
                if m:
                    refs[m[2]] = m[1]
            return refs
        if wait:
            time.sleep(wait)
    raise Trouble(f"{where.removeprefix('https://')} could not be read: {last_words(said.log)}")


def commit_time(where, ref):
    """When the commit at a ref of a git repository was made. Only that
    commit is fetched, without its files."""
    with tempfile.TemporaryDirectory(prefix="refresh-") as folder:
        git = ["git", "-C", folder]
        said = command([*git, "init", "-q"])
        if said.ok:
            said = command([*git, "fetch", "-q", "--depth=1", "--filter=tree:0", where, ref], timeout=300)
        if said.ok:
            said = command([*git, "log", "-1", "--format=%ct", "FETCH_HEAD"])
        if not said.ok or not said.out.strip().isdigit():
            raise Trouble(f"{where} could not be read: {last_words(said.log)}")
        return int(said.out)


def web(url, only_ask=False):
    """A web page's text, or with only_ask whether the address is there. (No
    answer is not a no.)"""
    said = command(["curl", "-fsSL", "--retry", "3", "--max-time", "120",
                    *(["--head", "-o", os.devnull, "-w", "%{http_code}"] if only_ask else []), url], timeout=400)
    if only_ask and (said.ok or said.out.strip().endswith(("404", "410"))):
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


def lines_of(log):
    """The lines of a log that have words in them, without colours."""
    return [s for s in (re.sub(r"\x1b\[[0-9;]*m", "", s).rstrip() for s in log.splitlines()) if s.strip()]


def last_words(log):
    """The one line of a log that says what went wrong."""
    lines = lines_of(log)
    errors = [s for s in lines if re.search(r"\berror\b", s, re.I)]
    return (errors or lines or ["no reason given"])[-1].strip()


def reason(log, end=30):
    """What a long log says about what went wrong: its last lines; and before
    them what a virtual machine test marked with "!!!", with the lines after
    it (what was on the screen, often), as those come long before the end."""
    lines = lines_of(log)
    last = lines[-end:]
    for i, line in enumerate(lines):
        if m := re.match(r"(vm-test-run-\S+> )(\[ *[0-9.]+s\] )?!!!", line):
            if line not in last:
                marked = [s.removeprefix(m[1]) for s in lines[i:] if s.startswith(m[1])]
                last = [*marked[:40], "[...]", *last]
            break
    return "\n".join(last) or "no reason given"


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


def in_words(error):
    """An error as a sentence; one that nobody thought of says what it is."""
    return str(error) if isinstance(error, Trouble) else f"{type(error).__name__}: {error}"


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
    # Somebody outside the team makes it: a person reads each new version.
    read_first = False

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
        if kind == "brave":
            return "Brave's own list of versions"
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
            if e["version"] not in versions:
                raise Trouble(f"bearware.dk/{e['folder']} does not list version {e['version']}, the one Sona "
                              "has, so a newer one would not be found either. Is the page written "
                              "another way now?")
            for v in sorted(versions, key=version_key, reverse=True):
                if not newer(v, e["version"]):
                    break
                file = e["file"].replace("@VERSION@", v)
                if web(f"https://bearware.dk/{e['folder']}/v{v}/{file}", only_ask=True):
                    return {"version": v}
            return None
        if kind == "antigravity":
            return newest_antigravity(e)
        if kind == "brave":
            return newest_brave(e)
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
            if e["version"] not in versions:
                raise Trouble(f"github.com/{e['repo']} does not list version {e['version']}, the one Sona "
                              "has, so a newer one would not be found either. Are its tags written "
                              f"another way now? (Sona looks for {e['tag']}.)")
            best = max(versions, key=version_key)
            if not newer(best, e["version"]):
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
        return f"{before} → {self.now()}" if self.now() != before else f"{before} → another build of {before}"


class Script(Program):
    """A program with a script of its own that brings its file up to date."""

    def __init__(self, name, file, script, newest, part="programs"):
        super().__init__(name)
        self.file, self.script, self._newest, self.part = file, script, newest, part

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


def makers_newest(maker, address, now):
    """The version the maker's own page names as the newest."""
    version = web(address).strip()
    if not re.fullmatch(r"\d+(\.\d+)+", version):
        raise Trouble("the newest version could not be read")
    if newer(now, version):
        raise Trouble(f"{maker} names {version} as the newest, but Sona has {now}. If {maker} took {now} back, "
                      f"a person has to put {version} into Sona")
    return version


def newest_claude():
    now = read_json(CLAUDE)["version"]
    version = makers_newest("Anthropic", "https://downloads.claude.ai/claude-code-releases/latest", now)
    return version if version != now else None


def newest_antigravity(e):
    now = e["version"]
    version = makers_newest("Google", f"{ANTIGRAVITY}/latest", now)
    try:
        url = json.loads(web(f"{ANTIGRAVITY}/{version}/manifest.json"))["platforms"]["linux-x64"]["url"]
    except (ValueError, KeyError, TypeError):
        raise Trouble(f"Google's list of the files of version {version} could not be read") from None
    # The address is made from the version and its number (sona.nix).
    m = re.fullmatch(re.escape(f"{ANTIGRAVITY}/{version}-") + r"(\d+)/linux-x64/cli_linux_x64\.tar\.gz", str(url))
    if not m:
        raise Trouble(f"Google keeps version {version} at an address of another form now ({str(url)[:200]}). "
                      "Mend antigravity-cli in sona.nix, and newest_antigravity in tools/refresh-programs.py")
    # Google also replaces a version by another build of the same number.
    # (1.6.5 of December 24, 2026 was, a day later.)
    return {"version": version, "build": m[1]} if (version, m[1]) != (now, e["build"]) else None


def newest_brave(e):
    listed = {}
    for package in web(f"{BRAVE}/dists/stable/main/binary-amd64/Packages").split("\n\n"):
        fields = dict(re.findall(r"^(Package|Version|Filename): (.*)$", package, re.M))
        if fields.get("Package") == "brave-browser" and re.fullmatch(r"\d+(\.\d+)+", fields.get("Version", "")):
            listed[fields["Version"]] = fields.get("Filename")
    if not listed:
        raise Trouble("Brave's list of versions is written another way now. Mend newest_brave in "
                      "tools/refresh-programs.py")
    version = max(listed, key=version_key)
    if not newer(version, e["version"]):
        if e["version"] in listed:
            return None
        raise Trouble(f"Brave does not list {e['version']} any more, the version Sona has, and nothing newer than "
                      f"{version}. Did Brave take it back? Computers still get it, from Sona's copy of the file. A "
                      f"person has to say whether Sona goes back to {version}")
    # The address is made from the version (sona.nix).
    if listed[version] != f"pool/main/b/brave-browser/brave-browser_{version}_amd64.deb":
        raise Trouble(f"Brave keeps version {version} at an address of another form now ({str(listed[version])[:200]}). "
                      "Mend brave in sona.nix, and newest_brave in tools/refresh-programs.py")
    return {"version": version}


def newest_world():
    commit = ls_remote("sona-groop/open-world").get("refs/heads/main")
    if not commit:
        raise Trouble("github.com/sona-groop/open-world has no branch main")
    return None if commit == read_json(WORLD)["rev"] else commit


def newest_ubuntu():
    said = command([UBUNTU_SCRIPT, "--look"], timeout=1800)
    if not said.ok:
        raise Trouble(last_words(said.log))
    return said.out.strip() or None


def fingerprint(name, version):
    """The fingerprint of a download whose fingerprint is FAKE: Nix builds
    the program, finds the download to be another, and says which."""
    said = nix(["build", "--no-link", f".#lib.refresh.recipes.{name}"], timeout=3600)
    for wrong, right in re.findall(r"specified:\s*(\S+)\s+got:\s*(\S+)", said.log):
        if wrong == FAKE:
            return right
    raise Trouble(f"version {version} could not be downloaded: {last_words(said.log)}")


def mirrors():
    """Sona's copies of other people's work: {repository: the words of its
    line in tools/mirrors.conf}."""
    lines = (line.split("#")[0].split() for line in read_text(MIRRORS).splitlines())
    return {"sona-linux/" + words[1]: words for words in lines if words}


def behind():
    """The copies that have fallen behind their originals, or whose newest
    version its maker took back, in words. In such a copy nothing newer is
    found, and nothing else would say so."""
    def look_at(copy, words):
        kind, name = words[:2]
        if kind == "git":
            original, ref = words[2], "HEAD"
            newest = ls_remote(original).get(ref)
            if not newest or newest in ls_remote(copy).values():
                return None
        else:
            tag, url = words[3:5]
            original = "/".join(url.split("/")[:5])
            theirs, ours = (tagged_versions(ls_remote(r), tag) for r in (original, copy))
            if not theirs:
                raise Trouble(f"{original} has no versions written {tag}")
            mine = max(ours, key=version_key, default="0")
            # A version whose file is not out yet can't be copied.
            newest = next((v for v in sorted(theirs, key=version_key, reverse=True)
                           if v == mine or version_key(v) > version_key(mine)
                           and web(url.replace("@VERSION@", v), only_ask=True)), None)
            if newest in (mine, None):
                if newest and web(url.replace("@VERSION@", mine), only_ask=True):
                    return None
                return (f"{original} does not hand out version {mine} any more, the newest in Sona's copy, "
                        f"github.com/{copy}. Did its maker take it back?")
            ref = "refs/tags/" + tag.replace("@VERSION@", newest)
        late = time.time() - commit_time(original, ref)
        if late < LATE:
            return None
        return (f"Sona's copy, github.com/{copy}, does not have the newest from {original}, which is "
                f"{int(late // 86400)} days old. On Chase's computer, tools/sync-mirrors.sh {name} says why.")

    found = {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        asked = {words[1]: pool.submit(look_at, copy, words) for copy, words in mirrors().items()}
        for name, answer in asked.items():
            try:
                if words := answer.result():
                    found[name] = words
            except Exception as e:
                found[name] = f"Whether Sona's copy of it is up to date could not be seen: {in_words(e)}"
    return found


def team_programs():
    """The programs of the catalog that are built from their own repository."""
    copies, found = mirrors(), []
    for name, e in read_json(CATALOG).items():
        if e.get("repo") and e.get("rev") and e.get("hash"):
            p = TeamProgram(name)
            p.read_first = not e["repo"].startswith(OWN) or e["repo"] in copies
            found.append(p)
    return found


def everything():
    """Every program Sona has, the core's first by weight: NixOS brings the
    security fixes, so it is tried before the rest."""
    said = nix(["eval", "--json", ".#lib.refresh.inputs"], timeout=900)
    try:
        inputs = json.loads(said.out)
    except ValueError:
        sys.exit("refresh-programs: Sona's inputs could not be read:\n" + reason(said.log))
    first = ["nixpkgs", "linda", "home-manager"]
    order = {n: i for i, n in enumerate(first)}
    found = [Input(n, part) for part in ("core", "programs")
             for n in sorted(inputs[part], key=lambda n: (order.get(n, 9), n))]
    found += team_programs()
    found += [Recipe(n) for n in read_json(VERSIONS)]
    found.append(Script("claude-code", CLAUDE, "tools/update-claude-code.sh", newest_claude))
    found.append(Script("open-world", WORLD, "tools/update-open-world.sh", newest_world))
    # With Secure Boot on, a computer starts with these. So they are the core's.
    found.append(Script("ubuntu-signed", UBUNTU, UBUNTU_SCRIPT, newest_ubuntu, part="core"))
    return found


# ----- proving that it works -----

KINDS = ("packages", "tests")
BUILD = ["build", "--no-link", "--print-build-logs"]


def proofs(names=None):
    """What proves that programs work (refresh.nix), of all of them or of
    these: {name: {"packages": [a .drv file, ...], "tests": [...]}}."""
    some = "p" if names is None else (
        "builtins.intersectAttrs { " + " ".join(f"{json.dumps(n)} = 1;" for n in names) + " } p")
    said = nix(["eval", "--json", ".#lib.refresh.proofs", "--apply",
                f"p: builtins.mapAttrs (_: builtins.mapAttrs (_: map (d: d.drvPath))) ({some})"], timeout=1800)
    if not said.ok:
        raise Trouble("Sona can't be worked out with it.\n" + reason(said.log))
    return json.loads(said.out)


# What went wrong. culprit: the one to blame, of those that moved (None: Sona
# as a whole does not work, and it could be any of them). other: one that did
# not move, and does not work with them. late: there was no time left, so it
# says nothing about any of them.
Failure = collections.namedtuple("Failure", "why culprit other late", defaults=(None, None, False))


class Prover:
    """Builds and tests. `before` is what each program's proof was before
    anything moved: only a program that moved, or that is built from other
    things than before, is proven again.
    broken: programs that don't work whatever moves, so they hold back no
    other: {name: why}.
    notes: after a proof that went well, the programs that did not move and
    don't pass their proof, but did not count, and the installer: {name: why}."""

    def __init__(self, part, core=(), clean=False, until=None):
        self.part, self.core, self.clean, self.until = part, set(core), clean, until
        self.broken, self.notes = {}, {}
        try:
            self.before = proofs()
        except Trouble:
            self.before = {}      # then all of it is built

    def nix(self, args, timeout):
        """Asks Nix, for as long as there is time."""
        left = self.until - time.time() if self.until else timeout
        if left < 60:
            raise OutOfTime
        said = nix(args, min(timeout, left))
        if not said.ok and self.until and time.time() > self.until - 5:
            raise OutOfTime
        return said

    def works(self, what, args, timeout):
        """(did it work, its log)"""
        print(f"  {what}", flush=True)
        start = time.time()
        said = self.nix(args, timeout)
        print(f"    {'Yes' if said.ok else 'NO'}, after {int(time.time() - start) // 60} minutes.",
              flush=True)
        if not said.ok:
            print("\n".join(lines_of(said.log)[-4000:]), flush=True)
        return said.ok, said.log

    def step(self, what, args, timeout, tries=2):
        """Raises Trouble if it does not work, a second time either: once may
        have been chance, or the network."""
        for left in reversed(range(tries)):
            ok, log = self.works(what, args, timeout)
            if ok:
                return
            if left:
                print("    Once more.", flush=True)
        raise Trouble(f"{what} No.\n{reason(log)}")

    def work_out(self, them):
        for what in them:
            self.step(f"Can {what[2:].removesuffix('.drvPath')} be worked out?", ["eval", "--raw", what], 1800)

    def make_room(self):
        if self.clean and shutil.disk_usage("/nix").free < 45e9:
            command(["nix-collect-garbage", "-d"], timeout=1800)

    def worked_out(self, moved):
        """All proofs, or the Failure if they can't be worked out."""
        try:
            return proofs()
        except Trouble:
            pass
        for name in moved:
            try:
                proofs([name])
            except Trouble as e:
                return Failure(str(e), culprit=name)
        try:
            return proofs()
        except Trouble as e:
            return Failure(str(e))

    def programs(self, moved):
        """The Failure of a program, or None; and self.notes."""
        now = self.worked_out(moved)
        if isinstance(now, Failure):
            return now
        new = {}
        for name in [*moved, *sorted(set(now) - set(moved))]:
            was = self.before.get(name, {})
            # (Its tests alone don't say: many have all of Sona in them.)
            if name not in moved and now[name]["packages"] == was.get("packages"):
                continue
            if name in self.broken and name not in moved:
                self.notes[name] = self.broken[name]
                continue
            new[name] = {kind: [d + "^*" for d in now.get(name, {}).get(kind, ()) if d not in was.get(kind, ())]
                         for kind in KINDS}
        everything = sorted({d for kinds in new.values() for ds in kinds.values() for d in ds})
        if not everything:
            return None
        ok, _ = self.works("Do the programs build and start, and pass their own tests? "
                           f"({len(everything)} things to build or try)",
                           [*BUILD, "--keep-going", *everything], 5 * 3600)
        if ok:
            return None
        # What worked is there now, and takes no time. What did not gets its
        # second try here, with the whole computer to itself.
        for name, kinds in new.items():
            for kind, words in (("packages", "Does {} build?"),
                                ("tests", "Does {} start, and pass its own tests?")):
                try:
                    if kinds[kind]:
                        self.step(words.format(name), [*BUILD, *kinds[kind]], 3 * 3600, tries=1)
                except Trouble as e:
                    if name in moved:
                        return Failure(str(e), culprit=name)
                    if self.part == "core" and name not in self.core and name not in NEEDED and kind == "tests":
                        self.notes[name] = str(e)
                    else:
                        return Failure(f"{name}, which did not move, does not work with it any more.\n{e}",
                                       other=name)
        return None

    def __call__(self, names):
        """None if Sona works with the files as they are, or the Failure.
        names: the programs that were moved."""
        self.notes = {}
        try:
            self.make_room()
            failure = self.programs(names) if names else None
            if failure:
                return failure
            self.step("Do Sona's own checks pass?", BUILD + CHECKS, 2 * 3600)
            self.work_out(EVALUATED)
            if WINDOWS in names and (why := self.as_it_is(WINDOWS)):
                return Failure(why, culprit=WINDOWS)
            if self.part == "core":
                self.step("Does a whole Sona build?", BUILD + CORE_BUILDS, 4 * 3600)
                self.step("Does it start and talk?", BUILD + CORE_TALKS, 2 * 3600)
        except Trouble as e:
            return Failure(str(e))
        except OutOfTime:
            return Failure(NO_TIME, late=True)
        if self.part == "core":
            try:
                why = self.as_it_is(INSTALLER)
            except OutOfTime:
                why = NO_TIME
            if why:
                self.notes[INSTALLER] = why
        return None

    def as_it_is(self, name):
        """Why this program's own proof fails with the files as they are, or
        None. Asked when it is at the version Sona has."""
        try:
            if name == INSTALLER:
                self.step("Does the installer still take Sona's changes?", BUILD + INSTALLER_BUILDS, 2 * 3600)
            if name in (INSTALLER, WINDOWS):
                self.work_out(DISC)
                return None
            kinds = proofs([name]).get(name, {})
            if drvs := [d + "^*" for kind in KINDS for d in kinds.get(kind, ())]:
                self.step(f"Does {name} pass in the version Sona has?", [*BUILD, *drvs], 3 * 3600)
        except Trouble as e:
            return str(e)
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
            except Exception as e:      # of any kind: the others go on
                trouble[name] = in_words(e)
    return targets, trouble


Result = collections.namedtuple("Result", "moved held sona_fault notes", defaults=({},))


def refresh(programs, prover_for, say=print, until=None, anyway=False, noted=()):
    """Bring these programs up to date (the top of this file says how).
    prover_for: makes the Prover, before anything moves.
    until: after that time (time.time()) nothing more is tried.
    anyway: with nothing newer, prove Sona as it is.
    noted: programs that did not pass their proof last time.
    Result: moved {name: what changed}, held {name: why}, sona_fault: why
    Sona itself does not work, if that is what stopped it, and notes {name:
    why}: programs that don't pass their proof with what is in Sona now."""
    say("Looking for newer versions.")
    targets, held = look(programs)
    for name, why in held.items():
        say(f"  {name} could not be looked up: {why}")
    waiting = [p for p in programs if p.name in targets]
    moved, fault, notes = {}, [], {}
    if not waiting:
        say("Everything is at its newest version.")
        if not (anyway or noted):
            return Result(moved, held, None, notes)
    prove = prover_for()
    asked = []        # was Sona proven as it is?
    tried = []        # (all the files, why Sona does not work with them)
    failed = set()    # the ones that were put back

    def by_itself(name, late=None):
        """Why this program's proof fails with the files as they are."""
        try:
            return prove.as_it_is(name)
        except OutOfTime:
            return late

    def move(p):
        """What changed, or None (and then its files are as they were)."""
        before = snapshot()
        try:
            words = p.move(targets[p.name])
        except Exception as e:          # of any kind: the others go on
            put_back(before)
            held[p.name] = in_words(e)
            say(f"  {p.name} stays at the version it has: {held[p.name]}")
            return None
        if words:
            say(f"  {p.name}: {words}")
        return words

    def late(group):
        for p in group:
            held.setdefault(p.name, NO_TIME)

    def settle(group):
        """Move these, on top of what stayed already, and keep what works."""
        if fault or not group:
            return
        if until and time.time() > until:
            late(group)
            return
        before = snapshot()
        say("Moving to the newer versions.")
        words = {p.name: w for p in group if (w := move(p))}
        if not words:
            return
        here = snapshot()
        known = [why for files, why in tried if files == here]
        if len(group) == 1 and known:
            say("  That was tried already.")
            put_back(before)
            failed.add(group[0].name)
            held.setdefault(group[0].name, known[0])
            return
        say(f"Does Sona work with {'it' if len(words) == 1 else 'them'}?")
        failure = prove(list(words))
        if failure is None:
            moved.update(words)
            for name in words:
                held.pop(name, None)
            notes.clear()         # the last proof was of all that stays
            notes.update(prove.notes)
            return
        put_back(before)
        group = [p for p in group if p.name in words]
        if failure.late:
            late(group)
            return
        if failure.other and failure.other not in prove.broken and (own := by_itself(failure.other)):
            say(f"{failure.other} does not work without them either.")
            prove.broken[failure.other] = own
            settle(group)
            return
        tried.append((here, failure.why))
        if failure.culprit in words:
            held[failure.culprit] = failure.why
            failed.add(failure.culprit)
            say(f"{failure.culprit} does not work, and stays at the version it has.")
            settle([p for p in group if p.name != failure.culprit])
            return
        if not asked:
            say("No. Does Sona work as it is?")
            as_it_is = prove([])
            if as_it_is and as_it_is.late:
                late(group)
                return
            asked.append(True)
            if as_it_is is not None:
                say("No. The fault is Sona's own, so no new version can be judged.")
                fault.append(as_it_is.why)
                return
            say("Yes, so it is one of the new versions.")
        if len(group) == 1:
            held[group[0].name] = failure.why
            failed.add(group[0].name)
            say(f"{group[0].name} stays at the version it has.")
            return
        half = len(group) // 2
        settle(group[:half])
        settle(group[half:])

    if waiting:
        settle(waiting)
    elif anyway and (failure := prove([])):
        fault.append(failure.why)
    # Was it really the fault of the ones that were put back? Each once more
    # with what stayed, and again when that brought another one in.
    stayed = None
    while failed and not fault and stayed != len(moved):
        stayed = len(moved)
        for p in waiting:
            if p.name in failed and p.name not in moved:
                say(f"{p.name} once more, with what stayed.")
                settle([p])
    for name in sorted(failed - set(moved)):
        if not fault and (own := by_itself(name)):
            say(f"{name} can't be judged: its proof fails with the version Sona has too.")
            held[name] = ("Its proof does not pass with the version Sona has either, so this says nothing "
                          "about the new version. The proof (refresh.nix), or Sona, has to be mended:\n" + own)
    # The ones that did not pass last time: are they mended?
    for name in noted:
        if name not in {*moved, *held, *notes}:
            if own := by_itself(name, "It did not pass last time. " + NO_TIME):
                notes[name] = own
    return Result(moved, held, fault[0] if fault else None, notes)


def report(folder, result, part, unread=(), copies=None):
    """What the workflow puts on GitHub. unread: programs by others, with a
    newer version that a person has to read; copies: what behind() found."""
    os.makedirs(folder, exist_ok=True)

    def put(name, text):
        write_text(os.path.join(folder, name), text)
    put("changed", "yes" if result.moved else "no")
    names = {"programs": "Sona's programs", "core": "what Sona's system is built from"}[part]
    body = [f"The daily look for newer versions of {names} found these:", ""]
    body += [f"- {name}: {words}" for name, words in result.moved.items()]
    body += ["", {
        "programs": "They build and start, their own tests and Sona's checks pass, and a Sona computer and "
                    "the install disc can be worked out with them, so this is merged by itself.",
        "core": "A whole Sona system builds with them. Started in a virtual machine, it reached the "
                "desktop by itself, the screen reader was running, and speech came out of the screen "
                "reader and of every Speech Dispatcher voice. Sona's programs build with them too. So this "
                "is merged by itself. Real sound cards and graphics cards were not tried."}[part]]
    if result.held:
        body += ["", "Held back: " + ", ".join(sorted(result.held)) + ". The issue about versions held "
                 "back says why."]
    if result.notes:
        body += ["", "Not passing their own tests with what is in Sona now: " + ", ".join(sorted(result.notes))
                 + ". That held nothing back. The issue about versions held back says more."]
    put("body.md", "\n".join(body) + "\n")

    # All the reasons together must fit in one issue.
    many = len(result.held) + len(result.notes)
    size = min(6000, (ISSUE_MAX - 10000) // max(many, 1))

    def quoted(why, size=size):
        return ["", "```", why[:size // 2] + "\n[...]\n" + why[-size // 2:] if len(why) > size else why, "```", ""]
    held = []
    if result.sona_fault:
        held += ["**Sona itself does not pass, whatever the versions.** So no new version of "
                 f"{names} can be judged, and none goes in until that is mended. What it said:",
                 *quoted(result.sona_fault, 6000)]
    for name, why in sorted(result.held.items()):
        held += [f"**{name}** stays at the version it has.", *quoted(why)]
    for name, why in sorted(result.notes.items()):
        then = ("no new install disc can be made until it is mended (installer.nix)" if name == INSTALLER else
                "whoever has it may find it broken, so it has to be mended")
        held += [f"**{name}** does not pass its own tests with what is in Sona now. That held nothing back, "
                 f"but {then}:", *quoted(why)]
    for name, words in sorted(dict(unread).items()):
        held += [f"**{name}** has a newer version that nobody on the team has read. {words}", ""]
    for name, words in sorted((copies or {}).items()):
        held += [f"**{name}**: {words}", ""]
    if held:
        held = [f"The daily version refresh could not bring everything among {names} up to date. What "
                "works went in; this needs a person:", ""] + held + [
            "It is tried again every day, and this issue closes by itself once all is well. To try one on "
            f"a Sona computer, in a checkout: tools/refresh-programs.py run --part {part} --only NAME"]
        put("held.md", "\n".join(held)[:ISSUE_MAX + 4000] + "\n")


def these(programs, names, looking=False):
    """The programs to look at, or to move: the ones with these names, or
    all. One that a person reads first only moves when it is named: who
    names it has read it."""
    return [p for p in programs if (p.name in names if names else looking or not p.read_first)]


def unread_versions(programs):
    """The programs by somebody outside the team that have a newer version,
    in words for the person who reads it."""
    targets, trouble = look(programs)
    found = {name: f"Could not be looked up: {why}" for name, why in trouble.items()}
    for p in programs:
        if p.name in targets:
            e = p.entry()
            found[p.name] = (
                "It is by somebody outside the team, so a person reads what changed first (CONTRIBUTING.txt): "
                f"https://github.com/{e['repo']}/compare/{e['rev']}...{targets[p.name]} "
                f"Then, in a checkout: tools/refresh-programs.py run --part programs --only {p.name}, and a "
                "pull request with what that changed.")
    return found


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
    run.add_argument("--noted", nargs="*", default=[], metavar="NAME")
    a = parser.parse_args()

    # A run takes hours: each line should reach the log when it happens.
    sys.stdout.reconfigure(line_buffering=True)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    programs = everything()
    if a.do == "list":
        for p in programs:
            print(f"{p.name}: {p.now()}. {p.source.rstrip('.')}. Part: {p.part}."
                  + (" A person reads each new version first: somebody outside the team makes it."
                     if p.read_first else ""))
        for file, why in BY_HAND.items():
            print(f"{file}: by hand. {why}")
        return 0

    chosen = a.names if a.do == "look" else a.only
    unknown = set(chosen or ()) - {p.name for p in programs}
    if unknown:
        sys.exit("refresh-programs: Sona has no program called " + ", ".join(sorted(unknown)))
    unread = [p for p in programs if p.read_first]
    core = {p.name for p in programs if p.part == "core"}
    programs = these(programs, chosen, a.do == "look")

    if a.do == "look":
        targets, trouble = look(programs)
        for p in programs:
            if p.name in targets:
                t = targets[p.name]
                t = t if isinstance(t, str) else t.get("version") or f"{t['rev'][:7]}"
                t = t if t != p.now() else "another build of it"
                print(f"{p.name}: {p.now()} → {t[:7] if re.fullmatch('[0-9a-f]{40}', t) else t}")
            elif p.name in trouble:
                print(f"{p.name}: {trouble[p.name]}")
        print(f"{len(targets)} of {len(programs)} have a newer version.")
        if not chosen:
            for name, words in behind().items():
                print(f"{name}: {words}")
        return 1 if trouble else 0

    programs = [p for p in programs if p.part == a.part]
    until = time.time() + a.hours * 3600 if a.hours else None
    result = refresh(programs, lambda: Prover(a.part, core, a.clean, until), until=until, anyway=a.anyway,
                     noted=a.noted)
    print()
    for name, words in result.moved.items():
        print(f"Moved: {name}, {words}")
    for name in sorted(result.held):
        print(f"Held back: {name}")
    for name in sorted(result.notes):
        print(f"Does not pass its own tests now: {name}")
    if result.sona_fault:
        print("Sona itself does not pass, so nothing moved.")
    if not any(result):
        print("Nothing to do.")
    if a.report:
        whole = a.part == "programs" and not chosen
        report(a.report, result, a.part, unread_versions(unread) if whole else {}, behind() if whole else {})
    return 0


if __name__ == "__main__":
    sys.exit(main())

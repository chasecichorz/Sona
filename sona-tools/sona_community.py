"""sona_community.py: Sona Community, programs made by people in Sona's
community (github.com/sona-linux/sona-community), a little like Arch's
AUR. Sona Manager's Community Programs category and "sona community" use
it; it is loaded from share/sona beside Sona Manager (sona-tools.nix).

The catalog is a repository with one small file per program, checked by
GitHub when it comes in. Its index.json lists the programs and the
catalog commit they were checked at, and takedowns.json the programs the
maintainers took down. Both are read from the catalog's main branch and
kept in ~/.cache/sona/community, so the list still shows when GitHub
can't be reached.

A program is installed for the one person only, never for the whole
computer: "nix profile add" of the catalog's flake at that exact commit
(github:sona-linux/sona-community/COMMIT#NAME), which builds it from its
own pinned source. NixOS puts ~/.nix-profile/bin on PATH and
~/.nix-profile/share in XDG_DATA_DIRS, so its programs and menu entries
are there for that person. What was installed from here, and at which of
the program's own commits, is kept in ~/.local/state/sona/community.json,
so that an update can be offered (never made by itself) when the
catalog's commit for it changes.

Submitting a program (Sona Manager's "Submit a program", and "sona
community submit REPO"): the program's newest commit and its hash are
worked out with "nix flake prefetch", its license is read from its
LICENSE file, the way to build it is found from what is in it, the build
is tried with the catalog's own build.nix, and then GitHub's gh forks the
catalog, adds the one file on a branch and opens the pull request.

Tests change NIX, GH and the addresses below (checks/community-test.py).
"""

import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

CATALOG_REPO = "sona-linux/sona-community"
# Where index.json and takedowns.json are read from, and the flake that
# builds the programs. A folder (a path) works for both, for tests.
INDEX_URL = os.environ.get("SONA_COMMUNITY_URL",
                           f"https://raw.githubusercontent.com/{CATALOG_REPO}/main")
FLAKE = os.environ.get("SONA_COMMUNITY_FLAKE", f"github:{CATALOG_REPO}")
# Tests put stand-ins here (SONA_COMMUNITY_NIX, SONA_COMMUNITY_GH): Sona
# Manager puts NixOS's own folders first on PATH, so PATH can't do it.
NIX = [os.environ.get("SONA_COMMUNITY_NIX") or "nix"]
# Found when first needed: gh, or gh from nixpkgs (gh_command).
GH = [os.environ["SONA_COMMUNITY_GH"]] if os.environ.get("SONA_COMMUNITY_GH") else None
# Sona Manager puts its nix_env here: the environment for a Nix that
# downloads and builds, without the stores that are down.
nix_env = None
SYSTEM = "x86_64-linux"
FAKE_HASH = "sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

NOT_CHECKED = "Community program, not checked by the Sona team"

# Sona's own programs on this computer (sona-programs.nix). A community
# program can be promoted into them: the catalog's entry then says
# "promoted_to": "team" (and "team_id", the id in Sona's catalog, when it
# differs from the name), and Sona's own entry says "fromCommunity": NAME.
# When Sona has it, Sona's own one is preferred.
TEAM_FILE = os.environ.get("SONA_COMMUNITY_TEAM_FILE", "/etc/sona/programs.json")


def _home(*parts):
    return os.path.join(os.path.expanduser("~"), *parts)


def cache_dir():
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or _home(".cache"), "sona", "community")


def state_file():
    return os.path.join(os.environ.get("XDG_STATE_HOME") or _home(".local", "state"),
                        "sona", "community.json")


def prefs_file():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or _home(".config"),
                        "sona", "community.json")


def submissions_dir():
    return os.path.join(os.environ.get("XDG_DATA_HOME") or _home(".local", "share"),
                        "sona", "community-submissions")


def _load(path, default):
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


# ---------- the catalog ----------

def _read(url, timeout=20):
    """The text at an https:// or file:// address, or in a folder."""
    if "://" not in url:
        with open(url, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(url, headers={"User-Agent": "sona-manager"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


class Catalog:
    """The list of programs (index.json) and what was taken down
    (takedowns.json). note says, in plain words, when the list is an old
    copy because GitHub couldn't be reached; it is empty otherwise."""

    def __init__(self, index, takedowns, note=""):
        self.rev = index.get("catalogRev", "") if isinstance(index, dict) else ""
        progs = index.get("programs", []) if isinstance(index, dict) else []
        self.programs = {p["name"]: p for p in progs
                         if isinstance(p, dict) and isinstance(p.get("name"), str)}
        downs = takedowns.get("takedowns", []) if isinstance(takedowns, dict) else []
        self.takedowns = {t["name"]: t for t in downs
                          if isinstance(t, dict) and isinstance(t.get("name"), str)}
        self.note = note

    def get(self, name):
        return self.programs.get(name)


def load_catalog(refresh=True):
    """The catalog: downloaded again (refresh), or the copy kept from last
    time. GitHub being unreachable is not an error while there is a copy."""
    folder = cache_dir()
    got, note = {}, ""
    if refresh:
        try:
            for name in ("index.json", "takedowns.json"):
                text = _read(f"{INDEX_URL}/{name}")
                got[name] = json.loads(text)
        except (OSError, ValueError, urllib.error.URLError):
            got = {}
        if got:
            os.makedirs(folder, exist_ok=True)
            for name, data in got.items():
                _save(os.path.join(folder, name), data)
    if not got:
        index = _load(os.path.join(folder, "index.json"), {})
        takedowns = _load(os.path.join(folder, "takedowns.json"), {})
        if not index:
            if refresh:
                raise RuntimeError("The list of community programs couldn't be downloaded, "
                                   "and there is no copy from before. Check the internet "
                                   "connection and try again.")
            return Catalog({}, {})
        when = time.strftime("%B %d", time.localtime(
            os.path.getmtime(os.path.join(folder, "index.json"))))
        note = (f"GitHub couldn't be reached, so this is the list from {when}." if refresh
                else f"This is the list from {when}.")
        got = {"index.json": index, "takedowns.json": takedowns}
    return Catalog(got["index.json"], got.get("takedowns.json", {}), note)


# ---------- what is installed ----------

def _nix(args, **kw):
    if nix_env and (args[0] == "build" or args[:2] == ["profile", "add"]):
        kw["env"] = nix_env()
    return subprocess.run(NIX + args, capture_output=True, text=True, **kw)


def profile_names():
    """The names of everything in this person's nix profile, or None when nix
    can't say it."""
    out = _nix(["profile", "list", "--json"])
    try:
        elements = json.loads(out.stdout).get("elements", {}) if out.returncode == 0 else None
    except (ValueError, AttributeError):
        elements = None
    if elements is None:
        return None
    if isinstance(elements, list):
        return {e.get("attrPath", "").rsplit(".", 1)[-1] for e in elements}
    return set(elements)


def has_window(name):
    """True when the program name in this person's nix profile has a menu
    entry (share/applications), False when it has none, and None when that
    can't be told."""
    out = _nix(["profile", "list", "--json"])
    try:
        elements = json.loads(out.stdout or "{}").get("elements", {})
    except ValueError:
        return None
    if isinstance(elements, list):
        found = [e for e in elements if e.get("attrPath", "").rsplit(".", 1)[-1] == name]
    else:
        found = [elements[name]] if isinstance(elements.get(name), dict) else []
    paths = [p for e in found for p in e.get("storePaths", [])]
    if not paths:
        return None
    return any(os.path.isdir(os.path.join(p, "share", "applications"))
               and any(f.endswith(".desktop")
                       for f in os.listdir(os.path.join(p, "share", "applications")))
               for p in paths)


def installed(forget=True):
    """{name: {"rev": the program's commit, "catalogRev": ...}} for the
    community programs this person has. One removed some other way (nix
    profile remove) is forgotten here too, unless nix can't say what there
    is. What looks by itself, at any moment, asks with forget=False: while
    a program is updated, it is not in the profile for some minutes."""
    state = _load(state_file(), {})
    have = state.get("installed", {})
    if not isinstance(have, dict):
        return {}
    there = profile_names()
    gone = [] if there is None else [n for n in have if n not in there]
    for n in gone:
        del have[n]
    if gone and forget:
        _save(state_file(), {**state, "installed": have})
    return have


def _remember(name, entry):
    state = _load(state_file(), {})
    have = state.get("installed", {})
    have = have if isinstance(have, dict) else {}
    if entry is None:
        have.pop(name, None)
    else:
        have[name] = entry
    _save(state_file(), {**state, "installed": have})


def accepted():
    """Whether this person said yes, once, to installing programs the Sona
    team didn't check."""
    return _load(prefs_file(), {}).get("accepted") is True


def accept():
    prefs = _load(prefs_file(), {})
    prefs["accepted"] = True
    _save(prefs_file(), prefs)


FIRST_TIME = ("Community programs are made by people in Sona's community, not by the "
              "Sona team, and the Sona team does not check them. Automatic checks only "
              "make sure that each one is free software, builds, and asks for nothing "
              "more than a plain program. Once installed, a program can do anything "
              "your account can do. Install only programs you trust. They are installed "
              "for your account only. Go on? You are only asked this once.")


def team_programs():
    """Sona's own programs on this computer, as listed in programs.json."""
    data = _load(TEAM_FILE, {})
    progs = data.get("programs", [])
    return [p for p in progs if isinstance(p, dict) and isinstance(p.get("id"), str)]


def promoted(catalog, name, team=None):
    """Sona's own entry for a community program that was promoted into
    Sona's catalog, if this computer's Sona has it; None otherwise."""
    team = team_programs() if team is None else team
    p = catalog.programs.get(name) or {}
    wanted = p.get("team_id") or name if p.get("promoted_to") == "team" else None
    for t in team:
        if t.get("fromCommunity") == name or (wanted and t["id"] == wanted):
            return t
    return None


def switches(catalog, have=None, team=None):
    """[(name, Sona's entry)] for community programs this person has that
    Sona now has as its own, checked by the Sona team."""
    have = installed() if have is None else have
    team = team_programs() if team is None else team
    return [(n, t) for n in sorted(have) for t in [promoted(catalog, n, team)] if t]


def promoted_words(name, team_entry):
    return (f"{name} is now one of Sona's own programs, checked by the Sona team, called "
            f"{team_entry.get('name') or team_entry['id']}. Install that one instead, in "
            f"All Software or with: sona add {team_entry['id']}")


def rows(catalog, have=None):
    """The lines of the list, as (name, words), each one plainly labelled."""
    have = installed() if have is None else have
    team = team_programs()
    out = []
    for name in sorted(catalog.programs):
        p = catalog.programs[name]
        t = promoted(catalog, name, team)
        if t:
            out.append((name, f"{name}: {p.get('about', '')}. Now one of Sona's own programs, "
                        f"checked by the Sona team, called {t.get('name') or t['id']}"
                        + (". You have the community copy: switch to Sona's own."
                           if name in have else
                           ", installed." if t.get("installed") else ".")))
            continue
        state = ""
        if name in have:
            state = (" Installed, an update is available." if have[name].get("rev") != p.get("rev")
                     else " Installed.")
        out.append((name, f"{name}: {p.get('about', '')}. By {p.get('author', 'someone')}."
                    f"{state} {NOT_CHECKED}."))
    for name in sorted(set(have) - set(catalog.programs)):
        if name in catalog.takedowns:
            why = catalog.takedowns[name].get("reason", "")
            out.append((name, f"{name}: installed, and TAKEN DOWN from Sona Community"
                        f"{': ' + why if why else ''}. Remove it."))
        else:
            out.append((name, f"{name}: installed, no longer in the list."))
    return out


def search(catalog, words):
    words = [w.lower() for w in words]
    found = []
    for name, p in sorted(catalog.programs.items()):
        hay = " ".join(str(p.get(k, "")) for k in ("name", "about", "author")).lower()
        if all(w in hay for w in words):
            found.append(p)
    return found


def taken_down(catalog, have=None):
    """[(name, reason)] of what this person has that was taken down."""
    have = installed() if have is None else have
    return [(n, catalog.takedowns[n].get("reason", "")) for n in sorted(have)
            if n in catalog.takedowns]


def updates(catalog, have=None):
    have = installed() if have is None else have
    return [n for n in sorted(have) if n in catalog.programs
            and catalog.programs[n].get("rev") != have[n].get("rev")]


def waiting(catalog, have=None):
    """What this person should hear about their community programs without
    opening the page: [(what it is about, words, a warning or not)]. Nothing
    of it is done by itself: nobody at Sona checks these programs."""
    have = installed() if have is None else have
    where = "in Sona Manager, Community Programs."
    found = []
    down = taken_down(catalog, have)
    for name, why in down:
        found.append(([f"taken down: {name}"],
                      f"Warning: {name} was taken down from Sona Community by its maintainers"
                      f"{': ' + why.rstrip('.') if why else ''}. You can remove it {where}", True))
    # The list can still have such a program. To remove it is all there is to say.
    have = {name: have[name] for name in have if name not in dict(down)}
    sonas = [name for name, _ in switches(catalog, have)]
    for name in sonas:
        found.append(([f"Sona's own: {name}"],
                      f"{name} is now one of Sona's own programs, and that one updates by "
                      f"itself. Yours is the community copy, which doesn't. You can switch {where}",
                      False))
    new = [name for name in updates(catalog, have) if name not in sonas]
    if new:
        names = new[0] if len(new) == 1 else ", ".join(new[:-1]) + " and " + new[-1]
        found.append(([f"{name} {catalog.programs[name].get('rev')}" for name in new],
                      "Sona Community has " + ("a newer version" if len(new) == 1 else "newer versions")
                      + f" of {names}. You can update {'it' if len(new) == 1 else 'them'} {where}",
                      False))
    return found


def flake_ref(catalog, name):
    """The catalog's flake at the commit the list was made at."""
    if FLAKE.startswith("github:") and catalog.rev:
        return f"{FLAKE}/{catalog.rev}#{name}"
    return f"{FLAKE}#{name}"


def _why(stderr):
    return next((line.strip() for line in stderr.splitlines() if "error:" in line),
                stderr.strip()[-300:] or "it didn't work")


def install(catalog, name, log=print):
    p = catalog.get(name)
    if name in catalog.takedowns:
        raise RuntimeError(f"{name} was taken down from Sona Community, so it can't be installed: "
                           + catalog.takedowns[name].get("reason", ""))
    if p is None:
        raise RuntimeError(f"There is no community program called {name}. "
                           "sona community list shows them all.")
    team = promoted(catalog, name)
    if team:
        raise RuntimeError(promoted_words(name, team))
    if name in installed():
        return f"{name} is already installed for your account."
    if name in (profile_names() or ()):
        raise RuntimeError(f"Something else called {name} is already installed for your "
                           "account (in Advanced Software). Remove that first.")
    ref = flake_ref(catalog, name)
    log(f"Progress: Building {name} from its source, for your account. "
        "The first time can take several minutes.")
    r = _nix(["profile", "add", ref])
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't install {name}: {_why(r.stderr)}")
    _remember(name, {"rev": p.get("rev", ""), "catalogRev": catalog.rev, "ref": ref})
    window = has_window(name)
    if window is False:
        where = "It has no window of its own: it is a command, for a terminal."
    else:
        where = ("If it has a window, it is in the menu (after you log in again, if not "
                 "at once).")
    return f"Installed {name} for your account. {where} {NOT_CHECKED}."


def remove(name, log=print):
    if name not in installed():
        raise RuntimeError(f"{name} isn't installed from Sona Community.")
    log(f"Progress: Removing {name}.")
    r = _nix(["profile", "remove", name])
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't remove {name}: {_why(r.stderr)}")
    _remember(name, None)
    return f"Removed {name}."


def update(catalog, name, log=print):
    have = installed()
    if name not in have:
        raise RuntimeError(f"{name} isn't installed from Sona Community.")
    if name in catalog.takedowns:
        raise RuntimeError(f"{name} was taken down, so there is no update. Remove it instead.")
    p = catalog.get(name)
    if p is None or p.get("rev") == have[name].get("rev"):
        return f"{name} is up to date."
    old, ref = have[name], flake_ref(catalog, name)
    log(f"Progress: Updating {name}.")
    # Built first, while the one from before is still in its place: a new
    # version that doesn't build, or a connection that is lost, takes
    # nothing away.
    for step in (["build", "--no-link", ref], ["profile", "remove", name]):
        r = _nix(step)
        if r.returncode != 0:
            raise RuntimeError(f"Couldn't update {name}, so you still have the version you had: "
                               + _why(r.stderr))
    r = _nix(["profile", "add", ref])
    if r.returncode != 0:
        why = _why(r.stderr)
        back = _nix(["profile", "add", old.get("ref") or ref])
        if back.returncode != 0:
            _remember(name, None)
            raise RuntimeError(f"Couldn't update {name} ({why}), nor put the old version back.")
        _remember(name, old)  # in case something looked in between (installed)
        raise RuntimeError(f"Couldn't update {name}, so the version you had is back: {why}")
    _remember(name, {"rev": p.get("rev", ""), "catalogRev": catalog.rev, "ref": ref})
    return f"Updated {name}."


# ---------- submitting a program ----------

def parse_repo(text):
    """(owner, repo) from https://github.com/OWNER/REPO, github.com/OWNER/REPO,
    git@github.com:OWNER/REPO.git or OWNER/REPO; None if it isn't one."""
    t = text.strip().removesuffix("/").removesuffix(".git")
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com[/:]([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)$", t) \
        or re.match(r"^git@github\.com:([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)$", t) \
        or re.match(r"^([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)$", t)
    return (m.group(1), m.group(2)) if m else None


def is_public(owner, repo):
    """True if the repository can be seen without signing in; None if
    GitHub couldn't be asked."""
    try:
        _read(f"https://github.com/{owner}/{repo}", timeout=20)
        return True
    except urllib.error.HTTPError as e:
        return False if e.code == 404 else None
    except (OSError, urllib.error.URLError):
        return None


def prefetch(owner, repo, ref=""):
    """(full commit, hash, folder) of the repository's newest commit, or of
    the branch or tag ref."""
    where = f"github:{owner}/{repo}" + (f"/{ref}" if ref else "")
    r = _nix(["flake", "prefetch", "--json", where])
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't download {owner}/{repo}"
                           f"{' at ' + ref if ref else ''}: {_why(r.stderr)}")
    got = json.loads(r.stdout)
    rev = got.get("locked", {}).get("rev", "")
    if not re.match(r"^[0-9a-f]{40}$", rev):
        raise RuntimeError("GitHub didn't say which commit that is.")
    return rev, got["hash"], got["storePath"]


# (SPDX name, words that are in that license's text), most particular first.
LICENSE_TEXTS = [
    ("AGPL", "GNU AFFERO GENERAL PUBLIC LICENSE"),
    ("LGPL-3", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 3"),
    ("LGPL-2.1", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 2.1"),
    ("GPL-3", r"GNU GENERAL PUBLIC LICENSE\s+Version 3"),
    ("GPL-2", r"GNU GENERAL PUBLIC LICENSE\s+Version 2"),
    ("Apache-2.0", r"Apache License,?\s+Version 2.0"),
    ("MPL-2.0", r"Mozilla Public License,?\s+(Version|v\.)\s*2.0"),
    ("EPL-2.0", r"Eclipse Public License\s*-?\s*v\s*2.0"),
    ("EUPL-1.2", r"EUROPEAN UNION PUBLIC LICEN[CS]E v\. 1.2"),
    ("BSL-1.0", "Boost Software License - Version 1.0"),
    ("CC0-1.0", "CC0 1.0 Universal"),
    ("Unlicense", "This is free and unencumbered software released into the public domain"),
    ("Artistic-2.0", "The Artistic License 2.0"),
    ("Zlib", "This software is provided 'as-is', without any express or implied"),
    ("MIT", "Permission is hereby granted, free of charge, to any person obtaining"),
    ("BSD-3-Clause", "Redistribution and use in source and binary forms(?s:.*)Neither the name"),
    ("BSD-2-Clause", "Redistribution and use in source and binary forms"),
    ("ISC", "Permission to use, copy, modify, and(/or)? distribute this software for any"
            r"\s+purpose with or without fee is hereby granted, provided that"),
    ("0BSD", "Permission to use, copy, modify, and(/or)? distribute this software for any"
             r"\s+purpose with or without fee is hereby granted"),
]


def find_license(folder):
    """The SPDX name of the license in the program's LICENSE (or COPYING)
    file, or None if there is none Sona Manager knows. For the GPL family,
    "-or-later" when the program says "or (at your option) any later
    version" outside the license text itself, "-only" otherwise."""
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    files = [n for n in names if re.match(r"^(LICEN[CS]E|COPYING)(\b|[._-])", n, re.I)
             and os.path.isfile(os.path.join(folder, n))]
    for n in sorted(files):
        with open(os.path.join(folder, n), encoding="utf-8", errors="replace") as f:
            text = " ".join(f.read().split())
        m = re.search(r"SPDX-License-Identifier:\s*([A-Za-z0-9.+-]+)", text)
        if m:
            return m.group(1)
        for spdx, words in LICENSE_TEXTS:
            if re.search(words, text, re.I):
                if spdx in ("AGPL", "LGPL-3", "LGPL-2.1", "GPL-3", "GPL-2"):
                    base = {"AGPL": "AGPL-3.0", "LGPL-3": "LGPL-3.0", "LGPL-2.1": "LGPL-2.1",
                            "GPL-3": "GPL-3.0", "GPL-2": "GPL-2.0"}[spdx]
                    return base + ("-or-later" if _says_or_later(folder, files) else "-only")
                return spdx
    return None


def _says_or_later(folder, license_files):
    for n in sorted(os.listdir(folder))[:60]:
        path = os.path.join(folder, n)
        if n in license_files or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read(200000)
        except OSError:
            continue
        if re.search(r"or \(at your option\) any later version|-or-later|GPL-?[23]\+|or later",
                     text, re.I):
            return True
    return False


def find_recipe(owner, repo, rev, folder):
    """How to build it, from what is in it: (recipe, words for the person)."""
    has = set(os.listdir(folder))
    if "flake.nix" in has:
        if "flake.lock" not in has:
            raise RuntimeError("The program has a flake.nix but no flake.lock. Run "
                               "nix flake lock in its folder, commit flake.lock, push, "
                               "and try again.")
        r = _nix(["eval", "--json", f"github:{owner}/{repo}/{rev}#packages.{SYSTEM}",
                  "--apply", "builtins.attrNames"])
        try:
            packages = json.loads(r.stdout) if r.returncode == 0 else []
        except ValueError:
            packages = []
        if not packages:
            raise RuntimeError(f"The program's flake has no packages for {SYSTEM}. Add "
                               f"packages.{SYSTEM}.default to it.")
        pick = "default" if "default" in packages else packages[0]
        return {"kind": "flake", "package": pick}, f"its flake's package {pick}"
    if "package.nix" in has:
        return {"kind": "package.nix"}, "its package.nix"
    if "pyproject.toml" in has:
        recipe = {"kind": "builder", "builder": "python"}
        with open(os.path.join(folder, "pyproject.toml"), encoding="utf-8", errors="replace") as f:
            text = f.read()
        systems = {"setuptools": "setuptools", "hatchling": "hatchling",
                   "poetry-core": "poetry-core", "poetry.core": "poetry-core",
                   "flit-core": "flit-core", "flit_core": "flit-core", "pdm-backend": "pdm-backend"}
        m = re.search(r"(?s)\[build-system\].*?requires\s*=\s*\[(.*?)\]", text)
        found = [v for k, v in systems.items() if m and k in m.group(1)]
        if found:
            recipe["buildSystem"] = sorted(set(found))
        m = re.search(r"(?s)\[project\].*?\ndependencies\s*=\s*\[(.*?)\]", text)
        if m:
            deps = [re.split(r"[<>=!~;\[ ]", d.strip().strip("\"'"))[0].lower().replace("_", "-")
                    for d in m.group(1).split(",") if d.strip().strip("\"'")]
            if deps:
                recipe["pythonDependencies"] = deps
        return recipe, "Python's standard builder, from its pyproject.toml"
    for marker, builder in (("meson.build", "meson"), ("CMakeLists.txt", "cmake"),
                            ("go.mod", "go"), ("Cargo.toml", "rust"),
                            ("Makefile", "make"), ("makefile", "make")):
        if marker in has:
            recipe = {"kind": "builder", "builder": builder}
            if builder == "rust":
                recipe["cargoHash"] = FAKE_HASH
            if builder == "go":
                recipe["vendorHash"] = FAKE_HASH
            return recipe, f"the standard {builder} builder, from its {marker}"
    raise RuntimeError("Sona Manager can't tell how to build this program. Add a "
                       "package.nix (written like a nixpkgs package) or a flake.nix to "
                       "its repository, push, and try again. The Sona Community README "
                       "says more.")


def catalog_folder():
    """The catalog's own files (flake.nix, build.nix...), downloaded."""
    if not FLAKE.startswith(("github:", "git+", "https:")):
        return FLAKE.removeprefix("path:")
    r = _nix(["flake", "prefetch", "--json", FLAKE])
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't download the Sona Community catalog: {_why(r.stderr)}")
    return json.loads(r.stdout)["storePath"]


def try_build(entry, log=print):
    """Build the program as the catalog would, with only this file in it.
    A go or rust program's hash of what it needs is worked out here: the
    first build says what it is. Returns the entry (with that hash)."""
    source = catalog_folder()
    work = tempfile.mkdtemp(prefix="sona-community-build-")
    try:
        for f in ("flake.nix", "flake.lock", "build.nix", "takedowns.json"):
            shutil.copy(os.path.join(source, f), work)
            os.chmod(os.path.join(work, f), 0o644)
        os.mkdir(os.path.join(work, "programs"))
        for _ in range(2):
            with open(os.path.join(work, "programs", entry["name"] + ".json"), "w") as f:
                json.dump(entry, f, indent=2)
            log("Progress: Trying to build it. This can take several minutes.")
            r = _nix(["build", "--no-link", "--print-out-paths", f"path:{work}#{entry['name']}"])
            if r.returncode == 0:
                return entry
            m = re.search(r"got:\s+(sha256-[A-Za-z0-9+/]{43}=)", r.stderr)
            fake = [k for k in ("vendorHash", "cargoHash") if entry["recipe"].get(k) == FAKE_HASH]
            if m and fake:
                entry["recipe"][fake[0]] = m.group(1)
                continue
            tail = "\n".join(r.stderr.strip().splitlines()[-12:])
            raise RuntimeError("It does not build. The end of what Nix said:\n" + tail)
        raise RuntimeError("It does not build: the hash of what it needs keeps changing.")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def make_entry(repo_url, name, about, author, ref="", log=print, build=True):
    """Everything up to the pull request: the catalog file for the program,
    checked as far as can be done here. Returns (entry, path of the file)."""
    parsed = parse_repo(repo_url)
    if not parsed:
        raise RuntimeError("That isn't the address of a GitHub repository. It looks like "
                           "https://github.com/YOUR-NAME/PROGRAM.")
    owner, repo = parsed
    name = name.strip().lower()
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,39}$", name):
        raise RuntimeError("The name must be 2 to 40 small letters, digits and dashes, "
                           "like my-program.")
    about, author = " ".join(about.split()), " ".join(author.split())
    if not about or len(about) > 150:
        raise RuntimeError("Say what it does in one line, at most 150 characters.")
    if not author or len(author) > 100:
        raise RuntimeError("Type your name as the author.")
    log(f"Progress: Looking at {owner}/{repo} on GitHub.")
    public = is_public(owner, repo)
    if public is False:
        raise RuntimeError(f"The repository {owner}/{repo} is not public, or doesn't exist. "
                           "Community programs must be in a public repository.")
    if public is None:
        raise RuntimeError("GitHub couldn't be reached. Check the internet connection and "
                           "try again.")
    log("Progress: Downloading it, to work out its commit and hash.")
    rev, nar_hash, folder = prefetch(owner, repo, ref.strip())
    spdx = find_license(folder)
    if not spdx:
        raise RuntimeError("No license was found in the repository. Add a LICENSE file with a "
                           "free license (MIT, GPL, Apache, BSD, MPL and the like), push, and "
                           "try again. Without one, nobody may share the program.")
    recipe, how = find_recipe(owner, repo, rev, folder)
    log(f"Progress: Found the license {spdx}. It is built with {how}.")
    entry = {
        "name": name, "about": about.rstrip("."), "author": author,
        "homepage": f"https://github.com/{owner}/{repo}",
        "source": {"type": "github", "owner": owner, "repo": repo, "rev": rev, "hash": nar_hash},
        "license": spdx, "recipe": recipe,
    }
    if build:
        entry = try_build(entry, log)
        log("Progress: It builds.")
    path = os.path.join(submissions_dir(), name + ".json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(entry, f, indent=2)
        f.write("\n")
    return entry, path


def gh_command():
    """gh, or gh from nixpkgs when it isn't installed."""
    global GH
    if GH is None:
        found = shutil.which("gh")
        GH = [found] if found else NIX + ["shell", "nixpkgs#gh", "-c", "gh"]
    return GH


def _gh_error(r):
    """What went wrong, from a gh that failed. gh says its error first and
    then often its whole help text: keep the error, not the end of the help."""
    text = (r.stderr or "").strip() or (r.stdout or "").strip()
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("Usage:", "USAGE", "Flags:", "FLAGS")):
            break
        if line:
            lines.append(line)
        if len(lines) == 3:
            break
    return " ".join(lines)[:300] or "it didn't work"


def _gh(args, **kw):
    return subprocess.run(gh_command() + args, capture_output=True, text=True, **kw)


def gh_signed_in():
    return _gh(["auth", "status", "--hostname", "github.com"]).returncode == 0


GH_LOGIN = ["auth", "login", "--web", "--hostname", "github.com", "--git-protocol", "https",
            "--skip-ssh-key"]


def _code_in(text):
    """GitHub's one-time code and its sign-in page, from what gh said."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    m = re.search(r"one-time code:\s*([A-Z0-9]{4}-[A-Z0-9]{4})", text)
    url = re.search(r"(https://github\.com/login/device\S*)", text)
    return (m.group(1) if m else None,
            url.group(1) if url else "https://github.com/login/device")


def gh_sign_in(terminal=False):
    """Start GitHub's sign-in with a one-time code (gh auth login --web).
    Returns (process, code, address); the process ends once the person has
    typed the code at the address and said yes, or failed. terminal: in a
    terminal window of its own (terminator), whose text is also kept in a
    file through script, so that the code can be shown in Sona Manager
    too. Without a terminal it runs here, out of sight."""
    # No questions from gh: it says the code and the address, and waits.
    env = dict(os.environ, GH_PROMPT_DISABLED="1", NO_COLOR="1")
    term = shutil.which("terminator") if terminal else None
    script = shutil.which("script")
    deadline = time.monotonic() + 60
    if term and script:
        work = tempfile.mkdtemp(prefix="sona-gh-sign-in-")
        typescript = os.path.join(work, "sign-in.txt")
        p = subprocess.Popen([term, "-u", "--title", "Sign in to GitHub", "-x", script, "-qfec",
                              shlex.join(gh_command() + GH_LOGIN), typescript],
                             env=env, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        seen = ""
        while time.monotonic() < deadline:
            try:
                with open(typescript, encoding="utf-8", errors="replace") as f:
                    seen = f.read()
            except OSError:
                pass
            code, url = _code_in(seen)
            if code or p.poll() is not None:
                break
            time.sleep(0.3)
        shutil.rmtree(work, ignore_errors=True)
        if not code:
            if p.poll() is None:
                p.terminate()
                p.wait()
            raise RuntimeError("GitHub's sign-in didn't give a code: "
                               + " ".join(seen.split())[-300:])
        return p, code, url
    p = subprocess.Popen(gh_command() + GH_LOGIN,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, env=env)
    code, url, seen = None, "https://github.com/login/device", []
    while time.monotonic() < deadline:
        line = p.stdout.readline()
        if not line:
            break
        seen.append(line.strip())
        code, url = _code_in(" ".join(seen))
        if code and "github.com/login/device" in " ".join(seen):
            break
    if not code:
        p.kill()
        p.wait()
        raise RuntimeError("GitHub's sign-in didn't give a code: " + " ".join(seen)[-300:])
    # gh waits for Enter ("Press Enter to open github.com in your browser")
    # before it opens the page and waits for the code to be typed there.
    try:
        p.stdin.write("\n")
        p.stdin.flush()
        p.stdin.close()
    except (OSError, ValueError):
        pass
    return p, code, url


def open_pull_request(entry, log=print):
    """Fork the catalog, put the one file on a branch of the fork, and open
    the pull request. Returns its address."""
    name = entry["name"]
    me = _gh(["api", "user", "--jq", ".login"]).stdout.strip()
    if not me:
        raise RuntimeError("GitHub didn't say who you are. Sign in to GitHub again.")
    owner = CATALOG_REPO.split("/")[0]
    if me.lower() == owner.lower():
        repo = CATALOG_REPO
    else:
        log("Progress: Making your own copy (fork) of Sona Community on GitHub.")
        # No --remote: with a repository named, gh adds no remote anyway, and
        # gh 2.108 (December 2026) refuses --remote together with a name.
        r = _gh(["repo", "fork", CATALOG_REPO, "--clone=false"])
        if r.returncode != 0 and "already exists" not in (r.stdout + r.stderr):
            raise RuntimeError("Couldn't make your copy of Sona Community: " + _gh_error(r))
        repo = f"{me}/{CATALOG_REPO.split('/')[1]}"
        _gh(["api", "-X", "POST", f"repos/{repo}/merge-upstream", "-f", "branch=main"])
    base = ""
    for _ in range(15):
        base = _gh(["api", f"repos/{CATALOG_REPO}/git/ref/heads/main",
                    "--jq", ".object.sha"]).stdout.strip()
        if base and _gh(["api", f"repos/{repo}/git/commits/{base}"]).returncode == 0:
            break
        time.sleep(2)
    if not base:
        raise RuntimeError("Couldn't read Sona Community on GitHub.")
    branch = f"add-{name}-{time.strftime('%Y%m%d-%H%M%S')}"
    r = _gh(["api", "-X", "POST", f"repos/{repo}/git/refs",
             "-f", f"ref=refs/heads/{branch}", "-f", f"sha={base}"])
    if r.returncode != 0:
        raise RuntimeError("Couldn't make a branch in your copy: " + r.stderr.strip()[-300:])
    path = f"programs/{name}.json"
    old = _gh(["api", f"repos/{repo}/contents/{path}?ref={branch}", "--jq", ".sha"])
    content = base64.b64encode((json.dumps(entry, indent=2) + "\n").encode()).decode()
    args = ["api", "-X", "PUT", f"repos/{repo}/contents/{path}",
            "-f", f"message={'Update' if old.returncode == 0 else 'Add'} {name}",
            "-f", f"content={content}", "-f", f"branch={branch}"]
    if old.returncode == 0 and old.stdout.strip():
        args += ["-f", f"sha={old.stdout.strip()}"]
    log("Progress: Adding the program's file.")
    r = _gh(args)
    if r.returncode != 0:
        raise RuntimeError("Couldn't add the file: " + r.stderr.strip()[-300:])
    head = branch if repo == CATALOG_REPO else f"{me}:{branch}"
    body = (f"{entry['about']}.\n\nBy {entry['author']}, from {entry['homepage']} at commit "
            f"{entry['source']['rev']}. License: {entry['license']}.\n\n"
            "Submitted from Sona Manager. The checks run by themselves; when they pass, "
            "this is merged by itself.")
    log("Progress: Opening the pull request.")
    r = _gh(["pr", "create", "--repo", CATALOG_REPO, "--base", "main", "--head", head,
             "--title", f"{'Update' if old.returncode == 0 else 'Add'} {name}: {entry['about']}",
             "--body", body])
    if r.returncode != 0:
        raise RuntimeError("Couldn't open the pull request: " + r.stderr.strip()[-300:])
    urls = re.findall(r"https://github\.com/\S+/pull/\d+", r.stdout)
    if not urls:
        raise RuntimeError("GitHub didn't give the pull request's address: " + r.stdout[-200:])
    return urls[-1]


# ---------- sona community ----------

USAGE = """sona community list               the community programs, and which you have
sona community search WORDS       find community programs
sona community install NAME       install one for your account
sona community remove NAME        remove one
sona community update [NAME]      update the ones that have an update (or one)
sona community submit REPO        add your own program, from its GitHub repository

Community programs are made by people in Sona's community. They are not
checked by the Sona team. They are installed for your account only."""


def cli(args, out=print, ask=None):
    """sona community ... (ask: a yes or no question; input() at a terminal)."""
    if ask is None:
        def ask(question):
            try:
                return input(question + " (yes or no) ").strip().lower() in ("y", "yes")
            except EOFError:
                return False
    sub = args[0] if args else "list"
    rest = args[1:]
    try:
        if sub in ("list", "search"):
            catalog = load_catalog()
            if catalog.note:
                out(catalog.note)
            have = installed()
            for name, why in taken_down(catalog, have):
                out(f"Warning: {name} was taken down from Sona Community"
                    f"{': ' + why if why else ''}. Remove it: sona community remove {name}")
            for name, t in switches(catalog, have):
                out(f"Note: {name} is now one of Sona's own programs, checked by the Sona "
                    f"team. To switch: sona add {t['id']}, then sona community remove {name}")
            if sub == "search":
                if not rest:
                    out("Say what to look for: sona community search WORDS")
                    return 2
                names = {p["name"] for p in search(catalog, rest)}
                lines = [w for n, w in rows(catalog, have) if n in names]
            else:
                lines = [w for _, w in rows(catalog, have)]
            for line in lines:
                out(line)
            if not lines:
                out("No community programs found." if sub == "search"
                    else "There are no community programs yet.")
            return 0
        if sub == "install" and len(rest) == 1:
            if not accepted():
                if not ask(FIRST_TIME):
                    out("Nothing was installed.")
                    return 1
                accept()
            out(install(load_catalog(), rest[0], out))
            return 0
        if sub in ("remove", "uninstall") and len(rest) == 1:
            out(remove(rest[0], out))
            return 0
        if sub == "update" and len(rest) <= 1:
            catalog = load_catalog()
            names = rest or updates(catalog)
            if not names:
                out("Every community program you have is up to date.")
            for n in names:
                out(update(catalog, n, out))
            return 0
        if sub == "submit" and len(rest) >= 1:
            return submit_cli(rest, out, ask)
    except RuntimeError as e:
        out(f"Error: {e}")
        return 1
    out(USAGE)
    return 2


def submit_cli(rest, out, ask):
    repo_url = rest[0]
    opts = {}
    i = 1
    while i < len(rest) - 1:
        if rest[i] in ("--name", "--about", "--author", "--ref"):
            opts[rest[i][2:]] = rest[i + 1]
            i += 2
        else:
            break

    def need(key, question, default=""):
        if key in opts:
            return opts[key]
        try:
            got = input(f"{question}{' [' + default + ']' if default else ''}: ").strip()
        except EOFError:
            got = ""
        return got or default
    parsed = parse_repo(repo_url)
    guess = parsed[1].lower().replace("_", "-").replace(".", "-") if parsed else ""
    name = need("name", "The program's name, in small letters and dashes", guess)
    about = need("about", "What it does, in one line")
    author = need("author", "Your name, as the author")
    ref = need("ref", "A branch or tag (leave empty for the newest commit)")
    entry, path = make_entry(repo_url, name, about, author, ref, out)
    out(f"The program's file is ready: {path}")
    if not gh_signed_in():
        out("To open the pull request, sign in to GitHub first: gh auth login --web. Then run "
            "this again.")
        return 1
    if not ask(f"Open a pull request on Sona Community to add {name}?"):
        out("No pull request was opened. The file stays in " + path)
        return 1
    url = open_pull_request(entry, out)
    out(f"The pull request is open: {url}")
    out("The checks run by themselves. When they pass, it is merged by itself.")
    return 0

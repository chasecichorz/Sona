#!/usr/bin/env python3
"""tools/newest-programs.py: makes the list of programs that people get in
their newest version when they add them (newest-programs.json).

    newest-programs.py run [--report DIR] [--release COMMIT] [--hours N]
        Bring the list up to date, here in this checkout. Commits nothing.
    newest-programs.py why NAME ...
        Whether these are on the list, and if not, why.

GitHub runs it every day, after the rest of the version refresh
(.github/workflows/refresh-versions.yml). It can be run by hand in a checkout
too; "git diff" then shows what moved.

Sona stands on NixOS's stable branch, which gets few new versions of
programs. newest-programs.nix says why the programs that people add come
from NixOS's newest branch instead, and what that costs. This says which.

A program is on the list when
  - it is newer in the newest branch than in Sona's own NixOS;
  - NixOS's store has it ready-built. What is in there was built and tested
    by NixOS. A computer never has to build one of these itself;
  - it is a program: it has a menu entry or a command of its own;
  - Sona itself is not made of it, and Sona does not change it: what every
    Sona computer has comes with Sona, in the version Sona was tried with;
  - other programs don't load parts of it into themselves (PLUGINS). A sound
    plugin made for a newer system does not load into a program made for an
    older one;
  - it is not in NOT, where a person wrote why; and NixOS does not warn of it.
Of the programs that Sona Manager recommends (sona-tools/popular.json), each
new version is also started here (program-starts.nix), and the ones that
NixOS's store may not have, such as Discord, are built first. One that Sona
changes so that it can be read (readable-programs.nix) counts as those.

Nothing on the list goes back to an older version. When a program is not
ready in a new release of NixOS, or does not start, it stays with the release
it had, while the others move on. It leaves the list when Sona's own NixOS
has caught up with it; when it should not be on the list any more, by the
rules above; or after KEEP days, as nothing in an old release gets security
fixes any more.

--report writes for the workflow: changed (yes or no), body.md (the pull
request), held.md (the recommended programs that could not move, and why).
--release takes that commit of nixpkgs in place of the newest.
--hours: after that many hours, no program is built or started any more.
"""

import argparse
import concurrent.futures
import fnmatch
import importlib.util
import json
import os
import re
import sys
import tempfile
import time

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("refresh", os.path.join(here, "refresh-programs.py"))
refresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresh)
Trouble, read_json, write_json, write_text = (
    refresh.Trouble, refresh.read_json, refresh.write_json, refresh.write_text)

LIST = "newest-programs.json"
POPULAR = "sona-tools/popular.json"
QUESTIONS = "tools/newest-programs.nix"
BRANCH = "nixos-unstable"
STORE = "https://cache.nixos.org"
# How many days a program may stay with a release while the others move on.
KEEP = 90

# Programs that keep to Sona's own NixOS (names, or the first part of them and
# a star), and why.
NOT = {
    "virtualbox*": "it works only with the kernel modules of the same version, which come with NixOS",
}
# Folders in a program that other programs look into, and load what is there
# into themselves.
PLUGINS = [
    # Sound, video, pictures.
    "lib/lv2", "lib/vst", "lib/vst3", "lib/lxvst", "lib/clap", "lib/ladspa", "lib/dssi",
    "lib/frei0r-1", "lib/gstreamer-1.0", "lib/alsa-lib", "lib/gdk-pixbuf-2.0",
    # Graphics.
    "lib/dri", "lib/gbm", "lib/vdpau", "lib/xorg", "share/vulkan", "share/glvnd",
    # The look of windows, and what is typed into them.
    "lib/gio/modules", "lib/gtk-2.0", "lib/gtk-3.0", "lib/gtk-4.0", "lib/fcitx5",
    *(f"lib/qt-{qt}/plugins/{kind}" for qt in ("5", "6") for kind in (
        "platforms", "platformthemes", "platforminputcontexts", "styles", "iconengines",
        "imageformats", "multimedia", "texttospeech")),
    # Logging in, printing, speech.
    "lib/security", "lib/cups", "lib/speech-dispatcher", "lib/speech-dispatcher-modules",
]
# What is at the end of a package's name when it is a program with something
# around it: caja-with-extensions is Caja.
AROUND = re.compile(r"-(with-[a-z]+|wrapped|wrapper|unwrapped)$")


# ----- the outside world (the test puts stand-ins here) -----

def newest_commit():
    commit = refresh.ls_remote("NixOS/nixpkgs").get("refs/heads/" + BRANCH)
    if not commit:
        raise Trouble(f"github.com/NixOS/nixpkgs has no branch {BRANCH}")
    return commit


def files_of(commit):
    """One commit of nixpkgs: its fingerprint, its folder, its time."""
    return refresh.fetch("NixOS/nixpkgs", commit)


def own_commit():
    """The commit of Sona's own NixOS."""
    lock = read_json(refresh.LOCK)
    return lock["nodes"][lock["nodes"][lock["root"]]["inputs"]["nixpkgs"]]["locked"]["rev"]


def ask(nixpkgs, what, **args):
    """An answer of tools/newest-programs.nix about a branch of NixOS."""
    said = refresh.command(["nix-instantiate", "--eval", "--strict", "--json", QUESTIONS, "-A", what,
                            "--argstr", "nixpkgs", nixpkgs,
                            *(x for name, value in args.items() for x in ("--argstr", name, value))], timeout=1800)
    try:
        return json.loads(said.out)
    except ValueError:
        raise Trouble(f"NixOS's list of programs could not be read:\n{refresh.reason(said.log)}") from None


def of_sona(what, apply="x: x"):
    """What refresh.nix says about the programs that people add."""
    said = refresh.nix(["eval", "--json", f".#lib.refresh.added.{what}", "--apply", apply], timeout=1800)
    try:
        return json.loads(said.out)
    except ValueError:
        raise Trouble("Sona could not be worked out:\n" + refresh.reason(said.log)) from None


def contents(paths):
    """What is in these store paths, by NixOS's store: {path: tree}, or None
    for one that is not there. Only the lists of files are downloaded."""
    found = {}
    # The store packs its lists in more than one way; NixOS's curl knows all.
    said = refresh.nix(["build", "--no-link", "--print-out-paths", "--inputs-from", ".", "nixpkgs#curl.bin"])
    curl = said.out.strip() + "/bin/curl" if said.ok else "curl"
    with tempfile.TemporaryDirectory(prefix="newest-") as folder:
        names = {path: path.split("/")[3][:32] for path in paths}
        lines = [f'url = "{STORE}/{name}.ls"\noutput = "{folder}/{name}"\n' for name in sorted(set(names.values()))]
        write_text(folder + "/config", "".join(lines))
        # Twice: one that is not there and one that got no answer look alike.
        for _ in range(2):
            refresh.command([curl, "-sS", "--fail", "--compressed", "--parallel", "--parallel-max", "40",
                             "--retry", "3", "--max-time", "600", "--config", folder + "/config"], timeout=1800)
            missing = [line for line, name in zip(lines, sorted(set(names.values())))
                       if not os.path.exists(f"{folder}/{name}")]
            if not missing:
                break
            if len(missing) > len(lines) / 2:
                raise Trouble(f"{STORE} gives no answers")
            write_text(folder + "/config", "".join(missing))
        for path, name in names.items():
            try:
                found[path] = read_json(f"{folder}/{name}")["root"]
            except (OSError, ValueError, KeyError):
                found[path] = None
    return found


def write_recipes(nixpkgs, names):
    """Have Nix write down how these are made. facts() only asks, and leaves
    no recipe behind for to_build and build."""
    with tempfile.TemporaryDirectory(prefix="newest-") as folder:
        write_json(folder + "/names", list(names))
        said = refresh.command(["nix-instantiate", QUESTIONS, "-A", "programs", "--argstr", "nixpkgs", nixpkgs,
                                "--argstr", "file", folder + "/names"], timeout=1800)
    if not said.ok:
        raise Trouble("The recipes of programs could not be written:\n" + refresh.reason(said.log))


def to_build(drv):
    """How many parts a computer would have to build for this one, when what
    NixOS's store has is downloaded. (In an empty store, so that what this
    computer has by chance does not count.) Its recipe must be there."""
    with tempfile.TemporaryDirectory(prefix="newest-") as folder:
        store = f"local?root={folder}"
        said = refresh.nix(["copy", "--derivation", "--no-check-sigs", "--to", store, drv], timeout=300)
        if said.ok:
            said = refresh.nix(["build", "--dry-run", "--store", store, drv + "^*"], timeout=300)
        refresh.command(["chmod", "-R", "u+w", folder])
    # Nix also ends well when it has no recipe for it.
    if not said.ok or "don't know how to build" in said.log:
        raise Trouble(refresh.last_words(said.log))
    m = re.search(r"these (\d+) derivations will be built|(this derivation) will be built", said.log)
    return 0 if m is None else 1 if m[2] else int(m[1])


def build(drvs, until):
    """Build these, as far as it goes before that time. The Said of refresh.command."""
    return refresh.nix(["build", "--no-link", "--print-build-logs", "--keep-going", *(d + "^*" for d in drvs)],
                       timeout=max(60, min(3 * 3600, int(until - time.time()))))


def is_built(drv):
    """Whether this one was built here already."""
    return refresh.nix(["path-info", drv + "^*"]).ok


# ----- the list -----

def kept_back(name):
    """Why a person keeps this one back (NOT), or None."""
    return next((why for names, why in NOT.items() if fnmatch.fnmatch(name, names)), None)


def entries(data):
    """{name: (version, commit)} of a list."""
    return {name: (version, commit) for commit, release in data["releases"].items()
            for name, version in release["programs"].items()}


def as_list(found, releases):
    """The list for {name: (version, commit)}; releases: {commit: (its
    fingerprint, its day)}. The newest release first."""
    used = sorted({commit for _, commit in found.values()}, key=lambda c: (releases[c][1], c), reverse=True)
    return {
        "about": "Made by tools/newest-programs.py every day. newest-programs.nix says what it is for.",
        "releases": {commit: {
            "of": releases[commit][1],
            "narHash": releases[commit][0],
            "programs": {name: version for name, (version, c) in sorted(found.items()) if c == commit},
        } for commit in used},
    }


def newer(nixpkgs, a, b):
    """The names whose version in b is newer than in a, as Nix sees it."""
    with tempfile.TemporaryDirectory(prefix="newest-") as folder:
        write_json(folder + "/a", a)
        write_json(folder + "/b", b)
        return set(ask(nixpkgs, "newer", here=folder + "/a", there=folder + "/b"))


def facts(nixpkgs, names, what="facts", at_once=750):
    """What Nix knows about programs, some hundred at a time: a whole branch
    at once would need more memory than GitHub's computers have."""
    names, found = sorted(names), {}
    with tempfile.TemporaryDirectory(prefix="newest-") as folder, concurrent.futures.ThreadPoolExecutor(3) as pool:
        asked = []
        for i in range(0, len(names), at_once):
            write_json(f"{folder}/{i}", names[i:i + at_once])
            asked.append(pool.submit(ask, nixpkgs, what, file=f"{folder}/{i}"))
        for answer in asked:
            found.update(answer.result())
    return found


def has(tree, path):
    for part in path.split("/"):
        tree = (tree.get("entries") or {}).get(part)
        if tree is None:
            return None
    return tree


def loaded_by_others(trees):
    """The folder in a program that others load parts of it from, or None."""
    return next((folder for folder in PLUGINS for tree in trees if tree and has(tree, folder)), None)


def not_ready(fact, trees):
    """Why a program can't be had, by what NixOS's store has of it, or None."""
    if any(tree is None for tree in trees):
        return "NixOS's store does not have it ready-built"
    menu = any(name.endswith(".desktop") for tree in trees
               for name in (has(tree, "share/applications") or {}).get("entries") or {})
    if not menu and not (fact["command"] and any(has(tree, "bin") for tree in trees)):
        return "it has no menu entry, and no command of its own"
    return None


class Newest:
    """What the newest release has for people: offers ({name: version}), and
    why it has not ({name: reason}). Those in barred are not for the list in
    any version, so an earlier one does not stay on it either."""

    def __init__(self, own, release):
        """own, release: the folders of Sona's own NixOS and of the newest."""
        self.folder = release
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            here_, there, sona = (pool.submit(ask, own, "versions"), pool.submit(ask, release, "versions"),
                                  pool.submit(of_sona, "mine"))
            self.here, self.there, self.mine = here_.result(), there.result(), sona.result()
        self.parts = {AROUND.sub("", name) for name in self.mine["parts"]}
        self.popular = [row[1] for row in read_json(POPULAR) if row[1] in self.here]
        self.newer = newer(own, self.here, self.there)
        self.facts = facts(release, self.newer)
        unsafe = facts(release, self.newer.difference(self.facts), "unsafe")
        self.offers, self.why, self.barred = {}, {}, set()
        look = []
        for name in sorted(self.newer):
            fact = self.facts.get(name)
            if reason := self.of_sona_itself(name, fact):
                self.bar(name, reason)
            elif name in unsafe:
                self.bar(name, "NixOS warns of it: it has a known hole")
            elif fact is None:
                self.drop(name, "NixOS does not install it")
            elif fact["free"] and name not in self.mine["readable"]:
                look.append(name)
            elif name in self.popular:
                self.offers[name] = self.there[name]
            else:
                self.bar(name, "NixOS's store may not have it, and Sona Manager does not recommend it, so "
                               "nobody would see whether it still can be built")
        inside = contents([path for name in look for path in self.facts[name]["outputs"]])
        for name in look:
            trees = [inside[path] for path in self.facts[name]["outputs"]]
            loaded, reason = loaded_by_others(trees), not_ready(self.facts[name], trees)
            if loaded:
                self.bar(name, f"other programs load parts of it into themselves ({loaded})")
            elif reason:
                self.drop(name, reason)
            else:
                self.offers[name] = self.there[name]

    def of_sona_itself(self, name, fact=None):
        """Why this one keeps to Sona's own NixOS, whatever its version, or None."""
        if kept_back(name):
            return kept_back(name)
        if name.split(".")[0] in self.mine["changed"]:
            return "Sona has its own way of making it"
        if self.parts & {AROUND.sub("", n) for n in (name.split(".")[-1], fact["name"] if fact else "")}:
            return "Sona itself has it, and it comes with Sona"
        return None

    def drop(self, name, why):
        self.offers.pop(name, None)
        self.why[name] = why

    def bar(self, name, why):
        self.drop(name, why)
        self.barred.add(name)


def merged(old, offers, here, commit, gone_back, still_newer, too_old, barred=()):
    """The new list, {name: (version, commit)}, and what stays behind.
    old: the list as it is; offers: what the newest release has; gone_back:
    names whose version on the old list is newer than the newest release's;
    still_newer: names whose version on the old list is newer than in Sona's
    own NixOS; too_old: releases that nothing may stay with any longer;
    barred: names that are not for the list any more."""
    found, kept = {}, []
    for name in {*old, *offers}:
        may_stay = (name in old and name in here and name in still_newer and name not in barred
                    and old[name][1] not in too_old)
        if name in offers and not (name in gone_back and may_stay):
            found[name] = (offers[name], commit)
        elif may_stay:
            found[name] = old[name]
            kept.append(name)
    return found, sorted(kept)


# ----- whether they start -----

def prove(newest, old, own, old_folder, until):
    """The recommended programs that would move: each is built, and started.
    What does not work, or not before that time, is taken out of
    newest.offers. Returns notes for the report."""
    def tried(drv):
        said = build([drv], until) if time.time() < until else None
        if said is None or not said.ok and time.time() >= until:
            raise Trouble(refresh.NO_TIME)
        return said
    notes = {}
    todo = []
    for name in newest.popular:
        if name not in newest.offers:
            continue
        # The same as on the list, down to every part of it, was proven then.
        if name in old:
            try:
                before = facts(old_folder(old[name][1]), [name]).get(name)
            except Trouble:
                before = None
            if before and before["drv"] == newest.facts[name]["drv"]:
                continue
        todo.append(name)
    if not todo:
        return notes
    mine = facts(own, todo)
    write_recipes(newest.folder, todo)
    write_recipes(own, mine)
    for name in list(todo):
        fact = newest.facts[name]
        try:
            parts, usual = to_build(fact["drv"]), to_build(mine[name]["drv"]) if name in mine else 0
        except Trouble as e:
            newest.drop(name, f"what has to be built for it could not be seen: {e}")
            todo.remove(name)
            continue
        # One that is built here has a few steps of its own: the download,
        # and putting it in its place.
        if parts > max(usual, 0 if fact["free"] and usual == 0 else 3):
            newest.drop(name, f"a computer would have to build {parts} parts of it itself")
            todo.remove(name)
    if not todo:
        return notes
    drvs = of_sona("starts", "f: builtins.mapAttrs (_: d: d.drvPath) (builtins.listToAttrs (map (name: "
                   "{ inherit name; value = f name; }) [ " + " ".join(json.dumps(n) for n in todo) + " ]))")
    print(f"Starting {', '.join(todo)}.", flush=True)
    said = build(drvs.values(), until)
    for name in todo:
        if said.ok or is_built(drvs[name]):
            continue
        try:
            # Nothing is judged by one failure: once more, alone.
            again = tried(drvs[name])
            if again.ok:
                continue
            # Some don't start here at all: they want a graphics card, say.
            # That says nothing about the new version.
            if tried(of_sona("startsNow", f"f: (f {json.dumps(name)}).drvPath")).ok:
                newest.drop(name, "it does not start:\n\n```\n" + refresh.reason(again.log, 15) + "\n```")
                continue
            built = tried(newest.facts[name]["drv"])
            if built.ok:
                notes[name] = "It can't be started in this test, in any version, so only that it is there was looked at."
            else:
                newest.drop(name, "it can't be built:\n\n```\n" + refresh.reason(built.log, 15) + "\n```")
        except Trouble as e:
            newest.drop(name, str(e))
    return notes


def check_ready(found, commit, newest):
    """That a Sona computer really gets what was looked at: Sona's own way to
    these programs (newest-programs.nix) must end at the same store paths."""
    names = sorted(name for name, (_, c) in found.items() if c == commit)
    for i in range(0, len(names), 750):
        part = names[i:i + 750]
        got = of_sona("paths", "f: f [ " + " ".join(json.dumps(n) for n in part) + " ]")
        for name in part:
            if got.get(name) != newest.facts[name]["outputs"]:
                raise Trouble(f"A Sona computer would get another {name} ({got.get(name)}) than the one that is "
                              f"ready-built ({newest.facts[name]['outputs']}).")


# ----- the report -----

def report(folder, old, found, kept, newest, notes, release):
    os.makedirs(folder, exist_ok=True)
    moved = {n: (old[n][0] if n in old else newest.here[n], v) for n, (v, c) in found.items()
             if n not in old or old[n][0] != v}
    popular = [n for n in newest.popular if n in moved]
    left = sorted(n for n in old if n not in found)
    lines = [f"{len(found)} programs are newer in NixOS's newest branch than in Sona's own NixOS. Whoever adds one "
             "with Sona Manager gets the newest version, and so does everybody who has it, with the next update of "
             "Sona.", "", f"The release: {release}.", ""]
    if popular:
        lines += ["Recommended in Sona Manager, and started before this:", "",
                  *(f"- {n}: {moved[n][0]} → {moved[n][1]}" + (f". {notes[n]}" if n in notes else "")
                    for n in popular), ""]
    others = sorted(set(moved) - set(popular))
    if others:
        lines += [f"{len(others)} others with a new version: " + ", ".join(others[:300])
                  + (" and more" if len(others) > 300 else "") + ".", ""]
    if kept:
        lines += ["Not ready in this release, so they stay with an earlier one: " + ", ".join(kept[:100]) + ".", ""]
    caught_up = [n for n in left if n not in newest.barred]
    if caught_up:
        lines += ["No longer on the list, as Sona's own NixOS has caught up with them: "
                  + ", ".join(caught_up[:100]) + ".", ""]
    if set(left) - set(caught_up):
        lines += ["No longer for the list:", "",
                  *(f"- {n}: {newest.why[n]}" for n in left if n in newest.barred), ""]
    write_text(folder + "/body.md", "\n".join(lines) + "\n")
    # Those that come with Sona are no trouble; neither are the ones that a
    # person keeps back.
    held = [n for n in newest.popular if n in newest.why and not kept_back(n)
            and not newest.why[n].startswith("Sona ")]
    write_text(folder + "/held.md", "" if not held else "\n".join(
        ["Sona Manager recommends these programs, and NixOS's newest branch has a newer version of each. Who adds "
         "one gets the older version all the same:", ""]
        + [f"**{n}** ({(old.get(n) or [newest.here[n]])[0]} → {newest.there[n]}): {newest.why[n]}\n" for n in held]))


def run(options):
    until = time.time() + options.hours * 3600
    old = entries(read_json(LIST))
    releases = {commit: (r["narHash"], r["of"]) for commit, r in read_json(LIST)["releases"].items()}
    commit = options.release or newest_commit()
    fingerprint, folder, when = files_of(commit)
    releases[commit] = (fingerprint, refresh.day(when))
    folders = {commit: folder}

    def old_folder(c):
        if c not in folders:
            folders[c] = files_of(c)[1]
        return folders[c]
    _, own, _ = files_of(own_commit())
    newest = Newest(own, folder)
    print(f"{len(newest.newer)} programs are newer in NixOS {commit[:7]} of {releases[commit][1]}; "
          f"{len(newest.offers)} of them are for people, and ready.", flush=True)

    for name in old:
        if reason := newest.of_sona_itself(name):
            newest.bar(name, reason)
    too_old = {c for c, (_, of) in releases.items() if of < refresh.day(when - KEEP * 86400)}

    def put_together():
        versions = {name: version for name, (version, _) in old.items()}
        found, kept = merged(old, newest.offers, newest.here, commit, newer(own, newest.offers, versions),
                             newer(own, newest.here, versions), too_old, newest.barred)
        write_json(LIST, as_list(found, releases))
        return found, kept
    before = refresh.read_text(LIST)
    try:
        found, kept = put_together()
        notes = prove(newest, old, own, old_folder, until)
        found, kept = put_together()
        check_ready(found, commit, newest)
    except BaseException:
        write_text(LIST, before)
        raise
    # A release in which no version is another one is not worth a download.
    if {n: v for n, (v, _) in found.items()} == {n: v for n, (v, _) in old.items()}:
        write_text(LIST, before)
    changed = refresh.read_text(LIST) != before
    if options.report:
        report(options.report, old, found, kept, newest, notes, f"NixOS {commit[:7]} of {releases[commit][1]}")
        write_text(options.report + "/changed", "yes\n" if changed else "no\n")
    print(f"The list has {len(found)} programs" + (", " + str(len(kept)) + " of an earlier release" if kept else "")
          + (". Nothing changed." if not changed else "."))
    return 0


def why(options):
    commit = options.release or newest_commit()
    newest = Newest(files_of(own_commit())[1], files_of(commit)[1])
    listed = entries(read_json(LIST))
    for name in options.names:
        if name not in newest.here:
            print(f"{name}: Sona's own NixOS has no such program.")
            continue
        has_ = f"Sona's own NixOS has {newest.here[name]}, the newest {newest.there.get(name, 'none')}. "
        if name in listed:
            print(f"{name}: on the list, in version {listed[name][0]}. {has_}")
        elif name in newest.offers:
            print(f"{name}: not on the list yet, but it fits. {has_}")
        else:
            print(f"{name}: not on the list. {has_}" + (newest.why.get(name, "") and newest.why[name] + "."))
    return 0


def main():
    parser = argparse.ArgumentParser(description="The programs that people get in their newest version.")
    sub = parser.add_subparsers(dest="what", required=True)
    one = sub.add_parser("run")
    one.add_argument("--report")
    one.add_argument("--release")
    one.add_argument("--hours", type=float, default=3)
    two = sub.add_parser("why")
    two.add_argument("names", nargs="+")
    two.add_argument("--release")
    options = parser.parse_args()
    os.chdir(os.path.dirname(here))
    try:
        return run(options) if options.what == "run" else why(options)
    except Trouble as e:
        sys.exit(f"newest-programs: {e}")


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""tools/app-pins.py: the list of app versions that Sona computers take
every day, without waiting for the weekly release (app-pins.nix,
"sona update apps" in sona-tools/sona).

    app-pins.py make DIR NAMES_JSON
        The list, from the Sona checkout in DIR (its flake.lock and
        team-software/catalog.json, and its git commit), for the app inputs
        named in NAMES_JSON (a JSON list, from: nix eval --json
        .#lib.appInputNames). Written to standard output.
    app-pins.py same OLD NEW
        Exit 0 if two lists name the same app versions (the commit they
        were made from does not count), 1 if not. A missing OLD is not
        the same.
    app-pins.py moved OLD NEW
        The apps that have another version in NEW, one on a line. (All of
        them if there is no OLD.)
    app-pins.py keep OLD NEW SINCE [NAME ...]
        NEW, but with each NAME as in OLD, or left out if it isn't there:
        the new versions of these don't work with the weekly Sona. One from
        OLD is marked as kept ("held"), with the time of the list it came
        from ("from"), so that a computer whose Sona is newer than that
        passes over it. It is left out if that time is not later than
        SINCE, the time of the weekly Sona's commit: that Sona has it, or a
        newer one, already.
    app-pins.py into DIR LIST SINCE
        Writes the programs' versions of LIST into the Sona checkout in DIR
        (its program-versions.json, and the files of the programs that have
        one of their own), and the names of those that this changed to
        standard output. So that checkout's own tests try these versions.
        SINCE is the time of its commit: what LIST says from before that, a
        computer with that Sona passes over, and so does this.

The list (app-pins.json on the app-pins branch):
    { "version": 1,
      "from": { "rev": COMMIT, "lastModified": ITS TIME },
      "inputs": { NAME: { "owner", "repo", "rev", "narHash", "lastModified" } },
      "catalog": { ID: { "repo", "rev", "hash", "version" } },
      "programs": { NAME: { "rev", "set" } } }
(app-pins.nix tells what a computer accepts of it.)
Only GitHub inputs, and only catalog entries with a repo, rev and hash (the
others are built by a recipe of their own in team-software/). "programs" are
the ones with a recipe in Sona (program-versions.nix), but not those of the
core ("part": "core"): "set" is what the recipe reads, and "rev" tells two
versions apart. A Sona from before December 25, 2026 passes over them.
.github/workflows/app-pins.yml makes the list (tools/publish-app-pins.sh),
only after main passed Sona's checks and each app that has a new version was
built with the weekly Sona. So a computer only ever moves an app to a
version that passed both.
"""

import json
import os
import subprocess
import sys

KINDS = ("inputs", "catalog", "programs")
# What a recipe reads of its entry in program-versions.json. The rest of the
# entry says where newer versions come from. (checks/app-updates-test.py
# looks whether a recipe reads anything else.)
READ = ("version", "build", "rev", "hash", "vendorHash")
# The programs whose version is in a file of their own (NAME.json).
ALONE = ("claude-code", "open-world")


def programs(top):
    """What the recipes in program-versions.nix read, without the core's."""
    listed = load(os.path.join(top, "program-versions.json")) or {}
    sets = {name: {k: e[k] for k in READ if k in e}
            for name, e in listed.items() if e.get("part") != "core"}
    for name in ALONE:
        alone = load(os.path.join(top, name + ".json"))
        if alone:
            sets[name] = alone
    return {name: {"rev": s.get("rev") or "-".join(s[k] for k in ("version", "build") if k in s), "set": s}
            for name, s in sorted(sets.items())}


def make(top, names):
    with open(os.path.join(top, "flake.lock")) as f:
        lock = json.load(f)
    catalog = load(os.path.join(top, "team-software", "catalog.json")) or {}
    out = subprocess.run(["git", "-C", top, "log", "-1", "--format=%H %ct"],
                         capture_output=True, text=True, check=True).stdout.split()
    nodes = lock["nodes"]
    root = nodes[lock["root"]]["inputs"]
    pins = {"version": 1, "from": {"rev": out[0], "lastModified": int(out[1])},
            "inputs": {}, "catalog": {}, "programs": programs(top)}
    for name in sorted(names):
        key = root.get(name)
        locked = nodes.get(key, {}).get("locked", {}) if isinstance(key, str) else {}
        if locked.get("type") != "github":
            continue
        pins["inputs"][name] = {k: locked[k] for k in
                                ("owner", "repo", "rev", "narHash", "lastModified")}
    for app_id, entry in sorted(catalog.items()):
        if not all(entry.get(k) for k in ("repo", "rev", "hash")):
            continue
        pins["catalog"][app_id] = {k: entry.get(k, "") for k in ("repo", "rev", "hash", "version")}
    return pins


def versions(pins):
    return {kind: {k: v.get("rev") for k, v in (pins.get(kind) or {}).items()}
            for kind in KINDS}


def moved(old, new):
    """The apps with another version in new than in old, or not in old."""
    was, now = versions(old or {}), versions(new)
    return [name for kind in KINDS for name in sorted(now[kind])
            if was[kind].get(name) != now[kind][name]]


def keep(old, new, since, names):
    """new, with these apps as they are in old (the top of this file)."""
    old = old or {}
    out = json.loads(json.dumps(new))
    for kind in KINDS:
        for name in names:
            if out[kind].pop(name, None) is None:
                continue
            pin = (old.get(kind) or {}).get(name)
            when = pin and pin.get("from", (old.get("from") or {}).get("lastModified"))
            if pin and isinstance(when, int) and when > since:
                out[kind][name] = dict(pin, held=True, **{"from": when})
    return out


def into(top, pins, since):
    """Writes the programs' versions into the checkout: those it changed. Of
    the list only what counts on a computer whose Sona is from `since`
    (app-pins.nix)."""
    listed = os.path.join(top, "program-versions.json")
    versions, changed = load(listed) or {}, []
    when = (pins.get("from") or {}).get("lastModified") or 0
    for name, pin in sorted((pins.get("programs") or {}).items()):
        if when <= since or pin.get("from", 0 if pin.get("held") else when) <= since:
            continue
        file = os.path.join(top, name + ".json") if name in ALONE else listed
        was = load(file) if name in ALONE else versions.get(name)
        if was is None:
            continue
        # (Of its entry in program-versions.json, only what that has too.)
        new = pin["set"] if name in ALONE else {**was, **{k: v for k, v in pin["set"].items() if k in was}}
        if new == was:
            continue
        changed.append(name)
        if name not in ALONE:
            versions[name] = new
        with open(file, "w") as f:
            json.dump(new if name in ALONE else versions, f, indent=2)
            f.write("\n")
    return changed


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv):
    if len(argv) == 3 and argv[0] == "make":
        with open(argv[2]) as f:
            names = json.load(f)
        print(json.dumps(make(argv[1], names), indent=2, sort_keys=True))
        return 0
    if len(argv) == 3 and argv[0] == "same":
        old, new = load(argv[1]), load(argv[2])
        return 0 if old is not None and new is not None and versions(old) == versions(new) else 1
    if len(argv) == 3 and argv[0] == "moved":
        for name in moved(load(argv[1]), load(argv[2])):
            print(name)
        return 0
    if len(argv) >= 4 and argv[0] == "keep":
        print(json.dumps(keep(load(argv[1]), load(argv[2]), int(argv[3]), argv[4:]),
                         indent=2, sort_keys=True))
        return 0
    if len(argv) == 4 and argv[0] == "into":
        for name in into(argv[1], load(argv[2]) or {}, int(argv[3])):
            print(name)
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

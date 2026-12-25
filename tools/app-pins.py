#!/usr/bin/env python3
"""tools/app-pins.py: the list of app versions that Sona computers take
every day, without waiting for the weekly release (app-pins.nix,
"sona update apps" in sona-tools/sona).

    app-pins.py make DIR NAMES_JSON [--drop NAME ...]
        The list, from the Sona checkout in DIR (its flake.lock and
        team-software/catalog.json, and its git commit), for the app inputs
        named in NAMES_JSON (a JSON list, from: nix eval --json
        .#lib.appInputNames). --drop leaves an app out of it (one that does
        not work with the weekly version yet). Written to standard output.
    app-pins.py same OLD NEW
        Exit 0 if two lists name the same app versions (the commit they
        were made from does not count), 1 if not. A missing OLD is not
        the same.
    app-pins.py only OLD NEW NAME
        NEW with only NAME taken from it, and every other app as in OLD
        (or left out): for trying one app at a time.

The list (app-pins.json on the app-pins branch):
    { "version": 1,
      "from": { "rev": COMMIT, "lastModified": ITS TIME },
      "inputs": { NAME: { "owner", "repo", "rev", "narHash", "lastModified" } },
      "catalog": { ID: { "repo", "rev", "hash", "version" } },
      "programs": { NAME: { "rev", "set" } } }
Only GitHub inputs, and only catalog entries with a repo, rev and hash (the
others are built by a recipe of their own in team-software/). "programs" are
the ones with a recipe in Sona (program-versions.nix), but not those of the
core ("part": "core"): "set" is what the recipe reads, and "rev" tells two
versions apart. A Sona from before December 25, 2026 passes over them. The
list is made by
.github/workflows/app-pins.yml (tools/publish-app-pins.sh) only after main
passed Sona's checks, so a computer only ever moves an app to a version
that passed them.
"""

import json
import os
import subprocess
import sys

KINDS = ("inputs", "catalog", "programs")
# What a recipe reads of its entry in program-versions.json. The rest of the
# entry says where newer versions come from.
READ = ("version", "build", "rev", "hash", "vendorHash")


def programs(top):
    """What the recipes in program-versions.nix read, without the core's."""
    listed = load(os.path.join(top, "program-versions.json")) or {}
    sets = {name: {k: e[k] for k in READ if k in e}
            for name, e in listed.items() if e.get("part") != "core"}
    for name in ("claude-code", "open-world"):
        alone = load(os.path.join(top, name + ".json"))
        if alone:
            sets[name] = alone
    return {name: {"rev": s.get("rev") or s["version"], "set": s} for name, s in sorted(sets.items())}


def make(top, names, drop=()):
    with open(os.path.join(top, "flake.lock")) as f:
        lock = json.load(f)
    catalog = load(os.path.join(top, "team-software", "catalog.json")) or {}
    out = subprocess.run(["git", "-C", top, "log", "-1", "--format=%H %ct"],
                         capture_output=True, text=True, check=True).stdout.split()
    nodes = lock["nodes"]
    root = nodes[lock["root"]]["inputs"]
    pins = {"version": 1, "from": {"rev": out[0], "lastModified": int(out[1])},
            "inputs": {}, "catalog": {},
            "programs": {n: p for n, p in programs(top).items() if n not in drop}}
    for name in sorted(names):
        key = root.get(name)
        locked = nodes.get(key, {}).get("locked", {}) if isinstance(key, str) else {}
        if name in drop or locked.get("type") != "github":
            continue
        pins["inputs"][name] = {k: locked[k] for k in
                                ("owner", "repo", "rev", "narHash", "lastModified")}
    for app_id, entry in sorted(catalog.items()):
        if app_id in drop or not all(entry.get(k) for k in ("repo", "rev", "hash")):
            continue
        pins["catalog"][app_id] = {k: entry.get(k, "") for k in ("repo", "rev", "hash", "version")}
    return pins


def versions(pins):
    return {kind: {k: v.get("rev") for k, v in (pins.get(kind) or {}).items()}
            for kind in KINDS}


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv):
    if len(argv) >= 3 and argv[0] == "make":
        drop = argv[argv.index("--drop") + 1:] if "--drop" in argv else []
        with open(argv[2]) as f:
            names = json.load(f)
        print(json.dumps(make(argv[1], names, drop), indent=2, sort_keys=True))
        return 0
    if len(argv) == 3 and argv[0] == "same":
        old, new = load(argv[1]), load(argv[2])
        return 0 if old is not None and new is not None and versions(old) == versions(new) else 1
    if len(argv) == 4 and argv[0] == "only":
        old, new, name = load(argv[1]) or {}, load(argv[2]), argv[3]
        one = {"version": 1, "from": new["from"], **{kind: {} for kind in KINDS}}
        for kind in KINDS:
            for key, pin in (old.get(kind) or {}).items():
                one[kind][key] = pin
            if name in new.get(kind, {}):
                one[kind][name] = new[kind][name]
        print(json.dumps(one, indent=2, sort_keys=True))
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

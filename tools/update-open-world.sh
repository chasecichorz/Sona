#!/usr/bin/env bash
# update-open-world.sh: points open-world.json at the newest Open World on
# GitHub (sona-groop/open-world, main), with the version from the game's own
# default.nix and the fingerprints of its downloads (open-world.nix): the
# code, and each piece of the sounds.
#
#   tools/update-open-world.sh          update open-world.json if there is a newer version
#   tools/update-open-world.sh REV      use that commit instead of the newest
#   tools/update-open-world.sh --all    the version stays, and every fingerprint is worked out
#                                       again (after a change of soundPieces in open-world.nix)
#
# Git's own lists of the two versions say which sounds are new, without
# downloading any. Only the pieces they are in get a new fingerprint. The
# others keep theirs, and so their store path: Sona computers download
# nothing new for them. Exit 0 with nothing changed when already up to date.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=https://github.com/sona-groop/open-world.git
field() { python3 -c 'import json, sys; print(json.load(open("open-world.json")).get(sys.argv[1], ""))' "$1"; }
old=$(field rev)
all=
if [ "${1:-}" = --all ]; then
	all=yes
	rev=$old
else
	rev=${1:-$(git ls-remote "$repo" refs/heads/main | cut -f1)}
fi
[ -n "$rev" ] || { echo "update-open-world: could not read the newest commit" >&2; exit 1; }
if [ "$rev" = "$old" ] && [ -z "$all" ]; then
	echo "update-open-world: already at $rev"
	exit 0
fi
version=$(curl -fsSL "https://raw.githubusercontent.com/sona-groop/open-world/$rev/default.nix" \
	| sed -n 's/^ *version = "\([^"]*\)";.*/\1/p' | head -1)
[ -n "$version" ] || { echo "update-open-world: no version in the game's default.nix at $rev" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Which pieces have a sound that is new, changed or gone. Only Git's lists
# are fetched (blob:none). --no-renames matters: to find renamed files, Git
# would download the sounds to compare them.
nix eval --json .#open-world.passthru.soundPieces > "$work/pieces"
git init -q --bare "$work/game"
git -C "$work/game" fetch -q --depth=1 --filter=blob:none "$repo" "$rev"
git -C "$work/game" ls-tree -r -z --name-only "$rev" -- sounds > "$work/names"
if [ -z "$all" ] && git -C "$work/game" fetch -q --depth=1 --filter=blob:none "$repo" "$old"; then
	git -C "$work/game" diff-tree -r -z --no-renames --name-only "$old" "$rev" -- sounds > "$work/changed"
else
	cp "$work/names" "$work/changed"
fi
python3 - "$work" > "$work/again" <<'EOF'
import collections, json, subprocess, sys
work = sys.argv[1]
have = json.load(open("open-world.json"))
names, changed = (open(f"{work}/{f}", "rb").read() for f in ("names", "changed"))
count = collections.Counter({n: 0 for n in names.split(b"\0") if n})
if not count:
    sys.exit("update-open-world: the game has no sounds in its folder sounds")
for piece, rules in json.load(open(f"{work}/pieces")).items():
    with open(f"{work}/rules", "w") as f:
        f.write("\n".join(rules) + "\n")
    def held(paths):
        return [n for n in subprocess.run(
            ["git", "-C", f"{work}/game", "sparse-checkout", "check-rules", "-z", "--no-cone",
             "--rules-file", f"{work}/rules"], input=paths, stdout=subprocess.PIPE, check=True).stdout.split(b"\0") if n]
    count.update(held(names))
    if held(changed) or f"{piece}SoundsHash" not in have:
        print(piece)
wrong = sorted(n.decode(errors="replace") for n, times in count.items() if times != 1)
if wrong:
    sys.exit("update-open-world: not in exactly one piece (soundPieces in open-world.nix): " + ", ".join(wrong[:10]))
EOF

# The fingerprint of one download: build it with a wrong one and read the
# right one from Nix's complaint.
fingerprint() {
	local out
	out=$(nix build --no-link -L ".#open-world.passthru.$1" 2>&1) && return
	echo "$out" | sed -n 's/^ *got: *\(sha256-[A-Za-z0-9+/=]*\).*/\1/p' | tail -1
}
set_json() {
	python3 - "$@" <<'EOF'
import json, sys
f = "open-world.json"
d = json.load(open(f))
for kv in sys.argv[1:]:
    k, v = kv.split("=", 1)
    d[k] = v
open(f, "w").write(json.dumps(d, indent=2) + "\n")
EOF
}

cp open-world.json "$work/before"
trap 'cp "$work/before" open-world.json' ERR
fake=sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
set_json "rev=$rev" "version=$version"
renew() {
	local print
	set_json "$2=$fake"
	print=$(fingerprint "$1")
	[ -n "$print" ] || { echo "update-open-world: could not work out the fingerprint of $1" >&2; return 1; }
	set_json "$2=$print"
}
renew code codeHash
while read -r piece; do
	echo "update-open-world: sounds changed in the piece $piece"
	renew "pieces.$piece" "${piece}SoundsHash"
done < "$work/again"
nix build --no-link -L .#open-world >/dev/null
trap - ERR
echo "update-open-world: Open World $version ($rev)"

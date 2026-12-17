#!/usr/bin/env bash
# update-open-world.sh: points open-world.json at the newest Open World on
# GitHub (sona-groop/open-world, main), with the version from the game's own
# default.nix and the fingerprints of its two downloads (open-world.nix).
#
#   tools/update-open-world.sh          update open-world.json if there is a newer version
#   tools/update-open-world.sh REV      use that commit instead of the newest
#
# The sounds' fingerprint is worked out from the new commit every time; if
# it is the same as before, so is their store path, and Sona computers
# download nothing new. Exit 0 with nothing changed when already up to date.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=https://github.com/sona-groop/open-world.git
rev=${1:-$(git ls-remote "$repo" refs/heads/main | cut -f1)}
[ -n "$rev" ] || { echo "update-open-world: could not read the newest commit" >&2; exit 1; }
old=$(python3 -c 'import json; print(json.load(open("open-world.json"))["rev"])')
if [ "$rev" = "$old" ]; then
	echo "update-open-world: already at $rev"
	exit 0
fi

version=$(curl -fsSL "https://raw.githubusercontent.com/sona-groop/open-world/$rev/default.nix" \
	| sed -n 's/^ *version = "\([^"]*\)";.*/\1/p' | head -1)
[ -n "$version" ] || { echo "update-open-world: no version in the game's default.nix at $rev" >&2; exit 1; }

# The fingerprint of one download: build it with a wrong one and read the
# right one from Nix's complaint.
fingerprint() {
	local part=$1 out
	out=$(nix build --no-link -L ".#open-world.passthru.$part" 2>&1) && { echo "same"; return; }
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

cp open-world.json open-world.json.before
trap 'mv -f open-world.json.before open-world.json' ERR
fake=sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
set_json "rev=$rev" "version=$version" "codeHash=$fake" "soundsHash=$fake"
code=$(fingerprint code)
[ "$code" != same ] && [ -n "$code" ] || { echo "update-open-world: could not work out the code's fingerprint" >&2; false; }
# The sounds are always fetched and checked here (on the computer running
# this). If they did not change, the fingerprint comes out the same as
# before, and so does their store path: Sona computers download nothing new.
sounds=$(fingerprint sounds)
[ "$sounds" != same ] && [ -n "$sounds" ] || { echo "update-open-world: could not work out the sounds' fingerprint" >&2; false; }
oldsounds=$(python3 -c 'import json; print(json.load(open("open-world.json.before"))["soundsHash"])')
[ "$sounds" = "$oldsounds" ] || echo "update-open-world: the sounds changed"
set_json "codeHash=$code" "soundsHash=$sounds"
nix build --no-link -L .#open-world >/dev/null
trap - ERR
rm -f open-world.json.before
echo "update-open-world: Open World $version ($rev)"

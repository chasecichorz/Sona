#!/usr/bin/env bash
# checks/publish-app-pins-test.sh: the daily publishing of main's app
# versions (tools/publish-app-pins.sh, for "sona update apps"), against a
# made-up repository in a scratch folder. Nothing is pushed anywhere real,
# and the checks are stand-ins (SONA_PINS_CHECKS, SONA_PINS_STABLE_CHECK).
#
#     bash checks/publish-app-pins-test.sh [FOLDER]
#
# What it proves: failing checks publish nothing and say why, but what
# fails once and passes the second time does no harm; passing checks put
# app-pins.json on the app-pins branch, with main's app
# versions and nothing of the core; the same versions again are nothing to
# do; new ones go in a new commit on top; an app whose new version does not
# work on a computer with stable keeps the version it had there, with the
# time it came from, or is left out if stable is newer than that (either way
# it waits for the weekly release, and the others go out); a commit that is
# not on main is refused; and --dry-run pushes nothing.

set -u

top=$(cd "${1:-$(dirname "$0")/..}" && pwd)
script="$top/tools/publish-app-pins.sh"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/home" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=test@example.invalid
export SONA_PINS_NAMES='["sona-studio", "virtual-cables"]'
mkdir -p "$HOME"
failed=0

check() {
  if [ "$2" = yes ]; then
    echo "ok    $1"
  else
    echo "FAIL  $1"
    failed=1
  fi
}

is() { if [ "$1" = "$2" ]; then echo yes; else echo no; fi; }

git init --quiet --bare --initial-branch=main "$scratch/origin.git"
git clone --quiet "$scratch/origin.git" "$scratch/work" 2>/dev/null
cd "$scratch/work" || exit 2
git checkout --quiet -b main
mkdir -p team-software installer checks
cp "$top/installer/flake.nix" installer/flake.nix
cp "$top/program-starts.nix" .
cp "$top/checks/program-starts-test.py" checks/
echo '{ "pinned": { "repo": "a/b", "rev": "r1", "hash": "sha256-h", "version": "1" } }' \
  > team-software/catalog.json
lock() {
  cat > flake.lock <<EOF
{ "version": 7, "root": "root", "nodes": {
  "root": { "inputs": { "nixpkgs": "nixpkgs", "sona-studio": "sona-studio", "virtual-cables": "virtual-cables" } },
  "nixpkgs": { "locked": { "type": "github", "owner": "NixOS", "repo": "nixpkgs", "rev": "$1", "narHash": "sha256-n", "lastModified": 1 } },
  "sona-studio": { "locked": { "type": "github", "owner": "chasecichorz", "repo": "sona-studio", "rev": "$2", "narHash": "sha256-s", "lastModified": 2 } },
  "virtual-cables": { "locked": { "type": "github", "owner": "chasecichorz", "repo": "virtual-cables", "rev": "$3", "narHash": "sha256-v", "lastModified": 3 } } } }
EOF
}
# Each commit is an hour later than the one before.
at() { echo "@$((1797000000 + 3600 * $(git rev-list --count --all))) +0000"; }
commit() {
  lock "$2" "$3" "$4"
  echo "$1" >> file
  git add -A
  GIT_COMMITTER_DATE=$(at) git commit --quiet -m "$1"
  git rev-parse HEAD
}
c1=$(commit one n1 s1 v1)
git push --quiet origin main
published() { git ls-remote origin refs/heads/app-pins | cut -f1; }
pins_on_branch() { git fetch --quiet origin app-pins && git show FETCH_HEAD:app-pins.json; }
# list EXPRESSION: yes if it holds for the list on the branch (d).
list() {
  if pins_on_branch | python3 -c 'import json, sys
d = json.load(sys.stdin)
sys.exit(0 if eval("(" + sys.argv[1] + ")") else 1)' "$1"; then echo yes; else echo no; fi
}
publish() {
  SONA_PINS_REPORT="$scratch/report" SONA_PINS_CHECKS="$1" SONA_PINS_STABLE_CHECK="${STABLE_CHECK:-true}" \
    bash "$script" "${@:2}" > "$scratch/out" 2>&1
  echo $?
}

code=$(publish false "$c1")
check "failing checks publish nothing" "$(is "$code:$(published)" "1:")"
check "and say why" "$(grep -q 'did not pass' "$scratch/report" && echo yes || echo no)"

code=$(publish '[ -e ../tried ] || { touch ../tried; false; }' --dry-run "$c1")
check "what fails once and passes the second time passes" \
  "$(is "$code:$(grep -c 'would be published.* failed the first time and passed the second' "$scratch/report")" "0:1")"

code=$(publish true --dry-run "$c1")
check "a dry run publishes nothing" "$(is "$code:$(published)" "0:")"

code=$(publish true "$c1")
check "passing checks publish the list" "$(is "$code" 0)"
first=$(published)
check "with main's app versions" "$(list 'd["inputs"]["sona-studio"]["rev"] == "s1"
  and d["inputs"]["virtual-cables"]["rev"] == "v1" and d["catalog"]["pinned"]["rev"] == "r1"')"
check "and nothing of the core" "$(list '"nixpkgs" not in d["inputs"]')"
check "made from that commit" "$(list "d['from']['rev'] == '$c1'")"

c2=$(commit two n2 s1 v1)
git push --quiet origin main
code=$(publish true "$c2")
check "only the core moved: nothing to do" "$(is "$code:$(published)" "0:$first")"

# From here on stable reads app lists.
sed -i 's|^{|# reads sona-app-pins.json\n{|' installer/flake.nix
cp installer/flake.nix flake.nix
commit "stable reads lists" n2 s1 v1 > /dev/null
git push --quiet origin main HEAD:stable

c3=$(commit three n2 s2 v1)
git push --quiet origin main
code=$(publish true "$c3")
second=$(published)
check "a new app version goes out in a new commit" "$(is "$code" 0)"
check "on top of the last one" "$(is "$(git rev-parse "$second^")" "$first")"

# Sona Studio's next version does not work on stable (it needs a newer
# recipe, say); Virtual Cables' does.
c4=$(commit four n2 s3 v2)
git push --quiet origin main
# shellcheck disable=SC2016
STABLE_CHECK='python3 -c "import json,sys; d=json.load(open(sys.argv[1] + \"/sona-app-pins.json\")); sys.exit(1 if d[\"inputs\"].get(\"sona-studio\", {}).get(\"rev\") in (\"s3\", \"s4\") else 0)" "$1"'
code=$(STABLE_CHECK="$STABLE_CHECK" publish true "$c4")
check "one that does not work on stable does not hold back the others" \
  "$(is "$code:$(list 'd["inputs"]["virtual-cables"]["rev"] == "v2"')" "0:yes")"
check "it stays on the list in the version it had, with that one's time" \
  "$(list "d['inputs']['sona-studio']['rev'] == 's2' and d['inputs']['sona-studio']['held'] is True
     and d['inputs']['sona-studio']['from'] == $(git log -1 --format=%ct "$c3")")"
check "the others have no such mark" "$(list '"held" not in d["inputs"]["virtual-cables"]')"
check "and the report says what waits" "$(is "$(cat "$scratch/report")" \
  "Published the app versions of $c4 on the app-pins branch. Waiting for the weekly release: sona-studio.")"
third=$(published)
code=$(STABLE_CHECK="$STABLE_CHECK" publish true "$c4")
check "the same once more: nothing to do, and it still says what waits" \
  "$(is "$code:$(published):$(grep -c 'Nothing to do. Waiting for the weekly release: sona-studio' "$scratch/report")" "0:$third:1")"

# The weekly release: stable is now newer than the version that was kept.
git push --quiet origin "$c4:stable"
c5=$(commit five n2 s4 v3)
git push --quiet origin main
code=$(STABLE_CHECK="$STABLE_CHECK" publish true "$c5")
check "one kept from before stable leaves the list: stable has its own" \
  "$(is "$code:$(list '"sona-studio" not in d["inputs"] and d["inputs"]["virtual-cables"]["rev"] == "v3"')" "0:yes")"

git checkout --quiet -b side
c6=$(commit six n2 s9 v9)
before=$(published)
code=$(publish true "$c6")
check "a commit that is not on main is refused" "$(is "$code:$(published)" "3:$before")"

if [ "$failed" -ne 0 ]; then
  echo "Some checks of tools/publish-app-pins.sh failed."
  exit 1
fi
echo "All checks of tools/publish-app-pins.sh passed."

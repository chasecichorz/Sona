#!/usr/bin/env bash
# checks/publish-app-pins-test.sh: the daily publishing of main's app
# versions (tools/publish-app-pins.sh, for "sona update apps"), against a
# made-up repository in a scratch folder. Nothing is pushed anywhere real,
# and the checks are stand-ins (SONA_PINS_CHECKS, SONA_PINS_STABLE_CHECK).
#
#     bash checks/publish-app-pins-test.sh [FOLDER]
#
# What it proves: failing checks publish nothing and say why; passing
# checks put app-pins.json on the app-pins branch, with main's app
# versions and nothing of the core; the same versions again are nothing to
# do; new ones go in a new commit on top; an app that a computer on stable
# can't evaluate is left out (it waits for the weekly release); a commit
# that is not on main is refused; and --dry-run pushes nothing.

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
mkdir -p team-software installer
cp "$top/installer/flake.nix" installer/flake.nix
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
commit() { lock "$2" "$3" "$4"; echo "$1" >> file; git add -A; git commit --quiet -m "$1"; git rev-parse HEAD; }
c1=$(commit one n1 s1 v1)
git push --quiet origin main
published() { git ls-remote origin refs/heads/app-pins | cut -f1; }
pins_on_branch() { git fetch --quiet origin app-pins && git show FETCH_HEAD:app-pins.json; }
publish() {
  SONA_PINS_REPORT="$scratch/report" SONA_PINS_CHECKS="$1" SONA_PINS_STABLE_CHECK="${STABLE_CHECK:-true}" \
    bash "$script" "${@:2}" > "$scratch/out" 2>&1
  echo $?
}

code=$(publish false "$c1")
check "failing checks publish nothing" "$(is "$code:$(published)" "1:")"
check "and say why" "$(grep -q 'did not pass' "$scratch/report" && echo yes || echo no)"

code=$(publish true --dry-run "$c1")
check "a dry run publishes nothing" "$(is "$code:$(published)" "0:")"

code=$(publish true "$c1")
check "passing checks publish the list" "$(is "$code" 0)"
first=$(published)
list=$(pins_on_branch)
check "with main's app versions" "$(echo "$list" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("yes" if d["inputs"]["sona-studio"]["rev"] == "s1" and d["inputs"]["virtual-cables"]["rev"] == "v1" and d["catalog"]["pinned"]["rev"] == "r1" else "no")')"
check "and nothing of the core" "$(echo "$list" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("no" if "nixpkgs" in d["inputs"] else "yes")')"
check "made from that commit" "$(echo "$list" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("yes" if d["from"]["rev"] == sys.argv[1] else "no")' "$c1")"

c2=$(commit two n2 s1 v1)
git push --quiet origin main
code=$(publish true "$c2")
check "only the core moved: nothing to do" "$(is "$code:$(published)" "0:$first")"

c3=$(commit three n2 s2 v1)
git push --quiet origin main
code=$(publish true "$c3")
second=$(published)
check "a new app version goes out in a new commit" "$(is "$code" 0)"
check "on top of the last one" "$(is "$(git rev-parse "$second^")" "$first")"

# Stable reads app lists now, and Sona Studio's new version needs a newer core.
git checkout --quiet -b stable-work "$c3"
sed -i 's|^{|# reads sona-app-pins.json\n{|' installer/flake.nix
cp installer/flake.nix flake.nix
git add -A
git commit --quiet -m "stable reads lists"
git push --quiet origin HEAD:main
git push --quiet origin HEAD:stable
git checkout --quiet main
git reset --quiet --hard origin/main
c4=$(commit four n2 s3 v2)
git push --quiet origin main
# shellcheck disable=SC2016
STABLE_CHECK='python3 -c "import json,sys; d=json.load(open(sys.argv[1] + \"/sona-app-pins.json\")); sys.exit(1 if d[\"inputs\"].get(\"sona-studio\", {}).get(\"rev\") == \"s3\" else 0)" "$1"'
code=$(STABLE_CHECK="$STABLE_CHECK" publish true "$c4")
list=$(pins_on_branch)
check "an app stable can't evaluate is left out, the others go out" "$(echo "$list" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("yes" if "sona-studio" not in d["inputs"] and d["inputs"]["virtual-cables"]["rev"] == "v2" and sys.argv[1] == "0" else "no")' "$code")"
check "and it says which" "$(grep -q 'sona-studio needs a newer Sona' "$scratch/out" && echo yes || echo no)"

git checkout --quiet -b side
c5=$(commit five n2 s9 v9)
before=$(published)
code=$(publish true "$c5")
check "a commit that is not on main is refused" "$(is "$code:$(published)" "3:$before")"

if [ "$failed" -ne 0 ]; then
  echo "Some checks of tools/publish-app-pins.sh failed."
  exit 1
fi
echo "All checks of tools/publish-app-pins.sh passed."

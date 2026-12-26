#!/usr/bin/env bash
# checks/promote-stable-test.sh: the weekly release's promotion of main to
# stable (tools/promote-stable.sh), against a made-up repository in a
# scratch folder. Nothing is pushed anywhere real, and the checks are a
# stand-in (SONA_PROMOTE_CHECKS).
#
#     bash checks/promote-stable-test.sh [FOLDER]
#
# What it proves: without a stable branch nothing happens and it says how
# to make one; passing checks move stable forward to the commit; failing
# checks leave stable where it was and say why; checks that fail once and
# pass the second time move it, and that is said; a commit stable already
# has is nothing to do; a commit that is not on main, or a stable with
# changes main lacks, is refused; and --dry-run pushes nothing.

set -u

top=$(cd "${1:-$(dirname "$0")/..}" && pwd)
script="$top/tools/promote-stable.sh"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/home" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=test@example.invalid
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
commit() { echo "$1" >> file; git add file; git commit --quiet -m "$1"; git rev-parse HEAD; }
c1=$(commit one)
git push --quiet origin main
remote_stable() { git ls-remote origin refs/heads/stable | cut -f1; }
promote() {
  SONA_PROMOTE_REPORT="$scratch/report" SONA_PROMOTE_CHECKS="$1" bash "$script" "${@:2}" > "$scratch/out" 2>&1
  echo $?
}

code=$(promote true "$c1")
check "without a stable branch, nothing happens" "$(is "$code:$(remote_stable)" "3:")"
check "and it says how to make one" "$(grep -q 'git push origin main:stable' "$scratch/report" && echo yes || echo no)"

git push --quiet origin main:stable
c2=$(commit two)
c3=$(commit three)
git push --quiet origin main

code=$(promote true "$c3")
check "passing checks move stable to the commit" "$(is "$code:$(remote_stable)" "0:$c3")"

check "and nothing is said about a second try" "$(is "$(grep -c 'the second' "$scratch/report")" 0)"

c4=$(commit four)
git push --quiet origin main
code=$(promote 'echo tried >> tries; false' "$c4")
check "failing checks leave stable where it was" "$(is "$code:$(remote_stable)" "1:$c3")"
check "and say so" "$(grep -q 'did not pass' "$scratch/report" && echo yes || echo no)"
check "after two tries, not more" "$(is "$(wc -l < tries)" 2)"
rm -f tries
code=$(promote '[ -e tries ] || { touch tries; false; }' --dry-run "$c4")
check "what fails once and passes the second time passes" \
  "$(is "$code:$(grep -c 'would move .* failed the first time and passed the second' "$scratch/report")" "0:1")"
rm -f tries

code=$(promote 'echo the checks ran > ran' --dry-run "$c4")
check "a dry run runs the checks and pushes nothing" \
  "$(is "$code:$(remote_stable):$(cat ran)" "0:$c3:the checks ran")"
rm -f ran

git checkout --quiet "$c2"
code=$(promote true "$c2")
check "a commit stable already has is nothing to do" "$(is "$code:$(remote_stable)" "0:$c3")"
git checkout --quiet main

git checkout --quiet -b side "$c3"
side=$(commit side)
code=$(promote true "$side")
check "a commit that is not on main is refused" "$(is "$code:$(remote_stable)" "3:$c3")"

git push --quiet origin "$side:refs/heads/stable" --force
git checkout --quiet main
code=$(promote true "$c4")
check "a stable with changes main lacks is not moved" "$(is "$code:$(remote_stable)" "3:$side")"

git push --quiet origin "$c3:refs/heads/stable" --force
git checkout --quiet "$c3"
code=$(promote true "$c4")
check "the checkout must be at the commit" "$(is "$code:$(remote_stable)" "3:$c3")"
git checkout --quiet main
code=$(promote true)
check "no commit given is wrong use" "$(is "$code" "2")"

if [ "$failed" != 0 ]; then
  echo "promote-stable-test: something failed"
  exit 1
fi
echo "promote-stable-test: all passed"

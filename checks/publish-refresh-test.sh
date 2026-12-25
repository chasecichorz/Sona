#!/usr/bin/env bash
# checks/publish-refresh-test.sh: what the daily version refresh puts on
# GitHub (tools/publish-refresh.sh), against a made-up repository in a
# scratch folder. GitHub itself is a stand-in: a "gh" that writes down what
# it is asked. Nothing is pushed anywhere real.
#
#     bash checks/publish-refresh-test.sh [FOLDER]
#
# What it proves: with nothing new and nothing held back, GitHub is left
# alone; new versions go in through one pull request that is merged, with
# every version list in it and nothing else; what was held back is in an
# issue, which is made once, brought up to date without a comment while it
# stays the same, gets a comment when it changes, and is closed when all is
# well; the two parts don't touch each other's branch or issue; and a pull
# request that can't be merged is a failure.

set -u

top=$(cd "${1:-$(dirname "$0")/..}" && pwd)
script="$top/tools/publish-refresh.sh"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/home" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=test@example.invalid
mkdir -p "$HOME" "$scratch/bin" "$scratch/report"
failed=0

check() {
  if [ "$2" = yes ]; then
    echo "ok    $1"
  else
    echo "FAIL  $1"
    sed 's/^/        /' "$scratch/asked" "$scratch/out"
    failed=1
  fi
}

is() { if [ "$1" = "$2" ]; then echo yes; else echo no; fi; }
asked() { if grep -qE -- "$1" "$scratch/asked"; then echo yes; else echo no; fi; }
not_asked() { if grep -qE -- "$1" "$scratch/asked"; then echo no; else echo yes; fi; }

# GitHub: "number" and "body" are the open issue, if there is one.
cat > "$scratch/bin/gh" <<'EOF'
#!/bin/sh
echo "$*" >> "$SCRATCH/asked"
case "$1 $2" in
  "issue list") case "$*" in *"$(cat "$SCRATCH/title" 2>/dev/null || echo none)"*) cat "$SCRATCH/number" ;; esac ;;
  "issue view") cat "$SCRATCH/body" ;;
  "pr merge") [ ! -e "$SCRATCH/unmergeable" ] ;;
esac
EOF
chmod +x "$scratch/bin/gh"
export SCRATCH="$scratch" PATH="$scratch/bin:$PATH"
if [ "$(command -v gh)" != "$scratch/bin/gh" ]; then
  echo "The stand-in for gh is not the one that is found. Stopped."
  exit 2
fi

git init --quiet --bare --initial-branch=main "$scratch/origin.git"
git clone --quiet "$scratch/origin.git" "$scratch/work" 2>/dev/null
cd "$scratch/work" || exit 2
git checkout --quiet -b main
mkdir -p team-software
lists="flake.lock team-software/catalog.json program-versions.json claude-code.json open-world.json"
for file in $lists; do echo old > "$file"; done
echo old > sona.nix
git add -A
git commit --quiet -m start
git push --quiet origin main

publish() {
  : > "$scratch/asked"
  bash "$script" "$1" "$scratch/report" > "$scratch/out" 2>&1
  code=$?
  git checkout --quiet main 2>/dev/null
}
found() { echo "$1" > "$scratch/report/changed"; echo "What moved" > "$scratch/report/body.md"; }
# shellcheck disable=SC2016
held() { printf 'Not everything went in:\n\n' > "$scratch/report/held.md"
         for name in "$@"; do printf '**%s** stays at the version it has.\n\n```\nwhy\n```\n' "$name"; done >> "$scratch/report/held.md"; }

found no
publish programs
check "nothing new, nothing held back: GitHub is left alone" \
  "$(is "$code:$(grep -cv '^issue list' "$scratch/asked")" 0:0)"

found yes
for file in $lists sona.nix; do echo new > "$file"; done
publish programs
check "new versions: a pull request into main" "$(asked '^pr create --base main --head refresh-programs --title Refresh programs: ')"
check "which is merged" "$(is "$code:$(asked '^pr merge refresh-programs --merge')" 0:yes)"
git fetch --quiet origin refresh-programs
check "with every version list in it, and nothing else" \
  "$(is "$(git diff --name-only main FETCH_HEAD | sort | xargs)" "$(echo "$lists" | tr ' ' '\n' | sort | xargs)")"
check "main itself is not pushed to" "$(is "$(git rev-parse main)" "$(git ls-remote origin refs/heads/main | cut -f1)")"
git checkout --quiet -- .

touch "$scratch/unmergeable"
for file in $lists; do echo newer > "$file"; done
publish programs
check "one that can't be merged is a failure" "$(is "$([ "$code" -ne 0 ] && echo failed)" failed)"
rm "$scratch/unmergeable"
git checkout --quiet -- .

found no
held arrows
publish programs
check "something held back: an issue" "$(asked '^issue create --title Held back: newer versions of Sona.s programs ')"
check "and no pull request" "$(not_asked '^pr ')"

echo 7 > "$scratch/number"
echo "Held back: newer versions of Sona's programs" > "$scratch/title"
cp "$scratch/report/held.md" "$scratch/body"
echo "why, in other words" >> "$scratch/report/held.md"
publish programs
check "the same again: the issue is brought up to date" "$(asked '^issue edit 7 ')"
check "without a comment, and without a second issue" "$(not_asked '^issue (create|comment|close)')"

held arrows dice
publish programs
check "something else held back: a comment says so" "$(is "$(asked '^issue edit 7 '):$(asked '^issue comment 7 ')" yes:yes)"

publish core
check "the core has an issue of its own" "$(is "$(asked '^issue create --title Held back: newer versions of Sona.s core '):$(not_asked '^issue edit')" yes:yes)"

rm "$scratch/report/held.md"
publish core
check "and leaves the programs' issue alone" "$(is "$code:$(not_asked '^issue (close|edit|comment)')" 0:yes)"
publish programs
check "nothing held back any more: the issue is closed" "$(is "$code:$(asked '^issue close 7 ')" 0:yes)"

found yes
for file in $lists; do echo newest > "$file"; done
publish core
check "the core has a branch of its own" "$(is "$code:$(asked '^pr merge refresh-system --merge')" 0:yes)"

publish everything
check "a part that does not exist is refused" "$(is "$code" 2)"

if [ "$failed" -ne 0 ]; then
  echo "Some checks of tools/publish-refresh.sh failed."
  exit 1
fi
echo "All checks of tools/publish-refresh.sh passed."

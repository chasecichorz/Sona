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
# well; the two parts don't touch each other's branch or issue; a merge that
# GitHub refuses at first is tried again, and one it never makes is a
# failure that hides nothing else; and the programs that the issue says
# don't pass their own tests can be read from it again.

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
  "issue list") case "$*" in
      *"$(cat "$SCRATCH/title" 2>/dev/null || echo none)"*.number*) cat "$SCRATCH/number" ;;
      *"$(cat "$SCRATCH/title" 2>/dev/null || echo none)"*.body*) cat "$SCRATCH/body" ;;
    esac ;;
  "pr merge")
    # "refuse" is how many times more it says no.
    left=$(cat "$SCRATCH/refuse" 2>/dev/null || echo 0)
    if [ "$left" -gt 0 ]; then
      echo $((left - 1)) > "$SCRATCH/refuse"
      echo "Base branch was modified" >&2
      exit 1
    fi ;;
esac
EOF
# Nobody waits here.
# shellcheck disable=SC2016
printf '#!/bin/sh\necho "sleep $*" >> "$SCRATCH/asked"\n' > "$scratch/bin/sleep"
chmod +x "$scratch/bin/gh" "$scratch/bin/sleep"
export SCRATCH="$scratch" PATH="$scratch/bin:$PATH"
if [ "$(command -v gh) $(command -v sleep)" != "$scratch/bin/gh $scratch/bin/sleep" ]; then
  echo "The stand-ins for gh and sleep are not the ones that are found. Stopped."
  exit 2
fi

git init --quiet --bare --initial-branch=main "$scratch/origin.git"
git clone --quiet "$scratch/origin.git" "$scratch/work" 2>/dev/null
cd "$scratch/work" || exit 2
git checkout --quiet -b main
mkdir -p team-software
lists="flake.lock team-software/catalog.json program-versions.json claude-code.json open-world.json newest-programs.json"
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

echo 2 > "$scratch/refuse"
for file in $lists; do echo newer > "$file"; done
publish programs
check "GitHub refuses the merge twice: it is asked again, and goes in" \
  "$(is "$code:$(grep -c '^pr merge' "$scratch/asked"):$(not_asked '^issue (create|edit)')" 0:3:yes)"
git checkout --quiet -- .

echo 99 > "$scratch/refuse"
for file in $lists; do echo newer still > "$file"; done
held arrows
publish programs
check "it never merges them: that is a failure" "$(is "$([ "$code" -ne 0 ] && echo failed)" failed)"
check "after a few tries, not for ever" "$(is "$(grep -c '^pr merge' "$scratch/asked")" 4)"
check "and the issue still says what was held back, and that this is not in" \
  "$(is "$(asked '^issue create '):$(grep -oE '^\*\*[a-zA-Z ]+\*\*|Base branch was modified' "$scratch/report/held.md" | LC_ALL=C sort -u | xargs)" \
    "yes:**Everything that did work** **arrows** Base branch was modified")"
rm "$scratch/refuse" "$scratch/report/held.md"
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

git checkout --quiet -- .
for file in $lists; do echo newest of all > "$file"; done
held shotcut
publish added
check "the programs people add have a branch and an issue of their own" \
  "$(is "$code:$(asked '^pr merge refresh-added --merge'):$(asked '^issue create --title Held back: newer versions of programs people add ')" 0:yes:yes)"
rm "$scratch/report/held.md"

publish everything
check "a part that does not exist is refused" "$(is "$code" 2)"

noted() { bash "$script" "$1" --noted 2> "$scratch/out" | xargs; }
# (As tools/refresh-programs.py writes it: checks/refresh-programs-test.py.)
printf '**%s** stays at the version it has.\r\n\r\n**%s** does not pass its own tests with what is in Sona now.\r\n**--%s** does not pass its own tests with it.\r\n' \
  arrows dice only > "$scratch/body"
check "the programs that did not pass their own tests are read from the issue" "$(is "$(noted programs)" dice)"
check "and only from the part's own" "$(is "$(noted core)" "")"

if [ "$failed" -ne 0 ]; then
  echo "Some checks of tools/publish-refresh.sh failed."
  exit 1
fi
echo "All checks of tools/publish-refresh.sh passed."

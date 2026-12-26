#!/usr/bin/env bash
# tools/publish-refresh.sh: puts one part of the daily version refresh into
# main, and says on GitHub what was held back. Run by
# .github/workflows/refresh-versions.yml after tools/refresh-programs.py,
# and for the programs that people add after tools/newest-programs.py.
#
#     tools/publish-refresh.sh programs|core|added REPORT
#     tools/publish-refresh.sh programs|core --noted
#
# REPORT is the folder that --report of those two wrote.
#
#   - If something moved: a pull request with it, merged at once. The new
#     versions were proven before this runs. If GitHub will not merge it,
#     the rest is done all the same, the issue says so too, and it ends as
#     a failure.
#   - If something was held back: an issue says what and why, one for each
#     part. It is brought up to date every day, and gets a comment when
#     what is held back is not the same as before. It is closed when nothing
#     is held back any more. (Without it, a version could stay old for
#     weeks and nobody would know.)
#
# --noted prints the programs that the open issue says don't pass their own
# tests: tools/refresh-programs.py asks every day whether they do again.
#
# Needs gh, logged in (GH_TOKEN), and a checkout of main with the changes.
set -euo pipefail
part=${1:-} report=${2:-}
case $part in
  programs) branch=refresh-programs title="Refresh programs" issue="Held back: newer versions of Sona's programs" ;;
  core) branch=refresh-system title="Refresh the system" issue="Held back: newer versions of Sona's core" ;;
  added) branch=refresh-added title="Refresh the programs people add" issue="Held back: newer versions of programs people add" ;;
  *) echo "Use: tools/publish-refresh.sh programs|core|added REPORT|--noted" >&2; exit 2 ;;
esac
label="versions held back"

# GitHub says no now and then for no reason, and to a merge while it is
# still working out a new pull request. So it is asked four times.
again() {
  local wait
  for wait in 10 30 60; do
    if "$@"; then return; fi
    sleep "$wait"
  done
  "$@"
}
# One thing of the open issue ("number" or "body"); nothing if there is none.
issue_has() {
  again gh issue list --state open --label "$label" --json "title,$1" \
    --jq "[.[] | select(.title == \"$issue\")][0].$1 // empty"
}

if [ "$report" = --noted ]; then
  issue_has body | tr -d '\r' |
    sed -nE 's/^\*\*([A-Za-z0-9][A-Za-z0-9._-]*)\*\* does not pass its own tests .*/\1/p'
  exit
fi

merged=yes
if [ "$(cat "$report/changed")" = yes ]; then
  title="$title: $(date -u +'%B %-d, %Y')"
  git config user.name "Sona version refresh"
  git config user.email "noreply@github.com"
  git checkout -q -B "$branch"
  git add flake.lock team-software/catalog.json program-versions.json claude-code.json open-world.json \
    newest-programs.json
  git commit -q -m "$title"
  git push -q --force origin "$branch"
  gh pr create --base main --head "$branch" --title "$title" --body-file "$report/body.md" ||
    again gh pr edit "$branch" --title "$title" --body-file "$report/body.md"
  if ! again gh pr merge "$branch" --merge --delete-branch 2> "$report/refused"; then
    merged=no
    cat "$report/refused" >&2
    # shellcheck disable=SC2016
    {
      echo "**Everything that did work** is not in Sona yet either: GitHub would not merge it. Most likely"
      echo "somebody's change to main got in first. The next run starts from there. What GitHub said:"
      printf '\n```\n%s\n```\n' "$(tail -n 3 "$report/refused")"
    } >> "$report/held.md"
  fi
fi

open=$(issue_has number)
if [ -s "$report/held.md" ]; then
  names() { grep -oE '^\*\*[^*]+\*\*' "$1" | sort -u || true; }
  if [ -n "$open" ]; then
    issue_has body > "$report/before.md"
    again gh issue edit "$open" --body-file "$report/held.md"
    if [ "$(names "$report/before.md")" != "$(names "$report/held.md")" ]; then
      gh issue comment "$open" --body "What is held back has changed. The text above is today's."
    fi
  else
    gh label create "$label" --color FBCA04 \
      --description "A newer version did not work, so the older one stays" 2>/dev/null || true
    gh issue create --title "$issue" --label "$label" --body-file "$report/held.md"
  fi
elif [ -n "$open" ]; then
  again gh issue close "$open" --comment "Everything is at its newest version again."
fi
[ "$merged" = yes ]

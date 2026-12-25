#!/usr/bin/env bash
# tools/publish-refresh.sh: puts one part of the daily version refresh into
# main, and says on GitHub what was held back. Run by
# .github/workflows/refresh-versions.yml after tools/refresh-programs.py.
#
#     tools/publish-refresh.sh programs|core REPORT
#
# REPORT is the folder tools/refresh-programs.py --report wrote.
#
#   - If something moved: a pull request with it, merged at once. The new
#     versions were proven before this runs.
#   - If something was held back: an issue says what and why, one for each
#     part. It is brought up to date every day, and gets a comment when
#     what is held back is not the same as before. It is closed when nothing
#     is held back any more. (Without it, a version could stay old for
#     weeks and nobody would know.)
#
# Needs gh, logged in (GH_TOKEN), and a checkout of main with the changes.
set -euo pipefail
part=${1:-} report=${2:-}
case $part in
  programs) branch=refresh-programs title="Refresh programs" issue="Held back: newer versions of Sona's programs" ;;
  core) branch=refresh-system title="Refresh the system" issue="Held back: newer versions of Sona's core" ;;
  *) echo "Use: tools/publish-refresh.sh programs|core REPORT" >&2; exit 2 ;;
esac
label="versions held back"

if [ "$(cat "$report/changed")" = yes ]; then
  title="$title: $(date -u +'%B %-d, %Y')"
  git config user.name "Sona version refresh"
  git config user.email "noreply@github.com"
  git checkout -q -B "$branch"
  git add flake.lock team-software/catalog.json program-versions.json claude-code.json open-world.json
  git commit -q -m "$title"
  git push -q --force origin "$branch"
  gh pr create --base main --head "$branch" --title "$title" --body-file "$report/body.md" ||
    gh pr edit "$branch" --title "$title" --body-file "$report/body.md"
  gh pr merge "$branch" --merge --delete-branch
fi

open=$(gh issue list --state open --label "$label" --json number,title \
  --jq "[.[] | select(.title == \"$issue\")][0].number // empty")
if [ -s "$report/held.md" ]; then
  names() { grep -oE '^\*\*[^*]+\*\*' "$1" | sort -u || true; }
  if [ -n "$open" ]; then
    gh issue view "$open" --json body --jq .body > "$report/before.md"
    gh issue edit "$open" --body-file "$report/held.md"
    if [ "$(names "$report/before.md")" != "$(names "$report/held.md")" ]; then
      gh issue comment "$open" --body "What is held back has changed. The text above is today's."
    fi
  else
    gh label create "$label" --color FBCA04 \
      --description "A newer version did not work, so the older one stays" 2>/dev/null || true
    gh issue create --title "$issue" --label "$label" --body-file "$report/held.md"
  fi
elif [ -n "$open" ]; then
  gh issue close "$open" --comment "Everything is at its newest version again."
fi

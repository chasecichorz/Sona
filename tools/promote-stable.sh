#!/usr/bin/env bash
# tools/promote-stable.sh: put one commit of main on the stable branch,
# which normal Sona computers follow (weekly updates), but only if it
# passes Sona's checks.
#
#     tools/promote-stable.sh [--dry-run] COMMIT
#
# Run it in a checkout of Sona at COMMIT, with "origin" as the repository
# to change. GitHub runs it every Monday at 4 AM Chicago time, at once for
# a merged pull request labelled "urgent", and by hand
# (.github/workflows/weekly-release.yml). It can be run anywhere else too,
# for example against a test copy (checks/promote-stable-test.sh does).
#
# What it does, in this order, and it stops at the first that fails:
#   1. COMMIT must be on origin's main: only what was merged goes out.
#   2. origin must have a stable branch already. It is made by hand, once:
#      git push origin main:stable
#   3. If stable already has COMMIT, there is nothing to do.
#   4. stable must be part of COMMIT's history, so that moving it up loses
#      nothing (it is moved forward, never forced).
#   5. The checks every pull request must pass (AGENTS.md), on COMMIT: the
#      programs, hardware and linda-sources checks, and a whole Sona system
#      must evaluate. Another command can be given in SONA_PROMOTE_CHECKS
#      (for tests). What is asked about the install disc is left out: no
#      computer that runs Sona has the installer in it, so a fault there
#      must not keep the updates from them. The daily refresh asks it, and
#      says when it fails (tools/refresh-programs.py). What fails is tried
#      a second time, and only that.
#   6. stable is pushed forward to COMMIT (not with --dry-run).
#
# Exit status: 0 promoted (or nothing to do), 1 the checks failed, 2 wrong
# use, 3 something else stopped it. The reason, in plain words, is the last
# line written, and also goes to the file named in SONA_PROMOTE_REPORT, if
# set (the workflow puts it in an issue).

set -u

dry=no
if [ "${1:-}" = "--dry-run" ]; then
  dry=yes
  shift
fi
commit=${1:-}
if [ -z "$commit" ] || [ $# -ne 1 ]; then
  echo "Use: tools/promote-stable.sh [--dry-run] COMMIT" >&2
  exit 2
fi

report() {
  echo "$1"
  if [ -n "${SONA_PROMOTE_REPORT:-}" ]; then
    printf '%s\n' "$1" > "$SONA_PROMOTE_REPORT"
  fi
}

run_checks() {
  if [ -n "${SONA_PROMOTE_CHECKS:-}" ]; then
    bash -c "$SONA_PROMOTE_CHECKS"
    return
  fi
  nix build --no-link --print-build-logs --keep-going \
    .#checks.x86_64-linux.programs .#checks.x86_64-linux.hardware \
    .#checks.x86_64-linux.linda-sources &&
    nix eval --raw .#sona-system.drvPath && echo
}

# Nothing is judged by one failure: a test that goes by the clock fails now
# and then on a computer that is busy, and a download breaks off. That must
# not keep the updates of a week from everybody. (What passed the first time
# is in the Nix store, and is not run again.)
chance=""
passes() {
  run_checks && return
  echo "Something failed. It is tried a second time."
  run_checks || return
  chance=" Something failed the first time and passed the second; the log of this run says what."
}

commit=$(git rev-parse --verify --quiet "$commit^{commit}") || {
  report "There is no commit $1 here."
  exit 3
}
if [ "$(git rev-parse HEAD)" != "$commit" ]; then
  report "This checkout is not at $commit, so the checks would test something else."
  exit 3
fi

if ! git fetch --quiet origin main; then
  report "Could not reach the repository to read main."
  exit 3
fi
if ! git merge-base --is-ancestor "$commit" FETCH_HEAD; then
  report "$commit is not on main, so it was not put on stable."
  exit 3
fi
if ! git fetch --quiet origin stable 2>/dev/null; then
  report "The stable branch is not there yet. Make it once with: git push origin main:stable"
  exit 3
fi
stable=$(git rev-parse FETCH_HEAD)

if git merge-base --is-ancestor "$commit" "$stable"; then
  report "Stable already has $commit. Nothing to do."
  exit 0
fi
if ! git merge-base --is-ancestor "$stable" "$commit"; then
  report "Stable ($stable) has changes that $commit lacks, so moving it would lose them. Nothing was changed; a person has to look."
  exit 3
fi

echo "Checking $commit before it goes to stable (now at $stable)."
if ! passes; then
  report "Main at $commit did not pass Sona's checks, so stable stays at $stable. The log of this run says which check failed."
  exit 1
fi

if [ "$dry" = yes ]; then
  report "Checks passed. Dry run: stable would move from $stable to $commit.$chance"
  exit 0
fi
# A plain push only moves the branch forward; if someone moved stable in
# the meantime, it is refused, and nothing is lost.
if ! git push --quiet origin "$commit:refs/heads/stable"; then
  report "The checks passed, but stable could not be moved to $commit (it changed in the meantime, or the push was refused)."
  exit 3
fi
report "Stable is now at $commit (it was at $stable).$chance"
exit 0

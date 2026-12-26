#!/usr/bin/env bash
# tools/publish-app-pins.sh: publish the app versions of one commit of main,
# for daily app updates (app-pins.nix, "sona update apps"), but only if
# that commit passes Sona's checks.
#
#     tools/publish-app-pins.sh [--dry-run] COMMIT
#
# Run it in a checkout of Sona at COMMIT, with "origin" as the repository
# to change. GitHub runs it every day (.github/workflows/app-pins.yml); it
# can be run anywhere else too, for example against a test copy
# (checks/publish-app-pins-test.sh does).
#
# What it does, in this order, and it stops at the first that fails:
#   1. COMMIT must be on origin's main: only what was merged goes out.
#   2. The checks every pull request must pass (AGENTS.md), on COMMIT, but
#      for those of the install disc, as for the weekly release
#      (tools/promote-stable.sh says why), and what fails is tried a
#      second time, as there. Another command can be given in
#      SONA_PINS_CHECKS (for tests).
#   3. The list of app versions is made (tools/app-pins.py make). If it
#      names the same versions as the one on the app-pins branch, there is
#      nothing to do.
#   4. If origin's stable branch (what most computers run) already reads
#      such lists, a computer on stable must work with this one: it must
#      evaluate, and each app that has a new version must build there, and
#      start (program-starts.nix). If stable has tests of its own for it
#      (moreTests in its refresh.nix: its Codex Window with the real Codex),
#      it must pass them. An app that does not (its new version needs a
#      newer recipe, or a newer core) stays on the list in the version it
#      had there, and comes with the weekly release instead.
#      Another command can be given in SONA_PINS_STABLE_CHECK (for tests);
#      it gets a folder with flake.nix, configuration.nix,
#      sona-programs.json and sona-app-pins.json.
#   5. The list is put on the app-pins branch, as app-pins.json, in a new
#      commit on top of the last one (not with --dry-run).
#
# Exit status: 0 published (or nothing to do), 1 the checks failed, 2 wrong
# use, 3 something else stopped it. The reason, in plain words, is the last
# line written, and also goes to the file named in SONA_PINS_REPORT, if set.

set -u

dry=no
if [ "${1:-}" = "--dry-run" ]; then
  dry=yes
  shift
fi
commit=${1:-}
if [ -z "$commit" ] || [ $# -ne 1 ]; then
  echo "Use: tools/publish-app-pins.sh [--dry-run] COMMIT" >&2
  exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)

report() {
  echo "$1"
  if [ -n "${SONA_PINS_REPORT:-}" ]; then
    printf '%s\n' "$1" > "$SONA_PINS_REPORT"
  fi
}

run_checks() {
  if [ -n "${SONA_PINS_CHECKS:-}" ]; then
    bash -c "$SONA_PINS_CHECKS"
    return
  fi
  nix build --no-link --print-build-logs --keep-going \
    .#checks.x86_64-linux.programs .#checks.x86_64-linux.hardware \
    .#checks.x86_64-linux.linda-sources &&
    nix eval --raw .#sona-system.drvPath && echo
}

# Nothing is judged by one failure (tools/promote-stable.sh says why).
chance=""
passes() {
  run_checks && return
  echo "Something failed. It is tried a second time."
  run_checks || return
  chance=" Something failed the first time and passed the second; the log of this run says what."
}

# computer FOLDER LIST: a computer on stable with every program Sona offers
# and the list of app versions in LIST (none if there is no such file).
computer() {
  mkdir -p "$1"
  sed -e 's/@@username@@/sona/' \
      -e "s|inputs.sona.url = .*|inputs.sona.url = \"git+file://$PWD?rev=$stable\";|" \
      installer/flake.nix > "$1/flake.nix"
  mkdir -p "$1/checks"
  cp program-starts.nix "$1/"
  cp checks/program-starts-test.py "$1/checks/"
  cat > "$1/configuration.nix" <<'EOF'
{ config, lib, pkgs, ... }:
let
  installed = lib.filter lib.isDerivation (config.environment.systemPackages
    ++ lib.concatMap (person: person.home.packages) (lib.attrValues config.home-manager.users));
  programStarts = import ./program-starts.nix {
    inherit pkgs;
    libraries = config.programs.nix-ld.libraries;
  };
in
{
  fileSystems."/" = { device = "/dev/disk/by-label/root"; fsType = "ext4"; };
  boot.loader.grub.enable = false;
  users.users.sona = { isNormalUser = true; };
  system.stateVersion = "26.11";
  # Every package it installs, and the proof that it starts.
  system.build.installed = map (package: package.drvPath) installed;
  system.build.starts = lib.listToAttrs (map (package:
    lib.nameValuePair (builtins.unsafeDiscardStringContext package.drvPath) (programStarts package)) installed);
}
EOF
  git show "$stable:sona-tools/catalog.json" > "$scratch/programs.json" 2>/dev/null || echo '[]' > "$scratch/programs.json"
  git show "$stable:team-software/catalog.json" > "$scratch/team.json" 2>/dev/null || echo '{}' > "$scratch/team.json"
  python3 - "$scratch/programs.json" "$scratch/team.json" > "$1/sona-programs.json" <<'EOF'
import json, sys
sona, team = (json.load(open(path)) for path in sys.argv[1:])
added = [p["id"] for p in sona if p.get("optional")] + sorted(team)
print(json.dumps({"base": "full", "removed": [], "added": added}, indent=2))
EOF
  if [ -e "$2" ]; then
    cp "$2" "$1/sona-app-pins.json"
  else
    rm -f "$1/sona-app-pins.json"
  fi
}

# packages FOLDER: what that computer installs, one derivation on a line,
# once its whole system was evaluated.
packages() (
  set -o pipefail
  nix eval --raw "path:$1#nixosConfigurations.sona.config.system.build" --apply 'b:
    builtins.seq b.toplevel.drvPath (builtins.concatStringsSep "\n" b.installed)' | sort -u
)

# starts FOLDER PACKAGES: the proofs that these packages of that computer
# start: NAME DERIVATION on each line.
starts() (
  set -o pipefail
  nix eval --raw "path:$1#nixosConfigurations.sona.config.system.build.starts" --apply "s:
    builtins.concatStringsSep \"\n\" (map (package: \"\${s.\${package}.name} \${s.\${package}.drvPath}\")
      [ $(sed 's/.*/"&"/' "$2" | tr '\n' ' ') ])" | sort -u
)

# own_tests LIST NAME...: the tests that stable has of its own for these
# programs, with the versions of LIST: NAME DERIVATION on each line.
own_tests() (
  set -o pipefail
  local tree=$scratch/tree
  rm -rf "$tree"
  mkdir "$tree"
  git archive "$stable" | tar -x -C "$tree" || exit
  # (A stable from before 2027 does not say which they are.)
  grep -q "inherit moreTests;" "$tree/refresh.nix" 2>/dev/null || exit 0
  python3 "$here/app-pins.py" into "$tree" "$1" "$since" > "$scratch/changed" || exit
  shift
  nix eval --raw "path:$tree#lib.refresh.moreTests" --apply "tests:
    builtins.concatStringsSep \"\n\" (builtins.concatMap
      (name: map (test: \"\${name}/\${test.name} \${test.drvPath}\") (tests.\${name} or [ ]))
      [ $(printf '"%s" ' "$@") ])" | sort -u
)

# tests_on_stable LIST: whether the programs that this list moves pass those.
tests_on_stable() {
  local moved name proof old
  mapfile -t moved < <(python3 "$here/app-pins.py" moved "$before" "$1")
  if [ ${#moved[@]} -eq 0 ]; then return; fi
  if ! own_tests "$1" "${moved[@]}" > "$scratch/new.tests"; then
    if own_tests "$before" "${moved[@]}" > /dev/null; then return 1; fi
    echo "Stable's own tests can't be worked out with the versions from before either, so they do not count."
    return 0
  fi
  while read -r name proof; do
    # A second time, and then with the version from before: if it fails with
    # that too, it says nothing about the new one.
    if nix build --no-link --print-build-logs "$proof^*" < /dev/null \
      || nix build --no-link --print-build-logs "$proof^*" < /dev/null; then continue; fi
    old=$(own_tests "$before" "${moved[@]}" | sed -n "s|^$name ||p" | head -n 1)
    if [ -z "$old" ] || [ "$old" = "$proof" ] || nix build --no-link "$old^*" < /dev/null; then return 1; fi
    echo "$name: it fails with the version from before too, so that does not count."
  done < "$scratch/new.tests"
}

# start_on_stable FOLDER: whether the new packages of that computer start.
start_on_stable() {
  local name proof old
  starts "$1" "$scratch/new.packages" > "$scratch/new.starts" || return
  # shellcheck disable=SC2046
  if nix build --no-link --print-build-logs --keep-going $(sed 's/.* //; s/$/^*/' "$scratch/new.starts"); then
    return
  fi
  # Each one that did not start once more, alone. One that did not start in
  # the version from before either says nothing about the new one.
  starts "$scratch/before" "$scratch/gone.packages" > "$scratch/gone.starts" || return
  while read -r name proof; do
    if nix build --no-link --print-build-logs "$proof^*" < /dev/null; then continue; fi
    old=$(sed -n "s|^$name ||p" "$scratch/gone.starts" | head -n 1)
    if [ -z "$old" ] || nix build --no-link "$old^*" < /dev/null; then return 1; fi
    echo "$name: the version from before does not start here either, so that does not count."
  done < "$scratch/new.starts"
}

before=""
# works_on_stable FOLDER: whether that computer evaluates, every package
# builds and starts that a computer with the list as it is out now does not
# have, and what the list moves passes stable's own tests.
works_on_stable() {
  if [ -n "${SONA_PINS_STABLE_CHECK:-}" ]; then
    bash -c "$SONA_PINS_STABLE_CHECK" _ "$1"
    return
  fi
  if [ -z "$before" ]; then
    # With the list that is out now, or without any if it does not evaluate
    # with it. (More is built then.)
    for before in "$scratch/old.json" "$scratch/no-list"; do
      computer "$scratch/before" "$before"
      packages "$scratch/before" > "$scratch/before.packages" && break
    done
  fi
  packages "$1" > "$scratch/after.packages" || return 1
  comm -13 "$scratch/before.packages" "$scratch/after.packages" > "$scratch/new.packages"
  comm -23 "$scratch/before.packages" "$scratch/after.packages" > "$scratch/gone.packages"
  if [ ! -s "$scratch/new.packages" ]; then return; fi
  echo "Building on stable: $(sed -e 's|^/nix/store/[a-z0-9]*-||' -e 's/[.]drv$//' "$scratch/new.packages" | tr '\n' ' ')"
  # shellcheck disable=SC2046
  nix build --no-link --print-build-logs $(sed 's/$/^*/' "$scratch/new.packages") || return
  start_on_stable "$1" && tests_on_stable "$1/sona-app-pins.json"
}

app_names() {
  if [ -n "${SONA_PINS_NAMES:-}" ]; then
    printf '%s\n' "$SONA_PINS_NAMES"
    return
  fi
  nix eval --json .#lib.appInputNames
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
  report "$commit is not on main, so its app versions were not published."
  exit 3
fi

echo "Checking $commit before its app versions are published."
if ! passes; then
  report "Main at $commit did not pass Sona's checks, so its app versions were not published. The log of this run says which check failed."
  exit 1
fi

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
if ! app_names > "$scratch/names.json"; then
  report "Could not read which inputs are apps (lib.appInputNames)."
  exit 3
fi
python3 "$here/app-pins.py" make . "$scratch/names.json" > "$scratch/app-pins.json" || {
  report "Could not make the list of app versions."
  exit 3
}

# The list that is out now.
if git fetch --quiet origin app-pins 2>/dev/null; then
  parent=$(git rev-parse FETCH_HEAD)
  git show "$parent:app-pins.json" > "$scratch/old.json" 2>/dev/null || rm -f "$scratch/old.json"
else
  parent=""
fi
nothing_new() {
  if python3 "$here/app-pins.py" same "$scratch/old.json" "$scratch/app-pins.json"; then
    report "The app versions of $commit are the ones published already. Nothing to do.$waiting$chance"
    exit 0
  fi
}
waiting=""
nothing_new

# 4. A computer on stable must work with these versions.
if git fetch --quiet origin stable 2>/dev/null; then
  stable=$(git rev-parse FETCH_HEAD)
  since=$(git log -1 --format=%ct "$stable")
  if git show "$stable:flake.nix" 2>/dev/null | grep -q 'sona-app-pins.json'; then
    computer_list="$scratch/computer/sona-app-pins.json"
    computer "$scratch/computer" "$scratch/app-pins.json"
    if ! works_on_stable "$scratch/computer"; then
      echo "A computer on stable does not work with all of them. Trying each app that has a new version."
      mapfile -t moved < <(python3 "$here/app-pins.py" moved "$scratch/old.json" "$scratch/app-pins.json")
      # keep FILE NAME...: the list, with these apps as they were.
      keep() {
        python3 "$here/app-pins.py" keep "$scratch/old.json" "$scratch/app-pins.json" "$since" "${@:2}" > "$1"
      }
      waits=()
      for name in "${moved[@]}"; do
        others=()
        for other in "${moved[@]}"; do
          [ "$other" = "$name" ] || others+=("$other")
        done
        keep "$computer_list" "${others[@]}"
        if ! works_on_stable "$scratch/computer"; then
          echo "$name needs a newer Sona than stable's; it waits for the weekly release."
          waits+=("$name")
        fi
      done
      keep "$computer_list" "${waits[@]}"
      if ! works_on_stable "$scratch/computer"; then
        report "A computer on stable does not work with these app versions, though each was tried alone, so none were published. The log of this run says why."
        exit 1
      fi
      cp "$computer_list" "$scratch/app-pins.json"
      if [ ${#waits[@]} -gt 0 ]; then
        waiting=" Waiting for the weekly release: ${waits[*]}."
      fi
      nothing_new
    fi
  fi
fi

if [ "$dry" = yes ]; then
  report "Checks passed. Dry run: the app versions of $commit would be published.$waiting$chance"
  exit 0
fi
blob=$(git hash-object -w "$scratch/app-pins.json")
tree=$(printf '100644 blob %s\tapp-pins.json\n' "$blob" | git mktree)
new=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "App versions of main at $commit, after Sona's checks passed")
# A plain push only moves the branch forward; one moved in the meantime is
# refused, and nothing is lost.
if ! git push --quiet origin "$new:refs/heads/app-pins"; then
  report "The checks passed, but the app versions could not be published (the push was refused)."
  exit 3
fi
report "Published the app versions of $commit on the app-pins branch.$waiting$chance"
exit 0

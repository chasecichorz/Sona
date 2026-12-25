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
#   2. The checks every pull request must pass (AGENTS.md), on COMMIT, as
#      for the weekly release (tools/promote-stable.sh). Another command
#      can be given in SONA_PINS_CHECKS (for tests).
#   3. The list of app versions is made (tools/app-pins.py make).
#   4. If origin's stable branch (what most computers run) already reads
#      such lists, a computer on stable with this list must evaluate. An
#      app that does not (its new version needs a newer core) is left out
#      of the list: it comes with the weekly release instead. Another
#      command can be given in SONA_PINS_STABLE_CHECK (for tests); it gets
#      a folder with flake.nix, configuration.nix and sona-app-pins.json.
#   5. If the list names the same versions as the one on the app-pins
#      branch, there is nothing to do.
#   6. The list is put on the app-pins branch, as app-pins.json, in a new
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
  nix build --no-link --print-build-logs \
    .#checks.x86_64-linux.programs .#checks.x86_64-linux.hardware \
    .#checks.x86_64-linux.installer .#checks.x86_64-linux.linda-sources &&
    nix eval --raw .#sona-system.drvPath && echo &&
    nix eval --raw .#nixosConfigurations.sona-iso.config.system.build.toplevel.drvPath && echo
}

# A computer on stable, in FOLDER, with the list FOLDER/sona-app-pins.json.
stable_evaluates() {
  if [ -n "${SONA_PINS_STABLE_CHECK:-}" ]; then
    bash -c "$SONA_PINS_STABLE_CHECK" _ "$1"
    return
  fi
  nix eval --raw "path:$1#nixosConfigurations.sona.config.system.build.toplevel.drvPath" >/dev/null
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
if ! run_checks; then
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

# 4. A computer on stable must still evaluate with these versions.
if git fetch --quiet origin stable 2>/dev/null; then
  stable=$(git rev-parse FETCH_HEAD)
  if git show "$stable:flake.nix" 2>/dev/null | grep -q 'sona-app-pins.json'; then
    computer="$scratch/computer"
    mkdir -p "$computer"
    sed -e 's/@@username@@/sona/' \
        -e "s|inputs.sona.url = .*|inputs.sona.url = \"git+file://$PWD?rev=$stable\";|" \
        installer/flake.nix > "$computer/flake.nix"
    cat > "$computer/configuration.nix" <<'EOF'
{ ... }: {
  fileSystems."/" = { device = "/dev/disk/by-label/root"; fsType = "ext4"; };
  boot.loader.grub.enable = false;
  users.users.sona = { isNormalUser = true; };
  system.stateVersion = "26.11";
}
EOF
    cp "$scratch/app-pins.json" "$computer/sona-app-pins.json"
    if ! stable_evaluates "$computer"; then
      echo "A computer on stable does not evaluate with all of them. Trying each app."
      drop=()
      for name in $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(" ".join(list(d["inputs"]) + list(d["catalog"]) + list(d["programs"])))' "$scratch/app-pins.json"); do
        python3 "$here/app-pins.py" only /dev/null "$scratch/app-pins.json" "$name" > "$computer/sona-app-pins.json"
        if ! stable_evaluates "$computer"; then
          echo "$name needs a newer Sona than stable's; it waits for the weekly release."
          drop+=("$name")
        fi
      done
      python3 "$here/app-pins.py" make . "$scratch/names.json" --drop "${drop[@]}" > "$scratch/app-pins.json"
      cp "$scratch/app-pins.json" "$computer/sona-app-pins.json"
      if ! stable_evaluates "$computer"; then
        report "A computer on stable does not evaluate with these app versions, even one at a time, so none were published."
        exit 1
      fi
    fi
  fi
fi

if git fetch --quiet origin app-pins 2>/dev/null; then
  parent=$(git rev-parse FETCH_HEAD)
  git show "$parent:app-pins.json" > "$scratch/old.json" 2>/dev/null || true
  if python3 "$here/app-pins.py" same "$scratch/old.json" "$scratch/app-pins.json"; then
    report "The app versions of $commit are the ones published already. Nothing to do."
    exit 0
  fi
else
  parent=""
fi

if [ "$dry" = yes ]; then
  report "Checks passed. Dry run: the app versions of $commit would be published."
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
report "Published the app versions of $commit on the app-pins branch."
exit 0

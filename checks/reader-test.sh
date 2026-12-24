#!/usr/bin/env bash
# checks/reader-test.sh: sona-reader (reader.nix) with three screen readers,
# Linda, Orca and Cthulhu, all of them stand-ins.
#
#     bash checks/reader-test.sh SONA-READER SONA-READER-WITHOUT-CTHULHU
#
# Run only inside Nix's build sandbox ("nix build .#checks.x86_64-linux.reader"):
# its own process numbers, so the stand-ins are the only screen readers
# there are, and pkill and pgrep can't see anything of a real desktop.
# The stand-in linda is first on PATH; orca and cthulhu are the stand-in
# packages the two sona-readers were built with. spd-say and logger are
# stand-ins that only write what they were asked.
# The checks are strings run by eval, so shellcheck cannot see where their
# variables are read.
# shellcheck disable=SC2034
set -u
if [ -z "${NIX_BUILD_TOP:-}" ]; then
  echo "Run this only inside Nix's build sandbox: nix build .#checks.x86_64-linux.reader"
  exit 2
fi
reader=$1
without=$2
T=$(mktemp -d)
export HOME=$T/home XDG_CONFIG_HOME=$T/home/.config XDG_RUNTIME_DIR=$T/run
mkdir -p "$HOME" "$XDG_RUNTIME_DIR" "$T/bin"
unset DBUS_SESSION_BUS_ADDRESS DISPLAY
fails=0
check() {
  if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fails=$((fails + 1)); fi
}

# Linda: "linda -k" says whether it runs, "linda -q" quits it.
# (The sandbox has no /usr/bin/env: the stand-ins name bash itself.)
BASH_PATH=$(command -v bash)
cat > "$T/bin/linda" <<EOF
#!$BASH_PATH
pid=$T/linda.pid
case "\${1:-}" in
  -k) [ -f \$pid ] && kill -0 "\$(cat \$pid)" 2>/dev/null ;;
  -q) [ -f \$pid ] && kill "\$(cat \$pid)" 2>/dev/null; rm -f \$pid ;;
  *) echo \$\$ > \$pid; exec sleep 1000 ;;
esac
EOF
printf '#!%s\necho "$*" >> %s/said\n' "$BASH_PATH" "$T" > "$T/bin/spd-say"
printf '#!%s\nexit 0\n' "$BASH_PATH" > "$T/bin/logger"
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH"

entries="$XDG_CONFIG_HOME/autostart"
choice() { cat "$XDG_CONFIG_HOME/sona/reader" 2>/dev/null; }
up() { pgrep -x "$1" >/dev/null; }
linda_up() { linda -k; }
wait_for() { for _ in $(seq 40); do eval "$1" && return 0; sleep 0.25; done; return 1; }

check "the stand-ins are what runs" '[ "$(command -v linda)" = "$T/bin/linda" ] && ! up orca && ! up cthulhu && ! linda -k'

out=$("$reader" use cthulhu 2>&1)
echo "     use cthulhu: $out"
check "use cthulhu: Cthulhu runs" 'wait_for "up cthulhu"'
check "use cthulhu: it is the choice" '[ "$(choice)" = cthulhu ]'
check "use cthulhu: Cthulhu starts at login" 'grep -qx "Exec=sona-reader at-login cthulhu" "$entries/sona-cthulhu.desktop"'
check "use cthulhu: Linda doesn't" 'grep -qx "Hidden=true" "$entries/linda.desktop"'
check "use cthulhu: no Orca entry" '[ ! -e "$entries/sona-orca.desktop" ]'
check "the launch never sets the tentacles aside" '! grep -q -- "--tentacles\|--no-tentacles" "$entries/sona-cthulhu.desktop"'
check "sona-reader says Cthulhu" '"$reader" | grep -q "Your screen reader is Cthulhu. It is running."'

"$reader" orca >/dev/null 2>&1
check "Control+Alt+O: Orca runs" 'wait_for "up orca"'
check "Control+Alt+O: Cthulhu quit first" '! up cthulhu'
check "Control+Alt+O: the choice stays Cthulhu" '[ "$(choice)" = cthulhu ]'

"$reader" switch >/dev/null 2>&1
check "switch from Orca: Cthulhu" 'wait_for "up cthulhu" && ! up orca'
"$reader" switch >/dev/null 2>&1
check "switch from Cthulhu: Linda" 'wait_for linda_up && ! up cthulhu'

"$reader" cthulhu >/dev/null 2>&1
check "Control+Alt+C: Cthulhu runs, Linda quit" 'wait_for "up cthulhu" && ! linda_up'

"$reader" use orca >/dev/null 2>&1
check "use orca: Orca's entry, Cthulhu's gone" '[ -e "$entries/sona-orca.desktop" ] && [ ! -e "$entries/sona-cthulhu.desktop" ]'
check "use orca: Cthulhu quit" '! up cthulhu && up orca'

"$reader" use linda >/dev/null 2>&1
check "use linda: Sona's entries all gone" '[ ! -e "$entries/linda.desktop" ] && [ ! -e "$entries/sona-orca.desktop" ] && [ ! -e "$entries/sona-cthulhu.desktop" ]'
check "use linda: only Linda runs" 'wait_for linda_up && ! up orca && ! up cthulhu'

# A person's own file is never touched.
mkdir -p "$entries"
printf '[Desktop Entry]\nExec=my-own-thing\n' > "$entries/sona-cthulhu.desktop"
"$reader" use cthulhu >/dev/null 2>&1
check "a sona-cthulhu.desktop of the person's own is left as it is" 'grep -qx "Exec=my-own-thing" "$entries/sona-cthulhu.desktop"'
"$reader" use linda >/dev/null 2>&1
check "and stays after use linda" 'grep -qx "Exec=my-own-thing" "$entries/sona-cthulhu.desktop"'
rm -f "$entries/sona-cthulhu.desktop"

# Without Cthulhu installed.
if out=$("$without" cthulhu 2>&1); then refused=no; else refused=yes; fi
check "not installed: Control+Alt+C says so" '[ "$refused" = yes ] && echo "$out" | grep -q "Cthulhu is not installed"'
check "not installed: nothing else changed" 'linda_up && ! up cthulhu'
echo cthulhu > "$XDG_CONFIG_HOME/sona/reader"
"$without" login-entries >/dev/null 2>&1
check "not installed: login falls back to Linda" '[ ! -e "$entries/linda.desktop" ] && [ ! -e "$entries/sona-cthulhu.desktop" ]'
"$without" switch >/dev/null 2>&1
check "not installed: switch from Linda skips Cthulhu" 'wait_for "up orca"'
"$without" switch >/dev/null 2>&1
check "not installed: switch from Orca goes back to Linda" 'wait_for linda_up && ! up orca'

# The login entries: "at-login" starts nothing for an account with
# accessibility off (Sona Manager, Accounts), and the screen reader for
# everyone else, also when the list is missing or can't be read.
linda -q
me=$(id -un)
list=$T/no-reader-users
at_login() { SONA_NO_READER_USERS=$list "$reader" at-login "$1" >/dev/null 2>&1 & }
printf 'alex\n%s\n' "$me" > "$list"
at_login linda
sleep 2
check "at-login, account listed: no Linda" '! linda_up'
at_login orca
sleep 2
check "at-login, account listed: no Orca" '! up orca'
printf 'alex %s\n' "$me" > "$list"
at_login cthulhu
sleep 2
check "at-login, two names on one line: still no Cthulhu" '! up cthulhu'
printf 'alex\n%sx\n' "$me" > "$list"
at_login linda
check "at-login, another account listed: Linda starts" 'wait_for linda_up'
linda -q
rm -f "$list"
at_login linda
check "at-login, no list: Linda starts" 'wait_for linda_up'
linda -q
printf '%s\n' "$me" > "$list"
chmod 000 "$list"
if ! [ -r "$list" ]; then
  at_login linda
  check "at-login, list unreadable: Linda starts" 'wait_for linda_up'
  linda -q
fi
rm -f "$list"
at_login orca
check "at-login orca, no list: Orca starts" 'wait_for "up orca"'
[ -f "$XDG_RUNTIME_DIR/standin-orca.pid" ] && kill "$(cat "$XDG_RUNTIME_DIR/standin-orca.pid")" 2>/dev/null

# restart-running (after an update brought a newer version, Sona Manager's
# restart_after_update): the one running is started again; when none runs,
# none is started, whatever the choice. A screen reader the person quit
# stays quit.
linda -q
wait_for "! up orca && ! up cthulhu && ! linda_up"
echo linda > "$XDG_CONFIG_HOME/sona/reader"
"$reader" restart-running >/dev/null 2>&1
code=$?
echo "     restart-running with none running: exit $code"
check "restart-running, none running: nothing starts" '[ "$code" = 3 ] && sleep 1 && ! linda_up && ! up orca && ! up cthulhu'
"$reader" linda >/dev/null 2>&1
wait_for linda_up
before=$(cat "$T/linda.pid" 2>/dev/null)
"$reader" restart-running >/dev/null 2>&1
check "restart-running, Linda running: a new Linda" 'wait_for linda_up && [ "$(cat "$T/linda.pid" 2>/dev/null)" != "$before" ] && ! up orca'
"$reader" orca >/dev/null 2>&1
wait_for "up orca"
before=$(cat "$XDG_RUNTIME_DIR/standin-orca.pid" 2>/dev/null)
echo linda > "$XDG_CONFIG_HOME/sona/reader"
"$reader" restart-running >/dev/null 2>&1
check "restart-running, Orca running: Orca again, not the chosen Linda" 'wait_for "up orca" && [ "$(cat "$XDG_RUNTIME_DIR/standin-orca.pid" 2>/dev/null)" != "$before" ] && ! linda_up'
[ -f "$XDG_RUNTIME_DIR/standin-orca.pid" ] && kill "$(cat "$XDG_RUNTIME_DIR/standin-orca.pid")" 2>/dev/null

# Only the stand-ins this test started, by their own process numbers.
linda -q
for f in "$XDG_RUNTIME_DIR"/standin-*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; done
if [ "$fails" -eq 0 ]; then echo "ALL PASSED"; else echo "FAILED: $fails"; exit 1; fi

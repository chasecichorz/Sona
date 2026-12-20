#!/usr/bin/env bash
# checks/login-screen-test.sh: the talking login screen (sona-tools/sona-login)
# takes a password typed before LightDM has asked for it. Its demo backend
# asks after SONA_LOGIN_DEMO_PROMPT_MS and, like LightDM, loses an answer given
# before the question; the password is typed both before and after it asks.
# Until December 20, 2026 one typed too early was lost, after "Checking".
#   login-screen-test.sh PATH/TO/sona-login SCRATCH-FOLDER
# Run inside dbus-run-session, with XDG_RUNTIME_DIR=SCRATCH/run and a hidden
# display :87 (flake.nix does). No Speech Dispatcher module is in its Python, so
# the screen says nothing aloud.
set -u
work=$2; cd "$work" || exit 1
python3 -c "import speechd" 2>/dev/null && { echo "speechd module present: refusing"; exit 1; }
[ "$XDG_RUNTIME_DIR" = "$work/run" ] || { echo "not private: refusing"; exit 1; }
Xvfb :87 -screen 0 1280x800x24 -nolisten tcp >"$work/xvfb.log" 2>&1 &
xpid=$!
sleep 2
failed=0
for delay in 100 4000; do
  for when in late early; do
    out=$work/out-$delay-$when.txt
    SONA_LOGIN_DEMO_PROMPT_MS=$delay python3 "$1" greeter --demo >"$out" 2>&1 &
    gpid=$!
    # From when its window is there (it may wait some seconds for its
    # voice helper first).
    for _ in $(seq 1 60); do
      [ -n "$(xdotool search --onlyvisible --name . 2>/dev/null)" ] && break
      sleep 0.5
    done
    if [ "$when" = early ]; then sleep 0.5; else sleep $(( delay / 1000 + 2 )); fi
    xdotool type --delay 60 sona
    xdotool key Return
    for _ in $(seq 1 30); do grep -q "DEMO logged in" "$out" && break; sleep 0.5; done
    if grep -q "DEMO logged in as sona" "$out"; then
      echo "ok   asks after $delay ms, typed $when: logged in"
    else
      echo "FAIL asks after $delay ms, typed $when"; tail -3 "$out"; failed=1
    fi
    kill "$gpid" 2>/dev/null; wait "$gpid" 2>/dev/null
  done
done
kill "$xpid"
exit $failed

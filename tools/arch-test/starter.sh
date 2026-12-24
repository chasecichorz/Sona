#!/bin/bash
# On a hidden test machine only (tools/test-arch.py): run.sh puts this on the installed system
# as /usr/local/sbin/sona-arch-test, started at each start by sona-arch-test.service. It runs
# the test's agent.sh from the SONATEST drive, so a later run of the test brings its own agent.
# Without that drive it does nothing.
for _ in $(seq 1 60); do [ -e /dev/disk/by-label/SONATEST ] && break; sleep 1; done
[ -e /dev/disk/by-label/SONATEST ] || exit 0
mkdir -p /run/sonatest
mountpoint -q /run/sonatest || mount -o ro LABEL=SONATEST /run/sonatest || exit 0
exec bash /run/sonatest/agent.sh

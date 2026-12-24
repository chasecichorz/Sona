#!/bin/bash
# On a hidden test machine only (tools/test-arch.py). Sona's Arch disc runs this file from the
# SONATEST drive when it is started with sona.test=1 (its sona-test.service). It waits for the
# live desktop, starts the installer (Calamares) as root and lets drive.py go through it as the
# live user would. Then it puts the test's starter on the new disk (sona-arch-test, below), so
# that the installed system runs agent.sh from the same drive at each start, and powers off.
# It came from the Arch packaging's own install test (tools/iso-test there).
echo "sona-test: waiting for the live desktop"
for _ in $(seq 1 120); do pgrep -u sona-live -f linda >/dev/null 2>&1 && break; sleep 2; done
sleep 20
xa=$(ls /home/sona-live/.Xauthority 2>/dev/null || ls /run/lightdm/sona-live/xauthority 2>/dev/null || true)
echo "sona-test: desktop up (xauthority: ${xa:-none}); starting Calamares"
uid=$(id -u sona-live)
export DISPLAY=:0 XAUTHORITY=$xa QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_ACCESSIBILITY=1
export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus
# The accessibility bus of the live session, for Calamares (root) to show itself on.
a11y=$(runuser -u sona-live -- env DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" dbus-send --session --print-reply=literal --dest=org.a11y.Bus /org/a11y/bus org.a11y.Bus.GetAddress 2>&1 | tr -d ' ')
echo "sona-test: accessibility bus: $a11y"
export AT_SPI_BUS_ADDRESS=$a11y
calamares -d > /tmp/calamares-test.log 2>&1 &
cal=$!
sleep 15
# Calamares' own progress, every 30 seconds, on the serial console.
( while sleep 30; do l=$(grep -a -E "Starting job|SONA-SAY|Installation failed|percent|ERROR" /root/.cache/calamares/session.log 2>/dev/null | tail -1); [ -n "$l" ] && echo "calamares: ${l:0:180}"; done ) &
runuser -u sona-live -- env DISPLAY=:0 XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
	python3 /run/sonatest/drive.py
rc=$?
echo "sona-test: drive.py exited $rc"
echo "sona-test: calamares running: $(kill -0 $cal 2>/dev/null && echo yes || echo no)"
if [ "$rc" != 0 ]; then
	grep -a -v "invalid interface\|GetLocalizedName" /tmp/calamares-test.log | grep -a -B60 "onInstallationFailed" | head -80 | sed 's/^/calamares-out: /'
	tail -40 /root/.cache/calamares/session.log 2>/dev/null | sed 's/^/calamares: /'
	echo "sona-test: FAILED"
	exit "$rc"
fi
part='' fstype=''
for p in /dev/vda?*; do
	t=$(blkid -p -o value -s TYPE "$p" 2>/dev/null)
	if [ "$t" = btrfs ] || [ "$t" = ext4 ]; then part=$p fstype=$t; break; fi
done
echo "installed: root file system $fstype on $part"
root=/run/sonatest-root
mkdir -p "$root"
# Calamares unmounts lazily, so the file system may still be in use read-write: mount it the same way.
if [ "$fstype" = btrfs ]; then mount -o subvol=@ "$part" "$root"; else mount "$part" "$root"; fi || { echo "sona-test: FAILED (the new system's disk does not mount)"; exit 1; }
# /etc/os-release is a link; one that starts with / points into the new disk, not this one.
osr=$root/etc/os-release
link=$(readlink "$osr")
[[ $link == /* ]] && osr=$root$link
# shellcheck disable=SC1090 # the new system's os-release
echo "installed: os-release: $(. "$osr"; echo "$PRETTY_NAME, ID=$ID")"
# The starter: it runs agent.sh from the SONATEST drive at each start, and does nothing on a
# computer without that drive.
install -Dm755 /run/sonatest/starter.sh "$root/usr/local/sbin/sona-arch-test"
install -Dm644 /run/sonatest/sona-arch-test.service "$root/etc/systemd/system/sona-arch-test.service"
mkdir -p "$root/etc/systemd/system/multi-user.target.wants"
ln -sf ../sona-arch-test.service "$root/etc/systemd/system/multi-user.target.wants/sona-arch-test.service"
echo "installed: test starter in place: $(ls "$root/etc/systemd/system/multi-user.target.wants/sona-arch-test.service")"
sync
umount "$root"
echo "sona-test: INSTALLED"
sync
sleep 3
exec systemctl poweroff

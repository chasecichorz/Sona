#!/bin/bash
# On a hidden test machine only (tools/test-arch.py). The installed system runs this from the
# SONATEST drive at each start, as root (starter.sh, sona-arch-test.service), and it does the
# next step, then powers the machine off for the test to start it again:
#   local   only when the test was given packages or a checkout's sona-tools: puts them in
#           place (packages: a repository of their own, first in pacman.conf, so an update keeps
#           them; sona-tools: put-tools.sh, again after every pacman run)
#   check   waits for the Sona desktop and Linda, then manager.py checks Sona Manager's pages
#           and updates the whole computer with its Updates category
#   after   the restart after the update: the desktop and Linda again, and Sona Manager must say
#           there is nothing left to install
#   drives  (instead of check and after, when the drive holds drives-mode: --drives) puts photos
#           on one of the two test drives, then manager.py drives uses it as it is and erases
#           and formats the other, in Sona Manager's Drives; both must be open, by fstab lines of
#           Sona Manager's, by UUID and with nofail
#   drives-after  the restart: both must open by themselves; manager.py drives-after stops
#           the second one, which must be closed and its line gone
# Each line it writes goes to the serial line, where the test reads it ("sona-arch-test: ...").
exec > >(tee -a /var/log/sona-arch-test.log > /dev/ttyS0) 2>&1
drive=/run/sonatest
state=/var/lib/sona-arch-test
user=tester
mkdir -p "$state"
say() { echo "sona-arch-test: $*"; }
finish() {
	say "BOOT DONE"
	# Time for the test to stop its recording before the sound card goes.
	sleep 15
	sync
	systemctl poweroff
	exit 0
}
fail() { say "FAIL: $*"; finish; }
report() {
	say "$1: os-release: $(. /etc/os-release; echo "$PRETTY_NAME, ID=$ID, ID_LIKE=${ID_LIKE:-}")"
	say "$1: kernel $(uname -r); $(pacman -Q linux sona sona-manager sona-desktop linda 2>&1 | grep -v '^warning:' | tr '\n' ';')"
}
failed_units() { systemctl --failed --no-legend --plain | awk '{print $1}' | sort | tr '\n' ' '; }
wait_network() {
	local server
	server=$(pacman-conf --repo core Server 2>/dev/null | head -1)
	for _ in $(seq 1 90); do
		curl -fsS -o /dev/null -m 10 "${server%%\$repo*}" 2>/dev/null && return 0
		sleep 2
	done
	return 1
}
# The Sona desktop with Linda, for the person the machine logs in automatically.
wait_desktop() {
	local i
	uid=$(id -u "$user") || return 1
	for i in $(seq 1 150); do
		[ -S "/run/user/$uid/bus" ] && pgrep -u "$user" -f linda >/dev/null && break
		sleep 2
	done
	pgrep -u "$user" -f linda >/dev/null || return 1
	xauth=
	for f in "/home/$user/.Xauthority" "/run/lightdm/$user/xauthority"; do
		[ -f "$f" ] && xauth=$f
	done
	say "desktop: Linda is running for $user after $((i * 2)) seconds (process $(pgrep -u "$user" -f linda | head -1))"
	say "desktop: programs: $(ps -u "$user" -o comm= | sort -u | tr '\n' ' ')"
	tail -n 3 "/home/$user/.local/state/sona/session.log" 2>/dev/null | sed 's/^/sona-arch-test: session.log: /'
}
as_user() {
	runuser -u "$user" -- env DISPLAY=:0 XAUTHORITY="$xauth" XDG_RUNTIME_DIR="/run/user/$uid" \
		DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" HOME="/home/$user" \
		SONA_TEST_PASSWORD=sonatest1 "$@"
}

first=check
[ -f "$drive/drives-mode" ] && first=drives
phase=$(cat "$state/next" 2>/dev/null)
if [ -z "$phase" ]; then
	phase=$first
	if [ -d "$drive/packages" ] || [ -d "$drive/offered" ] || [ -f "$drive/sona-tools.tar" ]; then phase=local; fi
fi
# The two test drives (tools/test-arch.py --drives), by their serial numbers.
data=$(readlink -f /dev/disk/by-id/virtio-SONADATA 2>/dev/null)
blank=$(readlink -f /dev/disk/by-id/virtio-SONABLANK 2>/dev/null)
sona_lines() { grep -A1 '^# Sona Manager, Disk Space, Drives: ' /etc/fstab | grep -v '^--$'; }
opened() {  # folder: says where it is open from, or fails
	local got
	got=$(findmnt -n -o SOURCE,FSTYPE --mountpoint "$1") || { say "FAIL: $1 is not open"; return 1; }
	say "drives: $1 is open: $got"
}
say "PHASE $phase"
case $phase in
local)
	report before
	if [ -d "$drive/packages" ]; then
		repo=$state/repo
		mkdir -p "$repo"
		cp "$drive"/packages/*.pkg.tar* "$repo/"
		repo-add -q "$repo/sona-test.db.tar.gz" "$repo"/*.pkg.tar.zst || fail "repo-add"
		chmod -R a+rX "$repo"
		# First of all repositories: pacman takes a package from the first one that has it.
		grep -q '^\[sona-test\]' /etc/pacman.conf ||
			awk -v r="$repo" '!done && /^\[/ && !/^\[options\]/ {print "[sona-test]\nSigLevel = Optional TrustAll\nServer = file://" r "\n"; done = 1} {print}' \
				/etc/pacman.conf > /tmp/pacman.conf && cat /tmp/pacman.conf > /etc/pacman.conf
		say "local: pacman.conf: $(grep -A2 '^\[sona-test\]' /etc/pacman.conf | tr '\n' ' ')"
		pacman -U --noconfirm "$repo"/*.pkg.tar.zst > /var/log/sona-arch-test-local.log 2>&1 ||
			{ tail -20 /var/log/sona-arch-test-local.log | sed 's/^/sona-arch-test: pacman: /'; fail "the local packages did not install"; }
		for f in "$repo"/*.pkg.tar.zst; do
			say "local: installed $(pacman -Qp "$f" 2>/dev/null)"
		done
	fi
	if [ -d "$drive/offered" ]; then
		# Offered as Sona's repository offers a new package: not installed now. Its address has
		# sonalinux.com/arch in it, so Sona Manager takes it for Sona's (sona_repo, and the
		# app updates look only there), and it is first, so the update takes from it too.
		offer=/var/lib/sona-arch-test/offer/sonalinux.com/arch
		mkdir -p "$offer"
		cp "$drive"/offered/*.pkg.tar* "$offer/"
		repo-add -q "$offer/sona-offer.db.tar.gz" "$offer"/*.pkg.tar.zst || fail "repo-add (offered)"
		chmod -R a+rX /var/lib/sona-arch-test
		grep -q '^\[sona-offer\]' /etc/pacman.conf ||
			awk -v r="$offer" '!done && /^\[/ && !/^\[options\]/ {print "[sona-offer]\nSigLevel = Optional TrustAll\nServer = file://" r "\n"; done = 1} {print}' \
				/etc/pacman.conf > /tmp/pacman.conf && cat /tmp/pacman.conf > /etc/pacman.conf
		say "local: pacman.conf: $(grep -A2 '^\[sona-offer\]' /etc/pacman.conf | tr '\n' ' ')"
		for f in "$offer"/*.pkg.tar.zst; do
			say "local: offered $(pacman -Qp "$f" 2>/dev/null)"
		done
	fi
	if [ -f "$drive/sona-tools.tar" ]; then
		mkdir -p "$state/sona-tools"
		tar -xf "$drive/sona-tools.tar" -C "$state/sona-tools" || fail "the checkout's sona-tools did not unpack"
		install -Dm755 "$drive/put-tools.sh" /usr/local/sbin/sona-test-put-tools
		mkdir -p /etc/pacman.d/hooks
		cat > /etc/pacman.d/hooks/zz-sona-test-put-tools.hook <<EOF
[Trigger]
Operation = Install
Operation = Upgrade
Type = Package
Target = *

[Action]
Description = Sona's Arch test: the checkout's sona-tools in place again (tools/test-arch.py)
When = PostTransaction
Exec = /usr/local/sbin/sona-test-put-tools $state/sona-tools
EOF
		/usr/local/sbin/sona-test-put-tools "$state/sona-tools" | sed 's/^/sona-arch-test: /'
		[ "${PIPESTATUS[0]}" = 0 ] || fail "the checkout's sona-tools could not be put in place"
	fi
	echo "$first" > "$state/next"
	finish
	;;
drives)
	report drives
	wait_desktop || fail "no Linda for $user after 5 minutes"
	say "MARK desktop"
	sleep 20
	[ -b "$data" ] && [ -b "$blank" ] || fail "the two test drives are not there ($data, $blank)"
	say "drives: the drive with photos is $data, the empty one $blank"
	for t in mkfs.ext4 mkfs.btrfs mkfs.exfat mkfs.ntfs ntfsck ntfsfix ntfs-3g; do
		say "drives: $t: $(command -v $t || echo missing)"
	done
	if [ ! -f "$state/drives-made" ]; then
		echo 'type=linux' | sfdisk -q -X gpt "$data" && udevadm settle &&
			mkfs.ext4 -q -L Photos "${data}1" && mkdir -p /mnt/sona-test &&
			mount "${data}1" /mnt/sona-test && mkdir -p /mnt/sona-test/Pictures &&
			echo meow > /mnt/sona-test/Pictures/cat.txt && chown -R "$user:" /mnt/sona-test &&
			umount /mnt/sona-test && wipefs -q -a "$blank" && udevadm settle ||
			fail "the test drives could not be made ready"
		touch "$state/drives-made"
	fi
	root_disk=/dev/$(lsblk -n -o PKNAME "$(findmnt -n -o SOURCE / | sed 's/\[.*//')" | head -1)
	out=$(/usr/bin/sona drive-erase "$root_disk" ext4 X size1 2>&1)
	case $out in *"runs from"*) say "drives: the drive the computer runs from is refused: $out" ;;
		*) say "FAIL: the drive the computer runs from was not refused: $out" ;; esac
	as_user env SONA_TEST_DATA="$data" SONA_TEST_BLANK="$blank" python3 -u "$drive/manager.py" drives
	rc=$?
	say "MARK manager-done"
	sona_lines | sed 's/^/sona-arch-test: drives: fstab: /'
	[ "$(sona_lines | grep -c '^UUID=.* nofail,')" = 2 ] || say "FAIL: there are not two lines of Sona Manager's in /etc/fstab, by UUID and with nofail"
	opened /media/Photos && [ "$(cat /media/Photos/Pictures/cat.txt)" = meow ] ||
		say "FAIL: the photos are not in /media/Photos"
	opened /media/Music && runuser -u "$user" -- touch /media/Music/mine ||
		say "FAIL: $user can't write in /media/Music"
	[ "$rc" = 0 ] || fail "Sona Manager (manager.py drives exited $rc)"
	echo drives-after > "$state/next"
	say "PASS: drives"
	finish
	;;
drives-after)
	report drives-after
	wait_desktop || fail "no Linda for $user after 5 minutes"
	say "MARK desktop"
	sleep 20
	ok=1
	opened /media/Photos || ok=0
	opened /media/Music || ok=0
	[ -f /media/Music/mine ] || { say "FAIL: what $user wrote in /media/Music is not there"; ok=0; }
	/usr/bin/sona drives | sed 's/^/sona-arch-test: drives: /'
	as_user env SONA_TEST_DATA="$data" SONA_TEST_BLANK="$blank" python3 -u "$drive/manager.py" drives-after
	rc=$?
	say "MARK manager-done"
	sona_lines | sed 's/^/sona-arch-test: drives: fstab: /'
	sona_lines | grep -q /media/Music && { say "FAIL: Music's line is still in /etc/fstab"; ok=0; }
	findmnt --mountpoint /media/Music > /dev/null && { say "FAIL: /media/Music is still open"; ok=0; }
	opened /media/Photos || ok=0
	[ "$rc" = 0 ] || fail "Sona Manager (manager.py drives-after exited $rc)"
	[ "$ok" = 1 ] || fail "the drives were not as they should be after the restart"
	echo finished > "$state/next"
	say "PASS: drives-after"
	finish
	;;
check | after)
	report "$phase"
	wait_network && say "network: up" || say "network: not up after 3 minutes"
	wait_desktop || fail "no Linda for $user after 5 minutes: $(ps -u "$user" -o comm= 2>/dev/null | sort -u | tr '\n' ' ')"
	say "MARK desktop"
	# Linda's own words at its start, before anything else is done.
	sleep 25
	say "failed units: $(failed_units)"
	failed_units > "$state/failed-$phase"
	if [ -f "$state/sona-tools/sona-tools/sona" ]; then
		/usr/local/sbin/sona-test-put-tools "$state/sona-tools" check | tail -3 | sed 's/^/sona-arch-test: /'
		[ "${PIPESTATUS[0]}" = 0 ] || say "FAIL: the checkout's sona-tools are no longer in place"
	fi
	if [ -d "$state/repo" ]; then
		for f in "$state"/repo/*.pkg.tar.zst; do
			want=$(pacman -Qp "$f" 2>/dev/null)
			got=$(pacman -Q "${want% *}" 2>/dev/null)
			[ "$want" = "$got" ] && say "local package in place: $got" || say "FAIL: the local package $want is now $got"
		done
	fi
	pacman -Q > "$state/packages-$phase"
	apps=
	[ "$phase" = check ] && [ -f "$drive/apps-first" ] && apps="apps-first"
	as_user python3 -u "$drive/manager.py" "$phase" $apps
	rc=$?
	say "MARK manager-done"
	if [ "$phase" = check ]; then
		pacman -Q > "$state/packages-updated"
		changed=$(comm -13 <(sort "$state/packages-check") <(sort "$state/packages-updated") | wc -l)
		say "update: $changed packages are new or have a new version"
		[ -f /var/log/sona-manager-catch-up.log ] &&
			sed 's/^/sona-arch-test: catch-up: /' /var/log/sona-manager-catch-up.log
		comm -13 <(sort "$state/packages-check") <(sort "$state/packages-updated") | grep -E '^(linux|linda|sona|sona-manager|sona-desktop|pacman|systemd|glibc|python|gtk3) ' |
			sed 's/^/sona-arch-test: update: now /'
		if [ "$rc" = 0 ]; then
			grep -E '^(error|warning):' /var/log/sona-manager-pacman.log 2>/dev/null | head -10 | sed 's/^/sona-arch-test: update: pacman said: /'
		else
			# What pacman meant to do, and why it stopped (Sona Manager keeps its words here):
			# first its questions and its list of packages, with any "[removal]", from every try,
			# which the end of the log no longer shows; then the end.
			grep -E '^(::|Packages \(|error:|warning:)|\[removal\]|are in conflict' /var/log/sona-manager-pacman.log 2>/dev/null |
				grep -v -E '^:: (Retrieving|Running|Processing|Proceed|Synchronizing|Starting)' | head -30 | cut -c1-1500 |
				sed 's/^/sona-arch-test: update: pacman asked: /'
			grep -v -E '^(downloading|checking|loading|\(|  )' /var/log/sona-manager-pacman.log 2>/dev/null | tail -40 |
				sed 's/^/sona-arch-test: update: pacman said: /'
		fi
	else
		new=$(comm -13 <(tr ' ' '\n' < "$state/failed-check" | sort) <(tr ' ' '\n' < "$state/failed-after" | sort) | tr '\n' ' ')
		[ -n "${new// /}" ] && say "after: units that failed only after the update: $new"
	fi
	[ "$rc" = 0 ] || fail "Sona Manager (manager.py $phase exited $rc)"
	if [ "$phase" = check ]; then echo after > "$state/next"; else echo finished > "$state/next"; fi
	say "PASS: $phase"
	finish
	;;
*)
	say "nothing left to do"
	finish
	;;
esac

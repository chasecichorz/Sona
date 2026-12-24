#!/bin/bash
# On a hidden test machine only (tools/test-arch.py --sona-tools): puts a Sona checkout's
# programs in place of the installed files that were made from them, so that the checks run
# that checkout's Sona Manager, Sona desktop and the rest.
#
#   put-tools.sh FOLDER          put them in place (also run by a pacman hook after every
#                                install and update, so that an update does not undo it)
#   put-tools.sh FOLDER check    only say whether they are all still in place (exit 1 if not)
#
# FOLDER holds the checkout's sona-tools folder, installer/sona-hardware.py and
# team-software/catalog.json. A file goes over an installed file of the same name from a
# package of Sona's own repository ([sona]), in /usr/bin, /usr/lib/sona-NAME, /usr/share/sona,
# the GSettings schemas or the menu's entries, and never over a link. The installed file's first
# line is kept when both start with "#!" (the packages give Python its -IB there). Other
# changes the packaging makes when it builds a file are not made again.
set -u
src=${1:?say which folder}
check=${2:-}
mapfile -t pkgs < <(comm -12 <(pacman -Slq sona 2>/dev/null | sort -u) <(pacman -Qq | sort -u))
[ "${#pkgs[@]}" -gt 0 ] || { echo "put-tools: no package from [sona] is installed"; exit 1; }
list=$(mktemp)
pacman -Qlq "${pkgs[@]}" 2>/dev/null |
	grep -E '^/usr/(bin|lib/sona-[^/]+|share/sona|share/glib-2.0/schemas|share/applications)/[^/]+$' > "$list"
put=0 same=0 differ=0 schemas=0
place() {  # the checkout's file, the installed file
	local from=$1 to=$2 tmp first_from first_to
	[ -f "$to" ] && [ ! -L "$to" ] || return 0
	tmp=$(mktemp "$to.sona-test.XXXXXX")
	first_from=$(head -n1 "$from")
	first_to=$(head -n1 "$to")
	if [[ $first_from == '#!'* && $first_to == '#!'* ]]; then
		{ printf '%s\n' "$first_to"; tail -n +2 "$from"; } > "$tmp"
	else
		cat "$from" > "$tmp"
	fi
	if cmp -s "$tmp" "$to"; then
		same=$((same + 1))
		rm -f "$tmp"
		return 0
	fi
	if [ -n "$check" ]; then
		echo "put-tools: not in place: $to"
		differ=$((differ + 1))
		rm -f "$tmp"
		return 0
	fi
	chmod --reference="$to" "$tmp"
	mv -f "$tmp" "$to"
	echo "put-tools: $to (from ${from#"$src"/})"
	put=$((put + 1))
	[[ $to == *.gschema.xml ]] && schemas=1
	return 0
}
for from in "$src"/sona-tools/*; do
	[ -f "$from" ] || continue
	name=${from##*/}
	while IFS= read -r to; do
		place "$from" "$to"
	done < <(awk -F/ -v n="$name" '$NF == n' "$list")
done
# Two that the package names differently.
[ -f "$src/installer/sona-hardware.py" ] && grep -qx /usr/lib/sona-manager/sona_hardware.py "$list" &&
	place "$src/installer/sona-hardware.py" /usr/lib/sona-manager/sona_hardware.py
[ -f "$src/team-software/catalog.json" ] && grep -qx /usr/lib/sona-manager/team.json "$list" &&
	place "$src/team-software/catalog.json" /usr/lib/sona-manager/team.json
rm -f "$list"
if [ -n "$check" ]; then
	echo "put-tools: $same files in place, $differ not"
	[ "$differ" = 0 ]
	exit
fi
[ "$schemas" = 1 ] && glib-compile-schemas /usr/share/glib-2.0/schemas
echo "put-tools: $put files put in place, $same were the same already"

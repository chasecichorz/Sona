#!/usr/bin/env bash
# sync-mirrors.sh: brings Sona's mirrors in github.com/sona-linux up to date
# from their upstreams. The mirrors and their upstreams are listed in
# tools/mirrors.conf, which also says why Sona has them.
#
#   tools/sync-mirrors.sh            sync every mirror
#   tools/sync-mirrors.sh NAME...    sync only these
#   tools/sync-mirrors.sh --dry-run  say what would be pushed, push nothing
#
# What it does, for a git mirror:
#   - a branch upstream that the mirror lacks is added;
#   - a branch the mirror has is moved on only by a fast-forward (the
#     mirror's commit is an ancestor of upstream's);
#   - a branch where the two have gone different ways, or where the mirror
#     is ahead, is left as it is and reported;
#   - a tag upstream that the mirror lacks is added; a tag that points
#     elsewhere in the mirror is left and reported.
# For a release mirror: if the version a recipe names has no copy yet, the
# file is downloaded from upstream, checked against the recipe's hash, and
# put in a new release with the same tag. A file that does not match is
# not copied, and is reported.
#
# It never force-pushes, never deletes a branch, tag, release or file, and
# never pushes --mirror. Branches and tags only in a mirror (such as the
# linda fork's ubuntu/build-and-test) are never touched.
#
# Pushing uses gh's login: on a developer's computer "gh auth login", in
# GitHub Actions the GH_TOKEN environment variable
# (.github/workflows/sync-mirrors.yml says which token).
#
# Exit status: 0 when every mirror is up to date or was brought up to date,
# 1 when something was skipped or failed (the summary at the end says what).
#
# A new mirror (once, by hand, into a new and empty repository only):
#   gh repo create sona-linux/NAME --public \
#     --description "Mirror of UPSTREAM, for Sona. Kept in sync from upstream."
#   git clone --mirror UPSTREAM NAME.git
#   (drop refs/pull/* from NAME.git: GitHub refuses them)
#   git -C NAME.git push --mirror https://github.com/sona-linux/NAME.git
#   gh repo edit sona-linux/NAME --default-branch UPSTREAM'S-DEFAULT
# then add its line to tools/mirrors.conf. A release mirror: a repository
# NAME-releases with a README that says where the files come from and under
# which terms, then a "release" line here; the next run copies the file.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
conf=$here/tools/mirrors.conf
org=sona-linux
cache=${SONA_MIRROR_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/sona-mirrors}

dry=0
only=()
for a in "$@"; do
	case $a in
		--dry-run) dry=1 ;;
		-h|--help) sed -n '2,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
		-*) echo "sync-mirrors: unknown option $a" >&2; exit 2 ;;
		*) only+=("$a") ;;
	esac
done

command -v gh >/dev/null || { echo "sync-mirrors: needs gh (GitHub's command line)" >&2; exit 2; }
gh auth status >/dev/null 2>&1 || { echo "sync-mirrors: gh is not logged in (gh auth login, or GH_TOKEN)" >&2; exit 2; }
mkdir -p "$cache"

# git, with gh's login for github.com, and never asking on a terminal.
g() {
	GIT_TERMINAL_PROMPT=0 git -c credential.helper= \
		-c 'credential.https://github.com.helper=!gh auth git-credential' "$@"
}
nixc() { nix --extra-experimental-features 'nix-command flakes' "$@"; }

problems=()
problem() { echo "  SKIPPED: $*"; problems+=("$*"); }
wanted() {
	[ ${#only[@]} -eq 0 ] && return 0
	local n; for n in "${only[@]}"; do [ "$n" = "$1" ] && return 0; done
	return 1
}

sync_git() {
	local name=$1 upstream=$2 branches=${3:-all}
	local dir=$cache/$name.git mirror=https://github.com/$org/$name.git
	echo "== $name (from $upstream)"
	[ -d "$dir" ] || git init -q --bare "$dir"
	# Local copies only, under names of their own: refs/up/* is upstream,
	# refs/mi/* the mirror. Pruning here tidies this cache, nothing else.
	if ! g -C "$dir" fetch -q --prune --no-tags "$upstream" \
		'+refs/heads/*:refs/up/heads/*' '+refs/tags/*:refs/up/tags/*'; then
		problem "$name: could not fetch upstream $upstream"; return
	fi
	if ! g -C "$dir" fetch -q --prune --no-tags "$mirror" \
		'+refs/heads/*:refs/mi/heads/*' '+refs/tags/*:refs/mi/tags/*'; then
		problem "$name: could not fetch the mirror $mirror"; return
	fi

	local specs=() b up mi t
	local list
	if [ "$branches" = all ]; then
		list=$(git -C "$dir" for-each-ref --format='%(refname:lstrip=3)' refs/up/heads)
	else
		list=$(tr ',' '\n' <<<"$branches")
	fi
	while read -r b; do
		[ -n "$b" ] || continue
		up=$(git -C "$dir" rev-parse -q --verify "refs/up/heads/$b^{commit}") ||
			{ problem "$name: upstream has no branch $b"; continue; }
		mi=$(git -C "$dir" rev-parse -q --verify "refs/mi/heads/$b^{commit}") || mi=
		if [ -z "$mi" ]; then
			echo "  new branch $b"; specs+=("refs/up/heads/$b:refs/heads/$b")
		elif [ "$mi" = "$up" ]; then
			:
		elif git -C "$dir" merge-base --is-ancestor "$mi" "$up"; then
			echo "  branch $b: fast-forward $(git -C "$dir" rev-list --count "$mi..$up") commits"
			specs+=("refs/up/heads/$b:refs/heads/$b")
		elif git -C "$dir" merge-base --is-ancestor "$up" "$mi"; then
			problem "$name: branch $b is ahead of upstream in the mirror; left as it is"
		else
			problem "$name: branch $b has gone a different way from upstream; left as it is"
		fi
	done <<<"$list"

	if [ "$branches" = all ]; then
		while read -r t; do
			[ -n "$t" ] || continue
			up=$(git -C "$dir" rev-parse -q --verify "refs/up/tags/$t") || continue
			mi=$(git -C "$dir" rev-parse -q --verify "refs/mi/tags/$t") || mi=
			if [ -z "$mi" ]; then
				echo "  new tag $t"; specs+=("refs/up/tags/$t:refs/tags/$t")
			elif [ "$mi" != "$up" ]; then
				problem "$name: tag $t points elsewhere in the mirror; left as it is"
			fi
		done < <(git -C "$dir" for-each-ref --format='%(refname:lstrip=3)' refs/up/tags)
	fi

	if [ ${#specs[@]} -eq 0 ]; then echo "  up to date"; return; fi
	if [ $dry -eq 1 ]; then echo "  (dry run: nothing pushed)"; return; fi
	# Plain refspecs: no "+" (no force), none starting with ":" (no
	# delete), no --mirror, no --prune. GitHub refuses a push that is not a
	# fast-forward, too.
	local s
	for s in "${specs[@]}"; do
		case $s in +*|:*) echo "sync-mirrors: refusing refspec $s" >&2; exit 3 ;; esac
	done
	# In groups, so that a big first push stays within GitHub's limits.
	local i
	for ((i = 0; i < ${#specs[@]}; i += 50)); do
		if ! g -C "$dir" push -q "$mirror" "${specs[@]:i:50}"; then
			problem "$name: a push was refused (see above)"
		fi
	done
	echo "  pushed ${#specs[@]} refs"
}

# The SRI sha256 of a download, made the way the recipe's fetcher makes it.
hash_of() {
	local file=$1 kind=$2 tmp root
	case $kind in
		file) nixc hash file --sri --type sha256 "$file" ;;
		unpack)
			# fetchzip: unpacked, and a single top folder taken off.
			tmp=$(mktemp -d)
			unzip -qq "$file" -d "$tmp/u" || { rm -rf "$tmp"; return 1; }
			root=$tmp/u
			if [ "$(find "$tmp/u" -mindepth 1 -maxdepth 1 | wc -l)" -eq 1 ] &&
				[ -d "$(find "$tmp/u" -mindepth 1 -maxdepth 1)" ]; then
				root=$(find "$tmp/u" -mindepth 1 -maxdepth 1)
			fi
			nixc hash path --sri --type sha256 "$root"
			chmod -R u+w "$tmp"; rm -rf "$tmp" ;;
		*) return 1 ;;
	esac
}

sync_release() {
	local name=$1 recipe=$2 tagt=$3 urlt=$4 kind=$5
	local repo=$org/$name
	echo "== $name (release files for $recipe)"
	local version want tag url file tmp got
	version=$(sed -n 's/^ *version = "\([^"]*\)";.*/\1/p' "$here/$recipe" | head -1)
	[ -n "$version" ] || { problem "$name: no version in $recipe"; return; }
	# The hash just after the recipe's own address for this mirror.
	want=$(awk -v m="github.com/$repo/" 'index($0, m) { found = 1 }
		found && match($0, /sha256-[A-Za-z0-9+\/=]+/) { print substr($0, RSTART, RLENGTH); exit }' \
		"$here/$recipe")
	[ -n "$want" ] || { problem "$name: $recipe does not download from github.com/$repo"; return; }
	tag=${tagt//@VERSION@/$version}
	url=${urlt//@VERSION@/$version}
	file=${url##*/}
	if gh release view "$tag" -R "$repo" --json assets -q '.assets[].name' 2>/dev/null | grep -qxF "$file"; then
		echo "  $file $version is there"; return
	fi
	echo "  copying $file $version"
	if [ $dry -eq 1 ]; then echo "  (dry run: nothing copied)"; return; fi
	tmp=$(mktemp -d)
	if ! curl -fsSL --retry 3 -o "$tmp/$file" "$url"; then
		rm -rf "$tmp"; problem "$name: could not download $url"; return
	fi
	got=$(hash_of "$tmp/$file" "$kind")
	if [ "$got" != "$want" ]; then
		rm -rf "$tmp"
		problem "$name: $file from upstream has hash $got, but $recipe says $want; not copied"
		return
	fi
	local notes="$file of version $version, unchanged, from $url (hash $want, as in Sona's $recipe)."
	if gh release view "$tag" -R "$repo" >/dev/null 2>&1; then
		gh release upload "$tag" "$tmp/$file" -R "$repo" || problem "$name: upload to $tag failed"
	else
		gh release create "$tag" "$tmp/$file" -R "$repo" --title "$version" --notes "$notes" ||
			problem "$name: making release $tag failed"
	fi
	rm -rf "$tmp"
}

while read -r -u 3 kind name rest; do
	case $kind in ''|\#*) continue ;; esac
	wanted "$name" || continue
	read -r -a f <<<"$rest"
	case $kind in
		git) sync_git "$name" "${f[0]}" "${f[1]:-all}" ;;
		release) sync_release "$name" "${f[0]}" "${f[1]}" "${f[2]}" "${f[3]}" ;;
		*) problem "mirrors.conf: unknown kind $kind" ;;
	esac
done 3<"$conf"

echo
if [ ${#problems[@]} -eq 0 ]; then
	echo "sync-mirrors: every mirror is up to date."
	exit 0
fi
echo "sync-mirrors: ${#problems[@]} things need a person:"
printf ' - %s\n' "${problems[@]}"
exit 1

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
# For a release mirror: if the version Sona has (program-versions.json) or
# upstream's newest one has no copy yet, the file is downloaded from
# upstream, checked, and put in a new release with the same tag. A file that
# does not match its checksum is not copied, and is reported.
#
# It never force-pushes, never deletes a branch, tag, release or file, and
# never pushes --mirror. Branches and tags only in a mirror (such as the
# linda fork's ubuntu/build-and-test) are never touched.
#
# A timer on Chase's computer runs it twice a day, before and after the
# daily version refresh (.github/workflows/refresh-versions.yml), which then
# finds what is new. Pushing uses gh's login: on a developer's computer "gh
# auth login", in GitHub Actions the GH_TOKEN environment variable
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

# The checksum of a download, written the way it is compared with.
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
		github) echo "sha256:$(sha256sum < "$file" | cut -d' ' -f1)" ;;
		*) return 1 ;;
	esac
}

# What program-versions.json says of a program: its version, or its hash.
says() {
	# shellcheck disable=SC2016
	SONA_FILE=$here/program-versions.json SONA_PROGRAM=$1 SONA_FIELD=$2 \
		nixc eval --impure --raw --expr 'with builtins;
			(fromJSON (readFile (getEnv "SONA_FILE"))).${getEnv "SONA_PROGRAM"}.${getEnv "SONA_FIELD"}'
}

# Upstream's newest release that has the file: its version, and GitHub's own
# checksum of the file. Drafts, pre-releases and versions that are not plain
# numbers don't count.
newest_release() {
	local tagt=$1 urlt=$2 upstream asked tag file digest version url
	upstream=${urlt#https://github.com/}
	upstream=${upstream%%/releases/*}
	# The one upstream calls its latest, and the last ones it made: the
	# latest may lack the file, or be missing among many previews (Codex has
	# dozens for each release).
	for asked in releases/latest "releases?per_page=30"; do
		# shellcheck disable=SC2016
		gh api "repos/$upstream/$asked" --jq '(if type == "array" then .[] else . end)
			| select((.draft or .prerelease) | not)
			| .tag_name as $tag | .assets[] | [$tag, .name, .digest // "none"] | @tsv' 2>/dev/null
	done |
		while IFS=$'\t' read -r tag file digest; do
			version=${tag#"${tagt%%@VERSION@*}"}
			[[ $version =~ ^[0-9]+(\.[0-9]+)*$ ]] || continue
			[ "$tag" = "${tagt//@VERSION@/$version}" ] || continue
			url=${urlt//@VERSION@/$version}
			[ "$file" = "${url##*/}" ] && echo "$version $digest"
		done | sort -V | tail -1
}

# Puts one version's file into the mirror, if it is not there yet and has the
# checksum it should have.
copy_release() {
	local name=$1 version=$2 want=$3 kind=$4 tag=${5//@VERSION@/$2} url=${6//@VERSION@/$2}
	local repo=$org/$name file=${url##*/} tmp got
	# (Not grep -q: it stops reading at the first match, and with pipefail
	# gh's broken pipe then counts as "not there".)
	if gh release view "$tag" -R "$repo" --json assets -q '.assets[].name' 2>/dev/null | grep -xF "$file" >/dev/null; then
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
		problem "$name: $file $version from upstream is $got, but should be $want; not copied"
		return
	fi
	local notes="$file of version $version, unchanged, from $url ($want)."
	if gh release view "$tag" -R "$repo" >/dev/null 2>&1; then
		gh release upload "$tag" "$tmp/$file" -R "$repo" || problem "$name: upload to $tag failed"
	else
		gh release create "$tag" "$tmp/$file" -R "$repo" --title "$version" --notes "$notes" ||
			problem "$name: making release $tag failed"
	fi
	rm -rf "$tmp"
}

sync_release() {
	local name=$1 program=$2 tagt=$3 urlt=$4 kind=$5 version want newest checksum
	echo "== $name (release files of $program)"
	if ! version=$(says "$program" version) || ! want=$(says "$program" hash); then
		problem "$name: program-versions.json has no version and hash of $program"; return
	fi
	copy_release "$name" "$version" "$want" "$kind" "$tagt" "$urlt"
	read -r newest checksum <<<"$(newest_release "$tagt" "$urlt")"
	if [ -z "$newest" ]; then
		problem "$name: upstream's releases could not be read, or none has the file"; return
	fi
	if [ "$newest" != "$version" ] && [ "$(printf '%s\n' "$version" "$newest" | sort -V | tail -1)" = "$newest" ]; then
		copy_release "$name" "$newest" "$checksum" github "$tagt" "$urlt"
	fi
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

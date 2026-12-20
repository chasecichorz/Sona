#!/usr/bin/env bash
# checks/voice-chat-test.sh: Sona Voice Chat (voice-chat/sona-voice-chat),
# with stand-ins for barnard and getent and a private home folder.
#
#     bash checks/voice-chat-test.sh [FOLDER]
#
# It proves: the first start puts Sona's starting settings in
# ~/.barnard.toml with the person's own name, no certificate and no one
# else's name; Barnard is started on Sona's server; a .barnard.toml the
# person already has is never changed; a file of their own with no name
# gets their account's name for this start only.
# The checks are strings run by eval, on purpose.
# shellcheck disable=SC2016,SC2034
set -u
top=$(cd "${1:-$(dirname "$0")/..}" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/bin" "$scratch/home"
# (No /usr/bin/env in Nix's build sandbox: the stand-ins name bash itself.)
shell=$(command -v bash)
cat > "$scratch/bin/barnard" <<STAND
#!$shell
printf '%s\n' "\$@" > "\$HOME/barnard-args"
STAND
cat > "$scratch/bin/getent" <<STAND
#!$shell
echo "tester:x:1000:100:Test Person,,,:/home/tester:/bin/bash"
STAND
chmod +x "$scratch/bin/"*
failed=0
check() {
    if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; failed=1; fi
}
run() {
    HOME="$scratch/home" PATH="$scratch/bin:$PATH" SONA_VOICE_TEMPLATE="$top/voice-chat/barnard.toml" \
        bash "$top/voice-chat/sona-voice-chat"
}
config="$scratch/home/.barnard.toml"
args="$scratch/home/barnard-args"

run
check "the first start makes .barnard.toml" '[ -f "$config" ]'
check "with the person's own name" 'grep -qx "Username = '"'"'Test Person'"'"'" "$config"'
check "and no one else's name, certificate or saved people" \
    '! grep -v "^#" "$config" | grep -q -i -E "chase|^Certificate|Servers"'
check "with Sona's server and keys" 'grep -q "sonalinux.com:64738" "$config" && grep -q "Talk = '"'"'ctrl_t'"'"'" "$config"'
check "the name is before the key settings" \
    '[ "$(grep -n "^Username" "$config" | cut -d: -f1)" -lt "$(grep -n "^\[Hotkeys\]" "$config" | cut -d: -f1)" ]'
check "Barnard starts on Sona's server" '[ "$(head -2 "$args" | tr "\n" " ")" = "-server sonalinux.com:64738 " ]'
check "with the name from the file (no -username)" '! grep -qx -- "-username" "$args"'

printf "DefaultServer = 'example.org:64738'\nUsername = 'Mine'\n" > "$config"
before=$(sha256sum "$config")
run
check "a .barnard.toml of the person's own is never changed" '[ "$(sha256sum "$config")" = "$before" ]'
check "Sona Voice Chat still goes to Sona's server" 'grep -qx "sonalinux.com:64738" "$args"'

printf "DefaultServer = 'example.org:64738'\nUsername = ''\n" > "$config"
run
check "a file with no name gets the account's name for this start" \
    '[ "$(tail -2 "$args" | tr "\n" "|")" = "-username|Test Person|" ]'
check "and the file stays as it was" 'grep -qx "Username = '"''"'" "$config"'

exit $failed

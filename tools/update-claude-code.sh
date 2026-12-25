#!/usr/bin/env bash
# Brings claude-code.json up to the newest Claude Code.
#
# Sona follows NixOS's stable branch, where Claude Code moves only now
# and then (2.1.331 for weeks in December 2026, while 2.1.358 was out).
# NixOS's own recipe for it takes its version list as a setting, so Sona
# keeps that list here, in claude-code.json, and sona.nix hands it over.
# The daily version refresh (.github/workflows/refresh-versions.yml) runs
# this, builds Claude Code with the result, and merges it by itself.
#
# The list is Anthropic's own release list (manifest.zst.json), from the
# same address NixOS's recipe downloads Claude Code from. It holds the
# version and the fingerprint of each download, so a download that does
# not match it is refused when it is built.
#
#   tools/update-claude-code.sh           the newest version
#   tools/update-claude-code.sh 2.1.358   that version
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

base=https://downloads.claude.ai/claude-code-releases
version="${1:-$(curl -fsSL "$base/latest")}"
old="$(python3 -c 'import json; print(json.load(open("claude-code.json"))["version"])')"

if [ "$version" = "$old" ]; then
  echo "update-claude-code: Claude Code is already $old, the newest."
  exit 0
fi

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
curl -fsSL "$base/$version/manifest.zst.json" -o "$tmp"

# Only a list for this very version, with a Linux download in it.
python3 - "$tmp" "$version" <<'EOF'
import json, re, sys
m = json.load(open(sys.argv[1]))
assert m["version"] == sys.argv[2], f"the list is for {m['version']}, not {sys.argv[2]}"
for p in ("linux-x64", "linux-arm64"):
    e = m["platforms"][p]
    assert re.fullmatch(r"[0-9a-f]{64}", e["checksum"]), f"no fingerprint for {p}"
    assert e["binary"], f"no download for {p}"
EOF

mv "$tmp" claude-code.json
chmod 644 claude-code.json
trap - EXIT
echo "update-claude-code: Claude Code $old → $version"

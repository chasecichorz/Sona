#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ] || [[ ! $1 =~ ^[A-Za-z][A-Za-z0-9-]{0,14}$ ]]; then
    echo "Usage: vmctl-view VM-NAME" >&2
    exit 2
fi
if [ "$(id -u)" -eq 0 ] || [ -z "${XDG_RUNTIME_DIR:-}" ]; then
    echo "Run vmctl-view from your own desktop account. It asks for administrator permission."
    exit 1
fi

# The connection file contains a password. The desktop viewer runs as the
# signed-in user and can read this private temporary file.
connection=$(mktemp "$XDG_RUNTIME_DIR/vmctl.XXXXXXXX.vv")
trap 'rm -f "$connection"' EXIT
/run/wrappers/bin/sudo @vmctl@ viewer "$1" --print |
    sed -n '/^\[virt-viewer\]$/,$p' > "$connection"
if [ ! -s "$connection" ]; then
    echo "vmctl did not return a connection file for $1." >&2
    exit 1
fi
@remoteViewer@ "$connection"

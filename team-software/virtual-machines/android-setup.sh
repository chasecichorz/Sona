#!/usr/bin/env bash
if [ "$(id -u)" -eq 0 ]; then
    echo "Run android-setup from your own desktop account. It asks for your password when needed."
    exit 1
fi
if [ -z "${DISPLAY:-}" ] || [ -z "${XDG_RUNTIME_DIR:-}" ]; then
    echo "Open Android Setup from your Sona desktop."
    exit 1
fi
admin() { /run/wrappers/bin/sudo @admin@ "$@"; }

# Avoid racing a second setup in the same account.
exec 9>"$XDG_RUNTIME_DIR/sona-android-setup.lock"
if ! flock -n 9; then
    echo "Android Setup is already running."
    exit 1
fi

echo "Preparing Android. The first setup downloads the Android image."
admin prepare
@start@
echo "Waiting for Android to boot."
admin wait

install_app() {
    local check=$1 apk=$2 name=$3
    if admin "$check"; then
        return 0
    fi
    echo "Installing $name."
    waydroid app install "$apk"
    for _ in {1..20}; do
        admin "$check" && return 0
        sleep 1
    done
    echo "$name did not install. Check the Android window for a prompt, then run Android Setup again." >&2
    exit 1
}

install_app has-voice @espeak@ "eSpeak"
install_app has-reader @backtalk@ "BackTalk"
echo "Turning on BackTalk."
admin configure
echo "Android is ready. Use Android from the Main Menu to open it again."
spd-say "Android is ready." 2>/dev/null || true

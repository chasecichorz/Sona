#!/usr/bin/env bash
case "${1:-}" in
    "") image=android17 ;;
    --standard) image=standard ;;
    -h|--help) echo "Usage: android-setup [--standard]"
              echo "Use --standard on first setup to use Waydroid's standard Android image."
              exit 0 ;;
    *) echo "Usage: android-setup [--standard]" >&2; exit 2 ;;
esac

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
admin prepare "$image"
@start@
echo "Waiting for Android to boot."
admin wait

admin install-voice
admin install-reader
echo "Turning on BackTalk."
admin configure
echo "Android is ready. Use Android from the Main Menu to open it again."
spd-say "Android is ready." 2>/dev/null || true

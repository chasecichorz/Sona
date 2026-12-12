#!/usr/bin/env bash
say() {
    echo "$1"
    spd-say "$1" 2>/dev/null || true
}
if [ ! -r /var/lib/waydroid/waydroid.cfg ]; then
    say "Set up Android first. Open Android Setup from the Main Menu."
    exit 1
fi
if [ -z "${DISPLAY:-}" ] || [ -z "${XDG_RUNTIME_DIR:-}" ]; then
    say "Open Android from your Sona desktop."
    exit 1
fi
pulse=${PULSE_RUNTIME_PATH:-$XDG_RUNTIME_DIR/pulse}
if [ ! -S "$pulse/native" ]; then
    say "Android needs your desktop audio service. Check pipewire-pulse.socket and try again."
    exit 1
fi
unit=sona-waydroid-window.service
if systemctl --user is-active --quiet "$unit"; then
    say "Android is already open."
    exit 0
fi
if waydroid status 2>/dev/null | grep -Eq '^Session:[[:space:]]+RUNNING$'; then
    say "Android is already running in another window or session."
    exit 1
fi
# Use a different socket each time so a stale Weston socket cannot be
# mistaken for a window that is ready.
socket="sona-android-$$"
if systemd-run --user --collect --quiet --unit="$unit" \
    --setenv="DISPLAY=$DISPLAY" --setenv="XAUTHORITY=${XAUTHORITY:-$HOME/.Xauthority}" \
    --setenv="WAYLAND_DISPLAY=$socket" --setenv="XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR" \
    --setenv="PULSE_RUNTIME_PATH=$pulse" \
    @window@; then
    say "Starting Android."
else
    say "Android could not start. Read the log with journalctl --user -u sona-waydroid-window."
    exit 1
fi

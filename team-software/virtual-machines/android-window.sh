#!/usr/bin/env bash
# Runs in a service in the signed-in account. Weston and the Waydroid
# session stop together, including when the service is stopped explicitly.
weston --backend=x11 --shell=kiosk --socket="$WAYLAND_DISPLAY" --width=1280 --height=800 &
weston_pid=$!
session_ready() {
    waydroid status 2>/dev/null | grep -Fqx $'Wayland display:\t'"$WAYLAND_DISPLAY"
}
trap 'if session_ready; then waydroid session stop || true; fi
      kill "$weston_pid" 2>/dev/null || true' EXIT
trap 'exit 0' HUP INT TERM
for _ in {1..50}; do
    [ -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ] && break
    kill -0 "$weston_pid" 2>/dev/null || exit 1
    sleep .2
done
if [ ! -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]; then
    echo "Android's display could not start." >&2
    exit 1
fi
waydroid show-full-ui &
# Wait for the session to register before monitoring it. A removed
# package or stopped container should also close the nested display.
for _ in {1..60}; do
    if session_ready; then
        while kill -0 "$weston_pid" 2>/dev/null && session_ready; do sleep 2; done
        exit 0
    fi
    kill -0 "$weston_pid" 2>/dev/null || exit 0
    sleep 2
done
echo "The Android session could not start." >&2
exit 1

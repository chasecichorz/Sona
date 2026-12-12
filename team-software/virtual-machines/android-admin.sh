#!/usr/bin/env bash
# The host image and Android package manager use Waydroid's administrator
# interface. The window itself always runs in the signed-in account.
if [ "$(id -u)" -ne 0 ] || [[ ! ${SUDO_UID:-} =~ ^[1-9][0-9]*$ ]]; then
    echo "Android Setup asks an administrator for permission."
    exit 1
fi

session_uid() {
    waydroid status 2>/dev/null | sed -nE 's/^Session user:[[:space:]].*\(([0-9]+)\)$/\1/p'
}

container_shell() {
    local limit=$1; shift
    if [ "$(session_uid)" != "$SUDO_UID" ]; then
        echo "Open Android from your own Sona account first." >&2
        return 1
    fi
    timeout "$limit" waydroid shell -- "$@" | tr -d '\r'
}

ashell() { container_shell 15 "$@"; }

install_app() {
    local package=$1 apk=$2 name=$3 size result
    if ashell pm path "$package" | grep -q '^package:'; then
        return 0
    fi
    echo "Installing $name."
    # The Android 17 image's Waydroid app service cannot install APKs.
    # Stream the pinned APK to Android's own package manager instead.
    size=$(stat -c '%s' "$apk")
    result=$(container_shell 90 pm install -r -S "$size" - < "$apk")
    if ! grep -qx Success <<< "$result" ||
        ! ashell pm path "$package" | grep -q '^package:'; then
        echo "$name did not install." >&2
        echo "$result" >&2
        return 1
    fi
}

images_ready() {
    local cfg=/var/lib/waydroid/waydroid.cfg dir
    [ -s "$cfg" ] || return 1
    dir=$(sed -nE 's/^[[:space:]]*images_path[[:space:]]*=[[:space:]]*//p' "$cfg")
    dir=${dir:-/var/lib/waydroid/images}
    [ -s "$dir/system.img" ] && [ -s "$dir/vendor.img" ]
}

case "${1:-}" in
    prepare)
        install -d -m 700 /run/sona-waydroid
        exec 9>/run/sona-waydroid/image.lock
        flock 9
        if images_ready; then
            echo "Using the Android image already on this computer."
            exit 0
        fi
        case "${2:-}" in
            android17)
                ota=https://waydroid-atv.github.io/ota/a17-qpr0
                echo "Downloading Android 17. This can take several minutes."
                waydroid init -c "$ota/system" -v "$ota/vendor" -r lineage -s VANILLA
                ;;
            standard)
                echo "Downloading Waydroid's standard Android image. This can take several minutes."
                waydroid init -s VANILLA
                ;;
            *) echo "Choose an image with android-setup." >&2; exit 2 ;;
        esac
        if ! images_ready; then
            echo "Android Setup could not find the downloaded image." >&2
            exit 1
        fi
        ;;
    wait)
        deadline=$((SECONDS + 240))
        while (( SECONDS < deadline )); do
            owner=$(session_uid || true)
            if [ -n "$owner" ] && [ "$owner" != "$SUDO_UID" ]; then
                echo "Android is open in another user's session."
                exit 1
            fi
            if [ "$owner" = "$SUDO_UID" ] && ashell getprop sys.boot_completed 2>/dev/null | grep -qx '1'; then
                exit 0
            fi
            sleep 2
        done
        echo "Android is taking too long to start. Check the Android window and the Waydroid log." >&2
        exit 1
        ;;
    install-voice) install_app com.reecedunn.espeak @espeak@ eSpeak ;;
    install-reader) install_app com.android.talkback @backtalk@ BackTalk ;;
    configure)
        service=$(ashell dumpsys package com.android.talkback |
            grep -oE 'com[.]android[.]talkback/[[:alnum:]_.]*TalkBackService' | sed -n '1p' || true)
        if [ -z "$service" ]; then
            echo "Android does not list the BackTalk service. Run Android Setup again." >&2
            exit 1
        fi
        enabled=$(ashell settings get secure enabled_accessibility_services)
        voice=$(ashell settings get secure tts_default_synth)
        if [[ ":$enabled:" != *":$service:"* ]] || [ -z "$voice" ] || [ "$voice" = null ]; then
            ashell settings put secure tts_default_synth com.reecedunn.espeak
            ashell am start -W -n com.reecedunn.espeak/.CheckVoiceData
            ashell am start -W -n com.reecedunn.espeak/.DownloadVoiceData
        fi
        case ":$enabled:" in
            *":$service:"*) ;;
            *)
                [ "$enabled" != null ] || enabled=
                ashell settings put secure enabled_accessibility_services "${enabled:+$enabled:}$service"
                ;;
        esac
        ashell settings put secure accessibility_enabled 1
        ashell settings get secure enabled_accessibility_services | grep -F "$service"
        ;;
    *) echo "Use android-setup from your Sona desktop." >&2; exit 2 ;;
esac

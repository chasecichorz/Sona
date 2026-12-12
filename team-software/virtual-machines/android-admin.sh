#!/usr/bin/env bash
# Only the preparation of the image and Android settings need root. All
# desktop programs and APK installs themselves run in the signed-in account.
if [ "$(id -u)" -ne 0 ] || [[ ! ${SUDO_UID:-} =~ ^[1-9][0-9]*$ ]]; then
    echo "Android Setup asks an administrator for permission."
    exit 1
fi

session_uid() {
    waydroid status 2>/dev/null | sed -nE 's/^Session user:[[:space:]].*\(([0-9]+)\)$/\1/p'
}

ashell() {
    if [ "$(session_uid)" != "$SUDO_UID" ]; then
        echo "Open Android from your own Sona account first." >&2
        return 1
    fi
    timeout 15 waydroid shell -- "$@" | tr -d '\r'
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
        if ! images_ready; then
            ota=https://waydroid-atv.github.io/ota/a17-qpr0
            echo "Downloading Android 17. This can take several minutes."
            waydroid init -c "$ota/system" -v "$ota/vendor" -r lineage -s VANILLA
            if ! images_ready; then
                echo "Android Setup could not find the downloaded image." >&2
                exit 1
            fi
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
    has-voice) ashell pm path com.reecedunn.espeak | grep -q '^package:' ;;
    has-reader)
        ashell dumpsys package com.android.talkback |
            grep -E 'com[.]android[.]talkback/[[:alnum:]_.]*TalkBackService' >/dev/null
        ;;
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

# i38-background.nix: two of Storm Dragon's I38 programs
# (https://git.stormux.org/storm/I38, GPL 3) that work in the background,
# for everyone, whatever their desktop, as magic-wormhole-window.nix does
# for his Magic Wormhole window. They are the scripts of the same I38 that
# i38.nix brings, so they get newer with it, and they are used as they are.
# Both are switched off until the person switches them on (Sona Manager,
# Startup): one keeps what you copy, the other speaks every few minutes.
#
#   i38-clipboard-history   Clipboard History (i38-clipboard.py): the last
#                           50 things you copied, kept in
#                           ~/.local/share/i38-clipboard. Super+V
#                           (sona-desktop.nix) shows them, as on Windows;
#                           Enter puts one back on the clipboard. Super+V
#                           starts the keeping too, if it isn't running.
#                           The startup entry "Clipboard History" starts
#                           it at login.
#   i38-controller-battery  Game Controller Battery: says the battery of a
#                           PlayStation controller (game_controller.sh -s),
#                           from the menu.
#   i38-controller-battery-watch
#                           Says it when it changes, every ten minutes, as
#                           I38 does from cron. game_controller.sh keeps
#                           the last percent in its own last line, so it
#                           can't run from the read-only Nix store: this
#                           runs a copy of it in ~/.local/state/i38, and
#                           only while a controller is connected (I38's
#                           says "Battery not found" otherwise). The
#                           startup entry "Game Controller Battery" starts
#                           it at login.

{ lib, stdenvNoCC, callPackage, makeWrapper, runtimeShell, python3, gtk3
, pango, gdk-pixbuf, at-spi2-core, harfbuzz, glib, gobject-introspection
, coreutils, findutils, gnused, gnugrep, util-linux }:

let
  i38 = callPackage ./i38.nix { };
  scripts = "${i38}/share/i38/scripts";
  python = python3.withPackages (p: [ p.pygobject3 ]);
  typelibs = lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [
    gtk3 pango gdk-pixbuf at-spi2-core harfbuzz glib gobject-introspection
  ]);
  shellPath = lib.makeBinPath [ coreutils findutils gnused gnugrep ];
in
stdenvNoCC.mkDerivation {
  pname = "i38-background";
  inherit (i38) version;

  dontUnpack = true;
  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/libexec/i38-background
    install -m644 ${scripts}/i38-clipboard.py $out/libexec/i38-background/i38-clipboard.py
    makeWrapper ${python}/bin/python3 $out/libexec/i38-background/i38-clipboard \
      --add-flags $out/libexec/i38-background/i38-clipboard.py \
      --prefix GI_TYPELIB_PATH : ${typelibs}

    # i38-clipboard-history: the list (Super+V), started first if it isn't
    # running; --daemon: only the keeping (at login).
    cat > $out/bin/i38-clipboard-history <<EOF
    #!${runtimeShell}
    export PATH=${lib.makeBinPath [ coreutils util-linux ]}:\$PATH
    clip=$out/libexec/i38-background/i38-clipboard
    if [ "\$1" = --daemon ]; then
      exec "\$clip"
    fi
    "\$clip" --show 2>/dev/null && exit 0
    setsid -f "\$clip" </dev/null >/dev/null 2>&1
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
      sleep 0.25
      "\$clip" --show 2>/dev/null && exit 0
    done
    echo "Clipboard History did not start." >&2
    exit 1
    EOF

    makeWrapper ${scripts}/game_controller.sh $out/bin/i38-controller-battery \
      --add-flags --status --prefix PATH : ${shellPath}

    cat > $out/bin/i38-controller-battery-watch <<EOF
    #!${runtimeShell}
    export PATH=${shellPath}:\$PATH
    state="\''${XDG_STATE_HOME:-\$HOME/.local/state}/i38"
    copy="\$state/game_controller.sh"
    while :; do
      if [ -n "\$(find /sys/class/power_supply -maxdepth 1 \( -name 'sony_controller_battery_*' -o -name 'ps-controller-battery-*' \) 2>/dev/null)" ]; then
        # A new copy when I38's script has changed (all but its last line,
        # which is the percent it said last).
        if [ ! -f "\$copy" ] || ! head -n -1 "\$copy" | cmp -s - <(head -n -1 ${scripts}/game_controller.sh); then
          mkdir -p "\$state"
          install -m700 ${scripts}/game_controller.sh "\$copy"
        fi
        "\$copy"
      fi
      sleep 600
    done
    EOF
    chmod 755 $out/bin/i38-clipboard-history $out/bin/i38-controller-battery-watch

    install -Dm644 /dev/stdin $out/share/applications/i38-clipboard-history.desktop <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=Clipboard History
    Comment=The last things you copied, to paste again; Super+V (by Storm Dragon, from I38)
    Exec=i38-clipboard-history
    Icon=edit-paste
    Terminal=false
    Categories=Utility;
    Keywords=clipboard;history;copy;paste;copied;
    EOF
    install -Dm644 /dev/stdin $out/share/applications/i38-controller-battery.desktop <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=Game Controller Battery
    Comment=Say the battery of a PlayStation controller (by Storm Dragon, from I38)
    Exec=i38-controller-battery
    Icon=input-gaming
    Terminal=false
    Categories=Game;Utility;
    Keywords=controller;gamepad;joystick;battery;playstation;dualshock;dualsense;ps4;ps5;
    EOF

    # Off until switched on in Sona Manager, Startup (Hidden for desktops
    # that read only that; Sona Manager writes it back when switched on).
    install -Dm644 /dev/stdin $out/etc/xdg/autostart/i38-clipboard-history.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Clipboard History
    Comment=Keeps the last things you copied, for Super+V
    Exec=$out/bin/i38-clipboard-history --daemon
    Hidden=true
    X-Sona-Autostart-enabled=false
    X-MATE-Autostart-enabled=false
    EOF
    install -Dm644 /dev/stdin $out/etc/xdg/autostart/i38-controller-battery.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Game Controller Battery
    Comment=Says a PlayStation controller's battery when it changes
    Exec=$out/bin/i38-controller-battery-watch
    Hidden=true
    X-Sona-Autostart-enabled=false
    X-MATE-Autostart-enabled=false
    EOF
    runHook postInstall
  '';

  meta = {
    description = "Storm Dragon's clipboard history and game controller battery, from I38";
    homepage = "https://git.stormux.org/storm/I38";
    license = lib.licenses.gpl3Plus;
  };
}

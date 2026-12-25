# bt-pair.nix: Sona Bluetooth Pairing, by Carol Weeks
# (github.com/sona-groop/sona-bt-pair, first github.com/carol-weeks). Its source is the "sona-bt-pair"
# input in flake.nix; Sona's daily version refresh brings in new versions.
#
# It is under the GNU Affero General Public License, version 3: it stays in
# Carol's own repository, Sona only builds it, and her LICENSE and README
# go with it (share/doc/sona-bt-pair).
#
# What it gives:
#   sona-bt-pair           the pairing helper (a BlueZ agent): when a device
#                          asks to pair, it says the name and the code aloud
#                          and asks in an ordinary window (Enter yes, Escape
#                          no). sona.nix starts it at login.
#   sona-bt-pair-now       get ready to pair: Bluetooth on, the helper
#                          running, this computer visible for 3 minutes.
#   sona-bt-pair --window  its window: "Pair a new device", headphones,
#                          keyboards, mice and braille displays (since
#                          version 1.3), and "Your phone on this computer"
#                          (iPhone and Android).
#
# What Sona changes (so Carol can take what she likes):
#   bt-pair-phone.patch    --phone opens the window at "Your phone on this
#                          computer" (Sona Manager's Bluetooth page uses it).
#   bt-pair-sona-message.patch
#                          when the iPhone screen can't be offered, the
#                          message says where Sona switches it on (for Sona
#                          only; not one for Carol).
{ lib, stdenv, python3, gtk3, gobject-introspection, wrapGAppsHook3,
  speechd, procps, util-linux, bluez, gnused, coreutils, uxplay, scrcpy,
  android-tools, pulseaudio, src }:

let
  python = python3.withPackages (p: [ p.pygobject3 ]);
  # The version its own default.nix says.
  said = builtins.match ".*version = \"([0-9.]+)\".*" (builtins.readFile "${src}/default.nix");
in
stdenv.mkDerivation {
  pname = "sona-bt-pair";
  version = "${if said == null then "0" else builtins.head said}-unstable-${src.lastModifiedDate or "0"}";
  inherit src;
  patches = [ ./bt-pair-phone.patch ./bt-pair-sona-message.patch ];
  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection ];
  buildInputs = [ gtk3 python ];
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    install -Dm755 sona-bt-pair.py $out/bin/sona-bt-pair
    substituteInPlace $out/bin/sona-bt-pair \
      --replace-fail "#!/usr/bin/env python3" "#!${python}/bin/python3"
    # Every other part it has: its version 1.3 waited for five days because
    # this recipe did not know its new part.
    for part in *.py; do
      [ "$part" = sona-bt-pair.py ] || install -Dm644 "$part" "$out/lib/sona-bt-pair/$part"
    done
    install -Dm755 pair-now.sh $out/bin/sona-bt-pair-now
    substituteInPlace $out/bin/sona-bt-pair-now \
      --replace-fail "#!/usr/bin/env bash" "#!${stdenv.shell}" \
      --replace-fail "@helper@" "$out/bin/sona-bt-pair"
    install -Dm644 LICENSE $out/share/doc/sona-bt-pair/LICENSE
    install -Dm644 README.md $out/share/doc/sona-bt-pair/README.md
    runHook postInstall
  '';
  preFixup = ''
    # Speech, the pairing tools, UxPlay (the iPhone screen), scrcpy and adb
    # (the Android screen), and pactl (sound through headphones). The
    # system's own come first.
    gappsWrapperArgs+=(--suffix PATH : ${lib.makeBinPath [ speechd procps util-linux bluez uxplay scrcpy android-tools pulseaudio ]})
    # sona-bt-pair-now is a plain script: the same tools after the system's.
    sed -i "2i export PATH=\"\$PATH:${lib.makeBinPath [ procps util-linux bluez speechd gnused coreutils ]}\"" $out/bin/sona-bt-pair-now
  '';
  meta = {
    description = "Accessible Bluetooth pairing, and your phone's screen, sound and keyboard on this computer";
    homepage = "https://github.com/sona-groop/sona-bt-pair";
    license = lib.licenses.agpl3Only;
    mainProgram = "sona-bt-pair";
  };
}

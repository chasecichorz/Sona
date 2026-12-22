# magic-wormhole-window.nix: "Magic Wormhole", a window for sending and
# receiving files with magic-wormhole, by Storm Dragon of Stormux. It is
# the wormhole.py script of I38 (https://git.stormux.org/storm/I38,
# GPL 3), taken from the same I38 that i38.nix brings, so it gets newer
# with it. It is for everyone, whatever their desktop.
#
# Send picks a file and shows the wormhole code to give the other person;
# Receive asks for their code and saves the file in ~/Downloads (the
# Settings tab changes the folder for this time). It runs the wormhole
# command (magic-wormhole, in sona.nix) to do the work.

{ lib, stdenvNoCC, callPackage, makeWrapper, python3, gtk3, pango, gdk-pixbuf
, at-spi2-core, harfbuzz, glib, gobject-introspection, magic-wormhole }:

let
  i38 = callPackage ./i38.nix { };
  python = python3.withPackages (p: [ p.pygobject3 ]);
  typelibs = lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [
    gtk3 pango gdk-pixbuf at-spi2-core harfbuzz glib gobject-introspection
  ]);
in
stdenvNoCC.mkDerivation {
  pname = "magic-wormhole-window";
  inherit (i38) version;

  dontUnpack = true;
  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    install -Dm755 ${i38}/share/i38/scripts/wormhole.py $out/libexec/magic-wormhole-window/wormhole.py
    makeWrapper ${python}/bin/python3 $out/bin/magic-wormhole-window \
      --add-flags $out/libexec/magic-wormhole-window/wormhole.py \
      --prefix GI_TYPELIB_PATH : ${typelibs} \
      --prefix PATH : ${lib.makeBinPath [ magic-wormhole ]}
    install -Dm644 /dev/stdin $out/share/applications/magic-wormhole-window.desktop <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=Magic Wormhole
    Comment=Send a file to someone, or receive one, with a short code (by Storm Dragon, from I38)
    Exec=magic-wormhole-window
    Icon=document-send
    Terminal=false
    Categories=Network;FileTransfer;
    Keywords=wormhole;send;receive;share;file;transfer;
    EOF
    runHook postInstall
  '';

  meta = {
    description = "Storm Dragon's window for magic-wormhole, from I38";
    homepage = "https://git.stormux.org/storm/I38";
    license = lib.licenses.gpl3Plus;
    mainProgram = "magic-wormhole-window";
  };
}

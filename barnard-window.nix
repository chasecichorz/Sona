# barnard-window.nix: Sona Chat's window (sona-chat, also sona-barnard),
# Mumble voice chat in a window made for screen readers, by Kevin.
#
# The window is Python and GTK, like Sona's other windows, from its own
# repository (the "barnard-window" input in flake.nix). It runs Barnard
# (barnard.nix) on a terminal it keeps hidden and talks to it through the
# control link Sona Chat has (gui.go in chasecichorz/sona-chat), so Barnard still does the
# connection, the sound, its settings and its actions menu. It shares the
# saved servers with barnard-ui (~/.config/barnard/servers.conf).
#
# It comes with Barnard: whoever has Barnard has the window too.

{ lib, stdenv, python3, gtk3, gobject-introspection, wrapGAppsHook3,
  openssl, xdg-utils, barnard, src }:

let
  python = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "sona-barnard";
  version = "1.0";

  inherit src;

  nativeBuildInputs = [ gobject-introspection wrapGAppsHook3 ];
  buildInputs = [ gtk3 python ];

  dontBuild = true;

  installPhase = ''
    install -Dm755 sona-barnard $out/bin/sona-barnard
    # Sona Chat is its name in the menu; both commands open it.
    ln -s sona-barnard $out/bin/sona-chat
    install -Dm644 sona-barnard.desktop $out/share/applications/sona-barnard.desktop
    # Its name in the menu is Sona Chat (also for an older window that
    # still says Barnard).
    substituteInPlace $out/share/applications/sona-barnard.desktop \
      --replace-quiet "Name=Barnard" "Name=Sona Chat"
  '';

  # Sona's Barnard (with the control link), openssl for certificates and
  # xdg-open for the logs folder.
  preFixup = ''
    gappsWrapperArgs+=(
      --set-default SONA_BARNARD_BIN ${barnard}/bin/barnard
      --prefix PATH : ${lib.makeBinPath [ openssl xdg-utils ]}
    )
  '';

  # "#!/usr/bin/python3" on the first line becomes the Python above.
  postFixup = ''
    sed -i '1s|.*|#!${python}/bin/python3|' $out/bin/.sona-barnard-wrapped
  '';

  meta = {
    description = "Sona Chat: Mumble voice chat in a window made for screen readers";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
    mainProgram = "sona-barnard";
  };
}

# barnard-window.nix: Sona Chat's window (sona-chat, also sona-barnard),
# Mumble voice chat in a window made for screen readers, by Kevin.
#
# The window is Python and GTK, like Sona's other windows, from its own
# repository (the "barnard-window" input in flake.nix). It drives Sona
# Chat's engine (sona-chat-engine.nix), the same core as Sona Chat for
# Windows, over a control link; until December 23, 2026 it ran terminal
# Barnard on a hidden terminal instead. It keeps Barnard's settings
# (~/.barnard.toml) and shares the saved servers with barnard-ui
# (~/.config/barnard/servers.conf), so terminal Barnard, now an optional
# program of its own, uses the same ones.
#
# It is Sona Chat in Sona Manager (the catalog's "barnard").

{ lib, stdenv, python3, gtk3, gobject-introspection, wrapGAppsHook3,
  openssl, xdg-utils, sona-chat-engine, src }:

let
  python = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "sona-barnard";
  version = "3.2";

  inherit src;

  nativeBuildInputs = [ gobject-introspection wrapGAppsHook3 ];
  buildInputs = [ gtk3 python ];

  dontBuild = true;

  installPhase = ''
    install -Dm755 sona-barnard $out/bin/sona-barnard
    # Sona Chat is its name in the menu; both commands open it.
    ln -s sona-barnard $out/bin/sona-chat
    # The engine too, for scripts and for Mumble without a window.
    ln -s ${sona-chat-engine}/bin/sona-chat-engine $out/bin/sona-chat-engine
    install -Dm644 sona-barnard.desktop $out/share/applications/sona-barnard.desktop
    # Its name in the menu is Sona Chat (also for an older window that
    # still says Barnard).
    substituteInPlace $out/share/applications/sona-barnard.desktop \
      --replace-quiet "Name=Barnard" "Name=Sona Chat"
  '';

  # Sona Chat's engine, openssl for certificates and xdg-open for the logs
  # folder.
  preFixup = ''
    gappsWrapperArgs+=(
      --set-default SONA_CHAT_ENGINE ${sona-chat-engine}/bin/sona-chat-engine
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

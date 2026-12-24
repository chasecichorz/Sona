# lindeck-classic.nix: LinDeck Classic, Aaron's desktop that works as
# Windows XP and 7 do, for screen reader users: its own window manager and
# shell (taskbar, Start menu, Alt+Tab, Windows+L, Control+Alt+Delete),
# Explorer, Notepad, Calculator, Command Prompt, Picture Viewer, Task
# Manager and Control Panel. From Aaron's LinDeck OS
# (github.com/aaron-gh/lindeck-os, src/lindeck-classic, GPL-3.0-or-later),
# by way of Chase's fork's branch "sona" (github.com/chasecichorz/lindeck-os),
# from Sona's copy of it (sona-linux/lindeck-os, tools/mirrors.conf).
#
# The fork's changes are listed in its SONA-CHANGES.txt. In short, on Sona:
# the lock screen asks for the password (it could not read /etc/shadow, so
# Enter unlocked it); the screen reader is Sona's to start (sona-reader,
# never a second Linda); Add or Remove Programs, the time zone and Change
# Password go through Sona Manager; Shut Down turns the computer off; and
# Command Prompt is the terminal for programs only in LinDeck's own session.
#
# It is one of the desktops in Sona Manager's Desktops page (desktops.nix,
# "lindeck"), and the login screen lists it too ("LinDeck Classic").
#
# To bring in a newer one: merge Aaron's work into the fork's branch sona,
# push it, run tools/sync-mirrors.sh lindeck-os, then change rev and hash
# below (nix flake prefetch github:sona-linux/lindeck-os/COMMIT).

{ lib, stdenvNoCC, fetchFromGitHub, python3, gobject-introspection, wrapGAppsHook3
, gtk3, vte, gdk-pixbuf, librsvg, pango, at-spi2-core, harfbuzz, glib
, libdbusmenu-gtk3, adwaita-icon-theme, _7zz, libarchive, pulseaudio, xdg-utils
, xdg-user-dirs, zstd, lz4, lzip, coreutils }:

let
  python = python3.withPackages (ps: [ ps.pygobject3 ps.xlib ps.pycairo ]);
in
stdenvNoCC.mkDerivation {
  pname = "lindeck-classic";
  version = "0.1.0-unstable-2026-12-24";

  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "lindeck-os";
    rev = "1ad3fa8d4fc2cadbd55d0a567541fa5e04b9da44";
    hash = "sha256-c6zDStZ3cqBGlRRFBIdJFtOb4d1kSWtFY3s8vUS3wR8=";
  };

  nativeBuildInputs = [ gobject-introspection wrapGAppsHook3 ];
  # The typelibs and image loaders it uses (wrapGAppsHook3 finds them here).
  buildInputs = [ gtk3 vte gdk-pixbuf librsvg pango at-spi2-core harfbuzz glib libdbusmenu-gtk3
    adwaita-icon-theme python ];

  dontConfigure = true;
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    # The prefix is the package itself; the launchers run the Python that
    # has PyGObject. Command Prompt is the terminal for programs only in
    # LinDeck's own session: elsewhere Sona's MATE Terminal stays
    # (xdg.terminal-exec in sona.nix).
    PREFIX=$out PYTHON=${python}/bin/python3 TERMINAL_EXEC=session \
      bash src/lindeck-classic/install.sh ""
    install -Dm644 LICENSE $out/share/licenses/lindeck-classic/LICENSE
    install -Dm644 SONA-CHANGES.txt $out/share/doc/lindeck-classic/SONA-CHANGES.txt
    runHook postInstall
  '';

  # lindeck-session is the session's own start: it writes the session's
  # environment down (for the programs LinDeck starts) and must not carry
  # the wrapper's. The rest are wrapped with the typelibs and with the
  # programs Explorer, Sounds and Command Prompt use, after the system's.
  dontWrapGApps = true;
  postFixup = ''
    for f in $out/bin/lindeck-*; do
      [ "$(basename "$f")" = lindeck-session ] && continue
      wrapProgram "$f" "''${gappsWrapperArgs[@]}" \
        --suffix PATH : "/run/current-system/sw/bin:${lib.makeBinPath [ _7zz libarchive pulseaudio xdg-utils xdg-user-dirs zstd lz4 lzip ]}"
    done
    # The session's start, with what it needs, also from a login screen
    # whose PATH is short.
    sed -i '2i export PATH="$PATH:/run/current-system/sw/bin:${lib.makeBinPath [ coreutils glib ]}"' $out/bin/lindeck-session
  '';

  # Sona's changes are tested while it is built: stand-ins only, no display.
  doInstallCheck = true;
  installCheckPhase = ''
    runHook preInstallCheck
    HOME=$TMPDIR ${python}/bin/python3 -B tests/sona/test_sona.py
    runHook postInstallCheck
  '';

  passthru.providedSessions = [ "lindeck-classic" ];

  meta = {
    description = "A desktop that works as Windows XP and 7 do, for screen reader users (Aaron's LinDeck Classic)";
    homepage = "https://github.com/aaron-gh/lindeck-os";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
    mainProgram = "lindeck-session";
  };
}

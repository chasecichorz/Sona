# i38.nix: I38, Stormux's accessible setup for the i3 window manager
# (https://git.stormux.org/storm/I38, GPL 3), and sona-i3-session, which
# starts i3 with it for whoever chose "i3 with I38" in Sona Manager's
# Desktops (desktops.nix, sona-desktop.nix).
#
# I38's setup script writes each person's own i3 settings into
# ~/.config/i3, with the paths of their home folder in them, so it is run
# once per person, at their first log in to i3, with its defaults
# ("i38.sh -d": no questions). After that the settings are theirs: Sona
# never writes them again. When Sona brings a newer I38, only its scripts
# are copied over ("i38.sh -u"), which leaves the settings alone, as I38
# itself does for an update.
#
# The screen reader is not I38's to start (it knows only Cthulhu and
# Orca): its settings start every program in the autostart folders with
# dex, and Sona's entry there starts Linda (linda.desktop, sona.nix), or
# Orca for someone who chose it (their own entries, reader.nix).
#
# Its version is in program-versions.json; the daily refresh moves it. When
# one of Sona's patches below no longer applies to a newer I38, the refresh
# keeps the old one and says so: mend the patch, or drop it if I38 has
# taken it in.

{ lib, stdenvNoCC, fetchgit, writeShellScript, makeWrapper, python3, gtk3, pango
, gdk-pixbuf, at-spi2-core, harfbuzz, glib, gobject-introspection, libnotify
, networkmanager, coreutils, rsync
, sonaVersions ? import ./program-versions.nix lib }:

let
  inherit (sonaVersions.i38) rev;
  patches = [ ./i38-menu-all-programs.patch ];
  # What sona-i3-session compares with the copy in each person's
  # ~/.config/i3: I38's commit, plus a short hash of each of Sona's
  # patches, so a new or changed patch reaches everyone's scripts too.
  sonaRev = rev + lib.concatMapStrings
    (p: "+" + builtins.substring 0 12 (builtins.hashFile "sha256" p)) patches;
  # The Python I38's scripts run with ("#!/usr/bin/env python3"): with
  # the modules they use. It comes first on PATH in an i3 session only.
  python = python3.withPackages (p: with p; [
    i3ipc pygobject3 pulsectl pyudev pillow pyperclip requests
  ]);
  typelibs = lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [
    gtk3 pango gdk-pixbuf at-spi2-core harfbuzz glib gobject-introspection
    libnotify networkmanager
  ]);
in
stdenvNoCC.mkDerivation {
  pname = "i38";
  inherit (sonaVersions.i38) version;

  # From Sona's copy of git.stormux.org/storm/I38 (tools/mirrors.conf).
  src = fetchgit {
    url = "https://github.com/sona-linux/I38";
    inherit rev;
    inherit (sonaVersions.i38) hash;
  };

  # Sona's own fixes, small enough to offer to Stormux as they are:
  # - i38-menu-all-programs: the Alt+F1 menu looked for programs only in
  #   /usr/share/applications, which NixOS does not have, so it and its
  #   search found almost nothing. It now reads the folders the system
  #   names (XDG_DATA_DIRS), and its search list shows each program once.
  inherit patches;

  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/i38 $out/bin $out/libexec/i38
    cp -r . $out/share/i38/
    echo ${sonaRev} > $out/share/i38/sona-i38-rev
    # Only python3 here: this folder goes first on PATH in an i3 session.
    ln -s ${python}/bin/python3 $out/libexec/i38/python3
    ln -s ${python}/bin/python3 $out/libexec/i38/python
    install -m755 ${./sona-tools/sona-i3-session} $out/bin/sona-i3-session
    wrapProgram $out/bin/sona-i3-session \
      --set SONA_I38 $out/share/i38 \
      --set SONA_I38_PYTHON_DIR $out/libexec/i38 \
      --prefix GI_TYPELIB_PATH : ${typelibs} \
      --prefix PATH : ${lib.makeBinPath [ coreutils rsync ]}
    runHook postInstall
  '';

  meta = {
    description = "Accessible i3 window manager setup by Stormux, started for Sona";
    homepage = "https://git.stormux.org/storm/I38";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
  };
}

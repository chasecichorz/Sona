# the-killer.nix: The Killer, Chase's audio shooting game, made with NVGT. Kept as it is;
# Mega City (mega-city.nix) is the new game built from it, on its own server.
# (github.com/samtupy/nvgt). Its server runs on sonalinux.com (port 10000),
# and this build connects there.
#
# It is not installed by default: it is in Sona Manager's All Software
# (Games), or "sona add sona-the-killer".
#
# The Linux build is made from its source with NVGT 0.90 (nvgt -c tk.nvgt;
# the sounds are packed first with build-sounds.nvgt) and kept on
# sonalinux.com/games, each build with its date in its name. Sona doesn't
# keep it in its store of ready-built parts (ready-built.py, NEVER).
#
# An NVGT game is one program with its compiled script at its end, so it
# isn't patched the way other downloaded programs are (that would move the
# script). It runs through nix-ld, which Sona turns on (sona.nix), with the
# libraries a usual Linux has: those it needs to start (D-Bus, libarchive,
# the C++ library) and those it opens while running (speech, sound,
# windows).
#
# The download (the-killer/) also has a start script, install.sh and README.txt for any
# other Linux; Sona uses its own start script below.
#
# The game writes its logs where it is started, so it starts in a folder of
# the player's own (~/.local/share/the-killer), with its sound pack linked
# there. Its settings go in ~/.local/share/TheKiller, where it puts them.

{ lib, stdenvNoCC, fetchurl, writeShellScript, makeDesktopItem, copyDesktopItems,
  stdenv, dbus, libarchive, speechd, alsa-lib, libpulseaudio, pipewire, libx11,
  libxext, libxcursor, libxi, libxrandr, libxfixes, libxrender, libxscrnsaver,
  libxcb, libxkbcommon, wayland, libGL, libdecor, zlib, openssl, curl, libdrm, mesa,
  sonaVersions ? import ./program-versions.nix lib }:

let
  inherit (sonaVersions.the-killer) version hash;
  libs = lib.makeLibraryPath [
    stdenv.cc.cc.lib dbus libarchive speechd alsa-lib libpulseaudio pipewire libx11 libxext
    libxcursor libxi libxrandr libxfixes libxrender libxscrnsaver libxcb libxkbcommon
    wayland libGL libdecor zlib openssl curl libdrm mesa
  ];
in
stdenvNoCC.mkDerivation {
  pname = "sona-the-killer";
  inherit version;
  src = fetchurl {
    url = "https://sonalinux.com/games/the-killer-${version}-linux-x86_64.tar.gz";
    inherit hash;
  };
  sourceRoot = "the-killer";
  dontConfigure = true;
  dontBuild = true;
  # The program must stay exactly as NVGT made it.
  dontStrip = true;
  dontPatchELF = true;

  nativeBuildInputs = [ copyDesktopItems ];
  desktopItems = [
    (makeDesktopItem {
      name = "sona-the-killer";
      desktopName = "The Killer";
      comment = "audio shooting game, online, played by ear";
      exec = "sona-the-killer";
      icon = "applications-games";
      categories = [ "Game" ];
    })
  ];

  installPhase = ''
    runHook preInstall
    install -Dm755 tk "$out/share/the-killer/tk"
    install -Dm644 sounds.dat "$out/share/the-killer/sounds.dat"
    install -Dm755 ${writeShellScript "sona-the-killer" ''
      data="''${XDG_DATA_HOME:-$HOME/.local/share}/the-killer"
      mkdir -p "$data/logs" || exit 1
      ln -sfn @out@/share/the-killer/sounds.dat "$data/sounds.dat"
      cd "$data" || exit 1
      NIX_LD_LIBRARY_PATH="${libs}''${NIX_LD_LIBRARY_PATH:+:$NIX_LD_LIBRARY_PATH}"
      export NIX_LD_LIBRARY_PATH
      exec @out@/share/the-killer/tk "$@"
    ''} "$out/bin/sona-the-killer"
    substituteInPlace "$out/bin/sona-the-killer" --replace-fail "@out@" "$out"
    runHook postInstall
  '';

  meta = {
    description = "The Killer: an online audio shooting game, played by ear";
    license = lib.licenses.unfree;
    platforms = [ "x86_64-linux" ];
    mainProgram = "sona-the-killer";
  };
}

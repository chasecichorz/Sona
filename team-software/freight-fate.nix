{ appimageTools, fetchurl, lib, makeDesktopItem
, sonaVersions ? import ../program-versions.nix lib }:

let
  pname = "freight-fate";
  inherit (sonaVersions.freight-fate) version hash;
  desktop = makeDesktopItem {
    name = pname;
    desktopName = "Freight Fate";
    comment = "Audio-first trucking simulator";
    exec = pname;
    categories = [ "Game" "Simulation" ];
  };
in appimageTools.wrapType2 {
  inherit pname version;
  # From Sona's copy (github.com/sona-linux/freight-fate-releases, tools/mirrors.conf)
  # of the release files of Orinks (github.com/orinks-games/Freight-Fate).
  # The version is in program-versions.json; the daily refresh moves it.
  src = fetchurl {
    url = "https://github.com/sona-linux/freight-fate-releases/releases/download/v${version}/FreightFate-v${version}-linux-x86_64.AppImage";
    inherit hash;
  };
  extraInstallCommands = ''
    install -Dm644 ${desktop}/share/applications/freight-fate.desktop "$out/share/applications/freight-fate.desktop"
  '';
  meta = {
    description = "Accessible audio-first trucking simulator";
    homepage = "https://github.com/orinks-games/Freight-Fate";
    license = lib.licenses.unfree;
    mainProgram = pname;
    platforms = [ "x86_64-linux" ];
  };
}

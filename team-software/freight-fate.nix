{ appimageTools, fetchurl, lib, makeDesktopItem }:

let
  pname = "freight-fate";
  version = "1.9.8";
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
  # of the release files of Orinks (github.com/orinks-games/Freight-Fate). For a new version: change "version",
  # put in the hash of upstream's file (nix store prefetch-file URL), then run
  # tools/sync-mirrors.sh freight-fate-releases, which copies the file there
  # if its hash is the one here.
  src = fetchurl {
    url = "https://github.com/sona-linux/freight-fate-releases/releases/download/v${version}/FreightFate-v${version}-linux-x86_64.AppImage";
    hash = "sha256-a+vvPUKFROhqz1PNXFm6i23v8uEm4jV21bl3BWPQsYk=";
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

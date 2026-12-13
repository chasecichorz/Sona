{ appimageTools, fetchurl, lib, makeDesktopItem }:

let
  pname = "freight-fate";
  version = "1.9.7";
  desktop = makeDesktopItem {
    name = pname;
    desktopName = "Freight Fate";
    comment = "Audio-first trucking simulator";
    exec = pname;
    categories = [ "Game" "Simulation" ];
  };
in appimageTools.wrapType2 {
  inherit pname version;
  src = fetchurl {
    url = "https://github.com/orinks-games/Freight-Fate/releases/download/v${version}/FreightFate-v${version}-linux-x86_64.AppImage";
    hash = "sha256-tCbZG0BUmTButh+/h5OdoDrTBQz+RugknbCUjhAjzSs=";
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

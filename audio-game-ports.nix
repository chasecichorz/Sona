# audio-game-ports.nix: four audio games by Somethin' Else, ported from
# iOS by players and built for Linux, played by ear with headphones:
#
#   sona-papa-sangre     Papa Sangre (horror)
#   sona-papa-sangre-2   Papa Sangre II (horror)
#   sona-the-nightjar    The Nightjar (science fiction)
#   sona-audio-defence   Audio Defence: Zombie Arena (zombie shooter)
#
# None is installed by default: they are in Sona Manager's Popular Software
# (Games), or "sona add sona-papa-sangre" and so on.
#
# The ports carry the original games' sounds, which are not free to pass
# on. So Sona does not hold copies: each computer downloads the Linux
# build (an AppImage) from the same place Storm Dragon's Linux Game
# Manager does, ipfs.stormux.org, and checks it against the fingerprint
# below. They never go into Sona's store of ready-built parts
# (ready-built.py, NEVER).
#
# To move to a newer build: take its address from Linux Game Manager's
# .includes/ipfs.sh (git.stormux.org/storm/linux-game-manager), download
# it, and put its fingerprint here (nix hash file --sri FILE).
#
# The ports come from github.com/stormdragon2976/PapaSangre-Windows
# (Linux), github.com/MuhammadHajjar (Papa Sangre II, The Nightjar) and
# github.com/lbk2907/AudioDefence.

{ lib, appimageTools, fetchurl, makeDesktopItem, speechd, openal }:

let
  gateway = "https://ipfs.stormux.org/ipfs";

  game = { pname, name, version, cid, file, hash, about, beforeStart ? "" }:
    let
      src = fetchurl {
        url = "${gateway}/${cid}?filename=${file}";
        name = file;
        inherit hash;
      };
      desktop = makeDesktopItem {
        name = pname;
        desktopName = name;
        comment = about;
        exec = pname;
        icon = "applications-games";
        categories = [ "Game" ];
      };
    in
    appimageTools.wrapType2 {
      inherit pname version src;
      # Speech goes through Speech Dispatcher, and the sound through
      # OpenAL Soft, both from the system on Linux.
      extraPkgs = _: [ speechd openal ];
      # Shell lines run each time, just before the game starts.
      profile = beforeStart;
      extraInstallCommands = ''
        install -Dm644 ${desktop}/share/applications/${pname}.desktop \
          $out/share/applications/${pname}.desktop
      '';
      meta = {
        description = about;
        license = lib.licenses.unfree;
        platforms = [ "x86_64-linux" ];
        mainProgram = pname;
      };
    };
in
{
  sona-papa-sangre = game {
    pname = "sona-papa-sangre";
    name = "Papa Sangre";
    version = "1.0.7";
    cid = "QmQNrLLA3pDHJCiNHNRtzDRTULmZviRR25denhs9dv8aPE";
    file = "PapaSangre-1.0.7-x86_64.AppImage";
    hash = "sha256-+F2fYwcAh1CKZdeqfeU4W4oN3k6D4c7is2eQHUfNRwo=";
    about = "audio horror game, played by ear with headphones";
  };
  sona-papa-sangre-2 = game {
    pname = "sona-papa-sangre-2";
    name = "Papa Sangre II";
    version = "2026-09-29";
    cid = "QmXWQyqZD2cB6gjZQnETMTaspgfBQNLRC2Zska9vWk4PAp";
    file = "PapaSangreII-2026-09-29-x86_64.AppImage";
    hash = "sha256-8h3X2r3RkLXgdo43jw1DWTuVqrXhDSXZZBbWtykAbOs=";
    about = "audio horror game, played by ear with headphones";
  };
  sona-the-nightjar = game {
    pname = "sona-the-nightjar";
    name = "The Nightjar";
    version = "2026-09-28";
    cid = "QmNSG3ugpGCFkUWf7CHF3Jo4hjXc9QAVENEPamzAWaEyvs";
    file = "TheNightjar-2026-09-28-x86_64.AppImage";
    hash = "sha256-uZQbHRG0p5ITMT64abbngFH3m0Hmwk9Nbs4+HVqOOCY=";
    about = "audio science fiction thriller, played by ear with headphones";
  };
  sona-audio-defence = game {
    pname = "sona-audio-defence";
    name = "Audio Defence";
    version = "26.09.26-1";
    cid = "QmSq5a7roo2h2xNgungeLVnmyt7AyjrqzGgrPzRhq7t9Ls";
    file = "AudioDefence-26.09.26-1-x86_64.AppImage";
    hash = "sha256-q/8yG+SFHEgrUOlgh38UJZaqcHbsj5mHvI8Sz4jG7aY=";
    about = "audio zombie shooter, played by ear with headphones";
    # The game copies its language files from its own folder, which is
    # read-only, into ~/AudioDefence/localization on every start. The copy
    # keeps the read-only mark, so from the second start on the game is
    # not allowed to copy over it and quits at once. Making the folder
    # writable again first lets it start every time.
    beforeStart = ''
      if [ -d "$HOME/AudioDefence/localization" ]; then
        chmod -R u+w "$HOME/AudioDefence/localization" 2>/dev/null || true
      fi
    '';
  };
}

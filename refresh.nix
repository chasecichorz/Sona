# refresh.nix: what the daily version refresh looks after, and what proves
# that a new version of each program works (tools/refresh-programs.py,
# .github/workflows/refresh-versions.yml). In flake.nix it is lib.refresh.
#
# Every flake input is in it by itself. A new one that nobody wrote a proof
# for stops the "programs" check of its pull request ("unproven" below), so
# a program can't be added and then never get newer. That is what happened
# to Sona Chat, SonoBus and Bluetooth pairing in December 2026: they were
# missing from a list of names in the workflow, and nobody noticed.
#
# A proof is a list of things to build. Tests are among them: a test is
# built by running it. The refresh builds only the ones that differ from
# before the program moved, so a long list costs nothing on most days.
{ lib, inputs, pkgs, packages, checks, teamPrograms, sonaApps }:

let
  p = packages;
  c = checks;
  recipe = file: pkgs.callPackage file { };

  # The core: a fault here can take speech away or stop a computer
  # starting. New versions of these go in only after a whole Sona was
  # built, started in a virtual machine and heard to speak. The programs of
  # program-versions.json that belong to it say so there ("part": "core").
  coreInputs = [ "nixpkgs" "linda" "home-manager" "retro-tts-pack" ];

  inputProofs = {
    postroom = [ p.postroom ];
    station = [ p.station ];
    sona-bt-pair = [ p.sona-bt-pair ];
    sonobus = [ p.sonobus ];
    sonobus-window = [ p.sonobus ];
    space-battles = [ p.space-battles ];
    # Only the install disc uses it, and the refresh works the disc out
    # every time; building a disc for it would take an hour.
    sona-linux-installer = [ ];
    sona-studio = [ p.sona-studio c.studio c.studio-effects c.studio-instruments ];
    sona-mud = [ p.sona-mud ];
    sona-jukebox = [ p.sona-jukebox ];
    talking-maps = [ p.talking-maps ];
    audiovault-desktop = [ p.audiovault-desktop ];
    virtual-cables = [ p.virtual-cables ];
    sona-chat = [ p.barnard p.sona-chat-engine p.sona-barnard c.barnard ];
    barnard-window = [ p.sona-barnard c.chat-window ];
    teamtalk-bot = [ c.teamtalk-bot ];
    # Sona's sound packs and Codex Access are part of the system itself:
    # the "programs" check, which the refresh always runs, builds with them.
    codex-access = [ ];
    sound-packs = [ ];
    coderabbit = [ p.coderabbit ];
    sona-media-center = [ p.sona-media-center ];
    purple-desserts = [ p.purple-desserts ];
    storyshelf = [ p.storyshelf ];
    sona-magnifier = [ p.sona-magnifier ];
    sona-virtual-machines = [ p.sona-virtual-machines ];
    # The core's own proof (a whole Sona that speaks) is always made.
    nixpkgs = [ ];
    linda = [ ];
    home-manager = [ ];
    retro-tts-pack = [
      (pkgs.callPackage ./retro-voices.nix {
        retro-tts-pack = sonaApps.retro-tts-pack.packages.x86_64-linux.default;
      })
    ];
  };

  # The programs whose version is in program-versions.nix: the package
  # itself (its downloads are fetched through it, for their fingerprints),
  # and more to prove it with.
  recipes = {
    antigravity-cli = pkgs.antigravity-cli;
    arrow-shooter = teamPrograms.arrow-shooter;
    brailleblaster = recipe ./brailleblaster.nix;
    claude-code = pkgs.claude-code;
    codex = pkgs.codex;
    cthulhu = recipe ./cthulhu.nix;
    dectalk = recipe ./dectalk.nix;
    dectalk-pc = recipe ./dectalk-pc.nix;
    fenrir = recipe ./fenrir.nix;
    freight-fate = teamPrograms.freight-fate;
    i38 = recipe ./i38.nix;
    lindeck-classic = recipe ./lindeck-classic.nix;
    mega-city = recipe ./mega-city.nix;
    open-world = p.open-world;
    rsgames = recipe ./rsgames.nix;
    steam-audio = recipe ./steam-audio.nix;
    teamtalk = recipe ./teamtalk.nix;
    teamtalk-sdk = recipe ./teamtalk-sdk.nix;
    the-killer = recipe ./the-killer.nix;
  };
  moreProofs = {
    codex = [ c.codex-window ];
    # Fenrir and Cthulhu speak in the core's own virtual machine test.
    fenrir = [ p.sona-console-menu-test ];
    dectalk-pc = [ c.dectalk-pc ];
    i38 = [ c.i38-tools c.i38-background c.i38-ocr p.sona-i3-test ];
    lindeck-classic = [ p.sona-lindeck-test ];
    steam-audio = [ p.sona-mud p.space-battles ];
    teamtalk = [ p.sona-teamtalk-test ];
    teamtalk-sdk = [ c.teamtalk-bot ];
  };

  inputNames = lib.attrNames (removeAttrs inputs [ "self" ]);
  versionNames = lib.attrNames (import ./program-versions.nix lib);
in
{
  # The inputs, by the part of the refresh that moves them.
  inputs = {
    core = lib.intersectLists inputNames coreInputs;
    programs = lib.subtractLists coreInputs inputNames;
  };
  # NAME = [ what to build ], for inputs, versions and team programs.
  proof = lib.mapAttrs (_: package: [ package ]) teamPrograms
    // lib.genAttrs (lib.attrNames recipes)
      (name: [ recipes.${name} ] ++ moreProofs.${name} or [ ])
    // inputProofs;
  # The package whose build fetches a program's downloads.
  inherit recipes;
  # What is in Sona but has no proof here, in words; empty when all is well.
  unproven =
    map (name: "the flake input ${name} (inputProofs in refresh.nix)")
      (lib.subtractLists (lib.attrNames inputProofs) inputNames)
    ++ map (name: "${name} in program-versions.nix (recipes in refresh.nix)")
      (lib.subtractLists (lib.attrNames recipes) versionNames);
}

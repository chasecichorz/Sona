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
# A proof is a list of things to build: the program's packages, and the
# tests that say whether it works (a test is built by running it). The
# refresh makes the proof of each program that moved, and of each whose
# packages are not the same as before; so a long list costs nothing on most
# days. (Tests alone don't count as changed: many have all of Sona in them.)
#
# That a program builds is not enough: Gypsy Princess Rescue 3 built with
# three of its files missing, and would have ended at once on everybody's
# computer. So each program is also started (program-starts.nix).
#
# config: the settings of a whole Sona computer, and pkgs its programs.
# everyDesktop: the settings of one that has all of Sona's desktops too.
{ lib, inputs, pkgs, config, everyDesktop, packages, checks, teamPrograms, sonaApps }:

let
  p = packages;
  c = checks;
  recipe = file: pkgs.callPackage file { };

  programStarts = import ./program-starts.nix {
    inherit pkgs;
    inherit (config.programs.nix-ld) libraries;
  };
  # What proves that a program works: it builds, and it starts.
  program = package: { packages = [ package ]; tests = [ (programStarts package) ]; };
  app = name: program p.${name};
  # The same with more tests, or several of them as one.
  tested = tests: proof: proof // { tests = proof.tests ++ tests; };
  together = proofs: {
    packages = lib.concatMap (x: x.packages) proofs;
    tests = lib.concatMap (x: x.tests) proofs;
  };
  # Others prove it: it has no package of its own here.
  elsewhere = { packages = [ ]; tests = [ ]; };
  # A program with a command for the menu entry that only Sona gives it.
  withEntry = package: command: pkgs.buildEnv {
    name = lib.getName package;
    paths = [
      package
      (pkgs.makeDesktopItem { name = "it"; desktopName = lib.getName package; exec = command; })
    ];
  };

  # Old speech engines that few people have, so that no other test listens
  # to them: each says a sentence, and there must be speech in it.
  # voices: the program's arguments (checks/voices-heard-test.py).
  heard = name: voices: pkgs.runCommand "${name}-heard" { nativeBuildInputs = [ pkgs.python3 ]; } ''
    export HOME=$TMPDIR/home
    mkdir -p "$HOME" "$TMPDIR/work"
    python3 ${./checks/voices-heard-test.py} "$TMPDIR/work" ${lib.escapeShellArgs voices}
    touch "$out"
  '';
  sentence = "Hello. This is a voice of long ago.";
  retroVoices = pkgs.callPackage ./retro-voices.nix {
    retro-tts-pack = sonaApps.retro-tts-pack.packages.x86_64-linux.default;
  };
  # What the pack's own command calls two of the engines.
  retroNames = { microsoft-sapi5 = "mssam"; microsoft-speech-platform = "onecore"; };

  # The core: a fault here can take speech away or stop a computer
  # starting. New versions of these go in only after a whole Sona was
  # built, started in a virtual machine and heard to speak. The programs of
  # program-versions.json that belong to it say so there ("part": "core").
  coreInputs = [ "nixpkgs" "linda" "home-manager" "retro-tts-pack" ];

  inputProofs = {
    postroom = app "postroom";
    station = app "station";
    # Its helper is tested by the "programs" check (checks/bt-pair-test.py).
    sona-bt-pair = {
      packages = [ p.sona-bt-pair ];
      tests = [ (programStarts (withEntry p.sona-bt-pair "sona-bt-pair --window")) ];
    };
    sonobus = app "sonobus";
    sonobus-window = app "sonobus";
    space-battles = app "space-battles";
    # Only the install disc uses it, and the refresh works the disc out
    # when it moves; building a disc for it would take an hour.
    sona-linux-installer = elsewhere;
    sona-studio = tested [ c.studio c.studio-effects c.studio-instruments ] (app "sona-studio");
    sona-mud = app "sona-mud";
    sona-jukebox = app "sona-jukebox";
    talking-maps = app "talking-maps";
    audiovault-desktop = app "audiovault-desktop";
    virtual-cables = app "virtual-cables";
    sona-chat = tested [ c.barnard ] (together [
      { packages = [ p.barnard p.sona-chat-engine ]; tests = [ ]; }
      (app "sona-barnard")
    ]);
    barnard-window = tested [ c.chat-window ] (app "sona-barnard");
    teamtalk-bot = {
      packages = [
        (pkgs.callPackage "${sonaApps.teamtalk-bot}/package.nix" { inherit (recipes) teamtalk-sdk; })
      ];
      tests = [ c.teamtalk-bot ];
    };
    # Sona's sound packs and Codex Access are part of the system itself:
    # the "programs" check, which the refresh always runs, builds with them.
    codex-access = elsewhere;
    sound-packs = elsewhere;
    coderabbit = app "coderabbit";
    sona-media-center = app "sona-media-center";
    purple-desserts = app "purple-desserts";
    storyshelf = app "storyshelf";
    sona-magnifier = app "sona-magnifier";
    sona-virtual-machines = app "sona-virtual-machines";
    # The core's own proof (a whole Sona that speaks) is always made.
    nixpkgs = elsewhere;
    linda = elsewhere;
    home-manager = elsewhere;
    retro-tts-pack = {
      packages = [ retroVoices ];
      tests = [
        (heard "retro-voices" (map
          (engine: "${engine}=${retroVoices}/bin/retro-tts --engine ${retroNames.${engine} or engine} "
            + "--output {out} --text '${sentence}'")
          retroVoices.engines))
      ];
    };
  };

  # The programs whose version is in program-versions.nix: the package
  # itself (its downloads are fetched through it, for their fingerprints),
  # and more to prove it with.
  recipes = {
    antigravity-cli = pkgs.antigravity-cli;
    arrow-shooter = teamPrograms.arrow-shooter;
    brailleblaster = recipe ./brailleblaster.nix;
    brave = pkgs.brave;
    claude-code = pkgs.claude-code;
    codex = recipe ./codex.nix;
    cthulhu = recipe ./cthulhu.nix;
    dectalk = recipe ./dectalk.nix;
    dectalk-pc = recipe ./dectalk-pc.nix;
    fenrir = recipe ./fenrir.nix;
    freight-fate = teamPrograms.freight-fate;
    i38 = recipe ./i38.nix;
    lindeck-classic = recipe ./lindeck-classic.nix;
    mega-city = recipe ./mega-city.nix;
    open-world = p.open-world;
    # Its tests are in the "programs" check, which the refresh always runs.
    pockettts-linda = recipe ./pockettts-linda.nix;
    rsgames = recipe ./rsgames.nix;
    steam-audio = recipe ./steam-audio.nix;
    teamtalk = recipe ./teamtalk.nix;
    teamtalk-sdk = recipe ./teamtalk-sdk.nix;
    the-killer = recipe ./the-killer.nix;
  };
  moreTests = {
    codex = [ c.codex-window ];
    # Fenrir and Cthulhu speak in the core's own virtual machine test.
    fenrir = [ p.sona-console-menu-test ];
    dectalk = [
      (heard "dectalk" [ "dectalk:11025=sh -c '${recipes.dectalk}/say -fo stdout:raw -a \"${sentence}\" > {out}'" ])
    ];
    dectalk-pc = [ c.dectalk-pc ];
    i38 = [ c.i38-tools c.i38-background c.i38-ocr p.sona-i3-test ];
    lindeck-classic = [ p.sona-lindeck-test ];
    teamtalk = [ p.sona-teamtalk-test ];
    teamtalk-sdk = [ c.teamtalk-bot ];
  };

  # The programs that people add, as a Sona computer gets them
  # (newest-programs.nix, sona-tools.nix).
  newest = import ./newest-programs.nix {
    inherit lib pkgs;
    inherit (config.nixpkgs) config overlays;
    list = lib.importJSON ./newest-programs.json;
  };
  added = name: (newest.pick name (newest.get name pkgs)).program;
  readable = lib.attrNames (import ./readable-programs.nix pkgs pkgs);

  inputNames = lib.attrNames (removeAttrs inputs [ "self" ]);
  versionNames = lib.attrNames (import ./program-versions.nix lib);

  # NixOS's programs whose version Sona keeps itself (the overlays in
  # sona.nix). The refresh asks for a new version with a made-up fingerprint,
  # and Nix names the right one (fingerprint in tools/refresh-programs.py).
  # Here each is asked for like that, at the very version that NixOS has.
  # (Not Claude Code: Anthropic's own list names its fingerprints.)
  nixosPrograms = [ "antigravity-cli" "brave" ];
  askedWithFake = name:
    (pkgs.extend (_: before: {
      sonaVersions = before.sonaVersions // {
        ${name} = before.sonaVersions.${name} // {
          inherit (inputs.nixpkgs.legacyPackages.x86_64-linux.${name}) version;
          hash = lib.fakeHash;
        };
      };
    })).${name};

  proofs = lib.mapAttrs (_: program) teamPrograms
    // lib.mapAttrs (name: package: tested (moreTests.${name} or [ ]) (program package)) recipes
    // {
      # A library: these two use it.
      steam-audio = together [
        { packages = [ recipes.steam-audio ]; tests = [ ]; }
        (app "sona-mud")
        (app "space-battles")
      ];
    }
    // inputProofs;
in
{
  # The inputs, by the part of the refresh that moves them.
  inputs = {
    core = lib.intersectLists inputNames coreInputs;
    programs = lib.subtractLists coreInputs inputNames;
  };
  # NAME = { packages = [ ]; tests = [ ]; }, for inputs, versions and team
  # programs. A computer that has a program can't be updated at all when one
  # of its packages does not build; a test that fails is that program's own
  # trouble.
  inherit proofs;
  # The package whose build fetches a program's downloads.
  inherit recipes;
  # NAME = [ ]: the tests of a program with a recipe in Sona besides that it
  # starts. Before a new version goes to the weekly Sona ahead of the rest,
  # that Sona's own tests try it too (tools/publish-app-pins.sh): its Codex
  # Window, say, is older than the one the version was tried with here.
  inherit moreTests;
  # For tools/newest-programs.py, which makes the list of programs that people
  # get in their newest version.
  added = {
    mine = {
      # What Sona computers have, by the names of the packages. (KDE's programs
      # are not among them: newest-programs.nix.)
      parts = with everyDesktop; lib.unique (map (p: p.pname or (lib.getName p)) (lib.filter lib.isDerivation (
        environment.systemPackages ++ lib.concatMap (user: user.home.packages) (lib.attrValues home-manager.users)
        ++ systemd.packages ++ services.dbus.packages ++ services.udev.packages ++ fonts.packages
        ++ xdg.portal.extraPortals)));
      # The programs that Sona makes in a way of its own (its overlays), and
      # the ones that it changes only so that they can be read.
      changed = lib.subtractLists readable
        (lib.concatMap (overlay: lib.attrNames (overlay pkgs pkgs)) config.nixpkgs.overlays);
      inherit readable;
    };
    # One of them, started: as people would get it now, and in the version of
    # Sona's own NixOS.
    starts = name: programStarts (added name);
    startsNow = name: programStarts (newest.get name pkgs);
    # Where these are in the Nix store of a computer that adds them.
    paths = names: lib.genAttrs names (name:
      let p = added name; in map (output: p.${output}.outPath) (p.meta.outputsToInstall or [ "out" ]));
  };
  # What is in Sona but has no proof here, in words; empty when all is well.
  unproven =
    map (name: "the flake input ${name} (inputProofs in refresh.nix)")
      (lib.subtractLists (lib.attrNames inputProofs) inputNames)
    ++ map (name: "${name} in program-versions.nix (recipes in refresh.nix)")
      (lib.subtractLists (lib.attrNames recipes) versionNames)
    # Its tests would never be made again when something else changes it.
    ++ map (name: "${name}, which has tests in refresh.nix but no packages")
      (lib.attrNames (lib.filterAttrs (_: x: x.tests != [ ] && x.packages == [ ]) proofs));
  # The programs whose overlay in sona.nix does not hand the made-up
  # fingerprint on; empty when all is well. Brave's took NixOS's own package
  # when that had the same version. That one builds, so Nix would have named
  # no fingerprint, and Brave would have stayed at its old version, every
  # day, just when NixOS was quick.
  lostFingerprints = lib.filter (name: (askedWithFake name).src.outputHash != lib.fakeHash) nixosPrograms;
}

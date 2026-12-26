# checks/newest-programs-check.nix: newest-programs.nix on a made-up computer,
# with made-up releases of NixOS. Only the Nix language works here: nothing is
# downloaded and nothing is built. flake.nix evaluates it with every system
# (newestChecked); by hand:
#
#     nix-instantiate --eval --strict checks/newest-programs-check.nix \
#       --arg lib '(import <nixpkgs> { }).lib'
#
# It gives the checks that fail, in words: an empty list when all is well.
# What it proves:
#   - A program on the list comes in its newest version, from its release, and
#     every other one from Sona's own NixOS. So does one that Sona's NixOS has
#     caught up with, or that the release does not give.
#   - What the person allows (programs that are not free, say) counts in the
#     release too. A computer that builds programs in a way of its own, or
#     changes one itself, keeps what it has.
#   - What Sona changes so that a program can be read is changed there too.
#   - With the KDE desktop, KDE's programs come with it.
#   - A release that nobody uses is never fetched, and with the setting off
#     none is.
#   - Sona Manager is told exactly what this computer would install.
{ lib }:

let
  # A release gives programs, as nixpkgs does.
  release = version: { system, config, overlays }:
    let
      new = {
        type = "derivation";
        drvPath = "/drv";
        allowed = config.allowUnfree or false;
        inherit version;
      };
      own = {
        editor = new;
        caught-up = new;
        slow = new;
        gone = new;
        refused = throw "NixOS calls this one unsafe";
        moved = throw "this one has another name now";
        library = { };
        kdePackages.video = new;
        google-chrome = new // { override = changes: new // changes; };
        telegram-desktop = new // { overrideAttrs = f: new // f { }; };
      };
    in
    builtins.foldl' (all: overlay: all // overlay all all) own overlays;

  # Sona's own NixOS, with an older version of nearly everything.
  program = version: { type = "derivation"; drvPath = "/drv"; inherit version; };
  pkgs = {
    stdenv.hostPlatform.system = "x86_64-linux";
    editor = program "1.9";
    caught-up = program "2.0";
    slow = program "1.0";
    refused = program "1.0";
    moved = program "1.0";
    library = program "1.0";
    google-chrome = program "1.0";
    telegram-desktop = program "1.0";
    other = program "1.0";
    unlisted = program "1.0";
    kdePackages.video = program "1.0";
    gone = throw "NixOS calls this version unsafe";
  };

  computer = settings: import ../newest-programs.nix ({
    inherit lib pkgs;
    source = rev: _: if rev == "unused" then throw "a release that nobody uses was fetched" else "files of ${rev}";
    programsIn = files: release (if files == "files of newest" then "2.0" else "1.5");
    list.releases = {
      newest.programs = lib.genAttrs [
        "editor" "caught-up" "gone" "refused" "moved" "library" "kdePackages.video" "google-chrome" "telegram-desktop"
      ] (_: "2.0");
      earlier.programs.slow = "1.5";
      unused.programs.other = "9.0";
    };
  } // settings);
  sona = computer { };
  pick = newest: name: newest.pick name (newest.get name pkgs);
  # Its version, and where it comes from.
  gets = newest: name:
    let it = pick newest name; in
    "${it.program.version or "nothing"} from ${if it.rev == null then "Sona's NixOS" else it.rev}";
  own = name: "${pkgs.${name}.version} from Sona's NixOS";

  readable = import ../readable-programs.nix;
  tests = {
    "a program on the list comes in its newest version" = gets sona "editor" == "2.0 from newest";
    "one in a group too" = gets sona "kdePackages.video" == "2.0 from newest";
    "one that stayed with an earlier release comes from that one" = gets sona "slow" == "1.5 from earlier";
    "one that is not on the list comes from Sona's own NixOS" = gets sona "unlisted" == own "unlisted";
    "and so does one that Sona's NixOS has caught up with" = gets sona "caught-up" == own "caught-up";
    "one whose version in Sona's own NixOS is refused comes from the release" = gets sona "gone" == "2.0 from newest";
    "one that the release refuses stays as it is" = gets sona "refused" == own "refused";
    "one that has another name there too" = gets sona "moved" == own "moved";
    "and one that is no program there" = gets sona "library" == own "library";
    "a name that nobody has gives nothing" = gets sona "no-such-program" == "nothing from Sona's NixOS";

    "switched off, everything comes from Sona's own NixOS" =
      gets (computer { on = false; }) "editor" == own "editor";
    "what the person allows is allowed there too" =
      (pick (computer { config.allowUnfree = true; }) "editor").program.allowed
      && !(pick sona "editor").program.allowed;
    "a computer that builds programs in a way of its own keeps to its own NixOS" =
      gets (computer { config = { allowUnfree = true; cudaSupport = true; }; }) "editor" == own "editor";
    "a program that this computer changes itself stays the one it made" =
      gets (computer { overlays = [ (_: _: { editor = null; }) ]; }) "editor" == own "editor";
    "and the others still come in their newest version" =
      gets (computer { overlays = [ (_: _: { editor = null; }) ]; }) "slow" == "1.5 from earlier";
    "with the KDE desktop, KDE's programs come from the same NixOS as the desktop" =
      gets (computer { kde = true; }) "kdePackages.video" == "1.0 from Sona's NixOS"
      && !((computer { kde = true; }).offers.newest.programs ? "kdePackages.video");
    "and the others in their newest version" = gets (computer { kde = true; }) "editor" == "2.0 from newest";
    "Sona's own changes to two programs don't count as that" =
      gets (computer { overlays = [ readable ]; }) "google-chrome" == "2.0 from newest";
    "but the person's do" =
      gets (computer { overlays = [ readable (_: _: { google-chrome = null; }) ]; }) "google-chrome" == own "google-chrome";
    "Google Chrome is told of the screen reader there too" =
      (pick sona "google-chrome").program.commandLineArgs == "--force-renderer-accessibility";
    "and Telegram" = lib.hasInfix "ACCESSIBILITY_ALWAYS_ON" (pick sona "telegram-desktop").program.preFixup;

    "the files of a release can be kept" = sona.source "newest" == "files of newest";
    "Sona Manager is told what is on the list" = sona.offers.newest.programs ? editor && sona.offers.unused.programs == { other = "9.0"; };
    "but not what Sona's own NixOS has caught up with" = !(sona.offers.newest.programs ? caught-up);
    "nor what this computer keeps as it is" =
      !((computer { overlays = [ (_: _: { editor = null; }) ]; }).offers.newest.programs ? editor);
    "one whose version in Sona's own NixOS is refused is named" = sona.offers.newest.programs ? gone;
    "and nothing is with the setting off" =
      lib.all (r: r.programs == { }) (lib.attrValues (computer { on = false; }).offers);
  };
in
lib.attrNames (lib.filterAttrs (_: ok: !ok) tests)

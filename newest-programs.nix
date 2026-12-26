# newest-programs.nix: the programs that people add, in their newest version.
#
# Sona stands on NixOS's stable branch. That is right for what a computer
# must do every morning: start, sound and speak. But that branch gets few new
# versions of programs: most stay as they were on the day it was made, for
# half a year. So a program that somebody added with Sona Manager (All
# Software, or "sona add NAME") comes from NixOS's newest branch when that one
# has a newer version, and everything else stays where it is.
#
# Which programs those are is in newest-programs.json. The daily version
# refresh makes that list (tools/newest-programs.py); nobody writes it by hand:
#
#   { "releases": { "COMMIT OF NIXPKGS": { "narHash": FINGERPRINT, "of": DAY,
#                                          "programs": { NAME: VERSION } } } }
#
# On it are only programs that
#   - are newer there than in Sona's own NixOS,
#   - NixOS offers ready-built, so that no computer has to build one (the few
#     that NixOS may not pass on, such as Discord, were built and started
#     by the refresh),
#   - are no part of Sona itself, and nothing that other programs load into
#     themselves (sound plugins, say): a part made for a newer system does not
#     work inside a program made for an older one. KDE's programs load parts of
#     each other. On a computer with the KDE desktop, they come with it, from
#     Sona's own NixOS, so that all are from the same one.
# When a new release has a fault in one program, that one stays with the
# release it had, by itself. So it does not go back to an older version (which
# may not be able to read the files of the newer one), and holds back no other.
# After 90 days it leaves its release all the same: an old release gets no
# security fixes.
#
# What it costs: a computer with such a program downloads a second list of
# programs (45 MB), works a few seconds longer at each change, and has some
# parts twice, 1 to 2 GB, as the newest programs stand on newer ones. A
# computer without any pays nothing: releases are only fetched when used.
#
# To switch it off on one computer: Sona Manager, Settings, search for
# "newest", or in configuration.nix:
#     sona.newestPrograms = false;
#
# checks/newest-programs-check.nix tests this file with made-up programs.
{ lib, pkgs, list
, on ? true
  # Whether this computer has the KDE desktop.
, kde ? false
  # The computer's own nixpkgs.config and nixpkgs.overlays.
, config ? { }
, overlays ? [ ]
  # Where a release's files are: {its commit} {its entry on the list}. And
  # the programs in them. (The test has its own for both.)
, source ? (rev: release: (builtins.fetchTree {
    type = "github";
    owner = "NixOS";
    repo = "nixpkgs";
    inherit rev;
    inherit (release) narHash;
  }).outPath)
, programsIn ? import
}:

let
  # NAME = { rev, version }
  listed = lib.concatMapAttrs
    (rev: release: lib.mapAttrs (_: version: { inherit rev version; }) release.programs)
    list.releases;

  # What Sona changes in other people's programs so that they can be read is
  # changed in the newest ones as well.
  readable = import ./readable-programs.nix;

  sources = lib.mapAttrs source list.releases;
  packages = lib.mapAttrs (_: files: programsIn files {
    inherit (pkgs.stdenv.hostPlatform) system;
    config = lib.intersectAttrs permissions config;
    overlays = [ readable ];
  }) sources;

  # Settings that only say what may be installed. With any other, such as
  # cudaSupport, this computer builds programs in a way of its own: those are
  # not the ready-built ones, and it keeps to its own NixOS.
  permissions = {
    allowUnfree = null;
    allowUnfreePredicate = null;
    allowInsecurePredicate = null;
    permittedInsecurePackages = null;
  };
  plain = removeAttrs config (builtins.attrNames permissions) == { };

  # A program that this computer changes itself, in an overlay of its own,
  # stays the one it made. (An overlay's names can be read without making
  # anything of it.)
  changed = lib.concatMap (overlay: builtins.attrNames (overlay pkgs pkgs)) overlays;
  own = name:
    let top = builtins.head (lib.splitString "." name); in
    lib.count (n: n == top) changed > (if readable pkgs pkgs ? ${top} then 1 else 0);

  usable = if !(on && plain) then { } else
    lib.filterAttrs (name: _: !(own name || (kde && lib.hasPrefix "kdePackages." name))) listed;

  # What has this name, or null when that is no program.
  at = name: from:
    let found = builtins.tryEval (lib.attrByPath (lib.splitString "." name) null from); in
    if found.success && lib.isDerivation found.value then found.value else null;

  # The program for a name, or null when there is none that can be used.
  get = name: from:
    let p = at name from; in
    if p != null && (builtins.tryEval p.drvPath).success then p else null;

  # Whether the one on the list is newer than this one of Sona's own NixOS.
  newer = name: here:
    here == null || lib.versionOlder (here.version or (lib.getVersion here)) listed.${name}.version;

  pick = name: here:
    let newest = get name packages.${listed.${name}.rev}; in
    if usable ? ${name} && newer name here && newest != null
    then { program = newest; inherit (listed.${name}) rev; }
    else { program = here; rev = null; };
in
{
  # The program for a name that somebody added: { program, rev }. here: the
  # one of Sona's own NixOS (null if that has none, or none it would install).
  # rev: the release it comes from, null for Sona's own NixOS.
  inherit pick get;
  # The files of a release that is used, which the computer must keep: it
  # needs them at every change, also without the internet.
  source = rev: sources.${rev};
  # What this computer would install in a newer version, for Sona Manager, in
  # the shape of newest-programs.json. (Of its own programs, only the versions
  # are looked at here. That takes half a second for all of them.)
  offers = lib.mapAttrs
    (_: release: release // {
      programs = lib.filterAttrs (name: _: usable ? ${name} && newer name (at name pkgs)) release.programs;
    })
    list.releases;
}

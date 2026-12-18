# linda-package.nix: Linda as its own flake builds it, with one change in how
# the sources of its eSpeak NG are fetched.
#
# Linda's flake builds its own eSpeak NG (nix/espeak-ng.nix there), and gets
# eSpeak NG's and Sonic's sources with builtins.fetchTree. That fetch happens
# while a system is being worked out, before anything is built, and Nix does
# not take such a source from the install disc or from a store of ready-built
# parts: it downloads it from GitHub, on every computer whose administrator
# has not fetched it before. A computer being installed never has. So every
# installation stopped with
#     unable to download 'https://github.com/nvaccess/espeak-ng/archive/...'
# whenever GitHub could not be reached, although the disc carries the eSpeak
# NG that is built from that source. (Found on December 17, 2026, with a real
# installation in a virtual machine: with GitHub cut off, Minimal Sona and
# Full Sona both failed; with it, both installed.)
#
# Here the same recipe is read with fetchTree replaced, for a GitHub source
# that names its commit and its hash, by nixpkgs' fetchFromGitHub with the
# same commit and the same hash. That is a fetch Nix only makes when eSpeak NG
# itself has to be built, and it gives the very same files, or fails on the
# hash. Nothing else of Linda's recipe is touched, and whatever commits and
# hashes Linda pins are the ones used: this file names none.
#
# If Linda's flake changes so that this no longer fits (the recipe moved, or
# the package no longer takes an eSpeak NG), Linda is used exactly as its
# flake gives it: working, with the download from GitHub as before. The check
# "linda-sources" in flake.nix fails then, so that we hear of it.

{ linda, system ? "x86_64-linux" }:

let
  upstream = linda.packages.${system}.default;
  recipe = linda + "/nix/espeak-ng.nix";
  lindaPkgs = linda.inputs.nixpkgs.legacyPackages.${system};

  fixedFetch = args:
    if (args.type or "") == "github" && args ? owner && args ? repo && args ? rev && args ? narHash
    then lindaPkgs.fetchFromGitHub { inherit (args) owner repo rev; hash = args.narHash; }
    else builtins.fetchTree args;

  espeak = lindaPkgs.callPackage
    (builtins.scopedImport { builtins = builtins // { fetchTree = fixedFetch; }; } recipe)
    { };

  # Whether Linda's flake still has the shape this file reads: the recipe where
  # it was, and a package that can be given an eSpeak NG and the places it is
  # in (the arguments of nix/linda.nix, which nixpkgs' callPackage records).
  takes = name: (upstream.override.__functionArgs or { }) ? ${name};
  fits = builtins.pathExists recipe
    && (linda.inputs or { }) ? nixpkgs
    && upstream ? override
    && takes "espeak" && takes "runtimeEnv";

  package = upstream.override (old: {
    inherit espeak;
    # The same two places, named again: Linda's build checks that what it was
    # built against is what these say.
    runtimeEnv = (old.runtimeEnv or { }) // {
      LINDA_ESPEAK_LIB = "${espeak}/lib/libespeak-ng.so.1";
      LINDA_ESPEAK_DATA_DIR = "${espeak}/share/espeak-ng-data";
    };
  });
in
{
  inherit fits espeak;
  package = if fits then package else upstream;
}

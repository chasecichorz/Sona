# app-pins.nix: daily app updates on top of the weekly core.
#
# Sona's apps (its optional and team programs: Sona Studio, Sona Media
# Center, Postroom and the rest, each in a repository of its own) come in
# as flake inputs (flake.nix) and as pins in team-software/catalog.json.
# Others have a recipe in Sona, with their version in program-versions.nix
# (Claude Code, TeamTalk, BrailleBlaster, the online games and more).
# The versions in Sona's own flake.lock and those lists move with Sona,
# the "core": on most computers once a week (the stable branch).
#
# To get app fixes sooner, Sona Manager keeps a second, small list next to
# the computer's flake.nix: /etc/nixos/sona-app-pins.json. It is a copy of
# the app versions that passed Sona's checks on main (published every day
# by .github/workflows/app-pins.yml, made by tools/app-pins.py), less any
# app that was open at the time (sona-tools/sona, "sona update apps"):
#
#   { "version": 1,
#     "from": { "rev": "MAIN'S COMMIT", "lastModified": SECONDS },
#     "inputs": { "sona-studio": { "owner": ..., "repo": ..., "rev": ...,
#                                  "narHash": ..., "lastModified": ...,
#                                  "held": false }, ... },
#     "catalog": { "dice-dash-party": { "rev": ..., "hash": ...,
#                                       "version": ... }, ... },
#     "programs": { "claude-code": { "rev": WHAT TELLS TWO VERSIONS APART,
#                                    "set": WHAT ITS RECIPE READS }, ... } }
#
# This file says which source each app is built from. The rules:
#   - The list counts only while it is newer than the core: "from" (the
#     commit of main it was made from) is later than the Sona this computer
#     runs. Once the weekly release has caught up with it, the core's own
#     versions are as new, and the list is passed over as a whole. So an
#     update of the core never takes an app back, and the list never has to
#     be cleaned up.
#   - Only an app the core knows, from the same repository as the core's,
#     and only exact versions (rev and narHash, or rev and hash), so the
#     list can't bring in anything else, and Nix checks each download.
#     Of a program with a recipe in Sona it says only the version and the
#     fingerprints: where it is downloaded from is written in the recipe.
#     Those that are part of the core (the speech programs and the
#     desktops: "part": "core") are never taken from the list.
#   - An app kept back because it was open ("held") counts only if it is
#     not older than the core's own version.
# Nothing else of the core changes: flake.lock is never touched here, and
# only the apps' own builds differ, so an app update is quick. Each one is
# still a NixOS generation, and the list is one of the files Recent
# Changes and Undo put back (managed_files in sona-tools/sona).
{ lib, lock, inputs, names, pins, coreTime, catalog, programs ? { } }:

let
  nodes = lock.nodes or { };
  rootInputs = nodes.root.inputs or { };
  coreNode = name:
    let key = rootInputs.${name} or null; in
    if builtins.isString key then (nodes.${key}.locked or { }) else { };
  isText = x: builtins.isString x && x != "";
  fresh = builtins.isAttrs pins && builtins.isInt (pins.from.lastModified or null)
    && pins.from.lastModified > coreTime;

  inputPins = if fresh && builtins.isAttrs (pins.inputs or null) then pins.inputs else { };
  usableInput = name:
    let
      p = inputPins.${name} or null;
      core = coreNode name;
    in
    builtins.isAttrs p && (core.type or "") == "github"
    && (p.owner or "") == core.owner && (p.repo or "") == core.repo
    && isText (p.rev or null) && isText (p.narHash or null)
    && builtins.isInt (p.lastModified or null)
    && (!(p.held or false) || p.lastModified >= (inputs.${name}.lastModified or 0));
  pinnedNames = lib.filter usableInput names;
  fetched = lib.genAttrs pinnedNames (name:
    let p = inputPins.${name}; in
    builtins.fetchTree {
      type = "github";
      inherit (p) owner repo rev narHash;
    });

  catalogPins = if fresh && builtins.isAttrs (pins.catalog or null) then pins.catalog else { };
  usableEntry = id:
    let
      p = catalogPins.${id};
      core = catalog.${id} or { };
    in
    builtins.isAttrs p && isText (core.repo or null) && isText (core.rev or null)
    && isText (p.rev or null) && isText (p.hash or null) && isText (p.version or null)
    && (p.repo or core.repo) == core.repo;
  pinnedEntries = lib.filter usableEntry (builtins.attrNames catalogPins);

  appPrograms = lib.filterAttrs (_: p: (p.part or "") != "core") programs;
  programPins = if fresh && builtins.isAttrs (pins.programs or null) then pins.programs else { };
  usableProgram = name:
    let p = programPins.${name}; in
    appPrograms ? ${name} && builtins.isAttrs p && isText (p.rev or null)
    && builtins.isAttrs (p.set or null) && isText (p.set.version or null);
  pinnedPrograms = lib.filter usableProgram (builtins.attrNames programPins);
in
{
  # Every app input's source: the pinned one, or the core's own.
  inputs = lib.genAttrs names (name: fetched.${name} or inputs.${name});
  # Only the pinned sources, which the computer must keep (extraDependencies).
  pinnedSources = map (name: fetched.${name}.outPath) pinnedNames;
  # team-software/catalog.json entries to use instead (rev, hash, version).
  catalog = lib.genAttrs pinnedEntries (id: {
    inherit (catalogPins.${id}) rev hash version;
  });
  # program-versions.nix entries to use instead.
  programs = lib.genAttrs pinnedPrograms (name: appPrograms.${name} // programPins.${name}.set);
  # What this system was built with, for Sona Manager (/etc/sona/app-versions.json).
  versions = {
    version = 1;
    core = { lastModified = coreTime; };
    from = if fresh then pins.from else null;
    inputs = lib.genAttrs names (name:
      let s = fetched.${name} or inputs.${name}; in {
        rev = s.rev or "";
        lastModified = s.lastModified or 0;
        pinned = builtins.elem name pinnedNames;
      });
    catalog = lib.mapAttrs (id: e:
      let pinned = builtins.elem id pinnedEntries; in {
        rev = if pinned then catalogPins.${id}.rev else e.rev;
        version = if pinned then catalogPins.${id}.version else (e.version or "");
        inherit pinned;
      }) (lib.filterAttrs (_: e: isText (e.repo or null) && isText (e.rev or null)) catalog);
    programs = lib.mapAttrs (name: core:
      let pinned = builtins.elem name pinnedPrograms; in {
        rev = if pinned then programPins.${name}.rev else core.rev or core.version;
        version = if pinned then programPins.${name}.set.version else core.version;
        inherit pinned;
      }) appPrograms;
  };
}

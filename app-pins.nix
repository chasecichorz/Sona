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
# An app that did not move with the list (it was open, say) has the version
# from before in it, with "held": true and, as "from", the time of the list
# that version came from.
#
# This file says which source each app is built from. The rules:
#   - The list counts only while it is newer than the core: "from" (the
#     commit of main it was made from) is later than the Sona this computer
#     runs. Once the weekly release has caught up with it, the core's own
#     versions are as new, and the list is passed over as a whole. So an
#     update of the core never takes an app back, and the list never has to
#     be cleaned up.
#   - The same goes for each held app by itself: it counts only while the
#     list it came from is newer than the core. A version from before the
#     core, built by the core's newer recipe, might not build, and then no
#     update of Sona itself would go in either. (Where the time isn't noted,
#     by a Sona from before 2027: an input counts if it is not older than
#     the core's own version, and the others don't.)
#   - Only an app the core knows, from the same repository as the core's,
#     and only exact versions (rev and narHash, or rev and hash), so the
#     list can't bring in anything else, and Nix checks each download.
#     Of a program with a recipe in Sona it says only the version and the
#     fingerprints: where it is downloaded from is written in the recipe.
#     Those that are part of the core (the speech programs and the
#     desktops: "part": "core") are never taken from the list.
#   - A version is part of an address in most recipes. So the list may
#     hold only plain words (no "/", no "..") and fingerprints: nothing in
#     it can lead a download to another place.
#   - A program's entry must have everything of the core's own entry that
#     tells its download (its version and every fingerprint), and nothing is
#     taken from it that the core's entry doesn't have.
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
  listTime = if builtins.isAttrs pins then pins.from.lastModified or null else null;
  fresh = builtins.isInt listTime && listTime > coreTime;
  kind = name: if fresh && builtins.isAttrs (pins.${name} or null) then pins.${name} else { };

  # What may stand in the list: plain words and fingerprints.
  isWord = x: builtins.isString x && builtins.match "[A-Za-z0-9][A-Za-z0-9.+_:-]*" x != null
    && builtins.match ".*[.][.].*" x == null;
  isPrint = x: builtins.isString x && builtins.match "sha(256|512)-[A-Za-z0-9+/]+=*" x != null;
  isCommit = x: builtins.isString x && builtins.match "[0-9a-f]{40}" x != null;
  harmless = x:
    if builtins.isAttrs x then builtins.all harmless (builtins.attrValues x)
    else if builtins.isList x then builtins.all harmless x
    else !(builtins.isString x) || x == "" || isWord x || isPrint x;

  # When main had the version a pin names: noted in a held one.
  timeOf = p: p.from or (if p.held or false then null else listTime);
  current = p: builtins.isInt (timeOf p) && timeOf p > coreTime;

  inputPins = kind "inputs";
  usableInput = name:
    let
      p = inputPins.${name} or null;
      core = coreNode name;
    in
    builtins.isAttrs p && (core.type or "") == "github"
    && (p.owner or "") == core.owner && (p.repo or "") == core.repo
    && isCommit (p.rev or null) && isPrint (p.narHash or null)
    && builtins.isInt (p.lastModified or null)
    && (current p || timeOf p == null && p.lastModified >= (inputs.${name}.lastModified or 0));
  pinnedNames = lib.filter usableInput names;
  fetched = lib.genAttrs pinnedNames (name:
    let p = inputPins.${name}; in
    builtins.fetchTree {
      type = "github";
      inherit (p) owner repo rev narHash;
    });

  catalogPins = kind "catalog";
  usableEntry = id:
    let
      p = catalogPins.${id};
      core = catalog.${id} or { };
    in
    builtins.isAttrs p && builtins.isString (core.repo or null) && builtins.isString (core.rev or null)
    && isWord (p.rev or null) && isPrint (p.hash or null) && isWord (p.version or null)
    && (p.repo or core.repo) == core.repo && current p;
  pinnedEntries = lib.filter usableEntry (builtins.attrNames catalogPins);

  appPrograms = lib.filterAttrs (_: p: (p.part or "") != "core") programs;
  programPins = kind "programs";
  # Of a program's entry, what the core's own has too. Not where it comes
  # from (program-versions.json): that is for the daily refresh.
  taken = name:
    let core = removeAttrs appPrograms.${name} [ "from" "repo" "branch" "tag" "folder" "file" "why" ]; in
    lib.filterAttrs (field: value:
      core ? ${field} && builtins.typeOf value == builtins.typeOf core.${field})
      programPins.${name}.set;
  # What tells its download: the version and every fingerprint, in fields of
  # their own or in a set (Claude Code's "platforms").
  complete = name:
    let core = appPrograms.${name}; in
    builtins.all (field: taken name ? ${field}) (lib.filter
      (field: builtins.elem field [ "version" "rev" "build" ]
        || builtins.match ".*[hH]ash" field != null || builtins.isAttrs core.${field})
      (builtins.attrNames core));
  usableProgram = name:
    let p = programPins.${name}; in
    appPrograms ? ${name} && builtins.isAttrs p && isWord (p.rev or null)
    && builtins.isAttrs (p.set or null) && isWord (p.set.version or null)
    && harmless (taken name) && complete name && current p;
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
  programs = lib.genAttrs pinnedPrograms (name: appPrograms.${name} // taken name);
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
      }) (lib.filterAttrs (_: e: builtins.isString (e.repo or null) && builtins.isString (e.rev or null)) catalog);
    programs = lib.mapAttrs (name: core:
      let pinned = builtins.elem name pinnedPrograms; in {
        # (What tells two versions apart, as tools/app-pins.py writes it.)
        rev = if pinned then programPins.${name}.rev
          else core.rev or (core.version + lib.optionalString (core ? build) "-${core.build}");
        version = if pinned then programPins.${name}.set.version else core.version;
        inherit pinned;
      }) appPrograms;
  };
}

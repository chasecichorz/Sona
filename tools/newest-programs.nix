# tools/newest-programs.nix: what tools/newest-programs.py asks Nix about a
# branch of NixOS. nixpkgs: the folder with that branch's files.
{ nixpkgs }:

let
  pkgs = import nixpkgs {
    system = "x86_64-linux";
    # Without the old names of programs, which only point to the new ones.
    config = { allowUnfree = true; allowAliases = false; };
    overlays = [ (import ../readable-programs.nix) ];
  };
  inherit (pkgs) lib;

  # Groups of programs for people. (Sona Manager offers the parts of other
  # desktops too, but those belong to a desktop and come with it.)
  groups = [ "kdePackages" "CuboCore" "eclipses" "jetbrains" ];
  program = name: lib.attrByPath (lib.splitString "." name) null pkgs;
  # A program that NixOS refuses (unsafe, broken, removed) is no answer.
  answers = ask: names: lib.filterAttrs (_: value: value != null) (lib.genAttrs names (name:
    let answer = builtins.tryEval (let a = ask (program name); in builtins.deepSeq a a); in
    if answer.success then answer.value else null));
  plainly = builtins.unsafeDiscardStringContext;
in
{
  # NAME = VERSION, of every program.
  versions = answers
    (p: if lib.isDerivation p then p.version or (lib.getVersion p) else null)
    (builtins.attrNames pkgs ++ lib.concatMap (group: map (name: "${group}.${name}")
      (builtins.attrNames (pkgs.${group} or { }))) groups);

  # What the programs of a list (a JSON file with their names) put on a
  # computer.
  facts = { file }: answers
    (p: {
      drv = plainly p.drvPath;
      # As a computer that has the program installs it.
      outputs = map (output: plainly p.${output}.outPath) (p.meta.outputsToInstall or [ "out" ]);
      name = p.pname or (lib.getName p);
      command = p.meta.mainProgram or null;
      # NixOS's store has nothing that may not be passed on.
      free = lib.all (license: license.free or true) (lib.toList (p.meta.license or [ ]));
    })
    (builtins.fromJSON (builtins.readFile file));

  # Those of a list that NixOS warns of: a known hole that nobody mended.
  unsafe = { file }: answers
    (p: if (p.meta.knownVulnerabilities or [ ]) != [ ] then true else null)
    (builtins.fromJSON (builtins.readFile file));

  # The programs of a list themselves, for nix-instantiate.
  programs = { file }: map program (builtins.fromJSON (builtins.readFile file));

  # Of two lists of versions, the names that are newer in the second.
  newer = { here, there }:
    let old = builtins.fromJSON (builtins.readFile here); in
    builtins.attrNames (lib.filterAttrs
      (name: version: old ? ${name} && lib.versionOlder old.${name} version)
      (builtins.fromJSON (builtins.readFile there)));
}

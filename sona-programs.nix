# sona-programs.nix: programs that come with Sona and can be uninstalled.
#
# Everything in Sona can be uninstalled in Sona Manager (Installed
# Programs, or "sona remove NAME") and put back the same way ("sona add
# NAME"). Programs in the catalog below know their descriptions, sizes and
# any background services or shortcuts that turn off with them; any other
# package in Installed Programs can also be uninstalled by name and put
# back.
#
# The choice is kept in /etc/nixos/sona-programs.json, which flake.nix
# reads into sona.programChoice, like sona-services.json:
#
#     { "base": "full", "removed": [ "sona-studio", "wine" ], "added": [ ] }
#
#   base     "full" (the normal selection) or "minimal" (the entries
#            marked minimal). Optional entries must be added on either base.
#   removed  programs or package names taken out on top of the base
#   added    optional programs, or programs put back on a minimal base
#
# No file means base full and nothing removed: every Sona computer that
# was set up before this file existed stays exactly as it was. Updates
# never write the file; only Sona Manager and the installer do. So a
# program that was removed stays removed through every update, and a
# program Sona gains later comes to a full computer by itself and is only
# offered to a minimal one.
#
# Each catalog program has a switch, sona.programs.ID.enable, which the
# files that install it (sona.nix, sona-desktop.nix, sona-tools.nix,
# home.nix) look at. Something else of Sona's can keep a program that its
# person removed, when it cannot work without it: sona.programs.ID.neededBy
# (Sona Kids keeps Purple Desserts while a kids account's Memory Match
# tile needs it). /etc/sona/programs.json lists the catalog (and any other
# removed package names) with each program's state, for Sona Manager.

{ config, lib, pkgs, ... }:

let
  # One entry per program in the catalog, in the order Sona Manager lists
  # them under Installed Programs (and under Made by the Sona team in
  # All Software when "by" is non-empty).
  #   name      what Sona Manager calls it
  #   by        team member who made it ("" if not a team program)
  #   about     one line on what it is
  #   commands  the commands and package names it brings
  #   minimal   whether Minimal Sona has it
  #   mb        roughly how many megabytes uninstalling it frees once old
  #             versions are cleaned away
  #   with      what else changes when it is removed (said before removing)
  catalog = builtins.fromJSON (builtins.readFile ./sona-tools/catalog.json);
  teamSoftware = builtins.fromJSON (builtins.readFile ./team-software/catalog.json);
  teamPackages = import ./team-software/packages.nix { inherit pkgs; pins = config.sona.appCatalogPins; };
  entries = catalog ++ lib.mapAttrsToList (id: app: {
    inherit id;
    inherit (app) name by about;
    optional = true;
    commands = app.commands or [ ];
    "with" = app."with" or "";
    # A program that came from Sona Community (its name there): Sona
    # Manager then prefers this one, and offers to switch to it.
    fromCommunity = app.fromCommunity or "";
    minimal = false;
    mb = 0;
  }) teamSoftware;
  ids = map (e: e.id) entries;

  choice = config.sona.programChoice;
  base = choice.base or "full";
  rawRemoved = choice.removed or [ ];
  rawAdded = choice.added or [ ];

  entryRemoved = e:
    builtins.elem e.id rawRemoved || lib.any (c: builtins.elem c rawRemoved) e.commands;
  entryAdded = e:
    builtins.elem e.id rawAdded || lib.any (c: builtins.elem c rawAdded) e.commands;
  isOn = e:
    if entryRemoved e then false
    else if entryAdded e then true
    else if e ? follows then on.${e.follows}.enable
    else !(e.optional or false) && (base != "minimal" || (e.minimal or false));

  on = config.sona.programs;
  gone = lib.filter (id: !on.${id}.enable) ids;

  keptCommands = lib.concatMap (e:
    if on.${e.id}.neededBy != [ ] then [ e.id ] ++ e.commands else [ ]
  ) entries;

  filterRemoved = xs:
    if rawRemoved == [ ] then xs
    else lib.filter (p:
      let n = p.pname or (lib.getName p); in
      !(builtins.elem n rawRemoved) || builtins.elem n keptCommands
    ) xs;

  extraRemoved = lib.filter (r:
    !lib.any (e: e.id == r || builtins.elem r e.commands) entries
  ) rawRemoved;

  # Said by a key or a menu entry whose program was uninstalled:
  #     sona-not-installed ID
  # Only on computers where something was uninstalled, so a full computer
  # has exactly the programs it had.
  notInstalled = pkgs.writeShellApplication {
    name = "sona-not-installed";
    runtimeInputs = [ pkgs.coreutils pkgs.speechd pkgs.libnotify pkgs.python3 ];
    text = ''
      name=$(python3 -I -c '
      import json, sys
      try:
          items = json.load(open("/etc/sona/programs.json"))["programs"]
          print(next(p["name"] for p in items if p["id"] == sys.argv[1]))
      except Exception:
          print(sys.argv[1])
      ' "''${1:-}")
      text="$name is not installed. You can put it back in Sona Manager, Installed Programs."
      echo "$text"
      notify-send -a Sona "$name is not installed" "You can put it back in Sona Manager, Installed Programs." 2>/dev/null || true
      # Said aloud too: a notification can go unheard.
      spd-say -- "$text" 2>/dev/null || true
    '';
  };
in
{
  options.environment.systemPackages = lib.mkOption {
    apply = filterRemoved;
  };

  options.sona = {
    appCatalogPins = lib.mkOption {
      type = lib.types.attrs;
      default = { };
      description = ''
        Newer versions of team programs (rev, hash and version by catalog
        id), from daily app updates (app-pins.nix, set in flake.nix).
      '';
    };
    appProgramPins = lib.mkOption {
      type = lib.types.attrs;
      default = { };
      description = ''
        Newer versions of programs with a recipe in Sona (entries of
        program-versions.nix), from daily app updates (app-pins.nix, set
        in flake.nix).
      '';
    };
    programChoice = lib.mkOption {
      type = lib.types.attrs;
      default = { };
      description = ''
        Which of Sona's programs are installed (from
        /etc/nixos/sona-programs.json): { base = "full" or "minimal";
        removed = [ ids ]; added = [ ids ]; }. Empty means full, with
        nothing removed.
      '';
    };
    programs = lib.listToAttrs (map (e: lib.nameValuePair e.id {
      neededBy = lib.mkOption {
        type = lib.types.listOf lib.types.str;
        default = [ ];
        description = ''
          Parts of Sona that cannot work without ${e.name}, and so keep it
          installed even when its person removed it.
        '';
      };
      enable = lib.mkOption {
        type = lib.types.bool;
        default = isOn e || on.${e.id}.neededBy != [ ];
        description = "Whether ${e.name} (${e.about}) is installed. Set by sona-programs.json.";
      };
    }) entries);
    programsCatalog = lib.mkOption {
      type = lib.types.listOf lib.types.attrs;
      default = entries;
      readOnly = true;
      internal = true;
      description = "Sona's catalog programs that can be uninstalled (sona-programs.nix).";
    };
    programsKeptCommands = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = keptCommands;
      readOnly = true;
      internal = true;
      description = "Package and command names kept by neededBy even if removed.";
    };
  };

  config = lib.mkMerge [
    {
      sona.programs.orca.neededBy = lib.optional on.orca-bridge.enable "Orca Bridge";
      environment.systemPackages = lib.concatLists (lib.mapAttrsToList
        (id: package: lib.optional on.${id}.enable package) teamPackages);

      # For Sona Manager's Installed Programs and All Software: every
      # catalog program (plus any other package name removed by hand),
      # whether it is installed now, whether its person removed it, and
      # what keeps it.
      environment.etc."sona/programs.json".text = builtins.toJSON {
        inherit base;
        removed = rawRemoved;
        added = rawAdded;
        programs = map (e: {
          inherit (e) id name by about commands minimal mb;
          "with" = e."with" or "";
          optional = e.optional or false;
          follows = e.follows or "";
          fromCommunity = e.fromCommunity or "";
          installed = on.${e.id}.enable;
          removed = entryRemoved e;
          neededBy = on.${e.id}.neededBy;
        }) entries ++ map (r: {
          id = r;
          name = r;
          by = "";
          about = "part of Sona";
          commands = [ r ];
          "with" = "";
          minimal = true;
          mb = 0;
          installed = false;
          removed = true;
          neededBy = [ ];
        }) extraRemoved;
      };
    }
    (lib.mkIf (gone != [ ]) {
      environment.systemPackages = [ notInstalled ];
    })
  ];
}

# desktops.nix: which desktops this computer has, chosen in Sona Manager's
# Desktops page (or "sona desktop add NAME" / "sona desktop remove NAME").
#
# The desktops are built in only when they are chosen, not put on top of
# everything else: a desktop that is removed takes its programs, its
# login session and its settings defaults with it at the rebuild.
#
#   sona   the Sona desktop (sona-desktop.nix): the Sona Main Menu, no
#          panel, Alt+Tab read aloud, Caja for files
#   mate   MATE, with its panel, menu and Desktop icons
#   i3     i3 with I38, Stormux's accessible setup for it (i38.nix), on
#          X11 like the Sona desktop and MATE: each person's own choice
#   kde    KDE Plasma, on Wayland. Plasma 6.8 has no X11 session any
#          more, so Linda takes its keys there through linda-keyd, its
#          small key service (Linda's own NixOS module), which is switched
#          on with KDE. Sona's own keys (the Super key menu, Sona's Alt+Tab,
#          sxhkd) are X11 programs and are not in KDE: KDE's own are.
#   lindeck  LinDeck Classic, Aaron's desktop that works as Windows XP and
#          7 do (lindeck-classic.nix): taskbar, Start menu, Explorer,
#          Control Panel. On X11, each person's own choice, like MATE and i3.
#
# The choice is kept in /etc/nixos/sona-desktops.json, which flake.nix
# reads into sona.desktopChoice:
#
#     { "desktops": [ "sona", "kde" ], "start": "kde" }
#
#   desktops  the desktops installed. No file, or no list, means the Sona
#             desktop and MATE, which every Sona computer had before this
#             file existed. An empty or unknown list means the Sona desktop.
#   start     "kde" to start KDE when anyone logs in. Anything else starts
#             the Sona desktop, MATE, i3 or LinDeck Classic, as each person chose for
#             themselves (~/.config/sona/desktop, sona-desktop.nix). KDE is
#             chosen for the whole computer because the login screen
#             starts it in another way (on Wayland, not X11).
#
# Sona Kids accounts need the Sona desktop's locked session, so the Sona
# desktop stays while there are any, and they start it even when KDE is
# what the others start.
#
# What the rebuild made is in /etc/sona/desktops.json, for Sona Manager:
#     { "installed": [ "sona", "kde" ], "start": "kde" }

{ config, lib, pkgs, linda, ... }:

let
  choice = config.sona.desktopChoice;
  # (A new one also belongs into everyDesktop in flake.nix.)
  known = [ "sona" "mate" "i3" "kde" "lindeck" ];
  raw = choice.desktops or [ "sona" "mate" ];
  picked = lib.filter (d: builtins.elem d raw) known;
  # Sona Kids accounts: the ones named, or on a dedicated kids computer
  # the one that logs in automatically (as kids.nix counts them).
  autoUser = config.services.displayManager.autoLogin.user;
  kidsUsers = config.sona.kids.users
    ++ lib.optional (config.sona.kids.enable && autoUser != null) autoUser;
  kidsOn = kidsUsers != [ ];
  wanted = if picked == [ ] then [ "sona" ] else picked;
  installed = lib.filter (d: builtins.elem d (wanted ++ lib.optional kidsOn "sona")) known;
  has = d: builtins.elem d installed;
  xDesktop = has "sona" || has "mate" || has "i3" || has "lindeck";
  # A Sona Kids account that logs in by itself needs its own session.
  kidLogsIn = config.services.displayManager.autoLogin.enable && builtins.elem autoUser kidsUsers;
  start = if has "kde" && !kidLogsIn && ((choice.start or "") == "kde" || !xDesktop) then "kde" else "x";
in
{
  imports = [ linda.nixosModules.linda-keyd ];

  options.sona.desktopChoice = lib.mkOption {
    type = lib.types.attrs;
    default = { };
    description = "The desktops chosen in Sona Manager (/etc/nixos/sona-desktops.json).";
  };

  options.sona.desktops = {
    installed = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      readOnly = true;
      default = installed;
      description = "The desktops this computer has: sona, mate, i3, kde, lindeck.";
    };
    sona = lib.mkOption { type = lib.types.bool; readOnly = true; default = has "sona"; };
    mate = lib.mkOption { type = lib.types.bool; readOnly = true; default = has "mate"; };
    i3 = lib.mkOption { type = lib.types.bool; readOnly = true; default = has "i3"; };
    kde = lib.mkOption { type = lib.types.bool; readOnly = true; default = has "kde"; };
    lindeck = lib.mkOption { type = lib.types.bool; readOnly = true; default = has "lindeck"; };
    start = lib.mkOption {
      type = lib.types.str;
      readOnly = true;
      default = start;
      description = ''"kde" when KDE starts at log in, "x" for the Sona desktop, MATE, i3 or LinDeck Classic.'';
    };
  };

  config = lib.mkMerge [
    {
      environment.etc."sona/desktops.json".text =
        builtins.toJSON { inherit installed start; } + "\n";
    }

    (lib.mkIf (has "i3") {
      environment.systemPackages = [ (pkgs.callPackage ./i38.nix { }) ] ++ (with pkgs; [
        i3
        # What I38's settings and scripts use.
        dex dialog jq rsync yad xdotool xdg-utils pandoc sox playerctl
        libnotify pamixer xclip xprintidle udiskie acpi bc
        # (Notifications are Sona's own, said aloud: sona-notify.)
      ]);
    })

    (lib.mkIf (has "lindeck") (let lindeck = pkgs.callPackage ./lindeck-classic.nix { }; in {
      # LinDeck Classic. Its session ("LinDeck Classic") is in the login
      # screen's list too; the "sona" session starts it for a person who
      # chose it (sona-desktop.nix). Sona's startup entries start the screen
      # reader in it (linda.desktop, sona.nix), and Sona's password window
      # (sona-desktop.nix). Its own Command Prompt is the terminal for
      # programs in its session only.
      environment.systemPackages = [ lindeck ];
      services.displayManager.sessionPackages = [ lindeck ];
    }))

    (lib.mkIf (has "kde") {
      services.desktopManager.plasma6.enable = true;
      # Linda's keys in a Wayland session.
      services.linda-keyd.enable = true;
      # Plasma's module asks for SDDM's settings but doesn't switch it on;
      # LightDM and Sona's talking login screen start KDE too.
    })

    (lib.mkIf (start == "kde") {
      services.displayManager.defaultSession = lib.mkForce "plasma";
    })
  ];
}

# kids.nix: Sona Kids, a safe, locked, touch-friendly mode for children.
#
# Sona Kids turns an account (or a whole computer) into a locked play mode
# for a small, sighted child. When such an account logs in, sona-session
# (sona-tools/sona-session) does not start the normal Sona desktop at all:
# no menu, no Run window, no file manager, no terminal keys. Instead it
# starts Sona Kids (sona-tools/sona-kids), a full-screen grid of big
# colourful tiles, each one a program a parent chose. There is no way from
# there to a shell, the web, files or another person's account.
#
# Two ways to use it:
#   - On an ordinary Sona: a parent makes a kids account in Sona Manager
#     (Family). Its home folder is kept, like any account, so drawings and
#     game progress last. sona.kids.users then has that account's name
#     (written by sona-extra.nix from sona-users.json).
#   - As a dedicated "Sona Kids" computer or image: sona.kids.enable = true
#     makes the account that logs in automatically a kids account, and
#     locks the text-console keys (flake.nix builds sona-kids-iso this way).
#
# The screen reader is off by default (the child can see). A parent can
# turn it on for a kids account (sona.kids.readerUsers, set from Sona
# Manager's Family tab), from the grown-up window, or with Control+Alt+N,
# so a blind parent can use Sona Kids too.
#
# Leaving Sona Kids needs the parent's password (sona.kids.parent): see
# sona-tools/sona-kids.

{ config, lib, pkgs, ... }:

let
  cfg = config.sona.kids;

  autoLoginUser = config.services.displayManager.autoLogin.user;

  # The kids accounts: the ones named, plus (on a dedicated kids computer)
  # the one that logs in automatically.
  kidsUsers = lib.unique (cfg.users
    ++ lib.optional (cfg.enable && autoLoginUser != null) autoLoginUser);
  active = kidsUsers != [ ];

  # The grown-up whose password leaves Sona Kids. The one named, else the
  # first administrator who is not a kid, else the automatic-login person
  # if they are not a kid. Empty means Sona Kids cannot be left on this
  # computer (a dedicated kids computer with no grown-up account).
  wheelUsers = lib.attrNames (lib.filterAttrs
    (_: u: u.isNormalUser && builtins.elem "wheel" (u.extraGroups or [ ]))
    config.users.users);
  nonKidWheel = lib.subtractLists kidsUsers wheelUsers;
  parent =
    if cfg.parent != "" then cfg.parent
    else if nonKidWheel != [ ] then builtins.head nonKidWheel
    else if autoLoginUser != null && !(builtins.elem autoLoginUser kidsUsers)
    then autoLoginUser
    else "";

  # Sona Kids' launcher and music player (sona-kids.nix).
  sona-kids = pkgs.callPackage ./sona-kids.nix { };

  # The settings a kids session has, in a profile of its own (DCONF_PROFILE
  # sona-kids, set by the session's start in sona-desktop.nix), all locked
  # so nothing in the session can change them. The kids session runs MATE's
  # window manager (Marco), settings daemon and power manager, without
  # MATE's panel, menu or file manager.
  #
  # The keys: on purpose a short, safe list. Control+Alt+Shift+Q is the
  # grown-up's way out, from anywhere, also from inside a full-screen game:
  # Sona Kids comes to the front and asks for the parent's password
  # (sona-kids leave). Control+Alt+N starts the screen reader, so a blind
  # parent can use Sona Kids too (off by default: the child can see).
  # Alt+Tab goes from a game back to Sona Kids (Marco's own switcher). The
  # volume and music keys work. Everything the normal desktop's keys open (a
  # terminal, the menu, the Run window, the file manager, a browser, email,
  # screenshots, the shut down question, help) is switched off.
  off = "disabled";
  kidsSettings = {
    "org/mate/marco/global-keybindings" = {
      run-command-1 = "<Primary><Alt><Shift>q";
      run-command-2 = "<Primary><Alt>n";
      run-command-terminal = off;
      run-command-screenshot = off;
      run-command-window-screenshot = off;
      panel-main-menu = off;
      panel-run-dialog = off;
      # Control+Alt with the arrows stays the screen reader's.
      switch-to-workspace-left = off;
      switch-to-workspace-right = off;
      switch-to-workspace-up = off;
      switch-to-workspace-down = off;
      move-to-workspace-left = off;
      move-to-workspace-right = off;
      move-to-workspace-up = off;
      move-to-workspace-down = off;
    } // lib.genAttrs (map (n: "run-command-${toString n}") (lib.range 3 12)) (_: off);
    "org/mate/marco/keybinding-commands" = {
      command-1 = "sona-kids leave";
      command-2 = "sona-reader restart";
    };
    "org/mate/settings-daemon/plugins/media-keys" = lib.genAttrs [
      "power" "logout" "eject" "home" "search" "email" "control-center"
      "screensaver" "help" "calculator" "messenger" "www" "media"
      "magnifier" "screenreader" "on-screen-keyboard"
    ] (_: "");
    # Keys a person made in MATE's Keyboard Shortcuts: none in Sona Kids.
    "org/mate/settings-daemon/plugins/keybindings" = { active = false; };
    # Programs tell the screen reader what is on the screen; Sona's look
    # and sound pack; no screen lock.
    "org/mate/desktop/interface" = {
      accessibility = true;
      gtk-theme = "Windows XP Luna";
      icon-theme = "Windows XP";
    };
    "org/mate/marco/general" = { theme = "Windows XP Luna"; };
    "org/mate/desktop/sound" = { theme-name = "oxygen"; event-sounds = true; };
    "org/mate/screensaver" = { idle-activation-enabled = false; lock-enabled = false; };
  };

  defaultTiles = [
    { label = "Learn and Play"; command = "gcompris-qt --fullscreen";
      icon = "gcompris"; color = "#1565c0"; }
    { label = "Draw"; command = "tuxpaint"; icon = "tuxpaint"; color = "#2e7d32"; }
    { label = "Stickers"; command = "ktuberling"; icon = "ktuberling"; color = "#ad1457"; }
    { label = "Memory Match"; command = "purple-desserts"; icon = "applications-games"; color = "#6a1b9a"; }
    { label = "Music"; command = "sona-kids music"; icon = "folder-music"; color = "#e65100"; }
  ];
in
{
  options.sona.kids = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Make this a dedicated Sona Kids computer: the account that logs in
        automatically becomes a locked kids account, and the text-console
        keys are blocked. For one kids account on an ordinary computer,
        use sona.kids.users instead (Sona Manager's Family tab does this).
      '';
    };
    users = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      description = ''
        Accounts that log in to Sona Kids instead of the normal desktop.
        Sona Manager's Family tab fills this in from sona-users.json.
      '';
    };
    readerUsers = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      description = ''
        Kids accounts that start the screen reader at login, so a blind
        parent can use Sona Kids. Off by default.
      '';
    };
    parent = lib.mkOption {
      type = lib.types.str;
      default = "";
      description = ''
        The grown-up account whose password leaves Sona Kids. Empty means
        the first administrator who is not a kid is used.
      '';
    };
    tiles = lib.mkOption {
      type = lib.types.listOf (lib.types.attrsOf lib.types.str);
      default = defaultTiles;
      description = ''
        The tiles Sona Kids shows, each one a program a child may open.
        A parent can also keep their own list in a child's
        ~/.config/sona/kids-tiles.json, which wins over this.
      '';
    };
  };

  config = lib.mkMerge [
    {
      # Always there, so a parent (or a test) can see what Sona Kids knows:
      # who the kids are, which start the reader, and the tiles and parent.
      environment.etc."sona/kids-users".text =
        lib.concatStringsSep "\n" kidsUsers + "\n";
      environment.etc."sona/kids-reader-users".text =
        lib.concatStringsSep "\n" cfg.readerUsers + "\n";
      programs.dconf.profiles.sona-kids.databases = [
        { settings = kidsSettings; lockAll = true; }
      ];
      environment.etc."sona/kids.json".text = builtins.toJSON {
        inherit parent;
        tiles = cfg.tiles;
      };
    }

    # The programs and lock-down are only pulled in when Sona Kids is
    # actually used, so an ordinary computer carries none of it.
    (lib.mkIf active {
      environment.systemPackages = [
        sona-kids
        pkgs.gcompris
        pkgs.tuxpaint
        pkgs.kdePackages.ktuberling
        # Carol's Purple Desserts (Memory Match) is installed by sona.nix;
        # see neededBy below.
        pkgs.playerctl
      ];
      # Purple Desserts can be removed (sona-programs.nix). While a tile
      # opens it, Sona Kids keeps it installed, so the tile never opens
      # nothing in front of a child.
      sona.programs.purple-desserts.neededBy = lib.mkIf
        (lib.any (t: builtins.head (lib.splitString " " (t.command or "")) == "purple-desserts")
          cfg.tiles)
        [ "Sona Kids" ];
      # Offered ready-built, like Sona's other own parts (ready-built.nix).
      sona.readyBuilt = [ sona-kids ];
    })

    # A dedicated kids computer: block the text-console keys
    # (Control+Alt+F1 to F12 and Control+Alt+Backspace), so the child
    # cannot leave the graphics session. Only for a whole kids computer,
    # never for one kids account on a computer a grown-up also uses.
    (lib.mkIf cfg.enable {
      services.xserver.enableCtrlAltBackspace = false;
      # In NixOS's own ServerFlags section: Xorg reads only the last one, and
      # a second section of Sona's own made it forget DontZap, so
      # Control+Alt+Backspace still ended the kids session (until December
      # 20, 2026; flake.nix checks it).
      services.xserver.serverFlagsSection = ''
        Option "DontVTSwitch" "on"
      '';
    })
  ];
}

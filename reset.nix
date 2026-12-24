# reset.nix: "Reset this computer" (Sona Manager, sona reset), the part
# that is done when the computer starts again.
#
# Sona Manager makes the new system (back to the installed setup) and
# writes /var/lib/sona/reset-pending.json, then restarts the computer.
# At that start, before anyone can log in, sona-reset-finish (below,
# sona-tools/sona-reset) puts each account's Sona and desktop settings back
# to Sona's own, keeping Linda's voice and speed. It runs before Home
# Manager puts Sona's settings in place for each account, so Home Manager
# then gives them Sona's starting settings again.
#
# After "Remove everything" the computer has no account, and
# /var/lib/sona/first-start is there: then the first-start setup makes a
# new account, in a window that the screen reader reads
# (sona-first-start-graphical below, sona-tools/sona-first-start-graphical).
# The login screen logs in Sona's setup account, sona-setup, which is
# nobody's and has no password, by itself, into a small session of its own:
# the window manager, Linda and the setup window. That automatic login is a
# file in /run, written by the setup's root part only while it waits, so it
# never outlives the setup or a power cut. When the graphics or Linda don't
# come up, the talking text setup (sona-first-start below,
# sona-tools/sona-first-start) takes over on the first text screen by
# itself.

{ config, lib, pkgs, options, ... }:

let
  sona-reset = pkgs.runCommand "sona-reset" { } ''
    install -Dm755 ${./sona-tools/sona-reset} $out/bin/sona-reset
    sed -i '1s|.*|#!${pkgs.python3}/bin/python3|' $out/bin/sona-reset
  '';
  sona-first-start = pkgs.runCommand "sona-first-start" { } ''
    install -Dm755 ${./sona-tools/sona-first-start} $out/bin/sona-first-start
    sed -i '1s|.*|#!${pkgs.python3}/bin/python3|' $out/bin/sona-first-start
    # The install disc's speed chooser and Wi-Fi part, used as they are.
    install -Dm644 ${./installer/sona-start-installer.py} $out/share/sona-first-start/sona_start_installer.py
  '';
  hmUsers = lib.optionals (options ? home-manager) (lib.attrNames config.home-manager.users);
  lightdm = config.services.xserver.displayManager.lightdm.enable;
  # A computer with nobody's account on it: after Remove everything, until
  # the first-start setup has made one. Only then is the setup account
  # there; a computer with people has none (NixOS takes it away), and its
  # home folder and automatic-login link are cleared at the start.
  noPeople = hmUsers == [ ];

  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
  sona-first-start-graphical = pkgs.stdenv.mkDerivation {
    pname = "sona-first-start-graphical";
    version = "2026.12.24";
    dontUnpack = true;
    dontBuild = true;
    nativeBuildInputs = [ pkgs.gobject-introspection pkgs.wrapGAppsHook3 ];
    buildInputs = [ pkgs.gtk3 python ];
    installPhase = ''
      install -Dm755 ${./sona-tools/sona-first-start-graphical} $out/bin/sona-first-start-graphical
      sed -i '1s|.*|#!${python}/bin/python3|' $out/bin/sona-first-start-graphical
    '';
    preFixup = ''
      gappsWrapperArgs+=(
        --prefix PYTHONPATH : "${pkgs.speechd}/${python.sitePackages}"
        --set SONA_FIRST_START_PROGRAM ${sona-first-start}/bin/sona-first-start
        --set SONA_FIRST_START_SHARE ${sona-first-start}/share/sona-first-start
        --set SONA_FIRST_START_LINDA_INI ${./linda/nvda.ini}
        --set SONA_FIRST_START_GRAPHICAL $out/bin/sona-first-start-graphical
      )
    '';
  };
  # The setup's own session (sona-first-start-graphical session). Its
  # script refuses anyone but the setup account, and any time but while
  # the setup waits.
  setupSession = (pkgs.writeTextFile {
    name = "sona-first-start-xsession";
    destination = "/share/xsessions/sona-first-start.desktop";
    text = ''
      [Desktop Entry]
      Type=Application
      Name=Sona first-start setup
      Comment=Only for the first-start setup, after Reset this computer, Remove everything
      Exec=${sona-first-start-graphical}/bin/sona-first-start-graphical session
      DesktopNames=Sona
    '';
  }).overrideAttrs (_: { passthru.providedSessions = [ "sona-first-start" ]; });
in
{
  environment.systemPackages = [ sona-reset sona-first-start-graphical ];

  # The first-start setup's account: the graphical setup's session, and the
  # text setup's voice. Nothing in it but a sound server, Speech Dispatcher
  # and, in the graphical setup, Linda; used only while the setup runs. It
  # never has a password. Its number is 29999: the login screen logs in by
  # itself only accounts numbered 1000 or more, and 1000 stays the
  # person's. (An older one keeps its number, as NixOS never changes it;
  # the setup's root part gives it 29999 when the setup starts.)
  users.users = lib.mkIf noPeople {
    sona-setup = {
      isSystemUser = true;
      uid = 29999;
      group = "sona-setup";
      # Sound, the graphics, and Wi-Fi from the setup window.
      extraGroups = [ "audio" "video" "networkmanager" ];
      home = "/var/lib/sona-setup";
      createHome = true;
      description = "Sona first-start setup voice";
    };
  };
  users.groups = lib.mkIf noPeople { sona-setup = { }; };

  services.displayManager.sessionPackages = lib.mkIf (lightdm && noPeople) [ setupSession ];
  # The setup account's automatic login: a link that LightDM reads, to a
  # file that only exists while the setup waits (and /run is empty at every
  # start). Without the file the link leads nowhere, and LightDM goes on.
  systemd.tmpfiles.rules =
    if noPeople then lib.optionals lightdm [
      "d /etc/lightdm/lightdm.conf.d 0755 root root -"
      "L+ /etc/lightdm/lightdm.conf.d/90-sona-first-start.conf - - - - /run/sona-first-start/lightdm.conf"
    ] else [
      # Once the setup has made an account: nothing of it is left.
      "r /etc/lightdm/lightdm.conf.d/90-sona-first-start.conf"
      "R /var/lib/sona-setup"
    ];

  systemd.services = {
    sona-reset-finish = {
      description = "Finish resetting this computer (Sona Manager, Reset this computer)";
      wantedBy = [ "multi-user.target" ];
      # Before anyone can log in (and before the accounts that stay logged
      # in, "linger", start), and before Home Manager puts the settings in.
      # Before NetworkManager too, which reads the Wi-Fi networks that
      # Remove everything may take away.
      before = [ "systemd-user-sessions.service" "display-manager.service"
                 "NetworkManager.service" ]
        ++ map (n: "home-manager-${n}.service") hmUsers;
      after = [ "local-fs.target" ];
      unitConfig.ConditionPathExists = "/var/lib/sona/reset-pending.json";
      path = [ pkgs.util-linux pkgs.coreutils pkgs.shadow ];
      serviceConfig = {
        Type = "oneshot";
        ExecStart = "${sona-reset}/bin/sona-reset finish --linda-ini ${./linda/nvda.ini}";
        # Many home folders can take a while; it is never cut short.
        TimeoutStartSec = "infinity";
        StandardOutput = "journal+console";
      };
      # Never run again because an update changed it.
      restartIfChanged = false;
    };

    # ===== The first-start setup, after Remove everything =====
    # In a window the screen reader reads (sona-first-start-graphical): its
    # root part, before the login screen, for as long as
    # /var/lib/sona/first-start is there. It writes the automatic login of
    # the setup account, opens the door the window hands its answers
    # through, and starts the talking text setup below by itself when the
    # graphics or the screen reader don't come up. If it fails itself, the
    # text setup starts too (onFailure).
    sona-first-start-graphical = lib.mkIf lightdm {
      description = "Sona's first-start setup, in a window the screen reader reads";
      wantedBy = [ "multi-user.target" ];
      before = [ "display-manager.service" ];
      after = [ "systemd-user-sessions.service" "sona-reset-finish.service"
                "NetworkManager.service" "sound.target" "systemd-tmpfiles-setup.service" ];
      wants = [ "NetworkManager.service" ];
      onFailure = [ "sona-first-start.service" ];
      unitConfig.ConditionPathExists = "/var/lib/sona/first-start";
      path = [ pkgs.shadow pkgs.util-linux pkgs.coreutils pkgs.networkmanager pkgs.kbd
               pkgs.speechd "/run/current-system/sw" ];
      environment.HOME = "/root";
      serviceConfig = {
        # Ready once the automatic login is written: the login screen waits
        # for that.
        Type = "notify";
        NotifyAccess = "main";
        ExecStart = "${sona-first-start-graphical}/bin/sona-first-start-graphical serve";
        TimeoutStartSec = "90";
        StandardOutput = "journal";
        StandardError = "journal";
      };
      restartIfChanged = false;
      stopIfChanged = false;
    };

    # The talking text setup (sona-tools/sona-first-start), on the first
    # text screen: started by the graphical setup's root part when it falls
    # back, or when that part fails. Starting it stops the login screen.
    sona-first-start = {
      description = "Sona's talking first-start setup";
      wantedBy = lib.mkIf (!lightdm) [ "multi-user.target" ];
      after = [ "systemd-user-sessions.service" "sona-reset-finish.service"
                "NetworkManager.service" "sound.target" ];
      wants = [ "NetworkManager.service" ];
      conflicts = [ "getty@tty1.service" "display-manager.service" ];
      unitConfig.ConditionPathExists = "/var/lib/sona/first-start";
      path = [ pkgs.shadow pkgs.util-linux pkgs.coreutils pkgs.networkmanager pkgs.kbd
               pkgs.speechd "/run/current-system/sw" ];
      environment = {
        PYTHONPATH = "${pkgs.speechd}/${pkgs.python3.sitePackages}";
        # nixos-rebuild and nix want a home folder (their cache).
        HOME = "/root";
      };
      serviceConfig = {
        Type = "simple";
        ExecStartPre = "-${pkgs.kbd}/bin/chvt 1";
        ExecStart = "${sona-first-start}/bin/sona-first-start";
        StandardInput = "tty-force";
        StandardOutput = "tty";
        StandardError = "journal";
        TTYPath = "/dev/tty1";
        TTYReset = true;
        TTYVHangup = true;
        TTYVTDisallocate = true;
        TimeoutStartSec = "infinity";
      };
      restartIfChanged = false;
      stopIfChanged = false;
    };
    # While the text setup runs, nothing logs in (its mark is in /run, so a
    # restart clears it); Fenrir doesn't read the screen until the setup is
    # done (sona.nix). The graphical setup comes before the login screen.
    display-manager = {
      after = [ "sona-first-start-graphical.service" ];
      unitConfig.ConditionPathExists = "!/run/sona-first-start/text";
    };
  };
}

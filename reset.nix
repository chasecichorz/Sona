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
# /var/lib/sona/first-start is there: then, instead of the login, the
# talking first-start setup (sona-first-start below,
# sona-tools/sona-first-start) runs on the first text screen and makes a
# new account. Its voice runs in an account of its own, sona-setup, with a
# sound server like a person's.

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
in
{
  environment.systemPackages = [ sona-reset ];

  # The first-start setup's voice: an account with nothing in it but a
  # sound server and Speech Dispatcher, used only while the setup runs.
  users.users.sona-setup = {
    isSystemUser = true;
    group = "sona-setup";
    extraGroups = [ "audio" ];
    home = "/var/lib/sona-setup";
    createHome = true;
    description = "Sona first-start setup voice";
  };
  users.groups.sona-setup = { };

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
    # (sona-tools/sona-first-start). On the first text screen, before
    # anyone can log in, for as long as /var/lib/sona/first-start is there.
    sona-first-start = {
      description = "Sona's talking first-start setup";
      wantedBy = [ "multi-user.target" ];
      after = [ "systemd-user-sessions.service" "sona-reset-finish.service"
                "NetworkManager.service" "sound.target" ];
      wants = [ "NetworkManager.service" ];
      conflicts = [ "getty@tty1.service" ];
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
    # Nothing logs in, and Fenrir doesn't read the screen, until the setup
    # is done.
    display-manager.unitConfig.ConditionPathExists = "!/var/lib/sona/first-start";
  };
}

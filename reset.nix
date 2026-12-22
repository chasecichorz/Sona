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

{ config, lib, pkgs, options, ... }:

let
  sona-reset = pkgs.runCommand "sona-reset" { } ''
    install -Dm755 ${./sona-tools/sona-reset} $out/bin/sona-reset
    sed -i '1s|.*|#!${pkgs.python3}/bin/python3|' $out/bin/sona-reset
  '';
  hmUsers = lib.optionals (options ? home-manager) (lib.attrNames config.home-manager.users);
in
{
  environment.systemPackages = [ sona-reset ];

  systemd.services = {
    sona-reset-finish = {
      description = "Finish resetting this computer (Sona Manager, Reset this computer)";
      wantedBy = [ "multi-user.target" ];
      # Before anyone can log in (and before the accounts that stay logged
      # in, "linger", start), and before Home Manager puts the settings in.
      before = [ "systemd-user-sessions.service" "display-manager.service" ]
        ++ map (n: "home-manager-${n}.service") hmUsers;
      after = [ "local-fs.target" ];
      unitConfig.ConditionPathExists = "/var/lib/sona/reset-pending.json";
      path = [ pkgs.util-linux pkgs.coreutils ];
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
  };
}

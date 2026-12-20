# assist-login.nix: what Sona Assist's own login service needs when SSH is
# switched off (sona.nix sets sona.assistLogin.sshOff). With SSH on, NixOS's
# SSH module makes all of it.
#
# For the time of a help session, Sona Assist runs a small sshd of its own
# (assist/sona-assist), which the helper logs in to as root with their key.
# It needs:
#   - the "sshd" system account and group (sshd's privilege separation);
#   - the PAM service "sshd". Without PAM, OpenSSH refuses an account whose
#     password is locked, and root's is locked on a normal install, so the
#     helper's key login was refused on exactly the computers where SSH is
#     off (until December 20, 2026; checks/assist-login-test.py).
{ config, lib, ... }:
{
  options.sona.assistLogin.sshOff = lib.mkOption {
    type = lib.types.bool;
    default = false;
    internal = true;
    description = "SSH is off: make what Sona Assist's own sshd needs.";
  };

  config = lib.mkIf config.sona.assistLogin.sshOff {
    users.users.sshd = {
      isSystemUser = true;
      group = "sshd";
      description = "SSH privilege separation, for Sona Assist";
    };
    users.groups.sshd = { };
    # The same as NixOS's SSH module makes: key logins go through PAM's
    # account and session checks, which a locked password does not stop.
    security.pam.services.sshd = {
      startSession = true;
      showMotd = true;
      unixAuth = false;
    };
  };
}

# Sona with Secure Boot on an installed computer.
#
# sona.secureBoot.enable swaps in what Secure Boot accepts without any key to
# enroll: Ubuntu's signed kernel and modules, started by Ubuntu's signed shim
# and GRUB (ubuntu.nix). install-loader.py writes the boot menu each time a
# version of Sona is installed or chosen, so that updates and going back work
# as they do on the regular Sona. With Secure Boot off in the firmware, the
# computer starts the same way.
#
# The installer turns it on for a computer that started with Secure Boot on
# (installer/sona-hardware.py, sona-extra.nix). Anyone can turn it on or off
# later, in Sona Manager's Settings.
#
# What it can't have: drivers that aren't in Ubuntu's kernel, such as NVIDIA's
# own, Broadcom's wl, and VirtualBox's for guests. Secure Boot refuses them.
#
# Secure Boot checks shim, GRUB and the kernel. It does not check the initrd or
# the system itself.
{ config, lib, pkgs, ... }:
let
  cfg = config.sona.secureBoot;
  loader = config.boot.loader;
  ubuntu = import ./ubuntu.nix { inherit lib pkgs; };

  # install-loader.py with its settings.
  bootMenu =
    more:
    let
      settings = pkgs.writeText "sona-boot-menu.json" (
        builtins.toJSON (
          {
            esp = loader.efi.efiSysMountPoint;
            inherit (loader.efi) canTouchEfiVariables;
            efibootmgr = lib.getExe pkgs.efibootmgr;
          }
          // more
        )
      );
    in
    pkgs.writeShellScript "sona-boot-menu" ''
      export PATH=${lib.makeBinPath [ pkgs.util-linux ]}
      exec ${lib.getExe pkgs.python3} ${./install-loader.py} ${settings} "$@"
    '';
in
{
  options.sona.secureBoot = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Start with Secure Boot on, with the start files and the Linux kernel
        that Ubuntu has signed. Turn this on, restart, and only then turn on
        Secure Boot in the settings of the computer's firmware. Drivers that
        are not part of Ubuntu's kernel don't work with it: NVIDIA's own, and
        Broadcom's for some Wi-Fi cards.
      '';
    };
    versions = lib.mkOption {
      type = lib.types.ints.positive;
      default = 10;
      description = "How many versions of the system the boot menu lists with Secure Boot, newest first.";
    };
  };

  # When it was on until now, NixOS's own boot menu (systemd-boot) has to be
  # put in place anew, as on a new computer. An update of it alone would stop
  # at a start partition where it isn't. After that, this one goes.
  options.system.build.installBootLoader = lib.mkOption {
    apply =
      install:
      if !loader.systemd-boot.enable then
        install
      else
        pkgs.writeShellScript "install-boot-menu" ''
          if [ -e ${loader.efi.efiSysMountPoint}/EFI/sona/grub.cfg ]; then
            NIXOS_INSTALL_BOOTLOADER=1 ${install} "$@" || exit
            exec ${bootMenu { }}
          fi
          exec ${install} "$@"
        '';
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = config.boot.extraModulePackages == [ ];
        message = ''
          With Secure Boot, Sona has only the drivers of Ubuntu's signed kernel. This computer's settings ask for others: ${
            lib.concatMapStringsSep ", " lib.getName config.boot.extraModulePackages
          }. Take them out, or turn off Secure Boot in the computer's firmware, and then sona.secureBoot.enable in Sona's settings.'';
      }
    ];
    boot.kernelPackages = lib.mkForce ubuntu.packages;
    boot.loader = {
      systemd-boot.enable = lib.mkForce false;
      grub.enable = lib.mkForce false;
      external = {
        enable = true;
        installHook = bootMenu {
          inherit (cfg) versions;
          loader = "${ubuntu.loader}";
          signedBy = lib.getExe ubuntu.signedBy;
          profiles = "/nix/var/nix/profiles";
          timeout = if loader.timeout == null then -1 else loader.timeout;
        };
      };
    };
  };
}

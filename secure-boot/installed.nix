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
# own and Broadcom's wl. Secure Boot refuses them. A computer that has them set
# up goes without them for as long as this is on (sona-extra.nix).
#
# A PC without UEFI has no Secure Boot. There, this only swaps the kernel, for
# a PC on which Sona's regular one doesn't start.
#
# Secure Boot checks shim, GRUB and the kernel. It does not check the initrd or
# the system itself.
{ config, lib, pkgs, ... }:
let
  cfg = config.sona.secureBoot;
  loader = config.boot.loader;
  ubuntu = import ./ubuntu.nix { inherit lib pkgs; };
  # Without UEFI, the installer names the disk that GRUB goes on.
  uefi = lib.elem loader.grub.device [ "" "nodev" ];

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
  # The trial of this menu, which was in Sona from December 20 to 26, 2026, had
  # a limit of time of its own. (This can go in the summer of 2027.)
  imports = [ (lib.mkRenamedOptionModule [ "sona" "secureBoot" "menuSeconds" ] [ "boot" "loader" "timeout" ]) ];

  options.sona.secureBoot = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Start with Secure Boot on, with the start files and the Linux kernel
        that Ubuntu has signed. Turn this on, restart, and only then turn on
        Secure Boot in the settings of the computer's firmware. The other way
        round, turn Secure Boot off there first, and then this. Drivers that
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

  # When it was on until now, NixOS's own boot menu (systemd-boot) takes the
  # place of this one. Not while Secure Boot is on, which would refuse that
  # menu. It has to be put in place anew, as on a new computer: an update of it
  # alone would stop at a start partition where it isn't. Then this one goes.
  # That can fail halfway, as NixOS's needs a start partition with room for the
  # kernels of all versions. Then what there is of it goes, and this one stays.
  options.system.build.installBootLoader = lib.mkOption {
    apply =
      install:
      if !loader.systemd-boot.enable then
        install
      else
        pkgs.writeShellScript "install-boot-menu" ''
          if [ -e ${loader.efi.efiSysMountPoint}/EFI/sona/grub.cfg ]; then
            ${bootMenu { }} --may-go || exit
            if NIXOS_INSTALL_BOOTLOADER=1 ${install} "$@"; then
              exec ${bootMenu { }}
            fi
            ${bootMenu { }} --stay
            exit 1
          fi
          exec ${install} "$@"
        '';
  };

  config = lib.mkIf cfg.enable (
    lib.mkMerge [
      {
        assertions = [
          {
            assertion = config.boot.extraModulePackages == [ ];
            message = ''
              With Secure Boot, Sona has only the drivers of Ubuntu's signed kernel. This computer's settings ask for others: ${
                lib.concatMapStringsSep ", " lib.getName config.boot.extraModulePackages
              }. Take them out of Sona's settings, or of /etc/nixos/configuration.nix. Or turn off Secure Boot in the computer's firmware, and then sona.secureBoot.enable in Sona's settings.'';
          }
        ];
        boot.kernelPackages = lib.mkForce ubuntu.packages;
        # In a virtual machine of VirtualBox: the drivers that the kernel has.
        virtualisation.virtualbox.guest.use3rdPartyModules = lib.mkForce false;
      }

      (lib.mkIf uefi {
        assertions = [
          {
            assertion = config.boot.initrd.secrets == { };
            message = ''
              The boot menu that Sona has for Secure Boot can't give a system secrets to start with (boot.initrd.secrets). Take them out of /etc/nixos/configuration.nix, or turn off Secure Boot in the computer's firmware, and then sona.secureBoot.enable in Sona's settings.'';
          }
        ];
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

        # "Restart into Windows" (sona-session). The firmware itself starts
        # Windows then. Windows started from the boot menu can ask for the
        # recovery key of its encryption (BitLocker), because it was not alone.
        systemd.services.sona-restart-into-windows = {
          description = "Restart into Windows";
          serviceConfig.Type = "oneshot";
          path = [ pkgs.efibootmgr ];
          script = ''
            windows=$(efibootmgr | sed -nE 's/^Boot([0-9A-F]{4}).*\\EFI\\Microsoft\\Boot\\bootmgfw\.efi.*/\1/Ip;T;q')
            efibootmgr --quiet --bootnext "$windows"
            systemctl --no-block reboot
          '';
        };
        # Who sits at the computer may do that, as they may restart it.
        security.polkit.extraConfig = ''
          polkit.addRule(function(action, subject) {
            if (action.id == "org.freedesktop.systemd1.manage-units" &&
                action.lookup("unit") == "sona-restart-into-windows.service" &&
                action.lookup("verb") == "start" &&
                subject.local && subject.active) {
              return polkit.Result.YES;
            }
          });
        '';
      })
    ]
  );
}

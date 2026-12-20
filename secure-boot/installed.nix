# Sona with Secure Boot on an installed computer (experimental).
#
# sona.secureBoot.enable swaps in what Secure Boot accepts without any key
# to enroll: Ubuntu's signed kernel and modules (ubuntu.nix), started by
# Ubuntu's signed shim and GRUB. install-loader.py puts them on the EFI
# system partition each time a Sona version is installed or switched to,
# with a GRUB menu of the Sona versions, so updates and going back work as
# with systemd-boot.
#
# What it can't have: kernel modules built for Sona (NVIDIA's own driver,
# Broadcom's wl, VirtualBox's guest modules), which Secure Boot would
# refuse; Hyper-V's guest tools, which are built from the kernel's source.
# They are turned off here, and asked about at evaluation time when a
# computer's own settings ask for them.
#
# Secure Boot checks shim, GRUB and the kernel. It does not check the
# initrd or the system itself.
{ config, lib, pkgs, ... }:
let
  cfg = config.sona.secureBoot;
  ubuntu = import ./ubuntu.nix { inherit lib pkgs; };
  settings = pkgs.writeText "sona-secure-boot.json" (builtins.toJSON {
    esp = config.boot.loader.efi.efiSysMountPoint;
    loader = "${ubuntu.loader}";
    profiles = "/nix/var/nix/profiles";
    limit = cfg.versions;
    timeout = cfg.menuSeconds;
    canTouchEfiVariables = config.boot.loader.efi.canTouchEfiVariables;
    sbverify = "${pkgs.sbsigntool}/bin/sbverify";
    efibootmgr = "${pkgs.efibootmgr}/bin/efibootmgr";
  });
  install = pkgs.writeShellScript "sona-secure-boot-install" ''
    export PATH=${lib.makeBinPath [ pkgs.util-linux pkgs.coreutils ]}
    exec ${pkgs.python3}/bin/python3 ${./install-loader.py} ${settings} "$@"
  '';
in
{
  options.sona.secureBoot = {
    enable = lib.mkEnableOption "Secure Boot with Ubuntu's signed shim, GRUB and kernel";
    versions = lib.mkOption {
      type = lib.types.ints.positive;
      default = 10;
      description = "How many Sona versions the boot menu lists, newest first.";
    };
    menuSeconds = lib.mkOption {
      type = lib.types.ints.unsigned;
      default = 1;
      description = "How long the boot menu waits before starting the newest version.";
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = !(lib.elem "nvidia" config.services.xserver.videoDrivers);
        message = "Sona's Secure Boot can't load NVIDIA's own driver (it is not signed). Use the open nouveau driver, or turn Secure Boot off in the computer's firmware and in Sona.";
      }
      {
        assertion = !config.virtualisation.virtualbox.guest.enable;
        message = "Sona's Secure Boot can't load VirtualBox's guest modules (they are not signed).";
      }
    ];
    boot.kernelPackages = lib.mkForce (pkgs.linuxPackagesFor ubuntu.kernel);
    boot.extraModulePackages = lib.mkForce [ ];
    virtualisation.hypervGuest.enable = lib.mkForce false;
    boot.loader.systemd-boot.enable = lib.mkForce false;
    boot.loader.grub.enable = lib.mkForce false;
    boot.loader.external = {
      enable = true;
      installHook = install;
    };
  };
}

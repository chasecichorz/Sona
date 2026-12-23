# Experimental disc that starts with Secure Boot on: Ubuntu's signed shim,
# GRUB and kernel. Its installer installs Sona the same way when the
# computer started with Secure Boot on (installer/sona-hardware.py writes
# "secure-boot" for installed.nix); otherwise as usual, with systemd-boot.
{
  config,
  lib,
  pkgs,
  modulesPath,
  ...
}:
let
  ubuntu = import ./ubuntu.nix { inherit lib pkgs; };
  initrd = "${config.system.build.initialRamdisk}/${config.system.boot.loader.initrdFile}";
  params = "init=${config.system.build.toplevel}/init ${toString config.boot.kernelParams}";
  grub = pkgs.writeText "grub.cfg" ''
    set default=0
    set timeout=1
    terminal_output console
    menuentry 'Sona with Secure Boot (test)' {
      search --no-floppy --set=root --file /boot/sona-live-kernel
      linux /boot/sona-live-kernel ${params}
      initrd /boot/sona-live-initrd
    }
  '';
  bios = pkgs.writeText "isolinux.cfg" ''
    DEFAULT sona
    LABEL sona
      LINUX /boot/sona-live-kernel
      INITRD /boot/sona-live-initrd
      APPEND ${params}
  '';
in
{
  # Broadcom's wl is not signed: Secure Boot would refuse it. (NVIDIA's own
  # driver left every disc on December 20, 2026.)
  disabledModules = [
    ../broadcom-wifi.nix
  ];
  sona.fromWindows.enable = lib.mkForce false;
  boot.kernelPackages = lib.mkForce (pkgs.linuxPackagesFor ubuntu.kernel);
  # Hyper-V guest utilities normally compile from an in-tree kernel source.
  virtualisation.hypervGuest.enable = lib.mkForce false;
  boot.loader.grub.memtest86.enable = lib.mkForce false;
  image.baseName = lib.mkOverride 40 "sona-secure-boot-test";
  isoImage.volumeID = lib.mkOverride 40 "SONA_SB_TEST";
  isoImage.contents = lib.mkForce [
    {
      source = "${ubuntu.efi}/efi.img";
      target = "/boot/efi.img";
    }
    {
      source = "${ubuntu.efi}/EFI";
      target = "/EFI";
    }
    {
      source = grub;
      target = "/boot/grub/grub.cfg";
    }
    {
      source = "${ubuntu.kernel}/bzImage";
      target = "/boot/sona-live-kernel";
    }
    {
      source = initrd;
      target = "/boot/sona-live-initrd";
    }
    {
      source = "${pkgs.syslinux}/share/syslinux";
      target = "/isolinux";
    }
    {
      source = bios;
      target = "/isolinux/isolinux.cfg";
    }
  ];
}

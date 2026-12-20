# Experimental live desktop only. The normal installer currently writes
# unsigned boot files, so leave it off this image until it can install safely.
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
    menuentry 'Sona Secure Boot test, live desktop only' {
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
  disabledModules = [
    ../broadcom-wifi.nix
    ../mega-hardware.nix
    ../installer.nix
    "${modulesPath}/installer/cd-dvd/installation-cd-graphical-calamares.nix"
  ];
  imports = [ "${modulesPath}/installer/cd-dvd/installation-cd-graphical-base.nix" ];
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

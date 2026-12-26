# The disk of a small installed system with Sona's Secure Boot, for
# test-installed.py. Its start partition has 100 MB, as Windows makes them. In
# its store are the versions that the test changes to (versions.json):
#   one       what is installed
#   two       an update of it
#   unsigned  with a kernel that Canonical didn't sign, which must be refused
#   regular   with sona.secureBoot.enable off again: NixOS's own boot menu,
#             and the regular kernel
#   locked    for an encrypted disk, which GRUB can't read
#   locked2   an update of that one, with another initrd
# "ubuntu" there is no version, but files that a real Ubuntu beside Sona has.
{ nixpkgs, pkgs }:
let
  inherit (nixpkgs) lib;
  ubuntu = pkgs.runCommand "ubuntu-start-files" { nativeBuildInputs = [ pkgs.dpkg ]; } ''
    dpkg-deb -x ${(import ./ubuntu.nix { inherit lib pkgs; }).deb.shim} shim
    mkdir "$out"
    cp shim/usr/lib/shim/fbx64.efi shim/usr/lib/shim/BOOTX64.CSV "$out"
  '';
  regularKernel = pkgs.linuxPackages;
  locked = {
    boot.initrd.luks.devices.sona.device = "/dev/disk/by-partlabel/locked";
    fileSystems."/".device = lib.mkForce "/dev/mapper/sona";
    fileSystems."/boot".device = lib.mkForce "/dev/disk/by-partlabel/start";
    boot.consoleLogLevel = 7; # so that the test sees when to type
  };
  systems =
    lib.mapAttrs
      (
        name: more:
        lib.nixosSystem {
          system = "x86_64-linux";
          modules = [
            ./installed.nix
            {
              sona.secureBoot.enable = lib.mkDefault true;
              # As the installer writes it. Secure Boot takes its place.
              boot.loader.systemd-boot.enable = true;
              boot.loader.efi.canTouchEfiVariables = true;
              boot.kernelPackages = regularKernel;
              boot.kernelParams = [ "console=ttyS0,115200" "console=tty0" ];
              fileSystems."/" = { device = "/dev/disk/by-label/nixos"; fsType = "ext4"; };
              fileSystems."/boot" = { device = "/dev/disk/by-label/ESP"; fsType = "vfat"; };
              environment.etc."sona-version".text = name;
              environment.systemPackages = [ pkgs.cryptsetup pkgs.efibootmgr ];
              services.qemuGuest.enable = true;
              users.users.root.initialHashedPassword = "!";
              documentation.enable = false;
              system.stateVersion = "26.11";
            }
            more
          ];
        }
      )
      {
        one = { };
        two = { };
        unsigned.boot.kernelPackages = lib.mkOverride 10 regularKernel;
        regular.sona.secureBoot.enable = false;
        inherit locked;
        locked2 = {
          imports = [ locked ];
          boot.initrd.availableKernelModules = [ "nfs" ];
        };
      };
  versions = lib.mapAttrs (_: system: "${system.config.system.build.toplevel}") systems // {
    ubuntu = "${ubuntu}";
  };
  image = import "${nixpkgs}/nixos/lib/make-disk-image.nix" {
    inherit lib pkgs;
    inherit (systems.one) config;
    format = "raw";
    partitionTableType = "efi";
    bootSize = "108M"; # it begins after 8
    additionalSpace = "1024M";
    additionalPaths = lib.attrValues (removeAttrs versions [ "one" ]);
  };
in
pkgs.runCommand "sona-secure-boot-disk" { } ''
  mkdir "$out"
  ln -s ${image}/nixos.img "$out/disk.img"
  cp ${pkgs.writeText "versions.json" (builtins.toJSON versions)} "$out/versions.json"
''

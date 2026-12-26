# The disk of a small installed system with Sona's Secure Boot, for
# test-installed.py. Its start partition has 100 MB, as Windows makes them. In
# its store are the versions that the test changes to (versions.json):
#   one       what is installed
#   two       an update of it
#   unsigned  with a kernel that Canonical didn't sign, which must be refused
#   regular   with sona.secureBoot.enable off again: NixOS's own boot menu,
#             and the regular kernel
{ nixpkgs, pkgs }:
let
  inherit (nixpkgs) lib;
  regularKernel = pkgs.linuxPackages;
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
              environment.systemPackages = [ pkgs.efibootmgr ];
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
      };
  versions = lib.mapAttrs (_: system: "${system.config.system.build.toplevel}") systems;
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

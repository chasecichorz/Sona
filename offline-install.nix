# offline-install.nix: Sona installs from the big disc (mega-iso.nix) without
# the internet.
#
# That all of Sona's programs are on the disc is not enough for it. A part of
# every NixOS system is made on the new computer itself: the files of its
# settings and services, the folders in which its programs come together, the
# first file system for its disk, the languages of its C library. What those
# are made of has to be on the disc too, and it was not until December 26,
# 2026: whoever chose "Install without the internet" got "Sona could not be
# installed".
#
# So this works out, for computers as the installer sets them up, what goes
# into those parts (installer/offline-parts.py), and puts it on the disc: about
# a hundred packages, 0.7 GB of its 25. The list is made anew for each disc,
# so nobody has to look after it when NixOS changes. What has to be looked
# after are the computers below: a new question in the installer, or another
# kind of hardware it sets up (installer/sona-hardware.py), belongs there.
#
# The proof is a real installation:
#     tools/test-install-disc.py sona-full.iso full nonet
{ config, lib, pkgs, sonaSystem, ... }:

let
  # Two people who answered every question differently.
  anna = {
    login = "anna";
    name = "Anna Smith";
    computer = "anna-laptop";
    zone = "America/Chicago";
    language = "en_US.UTF-8";
    keyboard = "us";
    disk = "11111111-aaaa-4aaa-8aaa-111111111111";
    drivers = [ "xhci_pci" "ahci" "usb_storage" "sd_mod" "rtsx_pci_sdmmc" ];
  };
  otto = {
    login = "otto";
    name = "Otto Schmidt";
    computer = "werkstatt";
    zone = "Europe/Berlin";
    language = "de_DE.UTF-8";
    keyboard = "de";
    disk = "33333333-cccc-4ccc-8ccc-333333333333";
    drivers = [ "nvme" "xhci_pci" "usbhid" "sd_mod" "thunderbolt" ];
  };

  # What the installer writes for everyone: configuration.nix (modules/nixos/
  # main.py of calamares-nixos-extensions, and installer/patch-calamares.py)
  # and hardware-configuration.nix.
  everyone = who: { modulesPath, ... }: {
    imports = [ (modulesPath + "/installer/scan/not-detected.nix") ];
    networking.hostName = who.computer;
    networking.networkmanager.enable = true;
    time.timeZone = who.zone;
    i18n.defaultLocale = who.language;
    i18n.extraLocaleSettings = lib.genAttrs
      [ "LC_ADDRESS" "LC_IDENTIFICATION" "LC_MEASUREMENT" "LC_MONETARY" "LC_NAME" "LC_NUMERIC" "LC_PAPER" "LC_TELEPHONE" "LC_TIME" ]
      (_: who.language);
    services.xserver.xkb = { layout = who.keyboard; variant = ""; };
    console.keyMap = who.keyboard;
    services.printing.enable = true;
    services.pulseaudio.enable = false;
    security.rtkit.enable = true;
    services.pipewire = {
      enable = true;
      alsa.enable = true;
      alsa.support32Bit = true;
      pulse.enable = true;
    };
    users.users.${who.login} = {
      isNormalUser = true;
      description = who.name;
      extraGroups = [ "networkmanager" "wheel" "audio" "video" "brlapi" ];
    };
    services.displayManager.autoLogin = {
      enable = true;
      user = who.login;
    };
    nixpkgs.config.allowUnfree = true;
    system.stateVersion = lib.trivial.release;
    boot.initrd.availableKernelModules = who.drivers;
    fileSystems."/" = lib.mkDefault { device = "/dev/disk/by-uuid/${who.disk}"; fsType = "ext4"; };
  };

  processor = make: who: { config, ... }: {
    boot.kernelModules = [ "kvm-${make}" ];
    hardware.cpu.${make}.updateMicrocode = lib.mkDefault config.hardware.enableRedistributableFirmware;
  };
  intel = processor "intel";
  amd = processor "amd";

  # How the computer starts.
  bios = who: {
    boot.loader.grub = {
      enable = true;
      device = "/dev/disk/by-id/ata-${who.disk}";
      useOSProber = true;
    };
  };
  uefi = who: {
    boot.loader.systemd-boot.enable = true;
    boot.loader.efi.canTouchEfiVariables = true;
    fileSystems."/boot" = {
      device = "/dev/disk/by-uuid/${lib.toUpper (lib.substring 0 4 who.disk)}-${lib.toUpper (lib.substring 0 4 who.computer)}";
      fsType = "vfat";
      options = [ "fmask=0077" "dmask=0077" ];
    };
  };

  # With "Encrypt system" ticked. Without UEFI the start menu lies on the
  # encrypted disk too.
  encrypted = who: { config, ... }: {
    fileSystems."/" = { device = "/dev/mapper/luks-${who.disk}"; fsType = "ext4"; };
    boot.initrd.luks.devices."luks-${who.disk}" = {
      device = "/dev/disk/by-uuid/${who.disk}";
      keyFile = lib.mkIf config.boot.loader.grub.enable "/boot/crypto_keyfile.bin";
    };
    boot.initrd.secrets = lib.mkIf config.boot.loader.grub.enable { "/boot/crypto_keyfile.bin" = null; };
    boot.loader.grub.enableCryptodisk = config.boot.loader.grub.enable;
  };

  # The file systems that "Manual partitioning" offers.
  otherFileSystems = who: {
    boot.supportedFilesystems = [ "btrfs" "xfs" "f2fs" ];
  };

  # What installer/sona-hardware.py adds.
  nvidia = package: open: builtIn: who: { config, ... }: {
    services.xserver.videoDrivers = [ "nvidia" ];
    hardware.nvidia = {
      modesetting.enable = true;
      inherit open;
      nvidiaSettings = true;
      package = config.boot.kernelPackages.nvidiaPackages.${package};
      # As on a laptop that has other graphics as well.
      prime = {
        offload.enable = true;
        offload.enableOffloadCmd = true;
        ${builtIn} = "PCI:0:2:0";
        nvidiaBusId = "PCI:1:0:0";
      };
      powerManagement = { enable = open; finegrained = open; };
    };
  };
  virtualMachine = who: {
    virtualisation.vmware.guest.enable = true;
    virtualisation.virtualbox.guest.enable = true;
    virtualisation.hypervGuest.enable = true;
    services.qemuGuest.enable = true;
    services.spice-vdagentd.enable = true;
  };

  # A computer. DIR stands for its /etc/nixos.
  computer = who: dir: kinds: sonaSystem {
    inherit dir;
    users = [ who.login ];
    modules = map (kind: kind who) ([ everyone ] ++ kinds)
      ++ [{ sona.programChoice = lib.mkForce config.sona.programChoice; }];
  };
  # An older Mac: its Wi-Fi needs Broadcom's own driver. (Its packages are the
  # others' too, and they must not refuse that driver.)
  broadcom = ./installer/examples/broadcom;
  first = computer anna broadcom [ bios intel ];
  # Another one, with the packages of the first. They are the same for all, but
  # each would work them out again: 13 GB of memory instead of 7.
  another = who: dir: kinds: computer who dir (kinds ++ [
    (_: {
      nixpkgs.pkgs = first.pkgs;
      nixpkgs.config = lib.mkForce { };
      nixpkgs.overlays = lib.mkForce [ ];
    })
  ]);
  # Only its recipe: nothing of the computer itself is made for the disc.
  recipe = system: builtins.unsafeDiscardOutputDependency system.config.system.build.toplevel.drvPath;

  examples = {
    pairs = [ (map recipe [ first (another otto broadcom [ bios intel ]) ]) ];
    others = map recipe [
      (another otto ./installer [ uefi amd ])
      (another anna ./installer [ bios encrypted otherFileSystems virtualMachine ])
      (another otto ./installer [ uefi encrypted intel (nvidia "stable" true "intelBusId") ])
      (another anna ./installer [ bios amd (nvidia "legacy_580" false "amdgpuBusId") ])
    ];
  };

  # While the disc is worked out, this is made, and its answer read.
  parts = builtins.fromJSON (builtins.unsafeDiscardStringContext (builtins.readFile
    (pkgs.runCommand "sona-offline-parts.json"
      {
        nativeBuildInputs = [ pkgs.python3 ];
        examples = builtins.toJSON examples;
        passAsFile = [ "examples" ];
      } ''
      python3 -I ${./installer/offline-parts.py} < "$examplesPath" > $out
    '')));
in
{
  # Each with the recipe that makes it, so that it is made or fetched for the
  # disc like any other part.
  system.extraDependencies = map
    (part: builtins.appendContext (lib.elemAt part 2) {
      ${lib.elemAt part 0} = { outputs = [ (lib.elemAt part 1) ]; };
    })
    parts;
}

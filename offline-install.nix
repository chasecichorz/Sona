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
# 160 packages, 1.5 GB of its 29 (0.5 GB of the 11 that the disc has, packed).
# The list is made anew for each disc, and nothing here says what the installer
# writes. Its own code writes the settings of these computers
# (installer/without-window.py), and the lines for their hardware are those
# that NixOS's own tool can write. What has to be looked after are the
# computers below: a new question in the installer, or another kind of
# hardware it sets up (installer/sona-hardware.py), belongs there.
#
# The proof is a real installation:
#     tools/test-install-disc.py sona-full.iso full nonet
{ config, lib, pkgs, sonaSystem, ... }:

let
  # Two people who answered every question differently, by the names that the
  # installer's pages give the answers.
  anna = {
    disk = "11111111-aaaa-4aaa-8aaa-111111111111";
    drivers = [ "xhci_pci" "ahci" "usb_storage" "sd_mod" "rtsx_pci_sdmmc" ];
    answers = {
      username = "anna";
      fullname = "Anna Smith";
      hostname = "anna-laptop";
      locationRegion = "America";
      locationZone = "Chicago";
      localeConf = locales "en_US.UTF-8" "en_US.UTF-8";
      keyboardLayout = "us";
      keyboardVariant = "";
      keyboardVConsoleKeymap = "us";
    };
  };
  otto = {
    disk = "33333333-cccc-4ccc-8ccc-333333333333";
    drivers = [ "nvme" "xhci_pci" "usbhid" "sd_mod" "thunderbolt" ];
    answers = {
      username = "otto";
      fullname = "Otto Schmidt";
      hostname = "werkstatt";
      locationRegion = "Europe";
      locationZone = "Berlin";
      localeConf = locales "de_DE.UTF-8" "de_AT.UTF-8";
      keyboardLayout = "de";
      keyboardVariant = "nodeadkeys";
      keyboardVConsoleKeymap = "de";
    };
  };
  locales = language: formats: { LANG = language; } // lib.genAttrs
    [ "LC_ADDRESS" "LC_IDENTIFICATION" "LC_MEASUREMENT" "LC_MONETARY" "LC_NAME" "LC_NUMERIC" "LC_PAPER" "LC_TELEPHONE" "LC_TIME" ]
    (_: formats);

  # What a computer can be. Each kind has what the installer is told or finds
  # there ("installer"), and what NixOS's own look at the hardware writes
  # ("hardware", hardware-configuration.nix).
  everyone = who: {
    installer.answers = who.answers // { partitions = [ (partition who) ]; };
    hardware = { modulesPath, ... }: {
      imports = [ (modulesPath + "/installer/scan/not-detected.nix") ];
      boot.initrd.availableKernelModules = who.drivers;
      fileSystems."/" = lib.mkDefault { device = "/dev/disk/by-uuid/${who.disk}"; fsType = "ext4"; };
    };
  };
  partition = who: {
    mountPoint = "/";
    fs = "ext4";
    fsName = "ext4";
    claimed = true;
    device = "/dev/sda2";
    uuid = who.disk;
  };

  # How it starts.
  bios = who: {
    installer.answers = {
      firmwareType = "bios";
      bootLoader.installPath = "/dev/disk/by-id/ata-${who.disk}";
    };
  };
  uefi = who: {
    installer.answers.firmwareType = "efi";
    hardware.fileSystems."/boot" = {
      device = "/dev/disk/by-uuid/${lib.toUpper (lib.substring 0 4 who.disk)}-0A0B";
      fsType = "vfat";
      options = [ "fmask=0077" "dmask=0077" ];
    };
  };

  # With "Encrypt system" ticked. Without UEFI the start menu lies on the
  # encrypted disk too.
  encrypted = who: {
    installer.answers.partitions = [
      (partition who // { fsName = "luks2"; luksMapperName = "luks-${who.disk}"; luksPassphrase = "secret"; })
    ];
    hardware = {
      fileSystems."/" = { device = "/dev/mapper/luks-${who.disk}"; fsType = "ext4"; };
      boot.initrd.luks.devices."luks-${who.disk}".device = "/dev/disk/by-uuid/${who.disk}";
    };
  };

  # The file systems that "Manual partitioning" offers.
  otherFileSystems = who: {
    hardware.boot.supportedFilesystems = [ "btrfs" "xfs" "f2fs" ];
  };

  # A laptop with other graphics as well as an NVIDIA card, by its number
  # (nvidia_driver in installer/sona-hardware.py says which driver that gets).
  nvidia = card: other: who: {
    installer.laptop = true;
    installer.graphics = [ [ other 4660 "0000:00:02.0" ] [ "0x10de" card "0000:01:00.0" ] ];
  };
  intel = "0x8086";
  amd = "0x1002";

  # Every virtual machine that the installer knows, in one.
  virtualMachines = who: { installer.machines = true; };

  # Every line for a computer's hardware that NixOS's own tool can write, read
  # from that tool: processors, Wi-Fi cards and so on. Not those for a
  # container, nor for Parallels: its tools are made from a file that each
  # computer would have to download.
  scan = builtins.readFile (pkgs.path + "/nixos/modules/installer/tools/nixos-generate-config.pl");
  written = list: lib.filter
    (line: !lib.any (part: lib.hasInfix part line) [ "$" "nixpkgs." "isNspawnContainer" "parallels" ])
    (map (found: lib.replaceStrings [ "\\\"" "\\n" ] [ "\"" "\n" ] (lib.head found))
      (lib.filter lib.isList (builtins.split "push @${list}, \"(([^\"\\\\]|\\\\.)*)\"" scan)));
  everyHardware = who: {
    hardware =
      assert lib.assertMsg
        (lib.all (known: lib.any (lib.hasInfix known) (written "attrs" ++ written "imports"))
          [ "cpu.amd.updateMicrocode" "cpu.intel.updateMicrocode" "not-detected.nix" "qemu-guest.nix" ])
        "nixos-generate-config writes its lines in another way now: look at \"written\" in offline-install.nix.";
      builtins.toFile "every-hardware.nix" ''
        { config, lib, modulesPath, ... }:
        {
          imports = [ ${lib.concatStringsSep " " (written "imports")} ];
          ${lib.concatStringsSep "\n  " (written "attrs")}
        }
      '';
  };

  # The computers. DIR stands for the /etc/nixos of one; "broadcom" is an
  # older Mac, whose Wi-Fi needs Broadcom's own driver.
  broadcom = ./installer/examples/broadcom;
  computers = {
    first = { who = anna; dir = broadcom; kinds = [ bios ]; };
    # The same kind of computer, for somebody with other answers.
    second = { who = otto; dir = broadcom; kinds = [ bios ]; };
    # And what else there can be.
    uefi = { who = otto; kinds = [ uefi ]; };
    everything = { who = anna; kinds = [ bios encrypted otherFileSystems virtualMachines everyHardware ]; };
    nvidia = { who = otto; kinds = [ uefi encrypted (nvidia 11268 intel) ]; };
    olderNvidia = { who = anna; kinds = [ bios (nvidia 7040 amd) ]; };
  };
  kindsOf = { who, kinds, ... }: map (kind: { installer = { }; hardware = { }; } // kind who) ([ everyone ] ++ kinds);

  # Their settings, written by the installer's own code.
  settings = pkgs.runCommand "sona-offline-settings"
    {
      nativeBuildInputs = [ pkgs.python3 ];
      computers = builtins.toJSON (lib.mapAttrs
        (_: computer: lib.foldl' lib.recursiveUpdate { } (lib.catAttrs "installer" (kindsOf computer)))
        computers);
      passAsFile = [ "computers" ];
    } ''
    mkdir $out
    python3 -I ${./installer/without-window.py} settings \
      ${pkgs.calamares-nixos-extensions}/lib/calamares/modules/nixos/main.py $out ${lib.version} < "$computersPath"
  '';

  system = name: more: sonaSystem {
    dir = computers.${name}.dir or ./installer;
    users = [ computers.${name}.who.answers.username ];
    modules = [ "${settings}/${name}/etc/nixos/configuration.nix" ]
      ++ lib.catAttrs "hardware" (kindsOf computers.${name})
      ++ [{ sona.programChoice = lib.mkForce config.sona.programChoice; }]
      ++ more;
  };
  first = system "first" [ ];
  # The others have the packages of the first (which must not refuse
  # Broadcom's driver, so the first has it). They are the same for all, but
  # each would work them out again, which takes several GB of memory more.
  another = name: system name [{
    nixpkgs.pkgs = first.pkgs;
    nixpkgs.config = lib.mkForce { };
    nixpkgs.overlays = lib.mkForce [ ];
  }];
  # Only its recipe: nothing of the computer itself is made for the disc.
  recipe = system: builtins.unsafeDiscardOutputDependency system.config.system.build.toplevel.drvPath;

  recipes = [ (recipe first) ] ++ map (name: recipe (another name)) (lib.attrNames (removeAttrs computers [ "first" ]));

  # While the disc is worked out, this is made, and its answer read.
  parts = builtins.fromJSON (builtins.unsafeDiscardStringContext (builtins.readFile
    (pkgs.runCommand "sona-offline-parts.json"
      {
        nativeBuildInputs = [ pkgs.python3 ];
        recipes = builtins.toJSON recipes;
        passAsFile = [ "recipes" ];
      } ''
      python3 -I ${./installer/offline-parts.py} < "$recipesPath" > $out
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

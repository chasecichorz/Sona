# flake.nix: Sona, an accessible desktop built on NixOS.
#
# Sona is a desktop of its own with the Linda screen reader talking from the
# start, Sona Manager to look after the computer without the command line,
# and the programs blind people use every day.
#
# Every Sona computer gets Sona from here (github:sona-linux/Sona),
# so when Sona changes, "Update everything" in Sona Manager brings the
# changes to every computer. This flake also says which versions of NixOS,
# Linda and Home Manager Sona uses (flake.lock), so every computer gets the
# combination that was tested.
#
# Build the live ISO with:
#     nix build .#sona-iso

{
  description = "Sona: an accessible desktop built on NixOS, with the Linda screen reader";

  inputs = {
    # NixOS 26.11. Updates stay inside 26.11: bug and security fixes only.
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

    # Linda, the screen reader, by its authors (github.com/getlinda/linda),
    # from Sona's copy of it (tools/mirrors.conf, tools/sync-mirrors.sh).
    linda.url = "github:sona-linux/linda";

    # Postroom, the email program, from its own GitHub (postroom.nix).
    postroom.url = "github:sona-linux/postroom";
    postroom.flake = false;

    # Station, the optional radio broadcasting program, from its own
    # GitHub (station.nix).
    station.url = "github:sona-linux/station";
    station.flake = false;

    # Sona Bluetooth Pairing, by Carol Weeks, from sona-groop
    # (bt-pair.nix): the pairing helper that says the code aloud and asks
    # in a window the screen reader reads, and "Your phone on this
    # computer". It is under the AGPL-3.0, so it stays in its own
    # repository and Sona only builds it.
    sona-bt-pair.url = "github:sona-groop/sona-bt-pair";
    sona-bt-pair.flake = false;

    # SonoBus, for playing music and talking together over the internet,
    # from Sona's copy with a control socket (sonobus.nix). Optional.
    sonobus.url = "github:sona-linux/sonobus";
    sonobus.flake = false;

    # GitHub Notifier: tells people who use GitHub what happens in their
    # repositories, from its own GitHub. Its package.nix says how it is built.

    # Audio game by Josh (jhdrummer3 / sona-groop), from its own GitHub:
    # Open World is not an input: its 2 GB of sounds made every update
    # download it to evaluate Sona. See open-world.nix.
    # Space Battles, Chase's audio space combat game (sona/package.nix in it).
    space-battles.url = "github:sona-linux/space-battles";
    space-battles.flake = false;

    # Programs that are not a core part of Sona, each in a repository of
    # its own since December 16, 2026 (before that they were folders here).
    # Sona builds each from its package.nix; checks still get them where
    # they used to be (sonaTestRoot below).
    sona-studio.url = "github:sona-linux/sona-studio";
    sona-studio.flake = false;
    sona-mud.url = "github:sona-linux/sona-mud";
    sona-mud.flake = false;
    sona-jukebox.url = "github:sona-linux/sona-jukebox";
    sona-jukebox.flake = false;
    talking-maps.url = "github:sona-linux/talking-maps";
    talking-maps.flake = false;
    audiovault-desktop.url = "github:sona-linux/audiovault-desktop";
    audiovault-desktop.flake = false;
    virtual-cables.url = "github:sona-linux/virtual-cables";
    virtual-cables.flake = false;
    sonobus-window.url = "github:sona-linux/sonobus-window";
    sonobus-window.flake = false;
    # Sona Chat: Chase's Barnard (Mumble voice chat for screen reader
    # users), the same code as Sona Chat for Windows: Sona Chat's engine
    # under the window (sona-chat-engine.nix) and terminal Barnard
    # (barnard.nix, an optional program).
    sona-chat.url = "github:sona-linux/sona-chat";
    sona-chat.flake = false;
    # Sona Chat's window (sona-barnard, sona-chat), by Kevin: Mumble voice
    # chat in a window made for screen readers (barnard-window.nix).
    # Chase's fork of it, with the options voice help needs (--server,
    # --username, --channel, --private) and Sona Chat's engine under it;
    # Kevin may take them into his.
    barnard-window.url = "github:sona-linux/barnard-window";
    barnard-window.flake = false;
    teamtalk-bot.url = "github:sona-linux/teamtalk-bot";
    teamtalk-bot.flake = false;
    codex-access.url = "github:sona-linux/codex-access";
    codex-access.flake = false;
    coderabbit.url = "github:sona-linux/coderabbit";
    coderabbit.flake = false;
    sound-packs.url = "github:sona-linux/sound-packs";
    sound-packs.flake = false;
    sona-media-center.url = "github:sona-linux/sona-media-center";
    sona-media-center.flake = false;
    # The Retro TTS Pack, by Devin Prater: old speech synthesizers for
    # Speech Dispatcher (Retro voices in Sona Manager; retro-voices.nix).
    # Sona Magnifier: the screen magnifier for low vision, part of Sona's
    # desktop (sona-desktop.nix has its Super+Alt keys).
    sona-magnifier.url = "github:sona-linux/sona-magnifier";
    sona-magnifier.flake = false;
    # Sona Virtual Machines: Chase's QEMU and KVM virtual machines in a
    # window made for screen readers. Offered in All Software, not
    # installed by itself (sona.nix turns on what it needs with it).
    sona-virtual-machines.url = "github:sona-linux/sona-virtual-machines";
    sona-virtual-machines.flake = false;
    # Devin Prater's pack (github.com/devinprater/retro-tts-pack), from
    # Sona's copy, and so are the two small flakes it uses.
    retro-tts-pack.url = "github:sona-linux/retro-tts-pack";
    retro-tts-pack.inputs.nixpkgs.follows = "nixpkgs";
    retro-tts-pack.inputs.flake-utils.url = "github:sona-linux/flake-utils";
    retro-tts-pack.inputs.flake-utils.inputs.systems.url = "github:sona-linux/nix-systems";
    # Carol Weeks's programs, from her repositories in sona-groop (carol.nix).
    purple-desserts.url = "github:sona-groop/purple-desserts";
    purple-desserts.flake = false;
    storyshelf.url = "github:sona-groop/storyshelf";
    storyshelf.flake = false;

    # The Sona Linux Installer: a Windows program that installs Sona with
    # no USB stick. Its Sona side is a NixOS module that the live disc
    # imports (iso.nix), so the disc can be started from Windows and install
    # Sona by itself. Only the live disc uses it.
    sona-linux-installer.url = "github:sona-linux/sona-linux-installer";
    sona-linux-installer.inputs.nixpkgs.follows = "nixpkgs";

    # Home Manager looks after the settings in each person's home folder.
    # The release that goes with the NixOS release above. Home Manager's
    # main branch moves on to the next release and then warns that its
    # version and NixOS's don't match.
    home-manager.url = "github:nix-community/home-manager/release-26.11";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = inputs@{ self, nixpkgs, linda, postroom, sona-bt-pair, station, sonobus, space-battles, sona-linux-installer, home-manager, ... }:
    let
      lib = nixpkgs.lib;

      # The programs above that are not a core part of Sona, by name.
      sonaApps = lib.getAttrs [ "sona-studio" "sona-mud" "sona-jukebox" "talking-maps" "audiovault-desktop" "virtual-cables" "sonobus-window" "sona-chat" "barnard-window" "teamtalk-bot" "codex-access" "coderabbit" "sound-packs" "sona-media-center" "purple-desserts" "storyshelf" "retro-tts-pack" "sona-magnifier" "sona-virtual-machines" ] inputs;
      # The apps among the inputs: the ones a computer may update every day,
      # without waiting for the weekly release of the core (app-pins.nix,
      # "sona update apps"). Every input above that is a program of its
      # own, but not the Retro TTS Pack, which is a flake with inputs of its
      # own (so it moves with the core), and not Bluetooth pairing, which is
      # part of the desktop. NixOS, Linda, Home Manager and Sona itself are
      # the core.
      appInputNames = builtins.attrNames (removeAttrs sonaApps [ "retro-tts-pack" ])
        ++ [ "postroom" "station" "sonobus" "space-battles" ];
      # The apps of one computer, with the newer versions in its
      # /etc/nixos/sona-app-pins.json, if any (app-pins.nix).
      appPinsFor = dir: import ./app-pins.nix {
        inherit lib inputs;
        lock = builtins.fromJSON (builtins.readFile ./flake.lock);
        names = appInputNames;
        pins = readJSON dir "sona-app-pins.json" { };
        coreTime = self.lastModified or 0;
        catalog = builtins.fromJSON (builtins.readFile ./team-software/catalog.json);
        programs = import ./program-versions.nix lib;
      };
      # What Sona's files are handed (sonaArgs below), with those apps.
      sonaArgsFor = dir:
        let apps = (appPinsFor dir).inputs; in
        sonaArgs // {
          inherit (apps) postroom station sonobus space-battles;
          sonaApps = sonaApps // removeAttrs apps [ "postroom" "station" "sonobus" "space-battles" ];
        };
      # Sona's source with each of those programs in the folder it had
      # before it moved out, for the checks that read them from there.
      # (Carol's are left out: no check reads them, and her repositories
      # hold more than Sona builds, such as her Android versions.)
      sonaTestRoot = nixpkgs.legacyPackages.x86_64-linux.runCommand "sona-test-root" { } ''
        cp -r ${self} $out
        chmod -R u+w $out
        cp -r ${sonaApps.sona-studio} $out/sona-studio
        cp -r ${sonaApps.sona-mud} $out/sona-mud
        cp -r ${sonaApps.sona-jukebox} $out/sona-jukebox
        cp -r ${sonaApps.talking-maps} $out/talking-maps
        cp -r ${sonaApps.audiovault-desktop} $out/audiovault-desktop
        cp -r ${sonaApps.virtual-cables} $out/virtual-cables
        cp -r ${sonaApps.sonobus-window} $out/sonobus-window
        cp -r ${sonaApps.barnard-window} $out/barnard-window
        cp -r ${sonaApps.teamtalk-bot} $out/teamtalk-bot
        cp -r ${sonaApps.codex-access} $out/codex-access
        cp -r ${sonaApps.coderabbit} $out/coderabbit
        cp -r ${sonaApps.sound-packs} $out/sound-packs
        cp -r ${sonaApps.sona-media-center} $out/sona-media-center
        cp -r ${sonaApps.sona-virtual-machines} $out/sona-virtual-machines
        chmod -R u+w $out
      '';

      # Every input's source (and their inputs' sources). The live ISO
      # carries them so installing needs no download, and installed
      # computers keep them so cleaning up never deletes what a rebuild
      # needs.
      sources = input: [ input.outPath ]
        ++ lib.concatMap sources (builtins.attrValues (input.inputs or { }));
      sonaSources = lib.unique ([ self.outPath ]
        ++ lib.concatMap sources [ nixpkgs linda postroom sona-bt-pair station sonobus space-battles sona-linux-installer home-manager ]
        # Not the Retro TTS Pack's: it bundles engines that aren't free
        # software, so the disc doesn't carry it; a computer that adds Retro
        # voices fetches it itself.
        ++ lib.concatMap sources (builtins.attrValues (removeAttrs sonaApps [ "retro-tts-pack" ])));

      readJSON = dir: name: default:
        if builtins.pathExists (dir + "/${name}")
        then builtins.fromJSON (builtins.readFile (dir + "/${name}"))
        else default;

      # One Sona computer.
      #   name:        its name after "#" in /etc/nixos#name
      #   dir:         its /etc/nixos folder (./. in its flake.nix), where
      #                Sona Manager keeps its sona-*.json files
      #   users:       the people who get Sona's desktop settings (people
      #                added in Sona Manager's Accounts tab get them too)
      #   modules:     its own files, such as configuration.nix
      #   homeModules: extra home settings for someone: { name = [ ./x.nix ]; }
      sonaSystem = args: lib.nixosSystem {
        system = "x86_64-linux";
        specialArgs = sonaArgsFor args.dir;
        modules = sonaModules args;
      };
      # What Sona's files are handed besides the usual: where Linda and
      # Sona's own programs come from.
      sonaArgs = { inherit linda postroom sona-bt-pair station sonobus space-battles sonaApps; };
      # The files a Sona computer is made of. (The test in a virtual machine
      # further down is made of the same ones.)
      sonaModules = { name ? "sona", dir, users ? [ ], modules ? [ ], homeModules ? { } }:
        let
          added = lib.attrNames (lib.filterAttrs (n: p: p.new or false)
            (readJSON dir "sona-users.json" { }));
          appPins = appPinsFor dir;
        in
        [
          ./sona.nix
          (import ./sona-extra.nix { inherit dir; })
          {
            # Where Sona Manager rebuilds this computer from, and what it
            # changed.
            sona.flake = "/etc/nixos#${name}";
            sona.apps = readJSON dir "sona-apps.json" [ ];
            # "vmware" was a service until VMware Workstation left Sona
            # (2026-12-20); an older file that still names it must build.
            sona.services = builtins.removeAttrs
              (readJSON dir "sona-services.json" { }) [ "vmware" ];
            # Programs that come with Sona and were removed by this
            # computer's person (sona-programs.nix). No file: everything.
            sona.programChoice = readJSON dir "sona-programs.json" { };
            # The desktops chosen in Sona Manager (desktops.nix). No file:
            # the Sona desktop and MATE.
            sona.desktopChoice = readJSON dir "sona-desktops.json" { };
            # Apps updated by themselves, every day (app-pins.nix): their
            # sources are kept too, so a later change needs no download.
            system.extraDependencies = sonaSources ++ appPins.pinnedSources;
            sona.appCatalogPins = appPins.catalog;
            sona.appProgramPins = appPins.programs;
            # Which versions of the apps this system was built with, for
            # "sona update apps" (sona-tools/sona).
            environment.etc."sona/app-versions.json".text = builtins.toJSON appPins.versions;
          }
          home-manager.nixosModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.extraSpecialArgs = { inherit (sonaArgsFor dir) sonaApps; };
            home-manager.useUserPackages = true;
            # When a file of the person's own is in the way of one of
            # Sona's (a copy of the README put back from a backup, say,
            # where Sona keeps a link to the newest one), it is moved
            # aside as NAME.kept-by-sona and Sona's goes in. Left to
            # itself Home Manager stops there instead, and then none of
            # the person's Sona settings were put in place: not at that
            # start, and not at any start or update after it.
            home-manager.backupFileExtension = "kept-by-sona";
            home-manager.overwriteBackup = true;
            home-manager.users = lib.genAttrs (lib.unique (users ++ added)) (user: {
              imports = [ ./home.nix ./sona-home.nix ] ++ (homeModules.${user} or [ ]);
            });
          }
        ] ++ modules;

      # The person the checks below use, set up the way the installer sets
      # up the person who installs Sona. Without anyone, the half of Sona
      # that lives in each person's home folder (home.nix and sona-home.nix:
      # the sound packs, the desktop settings, Linda's add-ons) was never
      # built by the daily check, so a fault in it would have passed and
      # then stopped the update on every real computer.
      testPerson = {
        users.users.sona = {
          isNormalUser = true;
          description = "Sona";
          extraGroups = [ "networkmanager" "wheel" "audio" "video" "brlapi" ];
        };
        services.displayManager.autoLogin = {
          enable = true;
          user = "sona";
        };
        system.stateVersion = "26.11";
      };

      # The person in a test virtual machine: as above, and the QEMU guest
      # agent, as the installer sets up a Sona installed in QEMU
      # (installer/sona-hardware.py). Without it, Sona rightly asks at
      # login whether to add the guest tools (sona notify), and that
      # question took the keyboard in the middle of the tests.
      testMachine = lib.recursiveUpdate testPerson {
        services.qemuGuest.enable = true;
        # Never Christmas in a test machine: on December 25 Sona says its
        # Christmas greeting 45 seconds after login (sona-sounds.py), and
        # sona-vm-test's "Silence measures as silence" heard it (December
        # 25, 2026). The greeting has its own check (checks/christmas-test.py).
        environment.sessionVariables.SONA_XMAS_DATE = "07-01";
      };

      # A computer set up for Sona Kids (kids.nix): a child's account "kid"
      # that logs in automatically to the locked kids launcher, and a
      # grown-up admin "parent" whose password leaves it. The kids VM test
      # (checks/kids-test.py) boots this. The tiles are a small, light set,
      # so the test does not wait on a heavy program.
      kidsTestPerson = {
        users.users.kid = {
          isNormalUser = true;
          description = "Conner";
          extraGroups = [ "audio" "video" ];
        };
        users.users.parent = {
          isNormalUser = true;
          description = "Parent";
          extraGroups = [ "wheel" "networkmanager" "audio" "video" ];
          password = "parentpw";
        };
        services.displayManager.autoLogin = {
          enable = true;
          user = "kid";
        };
        sona.kids.users = [ "kid" ];
        sona.kids.parent = "parent";
        sona.kids.tiles = [
          # Calculator first (a light, known window) so the test can open
          # and close it quickly; Memory Match shows a real child's game
          # is listed too.
          { label = "Calculator"; command = "gnome-calculator"; icon = "accessories-calculator";
            color = "#1565c0"; }
          { label = "Memory Match"; command = "purple-desserts"; icon = "applications-games";
            color = "#6a1b9a"; }
        ];
        system.stateVersion = "26.11";
      };

      # For the "Contributed program check" (CONTRIBUTING.txt,
      # tools/contributed-program-check.py), which GitHub runs on a pull
      # request that adds or changes a program in team-software/. A Sona
      # computer whose person installed the given optional programs:
      #   nix eval --raw .#lib.systemWithPrograms --apply 'f: (f [ "ID" ]).config.system.build.toplevel.drvPath'
      # and lib.teamPrograms.ID is one program from team-software/, built
      # with the same packages as on a Sona computer:
      #   nix build .#lib.teamPrograms.ID
      systemWithPrograms = added: sonaSystem {
        dir = ./.;
        users = [ "sona" ];
        modules = [ testPerson {
          fileSystems."/" = { device = "/dev/disk/by-label/root"; fsType = "ext4"; };
          boot.loader.grub.enable = false;
          sona.programChoice = { base = "full"; removed = [ ]; inherit added; };
        } ];
      };
    in
    {
      lib = {
        inherit sonaSystem systemWithPrograms;
        # The inputs that are apps, which update every day (app-pins.nix,
        # tools/publish-app-pins.sh).
        inherit appInputNames;
        teamPrograms = import ./team-software/packages.nix {
          inherit (systemWithPrograms [ ]) pkgs;
        };
        # What the daily version refresh moves, and what proves that a new
        # version of each program works (refresh.nix,
        # tools/refresh-programs.py).
        refresh = import ./refresh.nix {
          inherit lib inputs sonaApps;
          inherit (systemWithPrograms [ ]) pkgs;
          inherit ((systemWithPrograms [ ]).config.programs.nix-ld) libraries;
          inherit (self.lib) teamPrograms;
          packages = self.packages.x86_64-linux;
          checks = self.checks.x86_64-linux;
        };
      };

      # The live ISO (iso.nix), with the installer (installer.nix).
      nixosConfigurations.sona-iso = lib.nixosSystem {
        system = "x86_64-linux";
        specialArgs = {
          inherit linda postroom sona-bt-pair station sonobus space-battles sona-linux-installer sonaApps;
          sonaInputs = sonaSources;
          sonaSelf = self;
        };
        modules = [
          ./iso.nix
          ./installer.nix
          home-manager.nixosModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.extraSpecialArgs = { inherit sonaApps; };
            home-manager.useUserPackages = true;
            # As on an installed computer (sonaModules above).
            home-manager.backupFileExtension = "kept-by-sona";
            home-manager.overwriteBackup = true;
            # The live user gets Sona's desktop settings too.
            home-manager.users.nixos = {
              imports = [ ./home.nix ./sona-home.nix ];
            };
          }
        ];
      };
      # The big disc: the same with Full Sona and NVIDIA's drivers on it, and
      # with what it takes to install it without the internet (mega-iso.nix).
      nixosConfigurations.sona-mega-iso = self.nixosConfigurations.sona-iso.extendModules {
        modules = [ ./mega-iso.nix ];
        specialArgs = { inherit sonaSystem; };
      };
      # The dedicated "Sona Kids" live image (kids-iso.nix): an ordinary
      # Sona that boots straight into the locked kids launcher.
      #     nix build .#sona-kids-iso
      nixosConfigurations.sona-kids-iso = lib.nixosSystem {
        system = "x86_64-linux";
        specialArgs = {
          inherit linda postroom sona-bt-pair station sonobus space-battles sonaApps;
          sonaInputs = sonaSources;
          sonaSelf = self;
        };
        modules = [
          ./kids-iso.nix
          ./installer.nix
          home-manager.nixosModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.extraSpecialArgs = { inherit sonaApps; };
            home-manager.useUserPackages = true;
            home-manager.backupFileExtension = "kept-by-sona";
            home-manager.overwriteBackup = true;
            home-manager.users.nixos = {
              imports = [ ./home.nix ./sona-home.nix ];
            };
          }
        ];
      };

      # The live ISO, and Sona's own programs (the ones NixOS doesn't have),
      # so they can be built on their own: nix build .#sona-iso, .#teamtalk...
      packages.x86_64-linux =
        let
          # The package set of an ordinary installed Sona computer (not the
          # ISO's, which changes the installer), so what GitHub builds is
          # exactly what Sona computers ask the download server for.
          # It has one person in it (testPerson, above).
          system = sonaSystem {
            dir = ./.;
            users = [ "sona" ];
            modules = [
              testPerson
              {
                fileSystems."/" = { device = "/dev/disk/by-label/root"; fsType = "ext4"; };
                boot.loader.grub.enable = false;
              }
            ];
          };
          pkgs = system.pkgs;
          ubuntu = import ./secure-boot/ubuntu.nix { inherit lib pkgs; };
        in
        {
          sona-iso = self.nixosConfigurations.sona-iso.config.system.build.isoImage;
          # The mega disc: the regular disc with Full Sona's programs and
          # NVIDIA's drivers on it (mega-iso.nix), so nothing needs the
          # internet while installing: nix build .#sona-mega-iso
          sona-mega-iso = self.nixosConfigurations.sona-mega-iso.config.system.build.isoImage;
          # The regular disc, which can start with Secure Boot on too, and
          # then installs a Sona that does (secure-boot/live.nix). Tested
          # with secure-boot/test-live.py and secure-boot/test-install.py.
          sona-secure-boot-iso = (self.nixosConfigurations.sona-iso.extendModules {
            modules = [ ./secure-boot/live.nix ];
          }).config.system.build.isoImage;
          # What Ubuntu signed, which Sona starts with then: shim and GRUB, and
          # the kernel (secure-boot/ubuntu.nix).
          sona-ubuntu-loader = ubuntu.loader;
          sona-ubuntu-kernel = ubuntu.kernel;
          # An installed computer with Secure Boot on, in hidden machines
          # (secure-boot/test-installed.py): it starts, updates, goes back,
          # refuses what isn't signed, and leaves other systems alone.
          #     nix build -L .#sona-secure-boot-test
          sona-secure-boot-disk = import ./secure-boot/test-disk.nix { inherit nixpkgs pkgs; };
          sona-secure-boot-test = pkgs.runCommand "sona-secure-boot-test"
            {
              nativeBuildInputs = [ pkgs.python3 pkgs.python3Packages.virt-firmware pkgs.qemu_kvm pkgs.openssl ];
              requiredSystemFeatures = [ "kvm" ];
              SONA_OVMF = "${pkgs.OVMFFull.fd}/FV";
            }
            "python3 ${./secure-boot}/test-installed.py ${self.packages.x86_64-linux.sona-secure-boot-disk} $out";
          # What the Sona Linux Installer for Windows takes from the live
          # disc besides its store: the kernel, the initrd that finds the
          # store on the SONAWIN partition, the boot loader and boot.json
          # (sona-from-windows.nix in the installer's repository).
          sona-from-windows-files = self.nixosConfigurations.sona-iso.config.system.build.sonaFromWindows;
          sona-kids-iso = self.nixosConfigurations.sona-kids-iso.config.system.build.isoImage;
          # A whole installed Sona system. The daily version refresh on
          # GitHub builds this before it lets new versions of Linda or
          # NixOS into main (.github/workflows/refresh-versions.yml).
          sona-system = system.config.system.build.toplevel;
          # The same computer with Secure Boot on (secure-boot/installed.nix).
          # Its settings also ask for two drivers that Secure Boot refuses
          # (the "hardware" check looks what becomes of them).
          sona-secure-boot-system =
            let
              computer = system.extendModules {
                modules = [
                  (import ./sona-extra.nix { dir = ./checks/secure-boot-drivers; })
                  { fileSystems."/boot" = { device = "/dev/disk/by-label/ESP"; fsType = "vfat"; }; }
                ];
              };
            in
            computer.config.system.build.toplevel // { inherit computer; };
          # Sona Manager and the Sona desktop's own programs, by themselves.
          sona-manager = nixpkgs.lib.findFirst (p: (p.pname or "") == "sona-manager") null
            system.config.environment.systemPackages;
          # Sona, started in a virtual machine nobody sees, as a person
          # logging in for the first time: it must reach the desktop by
          # itself, the screen reader must be running, and speech must
          # really come out, from the screen reader and from every Speech
          # Dispatcher voice. The sound is recorded and measured
          # (checks/vm-test.py). The daily version refresh runs it after
          # the build, because a system that builds can still be silent.
          #     nix build -L .#sona-vm-test
          sona-vm-test = nixpkgs.lib.nixos.runTest {
            name = "sona-starts-and-talks";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              # Cthulhu, which Sona has but doesn't install unless asked,
              # is added here so that the test can choose it.
              sona.programChoice = { added = [ "cthulhu" ]; };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # A sound card that leads nowhere, so sound is set up as on a
              # real computer and what is played can be recorded.
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
                # Somewhere to plug a USB stick in, while the test runs.
                "-device qemu-xhci,id=usb"
              ];
              environment.systemPackages = [
                # Run a command as the logged-in person, inside their
                # desktop: sona-test-as 'COMMAND'
                # The command goes through a file, so that quotes in it
                # stay as they are, and "su -" gives it the person's own
                # surroundings and nothing of the administrator's.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # How loud a recording is, as one number: 0 is silence.
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/vm-test.py;
          };
          # The same, all of it, on Ubuntu's signed kernel, which a computer
          # with Secure Boot has: its drivers for sound, screens and USB
          # sticks are others. (sona-secure-boot-test is for how that starts.)
          #     nix build -L .#sona-ubuntu-kernel-test
          sona-ubuntu-kernel-test = self.packages.x86_64-linux.sona-vm-test.extendNixOS {
            module.sona.secureBoot.enable = true;
            specialArgs = sonaArgs;
          };
          # Sona with KDE Plasma chosen as the computer's desktop, in a
          # virtual machine nobody sees: it must log in to KDE, and Linda
          # must run there and speak (checks/kde-test.py). By hand:
          #     nix build -L .#sona-kde-test
          sona-kde-test = nixpkgs.lib.nixos.runTest {
            name = "sona-kde-starts-and-talks";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  # KDE chosen for the whole computer, next to the Sona
                  # desktop (Sona Manager, Desktops; desktops.nix).
                  { sona.desktopChoice = lib.mkForce { desktops = [ "sona" "kde" ]; start = "kde"; }; }
                ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # A sound card that leads nowhere, so sound is set up as on a
              # real computer and what is played can be recorded.
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
                # Somewhere to plug a USB stick in, while the test runs.
                "-device qemu-xhci,id=usb"
              ];
              environment.systemPackages = [
                # Run a command as the logged-in person, inside their
                # desktop: sona-test-as 'COMMAND'
                # The command goes through a file, so that quotes in it
                # stay as they are, and "su -" gives it the person's own
                # surroundings and nothing of the administrator's.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # How loud a recording is, as one number: 0 is silence.
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/kde-test.py;
          };
          # Switching from the Sona desktop to KDE without restarting the
          # computer, in a virtual machine nobody sees
          # (checks/desktop-switch-test.py). The machine starts in the Sona
          # desktop; the test switches the system to KDE, as "sona desktop
          # kde" does, and the desktop session ends. KDE must then start by
          # itself, and Linda must start once there, without falling over,
          # and be heard. On December 25, 2026 the login screen kept its old
          # settings and started the Sona desktop that had just been
          # removed, and later every startup program in KDE, Linda too,
          # started before KDE's screen was there. By hand:
          #     nix build -L .#sona-desktop-switch-test
          sona-desktop-switch-test = nixpkgs.lib.nixos.runTest {
            name = "sona-desktop-switch-without-restart";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  # Both desktops installed, the Sona desktop starting
                  # (Sona Manager, Desktops; desktops.nix).
                  { sona.desktopChoice = lib.mkForce { desktops = [ "sona" "kde" ]; }; }
                ];
              };
              # The same system with KDE starting: what "sona desktop kde"
              # builds and switches to.
              specialisation.kde.configuration = {
                sona.desktopChoice = lib.mkForce { desktops = [ "sona" "kde" ]; start = "kde"; };
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # A sound card that leads nowhere, so what is played can be
              # recorded.
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.systemPackages = [
                # As in sona-kde-test: a command as the logged-in person.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/desktop-switch-test.py;
          };
          # Sona with i3 and I38 chosen by the person who logs in, in a
          # virtual machine nobody sees: it must log in to i3 with I38's
          # settings made, and Linda must run there and speak
          # (checks/i3-test.py). By hand:
          #     nix build -L .#sona-i3-test
          sona-i3-test = nixpkgs.lib.nixos.runTest {
            name = "sona-i3-starts-and-talks";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  # i3 installed next to the Sona desktop, and chosen by the
                  # person (Sona Manager, Desktops; desktops.nix).
                  {
                    sona.desktopChoice = lib.mkForce { desktops = [ "sona" "i3" ]; };
                    systemd.tmpfiles.rules = [
                      "d /home/sona/.config 0755 sona users -"
                      "d /home/sona/.config/sona 0755 sona users -"
                      "f+ /home/sona/.config/sona/desktop 0644 sona users - i3"
                    ];
                  }
                ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # A sound card that leads nowhere, so sound is set up as on a
              # real computer and what is played can be recorded.
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
                # Somewhere to plug a USB stick in, while the test runs.
                "-device qemu-xhci,id=usb"
              ];
              environment.systemPackages = [
                # Run a command as the logged-in person, inside their
                # desktop: sona-test-as 'COMMAND'
                # The command goes through a file, so that quotes in it
                # stay as they are, and "su -" gives it the person's own
                # surroundings and nothing of the administrator's.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # How loud a recording is, as one number: 0 is silence.
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/i3-test.py;
          };
          # Sona with LinDeck Classic chosen by the person who logs in, in a
          # virtual machine nobody sees: it must log in to LinDeck, start
          # Linda once (Sona's sona-reader, never LinDeck's own start too),
          # lock and unlock the screen with and without a password, and hand
          # Add or Remove Programs to Sona Manager (checks/lindeck-test.py).
          # By hand:
          #     env -u DISPLAY -u WAYLAND_DISPLAY nix build -L .#sona-lindeck-test
          sona-lindeck-test = nixpkgs.lib.nixos.runTest {
            name = "sona-lindeck-starts-and-talks";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  # LinDeck Classic installed next to the Sona desktop, and
                  # chosen by the person (Sona Manager, Desktops; desktops.nix).
                  # sudo without a password, as with "Password for system
                  # changes" off, so Add or Remove Programs needs no
                  # password window.
                  {
                    sona.desktopChoice = lib.mkForce { desktops = [ "sona" "lindeck" ]; };
                    security.sudo.wheelNeedsPassword = lib.mkForce false;
                    # To find LinDeck's windows by their names.
                    environment.systemPackages = [ pkgs.xdotool ];
                    systemd.tmpfiles.rules = [
                      "d /home/sona/.config 0755 sona users -"
                      "d /home/sona/.config/sona 0755 sona users -"
                      "f+ /home/sona/.config/sona/desktop 0644 sona users - lindeck"
                    ];
                  }
                ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # A sound card that leads nowhere, so sound is set up as on a
              # real computer and what is played can be recorded.
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
                # Somewhere to plug a USB stick in, while the test runs.
                "-device qemu-xhci,id=usb"
              ];
              environment.systemPackages = [
                # Run a command as the logged-in person, inside their
                # desktop: sona-test-as 'COMMAND'
                # The command goes through a file, so that quotes in it
                # stay as they are, and "su -" gives it the person's own
                # surroundings and nothing of the administrator's.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # How loud a recording is, as one number: 0 is silence.
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/lindeck-test.py;
          };
          # Sona's talking login screen (login-screen.nix), in a virtual
          # machine nobody sees, on a computer where automatic login was
          # turned off the old way (sona.consoleLogin): it must say "Sona
          # login" and ask for the password, say that a wrong password is
          # wrong, and then log in to a desktop where the screen reader
          # talks. What comes out of the machine's sound card is recorded
          # into this build's result (checks/login-test.py).
          #     nix build -L .#sona-login-test
          sona-login-test = nixpkgs.lib.nixos.runTest {
            name = "sona-login-screen-talks";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  {
                    # Automatic login off, as Sona Manager turned it off
                    # before December 2026: the person is still named.
                    services.displayManager.autoLogin.enable = lib.mkForce false;
                    sona.consoleLogin = true;
                    users.users.sona.password = "sona";
                  }
                ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
              ];
            };
            testScript = builtins.readFile ./checks/login-test.py;
          };
          # The Sona console menu (sona-repair console, sona.nix), in a
          # virtual machine nobody sees: logging in at the second text
          # console opens it, Fenrir is heard reading it, the arrow keys and
          # Escape work, and "sudo -i" there does not open it again as root
          # (checks/console-menu-test.py). The sound is recorded into the
          # result.
          #     nix build -L .#sona-console-menu-test
          sona-console-menu-test = nixpkgs.lib.nixos.runTest {
            name = "sona-console-menu";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [
                  testMachine
                  { users.users.sona.password = "sona"; }
                ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
            };
            testScript = builtins.readFile ./checks/console-menu-test.py;
          };
          # Reset this computer, Keep my files (sona reset, reset.nix), in a
          # virtual machine nobody sees: a Sona that was used (a file, a
          # changed desktop setting, Linda at another speed, a program and a
          # setting added in Sona Manager) is reset; after the restart the
          # file and the account are there, the desktop setting and Sona's
          # settings are back to Sona's own, Linda keeps its speed, and the
          # program and the setting are out of the setup. Nothing is really
          # built: nixos-rebuild, nix-env and switch-to-configuration are
          # stand-ins inside the machine (checks/reset-keep-test.py).
          #     nix build -L .#sona-reset-test
          sona-reset-test = nixpkgs.lib.nixos.runTest {
            name = "sona-reset-keep-my-files";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              # The flake.nix the installer writes, to put in /etc/nixos.
              environment.etc."sona-test/flake.nix".source = ./installer/flake.nix;
              environment.systemPackages = [ pkgs.dconf pkgs.dbus pkgs.python3 ];
              # As on a real computer: Sona Manager sets the next start with it.
              system.switch.enable = true;
            };
            testScript = builtins.readFile ./checks/reset-keep-test.py;
          };
          # Weekly or daily updates (sona update, sona check, sona track) with
          # the real Nix, in a virtual machine nobody sees: a Sona installed
          # before weekly updates (main) updates onto the stable branch and
          # keeps working, one ahead of stable keeps its newer Sona, and one
          # that chose daily stays on main. GitHub is a stand-in inside the
          # machine (checks/fake-github.py), so nothing reaches the internet;
          # building and switching are stand-ins (checks/update-track-vm-test.py).
          #     nix build -L .#sona-update-track-test
          sona-update-track-test = let
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            # A certificate for the stand-in GitHub, from a made-up
            # authority only this machine trusts.
            fakeGithubCert = hostPkgs.runCommand "fake-github-cert"
              { nativeBuildInputs = [ hostPkgs.openssl ]; } ''
                mkdir $out
                openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Sona test authority" \
                  -keyout ca.key -out $out/ca.pem
                openssl req -newkey rsa:2048 -nodes -subj "/CN=github.com" -keyout $out/key.pem -out req.csr
                printf 'subjectAltName=DNS:github.com,DNS:api.github.com\n' > ext
                openssl x509 -req -in req.csr -CA $out/ca.pem -CAkey ca.key -CAcreateserial \
                  -days 3650 -extfile ext -out $out/cert.pem
              '';
          in nixpkgs.lib.nixos.runTest {
            name = "sona-weekly-or-daily-updates";
            inherit hostPkgs;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              environment.etc."sona-test/flake.nix".source = ./installer/flake.nix;
              environment.systemPackages = [ pkgs.git pkgs.curl ];
              networking.hosts."127.0.0.1" = [ "github.com" "api.github.com" ];
              # No internet here: Nix must not look for its global list of
              # flake names (channels.nixos.org) either.
              nix.settings.flake-registry = "";
              security.pki.certificateFiles = [ "${fakeGithubCert}/ca.pem" ];
              systemd.services.fake-github = {
                wantedBy = [ "multi-user.target" ];
                path = [ pkgs.git ];
                environment.HOME = "/root";
                environment.GIT_CONFIG_NOSYSTEM = "1";
                serviceConfig.ExecStart = "${pkgs.python3}/bin/python3 ${./checks/fake-github.py} "
                  + "/srv/Sona ${fakeGithubCert}/cert.pem ${fakeGithubCert}/key.pem /tmp/github.log";
                serviceConfig.Restart = "always";
              };
            };
            testScript = builtins.readFile ./checks/update-track-vm-test.py;
          };
          # Apps update every day on their own, apart from the core (sona
          # update apps, app-pins.nix), with the real Nix and the real timers'
          # services, in a virtual machine nobody sees: a computer on weekly
          # updates gets an app's new version from the app-pins branch while
          # its Sona stays on stable; an open app is skipped and updated
          # after it closes; sona revert takes an app update back; turned
          # off, the daily run does nothing; the next weekly release then
          # brings that version with the core. GitHub is a stand-in inside
          # the machine (checks/fake-github.py) and the list is published
          # there by the real tools/publish-app-pins.sh; building and
          # switching are stand-ins (checks/app-updates-vm-test.py). NixOS's
          # store and Sona's are stand-ins too (checks/fake-store.py): they
          # are stopped, as without the internet, and the updates wait.
          #     nix build -L .#sona-app-updates-test
          sona-app-updates-test = let
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            fakeGithubCert = hostPkgs.runCommand "fake-github-cert"
              { nativeBuildInputs = [ hostPkgs.openssl ]; } ''
                mkdir $out
                # Python (Sona Manager) is stricter than Nix and wants a keyUsage.
                openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Sona test authority" \
                  -addext "keyUsage=critical,keyCertSign,cRLSign" -keyout ca.key -out $out/ca.pem
                openssl req -newkey rsa:2048 -nodes -subj "/CN=github.com" -keyout $out/key.pem -out req.csr
                printf 'subjectAltName=DNS:github.com,DNS:api.github.com,DNS:cache.nixos.org,DNS:sonalinux.com\n' > ext
                openssl x509 -req -in req.csr -CA $out/ca.pem -CAkey ca.key -CAcreateserial \
                  -days 3650 -extfile ext -out $out/cert.pem
              '';
          in nixpkgs.lib.nixos.runTest {
            name = "sona-app-updates";
            inherit hostPkgs;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: let
              fakeStore = address: {
                wantedBy = [ "multi-user.target" ];
                serviceConfig.ExecStart = "${pkgs.python3}/bin/python3 ${./checks/fake-store.py} "
                  + "${address} ${fakeGithubCert}/cert.pem ${fakeGithubCert}/key.pem";
              };
            in {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              # A second person, with programs from Flathub of their own.
              users.users.mia.isNormalUser = true;
              # The nightly update, which the test starts by hand.
              sona.services.autoupdate = true;
              systemd.timers.sona-auto-update.wantedBy = nixpkgs.lib.mkForce [ ];
              # The next system version, for a real switch to it: Sona Manager
              # is newer there, and so are the services that start it.
              system.switch.enable = true;
              specialisation.newer.configuration.systemd.services = nixpkgs.lib.genAttrs
                [ "sona-app-updates" "sona-app-updates-waiting" "sona-auto-update" "sona-clean" ]
                (_: { environment.SONA_TEST = "newer"; });
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              environment.etc."sona-test/flake.nix".source = ./installer/flake.nix;
              environment.etc."sona-test/app-pins.nix".source = ./app-pins.nix;
              environment.etc."sona-test/app-pins.py".source = ./tools/app-pins.py;
              environment.etc."sona-test/publish-app-pins.sh".source = ./tools/publish-app-pins.sh;
              environment.systemPackages = [ pkgs.git pkgs.curl pkgs.python3 ];
              networking.hosts."127.0.0.1" = [ "github.com" "api.github.com" ];
              networking.hosts."127.0.0.2" = [ "cache.nixos.org" ];
              networking.hosts."127.0.0.3" = [ "sonalinux.com" ];
              systemd.services.fake-nixos-store = fakeStore "127.0.0.2";
              systemd.services.fake-sona-store = fakeStore "127.0.0.3";
              nix.settings.flake-registry = "";
              security.pki.certificateFiles = [ "${fakeGithubCert}/ca.pem" ];
              systemd.services.fake-github = {
                wantedBy = [ "multi-user.target" ];
                path = [ pkgs.git ];
                environment.HOME = "/root";
                environment.GIT_CONFIG_NOSYSTEM = "1";
                serviceConfig.ExecStart = "${pkgs.python3}/bin/python3 ${./checks/fake-github.py} "
                  + "/srv/Sona ${fakeGithubCert}/cert.pem ${fakeGithubCert}/key.pem /tmp/github.log";
                serviceConfig.Restart = "always";
              };
            };
            testScript = builtins.readFile ./checks/app-updates-vm-test.py;
          };
          # Reset this computer, Remove everything, and the talking
          # first-start setup after it (reset.nix, sona-tools/sona-first-start),
          # in a virtual machine nobody sees: the account, its files and its
          # automatic login go, a saved Wi-Fi network stays, the setup talks
          # on the first text screen (recorded into this build's result,
          # 1-first-start.wav), and typed at on the machine's keyboard it makes
          # a new administrator account with a password, which then logs in
          # (checks/reset-everything-test.py). The machine's own setup has no
          # account, as a Sona after Remove everything; nothing is really
          # built (stand-ins inside the machine).
          #     nix build -L .#sona-reset-everything-test
          sona-reset-everything-test = nixpkgs.lib.nixos.runTest {
            name = "sona-reset-remove-everything";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ ];
                modules = [ {
                  services.qemuGuest.enable = true;
                  system.stateVersion = "26.11";
                } ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.etc."sona-test/flake.nix".source = ./installer/flake.nix;
              system.switch.enable = true;
              # Nothing is built in the machine, and it is switched off at
              # the end (instead of restarted) so the test can start it again.
              systemd.services.sona-first-start.environment = {
                SONA_FIRST_START_BUILD = "stand-in";
                SONA_FIRST_START_RESTART = "poweroff";
              };
            };
            testScript = builtins.readFile ./checks/reset-everything-test.py;
          };
          # The first-start setup in a window that Linda reads, after Remove
          # everything (reset.nix, sona-tools/sona-first-start-graphical), in a
          # virtual machine nobody sees: the login screen logs the setup
          # account in by itself, the speed page speaks, Linda reads every page
          # as keys are typed on the machine's own keyboard, the account is
          # made, and at the next start it logs in and nothing of the setup is
          # left, the password in no log or file. The sound is recorded into
          # this build's result (1-graphical-setup.wav) and Linda's log too
          # (2-linda.log), for tools/hear-recording.sh
          # (checks/first-start-graphical-test.py). Nothing is really built.
          #     nix build -L .#sona-first-start-graphical-test
          sona-first-start-graphical-test = nixpkgs.lib.nixos.runTest {
            name = "sona-first-start-graphical";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ ];
                modules = [ {
                  services.qemuGuest.enable = true;
                  system.stateVersion = "26.11";
                } ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.etc."sona-test/flake.nix".source = ./installer/flake.nix;
              system.switch.enable = true;
              # Nothing is built in the machine, and it is switched off at
              # the end (instead of restarted) so the test can start it again.
              systemd.services.sona-first-start-graphical.environment = {
                SONA_FIRST_START_BUILD = "stand-in";
                SONA_FIRST_START_RESTART = "poweroff";
              };
              # What Linda says, in her log (for this test only).
              environment.sessionVariables.SONA_FIRST_START_LINDA_ARGS = "--debug-logging";
            };
            testScript = builtins.readFile ./checks/first-start-graphical-test.py;
          };
          # Braille displays (braille.nix, and "sona braille" in Sona
          # Manager), in a small virtual machine nobody sees: BRLTTY must
          # start for a USB braille plug and for the display chosen in Sona
          # Manager, at once and after a restart, and a program signing in
          # the way Linda does must get in and show braille on a stand-in
          # display (checks/braille-test.py). No real display, no Bluetooth.
          #     nix build -L .#sona-braille-test
          sona-braille-test = nixpkgs.lib.nixos.runTest {
            name = "sona-braille-displays";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            nodes.machine = { pkgs, ... }: {
              imports = [ ./braille.nix ];
              services.brltty.enable = true;
              # Otherwise the idle USB controller sleeps and misses the plug.
              boot.kernelParams = [ "usbcore.autosuspend=-1" ];
              users.users.alice = { isNormalUser = true; extraGroups = [ "brlapi" ]; };
              users.users.bob.isNormalUser = true;
              virtualisation.qemu.options = [
                # Where the USB serial plug goes in, and what is behind it.
                "-device qemu-xhci,id=usb"
                "-chardev ringbuf,id=brl"
              ];
              environment.systemPackages = [ pkgs.python3 ];
              # BrlAPI's own library, from BRLTTY itself.
              environment.variables.SONA_TEST_LIBBRLAPI = "${pkgs.brltty}/lib/libbrlapi.so";
              environment.etc."sona-test/sona".source = ./sona-tools/sona;
              environment.etc."sona-test/braille-standin.py".source = ./checks/braille-standin.py;
              environment.etc."sona-test/braille-client.py".source = ./checks/braille-client.py;
            };
            testScript = builtins.readFile ./checks/braille-test.py;
          };
          # Sona with a finger: the same virtual machine, with a made-up
          # touchscreen (checks/touch.py), tapping, holding and swiping in
          # the windows people use most (checks/touch-test.py). Not run by
          # GitHub; by hand, after a change to how windows take the mouse:
          #     nix build -L .#sona-touch-test
          sona-touch-test = nixpkgs.lib.nixos.runTest {
            name = "sona-with-a-finger";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              boot.kernelModules = [ "uinput" ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # The made-up touchscreen, and where things are on the
                # screen (checks/touch.py).
                (pkgs.writeShellScriptBin "sona-test-touch" ''
                  export GI_TYPELIB_PATH=${pkgs.at-spi2-core}/lib/girepository-1.0:${pkgs.glib.out}/lib/girepository-1.0:${pkgs.gobject-introspection}/lib/girepository-1.0
                  exec ${pkgs.python3.withPackages (ps: [ ps.evdev ps.pyatspi ps.pygobject3 ])}/bin/python3 ${./checks/touch.py} "$@"
                '')
                pkgs.xdotool
                pkgs.xinput
                pkgs.xdpyinfo
                pkgs.xwininfo
                pkgs.xprop
              ];
            };
            testScript = builtins.readFile ./checks/touch-test.py;
          };
          # Every key of the Sona desktop, in the same virtual machine, with
          # the screen reader running and writing down what it says: each
          # key must do what it is for, and what happens must be spoken.
          # Also keys pressed twice, keys while a window or menu is open,
          # other keyboard layouts, Num Lock and Caps Lock, and Linda's own
          # keys (checks/desktop-keys-test.py). Not run by GitHub; by hand,
          # after a change to the desktop's keys:
          #     nix build -L .#sona-desktop-keys-test
          # TeamTalk 5 with Linda reading it (checks/teamtalk-test.py): the
          # server list must be readable, and a server added, chosen and
          # connected to. Not run by GitHub; by hand:
          #     nix build -L .#sona-teamtalk-test
          sona-teamtalk-test = nixpkgs.lib.nixos.runTest {
            name = "sona-teamtalk";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: let
              sdk = (import nixpkgs { system = "x86_64-linux"; config.allowUnfree = true; }).callPackage ./teamtalk-sdk.nix { };
            in {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              sona.programChoice = { base = "full"; removed = [ ]; added = [ "teamtalk" ]; };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              # A TeamTalk server in the same machine, from BearWare's SDK.
              systemd.services.tt5srv-test = {
                serviceConfig = {
                  WorkingDirectory = "/var/lib/tt5srv-test";
                  StateDirectory = "tt5srv-test";
                  ExecStart = "${sdk}/libexec/teamtalk-sdk/tt5srv -nd -c /var/lib/tt5srv-test/tt5srv.xml";
                };
              };
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                pkgs.xdotool
              ];
            };
            testScript = builtins.readFile ./checks/teamtalk-test.py;
          };
          # Sona Manager's All Software on NixOS, read by Linda
          # (checks/all-software-test.py). Not run by GitHub; by hand:
          #     nix build -L .#sona-all-software-test
          sona-all-software-test = nixpkgs.lib.nixos.runTest {
            name = "sona-all-software";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              # As on an installed Sona (lib.nixosSystem does this): this system's
              # own nixpkgs in /etc/nix/registry.json, which All Software reads
              # without the internet.
              nix.registry.nixpkgs.flake = nixpkgs;
              virtualisation.memorySize = 6144;
              virtualisation.cores = 4;
              virtualisation.diskSize = 12288;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                pkgs.xdotool
              ];
            };
            testScript = builtins.readFile ./checks/all-software-test.py;
          };
          # Sona Virtual Machines on a whole Sona, installed the way Sona
          # Manager installs it, in a virtual machine nobody sees: what it
          # needs is there, a UEFI machine with Secure Boot and a TPM starts
          # in the person's own libvirt session, and Linda reads its window
          # (checks/virtual-machines-test.py). By hand:
          #     env -u DISPLAY -u WAYLAND_DISPLAY nix build -L .#sona-virtual-machines-test
          sona-virtual-machines-test = nixpkgs.lib.nixos.runTest {
            name = "sona-virtual-machines";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              # As "sona add sona-virtual-machines" writes sona-programs.json.
              sona.programChoice = { base = "full"; removed = [ ]; added = [ "sona-virtual-machines" ]; };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                pkgs.xdotool
              ];
            };
            testScript = builtins.readFile ./checks/virtual-machines-test.py;
          };
          sona-desktop-keys-test = nixpkgs.lib.nixos.runTest {
            name = "sona-desktop-keys";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              # The System Tray is optional; Super+B is tested with it.
              sona.programChoice = { base = "full"; removed = [ ]; added = [ "system-tray" "cthulhu" ]; };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
                # Somewhere to plug a USB stick in, for Places in the menu.
                "-device qemu-xhci,id=usb"
              ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
                # Hands a text to the screen reader's agent speech socket,
                # as Sona's programs do, and prints "ok" if it was taken:
                # sona-test-agent-speech alert|reply TEXT
                (pkgs.writers.writePython3Bin "sona-test-agent-speech" { } ''
                  import json
                  import os
                  import socket
                  import sys
                  kind, text = sys.argv[1:3]
                  path = os.path.join(os.environ["XDG_RUNTIME_DIR"],
                                      "sona-agent-speech.sock")
                  request = {"kind": kind, "text": text, "source": "Test",
                             "pids": []}
                  with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                      s.settimeout(3)
                      s.connect(path)
                      s.sendall(json.dumps(request).encode() + b"\n")
                      print(s.recv(16).decode().strip() or "no answer")
                '')
                # (xprop, xset and setxkbmap come with every Sona.)
                pkgs.xdotool
              ];
            };
            testScript = builtins.readFile ./checks/desktop-keys-test.py;
          };
          # The keys of Sona Studio, typed on the virtual machine's own
          # keyboard while the screen reader runs, so that every key goes
          # the way a person's does: through Linda first. Each key must
          # arrive (Sona Studio writes down the keys it gets) and do what it
          # is for (what it says, and what Linda then speaks). Tests that
          # read a window with no screen reader running cannot see a key
          # the screen reader keeps for itself: that is how L, M, S and the
          # other letters in Sona Studio's lists were lost once. The same
          # keys are then tried on Sona Studio as it was before that was put
          # right, where the letters must be lost: if they arrive there,
          # this test proves nothing any more. Then the letter keys of
          # Virtual Cables and Sona Manager, the same two ways, and how long
          # a key takes with and without Linda (checks/studio-keys-test.py).
          # Not run by GitHub; by hand, before a release and after a change
          # to keys or lists, or a new Linda:
          #     nix build -L .#sona-studio-keys-test
          sona-studio-keys-test =
            let
              # A program as it was before its lists were given the plain
              # role "list": made for this test only, never installed.
              before = package: file: package.overrideAttrs (old: {
                pname = "${old.pname}-before-letter-keys";
                postPatch = (old.postPatch or "") + ''
                  substituteInPlace ${file} --replace-fail \
                    "get_accessible().set_role(Atk.Role.LIST)" "get_accessible()"
                '';
              });
              studioBefore = before self.packages.x86_64-linux.sona-studio "sonastudio/a11y.py";
              cablesBefore = before self.packages.x86_64-linux.virtual-cables "virtual-cables";
              managerBefore = before self.packages.x86_64-linux.sona-manager "sona";
            in
            nixpkgs.lib.nixos.runTest {
              name = "sona-studio-keys-with-linda";
              hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
              node.specialArgs = sonaArgs;
              nodes.machine = { pkgs, config, ... }: {
                imports = sonaModules {
                  dir = ./.;
                  users = [ "sona" ];
                  modules = [ testMachine ];
                };
                virtualisation.memorySize = 4096;
                virtualisation.cores = 4;
                virtualisation.diskSize = 8192;
                # A sound card that leads nowhere, with a microphone that
                # hears nothing: Virtual Cables lists the microphone, and
                # its cables are made in the machine's own sound system.
                virtualisation.qemu.options = [
                  "-audiodev none,id=nowhere"
                  "-device intel-hda"
                  "-device hda-duplex,audiodev=nowhere"
                ];
                environment.systemPackages = [
                  (pkgs.writeShellScriptBin "sona-test-as" ''
                    uid=$(id -u sona)
                    file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                    {
                      echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                      echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                      echo "rm -f $file"
                      printf '%s\n' "$1"
                    } > "$file"
                    ${pkgs.coreutils}/bin/chown sona "$file"
                    exec su - sona -c ". $file"
                  '')
                  (pkgs.writeShellScriptBin "sona-test-loudness" ''
                    ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                  '')
                  # What a screen reader finds in a window: where the
                  # keyboard is, and the words in Messages
                  # (checks/window-look.py).
                  (pkgs.writeShellScriptBin "sona-test-look" ''
                    export GI_TYPELIB_PATH=${pkgs.at-spi2-core}/lib/girepository-1.0:${pkgs.glib.out}/lib/girepository-1.0:${pkgs.gobject-introspection}/lib/girepository-1.0
                    exec ${pkgs.python3.withPackages (ps: [ ps.pyatspi ps.pygobject3 ])}/bin/python3 ${./checks/window-look.py} "$@"
                  '')
                  # The programs as they were before (see above).
                  (pkgs.writeShellScriptBin "sona-test-studio-before" ''exec ${studioBefore}/bin/sona-studio "$@"'')
                  (pkgs.writeShellScriptBin "sona-test-cables-before" ''exec ${cablesBefore}/bin/virtual-cables "$@"'')
                  (pkgs.writeShellScriptBin "sona-test-manager-before" ''exec ${managerBefore}/bin/sona "$@"'')
                  # A stand-in for "nix", for Sona Manager's window only: it
                  # is what T (try a program) runs. Sona Manager looks in
                  # the system's own folder of programs first, so the
                  # stand-in has to be there. It is itself only for a
                  # program started with SONA_TEST_NIX_LOG set (the test's
                  # Sona Manager): there it answers a search with two
                  # made-up programs, says they exist, and refuses to fetch
                  # or start anything, writing down each thing it was
                  # asked. For everything else in the machine it is the
                  # real nix.
                  (lib.hiPrio (pkgs.writeShellScriptBin "nix" ''
                    real=${config.nix.package}/bin/nix
                    if [ -z "$SONA_TEST_NIX_LOG" ]; then
                      exec "$real" "$@"
                    fi
                    case "$1" in
                      search)
                        echo "nix $*" >> "$SONA_TEST_NIX_LOG"
                        echo '{"legacyPackages.x86_64-linux.keystest-first": {"pname": "keystest-first", "version": "1.0", "description": "A made-up program for the keys test"}, "legacyPackages.x86_64-linux.keystest-second": {"pname": "keystest-second", "version": "2.0", "description": "Another made-up program, tried with T"}}'
                        ;;
                      eval)
                        echo "nix $*" >> "$SONA_TEST_NIX_LOG"
                        case "$*" in
                          *keystest-*.name) printf '%s' keystest ;;
                          *keystest-*.meta.mainProgram) printf '%s' keystest ;;
                          *) exit 1 ;;
                        esac
                        ;;
                      build | shell | run | profile)
                        echo "nix $*" >> "$SONA_TEST_NIX_LOG"
                        echo "error: unable to download: this is the keys test's stand-in for nix" >&2
                        exit 1
                        ;;
                      *)
                        exec "$real" "$@"
                        ;;
                    esac
                  ''))
                  # (For the names of windows only: every key in this test
                  # is typed on the machine's own keyboard.)
                  pkgs.xdotool
                ];
              };
              testScript = builtins.readFile ./checks/studio-keys-test.py;
            };
          # Sona Sound Editor's keys, typed on the keyboard of a virtual
          # machine nobody sees while Linda runs, each one checked to arrive
          # and to be said (checks/sound-editor-keys-test.py); then S on Sona
          # Sound Editor as it would be with a list box Linda searches, where
          # it must be lost. Not run by GitHub; by hand, after a change to
          # its keys:
          #     nix build -L .#sona-sound-editor-keys-test
          sona-sound-editor-keys-test =
            let
              # Sona Studio's package as it was before its lists were given
              # the plain role "list" (made for this test only).
              before = self.packages.x86_64-linux.sona-studio.overrideAttrs (old: {
                pname = "${old.pname}-before-letter-keys";
                postPatch = (old.postPatch or "") + ''
                  substituteInPlace sonastudio/a11y.py --replace-fail \
                    "get_accessible().set_role(Atk.Role.LIST)" "get_accessible()"
                '';
              });
              # Five seconds, mono: silence, 440 Hz, silence, 660 Hz, silence.
              testSound = nixpkgs.legacyPackages.x86_64-linux.runCommand "sound-editor-test-sound" { } ''
                ${self.packages.x86_64-linux.sona-studio.passthru.ffmpeg-headless}/bin/ffmpeg -nostdin -loglevel error \
                  -f lavfi -i "aevalsrc='if(between(t,1,2),0.5*sin(2*PI*440*t),if(between(t,3,4),0.5*sin(2*PI*660*t),0))':s=48000:d=5" \
                  -c:a pcm_s16le -f wav $out
              '';
            in
            nixpkgs.lib.nixos.runTest {
              name = "sona-sound-editor-keys-with-linda";
              hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
              node.specialArgs = sonaArgs;
              nodes.machine = { pkgs, ... }: {
                imports = sonaModules {
                  dir = ./.;
                  users = [ "sona" ];
                  modules = [ testMachine ];
                };
                virtualisation.memorySize = 4096;
                virtualisation.cores = 4;
                virtualisation.diskSize = 8192;
                # A sound card that leads nowhere, with a microphone that
                # hears nothing (Control+R records from it).
                virtualisation.qemu.options = [
                  "-audiodev none,id=nowhere"
                  "-device intel-hda"
                  "-device hda-duplex,audiodev=nowhere"
                ];
                environment.etc."sona-sound-editor-test/test.wav".source = testSound;
                environment.systemPackages = [
                  (pkgs.writeShellScriptBin "sona-test-as" ''
                    uid=$(id -u sona)
                    file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                    {
                      echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                      echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                      echo "rm -f $file"
                      printf '%s\n' "$1"
                    } > "$file"
                    ${pkgs.coreutils}/bin/chown sona "$file"
                    exec su - sona -c ". $file"
                  '')
                  (pkgs.writeShellScriptBin "sona-test-look" ''
                    export GI_TYPELIB_PATH=${pkgs.at-spi2-core}/lib/girepository-1.0:${pkgs.glib.out}/lib/girepository-1.0:${pkgs.gobject-introspection}/lib/girepository-1.0
                    exec ${pkgs.python3.withPackages (ps: [ ps.pyatspi ps.pygobject3 ])}/bin/python3 ${./checks/window-look.py} "$@"
                  '')
                  (pkgs.writeShellScriptBin "sona-test-sound-editor-before" ''exec ${before}/bin/sona-sound-editor "$@"'')
                  # (For the names of windows only: every key in this test
                  # is typed on the machine's own keyboard.)
                  pkgs.xdotool
                ];
              };
              testScript = builtins.readFile ./checks/sound-editor-keys-test.py;
            };
          # Sona Telegram by keyboard while Linda runs, in a virtual machine
          # nobody sees (checks/telegram-keys-test.py): that its keys arrive,
          # and what Linda says of the chats, the messages, the menus, new
          # messages, calls and a second account. Telegram is a stand-in
          # inside the machine. Not run by GitHub; by hand, after a change to
          # its window or a new Linda:
          #     nix build -L .#sona-telegram-keys-test
          sona-telegram-keys-test =
            let
              telegram = self.lib.teamPrograms.sona-telegram;
            in
            nixpkgs.lib.nixos.runTest {
              name = "sona-telegram-keys-with-linda";
              hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
              node.specialArgs = sonaArgs;
              nodes.machine = { pkgs, ... }: {
                imports = sonaModules {
                  dir = ./.;
                  users = [ "sona" ];
                  modules = [ testMachine ];
                };
                virtualisation.memorySize = 4096;
                virtualisation.cores = 4;
                virtualisation.diskSize = 8192;
                # A sound card that leads nowhere.
                virtualisation.qemu.options = [
                  "-audiodev none,id=nowhere"
                  "-device intel-hda"
                  "-device hda-duplex,audiodev=nowhere"
                ];
                environment.etc."sona-telegram-tests".source = "${telegram.src}/tests";
                environment.systemPackages = [
                  telegram
                  (pkgs.writeShellScriptBin "sona-test-as" ''
                    uid=$(id -u sona)
                    file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                    {
                      echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                      echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                      echo "rm -f $file"
                      printf '%s\n' "$1"
                    } > "$file"
                    ${pkgs.coreutils}/bin/chown sona "$file"
                    exec su - sona -c ". $file"
                  '')
                ];
              };
              testScript = builtins.readFile ./checks/telegram-keys-test.py;
            };
          # Sona MUD's keys, typed on the keyboard of a virtual machine nobody
          # sees while Linda runs (checks/mud-keys-test.py): Control+Left and
          # Right move by word in the command box and Linda reads the word,
          # Alt+arrows read the channel history, and a soundpack's own keys
          # (numpad, F9) work. A made-up game runs inside the machine, so
          # nothing goes to the internet. Not run by GitHub; by hand:
          #     nix build -L .#sona-mud-keys-test
          sona-mud-keys-test = nixpkgs.lib.nixos.runTest {
            name = "sona-mud-keys-with-linda";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "sona" ];
                modules = [ testMachine ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-duplex,audiodev=nowhere"
              ];
              environment.systemPackages = [
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u sona)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown sona "$file"
                  exec su - sona -c ". $file"
                '')
                # The made-up game, and a soundpack that sets keys of its own.
                (pkgs.writeShellScriptBin "sona-test-mud-server" ''
                  exec ${pkgs.python3}/bin/python3 ${./checks/mud-keys-server.py} "$@"
                '')
                (pkgs.runCommand "sona-test-mud-pack" { } ''
                  mkdir -p $out/share/sona-test-mud-pack/worlds/plugins
                  cp ${./checks/mud-keys-pack.xml} $out/share/sona-test-mud-pack/worlds/plugins/keys.xml
                '')
                # (Whether or not the person chose Sona MUD in Sona Manager.)
                self.packages.x86_64-linux.sona-mud
                pkgs.xdotool
              ];
            };
            testScript = builtins.readFile ./checks/mud-keys-test.py;
          };
          # Sona Assist's own login service with SSH switched off
          # (assist-login.nix, checks/assist-login-test.py):
          #     nix build -L .#sona-assist-login-test
          sona-assist-login-test = nixpkgs.lib.nixos.runTest {
            name = "sona-assist-login-with-ssh-off";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            nodes.machine = { pkgs, ... }: {
              imports = [ ./assist-login.nix ];
              services.openssh.enable = false;
              sona.assistLogin.sshOff = true;
              environment.systemPackages = [ pkgs.openssh ];
            };
            testScript = builtins.readFile ./checks/assist-login-test.py;
          };
          # Sona Assist's help desk (assist/desk, set up by the real
          # assist/server-setup on a made-up help server), with the public
          # client key: one connection, one help line; nothing shown to
          # helpers from a line with nothing behind it; limits on how many
          # one address may ask; and a real request from start to end
          # (checks/assist-desk-test.py):
          #     nix build -L .#sona-assist-desk-test
          sona-assist-desk-test = nixpkgs.lib.nixos.runTest {
            name = "sona-assist-help-desk";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            nodes.desk = { pkgs, ... }: {
              services.openssh.enable = true;
              # As on Debian and Ubuntu, which server-setup expects.
              services.openssh.extraConfig = "Include /etc/ssh/sshd_config.d/*.conf";
              systemd.tmpfiles.rules = [ "d /etc/ssh/sshd_config.d 0755 root root -" ];
              environment.etc."sona-assist-src".source = ./assist;
              environment.systemPackages = [ pkgs.python3 pkgs.openssh pkgs.iproute2 ];
              networking.firewall.enable = false;
            };
            nodes.client = { pkgs, ... }: {
              # For the account sshd needs; the person's own login service
              # is started by the test, as sona-assist starts it.
              services.openssh.enable = true;
              environment.etc."sona-assist-client-key".source = ./assist/client_key;
              # paramiko: to hold help lines with a channel that runs
              # nothing, which sshd's own UnusedConnectionTimeout lets be.
              environment.systemPackages = [
                (pkgs.python3.withPackages (ps: [ ps.paramiko ]))
                pkgs.openssh
                pkgs.iproute2
              ];
              networking.firewall.enable = false;
            };
            nodes.helper = { pkgs, ... }: {
              environment.systemPackages = [ pkgs.openssh ];
              networking.firewall.enable = false;
            };
            testScript = builtins.readFile ./checks/assist-desk-test.py;
          };
          # Disk Space's Drives, the part that runs as root (sona drive-check,
          # drive-repair, drive-format), on a USB stick and a second drive in
          # a virtual machine nobody sees (checks/drives-vm-test.py).
          #     nix build -L .#sona-drives-vm-test
          sona-drives-vm-test = nixpkgs.lib.nixos.runTest {
            name = "sona-drives";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            nodes.machine = { pkgs, ... }: {
              boot.supportedFilesystems = { ntfs = true; exfat = true; };
              environment.systemPackages = [ pkgs.python3 pkgs.dosfstools pkgs.exfatprogs
                pkgs.ntfs3g pkgs.util-linux ];
              environment.etc."sona-tools".source = ./sona-tools;
              virtualisation.emptyDiskImages = [ 256 ];
              # A USB stick, removable as a real one is; the test makes its file.
              virtualisation.qemu.options = [
                "-device qemu-xhci,id=xhci"
                "-drive if=none,id=stick,format=raw,file=stick.img"
                "-device usb-storage,bus=xhci.0,drive=stick,removable=on"
              ];
            };
            testScript = builtins.readFile ./checks/drives-vm-test.py;
          };
          # Disk Space's Drives for drives inside the computer, the part that
          # runs as root (sona drive-use, drive-stop, drive-look, drive-erase),
          # on eight virtual drives in a machine set up like a Sona (Linux 7,
          # NTFS, exFAT, Btrfs; checks/inside-drives-vm-test.py). Nothing is
          # built in it: nixos-rebuild is a stand-in that switches, for real,
          # to the system built here for the drives Sona Manager wrote
          # (checks/inside-drives/N, through sona-extra.nix), or fails.
          #     nix build -L .#sona-inside-drives-test
          sona-inside-drives-test = nixpkgs.lib.nixos.runTest {
            name = "sona-inside-drives";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            nodes.machine = { pkgs, lib, ... }: let
              standin = pkgs.writeShellScriptBin "nixos-rebuild" ''
                # SONA-STANDIN: checks/inside-drives/switch.py says what it does.
                exec ${pkgs.python3}/bin/python3 ${./checks/inside-drives/switch.py} "$@"
              '';
              step = n: ./checks/inside-drives + "/${toString n}";
            in {
              # sona-extra.nix also sets Sona's own options (Sona Kids).
              options.sona = lib.mkOption { type = lib.types.anything; default = { }; };
              config = {
                # As on a Sona (sona.nix: held on 7.3 for now).
                boot.kernelPackages = pkgs.linuxPackages_7_3;
                boot.supportedFilesystems = { ntfs = true; exfat = true; btrfs = true; };
                environment.systemPackages = [ pkgs.python3 standin ];
                environment.etc."sona-tools".source = ./sona-tools;
                environment.etc."sona-test/expected".source = ./checks/inside-drives;
                users.users.sona = { isNormalUser = true; uid = 1000; };
                system.switch.enable = true;
                # No real nixos-rebuild, only the stand-in.
                system.disableInstallerTools = true;
                virtualisation.emptyDiskImages = [ 512 512 512 512 512 512 256 256 ];
                virtualisation.memorySize = 2048;
                # One system for each step: the drives Sona Manager must have
                # written by then.
                specialisation = lib.listToAttrs (map (n: lib.nameValuePair "drives${toString n}" {
                  configuration = { config, lib, pkgs, ... }: let
                    extra = import ./sona-extra.nix { dir = step n; };
                    # A test machine's own mounts (qemu-vm.nix) replace every
                    # other fileSystems at a higher priority, which a real
                    # Sona has not: so what sona-extra.nix itself gives
                    # fileSystems is given again at that priority.
                    drives = lib.concatMap (c: lib.optional (c ? fileSystems) c.fileSystems)
                      (extra { inherit config lib pkgs; }).config.contents;
                  in {
                    imports = [ extra ];
                    fileSystems = lib.mkMerge (map lib.mkVMOverride drives);
                    environment.etc."sona-test/sona-hardware.json".source =
                      step n + "/sona-hardware.json";
                  };
                }) (lib.range 0 5));
              };
            };
            testScript = builtins.readFile ./checks/inside-drives-vm-test.py;
          };
          # Sona Kids, in a virtual machine nobody sees (checks/kids-test.py):
          # it must boot straight into the locked kids launcher, show the
          # tiles, have no way to a terminal, browser or the normal menu,
          # open one app and come back to the grid, and start the screen
          # reader (and really speak) when a parent turns it on.
          #     nix build -L .#sona-kids-vm-test
          sona-kids-vm-test = nixpkgs.lib.nixos.runTest {
            name = "sona-kids-starts-locked";
            hostPkgs = nixpkgs.legacyPackages.x86_64-linux;
            node.specialArgs = sonaArgs;
            nodes.machine = { pkgs, ... }: {
              imports = sonaModules {
                dir = ./.;
                users = [ "kid" "parent" ];
                modules = [ kidsTestPerson ];
              };
              virtualisation.memorySize = 4096;
              virtualisation.cores = 4;
              virtualisation.diskSize = 8192;
              virtualisation.qemu.options = [
                "-audiodev none,id=nowhere"
                "-device intel-hda"
                "-device hda-output,audiodev=nowhere"
              ];
              environment.systemPackages = [
                # Run a command as the child, inside their kids session.
                (pkgs.writeShellScriptBin "sona-test-as" ''
                  uid=$(id -u kid)
                  file=$(${pkgs.coreutils}/bin/mktemp /tmp/sona-test-as.XXXXXX)
                  {
                    echo "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$uid"
                    echo "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus"
                    echo "rm -f $file"
                    printf '%s\n' "$1"
                  } > "$file"
                  ${pkgs.coreutils}/bin/chown kid "$file"
                  exec su - kid -c ". $file"
                '')
                (pkgs.writeShellScriptBin "sona-test-loudness" ''
                  ${pkgs.sox}/bin/sox "$1" -n stat 2>&1 | ${pkgs.gawk}/bin/awk '/RMS +amplitude/ { print $3 }'
                '')
              ];
            };
            testScript = builtins.readFile ./checks/kids-test.py;
          };
          teamtalk = pkgs.callPackage ./teamtalk.nix { };
          team-software = pkgs.linkFarm "sona-team-software"
            (import ./team-software/packages.nix {
              pkgs = import nixpkgs { system = "x86_64-linux"; config.allowUnfree = true; };
            });
          rsgames = pkgs.callPackage ./rsgames.nix { };
          elten = pkgs.callPackage ./elten.nix { };
          tuxtype-accessible = pkgs.callPackage ./tuxtype-accessible.nix { };
          brailleblaster = pkgs.callPackage ./brailleblaster.nix { };
          google-voice = pkgs.callPackage ./google-voice.nix { };
          sona-magnifier = pkgs.callPackage "${sonaApps.sona-magnifier}/package.nix" { };
          sona-virtual-machines = pkgs.callPackage "${sonaApps.sona-virtual-machines}/package.nix" { };
          # CodeRabbit's command line (not free software, like Claude Code).
          coderabbit = (import nixpkgs { system = "x86_64-linux"; config.allowUnfree = true; }).callPackage "${sonaApps.coderabbit}/package.nix" { };
          barnard = pkgs.callPackage ./barnard.nix { src = sonaApps.sona-chat; };
          sona-chat-engine = pkgs.callPackage ./sona-chat-engine.nix { src = sonaApps.sona-chat; };
          sona-barnard = pkgs.callPackage ./barnard-window.nix {
            sona-chat-engine = pkgs.callPackage ./sona-chat-engine.nix { src = sonaApps.sona-chat; };
            src = sonaApps.barnard-window;
          };
          fenrir = pkgs.callPackage ./fenrir.nix { };
          sona-dictate = pkgs.callPackage ./dictate.nix { };
          sona-reader = pkgs.callPackage ./reader.nix { };
          sona-assist = pkgs.callPackage ./assist.nix { };
          # Claude Code as Sona builds it (claude-code.json, in sona.nix), and
          # Codex and Antigravity (program-versions.json).
          claude-code = pkgs.claude-code;
          codex = pkgs.callPackage ./codex.nix { };
          codex-acp = pkgs.callPackage ./codex-acp.nix { };
          antigravity-cli = pkgs.antigravity-cli;
          # Sona's web browser (program-versions.json, in sona.nix).
          brave = pkgs.brave;
          virtual-cables = pkgs.callPackage "${sonaApps.virtual-cables}/package.nix" { };
          xp-theme = pkgs.callPackage ./xp-theme.nix { };
          postroom = pkgs.callPackage ./postroom.nix { src = postroom; };
          sona-bt-pair = pkgs.callPackage ./bt-pair.nix { src = sona-bt-pair; };
          station = pkgs.sona-station;
          sonobus = pkgs.sona-sonobus;
          # Windows plugins for Sona Studio (optional; sona-studio/windows-plugins.nix).
          sona-studio-windows-plugins = pkgs.sona-studio-windows-plugins;
          # More effects for Sona Studio, as packs (optional; sona-studio/effect-packs.nix).
          sona-studio-effects-lsp = pkgs.sona-studio-effects-lsp;
          sona-studio-effects-calf = pkgs.sona-studio-effects-calf;
          sona-studio-effects-x42 = pkgs.sona-studio-effects-x42;
          sona-studio-effects-airwindows = pkgs.sona-studio-effects-airwindows;
          sona-studio-effects-chow = pkgs.sona-studio-effects-chow;
          sona-studio-effects-zam = pkgs.sona-studio-effects-zam;
          sona-studio-effects-guitar = pkgs.sona-studio-effects-guitar;
          # More instruments for Sona Studio, as packs (optional; sona-studio/instrument-packs.nix).
          sona-studio-instruments-obxd-tal = pkgs.sona-studio-instruments-obxd-tal;
          sona-studio-instruments-string-machine = pkgs.sona-studio-instruments-string-machine;
          sona-studio-instruments-helm = pkgs.sona-studio-instruments-helm;
          sona-studio-instruments-jc303 = pkgs.sona-studio-instruments-jc303;
          sona-studio-instruments-synthv1 = pkgs.sona-studio-instruments-synthv1;
          sona-studio-instruments-gm-fluidr3 = pkgs.sona-studio-instruments-gm-fluidr3;
          sona-studio-instruments-gm-musescore = pkgs.sona-studio-instruments-gm-musescore;
          sona-media-center = pkgs.callPackage "${sonaApps.sona-media-center}/package.nix" { };
          audiovault-desktop = pkgs.callPackage "${sonaApps.audiovault-desktop}/package.nix" { };
          open-world =
            (pkgs.callPackage ./open-world.nix { }).overrideAttrs (old: {
              # Universal Access is checked before Games in sona-menu. Keep
              # Open World in Games by removing its accessibility category.
              postFixup = (old.postFixup or "") + ''
                sed -i 's/^Categories=.*/Categories=Game;Simulation;GTK;/' \
                  $out/share/applications/open-world.desktop
              '';
            });
          space-battles = pkgs.callPackage "${space-battles}/sona/package.nix" { };
          talking-maps = pkgs.callPackage "${sonaApps.talking-maps}/package.nix" { };
          # Sona's own parts that GitHub builds, signs and puts in the store
          # of ready-built parts, one link to each. ready-built.nix says
          # what the store is for; sona.nix and sona-tools.nix say which
          # parts (sona.readyBuilt).
          sona-ready-built = pkgs.linkFarm "sona-ready-built"
            (lib.imap0 (i: p: { name = "${toString i}-${lib.getName p}"; path = p; })
              system.config.sona.readyBuilt);
          sona-jukebox = pkgs.callPackage "${sonaApps.sona-jukebox}/package.nix" { };
          sona-kids = pkgs.callPackage ./sona-kids.nix { };
          # Sona Studio, the music program (sona-studio/README.md).
          sona-studio = pkgs.callPackage "${sonaApps.sona-studio}/package.nix" { };
          steam-audio = pkgs.callPackage ./steam-audio.nix { };
          sona-mud = pkgs.callPackage "${sonaApps.sona-mud}/package.nix" { steam-audio = self.packages.x86_64-linux.steam-audio; };
          storyshelf = (pkgs.callPackage ./carol.nix { inherit sonaApps; }).storyshelf;
          purple-desserts = (pkgs.callPackage ./carol.nix { inherit sonaApps; }).purple-desserts;
          # Linda and OpenEVV, so GitHub can check new versions build.
          # (As Sona installs it: linda-package.nix.)
          linda = (import ./linda-package.nix { inherit linda; }).package;
          openevv-speechd = pkgs.callPackage ./openevv-speechd.nix { src = linda.inputs.openevv; };
        };

      # Quick checks of Sona itself. "nix flake check" runs them. Run them
      # on every pull request before it is merged (GitHub no longer does),
      # so a mistake a computer can find is found before it is sent to
      # every Sona computer. They build no system and no install
      # disc, and take a few minutes.
      checks.x86_64-linux =
        let
          pkgs = nixpkgs.legacyPackages.x86_64-linux;
          # Programs that come with Sona and can be removed
          # (sona-programs.nix). A computer whose person removed nothing
          # has every one of them, and one that removed them all (the made-up
          # /etc/nixos in checks/removed-all) has none, except Purple
          # Desserts while a Sona Kids account uses it.
          removableNames = [ "sona-media-center" "sona-teamtalk-bot" "talking-maps"
            "sona-jukebox" "open-world" "sona-clock-sounds" "sona-bt-pair"
            "storyshelf" "purple-desserts" "tuxtype" ];
          namesIn = config: map (p: lib.getName p) config.environment.systemPackages;
          made = dir: extra: (sonaSystem {
            inherit dir;
            users = [ "sona" ];
            modules = [ testPerson extra {
              fileSystems."/" = { device = "/dev/disk/by-label/root"; fsType = "ext4"; };
              boot.loader.grub.enable = false;
            } ];
          }).config;
          everything = namesIn (made ./. { });
          noneLeft = namesIn (made ./checks/removed-all { });
          kidsLeft = namesIn (made ./checks/removed-all { sona.kids.users = [ "sona" ]; });
          minimalLeft = namesIn (made ./. {
            sona.programChoice = { base = "minimal"; removed = [ ]; added = [ ]; };
          });
          rawRemovedLeft = namesIn (made ./. {
            sona.programChoice = { base = "full"; removed = [ "linda" "audiovault-desktop" ]; added = [ ]; };
          });
          popularChanged = namesIn (made ./. {
            sona.programChoice = {
              base = "full";
              removed = [ "teamtalk5" "sona-teamtalk-bot" ];
              added = [ "sona-arcade" ];
            };
          });
          popularReinstalled = namesIn (made ./. {
            sona.programChoice = {
              base = "minimal";
              removed = [ ];
              added = [ "teamtalk" "sona-teamtalk-bot" "sona-arcade" "orca-bridge" ];
            };
          });
          vmApps = base: added: removed: made ./. {
            sona.programChoice = { inherit base added removed; };
          };
          vmAppsFull = vmApps "full" [ ] [ ];
          vmAppsOn = vmApps "minimal" [ "accessible-waydroid" "vmctl" ] [ ];
          vmAppsRemoved = vmApps "minimal" [ "accessible-waydroid" "vmctl" ] [ "waydroid" "vmctl" ];
          vmAppsOff = cfg:
            !cfg.virtualisation.waydroid.enable && !cfg.virtualisation.libvirtd.enable
            && !lib.any (n: builtins.elem n (namesIn cfg)) [ "accessible-waydroid" "vmctl" ];
          # Sona Virtual Machines (sona.nix): offered, never installed by
          # itself. Installed, it brings the helper that hands USB devices
          # to a machine, and no system libvirt (its machines run in the
          # person's own libvirt session). Removed, both are gone again.
          vmsOn = vmApps "minimal" [ "sona-virtual-machines" ] [ ];
          vmsRemoved = vmApps "full" [ "sona-virtual-machines" ] [ "sona-virtual-machines" ];
          vmsOff = cfg: !cfg.virtualisation.spiceUSBRedirection.enable
            && !(cfg.security.wrappers ? spice-client-glib-usb-acl-helper)
            && !builtins.elem "sona-virtual-machines" (namesIn cfg);
          removableChecked =
            assert lib.assertMsg (lib.all (n: builtins.elem n everything) removableNames)
              "A computer that removed nothing is missing one of: ${toString removableNames}";
            assert lib.assertMsg (!lib.any (n: builtins.elem n noneLeft) removableNames)
              "A computer that removed everything still has one of: ${toString removableNames}";
            assert lib.assertMsg (builtins.elem "purple-desserts" kidsLeft
                && !builtins.elem "talking-maps" kidsLeft)
              "Sona Kids does not keep Purple Desserts, or keeps too much";
            assert lib.assertMsg (builtins.elem "brave" minimalLeft
                && builtins.elem "sona-dictate" minimalLeft
                && builtins.elem "linda" minimalLeft)
              "Minimal Sona is missing brave, sona-dictate or linda";
            assert lib.assertMsg (!builtins.elem "thunderbird" minimalLeft
                && !builtins.elem "orca" minimalLeft
                && !builtins.elem "sona-media-center" minimalLeft)
              "Minimal Sona still includes full-only programs";
            assert lib.assertMsg (!builtins.elem "linda" rawRemovedLeft
                && !builtins.elem "audiovault-desktop" rawRemovedLeft)
              "Removing raw or core packages left one in systemPackages";
            assert lib.assertMsg (builtins.elem "teamtalk" everything
                && !builtins.elem "sona-arcade" everything
                && builtins.elem "sona-arcade" popularChanged
                && builtins.elem "sona-media-center" popularChanged
                && !builtins.elem "sona-teamtalk-bot" popularChanged
                && !builtins.elem "teamtalk" popularChanged
                && lib.all (n: builtins.elem n popularReinstalled)
                  [ "teamtalk" "sona-arcade" "sona-teamtalk-bot" "orca" "orca-bridge" ]
                && !builtins.elem "sona-media-center" popularReinstalled)
              "Popular Software does not add or remove TeamTalk and optional apps independently";
            assert lib.assertMsg (vmAppsOff vmAppsFull && vmAppsOff vmAppsRemoved
                && vmAppsOn.virtualisation.waydroid.enable
                && vmAppsOn.virtualisation.libvirtd.enable == true
                && vmAppsOn.virtualisation.libvirtd.qemu.swtpm.enable
                && vmAppsOn.users.groups.libvirtd.members == [ "sona" ]
                && !(vmAppsFull.users.groups ? libvirtd && vmAppsFull.users.groups.libvirtd.members != [ ])
                && vmAppsOn.systemd.services ? vmctl-forwards
                && vmAppsOn.systemd.timers ? vmctl-snapshots
                && lib.all (n: builtins.elem n (namesIn vmAppsOn)) [ "accessible-waydroid" "vmctl" ])
              "Installing or removing the optional Android and virtual machine apps did not switch their services";
            assert lib.assertMsg (vmsOff vmAppsFull && vmsOff vmsRemoved
                && builtins.elem "sona-virtual-machines" (namesIn vmsOn)
                && vmsOn.virtualisation.spiceUSBRedirection.enable
                && vmsOn.security.wrappers ? spice-client-glib-usb-acl-helper
                && !vmsOn.virtualisation.libvirtd.enable)
              "Sona Virtual Machines is installed without being chosen, its USB helper does not come and go with it, or it turns on the system libvirt";
            "removable programs: full and minimal defaults, popular add and remove, and raw removal work";
          # The desktops chosen in Sona Manager (desktops.nix): each is
          # built in only when chosen, and the login starts the right one.
          desk = c: made ./. { sona.desktopChoice = c; };
          deskNone = desk { };
          deskSona = desk { desktops = [ "sona" ]; };
          deskMate = desk { desktops = [ "mate" ]; };
          deskKde = desk { desktops = [ "kde" ]; };
          deskI3 = desk { desktops = [ "i3" ]; };
          deskLindeck = desk { desktops = [ "lindeck" ]; };
          lindeckEtc = deskLindeck.environment.etc;
          deskKidsCfg = made ./. { sona.desktopChoice = { desktops = [ "kde" ]; start = "kde"; }; sona.kids.users = [ "sona" ]; };
          # A whole Sona Kids computer (sona.kids.enable): the display server
          # must keep Control+Alt+Backspace and the text-console keys off. Xorg
          # reads only the last ServerFlags section, so there must be one.
          kidsWhole = made ./. { sona.kids.enable = true; sona.kids.users = [ "sona" ]; };
          kidsFlags = lib.filter (l: l != "") (lib.splitString "\n" kidsWhole.services.xserver.config);
          kidsFlagSections = lib.length (lib.filter (l: lib.hasInfix "Section \"ServerFlags\"" l) kidsFlags);
          desktopsChecked =
            assert lib.assertMsg (deskNone.sona.desktops.installed == [ "sona" "mate" ]
                && deskNone.services.xserver.desktopManager.mate.enable
                && !deskNone.services.desktopManager.plasma6.enable
                && deskNone.services.displayManager.defaultSession == "sona")
              "A computer with no desktop choice no longer has the Sona desktop and MATE";
            assert lib.assertMsg (!deskSona.services.xserver.desktopManager.mate.enable
                && builtins.elem "caja-with-extensions" (namesIn deskSona)
                && builtins.elem "marco" (namesIn deskSona)
                && builtins.elem "sxhkd" (namesIn deskSona)
                && !builtins.elem "mate-session-manager" (namesIn deskSona)
                && !builtins.elem "mate-panel-with-applets" (namesIn deskSona))
              "The Sona desktop alone still has MATE's session, or lost Caja, Marco or its keys";
            assert lib.assertMsg (deskMate.services.xserver.desktopManager.mate.enable
                && !builtins.elem "sxhkd" (namesIn deskMate))
              "MATE alone is missing MATE, or still has the Sona desktop's window manager";
            assert lib.assertMsg (deskKde.services.desktopManager.plasma6.enable
                && deskKde.services.linda-keyd.enable
                && deskKde.services.displayManager.defaultSession == "plasma"
                && !builtins.elem "caja-with-extensions" (namesIn deskKde)
                && !builtins.elem "marco" (namesIn deskKde)
                && builtins.elem "linda" (namesIn deskKde))
              "KDE alone does not start KDE with Linda's key service, or still has MATE";
            assert lib.assertMsg (builtins.elem "i3" (namesIn deskI3)
                && builtins.elem "i38" (namesIn deskI3)
                && builtins.elem "caja-with-extensions" (namesIn deskI3)
                && !deskI3.services.xserver.desktopManager.mate.enable
                && !builtins.elem "sxhkd" (namesIn deskI3)
                && deskI3.services.displayManager.defaultSession == "sona")
              "i3 alone is missing i3, I38 or the MATE programs, or has the others' sessions";
            assert lib.assertMsg (builtins.elem "lindeck-classic" (namesIn deskLindeck)
                && !builtins.elem "lindeck-classic" (namesIn deskNone)
                && !deskLindeck.services.xserver.desktopManager.mate.enable
                && !builtins.elem "sxhkd" (namesIn deskLindeck)
                && deskLindeck.services.displayManager.defaultSession == "sona"
                && lib.hasInfix "LinDeck;" lindeckEtc."xdg/autostart/linda.desktop".text
                && lib.hasInfix "OnlyShowIn=LinDeck;" lindeckEtc."xdg/autostart/sona-lindeck-password.desktop".text
                && !(deskNone.environment.etc ? "xdg/autostart/sona-lindeck-password.desktop"))
              "LinDeck Classic alone is missing, comes without being chosen, has the others' sessions, or has no screen reader or password window";
            assert lib.assertMsg (builtins.elem "sona" deskKidsCfg.sona.desktops.installed
                && deskKidsCfg.services.displayManager.defaultSession == "sona")
              "Sona Kids accounts lost the Sona desktop when KDE was chosen";
            assert lib.assertMsg (kidsFlagSections == 1
                && lib.hasInfix "\"DontZap\" \"on\"" kidsWhole.services.xserver.config
                && lib.hasInfix "\"DontVTSwitch\" \"on\"" kidsWhole.services.xserver.config)
              "A Sona Kids computer lets Control+Alt+Backspace or the console keys out of the kids session";
            "desktops: each chosen desktop is built in alone, and the right one starts";
          # Speech Dispatcher must keep its libao sound output (sona.nix,
          # LESSONS.md section 2). Its own PipeWire output, even as
          # "pipewire,libao", never notices that there is no PipeWire to
          # talk to: Fenrir's and the login screen's Speech Dispatcher went
          # silent with it, and the person's own went silent for good after
          # PipeWire restarted. Measured December 22, 2026.
          # The shell chosen in Sona Manager's Accounts tab (sona user-shell,
          # sona-users.json "shell"): Bash for that person, Zsh as before for
          # everyone else, also over one written in configuration.nix.
          shellBash = made ./checks/shell-choice { };
          shellBashOver = made ./checks/shell-choice { users.users.sona.shell = pkgs.fish; };
          shellChecked =
            assert lib.assertMsg (lib.getName shellBash.users.users.sona.shell == "bash-interactive"
                && lib.getName shellBashOver.users.users.sona.shell == "bash-interactive"
                && lib.getName (made ./. { }).users.users.sona.shell == "zsh")
              "The terminal shell chosen in Sona Manager (sona-users.json) is not the login shell";
            "accounts: the terminal shell chosen in Sona Manager is the login shell";
          speechdLines = lib.splitString "\n" (made ./. { }).services.speechd.config;
          speechdChecked =
            assert lib.assertMsg (!lib.any (l: builtins.match "[[:space:]]*AudioOutputMethod.*pipewire.*" l != null) speechdLines)
              "Speech Dispatcher's settings choose its PipeWire sound output, which goes silent without PipeWire and after PipeWire restarts";
            "speech-dispatcher: keeps libao, not its PipeWire output";
          refreshChecked =
            let refresh = self.lib.refresh; in
            assert lib.assertMsg (refresh.unproven == [ ])
              "The daily version refresh does not know what proves these work: ${lib.concatStringsSep "; " refresh.unproven}";
            assert lib.assertMsg
              (lib.all (x: lib.all lib.isDerivation (x.packages ++ x.tests)) (lib.attrValues refresh.proofs))
              "refresh.nix names a proof that can't be built";
            assert lib.assertMsg (refresh.lostFingerprints == [ ])
              "The daily version refresh could not find a new version's fingerprint for these (lostFingerprints in refresh.nix): ${lib.concatStringsSep ", " refresh.lostFingerprints}";
            "the daily version refresh: every program has its proof, and its fingerprint can be found";
          # What a computer accepts of a list of app versions (app-pins.nix),
          # on a made-up Sona (checks/app-pins-check.nix).
          appPinsChecked =
            let wrong = import ./checks/app-pins-check.nix { inherit lib; }; in
            assert lib.assertMsg (wrong == [ ])
              "app-pins.nix reads a list of app versions wrongly: ${lib.concatStringsSep "; " wrong}";
            "app versions: only what this Sona knows, whole, harmless and newer";
        in
        {
          # Every Python program parses and uses no name that isn't there,
          # the shell scripts pass shellcheck, the JSON files are valid,
          # and no merge markers are left in a file (checks/programs.sh).
          programs = pkgs.runCommand "sona-programs-check"
            { nativeBuildInputs = [ pkgs.python3 pkgs.python3Packages.pyflakes pkgs.shellcheck pkgs.git pkgs.procps ]; }
            ''
              bash ${./checks/programs.sh} ${sonaTestRoot}
              # Programs that come with Sona and can be removed and put back
              # (sona-programs.nix): Sona Manager's side, against a made-up
              # /etc/nixos, and the Talking Clock without its sound packs
              # (checks/removable-programs-test.py). The systems themselves
              # were checked when this was evaluated (removableChecked).
              echo "${removableChecked}"
              echo "${desktopsChecked}"
              echo "${speechdChecked}"
              echo "${shellChecked}"
              # Choosing the terminal shell, NixOS and Arch, with no real
              # account touched (checks/user-shell-test.py).
              python3 ${./checks/user-shell-test.py} ${sonaTestRoot}
              python3 ${./checks/removable-programs-test.py} ${sonaTestRoot}
              # The Contributed program check (CONTRIBUTING.txt) on made-up
              # pull requests, with stand-ins for nix and GitHub
              # (checks/contributed-program-test.py).
              python3 ${./checks/contributed-program-test.py} ${sonaTestRoot}
              # Reset this computer: who can be reset, what Keep my files
              # puts back and keeps, and the part done at the next start
              # (checks/reset-test.py).
              python3 ${./checks/reset-test.py} ${sonaTestRoot}
              # The graphical first-start setup's root part: when the text
              # setup takes over, the door, the answers applied once, and no
              # password anywhere (checks/first-start-door-test.py).
              python3 ${./checks/first-start-door-test.py} ${sonaTestRoot}
              # Weekly or daily updates: which computers move to weekly, the
              # newer Sona kept, sona track, and the update check against the
              # right branch (checks/update-track-test.py).
              python3 ${./checks/update-track-test.py} ${sonaTestRoot}
              # The weekly release's promotion of main to stable, against a
              # made-up repository (checks/promote-stable-test.sh).
              bash ${./checks/promote-stable-test.sh} ${sonaTestRoot}
              # Apps update every day on their own, apart from the core: what a
              # computer accepts of the list, is it open, which apps move,
              # sona update apps, revert, the choice, cleaning, Arch
              # (checks/app-updates-test.py), and the daily publishing of
              # main's app versions (checks/publish-app-pins-test.sh).
              echo "${appPinsChecked}"
              python3 ${./checks/app-updates-test.py} ${sonaTestRoot} \
                ${builtins.toFile "app-versions.json" (made ./. { }).environment.etc."sona/app-versions.json".text}
              bash ${./checks/publish-app-pins-test.sh} ${sonaTestRoot}
              # Updates wait for the internet, and do without a store of
              # ready-built parts that is down (checks/updates-connection-test.py).
              python3 ${./checks/updates-connection-test.py} ${sonaTestRoot}
              # The daily version refresh (tools/refresh-programs.py,
              # refresh.nix): no program is left out, each moves in the
              # right place, one that fails holds back no other, and what
              # goes on GitHub (tools/publish-refresh.sh).
              echo "${refreshChecked}"
              python3 ${./checks/refresh-programs-test.py} ${sonaTestRoot}
              bash ${./checks/publish-refresh-test.sh} ${sonaTestRoot}
              # What may go into Sona's store of ready-built parts
              # (checks/ready-built-test.py).
              python3 ${./checks/ready-built-test.py} ${sonaTestRoot}
              # The Codex Window and the GPT Window with the real Codex:
              # checks.x86_64-linux.codex-window, below.
              echo "With the real Codex: ${self.checks.x86_64-linux.codex-window}"
              # Sona Voice Chat: Barnard onto Sona's Mumble server, with
              # Sona's starting settings (checks/voice-chat-test.sh).
              bash ${./checks/voice-chat-test.sh} ${sonaTestRoot}
              python3 ${./checks/desktops-manager-test.py} ${sonaTestRoot}
              python3 ${./checks/manager-backends-test.py} ${sonaTestRoot}
              # All Software's categories: where known packages go, libraries
              # left out but found by a search, Sona's picks first, Control+J
              # (checks/software-categories-test.py).
              python3 ${./checks/software-categories-test.py} ${sonaTestRoot}
              # How notifications are turned into the words that are
              # spoken and listed (checks/notify-test.py).
              python3 ${./checks/notify-test.py} ${sonaTestRoot}
              # How the system tray names and reads the programs in it and
              # their menus (checks/tray-test.py).
              python3 ${./checks/tray-test.py} ${sonaTestRoot}
              # Turning Bluetooth on: a hung bluetoothctl, airplane mode and
              # blocked radios each end in a plain answer
              # (checks/bluetooth-power-test.py).
              python3 ${./checks/bluetooth-power-test.py} ${sonaTestRoot}
              # Leaving Sona Kids: the parent's password is typed only after
              # su asks for it, however slow su is, against stand-ins for su
              # (checks/kids-password-test.py).
              python3 ${./checks/kids-password-test.py} ${sonaTestRoot}
              # Choosing a child's Sona Kids tiles in Sona Manager: sona-kids
              # reads and saves the child's own list, and root runs it as the
              # child, never as itself (checks/kids-tiles-test.py; the window
              # is in the manager-window check).
              python3 ${./checks/kids-tiles-test.py} ${sonaTestRoot}
              # Sona's Orca extension, with stand-ins for Orca: what is
              # said, what is kept quiet, and its socket
              # (checks/orca-extension-test.py).
              python3 ${./checks/orca-extension-test.py} ${sonaTestRoot}
              # Changing the Sona Main Menu: renamed, moved, hidden and new
              # entries, own groups and order, Add to Desktop and Restore,
              # in a scratch folder (checks/menu-edit-test.py).
              python3 ${./checks/menu-edit-test.py} ${sonaTestRoot}
              # The Sona desktop's keyboard shortcuts as files: Sona's and the
              # person's own, changed, switched off, put back, and what the
              # keys program is given (checks/keys-test.py).
              python3 ${./checks/keys-test.py} ${sonaTestRoot}
              # Places in the Sona Main Menu, from a scratch home folder
              # (checks/places-test.py).
              python3 ${./checks/places-test.py} ${sonaTestRoot}
              # Google Drive with your own Google key, in Sona Manager's
              # Cloud Storage, against a stand-in rclone
              # (checks/cloud-key-test.py).
              python3 ${./checks/cloud-key-test.py} ${sonaTestRoot}
              # Changing a cloud account, and the folder it starts in
              # (checks/cloud-edit-test.py).
              python3 ${./checks/cloud-edit-test.py} ${sonaTestRoot}
              # After an update, "log out and back in" only when the desktop
              # really changed, not when only its store path moved
              # (checks/logout-advice-test.py).
              python3 ${./checks/logout-advice-test.py} ${sonaTestRoot}
              # The Sona desktop's look is shared with GNOME's settings, but a
              # person's own GNOME theme, icons or font are never overwritten
              # (checks/shared-settings-test.py).
              python3 ${./checks/shared-settings-test.py} ${sonaTestRoot}
              # The Main Menu's search finds Sona Manager's categories by
              # everyday words, only in the search
              # (checks/menu-settings-search-test.py).
              python3 ${./checks/menu-settings-search-test.py} ${sonaTestRoot}

              # A whole look in one choice (Display, Look): only looks whose
              # themes are installed, set together, light or dark told to
              # programs without writing over a GNOME choice
              # (checks/whole-look-test.py).
              python3 ${./checks/whole-look-test.py} ${sonaTestRoot}
              # Night light: off leaves the screens alone; in its hours the
              # connected screens are warmer, and their own colors come back
              # after (checks/night-light-test.py).
              python3 ${./checks/night-light-test.py} ${sonaTestRoot}
              # The accent color: GNOME's setting and Sona's lines in the
              # GTK 3 style file, the person's own lines kept
              # (checks/accent-color-test.py).
              python3 ${./checks/accent-color-test.py} ${sonaTestRoot}
              # Turning automatic login off or on, when the old hidden
              # sona.consoleLogin setting has to be taken out
              # (checks/autologin-off-test.py).
              python3 ${./checks/autologin-off-test.py} ${sonaTestRoot}
              # Dictation: writing down while the person talks, cut only in
              # pauses, and the graphics card used only when it has shown
              # it works (checks/dictate-test.py).
              python3 ${./checks/dictate-test.py} ${sonaTestRoot}
              # Linda's Pocket TTS voice (pockettts-linda.nix): the real
              # driver and helper against a stand-in pocket-tts, with the
              # add-on's own test (checks/pockettts-addon-test.py).
              ${pkgs.python3.withPackages (p: [ p.numpy ])}/bin/python3 ${./checks/pockettts-addon-test.py} \
                ${pkgs.callPackage ./pockettts-linda.nix { }}/share/linda/addons/pocketTTS \
                ${(pkgs.callPackage ./pockettts-linda.nix { }).src}
              # Sona Media Center's Audio Vault part, against a stand-in
              # for the website (checks/audiovault-test.py).
              python3 ${./checks/audiovault-test.py} ${sonaTestRoot}
              # Films and Videos: choosing the description track
              # (checks/video-test.py; the part with real files needs
              # ffmpeg and skips itself here).
              python3 ${./checks/video-test.py} ${sonaTestRoot}
              # LibriVox, World Radio and the Internet Archive, against
              # stand-ins for the three services (checks/free-sources-test.py).
              python3 ${./checks/free-sources-test.py} ${sonaTestRoot}
              # Recording the radio, timed recordings and podcasts that
              # download by themselves, against stand-ins
              # (checks/recording-test.py; the part with real recordings
              # needs ffmpeg and skips itself here).
              python3 ${./checks/recording-test.py} ${sonaTestRoot}
              # Spotify, against stand-ins for go-librespot and for Spotify's
              # Web API (checks/spotify-test.py).
              python3 ${./checks/spotify-test.py} ${sonaTestRoot}
              # SiriusXM with your own subscription, and the go-between mpv
              # plays it through, against a stand-in for SiriusXM's web
              # player gateway (checks/siriusxm-test.py; the part that plays
              # a locked stream right through needs ffmpeg and skips itself
              # here).
              python3 ${./checks/siriusxm-test.py} ${sonaTestRoot}
              # Bandcamp purchases in FLAC, against a stand-in for
              # bandcamp.com and for the web browser (checks/bandcamp-test.py).
              python3 ${./checks/bandcamp-test.py} ${sonaTestRoot}
              # Sona Studio's loops and songs: paste, delete, undo, saving,
              # and every loop in every key (checks/studio-test.py; the
              # part with the sound engine is the "studio" check).
              python3 ${./checks/studio-test.py} --model ${sonaTestRoot}
              # Sona Studio's word modes, producer, classical and jazz: measures,
              # dynamics, tempo words, chord symbols (checks/studio-words-test.py).
              python3 ${./checks/studio-words-test.py} ${sonaTestRoot}
              # Sona Studio's time signatures: bars and beats in 2/4 to 12/8 and
              # across changes of time, the click, song and MIDI files, bars
              # inserted and pasted across a change (checks/studio-meter-test.py).
              python3 ${./checks/studio-meter-test.py} ${sonaTestRoot}
              # Sona Studio's tempo changes, markers, quantize and humanize: the
              # tempo maths both ways through changes at once and gradual ones,
              # the song and MIDI files, bars moved, the words of each mode
              # (checks/studio-tempo-test.py).
              python3 ${./checks/studio-tempo-test.py} ${sonaTestRoot}
              # Sona Studio's packs of more effects: named the same everywhere,
              # installed or not, how one is installed, the plain names of
              # their effects (checks/studio-effects-test.py; the part with
              # the sound engine is the "studio-effects" check).
              python3 ${./checks/studio-effects-test.py} --model ${sonaTestRoot}
              # Sona Studio's packs of more instruments and the sound sets of
              # Real instruments, and every collection of sampled instruments
              # to download: named the same everywhere, licences, checks
              # (checks/studio-instruments-test.py; the part with the sound
              # engine is the "studio-instruments" check).
              python3 ${./checks/studio-instruments-test.py} --model ${sonaTestRoot}
              # Sona Studio's genre starter kits: every genre's band and patterns,
              # written in every key, inside each instrument's range, in whole
              # bars of the genre's time (checks/studio-genres-test.py).
              python3 ${./checks/studio-genres-test.py} ${sonaTestRoot}
              # Sona Studio's played grooves (the Groove MIDI Dataset): a tiny
              # made-up dataset got through the download job from a local web
              # server, the index, phrases cut at bar lines, every hit as the
              # drummer played it, the drum kits' keys, the words, pasting and
              # the credits (checks/studio-played-grooves-test.py; the part
              # with the sound engine is in the "studio" check).
              python3 ${./checks/studio-played-grooves-test.py} ${sonaTestRoot}
              # Sona Studio's timing check of the loop library and its micro
              # edits: the shipped table, corrections applied, ticks and bars,
              # beats and ticks, moving, slipping and trimming clips by the
              # nudge amount (checks/studio-timing-test.py; the analysis and
              # the engine are in the "studio" check).
              python3 ${./checks/studio-timing-test.py} ${sonaTestRoot}
              # Sona Studio's mixing: automation (points, curves, words, recording
              # in touch, latch and write), buses, sends, outputs and sidechains,
              # export choices, autosave and backups, renaming and moving tracks,
              # the song file and undo (checks/studio-mix-test.py; the part with
              # the sound engine is in the "studio" check).
              python3 ${./checks/studio-mix-test.py} ${sonaTestRoot}
              # Sona Studio's mixing console: the Mixer's lines in every word mode,
              # channel strips (phase, width, input trim) with undo, the pan
              # law, channel strip presets, the song file, the meters in words
              # (checks/studio-mixer-test.py; the part with the sound engine is
              # in the "studio" check).
              python3 ${./checks/studio-mixer-test.py} ${sonaTestRoot}
              # Sona Studio's previews with the song: settings, what is said,
              # a bar line or a beat to begin on, the level from the song, the
              # key (checks/studio-preview-test.py; the part with the sound
              # engine is in the "studio" check).
              python3 ${./checks/studio-preview-test.py} ${sonaTestRoot}
              # The MIDI tools: the hi-hat roll's timing, velocities and pan
              # points, generators in the key and scale and the same for the
              # same take, transformations that undo each other, variations,
              # the scale, and controllers, pitch bend and program changes in
              # parts, the song file and MIDI files (checks/studio-miditools-test.py;
              # the part with the sound engine is in the "studio" check).
              python3 ${./checks/studio-miditools-test.py} ${sonaTestRoot}
              # Sona Studio's one list of commands: the menu bar, Find a
              # command, the key list and the guide made from it agree, every
              # key once, every command does something; View is kept
              # (checks/studio-menus-test.py).
              python3 ${./checks/studio-menus-test.py} ${sonaTestRoot}
              # Sona Studio's things for power users: the person's own keys
              # and the keys none can have, macros, the undo history, how
              # much is said, scripts (run apart, one undo, errors change
              # nothing), a Mackie Control desk with a made-up host, endless
              # knobs, MPE on a track (checks/studio-power-test.py; the part
              # with the sound engine is in the "studio" check).
              python3 ${./checks/studio-power-test.py} ${sonaTestRoot}
              # Sona Studio's recording on several tracks at once: arming,
              # inputs and channels, monitoring, punch, pre-roll, takes from
              # loop recording, comps, notes merged or replaced, undo, the song
              # file (checks/studio-recording-test.py; the part with the sound
              # engine is in the "studio" check).
              python3 ${./checks/studio-recording-test.py} ${sonaTestRoot}
              # Sona Studio's audio editing: trimming to the playhead, nudging
              # by 10 ms, a sample or a grid step, fade shapes, crossfades,
              # backwards and forwards again, pitch, phase, mono, stretching,
              # strip silence, peaks, sound files brought in, bounce, freeze,
              # the song file and undo (checks/studio-audioedit-test.py; the
              # part with the sound engine is in the "studio" check).
              python3 ${./checks/studio-audioedit-test.py} ${sonaTestRoot}
              # Sona Sound Editor, the second program in Sona Studio's package:
              # its commands, keys, key list, guide and menu entry, times in
              # words, recording into the sound (checks/sound-editor-test.py;
              # the part with ffmpeg and the engine is in the "studio" check).
              python3 ${./checks/sound-editor-test.py} ${sonaTestRoot}
              # Sona Studio's Touch pads: the drum pads of a kit and of an
              # instrument, keys and pads, how loud by where a pad is struck,
              # the notes pad in the song's scale, the XY pad's effects and
              # words, the Touch effects added as one thing to undo, an XY
              # move written as automation (checks/studio-touch-test.py; the
              # part with the sound engine is in the "studio" check).
              python3 ${./checks/studio-touch-test.py} ${sonaTestRoot}
              # Sona Studio's song packages, DAWproject export/import, and sound
              # from videos (checks/studio-sharing-test.py; the engine part is
              # in the "studio" check).
              python3 ${./checks/studio-sharing-test.py} ${sonaTestRoot}
              # Sona Studio's sampler, drum sampler, slicer, sound to notes and
              # My instruments: SFZ with spaces, settings and undo, pad names,
              # slices, hit classification, saving and adopting (checks/studio-sampler-test.py;
              # aubio and sfizz in the engine are in the "studio" check).
              python3 ${./checks/studio-sampler-test.py} ${sonaTestRoot}
              # Sona Studio's chord track: parsing chords and progressions,
              # naming in all four word sets, adding/changing/deleting, key
              # chords, guessing from notes, fitting tracks that follow the
              # chords, hearing and making a track, bar edits, generators,
              # song file and undo (checks/studio-chords-test.py; the part
              # with the sound engine is in the "studio" check).
              python3 ${./checks/studio-chords-test.py} ${sonaTestRoot}
              # The Claude Code Window, the Codex Window and the Antigravity
              # Window: what Codex and Antigravity say, against a stand-in
              # Codex app server and a stand-in agy (ACP), turned into what is
              # shown, said and asked (checks/agent-windows-test.py).
              python3 ${./checks/agent-windows-test.py} ${sonaTestRoot}
              # The Gemini Window, the GPT Window and the Grok Window, and
              # their part for the Agent Client Protocol (sonaagent/acp.py):
              # what Gemini CLI, codex-acp and OpenCode say, against stand-ins
              # (checks/acp-standin.py) and a stand-in for xAI's API, turned
              # into what is shown, said and asked; and Gemini CLI is never
              # asked to load a conversation, which loses it
              # (checks/acp-windows-test.py).
              python3 ${./checks/acp-windows-test.py} ${sonaTestRoot}
              # Headless Intel and AMD graphics: enables one virtual DRM display
              # when no real monitor is plugged in, leaves real monitors alone
              # (checks/headless-display-test.py).
              python3 ${./checks/headless-display-test.py} ${sonaTestRoot}
              # The April 1st sounds: on that day only, each sound effect is
              # a moo; Event sounds off still means silence
              # (checks/april-test.py).
              python3 ${./checks/april-test.py} ${sonaTestRoot}
              # Sona's Christmas greeting: December 25 only, once a year, in
              # the screen reader's voice (checks/christmas-test.py).
              python3 ${./checks/christmas-test.py} ${sonaTestRoot}
              # Sounds shown on screen for deaf and hard of hearing people:
              # captions for Sona's sounds and the visual bell, off unless
              # switched on (checks/sounds-you-can-see-test.py).
              python3 ${./checks/sounds-you-can-see-test.py} ${sonaTestRoot}
              # The Talking Clock's recorded voices and chimes from Steve's
              # Talking Clock's packs: his ten methods, adding packs from zips,
              # and what is played at the chimes, Control+Alt+K and alarms
              # (checks/clock-voice-test.py).
              python3 ${./checks/clock-voice-test.py} ${sonaTestRoot}
              # Play an Address: only web addresses (checks/play-address-test.py).
              python3 ${./checks/play-address-test.py} ${sonaTestRoot}
              # Sona Media Center's Show Queue and Crossfade: saving and
              # loading a running order (M3U8), the day's play log, and when
              # and how two songs overlap (checks/show-queue-test.py).
              python3 ${./checks/show-queue-test.py} ${sonaTestRoot}
              # Maker Tuning (sona-tune): made-up computers, made-up maker
              # lists and driver files written for the test; pins, Dolby's
              # speaker curve, the equalizer made from it, safe downloading
              # and unpacking (checks/maker-tuning-test.py).
              python3 ${./checks/maker-tuning-test.py} ${sonaTestRoot}
              # Apple Music search against a stand-in for Apple's search,
              # and Convert Music (checks/apple-convert-test.py; the part
              # that converts real files needs ffmpeg and skips itself here).
              python3 ${./checks/apple-convert-test.py} ${sonaTestRoot}
              # "Install Sona" on the live disc joining Wi-Fi first, against a
              # stand-in nmcli: no card, Wi-Fi off, a wrong password, a
              # network without internet (checks/installer-wifi-test.py).
              python3 ${./checks/installer-wifi-test.py} ${sonaTestRoot}
              # "Install Sona" on the live disc choosing speech speed first
              # (10% to 100% in 10% steps, Linda then as fast as the sample,
              # carried over to the installed system) and 70% live disc volume
              # (checks/installer-speech-rate-test.py).
              python3 ${./checks/installer-speech-rate-test.py} ${sonaTestRoot}
              # Speech engines in your own modules folder reach Speech Dispatcher
              # (checks/speechd-own-modules-test.py).
              python3 ${./checks/speechd-own-modules-test.py} ${sonaTestRoot}
              # Sona Bluetooth Pairing (Carol Weeks's sona-bt-pair): its
              # pairing helper against a made-up Bluetooth service on a
              # private message bus: it registers, says the code aloud, asks,
              # refuses on no and trusts on yes (checks/bt-pair-test.py).
              PATH=${pkgs.dbus}/bin:$PATH \
              GI_TYPELIB_PATH=${lib.makeSearchPath "lib/girepository-1.0" (map (p: p.out) (with pkgs; [ gtk3 glib gdk-pixbuf pango harfbuzz at-spi2-core gobject-introspection ]))} \
                ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3 ${./checks/bt-pair-test.py} ${sonaTestRoot} \
                ${pkgs.callPackage ./bt-pair.nix { src = sona-bt-pair; }}
              # A part of the Sona desktop that keeps stopping is said aloud,
              # through notifications, the screen reader or speech-dispatcher
              # (checks/session-tell-test.py).
              GI_TYPELIB_PATH=${lib.makeSearchPath "lib/girepository-1.0" (map (p: p.out) (with pkgs; [ glib gobject-introspection ]))} \
                ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3 ${./checks/session-tell-test.py} ${sonaTestRoot}
              # Apple Music played in Apple's own web player, driven through
              # Firefox's remote control, against a stand-in Firefox
              # (checks/apple-web-test.py; needs Python's websockets), and
              # its smooth endings in Node (checks/apple-mix-test.js).
              PATH=${pkgs.nodejs}/bin:$PATH ${pkgs.python3.withPackages (ps: [ ps.websockets ])}/bin/python3 ${./checks/apple-web-test.py} ${sonaTestRoot}
              # The online Sona Manual built from README.txt: every section gets
              # its own accessible HTML page, indexed on manual/index.html, with
              # no lost words and no broken internal links (checks/manual-test.py).
              python3 ${./checks/manual-test.py} ${sonaTestRoot}
              # Zsh default shell and screen-reader-friendly tab completion in
              # both Zsh and Bash (checks/shell-completion-test.py).
              PATH=${pkgs.zsh}/bin:${pkgs.bashInteractive}/bin:$PATH \
                python3 ${./checks/shell-completion-test.py} ${sonaTestRoot}
              # Talking text-console repair menu (checks/repair-menu-test.py).
              python3 ${./checks/repair-menu-test.py} ${sonaTestRoot}
              # The start of i3 with I38: I38's settings at the first log in, without
              # the Orca entry I38's setup writes (checks/i3-session-test.py).
              python3 ${./checks/i3-session-test.py} ${sonaTestRoot}
              # Sound helpers in Sona Manager (checks/sound-helpers-test.py).
              python3 ${./checks/sound-helpers-test.py} ${sonaTestRoot}
              # Microphone effects in a private PipeWire with made-up
              # microphones: the effects microphone made, made the default,
              # following the chosen microphone, and given back; each
              # effect measured on test sounds (checks/mic-effects-test.py).
              PATH=${lib.makeBinPath [ pkgs.pipewire pkgs.wireplumber pkgs.pulseaudio pkgs.dbus ]}:$PATH \
              SONA_LADSPA_PATH=${pkgs.rnnoise-plugin.ladspa}/lib/ladspa:${pkgs.ladspaPlugins}/lib/ladspa:${pkgs.rubberband}/lib/ladspa \
                python3 ${./checks/mic-effects-test.py} ${sonaTestRoot}
              # Speakers and headphones in another setting of the sound card, a
              # stuck headphone socket, and following unplugged headphones
              # (checks/sound-outputs-test.py; stand-in pactl and amixer).
              python3 ${./checks/sound-outputs-test.py} ${sonaTestRoot}
              # 'What changed' tracker and plain-language Sona Manager search
              # (checks/whats-changed-search-test.py).
              python3 ${./checks/whats-changed-search-test.py} ${sonaTestRoot}
              # Sona MUD: real Steam Audio HRTF 3D binaural rendering, Telnet
              # with MCCP2/GMCP/ECHO, MUSHclient XML + Lua 5.1 soundpacks, and
              # saved world presets (checks/sona-mud-test.py).
              SONA_MUD_AUDIO_LIB=${self.packages.x86_64-linux.sona-mud}/lib/libsonamudaudio.so \
              PYTHONPATH=${self.packages.x86_64-linux.sona-mud}/lib/sona-mud \
                ${self.packages.x86_64-linux.sona-mud.passthru.python}/bin/python3 \
                ${./checks/sona-mud-test.py}
              touch $out
            '';
          # Sona Studio with its real sound engine and Surge XT, and no sound
          # card: songs made by pasting loops are rendered and each loop must
          # start on its bar to the millisecond; every sound must be heard
          # and not too loud; hearing a loop, playing, looping and stopping;
          # the loop library made from a tiny made-up dataset, and recorded
          # loops stretched to the song's tempo on the beat and moved to its
          # key (checks/studio-test.py). Builds the engine, so it is not part of
          # the quick checks GitHub runs on every pull request.
          # Sounds, settings and effects are tried on more than Surge XT: the
          # General MIDI Synth (instruments chosen with a MIDI program), the
          # AVL drum kits, Dexed (its own programs and a VST3 preset file),
          # sfizz (sampled instruments, from made-up SFZ files; 7zz unpacks a
          # made-up 7z download) and the MDA effects are here for this test
          # only. The C compiler builds two made-up
          # plugins, one that crashes and one that never answers when it is
          # looked at, which the engine must skip and name (and whose scan
          # process must not be left running), four that crash while a
          # song plays, when loaded or when given a state, and one that
          # never comes back while it plays: each must be named, and the
          # song must play on without it. VST2: a made-up instrument built
          # here with FST (programs, a setting), one that crashes while it
          # plays and one that crashes when it is looked at, and the real
          # VST2 plugins of ZynAddSubFX and master_me.
          # Then Odin 2 (and its own sounds, made into presets), Vitalium,
          # ZynAddSubFX's programs, DrumGizmo with a made-up recorded kit, and
          # Geonkick with its kits and kicks.
          studio =
            let
              studio = self.packages.x86_64-linux.sona-studio;
              morePlugins = lib.concatStringsSep ":" [ pkgs.x42-gmsynth pkgs.x42-avldrums pkgs.mda_lv2 pkgs.dexed pkgs.sfizz-ui ];
              # Real VST2 plugins (lib/vst), also there as LV2 or VST3.
              vst2Plugins = lib.concatStringsSep ":" [ pkgs.zynaddsubfx pkgs.master_me ];
              # The instruments added on December 10, 2026, as Sona Studio has them.
              newInstruments = lib.concatStringsSep ":" [
                studio.passthru.odin2-vst3 studio.passthru.vitalium studio.passthru.zynaddsubfx-lv2 pkgs.drumgizmo
                studio.passthru.geonkick-lv2
              ];
            in
            pkgs.runCommand "sona-studio-check"
              { nativeBuildInputs = [ pkgs.python3 studio.passthru.ffmpeg-headless studio.passthru.aubio pkgs.stdenv.cc pkgs._7zz ]; } ''
              export HOME=$TMPDIR
              python3 ${./checks/studio-test.py} ${studio} ${studio.passthru.surge-xt} --plugins ${morePlugins} \
                --vst2 ${vst2Plugins} --fst ${studio.passthru.fst} --instruments ${newInstruments}
              # Genre starter kits played by the engine: new songs of ten
              # genres rendered, not silent, not clipping, every track heard.
              python3 ${./checks/studio-genres-test.py} --engine ${studio} ${studio.passthru.surge-xt} \
                --plugins ${morePlugins}
              # Played grooves played by the engine: a drummer's off-grid hits,
              # on Sona Studio's own kit and an AVL kit at two tempos, each
              # within a millisecond of where it was played.
              python3 ${./checks/studio-played-grooves-test.py} --engine ${studio} --plugins ${morePlugins}
              # The timing check: the analysis sorts made-up loops of known
              # tempo and start as they are; corrected loops land on the click
              # at three tempos, and a slipped clip begins at the sample
              # expected (checks/studio-timing-test.py).
              ${pkgs.python3.withPackages (ps: [ ps.numpy ])}/bin/python3 ${./checks/studio-timing-test.py} --analysis ${sonaTestRoot}
              python3 ${./checks/studio-timing-test.py} --engine ${sonaTestRoot} ${studio}
              # Mixing with the engine: automation heard changing over time, a
              # send heard on its bus, a sidechain ducking a track, every kind of
              # sound file read back, a loudness target reached.
              python3 ${./checks/studio-mix-test.py} --engine ${studio} ${studio.passthru.surge-xt}
              # The mixing console with the engine: meters within half a decibel
              # while playing, overs, true peak, loudness, the mono check; the
              # equalizer, compressor, limiter, gate and width as set; a copy
              # with its phase inverted cancels; the pan laws; every own effect
              # plays; plugin delay compensation to the sample.
              python3 ${./checks/studio-mixer-test.py} --engine ${studio}
              # Previews with the song, played in real time and captured: on the
              # song's beat at two tempos, across tempo changes, round marked
              # bars and when changing loops; the level next to the song; a loop
              # heard with the song stopped as before; the key's pitch and noise
              # (checks/studio-preview-test.py).
              python3 ${./checks/studio-preview-test.py} --engine ${sonaTestRoot} ${studio}
              # Recording with the engine's made-up inputs: two tracks at once
              # land together, channels of an interface, a punch changes only
              # its bars, loop recording makes takes of the right length on the
              # beats, a comp plays the right takes with crossfades, monitoring
              # goes through the track (checks/studio-recording-test.py).
              python3 ${./checks/studio-recording-test.py} --engine ${sonaTestRoot} ${studio} ${studio.passthru.surge-xt}
              # The MIDI tools played: a roll's hits and its pan sweep from the
              # left into the centre, an arpeggio's timing to a millisecond, a
              # part's controller heard (checks/studio-miditools-test.py).
              python3 ${./checks/studio-miditools-test.py} --engine ${studio}
              # Audio editing heard: backwards sample for sample, phase and
              # mono, an octave up, twice as long, fade shapes, a crossfade
              # with no gap or bump, the scan, strip silence, a frozen track
              # that sounds as before (checks/studio-audioedit-test.py).
              python3 ${./checks/studio-audioedit-test.py} --engine ${sonaTestRoot} ${studio}
              # Sona Sound Editor heard: delete closes the gap sample for sample,
              # undo is exact, cut, paste, mix paste, every effect doing what it
              # says, noise reduced in a sound with known noise and the tone
              # kept, strip silence, saving back in each kind, the engine
              # playing it as it is and finding its silences
              # (checks/sound-editor-test.py).
              python3 ${./checks/sound-editor-test.py} --engine ${sonaTestRoot} ${studio}
              # The Touch effects of the XY pad: at rest the sound is left alone
              # sample for sample; the filter, the gate, the echo and the beat
              # repeat heard doing what they say; an XY move written as
              # automation heard (checks/studio-touch-test.py).
              python3 ${./checks/studio-touch-test.py} --engine ${studio} ${studio.passthru.surge-xt}
              # Song packages, DAWproject round-trip, and video audio rendered
              # through the engine (checks/studio-sharing-test.py).
              python3 ${./checks/studio-sharing-test.py} --engine ${sonaTestRoot} ${studio}
              # Sampler, drum sampler, slicer and sound to notes with real ffmpeg,
              # aubio, sfizz and the engine: root pitch, melody and drum notes,
              # slicing, and sfizz rendering paths with spaces (checks/studio-sampler-test.py).
              python3 ${./checks/studio-sampler-test.py} --engine ${sonaTestRoot} ${studio} --sfizz ${pkgs.sfizz-ui}
              # The chord track played: a track following the chords sounds
              # different from as-written, the heard chord pad plays live but
              # not in an export, and Make a track is heard in an export
              # (checks/studio-chords-test.py).
              python3 ${./checks/studio-chords-test.py} --engine ${studio}
              touch $out
            '';
          # Sona Studio's packs of more effects (sona-studio/effect-packs.nix),
          # with the real sound engine and no sound card: each pack's size,
          # its plugins found, every effect of every pack played on a drum
          # loop without a crash, one a pack plainly changing the sound with
          # its settings named, and installing one played out
          # (checks/studio-effects-test.py). Builds the engine and the
          # packs, so it is not part of the quick checks.
          #     nix build -L .#checks.x86_64-linux.studio-effects
          studio-effects =
            let
              studio = self.packages.x86_64-linux.sona-studio;
              ids = [ "lsp" "calf" "x42" "airwindows" "chow" "zam" "guitar" ];
              packArgs = lib.concatMapStringsSep " " (id:
                let p = self.packages.x86_64-linux."sona-studio-effects-${id}"; in
                "${id}=${p}=${pkgs.closureInfo { rootPaths = [ p ]; }}") ids;
            in
            pkgs.runCommand "sona-studio-effects-check"
              { nativeBuildInputs = [ pkgs.python3 ]; } ''
              export HOME=$TMPDIR
              python3 ${./checks/studio-effects-test.py} --engine ${sonaTestRoot} ${studio} ${studio.passthru.surge-xt} ${packArgs}
              touch $out
            '';
          # Sona Studio's packs of more instruments and its sound sets for
          # Real instruments (sona-studio/instrument-packs.nix), with the
          # real sound engine and no sound card: each pack's size, its
          # instruments found, every one (and the first sound of each of its
          # kinds) playing a note, all of them different, their settings
          # named; each sound set playing the Real instruments, not the same
          # as GeneralUser GS; installing one played out
          # (checks/studio-instruments-test.py). Builds the packs.
          #     nix build -L .#checks.x86_64-linux.studio-instruments
          studio-instruments =
            let
              studio = self.packages.x86_64-linux.sona-studio;
              ids = [ "obxd-tal" "string-machine" "helm" "jc303" "synthv1" "gm-fluidr3" "gm-musescore" ];
              packArgs = lib.concatMapStringsSep " " (id:
                let p = self.packages.x86_64-linux."sona-studio-instruments-${id}"; in
                "${id}=${p}=${pkgs.closureInfo { rootPaths = [ p ]; }}") ids;
            in
            pkgs.runCommand "sona-studio-instruments-check"
              { nativeBuildInputs = [ pkgs.python3 ]; } ''
              export HOME=$TMPDIR
              python3 ${./checks/studio-instruments-test.py} --engine ${sonaTestRoot} ${studio} ${studio.passthru.surge-xt} ${pkgs.x42-gmsynth} ${packArgs}
              touch $out
            '';
          # sona-reader (reader.nix) with Linda, Orca and Cthulhu, all of
          # them stand-ins, inside the build sandbox only
          # (checks/reader-test.sh).
          reader =
            let
              standIn = name: pkgs.writeShellScriptBin name ''
                echo $$ > "$XDG_RUNTIME_DIR/standin-${name}.pid"
                trap 'exit 0' TERM
                while :; do sleep 0.2; done
              '';
              withAll = pkgs.callPackage ./reader.nix {
                orca = standIn "orca"; cthulhu = standIn "cthulhu"; };
              noCthulhu = pkgs.callPackage ./reader.nix { orca = standIn "orca"; };
            in
            pkgs.runCommand "sona-reader-check" { nativeBuildInputs = [ pkgs.procps pkgs.bash ]; } ''
              bash ${./checks/reader-test.sh} ${withAll}/bin/sona-reader ${noCthulhu}/bin/sona-reader
              touch $out
            '';
          # Barnard's control link (gui.go in Sona Chat), which the Barnard
          # window drives: two Barnards that need no sound card, on a Mumble
          # server of the check's own on 127.0.0.1 (checks/barnard-test.py).
          barnard = pkgs.runCommand "sona-barnard-check" { nativeBuildInputs = [ pkgs.python3 pkgs.openssl ]; } ''
            export HOME=$TMPDIR/home
            mkdir -p $HOME $TMPDIR/t
            printf "NotifyCommand = '''\n" > $HOME/.barnard.toml
            python3 ${./checks/barnard-test.py} ${pkgs.callPackage ./barnard.nix { src = sonaApps.sona-chat; }}/bin/barnard \
              ${pkgs.murmur}/bin/mumble-server $TMPDIR/t
            touch $out
          '';
          # Sona Chat's window on Sona Chat's engine: the real window on a
          # hidden display, the real engine, a Mumble server and a
          # PulseAudio of the check's own (a tone for the microphone, a null
          # sink for the speakers), and Sona Assist's voice help in a
          # private window beside it (checks/chat-window-test.py).
          chat-window = pkgs.runCommand "sona-chat-window-check" {
            nativeBuildInputs = [ pkgs.python3 pkgs.dbus pkgs.openssl ];
          } ''
            export HOME=$TMPDIR/home
            mkdir -p $HOME $TMPDIR/t
            dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
              python3 ${./checks/chat-window-test.py} \
              ${self.packages.x86_64-linux.sona-barnard}/bin/sona-barnard \
              ${self.packages.x86_64-linux.sona-chat-engine}/bin/sona-chat-engine \
              ${pkgs.murmur}/bin/mumble-server ${pkgs.xorg.xvfb}/bin/Xvfb \
              ${pkgs.pulseaudio}/bin ${pkgs.xdotool}/bin/xdotool ${./assist/sona-assist} $TMPDIR/t
            touch $out
          '';
          # The real Codex, without a network or an account, still
          # understands the Codex Window, the GPT Window and Codex Access
          # (checks/codex-real-test.py), and its voice part still finds the
          # speaker and the microphone (checks/codex-voice-test.py). The
          # daily refresh runs it for every new Codex (refresh.nix), and the
          # check "programs" needs it, for every change to the windows.
          codex-window =
            let
              computer = made ./. {
                sona.programChoice = { base = "full"; removed = [ ]; added = [ "gpt-window" ]; };
              };
              # The commands codex and codex-acp, as that computer has them.
              # (Codex itself was here, not Codex Access with another, older
              # Codex behind it, which was what a person got.)
              commands = pkgs.buildEnv {
                name = "sona-codex-commands";
                paths = lib.filter (p: lib.hasInfix "codex" (lib.getName p)) computer.environment.systemPackages;
                pathsToLink = [ "/bin" ];
              };
            in
            pkgs.runCommand "sona-codex-window-check" {
              nativeBuildInputs = [ pkgs.python3 pkgs.git ];
              # Sona's settings for Codex, as on a computer. (Only the words:
              # none of the programs they name is needed here.)
              settings = builtins.unsafeDiscardStringContext
                computer.environment.etc."codex/config.toml".text;
              passAsFile = [ "settings" ];
            } ''
              export HOME=$PWD/home
              mkdir -p $HOME
              CODEX_TEST_TERMINAL=1 python3 ${./checks/codex-real-test.py} ${./.} \
                ${commands}/bin/codex $settingsPath ${commands}/bin/codex-acp
              python3 ${./checks/codex-voice-test.py} \
                ${self.packages.x86_64-linux.codex} ${pkgs.pipewire}
              touch $out
            '';
          # The talking login screen takes a password typed before LightDM
          # asks for it (checks/login-screen-test.sh): its demo, on a hidden
          # display, with no speech.
          login-screen = pkgs.runCommand "sona-login-screen-check" {
            nativeBuildInputs = [ (pkgs.python3.withPackages (ps: [ ps.pygobject3 ])) pkgs.xvfb pkgs.xdotool pkgs.dbus ];
            GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
              [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
          } ''
            export HOME=$TMPDIR/t/home XDG_RUNTIME_DIR=$TMPDIR/t/run DISPLAY=:87 NO_AT_BRIDGE=1 GDK_BACKEND=x11
            mkdir -p $HOME $XDG_RUNTIME_DIR && chmod 700 $XDG_RUNTIME_DIR
            dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
              bash ${./checks/login-screen-test.sh} ${./sona-tools/sona-login} $TMPDIR/t
            touch $out
          '';
          # The System Tray takes the older X11 tray too (sona-tray): a
          # GtkStatusIcon and a wxPython icon (as Linda's is) are listed, and
          # Enter opens their own menus, on a hidden display with a session
          # bus of its own and no speech (checks/tray-x11-test.py).
          tray-x11 = pkgs.runCommand "sona-tray-x11-check" {
            nativeBuildInputs = [ pkgs.dbus ];
            GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
              [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
            XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.mate.marco}/share/gsettings-schemas/${pkgs.mate.marco.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.mate.mate-desktop}/share/gsettings-schemas/${pkgs.mate.mate-desktop.name}";
          } ''
            mkdir -p $TMPDIR/t
            dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
              ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.xlib ps.wxpython ])}/bin/python3 \
              ${./checks/tray-x11-test.py} ${./sona-tools/sona-tray} ${pkgs.xvfb}/bin/Xvfb \
              ${pkgs.xdotool}/bin/xdotool $TMPDIR/t wx
            # Once more under Marco, the Sona desktop's window manager.
            mkdir -p $TMPDIR/m
            dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
              ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.xlib ])}/bin/python3 \
              ${./checks/tray-x11-test.py} ${./sona-tools/sona-tray} ${pkgs.xvfb}/bin/Xvfb \
              ${pkgs.xdotool}/bin/xdotool $TMPDIR/m wm=${pkgs.mate.marco}/bin/marco
            touch $out
          '';
          # The System Tray's lines about the computer (sona-tray): the
          # network, the volume, the microphone, the battery, Bluetooth and
          # the time, read through the accessibility layer as a screen
          # reader reads them, with Left and Right Arrow and each line's
          # menu, on a hidden display with stand-ins for nmcli, pactl,
          # UPower and BlueZ, and no speech (checks/tray-status-test.py).
          #     nix build -L .#checks.x86_64-linux.tray-status
          tray-status =
            let python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.pyatspi ps.xlib ]);
            in pkgs.runCommand "sona-tray-status-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
                [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out
                  pkgs.gobject-introspection pkgs.at-spi2-core ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.marco}/share/gsettings-schemas/${pkgs.marco.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.mate-desktop}/share/gsettings-schemas/${pkgs.mate-desktop.name}";
            } ''
              mkdir -p $TMPDIR/t
              export HOME=$TMPDIR/t/home
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${python}/bin/python3 ${./checks/tray-status-test.py} ${./sona-tools/sona-tray} \
                ${pkgs.xvfb}/bin/Xvfb ${pkgs.xdotool}/bin/xdotool ${pkgs.dbus}/bin/dbus-daemon \
                ${pkgs.at-spi2-core} $TMPDIR/t wm=${pkgs.marco}/bin/marco
              touch $out
            '';
          # Sona Manager without a terminal: what used to need one, typed with
          # the keyboard on a hidden display and read from where the focus
          # goes and what is said (checks/manager-no-terminal-test.py). Every
          # program that would change something is a stand-in
          # (checks/manager-standin.py). Sona Manager puts the real sudo and
          # systemctl first on its own PATH; in Nix's sandbox there are none
          # to find, and the test stops at once if there are. A private /etc
          # (bubblewrap, inside the sandbox) holds the made-up accounts and
          # says NixOS, as Sona Manager reads both from there.
          #     nix build -L .#checks.x86_64-linux.manager-window
          manager-window =
            let python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
            in pkgs.runCommand "sona-manager-window-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
                [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}";
            } ''
              t=$TMPDIR/t
              mkdir -p $t/standins $t/tree
              sed '1s|.*|#!${python}/bin/python3|' ${./checks/manager-standin.py} > $t/standins/standin
              chmod 755 $t/standins/standin
              for n in sudo sona systemctl sona-session sona-sound sona-tray sona-wifi \
                  fprintd-enroll fprintd-verify fprintd-delete pkexec spd-say linda \
                  sona-reader loginctl terminator tailscale xdg-open lsblk udisksctl \
                  mkfs.ext4 mkfs.btrfs mkfs.exfat mkfs.ntfs; do
                ln -s standin $t/standins/$n
              done
              # An executable copy, as Sona installs it.
              cp -r ${./sona-tools} $t/tree/sona-tools
              chmod -R u+w $t/tree
              chmod 755 $t/tree/sona-tools/sona $t/tree/sona-tools/sona-kids
              # There is no /usr/bin/env in the sandbox.
              sed -i '1s|^#!/usr/bin/env python3$|#!${python}/bin/python3|' \
                $t/tree/sona-tools/sona $t/tree/sona-tools/sona-kids
              mkdir -p $t/etc
              cp -rL /etc/. $t/etc/ || true
              printf 'ID=nixos\nNAME=NixOS\n' > $t/etc/os-release
              export HOME=$t/home
              # At the same time: All Software on an Arch computer without lists of
              # Arch's programs, with an /etc that says Arch, a display and
              # stand-ins of its own (checks/all-software-arch-test.py).
              cp -r $t/etc $t/etc-arch
              printf 'ID=arch\nNAME="Arch Linux"\n' > $t/etc-arch/os-release
              echo 'wheel:x:998:' >> $t/etc-arch/group
              ${pkgs.bubblewrap}/bin/bwrap --dev-bind / / --bind $t/etc-arch /etc -- \
                ${pkgs.dbus}/bin/dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${python}/bin/python3 ${./checks/all-software-arch-test.py} $t/tree \
                ${pkgs.xvfb}/bin/Xvfb ${pkgs.xdotool}/bin/xdotool $t/work-arch > $t/arch.log 2>&1 &
              arch=$!
              # Real programs that only change the test's own home folder.
              export SONA_TEST_EXTRA_PATH=${pkgs.gnupg}/bin
              ${pkgs.bubblewrap}/bin/bwrap --dev-bind / / --bind $t/etc /etc -- \
                ${pkgs.dbus}/bin/dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${python}/bin/python3 ${./checks/manager-no-terminal-test.py} $t/tree \
                ${pkgs.xvfb}/bin/Xvfb ${pkgs.xdotool}/bin/xdotool $t/work $t/standins $t/etc
              wait $arch || { cat $t/arch.log; exit 1; }
              cat $t/arch.log
              touch $out
            '';
          # The Main Menu's "Open on the NVIDIA card" (sona-menu), typed on a
          # hidden display with a made-up program that writes down how it was
          # started, with and without nvidia-offload there
          # (checks/menu-nvidia-test.py).
          #     nix build -L .#checks.x86_64-linux.menu-nvidia
          menu-nvidia =
            let python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
            in pkgs.runCommand "sona-menu-nvidia-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
                [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}";
            } ''
              mkdir -p $TMPDIR/t
              export HOME=$TMPDIR/t/home
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${python}/bin/python3 ${./checks/menu-nvidia-test.py} ${./.} \
                ${pkgs.xvfb}/bin/Xvfb ${pkgs.xdotool}/bin/xdotool $TMPDIR/t
              touch $out
            '';
          # The graphical first-start setup's window (sona-first-start-graphical
          # window --demo), read through the accessibility layer as a screen
          # reader reads it, on a hidden display with an accessibility bus of
          # its own: every page, key and button, the Wi-Fi page, a failed
          # build tried again, and the text setup instead
          # (checks/first-start-window-test.py).
          #     nix build -L .#checks.x86_64-linux.first-start-window
          first-start-window =
            let python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.pyatspi ]);
            in pkgs.runCommand "sona-first-start-window-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
                [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out
                  pkgs.gobject-introspection pkgs.at-spi2-core ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.marco}/share/gsettings-schemas/${pkgs.marco.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.mate-desktop}/share/gsettings-schemas/${pkgs.mate-desktop.name}";
            } ''
              mkdir -p $TMPDIR/t
              export HOME=$TMPDIR/t/home
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${python}/bin/python3 ${./checks/first-start-window-test.py} ${./.} \
                ${pkgs.xvfb}/bin/Xvfb ${pkgs.xdotool}/bin/xdotool ${pkgs.dbus}/bin/dbus-daemon \
                ${pkgs.at-spi2-core} $TMPDIR/t ${pkgs.marco}/bin/marco
              touch $out
            '';
          # Sona Task Manager (Control+Shift+Escape, sona-task-manager): stand-in
          # programs are listed, ended, force closed, seen not responding,
          # and one named like the screen reader is refused, on a hidden
          # display under Marco with a session bus of its own and no speech
          # (checks/task-manager-test.py).
          task-manager = pkgs.runCommand "sona-task-manager-check" {
            nativeBuildInputs = [ pkgs.dbus ];
            GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
              [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
            XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.marco}/share/gsettings-schemas/${pkgs.marco.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.mate-desktop}/share/gsettings-schemas/${pkgs.mate-desktop.name}";
          } ''
            mkdir -p $TMPDIR/t
            dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
              ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ps.xlib ])}/bin/python3 \
              ${./checks/task-manager-test.py} ${./sona-tools/sona-task-manager} ${pkgs.xvfb}/bin/Xvfb \
              ${pkgs.xdotool}/bin/xdotool $TMPDIR/t wm=${pkgs.marco}/bin/marco
            touch $out
          '';
          # Storm Dragon's Clipboard History (Super+V, i38-background.nix)
          # starts what keeps the clipboard and shows its list, under Marco
          # (the list hides when it loses the keyboard), on a hidden display
          # with a session bus of its own, no accessibility bus and
          # no speech (checks/i38-tools-test.py); and Game Controller
          # Battery says there is none, to a stand-in spd-say.
          i38-background =
            let tools = pkgs.callPackage ./i38-background.nix { };
            in pkgs.runCommand "sona-i38-background-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.marco}/share/gsettings-schemas/${pkgs.marco.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.mate-desktop}/share/gsettings-schemas/${pkgs.mate-desktop.name}";
            } ''
              mkdir -p $TMPDIR/t $TMPDIR/c/bin
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${pkgs.python3.withPackages (ps: [ ps.xlib ])}/bin/python3 \
                ${./checks/i38-tools-test.py} ${pkgs.xvfb}/bin/Xvfb $TMPDIR/t \
                wm=${pkgs.marco}/bin/marco ${tools}/bin/i38-clipboard-history="Clipboard History"
              printf '#!%s\necho "$*" >> %s\n' ${pkgs.runtimeShell} $TMPDIR/c/said > $TMPDIR/c/bin/spd-say
              chmod 755 $TMPDIR/c/bin/spd-say
              PATH=$TMPDIR/c/bin:$PATH ${tools}/bin/i38-controller-battery
              grep -q "Battery not found" $TMPDIR/c/said
              for f in ${tools}/etc/xdg/autostart/*.desktop; do
                grep -q '^X-Sona-Autostart-enabled=false$' $f
              done
              touch $out
            '';
          # Storm Dragon's I38 programs that everyone gets (i38-tools.nix):
          # each starts, opens its window and stays open (Password Manager
          # its first question, which has no title), on a hidden display
          # with a session bus of its own, no accessibility bus, no sound
          # server and no speech (checks/i38-tools-test.py). And Reminders'
          # remind starts in the background once, and only with reminders.
          i38-tools =
            let tools = pkgs.callPackage ./i38-tools.nix { };
            in pkgs.runCommand "sona-i38-tools-check" {
              nativeBuildInputs = [ pkgs.dbus ];
              XDG_DATA_DIRS = "${pkgs.adwaita-icon-theme}/share:${pkgs.hicolor-icon-theme}/share:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}:${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}";
            } ''
              mkdir -p $TMPDIR/t
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${pkgs.python3.withPackages (ps: [ ps.xlib ])}/bin/python3 \
                ${./checks/i38-tools-test.py} ${pkgs.xvfb}/bin/Xvfb $TMPDIR/t \
                ${tools}/bin/i38-notes="I38 Notes" \
                ${tools}/bin/i38-passwords="(no title)" \
                ${tools}/bin/i38-reminders="Reminders" \
                ${tools}/bin/i38-ai-assistant="AI Assistant" \
                ${tools}/bin/i38-desktop-shortcut="Create Desktop Shortcut" \
                ${tools}/bin/i38-record-video="I38"
              # What says your reminders: nothing without ~/.reminders; with
              # it, remind waits in the background, and only once.
              export HOME=$TMPDIR/r; mkdir -p $HOME
              ${tools}/bin/i38-reminders-daemon
              echo 'REM Jan 1 2099 AT 9:00 MSG A test reminder' > $HOME/.reminders
              ${tools}/bin/i38-reminders-daemon & first=$!
              sleep 3
              kill -0 $first
              timeout 10 ${tools}/bin/i38-reminders-daemon
              kill $first
              touch $out
            '';
          # Storm Dragon's Read Screen Text (Super+O, i38-ocr.nix) says the
          # words of a window on a hidden display, to a stand-in spd-say,
          # and puts them on the clipboard (checks/i38-ocr-test.py).
          i38-ocr =
            let ocr = pkgs.callPackage ./i38-ocr.nix { };
            in pkgs.runCommand "sona-i38-ocr-check" {
              nativeBuildInputs = [ pkgs.dbus pkgs.xclip ];
              GI_TYPELIB_PATH = lib.concatMapStringsSep ":" (x: "${x}/lib/girepository-1.0")
                [ pkgs.gtk3 pkgs.pango.out pkgs.gdk-pixbuf pkgs.atk pkgs.harfbuzz pkgs.glib.out pkgs.gobject-introspection ];
              FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
            } ''
              mkdir -p $TMPDIR/t
              dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- \
                ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3 \
                ${./checks/i38-ocr-test.py} ${pkgs.xvfb}/bin/Xvfb ${ocr}/bin/i38-ocr $TMPDIR/t
              touch $out
            '';
          # Sona's TeamTalk bot (the teamtalk-bot folder: StreamerBot, run by
          # Media Center's TeamTalk Bot page): every file compiles, nothing
          # copy protected can be downloaded, YouTube through yt-dlp, Media
          # Center's control socket and the settings it writes
          # (checks/teamtalk-bot-test.py). It needs BearWare's TeamTalk SDK,
          # which isn't free software: this fetches it from bearware.dk, as a
          # Sona computer does, and it goes nowhere else.
          teamtalk-bot =
            let
              unfree = import nixpkgs { system = "x86_64-linux"; config.allowUnfree = true; };
              sdk = unfree.callPackage ./teamtalk-sdk.nix { };
              bot = unfree.callPackage "${sonaApps.teamtalk-bot}/package.nix" { teamtalk-sdk = sdk; };
            in
            unfree.runCommand "sona-teamtalk-bot-check" { } ''
              export HOME=$TMPDIR
              export LD_LIBRARY_PATH=${sdk}/lib
              export SONA_LIBMPV=${unfree.mpv-unwrapped}/lib/libmpv.so
              cp -r ${sonaApps.teamtalk-bot} $TMPDIR/teamtalk-bot
              chmod -R u+w $TMPDIR/teamtalk-bot
              ${bot.passthru.python}/bin/python3 -m compileall -q $TMPDIR/teamtalk-bot > /dev/null
              ${bot.passthru.python}/bin/python3 ${./checks/teamtalk-bot-test.py} \
                ${bot}/share/sona-teamtalk-bot ${sonaTestRoot}
              touch $out
            '';
          # DECtalk PC (dectalk-pc.nix, dectalk-pc-module.nix), driven as
          # speech-dispatcher drives it: each of its sixteen releases must
          # load, list its voices in its own language and say a sentence,
          # with real sound streamed to the server as it is made, and a stop
          # must be heard at once (checks/dectalk-pc-test.py). Its ROMs and
          # software aren't free: this fetches them from its repository, as
          # a Sona computer that adds it does, and they go nowhere else.
          # And the download itself must name no Nix store path.
          dectalk-pc =
            let
              unfree = import nixpkgs { system = "x86_64-linux"; config.allowUnfree = true; };
              card = unfree.callPackage ./dectalk-pc.nix { };
            in
            unfree.runCommand "sona-dectalk-pc-check" { nativeBuildInputs = [ unfree.python3 ]; } ''
              export HOME=$TMPDIR XDG_CACHE_HOME=$TMPDIR/cache
              python3 ${./checks/dectalk-pc-test.py} ${card} ${card.src}
              touch $out
            '';
          # The installer's hardware detection, tried on made-up computers:
          # laptops and desktops with one or two graphics chips, old and
          # new NVIDIA cards, virtual machines. What it writes for each
          # must be right, and must be Nix (checks/hardware-test.py).
          hardware =
            let
              # NVIDIA's driver and Broadcom's wl wait while Secure Boot is
              # on, and come back after it (sona-extra.nix).
              locked = self.packages.x86_64-linux.sona-secure-boot-system.computer;
              open = locked.extendModules { modules = [{ sona.secureBoot.enable = lib.mkForce false; }]; };
              drivers = computer: with computer.config; {
                nvidia = lib.elem "nvidia" services.xserver.videoDrivers;
                nouveau = !lib.elem "nouveau" boot.blacklistedKernelModules;
                wl = lib.elem "wl" boot.kernelModules;
                b43 = !lib.elem "b43" boot.blacklistedKernelModules;
              };
            in
            assert drivers locked == { nvidia = false; nouveau = false; wl = false; b43 = true; };
            assert drivers open == { nvidia = true; nouveau = false; wl = true; b43 = false; };
            pkgs.runCommand "sona-hardware-check"
            { nativeBuildInputs = [ pkgs.python3 pkgs.nix pkgs.gnupg pkgs.dpkg ]; }
            ''
              export NIX_STATE_DIR=$TMPDIR/nix-state NIX_STORE_DIR=$TMPDIR/nix-store
              export NIX_LOG_DIR=$TMPDIR/nix-log NIX_CONF_DIR=$TMPDIR/nix-conf HOME=$TMPDIR
              python3 ${./checks/hardware-test.py} ${sonaTestRoot} --nix
              # A computer with Secure Boot on: a whole one can be worked out,
              # and its boot menu, on made-up computers, lists the right
              # versions, fits on small start partitions, leaves other systems
              # alone and bears a power cut (checks/secure-boot-menu-test.py).
              echo "${builtins.unsafeDiscardStringContext self.packages.x86_64-linux.sona-secure-boot-system.drvPath}"
              python3 ${./checks/secure-boot-menu-test.py} ${sonaTestRoot} ${pkgs.grub2_efi}/bin/grub-script-check
              # And how it gets Ubuntu's newest signed kernel.
              python3 ${./checks/secure-boot-refresh-test.py} ${sonaTestRoot}
              touch $out
            '';
          # Working a Sona system out must not download the sources of
          # Linda's eSpeak NG from GitHub (linda-package.nix): an install
          # stopped whenever GitHub could not be reached. This holds only
          # while Linda's flake has the shape that file reads, and while
          # every source of that eSpeak NG is a fetch with a hash that Nix
          # makes at build time.
          linda-sources =
            let
              l = import ./linda-package.nix { inherit linda; };
              atBuildTime = d: lib.isDerivation d && (d.outputHash or "") != "";
              parts = [ l.espeak ] ++ lib.filter (d: d ? src) l.espeak.buildInputs;
            in
            assert lib.assertMsg l.fits
              "Linda's flake no longer has the shape linda-package.nix reads (nix/espeak-ng.nix, or a package that takes espeak and runtimeEnv): Linda is used as its flake gives it, and installing needs GitHub again. Fit linda-package.nix to the new Linda.";
            assert lib.assertMsg (lib.all (d: atBuildTime d.src) parts)
              "A source of Linda's eSpeak NG is fetched while the system is worked out again (linda-package.nix): installing would need GitHub.";
            pkgs.runCommand "sona-linda-sources-check" { } "touch $out";
          # The installer still takes Sona's changes (installer.nix). Each
          # one is fitted to a line of the NixOS installer and stops this
          # build if that line has moved, and the installer that comes out
          # must still be a program Python can read. The change to the pages
          # of Calamares is applied here, but not compiled, which takes some
          # minutes: that is part of making a disc, and the daily refresh
          # does it with each new NixOS. The tests of the disc's own programs
          # are here too, and not in "programs": the disc must not hold back
          # what installed computers get.
          installer =
            let
              disc = self.nixosConfigurations.sona-iso.pkgs;
              bigDisc = self.nixosConfigurations.sona-mega-iso.pkgs;
            in
            pkgs.runCommand "sona-installer-check"
              {
                tests = pkgs.runCommand "sona-installer-tests" { nativeBuildInputs = [ pkgs.python3 pkgs.nix ]; } ''
                  # The window that joins Wi-Fi first, on a hidden display. On
                  # the big disc it can go on without the internet
                  # (checks/installer-wifi-window-test.py).
                  GI_TYPELIB_PATH=${lib.makeSearchPath "lib/girepository-1.0" (map (p: p.out) (with pkgs; [ gtk3 glib gdk-pixbuf pango harfbuzz at-spi2-core gobject-introspection ]))} \
                    ${pkgs.python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3 ${./checks/installer-wifi-window-test.py} ${sonaTestRoot} \
                    ${pkgs.xvfb}/bin/Xvfb $(mktemp -d)
                  # What the installer says aloud: each step, that it still
                  # works when its log stands still, and how it ended. And the
                  # names that can be typed there, read by the real Nix
                  # (checks/installer-speech-test.py).
                  python3 ${./checks/installer-speech-test.py} ${sonaTestRoot}
                  # A new computer starts with the newest Sona and apps, or
                  # with the disc's when they can't be had
                  # (checks/installer-newest-test.py).
                  python3 ${./checks/installer-newest-test.py} ${sonaTestRoot}
                  # What the big disc carries for an installation without the
                  # internet (checks/offline-parts-test.py), and the
                  # installer's own code without its window, which writes the
                  # settings for that (checks/without-window-test.py).
                  python3 ${./checks/offline-parts-test.py} ${sonaTestRoot}
                  python3 ${./checks/without-window-test.py} \
                    ${bigDisc.calamares-nixos-extensions}/lib/calamares/modules/nixos/main.py ${sonaTestRoot}
                  touch $out
                '';
                parts = [
                  disc.calamares-nixos-extensions
                  bigDisc.calamares-nixos-extensions
                  (pkgs.applyPatches { name = "calamares-spoken"; inherit (disc.calamares) src patches; })
                ];
              } "echo $parts > $out";
        };
    };
}

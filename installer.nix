# installer.nix: adds Sona to the NixOS installer on the live ISO.
#
# The installer (Calamares) gets "Sona" as the first desktop choice. When
# Sona is chosen, it puts a small flake.nix (installer/flake.nix) and its
# flake.lock in the new computer's /etc/nixos and installs from them. That
# flake gets Sona from github:sona-linux/Sona/stable (the weekly
# version). The new computer starts with the newest one there
# (installer/sona-nixos-install.py), or with the exact Sona this ISO was
# built from, when that is newer or the newest can't be had. "Update
# everything" later brings new Sona versions. (The disc itself is built
# from main, so it can be some days newer than stable; the first updates
# then keep it until stable is newer: hold_back in sona-tools/sona.)
# Installing needs the internet (the new computer's system has parts the
# live disc doesn't carry), so "Install Sona" first offers to join a Wi-Fi
# network (installer/sona-start-installer.py). Not so on the big disc
# (sona.fullDisc, mega-iso.nix), which has every part on it.

{ config, lib, pkgs, sonaInputs, sonaSelf, ... }:

let
  # The new computer's flake.lock: Sona, as this ISO has it, and the
  # versions Sona's own flake.lock picks for NixOS, Linda and Home Manager.
  sonaLock = builtins.fromJSON (builtins.readFile ./flake.lock);
  # As Nix writes "github:sona-linux/Sona/stable" (installer/flake.nix)
  # in a flake.lock; it must match, or Nix fetches Sona anew.
  github = { type = "github"; owner = "sona-linux"; repo = "Sona"; ref = "stable"; };
  sonaNode = nested.root // {
    original = github;
    # Locked to the copy of Sona on this ISO, which the new computer keeps
    # (Sona's flake.nix keeps its sources), so installing and rebuilding
    # work without the internet. The first update gets Sona from GitHub.
    locked = {
      type = "path";
      path = sonaSelf.outPath;
      inherit (sonaSelf) narHash;
      lastModified = sonaSelf.lastModified or 0;
    };
  };
  # Sona's own lock, one level down: a "follows" in it names a path from
  # its root, which is now the "sona" node.
  nested = lib.mapAttrs (name: node: node // lib.optionalAttrs (node ? inputs) {
    inputs = lib.mapAttrs (n: v: if builtins.isList v then [ "sona" ] ++ v else v) node.inputs;
  }) sonaLock.nodes;
  installLock = {
    inherit (sonaLock) version;
    root = "root";
    nodes = nested // {
      root = { inputs = { sona = "sona"; }; };
      sona = sonaNode;
    };
  };

  sona-install = pkgs.runCommand "sona-install" { } ''
    dest=$out/share/sona-install
    mkdir -p $dest
    cp ${./installer/flake.nix} $dest/flake.nix
    cp ${pkgs.writeText "flake.lock" (builtins.toJSON installLock)} $dest/flake.lock
    cp ${./README.txt} $dest/README.txt
  '';

  # nixos-install, with the newest Sona. Not only for the installer's own
  # window: the Sona Linux Installer for Windows runs it too.
  sona-nixos-install = pkgs.runCommand "sona-nixos-install" { } ''
    install -Dm755 ${./installer/sona-nixos-install.py} $out/bin/sona-nixos-install
    sed -i '1s|.*|#!${pkgs.python3}/bin/python3|' $out/bin/sona-nixos-install
  '';

  # What "Install Sona" runs: when the internet doesn't work yet, a window
  # to join a Wi-Fi network comes first (installer/sona-start-installer.py),
  # because installing needs the internet and the installer itself has no
  # Wi-Fi page. When it works, the installer starts at once.
  sona-start-installer = pkgs.stdenv.mkDerivation {
    name = "sona-start-installer";
    dontUnpack = true;
    nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
    buildInputs = [ pkgs.gtk3 ];
    installPhase = ''
      install -Dm755 ${./installer/sona-start-installer.py} $out/bin/sona-start-installer
      sed -i '1s|.*|#!${pkgs.python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3|' $out/bin/sona-start-installer
    '';
    preFixup = ''
      gappsWrapperArgs+=(--prefix PATH : "${lib.makeBinPath [ pkgs.networkmanager pkgs.speechd ]}")
    '';
  };

  # "Install Sona" in the menu, under System Tools. The installer also
  # opens by itself when the live ISO starts (the calamares-nixos change
  # below sends that through sona-start-installer too).
  install-sona-menu = pkgs.makeDesktopItem {
    name = "install-sona";
    desktopName = "Install Sona";
    comment = "Install Sona on this computer";
    exec = "sona-start-installer";
    icon = "system-software-install";
    categories = [ "System" ];
  };

  # Test This Computer: Sona Manager's Health Check, and the System tab's
  # hardware summary, before installing.
  test-computer-menu = pkgs.makeDesktopItem {
    name = "sona-test-computer";
    desktopName = "Test This Computer";
    comment = "Check the sound, network and hardware work, before installing Sona";
    exec = "sona gui --tab health";
    icon = "utilities-system-monitor";
    categories = [ "System" ];
  };
in
{
  imports = [
    {
      options.sona.fullDisc = lib.mkOption {
        type = lib.types.bool;
        default = false;
        description = ''
          Whether this install disc has every part of the new computer on it,
          so that Sona can be installed without the internet.
        '';
      };
    }
  ];

  nixpkgs.overlays = [
    (final: prev: {
      calamares-nixos-extensions = prev.calamares-nixos-extensions.overrideAttrs (old: {
        postInstall = (old.postInstall or "") + ''
          cp -r ${./installer/branding} $out/share/calamares/branding/sona
          ${final.python3}/bin/python3 ${./installer/patch-calamares.py} $out ${./installer/sona-hardware.py} ${lib.optionalString config.sona.fullDisc "full-disc"}
        '';
      });
      # The installer's pages for a screen reader: every box and list has a
      # name, a page that opens is said, pictures of the disk are told in
      # words, and what is wrong is said. The patch says more at its top.
      calamares = prev.calamares.overrideAttrs (old: {
        patches = (old.patches or [ ]) ++ [ ./installer/calamares-spoken.patch ];
      });
      # NixOS starts the installer when the live disc starts, and lists it
      # as "Install System", with calamares-nixos's own menu entry. Both now
      # go through sona-start-installer, so that a computer that isn't
      # online yet can join Wi-Fi first.
      calamares-nixos = final.symlinkJoin {
        name = "calamares-nixos-sona";
        paths = [ prev.calamares-nixos ];
        postBuild = ''
          entry=$out/share/applications/calamares.desktop
          cp --remove-destination "$(readlink -f $entry)" $entry
          sed -i 's|^Exec=.*|Exec=sona-start-installer|' $entry
          grep -qx 'Exec=sona-start-installer' $entry
        '';
        inherit (prev.calamares-nixos) meta;
      };
    })
  ];

  environment.systemPackages = [ sona-install sona-nixos-install sona-start-installer install-sona-menu
                                 test-computer-menu ];

  # What installer/sona-nixos-install.py and installer/sona-start-installer.py
  # look for.
  environment.etc."sona/full-disc" = lib.mkIf config.sona.fullDisc { text = ""; };

  # Not on the live disc: the welcome tour, which opened on top of the
  # installer's first question, and the look for updates. Both come on the
  # installed computer.
  environment.extraSetup = ''
    rm -f $out/etc/xdg/autostart/sona-welcome.desktop $out/etc/xdg/autostart/sona-update-check.desktop
  '';
  environment.etc."xdg/autostart/sona-welcome.desktop".enable = lib.mkForce false;
  environment.etc."xdg/autostart/sona-update-check.desktop".enable = lib.mkForce false;

  # NetworkManager's check for a sign-in page (a hotel's or school's Wi-Fi
  # that wants you to sign in on a web page first), on the live disc only,
  # so that "Install Sona" can say that instead of just "no internet". It
  # asks GNOME's check page, as Fedora and Ubuntu do.
  networking.networkmanager.settings.connectivity = {
    enabled = true;
    uri = "http://nmcheck.gnome.org/check_network_status.txt";
    response = "NetworkManager is online";
    interval = 300;
  };

  # Spoken progress in the installer: says each step (partitioning,
  # formatting, installing Sona and how far along) after Install is
  # pressed, instead of silence until it finishes.
  systemd.services.sona-install-speech = {
    description = "Say what the Sona installer is doing";
    wantedBy = [ "multi-user.target" ];
    path = [ pkgs.speechd ];
    serviceConfig = {
      ExecStart = "${pkgs.python3}/bin/python3 ${./installer/sona-install-speech.py} ${config.services.displayManager.autoLogin.user}";
      Restart = "always";
    };
  };

  # The sources of NixOS, Linda and Home Manager, so the installer doesn't
  # have to download them.
  system.extraDependencies = sonaInputs;
}

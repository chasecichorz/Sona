# iso.nix: the Sona live ISO.
#
# Boots straight into MATE with Linda talking, as the user "nixos" (no
# password). It has the normal NixOS graphical installer (Calamares) on it.
#
# Build it with:
#     nix build ~/nixos-setup#sona-iso
# The ISO ends up in the "result/iso" folder, named sona-....iso.

{ config, lib, pkgs, modulesPath, ... }:

{
  imports = [
    # NixOS's own graphical installer ISO, with Calamares. It has no desktop
    # of its own; Sona's MATE comes from sona.nix.
    "${modulesPath}/installer/cd-dvd/installation-cd-graphical-calamares.nix"
    ./sona.nix
  ];

  networking.hostName = "sona-live";

  # NixOS's installer ISO includes ZFS, which Sona's installer doesn't use
  # and which often doesn't support the newest kernel yet (Sona uses
  # linuxPackages_latest), so it's left out.
  boot.supportedFilesystems.zfs = lib.mkForce false;

  # Log in to MATE automatically as the live user.
  services.displayManager.autoLogin = {
    enable = true;
    user = "nixos";
  };
  # The live user's extra permissions, the same as on Chase's computers.
  users.users.nixos.extraGroups = [ "networkmanager" "audio" "video" "brlapi" ];

  # NetworkManager handles Wi-Fi. It runs wpa_supplicant itself (NixOS's
  # networkmanager module turns networking.wireless on, controlled by
  # NetworkManager), so networking.wireless must not be forced off here: that
  # left the live system with no wpa_supplicant, and Wi-Fi stayed
  # "unavailable" with no networks found.

  # Call it Sona: the ISO file is sona-<version>-x86_64-linux.iso and the
  # USB stick's name is sona-<release>-x86_64.
  image.baseName = lib.mkForce "sona-${config.system.nixos.label}-x86_64-linux";
  isoImage.volumeID = lib.mkForce "sona-${config.system.nixos.release}-x86_64";
  isoImage.appendToMenuLabel = lib.mkForce " Sona live";

  # Faster to build and still small enough.
  isoImage.squashfsCompression = "zstd -Xcompression-level 6";

  # Copy the ISO into memory at startup when the computer has room for it.
  # After that the USB stick can be taken out, and the live system is
  # faster. NixOS only does this when "Copy ISO Files to RAM" is picked in
  # the boot menu, which doesn't talk; here it decides by itself:
  #   - enough memory (the ISO's size plus 6 GB): copy;
  #   - less than that: run from the USB stick, as before;
  #   - "copytoram" on the kernel line: copy whatever the memory;
  #   - "nocopytoram" on the kernel line: never copy.
  # If the copy fails part way, it goes back to running from the stick.
  # While it copies, the PC speaker beeps every few seconds on computers
  # that have one (most desktops; few laptops).
  boot.initrd.availableKernelModules = [ "pcspkr" ];
  boot.initrd.systemd.services.copytoram = {
    unitConfig.ConditionKernelCommandLine = lib.mkForce "!nocopytoram";
    path = [ pkgs.kmod ];
    script = lib.mkForce ''
      isoKb=$(df -k --output=used /sysroot/iso | tail -n 1 | tr -d ' ')
      memKb=0
      while read -r key value _; do
        if [ "$key" = MemTotal: ]; then memKb=$value; fi
      done < /proc/meminfo
      needKb=$((isoKb + 6 * 1024 * 1024))
      case " $(cat /proc/cmdline) " in
        *" copytoram "*) needKb=0 ;;
      esac
      if [ "$memKb" -lt "$needKb" ]; then
        echo "Sona: $((memKb / 1024)) MB of memory, $((needKb / 1024)) MB needed to copy the ISO to memory. Running from the USB stick."
        exit 0
      fi
      echo "Sona: copying the ISO to memory ($((isoKb / 1024)) MB). This can take a few minutes."

      modprobe pcspkr 2>/dev/null || true
      ( while :; do printf '\a' > /dev/tty1 2>/dev/null || true; sleep 3; done ) &
      beeper=$!

      mkdir -p /tmp-iso
      mount --bind --make-private /sysroot/iso /tmp-iso
      umount /sysroot/iso
      mount -t tmpfs -o size="$((isoKb + 65536))k" tmpfs /sysroot/iso
      if cp -r /tmp-iso/* /sysroot/iso/; then
        echo "Sona: the ISO is in memory. The USB stick can be taken out."
      else
        echo "Sona: copying to memory failed. Running from the USB stick."
        umount /sysroot/iso
        mount --bind /tmp-iso /sysroot/iso
      fi
      umount /tmp-iso
      rm -r /tmp-iso
      kill "$beeper" 2>/dev/null || true
    '';
  };

  system.stateVersion = "26.11";
}

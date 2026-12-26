# One install disc for every 64 bit PC (nix build .#sona-secure-boot-iso):
# Sona's regular disc (iso.nix), which can start with Secure Boot on too.
#
# - With Secure Boot on, the firmware starts Ubuntu's shim, shim starts
#   Ubuntu's GRUB, and GRUB starts Ubuntu's kernel (ubuntu.nix says who signed
#   what). That is a second version of the same system on the disc, without
#   the one part Secure Boot refuses: Broadcom's wl driver.
# - With Secure Boot off, the same shim and GRUB start the regular disc's own
#   kernel. All is as on the regular disc from then on.
# - On a PC without UEFI, the disc starts as the regular one does (isolinux).
#
# GRUB itself says which it is: it sets "lockdown" when Secure Boot holds it
# to signed files. The installer then sets the new computer up in the same way
# (installer/sona-hardware.py writes "secure-boot" for installed.nix).
{ config, lib, pkgs, ... }:
let
  ubuntu = import ./ubuntu.nix { inherit lib pkgs; };
  signed = config.specialisation.secure-boot.configuration;

  # Where NixOS puts a system's kernel and initrd on the disc.
  onDisc = package: file: "/boot/${package}/${file}";
  start = system: title: more: ''
    menuentry "${title}" {
      echo "Starting Sona. This can take a few minutes."
      linux ${onDisc system.boot.kernelPackages.kernel system.system.boot.loader.kernelFile} $isoboot init=${system.system.build.toplevel}/init ${toString (system.boot.kernelParams ++ more)}
      initrd ${onDisc system.system.build.initialRamdisk system.system.boot.loader.initrdFile}
    }
  '';
  options = system: ''
    submenu "Other ways to start" {
      ${start system "Copy the disc to memory first, so that it can be taken out" [ "copytoram" ]}
      ${start system "Basic graphics (no modesetting)" [ "nomodeset" ]}
      ${start system "Say more while starting (debug)" [ "debug" ]}
      ${start system "Without the desktop" [
        "systemd.mask=display-manager.service"
        "plymouth.enable=0"
      ]}
      ${start system "Text turned to the right" [ "fbcon=rotate:1" ]}
      ${start system "Text upside down" [ "fbcon=rotate:2" ]}
      ${start system "Text turned to the left" [ "fbcon=rotate:3" ]}
      ${start system "On the serial line ttyS0, 115200" [ "console=ttyS0,115200n8" ]}
    }
  '';

  # A file that no other disc has, not another Sona either.
  mark = "/boot/sona-${builtins.substring 11 32 "${config.system.build.toplevel}"}";
  menu = pkgs.writeText "grub.cfg" ''
    # Written by secure-boot/live.nix.
    set default=0
    set timeout=${toString (if config.boot.loader.timeout == null then -1 else config.boot.loader.timeout)}
    # Text only: some computers stop at a blank screen in GRUB's picture mode.
    terminal_input console
    terminal_output console
    set menu_color_normal=cyan/blue
    set menu_color_highlight=white/blue

    # GRUB may have been started from a small partition of the stick; what it
    # starts is on the disc itself.
    search --no-floppy --set=root --file ${mark}

    # The disc as a file on another disk, started by another GRUB.
    if [ "$iso_path" ]; then
      set isoboot="findiso=$iso_path"
      export isoboot
    fi

    # Two beeps: the disc has started, and Sona comes by itself. (An
    # installed Sona's own menu beeps once.)
    play 960 440 1 0 4 440 1

    if [ "$lockdown" != y ]; then
      ${start config "Sona" [ ]}
      ${start signed "Sona with Ubuntu's kernel, if the first one does not start" [ ]}
      ${options config}
    else
      ${start signed "Sona, with Secure Boot" [ ]}
      ${options signed}
    fi
    menuentry "Settings of this computer's firmware" {
      fwsetup
    }
    menuentry "Turn off" {
      halt
    }
  '';

  # The start files, twice: in a small FAT image, which firmware reads on a
  # CD and as a partition of a USB stick, and as plain files on the disc, for
  # whoever copies those to a stick. GRUB reads boot/grub/grub.cfg on whatever
  # it was started from, or else the grub.cfg beside it.
  files =
    pkgs.runCommand "sona-disc-start"
      {
        nativeBuildInputs = [
          pkgs.dosfstools
          pkgs.grub2_efi
          pkgs.libfaketime
          pkgs.mtools
        ];
      }
      ''
        mkdir -p "$out/EFI/BOOT" "$out/boot/grub"
        cp ${ubuntu.loader}/shimx64.efi "$out/EFI/BOOT/BOOTX64.EFI"
        cp ${ubuntu.loader}/grubx64.efi ${ubuntu.loader}/mmx64.efi "$out/EFI/BOOT/"
        grub-script-check ${menu}
        cp ${menu} "$out/EFI/BOOT/grub.cfg"
        cp ${menu} "$out/boot/grub/grub.cfg"

        # The same image every time it is built: the same times, order and
        # number.
        truncate -s 8M efi.img
        mkfs.vfat --invariant -i 12345678 -n EFIBOOT efi.img
        cp -r "$out" copy
        chmod -R u+w copy
        find copy -exec touch --date=2000-01-01 {} +
        for folder in $(cd copy && find EFI boot -type d | sort); do
          faketime "2000-01-01 00:00:00" mmd -i efi.img "::/$folder"
        done
        for file in $(cd copy && find EFI boot -type f | sort); do
          mcopy -pvm -i efi.img "copy/$file" "::/$file"
        done
        fsck.vfat -vn efi.img
        cp efi.img "$out/efi.img"
      '';
in
{
  # The regular disc's list of files, with these start files in place of its
  # own. (An option may be declared twice, and "apply" sees the whole list.)
  options.isoImage.contents = lib.mkOption {
    apply =
      list:
      let
        own = {
          "/boot/efi.img" = "${files}/efi.img";
          "/EFI" = "${files}/EFI";
        };
        kept = lib.filter (
          file: !(lib.elem file.target (lib.attrNames own)) && !(lib.hasPrefix "/EFI/BOOT/" file.target)
        ) list;
      in
      # Should NixOS name them differently one day, its own start files would
      # stay, and the disc would no longer start with Secure Boot on.
      assert lib.assertMsg (lib.all (target: lib.any (file: file.target == target) list) (
        lib.attrNames own
      )) "NixOS's discs have their start files somewhere else now. Mend secure-boot/live.nix.";
      kept
      ++ lib.mapAttrsToList (target: source: { inherit source target; }) own
      ++ [
        {
          source = "${files}/boot/grub";
          target = "/boot/grub";
        }
        {
          source = pkgs.writeText "sona-disc" "This is the disc that Sona's start menu looks for.\n";
          target = mark;
        }
      ];
  };

  config = {
    image.baseName = lib.mkOverride 40 "sona-secure-boot";

    specialisation.secure-boot.configuration = {
      isoImage.configurationName = "with Ubuntu's kernel";
      boot.kernelPackages = lib.mkForce ubuntu.packages;
      # Nothing here may bring a module that isn't signed. Broadcom's wl isn't
      # (broadcom-wifi.nix), so the free drivers keep the Wi-Fi cards.
      boot.extraModulePackages = lib.mkForce [ ];
      systemd.services.sona-broadcom-wifi.enable = lib.mkForce false;
    };

    # So that installing with Secure Boot on needs no download from Ubuntu.
    isoImage.storeContents = [ ubuntu.loader ];
  };
}

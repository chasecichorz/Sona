# Unpack only the signed Ubuntu binaries. Never run Debian maintainer
# scripts or strip, relink or rebuild the kernel or any of its modules.
{ lib, pkgs }:
let
  pins = builtins.fromJSON (builtins.readFile ./ubuntu.json);
  deb = lib.mapAttrs (
    _: pin:
    pkgs.fetchurl {
      urls = map (mirror: "https://${mirror}.ubuntu.com/ubuntu/${pin.path}") [
        "archive"
        "security"
      ];
      inherit (pin) sha256;
    }
  ) pins;
  release = builtins.head (
    builtins.match "linux-image-([0-9.-]+-generic)_.*" (baseNameOf pins.image.path)
  );
  version = builtins.head (lib.splitString "-" release);
  mkKernel = lib.makeOverridable (
    {
      kernelPatches ? [ ],
      ...
    }:
    assert lib.assertMsg (kernelPatches == [ ]) "Cannot patch a pre-signed Ubuntu kernel";
    pkgs.runCommand "linux-ubuntu-${release}"
      {
        nativeBuildInputs = [
          pkgs.dpkg
          pkgs.kmod
          pkgs.sbsigntool
        ];
        meta.platforms = [ "x86_64-linux" ];
        passthru = {
          inherit version;
          modDirVersion = release;
          configfile = "${kernel}/config";
          target = "bzImage";
          buildDTBs = false;
          features.netfilterRPFilter = true;
          features.efiBootStub = true;
          # NixOS queries these at evaluation time. Check them against the
          # actual packaged config below, without importing a build result.
          config = {
            isSet =
              name:
              lib.elem name [
                "MODULES"
                "IP_NF_MATCH_RPFILTER"
              ];
            isYes = name: name == "MODULES";
            isEnabled =
              name:
              lib.elem name [
                "MODULES"
                "IP_NF_MATCH_RPFILTER"
              ];
          };
          kernelAtLeast = lib.versionAtLeast version;
          kernelOlder = lib.versionOlder version;
          isLTS = false;
          isZen = false;
        };
      }
      ''
        dpkg-deb -x ${deb.image} image
        dpkg-deb -x ${deb.modules} modules
        mkdir -p "$out/lib/modules"
        cp image/boot/vmlinuz-${release} "$out/bzImage"
        cp modules/boot/config-${release} "$out/config"
        for key in MODULES MODULE_SIG EFI_STUB LOCK_DOWN_IN_SECURE_BOOT; do
          grep -qx "CONFIG_$key=y" "$out/config"
        done
        grep -qx CONFIG_IP_NF_MATCH_RPFILTER=m "$out/config"
        cp -r modules/usr/lib/modules/${release} "$out/lib/modules/"
        sbverify --list "$out/bzImage" | grep -F 'Canonical Ltd. Secure Boot Signing'
        depmod -b "$out" ${release}
      ''
  );
  kernel = mkKernel { };
in
{
  inherit kernel;
  # For an installed computer (installed.nix): shim, its key manager and
  # Ubuntu's regular signed GRUB, which reads EFI/ubuntu/grub.cfg on the
  # partition it was started from (that path is inside the signed file).
  loader =
    pkgs.runCommand "sona-ubuntu-loader"
      {
        nativeBuildInputs = [
          pkgs.dpkg
          pkgs.sbsigntool
        ];
      }
      ''
        dpkg-deb -x ${deb.shim} shim
        dpkg-deb -x ${deb.grub} grub
        mkdir -p "$out"
        cp shim/usr/lib/shim/shimx64.efi.signed.latest "$out/shimx64.efi"
        cp shim/usr/lib/shim/mmx64.efi "$out/mmx64.efi"
        cp grub/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed "$out/grubx64.efi"
        sbverify --list "$out/shimx64.efi" | grep -E 'Microsoft (Corporation )?UEFI CA'
        sbverify --list "$out/grubx64.efi" | grep -F 'Canonical Ltd. Secure Boot Signing'
        grep -qa /EFI/ubuntu "$out/grubx64.efi"
      '';
  efi =
    pkgs.runCommand "sona-ubuntu-efi"
      {
        nativeBuildInputs = [
          pkgs.dpkg
          pkgs.sbsigntool
          pkgs.dosfstools
          pkgs.mtools
        ];
      }
      ''
        dpkg-deb -x ${deb.shim} shim
        dpkg-deb -x ${deb.grub} grub
        boot="$out/EFI/BOOT"
        mkdir -p "$boot"
        cp shim/usr/lib/shim/shimx64.efi.signed.latest "$boot/BOOTX64.EFI"
        # gcd is Canonical's removable-media GRUB. It finds /boot/grub/grub.cfg.
        cp grub/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed "$boot/grubx64.efi"
        # Signature inventory only. The archive hashes authenticate the files,
        # and the OVMF test checks actual enforcement by firmware and GRUB.
        sbverify --list "$boot/BOOTX64.EFI" | grep -E 'Microsoft (Corporation )?UEFI CA'
        sbverify --list "$boot/grubx64.efi" | grep -F 'Canonical Ltd. Secure Boot Signing'
        truncate -s 8M "$out/efi.img"
        mkfs.vfat --invariant -n EFIBOOT "$out/efi.img"
        export MTOOLS_SKIP_CHECK=1
        mcopy -i "$out/efi.img" -s "$out/EFI" ::/
      '';
}

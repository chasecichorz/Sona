# What Microsoft and Ubuntu have signed, for starting Sona with Secure Boot
# on: shim, GRUB, and a kernel with its modules (ubuntu.json says which). The
# files are unpacked and passed on as they are. Never run the packages' own
# scripts, and never strip, relink or rebuild anything here: that would break
# the signatures.
#
# Who trusts whom: a PC's firmware knows Microsoft's keys. Microsoft signed
# Ubuntu's shim, and shim has Canonical's certificate inside. Canonical signed
# GRUB and the kernel, and the kernel knows its own modules.
#
# Shim has to be one that Microsoft signed with its key of 2011. Microsoft
# signs new ones only with its key of 2023, which a PC from before then
# doesn't know: a newer shim would keep Sona from starting on every older PC
# with Secure Boot on. The one here goes on working, because firmware doesn't
# look at the date a key runs out. The build stops when shim has another key,
# or when shim doesn't trust GRUB or the kernel.
{ lib, pkgs }:
let
  pins = lib.importJSON ./ubuntu.json;
  deb = lib.mapAttrs (
    _: pin:
    pkgs.fetchurl {
      urls = [
        "https://archive.ubuntu.com/ubuntu/${pin.path}"
        "https://security.ubuntu.com/ubuntu/${pin.path}"
        # Those two drop a package once a newer one is out. Launchpad, where
        # Ubuntu's packages are made, keeps every one of them.
        "https://launchpad.net/ubuntu/+archive/primary/+files/${baseNameOf pin.path}"
      ];
      inherit (pin) sha256;
    }
  ) { inherit (pins) grub shim image modules; };
  # What comes out of the packages has a fingerprint too, as it is the same
  # with whatever it was unpacked. So an update of Sona that brings no newer
  # kernel has nothing to unpack, and needn't download the packages (190 MB)
  # again, which Sona's daily cleaning has deleted by then.
  known = hash: {
    outputHashMode = "recursive";
    outputHash = hash;
  };

  # signed-by WHO.pem FILE: is FILE unchanged since it was signed, and does the
  # certificate it was signed with come from WHO? sbverify answers only the
  # first question. It passes every signature that has its own chain of
  # certificates with it, whoever stands at the end of that chain.
  signedBy = pkgs.writeShellApplication {
    name = "signed-by";
    runtimeInputs = [
      pkgs.coreutils
      pkgs.openssl
      pkgs.sbsigntool
    ];
    text = ''
      work=$(mktemp -d)
      trap 'rm -rf "$work"' EXIT
      sbverify --cert "$1" "$2" > /dev/null
      number=0
      while [ "$number" -lt 9 ] && sbattach --signum "$number" --detach "$work/signature" "$2" 2> /dev/null; do
        number=$((number + 1))
        openssl pkcs7 -inform der -in "$work/signature" -print_certs -out "$work/all.pem"
        rm -f "$work"/part*
        csplit -s -z -f "$work/part" "$work/all.pem" '/^subject=/' '{*}'
        good=yes
        for certificate in "$work"/part*; do
          openssl verify -partial_chain -no_check_time -trusted "$1" -untrusted "$work/all.pem" \
            "$certificate" > /dev/null 2>&1 || good=no
        done
        if [ $good = yes ]; then
          echo "$(basename "$2") is signed by whom $(basename "$1") names"
          exit 0
        fi
      done
      echo "$(basename "$2") is not signed by whom $(basename "$1") names" >&2
      exit 1
    '';
  };

  # For the install disc (live.nix) and an installed computer (installed.nix):
  # shim, its key manager, which it starts when it doesn't trust something,
  # and Ubuntu's signed GRUB for removable media ("gcd"). That one reads
  # /boot/grub/grub.cfg where it was started from, or else the grub.cfg beside
  # itself, so it can live in a folder of Sona's own. (Ubuntu's other signed
  # GRUB reads EFI/ubuntu, which belongs to a real Ubuntu.)
  # trusted.pem is whom shim trusts: Canonical's certificate, out of shim.
  loader =
    pkgs.runCommand "sona-ubuntu-loader"
      (known pins.loader // {
        nativeBuildInputs = [
          pkgs.binutils
          pkgs.dpkg
          pkgs.openssl
          pkgs.sbsigntool
          signedBy
        ];
        meta.platforms = [ "x86_64-linux" ];
      })
      ''
        dpkg-deb -x ${deb.shim} shim
        dpkg-deb -x ${deb.grub} grub
        mkdir "$out"
        cp shim/usr/lib/shim/shimx64.efi.signed.latest "$out/shimx64.efi"
        cp shim/usr/lib/shim/mmx64.efi "$out/mmx64.efi"
        cp grub/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed "$out/grubx64.efi"

        # Of two signatures, older firmware looks only at the first.
        sbverify --list "$out/shimx64.efi" > signers
        if ! sed '/^signature 2$/,$d' signers \
            | grep -q 'issuer: .*CN=Microsoft Corporation UEFI CA 2011$'; then
          echo "This shim is not signed with Microsoft's key of 2011:"
          cat signers
          echo "PCs from before 2023 would not start with it. Keep the shim that Sona has."
          exit 1
        fi

        # Shim's list of certificates: the size of the first one, the size of
        # the refused ones, and where each begins.
        objcopy -O binary --only-section=.vendor_cert "$out/shimx64.efi" list
        read -r size _ start _ < <(od -An -tu4 -N16 list)
        tail -c "+$((start + 1))" list | head -c "$size" > trusted.der
        openssl x509 -inform der -in trusted.der -out "$out/trusted.pem"
        openssl x509 -in "$out/trusted.pem" -noout -subject | grep -F 'Canonical Ltd.'
        signed-by "$out/trusted.pem" "$out/grubx64.efi"
        signed-by "$out/trusted.pem" "$out/mmx64.efi"
        # The check can say no: Microsoft signed shim, not Canonical.
        if signed-by "$out/trusted.pem" "$out/shimx64.efi"; then
          echo "The check of the signatures passes everything."
          exit 1
        fi
      '';

  release = builtins.head (
    builtins.match "linux-image-([0-9.-]+-generic)_.*" (baseNameOf pins.image.path)
  );
  version = builtins.head (lib.splitString "-" release);
  # NixOS asks a kernel about these settings while it works a computer out,
  # before there is a kernel to look at. This is what it is told, and the
  # build compares it with the real settings.
  settings = {
    IA32_EMULATION = "y"; # 32 bit programs: Wine and Steam
    IP_NF_MATCH_RPFILTER = "m"; # the firewall
    MODULES = "y";
  };
  mkKernel = lib.makeOverridable (
    {
      kernelPatches ? [ ],
      ...
    }:
    assert lib.assertMsg (kernelPatches == [ ]) "Ubuntu's kernel is signed, so it can't be patched";
    pkgs.runCommand "linux-ubuntu-${release}"
      (known pins.kernel // {
        nativeBuildInputs = [
          pkgs.dpkg
          signedBy
        ];
        meta = {
          description = "Ubuntu's signed Linux kernel and its modules";
          license = lib.licenses.gpl2Only;
          platforms = [ "x86_64-linux" ];
        };
        passthru = {
          inherit modules version;
          modDirVersion = release;
          configfile = "${kernel}/config";
          target = "bzImage";
          buildDTBs = false;
          features = {
            efiBootStub = true;
            ia32Emulation = true;
            netfilterRPFilter = true;
          };
          config = {
            isSet = name: settings ? ${name};
            isYes = name: settings.${name} or "" == "y";
            isModule = name: settings.${name} or "" == "m";
            isEnabled = name: settings ? ${name};
            isNo = name: !(settings ? ${name});
            isDisabled = name: !(settings ? ${name});
          };
          kernelAtLeast = lib.versionAtLeast version;
          kernelOlder = lib.versionOlder version;
          isLTS = false;
          isZen = false;
        };
      })
      ''
        dpkg-deb -x ${deb.image} image
        dpkg-deb -x ${deb.modules} modules
        mkdir -p "$out/lib/modules"
        cp image/boot/vmlinuz-${release} "$out/bzImage"
        cp modules/boot/config-${release} "$out/config"
        for setting in ${
          lib.escapeShellArgs (lib.mapAttrsToList (name: value: "${name}=${value}") settings)
        } EFI_STUB=y MODULE_SIG=y LOCK_DOWN_IN_SECURE_BOOT=y; do
          if ! grep -qx "CONFIG_$setting" "$out/config"; then
            echo "Ubuntu's kernel no longer has the setting $setting."
            exit 1
          fi
        done
        # Shim would refuse a kernel that isn't signed by whom it trusts.
        signed-by ${loader}/trusted.pem "$out/bzImage"
        cp -r modules/usr/lib/modules/${release} "$out/lib/modules/"
      ''
  );
  kernel = mkKernel { };
  # What NixOS takes a kernel's modules from: the same ones, with the lists of
  # which needs which. Another version of the tool may write those another way,
  # so they are no part of what has a fingerprint.
  modules = pkgs.runCommand "linux-ubuntu-${release}-modules" { nativeBuildInputs = [ pkgs.kmod ]; } ''
    mkdir -p "$out/lib/modules/${release}"
    ln -s ${kernel}/lib/modules/${release}/* "$out/lib/modules/${release}/"
    depmod -b "$out" ${release}
  '';
in
{
  # (deb: for test-disk.nix.)
  inherit deb kernel loader signedBy;
  # The kernel with what NixOS builds for each kernel. Its tools (cpupower, and
  # those for a guest of Hyper-V or VirtualBox) are made from a kernel's
  # source, which isn't here, and work with any kernel: they are those of
  # NixOS's own.
  packages = (pkgs.linuxPackagesFor kernel).extend (
    _: _: {
      inherit (pkgs.linuxPackages) cpupower hyperv-daemons virtualboxGuestAdditions;
    }
  );
}

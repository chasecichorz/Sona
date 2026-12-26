# Sona Secure Boot work log

Read this file first when picking up the work. The newest part is at the
end. Read AGENTS.md, ai-rules/on-a-sona-computer.md and LESSONS.md too.
Keep this log current after each test.

## 2026-12-20. First experiment

The goal is for a blind person to start Sona with Secure Boot on without
needing a silent firmware or key enrollment screen. Use an unmodified
Ubuntu 26.04 LTS x86-64 shim, GRUB, kernel and matching modules. Keep
NixOS, Sona Manager and Linda. Use in-kernel drivers for the first test.
Keep the regular ISO and Windows installer unchanged.

The first milestone is a separate live image. Prove Secure Boot is on in
a hidden guest and listen to Linda with a recording and Whisper. Next,
test the installer, the installed system, upgrades and rollback separately.
The Windows installer copies one systemd-boot file and blocks Secure Boot.
It needs its own work and tests before that check can change.

Secure Boot checks the early boot executables. Ubuntu's normal GRUB path
does not verify a separate initrd or Sona's live filesystem. Keep this
experimental. Do not present it as end-to-end verification.

Fetched origin/main. The three Ubuntu archive metadata files for
resolute, resolute-updates and resolute-security verified with gpgv
against Ubuntu's 2018 archive signing key. The amd64 main package lists
matched the signed SHA-256 digests. No private keys or paid service needed.

## First build

The separate target is .#sona-secure-boot-iso. Run from the worktree.

    nix build .#sona-secure-boot-iso -o result-secure

The live test leaves out Calamares and Windows install files, proprietary
NVIDIA, Broadcom wl and the kernel-source-dependent Hyper-V guest tools.
This keeps the existing installation paths from silently producing an
unbootable Secure Boot system. No change to .#sona-iso.

The pinned kernel and modules are 7.0.0-48-generic. NixOS needed kernel
metadata including configfile for sysctl and MODULES for the initrd.
Use the unmodified signed gcdx64 GRUB build for removable media.
sbverify --list on Ubuntu's 1.59+15.8-0ubuntu2 shim shows the Microsoft
2011 UEFI CA. The file named dualsigned contains Canonical and Microsoft
2011 signatures, not both 2011 and 2023 Microsoft signatures. Do not
promise support on a machine that only trusts the 2023 third-party CA.

## First result at 04:20 Central

Nix built a 4,443,844,608 byte ISO. The first image SHA-256 was
e7bc15bee7654866763b9f5d7ff963260291769b4e3a4143981032dcfc0b884d.
Both a virtual CD and a virtual USB drive reached the Sona desktop and
the first page of the tour with zero keyboard input. Each used a fresh
copy of Nixpkgs OVMFFull's Microsoft-enrolled variables on QEMU/KVM.
The guest agent reported SecureBoot=1, SetupMode=0, integrity lockdown,
7.0.0-48-generic, an active display manager and an iso9660 live mount.
The CD recording transcribed the tour's Next, Back and Help prompts.
Whisper misheard some words including the name Sona. The VM had no
network or writable installation disk. This was a live test only.

## Verification at 04:21 Central

Whisper on the USB audio initially produced only two words. Isolating
seconds 17 through 29 and using the large-v3-turbo model recovered the
tour instructions on both recordings. Review actual transcripts after
every test. Speech timing varies.

For the negative test, replay the full ISO's boot metadata with xorriso,
substituting a known unsigned stock NixOS kernel. No change to the signed
image. GRUB printed "error: bad shim lock signature" and refused to start
the kernel. A small hand-made control ISO had stalled before GRUB and
proved nothing. Check for the explicit error, never treat a timeout as
proof of rejection. The QEMU wavcapture deprecation warning is harmless
on the tested build. The initrd build warned about renesas_usb_fw.mem
for some Renesas USB controllers. Actual controller support is untested.

## Reproduce in a fresh shell

Run these commands from the worktree. Each output directory for a test
must be new. The script unsets the real desktop environment for QEMU,
starts a private D-Bus session, uses no display and records guest sound
to disk. The test needs KVM, 6 GiB of guest memory and an x86-64 host.

    unset DISPLAY WAYLAND_DISPLAY
    work=$(mktemp -d /tmp/sona-sb.XXXXXX)
    nix build .#sona-secure-boot-iso -o "$work/live"
    iso="$work/live/iso/sona-secure-boot-test.iso"
    nix build --inputs-from . nixpkgs#OVMFFull.fd -o "$work/ovmf"
    firmware="$work/ovmf-fd/FV"
    nix shell --inputs-from . nixpkgs#qemu nixpkgs#dbus nixpkgs#python3 -c python3 secure-boot/test-live.py "$iso" "$firmware" "$work/cd"
    nix shell --inputs-from . nixpkgs#qemu nixpkgs#dbus nixpkgs#python3 -c python3 secure-boot/test-live.py "$iso" "$firmware" "$work/usb" --usb

Read state.txt and inspect desktop.png for both tests. The guest agent
runs the read-only status probe inside the guest. No host reader is
started. The transcript below uses the model already on the test host.
Adjust the trim to the actual speech and repeat for the USB recording.

    model="$HOME/.local/share/sona-dictate/ggml-large-v3-turbo-q5_0.bin"
    nix shell --inputs-from . nixpkgs#sox -c sox "$work/cd/boot.wav" -c 1 -r 16000 "$work/tour.wav" trim 17 12
    nix shell --inputs-from . nixpkgs#whisper-cpp -c whisper-cli -m "$model" -f "$work/tour.wav" -mc 0 -nt -np

For the control, use a stock NixOS bzImage that sbverify reports has no
signature table. This example just reads a link on the host. Only use
the control ISO inside the isolated test.

    unsigned=$(readlink -f /run/current-system/kernel)
    nix shell --inputs-from . nixpkgs#sbsigntool -c sbverify --list "$unsigned"
    nix shell --inputs-from . nixpkgs#xorriso -c xorriso -indev "$iso" -outdev "$work/control.iso" -map "$unsigned" /boot/sona-live-kernel -boot_image any replay -commit -end
    nix shell --inputs-from . nixpkgs#qemu nixpkgs#dbus nixpkgs#python3 -c python3 secure-boot/test-live.py "$work/control.iso" "$firmware" "$work/control" --expect-rejection

## Checking Ubuntu updates

    nix shell --inputs-from . nixpkgs#gnupg nixpkgs#curl nixpkgs#dpkg nixpkgs#python3 -c python3 secure-boot/refresh.py > "$work/candidate.json"
    diff -u secure-boot/ubuntu.json "$work/candidate.json"

The script verifies Ubuntu's signed release metadata and package index
hashes, then prints the latest matching package paths and digests. It
does not change pins or run on a timer. Review the diff before using it.
Nix checks the downloaded packages against those hashes. sbverify --list
is only an inventory. Always repeat both boots and the rejection test.

The first run reproduced all four checked-in pins exactly. Useful references
are Ubuntu's archive and boot documentation.

https://documentation.ubuntu.com/security/software-integrity/archive-verification/
https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/

## Second build

Removed the test serial kernel console so a real serial port stays
available. Checked the kernel configuration for module signing, EFI
support and automatic lockdown. The kernel release is read from the
reviewed package name. Nix still checks the exact hashes before unpacking.
The final ISO and its checksum are in ~/Downloads/Sona-Secure-Boot-2026-12-20/.
The ISO SHA-256 is
0e4744d70ff38b886bff44fcaebafbfbd1ce1aea3f036be8d36a95badd7dca17.
Use the ISO in that folder for follow-up testing. It is 4,443,844,608 bytes.
The kernel on the ISO and both copies of shim and GRUB (FAT image and
ISO directory) compared byte for byte with Ubuntu's files. The unsigned
control again failed with the specific shim lock error.

Two pitfalls in the first automated status checks were in the test itself.
An early guest ping can be lost while virtio initializes. Retry it with
request IDs. The reader checks its lock per display. A guest agent has
no DISPLAY, so a direct status probe can say Linda is stopped even when
the recording contains the tour. Use the guest's own X socket in the
read-only guest probe. Never use the host display or run a second reader.

## 2026-12-20. Installed disk (Claude Code took over from Codex)

Ubuntu's regular signed GRUB (grubx64.efi.signed) has the prefix
/EFI/ubuntu built in: it reads EFI/ubuntu/grub.cfg on the partition it
started from. So an installed Sona puts shim, mmx64 and GRUB in
EFI/ubuntu, with a marker file sona-secure-boot. A folder EFI/ubuntu
without the marker (a real Ubuntu on the same disk) makes the loader
stop and change nothing. That is a known limit: Sona and Ubuntu can't
both use Secure Boot on one ESP this way.

New files:
- installed.nix: option sona.secureBoot.enable (sona-extra.nix turns it
  on when sona-hardware.json says "secure-boot": true). Ubuntu kernel,
  no extra modules, no Hyper-V tools, systemd-boot and NixOS GRUB off,
  boot.loader.external with install-loader.py. Asserts no NVIDIA driver
  and no VirtualBox guest modules.
- install-loader.py: per Sona version (system generation, newest
  first, at most 10) whose kernel sbverify shows signed by Canonical,
  kernel and initrd to EFI/sona-secure-boot, one GRUB entry each, the
  profile's version as default. Unsigned versions are left out; when the
  one being installed is unsigned, it stops and changes nothing. Old
  kernel files are removed. EFI/BOOT/BOOTX64.EFI becomes shim when it is
  missing, Sona's or systemd-boot. With canTouchEfiVariables, a firmware
  entry "Sona" for \EFI\ubuntu\shimx64.efi, once.
- ubuntu.nix: new output "loader" (shimx64, mmx64, grubx64).
- flake: sona-secure-boot-disk, a small system with the loader, made
  with make-disk-image (efi), with versions two and unsigned in its
  store (.one, .two, .unsigned give their paths).
- test-installed.py: three boots of a copy of that disk on OVMF with
  Microsoft's keys.

Result, all passed: first boot from the fallback with SecureBoot=1,
SetupMode=0, lockdown integrity; switching to two lists two versions,
two first, and makes the firmware entry Sona; the unsigned version is
refused ("not Ubuntu's signed kernel") and grub.cfg is unchanged; the
second boot runs two from the Sona entry (BootCurrent 0003); after a
rollback the third boot runs one.

Reproduce:

    unset DISPLAY WAYLAND_DISPLAY
    W=$(mktemp -d /tmp/sbi.XXXXXX)
    nix build .#sona-secure-boot-disk -o $W/disk
    nix build --inputs-from . nixpkgs#OVMFFull.fd -o $W/ovmf
    nix build --no-link .#sona-secure-boot-disk.two .#sona-secure-boot-disk.unsigned
    nix shell --inputs-from . nixpkgs#qemu nixpkgs#dbus nixpkgs#python3 -c \
      python3 secure-boot/test-installed.py $W/disk/nixos.img $W/ovmf-fd/FV $W/run \
      $(nix eval --raw .#sona-secure-boot-disk.one) \
      $(nix eval --raw .#sona-secure-boot-disk.two) \
      $(nix eval --raw .#sona-secure-boot-disk.unsigned)

Not yet: the installer (Calamares) writing "secure-boot" when the
computer starts with Secure Boot on, and a full Sona installed that way.

## 2026-12-20. Installing from the disc with Secure Boot on

The Secure Boot disc has the installer again (live.nix no longer turns
off installer.nix and Calamares; Broadcom wl and the NVIDIA disc driver
stay off). installer/sona-hardware.py: secure_boot() reads the firmware's
SecureBoot and SetupMode variables. hardware_json() writes
"secure-boot": true when it is on (and drops broadcom-wl); the installer's
NVIDIA lines become a comment; Sona Manager's Hardware category offers no
NVIDIA driver, wl, VirtualBox or Hyper-V guest modules then.
checks/hardware-test.py has 13 new Secure Boot checks (107 in all).

secure-boot/test-install.py does what the installer does after Install,
through the disc's guest agent: GPT with an ESP and a root partition,
nixos-generate-config, the disc's sona-install files, Minimal Sona,
sona-hardware.json from the disc's own sona_hardware.py, a
configuration.nix with the installer's systemd-boot lines, nixos-install.
Then the installed disk boots by itself.

Result, all passed (disc 4,812,079,104 bytes): the hardware file said
{"secure-boot": true}; nixos-install finished in about 3 minutes (almost
everything is on the disc); the installed disk booted with SecureBoot=1,
SetupMode=0, lockdown integrity, kernel 7.0.0-48-generic, one boot menu
entry, the display manager active, and sona-reader said Linda is
running. Whisper (large-v3-turbo) on the recording heard the tour:
"welcome to Sona, this short tour shows the keys you need most ... Next
goes on, Back goes back".

    unset DISPLAY WAYLAND_DISPLAY
    W=$(mktemp -d /tmp/sbt.XXXXXX)
    nix build .#sona-secure-boot-iso -o $W/disc
    nix build --inputs-from . nixpkgs#OVMFFull.fd -o $W/ovmf
    nix shell --inputs-from . nixpkgs#qemu nixpkgs#dbus nixpkgs#python3 -c \
      python3 secure-boot/test-install.py $W/disc/iso/sona-secure-boot-test.iso $W/ovmf-fd/FV $W/run

Not tested: real hardware, the installer's windows themselves (the test
runs the same steps), Full Sona, a computer that already has Ubuntu, a
computer that trusts only Microsoft's 2023 key, and the Windows
installer (it still refuses Secure Boot).

## 2026-12-26. One disc for every computer: the plan

Chase asked for a Sona that starts with Secure Boot on, with what Ubuntu
has signed, and that still works on PCs of about 2014.

Nobody gets Ubuntu's signing key. "Ubuntu's keys" means: Sona passes on,
unchanged, the files that Ubuntu has signed. Microsoft signed Ubuntu's
shim, which every PC with Secure Boot trusts; shim trusts Canonical, who
signed GRUB, the kernel and its modules.

Done means: one disc starts and installs Sona
- with Secure Boot on, on firmware that knows only Microsoft's keys of
  2011, as every PC of 2014 does;
- on a PC without UEFI;
- with UEFI and Secure Boot off;
on a processor of 2014 or older. The installed Sona starts, updates and
goes back in the same way, next to Windows and next to Ubuntu too, and
Ubuntu's kernel gets its security updates by itself. Tests in hidden
machines prove each of these, and what Linda says was recorded and turned
into text. The regular disc (.#sona-iso) stays as it is until Chase says
that this one takes its place.

The steps:
1. ubuntu.nix and refresh.py: only a shim signed with Microsoft's key of
   2011 is ever taken. Microsoft signs new ones only with its key of 2023,
   which no PC of 2014 knows. Ubuntu's kernel and GRUB must be signed by
   whom this shim trusts. Old packages come from Launchpad once Ubuntu's
   servers drop them.
   Done: the build stops with a shim or a kernel that breaks these rules.
2. live.nix: the regular disc, plus Ubuntu's kernel as a second way to
   start. GRUB picks it when Secure Boot is on; otherwise, and without
   UEFI, everything is as on the regular disc.
   Done: test-live.py passes on each kind of firmware, as a USB stick and
   as a CD, and Linda is heard.
3. installed.nix and install-loader.py: Sona gets a folder of its own on
   the start partition (EFI/sona), so a real Ubuntu keeps EFI/ubuntu;
   Windows is in the boot menu, which beeps, as on every Sona; a small
   start partition is no problem.
   Done: test-installed.py passes, with a start partition of 100 MB too.
4. The installer: a whole install through the installer's own code, with
   Secure Boot on, and one without UEFI. When the Wi-Fi card needs a
   driver that Secure Boot refuses, the installer says so.
   Done: test-install.py passes, and Linda is heard on the new computer.
5. The daily version refresh moves Ubuntu's kernel and GRUB, and starts
   them with Secure Boot on before it takes them.
6. README, WHATS-NEW and LESSONS; the required checks; a second opinion;
   the pull request; the disc for Chase to try on a real PC.

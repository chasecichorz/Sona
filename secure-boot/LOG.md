# Sona with Secure Boot: the work log

For the person or helper who picks this up. What it does for people is in
README.txt ("Secure Boot"), what was learned the hard way in LESSONS.md
("Secure Boot"), and how each part works at the top of its file. Here is
what was asked, what was decided and why, how to test it, what was tested,
and what is left.

## What was asked, and when it is done

Chase asked for a Sona that starts with Secure Boot on, with Ubuntu's
signing keys, and that works on PCs of about 2014 too.

Nobody gets Ubuntu's signing key. "With Ubuntu's keys" means: Sona passes
on, unchanged, the files that Ubuntu has signed. Microsoft signed Ubuntu's
shim, which PCs with Secure Boot trust; shim trusts Canonical, who signed
GRUB, the kernel and its modules.

It is done when one disc starts and installs Sona
- with Secure Boot on, on firmware that knows only Microsoft's keys of
  2011, as a PC of 2014 does;
- on a PC without UEFI;
- with UEFI and Secure Boot off;
on a processor of 2014 or older. The installed Sona starts, updates and
goes back in the same way, next to Windows and next to Ubuntu too, and
Ubuntu's kernel gets its security updates by itself. Tests in hidden
machines prove each of these, and what Linda says was recorded and turned
into text.

## What was decided, and why

- The regular disc (.#sona-iso) stays as it is until Chase says that this
  one takes its place.
- One disc for every PC, not a second kind for Secure Boot. It is the
  regular disc with Ubuntu's kernel as a second way to start. GRUB takes
  that one when Secure Boot is on. Otherwise everything is as on the
  regular disc.
- A computer keeps the way it was installed with: with Secure Boot on it
  gets sona.secureBoot.enable ("secure-boot": true in sona-hardware.json),
  with Secure Boot off the regular Sona. The setting turns it on and off
  later.
- The kernels stay on Sona's own partition, where GRUB reads them, as
  Ubuntu's does. Windows makes start partitions of 100 MB, too small for
  two versions of Sona. Only when GRUB can't read Sona's partition (it is
  encrypted, or on another disk) are they on the start partition.
- Sona has a folder of its own on the start partition (EFI/sona), so a real
  Ubuntu on the same computer keeps EFI/ubuntu. Ubuntu's GRUB looks for its
  menu in boot/grub/x86_64-efi/grub.cfg first, and that leads to Sona's.
- Only a shim whose first signature is by Microsoft's key of 2011 is ever
  taken. New ones are signed with the key of 2023, which no PC of 2014
  knows.
- Secure Boot is about the start files, the kernel and the drivers here.
  As on Ubuntu, the initrd and the system are not checked. The manual says
  so.

## How to test it

Unset DISPLAY and WAYLAND_DISPLAY first. Each NEW-FOLDER must not exist.
The hidden PCs need KVM, about 4 GB of memory each, and three of them run
at once. The top of each script lists its kinds of PC.

The parts, in seconds, without a machine:

    python3 checks/secure-boot-menu-test.py . GRUB-SCRIPT-CHECK
    nix shell --inputs-from . nixpkgs#gnupg nixpkgs#dpkg nixpkgs#python3 -c sh -c 'python3 checks/secure-boot-refresh-test.py .'
    python3 checks/hardware-test.py .

(GRUB-SCRIPT-CHECK is bin/grub-script-check of nixpkgs#grub2_efi. All three
are in the "hardware" check, which every pull request must pass.)

An installed computer, about three minutes. It updates, goes back, has
Windows and Ubuntu beside it, a full start partition and an encrypted disk:

    nix build -L --no-link .#sona-secure-boot-test

The disc on ten kinds of PC, about five minutes, and installing from it on
five kinds, about 45 minutes:

    nix build .#sona-secure-boot-iso -o /tmp/disc
    python3 secure-boot/test-live.py /tmp/disc/iso/sona-secure-boot.iso NEW-FOLDER
    python3 secure-boot/test-install.py /tmp/disc/iso/sona-secure-boot.iso NEW-FOLDER

Whether Ubuntu has something newer (the daily version refresh asks the same,
and starts it with Secure Boot on before it takes it):

    python3 secure-boot/refresh.py --look

## What was tested

All on December 26, 2026, in hidden machines (QEMU, KVM, OVMF):

- The final disc on ten kinds of PC (test-live.py): 75 checks, none failed.
  Eight kinds reach the desktop and Linda is heard: stick, CD, each without the
  other's start record, a PC of 2014 with every update since, Secure Boot off,
  and no UEFI. The other two refuse what they should.
- Installing from it on five kinds of PC (test-install.py), with an earlier
  disc of the same day: with Secure Boot, beside Windows, with Secure Boot off,
  without UEFI, and from the disc's second kernel. All start afterwards, and
  Linda is heard. Not done again with the final disc, whose installer is the
  same but for the boot menu step, which has changed since.
- An installed computer (test-installed.py): updates, going back, Windows and
  Ubuntu beside it, a broken kernel, a full start partition, an encrypted disk.
- The boot menu step on made-up computers, with the power cut after every step,
  and over 160 sizes and kinds of start partition. Where the new version has
  no room beside the only old one, a cut in the wrong seconds leaves nothing to
  start. That is only so on encrypted computers, or with two disks.
- Sona in a hidden machine reaches the desktop and speaks (.#sona-vm-test), and
  Reset This Computer (.#sona-reset-test).
- Arch: installed in a hidden machine, Linda was heard, and Sona Manager's Get
  Support, Speech, Installed Programs and System worked. Then the question of the
  daily update check took the keyboard, so All Software and Updates were not
  tried. Nothing for Secure Boot is done on Arch.
- The newest lists of refused start files: those up to May 2025 let the disc
  start, those of November 2025 and October 2026 don't.

## What is left

- Real hardware. All of the above ran in QEMU with OVMF, whose list of keys
  was made like that of a PC of 2014. Nobody has tried it on a real PC yet.
- PCs that trust only Microsoft's key of 2023: Ubuntu has no shim for them.
  The kind "stick-2023" of test-live.py fails on the day it has one.
- PCs that have shim's newest list of what must not start any more (that of
  November 2025 or later, for GRUB's flaws up to CVE-2026-97876). It refuses
  the GRUB of every Ubuntu there is. On its page about that flaw, Ubuntu still
  says "Needs evaluation" (seen December 26, 2026). The daily version refresh
  takes a new GRUB when there is one. Then a new disc has to be made too.
- PCs with a 64 bit processor and 32 bit UEFI (cheap tablets of about 2014).
  The regular disc doesn't start there either.
- The program that installs Sona from Windows
  (github.com/sona-linux/sona-linux-installer) copies the regular disc's
  start file, so it still asks for Secure Boot to be switched off. With this
  disc it wouldn't have to, and nobody would need the setup screen.
- NVIDIA's own driver and Broadcom's wl. Ubuntu signs modules for NVIDIA's
  cards; Sona doesn't take them yet. wl would need a key of Sona's own,
  which each person had to let in, on a screen that doesn't talk.
- The big disc (.#sona-mega-iso) with Secure Boot.

## How it began

On December 20, 2026 the first trials showed that it can work: a disc of its
own with Ubuntu's kernel only, then an installed computer. All of that was
made anew on December 26, and only this is still worth knowing:

- "shimx64.efi.dualsigned" in Ubuntu's package is signed by Canonical and
  with Microsoft's key of 2011. It is not signed with the one of 2023.
- That a kernel nobody signed is refused is only proven when GRUB says so
  ("bad shim lock signature"). A machine that just doesn't start proves
  nothing.

#!/usr/bin/env python3
"""An installed Sona with Secure Boot on (installed.nix), in hidden machines: a
PC as sold in 2014, with a start partition of 100 MB. Sona is a small one here
(test-disk.nix); test-install.py does it with the real one.

    nix build -L .#sona-secure-boot-test

or, to keep the serial lines, pictures and sound:

    nix build .#sona-secure-boot-disk -o /tmp/disk
    python3 secure-boot/test-installed.py /tmp/disk NEW-FOLDER

Three machines run at once, each with the disk as it is after installing:

1. Secure Boot on. The first start, by the firmware itself. An update. A
   kernel that isn't signed is refused, and so is a system without support for
   Secure Boot. What a pretend Windows and a pretend Ubuntu have on the start
   partition stays. The update runs, from the entry "Sona" on the firmware's
   list. Its kernel is broken then, and the firmware's list is emptied: Ubuntu's
   start file lists Sona and Ubuntu again, and the version before the broken one
   starts by itself. Windows starts with "Restart into Windows", and with W in
   the menu.
2. Secure Boot off. It starts the same way. Then sona.secureBoot.enable goes
   off (NixOS's own boot menu and kernel come). The first time, the start
   partition is too full for that, and Sona still starts as before. Then it goes
   on again, though the partition is all but full, and Secure Boot with it.
3. Secure Boot on, and a second disk, which is encrypted, with a start partition
   that a pretend Windows has filled to a third. Sona is installed there. GRUB
   can't read that disk, so the kernels are on the start partition, which has
   room for one version. An update has to take the place of the one before.
"""

import argparse
import concurrent.futures
import contextlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

import machine

PROFILE = "/nix/var/nix/profiles/system"
MENU = "/boot/EFI/sona/grub.cfg"
# A file that Microsoft signed, in place of Windows: another shim, which says
# where it looks for its GRUB.
PRETEND = """
set -e
cd /boot/EFI
mkdir -p Microsoft/Boot ubuntu
cp sona/shimx64.efi Microsoft/Boot/bootmgfw.efi
cp sona/shimx64.efi sona/mmx64.efi UBUNTU/BOOTX64.CSV ubuntu/
echo "This is Ubuntu's." > ubuntu/grub.cfg
# Where the firmware looks when its list is empty, Ubuntu has the same shim.
rm BOOT/grubx64.efi
cp UBUNTU/fbx64.efi BOOT/
"""
ON_THE_LIST = r"""
set -e
order=$(efibootmgr | sed -n 's/^BootOrder: //p')
efibootmgr -q -c -d /dev/sda -p 1 -L "Windows Boot Manager" -l '\EFI\Microsoft\Boot\bootmgfw.efi'
new=$(efibootmgr | sed -nE 's/^Boot(....).*Windows Boot Manager.*/\1/p')
efibootmgr -q -o "$order,$new"
"""
OTHERS = "cd /boot && sha256sum EFI/Microsoft/Boot/* EFI/ubuntu/* EFI/BOOT/*"
FORGET = r"""
set -e
for number in $(efibootmgr | sed -nE 's/^Boot([0-9A-F]{4}).*/\1/p'); do efibootmgr -q -b "$number" -B; done
"""
# A second disk, as the installer makes it.
PASSPHRASE = "secret"
ENCRYPT = f"""
set -e
printf 'label: gpt\\nsize=100M, type=U, name=start\\nname=locked\\n' | sfdisk -q /dev/sdb
udevadm settle
mkfs.vfat -F 32 /dev/sdb1
printf {PASSPHRASE} | cryptsetup luksFormat -q --pbkdf-memory 65536 --iter-time 200 /dev/sdb2 -
printf {PASSPHRASE} | cryptsetup open /dev/sdb2 sona -
mkfs.ext4 -q /dev/mapper/sona
mount --mkdir /dev/mapper/sona /mnt
mount --mkdir /dev/sdb1 /mnt/boot
mkdir -p /mnt/boot/EFI/Microsoft/Boot
head -c 32M /dev/zero > /mnt/boot/EFI/Microsoft/Boot/fonts
nix --extra-experimental-features nix-command copy --no-check-sigs --to /mnt LOCKED LOCKED2
nixos-install --system LOCKED --no-root-passwd --no-channel-copy
umount -R /mnt
cryptsetup close sona
"""
# The first version in the menu gets a kernel with one changed byte.
BREAK = f"""
set -e
kernel=$(grep -m1 -o '/nix/store/[^ ]*bzImage' {MENU})
cp "$kernel" /broken
printf '\\1' | dd of=/broken bs=1 seek=9000000 conv=notrunc status=none
if cmp -s "$kernel" /broken; then exit 1; fi
sed -i "0,\\\\|$kernel|s||/broken|" {MENU}
sync
"""


class Computer:
    def __init__(self, name, disk, folder, out, **firmware):
        self.name, self.folder, self.out = name, folder, out
        self.versions = json.loads((disk / "versions.json").read_text())
        self.drives = [folder / "disk.qcow2"]
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "raw", "-b", (disk / "disk.img").resolve(),
                        self.drives[0]], check=True)
        self.settings = machine.firmware(folder, "2014", **firmware)
        self.lines, self.good, self.starts = [], True, 0

    def check(self, good, what, more=""):
        self.good = self.good and bool(good)
        self.lines.append(f"{'ok  ' if good else 'FAIL'} {self.name}: {what}" + ("" if good or not more else f"\n{more}"))

    def start(self, **options):
        self.starts += 1
        disks = [part for number, drive in enumerate(self.drives) for part in machine.disk(drive, "qcow2", number)]
        # Two cores, as many small computers of 2014 have.
        return machine.Machine(self.folder, f"{self.name}-{self.starts}", disks,
                               settings=self.settings, cpu="Haswell-noTSX", memory=2048, cores=2, **options)

    def look(self, m, version, secure_boot=True, kernel=r".*-generic", passphrase=None):
        """Waits for the system, and looks what started."""
        m.wait_for_firmware()
        seconds = m.unlock(passphrase) if passphrase else m.wait_for_system(120)
        found = machine.state(m)
        runs = m.run("cat /etc/sona-version")[1]
        what = "with Secure Boot on" if secure_boot else "with Secure Boot off"
        self.check(runs == version and re.fullmatch(kernel, found["Kernel"]) and found["SecureBoot"] == str(int(secure_boot))
                   and found["Lockdown"] == ("integrity" if secure_boot else "none"),
                   f'version "{version}" starts {what} (kernel {found["Kernel"]}, {seconds} seconds)', (runs, found))
        return m.run("efibootmgr")[1]

    def started_from(self, m, listed, name):
        """Whether this name on the firmware's list started it. QEMU's firmware
        can lose names while it stands still; then EFI/BOOT has started it."""
        if started_by(listed) != name and m.stood_still:
            self.lines.append(f'     {self.name}: the firmware stood still, and lost "{name}" from its list')
            return True
        return started_by(listed) == name

    def change(self, m, version):
        """As an update does it."""
        system = self.versions[version]
        return m.run(f"nix-env -p {PROFILE} --set {system} && {system}/bin/switch-to-configuration boot")

    def menu(self, m):
        return re.findall(r"^menuentry ['\"](.*?)(?: of .*)?['\"]", m.run(f"cat {MENU}")[1], re.M)


def started_by(listed):
    """The name on the firmware's list of what started this time."""
    number = re.search(r"^BootCurrent: (\w+)", listed, re.M)[1]
    return re.search(rf"^Boot{number}\*? (.*?)\t", listed, re.M)[1]


def secure(c):
    check = c.check
    with c.start() as m:
        listed = c.look(m, "one")
        check(started_by(listed) != "Sona", "the first time, the firmware finds it by itself")
        code, said = m.run(PRETEND.replace("UBUNTU", c.versions["ubuntu"]))
        others = m.run(OTHERS)[1]
        check(code == 0 and others.count("\n") == 8, "(a pretend Windows and Ubuntu are there)", said + others)
        code, said = c.change(m, "two")
        check(code == 0, "an update installs", said)
        menu = m.run(f"cat {MENU}")[1]
        check(c.menu(m)[:3] == ["Sona, version 2", "Sona, version 1", "Windows"], "it is first in the menu", menu)
        listed = m.run("efibootmgr")[1]
        order = re.search(r"^BootOrder: (\w+)", listed, re.M)[1]
        check(re.search(rf"^Boot{order}\*? Sona\t.*sona.shimx64.efi", listed, re.M), "it is first on the firmware's list", listed)
        code, said = c.change(m, "unsigned")
        check(code != 0 and "not signed by Canonical" in said and m.run(f"cat {MENU}")[1] == menu,
              "a kernel that isn't signed is refused, and the menu stays as it was", said)
        code, said = c.change(m, "regular")
        check(code != 0 and "would not start any more" in said and m.run(f"cat {MENU}")[1] == menu
              and "systemd" not in m.run("cd /boot && find . -type f")[1],
              "support for Secure Boot can't be turned off while it is on", said)
        # As after a failed update.
        code, said = m.run(f"nix-env -p {PROFILE} --switch-generation 2 && {PROFILE}/bin/switch-to-configuration boot")
        there = m.run("ls /boot/EFI/sona")[1]
        check(code == 0 and there.split() == ["BOOTX64.CSV", "grub.cfg", "grubx64.efi", "mmx64.efi", "shimx64.efi"],
              "the start partition has no kernels", said + there)
        m.turn_off()
    with c.start(record=True) as m:
        listed = c.look(m, "two")
        check(c.started_from(m, listed, "Sona"), 'it is started from "Sona" on the firmware\'s list', listed)
        check(m.run(OTHERS)[1] == others, "Windows and Ubuntu have their files as they were")
        code, said = m.run(BREAK + FORGET)
        check(code == 0 and "Sona" not in m.run("efibootmgr")[1],
              "(its kernel is broken now, and the firmware's list is empty)", said)
        m.turn_off()
        wav = m.wav
    count = machine.beeps(wav, 1 / 8)
    check(count == 1, f"the menu beeps once (heard: {count})")
    with c.start() as m:
        listed = c.look(m, "one")
        check("bad shim lock signature" in m.serial(), "that was because GRUB refused the broken kernel")
        check(re.search(r"^Boot\w+\*? Sona\t.*sona.shimx64.efi", listed, re.M)
              and re.search(r"^Boot\w+\*? ubuntu\t.*ubuntu.shimx64.efi", listed, re.M),
              "Ubuntu's start file has put Sona and Ubuntu on the firmware's list again", listed)
        code, said = m.run(f"{PROFILE}/bin/switch-to-configuration boot && ! grep /broken {MENU}")
        check(code == 0, "the next change mends the menu", said)
        code, said = m.run(ON_THE_LIST)
        check(code == 0, "(Windows is on the firmware's list, last)", said)
        with contextlib.suppress(OSError):
            m.run("systemctl start sona-restart-into-windows")
        m.process.wait(timeout=60)
    windows = r"\EFI\Microsoft\Boot\grubx64.efi"       # what the pretend one says
    with c.start() as m:
        m.wait_for_firmware()
        check('"Windows Boot Manager"' in m.serial() and m.wait_for(windows, limit=30),
              "Restart into Windows has the firmware start it", m.serial())
        # The pretend one gives up, and the firmware goes on with its list.
        check(m.wait_for("Sona, version 2"), "the menu comes")
        m.press("w")
        check(m.wait_for(windows, after="GNU GRUB", limit=30), "W in the menu starts Windows too", m.serial())


def on_and_off(c):
    check = c.check
    with c.start() as m:
        c.look(m, "one", secure_boot=False)
        # NixOS's own menu needs room for the kernels of all versions there.
        m.run("head -c 40M /dev/zero > /boot/full")
        code, said = c.change(m, "regular")
        there, listed = m.run("cd /boot && find . -type f")[1], m.run("efibootmgr")[1]
        check(code != 0 and "No space left" in said and "this one stays" in said,
              "with a full start partition, Secure Boot support can't be turned off, and that is said", said)
        check("nixos" not in there and "systemd" not in there and "Linux Boot Manager" not in listed,
              "nothing of the try is left", there + listed)
        check("\tHD(" in listed and " Sona\t" in listed, "Sona is on the firmware's list", said + listed)
        m.turn_off()
    with c.start() as m:
        listed = c.look(m, "one", secure_boot=False)
        check(c.started_from(m, listed, "Sona"), "it still starts as before", listed)
        m.run("rm /boot/full")
        code, said = c.change(m, "regular")
        check(code == 0, "Secure Boot support is turned off", said)
        there, listed = m.run("cd /boot && find . -type f")[1], m.run("efibootmgr")[1]
        check("sona" not in there and "grub" not in there and "\nBoot" in listed and "Sona" not in listed,
              "nothing of its menu is left", there + listed)
        m.turn_off()
    with c.start() as m:
        listed = c.look(m, "regular", secure_boot=False, kernel=r"[\d.]+")
        check(c.started_from(m, listed, "Linux Boot Manager"), "NixOS's own menu starts it", listed)
        left = m.run("cd /boot && left=$(df --output=avail -B1M . | tail -1) && head -c $((left - 4))M /dev/zero > full"
                     " && df --output=avail -BM . | tail -1")[1].strip()
        code, said = c.change(m, "two")
        check(code == 0, f"with {left}B left on the start partition, Secure Boot support is turned on again", said)
        code, said = m.run("cd /boot/EFI && cmp BOOT/BOOTX64.EFI sona/shimx64.efi && cmp BOOT/grubx64.efi sona/grubx64.efi")
        check(code == 0, "its start files are where the firmware looks when its list is empty, too", said)
        there, listed = m.run("cd /boot && find . -type f")[1], m.run("efibootmgr")[1]
        check("nixos" not in there and "systemd" not in there and "Linux Boot Manager" not in listed,
              "nothing of NixOS's menu is left", there + listed)
        m.turn_off()
    subprocess.run(["virt-fw-vars", "-l", "warning", "--inplace", c.settings, "--set-true", "SecureBootEnable"], check=True)
    with c.start() as m:
        c.look(m, "two")
        shown = m.serial()
        check("Sona, version 1" in shown and "Sona, version 2" not in shown,
              "the menu leaves out the version that can't start with it", shown[-1500:])


def encrypted(c):
    check = c.check
    second = c.folder / "second.qcow2"
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", second, "8G"], check=True)
    c.drives.append(second)
    with c.start() as m:
        c.look(m, "one")
        code, said = m.run(re.sub("LOCKED2?", lambda name: c.versions[name[0].lower()], ENCRYPT), limit=300)
        check(code == 0, "Sona is installed on an encrypted disk", said[-3000:])
        m.turn_off()
    c.drives = [second]
    with c.start() as m:
        listed = c.look(m, "locked", passphrase=PASSPHRASE)
        check(c.started_from(m, listed, "Sona"), 'it is started from "Sona" on the firmware\'s list', listed)
        before = m.run("ls /boot/EFI/sona/kernels")[1].split()
        check(len(before) == 2, "its kernel and initrd are on the start partition", before)
        code, said = c.change(m, "locked2")
        after, room = m.run("ls /boot/EFI/sona/kernels")[1].split(), m.run("df -m /boot")[1]
        check(code == 0 and "room for 1 of the 2 versions" in said, "an update installs, though both don't fit", said + room)
        check(len(after) == 2 and len(set(before + after)) == 3 and c.menu(m)[0] == "Sona, version 2"
              and "Sona, version 1" not in c.menu(m), "it took the place of the one before", (before, after, c.menu(m)))
        m.turn_off()
    with c.start() as m:
        c.look(m, "locked2", passphrase=PASSPHRASE)
        code, said = m.run("cmp /boot/EFI/Microsoft/Boot/fonts <(head -c 32M /dev/zero)")
        check(code == 0, "Windows has its files as they were", said)


MACHINES = {"on": (secure, {}), "off": (on_and_off, {"secure_boot": False}), "encrypted": (encrypted, {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=Path)
    parser.add_argument("out", type=Path, help="a new folder")
    parser.add_argument("names", nargs="*", metavar="NAME", help="only these machines: " + ", ".join(MACHINES))
    options = parser.parse_args()
    if unknown := set(options.names) - set(MACHINES):
        parser.error("no such machine: " + ", ".join(sorted(unknown)))
    machine.with_tools("qemu-system-x86_64", "qemu-img", "virt-fw-vars", "openssl")
    options.out.mkdir()

    def go(name):
        steps, firmware = MACHINES[name]
        with tempfile.TemporaryDirectory(prefix="sb-", dir="/tmp") as folder:
            c = Computer(name, options.disk, Path(folder), options.out, **firmware)
            try:
                steps(c)
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                c.check(False, str(error))
            for file in c.folder.glob(f"{name}-*"):
                shutil.copy(file, options.out)
        print("\n".join(c.lines), flush=True)
        return c.good

    began = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor() as pool:
        good = list(pool.map(go, options.names or MACHINES))
    print(f"{'ALL PASSED' if all(good) else 'FAILED'} ({time.monotonic() - began:.0f} seconds)")
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())

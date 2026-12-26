#!/usr/bin/env python3
"""Installs Sona from the install disc on hidden PCs (machine.py), and looks
and listens what starts from the new disk.

    nix build .#sona-secure-boot-iso -o /tmp/disc
    python3 secure-boot/test-install.py /tmp/disc/iso/sona-secure-boot.iso NEW-FOLDER [KIND ...]

The kinds (left out: all of them):
    new       a PC as sold in 2014, with Secure Boot on. Sona gets the whole
              disk. This one gets Full Sona, the others Minimal Sona, which is
              sooner there.
    windows   the same PC, with a pretend Windows, whose start partition has
              100 MB. Sona comes beside it, on an encrypted partition.
    off       Secure Boot is switched off, and the regular Sona is installed.
              Then support for Secure Boot is turned on in Sona Manager, and
              after a restart Secure Boot itself.
    bios      a PC without UEFI
    kernel    the same, with Ubuntu's kernel chosen in the disc's menu

The disk is divided here, as the installer's pages do it. All that comes after
that is the installer's own code, without its window
(installer/without-window.py). GitHub is cut off, so that it installs the disc's
Sona and not a newer one. What is in this computer's Nix store comes from there
(nix-serve), and the rest from the internet.

In NEW-FOLDER are, for each start, a picture of the screen, the recorded sound
(.wav), what whisper heard in it (.txt), and what the installer said (.log).
"""

import argparse
import concurrent.futures
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

import machine

HERE = Path(__file__).resolve().parent
# The same test of the regular disc, for what the person answered, and for how
# GitHub is cut off.
spec = importlib.util.spec_from_file_location("disc", HERE.parent / "tools/test-install-disc.py")
disc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disc)
UBUNTU, REGULAR = r"\d+\.\d+\.\d+-\d+-generic", r"\d+\.\d+(\.\d+)?"
KINDS = {
    "new": dict(choice="sona"),
    "windows": dict(encrypted=True),
    "off": dict(secure_boot=False),
    "bios": dict(uefi=False),
    "kernel": dict(uefi=False, kernel=UBUNTU),
}
PASSPHRASE = "secret"
# The disk, as the installer's pages leave it: Sona's partition on /mnt, and
# the start partition on /mnt/boot. (As there, "mount" is told what it mounts.
# It can't know that yet of a file system that was made a moment ago.)
DISKS = {
    "new": """
printf 'label: gpt\\nsize=1G, type=U\\ntype=L\\n' | sfdisk -q /dev/sda
udevadm settle
mkfs.vfat -F 32 -n EFI /dev/sda1
mkfs.ext4 -q /dev/sda2
mount -t ext4 /dev/sda2 /mnt
mount --mkdir -t vfat -o umask=0077 /dev/sda1 /mnt/boot
""",
    # A file that Microsoft signed is in place of Windows: shim, from the disc.
    # The firmware starts it first.
    "windows": f"""
printf 'label: gpt\\nsize=100M, type=U\\nsize=16M, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE\\nsize=1G, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7\\ntype=L\\n' | sfdisk -q /dev/sda
udevadm settle
mkfs.vfat -F 32 -n SYSTEM /dev/sda1
mount --mkdir -t vfat /dev/sda1 /tmp/start
mkdir -p /tmp/start/EFI/Microsoft/Boot
cp /iso/EFI/BOOT/BOOTX64.EFI /tmp/start/EFI/Microsoft/Boot/bootmgfw.efi
head -c 28M /dev/urandom > /tmp/start/EFI/Microsoft/Boot/fonts
head -c 900M /dev/urandom > /dev/sda3
sha256sum /tmp/start/EFI/Microsoft/Boot/* /dev/sda3 > /tmp/windows
umount /tmp/start
efibootmgr -q -c -d /dev/sda -p 1 -L "Windows Boot Manager" -l '\\EFI\\Microsoft\\Boot\\bootmgfw.efi'
printf {PASSPHRASE} | cryptsetup luksFormat -q --type luks2 /dev/sda4 -
printf {PASSPHRASE} | cryptsetup open /dev/sda4 luks-sona -
mkfs.ext4 -q /dev/mapper/luks-sona
mount -t ext4 /dev/mapper/luks-sona /mnt
mount --mkdir -t vfat -o umask=0077 /dev/sda1 /mnt/boot
""",
    "bios": """
printf 'label: dos\\ntype=83, bootable\\n' | sfdisk -q /dev/sda
udevadm settle
mkfs.ext4 -q /dev/sda1
mount -t ext4 /dev/sda1 /mnt
""",
}
DISKS |= {"off": DISKS["new"], "kernel": DISKS["bios"]}
# Has the pretend Windows everything as it was? From the disk itself, not from
# what Linux still has in memory of it.
WINDOWS = """
sync
echo 3 > /proc/sys/vm/drop_caches
mount -t vfat -o ro /dev/sda1 /tmp/start
wc -l < /tmp/windows
sha256sum -c /tmp/windows
"""
# (pkexec gives the installer a new environment, so Nix gets a new nix.conf.)
INSTALL = """
cat /etc/nix/nix.conf /tmp/store > /tmp/nix.conf
mount --bind /tmp/nix.conf /etc/nix/nix.conf
python=$(sed -n '1s/^#!//p' "$(command -v sona-nixos-install)")
"$python" -I /tmp/without-window.py install \\
  /nix/store/*-calamares-nixos-extensions-*/lib/calamares/modules/nixos/main.py < /tmp/answers.json > /tmp/install.log 2>&1
"""
# As the installer does it at the end.
FINISH = f"""
set -e
nixos-enter --root /mnt -c "echo 'tester:{PASSPHRASE}' | chpasswd"
cat /mnt/etc/nixos/sona-hardware.json || true
umount -R /mnt
if [ -e /dev/mapper/luks-sona ]; then cryptsetup close luks-sona; fi
"""
# The name on the firmware's list of what started this time.
STARTED_BY = r"""
cd /sys/firmware/efi/efivars
number=$(od -An -tx2 -j4 -N2 BootCurrent-* | tr -d ' ' | tr a-f A-F)
tail -c +11 Boot$number-* | tr -d '\0' | grep -ao '^[[:print:]]*' | head -1
"""


def answers(kind, uefi, choice, inside):
    """What the person answered on the installer's pages."""
    def partition(device, **more):
        return {"device": device, "claimed": True, "fs": "ext4", "fsName": "ext4", "mountPoint": "/"} | more
    parts = [partition("/dev/sda2" if uefi else "/dev/sda1")]
    if kind == "windows":
        parts = [partition("/dev/sda4", fsName="luks2", luksMapperName="luks-sona", luksPassphrase=PASSPHRASE,
                           uuid=inside.run("cryptsetup luksUUID /dev/sda4")[1].strip())]
    if uefi:
        parts.append(partition("/dev/sda1", fs="fat32", fsName="fat32", mountPoint="/boot"))
    return disc.ANSWERS | {
        "partitions": parts, "packagechooser_packagechooser": choice,
        "firmwareType": "efi" if uefi else "bios",
        "bootLoader": {"installPath": "/boot" if uefi else "/dev/sda"},
        # So that the test sees when to type the passphrase.
        "also": '\n  boot.kernelParams = [ "console=ttyS0,115200" "console=tty0" ];'
                '\n  boot.consoleLogLevel = pkgs.lib.mkForce 7;' if kind == "windows" else "",
    }


class Computer:
    def __init__(self, kind, folder, iso, port):
        self.kind, self.folder, self.iso, self.port = kind, folder, iso, port
        self.plan = {"uefi": True, "secure_boot": True, "choice": "sona-minimal", "encrypted": False} | KINDS[kind]
        self.uefi, self.secure_boot = self.plan["uefi"], self.plan["uefi"] and self.plan["secure_boot"]
        self.settings = machine.firmware(folder, "2014", secure_boot=self.secure_boot) if self.uefi else None
        self.drive = folder / "disk.qcow2"
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", self.drive, "64G"], check=True)
        self.good, self.recorded = True, []

    def check(self, good, what, more=""):
        self.good = self.good and bool(good)
        print(f"{'ok  ' if good else 'FAIL'} {self.kind}: {what}" + ("" if good or not more else f"\n{more}"), flush=True)
        return good

    def start(self, name, *plugged_in, **options):
        return machine.Machine(self.folder, f"{self.kind}-{name}", [*machine.disk(self.drive, "qcow2"), *plugged_in],
                               settings=self.settings, cpu="Haswell-noTSX" if self.uefi else "Penryn", network=True, **options)

    def install(self):
        with self.start("disc", *machine.stick(self.iso)) as m:
            m.wait_for_firmware()
            if self.plan.get("kernel"):
                # Past "Automatic boot in ...", to the entry of that kernel.
                m.wait_for("Automatic boot in", limit=30)
                m.press("down", "ret", pause=.5)
            m.wait_for_system()
            found = machine.state(m)
            self.check(re.fullmatch(UBUNTU if self.secure_boot or self.plan.get("kernel") else REGULAR, found["Kernel"]),
                       f"the disc runs (kernel {found['Kernel']})")
            code, said = m.run("set -e\n" + DISKS[self.kind], limit=120)
            if code != 0:
                raise RuntimeError("the disk could not be divided: " + said)
            for name, text in {
                "without-window.py": (HERE.parent / "installer/without-window.py").read_text(),
                "answers.json": json.dumps(answers(self.kind, self.uefi, self.plan["choice"], m)),
                "store": f"extra-substituters = http://10.0.2.2:{self.port}?trusted=1&priority=1",
            }.items():
                m.run(f"cat > /tmp/{name} <<'END OF {name}'\n{text}\nEND OF {name}\n")
            if "GITHUB-CUT-OFF" not in m.run(disc.GITHUB)[1]:
                raise RuntimeError("GitHub could not be cut off")
            began = time.monotonic()
            code, _ = m.run(INSTALL, limit=3600)
            minutes = (time.monotonic() - began) / 60
            log = m.run("grep -v 'copying path\\|^SONA-PROGRESS' /tmp/install.log | tail -n 60")[1]
            (self.folder / f"{self.kind}.log").write_text(log)
            if not self.check(code == 0, f"it installs, in {minutes:.0f} minutes", log[-3000:]):
                return False
            code, said = m.run(FINISH)
            self.check(code == 0 and ('"secure-boot": true' in said) == (self.secure_boot or bool(self.plan.get("kernel"))),
                       "the installer noted which kernel the new computer needs", said)
            if self.kind == "windows":
                code, said = m.run(WINDOWS)
                self.check(code == 0 and said.startswith("3\n"), "Windows has everything as it was", said)
            m.turn_off()
        return code == 0

    @contextlib.contextmanager
    def running(self, name, kernel):
        """The new disk, started by itself. It is looked at first, and turned
        off at the end."""
        with self.start(name, record=True) as m:
            m.wait_for_firmware()
            seconds = m.unlock(PASSPHRASE) if self.plan["encrypted"] else m.wait_for_system()
            linda = machine.linda_runs(m, "tester", limit=180)
            found = machine.state(m)
            self.check(re.fullmatch(kernel, found["Kernel"]) and found["Firmware"] == ("UEFI" if self.uefi else "BIOS")
                       and found.get("SecureBoot", "0") == str(int(self.secure_boot))
                       and found["Lockdown"] == ("integrity" if self.secure_boot else "none"),
                       f"it starts from its own disk (kernel {found['Kernel']}, {found['Firmware']}, "
                       f"Secure Boot {'on' if self.secure_boot else 'off'}, {seconds} seconds)", found)
            self.check(found["Desktop"] == "active" and linda, "the desktop and Linda run", found)
            broken = m.run("systemctl --failed --no-legend --plain")[1].strip()
            self.check(not broken, "nothing failed to start", broken)
            if self.uefi:
                by = m.run(STARTED_BY)[1].strip()
                self.check(by == ("Sona" if kernel == UBUNTU else "Linux Boot Manager"), f'the firmware starts it as "{by}"')
            time.sleep(25)      # what she says first
            word = "tour"
            if self.recorded:
                # The welcome tour comes only once. So she reads the main menu:
                # "Programs submenu, P, 1 of 8", and the next ones.
                m.press("meta_l", "down", "down", "down", "esc", pause=4)
                word = "sub-?menu"
            yield m
            m.turn_off()
        self.recorded.append((m.wav, word))

    def listen(self):
        for wav, word in self.recorded:
            said = machine.heard(wav)
            if said is None:
                print(f"     {self.kind}: no whisper model here, so nobody listened", flush=True)
                return
            wav.with_suffix(".txt").write_text(said + "\n")
            self.check(re.search(word, said, re.I), f"Linda is heard ({wav.stem}): {said[:300]}")


def everything(c):
    if not c.install():
        return
    kernel = UBUNTU if c.secure_boot or c.plan.get("kernel") else REGULAR
    with c.running("first", kernel) as m:
        if c.kind == "windows":
            kernels = m.run("ls /boot/EFI/sona/kernels; df -m /boot")[1]
            c.check("bzImage" in kernels and "initrd" in kernels, "its kernel is on the start partition", kernels)
        if c.kind == "off":
            # What Sona Manager's Settings page runs.
            m.run(f"echo 'extra-substituters = http://10.0.2.2:{c.port}?trusted=1&priority=1' > /tmp/nix.conf")
            code, said = m.run("NIX_USER_CONF_FILES=/tmp/nix.conf sona set sona.secureBoot.enable true", limit=1800)
            c.check(code == 0, "Sona Manager turns on support for Secure Boot", said[-3000:])
    if c.kind == "off":
        with c.running("supported", UBUNTU):
            pass
        subprocess.run(["virt-fw-vars", "-l", "warning", "--inplace", c.settings, "--set-true", "SecureBootEnable"],
                       check=True)
        c.secure_boot = True
        with c.running("secure", UBUNTU):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("iso", type=Path)
    parser.add_argument("out", type=Path, help="a new folder")
    parser.add_argument("kinds", nargs="*", metavar="KIND")
    parser.add_argument("--at-once", type=int, default=3, help="how many PCs run at once (4 GB of memory each)")
    options = parser.parse_args()
    if unknown := set(options.kinds) - set(KINDS):
        parser.error("no such kind: " + ", ".join(sorted(unknown)))
    machine.TOOLS["nix-serve"] = "nix-serve-ng"
    machine.with_tools()
    os.environ["SONA_OVMF"] = str(machine.ovmf())
    options.out.mkdir()
    iso = options.iso.resolve(strict=True)
    with socket.socket() as one:
        one.bind(("127.0.0.1", 0))
        port = one.getsockname()[1]

    def go(kind):
        with tempfile.TemporaryDirectory(prefix="sb-", dir="/tmp") as folder:
            c = Computer(kind, Path(folder), iso, port)
            try:
                everything(c)
                c.listen()
            except (OSError, RuntimeError, TimeoutError, subprocess.SubprocessError) as error:
                c.check(False, str(error))
            for file in c.folder.glob(f"{kind}*"):
                shutil.copy(file, options.out)
        return c.good

    began = time.monotonic()
    with open(options.out / "nix-serve", "w") as said, subprocess.Popen(
            ["nix-serve", "--listen", f"127.0.0.1:{port}"], stdin=subprocess.DEVNULL, stdout=said, stderr=said) as store:
        try:
            with concurrent.futures.ThreadPoolExecutor(options.at_once) as pool:
                good = list(pool.map(go, options.kinds or KINDS))
        finally:
            store.terminate()
    print(f"{'ALL PASSED' if all(good) else 'FAILED'} ({(time.monotonic() - began) / 60:.0f} minutes)")
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())

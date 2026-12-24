# checks/inside-drives-vm-test.py: Sona Manager's Drives (Disk Space) for
# drives inside the computer, the part that runs as root (sona drive-use,
# drive-stop, drive-look, drive-erase), on real virtual drives in a virtual
# machine nobody sees, set up like a Sona: Linux 7, NTFS, exFAT and Btrfs.
#
#   - The drive the computer runs from is never erased or used; neither is a
#     part that is open, swap, or part of LVM, nor a Btrfs over two drives; an
#     NTFS drive Windows left hibernated is not opened; a wrong CHECK (the drive's
#     serial number or size, which the window passes on from what it showed)
#     erases nothing.
#   - A drive with photos on it is looked at (read only) and used as it is:
#     it opens at once in /media/Photos, with its files, writable by the
#     person, and nothing on it changed.
#   - Four empty drives are erased and formatted, as ext4, Btrfs, NTFS and
#     exFAT, and each is opened at every start: the person can write in each.
#   - Undo in Recent Changes (sona revert) closes the last one again.
#   - After a restart all the others open by themselves, and a drive that was
#     set up before and is gone now does not stop the start (nofail).
#   - Stop opening it at start closes one, and takes its folder away.
#
# Nothing is built in the machine: nixos-rebuild is a stand-in
# (checks/inside-drives/switch.py) that switches, for real, to a system built
# beforehand through sona-extra.nix from exactly the drives Sona Manager has
# written, or fails if it wrote anything else. The test gives each new drive
# the UUID those systems were built with, after Sona Manager formatted it
# and before Sona Manager opens it. The restart starts the machine on the
# system for the drives Sona Manager left (QEMU_KERNEL_PARAMS, init=).
#
# Run it with:   nix build -L .#sona-inside-drives-test
#
# "machine" and "subtest" are handed to this file by the NixOS test driver.

import json
import os

SONA = "python3 -I -B /etc/sona-tools/sona"
# As Sona Manager's window starts it: through the password window, for the
# person (uid 1000), whose the new drives' files are.
AS_ROOT = "env PKEXEC_UID=1000 " + SONA
PERSON = "su - sona -s /bin/sh -c"
EXPECTED = "/etc/sona-test/expected"
start_all()
machine.wait_for_unit("multi-user.target")


def sh(command):
    return machine.succeed(command)


def fails(command, words):
    out = machine.fail(command)
    assert words in out, (command, out)
    return out


def blkid(dev, what):
    return sh(f"blkid -o value -s {what} {dev} || true").strip()


def drives_written():
    return json.loads(sh("cat /etc/nixos/sona-hardware.json")).get("drives", {})


def expected(step):
    return json.loads(sh(f"cat {EXPECTED}/{step}/sona-hardware.json"))["drives"]


def mounted(folder):
    out = sh(f"findmnt -n -J -o SOURCE,FSTYPE,OPTIONS --mountpoint '{folder}' || true").strip()
    return json.loads(out)["filesystems"][0] if out else None


def person_writes(folder, name):
    machine.succeed(f"{PERSON} 'echo hello > \"{folder}/{name}\"'")
    assert sh(f"cat '{folder}/{name}'").strip() == "hello"
    assert sh(f"stat -c %u '{folder}/{name}'").strip() == "1000", folder


def part(dev):
    return dev + "1"


with subtest("A Sona's setup in /etc/nixos, with one drive set up before that is gone now"):
    sh("mkdir -p /var/lib/sona-test /etc/sona /etc/nixos")
    sh("readlink -f /run/booted-system > /var/lib/sona-test/base")
    sh("echo /etc/nixos#sona > /etc/sona/flake && echo '{}' > /etc/nixos/flake.nix")
    sh(f"cp {EXPECTED}/0/sona-hardware.json /etc/nixos/sona-hardware.json")
    # This machine has no login screen: a Sona that logs in at the text
    # console, so no change of how it logs in waits for a restart.
    sh("""echo '{"sona.textConsoleLogin": {"loc": ["sona", "textConsoleLogin"], "value": true},
      "services.displayManager.autoLogin.enable": {"loc": [], "value": false}}'"""
       " > /etc/nixos/sona-settings.json")
    for dev in ("/dev/vdb", "/dev/vdc", "/dev/vdd", "/dev/vde", "/dev/vdf", "/dev/vdg",
                "/dev/vdh", "/dev/vdi"):
        machine.wait_until_succeeds(f"test -b {dev}", timeout=60)
    out = sh(f"{SONA} drives")
    assert "Not here now: Old Drive" in out and "/media/Old Drive" in out, out
    assert "This computer runs from it." in out, out

with subtest("The drive the computer runs from is never erased, and never used"):
    root = sh("findmnt -n -o SOURCE /").strip()
    disk = "/dev/" + sh(f"lsblk -n -o PKNAME {root}").strip() if sh(
        f"lsblk -n -o TYPE {root}").strip() == "part" else root
    look = sh(f"{AS_ROOT} drive-look {disk}")
    check = json.loads(look.split("Drive: ", 1)[1])["identity"]
    fails(f"{AS_ROOT} drive-erase {disk} ext4 Data {check}", "This computer runs from")
    fails(f"{AS_ROOT} drive-use {root} Root", "runs from")
    sh("test -e /etc/sona/flake")  # still there: nothing was touched

with subtest("Swap, LVM and a part that is open are never erased"):
    sh("echo 'type=linux' | sfdisk -q -X gpt /dev/vdg && udevadm settle")
    check = json.loads(sh(f"{AS_ROOT} drive-look /dev/vdg").split("Drive: ", 1)[1])["identity"]
    sh("mkswap /dev/vdg1 && swapon /dev/vdg1 && udevadm settle")
    fails(f"{AS_ROOT} drive-erase /dev/vdg ext4 Data {check}", "in use as swap")
    sh("swapoff /dev/vdg1 && wipefs -a /dev/vdg1 && pvcreate -q /dev/vdg1 && udevadm settle")
    fails(f"{AS_ROOT} drive-erase /dev/vdg ext4 Data {check}", "part of LVM storage")
    fails(f"{AS_ROOT} drive-use /dev/vdg1 Data", "part of LVM storage")
    sh("pvremove -q /dev/vdg1 && mkfs.ext4 -q /dev/vdg1 && mkdir -p /mnt/x && mount /dev/vdg1 /mnt/x")
    fails(f"{AS_ROOT} drive-erase /dev/vdg ext4 Data {check}", "is open, at /mnt/x")
    sh("umount /mnt/x")
    assert blkid("/dev/vdg1", "TYPE") == "ext4"

with subtest("A drive with a partition table and a file system on it is erased whole"):
    sh("printf 'size=200M,type=linux\\ntype=linux\\n' | sfdisk -q -X gpt /dev/vdg && udevadm settle"
       " && mkfs.ext4 -q /dev/vdg1 && mkfs.vfat /dev/vdg2 && udevadm settle")
    look = sh(f"{AS_ROOT} drive-look /dev/vdg")
    assert "Found vdg1: ext4" in look and "Found vdg2: FAT32" in look, look
    check = json.loads(look.split("Drive: ", 1)[1])["identity"]
    out = sh(f"{AS_ROOT} drive-erase /dev/vdg exfat Old {check}")
    assert "Everything that was on it is gone." in out, out
    sh("udevadm settle")
    assert sh("lsblk -n -l -o NAME /dev/vdg").split() == ["vdg", "vdg1"], sh("lsblk /dev/vdg")
    assert blkid("/dev/vdg1", "TYPE") == "exfat" and blkid("/dev/vdg1", "LABEL") == "Old"
    assert "ext4" not in sh("wipefs -n /dev/vdg1"), "the old ext4 is still there"

with subtest("An NTFS drive Windows left hibernated (Fast Startup) is not opened"):
    sh("mkfs.ntfs -Q -L Win /dev/vdg1 && udevadm settle && mount -t ntfs3 /dev/vdg1 /mnt/x"
       " && printf 'HIBR' > /mnt/x/hiberfil.sys && head -c 4092 /dev/zero >> /mnt/x/hiberfil.sys"
       " && umount /mnt/x")
    fails(f"{AS_ROOT} drive-use /dev/vdg1 Win", "Fast Startup")
    sh("test ! -e /media/Win")
    assert mounted("/media/Win") is None

with subtest("A Btrfs over two drives, not open, is erased from neither"):
    sh("mkfs.btrfs -q -f -d single /dev/vdh /dev/vdi && udevadm settle")
    for disk in ("/dev/vdh", "/dev/vdi"):
        look = sh(f"{AS_ROOT} drive-look {disk}")
        check = json.loads(look.split("Drive: ", 1)[1])["identity"]
        fails(f"{AS_ROOT} drive-erase {disk} ext4 Data {check}", "shares its file system")
    assert blkid("/dev/vdh", "TYPE") == "btrfs" and blkid("/dev/vdi", "TYPE") == "btrfs"

with subtest("A drive with photos on it: looked at, read only, and used as it is"):
    sh("echo 'type=linux' | sfdisk -q -X gpt /dev/vdb && udevadm settle")
    sh("mkfs.ext4 -q -L Photos -U 11111111-2222-4333-8444-555555555551 /dev/vdb1")
    sh("mount /dev/vdb1 /mnt/x && mkdir -p /mnt/x/Pictures /mnt/x/Letters"
       " && echo meow > /mnt/x/Pictures/cat.txt && chown -R 1000:100 /mnt/x && umount /mnt/x")
    sh("udevadm settle")
    before = sh("dumpe2fs -h /dev/vdb1 2>/dev/null | grep -E '^(Mount count|Last write time)'")
    look = sh(f"{AS_ROOT} drive-look /dev/vdb")
    assert "named Photos" in look and "with Letters and Pictures" in look, look
    after = sh("dumpe2fs -h /dev/vdb1 2>/dev/null | grep -E '^(Mount count|Last write time)'")
    assert before == after, ("the look wrote to the drive", before, after)
    sh("test ! -e /media/Photos")
    out = sh(f"{AS_ROOT} drive-use /dev/vdb1 Photos")
    assert "Done. Photos opens at every start now, in the folder /media/Photos" in out, out
    assert "Nothing on it was changed." in out and "Undo is in Recent Changes." in out, out
    assert drives_written() == expected(1), drives_written()
    got = mounted("/media/Photos")
    assert got and got["source"] == "/dev/vdb1" and got["fstype"] == "ext4", got
    assert sh("cat /media/Photos/Pictures/cat.txt").strip() == "meow"
    person_writes("/media/Photos/Pictures", "new.txt")
    assert "nixos-rebuild switch --flake /etc/nixos#sona" in sh("cat /var/log/sona-test-rebuild.log")
    fails(f"{AS_ROOT} drive-use /dev/vdb1 Photos2", "already opens at every start")
    fails(f"{AS_ROOT} drive-erase /dev/vdb ext4 Data x", "vdb1 is open, at /media/Photos.")
    assert "Photos opens at every start" in sh(f"{SONA} changes")

with subtest("A wrong CHECK erases nothing, nor a name that is too long"):
    fails(f"{AS_ROOT} drive-erase /dev/vdc ext4 Data WRONG", "is not the drive that was shown")
    check = json.loads(sh(f"{AS_ROOT} drive-look /dev/vdc").split("Drive: ", 1)[1])["identity"]
    fails(f"{AS_ROOT} drive-erase /dev/vdc ext4 Seventeen_letters {check}", "16 letters")
    fails(f"{AS_ROOT} drive-erase /dev/vdc1 ext4 Data {check}", "not a drive inside")
    assert sh("lsblk -n -o NAME /dev/vdc").split() == ["vdc"], "the drive was changed"

# Each empty drive: erased and formatted by Sona Manager, given the UUID the
# prebuilt systems expect, then opened at every start by Sona Manager.
NEW = [
    ("/dev/vdc", "ext4", "Music", "My Music", "11111111-2222-4333-8444-555555555552",
     "e2fsck -fy {dev} > /dev/null; tune2fs -U {uuid} {dev}", "ext4"),
    ("/dev/vdd", "btrfs", "Backup", "Backup", "11111111-2222-4333-8444-555555555553",
     "echo y | btrfstune -U {uuid} {dev}", "btrfs"),
    ("/dev/vde", "ntfs", "Windows", "Windows", "1122334455667788",
     "ntfslabel --new-serial=1122334455667788 {dev}", "ntfs3"),
    ("/dev/vdf", "exfat", "Share", "Share", "ABCD-1234",
     "tune.exfat -I 0xABCD1234 {dev}", "exfat"),
]
for step, (disk, kind, label, folder, uuid, renumber, opened) in enumerate(NEW, 2):
    with subtest(f"An empty drive, erased and formatted as {kind}, then opened at every start"):
        look = sh(f"{AS_ROOT} drive-look {disk}")
        assert "it is empty" in look, look
        check = json.loads(look.split("Drive: ", 1)[1])["identity"]
        out = sh(f"{AS_ROOT} drive-erase {disk} {kind} {label} {check}")
        assert "Everything that was on it is gone." in out, out
        sh("udevadm settle")
        assert blkid(part(disk), "TYPE") == kind, (kind, blkid(part(disk), "TYPE"))
        assert blkid(part(disk), "LABEL") == label, blkid(part(disk), "LABEL")
        sh(renumber.format(uuid=uuid, dev=part(disk)))
        sh(f"udevadm trigger --action=change --settle {part(disk)}")
        assert blkid(part(disk), "UUID") == uuid, (uuid, blkid(part(disk), "UUID"))
        out = sh(f"{AS_ROOT} drive-use {part(disk)} '{folder}'")
        assert f"opens at every start now, in the folder /media/{folder}" in out, out
        assert drives_written() == expected(step), (step, drives_written())
        got = mounted(f"/media/{folder}")
        assert got and got["source"] == part(disk) and got["fstype"] == opened, got
        person_writes(f"/media/{folder}", "mine.txt")

with subtest("Undo in Recent Changes closes the last drive again"):
    changes = sh(f"{SONA} changes")
    number = next(line.split()[1].rstrip(",") for line in changes.splitlines()
                  if "Share opens at every start" in line)
    out = sh(f"{SONA} revert {number}")
    assert "Went back to before" in out, out
    assert drives_written() == expected(4), drives_written()
    assert mounted("/media/Share") is None, "Share is still open after Undo"
    assert blkid("/dev/vdf1", "TYPE") == "exfat", "Undo changed the drive"

with subtest("After a restart, the drives open by themselves, and a missing one stops nothing"):
    base = sh("cat /var/lib/sona-test/base").strip()
    machine.shutdown()
    os.environ["QEMU_KERNEL_PARAMS"] = f"init={base}/specialisation/drives4/init"
    machine.start()
    machine.wait_for_unit("multi-user.target")
    assert sh("cat /etc/sona-test/sona-hardware.json").strip() == sh(
        f"cat {EXPECTED}/4/sona-hardware.json").strip(), "the machine did not start drives4"
    for disk, kind, label, folder, uuid, renumber, opened in NEW[:3]:
        machine.wait_until_succeeds(f"findmnt --mountpoint '/media/{folder}'", timeout=60)
        assert sh(f"cat '/media/{folder}/mine.txt'").strip() == "hello"
    machine.wait_until_succeeds("findmnt --mountpoint /media/Photos", timeout=60)
    assert sh("cat /media/Photos/Pictures/cat.txt /media/Photos/Pictures/new.txt").split() == [
        "meow", "hello"]
    assert mounted("/media/Share") is None
    assert mounted("/media/Old Drive") is None
    sh("systemctl is-system-running --wait || true")
    out = sh(f"{SONA} drives")
    assert "Not here now: Old Drive" in out and "set up by Sona Manager" in out, out

with subtest("Stop opening it at start closes the drive, and takes its folder away"):
    out = sh(f"{AS_ROOT} drive-stop 1122334455667788")
    assert "Done. Windows doesn't open at start any more." in out, out
    assert drives_written() == expected(3), drives_written()
    assert mounted("/media/Windows") is None
    sh("test ! -e /media/Windows")
    assert blkid("/dev/vde1", "TYPE") == "ntfs", "Stop changed the drive"
    fails(f"{AS_ROOT} drive-stop 1122334455667788", "doesn't open that drive at start")

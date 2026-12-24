# checks/drives-vm-test.py: Sona Manager's Drives (Disk Space), the part
# that runs as root (sona drive-check, drive-repair, drive-format), on real
# drives in a virtual machine nobody sees: a USB stick (QEMU's usb-storage,
# so it is removable as a real one is) and a second drive inside it.
#
#   - The stick's exFAT part is checked, formatted as NTFS, FAT32 and exFAT
#     again with the names given, and checked after each.
#   - A part that is open is never touched; a drive inside the computer is
#     checked and repaired but never formatted; the drive the computer runs
#     from is not one Sona Manager works on; a name that is too long or has
#     odd letters is refused.
#
# Run it with:   nix build -L .#sona-drives-vm-test
#
# "machine" and "subtest" are handed to this file by the NixOS test driver.

stick = machine.state_dir / "stick.img"
with open(stick, "wb") as f:
    f.truncate(256 << 20)

start_all()
machine.wait_for_unit("multi-user.target")
SONA = "python3 -I -B /etc/sona-tools/sona"


def kind(dev):
    return machine.succeed(f"blkid -o value -s TYPE {dev} || true").strip()


def label(dev):
    return machine.succeed(f"blkid -o value -s LABEL {dev} || true").strip()


with subtest("A USB stick and a drive inside the computer, each with a part"):
    machine.wait_until_succeeds("test -b /dev/sda && test -b /dev/vdb", timeout=60)
    info = machine.succeed("lsblk -d -n -o NAME,TRAN,RM /dev/sda")
    assert "usb" in info, info
    machine.succeed("echo 'type=7' | sfdisk -q /dev/sda && echo 'type=7' | sfdisk -q /dev/vdb")
    machine.succeed("udevadm settle")
    machine.succeed("mkfs.exfat -L STICK /dev/sda1 && mkfs.ntfs -Q -L Windows /dev/vdb1")
    machine.succeed("udevadm settle")

with subtest("Check: no problems on a good stick, and its file system is left as it was"):
    out = machine.succeed(f"{SONA} drive-check /dev/sda1")
    assert "No problems found on sda1 (STICK)." in out, out
    assert kind("/dev/sda1") == "exfat" and label("/dev/sda1") == "STICK"

with subtest("An open part is never touched"):
    machine.succeed("mkdir -p /mnt/stick && mount /dev/sda1 /mnt/stick && touch /mnt/stick/photo")
    out = machine.fail(f"{SONA} drive-format /dev/sda1 ntfs PHOTOS")
    assert "still open" in out, out
    machine.succeed("umount /mnt/stick")
    assert kind("/dev/sda1") == "exfat"

with subtest("Format the stick: NTFS, FAT32 and exFAT, with the names given"):
    for fs, name in (("ntfs", "PHOTOS"), ("vfat", "OLDCAMERA"), ("exfat", "MUSIC")):
        out = machine.succeed(f"{SONA} drive-format /dev/sda1 {fs} {name}")
        assert "Formatted sda1 as" in out, out
        machine.succeed("udevadm settle")
        assert kind("/dev/sda1") == fs, (fs, kind("/dev/sda1"))
        assert label("/dev/sda1") == name, (name, label("/dev/sda1"))
        out = machine.succeed(f"{SONA} drive-check /dev/sda1")
        assert "No problems found" in out, out
    # The old file is gone: the stick was really made new.
    machine.succeed("mount /dev/sda1 /mnt/stick && test ! -e /mnt/stick/photo && umount /mnt/stick")

with subtest("A name that is too long, or has odd letters, is refused"):
    out = machine.fail(f"{SONA} drive-format /dev/sda1 vfat TOOLONGFORFAT")
    assert "11 letters" in out, out
    out = machine.fail(f"{SONA} drive-format /dev/sda1 exfat 'a;b'")
    assert "letters, numbers" in out, out
    assert label("/dev/sda1") == "MUSIC"

with subtest("A drive inside the computer: checked and repaired, never formatted"):
    out = machine.succeed(f"{SONA} drive-check /dev/vdb1")
    assert "No problems found on vdb1 (Windows)." in out, out
    out = machine.succeed(f"{SONA} drive-repair /dev/vdb1")
    assert "Repaired vdb1 (Windows)." in out, out
    out = machine.fail(f"{SONA} drive-format /dev/vdb1 exfat X")
    assert "not a USB drive or memory card" in out, out
    assert kind("/dev/vdb1") == "ntfs" and label("/dev/vdb1") == "Windows"

with subtest("The drive the computer runs from is not one Sona Manager works on"):
    root = machine.succeed("findmnt -n -o SOURCE /").strip()
    out = machine.fail(f"{SONA} drive-check {root}")
    assert "not a drive Sona Manager can work on" in out, out
    out = machine.fail(f"{SONA} drive-format {root} exfat X")
    assert "not a drive Sona Manager can work on" in out, out

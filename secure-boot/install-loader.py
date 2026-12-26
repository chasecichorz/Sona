#!/usr/bin/env python3
"""Sona's boot menu for Secure Boot (installed.nix).

    install-loader.py SETTINGS.json SYSTEM   NixOS runs this each time a version
                                             of the system is installed or chosen
    install-loader.py SETTINGS.json --may-go  before NixOS's own menu takes its
                                             place: refuses while Secure Boot is
                                             on, which would not start that one
    install-loader.py SETTINGS.json          takes the menu away again, after
                                             NixOS's own took its place
    install-loader.py SETTINGS.json --stay   or, when NixOS's own could not be put
                                             in place, what there is of that one

On the start partition (the EFI system partition) it keeps:

EFI/sona/   a folder of Sona's own, so that a real Ubuntu on the same computer
            keeps its EFI/ubuntu:
    shimx64.efi, grubx64.efi, mmx64.efi   what Ubuntu signed, unchanged
    BOOTX64.CSV for the start file of another Linux (fbx64.efi): when the
                firmware has forgotten its list, that one lists every system
                with such a file again
    grub.cfg    the menu: the version that was chosen, then the others, newest
                first, then Windows, when it starts from this partition too.
                When the first one can't be started, GRUB starts the next one
                by itself.
    kernels/    only when GRUB can't read Sona's own partition (it is
                encrypted, or on another disk): the kernels and initrds of the
                versions in the menu, as many as fit. Otherwise GRUB takes
                them from Sona's own partition, as Ubuntu's does. Windows
                makes start partitions of 100 MB, too small for two versions.
boot/grub/x86_64-efi/grub.cfg
            leads to that menu. It is the first place where Ubuntu's GRUB
            looks. Without it, GRUB would take the menu of an Ubuntu stick that
            happens to be plugged in.
EFI/BOOT/BOOTX64.EFI
            what firmware starts when it has forgotten its list: shim, with
            GRUB beside it, unless the place belongs to another system.

The firmware's own list gets an entry "Sona".

A version with a kernel that Canonical didn't sign (from before this computer
started with Secure Boot) is in the menu only while Secure Boot is off.

A power cut does no harm: a file is written beside its place and then renamed,
a menu comes after the kernels it names, and before the end of those it names
no more. Only where the start partition has to hold the kernels, and has room
for one version, is there a moment without any.

A version with secrets for its start (boot.initrd.secrets) is not in the menu:
the regular Sona's adds them when it copies the initrd, and this one doesn't.
"""

import contextlib
import dataclasses
import errno
import functools
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

# A path that doesn't begin with a slash is on the start partition.
HOME = "EFI/sona"
KERNELS = HOME + "/kernels"
MENU = HOME + "/grub.cfg"
SHIM = HOME + "/shimx64.efi"
WAY = "boot/grub/x86_64-efi/grub.cfg"
FALLBACK = "EFI/BOOT"
FALLBACK_SHIM = FALLBACK + "/BOOTX64.EFI"
# Shim starts this one instead of GRUB when it is beside it, in FALLBACK.
RELISTS = FALLBACK + "/fbx64.efi"
WINDOWS = "EFI/Microsoft/Boot/bootmgfw.efi"
# The boot menu of the regular Sona: systemd-boot, and what NixOS gives it
# (half written files too).
SYSTEMD_BOOT = "EFI/systemd/systemd-bootx64.efi"
# The version of it before that one, which it keeps, and lists even before
# there is one.
SYSTEMD_BOOT_BEFORE = "EFI/systemd/systemd-boot-fallbackx64.efi"
REGULAR = ("EFI/nixos/*", "loader/entries/nixos-*", "loader/loader.tmp")
# This much stays free on the start partition.
SPARE = 3 << 20
FIRMWARE = "/sys/firmware/efi/efivars"
SECURE_BOOT = "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
UNLISTED = "It still finds Sona by itself if there is no other system."


class Trouble(Exception):
    """Said to the person. The boot menu is as it was."""


@dataclasses.dataclass
class Version:
    title: str
    kernel: str
    initrd: str
    parameters: str
    signed: bool
    secrets: bool

    @property
    def files(self):
        """Their names in KERNELS, and where they are now."""
        return {"-".join(f.split("/")[-2:]): f for f in (self.kernel, self.initrd)}


@dataclasses.dataclass
class Disk:
    """Sona's own file system: its number, where it is mounted, and which of
    its folders is seen there."""
    number: str
    mounted: str
    folder: str

    def path(self, file):
        """Where GRUB finds a file."""
        return os.path.normpath(self.folder + "/" + os.path.relpath(file, self.mounted))


def say(text):
    print(f"Sona's boot menu: {text}", file=sys.stderr, flush=True)


def run(*command):
    return subprocess.run(command, capture_output=True, text=True)


# ----- the versions of the system -----

@functools.cache
def signed(tool, trusted, kernel):
    return run(tool, trusted, kernel).returncode == 0


def versions_in(settings, system, title):
    """A version, and its variants if a person made some (NixOS calls them
    specialisations)."""
    kernel, initrd = (os.path.realpath(f"{system}/{name}") for name in ("kernel", "initrd"))
    if not (os.path.exists(kernel) and os.path.exists(initrd)):
        return []
    with open(f"{system}/kernel-params", encoding="utf-8") as f:
        parameters = f"init={system}/init {f.read().strip()}"
    found = [Version(title, kernel, initrd, parameters,
                     signed(settings["signedBy"], settings["loader"] + "/trusted.pem", kernel),
                     os.path.exists(f"{system}/append-initrd-secrets"))]
    for variant in sorted(glob.glob(f"{system}/specialisation/*")):
        found += versions_in(settings, os.path.realpath(variant), f"{title}, {os.path.basename(variant)}")
    return found


def versions(settings, system):
    """The chosen one first, then the others, newest first."""
    there = []
    for link in glob.glob(settings["profiles"] + "/system-*-link"):
        if number := re.fullmatch(r"system-(\d+)-link", os.path.basename(link)):
            there.append((int(number[1]), link))
    chosen, others = [], []
    for number, link in sorted(there, reverse=True)[:settings["versions"]]:
        day = time.strftime("%Y-%m-%d", time.localtime(os.lstat(link).st_mtime))
        path = os.path.realpath(link)
        found = versions_in(settings, path, f"Sona, version {number} of {day}")
        if path == system and not chosen:
            chosen = found
        else:
            others += found
    # It may be older than those, or a variant of one.
    chosen = chosen or versions_in(settings, system, "Sona")
    if not chosen:
        raise Trouble(f"{system} has no kernel to start.")
    if not chosen[0].signed:
        raise Trouble("the kernel of this version is not signed by Canonical, so it can't start with Secure Boot on. "
                      "Nothing was changed.")
    if chosen[0].secrets:
        raise Trouble("this version needs secrets to start (boot.initrd.secrets), and the menu for Secure Boot can't "
                      "give it any. Nothing was changed.")
    if left_out := [v.title for v in chosen + others if v.secrets]:
        say(f"not in the menu, as they need secrets to start (boot.initrd.secrets): {'; '.join(left_out)}.")
    return [v for v in chosen + others if not v.secrets]


# ----- the menu -----

def quoted(text):
    return "'" + text.replace("'", "'\\''") + "'"


def for_grub(parameters):
    """The kernel's parameters for GRUB, to which signs such as ; and $ mean
    something. It puts quotes of its own around what has a space in it."""
    return " ".join(word if re.fullmatch(r"[\w./:=,@%+-]+", word) else quoted(word.replace('"', ""))
                    for word in re.findall(r'(?:[^\s"]|"[^"]*")+', parameters))


def menu(settings, versions, disk):
    def entry(version):
        if disk:
            root = f"search --no-floppy --set=root --fs-uuid {disk.number}"
            kernel, initrd = disk.path(version.kernel), disk.path(version.initrd)
        else:
            root = "set root=$start"
            kernel, initrd = (f"/{KERNELS}/{name}" for name in version.files)
        return (f"menuentry {quoted(version.title)} {{\n"
                f"  {root}\n"
                f"  linux {kernel} {for_grub(version.parameters)}\n"
                f"  initrd {initrd}\n"
                "}\n")

    startable = [v for v in versions if v.signed]
    older = [v for v in versions if not v.signed]
    text = ("# Written by Sona (secure-boot/install-loader.py) each time a version is\n"
            "# installed or chosen. Changes made here by hand are lost then.\n"
            "set default=0\n")
    if len(startable) > 1:
        text += "# For when the first one can't be started.\nset fallback=1\n"
    text += (f"set timeout={settings['timeout']}\n"
             "terminal_input console\n"
             "terminal_output console\n"
             "set menu_color_normal=cyan/blue\n"
             "set menu_color_highlight=white/blue\n"
             "set start=$root\n"
             "play 480 440 1\n")
    text += "".join(map(entry, startable))
    if older:
        text += ("# From before this computer started with Secure Boot: Canonical didn't\n"
                 "# sign their kernels.\n"
                 'if [ "$lockdown" != y ]; then\n' + "".join(map(entry, older)) + "fi\n")
    return text + (f'if [ -e "($start)/{WINDOWS}" ]; then\n'
                   "menuentry 'Windows' --hotkey=w {\n"
                   "  set root=$start\n"
                   f"  chainloader /{WINDOWS}\n"
                   "}\n"
                   "fi\n"
                   "menuentry \"Settings of this computer's firmware\" {\n"
                   "  fwsetup\n"
                   "}\n")


# ----- files -----

def same(a, b):
    """Whether two files are there and have the same content."""
    try:
        with open(a, "rb") as one, open(b, "rb") as two:
            while (part := one.read(1 << 20)) == two.read(1 << 20):
                if not part:
                    return True
    except OSError:
        pass
    return False


@contextlib.contextmanager
def new_file(path):
    """A file that takes its place only when it is complete on the disk."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path + ".new", "wb") as f:
            yield f
            f.flush()
            os.fsync(f.fileno())
        os.replace(path + ".new", path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(path + ".new")
        raise


def write(path, text, encoding="utf-8"):
    with new_file(path) as f:
        f.write(text.encode(encoding))


def copy(source, path):
    if not same(source, path):
        with open(source, "rb") as f, new_file(path) as new:
            shutil.copyfileobj(f, new, 1 << 20)


def place(path):
    """The file system that a path is in, what it is on, and the disk of that."""
    def ask(*command):
        done = run(*command)
        return next(iter(json.loads(done.stdout).values()))[0] if done.returncode == 0 else {}
    found = ask("findmnt", "-J", "-v", "-o", "FSTYPE,SOURCE,UUID,TARGET,FSROOT", "-T", path)
    return found | ask("lsblk", "-J", "-d", "-o", "TYPE,PKNAME", found.get("source") or "")


def own_disk():
    """Sona's own file system, if GRUB can read it: ext4, on a partition, not
    encrypted, and on the disk that the computer starts from. (Some firmware
    shows GRUB no other disk.)"""
    sona, start = place("/nix/store"), place(os.getcwd())
    if ((sona.get("fstype"), sona.get("type")) == ("ext4", "part") and sona["uuid"]
            and sona["pkname"] == start.get("pkname")):
        return Disk(sona["uuid"], sona["target"], sona["fsroot"])
    return None


# ----- room for the kernels -----

def on_disk(path):
    """What a file takes on the start partition: whole blocks."""
    block = os.statvfs(".").f_frsize
    return -(-os.path.getsize(path) // block) * block


def free():
    about = os.statvfs(".")
    return about.f_bavail * about.f_frsize - SPARE


def in_place(patterns=(KERNELS + "/*", *REGULAR)):
    """The files of Sona's versions on the start partition, the regular
    Sona's too."""
    return [path for pattern in patterns for path in glob.glob(pattern) if os.path.isfile(path)]


def clear(paths):
    """Such files go, and systemd-boot when it has nothing left to start."""
    for path in paths:
        os.remove(path)
    if not glob.glob("loader/entries/*.conf") and not glob.glob("EFI/Linux/*"):
        for path in filter(os.path.exists, (SYSTEMD_BOOT, SYSTEMD_BOOT_BEFORE)):
            os.remove(path)


def fitting(wanted):
    """The versions that fit once the files of the old ones are gone, the first
    ones first, and what they need: {name: file}."""
    room = free() + sum(map(on_disk, in_place()))
    chosen, needed = [], {}
    for version in wanted:
        more = {name: f for name, f in version.files.items() if name not in needed}
        size = sum(map(on_disk, more.values()))
        if size <= room:
            room -= size
            needed |= more
            chosen.append(version)
        elif version is wanted[0]:
            raise Trouble(f"the start partition ({os.getcwd()}) is too small. This version needs {size >> 20} MB "
                          f"there, and there is room for {max(room, 0) >> 20} MB. Nothing was changed.")
    if len(chosen) < len(wanted):
        say(f"the start partition has room for {len(chosen)} of the {len(wanted)} versions.")
    return chosen, needed


# ----- the firmware's list of systems -----

def start_partition():
    """Its disk, its number there, and the name that the list has for it. (Not
    from lsblk: that asks udev, which a new computer doesn't have while it is
    installed.)"""
    here = place(os.getcwd())
    done = run("blkid", "-p", "-o", "export", here.get("source") or "")
    table = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
    # It has the identity of a partition, or that of the whole disk when the
    # table is of the old kind (MBR): what comes before the first "-" in both
    # cases.
    name = table.get("PART_ENTRY_UUID", "").split("-")[0].lstrip("0")
    return f"/dev/{here.get('pkname')}", table.get("PART_ENTRY_NUMBER", ""), name


def listed(settings):
    """The entries of this menu and of the regular Sona's, on this start
    partition: {number: file}. None: there is no list, or it isn't to be
    changed."""
    if not settings["canTouchEfiVariables"] or not os.path.isdir(FIRMWARE):
        return None
    done = run(settings["efibootmgr"])
    *_, name = start_partition()
    if done.returncode != 0 or not name:
        say("the firmware's list of systems can't be read. " + UNLISTED + " " + done.stderr.strip())
        return None
    line = re.compile(r"Boot([0-9A-F]{4})\*? .*?HD\(\d+,\w+,(?:0x)?0*" + name + r"\b.*?\\(EFI\\.*?\.efi)", re.I)
    found = {m[1]: m[2].replace("\\", "/").lower() for m in map(line.match, done.stdout.splitlines()) if m}
    known = {file.lower(): file for file in (SHIM, SYSTEMD_BOOT, SYSTEMD_BOOT_BEFORE)}
    return {n: known[file] for n, file in found.items() if file in known}


def put_on_list(settings, entries):
    if entries is None or SHIM in entries.values():
        return
    entries["the new one"] = SHIM
    disk, number, _ = start_partition()
    done = run(settings["efibootmgr"], "-q", "-c", "-d", disk, "-p", number, "-L", "Sona",
               "-l", "\\" + SHIM.replace("/", "\\"))
    if done.returncode != 0:
        say("the firmware didn't take Sona into its list of systems. " + UNLISTED + " " + done.stderr.strip())


def tidy_list(settings, entries):
    for number, file in list((entries or {}).items()):
        if not os.path.exists(SHIM if file == SHIM else SYSTEMD_BOOT):
            run(settings["efibootmgr"], "-q", "-b", number, "-B")
            del entries[number]


# ----- what the firmware starts -----

def is_systemd_boot(path):
    with open(path, "rb") as f:
        return b"systemd-boot" in f.read()


def fallback_is_ours(loader):
    """Whether what firmware starts when its list is empty is this menu's, or
    may become it. Systemd-boot is the regular Sona's, and Secure Boot would
    refuse it. An Ubuntu on the same computer has the same shim there, but with
    the start file that makes the list anew, or with a GRUB of its own."""
    if not os.path.exists(FALLBACK_SHIM) or is_systemd_boot(FALLBACK_SHIM):
        return True

    def like_ours(path, name):
        return any(same(path, f"{folder}/{name}") for folder in (HOME, loader))
    grub = FALLBACK + "/grubx64.efi"
    return (not os.path.exists(RELISTS) and like_ours(FALLBACK_SHIM, "shimx64.efi")
            and (not os.path.exists(grub) or like_ours(grub, "grubx64.efi")))


def put_grub(loader, folder):
    """What shim starts, before shim itself is there."""
    for name in ("grubx64.efi", "mmx64.efi"):
        copy(f"{loader}/{name}", f"{folder}/{name}")
    if folder == FALLBACK and os.path.exists(RELISTS):
        # From a system whose shim is not there any more.
        os.remove(RELISTS)


# ----- all of it -----

def install(settings, system):
    wanted, needed = versions(settings, os.path.realpath(system)), {}
    disk = own_disk()

    loader = settings["loader"]
    shim, ours = loader + "/shimx64.efi", fallback_is_ours(loader)
    # The own folder comes last each time: while its files are the old ones,
    # what is in the other place can still be told from another system's.
    for folder in (FALLBACK, HOME) if ours else (HOME,):
        put_grub(loader, folder)
    write(HOME + "/BOOTX64.CSV", "shimx64.efi,Sona,,This is the boot entry for Sona\n", "utf-16-le")
    write(WAY, f"# Written by Sona, whose menu is on this partition too.\nsource /{MENU}\n")

    if not disk:
        wanted, needed = fitting(wanted)
    entries = listed(settings)

    def lead_here(versions):
        """The menu with these versions, then what the firmware starts, then
        the end of all that isn't needed any more."""
        # GRUB doesn't see what is only in ext4's journal so far.
        os.sync()
        write(MENU, menu(settings, versions, disk))
        if ours:
            copy(shim, FALLBACK_SHIM)
        copy(shim, SHIM)
        put_on_list(settings, entries)
        os.sync()
        clear(set(in_place()) - {f"{KERNELS}/{name}" for name in needed})
        tidy_list(settings, entries)

    missing = {name: f for name, f in needed.items() if not same(f, f"{KERNELS}/{name}")}
    if sum(map(on_disk, missing.values())) > free():
        # The old versions have to make room first.
        lead_here([v for v in wanted if not set(v.files) & set(missing)])
    for name, source in missing.items():
        copy(source, f"{KERNELS}/{name}")
    lead_here(wanted)
    os.sync()


def may_go():
    with contextlib.suppress(OSError), open(f"{FIRMWARE}/{SECURE_BOOT}", "rb") as f:
        if f.read()[4:] == b"\1":
            raise Trouble("Secure Boot is on in the computer's firmware, and this version of the system has no support "
                          "for it. The computer would not start any more. Nothing was changed. Switch Secure Boot off "
                          "in the settings of the firmware first.")


def take_away(settings):
    ours = not os.path.exists(RELISTS) and same(FALLBACK + "/grubx64.efi", HOME + "/grubx64.efi")
    for name in ("grubx64.efi", "mmx64.efi"):
        if ours and same(f"{FALLBACK}/{name}", f"{HOME}/{name}"):
            os.remove(f"{FALLBACK}/{name}")
    shutil.rmtree(HOME)
    with contextlib.suppress(OSError):
        os.remove(WAY)
        os.removedirs(os.path.dirname(WAY))
    tidy_list(settings, listed(settings))
    os.sync()


def stay(settings):
    # First, as these may have filled the partition.
    clear(in_place(REGULAR))
    if fallback_is_ours(HOME):
        put_grub(HOME, FALLBACK)
        copy(SHIM, FALLBACK_SHIM)
    entries = listed(settings)
    tidy_list(settings, entries)
    put_on_list(settings, entries)
    if entries and SYSTEMD_BOOT in entries.values():
        # It has other systems to start, but NixOS's tool has put it first.
        order = re.search(r"^BootOrder: (.*)", run(settings["efibootmgr"]).stdout, re.M)[1].split(",")
        mine = [n for n in order if entries.get(n) == SHIM]
        run(settings["efibootmgr"], "-q", "-o", ",".join(mine + [n for n in order if n not in mine]))
    os.sync()
    say("NixOS's own boot menu could not be put in place, so this one stays, and the computer starts as before. "
        f"Often the start partition ({settings['esp']}) is too small for the other one: it keeps a kernel there for "
        "each version of the system.")


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        settings = json.load(f)
    os.chdir(settings["esp"])
    try:
        if not (os.path.ismount(".") or os.path.isdir("EFI")):
            raise Trouble(f"{settings['esp']} is not a start partition.")
        if sys.argv[2:] == ["--may-go"]:
            may_go()
        elif sys.argv[2:] == ["--stay"]:
            stay(settings)
        elif len(sys.argv) > 2:
            install(settings, sys.argv[2])
        else:
            take_away(settings)
    except Trouble as trouble:
        say(str(trouble))
        return 1
    except OSError as fault:
        if fault.errno != errno.ENOSPC:
            raise
        say(f"the start partition ({settings['esp']}) is full.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

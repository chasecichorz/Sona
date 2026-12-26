#!/usr/bin/env python3
"""checks/secure-boot-menu-test.py [SONA-FOLDER [GRUB-SCRIPT-CHECK]]

The boot menu of a Sona with Secure Boot (secure-boot/install-loader.py), on
made-up computers in a temporary folder: which versions are in the menu, that
other systems keep their files, that small start partitions are enough, and
that a power cut, after any step, leaves a computer that starts. And how the
desktop restarts into Windows there. The disks, the firmware's list and the
check of the signatures are stand-ins. (With the real
ones, in hidden machines: secure-boot/test-installed.py.)"""

import contextlib
import errno
import glob
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest.mock

TOP = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRUB_CHECK = sys.argv[2] if len(sys.argv) > 2 else shutil.which("grub-script-check")
spec = importlib.util.spec_from_file_location("menu", os.path.join(TOP, "secure-boot", "install-loader.py"))
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)
FOLDER = tempfile.TemporaryDirectory(prefix="sona-menu-")       # gone when the test ends
START = os.getcwd()
MENU = "source /EFI/sona/grub.cfg"
MB = 1 << 20
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or more == "" else f": {more}"))
    if not ok:
        failures.append(what)


class PowerCut(Exception):
    pass


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())


def get(path):
    try:
        with open(path, "rb") as f:
            return f.read().decode()
    except OSError:
        return None


class Computer:
    """A made-up computer. Everything of it is in a folder: its start partition
    (esp), and Sona's own (root), with the store in it."""

    def __init__(self, *, encrypted=False, room=1024 * MB, table="gpt", other_disk=False, sizes=(0, 0, 0)):
        self.home = tempfile.mkdtemp(dir=FOLDER.name)
        self.esp, self.root = self.home + "/esp", self.home + "/root"
        self.store = self.root + "/nix/store"
        self.room, self.encrypted, self.other_disk = room, encrypted, other_disk
        self.partition = "0a1b2c3d-1111-2222-3333-444455556666" if table == "gpt" else "0a1b2c3d-01"
        self.list = {}              # the firmware's: {number: (name, partition, file)}
        self.order = []
        self.number = self.steps = 0
        self.cut_after = None
        self.refuses = False        # the firmware takes nothing new into its list
        self.most = 0
        # What kind each partition of the disk is.
        self.kinds = ["C12A7328-F81F-11D2-BA4B-00A0C93EC93B", "0FC63DAF-8483-4772-8E79-3D69D8477DE4"]
        os.makedirs(self.esp + "/EFI")
        for name, size in zip(("shimx64.efi", "grubx64.efi", "mmx64.efi"), sizes):
            put(f"{self.home}/ubuntu/{name}", (name + " of Ubuntu").ljust(size))
        self.settings = {
            "esp": self.esp, "loader": self.home + "/ubuntu", "signedBy": "signed-by", "efibootmgr": "efibootmgr",
            "profiles": self.home + "/profiles", "versions": 10, "timeout": 5, "canTouchEfiVariables": True}

    # ----- versions of Sona -----

    def build(self, name, *, signed=True, kernel=None, size=(0, 0), parameters="quiet", variants=(), secrets=False):
        """A version of the system in the store."""
        kernel = kernel or name
        put(f"{self.store}/{kernel}-linux/bzImage", (f"{'signed' if signed else 'other'} kernel {kernel}").ljust(size[0]))
        put(f"{self.store}/{name}-initrd/initrd", f"initrd {name}".ljust(size[1]))
        system = f"{self.store}/{name}-system"
        put(system + "/kernel-params", parameters)
        os.symlink(f"{self.store}/{kernel}-linux/bzImage", system + "/kernel")
        os.symlink(f"{self.store}/{name}-initrd/initrd", system + "/initrd")
        if secrets:
            put(system + "/append-initrd-secrets", "#!/bin/sh")
        for variant in variants:
            os.makedirs(system + "/specialisation", exist_ok=True)
            os.symlink(self.build(f"{name}{variant}", signed=signed), f"{system}/specialisation/{variant}")
        return system

    def add(self, system):
        """As an update does: it becomes the newest version."""
        self.number += 1
        os.makedirs(self.settings["profiles"], exist_ok=True)
        os.symlink(system, f"{self.settings['profiles']}/system-{self.number}-link")
        return system

    def install(self, system=None, cut_after=None):
        """What NixOS does: (exit code, what it said). system may be
        "--may-go" or "--stay", too."""
        said = io.StringIO()
        self.steps, self.cut_after = 0, cut_after
        put(self.home + "/settings.json", json.dumps(self.settings))
        program.signed.cache_clear()
        with standing_in(self), contextlib.redirect_stderr(said):
            sys.argv = ["install-loader.py", self.home + "/settings.json"] + ([system] if system else [])
            try:
                code = program.main()
            finally:
                os.chdir(START)
        return code, said.getvalue()

    # ----- the stand-ins -----

    def run(self, *command):
        def done(text="", code=0):
            return types.SimpleNamespace(returncode=code, stdout=text, stderr="")
        tool, *rest = command
        if tool == "signed-by":
            return done(code=0 if get(rest[1]).startswith("signed") else 1)
        if tool == "findmnt":
            if rest[-1] == "/nix/store":
                fs = {"fstype": "ext4", "source": "/dev/mapper/sona" if self.encrypted else "/dev/sda2",
                      "uuid": "its-number", "target": self.store, "fsroot": "/nix/store"}
            else:
                assert rest[-1] == os.path.realpath(self.esp), rest
                fs = {"fstype": "vfat", "source": "/dev/sda1", "uuid": "1234-ABCD", "target": self.esp, "fsroot": "/"}
            return done(json.dumps({"filesystems": [fs]}))
        if tool == "lsblk":
            assert rest[3] == "TYPE,PKNAME", "lsblk knows more only where udev runs"
            device = {"/dev/sda1": ("part", "sda"), "/dev/sda2": ("part", "sdb" if self.other_disk else "sda"),
                      "/dev/mapper/sona": ("crypt", "sda2")}[rest[-1]]
            return done(json.dumps({"blockdevices": [dict(zip(("type", "pkname"), device))]}))
        if tool == "sfdisk":
            assert rest == ["-J", "/dev/sda"], rest
            return done(json.dumps({"partitiontable": {"partitions": [{"type": kind} for kind in self.kinds]}}))
        if tool == "blkid":
            assert rest == ["-p", "-o", "export", "/dev/sda1"], rest
            return done(f"DEVNAME=/dev/sda1\nTYPE=vfat\nPART_ENTRY_UUID={self.partition}\nPART_ENTRY_NUMBER=1\n"
                        if self.partition else "", code=0 if self.partition else 2)
        assert tool == "efibootmgr", command
        if "-c" in rest and self.refuses:
            return done(code=5)
        if "-c" in rest:
            number = f"{len(self.list):04X}"
            assert rest[rest.index("-d") + 1] == "/dev/sda" and rest[rest.index("-p") + 1] == "1", rest
            self.list[number] = ("Sona", self.partition, rest[rest.index("-l") + 1])
            self.order.insert(0, number)
            self.step()
        elif "-B" in rest:
            number = rest[rest.index("-b") + 1]
            del self.list[number]
            self.order.remove(number)
            self.step()
        elif "-o" in rest:
            order = rest[rest.index("-o") + 1].split(",")
            assert sorted(order) == sorted(self.order), (order, self.order)
            self.order = order
            self.step()
        else:
            lines = ["BootCurrent: 0000", "BootOrder: " + ",".join(self.order)]
            for number, (name, partition, file) in self.list.items():
                first, _, last = partition.partition("-")
                where = f"GPT,{partition}" if len(last) > 2 else f"MBR,0x{first.lstrip('0')}"
                lines.append(f"Boot{number}* {name}\tHD(1,{where},0x800,0x200000)/{file}")
            return done("\n".join(lines))
        return done()

    def used(self):
        """What is taken of the start partition: whole blocks."""
        return sum(-(-os.path.getsize(os.path.join(d, f)) // 4096) * 4096 for d, _, files in os.walk(self.esp) for f in files)

    def step(self):
        """Something was changed. The power may go now."""
        self.steps += 1
        self.most = max(self.most, self.used())
        if self.steps == self.cut_after:
            raise PowerCut

    # ----- what happens when it is switched on -----

    def menu(self, file="/EFI/sona/grub.cfg", secure_boot=True):
        """The entries that GRUB shows: [(title, kernel, initrd, parameters)]."""
        shown, skip, title, there = [], [], None, {}
        for line in (get(self.esp + file) or "").splitlines():
            words = line.split()
            if line.startswith("if "):
                skip.append(secure_boot if "$lockdown" in line else not os.path.exists(
                    self.esp + re.search(r"\)(.*?)\"", line)[1]))
            elif line == "fi":
                skip.pop()
            elif line.startswith("menuentry "):
                title, there = re.match(r"menuentry (['\"])(.*)\1.*{", line)[2], {}
            elif line == "}" and not any(skip):
                shown.append((title, there.get("linux"), there.get("initrd"), there.get("parameters")))
            elif words and title:
                if words[0] in ("search", "set"):
                    base = self.root if words[0] == "search" else self.esp
                elif words[0] in ("linux", "initrd"):
                    there[words[0]] = base + words[1]
                    if words[0] == "linux":
                        there["parameters"] = line.split(None, 2)[2]
        return shown

    def starts(self, secure_boot=True):
        """What starts by itself: from the firmware's list, the first that is
        there. GRUB doesn't go back to the list when it finds nothing."""
        def grub(folder):
            if folder == "/EFI/BOOT" and os.path.exists(f"{self.esp}{folder}/fbx64.efi"):
                return "every system that has a BOOTX64.CSV is listed again"
            text = get(f"{self.esp}/{folder}/grubx64.efi") or ""
            if text == TRIALS_GRUB:
                there = re.findall(r"^  (?:linux|initrd) (\S+)", get(self.esp + "/EFI/ubuntu/grub.cfg") or "", re.M)
                return "the trial's menu" if there and all(get(self.esp + file) for file in there) else None
            if not text.startswith("grubx64.efi of Ubuntu"):
                return None
            way = get(self.esp + "/boot/grub/x86_64-efi/grub.cfg") or ""
            for title, kernel, initrd, _ in self.menu(secure_boot=secure_boot)[:2] if MENU in way else []:
                if kernel is None:
                    return title
                text = get(kernel) or ""
                if ("signed" in text or not secure_boot and "other" in text) and (get(initrd) or "").startswith("initrd"):
                    return title
            return "GRUB, which is stuck"

        def regular():
            first = re.findall(r"^default (.*)", get(self.esp + "/loader/loader.conf") or "", re.M)
            for path in sorted(glob.glob(self.esp + "/loader/entries/nixos-*.conf"), reverse=True,
                               key=lambda path: (os.path.basename(path) in first, path)):
                files = re.findall(r"^(?:linux|initrd) (.*)", get(path), re.M)
                if not secure_boot and all(os.path.exists(self.esp + f) for f in files):
                    return "regular " + os.path.basename(path)
            return None

        for file in [self.list[n][2] for n in self.order] + ["\\EFI\\BOOT\\BOOTX64.EFI"]:
            path = file.replace("\\", "/")
            text = get(self.esp + path) or ""
            found = (grub(os.path.dirname(path)) if text.startswith("shim")
                     else regular() if "systemd-boot" in text else text or None)
            if found:
                return found
        return None


@contextlib.contextmanager
def standing_in(computer):
    """The program sees the made-up computer."""
    real = {name: getattr(os, name) for name in ("replace", "remove", "statvfs", "sync", "fsync")}
    old = program.run, program.FIRMWARE

    def then(function):
        def both(*args):
            function(*args)
            # What is beside its place doesn't count yet.
            if not (function is real["remove"] and args[0].endswith(".new")):
                computer.step()
        return both

    def statvfs(_):
        return types.SimpleNamespace(f_frsize=4096, f_bavail=(computer.room - computer.used()) // 4096)

    def fsync(_):
        if statvfs(_).f_bavail < 0:
            raise OSError(errno.ENOSPC, "No space left on device")

    program.run, program.FIRMWARE = computer.run, computer.home
    os.replace, os.remove, os.statvfs, os.sync, os.fsync = then(os.replace), then(os.remove), statvfs, lambda: None, fsync
    try:
        yield
    finally:
        program.run, program.FIRMWARE = old
        for name, function in real.items():
            setattr(os, name, function)


def titles(computer, **how):
    return [re.sub(r" of \d{4}-\d\d-\d\d", "", title) for title, *_ in computer.menu(**how)]


def files(computer, folder=""):
    top = computer.esp + folder
    return sorted(os.path.relpath(os.path.join(d, f), top) for d, _, names in os.walk(top) for f in names)


def regular(computer, *names, updated=False, size=0):
    """With the menu of the regular Sona (systemd-boot), which starts the last
    one of these versions. updated: since then, there was a newer systemd-boot.
    It keeps the one before, and lists that one from the start."""
    put(computer.esp + "/EFI/systemd/systemd-bootx64.efi", "#### LoaderInfo: systemd-boot 260 ####")
    put(computer.esp + "/EFI/BOOT/BOOTX64.EFI", "#### LoaderInfo: systemd-boot 260 ####")
    put(computer.esp + "/loader/loader.conf", f"timeout 5\ndefault nixos-{names[-1]}.conf\n")
    for name in names:
        put(f"{computer.esp}/EFI/nixos/{name}-bzImage.efi", "other kernel".ljust(size))
        put(f"{computer.esp}/loader/entries/nixos-{name}.conf", f"title Sona\nlinux /EFI/nixos/{name}-bzImage.efi")
    if updated:
        put(computer.esp + "/EFI/systemd/systemd-boot-fallbackx64.efi", "#### LoaderInfo: systemd-boot 259 ####")
    computer.list["0000"] = ("Linux Boot Manager", computer.partition, "\\EFI\\systemd\\systemd-bootx64.efi")
    computer.list["0005"] = ("Fallback Linux Boot Manager", computer.partition,
                             "\\EFI\\systemd\\systemd-boot-fallbackx64.efi")
    computer.order[:0] = ["0000", "0005"]


TRIALS_GRUB = "another GRUB of Ubuntu, which looks in EFI/ubuntu"


def trial(computer, *names, size=0):
    """With the menu of the trial that was in Sona from December 20, 2026."""
    menu = ""
    for name in names:
        put(f"{computer.esp}/EFI/sona-secure-boot/{name}-bzImage", "signed kernel".ljust(size))
        put(f"{computer.esp}/EFI/sona-secure-boot/{name}-initrd", "initrd")
        menu += (f"menuentry 'Sona {name}' {{\n  linux /EFI/sona-secure-boot/{name}-bzImage quiet\n"
                 f"  initrd /EFI/sona-secure-boot/{name}-initrd\n}}\n")
    for folder, shim in (("ubuntu", "shimx64.efi"), ("BOOT", "BOOTX64.EFI")):
        for name, text in {shim: get(computer.home + "/ubuntu/shimx64.efi"), "grubx64.efi": TRIALS_GRUB,
                           "mmx64.efi": "mmx64.efi of Ubuntu", "sona-secure-boot": "Sona's"}.items():
            put(f"{computer.esp}/EFI/{folder}/{name}", text)
    put(computer.esp + "/EFI/ubuntu/grub.cfg", "# Written by Sona (secure-boot/install-loader.py)\n" + menu)
    computer.list["0000"] = ("Sona", computer.partition, "\\EFI\\ubuntu\\shimx64.efi")
    computer.order.insert(0, "0000")


FIRMWARE = "Settings of this computer's firmware"
START_FILES = ["EFI/BOOT/BOOTX64.EFI", "EFI/BOOT/grubx64.efi", "EFI/BOOT/mmx64.efi", "EFI/sona/BOOTX64.CSV",
               "EFI/sona/grub.cfg", "EFI/sona/grubx64.efi", "EFI/sona/mmx64.efi", "EFI/sona/shimx64.efi",
               "boot/grub/x86_64-efi/grub.cfg"]

print("A computer that isn't encrypted:")
c = Computer()
one = c.add(c.build("one", parameters='quiet loglevel=4 note="two words" a=$b;c'))
code, said = c.install(one)
check("it installs, and says nothing", (code, said) == (0, ""), said)
check("the menu has the version", titles(c) == ["Sona, version 1", FIRMWARE], titles(c))
check("the start partition has the start files and nothing else", files(c) == START_FILES, files(c))
check("GRUB takes the kernel from Sona's own partition", c.menu()[0][1] == f"{c.root}/nix/store/one-linux/bzImage", c.menu())
check("the parameters are for GRUB", c.menu()[0][3] == f"init={one}/init quiet loglevel=4 'note=two words' 'a=$b;c'",
      c.menu()[0][3])
check("it starts, and by itself when the firmware has forgotten it too",
      c.starts() and c.list["0000"][2] == "\\EFI\\sona\\shimx64.efi")
c.list, c.order = {}, []
check("the firmware's list is mended at the next update", bool(c.starts()) and c.install(one)[0] == 0 and len(c.list) == 1)
two = c.add(c.build("two"))
three = c.add(c.build("three", variants=["loud"]))
c.install(three)
check("after two updates the newest is first, with its variant",
      titles(c) == ["Sona, version 3", "Sona, version 3, loud", "Sona, version 2", "Sona, version 1", FIRMWARE], titles(c))
check("a broken first one is followed by the next by itself", "set fallback=1" in get(c.esp + "/EFI/sona/grub.cfg"))
check("still one entry in the firmware's list", len(c.list) == 1, c.list)
c.install(two)
check("going back puts that version first",
      titles(c) == ["Sona, version 2", "Sona, version 3", "Sona, version 3, loud", "Sona, version 1", FIRMWARE], titles(c))
c.settings["versions"] = 1
c.install(one)
check("one that is older than the menu goes gets in when it is chosen",
      titles(c)[0] == "Sona" and c.menu()[0][3].startswith(f"init={one}/init"), titles(c))
c.settings["versions"] = 10
before = get(c.esp + "/EFI/sona/grub.cfg")
code, said = c.install(c.add(c.build("four", signed=False)))
check("a kernel that isn't signed is refused, and the menu stays",
      code == 1 and "not signed by Canonical" in said and get(c.esp + "/EFI/sona/grub.cfg") == before, said)
c.install(three)
check("as an old version it is there only without Secure Boot",
      "Sona, version 4" not in titles(c) and "Sona, version 4" in titles(c, secure_boot=False), titles(c, secure_boot=False))
if GRUB_CHECK:
    done = subprocess.run([GRUB_CHECK, c.esp + "/EFI/sona/grub.cfg"], capture_output=True, text=True)
    check("GRUB can read it", done.returncode == 0, done.stderr)
c.settings["timeout"] = -1
c.install(three)
check("no limit of time is one that GRUB knows", "set timeout=-1\n" in get(c.esp + "/EFI/sona/grub.cfg"))

print("Beside other systems:")
c = Computer()
others = {"EFI/ubuntu/grub.cfg": "Ubuntu's", "EFI/ubuntu/shimx64.efi": "Ubuntu's own", "EFI/BOOT/BOOTX64.EFI": "Windows",
          "EFI/Microsoft/Boot/bootmgfw.efi": "Windows", "loader/entries/arch.conf": "title Arch",
          "EFI/systemd/systemd-bootx64.efi": "systemd-boot", "boot/grub/grub.cfg": "a stick's"}
for name, text in others.items():
    put(f"{c.esp}/{name}", text)
c.list, c.order = {"0000": ("Windows Boot Manager", c.partition, "\\EFI\\Microsoft\\Boot\\bootmgfw.efi"),
                   "0001": ("Linux Boot Manager", c.partition, "\\EFI\\systemd\\systemd-bootx64.efi")}, ["0000", "0001"]
c.install(c.add(c.build("one")))
check("all their files stay as they are", {n: get(f"{c.esp}/{n}") for n in others} == others)
check("they stay on the firmware's list", {"0000", "0001"} < set(c.list), c.list)
check("Windows is in the menu", titles(c) == ["Sona, version 1", "Windows", FIRMWARE], titles(c))
check("Sona starts first", c.starts().startswith("Sona"), c.starts())

print("Beside a Linux that starts with systemd-boot too, and has its entries on a partition for them:")
for what, sona_was_there in (("Sona is new there", False), ("the regular Sona was there", True)):
    c = Computer()
    c.kinds.append("BC13C2FF-59E6-4262-A352-B275FD6F7172")
    regular(c, "one")
    if not sona_was_there:
        for name in ("EFI/nixos/one-bzImage.efi", "loader/entries/nixos-one.conf"):
            os.remove(f"{c.esp}/{name}")
    c.install(c.add(c.build("one")))
    c.install(c.add(c.build("two")))
    check(f"{what}: systemd-boot stays, and Sona starts first",
          "EFI/systemd/systemd-bootx64.efi" in files(c) and c.starts().startswith("Sona, version 2")
          and [c.list[n][0] for n in c.order] == ["Sona", "Linux Boot Manager", "Fallback Linux Boot Manager"]
          and not glob.glob(c.esp + "/loader/entries/*"), (files(c), c.order, c.list))
c = Computer()
regular(c, "one")
os.remove(c.esp + "/EFI/nixos/one-bzImage.efi")
os.remove(c.esp + "/loader/entries/nixos-one.conf")
c.install(c.add(c.build("one")))
check("one that Sona never used stays, wherever its entries are", "EFI/systemd/systemd-bootx64.efi" in files(c), files(c))

print("Beside an Ubuntu that has the same shim, where the firmware looks when its list is empty:")
SHIM = "shimx64.efi of Ubuntu"
for what, there in {
        "as Ubuntu's installer leaves it": {"BOOTX64.EFI": SHIM, "fbx64.efi": "Ubuntu's", "mmx64.efi": "mmx64.efi of Ubuntu"},
        "with a GRUB of its own": {"BOOTX64.EFI": SHIM, "grubx64.efi": "Ubuntu's", "mmx64.efi": "mmx64.efi of Ubuntu"},
}.items():
    c = Computer()
    for name, text in there.items():
        put(f"{c.esp}/EFI/BOOT/{name}", text)

    def as_it_was(*but):
        return {n: get(f"{c.esp}/EFI/BOOT/{n}") for n in there if n not in but} == {
            n: text for n, text in there.items() if n not in but} and set(files(c, "/EFI/BOOT")) == set(there)
    c.install(c.add(c.build("one")))
    c.install(c.add(c.build("two")))
    check(f"{what}: it stays so, and Sona starts from the list", as_it_was() and c.starts().startswith("Sona, version 2"),
          files(c, "/EFI/BOOT"))
    with open(c.esp + "/EFI/sona/BOOTX64.CSV", encoding="utf-16-le") as f:
        check("Ubuntu's start file, which makes the list anew, finds Sona", f.read().split(",")[:3] == ["shimx64.efi", "Sona", ""])
    # NixOS's own tool puts systemd-boot there, whoever's place it is.
    put(f"{c.esp}/EFI/BOOT/BOOTX64.EFI", "#### LoaderInfo: systemd-boot 260 ####")
    c.install()
    check(f"{what}: what is Ubuntu's stays when Sona's menu goes", as_it_was("BOOTX64.EFI"), files(c, "/EFI/BOOT"))
c = Computer()
regular(c, "one")
put(c.esp + "/EFI/BOOT/fbx64.efi", "Ubuntu's")
c.install(c.add(c.build("one")))
c.list, c.order = {}, []
check("where the regular Sona had taken Ubuntu's place, it stays Sona's", c.starts().startswith("Sona, version 1"), c.starts())
c.install(c.add(c.build("two")))
c.list, c.order = {}, []
check("(after an update too)", c.starts().startswith("Sona, version 2"), c.starts())

print("Versions whose initrd needs secrets (boot.initrd.secrets), which systemd-boot adds when it copies it:")
c = Computer()
c.add(c.build("one", secrets=True))
code, said = c.install(c.add(c.build("two")))
check("an older one is left out, as it would not start, and that is said",
      code == 0 and titles(c, secure_boot=False) == ["Sona, version 2", FIRMWARE] and "version 1" in said, said)
before = get(c.esp + "/EFI/sona/grub.cfg")
code, said = c.install(c.add(c.build("three", secrets=True)))
check("as the new one it is refused, and the menu stays",
      code == 1 and "boot.initrd.secrets" in said and get(c.esp + "/EFI/sona/grub.cfg") == before, said)

print("An encrypted computer, or one with its start partition on another disk:")
for what in ({"encrypted": True}, {"other_disk": True}):
    c = Computer(**what)
    one, two = (c.add(c.build(name)) for name in ("one", "two"))
    c.install(two)
    check("the kernels are on the start partition", files(c, "/EFI/sona/kernels") == [
        "one-initrd-initrd", "one-linux-bzImage", "two-initrd-initrd", "two-linux-bzImage"], files(c, "/EFI/sona/kernels"))
    check("GRUB takes them from there", c.menu()[0][1] == f"{c.esp}/EFI/sona/kernels/two-linux-bzImage", c.menu()[0])
    os.remove(f"{c.settings['profiles']}/system-1-link")
    c.install(two)
    check("those of a version that is gone go", files(c, "/EFI/sona/kernels") == ["two-initrd-initrd", "two-linux-bzImage"],
          files(c, "/EFI/sona/kernels"))

print("A start partition of 100 MB, with 35 MB of Windows on it:")
WINDOWS = {"EFI/Microsoft/Boot/bootmgfw.efi": b"Windows".ljust(35 * MB), "EFI/BOOT/BOOTX64.EFI": "Windows"}
big = {"size": (17 * MB, 37 * MB)}
c = Computer(room=96 * MB)
for name, text in WINDOWS.items():
    put(f"{c.esp}/{name}", text)
c.install(c.add(c.build("one", **big)))
c.install(c.add(c.build("two", **big)))
check("Sona's own partition has room for every version", titles(c)[:2] == ["Sona, version 2", "Sona, version 1"], titles(c))
c = Computer(room=96 * MB, encrypted=True)
for name, text in WINDOWS.items():
    put(f"{c.esp}/{name}", text)
code, said = c.install(c.add(c.build("one", **big)))
check("an encrypted one installs", code == 0 and c.starts().startswith("Sona, version 1"), said)
code, said = c.install(c.add(c.build("two", **big)))
check("it can be updated, with one version in the menu", code == 0 and titles(c)[:2] == ["Sona, version 2", "Windows"], said)
check("it says that there is no room for more", "room for 1 of the 2 versions" in said, said)
check("the start partition was never too full", c.most <= 96 * MB, c.most >> 20)
before = get(c.esp + "/EFI/sona/grub.cfg")
code, said = c.install(c.add(c.build("three", size=(17 * MB, 80 * MB))))
check("one that is too big is refused, and the old one still starts",
      code == 1 and "too small" in said and "40 MB more" in said and get(c.esp + "/EFI/sona/grub.cfg") == before
      and c.starts().startswith("Sona, version 2"), said)

print("From the regular Sona, and back:")
c = Computer()
regular(c, "one", "two", updated=True)
c.add(c.build("one", signed=False))
check("(before, it doesn't start with Secure Boot on)", c.starts(secure_boot=False) and not c.starts())
c.install(c.add(c.build("two")))
check("after, it does", c.starts() == c.menu()[0][0] and titles(c)[0] == "Sona, version 2", c.starts())
check("the old menu is gone, from the firmware's list too",
      files(c) == sorted([*START_FILES, "loader/loader.conf"]) and [e[0] for e in c.list.values()] == ["Sona"],
      (files(c), c.list))
# Before NixOS's own tool puts the old menu back, the wrapper around it asks (installed.nix).
SWITCH = c.home + "/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
put(SWITCH, b"\6\0\0\0\1")
there = files(c)
code, said = c.install("--may-go")
check("with Secure Boot on, this menu may not go: nothing would start any more",
      code == 1 and "would not start" in said and "firmware" in said and files(c) == there, said)
put(SWITCH, b"\6\0\0\0\0")
code, said = c.install("--may-go")
check("with Secure Boot off, it may", code == 0 and not said and files(c) == there, said)
os.remove(SWITCH)
check("so it may when the firmware doesn't say", c.install("--may-go") == (0, "") and files(c) == there)
# NixOS's own tool can fail in the middle: it has put its start files in place
# then, and what it copied has filled the partition.
c.list["0007"] = ("Another one", c.partition, "\\EFI\\other\\start.efi")
c.order.append("0007")
regular(c, "half")
os.rename(c.esp + "/loader/entries/nixos-half.conf", c.esp + "/loader/entries/nixos-half.conf1234.tmp")
put(c.esp + "/loader/loader.tmp", "")
check("(NixOS's menu is half done, and first on the firmware's list)", c.list[c.order[0]][0] == "Linux Boot Manager")
c.most, c.room = 0, c.used()
code, said = c.install("--stay")
check("when NixOS's own menu can't be put in place, this one stays, and it says so",
      code == 0 and "stays" in said and c.starts().startswith("Sona, version 2")
      and [f for f in files(c) if f != "loader/loader.conf"] == START_FILES, (said, files(c)))
check("it is first on the firmware's list again, and other systems stay there",
      [c.list[n][0] for n in c.order] == ["Sona", "Another one"], (c.order, c.list))
check("and what filled the partition goes first", c.most < c.room, (c.most, c.room))
put(c.esp + "/loader/entries/arch.conf", "title Arch")
regular(c, "half")
c.install("--stay")
check("so it is when systemd-boot has another system to start",
      [c.list[n][0] for n in c.order] == ["Sona", "Linux Boot Manager", "Fallback Linux Boot Manager", "Another one"]
      and {"loader/entries/arch.conf", "EFI/systemd/systemd-bootx64.efi"} < set(files(c)) and c.starts().startswith("Sona"),
      (c.order, c.list, files(c)))
os.remove(c.esp + "/loader/entries/arch.conf")
for number in ("0000", "0005", "0007"):
    del c.list[number]
    c.order.remove(number)
# What NixOS's own tool does when all goes well, and what the wrapper does next.
regular(c, "three")
code, said = c.install()
check("back again, this menu is gone, from the firmware's list too",
      code == 0 and not [f for f in files(c) if "sona" in f or "grub" in f or "mmx64" in f]
      and [c.list[n][0] for n in c.order] == ["Linux Boot Manager", "Fallback Linux Boot Manager"], (files(c), c.list))
check("the regular Sona starts", c.starts(secure_boot=False) == "regular nixos-three.conf", c.starts(secure_boot=False))

print("From a regular Sona that has filled the start partition:")
START_SIZES = (966768, 2398088, 856280)


def full(*names, left, encrypted=False, size=20 * MB, kernel=0, before=1):
    """Its versions, of this size each, and what is left beside them. kernel:
    the size of the new one. before: how many old versions there are in the
    store, which are of the size that they have on the start partition."""
    computer = Computer(encrypted=encrypted, sizes=START_SIZES)
    regular(computer, *names, size=size)
    computer.room = computer.used() + left
    for number in range(before):
        computer.add(computer.build(f"old{number}", signed=False, size=(size if encrypted else 0, 0)))
    return computer, computer.add(computer.build("new", size=(kernel, 0)))


def start_files_are_there(computer):
    return ([f for f in files(computer) if f != "loader/loader.conf"] == START_FILES
            and get(computer.esp + "/EFI/BOOT/BOOTX64.EFI") == get(computer.home + "/ubuntu/shimx64.efi"))


for what, kind in {
        "by three versions": {"names": ("a1", "a2", "a3"), "left": MB},
        "by one, with room for one of the two copies of the start files": {"names": ("a1",), "left": 9 * MB},
}.items():
    c, system = full(*kind["names"], left=kind["left"])
    code, said = c.install(system)
    check(f"{what}: this menu needs less, and comes all the same",
          code == 0 and start_files_are_there(c) and c.starts().startswith("Sona, version 2"), (said, files(c)))
    check(f"{what}: the start partition was never too full", c.most <= c.room, (c.most, c.room))
c, system = full("a1", left=5 * MB)
there = {f: get(f"{c.esp}/{f}") for f in files(c)}
code, said = c.install(system)
check("by one, with room for no copy at all: refused, and nothing is changed, not even the free room",
      code == 1 and "too small" in said and "Nothing was changed" in said
      and there == {f: get(f"{c.esp}/{f}") for f in files(c)}, (said, files(c)))
c, system = full("a1", left=30 * MB, encrypted=True, kernel=60 * MB)
there = files(c)
code, said = c.install(system)
check("the same when the kernels have to be there, and are too big",
      code == 1 and "too small" in said and files(c) == there, (said, files(c)))

print("From the trial that was in Sona from December 20, 2026:")
for encrypted in (False, True):
    c = Computer(encrypted=encrypted, sizes=START_SIZES)
    trial(c, "a1", "a2", "a3", size=20 * MB)
    c.room = c.used() + 10 * MB
    code, said = c.install(c.add(c.build("one", size=(20 * MB, 0))))
    check(f"its files make room for this menu, {'and its kernels' if encrypted else 'and all of them go'}",
          code == 0 and [f for f in files(c) if "/kernels/" not in f] == START_FILES
          and c.starts().startswith("Sona, version 1"), (said, files(c)))
    check("the firmware's list has one Sona", list(c.list.values()) == [("Sona", c.partition, "\\EFI\\sona\\shimx64.efi")],
          c.list)
    c.list, c.order = {}, []
    check("it starts by itself too", c.starts().startswith("Sona, version 1"), c.starts())

print("Where the firmware takes nothing new into its list, and what it starts by itself is Windows's or Ubuntu's:")
for whose, there in {"Windows": {"BOOTX64.EFI": "Windows"},
                     "Ubuntu": {"BOOTX64.EFI": "shimx64.efi of Ubuntu", "fbx64.efi": "Ubuntu's"}}.items():
    for what, make in {"the regular Sona": lambda c: regular(c, "a1"), "the trial": lambda c: trial(c, "a1")}.items():
        for why in ("it refuses", "the list can't be read"):
            c = Computer()
            make(c)
            shutil.rmtree(c.esp + "/EFI/BOOT")
            for name, text in there.items():
                put(f"{c.esp}/EFI/BOOT/{name}", text)
            before = c.starts(secure_boot=False)
            c.refuses, partition = why == "it refuses", c.partition
            c.partition = partition if c.refuses else None
            system = c.add(c.build("one"))
            code, said = c.install(system)
            check(f"{whose}, {what}, {why}: it says so, and the computer starts as before",
                  code == 1 and "starts as before" in said and before and c.starts(secure_boot=False) == before,
                  (code, said, before, c.starts(secure_boot=False)))
            c.refuses, c.partition = False, partition
            check("and once the firmware takes it, this menu comes",
                  c.install(system)[0] == 0 and c.starts().startswith("Sona, version 1")
                  and [e[2] for e in c.list.values()] == ["\\EFI\\sona\\shimx64.efi"], (c.starts(), c.list))
c = Computer()
c.refuses = True
put(c.esp + "/EFI/BOOT/BOOTX64.EFI", "Windows")
code, said = c.install(c.add(c.build("one")))
check("a new Sona beside Windows is installed all the same, and that is said", code == 0 and "didn't take Sona" in said, said)

print("An Ubuntu that was installed after the trial, over its files:")
c = Computer()
trial(c, "a1")
os.remove(c.esp + "/EFI/BOOT/grubx64.efi")
ubuntus = {"EFI/ubuntu/shimx64.efi": "Ubuntu's own", "EFI/ubuntu/grubx64.efi": "Ubuntu's GRUB",
           "EFI/ubuntu/grub.cfg": "search.fs_uuid 1234 root", "EFI/BOOT/BOOTX64.EFI": "shimx64.efi of Ubuntu",
           "EFI/BOOT/fbx64.efi": "Ubuntu's"}
for name, text in ubuntus.items():
    put(f"{c.esp}/{name}", text)
c.list["0000"] = ("ubuntu", c.partition, "\\EFI\\ubuntu\\shimx64.efi")
c.install(c.add(c.build("one")))
check("it keeps its files and its place on the list, and Sona starts first",
      {n: get(f"{c.esp}/{n}") for n in ubuntus} == ubuntus and "0000" in c.list and c.starts().startswith("Sona, version 1")
      and not glob.glob(c.esp + "/EFI/sona-secure-boot/*"), (files(c), c.list))

print("With the old kind of partition table (MBR), or with a firmware that is not to be touched:")
c = Computer(table="mbr")
one = c.add(c.build("one"))
c.install(one)
c.install(one)
check("the firmware's list has one entry", len(c.list) == 1, c.list)
c = Computer()
c.settings["canTouchEfiVariables"] = False
c.install(c.add(c.build("one")))
check("the firmware's list stays as it is, and it starts all the same", not c.list and c.starts(), c.list)
c = Computer()
c.partition = None
code, said = c.install(c.add(c.build("one")))
check("when the list can't be read, that is said, and it starts all the same",
      code == 0 and said.count("list of systems can't be read") == 1 and c.starts(), said)

print("A power cut after any step:")


GRUBS = {"grubx64.efi": "grubx64.efi", "mmx64.efi": "mmx64.efi"}
STARTS = {"BOOT": {"BOOTX64.EFI": "shimx64.efi", **GRUBS}, "sona": {"shimx64.efi": "shimx64.efi", **GRUBS}}


def cut(what, make, secure_boot=True):
    """make(): a computer, and the version to install on it."""
    computer, system = make()
    computer.install(system)
    steps, bad = computer.steps, []
    for step in range(1, steps):
        computer, system = make()
        with contextlib.suppress(PowerCut):
            computer.install(system, cut_after=step)
        found = computer.starts(secure_boot)
        if not found or "firmware" in found or "stuck" in found:
            bad.append(step)
        elif (computer.install(system)[0] != 0 or not computer.starts(secure_boot).startswith(f"Sona, version {computer.number}")
              or any(get(f"{computer.esp}/EFI/{folder}/{name}") != get(f"{computer.home}/ubuntu/{file}")
                     for folder in ("BOOT", "sona") for name, file in STARTS[folder].items())):
            bad.append(f"{step}, and the next try")
        shutil.rmtree(computer.home)
    check(f"{what} ({steps} steps)", steps > 1 and not bad, bad)


def update(**kind):
    computer = Computer(**kind)
    computer.install(computer.add(computer.build("one")))
    # And Ubuntu's files are new too.
    for name in GRUBS.values():
        put(f"{computer.home}/ubuntu/{name}", name + " of Ubuntu, a newer one")
    put(computer.home + "/ubuntu/shimx64.efi", "shimx64.efi of Ubuntu, a newer one")
    return computer, computer.add(computer.build("two"))


def from_regular(**kind):
    computer = Computer(**kind)
    regular(computer, "one")
    computer.add(computer.build("one", signed=False))
    return computer, computer.add(computer.build("two"))


cut("an update", update)
cut("an update of an encrypted computer", lambda: update(encrypted=True))
cut("from the regular Sona, with Secure Boot off", from_regular, secure_boot=False)
cut("the same on an encrypted computer", lambda: from_regular(encrypted=True), secure_boot=False)
cut("the same with a full start partition", lambda: full("a1", "a2", "a3", left=MB), secure_boot=False)
cut("the same with room for one of the two copies, and hardly more", lambda: full("a1", left=int(7.4 * MB)),
    secure_boot=False)
cut("the same on an encrypted computer, where an older version makes enough room",
    lambda: full("a1", "a2", "a3", left=MB, encrypted=True, kernel=25 * MB), secure_boot=False)


def unlisted(made, touch=False):
    """The same computer with nothing on the firmware's list."""
    computer, system = made
    computer.list, computer.order = {}, []
    computer.settings["canTouchEfiVariables"] = touch
    return computer, system


for left in (1, 10, 30, 100):
    cut(f"the same with old versions as big as the new one, and {left} MB left",
        lambda: full("a1", "a2", "a3", left=left * MB, encrypted=True, kernel=20 * MB, before=3), secure_boot=False)
cut("with nothing on the firmware's list, and room for one of the two copies",
    lambda: unlisted(full("a1", left=int(7.4 * MB))), secure_boot=False)
cut("with nothing on the firmware's list, and a full start partition",
    lambda: unlisted(full("a1", "a2", "a3", left=MB)), secure_boot=False)


def from_trial(left=100 * MB, **kind):
    computer = Computer(sizes=START_SIZES, **kind)
    trial(computer, "a1", "a2", size=20 * MB)
    computer.room = computer.used() + left
    size = (20 * MB if kind else 0, 0)
    computer.add(computer.build("one", size=size))
    return computer, computer.add(computer.build("two", size=size))


cut("from the trial", from_trial)
cut("from the trial, with nothing on the firmware's list", lambda: unlisted(from_trial()))
cut("the same on an encrypted computer with 30 MB left", lambda: from_trial(encrypted=True, left=30 * MB))
cut("the same on an encrypted computer", lambda: from_trial(encrypted=True))
cut("the same with a full start partition", lambda: from_trial(left=8 * MB))

print("Restart into Windows (sona-tools/sona-session):")


def session():
    """The session program, without GTK."""
    for name in ("gi", "gi.repository"):
        sys.modules[name] = unittest.mock.MagicMock()
    path = os.path.join(TOP, "sona-tools", "sona-session")
    spec = importlib.util.spec_from_loader("session", importlib.machinery.SourceFileLoader("session", path))
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


session = session()
session.FIRMWARE = tempfile.mkdtemp(dir=FOLDER.name)
session.WINDOWS_SERVICE = session.FIRMWARE + "/" + os.path.basename(session.WINDOWS_SERVICE)


def variable(name, text):
    put(f"{session.FIRMWARE}/{name}-8be4df61-93ca-11d2-aa0d-00e098032b8c", b"\x07\0\0\0" + text)


def entry(name, file):
    """As the UEFI standard has it: what kind, how long, the name, the place."""
    path = file.encode("utf-16-le") + b"\0\0"
    path = b"\x04\x01\x2a\0" + bytes(38) + b"\x04\x04" + (len(path) + 4).to_bytes(2, "little") + path
    return b"\1\0\0\0" + len(path).to_bytes(2, "little") + name.encode("utf-16-le") + b"\0\0" + path


variable("Boot0000", entry("Sona", "\\EFI\\sona\\shimx64.efi"))
variable("BootOrder", b"\0\0")
check("a computer without Windows doesn't offer it", session.into_windows() is None)
variable("Boot0003", entry("Windows Boot Manager", "\\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI"))
check("nor one with another boot menu, such as Arch's GRUB", session.into_windows() is None)
put(session.WINDOWS_SERVICE, "")
check("with the menu for Secure Boot, the service does it",
      session.into_windows() == ["systemctl", "start", "sona-restart-into-windows.service"], session.into_windows())
put(f"{session.FIRMWARE}/{session.LOADER_ENTRIES}",
    b"\x06\0\0\0" + "nixos-1.conf\0auto-windows\0".encode("utf-16-le"))
check("with systemd-boot, its own entry does",
      session.into_windows() == ["systemctl", "reboot", "--boot-loader-entry=auto-windows"], session.into_windows())

print()
print("FAILED: " + "; ".join(failures) if failures else "All passed.")
sys.exit(1 if failures else 0)

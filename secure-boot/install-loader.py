#!/usr/bin/env python3
"""Sona's boot loader for Secure Boot (installed.nix): NixOS runs this each
time a system is installed or switched to (boot.loader.external).

    install-loader.py SETTINGS.json TOPLEVEL

On the EFI system partition (ESP) it puts:
- EFI/ubuntu/shimx64.efi, mmx64.efi, grubx64.efi: Ubuntu's signed files,
  unchanged. Ubuntu's signed GRUB reads EFI/ubuntu/grub.cfg on the
  partition it started from; that path is inside the signed file, so the
  folder can't be called anything else. A folder EFI/ubuntu that isn't
  Sona's (a real Ubuntu on the same computer) is left alone, and this
  stops and says so.
- EFI/ubuntu/grub.cfg: one entry for each Sona version (system
  generation) whose kernel is signed by Canonical, newest first; the
  version just chosen is the default. Versions with another kernel are
  left out: Secure Boot would refuse them.
- EFI/sona-secure-boot/: those versions' kernels and initrds. Files no
  entry uses any more are deleted.
- EFI/BOOT/BOOTX64.EFI (the firmware's fallback): shim, when the file is
  missing, Sona's, or systemd-boot (which Secure Boot refuses). Anything
  else there (Windows, another system) is left alone.
- a firmware boot entry "Sona", when the firmware may be changed and it
  has none.

Each file is written next to its place and then renamed, so a power cut
leaves the old file or the new one, never half of one.
"""

import json
import os
import re
import shutil
import subprocess
import sys

MARK = "sona-secure-boot"          # in EFI/ubuntu: the folder is Sona's
KERNELS = "EFI/sona-secure-boot"
GUID_VARS = "/sys/firmware/efi/efivars"


def say(text):
    print(f"Sona Secure Boot: {text}", file=sys.stderr, flush=True)


def fail(text):
    say(text)
    sys.exit(1)


def put(src, dest):
    """Copy src to dest unless dest has the same bytes already."""
    if os.path.exists(dest) and same(src, dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".new"
    shutil.copyfile(src, tmp)
    with open(tmp, "rb") as f:
        os.fsync(f.fileno())
    os.replace(tmp, dest)


def write(dest, text):
    tmp = dest + ".new"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, dest)


def same(a, b):
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def generations(profile_dir, limit):
    """(number, toplevel) of each system generation, newest first."""
    found = []
    for name in os.listdir(profile_dir):
        m = re.fullmatch(r"system-(\d+)-link", name)
        if m:
            found.append((int(m.group(1)), os.path.realpath(os.path.join(profile_dir, name))))
    found.sort(reverse=True)
    return found[:limit]


def canonical_signed(sbverify, kernel, cache):
    if kernel not in cache:
        r = subprocess.run([sbverify, "--list", kernel], capture_output=True, text=True)
        cache[kernel] = "Canonical Ltd. Secure Boot Signing" in r.stdout
    return cache[kernel]


def label(toplevel):
    try:
        with open(os.path.join(toplevel, "nixos-version")) as f:
            version = f.read().strip()
    except OSError:
        version = ""
    return version


def grub_quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def entry(title, kernel, initrd, params):
    return (f"menuentry {grub_quote(title)} {{\n"
            f"  linux /{kernel} {params}\n"
            f"  initrd /{initrd}\n"
            "}\n")


def store_name(path):
    """A file name from a store path: its hash and name, without /nix/store."""
    real = os.path.realpath(path)
    parts = real.split("/")
    return "-".join(p for p in parts[3:] if p) if real.startswith("/nix/store/") else None


def is_systemd_boot(path):
    try:
        with open(path, "rb") as f:
            return b"systemd-boot" in f.read()
    except OSError:
        return False


def boot_entry(settings):
    """A firmware entry "Sona" for EFI/ubuntu/shimx64.efi, once."""
    efibootmgr = settings["efibootmgr"]
    r = subprocess.run([efibootmgr], capture_output=True, text=True)
    if r.returncode != 0:
        say("the firmware's boot entries could not be read; the fallback boots it.")
        return
    if re.search(r"^Boot[0-9A-F]{4}\*? Sona\b.*shimx64", r.stdout, re.M | re.I):
        return
    src = subprocess.run(["findmnt", "-n", "-o", "SOURCE", "--target", settings["esp"]],
                         capture_output=True, text=True).stdout.strip()
    disk = subprocess.run(["lsblk", "-n", "-o", "PKNAME", src], capture_output=True,
                          text=True).stdout.strip()
    part = subprocess.run(["lsblk", "-n", "-o", "PARTN", src], capture_output=True,
                          text=True).stdout.strip()
    if not disk or not part.isdigit():
        say(f"the disk of {settings['esp']} was not found; the fallback boots it.")
        return
    r = subprocess.run([efibootmgr, "-q", "-c", "-d", "/dev/" + disk, "-p", part,
                        "-L", "Sona", "-l", "\\EFI\\ubuntu\\shimx64.efi"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        say("the firmware boot entry could not be made; the fallback boots it. " + r.stderr.strip())


def main():
    with open(sys.argv[1]) as f:
        settings = json.load(f)
    toplevel = os.path.realpath(sys.argv[2])
    esp = settings["esp"]
    loader = settings["loader"]
    ubuntu = os.path.join(esp, "EFI/ubuntu")

    if not os.path.isdir(os.path.join(esp, "EFI")) and not os.path.ismount(esp):
        fail(f"{esp} is not the EFI system partition.")
    if os.path.isdir(ubuntu) and not os.path.exists(os.path.join(ubuntu, MARK)) \
            and os.listdir(ubuntu):
        fail(f"{ubuntu} belongs to another system (Ubuntu?). Sona's Secure Boot needs "
             "that folder, so nothing was changed. Turn Sona's Secure Boot off, or "
             "remove the other system's boot files first.")

    # The versions to list: the profile's, and the one being installed
    # (with nixos-install it may not be in a profile yet).
    gens = generations(settings["profiles"], settings["limit"])
    if not any(t == toplevel for _, t in gens):
        gens.insert(0, (None, toplevel))
    default = os.path.realpath(os.path.join(settings["profiles"], "system")) \
        if os.path.exists(os.path.join(settings["profiles"], "system")) else toplevel
    if default not in [t for _, t in gens]:
        default = toplevel

    cache = {}
    entries = []
    files = {}                 # path on the ESP -> file in the store
    for number, top in gens:
        kernel = os.path.join(top, "kernel")
        initrd = os.path.join(top, "initrd")
        if not (os.path.exists(kernel) and os.path.exists(initrd)):
            continue
        if not canonical_signed(settings["sbverify"], kernel, cache):
            if top == toplevel:
                fail("this system's kernel is not Ubuntu's signed kernel, so Secure Boot "
                     "would refuse it. Nothing was changed.")
            continue
        if os.path.exists(os.path.join(top, "append-initrd-secrets")):
            fail("initrd secrets are not supported with Sona's Secure Boot.")
        kname, iname = store_name(kernel), store_name(initrd)
        if not kname or not iname:
            continue
        kpath, ipath = f"{KERNELS}/{kname}", f"{KERNELS}/{iname}"
        files[kpath], files[ipath] = kernel, initrd
        with open(os.path.join(top, "kernel-params")) as f:
            params = f"init={top}/init " + f.read().strip()
        version = label(top)
        title = "Sona" + (f" {version}" if version else "")
        if number is not None:
            title += f", version {number}"
        entries.append((top == default, title, kpath, ipath, params))

    if not entries:
        fail("no Sona version has Ubuntu's signed kernel. Nothing was changed.")

    # Kernels and initrds first, then the menu that names them.
    for rel, src in files.items():
        put(src, os.path.join(esp, rel))

    os.makedirs(ubuntu, exist_ok=True)
    write(os.path.join(ubuntu, MARK),
          "This folder is Sona's Secure Boot boot loader (Ubuntu's signed shim and GRUB).\n")
    for name in ("shimx64.efi", "mmx64.efi", "grubx64.efi"):
        put(os.path.join(loader, name), os.path.join(ubuntu, name))

    entries.sort(key=lambda e: not e[0])      # the default first, the rest newest first
    menu = ["# Written by Sona (secure-boot/install-loader.py). Changes are overwritten.\n",
            f"set timeout={settings['timeout']}\n", "set default=0\n",
            "terminal_output console\n"]
    menu += [entry(title, k, i, p) for _, title, k, i, p in entries]
    write(os.path.join(ubuntu, "grub.cfg"), "".join(menu))

    # Old kernels nobody lists any more.
    folder = os.path.join(esp, KERNELS)
    for name in os.listdir(folder):
        if f"{KERNELS}/{name}" not in files:
            os.remove(os.path.join(folder, name))

    fallback = os.path.join(esp, "EFI/BOOT/BOOTX64.EFI")
    ours = os.path.join(esp, "EFI/BOOT", MARK)
    if not os.path.exists(fallback) or os.path.exists(ours) or is_systemd_boot(fallback):
        put(os.path.join(loader, "shimx64.efi"), fallback)
        put(os.path.join(loader, "mmx64.efi"), os.path.join(esp, "EFI/BOOT/mmx64.efi"))
        put(os.path.join(loader, "grubx64.efi"), os.path.join(esp, "EFI/BOOT/grubx64.efi"))
        write(ours, "EFI/BOOT/BOOTX64.EFI is Sona's (Ubuntu's signed shim).\n")
    else:
        say("EFI/BOOT/BOOTX64.EFI belongs to another system and was left alone.")

    if settings["canTouchEfiVariables"] and os.path.isdir(GUID_VARS):
        boot_entry(settings)
    os.sync()
    say(f"{len(entries)} version(s) in the boot menu.")


if __name__ == "__main__":
    main()

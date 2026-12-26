#!/usr/bin/env python3
"""checks/without-window-test.py MAIN [SONA-FOLDER]

The installer without its window (installer/without-window.py), with the
installer's own code: MAIN is lib/calamares/modules/nixos/main.py of the
disc's calamares-nixos-extensions. The big disc carries what that writes for
the computers in offline-install.nix, and tools/test-install-disc.py installs
with it. So: the settings it writes for a made-up person are those that an
installation writes, and it says when something went wrong. What would touch
a computer (pkexec and what it starts) is a stand-in here."""

import json
import os
import re
import subprocess
import sys
import tempfile

MAIN = os.path.abspath(sys.argv[1])
TOP = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(TOP, "installer", "without-window.py")
FOLDER = tempfile.TemporaryDirectory(prefix="sona-without-")     # gone when the test ends
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


def place(*parts):
    return os.path.join(FOLDER.name, *parts)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def valid(text):
    """Whether Nix can read it."""
    done = subprocess.run(["nix-instantiate", "--store", "dummy://", "--parse", "-"], input=text,
                          capture_output=True, text=True)
    return done.returncode == 0, done.stderr


FORMATS = ("LC_ADDRESS", "LC_IDENTIFICATION", "LC_MEASUREMENT", "LC_MONETARY", "LC_NAME", "LC_NUMERIC",
           "LC_PAPER", "LC_TELEPHONE", "LC_TIME")
DISK = {"mountPoint": "/", "fs": "ext4", "fsName": "ext4", "claimed": True, "device": "/dev/none1", "uuid": "1-2"}
zoe = {
    "username": "zoe", "fullname": 'Zoë "Zo" Małek', "locationRegion": "Europe", "locationZone": "Warsaw",
    "localeConf": {"LANG": "en_GB.UTF-8", **{name: "pl_PL.UTF-8" for name in FORMATS}},
    "keyboardLayout": "pl", "keyboardVariant": "", "keyboardVConsoleKeymap": "pl2",
    "firmwareType": "bios", "bootLoader": {"installPath": "/dev/none"}, "partitions": [DISK],
}
locked = {**zoe, "partitions": [{**DISK, "fsName": "luks2", "luksMapperName": "luks-1-2", "luksPassphrase": "x"}]}

# What the installer starts as administrator. It notes each command.
os.makedirs(place("bin"))
STAND_INS = {
    "pkexec": '''echo "$@" >> "$NOTES"
case $1 in
  nixos-generate-config) mkdir -p "$3/etc/nixos"; echo '{ }' > "$3/etc/nixos/hardware-configuration.nix";;
  sh) echo "$8" > "$5/etc/nixos/sona-programs.json";;
  sona-nixos-install)
    echo "SONA-SAY: This is Sona from today."
    echo "SONA-DONE 0.5"
    [ -z "$TROUBLE" ] || { echo "error: $TROUBLE"; exit 1; };;
esac
''',
    "nixos-version": "echo '26.11.20261223.a70507a (Zokor)'\n",
    "systemd-detect-virt": "echo none; exit 1\n",
}
for name, text in STAND_INS.items():
    with open(place("bin", name), "w") as f:
        f.write("#!/bin/sh\n" + text)
    os.chmod(place("bin", name), 0o755)


def write(computers, to):
    os.makedirs(place(to))
    done = subprocess.run([sys.executable, "-I", PROGRAM, "settings", MAIN, place(to), "26.11.20261223.a70507a (Zokor)"],
                          input=json.dumps(computers), capture_output=True, text=True)
    paths = {name: place(to, name, "etc", "nixos", "configuration.nix") for name in computers}
    return done, {name: read(path) for name, path in paths.items() if os.path.exists(path)}


def install(answers, name, trouble=""):
    root = place(name)
    os.makedirs(os.path.join(root, "etc", "nixos"))
    env = {"PATH": place("bin") + ":" + os.environ["PATH"], "NOTES": place(name + ".notes"), "TROUBLE": trouble}
    done = subprocess.run([sys.executable, "-I", PROGRAM, "install", MAIN], env=env, capture_output=True, text=True,
                          input=json.dumps({**answers, "rootMountPoint": root}))
    return done, read(os.path.join(root, "etc", "nixos", "configuration.nix"))


def without_hardware(text):
    """The computer this runs on may have an NVIDIA card, which an installation finds."""
    return re.sub(r"(  # ===== Sona =====\n.*?\n\n).*?(  # Configure keymap in X11\n)", r"\1\2", text, flags=re.S)


print("The settings of new computers:")
done, written = write({"zoe": {"answers": zoe}, "locked": {"answers": locked}, "guest": {"answers": zoe, "machines": True},
                       "laptop": {"answers": {**zoe, "firmwareType": "efi"}, "laptop": True, "graphics": [
                           ["0x8086", 1, "0000:00:02.0"], ["0x10de", 0x2C04, "0000:01:00.0"]]}}, "computers")
check("they are written", done.returncode == 0 and len(written) == 4, done.stderr)
for name, text in written.items():
    check(f"valid: {name}", *valid(text))
check("with the person's answers", all(words in written["zoe"] for words in (
    'users.users."zoe"', 'Zoë \\"Zo\\" Małek', '"Europe/Warsaw"', 'defaultLocale = "en_GB.UTF-8"',
    'LC_TIME = "pl_PL.UTF-8"', 'layout = "pl"', 'keyMap = "pl2"', 'grub.device = "/dev/none"')), written["zoe"])
check("an encrypted disk", "enableCryptodisk = true" in written["locked"]
      and "enableCryptodisk" not in written["zoe"], written["locked"])
machines = ["virtualisation.vmware.guest.enable", "services.qemuGuest.enable",
            "virtualisation.virtualbox.guest.enable", "virtualisation.hypervGuest.enable"]
check("every virtual machine, each once", all(written["guest"].count(line) == 1 for line in machines), written["guest"])
check("and none on another computer", not any(line in written["zoe"] for line in machines))
check("a laptop with an NVIDIA card, and with UEFI", all(words in written["laptop"] for words in (
    "nvidiaPackages.stable", 'intelBusId = "PCI:0:2:0"', "systemd-boot.enable = true")), written["laptop"])
done, written_none = write({"zoe": {"answers": {**zoe, "localeConf": {"LANG": "en_GB.UTF-8", "LC_TIME": "pl_PL.UTF-8"}}}}, "open")
check("a question without an answer is an error", done.returncode != 0 and "zoe has no answer" in done.stderr
      and "LC_NAME" in done.stderr, done.stderr)

print("An installation:")
done, installed = install(zoe, "disk")
check("it ends well", done.returncode == 0 and "SONA-SAY: Sona is installed." in done.stdout, done.stdout + done.stderr)
check("it writes the same settings", without_hardware(installed) == without_hardware(written["zoe"])
      and "programs" in without_hardware(installed), installed)
notes = read(place("disk.notes"))
check("with the installer's own command", re.search(
    r"^sona-nixos-install .*--root \S+/disk .*--flake \S+/disk/etc/nixos#sona$", notes, re.M), notes)
check("Full Sona", json.loads(read(place("disk", "etc", "nixos", "sona-programs.json")))["base"] == "full")
check("how far it is", re.search(r"^SONA-PROGRESS \d+ 0\.5250$", done.stdout, re.M)
      and re.search(r"^SONA-PROGRESS \d+ 1\.0000$", done.stdout, re.M), done.stdout)
check("and what the new computer gets", "SONA-SAY: This is Sona from today." in done.stdout, done.stdout)
done, installed = install({**zoe, "packagechooser_packagechooser": "sona-minimal",
                           "also": '\n  boot.kernelParams = [ "quiet" ];'}, "minimal")
check("Minimal Sona", json.loads(read(place("minimal", "etc", "nixos", "sona-programs.json")))["base"] == "minimal")
check("with a line of the test's own", valid(installed)[0] and installed.count("boot.kernelParams") == 1, installed)
done, _ = install(zoe, "bad", trouble="the disk is full")
check("trouble is told", done.returncode == 1 and "Sona could not be installed. The reason: the disk is full." in done.stdout,
      done.stdout + done.stderr)

print(f"{len(failures)} failed" if failures else "The installer's own code works without its window.")
sys.exit(1 if failures else 0)

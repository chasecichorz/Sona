#!/usr/bin/env python3
# SONA-STANDIN: logs its name and arguments, changes nothing real.
# checks/manager-no-terminal-test.py's stand-in for every program Sona Manager
# could change something with (flake.nix, the manager-window check links each
# name to this file). Each one writes its name and arguments to
# $STANDIN_CALLS, and some answer the way the real one would.
import json, os, sys
name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
with open(os.environ.get("STANDIN_CALLS") or os.path.join(os.path.dirname(os.path.realpath(sys.argv[0])), "calls"), "a") as f:
    f.write(name + " " + " ".join(args) + "\n")
KIDS_TILES = "kids" in args and args[args.index("kids") + 1:args.index("kids") + 2] == ["tiles"]
if name == "fprintd-verify":
    print("Using device /net/reactivated/Fprint/Device/0")
    print("Verify result: verify-match (done)")
elif name == "fprintd-enroll":
    print("Enroll result: enroll-stage-passed")
    print("Enroll result: enroll-stage-passed")
    print("Enroll result: enroll-completed")
elif name == "sona-sound" and args[:1] in (["follow"], ["ask"]):
    path = os.path.expanduser("~/.config/sona/sound.json")
    try:
        data = json.load(open(path))
    except (OSError, ValueError):
        data = {}
    if args[1:2] in (["on"], ["off"]):
        data[args[0]] = args[1] == "on"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(data, open(path, "w"))
    print("on" if data.get(args[0]) is not False else "off")
elif name == "sona-tray" and args in (["on"], ["off"]):
    print("Programs are offered the system tray." if args == ["on"] else
          "Programs are no longer offered the system tray.")
elif name == "sona-wifi" and args[:1] == ["check"]:
    print("No Wi-Fi drops from 6 GHz in the last hour.")
elif name == "systemctl" and "is-active" in args:
    print("inactive")
    sys.exit(3)
elif name in ("pkexec", "sudo") and KIDS_TILES:
    # "sona kids tiles NAME [save | reset]", which root runs as the child:
    # here the real sona-kids, in the child's made-up home folder.
    import subprocess
    rest = args[args.index("kids") + 2:]
    env = dict(os.environ, HOME=os.path.join(os.environ["STANDIN_KIDS_HOMES"], rest[0]))
    env.pop("XDG_CONFIG_HOME", None)
    got = subprocess.run([os.environ["STANDIN_SONA_KIDS"], "tiles", *rest[1:]], env=env,
                         stdin=sys.stdin, capture_output=True, text=True)
    sys.stdout.write(got.stdout)
    sys.stdout.write(got.stderr)
    sys.exit(got.returncode)
elif name == "lsblk":
    # A USB stick that is open; a drive inside the computer with the system
    # on it and a Windows part beside it; three more drives inside: one
    # with photos on it, one Sona Manager opens at every start (its UUID is
    # in the test's sona-hardware.json), and an empty one.
    print(json.dumps({"blockdevices": [
        {"name": "sda", "path": "/dev/sda", "size": 32000000000, "fstype": None, "label": None,
         "mountpoints": [None], "rm": True, "hotplug": True, "tran": "usb",
         "model": "SanDisk Ultra", "type": "disk", "children": [
             {"name": "sda1", "path": "/dev/sda1", "size": 31999000000, "fstype": "exfat",
              "label": "STICK", "uuid": "1A2B-3C4D", "mountpoints": ["/run/media/tester/STICK"],
              "rm": True, "hotplug": True, "tran": "usb", "model": None, "type": "part"}]},
        {"name": "nvme0n1", "path": "/dev/nvme0n1", "size": 1000204886016, "fstype": None,
         "label": None, "mountpoints": [None], "rm": False, "hotplug": False, "tran": "nvme",
         "model": "WD Green SN3000 1TB", "serial": "2201AB000001", "type": "disk", "children": [
             {"name": "nvme0n1p1", "path": "/dev/nvme0n1p1", "size": 1073741824,
              "fstype": "vfat", "label": None, "uuid": "AAAA-0001", "mountpoints": ["/boot"],
              "type": "part"},
             {"name": "nvme0n1p2", "path": "/dev/nvme0n1p2", "size": 500000000000,
              "fstype": "ext4", "label": None, "uuid": "22222222-0000-4000-8000-000000000002",
              "mountpoints": ["/"], "type": "part", "fsused": 120000000000},
             {"name": "nvme0n1p3", "path": "/dev/nvme0n1p3", "size": 400000000000,
              "fstype": "ntfs", "label": "Windows", "uuid": "33333333AAAA0003",
              "mountpoints": [None], "type": "part"}]},
        {"name": "sdb", "path": "/dev/sdb", "size": 2000398934016, "fstype": None, "label": None,
         "mountpoints": [None], "rm": False, "hotplug": False, "tran": "sata",
         "model": "WDC WD20EZRZ", "serial": "WD-WCC4M0000001", "type": "disk", "children": [
             {"name": "sdb1", "path": "/dev/sdb1", "size": 2000396746752, "fstype": "ext4",
              "label": "Photos", "uuid": "44444444-0000-4000-8000-000000000004",
              "mountpoints": [None], "type": "part"}]},
        {"name": "sdc", "path": "/dev/sdc", "size": 2000398934016, "fstype": None, "label": None,
         "mountpoints": [None], "rm": False, "hotplug": False, "tran": "sata",
         "model": "ST2000DM008", "serial": "ZFL00002", "type": "disk", "children": [
             {"name": "sdc1", "path": "/dev/sdc1", "size": 2000396746752, "fstype": "ntfs",
              "label": "Backup", "uuid": "55555555BBBB0005", "mountpoints": ["/media/Backup"],
              "type": "part", "fsused": 500000000000}]},
        {"name": "sdd", "path": "/dev/sdd", "size": 500107862016, "fstype": None, "label": None,
         "mountpoints": [None], "rm": False, "hotplug": False, "tran": "sata",
         "model": "Samsung SSD 870", "serial": "S6PN0000000006", "type": "disk"},
        {"name": "zram0", "path": "/dev/zram0", "size": 8000000000, "fstype": "swap",
         "label": "zram0", "mountpoints": ["[SWAP]"], "type": "disk"}]}))
elif name == "pkexec" and any(a.startswith("drive") for a in args):
    # "sona drive-check DEVICE" and the others, through the password
    # window; the real ones run ntfsck, fsck, mkfs, mount and sfdisk as root.
    what = next(a for a in args if a.startswith("drive"))
    rest = args[args.index(what) + 1:]
    if what == "drive-check":
        print(f"No problems found on {os.path.basename(rest[0])}.")
    elif what == "drive-repair":
        print(f"Repaired {os.path.basename(rest[0])}.")
    elif what == "drive-use":
        print(f"Done. {rest[1]} opens at every start now, in the folder /media/{rest[1]}.")
    elif what == "drive-stop":
        print(f"Done. {rest[0]} doesn't open at start any more.")
    elif what == "drive-look":
        print("Found sdb1: ext4, named Photos, 1.8 TB, 812.4 GB used, with Pictures and Music.")
        print("Drive: " + json.dumps({"path": rest[0], "identity": "WD-WCC4M0000001-2000398934016",
                                      "busy": "", "parts": [
            {"name": "sdb1", "kind": "ext4", "label": "Photos", "size": 2000396746752,
             "used": 872000000000, "folders": ["Music", "Pictures"], "note": ""}]}))
    elif what == "drive-erase":
        print(f"Erased {rest[0]} and formatted it as {rest[1]}, named {rest[2]}. Everything "
              "that was on it is gone.")
    else:
        print(f"Formatted {os.path.basename(rest[0])} as {rest[1]}, named {rest[2]}. "
              "Everything that was on it is gone.")
elif name == "pkexec" and "user-shell" in args:
    # "sona user-shell NAME SHELL" through the password window; the real one
    # rebuilds the computer.
    who, shell = args[args.index("user-shell") + 1:][:2]
    print(f"{who}'s terminal shell is {shell.capitalize()} now. Terminals opened from now on "
          "start it.")
elif name == "pkexec" and "tailscale-operator" in args:
    print("Done: " + args[-1] + " can sign Tailscale in.")
elif name in ("sudo", "pkexec"):
    print("stand-in: no root here")
    sys.exit(1)
elif name == "tailscale" and args[:1] == ["up"]:
    import time
    print("", flush=True)
    print("To authenticate, visit:", flush=True)
    print("", flush=True)
    print("\thttps://login.tailscale.com/a/1a2b3c4d", flush=True)
    time.sleep(20)
    print("Success.", flush=True)

# checks/hardware-test.py: tests the installer's hardware detection
# (installer/sona-hardware.py) against made-up computers.
#
#     python3 checks/hardware-test.py [FOLDER] [--nix]
#
# FOLDER is the Sona folder (this one if left out). With --nix, every piece
# of configuration.nix the detection writes is also given to Nix to read
# (nix-instantiate --parse), so a piece that isn't valid Nix is caught.
# "nix flake check" runs this with --nix.
#
# Why it matters: what sona-hardware.py writes decides whether a freshly
# installed computer has a picture at all, and whether the install even
# finishes. A blind person can't see a black screen to diagnose it. Each
# made-up computer below is a small copy of the kernel's /sys folder with
# only the files the detection reads.

import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types

args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = os.path.abspath(args[0] if args else os.path.join(os.path.dirname(__file__), ".."))
CHECK_NIX = "--nix" in sys.argv

spec = importlib.util.spec_from_file_location(
    "sona_hardware", os.path.join(ROOT, "installer/sona-hardware.py"))
hw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hw)

# Device ids of real cards.
RTX_5070, RTX_2060, GTX_1650 = 0x2F04, 0x1F08, 0x1F82
GTX_1060, GTX_970, GT_710 = 0x1C03, 0x13C4, 0x128B
INTEL_UHD, AMD_RADEON = 0x9A49, 0x1638


def computer(cards=(), chassis="3", batteries=(), modules=(), network=()):
    """A made-up /sys. cards and network: (vendor, device id, PCI address).
    batteries: (name, type, scope). chassis 3 is a desktop, 10 a notebook."""
    sysfs = tempfile.mkdtemp(prefix="sona-hw-")

    def put(path, text):
        path = os.path.join(sysfs, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text + "\n")

    put("class/dmi/id/chassis_type", chassis)
    os.makedirs(os.path.join(sysfs, "class/power_supply"), exist_ok=True)
    os.makedirs(os.path.join(sysfs, "bus/pci/devices"), exist_ok=True)
    for vendor, device, address in cards:
        put(f"bus/pci/devices/{address}/class", "0x030000")
        put(f"bus/pci/devices/{address}/vendor", vendor)
        put(f"bus/pci/devices/{address}/device", f"0x{device:04x}")
    for vendor, device, address in network:
        put(f"bus/pci/devices/{address}/class", "0x028000")
        put(f"bus/pci/devices/{address}/vendor", vendor)
        put(f"bus/pci/devices/{address}/device", f"0x{device:04x}")
    # Something that is neither, which must be ignored.
    put("bus/pci/devices/0000:00:1f.3/class", "0x040300")
    put("bus/pci/devices/0000:00:1f.3/vendor", hw.INTEL)
    put("bus/pci/devices/0000:00:1f.3/device", "0x7a50")
    for name, kind, scope in batteries:
        put(f"class/power_supply/{name}/type", kind)
        if scope:
            put(f"class/power_supply/{name}/scope", scope)
    for name in modules:
        os.makedirs(os.path.join(sysfs, "module", name), exist_ok=True)
    return sysfs


failures = []
count = 0


def check(name, condition, detail=""):
    global count
    count += 1
    if not condition:
        failures.append(f"{name}: {detail}" if detail else name)


def written(sysfs, vm=""):
    """What the installer would add to configuration.nix."""
    hw.virtual_machine = lambda: vm
    text = hw.sona_hardware(sysfs)
    if CHECK_NIX and text:
        with tempfile.NamedTemporaryFile("w", suffix=".nix", delete=False) as f:
            f.write("{ config, pkgs, ... }:\n{\n" + text + "}\n")
        r = subprocess.run(["nix-instantiate", "--parse", f.name],
                           capture_output=True, text=True)
        check("what was written is valid Nix", r.returncode == 0,
              r.stderr.strip()[-400:] + "\n" + text)
        os.unlink(f.name)
    return text


def found(sysfs, vm="", commands=(), units=()):
    """What Sona Manager's Hardware category would offer to fix."""
    hw.virtual_machine = lambda: vm
    hw.failed_firmware = lambda: []
    return {f["id"]: f for f in hw.findings(sysfs, have_command=lambda c: c in commands,
                                            have_unit=lambda u: u in units)}


NV, IN, AM = hw.NVIDIA, hw.INTEL, hw.AMD

# ----- PCI addresses, as NixOS's PRIME settings want them -----
check("bus id", hw.bus_id("0000:01:00.0") == "PCI:1:0:0", hw.bus_id("0000:01:00.0"))
# The kernel writes hexadecimal; X wants decimal. Bus 0a is 10.
check("bus id is decimal", hw.bus_id("0000:0a:00.0") == "PCI:10:0:0", hw.bus_id("0000:0a:00.0"))
check("bus id, device and function", hw.bus_id("0000:00:1f.3") == "PCI:0:31:3",
      hw.bus_id("0000:00:1f.3"))
check("bus id, second domain", hw.bus_id("0001:02:00.0") == "PCI:2@1:0:0",
      hw.bus_id("0001:02:00.0"))

# ----- Which NVIDIA driver -----
for card, want in [(RTX_5070, ("stable", True)), (RTX_2060, ("stable", True)),
                   (GTX_1650, ("stable", True)), (GTX_1060, ("legacy_580", False)),
                   (GTX_970, ("legacy_580", False)), (GT_710, None)]:
    check(f"driver for card {card:#06x}", hw.nvidia_driver(card) == want,
          str(hw.nvidia_driver(card)))

# ----- A desktop with one new NVIDIA card, its driver running (this ISO) -----
s = computer(cards=[(NV, RTX_5070, "0000:01:00.0")], modules=["nvidia"])
t = written(s)
check("desktop RTX: NVIDIA's driver", 'videoDrivers = [ "nvidia" ]' in t, t)
check("desktop RTX: open modules", "open = true;" in t, t)
check("desktop RTX: current driver", "nvidiaPackages.stable;" in t, t)
check("desktop RTX: no PRIME", "prime" not in t, t)
check("desktop RTX: nothing left to fix", "nvidia" not in found(s))

# ----- A desktop with built-in graphics, an NVIDIA card and a wireless mouse -----
# The mouse reports a battery. It must not turn the desktop into a laptop:
# PRIME there would put the picture on the built-in graphics, and a monitor
# plugged into the NVIDIA card would show nothing.
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0"), (NV, RTX_2060, "0000:01:00.0")],
             batteries=[("hidpp_battery_0", "Battery", "Device")], modules=["nvidia"])
check("desktop with a wireless mouse is not a laptop", not hw.is_laptop(s))
t = written(s)
check("desktop with two graphics chips: NVIDIA's driver", "nvidiaPackages.stable;" in t, t)
check("desktop with two graphics chips: no PRIME", "prime" not in t, t)

# ----- A laptop with Intel and NVIDIA graphics -----
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0"), (NV, RTX_2060, "0000:01:00.0")],
             chassis="10", batteries=[("BAT0", "Battery", "")], modules=["nvidia"])
check("notebook is a laptop", hw.is_laptop(s))
t = written(s)
check("Intel laptop: PRIME offload", "offload.enable = true;" in t, t)
check("Intel laptop: Intel bus id", 'intelBusId = "PCI:0:2:0";' in t, t)
check("Intel laptop: NVIDIA bus id", 'nvidiaBusId = "PCI:1:0:0";' in t, t)
check("Intel laptop: card sleeps when unused", "powerManagement.finegrained = true;" in t, t)

# ----- A laptop with AMD and NVIDIA graphics, whose chassis type says nothing -----
# Only its own battery (no scope, or "System") says it is a laptop.
s = computer(cards=[(AM, AMD_RADEON, "0000:06:00.0"), (NV, GTX_1650, "0000:01:00.0")],
             chassis="1", batteries=[("BAT1", "Battery", "System")], modules=["nvidia"])
check("a computer with its own battery is a laptop", hw.is_laptop(s))
t = written(s)
check("AMD laptop: AMD bus id", 'amdgpuBusId = "PCI:6:0:0";' in t, t)
check("AMD laptop: no Intel bus id", "intelBusId" not in t, t)

# ----- A laptop with only NVIDIA graphics -----
s = computer(cards=[(NV, RTX_2060, "0000:01:00.0")], chassis="10",
             batteries=[("BAT0", "Battery", "")], modules=["nvidia"])
t = written(s)
check("NVIDIA-only laptop: NVIDIA's driver", "nvidiaPackages.stable;" in t, t)
check("NVIDIA-only laptop: no PRIME", "prime" not in t, t)

# ----- A GTX 1060 running on the disc's 580 driver: the installer keeps it -----
# Install discs before December 20, 2026 (mega-hardware.nix) loaded NVIDIA's 580 driver for GTX 900
# and 1000 cards; the new computer gets the same one, with closed modules.
s = computer(cards=[(NV, GTX_1060, "0000:01:00.0")], modules=["nvidia"])
t = written(s)
check("GTX 1060 on the 580 driver: NVIDIA's driver", 'videoDrivers = [ "nvidia" ]' in t, t)
check("GTX 1060 on the 580 driver: the 580 driver", "nvidiaPackages.legacy_580;" in t, t)
check("GTX 1060 on the 580 driver: closed modules", "open = false;" in t, t)
check("GTX 1060 on the 580 driver: nothing left to fix", "nvidia" not in found(s))
# A laptop with a GTX 1050 and Intel graphics: PRIME, but the card can't
# be switched off with closed modules, so no fine-grained power saving.
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0"), (NV, GTX_1060, "0000:01:00.0")],
             chassis="10", batteries=[("BAT0", "Battery", "")], modules=["nvidia"])
t = written(s)
check("Pascal laptop on the 580 driver: the 580 driver", "nvidiaPackages.legacy_580;" in t, t)
check("Pascal laptop on the 580 driver: PRIME offload", "offload.enable = true;" in t, t)
check("Pascal laptop on the 580 driver: no fine-grained power saving",
      "finegrained" not in t, t)

# ----- Which driver the install disc loads at startup -----
for name, cards, want in [
        ("no graphics card at all", [], "none"),
        ("Intel only", [(IN, INTEL_UHD, "0000:00:02.0")], "none"),
        ("AMD only", [(AM, AMD_RADEON, "0000:06:00.0")], "none"),
        ("RTX 5070", [(NV, RTX_5070, "0000:01:00.0")], "stable"),
        ("GTX 1650", [(NV, GTX_1650, "0000:01:00.0")], "stable"),
        ("GTX 1060", [(NV, GTX_1060, "0000:01:00.0")], "legacy_580"),
        ("GTX 970", [(NV, GTX_970, "0000:01:00.0")], "legacy_580"),
        ("GTX 750 Ti (first Maxwell)", [(NV, 0x1380, "0000:01:00.0")], "legacy_580"),
        ("Titan V (Volta)", [(NV, 0x1D81, "0000:01:00.0")], "legacy_580"),
        ("GT 710 (Kepler)", [(NV, GT_710, "0000:01:00.0")], "nouveau"),
        ("Intel laptop with a GTX 1060",
         [(IN, INTEL_UHD, "0000:00:02.0"), (NV, GTX_1060, "0000:01:00.0")], "legacy_580"),
        ("old card first, new card second",
         [(NV, GTX_1060, "0000:01:00.0"), (NV, RTX_5070, "0000:02:00.0")], "stable"),
        ("Kepler first, Pascal second",
         [(NV, GT_710, "0000:01:00.0"), (NV, GTX_970, "0000:02:00.0")], "legacy_580")]:
    s = computer(cards=cards)
    check(f"disc's driver for {name}", hw.live_graphics(s) == want, hw.live_graphics(s))
# A card whose id can't be read counts as the oldest there is.
s = computer(cards=[(NV, GTX_1060, "0000:01:00.0")])
open(os.path.join(s, "bus/pci/devices/0000:01:00.0/device"), "w").close()
check("disc's driver for an NVIDIA card with no readable id", hw.live_graphics(s) == "nouveau",
      hw.live_graphics(s))
check("disc's driver with no /sys", hw.live_graphics("/nonexistent-sona-test") == "none")
# What the disc's startup service runs, as a program of its own.
r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "installer/sona-hardware.py"),
                    "--live-graphics"], capture_output=True, text=True)
check("--live-graphics answers with one word", r.returncode == 0 and
      r.stdout.strip() in ("none", "nouveau", "stable", "legacy_580"), r.stdout + r.stderr)

# ----- A GTX 1060 on nouveau (the 580 driver didn't load): the installer leaves it -----
s = computer(cards=[(NV, GTX_1060, "0000:01:00.0")], modules=["nouveau"])
t = written(s)
check("GTX 1060: installer sets no NVIDIA driver", "videoDrivers" not in t, t)
check("GTX 1060: says where to set it up", "Sona Manager, Hardware" in t, t)
f = found(s)
check("GTX 1060: Hardware offers the 580 driver",
      f.get("nvidia", {}).get("config") == {"nvidia": {"package": "legacy_580", "open": False}},
      str(f.get("nvidia")))

# ----- A new card whose driver did not load on the live system -----
s = computer(cards=[(NV, RTX_5070, "0000:01:00.0")])
t = written(s)
check("driver not loaded: installer sets no NVIDIA driver", "videoDrivers" not in t, t)
f = found(s)
check("driver not loaded: Hardware offers the current driver",
      f.get("nvidia", {}).get("config") == {"nvidia": {"package": "stable", "open": True}},
      str(f.get("nvidia")))

# ----- A laptop the Hardware category sets up later -----
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0"), (NV, GTX_1060, "0000:01:00.0")],
             chassis="9", batteries=[("BAT0", "Battery", "")])
f = found(s)
check("old laptop card: Hardware offers PRIME with the 580 driver",
      f.get("nvidia", {}).get("config") == {"nvidia": {
          "package": "legacy_580", "open": False,
          "prime": {"nvidia": "PCI:1:0:0", "intel": "PCI:0:2:0"}}},
      str(f.get("nvidia")))

# ----- Two NVIDIA cards: the newest decides the driver, wherever it sits -----
# The first card found used to decide. An old card in the first slot then
# left a new card beside it on nouveau, which stops responding on new cards.
for order, cards in (("old card first", [(NV, GTX_1060, "0000:01:00.0"), (NV, RTX_5070, "0000:02:00.0")]),
                     ("new card first", [(NV, RTX_5070, "0000:01:00.0"), (NV, GTX_1060, "0000:02:00.0")])):
    s = computer(cards=cards, modules=["nvidia"])
    t = written(s)
    check(f"two NVIDIA cards, {order}: NVIDIA's current driver", "nvidiaPackages.stable;" in t, t)
    check(f"two NVIDIA cards, {order}: open modules", "open = true;" in t, t)
    s = computer(cards=cards)
    f = found(s)
    check(f"two NVIDIA cards, {order}, driver not loaded: Hardware offers the current driver",
          f.get("nvidia", {}).get("config", {}).get("nvidia", {}).get("package") == "stable",
          str(f.get("nvidia")))
# Two old cards still get what an old card gets.
s = computer(cards=[(NV, GT_710, "0000:01:00.0"), (NV, GTX_1060, "0000:02:00.0")], modules=["nouveau"])
t = written(s)
check("two old NVIDIA cards: installer sets no NVIDIA driver", "videoDrivers" not in t, t)
f = found(s)
check("two old NVIDIA cards: Hardware offers the 580 driver for the newer",
      f.get("nvidia", {}).get("config", {}).get("nvidia", {}).get("package") == "legacy_580",
      str(f.get("nvidia")))

# ----- A card too old for any NVIDIA driver -----
s = computer(cards=[(NV, GT_710, "0000:01:00.0")], modules=["nouveau"])
t = written(s)
check("GT 710: no NVIDIA driver", "videoDrivers" not in t, t)
check("GT 710: says why", "too old" in t, t)
check("GT 710: Hardware offers nothing", "nvidia" not in found(s))

# ----- Virtual machines -----
s = computer(cards=[("0x15ad", 0x0405, "0000:00:0f.0")])
t = written(s, vm="vmware")
check("VMware: guest tools", "virtualisation.vmware.guest.enable = true;" in t, t)
check("VMware: Hardware offers the tools when missing", "vmware-guest" in found(s, vm="vmware"))
check("VMware: nothing to offer with the tools there",
      "vmware-guest" not in found(s, vm="vmware", commands=["vmtoolsd"]))
t = written(s, vm="kvm")
check("KVM: guest agent", "services.qemuGuest.enable = true;" in t, t)
check("KVM: clipboard and resizing", "services.spice-vdagentd.enable = true;" in t, t)
check("KVM: Hardware offers the tools when missing", "qemu-guest" in found(s, vm="kvm"))
# NixOS's guest agent has no program on the path, only its service.
check("KVM: nothing to offer with the guest agent's service there",
      "qemu-guest" not in found(s, vm="kvm", units=["qemu-guest-agent.service"]))
check("QEMU without KVM: the same tools",
      "services.spice-vdagentd.enable = true;" in written(s, vm="qemu"))
t = written(s, vm="oracle")
check("VirtualBox: Guest Additions", "virtualisation.virtualbox.guest.enable = true;" in t, t)
check("VirtualBox: Hardware offers them when missing",
      "virtualbox-guest" in found(s, vm="oracle"))
check("VirtualBox: nothing to offer with them there",
      "virtualbox-guest" not in found(s, vm="oracle", commands=["VBoxService"]))
t = written(s, vm="microsoft")
check("Hyper-V: guest services", "virtualisation.hypervGuest.enable = true;" in t, t)
check("Hyper-V: Hardware offers them when missing",
      "hyperv-guest" in found(s, vm="microsoft"))
check("Every guest tools switch is one sona-extra.nix knows",
      all(f"hardware.{g['id']} or false" in open(os.path.join(ROOT, "sona-extra.nix")).read()
          for g in hw.GUESTS.values()))
t = written(s, vm="xen")
check("A virtual machine Sona has no tools for: nothing added", t == "", t)
# An NVIDIA card handed to a virtual machine is not set up by the installer.
s = computer(cards=[(NV, RTX_2060, "0000:01:00.0")], modules=["nvidia"])
t = written(s, vm="kvm")
check("NVIDIA card inside a virtual machine: left alone", "videoDrivers" not in t, t)

# ----- Ordinary computers get nothing added -----
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0")], chassis="10",
             batteries=[("BAT0", "Battery", "")])
check("Intel laptop: nothing added", written(s) == "", written(s))
check("Intel laptop: nothing to fix", found(s) == {}, str(found(s)))
s = computer(cards=[(AM, AMD_RADEON, "0000:06:00.0")])
check("AMD desktop: nothing added", written(s) == "", written(s))
# A /sys with nothing readable in it must not stop the installer.
check("empty /sys: nothing added", written(tempfile.mkdtemp(prefix="sona-hw-")) == "")
check("missing /sys: nothing added", written("/nonexistent-sona-test") == "")

# ----- Broadcom Wi-Fi that needs the wl driver -----
s = computer(network=[(hw.BROADCOM, 0x43A0, "0000:03:00.0")])
check("Broadcom wl card: Hardware offers the driver", "broadcom-wl" in found(s))
s = computer(network=[(hw.BROADCOM, 0x43A0, "0000:03:00.0")], modules=["wl"])
check("Broadcom wl card with the driver: nothing to fix", "broadcom-wl" not in found(s))
s = computer(network=[(hw.BROADCOM, 0x4331, "0000:02:00.0")])
check("Broadcom 4331 (2011 and 2012 Macs): counted as a wl card",
      [c[2] for c in hw.wl_cards(s)] == ["0000:02:00.0"])
check("Broadcom wl card, driver not running: installer writes nothing",
      hw.hardware_json(s) == {})
s = computer(network=[(hw.BROADCOM, 0x4331, "0000:02:00.0")], modules=["wl"])
check("Broadcom wl card running on wl: installer keeps the driver",
      hw.hardware_json(s) == {"broadcom-wl": True})
# A 2015 MacBook Pro's card, which the free brcmfmac driver runs.
s = computer(network=[(hw.BROADCOM, 0x43BA, "0000:03:00.0")], modules=["wl"])
check("Broadcom 43602 (brcmfmac): not a wl card",
      hw.wl_cards(s) == [] and hw.hardware_json(s) == {} and found(s) == {})
s = computer(network=[(IN, 0x2725, "0000:03:00.0")])
check("Intel Wi-Fi: nothing to fix", found(s) == {}, str(found(s)))


# ----- Secure Boot (secure-boot/installed.nix) -----
def efivar(sysfs, name, value):
    """A firmware variable as Linux shows it: 4 bytes of attributes, then
    the value."""
    folder = os.path.join(sysfs, "firmware/efi/efivars")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"{name}-{hw.EFI_GLOBAL}"), "wb") as f:
        f.write(b"\x06\x00\x00\x00" + bytes([value]))


def secured(locked=True, **more):
    """A computer with Secure Boot on. locked: whether its Linux refuses other
    drivers then, as Ubuntu's kernel does. (Arch's doesn't.)"""
    sysfs = computer(**more)
    efivar(sysfs, "SecureBoot", 1)
    efivar(sysfs, "SetupMode", 0)
    folder = os.path.join(sysfs, "kernel/security")
    os.makedirs(folder)
    with open(os.path.join(folder, "lockdown"), "w") as f:
        f.write("none [integrity] confidentiality\n" if locked else "[none] integrity confidentiality\n")
    return sysfs


s = secured()
check("Secure Boot on: found", hw.secure_boot(s))
check("Secure Boot on: the installer turns it on", hw.hardware_json(s) == {"secure-boot": True},
      str(hw.hardware_json(s)))
s = computer()
efivar(s, "SecureBoot", 0)
efivar(s, "SetupMode", 0)
check("Secure Boot off: not turned on", not hw.secure_boot(s) and hw.hardware_json(s) == {})
s = computer()
efivar(s, "SecureBoot", 1)
efivar(s, "SetupMode", 1)
check("firmware in setup mode: not counted as Secure Boot", not hw.secure_boot(s))
check("no EFI at all: not Secure Boot", not hw.secure_boot(computer()))
BOTH = {"cards": [(NV, 0x2782, "0000:01:00.0")], "network": [(hw.BROADCOM, 0x4331, "0000:02:00.0")]}
s = secured(**BOTH, modules=["wl"])
t = written(s)
check("Secure Boot with NVIDIA: the installer sets no NVIDIA driver", "videoDrivers" not in t, t)
check("Secure Boot with NVIDIA: says why", "Secure Boot" in t, t)
check("Secure Boot with a wl card and an RTX card: wl is left out, nouveau stays off",
      hw.hardware_json(s) == {"secure-boot": True, "nvidia-basic": True}, str(hw.hardware_json(s)))
f = found(secured(**BOTH, locked=False))
check("Secure Boot on Arch, whose kernel takes other drivers: Hardware sets them up",
      set(f) == {"nvidia", "broadcom-wl"} and all(
          x["config"] and "Secure Boot" not in x["title"] + x["fix"] for x in f.values()), str(f))
s = secured(**BOTH)
f = found(s)
check("Secure Boot: Hardware says that it refuses NVIDIA's driver and wl, and sets up neither",
      set(f) == {"nvidia", "broadcom-wl"} and all(
          x["config"] is None and "Secure Boot" in x["title"] and "firmware" in x["fix"]
          for x in f.values()), str(f))
os.makedirs(os.path.join(s, "class/ieee80211/phy0"))
check("Secure Boot, and a free driver runs the Wi-Fi card: nothing said about wl",
      set(found(s)) == {"nvidia"}, str(found(s)))
s = secured()
check("Secure Boot in a virtual machine: the guest tools are still offered",
      all(found(s, vm=vm)[g["id"]]["config"] == {g["id"]: True} for vm, g in hw.GUESTS.items()))
# Ubuntu's kernel with Secure Boot off: chosen in the disc's start menu, or
# switched off since the installation.
regular_kernel, hw.ubuntu_kernel = hw.ubuntu_kernel, lambda: True
s = computer(**BOTH)
check("the disc started with Ubuntu's kernel: the new computer gets it too",
      hw.hardware_json(s) == {"secure-boot": True, "nvidia-basic": True}, str(hw.hardware_json(s)))
f = found(s)
check("Ubuntu's kernel, Secure Boot off: a driver from elsewhere brings the regular kernel back",
      set(f) == {"nvidia", "broadcom-wl"} and all(
          x["config"]["secure-boot"] is False and "no longer starts with Secure Boot" in x["fix"]
          for x in f.values()), str(f))
check("and who has it because the regular one doesn't start is warned",
      all("would not start any more" in x["fix"] for x in f.values()), str(f))
in_virtualbox = found(computer(), vm="oracle")
check("Ubuntu's kernel in a virtual machine: the guest tools leave it alone",
      in_virtualbox["virtualbox-guest"]["config"] == {"virtualbox-guest": True})
hw.ubuntu_kernel = regular_kernel

# What Sona Manager does with that (sona-tools/sona, do_hardware_fix), with a
# made-up /etc/nixos, where Secure Boot was turned on in the settings.
loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(ROOT, "sona-tools/sona"))
manager = importlib.util.module_from_spec(importlib.util.spec_from_loader("sona_manager", loader))
sys.dont_write_bytecode = True
loader.exec_module(manager)
etc = tempfile.mkdtemp(prefix="sona-hw-")
manager.HARDWARE_FILE, manager.SETTINGS_FILE = etc + "/hardware.json", etc + "/settings.json"
manager.on_arch, manager.need_flake = lambda: False, lambda: None
manager.hardware_findings = lambda: list(f.values())
before = {"sona.secureBoot.enable": {"value": True}, "networking.hostName": {"value": "x"}}
check("at login, Sona offers guest tools, and NVIDIA's driver",
      manager.to_offer(list(in_virtualbox.values()))["id"] == "virtualbox-guest"
      and manager.to_offer(list(found(computer(**BOTH)).values()))["id"] == "nvidia")
check("but no driver that takes Ubuntu's kernel away, nor one that is refused",
      manager.to_offer(list(f.values())) is None and manager.to_offer(list(found(secured(**BOTH)).values())) is None)


def fix(what, works=True):
    """(what it says, the settings, the hardware file). works: whether the
    rebuild does; None: there must be none."""
    manager.save_json(manager.SETTINGS_FILE, before)
    manager.rebuild = lambda log: sys.exit("FAIL: it rebuilt the system") if works is None else works
    try:
        said = manager.do_hardware_fix(what, None)
    except RuntimeError as error:
        said = str(error)
    return said, manager.load_json(manager.SETTINGS_FILE, {}), manager.load_json(manager.HARDWARE_FILE, {})


said, settings, written_file = fix("nvidia", works=False)
check("Hardware sets up NVIDIA, which fails: all as before", (settings, written_file) == (before, {}), said)
said, settings, written_file = fix("nvidia")
check("Hardware sets up NVIDIA: the regular kernel comes back, other settings stay",
      set(settings) == {"networking.hostName"} and written_file["secure-boot"] is False and "nvidia" in written_file,
      f"{said} {settings} {written_file}")
# The setting was turned on a moment ago: the regular kernel still runs, and
# the next start would leave the driver out.
f = found(computer(**BOTH))
manager.save_json(manager.HARDWARE_FILE, {})
for what in ("nvidia", "broadcom-wl"):
    said, *now = fix(what, works=None)
    check(f"Hardware, {what}, when the setting for Secure Boot was just turned on: nothing is changed, and it says why",
          "Secure Boot" in said and "Settings" in said and now == [before, {}], said)
f = found(computer(), vm="oracle")
said, settings, written_file = fix("virtualbox-guest")
check("Hardware adds guest tools: Secure Boot stays on", settings == before, f"{said} {settings}")
f = found(secured(**BOTH))
said, settings, _ = fix("nvidia", works=None)
check("Hardware with Secure Boot on: only says what to do",
      "Secure Boot" in said and "firmware" in said and settings == before, said)

# While Secure Boot is on, a Sona without that setting would not start any
# more. So nothing in Sona Manager takes it away then.
SECURE = "sona.secureBoot.enable"
manager.setting_info = lambda name: {"name": name, "loc": name.split(".")}
manager.check_value = lambda item, value: value


def change(value, on, hardware=None):
    """(what it says, whether it is still in the settings), after a change of
    the setting with Secure Boot on or off in the firmware."""
    manager.save_json(manager.SETTINGS_FILE, before)
    manager.save_json(manager.HARDWARE_FILE, hardware or {})
    manager.hardware_module = lambda: types.SimpleNamespace(secure_boot=lambda: on)
    manager.rebuild = lambda log: True
    try:
        said = manager.do_set({SECURE: value}, None)
    except RuntimeError as error:
        said = str(error)
    return said, manager.load_json(manager.SETTINGS_FILE, {}).get(SECURE, {}).get("value")


for words, value in (("turned off", False), ("put back to Sona's default", manager.REMOVE)):
    said, now = change(value, on=True)
    check(f"with Secure Boot on, its setting can't be {words}, and it says why",
          now is True and "would not start" in said and "firmware" in said, said)
    said, now = change(value, on=False)
    check(f"with Secure Boot off, it can be {words}", now is not True and said.startswith("Changed"), said)
said, now = change(manager.REMOVE, on=True, hardware={"secure-boot": True})
check("also when the installer turned Secure Boot support on anyway", now is None and said.startswith("Changed"), said)
said, now = change(False, on=True, hardware={"secure-boot": True})
check("but not turned off then either", now is True and "would not start" in said, said)
before[SECURE]["value"] = False
said, now = change(True, on=False, hardware={"nvidia": {"open": True}, "broadcom-wl": True})
check("turned on where NVIDIA's driver and Broadcom's wl run: it says that they wait, and what to do for Wi-Fi",
      now is True and "NVIDIA" in said and "Broadcom" in said and "USB Wi-Fi adapter" in said, said)
said, now = change(True, on=False, hardware={"nvidia-basic": True})
check("turned on elsewhere: it says no more than that", said == f"Changed: {SECURE} is now on.", said)
before[SECURE]["value"] = True


def undo(was, on, hardware=None):
    """Undo of a change before which the two files were as in was: (what it
    says, whether the files are those)."""
    now = {manager.SETTINGS_FILE: before, manager.HARDWARE_FILE: hardware or {}}
    for path, content in now.items():
        manager.save_json(path, content)
    manager.managed_files, manager.BEFORE = lambda: list(now), None
    manager.hardware_module = lambda: types.SimpleNamespace(secure_boot=lambda: on)
    rebuilt = []
    manager.rebuild = lambda log: rebuilt.append(1) or True
    entry = {"id": 1, "text": "a change", "before": {
        path: None if was.get(path) is None else manager.json.dumps(was[path]) for path in now}}
    try:
        said = manager.go_back(entry, [entry], lambda line: None)
    except RuntimeError as error:
        said = str(error)
    done = [manager.load_json(path, None) for path in now] == [was.get(path) for path in now]
    assert bool(rebuilt) == done, "it built something that it doesn't use"
    return said, done


other = {"networking.hostName": {"value": "y"}}
said, done = undo({manager.SETTINGS_FILE: other}, on=True)
check("with Secure Boot on, Undo doesn't take its setting away, and says why before it builds anything",
      not done and "would not start" in said and "firmware" in said, said)
said, done = undo({manager.SETTINGS_FILE: other}, on=False)
check("with Secure Boot off, it does", done and not said, said)
said, done = undo({manager.SETTINGS_FILE: other, manager.HARDWARE_FILE: {"secure-boot": True}}, on=True)
check("so it does where the installer had turned it on", done and not said, said)
said, done = undo({manager.SETTINGS_FILE: dict(before, **other)}, on=True)
check("Undo of something else goes on as ever", done and not said, said)
said, done = undo({manager.SETTINGS_FILE: before}, on=True, hardware={"secure-boot": True})
check("also when it takes the installer's note away, but not the setting", done and not said, said)

# When a new system is built, but its boot menu can't be written, the computer
# goes on starting the one before. All is as before the try then: that one is
# the newest version again (Clean Up works only from there, and it is what makes
# room on a full start partition), and the new one is gone, as each version in
# the list wants room there. But a version that is in a boot menu stays.
profiles = etc + "/profiles"
manager.SYSTEM_PROFILE = profiles + "/system"
with open(os.path.join(ROOT, "secure-boot", "install-loader.py"), encoding="utf-8") as f:
    its = re.search(r'^HOME = "(.*)"\n(?:.*\n)*?MENU = HOME \+ "(.*)"', f.read(), re.M)
check("Sona Manager looks into the menu for Secure Boot where that one is", f"/boot/{its[1]}{its[2]}" in manager.BOOT_MENUS,
      manager.BOOT_MENUS)
manager.BOOT_MENUS = (etc + "/boot/loader/entries/*.conf", etc + "/boot/EFI/sona/grub.cfg")
manager.login_change_waiting, manager.failed_services = lambda: False, lambda: ["one.service"]
manager.HISTORY, manager.PREVIOUS_FILE = etc + "/no-history", etc + "/no-previous"


def numbers():
    return sorted(int(name.split("-")[1]) for name in os.listdir(profiles) if name != "system")


def newest(number):
    if os.path.lexists(profiles + "/system"):
        os.remove(profiles + "/system")
    os.symlink(f"system-{number}-link", profiles + "/system")


def versions(*those):
    """Those are there, and the last one is the newest."""
    shutil.rmtree(profiles, ignore_errors=True)
    shutil.rmtree(etc + "/boot", ignore_errors=True)
    os.makedirs(profiles)
    os.makedirs(etc + "/boot/loader/entries")
    for number in those:
        os.symlink(f"{etc}/store/system-of-{number}", f"{profiles}/system-{number}-link")
    newest(those[-1])


def nix_env(what, *more):
    """As the real one does it."""
    now = int(os.readlink(profiles + "/system").split("-")[1])
    if what == "--set":
        number = max(numbers()) + 1
        os.symlink(more[0], f"{profiles}/system-{number}-link")
        newest(number)
    elif what == "--rollback":
        newest(max(n for n in numbers() if n < now))
    elif what == "--switch-generation":
        newest(int(*more))
    else:
        assert what == "--delete-generations" and more != (str(now),), (what, more)
        os.remove(f"{profiles}/system-{int(*more)}-link")


def ends(try_it, code, *, built=True, in_menu=False, there=(3, 4)):
    """A try, in which the switch to the system ends with this code: (whether it
    counts as done, the newest version after it, all the versions)."""
    versions(*there)

    def switch(system):
        if in_menu:
            manager.write_file(etc + "/boot/loader/entries/nixos-new.conf", f"options init={system}/init quiet\n")
        return code

    def run(cmd, log, codes=False, **more):
        done = 0
        if cmd[0] == "nixos-rebuild" and built:
            nix_env(*["--rollback"] if "--rollback" in cmd else ["--set", etc + "/store/new"])
            done = switch(os.path.realpath(manager.SYSTEM_PROFILE))
        elif cmd[0] == "nixos-rebuild":
            done = 1
        elif cmd[0] == "nix-env":
            assert cmd[1:3] == ["-p", manager.SYSTEM_PROFILE], cmd
            nix_env(*cmd[3:])
        else:
            assert cmd == [etc + "/store/reset/bin/switch-to-configuration", "boot"], cmd
            done = switch(etc + "/store/reset")
        return done if codes else done == 0
    manager.run_nix = manager.run_logged = run
    try:
        done = try_it() not in (False, None)
    except RuntimeError:
        done = False
    return done, int(os.readlink(manager.SYSTEM_PROFILE).split("-")[1]), numbers()


def rebuild():
    return manager.rebuild_now(lambda line: None)


def undo_last():
    return manager.do_undo(lambda line: None)


def reset():
    return manager.start_next_with(etc + "/store/reset", lambda line: None)


for words, try_it in (("a new system", rebuild), ("a reset", reset)):
    for what, how, wanted in (
            ("its boot menu can't be written: all is as before", {"code": 1}, (False, 4, [3, 4])),
            ("the same, but it is in the menu: it stays, but not as the newest", {"code": 1, "in_menu": True},
             (False, 4, [3, 4, 5])),
            ("the same after one that stayed", {"code": 1, "there": (3, 5, 4)}, (False, 4, [3, 4, 5])),
            ("it is in place: it is the newest", {"code": 0}, (True, 5, [3, 4, 5]))):
        ended = ends(try_it, **how)
        check(f"{words}: {what}", ended == wanted, ended)
for what, how, wanted in (
        ("it can't be built: nothing to put back", {"code": None, "built": False}, (False, 4, [3, 4])),
        ("a service doesn't start: it is the newest", {"code": 4}, (True, 5, [3, 4, 5])),
        ("the switch to it stops halfway: so it is, as the computer starts it next", {"code": 2}, (False, 5, [3, 4, 5]))):
    ended = ends(rebuild, **how)
    check(f"a new system: {what}", ended == wanted, ended)
really = manager.running_newest
manager.running_newest = lambda: True
ended = ends(rebuild, 1)
check("a new system: the computer runs it already, whatever the exit status says: it stays", ended == (False, 5, [3, 4, 5]), ended)
manager.running_newest = really
for what, code, wanted in (("its boot menu can't be written: all is as before", 1, (False, 4, [3, 4])),
                           ("it is in place", 0, (True, 3, [3, 4])), ("a service doesn't start", 4, (True, 3, [3, 4]))):
    ended = ends(undo_last, code)
    check(f"Undo, where no change was noted, to the version before: {what}", ended == wanted, ended)

manager.save_json(manager.HARDWARE_FILE, {})
manager.save_json(manager.SETTINGS_FILE, before)
manager.nixos_dir, manager.program_base = lambda: etc, lambda: "full"
for name in ("configuration.nix", "flake.nix"):
    manager.write_file(f"{etc}/{name}", "{ }\n")
for mode in ("keep-files", "everything"):
    kept = manager.json.loads(manager.reset_files(mode)[manager.SETTINGS_FILE] or "{}")
    check(f"a reset ({mode}) keeps it, and no other setting", kept == {SECURE: before[SECURE]}, str(kept))
saved = os.path.join(etc, "saved")
os.mkdir(saved)
manager.save_json(saved + "/sona-settings.json", {"time.timeZone": {"value": "UTC"}})
restored = manager.json.loads(manager.restore_checked(saved, lambda line: None)[manager.SETTINGS_FILE])
check("Restore My Setup keeps it on this computer", restored.get(SECURE) == before[SECURE]
      and restored["time.timeZone"]["value"] == "UTC", str(restored))
manager.save_json(saved + "/sona-settings.json", before)
manager.save_json(manager.SETTINGS_FILE, {})
restored = manager.json.loads(manager.restore_checked(saved, lambda line: None)[manager.SETTINGS_FILE])
check("and does not bring it to another one", restored == {}, str(restored))


# ----- No NVIDIA driver on the disc: nouveau stays off on new cards -----
s = computer(cards=[(NV, RTX_5070, "0000:01:00.0")])
check("RTX 5070 without NVIDIA's driver: the new computer keeps nouveau off",
      hw.hardware_json(s) == {"nvidia-basic": True}, str(hw.hardware_json(s)))
check("RTX 5070 without NVIDIA's driver: the disc keeps nouveau off",
      hw.live_graphics(s) == "stable")
t = written(s)
check("RTX 5070 without NVIDIA's driver: says Sona offers it", "Sona offers it" in t, t)
check("RTX 5070 without NVIDIA's driver: Hardware offers it", "nvidia" in found(s))
s = computer(cards=[(NV, RTX_5070, "0000:01:00.0")], modules=["nvidia"])
check("RTX 5070 on NVIDIA's driver (an older disc): no nouveau rule",
      "nvidia-basic" not in hw.hardware_json(s))
s = computer(cards=[(NV, GTX_1060, "0000:01:00.0")])
check("GTX 1060 without NVIDIA's driver: nouveau may run",
      "nvidia-basic" not in hw.hardware_json(s) and hw.live_graphics(s) == "legacy_580")
s = computer(cards=[(IN, INTEL_UHD, "0000:00:02.0")])
check("no NVIDIA card: no nouveau rule", "nvidia-basic" not in hw.hardware_json(s))

if failures:
    print(f"The installer's hardware detection FAILED {len(failures)} of {count} checks:")
    for failure in failures:
        print("  - " + failure)
    sys.exit(1)
print(f"The installer's hardware detection passed all {count} checks"
      + (", and what it writes is valid Nix." if CHECK_NIX else "."))

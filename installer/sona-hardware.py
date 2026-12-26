# sona-hardware.py: finds the graphics and the kind of computer while Sona
# is being installed, and returns the lines for configuration.nix that set
# them up. patch-calamares.py puts this into the installer. Run it by
# itself to see what it would write for this computer:
#     python3 sona-hardware.py
#
# NixOS's own hardware scan (hardware-configuration.nix) already sets up
# AMD and Intel processors. AMD and Intel graphics work with Sona's normal
# setup. This adds what the scan leaves out:
#   - NVIDIA graphics: NVIDIA's own driver, and on a laptop that also has
#     Intel or AMD graphics, PRIME offload, so the built-in graphics run
#     the desktop and the NVIDIA card runs what is started with nvidia-offload
#   - the guest tools of the virtual machine Sona is installed in (GUESTS
#     below): shared clipboard, the screen size following the window, and
#     a clean shut down from the virtual machine's program

import os
import subprocess

NVIDIA, INTEL, AMD = "0x10de", "0x8086", "0x1002"
# chassis_type values that mean a laptop, notebook, convertible or tablet.
PORTABLE = {"8", "9", "10", "11", "14", "30", "31", "32"}


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def graphics(sysfs="/sys"):
    """Every graphics card: (vendor, device id, PCI address)."""
    found = []
    base = os.path.join(sysfs, "bus/pci/devices")
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return found
    for name in names:
        d = os.path.join(base, name)
        # Class 0x03xxxx is a display controller (VGA, 3D or other).
        if read(os.path.join(d, "class")).startswith("0x03"):
            found.append((read(os.path.join(d, "vendor")),
                          int(read(os.path.join(d, "device")) or "0", 16), name))
    return found


def bus_id(address):
    """0000:01:00.0 -> PCI:1:0:0, the form NixOS's PRIME settings take."""
    domain, bus, rest = address.split(":")
    device, function = rest.split(".")
    domain, bus, device, function = (int(x, 16) for x in (domain, bus, device, function))
    # A second PCI domain is rare; NixOS writes it as bus@domain.
    where = f"{bus}" if domain == 0 else f"{bus}@{domain}"
    return f"PCI:{where}:{device}:{function}"


def is_laptop(sysfs="/sys"):
    if read(os.path.join(sysfs, "class/dmi/id/chassis_type")) in PORTABLE:
        return True
    # A battery that powers the computer itself. Wireless mice, keyboards
    # and headsets also show up here as batteries, with scope "Device":
    # those say nothing about the computer, so they don't count.
    supplies = os.path.join(sysfs, "class/power_supply")
    try:
        return any(read(os.path.join(supplies, s, "type")) == "Battery"
                   and read(os.path.join(supplies, s, "scope")) != "Device"
                   for s in os.listdir(supplies))
    except OSError:
        return False


# The guest tools for each kind of virtual machine, by the name
# systemd-detect-virt gives it: what the installer writes into
# configuration.nix, and what Sona Manager's Hardware category offers when
# they are missing (findings). NixOS's own scan also turns on VirtualBox's
# and Hyper-V's; saying it twice is allowed and changes nothing, and here
# it is sure to happen.
#   id       the switch in /etc/nixos/sona-hardware.json (sona-extra.nix)
#   name     the virtual machine, as said to the person
#   command  a program the tools bring: there, the tools are there
#   unit     or their service, for tools whose program isn't on the path
#            (NixOS's QEMU guest agent)
#   what     what they give, for the comment and for Sona Manager
#   lines    the lines for configuration.nix
GUESTS = {
    "vmware": {
        "id": "vmware-guest", "name": "VMware", "command": "vmtoolsd",
        "what": "VMware's guest tools (open-vm-tools): shared clipboard, screen "
                "resizing and a clean shut down from VMware",
        "lines": ["virtualisation.vmware.guest.enable = true;"],
    },
    # QEMU and KVM, also as made by virt-manager, GNOME Boxes, Proxmox and
    # Sona's own vmctl. SPICE's agent is what virt-viewer and
    # remote-viewer need for the shared clipboard and the screen size.
    "kvm": {
        "id": "qemu-guest", "name": "QEMU/KVM", "command": "qemu-ga",
        "unit": "qemu-guest-agent.service",
        "what": "the QEMU guest agent, and SPICE's agent for virt-viewer: shared "
                "clipboard and screen resizing",
        "lines": ["services.qemuGuest.enable = true;",
                  "services.spice-vdagentd.enable = true;"],
    },
    "oracle": {
        "id": "virtualbox-guest", "name": "VirtualBox", "command": "VBoxService",
        "what": "VirtualBox's Guest Additions: shared clipboard, screen resizing, "
                "shared folders and the right time",
        "lines": ["virtualisation.virtualbox.guest.enable = true;"],
    },
    "microsoft": {
        "id": "hyperv-guest", "name": "Hyper-V", "command": "hv_kvp_daemon",
        "what": "Hyper-V's guest services: a clean shut down from Hyper-V, and "
                "its network and memory drivers",
        "lines": ["virtualisation.hypervGuest.enable = true;"],
    },
}
GUESTS["qemu"] = GUESTS["kvm"]


def virtual_machine():
    """The kind of virtual machine this is ("vmware", "kvm", ...), or "" on a
    real computer. systemd-detect-virt prints "none" there, which must not
    count as a virtual machine."""
    try:
        kind = subprocess.run(["systemd-detect-virt", "--vm"], capture_output=True,
                              text=True).stdout.strip()
    except OSError:
        return ""
    return "" if kind == "none" else kind


def wrap(text, width=70):
    """Text cut into lines of at most width characters, for comments."""
    import textwrap
    return textwrap.wrap(text, width)


def nvidia_driver(device):
    """Which NVIDIA driver a card needs, by its device id, or None.

    GTX 16 and RTX cards (Turing, 2018) and newer: the current driver, with
    NVIDIA's open kernel modules. GTX 900 and 1000 (Maxwell, Pascal) and
    Volta: the 580 driver, the last one for them. Older cards stay on the
    free nouveau driver: their NVIDIA drivers no longer build on new kernels.
    """
    if device >= 0x1E00:
        return "stable", True
    if device >= 0x1340:
        return "legacy_580", False
    return None


def newest_nvidia(cards):
    """Of several NVIDIA cards, the one that decides the driver: the newest,
    which is the one with the highest device id. Only one driver is set up
    for all of them. The driver for a new card leaves an old card unused; but
    what an old card needs leaves a new card on nouveau, which stops
    responding on new cards. (live_graphics chooses the same way for the
    install disc.)"""
    return max(cards, key=lambda c: c[1])


def live_graphics(sysfs="/sys"):
    """Which graphics driver the install disc loads at startup
    (live-graphics.nix, sona-live-graphics): "stable" (NVIDIA's current
    driver), "legacy_580" (NVIDIA's 580 driver), "nouveau" (an NVIDIA card
    too old for both), or "none" (no NVIDIA card: the usual drivers load
    by themselves). The newest NVIDIA card decides, as for the installed
    computer. A virtual machine with an NVIDIA card handed to it gets the
    driver too, as before."""
    nvidia = [c for c in graphics(sysfs) if c[0] == NVIDIA]
    if not nvidia:
        return "none"
    driver = nvidia_driver(newest_nvidia(nvidia)[1])
    return driver[0] if driver else "nouveau"


EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"


def secure_boot(sysfs="/sys"):
    """Whether this computer started with Secure Boot on (the firmware's
    SecureBoot variable is 1 and it is not in setup mode)."""
    def var(name):
        try:
            with open(os.path.join(sysfs, "firmware/efi/efivars", f"{name}-{EFI_GLOBAL}"), "rb") as f:
                data = f.read()
        except OSError:
            return None
        return data[4] if len(data) > 4 else None
    return var("SecureBoot") == 1 and var("SetupMode") != 1


def locked_down(sysfs="/sys"):
    """Whether this Linux refuses drivers that nobody it trusts has signed.
    Ubuntu's does with Secure Boot on. Arch's doesn't."""
    said = read(os.path.join(sysfs, "kernel/security/lockdown"))
    return bool(said) and "[none]" not in said


def ubuntu_kernel():
    """Whether Sona runs on Ubuntu's signed kernel, as it does with Secure
    Boot (secure-boot/). It has no drivers but its own."""
    return os.uname().release.endswith("-generic")


def sona_hardware(sysfs="/sys"):
    cards = graphics(sysfs)
    nvidia = [c for c in cards if c[0] == NVIDIA]
    builtin = [c for c in cards if c[0] in (INTEL, AMD)]
    vm = virtual_machine()
    out = []

    if nvidia and not vm:
        card = newest_nvidia(nvidia)
        driver = nvidia_driver(card[1])
        if secure_boot(sysfs):
            out.append(
                "  # This computer has NVIDIA graphics and starts with Secure Boot on.\n"
                "  # NVIDIA's own driver isn't signed, so Secure Boot would refuse it:\n"
                "  # it uses the free nouveau driver.\n\n")
        elif driver is None:
            out.append(
                "  # The NVIDIA card here is too old for NVIDIA's current drivers, so it\n"
                "  # uses the free nouveau driver.\n\n")
        elif not module_loaded("nvidia", sysfs):
            # The install disc carries no NVIDIA driver since December 20,
            # 2026 (live-graphics.nix), for a smaller disc: setting it up
            # would mean downloading it in the middle of the install, so it
            # is offered afterwards, at the first login and in Sona
            # Manager's Hardware category. (A disc from before then that
            # ran NVIDIA's driver gets the lines below.)
            out.append(
                "  # This computer has NVIDIA graphics. NVIDIA's own driver is not on\n"
                "  # the install disc: Sona offers it at the first login, and in\n"
                "  # Sona Manager, Hardware.\n\n")
        else:
            package, open_modules = driver
            prime = is_laptop(sysfs) and builtin
            lines = [
                "  # ===== NVIDIA graphics (found by the installer) =====",
                "  services.xserver.videoDrivers = [ \"nvidia\" ];",
                "  hardware.nvidia = {",
                "    # Needed for the desktop and for PRIME.",
                "    modesetting.enable = true;",
                "    # NVIDIA's open kernel modules, for GTX 16, RTX and newer cards."
                if open_modules else
                "    # This card needs NVIDIA's closed kernel modules.",
                f"    open = {'true' if open_modules else 'false'};",
                "    nvidiaSettings = true;",
                f"    package = config.boot.kernelPackages.nvidiaPackages.{package};",
            ]
            if prime:
                integrated = builtin[0]
                which = "intelBusId" if integrated[0] == INTEL else "amdgpuBusId"
                lines += [
                    "    # This laptop also has built-in graphics. PRIME offload: the",
                    "    # built-in graphics run the desktop, which saves battery, and a",
                    "    # program started with nvidia-offload (for example",
                    "    # \"nvidia-offload steam\") runs on the NVIDIA card.",
                    "    prime = {",
                    "      offload.enable = true;",
                    "      offload.enableOffloadCmd = true;",
                    f"      {which} = \"{bus_id(integrated[2])}\";",
                    f"      nvidiaBusId = \"{bus_id(card[2])}\";",
                    "    };",
                ]
                if open_modules:
                    lines += [
                        "    # Turn the NVIDIA card off when nothing is using it.",
                        "    powerManagement.enable = true;",
                        "    powerManagement.finegrained = true;",
                    ]
            lines += ["  };", "", ""]
            out.append("\n".join(lines))

    guest = GUESTS.get(vm)
    if guest:
        out.append(
            f"  # ===== {guest['name']} virtual machine (found by the installer) =====\n"
            + "".join(f"  # {line}\n" for line in wrap(guest["what"][0].upper()
                                                        + guest["what"][1:] + "."))
            + "".join(f"  {line}\n" for line in guest["lines"]) + "\n")

    return "".join(out)


# Broadcom Wi-Fi cards that only work with Broadcom's own "wl" driver
# (broadcom-sta), found in most Intel Macs from about 2008 to 2015, and in
# some other laptops. These are every card that driver's own list names.
# (The 4331 can also run on the free b43 driver, but only with firmware
# that may not be passed on, so it is counted here.) Newer Macs' cards
# (BCM4350, BCM43602) are not here: the free brcmfmac driver runs them.
BROADCOM_WL = {0x0576, 0x4311, 0x4312, 0x4313, 0x4315, 0x4328, 0x4329, 0x432A,
               0x432B, 0x432C, 0x432D, 0x4331, 0x4353, 0x4357, 0x4358, 0x4359,
               0x4360, 0x4365, 0x43A0, 0x43B1, 0x4727}
BROADCOM = "0x14e4"


def module_loaded(name, sysfs="/sys"):
    return os.path.isdir(os.path.join(sysfs, "module", name))


def network_cards(sysfs="/sys"):
    """Every network card: (vendor, device id, PCI address)."""
    found = []
    base = os.path.join(sysfs, "bus/pci/devices")
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return found
    for name in names:
        d = os.path.join(base, name)
        if read(os.path.join(d, "class")).startswith("0x02"):
            found.append((read(os.path.join(d, "vendor")),
                          int(read(os.path.join(d, "device")) or "0", 16), name))
    return found


def wl_cards(sysfs="/sys"):
    """The Broadcom Wi-Fi cards here that need the wl driver."""
    return [c for c in network_cards(sysfs) if c[0] == BROADCOM and c[1] in BROADCOM_WL]


def hardware_json(sysfs="/sys"):
    """What an installer puts into the new computer's
    /etc/nixos/sona-hardware.json (sona-extra.nix reads it), so that what
    made this computer work while installing is there from the first start.

    Broadcom's wl driver: only when it is the driver running the Wi-Fi
    right now (broadcom-wifi.nix loads it on the install disc for these
    cards). Without it the new computer would start with no
    Wi-Fi, and so with no way to fetch the driver."""
    config = {}
    if wl_cards(sysfs) and module_loaded("wl", sysfs):
        config["broadcom-wl"] = True
    # A new NVIDIA card (GTX 16, RTX and later) without NVIDIA's driver: the
    # free nouveau driver faults on these soon after the desktop starts, so
    # the new computer keeps it off, as the disc did (live-graphics.nix),
    # until NVIDIA's driver is set up (sona-extra.nix).
    if live_graphics(sysfs) == "stable" and not module_loaded("nvidia", sysfs):
        config["nvidia-basic"] = True
    # Started with Secure Boot on: the new computer starts the same way,
    # with Ubuntu's signed shim, GRUB and kernel (secure-boot/installed.nix),
    # and so without what Secure Boot refuses, such as Broadcom's wl. Also
    # when somebody chose Ubuntu's kernel in the disc's start menu, which is
    # there for computers on which the regular one doesn't start.
    if secure_boot(sysfs) or ubuntu_kernel():
        config["secure-boot"] = True
        config.pop("broadcom-wl", None)
    return config


def failed_firmware():
    """Firmware files the kernel asked for and couldn't find, this boot."""
    try:
        out = subprocess.run(["journalctl", "-k", "-b", "--no-pager", "-q"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    import re
    names = re.findall(r"Direct firmware load for (\S+) failed", out)
    names += re.findall(r"firmware: failed to load (\S+)", out)
    return sorted(set(names))


# Where systemd keeps service files: NixOS's, then other systems'.
UNIT_DIRS = ("/etc/systemd/system", "/usr/lib/systemd/system", "/lib/systemd/system")


def findings(sysfs="/sys", have_command=None, have_unit=None):
    """What Sona Manager's Hardware category reports: a list of dicts with
    id, title (what's wrong, in plain words), fix (what the fix does), and
    config (what goes into /etc/nixos/sona-hardware.json; None when the
    person has to do something else first, which fix then says)."""
    import shutil
    have_command = have_command or (lambda c: shutil.which(c) is not None)
    have_unit = have_unit or (lambda u: any(os.path.exists(os.path.join(d, u)) for d in UNIT_DIRS))
    vm = virtual_machine()
    out = []
    # Then it is Secure Boot that keeps drivers from elsewhere out.
    locked = secure_boot(sysfs) and locked_down(sysfs)
    cards = graphics(sysfs)
    nvidia = [c for c in cards if c[0] == NVIDIA]
    builtin = [c for c in cards if c[0] in (INTEL, AMD)]
    if nvidia and not vm and not module_loaded("nvidia", sysfs):
        card = newest_nvidia(nvidia)
        driver = nvidia_driver(card[1])
        if driver:
            package, open_modules = driver
            config = {"package": package, "open": open_modules}
            fix = "Set up NVIDIA's driver"
            if is_laptop(sysfs) and builtin:
                kind = "intel" if builtin[0][0] == INTEL else "amd"
                config["prime"] = {"nvidia": bus_id(card[2]), kind: bus_id(builtin[0][2])}
                fix += ", with PRIME offload for this laptop's two graphics chips"
            out.append({"id": "nvidia", "title": "NVIDIA graphics found, but NVIDIA's "
                        "driver isn't set up, so the card is barely used.",
                        "fix": fix + ".", "config": {"nvidia": config}})
    wl = wl_cards(sysfs)
    # (Some of these cards work with a free driver too, so with Secure Boot on
    # it counts whether there is any Wi-Fi.)
    if wl and not module_loaded("wl", sysfs) and not (
            locked and os.path.isdir(os.path.join(sysfs, "class/ieee80211"))
            and os.listdir(os.path.join(sysfs, "class/ieee80211"))):
        out.append({"id": "broadcom-wl", "title": "Broadcom Wi-Fi found that needs "
                    "Broadcom's own driver, so Wi-Fi may not work.",
                    "fix": "Set up Broadcom's wl driver. It is old and has known "
                    "security holes (someone nearby could attack the computer over "
                    "Wi-Fi), but it's the only driver for this card. A USB Wi-Fi "
                    "adapter is the safer choice.",
                    "config": {"broadcom-wl": True}})
    for finding in out:
        if locked:
            finding["title"] += " Secure Boot, which is on, refuses that driver."
            finding["fix"] = ("First switch Secure Boot off, in the settings of the computer's "
                              "firmware. After that, the driver can be set up here.")
            finding["config"] = None
        elif ubuntu_kernel():
            finding["fix"] += (" Sona gets its regular kernel again for it, and no longer "
                               "starts with Secure Boot on. Don't do this if Sona started here "
                               "only with Ubuntu's kernel: the computer would not start any more.")
            finding["config"]["secure-boot"] = False
    guest = GUESTS.get(vm)
    if guest and not have_command(guest["command"]) and not (
            guest.get("unit") and have_unit(guest["unit"])):
        out.append({"id": guest["id"], "title": f"This is a {guest['name']} virtual "
                    "machine without its guest tools.", "fix": f"Add {guest['what']}.",
                    "config": {guest["id"]: True}})
    missing = failed_firmware()
    if missing:
        shown = ", ".join(missing[:4]) + (" and more" if len(missing) > 4 else "")
        out.append({"id": "all-firmware", "title": f"Some hardware asked for firmware "
                    f"this computer doesn't have: {shown}.", "fix": "Add all available "
                    "firmware, including firmware that isn't open source.",
                    "config": {"all-firmware": True}})
    return out


if __name__ == "__main__":
    import json
    import sys
    if sys.argv[1:] == ["--findings"]:
        print(json.dumps(findings()))
    elif sys.argv[1:] == ["--json"]:
        print(json.dumps(hardware_json()))
    elif sys.argv[1:] == ["--live-graphics"]:
        print(live_graphics())
    elif sys.argv[1:] == ["--wl-cards"]:
        # One PCI address a line.
        for card in wl_cards():
            print(card[2])
    else:
        print(sona_hardware() or "(nothing to add for this computer)")

"""Arch system operations for the shared Sona Manager window and command line."""

import configparser
import contextlib
import csv
import fcntl
import grp
import json
import os
import pwd
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit


# Pacman enforces hard dependencies. Also protect optional parts of the
# accessible session, recovery tools and the system needed to log back in.
PROTECTED = frozenset("""
    sona-manager sona-desktop sona sona-full mate-session-manager mate-settings-daemon mate-panel lightdm-gtk-greeter metacity metacity-sona marco sxhkd xsettingsd
    xorg-server xorg-xinit lightdm sddm gdm greetd polkit polkit-gnome
    linda orca fenrir espeakup brltty speech-dispatcher espeak-ng liblouis
    at-spi2-core python-atspi python-gobject python-wxpython gtk3
    wireplumber pulseaudio alsa-lib alsa-utils alsa-ucm-conf libpulse
    base filesystem bash glibc pacman pacman-contrib archlinux-keyring
    sudo systemd systemd-sysvcompat dbus dbus-broker dbus-broker-units
    networkmanager iwd wpa_supplicant openssh linux linux-lts linux-zen
    linux-hardened grub mkinitcpio dracut cryptsetup snapper btrfs-progs
""".split())
PROTECTED_PREFIXES = ("linda-", "speech-dispatcher-", "rhvoice", "openevv",
                      "pipewire", "libpipewire", "pulseaudio-", "linux-firmware",
                      "brltty-", "espeak-", "orca-", "sona-sound-", "fenrir-")
SNAPPER = ["snapper", "--no-dbus", "-c", "root"]
SNAP_CONFIG = Path("/etc/snapper/configs/root")
LABEL = "Sona Manager - "
PROGRAM = "/usr/bin/sona"
PENDING = Path("/run/sona-manager-rollback")
LOCK_FILE = Path("/run/sona-manager.lock")
FSTAB = Path("/etc/fstab")
# Software sources (pacman.conf's repositories), changed with no terminal. Arch's own keep
# their place at the top: a source listed before them could replace Arch's own programs.
PACMAN_CONF = Path("/etc/pacman.conf")
ARCH_REPOS = ("core-testing", "core", "extra-testing", "extra", "multilib-testing", "multilib")
KEEP_REPOS = ("core", "extra")
# A source Sona Manager turned off: "#[name] # off (Sona Manager)", its lines start with "#~ ".
REPO_OFF = " # off (Sona Manager)"
REPO_OFF_LINE = "#~ "
REPO_HEADER = re.compile(r"^(#)?\[([^\]\s]+)\]( # off \(Sona Manager\))?\s*$")
REPO_KEY_LINE = re.compile(r"^#\s*(Include|Server|SigLevel|Usage|CacheServer)\s*=")
REPO_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,40}")
SCRATCH = "/run"  # root's own scratch space, for the trial pacman.conf and lists
# Package upkeep: settings files with a new version (.pacnew) are looked for here, and the
# person's own copy is kept here when they take the new one.
ETC_ROOT = Path("/etc")
KEYRINGS = Path("/usr/share/pacman/keyrings")
# Arch's mirrors: the fastest from here, chosen from Arch's own mirror status.
MIRRORLIST = Path("/etc/pacman.d/mirrorlist")
MIRROR_STATUS = "https://archlinux.org/mirrors/status/json/"
# Older versions of a package: the package cache, and the Arch Linux Archive, which keeps every
# version Arch published (wiki.archlinux.org/title/Arch_Linux_Archive).
ARCHIVE = "https://archive.archlinux.org/packages/"
# Kernels Sona Manager offers, in words; the boot menu (GRUB) is made again after a change.
KERNELS = {"linux": "Arch's newest kernel", "linux-lts": "the long-term kernel: older, changes least",
           "linux-zen": "the Zen kernel: tuned for a quick desktop", "linux-hardened": "the hardened kernel: more security, some programs may not work"}
GRUB_CFG = Path("/boot/grub/grub.cfg")
# A language must be generated before it can be used (ArchWiki: Locale).
LOCALE_GEN = Path("/etc/locale.gen")
LOCALES_SUPPORTED = Path("/usr/share/i18n/SUPPORTED")
PKG_FILE = re.compile(r"(?P<name>.+)-(?P<version>(?:[0-9]+:)?[^-/]+-[^-/]+)-(?P<arch>x86_64|any)"
                      r"\.pkg\.tar\.(?:zst|xz)")
REPO_SERVER = re.compile(r"https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._~%$/+-]*)?")
# Arch's news: what to read before updating. Some Arch updates need a step by hand, and Arch
# says so there first (wiki.archlinux.org/title/System_maintenance).
ARCH_NEWS = "https://archlinux.org/feeds/news/"
PACMAN_LOG = Path("/var/log/pacman.log")
# What pacman said in Sona Manager's last change (transaction), and where its hooks are made.
PACMAN_OUTPUT = Path("/var/log/sona-manager-pacman.log")
HOOK_SCRATCH = "/run"
# Arch renames a package by giving the new one "replaces" (sdl2 became sdl2-compat in December
# 2026), and pacman -Syu then removes the old one. Sona Manager lets that through only for these
# repositories, Arch's own and Sona's, and only while pacman requires their packages to be
# signed (signed_source). A replacement from any other source, or of a package Sona protects,
# still stops the update.
REPLACERS = frozenset(ARCH_REPOS) | {"sona"}
REPLACE_LINE = re.compile(r"^:: Replace (\S+) with ([^/\s]+)/(\S+)\?")
# What pacman says of a server that gave it no answer, or not the file it asked for, and of
# one that it asks for nothing more because of that.
NOT_FETCHED = re.compile(r"failed retrieving file '([^']*)' from (\S+) :")
GIVEN_UP = re.compile(r"(?:too many errors|fatal error) from (\S+), skipping")
# Its last word when it gave up for that (without root, "unexpected error" is its reason).
NOT_ALL = re.compile(r"failed to (synchronize all databases|retrieve some files)")
# What it says, and no more, of a source that it has no list of programs from (without_list).
NO_LIST = re.compile(r"^warning: database file for '.*' does not exist.*\n?", re.M)
# A package's name, as libalpm and makepkg allow it (what the removal guard is told, before it
# is said).
PACKAGE_NAME = re.compile(r"[A-Za-z0-9@_+][A-Za-z0-9@_+.\-]*")


def say_list(names, most=10):
    """a, b and c; past most names, the first ones and how many more."""
    names = list(names)
    if len(names) > most:
        return ", ".join(names[:most]) + f" and {len(names) - most} more"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

# Reset this computer on Sona on Arch. NixOS makes its system again from its settings; Arch can't,
# so Sona keeps a note of how the computer was set up (the programs installed by name and the
# services), made by the installer, by the conversion to Sona, or else at the first update that
# brought this. Reset puts the programs and services back to that note, at today's versions.
INSTALLED = Path("/var/lib/sona/installed.json")
RESET_PENDING = Path("/var/lib/sona/reset-pending.json")
FIRST_START = Path("/var/lib/sona/first-start")
# The part done at the next start, before anyone logs in (the sona package's
# sona-reset-finish.service), and the first-start setup after Remove everything.
SONA_RESET = Path("/usr/lib/sona/sona-reset")
SONA_SETUP = Path("/usr/bin/sona-setup")
RESET_HOW = {"disc": "when Sona was installed", "convert": "when this computer was made a Sona computer",
             "update": "when Sona first noted its programs"}
# Never taken away by a reset, besides PROTECTED: the kernels, firmware and drivers (the hardware
# fixes stay, as on NixOS).
RESET_KEEP = re.compile(r"(linux(-lts|-zen|-hardened)?(-headers)?|.*firmware.*|.*-ucode|"
                        r"(lib32-)?(nvidia.*|mesa.*|vulkan-.*)|.*-dkms|xf86-video-.*|open-vm-tools|"
                        r"qemu-guest-agent|spice-vdagent|virtualbox-guest-utils|hyperv|broadcom-wl.*)")
# The screen readers' services stay as the person has them: a reset never silences anyone.
RESET_KEEP_SERVICES = ("fenrir", "braille")
RESET_KEEP_SETTINGS = ("services.xserver.xkb.layout",)
# Who could log in, kept by Sona Manager; after Remove everything there is nobody.
FAMILY_FILES = ("kids-users", "kids-reader-users", "no-reader-users", "kids.json")


DATA = Path(__file__).resolve().parent
ETC = Path("/etc/sona")
# The shells a person may log in with (login_shell).
SHELLS = Path("/etc/shells")
# The firewall (nftables): one table of Sona's own, so other programs' rules (libvirt, containers)
# are never flushed. What it allows is in ETC/firewall.json, readable without a password.
NFT_CONF = Path("/etc/nftables.conf")
NFT_MARK = "# Made by Sona Manager"
NFT_TABLE = "sona_firewall"
FIREWALL_NAME = re.compile(r"[A-Za-z0-9 ,.()'+-]{0,60}")
STATE = Path("/var/lib/sona-manager")
LIGHTDM = Path("/etc/lightdm")
LIGHTDM_DEFAULTS = Path("/usr/share/lightdm/lightdm.conf.d")
DISPLAY_MANAGER = Path("/etc/systemd/system/display-manager.service")
SONA_SESSION = Path("/usr/share/xsessions/sona.desktop")
KIDS_FILES = (Path("/usr/bin/sona-kids"), Path("/etc/dconf/db/sona-kids"),
              Path("/etc/dconf/profile/sona-kids"), SONA_SESSION)
HOWDY = Path("/usr/bin/howdy")
HOWDY_CONFIGS = (Path("/etc/howdy/config.ini"), Path("/lib/security/howdy/config.ini"))
# The catalog owns names and descriptions. Only package names differ.
# Sona Chat (the catalog's "barnard") and terminal Barnard are Sona's own packages, from Sona Chat's
# repository with Sona's changes; Sona's barnard replaces Stormux's and the AUR's barnard-git.
PACKAGES = {"brave": "brave-bin", "codex": "openai-codex", "barnard": "sona-chat",
            "barnard-terminal": "barnard",
            "iphone": "ifuse", "appimage": "fuse2",
            "spotify": "spotify-launcher", "bluetooth-pairing": "sona-bt-pair",
            "dictation": "sona-dictate", "talking-clock": "sona-clock",
            "terminal": "terminator", "calculator": "gnome-calculator",
            "media-center": "sona-media-center", "jukebox": "sona-jukebox",
            "system-tray": "sona-tray", "magnifier": "sona-magnifier",
            "cloud-storage": "rclone",
            "kdePackages.kdenlive": "kdenlive", "libreoffice": "libreoffice-fresh",
            "anki-bin": "anki", "bitwarden-desktop": "bitwarden", "proton-vpn": "proton-vpn-gtk-app",
            "tor-browser": "torbrowser-launcher",
            "vscode": "code", "sona-the-killer": "the-killer", "sona-mega-city": "mega-city",
            "service:programs.kdeconnect": "kdeconnect",
            "service:services.mullvad-vpn": "mullvad-vpn"}
DESCRIPTIONS = {"codex": "OpenAI's command line assistant",
                "spotify": "launches Spotify and downloads it on first use",
                "appimage": "FUSE 2 support for running AppImages",
                "iphone": "mount an iPhone or iPad with ifuse"}
UNITS = {"ssh": ("sshd.service", "openssh"), "printing": ("cups.service", "cups"),
         "bluetooth": ("bluetooth.service", "bluez"), "docker": ("docker.service", "docker"),
         "tailscale": ("tailscaled.service", "tailscale"), "filesharing": ("smb.service", "samba"),
         "braille": ("brltty.path", "brltty"), "fenrir": ("fenrirscreenreader.service", "fenrir"),
         "autoupdate": ("sona-manager-update.timer", "sona-manager")}
# These are activated on demand, without an enableable system service.
ON_DEMAND = {"airplay": "uxplay", "scanning": "sane", "fingerprint": "fprintd", "flatpak": "flatpak"}
BOOL_SETTINGS = {"services.timesyncd.enable", "time.hardwareClockInLocalTime"}
# Sona's apps among its Arch packages: they update by themselves every day,
# apart from the rest of the system (sona update apps, update_apps below).
# The team's programs come to these by themselves (app_packages).
APP_PACKAGES = frozenset("""
    postroom sona-jukebox sona-media-center sona-sonobus sonobus-control sona-sound-packs
    talking-maps virtual-cables the-killer mega-city space-battles sona-studio sona-mud
    sona-magnifier audiovault-desktop sona-chat barnard storyshelf purple-desserts
    sona-virtual-machines brailleblaster telegram-tdlib
""".split())
SONA_REPO_SERVER = "sonalinux.com/arch"


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def write_state(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        f.write(text)
    os.chmod(f.name, 0o644)
    os.replace(f.name, path)


def names_in(path):
    try:
        return set(path.read_text().splitlines())
    except FileNotFoundError:
        return set()


def set_member(path, name, include):
    names = names_in(path)
    if include:
        names.add(name)
    else:
        names.discard(name)
    write_state(path, "".join(n + "\n" for n in sorted(names)))


def package(name):
    return PACKAGES.get(name, name)


def app_packages():
    """APP_PACKAGES, and the package of every program of the team, which
    Sona's own list of those names (team.json)."""
    return APP_PACKAGES | {package(name) for name in read_json(DATA / "team.json", {})}


def software():
    """sona_arch_software.py, beside this file (loaded by its path, as Sona Manager loads
    this one: Python runs isolated, so the folder is not on its path)."""
    import importlib.util
    if "sona_arch_software" not in sys.modules:
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "sona_arch_software.py")
        spec = importlib.util.spec_from_file_location("sona_arch_software", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["sona_arch_software"] = module
        spec.loader.exec_module(module)
    return sys.modules["sona_arch_software"]


def repo_blocks(text):
    """The repositories in pacman.conf's text, in order: [(name, on, first, end)], lines
    first to end (not included). [options] is not one. A commented-out one counts if Sona
    Manager turned it off, or if it is one of Arch's that Arch ships turned off ("#[multilib]");
    pacman.conf's examples ("#[custom]") do not."""
    lines = text.splitlines(keepends=True)
    heads = []
    for i, line in enumerate(lines):
        m = REPO_HEADER.match(line)
        if m:
            # Every header ends the one before it, even an example's.
            counted = not (m[1] and not m[3] and m[2] not in ARCH_REPOS) and m[2] != "options"
            heads.append((i, m[2], m[1] is None, counted))
    blocks = []
    for n, (i, name, on, counted) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        if counted:
            blocks.append((name, on, i, end))
    return blocks


def repo_list(text):
    """[{"name", "on", "where"}]: where its programs come from, in words."""
    lines = text.splitlines()
    rows = []
    for name, on, first, end in repo_blocks(text):
        where = ""
        for line in lines[first + 1:end]:
            m = re.match(r"^#?\s*(Include|Server)\s*=\s*(\S+)", line)
            if m:
                where = ("Arch's mirrors" if m[2] == "/etc/pacman.d/mirrorlist" else
                         "the mirrors in " + m[2] if m[1] == "Include" else m[2])
                break
        rows.append({"name": name, "on": on, "where": where, "arch": name in ARCH_REPOS})
    return rows


def repo_edit(text, op, name, extra=()):
    """pacman.conf's text after one change: on, off, up, down, remove, or add (extra: the
    server and "signed" or "unsigned"). Raises RuntimeError when it may not be done."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    blocks = {b[0]: b for b in repo_blocks(text)}
    if op == "add":
        if name in blocks or name == "options":
            raise RuntimeError(f"There is already a software source called {name}.")
        server, signed = extra
        sig = "Required DatabaseOptional" if signed == "signed" else "Optional TrustAll"
        while lines and not lines[-1].strip():
            lines.pop()
        return "".join(lines) + f"\n[{name}]\nSigLevel = {sig}\nServer = {server}\n"
    if name not in blocks:
        raise RuntimeError(f"There is no software source called {name}.")
    _, on, first, end = blocks[name]
    block = lines[first:end]
    if op in ("off", "remove") and name in KEEP_REPOS:
        raise RuntimeError(f"{name} is Arch's own, which Sona needs. It can't be turned off or removed.")
    if op == "remove" and name == "sona":
        raise RuntimeError("Sona's own software source is needed for Sona's updates.")
    if op == "on":
        if on:
            raise RuntimeError(f"{name} is on already.")
        if REPO_OFF in block[0]:
            block = [block[0].replace(REPO_OFF, "")[1:]] + [
                line[len(REPO_OFF_LINE):] if line.startswith(REPO_OFF_LINE) else line
                for line in block[1:]]
        else:  # Arch's, as Arch ships it: "#[multilib]" and "#Include = ..."
            block = [block[0][1:]] + [re.sub(r"^#\s*", "", line) if REPO_KEY_LINE.match(line)
                                      else line for line in block[1:]]
    elif op == "off":
        if not on:
            raise RuntimeError(f"{name} is off already.")
        block = ["#" + block[0].rstrip("\n") + REPO_OFF + "\n"] + [
            line if not line.strip() or line.startswith("#") else REPO_OFF_LINE + line
            for line in block[1:]]
    elif op == "remove":
        block = []
    elif op in ("up", "down"):
        if name in ARCH_REPOS:
            raise RuntimeError("Arch's own software sources keep their order at the top.")
        order = [b for b in repo_blocks(text) if b[0] not in ARCH_REPOS]
        at = [b[0] for b in order].index(name)
        other = at - 1 if op == "up" else at + 1
        if not 0 <= other < len(order):
            raise RuntimeError(f"{name} is already the {'first' if op == 'up' else 'last'} "
                               "of the other software sources.")
        a, b = sorted((blocks[name], order[other]), key=lambda x: x[2])
        first_a, end_a, first_b, end_b = a[2], a[3], b[2], b[3]
        return "".join(lines[:first_a] + lines[first_b:end_b] + lines[end_a:first_b]
                       + lines[first_a:end_a] + lines[end_b:])
    else:
        raise RuntimeError("Unknown change to the software sources.")
    return "".join(lines[:first] + block + lines[end:])
def last_full_update(new_computer=True):
    """When pacman last carried out a full upgrade, from its log, or when the log begins (a new
    computer; unless new_computer is False). An aware datetime, or None without that. pacman
    writes "starting" before it looks for conflicts and asks whether to go on, so an upgrade
    that failed, or was answered with no, has that line too: only one that was completed
    counts."""
    import datetime
    first = started = last = None
    try:
        with open(PACMAN_LOG, errors="replace") as f:
            for line in f:
                if first is None:
                    first = line
                if "starting full system upgrade" in line:
                    started = line
                elif "[PACMAN] Running '" in line:
                    started = None
                elif started and "transaction completed" in line:
                    last, started = started, None
    except OSError:
        return None
    m = re.match(r"\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)([+-]\d{4}|Z)?\]",
                 last or (first if new_computer else "") or "")
    if not m:
        return None
    when = datetime.datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S")
    zone = m[2] or "Z"
    if zone == "Z":
        return when.replace(tzinfo=datetime.timezone.utc)
    sign = 1 if zone[0] == "+" else -1
    offset = datetime.timedelta(hours=int(zone[1:3]), minutes=int(zone[3:5]))
    return when.replace(tzinfo=datetime.timezone(sign * offset))


def arch_news(since):
    """Arch Linux's news posted after since, newest first: [(date, title, text)]. None when
    the news can't be read (no internet): an update must not wait for it."""
    import datetime
    import email.utils
    import html
    import urllib.request
    import xml.etree.ElementTree as ET
    try:
        request = urllib.request.Request(ARCH_NEWS, headers={"User-Agent": "Sona Manager"})
        with urllib.request.urlopen(request, timeout=8) as reply:
            root = ET.fromstring(reply.read(2_000_000))
    except (OSError, ValueError, ET.ParseError):
        return None
    items = []
    for item in root.iter("item"):
        try:
            when = email.utils.parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if when.tzinfo is None:  # "-0000": the time is in UTC
            when = when.replace(tzinfo=datetime.timezone.utc)
        if since is not None and when <= since:
            continue
        title = " ".join((item.findtext("title") or "").split())
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", item.findtext("description") or "")).split())
        if len(text) > 400:
            text = text[:400].rsplit(" ", 1)[0] + "..."
        items.append((when, title, text))
    items.sort(key=lambda i: i[0], reverse=True)
    return items


def arch_news_text():
    """Arch's news since the last full update, to read before updating; "" when there is
    none or it can't be read."""
    items = arch_news(last_full_update())
    if not items:
        return ""
    parts = [f"{when.strftime('%B')} {when.day}, {when.year}: {title}. {text}".strip()
             for when, title, text in items[:5]]
    more = f" And {len(items) - 5} more." if len(items) > 5 else ""
    return ("Arch Linux has news since this computer was last updated. Some Arch updates need "
            "a step by hand, so read it first. " + " ".join(parts) + more +
            " All of Arch's news: archlinux.org/news.\n\n")


class ChangedWithError(RuntimeError):
    """pacman made the whole change, and something of it reported an error (a hook, say)."""


class ArchBackend:
    name = "Arch Linux"
    is_arch = True
    # All Software and the AUR (sona_arch_software.py).
    tools = staticmethod(software)
    recommended = frozenset(UNITS) | frozenset(ON_DEMAND)
    commands = {"find", "search", "list", "check", "gui", "window", "help", "-h", "--help",
                "add", "install", "remove", "uninstall", "update", "upgrade", "snapshot",
                "snapshots", "undo", "service", "services", "backup", "restore-files",
                "save-setup", "restore-setup", "apply-setup", "info", "summary", "health",
                "hardware", "autologin", "kids", "face", "user-add", "user-remove", "user-admin", "user-accessibility",
                "user-shell", "drive-check", "drive-repair", "drive-format",
                "drives", "drive-use", "drive-stop", "drive-look", "drive-erase",
                "password", "passwd", "braille", "set", "unset", "set-time", "whats-new",
                "whatsnew", "what-changed", "speech-rate", "speech-refresh", "display-restore",
                "manual", "tour", "support", "support-key", "sighted-help", "sightedhelp", "wifi", "wi-fi",
                "fingerprint", "game", "teamtalk-sounds",
                "printer-find", "printer-add", "printer-remove", "clean",
                "clean-schedule", "clean-scheduled", "clean-home-scheduled", "maker-pins",
                "hold", "unhold", "holds", "try", "download-trial", "edition",
                "add-deps", "add-built", "add-built-deps", "aur-find", "aur-add", "aur-updates",
                "needs", "mic-effects", "app-updates", "notify", "repo", "repos",
                "pacnew", "pacnews", "orphans", "unlock", "keyring-fix",
                "mirrors", "mirror-list", "downgrade", "versions", "kernel", "kernels",
                "firewall", "firewall-status",
                # Reset this computer (reset below), and the note of how it was set up.
                "reset", "reset-record"}
    include_flatpak = True
    search_message = "Searching the local pacman package lists."
    install_hint = "To install a package and update Arch, run sona add NAME."
    update_hint = " Run sona update to update Arch."

    @staticmethod
    def query(command, empty_code=None, timeout=120):
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                env=dict(os.environ, LC_ALL="C"))
        if result.returncode == 0:
            return result.stdout.splitlines()
        if result.returncode == empty_code and not NO_LIST.sub("", result.stderr).strip():
            return []
        if command[0] in ("pkexec", "sudo") and "download-trial" in command:
            raise RuntimeError("Could not download the trial. No program was installed.")
        raise RuntimeError(result.stderr.strip() or f"{command[0]} failed.")

    def search(self, words):
        # pacman prints a repository/name line followed by an indented description.
        lines = self.query(["pacman", "-Ss", "--color", "never", "--", *words], 1)
        packages = {}
        current = None
        for line in lines:
            if not line.strip():
                continue
            if line[0].isspace():
                if current is not None:
                    current[2] = (current[2] + " " + line.strip()).strip()
                continue
            fields = line.split()
            if len(fields) < 2 or "/" not in fields[0]:
                raise RuntimeError("Could not read pacman's search results.")
            name = fields[0].split("/", 1)[1]
            # Keep the first repository's version, following pacman's priority.
            current = None
            if name not in packages:
                current = packages[name] = [name, fields[1], ""]
        if not packages:
            self.need_lists()
        return [tuple(row) for row in packages.values()]

    def need_lists(self):
        """Nothing was found: is that because nothing can be?"""
        if self.no_lists_yet():
            raise RuntimeError(software().NO_LISTS_YET)

    def no_lists_yet(self):
        """Whether Arch's own lists of programs are missing, as on a computer fresh from the
        install disc: then nothing can be found."""
        try:
            return any(name in KEEP_REPOS for name in self.without_list())
        except (RuntimeError, OSError, subprocess.SubprocessError):
            return False

    def installed(self):
        return self.query(["pacman", "-Qqe"], 1)

    def list_programs(self):
        names = self.installed()
        print("Explicitly installed packages:")
        print("\n".join(names) or "None.")

    # The software sources that the last update or check for updates went on without, and the
    # apps that the last update of the apps could not install.
    left_out = stuck = ()

    def unchecked(self):
        """What the last check for updates could not look at, in words."""
        if not self.left_out:
            return ""
        many = len(self.left_out) > 1
        return (f"The software source{'s' if many else ''} {say_list(self.left_out)} did not work, so there may be "
                f"more updates from {'them' if many else 'it'}.")

    update_question = "Update the whole Arch system from its configured repositories?"
    # Something of Arch is new nearly every day. "sona notify" asks about it once a week, as
    # often as Sona's weekly release asks on NixOS.
    ASK_DAYS = 7

    def time_to_ask(self):
        """Whether the person should be asked about updates now (sona notify). On a computer
        that was never updated, from the first login on: it is as old as its install disc."""
        import datetime
        last = last_full_update(new_computer=False)
        now = datetime.datetime.now(datetime.timezone.utc)
        return last is None or now - last >= datetime.timedelta(days=self.ASK_DAYS)

    def what_is_new(self, names):
        """The packages that have new versions, in words. There can be hundreds, so of many
        it names five: programs in the menu, if there are any."""
        if len(names) <= 5:
            return say_list(names)
        try:
            menu = software().desktop_entries()
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            menu = {}
        known = sorted(names, key=lambda name: name not in menu)[:5]
        return f"{len(names)} packages, {say_list(sorted(known))} among them"

    def waits_for_you(self):
        """The newer versions in the AUR, as the NixOS side tells of those in Sona Community."""
        rows = software().aur_outdated()
        if not rows:
            return []
        many = len(rows) > 1
        return [([f"{name} {new}" for name, _, new in rows],
                 f"The AUR has {'newer versions' if many else 'a newer version'} of "
                 f"{self.what_is_new([name for name, *_ in rows])}. You can update "
                 f"{'them' if many else 'it'} in Sona Manager, All Software: Update AUR packages.", False)]

    def holds_in_the_way(self, names):
        """What keeps these updates from being installed, in words, or "". Sona stops the whole
        update when a package on hold would change (transaction), so there is nothing to ask."""
        held = sorted(self.holds().intersection(names))
        if not held:
            return ""
        return (f"{say_list(held)} {'are' if len(held) > 1 else 'is'} on hold, and Arch can only be updated as a "
                "whole, so nothing can be installed now. To update, release the hold: Sona Manager, Updates, "
                "Hold a package or release a hold.")

    @staticmethod
    def updated_since(when):
        """Whether the whole system was updated since then, also with pacman or an AUR helper."""
        last = last_full_update()
        return last is not None and last.timestamp() > when

    def updates(self):
        self.left_out = []
        # pacman-contrib uses a separate sync database. Never run pacman -Sy.
        if not shutil.which("checkupdates"):
            raise RuntimeError("Install pacman-contrib to check for updates.")
        try:
            lines = self.query(["checkupdates"], 2)
        except RuntimeError:
            lines = self.updates_without_silent()
            if lines is None:
                raise
        return [line.split()[0] for line in lines if line.strip()]

    def updates_without_silent(self):
        """checkupdates fails when a single source does not answer (silent_sources), and
        does not say which. This asks as it does, in its own database, and then without
        those that don't answer. None when that is not why it failed."""
        base = ["pacman", "--dbpath", os.path.join(os.environ.get("TMPDIR") or "/tmp",
                                                   f"checkup-db-{os.getuid()}"),
                "--logfile", "/dev/null", "--color", "never"]
        without, conf = [], str(PACMAN_CONF)
        with tempfile.TemporaryDirectory(prefix="sona-check-") as folder:
            while True:
                said = subprocess.run(["fakeroot", "--", *base, "-Sy", "--disable-sandbox", "--config", conf],
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                      env=dict(os.environ, LC_ALL="C"), timeout=300)
                if said.returncode == 0:
                    self.left_out = without
                    # In brackets: a program that pacman.conf says to leave alone.
                    return [line for line in self.query([*base, "-Qu", "--config", conf], 1)
                            if "[" not in line]
                silent = self.silent_sources((said.stdout + said.stderr).splitlines(), without)
                if not silent:
                    return None
                without += silent
                conf = self.conf_without(without, folder)

    def silent_sources(self, lines, known=()):
        """The software sources that stopped pacman, by its own words, because none of their
        servers gave a file, besides the ones known already. One of them stops the updates of
        all the others, Arch's too, so an update leaves them out for that time. Only those that
        are neither Arch's nor Sona's: Arch must not move ahead of the screen reader and the
        desktop."""
        if not any(NOT_ALL.search(line) for line in lines):
            return []
        given_up = {m[1] for m in map(GIVEN_UP.search, lines) if m}
        failed = {}  # each file, and the servers that did not give it
        for m in filter(None, map(NOT_FETCHED.search, lines)):
            failed.setdefault(m[1], set()).add(m[2])
        lists = self.source_lists()
        names = [r["name"] for r in self.repos() if r["on"]]
        silent = []
        for at, name in enumerate(names):
            if name in ARCH_REPOS or name in known:
                continue
            servers = self.query(["pacman-conf", "--repo", name, "Server"])
            if not servers or any(SONA_REPO_SERVER in s for s in servers):
                continue
            # What comes from it must stay as it is (conf_without). With no list of it, nobody can
            # say what that is, unless Arch's sources come first anyway.
            if name not in lists and any(n in ARCH_REPOS for n in names[at + 1:]):
                continue
            hosts = {urlsplit(s).netloc.rpartition("@")[2] for s in servers}
            # A list is called NAME.db. A package's file tells its name: NAME-VERSION-RELEASE-x86_64.pkg.tar.zst
            if hosts <= given_up or any(
                    hosts <= given_up | servers_ and (file == name + ".db" or file.rsplit("-", 3)[0] in lists.get(name, ()))
                    for file, servers_ in failed.items()):
                silent.append(name)
        return silent

    def source_lists(self):
        """{software source: its programs}, by the lists that were fetched last, in the order of
        pacman.conf. One whose list was never fetched is not in it."""
        lists = {}
        for line in self.query(["pacman", "-Sl"], 1):
            source, name = line.split()[:2]
            lists.setdefault(source, set()).add(name)
        return lists

    def come_from(self, sources):
        """The programs that pacman takes from these sources: the first source that has a program
        is the one it comes from."""
        found, seen = set(), set()
        for source, names in self.source_lists().items():
            if source in sources:
                found |= names - seen
            seen |= names
        return found

    def conf_without(self, sources, folder):
        """A copy of pacman.conf, in folder, in which these sources are off, and what is
        installed from them stays as it is: without that, the same program from another source
        would come in its place."""
        text = PACMAN_CONF.read_text()
        for name in sources:
            text = repo_edit(text, "off", name)
        # One on a line: pacman reads 4096 characters of a line at most.
        stay = self.come_from(sources).intersection(self.query(["pacman", "-Qq"]))
        text += "\n[options]\n" + "".join(f"IgnorePkg = {name}\n" for name in sorted(stay))
        conf = Path(folder, "pacman.conf")
        conf.write_text(text)
        return str(conf)

    actions = {"add": "add", "install": "add", "remove": "remove", "uninstall": "remove",
               "update": "update", "upgrade": "update", "snapshot": "snapshot",
               "snapshots": "snapshots", "undo": "undo", "hold": "hold", "unhold": "unhold",
               # For the AUR (sona_arch_software.py): its repository dependencies, and the
               # packages built from it by the person.
               "add-deps": "add-deps", "add-built": "add-built", "add-built-deps": "add-built-deps",
               # Software sources: pacman.conf's repositories (repo_change).
               "repo": "repo",
               # Package upkeep (upkeep_change).
               "pacnew": "pacnew", "unlock": "unlock", "keyring-fix": "keyring-fix",
               # Arch's mirrors (mirrors_change).
               "mirrors": "mirrors",
               # An older version of one package (downgrade).
               "downgrade": "downgrade",
               # Kernels (kernel_change).
               "kernel": "kernel",
               # The firewall (firewall_change).
               "firewall": "firewall"}
    help = """Sona Manager for Arch Linux
    sona gui            open Sona Manager
    sona try NAME       run a program without installing it
    sona service        list services. Use sona service NAME on or off
    sona service --all  search installed system services
    sona edition        show available Minimal and Full programs
    sona autologin USER log in automatically with LightDM. Use off to ask for a password
    sona kids list      list Sona Kids accounts. Use kids on USER or kids off USER
    sona kids reader USER on or off  choose speech for a child's Sona session
    sona face on or off enable or disable an existing Howdy configuration
    sona info           read the hardware summary
    sona hardware       check for missing drivers
    sona health         check speech, sound, services and updates
    sona braille        check the braille display settings
    sona mic-effects    microphone effects: on noise, off, list (when installed)
    sona backup DIR     back up files. Use restore-files DIR to put them back
    sona save-setup DIR save programs and settings. Restore with restore-setup DIR
    sona whats-new      read what changed in Sona
    sona holds          list packages protected from changes
    sona repos          list the software sources (pacman's repositories)
    sona repo on NAME   turn a source on; off, up, down and remove work the same way
    sona repo add NAME https://ADDRESS signed [KEY [https://KEY-FILE]]
                        add a source (unsigned for one with no key)
    sona repo multilib on or off    Arch's 32-bit programs (for Steam and Wine)
    sona repo undo      put the sources back as they were before the last change
    sona repo lists     get the lists of programs that this computer doesn't have yet
    sona pacnews        settings files an update brought a new version of
    sona pacnew keep FILE.pacnew   keep yours; use instead of keep takes the new one
    sona orphans        packages installed for others that nothing needs now
    sona keyring-fix    make pacman's keys again, then update (for signature errors)
    sona unlock         remove pacman's lock after a crash (db.lck)
    sona mirror-list    the mirrors Arch's programs come from now
    sona mirrors fastest COUNTRY   the fastest mirrors in a country (DE, US...), or all
    sona mirrors undo   put the mirrors back as they were before the last change
    sona versions NAME  the older versions of a package that can be put back
    sona downgrade NAME VERSION   put back an older version (then hold it to keep it)
    sona kernels        the kernels on this computer, and which one is running
    sona kernel add linux-lts   add a kernel (linux, linux-lts, linux-zen, linux-hardened)
    sona kernel remove NAME     remove one that is not running, if another is left
    sona firewall-status            whether the firewall is on, and the open ports
    sona firewall on (or off)       turn the firewall on or off
    sona firewall open 8080/tcp [NAME]   open a port; close takes it away again
    sona firewall sona              open Sona's own ports (Jukebox, AirPlay, printers...)
    sona hold NAME      block transactions that would change this package
    sona unhold NAME    allow updates to this package again
    sona find WORDS     search configured repositories
    sona aur-find WORDS search the AUR
    sona aur-add NAME   build a package from the AUR as you, then install it
    sona aur-updates    list AUR packages with a newer version
    sona needs NAME     what a package needs, and what needs it
    sona list           list explicitly installed packages
    sona add NAME...    install packages and update the system
    sona remove NAME... remove only the packages named
    sona check          check for updates without changing the system database
    sona update         update the whole system from configured repositories,
                        after telling you Arch's news since the last update;
                        then the programs from Flathub
    sona update apps    only Sona's apps and the programs from Flathub
    sona update flathub only your own programs from Flathub (no password)
    sona app-updates on or off   update the apps by themselves every day
    sona snapshot       make a root restore point with Snapper
    sona snapshots      list Sona restore points
    sona undo NUMBER    select a restore point for the next boot
    sona reset keep-files   put the programs, services and settings back to how Sona was set
                        up, keeping files and accounts; each account's settings at the restart
    sona reset everything   the same, and remove every account and its files; a talking setup
                        makes a new account at the restart (--no-wifi removes Wi-Fi networks too)
Recovery requires a configured Snapper root. See the Arch guide for boot requirements."""

    @staticmethod
    def invoker():
        """The person a root change was asked for by (pkexec or sudo)."""
        for key in ("PKEXEC_UID", "SUDO_UID"):
            if os.environ.get(key, "").isdigit():
                return int(os.environ[key])
        return None

    @staticmethod
    def validate(action, args):
        if action in ("add-built", "add-built-deps"):
            allowed_built = software().allowed_built
            uid = ArchBackend.invoker() if os.geteuid() == 0 else os.getuid()
            if not args or uid is None or not all(allowed_built(a, uid) for a in args):
                raise RuntimeError("Only packages Sona Manager built from the AUR for you can be "
                                   "installed this way.")
            return
        if action == "add-deps":
            action = "add"
        if action in ("add", "remove", "hold", "unhold"):
            if not args or any(not re.fullmatch(r"[a-z0-9@_+][a-z0-9@_+.\-]*", n) for n in args):
                raise RuntimeError("Give one or more exact Arch package names, without options or paths.")
            if action == "remove":
                blocked = [n for n in args if n in PROTECTED or n.startswith(PROTECTED_PREFIXES)]
                if blocked:
                    raise RuntimeError("Sona protects speech, sound, the desktop and system tools. "
                                       "Cannot remove " + ", ".join(blocked) + ".")
        elif action == "undo":
            if len(args) != 1 or not re.fullmatch("[1-9][0-9]{0,9}", args[0]):
                raise RuntimeError("Use sona snapshots, then sona undo NUMBER.")
        elif action == "repo":
            op = args[0] if args else ""
            ok = {"on": 2, "off": 2, "up": 2, "down": 2, "remove": 2, "multilib": 2, "undo": 1, "lists": 1}
            if op in ok:
                good = len(args) == ok[op] and (
                    op in ("undo", "lists") or (op == "multilib" and args[1] in ("on", "off"))
                    or (op != "multilib" and bool(REPO_NAME.fullmatch(args[1]))))
            elif op == "add":
                good = (len(args) in (4, 5, 6) and bool(REPO_NAME.fullmatch(args[1]))
                        and bool(REPO_SERVER.fullmatch(args[2])) and args[3] in ("signed", "unsigned")
                        and (len(args) == 4 or (args[3] == "signed"
                                                and bool(re.fullmatch(r"[0-9A-F]{40}", args[4]))))
                        and (len(args) < 6 or bool(REPO_SERVER.fullmatch(args[5]))))
            else:
                good = False
            if not good:
                raise RuntimeError("Say it like this: sona repo on NAME (or off, up, down, remove), "
                                   "sona repo add NAME https://ADDRESS signed [KEY FINGERPRINT [https://KEY-FILE]], "
                                   "sona repo multilib on, sona repo lists, or sona repo undo.")
        elif action == "pacnew":
            if (len(args) != 2 or args[0] not in ("keep", "use") or not args[1].endswith(".pacnew")
                    or ArchBackend.pacnew_path(args[1]) is None):
                raise RuntimeError("Say it like this: sona pacnew keep FILE.pacnew, or sona pacnew use "
                                   "FILE.pacnew, with a file sona pacnews lists.")
        elif action == "firewall":
            op = args[0] if args else ""
            good = ((op in ("on", "off", "sona") and len(args) == 1)
                    or (op == "close" and len(args) == 2 and ArchBackend.port_spec(args[1]))
                    or (op == "open" and len(args) in (2, 3) and ArchBackend.port_spec(args[1])
                        and (len(args) == 2 or bool(FIREWALL_NAME.fullmatch(args[2])))))
            if not good:
                raise RuntimeError("Say it like this: sona firewall on (or off), sona firewall open "
                                   "8080/tcp [NAME], sona firewall close 8080/tcp, or sona firewall sona.")
        elif action == "kernel":
            if not (len(args) == 2 and args[0] in ("add", "remove") and args[1] in KERNELS):
                raise RuntimeError("Say it like this: sona kernel add NAME or sona kernel remove NAME, "
                                   "with NAME one of " + ", ".join(KERNELS) + ".")
        elif action == "downgrade":
            if not (len(args) == 2 and re.fullmatch(r"[a-z0-9@_+][a-z0-9@_+.\-]*", args[0])
                    and re.fullmatch(r"(?:[0-9]+:)?[A-Za-z0-9._+~]+-[0-9.]+", args[1])):
                raise RuntimeError("Say it like this: sona downgrade NAME VERSION, with a version "
                                   "sona versions NAME lists.")
            if args[0] in PROTECTED or args[0].startswith(PROTECTED_PREFIXES):
                raise RuntimeError(f"{args[0]} is part of speech, sound, the desktop or the system. "
                                   "Sona Manager doesn't put back an older version of it on its own; "
                                   "choose a restore point instead.")
        elif action == "mirrors":
            if not (args == ["undo"] or (len(args) == 2 and args[0] == "fastest"
                                         and (args[1] == "all" or re.fullmatch(r"[A-Z]{2}", args[1])))):
                raise RuntimeError("Say it like this: sona mirrors fastest DE (a country's two letters, "
                                   "or all), or sona mirrors undo.")
        elif action in ("unlock", "keyring-fix"):
            if args:
                raise RuntimeError("Unexpected arguments. Run sona help.")
        elif action == "update-apps":
            if not args or set(args) - app_packages():
                raise RuntimeError("Only Sona's app packages are updated this way.")
        elif action not in ("update", "snapshot", "snapshots") or args:
            raise RuntimeError("Unexpected arguments. Run sona help.")

    @staticmethod
    def question(action, args):
        names = ", ".join(args)
        if action == "repo":
            return ArchBackend.repo_question(args)
        if action == "pacnew":
            original = args[1][:-len(".pacnew")]
            return (f"Keep your {original} and delete the new version beside it?" if args[0] == "keep" else
                    f"Use the new version of {original}? Yours is kept in /var/lib/sona-manager/pacnew-replaced.")
        if action == "firewall":
            if args[0] == "on":
                return ("Turn the firewall on? Other computers can then reach only the ports you open "
                        "here. Programs on this computer can still reach the internet.")
            if args[0] == "off":
                return "Turn the firewall off? Every port this computer listens on can then be reached."
            if args[0] == "sona":
                return ("Open Sona's own ports: " + "; ".join(
                    f"{p['port']}/{p['proto']} ({p['name']})" for p in ArchBackend.sona_ports()) + "?")
            if args[0] == "open":
                return f"Open port {args[1]} to other computers?"
            return f"Close port {args[1]}?"
        if action == "kernel":
            if args[0] == "add":
                return (f"Add {args[1]}, {KERNELS[args[1]]}? It is added to the boot menu (under Advanced "
                        "options), and the whole Arch system is updated with it.")
            return f"Remove the kernel {args[1]}? It goes from the boot menu too."
        if action == "downgrade":
            return (f"Put back version {args[1]} of {args[0]}? Arch is made to have every package at "
                    "its newest, so an older one can stop other programs working; pacman refuses if it "
                    "sees that. A restore point is made first. To keep it until you say, hold it "
                    "afterwards (Hold a package).")
        if action == "mirrors":
            if args[0] == "undo":
                return "Put Arch's mirrors back as they were before the last change?"
            where = "anywhere" if args[1] == "all" else "in " + args[1]
            return (f"Choose the fastest of Arch's mirrors {where}? Each is tried from here, which takes "
                    "a minute or two. The list used now is kept, to go back to.")
        if action == "unlock":
            return ("Remove pacman's lock? Only do this when no program is installing or updating: "
                    "after a crash or a power cut.")
        if action == "keyring-fix":
            return ("Make pacman's package keys again from Arch's and Sona's keyring packages, then "
                    "update the whole Arch system? This fixes errors about signatures and unknown keys.")
        # Before a full update, Arch's news (an update that installs a program is one too).
        news = arch_news_text() if action in ("update", "add", "add-deps") else ""
        return news + {
            "hold": f"Block updates that would change {names}?",
            "unhold": f"Allow changes to {names} again?",
            "add": f"Install {names} and update the whole Arch system?",
            "add-deps": f"Install {names}, needed to build from the AUR, and update the whole Arch system?",
            "add-built": f"Install {names}, built from the AUR?",
            "add-built-deps": f"Install {names}, built from the AUR as dependencies?",
            "remove": f"Remove {names} from this computer?",
            "update": ArchBackend.update_question,
            "snapshot": "Create a Snapper restore point for the root filesystem?",
            "undo": (f"Restore the entire system root from point {names} at the next boot? "
                     "Later changes to system files will be lost. Save your work first."),
        }[action]

    @staticmethod
    def repo_question(args):
        op, name = args[0], (args[1] if len(args) > 1 else "")
        if op == "add":
            trust = (" Its programs are checked against its signing key." if args[3] == "signed"
                     else " It is not signed, so nothing checks that its programs are really its.")
            return (f"Add the software source {name}, at {args[2]}? Add only sources you trust: "
                    "their programs can change anything on this computer." + trust)
        return {
            "on": f"Turn on the software source {name}?",
            "off": f"Turn off the software source {name}? Programs from it get no updates until it is on again.",
            "up": f"Move {name} up? Pacman takes a program from the first source that has it.",
            "down": f"Move {name} down? Pacman takes a program from the first source that has it.",
            "remove": f"Remove the software source {name}? Programs installed from it stay, but get no more updates.",
            "multilib": (f"Turn {name} Arch's 32-bit programs (multilib), for Steam and Wine?"),
            "undo": "Put the software sources back as they were before the last change?",
            "lists": "Get the lists of programs that this computer doesn't have yet?",
        }[op]

    @staticmethod
    def repos():
        return repo_list(PACMAN_CONF.read_text())

    def repos_text(self):
        return "\n".join(f"{r['name']}: {'on' if r['on'] else 'off'}" + (f", {r['where']}" if r["where"] else "")
                         for r in self.repos()) or "No software sources."

    def check_sources(self, text, log, sync):
        """Stops with an error unless pacman reads text as its pacman.conf and, with sync,
        can fetch every source's package list (into a scratch database: the real lists stay
        as they are, so nothing moves ahead of the system)."""
        with tempfile.TemporaryDirectory(prefix="sona-sources-", dir=SCRATCH) as tmp:
            # pacman downloads as its own user (DownloadUser, alpm), which must reach the lists.
            os.chmod(tmp, 0o755)
            conf = Path(tmp, "pacman.conf")
            conf.write_text(text)
            self.query(["pacman-conf", "--config", str(conf), "--repo-list"])
            if not sync:
                return
            db = Path(tmp, "db")
            db.mkdir()
            real = (self.query(["pacman-conf", "DBPath"]) or ["/var/lib/pacman/"])[0]
            os.symlink(os.path.join(real, "local"), db / "local")
            log("Progress: Trying the software sources.")
            result = subprocess.run(["pacman", "-Sy", "--config", str(conf), "--dbpath", str(db),
                                     "--noconfirm", "--noprogressbar", "--color", "never"],
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                    env=dict(os.environ, LC_ALL="C"), timeout=600)
            if result.returncode:
                why = " ".join((result.stderr or result.stdout).strip().splitlines()[-3:])
                raise RuntimeError("Nothing changed: the software sources could not all be read. " + why)

    def repo_change(self, args, log):
        op = args[0]
        if op == "lists":
            self.fetch_missing_lists(log)
            return ("This computer has the lists of programs of its software sources now."
                    + self.no_answer(self.without_list()))
        current = PACMAN_CONF.read_text()
        before = STATE / "pacman.conf.before"
        key = args[4] if op == "add" and len(args) > 4 else None
        key_url = args[5] if op == "add" and len(args) > 5 else None
        if op == "undo":
            if not before.exists():
                raise RuntimeError("There is no change to the software sources to undo.")
            new, done = before.read_text(), "The software sources are as they were before the last change."
        elif op == "multilib":
            new = repo_edit(current, args[1], "multilib")
            done = f"Multilib, Arch's 32-bit programs, is {args[1]}."
        elif op == "add":
            new = repo_edit(current, "add", args[1], (args[2], args[3]))
            done = f"Added the software source {args[1]}."
        else:
            new = repo_edit(current, op, args[1])
            done = {"on": "Turned on", "off": "Turned off", "up": "Moved up", "down": "Moved down",
                    "remove": "Removed"}[op] + f" the software source {args[1]}."
        new_key = False
        if key:
            def has_key():
                return subprocess.run(["pacman-key", "--list-keys", key],
                                      capture_output=True).returncode == 0
            if not has_key():
                log("Progress: Getting the source's signing key.")
                new_key = True
                if key_url:
                    import urllib.request
                    try:
                        with urllib.request.urlopen(key_url, timeout=30) as reply:
                            data = reply.read(1_000_000)
                    except (OSError, ValueError) as e:
                        raise RuntimeError(f"Nothing changed: the key's file could not be fetched ({e}).") from None
                    with tempfile.NamedTemporaryFile(prefix="sona-key-", dir=SCRATCH) as f:
                        f.write(data)
                        f.flush()
                        self.query(["pacman-key", "--add", f.name], timeout=180)
                    if not has_key():
                        raise RuntimeError(f"Nothing changed: the key's file does not have the key {key}.")
                else:
                    try:
                        self.query(["pacman-key", "--recv-keys", key], timeout=180)
                    except RuntimeError:
                        raise RuntimeError(f"Nothing changed: the key servers don't have the key {key}. "
                                           "Give the address of the key's file too.") from None
            self.query(["pacman-key", "--lsign-key", key], timeout=180)
        try:
            self.check_sources(new, log, sync=op in ("on", "add", "undo")
                               or (op == "multilib" and args[1] == "on"))
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            if new_key:
                subprocess.run(["pacman-key", "--delete", key], capture_output=True)
            raise
        write_state(before, current)
        with tempfile.NamedTemporaryFile("w", dir=PACMAN_CONF.parent, prefix=".pacman.conf.",
                                         delete=False) as f:
            f.write(new)
        os.chmod(f.name, 0o644)
        os.replace(f.name, PACMAN_CONF)
        return done + " It counts from the next update. To go back: Put the sources back as they were."

    def change_cli(self, argv, log, whole_update):
        """A change, asked for in a terminal or by the window. whole_update
        is given the update of everything, and whether it is the nightly one:
        it does it, says how it went, and does what comes after that
        (update_and_flathub)."""
        action, args = self.actions[argv[0]], argv[1:]
        scheduled = action == "update" and args[-1:] == ["--scheduled"]
        if scheduled:
            args = args[:-1]
        # Only the authenticated child accepts a confirmation from its parent.
        confirmed = os.geteuid() == 0 and args[:1] == ["--confirmed"]
        if confirmed:
            args = args[1:]
        try:
            self.validate(action, args)
            if not confirmed and action != "snapshots":
                if not sys.stdin.isatty() or input(self.question(action, args) +
                                                   " Type yes to continue. ").strip().lower() != "yes":
                    log("Cancelled. Nothing changed.")
                    return 1
            if os.geteuid() != 0:
                # Never escalate a checkout, downloaded file or PATH-selected copy.
                return subprocess.run(["/usr/bin/sudo", "--", PROGRAM, action,
                                       "--confirmed", *args]).returncode
            signal.signal(signal.SIGHUP, signal.SIG_IGN)

            def change():
                with open(LOCK_FILE, "a") as lock:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise RuntimeError("Another Sona change is running. Try again when it finishes.") from None
                    return self.change(action, args, log)
            if action == "update":
                whole_update(change, scheduled)
            else:
                log(change())
            return 0
        except (OSError, RuntimeError, subprocess.TimeoutExpired, EOFError) as e:
            log(f"Error: {e}")
            return 1

    def change(self, action, args, log, without=()):
        self.validate(action, args)
        if action == "snapshots":
            rows = self.snapshots()
            return "\n".join(f"{n}: {desc}" for n, desc in rows.items()) or "No Sona restore points."
        if PENDING.exists():
            raise RuntimeError("A restore point has been selected. Restart before making more changes.")
        if action == "repo":
            return self.repo_change(args, log)
        if action == "mirrors":
            return self.mirrors_change(args, log)
        if action == "downgrade":
            return self.downgrade(args, log)
        if action == "kernel":
            return self.kernel_change(args, log)
        if action == "firewall":
            return self.firewall_change(args, log)
        if action in ("pacnew", "unlock", "keyring-fix"):
            return self.upkeep_change(action, args, log)
        if action in ("hold", "unhold"):
            held = self.holds()
            if action == "hold":
                missing = set(args) - set(self.query(["pacman", "-Qq"]))
                if missing:
                    raise RuntimeError("Not installed: " + ", ".join(sorted(missing)))
                held.update(args)
            else:
                held.difference_update(args)
            write_state(STATE / "holds", "".join(n + "\n" for n in sorted(held)))
            return "Packages on hold: " + (", ".join(sorted(held)) or "none") + "."
        if action == "snapshot":
            return "Created restore point " + self.snapshot("manual") + "."
        if action == "undo":
            return self.restore(args[0])
        # Do not let a group, virtual provider or file path expand a request.
        if args and action not in ("add-built", "add-built-deps"):
            if action in ("add", "add-deps"):
                self.fetch_missing_lists(log)
            available = set(self.query(["pacman", "-Qq" if action == "remove" else "-Slq"]))
            missing = [n for n in args if n not in available]
            if missing:
                where = "installed packages" if action == "remove" else "the local repository lists"
                raise RuntimeError("Not found in " + where + ": " + ", ".join(missing) + "."
                                   + ("" if action == "remove" else self.no_answer(self.without_list())))
        if action == "remove":
            for item in Path("/usr/lib/modules").glob("*/pkgbase"):
                if item.read_text().strip() in args:
                    raise RuntimeError("Sona cannot remove an installed kernel.")
        if SNAP_CONFIG.exists():
            number = self.snapshot(("before " + action + " " + " ".join(args)).strip()[:160])
            log(f"Progress: Created root restore point {number}.")
        else:
            log("Progress: No Snapper root configuration. No restore point will be made.")
        self.left_out, self.stuck = [], []
        if action == "update-apps":
            warning = self.transaction_of_apps(args, log, without)
            args = [name for name in args if name not in self.stuck]
        else:
            warning = self.transaction(action, args, log)
        if action == "remove":
            result = "Removed " + ", ".join(args) + "."
        elif action in ("add-built", "add-built-deps"):
            result = "Installed " + ", ".join(os.path.basename(a) for a in args) + "."
        elif action == "add-deps":
            result = "Installed what the AUR package needs: " + ", ".join(args) + "."
        elif action == "add":
            result = "Installed or already up to date: " + ", ".join(args) + "."
        elif action == "update-apps":
            result = "Updated: " + ", ".join(args) + "."
        else:
            result = "Arch update completed."
        if self.left_out:
            many = len(self.left_out) > 1
            result += (f" The software source{'s' if many else ''} {say_list(self.left_out)} did not work, so "
                       f"{'their' if many else 'its'} programs stay as they are. The next update tries again.")
        return result + (" Pacman reported warnings. Read /var/log/sona-manager-pacman.log." if warning else "")

    def transaction_of_apps(self, names, log, without):
        """All of them at once. When that fails, each by itself, with the one restore point
        that there is, so that one that can't be installed (another package has a file of it,
        say) stops no other. Those that could not are in self.stuck. An error that came after
        the change ends it: nothing is left to try, and the person has to hear of it."""
        if len(names) > 1:
            try:
                return self.transaction("update-apps", names, log, without=without)
            except ChangedWithError:
                raise
            except RuntimeError:
                pass
        warning = False
        for name in names:
            try:
                warning = self.transaction("update-apps", [name], log, without=without,
                                           again=len(names) > 1) or warning
            except ChangedWithError:
                raise
            except RuntimeError as e:
                self.stuck.append(name)
                if len(self.stuck) == len(names):
                    raise
                log(f"Progress: {name} could not be updated. {e}")
        return warning

    def signed_source(self, repo):
        """True when pacman requires every package of this source to be signed. A source
        with no SigLevel of its own (Arch's, as Arch writes pacman.conf) has the one in
        [options]; pacman-conf --repo then says nothing."""
        try:
            level = set(self.query(["pacman-conf", "--repo", repo, "SigLevel"])
                        or self.query(["pacman-conf", "SigLevel"]))
        except RuntimeError:
            return False
        return bool(level & {"Required", "PackageRequired"}) and not level & {
            "Optional", "Never", "PackageOptional", "PackageNever"}

    def transaction(self, action, args, log, replaced=(), without=(), again=False):
        # Even a full upgrade can silently accept a replacement with --noconfirm.
        # Have libalpm check its *actual* removal set under its transaction lock.
        # Allow only explicit, validated -R targets, and (replaced) the packages that
        # Arch's or Sona's signed repositories replace, as pacman itself said in a first
        # try. Never disable dependency checks. without: the sources to leave out this time,
        # because they did not work, twice (again: this is the second time).
        with tempfile.TemporaryDirectory(prefix="sona-hooks-", dir=HOOK_SCRATCH) as hooks:
            exclude = "".join(f"Target = !{n}\n" for n in args) if action == "remove" else ""
            exclude += "".join(f"Target = !{n}\n" for n in replaced)
            # pacman hands the guard the names of the packages it would remove (NeedsTargets,
            # one per line); the guard writes them down, so the person hears which, and stops.
            going = Path(hooks, "removing")
            stop = Path(hooks, "stop.sh")
            stop.write_text(f"cat > '{going}'\nexit 1\n")
            Path(hooks, "00-sona-protect.hook").write_text(
                "[Trigger]\nType = Package\nOperation = Remove\nTarget = *\n" + exclude +
                "\n[Action]\nWhen = PreTransaction\nAbortOnFail\nNeedsTargets\n"
                f"Description = Sona blocked an unexpected package removal\nExec = /bin/sh {stop}\n")
            held = self.holds()
            if held:
                # An ignore flag risks leaving Arch partly upgraded. Abort the
                # entire transaction if libalpm would touch a held package.
                Path(hooks, "01-sona-holds.hook").write_text(
                    "[Trigger]\nType = Package\nOperation = Remove\nOperation = Upgrade\n"
                    "Operation = Install\n" + "".join(f"Target = {n}\n" for n in sorted(held)) +
                    "\n[Action]\nWhen = PreTransaction\nAbortOnFail\n"
                    "Description = Sona stopped a change to a held package\nExec = /usr/bin/false\n")
            # Keep the administrator's hooks even on systems with custom HookDir.
            folders = [d for d in self.query(["pacman-conf", "HookDir"]) if os.path.isdir(d)]
            flags = [part for folder in [*folders, hooks] for part in ("--hookdir", folder)]
            operation = {"remove": ["-R"], "add-deps": ["-Syu", "--needed", "--asdeps"],
                         # Sona's apps only, from the lists as they are (sync_sona_repo).
                         "update-apps": ["-S", "--needed"],
                         "add-built": ["-U", "--needed"],
                         "add-built-deps": ["-U", "--needed", "--asdeps"],
                         # One older package file, from the cache or the archive (downgrade).
                         "downgrade": ["-U"]}.get(action, ["-Syu", "--needed"])
            if replaced:
                # The second try uses the package lists the first one was judged on.
                operation = ["-Su", *operation[1:]]
            if without:
                flags += ["--config", self.conf_without(without, hooks)]
            command = ["pacman", *operation, *flags, "--color", "never", "--noconfirm",
                       "--noprogressbar", "--", *args]
            log("Progress: " + ("Removing packages." if action == "remove" else
                               "Updating Sona's apps." if action == "update-apps" else
                               "Putting back the older version." if action == "downgrade" else
                               "Checking repositories and applying the full Arch upgrade."))
            # No timeout or interactive stdin during a commit. Save pacman's
            # diagnostics separately so the screen reader gets a short result.
            # A second try keeps the first one's words in the log, before its own.
            with open(PACMAN_OUTPUT, "a+" if replaced or without or again else "w+", encoding="utf-8",
                      errors="replace") as out:
                start = out.tell()
                result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out,
                                        stderr=subprocess.STDOUT, env=dict(os.environ, LC_ALL="C"))
                out.seek(start)
                lines = out.read().splitlines()
            if result.returncode:
                # pacman fetches everything before it changes anything, so nothing was changed.
                silent = self.silent_sources(lines, without) if operation[0] in ("-Syu", "-Su") else []
                if silent:
                    many = len(silent) > 1
                    who = f"The software source{'s' if many else ''} {say_list(silent)} do{'' if many else 'es'}"
                    if not again and not without:
                        log(f"Progress: {who} not answer. Trying once more.")
                        return self.transaction(action, args, log, replaced, again=True)
                    without = [*without, *silent]
                    from_there = sorted(self.come_from(without).intersection(args))
                    if from_there:
                        raise RuntimeError(f"{who} not work now, and {say_list(from_there)} "
                                           f"come{'' if len(from_there) > 1 else 's'} from there. Nothing was "
                                           "changed. Try again later, or turn the source off in Software sources.")
                    log(f"Progress: {who} not work now. Updating everything else.")
                    return self.transaction(action, args, log, replaced, without)
                if any("Sona stopped a change" in line for line in lines):
                    raise RuntimeError("A held package would change. The whole transaction was stopped. "
                                       "Review these holds: " + ", ".join(sorted(held)) + ".")
                if any("Sona blocked an unexpected" in line for line in lines):
                    swaps = [m.groups() for m in map(REPLACE_LINE.match, lines) if m]
                    others = [f"{old} with {repo}/{new}" for old, repo, new in swaps
                              if repo not in REPLACERS or not self.signed_source(repo)
                              or old in PROTECTED or old.startswith(PROTECTED_PREFIXES)]
                    try:
                        named = sorted({n.strip() for n in going.read_text().splitlines()
                                        if PACKAGE_NAME.fullmatch(n.strip())})
                    except OSError:
                        named = []
                    # What would go with nothing in its place: no replacement was announced.
                    lost = [n for n in named if n not in {old for old, _, _ in swaps}]
                    if lost:
                        many = len(lost) > 1
                        raise RuntimeError(
                            f"Pacman would remove {say_list(lost)}, and nothing would take "
                            f"{'their' if many else 'its'} place. Sona stopped the transaction, "
                            "so nothing was changed. To let " + ("them" if many else "it") +
                            " go, remove " + ("them" if many else "it") + " in Installed Programs "
                            "first, then try again. Pacman's words are in "
                            "/var/log/sona-manager-pacman.log.")
                    if swaps and not others and not replaced and operation[0] == "-Syu":
                        # Nothing was installed or removed: the guard stops pacman before
                        # its transaction starts (pacman stops at the first hook that fails,
                        # so the holds' guard and a snapshot tool's hook named after it run
                        # only in the second try). The same change again, with only those
                        # replacements allowed.
                        log("Progress: " + ", ".join(f"{old} is replaced by {new}" for old, _, new in swaps)
                            + ", as its software source says. Updating again with that.")
                        return self.transaction(action, args, log, [old for old, _, _ in swaps], without)
                    if others:
                        raise RuntimeError(
                            "Pacman proposed removing other packages (replacing " + ", ".join(others)
                            + "). Sona stopped the transaction, so nothing was changed. Only Arch's "
                            "and Sona's own signed software sources may replace a package, and never "
                            "one the Sona desktop or the screen reader needs.")
                    raise RuntimeError("Pacman proposed removing other packages. Sona stopped the "
                                       "transaction, so nothing was changed. Pacman's words are in "
                                       "/var/log/sona-manager-pacman.log.")
                errors = [line for line in lines if line.startswith(("error:", ":: "))]
                details = " ".join((errors or lines)[-3:])[:500]
                raise RuntimeError(f"Pacman failed. {details} See /var/log/sona-manager-pacman.log.")
            # One server that did not answer is no error when the next one did.
            if any(line.startswith("error:") and not NOT_FETCHED.search(line) for line in lines):
                raise ChangedWithError("Pacman reported an error after processing packages. "
                                       "Check /var/log/sona-manager-pacman.log before restarting.")
            self.left_out = list(without)
            return any(line.startswith("warning:") and not (without and ": ignoring package " in line)
                       for line in lines)

    def require_snapper(self):
        if not SNAP_CONFIG.is_file() or not shutil.which("snapper") or not shutil.which("btrfs"):
            raise RuntimeError("Recovery needs Snapper, btrfs-progs and a root configuration for /.")
        config = SNAP_CONFIG.read_text()
        if not all(re.search(rf'^{key}="?{value}"?$', config, re.M)
                   for key, value in (("SUBVOLUME", "/"), ("FSTYPE", "btrfs"))):
            raise RuntimeError("Snapper's root configuration must describe the Btrfs filesystem at /.")

    def snapshot(self, description):
        self.require_snapper()
        result = self.query([*SNAPPER, "create", "--print-number", "--cleanup-algorithm",
                             "number", "--description", LABEL + description])
        if not result or not result[-1].isdigit():
            raise RuntimeError("Snapper did not confirm the restore point.")
        return result[-1]

    def snapshots(self):
        self.require_snapper()
        lines = self.query([*SNAPPER, "--csvout", "--no-headers", "--iso", "list",
                            "--columns", "number,date,description"])
        return {row[0]: row[1] + " " + row[2][len(LABEL):] for row in csv.reader(lines)
                if len(row) == 3 and row[0].isdigit() and row[2].startswith(LABEL)}

    def restore(self, number):
        if number not in self.snapshots():
            raise RuntimeError("That Sona restore point is unavailable. Run sona snapshots.")
        # Snapper changes the default subvolume. A hard-coded subvolume in the
        # boot entry or fstab would simply boot the old system again.
        options = self.query(["findmnt", "--fstab", "-n", "-o", "OPTIONS", "--target", "/"])
        if re.search(r"\bsubvol(id)?=", " ".join(options) + " " + Path("/proc/cmdline").read_text()):
            raise RuntimeError("The boot configuration pins a root subvolume. Use manual recovery.")

        def root_id(path):
            lines = self.query(["btrfs", "inspect-internal", "rootid", path])
            if len(lines) != 1 or not lines[0].isdecimal():
                raise RuntimeError(f"Could not verify the Btrfs subvolume for {path}.")
            return lines[0]

        current = root_id("/")
        default = self.query(["btrfs", "subvolume", "get-default", "/"])
        if not default or default[0].split()[:2] != ["ID", current] or current == "5":
            raise RuntimeError("The running root must be the default Btrfs subvolume.")
        db = self.query(["pacman-conf", "DBPath"])
        if not db or os.path.realpath(db[0]) != "/var/lib/pacman":
            raise RuntimeError("The package database uses a custom location. Use manual recovery.")
        for path in ("/boot", "/usr", "/etc", "/var/lib/pacman"):
            if self.query(["findmnt", "-n", "-o", "TARGET", "-T", path]) != ["/"] or root_id(path) != current:
                raise RuntimeError(f"{path} is outside the system snapshot. Use manual recovery.")
        for path in ("/home", "/.snapshots"):
            if self.query(["findmnt", "-n", "-o", "TARGET", "-T", path]) != [path]:
                raise RuntimeError(f"Safe rollback requires a separate mount for {path}.")
        # Classic Arch roots need not themselves be numbered Snapper snapshots.
        # Snapper cannot infer the rollback type on such a first restore.
        self.query([*SNAPPER, "--ambit", "classic", "rollback", number], timeout=None)
        PENDING.write_text(number + "\n")
        return f"Selected restore point {number}. Save your work and restart to use it."

    # ----- Reset this computer (Sona on Arch) -----

    def record_install(self, how, again=False):
        """Note how this computer is set up now, as the state Reset puts back: the programs
        installed by name and Sona Manager's services. Made once (the installer, convert.sh, or
        the first update that brought this); a note already there is kept unless again."""
        import time
        if how not in RESET_HOW:
            raise RuntimeError("Say it like this: sona reset-record disc (or convert, or update).")
        if INSTALLED.exists() and not again:
            return "Sona's note of how this computer was set up is kept as it was."
        states = self.service_states()
        record = {"time": int(time.time()), "how": how, "packages": sorted(set(self.installed())),
                  "services": {k: bool(states.get(k)) for k in UNITS}}
        write_state(INSTALLED, json.dumps(record, indent=2, sort_keys=True) + "\n")
        return (f"Noted how this computer is set up: {len(record['packages'])} programs installed by "
                "name, and the services. Reset This Computer puts them back to this.")

    @staticmethod
    def install_record():
        record = read_json(INSTALLED, {})
        if not isinstance(record.get("packages"), list) or not isinstance(record.get("services"), dict):
            return None
        return record

    @staticmethod
    def record_when(record):
        import time
        try:
            day = time.strftime("%B %-d, %Y", time.localtime(int(record["time"])))
        except (KeyError, TypeError, ValueError, OverflowError):
            day = "the day it was set up"
        return f"{day}, {RESET_HOW.get(record.get('how'), 'when Sona was set up')}"

    def reset_problem(self):
        """Why this computer can't be reset, in words; None when it can."""
        if not SONA_SETUP.exists() or not SONA_RESET.exists():
            return ("Reset this computer is part of Sona on Arch (the sona package). This computer "
                    "has Sona's programs on Arch Linux, so use Arch's own way to start again.")
        if (ETC / "live-disc").exists():
            return "This is the live system. There is nothing to reset."
        if self.install_record() is None:
            return ("Sona has no note yet of how this computer was set up, so it can't tell what to "
                    "put back. Update the computer once (Updates, Update everything), then try again.")
        if RESET_PENDING.exists():
            return ("A reset is already waiting for the computer to restart. Restart it to finish "
                    "the reset.")
        if PENDING.exists():
            return "A restore point has been selected. Restart the computer before resetting it."
        running = self.pacman_running()
        if running:
            return ("Another program is installing or updating (" + ", ".join(running) + "). "
                    "Wait until it finishes, then reset.")
        return None

    def reset_words(self, mode):
        """What a reset does here, in words, before anything is changed."""
        record = self.install_record() or {}
        when = self.record_when(record)
        back = (f"The programs, services and settings go back to how they were on {when}: programs "
                "added since then are removed, programs removed since then come back, and the "
                "services and settings changed in Sona Manager go back. Programs that come back are "
                "installed with an update of the whole system, as Arch needs. The kernels, the "
                "drivers, the firewall, the software sources, the screen readers and the braille "
                "display stay as they are. ")
        if mode == "keep-files":
            return ("Reset this computer, keeping your files. " + back +
                    "For every account, the desktop's settings, Sona's settings and Linda's settings "
                    "go back to the ones Sona starts with, when the computer starts again. Linda's "
                    "voice and speed stay as they are, and so do the screen reader you chose and the "
                    "sound output. Your files stay: Documents, Desktop, Downloads, Music, Pictures, "
                    "Videos and everything else in your home folder. The accounts and their "
                    "passwords stay, and so do how you log in, the keyboard layout and the Wi-Fi "
                    "networks." + (" A restore point is made first, so the change to the system can "
                                   "be undone under Restore points." if SNAP_CONFIG.exists() else "")
                    + " This takes some minutes, and then the computer restarts to finish.")
        return ("Reset this computer, removing everything. Every account on this computer is "
                "removed, with everything in its home folder: all the files in Documents, Desktop, "
                "Downloads, Music, Pictures and Videos, and all the settings. Nothing of them can be "
                "brought back, so copy what you want to keep to a USB drive first. " + back +
                "The Wi-Fi networks are kept if you choose so, so that the computer can still get "
                "online. This takes some minutes, and the computer restarts. Then a talking setup "
                "asks for the speech speed, your name, a password and the computer's name, and "
                "makes a new account, as when Sona was installed.")

    def reset_kept(self, name):
        """A package a reset never takes away."""
        if self.protected(name) or RESET_KEEP.fullmatch(name):
            return True
        # The firewall stays as the person set it.
        return name == "nftables" and self.firewall()["on"]

    def reset_programs(self, record, log):
        """The programs back to the note: what was added goes (with what only it needed), and what
        was removed comes back. Returns (removed, added back, no longer available)."""
        wanted = set(record["packages"])
        explicit = set(self.installed())
        # First, those of the note installed by name again (one may have become a dependency
        # since), so that nothing below takes them away.
        named = sorted((wanted & set(self.query(["pacman", "-Qq"]))) - explicit)
        if named:
            self.query(["pacman", "-D", "--asexplicit", "--", *named])
        added = sorted(n for n in explicit - wanted if not self.reset_kept(n))
        if added:
            log("Progress: Taking away the programs added since then: " + ", ".join(added) + ".")
            # Installed for nothing else now: then the rounds below take them, and only them, with
            # whatever they alone needed. One that another program needs stays, as a dependency.
            self.query(["pacman", "-D", "--asdeps", "--", *added])
        removed = []
        for _ in range(30):
            unneeded = sorted(n for n in self.orphans() if not self.reset_kept(n))
            if not unneeded:
                break
            self.transaction("remove", unneeded, log)
            removed += unneeded
        installed = set(self.query(["pacman", "-Qq"]))
        available = set(self.query(["pacman", "-Slq"], 1))
        missing = sorted(wanted - installed)
        back = [n for n in missing if n in available]
        gone = [n for n in missing if n not in available]
        if back:
            log("Progress: Putting back the programs removed since then: " + ", ".join(back) + ".")
            self.transaction("add", back, log)
        return removed, back, gone

    def reset_services(self, record, log):
        states = self.service_states()
        units = self.units()
        changed = []
        for key, on in sorted(record["services"].items()):
            if key not in UNITS or key in RESET_KEEP_SERVICES or type(on) is not bool:
                continue
            unit = UNITS[key][0]
            if states.get(key) != on and unit in units:
                self.query(["systemctl", "enable" if on else "disable", "--", unit])
                changed.append(f"{key} {'on' if on else 'off'}")
        if changed:
            log("Progress: Services back as they were: " + ", ".join(changed) + ".")
        return changed

    def reset_settings(self, log):
        """The system settings changed in Sona Manager back, except the keyboard layout."""
        back = []
        for name in sorted(self.changed()):
            if name in RESET_KEEP_SETTINGS:
                continue
            try:
                self.set_setting(name, None, undo=True)
                back.append(name)
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                log(f"Progress: {name} was left as it is: {e}")
        if back:
            log("Progress: Settings back as they were: " + ", ".join(back) + ".")
        return back

    @staticmethod
    def reset_accounts():
        return [{"name": p.pw_name, "uid": p.pw_uid, "home": p.pw_dir} for p in pwd.getpwall()
                if 1000 <= p.pw_uid < 60000 and p.pw_dir.startswith("/home/")]

    def reset(self, mode, log, restart=True, keep_wifi=True):
        """Reset this computer (sona reset keep-files or everything), as root. The programs,
        services and settings now; each account's settings, or the accounts themselves, at the
        next start, before anyone logs in (sona-reset finish), and after Remove everything the
        talking first-start setup."""
        import time
        if mode not in ("keep-files", "everything"):
            raise RuntimeError("Say it like this: sona reset keep-files, or sona reset everything.")
        problem = self.reset_problem()
        if problem:
            raise RuntimeError(problem)
        record = self.install_record()
        if SNAP_CONFIG.exists():
            try:
                log(f"Progress: Made restore point {self.snapshot('before Reset this computer')}.")
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                log(f"Progress: No restore point could be made ({e}). The reset goes on.")
        if self.holds():
            # A hold stops the update that brings programs back.
            write_state(STATE / "holds", "")
            log("Progress: Packages are no longer on hold.")
        removed, back, gone = self.reset_programs(record, log)
        services = self.reset_services(record, log)
        settings = self.reset_settings(log)
        if mode == "everything":
            for name in FAMILY_FILES:
                (ETC / name).unlink(missing_ok=True)
            for name in ("accounts.json", "autologin-member"):
                (STATE / name).unlink(missing_ok=True)
            FIRST_START.parent.mkdir(parents=True, exist_ok=True)
            FIRST_START.write_text("Remove everything\n")
        pending = {"mode": mode, "time": time.time(), "users": self.reset_accounts(),
                   "keepWifi": bool(keep_wifi)}
        write_state(RESET_PENDING, json.dumps(pending, indent=2) + "\n")
        os.chmod(RESET_PENDING, 0o600)
        summary = (f"Removed {len(removed)} programs, put back {len(back)}"
                   + (f" ({len(gone)} are no longer in the software sources: " + ", ".join(gone) + ")"
                      if gone else "")
                   + f", {len(services)} services and {len(settings)} settings back.")
        if mode == "keep-files":
            done = ("Sona is reset. " + summary + " When the computer starts again, each account's "
                    "settings are put back to Sona's own, before anyone logs in.")
        else:
            done = ("Sona is reset. " + summary + " When the computer starts again, the accounts and "
                    "their files are removed" + (", the Wi-Fi networks are kept" if keep_wifi else
                                                " with the Wi-Fi networks")
                    + ", and the talking first-start setup makes a new account.")
        if not restart:
            return done + " Restart the computer to finish."
        log("Progress: " + done + " The computer restarts in 15 seconds.")
        time.sleep(15)
        subprocess.run(["systemctl", "reboot"])
        return done

    def sona_repo(self):
        """The name pacman.conf gives Sona's repository, or None."""
        for name in self.query(["pacman-conf", "--repo-list"]):
            servers = self.query(["pacman-conf", "--repo", name, "Server"])
            if any(SONA_REPO_SERVER in s for s in servers):
                return name
        return None

    def lists_folder(self):
        return Path((self.query(["pacman-conf", "DBPath"]) or ["/var/lib/pacman"])[0], "sync")

    def without_list(self):
        """The software sources in use that this computer has no list of programs from."""
        lists = self.lists_folder()
        return [name for name in self.query(["pacman-conf", "--repo-list"])
                if not (lists / f"{name}.db").exists()]

    def lists_now(self, folder=None):
        """Which lists of programs this computer has, and from when. While this stays the same,
        so does what they say; they may come or change while Sona Manager is open, as
        sona-package-lists.service gets them on a new computer."""
        try:
            with os.scandir(folder or self.lists_folder()) as files:
                return sorted((f.name, f.stat().st_mtime_ns) for f in files if f.name.endswith(".db"))
        except (RuntimeError, OSError, subprocess.SubprocessError):
            return []

    @contextlib.contextmanager
    def lists_there(self):
        """The flags with which pacman works out a change from the lists that this computer has.
        With a single source that has given none, it works out no change of anything ("could not
        find database"), so such a source is left out."""
        without = self.without_list()
        if any(name in KEEP_REPOS for name in without):
            raise RuntimeError(software().NO_LISTS_YET)
        with tempfile.TemporaryDirectory(prefix="sona-lists-") as folder:
            yield ["--config", self.conf_without(without, folder)] if without else []

    def plan_add(self, names):
        """What installing these packages brings (sona_arch_software.py)."""
        with self.lists_there() as flags:
            return software().plan_add(names, flags)

    def aur_plan(self, names, log=lambda line: None):
        """What building these AUR packages takes (sona_arch_software.py)."""
        with self.lists_there() as flags:
            return software().aur_plan(names, log, flags)

    @staticmethod
    def no_answer(sources):
        """That these software sources gave no list of their programs, as the end of a message."""
        if not sources:
            return ""
        many = len(sources) > 1
        return (f" The software source{'s' if many else ''} {say_list(sources)} did not answer, so what only "
                f"{'they have' if many else 'it has'} can't be found yet.")

    def fetch_missing_lists(self, log):
        """Get the lists that aren't there at all. The install disc leaves none, and a source
        that never answered has none either; then pacman finds nothing in it, and works out
        no change of anything. The lists that are there stay as they are (sync_sona_repo).
        Arch's own two must have theirs then; others may still have none (without_list)."""
        missing = self.without_list()
        if missing:
            log("Progress: Getting the lists of programs that this computer doesn't have yet.")
        for name in missing:
            if not self.fetch_list(name, 600 if name in ARCH_REPOS else 120) and name in KEEP_REPOS:
                raise RuntimeError("Couldn't get the lists of Arch's programs. Is the internet connected?")

    def sync_sona_repo(self, log):
        """Refresh the package list of Sona's repository only. The rest of
        Arch's lists stay as the last full update left them, so nothing
        else can move ahead of the system (pacman -Sy would do that)."""
        repo = self.sona_repo()
        if repo is None:
            raise RuntimeError("Sona's repository is not in pacman.conf, so Sona's apps "
                               "update with the rest of Arch (Update Sona).")
        log("Progress: Looking for new versions of Sona's apps.")
        if not self.fetch_list(repo):
            raise RuntimeError("Couldn't get the list of Sona's apps. Is the internet connected?")

    def fetch_list(self, repo, seconds=600):
        """Refresh the list of programs of this one software source, and say whether it worked.
        pacman gives up by itself on a server that sends nothing, but not on one that is very
        slow. Then it is told to stop, as with Control+C, so that it takes its lock away."""
        keys = ("RootDir", "DBPath", "CacheDir", "GPGDir", "HookDir", "LogFile",
                "Architecture", "SigLevel", "LocalFileSigLevel", "RemoteFileSigLevel")
        options = [line for line in self.query(["pacman-conf"])
                   if line.split("=", 1)[0].strip() in keys]
        section = self.query(["pacman-conf", "--repo", repo])
        with tempfile.NamedTemporaryFile("w", prefix="sona-apps-", suffix=".conf",
                                         dir=HOOK_SCRATCH) as conf:
            conf.write("[options]\n" + "".join(line + "\n" for line in options)
                       + f"\n[{repo}]\n" + "".join(line + "\n" for line in section
                                                     if not line.startswith("[")))
            conf.flush()
            return subprocess.run(["timeout", "--signal=INT", "--kill-after=30", str(seconds),
                                   "pacman", "-Sy", "--config", conf.name, "--noconfirm",
                                   "--noprogressbar", "--color", "never"],
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  env=dict(os.environ, LC_ALL="C")).returncode == 0

    def update_apps(self, log, in_use, only=None):
        """Update the installed Sona app packages that are not open, from
        Sona's repository, without the rest of Arch. in_use({package: its
        files}) says which are open. only: look at no others than these.
        An app whose new version needs newer parts of the rest of Arch waits
        for the next full update. Returns {"update": [...], "open": [...],
        "failed": [...] (those that wait for that), "later": [...] (those
        that could not be fetched or installed now)}."""
        if PENDING.exists():
            raise RuntimeError("A restore point has been selected. Restart before making more changes.")
        self.stuck = []
        # Before all else: without them no app has a newer version (NO_LISTS_YET).
        self.fetch_missing_lists(log)
        apps = app_packages()
        mine = [n for n in self.query(["pacman", "-Qq"]) if n in apps and (only is None or n in only)]
        result = {"update": [], "open": [], "failed": [], "later": []}
        if not mine:
            return result
        self.sync_sona_repo(log)
        without = self.without_list()  # not before: Sona's own may have come just now
        ahead = self.lists_ahead()
        with tempfile.TemporaryDirectory(prefix="sona-apps-", dir=HOOK_SCRATCH) as folder:
            flags = ["--config", self.conf_without(without, folder)] if without else []
            newer = sorted({line.split()[0] for line in self.query(["pacman", "-Qu", *flags], 1)
                            if line.split() and line.split()[0] in mine})
            if not newer:
                return result
            files = {n: set(self.query(["pacman", "-Qlq", n])) for n in newer}
            result["open"] = sorted(in_use(files))
            installed = set(self.query(["pacman", "-Qq"]))
            held = self.holds()
            for name in [n for n in newer if n not in result["open"]]:
                try:
                    planned = self.query(["pacman", "-S", "--print", "--print-format", "%n",
                                          "--needed", *flags, "--", name])
                except RuntimeError:  # it needs what Arch's lists don't have yet
                    planned = None
                # Nothing of Arch may move ahead of the rest: neither a package that is here, nor
                # a new one from lists that are newer than the system.
                if planned is None or name in held or any(
                        n not in apps and (ahead or n in installed) for n in planned):
                    result["failed"].append(name)
                elif self.fetch_app(name, flags):
                    result["update"].append(name)
                else:
                    result["later"].append(name)
        if result["update"]:
            log(self.change("update-apps", result["update"], log, without))
            result["later"] += self.stuck
            result["update"] = [n for n in result["update"] if n not in self.stuck]
        return result

    @staticmethod
    def fetch_app(name, flags):
        """Get the files of an app's new version, each app by itself: one that can't be had now
        (or a new package that it needs, which Arch's servers have in a newer version only)
        stops no other, and there is no restore point for nothing."""
        return subprocess.run(["pacman", "-Sw", *flags, "--noconfirm", "--noprogressbar", "--color", "never",
                               "--", name], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              env=dict(os.environ, LC_ALL="C")).returncode == 0

    def lists_ahead(self):
        """Whether Arch's lists are newer than the system: also on a computer that was never
        updated as a whole, because its lists were fetched later (fetch_missing_lists)."""
        last = last_full_update(new_computer=False)
        files = [self.lists_folder() / f"{name}.db" for name in KEEP_REPOS]
        return last is None or any(not f.exists() or f.stat().st_mtime > last.timestamp() for f in files)

    @staticmethod
    def holds():
        try:
            held = (STATE / "holds").read_text().splitlines()
        except FileNotFoundError:
            return set()
        if held:
            ArchBackend.validate("hold", held)
        return set(held)

    def inventory(self):
        """What is installed ({name: version}), what of it the person asked for, and what the
        lists of programs have."""
        return self.known()[:3]

    def known(self):
        """The same, and whether nobody can say of the rest that it can't be had, because a
        software source has given no list of its programs yet."""
        # Cache only until the next refresh, or until a list of programs
        # comes or changes. Opening a row must not run pacman once for every
        # program in the catalog. The window's threads share this, so it is
        # kept and forgotten in one piece.
        known = self.__dict__.get("_known")
        if known is None or known[5] != self.lists_now(known[4]):
            versions = dict(line.split(maxsplit=1) for line in self.query(["pacman", "-Q"]))
            explicit = set(self.installed())
            # Before they are read: one that comes meanwhile is noticed the next time.
            folder = self.lists_folder()
            lists = self.lists_now(folder)
            try:
                unsure = bool(self.without_list())
                available = set(self.query(["pacman", "-Slq"], 1))
            except RuntimeError:
                # Missing sync databases must not prevent local recovery.
                available, unsure = set(), True
            known = self._known = (versions, explicit, available, unsure, folder, lists)
        return known

    def refresh(self):
        self.__dict__.pop("_known", None)

    def catalog(self):
        """Sona's own programs. "available" says whether this computer can get one: True, False,
        or None while nobody can say, because a software source has given no list of its
        programs yet (on a computer fresh from the install disc, none has). Adding a program
        gets the missing lists first, so then it can be chosen."""
        versions, _, available, unsure = self.known()[:4]
        items = read_json(DATA / "catalog.json", [])
        teams = read_json(DATA / "team.json", {})
        items.extend(dict(app, id=key, optional=True) for key, app in sorted(teams.items()))
        result = []
        for item in items:
            name = package(item["id"])
            if item["id"] in DESCRIPTIONS:
                item.update(about=DESCRIPTIONS[item["id"]], commands=[])
                item.pop("with", None)
            result.append(dict(item, id=name, installed=name in versions,
                               available=name in available or (None if unsure else False), removed=False,
                               commands=[item["id"], *item.get("commands", [])]))
        return result

    def edition(self, minimal):
        return [p for p in self.catalog() if not p.get("optional")
                and (not minimal or p.get("minimal"))]

    def edition_picks(self, minimal):
        """What to pick for an edition ({id: name} of its programs that can be installed now),
        and what to say of the others. They are not picked, not even where nobody can say yet:
        all the picks are installed in one go, and one that isn't found stops it."""
        items = [p for p in self.edition(minimal) if not p["installed"]]
        others = [p["name"] for p in items if not p["available"]]
        return ({p["id"]: p["name"] for p in items if p["available"]},
                " Unavailable in your repositories: " + ", ".join(others) + "."
                + self.no_answer(self.without_list()) if others else "")

    def installed_rows(self):
        versions, explicit, _ = self.inventory()
        catalog = {p["id"]: p for p in self.catalog()}
        return [(name, versions[name], name not in catalog and not self.protected(name),
                 catalog.get(name, {}).get("about", ""))
                for name in sorted(explicit | (versions.keys() & catalog.keys()))]

    def popular(self, items):
        versions, _, available = self.inventory()
        return [(category, package(name), label, desc) for category, name, label, desc in items
                if package(name) in available or package(name) in versions]

    @staticmethod
    def protected(name):
        return name in PROTECTED or name.startswith(PROTECTED_PREFIXES)

    def units(self):
        # Read enablement, not whether a service happens to be running now.
        lines = self.query(["systemctl", "--root=/", "list-unit-files", "--no-legend",
                            "--no-pager", "--plain", "--type=service,path,timer"])
        return {parts[0]: parts[1] == "enabled" for line in lines
                if len(parts := line.split()) >= 2 and parts[1] in ("enabled", "disabled")
                and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.(service|path|timer)", parts[0])}

    def service_states(self):
        units = self.units()
        states = {k: units.get(unit, False) for k, (unit, _) in UNITS.items()}
        installed = set(self.query(["pacman", "-Qq"]))
        states.update({k: pkg in installed for k, pkg in ON_DEMAND.items()})
        states["airplay"] = (states["airplay"] and "sona-bt-pair" in installed
                             and units.get("avahi-daemon.service", False))
        return states

    def all_services(self, words):
        return [(unit, on, False, "Starts at boot" if on else "Disabled at boot")
                for unit, on in self.units().items() if unit.endswith(".service")
                and all(w.lower() in unit.lower() for w in words)]

    @staticmethod
    def service_question(key, on):
        if key == "airplay":
            return ("Install UxPlay and Sona Bluetooth Pairing if missing, update Arch and enable "
                    "Avahi discovery at next boot. The firewall stays unchanged." if on else
                    "Remove UxPlay. Avahi stays available for other programs.")
        if key in ON_DEMAND:
            pkg = ON_DEMAND[key]
            return f"This installs {pkg} and updates Arch." if on else f"This removes the {pkg} package."
        return "This takes effect at the next boot." + (
            " Installing a missing service also updates Arch." if on else "")

    def service(self, key, on, log):
        if key == "airplay" and on:
            installed = set(self.query(["pacman", "-Qq"]))
            missing = sorted({"uxplay", "avahi", "sona-bt-pair"} - installed)
            if missing:
                log(self.change("add", missing, log))
            if not self.units().get("avahi-daemon.service"):
                self.service("avahi-daemon.service", True, log)
            return "iPhone mirroring is set up. After restart choose Start phone screen and sound."
        if key in ON_DEMAND:
            return self.change("add" if on else "remove", [ON_DEMAND[key]], log)
        unit, pkg = UNITS.get(key, (key, None))
        units = self.units()
        if unit not in units and pkg and on:
            if pkg not in self.query(["pacman", "-Qq"]):
                log(self.change("add", [pkg], log))
            units = self.units()
        if unit not in units:
            raise RuntimeError(f"{unit} is not an installed service that can be enabled.")
        # Leave the running session and connected devices alone.
        self.query(["systemctl", "enable" if on else "disable", "--", unit])
        return f"{unit} will be {'on' if on else 'off'} at the next start."

    def people(self):
        wheel = grp.getgrnam("wheel")
        added = read_json(STATE / "accounts.json", {})
        return [(p.pw_name, p.pw_gecos.split(",")[0] or p.pw_name,
                 p.pw_name in wheel.gr_mem or p.pw_gid == wheel.gr_gid,
                 added.get(p.pw_name) == p.pw_uid)
                for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000
                and not p.pw_shell.endswith(("nologin", "/false"))]

    @staticmethod
    def kids_names():
        return names_in(ETC / "kids-users")

    @staticmethod
    def accounts():
        rows = {name: {"readerAtLogin": False} for name in names_in(ETC / "no-reader-users")}
        readers = names_in(ETC / "kids-reader-users")
        for name in ArchBackend.kids_names():
            rows.setdefault(name, {}).update(kids=True, accessibility=name in readers)
        return rows

    def accessibility(self, name, on):
        if name in self.kids_names():
            return self.kids_reader(name, on)
        set_member(ETC / "no-reader-users", name, not on)
        return f"Accessibility for {name} is {'on' if on else 'off'} at next login."

    def kids_reader(self, name, on):
        if name not in self.kids_names():
            raise RuntimeError("Choose a Sona Kids account first.")
        set_member(ETC / "kids-reader-users", name, on)
        return f"Screen reader {'on' if on else 'off'} at {name}'s next Sona Kids login."

    def kids_parent(self):
        if not all(path.is_file() for path in KIDS_FILES):
            raise RuntimeError("Update sona-desktop for the Sona Kids session first.")
        settings = read_json(ETC / "kids.json", {})
        parents = sorted(n for n, _, admin, _ in self.people() if admin and n not in self.kids_names())
        if not parents:
            raise RuntimeError("Sona Kids needs an adult administrator with a password.")
        if settings.get("parent") and settings["parent"] not in parents:
            raise RuntimeError("The parent in /etc/sona/kids.json must be an adult administrator.")
        for parent in ([settings["parent"]] if settings.get("parent") else parents):
            status = self.query(["passwd", "-S", "--", parent])
            if status and status[0].split()[1:2] == ["P"]:
                return parent
        raise RuntimeError("Set a password for the adult administrator before using Sona Kids.")

    def kids(self, name, on, reader=False):
        if name not in {n for n, *_ in self.people()}:
            raise RuntimeError("Choose a local login account.")
        if on:
            if name in self.kids_names():
                return f"{name} already uses Sona Kids."
            if self.auto_user() == name:
                raise RuntimeError("Turn off automatic login for this account first.")
            if any(n == name and admin for n, _, admin, _ in self.people()) or self.is_caller(name):
                raise RuntimeError("Choose another account that is not an administrator.")
            parent = self.kids_parent()
            settings = read_json(ETC / "kids.json", {})
            if not settings.get("parent"):
                write_state(ETC / "kids.json", json.dumps(dict(settings, parent=parent)) + "\n")
            set_member(ETC / "kids-reader-users", name, reader)
            set_member(ETC / "kids-users", name, True)
            return f"{name} will use Sona Kids at the next Sona login. Use {parent}'s password to leave."
        set_member(ETC / "kids-users", name, False)
        set_member(ETC / "kids-reader-users", name, False)
        return f"{name} will use the regular desktop at the next Sona login."

    @staticmethod
    def is_caller(name):
        return (name == os.getenv("SUDO_USER") or
                str(pwd.getpwnam(name).pw_uid) == os.getenv("PKEXEC_UID"))

    @staticmethod
    def login_config():
        # Only manage Sona's own seat. Never silently override another desktop's settings.
        if DISPLAY_MANAGER.resolve().name != "lightdm.service" or not SONA_SESSION.is_file():
            raise RuntimeError("Automatic login here needs LightDM and the Sona desktop.")
        if (ETC / "live-disc").exists():
            raise RuntimeError("Automatic login cannot be changed on the live disc.")
        config = LIGHTDM / "lightdm.conf.d/50-sona.conf"
        for path in [LIGHTDM / "lightdm.conf", *config.parent.glob("*.conf"),
                     *LIGHTDM_DEFAULTS.glob("*.conf")]:
            if path != config and path.is_file() and re.search(
                    r"^\s*autologin-(user|session|guest)\s*=", path.read_text(), re.M):
                raise RuntimeError(f"Automatic login is managed in {path}. That file was left alone.")
        text = config.read_text() if config.exists() else "# Written by Sona Manager.\n[Seat:*]\n"
        if (config.is_symlink() or not text.startswith(("# Written by sona-setup.", "# Written by Sona Manager."))
                or re.findall(r"^[ \t]*\[.*?\]", text, re.M) != ["[Seat:*]"]):
            raise RuntimeError(f"Unrecognized LightDM settings in {config}. That file was left alone.")
        return config, text

    def auto_user(self):
        try:
            _, text = self.login_config()
        except (RuntimeError, OSError):
            return None
        match = re.search(r"^[ \t]*autologin-user[ \t]*=(.+)$", text, re.M)
        return match[1].strip() if match else None

    def autologin(self, name):
        config, text = self.login_config()
        if name is not None:
            if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name) or name not in {n for n, *_ in self.people()}:
                raise RuntimeError("Choose a local login account.")
            if name in self.kids_names():
                raise RuntimeError("Choose an adult account for automatic login.")
        lines = [line for line in text.splitlines() if not re.match(r"^\s*autologin-(user|session)\s*=", line)]
        membership = STATE / "autologin-member"
        previous = names_in(membership)
        if name is not None:
            try:
                group = grp.getgrnam("autologin")
            except KeyError:
                self.query(["groupadd", "-r", "autologin"])
                group = grp.getgrnam("autologin")
            if name not in group.gr_mem:
                self.query(["gpasswd", "-a", name, "autologin"])
                set_member(membership, name, True)
            lines.extend(["autologin-user=" + name, "autologin-session=sona"])
        write_state(config, "\n".join(lines) + "\n")
        # Drop only memberships this Manager added, never the user's own.
        for old in previous - {name}:
            try:
                members = grp.getgrnam("autologin").gr_mem
            except KeyError:
                members = []
            if old in members and re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", old):
                self.query(["gpasswd", "-d", old, "autologin"])
            set_member(membership, old, False)
        return (f"LightDM will log in as {name} at the next start." if name else
                "Automatic login is off at the next start. LightDM may not speak.")

    @staticmethod
    def face_status():
        if not HOWDY.is_file():
            return "Howdy is not installed"
        for path in HOWDY_CONFIGS:
            try:
                config = configparser.ConfigParser(interpolation=None)
                config.read_string(path.read_text())
                return "off" if config.getboolean("core", "disabled") else "on"
            except (OSError, ValueError, configparser.Error):
                continue
        return "check your Howdy configuration"

    def face(self, on):
        status = self.face_status()
        if status not in ("on", "off"):
            raise RuntimeError("Face recognition needs a configured Howdy installation. " + status + ".")
        if (status == "on") != on:
            self.query([str(HOWDY), "disable", "0" if on else "1"])
            if self.face_status() != ("on" if on else "off"):
                raise RuntimeError("Howdy did not save the change. Check its configuration.")
        return "Howdy is on. You can add your face." if on else "Howdy is off. Saved faces are kept."

    def account(self, action, args, read_password, set_password, kids_reader=None):
        name = args[0]
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name):
            raise RuntimeError("Use a simple login name with no spaces.")
        people = {p[0]: p for p in self.people()}
        file = STATE / "accounts.json"
        added = read_json(file, {})
        if action == "user-add":
            if (args[2] not in ("admin", "user", "normal") or re.search(r"[:,\x00-\x1f]", args[1])
                    or (Path("/home") / name).exists()):
                raise RuntimeError("Check the full name, account type and home folder.")
            if kids_reader is not None:
                self.kids_parent()
            password = read_password()
            admin = ["-G", "wheel"] if args[2] == "admin" else []
            self.query(["useradd", "-m", "-s", "/bin/bash", "-c", args[1], *admin, "--", name])
            added[name] = pwd.getpwnam(name).pw_uid
            write_state(file, json.dumps(added))
            self.accessibility(name, args[3:] != ["no-accessibility"])
            message = f"Added {name}. Choose Sona when logging in."
            if kids_reader is not None:
                message = self.kids(name, True, kids_reader)
            try:
                set_password(name, password)
            except RuntimeError as exc:
                raise RuntimeError(f"Created {name} with login locked. Set a password in Accounts. {exc}") from None
            return message
        if name not in people:
            raise RuntimeError("Choose a local login account.")
        if action in ("passwd", "password"):
            return set_password(name, read_password())
        if action == "user-accessibility":
            return self.accessibility(name, args[1] == "on")
        if action == "user-shell":
            return self.login_shell(name, args[1])
        if name in self.kids_names():
            raise RuntimeError("Turn Sona Kids off for this account first.")
        if action == "user-admin" and args[1] not in ("on", "off"):
            raise RuntimeError("Choose on or off.")
        if action == "user-remove" or args[1] == "off":
            if self.kids_names() and name == read_json(ETC / "kids.json", {}).get("parent"):
                raise RuntimeError("This administrator is the Sona Kids parent.")
            if (self.is_caller(name)
                    or (people[name][2] and sum(p[2] for p in people.values()) <= 1)):
                raise RuntimeError("Cannot remove your own account or the last administrator.")
        if action == "user-remove":
            if self.auto_user() == name:
                raise RuntimeError("Turn off automatic login for this account first.")
            if not people[name][3]:
                raise RuntimeError("Only accounts added with Sona Manager can be removed here.")
            self.query(["userdel", "--", name])
            self.accessibility(name, True)
            del added[name]
            write_state(file, json.dumps(added))
            return f"Removed {name}. Their home folder was kept."
        self.query(["gpasswd", "-a" if args[1] == "on" else "-d", name, "wheel"])
        return f"Changed {name}'s administrator group. Log in again for this to take effect."

    def login_shell(self, name, shell):
        """The shell an account's terminals start (Accounts, Terminal shell):
        one that is installed and in /etc/shells, set with usermod."""
        words = {"zsh": "Zsh", "bash": "Bash"}
        if shell not in words:
            raise RuntimeError("Choose zsh or bash.")
        try:
            listed = [line.strip() for line in SHELLS.read_text().splitlines()]
        except OSError:
            listed = []
        path = next((p for p in (f"/usr/bin/{shell}", f"/bin/{shell}")
                     if p in listed and os.access(p, os.X_OK)), None)
        if path is None:
            raise RuntimeError(f"{words[shell]} is not installed. Install the {shell} package "
                               "in Sona Manager, All Software, first.")
        self.query(["usermod", "-s", path, "--", name])
        return (f"{name}'s terminal shell is {words[shell]} now. Terminals opened from now on "
                "start it.")

    def system_state(self):
        def fields(cmd):
            try:
                return dict(line.split("=", 1) for line in self.query(cmd, timeout=5) if "=" in line)
            except (OSError, RuntimeError, subprocess.TimeoutExpired):
                return {}
        clock = fields(["timedatectl", "show"])
        local = fields(["localectl", "show"])
        auto = self.auto_user()
        return {"services.displayManager.autoLogin.enable": bool(auto),
                "services.displayManager.autoLogin.user": auto,
                "networking.hostName": os.uname().nodename,
                "i18n.defaultLocale": local.get("Locale", "").removeprefix("LANG=").split(" ")[0],
                "services.xserver.xkb.layout": local.get("X11Layout"),
                "time.timeZone": clock.get("Timezone"),
                "time.hardwareClockInLocalTime": clock.get("LocalRTC") == "yes",
                "services.timesyncd.enable": clock.get("NTP") == "yes"}

    def settings(self, rows):
        return [dict(name=name, description=desc, choices=[], kind="bool" if name in BOOL_SETTINGS
                     else "text", default=None) for name, desc in rows]

    def setting_command(self, name, value):
        if name in BOOL_SETTINGS and type(value) is bool:
            return ["timedatectl", "set-ntp" if name == "services.timesyncd.enable" else "set-local-rtc",
                    "1" if value else "0"]
        if isinstance(value, str):
            if name == "networking.hostName" and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,62}", value):
                return ["hostnamectl", "set-hostname", value]
            if name == "i18n.defaultLocale" and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.@-]*", value):
                return ["localectl", "set-locale", "LANG=" + value]
            if name == "services.xserver.xkb.layout" and re.fullmatch(r"[a-z]{2,12}(,[a-z]{2,12})*", value):
                return ["localectl", "--no-convert", "set-x11-keymap", value]
            if name == "time.timeZone" and re.fullmatch(r"[A-Za-z_][a-zA-Z0-9_+/-]*", value):
                return ["timedatectl", "set-timezone", value]
        raise RuntimeError("That system setting or value is not supported.")

    def set_setting(self, name, value, undo=False):
        file = STATE / "settings.json"
        changed = read_json(file, {})
        if undo:
            if name not in changed:
                raise RuntimeError("No previous setting is saved.")
            value = changed[name]["previous"]
        cmd = self.setting_command(name, value)
        previous = self.system_state().get(name)
        if name == "i18n.defaultLocale":
            self.make_locale(value)
        self.query(cmd)
        if undo:
            del changed[name]
        else:
            previous = changed.get(name, {}).get("previous", previous)
            changed[name] = {"value": value, "previous": previous}
        write_state(file, json.dumps(changed))
        return "Changed the setting."

    def make_locale(self, value):
        """Generate the language value (de_DE.UTF-8) if it isn't yet: its line in /etc/locale.gen
        turned on (or added from glibc's list), then locale-gen."""
        def short(name):
            return name.lower().replace("utf-8", "utf8").replace("-", "")
        have = {short(n) for n in self.query(["locale", "-a"], timeout=30)}
        if short(value) in have:
            return
        text = LOCALE_GEN.read_text() if LOCALE_GEN.exists() else ""
        line = re.search(r"^#\s*(" + re.escape(value) + r"\s+\S+)\s*$", text, re.M)
        if line:
            text = text[:line.start()] + line[1] + text[line.end():]
        elif not re.search(r"^" + re.escape(value) + r"\s", text, re.M):
            supported = LOCALES_SUPPORTED.read_text() if LOCALES_SUPPORTED.exists() else ""
            known = re.search(r"^(" + re.escape(value) + r"\s+\S+)\s*$", supported, re.M)
            if not known:
                raise RuntimeError(f"Arch has no language called {value}. Nothing changed.")
            text = text.rstrip("\n") + "\n" + known[1] + "\n"
        write_state(LOCALE_GEN, text)
        self.query(["locale-gen"], timeout=900)

    @staticmethod
    def changed():
        return read_json(STATE / "settings.json", {})

    def hardware(self, finding, log):
        fid = finding["id"]
        packages = {"vmware-guest": ["open-vm-tools"], "qemu-guest": ["qemu-guest-agent", "spice-vdagent"],
                    "virtualbox-guest": ["virtualbox-guest-utils"], "hyperv-guest": ["hyperv"],
                    "all-firmware": ["linux-firmware"], "broadcom-wl": ["broadcom-wl-dkms"],
                    "nvidia": ["nvidia-open-dkms", "nvidia-utils"]}[fid]
        if fid == "nvidia":
            config = finding["config"]["nvidia"]
            if not config.get("open"):
                raise RuntimeError("This older NVIDIA card needs a legacy driver. No driver was changed.")
            if config.get("prime"):
                packages.append("nvidia-prime")
        if fid in ("nvidia", "broadcom-wl"):
            kernels = {p.read_text().strip() for p in Path("/usr/lib/modules").glob("*/pkgbase")}
            if not kernels:
                raise RuntimeError("Could not identify this computer's kernel headers.")
            packages.extend(k + "-headers" for k in sorted(kernels))
        result = self.change("add", packages, log)
        # The guest tools' services, started at every start from now on.
        units = {"vmware-guest": ["vmtoolsd.service"],
                 "virtualbox-guest": ["vboxservice.service"],
                 "hyperv-guest": ["hv_kvp_daemon.service", "hv_vss_daemon.service"]}.get(fid, [])
        if units:
            self.query(["systemctl", "enable", *units])
        return result + " Save your work and restart to use the driver."

    def save_setup(self, target):
        # Capture decisions, not raw files, credentials or arbitrary unit names.
        states = self.service_states()
        # A restore adds missing programs. Never remove an existing package
        # just because a different computer did not have it.
        setup = {"packages": self.installed(), "services": {k: states[k] for k in UNITS},
                 "settings": {k: v["value"] for k, v in self.changed().items()}}
        (Path(target) / "arch.json").write_text(json.dumps(setup, indent=2) + "\n")

    def parse_setup(self, text):
        try:
            setup = json.loads(text)
            packages, services, settings = setup["packages"], setup["services"], setup["settings"]
            if (not isinstance(packages, list) or not all(isinstance(p, str) for p in packages)
                    or not isinstance(services, dict) or not isinstance(settings, dict)
                    or any(k not in UNITS or type(v) is not bool for k, v in services.items())):
                raise ValueError
            if packages:
                self.validate("add", packages)
            for name, value in settings.items():
                self.setting_command(name, value)
            return packages, services, settings
        except (ValueError, TypeError, KeyError):
            raise RuntimeError("Choose a folder containing a Sona Manager Arch setup.") from None

    def restore_setup(self, text, log):
        if len(text) > 1048576:
            raise RuntimeError("The saved setup is too large.")
        packages, services, settings = self.parse_setup(text)
        installed = set(self.query(["pacman", "-Qq"]))
        missing = sorted(set(packages) - installed)
        if missing:
            log(self.change("add", missing, log))
        states = self.service_states()
        for key, on in services.items():
            if states.get(key) != on:
                log(self.service(key, on, log))
        for name, value in settings.items():
            log(self.set_setting(name, value))
        return "Your Arch programs and settings are restored."

    def download_trial(self, name):
        self.validate("add", [name])
        self.need_lists()
        if name not in self.query(["pacman", "-Slq"]):
            raise RuntimeError("That program is not in the configured repositories.")
        # No sync or installation. Pacman verifies downloads with the same
        # signature policy as an install. The user, never root, unpacks them.
        with self.lists_there() as flags:
            lines = self.query(["pacman", "-Sp", *flags, "--print-format", "%n %f", "--", name])
        files = [line.split(maxsplit=1)[1] for line in lines if " " in line]
        targets = [line.split(maxsplit=1)[1] for line in lines if line.startswith(name + " ")]
        if len(targets) != 1:
            raise RuntimeError("Pacman did not select the requested program.")
        if not files or any("/" in f or ".pkg.tar." not in f for f in files):
            raise RuntimeError("Could not identify the trial packages.")
        with self.lists_there() as flags:
            self.query(["pacman", "-Sw", *flags, "--noconfirm", "--noprogressbar", "--", name], timeout=None)
        caches = self.query(["pacman-conf", "CacheDir"])
        for filename in files:
            path = next((Path(d, filename) for d in caches if Path(d, filename).is_file()), None)
            if not path:
                raise RuntimeError("Pacman did not cache the trial package.")
            print(("Trial target: " if filename in targets else "Trial file: ") + str(path))

    def try_program(self, name, log, wait=True):
        import threading
        self.validate("add", [name])
        if os.geteuid() == 0:
            raise RuntimeError("Try a program from your own account.")
        log(f"Getting {name} ready to try.")
        with_trial = tempfile.TemporaryDirectory(prefix="sona-trial-")
        folder = Path(with_trial.name)
        try:
            if name in self.query(["pacman", "-Qq"]):
                commands = [Path(p) for p in self.query(["pacman", "-Qlq", "--", name])
                            if Path(p).parent == Path("/usr/bin")]
            else:
                self.need_lists()  # said before a password is asked for
                launcher = "sudo" if wait else "pkexec"
                lines = self.query([launcher, PROGRAM, "download-trial", name], timeout=None)
                files = [line[12:] for line in lines if line.startswith("Trial file: ")]
                targets = [line[14:] for line in lines if line.startswith("Trial target: ")]
                if len(targets) != 1:
                    raise RuntimeError("No trial package was downloaded.")
                entries = self.query(["bsdtar", "-tf", targets[0]])
                for file in files + targets:
                    self.query(["bsdtar", "-xf", file, "-C", str(folder), "--no-same-owner", "usr"])
                commands = [folder / p for p in entries if Path(p).parent == Path("usr/bin")]
            choices = [p for p in commands if p.is_file() and os.access(p, os.X_OK)]
            program = next((p for p in choices if p.name == name), None)
            if not program and len(choices) == 1:
                program = choices[0]
            if not program:
                raise RuntimeError("This package has no single program to try. Try installing it instead.")
            env = dict(os.environ)
            for key, subdir, default in (("PATH", "bin", "/usr/bin"), ("LD_LIBRARY_PATH", "lib", "/usr/lib"),
                                         ("XDG_DATA_DIRS", "share", "/usr/local/share:/usr/share")):
                env[key] = str(folder / "usr" / subdir) + ":" + env.get(key, default)
            proc = subprocess.Popen([str(program)], env=env, start_new_session=not wait)
        except BaseException:
            with_trial.cleanup()
            raise

        def finish():
            try:
                proc.wait()
            finally:
                with_trial.cleanup()
        if wait:
            finish()
        else:
            threading.Thread(target=finish, daemon=True).start()

    @staticmethod
    def setup_text(folder):
        try:
            with (Path(folder) / "sona-setup/arch.json").open() as f:
                text = f.read(1048577)
            if len(text) > 1048576:
                raise RuntimeError("The saved setup is too large.")
            return text
        except (OSError, UnicodeError):
            raise RuntimeError("Choose the folder containing your Arch setup.") from None

    def restore_question(self, text):
        packages, services, settings = self.parse_setup(text)
        missing = sorted(set(packages) - self.inventory()[0].keys())
        states = self.service_states()
        changes = [name + (" on" if on else " off") for name, on in services.items()
                   if states.get(name) != on]
        return ("Restore this trusted backup, including Linda and Flathub settings? "
                "Installing programs also updates Arch. Programs to install: " +
                (", ".join(missing) or "none") + ". Services: " + (", ".join(changes) or "none") +
                ". System settings: " + (", ".join(settings) or "none") + ".")

    @staticmethod
    def before_change(action, args=()):
        if action in ("sighted-help", "sightedhelp") and args and args[0] in ("stop", "off"):
            return
        if PENDING.exists() and action not in ("download-trial", "printer-find"):
            raise RuntimeError("A restore point has been selected. Restart before making more changes.")

    def clean_timer(self, enabled, home):
        flags = ["--user"] if home else []
        timer = "sona-clean-home.timer" if home else "sona-clean-system.timer"
        self.query(["systemctl", *flags, "enable" if enabled else "disable", "--now", timer])

    @staticmethod
    def write_fstab(text):
        """Disk Space, Drives (sona drive-use and drive-stop): /etc/fstab with
        a drive's line added or taken out. The text comes from Sona Manager
        (fstab_with_drive, fstab_without_drive), which only ever adds or
        takes out its own lines. Written in one step and to the disk before
        it replaces the old one, since a broken fstab can stop the computer
        starting; then systemd reads it again."""
        with tempfile.NamedTemporaryFile(mode="w", dir=FSTAB.parent, prefix=".fstab.",
                                         delete=False) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(f.name, 0o644)
        os.replace(f.name, FSTAB)
        subprocess.run(["systemctl", "daemon-reload"], capture_output=True, timeout=120)

    @staticmethod
    def maker_pins(patch):
        # The shared parser accepts only a codec ID and numeric pin values.
        # Stage the change for boot without unloading the live audio driver.
        firmware = Path("/usr/lib/firmware/sona-maker-pins.fw")
        options = Path("/etc/modprobe.d/sona-maker-pins.conf")
        marker = "# Written by Sona Manager\n"
        if options.exists() and not options.read_text().startswith(marker):
            raise RuntimeError("Your existing sound configuration was left alone.")
        if firmware.exists() and not options.exists():
            raise RuntimeError("Your existing firmware was left alone.")
        if patch is None:
            options.unlink(missing_ok=True)
            firmware.unlink(missing_ok=True)
        else:
            write_state(firmware, patch)
            write_state(options, marker + "options snd-hda-intel patch=" +
                        ",".join([firmware.name] * 8) + "\n")
        return "Pin settings saved for the next boot. The current sound was left alone."

    @staticmethod
    def pacnew_path(name):
        """FILE.pacnew as a path under /etc that is really there (no links out), or None."""
        path = Path(os.path.normpath(name if os.path.isabs(name) else ETC_ROOT / name))
        real = Path(os.path.realpath(path))
        etc = Path(os.path.realpath(ETC_ROOT))
        if (path.name.endswith(".pacnew") and etc in real.parents and real == path
                and path.is_file() and not path.is_symlink()):
            return path
        return None

    @staticmethod
    def pacnews():
        """Settings files under /etc that an update brought a new version of: [FILE.pacnew]."""
        found = []
        for folder, dirs, files in os.walk(ETC_ROOT):
            dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(folder, d))]
            found += [os.path.join(folder, f) for f in files if f.endswith(".pacnew")]
        return sorted(found)

    def orphans(self):
        """Packages installed only for others, that nothing needs any more."""
        return self.query(["pacman", "-Qdtq"], 1)

    @staticmethod
    def pacman_running():
        """The names of running programs that change packages (pacman's lock is theirs)."""
        names = []
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    comm = Path("/proc", pid, "comm").read_text().strip()
                except OSError:
                    continue
                if comm in ("pacman", "yay", "paru", "pamac-daemon", "packagekitd", "makepkg"):
                    names.append(comm)
        return sorted(set(names))

    def upkeep_change(self, action, args, log):
        if action == "pacnew":
            new = self.pacnew_path(args[1])
            original = new.with_name(new.name[:-len(".pacnew")])
            if args[0] == "keep":
                new.unlink()
                return f"Kept your {original}. The new version is deleted."
            if original.exists():
                keep = STATE / "pacnew-replaced" / original.relative_to(ETC_ROOT)
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, keep)
            os.replace(new, original)
            return f"{original} is the new version now. Yours is in {STATE / 'pacnew-replaced'}."
        if action == "unlock":
            lock = Path((self.query(["pacman-conf", "DBPath"]) or ["/var/lib/pacman/"])[0], "db.lck")
            if not lock.exists():
                return "Pacman is not locked. Nothing changed."
            busy = self.pacman_running()
            if busy:
                raise RuntimeError("Nothing changed: " + ", ".join(busy) + " is still running. Let it "
                                   "finish, or restart the computer if it is stuck.")
            lock.unlink()
            return "Pacman's lock is removed. Updates and installs work again."
        # keyring-fix: Arch's way (Pacman/Package signing): the keys from the keyring packages,
        # the newest archlinux-keyring alone (it needs only pacman), then the full update.
        gnupg = Path((self.query(["pacman-conf", "GPGDir"]) or ["/etc/pacman.d/gnupg/"])[0])
        if not (gnupg / "pubring.gpg").exists() and not (gnupg / "pubring.kbx").exists():
            log("Progress: Making pacman's keyring.")
            self.query(["pacman-key", "--init"], timeout=600)
        rings = sorted(p.name[:-4] for p in KEYRINGS.glob("*.gpg"))
        log("Progress: Putting in the keys of " + ", ".join(rings) + ".")
        self.query(["pacman-key", "--populate", *rings], timeout=600)
        log("Progress: Getting Arch's newest keys.")
        self.query(["pacman", "-Sy", "--needed", "--noconfirm", "--noprogressbar", "--color", "never",
                    "--", "archlinux-keyring"], timeout=1800)
        return "The package keys are made again. " + self.change("update", [], log)

    @staticmethod
    def mirror_list():
        """The mirrors pacman uses now, in its order: [address]."""
        try:
            text = MIRRORLIST.read_text()
        except OSError:
            return []
        return [line.split("=", 1)[1].strip() for line in text.splitlines()
                if re.match(r"^\s*Server\s*=", line)]

    @staticmethod
    def mirror_status():
        """Arch's mirror status: the mirrors that are up to date and reachable with https."""
        import urllib.request
        try:
            request = urllib.request.Request(MIRROR_STATUS, headers={"User-Agent": "Sona Manager"})
            with urllib.request.urlopen(request, timeout=30) as reply:
                data = json.loads(reply.read(20_000_000))
        except (OSError, ValueError) as e:
            raise RuntimeError(f"Couldn't read Arch's list of mirrors ({e}). Is the internet connected?") from None
        return [u for u in data.get("urls", [])
                if u.get("protocol") == "https" and u.get("active", True)
                and (u.get("completion_pct") or 0) >= 0.99 and u.get("score") is not None
                and isinstance(u.get("url"), str) and REPO_SERVER.fullmatch(u["url"].rstrip("/"))]

    def mirror_countries(self):
        """[(two letters, country)] with up-to-date https mirrors, by country name."""
        found = {u["country_code"]: u["country"] for u in self.mirror_status()
                 if re.fullmatch(r"[A-Z]{2}", u.get("country_code") or "") and u.get("country")}
        return sorted(found.items(), key=lambda item: item[1])

    def mirrors_change(self, args, log):
        before = STATE / "mirrorlist.before"
        current = MIRRORLIST.read_text() if MIRRORLIST.exists() else ""
        if args[0] == "undo":
            if not before.exists():
                raise RuntimeError("There is no change to Arch's mirrors to undo.")
            new, done = before.read_text(), "Arch's mirrors are as they were before the last change."
        else:
            country = args[1]
            log("Progress: Reading Arch's list of mirrors.")
            mirrors = [u for u in self.mirror_status() if country == "all" or u.get("country_code") == country]
            if not mirrors:
                raise RuntimeError(f"Arch has no up-to-date https mirror in {country}. Nothing changed.")
            # The 20 that Arch's status rates best (lower score: more often up to date, faster),
            # then each tried from here (rankmirrors, pacman-contrib), the fastest six kept.
            best = [u["url"].rstrip("/") + "/$repo/os/$arch" for u in sorted(mirrors, key=lambda u: u["score"])[:20]]
            servers = best[:6]
            if shutil.which("rankmirrors"):
                log("Progress: Trying the mirrors from here. This takes a minute or two.")
                with tempfile.NamedTemporaryFile("w", prefix="sona-mirrors-", dir=SCRATCH) as f:
                    f.write("".join(f"Server = {u}\n" for u in best))
                    f.flush()
                    result = subprocess.run(["rankmirrors", "-n", "6", "-m", "3", f.name],
                                            capture_output=True, text=True, timeout=900,
                                            env=dict(os.environ, LC_ALL="C"))
                ranked = [line.split("=", 1)[1].strip() for line in result.stdout.splitlines()
                          if re.match(r"^\s*Server\s*=", line)]
                servers = [u for u in ranked if u in best] or servers
            where = "anywhere" if country == "all" else "in " + country
            new = ("# Arch's mirrors, chosen by Sona Manager: the fastest from this computer " + where +
                   ", from Arch's mirror status.\n# The list before is kept in " + str(before) + ".\n" +
                   "".join(f"Server = {u}\n" for u in servers))
            hosts = ", ".join(re.sub(r"^https://([^/]+).*", r"\1", u) for u in servers)
            done = f"Arch's programs come from these mirrors now, the fastest first: {hosts}."
        # pacman must read every list through the new mirrors before they are kept.
        with tempfile.TemporaryDirectory(prefix="sona-mirrors-", dir=SCRATCH) as tmp:
            os.chmod(tmp, 0o755)
            trial = Path(tmp, "mirrorlist")
            trial.write_text(new)
            conf = PACMAN_CONF.read_text().replace("Include = " + str(MIRRORLIST), "Include = " + str(trial))
            self.check_sources(conf, log, sync=True)
        write_state(before, current)
        with tempfile.NamedTemporaryFile("w", dir=MIRRORLIST.parent, prefix=".mirrorlist.", delete=False) as f:
            f.write(new)
        os.chmod(f.name, 0o644)
        os.replace(f.name, MIRRORLIST)
        return done

    @staticmethod
    def port_spec(text):
        """(port, "tcp" or "udp") from "8080/tcp", or None."""
        m = re.fullmatch(r"([0-9]{1,5})/(tcp|udp)", text or "")
        return (int(m[1]), m[2]) if m and 1 <= int(m[1]) <= 65535 else None

    @staticmethod
    def firewall():
        """{"on": bool, "ports": [{"port", "proto", "name"}]}, from ETC/firewall.json."""
        state = read_json(ETC / "firewall.json", {})
        return {"on": bool(state.get("on")), "ports": list(state.get("ports", []))}

    def firewall_text(self):
        state = self.firewall()
        ports = "; ".join(f"{p['port']}/{p['proto']}" + (f" ({p['name']})" if p.get("name") else "")
                          for p in state["ports"]) or "none"
        return f"The firewall is {'on' if state['on'] else 'off'}. Open ports: {ports}."

    @staticmethod
    def sona_ports():
        """The ports Sona on NixOS opens, for what is here: [{"port", "proto", "name"}]."""
        def have(name):
            return subprocess.run(["pacman", "-Q", name], capture_output=True).returncode == 0

        def enabled(unit):
            return subprocess.run(["systemctl", "is-enabled", "--quiet", unit],
                                  capture_output=True).returncode == 0
        ports = [(5353, "udp", "finding printers and AirPlay on the network")]
        if have("sona-jukebox"):
            ports += [(47830, "tcp", "Sona Jukebox"), (47831, "tcp", "Sona Jukebox"),
                      (47830, "udp", "Sona Jukebox"), (47832, "udp", "Sona Jukebox")]
        if have("uxplay"):
            ports += [(p, "tcp", "AirPlay") for p in (7000, 7001, 7100)]
            ports += [(p, "udp", "AirPlay") for p in (6000, 6001, 7011)]
        if enabled("sshd.service"):
            ports.append((22, "tcp", "SSH"))
        if enabled("smb.service"):
            ports += [(139, "tcp", "file sharing"), (445, "tcp", "file sharing"),
                      (137, "udp", "file sharing"), (138, "udp", "file sharing")]
        if enabled("wsdd.service"):
            ports += [(5357, "tcp", "Windows finding this computer"), (3702, "udp", "Windows finding this computer")]
        return [{"port": p, "proto": proto, "name": name} for p, proto, name in ports]

    @staticmethod
    def firewall_rules(ports):
        """The nftables file: Sona's own table only, as Sona's firewall on NixOS: what this
        computer started, its own loopback, ping and IPv6's own messages, DHCPv6, and the open
        ports; the rest from other computers is dropped."""
        tcp = sorted({p["port"] for p in ports if p["proto"] == "tcp"})
        udp = sorted({p["port"] for p in ports if p["proto"] == "udp"})
        lines = [f"{NFT_MARK}, from /etc/sona/firewall.json. Change it there (Sona Manager, Updates,",
                 "# Firewall); this file is written again.",
                 f"table inet {NFT_TABLE}", f"delete table inet {NFT_TABLE}", f"table inet {NFT_TABLE} {{",
                 "  chain input {", "    type filter hook input priority filter; policy drop;",
                 "    ct state invalid drop", "    ct state { established, related } accept",
                 '    iifname "lo" accept', "    meta l4proto { icmp, ipv6-icmp } accept",
                 "    ip6 daddr fe80::/64 udp dport 546 accept"]
        if tcp:
            lines.append("    tcp dport { " + ", ".join(map(str, tcp)) + " } accept")
        if udp:
            lines.append("    udp dport { " + ", ".join(map(str, udp)) + " } accept")
        lines += ["  }", "}"]
        return "\n".join(lines) + "\n"

    def firewall_change(self, args, log):
        op = args[0]
        state = self.firewall()
        ports = state["ports"]
        if op in ("open", "close"):
            port, proto = self.port_spec(args[1])
            ports = [p for p in ports if (p["port"], p["proto"]) != (port, proto)]
            if op == "open":
                ports.append({"port": port, "proto": proto, "name": args[2] if len(args) > 2 else ""})
            done = f"Port {args[1]} is {'open' if op == 'open' else 'closed'}"
        elif op == "sona":
            have = {(p["port"], p["proto"]) for p in ports}
            new = [p for p in self.sona_ports() if (p["port"], p["proto"]) not in have]
            ports = ports + new
            done = ("Opened Sona's own ports: " + ", ".join(f"{p['port']}/{p['proto']}" for p in new)
                    if new else "Sona's own ports were open already")
        else:
            done = "The firewall is " + op
        on = state["on"] if op not in ("on", "off") else op == "on"
        ports = sorted(ports, key=lambda p: (p["proto"], p["port"]))
        for other in ("ufw.service", "firewalld.service"):
            if on and subprocess.run(["systemctl", "is-active", "--quiet", other],
                                     capture_output=True).returncode == 0:
                raise RuntimeError(f"Another firewall ({other[:-8]}) is running. Sona Manager leaves the "
                                   "firewall to it. Nothing changed.")
        # While it is off, a change is only written down, unless the file is Sona's already.
        if on or (NFT_CONF.exists() and NFT_CONF.read_text().startswith(NFT_MARK)):
            self.firewall_apply(on, ports, log)
        write_state(ETC / "firewall.json", json.dumps({"on": on, "ports": ports}, indent=1) + "\n")
        if op in ("open", "close", "sona") and not on:
            done += ". The firewall is off, so this counts when it is turned on"
        return done + "."

    def firewall_apply(self, on, ports, log):
        """Write /etc/nftables.conf (only when it is Arch's own or Sona's) and load it now."""
        if not shutil.which("nft"):
            if not on:
                return
            log("Progress: Installing nftables, the firewall.")
            self.change("add", ["nftables"], log)
        if NFT_CONF.exists() and not NFT_CONF.read_text().startswith(NFT_MARK):
            backup = self.query(["pacman", "-Qii", "nftables"], 1)
            # "Backup Files    : /etc/nftables.conf [unmodified]" (pacman -Qii; UNMODIFIED before 7)
            if not any(re.search(r"\s/etc/nftables\.conf\s+(UNMODIFIED|\[unmodified\])\s*$", line)
                       for line in backup):
                raise RuntimeError("/etc/nftables.conf has firewall rules someone wrote by hand. Sona "
                                   "Manager leaves them alone. Nothing changed.")
        text = self.firewall_rules(ports)
        with tempfile.NamedTemporaryFile("w", prefix="sona-firewall-", suffix=".nft", dir=SCRATCH) as f:
            f.write(text)
            f.flush()
            self.query(["nft", "-c", "-f", f.name])
        write_state(NFT_CONF, text)
        if on:
            log("Progress: Turning the firewall on.")
            self.query(["nft", "-f", str(NFT_CONF)])
            self.query(["systemctl", "enable", "nftables.service"])
        else:
            # Only Sona's table goes: "systemctl stop nftables" would flush every program's rules.
            subprocess.run(["nft", "delete", "table", "inet", NFT_TABLE], capture_output=True)
            subprocess.run(["systemctl", "disable", "nftables.service"], capture_output=True)

    @staticmethod
    def kernel_choices():
        return dict(KERNELS)

    def kernels(self):
        """The kernels on this computer: [{"name", "version", "running"}]."""
        running = Path("/usr/lib/modules", os.uname().release, "pkgbase")
        running = running.read_text().strip() if running.exists() else None
        names = sorted({p.read_text().strip() for p in Path("/usr/lib/modules").glob("*/pkgbase")})
        versions = dict(line.split(maxsplit=1) for line in self.query(["pacman", "-Q", "--", *names], 1)) if names else {}
        return [{"name": n, "version": versions.get(n, ""), "running": n == running} for n in names]

    def kernels_text(self):
        rows = self.kernels()
        return "\n".join(f"{k['name']} {k['version']}" + (", running now" if k["running"] else "") +
                         (f", {KERNELS[k['name']]}" if k["name"] in KERNELS else "") for k in rows) or "No kernel found."

    def boot_menu(self, log):
        """Make GRUB's menu again (Sona on Arch boots with GRUB), so it lists the kernels there are."""
        if GRUB_CFG.exists() and shutil.which("grub-mkconfig"):
            log("Progress: Making the boot menu again.")
            self.query(["grub-mkconfig", "-o", str(GRUB_CFG)], timeout=600)
            return " The boot menu lists it now, under Advanced options."
        return " This computer doesn't boot with GRUB, so check its boot menu yourself."

    def kernel_change(self, args, log):
        op, name = args
        have = {k["name"]: k for k in self.kernels()}
        if op == "add":
            if name in have:
                return f"{name} is here already. Nothing changed."
            extra = []
            if subprocess.run(["pacman", "-Q", "dkms"], capture_output=True).returncode == 0:
                extra.append(name + "-headers")  # drivers built with DKMS (NVIDIA's) need them
            self.change("add", [name, *extra], log)
            return f"Added {name}." + self.boot_menu(log)
        if name not in have:
            return f"{name} isn't on this computer. Nothing changed."
        if have[name]["running"]:
            raise RuntimeError(f"{name} is the kernel running now. Start the computer with another one "
                               "first (boot menu, Advanced options), then remove it.")
        if len(have) < 2:
            raise RuntimeError("That is the only kernel. Nothing changed.")
        targets = [name] + [h for h in (name + "-headers",)
                            if subprocess.run(["pacman", "-Q", h], capture_output=True).returncode == 0]
        if SNAP_CONFIG.exists():
            number = self.snapshot(f"before removing kernel {name}")
            log(f"Progress: Created root restore point {number}.")
        self.transaction("remove", targets, log)
        return f"Removed {name}." + self.boot_menu(log)

    def cache_dirs(self):
        return [d for d in self.query(["pacman-conf", "CacheDir"]) if os.path.isdir(d)] or \
            ["/var/cache/pacman/pkg/"]

    def versions(self, name):
        """The versions of an installed package that can be put back, newest first:
        [(version, "the package cache" or "the Arch Linux Archive")]. Not the installed one."""
        installed = self.query(["pacman", "-Q", "--", name])[0].split()[1]
        found = {}
        for folder in self.cache_dirs():
            for f in os.listdir(folder):
                m = PKG_FILE.fullmatch(f)
                if m and m["name"] == name:
                    found.setdefault(m["version"], "the package cache")
        # Arch's own packages are in the archive; for others it says 404, which is no list.
        import urllib.request
        try:
            with urllib.request.urlopen(f"{ARCHIVE}{name[0]}/{name}/", timeout=30) as reply:
                page = reply.read(5_000_000).decode("utf-8", "replace")
        except (OSError, ValueError):
            page = ""
        for f in set(re.findall(r'href="([^"/]+\.pkg\.tar\.(?:zst|xz))"', page)):
            m = PKG_FILE.fullmatch(f)
            if m and m["name"] == name:
                found.setdefault(m["version"], "the Arch Linux Archive")
        found.pop(installed, None)
        import functools

        def newer(a, b):
            return int(subprocess.run(["vercmp", a, b], capture_output=True, text=True).stdout.strip() or 0)
        ordered = sorted(found, key=functools.cmp_to_key(newer), reverse=True)
        return [(v, found[v]) for v in ordered if newer(v, installed) < 0][:20]

    def downgrade(self, args, log):
        name, version = args
        where = dict(self.versions(name)).get(version)
        if not where:
            raise RuntimeError(f"Version {version} of {name} isn't in the package cache or the Arch Linux "
                               "Archive. Nothing changed.")
        path = None
        for folder in self.cache_dirs():
            for f in os.listdir(folder):
                m = PKG_FILE.fullmatch(f)
                if m and m["name"] == name and m["version"] == version:
                    path = os.path.join(folder, f)
        if path is None:
            import urllib.request
            log("Progress: Getting it from the Arch Linux Archive.")
            try:
                with urllib.request.urlopen(f"{ARCHIVE}{name[0]}/{name}/", timeout=30) as reply:
                    page = reply.read(5_000_000).decode("utf-8", "replace")
                file = next(f for f in re.findall(r'href="([^"/]+\.pkg\.tar\.(?:zst|xz))"', page)
                            if (m := PKG_FILE.fullmatch(f)) and m["name"] == name and m["version"] == version)
                path = os.path.join(self.cache_dirs()[0], file)
                for suffix in ("", ".sig"):
                    with urllib.request.urlopen(f"{ARCHIVE}{name[0]}/{name}/{file}{suffix}", timeout=300) as reply, \
                            open(path + suffix + ".part", "wb") as out:
                        shutil.copyfileobj(reply, out)
                    os.replace(path + suffix + ".part", path + suffix)
            except (OSError, ValueError, StopIteration) as e:
                raise RuntimeError(f"Couldn't get version {version} of {name} from the Arch Linux Archive "
                                   f"({e}). Nothing changed.") from None
        if SNAP_CONFIG.exists():
            number = self.snapshot(f"before downgrade {name} {version}"[:160])
            log(f"Progress: Created root restore point {number}.")
        # pacman always warns that it is downgrading; that warning is the point here.
        self.transaction("downgrade", [path], log)
        return (f"{name} is at version {version} now. Updates bring the newest again, unless you hold it "
                "(Hold a package).")

    def clean(self, all_old):
        self.query(["paccache", "-r", "-k", "1" if all_old else "3"], timeout=None)
        return "Cleaned up the package cache. Restore points were kept."

# Adds Sona to the NixOS installer (Calamares). Run at build time by
# installer.nix with the installer's folder, sona-hardware.py (which finds
# NVIDIA graphics and virtual machines), and, for the disc that has all of
# Sona on it, "full-disc".
import sys
root = sys.argv[1]
hardware = open(sys.argv[2]).read().split('\nif __name__ == "__main__":')[0]
full_disc = sys.argv[3:] == ["full-disc"]


def settings(name, *changes):
    """Changes lines of one of the installer's settings files: each OLD,
    which must be there exactly once, becomes NEW."""
    path = root + "/etc/calamares/" + name
    with open(path) as f:
        text = f.read()
    for old, new in changes:
        assert text.count(old) == 1, f"{name}: {old!r}"
        text = text.replace(old, new)
    with open(path, "w") as f:
        f.write(text)


# 1. No Programs page: every new Sona is Full Sona (since December 21,
#    2026; the choice of Minimal Sona was taken out, and anything not
#    wanted is removed in Sona Manager, Installed Programs). The run()
#    below picks "sona" when nothing was chosen. Computers that chose
#    Minimal Sona before keep it ("sona-minimal" below, and base
#    "minimal" in sona-programs.nix).
#    The "Unfree software" page is left out: Sona always allows unfree
#    programs (TeamTalk, Steam, Brave need it), and the page reads as
#    unlabeled text to a screen reader.
#    And it calls itself Sona, not NixOS, in every sentence of its pages
#    (installer/branding).
#    Installing takes nearly all of the time, so it gets nearly all of the
#    progress bar: the most that Calamares allows. The bar then shows what
#    is said aloud, but for a few percent.
settings("settings.conf",
         ("  - notesqml@unfree\n", ""),
         ("  - packagechooser\n", ""),
         ("  weight:   48\n", "  weight:   100\n"),
         ("\nbranding: nixos\n", "\nbranding: sona\n"))

# 1b. Fewer questions on the pages that are left. Each of these was one or
#     more stops of the Tab key, and most people had no answer to it.
#     The disk needs room for Sona, which takes about 25 GB: 28 here, as
#     Calamares counts them, is what a disk sold as 32 GB has. With
#     NixOS's 10 an installation could begin that had to fail.
settings("modules/welcome.conf",
         ("showReleaseNotesUrl: true", "showReleaseNotesUrl: false"),
         ("requiredStorage: 10\n", "requiredStorage: 28\n"))
#     The disc that has all of Sona on it installs without the internet too.
if full_disc:
    settings("modules/welcome.conf",
             ("        - power\n        - internet\n", "        - power\n"),
             ("        - ram\n        - internet\n", "        - ram\n"))
#     One password: the administrator (root) gets the user's, unless the
#     box for that is unticked. And any password will do. NixOS's installer
#     asked for eight characters and more, but had a box to do without.
settings("modules/users.conf",
         ("doReusePassword: false", "doReusePassword: true"),
         ("""    minLength: 8
    maxLength: 64
    libpwquality:
        - minlen=8
        - maxrepeat=3
        - maxsequence=3
        - usersubstr=4
        - badwords=linux
""", "    minLength: 1\n"),
         ("allowWeakPasswords: true\nallowWeakPasswordsDefault: false\n", "allowWeakPasswords: false\n"))
#     Erasing the disk no longer asks for swap space and a file system: Sona
#     swaps to compressed memory (zram, sona.nix) and uses ext4. Whoever
#     wants others finds them all under "Manual partitioning". Only the four
#     buttons for volume groups (LVM) are gone there: a new group whose name
#     comes before the disks' own closed the installer, and after a change on
#     another disk a group could get the wrong partition. Volume groups that
#     exist already are still in the list of disks.
settings("modules/partition.conf",
         ("    - none\n    - small\n    - suspend\n", "    - none\n"),
         ("    - ext4\n    - btrfs\n    - xfs\n    - f2fs\n", "    - ext4\n"),
         ("showNotEncryptedBootMessage: false\n", "showNotEncryptedBootMessage: false\nlvm:\n    enable: false\n"))
#     At the end, "Done" restarts the computer, unless that is unticked. No
#     notification: sona-install-speech says that Sona is ready, and both
#     at once could not be understood.
settings("modules/finished.conf",
         ("restartNowMode: user-unchecked", "restartNowMode: user-checked"),
         ("notifyOnFinished: true", "notifyOnFinished: false"))

# 2. What Sona adds to the configuration.nix the installer writes.
py = root + "/lib/calamares/modules/nixos/main.py"
s = open(py).read()
cfgsona = '''
cfgsona = """\\
  # ===== Sona =====
  # Sona itself comes from github:sona-linux/Sona (see flake.nix), so
  # Update everything in Sona Manager brings new Sona features too.

"""
'''
why = '''
def sona_why(output):
    """Says in words why Sona could not be installed: as sona-nixos-install
    has it, or else the first fault that Nix names. That one is the cause; the
    ones after it only follow from it."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    told = "sona-nixos-install: The reason: "
    faults = [line.removeprefix(told) for line in lines if line.startswith(told)]
    faults += [line[6:].strip() for line in lines if line.startswith("error:")]
    reason = next((fault for fault in faults if fault), lines[-1] if lines else "")
    if len(reason) > 300:
        reason = reason[:300] + "..."
    elif reason and reason[-1] not in ".:!?":
        reason += "."
    # The window takes "<" for the beginning of HTML.
    return ("Sona could not be installed. " + ("The reason: " + reason.replace("<", "&lt;") + " " if reason else "")
            + "To begin again, close this window, and open Install Sona in the menu.")
'''
# A person's full name can have any letter in it, and it stands between Nix's
# quotes in the new computer's settings. Some letters mean something else
# there, and NixOS takes no colon, which is what ends a column in the list of
# accounts. One of them was enough to end the whole installation.
names = r'''
def sona_full_name(name):
    """The full name as it is written in the new computer's settings."""
    name = " ".join(name.replace(":", " ").split())
    return name.replace("\\", "\\\\").replace('"', '\\"').replace("${", "\\${")
'''
# Without UEFI, the settings say on which disk the boot loader is. /dev/sdb
# can be /dev/sda once the USB stick is out. The computer starts all the same,
# but each update that brings another GRUB would fail.
lasting = r'''
def sona_lasting_name(disk, folder="/dev/disk/by-id"):
    """The disk by a name that it keeps, if it has one."""
    try:
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if os.path.realpath(path) == os.path.realpath(disk) and re.fullmatch(r"[\w.:+-]+", name):
                return path
    except OSError:
        pass
    return disk
'''
anchor = "\ndef run():"
assert s.count(anchor) == 1
s = s.replace(anchor, "\n".join((cfgsona, hardware, why, names, lasting, anchor)), 1)
old = 'catenate(variables, "fullname", fullname)'
assert s.count(old) == 1
s = s.replace(old, 'catenate(variables, "fullname", sona_full_name(fullname or ""))', 1)
old = 'catenate(variables, "bootdev", bootdev)'
assert s.count(old) == 1
s = s.replace(old, 'catenate(variables, "bootdev", sona_lasting_name(bootdev))', 1)

# A fault in finding the hardware must never stop an installation: then the
# installer goes on without those lines and notes it in its log.
old = '    if gs.value("packagechooser_packagechooser") == "gnome":'
assert s.count(old) == 1
s = s.replace(old, '''    if gs.value("packagechooser_packagechooser") in ("sona", "sona-minimal"):
        cfg += cfgsona
        # NVIDIA graphics and virtual machines (sona-hardware.py).
        try:
            cfg += sona_hardware()
        except Exception as e:
            libcalamares.utils.warning("Sona: this computer's hardware could not be looked at, so no lines were added for its graphics or virtual machine: {!r}".format(e))
    elif gs.value("packagechooser_packagechooser") == "gnome":''', 1)

# Sound, graphics and braille display permissions for the Sona user.
old = '        groups = ["networkmanager", "wheel"]'
assert s.count(old) == 1
s = s.replace(old, old + '\n        if gs.value("packagechooser_packagechooser") in ("sona", "sona-minimal"):\n            groups += ["audio", "video", "brlapi"]', 1)

# Sona always logs in automatically, so Linda starts talking without a
# silent login screen.
old = """            gs.value("autoLoginUser") is not None
            and gs.value("packagechooser_packagechooser") is not None"""
assert s.count(old) == 1
s = s.replace(old, """            (gs.value("autoLoginUser") is not None
             or gs.value("packagechooser_packagechooser") in ("sona", "sona-minimal"))
            and gs.value("packagechooser_packagechooser") is not None""", 1)

# Sona always allows unfree programs, so the installer also keeps closed
# drivers (some Wi-Fi cards need them) in hardware-configuration.nix.
old = '    if gs.value("nixos_allow_unfree"):'
assert s.count(old) == 1
s = s.replace(old, '    if gs.value("nixos_allow_unfree") or gs.value("packagechooser_packagechooser") in ("sona", "sona-minimal"):', 1)

# Default to Full Sona when packagechooser wasn't answered (for example an
# unattended install from Sona Linux Installer).
old = """def run():
    \"\"\"NixOS Configuration.\"\"\"
"""
assert s.count(old) == 1
s = s.replace(old, old + """    if not libcalamares.globalstorage.value("packagechooser_packagechooser"):
        libcalamares.globalstorage.insert("packagechooser_packagechooser", "sona")
""", 1)

# 3. For Sona, put Sona's flake.nix and flake.lock next to
#    configuration.nix and install from them. With them goes what this
#    computer needed to work while installing (sona-hardware.json), and
#    whether Full Sona or Minimal Sona was chosen (sona-programs.json).
old = '''    progress = NixProgress()
'''
new = '''    if gs.value("packagechooser_packagechooser") in ("sona", "sona-minimal"):
        # What made this computer work while installing and has to be there
        # from the new computer's first start goes into sona-hardware.json
        # (sona-extra.nix reads it). So far: Broadcom's Wi-Fi driver, when
        # it is what the Wi-Fi is running on now (many Intel Macs). Without
        # it the new computer would start with no Wi-Fi, and so with no
        # way to fetch the driver. A fault here never stops the install.
        sona_hardware_file = ""
        try:
            import json as sona_json
            sona_found = hardware_json()
            if sona_found:
                sona_hardware_file = sona_json.dumps(sona_found)
        except Exception as e:
            libcalamares.utils.warning("Sona: this computer's hardware could not be looked at, so nothing was noted for its Wi-Fi driver: {!r}".format(e))
        import json as sona_prog_json
        sona_choice = (
            {"base": "minimal", "removed": [], "added": []}
            if gs.value("packagechooser_packagechooser") == "sona-minimal"
            else {"base": "full", "removed": ["evolution"], "added": []}
        )
        sona_programs_file = sona_prog_json.dumps(sona_choice, indent=2)
        subprocess.check_output(
            ["pkexec", "sh", "-c",
             'cp -r /run/current-system/sw/share/sona-install/. "$1/etc/nixos/" && '
             'chmod -R u+w "$1/etc/nixos" && '
             'sed -i "s/@@username@@/$2/" "$1/etc/nixos/flake.nix" && '
             '{ [ -z "$3" ] || echo "$3" > "$1/etc/nixos/sona-hardware.json"; } && '
             'echo "$4" > "$1/etc/nixos/sona-programs.json"',
             "sh", root_mount_point, gs.value("username"), sona_hardware_file, sona_programs_file],
            stderr=subprocess.STDOUT,
        )
        nixosInstallCmd.extend(["--flake", root_mount_point + "/etc/nixos#sona"])

    progress = NixProgress()
'''
assert s.count(old) == 1
s = s.replace(old, new, 1)

# 3b. The Wi-Fi networks joined on the live disc (with sona-start-installer
#     or otherwise) go to the new computer too, so that it is online from
#     its first start without typing the password again. NetworkManager
#     keeps each one, password included, in a file only root can read; the
#     copy is made the same way (mode 600, owned by root). A network that
#     was joined only for the live disc's own user is made one for
#     everyone, as the new computer has no such user. A fault here never
#     stops the install.
old = '''        nixosInstallCmd.extend(["--flake", root_mount_point + "/etc/nixos#sona"])
'''
assert s.count(old) == 1
s = s.replace(old, old + '''        try:
            sona_wifi_from = "/etc/NetworkManager/system-connections"
            sona_wifi_to = root_mount_point + sona_wifi_from
            for sona_name in sorted(os.listdir(sona_wifi_from)):
                sona_path = os.path.join(sona_wifi_from, sona_name)
                if not sona_name.endswith(".nmconnection") or not os.path.isfile(sona_path):
                    continue
                with open(sona_path) as sona_f:
                    sona_text = sona_f.read()
                if "\\ntype=wifi\\n" not in "\\n" + sona_text:
                    continue
                sona_text = "".join(sona_line for sona_line in sona_text.splitlines(True)
                                    if not sona_line.startswith("permissions="))
                os.makedirs(sona_wifi_to, mode=0o700, exist_ok=True)
                sona_fd = os.open(os.path.join(sona_wifi_to, sona_name),
                                  os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(sona_fd, "w") as sona_f:
                    sona_f.write(sona_text)
                libcalamares.utils.debug("Sona: Wi-Fi network {} carried over".format(sona_name))
        except Exception as e:
            libcalamares.utils.warning("Sona: the Wi-Fi networks of the live disc could not be carried over: {!r}".format(e))
        # 3c. Carry over the speech speed chosen on the live disc, if any, so
        #     the new computer starts with Linda and Speech Dispatcher at that
        #     speed from the very first login (sona-home.nix reads it once for
        #     a new account). A fault here never stops the install.
        try:
            import json as sona_rate_json
            for sona_rate_src in ("/home/nixos/.config/sona/install-speech-rate.json",):
                if not os.path.isfile(sona_rate_src):
                    continue
                with open(sona_rate_src) as sona_rf:
                    sona_rate_data = sona_rate_json.load(sona_rf)
                sona_pct = int(sona_rate_data["percent"])
                sona_lr = int(sona_rate_data["linda_rate"])
                sona_sr = int(sona_rate_data["speechd_rate"])
                if not (10 <= sona_pct <= 100 and 10 <= sona_lr <= 100 and -100 <= sona_sr <= 100):
                    continue
                sona_rate_dst = os.path.join(root_mount_point, "etc", "nixos", "sona-speech-rate.json")
                os.makedirs(os.path.dirname(sona_rate_dst), exist_ok=True)
                sona_rfd = os.open(sona_rate_dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
                with os.fdopen(sona_rfd, "w") as sona_rf:
                    sona_rate_json.dump(
                        {"percent": sona_pct, "linda_rate": sona_lr, "speechd_rate": sona_sr},
                        sona_rf, indent=2)
                    sona_rf.write("\\n")
                libcalamares.utils.debug("Sona: speech speed {}% carried over".format(sona_pct))
                break
        except Exception as e:
            libcalamares.utils.warning("Sona: the live disc's speech speed could not be carried over: {!r}".format(e))
''', 1)

# 3d. sona-nixos-install (installer.nix) runs nixos-install: with the newest
#     Sona when there is one newer than the disc's, and with the disc's when
#     that can't be fetched or installed. Then it begins again, and so do
#     the percentages. How far it is comes from there too, in lines of its
#     own ("SONA-DONE 0.37"): the count here (NixProgress) goes by the
#     number of packages, which was at 90 percent after a tenth of the time.
#     So this is only told what to show.
old = '''            "nixos-install",
            "--no-root-passwd",
'''
assert s.count(old) == 1
s = s.replace(old, old.replace('"nixos-install"', '"sona-nixos-install"'), 1)
old = '''            was_json = progress.handle(line)
'''
assert s.count(old) == 1
s = s.replace(old, '''            if line.strip() == "SONA-AGAIN":
                progress, sona_said, output = NixProgress(), 0, ""
                continue
            if line.startswith("SONA-DONE "):
                progress.fraction, was_json = float(line.split()[1]), True
            else:
                was_json = progress.handle(line)
''', 1)
# What is kept for the window that shows a failure goes into the log a second
# time then, and what is said aloud must not be said a second time.
old = '''                output += line
'''
assert s.count(old) == 1
s = s.replace(old, '''                output += line.removeprefix("SONA-SAY: ")
''', 1)
old = "    INSTALL_PROGRESS_START = 0.1\n"
assert s.count(old) == 1
s = s.replace(old, old.replace("0.1", "0.05"), 1)
# What a program prints need not be text. It must not end the installation.
old = 'proc.stdout.readline().decode("utf-8")'
assert s.count(old) == 1
s = s.replace(old, old[:-1] + ', "replace")', 1)
# This step's name, in the window. The word is the same in every language.
for old in ('return _("Installing NixOS.")', 'status = _("Installing NixOS")'):
    assert s.count(old) == 1
    s = s.replace(old, old + '.replace("NixOS", "Sona")', 1)

# 4. Spoken progress while Sona installs. Each 10 percent, and the end,
#    is written to the installer's log as a "SONA-SAY:" line, which
#    sona-install-speech (installer.nix) reads and says.
old = """            libcalamares.job.setprogress(mapped)
"""
assert s.count(old) == 1
s = s.replace(old, old + """            tenth = int(progress.fraction * 10)
            if 0 < tenth < 10 and tenth > sona_said:
                sona_said = tenth
                libcalamares.utils.debug("SONA-SAY: Installing Sona, {} percent.".format(tenth * 10))
""", 1)
old = """    progress = NixProgress()
"""
assert s.count(old) == 1
s = s.replace(old, old + "    sona_said = 0\n", 1)
old = """    libcalamares.job.setprogress(INSTALL_PROGRESS_END)
    return None"""
assert s.count(old) == 1
s = s.replace(old, """    libcalamares.utils.debug("SONA-SAY: Sona is installed.")
""" + old, 1)
# When installing Sona fails, that is said too, at once and whatever
# Calamares writes in its log afterwards. The words are the ones
# sona-install-speech uses for any failed installation (FAILED there), so
# that the sentence is said once. The window then says why in its first
# sentences, and has everything that was printed below them. It said only
# "nixos-install failed", with the reason at the end of a long text.
for old, new in (
        ('            return (_("nixos-install failed"), _(output))\n',
         '            return (sona_why(output), output)\n'),
        ('        return (_("nixos-install failed"), _("Installation failed to complete"))\n',
         '        import traceback\n        return (sona_why(""), traceback.format_exc())\n')):
    assert s.count(old) == 1
    indent = old[:len(old) - len(old.lstrip())]
    s = s.replace(old, indent + '''libcalamares.utils.debug("SONA-SAY: The installation failed. The installer's window says why.")
''' + new, 1)

# The result must still be a program Python can read. A mistake here would
# otherwise only show when someone presses Install.
compile(s, py, "exec")
open(py, "w").write(s)
print("Sona added to the installer")

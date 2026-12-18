"""Arch package transactions and optional Btrfs root recovery for Sona Manager."""

import csv
import fcntl
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile


# Pacman enforces hard dependencies. Also protect optional parts of the
# accessible session, recovery tools and the system needed to log back in.
PROTECTED = frozenset("""
    sona-manager sona-desktop metacity metacity-sona marco sxhkd xsettingsd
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


class ArchBackend:
    name = "Arch Linux"
    commands = {"find", "search", "list", "check", "gui", "window", "help", "-h", "--help",
                "add", "install", "remove", "uninstall", "update", "upgrade", "snapshot",
                "snapshots", "undo"}
    include_flatpak = False
    search_message = "Searching the local pacman package lists."
    install_hint = "To install a package and update Arch, run sona add NAME."
    update_hint = " Run sona update to update Arch."

    @staticmethod
    def query(command, empty_code=None, timeout=120):
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                env=dict(os.environ, LC_ALL="C"))
        if result.returncode == 0:
            return result.stdout.splitlines()
        if result.returncode == empty_code and not result.stderr.strip():
            return []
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
        return [tuple(row) for row in packages.values()]

    def installed(self):
        return self.query(["pacman", "-Qqe"], 1)

    def list_programs(self):
        names = self.installed()
        print("Explicitly installed packages:")
        print("\n".join(names) or "None.")

    def updates(self):
        # pacman-contrib uses a separate sync database. Never run pacman -Sy.
        if not shutil.which("checkupdates"):
            raise RuntimeError("Install pacman-contrib to check for updates.")
        return [line.split()[0] for line in self.query(["checkupdates"], 2)
                if line.strip()]

    actions = {"add": "add", "install": "add", "remove": "remove", "uninstall": "remove",
               "update": "update", "upgrade": "update", "snapshot": "snapshot",
               "snapshots": "snapshots", "undo": "undo"}
    help = """Sona Manager for Arch Linux
    sona gui            open the package manager
    sona find WORDS     search configured repositories
    sona list           list explicitly installed packages
    sona add NAME...    install packages and update the system
    sona remove NAME... remove only the packages named
    sona check          check for updates without changing the system database
    sona update         update the whole system from configured repositories
    sona snapshot       make a root restore point with Snapper
    sona snapshots      list Sona restore points
    sona undo NUMBER    select a restore point for the next boot
Recovery requires a configured Snapper root. See the Arch guide for boot requirements."""

    @staticmethod
    def validate(action, args):
        if action in ("add", "remove"):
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
        elif action not in ("update", "snapshot", "snapshots") or args:
            raise RuntimeError("Unexpected arguments. Run sona help.")

    @staticmethod
    def question(action, args):
        names = ", ".join(args)
        return {
            "add": f"Install {names} and update the whole Arch system?",
            "remove": f"Remove {names} from this computer?",
            "update": "Update the whole Arch system from its configured repositories?",
            "snapshot": "Create a Snapper restore point for the root filesystem?",
            "undo": (f"Restore the entire system root from point {names} at the next boot? "
                     "Later changes to system files will be lost. Save your work first."),
        }[action]

    def change_cli(self, argv, log):
        action, args = self.actions[argv[0]], argv[1:]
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
            with open("/run/sona-manager.lock", "a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise RuntimeError("Another Sona change is running. Try again when it finishes.") from None
                log(self.change(action, args, log))
            return 0
        except (OSError, RuntimeError, subprocess.TimeoutExpired, EOFError) as e:
            log(f"Error: {e}")
            return 1

    def change(self, action, args, log):
        self.validate(action, args)
        if action == "snapshots":
            rows = self.snapshots()
            return "\n".join(f"{n}: {desc}" for n, desc in rows.items()) or "No Sona restore points."
        if PENDING.exists():
            raise RuntimeError("A restore point has been selected. Restart before making more changes.")
        if action == "snapshot":
            return "Created restore point " + self.snapshot("manual") + "."
        if action == "undo":
            return self.restore(args[0])
        # Do not let a group, virtual provider or file path expand a request.
        if args:
            available = set(self.query(["pacman", "-Qq" if action == "remove" else "-Slq"]))
            missing = [n for n in args if n not in available]
            if missing:
                where = "installed packages" if action == "remove" else "the local repository lists"
                raise RuntimeError("Not found in " + where + ": " + ", ".join(missing) + ".")
        if action == "remove":
            for item in Path("/usr/lib/modules").glob("*/pkgbase"):
                if item.read_text().strip() in args:
                    raise RuntimeError("Sona cannot remove an installed kernel.")
        if SNAP_CONFIG.exists():
            number = self.snapshot(("before " + action + " " + " ".join(args)).strip()[:160])
            log(f"Progress: Created root restore point {number}.")
        else:
            log("Progress: No Snapper root configuration. No restore point will be made.")
        warning = self.transaction(action, args, log)
        if action == "remove":
            result = "Removed " + ", ".join(args) + "."
        elif action == "add":
            result = "Installed or already up to date: " + ", ".join(args) + "."
        else:
            result = "Arch update completed."
        return result + (" Pacman reported warnings. Read /var/log/sona-manager-pacman.log." if warning else "")

    def transaction(self, action, args, log):
        # Even a full upgrade can silently accept a replacement with --noconfirm.
        # Have libalpm check its *actual* removal set under its transaction lock.
        # Allow only explicit, validated -R targets. Never disable dependency checks.
        with tempfile.TemporaryDirectory(prefix="sona-hooks-", dir="/run") as hooks:
            exclude = "".join(f"Target = !{n}\n" for n in args) if action == "remove" else ""
            Path(hooks, "00-sona-protect.hook").write_text(
                "[Trigger]\nType = Package\nOperation = Remove\nTarget = *\n" + exclude +
                "\n[Action]\nWhen = PreTransaction\nAbortOnFail\n"
                "Description = Sona blocked an unexpected package removal\nExec = /usr/bin/false\n")
            # Keep the administrator's hooks even on systems with custom HookDir.
            folders = [d for d in self.query(["pacman-conf", "HookDir"]) if os.path.isdir(d)]
            flags = [part for folder in [*folders, hooks] for part in ("--hookdir", folder)]
            operation = ["-R"] if action == "remove" else ["-Syu", "--needed"]
            command = ["pacman", *operation, *flags, "--color", "never", "--noconfirm",
                       "--noprogressbar", "--", *args]
            log("Progress: " + ("Removing packages." if action == "remove" else
                               "Checking repositories and applying the full Arch upgrade."))
            # No timeout or interactive stdin during a commit. Save pacman's
            # diagnostics separately so the screen reader gets a short result.
            with open("/var/log/sona-manager-pacman.log", "w+", encoding="utf-8", errors="replace") as out:
                result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=out,
                                        stderr=subprocess.STDOUT, env=dict(os.environ, LC_ALL="C"))
                out.seek(0)
                lines = out.read().splitlines()
            if result.returncode:
                if any("Sona blocked an unexpected" in line for line in lines):
                    raise RuntimeError("Pacman proposed removing other packages. "
                                       "Sona stopped the transaction. Review the package replacements.")
                errors = [line for line in lines if line.startswith(("error:", ":: "))]
                details = " ".join((errors or lines)[-3:])[:500]
                raise RuntimeError(f"Pacman failed. {details} See /var/log/sona-manager-pacman.log.")
            if any(line.startswith("error:") for line in lines):
                raise RuntimeError("Pacman reported an error after processing packages. "
                                   "Check /var/log/sona-manager-pacman.log before restarting.")
            return any(line.startswith("warning:") for line in lines)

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

    def run_window(self, parent, Gtk, cycle_focus, search, update):
        """Reuse Manager's accessible lists, dialogs, progress and worker threads.
        Only construct controls for functions provided on Arch."""
        backend = self

        class ArchWindow(parent):
            def __init__(self):
                Gtk.Window.__init__(self, title="Sona Manager")
                self.set_default_size(850, 570)
                self.busy = False
                self.mode = None
                page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                page.set_border_width(10)
                self.add(page)
                self.find = self.search_box(page, "Search for:", "Search for new software",
                                            lambda _entry: self.find_packages())
                top = self.buttons(page, [
                    ("Search", self.find_packages),
                    ("Installed programs", self.show_installed),
                    ("Check for updates", self.check),
                    ("Update Arch", lambda: self.change("update", [])),
                ])
                self.rows = self.make_list("Programs", None, "Type a search and press Enter.")
                self.frame = self.titled("Programs", self.rows)
                page.pack_start(self.frame, True, True, 0)
                self.apply_button, = self.buttons(page, [("Install selected", self.apply_selected)])
                self.apply_button.set_sensitive(False)
                recovery = self.buttons(page, [
                    ("Create restore point", lambda: self.change("snapshot", [])),
                    ("List restore points", self.show_snapshots),
                    ("Close", self.close),
                ])
                self.progress_bar = Gtk.ProgressBar()
                self.progress_bar.get_accessible().set_name("Progress")
                self.progress_bar.set_show_text(True)
                self.progress_bar.set_no_show_all(True)
                self.progress_timer = self.progress_hide = None
                page.pack_start(self.progress_bar, False, False, 0)
                self.messages = Gtk.TextView()
                self.messages.set_editable(False)
                self.messages.set_wrap_mode(Gtk.WrapMode.WORD)
                self.messages.get_accessible().set_name("Log")
                log = self.titled("Log", self.messages)
                log.set_size_request(-1, 90)
                page.pack_start(log, False, True, 0)
                self.set_up_announcing()
                stops = [self.find, *top, self.rows, self.apply_button, *recovery, self.messages]
                self.connect("key-press-event", lambda win, event: cycle_focus(win, stops, event))
                self.connect("delete-event", self.on_close)
                self.connect("destroy", Gtk.main_quit)
                self.show_all()
                self.find.grab_focus()

            def refocus(self, lb):
                if not lb.get_selected_row():
                    self.find.grab_focus()
                return False

            def show_rows(self, mode, title, rows, message):
                self.mode = mode
                self.frame.set_label(title)
                self.rows.get_accessible().set_name(title)
                self.fill(self.rows, rows)
                self.apply_button.set_label({"add": "Install selected", "remove": "Remove selected",
                                             "undo": "Restore selected", "update": "Update Arch"}[mode])
                self.apply_button.set_sensitive(bool(rows))
                self.say(message)
                if rows:
                    self.rows.get_selected_row().grab_focus()

            def find_packages(self):
                words = self.find.get_text().split()
                if not words:
                    self.say("Type a program name first.")
                    return

                def done(found, error):
                    if error:
                        self.tell(found, True)
                        return
                    rows = [(n, f"{n}: {d}" if d else n) for n, _, d in found[:100]]
                    more = " Showing the first 100. Add words to narrow the search." if len(found) > 100 else ""
                    self.show_rows("add", "Search results", rows, f"Found {len(found)} packages." + more)

                self.work(backend.search_message, lambda log: search(words), done)

            def show_installed(self):
                def done(names, error):
                    if error:
                        self.tell(names, True)
                        return
                    self.show_rows("remove", "Explicitly installed packages", [(n, n) for n in names],
                                   f"{len(names)} explicitly installed packages.")
                self.work("Listing installed programs.", lambda log: backend.installed(), done)

            def check(self):
                def done(names, error):
                    if error:
                        self.tell(names, True)
                        return
                    self.show_rows("update", "Available updates", [(n, n) for n in names],
                                   f"{len(names)} updates available." if names else "Everything is up to date.")
                self.work("Checking for updates.", lambda log: backend.updates(), done)

            def show_snapshots(self):
                if not self.free():
                    return

                def done(lines, error):
                    if error:
                        self.tell(lines, True)
                        return
                    rows = [(s.split(":", 1)[0], s) for s in lines if re.match(r"^[0-9]+: ", s)]
                    self.show_rows("undo", "Root restore points", rows, f"{len(rows)} restore points.")
                self.work("Looking up restore points.", self.as_root(["snapshots"], keep_all=True), done)

            def apply_selected(self):
                name = self.selected(self.rows)
                if name:
                    self.change(self.mode, [] if self.mode == "update" else [name])

            def change(self, action, args):
                if not self.free():
                    return
                try:
                    backend.validate(action, args)
                except RuntimeError as e:
                    self.tell(str(e), True)
                    return
                dialog = Gtk.MessageDialog(transient_for=self, modal=True,
                                           message_type=Gtk.MessageType.QUESTION,
                                           buttons=Gtk.ButtonsType.YES_NO,
                                           text=backend.question(action, args))
                dialog.set_default_response(Gtk.ResponseType.NO)
                answer = dialog.run()
                dialog.destroy()
                if answer != Gtk.ResponseType.YES:
                    return

                def done(result, error):
                    self.tell(result, error)
                    if not error:
                        self.apply_button.set_sensitive(False)
                        self.fill(self.rows, [])
                        self.find.grab_focus()
                self.work("Starting. You may be asked for your password.",
                          self.as_root([action, "--confirmed", *args]), done)

        window = ArchWindow()
        if update:
            window.check()
        Gtk.main()
        return 0

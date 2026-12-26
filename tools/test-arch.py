#!/usr/bin/env python3
"""Sona on Arch in a hidden virtual machine: installed, started, heard, Sona Manager used,
updated with Sona Manager's own update, and started and heard again.

    env -u DISPLAY -u WAYLAND_DISPLAY python3 tools/test-arch.py [OPTIONS]

It needs nothing but Nix: tools it does not find (QEMU, whisper, sox and the rest) come
from this checkout's nixpkgs ("nix shell --inputs-from"). It took 6 minutes on December 24,
2026, the day after the disc was made; the update grows as the disc gets older. What it does:

1. Installs Sona from Sona's Arch disc (the one at sonalinux.com/arch/iso, downloaded once and
   kept in ~/.cache/sona-test-arch while its checksum stays the same), with Sona's installer
   driven through the accessibility bus as a screen reader user would (tools/arch-test:
   run.sh and drive.py): Erase disk, the account "tester" with the password "sonatest1",
   automatic login. The disc's own test switch (sona.test=1, a drive labelled SONATEST) does it.
2. Starts the installed system with a network. Linda must be heard: QEMU records the machine's
   sound card (wavcapture), and whisper turns it into text, a minute at a time.
3. In the Sona desktop (tools/arch-test/manager.py, run by agent.sh in the machine), keys
   typed into the machine's own X server: Control+Alt+H opens Sona Manager on Get Support;
   Alt and a letter go to Updates, Speech, Installed Programs and System, and Tab goes into
   each, with what has the keyboard read from the accessibility bus and what Linda said heard.
4. Updates the whole computer with Sona Manager's Updates category: Check for updates, Install
   now, the password typed into the Sona desktop's password window, then pacman -Syu from
   Arch's mirrors and sonalinux.com/arch, as on a person's computer. The disc is older than the
   repositories, so there is always something to update. (Without --sona-tools the update is
   made by the Sona Manager the disc installed, which can be older than the published one; the
   disc of December 23, 2026 has one that stops at Arch's sdl2-compat. Use --sona-tools to test
   today's.)
5. Starts the updated computer again: Linda must be heard, and Sona Manager's Check for updates
   must say that nothing is left to install.

Options:
  --disc FILE.iso       another Sona Arch disc instead of the published one, for example one
                        built with the Arch packaging (it needs its sona.test=1 switch)
  --package FILE        a locally built package (NAME-VERSION-x86_64.pkg.tar.zst), put in place
                        before the checks; more than one may be given. It goes into a repository
                        of its own, first in pacman.conf, so the update keeps it.
  --offer FILE          a locally built package, offered as Sona's repository offers a new one:
                        not installed first. It goes into a repository of its own, first in
                        pacman.conf, whose address has sonalinux.com/arch in it, so that Sona
                        Manager takes it for Sona's (its app updates look only there) and the
                        update finds it. More than one may be given.
  --apps-first          in Updates, first the update (which a Sona Manager from before December
                        24, 2026 stops at Arch's sdl2-compat; it also fetches every repository's
                        list, which Update apps now needs), then Update apps now with the
                        password, a wait for what it brought to finish, and the update again.
                        That is what a person with an older Sona Manager does and is then told
                        (sona-manager-catch-up in the Arch packaging).
  --sona-tools SOURCE   a Sona checkout's programs, put in place of the installed files made
                        from them before the checks, and again after every pacman run (so the
                        update runs with them too). SOURCE is a folder (". " for this one) or a
                        branch or commit of this repository. See tools/arch-test/put-tools.sh
                        for which files go where.
  --disk DISK.qcow2     skip the install: start from an installed disk kept by --keep. It is
                        not changed (the test writes to a copy-on-write file beside it).
  --keep                keep the installed disk (installed.qcow2 in the test folder) for --disk.
  --drives              instead of steps 4 and 5: two more drives inside the machine, and Sona
                        Manager's Drives (Disk Space) with keys: one with photos on it is used as
                        it is, the other, empty, is erased and formatted, and both open at every
                        start (fstab lines of Sona Manager's, by UUID and with nofail). After a
                        restart both must be open, and Stop opening it at start closes one.
  --work FOLDER         the test folder (default: a new /tmp/sta-NAME). Keep it short: QEMU's
                        sockets are in it, and a socket's path may be 108 characters at most.
  --cache FOLDER        where the disc and the whisper model are kept (~/.cache/sona-test-arch).

The machine has no window and its sound card leads nowhere, so nothing is seen or heard on this
computer, and it never touches this computer's display, sound, accessibility bus or D-Bus. It
ends with "PASS" and exit status 0, or "FAIL" with what failed and exit status 1. The test
folder keeps everything: the serial log, what was heard (heard-*.txt), the recordings and a
picture of the screen at the end of each start (*.ppm).
"""
import argparse
import csv
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FILES = os.path.join(HERE, "arch-test")
DISC_URL = "https://sonalinux.com/arch/iso/sona-arch.iso"
MODEL = "ggml-small.en-q5_1.bin"
TOOLS = {"qemu-system-x86_64": "qemu", "qemu-img": "qemu", "bsdtar": "libarchive",
         "mkfs.fat": "dosfstools", "mcopy": "mtools", "sox": "sox", "whisper-cli": "whisper-cpp",
         "curl": "curl", "git": "git"}
# Never a window, a sound or a bus of this computer's.
for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
    os.environ.pop(name, None)


def reexec_with_tools():
    """Starts this script again inside nix shell when a tool it needs is missing."""
    missing = sorted({pkg for tool, pkg in TOOLS.items() if shutil.which(tool) is None})
    if not missing:
        return
    if os.environ.get("SONA_TEST_ARCH_SHELL"):
        sys.exit("test-arch: still missing after nix shell: " + ", ".join(missing))
    print("test-arch: getting", ", ".join(missing), "from nixpkgs", flush=True)
    os.environ["SONA_TEST_ARCH_SHELL"] = "1"
    args = ["nix", "shell", "--inputs-from", REPO, "nixpkgs#python3"]
    args += [f"nixpkgs#{p}" for p in sorted(set(TOOLS.values()))]
    os.execvp("nix", args + ["-c", "python3", os.path.abspath(__file__), *sys.argv[1:]])


def parse():
    p = argparse.ArgumentParser(description="Sona on Arch in a hidden virtual machine.")
    p.add_argument("--disc")
    p.add_argument("--package", action="append", default=[])
    p.add_argument("--offer", action="append", default=[])
    p.add_argument("--apps-first", action="store_true")
    p.add_argument("--sona-tools")
    p.add_argument("--disk")
    p.add_argument("--keep", action="store_true")
    p.add_argument("--drives", action="store_true")
    p.add_argument("--work")
    p.add_argument("--cache", default=os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "sona-test-arch"))
    o = p.parse_args()
    for f in o.package + o.offer:
        if not (os.path.isfile(f) and f.endswith(".pkg.tar.zst")):
            p.error(f"{f}: not a package file (NAME-VERSION-ARCH.pkg.tar.zst)")
    if o.disk and not os.path.isfile(o.disk):
        p.error(f"--disk {o.disk}: there is no such file")
    if o.disc and not os.path.isfile(o.disc):
        p.error(f"--disc {o.disc}: there is no such file")
    return o


def run(cmd, **kw):
    kw.setdefault("check", True)
    return subprocess.run(cmd, **kw)


class Test:
    def __init__(self, o):
        self.o = o
        self.work = os.path.abspath(o.work) if o.work else tempfile.mkdtemp(prefix="sta-", dir="/tmp")
        os.makedirs(self.work, exist_ok=True)
        if len(os.path.join(self.work, "m9")) > 100:
            sys.exit("test-arch: the test folder's name is too long for QEMU's sockets; use --work /tmp/NAME")
        self.failures = []
        self.started = time.time()
        self.log = open(os.path.join(self.work, "test.log"), "a", buffering=1)
        self.say("test folder:", self.work)

    def say(self, *words):
        line = " ".join(str(w) for w in words)
        print("test-arch:", line, flush=True)
        self.log.write(line + "\n")

    def fail(self, what):
        self.say("FAIL:", what)
        self.failures.append(what)

    # ----- what the test needs -----

    def disc(self):
        if self.o.disc:
            return os.path.abspath(self.o.disc)
        os.makedirs(self.o.cache, exist_ok=True)
        iso = os.path.join(self.o.cache, "sona-arch.iso")
        want = run(["curl", "-fsSL", DISC_URL + ".sha256"], capture_output=True, text=True).stdout.split()[0]
        known = os.path.join(self.o.cache, "sona-arch.iso.checked")
        if os.path.exists(iso) and os.path.exists(known) and open(known).read().strip() == want:
            self.say("Sona's Arch disc is already here, checksum", want[:16])
            return iso
        self.say("downloading Sona's Arch disc (about 2.3 GB) to", self.o.cache)
        run(["curl", "-fL", "--retry", "3", "-C", "-", "-o", iso + ".part", DISC_URL])
        digest = hashlib.sha256()
        with open(iso + ".part", "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != want:
            os.unlink(iso + ".part")
            sys.exit("test-arch: the downloaded disc's checksum is wrong; try again")
        os.replace(iso + ".part", iso)
        with open(known, "w") as f:
            f.write(want + "\n")
        return iso

    def firmware(self):
        out = run(["nix", "build", "--inputs-from", REPO, "--print-out-paths", "-o",
                   os.path.join(self.work, "ovmf"), "nixpkgs#OVMF.fd"],
                  capture_output=True, text=True).stdout.split()[0]
        return os.path.join(out, "FV", "OVMF.fd")

    def model(self):
        for path in (os.path.expanduser("~/.local/share/sona-dictate/" + MODEL),
                     os.path.join(self.o.cache, MODEL)):
            if os.path.exists(path) and os.path.getsize(path) > 1000000:
                return path
        os.makedirs(self.o.cache, exist_ok=True)
        self.say("downloading whisper's speech model to", self.o.cache)
        run(["whisper-cpp-download-ggml-model", MODEL[5:-4], self.o.cache], stdout=subprocess.DEVNULL)
        return os.path.join(self.o.cache, MODEL)

    def drive(self):
        """The SONATEST drive: the scripts, and the local changes to put in place."""
        folder = os.path.join(self.work, "drive")
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        for name in os.listdir(FILES):
            shutil.copy(os.path.join(FILES, name), folder)
        if self.o.package:
            os.makedirs(os.path.join(folder, "packages"))
            for f in self.o.package:
                shutil.copy(f, os.path.join(folder, "packages"))
                self.say("local package:", os.path.basename(f))
        if self.o.offer:
            os.makedirs(os.path.join(folder, "offered"))
            for f in self.o.offer:
                shutil.copy(f, os.path.join(folder, "offered"))
                self.say("offered package:", os.path.basename(f))
        if self.o.apps_first:
            with open(os.path.join(folder, "apps-first"), "w") as f:
                f.write("Update apps now first\n")
        if self.o.sona_tools:
            self.tools_tar(self.o.sona_tools, os.path.join(folder, "sona-tools.tar"))
        if self.o.drives:
            with open(os.path.join(folder, "drives-mode"), "w") as f:
                f.write("Sona Manager's Drives, instead of the update (tools/test-arch.py --drives)\n")
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(folder) for f in fs)
        image = os.path.join(self.work, "sonatest.img")
        if os.path.exists(image):
            os.unlink(image)
        run(["mkfs.fat", "-C", "-n", "SONATEST", image, str(size // 1024 + 65536)], stdout=subprocess.DEVNULL)
        run(["mcopy", "-s", "-i", image, *[os.path.join(folder, n) for n in sorted(os.listdir(folder))], "::"])
        return image

    def tools_tar(self, source, tar):
        parts = ["sona-tools", "installer/sona-hardware.py", "team-software/catalog.json"]
        if os.path.isdir(source):
            source = os.path.abspath(source)
            if not os.path.isfile(os.path.join(source, "sona-tools", "sona")):
                sys.exit(f"test-arch: {source} is not a Sona checkout (no sona-tools/sona)")
            with tarfile.open(tar, "w") as t:
                for part in parts:
                    if os.path.exists(os.path.join(source, part)):
                        t.add(os.path.join(source, part), arcname=part)
            commit = run(["git", "-C", source, "describe", "--always", "--dirty"], capture_output=True,
                         text=True, check=False).stdout.strip()
            self.say(f"sona-tools from the folder {source} ({commit or 'not a git checkout'})")
        else:
            with open(tar, "wb") as f:
                run(["git", "-C", REPO, "archive", "--format=tar", source, *parts], stdout=f)
            self.say(f"sona-tools from {source} ({run(['git', '-C', REPO, 'rev-parse', '--short', source], capture_output=True, text=True).stdout.strip()})")

    # ----- the machine -----

    def qemu(self, args, name, net):
        for d in ("home", "config", "run"):
            os.makedirs(os.path.join(self.work, d), mode=0o700, exist_ok=True)
        # A private home and runtime folder: QEMU can't reach this computer's sound or desktop.
        env = {"PATH": os.environ["PATH"], "HOME": os.path.join(self.work, "home"),
               "XDG_CONFIG_HOME": os.path.join(self.work, "config"),
               "XDG_RUNTIME_DIR": os.path.join(self.work, "run")}
        self.mon = os.path.join(self.work, "m" + name[0])
        self.serial = os.path.join(self.work, name + ".serial")
        open(self.serial, "w").close()  # a busy computer: follow() reads it before QEMU makes it
        cmd = ["qemu-system-x86_64", "-enable-kvm", "-machine", "q35", "-cpu", "host", "-m", "6144", "-smp", "4",
               "-bios", self.ovmf, "-display", "none", "-vga", "std",
               "-audiodev", "none,id=a", "-device", "intel-hda", "-device", "hda-output,audiodev=a",
               "-monitor", f"unix:{self.mon},server,nowait", "-serial", f"file:{self.serial}",
               *(["-nic", "user,model=virtio-net-pci"] if net else ["-nic", "none"]), *args]
        self.vm = subprocess.Popen(cmd, env=env, stdout=open(self.serial + ".qemu", "w"), stderr=subprocess.STDOUT)

    def monitor(self, command):
        for _ in range(100):
            if os.path.exists(self.mon):
                break
            time.sleep(0.5)
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(self.mon)
            s.recv(4096)
            s.sendall((command + "\n").encode())
            time.sleep(0.5)
            s.close()
        except OSError as e:
            self.say(f"monitor ({command}): {e}")

    def follow(self, prefixes, until, limit, marks=None, wav=None):
        """Prints the machine's lines that start with prefixes, until a line holds one of until,
        the machine stops, or limit seconds. Returns the whole serial text. A "MARK" line goes
        into marks with how far the recording (wav) had got: QEMU leaves out the time when
        nothing plays, so the clock would not say where in the recording it is."""
        end, seen, text = time.time() + limit, 0, ""
        while time.time() < end:
            time.sleep(0.25)
            text = open(self.serial, errors="replace").read()
            lines = [line for line in text.splitlines() if line.startswith(prefixes)]
            for line in lines[seen:]:
                self.say(line[:300])
                if marks is not None and " MARK " in line:
                    marks.append((line.split(" MARK ", 1)[1].strip(), self.recorded(wav)))
            seen = len(lines)
            if any(u in text for u in until) or self.vm.poll() is not None:
                break
        return text

    def stop(self, wait=180):
        for _ in range(wait):
            if self.vm.poll() is not None:
                return
            time.sleep(1)
        self.monitor("quit")
        self.vm.wait(timeout=60)

    # ----- the steps -----

    def install(self, iso, drive):
        self.say("1. installing Sona from", os.path.basename(iso), "(Calamares, driven through the accessibility bus)")
        boot = os.path.join(self.work, "disc")
        os.makedirs(boot, exist_ok=True)
        for f in ("arch/boot/x86_64/vmlinuz-linux", "arch/boot/x86_64/initramfs-linux.img",
                  "boot/syslinux/archiso_sys-linux.cfg"):
            run(["bsdtar", "-xf", iso, "-C", boot, f])
        cfg = open(os.path.join(boot, "boot/syslinux/archiso_sys-linux.cfg")).read()
        append = [line.split(None, 1)[1] for line in cfg.splitlines() if line.strip().startswith("APPEND")][0].strip()
        disk = os.path.join(self.work, "installed.qcow2")
        run(["qemu-img", "create", "-f", "qcow2", disk, "60G"], stdout=subprocess.DEVNULL)
        self.qemu(["-kernel", os.path.join(boot, "arch/boot/x86_64/vmlinuz-linux"),
                   "-initrd", os.path.join(boot, "arch/boot/x86_64/initramfs-linux.img"),
                   # The disc's test service owns ttyS0; a login prompt there would hang up its output.
                   "-append", append + " sona.test=1 console=tty0 console=ttyS0,115200 systemd.mask=serial-getty@ttyS0.service",
                   "-drive", f"file={iso},media=cdrom,readonly=on",
                   "-drive", f"file={disk},if=virtio",
                   "-drive", f"file={drive},format=raw,if=virtio"], "install", net=False)
        text = self.follow(("sona-test:", "drive:", "installed:", "calamares-out:"),
                           ("sona-test: INSTALLED", "sona-test: FAILED"), 5400)
        self.stop()
        if "sona-test: INSTALLED" not in text:
            self.fail("the install did not finish" + (" (it reported a failure)" if "FAILED" in text else " in time"))
            return None
        self.say(f"installed, after {self.minutes()} minutes")
        return disk

    def boot(self, disk, drive, expected, limit):
        name = f"{len(self.boots) + 1}-{expected}"
        self.say(f"starting the installed system ({expected}): recording its sound")
        self.qemu(["-drive", f"file={disk},if=virtio", "-drive", f"file={drive},format=raw,if=virtio",
                   *self.extra], name, net=True)
        wav = os.path.join(self.work, name + ".wav")
        self.monitor(f"wavcapture {wav} a")
        marks = []
        text = self.follow(("sona-arch-test:", "manager:", "put-tools:"), ("sona-arch-test: BOOT DONE",), limit, marks, wav)
        marks.append(("end", self.recorded(wav)))
        self.monitor("stopcapture 0")
        self.monitor(f"screendump {os.path.join(self.work, name)}.ppm")
        self.stop()
        if f"sona-arch-test: PHASE {expected}" not in text:
            self.fail(f"start {name}: the machine did not do the step {expected}")
        if "sona-arch-test: BOOT DONE" not in text:
            self.fail(f"start {name}: the machine did not finish in {limit // 60} minutes")
        # The disc may be older than Sona's name in os-release; after the update it says Sona.
        if expected == "after" and "sona-arch-test: after: os-release: Sona" not in text:
            self.fail(f"start {name}: os-release does not say Sona after the update")
        for line in text.splitlines():
            if line.startswith(("sona-arch-test: FAIL", "manager: FAIL")):
                self.failures.append(f"start {name}: {line.split(': ', 1)[1]}")
        # The local step has nothing to hear: it only puts the local changes in place.
        heard = self.listen(wav, name) if expected != "local" else []
        self.boots.append((name, expected, marks, heard))
        return text

    @staticmethod
    def recorded(wav):
        """How many seconds QEMU has written to the recording (44.1 kHz, 16 bits, stereo)."""
        try:
            return max(0, os.path.getsize(wav) - 44) / 176400
        except OSError:
            return 0.0

    def minutes(self):
        return round((time.time() - self.started) / 60)

    # ----- what was heard -----

    def listen(self, wav, name):
        """What whisper heard, a minute of the recording at a time (two-second overlaps, so a
        word on the edge is in one of them), as (second, phrase); silent minutes are skipped."""
        if not os.path.exists(wav) or os.path.getsize(wav) < 1000:
            self.fail(f"start {name}: nothing was recorded")
            return []
        small = wav[:-4] + "-16k.wav"
        run(["sox", wav, "-r", "16000", "-c", "1", "-b", "16", small])
        pieces = []
        folder = os.path.join(self.work, name + "-pieces")
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        with wave.open(small) as w:
            rate, total = w.getframerate(), w.getnframes()
            step, size = 58 * rate, 60 * rate
            for first in range(0, total, step):
                w.setpos(first)
                frames = w.readframes(size)
                samples = memoryview(frames).cast("h")
                if not samples or max(abs(min(samples)), max(samples)) < 300:
                    continue
                piece = os.path.join(folder, f"{first // rate:06d}.wav")
                with wave.open(piece, "wb") as out:
                    out.setnchannels(1)
                    out.setsampwidth(2)
                    out.setframerate(rate)
                    out.writeframes(frames)
                pieces.append((first // rate, piece))
        if not pieces:
            self.say(f"start {name}: the recording is silent")
            return []
        # Whisper's own times (its CSV file, in milliseconds) say when each phrase was said.
        # Short phrases (-ml, split between words), so each one's time places it in its step.
        args = ["whisper-cli", "-m", self.whisper, "-mc", "0", "-ml", "60", "-sow", "-np", "-ocsv", "-t", "8"]
        for _, piece in pieces:
            args += ["-f", piece]
        run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        heard = []
        for number, (second, piece) in enumerate(pieces):
            try:
                rows = list(csv.reader(open(piece + ".csv")))[1:]
            except OSError:
                rows = []
            for row in rows:
                if len(row) < 3 or not row[0].isdigit():
                    continue
                at = int(row[0]) / 1000
                # The last two seconds of a piece are the first two of the next one.
                if at >= 58 and number + 1 < len(pieces) and pieces[number + 1][0] == second + 58:
                    continue
                said = " ".join(row[2].replace("[BLANK_AUDIO]", "").split())
                if said:
                    heard.append((second + at, said))
        with open(os.path.join(self.work, f"heard-{name}.txt"), "w") as f:
            for at, said in heard:
                f.write(f"[{int(at) // 60:02d}:{int(at) % 60:02d}] {said}\n")
        return heard

    def between(self, heard, marks, first, last):
        """What was heard from mark first to mark last (a few seconds' margin on each side)."""
        times = dict(reversed(marks))
        begin = times.get(first, 0) - 3 if first else 0
        end = times.get(last, marks[-1][1]) + 3 if last else marks[-1][1] + 3
        return " ".join(said for at, said in heard if begin <= at < end)

    def judge_speech(self):
        for name, phase, marks, heard in self.boots:
            if phase == "local":
                continue
            if phase in ("drives", "drives-after"):
                start = self.between(heard, marks, None, "support")
                drives = self.between(heard, marks, "drives", "manager-done")
                self.say(f"start {name}, heard before Sona Manager: {start[:600] or '(nothing)'}")
                self.say(f"start {name}, heard in Drives: {drives[:1500] or '(nothing)'}")
                low = drives.lower()
                if phase == "drives" and not any(w in start.lower() for w in (
                        "lind", "commands for controlling", "pressing other keys")):
                    self.fail(f"start {name}: Linda was not heard at the start")
                if "drive" not in low:
                    self.fail(f"start {name}: Linda was not heard reading the drives")
                for word in (("photos", "erase", "music") if phase == "drives" else ("music",)):
                    if word not in low:
                        self.fail(f"start {name}: Linda was not heard saying {word!r} in Drives")
                # The desktop's notice when a drive inside opens: never "Before you unplug
                # it, press the Menu key and choose Safely remove" (whisper hears "unplug"
                # as "look at it" too).
                if any(w in low for w in ("menu key", "safely remove", "unplug")):
                    self.fail(f"start {name}: the desktop said to unplug a drive inside the computer")
                continue
            start = self.between(heard, marks, None, "support")
            manager = self.between(heard, marks, "support", "check-for-updates")
            self.say(f"start {name}, heard before Sona Manager: {start[:600] or '(nothing)'}")
            self.say(f"start {name}, heard in Sona Manager: {manager[:900] or '(nothing)'}")
            low = start.lower()
            if phase == "check":
                # Whisper mishears the name now and then ("Linder", "Lindertailot"), so the
                # words of Linda's welcome dialog count too.
                if not any(w in low for w in ("lind", "commands for controlling", "pressing other keys")):
                    self.fail(f"start {name}: Linda was not heard at the start")
            elif not start.strip() and not manager.strip():
                self.fail(f"start {name}: nothing was heard after the update")
            if "support" not in manager.lower():
                self.fail(f"start {name}: Linda did not read Get Support when Sona Manager opened")
            if phase == "check" and self.o.apps_first:
                apps = self.between(heard, marks, "update-apps", "notice")
                self.say(f"start {name}, heard in Update apps now and after: {apps[:700] or '(nothing)'}")
                # Parts of the notice, since whisper mishears some ("brought up to read").
                if "caught-up" in dict(marks) and not any(
                        w in apps.lower() for w in ("computer again", "brought up", "then install now")):
                    self.fail(f"start {name}: the notice that Sona Manager caught up was not heard")
            if phase == "check":
                for word in ("update", "speech", "install"):
                    if word not in manager.lower():
                        self.fail(f"start {name}: Linda was not heard saying {word!r} in Sona Manager")
                if "get-lists" in dict(marks):
                    # A computer fresh from the disc: All Software offers the missing lists.
                    software = self.between(heard, marks, "All Software", "Updates")
                    self.say(f"start {name}, heard in All Software: {software[:900] or '(nothing)'}")
                    if "list" not in software.lower():
                        self.fail(f"start {name}: Linda was not heard offering the lists of Arch's programs")
                    if "not available" in software.lower():
                        self.fail(f"start {name}: Linda said that a program is not available")
                done = self.between(heard, marks, "update-done", "end")
                self.say(f"start {name}, heard when the update was done: {done[:400] or '(nothing)'}")
                if "update-done" in dict(marks) and "complete" not in done.lower():
                    self.fail(f"start {name}: Linda was not heard saying the update was completed")
            else:
                checked = self.between(heard, marks, "check-for-updates", "end")
                self.say(f"start {name}, heard after Check for updates: {checked[:400] or '(nothing)'}")
                if "date" not in checked.lower() and "available" not in checked.lower():
                    self.fail(f"start {name}: Linda was not heard saying whether updates are left")

    def main(self):
        self.boots = []
        self.ovmf = self.firmware()
        self.whisper = self.model()
        drive = self.drive()
        if self.o.disk:
            base = os.path.abspath(self.o.disk)
            self.say("1. no install: starting from", base)
        else:
            base = self.install(self.disc(), drive)
            if base is None:
                return self.end()
        disk = os.path.join(self.work, "run.qcow2")
        if os.path.exists(disk):
            os.unlink(disk)
        run(["qemu-img", "create", "-f", "qcow2", "-b", base, "-F", "qcow2", disk], stdout=subprocess.DEVNULL)
        # The two more drives of --drives, with serial numbers the machine finds them by.
        self.extra = []
        if self.o.drives:
            for serial in ("SONADATA", "SONABLANK"):
                image = os.path.join(self.work, serial.lower() + ".qcow2")
                if os.path.exists(image):
                    os.unlink(image)
                run(["qemu-img", "create", "-f", "qcow2", image, "1G"], stdout=subprocess.DEVNULL)
                self.extra += ["-drive", f"file={image},if=none,id={serial.lower()},format=qcow2",
                               "-device", f"virtio-blk-pci,drive={serial.lower()},serial={serial}"]
        later = [("drives", 2400), ("drives-after", 1800)] if self.o.drives else [("check", 9000), ("after", 1800)]
        steps = ([("local", 1800)] if self.o.package or self.o.offer or self.o.sona_tools else []) + later
        for number, (phase, limit) in enumerate(steps, 2):
            self.say(f"{number}. {phase}, after {self.minutes()} minutes")
            text = self.boot(disk, drive, phase, limit)
            if phase == "local" and "sona-arch-test: FAIL" in text:
                self.fail("the local changes could not be put in place")
                break
            if f"sona-arch-test: PASS: {phase}" not in text and phase != "local":
                self.fail(f"the step {phase} did not pass")
                break
        self.judge_speech()
        os.unlink(disk)
        if not self.o.keep and not self.o.disk and os.path.exists(base):
            os.unlink(base)
        elif self.o.keep:
            self.say("the installed disk is kept:", base)
        return self.end()

    def end(self):
        self.say(f"took {self.minutes()} minutes; everything is in {self.work}")
        if self.failures:
            print("FAIL:", "\n      ".join(dict.fromkeys(self.failures)), flush=True)
            return 1
        print("PASS", flush=True)
        return 0


if __name__ == "__main__":
    options = parse()
    reexec_with_tools()
    sys.exit(Test(options).main())

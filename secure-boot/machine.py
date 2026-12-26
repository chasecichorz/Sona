"""The hidden machines of the Secure Boot tests (test-live.py, test-installed.py
and test-install.py): PCs whose firmware trusts Microsoft's keys of some year,
or that have no UEFI at all.

Nothing is seen or heard of them on this computer. They have no window, their
sound card leads nowhere (it can be recorded), QEMU gets no address of this
computer's desktop, sound or D-Bus, and folders of its own. Of the firmware's
settings only copies are written.

The tools come from this checkout's nixpkgs when they are not there already.
KVM is needed, or a start takes many minutes.
"""

import array
import base64
import contextlib
import json
import math
import os
from pathlib import Path
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import wave

HERE = Path(__file__).resolve().parent
TOOLS = {
    "qemu-system-x86_64": "qemu", "qemu-img": "qemu", "qemu-io": "qemu",
    "virt-fw-vars": "python3Packages.virt-firmware", "openssl": "openssl",
    "sox": "sox", "whisper-cli": "whisper-cpp",
}
# What a PC's firmware trusts (which of Microsoft's certificates, by their
# names in virt-firmware).
KEYS = {
    # As sold in 2014, and never updated since.
    "2014": dict(kek=["ms-kek-2011"], db=["windows-2011", "ms-uefi-2011"]),
    # The same PC with every update until today.
    "updated": dict(kek=["ms-kek-2011", "ms-kek-2023"],
                    db=["windows-2011", "ms-uefi-2011", "windows-2023", "ms-uefi-2023"]),
    # A PC that knows only the keys of 2023. Nothing that Ubuntu has signed
    # starts on it yet.
    "2023": dict(kek=["ms-kek-2023"], db=["windows-2023", "ms-uefi-2023"]),
}
MICROSOFT = "77fa9abd-0359-4d32-bd60-28f4e78f784b"
MODELS = ("ggml-large-v3-turbo-q5_0.bin", "ggml-small.en-q5_1.bin")
LISTENING = threading.Lock()

for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
    os.environ.pop(name, None)


def with_tools(*needed):
    """Starts the script again inside nix shell when a tool is missing."""
    missing = sorted({TOOLS[t] for t in needed or TOOLS if shutil.which(t) is None})
    if not missing:
        return
    if os.environ.get("SONA_SECURE_BOOT_SHELL"):
        sys.exit("Still missing after nix shell: " + ", ".join(missing))
    os.environ["SONA_SECURE_BOOT_SHELL"] = "1"
    os.execvp("nix", ["nix", "shell", "--inputs-from", str(HERE.parent), "nixpkgs#python3",
                      *(f"nixpkgs#{p}" for p in missing), "-c", "python3", *sys.argv])


def ovmf():
    """The folder with QEMU's UEFI firmware (SONA_OVMF names another)."""
    if "SONA_OVMF" in os.environ:
        return Path(os.environ["SONA_OVMF"])
    out = subprocess.run(["nix", "build", "--no-link", "--print-out-paths", "--inputs-from", str(HERE.parent),
                          "nixpkgs#OVMFFull.fd"], check=True, stdout=subprocess.PIPE, text=True).stdout
    return Path(out.split()[0]) / "FV"


def firmware(folder, keys, *, secure_boot=True, refused=None):
    """The settings of a PC's firmware, as a new file in this folder. refused:
    a file with Microsoft's list of what must not start any more."""
    certificates = next(Path(shutil.which("virt-fw-vars")).resolve().parent.parent.glob(
        "lib/python*/site-packages/virt/firmware/certs/microsoft.com"))
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
                    "-subj", "/CN=The maker of this pretend PC", "-keyout", folder / "maker.key",
                    "-out", folder / "maker.pem"], check=True, stderr=subprocess.DEVNULL)
    new = folder / "settings.fd"
    command = ["virt-fw-vars", "-l", "warning", "-i", ovmf() / "OVMF_VARS.fd", "-o", new,
               "--set-pk", MICROSOFT, folder / "maker.pem"]
    for name in KEYS[keys]["kek"]:
        command += ["--add-kek", MICROSOFT, certificates / f"{name}.pem"]
    for name in KEYS[keys]["db"]:
        command += ["--add-db", MICROSOFT, certificates / f"{name}.pem"]
    if refused:
        command += ["--set-dbx", refused]
    subprocess.run([*command, "--sb"], check=True)
    if not secure_boot:
        subprocess.run(["virt-fw-vars", "-l", "warning", "--inplace", new, "--set-false", "SecureBootEnable"],
                       check=True)
    return new


# ----- what is plugged in -----

def stick(path, form="raw"):
    return ["-device", "qemu-xhci,id=usb", "-drive", f"if=none,id=stick,format={form},readonly=on,file={path}",
            "-device", "usb-storage,bus=usb.0,drive=stick,removable=on,bootindex=1"]


def cd(path, form="raw"):
    return ["-drive", f"if=none,id=cd,media=cdrom,readonly=on,format={form},file={path}",
            "-device", "ide-cd,drive=cd,bus=ide.5,bootindex=1"]


def disk(path, form="raw", number=0):
    return ["-drive", f"if=none,id=disk{number},format={form},file={path},discard=unmap",
            "-device", f"ide-hd,drive=disk{number},bus=ide.{number},bootindex={number + 2}"]


class Channel:
    """A line to QEMU itself (QMP) or to the agent inside the machine."""

    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(str(path))
        self.buffer = b""
        self.number = 0

    def message(self, until):
        while b"\n" not in self.buffer:
            wait = until - time.monotonic()
            if wait <= 0 or not select.select([self.sock], [], [], wait)[0]:
                return None
            data = self.sock.recv(1 << 20)
            if not data:
                raise ConnectionError("the machine hung up")
            self.buffer += data
        line, self.buffer = self.buffer.split(b"\n", 1)
        try:
            return json.loads(line.strip(b"\xff \r"))
        except ValueError:
            return {}

    def call(self, command, limit=15.0, **arguments):
        """What it answers, or None when it does not answer in time."""
        self.number += 1
        self.sock.sendall(json.dumps(
            {"execute": command, "arguments": arguments, "id": self.number}).encode() + b"\n")
        until = time.monotonic() + limit
        while (message := self.message(until)) is not None:
            if message.get("id") != self.number:
                continue
            if "error" in message:
                raise RuntimeError(f"{command}: {message['error'].get('desc')}")
            return message.get("return", {})
        return None


class Machine:
    """One start of a machine; "with" switches it off again.

    folder: a short one of its own under /tmp, as sockets are in it. Files that
    tell what happened are there too: NAME.serial, NAME.png, NAME.wav.
    settings: the firmware's settings (firmware() above), or None: no UEFI."""

    def __init__(self, folder, name, plugged_in, *, settings=None, cpu="host", memory=4096, cores=4,
                 network=False, record=False):
        self.folder, self.name, self.record = Path(folder), name, record
        self.log = self.folder / f"{name}.serial"
        self.wav = self.folder / f"{name}.wav"
        for socket_file in ("q", "a"):
            (self.folder / socket_file).unlink(missing_ok=True)
        kvm = ["-enable-kvm", "-cpu", cpu] if os.access("/dev/kvm", os.W_OK) else ["-cpu", "max"]
        uefi = [] if settings is None else [
            "-global", "driver=cfi.pflash01,property=secure,value=on",
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={ovmf() / 'OVMF_CODE.ms.fd'}",
            "-drive", f"if=pflash,format=raw,unit=1,file={settings}"]
        self.command = [
            "qemu-system-x86_64", *kvm, "-machine", "q35,smm=on,pcspk-audiodev=a",
            "-m", str(memory), "-smp", str(cores), "-display", "none", "-vga", "std",
            "-audiodev", "none,id=a", "-device", "intel-hda", "-device", "hda-output,audiodev=a",
            *uefi, *plugged_in, "-nic", "user,model=virtio-net-pci" if network else "none",
            "-device", "virtio-rng-pci", "-device", "virtio-serial-pci",
            "-chardev", "socket,id=agent,path=a,server=on,wait=off",
            "-device", "virtserialport,chardev=agent,name=org.qemu.guest_agent.0",
            "-serial", f"file:{self.log.name}", "-qmp", "unix:q,server=on,wait=off", "-no-reboot", "-S"]

    def __enter__(self):
        home = self.folder / "home"
        home.mkdir(mode=0o700, exist_ok=True)
        with open(self.folder / f"{self.name}.qemu", "w") as said:
            self.process = subprocess.Popen(
                self.command, cwd=self.folder, stdin=subprocess.DEVNULL, stdout=said, stderr=said,
                env={"PATH": os.environ["PATH"], "HOME": str(home), "XDG_RUNTIME_DIR": str(home),
                     "TMPDIR": str(self.folder)})
        try:
            until = time.monotonic() + 15
            while True:
                with contextlib.suppress(OSError):
                    self.qemu = Channel(self.folder / "q")
                    break
                if self.process.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("QEMU did not start: " + (self.folder / f"{self.name}.qemu").read_text())
                time.sleep(.05)
            self.qemu.message(time.monotonic() + 10)        # its greeting
            self.qemu.call("qmp_capabilities")
            if self.record:
                self.monitor(f"wavcapture {self.wav.name} a")
            self.qemu.call("cont")
            self.agent = Channel(self.folder / "a")
        except BaseException:
            self.process.kill()
            raise
        self.began = time.monotonic()
        return self

    def __exit__(self, *_):
        if self.process.poll() is None:
            try:
                self.picture(self.name)
                if self.record:
                    self.monitor("stopcapture 0")
                self.qemu.call("quit", limit=5)
            except (OSError, RuntimeError):
                pass
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def monitor(self, line):
        return self.qemu.call("human-monitor-command", **{"command-line": line})

    def press(self, *keys, pause=.15):
        for key in keys:
            self.monitor(f"sendkey {key} 60")
            time.sleep(pause)

    def type(self, text):
        names = {" ": "spc", "/": "slash", "-": "minus", ".": "dot", "=": "equal", ",": "comma",
                 "_": "shift-minus", "(": "shift-9", ")": "shift-0", "$": "shift-4", "+": "shift-equal"}
        self.press(*(names.get(c) or (f"shift-{c.lower()}" if c.isupper() else c) for c in text), pause=.03)

    def picture(self, name):
        self.qemu.call("screendump", filename=f"{name}.png", format="png")

    def serial(self):
        try:
            return self.log.read_text(errors="replace")
        except OSError:
            return ""

    def wait_for(self, *texts, after="", limit=60):
        """The first of these texts to come over the serial line, after
        another."""
        until = time.monotonic() + limit
        while time.monotonic() < until:
            said = self.serial().partition(after)[2] if after else self.serial()
            for text in texts:
                if text in said:
                    return text
            if self.process.poll() is not None:
                break
            time.sleep(.2)
        return None

    def wait_for_firmware(self):
        """Until the firmware starts something. One time in twenty, QEMU's UEFI
        firmware first stands still for a minute, before it has read anything
        from what is plugged in. (stood_still says so. It can lose systems from
        its list then, which it would have to look for on a disk.) Times are
        counted from here."""
        if any("pflash" in part for part in self.command) and (
                self.wait_for("BdsDxe: loading", "No bootable option", limit=120) != "BdsDxe: loading"):
            raise TimeoutError(f"{self.name}: the firmware found nothing to start:\n{self.serial()[-800:]}")
        self.stood_still = time.monotonic() - self.began > 15
        self.began = time.monotonic()

    def wait_for_system(self, limit=240):
        """Until the agent inside answers: Linux runs."""
        until = time.monotonic() + limit
        while time.monotonic() < until:
            if self.process.poll() is not None:
                raise RuntimeError(f"{self.name}: the machine stopped while it started")
            # Early questions can get lost, so it is asked again.
            if self.agent.call("guest-ping", limit=2) is not None:
                return round(time.monotonic() - self.began)
        raise TimeoutError(f"{self.name}: the system did not start in {limit} seconds. The end of the serial "
                           f"line:\n{self.serial()[-1500:]}")

    def unlock(self, passphrase):
        """Types the passphrase of the disk, which has to be a word, once Linux
        asks for it. Then as wait_for_system()."""
        if not self.wait_for("device-mapper: ", limit=60):
            raise TimeoutError(f"{self.name}: Linux did not come to the encrypted disk:\n{self.serial()[-1500:]}")
        for _ in range(4):
            # Nothing says when the question is there. Typed too early, the
            # passphrase is lost, or taken for a wrong one.
            time.sleep(4)
            self.press(*passphrase, "ret")
            with contextlib.suppress(TimeoutError):
                return self.wait_for_system(20)
        self.picture(self.name + "-locked")
        raise TimeoutError(f"{self.name}: the disk stays locked")

    def run(self, script, limit=120):
        """A shell script inside, as root: (exit status, what it printed)."""
        number = self.agent.call("guest-exec", path="/bin/sh", arg=[
            "-c", "export PATH=/run/wrappers/bin:/run/current-system/sw/bin\n" + script],
            **{"capture-output": True})["pid"]
        until = time.monotonic() + limit
        while time.monotonic() < until:
            state = self.agent.call("guest-exec-status", pid=number)
            if state and state["exited"]:
                out = b"".join(base64.b64decode(state.get(k, "")) for k in ("out-data", "err-data"))
                return state.get("exitcode"), out.decode(errors="replace")
            time.sleep(.3)
        raise TimeoutError(f"{self.name}: this took more than {limit} seconds inside the machine:\n{script}")

    def turn_off(self, limit=90):
        """As a person does it, so that the disk is written out."""
        self.picture(self.name)
        if self.record:
            self.monitor("stopcapture 0")
            self.record = False
        with contextlib.suppress(OSError):      # it may be off before it answers
            self.agent.call("guest-shutdown", limit=1)
        try:
            self.process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"{self.name}: the machine did not turn off") from None


# ----- what a system says about itself, and what was heard -----

STATE = r"""
echo "Kernel $(uname -r)"
for variable in SecureBoot SetupMode; do
  file=/sys/firmware/efi/efivars/$variable-8be4df61-93ca-11d2-aa0d-00e098032b8c
  if [ -e "$file" ]; then echo "$variable $(od -An -tu1 -j4 -N1 "$file" | tr -d ' ')"; fi
done
if [ -d /sys/firmware/efi ]; then echo "Firmware UEFI"; else echo "Firmware BIOS"; fi
echo "Lockdown $(sed 's/.*\[\(.*\)\].*/\1/' /sys/kernel/security/lockdown)"
echo "Desktop $(systemctl is-active display-manager)"
echo "Processor $(sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | head -1)"
echo "Unsigned $(cat /sys/module/*/taint | grep -c E)"
"""
# Linda's lock is per display, so the question needs the machine's own one.
READER = r"""
set -- /tmp/.X11-unix/X*
if [ -S "$1" ]; then
  home=/run/user/$(id -u USER)
  runuser -u USER -- env DISPLAY=":${1##*/X}" HOME=/home/USER XDG_RUNTIME_DIR="$home" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$home/bus" sona-reader
fi
"""


def state(machine):
    code, said = machine.run(STATE)
    found = dict(line.split(" ", 1) for line in said.splitlines() if " " in line)
    return found


def linda_runs(machine, user, limit=90):
    """Whether Linda says that she runs, once the desktop is there."""
    until = time.monotonic() + limit
    said = ""
    while time.monotonic() < until:
        said = machine.run(READER.replace("USER", user))[1]
        if "Your screen reader is Linda. It is running." in said:
            return True
        time.sleep(2)
    print(said)
    return False


def beeps(wav, seconds):
    """How often the PC speaker beeped in the first half minute, for this many
    seconds each time. By how long it sounded in all: a busy computer's QEMU
    leaves out the silence between two beeps, or clicks inside one. Nothing else
    is as loud."""
    with wave.open(str(wav)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        samples = array.array("h", w.readframes(30 * rate))[::channels]
    step = rate // 200
    loud = sum(math.sqrt(sum(x * x for x in samples[at:at + step]) / step) > 18000
               for at in range(0, len(samples) - step, step))
    return round(loud / 200 / seconds)


def heard(wav):
    """What was said in a recording, as text, or None when there is no whisper
    model on this computer (SONA_WHISPER names one)."""
    folder = Path.home() / ".local/share/sona-dictate"
    models = [Path(os.environ["SONA_WHISPER"])] if "SONA_WHISPER" in os.environ else [
        folder / name for name in MODELS]
    model = next((m for m in models if m.exists()), None)
    if model is None:
        return None
    with tempfile.TemporaryDirectory() as folder:
        # Each part between two silences by itself: whisper makes nothing of
        # speech that comes after music, such as the sound that Sona starts with.
        subprocess.run(["sox", "-D", wav, "-r", "16000", "-c", "1", "-b", "16", f"{folder}/part.wav",
                        *"silence 1 0.1 1% 1 1.0 1% : newfile : restart".split()],
                       check=True, stderr=subprocess.DEVNULL)
        parts = []
        for part in sorted(Path(folder).iterdir()):
            # (A second is 32000 bytes. What is shorter than a third is a beep.)
            if part.stat().st_size > 10000:
                # Louder, and slower: Linda speaks faster than whisper is used to.
                clear = part.with_suffix(".clear")
                subprocess.run(["sox", "-D", part, "-t", "wav", clear, "tempo", "-s", "0.75", "norm", "-3"], check=True)
                parts += ["-f", clear]
        if not parts:
            return ""
        # One at a time: several at once, beside the machines, have failed.
        with LISTENING:
            done = subprocess.run(["whisper-cli", "-m", model, *parts, "-mc", "0", "-nt", "-np", "-l", "en", "-t", "8"],
                                  capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"whisper stopped with {done.returncode}: {done.stderr[-800:]}")
    return " ".join(done.stdout.split())

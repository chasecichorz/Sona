#!/usr/bin/env python3
"""A real installation from a Sona install disc, in a hidden virtual machine.

    nix shell --inputs-from . nixpkgs#qemu nixpkgs#libarchive -c \\
        python3 tools/test-install-disc.py DISC.iso minimal nogithub

DISC.iso  the install disc: result/iso/NAME.iso after "nix build .#sona-iso",
          or the one from sonalinux.com.
CHOICE    "minimal" or "full": Minimal Sona or Full Sona. (The installer's
          pages no longer ask for it, and always install Full Sona.)
NETWORK   "net" (the internet works), "nogithub" (it works, but GitHub
          cannot be reached), "nosona" (Sona's own server goes away in the
          middle), "drops" (the internet goes away for 40 seconds, time and
          again, like Wi-Fi in a far corner), "nonet" (the machine has no
          network card) or "deadnet" (it has one, and an address, but nobody
          answers: a router without the internet). Left out: net. Without
          the internet only the big disc can install, and only "full".
keep      (after NETWORK) keep the installed disk, DISK.qcow2 in the
          folder it prints, to start it again (tools/test-reset-e2e.py
          does). The account "tester" then has the password "testerpw" and
          root "rootpw", and the installed system talks on its serial line.

MEM=4096 CPUS=2 in the environment make the machine as weak as an old
laptop: 4 GB of memory and two cores (left out: 10 GB and eight).

The disc is started with no window and no sound card, so nothing is seen or
heard on this computer. On its serial line the script does what the
installer does once Install is pressed: it makes one partition on an empty
virtual disk, and then it runs the disc's own installer without its window
(installer/without-window.py), for a person who lives in Paris and reads
English. That is the code that the window runs, so what it writes and does
is the same. It does not click through the installer's pages. It says which
Sona the new computer got: the disc's, or a newer one from GitHub.

It ends with exit status 0 when Sona was installed (the new disk is looked
at for that, and not only what the installer says) and 1 when not, prints
each step, and keeps everything the machine wrote in a log file whose name
it prints first. Why it exists: on December 17, 2026 every installation
turned out to stop when GitHub could not be reached (linda-package.nix says
why). "nogithub" is the test for that. Run it when the installer changes,
or what an installation needs. What only GitHub has is left out then, and
"Said about it" has the names.
"""
import base64
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# What the person answered, by the names of the installer's pages. It should
# not be what the people in offline-install.nix answered: what the big disc
# carries has to do for everybody.
FORMATS = ("LC_ADDRESS", "LC_IDENTIFICATION", "LC_MEASUREMENT", "LC_MONETARY", "LC_NAME", "LC_NUMERIC",
           "LC_PAPER", "LC_TELEPHONE", "LC_TIME")
ANSWERS = {
    "rootMountPoint": "/mnt",
    "firmwareType": "bios",
    "bootLoader": {"installPath": "/dev/vda"},
    "partitions": [{"mountPoint": "/", "fs": "ext4", "fsName": "ext4", "claimed": True, "device": "/dev/vda1"}],
    "username": "tester",
    "fullname": "Tester",
    "locationRegion": "Europe",
    "locationZone": "Paris",
    "localeConf": {"LANG": "en_US.UTF-8", **{name: "fr_FR.UTF-8" for name in FORMATS}},
    "keyboardLayout": "us",
    "keyboardVariant": "",
}
CHOICES = {"minimal": "sona-minimal", "full": "sona"}
NETWORKS = {
    "net": "user,model=virtio-net-pci", "nogithub": "user,model=virtio-net-pci",
    "nosona": "user,model=virtio-net-pci",
    "drops": "user,id=n,model=virtio-net-pci",
    "nonet": "none", "deadnet": "user,model=virtio-net-pci,restrict=on",
}
# Every address these names answer with is refused, and GitHub's own ranges.
GITHUB = ("for h in github.com codeload.github.com api.github.com raw.githubusercontent.com "
          "objects.githubusercontent.com; do for a in $(getent ahostsv4 $h | cut -d' ' -f1 | sort -u); "
          "do iptables -I OUTPUT -d $a -j REJECT; done; done; "
          "iptables -I OUTPUT -d 140.82.112.0/20 -j REJECT; iptables -I OUTPUT -d 185.199.108.0/22 -j REJECT; "
          "if curl -sI -m 8 https://github.com >/dev/null; then echo GITHUB-STILL-ANSWERS; else echo GITHUB-CUT-OFF; fi")
# Nobody answers there any more, when most of the parts are still to come.
SONA = ("echo 'sleep 100; for x in $(getent ahosts sonalinux.com | cut -d\" \" -f1 | sort -u); do case $x in "
        "*:*) ip6tables -I OUTPUT -d $x -j DROP;; *) iptables -I OUTPUT -d $x -j DROP;; esac; touch /tmp/sona-gone; done' "
        "> /tmp/cut-sona && systemd-run --quiet --setenv=PATH=\"$PATH\" bash /tmp/cut-sona")


def main():
    keep = sys.argv[4:5] == ["keep"]
    if len(sys.argv) < 3 or sys.argv[2] not in CHOICES or (len(sys.argv) > 3 and sys.argv[3] not in NETWORKS) \
            or len(sys.argv) > 5 or (len(sys.argv) == 5 and not keep):
        print(__doc__)
        return 2
    iso = os.path.abspath(sys.argv[1])
    choice = sys.argv[2]
    net = sys.argv[3] if len(sys.argv) > 3 else "net"
    # A short folder: a socket's whole path may be 108 characters at most.
    work = tempfile.mkdtemp(prefix="sid-", dir="/tmp")
    log = open(os.path.join(work, "machine.log"), "w", buffering=1)
    print("Everything the machine writes goes to " + log.name, flush=True)

    def say(text):
        log.write("\n### " + text + "\n")
        print(text, flush=True)

    # The kernel, its first file system and its parameters, from the disc.
    subprocess.run(["bsdtar", "-xf", iso, "-C", work, "boot", "EFI"], check=False,
                   stderr=subprocess.DEVNULL)
    # (The disc's folders are read-only; ours must be removable afterwards.)
    subprocess.run(["chmod", "-R", "u+rwX", work], check=False)
    menu = ""
    for folder, _, files in os.walk(work):
        for name in files:
            if name in ("grub.cfg", "isolinux.cfg"):
                menu += open(os.path.join(folder, name), errors="replace").read() + "\n"
    kernel = re.search(r"^\s*linux\s+(\S+)\s+(.*init=\S+.*)$", menu, re.M)
    first = re.search(r"^\s*initrd\s+(\S+)", menu, re.M)
    if not kernel or not first:
        say("FAIL: the disc's start menu names no kernel")
        return 1
    parameters = re.sub(r"\$\{?\w+\}?", "", kernel.group(2)).strip()
    disk = os.path.join(work, "disk.qcow2")
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", disk, "80G"], check=True)
    line = os.path.join(work, "s")
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    machine = subprocess.Popen(
        ["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", os.environ.get("MEM", "10240"),
         "-smp", os.environ.get("CPUS", "8"),
         "-display", "none", "-monitor", "unix:" + line + "m,server=on,wait=off", "-audio", "none",
         "-serial", "unix:" + line + ",server=on,wait=off",
         "-cdrom", iso,
         "-kernel", os.path.join(work, kernel.group(1).lstrip("/")),
         "-initrd", os.path.join(work, first.group(1).lstrip("/")),
         "-append", parameters + " console=tty0 console=ttyS0,115200",
         "-drive", "file=" + disk + ",if=virtio,cache=unsafe",
         "-nic", NETWORKS[net],
         "-device", "virtio-rng-pci"],
        env=env, stdin=subprocess.DEVNULL)
    try:
        return install(machine, line, choice, net, say, log, keep)
    finally:
        if machine.poll() is None:
            machine.kill()       # the one process this script started
            machine.wait()
        # Only the log is kept (and the disk, with keep).
        for name in os.listdir(work):
            if name != "machine.log" and not (keep and name == "disk.qcow2"):
                path = os.path.join(work, name)
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    try:
                        os.remove(path)
                    except OSError:
                        pass


def install(machine, line, choice, net, say, log, keep=False):
    for _ in range(100):
        if os.path.exists(line):
            break
        time.sleep(0.1)
    serial = socket.socket(socket.AF_UNIX)
    serial.connect(line)
    serial.settimeout(1)
    heard = [""]

    def listen(seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                data = serial.recv(65536)
            except socket.timeout:
                continue
            if not data:
                return
            text = data.decode(errors="replace")
            log.write(text)
            heard[0] = (heard[0] + text)[-400000:]

    count = [0]

    def run(command, seconds=180, meanwhile=lambda passed: None):
        """Runs command in the machine's shell: its exit status, and what it printed.
        MEANWHILE gets the seconds that passed, once a second."""
        count[0] += 1
        heard[0] = ""
        serial.sendall((command + " ; echo SONA_END_%d_$?_\n" % count[0]).encode())
        end = time.time() + seconds
        while time.time() < end:
            meanwhile(time.time() + seconds - end)
            if machine.poll() is not None:
                return -2, heard[0]
            done = re.search(r"SONA_END_%d_(\d+)_" % count[0], heard[0])
            if done:
                return int(done.group(1)), heard[0][:done.start()]
            listen(1)
        return -1, heard[0]

    say("Starting the install disc")
    end = time.time() + 420
    while time.time() < end and not re.search(r"login:|\$ |# ", heard[0]):
        if machine.poll() is not None:
            say("FAIL: the virtual machine stopped")
            return 1
        listen(1)
    if not re.search(r"login:|\$ |# ", heard[0]):
        say("FAIL: the disc did not reach a prompt on its serial line in 7 minutes")
        return 1
    time.sleep(3)
    serial.sendall(b"\n")
    listen(3)
    if re.search(r"login:\s*$", heard[0].strip()[-40:]):
        serial.sendall(b"nixos\n")
        listen(4)
    serial.sendall(b"sudo -i\n")
    listen(4)
    serial.sendall(b"export PS1='# '; stty -echo cols 250; unset HISTFILE\n")
    listen(3)
    status, out = run("id -un && nixos-version")
    if status != 0:
        say("FAIL: no administrator's shell on the disc")
        return 1
    say("The disc is running: " + " ".join(out.split()[-3:]))
    if net in ("net", "nogithub", "nosona", "drops"):
        status, out = run("for i in $(seq 60); do curl -sI -m 5 https://cache.nixos.org >/dev/null && break; sleep 2; done; "
                          "curl -sI -m 10 https://cache.nixos.org >/dev/null", 240)
        if status != 0:
            say("FAIL: the machine has no internet, which this test needs")
            return 1
    if net == "deadnet":
        status, out = run("for i in $(seq 60); do ip -4 -o addr show scope global | grep -q inet && break; sleep 1; done; "
                          "ip -4 -o addr show scope global | grep inet && ! curl -sI -m 10 https://cache.nixos.org", 120)
        if status != 0:
            say("FAIL: the machine has no address, or it has the internet")
            return 1
        say("There is a network, and nobody answers in it")
    if net == "nogithub":
        status, out = run(GITHUB, 120)
        if "GITHUB-CUT-OFF" not in out:
            say("FAIL: GitHub still answers; it could not be cut off")
            return 1
        say("GitHub is cut off; the rest of the internet works")
    if net == "nosona":
        status, out = run(SONA, 60)
        if status != 0:
            say("FAIL: Sona's own server can't be cut off\n" + out[-600:])
            return 1
    answers = {**ANSWERS, "packagechooser_packagechooser": CHOICES[choice]}
    if keep:
        answers["also"] = '\n  boot.kernelParams = [ "console=tty0" "console=ttyS0,115200" ];'
    with open(os.path.join(TOP, "installer", "without-window.py"), "rb") as f:
        files = {"/tmp/without-window.py": f.read(), "/tmp/answers.json": json.dumps(answers).encode()}
    steps = [
        "parted -s /dev/vda -- mklabel msdos mkpart primary ext4 1MiB 100%",
        "mkfs.ext4 -q -F -L nixos /dev/vda1",
        "mount /dev/vda1 /mnt",
    ]
    for path, words in files.items():
        # A terminal takes no line of more than 4095 letters.
        words = base64.b64encode(words).decode()
        steps += ["rm -f " + path + ".64"] + ["echo " + words[i:i + 2000] + " >> " + path + ".64"
                                              for i in range(0, len(words), 2000)]
        steps.append("base64 -d " + path + ".64 > " + path)
    for step in steps:
        status, out = run(step)
        if status != 0:
            say("FAIL at: " + step[:80] + "\n" + out[-1500:])
            return 1
    dropped = []

    def drop(passed):
        """Pulls the network cable out, and puts it back in."""
        gone = net == "drops" and passed % 150 > 110
        if gone != bool(len(dropped) % 2):
            dropped.append(int(passed))
            with socket.socket(socket.AF_UNIX) as monitor:
                monitor.connect(line + "m")
                monitor.sendall(b"set_link n %s\n" % (b"off" if gone else b"on"))
                answer = b""
                while answer.count(b"(qemu)") < 2:      # at once, and when it is done
                    answer += monitor.recv(65536)
            log.write("\n### The network is %s, after %d seconds\n" % ("gone" if gone else "back", passed))

    say("Installing %s Sona, with the installer's own code" % choice.capitalize())
    began = time.time()
    status, out = run("bash -c " + shlex.quote(
        "installer=$(ls /nix/store/*-calamares-nixos-extensions-*/lib/calamares/modules/nixos/main.py); "
        "python=$(sed -n '1s/^#!//p' \"$(command -v sona-nixos-install)\"); "
        "\"$python\" -I /tmp/without-window.py install \"$installer\" < /tmp/answers.json > /tmp/install.log 2>&1; r=$?; "
        "grep -v 'copying path\\|^SONA-PROGRESS' /tmp/install.log | tail -n 25; exit $r"), 3 * 3600, drop)
    minutes = (time.time() - began) / 60
    clean = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", out).replace("\r", "")
    if status != 0:
        say("The installer failed after %.0f minutes. Its last lines:\n%s" % (minutes, clean[-3000:]))
        say("RESULT: %s Sona, %s: NOT INSTALLED" % (choice.capitalize(), net))
        return 1
    # Its word for it is not enough: is there a system, and does the start
    # menu name it?
    status, out = run("p=/mnt/nix/var/nix/profiles; s=$(readlink $p/$(readlink $p/system)); "
                      "test -n \"$s\" && test -e /mnt$s/init && grep -q \"$s\" /mnt/boot/grub/grub.cfg")
    if status != 0:
        say("RESULT: %s Sona, %s: NOT INSTALLED. It said that all went well, and there is nothing to start on "
            "the new disk. Its last lines:\n%s" % (choice.capitalize(), net, clean[-3000:]))
        return 1
    say("RESULT: %s Sona, %s: installed in %.0f minutes" % (choice.capitalize(), net, minutes))
    if dropped:
        say("The network was gone %d times" % (len(dropped) // 2))
    if net == "nosona":
        status, out = run("test -e /tmp/sona-gone && ! curl -sI -m 10 https://sonalinux.com")
        say("Sona's own server " + ("went away in the middle" if status == 0 else "still answers, so this tested nothing"))
    # An installer that says how far it is has to be right about it: 50
    # percent when half of the time has gone, more or less.
    status, out = run("grep -a ^SONA-PROGRESS /tmp/install.log | awk '{ p = int($3 * 10); if (p > last) "
                      "{ last = p; printf \"AT %d %d.\\n\", p * 10, $2 } }'")
    course = re.findall(r"AT (\d+) (\d+)\.", out)
    if course:
        say("How far it said it was, and when: " + ", ".join(
            "%s percent after %d:%02d" % (p, *divmod(int(s), 60)) for p, s in course))
    status, out = run("echo USED $(df --output=used -B1 /mnt | tail -n 1).")
    used = re.search(r"USED (\d+)\.", out)
    if used:
        say("It takes %.1f GB of the new disk" % (int(used.group(1)) / 1e9))
    status, out = run("grep SONA-SAY /tmp/install.log; nix --extra-experimental-features nix-command eval --impure "
                      "--raw --expr 'let s = (builtins.fromJSON (builtins.readFile /mnt/etc/nixos/flake.lock))"
                      ".nodes.sona.locked; in \"WHICH ${s.type} ${s.rev or s.path} of ${toString s.lastModified}.\"'")
    which = re.search(r"WHICH (\S+) (\S+) of (\d+)\.", out)
    say("The new computer's Sona: " + ("%s %s, from %s" % (which.group(1), which.group(2), time.strftime(
        "%B %d %H:%M", time.gmtime(int(which.group(3))))) if which else "not found\n" + out[-600:]))
    said = [line.strip() for line in re.findall(r"SONA-SAY: (.*)", out) if not re.search(r"\d+ percent\.$", line.strip())]
    say("Said about it: " + (" ".join(said) or "nothing"))
    if keep:
        # As Calamares sets the person's password (and root's, for the
        # test's serial line).
        status, out = run("nixos-enter --root /mnt -c 'echo tester:testerpw | chpasswd && echo root:rootpw | chpasswd'", 120)
        if status != 0:
            say("FAIL: the passwords could not be set\n" + out[-1500:])
            return 1
        say("Kept the installed disk: " + os.path.join(os.path.dirname(line), "disk.qcow2"))
    run("poweroff", 5)
    time.sleep(4)
    return 0


if __name__ == "__main__":
    sys.exit(main())

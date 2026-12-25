#!/usr/bin/env python3
"""Reset this computer for real, on a Sona installed in a hidden virtual
machine: Keep my files, then Remove everything and the first-start setup,
with the real nixos-rebuild every time.

    nix shell --inputs-from . nixpkgs#qemu nixpkgs#libarchive -c \\
        python3 tools/test-install-disc.py DISC.iso full net keep
    nix shell --inputs-from . nixpkgs#qemu -c \\
        python3 tools/test-reset-e2e.py DISK.qcow2 OUTDIR

DISK.qcow2  the disk test-install-disc.py kept ("keep"): Full Sona, the
            account "tester" (password testerpw), root's password rootpw,
            and a serial line. It is changed: copy it first to keep it.
OUTDIR      where the recordings (boot-N.wav, everything the machine's
            sound card played at each start) and the log go.

The machine has no window: QEMU runs with -display none, and its sound
goes into the wav files, not to this computer's speakers. It is started
with -no-reboot, so each restart inside it ends QEMU, and this starts it
again with a new recording. Keys for the first-start setup are typed on
the machine's own keyboard (QEMU's monitor, sendkey), never on this
computer's.

What it proves, in order:
  1. On the installed Sona: "sona add hello" really installs hello; a
     desktop setting, the speech speed and a file in Documents are changed
     by tester.
  2. "sona reset keep-files", built for real and restarted: tester logs
     in again, the file is there, hello is gone from the running system,
     the desktop setting is back to Sona's, and the speech speed is kept.
  3. "sona reset everything", built for real and restarted: tester and
     /home/tester are gone, and the first-start setup talks.
  4. The setup is driven by keyboard to make "kim" with a password. Its
     build is first broken on purpose: the setup must say so and offer to
     try again, with kim's account still there and with its password; then
     the build is mended and Enter tries again, for real.
  5. After the restart: kim is logged in by itself (automatic login was
     chosen), Home Manager ran for kim, kim's uid and password are the same
     as before the build, and kim also logs in on a text screen with the
     password.
It exits 0 when every step passed, and prints each one.
"""
import os
import re
import socket
import subprocess
import sys
import time

ROOT_PW = "rootpw"
KIM_PW = "kim-pw-42"

failures = []


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    disk = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, "machine.log"), "a", buffering=1)
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    boots = [0]

    def say(text):
        log.write("\n### " + text + "\n")
        print(text, flush=True)

    def check(what, ok, detail=""):
        say(("ok    " if ok else "FAIL  ") + what + ("" if ok or not detail else ": " + detail[-800:]))
        if not ok:
            failures.append(what)
        return ok

    class Machine:
        def __init__(self):
            boots[0] += 1
            n = boots[0]
            self.line = os.path.join("/tmp", f"rse{n}s")
            self.mon = os.path.join("/tmp", f"rse{n}m")
            for p in (self.line, self.mon):
                if os.path.exists(p):
                    os.remove(p)
            self.wav = os.path.join(out, f"boot-{n}.wav")
            self.started = time.time()
            say(f"Starting the machine (start {n}), recording into {self.wav}")
            self.qemu = subprocess.Popen(
                ["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", "8192", "-smp", "8",
                 "-display", "none", "-no-reboot",
                 "-serial", "unix:" + self.line + ",server=on,wait=off",
                 "-monitor", "unix:" + self.mon + ",server=on,wait=off",
                 "-audiodev", "wav,id=snd,path=" + self.wav,
                 "-device", "intel-hda", "-device", "hda-output,audiodev=snd",
                 "-drive", "file=" + disk + ",if=virtio,cache=unsafe",
                 "-nic", "user,model=virtio-net-pci", "-device", "virtio-rng-pci"],
                env=env, stdin=subprocess.DEVNULL)
            for _ in range(100):
                if os.path.exists(self.line) and os.path.exists(self.mon):
                    break
                time.sleep(0.1)
            self.serial = socket.socket(socket.AF_UNIX)
            self.serial.connect(self.line)
            self.serial.settimeout(1)
            self.monitor = socket.socket(socket.AF_UNIX)
            self.monitor.connect(self.mon)
            self.monitor.settimeout(1)
            self.heard = ""
            self.count = 0

        def listen(self, seconds):
            end = time.time() + seconds
            while time.time() < end:
                try:
                    data = self.serial.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    return
                if not data:
                    return
                text = data.decode(errors="replace")
                log.write(text)
                self.heard = (self.heard + text)[-400000:]

        def login(self):
            end = time.time() + 900
            while time.time() < end and "login:" not in self.heard:
                if self.qemu.poll() is not None:
                    return False
                self.listen(1)
                if time.time() - self.started > 60 and int(time.time()) % 20 == 0:
                    self.serial.sendall(b"\n")
            time.sleep(2)
            self.serial.sendall(b"root\n")
            self.listen(3)
            self.serial.sendall(ROOT_PW.encode() + b"\n")
            self.listen(5)
            self.serial.sendall(b"export PS1='# ' TERM=dumb; stty -echo cols 250; unset HISTFILE\n")
            self.listen(3)
            code, said = self.run("id -un")
            return code == 0 and "root" in said

        def run(self, command, seconds=300):
            self.count += 1
            self.heard = ""
            self.serial.sendall((command + " ; echo SONA_END_%d_$?_\n" % self.count).encode())
            end = time.time() + seconds
            while time.time() < end:
                if self.qemu.poll() is not None:
                    return -2, self.heard
                done = re.search(r"SONA_END_%d_(\d+)_" % self.count, self.heard)
                if done:
                    return int(done.group(1)), clean(self.heard[:done.start()])
                self.listen(1)
            return -1, clean(self.heard)

        def value(self, command):
            """The last line command printed (the line typed is echoed first)."""
            _, said = self.run(command, 60)
            lines = [line.strip() for line in said.splitlines()
                     if line.strip() and "SONA_END_" not in line]
            return lines[-1] if lines else ""

        def ok(self, command, seconds=300):
            code, said = self.run(command, seconds)
            return code == 0, said

        def wait_for(self, command, seconds=600):
            end = time.time() + seconds
            while time.time() < end:
                code, said = self.run(command, 60)
                if code == 0:
                    return True, said
                if code == -2:
                    return False, "the machine stopped"
                time.sleep(5)
            return False, said

        def keys(self, names):
            for name in names:
                self.monitor.sendall(f"sendkey {name}\n".encode())
                time.sleep(0.15)
            try:
                while self.monitor.recv(65536):
                    pass
            except (socket.timeout, OSError):
                pass

        def type(self, text):
            names = []
            for c in text:
                if c == "\n":
                    names.append("ret")
                elif c == " ":
                    names.append("spc")
                elif c == "-":
                    names.append("minus")
                elif c.isupper():
                    names.append("shift-" + c.lower())
                else:
                    names.append(c)
            self.keys(names)

        def gone(self, seconds):
            """Wait until the machine ends (it restarted or switched off)."""
            end = time.time() + seconds
            while time.time() < end:
                if self.qemu.poll() is not None:
                    return True
                self.listen(2)
            return False

        def kill(self):
            if self.qemu.poll() is None:
                self.qemu.kill()       # the one process this started
                self.qemu.wait()

    def as_tester(command):
        return ("su - tester -c " + quote("export XDG_RUNTIME_DIR=/run/user/$(id -u) "
                                          "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus "
                                          # The desktop's, so that "linda -k" finds
                                          # the Linda running there.
                                          "DISPLAY=:0 GIO_USE_VFS=local; "
                                          "[ -f ~/.Xauthority ] && export XAUTHORITY=~/.Xauthority; "
                                          + command))

    FONT = "/org/sona/desktop/interface/font-name"
    SAID = "journalctl -b -u sona-first-start -o cat"

    def said(m, words, seconds=300):
        ok, _ = m.wait_for(f"{SAID} | grep -F 'Said: ' | grep -qF {quote(words)}", seconds)
        return check(f"the setup said: {words}", ok)

    m = Machine()
    try:
        # ---------- 1. A used Sona ----------
        if not check("the installed Sona starts and root logs in on the serial line", m.login()):
            return 1
        ok, s = m.wait_for("loginctl list-sessions --no-legend | grep -q tester", 600)
        check("tester is logged in by itself", ok, s)
        ok, s = m.wait_for("systemctl is-active home-manager-tester.service", 600)
        m.ok("sleep 30")   # the desktop and Linda settle
        ok, s = m.ok(as_tester("mkdir -p ~/Documents && echo 'Dear Sam' > ~/Documents/letter.txt"))
        check("tester saves a letter in Documents", ok, s)
        ok, s = m.ok(as_tester(f"dconf write {FONT} \"'Sans 20'\" && dconf read {FONT}"))
        check("tester changes a desktop setting (the font)", ok and "Sans 20" in s, s)
        ok, s = m.ok(as_tester("sona speech-rate 70"), 180)
        check("tester sets the speech speed to 70", ok, s)
        # 70 percent in the chooser: 60 for Speech Dispatcher, and the same
        # speed is 55 for Linda's OpenEVV (installer/sona-start-installer.py).
        ok, s = m.ok("grep -A12 'openevv]]' /home/tester/.config/linda/nvda.ini | grep 'rate = 55'")
        check("Linda speaks at that speed", ok, s)
        say("sona add hello, for real (a real rebuild)")
        ok, s = m.ok("sona add hello > /tmp/add.log 2>&1; r=$?; tail -5 /tmp/add.log; (exit $r)", 5400)
        check("sona add hello works", ok, s)
        ok, s = m.ok(as_tester("command -v hello && hello"))
        check("hello runs for tester", ok and "Hello, world" in s, s)

        # ---------- 2. Keep my files ----------
        say("sona reset keep-files, for real (a real build, then a restart)")
        code, s = m.run("sona reset keep-files --confirmed > /tmp/reset.log 2>&1; tail -8 /tmp/reset.log", 5400)
        # It restarts by itself, which ends QEMU (-no-reboot).
        check("Keep my files builds and restarts the computer", m.gone(600), s)
        m.kill()
        m = Machine()
        check("after the restart, root logs in", m.login())
        ok, s = m.wait_for("journalctl -b -u sona-reset-finish -o cat | grep -q 'sona-reset: Done.'", 600)
        check("the reset was finished at the start", ok, s)
        ok, s = m.wait_for("loginctl list-sessions --no-legend | grep -q tester", 600)
        check("tester is logged in again", ok, s)
        ok, s = m.ok("grep -q 'Dear Sam' /home/tester/Documents/letter.txt")
        check("the letter is still there", ok, s)
        ok, s = m.ok(as_tester("command -v hello"))
        check("hello is gone from the running system", not ok, s)
        ok, s = m.ok(as_tester(f"dconf read {FONT}"))
        check("the desktop setting is back to Sona's", ok and "Sans 20" not in s, s)
        ok, s = m.ok("grep -A12 'openevv]]' /home/tester/.config/linda/nvda.ini | grep 'rate = 55'")
        if not check("Linda's speed is kept", ok, s):
            _, s = m.run("ls -la --time-style=full-iso /home/tester/.config/linda/; uptime -s; "
                         "sed -n '/^\\[speech\\]/,/^\\[[a-z]/p' /home/tester/.config/linda/nvda.ini; "
                         "journalctl -b -u sona-reset-finish -o cat")
            say(s)
        ok, s = m.ok("grep -q '\"DefaultRate\": \"\\?60' /home/tester/.config/sona/speechd.json "
                     "&& cat /home/tester/.config/sona/speechd.json")
        check("Speech Dispatcher's speed is kept", ok, s)

        # ---------- 3. Remove everything ----------
        say("sona reset everything, for real")
        code, s = m.run("sona reset everything --confirmed > /tmp/reset.log 2>&1; tail -8 /tmp/reset.log", 5400)
        check("Remove everything builds and restarts the computer", m.gone(600), s)
        m.kill()
        m = Machine()
        check("after the restart, root logs in", m.login())
        ok, s = m.ok("! id tester && test ! -e /home/tester")
        check("tester and /home/tester are gone", ok, s)
        ok, s = m.ok("! systemctl is-active display-manager.service")
        check("nobody is logged in, no login screen", ok, s)
        said(m, "Welcome to Sona.")
        said(m, "Speech rate 30 percent")
        m.keys(["ret"])
        said(m, "Speech speed")
        said(m, "What is your name?")
        m.type("Kim Lee\n")
        said(m, "I suggest kim")
        m.keys(["ret"])
        said(m, "Type a password for kim")
        m.type(KIM_PW + "\n")
        said(m, "Type the same password again")
        m.type(KIM_PW + "\n")
        said(m, "log you in by itself")
        m.type("y")
        # The machine is online (QEMU's network): no Wi-Fi question.
        said(m, "The name of this computer on the network", 120)
        m.keys(["ret"])
        said(m, "Ready.")
        # Break the build on purpose before it starts.
        m.ok("cp /etc/nixos/hardware-configuration.nix /root/hw.nix && "
             "echo 'this is { not nix' > /etc/nixos/hardware-configuration.nix")
        m.keys(["ret"])
        said(m, "Making the system didn't work", 1800)
        ok, s = m.ok("id kim && grep '^kim:' /etc/shadow | cut -d: -f2 | grep -q '^\\$'")
        check("after the failed build kim's account is there, with a password", ok, s)
        ok, s = m.ok("! systemctl is-active display-manager.service && test -e /var/lib/sona/first-start")
        check("and the setup stays (it starts again if the computer is restarted)", ok, s)
        uid = m.value("id -u kim")
        hashed = m.value("grep '^kim:' /etc/shadow | cut -d: -f2")
        m.ok("cp /root/hw.nix /etc/nixos/hardware-configuration.nix")
        say("Mended the build; Enter tries again, for real")
        m.keys(["ret"])
        said(m, "All done.", 5400)
        check("the setup restarts the computer", m.gone(300))
        m.kill()
        # ---------- 5. The new account ----------
        m = Machine()
        check("after the restart, root logs in", m.login())
        ok, s = m.ok("test ! -e /var/lib/sona/first-start && ! systemctl is-active sona-first-start")
        check("the setup is finished and doesn't run again", ok, s)
        ok, s = m.wait_for("loginctl list-sessions --no-legend | grep -q kim", 600)
        check("kim is logged in by itself (automatic login was chosen)", ok, s)
        ok, s = m.wait_for("systemctl show -p Result --value home-manager-kim.service | grep -qx success "
                           "&& systemctl is-active home-manager-kim.service", 600)
        check("Home Manager ran for kim", ok, s)
        uid2 = m.value("id -u kim")
        hashed2 = m.value("grep '^kim:' /etc/shadow | cut -d: -f2")
        check("kim's uid is kept by the new system", uid.strip() == uid2.strip() and uid.strip() != "",
              uid + " / " + uid2)
        check("kim's password is kept by the new system",
              hashed.strip() == hashed2.strip() and hashed.strip().startswith("$"))
        ok, s = m.ok("id kim | grep -q wheel && grep -q '\"kim\"' /etc/nixos/sona-users.json")
        check("kim is an administrator, kept in sona-users.json", ok, s)
        m.ok("chvt 3")
        time.sleep(5)
        m.type("kim\n")
        time.sleep(4)
        m.type(KIM_PW + "\n")
        ok, s = m.wait_for("loginctl list-sessions --no-legend | grep kim | grep -q tty3", 90)
        check("kim logs in on a text screen with the password", ok, s)
    finally:
        m.kill()
        print()
        say("Recordings: " + ", ".join(sorted(n for n in os.listdir(out) if n.endswith(".wav"))))
    if failures:
        say(f"RESULT: {len(failures)} FAILED: " + "; ".join(failures))
        return 1
    say("RESULT: every step passed")
    return 0


def quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def clean(text):
    return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", text).replace("\r", "")


if __name__ == "__main__":
    sys.exit(main())

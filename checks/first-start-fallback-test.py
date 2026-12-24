# checks/first-start-fallback-test.py: when the graphical first-start setup
# (sona-tools/sona-first-start-graphical) can't be used, the talking text
# setup takes over by itself, in a virtual machine nobody sees. After
# "sona reset everything", four starts of the computer:
#   1. Linda doesn't start (a stand-in that stops at once): after the speed
#      page the window tries twice, then hands over; the text setup talks,
#      keeps the speed chosen and doesn't ask it again.
#   2. The X server fails at once (a stand-in, put in place before the login
#      screen starts): the text setup talks within seconds.
#   3. The X server never answers: the text setup talks within about a
#      minute of the start (no window in 45 seconds).
#   4. The power goes while the account is being made (the build is a
#      stand-in that waits): at the next start the half-made account is gone,
#      the graphical setup comes again, and the speed isn't asked again.
# Each time the setup's own voice says that the text setup takes over, the
# login screen is stopped, and nothing of the setup account is left
# running. How long each took is printed. The sound of each start is
# recorded into this build's result (N-*.wav).
#
#   nix build -L .#sona-first-start-fallback-test

import array
import os
import shlex
import time
import wave

HEARD = 0.002
WINDOW = "journalctl -b -t sona-first-start-window -o cat"
TEXT = "journalctl -b -u sona-first-start -o cat"
ROOT_PART = "journalctl -b -u sona-first-start-graphical -o cat"
LINDA_LOG = "/var/lib/sona-setup/.local/state/linda/nvda.log"
PASSWORD = "pw-kim-1"


def capture(name):
    path = os.path.join(str(machine.out_dir), name)
    machine.send_monitor_command(f"wavcapture {path} nowhere 44100 16 2")
    return path


def stop(path):
    machine.send_monitor_command("stopcapture 0")
    machine.sleep(1)
    with wave.open(path, "rb") as w:
        frames = w.readframes(w.getnframes())
    samples = array.array("h", frames)
    if not samples:
        return 0.0
    loud = (sum(s * s for s in samples) / len(samples)) ** 0.5 / 32768
    print(f"{os.path.basename(path)}: {loud:.5f} ({len(samples) // 88200} seconds)")
    return loud


def window_said(words, timeout=120):
    machine.wait_until_succeeds(f"{WINDOW} | grep -qF {words!r}", timeout=timeout)


def linda_said(words, timeout=60):
    """Linda spoke these words (her log, with --debug-logging in this test)."""
    machine.wait_until_succeeds(f"grep 'Speaking' {LINDA_LOG} | grep -qF {words!r}",
                                timeout=timeout)


CONFIGURATION = r'''{ config, pkgs, ... }:

{
  imports = [ ./hardware-configuration.nix ];
  networking.hostName = "machine";

  # Define a user account. Don't forget to set a password with 'passwd'.
  users.users."olduser" = {
    isNormalUser = true;
    description = "Old User";
    extraGroups = [ "networkmanager" "wheel" "audio" "video" "brlapi" ];
    packages = with pkgs; [
    #  thunderbird
    ];
  };

  # Enable automatic login for the user.
  services.displayManager.autoLogin.enable = true;
  services.displayManager.autoLogin.user = "olduser";

  system.stateVersion = "26.11";
}
'''

WIFI = """[connection]
id=Home
type=wifi

[wifi]
ssid=Home

[wifi-security]
key-mgmt=wpa-psk
psk=not-a-real-one
"""

start_all()

with subtest("A computer with an account, files and a Wi-Fi network"):
    machine.wait_for_unit("multi-user.target", timeout=600)
    machine.succeed("useradd -m -G wheel,users -c 'Old User' olduser")
    machine.succeed("echo olduser:oldpw | chpasswd")
    machine.succeed("su - olduser -c 'mkdir -p Documents && echo secret > Documents/diary.txt'")
    machine.succeed("mkdir -p /etc/NetworkManager/system-connections")
    machine.succeed(f"cat > /etc/NetworkManager/system-connections/Home.nmconnection <<'EOF'\n{WIFI}EOF")
    machine.succeed("chmod 600 /etc/NetworkManager/system-connections/Home.nmconnection")
    machine.succeed("mkdir -p /etc/nixos")
    machine.succeed("sed 's/@@username@@/olduser/' /etc/sona-test/flake.nix > /etc/nixos/flake.nix")
    machine.succeed(f"cat > /etc/nixos/configuration.nix <<'EOF'\n{CONFIGURATION}EOF")
    machine.succeed("echo '{ ... }: { }' > /etc/nixos/hardware-configuration.nix")
    machine.succeed("echo '[\"hello\"]' > /etc/nixos/sona-apps.json")

with subtest("Stand-ins for building and setting the next start"):
    machine.succeed("""
      set -e
      sw=$(readlink -f /run/current-system/sw)
      mkdir -p /tmp/fakebin
      cp -a "$sw"/bin/. /tmp/fakebin/
      rm -f /tmp/fakebin/nixos-rebuild /tmp/fakebin/nix-env
      printf '#!/bin/sh\\n# STAND-IN\\necho "nixos-rebuild $*" >> /tmp/ran\\n[ "$1" = build ] && ln -sfn "$(readlink -f /run/current-system)" result\\nexit 0\\n' > /tmp/fakebin/nixos-rebuild
      printf '#!/bin/sh\\n# STAND-IN\\necho "nix-env $*" >> /tmp/ran\\n' > /tmp/fakebin/nix-env
      printf '#!/bin/sh\\n# STAND-IN\\necho "switch-to-configuration $*" >> /tmp/ran\\n' > /tmp/fake-stc
      chmod +x /tmp/fakebin/nixos-rebuild /tmp/fakebin/nix-env /tmp/fake-stc
      mount --bind /tmp/fakebin "$sw/bin"
      mount --bind /tmp/fake-stc "$(readlink -f /run/current-system)/bin/switch-to-configuration"
    """)
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nixos-rebuild")
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nix-env")
    machine.succeed("grep -q STAND-IN /run/current-system/bin/switch-to-configuration")

with subtest("sona reset everything"):
    out = machine.succeed("sona reset everything --confirmed --no-restart 2>&1")
    print(out)
    assert "first-start setup" in out, out
    print(machine.succeed("cat /etc/nixos/configuration.nix"))
    machine.fail("grep -v '^ *#' /etc/nixos/configuration.nix | grep -q 'users.users\\|autoLogin'")
    machine.succeed("grep -q 'users = \\[ \\];' /etc/nixos/flake.nix")
    machine.succeed("test ! -e /etc/nixos/sona-apps.json")
    machine.succeed("test -e /var/lib/sona/first-start")
    machine.succeed("grep -q olduser /var/lib/sona/reset-pending.json")
    machine.succeed("grep -q 'switch-to-configuration boot' /tmp/ran")



def took_over(why, timeout):
    words = shlex.quote(f"the text setup takes over: {why}")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF {words}", timeout=timeout)


def text_talks(timeout=90):
    machine.wait_until_succeeds(f"{TEXT} | grep -qF 'Said: Welcome to Sona.'", timeout=timeout)


def handed_over():
    machine.succeed(f"{ROOT_PART} | grep -qF \"Said: The graphical setup didn't start.\"")
    machine.fail("systemctl is-active display-manager.service")
    machine.wait_until_fails("loginctl list-sessions --no-legend | grep -q 'sona-setup seat0'",
                             timeout=30)
    machine.succeed("test -e /run/sona-first-start/text")


def next_start(hook=None):
    """Ready for the next start: the graphical setup again (it went to text
    before), and what the login screen's X server is to be."""
    machine.succeed("rm -f /var/lib/sona/first-start-text /var/lib/sona-test/x-hook")
    if hook:
        machine.succeed("mkdir -p /var/lib/sona-test")
        machine.succeed(f"cat > /var/lib/sona-test/x-hook <<'EOF'\n{hook}EOF")
        machine.succeed("chmod +x /var/lib/sona-test/x-hook")


def x_standin(body):
    """A hook that puts a stand-in over the login screen's X server, before
    the login screen starts (the machine's display-manager runs it)."""
    return ("#!/bin/sh\n"
            "x=$(sed -n 's/^xserver-command *= *//p' /etc/lightdm/lightdm.conf | head -n 1)\n"
            "mountpoint -q \"$x\" && exit 0\n"
            f"printf '#!/bin/sh\\n{body}\\n' > /run/fake-x\n"
            "chmod +x /run/fake-x\n"
            "mount --bind /run/fake-x \"$x\"\n")


with subtest("1. Linda doesn't start: the text setup takes over and keeps the speed"):
    machine.shutdown()
    machine.start()
    heard = capture("1-no-linda.wav")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'the window asks: ready'", timeout=600)
    window_said("Said: Speech rate 10 percent")
    machine.succeed("printf '#!/bin/sh\\nexit 1\\n' > /run/no-linda && chmod +x /run/no-linda && "
                    "mount --bind /run/no-linda \"$(readlink -f /run/current-system/sw/bin/linda)\"")
    machine.send_key("right")
    window_said("Said: Speech rate 20 percent", timeout=30)
    machine.send_key("ret")
    window_said("Said: Speech speed 20 percent.", timeout=30)
    began = time.time()
    took_over("the screen reader didn't start", 120)
    text_talks()
    print(f"RESULT: no screen reader: the text setup talked {time.time() - began:.0f} seconds "
          "after the speed was chosen")
    handed_over()
    machine.wait_until_succeeds(f"{TEXT} | grep -qF 'The speech speed you chose is kept.'", timeout=60)
    machine.wait_until_succeeds(f"{TEXT} | grep -qF 'What is your name?'", timeout=60)
    machine.fail(f"{TEXT} | grep -qF 'Speech rate 10 percent'")
    assert stop(heard) > HEARD, "Nothing was heard."
    next_start(x_standin("exit 1"))
    machine.crash()

with subtest("2. The X server fails at once: the text setup within seconds"):
    machine.start()
    heard = capture("2-x-fails.wav")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'Said: Starting the setup, one moment.'",
                                timeout=600)
    began = time.time()
    took_over("", 120)
    text_talks()
    print(f"RESULT: X fails: the text setup talked {time.time() - began:.0f} seconds after "
          "the setup started")
    print(machine.succeed(f"{ROOT_PART} | grep 'the text setup takes over'"))
    print(machine.succeed("systemctl show display-manager -p NRestarts -p ActiveState"))
    assert time.time() - began < 60, "The text setup took too long."
    handed_over()
    assert stop(heard) > HEARD, "Nothing was heard."
    next_start(x_standin("exec sleep 100000"))
    machine.crash()

with subtest("3. The X server never answers: the text setup within about a minute"):
    machine.start()
    heard = capture("3-x-hangs.wav")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'Said: Starting the setup, one moment.'",
                                timeout=600)
    began = time.time()
    took_over("no window in 45 seconds", 180)
    text_talks()
    print(f"RESULT: X hangs: the text setup talked {time.time() - began:.0f} seconds after "
          "the setup started")
    assert time.time() - began < 90, "The text setup took too long."
    handed_over()
    assert stop(heard) > HEARD, "Nothing was heard."
    next_start()
    machine.succeed("mkdir -p /var/lib/sona-test && touch /var/lib/sona-test/slow-build")
    machine.crash()

with subtest("4. The power goes while the account is made"):
    machine.start()
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'the window asks: ready'", timeout=600)
    # The speed chosen in the first start is kept: straight to the name.
    linda_said("Your name", timeout=180)
    machine.fail(f"{WINDOW} | grep -qF 'Speech rate 10 percent'")
    machine.sleep(2)
    machine.send_chars("Kim Lee\n")
    linda_said("Account name")
    machine.sleep(2)
    machine.send_key("ret")
    linda_said("Password")
    machine.sleep(2)
    machine.send_chars(PASSWORD + "\n")
    linda_said("Password again")
    machine.sleep(2)
    machine.send_chars(PASSWORD + "\n")
    linda_said("Yes, log me in by itself")
    machine.sleep(2)
    machine.send_key("ret")
    machine.wait_until_succeeds(
        f"{WINDOW} | grep -qF 'Press Look again, or Next to skip it.' || "
        f"grep 'Speaking' {LINDA_LOG} | grep -qF 'Computer name'", timeout=120)
    if machine.execute(f"grep 'Speaking' {LINDA_LOG} | grep -qF 'Computer name'")[0] != 0:
        machine.sleep(3)
        machine.send_key("ret")
    linda_said("Computer name")
    machine.sleep(2)
    machine.send_key("ret")
    linda_said("Make my account")
    machine.sleep(2)
    machine.send_key("ret")
    machine.wait_until_succeeds("test -e /run/sona-test-building", timeout=120)
    machine.succeed("id kim")
    machine.crash()
    machine.start()
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'cut short while making kim'", timeout=600)
    machine.fail("id kim")
    machine.fail("test -e /home/kim")
    machine.fail("grep -q kim /etc/nixos/sona-users.json")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'the window asks: ready'", timeout=300)
    linda_said("Your name", timeout=180)
    machine.fail(f"{WINDOW} | grep -qF 'Speech rate 10 percent'")
    machine.fail(f"journalctl -b -1 | grep -qF {PASSWORD!r}")

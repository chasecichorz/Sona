# checks/reset-everything-test.py: Reset this computer, Remove everything
# (sona reset everything, reset.nix, sona-tools/sona-reset), and the
# talking first-start setup after it (sona-tools/sona-first-start), in a
# virtual machine nobody sees.
#
#   nix build -L .#sona-reset-everything-test
#
# The machine has an account, "olduser", with a password, files and a saved
# Wi-Fi network (a NetworkManager file: the machine has no Wi-Fi card), and
# /etc/nixos as the installer wrote it for that account. Then:
#   - "sona reset everything" takes the account and its automatic login out
#     of the setup and asks for the first-start setup;
#   - after the restart the account and its home folder are gone, the Wi-Fi
#     network is kept (Keep Wi-Fi networks is on), and nobody is logged in:
#     the talking text setup is on the first text screen instead (made to
#     come instead of the graphical one, as on a computer where the graphics
#     didn't come up before), and talks
#     (what the sound card plays is recorded into this build's result,
#     1-first-start.wav, and its words are in the log as "Said:" lines);
#   - typed at on the machine's own keyboard (speed, name, account name,
#     password twice, no automatic login, no Wi-Fi, computer name), it
#     makes the account "kim", an administrator, with that password, and
#     writes it into Sona Manager's files with the speech speed;
#   - the machine is switched off at the end (instead of restarted, so the
#     test can start it again), and at the next start the setup doesn't run
#     again, and kim logs in with the password on a text screen.
# Nothing is really built: nixos-rebuild, nix-env and switch-to-configuration
# are stand-ins inside the machine, and the setup is told so
# (SONA_FIRST_START_BUILD=stand-in). The machine's own setup has no account,
# so it is the same before and after.

import array
import os
import wave

HEARD = 0.002
SAID = "journalctl -b -u sona-first-start -o cat"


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


def said(words, timeout=120):
    machine.wait_until_succeeds(f"{SAID} | grep -F 'Said: ' | grep -qF '{words}'",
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
    # This test is the talking text setup's: as if the graphical setup had
    # not come up here before (sona-first-start-graphical, which has a test
    # of its own, sona-first-start-graphical-test).
    machine.succeed("touch /var/lib/sona/first-start-text")

with subtest("After the restart: everything removed, the first-start setup talks"):
    machine.shutdown()
    machine.start()
    first = capture("1-first-start.wav")
    machine.wait_until_succeeds("journalctl -b -u sona-reset-finish -o cat | grep -q 'sona-reset: Done.'", timeout=600)
    print(machine.succeed("journalctl -b -u sona-reset-finish -o cat"))
    machine.fail("id olduser")
    machine.succeed("test ! -e /home/olduser")
    machine.succeed("test -e /etc/NetworkManager/system-connections/Home.nmconnection")
    machine.wait_for_unit("sona-first-start.service", timeout=300)
    said("Welcome to Sona.", timeout=180)
    # Nobody is logged in, and the login screen doesn't come.
    machine.fail("systemctl is-active display-manager.service")
    said("Speech rate 20 percent", timeout=180)
    machine.send_key("ret")
    said("Speech speed", timeout=60)
    print(machine.succeed(SAID))
    assert stop(first) > HEARD, "The first-start setup said nothing that reached the sound card."

with subtest("Driving the setup by keyboard makes a new account"):
    said("What is your name?", timeout=60)
    machine.send_chars("Kim Lee\n")
    said("I suggest kim", timeout=60)
    machine.send_key("ret")
    said("Type a password for kim", timeout=60)
    machine.send_chars("pw-kim-1\n")
    said("Type the same password again", timeout=60)
    machine.send_chars("pw-kim-1\n")
    said("Should this computer log you in by itself", timeout=60)
    machine.send_chars("n")
    # No Wi-Fi card in the machine: without internet, say no to looking
    # again. (A test machine can have the internet, too: then it says so
    # and goes on.)
    machine.wait_until_succeeds(f"{SAID} | grep -F 'Said: ' | grep -qF -e 'Look for networks "
                                "again?' -e 'This computer is online.'", timeout=120)
    if "Look for networks again?" in machine.succeed(SAID):
        machine.send_chars("n")
    said("The name of this computer on the network", timeout=60)
    machine.send_key("ret")
    said("Ready.", timeout=60)
    machine.send_key("ret")
    # It says "All done" and switches the machine off (said afterwards).
    machine.wait_for_shutdown()

with subtest("At the next start: the setup is done, and kim logs in"):
    machine.start()
    machine.wait_for_unit("multi-user.target", timeout=600)
    print(machine.succeed("journalctl -b -1 -u sona-first-start -o cat | grep 'Said: '"))
    machine.succeed("journalctl -b -1 -u sona-first-start -o cat | grep -q 'Said: All done.'")
    machine.succeed("test ! -e /var/lib/sona/first-start")
    machine.succeed("test ! -e /var/lib/sona/first-start-text")
    machine.succeed("journalctl -b -1 -u sona-first-start-graphical -o cat | grep -q 'the text setup takes over'")
    machine.fail("systemctl is-active sona-first-start.service")
    machine.succeed("id kim | grep -q wheel")
    machine.succeed("grep -q '\"kim\"' /etc/nixos/sona-users.json")
    machine.succeed("grep -q '\"admin\": true' /etc/nixos/sona-users.json")
    settings = machine.succeed("cat /etc/nixos/sona-settings.json")
    assert '"kim"' in settings and "false" in settings, settings
    machine.succeed("grep -q '\"percent\": 20\\|\"percent\": 10' /etc/nixos/sona-speech-rate.json")
    # The second text screen (the login screen's desktop has the first
    # place now).
    # The login screen, starting just now, can take the first screen back
    # after the switch to the second one, and the keys with it (seen
    # December 24, 2026): switched again, and typed again, if so.
    for attempt in range(4):
        machine.succeed("chvt 2")
        machine.wait_until_tty_matches("2", "login: ", timeout=120)
        machine.send_chars("kim\n")
        try:
            machine.wait_until_tty_matches("2", "Password: ", timeout=20)
            break
        except Exception:
            print(f"No password question after typing kim ({attempt + 1}); again.")
    else:
        raise AssertionError("The text screen's login never asked for the password.")
    machine.send_chars("pw-kim-1\n")
    machine.wait_until_succeeds("loginctl list-sessions --no-legend | grep -q kim", timeout=60)

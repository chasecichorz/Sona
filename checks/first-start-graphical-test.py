# checks/first-start-graphical-test.py: the first-start setup in a window
# that Linda reads (sona-tools/sona-first-start-graphical, reset.nix), after
# Reset this computer, Remove everything, in a virtual machine nobody sees.
#
#   nix build -L .#sona-first-start-graphical-test
#
# The machine has an account, "olduser", and /etc/nixos as the installer
# wrote it, as in checks/reset-everything-test.py. Then:
#   - "sona reset everything", and a restart;
#   - the setup's root part writes the automatic login of the setup account
#     (sona-setup, number 29999) into /run, and the login screen logs it in,
#     into the setup's own session;
#   - the speed page speaks by itself, and is answered on the machine's own
#     keyboard (Right arrow, Enter); then Linda starts at that speed and
#     reads every page: the name (and F1), the account name, the password
#     twice ("star"), logging in by itself (No), the Wi-Fi page (no Wi-Fi
#     card here, so it is skipped with Enter), the computer's name, Ready;
#     Enter makes the account, and the machine switches off at the end;
#   - what the sound card plays from the restart on is recorded into this
#     build's result (1-graphical-setup.wav), and what Linda said is in her
#     log (2-linda.log), to turn into text with whisper afterwards
#     (tools/hear-recording.sh);
#   - at the next start: no setup, kim is an administrator with that
#     password and the speed chosen, the login screen starts (it asks for
#     the password), kim logs in on a text screen, the setup account's home
#     is empty, and the password typed is in no log and no file.
# Nothing is really built (stand-ins inside the machine, as in the text
# setup's test).

import array
import os
import wave

HEARD = 0.002
WINDOW = "journalctl -b -t sona-first-start-window -o cat"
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

with subtest("After the restart: the setup account is logged in by itself"):
    machine.shutdown()
    machine.start()
    heard = capture("1-graphical-setup.wav")
    machine.wait_until_succeeds("journalctl -b -u sona-reset-finish -o cat | grep -q 'sona-reset: Done.'", timeout=600)
    machine.fail("id olduser")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'Said: Starting the setup, one moment.'",
                                timeout=300)
    machine.wait_until_succeeds("loginctl list-sessions --no-legend | grep -q 'sona-setup seat0'",
                                timeout=120)
    print(machine.succeed("loginctl list-sessions --no-legend"))
    machine.succeed("test $(id -u sona-setup) = 29999")
    machine.succeed("grep -q 'autologin-user=sona-setup' /etc/lightdm/lightdm.conf.d/90-sona-first-start.conf")
    machine.fail("systemctl is-active sona-first-start.service")
    machine.wait_until_succeeds(f"{ROOT_PART} | grep -qF 'the window asks: ready'", timeout=120)

with subtest("The speed page speaks by itself, before Linda"):
    window_said("Said: Welcome to Sona.")
    window_said("Said: Speech rate 10 percent")
    machine.send_key("right")
    window_said("Said: Speech rate 20 percent", timeout=30)
    machine.send_key("ret")
    window_said("Said: Speech speed 20 percent.", timeout=30)

with subtest("Linda starts at that speed and reads every page"):
    machine.wait_until_succeeds("grep -q 'openevv]]' /var/lib/sona-setup/.config/linda/nvda.ini",
                                timeout=60)
    voice = machine.succeed("cat /var/lib/sona-setup/.config/linda/nvda.ini").replace("\r", "")
    voice = voice.split("[[openevv]]")[1].split("[presentation]")[0]
    # As fast as the sample was: for Linda's OpenEVV that is 6 percent, with
    # her rate boost off (checks/installer-speech-rate-test.py).
    assert "\trate = 6\n" in voice and "\trateBoost = False\n" in voice, voice
    linda_said("Your name", timeout=180)
    machine.sleep(3)
    machine.send_key("f1")
    linda_said("What is your name?")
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
    machine.send_chars("n")
    linda_said("No, ask for my password")
    machine.sleep(2)
    machine.send_key("ret")
    # No internet here: the Wi-Fi page, with no Wi-Fi card, skipped with
    # Enter (Next). (If the check for the internet is still going, the
    # computer's name may come first.) Asked of the reader's log: the
    # window's own log keeps only the first 120 letters of a sentence, so
    # the end of this one never stands in it.
    machine.wait_until_succeeds(
        f"grep 'Speaking' {LINDA_LOG} | grep -qF -e 'Press Look again, or Next to skip it.' "
        "-e 'Computer name'", timeout=120)
    if machine.execute(f"grep 'Speaking' {LINDA_LOG} | grep -qF 'Computer name'")[0] != 0:
        machine.sleep(3)
        machine.send_key("ret")
    linda_said("Computer name")
    machine.sleep(2)
    machine.send_key("ret")
    linda_said("Make my account")
    window_said("announced: Ready. Your name: Kim Lee. Your account: kim, an administrator.")
    linda_said("Ready. Your name: Kim Lee")
    machine.sleep(2)
    machine.copy_from_machine(LINDA_LOG)
    machine.send_key("ret")
    linda_said("Making your account", timeout=60)
    linda_said("All done. The computer restarts now", timeout=120)
    machine.sleep(5)
    # Quickly: a few seconds later the window ends the setup through the
    # root part, which empties the setup account's home and switches the
    # machine off (instead of restarting, so the test can start it again).
    machine.succeed(f"cp {LINDA_LOG} /tmp/2-linda.log")
    machine.copy_from_machine("/tmp/2-linda.log")
    # The recording ends here: QEMU's monitor goes with the machine.
    assert stop(heard) > HEARD, "Nothing the setup said reached the sound card."
    machine.wait_for_shutdown()
    with open(os.path.join(str(machine.out_dir), "2-linda.log"), errors="replace") as f:
        said = [line.split("Speaking ", 1)[1][:200] for line in f if "Speaking " in line]
    print("Linda said:\n" + "\n".join(said))
    assert not any(PASSWORD in line for line in said), "Linda said the password."

with subtest("At the next start: the setup is done, and kim logs in"):
    machine.start()
    machine.wait_for_unit("multi-user.target", timeout=600)
    print(machine.succeed("journalctl -b -1 -u sona-first-start-graphical -o cat"))
    print(machine.succeed("journalctl -b -1 -t sona-first-start-window -o cat | grep -E 'announced:|Said:' | cut -c1-200"))
    machine.succeed("test ! -e /var/lib/sona/first-start")
    machine.succeed("test ! -e /var/lib/sona/first-start-rate.json")
    machine.fail("systemctl is-active sona-first-start-graphical.service")
    machine.succeed("id kim | grep -q wheel")
    machine.succeed("grep -q '\"kim\"' /etc/nixos/sona-users.json")
    settings = machine.succeed("cat /etc/nixos/sona-settings.json")
    assert '"kim"' in settings and "false" in settings, settings
    machine.succeed("grep -q '\"percent\": 20' /etc/nixos/sona-speech-rate.json")
    # The setup account's home is empty, and nothing of it runs.
    machine.succeed("test -z \"$(ls -A /var/lib/sona-setup)\"")
    machine.fail("pgrep -u sona-setup")
    # The login screen starts (kim chose to be asked for the password),
    # with the automatic login's link leading nowhere now.
    machine.wait_for_unit("display-manager.service", timeout=120)
    machine.fail("loginctl list-sessions --no-legend | grep -q sona-setup")
    # The password is in no log and no file (only its hash, in /etc/shadow).
    machine.fail(f"journalctl -b -1 | grep -qF {PASSWORD!r}")
    machine.fail(f"journalctl -b 0 | grep -qF {PASSWORD!r}")
    machine.fail(f"grep -rIqsF {PASSWORD!r} /var/lib /var/log /run /tmp /root /home")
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
    machine.send_chars(PASSWORD + "\n")
    machine.wait_until_succeeds("loginctl list-sessions --no-legend | grep -q kim", timeout=60)

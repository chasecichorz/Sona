# checks/login-test.py: Sona's talking login screen (login-screen.nix,
# sona-tools/sona-login), in a virtual machine nobody sees. The computer
# has automatic login turned off the way Sona Manager turned it off before
# December 2026 (sona.consoleLogin), so this also shows that those people
# get the talking login screen now, not the text console.
#
#   - The login screen comes up and says "Sona login" and asks for the
#     password, out loud.
#   - A wrong password is said to be wrong.
#   - The right one logs in, the keyring is opened with it, and the
#     screen reader talks on the desktop.
#   - Logging out ends at the login screen, which talks again.
#   - A voice that is slow to start (as on a slower computer) still says
#     the login screen's first words. Until December 24, 2026 the login
#     screen waited 10 seconds for it, then spoke by itself, unheard, and
#     stayed silent (issue 496).
#   - Someone at a text console (Control+Alt+F2) is left there when the
#     login screen starts, their typing stays there, and the login screen
#     talks when they come back to it (Control+Alt+F1), and again each
#     time its screen is in front again. The same when they went there
#     while the computer was starting (the last step restarts it).
#   - Someone else logs in and is heard (the sound card is handed over
#     from the login screen's voice), and after they log out nothing of
#     theirs keeps the sound card, and the login screen is heard again.
#
# Everything the machine's sound card plays is recorded, one file for each
# step, into this build's result (1-login-screen.wav and so on), so it can
# be listened to or turned into text afterwards:
#     nix build -L .#sona-login-test --print-out-paths
#
# Run it with:   nix build -L .#sona-login-test

import array
import os
import wave

# A recording with speech in it measures far above this; silence is zero.
HEARD = 0.002
VOICE_LOG = "journalctl -b -u sona-login-voice --no-pager -o cat"


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def capture(name):
    """Record the sound card into the result, from now until stop()."""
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
    machine.wait_until_succeeds(f"{VOICE_LOG} | grep -qF 'Said: {words}'", timeout=timeout)


start_all()
first = capture("1-login-screen.wav")

with subtest("The login screen comes up and talks, instead of the text console"):
    machine.wait_for_unit("display-manager.service", timeout=300)
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=180)
    machine.wait_for_unit("sona-login-voice.service", timeout=120)
    machine.succeed("test \"$(cat /etc/sona/login)\" = talking")
    said("Sona login. Password for Sona.")
    machine.sleep(10)
    print(machine.succeed(VOICE_LOG))
    print("The login screen is on virtual terminal", machine.succeed("fgconsole").strip())
    assert stop(first) > HEARD, "The login screen said nothing that reached the sound card."
    machine.screenshot("login-screen")

with subtest("A wrong password is said to be wrong"):
    wrong = capture("2-wrong-password.wav")
    machine.send_chars("not-it\n")
    said("Wrong password, try again.", timeout=60)
    machine.sleep(6)
    assert stop(wrong) > HEARD, "Nothing was heard after a wrong password."
    machine.fail("pgrep -u sona -f 'bin/[.]?sona-session'")

with subtest("The right password logs in, and the screen reader talks"):
    desktop = capture("3-desktop.wav")
    machine.send_chars("sona\n")
    try:
        machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=120)
    finally:
        print(machine.execute("cat /var/log/lightdm/*greeter*.log /var/log/lightdm/lightdm.log")[1])
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?marco'", timeout=120)
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    machine.sleep(20)
    # A window opens: the screen reader must say its name.
    machine.execute(person("sona gui") + " >/dev/null 2>&1 &")
    machine.sleep(15)
    assert stop(desktop) > HEARD, "Nothing was heard after logging in."
    machine.screenshot("desktop")

with subtest("The keyring was opened with the login password"):
    # Made with the password typed at the login screen, and open, with no
    # question about it (sona-keyring's offer to take the password away
    # is only for automatic login).
    keyring = "/home/sona/.local/share/keyrings/login.keyring"
    machine.wait_until_succeeds(f"test -e {keyring}", timeout=60)
    machine.succeed(f"head -c 12 {keyring} | grep -q GnomeKeyring")
    locked = machine.succeed(person(
        "gdbus call --session --dest org.freedesktop.secrets "
        "--object-path /org/freedesktop/secrets/collection/login "
        "--method org.freedesktop.DBus.Properties.Get "
        "org.freedesktop.Secret.Collection Locked"))
    assert "false" in locked, "The keyring is locked after logging in: " + locked
    machine.fail("pgrep -u sona -f gcr-prompter")
    machine.fail("pgrep -u sona -f 'sona-keyring'")

with subtest("Logging out ends at the login screen, which talks again"):
    before = int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: Sona login' || true").strip())
    again = capture("4-after-log-out.wav")
    machine.succeed(person("sona-session logout"))
    machine.wait_until_fails("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=60)
    machine.wait_until_succeeds(
        f"[ $({VOICE_LOG} | grep -c 'Said: Sona login') -gt {before} ]", timeout=120)
    machine.sleep(8)
    assert stop(again) > HEARD, "The login screen said nothing after logging out."
    machine.succeed("systemctl is-active display-manager.service")

with subtest("A voice that is slow to start still says the first words"):
    # As at the start of a slower computer: the person's sound server
    # runs, the login screen is up, and its voice is there 25 seconds
    # later.
    machine.succeed("mkdir -p /run/systemd/system/sona-login-voice.service.d && "
                    "printf '[Service]\\nExecStartPre=/run/current-system/sw/bin/sleep 25\\n' "
                    "> /run/systemd/system/sona-login-voice.service.d/late.conf && "
                    "systemctl daemon-reload")
    machine.succeed("systemctl stop display-manager.service sona-login-voice.service")
    before = int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: Sona login' || true").strip())
    late = capture("4b-voice-late.wav")
    machine.succeed("systemctl start display-manager.service")
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=120)
    try:
        machine.wait_until_succeeds(
            f"[ $({VOICE_LOG} | grep -c 'Said: Sona login') -gt {before} ]", timeout=120)
    finally:
        print(machine.execute("cat /var/log/lightdm/seat0-greeter.log")[1])
    machine.sleep(8)
    assert stop(late) > HEARD, "The login screen said nothing when its voice came late."
    machine.fail("pgrep -u lightdm -f speech-dispatcher")
    machine.succeed("rm /run/systemd/system/sona-login-voice.service.d/late.conf && "
                    "systemctl daemon-reload")

with subtest("Someone at a text console stays there, and the login screen talks when they come back"):
    # Until December 24, 2026 the login screen, as it started, took the
    # screen away from someone at a text console (Control+Alt+F2), and what
    # they typed there went into the login screen.
    def said_count():
        return int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: ' || true").strip())

    def front():
        return machine.succeed("fgconsole").strip()

    def opened():
        return int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: Sona login' || true").strip())

    machine.succeed("systemctl stop display-manager.service")
    machine.send_key("ctrl-alt-f2")
    machine.wait_until_succeeds("[ $(fgconsole) = 2 ]", timeout=30)
    machine.wait_until_tty_matches("2", "login:", timeout=60)
    before = said_count()
    first = opened()
    machine.succeed("systemctl start --no-block display-manager.service")
    machine.sleep(10)
    assert front() == "2", f"The login screen took the screen: {front()} is in front."
    machine.fail("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'")
    machine.send_chars("stayshere")
    machine.wait_until_tty_matches("2", "login: *stayshere", timeout=10)
    assert said_count() == before, "The login screen talked while someone was at a text console."
    print(machine.succeed("journalctl -b -t sona-login --no-pager -o cat | tail -n 2"))
    # Back to the first screen: the login screen starts there, and talks.
    back = capture("4c-back-from-console.wav")
    machine.send_key("ctrl-alt-f1")
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=120)
    machine.wait_until_succeeds(
        f"[ $({VOICE_LOG} | grep -c 'Said: Sona login') -gt {first} ]", timeout=120)
    machine.sleep(8)
    assert front() == "1"
    assert stop(back) > HEARD, "The login screen said nothing when they came back to it."
    # Away again while it runs, just after a wrong password: the answer is
    # not said there, and when its screen is in front again it is said,
    # with where it is.
    def wrong_count():
        return int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: .*Wrong password' || true").strip())

    wrong = wrong_count()
    machine.send_chars("not-it\n")
    machine.send_key("ctrl-alt-f2")
    machine.wait_until_succeeds("[ $(fgconsole) = 2 ]", timeout=30)
    machine.sleep(8)
    assert wrong_count() == wrong, "The login screen talked while another screen was in front."
    again = capture("4d-in-front-again.wav")
    machine.send_key("ctrl-alt-f1")
    machine.wait_until_succeeds(
        f"{VOICE_LOG} | grep -q 'Said: Sona login. Wrong password, try again.'", timeout=30)
    machine.sleep(6)
    assert stop(again) > HEARD, "The login screen said nothing when its screen was in front again."


def as_jon(command):
    return ("su - jon -c " + "'" + "export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$(id -u) "
            "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; "
            + command.replace("'", "'\\''") + "'")


with subtest("Someone else logs in, and they are heard"):
    # The login screen speaks through the first person's sound server,
    # which runs from the start of the computer. Before December 16, 2026
    # it kept the sound card, so a second person's sound went to a dummy
    # output and their screen reader was never heard.
    machine.succeed("useradd -m -c 'Jon Test' -G audio,video jon && echo jon:jon | chpasswd")
    machine.succeed("systemctl restart display-manager.service")
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=120)
    said("Sona login. Who is logging in?")
    machine.sleep(3)
    for _ in range(3):
        if machine.execute(f"{VOICE_LOG} | tail -n 3 | grep -q 'Said: .*Jon Test,'")[0] == 0:
            break
        machine.send_key("down")
        machine.sleep(2)
    machine.send_key("ret")
    said("Password for Jon Test.", timeout=60)
    machine.sleep(4)
    machine.send_chars("jon\n")
    machine.wait_until_succeeds("pgrep -u jon -f 'bin/[.]?sona-session'", timeout=120)
    print(machine.succeed("journalctl -b --no-pager -o cat | grep 'sona-login: ' || true"))
    machine.wait_until_succeeds(as_jon("pactl list short sinks | grep -q alsa_output"), timeout=90)
    sink = machine.succeed(as_jon("pactl get-default-sink")).strip()
    print("Jon's sound goes to", sink)
    assert sink != "auto_null", "Jon's sound went to the dummy output."
    jon = capture("6-second-person.wav")
    machine.succeed(as_jon("spd-say -w 'This is Jon, heard on the sound card.'"), timeout=60)
    machine.sleep(2)
    assert stop(jon) > HEARD, "Nothing Jon played reached the sound card."
    machine.fail("systemctl is-active sona-login-voice.service")

with subtest("After they log out, the login screen talks again"):
    before = int(machine.succeed(f"{VOICE_LOG} | grep -c 'Said: Sona login' || true").strip())
    machine.succeed(as_jon("sona-session logout"))
    machine.wait_until_fails("pgrep -u jon -f 'bin/[.]?sona-session'", timeout=60)
    # Nothing of theirs is left to keep their sound server, and with it
    # the sound card. Until December 24, 2026 sona-sound watch's "pactl
    # subscribe" stayed behind and kept it, and the login screen was
    # silent after them.
    try:
        machine.wait_until_fails("pgrep -u jon -x 'pipewire|wireplumber|pipewire-pulse'",
                                 timeout=60)
    finally:
        print(machine.execute("ps -u jon -o pid,ppid,args | cut -c1-150")[1])
    machine.wait_until_succeeds("systemctl is-active sona-login-voice.service", timeout=90)
    machine.wait_until_succeeds(
        f"[ $({VOICE_LOG} | grep -c 'Said: Sona login') -gt {before} ]", timeout=120)
    # Recorded from now, so that nothing left of Jon's own speech counts:
    # Alt+W has the login screen say where it is.
    back = capture("7-after-second-person.wav")
    machine.sleep(2)
    machine.send_key("alt-w")
    machine.sleep(8)
    assert stop(back) > HEARD, "The login screen said nothing after the second person logged out."

with subtest("Without its helper, the login screen still talks, by itself"):
    # On a computer where nobody was ever logged in automatically there is
    # no helper (sona-login-voice), and nobody's sound server runs before
    # logging in: the login screen then starts Speech Dispatcher in its own
    # account, with that account's own sound server.
    # The helper is kept from starting until the machine starts again. Its
    # door (/run/sona-login/voice) stays behind, with nobody answering it.
    machine.succeed("mkdir -p /run/systemd/system/sona-login-voice.service.d && "
                    "printf '[Service]\\nExecCondition=/run/current-system/sw/bin/false\\n' "
                    "> /run/systemd/system/sona-login-voice.service.d/off.conf && "
                    "systemctl daemon-reload")
    machine.succeed("systemctl stop sona-login-voice.service")
    machine.succeed("systemctl stop display-manager.service")
    machine.succeed("loginctl disable-linger sona && systemctl stop user@1000.service")
    alone = capture("5-without-helper.wav")
    machine.succeed("systemctl start display-manager.service")
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=120)
    try:
        machine.wait_until_succeeds("pgrep -u lightdm -f speech-dispatcher", timeout=60)
        machine.sleep(12)
    finally:
        print(machine.execute("cat /var/log/lightdm/seat0-greeter.log")[1])
    assert stop(alone) > HEARD, "Without its helper, the login screen said nothing."
    machine.fail("systemctl is-active sona-login-voice.service")

with subtest("At the start of the computer, someone who goes to a text console stays there"):
    # As helper 13's reset tests found: Control+Alt+F2 pressed while the
    # computer starts, and typing there, before the login screen is up.
    import time
    machine.succeed("rm -rf /run/systemd/system/sona-login-voice.service.d && "
                    "loginctl enable-linger sona")
    machine.shutdown()
    machine.start()
    # Pressed again and again from the start of the boot, as a person might.
    for _ in range(40):
        machine.send_key("ctrl-alt-f2")
        time.sleep(0.5)
    machine.wait_for_unit("display-manager.service", timeout=300)
    machine.sleep(10)
    assert machine.succeed("fgconsole").strip() == "2", "The login screen took the screen at the start."
    machine.fail("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'")
    machine.wait_until_tty_matches("2", "login:", timeout=60)
    machine.send_chars("early")
    machine.wait_until_tty_matches("2", "login: *early", timeout=10)
    print(machine.succeed("journalctl -b -t sona-login --no-pager -o cat"))
    boot = capture("8-after-start.wav")
    machine.send_key("ctrl-alt-f1")
    machine.wait_until_succeeds("pgrep -u lightdm -f 'sona-login(-wrapped)? greeter'", timeout=120)
    said("Sona login.", timeout=120)
    machine.sleep(8)
    assert machine.succeed("fgconsole").strip() == "1"
    assert stop(boot) > HEARD, "The login screen said nothing when they came back to it after the start."

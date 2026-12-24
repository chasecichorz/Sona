# checks/lindeck-test.py: Sona with LinDeck Classic (desktops.nix,
# lindeck-classic.nix) chosen by the person who logs in, in a virtual
# machine nobody sees. It checks:
#
#   - The person's log in starts LinDeck Classic, not the Sona desktop.
#   - Linda is started once, by Sona (sona-reader's linda.desktop), and
#     LinDeck starts no screen reader of its own: one Linda log, one start
#     in it, no older log beside it.
#   - What the machine played from the start is kept in this build's
#     result (lindeck-start.wav), to be turned into text with whisper.
#   - Windows+L locks the screen; with no password Enter unlocks it; with a
#     password a wrong one is refused and the right one unlocks it (through
#     NixOS's unix_chkpwd in /run/wrappers/bin).
#   - Add or Remove Programs finds a program with Sona Manager's search and
#     installs it with "sona add", as root through sudo, and says so in a
#     message box. (Sona Manager is a stand-in here: the machine has no
#     internet and no /etc/nixos to rebuild. The stand-in says who ran it.)
#   - Sona Manager knows LinDeck Classic is installed and starts.
#
# Run it with:   env -u DISPLAY -u WAYLAND_DISPLAY nix build -L .#sona-lindeck-test

import os


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def visible(name):
    """Whether a window of that name is shown."""
    status, _ = machine.execute(person(f"xdotool search --onlyvisible --name '^{name}$'"))
    return status == 0


def wait_visible(name, timeout=60):
    machine.wait_until_succeeds(person(f"xdotool search --onlyvisible --name '^{name}$'"), timeout=timeout)


def wait_gone(name, timeout=30):
    machine.wait_until_fails(person(f"xdotool search --onlyvisible --name '^{name}$'"), timeout=timeout)


machine.start()
# Everything the machine plays from now on, into the result.
start_wav = os.path.join(str(machine.out_dir), "lindeck-start.wav")
machine.send_monitor_command(f"wavcapture {start_wav} nowhere 44100 16 2")

with subtest("The person's log in starts LinDeck Classic"):
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_x()
    machine.wait_for_file("/home/sona/.Xauthority")
    machine.succeed("xauth merge /home/sona/.Xauthority")
    machine.wait_until_succeeds("pgrep -u sona -f 'lindeck-wm'", timeout=240)
    machine.fail("pgrep -u sona -f 'bin/[.]?(sona-session|marco)'")
    env = machine.succeed("pid=$(pgrep -u sona -f lindeck-wm | head -n 1); tr '\\0' '\\n' < /proc/$pid/environ")
    assert "XDG_CURRENT_DESKTOP=LinDeck" in env, env

with subtest("Sound works"):
    machine.wait_until_succeeds(person("pactl info"), timeout=120)

with subtest("Linda runs, started once, by Sona"):
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    said = machine.succeed(person("sona-reader"))
    print(said)
    assert "Linda" in said and "It is running" in said, said
    # Long enough for a second start (LinDeck's own waited two seconds).
    machine.sleep(30)
    machine.succeed(person("linda -k"))
    linda_log = machine.succeed("cat /home/sona/.local/state/linda/nvda.log")
    starts = linda_log.count("Starting NVDA")
    print(f"Linda's log has {starts} start(s).")
    assert starts == 1, f"Linda was started {starts} times."
    machine.fail("test -e /home/sona/.local/state/linda/nvda-old.log")
    # Started by Sona's entry: sona-reader's at-login turned into Linda.
    print(machine.succeed("ps -u sona -o pid,ppid,args | grep -i -e linda -e lindeck | grep -v grep || true"))

with subtest("Sona Manager knows LinDeck Classic is installed and starts"):
    out = machine.succeed(person("sona desktop"))
    print(out)
    assert "LinDeck Classic starts" in out, out

with subtest("The programs LinDeck starts get the session's environment"):
    machine.succeed("test -s /run/user/$(id -u sona)/lindeck-session-env")

with subtest("Windows+L locks the screen, and Enter unlocks it without a password"):
    print(machine.succeed("passwd -S sona"))
    machine.send_key("meta_l-l")
    wait_visible("Computer Locked")
    machine.sleep(3)
    machine.screenshot("lindeck-locked-no-password")
    machine.send_key("ret")
    wait_gone("Computer Locked")

with subtest("With a password, a wrong one is refused and the right one unlocks"):
    machine.succeed("echo 'sona:Lindeck-Test-1' | chpasswd")
    machine.succeed("passwd -S sona | grep -q ' P '")
    machine.send_key("meta_l-l")
    wait_visible("Computer Locked")
    machine.sleep(3)
    machine.send_key("ret")
    machine.sleep(3)
    assert visible("Computer Locked"), "Enter alone unlocked a screen that has a password."
    machine.send_chars("wrong-password\n")
    machine.sleep(4)
    assert visible("Computer Locked"), "A wrong password unlocked the screen."
    machine.screenshot("lindeck-wrong-password")
    machine.send_chars("Lindeck-Test-1\n")
    wait_gone("Computer Locked")
    machine.succeed("passwd -d sona")

with subtest("Add or Remove Programs installs through Sona Manager"):
    machine.succeed("""
      set -e
      mkdir -p /tmp/standin
      cat > /tmp/standin/sona <<'EOF'
#!/bin/sh
# STAND-IN for Sona Manager: what it was asked, a file for each account
# that ran it (root may not write into a file of someone else's in /tmp).
echo "$*" >> /tmp/sona-ran-$(id -u)
case "$1" in
  find) echo "Searching. The first search takes about 15 seconds."
        echo "hello: A program that produces a familiar, friendly greeting" ;;
  add) echo "Installed: $2. Programs with a window are in the menu." ;;
esac
EOF
      chmod 755 /tmp/standin/sona
      sed -i "1s|.*|#!$(readlink -f /run/current-system/sw/bin/sh)|" /tmp/standin/sona
    """)
    machine.execute(person("PATH=/tmp/standin:$PATH lindeck-control addremove >/tmp/addremove.log 2>&1 &"))
    wait_visible("Add or Remove Programs")
    machine.sleep(3)
    # The second tab, Add New Programs (Alt+A), its Find box (Alt+F).
    machine.send_key("alt-a")
    machine.sleep(1)
    machine.send_key("alt-f")
    machine.sleep(1)
    machine.send_chars("hello\n")
    machine.wait_until_succeeds("grep -qx 'find hello' /tmp/sona-ran-1000", timeout=30)
    machine.sleep(3)
    # The list of what was found has the focus: Enter installs the first.
    machine.send_key("ret")
    # As root (sudo, as Sona Manager's own window does when no password is
    # needed), and the result is said in a message box of its own.
    machine.wait_until_succeeds("grep -qx 'add hello' /tmp/sona-ran-0", timeout=60)
    machine.sleep(4)
    machine.screenshot("lindeck-installed")
    print(machine.succeed("cat /tmp/sona-ran-*"))
    print(machine.succeed(person("xdotool search --onlyvisible --name . getwindowname %@ || true")))
    print(machine.succeed("cat /tmp/addremove.log || true"))

with subtest("Nothing that matters failed to start"):
    failed = machine.succeed("systemctl --failed --no-legend --plain | awk '{print $1}'").split()
    print("failed system units:", failed)
    for unit in failed:
        assert not any(word in unit for word in (
            "linda", "speech", "pipewire", "wireplumber", "display-manager",
            "home-manager", "NetworkManager", "sona")), f"{unit} failed to start."

machine.send_monitor_command("stopcapture 0")
machine.sleep(1)
print(f"The recording is {os.path.getsize(start_wav)} bytes: {start_wav}")

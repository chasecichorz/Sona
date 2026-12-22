# checks/reset-keep-test.py: Reset this computer, Keep my files (sona reset
# keep-files, reset.nix, sona-tools/sona-reset), in a virtual machine
# nobody sees.
#
#   nix build -L .#sona-reset-test
#
# The machine is a Sona that was used: its person has a letter in
# Documents, a desktop setting of their own (a bigger font), Linda at
# another speed and some Sona Manager settings, and Sona Manager added a
# program and changed a setting. Then "sona reset keep-files" runs, and the
# machine is restarted. After that:
#   - the letter and the account are there, and the account logs in again;
#   - the desktop setting and Sona Manager's own settings are Sona's again;
#   - Linda keeps its speed;
#   - the program and the setting are out of the setup (/etc/nixos);
#   - and this was done before Home Manager put the person's settings in.
#
# Nothing is really built. Inside the machine nixos-rebuild and nix-env are
# stand-ins (a copy of the system's command folder is put over it), and so
# is the system's switch-to-configuration, and the test checks that before
# anything runs. The "new" system is the one running, so after the restart
# the machine starts what the reset made.

# The person's own surroundings (su -: their HOME, so dconf uses their
# settings), no file helpers on the short-lived bus (LESSONS.md, section
# 7) and a time limit.
DCONF = "GIO_USE_VFS=local timeout 60 dbus-run-session dconf"
NVDA = "/home/sona/.config/linda/nvda.ini"
FONT = "/org/sona/desktop/interface/font-name"


def person(command):
    return "su - sona -c '" + command.replace("'", "'\\''") + "'"


def as_person(command):
    return machine.succeed(person(command))


start_all()

with subtest("A used Sona"):
    machine.wait_for_unit("home-manager-sona.service", timeout=600)
    machine.wait_for_unit("display-manager.service", timeout=600)
    machine.wait_until_succeeds("loginctl list-sessions | grep -q sona", timeout=300)
    # Out of the desktop, so that nothing of the person's writes its
    # settings back over the ones made here.
    machine.succeed("systemctl stop display-manager.service")
    machine.wait_until_fails("loginctl list-sessions --no-legend | grep -q 'sona.*seat0'", timeout=120)
    as_person("mkdir -p ~/Documents && echo 'Dear Sam' > ~/Documents/letter.txt")
    as_person(f"{DCONF} write {FONT} \"'Sans 20'\"")
    machine.succeed(person(f"GIO_USE_VFS=local timeout 60 dconf read {FONT}") + " | grep -q 'Sans 20'")
    # Linda at speed 55 (its file is there once it has run once; if not,
    # Sona's starting one).
    machine.succeed(f"test -f {NVDA} || install -D -o sona -m 600 /dev/null {NVDA}")
    as_person(r"""python3 - <<'EOF'
import os, re
p = os.path.expanduser("~/.config/linda/nvda.ini")
t = open(p, newline="").read()
if "[[openevv]]" not in t:
    t = "[speech]\n\tsynth = openevv\n\t[[openevv]]\n\t\trate = 19\n"
head, rest = t.split("[[openevv]]", 1)
rest = re.sub(r"(?m)^(\s*)rate = \d+", r"\g<1>rate = 55", rest, count=1)
open(p, "w", newline="").write(head + "[[openevv]]" + rest)
EOF""")
    machine.succeed(f"grep -A8 'openevv]]' {NVDA} | grep -q 'rate = 55'")
    as_person("mkdir -p ~/.config/sona && echo '{}' > ~/.config/sona/menu.json")
    as_person("mkdir -p ~/.local/state/sona && touch ~/.local/state/sona/welcomed")
    # /etc/nixos as the installer made it, and as Sona Manager changed it.
    machine.succeed("mkdir -p /etc/nixos")
    machine.succeed("sed 's/@@username@@/sona/' /etc/sona-test/flake.nix > /etc/nixos/flake.nix")
    machine.succeed("echo '{ ... }: { imports = [ ./hardware-configuration.nix ]; }' > /etc/nixos/configuration.nix")
    machine.succeed("echo '{ ... }: { }' > /etc/nixos/hardware-configuration.nix")
    machine.succeed("echo '[\"hello\"]' > /etc/nixos/sona-apps.json")
    machine.succeed("""echo '{"time.timeZone": {"loc": ["time", "timeZone"], "value": "Europe/Paris"}}' > /etc/nixos/sona-settings.json""")
    machine.succeed("test \"$(cat /etc/sona/flake)\" = /etc/nixos#sona")

with subtest("Stand-ins for building and setting the next start"):
    machine.succeed("""
      set -e
      sw=$(readlink -f /run/current-system/sw)
      mkdir -p /tmp/fakebin
      cp -a "$sw"/bin/. /tmp/fakebin/
      rm -f /tmp/fakebin/nixos-rebuild /tmp/fakebin/nix-env
      cat > /tmp/fakebin/nixos-rebuild <<'EOF'
#!/bin/sh
# STAND-IN
echo "nixos-rebuild $*" >> /tmp/ran
[ "$1" = build ] && ln -sfn "$(readlink -f /run/current-system)" result
exit 0
EOF
      cat > /tmp/fakebin/nix-env <<'EOF'
#!/bin/sh
# STAND-IN
echo "nix-env $*" >> /tmp/ran
EOF
      cat > /tmp/fake-stc <<'EOF'
#!/bin/sh
# STAND-IN
echo "switch-to-configuration $*" >> /tmp/ran
EOF
      chmod +x /tmp/fakebin/nixos-rebuild /tmp/fakebin/nix-env /tmp/fake-stc
      sed -i "1s|.*|#!$(readlink -f /run/current-system/sw/bin/sh)|" /tmp/fakebin/nixos-rebuild /tmp/fakebin/nix-env /tmp/fake-stc
      mount --bind /tmp/fakebin "$sw/bin"
      mount --bind /tmp/fake-stc "$(readlink -f /run/current-system)/bin/switch-to-configuration"
    """)
    # What Sona Manager will find is the stand-in, not the real thing.
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nixos-rebuild")
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nix-env")
    machine.succeed("grep -q STAND-IN /run/current-system/bin/switch-to-configuration")

with subtest("sona reset keep-files"):
    out = machine.succeed("sona reset keep-files --confirmed --no-restart 2>&1")
    print(out)
    assert "Restart the computer to finish" in out, out
    ran = machine.succeed("cat /tmp/ran")
    print(ran)
    assert "nixos-rebuild build --flake /etc/nixos#sona" in ran, ran
    assert "switch-to-configuration boot" in ran, ran
    machine.succeed("test ! -e /etc/nixos/sona-apps.json")
    machine.succeed("test ! -e /etc/nixos/sona-settings.json")
    machine.succeed("grep -q '\"sona\"' /var/lib/sona/reset-pending.json")
    machine.succeed("sona changes | grep -q 'Reset this computer'")

with subtest("After the restart"):
    machine.shutdown()
    machine.start()
    machine.wait_for_unit("multi-user.target", timeout=600)
    machine.wait_until_succeeds("journalctl -b -u sona-reset-finish -o cat | grep -q 'sona-reset: Done.'", timeout=300)
    print(machine.succeed("journalctl -b -u sona-reset-finish -o cat"))
    machine.succeed("test ! -e /var/lib/sona/reset-pending.json")
    machine.wait_for_unit("home-manager-sona.service", timeout=600)
    # Done before Home Manager started.
    done = int(machine.succeed("systemctl show -p ExecMainExitTimestampMonotonic --value sona-reset-finish").strip())
    hm = int(machine.succeed("systemctl show -p ExecMainStartTimestampMonotonic --value home-manager-sona").strip())
    assert 0 < done <= hm, f"the reset finished at {done}, Home Manager started at {hm}"
    machine.succeed("grep -q 'Dear Sam' /home/sona/Documents/letter.txt")
    machine.succeed("id sona")
    font = machine.succeed(person(f"GIO_USE_VFS=local timeout 60 dconf read {FONT}")).strip()
    # (dconf read also gives Sona's own defaults, so only the person's
    # value must be gone.)
    assert "Sans 20" not in font, f"the desktop setting is still the person's: {font!r}"
    machine.succeed(f"grep -A8 'openevv]]' {NVDA} | grep -q 'rate = 55'")
    machine.succeed("test ! -e /home/sona/.config/sona/menu.json")
    machine.succeed("test ! -e /home/sona/.local/state/sona/welcomed")
    machine.succeed("test ! -e /etc/nixos/sona-apps.json")
    machine.wait_for_unit("display-manager.service", timeout=300)
    machine.wait_until_succeeds("loginctl list-sessions | grep -q sona", timeout=300)

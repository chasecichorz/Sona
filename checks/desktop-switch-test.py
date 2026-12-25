# checks/desktop-switch-test.py: switching from the Sona desktop to KDE
# without restarting the computer (flake.nix, sona-desktop-switch-test).
#
# What happened on December 25, 2026, on a real computer:
#   - "sona desktop kde" rebuilt the system with KDE starting. NixOS does
#     not restart the login screen (LightDM) in a rebuild, and LightDM
#     reads its settings only when it starts.
#   - The desktop session then ended without Sona's own Log out (the
#     X server went away). LightDM still had its old settings, so the next
#     login started the Sona desktop, which had just been removed: no
#     window manager, and the screen reader was no help.
#   - When KDE did start later, every startup program in it (Linda, the
#     Bluetooth applet, Solaar and more) started before KDE's screen
#     existed, and fell over: the Sona desktop had marked the graphical
#     session as running (nixos-fake-graphical-session.target), nothing
#     took the mark away at the end of it, and KDE's startup programs
#     wait only for that mark.
#
# This test does the same in a virtual machine nobody sees, and checks:
#   - After the switch and the end of the session, the computer logs in
#     to KDE by itself.
#   - Linda starts there once and does not fall over ("core failure").
#   - Linda really speaks there: recorded, measured, kept as
#     switch-kde-reader.wav in the result.
#   - Back from KDE to the Sona desktop the same way, the login screen
#     starts again (KDE's own screen gone first), and Linda runs once.
#
# Run it with:   nix build -L .#sona-desktop-switch-test

HEARD = 0.002


def person(command, wayland=False):
    """Run a command as the logged-in person, inside their desktop."""
    if wayland:
        command = ("export WAYLAND_DISPLAY=$(cd /run/user/$(id -u) && ls -d wayland-[0-9]* "
                   "| grep -v lock | head -n 1) QT_QPA_PLATFORM=wayland; " + command)
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def record(name):
    machine.succeed(f"rm -f /tmp/{name}.wav")
    machine.execute(person(
        "timeout -s INT 300 parecord --device=@DEFAULT_MONITOR@ "
        f"--file-format=wav /tmp/{name}.wav", wayland=True) + " >/dev/null 2>&1 &")
    machine.wait_for_file(f"/tmp/{name}.wav", timeout=60)
    machine.sleep(1)


def heard(name):
    machine.sleep(1)
    machine.succeed("pkill -INT -x parecord")
    machine.wait_until_fails("pgrep -x parecord", timeout=60)
    machine.copy_from_machine(f"/tmp/{name}.wav")
    loud = float(machine.succeed(f"sona-test-loudness /tmp/{name}.wav").strip() or 0)
    print(f"{name}: {loud}")
    return loud


start_all()

with subtest("The computer starts in the Sona desktop, and Linda runs"):
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=300)
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?marco'", timeout=300)
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    machine.succeed(person("systemctl --user is-active graphical-session.target"))

# The system the machine started with, to switch back to later.
sona_system = machine.succeed("readlink -f /run/current-system").strip()

with subtest("The system is switched to KDE, as sona desktop kde does"):
    machine.succeed("/run/current-system/specialisation/kde/bin/switch-to-configuration test")
    out = machine.succeed(person("sona desktop"))
    print(out)
    assert "KDE Plasma starts" in out, out
    # Still the Sona desktop: nothing restarts under the person.
    machine.succeed("pgrep -u sona -f 'bin/[.]?marco'")

with subtest("The desktop session ends without Sona's own Log out"):
    # As on the real computer: the desktop's X server goes away. (Sona's
    # Log out, Control+Alt+Delete, would start LightDM again by itself.)
    since = machine.succeed("date '+%Y-%m-%d %H:%M:%S'").strip()
    session = machine.succeed(
        "loginctl list-sessions --no-legend | awk '$3 == \"sona\" && $4 == \"seat0\" {print $1}' | head -n 1"
    ).strip()
    assert session, "No desktop session of sona's on seat0."
    machine.succeed(f"loginctl terminate-session {session}")

with subtest("The computer logs in to KDE by itself"):
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?kwin_wayland'", timeout=300)
    machine.wait_until_succeeds("pgrep -u sona -f plasmashell", timeout=300)
    machine.fail("pgrep -u sona -f 'bin/[.]?marco'")

with subtest("Linda starts once in KDE, and does not fall over"):
    machine.wait_until_succeeds(person("linda -k", wayland=True), timeout=240)
    # Give the guard and the startup entries time to do whatever they do.
    machine.sleep(30)
    journal = machine.succeed(f"journalctl --since '{since}' --no-pager -o cat _UID=$(id -u sona) || true")
    print("\n".join(l for l in journal.splitlines() if "linda" in l.lower() or "display" in l.lower()))
    assert "core failure" not in journal, "Linda fell over when KDE started."
    assert "Unable to access the X Display" not in journal, "Linda started before KDE's screen was there."
    machine.succeed(person("linda -k", wayland=True))
    reader_log = machine.succeed("cat /home/sona/.local/state/linda/nvda.log || true")
    assert "core failure" not in reader_log, "Linda's own log says it fell over in KDE."
    lindas = machine.succeed("pgrep -u sona -f 'linda[.]py' | wc -l").strip()
    assert lindas == "1", f"{lindas} Lindas run in KDE, not one."

with subtest("Linda speaks in KDE"):
    record("switch-kde-reader")
    machine.execute(person("sona gui --tab desktops", wayland=True) + " >/dev/null 2>&1 &")
    machine.wait_until_succeeds("pgrep -u sona -f 'sona-wrapped gui|bin/sona gui'", timeout=120)
    machine.sleep(20)
    loud = heard("switch-kde-reader")
    machine.screenshot("switch-kde-sona-manager")
    assert loud > HEARD, f"A window opened in KDE and Linda said nothing ({loud})."


with subtest("Back from KDE to the Sona desktop, the same way"):
    # The other way round is where KDE's leftovers matter: KDE's own screen
    # (Xwayland) must be gone before the login screen starts again, or the
    # login screen cannot start at all.
    machine.succeed(f"{sona_system}/bin/switch-to-configuration test")
    since = machine.succeed("date '+%Y-%m-%d %H:%M:%S'").strip()
    session = machine.succeed(
        "loginctl list-sessions --no-legend | awk '$3 == \"sona\" && $4 == \"seat0\" {print $1}' | head -n 1"
    ).strip()
    assert session, "No desktop session of sona's on seat0."
    machine.succeed(f"loginctl terminate-session {session}")
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?marco'", timeout=300)
    machine.succeed("systemctl is-active display-manager.service")
    machine.fail("pgrep -u sona -f 'bin/[.]?kwin_wayland'")
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    machine.sleep(20)
    lindas = machine.succeed("pgrep -u sona -f 'linda[.]py' | wc -l").strip()
    assert lindas == "1", f"{lindas} Lindas run in the Sona desktop, not one."
    journal = machine.succeed(f"journalctl --since '{since}' --no-pager -o cat || true")
    print("\n".join(l for l in journal.splitlines() if "sona-login" in l))
    assert "start-limit" not in journal, "The login screen could not start again."


with subtest("With no desktop change, the end of a desktop does not start the login screen again"):
    # After an update the settings file moves in the store, but the desktop
    # that starts is the same: that alone is no reason to start LightDM
    # again (the person would be logged straight back in, or the talking
    # login screen cut off).
    started = machine.succeed("systemctl show display-manager.service -p ActiveEnterTimestampMonotonic --value").strip()
    since = machine.succeed("date '+%Y-%m-%d %H:%M:%S'").strip()
    session = machine.succeed(
        "loginctl list-sessions --no-legend | awk '$3 == \"sona\" && $4 == \"seat0\" {print $1}' | head -n 1"
    ).strip()
    machine.succeed(f"loginctl terminate-session {session}")
    machine.wait_until_fails("pgrep -u sona -f 'bin/[.]?marco'", timeout=60)
    machine.sleep(10)
    journal = machine.succeed(f"journalctl --since '{since}' --no-pager -o cat || true")
    assert "it starts again" not in journal, "The login screen started again with no desktop change."
    now = machine.succeed("systemctl show display-manager.service -p ActiveEnterTimestampMonotonic --value").strip()
    assert now == started, "LightDM was started again with no desktop change."

# checks/kde-test.py: Sona with KDE chosen as the computer's desktop
# (Sona Manager, Desktops; desktops.nix), in a virtual machine nobody
# sees. It checks what a blind person depends on there:
#
#   - The computer logs in to KDE Plasma (on Wayland) by itself.
#   - Linda's key service (linda-keyd) runs, and Linda is running.
#   - Linda really speaks when a window opens: the sound is recorded,
#     measured, and kept in this build's result (kde-reader.wav), so it
#     can be turned into text.
#   - Sona Manager knows KDE is installed and starts, and its window opens.
#   - The Sona desktop's own keys and window manager are not started in
#     KDE.
#
# Run it with:   nix build -L .#sona-kde-test

HEARD = 0.002


def person(command):
    """Run a command as the logged-in person, inside their KDE session."""
    inner = ("export WAYLAND_DISPLAY=$(cd /run/user/$(id -u) && ls -d wayland-[0-9]* "
             "| grep -v lock | head -n 1) QT_QPA_PLATFORM=wayland; " + command)
    return "sona-test-as " + "'" + inner.replace("'", "'\\''") + "'"


def record(name):
    machine.succeed(f"rm -f /tmp/{name}.wav")
    machine.execute(person(
        "timeout -s INT 300 parecord --device=@DEFAULT_MONITOR@ "
        f"--file-format=wav /tmp/{name}.wav") + " >/dev/null 2>&1 &")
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

with subtest("The computer logs in to KDE by itself"):
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("pgrep -u sona -x kwin_wayland || pgrep -u sona -f 'bin/[.]?kwin_wayland'", timeout=300)
    machine.wait_until_succeeds("pgrep -u sona -f plasmashell", timeout=300)
    machine.wait_until_succeeds("ls /run/user/$(id -u sona)/ | grep -E '^wayland-[0-9]+$'", timeout=120)
    print(machine.succeed("ls -la /run/user/$(id -u sona)/"))
    # The Sona desktop's own parts are not started in KDE.
    machine.fail("pgrep -u sona -f 'bin/[.]?(sona-session|metacity|sxhkd|sona-super-tap)'")

with subtest("Linda's key service is running"):
    machine.wait_for_unit("linda-keyd.service")

with subtest("Sound works"):
    machine.wait_until_succeeds(person("pactl info"), timeout=120)

with subtest("The screen reader is running"):
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    said = machine.succeed(person("sona-reader"))
    print(said)
    assert "Linda" in said and "It is running" in said, said

with subtest("Sona Manager knows KDE is installed and starts"):
    out = machine.succeed(person("sona desktop"))
    print(out)
    assert "KDE Plasma" in out and "KDE Plasma starts" in out, out

with subtest("The screen reader speaks when a window opens"):
    machine.sleep(10)
    record("kde-reader")
    machine.execute(person("sona gui --tab desktops") + " >/dev/null 2>&1 &")
    machine.wait_until_succeeds("pgrep -u sona -f 'sona-wrapped gui|bin/sona gui'", timeout=120)
    machine.sleep(20)
    loud = heard("kde-reader")
    streams = machine.succeed(person("pactl list sink-inputs"))
    print(streams)
    machine.screenshot("kde-sona-manager")
    reader_log = machine.succeed("tail -n 60 /home/sona/.local/state/linda/nvda.log || true")
    print(reader_log)
    assert loud > HEARD, f"A window opened in KDE and the screen reader said nothing ({loud})."

with subtest("Nothing that matters failed to start"):
    failed = machine.succeed("systemctl --failed --no-legend --plain | awk '{print $1}'").split()
    print("failed system units:", failed)
    for unit in failed:
        assert not any(word in unit for word in (
            "linda", "speech", "pipewire", "wireplumber", "display-manager",
            "home-manager", "NetworkManager", "sona")), f"{unit} failed to start."

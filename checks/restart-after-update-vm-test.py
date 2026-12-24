# checks/restart-after-update-vm-test.py: after an update, the new versions
# in use at once (sona-tools/sona, restart_after_update), with a real update
# in a virtual machine nobody sees.
#
#   nix build -L .#sona-restart-after-update-test
#
# The machine runs Sona (system "one"). Its specialisation "newer" is the
# same Sona with a new build of Linda, a changed system tray, Sona Manager's
# programs moved in the store but unchanged, and a newer build of a small
# program with a window ("Restart Test App"). Sona Manager's own update is
# used, from its window (sona gui --update), as a person starts it; only
# fetching and building are stand-ins: "nix flake update" does nothing, and
# "nixos-rebuild switch" sets the system profile and really switches the
# running system to the other one (switch-to-configuration). After that:
#   1. Linda says "Linda was updated. Restarting.", and runs again, from the
#      new system's Linda, and talks; the tray is started again with its
#      new program, notifications are not (only moved in the store); the
#      open program is named, and Restart them now, pressed with its key in
#      the update's report, closes it and starts its new version.
#   2. Linda quit: back to system "one", which changes Linda again; she is
#      not started.
#   3. The switch off (sona restart-after-update off): to "newer" again;
#      Linda and the tray keep running as they were, and the report says
#      how to start the new Linda.
# Everything the machine plays is recorded into this build's result
# (1-update.wav, 2-quit.wav, 3-off.wav), to be turned into text: Linda's
# words are the proof that she talked, before and after.

import os

TAKEN = "/tmp/manager-{}.log"


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def capture(name):
    path = os.path.join(str(machine.out_dir), name)
    machine.send_monitor_command(f"wavcapture {path} nowhere 44100 16 2")
    return path


def stop_capture():
    machine.send_monitor_command("stopcapture 0")
    machine.sleep(1)


def pid_of(pattern):
    out = machine.succeed(f"pgrep -u sona -f '{pattern}' | head -1").strip()
    assert out, f"nothing runs like {pattern}"
    return int(out)


def linda_pid():
    return pid_of("share/linda/linda[.]py$")


def cmdline(pid):
    return machine.succeed(f"tr '\\0' ' ' < /proc/{pid}/cmdline")


def item(path):
    """The store item a path in the running system leads to."""
    real = machine.succeed(f"readlink -f {path}").strip()
    return "/".join(real.split("/")[:4])


def update(number, target):
    """Sona Manager's own update, from its window, to the system target.
    Returns the Manager's log of what it said."""
    machine.succeed(f"echo {target} > /tmp/next-system")
    log = TAKEN.format(number)
    machine.succeed(f"rm -f {log}")
    machine.execute(person(f"SONA_DEBUG_FOCUS=1 sona gui --update > {log} 2>&1")
                    + " >/dev/null 2>&1 &")
    # (Without a password, as here, it starts by saying so.)
    machine.wait_until_succeeds(
        f"grep -E -q 'said: (Updating everything|Passwordless mode)' {log}", timeout=120)
    # The window has the keyboard, as when a person opens it.
    machine.wait_until_succeeds(person(
        "timeout 10 xdotool search --onlyvisible --name '^Sona Manager$' windowactivate"), timeout=60)
    # The update's report: its first words are the update's own result.
    try:
        machine.wait_until_succeeds(
            f"grep -E -q 'said: (The update is done|Everything was already up to date)' {log}",
            timeout=420)
    except Exception:
        diagnose(number, log)
        raise
    machine.succeed(f"test \"$(readlink -f /run/current-system)\" = {target}")
    return log


def diagnose(number, log):
    """What Sona Manager said, and what runs, when a step did not come."""
    print("----- Sona Manager said:")
    print(machine.execute(f"cat {log}")[1])
    print("----- the person's programs:")
    print(machine.execute("ps -u sona -o pid,ppid,etimes,args | cut -c1-220")[1])
    print(machine.execute("tail -n 40 /home/sona/.local/state/linda/nvda.log")[1])
    machine.screenshot(f"update-{number}")


def manager_has_keyboard():
    """The window that has the keyboard is Sona Manager's (its report)."""
    machine.wait_until_succeeds(person(
        "test \"$(xdotool getactivewindow getwindowpid)\" = \"$(pgrep -u sona -f 'sona-wrapped gui' | head -1)\""),
        timeout=60)


def close_manager():
    machine.execute("pid=$(pgrep -u sona -f 'sona-wrapped gui'); [ -n \"$pid\" ] && kill $pid")
    machine.wait_until_fails("pgrep -u sona -f 'sona-wrapped gui'", timeout=60)


start_all()

with subtest("Sona reaches the desktop, and Linda runs"):
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_x()
    machine.wait_for_file("/home/sona/.Xauthority")
    machine.succeed("xauth merge /home/sona/.Xauthority")
    machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=180)
    machine.wait_until_succeeds(person("linda -k"), timeout=300)
    machine.wait_until_succeeds("pgrep -u sona -f 'sona-tray-wrapped daemon'", timeout=180)
    machine.wait_for_window("Sona tour", timeout=240)
    machine.sleep(15)
    machine.succeed(person("xdotool key Escape"))
    machine.sleep(5)
    # Only speech from here on: no desktop event sounds.
    machine.succeed(person("dconf write /org/sona/desktop/sound/event-sounds false"))

ONE = machine.succeed("readlink -f /run/current-system").strip()
NEWER = machine.succeed(f"readlink -f {ONE}/specialisation/newer").strip()
print("system one:", ONE, "newer:", NEWER)
assert NEWER.startswith("/nix/store/") and NEWER != ONE

with subtest("Stand-ins for fetching and building; the switch is real"):
    # In both systems: "nix flake update" does nothing, and nixos-rebuild
    # switches to the system named in /tmp/next-system.
    real_nix = machine.succeed("readlink -f /run/current-system/sw/bin/nix").strip()
    for system in (ONE, NEWER):
        machine.succeed(f"""
          set -e
          sw=$(readlink -f {system}/sw)
          dir=/tmp/fakebin-$(basename {system})
          rm -rf $dir; mkdir -p $dir
          cp -a "$sw"/bin/. $dir/
          rm -f $dir/nix $dir/nixos-rebuild
          sh=$(readlink -f /run/current-system/sw/bin/sh)
          printf '#!%s\\n# STAND-IN\\nif [ "$1 $2" = "flake update" ]; then echo "nix $*" >> /tmp/ran; exit 0; fi\\nexec {real_nix} "$@"\\n' "$sh" > $dir/nix
          printf '#!%s\\n# STAND-IN\\necho "nixos-rebuild $*" >> /tmp/ran\\nt=$(cat /tmp/next-system)\\n{real_nix}-env -p /nix/var/nix/profiles/system --set "$t" || exit 1\\n"$t"/bin/switch-to-configuration test\\n' "$sh" > $dir/nixos-rebuild
          chmod +x $dir/nix $dir/nixos-rebuild
          mount --bind $dir "$sw/bin"
        """)
    machine.succeed("grep -q STAND-IN /run/current-system/sw/bin/nixos-rebuild")
    # A flake for Sona Manager to update (on daily updates, so it stays).
    machine.succeed("""
      set -e
      mkdir -p /etc/nixos
      printf '{\\n  inputs.sona.url = "github:sona-linux/Sona/main";\\n  outputs = { sona, ... }: { };\\n}\\n' > /etc/nixos/flake.nix
      printf '{"nodes": {"root": {"inputs": {}}}, "root": "root", "version": 7}\\n' > /etc/nixos/flake.lock
      test "$(cat /etc/sona/flake)" = /etc/nixos#sona
    """)

with subtest("1. An update that changed Linda and the tray, with a program open"):
    machine.execute(person("setsid sona-restart-test-app") + " >/dev/null 2>&1 &")
    machine.wait_for_window("Restart Test App one", timeout=120)
    app_before = pid_of("sona-restart-test-app-wrapped")
    machine.succeed(f"grep -qx one /tmp/test-app-{app_before}")
    linda_before = linda_pid()
    tray_before = pid_of("sona-tray-wrapped daemon")
    notify_before = pid_of("sona-notify-wrapped daemon")
    machine.sleep(10)
    first = capture("1-update.wav")
    log = update(1, NEWER)
    # Linda's words are said while she runs; the report comes after.
    machine.sleep(25)
    stop_capture()
    print(machine.succeed(f"cat {log}"))
    print(machine.succeed("cat /tmp/ran"))
    linda_after = linda_pid()
    assert linda_after != linda_before, "Linda was not started again"
    linda_new = item("/run/current-system/sw/bin/linda")
    assert linda_new in cmdline(linda_after), \
        f"Linda runs {cmdline(linda_after)}, not the new {linda_new}"
    machine.succeed("test -e " + linda_new + "/share/linda/sona-restart-test")
    machine.succeed(person("linda -k"))
    voice = machine.succeed("grep -o 'Loaded synthDriver [a-z_]*' /home/sona/.local/state/linda/nvda.log | tail -1")
    assert "silence" not in voice and voice.strip(), voice
    tray_after = pid_of("sona-tray-wrapped daemon")
    assert tray_after != tray_before, "the tray was not started again"
    assert item("/run/current-system/sw/bin/sona-tray") in cmdline(tray_after)
    assert pid_of("sona-notify-wrapped daemon") == notify_before, \
        "notifications were started again though only their place in the store changed"
    said = machine.succeed(f"cat {log}")
    assert "Linda was updated, and was started again with the new version." in said, said
    assert "Started again with their new version: the system tray." in said, said
    assert "Restart Test App is open and has a newer version now." in said, said
    assert "Afterwards: " in machine.succeed(person("sona changes")), "not in Recent Changes"

with subtest("1. Restart them now, with its key, restarts the program with its new version"):
    manager_has_keyboard()
    machine.sleep(5)
    machine.send_key("alt-r")
    machine.wait_until_succeeds(f"! kill -0 {app_before} 2>/dev/null", timeout=60)
    machine.wait_for_window("Restart Test App two", timeout=120)
    app_after = pid_of("sona-restart-test-app-wrapped")
    machine.succeed(f"grep -qx two /tmp/test-app-{app_after}")
    assert item("/run/current-system/sw/bin/sona-restart-test-app") in cmdline(app_after)
    machine.wait_until_succeeds(f"grep -q 'said: Started again with the new version: Restart Test App.' {log}",
                                timeout=60)
    machine.sleep(10)
    machine.send_key("ret")
    machine.sleep(3)
    close_manager()

with subtest("2. Linda quit is not started by the next update"):
    machine.succeed(person("linda -q"))
    machine.wait_until_fails(person("linda -k"), timeout=60)
    machine.wait_until_fails("pgrep -u sona -f 'share/linda/linda[.]py$'", timeout=60)
    tray_before = pid_of("sona-tray-wrapped daemon")
    second = capture("2-quit.wav")
    log = update(2, ONE)
    machine.sleep(20)
    stop_capture()
    print(machine.succeed(f"cat {log}"))
    machine.fail("pgrep -u sona -f 'share/linda/linda[.]py$'")
    machine.fail(person("linda -k"))
    assert pid_of("sona-tray-wrapped daemon") != tray_before, "the tray was not started again"
    manager_has_keyboard()
    machine.send_key("esc")
    machine.sleep(3)
    close_manager()

with subtest("3. With the switch off, nothing is started again"):
    machine.succeed(person("sona-reader linda"), timeout=120)
    machine.wait_until_succeeds(person("linda -k"), timeout=120)
    machine.sleep(10)
    out = machine.succeed(person("sona restart-after-update off"))
    assert "keep the old version" in out, out
    linda_before = linda_pid()
    tray_before = pid_of("sona-tray-wrapped daemon")
    third = capture("3-off.wav")
    log = update(3, NEWER)
    machine.sleep(20)
    stop_capture()
    said = machine.succeed(f"cat {log}")
    print(said)
    assert linda_pid() == linda_before, "Linda was started again with the switch off"
    assert pid_of("sona-tray-wrapped daemon") == tray_before, "the tray was started again with the switch off"
    assert "Linda was updated too. The new Linda is used after you log out and back in, or press Control+Alt+N" in said, said
    assert "Restarting." not in said
    manager_has_keyboard()
    machine.send_key("esc")
    machine.sleep(3)
    close_manager()

machine.copy_from_machine("/home/sona/.local/state/linda/nvda.log")

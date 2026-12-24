#!/usr/bin/env python3
"""checks/repair-menu-test.py: tests sona-tools/sona-repair in an isolated
scratch environment with stand-in commands (never touches real sound, speech,
network, or systemd).

    python3 checks/repair-menu-test.py SONA
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def make_stub(bindir, name, body):
    path = os.path.join(bindir, name)
    with open(path, "w") as f:
        f.write(f"#!{sys.executable}\n" + body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def arrows(repair, env, log, scratch):
    import pty
    import select
    import time
    env = dict(env)
    env.pop("DISPLAY", None)
    env["XDG_CONFIG_HOME"] = os.path.join(scratch, "home", ".config")
    env["XDG_STATE_HOME"] = os.path.join(scratch, "home", ".local", "state")
    os.makedirs(os.path.join(env["XDG_STATE_HOME"], "sona"), exist_ok=True)
    with open(os.path.join(env["XDG_STATE_HOME"], "sona", "start-sona.log"), "w") as f:
        f.write("(EE) no screens found\n")
    seen = [""]

    def run(keys_and_waits):
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, repair, "console"], env=env,
                             stdin=slave, stdout=slave, stderr=slave)
        os.close(slave)
        out = b""

        def until(text, seconds=10, start=0):
            nonlocal out
            end = time.monotonic() + seconds
            while text.encode() not in out[start:] and time.monotonic() < end:
                if select.select([master], [], [], 0.2)[0]:
                    try:
                        out += os.read(master, 4096)
                    except OSError:
                        break
            return text.encode() in out[start:]
        results = []
        for key, wait_for in keys_and_waits:
            if key:
                os.write(master, key)
            before = len(out)
            ok = until(wait_for, start=before)
            results.append(ok)
            if not ok:
                print("   (waited for " + repr(wait_for) + ", got "
                      + repr(out[before:].decode(errors="replace")[-300:]) + ")")
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        until("\x00", 0.3)
        os.close(master)
        seen[0] = out.decode(errors="replace")
        return results, p.returncode

    down, up, home, end, enter, esc = b"\x1b[B", b"\x1b[A", b"\x1b[H", b"\x1b[F", b"\r", b"\x1b"
    results, code = run([
        (None, "Start the Sona desktop, 1 of 12"),
        (down, "Restart desktop speech and accessibility bus, 2 of 12"),
        (end, "Go to the command prompt, 12 of 12"),
        (up, "Open this menu when I log in at a text console: on, 11 of 12"),
        (down, "Go to the command prompt, 12 of 12"),
        (down, "Start the Sona desktop, 1 of 12"),
        (end, "12 of 12"),
        (home, "Start the Sona desktop, 1 of 12"),
        (enter, "Starting the Sona desktop..."),
        (None, "Start the Sona desktop, 1 of 12"),
        (b"9", "(EE) no screens found"),
        (b"4", "Undo the last change, 1 of 3"),
        (down, "Go back to before one of these changes, 2 of 3"),
        (enter, "Change 7, Monday 21 December, 14:05: Installed Firefox, 1 of 3"),
        (down, "Change 6, Sunday 20 December, 10:00: Turned on Bluetooth, 2 of 3"),
        (enter, "Yes, 1 of 2"),
        (enter, "Went back to before change 6."),
        (b"d", "Restart the desktop now? Programs open on it are closed."),
        (enter, "The desktop is starting again."),
        (b"2", "HDMI Monitor Audio (current, muted, 20 percent), 1 of 4"),
        (b"l", "Did you hear that? Keep HDMI Monitor Audio?"),
        (down, "No, 2 of 2"),
        (enter, "Did you hear that? Keep USB Headphones?"),
        (enter, "Yes."),
        (b"8", "Restart the computer, 1 of 3"),
        (esc, "Back."),
        (b"a", "This menu no longer opens by itself."),
        (esc, "To open this menu again, type sona-repair and press Enter."),
    ])
    names = ["the console menu opens on Start the Sona desktop, and says where it is",
             "Down says the next choice", "End goes to the last", "Up goes back one",
             "Down again", "Down from the last goes round to the first", "End again",
             "Home goes to the first", "Enter on Start the Sona desktop starts it",
             "the menu comes back afterwards", "9 reads why the desktop did not start",
             "a number picks its choice at once", "Down in the undo menu",
             "Enter lists the changes to pick from, nothing to type",
             "Down goes to the next change", "Enter asks Yes or No",
             "Enter on Yes goes back to before that change",
             "D, with the login screen running, asks before restarting the desktop",
             "Enter on Yes restarts it", "2 opens the sound cards",
             "Listen to each tries the first card and asks", "Down goes to No",
             "No goes on to the next card", "Yes keeps it",
             "8 opens restart or shut down", "Escape goes back without restarting",
             "A turns off opening at login", "Escape leaves, and says how to come back"]
    for ok, what in zip(results, names):
        check(ok, "arrow keys: " + what)
    calls = open(log).read()
    check("start-sona" in calls, "arrow keys: start-sona was run")
    check("sudo sona revert 6" in calls, "arrow keys: sudo sona revert 6 was run")
    check("systemctl reboot" not in calls and "systemctl poweroff" not in calls,
          "arrow keys: Escape restarted nothing")
    check(code == 0, f"arrow keys: the menu ended cleanly (rc={code})")
    check("systemctl --no-ask-password restart display-manager.service" in calls,
          "arrow keys: Restart the desktop restarts the display manager")
    check("pactl set-default-sink alsa_output.usb" in calls and "sona-sound" not in calls,
          "arrow keys: Listen to each chooses cards itself, with no window")
    check("of 12" not in calls, "with Fenrir running, the menu leaves the speaking to it")
    open(log, "w").close()
    os.remove(os.path.join(env["XDG_CONFIG_HOME"], "sona", "console-menu.json"))
    env["FENRIR_OFF"] = "1"
    results, code = run([(None, "Start the Sona desktop, 1 of 12"), (esc, "To open this menu")])
    check(all(results) and "spd-say Start the Sona desktop, 1 of 12"
          in open(log).read(), "with Fenrir not running, the menu speaks for itself")
    del env["FENRIR_OFF"]
    with open(os.path.join(env["XDG_CONFIG_HOME"], "sona", "console-menu.json"), "w") as f:
        f.write('{"open": false}\n')
    results, code = run([(None, "To start the Sona desktop, type start-sona")])
    check(results[0] and code == 0 and "Up and Down" not in seen[0],
          "with the menu turned off, login only says the two lines")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona = os.path.abspath(sys.argv[1])
    repair = os.path.join(sona, "sona-tools", "sona-repair")
    check(os.path.isfile(repair), "sona-tools/sona-repair exists")

    scratch = tempfile.mkdtemp(prefix="sona-repair-test-")
    try:
        bindir = os.path.join(scratch, "bin")
        os.makedirs(bindir)
        log = os.path.join(scratch, "calls.log")

        common = f"""import os, sys
with open({log!r}, "a") as f:
    f.write(os.path.basename(sys.argv[0]) + " " + " ".join(sys.argv[1:]) + "\\n")
"""
        make_stub(bindir, "pactl", common + """
if sys.argv[1:] == ["get-default-sink"]:
    print("alsa_output.hdmi")
elif sys.argv[1:] == ["list", "sinks"]:
    print('''Sink #1
\tName: alsa_output.hdmi
\tDescription: HDMI Monitor Audio
\tMute: yes
\tVolume: front-left: 13107 /  20% / -41.94 dB
Sink #2
\tName: alsa_output.usb
\tDescription: USB Headphones
\tMute: no
\tVolume: front-left: 45875 /  70% / -9.29 dB
''')
elif sys.argv[1:] == ["list", "short", "sink-inputs"]:
    print("42\\t1\\t9\\tfloat32le\\tRUNNING")
""")
        make_stub(bindir, "systemctl", common + """
if "is-active" in sys.argv:
    print("inactive" if "fenrir.service" in sys.argv and os.environ.get("FENRIR_OFF") else "active")
""")
        make_stub(bindir, "sona-reader", common + """
if len(sys.argv) == 1:
    print("linda (running)")
else:
    print("Linda restarted.")
""")
        make_stub(bindir, "spd-say", common)
        make_stub(bindir, "nmcli", common + """
if "general" in sys.argv:
    print("connected")
elif "status" in sys.argv:
    print("wlan0:wifi:disconnected:--")
elif "list" in sys.argv:
    print("HomeNet:85:WPA2")
    # nmcli -t escapes a backslash and a colon inside a name.
    print(r"Back\\\\slash\\:Net:70:WPA2")
    print("Ends\\\\\\\\:50:--")
    print("GuestOpen:40:--")
    print("HomeNet:60:WPA2")
elif "connect" in sys.argv:
    if "--ask" in sys.argv:
        with open({log!r}, "a") as f:
            f.write("nmcli input " + sys.stdin.readline().strip() + "\\n")
    print("Device 'wlan0' successfully activated.")
""".replace("{log!r}", repr(log)))
        make_stub(bindir, "nixos-rebuild", common + """
print("Generation  Build-date           NixOS version")
print("42          2026-12-12 10:00:00  26.11 current")
print("41          2026-12-11 10:00:00  26.11")
""")
        make_stub(bindir, "sudo", common + """
print("Ran:", " ".join(sys.argv[1:]))
""")
        make_stub(bindir, "sona", common + """
if sys.argv[1:] == ["changes"]:
    print("Change 7, Monday 21 December, 14:05: Installed Firefox")
    print("Change 6, Sunday 20 December, 10:00: Turned on Bluetooth")
else:
    print("Sona Assist help code: 123456")
""")
        make_stub(bindir, "start-sona", common)

        # Put python3 dir after bindir so stubs win every single time
        py_dir = os.path.dirname(os.path.realpath(sys.executable))
        env = {
            "PATH": f"{bindir}:{py_dir}",
            "HOME": os.path.join(scratch, "home"),
            "XDG_RUNTIME_DIR": os.path.join(scratch, "run"),
            "DISPLAY": ":99",
            "LANG": "C.UTF-8",
        }
        os.makedirs(env["HOME"])
        os.makedirs(env["XDG_RUNTIME_DIR"])

        # Prove only stand-ins are found
        for tool in ("pactl", "systemctl", "sona-reader", "spd-say", "nmcli", "nixos-rebuild", "sudo", "sona"):
            found = shutil.which(tool, path=env["PATH"])
            check(found == os.path.join(bindir, tool), f"stand-in {tool} resolves to scratch bin")

        # 1. Status subcommand
        r = subprocess.run([sys.executable, repair, "status"], env=env, capture_output=True, text=True, timeout=15)
        check(r.returncode == 0
              and "Screen reader: linda (running)" in r.stdout
              and "HDMI Monitor Audio" in r.stdout
              and "Network: connected" in r.stdout,
              f"sona-repair status prints plain summary: {r.stdout.strip()!r}")

        # 2. Interactive menu:
        # 1 (restart speech) -> 2, 2 (pick USB Headphones) -> 3, 1, secret123 (join HomeNet)
        # -> 4, 1, yes (undo) -> 5, yes (start Sona Assist) -> 6 (status) -> 0 (exit)
        script_in = "\n".join([
            "1",
            "2", "2",
            "3", "1", "secret123",
            "4", "1", "yes",
            "4", "2", "42",
            "4", "2", "6", "yes",
            "5", "yes",
            "6",
            "0",
        ]) + "\n"
        r = subprocess.run([sys.executable, repair], input=script_in, env=env, capture_output=True, text=True, timeout=20)
        calls = open(log).read()
        check(r.returncode == 0, f"interactive menu exited cleanly (rc={r.returncode})")
        check("systemctl --user restart at-spi-dbus-bus.service" in calls, "action 1 restarts at-spi-dbus-bus")
        check("sona-reader restart" in calls, "action 1 restarts desktop screen reader")
        check("pactl set-default-sink alsa_output.usb" in calls and "pactl move-sink-input 42 alsa_output.usb" in calls,
              "action 2 switches default sink and moves running streams")
        check("spd-say -w Sound is now on USB Headphones." in calls, "action 2 speaks confirmation on chosen sink")
        check("nmcli --ask dev wifi connect HomeNet" in calls and "nmcli input secret123" in calls,
              "action 3 scans, deduplicates, and connects to HomeNet")
        check("password secret123" not in calls,
              "action 3 never puts the Wi-Fi password on nmcli's command line")
        check("sudo sona undo" in calls, "action 4 runs sudo sona undo after confirmation")
        check("Change 7, Monday 21 December, 14:05: Installed Firefox" in r.stdout,
              "action 4 lists Sona Manager's changes with their numbers")
        check("sudo sona revert 42" not in calls and "not one of the changes listed" in r.stdout,
              "action 4 refuses a NixOS generation number that is no change")
        check("sudo sona revert 6" in calls, "action 4 reverts a listed change by its number")
        check("sona gethelp" in calls, "action 5 starts Sona Assist after confirmation")
        check("Leaving Sona Repair Menu." in r.stdout, "option 0 exits cleanly")

        # 3. Check sona.nix loginShellInit mentions sona-repair
        sona_nix = open(os.path.join(sona, "sona.nix"), encoding="utf-8").read()
        check("sona-repair" in sona_nix, "sona.nix announces sona-repair on text consoles")
        # 4. Wi-Fi names with backslashes, and a hidden network typed by hand.
        open(log, "w").close()
        script_in = "\n".join([
            "3", "2", "pw2",
            "3", "3",
            "3", "h", "Hidden Cafe", "yes", "cafepw",
            "0",
        ]) + "\n"
        r = subprocess.run([sys.executable, repair], input=script_in, env=env, capture_output=True, text=True, timeout=20)
        calls = open(log).read()
        check("2. Back\\slash:Net (signal 70" in r.stdout and "3. Ends\\ (signal 50" in r.stdout,
              "Wi-Fi names with a backslash are shown as they are")
        check("nmcli --ask dev wifi connect Back\\slash:Net\n" in calls,
              "a name with a backslash and a colon is joined by its real name")
        check("nmcli dev wifi connect Ends\\\n" in calls,
              "an open network whose name ends in a backslash is joined")
        check("nmcli --ask dev wifi connect Hidden Cafe hidden yes" in calls
              and "nmcli input cafepw" in calls,
              "a name typed by hand is joined with hidden yes")
        check("connect HomeNet hidden" not in calls and "connect Back\\slash:Net hidden" not in calls,
              "networks picked from the scan are not marked hidden")

        # 5. The arrow keys, on a terminal (a pseudo terminal here), as after
        # logging in at a text console: sona-repair console.
        open(log, "w").close()
        arrows(repair, env, log, scratch)

        # 6. Sona on Arch: Undo goes back to a Snapper restore point (sona snapshots, then
        # sona undo NUMBER as root), and Sona Assist (NixOS only) is not offered.
        open(log, "w").close()
        make_stub(bindir, "sudo", common + """
if sys.argv[1:] == ["sona", "snapshots"]:
    print("12: 2026-12-20 10:00:00 before add steam")
    print("14: 2026-12-24 09:00:00 before Reset this computer")
else:
    print("Ran:", " ".join(sys.argv[1:]))
""")
        arch_env = dict(env, SONA_REPAIR_SYSTEM="arch")
        script_in = "\n".join(["4", "13", "4", "14", "yes", "5", "0"]) + "\n"
        r = subprocess.run([sys.executable, repair], input=script_in, env=arch_env,
                           capture_output=True, text=True, timeout=20)
        calls = open(log).read()
        check("4. Go back to a restore point" in r.stdout and "Sona Assist" not in r.stdout,
              "on Arch, 4 is the restore points and Sona Assist is not offered")
        check("Restore point 14, 2026-12-24 09:00:00 before Reset this computer" in r.stdout
              and r.stdout.index("Restore point 14") < r.stdout.index("Restore point 12"),
              "the restore points are listed, newest first")
        check("not one of the restore points listed" in r.stdout and "undo --confirmed 13" not in calls,
              "a number that is no restore point is refused")
        check("sudo sona undo --confirmed 14" in calls and "Restart the computer to go back" in r.stdout,
              "a listed restore point is chosen for the next start, after asking")
        check("sona gethelp" not in calls and "sona changes" not in calls,
              "on Arch, nothing of Sona Assist or Recent Changes is run")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if failures:
        print(f"\n{len(failures)} failed")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

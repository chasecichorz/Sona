# checks/console-menu-test.py: the Sona console menu (sona-tools/sona-repair
# console, opened from environment.loginShellInit in sona.nix), in a virtual
# machine nobody sees, with the real login and the real Fenrir.
#
#   - Logging in at the second text console opens the menu by itself, on
#     Start the Sona desktop, and Fenrir is heard reading it.
#   - Down goes to the next choice, Escape leaves it for a working prompt.
#   - "sudo -i" at that prompt is a login shell too, but it must give a
#     root prompt, not the menu again.
#
# Everything the machine's sound card plays while the menu opens is
# recorded into this build's result (1-console-menu.wav), so it can be
# listened to or turned into text afterwards:
#     nix build -L .#sona-console-menu-test --print-out-paths
#
# Run it with:   nix build -L .#sona-console-menu-test

import array
import os
import wave

# A recording with speech in it measures far above this; silence is zero.
HEARD = 0.002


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


start_all()
machine.wait_for_unit("multi-user.target", timeout=600)
machine.wait_for_unit("fenrir.service", timeout=120)

with subtest("logging in at a text console opens the menu, and Fenrir reads it"):
    # As a person does it: Control+Alt+F2 (chvt only if that did nothing).
    machine.send_key("ctrl-alt-f2")
    machine.sleep(2)
    if machine.succeed("cat /sys/class/tty/tty0/active").strip() != "tty2":
        print("Control+Alt+F2 did not change the screen; using chvt 2.")
        machine.succeed("chvt 2")
    machine.wait_until_tty_matches("2", "login: ", timeout=120)
    # Fenrir takes the keyboard when the text console comes up; keys typed
    # in that moment can be lost, so give it time, and type again if so.
    machine.sleep(5)
    for attempt in range(3):
        machine.send_chars("sona\n")
        try:
            machine.wait_until_tty_matches("2", "Password: ", timeout=30)
            break
        except Exception:
            print(f"attempt {attempt + 1}, the second text console shows:")
            print(machine.get_tty_text("2"))
    else:
        print(machine.execute("cat /sys/class/tty/tty0/active; "
                              "journalctl -b -u fenrir --no-pager -o cat | tail -40; "
                              "grep -E '^N:|^H:' /proc/bus/input/devices")[1])
        machine.execute("systemctl stop fenrir.service")
        machine.sleep(3)
        machine.send_chars("sona\n")
        machine.sleep(5)
        print("With Fenrir stopped, the second text console shows:")
        print(machine.get_tty_text("2"))
        raise Exception("the login never asked for the password")
    machine.sleep(2)
    heard = capture("1-console-menu.wav")
    machine.send_chars("sona\n")
    machine.wait_until_tty_matches("2", "Sona console menu", timeout=60)
    machine.wait_until_tty_matches("2", "Start the Sona desktop, 1 of ", timeout=30)
    machine.sleep(8)
    machine.send_key("down")
    machine.wait_until_tty_matches("2", "Restart desktop speech and accessibility bus, 2 of ")
    machine.sleep(6)
    loud = stop(heard)
    assert loud > HEARD, f"nothing was heard while the menu opened ({loud:.5f})"

with subtest("Escape leaves the menu for a prompt that works"):
    machine.send_key("esc")
    machine.wait_until_tty_matches("2", "To open this menu again")
    machine.sleep(1)
    machine.send_chars("echo PROMPT-$((6*7))\n")
    machine.wait_until_tty_matches("2", "PROMPT-42", timeout=30)

with subtest("sudo -i at the console gives a root prompt, not the menu"):
    # From an empty screen: the menu that was open before left its title
    # there, and since December 2026 its goodbye names it once more.
    machine.send_chars("clear\n")
    machine.sleep(2)
    assert "Sona console menu" not in machine.get_tty_text("2")
    machine.send_chars("sudo -i\n")
    machine.sleep(4)
    if "password for sona" in machine.get_tty_text("2"):
        machine.send_chars("sona\n")
        machine.sleep(4)
    machine.send_chars("echo ROOT-$((6*7))-$(id -u)\n")
    machine.wait_until_tty_matches("2", "ROOT-42-0", timeout=30)
    text = machine.get_tty_text("2")
    assert "Sona console menu" not in text, text
    machine.send_chars("exit\n")

print(machine.get_tty_text("2"))

# checks/i3-test.py: Sona with i3 and I38 (desktops.nix, i38.nix) chosen
# by the person who logs in, in a virtual machine nobody sees. It checks:
#
#   - The person's log in starts i3, not the Sona desktop.
#   - I38's settings were made for them at that first log in, with no
#     questions, and i3 runs with them.
#   - Linda is running (started through I38's autostart, dex).
#   - Linda really speaks when a window opens: recorded, measured, and
#     kept in this build's result (i3-reader.wav).
#   - Sona Manager knows i3 is installed and starts.
#   - I38's Alt+F1 menu finds the programs (Sona's patch
#     i38-menu-all-programs: NixOS has no /usr/share/applications), and
#     its search list has each of them once.
#
# Run it with:   nix build -L .#sona-i3-test

HEARD = 0.002

# Makes the list of I38's menu (scripts/menu.py) as Alt+F1 does, but stops
# before its window opens; then fills its search list into a stand-in.
MENU_COUNT = """
import os
src = open(os.path.expanduser("~/.config/i3/scripts/menu.py")).read()
ns = {"__name__": "count"}
exec(compile(src.split("\\nwindow = I38_Tab_Menu()")[0], "menu.py", "exec"), ns)
apps = ns["categoryApps"]["All Applications"]
class Rows(list):
    def clear(self):
        del self[:]
fake = type("Fake", (), {})()
fake.completionStore = Rows()
ns["I38_Tab_Menu"].populate_completion_store(fake)
print(len(apps), len(fake.completionStore))
print("\\n".join(sorted(apps)))
"""


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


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

with subtest("The person's log in starts i3 with I38"):
    machine.wait_for_unit("multi-user.target")
    machine.wait_for_x()
    machine.wait_for_file("/home/sona/.Xauthority")
    machine.succeed("xauth merge /home/sona/.Xauthority")
    machine.wait_until_succeeds("pgrep -u sona -x i3", timeout=240)
    machine.succeed("test -s /home/sona/.config/i3/config")
    machine.succeed("grep -q scripts/ /home/sona/.config/i3/config")
    print(machine.succeed("cat /home/sona/.local/state/sona/i3-setup.log || true"))
    machine.fail("pgrep -u sona -f 'bin/[.]?(sona-session|marco)'")
    print(machine.succeed(person("i3-msg -t get_version")))

with subtest("Sound works"):
    machine.wait_until_succeeds(person("pactl info"), timeout=120)

with subtest("The screen reader is running"):
    machine.wait_until_succeeds(person("linda -k"), timeout=240)
    said = machine.succeed(person("sona-reader"))
    print(said)
    assert "Linda" in said and "It is running" in said, said

with subtest("Sona Manager knows i3 is installed and starts"):
    out = machine.succeed(person("sona desktop"))
    print(out)
    assert "i3 with I38 starts" in out, out

with subtest("The Alt+F1 menu finds the programs, each once"):
    # With i3's own environment, which Alt+F1 passes on to the menu.
    machine.succeed("cat > /tmp/menu-count.py <<'EOF'\n" + MENU_COUNT + "EOF\n")
    i3 = machine.succeed("pgrep -u sona -x i3 | head -n 1").strip()
    out = machine.succeed(person(
        f"xargs -0 -a /proc/{i3}/environ sh -c "
        "'exec env -i \"$@\" python3 /tmp/menu-count.py' sh"))
    print(out)
    counts, *names = out.strip().splitlines()
    programs, rows = (int(n) for n in counts.split())
    assert programs >= 20, f"The Alt+F1 menu found only {programs} programs."
    assert "Sona Manager" in names, "The Alt+F1 menu has no Sona Manager."
    assert rows == programs, f"The menu's search list has {rows} rows for {programs} programs."

with subtest("The screen reader speaks when a window opens"):
    machine.sleep(10)
    record("i3-reader")
    machine.execute(person("sona gui --tab desktops") + " >/dev/null 2>&1 &")
    machine.wait_for_window("Sona Manager", timeout=120)
    machine.sleep(20)
    loud = heard("i3-reader")
    machine.screenshot("i3-sona-manager")
    reader_log = machine.succeed("tail -n 40 /home/sona/.local/state/linda/nvda.log || true")
    print(reader_log)
    assert loud > HEARD, f"A window opened in i3 and the screen reader said nothing ({loud})."

with subtest("Nothing that matters failed to start"):
    failed = machine.succeed("systemctl --failed --no-legend --plain | awk '{print $1}'").split()
    print("failed system units:", failed)
    for unit in failed:
        assert not any(word in unit for word in (
            "linda", "speech", "pipewire", "wireplumber", "display-manager",
            "home-manager", "NetworkManager", "sona")), f"{unit} failed to start."

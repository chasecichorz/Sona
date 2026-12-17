# checks/teamtalk-test.py: TeamTalk 5 (teamtalk.nix) on the Sona desktop,
# with Linda reading it, in a virtual machine nobody sees. A TeamTalk
# server from BearWare's SDK runs in the same machine.
#
#   - F2 opens "Connect to a Server", and Linda reads it.
#   - "Add new server" (Alt+A) opens the Add Server window with the
#     keyboard in "Entry name"; a name with a capital and a space and the
#     host can be typed, and "Save and Close" (Alt+S) saves them.
#   - The new server is read out in Saved Hosts, and Enter on it connects:
#     there is no Connect button (December 16, 2026: Dave Hunt could not
#     find how to add or connect, and this is how).
#
# Run it with:   nix build -L .#sona-teamtalk-test
import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def run(command, timeout=60):
    return machine.succeed(person(command), timeout=timeout)


def key(*keys):
    for k in keys:
        run(f"xdotool key --clearmodifiers {k}")
        time.sleep(0.4)


def mark():
    return int(machine.succeed(f"stat -c %s {LOG} 2>/dev/null || echo 0").strip() or 0)


def spoken(since):
    text = machine.succeed(f"tail -c +{since + 1} {LOG} 2>/dev/null || true")
    said = []
    for line in text.splitlines():
        if line.startswith("Speaking ["):
            said.extend(a or b for a, b in re.findall(
                r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", line))
    return " | ".join(said)


def said(since, *words, timeout=20):
    deadline = time.time() + timeout
    text = ""
    while time.time() < deadline:
        text = spoken(since)
        if text and all(w.lower() in text.lower() for w in words):
            return text
        time.sleep(0.5)
    raise AssertionError(f"Linda did not say {words}; it said: {text or 'nothing'}")


start_all()
machine.wait_for_x()
machine.wait_until_succeeds(person("linda -k"), timeout=300)
# From here on Linda writes down what it says: a second Linda, with
# --debug-logging, takes over from the first (inside the test machine).
machine.execute(person("linda --debug-logging") + " >/dev/null 2>&1 &")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=120)
machine.succeed("systemctl start tt5srv-test")
machine.wait_for_open_port(10333)

# Sona's welcome tour opens once, at a new account's first login, and
# takes the keyboard: close it first, as anyone would.
machine.wait_until_succeeds(person("xdotool search --name 'Sona tour'"), timeout=120)
run("xdotool search --name 'Sona tour' windowactivate --sync")
key("Escape")
machine.wait_until_fails(person("xdotool search --name 'Sona tour'"), timeout=30)

# TeamTalk past its first start, with no servers saved.
run("mkdir -p ~/.config/BearWare.dk && printf '[general_]\\nfirst-start=false\\nversion=5.6\\n' "
    "> ~/.config/BearWare.dk/TeamTalk5.ini")
m = mark()
machine.execute(person("teamtalk5") + " >/tmp/teamtalk.log 2>&1 &")
machine.wait_until_succeeds(person("xdotool search --name TeamTalk"), timeout=120)
said(m, "TeamTalk", timeout=60)
time.sleep(3)

m = mark()
key("F2")
print("F2:", said(m, "Connect to a Server", "Filter Servers"))

m = mark()
key("alt+a")
print("Add new server:", said(m, "Add Server", "Entry name"))
time.sleep(2)
m = mark()
run("xdotool type --delay 120 'Test server'")
said(m, "T", "space", "v")
key("Tab")
run("xdotool type --delay 120 '127.0.0.1'")
time.sleep(1)
m = mark()
key("alt+s")
print("Save and Close:", said(m, "Saved Hosts", "Test server"))
saved = run("cat ~/.config/BearWare.dk/TeamTalk5.ini")
assert "name=Test server" in saved and "hostaddr=127.0.0.1" in saved, saved

# The new entry is chosen in Saved Hosts; Enter connects.
m = mark()
key("Return")
machine.wait_until_succeeds("ss -tnp | grep ':10333 ' | grep -q teamtalk5", timeout=30)
print("Enter:", spoken(m))
print(machine.succeed("ss -tnp | grep 10333"))
machine.screenshot("teamtalk-connected")

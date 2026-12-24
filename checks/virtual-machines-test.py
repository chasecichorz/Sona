# checks/virtual-machines-test.py: Sona Virtual Machines on a whole Sona,
# in a virtual machine nobody sees.
#
# The machine is a Sona whose person installed Sona Virtual Machines in
# Sona Manager: sona-programs.json has it in "added", as "sona add
# sona-virtual-machines" writes it (flake.nix, sona-virtual-machines-test).
# The test checks that:
#   - Sona Manager knows it is installed, by Chase, and that it can be
#     removed again;
#   - what it needs is there (the USB helper), and nothing else (no system
#     libvirt);
#   - it makes and starts, as the person, a UEFI machine with Secure Boot
#     and a TPM, in the person's own libvirt session, with the firmware and
#     TPM emulator it brings;
#   - its window opens from the person's desktop and Linda reads it: the
#     window, the machine list, a machine in it, and Control+N's window.
#
#     env -u DISPLAY -u WAYLAND_DISPLAY nix build -L .#sona-virtual-machines-test
#
# Every check is tried even when one before it failed; the results are
# printed at the end, and the test fails if anything did.

import json
import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"
RESULTS = []


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def run(command, timeout=60):
    return machine.succeed(person(command), timeout=timeout)


def background(command):
    machine.execute(person(command) + " >/dev/null 2>&1 &")


def key(*keys):
    for k in keys:
        run(f"xdotool key --clearmodifiers {k}")
        time.sleep(0.5)


def mark():
    out = machine.succeed(f"stat -c %s {LOG} 2>/dev/null || echo 0").strip()
    return int(out or 0)


def spoken(since):
    text = machine.succeed(f"tail -c +{since + 1} {LOG} 2>/dev/null || true")
    said = []
    for line in text.splitlines():
        if line.startswith("Speaking ["):
            said.extend(re.findall(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", line))
    return " | ".join(a or b for a, b in said)


def said(since, *words, timeout=30):
    deadline = time.time() + timeout
    text = ""
    while time.time() < deadline:
        text = spoken(since)
        if text and all(w.lower() in text.lower() for w in words):
            return text
        time.sleep(0.5)
    missing = [w for w in words if w.lower() not in text.lower()]
    raise AssertionError(f"Linda did not say {missing or 'anything'}; it said: {text or 'nothing'}")


SHOTS = [0]


def check(name, fn):
    print(f"=== {name}", flush=True)
    try:
        detail = fn()
        RESULTS.append((name, True, detail or ""))
        print(f"PASS {name}: {detail or ''}", flush=True)
    except Exception as e:  # noqa: BLE001
        SHOTS[0] += 1
        shot = f"fail-{SHOTS[0]:02d}"
        try:
            machine.screenshot(shot)
        except Exception:  # noqa: BLE001
            pass
        RESULTS.append((name, False, f"{e} [picture {shot}.png]"))
        print(f"FAIL {name}: {e}", flush=True)


# ===================================================================

start_all()
machine.wait_for_unit("multi-user.target")
machine.wait_for_x()
machine.wait_until_succeeds("pgrep -u sona -f 'bin/[.]?sona-session'", timeout=180)
machine.wait_until_succeeds(person("linda -k"), timeout=240)
machine.wait_for_file("/home/sona/.Xauthority")
machine.succeed("xauth merge /home/sona/.Xauthority")
machine.wait_for_window("Sona tour", timeout=240)
time.sleep(15)
key("Escape")
time.sleep(3)


def manager_knows():
    programs = json.loads(machine.succeed("cat /etc/sona/programs.json"))["programs"]
    entry = next(p for p in programs if p["id"] == "sona-virtual-machines")
    assert entry["installed"] and entry["optional"] and entry["by"] == "Chase", entry
    assert entry["name"] == "Sona Virtual Machines", entry
    return f"installed, optional, by {entry['by']}: {entry['about'][:60]}..."


check("Sona Manager lists Sona Virtual Machines as installed, optional, by Chase", manager_knows)


def what_it_needs():
    # A wrapper with the one capability it needs (cap_fowner), not setuid.
    machine.succeed("test -x /run/wrappers/bin/spice-client-glib-usb-acl-helper")
    machine.fail("systemctl cat libvirtd.service")
    machine.fail("test -e /run/libvirt/libvirt-sock")
    return "the USB helper is set up; no system libvirt"


check("Installed, it brings the USB helper and no system libvirt", what_it_needs)

PYTHON = "$(dirname $(readlink -f $(command -v sona-virtual-machines)))/../libexec/sona-virtual-machines/python"
MAKE = """
import libvirt
from sonavm import machines
from sonavm import machinexml as mx
conn = machines.open_connection()
assert conn.getURI() == "qemu:///session", conn.getURI()
machines.keep_paths_alive(conn)
domain = machines.create_machine(conn, {"name": "Secure test", "memory": 512, "vcpus": 1, "size": 1,
                                        "os": "windows11", "firmware": "uefi-secure", "tpm": True})
machines.start(conn, domain)
assert machines.wait_for(lambda: machines.state(domain) == "Running", 60), machines.state(domain)
root = machines.inactive_xml(domain)
fw = mx.get_firmware(root)
# A second machine, powered off, so the list has two to go between.
machines.create_machine(conn, {"name": "Another test", "memory": 256, "vcpus": 1, "size": 1, "os": "linux"})
print("machines", sorted(d.name() for d in machines.managed(conn)))
print("state", machines.state(domain), "firmware", fw["firmware"], "tpm", fw["tpm"],
      "loader", root.findtext("os/loader"))
"""


def secure_machine():
    machine.succeed("cat > /tmp/svm-make.py <<'EOF'\n" + MAKE + "\nEOF\nchmod 644 /tmp/svm-make.py")
    out = run(f"{PYTHON} /tmp/svm-make.py", timeout=180)
    assert "state Running" in out and "firmware uefi-secure" in out and "tpm True" in out, out
    run("pgrep -u sona -f swtpm")
    return " ".join(out.strip().splitlines()[-2:])


check("As the person, a Windows 11 machine (UEFI, Secure Boot, TPM) starts in their own libvirt session",
      secure_machine)

# From here on Linda writes down what it says.
background("linda --debug-logging")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=120)
time.sleep(5)


def window_read():
    m = mark()
    background("sona-virtual-machines")
    machine.wait_for_window("^Sona Virtual Machines$", timeout=60)
    text = said(m, "Sona Virtual Machines", "Virtual machines")
    assert "vmctl" not in text.lower(), f"it talks about vmctl, which is not installed: {text}"
    return text[:300]


check("The window opens from the desktop, and Linda reads it", window_read)


def list_read():
    time.sleep(3)
    m = mark()
    key("Down")
    text = said(m, "Secure test")
    m = mark()
    key("Up")
    return text[:150] + " / " + said(m, "Another test")[:150]


check("Linda reads the machines in the list, by the arrow keys", list_read)


def new_window_read():
    m = mark()
    key("ctrl+n")
    text = said(m, "New virtual machine", "Name")
    key("Escape")
    time.sleep(2)
    return text[:300]


check("Control+N opens New virtual machine, and Linda reads it", new_window_read)


def quits():
    key("ctrl+q")
    machine.wait_until_fails(person("xdotool search --name '^Sona Virtual Machines$'"), timeout=30)
    # Its machine runs on in the person's session, as with VMware.
    run("pgrep -u sona -f 'guest=Secure test'")
    return "the window is closed; its machine runs on"


check("Control+Q quits, and the machine runs on", quits)

# ===================================================================

machine.copy_from_machine(LOG)
print("\n\n===== Sona Virtual Machines: results =====", flush=True)
failed = [r for r in RESULTS if not r[1]]
for name, passed, detail in RESULTS:
    print(f"{'PASS' if passed else 'FAIL'}: {name}", flush=True)
    if not passed or detail:
        print(f"      {detail[:400]}", flush=True)
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed.", flush=True)
assert not failed, f"{len(failed)} checks failed: " + "; ".join(n for n, _, _ in failed)

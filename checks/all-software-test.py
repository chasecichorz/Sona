# checks/all-software-test.py: Sona Manager's All Software category on NixOS, in a
# virtual machine nobody sees, with Linda reading it: it opens with every nixpkgs
# program listed, a search narrows it, Show switches to what is installed, and Enter
# says what a package needs.
#
#     nix build -L .#sona-all-software-test

import re
import time

LOG = "/home/sona/.local/state/linda/nvda.log"
RESULTS = []


def person(command):
    return "sona-test-as " + "'" + command.replace("'", "'\\''") + "'"


def run(command, timeout=60):
    return machine.succeed(person(command), timeout=timeout)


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


def said(since, pattern, timeout=60):
    deadline = time.time() + timeout
    text = ""
    while time.time() < deadline:
        text = spoken(since)
        if re.search(pattern, text, re.I):
            return text[-400:]
        time.sleep(0.5)
    raise AssertionError(f"Linda did not say {pattern!r}; it said: {text[-600:] or 'nothing'}")


def check(name, fn):
    print(f"=== {name}", flush=True)
    try:
        detail = fn()
        RESULTS.append((name, True))
        print(f"PASS {name}: {detail or ''}", flush=True)
    except Exception as e:  # noqa: BLE001
        shot = f"fail-{len(RESULTS):02d}"
        try:
            machine.screenshot(shot)
        except Exception:  # noqa: BLE001
            pass
        RESULTS.append((name, False))
        print(f"FAIL {name}: {e} [picture {shot}.png]", flush=True)
    time.sleep(1)


start_all()
machine.wait_for_unit("multi-user.target")
machine.wait_for_x()
machine.wait_until_succeeds(person("linda -k"), timeout=240)
machine.wait_for_file("/home/sona/.Xauthority")
machine.succeed("xauth merge /home/sona/.Xauthority")
machine.wait_for_window("Sona tour", timeout=240)
time.sleep(10)
key("Escape")
time.sleep(3)
machine.execute(person("linda --debug-logging") + " >/dev/null 2>&1 &")
machine.wait_until_succeeds(f"grep -q 'Speaking \\[' {LOG}", timeout=120)
time.sleep(8)


def opens_with_everything():
    m = mark()
    machine.execute(person("sona gui --tab all-software") + " >/dev/null 2>&1 &")
    machine.wait_for_window("Sona Manager", timeout=120)
    text = said(m, r"Show: Everything", timeout=90)
    # The list fills from this system's own nixpkgs (no internet here).
    deadline = time.time() + 300
    while time.time() < deadline and "Reading nixpkgs" in spoken(m) and not re.search(
            r"Error|could not|couldn't", spoken(m), re.I):
        if machine.execute(person("test -s ~/.cache/sona-manager/nixpkgs-all.json"))[0] == 0:
            break
        time.sleep(2)
    assert not re.search(r"Error", spoken(m)), spoken(m)[-400:]
    return text


check("All Software opens on Everything, and Linda says it", opens_with_everything)


def search_narrows():
    m = mark()
    key("Tab")  # from Show to the search box
    run("xdotool type --delay 60 'text editor'")
    key("Return")
    said(m, r"\d+ packages", timeout=180)
    # The first match gets the keyboard and is read: name, version, where from, what.
    return said(m, r"\d+ packages.*, nixpkgs: ", timeout=30)[-200:]


check("A search lists the matching packages, Linda says how many and reads the first", search_narrows)


def needs_window():
    m = mark()
    key("Return")       # on the row: what it needs
    text = said(m, r"Looking at what .* needs", timeout=60)
    # No internet in this machine: the cache can't be asked, and that is what is said.
    text = said(m, r"couldn't be reached|It needs", timeout=240)
    key("Escape")
    return text[-200:]


check("Enter on a package looks at what it needs (here: says the cache can't be reached)", needs_window)


def show_installed():
    # Sona Manager again, opened on All Software: Show has the keyboard.
    key("alt+F4")
    machine.wait_until_fails(person("xdotool search --name '^Sona Manager'"), timeout=60)
    m = mark()
    machine.execute(person("sona gui --tab all-software") + " >/dev/null 2>&1 &")
    said(m, r"Show: Everything", timeout=90)
    time.sleep(3)
    m = mark()
    key("alt+Down")
    time.sleep(1)
    key("Down", "Down", "Down", "Down", "Return")
    return said(m, r"Installed: all of it", timeout=60) and said(m, r"\d+ packages", timeout=60)[-200:]


check("Show switches to what is installed, and Linda says how many", show_installed)

failed = [n for n, ok in RESULTS if not ok]
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed.", flush=True)
assert not failed, f"failed: {failed}"

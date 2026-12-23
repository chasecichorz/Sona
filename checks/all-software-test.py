# checks/all-software-test.py: Sona Manager's All Software category on NixOS (the
# app store that took the place of Popular Software), in a virtual machine nobody
# sees, with Linda reading it: it opens on its Software categories, Games lists
# Sona's picks first and then nixpkgs' games, read from this system's own
# nixpkgs without the internet, a search narrows everything, Enter says what a
# program needs, and Installed: all of it lists what is installed.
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


def opens_on_categories():
    m = mark()
    machine.execute(person("sona gui --tab all-software") + " >/dev/null 2>&1 &")
    machine.wait_for_window("Sona Manager", timeout=120)
    said(m, r"All Software", timeout=90)
    m = mark()
    key("Tab")  # from the category's name to Software categories
    return said(m, r"Recommended: Sona's own picks", timeout=60)


check("All Software opens, and Tab reaches Software categories, on Recommended",
      opens_on_categories)


def browse_games():
    m = mark()
    # Recommended, Made by the Sona team, Included with Sona, Speech and voices,
    # Accessibility, Sound and Music, Video, Internet, Chat and calls, Games.
    for _ in range(9):
        key("Down")
    said(m, r"Games", timeout=30)
    m = mark()
    key("Return")
    # The first time, nixpkgs is read from this system's own copy (no internet
    # here) and where each program belongs is worked out.
    deadline = time.time() + 400
    while time.time() < deadline and not re.search(r"\d+ programs", spoken(m)):
        assert not re.search(r"Error", spoken(m)), spoken(m)[-400:]
        time.sleep(2)
    text = said(m, r"\d+ programs", timeout=30)
    # The first is one of Sona's picks, marked Recommended, read when it gets the keyboard.
    return said(m, r"\d+ programs.*Recommended", timeout=30)[-300:] or text


check("Down to Games, Enter: how many is said, and the first, a pick of Sona's, is read",
      browse_games)


def search_narrows():
    m = mark()
    key("ctrl+f")
    run("xdotool type --delay 60 'text editor'")
    key("Return")
    said(m, r"\d+ programs", timeout=180)
    # The first match gets the keyboard and is read: name, version, where from, what.
    # (Sona's picks come first: here nano, part of Sona.)
    return said(m, r"\d+ programs.*(, nixpkgs|, Sona|part of Sona|Recommended)",
                timeout=30)[-200:]


check("A search lists the matching programs, Linda says how many and reads the first",
      search_narrows)


def needs_window():
    m = mark()
    key("Return")       # on the row: what it needs
    text = said(m, r"Looking at what .* needs", timeout=60)
    # No internet in this machine: the cache can't be asked, and that is what is said.
    text = said(m, r"couldn't be reached|It needs|one of Sona's own|part of Sona", timeout=240)
    key("Escape")
    return text[-200:]


check("Enter on a program looks at what it needs (here: says the cache can't be reached)",
      needs_window)


def show_installed():
    # Sona Manager again, opened on All Software.
    key("alt+F4")
    machine.wait_until_fails(person("xdotool search --name '^Sona Manager'"), timeout=60)
    m = mark()
    machine.execute(person("sona gui --tab all-software") + " >/dev/null 2>&1 &")
    said(m, r"All Software", timeout=90)
    time.sleep(3)
    key("Tab")
    m = mark()
    # The 20 categories, then Everything, the libraries, Sona's programs and
    # Flathub: the 26th line is what is installed.
    for _ in range(25):
        key("Down")
    said(m, r"Installed: all of it", timeout=60)
    m = mark()
    key("Return")
    return said(m, r"\d+ programs", timeout=120)[-200:]


check("Down to Installed: all of it, Enter: Linda says how many", show_installed)

failed = [n for n, ok in RESULTS if not ok]
print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed.", flush=True)
assert not failed, f"failed: {failed}"

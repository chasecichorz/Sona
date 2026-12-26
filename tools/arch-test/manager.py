#!/usr/bin/env python3
"""On a hidden test machine only (tools/test-arch.py; agent.sh runs it as the person who is
logged in). Uses Sona Manager in the Sona desktop the way a person with Linda does: keys typed
into the machine's own X server, and what has the keyboard read from the accessibility bus.

    manager.py check   Control+Alt+H opens Sona Manager on Get Support. Alt and a category's
                       letter go to Updates, Speech, Installed Programs and System, and Tab
                       goes into each. In All Software the first line gets the lists of Arch's
                       programs, which a computer fresh from the disc does not have. Then, in
                       Updates: Check for updates, Install now, the password in the password
                       window, and the update's own result.
    manager.py check apps-first
                       the same, but in Updates first the update (which a Sona Manager from
                       before December 24, 2026 stops), then Update apps now, with the
                       password, and a wait for what it brought (sona-manager-catch-up) to
                       finish; then the update again.
    manager.py after   the same start, then Check for updates must say that there is nothing
                       left to install.
    manager.py drives  (--drives) Disk Space, Drives: the drive with photos on it is used as it
                       is, with Use this drive as it is, and the empty drive is erased and
                       formatted as ext4 with Erase and format (the first question, the name, the
                       word erase), then opened at every start. SONA_TEST_DATA and
                       SONA_TEST_BLANK name the two drives.
    manager.py drives-after  after a restart: Drives says both open at every start, and Stop
                       opening it at start stops the second one.

Prints "manager: PASS ..." or "manager: FAIL ..." for each step, and "manager: MARK NAME" when
a step starts, which the test uses to find what Linda said during it. Exits 1 when a step
failed. SONA_TEST_PASSWORD is the test account's password (made up by the test).
"""
import os
import sys
import time

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib  # noqa: E402

# X key codes of a US keyboard (evdev): the keys this test types.
KEYS = {"control": 37, "alt": 64, "shift": 50, "tab": 23, "return": 36, "escape": 9,
        "space": 65, "f4": 70, "a": 38, "e": 26, "h": 43, "i": 31, "k": 45, "l": 46, "n": 57,
        "t": 28, "y": 29, "d": 40, "down": 116, "up": 111, "home": 110}
MODIFIERS = ("control", "alt", "shift")
failures = []
focus = {"now": None}


def say(*words):
    print("manager:", *words, flush=True)


def check(ok, what, detail=""):
    say(("PASS: " if ok else "FAIL: ") + what + (f" ({detail})" if detail else ""))
    if not ok:
        failures.append(what)
    return ok


def pump(seconds):
    """Let the accessibility bus's events in for this long."""
    context = GLib.MainContext.default()
    end = time.time() + seconds
    while time.time() < end:
        while context.pending():
            context.iteration(False)
        time.sleep(0.05)


def on_focus(event):
    if event.detail1 == 1:
        focus["now"] = event.source


def press(combo):
    """Types a key, with modifiers held: press("control+alt+h")."""
    names = combo.lower().split("+")
    held = [n for n in names if n in MODIFIERS]
    for name in held:
        Atspi.generate_keyboard_event(KEYS[name], None, Atspi.KeySynthType.PRESS)
        time.sleep(0.05)
    for name in names:
        if name not in MODIFIERS:
            Atspi.generate_keyboard_event(KEYS[name], None, Atspi.KeySynthType.PRESSRELEASE)
            time.sleep(0.05)
    for name in reversed(held):
        Atspi.generate_keyboard_event(KEYS[name], None, Atspi.KeySynthType.RELEASE)
        time.sleep(0.05)


def info(node, what):
    try:
        return getattr(node, "get_" + what)() or ""
    except Exception:  # noqa: BLE001 (a window that went away)
        return ""


def window_of(node):
    """The window (frame, dialog or alert) a node is in."""
    for _ in range(60):
        if node is None:
            return None
        if info(node, "role") in (Atspi.Role.FRAME, Atspi.Role.DIALOG, Atspi.Role.ALERT, Atspi.Role.WINDOW):
            return node
        node = info(node, "parent") or None
    return None


def describe(node):
    if node is None:
        return "nothing"
    parent = info(node, "parent") or None
    window = window_of(node)
    return " | ".join([info(node, "role_name"), info(node, "name"),
                       info(parent, "role_name") if parent else "", info(parent, "name") if parent else "",
                       "in " + (info(window, "name") if window else "?")])


def texts(node, depth=0):
    """The words of a small window (a dialog): its labels and its own name."""
    if node is None or depth > 12:
        return []
    found = []
    if info(node, "role") in (Atspi.Role.LABEL, Atspi.Role.STATIC, Atspi.Role.ALERT, Atspi.Role.DIALOG):
        found += [t for t in (info(node, "name"), info(node, "description")) if t]
    try:
        count = node.get_child_count()
    except Exception:  # noqa: BLE001
        return found
    for i in range(min(count, 40)):
        try:
            found += texts(node.get_child_at_index(i), depth + 1)
        except Exception:  # noqa: BLE001
            pass
    return found


def wait_focus(test, seconds):
    """Waits until what has the keyboard passes test(node); returns it, or None."""
    end = time.time() + seconds
    while time.time() < end:
        pump(0.3)
        node = focus["now"]
        if node is not None:
            try:
                if test(node):
                    return node
            except Exception:  # noqa: BLE001
                pass
    return None


def in_manager(node):
    window = window_of(node)
    return window is not None and info(window, "name") == "Sona Manager"


def category(node, name):
    parent = info(node, "parent") or None
    return (in_manager(node) and info(node, "name") == name and parent is not None
            and info(parent, "name") == "Categories")


def mark(name):
    say("MARK " + name)


def go(letter, name):
    """Alt and the category's letter, then Tab into it: returns what has the keyboard then."""
    mark(name)
    press("alt+" + letter)
    node = wait_focus(lambda n: category(n, name), 10)
    if not check(node is not None, f"Alt+{letter.upper()} went to {name}", describe(focus["now"])):
        return None
    pump(2)
    press("tab")
    node = wait_focus(lambda n: in_manager(n) and info(info(n, "parent"), "name") != "Categories"
                      and not category(n, name), 10)
    check(node is not None, f"Tab went into {name}", describe(focus["now"]))
    pump(3)
    return node


def rows(node):
    """How many rows the list a node is in (or is) has."""
    for candidate in (node, info(node, "parent") or None):
        if candidate is not None and info(candidate, "role") in (
                Atspi.Role.LIST, Atspi.Role.LIST_BOX, Atspi.Role.TABLE, Atspi.Role.TREE_TABLE, Atspi.Role.TREE):
            try:
                return candidate.get_child_count()
            except Exception:  # noqa: BLE001
                return 0
    return 0


def in_list(node, name):
    """True when a node is the list called name, or one of its rows."""
    return any(c is not None and info(c, "name") == name and info(c, "role") in (
        Atspi.Role.LIST, Atspi.Role.LIST_BOX, Atspi.Role.TABLE, Atspi.Role.TREE_TABLE, Atspi.Role.TREE)
        for c in (node, info(node, "parent") or None))


def tab_to(name, most):
    """Tab, up to most times, until the list called name has the keyboard."""
    for _ in range(most):
        press("tab")
        node = wait_focus(lambda n: in_list(n, name), 3)
        if node is not None:
            pump(2)
            return node
    return None


def dialog_words(node):
    window = window_of(node)
    if window is None or info(window, "role") not in (Atspi.Role.DIALOG, Atspi.Role.ALERT):
        return None
    return " ".join(texts(window))


def wait_dialog(seconds, words=None):
    """Waits for a dialog to have the keyboard; returns its words (or None)."""
    end = time.time() + seconds
    while time.time() < end:
        node = wait_focus(lambda n: dialog_words(n) is not None, min(30, max(1, end - time.time())))
        if node is not None:
            said = dialog_words(node)
            if said and (words is None or any(w in said.lower() for w in words)):
                return said
    return None


def open_manager():
    mark("support")
    press("control+alt+h")
    node = wait_focus(lambda n: category(n, "Get Support"), 60)
    check(node is not None, "Control+Alt+H opened Sona Manager on Get Support", describe(focus["now"]))
    pump(3)
    return node is not None


def check_for_updates():
    """Updates, Tab, Check for updates: returns the words of the dialog that answers."""
    node = go("t", "Updates")
    if node is None or not check(info(node, "name") == "Check for updates",
                                 "the first button in Updates is Check for updates", describe(node)):
        return None
    mark("check-for-updates")
    press("space")
    said = wait_dialog(600)
    check(said is not None, "Check for updates answered", said or describe(focus["now"]))
    # Time for Linda to read the answer before a key cuts her off.
    pump(6)
    return said


def update_password():
    """The password window (pkexec, through the Sona desktop's own password window)."""
    node = wait_focus(lambda n: info(n, "role") == Atspi.Role.PASSWORD_TEXT, 90)
    if node is not None:
        check(True, "the password window has the keyboard", describe(node))
        mark("password")
        Atspi.generate_keyboard_event(0, os.environ.get("SONA_TEST_PASSWORD", ""), Atspi.KeySynthType.STRING)
        pump(1)
        press("return")
    else:
        say("no password window came (the account may need none):", describe(focus["now"]))


CATCH_UP_LOG = "/var/log/sona-manager-catch-up.log"
CATCH_UP_END = ("up to date:", "nothing to do", "left as it is", "left for the full update",
                "did not install", "could not", "no newer", "still busy")
UPDATE_END = ["update completed", "error", "failed", "didn't", "not accepted", "nothing changed"]


def catch_up_last():
    try:
        with open(CATCH_UP_LOG) as f:
            return (f.read().strip().splitlines() or [""])[-1]
    except OSError:
        return ""


def all_software():
    """All Software on a computer fresh from the disc. Without the lists of Arch's programs, its
    first line gets them, and none of Sona's picks may be said to be missing: until December 26,
    2026 all of them were. When the computer has its lists already, there is no such line."""
    node = go("l", "All Software")
    if node is None:
        return
    fresh = not os.path.exists("/var/lib/pacman/sync/core.db")
    say("this computer", "has no lists of Arch's programs yet" if fresh else "has the lists of Arch's programs")
    node = tab_to("Programs", 3)
    if not check(node is not None and rows(node) > 5, "Tab goes to All Software's programs", describe(focus["now"])):
        return
    line = "Get the lists of Arch's programs"
    if fresh:
        check(info(node, "name").startswith(line), "its first line gets the missing lists", describe(node))
        press("down")
        pick = wait_focus(lambda n: in_list(n, "Programs") and not info(n, "name").startswith(line), 5)
        check(pick is not None and "not available" not in info(pick, "name"),
              "without the lists, no pick of Sona's is said to be missing", describe(focus["now"]))
        pump(6)
        press("home")
        wait_focus(lambda n: info(n, "name").startswith(line), 5)
        mark("get-lists")
        press("return")
        update_password()
        said = wait_dialog(300, ["lists of programs", "couldn't", "error", "not accepted"])
        mark("lists-there")
        check(said is not None and "has the lists of programs" in said, "Enter on it got them",
              said or describe(focus["now"]))
        check(os.path.exists("/var/lib/pacman/sync/core.db"), "and they are on the disk")
        pump(7)
        press("return")
        pump(5)
    first = wait_focus(lambda n: in_list(n, "Programs"), 10)
    check(first is not None and not info(first, "name").startswith(line) and rows(first) > 50,
          "with the lists, Sona's picks are there and that line is gone",
          f"{rows(first) if first is not None else 0} rows; {describe(focus['now'])}")


def update_apps_first():
    """What a person with a Sona Manager from before December 24, 2026 does: the update first
    (that Sona Manager stops it at Arch's sdl2-compat), then Updates, Tab to Update apps now,
    the password, and a wait for what it brought (sona-manager-catch-up) to end."""
    said = check_for_updates()
    if said is None:
        return
    if "updates are available" in said.lower():
        # The full update also fetches every repository's list, which a computer fresh from
        # the disc does not have yet; Update apps now needs them.
        mark("first-update")
        press("alt+i")
        update_password()
        said = wait_dialog(6000, UPDATE_END)
        say("the first update said:", said or describe(focus["now"]))
        pump(8)
        press("return")
        pump(3)
    else:
        press("return")
        pump(3)
    node = go("t", "Updates")
    if node is None:
        return
    press("tab")
    node = wait_focus(lambda n: info(n, "name") == "Update apps now", 5)
    if not check(node is not None, "Tab from Check for updates goes to Update apps now",
                 describe(focus["now"])):
        return
    mark("update-apps")
    press("space")
    update_password()
    # Update apps now answers in Sona Manager's Log (not a dialog), which the accessibility bus
    # did not show here, so the catch-up's own log says when it is over: it starts while the
    # apps are updated. Linda's reading of its notice is checked by test-arch.py.
    end, last = time.time() + 1800, ""
    while time.time() < end:
        pump(5)
        last = catch_up_last()
        if any(w in last for w in CATCH_UP_END):
            break
    mark("caught-up")
    check("up to date:" in last, "Sona Manager caught up after Update apps now", last or "(no catch-up log)")
    # Time for the desktop to read the catch-up's notice aloud.
    pump(20)
    mark("notice")


def update():
    said = check_for_updates()
    if said is None:
        return
    if "up to date" in said.lower():
        check(False, "updates were found", "the disc is as new as the repositories, so there was "
                     "nothing to update: " + said)
        press("return")
        return
    if not check("updates are available" in said.lower(), "updates were found", said):
        return
    mark("install-now")
    press("alt+i")
    update_password()
    mark("updating")
    started = time.time()
    said = wait_dialog(6000, UPDATE_END)
    minutes = round((time.time() - started) / 60)
    if said is None:
        check(False, "the update finished within 100 minutes", describe(focus["now"]))
        return
    mark("update-done")
    check("update completed" in said.lower() and not said.lower().startswith("error"),
          f"Sona Manager's update said it was done, after {minutes} minutes", said)
    pump(8)
    press("return")
    pump(3)


def password(words):
    """Types the password when the password window comes (pkexec), or goes on when the
    answer comes first (the password was kept from a moment ago): a dialog with one of words,
    not the question just answered, which may still have the keyboard for a moment."""
    def ready(n):
        if info(n, "role") == Atspi.Role.PASSWORD_TEXT:
            return True
        said = dialog_words(n)
        return (said is not None and info(window_of(n), "name") not in ("Drives", "Sona Manager")
                and any(w in said.lower() for w in words))
    node = wait_focus(ready, 90)
    if node is not None and info(node, "role") == Atspi.Role.PASSWORD_TEXT:
        mark("password")
        Atspi.generate_keyboard_event(0, os.environ.get("SONA_TEST_PASSWORD", ""), Atspi.KeySynthType.STRING)
        pump(1)
        press("return")


def type_text(text):
    Atspi.generate_keyboard_event(0, text, Atspi.KeySynthType.STRING)
    pump(1)


def named(name):
    return lambda n: info(n, "name") == name


def tab_until(name, most=16):
    """Tab until the control called name has the keyboard."""
    for _ in range(most):
        if focus["now"] is not None and info(focus["now"], "name") == name:
            return focus["now"]
        press("tab")
        pump(0.6)
    return focus["now"] if info(focus["now"], "name") == name else None


def row_where(test, most=20):
    """Back to the list of drives and to its first row (Shift+Tab, Home), then Down until a
    row passes test. Each key waits for its focus event: after the password window and a
    result dialog they came late, and the rows read were the ones before. Returns the row,
    or None, and the rows it read."""
    for _ in range(9):
        if in_list(focus["now"], "Drives"):
            break
        press("shift+tab")
        wait_focus(lambda n: in_list(n, "Drives"), 3)
    press("home")
    wait_focus(lambda n: in_list(n, "Drives"), 3)
    pump(1.5)
    seen = []
    for _ in range(most):
        name = info(focus["now"], "name")
        seen.append(name)
        if test(name):
            return focus["now"], seen
        press("down")
        if wait_focus(lambda n: info(n, "name") != name, 4) is None:
            break  # the last row
        pump(0.3)
    return None, seen


def answer(seconds, words):
    """The dialog that answers (a question or a result: not the Drives window itself, whose
    own words say "erase" and "every start"), once Linda has had time to read it; None if
    none came."""
    end = time.time() + seconds
    while time.time() < end:
        node = wait_focus(lambda n: dialog_words(n) is not None
                          and info(window_of(n), "name") not in ("Drives", "Sona Manager"),
                          min(30, max(1, end - time.time())))
        if node is not None:
            said = dialog_words(node)
            if said and any(w in said.lower() for w in words):
                pump(7)
                return said
    return None


def open_drives():
    node = go("d", "Disk Space")
    if node is None:
        return False
    if not check(tab_until("Drives: use, check, repair or format...") is not None,
                 "Tab reaches Drives: use, check, repair or format", describe(focus["now"])):
        return False
    mark("drives")
    press("space")
    node = wait_focus(lambda n: in_list(n, "Drives"), 30)
    check(node is not None, "the Drives window opens on its list", describe(focus["now"]))
    pump(5)
    return node is not None


def drives():
    data, blank = (os.path.basename(os.environ.get(k, "")) for k in ("SONA_TEST_DATA", "SONA_TEST_BLANK"))
    if not open_drives():
        return
    said = []
    press("home")
    pump(1)
    for _ in range(14):
        said.append(info(focus["now"], "name"))
        press("down")
        pump(0.7)
    said = list(dict.fromkeys(said))
    say("rows: " + " / ".join(said))
    check(any("This computer runs from it." in r for r in said), "the drive the computer runs from says so")
    check(any(r.startswith(f"{data}1 on ") and "named Photos" in r and "not open" in r for r in said),
          "the drive with photos is listed with its part, its file system and name, not open")
    check(any(f" {blank}, " in r and "Empty" in r for r in said), "the empty drive says it is empty")

    mark("use-as-is")
    row, seen = row_where(lambda r: r.startswith(f"{data}1 on "))
    if not check(row is not None, "the photos part is selected", " / ".join(seen)):
        return
    check(tab_until("Use this drive as it is...") is not None, "Tab reaches Use this drive as it is")
    press("space")
    node = wait_focus(named("Folder name, in /media"), 20)
    check(node is not None, "Use this drive as it is asks the folder's name", describe(focus["now"]))
    pump(6)
    press("return")
    password(["opens at every start", "error", "couldn't", "didn't"])
    said = answer(600, ["opens at every start", "error", "couldn't", "didn't"])
    check(said is not None and "Photos opens at every start now" in said,
          "Use this drive as it is opened it, in /media/Photos", said or describe(focus["now"]))
    press("return")
    pump(2)

    mark("erase")
    row, seen = row_where(lambda r: r.startswith("Drive inside the computer:") and f" {blank}, " in r)
    if not check(row is not None, "the empty drive is selected", " / ".join(seen)):
        return
    check(tab_until("Erase and format the selected drive...") is not None,
          "Tab reaches Erase and format the selected drive")
    press("space")
    password(["erase", "error"])
    said = answer(300, ["erase", "error"])
    check(said is not None and "Everything on it is erased, for good" in said,
          "Erase and format says what is on the drive, and asks", said or describe(focus["now"]))
    press("alt+y")
    check(wait_focus(named("Search"), 20) is not None, "it asks which file system", describe(focus["now"]))
    type_text("ext4")
    press("return")
    pump(1)
    press("return")
    check(wait_focus(named("Name for the drive"), 20) is not None, "then the drive's name",
          describe(focus["now"]))
    press("control+a")
    type_text("Music")
    press("return")
    check(wait_focus(named("Type the word erase to erase it"), 20) is not None,
          "then the word erase, after the last warning", describe(focus["now"]))
    mark("last-warning")
    pump(9)
    type_text("erase")
    press("return")
    password(["open it at every start", "error", "didn't"])
    said = answer(600, ["open it at every start", "error", "didn't"])
    check(said is not None and "Everything that was on it is gone" in said,
          "the drive is erased and formatted, and it offers to open it at every start",
          said or describe(focus["now"]))
    press("alt+y")
    password(["opens at every start", "error", "couldn't", "didn't"])
    said = answer(600, ["opens at every start", "error", "couldn't", "didn't"])
    check(said is not None and "Music opens at every start now" in said,
          "the new drive opens at every start, in /media/Music", said or describe(focus["now"]))
    press("return")
    pump(2)
    press("escape")
    pump(2)


def drives_after():
    blank = os.path.basename(os.environ.get("SONA_TEST_BLANK", ""))
    if not open_drives():
        return
    said = []
    press("home")
    pump(1)
    for _ in range(14):
        said.append(info(focus["now"], "name"))
        press("down")
        pump(0.7)
    said = list(dict.fromkeys(said))
    say("rows: " + " / ".join(said))
    for name in ("Photos", "Music"):
        check(any(f"named {name}" in r and f"open at /media/{name}" in r
                  and "opens at every start, set up by Sona Manager" in r for r in said),
              f"after the restart, {name} is open, and opens at every start")
    mark("stop")
    row, seen = row_where(lambda r: r.startswith(f"{blank}1 on "))
    if not check(row is not None, "the Music part is selected", " / ".join(seen)):
        return
    check(tab_until("Stop opening it at start") is not None, "Tab reaches Stop opening it at start")
    press("space")
    said = answer(30, ["stop opening"])
    check(said is not None, "Stop opening it at start asks first", said or describe(focus["now"]))
    press("alt+y")
    password(["open at start", "error", "didn't"])
    said = answer(600, ["open at start", "error", "didn't"])
    check(said is not None and "Music doesn't open at start any more" in said,
          "Stop opening it at start stopped it", said or describe(focus["now"]))
    press("return")
    pump(2)
    press("escape")
    pump(2)


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "check"
    listener = Atspi.EventListener.new(on_focus)
    listener.register("object:state-changed:focused")
    pump(2)
    if not open_manager():
        say("what has the keyboard:", describe(focus["now"]))
        return 1
    if phase == "drives":
        drives()
    elif phase == "drives-after":
        drives_after()
    elif phase == "check":
        node = go("e", "Speech")
        if node is not None:
            check(rows(node) > 0 or info(node, "name") != "", "Speech has something to choose",
                  f"{rows(node)} rows; {describe(node)}")
        node = go("i", "Installed Programs")
        if node is not None:
            # The search box, the two check boxes, then the list.
            node = tab_to("Installed programs", 4)
            check(node is not None and rows(node) > 5, "Installed Programs lists the installed programs",
                  f"{rows(node) if node is not None else 0} rows; {describe(focus['now'])}")
        node = go("y", "System")
        if node is not None:
            check(in_list(node, "System settings") and rows(node) > 0, "System lists this computer's settings",
                  f"{rows(node)} rows; {describe(node)}")
        all_software()
        if "apps-first" in sys.argv[2:]:
            update_apps_first()
        update()
    else:
        said = check_for_updates()
        if said is not None:
            if "updates are available" in said.lower():
                # Something new was published while the test ran: that is not a fault.
                say("note: more updates came out during the test:", said)
                press("alt+n")
            else:
                check("up to date" in said.lower(), "after the update, nothing is left to install", said)
                press("return")
    pump(3)
    mark("end")
    say("done:", "all passed" if not failures else "failed: " + "; ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

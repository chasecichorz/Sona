#!/usr/bin/env python3
"""On the test VM only: goes through Sona's installer (Calamares) the way a screen reader user
would, through the accessibility bus: Next on each page, "Erase disk", the person's name and
password, Install, then waits until it is done. Prints each step (to the serial console).
Exits 0 when Calamares says it is done, 1 when something is not found or it failed.

tools/test-arch.py puts it on its SONATEST drive, and run.sh starts it on the live disc. It
came from the Arch packaging's own install test (tools/iso-test there), unchanged.
"""
from pathlib import Path
import sys
import time

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi  # noqa: E402

NAME, LOGIN, PASSWORD = "Test Person", "tester", "sonatest1"


def say(*a):
    print("drive:", *a, flush=True)


def walk(node, depth=0):
    if node is None or depth > 40:
        return
    yield node
    try:
        n = node.get_child_count()
    except Exception:
        return
    for i in range(n):
        try:
            c = node.get_child_at_index(i)
        except Exception:
            continue
        yield from walk(c, depth + 1)


def showing(node):
    try:
        st = node.get_state_set()
        return st.contains(Atspi.StateType.SHOWING) and st.contains(Atspi.StateType.VISIBLE)
    except Exception:
        return False


def name(node):
    try:
        return (node.get_name() or "").replace("&", "")
    except Exception:
        return ""


def role(node):
    try:
        return node.get_role()
    except Exception:
        return None


def calamares():
    desk = Atspi.get_desktop(0)
    for i in range(desk.get_child_count()):
        app = desk.get_child_at_index(i)
        if app is not None and "calamares" in name(app).lower():
            return app
    return None


def texts(app):
    return [name(n) for n in walk(app) if showing(n) and role(n) in (Atspi.Role.LABEL, Atspi.Role.STATIC) and name(n)]


def button(app, words):
    for n in walk(app):
        if role(n) == Atspi.Role.PUSH_BUTTON and showing(n):
            nm = name(n).lower()
            if any(nm.startswith(w) for w in words):
                try:
                    if n.get_state_set().contains(Atspi.StateType.ENABLED):
                        return n
                except Exception:
                    pass
    return None


def press(n):
    act = n.get_action_iface() if hasattr(n, "get_action_iface") else n
    try:
        Atspi.Action.do_action(act, 0)
    except Exception:
        n.do_action(0)


def wait_app(limit=120):
    end = time.time() + limit
    while time.time() < end:
        a = calamares()
        if a is not None and button(a, ("next",)):
            return a
        time.sleep(2)
    return None


app = wait_app()
if app is None:
    desk = Atspi.get_desktop(0)
    say("applications on the bus: " + ", ".join(name(desk.get_child_at_index(i)) for i in range(desk.get_child_count())))
    say("FAIL: no Calamares window with a Next button on the accessibility bus")
    sys.exit(1)
say("Calamares is on the accessibility bus")

filled = False
for step in range(40):
    page = " | ".join(t for t in texts(app) if len(t) < 90)[:400]
    say(f"page {step}: {page}")
    low = page.lower()
    # The partition page: choose "Erase disk".
    for n in walk(app):
        if role(n) == Atspi.Role.RADIO_BUTTON and showing(n) and "erase" in name(n).lower():
            try:
                if not n.get_state_set().contains(Atspi.StateType.CHECKED):
                    press(n)
                    say("chose: " + name(n))
                    time.sleep(2)
            except Exception:
                pass
    # The users page: name, login, computer name, password twice.
    entries = [n for n in walk(app) if showing(n) and role(n) in (Atspi.Role.TEXT, Atspi.Role.ENTRY, Atspi.Role.PASSWORD_TEXT)]
    pw = [n for n in entries if role(n) == Atspi.Role.PASSWORD_TEXT]
    if len(pw) >= 2 and not filled:
        plain = [n for n in entries if role(n) != Atspi.Role.PASSWORD_TEXT]
        values = [NAME, LOGIN, "sona-test"]
        # Typed, key by key: Calamares only takes what is typed (textEdited), not text set
        # from outside.
        def typein(n, v):
            Atspi.Component.grab_focus(n)
            time.sleep(0.5)
            Atspi.EditableText.set_text_contents(n, "")
            Atspi.generate_keyboard_event(0, v, Atspi.KeySynthType.STRING)
            time.sleep(0.8)
        for n, v in zip(plain, values):
            typein(n, v)
        for n in pw[:2]:
            typein(n, PASSWORD)
        # Check the installer offers a choice, even on a default install.
        boxes = [n for n in walk(app) if showing(n) and role(n) == Atspi.Role.CHECK_BOX
                 and "log in automatically" in name(n).lower()]
        if len(boxes) != 1 or not boxes[0].get_state_set().contains(Atspi.StateType.CHECKED):
            say("FAIL: expected a checked automatic login option")
            sys.exit(1)
        if Path("/run/sonatest/password-login").is_file():
            press(boxes[0])
            time.sleep(1)
            if boxes[0].get_state_set().contains(Atspi.StateType.CHECKED):
                say("FAIL: could not turn off automatic login")
                sys.exit(1)
            say("selected password login")
        else:
            say("kept automatic login")
        filled = True
        say(f"filled in {len(plain)} text fields and {len(pw)} password fields")
        time.sleep(3)
        say("users page now: " + " | ".join(t for t in texts(app) if len(t) < 120)[:500])
    b = button(app, ("install",))
    if b is not None:
        say("pressing " + name(b))
        press(b)
        time.sleep(3)
        # "Install now?" confirmation.
        for _ in range(10):
            c = button(app, ("install now", "continue", "yes"))
            if c is not None:
                say("confirming: " + name(c))
                press(c)
                break
            time.sleep(1)
        break
    b = button(app, ("next",))
    if b is None:
        say("FAIL: no Next or Install button on this page")
        sys.exit(1)
    press(b)
    time.sleep(3)
else:
    say("FAIL: never reached Install")
    sys.exit(1)

say("installing")
end = time.time() + 3600
last = ""
while time.time() < end:
    time.sleep(10)
    a = calamares()
    if a is None:
        say("FAIL: Calamares went away")
        sys.exit(1)
    # Calamares puts the result and the instructions in one long label.
    # Keep it for the decision even when the log only shows the first part.
    labels = texts(a)
    page = " | ".join(labels)[:300]
    if page != last:
        say("now: " + page)
        last = page
    low = " ".join(labels).lower()
    if "failed" in low or "error" in low:
        for t in labels:
            say("error box: " + t[:600])
        say("FAIL: the installer reports a failure")
        sys.exit(1)
    # The last page: "All done", or its Done button (its text is not always on the bus).
    if "all done" in low or "has been installed" in low or button(a, ("done",)):
        say("PASS: Calamares says it is done")
        sys.exit(0)
say("FAIL: not done after an hour")
sys.exit(1)

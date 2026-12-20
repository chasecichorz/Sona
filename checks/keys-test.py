# checks/keys-test.py: the Sona desktop's keyboard shortcuts as files
# (sona-tools/sona_keys.py), for Sona Manager's Keyboard Shortcuts page and
# sona-session.
#
#     python3 checks/keys-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs only Python:
# nothing is started, and nothing outside the strings here is read or
# written. It proves that:
#   - keys are written one way, and said in plain words;
#   - Sona's keys and the person's own are listed with plain names;
#   - moving one of Sona's to another key, switching it off and putting it
#     back change only the person's file, and the keys program gets what
#     they come to (the person's key wins over Sona's on the same key);
#   - the person's own can be added, moved and removed;
#   - a key that is already taken says by what;
#   - keys pressed in GTK and keys as GSettings writes them come out right.

import importlib.machinery
import importlib.util
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
path = os.path.join(ROOT, "sona-tools", "sona_keys.py")
loader = importlib.machinery.SourceFileLoader("sona_keys", path)
spec = importlib.util.spec_from_loader("sona_keys", loader)
k = importlib.util.module_from_spec(spec)
loader.exec_module(k)

count = 0
failures = []


def check(name, got, want):
    global count
    count += 1
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


SYSTEM = """
# Control+Alt+T: a terminal (MATE Terminal; Terminator stays
# installed).
ctrl + alt + t
    mate-terminal

# Control+Alt+K: the Talking Clock says the time and date.
ctrl + alt + k
    sona-clock now

alt + Tab
    sona-switch next

XF86AudioMute
    sona-settings volume mute
"""

# ----- keys -----
check("one way of writing a key", k.normal("Alt+Ctrl+T"), "ctrl + alt + t")
check("the same key twice is one", k.normal("ctrl + ctrl + alt + t"), "ctrl + alt + t")
check("Super first", k.normal("shift + super + a"), "super + shift + a")
check("no key", k.normal(""), None)
check("not a modifier", k.normal("banana + t"), None)
check("said", k.say_key("ctrl + alt + t"), "Control+Alt+T")
check("said: Delete", k.say_key("ctrl + alt + Delete"), "Control+Alt+Delete")
check("said: Space", k.say_key("super + space"), "Super+Space")
check("said: a keyboard key", k.say_key("XF86AudioMute"), "Mute key")
check("pressed in GTK", k.from_gtk("T", control=True, alt=True), "ctrl + alt + t")
# The Copilot key (Super+Shift+F23 at once): one way of writing it, whatever
# the keymap calls it, and said by its own name.
check("Copilot key, older keymaps", k.from_gtk("XF86TouchpadOff", shift=True, super_=True), k.COPILOT)
check("Copilot key, newer keymaps", k.from_gtk("XF86Assistant", shift=True, super_=True), k.COPILOT)
check("Copilot key, as F23", k.normal("Super+Shift+F23"), k.COPILOT)
check("Copilot key, written by name", k.normal("Copilot"), k.COPILOT)
check("Copilot key, said", k.say_key("super + shift + XF86Assistant"), "the Copilot key")
check("Copilot key, as sxhkd knows it", k.COPILOT, "super + shift + XF86TouchpadOff")
check("Touchpad Off without Super and Shift is not the Copilot key",
      k.normal("XF86TouchpadOff"), "XF86TouchpadOff")
check("pressed in GTK: only modifiers", k.from_gtk("Control_L", control=True), None)
check("pressed in GTK: Shift+Tab", k.from_gtk("ISO_Left_Tab", alt=True), "alt + shift + Tab")
check("GSettings' way", k.from_accelerator("<Primary><Alt>t"), "ctrl + alt + t")
check("GSettings' way: Super", k.from_accelerator("<Mod4>d"), "super + d")
check("GSettings' way: off", k.from_accelerator("disabled"), None)

# ----- the list -----
now = k.shortcuts(SYSTEM, "")
check("Sona's, in order", [s.line() for s in now],
      ["Terminal, Control+Alt+T", "Say the time and date, Control+Alt+K",
       "Next window, Alt+Tab", "Mute, Mute key"])
check("all Sona's as they came", {s.kind for s in now}, {"sona"})
check("nothing changed, the keys program gets Sona's",
      k.parse(k.merged(SYSTEM, ""))[0] and
      [(e.key, e.command) for e in k.parse(k.merged(SYSTEM, ""))[0]],
      [("ctrl + alt + t", "mate-terminal"), ("ctrl + alt + k", "sona-clock now"),
       ("alt + Tab", "sona-switch next"), ("XF86AudioMute", "sona-settings volume mute")])

# ----- one of Sona's on another key -----
own = k.set_key(SYSTEM, "", "sona:ctrl + alt + t", "super + t")
now = k.shortcuts(SYSTEM, own)
check("moved: listed as changed", now[0].line(),
      "Terminal, Super+T, changed (Sona's key is Control+Alt+T)")
got = [(e.key, e.command) for e in k.parse(k.merged(SYSTEM, own))[0]]
check("moved: the old key is free", ("ctrl + alt + t", "mate-terminal") in got, False)
check("moved: the new key runs it", ("super + t", "mate-terminal") in got, True)
check("moved: nothing in /etc's text changed", "super + t" in SYSTEM, False)
own = k.back_to_sona(SYSTEM, own, "sona:ctrl + alt + t")
check("back to Sona's key", k.shortcuts(SYSTEM, own)[0].line(), "Terminal, Control+Alt+T")
check("back: the person's file has no entries", k.parse(own), ([], []))

# ----- switched off -----
own = k.set_key(SYSTEM, "", "sona:ctrl + alt + k", None)
check("off: listed", k.shortcuts(SYSTEM, own)[1].line(),
      "Say the time and date, off, changed (Sona's key is Control+Alt+K)")
check("off: the keys program doesn't get it",
      "sona-clock now" in k.merged(SYSTEM, own), False)
own = k.back_to_sona(SYSTEM, own, "sona:ctrl + alt + k")
check("off: back again", "sona-clock now" in k.merged(SYSTEM, own), True)

# ----- the person's own -----
own = k.add_own("", "My editor", "pluma", "Ctrl+Alt+P")
now = k.shortcuts(SYSTEM, own)
check("own: listed last", now[-1].line(), "My editor, Control+Alt+P, your own")
check("own: the keys program gets it", "ctrl + alt + p\n    pluma" in k.merged(SYSTEM, own), True)
own = k.set_key(SYSTEM, own, "own:ctrl + alt + p", "super + p")
check("own: moved", k.shortcuts(SYSTEM, own)[-1].line(), "My editor, Super+P, your own")
own = k.remove_own(own, "own:super + p")
check("own: removed", [s.kind for s in k.shortcuts(SYSTEM, own)], ["sona"] * 4)

# A hand-written file that puts something else on one of Sona's keys:
# the person's wins.
hand = "# Mine\nctrl + alt + t\n    xterm\n"
got = [(e.key, e.command) for e in k.parse(k.merged(SYSTEM, hand))[0]]
check("by hand: the person's key wins", ("ctrl + alt + t", "xterm") in got, True)
check("by hand: Sona's on that key is left out", ("ctrl + alt + t", "mate-terminal") in got, False)
check("by hand: listed as changed and own",
      [s.kind for s in k.shortcuts(SYSTEM, hand)][0::4], ["changed", "own"])

# Carried over from MATE (sona-settings carry-over writes this).
carried = "# Your own keys, carried over\n#\n\n# Notes\nsuper + e\n    pluma\n"
check("carried over: named", k.shortcuts(SYSTEM, carried)[-1].line(),
      "Notes, Super+E, your own")

# ----- taken -----
now = k.shortcuts(SYSTEM, "")
check("taken by a shortcut", k.taken("Ctrl+Alt+K", now),
      "Say the time and date already uses Control+Alt+K")
check("not taken by itself", k.taken("ctrl + alt + k", now, skip="sona:ctrl + alt + k"), None)
check("taken by the window manager",
      k.taken("alt + F4", now, [("alt + F4", "close")]),
      "the window manager already uses Alt+F4 for close")
check("free", k.taken("super + F12", now, [("alt + F4", "close")]), None)

for f in failures:
    print("FAIL:", f)
print(f"keys-test: {count - len(failures)} of {count} passed")
sys.exit(1 if failures else 0)

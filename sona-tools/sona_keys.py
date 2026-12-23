"""sona_keys: the Sona desktop's keyboard shortcuts, read and changed.

The keys program (sxhkd) reads Sona's keys from /etc/sona/keys
(sona-desktop.nix) and a person's own from ~/.config/sona/keys. Both are
written the same way: one key on a line, and under it, moved in, what it
runs. A comment line straight above a key is its name:

    # My text editor
    ctrl + alt + p
        pluma

Sona Manager's Keyboard Shortcuts page changes only the person's own file,
never /etc. To move one of Sona's shortcuts to another key, or switch it
off, it writes a line the keys program itself skips (a comment) above the
person's entry, saying which of Sona's keys it takes the place of:

    # sona: instead of ctrl + alt + t
    # Terminal
    super + t
        mate-terminal

    # sona: off ctrl + alt + k

The session (sona-session) does not hand both files to the keys program as
they are (it would keep Sona's key where the person's is the same key): it
writes what they come to together (merged() below) into one file in
XDG_RUNTIME_DIR and starts the keys program on that.

Sona Manager and sona-session both use this file; checks/keys-test.py
tests it.
"""

import os
import re

SYSTEM = "/etc/sona/keys"
MARK = "# sona:"

# What Sona's own keys do, in plain words, by what they run.
NAMES = {
    "mate-terminal": "Terminal",
    "terminator": "Terminal",
    "sona-reader linda": "Start or restart Linda (the others quit)",
    "sona-reader orca": "Start or restart Orca (the others quit)",
    "sona-reader cthulhu": "Start or restart Cthulhu (the others quit)",
    "sona-reader restart": "Start or restart the screen reader",
    "sona-reader switch": "Switch to the next screen reader: Linda, Orca, Cthulhu",
    "sona-dictate": "Dictation",
    "sona-clock now": "Say the time and date",
    "sona-menu": "Sona Main Menu",
    "sona-switch next": "Next window",
    "sona-switch previous": "Previous window",
    "sona-desktop run": "Run a command",
    "sona-sound next": "Next sound output",
    "sona support-key": "Get support",
    "sona-notify show": "Notifications",
    "sona-notify last": "Say the newest notification again",
    "sona-notify quiet toggle": "Do not disturb, on or off",
    "sona-tray": "System Tray",
    "i38-clipboard-history": "Clipboard History",
    "i38-ocr": "Read the text in the window (OCR)",
    "i38-ocr --screen": "Read the text on the whole screen (OCR)",
    "sona-task-manager": "Task Manager",
    "sona-magnifier --toggle": "Magnifier, on or off",
    "sona-magnifier --zoom-in": "Magnifier: zoom in",
    "sona-magnifier --zoom-out": "Magnifier: zoom out",
    "sona-magnifier --view": "Magnifier: full screen or lens",
    "sona-magnifier --invert": "Magnifier: inverted colors, on or off",
    "sona-magnifier --next-colors": "Magnifier: next color scheme",
    "sona-magnifier --speak": "Magnifier: read the highlighted text aloud, or stop",
    "sona-magnifier --lens-bigger": "Magnifier: bigger lens",
    "sona-magnifier --lens-smaller": "Magnifier: smaller lens",
    "sona-magnifier --next-pointer": "Next mouse pointer style",
    "sona-magnifier --pointer-bigger": "Bigger mouse pointer",
    "sona-magnifier --pointer-smaller": "Smaller mouse pointer",
    "sona-magnifier --settings": "Magnifier settings",
    "sona-desktop open email": "Email",
    "sona-desktop open web": "Web browser",
    "sona-desktop open home": "Home folder",
    "sona-session quit shutdown": "Shut down, restart, log out or sleep",
    "sona-settings lock": "Lock the screen",
    "sona-settings screenshot": "Picture of the screen",
    "sona-settings volume up": "Volume up",
    "sona-settings volume down": "Volume down",
    "sona-settings volume mute": "Mute",
    "sona-settings media play-pause": "Play or pause",
    "sona-settings media pause": "Pause",
    "sona-settings media stop": "Stop",
    "sona-settings media next": "Next track",
    "sona-settings media previous": "Previous track",
    "sona-settings brightness up": "Brighter screen",
    "sona-settings brightness down": "Dimmer screen",
    "sona-settings button power": "The power button",
    "gnome-calculator": "Calculator",
}

# The order modifiers are written in, and how they are said.
MODIFIERS = ["super", "ctrl", "alt", "shift", "hyper", "meta", "mode_switch"]
SAID = {"super": "Super", "ctrl": "Control", "alt": "Alt", "shift": "Shift",
        "hyper": "Hyper", "meta": "Meta", "mode_switch": "Mode switch"}
# Other names the same modifier has (in GTK's and GSettings' keys).
SAME = {"control": "ctrl", "primary": "ctrl", "mod1": "alt", "mod4": "super",
        "win": "super", "windows": "super"}
# How some keys are said.
KEY_WORDS = {
    "space": "Space", "Return": "Enter", "KP_Enter": "Enter", "Tab": "Tab",
    "Escape": "Escape", "Delete": "Delete", "BackSpace": "Backspace",
    "Print": "Print Screen", "Home": "Home", "End": "End", "Prior": "Page Up",
    "Next": "Page Down", "Page_Up": "Page Up", "Page_Down": "Page Down",
    "Up": "Up Arrow", "Down": "Down Arrow", "Left": "Left Arrow", "Right": "Right Arrow",
    "Insert": "Insert", "grave": "Grave", "minus": "Minus", "equal": "Equals",
    "comma": "Comma", "period": "Period", "slash": "Slash", "semicolon": "Semicolon",
    "apostrophe": "Apostrophe", "bracketleft": "Left Bracket",
    "bracketright": "Right Bracket", "backslash": "Backslash", "Menu": "Menu",
    "XF86AudioRaiseVolume": "Volume Up key", "XF86AudioLowerVolume": "Volume Down key",
    "XF86AudioMute": "Mute key", "XF86AudioPlay": "Play key", "XF86AudioPause": "Pause key",
    "XF86AudioStop": "Stop key", "XF86AudioNext": "Next Track key",
    "XF86AudioPrev": "Previous Track key", "XF86MonBrightnessUp": "Brightness Up key",
    "XF86MonBrightnessDown": "Brightness Down key", "XF86PowerOff": "Power key",
    "XF86Calculator": "Calculator key", "XF86Mail": "Mail key",
    "XF86HomePage": "Home Page key", "XF86WWW": "Web key", "XF86Explorer": "Explorer key",
}
# Keys that are only modifiers: pressing one alone is no shortcut yet.
ONLY_MODIFIERS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                  "Meta_L", "Meta_R", "Super_L", "Super_R", "Hyper_L", "Hyper_R",
                  "ISO_Level3_Shift", "Caps_Lock", "Num_Lock", "ISO_Prev_Group",
                  "ISO_Next_Group"}


# ----- keys -----

# The Copilot key, on laptops made since 2024: it sends Super+Shift+F23 at
# once. X's keymaps call that key XF86TouchpadOff (and, in newer ones,
# XF86Assistant with Super and Shift held), and sxhkd only knows the first
# name; it takes the key by where it is on the keyboard, so this way of
# writing it catches the Copilot key with either keymap. It is always said
# as "the Copilot key".
COPILOT = "super + shift + XF86TouchpadOff"
COPILOT_NAMES = ("XF86TouchpadOff", "XF86Assistant", "F23")


def normal(key):
    """A key as one way of writing it: "Ctrl+Alt+T" and "alt + ctrl + t"
    are both "ctrl + alt + t". None for nothing."""
    if not key:
        return None
    parts = [p.strip() for p in re.split(r"\s*\+\s*", key.strip()) if p.strip()]
    if not parts:
        return None
    mods, last = [], parts[-1]
    for p in parts[:-1]:
        word = SAME.get(p.lower(), p.lower())
        if word not in MODIFIERS:
            return None
        if word not in mods:
            mods.append(word)
    mods.sort(key=MODIFIERS.index)
    if last.lower() == "copilot" and not mods:
        return COPILOT
    if last in COPILOT_NAMES and mods == ["super", "shift"]:
        return COPILOT
    # A letter is written small; X calls the key by its small letter.
    if len(last) == 1:
        last = last.lower()
    return " + ".join(mods + [last])


def say_key(key):
    """A key in words: "ctrl + alt + t" is "Control+Alt+T"."""
    key = normal(key)
    if not key:
        return "no key"
    if key == COPILOT:
        return "the Copilot key"
    *mods, last = key.split(" + ")
    if len(last) == 1:
        word = last.upper()
    else:
        word = KEY_WORDS.get(last, last)
    return "+".join([SAID[m] for m in mods] + [word])


def from_gtk(keyval_name, control=False, alt=False, shift=False, super_=False):
    """The key a person pressed (in GTK: the key's name and the modifiers
    held) as the keys program writes it. None while only modifiers are
    held."""
    if not keyval_name or keyval_name in ONLY_MODIFIERS:
        return None
    if keyval_name == "ISO_Left_Tab":
        keyval_name, shift = "Tab", True
    mods = [m for m, on in (("super", super_), ("ctrl", control), ("alt", alt),
                            ("shift", shift)) if on]
    return normal(" + ".join(mods + [keyval_name]))


def from_accelerator(accel):
    """A key as GSettings writes it ("<Alt>F4", "<Primary><Shift>t") as
    the keys program writes it. None for "disabled" or nothing."""
    if not accel or accel.lower() == "disabled":
        return None
    mods = re.findall(r"<([^>]+)>", accel)
    last = re.sub(r"<[^>]+>", "", accel).strip()
    if not last:
        return None
    words = []
    for m in mods:
        word = SAME.get(m.lower(), m.lower())
        if word not in MODIFIERS:
            return None
        words.append(word)
    return normal(" + ".join(words + [last]))


# ----- the files -----

class Entry:
    """One shortcut in a keys file."""

    def __init__(self, key, command, name="", instead=None):
        self.key, self.command, self.name, self.instead = key, command, name, instead

    def __repr__(self):
        return f"Entry({self.key!r}, {self.command!r}, {self.name!r}, {self.instead!r})"


def parse(text):
    """A keys file: (its entries, the keys of Sona's that it switches off).
    Each entry has its key, what it runs, its name (the comment line
    straight above it, if any) and which of Sona's keys it takes the place
    of (instead)."""
    entries, off = [], []
    comment, instead = None, None
    key = None
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            comment = None if key is None else comment
            continue
        if line[:1] in (" ", "\t"):
            if key is not None:
                entries.append(Entry(key, line.strip(), comment or "", instead))
                key, comment, instead = None, None, None
            continue
        if line.startswith("#"):
            if line.startswith(MARK):
                rest = line[len(MARK):].strip()
                if rest.startswith("instead of "):
                    instead = normal(rest[len("instead of "):])
                elif rest.startswith("off "):
                    k = normal(rest[len("off "):])
                    if k:
                        off.append(k)
                continue
            comment = line.lstrip("#").strip()
            continue
        # A key line. (A key without a command under it is skipped.)
        key = normal(line)
    return entries, off


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def own_path(home=None):
    if home:
        return os.path.join(home, ".config", "sona", "keys")
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(config, "sona", "keys")


def sona_name(entry):
    return NAMES.get(entry.command) or entry.name or entry.command


class Shortcut:
    """One line of the Keyboard Shortcuts page.

    kind: "sona" (Sona's, as it came), "changed" (Sona's, moved to
    another key or switched off by the person: key None), or "own" (the
    person's own). sona_key is the key Sona gave it (for "sona" and
    "changed")."""

    def __init__(self, ident, name, key, command, kind, sona_key=None):
        self.id, self.name, self.key, self.command = ident, name, key, command
        self.kind, self.sona_key = kind, sona_key

    def line(self):
        """How the page shows it: "Terminal, Control+Alt+T"."""
        key = say_key(self.key) if self.key else "off"
        more = {"changed": f", changed (Sona's key is {say_key(self.sona_key)})",
                "own": ", your own"}.get(self.kind, "")
        return f"{self.name}, {key}{more}"

    def __repr__(self):
        return f"Shortcut({self.id!r}, {self.name!r}, {self.key!r}, {self.kind!r})"


def shortcuts(system_text, own_text):
    """Every shortcut, Sona's first (in their order), then the person's own."""
    sona, _ = parse(system_text)
    own, off = parse(own_text)
    replaced = {e.instead: e for e in own if e.instead}
    own_keys = {e.key for e in own if not e.instead}
    out = []
    for e in sona:
        ident = "sona:" + e.key
        if e.key in replaced:
            r = replaced[e.key]
            out.append(Shortcut(ident, sona_name(e), r.key, e.command, "changed", e.key))
        elif e.key in off or e.key in own_keys:
            # Switched off, or the person put something of their own on its
            # key (which wins).
            out.append(Shortcut(ident, sona_name(e), None, e.command, "changed", e.key))
        else:
            out.append(Shortcut(ident, sona_name(e), e.key, e.command, "sona", e.key))
    sona_keys = {e.key for e in sona}
    for e in own:
        if e.instead in sona_keys:
            continue
        out.append(Shortcut("own:" + e.key, e.name or e.command, e.key, e.command, "own"))
    return out


def merged(system_text, own_text):
    """What the keys program is started with: Sona's keys, less the ones
    the person moved, switched off or put something else on, and then the
    person's own."""
    sona, _ = parse(system_text)
    own, off = parse(own_text)
    gone = set(off) | {e.instead for e in own if e.instead} | {e.key for e in own}
    lines = ["# Made by sona-session from /etc/sona/keys and ~/.config/sona/keys.", ""]
    for e in sona:
        if e.key not in gone:
            lines += [e.key, "    " + e.command, ""]
    for e in own:
        lines += [e.key, "    " + e.command, ""]
    return "\n".join(lines)


def write_own(own, off):
    """The person's file, from its entries and the keys switched off."""
    lines = ["# Your own keyboard shortcuts, and changes to Sona's.",
             "# Sona Manager's Keyboard Shortcuts page writes this file;",
             "# you can change it by hand too (the README says how).", ""]
    for k in off:
        lines += [f"{MARK} off {k}", ""]
    for e in own:
        if e.instead:
            lines.append(f"{MARK} instead of {e.instead}")
        if e.name:
            lines.append("# " + e.name)
        lines += [e.key, "    " + e.command, ""]
    return "\n".join(lines)


def set_key(system_text, own_text, ident, key):
    """The person's file with one shortcut on another key (key None: off).
    For one of Sona's, the change is written as taking its place."""
    key = normal(key) if key else None
    sona, _ = parse(system_text)
    own, off = parse(own_text)
    if ident.startswith("sona:"):
        sona_key = ident[len("sona:"):]
        entry = next((e for e in sona if e.key == sona_key), None)
        if entry is None:
            raise KeyError(ident)
        own = [e for e in own if e.instead != sona_key]
        off = [k for k in off if k != sona_key]
        if key == sona_key:
            pass                                    # back as it came
        elif key is None:
            off.append(sona_key)
        else:
            own.append(Entry(key, entry.command, sona_name(entry), sona_key))
    else:
        old = ident[len("own:"):]
        found = [e for e in own if e.key == old and not e.instead]
        if not found:
            raise KeyError(ident)
        if key is None:
            own = [e for e in own if e is not found[0]]
        else:
            found[0].key = key
    return write_own(own, off)


def back_to_sona(system_text, own_text, ident):
    sona_key = ident[len("sona:"):]
    return set_key(system_text, own_text, ident, sona_key)


def add_own(own_text, name, command, key):
    own, off = parse(own_text)
    own.append(Entry(normal(key), command.strip(), name.strip()))
    return write_own(own, off)


def remove_own(own_text, ident):
    own, off = parse(own_text)
    old = ident[len("own:"):]
    own = [e for e in own if e.instead or e.key != old]
    return write_own(own, off)


def taken(key, shortcuts_now, wm_keys=(), skip=None):
    """What already uses this key, in words, or None. wm_keys: (key, what)
    pairs of the window manager's own keys. skip: the id of the shortcut
    being changed."""
    key = normal(key)
    if not key:
        return None
    for s in shortcuts_now:
        if s.id != skip and s.key == key:
            return f"{s.name} already uses {say_key(key)}"
    for k, what in wm_keys:
        if normal(k) == key:
            return f"the window manager already uses {say_key(key)} for {what}"
    return None


def wm_keys():
    """The window manager's (Marco's) own keys in the Sona desktop: (key,
    what) pairs. Marco reads its settings there through its own profile
    (sona-desktop-wm, sona-desktop.nix), in which its copies of Sona's keys
    are off; so they are read the same way, with gsettings. Empty if they
    can't be read."""
    import subprocess
    env = dict(os.environ)
    if any(os.path.isfile(os.path.join(d, "dconf/profile/sona-desktop-wm"))
           for d in ("/etc", "/usr/share", "/usr/local/share")):
        env["DCONF_PROFILE"] = "sona-desktop-wm"
    out = []
    for schema in ("org.mate.Marco.global-keybindings", "org.mate.Marco.window-keybindings"):
        try:
            r = subprocess.run(["gsettings", "list-recursively", schema], env=env,
                               capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return []
        for line in r.stdout.splitlines():
            parts = line.split(None, 2)
            if len(parts) != 3:
                continue
            name, accel = parts[1], parts[2].strip().strip("'")
            k = from_accelerator(accel)
            if k:
                out.append((k, name.replace("-", " ")))
    return out

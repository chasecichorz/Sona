"""Soundpack keys (MUSHclient Accelerator) for Sona MUD.

MUSHclient soundpacks set their own keys with Accelerator("alt + up", ...),
Accelerator("Numpad8", "north") or AcceleratorTo("F9", "SetVolume(-5)", 12).
This turns those key names, and GTK's key names, into one common form,
so a key pressed in the window can be looked up in the soundpack's list.

A key is a pair: a sorted tuple of modifiers ("alt", "ctrl", "shift") and
a key name in lower case ("up", "numpad8", "f9", "a", "1", "\\\\").
"""

from __future__ import annotations

from typing import Optional

Key = tuple[tuple[str, ...], str]

_MODS = {
    "ctrl": "ctrl", "control": "ctrl",
    "alt": "alt", "menu": "alt",
    "shift": "shift",
}

# MUSHclient's names for keys (any letter case) -> the common name.
_MUSH_NAMES = {
    "return": "enter", "enter": "enter",
    "space": "space", "spacebar": "space",
    "esc": "escape", "escape": "escape",
    "tab": "tab", "back": "backspace", "backspace": "backspace",
    "del": "delete", "delete": "delete", "ins": "insert", "insert": "insert",
    "home": "home", "end": "end",
    "pgup": "pageup", "pageup": "pageup", "prior": "pageup",
    "pgdn": "pagedown", "pagedown": "pagedown", "next": "pagedown",
    "up": "up", "down": "down", "left": "left", "right": "right",
    "add": "add", "subtract": "subtract", "multiply": "multiply",
    "divide": "divide", "decimal": "decimal",
}

# GTK (Gdk.keyval_name) names -> the common name.
_GTK_NAMES = {
    "return": "enter", "kp_enter": "enter", "iso_enter": "enter",
    "space": "space", "escape": "escape", "tab": "tab",
    "iso_left_tab": "tab", "backspace": "backspace",
    "delete": "delete", "insert": "insert", "home": "home", "end": "end",
    "prior": "pageup", "page_up": "pageup", "next": "pagedown",
    "page_down": "pagedown",
    "up": "up", "down": "down", "left": "left", "right": "right",
    "kp_add": "add", "kp_subtract": "subtract", "kp_multiply": "multiply",
    "kp_divide": "divide", "kp_decimal": "decimal", "kp_separator": "decimal",
    "backslash": "\\", "slash": "/", "comma": ",", "period": ".",
    "semicolon": ";", "apostrophe": "'", "grave": "`", "minus": "-",
    "equal": "=", "bracketleft": "[", "bracketright": "]",
}


def parse_accelerator(text: str) -> Optional[Key]:
    """MUSHclient's key text ("shift+alt + right", "Numpad8", "alt+\\\\")
    as a Key, or None if it is not one this window can have."""
    raw = str(text or "").strip()
    if not raw:
        return None
    # "+" can be the key itself ("ctrl++"); split on "+" only between words.
    parts: list[str] = []
    buf = ""
    for ch in raw:
        if ch == "+" and buf.strip():
            parts.append(buf.strip())
            buf = ""
        else:
            buf += ch
    if buf.strip():
        parts.append(buf.strip())
    if not parts:
        return None
    mods: set[str] = set()
    for part in parts[:-1]:
        mod = _MODS.get(part.lower())
        if mod is None:
            return None
        mods.add(mod)
    name = _key_name(parts[-1])
    if name is None:
        return None
    return (tuple(sorted(mods)), name)


def _key_name(word: str) -> Optional[str]:
    low = word.strip().lower()
    if not low:
        return None
    if low in _MUSH_NAMES:
        return _MUSH_NAMES[low]
    if low.startswith("numpad") and low[6:].isdigit() and len(low) == 7:
        return low
    if low[0] == "f" and low[1:].isdigit() and 1 <= int(low[1:]) <= 24:
        return low
    if len(low) == 1:
        return low
    return None


def gtk_key(keyval_name: str, ctrl: bool, alt: bool, shift: bool) -> Optional[Key]:
    """The Key for a key pressed in GTK. keyval_name is Gdk.keyval_name of
    the key as it is without Shift (the key's own symbol, not "bar" for
    Shift+backslash). Numpad digits keep their numpad name."""
    low = str(keyval_name or "").lower()
    if not low:
        return None
    if low.startswith("kp_") and low[3:].isdigit():
        name: Optional[str] = "numpad" + low[3:]
    elif low in _GTK_NAMES:
        name = _GTK_NAMES[low]
    elif low[0] == "f" and low[1:].isdigit():
        name = low
    elif len(low) == 1:
        name = low
    else:
        name = None
    if name is None:
        return None
    mods = []
    if alt:
        mods.append("alt")
    if ctrl:
        mods.append("ctrl")
    if shift:
        mods.append("shift")
    return (tuple(mods), name)

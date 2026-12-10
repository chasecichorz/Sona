"""Tells Orca to trust one of Sona's Orca extensions.

    python3 approve-extension.py FILENAME SHA256 MARKER

Orca loads an extension from ~/.local/share/orca/extensions only when its
name and SHA-256 are in the setting
/org/gnome/orca/default/extensions/approved-user-extensions (a{ss}). This
adds or updates Sona's entry there and leaves every other entry alone.

It never overrides the person. MARKER is a file that holds the last
SHA-256 this wrote. If it exists but the entry has gone, the person
revoked the extension in Orca's Preferences, and it stays revoked. (To
switch it off, they can also disable it there, which keeps it approved.)

Run from Home Manager's steps, where no desktop may be running: reading is
done without a message bus, writing with one of its own when there is
none, with the desktop's file helpers off and a time limit, and nothing it
prints is waited for (see sona-dconf in home.nix for why).
"""

import os
import subprocess
import sys

from gi.repository import GLib

KEY = "/org/gnome/orca/default/extensions/approved-user-extensions"


def dconf(*args, output=False):
    env = dict(os.environ, GIO_USE_VFS="local")
    command = ["timeout", "20", "dconf", *args]
    if args[0] == "write" and not env.get("DBUS_SESSION_BUS_ADDRESS"):
        command = ["timeout", "20", "dbus-run-session", "--", "dconf", *args]
    return subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE if output else subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, text=True, check=False)


def main():
    filename, wanted, marker = sys.argv[1:4]
    text = dconf("read", KEY, output=True).stdout.strip()
    try:
        approved = dict(GLib.Variant.parse(GLib.VariantType("a{ss}"), text).unpack()) if text else {}
    except GLib.Error:
        print(f"Sona: left {KEY} alone, it couldn't be read.")
        return
    current = approved.get(filename)
    if current == wanted:
        return
    if current is None and os.path.exists(marker):
        return  # revoked by the person
    approved[filename] = wanted
    value = GLib.Variant("a{ss}", approved).print_(False)
    if dconf("write", KEY, value).returncode != 0:
        return
    if dconf("read", KEY, output=True).stdout.strip() != value:
        return
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    with open(marker, "w") as f:
        f.write(wanted + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001
        # Whatever goes wrong here must not stop the rest of the person's
        # settings from being put in place.
        print(f"Sona: the Orca extension {sys.argv[1:2]} was not approved ({error}).")

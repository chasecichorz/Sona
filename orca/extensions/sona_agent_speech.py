"""Sona agent speech for Orca: AI helpers' alerts and replies, and the
desktop's notifications, spoken by Orca itself.

This is the Orca twin of Linda's agentSpeech add-on
(linda/addons/agentSpeech); keep the two alike. Sona's programs hand what
they want said to a socket only this user can reach:

    sona-agent-speech   Claude Code's and Codex's hooks in a terminal
    sona-claude, sona-codex, sona-antigravity   the agent windows
    codex-access        Codex Access
    sona-notify         notifications

Whichever screen reader is running listens there. Without this, nobody
listened while Orca ran, and all of it went to speech-dispatcher: a second
voice Orca knew nothing about, which Orca's stop key could not stop, and
a terminal reply was read as it appeared and then read again.

A reply whose end is on the screen of the terminal that has the focus has
already been read there, so it is kept quiet here. Alerts ("Action
required.") are always spoken, at once. A notification is spoken the way
Orca speaks its own: after what Orca is saying, not cutting it off (Orca,
unlike Linda, cannot carry on where it was cut off), and it is added to
Orca's own list of notifications. Orca+Alt+A
repeats the last reply; pressed twice, it opens it in a window to read
with the arrow keys.

What comes over the socket, one line of JSON, then the answer "ok":
    {"kind": "alert", "status" or "reply", "text": "...", "source": "Claude",
     "pids": [the sender's parent processes]}

Orca only loads an extension it has been told to trust, by the file's
SHA-256: Sona's home settings (sona-home.nix) copy this file into
~/.local/share/orca/extensions and approve it. It can be switched off in
Orca's Preferences, under Extensions.
"""

from __future__ import annotations

import json
import os
import re
import socket
import struct
import threading
import time

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from orca import (  # noqa: E402
    debug,
    focus_manager,
    keybindings,
    notification_presenter,
    presentation_manager,
)
from orca.ax_object import AXObject  # noqa: E402
from orca.ax_text import AXText  # noqa: E402
from orca.ax_utilities_role import AXUtilitiesRole  # noqa: E402
from orca.command import KeyboardCommand  # noqa: E402
from orca.extension import (  # noqa: E402
    Extension,
    ExtensionPreference,
    SpeechOutputResult,
)

SOCKET_NAME = "sona-agent-speech.sock"
# What sona-notify calls itself when it hands a notification over.
NOTIFICATIONS = "Notifications"
MAX_REQUEST = 1 << 20

# The circles Claude Code turns while it is thinking. Each new one would be
# read out ("circle left half filled", "circle right half filled", ...).
SPINNER = frozenset("◐◑◒◓◔◕◖◗")
# What a terminal's title starts with while Claude Code works (a circle) and
# when it has finished (✳), followed by the session name.
TITLE_MARKS = SPINNER | {"✳"}
# A reply was read as it appeared only if its end is on the screen of the
# terminal with the focus. This many of its last words are looked for
# there, from a line with at least this many letters and digits in them:
# shorter than that ("Done.") could be other text, and then the reply is
# spoken.
END_WORDS = 8
END_LENGTH = 12


def letters(text):
    """Only the letters and digits of a text, in order. A terminal shows a
    reply differently from how it was written (it breaks long lines, leaves
    out Markdown's stars, draws lists its own way); the letters and digits
    are the same in both."""
    return "".join(re.findall(r"\w+", text))


def reply_end(text):
    """The letters and digits of a reply's last words, to look for on a
    terminal's screen. None when its last lines are too short to tell from
    other text."""
    lines = [line.split() for line in text.splitlines() if line.strip()]
    for words in reversed(lines[-3:]):
        end = letters(" ".join(words[-END_WORDS:]))
        if len(end) >= END_LENGTH:
            return end
    return None


def socket_path():
    folder = os.environ.get("XDG_RUNTIME_DIR")
    if not folder or not os.path.isdir(folder):
        return None
    return os.path.join(folder, SOCKET_NAME)


def log(message):
    # The words of a reply or a notification are never logged.
    debug.print_message(debug.LEVEL_INFO, f"SONA AGENT SPEECH: {message}", True)


class SonaAgentSpeech(Extension):
    """Speaks AI helpers' replies and alerts and Sona's notifications."""

    GROUP_LABEL = "Sona: AI helpers and notifications"
    DESCRIPTION = (
        "Speaks the alerts and finished replies of AI helpers (the Claude Code, "
        "Codex and Antigravity windows, and Claude Code and Codex in a terminal) "
        "and Sona's notifications with Orca's own voice. Orca+Alt+A repeats the "
        "last reply; pressed twice it opens it in a window."
    )
    VERSION = "1.0"
    AUTHOR = "Sona"
    WEBSITE = "https://github.com/chasecichorz/Sona"

    def __init__(self):
        self.last_reply = None
        self.last_source = None
        self.listener = None
        self.path = None
        self.inode = None
        self.window = None
        super().__init__()

    # ----- settings -----

    def get_preferences(self):
        return [
            ExtensionPreference.boolean(
                "readFocusedReplies",
                "Read a reply again at the end when it appeared in the terminal you are in",
                False,
            ),
            ExtensionPreference.boolean(
                "silenceSpinner",
                "Leave out the spinning circles AI helpers show in a terminal while they work",
                True,
            ),
        ]

    def setting(self, key, default):
        try:
            value = self.settings.get(key, default)
        except Exception:  # noqa: BLE001
            return default
        return value if isinstance(value, bool) else default

    # ----- starting and stopping -----

    def on_ready(self):
        self.listen()

    def on_enabled(self):
        self.listen()

    def on_disabled(self):
        self.stop()

    def on_shutdown(self):
        self.stop()

    def listen(self):
        if self.listener is not None:
            return
        self.path = socket_path()
        if self.path is None:
            log("no XDG_RUNTIME_DIR, so not listening")
            return
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            # Only one screen reader runs at a time; a socket left behind by
            # one that stopped is taken over.
            if os.path.lexists(self.path):
                os.unlink(self.path)
            old = os.umask(0o177)
            try:
                listener.bind(self.path)
            finally:
                os.umask(old)
            listener.listen(8)
            self.inode = os.stat(self.path).st_ino
        except OSError as error:
            log(f"could not listen: {error}")
            listener.close()
            return
        self.listener = listener
        threading.Thread(target=self.serve, name="sona-agent-speech", daemon=True).start()
        log("listening")

    def stop(self):
        listener, self.listener = self.listener, None
        if listener is None:
            return
        try:
            # Wakes the thread waiting in accept().
            listener.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        listener.close()
        # Only our own socket is removed: when Orca is switched for Linda,
        # Linda may already be listening at the same place.
        try:
            if os.stat(self.path).st_ino == self.inode:
                os.unlink(self.path)
        except OSError:
            pass

    # ----- the socket -----

    def serve(self):
        while True:
            listener = self.listener
            if listener is None:
                return
            try:
                connection, _address = listener.accept()
            except OSError:
                return
            try:
                self.answer(connection)
            except Exception:  # noqa: BLE001
                log("a request could not be read")
            finally:
                connection.close()

    def answer(self, connection):
        connection.settimeout(2.0)
        credentials = connection.getsockopt(
            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("iII"))
        _pid, uid, _gid = struct.unpack("iII", credentials)
        if uid != os.getuid():
            return
        data = b""
        while not data.endswith(b"\n") and len(data) <= MAX_REQUEST:
            chunk = connection.recv(65536)
            if not chunk:
                break
            data += chunk
        if len(data) > MAX_REQUEST:
            return
        request = json.loads(data.decode("utf-8"))
        if not isinstance(request, dict):
            return
        kind = request.get("kind")
        text = request.get("text")
        if kind not in ("alert", "status", "reply") or not isinstance(text, str) or not text.strip():
            return
        source = request.get("source")
        source = source if isinstance(source, str) else None
        pids = request.get("pids")
        pids = {p for p in pids if isinstance(p, int)} if isinstance(pids, list) else set()
        # Orca's work is done in its main loop, never in this thread.
        GLib.idle_add(self.present, kind, text, source, pids)
        connection.sendall(b"ok\n")

    # ----- saying it -----

    def present(self, kind, text, source, pids):
        try:
            self.present_now(kind, text, source, pids)
        except Exception:  # noqa: BLE001
            log("could not present")
            debug.print_exception(debug.LEVEL_WARNING)
        return False

    def present_now(self, kind, text, source, pids):
        manager = presentation_manager.get_manager()
        if kind == "alert" and source == NOTIFICATIONS:
            log("a notification spoken and added to Orca's list")
            manager.present_message(text)
            notification_presenter.get_presenter().save_notification(text)
            return
        if kind in ("alert", "status"):
            # Cuts in on whatever is being read (a status: also the last
            # status, so quick presses do not pile up).
            log(f"{source or 'helper'}'s alert spoken")
            manager.interrupt_presentation()
            manager.present_message(text)
            return
        self.last_reply = text
        self.last_source = source
        if (
            self.focus_is_in(pids)
            and self.end_is_on_screen(text)
            and not self.setting("readFocusedReplies", False)
        ):
            log(f"{source or 'helper'}'s reply kept quiet, it was read in the window with the focus")
            return
        log(f"{source or 'helper'}'s reply spoken")
        manager.present_message(text)

    @staticmethod
    def focus():
        return focus_manager.get_manager().get_locus_of_focus()

    def focus_is_in(self, pids):
        """Whether the focus is in the program, a terminal as a rule, that
        the helper runs in."""
        try:
            focus = self.focus()
            return focus is not None and AXObject.get_process_id(focus) in pids
        except Exception:  # noqa: BLE001
            return False

    def end_is_on_screen(self, text):
        """Whether the end of the reply is on the screen of the terminal
        that has the focus: only then was it read there as it appeared. In
        any doubt this is False and the reply is spoken: hearing a reply
        twice is better than never hearing it."""
        try:
            focus = self.focus()
            if focus is None or not AXUtilitiesRole.is_terminal(focus):
                return False
            end = reply_end(text)
            if not end:
                return False
            return end in letters(AXText.get_all_text(focus))
        except Exception:  # noqa: BLE001
            return False

    # ----- the spinner -----

    def on_speech_output(self, output):
        """Leaves the spinning circles out of what is said in a terminal, and
        keeps quiet when a terminal's title changes only because the spinner
        turned ("◐ my-session", then "✳ my-session" when it has finished)."""
        try:
            text = output.text
            if not isinstance(text, str) or SPINNER.isdisjoint(text) and "✳" not in text:
                return None
            if not self.setting("silenceSpinner", True):
                return None
            focus = self.focus()
            if focus is None or not AXUtilitiesRole.is_terminal(focus):
                return None
            if text.lstrip()[:1] in TITLE_MARKS:
                return SpeechOutputResult.consume_output()
            kept = "".join(c for c in text if c not in SPINNER)
            if not kept.strip():
                return SpeechOutputResult.consume_output()
            return SpeechOutputResult.replace(kept) if kept != text else None
        except Exception:  # noqa: BLE001
            return None

    # ----- keys -----

    def _get_commands(self):
        once = keybindings.KeyBinding("a", keybindings.ORCA_ALT_MODIFIER_MASK)
        twice = keybindings.KeyBinding("a", keybindings.ORCA_ALT_MODIFIER_MASK, click_count=2)
        return [
            KeyboardCommand(
                "sona_repeat_reply",
                self.repeat_reply,
                self.GROUP_LABEL,
                "Repeats the AI helper's last reply",
                desktop_keybinding=once,
                laptop_keybinding=once,
            ),
            KeyboardCommand(
                "sona_show_reply",
                self.show_reply,
                self.GROUP_LABEL,
                "Opens the AI helper's last reply in a window to read with the arrow keys",
                desktop_keybinding=twice,
                laptop_keybinding=twice,
            ),
        ]

    def repeat_reply(self):
        manager = presentation_manager.get_manager()
        manager.interrupt_presentation()
        manager.present_message(self.last_reply or "No reply yet")
        return True

    def show_reply(self):
        if not self.last_reply:
            presentation_manager.get_manager().present_message("No reply yet")
            return True
        presentation_manager.get_manager().interrupt_presentation()
        title = f"{self.last_source}'s last reply" if self.last_source else "Last reply"
        # A key press is still being handled; the window opens after it.
        GLib.idle_add(self.open_window, title, self.last_reply)
        return True

    def open_window(self, title, text):
        if self.window is not None:
            self.window.destroy()
        window = Gtk.Window(title=title)
        window.set_default_size(700, 500)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(6)
        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        view = Gtk.TextView()
        view.set_editable(False)
        view.set_cursor_visible(True)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(text)
        view.get_buffer().place_cursor(view.get_buffer().get_start_iter())
        view.get_accessible().set_name(title)
        scroller.add(view)
        box.pack_start(scroller, True, True, 0)
        close = Gtk.Button.new_with_mnemonic("_Close")
        close.connect("clicked", lambda _button: window.destroy())
        buttons = Gtk.Box(spacing=6)
        buttons.pack_end(close, False, False, 0)
        box.pack_start(buttons, False, False, 0)
        window.add(box)

        def key(_widget, event):
            if event.keyval == Gdk.KEY_Escape:
                window.destroy()
                return True
            return False

        window.connect("key-press-event", key)
        window.connect("destroy", lambda _w: setattr(self, "window", None))
        self.window = window
        window.show_all()
        view.grab_focus()
        # As Orca's own windows do, so the window manager gives it the keyboard.
        window.present_with_time(time.time())
        return False

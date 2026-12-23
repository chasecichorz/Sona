"""Signing in to a coding agent with no terminal (claude auth login, and
the like). The program runs out of sight, in a pseudo terminal of its own,
so it behaves as it would in a terminal. It opens its sign-in page in the
web browser itself; here its address is picked out of what it prints, and
a code the page may give is typed to it. The window shows this in a dialog
(window.py, sign_in_out_of_sight); this part needs no screen, so the checks
can run it against a stand-in program."""

import os
import re
import select
import signal
import subprocess
import threading
import time

# Terminal escapes: links (OSC 8, "ESC ] ... BEL" or "ESC ] ... ESC \"),
# colours and cursor moves (CSI), and the odd two-byte escape.
ESCAPES = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
ADDRESS = re.compile(r"https://[^\s\x00-\x1f\"'<>]+")


def plain_output(raw):
    """What a terminal would show of raw, as plain text with \\n lines."""
    text = ESCAPES.sub("", raw).replace("\r\n", "\n").replace("\r", "\n")
    return "".join(ch for ch in text if ch == "\n" or ch == "\t" or ch >= " ")


class LoginRun:
    """One sign-in. on_address(url) is called once, from a thread of its
    own, when the program prints its sign-in address; on_end(ok, last) when
    it ends: ok is True when it ended well, last the last thing it printed.
    give_code types a code the sign-in page gave; cancel stops it."""

    def __init__(self, argv, env=None, on_address=None, on_end=None, limit=600, cwd=None):
        self.argv, self.env, self.limit, self.cwd = argv, env, limit, cwd
        self.on_address, self.on_end = on_address, on_end
        self.output = ""
        self.address = None
        self.process = None
        self.master = None
        self.cancelled = False
        self.ended = threading.Event()

    def start(self):
        master, slave = os.openpty()
        try:
            self.process = subprocess.Popen(
                self.argv, stdin=slave, stdout=slave, stderr=slave, env=self.env,
                cwd=self.cwd, start_new_session=True, close_fds=True)
        finally:
            os.close(slave)
        self.master = master
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        raw = ""
        end = time.monotonic() + self.limit
        while True:
            if time.monotonic() > end:
                self._stop()
            try:
                ready = select.select([self.master], [], [], 0.5)[0]
            except (OSError, ValueError):
                break
            if not ready:
                if self.process.poll() is not None:
                    break
                continue
            try:
                chunk = os.read(self.master, 4096)
            except OSError:
                break       # the program ended: its side of the terminal is gone
            if not chunk:
                break
            raw += chunk.decode(errors="replace")
            self.output = plain_output(raw)
            if self.address is None:
                found = ADDRESS.search(self.output)
                # Only a whole address: the line it is on has ended.
                if found and "\n" in self.output[found.end():]:
                    self.address = found.group(0)
                    if self.on_address:
                        self.on_address(self.address)
        code = self.process.wait()
        try:
            os.close(self.master)
        except OSError:
            pass
        lines = [x.strip() for x in self.output.splitlines() if x.strip()]
        last = lines[-1] if lines else ""
        self.ended.set()
        if self.on_end:
            self.on_end(code == 0 and not self.cancelled, last)

    def give_code(self, code):
        """Types the code and Enter, as a person would in the terminal."""
        code = "".join(code.split())
        if not code or self.ended.is_set():
            return False
        try:
            os.write(self.master, code.encode() + b"\r")
        except OSError:
            return False
        return True

    def _stop(self):
        if self.process and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
            except OSError:
                pass

    def cancel(self):
        self.cancelled = True
        self._stop()

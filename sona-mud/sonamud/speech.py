"""Screen-reader speech output bridge for Sona MUD (Linda/Orca + Speech Dispatcher)."""

from __future__ import annotations

import shutil
import subprocess
import threading
from typing import Callable, Optional


class SpeechBridge:
    """Speaks MUD output cleanly without breaking Linda/Orca focus.

    When running inside the GTK window, an announcement callback pushes text to
    Linda/Orca via AT-SPI (or Speech Dispatcher when configured). In headless
    tests or CLI use, a custom callback captures every spoken phrase.
    """

    def __init__(
        self,
        callback: Optional[Callable[[str, bool], None]] = None,
        use_spd_say: bool = True,
    ):
        self._callback = callback
        self._use_spd_say = use_spd_say
        self._auto_read = True
        self._muted = False
        self._spd_say = shutil.which("spd-say")
        self._lock = threading.Lock()
        self._history: list[str] = []

    @property
    def auto_read(self) -> bool:
        return self._auto_read

    def set_auto_read(self, enabled: bool) -> bool:
        self._auto_read = bool(enabled)
        return self._auto_read

    def set_muted(self, muted: bool) -> bool:
        self._muted = bool(muted)
        return self._muted

    def set_callback(self, callback: Optional[Callable[[str, bool], None]]) -> None:
        self._callback = callback

    def say(self, text: str, interrupt: bool = False, force: bool = False) -> None:
        clean = " ".join(str(text).split())
        if not clean:
            return
        if self._muted and not force:
            return
        if not self._auto_read and not force:
            return

        with self._lock:
            self._history.append(clean)
            if len(self._history) > 200:
                self._history = self._history[-200:]

        if self._callback is not None:
            try:
                self._callback(clean, bool(interrupt))
            except Exception:
                pass
            return

        if self._use_spd_say and self._spd_say:
            cmd = [self._spd_say]
            if interrupt:
                cmd.append("-C")
                try:
                    subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass
                cmd = [self._spd_say]
            cmd.extend(["--", clean])
            try:
                subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except OSError:
                pass

    def stop(self) -> None:
        if self._callback is not None:
            try:
                self._callback("", True)
            except Exception:
                pass
            return
        if self._use_spd_say and self._spd_say:
            try:
                subprocess.run(
                    [self._spd_say, "-C"],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                pass

    @property
    def history(self) -> list[str]:
        with self._lock:
            return list(self._history)

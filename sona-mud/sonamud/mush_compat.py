"""MUSHclient / MUSH-Z / Cosmic Rage compatibility runtime (XML, Lua 5.1, MushReader, LuaAudio)."""

from __future__ import annotations

import base64
import os
import re
import shlex
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

try:
    import lupa.lua51 as _lupa
except ImportError:
    import lupa as _lupa  # type: ignore[no-redef]

from .audio import AudioEngine
from .catalog import OnDemandSoundFetcher
from .soundpack import SoundpackInfo, discover_soundpack, soundpacks_dir
from .speech import SpeechBridge
from .worlds import state_dir

# MUSHclient trigger / alias flags
TRIGGER_ENABLED = 1
TRIGGER_KEEP_EVALUATING = 8
TRIGGER_IGNORE_CASE = 16
TRIGGER_REGULAR_EXPRESSION = 32
TRIGGER_OMIT_FROM_OUTPUT = 128

ALIAS_ENABLED = 1
ALIAS_KEEP_EVALUATING = 8
ALIAS_IGNORE_CASE = 16
ALIAS_REGULAR_EXPRESSION = 32

# MUSHclient's "send to" numbers (sendto.* in scripts).
SEND_TO_WORLD = 0
SEND_TO_COMMAND = 1
SEND_TO_OUTPUT = 2
SEND_TO_STATUS = 3
SEND_TO_NOTEPAD = 4
SEND_TO_NOTEPAD_APPEND = 5
SEND_TO_LOG = 6
SEND_TO_NOTEPAD_REPLACE = 7
SEND_TO_QUEUE = 8
SEND_TO_VARIABLE = 9
SEND_TO_EXECUTE = 10
SEND_TO_SPEEDWALK = 11
SEND_TO_SCRIPT = 12
SEND_TO_IMMEDIATE = 13
SEND_TO_SCRIPT_AFTER_OMIT = 14
# Only these go to the game. A notepad, the log or the status line must
# never be sent to the game as if typed.
_SEND_TO_GAME = (SEND_TO_WORLD, SEND_TO_QUEUE, SEND_TO_SPEEDWALK, SEND_TO_IMMEDIATE)

E_OK = 0
E_NOT_FOUND = 30016

# Windows-only DLL wrapper plugins replaced natively by Sona MUD
_SKIP_PLUGIN_NAMES = {
    "luaaudio.xml",
    "lua_audio.xml",
    "mushreader.xml",
    "universal_text_to_speech.xml",
    "tolk.xml",
}

_COSMIC_RAGE_SPHOOK_RE = re.compile(
    r"^\$sphook\s+(\w+):([^:]+):([^:]+):([^:]+):([^:]+):(\w+)$"
)
_COSMIC_RAGE_BUFFER_RE = re.compile(r"^\$buffer\s+(.+)$")
_COSMIC_RAGE_WELCOME_RE = re.compile(r"^Welcome to:\s+[Cc]osmic\s+[Rr]age!$")
_COSMIC_RAGE_LOGIN_MARKERS = (
    "New synaptic signal verified. Prepare yourself... For Cosmic Rage!",
    "synaptic signal verified. Sleep mode disengaged. Welcome back to Cosmic Rage!",
    "Your synaptic signal wavers for a moment, then returns with a snap!",
)


def _wildcard_to_regex(pattern: str) -> str:
    """Convert a MUSHclient wildcard pattern (* -> (.*)) into a regex."""
    parts = pattern.split("*")
    return "^" + "(.*?)".join(re.escape(p) for p in parts) + "$"


def _parse_bool(val: Optional[str], default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("y", "yes", "1", "true", "on")


def _lua_truthy_loop(val: Any) -> bool:
    """In Lua 0 is truthy, but MUSHclient LuaAudio passes 0/1 for loop."""
    if val is None or val is False:
        return False
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() not in ("", "0", "false", "no", "n")
    return bool(val)


def _repair_empty_prometheus_config(root: Path) -> None:
    """Sona MUD 1.0 could not write Prometheus's settings: it left an empty
    Config.txt, and Prometheus then read "no settings" over its defaults, so
    its sounds and keys stopped working. An empty file holds no choices;
    without it Prometheus starts from its defaults and saves them properly."""
    cfg = root / "Config.txt"
    try:
        if (root / "lua" / "prometheus").is_dir() and cfg.is_file() and cfg.stat().st_size == 0:
            cfg.unlink()
    except OSError:
        pass


def _resolve_case_insensitive_file(base_dir: Path, rel_path: str) -> Optional[Path]:
    """Resolve a relative path inside base_dir case-insensitively."""
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    if not cleaned:
        return None
    direct = base_dir / cleaned
    if direct.is_file():
        return direct
    cur = base_dir
    for part in cleaned.split("/"):
        if not part or part == ".":
            continue
        if part == "..":
            cur = cur.parent
            continue
        cand = cur / part
        if cand.exists():
            cur = cand
            continue
        if not cur.is_dir():
            return None
        low = part.lower()
        found = None
        try:
            for entry in cur.iterdir():
                if entry.name.lower() == low:
                    found = entry
                    break
        except OSError:
            return None
        if found is None:
            return None
        cur = found
    return cur if cur.is_file() else None


@dataclass
class Trigger:
    name: str
    match: str
    response: str = ""
    script: str = ""
    send_to: int = SEND_TO_WORLD
    enabled: bool = True
    is_regex: bool = False
    ignore_case: bool = False
    omit_from_output: bool = False
    keep_evaluating: bool = True
    group: str = ""
    sequence: int = 100
    plugin_id: str = ""
    compiled: Optional[re.Pattern[str]] = field(default=None, repr=False)

    def compile(self) -> None:
        flags = re.IGNORECASE if self.ignore_case else 0
        pat = self.match if self.is_regex else _wildcard_to_regex(self.match)
        try:
            self.compiled = re.compile(pat, flags)
        except re.error:
            self.compiled = None


@dataclass
class Alias:
    name: str
    match: str
    response: str = ""
    script: str = ""
    send_to: int = SEND_TO_WORLD
    enabled: bool = True
    is_regex: bool = False
    ignore_case: bool = False
    keep_evaluating: bool = False
    group: str = ""
    sequence: int = 100
    plugin_id: str = ""
    compiled: Optional[re.Pattern[str]] = field(default=None, repr=False)

    def compile(self) -> None:
        flags = re.IGNORECASE if self.ignore_case else 0
        pat = self.match if self.is_regex else _wildcard_to_regex(self.match)
        try:
            self.compiled = re.compile(pat, flags)
        except re.error:
            self.compiled = None


@dataclass
class MudTimer:
    name: str
    interval_sec: float
    response: str = ""
    script: str = ""
    send_to: int = SEND_TO_WORLD
    enabled: bool = True
    one_shot: bool = False
    group: str = ""
    plugin_id: str = ""
    _timer: Optional[threading.Timer] = field(default=None, repr=False)


class HistoryManager:
    """Blind-MUD channel history buffers (All, Tells, Chat, Combat, Ship, etc.).

    Each buffer keeps a reading position. A position equal to the number of
    messages means "after the newest", so the first step back reads the
    newest message. New messages do not move a position that is reading
    older ones, so a busy channel does not pull you away while you read.
    """

    def __init__(self, max_items: int = 300):
        self.max_items = max_items
        self.buffer_names: list[str] = ["All"]
        self.buffers: dict[str, list[str]] = {"All": []}
        self.cursors: dict[str, int] = {"All": 0}
        self.current_index: int = 0

    @property
    def current_name(self) -> str:
        return self.buffer_names[self.current_index]

    def add(self, buffer_name: str, text: str) -> None:
        clean = str(text).strip()
        if not clean:
            return
        name = (buffer_name or "All").strip() or "All"
        if name not in self.buffers:
            self.buffer_names.append(name)
            self.buffers[name] = []
            self.cursors[name] = 0
        items = self.buffers[name]
        at_end = self.cursors.get(name, len(items)) >= len(items)
        items.append(clean)
        dropped = 0
        if len(items) > self.max_items:
            dropped = len(items) - self.max_items
            del items[:dropped]
        if at_end:
            self.cursors[name] = len(items)
        else:
            self.cursors[name] = max(0, self.cursors[name] - dropped)

    def switch_buffer(self, delta: int) -> tuple[str, int]:
        if not self.buffer_names:
            return ("All", 0)
        self.current_index = (self.current_index + delta) % len(self.buffer_names)
        name = self.current_name
        return (name, len(self.buffers[name]))

    def step_item(self, delta: int) -> Optional[str]:
        """Move delta messages (negative: older) and return the message there,
        or None when already at the oldest (going back) or newest (going on)."""
        name = self.current_name
        items = self.buffers.get(name, [])
        if not items:
            return None
        cur = min(self.cursors.get(name, len(items)), len(items))
        if delta < 0 and cur <= 0:
            return None
        if delta > 0 and cur >= len(items) - 1:
            self.cursors[name] = len(items) - 1
            return None
        cur = max(0, min(len(items) - 1, cur + delta))
        self.cursors[name] = cur
        return items[cur]

    def jump(self, to_end: bool) -> Optional[str]:
        """The oldest (to_end False) or newest message of the current buffer."""
        name = self.current_name
        items = self.buffers.get(name, [])
        if not items:
            return None
        self.cursors[name] = len(items) - 1 if to_end else 0
        return items[self.cursors[name]]

    def get_recent(self, one_based_from_end: int, buffer_name: str = "All") -> Optional[str]:
        items = self.buffers.get(buffer_name, [])
        idx = len(items) - int(one_based_from_end)
        if 0 <= idx < len(items):
            return items[idx]
        return None


class MushRuntime:
    """Executes MUSHclient XML/MCL plugins, Lua 5.1 scripts, triggers, and Cosmic Rage $sphook."""

    def __init__(
        self,
        audio: AudioEngine,
        speech: SpeechBridge,
        history: Optional[HistoryManager] = None,
        on_send: Optional[Callable[[str], None]] = None,
        on_note: Optional[Callable[[str], None]] = None,
        compat_log_path: Optional[Path] = None,
        world_id: str = "",
    ):
        self.audio = audio
        self.speech = speech
        self.history = history or HistoryManager()
        self._on_send = on_send or (lambda _s: None)
        self._on_note = on_note or (lambda _s: None)
        self._compat_log_path = compat_log_path or (state_dir() / "compat.log")
        self.world_id = world_id

        self.soundpack: Optional[SoundpackInfo] = None
        self.variables: dict[str, str] = {}
        self.plugin_vars: dict[str, dict[str, str]] = {}
        self.plugins: dict[str, dict[str, Any]] = {}
        self.triggers: list[Trigger] = []
        self.aliases: list[Alias] = []
        self.timers: dict[str, MudTimer] = {}
        self.accelerators: dict[str, tuple[str, int]] = {}
        self._loaded_xml_paths: set[Path] = set()
        self._lua_search_dirs: list[Path] = []
        self._one_shot_timers: list[threading.Timer] = []
        self._sphook_voices: dict[str, int] = {}
        self._on_demand_fetcher: Optional[OnDemandSoundFetcher] = None
        self._lock = threading.RLock()
        self._start_time = time.monotonic()
        self.connected = False  # IsConnected() in soundpack scripts
        self._current_plugin = ""  # whose script runs now (AddTrigger belongs to it)

        self._lua = _lupa.LuaRuntime(unpack_returned_tuples=True)
        self._install_lua_environment()

    def set_world_id(self, world_id: str, enable_on_demand: bool = True) -> None:
        self.world_id = (world_id or "").strip().lower()
        if self.world_id == "cosmic-rage" and enable_on_demand:
            cache_dir = soundpacks_dir() / "cosmic-rage" / "sounds"
            self._on_demand_fetcher = OnDemandSoundFetcher(cache_dir)
            self.audio.sound_index.add_root(cache_dir)
        else:
            self._on_demand_fetcher = None

    def set_on_demand_fetcher(self, fetcher: Optional[OnDemandSoundFetcher]) -> None:
        self._on_demand_fetcher = fetcher
        if fetcher is not None:
            self.audio.sound_index.add_root(fetcher.cache_root)

    def reset_plugins(self) -> None:
        with self._lock:
            self.close()
            self.triggers.clear()
            self.aliases.clear()
            self.plugins.clear()
            self.plugin_vars.clear()
            self._loaded_xml_paths.clear()
            self._lua_search_dirs.clear()
            self._sphook_voices.clear()
            # Keys belong to the soundpack that set them, not to the next world's.
            self.accelerators.clear()
            # A fresh Lua for the next pack: the old pack's functions
            # (OnPluginConnect, its timers' scripts) and loaded modules must
            # not run in another world, nor be found by its require().
            self._lua = _lupa.LuaRuntime(unpack_returned_tuples=True)
            self._install_lua_environment()

    def close(self) -> None:
        with self._lock:
            self._lua_call("OnPluginClose")
            for t in list(self.timers.values()):
                if t._timer:
                    t._timer.cancel()
                    t._timer = None
            self.timers.clear()
            for ot in self._one_shot_timers:
                ot.cancel()
            self._one_shot_timers.clear()
            self._sphook_voices.clear()

    def fire_connect(self) -> None:
        self.connected = True
        self._lua_call("OnPluginConnect")

    def fire_disconnect(self) -> None:
        self.connected = False
        self._sphook_voices.clear()
        self._lua_call("OnPluginDisconnect")

    def _log_compat(self, message: str) -> None:
        try:
            self._compat_log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._compat_log_path, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass

    def _substitute_wildcards(self, template: str, match: re.Match[str], for_script: bool = False) -> str:
        """%0 to %9 in a trigger's or alias's text. Sent to a script, a
        wildcard has its backslashes and quotes escaped, as MUSHclient does,
        so Note("%1") works when the game's line has quotes in it."""

        def fix(val: Optional[str]) -> str:
            val = val or ""
            if for_script:
                val = val.replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")
                val = val.replace("\n", "\\n").replace("\r", "\\r")
            return val

        groups = match.groups()

        def one(m: re.Match[str]) -> str:
            # In one pass, so a wildcard holding "%1" is not filled in again.
            n = int(m.group(1))
            if n == 0:
                return fix(match.group(0))
            if n <= len(groups):
                return fix(groups[n - 1])
            return ""

        return re.sub(r"%([0-9])", one, template)

    def _lua_exec(self, code: str, label: str = "script") -> None:
        if not code or not code.strip():
            return
        with self._lock:
            try:
                self._lua.execute(code)
            except Exception as exc:
                self._log_compat(f"Lua error in {label}: {exc}")

    def _lua_call(self, func_name: str, *args: Any) -> Any:
        if not func_name:
            return None
        with self._lock:
            try:
                fn = self._lua.eval(func_name)
                if callable(fn):
                    return fn(*args)
            except Exception as exc:
                self._log_compat(f"Lua call error in {func_name}: {exc}")
        return None

    def _find_lua_module(self, mod_name: str) -> Optional[str]:
        """Case-insensitive Lua module resolver across soundpack lua/ and worlds/ folders."""
        rel_base = str(mod_name).replace(".", "/")
        candidates = (rel_base + ".lua", rel_base + "/init.lua")
        for base in self._lua_search_dirs:
            for rel in candidates:
                found = _resolve_case_insensitive_file(base, rel)
                if found is not None:
                    return str(found)
        return None

    def _install_lua_environment(self) -> None:
        rt = self

        def w_send(text: Any = "") -> int:
            rt._on_send(str(text))
            return E_OK

        def w_note(*args: Any) -> int:
            msg = "".join(str(a) for a in args)
            rt._on_note(msg)
            return E_OK

        def w_colour_note(*args: Any) -> int:
            parts = [str(args[i]) for i in range(2, len(args), 3)]
            if not parts and args:
                parts = [str(args[-1])]
            rt._on_note("".join(parts))
            return E_OK

        def w_execute(cmd: Any = "") -> int:
            text = str(cmd or "").strip()
            low = text.lower()
            if low.startswith("tts_interrupt "):
                rt.speech.say(text[len("tts_interrupt "):], interrupt=True)
                return E_OK
            if low.startswith("tts_note "):
                rt.speech.say(text[len("tts_note "):], interrupt=False)
                return E_OK
            if low in ("tts_stop", "tts_silence"):
                rt.speech.stop()
                return E_OK
            rt.process_user_command(text)
            return E_OK

        def w_simulate(text: Any = "") -> int:
            for line in str(text).splitlines():
                rt.process_server_line(line)
            return E_OK

        def w_get_var(name: Any) -> Optional[str]:
            return rt.variables.get(str(name))

        def w_set_var(name: Any, value: Any) -> int:
            rt.variables[str(name)] = str(value)
            return E_OK

        def w_del_var(name: Any) -> int:
            rt.variables.pop(str(name), None)
            return E_OK

        def w_get_plugin_var(plugin_id: Any, name: Any) -> Optional[str]:
            pid = str(plugin_id)
            key = str(name)
            if pid in rt.plugin_vars and key in rt.plugin_vars[pid]:
                return rt.plugin_vars[pid][key]
            return rt.variables.get(key)

        def w_get_info(info_type: Any) -> Any:
            code = int(info_type)
            root = str(rt.soundpack.root) if rt.soundpack else str(Path.home())
            sdir = (
                str(rt.soundpack.sounds_dir)
                if (rt.soundpack and rt.soundpack.sounds_dir)
                else str(Path(root) / "sounds")
            )
            if code == 74:
                return sdir + "/"
            if code in (56, 57, 58, 59, 60, 66, 67, 68):
                return root + "/"
            if code == 2:
                return "Sona MUD"
            if code == 61:
                return "127.0.0.1"
            if code == 72:
                return "5.06"
            if code == 232:
                return time.monotonic() - rt._start_time
            return ""

        def w_add_trigger(
            name: Any,
            match: Any,
            response: Any = "",
            flags: Any = TRIGGER_ENABLED,
            _colour: Any = -1,
            _wildcard: Any = 0,
            _sound: Any = "",
            script: Any = "",
            send_to: Any = SEND_TO_WORLD,
            sequence: Any = 100,
        ) -> int:
            fl = int(flags or 0)
            trig = Trigger(
                name=str(name or ""),
                match=str(match or ""),
                response=str(response or ""),
                script=str(script or ""),
                send_to=int(send_to or SEND_TO_WORLD),
                enabled=bool(fl & TRIGGER_ENABLED) or fl == 0,
                is_regex=bool(fl & TRIGGER_REGULAR_EXPRESSION),
                ignore_case=bool(fl & TRIGGER_IGNORE_CASE),
                omit_from_output=bool(fl & TRIGGER_OMIT_FROM_OUTPUT),
                keep_evaluating=bool(fl & TRIGGER_KEEP_EVALUATING),
                sequence=int(sequence or 100),
                plugin_id=rt._current_plugin,
            )
            trig.compile()
            rt.add_trigger(trig)
            return E_OK

        def w_del_trigger(name: Any) -> int:
            n = str(name)
            rt.triggers = [t for t in rt.triggers if t.name != n]
            return E_OK

        def w_enable_trigger(name: Any, enabled: Any = True) -> int:
            n = str(name)
            flag = bool(enabled)
            for t in rt.triggers:
                if t.name == n:
                    t.enabled = flag
            return E_OK

        def w_enable_trigger_group(group: Any, enabled: Any = True) -> int:
            g = str(group)
            flag = bool(enabled)
            count = 0
            for t in rt.triggers:
                if t.group == g:
                    t.enabled = flag
                    count += 1
            return count

        def w_add_alias(
            name: Any,
            match: Any,
            response: Any = "",
            flags: Any = ALIAS_ENABLED,
            script: Any = "",
            send_to: Any = SEND_TO_WORLD,
            sequence: Any = 100,
        ) -> int:
            fl = int(flags or 0)
            al = Alias(
                name=str(name or ""),
                match=str(match or ""),
                response=str(response or ""),
                script=str(script or ""),
                send_to=int(send_to or SEND_TO_WORLD),
                enabled=bool(fl & ALIAS_ENABLED) or fl == 0,
                is_regex=bool(fl & ALIAS_REGULAR_EXPRESSION),
                ignore_case=bool(fl & ALIAS_IGNORE_CASE),
                keep_evaluating=bool(fl & ALIAS_KEEP_EVALUATING),
                sequence=int(sequence or 100),
            )
            al.compile()
            rt.add_alias(al)
            return E_OK

        def w_del_alias(name: Any) -> int:
            n = str(name)
            rt.aliases = [a for a in rt.aliases if a.name != n]
            return E_OK

        def w_enable_alias(name: Any, enabled: Any = True) -> int:
            n = str(name)
            flag = bool(enabled)
            for a in rt.aliases:
                if a.name == n:
                    a.enabled = flag
            return E_OK

        def w_enable_alias_group(group: Any, enabled: Any = True) -> int:
            g = str(group)
            flag = bool(enabled)
            count = 0
            for a in rt.aliases:
                if a.group == g:
                    a.enabled = flag
                    count += 1
            return count

        def w_do_after(seconds: Any, text: Any, send_to: Any = SEND_TO_WORLD) -> int:
            delay = max(0.0, float(seconds))
            cmd = str(text)
            target = int(send_to)

            def _run_after() -> None:
                rt._dispatch_action(cmd, "", target)

            t = threading.Timer(delay, _run_after)
            t.daemon = True
            with rt._lock:
                rt._one_shot_timers = [x for x in rt._one_shot_timers if x.is_alive()]
                rt._one_shot_timers.append(t)
            t.start()
            return E_OK

        def w_accelerator(key: Any, send: Any, send_to: Any = SEND_TO_COMMAND) -> int:
            k = str(key).lower()
            with rt._lock:
                rt.accelerators.pop(k, None)
                if send is not None and str(send) != "":
                    # Kept in the order set, so the last one for a key wins.
                    rt.accelerators[k] = (str(send), SEND_TO_COMMAND if send_to is None else int(send_to))
            return E_OK

        def w_is_plugin_installed(pid: Any) -> bool:
            p = str(pid).lower()
            if p in (
                "925cdd0331023d9f0b8f05a7",
                "aedf0cb0be5bf045860d54b7",
                "mushreader",
                "luaaudio",
                "output_functions",
            ):
                return True
            return str(pid) in rt.plugins

        def w_call_plugin(pid: Any, routine: Any, *args: Any) -> tuple[int, Any]:
            r = str(routine)
            r_low = r.lower()
            if r_low in ("say", "speak", "tts_say", "mushreader_say"):
                msg = str(args[0]) if args else ""
                interrupt = bool(args[1]) if len(args) > 1 else False
                rt.speech.say(msg, interrupt=interrupt)
                return (E_OK, True)
            if r_low in ("stop", "silence", "tts_stop"):
                rt.speech.stop()
                return (E_OK, True)
            if r_low in ("add_to_buffer", "add", "history_add"):
                if len(args) >= 2:
                    rt.history.add(str(args[0]), str(args[1]))
                elif len(args) == 1:
                    rt.history.add("All", str(args[0]))
                return (E_OK, True)
            res = rt._lua_call(r, *args)
            return (E_OK, res)

        def w_replace(src: Any, old: Any, new: Any, replace_all: Any = True) -> str:
            s = str(src)
            o = str(old)
            n = str(new)
            return s.replace(o, n) if bool(replace_all) else s.replace(o, n, 1)

        def w_trim(src: Any) -> str:
            return str(src).strip()

        def w_sound(arg: Any = "") -> int:
            s = str(arg or "").strip()
            if not s:
                return E_OK
            if s.lower().startswith("volume="):
                try:
                    v = float(s.split("=", 1)[1])
                    rt.audio.set_master_vol(v / 100.0 if v > 2.0 else v)
                except ValueError:
                    pass
                return E_OK
            rt.audio.play(s)
            return E_OK

        def w_log_missing(name: Any) -> None:
            rt._log_compat(f"Unimplemented world.{name} called")

        # Built-in MushReader / Tolk bridge
        def mr_say(text: Any = "", interrupt: Any = False) -> bool:
            rt.speech.say(str(text), interrupt=bool(interrupt))
            return True

        def mr_stop() -> bool:
            rt.speech.stop()
            return True

        # Built-in LuaAudio / Audio bridge (Steam Audio HRTF, LuaAudio.xml ABI)
        def la_play(
            file_path: Any,
            loop: Any = 0,
            pan: Any = 0.0,
            vol: Any = 100.0,
            pitch: Any = 1.0,
            is_ambience: Any = False,
        ) -> int:
            return rt.audio.play(
                str(file_path),
                loop=_lua_truthy_loop(loop),
                pan=float(pan or 0.0),
                vol=float(100.0 if vol is None else vol),
                pitch=float(1.0 if pitch is None else pitch),
                is_ambience=_lua_truthy_loop(is_ambience),
            )

        def la_play_looped(file_path: Any, pan: Any = 0.0, vol: Any = 100.0) -> int:
            return rt.audio.play(
                str(file_path),
                loop=True,
                pan=float(pan or 0.0),
                vol=float(100.0 if vol is None else vol),
            )

        def la_play_3d(
            file_path: Any,
            x: Any = 0.0,
            y: Any = 0.0,
            z: Any = -1.0,
            loop: Any = False,
            vol: Any = 100.0,
            pitch: Any = 1.0,
            is_ambience: Any = False,
        ) -> int:
            return rt.audio.play_3d(
                str(file_path),
                x=float(x or 0.0),
                y=float(y or 0.0),
                z=float(-1.0 if z is None else z),
                loop=_lua_truthy_loop(loop),
                vol=float(100.0 if vol is None else vol),
                pitch=float(1.0 if pitch is None else pitch),
                is_ambience=_lua_truthy_loop(is_ambience),
            )

        def la_play_delay(
            file_path: Any,
            delay: Any = 0.0,
            pan: Any = 0.0,
            vol: Any = 100.0,
            loop: Any = False,
        ) -> int:
            rt.audio.play_delay(
                str(file_path),
                delay_seconds=float(delay or 0.0),
                loop=_lua_truthy_loop(loop),
                pan=float(pan or 0.0),
                vol=float(100.0 if vol is None else vol),
            )
            return E_OK

        def la_stop(handle: Any = 0) -> int:
            if not handle:
                rt.audio.stop_all()
                return 1
            return 1 if rt.audio.stop(int(handle)) else 0

        def la_stop_all() -> int:
            rt.audio.stop_all()
            return 1

        def la_pause(handle: Any, paused: Any = True) -> int:
            return 1 if rt.audio.pause(int(handle), bool(paused)) else 0

        def la_set_vol(a: Any, b: Any = None) -> int:
            # LuaAudio.xml calls setVol(vol, id); support setVol(vol) for master too
            if b is None:
                v = float(a)
                rt.audio.set_master_vol(v / 100.0 if v > 2.0 else v)
                return 1
            # If first arg looks like a valid active handle and second is volume, handle both orders!
            if isinstance(a, (int, float)) and rt.audio.is_playing(int(a)) and not rt.audio.is_playing(int(b)):
                return 1 if rt.audio.set_vol(int(a), float(b)) else 0
            return 1 if rt.audio.set_vol(int(b), float(a)) else 0

        def la_get_vol() -> float:
            return round(rt.audio.master_vol * 100.0, 2)

        def la_set_pan(a: Any, b: Any) -> int:
            if isinstance(a, (int, float)) and rt.audio.is_playing(int(a)) and not rt.audio.is_playing(int(b)):
                return 1 if rt.audio.set_pan(int(a), float(b)) else 0
            return 1 if rt.audio.set_pan(int(b), float(a)) else 0

        def la_set_pos(handle: Any, x: Any, y: Any, z: Any) -> int:
            return 1 if rt.audio.set_pos(int(handle), float(x), float(y), float(z)) else 0

        def la_set_pitch(a: Any, b: Any) -> int:
            if isinstance(a, (int, float)) and rt.audio.is_playing(int(a)) and not rt.audio.is_playing(int(b)):
                return 1 if rt.audio.set_pitch(int(a), float(b)) else 0
            return 1 if rt.audio.set_pitch(int(b), float(a)) else 0

        def la_slide_vol(a: Any, b: Any, secs: Any = 1.0) -> int:
            dur = float(secs or 1.0)
            if dur > 30.0:
                dur = dur / 1000.0  # handle ms values
            if isinstance(a, (int, float)) and rt.audio.is_playing(int(a)) and not rt.audio.is_playing(int(b)):
                return 1 if rt.audio.slide_vol(int(a), float(b), dur) else 0
            return 1 if rt.audio.slide_vol(int(b), float(a), dur) else 0

        def la_slide_pan(a: Any, b: Any, secs: Any = 1.0) -> int:
            dur = float(secs or 1.0)
            if dur > 30.0:
                dur = dur / 1000.0
            if isinstance(a, (int, float)) and rt.audio.is_playing(int(a)) and not rt.audio.is_playing(int(b)):
                return 1 if rt.audio.slide_pan(int(a), float(b), dur) else 0
            return 1 if rt.audio.slide_pan(int(b), float(a), dur) else 0

        def la_fadeout(handle: Any, secs: Any = 1.0) -> int:
            h = int(handle or 0)
            if h <= 0:
                return 0
            dur = float(secs or 1.0)
            if dur > 30.0:
                dur = dur / 1000.0
            rt.audio.slide_vol(h, 0.0, max(0.05, dur))

            def _stop_later() -> None:
                rt.audio.stop(h)

            t = threading.Timer(max(0.06, dur + 0.02), _stop_later)
            t.daemon = True
            with rt._lock:
                rt._one_shot_timers.append(t)
            t.start()
            return 1

        def la_is_playing(handle: Any) -> int:
            return 1 if rt.audio.is_playing(int(handle or 0)) else 0

        def la_set_hrtf(enabled: Any) -> bool:
            return rt.audio.set_hrtf(bool(enabled))

        def la_load_sofa(path: Any = "") -> bool:
            p = str(path).strip() if path else None
            return rt.audio.load_sofa(p)

        def hist_add(buf: Any, text: Any = None) -> bool:
            if text is None:
                rt.history.add("All", str(buf))
            else:
                rt.history.add(str(buf), str(text))
            return True

        # Path / FS helpers for Lua plugins (pl.path, lfs, utils, case-insensitive require)
        def py_find_lua_module(mod_name: Any) -> Optional[str]:
            return rt._find_lua_module(str(mod_name))

        def py_path_exists(p: Any) -> bool:
            s = str(p or "").replace("\\", "/")
            if os.path.exists(s):
                return True
            if rt.soundpack:
                return _resolve_case_insensitive_file(rt.soundpack.root, s) is not None
            return False

        def py_path_isfile(p: Any) -> bool:
            s = str(p or "").replace("\\", "/")
            if os.path.isfile(s):
                return True
            if rt.soundpack:
                return _resolve_case_insensitive_file(rt.soundpack.root, s) is not None
            return False

        def py_native_path(p: Any, for_write: Any = False) -> str:
            """A Windows soundpack path ("C:\\..." style backslashes, any letter
            case) as the real file on this computer. Paths inside the soundpack
            are matched case-insensitively, as Windows does. A relative path
            is inside the soundpack, for reading and for writing, as it is in
            MUSHclient's own folder: not in whatever folder Sona MUD was
            started from (Prometheus saved its Config.txt in the home folder)."""
            s = str(p or "").replace("\\", "/")
            absolute = s.startswith("/") or (len(s) >= 2 and s[1] == ":")
            if not rt.soundpack:
                return s
            root = Path(rt.soundpack.root)
            root_s = str(root).rstrip("/") + "/"
            if s.startswith(root_s):
                rel = s[len(root_s):]
            elif not absolute:
                rel = s[2:] if s.startswith("./") else s
            else:
                return s
            if not rel:
                return str(root)
            found = _resolve_case_insensitive_file(root, rel)
            if found is not None:
                return str(found)
            if for_write:
                # A new file: in the folder that is there, whatever its case.
                parent, _sep, name = rel.rpartition("/")
                if parent:
                    pdir = _resolve_case_insensitive_file(root, parent)
                    if pdir is not None and pdir.is_dir():
                        return str(pdir / name)
            return str(root / rel)

        def py_is_connected() -> bool:
            return bool(rt.connected)

        def py_open_browser(url: Any) -> int:
            """OpenBrowser(url): web links only, in the person's own browser."""
            u = str(url or "").strip()
            if u.lower().startswith("www."):
                u = "https://" + u
            if not re.match(r"^https?://[^\s]+$", u, re.IGNORECASE):
                return 30009  # eBadParameter
            try:
                subprocess.Popen(["xdg-open", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            except OSError:
                return 30009
            return E_OK

        def py_path_isdir(p: Any) -> bool:
            return os.path.isdir(str(p or "").replace("\\", "/"))

        def py_list_dir(p: Any) -> Any:
            """The names in a folder, with "." and "..", as lfs.dir gives them."""
            d = py_native_path(p)
            try:
                names = [".", ".."] + sorted(os.listdir(d))
            except OSError:
                names = []
            return rt._lua.table_from(names)

        def py_getmtime(p: Any) -> Any:
            try:
                return os.path.getmtime(py_native_path(p))
            except OSError:
                return None

        def py_path_isabs(p: Any) -> bool:
            s = str(p or "").replace("\\", "/")
            if s.startswith("/"):
                return True
            return len(s) >= 2 and s[1] == ":" and s[0].isalpha()

        def py_mkdir(p: Any) -> bool:
            try:
                os.makedirs(str(p).replace("\\", "/"), exist_ok=True)
                return True
            except OSError:
                return False

        def py_b64enc(s: Any) -> str:
            return base64.b64encode(str(s).encode("utf-8")).decode("ascii")

        def py_b64dec(s: Any) -> str:
            try:
                return base64.b64decode(str(s)).decode("utf-8", errors="replace")
            except Exception:
                return ""

        def py_utils_msgbox(msg: Any = "", _title: Any = "", *_rest: Any) -> str:
            text = str(msg or "").strip()
            if text:
                rt._on_note(text)
            return "ok"

        g = self._lua.globals()
        g._py_send = w_send
        g._py_note = w_note
        g._py_colour_note = w_colour_note
        g._py_execute = w_execute

        def w_import_xml(text: Any) -> int:
            return rt.import_xml_text(str(text or ""))

        g._py_import_xml = w_import_xml
        g._py_simulate = w_simulate
        g._py_get_var = w_get_var
        g._py_set_var = w_set_var
        g._py_del_var = w_del_var
        g._py_get_plugin_var = w_get_plugin_var
        g._py_get_info = w_get_info
        g._py_add_trigger = w_add_trigger
        g._py_del_trigger = w_del_trigger
        g._py_enable_trigger = w_enable_trigger
        g._py_enable_trigger_group = w_enable_trigger_group
        g._py_add_alias = w_add_alias
        g._py_del_alias = w_del_alias
        g._py_enable_alias = w_enable_alias
        g._py_enable_alias_group = w_enable_alias_group
        g._py_do_after = w_do_after
        g._py_accelerator = w_accelerator
        g._py_is_plugin_installed = w_is_plugin_installed
        g._py_call_plugin = w_call_plugin
        g._py_replace = w_replace
        g._py_trim = w_trim
        g._py_sound = w_sound
        g._py_log_missing = w_log_missing

        g._py_mr_say = mr_say
        g._py_mr_stop = mr_stop
        g._py_la_play = la_play
        g._py_la_play_looped = la_play_looped
        g._py_la_play_3d = la_play_3d
        g._py_la_play_delay = la_play_delay
        g._py_la_stop = la_stop
        g._py_la_stop_all = la_stop_all
        g._py_la_pause = la_pause
        g._py_la_set_vol = la_set_vol
        g._py_la_get_vol = la_get_vol
        g._py_la_set_pan = la_set_pan
        g._py_la_set_pos = la_set_pos
        g._py_la_set_pitch = la_set_pitch
        g._py_la_slide_vol = la_slide_vol
        g._py_la_slide_pan = la_slide_pan
        g._py_la_fadeout = la_fadeout
        g._py_la_is_playing = la_is_playing
        g._py_la_set_hrtf = la_set_hrtf
        g._py_la_load_sofa = la_load_sofa
        g._py_hist_add = hist_add

        g._py_find_lua_module = py_find_lua_module
        g._py_path_exists = py_path_exists
        g._py_path_isfile = py_path_isfile
        g._py_path_isdir = py_path_isdir
        g._py_list_dir = py_list_dir
        g._py_getmtime = py_getmtime
        g._py_native_path = py_native_path
        g._py_is_connected = py_is_connected
        g._py_open_browser = py_open_browser
        g._py_path_isabs = py_path_isabs
        g._py_mkdir = py_mkdir
        g._py_b64enc = py_b64enc
        g._py_b64dec = py_b64dec
        g._py_utils_msgbox = py_utils_msgbox

        self._lua.execute(
            r"""
            trigger_flag = {
              Enabled = 1, KeepEvaluating = 8, IgnoreCase = 16,
              RegularExpression = 32, OmitFromOutput = 128, Temporary = 16384
            }
            alias_flag = {
              Enabled = 1, KeepEvaluating = 8, IgnoreCase = 16,
              RegularExpression = 32, Temporary = 16384
            }
            sendto = {
              world = 0, command = 1, output = 2, status = 3, notepad = 4,
              notepadappend = 5, logfile = 6, notepadreplace = 7,
              commandqueue = 8, variable = 9, execute = 10, speedwalk = 11,
              script = 12, immediate = 13, scriptafteromit = 14
            }
            error_code = { eOK = 0, eTriggerNotFound = 30016 }

            world = {
              Send = function(s) return _py_send(s or "") end,
              SendNoEcho = function(s) return _py_send(s or "") end,
              SendImmediate = function(s) return _py_send(s or "") end,
              Note = function(...) return _py_note(...) end,
              Tell = function(...) return _py_note(...) end,
              ColourNote = function(...) return _py_colour_note(...) end,
              ColourTell = function(...) return _py_colour_note(...) end,
              AnsiNote = function(...) return _py_note(...) end,
              Execute = function(s) return _py_execute(s or "") end,
              Simulate = function(s) return _py_simulate(s or "") end,
              Sound = function(s) return _py_sound(s or "") end,
              GetVariable = function(k) return _py_get_var(k) end,
              SetVariable = function(k, v) return _py_set_var(k, v) end,
              DeleteVariable = function(k) return _py_del_var(k) end,
              GetPluginVariable = function(pid, k) return _py_get_plugin_var(pid, k) end,
              GetInfo = function(n) return _py_get_info(n) end,
              GetPluginID = function() return "sona-mud" end,
              GetPluginName = function() return "Sona MUD" end,
              AddTrigger = function(n, m, r, f, c, w, snd, sc)
                return _py_add_trigger(n, m, r, f, c, w, snd, sc, 0, 100)
              end,
              AddTriggerEx = function(n, m, r, f, c, w, snd, sc, st, seq)
                return _py_add_trigger(n, m, r, f, c, w, snd, sc, st or 0, seq or 100)
              end,
              DeleteTrigger = function(n) return _py_del_trigger(n) end,
              EnableTrigger = function(n, e) return _py_enable_trigger(n, e == nil and true or e) end,
              EnableTriggerGroup = function(g, e) return _py_enable_trigger_group(g, e == nil and true or e) end,
              AddAlias = function(n, m, r, f, sc)
                return _py_add_alias(n, m, r, f, sc, 0, 100)
              end,
              AddAliasEx = function(n, m, r, f, sc, st, seq)
                return _py_add_alias(n, m, r, f, sc, st or 0, seq or 100)
              end,
              DeleteAlias = function(n) return _py_del_alias(n) end,
              EnableAlias = function(n, e) return _py_enable_alias(n, e == nil and true or e) end,
              EnableAliasGroup = function(g, e) return _py_enable_alias_group(g, e == nil and true or e) end,
              DoAfter = function(sec, txt) return _py_do_after(sec, txt, 0) end,
              DoAfterSpecial = function(sec, txt, st) return _py_do_after(sec, txt, st or 0) end,
              Accelerator = function(k, s) return _py_accelerator(k, s, 1) end,
              AcceleratorTo = function(k, s, st) return _py_accelerator(k, s, st or 1) end,
              IsPluginInstalled = function(pid) return _py_is_plugin_installed(pid) end,
              PluginSupports = function(pid, r) return 0 end,
              CallPlugin = function(pid, r, ...) return _py_call_plugin(pid, r, ...) end,
              BroadcastPlugin = function(...) return 0 end,
              Replace = function(s, o, n, all) return _py_replace(s, o, n, all == nil and true or all) end,
              Trim = function(s) return _py_trim(s or "") end,
              GetGlobalOption = function(k) return "" end,
              GetOption = function(k) return 0 end,
              SetOption = function(k, v) return 0 end,
              IsConnected = function() return _py_is_connected() end,
              -- Variables are kept by Sona MUD as they change, so there is nothing to save.
              SaveState = function() return 0 end,
              ReloadPlugin = function(id) return 0 end,
              -- Raw telnet packets (keep-alive NOPs): Sona MUD keeps the connection alive itself.
              SendPkt = function(s) return 0 end,
              OpenBrowser = function(url) return _py_open_browser(url) end,
              -- MUSHclient's notepad windows: Sona MUD has none. Taken quietly,
              -- never sent to the game.
              AppendToNotepad = function(title, ...) return true end,
              SendToNotepad = function(title, ...) return true end,
              ReplaceNotepad = function(title, ...) return true end,
              ActivateNotepad = function(title) return true end,
              CloseNotepad = function(title) return 0 end,
              GetNotepadText = function(title) return "" end,
              GetNotepadList = function() return {} end,
              NotepadSaveMethod = function(title, m) return true end,
              -- Triggers, aliases and variables given as XML text (Prometheus
              -- adds its sphelp command this way).
              ImportXML = function(xml) return _py_import_xml(xml or "") end,
            }

            setmetatable(world, {
              __index = function(t, k)
                return function(...)
                  _py_log_missing(tostring(k))
                  return 0
                end
              end
            })

            for k, v in pairs(world) do
              _G[k] = v
            end

            utils = {
              msgbox = function(m, t, ...) return _py_utils_msgbox(m, t) end,
              shellexecute = function() return false end,
              timer = function() return _py_get_info(232) end,
              base64encode = function(s) return _py_b64enc(s or "") end,
              base64decode = function(s) return _py_b64dec(s or "") end,
              utf8valid = function() return true end,
              split = function(s, sep, count)
                local out = {}
                local pat = "([^" .. (sep or ",") .. "]+)"
                for part in string.gmatch(tostring(s or ""), pat) do
                  table.insert(out, part)
                  if count and #out >= count then break end
                end
                return out
              end,
            }

            -- Built-in MushReader / Tolk replacement
            MushReader = {
              say = function(t, i) return _py_mr_say(t or "", i or false) end,
              speak = function(t, i) return _py_mr_say(t or "", i or false) end,
              output = function(t, i) return _py_mr_say(t or "", i or false) end,
              stop = function() return _py_mr_stop() end,
              silence = function() return _py_mr_stop() end,
              isLoaded = function() return true end,
            }
            Tolk = MushReader

            -- Built-in LuaAudio / Audio replacement (Steam Audio HRTF, LuaAudio.xml ABI)
            LuaAudio = {
              play = function(f, loop, pan, vol, pitch, amb)
                return _py_la_play(f, loop == nil and 0 or loop, pan or 0, vol, pitch, amb or false)
              end,
              playLooped = function(f, pan, vol)
                return _py_la_play_looped(f, pan or 0, vol)
              end,
              play3D = function(f, x, y, z, loop, vol, pitch, amb)
                return _py_la_play_3d(f, x or 0, y or 0, z, loop or false, vol, pitch, amb or false)
              end,
              playDelay = function(f, d, pan, vol)
                return _py_la_play_delay(f, d or 0, pan or 0, vol, false)
              end,
              playDelayLooped = function(f, d, pan, vol)
                return _py_la_play_delay(f, d or 0, pan or 0, vol, true)
              end,
              stop = function(h) return _py_la_stop(h or 0) end,
              stopAll = function() return _py_la_stop_all() end,
              pause = function(h, p) return _py_la_pause(h, p == nil and true or p) end,
              setVol = function(a, b) return _py_la_set_vol(a, b) end,
              volume = function(a, b) return _py_la_set_vol(a, b) end,
              getVolume = function() return _py_la_get_vol() end,
              setPan = function(a, b) return _py_la_set_pan(a, b) end,
              setPos = function(h, x, y, z) return _py_la_set_pos(h, x, y, z) end,
              setPitch = function(a, b) return _py_la_set_pitch(a, b) end,
              slideVol = function(a, b, s) return _py_la_slide_vol(a, b, s or 1.0) end,
              slidePan = function(a, b, s) return _py_la_slide_pan(a, b, s or 1.0) end,
              slidePitch = function() return 1 end,
              fadeout = function(h, s) return _py_la_fadeout(h, s or 1.0) end,
              isPlaying = function(h) return _py_la_is_playing(h) end,
              setHRTF = function(e) return _py_la_set_hrtf(e) end,
              loadSOFA = function(p) return _py_la_load_sofa(p or "") end,
            }
            sound = LuaAudio
            audio = LuaAudio
            Audio = LuaAudio

            History = {
              add = function(buf, txt) return _py_hist_add(buf, txt) end,
              add_to_buffer = function(buf, txt) return _py_hist_add(buf, txt) end,
            }

            bit = bit or {
              band = function(a, b)
                local r, p = 0, 1
                while a > 0 and b > 0 do
                  local ra, rb = a % 2, b % 2
                  if ra == 1 and rb == 1 then r = r + p end
                  a, b, p = (a - ra) / 2, (b - rb) / 2, p * 2
                end
                return r
              end,
              bor = function(a, b)
                local r, p = 0, 1
                while a > 0 or b > 0 do
                  local ra, rb = a % 2, b % 2
                  if ra == 1 or rb == 1 then r = r + p end
                  a, b, p = (a - ra) / 2, (b - rb) / 2, p * 2
                end
                return r
              end,
            }

            -- Preloaded native replacements for Windows DLL plugins and common libraries
            package.preload["audio"] = function() return LuaAudio end
            package.preload["sound"] = function() return LuaAudio end
            package.preload["luaaudio"] = function() return LuaAudio end
            package.preload["mushreader"] = function() return MushReader end
            package.preload["tolk"] = function() return MushReader end
            package.preload["ppi"] = function()
              return {
                Load = function(pid)
                  local p = tostring(pid or ""):lower()
                  if p == "aedf0cb0be5bf045860d54b7" or p == "luaaudio" then
                    return LuaAudio
                  end
                  return {
                    say = MushReader.say,
                    speak = MushReader.say,
                    stop = MushReader.stop,
                    add = History.add,
                    play = LuaAudio.play,
                    playLooped = LuaAudio.playLooped,
                    isPlaying = LuaAudio.isPlaying,
                    setVol = LuaAudio.setVol,
                    setPan = LuaAudio.setPan,
                    setPitch = LuaAudio.setPitch,
                    slideVol = LuaAudio.slideVol,
                    slidePan = LuaAudio.slidePan,
                    fadeout = LuaAudio.fadeout,
                    getVolume = LuaAudio.getVolume,
                  }
                end,
                Expose = function() end,
                Refresh = function() end,
              }
            end
            -- for name in lfs.dir(folder): the names in a folder, one by one.
            function _lfs_dir(p)
              local names, i = _py_list_dir(p), 0
              return function()
                i = i + 1
                return names[i]
              end
            end
            package.preload["pl.path"] = function()
              return {
                isabs = function(p) return _py_path_isabs(p) end,
                exists = function(p) return _py_path_exists(p) end,
                isfile = function(p) return _py_path_isfile(p) end,
                isdir = function(p) return _py_path_isdir(p) end,
                join = function(a, b)
                  a = tostring(a or ""):gsub("[\\/]+$", "")
                  b = tostring(b or ""):gsub("^[\\/]+", "")
                  return a .. "/" .. b
                end,
                normpath = function(p) return tostring(p or ""):gsub("\\", "/") end,
                getmtime = function(p) return _py_getmtime(p) end,
                dir = function(p) return _lfs_dir(p) end,
              }
            end
            package.preload["lfs"] = function()
              return {
                attributes = function(p, attr)
                  local exists = _py_path_exists(p)
                  if not exists then return nil end
                  local mode = _py_path_isdir(p) and "directory" or "file"
                  if attr == "mode" then return mode end
                  return { mode = mode }
                end,
                mkdir = function(p) return _py_mkdir(p) end,
                dir = function(p) return _lfs_dir(p) end,
                currentdir = function() return _py_get_info(66) end,
              }
            end
            package.preload["ini"] = function()
              -- A soundpack that brings its own ini.lua (Prometheus) gets that
              -- one: it has read and write, which its scripts call.
              local own = _py_find_lua_module("ini")
              if own then
                local fn = loadfile(own)
                if fn then return fn() end
              end
              local M
              M = {
                load = function(path)
                  local out = {}
                  local f = io.open(tostring(path or ""):gsub("\\", "/"), "r")
                  if not f then return out end
                  local sec = nil
                  for line in f:lines() do
                    local s = line:match("^%s*%[([^%]]+)%]%s*$")
                    if s then
                      sec = s
                      out[sec] = out[sec] or {}
                    else
                      local k, v = line:match("^%s*([^=;#]+)%s*=%s*(.-)%s*$")
                      if k and v then
                        local num = tonumber(v)
                        local val = (num ~= nil) and num or v
                        if sec then out[sec][k] = val else out[k] = val end
                      end
                    end
                  end
                  f:close()
                  return out
                end,
                save = function(path, tbl)
                  local f = io.open(tostring(path or ""):gsub("\\", "/"), "w")
                  if not f then return false end
                  for sec, entries in pairs(tbl or {}) do
                    if type(entries) == "table" then
                      f:write("[" .. tostring(sec) .. "]\n")
                      for k, v in pairs(entries) do
                        f:write(tostring(k) .. "=" .. tostring(v) .. "\n")
                      end
                    end
                  end
                  f:close()
                  return true
                end,
              }
              M.read = M.load
              M.read_nested = M.load
              M.write = M.save
              M.write_nested = M.save
              return M
            end

            -- Windows soundpacks build file paths with backslashes and any
            -- letter case (GetInfo(56) .. "worlds\\pack\\script.lua"). Lua's own
            -- file functions get the real file on this computer instead.
            do
              local _open, _lines, _dofile, _loadfile = io.open, io.lines, dofile, loadfile
              local function native(p, write)
                if type(p) ~= "string" then return p end
                return _py_native_path(p, write and true or false)
              end
              io.open = function(p, mode, ...)
                local write = type(mode) == "string" and mode:find("[wa+]") ~= nil
                return _open(native(p, write), mode, ...)
              end
              io.lines = function(p, ...)
                if p == nil then return _lines() end
                return _lines(native(p), ...)
              end
              dofile = function(p)
                if p == nil then return _dofile() end
                return _dofile(native(p))
              end
              loadfile = function(p, ...)
                if p == nil then return _loadfile() end
                return _loadfile(native(p), ...)
              end
            end

            -- Case-insensitive Lua module loader for Windows soundpacks on Linux
            table.insert(package.loaders, function(modname)
              local found = _py_find_lua_module(modname)
              if found then
                local fn, err = loadfile(found)
                if fn then return fn end
                return "\n\terror loading " .. found .. ": " .. tostring(err)
              end
              return "\n\tno case-insensitive file for " .. tostring(modname)
            end)
            """
        )

    def add_trigger(self, trig: Trigger) -> None:
        with self._lock:
            if trig.name:
                self.triggers = [t for t in self.triggers if t.name != trig.name]
            self.triggers.append(trig)
            self.triggers.sort(key=lambda t: t.sequence)

    def add_alias(self, alias: Alias) -> None:
        with self._lock:
            if alias.name:
                self.aliases = [a for a in self.aliases if a.name != alias.name]
            self.aliases.append(alias)
            self.aliases.sort(key=lambda a: a.sequence)

    def load_soundpack(self, folder: str | Path) -> SoundpackInfo:
        """Load a soundpack folder: index sounds and load its .mcl/.xml plugins."""
        info = discover_soundpack(folder)
        self.soundpack = info
        _repair_empty_prometheus_config(info.root)
        self.audio.sound_index = info.sound_index
        if self._on_demand_fetcher is not None:
            self.audio.sound_index.add_root(self._on_demand_fetcher.cache_root)

        self._lua_search_dirs = []
        lua_paths: list[str] = []
        for sub in ("lua", "worlds/plugins", "Worlds/plugins", "worlds", "Worlds", ""):
            cand = (info.root / sub) if sub else info.root
            if cand.is_dir():
                resolved = cand.resolve()
                if resolved not in self._lua_search_dirs:
                    self._lua_search_dirs.append(resolved)
                lua_paths.append(str(resolved / "?.lua"))
                lua_paths.append(str(resolved / "?" / "init.lua"))
        if lua_paths:
            joined = ";".join(lua_paths)
            self._lua_exec(
                f'package.path = {joined!r} .. ";" .. package.path',
                label="package.path",
            )

        for mcl in info.mcl_files:
            self.load_xml_file(mcl)
        for xml_file in info.xml_plugins:
            self.load_xml_file(xml_file)

        self._lua_call("OnPluginInstall")
        return info

    def _should_skip_xml(self, xml_path: Path, raw_text: str) -> bool:
        if xml_path.name.lower() in _SKIP_PLUGIN_NAMES:
            return True
        # Skip Windows DLL audio/TTS bridge plugins that conflict with Sona MUD's native bridges
        if re.search(r'package\.loadlib\s*\(\s*["\'](?:audio|MushReader|Tolk)[^"\']*\.dll', raw_text, re.I):
            return True
        return False

    def load_xml_file(self, xml_path: str | Path, is_include: bool = False) -> bool:
        """Load a MUSHclient .mcl or .xml plugin file, resolving <include> tags recursively."""
        p = Path(xml_path).resolve()
        if not p.is_file():
            return False
        if p in self._loaded_xml_paths:
            return True
        self._loaded_xml_paths.add(p)

        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")

        if not is_include and self._should_skip_xml(p, text):
            self._log_compat(f"Skipped Windows DLL wrapper plugin {p.name} (handled natively).")
            return True

        text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.IGNORECASE)
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            self._log_compat(f"XML parse error in {p.name}: {exc}")
            return False

        # Skip non-MUSHclient XML files (e.g. Mudlet packages)
        if root.tag.lower() not in ("muclient", "world", "triggers", "aliases"):
            return False

        plugin_el = root.find("plugin")
        plugin_id = ""
        plugin_name = p.stem
        if plugin_el is not None:
            plugin_id = plugin_el.attrib.get("id", p.stem)
            plugin_name = plugin_el.attrib.get("name", p.stem)
            self.plugins[plugin_id] = {"id": plugin_id, "name": plugin_name, "path": str(p)}
            self.plugin_vars.setdefault(plugin_id, {})

        # Resolve <include name="..."/> elements first
        for inc_el in root.findall(".//include"):
            inc_name = (inc_el.attrib.get("name") or "").strip()
            if not inc_name:
                continue
            inc_path = _resolve_case_insensitive_file(p.parent, inc_name)
            if inc_path is None and self.soundpack:
                inc_path = _resolve_case_insensitive_file(self.soundpack.root, inc_name)
            if inc_path is None:
                continue
            if inc_path.suffix.lower() == ".lua":
                try:
                    code = inc_path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if code.lstrip("\ufeff \t\r\n").startswith("<"):
                    # MUSHclient always reads an include as XML: its own
                    # constants.lua is a <script> element, not bare Lua.
                    try:
                        inc_root = ET.fromstring(re.sub(r"<!DOCTYPE[^>]*>", "", code, flags=re.IGNORECASE))
                    except ET.ParseError as exc:
                        self._log_compat(f"XML parse error in {inc_path.name}: {exc}")
                        continue
                    scripts = [inc_root] if inc_root.tag.lower() == "script" else inc_root.findall(".//script")
                    for sc in scripts:
                        if (sc.text or "").strip():
                            self._lua_exec(sc.text or "", label=inc_path.name)
                else:
                    self._lua_exec(code, label=inc_path.name)
            elif inc_path.suffix.lower() in (".xml", ".mcl"):
                self.load_xml_file(inc_path, is_include=True)

        self._load_items(root, plugin_id)

        # Embedded Lua scripts
        before, self._current_plugin = self._current_plugin, plugin_id
        try:
            for script_el in root.findall(".//script"):
                code = script_el.text or ""
                if code.strip():
                    self._lua_exec(code, label=plugin_name)
        finally:
            self._current_plugin = before

        return True

    def _load_items(self, root: ET.Element, plugin_id: str = "") -> int:
        """Variables, triggers and aliases from a plugin, a world file, or
        ImportXML text. Returns how many were added."""
        added = 0

        def under(group: str, item: str) -> list[ET.Element]:
            if root.tag.lower() == group:
                return root.findall(item)
            return root.findall(f".//{group}/{item}")

        for var_el in under("variables", "variable"):
            vname = var_el.attrib.get("name", "").strip()
            if vname:
                val = var_el.text or ""
                self.variables[vname] = val
                if plugin_id:
                    self.plugin_vars.setdefault(plugin_id, {})[vname] = val
                added += 1

        # Triggers
        for trig_el in under("triggers", "trigger"):
            match = trig_el.attrib.get("match", "")
            if not match:
                continue
            send_el = trig_el.find("send")
            response = (send_el.text or "") if send_el is not None else ""
            trig = Trigger(
                name=trig_el.attrib.get("name", ""),
                match=match,
                response=response,
                script=trig_el.attrib.get("script", ""),
                send_to=int(trig_el.attrib.get("send_to", SEND_TO_WORLD) or 0),
                enabled=_parse_bool(trig_el.attrib.get("enabled"), default=True),
                is_regex=_parse_bool(trig_el.attrib.get("regexp"), default=False),
                ignore_case=_parse_bool(trig_el.attrib.get("ignore_case"), default=False),
                omit_from_output=_parse_bool(trig_el.attrib.get("omit_from_output"), default=False),
                keep_evaluating=_parse_bool(trig_el.attrib.get("keep_evaluating"), default=False),
                group=trig_el.attrib.get("group", ""),
                sequence=int(trig_el.attrib.get("sequence", 100) or 100),
                plugin_id=plugin_id,
            )
            trig.compile()
            self.add_trigger(trig)
            added += 1

        # Aliases
        for al_el in under("aliases", "alias"):
            match = al_el.attrib.get("match", "")
            if not match:
                continue
            send_el = al_el.find("send")
            response = (send_el.text or "") if send_el is not None else ""
            al = Alias(
                name=al_el.attrib.get("name", ""),
                match=match,
                response=response,
                script=al_el.attrib.get("script", ""),
                send_to=int(al_el.attrib.get("send_to", SEND_TO_WORLD) or 0),
                enabled=_parse_bool(al_el.attrib.get("enabled"), default=True),
                is_regex=_parse_bool(al_el.attrib.get("regexp"), default=False),
                ignore_case=_parse_bool(al_el.attrib.get("ignore_case"), default=False),
                keep_evaluating=_parse_bool(al_el.attrib.get("keep_evaluating"), default=False),
                group=al_el.attrib.get("group", ""),
                sequence=int(al_el.attrib.get("sequence", 100) or 100),
                plugin_id=plugin_id,
            )
            al.compile()
            self.add_alias(al)
            added += 1
        return added

    def import_xml_text(self, text: str) -> int:
        """ImportXML(text) in a script: its triggers, aliases and variables.
        Returns how many were added, as MUSHclient does (-1 if not XML)."""
        body = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", text or "", flags=re.IGNORECASE)
        try:
            root = ET.fromstring(f"<muclient>{body}</muclient>")
        except ET.ParseError as exc:
            self._log_compat(f"ImportXML: not XML ({exc})")
            return -1
        return self._load_items(root)

    def _dispatch_action(
        self,
        response: str,
        script_fn: str,
        send_to: int,
        match: Optional[re.Match[str]] = None,
        line: str = "",
        item_name: str = "",
        plugin_id: str = "",
    ) -> None:
        # Triggers a script adds belong to the plugin whose script it is.
        before, self._current_plugin = self._current_plugin, plugin_id
        try:
            self._dispatch_in_plugin(response, script_fn, send_to, match, line, item_name)
        finally:
            self._current_plugin = before

    def _dispatch_in_plugin(
        self,
        response: str,
        script_fn: str,
        send_to: int,
        match: Optional[re.Match[str]],
        line: str,
        item_name: str,
    ) -> None:
        to_script = send_to in (SEND_TO_SCRIPT, SEND_TO_SCRIPT_AFTER_OMIT)
        text = (
            self._substitute_wildcards(response, match, for_script=to_script)
            if (response and match)
            else response
        )
        if text:
            if to_script:
                self._lua_exec(text, label=item_name or "trigger_script")
            elif send_to == SEND_TO_OUTPUT:
                self._on_note(text)
            elif send_to in (SEND_TO_COMMAND, SEND_TO_EXECUTE):
                self.process_user_command(text)
            elif send_to in _SEND_TO_GAME:
                for subline in text.splitlines():
                    self._on_send(subline)
            else:
                # Notepad, log file, status line, variable: kept out of the game.
                pass
        if script_fn:
            wildcards = self._lua.table()
            if match is not None:
                wildcards[0] = match.group(0)
                for idx, grp in enumerate(match.groups(), start=1):
                    wildcards[idx] = grp or ""
            self._lua_call(script_fn, item_name, line, wildcards)

    def _play_or_fetch_cosmic_rage(
        self,
        rel_path: str,
        loop: bool,
        pan: float,
        vol: float,
        pitch: float,
        sound_id: str,
    ) -> int:
        # Stop any previous voice using the same Cosmic Rage sound ID
        if sound_id and sound_id in self._sphook_voices:
            self.audio.stop(self._sphook_voices.pop(sound_id))

        is_amb = loop or rel_path.lower().startswith(("music/", "ambience/", "ambiance/"))
        handle = self.audio.play(
            rel_path,
            loop=loop,
            pan=pan,
            vol=vol,
            pitch=pitch,
            is_ambience=is_amb,
        )
        if handle > 0:
            if sound_id:
                self._sphook_voices[sound_id] = handle
            return handle

        # Not on disk yet: fetch on demand from Nathan Tech's backend if enabled
        fetcher = self._on_demand_fetcher
        if fetcher is not None:
            def _on_ready(downloaded_path: Path) -> None:
                self.audio.sound_index.add_root(fetcher.cache_root)
                h = self.audio.play(
                    str(downloaded_path),
                    loop=loop,
                    pan=pan,
                    vol=vol,
                    pitch=pitch,
                    is_ambience=is_amb,
                )
                if h > 0 and sound_id:
                    self._sphook_voices[sound_id] = h

            fetcher.fetch_async(rel_path, _on_ready)
        return 0

    def _handle_cosmic_rage_protocol(self, line: str) -> Optional[bool]:
        """Handle Cosmic Rage's native $sphook, $buffer, and login registration lines.

        Returns False to gag the line, True to display the line, or None if not a Cosmic Rage line.
        """
        stripped = line.strip()

        m = _COSMIC_RAGE_SPHOOK_RE.match(stripped)
        if m:
            action = m.group(1).lower()
            path = m.group(2).strip()
            vol_s, pitch_s, pan_s, sid = m.group(3), m.group(4), m.group(5), m.group(6)
            if sid.lower() == "na":
                sid = ""
            if action == "stop":
                if sid and sid in self._sphook_voices:
                    self.audio.stop(self._sphook_voices.pop(sid))
                elif not sid:
                    self.audio.stop_all()
                return False
            if action in ("play", "loop"):
                try:
                    vol = float(vol_s)
                except ValueError:
                    vol = 50.0
                try:
                    raw_pitch = float(pitch_s)
                    # Cosmic Rage sends pitch as 1.0 or percentage/Hz (100 = normal, 44100 = normal)
                    if raw_pitch <= 0:
                        pitch = 1.0
                    elif raw_pitch > 500.0:
                        pitch = raw_pitch / 44100.0
                    elif raw_pitch > 4.0:
                        pitch = raw_pitch / 100.0
                    else:
                        pitch = raw_pitch
                except ValueError:
                    pitch = 1.0
                try:
                    pan = float(pan_s)
                except ValueError:
                    pan = 0.0
                self._play_or_fetch_cosmic_rage(
                    path,
                    loop=(action == "loop"),
                    pan=pan,
                    vol=vol,
                    pitch=pitch,
                    sound_id=sid,
                )
                return False
            return False

        mb = _COSMIC_RAGE_BUFFER_RE.match(stripped)
        if mb:
            msg = mb.group(1).strip()
            if msg:
                self.history.add("Buffers", msg)
                self.speech.say(msg, interrupt=False)
            return False

        if stripped.startswith("$soundpack mudlet last version:"):
            return False

        if _COSMIC_RAGE_WELCOME_RE.match(stripped):
            self._play_or_fetch_cosmic_rage(
                "music/intromusic/defaultintro",
                loop=True,
                pan=0.0,
                vol=30.0,
                pitch=1.0,
                sound_id="__cr_intro__",
            )
            return True

        for marker in _COSMIC_RAGE_LOGIN_MARKERS:
            if marker in stripped:
                self.audio.stop_all()
                self._sphook_voices.clear()
                self._on_send("@sp-register mudlet")
                return True

        return None

    def _handle_msp_protocol(self, line: str) -> bool:
        """Handle MUD Sound Protocol (!!SOUND(...) and !!MUSIC(...)) lines natively."""
        stripped = line.strip()
        m = re.match(r"^!!(SOUND|MUSIC)\(([^)]*)\)$", stripped, flags=re.IGNORECASE)
        if not m:
            return False
        kind = m.group(1).upper()
        body = m.group(2).strip()
        if not body:
            return True
        tokens = body.split()
        fname = tokens[0]
        if fname.lower() == "off":
            self.audio.stop_all()
            return True

        vol = 100.0
        loop = kind == "MUSIC"
        pan = 0.0
        for tok in tokens[1:]:
            if "=" not in tok:
                continue
            k, v = tok.split("=", 1)
            ku = k.upper()
            try:
                if ku == "V":
                    vol = float(v)
                elif ku == "L":
                    loop = int(v) < 0
                elif ku == "PAN":
                    pan = float(v)
            except ValueError:
                continue

        self.audio.play(
            fname,
            loop=loop,
            pan=pan,
            vol=vol,
            is_ambience=(kind == "MUSIC"),
        )
        return True

    def _handle_soundpack_fallback(self, line: str) -> bool:
        """Fallback handler for generic #$#soundpack play/loop/stop lines."""
        stripped = line.strip()
        low = stripped.lower()
        if not (low.startswith("#$#soundpack ") or low.startswith("#$#sound ")):
            return False
        try:
            tokens = [t.strip('"').strip("'") for t in shlex.split(stripped, posix=False)]
        except ValueError:
            tokens = stripped.split()
        if len(tokens) < 2:
            return True

        action = tokens[1].lower()
        rest = tokens[2:]
        kv: dict[str, str] = {}
        pos: list[str] = []
        for tok in rest:
            if "=" in tok:
                k, v = tok.split("=", 1)
                kv[k.lower()] = v
            else:
                pos.append(tok)

        if action in ("stop", "stopall", "stop_all"):
            if pos and pos[0].isdigit():
                self.audio.stop(int(pos[0]))
            else:
                self.audio.stop_all()
            return True

        if action in ("play", "loop", "ambience", "music", "play3d"):
            fname = kv.get("file") or kv.get("sound") or (pos[0] if pos else "")
            if not fname:
                return True
            vol = float(kv.get("vol", kv.get("volume", "100")))
            pitch = float(kv.get("pitch", "1.0"))
            loop = action in ("loop", "ambience", "music") or kv.get("loop", "0").lower() in ("1", "true", "yes", "y")
            is_amb = action in ("ambience", "music") or kv.get("ambience", "0").lower() in ("1", "true", "yes")
            if action == "play3d" or ("x" in kv or "y" in kv or "z" in kv):
                x = float(kv.get("x", "0"))
                y = float(kv.get("y", "0"))
                z = float(kv.get("z", "-1"))
                self.audio.play_3d(fname, x=x, y=y, z=z, loop=loop, vol=vol, pitch=pitch, is_ambience=is_amb)
            else:
                pan = float(kv.get("pan", "0"))
                self.audio.play(fname, loop=loop, pan=pan, vol=vol, pitch=pitch, is_ambience=is_amb)
            return True

        # Always gag raw #$#soundpack OOB protocol lines from spoken output
        return True

    def process_server_line(self, line: str) -> bool:
        """Process one incoming server line. Returns True if line should be displayed/spoken."""
        cr_result = self._handle_cosmic_rage_protocol(line)
        if cr_result is not None:
            return cr_result

        if self._handle_msp_protocol(line):
            return False

        gagged = False
        matched_any = False
        with self._lock:
            triggers = list(self.triggers)

        # As in MUSHclient, the world and each plugin look at the line on
        # their own: a trigger without "keep evaluating" stops the rest of
        # its own plugin's triggers, not another plugin's.
        stopped: set[str] = set()
        for trig in triggers:
            if not trig.enabled or trig.compiled is None or trig.plugin_id in stopped:
                continue
            m = trig.compiled.search(line)
            if m is None:
                continue
            matched_any = True
            if trig.omit_from_output:
                gagged = True
            self._dispatch_action(
                trig.response,
                trig.script,
                trig.send_to,
                match=m,
                line=line,
                item_name=trig.name,
                plugin_id=trig.plugin_id,
            )
            if not trig.keep_evaluating:
                stopped.add(trig.plugin_id)

        if not matched_any and self._handle_soundpack_fallback(line):
            return False

        # Never speak raw #$#soundpack lines even if a trigger didn't set omit_from_output
        if line.strip().lower().startswith("#$#soundpack "):
            return False

        return not gagged

    def process_gmcp(self, package: str, data: Any) -> None:
        self._lua_call("OnGMCP", package, str(data) if data is not None else "")

    def accelerator_for(self, key: Any) -> Optional[tuple[str, int]]:
        """What the soundpack set for this key with Accelerator or
        AcceleratorTo (see keys.py), or None. The last one set wins."""
        from .keys import parse_accelerator

        with self._lock:
            items = list(self.accelerators.items())
        found = None
        for text, action in items:
            if parse_accelerator(text) == key:
                found = action
        return found

    def run_accelerator(self, send: str, send_to: int) -> None:
        """Do what a soundpack key is for, as MUSHclient does when it is pressed."""
        self._dispatch_action(send, "", send_to, item_name="Accelerator")

    def process_user_command(self, raw_cmd: str, stack_char: str = ";") -> None:
        if stack_char and stack_char in raw_cmd and not raw_cmd.startswith("/"):
            parts = [p.strip() for p in raw_cmd.split(stack_char)]
            for part in parts:
                if part:
                    self._process_single_command(part)
            return
        self._process_single_command(raw_cmd)

    def _process_single_command(self, cmd: str) -> None:
        with self._lock:
            aliases = list(self.aliases)

        matched = False
        for al in aliases:
            if not al.enabled or al.compiled is None:
                continue
            m = al.compiled.search(cmd)
            if m is None:
                continue
            matched = True
            self._dispatch_action(
                al.response,
                al.script,
                al.send_to,
                match=m,
                line=cmd,
                item_name=al.name,
                plugin_id=al.plugin_id,
            )
            if not al.keep_evaluating:
                return
        if not matched:
            self._on_send(cmd)

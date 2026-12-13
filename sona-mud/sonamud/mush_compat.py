"""MUSHclient / MUSH-Z compatibility runtime (XML plugins, Lua 5.1, MushReader, LuaAudio)."""

from __future__ import annotations

import os
import re
import shlex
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
from .soundpack import SoundpackInfo, discover_soundpack
from .speech import SpeechBridge
from .worlds import state_dir

# MUSHclient trigger / alias flags (subset used by soundpacks)
TRIGGER_ENABLED = 1
TRIGGER_KEEP_EVALUATING = 8
TRIGGER_IGNORE_CASE = 16
TRIGGER_REGULAR_EXPRESSION = 32
TRIGGER_OMIT_FROM_OUTPUT = 128

ALIAS_ENABLED = 1
ALIAS_KEEP_EVALUATING = 8
ALIAS_IGNORE_CASE = 16
ALIAS_REGULAR_EXPRESSION = 32

SEND_TO_WORLD = 0
SEND_TO_COMMAND = 1
SEND_TO_OUTPUT = 2
SEND_TO_SCRIPT = 12

# Common MUSHclient error codes
E_OK = 0
E_NOT_FOUND = 30016


def _wildcard_to_regex(pattern: str) -> str:
    """Convert a MUSHclient wildcard pattern (* -> (.*)) into a regex."""
    parts = pattern.split("*")
    return "^" + "(.*?)".join(re.escape(p) for p in parts) + "$"


def _parse_bool(val: Optional[str], default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("y", "yes", "1", "true", "on")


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
    """Blind-MUD channel history buffers (All, Tells, Chat, Combat, Ship, etc.)."""

    def __init__(self, max_items: int = 300):
        self.max_items = max_items
        self.buffer_names: list[str] = ["All"]
        self.buffers: dict[str, list[str]] = {"All": []}
        self.cursors: dict[str, int] = {"All": -1}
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
            self.cursors[name] = -1
        items = self.buffers[name]
        items.append(clean)
        if len(items) > self.max_items:
            del items[: len(items) - self.max_items]
        self.cursors[name] = len(items) - 1

    def switch_buffer(self, delta: int) -> tuple[str, int]:
        if not self.buffer_names:
            return ("All", 0)
        self.current_index = (self.current_index + delta) % len(self.buffer_names)
        name = self.current_name
        return (name, len(self.buffers[name]))

    def step_item(self, delta: int) -> Optional[str]:
        name = self.current_name
        items = self.buffers.get(name, [])
        if not items:
            return None
        cur = self.cursors.get(name, len(items) - 1)
        if cur < 0:
            cur = len(items) - 1
        else:
            cur = max(0, min(len(items) - 1, cur + delta))
        self.cursors[name] = cur
        return items[cur]

    def get_recent(self, one_based_from_end: int, buffer_name: str = "All") -> Optional[str]:
        """Alt+1..0 review: 1 is newest line, 10 is 10th newest."""
        items = self.buffers.get(buffer_name, [])
        idx = len(items) - int(one_based_from_end)
        if 0 <= idx < len(items):
            return items[idx]
        return None


class MushRuntime:
    """Executes MUSHclient XML/MCL plugins, Lua 5.1 scripts, triggers, and soundpacks."""

    def __init__(
        self,
        audio: AudioEngine,
        speech: SpeechBridge,
        history: Optional[HistoryManager] = None,
        on_send: Optional[Callable[[str], None]] = None,
        on_note: Optional[Callable[[str], None]] = None,
        compat_log_path: Optional[Path] = None,
    ):
        self.audio = audio
        self.speech = speech
        self.history = history or HistoryManager()
        self._on_send = on_send or (lambda _s: None)
        self._on_note = on_note or (lambda _s: None)
        self._compat_log_path = compat_log_path or (state_dir() / "compat.log")

        self.soundpack: Optional[SoundpackInfo] = None
        self.variables: dict[str, str] = {}
        self.plugin_vars: dict[str, dict[str, str]] = {}
        self.plugins: dict[str, dict[str, Any]] = {}
        self.triggers: list[Trigger] = []
        self.aliases: list[Alias] = []
        self.timers: dict[str, MudTimer] = {}
        self.accelerators: dict[str, tuple[str, int]] = {}
        self._one_shot_timers: list[threading.Timer] = []
        self._lock = threading.RLock()
        self._start_time = time.monotonic()

        self._lua = _lupa.LuaRuntime(unpack_returned_tuples=True)
        self._install_lua_environment()

    def close(self) -> None:
        with self._lock:
            for t in list(self.timers.values()):
                if t._timer:
                    t._timer.cancel()
                    t._timer = None
            self.timers.clear()
            for ot in self._one_shot_timers:
                ot.cancel()
            self._one_shot_timers.clear()

    def _log_compat(self, message: str) -> None:
        try:
            self._compat_log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._compat_log_path, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass

    def _substitute_wildcards(self, template: str, match: re.Match[str]) -> str:
        groups = match.groups()
        out = template.replace("%0", match.group(0))
        for idx, val in enumerate(groups, start=1):
            out = out.replace(f"%{idx}", val or "")
        return out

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
            # ColourNote(fg, bg, text, fg2, bg2, text2, ...)
            parts = [str(args[i]) for i in range(2, len(args), 3)]
            if not parts and args:
                parts = [str(args[-1])]
            rt._on_note("".join(parts))
            return E_OK

        def w_execute(cmd: Any = "") -> int:
            rt.process_user_command(str(cmd))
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
            if code in (56, 57, 58, 59, 60, 66, 67, 68, 74):
                return root + os.sep
            if code == 2:
                return "Sona MUD"
            if code == 61:
                return "127.0.0.1"
            if code == 72:
                return "1.0"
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
                keep_evaluating=bool(fl & TRIGGER_KEEP_EVALUATING) or True,
                sequence=int(sequence or 100),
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
            rt.accelerators[str(key).lower()] = (str(send), int(send_to))
            return E_OK

        def w_is_plugin_installed(pid: Any) -> bool:
            p = str(pid).lower()
            if p in ("925cdd0331023d9f0b8f05a7", "mushreader", "luaaudio", "output_functions"):
                return True
            return str(pid) in rt.plugins

        def w_call_plugin(pid: Any, routine: Any, *args: Any) -> tuple[int, Any]:
            r = str(routine)
            r_low = r.lower()
            # Built-in MushReader / TTS plugin routing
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
            # Fall back to calling global Lua routine
            res = rt._lua_call(r, *args)
            return (E_OK, res)

        def w_replace(src: Any, old: Any, new: Any, replace_all: Any = True) -> str:
            s = str(src)
            o = str(old)
            n = str(new)
            return s.replace(o, n) if bool(replace_all) else s.replace(o, n, 1)

        def w_trim(src: Any) -> str:
            return str(src).strip()

        def w_log_missing(name: Any) -> None:
            rt._log_compat(f"Unimplemented world.{name} called")

        # Built-in MushReader / Tolk bridge
        def mr_say(text: Any = "", interrupt: Any = False) -> bool:
            rt.speech.say(str(text), interrupt=bool(interrupt))
            return True

        def mr_stop() -> bool:
            rt.speech.stop()
            return True

        # Built-in LuaAudio / sound bridge (backed by Steam Audio HRTF)
        def la_play(
            file_path: Any,
            loop: Any = False,
            pan: Any = 0.0,
            vol: Any = 100.0,
            pitch: Any = 1.0,
            is_ambience: Any = False,
        ) -> int:
            return rt.audio.play(
                str(file_path),
                loop=bool(loop),
                pan=float(pan or 0.0),
                vol=float(100.0 if vol is None else vol),
                pitch=float(1.0 if pitch is None else pitch),
                is_ambience=bool(is_ambience),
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
                loop=bool(loop),
                vol=float(100.0 if vol is None else vol),
                pitch=float(1.0 if pitch is None else pitch),
                is_ambience=bool(is_ambience),
            )

        def la_play_delay(
            file_path: Any,
            delay: Any = 0.0,
            loop: Any = False,
            pan: Any = 0.0,
            vol: Any = 100.0,
            pitch: Any = 1.0,
        ) -> int:
            rt.audio.play_delay(
                str(file_path),
                delay_seconds=float(delay or 0.0),
                loop=bool(loop),
                pan=float(pan or 0.0),
                vol=float(100.0 if vol is None else vol),
                pitch=float(1.0 if pitch is None else pitch),
            )
            return E_OK

        def la_stop(handle: Any = 0) -> bool:
            if not handle:
                rt.audio.stop_all()
                return True
            return rt.audio.stop(int(handle))

        def la_stop_all() -> bool:
            rt.audio.stop_all()
            return True

        def la_pause(handle: Any, paused: Any = True) -> bool:
            return rt.audio.pause(int(handle), bool(paused))

        def la_set_vol(handle: Any, vol: Any) -> bool:
            return rt.audio.set_vol(int(handle), float(vol))

        def la_set_pan(handle: Any, pan: Any) -> bool:
            return rt.audio.set_pan(int(handle), float(pan))

        def la_set_pos(handle: Any, x: Any, y: Any, z: Any) -> bool:
            return rt.audio.set_pos(int(handle), float(x), float(y), float(z))

        def la_set_pitch(handle: Any, pitch: Any) -> bool:
            return rt.audio.set_pitch(int(handle), float(pitch))

        def la_slide_vol(handle: Any, target: Any, secs: Any) -> bool:
            return rt.audio.slide_vol(int(handle), float(target), float(secs))

        def la_slide_pan(handle: Any, target: Any, secs: Any) -> bool:
            return rt.audio.slide_pan(int(handle), float(target), float(secs))

        def la_is_playing(handle: Any) -> bool:
            return rt.audio.is_playing(int(handle))

        def la_set_hrtf(enabled: Any) -> bool:
            return rt.audio.set_hrtf(bool(enabled))

        def la_load_sofa(path: Any = "") -> bool:
            p = str(path).strip() if path else None
            return rt.audio.load_sofa(p)

        # History helper for Lua plugins
        def hist_add(buf: Any, text: Any = None) -> bool:
            if text is None:
                rt.history.add("All", str(buf))
            else:
                rt.history.add(str(buf), str(text))
            return True

        g = self._lua.globals()
        g._py_send = w_send
        g._py_note = w_note
        g._py_colour_note = w_colour_note
        g._py_execute = w_execute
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
        g._py_log_missing = w_log_missing

        g._py_mr_say = mr_say
        g._py_mr_stop = mr_stop
        g._py_la_play = la_play
        g._py_la_play_3d = la_play_3d
        g._py_la_play_delay = la_play_delay
        g._py_la_stop = la_stop
        g._py_la_stop_all = la_stop_all
        g._py_la_pause = la_pause
        g._py_la_set_vol = la_set_vol
        g._py_la_set_pan = la_set_pan
        g._py_la_set_pos = la_set_pos
        g._py_la_set_pitch = la_set_pitch
        g._py_la_slide_vol = la_slide_vol
        g._py_la_slide_pan = la_slide_pan
        g._py_la_is_playing = la_is_playing
        g._py_la_set_hrtf = la_set_hrtf
        g._py_la_load_sofa = la_load_sofa
        g._py_hist_add = hist_add

        self._lua.execute(
            """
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
              execute = 10, variable = 11, script = 12, speedwalk = 13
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
            }

            setmetatable(world, {
              __index = function(t, k)
                return function(...)
                  _py_log_missing(tostring(k))
                  return 0
                end
              end
            })

            -- Expose MUSHclient globals directly
            for k, v in pairs(world) do
              _G[k] = v
            end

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

            -- Built-in LuaAudio / sound replacement (Steam Audio HRTF)
            LuaAudio = {
              play = function(f, loop, pan, vol, pitch, amb)
                return _py_la_play(f, loop or false, pan or 0, vol, pitch, amb or false)
              end,
              play3D = function(f, x, y, z, loop, vol, pitch, amb)
                return _py_la_play_3d(f, x or 0, y or 0, z, loop or false, vol, pitch, amb or false)
              end,
              playDelay = function(f, d, loop, pan, vol, pitch)
                return _py_la_play_delay(f, d or 0, loop or false, pan or 0, vol, pitch)
              end,
              stop = function(h) return _py_la_stop(h or 0) end,
              stopAll = function() return _py_la_stop_all() end,
              pause = function(h, p) return _py_la_pause(h, p == nil and true or p) end,
              setVol = function(h, v) return _py_la_set_vol(h, v) end,
              setPan = function(h, p) return _py_la_set_pan(h, p) end,
              setPos = function(h, x, y, z) return _py_la_set_pos(h, x, y, z) end,
              setPitch = function(h, p) return _py_la_set_pitch(h, p) end,
              slideVol = function(h, t, s) return _py_la_slide_vol(h, t, s) end,
              slidePan = function(h, t, s) return _py_la_slide_pan(h, t, s) end,
              isPlaying = function(h) return _py_la_is_playing(h) end,
              setHRTF = function(e) return _py_la_set_hrtf(e) end,
              loadSOFA = function(p) return _py_la_load_sofa(p or "") end,
            }
            sound = LuaAudio
            audio = LuaAudio

            History = {
              add = function(buf, txt) return _py_hist_add(buf, txt) end,
              add_to_buffer = function(buf, txt) return _py_hist_add(buf, txt) end,
            }

            -- Minimal bitwise library shim for Lua 5.1 MUSHclient plugins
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

            package.preload["audio"] = function() return LuaAudio end
            package.preload["sound"] = function() return LuaAudio end
            package.preload["luaaudio"] = function() return LuaAudio end
            package.preload["mushreader"] = function() return MushReader end
            package.preload["tolk"] = function() return MushReader end
            package.preload["ppi"] = function()
              return {
                Load = function(pid)
                  return {
                    say = MushReader.say,
                    speak = MushReader.say,
                    stop = MushReader.stop,
                    add = History.add,
                  }
                end,
                Expose = function() end,
                Refresh = function() end,
              }
            end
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
        self.audio.sound_index = info.sound_index

        # Add soundpack lua folders to Lua package.path
        lua_paths: list[str] = []
        for sub in ("", "lua", "worlds", "worlds/plugins", "Worlds/plugins"):
            cand = info.root / sub if sub else info.root
            if cand.is_dir():
                lua_paths.append(str(cand / "?.lua"))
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
        return info

    def load_xml_file(self, xml_path: str | Path) -> bool:
        """Load a MUSHclient .mcl or .xml plugin file."""
        p = Path(xml_path)
        if not p.is_file():
            return False
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")

        # Strip DOCTYPE if present (common in MUSHclient .xml files)
        text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.IGNORECASE)
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            self._log_compat(f"XML parse error in {p.name}: {exc}")
            return False

        plugin_el = root.find("plugin")
        plugin_id = ""
        plugin_name = p.stem
        if plugin_el is not None:
            plugin_id = plugin_el.attrib.get("id", p.stem)
            plugin_name = plugin_el.attrib.get("name", p.stem)
            self.plugins[plugin_id] = {"id": plugin_id, "name": plugin_name, "path": str(p)}
            self.plugin_vars.setdefault(plugin_id, {})

        # Variables
        for var_el in root.findall(".//variables/variable"):
            vname = var_el.attrib.get("name", "").strip()
            if vname:
                val = var_el.text or ""
                self.variables[vname] = val
                if plugin_id:
                    self.plugin_vars[plugin_id][vname] = val

        # Triggers
        for trig_el in root.findall(".//triggers/trigger"):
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
                keep_evaluating=_parse_bool(trig_el.attrib.get("keep_evaluating"), default=True),
                group=trig_el.attrib.get("group", ""),
                sequence=int(trig_el.attrib.get("sequence", 100) or 100),
                plugin_id=plugin_id,
            )
            trig.compile()
            self.add_trigger(trig)

        # Aliases
        for al_el in root.findall(".//aliases/alias"):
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

        # Embedded Lua scripts
        for script_el in root.findall(".//script"):
            code = script_el.text or ""
            if code.strip():
                self._lua_exec(code, label=plugin_name)

        return True

    def _dispatch_action(self, response: str, script_fn: str, send_to: int, match: Optional[re.Match[str]] = None, line: str = "", item_name: str = "") -> None:
        text = self._substitute_wildcards(response, match) if (response and match) else response
        if text:
            if send_to == SEND_TO_SCRIPT:
                self._lua_exec(text, label=item_name or "trigger_script")
            elif send_to == SEND_TO_OUTPUT:
                self._on_note(text)
            elif send_to == SEND_TO_COMMAND:
                self.process_user_command(text)
            else:
                for subline in text.splitlines():
                    self._on_send(subline)
        if script_fn:
            wildcards = self._lua.table()
            if match is not None:
                wildcards[0] = match.group(0)
                for idx, grp in enumerate(match.groups(), start=1):
                    wildcards[idx] = grp or ""
            self._lua_call(script_fn, item_name, line, wildcards)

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

    def _handle_soundpack_protocol(self, line: str) -> bool:
        """Handle Prometheus/Cosmic Rage/MOO #$#soundpack and MSP lines natively with Steam Audio HRTF."""
        if self._handle_msp_protocol(line):
            return True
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

        return True

    def process_server_line(self, line: str) -> bool:
        """Process one incoming server line. Returns True if line should be displayed/spoken."""
        if self._handle_soundpack_protocol(line):
            return False

        gagged = False
        with self._lock:
            triggers = list(self.triggers)

        for trig in triggers:
            if not trig.enabled or trig.compiled is None:
                continue
            m = trig.compiled.search(line)
            if m is None:
                continue
            if trig.omit_from_output:
                gagged = True
            self._dispatch_action(
                trig.response,
                trig.script,
                trig.send_to,
                match=m,
                line=line,
                item_name=trig.name,
            )
            if not trig.keep_evaluating:
                break

        return not gagged

    def process_gmcp(self, package: str, data: Any) -> None:
        """Forward GMCP packets to Lua OnPluginBroadcast / OnGMCP if defined."""
        self._lua_call("OnGMCP", package, str(data) if data is not None else "")

    def process_user_command(self, raw_cmd: str, stack_char: str = ";") -> None:
        """Process a user command through aliases and command stacking."""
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
            )
            if not al.keep_evaluating:
                return
        if not matched:
            self._on_send(cmd)

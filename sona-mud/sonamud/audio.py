"""Spatial audio engine wrapper around libsonamudaudio.so (Steam Audio HRTF)."""

from __future__ import annotations

import ctypes
import os
import threading
from pathlib import Path
from typing import Optional


def find_audio_library() -> Optional[str]:
    """Locate libsonamudaudio.so via env var or beside the package."""
    env_path = os.environ.get("SONA_MUD_AUDIO_LIB", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "libsonamudaudio.so",
        here.parent.parent / "lib" / "libsonamudaudio.so",
        Path("/run/current-system/sw/lib/libsonamudaudio.so"),
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def _bind_lib(path: str) -> ctypes.CDLL:
    lib = ctypes.CDLL(path)
    c_vp = ctypes.c_void_p
    c_cp = ctypes.c_char_p
    c_i = ctypes.c_int
    c_f = ctypes.c_float

    lib.sm_create.argtypes = [c_i]
    lib.sm_create.restype = c_vp

    lib.sm_destroy.argtypes = [c_vp]
    lib.sm_destroy.restype = None

    lib.sm_set_hrtf.argtypes = [c_vp, c_i]
    lib.sm_set_hrtf.restype = c_i

    lib.sm_get_hrtf.argtypes = [c_vp]
    lib.sm_get_hrtf.restype = c_i

    lib.sm_load_sofa.argtypes = [c_vp, c_cp]
    lib.sm_load_sofa.restype = c_i

    lib.sm_set_master_vol.argtypes = [c_vp, c_f]
    lib.sm_set_master_vol.restype = None

    lib.sm_set_ambience_vol.argtypes = [c_vp, c_f]
    lib.sm_set_ambience_vol.restype = None

    lib.sm_set_muted.argtypes = [c_vp, c_i]
    lib.sm_set_muted.restype = None

    lib.sm_play.argtypes = [c_vp, c_cp, c_i, c_f, c_f, c_f, c_i]
    lib.sm_play.restype = c_i

    lib.sm_play_3d.argtypes = [c_vp, c_cp, c_i, c_f, c_f, c_f, c_f, c_f, c_i]
    lib.sm_play_3d.restype = c_i

    lib.sm_stop.argtypes = [c_vp, c_i]
    lib.sm_stop.restype = c_i

    lib.sm_stop_all.argtypes = [c_vp]
    lib.sm_stop_all.restype = None

    lib.sm_pause.argtypes = [c_vp, c_i, c_i]
    lib.sm_pause.restype = c_i

    lib.sm_set_vol.argtypes = [c_vp, c_i, c_f]
    lib.sm_set_vol.restype = c_i

    lib.sm_set_pan.argtypes = [c_vp, c_i, c_f]
    lib.sm_set_pan.restype = c_i

    lib.sm_set_pos.argtypes = [c_vp, c_i, c_f, c_f, c_f]
    lib.sm_set_pos.restype = c_i

    lib.sm_set_pitch.argtypes = [c_vp, c_i, c_f]
    lib.sm_set_pitch.restype = c_i

    lib.sm_slide_vol.argtypes = [c_vp, c_i, c_f, c_f]
    lib.sm_slide_vol.restype = c_i

    lib.sm_slide_pan.argtypes = [c_vp, c_i, c_f, c_f]
    lib.sm_slide_pan.restype = c_i

    lib.sm_is_playing.argtypes = [c_vp, c_i]
    lib.sm_is_playing.restype = c_i

    lib.sm_render_frames.argtypes = [c_vp, ctypes.POINTER(c_f), c_i]
    lib.sm_render_frames.restype = c_i

    return lib


class SoundIndex:
    """Case-insensitive resolver for Windows-style soundpack paths on Linux."""

    AUDIO_EXTS = (".wav", ".ogg", ".flac", ".mp3", ".opus", ".aiff", ".aif")

    def __init__(self, roots: Optional[list[str | Path]] = None):
        self._roots: list[Path] = []
        self._by_rel: dict[str, str] = {}
        self._by_stem_rel: dict[str, str] = {}
        self._by_name: dict[str, str] = {}
        if roots:
            self.set_roots(roots)

    def set_roots(self, roots: list[str | Path]) -> None:
        self._roots = [Path(r).expanduser().resolve() for r in roots if r]
        self.rebuild()

    def add_root(self, root: str | Path) -> None:
        p = Path(root).expanduser().resolve()
        if p not in self._roots:
            self._roots.append(p)
            self._scan_root(p)

    def rebuild(self) -> None:
        self._by_rel.clear()
        self._by_stem_rel.clear()
        self._by_name.clear()
        for root in self._roots:
            self._scan_root(root)

    def _scan_root(self, root: Path) -> None:
        if not root.is_dir():
            return
        for dirpath, _dirnames, filenames in os.walk(root):
            dp = Path(dirpath)
            for fname in filenames:
                low_ext = os.path.splitext(fname)[1].lower()
                if low_ext not in self.AUDIO_EXTS:
                    continue
                full = str(dp / fname)
                rel = os.path.relpath(full, root).replace("\\", "/").lower()
                self._by_rel.setdefault(rel, full)
                no_ext = os.path.splitext(rel)[0]
                self._by_stem_rel.setdefault(no_ext, full)
                self._by_name.setdefault(fname.lower(), full)

                # Also index relative to a "sounds/" subfolder if present
                if rel.startswith("sounds/"):
                    sub = rel[len("sounds/"):]
                    self._by_rel.setdefault(sub, full)
                    self._by_stem_rel.setdefault(os.path.splitext(sub)[0], full)

    def resolve(self, raw_path: str) -> Optional[str]:
        """Resolve a Windows or Unix sound path, with case-insensitive fallback."""
        if not raw_path:
            return None
        cleaned = raw_path.strip().strip('"').strip("'").replace("\\", "/")
        if not cleaned:
            return None
        # Direct existing file path
        if os.path.isfile(cleaned):
            return os.path.abspath(cleaned)

        # Strip Windows drive letter or leading ./ or /
        if len(cleaned) >= 2 and cleaned[1] == ":" and cleaned[0].isalpha():
            cleaned = cleaned[2:]
        cleaned = cleaned.lstrip("/")
        while cleaned.startswith("./"):
            cleaned = cleaned[2:]

        low = cleaned.lower()

        # Exact relative match
        if low in self._by_rel:
            return self._by_rel[low]

        # Try stripping common MUSHclient prefixes like worlds/sounds/ or sounds/
        for prefix in ("worlds/sounds/", "world/sounds/", "sounds/"):
            if low.startswith(prefix):
                sub = low[len(prefix):]
                if sub in self._by_rel:
                    return self._by_rel[sub]
                sub_stem = os.path.splitext(sub)[0]
                if sub_stem in self._by_stem_rel:
                    return self._by_stem_rel[sub_stem]

        # Try without extension (some soundpacks omit .wav/.ogg)
        stem = os.path.splitext(low)[0]
        if stem in self._by_stem_rel:
            return self._by_stem_rel[stem]

        # Try matching any suffix path (e.g. "c:/mush/worlds/prom/sounds/foo.wav")
        parts = low.split("/")
        for i in range(1, len(parts)):
            tail = "/".join(parts[i:])
            if tail in self._by_rel:
                return self._by_rel[tail]
            tail_stem = os.path.splitext(tail)[0]
            if tail_stem in self._by_stem_rel:
                return self._by_stem_rel[tail_stem]

        # Last resort: unique basename match
        base = os.path.basename(low)
        if base in self._by_name:
            return self._by_name[base]

        return None

    @property
    def count(self) -> int:
        return len(self._by_rel)


class AudioEngine:
    """High-level Steam Audio HRTF mixer for Sona MUD."""

    def __init__(
        self,
        open_device: bool = True,
        lib_path: Optional[str] = None,
        sound_index: Optional[SoundIndex] = None,
    ):
        self.sound_index = sound_index or SoundIndex()
        self._timers: list[threading.Timer] = []
        self._lock = threading.Lock()
        self._master_vol = 1.0
        self._ambience_vol = 0.8
        self._muted = False
        self._hrtf = True
        self._sofa_path: Optional[str] = None
        self._lib: Optional[ctypes.CDLL] = None
        self._ctx: Optional[int] = None

        path = lib_path or find_audio_library()
        if path:
            self._lib = _bind_lib(path)
            self._ctx = self._lib.sm_create(1 if open_device else 0)
            if self._ctx:
                self._hrtf = bool(self._lib.sm_get_hrtf(self._ctx))

    @property
    def available(self) -> bool:
        return bool(self._lib and self._ctx)

    @property
    def hrtf_enabled(self) -> bool:
        if self._lib and self._ctx:
            return bool(self._lib.sm_get_hrtf(self._ctx))
        return self._hrtf

    @property
    def master_vol(self) -> float:
        return self._master_vol

    @property
    def ambience_vol(self) -> float:
        return self._ambience_vol

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def sofa_path(self) -> Optional[str]:
        return self._sofa_path

    def close(self) -> None:
        with self._lock:
            for t in self._timers:
                t.cancel()
            self._timers.clear()
        if self._lib and self._ctx:
            self._lib.sm_destroy(self._ctx)
            self._ctx = None

    def set_hrtf(self, enabled: bool) -> bool:
        self._hrtf = bool(enabled)
        if self._lib and self._ctx:
            self._hrtf = bool(self._lib.sm_set_hrtf(self._ctx, 1 if enabled else 0))
        return self._hrtf

    def load_sofa(self, sofa_path: Optional[str]) -> bool:
        if not (self._lib and self._ctx):
            return False
        if not sofa_path:
            ok = bool(self._lib.sm_load_sofa(self._ctx, None))
            if ok:
                self._sofa_path = None
            return ok
        ok = bool(self._lib.sm_load_sofa(self._ctx, sofa_path.encode("utf-8")))
        if ok:
            self._sofa_path = sofa_path
        return ok

    def set_master_vol(self, vol: float) -> float:
        self._master_vol = max(0.0, min(2.0, float(vol)))
        if self._lib and self._ctx:
            self._lib.sm_set_master_vol(self._ctx, ctypes.c_float(self._master_vol))
        return self._master_vol

    def set_ambience_vol(self, vol: float) -> float:
        self._ambience_vol = max(0.0, min(2.0, float(vol)))
        if self._lib and self._ctx:
            self._lib.sm_set_ambience_vol(self._ctx, ctypes.c_float(self._ambience_vol))
        return self._ambience_vol

    def set_muted(self, muted: bool) -> bool:
        self._muted = bool(muted)
        if self._lib and self._ctx:
            self._lib.sm_set_muted(self._ctx, 1 if self._muted else 0)
        return self._muted

    def _resolve(self, file_path: str) -> Optional[str]:
        if not file_path:
            return None
        resolved = self.sound_index.resolve(file_path)
        if resolved:
            return resolved
        if os.path.isfile(file_path):
            return os.path.abspath(file_path)
        return None

    @staticmethod
    def _norm_vol(vol: float) -> float:
        """Accept either 0..1 float or MUSHclient/LuaAudio 0..100 scale."""
        v = float(vol)
        if v > 2.0:
            v = v / 100.0
        return max(0.0, min(2.0, v))

    def play(
        self,
        file_path: str,
        loop: bool = False,
        pan: float = 0.0,
        vol: float = 1.0,
        pitch: float = 1.0,
        is_ambience: bool = False,
    ) -> int:
        if not (self._lib and self._ctx):
            return 0
        resolved = self._resolve(file_path)
        if not resolved:
            return 0
        return int(
            self._lib.sm_play(
                self._ctx,
                resolved.encode("utf-8"),
                1 if loop else 0,
                ctypes.c_float(float(pan)),
                ctypes.c_float(self._norm_vol(vol)),
                ctypes.c_float(float(pitch)),
                1 if is_ambience else 0,
            )
        )

    def play_3d(
        self,
        file_path: str,
        x: float = 0.0,
        y: float = 0.0,
        z: float = -1.0,
        loop: bool = False,
        vol: float = 1.0,
        pitch: float = 1.0,
        is_ambience: bool = False,
    ) -> int:
        if not (self._lib and self._ctx):
            return 0
        resolved = self._resolve(file_path)
        if not resolved:
            return 0
        return int(
            self._lib.sm_play_3d(
                self._ctx,
                resolved.encode("utf-8"),
                1 if loop else 0,
                ctypes.c_float(float(x)),
                ctypes.c_float(float(y)),
                ctypes.c_float(float(z)),
                ctypes.c_float(self._norm_vol(vol)),
                ctypes.c_float(float(pitch)),
                1 if is_ambience else 0,
            )
        )

    def play_delay(
        self,
        file_path: str,
        delay_seconds: float,
        loop: bool = False,
        pan: float = 0.0,
        vol: float = 1.0,
        pitch: float = 1.0,
        is_ambience: bool = False,
    ) -> None:
        delay = max(0.0, float(delay_seconds))
        if delay <= 0.001:
            self.play(file_path, loop=loop, pan=pan, vol=vol, pitch=pitch, is_ambience=is_ambience)
            return

        def _fire() -> None:
            self.play(file_path, loop=loop, pan=pan, vol=vol, pitch=pitch, is_ambience=is_ambience)

        t = threading.Timer(delay, _fire)
        t.daemon = True
        with self._lock:
            self._timers = [x for x in self._timers if x.is_alive()]
            self._timers.append(t)
        t.start()

    def stop(self, handle: int) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_stop(self._ctx, int(handle)))

    def stop_all(self) -> None:
        with self._lock:
            for t in self._timers:
                t.cancel()
            self._timers.clear()
        if self._lib and self._ctx:
            self._lib.sm_stop_all(self._ctx)

    def pause(self, handle: int, paused: bool = True) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_pause(self._ctx, int(handle), 1 if paused else 0))

    def set_vol(self, handle: int, vol: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_set_vol(self._ctx, int(handle), ctypes.c_float(self._norm_vol(vol))))

    def set_pan(self, handle: int, pan: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_set_pan(self._ctx, int(handle), ctypes.c_float(float(pan))))

    def set_pos(self, handle: int, x: float, y: float, z: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(
            self._lib.sm_set_pos(
                self._ctx,
                int(handle),
                ctypes.c_float(float(x)),
                ctypes.c_float(float(y)),
                ctypes.c_float(float(z)),
            )
        )

    def set_pitch(self, handle: int, pitch: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_set_pitch(self._ctx, int(handle), ctypes.c_float(float(pitch))))

    def slide_vol(self, handle: int, target_vol: float, seconds: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(
            self._lib.sm_slide_vol(
                self._ctx,
                int(handle),
                ctypes.c_float(self._norm_vol(target_vol)),
                ctypes.c_float(float(seconds)),
            )
        )

    def slide_pan(self, handle: int, target_pan: float, seconds: float) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(
            self._lib.sm_slide_pan(
                self._ctx,
                int(handle),
                ctypes.c_float(float(target_pan)),
                ctypes.c_float(float(seconds)),
            )
        )

    def is_playing(self, handle: int) -> bool:
        if not (self._lib and self._ctx):
            return False
        return bool(self._lib.sm_is_playing(self._ctx, int(handle)))

    def render_frames(self, num_frames: int) -> list[float]:
        """Render interleaved stereo float32 frames offline (for tests)."""
        if not (self._lib and self._ctx) or num_frames <= 0:
            return []
        buf = (ctypes.c_float * (num_frames * 2))()
        got = self._lib.sm_render_frames(self._ctx, buf, int(num_frames))
        return list(buf[: got * 2])

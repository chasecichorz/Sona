"""Official soundpack catalog, auto-downloader, and Cosmic Rage on-demand cache."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .soundpack import SoundpackInfo, import_soundpack, soundpacks_dir

USER_AGENT = "Sona-MUD/1.0 (+https://github.com/chasecichorz/Sona)"


@dataclass(frozen=True)
class OfficialSoundpack:
    world_id: str
    title: str
    url: str
    archive_name: str
    size_hint: str
    description: str
    manifest_url: str = ""
    manifest_package: str = ""
    on_demand_base: str = ""


OFFICIAL_SOUNDPACKS: dict[str, OfficialSoundpack] = {
    "prometheus": OfficialSoundpack(
        world_id="prometheus",
        title="Prometheus: The Eternal Wars (Official MUSHclient Soundpack)",
        url="https://github.com/stickbear2015/prometheus/archive/refs/heads/main.zip",
        archive_name="prometheus-soundpack.zip",
        size_hint="about 150 MB",
        description="Official Prometheus MUSHclient soundpack with all triggers, aliases, Lua scripts, and OGG/WAV audio.",
    ),
    "cosmic-rage": OfficialSoundpack(
        world_id="cosmic-rage",
        title="Cosmic Rage (Official Nathan Tech OGG Soundpack)",
        url="https://nathantech.net/files/sounds-ogg.zip",
        archive_name="cosmic-rage-sounds-ogg.zip",
        size_hint="about 310 MB",
        description="Official Cosmic Rage OGG soundpack from Nathan Tech. Sona MUD also handles Cosmic Rage's $sphook protocol and can fetch missing sounds on demand.",
        manifest_url="https://nathantech.net/moo/sp_backend.php",
        manifest_package="sounds-ogg",
        on_demand_base="https://nathantech.net/moo/sp_backend.php?format=ogg&file=",
    ),
    "alter-aeon": OfficialSoundpack(
        world_id="alter-aeon",
        title="Alter Aeon (Official MUSH-Z Lite Soundpack)",
        url="https://www.alteraeon.com/downloads/mushclient/mush-z-lite.exe",
        archive_name="mush-z-lite.exe",
        size_hint="about 160 MB",
        description="Official Alter Aeon MUSH-Z Lite installer with triggers, Lua scripts, and sound effects, unpacked natively on Linux.",
    ),
}


def get_official_soundpack(world_id: str) -> Optional[OfficialSoundpack]:
    return OFFICIAL_SOUNDPACKS.get((world_id or "").strip().lower())


def _resolve_download_url(spec: OfficialSoundpack, timeout: float = 15.0) -> str:
    """If the spec uses a JSON manifest (like Cosmic Rage), resolve the latest URL."""
    if not spec.manifest_url or not spec.manifest_package:
        return spec.url
    try:
        req = urllib.request.Request(spec.manifest_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        pkg = data.get("packages", {}).get(spec.manifest_package, {})
        rel_url = pkg.get("url", "")
        if rel_url:
            return urllib.parse.urljoin(spec.manifest_url, rel_url)
    except Exception:
        pass
    return spec.url


def download_official_soundpack(
    world_id: str,
    dest_base: Optional[Path] = None,
    on_progress: Optional[Callable[[str, int, str], None]] = None,
    url_override: Optional[str] = None,
    timeout: float = 60.0,
) -> SoundpackInfo:
    """Download and extract an official soundpack for one of the built-in worlds."""
    spec = get_official_soundpack(world_id)
    if spec is None:
        raise ValueError(f"No official soundpack catalog entry for world {world_id!r}.")

    def report(stage: str, pct: int, msg: str) -> None:
        if on_progress is not None:
            try:
                on_progress(stage, pct, msg)
            except Exception:
                pass

    url = url_override or _resolve_download_url(spec, timeout=min(timeout, 20.0))
    report("download", 0, f"Downloading {spec.title}...")

    with tempfile.TemporaryDirectory(prefix="sona-mud-dl-") as td:
        archive_path = Path(td) / spec.archive_name
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total_hdr = resp.headers.get("Content-Length")
            total = int(total_hdr) if (total_hdr and total_hdr.isdigit()) else 0
            got = 0
            last_pct = -1
            with open(archive_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    got += len(chunk)
                    if total > 0:
                        pct = min(99, int(got * 100 / total))
                        if pct != last_pct and (pct % 10 == 0 or pct == 99):
                            last_pct = pct
                            mb_got = got / (1024 * 1024)
                            mb_tot = total / (1024 * 1024)
                            report("download", pct, f"Downloaded {mb_got:.1f} of {mb_tot:.1f} MB ({pct}%).")

        if not archive_path.is_file() or archive_path.stat().st_size == 0:
            raise RuntimeError("Downloaded archive was empty.")

        report("extract", 100, f"Unpacking {spec.title}...")
        info = import_soundpack(
            archive_path,
            name=spec.world_id,
            dest_base=dest_base or soundpacks_dir(),
            subdirectory="sounds" if spec.world_id == "cosmic-rage" else "",
        )
        report(
            "done",
            100,
            f"Installed {spec.title}: {info.sound_count} sounds ready.",
        )
        return info


class OnDemandSoundFetcher:
    """Fetches and caches individual Cosmic Rage OGG sounds on demand."""

    def __init__(
        self,
        cache_root: Path,
        base_url: str = "https://nathantech.net/moo/sp_backend.php?format=ogg&file=",
        extension: str = ".ogg",
    ):
        self.cache_root = Path(cache_root).expanduser().resolve()
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.base_url = base_url
        self.extension = extension if extension.startswith(".") else f".{extension}"
        self._in_flight: set[str] = set()
        self._lock = threading.Lock()

    def _safe_rel(self, raw_path: str) -> Optional[str]:
        cleaned = raw_path.strip().replace("\\", "/").lstrip("/")
        if not cleaned or ".." in cleaned.split("/"):
            return None
        if not os.path.splitext(cleaned)[1]:
            cleaned += self.extension
        return cleaned

    def fetch_sync(self, raw_path: str, timeout: float = 15.0) -> Optional[Path]:
        rel = self._safe_rel(raw_path)
        if not rel:
            return None
        dest = (self.cache_root / rel).resolve()
        if not str(dest).startswith(str(self.cache_root) + os.sep):
            return None
        if dest.is_file() and dest.stat().st_size > 0:
            return dest

        url = self.base_url + urllib.parse.quote(rel, safe="/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if not data:
                return None
            tmp.write_bytes(data)
            os.replace(tmp, dest)
            return dest
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return None

    def fetch_async(self, raw_path: str, on_ready: Callable[[Path], None]) -> None:
        rel = self._safe_rel(raw_path)
        if not rel:
            return
        with self._lock:
            if rel in self._in_flight:
                return
            self._in_flight.add(rel)

        def _worker() -> None:
            try:
                path = self.fetch_sync(rel)
                if path is not None:
                    on_ready(path)
            finally:
                with self._lock:
                    self._in_flight.discard(rel)

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

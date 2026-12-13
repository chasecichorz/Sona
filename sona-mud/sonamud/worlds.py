"""Saved worlds and built-in accessible MUD presets for Sona MUD."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


def config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".config"
    d = base / "sona-mud"
    d.mkdir(parents=True, exist_ok=True)
    return d


def state_dir() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".local" / "state"
    d = base / "sona-mud"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class WorldConfig:
    id: str
    name: str
    host: str
    port: int
    use_tls: bool = False
    soundpack_path: str = ""
    hrtf: bool = True
    sofa_path: str = ""
    auto_read: bool = True
    master_vol: float = 1.0
    ambience_vol: float = 0.8
    command_stack: str = ";"
    notes: str = ""
    soundpack_checked: bool = False


DEFAULT_WORLDS: list[WorldConfig] = [
    WorldConfig(
        id="prometheus",
        name="Prometheus: The Eternal Wars",
        host="prometheus-enterprises.com",
        port=2223,
        use_tls=False,
        hrtf=True,
        notes="Blind-accessible space and sci-fi MOO. Import the Prometheus MUSHclient soundpack to hear spatial ship and combat audio with Steam Audio HRTF.",
    ),
    WorldConfig(
        id="cosmic-rage",
        name="Cosmic Rage",
        host="cosmicrage.nathantech.net",
        port=7777,
        use_tls=False,
        hrtf=True,
        notes="Blind-accessible sci-fi MOO by Nathan Tech. Supports MUSHclient soundpacks, LuaAudio, MSP, and #$#soundpack triggers with Steam Audio HRTF.",
    ),
    WorldConfig(
        id="alter-aeon",
        name="Alter Aeon (MUSH-Z compatible)",
        host="alteraeon.com",
        port=3010,
        use_tls=False,
        hrtf=True,
        notes="Classic accessible fantasy MUD. Import a MUSH-Z soundpack to enable spatial combat, ambience, and channel audio.",
    ),
]


class WorldStore:
    """Loads and saves world profiles in ~/.config/sona-mud/worlds.json."""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or (config_dir() / "worlds.json")
        self.worlds: list[WorldConfig] = []
        self.load()

    def load(self) -> list[WorldConfig]:
        if not self.path.is_file():
            self.worlds = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
            self.save()
            return self.worlds
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.worlds = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
            return self.worlds

        items = data.get("worlds", []) if isinstance(data, dict) else []
        loaded: list[WorldConfig] = []
        for raw in items:
            if not isinstance(raw, dict):
                continue
            try:
                loaded.append(
                    WorldConfig(
                        id=str(raw.get("id", "")),
                        name=str(raw.get("name", "Unnamed World")),
                        host=str(raw.get("host", "")),
                        port=int(raw.get("port", 23)),
                        use_tls=bool(raw.get("use_tls", False)),
                        soundpack_path=str(raw.get("soundpack_path", "")),
                        hrtf=bool(raw.get("hrtf", True)),
                        sofa_path=str(raw.get("sofa_path", "")),
                        auto_read=bool(raw.get("auto_read", True)),
                        master_vol=float(raw.get("master_vol", 1.0)),
                        ambience_vol=float(raw.get("ambience_vol", 0.8)),
                        command_stack=str(raw.get("command_stack", ";")),
                        notes=str(raw.get("notes", "")),
                        soundpack_checked=bool(raw.get("soundpack_checked", False)),
                    )
                )
            except (TypeError, ValueError):
                continue
        if not loaded:
            loaded = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
        self.worlds = loaded
        return self.worlds

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "worlds": [asdict(w) for w in self.worlds]}
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, world_id: str) -> Optional[WorldConfig]:
        for w in self.worlds:
            if w.id == world_id:
                return w
        return None

    def upsert(self, world: WorldConfig) -> None:
        for i, existing in enumerate(self.worlds):
            if existing.id == world.id:
                self.worlds[i] = world
                self.save()
                return
        self.worlds.append(world)
        self.save()

    def delete(self, world_id: str) -> bool:
        before = len(self.worlds)
        self.worlds = [w for w in self.worlds if w.id != world_id]
        if len(self.worlds) != before:
            self.save()
            return True
        return False

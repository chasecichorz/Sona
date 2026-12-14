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
        notes="Space and sci-fi MOO. Official MUSHclient soundpack with automatic setup.",
    ),
    WorldConfig(
        id="cosmic-rage",
        name="Cosmic Rage",
        host="cosmicrage.nathantech.net",
        port=7777,
        use_tls=False,
        hrtf=True,
        notes="Sci-fi MOO by Nathan Tech. Official $sphook soundpack with on-demand OGG caching.",
    ),
    WorldConfig(
        id="alter-aeon",
        name="Alter Aeon (MUSH-Z)",
        host="alteraeon.com",
        port=3010,
        use_tls=False,
        hrtf=True,
        notes="Fantasy MUD on the blind-optimized port (3010). Official MUSH-Z soundpack.",
    ),
    WorldConfig(
        id="miriani",
        name="Miriani",
        host="toastsoft.net",
        port=1234,
        use_tls=False,
        hrtf=True,
        notes="Space exploration MOO built for blind players. Community MUSHclient soundpack.",
    ),
    WorldConfig(
        id="star-conquest",
        name="Star Conquest",
        host="moo.squidsoft.net",
        port=7777,
        use_tls=False,
        hrtf=True,
        notes="Classic sci-fi roleplay MOO. Community MUSHclient soundpack.",
    ),
    WorldConfig(
        id="starfall-frontier",
        name="Starfall Frontier",
        host="adultlife.chrisduffley.com",
        port=4000,
        use_tls=False,
        hrtf=True,
        notes=(
            "Space roleplay MUD: start as a Cadet at Starfall Academy, then fly your own starship "
            "across twenty-two worlds, mine and salvage, build a home or a business, raise a family "
            "and run for office. Made to be heard, with screen-reader support and an official "
            "soundpack from GitHub, downloaded before you connect and checked for updates each time."
        ),
    ),
    WorldConfig(
        id="chatmud",
        name="ChatMUD",
        host="chatmud.com",
        port=7777,
        use_tls=False,
        hrtf=True,
        notes="Social and mini-games MOO built largely by and for blind players.",
    ),
    WorldConfig(
        id="procedural-realms",
        name="Procedural Realms",
        host="proceduralrealms.com",
        port=3000,
        use_tls=False,
        hrtf=True,
        notes="Turn-based fantasy RPG MUD designed for screen readers with no ASCII map clutter.",
    ),
    WorldConfig(
        id="dungeon-smartmonsters",
        name="Dungeon (SmartMonsters)",
        host="dungeon.smartmonsters.com",
        port=9294,
        use_tls=False,
        hrtf=True,
        notes="Classic Zork-style multiplayer text adventure with a large blind community.",
    ),
    WorldConfig(
        id="erion",
        name="Erion MUD",
        host="erionmud.com",
        port=1234,
        use_tls=False,
        hrtf=True,
        notes="Fantasy MUD with strong screen-reader support and an active blind community.",
    ),
    WorldConfig(
        id="materia-magica",
        name="Materia Magica",
        host="materiamagica.com",
        port=4000,
        use_tls=False,
        hrtf=True,
        notes="Classic fantasy MUD with blind-friendly display options and community soundpacks.",
    ),
    WorldConfig(
        id="aardwolf",
        name="Aardwolf",
        host="aardmud.org",
        port=4000,
        use_tls=False,
        hrtf=True,
        notes="Large fantasy MUD with built-in blind mode (type blind) and community soundpack.",
    ),
    WorldConfig(
        id="empiremud",
        name="EmpireMUD",
        host="empiremud.net",
        port=4000,
        use_tls=False,
        hrtf=True,
        notes="Empire-building survival fantasy MUD with screen-reader mode (toggle screenreader).",
    ),
    WorldConfig(
        id="discworld",
        name="Discworld MUD",
        host="discworld.starturtle.net",
        port=4242,
        use_tls=False,
        hrtf=True,
        notes="Rich Terry Pratchett fantasy MUD with screen-reader friendly text options.",
    ),
    WorldConfig(
        id="sindome",
        name="Sindome",
        host="moo.sindome.org",
        port=5555,
        use_tls=False,
        hrtf=True,
        notes="Cyberpunk roleplay MOO popular with screen-reader players.",
    ),
    WorldConfig(
        id="achaea",
        name="Achaea",
        host="achaea.com",
        port=23,
        use_tls=False,
        hrtf=True,
        notes="Iron Realms fantasy MUD with built-in screen-reader mode (config screenreader on).",
    ),
    WorldConfig(
        id="cleft-of-dimensions",
        name="Cleft of Dimensions",
        host="cleftofdimensions.net",
        port=4354,
        use_tls=False,
        hrtf=True,
        notes="Retro RPG crossover MUD with clean screen-reader friendly text.",
    ),
    WorldConfig(
        id="legends-of-the-jedi",
        name="Legends of the Jedi",
        host="legendsofthejedi.com",
        port=5656,
        use_tls=False,
        hrtf=True,
        notes="Star Wars era-based roleplay MUD with screen-reader support.",
    ),
    WorldConfig(
        id="batmud",
        name="BatMUD",
        host="batmud.bat.org",
        port=23,
        use_tls=False,
        hrtf=True,
        notes="Long-running fantasy MUD with blind-friendly text mode.",
    ),
    WorldConfig(
        id="3kingdoms",
        name="3Kingdoms",
        host="3k.org",
        port=3000,
        use_tls=False,
        hrtf=True,
        notes="Multi-genre fantasy, sci-fi, and chaos MUD popular with blind players.",
    ),
    WorldConfig(
        id="coffee-mud",
        name="CoffeeMUD",
        host="coffeemud.net",
        port=2323,
        use_tls=False,
        hrtf=True,
        notes="Classic fantasy MUD with clean text output and screen-reader mode.",
    ),
]

_DEFAULT_WORLD_IDS = {w.id for w in DEFAULT_WORLDS}


class WorldStore:
    """Loads and saves world profiles in ~/.config/sona-mud/worlds.json."""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or (config_dir() / "worlds.json")
        self.worlds: list[WorldConfig] = []
        self.dismissed_presets: set[str] = set()
        self.load()

    def load(self) -> list[WorldConfig]:
        if not self.path.is_file():
            self.worlds = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
            self.dismissed_presets = set()
            self.save()
            return self.worlds
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.worlds = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
            self.dismissed_presets = set()
            return self.worlds

        items = data.get("worlds", []) if isinstance(data, dict) else []
        dismissed_raw = data.get("dismissed_presets", []) if isinstance(data, dict) else []
        self.dismissed_presets = {str(x) for x in dismissed_raw if isinstance(x, str)}

        loaded: list[WorldConfig] = []
        existing_ids: set[str] = set()
        for raw in items:
            if not isinstance(raw, dict):
                continue
            try:
                wid = str(raw.get("id", ""))
                loaded.append(
                    WorldConfig(
                        id=wid,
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
                existing_ids.add(wid)
            except (TypeError, ValueError):
                continue

        # Merge newly added built-in presets without overwriting user worlds or restoring deleted ones
        added_new = False
        for preset in DEFAULT_WORLDS:
            if preset.id not in existing_ids and preset.id not in self.dismissed_presets:
                loaded.append(WorldConfig(**asdict(preset)))
                existing_ids.add(preset.id)
                added_new = True

        if not loaded:
            loaded = [WorldConfig(**asdict(w)) for w in DEFAULT_WORLDS]
            added_new = True

        self.worlds = loaded
        if added_new:
            self.save()
        return self.worlds

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 2,
            "worlds": [asdict(w) for w in self.worlds],
            "dismissed_presets": sorted(self.dismissed_presets),
        }
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, world_id: str) -> Optional[WorldConfig]:
        for w in self.worlds:
            if w.id == world_id:
                return w
        return None

    def upsert(self, world: WorldConfig) -> None:
        self.dismissed_presets.discard(world.id)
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
            if world_id in _DEFAULT_WORLD_IDS:
                self.dismissed_presets.add(world_id)
            self.save()
            return True
        return False

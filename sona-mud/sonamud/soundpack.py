"""MUSHclient / MUSH-Z soundpack importer and discovery."""

from __future__ import annotations

import os
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .audio import SoundIndex


def soundpacks_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    d = base / "sona-mud" / "soundpacks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", name.strip()).strip("-._").lower()
    return slug or "soundpack"


@dataclass
class SoundpackInfo:
    root: Path
    name: str
    mcl_files: list[Path] = field(default_factory=list)
    xml_plugins: list[Path] = field(default_factory=list)
    lua_files: list[Path] = field(default_factory=list)
    sound_index: SoundIndex = field(default_factory=SoundIndex)

    @property
    def sound_count(self) -> int:
        return self.sound_index.count


def _safe_extract_zip(zip_path: Path, dest: Path) -> None:
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            # Normalize Windows backslashes in archive entries
            clean_rel = member.filename.replace("\\", "/").lstrip("/")
            if not clean_rel or clean_rel.endswith("/"):
                continue
            target = (dest / clean_rel).resolve()
            if not str(target).startswith(str(dest_resolved) + os.sep):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member, "r") as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def _unwrap_single_folder(dest: Path) -> Path:
    entries = [p for p in dest.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return dest


def import_soundpack(source_path: str | Path, name: Optional[str] = None, dest_base: Optional[Path] = None) -> SoundpackInfo:
    """Import a .zip archive or folder containing a MUSHclient soundpack."""
    src = Path(source_path).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Soundpack not found: {src}")

    pack_name = name or src.stem
    slug = _slugify(pack_name)
    base = dest_base or soundpacks_dir()
    base.mkdir(parents=True, exist_ok=True)
    dest = base / slug
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    if src.is_file() and src.suffix.lower() == ".zip":
        _safe_extract_zip(src, dest)
        root = _unwrap_single_folder(dest)
    elif src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True)
        root = dest
    else:
        raise ValueError("Soundpack must be a .zip file or a folder.")

    return discover_soundpack(root, name=pack_name)


def discover_soundpack(root_path: str | Path, name: Optional[str] = None) -> SoundpackInfo:
    """Scan a soundpack folder for .mcl worlds, .xml plugins, Lua scripts and audio."""
    root = Path(root_path).expanduser().resolve()
    info = SoundpackInfo(root=root, name=name or root.name)
    if not root.is_dir():
        return info

    for dirpath, _dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        for fname in sorted(filenames):
            p = dp / fname
            low = fname.lower()
            if low.endswith(".mcl"):
                info.mcl_files.append(p)
            elif low.endswith(".xml"):
                info.xml_plugins.append(p)
            elif low.endswith(".lua"):
                info.lua_files.append(p)

    # Sort plugins cleanly: top-level and worlds/plugins first
    info.mcl_files.sort(key=lambda p: (len(p.parts), str(p).lower()))
    info.xml_plugins.sort(key=lambda p: (len(p.parts), str(p).lower()))
    info.lua_files.sort(key=lambda p: (len(p.parts), str(p).lower()))

    roots = [root]
    for sub in ("sounds", "worlds/sounds", "Worlds/sounds", "Worlds/Sounds"):
        cand = root / sub
        if cand.is_dir():
            roots.append(cand)
    info.sound_index = SoundIndex(roots)
    return info

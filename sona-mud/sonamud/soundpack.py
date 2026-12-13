"""MUSHclient / MUSH-Z soundpack importer and discovery (.zip, Inno Setup .exe, or folder)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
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
    sounds_dir: Optional[Path] = None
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
            clean_rel = member.filename.replace("\\", "/").lstrip("/")
            if not clean_rel or clean_rel.endswith("/"):
                continue
            target = (dest / clean_rel).resolve()
            if not str(target).startswith(str(dest_resolved) + os.sep):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member, "r") as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def _extract_inno_exe(exe_path: Path, dest: Path) -> None:
    inno = shutil.which("innoextract")
    if not inno:
        raise RuntimeError(
            "innoextract is required to unpack Windows .exe soundpack installers."
        )
    res = subprocess.run(
        [inno, "--silent", "--extract", "--output-dir", str(dest), str(exe_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        err = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"Could not unpack installer {exe_path.name}: {err or res.returncode}")


def _find_pack_root(dest: Path) -> Path:
    """Unwrap wrapper folders (e.g. GitHub repo zip, Inno Setup app/) to the pack root."""
    cur = dest
    for _ in range(4):
        entries = [p for p in cur.iterdir() if p.name != "__MACOSX"]
        dirs = [p for p in entries if p.is_dir()]
        # If this folder already directly has worlds/ or sounds/, stop here
        names_low = {p.name.lower() for p in dirs}
        if "worlds" in names_low or "sounds" in names_low:
            return cur
        # Common wrapper subfolder names (Inno Setup app/, GitHub prometheus/)
        for preferred in ("app", "prometheus", "mush-z", "mushclient"):
            for d in dirs:
                if d.name.lower() == preferred:
                    sub_names = {c.name.lower() for c in d.iterdir() if c.is_dir()}
                    if "worlds" in sub_names or "sounds" in sub_names or "lua" in sub_names:
                        return d
        if len(entries) == 1 and entries[0].is_dir():
            cur = entries[0]
            continue
        break
    return cur


def import_soundpack(
    source_path: str | Path,
    name: Optional[str] = None,
    dest_base: Optional[Path] = None,
    subdirectory: str = "",
) -> SoundpackInfo:
    """Import a .zip archive, Inno Setup .exe installer, or folder containing a soundpack."""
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

    extract_target = dest / subdirectory if subdirectory else dest
    extract_target.mkdir(parents=True, exist_ok=True)

    low_suffix = src.suffix.lower()
    if src.is_file() and low_suffix == ".zip":
        _safe_extract_zip(src, extract_target)
        root = dest if subdirectory else _find_pack_root(dest)
    elif src.is_file() and low_suffix == ".exe":
        _extract_inno_exe(src, extract_target)
        root = dest if subdirectory else _find_pack_root(dest)
    elif src.is_dir():
        shutil.copytree(src, extract_target, dirs_exist_ok=True)
        root = dest if subdirectory else _find_pack_root(dest)
    else:
        raise ValueError("Soundpack must be a .zip file, a Windows Inno Setup .exe installer, or a folder.")

    return discover_soundpack(root, name=pack_name)


def _find_sounds_dir(root: Path) -> Optional[Path]:
    for sub in ("sounds", "Sounds", "worlds/sounds", "Worlds/sounds", "Worlds/Sounds"):
        cand = root / sub
        if cand.is_dir():
            return cand
    return None


def discover_soundpack(root_path: str | Path, name: Optional[str] = None) -> SoundpackInfo:
    """Scan a soundpack folder for .mcl worlds, .xml plugins, Lua scripts and audio."""
    root = Path(root_path).expanduser().resolve()
    info = SoundpackInfo(root=root, name=name or root.name)
    if not root.is_dir():
        return info

    # Collect XML files, prioritizing top-level plugin files rather than nested include fragments
    all_xmls: list[Path] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        for fname in sorted(filenames):
            p = dp / fname
            low = fname.lower()
            if low.endswith(".mcl"):
                info.mcl_files.append(p)
            elif low.endswith(".xml"):
                all_xmls.append(p)
            elif low.endswith(".lua"):
                info.lua_files.append(p)

    # Sort cleanly: top-level and worlds/plugins first
    info.mcl_files.sort(key=lambda p: (len(p.parts), str(p).lower()))
    all_xmls.sort(key=lambda p: (len(p.parts), str(p).lower()))
    info.xml_plugins = all_xmls
    info.lua_files.sort(key=lambda p: (len(p.parts), str(p).lower()))

    sdir = _find_sounds_dir(root)
    info.sounds_dir = sdir
    roots = [root]
    if sdir is not None and sdir not in roots:
        roots.append(sdir)
    info.sound_index = SoundIndex(roots)
    return info

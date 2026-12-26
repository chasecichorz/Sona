"""All Software on Arch: every package of every repository, the installed ones, one search
across all of them and the AUR, what a package needs and what comes with a change, and
building AUR packages.

Nothing here needs root. Lists and plans come from pacman (-Ss, -Qs, -Sp, -Rp: reading only).
The AUR is read through its web interface (aur.archlinux.org/rpc/v5). AUR packages are built
by the person, never by root: their recipe (PKGBUILD) is downloaded into
~/.cache/sona-manager/aur/NAME and makepkg builds it there. Installing what was built, and the
repository packages it needs, is root's: sona add-deps and sona add-built (sona_arch.py).
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.parse
import urllib.request

AUR = "https://aur.archlinux.org"
AGENT = "Sona-Manager"
# Always here (not $XDG_CACHE_HOME): root's check on what it installs looks only here.
CACHE = Path.home() / ".cache" / "sona-manager" / "aur"
NAME = re.compile(r"[a-z0-9@_+][a-z0-9@_+.\-]*")


def run(command, ok=(0,), timeout=300):
    r = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                       env=dict(os.environ, LC_ALL="C"))
    if r.returncode not in ok:
        raise RuntimeError((r.stderr or r.stdout).strip() or f"{command[0]} failed.")
    return r


# ----- repositories and installed packages -----

# On a computer fresh from the install disc (sona_arch.py, fetch_missing_lists).
NO_LISTS_YET = ("This computer has no list of Arch's programs yet, so they can't be found. To get it, open "
                "All Software in Sona Manager and press Enter on the first line of Programs (in a terminal: "
                "sona repo lists).")
# What pacman says when it has none of Arch's own two.
NO_ARCH_LIST = re.compile(r"database file for '(?:core|extra)' does not exist")


def repositories():
    return [line.strip() for line in run(["pacman-conf", "--repo-list"]).stdout.splitlines()
            if line.strip()]


def _parse_search(text, local=False):
    """pacman -Ss / -Qs output: "repo/name version [groups] [installed]", then the indented
    description."""
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line[0].isspace():
            if rows:
                rows[-1]["about"] = (rows[-1]["about"] + " " + line.strip()).strip()
            continue
        fields = line.split()
        if "/" not in fields[0] or len(fields) < 2:
            continue
        repo, name = fields[0].split("/", 1)
        groups = re.search(r"\(([^)]*)\)", " ".join(fields[2:]))
        rows.append({"repo": repo, "name": name, "version": fields[1], "about": "",
                     "installed": local or "[installed" in line,
                     "groups": groups.group(1).split() if groups else []})
    return rows


def everything():
    """Every package of every repository this computer uses, in pacman's order."""
    return _parse_search(run(["pacman", "-Ss", "--color", "never"], ok=(0, 1)).stdout)


def installed():
    """Every installed package, with how it came: "you" (asked for), "dependency", and
    whether nothing needs it any more ("unneeded") or no repository has it ("foreign":
    the AUR or a file)."""
    rows = _parse_search(run(["pacman", "-Qs", "--color", "never"], ok=(0, 1)).stdout, local=True)
    explicit = set(run(["pacman", "-Qqe"], ok=(0, 1)).stdout.split())
    unneeded = set(run(["pacman", "-Qqdt"], ok=(0, 1)).stdout.split())
    foreign = set(run(["pacman", "-Qqm"], ok=(0, 1)).stdout.split())
    for row in rows:
        row["reason"] = "you" if row["name"] in explicit else "dependency"
        row["unneeded"] = row["name"] in unneeded
        row["foreign"] = row["name"] in foreign
        if row["foreign"]:
            row["repo"] = "AUR or file"
    return rows


def desktop_entries():
    """{package: Categories} of the menu entries of the installed packages
    (/usr/share/applications), for All Software's categories."""
    folder = Path("/usr/share/applications")
    try:
        files = sorted(str(p) for p in folder.glob("*.desktop"))
    except OSError:
        return {}
    cats = {}
    for path in files:
        try:
            text = Path(path).read_text(errors="replace")[:20000]
        except OSError:
            continue
        m = re.search(r"^Categories=(.*)$", text, re.M)
        if m and not re.search(r"^NoDisplay=true", text, re.M):
            cats[path] = m.group(1)
    if not cats:
        return {}
    found = {}
    r = run(["pacman", "-Qo", "--", *cats], ok=(0, 1))
    for line in r.stdout.splitlines():
        m = re.match(r"^(/\S+) is owned by (\S+) ", line)
        if m and m.group(1) in cats:
            found.setdefault(m.group(2), cats[m.group(1)])
    return found


def windowed():
    """Packages that have a menu entry, installed or not, when this computer has
    pacman's files database (pacman -Fy); otherwise only the installed ones."""
    try:
        r = run(["pacman", "-Fqx", r"^usr/share/applications/[^/]+\.desktop$"], ok=(0, 1),
                timeout=60)
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return set()
    return {line.strip().split("/", 1)[-1] for line in r.stdout.splitlines() if line.strip()}


def search(words, rows):
    """The rows whose name or description has every word, best matches first."""
    words = [w.lower() for w in words if w]
    if not words:
        return list(rows)
    found = [r for r in rows if all(w in (r["name"] + " " + r["about"]).lower() for w in words)]
    first = words[0]
    return sorted(found, key=lambda r: (r["name"] != first, not r["name"].startswith(first),
                                        first not in r["name"], r["name"]))


def describe(row):
    """How a row is said and shown: name, version, where it is from, whether it is
    installed, then what it is."""
    parts = [f"{row['name']} {row['version']}", row["repo"]]
    if row.get("reason") == "dependency":
        parts.append("installed as a dependency" + (", nothing needs it now" if row.get("unneeded") else ""))
    elif row.get("reason") == "you":
        parts.append("installed")
    elif row.get("installed"):
        parts.append("installed")
    if row.get("out_of_date"):
        parts.append("marked out of date")
    text = ", ".join(parts)
    return text + (": " + row["about"] if row.get("about") else "")


# ----- what a package needs -----

def _fields(text):
    """pacman -Si / -Qi "Key : value" blocks, with continuation lines."""
    info, key = {}, None
    for line in text.splitlines():
        m = re.match(r"^([A-Z][A-Za-z ]+?)\s*:\s?(.*)$", line)
        if m:
            key = m.group(1).strip()
            info[key] = m.group(2).strip()
        elif key and line.startswith(" "):
            info[key] += "\n" + line.strip()
    return info


def _list(value):
    return [] if not value or value == "None" else value.split()


def needs(name):
    """What a package needs, what it can use, and (when installed) what needs it."""
    if not NAME.fullmatch(name):
        raise RuntimeError("Not a package name.")
    local = run(["pacman", "-Qi", "--", name], ok=(0, 1))
    sync = run(["pacman", "-Si", "--", name], ok=(0, 1))
    if sync.returncode == 0:
        info = _fields(sync.stdout)
        where = info.get("Repository", "a repository")
    elif local.returncode == 0:
        info = _fields(local.stdout)
        where = "installed, from the AUR or a file"
    else:
        aur = aur_info([name]).get(name)
        if not aur:
            raise RuntimeError(NO_LISTS_YET if NO_ARCH_LIST.search(sync.stderr) else
                               f"No repository or the AUR has a package called {name}.")
        lines = [f"{name} {aur['Version']}, from the AUR: {aur.get('Description') or ''}",
                 "", "It needs: " + (", ".join(aur.get("Depends", [])) or "nothing else"),
                 "To build it: " + (", ".join(aur.get("MakeDepends", [])) or "nothing else"),
                 "It can use: " + (", ".join(aur.get("OptDepends", [])) or "nothing")]
        return "\n".join(lines)
    lines = [f"{name} {info.get('Version', '')}, {where}: {info.get('Description', '')}", "",
             "It needs: " + (", ".join(_list(info.get("Depends On"))) or "nothing else")]
    opt = [o for o in info.get("Optional Deps", "None").split("\n") if o and o != "None"]
    lines.append("It can use: " + ("; ".join(opt) if opt else "nothing"))
    if local.returncode == 0:
        linfo = _fields(local.stdout)
        lines.append("Installed. Needed by: " + (", ".join(_list(linfo.get("Required By"))) or "nothing"))
        lines.append("Used, if there, by: " + (", ".join(_list(linfo.get("Optional For"))) or "nothing"))
        lines.append("Installed " + ("because you asked for it" if linfo.get("Install Reason", "").startswith("Explicitly")
                                    else "as a dependency of another package"))
    else:
        lines.append("Not installed.")
    size = info.get("Download Size") or info.get("Installed Size")
    if size:
        lines.append(("Download size: " if "Download Size" in info else "Installed size: ") + size)
    return "\n".join(lines)


def _size(n):
    n = float(n)
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024


def plan_add(names, flags=()):
    """What installing these repository packages brings: [(name, version, repository)],
    and the download size. The names asked for come first. flags: pacman's (sona_arch.py,
    lists_there)."""
    r = run(["pacman", "-Sp", *flags, "--needed", "--print-format", "%n %v %r %s", "--", *names], ok=(0, 1))
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "pacman could not work out what that needs.")
    rows, total = [], 0
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[3].isdigit():
            rows.append((parts[0], parts[1], parts[2]))
            total += int(parts[3])
    rows.sort(key=lambda row: row[0] not in names)
    return rows, _size(total)


def plan_remove(names, with_unneeded=True):
    """What removing these takes away: the packages named, and (with_unneeded) the
    dependencies only they needed. pacman refuses when another package needs one."""
    flags = "-Rsp" if with_unneeded else "-Rp"
    r = run(["pacman", flags, "--print-format", "%n %v", "--", *names], ok=(0, 1))
    if r.returncode:
        text = (r.stdout + "\n" + r.stderr).strip()
        needed = re.findall(r"removing (\S+) breaks dependency '([^']+)' required by (\S+)", text)
        if needed:
            said = [f"{b} needs {a}" for a, _, b in needed]
            more = f", and {len(said) - 5} more" if len(said) > 5 else ""
            raise RuntimeError("Other packages need it: " + "; ".join(said[:5]) + more +
                               ". Remove those first, or keep it.")
        text = "\n".join(line for line in text.splitlines() if line.strip())
        raise RuntimeError(text or "pacman could not work out what that removes.")
    return [tuple(line.split()[:2]) for line in r.stdout.splitlines() if len(line.split()) >= 2]


# ----- the AUR -----

def _aur(path, params):
    url = f"{AUR}/rpc/v5/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as f:
            data = json.load(f)
    except OSError as e:
        raise RuntimeError(f"The AUR could not be reached: {e}") from None
    if data.get("type") == "error":
        raise RuntimeError("The AUR answered: " + data.get("error", "an error"))
    return data.get("results", [])


def _row(r):
    return {"repo": "AUR", "name": r["Name"], "version": r["Version"],
            "about": r.get("Description") or "", "installed": False,
            "base": r.get("PackageBase") or r["Name"], "votes": r.get("NumVotes", 0),
            "out_of_date": bool(r.get("OutOfDate"))}


def aur_search(words):
    """AUR packages whose name or description has every word, most voted first."""
    words = [w for w in words if w]
    if not words:
        return []
    longest = max(words, key=len)
    if len(longest) < 2:
        raise RuntimeError("The AUR needs at least two letters to search for.")
    rows = [_row(r) for r in _aur("search/" + urllib.parse.quote(longest, safe=""), {"by": "name-desc"})]
    rows = search(words, rows)
    first = words[0].lower()
    rows.sort(key=lambda r: (r["name"] != first, -r["votes"]))
    return rows


def aur_info(names):
    found = {}
    names = list(names)
    for i in range(0, len(names), 100):
        for r in _aur("info", {"arg[]": names[i:i + 100]}):
            found[r["Name"]] = r
    return found


def _bare(dep):
    return re.split(r"[<>=]", dep, maxsplit=1)[0]


def _missing(deps):
    """The dependencies nothing installed satisfies (pacman -T knows about provides)."""
    if not deps:
        return []
    r = run(["pacman", "-T", "--", *deps], ok=(0, 127))
    return r.stdout.split()


def _repo_names(deps, flags=()):
    """The repository packages that would satisfy these (and what they need), or None
    when a repository has none of them."""
    r = run(["pacman", "-Sp", *flags, "--needed", "--print-format", "%n", "--", *deps], ok=(0, 1))
    return r.stdout.split() if r.returncode == 0 else None


def aur_plan(names, log=lambda line: None, flags=()):
    """For AUR packages: the repository packages to install first, and the AUR packages to
    build, in the order they must be built (what another needs comes first). flags: pacman's
    (sona_arch.py, lists_there)."""
    repo, order, seen = [], [], set()

    def visit(name, chain):
        if name in seen:
            return
        if name in chain:
            raise RuntimeError("These AUR packages need each other in a circle: " + " -> ".join(chain + [name]))
        info = aur_info([name]).get(name)
        if info is None:
            provided = [r["Name"] for r in _aur("search/" + urllib.parse.quote(name, safe=""), {"by": "provides"})]
            if not provided:
                raise RuntimeError(f"{name} is not in any repository or the AUR.")
            log(f"Progress: {name} comes from the AUR package {provided[0]}.")
            visit(provided[0], chain)
            seen.add(name)
            return
        deps = info.get("Depends", []) + info.get("MakeDepends", [])
        for dep in _missing(deps):
            got = _repo_names([dep], flags)
            if got is not None:
                repo.extend(n for n in got if n not in repo)
            else:
                visit(_bare(dep), chain + [name])
        seen.add(name)
        order.append({"name": name, "base": info.get("PackageBase") or name,
                      "version": info["Version"], "wanted": name in names})

    for n in names:
        if not NAME.fullmatch(n):
            raise RuntimeError("Not a package name: " + n)
        visit(n, [])
    # makepkg itself, and what every PKGBUILD may use.
    tools = _missing(["base-devel"])
    if tools:
        repo = [n for n in (_repo_names(tools, flags) or []) if n not in repo] + repo
    return repo, order


def aur_recipe(base):
    """The PKGBUILD of an AUR package, to read before building it."""
    if not NAME.fullmatch(base):
        raise RuntimeError("Not a package name.")
    url = f"{AUR}/cgit/aur.git/plain/PKGBUILD?h={urllib.parse.quote(base)}"
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as f:
            return f.read().decode("utf-8", "replace")
    except OSError as e:
        raise RuntimeError(f"The recipe could not be downloaded: {e}") from None


def aur_build(item, log=lambda line: None):
    """Download and build one AUR package as this person (never root). Returns the
    package files made for the names wanted from this base."""
    if os.geteuid() == 0:
        raise RuntimeError("AUR packages are never built as root.")
    base = item["base"]
    if not NAME.fullmatch(base):
        raise RuntimeError("Not a package name: " + base)
    CACHE.mkdir(parents=True, exist_ok=True)
    folder = CACHE / base
    url = f"{AUR}/cgit/aur.git/snapshot/{urllib.parse.quote(base)}.tar.gz"
    log(f"Progress: Downloading the recipe of {base} from the AUR.")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        archive = Path(tmp, "recipe.tar.gz")
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as f, open(archive, "wb") as out:
                shutil.copyfileobj(f, out)
        except OSError as e:
            raise RuntimeError(f"The recipe of {base} could not be downloaded: {e}") from None
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter="data")
        if not Path(tmp, base, "PKGBUILD").is_file():
            raise RuntimeError(f"The AUR's download of {base} has no PKGBUILD.")
        if folder.exists():
            shutil.rmtree(folder)
        shutil.move(str(Path(tmp, base)), folder)
    out = folder / "packages"
    out.mkdir(exist_ok=True)
    env = dict(os.environ, PKGDEST=str(out), LC_ALL="C")
    log(f"Progress: Building {base}. This can take a while.")
    with open(folder / "build.log", "w", encoding="utf-8", errors="replace") as logf:
        r = subprocess.run(["makepkg", "--noconfirm", "--cleanbuild", "--force"], cwd=folder,
                           stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT, env=env)
    if r.returncode:
        tail = (folder / "build.log").read_text(errors="replace").strip().splitlines()[-3:]
        raise RuntimeError(f"Building {base} failed: {' '.join(tail)[:400]} "
                           f"The whole log is {folder / 'build.log'}.")
    files = []
    for f in sorted(out.iterdir()):
        if f.name.endswith((".pkg.tar.zst", ".pkg.tar.xz")) and "-debug-" not in f.name:
            name = run(["pacman", "-Qqp", str(f)]).stdout.strip()
            if name == item["name"]:
                files.append(str(f))
    if not files:
        raise RuntimeError(f"Building {base} made no package called {item['name']}.")
    return files


def aur_outdated():
    """Installed AUR packages that the AUR has a newer version of: [(name, installed, new)]."""
    local = dict(line.split() for line in run(["pacman", "-Qm"], ok=(0, 1)).stdout.splitlines()
                 if len(line.split()) == 2)
    if not local:
        return []
    info = aur_info(local)
    out = []
    for name, have in sorted(local.items()):
        new = info.get(name, {}).get("Version")
        if new and run(["vercmp", new, have]).stdout.strip() == "1":
            out.append((name, have, new))
    return out


def allowed_built(path, uid):
    """Root's check on a package file to install: made by Sona Manager's AUR build for the
    person who asked (their ~/.cache/sona-manager/aur), and a package file."""
    import pwd
    home = Path(pwd.getpwuid(uid).pw_dir)
    real = Path(os.path.realpath(path))
    top = Path(os.path.realpath(home / ".cache" / "sona-manager" / "aur"))
    return (real.is_file() and real.name.endswith((".pkg.tar.zst", ".pkg.tar.xz"))
            and top in real.parents and real.parent.name == "packages"
            and real.stat().st_uid == uid)

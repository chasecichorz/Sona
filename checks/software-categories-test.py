#!/usr/bin/env python3
"""checks/software-categories-test.py: All Software's categories in Sona Manager
(sona-tools/sona), without a window and without nix or pacman.

    python3 checks/software-categories-test.py [FOLDER]

FOLDER is the Sona folder (this one if left out). It needs Python only.

What it proves:
- known nixpkgs packages land in the right category, from what
  software-categories.nix says about them (the folder of their recipe, their
  menu entry's Categories, whether they run a program and open a window) and
  their description: Audacity in Sound and Music, Firefox in Internet, and so
  on, also by-name packages with no folder to go by;
- a menu entry installed on this computer wins over the rest;
- programming libraries (libpng, python3Packages.requests) are in no category,
  and a search still finds them, after the programs;
- Arch packages: their groups, their menu entries, and lib or python- names;
- a category lists Sona's own picks first, marked Recommended or Made by the
  Sona team, then the rest by name, each once; Recommended has the picks and
  not the parts that come with Sona; the old Popular Software groups all have
  a place in the new categories;
- Control+J's words app store, store, software and popular lead to All
  Software, and the help names no Popular Software;
- software-categories.nix is installed with Sona Manager.
"""

import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="software-categories-test-")
os.environ.update(HOME=scratch, XDG_CONFIG_HOME=os.path.join(scratch, ".config"),
                  XDG_CACHE_HOME=os.path.join(scratch, ".cache"))

failures = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + what + (f" ({detail})" if detail and not ok else ""))
    if not ok:
        failures.append(what)


loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

# What software-categories.nix said about these on the nixpkgs of December
# 2026: [folder, menu Categories, has a main program, has a window].
INDEX = {
    "audacity": ["pkgs/by-name", "", True, True],
    "firefox": ["pkgs/applications/networking", "", True, False],
    "gimp": ["pkgs/applications/graphics", "", True, True],
    "vlc": ["pkgs/by-name", "", True, True],
    "libreoffice": ["pkgs/applications/office", "", True, False],
    "supertux": ["pkgs/by-name", "", True, False],
    "espeak-ng": ["pkgs/by-name", "", True, False],
    "orca": ["pkgs/by-name", "", True, True],
    "brltty": ["pkgs/by-name", "", False, False],
    "git": ["pkgs/by-name", "", True, False],
    "thunderbird": ["pkgs/applications/networking", "", True, False],
    "mumble": ["pkgs/applications/networking", "", True, True],
    "signal-desktop": ["pkgs/by-name", "Network;InstantMessaging;Chat", True, True],
    "tor-browser": ["pkgs/by-name", "Network;WebBrowser;Security", True, True],
    "kdePackages.kdenlive": ["pkgs/kde/gear", "", True, True],
    "keepassxc": ["pkgs/by-name", "", True, True],
    "qbittorrent": ["pkgs/by-name", "", True, True],
    "noto-fonts": ["pkgs/by-name", "", False, False],
    "anki-bin": ["pkgs/by-name", "", True, False],
    "gcc": ["pkgs/build-support/cc-wrapper", "", True, False],
    "htop": ["pkgs/by-name", "", True, False],
    "steam": ["pkgs/by-name", "", True, False],
    "hello": ["pkgs/by-name", "", True, False],
    "libpng": ["pkgs/by-name", "", False, False],
    "openssl": ["pkgs/development/libraries", "", True, False],
    "glibc": ["pkgs/development/libraries", "", False, False],
    "my-new-player": ["pkgs/by-name", "", True, False],
    "httpie": ["pkgs/by-name", "", True, False],
}
ABOUT = {
    "audacity": "Sound editor with graphical UI",
    "firefox": "Web browser built from Firefox source tree",
    "gimp": "GNU Image Manipulation Program",
    "vlc": "Cross-platform media player and streaming server",
    "libreoffice": "Comprehensive, professional-quality productivity suite",
    "supertux": "Classic 2D jump'n run sidescroller game",
    "espeak-ng": "Speech synthesizer that supports more than hundred languages and accents",
    "orca": "Screen reader",
    "brltty": "Access software for a blind person using a braille display",
    "git": "Distributed version control system",
    "thunderbird": "Full-featured e-mail client",
    "mumble": "Low-latency, high quality voice chat software",
    "signal-desktop": "Private, simple, and secure messenger",
    "tor-browser": "Privacy-focused browser routing traffic through the Tor network",
    "kdePackages.kdenlive": "Free and open source video editor, based on MLT Framework and KDE Frameworks",
    "keepassxc": "Offline password manager with many features",
    "qbittorrent": "Featureful free software BitTorrent client",
    "noto-fonts": "Beautiful and free fonts for many languages",
    "anki-bin": "Spaced repetition flashcard program",
    "gcc": "GNU Compiler Collection",
    "htop": "Interactive process viewer",
    "steam": "Digital distribution platform",
    "hello": "Program that produces a familiar, friendly greeting",
    "libpng": "Official reference implementation for the PNG file format with animation patch",
    "openssl": "Cryptographic library that implements the SSL and TLS protocols",
    "glibc": "GNU C Library",
    "my-new-player": "Plays your music collection",
    "httpie": "Command line HTTP client",
    "python3Packages.requests": "HTTP library for Python",
}
WANT = {
    "audacity": "Sound and Music", "firefox": "Internet", "gimp": "Graphics", "vlc": "Video",
    "libreoffice": "Office", "supertux": "Games", "espeak-ng": "Speech and voices",
    "orca": "Accessibility", "brltty": "Accessibility", "git": "Programming",
    "thunderbird": "Internet", "mumble": "Chat and calls", "signal-desktop": "Chat and calls",
    "tor-browser": "Internet", "kdePackages.kdenlive": "Video",
    "keepassxc": "Passwords and security", "qbittorrent": "Files and cloud",
    "noto-fonts": "Fonts and themes", "anki-bin": "Education", "gcc": "Programming",
    "htop": "System", "steam": "Other", "hello": "Other",
    "my-new-player": "Sound and Music", "httpie": "Utilities",
}
HIDDEN = ["libpng", "openssl", "glibc", "python3Packages.requests"]


def nix_rows():
    rows = []
    for name, about in ABOUT.items():
        library = "." in name and name.split(".")[0] not in m.NixOSBackend.PROGRAM_GROUPS
        rows.append({"repo": "nixpkgs, library" if library else "nixpkgs", "name": name,
                     "version": "1", "about": about, "installed": False})
    return rows


rows = m.categorize_rows(nix_rows(), INDEX, {})
got = {r["name"]: r["category"] for r in rows}
for name, want in WANT.items():
    check(f"{name} is in {want}", got[name] == want, f"it is in {got[name]}")
for name in HIDDEN:
    check(f"{name}, a library, is in no category", got[name] is None, f"it is in {got[name]}")
check("every category found is one of All Software's",
      {c for c in got.values() if c} <= set(m.SOFTWARE_CATEGORIES))

# A menu entry on this computer wins: steam's own says it is a game.
rows = m.categorize_rows(nix_rows(), INDEX, {"steam": "Network;FileTransfer;Game;"})
check("an installed menu entry decides (steam's: Game)",
      {r["name"]: r["category"] for r in rows}["steam"] == "Games")

# With no index (it could not be read), the descriptions decide, and the
# libraries still stay out.
rows = m.categorize_rows(nix_rows(), {}, {})
got_no = {r["name"]: r["category"] for r in rows}
check("without the index, a program still finds its category by its words",
      got_no["thunderbird"] == "Internet" and got_no["orca"] == "Accessibility",
      repr((got_no["thunderbird"], got_no["orca"])))
check("without the index, libraries still stay out",
      got_no["libpng"] is None and got_no["python3Packages.requests"] is None,
      repr((got_no["libpng"], got_no["python3Packages.requests"])))

# The pieces.
check("freedesktop: AudioVideo;Audio; is Sound and Music",
      m.desktop_category("AudioVideo;Audio;") == "Sound and Music")
check("freedesktop: AudioVideo;Video; is Video", m.desktop_category("AudioVideo;Video;") == "Video")
check("freedesktop: Game;ArcadeGame; is Games", m.desktop_category("Game;ArcadeGame;") == "Games")
check("freedesktop: Utility;Accessibility; is Accessibility",
      m.desktop_category("Utility;Accessibility;") == "Accessibility")
check("freedesktop: nothing known is no category", m.desktop_category("X-Foo;") is None)
check("nixpkgs folder: pkgs/applications/audio is Sound and Music",
      m.path_category("pkgs/applications/audio") == "Sound and Music")
check("nixpkgs folder: pkgs/games/foo is Games", m.path_category("pkgs/games/foo") == "Games")
check("nixpkgs folder: pkgs/development/tools is Programming",
      m.path_category("pkgs/development/tools") == "Programming")
check("nixpkgs folder: by-name says nothing", m.path_category("pkgs/by-name") == "")

# Arch: groups, menu entries, and names of libraries.
arch = [
    {"repo": "extra", "name": "ardour", "about": "Professional-grade digital audio workstation",
     "groups": ["pro-audio"]},
    {"repo": "extra", "name": "kpat", "about": "Offers a selection of solitaire card games",
     "groups": ["kde-applications", "kde-games"]},
    {"repo": "extra", "name": "zzz-viewer", "about": "Look at things", "groups": []},
    {"repo": "extra", "name": "python-requests", "about": "Python HTTP for Humans", "groups": []},
    {"repo": "extra", "name": "lib32-glibc", "about": "GNU C Library (32-bit)", "groups": []},
    {"repo": "extra", "name": "libreoffice-fresh", "about": "LibreOffice branch which contains "
     "new features and program enhancements", "groups": []},
]
m.categorize_rows(arch, {"zzz-viewer": ["", "", False, True]},
                  {"zzz-viewer": "Graphics;Viewer;"}, mains_known=False)
got_arch = {r["name"]: r["category"] for r in arch}
check("Arch: pro-audio's ardour is in Sound and Music", got_arch["ardour"] == "Sound and Music",
      got_arch["ardour"])
check("Arch: kde-games' kpat is in Games", got_arch["kpat"] == "Games", got_arch["kpat"])
check("Arch: an installed menu entry decides (Graphics)", got_arch["zzz-viewer"] == "Graphics",
      got_arch["zzz-viewer"])
check("Arch: python-requests and lib32-glibc are in no category",
      got_arch["python-requests"] is None and got_arch["lib32-glibc"] is None,
      repr(got_arch))
check("Arch: libreoffice is not taken for a library", got_arch["libreoffice-fresh"] == "Office",
      got_arch["libreoffice-fresh"])

# Arch: pacman -Ss says each package's groups, in brackets after the version.
arch_loader = importlib.machinery.SourceFileLoader(
    "sona_arch_software", os.path.join(TOP, "sona-tools", "sona_arch_software.py"))
arch_spec = importlib.util.spec_from_loader("sona_arch_software", arch_loader)
arch_sw = importlib.util.module_from_spec(arch_spec)
arch_loader.exec_module(arch_sw)
parsed = arch_sw._parse_search(
    "extra/kpat 24.12.0-1 (kde-applications kde-games) [installed]\n"
    "    Offers a selection of solitaire card games\n"
    "extra/ardour 8.10-1 (pro-audio)\n    Professional-grade digital audio workstation\n"
    "core/bash 5.2-1 [installed]\n    The GNU Bourne Again shell\n")
check("Arch: the groups are read from pacman's list",
      [r["groups"] for r in parsed] == [["kde-applications", "kde-games"], ["pro-audio"], []]
      and parsed[0]["installed"] and not parsed[1]["installed"], repr(parsed))
m.categorize_rows(parsed, {}, {}, mains_known=False)
check("Arch: and they decide the category",
      [r["category"] for r in parsed] == ["Games", "Sound and Music", "System"],
      repr([r["category"] for r in parsed]))

# The page's lists, with Sona's picks.
PICKS = [
    ("Games", "steam", "Steam", "games from the Steam store", "not installed"),
    ("Games", "sona-the-killer", "The Killer", "online audio shooting game by Chase",
     "not installed; Enter picks it to install"),
    ("Music and video", "vlc", "VLC", "plays almost any video or music file", "not installed"),
    ("Making audio and video", "audacity", "Audacity", "record and edit audio", "not installed"),
    ("Speech and voices", "dectalk-pc", "DECtalk PC, by Josh", "the DECtalk PC card",
     "not installed; Enter picks it to install"),
    (m.TEAM_CATEGORY, "dectalk-pc", "DECtalk PC, by Josh", "the DECtalk PC card",
     "not installed; Enter picks it to install"),
    (m.TEAM_CATEGORY, "sona-mega-city", "Mega City, by Chase",
     "online audio game by Chase: drive, shop and fight in a city you hear",
     "not installed; Enter picks it to install"),
    (m.SONA_CATEGORY, "linda", "Linda", "the screen reader", m.CORE_LABEL),
    (m.SONA_CATEGORY, "firefox", "Firefox", "Mozilla's web browser", m.REMOVABLE),
]
m.popular = lambda include_core=False: list(PICKS)
curated = m.curated_software()
catalog = m.categorize_rows(nix_rows(), INDEX, {})
search = m.NixSoftware.search


def names(view, words=()):
    return [r["name"] for r, _ in m.software_page_rows(view, list(words), curated, catalog,
                                                      search)]


def texts(view, words=()):
    return [t for _, t in m.software_page_rows(view, list(words), curated, catalog, search)]


games = names("cat:Games")
check("Games lists Sona's picks first, then the others by name",
      games[:2] == ["steam", "sona-the-killer"] and games[2:] == sorted(games[2:]) and
      "supertux" in games and "sona-mega-city" in games, repr(games))
check("Steam, also in nixpkgs, is listed once", games.count("steam") == 1, repr(games))
check("a pick is marked Recommended", texts("cat:Games")[0].startswith("Steam, Recommended, "),
      texts("cat:Games")[0])
check("in All Software, Space picks (Enter says what it needs)",
      "Space picks it to install" in texts("cat:Games")[1], texts("cat:Games")[1])
team = names("cat:" + m.TEAM_CATEGORY)
check("Made by the Sona team has the team's programs", team == ["dectalk-pc", "sona-mega-city"],
      repr(team))
check("a team program is marked Made by the Sona team",
      "Made by the Sona team" in texts("cat:" + m.TEAM_CATEGORY)[0])
check("DECtalk PC is under Speech and voices too, first",
      names("cat:Speech and voices")[:2] == ["dectalk-pc", "espeak-ng"],
      repr(names("cat:Speech and voices")))
check("VLC (Music and video) is under Video", names("cat:Video")[0] == "vlc",
      repr(names("cat:Video")))
check("Audacity (Making audio and video) is under Sound and Music, once",
      names("cat:Sound and Music").count("audacity") == 1 and
      names("cat:Sound and Music")[0] == "audacity", repr(names("cat:Sound and Music")))
rec = names("recommended")
check("Recommended has the picks and not what comes with Sona",
      "steam" in rec and "dectalk-pc" in rec and "linda" not in rec and "firefox" not in rec,
      repr(rec))
check("Recommended says each one's category",
      any(t.endswith("(Games)") for t in texts("recommended")), repr(texts("recommended")))
check("Included with Sona has what came with Sona",
      names("cat:" + m.SONA_CATEGORY) == ["linda", "firefox"], repr(names("cat:" + m.SONA_CATEGORY)))
check("Firefox, which came with Sona, is under Internet as well",
      "firefox" in names("cat:Internet"), repr(names("cat:Internet")))
every = [r["name"] for r in catalog] + [r["name"] for r in curated]
in_cats = {n for c in m.SOFTWARE_CATEGORIES for n in names("cat:" + c)}
for name in HIDDEN:
    check(f"{name} is in no category's list", name not in in_cats)
found = names("", ["libpng"])
check("a search still finds libpng", found[:1] == ["libpng"], repr(found))
found = names("", ["requests"])
check("a search still finds python3Packages.requests", "python3Packages.requests" in found,
      repr(found))
found = names("cat:Games", ["audio"])
check("a search goes through everything, whatever category is chosen",
      "audacity" in found and "sona-the-killer" in found and "orca" not in found, repr(found))
check("a search lists Sona's picks first", found[0] in ("audacity", "sona-the-killer",
                                                         "sona-mega-city", "dectalk-pc"),
      repr(found))
found = names("", ["http"])
check("in a search, programs come before libraries of the same words",
      found == ["httpie", "python3Packages.requests"], repr(found))
check("Other holds programs with no better place", "hello" in names("cat:Other"))
check("only Sona's picks need no package lists",
      not m.software_view_needs_catalog("recommended")
      and not m.software_view_needs_catalog("cat:" + m.TEAM_CATEGORY)
      and m.software_view_needs_catalog("cat:Games"))

# Every old Popular Software group has a place, and every pick a home.
popular_json = json.load(open(os.path.join(TOP, "sona-tools", "popular.json")))
missing = sorted({cat for cat, _, _, _ in popular_json if cat not in m.POPULAR_HOME})
check("every popular.json group has a category", not missing, repr(missing))
check("the categories are each named once", len(set(m.SOFTWARE_CATEGORIES)) ==
      len(m.SOFTWARE_CATEGORIES))
check("every home is a category",
      set(m.POPULAR_HOME.values()) | set(m.POPULAR_ITEM_HOME.values()) <= set(m.SOFTWARE_CATEGORIES))

# Control+J and the help.
for words in ("app store", "store", "software", "popular", "popular software", "all software"):
    first = (m.search_manager_topics(words) or [("", "", "")])[0][0]
    check(f"Control+J {words!r} goes to All Software", first == "all-software", first)
check("no Control+J topic is Popular Software any more",
      not any(tid == "popular" for tid, _, _ in m.MANAGER_TOPICS))
check("the keyboard help names All Software and no Popular Software",
      "All Software" in m.HELP and "Popular Software" not in m.HELP)
check("the keyboard help gives All Software Alt+L", "Alt+L All Software" in m.HELP)

# Installed with Sona Manager (NixOS), where Sona Manager looks for it.
nix = open(os.path.join(TOP, "sona-tools.nix")).read()
check("software-categories.nix is installed in share/sona",
      "software-categories.nix $out/share/sona/software-categories.nix" in nix)
check("software-categories.nix is there", os.path.exists(
    os.path.join(TOP, "sona-tools", "software-categories.nix")))

if failures:
    print(f"{len(failures)} FAILED: " + "; ".join(failures))
    sys.exit(1)
print("All Software category checks passed.")

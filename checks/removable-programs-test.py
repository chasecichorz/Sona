# checks/removable-programs-test.py: programs that come with Sona and can
# be removed and put back (sona-programs.nix), in Sona Manager
# (sona-tools/sona), and the Talking Clock without its sound packs
# (sona-tools/sona-clock).
#
#     python3 checks/removable-programs-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Everything happens in a scratch folder that stands in for /etc/nixos and
# /etc/sona: the real files are never read or written, and nothing is
# rebuilt (the rebuild is a stand-in that says whether it "worked").
#
# What it proves: "sona remove" takes a program that comes with Sona by its
# id, its command or its name, and writes it into sona-programs.json;
# "sona add" puts it back; a program a part of Sona still needs (Sona
# Kids) is said to stay; a failed rebuild leaves the files exactly as they
# were, also when there was no file before; other keys in the file are
# kept; programs added from NixOS work as before, also together with
# Sona's own in one go; Restore My Setup takes only ids this Sona knows;
# and the Talking Clock offers only its Standard sounds, and falls back to
# them, when its sound packs are gone.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="removable-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
os.environ.update(HOME=os.path.join(scratch, "home"),
                  XDG_CONFIG_HOME=os.path.join(scratch, "home", ".config"),
                  XDG_CACHE_HOME=os.path.join(scratch, "home", ".cache"),
                  XDG_DATA_DIRS=os.path.join(scratch, "share"))
ETC = os.path.join(scratch, "etc-nixos")
STATE = os.path.join(scratch, "etc-sona")
os.makedirs(ETC)
os.makedirs(STATE)
os.makedirs(os.environ["HOME"])

failures = []


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


m = load("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
m.APPS_FILE = os.path.join(ETC, "sona-apps.json")
m.PREVIOUS_FILE = os.path.join(ETC, ".sona-apps-previous.json")
m.PROGRAMS_FILE = os.path.join(ETC, "sona-programs.json")
m.PROGRAMS_STATE = os.path.join(STATE, "programs.json")
m.INSTALLED_STATE = os.path.join(STATE, "installed.json")
m.FLAKE_FILE = os.path.join(STATE, "flake")
# The functions' own defaults were fixed when the file was read: point
# them at the scratch folder too, so nothing can reach the real /etc/nixos.
m.load_apps.__defaults__ = (m.APPS_FILE,)
m.save_apps.__defaults__ = (m.APPS_FILE,)
m.load_choice.__defaults__ = (m.PROGRAMS_FILE,)
m.load_removed.__defaults__ = (m.PROGRAMS_FILE,)
m.save_removed.__defaults__ = (m.PROGRAMS_FILE,)
with open(m.FLAKE_FILE, "w") as f:
    f.write(ETC + "#sona")
# Never the real nix or nixos-rebuild.
builds = []
build_works = [True]


def stand_in_rebuild(log):
    builds.append(load_removed_now())
    return build_works[0]


def load_removed_now():
    try:
        with open(m.PROGRAMS_FILE) as f:
            return json.load(f).get("removed")
    except OSError:
        return None


m.rebuild = stand_in_rebuild
m.exists = lambda name: name in ("hello", "audacity")

# The same catalog is read by NixOS and Arch.
with open(os.path.join(TOP, "sona-tools", "catalog.json")) as f:
    ids = [item["id"] for item in json.load(f)]
with open(os.path.join(TOP, "team-software", "catalog.json")) as f:
    optional = json.load(f)
ids += list(optional)
# Josh took these games down for good (December 2026; LifePulse Atlas
# on December 17). They must never
# come back into Sona's catalog or its optional team software.
TAKEN_DOWN = {"open-road-trucker", "road-ready", "lifepulse-atlas", "pet-pals",
              "github-notifier"}
TEAM_IDS = {"clock-sounds", "media-center", "talking-maps", "jukebox",
            "open-world", "bluetooth-pairing",
            "purple-desserts", "storyshelf", "space-battles",
            "sona-studio", "audiovault-desktop", "sona-teamtalk-bot",
            "postroom"} | set(optional)
MINIMAL_IDS = {"brave", "dictation", "audiovault-desktop"}


def system_built(removed, needed=None, base="full", added=None):
    """/etc/sona/programs.json as the system would be built from removed."""
    needed = needed or {}
    added_set = set(added or [])
    progs = [{"id": i, "name": {"media-center": "Sona Media Center",
                                 "talking-maps": "Talking Maps",
                                 "purple-desserts": "Purple Desserts"}.get(i, i),
              "by": "Josh" if i in TEAM_IDS else "", "about": "about " + i,
              "minimal": i in MINIMAL_IDS, "optional": i in optional,
              "commands": {"media-center": ["sona-media-center", "sona-radio"],
                           "teamtalk": ["teamtalk5", "tt5"],
                           "talking-maps": ["talking-maps"],
                           "purple-desserts": ["purple-desserts"]}.get(i, [i]),
              "with": "Something goes with it." if i == "media-center" else "",
              "installed": (((base == "full" and i not in optional)
                             or i in MINIMAL_IDS or i in added_set)
                            and i not in removed) or bool(needed.get(i)),
              "removed": (i in removed or (i == "teamtalk" and
                                           bool({"teamtalk5", "tt5"}.intersection(removed)))),
              "neededBy": needed.get(i, [])} for i in ids]
    with open(m.PROGRAMS_STATE, "w") as f:
        json.dump({"base": base, "removed": removed, "added": sorted(added_set),
                   "programs": progs}, f)


said = []
log = said.append
system_built([])

# Nothing removed yet: no file, every program installed.
check("Open Road Trucker and Road Ready stay out of Sona for good",
      not (TAKEN_DOWN & set(ids)) and not any("trucker" in i for i in ids))
check("no file: nothing is removed", m.load_removed() == [])
check("no file: Talking Maps is installed", m.is_installed("talking-maps"))
check("an unknown id counts as installed (an older system)", m.is_installed("no-such"))

# Removed by its command name.
out = m.do_remove(["sona-media-center"], log)
check("remove by command writes the id", load_removed_now() == ["media-center"])
check("the rebuild saw the new file", builds[-1] == ["media-center"])
check("the result names it and says how to put it back",
      "Sona Media Center" in out and "sona add media-center" in out
      and "Something goes with it." in out)
system_built(["media-center"])
check("sona list knows it is removed", [p["id"] for p in m.removable_programs()
                                         if p["removed"]] == ["media-center"])

# Removing it again does nothing.
check("removing it again changes nothing", m.do_remove(["media-center"], log)
      == "Nothing to remove." and load_removed_now() == ["media-center"])

# By its name, and together with a program added from NixOS.
with open(m.APPS_FILE, "w") as f:
    json.dump(["hello"], f)
out = m.do_remove(["Talking Maps", "hello"], log)
check("remove by name, and a NixOS program in the same go",
      load_removed_now() == ["media-center", "talking-maps"] and m.load_apps() == []
      and "Talking Maps" in out and "hello" in out)
system_built(["media-center", "talking-maps"])

# A failed build puts everything back.
build_works[0] = False
try:
    m.do_remove(["purple-desserts"], log)
    check("a failed build is an error", False)
except RuntimeError:
    check("a failed build is an error", True)
check("a failed build leaves the file as it was",
      load_removed_now() == ["media-center", "talking-maps"])
build_works[0] = True

# Put back, by id, together with a new NixOS program.
out = m.do_add(["talking-maps", "audacity"], log)
check("put back by id, and add a NixOS program",
      load_removed_now() == ["media-center"] and m.load_apps() == ["audacity"]
      and "Talking Maps" in out and "audacity" in out)
system_built(["media-center"])
check("adding one that is installed says so", m.do_add(["talking-maps"], log)
      == "Nothing to add.")

# Other keys in the file are kept (the minimal Sona work plans more).
with open(m.PROGRAMS_FILE, "w") as f:
    json.dump({"base": "full", "removed": ["media-center"], "added": []}, f)
m.do_add(["sona-radio"], log)
with open(m.PROGRAMS_FILE) as f:
    data = json.load(f)
check("put back by its other command; other keys kept",
      data == {"base": "full", "removed": [], "added": []})
system_built([])

# A failed build with no file before leaves no file.
os.remove(m.PROGRAMS_FILE)
build_works[0] = False
try:
    m.do_remove(["storyshelf"], log)
except RuntimeError:
    pass
check("a failed build with no file before leaves none", not os.path.exists(m.PROGRAMS_FILE))
build_works[0] = True

# Something Sona Kids needs: removed, and said to stay for now.
out = m.do_remove(["purple-desserts"], log)
check("removing what Sona Kids needs is written down",
      load_removed_now() == ["purple-desserts"])
system_built(["purple-desserts"], {"purple-desserts": ["Sona Kids"]})
out2 = m.do_add(["purple-desserts"], log)
check("put back while kept: it is taken off the removed list",
      load_removed_now() == [] and "Purple Desserts" in out2)
system_built(["purple-desserts"], {"purple-desserts": ["Sona Kids"]})
state = m.removable_state(m.removable("purple-desserts"))
check("All Software (Popular Software) says it is kept for Sona Kids", "Sona Kids" in state)
# do_remove of a needed one says so (the state file says neededBy).
os.remove(m.PROGRAMS_FILE)
system_built([], {"purple-desserts": ["Sona Kids"]})
out = m.do_remove(["purple-desserts"], log)
check("removing what Sona Kids uses says it stays while Sona Kids uses it",
      "stays installed while Sona Kids uses it" in out)

# All Software (once Popular Software) has the team's category with every program.
m.POPULAR_LIST = os.path.join(TOP, "sona-tools", "popular.json")
m.POPULAR_STATE = os.path.join(STATE, "popular.json")
m.installed_programs = lambda: []
m.all_services = lambda words=(): []
system_built(["jukebox"])
items = [i for i in m.popular() if i[0] == m.TEAM_CATEGORY]
check("All Software lists the team programs under Made by the Sona team",
      {i[1] for i in items} == TEAM_IDS | {"sona-station", "sona-sonobus"})
check("a removed one says Enter picks it to put it back",
      next(i[4] for i in items if i[1] == "jukebox").startswith("removed;"))
check("an installed one says it can be removed",
      next(i[4] for i in items if i[1] == "open-world") == m.REMOVABLE)

# All Software as a computer built from this Sona shows it: the real
# catalog, with its "by", and nothing added. Programs that bring voices
# for Speech Dispatcher are where people look for them, under Speech and
# voices (DECtalk PC was not, on December 22, 2026). DECtalk PC is
# Brandon's, so it is under Made by the Sona team too, and in the list
# once when everything is shown.
with open(os.path.join(TOP, "sona-tools", "catalog.json")) as f:
    catalog = json.load(f)
with open(m.PROGRAMS_STATE, "w") as f:
    json.dump({"base": "full", "removed": [], "added": [], "programs": [
        dict(p, installed=not p.get("optional"), removed=False, neededBy=[])
        for p in catalog]}, f)
voice_programs = {p["id"] for p in catalog if "Speech Dispatcher" in p.get("about", "")}
team = {p["id"] for p in catalog if p.get("by")}
everything = m.popular()
check("the catalog's voice programs include DECtalk PC, DECtalk and Retro voices",
      {"dectalk-pc", "dectalk", "retro-voices"} <= voice_programs)
for name in sorted(voice_programs):
    where = [i[0] for i in everything if i[1] == name]
    check(f"{name} is in All Software under Speech and voices "
          f"({', '.join(where) or 'nowhere'})",
          "Speech and voices" in where
          and sorted(where) == sorted(["Speech and voices"]
                                      + ([m.TEAM_CATEGORY] if name in team else [])))
rows = m.popular_rows()
check("with everything shown, each program is in the list once",
      len(rows) == len({n for n, _ in rows}))
text = dict(rows).get("dectalk-pc", "")
check(f"and DECtalk PC's row says it is Brandon's, under Speech and voices ({text})",
      text.startswith("DECtalk PC, by Brandon, not installed") and text.endswith("(Speech and voices)"))
check("by category, DECtalk PC is under Speech and voices and Made by the Sona team",
      "dectalk-pc" in dict(m.popular_rows("Speech and voices"))
      and "dectalk-pc" in dict(m.popular_rows(m.TEAM_CATEGORY)))
check("a search for it finds it once",
      [n for n, _ in m.popular_rows(words=["dectalk", "pc"], include_core=True)] == ["dectalk-pc"])
# The All Software page itself (software_page_rows): its categories.
curated = m.curated_software()


def page(view, words=()):
    return m.software_page_rows(view, list(words), curated, [], m.NixSoftware.search)


team_page = [r["name"] for r, _ in page("cat:" + m.TEAM_CATEGORY)]
check("All Software's Made by the Sona team lists every team program, once",
      set(team_page) == team | {"sona-station", "sona-sonobus"}
      and len(team_page) == len(set(team_page)))
speech = page("cat:Speech and voices")
check("its Speech and voices has DECtalk PC, marked Made by the Sona team",
      any(r["name"] == "dectalk-pc" and ", Made by the Sona team, " in t for r, t in speech))
check("every voice program is under Speech and voices on the page",
      voice_programs <= {r["name"] for r, _ in speech})
check("a search on the page finds DECtalk PC once",
      [r["name"] for r, _ in page("recommended", ["dectalk", "pc"])] == ["dectalk-pc"])

# TeamTalk must stay in Chat and calls after removal. The add action uses
# the catalog ID, including when an earlier install used a command alias.
m.save_choice(removed=["teamtalk5", "tt5", "teamtalk", "yaru"], added=[], base="full")
system_built(["teamtalk5", "tt5", "teamtalk", "yaru"])
m.installed_programs = lambda: [
    ("linda", "1", False, "screen reader"),
    ("pipewire", "1", False, "sound server"),
    ("vlc", "1", False, "media player"),
]
items_default = {i[1]: i for i in m.popular()}
items_all = {i[1]: i for i in m.popular(include_core=True)}
check("a removed TeamTalk remains in Chat and calls with a restore action",
      items_default["teamtalk"][0] == "Chat and calls"
      and items_default["teamtalk"][4].startswith("removed;"))
chat = {r["name"]: t for r, t in m.software_page_rows(
    "cat:Chat and calls", [], m.curated_software(), [], m.NixSoftware.search)}
check(f"and on the All Software page, under Chat and calls, Space puts it back "
      f"({chat.get('teamtalk')})", "Space picks it to put it back" in chat.get("teamtalk", ""))
check("All Software hides installed core packages by default, keeps removed raw packages",
      "linda" not in items_default and "pipewire" not in items_default
      and items_default["yaru"][4].startswith("removed;"))
check("All Software with include_core shows core packages with CORE_LABEL",
      items_all["linda"][0] == m.SONA_CATEGORY and items_all["linda"][4] == m.CORE_LABEL
      and items_all["pipewire"][4] == m.CORE_LABEL)
rows_default = dict(m.installed_rows(include_core=False))
rows_all = dict(m.installed_rows(include_core=True))
check("Installed Programs hides installed core packages by default",
      "linda" not in rows_default and "pipewire" not in rows_default
      and "vlc" in rows_default and "yaru" in rows_default)
check("Installed Programs with include_core shows core packages with CORE_LABEL",
      m.CORE_LABEL in rows_all.get("linda", "")
      and m.CORE_LABEL in rows_all.get("pipewire", ""))
check("core_package_reason gives specific explanations by role",
      "silent" in m.core_package_reason("linda")
      and "sound" in m.core_package_reason("pipewire").lower()
      and "Wi-Fi" in m.core_package_reason("networkmanager")
      and "update" in m.core_package_reason("nix").lower()
      and m.core_package_reason("talking-maps") == ""
      and m.core_package_reason("yaru") == "")
check("core_remove_warning explains why to keep the package and how to recover",
      "recommended to keep" in m.core_remove_warning("pipewire", "PipeWire")
      and "sound" in m.core_remove_warning("pipewire", "PipeWire").lower()
      and "boot menu" in m.core_remove_warning("pipewire", "PipeWire"))
check("adding TeamTalk clears all its old names and leaves other changes alone",
      "Installed:" in m.do_add(["teamtalk"], log) and load_removed_now() == ["yaru"])
m.installed_programs = lambda: []

for base in ("full", "minimal"):
    m.save_choice(removed=[], added=[], base=base)
    system_built([], base=base)
    m.do_add(["sona-arcade"], log)
    check(f"{base}: team apps that do not come with Sona can be added",
          m.load_added() == ["sona-arcade"])
    system_built([], base=base, added=["sona-arcade"])
    m.do_remove(["sona-arcade"], log)
    check(f"{base}: removing an optional app clears the add choice",
          m.load_added() == [] and load_removed_now() == [])

# Removing any non-catalog or core package, and putting it back.
os.remove(m.PROGRAMS_FILE)
system_built([])
with open(m.INSTALLED_STATE, "w") as f:
    json.dump([
        {"name": "linda", "added": False, "version": "1", "description": "screen reader"},
        {"name": "yaru", "added": False, "version": "1", "description": "theme"},
    ], f)
orig_installed_programs = m.installed_programs
m.installed_programs = lambda: [("linda", "1", False, "screen reader"),
                                ("yaru", "1", False, "theme")]
said.clear()
out = m.do_remove(["linda", "yaru"], log)
check("removing raw and core packages warns on core and writes both to removed",
      load_removed_now() == ["linda", "yaru"]
      and any("Warning:" in s and "silent" in s for s in said)
      and "sona add linda yaru" in out)
check("extra_removed lists non-catalog removed packages",
      m.extra_removed() == ["linda", "yaru"])
check("a removed core package still appears in Installed Programs even when core is hidden",
      "linda" in dict(m.installed_rows(include_core=False)))
check("putting back raw and core packages removes them from removed",
      "linda" in m.do_add(["linda", "yaru"], log) and load_removed_now() == [])

# Minimal Sona: add extra catalog program, remove it, remove a minimal-base program.
m.save_choice(removed=[], added=[], base="minimal")
system_built([], base="minimal")
m.do_add(["vlc"], log)
with open(m.PROGRAMS_FILE) as f:
    data = json.load(f)
check("Minimal Sona: adding vlc adds it to added",
      data == {"base": "minimal", "removed": [], "added": ["vlc"]})
system_built([], base="minimal", added=["vlc"])
m.do_remove(["vlc"], log)
with open(m.PROGRAMS_FILE) as f:
    data = json.load(f)
check("Minimal Sona: removing added vlc takes it out of added without adding to removed",
      data == {"base": "minimal", "removed": [], "added": []})
m.do_remove(["brave"], log)
with open(m.PROGRAMS_FILE) as f:
    data = json.load(f)
check("Minimal Sona: removing Brave from minimal base puts it in removed",
      data == {"base": "minimal", "removed": ["brave"], "added": []})
m.installed_programs = orig_installed_programs
if os.path.exists(m.INSTALLED_STATE):
    os.remove(m.INSTALLED_STATE)
os.remove(m.PROGRAMS_FILE)
system_built([])

# Restore My Setup: only ids this Sona knows, keeping base and added.
saved = os.path.join(scratch, "saved", "sona-setup")
os.makedirs(saved)
with open(os.path.join(saved, "sona-programs.json"), "w") as f:
    json.dump({"removed": ["storyshelf", "something-else"]}, f)
said.clear()
got = m.restore_checked(saved, log)
check("Restore My Setup keeps known ids and skips the rest",
      json.loads(got[m.PROGRAMS_FILE]) == {"removed": ["storyshelf"]}
      and any("something-else" in s for s in said))
with open(os.path.join(saved, "sona-programs.json"), "w") as f:
    json.dump({"base": "minimal", "removed": ["brave"], "added": ["vlc", "nope"]}, f)
said.clear()
got = m.restore_checked(saved, log)
check("Restore My Setup keeps minimal base and known added ids",
      json.loads(got[m.PROGRAMS_FILE]) == {"added": ["vlc"], "base": "minimal", "removed": ["brave"]}
      and any("nope" in s for s in said))
with open(os.path.join(saved, "sona-programs.json"), "w") as f:
    json.dump({"removed": "storyshelf"}, f)
try:
    m.restore_checked(saved, log)
    check("a damaged sona-programs.json is refused", False)
except RuntimeError:
    check("a damaged sona-programs.json is refused", True)
check("Undo and Recent Changes keep sona-programs.json too",
      m.PROGRAMS_FILE in m.managed_files())

# The Talking Clock without its sound packs.
clock = load("sona_clock", os.path.join(TOP, "sona-tools", "sona-clock"))
clock.SOUND_DIRS = [os.path.join(scratch, "no-sounds")]
check("without the packs only Standard is offered",
      clock.installed_choices(clock.PACKS) == [("standard", "Standard")])
check("without the packs only the Westminster chime is offered",
      [k for k, _ in clock.installed_choices(clock.CHIME_SOUNDS)] == ["westminster"])
check("without the packs only the desktop's alarm is offered",
      [k for k, _ in clock.installed_choices(clock.ALARM_CHOICES)] == ["desktop"])
check("a chime from a removed pack can't be made, so the Westminster one plays",
      clock.struck_file("church", 0, 3) is None)
data = dict(clock.DEFAULTS, alarm_sound="cuckoo")
clock.find_sound = lambda names: "/desktop/alarm.oga"
check("an alarm from a removed pack rings with the desktop's alarm",
      clock.alarm_path(data) == "/desktop/alarm.oga")
clock.SOUND_DIRS = [os.path.join(TOP, "sona-tools", "clock-sounds")]
check("with the packs every pack is offered",
      len(clock.installed_choices(clock.PACKS)) == len(clock.PACKS))
check("with the packs the pack's alarm rings",
      clock.alarm_path(data).endswith("alarm_cuckoo.ogg"))
# Installed as their own package: found through XDG_DATA_DIRS.
share = os.path.join(scratch, "share", "sona-clock", "sounds")
os.makedirs(share)
shutil.copy(os.path.join(TOP, "sona-tools", "clock-sounds", "chime_calm.wav"), share)
clock2 = load("sona_clock2", os.path.join(TOP, "sona-tools", "sona-clock"))
check("the packs are found in share/sona-clock/sounds on XDG_DATA_DIRS",
      clock2.pack_sound("chime_calm.wav") == os.path.join(share, "chime_calm.wav"))

# A person's own chime and alarm (sona-clock-chime puts them in
# ~/.local/share/sona-clock/sounds) are offered, by the name they gave.
own = os.path.join(scratch, "own-sounds")
os.makedirs(own)
shutil.copy(os.path.join(TOP, "sona-tools", "clock-sounds", "chime_calm.wav"),
            os.path.join(own, "chime_my_song.wav"))
shutil.copy(os.path.join(TOP, "sona-tools", "clock-sounds", "alarm_cuckoo.ogg"),
            os.path.join(own, "alarm_my_song.ogg"))
with open(os.path.join(own, "my_song.json"), "w") as f:
    json.dump({"name": "My Song", "spacing": 0}, f)
shutil.copy(os.path.join(TOP, "sona-tools", "clock-sounds", "alarm_cuckoo.ogg"),
            os.path.join(own, "alarm_only_alarm.ogg"))
clock2.USER_SOUND_DIR = own
clock2.SOUND_DIRS = [own]
check("an own chime is offered by its name",
      ("my_song", "My Song") in clock2.installed_choices(clock2.all_chime_sounds()))
check("an own alarm is offered",
      [k for k, _ in clock2.installed_choices(clock2.all_alarm_choices())]
      == ["desktop", "my_song", "only_alarm"])
check("an own chime and alarm together make a pack",
      ("my_song", "My Song") in clock2.installed_choices(clock2.all_packs()))
check("an own alarm rings",
      clock2.alarm_path(dict(clock2.DEFAULTS, alarm_sound="my_song"))
      == os.path.join(own, "alarm_my_song.ogg"))
check("an own chime plays once, not once for each hour",
      clock2.struck_file("my_song", 0, 3) == os.path.join(own, "chime_my_song.wav"))
clock2.CONFIG = os.path.join(scratch, "clock.json")
with open(clock2.CONFIG, "w") as f:
    json.dump({"chime_sound": "my_song", "alarm_sound": "my_song"}, f)
check("chosen own sounds are kept when the settings are read",
      (clock2.load()["chime_sound"], clock2.load()["alarm_sound"]) == ("my_song", "my_song"))

if failures:
    print(f"{len(failures)} failed.")
    sys.exit(1)
print("All removable program checks passed.")

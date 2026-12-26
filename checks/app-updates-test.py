# checks/app-updates-test.py: Sona's apps update every day on their own
# (sona update apps, sona app-updates, Sona Manager's Updates), apart from
# the core, without a virtual machine.
#
#     python3 checks/app-updates-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python and git
# only. Everything happens in a scratch folder that stands in for
# /etc/nixos, /etc/sona and /var/lib/sona; building, the list from GitHub
# and the processes are stand-ins, and the real files are never read or
# written.
#
# What it proves:
#   - Is it open: an app counts as open when one of its processes (or a
#     process it started) has a window, or runs in a terminal; its
#     background service or login entry with no window does not; when
#     windows can't be known (no X display, Wayland), what the person
#     started counts and services do not. On Arch, by the package's files.
#   - The plan: apps move to the versions on the list; the core's versions
#     are never part of it; an app that doesn't move, whatever the reason,
#     keeps what it has (its own pin, with the time of the list it came
#     from, or the core's version); an update that failed here lately, or
#     that the person took back, waits; an app the core doesn't know waits
#     for the weekly release; one that is not installed gets no entry; a
#     list, or one version on it, from before the core counts no more.
#   - sona update apps: writes only sona-app-pins.json (flake.lock and
#     flake.nix stay as they were), rebuilds, lands in Recent Changes, and
#     reverting it puts the old list back; an open app is updated by the
#     next run after it was closed (--waiting, with the list fetched
#     before); a failed build puts everything back, and is tried again two
#     days later; when several fail together, the ones that build alone
#     still go in; a version the person took back does not come again by
#     itself, but the next one does.
#   - Nothing is changed while this computer runs an older system version
#     from the boot menu, or another Sona than its files name.
#   - Cleaning: however often the apps were updated, one system version
#     with the Sona from before, and the one the computer was started with,
#     stay in the boot menu.
#   - The choice: on unless the person turns it off; off, the daily timer
#     does nothing but "sona update apps" by hand still works; an update
#     running meanwhile does not undo the choice.
#   - The notice: an update by the daily timer notes what it updated, and
#     the person's session (sona notify) says it once, in a notification;
#     not after an update by hand, not when turned off, not a day later.
#   - The programs from Flathub (sona update flathub, with a stand-in for
#     flatpak): the new ones are named; what could not be updated, and a
#     Flathub that doesn't answer, are said. After an update, root starts
#     that as each person, never as itself; the one who asked hears of
#     their own programs, the others get a notice. The change is in Recent
#     Changes, and the next one can be made, before that begins.
#   - Arch: only installed Sona app packages that are not open, and not one
#     whose new version would change a package of the core.
#   - tools/app-pins.py makes the list from a checkout, tells a new list
#     from one already published, and keeps an app that doesn't work with
#     the weekly Sona at the version it had there. Every field that a recipe
#     reads of its entry is on the list.

import atexit
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="app-updates-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
os.environ.update(HOME=os.path.join(scratch, "me"),
                  XDG_CONFIG_HOME=os.path.join(scratch, "me", ".config"))
ETC = os.path.join(scratch, "etc-nixos")
STATE = os.path.join(scratch, "etc-sona")
VAR = os.path.join(scratch, "var-lib-sona")
for d in (ETC, STATE, VAR, os.environ["HOME"]):
    os.makedirs(d)

failures = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


m = load("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
m.FLAKE_FILE = os.path.join(STATE, "flake")
m.APP_PINS_FILE = os.path.join(ETC, "sona-app-pins.json")
m.APP_VERSIONS = os.path.join(STATE, "app-versions.json")
m.HISTORY = os.path.join(VAR, "history.json")
m.on_arch = lambda: False
m.app_state_path = lambda: os.path.join(VAR, "app-updates.json")
m.removable_programs = lambda: [{"id": "dice-dash-party", "name": "Dice Dash Party",
                                 "commands": ["dice-dash-party"]}]
for name in ("APPS_FILE", "SERVICES_FILE", "EXTRA_FILE", "SETTINGS_FILE", "USERS_FILE",
             "HARDWARE_FILE", "PROGRAMS_FILE", "DESKTOPS_FILE"):
    setattr(m, name, os.path.join(ETC, os.path.basename(getattr(m, name))))
with open(m.FLAKE_FILE, "w") as f:
    f.write(ETC + "#sona")
check("the list of app versions is one of the files Undo and Recent Changes keep",
      m.APP_PINS_FILE in m.managed_files())


# ----- is it open -----

def proc(pid, argv, ppid=1, tty=False, cgroup="/user.slice/user-1000.slice/session-2.scope",
         exe="", env=None):
    return {"pid": pid, "ppid": ppid, "uid": 1000, "argv": argv, "exe": exe, "tty": tty,
            "cgroup": cgroup, "dir": "/nonexistent",
            "env": {"DISPLAY": ":0", "XAUTHORITY": "/home/x/.Xauthority"} if env is None else env}


STUDIO = "/nix/store/" + "a" * 32 + "-sona-studio-0.1/bin/.sona-studio-wrapped"
CABLES = "/nix/store/" + "b" * 32 + "-virtual-cables-1.2/bin/virtual-cables"
PY = "/nix/store/" + "c" * 32 + "-python3-3.14.1/bin/python3.14"
SERVICE = "/user.slice/user-1000.slice/user@1000.service/app.slice/sona-media-center.service"
AUTOSTART = ("/user.slice/user-1000.slice/user@1000.service/app.slice/"
             "app-sona\\x2dstudio@autostart.service")
apps = {"sona-studio": {"sona-studio"}, "virtual-cables": {"virtual-cables"},
        "sona-media-center": {"sona-media-center"}}
check("a program is known by its package's name, through its wrapper",
      {"sona-studio", "python3.14", "python3"} <= m.process_names([PY, STUDIO], PY)
      or "sona-studio" in m.process_names([PY, STUDIO], PY))
check("and by the name of the command it runs",
      "virtual-cables" in m.process_names(["virtual-cables"], ""))
MEGA = "/nix/store/" + "f" * 32 + "-sona-mega-city-1.95.0-20261224.1/share/mega-city/client"
check("a package's name ends where its version begins, also when a date is part of that",
      m.process_names([MEGA], "") == {"sona-mega-city", "client"})
LESSONS = "/nix/store/" + "f" * 32 + "-sona-education-2-1.3.0/share/start"
check("but a number that belongs to the name stays in it",
      m.process_names([LESSONS], "") == {"sona-education-2", "start"})
check("a program that Python runs as a module goes by the module's name",
      "sona-telegram" in m.process_names([PY, "-BsP", "-m", "sona_telegram.main"], PY))


def windows(*pids):
    return lambda display, xauth: set(pids)


procs = [proc(10, [PY, STUDIO], exe=PY), proc(11, [CABLES], exe=CABLES)]
check("an app with a window open is open",
      m.apps_open(apps, procs, windows(10)) == {"sona-studio"})
check("an app with no window, started by the person, is not open when windows are known",
      m.apps_open(apps, procs, windows()) == set())
procs = [proc(20, [CABLES], exe=CABLES, cgroup=SERVICE)]
check("a background service with no window is not open",
      m.apps_open(apps, procs, windows()) == set())
check("its window open, it is",
      m.apps_open(apps, procs, windows(20)) == {"virtual-cables"})
procs = [proc(30, [PY, STUDIO], exe=PY, cgroup=AUTOSTART)]
check("a login entry with no window is not open", m.apps_open(apps, procs, windows()) == set())
procs = [proc(40, [PY, STUDIO], exe=PY), proc(41, ["/nix/store/" + "d" * 32 + "-mpv-1/bin/mpv"],
                                               ppid=40)]
check("a window of a program it started counts for the app",
      m.apps_open(apps, procs, windows(41)) == {"sona-studio"})
procs = [proc(50, ["/nix/store/" + "e" * 32 + "-station-1.0/bin/station"], tty=True,
              cgroup=SERVICE)]
check("an app in a terminal is open", m.apps_open({"station": {"station"}}, procs,
                                                   windows()) == {"station"})
procs = [proc(60, [CABLES], exe=CABLES, env={}),
         proc(61, [PY, STUDIO], exe=PY, cgroup=SERVICE, env={})]
check("with no display to ask: what the person started is open, a service is not",
      m.apps_open(apps, procs, windows(61)) == {"virtual-cables"})
procs = [proc(70, [CABLES], exe=CABLES, env={"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"})]
check("on Wayland, where windows can't be listed, the same",
      m.apps_open(apps, procs, windows()) == {"virtual-cables"})
check("when the display can't be asked, the same",
      m.apps_open(apps, [proc(80, [CABLES], exe=CABLES)], lambda d, x: None) == {"virtual-cables"})
asked = []
m.apps_open(apps, [proc(90, [CABLES], exe=CABLES), proc(91, [PY, STUDIO], exe=PY)],
            lambda d, x: asked.append(d) or set())
check("each display is asked once", asked == [":0"])
check("on Arch, by the files of its package",
      m.apps_open({"sona-jukebox": {"/usr/bin/sona-jukebox"}},
                  [proc(95, ["/usr/bin/python3", "/usr/bin/sona-jukebox"], exe="/usr/bin/python3.14")],
                  windows(95), match=m.files_match) == {"sona-jukebox"})


# ----- the plan -----

def pin(rev, when, owner="chasecichorz", repo="sona-studio"):
    return {"owner": owner, "repo": repo, "rev": rev, "narHash": "sha256-" + rev,
            "lastModified": when}


CORE_TIME = 1000
current = {"version": 1, "core": {"lastModified": CORE_TIME}, "from": None,
           "inputs": {"sona-studio": {"rev": "s1", "lastModified": 900, "pinned": False},
                      "virtual-cables": {"rev": "v1", "lastModified": 900, "pinned": False},
                      "postroom": {"rev": "p1", "lastModified": 900, "pinned": False}},
           "catalog": {"dice-dash-party": {"rev": "d1", "version": "1.0", "pinned": False}},
           "programs": {"rsgames": {"rev": "2.3", "version": "2.3", "pinned": False},
                        "open-world": {"rev": "o1", "version": "2.38.0", "pinned": False}}}
published = {"version": 1, "from": {"rev": "main2", "lastModified": 2000},
             "inputs": {"sona-studio": pin("s2", 1900),
                        "virtual-cables": pin("v2", 1900, repo="virtual-cables"),
                        "postroom": pin("p1", 900, repo="postroom"),
                        "brand-new-app": pin("n1", 1900, repo="brand-new-app")},
             "catalog": {"dice-dash-party": {"repo": "sona-groop/dice-dash-party", "rev": "d2",
                                             "hash": "sha256-d2", "version": "1.1"}},
             "programs": {"rsgames": {"rev": "2.4", "set": {"version": "2.4", "hash": "sha256-r"}},
                          "open-world": {"rev": "o1", "set": {"rev": "o1", "version": "2.38.0"}}}}
plan = m.app_plan(published, current, {})
check("apps with newer versions on the list move",
      sorted(plan["update"]) == ["dice-dash-party", "rsgames", "sona-studio", "virtual-cables"])
check("the new list holds them, from main's commit",
      plan["pins"]["inputs"]["sona-studio"]["rev"] == "s2"
      and plan["pins"]["catalog"]["dice-dash-party"]["rev"] == "d2"
      and plan["pins"]["programs"]["rsgames"]["set"]["version"] == "2.4"
      and plan["pins"]["from"]["rev"] == "main2")
check("only apps are in it, nothing of the core",
      set(plan["pins"]) == {"version", "from", "inputs", "catalog", "programs"}
      and not {"sona", "nixpkgs", "linda", "home-manager"} & set(plan["pins"]["inputs"]))
check("an app this Sona does not know yet waits for the weekly release",
      plan["unknown"] == ["brand-new-app"] and "brand-new-app" not in plan["pins"]["inputs"])
plan = m.app_plan(published, current, {}, open_apps={"sona-studio"})
check("an open app is not updated now", "sona-studio" not in plan["update"]
      and plan["open"] == ["sona-studio"])
check("and with no pin of its own it keeps the core's version (no pin)",
      "sona-studio" not in plan["pins"]["inputs"])
running_pinned = json.loads(json.dumps(current))
running_pinned["inputs"]["sona-studio"] = {"rev": "s1b", "lastModified": 1500, "pinned": True}
local = {"version": 1, "from": {"rev": "main1", "lastModified": 1500},
         "inputs": {"sona-studio": pin("s1b", 1500)}, "catalog": {}}
kept = dict(pin("s1b", 1500), held=True, **{"from": 1500})
for why, how in (("that is open", {"open_apps": {"sona-studio"}}),
                 ("whose update failed here lately", {"failed": {"sona-studio": "s2"}}),
                 ("whose new version was taken back", {"back": {"sona-studio": "s2"}}),
                 ("that is not installed any more", {"absent": {"sona-studio"}})):
    plan = m.app_plan(published, running_pinned, local, **how)
    check(f"an app {why} keeps its own version, with the time of its list",
          plan["pins"]["inputs"]["sona-studio"] == kept)
missing = dict(published, inputs={k: v for k, v in published["inputs"].items() if k != "sona-studio"})
plan = m.app_plan(missing, running_pinned, local)
check("so does one that is not on the list any more (it does not go back to the core's)",
      plan["pins"]["inputs"]["sona-studio"] == kept)
later = json.loads(json.dumps(published))
later["from"] = {"rev": "main3", "lastModified": 2500}
later["inputs"]["virtual-cables"] = pin("v3", 2400, repo="virtual-cables")
now = json.loads(json.dumps(running_pinned))
now["inputs"]["virtual-cables"] = {"rev": "v2", "lastModified": 1900, "pinned": True}
again = m.app_plan(later, now, plan["pins"], open_apps={"sona-studio"})
check("kept once more, it still has the time of the list it came from, not of the later one",
      "virtual-cables" in again["update"] and again["pins"]["inputs"]["sona-studio"] == kept)
unknown = {"version": 1, "from": {"rev": "main1", "lastModified": 1500},
           "inputs": {"sona-studio": dict(pin("s1b", 1400), held=True)}, "catalog": {}}
plan = m.app_plan(missing, running_pinned, unknown)
check("one kept by an older Sona Manager, which noted no time, gets none that is made up",
      plan["pins"]["inputs"]["sona-studio"] == dict(pin("s1b", 1400), held=True))
stays = json.loads(json.dumps(published))
stays["inputs"]["sona-studio"] = dict(pin("s0", 800), held=True, **{"from": 900})
plan = m.app_plan(stays, current, {})
check("a version that stayed on the list from before this computer's Sona counts no more",
      "sona-studio" not in plan["update"] and "sona-studio" not in plan["pins"]["inputs"])
stays["inputs"]["sona-studio"] = dict(pin("s1c", 1400), held=True, **{"from": 1500})
plan = m.app_plan(stays, current, {})
check("one from after it does, with the time of its own list",
      "sona-studio" in plan["update"]
      and plan["pins"]["inputs"]["sona-studio"] == dict(pin("s1c", 1400), **{"from": 1500}))
same = dict(published, inputs=dict(published["inputs"], **{"sona-studio": pin("s1b", 1500)}))
plan = m.app_plan(same, running_pinned, local, open_apps={"sona-studio"})
check("an app that has the list's version already keeps it as the list has it",
      plan["pins"]["inputs"]["sona-studio"] == pin("s1b", 1500) and plan["open"] == [])
plan = m.app_plan(published, current, {}, failed={"sona-studio": "s2"})
check("an update that did not build here lately is not tried now",
      "sona-studio" not in plan["update"] and plan["failed"] == ["sona-studio"])
plan = m.app_plan(dict(published, inputs=dict(published["inputs"], **{"sona-studio": pin("s3", 1950)})),
                  current, {}, failed={"sona-studio": "s2"})
check("unless the list has a newer version of it", "sona-studio" in plan["update"])
plan = m.app_plan(published, current, {}, back={"sona-studio": "s2"})
check("a version the person took back does not come again",
      "sona-studio" not in plan["update"] and plan["back"] == ["sona-studio"])
plan = m.app_plan(published, current, {}, back={"sona-studio": "s1d"})
check("the next newer one does", "sona-studio" in plan["update"] and plan["back"] == [])
gone = {"rsgames", "sona-studio", "dice-dash-party"}
plan = m.app_plan(published, current, {}, absent=gone)
check("an app that is not installed here is not named, and gets no entry",
      plan["update"] == ["virtual-cables"] and list(plan["pins"]["inputs"]) == ["virtual-cables"]
      and plan["pins"]["catalog"] == plan["pins"]["programs"] == {})
plan = m.app_plan(published, current, {}, absent=gone | {"virtual-cables"})
check("when only such apps moved, nothing is rebuilt", plan["pins"] is None and plan["update"] == [])
plan = m.app_plan({k: v for k, v in published.items() if k != "programs"}, current, {})
check("a list from before programs were on it still works", "rsgames" not in plan["update"]
      and "sona-studio" in plan["update"])
older = dict(published, **{"from": {"rev": "main0", "lastModified": CORE_TIME}})
plan = m.app_plan(older, current, {})
check("a list no newer than this computer's Sona changes nothing",
      plan["pins"] is None and plan["update"] == [])
same = json.loads(json.dumps(published))
same["inputs"] = {"sona-studio": pin("s1", 900)}
same["catalog"] = same["programs"] = {}
plan = m.app_plan(same, current, {})
check("nothing newer: nothing to do", plan["pins"] is None)
check("what is said: what was updated, and what waits to be closed",
      m.app_result({"open": ["sona-studio"], "failed": [], "update": []}, ["virtual-cables"])
      == "Updated: Virtual Cables. Sona Studio is open, so it is updated after you close it.")
check("and when there is nothing", m.app_result({"open": [], "failed": [], "update": []}, [])
      == "Your apps are up to date.")
check("what is said of one that did not build",
      m.app_result({"open": [], "failed": ["sona-studio"], "update": []}, [])
      == "Sona Studio could not be updated on this Sona yet. Sona tries again in two days.")
check("and of one whose new version was taken back",
      m.app_result({"open": [], "failed": [], "back": ["sona-studio"], "update": []}, [])
      == "The version of Sona Studio that you took back does not come again by itself. "
         "The next newer one does.")

bins = os.path.join(scratch, "bin")
os.makedirs(bins)
for name in ("sona-studio", "teamtalk5", "claude", "codex", "agy", "sona-media-center", "space-battles"):
    open(os.path.join(bins, name), "w").close()
was = m.removable_programs
m.removable_programs = lambda: [{"id": "dice-dash-party", "installed": False},
                                {"id": "arrow-shooter", "installed": True}]
check("which apps this computer has: by their commands, and the team's by Sona's list",
      m.apps_here(["sona-studio", "postroom", "teamtalk", "claude-code", "mega-city", "codex",
                   "codex-access", "antigravity-cli", "sound-packs", "dice-dash-party", "arrow-shooter",
                   "never-heard-of"], bins=(bins,))
      == {"sona-studio", "teamtalk", "claude-code", "codex", "codex-access", "antigravity-cli",
          "sound-packs", "arrow-shooter"})
check("every app that is never waited for has a command it is known by",
      {k for k, (_, commands) in m.APPS.items() if not commands} - {"sound-packs"} <= set(m.APP_COMMANDS))
check("a library is here when an app that is built with it is",
      m.apps_here(["steam-audio", "teamtalk-sdk"], bins=(bins,)) == {"steam-audio"})
m.removable_programs = was
real_here = m.apps_here
m.apps_here = lambda keys: real_here(keys, bins=(bins,))
check("it goes by the name of that app, said once",
      m.app_names(["steam-audio", "space-battles", "sona-studio"]) == ["Space Battles", "Sona Studio"])
check("and it is open when one of its apps is",
      m.app_process_names(["steam-audio"]) == {"steam-audio": {"sona-mud", "space-battles"}})


# ----- sona update apps -----

LOCK_TEXT = json.dumps({"nodes": {"root": {"inputs": {"sona": "sona"}},
                                  "sona": {"locked": {"lastModified": CORE_TIME}}}}) + "\n"
FLAKE_TEXT = 'inputs.sona.url = "github:chasecichorz/Sona/stable";\n'
with open(os.path.join(ETC, "flake.lock"), "w") as f:
    f.write(LOCK_TEXT)
with open(os.path.join(ETC, "flake.nix"), "w") as f:
    f.write(FLAKE_TEXT)
with open(m.APP_VERSIONS, "w") as f:
    json.dump(current, f)
world = {"published": published, "fetches": 0, "open": set(), "rebuild": [], "works": True,
         "not here": {"rsgames"}, "newest": True}


def fake_fetch(log):
    world["fetches"] += 1
    return json.loads(json.dumps(world["published"]))


def fake_rebuild(log):
    world["rebuild"].append(json.loads(read(m.APP_PINS_FILE))
                            if os.path.exists(m.APP_PINS_FILE) else {})
    ok = world["works"] if not callable(world["works"]) else world["works"]()
    if ok:
        m.REBUILT = True
        # What the new system was built with.
        now = json.loads(json.dumps(current))
        for kind in m.APP_KINDS:
            for key, p in world["rebuild"][-1].get(kind, {}).items():
                now[kind][key] = dict(now[kind][key], rev=p["rev"], pinned=True)
        with open(m.APP_VERSIONS, "w") as f:
            json.dump(now, f)
    return ok


# The list itself, with what "nix flake prefetch" says and gives back.
LIST = {"version": 1, "from": {"rev": "a" * 40, "lastModified": 1}, "inputs": {}}
with open(os.path.join(scratch, "app-pins.json"), "w") as f:
    json.dump(LIST, f)
real_run, WARNING = m.subprocess.run, (
    "warning: unable to download 'https://{}': {}; using cached version\n")
GITHUBS = "api.github.com/repos/sona-linux/Sona/commits/app-pins"
for what, code, words, expected in (
        ("the list is fetched", 0, "", LIST),
        ("Nix's own list of names can't be had, which is not needed", 0,
         WARNING.format("channels.nixos.org/flake-registry.json", "Timeout (28)"), LIST),
        ("GitHub can't be asked, and Nix takes the list from the last time: that is said", 0,
         WARNING.format(GITHUBS, "Timeout (28)"), "Couldn't get the list of new app versions. Is the internet connected?"),
        ("GitHub's limit is reached: the same", 0, WARNING.format(GITHUBS, "HTTP error 403\n\nresponse body:\n\n{}"),
         "Couldn't look for app updates just now. " + m.GITHUB_LIMIT),
        ("a password for GitHub that is not good any more: the same", 0,
         WARNING.format(GITHUBS, "HTTP error 401\n\nresponse body:\n\n{}"),
         "Couldn't get the list of new app versions. Is the internet connected?"),
        ("something that somebody added is gone from GitHub for good: that is an answer", 0,
         WARNING.format("api.github.com/repos/me/mine/commits/HEAD", "HTTP error 404\n\nresponse body:\n\n{}"), LIST),
        ("there is no list from the last time", 1, f"error: unable to download 'https://{GITHUBS}': Timeout (28)",
         "Couldn't get the list of new app versions. Is the internet connected?")):
    m.subprocess.run = lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, code, json.dumps({"storePath": scratch}), words)
    try:
        got = m.fetch_app_pins(lambda line: None)
    except m.DownloadFailed as e:
        got = str(e)
    finally:
        m.subprocess.run = real_run
    check(what, got == expected, got)

m.fetch_app_pins = fake_fetch
m.rebuild = fake_rebuild
m.apps_open = lambda apps, *a, **k: set(apps) & world["open"]
m.apps_here = lambda keys: set(keys) - world["not here"]
real_newest = m.running_newest
m.running_newest = lambda: world["newest"]


def changed(what, *args, **kw):
    """One command of Sona Manager, as its main does it: what it changed
    goes into Recent Changes."""
    m.BEFORE, m.REBUILT = None, False
    m.remember()
    out = what(*args, lambda line: None, **kw)
    m.record(out)
    return out


def run(*flags):
    return changed(m.do_update_apps, scheduled="--scheduled" in flags,
                   waiting="--waiting" in flags)


def read(path):
    with open(path) as f:
        return f.read()


world["open"] = {"sona-studio"}
out = run()
pins = json.loads(read(m.APP_PINS_FILE))
check("sona update apps writes the new versions of the apps that are not open",
      pins["inputs"]["virtual-cables"]["rev"] == "v2"
      and pins["catalog"]["dice-dash-party"]["rev"] == "d2"
      and "sona-studio" not in pins["inputs"])
check("and says so, with the open one, but not what is not installed", "Updated: " in out
      and "Sona Studio is open" in out and "RS Games" not in out)
check("flake.lock and flake.nix, the core, are not touched",
      read(os.path.join(ETC, "flake.lock")) == LOCK_TEXT
      and read(os.path.join(ETC, "flake.nix")) == FLAKE_TEXT)
check("it is in Recent Changes", m.recent_changes()[0]["text"] == out)
check("and it waits for the open app", m.load_app_state().get("waiting") == ["sona-studio"]
      and os.path.exists(m.app_waiting_flag()))
first_change = m.recent_changes()[0]["id"]
out = run("--scheduled", "--waiting")
check("still open, the half-hourly run changes nothing",
      len(world["rebuild"]) == 1 and "Sona Studio is open" in out)
check("and asks GitHub nothing", world["fetches"] == 1)
world["open"] = set()
out = run("--scheduled", "--waiting")
pins = json.loads(read(m.APP_PINS_FILE))
check("once it is closed, it is updated", pins["inputs"]["sona-studio"]["rev"] == "s2"
      and out == "Updated: Sona Studio." and world["fetches"] == 1)
check("and nothing waits any more", not m.load_app_state().get("waiting")
      and not os.path.exists(m.app_waiting_flag()))
out = run("--scheduled", "--waiting")
check("then the half-hourly run has nothing to do", "No app is waiting" in out
      and len(world["rebuild"]) == 2)

# Going back (sona revert, sona undo) puts the list as it was before that
# change, and what was taken back does not come again the next day.
TAKEN = " The version of Sona Studio that you took back does not come again by itself. The next newer one does."
out = changed(m.do_revert, m.recent_changes()[0]["id"])
pins = json.loads(read(m.APP_PINS_FILE))
check("reverting the last app update puts its list back",
      "sona-studio" not in pins["inputs"] and pins["inputs"]["virtual-cables"]["rev"] == "v2")
check("and says that this version does not come again by itself",
      out == "Went back to before: Updated: Sona Studio." + TAKEN)
before = len(world["rebuild"])
out = run("--scheduled")
check("the next day it does not come again", len(world["rebuild"]) == before
      and m.load_app_state().get("back") == {"sona-studio": "s2"} and out == TAKEN.strip())
out = changed(m.do_undo)
pins = json.loads(read(m.APP_PINS_FILE))
check("undoing the going back brings it back, and nothing counts as taken back any more",
      pins["inputs"]["sona-studio"]["rev"] == "s2" and not m.load_app_state().get("back")
      and "took back" not in out)
out = changed(m.do_undo)
check("undone once more, it is taken back again",
      m.load_app_state().get("back") == {"sona-studio": "s2"} and out.endswith(TAKEN))
newer = json.loads(json.dumps(published))
newer["from"] = {"rev": "main2b", "lastModified": 2100}
newer["inputs"]["sona-studio"] = pin("s2b", 2050)
world["published"] = newer
out = run("--scheduled")
check("a newer version of it comes", out == "Updated: Sona Studio."
      and json.loads(read(m.APP_PINS_FILE))["inputs"]["sona-studio"]["rev"] == "s2b")
check("and the one taken back is forgotten", not m.load_app_state().get("back"))


def files(when, apps="[]", **revs):
    """The managed files, with an app list from this time."""
    listed = {"version": 1, "from": {"rev": "x", "lastModified": when},
              "inputs": {name.replace("_", "-"): pin(rev, when) for name, rev in revs.items()}}
    return dict({path: None for path in m.managed_files()},
                **{m.APPS_FILE: apps, m.APP_PINS_FILE: json.dumps(listed)})


past = [{"id": 1, "text": "Updated: Sona Studio.", "before": files(2100, sona_studio="s2")},
        {"id": 2, "text": "Added Audacity.", "before": files(2200, sona_studio="s3")},
        {"id": 3, "text": "Updated: Sona Studio and Virtual Cables.",
         "before": files(2200, '["audacity"]', sona_studio="s3")}]
now = files(2300, '["audacity"]', sona_studio="s4", virtual_cables="v4")
check("an update taken back after others: the version the app has now is the one that stays away",
      m.apps_taken_back(past[0], past, now) == {"sona-studio": "s4"})
check("taking back a program that was added says nothing about the apps updated since",
      m.apps_taken_back(past[1], past, now) == {})
check("the last update taken back: each app it moved",
      m.apps_taken_back(past[2], past, now) == {"sona-studio": "s4", "virtual-cables": "v4"})
changed(m.do_revert, first_change)
check("reverting the first one takes the list away again", not os.path.exists(m.APP_PINS_FILE))
check("and the core stays as it was all along", read(os.path.join(ETC, "flake.lock")) == LOCK_TEXT)

# A build that fails: everything is put back, and the apps are left alone
# for two days. (What stopped it may have been a download.)
world["works"] = False
world["published"] = {"version": 1, "from": {"rev": "main3", "lastModified": 3000},
                      "inputs": {"sona-studio": pin("s4", 2900)}, "catalog": {}}
try:
    run()
    failed_out = ""
except RuntimeError as e:
    failed_out = str(e)
check("a failed build says that nothing was changed, and when it is tried again",
      "nothing was changed" in failed_out and "again in two days" in failed_out)
check("and puts the list back as it was", not os.path.exists(m.APP_PINS_FILE))
before = len(world["rebuild"])
out = run("--scheduled")
check("the next day it is not built again", len(world["rebuild"]) == before
      and "could not be updated on this Sona yet" in out)
state = m.load_app_state()
noted = state["failed"]["sona-studio"]
check("which one failed is noted, with the time", noted["rev"] == "s4"
      and abs(noted["time"] - time.time()) < 300)
state["failed"]["sona-studio"] = dict(noted, time=noted["time"] - 3 * 86400)
m.save_app_state(state)
world["works"] = True
out = run("--scheduled")
check("three days later it is tried again, and goes in", out == "Updated: Sona Studio."
      and len(world["rebuild"]) == before + 1)
check("and is not noted any more", not m.load_app_state().get("failed"))
check("what an older Sona Manager noted, without a time, does not count",
      m.failed_lately({"failed": {"sona-studio": "s4"}}, 1000) == {})
later_state = {"failed": {"sona-studio": {"rev": "s4", "time": 1000}}}
m.note_failed(later_state, {"sona-studio": "s4", "postroom": "p9"}, 90000)
check("passed over once more, it keeps the time it failed; a new one gets its own",
      later_state["failed"] == {"sona-studio": {"rev": "s4", "time": 1000},
                                "postroom": {"rev": "p9", "time": 90000}})
os.remove(m.APP_PINS_FILE)
with open(m.APP_VERSIONS, "w") as f:
    json.dump(current, f)

# Several at once, and one of them does not build: the others go in.
world["published"] = {"version": 1, "from": {"rev": "main4", "lastModified": 4000},
                      "inputs": {"sona-studio": pin("s5", 3900),
                                 "virtual-cables": pin("v5", 3900, repo="virtual-cables")},
                      "catalog": {}}
calls = {"n": 0}


def first_fails():
    calls["n"] += 1
    return calls["n"] > 1


world["works"] = first_fails
tried = []


def fake_nix_build(cmd, log, **kw):
    pins = json.loads(read(m.APP_PINS_FILE))
    tried.append(sorted(pins["inputs"]))
    return 1 if "sona-studio" in pins["inputs"] else 0


real_logged = m.run_logged
m.run_logged = fake_nix_build
out = run()
pins = json.loads(read(m.APP_PINS_FILE))
check("when several do not build together, each is tried alone",
      tried == [["sona-studio"], ["virtual-cables"]])
check("and the ones that build go in", pins["inputs"] == {
    "virtual-cables": world["published"]["inputs"]["virtual-cables"]}
    and "Updated: Virtual Cables." in out and "Sona Studio could not be updated" in out)
world["works"] = True
# The same for an app that has a version of its own already: it keeps that
# one while the others are tried, and after.
os.remove(m.APP_PINS_FILE)
own = json.loads(json.dumps(current))
own["inputs"]["sona-studio"] = {"rev": "s4", "lastModified": 2900, "pinned": True}
with open(m.APP_VERSIONS, "w") as f:
    json.dump(own, f)
with open(m.APP_PINS_FILE, "w") as f:
    json.dump({"version": 1, "from": {"rev": "main3", "lastModified": 3000},
               "inputs": {"sona-studio": pin("s4", 2900)}, "catalog": {}, "programs": {}}, f)
state = m.load_app_state()
state.pop("failed", None)
m.save_app_state(state)
calls["n"], tried = 0, []
world["works"] = first_fails


def one_does_not_build(cmd, log, **kw):
    pins = json.loads(read(m.APP_PINS_FILE))
    tried.append({key: p["rev"] for key, p in sorted(pins["inputs"].items())})
    return 1 if pins["inputs"]["sona-studio"]["rev"] == "s5" else 0


m.run_logged = one_does_not_build
out = run()
check("each is tried beside the versions that the others have now",
      tried == [{"sona-studio": "s5"}, {"sona-studio": "s4", "virtual-cables": "v5"}])
check("and the one that does not build keeps its own version from before",
      json.loads(read(m.APP_PINS_FILE))["inputs"]["sona-studio"]
      == dict(pin("s4", 2900), held=True, **{"from": 3000}) and "Updated: Virtual Cables." in out)
world["works"] = True

# A download that did not get through is no fault of the app's: it is not
# left alone for two days.


def once_more():
    """As before the apps were updated, with a new version of two of them."""
    if os.path.exists(m.APP_PINS_FILE):
        os.remove(m.APP_PINS_FILE)
    with open(m.APP_VERSIONS, "w") as f:
        json.dump(current, f)
    state = m.load_app_state()
    state.pop("failed", None)
    m.save_app_state(state)
    tried.clear()
    calls["n"] = 0
    m.NO_INTERNET = m.MAKER_SILENT = False


def fails(why):
    """A system that can't be built, as rebuild leaves it. WHY: NO_INTERNET
    or MAKER_SILENT."""
    def does(*a, **kw):
        m.NO_INTERNET, m.MAKER_SILENT = why == "NO_INTERNET", why == "MAKER_SILENT"
        return False
    return does


def trouble(*flags):
    try:
        return "did it: " + run(*flags)
    except RuntimeError as e:
        return f"{type(e).__name__}: {e}"


once_more()
world["works"] = fails("NO_INTERNET")
out = trouble("--scheduled")
state = m.load_app_state()
check("the connection is lost: that is said, and no app is tried on its own",
      out == "DownloadFailed: The app updates could not be downloaded, so nothing was changed. "
      "Is the internet connected?" and not tried)
check("the list is as it was, and no app counts as failed", not os.path.exists(m.APP_PINS_FILE)
      and not state.get("failed") and not state.get("waiting"))
world["works"] = True
check("so the next try brings them", run("--scheduled") == "Updated: Sona Studio and Virtual Cables.")
once_more()
state = m.load_app_state()
state.update(waiting=["sona-studio", "virtual-cables"], published=world["published"])
m.save_app_state(state)
world["works"] = fails("NO_INTERNET")
out = trouble("--scheduled", "--waiting")
check("lost in the half-hourly run: the apps go on waiting", out == "did it: The app updates could not be downloaded, "
      "so nothing was changed. Sona tries again within half an hour."
      and sorted(m.load_app_state()["waiting"]) == ["sona-studio", "virtual-cables"])


def lost_then(cmd, log, **kw):
    """Each app on its own: then the connection is lost."""
    m.NO_INTERNET = True
    return False


world["works"], real_nix = False, m.run_nix
m.run_nix, m.NO_INTERNET = lost_then, False
out = trouble("--scheduled", "--waiting")
check("the same when it is lost while each is tried alone", out == "did it: The app updates could not be downloaded, "
      "so nothing was changed. Sona tries again within half an hour."
      and sorted(m.load_app_state()["waiting"]) == ["sona-studio", "virtual-cables"]
      and not m.load_app_state().get("failed"), out)


def told_to_stop(cmd, log, **kw):
    tried.append("stopped")
    raise KeyboardInterrupt


m.run_nix = told_to_stop
for have in (None, json.dumps({"version": 1, "from": {}, "inputs": {}, "mine": True})):
    once_more()
    if have:
        with open(m.APP_PINS_FILE, "w") as f:
            f.write(have)
    try:
        out = trouble("--scheduled")
    except KeyboardInterrupt:
        out = "stopped"
    check("the computer is switched off while each is tried alone: the list is as it was, " + ("no list" if not have else "with it"),
          out == "stopped" and tried == ["stopped"]
          and (read(m.APP_PINS_FILE) == have if have else not os.path.exists(m.APP_PINS_FILE)), out)
once_more()


def switched_off():
    m.INTERRUPTED = True
    return False


world["works"] = switched_off
out = trouble("--scheduled")
check("switched off before that: nothing else is tried, and no app counts as failed",
      out == "RuntimeError: The update of the apps was stopped, so nothing was changed." and not tried
      and not os.path.exists(m.APP_PINS_FILE) and not m.load_app_state().get("failed"), out)
m.INTERRUPTED, m.run_nix = False, real_nix


def makers_file(cmd, log, **kw):
    code = fake_nix_build(cmd, log)
    if code:
        log("       > error: cannot download sona-studio-5.tar.gz from any mirror")
    return code


m.run_logged, was, m.internet = makers_file, m.internet, lambda: True
once_more()
world["works"] = first_fails
out = run("--scheduled")
check("one app's file can't be had from its maker: the others go in, and that one is tried with the next update",
      out == "Updated: Virtual Cables. Sona Studio could not be updated now. Sona tries again with the next update of "
             "the apps." and not m.load_app_state().get("failed"))
once_more()
world["published"]["inputs"].pop("virtual-cables")
world["works"] = fails("MAKER_SILENT")
out = trouble("--scheduled")
check("the same when it is the only one", out == "RuntimeError: The app updates didn't work, so nothing was changed. "
      "Sona Studio could not be updated now. Sona tries again with the next update of the apps. The log says why."
      and not m.load_app_state().get("failed") and not tried)
m.internet = was
world["works"] = True
m.run_logged = real_logged
once_more()
with open(m.APP_PINS_FILE, "w") as f:
    f.write("{}")

# ----- a computer that does not run what its files name -----

os.remove(m.APP_PINS_FILE)
with open(m.APP_VERSIONS, "w") as f:
    json.dump(current, f)
world["published"] = {"version": 1, "from": {"rev": "main4b", "lastModified": 4100},
                      "inputs": {"sona-studio": pin("s5b", 4050)}, "catalog": {}}
before, fetches = len(world["rebuild"]), world["fetches"]


def refused():
    try:
        return "did it: " + run()
    except RuntimeError as e:
        return str(e)


world["newest"] = False
out = run("--scheduled")
check("while an older system version from the boot menu runs, the daily run changes nothing",
      len(world["rebuild"]) == before and world["fetches"] == fetches
      and "isn't running its newest system version" in out and "the apps stay as they are" in out)
check("nor does an update by hand, which says why", refused() == out)
world["newest"] = True
with open(os.path.join(ETC, "flake.lock"), "w") as f:
    f.write(LOCK_TEXT.replace(str(CORE_TIME), str(CORE_TIME + 500)))
out = run("--scheduled")
check("nor when its files name another Sona than it runs: the rebuild would bring that one too",
      len(world["rebuild"]) == before and "is not the one its files name" in out
      and refused() == out)
with open(os.path.join(ETC, "flake.lock"), "w") as f:
    f.write(LOCK_TEXT)
check("when both are as they should be, the apps are updated", run("--scheduled")
      == "Updated: Sona Studio.")
profile = os.path.join(scratch, "profile")
m.SYSTEM_PROFILE = profile
os.symlink("/run/current-system", profile)
check("the newest system version is the one the system profile names", real_newest())
os.remove(profile)
os.symlink(scratch, profile)
check("and another one is not", not real_newest())

# ----- cleaning keeps a way back -----

check("a system version's number is read from its name",
      m.version_number("system-112-link") == 112
      and m.version_number("/nix/var/nix/profiles/system-9-link") == 9)
systems = os.path.join(scratch, "systems")
versions = {}
# Three Sonas, and apps updated on most days: 1 and 2 have the first Sona,
# 3 to 5 the second, 6 to 10 the third.
for number, core_time in enumerate([10, 10, 20, 20, 20, 30, 30, 30, 30, 30], start=1):
    where = os.path.join(systems, str(number))
    os.makedirs(os.path.join(where, "etc", "sona"))
    with open(os.path.join(where, "etc", "sona", "app-versions.json"), "w") as f:
        json.dump({"version": 1, "core": {"lastModified": core_time}}, f)
    versions[number] = where
check("cleaning keeps the last two before this one, and the newest with the Sona from before",
      m.versions_to_remove(versions, 10, versions[10]) == [1, 2, 3, 4, 6, 7])
check("and the one this computer was started with",
      m.versions_to_remove(versions, 10, versions[7]) == [1, 2, 3, 4, 6])
check("a newer one than the running one is never taken away",
      m.versions_to_remove(versions, 6, versions[6]) == [1, 2, 3])
for number in versions:
    os.remove(os.path.join(versions[number], "etc", "sona", "app-versions.json"))
check("where the Sona of a version isn't known, the last two before this one stay",
      m.versions_to_remove(versions, 10, versions[10]) == [1, 2, 3, 4, 5, 6, 7])
check("with few versions, nothing is taken away",
      m.versions_to_remove({1: versions[1], 2: versions[2], 3: versions[3]}, 3, versions[3]) == [])

# ----- the choice -----

state = m.load_app_state()
check("daily app updates are on when nobody chose", m.app_updates_daily({}) is True)
m.do_app_updates_choice(False)
check("turned off, they are off", m.app_updates_daily() is False)
before = len(world["rebuild"])
world["published"] = {"version": 1, "from": {"rev": "main5", "lastModified": 5000},
                      "inputs": {"sona-studio": pin("s6", 4900)}, "catalog": {}}
out = run("--scheduled")
check("off, the daily timer does nothing", len(world["rebuild"]) == before
      and "Daily app updates are off" in out)
out = run()
check("but sona update apps by hand still works", len(world["rebuild"]) == before + 1)
check("and keeps the choice", m.app_updates_daily() is False)
# An update that started while the choice was on, and saves after it was
# turned off, keeps it off.
m.do_app_updates_choice(True)
st = m.load_app_state()
m.do_app_updates_choice(False)
m.save_app_state(st)
check("an update running meanwhile does not undo the person's choice",
      m.app_updates_daily() is False)
m.do_app_updates_choice(True)
check("turned on again, they are on", m.app_updates_daily() is True
      and "every day" in m.app_updates_status())
m.on_arch = lambda: True
check("on Arch, it does not say that Brave comes with them", "every day" in m.app_updates_status()
      and "Everything else, Brave too, comes when you update the whole system" in m.app_updates_status())
m.on_arch = lambda: False


# ----- the notice when apps updated by themselves -----

toasts = []
m.toast = lambda title, text: toasts.append((title, text))
world["open"] = set()
world["works"] = True
world["published"] = {"version": 1, "from": {"rev": "main6", "lastModified": 6000},
                      "inputs": {"sona-studio": pin("s7", 5900)}, "catalog": {}}
earlier = m.load_app_state().get("news")
out = run()
check("an update by hand leaves no news for a notice (the person heard the result)",
      "Updated: Sona Studio" in out and m.load_app_state().get("news") == earlier)
m.app_update_notice()  # what the earlier daily runs updated
toasts.clear()
world["published"] = {"version": 1, "from": {"rev": "main7", "lastModified": 7000},
                      "inputs": {"sona-studio": pin("s8", 6900)}, "catalog": {}}
run("--scheduled")
news = m.load_app_state().get("news") or {}
check("the daily run notes what it updated, by name", news.get("apps") == ["Sona Studio"])
m.app_update_notice()
check("the person's session gives one short notice about it",
      toasts == [("Apps updated", "Sona Studio was updated.")])
m.app_update_notice()
check("only once", len(toasts) == 1)
world["published"] = {"version": 1, "from": {"rev": "main8", "lastModified": 8000},
                      "inputs": {"sona-studio": pin("s9", 7900)}, "catalog": {}}
run("--scheduled")
m.do_app_notices(False)
check("turned off, the choice is said in sona app-updates",
      not m.app_notices_on() and "without a notice" in m.app_updates_status())
m.app_update_notice()
check("turned off, no notice", len(toasts) == 1)
m.do_app_notices(True)
m.app_update_notice()
check("and what was not told while off is not told later either", len(toasts) == 1
      and m.app_notices_on())
state = {"news": {"number": 4, "time": 1000, "apps": ["Postroom", "Sona Studio"]}}
check("two apps are named together",
      m.app_news_text(state, 3, now=2000) == "Postroom and Sona Studio were updated.")
check("news older than a day is not told", m.app_news_text(state, 3, now=1000 + 25 * 3600)
      is None)
check("news already told is not told again", m.app_news_text(state, 4, now=2000) is None)
check("odd news is ignored", m.app_news_text({"news": {"time": "x"}}, 0) is None
      and m.app_news_text({"news": {"number": 2, "time": 1000, "apps": [3]}}, 0, now=2000)
      is None)


# ----- the programs from Flathub -----

HOME = os.environ["HOME"]
standins = os.path.join(scratch, "standins")
os.makedirs(standins)
with open(os.path.join(standins, "flatpak"), "w") as f:
    f.write("#!" + sys.executable + """
# STAND-IN, with the words of flatpak 1.18.6. ~/flathub.json: what is here,
# what Flathub has, what can't be updated, what there is no answer about, and
# whether the list can be read. Like flatpak, it speaks the person's language.
import json, os, sys
path = os.path.join(os.environ["HOME"], "flathub.json")
with open(path) as f:
    now = json.load(f)
if os.environ.get("LC_ALL") != "C.UTF-8":
    sys.exit("Fehler: Das ist auf Deutsch.")
if sys.argv[1:] == ["list", "--user", "--app", "--columns=application,active,name,origin"]:
    if now["unreadable"]:
        sys.exit("error: While opening repository: opendir(objects): Permission denied")
    for app, (version, name) in now["here"].items():
        print(app, version, name, now["origin"].get(app, "flathub"), sep="\\t")
elif sys.argv[1:] == ["update", "--user", "-y", "--noninteractive"]:
    broken, now["language"], before = 0, os.environ["LANGUAGE"], dict(now["here"])
    for app, (version, name) in list(now["there"].items()):
        old = now["instead"].get(app, app)
        if app in now["silent"]:
            print(f"F: Warning: Treating remote fetch error as non-fatal since app/{app}/x86_64/stable "
                  f"is already installed: No such ref 'app/{app}/x86_64/stable' in remote flathub")
        elif now["here"].get(old, [""])[0] != version:
            print("Info: org.gnome.Platform is end-of-life, with reason: no longer supported.")
            print(f"Updating app/{old}/x86_64/stable")
            if app in now["broken"]:
                print(f"Error: Failed to update {app}: While pulling app/{app}/x86_64/stable from "
                      "remote flathub: Can't create deploy directory", file=sys.stderr)
                broken = 1
            else:
                now["here"].pop(old, None)
                now["here"][app] = [version, name]
    with open(path, "w") as f:
        json.dump(now, f)
    if now["here"] == before and not broken:
        print("\\nNothing to update.")
    sys.exit(broken)
else:
    sys.exit(f"stand-in flatpak: {sys.argv[1:]}")
""")
os.chmod(os.path.join(standins, "flatpak"), 0o755)
with open(os.path.join(standins, "systemd-run"), "w") as f:
    f.write(f"""#!{sys.executable}
# STAND-IN: notes which service was started.
import sys
open({os.path.join(scratch, "service")!r}, "a").write(" ".join(sys.argv[1:]) + "\\n")
""")
os.chmod(os.path.join(standins, "systemd-run"), 0o755)
path_before = os.environ["PATH"]
MINES, ZOOM, OLD = "org.gnome.Mines", "us.zoom.Zoom", "org.example.Before"


def flathub(here, there, broken=(), silent=(), instead=None, origin=None, unreadable=False):
    """What this person has, and what Flathub has now."""
    with open(os.path.join(HOME, "flathub.json"), "w") as f:
        json.dump({"here": here, "there": there, "broken": list(broken), "silent": list(silent),
                   "instead": instead or {}, "origin": origin or {}, "unreadable": unreadable}, f)


def flathub_update(**kw):
    """sona update flathub: what it says, and the lines it logs."""
    lines = []
    try:
        return m.do_update_flathub(lines.append, **kw), lines
    except RuntimeError as e:
        return f"Error: {e}", lines


# What is there for everybody: not this computer's own.
for_everybody, real_isdir = [], os.path.isdir
os.path.isdir = lambda path: (bool(for_everybody) if path == "/var/lib/flatpak/app"
                              else real_isdir(path))
check("without Flatpak, sona update flathub says how to switch it on",
      flathub_update()[0] == "Error: Switch on Flatpak in Services first.")
check("and an update passes Flathub over", m.update_flathub(lambda line: None) == "")
os.environ["PATH"] = standins + os.pathsep + path_before
flathub({}, {})
check("nothing from Flathub, nothing to do", flathub_update() == (m.FLATHUB_UP_TO_DATE, []))
flathub({MINES: ["m1", "Mines"], ZOOM: ["z1", "Zoom"]}, {MINES: ["m2", "Mines"], ZOOM: ["z1", "Zoom"]})
said, lines = flathub_update()
check("a program from Flathub with a new version is updated, and named",
      said == "Updated from Flathub: Mines." and "Progress: Updating Mines." in lines)
check("and only that one", not [line for line in lines if "Zoom" in line])
check("then there is nothing left to do", flathub_update()[0] == m.FLATHUB_UP_TO_DATE)
check("the person asked, so no notice is kept", not os.path.exists(m.FLATHUB_NEWS))
flathub({MINES: ["m1", "Mines"], ZOOM: ["z1", "Zoom"]}, {MINES: ["m2", "Mines"], ZOOM: ["z2", "Zoom"]},
        broken=[ZOOM])
check("one that can't be updated is named, with Flatpak's reason, and the rest is updated",
      flathub_update()[0] == "Updated from Flathub: Mines. Zoom could not be updated: Can't create "
                             "deploy directory.")
both_old = {MINES: ["m1", "Mines"], ZOOM: ["z1", "Zoom"]}
both_new = {MINES: ["m2", "Mines"], ZOOM: ["z2", "Zoom"]}
flathub(both_old, both_new, silent=[MINES, ZOOM])
check("when Flathub doesn't answer, that is said, not that all is up to date",
      flathub_update()[0] == "Flathub didn't answer, so the programs from there are as they were.")
flathub(both_old, both_new, silent=[ZOOM], origin={ZOOM: "zoom-origin"})
check("one from elsewhere that has no answer is named, and Flathub's are updated",
      flathub_update()[0]
      == "Updated from Flathub: Mines. There was no answer about new versions of Zoom.")
check("and Flathub is not blamed for it", flathub_update()[0]
      == "There was no answer about new versions of Zoom.")
with open(os.path.join(os.path.dirname(m.FLATHUB_NEWS), "flathub.lock"), "a") as f:
    import fcntl
    fcntl.flock(f, fcntl.LOCK_EX)
    check("they are not downloaded twice at once", flathub_update()
          == ("The programs from Flathub are being updated already.", []))
flathub(both_old, both_new, unreadable=True)
check("a list that Flatpak can't read is not taken for an empty one", flathub_update()[0]
      == "Error: Flatpak can't list them: error: While opening repository: opendir(objects): "
         "Permission denied")
languages = {name: os.environ.pop(name, None)
             for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")}
os.environ["LANG"] = "de_DE.UTF-8"
flathub(both_old, both_new)
said = flathub_update()[0]
with open(os.path.join(HOME, "flathub.json")) as f:
    check("Flatpak's words are understood in every language, and it still knows the person's",
          said == "Updated from Flathub: Mines and Zoom."
          and json.load(f)["language"] == "de_DE.UTF-8")
os.environ.pop("LANG")
os.environ.update({name: value for name, value in languages.items() if value is not None})
flathub({OLD: ["o1", "Before"]}, {"org.example.After": ["a1", "After"]},
        instead={"org.example.After": OLD})
check("a program that goes by another ID now is updated, too",
      flathub_update()[0] == "Updated from Flathub: After.")


def too_long(cmd, log, **kw):
    raise RuntimeError("That took more than 1 hour and was stopped. Is the internet connected?")


flathub({MINES: ["m1", "Mines"]}, {MINES: ["m2", "Mines"]})
m.run_logged = too_long
check("a download that never ends is stopped, and that is said", flathub_update()[0]
      == "The programs from Flathub could not be updated: it took more than an hour, so it was stopped.")
m.run_logged = real_logged

# The notice.
flathub_update(note=True)
toasts.clear()
m.app_update_notice()
check("what was updated by itself is told in the person's session",
      toasts == [("Apps updated", "Mines was updated.")])
m.app_update_notice()
check("once", len(toasts) == 1 and not os.path.exists(m.FLATHUB_NEWS))
flathub({MINES: ["m1", "Mines"]}, {MINES: ["m2", "Mines"]})
flathub_update(note=True)
world["published"] = {"version": 1, "from": {"rev": "main9", "lastModified": 9000},
                      "inputs": {"sona-studio": pin("s10", 8900)}, "catalog": {}}
run("--scheduled")
toasts.clear()
m.app_update_notice()
check("together with Sona's own apps", toasts == [("Apps updated", "Sona Studio and Mines were updated.")])
flathub({MINES: ["m1", "Mines"]}, {MINES: ["m2", "Mines"]})
flathub_update(note=True)
m.do_app_notices(False)
toasts.clear()
m.app_update_notice()
m.do_app_notices(True)
m.app_update_notice()
check("not when the person wants no notices, and not later either", toasts == [])
with open(m.FLATHUB_NEWS, "w") as f:
    json.dump({"time": 1000, "programs": ["Mines"]}, f)
m.app_update_notice()
check("nor a day later", toasts == [])


# Root, for everybody: Ann and Ben have programs from Flathub, Cas has none,
# and Dee was added but is not on the computer yet.
class Person:
    def __init__(self, name, uid, programs):
        self.pw_name, self.pw_uid, self.pw_gid = name, uid, 100
        self.pw_dir = os.path.join(scratch, "home", name)
        os.makedirs(os.path.join(self.pw_dir, ".local/share/flatpak/app") if programs else self.pw_dir)


class Accounts:
    everybody = {p.pw_name: p for p in (Person("ann", 1001, True), Person("ben", 1002, True),
                                        Person("cas", 1003, False))}
    getpwnam = staticmethod(lambda name: Accounts.everybody[name])


answers = {"ann": ["Progress: Updating Mines.", "Updating app/org.gnome.Mines/x86_64/stable",
                   "Updated from Flathub: Mines."],
           "ben": ["Progress: Updating Zoom.", "Updated from Flathub: Zoom."]}
started = []


def fake_logged(cmd, log, **how):
    started.append((cmd[1:], how))
    said = answers[how["env"]["USER"]]
    if isinstance(said, Exception):
        raise said
    for line in said:
        log(line)
    return True


kept = {name: getattr(m, name) for name in ("pwd", "people", "drive_owner", "run_logged",
                                            "paid_connection", "as_root", "do_update_apps",
                                            "update_flathub", "do_update_flathub")}
groups = os.getgrouplist
os.getgrouplist = lambda name, gid: [gid, 5000]
os.environ["ROOTS_OWN"], os.environ["LANG"] = "secret", "de_DE.UTF-8"
m.pwd = Accounts
m.people = lambda: [(name, name, False, False) for name in ("ann", "ben", "cas", "dee")]
m.run_logged = fake_logged
m.paid_connection = lambda: False
m.drive_owner = lambda: (1001, 100)


def service_started():
    """The service for the other people's programs, if one was started."""
    path = os.path.join(scratch, "service")
    if not os.path.exists(path):
        return ""
    with open(path) as f:
        said = f.read()
    os.remove(path)
    return said


lines = []
said = m.update_flathub(lines.append)
check("the one who asked hears what happens to their own programs, and only that",
      said == "Updated from Flathub: Mines." and lines == ["Progress: Updating Mines."])
check("and does not wait for the other people's: a service brings them",
      [(cmd, how["user"]) for cmd, how in started] == [(["update", "flathub"], 1001)]
      and service_started().endswith(" update flathub --scheduled\n"))
started.clear()
m.update_flathub(lambda line: None, scheduled=True)
check("which is one for everybody who has some",
      [how["user"] for _, how in started] == [1001, 1002] and service_started() == "")
check("each as that person, with their groups and home, and nothing of root's",
      all(how["group"] == 100 and how["extra_groups"] == [100, 5000] and how["cwd"] == "/"
          and how["env"]["HOME"] == Accounts.getpwnam(how["env"]["USER"]).pw_dir
          and "ROOTS_OWN" not in how["env"] and how["start_new_session"]
          and how["env"]["LANG"] == "de_DE.UTF-8"
          and how["stdin"] == subprocess.DEVNULL for _, how in started))
started.clear()
m.drive_owner = lambda: (0, 0)
check("by itself, everybody gets a notice, and nothing is said",
      m.update_flathub(lambda line: None, scheduled=True) == ""
      and [cmd[-1] for cmd, _ in started] == ["--note", "--note"])
worked = dict(answers)
answers.update(ann=["Zoom could not be updated: no room."], ben=["Error: Flatpak can't list them."])
lines.clear()
check("how it went is in the journal then, for whoever helps",
      m.update_flathub(lines.append, scheduled=True) == ""
      and lines == ["For ann: Zoom could not be updated: no room.", "For ben: The programs from "
                    "Flathub could not be updated: Flatpak can't list them."])
lines.clear()
m.drive_owner = lambda: (1001, 100)
check("but the one who asked does not hear of the others",
      m.update_flathub(lines.append) == "Zoom could not be updated: no room." and lines == [])
service_started()


def no_system(log, whose="--user", note=False):
    raise RuntimeError("Flatpak can't list them: no such file.")


for_everybody.append("a program")
m.do_update_flathub = no_system
answers.update(worked, ann=OSError("no such account"))
started.clear()
lines.clear()
m.drive_owner = lambda: (0, 0)
check("trouble with one person's, or with everybody's, does not stop the others",
      m.update_flathub(lines.append, scheduled=True)
      == "The programs from Flathub that everybody has could not be updated: Flatpak can't list "
         "them: no such file."
      and [how["user"] for _, how in started] == [1001, 1002]
      and lines == ["For ann: The programs from Flathub could not be updated: no such account.",
                    "For ben: Updated from Flathub: Zoom."])
for_everybody.clear()
m.do_update_flathub = kept["do_update_flathub"]
answers.update(worked)
started.clear()
m.drive_owner = lambda: (0, 0)
m.paid_connection = lambda: True
m.update_flathub(lambda line: None, scheduled=True)
check("not by itself over a connection that is paid for by the amount", not started)
m.drive_owner = lambda: (1002, 100)
m.update_flathub(lambda line: None)
check("but when somebody asks", len(started) == 1)
m.drive_owner = lambda: (1003, 100)
check("somebody without any hears nothing of them, and the others still get theirs",
      m.update_flathub(lambda line: None) == "" and len(started) == 1 and service_started())
os.getgrouplist = groups
del os.environ["LANG"]
if languages["LANG"] is not None:
    os.environ["LANG"] = languages["LANG"]
m.pwd, m.run_logged = kept["pwd"], kept["run_logged"]

# Said with the result of the update that it comes after.
m.update_flathub = lambda log, scheduled=False: "Updated from Flathub: Mines."
check("after an update, both are said", m.with_flathub("Updated: Sona Studio.", None)
      == "Updated: Sona Studio. Updated from Flathub: Mines.")
check("nothing is called up to date right before that",
      m.with_flathub(m.APPS_UP_TO_DATE, None)
      == "Updated from Flathub: Mines. Your other apps are up to date."
      and m.with_flathub(m.NOTHING_NEW + " No restart is needed.", None)
      == "Updated from Flathub: Mines. Everything else was already up to date. No restart is needed.")
m.update_flathub = lambda log, scheduled=False: ""
check("and nothing is said when there was nothing to do",
      m.with_flathub(m.APPS_UP_TO_DATE, None) == m.APPS_UP_TO_DATE)


def broken_flathub(log, scheduled=False):
    raise OSError("no such thing")


m.update_flathub = broken_flathub
check("trouble there does not make the update itself fail", m.with_flathub("Updated: X.", None)
      == "Updated: X. The programs from Flathub could not be updated: no such thing.")

# The order: the change is made, on record, and the next one may come.
printed = []
m.print_safely = printed.append
m.LOCK = os.open(os.path.join(scratch, "lock"), os.O_RDWR | os.O_CREAT)
m.BEFORE, m.REBUILT = {}, True


def rest(text):
    check("Recent Changes has the update before the programs from Flathub come",
          m.recent_changes()[0]["text"] == "Updated: Y." and not printed)
    check("and no other change has to wait for them", m.LOCK is None)
    raise KeyboardInterrupt


try:
    m.result_out("Updated: Y.", rest)
except KeyboardInterrupt:
    pass
check("stopped then, the update is still said", printed == ["Updated: Y."])

# Which updates bring them along.
asked = []
m.as_root = lambda argv: None
m.do_update_apps = lambda log, scheduled=False, waiting=False: "Apps."
m.update_flathub = lambda log, scheduled=False: asked.append(scheduled) or ""
real_backend = m.backend


class Backend(m.NixOSBackend):    # not this computer's: the sealed build has none
    update = staticmethod(lambda log: "Everything.")
    add = staticmethod(lambda args, log: "Added.")


m.backend = Backend()


def brings(*argv):
    asked.clear()
    m.cli(list(argv))
    return asked[:]


check("Update apps now brings them, and so does the daily update, which nobody asked for",
      brings("update", "apps") == [False] and brings("update", "apps", "--scheduled") == [True])
check("not the one that waits for an app to be closed",
      brings("update", "apps", "--scheduled", "--waiting") == [])
check("an update of everything brings them, another change does not",
      brings("update") == [False] and brings("add", "x") == [])
check("the nightly one too, which nobody asked for", brings("update", "--scheduled") == [True])
m.do_app_updates_choice(False)
check("with daily updates turned off, they come only when somebody asks",
      brings("update", "apps", "--scheduled") == [] and brings("update", "apps") == [False])
m.do_app_updates_choice(True)


def does_not_build(log, scheduled=False, waiting=False):
    raise RuntimeError("It did not build.")


m.do_update_apps, m.LOCK = does_not_build, os.open(os.path.join(scratch, "lock"), os.O_RDWR)
m.update_flathub = lambda log, scheduled=False: ("Updated from Flathub: Mines."
                                                 if m.LOCK is None else "too early")
printed.clear()
with contextlib.redirect_stdout(io.StringIO()) as out:
    code = m.cli(["update", "apps", "--scheduled"])
check("a daily update that fails does not hold them back, and is still said",
      (code, printed, out.getvalue())
      == (1, ["Updated from Flathub: Mines."], "Error: It did not build.\n"))
printed.clear()
with contextlib.redirect_stdout(io.StringIO()) as out:
    code = m.cli(["update", "apps"])
check("a person who asked hears at once that it failed",
      (code, printed, out.getvalue()) == (1, [], "Error: It did not build.\n"))

# On Arch, changes take another road (change_cli). A real Arch passed them over at first.
arch = load("sona_arch_flathub", os.path.join(TOP, "sona-tools", "sona_arch.py"))
arch.LOCK_FILE = os.path.join(scratch, "arch-lock")
real_geteuid, os.geteuid = os.geteuid, lambda: 0
m.backend = arch.ArchBackend()
m.backend.change = lambda action, args, log: "Done."
m.do_update_apps, m.LOCK = kept["do_update_apps"], None
m.backend.update_apps = lambda log, in_use: {"update": [], "open": [], "failed": []}
m.update_flathub = lambda log, scheduled=False: asked.append(scheduled) or "Updated from Flathub: Mines."
m.do_update_flathub = lambda log, whose="--user", note=False: asked.append(note) or "Mine."
with contextlib.redirect_stdout(io.StringIO()):
    check("the service for the other people's is an update that nobody asked for",
          brings("update", "flathub", "--scheduled") == [True])
printed.clear()
check("Arch: an update of everything brings them, another change does not",
      brings("update", "--confirmed") == [False] and brings("upgrade", "--confirmed") == [False]
      and brings("hold", "--confirmed", "x") == []
      and printed == ["Done. Updated from Flathub: Mines."] * 2 + ["Done."])
check("Arch: the nightly one too", brings("update", "--confirmed", "--scheduled") == [True])
check("Arch: so does the daily update", brings("update", "apps", "--scheduled") == [True])
os.geteuid = lambda: 1000
with contextlib.redirect_stdout(io.StringIO()):
    own = brings("update", "flathub"), brings("update", "flathub", "--note")
check("Arch: a person updates their own, and root starts it for them the same way",
      own == ([False], [True]))
os.geteuid = real_geteuid
m.backend, m.print_safely = real_backend, print
for name, what in kept.items():
    setattr(m, name, what)
os.environ["PATH"] = path_before


# ----- Arch -----

arch = load("sona_arch_test", os.path.join(TOP, "sona-tools", "sona_arch.py"))
b = arch.ArchBackend()
installed = ["linda", "sona-jukebox", "sona-media-center", "postroom", "glibc", "talking-maps",
             "virtual-cables"]
upgradable = ["sona-jukebox 1-1 -> 2-1", "sona-media-center 1-1 -> 2-1", "postroom 1-1 -> 2-1",
              "glibc 1-1 -> 2-1", "talking-maps 1-1 -> 2-1", "virtual-cables 1-1 -> 2-1"]
needs = {"sona-jukebox": ["sona-jukebox"], "postroom": ["postroom", "glibc"],
         "sona-media-center": ["sona-media-center", "mpv"], "talking-maps": ["talking-maps"]}
ran = {"sync": 0, "change": [], "flags": set(), "fetched": []}
no_answer, ahead, gone, cannot = [], [False], set(), set()


def fake_query(cmd, empty_code=None, timeout=120):
    if cmd[:2] == ["pacman", "-Qq"]:
        return installed
    if "--config" in cmd:  # a copy of pacman.conf without the sources that have no list
        ran["flags"].add((cmd[1], cmd[cmd.index("--config") + 1]))
    if cmd[:2] == ["pacman", "-Qu"]:
        return upgradable
    if cmd[:2] == ["pacman", "-Qlq"]:
        return ["/usr/bin/" + cmd[2]]
    if cmd[:2] == ["pacman", "-S"] and "--print" in cmd:
        if cmd[-1] not in needs:
            raise RuntimeError("error: target not found: python-brand-new")
        return needs[cmd[-1]]
    raise AssertionError(cmd)


b.query = fake_query


def fake_change(action, args, log, without=()):
    ran["change"].append((action, list(args), list(without)))
    b.stuck = [name for name in args if name in cannot]
    if b.stuck == args:
        raise RuntimeError("Pacman failed.")
    return "Updated."


b.sync_sona_repo = lambda log: ran.__setitem__("sync", ran["sync"] + 1)
b.fetch_missing_lists = lambda log: None
b.without_list = lambda: no_answer
b.lists_ahead = lambda: ahead[0]
b.fetch_app = lambda name, flags: ran["fetched"].append(name) or name not in gone
b.conf_without = lambda sources, folder: "without " + " ".join(sources)
b.holds = lambda: set()
b.change = fake_change
arch.HOOK_SCRATCH = scratch
arch.PENDING = arch.Path(scratch, "no-pending")
seen = {}
plan = b.update_apps(lambda line: None,
                     lambda files: seen.update(files) or {"sona-jukebox"})
check("Arch: only Sona's own list is refreshed", ran["sync"] == 1)
check("Arch: only installed app packages with a new version are looked at",
      sorted(seen) == ["postroom", "sona-jukebox", "sona-media-center", "talking-maps", "virtual-cables"])
check("Arch: an open app waits", plan["open"] == ["sona-jukebox"])
check("Arch: an app whose update would change a core package (glibc) waits, and so does one "
      "that needs something Arch's list doesn't have yet", plan["failed"] == ["postroom", "virtual-cables"])
check("Arch: the rest is updated together, a new package it needs (mpv) is fine",
      ran["change"] == [("update-apps", ["sona-media-center", "talking-maps"], [])]
      and plan["update"] == ["sona-media-center", "talking-maps"] == ran["fetched"]
      and not plan["later"] and not ran["flags"])
ahead[0] = True
plan = b.update_apps(lambda line: None, lambda files: {"sona-jukebox"})
check("Arch: but not while Arch's lists are newer than the system",
      plan["failed"] == ["postroom", "sona-media-center", "virtual-cables"] and plan["update"] == ["talking-maps"])
ahead[0] = False
gone.add("sona-media-center")
ran["change"] = []
plan = b.update_apps(lambda line: None, lambda files: set())
check("Arch: one whose files can't be had is left for later, and stops no other",
      plan["later"] == ["sona-media-center"] and ran["change"] == [("update-apps", ["sona-jukebox", "talking-maps"], [])]
      and plan["update"] == ["sona-jukebox", "talking-maps"])
cannot.add("sona-jukebox")
plan = b.update_apps(lambda line: None, lambda files: set())
check("Arch: so is one that can't be installed", plan["update"] == ["talking-maps"]
      and plan["later"] == ["sona-media-center", "sona-jukebox"])
m.backend, was = b, m.backend
check("Arch: and that is said", "Sona Jukebox" in m.app_result(plan, plan["update"]) and
      "could not be updated now. Sona tries again" in m.app_result(plan, plan["update"]))
m.backend = was
# A source that never gave its list: pacman works out no change while it is asked for that one.
no_answer.append("jenux")
gone.clear(), cannot.clear()
ran["change"] = []
plan = b.update_apps(lambda line: None, lambda files: {"sona-media-center"})
check("Arch: a source that has no list is left out, and holds back no app",
      ran["flags"] == {("-Qu", "without jenux"), ("-S", "without jenux")}
      and ran["change"] == [("update-apps", ["sona-jukebox", "talking-maps"], ["jenux"])])


def half_hourly(bad=()):
    """The half-hourly run, while Sona Media Center and Sona Jukebox wait, and only the first is
    still open: what it tried, what waits after it, and what it said."""
    m.save_app_state({"waiting": ["sona-jukebox", "sona-media-center"]})
    ran["change"] = []
    cannot.clear(), cannot.update(bad)
    was = m.on_arch, m.backend, m.apps_open
    m.on_arch, m.backend = (lambda: True), b
    m.apps_open = lambda files, match: {"sona-media-center"}.intersection(files)
    try:
        said = m.do_update_apps(lambda line: None, scheduled=True, waiting=True)
    finally:
        m.on_arch, m.backend, m.apps_open = was
    return [names for _, names, _ in ran["change"]], m.load_app_state()["waiting"], said


check("Arch: every half hour, only the apps that were open are looked at",
      half_hourly()[:2] == ([["sona-jukebox"]], ["sona-media-center"]))
tried, waits, said = half_hourly(["sona-jukebox"])
check("Arch: one that can't be installed is not tried again every half hour, with a restore point each time",
      tried == [["sona-jukebox"]] and waits == ["sona-media-center"] and said.endswith("again tomorrow."))
cannot.clear()


def on_arch_daily(there):
    """The daily run on Arch when Sona's list of apps can't be had. THERE: whether the internet is."""
    def no_list(log):
        raise RuntimeError("Couldn't get the list of Sona's apps.")
    was = m.on_arch, m.backend, m.internet, b.sync_sona_repo
    m.on_arch, m.backend, m.internet, b.sync_sona_repo = (lambda: True), b, (lambda: there), no_list
    try:
        return trouble("--scheduled")
    finally:
        m.on_arch, m.backend, m.internet, b.sync_sona_repo = was


check("Arch: a daily run that fails is tried again tomorrow, and without the internet sooner (update_by_timer)",
      on_arch_daily(True) == "did it: Couldn't get the list of Sona's apps. The apps are tried again tomorrow."
      and on_arch_daily(False) == "RuntimeError: Couldn't get the list of Sona's apps.")
try:
    b.validate("update-apps", ["glibc"])
    refused = False
except RuntimeError:
    refused = True
check("Arch: only app packages can be updated this way", refused)
check("Arch: Sona Virtual Machines updates with the apps", "sona-virtual-machines" in arch.APP_PACKAGES)
# The team's programs, from Sona's list of them (sona-manager's package
# brings it as team.json).
arch.DATA = arch.Path(scratch, "arch-data")
arch.DATA.mkdir()
shutil.copy(os.path.join(TOP, "team-software", "catalog.json"), arch.DATA / "team.json")
check("Arch: so does each of the team's programs, without being typed in there",
      {"gypsy-princess-rescue", "sona-telegram", "berry-burst-radio"} <= arch.app_packages()
      and b.validate("update-apps", ["gypsy-princess-rescue", "brailleblaster"]) is None)
m.apps_here = lambda keys: real_here(keys, bins=(bins,))
was = m.removable_programs
m.removable_programs = lambda: [{"id": "sona-telegram", "name": "Sona Telegram", "installed": True}]
check("Arch: a library's package goes by the name of its app",
      m.app_names(["telegram-tdlib", "sona-telegram"]) == ["Sona Telegram"])
m.removable_programs = was

# Every app input of flake.nix (sonaApps, but the Retro TTS Pack, which
# moves with the core) is one Sona Manager can name and wait for while it
# is open (APPS). So is every program with a recipe in Sona that is not
# part of the core (program-versions.nix), or it is in the team's catalog.
with open(os.path.join(TOP, "flake.nix")) as f:
    flake_text = f.read()
start = flake_text.index("sonaApps = lib.getAttrs [")
app_inputs = set(flake_text[start:flake_text.index("]", start)].split("[", 1)[1].replace('"', "").split())
check(f"every app input is in Sona Manager's app updates ({sorted(app_inputs - set(m.APPS))})",
      app_inputs - {"retro-tts-pack"} <= set(m.APPS) and "sona-virtual-machines" in app_inputs)


# ----- tools/app-pins.py -----

tool = os.path.join(TOP, "tools", "app-pins.py")
pins_tool = load("app_pins_test", tool)
listed = pins_tool.programs(TOP)
with open(os.path.join(TOP, "program-versions.json")) as f:
    recipes = json.load(f)
with open(os.path.join(TOP, "program-versions.nix")) as f:
    alone = set(re.findall(r"= lib\.importJSON \./([a-z-]+)\.json;", f.read()))
with open(os.path.join(TOP, "team-software", "catalog.json")) as f:
    team = json.load(f)
core = {n for n, e in recipes.items() if e.get("part") == "core"}
check("app-pins.py: every program with a recipe in Sona is on the list, but none of the core's",
      set(listed) == (set(recipes) - core) | alone and "fenrir" in core and "claude-code" in alone)
known = set(m.APPS) | set(m.APP_LIBRARIES) | set(team)
check(f"and Sona Manager knows each of them ({sorted(set(listed) - known)})", set(listed) <= known)
check("and the apps that each library is for", {app for library, apps in m.APP_LIBRARIES.items()
                                                 for app in apps if library in listed} <= set(m.APPS))
check("the list says only a program's version and fingerprints, not where it comes from",
      not {"repo", "from", "tag", "why", "folder", "file"} & {k for p in listed.values() for k in p["set"]}
      and all(p["rev"] and p["set"]["version"] for p in listed.values()))
repo = os.path.join(scratch, "repo")
os.makedirs(os.path.join(repo, "team-software"))
lock = {"version": 7, "root": "root", "nodes": {
    "root": {"inputs": {"sona-studio": "sona-studio", "nixpkgs": "nixpkgs", "local": "local"}},
    "sona-studio": {"locked": {"type": "github", "owner": "chasecichorz", "repo": "sona-studio",
                               "rev": "abc", "narHash": "sha256-x", "lastModified": 5}},
    "nixpkgs": {"locked": {"type": "github", "owner": "NixOS", "repo": "nixpkgs", "rev": "n",
                           "narHash": "sha256-n", "lastModified": 6}},
    "local": {"locked": {"type": "path", "path": "/x"}}}}
with open(os.path.join(repo, "flake.lock"), "w") as f:
    json.dump(lock, f)
with open(os.path.join(repo, "team-software", "catalog.json"), "w") as f:
    json.dump({"pinned": {"repo": "a/b", "rev": "r", "hash": "sha256-h", "version": "1"},
               "own-recipe": {"version": "2"}}, f)
with open(os.path.join(repo, "program-versions.json"), "w") as f:
    json.dump({"speech": {"from": "commits", "part": "core", "version": "1", "rev": "s"},
               "game": {"from": "releases", "repo": "a/g", "version": "3", "hash": "sha256-g"}}, f)
env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="T",
           GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="T",
           GIT_COMMITTER_EMAIL="t@example.invalid", GIT_COMMITTER_DATE="2026-12-20T10:00:00Z")
for cmd in (["git", "init", "-q", repo], ["git", "-C", repo, "add", "-A"],
            ["git", "-C", repo, "commit", "-qm", "one"]):
    subprocess.run(cmd, env=env, check=True)
with open(os.path.join(scratch, "names.json"), "w") as f:
    json.dump(["sona-studio", "local"], f)
made = json.loads(subprocess.run([sys.executable, tool, "make", repo,
                                  os.path.join(scratch, "names.json")],
                                 capture_output=True, text=True, check=True).stdout)
check("app-pins.py: the GitHub app inputs, not the core's (nixpkgs) and not local ones",
      list(made["inputs"]) == ["sona-studio"] and made["inputs"]["sona-studio"]["rev"] == "abc")
check("app-pins.py: the pinned catalog entries only", list(made["catalog"]) == ["pinned"])
check("app-pins.py: the programs with a recipe, without the core's",
      made["programs"] == {"game": {"rev": "3", "set": {"version": "3", "hash": "sha256-g"}}})
check("app-pins.py: from the commit, with its time",
      made["from"]["lastModified"] == 1797760800 and len(made["from"]["rev"]) == 40)
with open(os.path.join(scratch, "a.json"), "w") as f:
    json.dump(made, f)
moved = json.loads(json.dumps(made))
moved["from"]["rev"] = "other"
with open(os.path.join(scratch, "b.json"), "w") as f:
    json.dump(moved, f)
same = subprocess.run([sys.executable, tool, "same", os.path.join(scratch, "a.json"),
                       os.path.join(scratch, "b.json")]).returncode
moved["inputs"]["sona-studio"]["rev"] = "def"
with open(os.path.join(scratch, "b.json"), "w") as f:
    json.dump(moved, f)
differs = subprocess.run([sys.executable, tool, "same", os.path.join(scratch, "a.json"),
                          os.path.join(scratch, "b.json")]).returncode
check("app-pins.py: the same versions from a later commit are nothing new, others are",
      same == 0 and differs == 1)
moved = json.loads(json.dumps(made))
moved["programs"]["game"] = {"rev": "4", "set": {"version": "4", "hash": "sha256-g4"}}
with open(os.path.join(scratch, "b.json"), "w") as f:
    json.dump(moved, f)
differs = subprocess.run([sys.executable, tool, "same", os.path.join(scratch, "a.json"),
                          os.path.join(scratch, "b.json")]).returncode
check("app-pins.py: a newer program is something new", differs == 1)



def pins_py(*args):
    return subprocess.run([sys.executable, tool, *map(str, args)], capture_output=True, text=True,
                          check=True).stdout


# A new version that doesn't work with the weekly Sona: the app stays on
# the list in the version it had there, with the time it had it.
old = os.path.join(scratch, "a.json")
new = os.path.join(scratch, "b.json")
moved["inputs"]["sona-studio"]["rev"] = "def"
moved["from"] = {"rev": "other", "lastModified": 1797900000}
with open(new, "w") as f:
    json.dump(moved, f)
check("app-pins.py: which apps have another version",
      pins_py("moved", old, new).split() == ["sona-studio", "game"]
      and pins_py("moved", os.path.join(scratch, "none.json"), new).split()
      == ["sona-studio", "pinned", "game"] and pins_py("moved", old, old) == "")
kept = json.loads(pins_py("keep", old, new, 1797700000, "game"))
check("app-pins.py: one that does not work with the weekly Sona keeps the version it had",
      kept["programs"]["game"] == dict(made["programs"]["game"], held=True, **{"from": 1797760800})
      and kept["inputs"]["sona-studio"]["rev"] == "def" and kept["from"] == moved["from"])
with open(old, "w") as f:
    json.dump(kept, f)
kept = json.loads(pins_py("keep", old, new, 1797700000, "game", "sona-studio"))
check("app-pins.py: kept again, it still has the time of the first list",
      kept["programs"]["game"]["from"] == 1797760800
      and kept["inputs"]["sona-studio"]["from"] == 1797900000)
kept = json.loads(pins_py("keep", old, new, 1797800000, "game"))
check("app-pins.py: it leaves the list once the weekly Sona is newer than that",
      "game" not in kept["programs"] and "sona-studio" in kept["inputs"])
kept = json.loads(pins_py("keep", os.path.join(scratch, "none.json"), new, 0, "game"))
check("app-pins.py: one that was never on the list is left out", "game" not in kept["programs"])

# Google replaced Antigravity 1.6.5 by another build of 1.6.5. (Told apart
# by the version alone, that would not have reached a weekly computer.)
check("app-pins.py: another build of the same version is another version",
      listed["antigravity-cli"]["rev"] == "{version}-{build}".format(**recipes["antigravity-cli"]))
# What a computer with this very Sona has (app-pins.nix writes it down).
if len(sys.argv) > 2:
    with open(sys.argv[2], encoding="utf-8") as f:
        there = json.load(f)["programs"]
    differ = sorted(n for n in set(there) | set(listed)
                    if (there.get(n) or {}).get("rev") != (listed.get(n) or {}).get("rev"))
    check(f"this Sona's own list has nothing to update on it ({differ or 'nothing'})", there and not differ)

# The weekly Sona's own tests, with the versions of a list.
weekly = os.path.join(scratch, "weekly")
os.makedirs(weekly)
entries = {"game": {"from": "releases", "repo": "a/g", "version": "3", "hash": "sha256-g"},
           "speech": {"from": "commits", "part": "core", "version": "1", "rev": "s"}}
claude = {"version": "2.1.0", "commit": "c", "platforms": {"linux-x64": {"checksum": "1"}}}


def weekly_tries(programs, when=2000, **kept):
    """What "into" says and does with a list of these programs, from the time
    `when`. The weekly Sona is from 1000."""
    for name, text in (("program-versions.json", entries), ("claude-code.json", claude)):
        with open(os.path.join(weekly, name), "w") as f:
            json.dump(text, f)
    with open(new, "w") as f:
        json.dump({"from": {"lastModified": when},
                   "programs": {n: {"rev": "x", "set": s, **kept} for n, s in programs.items()}}, f)
    said = pins_py("into", weekly, new, 1000).split()
    return said, *(json.loads(read(os.path.join(weekly, n))) for n in ("program-versions.json", "claude-code.json"))


check("app-pins.py: a program's new version goes into a checkout, and nothing else there changes",
      weekly_tries({"game": {"version": "4", "hash": "sha256-g4", "build": "new here"}})
      == (["game"], {**entries, "game": {**entries["game"], "version": "4", "hash": "sha256-g4"}}, claude))
later = {"version": "2.1.1", "commit": "d", "platforms": {"linux-x64": {"checksum": "2"}}}
check("app-pins.py: so does one that has a file of its own",
      weekly_tries({"claude-code": later}) == (["claude-code"], entries, later))
check("app-pins.py: the versions it has already, and programs it doesn't have, change nothing",
      weekly_tries({"claude-code": claude, "game": {"version": "3", "hash": "sha256-g"},
                    "other": {"version": "1"}}) == ([], entries, claude))
# Else "the version from before" would be one that no computer has any more,
# when that is tried to see whether a test fails for the new version alone.
check("app-pins.py: what a computer with the weekly Sona passes over is not written either",
      all(weekly_tries({"claude-code": later}, **old) == ([], entries, claude) for old in (
          {"when": 1000}, {"held": True, "from": 1000}, {"held": True}))
      and weekly_tries({"claude-code": later}, held=True, **{"from": 1001})[0] == ["claude-code"])

# Every field that a recipe reads of its entry is on the list. If one were
# missing, the version would be new and that field the old one.
fields = {}
for folder in (TOP, os.path.join(TOP, "team-software")):
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".nix") or name in ("app-pins.nix", "refresh.nix"):
            continue
        text = read(os.path.join(folder, name))
        for program, words in re.findall(
                r"inherit \(sonaVersions\.([a-z0-9-]+)\) ([A-Za-z0-9 ]+);", text):
            fields.setdefault(program, set()).update(words.split())
        for program, field in re.findall(
                r"sonaVersions\.([a-z0-9-]+)\.([A-Za-z]+)", text):
            fields.setdefault(program, set()).add(field)
missing = {p: sorted(f - set(listed[p]["set"])) for p, f in fields.items()
           if p in listed and f - set(listed[p]["set"])}
check(f"app-pins.py: every field that a recipe reads is on the list ({missing or 'none missing'})",
      not missing and {"teamtalk", "rsgames", "arrow-shooter", "steam-audio"} <= set(fields))

if failures:
    print(f"{len(failures)} check(s) failed.")
    sys.exit(1)
print("All app update checks passed.")

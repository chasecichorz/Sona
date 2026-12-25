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
#     are never part of it; an open app keeps what it has (its own pin, or
#     the core's version); an update that failed here is not tried again
#     until the list has a newer one; an app the core doesn't know waits;
#     a list older than the core changes nothing.
#   - sona update apps: writes only sona-app-pins.json (flake.lock and
#     flake.nix stay as they were), rebuilds, lands in Recent Changes, and
#     reverting it puts the old list back; an open app is updated by the
#     next run after it was closed (--waiting, with the list fetched
#     before); a failed build puts everything back and the apps wait; when
#     several fail together, the ones that build alone still go in.
#   - The choice: on unless the person turns it off; off, the daily timer
#     does nothing but "sona update apps" by hand still works; an update
#     running meanwhile does not undo the choice.
#   - The notice: an update by the daily timer notes what it updated, and
#     the person's session (sona notify) says it once, in a notification;
#     not after an update by hand, not when turned off, not a day later.
#   - Arch: only installed Sona app packages that are not open, and not one
#     whose new version would change a package of the core.
#   - tools/app-pins.py makes the list from a checkout, and tells a new
#     list from one already published.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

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


def check(what, ok):
    print(("ok    " if ok else "FAIL  ") + what)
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
plan = m.app_plan(published, running_pinned, local, open_apps={"sona-studio"})
check("an open app with a pin of its own keeps that pin, marked held",
      plan["pins"]["inputs"]["sona-studio"]["rev"] == "s1b"
      and plan["pins"]["inputs"]["sona-studio"].get("held") is True)
plan = m.app_plan(published, current, {}, failed={"sona-studio": "s2"})
check("an update that did not build here is not tried again",
      "sona-studio" not in plan["update"] and plan["failed"] == ["sona-studio"])
plan = m.app_plan(dict(published, inputs=dict(published["inputs"], **{"sona-studio": pin("s3", 1950)})),
                  current, {}, failed={"sona-studio": "s2"})
check("until the list has a newer version of it", "sona-studio" in plan["update"])
plan = m.app_plan(published, current, {}, here={"virtual-cables"})
check("an app that is not installed here is not named, but its new version is ready",
      plan["update"] == ["virtual-cables"] and plan["pins"]["programs"]["rsgames"]["rev"] == "2.4")
plan = m.app_plan(published, current, {}, here=set())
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

bins = os.path.join(scratch, "bin")
os.makedirs(bins)
for name in ("sona-studio", "teamtalk5", "claude", "agy", "sona-media-center"):
    open(os.path.join(bins, name), "w").close()
was = m.removable_programs
m.removable_programs = lambda: [{"id": "dice-dash-party", "installed": False},
                                {"id": "arrow-shooter", "installed": True}]
check("which apps this computer has: by their commands, and the team's by Sona's list",
      m.apps_here(["sona-studio", "postroom", "teamtalk", "claude-code", "mega-city", "teamtalk-sdk",
                   "codex", "antigravity-cli", "sound-packs", "dice-dash-party", "arrow-shooter",
                   "never-heard-of"], bins=(bins,))
      == {"sona-studio", "teamtalk", "claude-code", "antigravity-cli", "teamtalk-sdk", "sound-packs",
          "arrow-shooter"})
check("every app that is never waited for has a command it is known by",
      set(m.APP_COMMANDS) == {k for k, (_, commands) in m.APPS.items() if not commands} - {"sound-packs"})
m.removable_programs = was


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
         "not here": {"rsgames"}}


def fake_fetch(log):
    world["fetches"] += 1
    return json.loads(json.dumps(world["published"]))


def fake_rebuild(log):
    with open(m.APP_PINS_FILE) as f:
        world["rebuild"].append(json.load(f))
    ok = world["works"] if not callable(world["works"]) else world["works"]()
    if ok:
        m.REBUILT = True
        # What the new system was built with.
        now = json.loads(json.dumps(current))
        for kind in m.APP_KINDS:
            for key, p in world["rebuild"][-1][kind].items():
                now[kind][key] = dict(now[kind][key], rev=p["rev"], pinned=True)
        with open(m.APP_VERSIONS, "w") as f:
            json.dump(now, f)
    return ok


m.fetch_app_pins = fake_fetch
m.rebuild = fake_rebuild
m.apps_open = lambda apps, *a, **k: set(apps) & world["open"]
m.apps_here = lambda keys: set(keys) - world["not here"]


def run(*flags):
    m.BEFORE, m.REBUILT = None, False
    m.remember()
    said = []
    out = m.do_update_apps(said.append, scheduled="--scheduled" in flags,
                           waiting="--waiting" in flags)
    m.record(out)
    return out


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

# Going back (sona revert) puts the list as it was before that change.
m.BEFORE, m.REBUILT = None, False
m.rebuild = lambda log: True
m.do_revert(m.recent_changes()[0]["id"], lambda line: None)
pins = json.loads(read(m.APP_PINS_FILE))
check("reverting the last app update puts its list back",
      "sona-studio" not in pins["inputs"] and pins["inputs"]["virtual-cables"]["rev"] == "v2")
m.do_revert(first_change, lambda line: None)
check("reverting the first one takes the list away again", not os.path.exists(m.APP_PINS_FILE))
check("and the core stays as it was all along", read(os.path.join(ETC, "flake.lock")) == LOCK_TEXT)
m.rebuild = fake_rebuild
with open(m.APP_VERSIONS, "w") as f:
    json.dump(current, f)

# A build that fails: everything is put back, and the apps wait.
world["works"] = False
world["published"] = {"version": 1, "from": {"rev": "main3", "lastModified": 3000},
                      "inputs": {"sona-studio": pin("s4", 2900)}, "catalog": {}}
try:
    run()
    failed_out = ""
except RuntimeError as e:
    failed_out = str(e)
check("a failed build says the apps wait for the weekly update", "weekly update" in failed_out)
check("and puts the list back as it was", not os.path.exists(m.APP_PINS_FILE))
before = len(world["rebuild"])
out = run("--scheduled")
check("the next day it is not built again", len(world["rebuild"]) == before
      and "could not be updated on this Sona yet" in out)
world["works"] = True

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
    return "sona-studio" not in pins["inputs"]


m.run_logged = fake_nix_build
out = run()
pins = json.loads(read(m.APP_PINS_FILE))
check("when several do not build together, each is tried alone",
      tried == [["sona-studio"], ["virtual-cables"]])
check("and the ones that build go in", pins["inputs"] == {
    "virtual-cables": world["published"]["inputs"]["virtual-cables"]}
    and "Updated: Virtual Cables." in out and "Sona Studio could not be updated" in out)
world["works"] = True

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
      toasts == [("Sona apps updated", "Sona Studio was updated.")])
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


# ----- Arch -----

arch = load("sona_arch_test", os.path.join(TOP, "sona-tools", "sona_arch.py"))
b = arch.ArchBackend()
installed = ["linda", "sona-jukebox", "sona-media-center", "postroom", "glibc", "talking-maps"]
upgradable = ["sona-jukebox 1-1 -> 2-1", "sona-media-center 1-1 -> 2-1",
              "postroom 1-1 -> 2-1", "glibc 1-1 -> 2-1"]
needs = {"sona-jukebox": ["sona-jukebox"], "postroom": ["postroom", "glibc"],
         "sona-media-center": ["sona-media-center", "mpv"]}
ran = {"sync": 0, "change": None}


def fake_query(cmd, empty_code=None, timeout=120):
    if cmd[:2] == ["pacman", "-Qq"]:
        return installed
    if cmd[:2] == ["pacman", "-Qu"]:
        return upgradable
    if cmd[:2] == ["pacman", "-Qlq"]:
        return ["/usr/bin/" + cmd[2]]
    if cmd[:2] == ["pacman", "-S"] and "--print" in cmd:
        return needs[cmd[-1]]
    raise AssertionError(cmd)


b.query = fake_query
b.sync_sona_repo = lambda log: ran.__setitem__("sync", ran["sync"] + 1)
b.holds = lambda: set()
b.change = lambda action, args, log: ran.__setitem__("change", (action, list(args))) or "Updated."
arch.PENDING = arch.Path(scratch, "no-pending")
seen = {}
plan = b.update_apps(lambda line: None,
                     lambda files: seen.update(files) or {"sona-jukebox"})
check("Arch: only Sona's own list is refreshed", ran["sync"] == 1)
check("Arch: only installed app packages with a new version are looked at",
      sorted(seen) == ["postroom", "sona-jukebox", "sona-media-center"])
check("Arch: an open app waits", plan["open"] == ["sona-jukebox"])
check("Arch: an app whose update would change a core package (glibc) waits",
      plan["failed"] == ["postroom"])
check("Arch: the rest is updated, a new package it needs (mpv) is fine",
      ran["change"] == ("update-apps", ["sona-media-center"]))
try:
    b.validate("update-apps", ["glibc"])
    refused = False
except RuntimeError:
    refused = True
check("Arch: only app packages can be updated this way", refused)
check("Arch: Sona Virtual Machines updates with the apps", "sona-virtual-machines" in arch.APP_PACKAGES)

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
check(f"and Sona Manager knows each of them ({sorted(set(listed) - set(m.APPS) - set(team))})",
      set(listed) <= set(m.APPS) | set(team))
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
one = json.loads(subprocess.run([sys.executable, tool, "only", os.path.join(scratch, "a.json"),
                                 os.path.join(scratch, "b.json"), "game"],
                                capture_output=True, text=True, check=True).stdout)
check("app-pins.py: a newer program is something new, and can be tried alone",
      differs == 1 and one["programs"]["game"]["rev"] == "4" and one["inputs"] == made["inputs"])

if failures:
    print(f"{len(failures)} check(s) failed.")
    sys.exit(1)
print("All app update checks passed.")

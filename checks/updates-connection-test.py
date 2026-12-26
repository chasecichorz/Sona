# checks/updates-connection-test.py: updates wait for the internet, and do
# without a store of ready-built parts that is down (sona-tools/sona, run_nix
# and update_by_timer).
#
#     python3 checks/updates-connection-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only. A
# small web server on this computer stands in for NixOS's store and Sona's,
# and nix, nixos-rebuild and systemctl are stand-ins that say what a plan
# tells them. No real store is asked, and nothing of this computer is changed.
#
# What it proves:
#   - A store that is down is left out, so Nix does not end with an error
#     because of it; never NixOS's own, and none while there is no internet.
#   - A connection that is lost while Nix downloads is waited for, and then
#     Nix goes on; for a while only, and not when there was none to begin with.
#   - When it is NixOS's store whose first answer is lost, Nix is stopped,
#     with what it started, before it builds everything from its sources.
#   - What ends with another error, or with an answer such as "HTTP error
#     404", is not tried again.
#   - Afterwards it is known, and said, that a download was the reason.
#   - An update that a timer started waits for the internet first, before it
#     keeps anyone from changing the system. When a download failed all the
#     same, the half-hourly timer starts it again, until it works. (The real
#     services do it in checks/app-updates-vm-test.py.)

import atexit
import contextlib
import http.server
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="updates-connection-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
BIN, PLAN, LOG = (os.path.join(scratch, name) for name in ("bin", "plan", "log"))
os.makedirs(BIN)
os.environ.update(HOME=scratch, XDG_CONFIG_HOME=os.path.join(scratch, "config"),
                  PATH=BIN + os.pathsep + os.environ["PATH"], PLAN=PLAN, LOG=LOG)
for name in [n for n in os.environ if n.lower().endswith("_proxy") or n == "NIX_CONFIG"]:
    del os.environ[name]
failures = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


class Stores(http.server.BaseHTTPRequestHandler):
    """NixOS's store and Sona's. UP: for each, True, False (nobody answers),
    the status of its answer, or "back" (it answers when it is asked for the
    third time)."""
    up, asked = {}, []

    def do_GET(self):
        path = urllib.parse.unquote(self.path)
        if path.startswith("/now/"):        # from the stand-ins: what is up from now on
            Stores.up, Stores.asked = Stores.up | json.loads(path[5:]), []
            up = True
        else:
            which = path.split("/")[1].split("?")[0]
            Stores.asked.append(which)
            up = Stores.up[which]
            if up == "back":
                up = Stores.asked.count(which) > 2
            if path.split("/")[-1] != "nix-cache-info":
                up = 404
        if up is not False:
            self.send_response(200 if up is True else up)
            self.end_headers()

    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stores)
threading.Thread(target=server.serve_forever, daemon=True).start()
WEB = f"http://127.0.0.1:{server.server_port}"
NIXOS, SONA = WEB + "/nixos", WEB + "/sona"

# What it says, its exit status, and which stores are up when it ends, for
# each time that it is called.
STAND_IN = f'''#!{sys.executable}
import json, os, sys, urllib.parse, urllib.request
plan = json.load(open(os.environ["PLAN"]))
if sys.argv[1:] == ["config", "show", "substituters"]:
    print(plan["stores"])
    sys.exit()
with open(os.environ["LOG"], "a+") as f:
    f.write(json.dumps([os.path.basename(sys.argv[0]), sys.argv[1:], os.environ.get("NIX_CONFIG")]) + "\\n")
    f.seek(0)
    n = len(f.readlines())
words, code, up = plan["runs"][min(n, len(plan["runs"])) - 1]
urllib.request.urlopen("{WEB}/now/" + urllib.parse.quote(json.dumps(up))).close()
if code == "goes on":       # for hours, unless it is stopped
    import subprocess
    work = subprocess.Popen(["sleep", "300"])
    with open(os.environ["LOG"] + ".work", "w") as f:
        f.write(str(work.pid))
    print(words, flush=True)
    sys.exit(work.wait())
print(words, flush=True)
sys.exit(code)
'''
# It says which timers are on, and which services can be started.
SYSTEMCTL = f'''#!{sys.executable}
import json, os, sys
with open(os.environ["LOG"], "a") as f:
    f.write(json.dumps(["systemctl", sys.argv[1:], None]) + "\\n")
sys.exit(sys.argv[-1] not in json.load(open(os.environ["PLAN"]))["units"])
'''
for name, text in (("nix", STAND_IN), ("nixos-rebuild", STAND_IN), ("systemctl", SYSTEMCTL)):
    with open(os.path.join(BIN, name), "w") as f:
        f.write(text)
    os.chmod(os.path.join(BIN, name), 0o755)

loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
sys.dont_write_bytecode = True
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("sona_manager", loader))
loader.exec_module(m)
arch = [False]
m.on_arch = lambda: arch[0]
m.login_change_waiting = lambda: False
m.flake = lambda: "/etc/nixos#sona"
REAL_AGAIN = m.updates_again()
m.app_state_path = lambda: os.path.join(scratch, "state", "app-updates.json")
REAL_STORE = m.NIXOS_STORE
m.NIXOS_STORE = NIXOS
EMPTY = "Server returned nothing (no headers, no data) (52) Empty reply from server"
LOST = f"error: unable to download '{NIXOS}/nar/12c5ylyq68jz.nar.xz': {EMPTY}"
SONAS = f"error: unable to download '{SONA}/8pga4pj15p7y.narinfo': {EMPTY}"
RETRY = f"warning: unable to download '{NIXOS}/nar/12c5.nar.xz': {EMPTY}; retrying in 84 ms (attempt 1/5)"
FIRST = f"warning: unable to download '{NIXOS}/nix-cache-info': {EMPTY}"
MAKER = "       > error: cannot download codex-0.180.0.tar.gz from any mirror"
GONE, THERE, FOR_A_MOMENT = ({"nixos": up, "sona": up} for up in (False, True, "back"))
LESS = m.less_at_once()
WITHOUT_SONA = f"\nsubstituters = {NIXOS}/{LESS}"
NO_CONNECTION = "Progress: There is no connection to the internet. Waiting for it, 10 seconds at most."
IN_VAIN = NO_CONNECTION.replace("10", "1.5")
BACK, ON = "Progress: The connection to the internet is there. Going on.", "Progress: Going on where it was."


def prepare(*runs, stores=f"{NIXOS}/ {SONA}", up=None, wait=10, units=()):
    """RUNS: what the stand-ins do, one after the other. UP: which stores
    are there at the beginning. WAIT: how many seconds they are waited for:
    many, so that a busy computer makes no difference, unless it is in vain.
    UNITS: the timers that are on, and the services that can be started."""
    m.LOST_WAIT = m.TIMER_WAIT = m.STORE_WAIT = wait
    if os.path.exists(LOG):
        os.remove(LOG)
    with open(PLAN, "w") as f:
        json.dump({"stores": stores, "runs": [[*run, {}][:3] for run in runs or [["", 0]]], "units": units}, f)
    Stores.up, Stores.asked = THERE | (up or {}), []


def calls():
    """What the stand-ins were called with: their name, their words and the
    settings for Nix."""
    if not os.path.exists(LOG):
        return []
    with open(LOG) as f:
        return [json.loads(line) for line in f]


def run(*runs, env=None, does=None, **more):
    """One run_nix: whether it worked, what it said beside Nix's words, the
    settings of Nix each time, and how long it took."""
    prepare(*runs, **more)
    lines, began = [], time.monotonic()
    ok = (does or (lambda log: m.run_nix(["nixos-rebuild", "switch"], log, env=env)))(lines.append)
    return ok, [line for line in lines if line.startswith(("Progress: ", "No answer"))], \
        [c[2] for c in calls()], time.monotonic() - began


print("Stores that are down:")
ok, said, settings, _ = run()
check("all are there: nothing is changed, and nothing is said", ok is True and settings == [None] and not said, settings)
ok, said, settings, _ = run(up={"sona": False})
check("Sona's is down: Nix goes without it", ok is True and settings == [WITHOUT_SONA], settings)
ok, said, settings, _ = run(up={"sona": 503})
check("the same when its web server says that something is broken", settings == [WITHOUT_SONA], settings)
ok, said, settings, _ = run(up={"sona": 401})
check("but one that asks for a password is there", settings == [None], settings)
ok, said, settings, _ = run(up={"nixos": False})
check("NixOS's is never left out", settings == [None], settings)
ok, said, settings, _ = run(up=GONE)
check("without the internet a change that needs none works", ok is True and settings == [None] and not said, settings)
ok, said, settings, _ = run(up={"sona": False}, env={**os.environ, "NIX_CONFIG": "access-tokens = x"})
check("other settings for Nix stay", settings == ["access-tokens = x" + WITHOUT_SONA], settings)
ok, said, settings, _ = run(up={"sona": False}, stores=f"daemon {NIXOS}?priority=40 {SONA}/?priority=50")
check("a store may have its settings in its address", settings == [f"\nsubstituters = daemon {NIXOS}?priority=40{LESS}"], settings)
ok, said, settings, _ = run(up={"sona": False}, stores=f"/mnt/parts {NIXOS}/ {SONA}")
check("one that is a folder on this computer stays", settings == [f"\nsubstituters = /mnt/parts {NIXOS}/{LESS}"], settings)
ok, said, settings, _ = run(up={"sona": False}, stores=SONA)
check("where NixOS's store is not among them, none is left out", settings == [None], settings)
check("community programs do without it, too", m.community_module().nix_env is m.nix_env)
real = os.sysconf, os.cpu_count
for memory, cores, parts, processes in ((3.8, 4, 1, 1), (5.8, 6, 1, 2), (7.6, 8, 1, 3), (15.5, 4, 1, 4), (31, 20, 3, 5)):
    os.sysconf = lambda name: {"SC_PAGE_SIZE": 4096, "SC_PHYS_PAGES": int(memory * 2**30 / 4096)}[name]
    os.cpu_count = lambda: cores
    less = m.less_at_once()
    os.sysconf, os.cpu_count = real
    check(f"what it has is made here, with {memory} GB of memory and {cores} cores: {parts} at the same time, "
          f"{processes} processes each", less == f"\nmax-jobs = {parts}\ncores = {processes}", less)

print("The connection is lost:")
ok, said, settings, took = run([LOST, 1, FOR_A_MOMENT], ["", 0])
check("it waits, and then goes on", ok is True and len(settings) == 2 and said == [NO_CONNECTION, BACK, ON]
      and not m.NO_INTERNET, (ok, said, settings))
ok, said, settings, took = run([LOST, 1], ["", 0])
check("for a moment only: it goes on at once", ok is True and len(settings) == 2 and said == [ON], said)
ok, said, settings, took = run([LOST, 1, GONE], ["", 0], wait=1.5)
check("for good: it gives up after a while", ok is False and len(settings) == 1 and said == [IN_VAIN]
      and took >= 1.5 and m.NO_INTERNET, (said, took))
check("and says why", m.download_words() == " Something could not be downloaded. Is the internet connected?")
ok, said, settings, took = run([LOST, 1], up=GONE)
check("there was none to begin with: it does not wait", ok is False and len(settings) == 1 and not said
      and m.NO_INTERNET, said)
ok, said, settings, took = run([LOST, 1])
check("again and again, though all else answers: three times are enough, and it is that server", ok is False
      and len(settings) == 3 and not m.NO_INTERNET and m.MAKER_SILENT, settings)
ok, said, settings, took = run([LOST, 1], [LOST, 1], [LOST, 1, GONE])
check("but not when the internet is gone at the end", ok is False and len(settings) == 3 and m.NO_INTERNET, settings)
ok, said, settings, took = run([SONAS, 1, {"sona": False}], ["", 0], wait=1.5)
check("only Sona's store is lost: it waits a little for that one, and goes on without it", ok is True
      and settings == [None, WITHOUT_SONA] and said == [f"No answer from {SONA}. Waiting for it, 1.5 seconds at most.", ON],
      (said, settings))
ok, said, settings, took = run([SONAS, 1, {"sona": "back"}], ["", 0])
check("or with it, when it is back by then", ok is True and settings == [None, None], settings)


def works():
    """Whether what the command started is still at work."""
    try:
        with open(LOG + ".work") as f, open(f"/proc/{f.read()}/stat") as state:
            return state.read().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


ok, said, settings, took = run([FIRST, "goes on", FOR_A_MOMENT], ["", 0])
check("Nix would do without NixOS's store, and build everything: it is stopped, and goes on when that is back",
      ok is True and len(settings) == 2 and said == [NO_CONNECTION, BACK, ON], (ok, said, settings))
until = time.monotonic() + 30
while works() and time.monotonic() < until:
    time.sleep(0.1)
check("and so is what it started", not works())

ok, said, settings, took = run([FIRST, 0], up=GONE)
check("not when there was no internet to begin with: a small change needs none", ok is True and settings == [None]
      and not said, (ok, said, settings))

print("What is no lost connection:")
for what, words in (("a build that fails", "error: Cannot build '/nix/store/aaa-linda.drv'."),
                    ("a file that Nix tries again", RETRY),
                    ("the same in the words of older ones", RETRY.replace("warning:", "warning: error:")),
                    ("a store's first answer that Nix asks for again", FIRST + "; retrying in 84 ms (attempt 1/5)"),
                    ("another store that is away from the beginning", FIRST.replace(NIXOS, SONA)),
                    ("a file that is not there", f"error: unable to download '{WEB}/x.tar.gz': HTTP error 404")):
    ok, said, settings, _ = run([words, 1], ["", 0])
    check(f"{what}: it is not tried again", ok is False and len(settings) == 1 and not said and not m.NO_INTERNET
          and not m.download_words(), (ok, said, settings))
ok, said, settings, _ = run([LOST, 4], ["", 0], does=lambda log: m.run_nix(["nixos-rebuild", "switch"], log, codes=True))
check("the new system is in place, and a service of it has no connection: that is not tried again",
      ok == 4 and len(settings) == 1 and not m.NO_INTERNET, (ok, settings))
ok, said, settings, _ = run([MAKER, 1], ["", 0])
check("a file that its maker's server does not give: neither, and it says why", ok is False and len(settings) == 1
      and m.MAKER_SILENT and "comes from did not give it" in m.download_words(), (ok, settings))
ok, said, settings, _ = run([MAKER, 1, FOR_A_MOMENT], ["", 0])
check("but when the internet is gone, that was the reason: it waits", ok is True and len(settings) == 2
      and said[:2] == [NO_CONNECTION, BACK] and not m.MAKER_SILENT, (said, settings))

print("A change to the system:")
lines = []
prepare([LOST, 1, FOR_A_MOMENT], ["these 4 paths will be fetched (1 MiB)", 0])
check("one that lost the connection works after all", m.rebuild(lines.append) is True and [c[:2] for c in calls()] == [
    ["nixos-rebuild", ["switch", "--flake", "/etc/nixos#sona"]]] * 2 and NO_CONNECTION in lines, lines)
prepare([LOST, 1, GONE], wait=1.5)
check("or does not", m.rebuild(lambda line: None) is False and m.NO_INTERNET)


def switched_off(line):
    if line.startswith("these "):
        raise KeyboardInterrupt


prepare(["these 4 paths will be fetched (1 MiB)", 0])
check("the computer is switched off meanwhile: that is another reason", m.rebuild(switched_off) is False
      and m.INTERRUPTED and not m.NO_INTERNET)
prepare()
check("and the next change starts anew", m.rebuild(lambda line: None) is True and not m.INTERRUPTED)


def ends(trouble, no_internet=False, maker=False, by_timer=False, up=None, waited=None, wait=10):
    """How the program ends when its change does: its exit status, and what
    it prints. BY_TIMER: as the update that a timer starts."""
    def change(*a):
        if waited is not None:
            waited.append(Stores.asked.count("nixos") > 2)
        m.NO_INTERNET, m.MAKER_SILENT = no_internet, maker
        if trouble:
            raise trouble
        return "The update is done."
    prepare(up=up, wait=wait)
    was = m.as_root, m.backend, m.update_and_flathub
    m.as_root = lambda argv: None
    m.backend = type("Backend", (), {"commands": None, "update": staticmethod(change)})
    m.update_and_flathub = lambda update, log, scheduled=False: log(update())
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = (m.update_by_timer if by_timer else m.cli)(["update", *["--scheduled"][:by_timer]])
    finally:
        m.as_root, m.backend, m.update_and_flathub = was
    return code or 0, out.getvalue().splitlines()


print("How it ends:")
FAILED = RuntimeError("The update didn't work. Your system is unchanged.")
code, said = ends(FAILED)
check("a build that failed", code == 1 and said == ["Error: The update didn't work. Your system is unchanged."], said)
code, said = ends(FAILED, no_internet=True)
check("without the internet, that is said, and the status is another one", code == 75 and said == [
    "Error: The update didn't work. Your system is unchanged. Something could not be downloaded. Is the internet connected?"],
      (code, said))
code, said = ends(m.DownloadFailed("Couldn't download the updates. Is the internet connected?"), no_internet=True)
check("but it is asked only once", code == 75 and said == [
    "Error: Couldn't download the updates. Is the internet connected?"], (code, said))
code, said = ends(FAILED, maker=True)
check("a maker's server that is down is named, and is no reason to try again soon", code == 1
      and "comes from did not give it" in said[0], (code, said))

def again():
    """What the half-hourly timer is to start again."""
    return sorted(os.listdir(m.updates_again())) if os.path.isdir(m.updates_again()) else []


AGAIN = "Sona tries again within half an hour."
print("An update that a timer started:")
code, said = ends(None, by_timer=True)
check("with the internet there, it just runs", code == 0 and said == ["The update is done."] and not again(), (code, said))
code, said = ends(None, by_timer=True, up=FOR_A_MOMENT, waited=(waited := []))
check("after the computer woke up: it waits for the Wi-Fi first", code == 0 and waited == [True]
      and said[:2] == [NO_CONNECTION, BACK] and said[-1] == "The update is done.", (code, said, waited))
code, said = ends(FAILED, no_internet=True, by_timer=True, up=GONE, wait=1.5)
check("no internet at all: it is tried, and then again within half an hour, and its service did not fail",
      code == 0 and said[0] == IN_VAIN and said[-1] == AGAIN and again() == ["sona-auto-update"], (code, said, again()))
code, said = ends(FAILED, by_timer=True)
check("another error: then not", code == 1 and len(said) == 1 and not again(), (code, said, again()))
code, said = ends(m.DownloadFailed("GitHub answers only so many requests."), by_timer=True)
check("GitHub's limit is reached: as without the internet", code == 0 and said[-1] == AGAIN
      and again() == ["sona-auto-update"], (code, said))
code, said = ends(None, by_timer=True)
check("until it works", code == 0 and not again(), again())
code, said = ends(FAILED, by_timer=True, up=GONE, wait=1.5)
check("the same where only the missing internet says why (Arch)", code == 0 and said[-1] == AGAIN
      and again() == ["sona-auto-update"], (code, said))

APPS, NIGHTLY = "sona-app-updates", "sona-auto-update"
real_cli, m.cli, ran, ends_with = m.cli, (lambda argv: ran.append(argv) or ends_with[0]), [], [0]
wait_for_it, m.wait_for_internet = m.wait_for_internet, lambda *a: ran.append("waited")
m.app_updates_daily = lambda *a: False
check("daily updates of the apps are switched off: nothing is waited for",
      m.update_by_timer(["update", "apps", "--scheduled"]) == 0 and ran == [["update", "apps", "--scheduled"]], ran)
m.app_updates_daily, ran[:], ends_with[0] = (lambda *a: True), [], 75
check("and when they are on, it is, and they are tried again, too", m.update_by_timer(["update", "apps", "--scheduled"]) == 0
      and ran == ["waited", ["update", "apps", "--scheduled"]] and again() == [APPS, NIGHTLY], (ran, again()))


def half_hourly(*units, up=None, wait=10):
    """What the half-hourly timer starts, and whether it looks for apps
    that were open."""
    ran[:] = []
    ends_with[0] = 0
    prepare(units=units, up=up, wait=wait)
    code = m.update_by_timer(["update", "apps", "--scheduled", "--waiting"])
    return code, [c[1][-1] for c in calls() if c[1][0] == "start"], ran == [["update", "apps", "--scheduled", "--waiting"]]


ALL = APPS + ".service", NIGHTLY + ".timer", NIGHTLY + ".service"
got = half_hourly(*ALL, up=GONE, wait=1.5)
check("still no internet: the half-hourly timer starts neither, but looks for apps that were open",
      got == (0, [], True) and again() == [APPS, NIGHTLY], (got, again()))
got = half_hourly(*ALL, up=FOR_A_MOMENT)
check("it starts both again when it is back, and they stay until they worked", (got[0], sorted(got[1]), got[2]) == (
    0, [APPS + ".service", NIGHTLY + ".service"], False) and again() == [APPS, NIGHTLY], (got, again()))
got = half_hourly(APPS + ".service", NIGHTLY + ".service")
check("but not the nightly update when that was switched off", got == (0, [APPS + ".service"], False)
      and again() == [APPS], (got, again()))
got = half_hourly()
check("nor a service that somebody took away", got == (0, [APPS + ".service"], False) and not again(), (got, again()))
got = half_hourly()
check("and else it looks for apps that were open", got == (0, [], True), got)
m.wait_for_internet, m.cli = wait_for_it, real_cli

print("On Arch:")
arch[0] = True
m.ARCH_SITES = (f"{NIXOS}/nix-cache-info", f"{SONA}/nix-cache-info")
prepare(up={"nixos": False})
check("the internet is there when one of two sites answers", m.internet() is True)
prepare(up=GONE)
check("and not when none does", m.internet() is False)
arch[0] = False
check("NixOS's store is the real one", REAL_STORE == "https://cache.nixos.org")
with open(os.path.join(TOP, "sona-tools.nix")) as f:
    services = f.read()
check("the half-hourly timer's service looks at the right folder", REAL_AGAIN == "/var/lib/sona/updates-again"
      and services.count(f'"|{REAL_AGAIN}"') == 1)

server.shutdown()
print()
if failures:
    print(f"{len(failures)} failed")
    sys.exit(1)
print("Updates wait for the internet, and do without a store that is down.")

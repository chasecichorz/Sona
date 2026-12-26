#!/usr/bin/env python3
"""checks/installer-newest-test.py [SONA-FOLDER]

A new computer starts with the newest Sona (installer/sona-nixos-install.py).

The program that the install disc runs in place of nixos-install, with a
made-up GitHub on this computer and stand-ins for nix and nixos-install:
which Sona, and which app versions, are installed when newer ones are out,
when the disc's are as new, when GitHub does not answer, when the newest
can't be installed, when the new disk is full, and from the full disc. That
nothing goes on when the installer is gone. And how far it says it is."""

import http.server
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

TOP = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM = os.path.join(TOP, "installer", "sona-nixos-install.py")
SCRATCH = tempfile.mkdtemp(prefix="sona-newest-")
BIN, ROOT = os.path.join(SCRATCH, "bin"), os.path.join(SCRATCH, "mnt")
ETC, PROFILES = os.path.join(ROOT, "etc/nixos"), os.path.join(ROOT, "nix/var/nix/profiles")
LOG = os.path.join(SCRATCH, "log")
OLD, NEW, LIST = "1" * 40, "2" * 40, "5" * 40
DECEMBER_1, DECEMBER_21 = 1796126400, 1797854400
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


class GitHub(http.server.BaseHTTPRequestHandler):
    commit, pins = NEW, None
    asked = []

    def do_GET(self):
        GitHub.asked.append(self.path)
        # As GitHub answers git: lines with their length in front.
        refs = [f"{'9' * 40} HEAD\0multi_ack", f"{LIST} refs/heads/app-pins",
                f"{'8' * 40} refs/heads/not-stable", f"{GitHub.commit} refs/heads/stable",
                f"{'7' * 40} refs/heads/stable-old"]
        words = b"001e# service=git-upload-pack\n0000" + b"".join(
            b"%04x%s\n" % (len(r) + 5, r.encode()) for r in refs) + b"0000"
        if self.path == f"/sona-linux/Sona/{LIST}/app-pins.json":
            words = (GitHub.pins or "").encode()
        if not GitHub.commit or not words:
            self.send_error(503)
            return
        self.send_response(200)
        # "cut": the connection breaks off in the middle of the answer.
        self.send_header("Content-Length", str(len(words) + (GitHub.pins == "cut")))
        self.end_headers()
        self.wfile.write(words)

    def log_message(self, *a):
        pass


def lock(commit, when, kind="github"):
    locked = {"type": "github", "owner": "sona-linux", "repo": "Sona", "rev": commit} if kind == "github" \
        else {"type": "path", "path": "/nix/store/disc-source"}
    return json.dumps({"version": 7, "root": "root", "nodes": {
        "root": {"inputs": {"sona": "sona"}}, "sona": {
            "locked": locked | {"narHash": "sha256-" + commit[:4], "lastModified": when},
            "original": {"type": "github", "owner": "sona-linux", "repo": "Sona", "ref": "stable"}}}}) + "\n"


# nix writes the newer lock, or fails; nixos-install does what it is told
# for its first and its second run, and notes which Sona it was given.
STAND_IN = '''#!/usr/bin/env python3
import json, os, subprocess, sys
me, args = os.path.basename(sys.argv[0]), sys.argv[1:]
plan = json.load(open(os.environ["PLAN"]))
def note(**more):
    with open(os.environ["LOG"], "a") as f:
        f.write(json.dumps({"me": me, "args": args} | more) + "\\n")
def go_on(deaf, loud):
    # As Nix does: a program that was started goes on, and says something now
    # and then, or nothing at all. One of the two does not want to end.
    words = ("import signal, sys, time\\n"
             "signal.signal(signal.SIGTERM, signal.SIG_IGN if sys.argv[1] == 'deaf' else signal.SIG_DFL)\\n"
             "while True:\\n    time.sleep(0.2)\\n    sys.argv[2] == 'loud' and print('still here', flush=True)")
    child = subprocess.Popen([sys.executable, "-c", words, deaf, loud])
    note(running=[os.getpid(), child.pid])
    child.wait()
if me == "nix":
    note()
    if plan["slow"] in args:
        go_on("deaf", "")
    if "gc" in args and plan["full"] == "for now":
        os.chmod(os.environ["ETC"], 0o755)
    if "lock" in args:
        folder = [a for a in args if a.startswith("path:")][0][5:]
        if plan["lock"] is None:
            sys.exit("error: unable to download that")
        open(os.path.join(folder, "flake.lock"), "w").write(plan["lock"])
    sys.exit(0)
runs = [l for l in open(os.environ["LOG"]) if '"nixos-install"' in l] if os.path.exists(os.environ["LOG"]) else []
etc = os.environ["ETC"]
note(lock=open(os.path.join(etc, "flake.lock")).read(), links=sorted(os.listdir(os.environ["PROFILES"])),
     pins=open(os.path.join(etc, "sona-app-pins.json")).read() if "sona-app-pins.json" in os.listdir(etc) else None)
n = len(runs) + 1
link = os.path.join(os.environ["PROFILES"], f"system-{n}-link")
if not os.path.lexists(link):
    os.symlink("/nix/store/made-by-run-%d" % n, link)
print("building the flake...", flush=True)
print(plan["messages"], end="", flush=True)
if plan["full"] and n == 1:
    os.chmod(etc, 0o555)
if plan["goes on"]:
    go_on(*plan["goes on"])
if plan["leaves"]:
    subprocess.Popen(["sleep", "20"])
sys.exit(plan["install"][n - 1])
'''


def begin(discs, made, install, commit=NEW, more=("--flake", ETC + "#sona"), pins=None, full=False, messages=b"",
          leaves=False, no_room=None, goes_on=None, slow=None):
    """Starts one installation. DISCS: the flake.lock on the disc; MADE: the
    one Nix writes; INSTALL: the exit status of each nixos-install; PINS: the
    list of app versions; FULL: from the full disc; MESSAGES: what Nix
    writes; LEAVES: a program goes on after it; NO_ROOM: the first try leaves
    the new disk full, "for now" (until it is cleared away) or "for good";
    GOES_ON: it runs until it is stopped ("deaf" or not, "loud" or not);
    SLOW: the command of Nix ("lock" or "gc") that does so."""
    if os.path.isdir(ETC):
        os.chmod(ETC, 0o755)
    shutil.rmtree(ROOT, ignore_errors=True)
    if os.path.exists(LOG):
        os.remove(LOG)
    os.makedirs(ETC)
    os.makedirs(PROFILES)
    os.symlink("/nix/store/channel", os.path.join(PROFILES, "per-user"))
    with open(os.path.join(ETC, "flake.nix"), "w") as f:
        f.write("{ }\n")
    with open(os.path.join(ETC, "secret.nix"), "w") as f:
        f.write("a password\n")
    with open(os.path.join(ETC, "flake.lock"), "w") as f:
        f.write(discs)
    with open(os.path.join(SCRATCH, "plan"), "w") as f:
        json.dump({"lock": made, "install": install, "messages": messages.decode(), "leaves": leaves,
                   "full": no_room, "goes on": goes_on, "slow": slow}, f)
    GitHub.commit, GitHub.pins, GitHub.asked = commit, pins, []
    return subprocess.Popen([sys.executable, PROGRAM, "--no-root-passwd", "--root", ROOT, "--log-format",
                             "internal-json", *more], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env=os.environ | {"PATH": BIN + os.pathsep + os.environ["PATH"], "LOG": LOG, "ETC": ETC,
                                              "PROFILES": PROFILES, "PLAN": os.path.join(SCRATCH, "plan"),
                                              "SONA_GITHUB": f"http://127.0.0.1:{server.server_port}",
                                              "SONA_GITHUB_FILES": f"http://127.0.0.1:{server.server_port}",
                                              "SONA_FULL_DISC": SCRATCH if full else os.path.join(SCRATCH, "none"),
                                              "SONA_INSTALL_WORK": os.path.join(SCRATCH, "work"),
                                              "SONA_STOP_WAIT": "1"})


def called():
    if not os.path.exists(LOG):
        return []
    with open(LOG) as f:
        return [json.loads(line) for line in f]


def run(*args, **more):
    """One installation: its exit status, what it said, and what was called."""
    running = begin(*args, **more)
    done = subprocess.CompletedProcess(running.args, 0, *running.communicate(timeout=60))
    done.returncode = running.returncode
    calls = called()
    said = [line.split("SONA-SAY: ")[1] for line in done.stdout.splitlines() if "SONA-SAY: " in line]
    return done, said, calls, [c for c in calls if c["me"] == "nixos-install"]


def nix(**message):
    """A message as Nix writes it."""
    return b"@nix " + json.dumps(message, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def settings():
    """The new computer's flake.lock and list of app versions, afterwards."""
    found = []
    for name in ("flake.lock", "sona-app-pins.json"):
        path = os.path.join(ETC, name)
        found.append(open(path).read() if os.path.exists(path) else None)
    return found


os.makedirs(BIN)
for name in ("nix", "nixos-install"):
    with open(os.path.join(BIN, name), "w") as f:
        f.write(STAND_IN.replace("/usr/bin/env python3", sys.executable))
    os.chmod(os.path.join(BIN, name), 0o755)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
threading.Thread(target=server.serve_forever, daemon=True).start()
DISC, NEWEST = lock(OLD, DECEMBER_1, "path"), lock(NEW, DECEMBER_21)
PINS = json.dumps({"version": 1, "from": {"rev": "6" * 40, "lastModified": DECEMBER_21 + 86400}, "inputs": {}}, indent=2)

print("A newer Sona is out:")
done, said, calls, installs = run(DISC, NEWEST, [0], pins=PINS)
check("the newer one is installed", done.returncode == 0 and [c["lock"] for c in installs] == [NEWEST], done.stderr)
check("with the newest list of app versions, to the letter", installs[0]["pins"] == PINS, installs[0]["pins"])
check("and it is said, with both dates", said == [
    "A newer Sona is out, from December 21. It is installed, instead of the one on this disc, from December 1."], said)
check("nixos-install gets its own arguments, and takes parts from the disc without a network too", installs[0]["args"] == [
    "--no-root-passwd", "--root", ROOT, "--log-format", "internal-json", "--flake", ETC + "#sona",
    "--option", "substitute", "true"], installs[0]["args"])
asked = [c["args"] for c in calls if c["me"] == "nix"]
check("Nix is asked once, for exactly the commit GitHub named", len(asked) == 1
      and asked[0][-3:] == ["--override-input", "sona", "github:sona-linux/Sona/" + NEW], asked)
check("in a folder without the new computer's settings", sorted(
    os.listdir(os.path.join(SCRATCH, "work"))) == ["flake.lock", "flake.nix"])
check("GitHub is asked twice, and not its API", GitHub.asked == [
    "/sona-linux/Sona.git/info/refs?service=git-upload-pack", f"/sona-linux/Sona/{LIST}/app-pins.json"], GitHub.asked)
for what, pins in (("no list", None), ("nonsense", "not a list"), ("a list of another kind", PINS.replace(
        '"version": 1', '"version": 2')), ("a list without a time", '{"version": 1}'), ("half a list", "cut")):
    done, said, calls, installs = run(DISC, NEWEST, [0], pins=pins)
    check(f"{what}: the newer Sona is installed without one", done.returncode == 0 and len(said) == 1
          and [(c["lock"], c["pins"]) for c in installs] == [(NEWEST, None)], (done.stdout + done.stderr)[-600:])

print("The disc's Sona is as new, or newer:")
done, said, calls, installs = run(lock(NEW, DECEMBER_21), None, [0], pins=PINS)
check("the same commit: Nix is not even asked", done.returncode == 0 and len(calls) == 1 and not said, calls)
check("but its apps are the newest", installs[0]["pins"] == PINS)
newer_disc = lock(OLD, DECEMBER_21 + 1, "path")
done, said, calls, installs = run(newer_disc, NEWEST, [0], pins=PINS)
check("a disc made after the weekly Sona keeps its own", done.returncode == 0
      and [c["lock"] for c in installs] == [newer_disc] and not said, said)
check("and its apps are the newest too", installs[0]["pins"] == PINS)

print("The newest can't be looked up:")
for what, commit, made in (("GitHub does not answer", None, NEWEST), ("Nix can't fetch it", NEW, None),
                           ("Nix brings another commit", NEW, lock("3" * 40, DECEMBER_21)),
                           ("Nix writes nonsense", NEW, "not a lock")):
    done, said, calls, installs = run(DISC, made, [0], commit, pins=PINS)
    check(f"{what}: the disc's is installed, and it is said", done.returncode == 0
          and [(c["lock"], c["pins"]) for c in installs] == [(DISC, None)] and said == [
              "The newest Sona could not be looked up, so the one on this disc, from December 1, is installed. "
              "Its first update brings what is newer."], (done.stdout + done.stderr)[-600:])

print("The newest can't be installed:")
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS)
check("the disc's is installed after it", done.returncode == 0
      and [(c["lock"], c["pins"]) for c in installs] == [(NEWEST, PINS), (DISC, None)])
check("its lock is back, to the letter, and the list is gone", settings() == [DISC, None], settings())
check("both are said", len(said) == 2 and said[1] == "The newest Sona could not be installed. Now the one on this "
      "disc is tried. Its first update brings what is newer.", said)
check("the installer counts its percentages anew", done.stdout.splitlines().count("SONA-AGAIN") == 1)
check("what the first try left is gone before the second", "system-1-link" not in installs[1]["links"]
      and "per-user" in installs[1]["links"], installs[1]["links"])
check("and its room is given back", any(c["args"][-4:] == ["store", "gc", "--store", ROOT] for c in calls), calls)
done, said, calls, installs = run(DISC, NEWEST, [1, 4])
check("when neither can be installed, that is the answer", done.returncode == 4 and len(installs) == 2)
done, said, calls, installs = run(newer_disc, NEWEST, [1, 0], pins=PINS)
check("the same when only the apps were newer", done.returncode == 0 and settings() == [newer_disc, None]
      and [(c["lock"], c["pins"]) for c in installs] == [(newer_disc, PINS), (newer_disc, None)], installs)
check("and it says that it was the apps", said == ["The newest versions of the apps could not be installed. Now the "
      "ones on this disc are tried. The first update brings what is newer."], said)

print("The new disk is full after the first try:")
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, no_room="for now")
check("it is cleared away first, and then the disc's Sona is put back and installed", done.returncode == 0
      and [(c["lock"], c["pins"]) for c in installs] == [(NEWEST, PINS), (DISC, None)], done.stdout + done.stderr)
done, said, calls, installs = run(DISC, NEWEST, [6, 0], pins=PINS, no_room="for good")
check("when even that does not help, it ends as the first try did", done.returncode == 6 and len(installs) == 1
      and "Traceback" not in done.stderr, done.stdout + done.stderr)
check("and no file is empty, or half there", settings() == [NEWEST, PINS] and sorted(os.listdir(ETC)) == [
    "flake.lock", "flake.nix", "secret.nix", "sona-app-pins.json"], os.listdir(ETC))

print("Why it failed:")
done, said, calls, installs = run(DISC, None, [5], messages=nix(action="msg", level=0, msg="error: no room"))
check("what went wrong while looking for the newest Sona is not taken for the reason", [
    line for line in (done.stdout + done.stderr).splitlines() if line.startswith("error:")] == ["error: no room"]
      and "sona-nixos-install: error: unable to download that" in done.stdout, done.stdout + done.stderr)

print("The installer is gone, or stops it:")


def alive(numbers):
    """Those of these programs that still run."""
    return [n for n in numbers if os.path.exists(f"/proc/{n}") and "\nState:\tZ" not in open(f"/proc/{n}/status").read()]


def stopped(how, *args, **more):
    """An installation that is stopped while a program goes on: the two that
    ran, those of them that still do, its exit status, and how many times
    nixos-install was called."""
    running = begin(*args, pins=PINS, **more)
    while not (programs := [n for c in called() for n in c.get("running", [])]):
        time.sleep(0.05)
    both = alive(programs)
    if how == "is gone":
        running.stdout.close()
        running.stderr.close()
    else:
        running.send_signal(signal.SIGTERM)
    try:
        status = running.wait(timeout=20)
    except subprocess.TimeoutExpired:
        running.kill()
        status = "it did not end"
    left = alive(programs)
    for n in left:
        os.kill(n, signal.SIGKILL)
    return both, left, status, len([c for c in called() if c["me"] == "nixos-install" and "lock" in c])


for what, installs, more in (("Nix is quiet", [0], {"goes_on": ["", ""]}), ("Nix is loud", [0], {"goes_on": ["", "loud"]}),
                             ("Nix is deaf", [0], {"goes_on": ["deaf", ""]}), ("Nix is deaf and loud", [0], {"goes_on": ["deaf", "loud"]}),
                             ("the newest Sona is being looked up", [0], {"slow": "lock"}),
                             ("the first try is being cleared away", [1, 0], {"slow": "gc"})):
    for how in "is gone", "stops it":
        both, left, status, times = stopped(how, DISC, NEWEST, installs, **more)
        check(f"the installer {how}, and {what}: nothing goes on", len(both) == 2 and not left
              and status == (1 if how == "is gone" else 143) and times == (0 if more.get("slow") == "lock" else 1),
              (both, left, status, times))

print("The full disc:")
done, said, calls, installs = run(DISC, NEWEST, [0], pins=PINS, full=True)
check("installs what it carries, without asking anyone", done.returncode == 0 and not GitHub.asked
      and len(calls) == 1 and settings() == [DISC, None], calls)
check("and says so", said == ["This disc carries all of Sona. It is installed as it is here, from December 1. "
                              "Its first update brings what is newer."], said)

print("Nothing else changes:")
done, said, calls, installs = run(newer_disc, NEWEST, [3])
check("an installation that fails with the disc's Sona is not tried twice", done.returncode == 3
      and len(installs) == 1 and "SONA-AGAIN" not in done.stdout)
done, said, calls, installs = run(DISC, NEWEST, [0], more=())
check("without a flake nothing is looked up", done.returncode == 0 and len(calls) == 1 and not GitHub.asked)
done, said, calls, installs = run("{}", NEWEST, [0])
check("a lock it can't read is left alone", done.returncode == 0 and [c["lock"] for c in installs] == ["{}"])

spec = importlib.util.spec_from_file_location("newest", PROGRAM)
newest = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(newest)
started, popen = [], subprocess.Popen


def told_meanwhile(*args, **more):
    started.append(popen(*args, **more))
    os.kill(os.getpid(), signal.SIGTERM)
    return started[0]


subprocess.Popen, ended = told_meanwhile, None
try:
    newest.run(["sleep", "60"], lambda running: running.wait())
except SystemExit as end:
    ended = end.code
finally:
    subprocess.Popen = popen
check("told to stop in the moment in which a program starts, it ends that too",
      ended == 128 + signal.SIGTERM and started[0].poll() is not None, (ended, started[0].poll()))

print("How far it is:")
GB = 1_000_000_000


def result(number, kind, *fields):
    return nix(action="result", id=number, type=kind, fields=fields)


def copy(number, name, size, end=True, steps=4):
    """A package that is copied: its bytes in STEPS steps, and its END."""
    return (nix(action="start", id=number, level=3, parent=0, type=100, fields=[name, "the disc", "local"],
                text=f"copying path '{name}' from 'the disc'")
            + b"".join(result(number, 105, size * n // steps, size, 0, 0) for n in range(steps + 1))
            + (nix(action="stop", id=number) if end else b""))


def share(done):
    return round(done, 3)


# Nix works the system out: it copies the sources, one after the other.
START = (nix(action="start", id=1, level=0, parent=0, type=102, text="") + nix(
    action="start", id=2, level=0, parent=0, type=104, text="") + result(1, 106, 100, 2 * GB))
SOURCES = copy(10, "nixpkgs", 1_700_000_000) + copy(11, "Sona", 1_000_000_000)
# Then the system itself: 20 GB, of which the last package is half.
SYSTEM = result(1, 106, 100, 20 * GB + 2_700_000_000) + result(2, 105, 0, 500, 0, 0)
SMALL = b"".join(copy(100 + n, f"small-{n}", 100_000_000) for n in range(100))
count = newest.Nix()
shown = count.read(START + SOURCES)
check("working out the system is the first part", share(count.done) == share(count.PLAN), count.done)
check("what a person can read is shown", shown == ["copying path 'nixpkgs' from 'the disc'",
                                                   "copying path 'Sona' from 'the disc'"], shown)
count.read(SYSTEM)
check("the size of the system does not turn it back", share(count.done) == share(count.PLAN), count.done)
count.read(SMALL)
half = share(count.PLAN + count.COPYING / 2)
check("a hundred packages of a hundred and one, but half of the bytes: half of the copying",
      share(count.done) == half, count.done)
count.read(result(2, 105, 250, 500, 0, 0))
check("half of the builds, the small ones, count little", share(count.done - half) == 0.025, count.done)
count.read(copy(300, "large", 10 * GB, end=False))
count.read(result(2, 105, 400, 1000, 0, 0))
check("more builds than it knew of do not turn it back", share(count.done) == share(0.8 + 0.2 / 8), count.done)
count.read(nix(action="stop", id=300) + result(2, 105, 1000, 1000, 0, 0))
check("it is never all done before nixos-install ends", count.done == 0.99, count.done)

whole, pieces, parts = newest.Nix(), newest.Nix(), (START + SOURCES, SYSTEM, SMALL + copy(300, "large", 10 * GB))
all_at_once, one_by_one, words = [line for part in parts for line in whole.read(part)], [], b"".join(parts)
for at in range(0, len(words), 777):
    one_by_one += pieces.read(words[at:at + 777])
check("it does not matter where a piece ends", one_by_one == all_at_once and len(one_by_one) == 103
      and pieces.done == whole.done == 0.8, (len(one_by_one), pieces.done, whole.done))
odd = newest.Nix()
shown = odd.read(b"plain words\n\n\xff\xfe\n@nix nonsense\n@nix {}\n@nix []\n"
                 + nix(action="msg", level=0, msg="\x1b[31;1merror:\x1b[0m no room\nleft on the disk")
                 + nix(action="msg", level=5, msg="chatter") + nix(action="stop", id=77)
                 + nix(action="start", id=5, level=4, type=101, text="downloading a file")
                 + result(5, 999) + result(1, 106, 100) + result(6, 105) + nix(action="later", id=5))
check("faults are shown without their colours, chatter is not, and strange messages do no harm",
      shown == ["plain words", "\ufffd\ufffd", "error: no room", "left on the disk"] and odd.done == 0, shown)

done, said, calls, installs = run(newer_disc, NEWEST, [0], messages=START + SOURCES)
lines = done.stdout.splitlines()
check("the installer gets plain lines, and none of Nix's messages", [
    line for line in lines if not line.startswith(("SONA-DONE ", "sona-nixos-install: "))] == [
        "building the flake...", "copying path 'nixpkgs' from 'the disc'", "copying path 'Sona' from 'the disc'"], lines)
check("and how far it is", [line for line in lines if line.startswith("SONA-DONE ")] == ["SONA-DONE 0.150"], lines)
done, said, calls, installs = run(newer_disc, NEWEST, [7], messages=nix(action="msg", level=0, msg="error: broken"))
check("why it failed is shown, and its exit status is kept", done.returncode == 7
      and done.stdout.splitlines()[-1] == "error: broken", done.stdout)
began = time.monotonic()
done, said, calls, installs = run(newer_disc, NEWEST, [0], leaves=True)
check("a program that nixos-install leaves behind does not hold it up", done.returncode == 0
      and time.monotonic() - began < 15)

with open(os.path.join(TOP, "installer", "patch-calamares.py"), encoding="utf-8") as f:
    patch = f.read()
check("the installer runs it in place of nixos-install", '"sona-nixos-install"' in patch and '"SONA-AGAIN"' in patch)
check("and takes from it how far it is", '"SONA-DONE "' in patch)
with open(os.path.join(TOP, "mega-iso.nix"), encoding="utf-8") as f, \
        open(os.path.join(TOP, "installer.nix"), encoding="utf-8") as g:
    check("the full disc has the mark that it looks for", "sona.fullDisc = true;" in f.read()
          and 'environment.etc."sona/full-disc" = lib.mkIf config.sona.fullDisc' in g.read())
server.shutdown()
shutil.rmtree(SCRATCH, ignore_errors=True)
if failures:
    sys.exit(f"{len(failures)} failed")
print("A new computer starts with the newest Sona, or with the disc's when that can't be.")

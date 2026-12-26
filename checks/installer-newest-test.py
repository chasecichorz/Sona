#!/usr/bin/env python3
"""checks/installer-newest-test.py [SONA-FOLDER]

A new computer starts with the newest Sona (installer/sona-nixos-install.py).

The program that the install disc runs in place of nixos-install, with a
made-up GitHub on this computer and stand-ins for nix and nixos-install:
which Sona, and which app versions, are installed when newer ones are out,
when the disc's are as new, when GitHub does not answer, when the newest
can't be installed, when the new disk is full, and from the full disc. That
it waits when the internet is gone, and leaves out what can't be downloaded.
That nothing goes on when the installer is gone. And how far it says it is."""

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
REASON = "sona-nixos-install: The reason: "
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


class GitHub(http.server.BaseHTTPRequestHandler):
    """And NixOS's store, in /store, and Sona's, in /sona. STORE and SONA:
    whether that one answers, "y" or "n" for each time that it is asked; from
    then on as the last time. Or a function that says it."""
    commit, pins, store, sona = NEW, None, "y", "y"
    asked = []

    def do_GET(self):
        if self.path.endswith("/nix-cache-info"):
            which = self.path.split("/")[1]
            turns = getattr(GitHub, which)
            if callable(turns):
                turns = turns()
            else:
                setattr(GitHub, which, turns[1:] or turns)
            if turns[0] == "y":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"StoreDir: /nix/store\n")
            return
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
def go_on(deaf, loud, said=""):
    # As Nix does: a program that was started goes on, and says something now
    # and then, or nothing at all. One of the two does not want to end.
    words = ("import signal, sys, time\\n"
             "signal.signal(signal.SIGTERM, signal.SIG_IGN if sys.argv[1] == 'deaf' else signal.SIG_DFL)\\n"
             "while True:\\n    time.sleep(0.2)\\n    sys.argv[2] == 'loud' and print('still here', flush=True)")
    child = subprocess.Popen([sys.executable, "-c", words, deaf, loud])
    note(running=[os.getpid(), child.pid])
    print(said, end="", flush=True)
    child.wait()
if me == "nix":
    note()
    if plan["slow"] in args:
        go_on("deaf", "")
    if "config" in args:
        print("warning: strange words of Nix's\\n" + plan["stores"], flush=True)
    if "gc" in args and plan["full"] == "for now":
        os.chmod(os.environ["ETC"], 0o755)
    if "lock" in args:
        folder = [a for a in args if a.startswith("path:")][0][5:]
        if plan["lock"] is None:
            sys.exit("error: unable to download that")
        open(os.path.join(folder, "flake.lock"), "w").write(plan["lock"])
    sys.exit(0)
runs = [l for l in open(os.environ["LOG"]) if '"nixos-install"' in l and '"lock"' in l] if os.path.exists(os.environ["LOG"]) else []
etc = os.environ["ETC"]
note(lock=open(os.path.join(etc, "flake.lock")).read(), links=sorted(os.listdir(os.environ["PROFILES"])),
     told=dict(line.split(" = ") for line in os.environ.get("NIX_CONFIG", "").splitlines()),
     choice=json.load(open(os.path.join(etc, "sona-programs.json"))) if "sona-programs.json" in os.listdir(etc) else None,
     pins=open(os.path.join(etc, "sona-app-pins.json")).read() if "sona-app-pins.json" in os.listdir(etc) else None)
n = len(runs) + 1
link = os.path.join(os.environ["PROFILES"], f"system-{n}-link")
if not os.path.lexists(link):
    os.symlink("/nix/store/made-by-run-%d" % n, link)
print("building the flake...", flush=True)
if n <= plan["parts"]:      # one more part comes to the new disk
    open(os.path.join(os.path.dirname(os.path.dirname(etc)), "nix/store/part-%d" % n), "w").close()
words = plan["messages"][min(n, len(plan["messages"])) - 1]
if plan["goes on"] and n == 1:
    go_on(*plan["goes on"], words)
print(words, end="", flush=True)
if plan["full"] and n == 1:
    os.chmod(etc, 0o555)
if plan["leaves"]:
    subprocess.Popen(["sleep", "20"])
sys.exit(plan["install"][n - 1])
'''


def begin(discs, made, install, commit=NEW, more=("--flake", ETC + "#sona"), pins=None, full=False, messages=b"",
          leaves=False, no_room=None, goes_on=None, slow=None, store="y", sona="y", minute=0.5, recipes=(),
          choice=None, programs=True, parts=0):
    """Starts one installation. DISCS: the flake.lock on the disc; MADE: the
    one Nix writes; INSTALL: the exit status of each nixos-install; PINS: the
    list of app versions; FULL: from the full disc; MESSAGES: what Nix
    writes, each time or (a list) one after the other; LEAVES: a program goes
    on after it; NO_ROOM: the first try leaves the new disk full, "for now"
    (until it is cleared away) or "for good"; GOES_ON: the first try runs
    until it is stopped ("deaf" or not, "loud" or not); SLOW: the command of
    Nix ("lock" or "gc") that does so; STORE, SONA: GitHub's; RECIPES: those in
    the new computer's store; CHOICE: its programs; PROGRAMS: the disc has the
    list of all that there are; PARTS: so many tries bring a new part each."""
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
    if choice:
        with open(os.path.join(ETC, "sona-programs.json"), "w") as f:
            json.dump(choice, f)
    os.makedirs(os.path.join(ROOT, "nix/store"))
    for path, text in recipes:
        with open(ROOT + path, "w") as f:
            f.write(text)
    with open(os.path.join(SCRATCH, "plan"), "w") as f:
        json.dump({"lock": made, "install": install, "leaves": leaves,
                   "messages": [m.decode() for m in (messages if isinstance(messages, list) else [messages])],
                   "full": no_room, "goes on": goes_on, "slow": slow, "stores": f"{STORE}/ {SONA}", "parts": parts}, f)
    GitHub.commit, GitHub.pins, GitHub.asked, GitHub.store, GitHub.sona = commit, pins, [], store, sona
    return subprocess.Popen([sys.executable, PROGRAM, "--no-root-passwd", "--root", ROOT, "--log-format",
                             "internal-json", *more], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env=os.environ | {"PATH": BIN + os.pathsep + os.environ["PATH"], "LOG": LOG, "ETC": ETC,
                                              "PROFILES": PROFILES, "PLAN": os.path.join(SCRATCH, "plan"),
                                              "SONA_GITHUB": f"http://127.0.0.1:{server.server_port}",
                                              "SONA_GITHUB_FILES": f"http://127.0.0.1:{server.server_port}",
                                              "SONA_NIXOS_STORE": STORE, "SONA_MINUTE": str(minute),
                                              "SONA_PROGRAMS": PROGRAMS if programs else os.path.join(SCRATCH, "none"),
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


def fault(text, level=0):
    """A fault of Nix's, or with LEVEL 1 a warning, with its colours."""
    return nix(action="msg", level=level, msg=f"\x1b[31;1m{'error' if level == 0 else 'warning'}:\x1b[0m {text}")


def recipe(letter, name, *needs, file=False):
    """A recipe of Nix's: its path in the store and its text. It needs the
    other ones; FILE: it is for a file that is downloaded."""
    path = f"/nix/store/{letter * 32}-{name}"
    return path + ".drv", (f'Derive([("out","{path}",{'"r:sha256","5f2b"' if file else '"",""'})],'
                           f'[{",".join(f'("{need}",["out"])' for need, text in needs)}],[],"x86_64-linux","/bin/sh",'
                           f'["-e"],[("name","{name}"),("out","{path}")])')


def failed(first, *others):
    """What Nix says when it can't carry out the FIRST of these recipes, and
    so not the others either."""
    return b"".join(fault(f"Cannot build '\x1b[35;1m{path}\x1b[0m'.\n       Reason: \x1b[31;1m{why}\x1b[0m.\n       "
                          f"Output paths:\n         \x1b[35;1m{path[:-4]}\x1b[0m") for path, why in
                    [(first[0], "builder failed with exit code 1"), *((o[0], "1 dependency failed") for o in others)])


spec = importlib.util.spec_from_file_location("newest", PROGRAM)
newest = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(newest)


def less_at_once(memory=None, cores=None):
    """What it tells Nix to make at the same time, on this computer or on one
    with so many GB of MEMORY and CORES."""
    real = os.sysconf, os.cpu_count
    if memory:
        os.sysconf = lambda name: {"SC_PAGE_SIZE": 4096, "SC_PHYS_PAGES": int(memory * 2**30 / 4096)}[name]
        os.cpu_count = lambda: cores
    newest.TOLD.clear()
    try:
        newest.less_at_once()
    finally:
        os.sysconf, os.cpu_count = real
        del os.environ["NIX_CONFIG"]
    return {name: str(value) for name, value in newest.TOLD.items()}


def alive(numbers):
    """Those of these programs that still run."""
    return [n for n in numbers if os.path.exists(f"/proc/{n}") and "\nState:\tZ" not in open(f"/proc/{n}/status").read()]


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
PROGRAMS = os.path.join(SCRATCH, "programs.json")
with open(PROGRAMS, "w") as f:
    json.dump({"base": "minimal", "programs": [{"id": i, "name": n, "commands": c, "about": ""} for i, n, c in (
        ("sona-mud", "Sona MUD", ["sona-mud"]), ("rs-games", "RS Games", ["rsgames", "rs-games"]),
        ("teamtalk", "TeamTalk", ["teamtalk5", "tt5"]), ("sona-teamtalk-bot", "Sona TeamTalk Bot", []),
        *((f"app-{n}", f"App {n}", []) for n in "abcdef"))]}, f)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
threading.Thread(target=server.serve_forever, daemon=True).start()
STORE, SONA = (f"http://127.0.0.1:{server.server_port}/{which}" for which in ("store", "sona"))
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

print("The connection to the internet is gone:")
GONE = "The connection to the internet is gone. The installation waits for it, and then goes on by itself."
BACK = "The connection is back. The installation goes on."
NEWER = "A newer Sona is out, from December 21. It is installed, instead of the one on this disc, from December 1."
PART = "/nar/12c5ylyq68jz.nar.xz"
EMPTY = "': Server returned nothing (no headers, no data) (52) Empty reply from server"
done, said, calls, installs = run(DISC, NEWEST, [0], pins=PINS, store="nny")
check("before it begins: it waits, and then installs the newest", done.returncode == 0 and said == [GONE, BACK, NEWER]
      and [(c["lock"], c["pins"]) for c in installs] == [(NEWEST, PINS)], (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, store="ynny", messages=[fault(
    f"unable to download '\x1b[35;1m{STORE}{PART}\x1b[0m{EMPTY}"), b""])
check("in the middle: it waits, and goes on with the same", done.returncode == 0 and said == [NEWER, GONE, BACK]
      and [(c["lock"], c["pins"]) for c in installs] == [(NEWEST, PINS)] * 2, (said, installs))
check("without clearing away what is there", "system-1-link" in installs[1]["links"]
      and not any("gc" in c["args"] for c in calls), calls)
check("the installer counts its percentages anew", done.stdout.splitlines().count("SONA-AGAIN") == 1)
SONAS = fault(f"unable to download '{SONA}/8pga4pj15p7y.narinfo': Could not resolve hostname (6)")
# When it has to make many parts itself, it makes less at the same time.
LESS = less_at_once()
MEMORY = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
HALF, QUARTER = (less_at_once(MEMORY / n, os.cpu_count()) for n in (2, 4))
WITHOUT_SONA = {"substituters": f"{STORE}/", **LESS}
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, messages=[SONAS, b""])
check("only for a moment, and it was a file of Sona's own store: it goes on at once", done.returncode == 0
      and said == [NEWER] and [c["told"] for c in installs] == [{}] * 2 and "SONA-AGAIN" in done.stdout, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, sona="nny", messages=[SONAS, b""])
check("only Sona's own server is gone, for a minute: it waits for that one", done.returncode == 0
      and said == [NEWER] and [c["told"] for c in installs] == [{}] * 2, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 0], pins=PINS, sona="n", minute=0.1, messages=[SONAS, SONAS, b""])
check("for longer: it goes on without that one, and says so once", done.returncode == 0 and said == [
    NEWER, "Sona's own server does not answer. This computer now makes the parts from there itself, which takes longer."]
      and [c["told"] for c in installs] == [{}] + [WITHOUT_SONA] * 2, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 1, 0], pins=PINS, messages=[SONAS, SONAS, SONAS, b""], parts=1)
check("Sona's own server answers, but does not give the parts, twice in a row: it goes on without that one, too",
      done.returncode == 0 and len(said) == 2 and said[1].startswith("Sona's own server does not answer.")
      and [c["told"] for c in installs] == [{}] * 3 + [WITHOUT_SONA], (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 1, 0], pins=PINS, messages=[SONAS, SONAS, SONAS, b""], parts=3)
check("but not when there were new parts each time: then it was the connection", done.returncode == 0
      and said == [NEWER] and [c["told"] for c in installs] == [{}] * 4, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 0], pins=PINS, sona="n", store="yyny", minute=0.1, messages=[
    SONAS, fault(f"unable to download '{STORE}{PART}': Timeout (28)"), b""])
check("NixOS's store is always asked", done.returncode == 0 and len(said) == 4 and said[2:] == [GONE, BACK]
      and [c["told"] for c in installs] == [{}] + [WITHOUT_SONA] * 2, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 0], pins=PINS, minute=0.03, sona=lambda: "yn"[len(
    [c for c in called() if c["me"] == "nixos-install"]) < 2], messages=[
    SONAS, fault(f"unable to download '{STORE}{PART}': Timeout (28)"), b""])
check("and Sona's too, once it answers again", done.returncode == 0 and len(said) == 2
      and [c["told"] for c in installs] == [{}, WITHOUT_SONA, LESS], (said, installs))
for memory, cores, parts, processes in ((3.8, 4, 1, 1), (5.8, 6, 1, 2), (7.6, 8, 1, 3), (15.5, 4, 1, 4), (31, 20, 3, 5),
                                        (62, 128, 7, 4), (1.9, 2, 1, 1)):
    got = less_at_once(memory, cores)
    check(f"{memory} GB of memory and {cores} cores: {parts} at the same time, {processes} processes each",
          got == {"max-jobs": str(parts), "cores": str(processes)}, got)
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, store="ynny")
check("the installation fails in some other way while it is gone: the same", done.returncode == 0
      and said == [NEWER, GONE, BACK] and [c["lock"] for c in installs] == [NEWEST] * 2, (said, installs))
began = time.monotonic()
done, said, calls, installs = run(DISC, NEWEST, [0, 0], pins=PINS, store="yny", goes_on=["", "loud"], messages=[fault(
    f"unable to download '{STORE}/nix-cache-info{EMPTY}", level=1), b""])
check("Nix begins to build all of the system itself: it is stopped, and begins again when the internet is back",
      done.returncode == 0 and said == [NEWER, GONE, BACK] and [c["lock"] for c in installs if "lock" in c] == [NEWEST] * 2
      and (programs := [n for c in calls for n in c.get("running", [])]) and not alive(programs) and time.monotonic() - began < 15, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1], pins=PINS, store="yn", minute=0.02)
reasons = [line for line in done.stdout.splitlines() if "The reason: " in line]
check("for good: it ends, and says why", done.returncode == 1 and len(installs) == 1 and said[:2] == [NEWER, GONE]
      and reasons == [REASON + "There is no connection to the internet any more, and not everything was downloaded."]
      and done.stdout.splitlines()[-1] == reasons[0], done.stdout)
check("and meanwhile that it still waits", len(said) > 3 and all(
    line == "Still no connection to the internet. Minutes so far: 0." for line in said[2:]), said)
done, said, calls, installs = run(DISC, NEWEST, [1], pins=PINS, store="n", minute=0.02)
check("from the beginning, and for good: the same, after one hour and not two", done.returncode == 1 and not installs
      and said.count(GONE) == 1 and done.stdout.splitlines()[-1] == reasons[0], done.stdout)
BAD = fault(f"unable to download '{STORE}{PART}': HTTP error 503")
done, said, calls, installs = run(DISC, NEWEST, [1] * 30, pins=PINS, messages=BAD)
check("again and again: at some time it is enough, and the disc's Sona has as many tries", done.returncode == 1
      and [c["lock"] for c in installs] == [NEWEST] * 11 + [DISC] * 11
      and "The newest Sona could not be installed." in said[1], (said, len(installs)))
done, said, calls, installs = run(DISC, NEWEST, [1] * 15 + [0], pins=PINS, messages=[BAD] * 15 + [b""], parts=15)
check("but tries that brought something new do not count", done.returncode == 0 and len(said) == 1
      and [c["lock"] for c in installs] == [NEWEST] * 16, (said, len(installs)))
done, said, calls, installs = run(DISC, NEWEST, [0], full=True, store="n", messages=fault(
    f"unable to download '{STORE}/nix-cache-info{EMPTY}", level=1))
check("the full disc does without it", done.returncode == 0 and len(installs) == 1 and GONE not in said, said)
done, said, calls, installs = run(DISC, NEWEST, [1], full=True, store="n")
check("also when it fails", done.returncode == 1 and len(installs) == 1 and GONE not in said, said)

print("A program can't be downloaded:")
FILE = recipe("a", "source", file=True)
STEAM = recipe("b", "steam-audio-4.8.1", FILE)
MUD = recipe("c", "sona-mud-1.0", STEAM)
ZIP = recipe("d", "rsgames-2.3.zip", file=True)
RS = recipe("f", "rsgames-2.3", ZIP)
TT_FILE = recipe("g", "tt5sdk.7z", file=True)
TEAMTALK, BOT = recipe("h", "teamtalk-5.19.1", TT_FILE), recipe("i", "sona-teamtalk-bot-1.4", TT_FILE)
PATH = recipe("j", "system-path", MUD, RS, TEAMTALK, BOT)
SYSTEM = recipe("k", "nixos-system-sona-26.11.20261223", PATH)
ALL = (FILE, STEAM, MUD, ZIP, RS, TT_FILE, TEAMTALK, BOT, PATH, SYSTEM)
WISH = {"base": "full", "removed": ["evolution"], "added": []}


def without(*programs):
    return WISH | {"removed": ["evolution", *programs]}


MUD_FAILS = failed(FILE, STEAM, MUD, PATH, SYSTEM)
done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, recipes=ALL, choice=WISH, messages=[MUD_FAILS, b""])
check("only once, as when the connection was gone for a moment: nothing is left out", done.returncode == 0
      and said == [NEWER] and [(c["lock"], c["choice"]) for c in installs] == [(NEWEST, WISH)] * 2, (said, installs))
done, said, calls, installs = run(DISC, NEWEST, [1, 1, 0], pins=PINS, recipes=ALL, choice=WISH, messages=[MUD_FAILS] * 2 + [b""])
check("twice: Sona is installed without it", done.returncode == 0 and [(c["lock"], c["pins"], c["choice"]) for c in installs]
      == [(NEWEST, PINS, WISH)] * 2 + [(NEWEST, PINS, without("sona-mud"))], installs)
check("and says so, at once and at the end", said == [
    NEWER, "Sona MUD could not be downloaded just now. Sona is installed without it. You can add it later in Sona "
    "Manager, Installed Programs.", "Not installed, because the download failed: Sona MUD. Sona Manager, Installed "
    "Programs, adds what is missing."], said)
check("the installer counts its percentages anew", done.stdout.splitlines().count("SONA-AGAIN") == 2)
TT_FAILS, RS_FAILS = failed(TT_FILE, TEAMTALK, BOT, PATH, SYSTEM), failed(ZIP, RS, PATH, SYSTEM)
done, said, calls, installs = run(DISC, NEWEST, [1] * 4 + [0], pins=PINS, recipes=ALL, messages=[
    TT_FAILS, RS_FAILS, TT_FAILS, RS_FAILS, b""])
check("a file that two programs need, and another one", done.returncode == 0 and [c["choice"] for c in installs] == [
    None] * 3 + [{"base": "full", "removed": ["teamtalk", "sona-teamtalk-bot"]},
                 {"base": "full", "removed": ["teamtalk", "sona-teamtalk-bot", "rs-games"]}], installs)
check("all are named", said[1].startswith("TeamTalk and Sona TeamTalk Bot could not be downloaded just now. Sona is "
      "installed without them. You can add them later") and said[2].startswith("RS Games could not") and said[3]
      == "Not installed, because the download failed: TeamTalk, Sona TeamTalk Bot and RS Games. Sona Manager, "
      "Installed Programs, adds what is missing.", said)
for choice in (WISH, None):
    done, said, calls, installs = run(DISC, NEWEST, [1, 1, 1, 0], pins=PINS, recipes=ALL, choice=choice, messages=[MUD_FAILS] * 3 + [b""])
    less = without("sona-mud") if choice else {"base": "full", "removed": ["sona-mud"]}
    check("it is needed all the same: then the disc's Sona is tried, with all of its programs", done.returncode == 0
          and [(c["lock"], c["choice"]) for c in installs] == [(NEWEST, choice)] * 2 + [(NEWEST, less), (DISC, choice)]
          and len(said) == 3 and said[2].startswith("The newest Sona could not be installed."), (said, installs))
BIG = [recipe(letter, f"app-{letter}-1", FILE) for letter in "abcdf"]
for what, messages, more in (
        ("something could not be built", failed(MUD, PATH, SYSTEM), {}),
        ("a file that is a part of no program", failed(FILE, STEAM, PATH, SYSTEM), {}),
        ("a file that half of all programs need", failed(FILE, *BIG, STEAM, MUD, PATH, SYSTEM), {"recipes": (*ALL, *BIG)}),
        ("a recipe that is not there", MUD_FAILS, {"recipes": ()}),
        ("a disc without the list of programs", MUD_FAILS, {"programs": False})):
    done, said, calls, installs = run(DISC, NEWEST, [1, 0], pins=PINS, choice=WISH, messages=[messages, b""],
                                      **{"recipes": ALL} | more)
    check(f"{what}: then nothing is left out, and the disc's Sona is tried", done.returncode == 0 and len(said) == 2
          and [(c["lock"], c["choice"]) for c in installs] == [(NEWEST, WISH), (DISC, WISH)], (said, installs))

print("The memory is full, and the kernel ends Nix:")
FULL = "The memory of this computer was full. The installation goes on, and does less at the same time."
done, said, calls, installs = run(DISC, NEWEST, [137, 137, 137, 0], pins=PINS)
check("it goes on with the same, and does less at the same time, and less again", done.returncode == 0
      and said == [NEWER] + [FULL] * 3 and [(c["lock"], c["told"]) for c in installs] == [
          (NEWEST, {}), (NEWEST, LESS), (NEWEST, HALF), (NEWEST, QUARTER)], (said, installs))
check("the installer counts its percentages anew each time", done.stdout.splitlines().count("SONA-AGAIN") == 3)
check("what is made by then is kept", "system-1-link" in installs[2]["links"] and not any("gc" in c["args"] for c in calls))
done, said, calls, installs = run(DISC, NEWEST, [137] * 9, pins=PINS)
check("again and again: it ends, and says why", done.returncode == 137 and len(installs) == 4
      and done.stdout.splitlines()[-1] == REASON + "The memory of this computer was full.", (done.returncode, said))

print("Why it failed:")
for what, messages, reason in (
        ("a download", failed(FILE, STEAM, PATH, SYSTEM), "A file for steam-audio-4.8.1 could not be downloaded."),
        ("a download that nothing is known of", failed(FILE), "A file for source could not be downloaded."),
        ("a build", failed(STEAM, MUD, PATH, SYSTEM), "steam-audio-4.8.1 could not be made.")):
    done, said, calls, installs = run(newer_disc, NEWEST, [1], recipes=ALL, messages=messages)
    check(what + ", in words, at the end", done.returncode == 1 and done.stdout.splitlines()[-1] == REASON + reason,
          done.stdout[-300:])
done, said, calls, installs = run(DISC, None, [5], messages=nix(action="msg", level=0, msg="error: no room"))
check("what went wrong while looking for the newest Sona is not taken for the reason", [
    line for line in (done.stdout + done.stderr).splitlines() if line.startswith("error:")] == ["error: no room"]
      and "sona-nixos-install: error: unable to download that" in done.stdout, done.stdout + done.stderr)

print("The installer is gone, or stops it:")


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

print("What it takes for a lost connection:")
for what, lost, *messages in (
        ("a file of a store, for the last time", True, fault(f"unable to download 'https://x.org{PART}': Timeout (28)")),
        ("a store's list", True, fault("unable to download 'https://x.org/abc.narinfo': Could not resolve hostname (6)")),
        ("with an answer that makes no sense", True, fault(
            "unable to download 'https://x.org/abc.narinfo': HTTP error 502\n\nresponse body:\n\n<html>")),
        ("NixOS's store itself", True, fault(f"unable to download '{newest.STORE}/nix-cache-info': Timeout (28)", 1)),
        ("not a file that is tried again", False, fault(
            f"unable to download 'https://x.org{PART}': Timeout (28); retrying in 84 ms (attempt 1/5)", 1),
         fault(f"unable to download 'https://x.org{PART}': (18); retrying from offset 5 in 84 ms (attempt 1/5)", 1)),
        ("also after an answer that makes no sense", False, fault(
            "unable to download 'https://x.org/abc.narinfo': HTTP error 502\n\nresponse body:\n\n<html>\n; retrying in "
            "84 ms (attempt 1/5)", 1)),
        ("not another store, which Nix can do without", False, fault(
            "unable to download 'https://x.org/nix-cache-info': Timeout (28)", 1)),
        ("not a file from somewhere else", False, fault("unable to download 'https://x.org/nar.tar.gz': Timeout (28)")),
        ("nor another fault", False, fault("no room"), nix(action="msg", level=0), b"unable to download 'x/nar/y'\n")):
    count = newest.Nix()
    shown = count.read(b"".join(messages))
    check(what, count.lost == (messages[0].split(b"'")[1].decode() if lost else "") and len(count.faults) == len([line for line in shown if line.startswith("error:")]),
          (count.lost, count.faults))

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

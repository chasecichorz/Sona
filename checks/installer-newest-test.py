#!/usr/bin/env python3
"""checks/installer-newest-test.py [SONA-FOLDER]

A new computer starts with the newest Sona (installer/sona-nixos-install.py).

The program that the install disc runs in place of nixos-install, with a
made-up GitHub on this computer and stand-ins for nix and nixos-install:
which Sona, and which app versions, are installed when newer ones are out,
when the disc's are as new, when GitHub does not answer, when the newest
can't be installed, and from the full disc."""

import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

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
import json, os, sys
me, args = os.path.basename(sys.argv[0]), sys.argv[1:]
plan = json.load(open(os.environ["PLAN"]))
def note(**more):
    with open(os.environ["LOG"], "a") as f:
        f.write(json.dumps({"me": me, "args": args} | more) + "\\n")
if me == "nix":
    note()
    if "lock" in args:
        folder = [a for a in args if a.startswith("path:")][0][5:]
        if plan["lock"] is None:
            sys.exit("nix: no such thing")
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
sys.exit(plan["install"][n - 1])
'''


def run(discs, made, install, commit=NEW, more=("--flake", ETC + "#sona"), pins=None, full=False):
    """One installation: its exit status, what it said, and what was called.
    DISCS: the flake.lock on the disc; MADE: the one Nix writes; INSTALL: the
    exit status of each nixos-install; PINS: the list of app versions."""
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
        json.dump({"lock": made, "install": install}, f)
    GitHub.commit, GitHub.pins, GitHub.asked = commit, pins, []
    done = subprocess.run([sys.executable, PROGRAM, "--no-root-passwd", "--root", ROOT, "--log-format",
                           "internal-json", *more], capture_output=True, text=True, timeout=60,
                          env=os.environ | {"PATH": BIN + os.pathsep + os.environ["PATH"], "LOG": LOG, "ETC": ETC,
                                            "PROFILES": PROFILES, "PLAN": os.path.join(SCRATCH, "plan"),
                                            "SONA_GITHUB": f"http://127.0.0.1:{server.server_port}",
                                            "SONA_GITHUB_FILES": f"http://127.0.0.1:{server.server_port}",
                                            "SONA_FULL_DISC": SCRATCH if full else os.path.join(SCRATCH, "none"),
                                            "SONA_INSTALL_WORK": os.path.join(SCRATCH, "work")})
    with open(LOG) as f:
        calls = [json.loads(line) for line in f]
    said = [line.split("SONA-SAY: ")[1] for line in done.stdout.splitlines() if "SONA-SAY: " in line]
    return done, said, calls, [c for c in calls if c["me"] == "nixos-install"]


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
check("nixos-install gets its own arguments, unchanged", installs[0]["args"] == [
    "--no-root-passwd", "--root", ROOT, "--log-format", "internal-json", "--flake", ETC + "#sona"], installs[0]["args"])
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
      "disc is installed. Its first update brings what is newer.", said)
check("the installer counts its percentages anew", done.stdout.splitlines().count("SONA-AGAIN") == 1)
check("what the first try left is gone before the second", "system-1-link" not in installs[1]["links"]
      and "per-user" in installs[1]["links"], installs[1]["links"])
check("and its room is given back", any(c["args"][-4:] == ["store", "gc", "--store", ROOT] for c in calls), calls)
done, said, calls, installs = run(DISC, NEWEST, [1, 4])
check("when neither can be installed, that is the answer", done.returncode == 4 and len(installs) == 2)
done, said, calls, installs = run(newer_disc, NEWEST, [1, 0], pins=PINS)
check("the same when only the apps were newer", done.returncode == 0 and settings() == [newer_disc, None]
      and [(c["lock"], c["pins"]) for c in installs] == [(newer_disc, PINS), (newer_disc, None)], installs)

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

with open(os.path.join(TOP, "installer", "patch-calamares.py"), encoding="utf-8") as f:
    patch = f.read()
check("the installer runs it in place of nixos-install", '"sona-nixos-install"' in patch and '"SONA-AGAIN"' in patch)
with open(os.path.join(TOP, "mega-iso.nix"), encoding="utf-8") as f:
    check("the full disc has the mark that it looks for", 'environment.etc."sona/full-disc"' in f.read())
server.shutdown()
shutil.rmtree(SCRATCH, ignore_errors=True)
if failures:
    sys.exit(f"{len(failures)} failed")
print("A new computer starts with the newest Sona, or with the disc's when that can't be.")

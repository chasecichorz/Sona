# checks/update-track-test.py: weekly or daily updates of Sona (sona track,
# Sona Manager's Updates, Weekly or daily updates), without a virtual machine.
#
#     python3 checks/update-track-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Everything happens in a scratch folder that stands in for /etc/nixos,
# /etc/sona and /var/lib/sona. Nix is a stand-in that "locks" the branch
# flake.nix names from a made-up list of branches; nothing is built or
# downloaded, and the real files are never read or written.
#
# What it proves:
#   - The names: weekly and daily, and the old ones, stable (weekly) and
#     testing (daily); which address is which track. Sona moved to
#     github.com/sona-linux on December 23, 2026: a computer with the old
#     address (github:chasecichorz/Sona) gets the same answers everywhere,
#     and when Sona writes the line it writes the new one; it never
#     writes it for the owner alone.
#   - A plain install that never chose (the bare address, which is main)
#     moves to weekly at its next update, once, and is told so; one that
#     chose daily ("/main") stays on main; the old testing track goes to
#     daily; a computer set up by hand (like Chase's own desktop) is never
#     moved.
#   - When the weekly version is older than the Sona the computer has, the
#     update keeps the newer one, in a flake.lock Nix takes as it is.
#   - When the stable branch can't be had, the update stays on main, and
#     the move is tried again next time.
#   - sona track daily and weekly write the line, keep or update, and put
#     the old flake.nix back when the update fails.
#   - The update check (check_updates) looks at the branch the next update
#     gets, and finds no Sona update while the weekly one is older.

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
import types

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="update-track-test-")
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


loader = importlib.machinery.SourceFileLoader("sona_manager", os.path.join(TOP, "sona-tools", "sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
m.FLAKE_FILE = os.path.join(STATE, "flake")
m.PLAIN_SETUP = ETC + "#sona"
m.LAST_UPDATE = os.path.join(VAR, "last-update")
m.SYSTEM_PROFILE = os.path.join(scratch, "profile-system")
m.on_arch = lambda: False
m.restart_needed = lambda: ""
with open(m.FLAKE_FILE, "w") as f:
    f.write(ETC + "#sona")

# The made-up GitHub: each branch's newest commit and its time.
BRANCHES = {}
nix = {"ran": [], "rebuilds": 0, "rebuild_works": True}


def set_branches(main, stable):
    BRANCHES.clear()
    BRANCHES["main"] = main
    if stable:
        BRANCHES["stable"] = stable
    BRANCHES["testing"] = ("t0", 100)


# Sona's address, at its home since December 23, 2026 (sona-linux) or its
# old one (chasecichorz), which GitHub sends on to the new one.
NEW = "github:sona-linux/Sona"
OLD = "github:chasecichorz/Sona"
OWNERS = re.compile(r"github:(sona-linux|chasecichorz)/Sona(?:/(\w+))?")


def locked_for(url):
    """The flake.lock Nix would write for flake.nix's address, or None if
    that branch isn't there."""
    m_ = OWNERS.fullmatch(url)
    if not m_:
        return None
    owner, ref = m_.group(1), m_.group(2)
    rev, when = BRANCHES.get(ref or "main") or (None, None)
    if rev is None:
        return None
    original = {"owner": owner, "repo": "Sona", "type": "github"}
    if ref:
        original["ref"] = ref
    return {"version": 7, "root": "root", "nodes": {
        "root": {"inputs": {"sona": "sona"}},
        "sona": {"inputs": {"nixpkgs": "nixpkgs"},
                 "locked": {"owner": owner, "repo": "Sona", "type": "github",
                            "rev": rev, "lastModified": when, "narHash": "sha256-" + rev},
                 "original": original},
        "nixpkgs": {"locked": {"type": "github", "owner": "NixOS", "repo": "nixpkgs",
                               "rev": "np-" + rev, "lastModified": when,
                               "narHash": "sha256-np-" + rev},
                    "original": {"type": "github", "owner": "NixOS", "repo": "nixpkgs"}}}}


def fake_update(directory):
    directory = directory.removeprefix("path:")
    with open(os.path.join(directory, "flake.nix")) as f:
        url = m.track_url(f.read())
    lock = locked_for(url)
    if lock is None:
        return False
    with open(os.path.join(directory, "flake.lock"), "w") as f:
        json.dump(lock, f)
    return True


def fake_run_logged(cmd, log, codes=False, timeout=None, env=None):
    nix["ran"].append(cmd)
    ok = True
    if cmd[:3] == ["nix", "flake", "update"]:
        ok = fake_update(cmd[cmd.index("--flake") + 1])
        if not ok:
            log("error: unable to download 'https://api.github.com/repos/sona-linux/"
                "Sona/commits/stable': HTTP error 422")
    return (0 if ok else 1) if codes else ok


def fake_rebuild(log):
    nix["rebuilds"] += 1
    return nix["rebuild_works"]


real_subprocess = subprocess


def fake_subprocess_run(cmd, **kw):
    """check_updates runs "nix flake update" itself, on a copy."""
    if cmd[:3] == ["nix", "flake", "update"]:
        ok = fake_update(cmd[cmd.index("--flake") + 1])
        nix["checked"] = open(os.path.join(cmd[cmd.index("--flake") + 1].removeprefix("path:"),
                                           "flake.nix")).read()
        return types.SimpleNamespace(returncode=0 if ok else 1, stdout="",
                                     stderr="" if ok else "error: HTTP error 422")
    # Anything else (nix flake prefetch for What's new, diff-closures): no answer.
    return types.SimpleNamespace(returncode=1, stdout="", stderr="")


m.run_logged = fake_run_logged
m.rebuild = fake_rebuild
m.subprocess = types.SimpleNamespace(run=fake_subprocess_run,
                                     TimeoutExpired=real_subprocess.TimeoutExpired,
                                     Popen=real_subprocess.Popen, PIPE=real_subprocess.PIPE,
                                     DEVNULL=real_subprocess.DEVNULL)

with open(os.path.join(TOP, "installer", "flake.nix")) as f:
    INSTALLER = f.read().replace("@@username@@", "kim")


def flakes(home):
    """The installer's flake.nix (weekly), the bare address (main, before
    weekly updates) and Chase's desktop (set up by hand), for a computer
    whose flake.nix has the address "home" (NEW, or OLD on a computer
    installed before Sona moved)."""
    inst = INSTALLER.replace(NEW, home)
    bare = inst.replace(f'"{home}/stable"', f'"{home}"')
    chase = bare.replace("modules = [ ./configuration.nix ];",
                         "homeModules.kim = [ ./kim-home.nix ];\n"
                         "      modules = [ ./configuration.nix ./kims-desktop.nix ];")
    return inst, bare, chase


def setup(flake_text, have):
    """/etc/nixos with this flake.nix, and a flake.lock with Sona at the
    commit "have" (rev, time), from the branch flake.nix names."""
    with open(os.path.join(ETC, "flake.nix"), "w") as f:
        f.write(flake_text)
    saved = dict(BRANCHES)
    url = m.track_url(flake_text)
    found = OWNERS.fullmatch(url)
    ref = (found.group(2) if found else None) or "main"
    BRANCHES[ref] = have
    lock = locked_for(url)
    BRANCHES.clear()
    BRANCHES.update(saved)
    with open(os.path.join(ETC, "flake.lock"), "w") as f:
        json.dump(lock, f)
    nix["ran"].clear()
    nix["rebuilds"] = 0
    nix["rebuild_works"] = True
    m.BEFORE = None


def now_url():
    with open(os.path.join(ETC, "flake.nix")) as f:
        return m.track_url(f.read())


def now_lock():
    with open(os.path.join(ETC, "flake.lock")) as f:
        return json.load(f)


def sona_rev():
    return now_lock()["nodes"]["sona"]["locked"]["rev"]


said = []
log = said.append

# ---------- the names ----------

check("weekly is the stable branch, daily is main, at sona-linux",
      m.TRACKS == {"weekly": NEW + "/stable", "daily": NEW + "/main"})
check("the old names: stable means weekly, testing means daily",
      m.TRACK_NAMES["stable"] == "weekly" and m.TRACK_NAMES["testing"] == "daily")
for home in (NEW, OLD):
    check(f"which address is which track ({home})",
          [m.track_of_url(home + u) for u in ("/stable", "/main", "", "/testing")]
          == ["weekly", "daily", "daily", "daily"])
check("anything else is no track",
      [m.track_of_url(u) for u in ("path:/home/kim/sona", "github:someone/Sona/stable",
                                   "github:chasecichorz/Sona-mine", None)] == [None, None, None, None])
check("sona_url reads the old address as the new one, and leaves others alone",
      [m.sona_url(u) for u in (OLD, OLD + "/stable", NEW + "/main", "path:/x", None)]
      == [NEW, NEW + "/stable", NEW + "/main", "path:/x", None])
check("the installer's flake.nix gets the weekly version, from sona-linux",
      m.track_url(INSTALLER) == NEW + "/stable")
with open(os.path.join(TOP, "installer.nix")) as f:
    text = f.read()
    check("the install disc's flake.lock says the stable branch of sona-linux/Sona too",
          'owner = "sona-linux"; repo = "Sona"; ref = "stable";' in text)
for home in (NEW, OLD):
    inst, bare, chase = flakes(home)
    check(f"an installer flake.nix on any track is a plain install ({home})",
          all(m.plain_install(inst.replace("Sona/stable", u))
              for u in ("Sona/stable", "Sona/main", "Sona", "Sona/testing")))
    check(f"a flake.nix with parts of its own (Chase's desktop) is not ({home})",
          not m.plain_install(chase))
check("someone else's Sona is not a plain install",
      not m.plain_install(INSTALLER.replace(NEW, "github:someone/Sona")))


def scenario(home):
    """Every case, on a computer whose flake.nix names Sona as "home".
    A computer from before the move (OLD) is treated the same as a new
    one; whenever Sona writes the line, it writes NEW; it never writes it
    for the owner alone."""
    inst, bare, chase = flakes(home)
    tag = f" ({home})"

    # ---------- which computers move ----------

    check("a plain install that never chose moves to weekly, at sona-linux" + tag,
          (m.due_track_move(bare, True) or ("",))[0]
          == inst.replace(f'"{home}/stable"', f'"{NEW}/stable"'))
    check("one set up by hand is never moved" + tag, m.due_track_move(chase, False) is None)
    check("daily chosen (/main) stays" + tag, m.due_track_move(
        inst.replace("Sona/stable", "Sona/main"), True) is None)
    check("weekly stays weekly" + tag, m.due_track_move(inst, True) is None)
    check("the old testing track goes to daily, not weekly" + tag,
          m.track_url((m.due_track_move(inst.replace("Sona/stable", "Sona/testing"), True)
                       or ("",))[0]) == NEW + "/main")

    # ---------- updates ----------

    # Main is ahead of stable, and the computer has a commit older than
    # both: the first update after a weekly release.
    set_branches(main=("m3", 300), stable=("m2", 200))
    setup(bare, ("m1", 100))
    said.clear()
    result = m.do_update(log)
    check("a plain install that never chose updates onto weekly" + tag,
          now_url() == NEW + "/stable" and sona_rev() == "m2")
    check("and is told so, once, in the result" + tag, result.startswith(m.MOVED_TO_WEEKLY)
          and "Weekly or daily updates" in result)
    check("and the lock says the stable branch" + tag,
          now_lock()["nodes"]["sona"]["original"].get("ref") == "stable")
    said.clear()
    result = m.do_update(log)
    check("the next update says nothing more about it" + tag, m.MOVED_TO_WEEKLY not in result
          and m.MOVED_TO_WEEKLY not in said)

    # A computer already on weekly: it stays as it is, whatever the owner.
    setup(inst, ("m1", 100))
    result = m.do_update(log)
    check("weekly chosen: stays on its own address and gets stable" + tag,
          now_url() == home + "/stable" and sona_rev() == "m2"
          and m.MOVED_TO_WEEKLY not in result and m.update_track() == "weekly")

    # The computer updated on main after the last weekly release: it has
    # a newer Sona than stable.
    set_branches(main=("m4", 400), stable=("m2", 200))
    setup(bare, ("m3", 300))
    said.clear()
    result = m.do_update(log)
    lock = now_lock()
    check("moved to weekly, it keeps its newer Sona" + tag, now_url() == NEW + "/stable"
          and sona_rev() == "m3" and lock["nodes"]["nixpkgs"]["locked"]["rev"] == "np-m3")
    check("in a lock that names the stable branch, so Nix takes it as it is" + tag,
          lock["nodes"]["sona"]["original"] == {"owner": "sona-linux", "repo": "Sona",
                                                 "type": "github", "ref": "stable"})
    check("and says so" + tag, m.HELD_BACK in result and nix["rebuilds"] == 1)
    set_branches(main=("m5", 500), stable=("m4", 400))
    m.do_update(log)
    check("once the weekly version is newer, it gets it" + tag, sona_rev() == "m4")

    # A computer that chose daily stays on main.
    set_branches(main=("m3", 300), stable=("m2", 200))
    setup(inst.replace("Sona/stable", "Sona/main"), ("m1", 100))
    result = m.do_update(log)
    check("daily chosen: stays on main and gets main's newest" + tag,
          now_url() == home + "/main" and sona_rev() == "m3"
          and m.MOVED_TO_WEEKLY not in result)

    # Chase's own desktop: bare address, set up by hand.
    setup(chase, ("m1", 100))
    m.do_update(log)
    check("a computer set up by hand stays on main" + tag, now_url() == home
          and sona_rev() == "m3")

    # The old testing track.
    setup(inst.replace("Sona/stable", "Sona/testing"), ("t0", 100))
    result = m.do_update(log)
    check("the old testing track updates onto daily" + tag,
          now_url() == NEW + "/main" and sona_rev() == "m3"
          and result.startswith(m.MOVED_FROM_TESTING))

    # No stable branch yet (before it is made on GitHub).
    set_branches(main=("m3", 300), stable=None)
    setup(bare, ("m1", 100))
    said.clear()
    result = m.do_update(log)
    check("without a stable branch the update stays on main, and works" + tag,
          now_url() == home and sona_rev() == "m3"
          and nix["rebuilds"] == 1 and m.MOVED_TO_WEEKLY not in result)
    set_branches(main=("m4", 400), stable=("m4", 400))
    m.do_update(log)
    check("and moves at the next update once the branch is there" + tag,
          now_url() == NEW + "/stable" and sona_rev() == "m4")

    # A failed build puts flake.nix back as it was.
    set_branches(main=("m3", 300), stable=("m2", 200))
    setup(bare, ("m1", 100))
    nix["rebuild_works"] = False
    try:
        m.do_update(log)
        check("a failed update says so" + tag, False)
    except RuntimeError:
        check("a failed update leaves the computer where it was" + tag, now_url() == home)

    # ---------- sona track ----------

    set_branches(main=("m3", 300), stable=("m2", 200))
    setup(bare, ("m1", 100))
    result = m.do_track("daily", log)
    check("sona track daily on an older install writes /main, with no update" + tag,
          now_url() == NEW + "/main" and nix["rebuilds"] == 0
          and "will not move it" in result)
    m.do_update(log)
    check("and that computer is never moved to weekly" + tag,
          now_url() == NEW + "/main" and sona_rev() == "m3")
    result = m.do_track("weekly", log)
    check("sona track weekly: the stable branch, keeping the newer Sona it has" + tag,
          now_url() == NEW + "/stable" and sona_rev() == "m3" and m.HELD_BACK in result)
    result = m.do_track("stable", log)
    check("the old name stable is weekly too" + tag, result.startswith("Nothing to change"))
    result = m.do_track("testing", log)
    check("the old name testing is daily, and updates at once" + tag,
          now_url() == NEW + "/main" and sona_rev() == "m3" and nix["rebuilds"] >= 2)
    for want, ref in (("daily", "/main"), ("weekly", "/stable")):
        setup(inst.replace("Sona/stable", "Sona" + ref), ("m1", 100))
        result = m.do_track(want, log)
        check(f"sona track {want} when it is already {want}: nothing to change, nothing "
              "written" + tag, result.startswith("Nothing to change")
              and now_url() == home + ref and nix["rebuilds"] == 0)
    setup(inst.replace("Sona/stable", "Sona/main"), ("m1", 100))
    nix["rebuild_works"] = False
    try:
        m.do_track("weekly", log)
        check("a failed change of track says so" + tag, False)
    except RuntimeError:
        check("a failed change of track puts flake.nix back" + tag, now_url() == home + "/main")

    # ---------- the update check ----------

    set_branches(main=("m3", 300), stable=("m2", 200))
    setup(bare, ("m1", 100))
    changed = m.check_updates()
    check("the check on a computer about to move looks at the stable branch" + tag,
          f'"{NEW}/stable"' in nix["checked"] and "Sona" in " ".join(changed))
    check("and changes nothing itself" + tag, now_url() == home and sona_rev() == "m1")
    setup(inst.replace("Sona/stable", "Sona/main"), ("m1", 100))
    m.check_updates()
    check("the check on daily looks at main" + tag, f'"{home}/main"' in nix["checked"])
    setup(chase, ("m1", 100))
    m.check_updates()
    check("the check on a computer set up by hand looks at main" + tag,
          f'"{home}"' in nix["checked"])
    setup(inst, ("m3", 300))
    check("on weekly with a newer Sona than stable, no update is found" + tag,
          m.check_updates() == [] and f'"{home}/stable"' in nix["checked"])
    set_branches(main=("m3", 300), stable=None)
    setup(bare, ("m1", 100))
    changed = m.check_updates()
    check("without a stable branch, the check looks at main instead" + tag,
          f'"{home}"' in nix["checked"] and "Sona" in " ".join(changed))


for home in (NEW, OLD):
    scenario(home)

# ---------- not Sona's address, and Arch ----------

for bad in ("monthly", "main"):
    try:
        m.do_track(bad, log)
        check(f"sona track {bad} is turned down", False)
    except RuntimeError as e:
        check(f"sona track {bad} is turned down, in words", "sona track daily" in str(e))
for elsewhere in ("path:/home/kim/sona", "github:someone/Sona/stable"):
    setup(INSTALLER.replace(f'"{NEW}/stable"', f'"{elsewhere}"'), ("m1", 100))
    try:
        m.do_track("daily", log)
        check(f"a computer that gets Sona from elsewhere is turned down ({elsewhere})", False)
    except RuntimeError as e:
        check(f"a computer that gets Sona from elsewhere is turned down ({elsewhere})",
              "somewhere else" in str(e) and m.update_track() is None)
m.on_arch = lambda: True
try:
    m.do_track("daily", log)
    check("Arch is turned down", False)
except RuntimeError as e:
    check("Arch is turned down, in words", "Arch" in str(e))
m.on_arch = lambda: False

if failures:
    print(f"\n{len(failures)} failed")
    sys.exit(1)
print("\nall passed")

# checks/desktops-manager-test.py: Sona Manager's side of choosing the
# desktops (desktops.nix; sona-tools/sona, "Desktops").
#
#     python3 checks/desktops-manager-test.py [FOLDER]
#
# Everything happens in a scratch folder that stands in for /etc/nixos,
# /etc/sona and the home folder, and the rebuild is a stand-in that says
# whether it "worked". It proves: a computer from before the choice file
# has the Sona desktop and MATE; adding KDE writes it into
# sona-desktops.json; choosing KDE makes it start for everyone; leaving
# KDE writes the person's own choice; the last desktop can't be removed;
# the Sona desktop stays while there are Sona Kids accounts; removing KDE
# while it starts goes back to the Sona desktop or MATE; i3 is each
# person's own choice like MATE, and so is LinDeck Classic; and a failed
# rebuild leaves the file as it was, also when there was none.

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
scratch = tempfile.mkdtemp(prefix="desktops-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
os.environ.update(HOME=os.path.join(scratch, "home"),
                  XDG_CONFIG_HOME=os.path.join(scratch, "home", ".config"),
                  XDG_CACHE_HOME=os.path.join(scratch, "home", ".cache"),
                  XDG_CURRENT_DESKTOP="Sona")
ETC = os.path.join(scratch, "etc-nixos")
STATE = os.path.join(scratch, "etc-sona")
for d in (ETC, STATE, os.environ["HOME"]):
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

m.DESKTOPS_FILE = os.path.join(ETC, "sona-desktops.json")
m.DESKTOPS_STATE = os.path.join(STATE, "desktops.json")
m.FLAKE_FILE = os.path.join(STATE, "flake")
with open(m.FLAKE_FILE, "w") as f:
    f.write(ETC + "#sona")
m.flake = lambda: ETC + "#sona"
m.on_arch = lambda: False
m.mate_installed = lambda: True
kids = []
m.kids_users = lambda: list(kids)
build_works = [True]


def stand_in_rebuild(log):
    # A build that works makes the system what the file says.
    if build_works[0]:
        with open(m.DESKTOPS_FILE) as f:
            data = json.load(f)
        with open(m.DESKTOPS_STATE, "w") as f:
            json.dump({"installed": data["desktops"],
                       "start": "kde" if data.get("start") == "kde" else "x"}, f)
    return build_works[0]


m.rebuild = stand_in_rebuild
log = lambda line: None


def file_now():
    try:
        with open(m.DESKTOPS_FILE) as f:
            return json.load(f)
    except OSError:
        return None


check("a computer from before the file has the Sona desktop and MATE",
      m.desktops_state() == (["sona", "mate"], "x"))
check("and the Sona desktop starts", m.desktop_choice() == "sona")

build_works[0] = False
try:
    m.do_desktops(*m.desktops_after("add", "kde"), log)
    check("a failed rebuild says so", False)
except RuntimeError:
    check("a failed rebuild says so", True)
check("a failed rebuild leaves no file behind", file_now() is None)
build_works[0] = True

said = m.do_desktops(*m.desktops_after("add", "kde"), log)
check("adding KDE writes it into the file",
      file_now() == {"desktops": ["sona", "mate", "kde"]})
check("adding KDE says what the computer has", "KDE Plasma" in said)
check("adding KDE doesn't make it start", m.desktop_choice() == "sona")

try:
    m.desktops_after("add", "kde")
    check("adding KDE twice is refused", False)
except RuntimeError:
    check("adding KDE twice is refused", True)

m.do_desktops(*m.desktops_after("start", "kde"), log)
check("choosing KDE makes it start for everyone",
      file_now() == {"desktops": ["sona", "mate", "kde"], "start": "kde"}
      and m.desktop_choice() == "kde")

try:
    m.set_desktop_choice("mate")
    said = m.set_desktop_choice("mate")
    check("choosing MATE while KDE starts says KDE still starts", "KDE starts" in said)
except RuntimeError:
    check("choosing MATE while KDE starts says KDE still starts", False)

m.do_desktops(*m.desktops_after("remove", "kde"), log)
check("removing KDE while it starts goes back to the person's choice",
      file_now() == {"desktops": ["sona", "mate"]} and m.desktop_choice() == "mate")

kids.append("conner")
try:
    m.desktops_after("remove", "sona")
    check("the Sona desktop stays while there are Sona Kids accounts", False)
except RuntimeError:
    check("the Sona desktop stays while there are Sona Kids accounts", True)
kids.clear()

m.do_desktops(*m.desktops_after("remove", "sona"), log)
check("the Sona desktop can be removed", file_now() == {"desktops": ["mate"]}
      and m.desktop_choice() == "mate")
try:
    m.desktops_after("remove", "mate")
    check("the last desktop can't be removed", False)
except RuntimeError:
    check("the last desktop can't be removed", True)

m.do_desktops(*m.desktops_after("add", "i3"), log)
m.set_desktop_choice("i3")
check("i3 can be added and chosen for oneself", file_now() == {"desktops": ["mate", "i3"]}
      and m.desktop_choice() == "i3")
os.environ["XDG_CURRENT_DESKTOP"] = "i3"
check("i3 is known when it is running", m.desktop_running() == "i3")
os.environ["XDG_CURRENT_DESKTOP"] = "Sona"
m.do_desktops(*m.desktops_after("remove", "i3"), log)
check("removing i3 goes back to MATE", m.desktop_choice() == "mate")

m.do_desktops(*m.desktops_after("add", "lindeck"), log)
m.set_desktop_choice("lindeck")
check("LinDeck Classic can be added and chosen for oneself",
      file_now() == {"desktops": ["mate", "lindeck"]} and m.desktop_choice() == "lindeck")
os.environ["XDG_CURRENT_DESKTOP"] = "LinDeck"
check("LinDeck Classic is known when it is running", m.desktop_running() == "lindeck")
os.environ["XDG_CURRENT_DESKTOP"] = "Sona"
m.do_desktops(*m.desktops_after("remove", "mate"), log)
check("LinDeck Classic alone starts LinDeck Classic",
      file_now() == {"desktops": ["lindeck"]} and m.desktop_choice() == "lindeck")
m.do_desktops(*m.desktops_after("add", "mate"), log)
m.do_desktops(*m.desktops_after("remove", "lindeck"), log)
check("removing LinDeck Classic goes back to MATE", m.desktop_choice() == "mate")

m.do_desktops(["kde"], "x", log)
check("KDE alone starts KDE", file_now() == {"desktops": ["kde"], "start": "kde"}
      and m.desktop_choice() == "kde")

build_works[0] = False
before = file_now()
try:
    m.do_desktops(*m.desktops_after("add", "sona"), log)
except RuntimeError:
    pass
check("a failed rebuild puts the file back as it was", file_now() == before)

if failures:
    print(f"{len(failures)} failed.")
    sys.exit(1)
print("All desktop choices work.")

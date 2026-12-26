# checks/newest-programs-test.py: the list of programs that people get in
# their newest version (tools/newest-programs.py, newest-programs.json).
#
#     python3 checks/newest-programs-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only:
# NixOS's branches, its store and the starting of programs are stand-ins, and
# everything is written in a scratch folder.
#
# What it proves:
#   - Only what is newer, ready-built and a program gets on the list; nothing
#     that Sona is made of or changes, that other programs load into
#     themselves, that NixOS warns of, or that a person keeps back. When a
#     program becomes one of those, it leaves the list.
#   - The recommended programs are started first, and only when they changed.
#     One that does not start is tried twice, holds back no other, and the
#     report says so. One that can't be started here in any version is not
#     blamed on the new one.
#   - Nothing goes back to an older version: what is not ready stays with the
#     release it had, until Sona's own NixOS has caught up, or for 90 days.
#   - A release in which nothing is newer changes nothing.
#   - When something goes wrong half way, the list is as it was. A computer
#     that would get something else than what was looked at is such a case.
#   - The list in Sona is whole, and every name on it is there once.
# (How a computer reads the list: checks/newest-programs-check.nix.)

import atexit
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import types

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="newest-programs-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
failures = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


def real(path):
    with open(os.path.join(TOP, path), encoding="utf-8") as f:
        return f.read()


sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("newest_programs", os.path.join(TOP, "tools", "newest-programs.py"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(m)
Said = m.refresh.Said

# ----- the list in Sona -----

listed = json.loads(real("newest-programs.json"))["releases"]
check("each release on Sona's list is one whole commit, with its fingerprint and its day",
      all(re.fullmatch(r"[0-9a-f]{40}", commit) and re.fullmatch(r"sha256-[A-Za-z0-9+/]{43}=", r["narHash"])
          and re.fullmatch(r"\d{4}-\d\d-\d\d", r["of"]) and r["programs"] for commit, r in listed.items()))
names = [name for r in listed.values() for name in r["programs"]]
check("and every program on it is there once", len(names) == len(set(names)),
      ", ".join(sorted({n for n in names if names.count(n) > 1})))
check("with a plain name and a version", all(
    re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_+.-]*", name) and version
    for r in listed.values() for name, version in r["programs"].items()))

# ----- a made-up world -----

A, B, C = "a" * 40, "b" * 40, "c" * 40
DAY = 86400
START = 1798000000


def number(version):
    return [int(x) for x in re.findall(r"\d+", version)]


APP = {"bin": {"x": 1}, "share": {"applications": {"x.desktop": 1}}}


def tree(files):
    if not isinstance(files, dict):
        return {"type": "regular"}
    return {"type": "directory", "entries": {name: tree(f) for name, f in files.items()}}


class World:
    """Sona's own NixOS and the releases of the newest branch, as {name: version};
    what each program is; and what starts."""

    def __init__(self, own, releases, popular=(), start=None):
        self.own, self.releases, self.popular = own, releases, list(popular)
        self.commit = list(releases)[-1]
        self.when = {commit: START + i * DAY for i, commit in enumerate(releases)}
        self.files = {}        # name: what is in it (APP if left out), or None: not in the store
        self.unfree, self.no_command, self.unsafe = set(), set(), set()
        self.pname = {}        # name: what the package calls itself
        self.written = set()   # the recipes that are there
        self.takes = 0         # seconds that each build takes
        self.now = START       # what the clock says
        self.mine = {"parts": [], "changed": [], "readable": []}
        self.fails = {}        # what is built ("start player 2.0"): how often it fails
        self.parts = {}        # "player 2.0": what a computer would have to build of it
        self.built = []        # every build that was asked for
        self.done = set()      # and the ones that worked
        self.other_path = None
        self.start = start or {"about": "", "releases": {}}

    def branch(self, folder):
        return self.own if folder == "own" else self.releases[folder]

    def drv(self, folder, name):
        return f"{name} {self.branch(folder)[name]}"

    def ask(self, folder, what, **args):
        if what == "versions":
            return self.branch(folder)
        if what == "newer":
            a, b = (json.load(open(args[x], encoding="utf-8")) for x in ("here", "there"))
            return [n for n in b if n in a and number(b[n]) > number(a[n])]
        with open(args["file"], encoding="utf-8") as f:
            asked = json.load(f)
        if what == "unsafe":
            return {n: True for n in asked if n in self.unsafe}
        return {n: {"drv": self.drv(folder, n), "outputs": [f"/nix/store/{self.drv(folder, n)}"],
                    "name": self.pname.get(n, n),
                    "command": None if n in self.no_command else "x", "free": n not in self.unfree}
                for n in asked if n in self.branch(folder) and "refused" not in self.branch(folder)[n]}

    def contents(self, paths):
        found = {}
        for path in paths:
            files = self.files.get(path.split("/")[-1].split(" ")[0], APP)
            found[path] = None if files is None else tree(files)
        return found

    def of_sona(self, what, apply="x: x"):
        asked = re.findall(r'"([^"]+)"', apply)
        if what == "mine":
            return self.mine
        now = m.entries(m.read_json(m.LIST))
        version = {n: now[n][0] if n in now else self.own[n] for n in asked}
        if what == "starts":
            return {n: f"start {n} {version[n]}" for n in asked}
        if what == "startsNow":
            return f"start {asked[0]} {self.own[asked[0]]}"
        assert what == "paths", what
        return {n: [f"/nix/store/{n} {self.other_path or version[n]}"] for n in asked}

    def write_recipes(self, folder, names):
        self.written |= {self.drv(folder, name) for name in names}

    def to_build(self, drv):
        assert drv in self.written, drv
        return self.parts.get(drv, 0)

    def build(self, drvs, until):
        drvs, bad = list(drvs), []
        self.built += drvs
        self.now += self.takes
        if self.now > until and self.takes:
            return Said(False, "", "error: stopped after a while")
        for drv in drvs:
            left = self.fails.get(drv, 0)
            if left:
                self.fails[drv] = left - 1
                bad.append(drv)
            else:
                self.done.add(drv)
        return Said(not bad, "", "\n".join(f"error: {d} went wrong" for d in bad))

    def run(self, hours=1, **changes):
        folder = tempfile.mkdtemp(dir=scratch)
        os.makedirs(folder + "/sona-tools")
        os.chdir(folder)
        m.write_json(m.LIST, self.start)
        m.write_json(m.POPULAR, [["", n, n, ""] for n in self.popular])
        stand_ins = {
            "newest_commit": lambda: self.commit, "own_commit": lambda: "own",
            "files_of": lambda c: ("sha256-" + c[:1] * 43 + "=", c, self.when.get(c, START)),
            "ask": self.ask, "of_sona": self.of_sona, "contents": self.contents, "build": self.build,
            "is_built": lambda drv: drv in self.done, "to_build": self.to_build, "write_recipes": self.write_recipes,
            "time": types.SimpleNamespace(time=lambda: self.now), **changes}
        before = {name: getattr(m, name) for name in stand_ins}
        said = io.StringIO()
        try:
            for name, function in stand_ins.items():
                setattr(m, name, function)
            with contextlib.redirect_stdout(said):
                m.run(types.SimpleNamespace(report=folder + "/report", release=None, hours=hours))
        finally:
            for name, function in before.items():
                setattr(m, name, function)
        self.said = said.getvalue()
        self.list = m.read_json(m.LIST)
        self.found = m.entries(self.list)
        for name in ("changed", "body.md", "held.md"):
            setattr(self, name.split(".")[0], m.refresh.read_text(f"{folder}/report/{name}"))
        return self


# ----- what gets on the list -----

w = World(own={"player": "1.0", "same": "1.0", "older": "2.0", "sound": "1.0", "books": "1.0", "nothing": "1.0",
               "game": "1.0", "kernel-tools": "1.0", "bin": "1.0", "coder": "1.0", "secret": "1.0", "chat": "1.0",
               "virtualboxHeadless": "1.0", "kdePackages.video": "1.0", "refused": "1.0", "windowless": "1.0",
               "files": "1.0", "hole": "1.0"},
          releases={A: {"player": "2.0", "same": "1.0", "older": "1.0", "sound": "2.0", "books": "2.0", "nothing": "2.0",
                        "game": "2.0", "kernel-tools": "2.0", "bin": "2.0", "coder": "2.0", "secret": "2.0", "chat": "2.0",
                        "virtualboxHeadless": "2.0", "kdePackages.video": "2.0", "refused": "2.0 refused",
                        "windowless": "2.0", "brand-new": "1.0", "files": "2.0", "hole": "2.0 refused"}})
w.files = {"sound": {"bin": {"x": 1}, "lib": {"lv2": {"x": 1}}}, "nothing": {"lib": {"x": 1}}, "game": None,
           "windowless": {"share": {"applications": {"x.desktop": 1}}}}
w.no_command = {"bin", "windowless"}
w.files["bin"] = {"bin": {"x": 1}}
w.mine = {"parts": ["books", "files-with-extensions"], "changed": ["coder"], "readable": []}
w.unfree, w.unsafe = {"secret"}, {"hole"}
w.run()
check("what is newer, ready-built and a program gets on the list, also one in a group, and one without a command",
      {n: v for n, (v, _) in w.found.items()}
      == {"player": "2.0", "kernel-tools": "2.0", "chat": "2.0", "kdePackages.video": "2.0", "windowless": "2.0"}, w.found)
check("from that release, with its fingerprint and its day",
      list(w.list["releases"]) == [A] and w.list["releases"][A]["narHash"] == "sha256-" + "a" * 43 + "="
      and w.list["releases"][A]["of"] == m.refresh.day(START))
check("and the report says that the list changed", w.changed == "yes\n" and "player" in w.body and not w.held)


def why(name, world=w):
    """The reason of the tool for one that is not on the list."""
    before = {n: getattr(m, n) for n in ("ask", "of_sona", "contents")}
    try:
        for n in before:
            setattr(m, n, getattr(world, n))
        return m.Newest("own", world.commit).why.get(name, "")
    finally:
        for n, function in before.items():
            setattr(m, n, function)


for name, words in {
        "sound": "load parts of it", "nothing": "no menu entry", "bin": "no menu entry", "game": "ready-built",
        "books": "Sona itself has it", "coder": "its own way", "secret": "does not recommend it",
        "virtualboxHeadless": "kernel modules", "files": "Sona itself has it", "refused": "does not install it",
        "hole": "warns of it"}.items():
    check(f"it says why {name} is not on it", words in why(name), why(name))

# ----- the recommended ones are started -----


def three(**changes):
    world = World(own={n: "1.0" for n in ("player", "chat", "paint", "other")},
                  releases={A: {n: "2.0" for n in ("player", "chat", "paint", "other")}},
                  popular=["player", "chat", "paint", "not-in-nixos"])
    for name, value in changes.items():
        setattr(world, name, value)
    return world


w = three().run()
check("the recommended ones are started, all at once, and only those",
      w.built == ["start player 2.0", "start chat 2.0", "start paint 2.0"], w.built)
check("and the report names them", all(f"- {n}: 1.0 → 2.0\n" in w.body for n in ("player", "chat", "paint"))
      and "1 others with a new version: other." in w.body, w.body)

w = three(fails={"start chat 2.0": 1}).run()
check("one that fails once is tried again, alone, and goes in",
      len(w.found) == 4 and w.built[3:] == ["start chat 2.0"] and not w.held, w.built)

w = three(fails={"start chat 2.0": 9}).run()
check("one that does not start is left out, and the others go in", sorted(w.found) == ["other", "paint", "player"], w.found)
check("the report says which and why", "**chat** (1.0 → 2.0): it does not start" in w.held
      and "error: start chat 2.0 went wrong" in w.held, w.held)

w = three(fails={"start chat 2.0": 9, "start chat 1.0": 9}).run()
check("one that can't be started here in any version is only built", "chat" in w.found and "chat 2.0" in w.built
      and "can't be started in this test" in w.body and not w.held, w.body)

w = three(fails={"start chat 2.0": 9, "start chat 1.0": 9, "chat 2.0": 9}).run()
check("and when it can't be built, it is left out", "chat" not in w.found and "it can't be built" in w.held, w.held)

w = three(fails={"start chat 2.0": 9, "start player 2.0": 9}).run(hours=-1)
check("when the time is up, what did not start at once waits for tomorrow",
      sorted(w.found) == ["other", "paint"] and w.held.count(m.refresh.NO_TIME) == 2, w.held)

w = three(unfree={"chat"}, files={"chat": None},
          parts={"chat 2.0": 2, "player 2.0": 40, "paint 2.0": 9, "paint 1.0": 9}).run()
check("one that NixOS's store may not have, but Sona Manager recommends, goes in after it was built",
      "chat" in w.found and "start chat 2.0" in w.built)
check("one of which a computer would have to build a lot stays out", "player" not in w.found
      and "build 40 parts" in w.held and "start player 2.0" not in w.built, w.held)
check("but not one that takes as much building in the version it has now", "paint" in w.found, w.held)

w = three(mine={"parts": ["player"], "changed": ["chat"], "readable": ["paint"]}, unfree={"player", "chat"}).run()
check("what is in Sona or made by Sona stays out, also when it is recommended",
      sorted(w.found) == ["other", "paint"], w.found)
check("and nobody is told that it is held back", not w.held, w.held)

w = three(fails={f"start {n} 2.0": 9 for n in ("chat", "player")}, takes=1000).run()
check("no new build begins when the time is up, and the list is made all the same",
      sorted(w.found) == ["other", "paint"] and w.built[3:] == ["start player 2.0", "start player 1.0", "start chat 2.0"]
      and "**player** (1.0 → 2.0): it does not start" in w.held and w.held.count(m.refresh.NO_TIME) == 1,
      (w.built, w.held))

# ----- one release after another -----

LIST = {"about": "", "releases": {A: {"of": m.refresh.day(START), "narHash": "sha256-" + "a" * 43 + "=",
                                      "programs": {"player": "2.0", "chat": "2.0", "paint": "2.0", "other": "2.0"}}}}


def later(newest, **changes):
    world = World(own={n: "1.0" for n in ("player", "chat", "paint", "other")},
                  releases={A: {n: "2.0" for n in ("player", "chat", "paint", "other")}, B: newest},
                  popular=["player", "chat"], start=LIST)
    for name, value in changes.items():
        setattr(world, name, value)
    return world


w = later({"player": "3.0", "chat": "2.0", "paint": "2.0", "other": "2.0"}).run()
check("a new release: everything comes from that one", {c for _, c in w.found.values()} == {B}, w.found)
check("only the recommended one that changed is started again", w.built == ["start player 3.0"], w.built)

w = later({"player": "2.0", "chat": "2.0", "paint": "2.0", "other": "2.0"}).run()
check("a release with nothing newer changes nothing", w.list == LIST and w.changed == "no\n"
      and "Nothing changed" in w.said, w.said)

w = later({"player": "3.0", "chat": "3.0", "paint": "3.0", "other": "3.0"},
          fails={"start chat 3.0": 9}, files={"paint": None}).run()
check("one that is not ready, and one that does not start, stay with the release they had",
      w.found == {"player": ("3.0", B), "other": ("3.0", B), "chat": ("2.0", A), "paint": ("2.0", A)}, w.found)
check("the newest release is first on the list", list(w.list["releases"]) == [B, A])
check("and the report says so", "an earlier one: chat, paint" in w.body and "**chat** (2.0 → 3.0)" in w.held, w.body)

w = later({"player": "3.0", "chat": "1.5", "other": "3.0"}).run()
check("nothing goes back to an older version, and what is gone from NixOS stays",
      w.found["chat"] == ("2.0", A) and w.found["paint"] == ("2.0", A), w.found)

w = later({"player": "3.0", "chat": "1.5", "other": "3.0"}, when={A: START, B: START + 91 * DAY}).run()
check("but not for ever: after 90 days it is what the newest release has, or Sona's own NixOS",
      w.found["chat"] == ("1.5", B) and "paint" not in w.found, w.found)

w = later({"player": "3.0", "chat": "3.0", "paint": "2.0", "other": "2.0"},
          own={"player": "3.0", "chat": "1.0", "paint": "2.0", "other": "2.5"}).run()
check("what Sona's own NixOS has caught up with leaves the list", sorted(w.found) == ["chat"], w.found)
check("and the report names it", "has caught up with them: other, paint, player" in w.body, w.body)

w = later({"player": "3.0", "chat": "3.0", "paint": "3.0", "other": "3.0"}, files={"paint": {
    "bin": {"x": 1}, "lib": {"fcitx5": {"x.so": 1}}}}, mine={"parts": ["chat"], "changed": [], "readable": []}).run()
check("what is not for the list any more leaves it, and does not stay with an earlier release",
      w.found == {"player": ("3.0", B), "other": ("3.0", B)}, w.found)
check("and the report says why", "No longer for the list:\n\n- chat: Sona itself has it" in w.body
      and "- paint: other programs load parts" in w.body and "caught up" not in w.body, w.body)
w = later({"player": "3.0", "chat": "1.0", "paint": "3.0 refused", "other": "3.0 refused"}, unsafe={"paint"},
          mine={"parts": [], "changed": ["chat"], "readable": []}).run()
check("so does one that NixOS warns of now, and one that Sona makes itself, also when nothing newer is there",
      w.found == {"player": ("3.0", B), "other": ("2.0", A)}, w.found)

# ----- when something goes wrong -----


def goes_wrong(world, words, **changes):
    try:
        world.run(**changes)
    except m.Trouble as e:
        return words in str(e) and m.read_json(m.LIST) == LIST
    return False


NEXT = {"player": "3.0", "chat": "2.0", "paint": "2.0", "other": "2.0"}
check("a computer that would get something else than what was looked at: the list stays as it was",
      goes_wrong(later(NEXT, other_path="9.9"), "would get another"))


def no_answer(_paths):
    raise m.Trouble("https://cache.nixos.org gives no answers")


check("and so it does when NixOS's store gives no answers",
      goes_wrong(later(NEXT), "gives no answers", contents=no_answer))

# The lists of files in NixOS's store: what it does not have is asked for a
# second time, and when it has hardly any of them, something else is wrong.
asked, gives = [], set()


def curl(cmd, timeout=600):
    config = m.refresh.read_text(cmd[cmd.index("--config") + 1])
    wanted = re.findall(r'url = "https://cache.nixos.org/(\w+)\.ls"\noutput = "([^"]+)"', config)
    asked.append(len(wanted))
    for name, path in wanted:
        if name in gives:
            m.write_json(path, {"version": 1, "root": tree(APP)})
    return Said(True, "", "")


paths = [f"/nix/store/{c * 32}-x" for c in "abcd"]
real_command, real_nix = m.refresh.command, m.refresh.nix
m.refresh.command, m.refresh.nix = curl, lambda args, timeout=600: Said(True, "/curl", "")
try:
    gives |= {c * 32 for c in "abc"}
    found = m.contents(paths)
    check("what is in the store's programs is read from its lists",
          [bool(found[p]) for p in paths] == [True, True, True, False] and m.has(found[paths[0]], "share/applications"))
    check("and one that is not there is asked for a second time", asked == [4, 1], asked)
    gives.clear()
    try:
        m.contents(paths)
        check("a store that has nothing at all is no answer", False)
    except m.Trouble:
        check("a store that has nothing at all is no answer", True)
finally:
    m.refresh.command, m.refresh.nix = real_command, real_nix

# What a computer would have to build: Nix says it, and also ends well when
# it does not know the program at all.
SAYS = {"none": "", "one": "this derivation will be built:\n  /nix/store/x.drv\n",
        "some": "these 12 derivations will be built:\n  /nix/store/x.drv\n",
        "unknown": "don't know how to build these paths:\n  /nix/store/x.drv^*\n"}
stored = []


def nix(args, timeout=600):
    """It knows only the recipes that were copied into the empty store."""
    store = args[args.index("--to" if args[0] == "copy" else "--store") + 1]
    if args[0] == "copy":
        stored.append((store, args[-1]))
        return Said(True, "", "")
    name = args[-1].removesuffix("^*")
    return Said(True, "", SAYS[name if (store, name) in stored else "unknown"])


m.refresh.nix = nix
try:
    check("what a computer would have to build is counted", [m.to_build(x) for x in ("none", "one", "some")] == [0, 1, 12])
    try:
        m.to_build("unknown")
        check("and a recipe that isn't there is not taken for nothing to build", False)
    except m.Trouble:
        check("and a recipe that isn't there is not taken for nothing to build", True)
finally:
    m.refresh.nix = real_nix

os.chdir("/")
if failures:
    print(f"\n{len(failures)} failed.")
    sys.exit(1)
print("\nAll good.")

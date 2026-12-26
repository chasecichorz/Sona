#!/usr/bin/env python3
"""sona-nixos-install: nixos-install, but with the newest Sona.

    sona-nixos-install [nixos-install's own arguments]

An install disc gets older every day, and a computer installed from it
started with old programs; its first update then fetched nearly all of
them a second time. So on the disc this runs in place of nixos-install:
in the installer (patch-calamares.py), in the Sona Linux Installer for
Windows, and in tools/test-install-disc.py. It takes the same arguments,
and

  1. asks GitHub for the newest Sona on the branch that the new computer
     will follow (the weekly one, which passed Sona's checks), and writes
     it into the new computer's flake.lock when it is newer than the
     disc's;
  2. puts the newest list of app versions beside it, as Sona Manager does
     every day (sona-app-pins.json, app-pins.nix): those apps passed
     Sona's checks since the weekly Sona came out;
  3. installs that. When it can't be installed, it puts back what the disc
     had, and installs that instead;
  4. waits when the connection to the internet is gone, and then goes on
     where it was. Nix gives a file five tries, all within a second or two,
     so a Wi-Fi that dropped for a moment ended the whole installation. When
     only Sona's own server is gone, what that has is made here instead, with
     as much at the same time as the computer's memory allows;
  5. leaves out the programs that can't be downloaded just then, not even
     the second time. Some of Sona's programs may only be passed on by their
     makers, so their files come from half a dozen other servers, and one of
     those that did not answer ended it too. Such a program is noted as
     removed in the new computer's settings (sona-programs.json), and Sona
     Manager can put it back.

Whatever ends an installation, the disk is erased by then.

Without the internet, or when GitHub does not answer, the disc's own Sona
is installed. So it is from the full disc (mega-iso.nix), which is there
to install Sona without fetching it. Nothing here may stop an installation
that would have worked without it.

GitHub's API is not used: it answers a home only 60 times an hour. The
question goes to the address that git itself asks.

Lines that begin with "SONA-SAY:" are said aloud (sona-install-speech.py,
and sona_fromwindows.py in the installer for Windows). With "--log-format
internal-json", as both installers ask for it, Nix's messages are read here
(class Nix), and what matters goes on as plain lines: what Nix does, its
warnings and faults, and "SONA-DONE 0.37" for how far it is, which starts
again from nothing after "SONA-AGAIN"."""

import fcntl
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

GITHUB = os.environ.get("SONA_GITHUB", "https://github.com")
FILES = os.environ.get("SONA_GITHUB_FILES", "https://raw.githubusercontent.com")
# On the full disc only.
FULL_DISC = os.environ.get("SONA_FULL_DISC", "/etc/sona/full-disc")
PINS = "sona-app-pins.json"
CHOICE = "sona-programs.json"
# What Sona's programs are called, and what their packages are (sona-programs.nix).
PROGRAMS = os.environ.get("SONA_PROGRAMS", "/etc/sona/programs.json")
# Where nearly everything comes from. When it answers, the internet is there.
STORE = os.environ.get("SONA_NIXOS_STORE", "https://cache.nixos.org")
# How often it says that it still waits for the internet, and it waits for
# sixty times as long. A little less than a minute, or sona-install-speech
# would say "Still working" in between.
MINUTE = float(os.environ.get("SONA_MINUTE", "55"))
# What Nix is told beside the disc's own settings (tell_nix), and how many
# times less at once than fits, because the memory was full all the same.
TOLD, SHARE = {}, 1
# After so many tries in a row that brought not one new part, it is enough.
VAIN = 10
# With less room than this on the new disk, a download may have failed for that.
ROOM = 500_000_000
# A recipe (.drv) of Nix's: how a fault names it, and how one begins that makes
# a file whose checksum is known before. That is a download.
RECIPE = re.compile(r"'(/nix/store/[0-9a-z]{32}-[^']+\.drv)'")
DOWNLOAD = re.compile(r'Derive\(\[\("[^"]+","[^"]*","[^"]+"')
# Not on the new disk: this is the live disc's own memory.
WORK = os.environ.get("SONA_INSTALL_WORK", "/run/sona-nixos-install")
# So many seconds Nix has to stop by itself.
STOP_WAIT = int(os.environ.get("SONA_STOP_WAIT", "15"))
MONTHS = ("January February March April May June July August September October "
          "November December").split()


def log(text):
    print("sona-nixos-install: " + text, flush=True)


def say(text):
    print("SONA-SAY: " + text, flush=True)


def day(seconds):
    t = time.gmtime(seconds)
    return f"{MONTHS[t.tm_mon - 1]} {t.tm_mday}"


def after(argv, name):
    """What follows NAME in the arguments, or None."""
    return argv[argv.index(name) + 1] if name in argv[:-1] else None


def text_of(folder, name):
    """A file's text, or None when there is no such file."""
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def put(folder, files):
    """Writes {name: text} into FOLDER, each whole or not at all: the disk
    may be full. A file whose text is None goes."""
    for name, text in files.items():
        path = os.path.join(folder, name)
        if text is None:
            if os.path.exists(path):
                os.remove(path)
            continue
        try:
            with open(path + ".new", "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(path + ".new", path)
        except OSError:
            if os.path.exists(path + ".new"):
                os.remove(path + ".new")
            raise


def sona_in(lock):
    """The entry of a flake.lock that says which Sona a computer has."""
    nodes = lock["nodes"]
    return nodes[nodes[lock["root"]]["inputs"]["sona"]]


def download(address):
    request = urllib.request.Request(address, headers={"User-Agent": "git/2 (sona-nixos-install)"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return answer.read(50_000_000)


def newest_commits(owner, repo):
    """{branch: its newest commit} on GitHub, as git asks for it."""
    answer = download(f"{GITHUB}/{owner}/{repo}.git/info/refs?service=git-upload-pack")
    return {branch.decode(): commit.decode() for commit, branch in
            re.findall(rb"([0-9a-f]{40}) refs/heads/(\S+)\n", answer)}


def newer_lock(folder, mine, commit):
    """The text of a flake.lock with the Sona of COMMIT, or None when the
    disc's own is as new, or newer. MINE: the disc's own entry."""
    source, have = mine["original"], mine["locked"]
    if commit == have.get("rev"):
        log("the disc has the newest Sona")
        return None
    # In a folder with nothing else in it: Nix copies the whole folder.
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, mode=0o700)
    for name in ("flake.nix", "flake.lock"):
        shutil.copyfile(os.path.join(folder, name), os.path.join(WORK, name))
    # Not as Nix writes it: the installer takes the first line that begins
    # with "error:" for the reason why an installation failed.
    ask_nix(600, "flake", "lock", "path:" + os.path.realpath(WORK), "--override-input", "sona",
            f"github:{source['owner']}/{source['repo']}/{commit}")
    text = text_of(WORK, "flake.lock")
    newer = sona_in(json.loads(text))
    if newer["original"] != source or newer["locked"].get("rev") != commit:
        raise ValueError("Nix wrote another Sona than the one asked for")
    if newer["locked"]["lastModified"] <= have["lastModified"]:
        log(f"the disc's Sona, from {day(have['lastModified'])}, is newer than {commit}")
        return None
    say(f"A newer Sona is out, from {day(newer['locked']['lastModified'])}. It is installed, instead of "
        f"the one on this disc, from {day(have['lastModified'])}.")
    return text


def app_versions(owner, repo, commit):
    """The newest list of app versions, as Sona Manager takes it."""
    text = download(f"{FILES}/{owner}/{repo}/{commit}/app-pins.json").decode()
    pins = json.loads(text)
    if pins["version"] != 1 or not isinstance(pins["from"]["lastModified"], int):
        raise ValueError("this disc does not know that kind of list")
    return text


def newest(folder):
    """What the new computer's settings in FOLDER need for the newest Sona:
    {file name: its text}. Nothing when the disc's own is installed."""
    mine = sona_in(json.loads(text_of(folder, "flake.lock")))
    source, have = mine["original"], day(mine["locked"]["lastModified"])
    if os.path.exists(FULL_DISC):
        say(f"This disc carries all of Sona. It is installed as it is here, from {have}. Its first "
            "update brings what is newer.")
        return {}
    if source.get("type") != "github":
        log("the new computer does not get its Sona from GitHub")
        return {}
    owner, repo = source["owner"], source["repo"]
    files = {}
    try:
        commits = newest_commits(owner, repo)
        lock = newer_lock(folder, mine, commits[source.get("ref", "main")])
        if lock:
            files["flake.lock"] = lock
    except Exception as trouble:    # whatever it is: the disc's own can still be installed
        log(f"the newest Sona could not be looked up: {trouble!r}")
        say(f"The newest Sona could not be looked up, so the one on this disc, from {have}, is "
            "installed. Its first update brings what is newer.")
        return {}
    try:
        files[PINS] = app_versions(owner, repo, commits["app-pins"])
    except Exception as trouble:    # the same
        log(f"the newest app versions could not be looked up, so the first update brings them: {trouble!r}")
    return files


def generations(root):
    folder = os.path.join(root, "nix/var/nix/profiles")
    try:
        return {os.path.join(folder, n) for n in os.listdir(folder) if re.fullmatch(r"system(-\d+-link)?", n)}
    except OSError:
        return set()


class Nix:
    """What Nix's messages for programs say: the lines that a person can
    read, how far the installation is, and what went wrong.

    It counts bytes. The installer's own count (NixProgress in Calamares'
    nixos module) goes by the number of packages: it was at 90 percent after
    one minute of ten, when only Sona's sources were copied, and stood still
    from then on. It also looked at every single message, and Nix sends one
    for each few hundred bytes: 25 million in one installation. So they are
    taken here in large pieces, and of all that a piece tells about one
    package only the last one counts."""

    # The kinds of work and of results in those messages (Nix, logging.hh).
    COPY_PATH, REALISE, BUILDS, PROGRESS, EXPECTED = 100, 102, 104, 105, 106
    FLOOD = b'"type":105}'
    # Measured with 2 cores and 4 GB: working out the new system takes about
    # a sixth of the time, copying two thirds, and building the rest.
    PLAN, COPYING, BUILDING = 0.15, 0.65, 0.20
    # What is copied while the new system is worked out (the sources), and
    # how much has to be missing before it is the new system itself.
    SOURCES, SYSTEM = 2_700_000_000, 4_000_000_000
    # A file of a store that it does not try again. Then the installation ends.
    # Or it was NixOS's nix-cache-info: then Nix goes on without that store,
    # and builds everything from its sources, down to the compiler, for hours.
    GIVEN_UP = re.compile(r"\w+: unable to download '(" + re.escape(STORE) + r"/nix-cache-info|[^']+\.narinfo"
                          r"|[^']+/nar/[^']+)'(?!.*; retrying )", re.DOTALL)

    def __init__(self):
        self.rest = b""         # a line that has not come to its end yet
        self.kinds = {}         # what runs: its number and its kind
        self.now = {}           # each copy that runs: its bytes so far
        self.copied = 0         # the bytes of those that ended
        self.expected = {}      # the bytes that each round of work has to copy
        self.builds = {}        # and its builds: done, and all of them
        self.before = None      # bytes copied before the new system was known
        self.done = 0.0         # how far it is, from 0 to 1; never less than before
        self.faults = []        # the first line of each fault
        self.lost = ""          # what it gave up, because the connection is gone

    def read(self, piece):
        """The lines to show from the next PIECE of what Nix wrote."""
        lines = (self.rest + piece).split(b"\n")
        self.rest = lines.pop()
        # Of the flood, the last message about each package.
        flood = {line.rpartition(b'"id":')[2]: line for line in lines if line.endswith(self.FLOOD)}
        shown = []
        for line in lines:
            if line.endswith(self.FLOOD):
                continue
            # What came before the end of a copy counts, so before the line.
            if b'"action":"stop"' in line and flood:
                number = line.rpartition(b'"id":')[2].removesuffix(b"}")
                late = flood.pop(number + b"," + self.FLOOD, None)
                if late:
                    self.message(late)
            shown += self.message(line)
        for line in flood.values():
            self.message(line)
        self.count()
        self.faults += [line for line in shown if line.startswith("error:")]
        return shown

    def message(self, line):
        """Takes one message in. What a person can read of it, in a list."""
        text = line.decode("utf-8", "replace").rstrip()
        if not text.startswith("@nix "):
            return [text] if text else []
        try:
            told = json.loads(text[5:])
            action, number, fields = told["action"], told.get("id"), told.get("fields", [])
            if action == "start":
                self.kinds[number] = told.get("type")
                return self.plain(told.get("text"), told.get("level", 9) <= 3)
            if action == "msg":
                words = self.plain(told.get("msg"), told.get("level", 9) <= 1)
                given_up = self.GIVEN_UP.match("\n".join(words))
                self.lost = self.lost or (given_up.group(1) if given_up else "")
                return words
            kind = self.kinds.get(number)
            if action == "stop":
                self.kinds.pop(number, None)
                self.copied += self.now.pop(number, 0)
            elif action == "result" and told["type"] == self.PROGRESS and kind == self.COPY_PATH:
                self.now[number] = fields[0]
            elif action == "result" and told["type"] == self.PROGRESS and kind == self.BUILDS:
                self.builds[number] = fields[0], fields[1]
            elif action == "result" and told["type"] == self.EXPECTED and kind == self.REALISE \
                    and fields[0] == self.COPY_PATH:
                self.expected[number] = fields[1]
        except (ValueError, LookupError, TypeError):
            pass                # a message of a newer Nix: not needed
        return []

    @staticmethod
    def plain(text, wanted):
        # Without the colours that Nix gives its faults.
        return re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines() if text and wanted else []

    def count(self):
        copied = self.copied + sum(self.now.values())
        missing = sum(self.expected.values()) - copied
        if self.before is None and missing > self.SYSTEM:
            self.before = copied
        if self.before is None:
            done = self.PLAN * min(1, copied / self.SOURCES)
        else:
            copied -= self.before
            built, builds = (sum(n) for n in zip(*self.builds.values())) if self.builds else (0, 0)
            # Most builds are small ones, done while the copying goes on. The
            # long ones come at the end: hence the third power.
            done = (self.PLAN + self.COPYING * copied / max(1, copied + missing)
                    + self.BUILDING * (built / max(1, builds)) ** 3)
        self.done = max(self.done, min(done, 0.99))


class Lost(Exception):
    """The connection to the internet is gone, in the middle of it all."""


def told_to_stop(*_):
    raise SystemExit(128 + signal.SIGTERM)


def run(command, follow, group=True, **how):
    """Runs COMMAND, and FOLLOW(it), which reads what it says: its exit
    status. When this program is told to stop, or the installer that reads
    what is said here is gone, nothing goes on of all that it started."""
    running, early = None, []
    # Until the program is known here, a signal to stop is only noted.
    before = signal.signal(signal.SIGTERM, lambda *_: early.append(True))
    try:
        # In a group of its own, so that all of it can be stopped together.
        running = subprocess.Popen(command, process_group=0 if group else None, **how)
        signal.signal(signal.SIGTERM, told_to_stop)
        if early:
            told_to_stop()
        follow(running)
        return running.wait()
    except BaseException:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if running:
            stop(running, group)
        raise
    finally:
        signal.signal(signal.SIGTERM, before)


def install(argv, messages):
    """nixos-install itself: its exit status. MESSAGES: a Nix() for what it
    says."""
    program = shutil.which("nixos-install") or "/run/current-system/sw/bin/nixos-install"
    # Without a network Nix takes no part of a system from anywhere, unless it
    # is told to: not from the internet, which makes sense, but not from this
    # disc either. So an installation without the internet failed at once.
    argv = [*argv, "--option", "substitute", "true"]
    if after(argv, "--log-format") == "internal-json":
        try:
            return run([program, *argv], lambda running: watch(running, messages), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
        except Lost:
            return 1
    # In a terminal it may ask for a password, and only the terminal's own
    # group can read what is typed.
    return run([program, *argv], lambda running: running.wait(), group=False)


def ask_nix(seconds, *command):
    """What a Nix command of at most so many SECONDS says. It goes into the log, too."""
    until = time.monotonic() + seconds
    said = []

    def follow(running):
        for piece in pieces(running):
            said.append(piece)
            if time.monotonic() > until:
                raise subprocess.TimeoutExpired("nix " + command[0], seconds)
    status = run(["nix", "--extra-experimental-features", "nix-command flakes", *command], follow,
                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    words = b"".join(said).decode("utf-8", "replace")
    for line in words.splitlines():
        log(line)
    if status:
        raise subprocess.CalledProcessError(status, "nix " + command[0])
    return words


def stop(running, group):
    """Ends a program, and all that it started, such as Nix. Whoever cancels an
    installation and begins again would otherwise have the first one still
    writing to the disk that the second one erases."""
    if not group:
        running.terminate()
        running.wait()
        return
    for how, seconds in (signal.SIGTERM, STOP_WAIT), (signal.SIGKILL, STOP_WAIT):
        try:
            os.killpg(running.pid, how)
            for _ in range(seconds * 10):
                running.poll()      # or the group is never empty
                os.killpg(running.pid, 0)
                time.sleep(0.1)
        except ProcessLookupError:
            return


def pieces(running):
    """What a program says, as it comes, until it ends; nothing (b"") for a
    second without a word. Raises BrokenPipeError when nobody reads any more
    what is said here."""
    pipe = running.stdout.fileno()
    try:
        fcntl.fcntl(pipe, fcntl.F_SETPIPE_SZ, 1 << 20)      # fewer, larger pieces
    except OSError:
        pass
    look = select.poll()
    look.register(pipe, select.POLLIN)
    look.register(1, 0)     # tells only that there is nobody at the other end
    while True:
        ready = dict(look.poll(1000))
        if 1 in ready:
            raise BrokenPipeError("the installer is gone")
        if ready:
            piece = os.read(pipe, 1 << 20)
            if not piece:
                return
            yield piece
        elif running.poll() is None:
            yield b""
        else:
            return      # it ended, but a program that it started keeps the pipe


def watch(running, messages):
    """Passes on what matters of Nix's MESSAGES until nixos-install ends, or
    until the connection is Lost. The full disc does without one."""
    told, at = 0.0, 0.0
    for piece in pieces(running):
        for line in messages.read(piece):
            print(line, flush=True)
        if messages.lost and not os.path.exists(FULL_DISC):
            raise Lost
        if messages.done >= told + 0.001 and time.monotonic() >= at + 0.5:
            told, at = messages.done, time.monotonic()
            print(f"SONA-DONE {told:.3f}", flush=True)
    for line in messages.read(b"\n"):      # a last line without its end
        print(line, flush=True)


def put_back(folder, discs):
    """Puts back what the disc had. False when that can't be done."""
    try:
        put(folder, discs)
        return True
    except OSError as trouble:
        log(f"the disc's Sona could not be put back: {trouble}")
        return False


def answers(store):
    try:
        download(store + "/nix-cache-info")
        return True
    except Exception:       # no answer, half of one, or that of a hotel's Wi-Fi
        return False


def connected():
    return answers(STORE)


def back():
    """Waits for the connection to the internet. False when it stays away."""
    if connected():
        return True
    say("The connection to the internet is gone. The installation waits for it, and then goes on by itself.")
    began = said = time.monotonic()
    while time.monotonic() < began + 60 * MINUTE:
        time.sleep(min(5, MINUTE / 2))
        if connected():
            say("The connection is back. The installation goes on.")
            return True
        if time.monotonic() > said + MINUTE:
            said = time.monotonic()
            say(f"Still no connection to the internet. Minutes so far: {round((said - began) / 60)}.")
    return False


def tell_nix(**settings):
    """Settings for Nix from now on. None: as the disc has it."""
    TOLD.update({name.replace("_", "-"): value for name, value in settings.items()})
    os.environ["NIX_CONFIG"] = "".join(f"{name} = {value}\n" for name, value in TOLD.items() if value)


def less_at_once(still_full=False):
    """Has Nix make only so much at the same time as fits into the memory, 2
    GB for each process. Left alone, a computer with six cores makes six
    parts, each with six processes, while Nix itself holds 4 GB: 6 GB of
    memory were full, and that ended the installation. STILL_FULL: so they
    were with that, too, and now it is half as much."""
    global SHARE
    if still_full and "max-jobs" in TOLD:
        SHARE *= 2
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30 / SHARE
    parts = max(1, int(memory / 8))
    tell_nix(max_jobs=parts, cores=max(1, min(os.cpu_count() or 1, int(memory / 2 / parts))))


def only_stores_that_answer(in_vain):
    """Nix ends with a fault when a store that answered it before is down,
    although it can do without: what Sona's own store has can be made here. So
    one that is silent for three minutes is left out until it answers again.
    Never NixOS's: then Nix would make everything itself, for hours. IN_VAIN:
    what Nix could not get time and again. The store that it is in is as good
    as down, although it answers here."""
    left_out = TOLD.get("substituters")
    tell_nix(substituters=None)
    try:
        stores = (ask_nix(60, "config", "show", "substituters").splitlines() or [""])[-1].split()
    except (OSError, subprocess.SubprocessError) as trouble:
        log(f"Nix does not say which stores it asks: {trouble}")
        return
    until = time.monotonic() + 3 * MINUTE
    while (silent := [store for store in stores if store.startswith("http") and not store.startswith(STORE)
                      and (in_vain.startswith(store) or not answers(store.rstrip("/")))]) \
            and not left_out and not in_vain and time.monotonic() < until:
        time.sleep(min(5, MINUTE / 2))
    if silent:
        log("without the stores that do not answer: " + " ".join(silent))
        tell_nix(substituters=" ".join(store for store in stores if store not in silent))
        less_at_once()
        if not left_out:
            say("Sona's own server does not answer. This computer now makes the parts from there itself, which "
                "takes longer.")


def in_words(names):
    names = list(names)
    return " and ".join([", ".join(names[:-1]), names[-1]] if names[1:] else names)


def not_downloaded(recipes):
    """The programs that can't be installed because a file of theirs can't be
    downloaded: {what they are in the settings: their name}. RECIPES: {each
    one that Nix could not carry out: its text}. {} when it is not that."""
    for path, recipe in recipes.items():
        # Those that only wait for another one do not count.
        if not DOWNLOAD.match(recipe) and not any(f'"{other}"' in recipe for other in recipes if other != path):
            return {}
    # /nix/store/...-rsgames-2.3.drv: rsgames
    packages = {re.sub(r"-[^a-zA-Z].*", "", path[44:-4]) for path in recipes}
    return {program["id"]: program["name"] for program in json.loads(text_of("/", PROGRAMS))["programs"]
            if packages & {program["id"], *program["commands"]}}


def go_without(root, folder, recipes, left_out, missed):
    """Leaves out the programs that can't be downloaded now, and says so.
    LEFT_OUT: those that are left out already, and then these too. MISSED:
    what failed before. What fails for the first time only goes in there, and
    is tried once more: the connection may have been gone for a moment. False
    when that is not what went wrong."""
    try:
        programs = {program: name for program, name in not_downloaded(recipes).items() if program not in left_out}
        # What more than a few need is a part of NixOS, not one maker's file.
        if not 0 < len(programs) <= 5 or shutil.disk_usage(root).free < ROOM:
            return False
        if not missed.issuperset(recipes):
            missed.update(recipes)
            log(f"tried once more, before it is left out: {in_words(programs.values())}")
            return True
        choice = json.loads(text_of(folder, CHOICE) or '{"base": "full"}')
        choice["removed"] = [*choice.get("removed", []), *programs]
        put(folder, {CHOICE: json.dumps(choice, indent=2) + "\n"})
    except Exception as trouble:    # whatever it is: the installation failed before this
        log(f"nothing could be left out: {trouble!r}")
        return False
    left_out.update(programs)
    it = "it" if len(programs) == 1 else "them"
    say(f"{in_words(programs.values())} could not be downloaded just now. Sona is installed without {it}. You can "
        f"add {it} later in Sona Manager, Installed Programs.")
    return True


def parts(root):
    """How many parts of Sona are on the new disk by now."""
    try:
        return len(os.listdir(os.path.join(root, "nix/store")))
    except OSError:
        return 0


def tell_why(reason):
    """The installer takes this for the reason, before anything Nix says."""
    log("The reason: " + reason)


def tell_why_no_connection():
    tell_why("There is no connection to the internet any more, and not everything was downloaded.")


def main(argv):
    root = after(argv, "--root") or "/mnt"
    folder = (after(argv, "--flake") or "").split("#")[0].removeprefix("path:")
    files, discs = {}, {}
    # Whether it waits for the internet, and goes on when that is back.
    waits = bool(folder) and not os.path.exists(FULL_DISC)
    if waits and not back():
        tell_why_no_connection()
        return 1
    if folder:
        try:
            files = newest(folder)
            # And the choice of programs, which changes when one is left out.
            discs = {name: text_of(folder, name) for name in (*files, CHOICE)}
            put(folder, files)
        except Exception as trouble:    # the same
            log(f"the disc's Sona is installed: {trouble!r}")
            put_back(folder, discs)
            files = {}
    there, left_out, missed = generations(root), {}, set()
    full = 3    # so many times it goes on after the memory was full
    vain, have = 0, parts(root)
    while (status := install(argv, messages := Nix())) > 0:
        recipes = {path: text_of(root, path[1:]) or "" for path in RECIPE.findall("\n".join(messages.faults))}
        had, have = have, parts(root)
        if waits and vain < VAIN and (messages.lost or not connected()):
            if not back():
                tell_why_no_connection()
                break
            vain = 0 if have > had else vain + 1
            only_stores_that_answer(messages.lost if vain > 1 else "")
            print("SONA-AGAIN", flush=True)
            continue
        if folder and recipes and go_without(root, folder, recipes, left_out, missed):
            print("SONA-AGAIN", flush=True)
            continue
        if status == 128 + signal.SIGKILL:
            # The kernel ended Nix. What it has made by now is kept, so it is
            # nearer to its end each time.
            if not full:
                tell_why("The memory of this computer was full.")
                break
            full -= 1
            less_at_once(still_full=True)
            say("The memory of this computer was full. The installation goes on, and does less at the same time.")
            print("SONA-AGAIN", flush=True)
            continue
        if not files:
            if recipes and RECIPE.search(messages.faults[0]):
                # Nix only gives the recipe's file name, with 32 letters in it.
                path, recipe = next(iter(recipes.items()))
                user = next((other for other, text in recipes.items() if f'"{path}"' in text), path)
                tell_why(f"A file for {user[44:-4]} could not be downloaded." if DOWNLOAD.match(recipe)
                         else f"{path[44:-4]} could not be made.")
            break
        if "flake.lock" in files:
            say("The newest Sona could not be installed. Now the one on this disc is tried. Its first "
                "update brings what is newer.")
        else:
            say("The newest versions of the apps could not be installed. Now the ones on this disc are "
                "tried. The first update brings what is newer.")
        # It may well have what the newest one could not get.
        files, vain = {}, 0
        left_out.clear()
        # What the first try left on the new disk goes, so that the start menu
        # does not offer it and the second try has the room. First of all: the
        # disk may be full, and then not even a small file can be written.
        try:
            for link in generations(root) - there:
                os.remove(link)
            ask_nix(900, "store", "gc", "--store", root)
        except (OSError, subprocess.SubprocessError) as trouble:
            log(f"the first try could not be cleared away: {trouble}")
        if not put_back(folder, discs):
            break
        print("SONA-AGAIN", flush=True)
    if status == 0 and left_out:
        say(f"Not installed, because the download failed: {in_words(left_out.values())}. Sona Manager, Installed "
            "Programs, adds what is missing.")
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except BrokenPipeError:
        os._exit(1)     # the installer is gone, and there is nobody to tell why

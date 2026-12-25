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
     had, and installs that instead.

Without the internet, or when GitHub does not answer, the disc's own Sona
is installed. So it is from the full disc (mega-iso.nix), which is there
to install Sona without fetching it. Nothing here may stop an installation
that would have worked without it.

GitHub's API is not used: it answers a home only 60 times an hour. The
question goes to the address that git itself asks.

Lines that begin with "SONA-SAY:" are said aloud (sona-install-speech.py),
and "SONA-AGAIN" tells the installer to count its percentages anew."""

import json
import os
import re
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
# Not on the new disk: this is the live disc's own memory.
WORK = os.environ.get("SONA_INSTALL_WORK", "/run/sona-nixos-install")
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
    """Writes {name: text} into FOLDER. A file whose text is None goes."""
    for name, text in files.items():
        path = os.path.join(folder, name)
        if text is not None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        elif os.path.exists(path):
            os.remove(path)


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
    subprocess.run(["nix", "--extra-experimental-features", "nix-command flakes", "flake", "lock",
                    "path:" + os.path.realpath(WORK), "--override-input", "sona",
                    f"github:{source['owner']}/{source['repo']}/{commit}"],
                   check=True, timeout=600, stdin=subprocess.DEVNULL)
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


def install(argv):
    """nixos-install itself: its exit status. Being told to stop is passed on."""
    program = shutil.which("nixos-install") or "/run/current-system/sw/bin/nixos-install"
    running = subprocess.Popen([program, *argv])
    before = signal.signal(signal.SIGTERM, lambda *_: running.terminate())
    try:
        return running.wait()
    finally:
        signal.signal(signal.SIGTERM, before)


def main(argv):
    root = after(argv, "--root") or "/mnt"
    folder = (after(argv, "--flake") or "").split("#")[0].removeprefix("path:")
    files, discs = {}, {}
    if folder:
        try:
            files = newest(folder)
            discs = {name: text_of(folder, name) for name in files}
            put(folder, files)
        except Exception as trouble:    # the same
            log(f"the disc's Sona is installed: {trouble!r}")
            put(folder, discs)
            files = {}
    there = generations(root)
    status = install(argv)
    if status <= 0 or not files:
        return status if status >= 0 else 128 - status
    say("The newest Sona could not be installed. Now the one on this disc is installed. Its first "
        "update brings what is newer.")
    print("SONA-AGAIN", flush=True)
    put(folder, discs)
    # What the first try left on the new disk goes, so that the start menu
    # does not offer it and the second try has the room.
    for link in generations(root) - there:
        os.remove(link)
    try:
        subprocess.run(["nix", "--extra-experimental-features", "nix-command", "store", "gc", "--store", root],
                       timeout=900, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError) as trouble:
        log(f"the first try could not be cleared away: {trouble}")
    status = install(argv)
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""secure-boot/refresh.py: the newest shim, GRUB and kernel that Ubuntu signed.

    refresh.py          writes them into ubuntu.json, when any is newer
    refresh.py --look   only prints which versions ubuntu.json would then have

ubuntu.nix says what they are for. Sona's daily version refresh runs this
(tools/refresh-programs.py), tries the result in hidden computers (refresh.nix),
and puts it into Sona if all is well. It can be run by hand in a checkout. The
tools it needs come from Nix.

A list of packages is taken only when Ubuntu's own key signed it
(ubuntu-archive.asc) and it is a new one, and a package only when it is the one
that is on the list.

A newer shim is left alone when Microsoft's key of 2011 has not signed it: PCs
from before 2023 would not start with it (ubuntu.nix).
"""

import base64
import concurrent.futures
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PINS = HERE / "ubuntu.json"
KEY = HERE / "ubuntu-archive.asc"
SIGNER = "F6ECB3762474EDA9D21B7022871920D1991BC93C"
SUITE = "resolute"      # Ubuntu 26.04 LTS
LIST = "main/binary-amd64/Packages.xz"
PACKAGES = {"grub": "grub-efi-amd64-signed", "shim": "shim-signed"}
# What Ubuntu itself installs. (Its lists have kernels for testing, too.)
KERNEL = "linux-image-generic"
OLD_KEY = "CN=Microsoft Corporation UEFI CA 2011"
# A fingerprint that is never right: Nix answers with the right one.
FAKE = "sha256-" + "A" * 43 + "="
TOOLS = {"curl": "curl", "gpgv": "gnupg", "dpkg": "dpkg", "dpkg-deb": "dpkg", "sbverify": "sbsigntool"}
NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]


class Trouble(Exception):
    """Why it could not be done, in words."""


def run(*command, **more):
    said = subprocess.run(command, capture_output=True, **more)
    if said.returncode:
        words = said.stderr.decode(errors="replace").strip().splitlines() or ["no reason given"]
        raise Trouble(f"{command[0]} did not work: {words[-1]}")
    return said.stdout


def fetch(url):
    return run("curl", "-fsSL", "--proto", "=https", "--retry", "3", "--max-time", "300", url)


def fetched(url, digest):
    data = fetch(url)
    if hashlib.sha256(data).hexdigest() != digest:
        raise Trouble(f"{url} is not what Ubuntu's list says")
    return data


# ----- Ubuntu's lists -----

def keyring(armoured):
    """The bytes of a key that is written as text."""
    body = re.search(r"\n\n(.+?)\n(=.{4}\n)?-----END", armoured, re.S)[1]
    return base64.b64decode(body)


def checked(suite, signed, folder, now):
    """The lines of a suite's signed table of contents, or Trouble."""
    ring, plain = folder / f"{suite}.gpg", folder / suite
    ring.write_bytes(keyring(KEY.read_text()))
    status = run("gpgv", "--keyring", str(ring), "--status-fd", "1", "--output", str(plain), "-", input=signed)
    if not re.search(rb"^\[GNUPG:\] VALIDSIG " + SIGNER.encode() + b" ", status, re.M):
        raise Trouble(f"Ubuntu's list {suite} was signed with an unexpected key")
    lines = plain.read_text().splitlines()
    if f"Suite: {suite}" not in lines or "Origin: Ubuntu" not in lines:
        raise Trouble(f"what Ubuntu sent is not the list {suite}")
    # The first list never changes. The two others do every day, so an old one
    # hides something newer.
    date = parsedate_to_datetime(next(s[6:] for s in lines if s.startswith("Date: ")))
    if date > now + timedelta(hours=1) or (suite != SUITE and date < now - timedelta(days=7)):
        raise Trouble(f"Ubuntu's list {suite} is of {date:%Y-%m-%d}")
    return lines


def packages(suite, folder):
    """The packages in one of Ubuntu's lists."""
    mirror = "security" if suite.endswith("-security") else "archive"
    base = f"https://{mirror}.ubuntu.com/ubuntu/dists/{suite}/"
    lines = checked(suite, fetch(base + "InRelease"), folder, datetime.now(timezone.utc))
    digest = next(s.split()[0] for s in lines if s.endswith(" " + LIST) and len(s.split()[0]) == 64)
    data = fetched(f"{base}{os.path.dirname(LIST)}/by-hash/SHA256/{digest}", digest)
    return [dict(s.split(": ", 1) for s in entry.splitlines() if ": " in s and not s.startswith(" "))
            for entry in lzma.decompress(data).decode().split("\n\n") if entry.startswith("Package: ")]


# ----- which ones -----

def newer(a, b):
    return subprocess.run(["dpkg", "--compare-versions", a, "gt", b]).returncode == 0


def version(pin):
    """The version that a package's file name says."""
    return os.path.basename(pin["path"]).split("_")[1]


def words(pins):
    return f"kernel {version(pins['image'])}, GRUB {version(pins['grub'])}, shim {version(pins['shim'])}"


def shim_for_all(pin):
    """Do PCs from before 2023 start with this shim? Of two signatures, older
    firmware looks only at the first."""
    with tempfile.TemporaryDirectory(prefix="shim-") as folder:
        package = Path(folder, "shim.deb")
        package.write_bytes(fetched("https://archive.ubuntu.com/ubuntu/" + pin["path"], pin["sha256"]))
        run("dpkg-deb", "-x", str(package), folder + "/shim")
        signers = run("sbverify", "--list", folder + "/shim/usr/lib/shim/shimx64.efi.signed.latest")
    return OLD_KEY in signers.decode(errors="replace").split("signature 2\n")[0]


def choose(entries, have, fits):
    """The four packages for Sona, as ubuntu.json names them. entries: what
    Ubuntu's lists have; have: what Sona has now; fits: may Sona have this
    shim?"""
    found, tried = {}, {}
    for entry in entries:
        name = entry["Package"]
        # While Ubuntu hands a new version out to a part of its computers only,
        # it is still watching it.
        there = tried if "Phased-Update-Percentage" in entry else found
        if name not in there or newer(entry["Version"], there[name]["Version"]):
            there[name] = entry

    def pin(name):
        if name not in found:
            raise Trouble(f"Ubuntu's lists don't have {name} any more")
        return {"path": found[name]["Filename"], "sha256": found[name]["SHA256"]}

    chosen = {key: pin(name) for key, name in PACKAGES.items()}
    release = re.search(r"\blinux-image-([0-9.-]+-generic)\b", found.get(KERNEL, {}).get("Depends", ""))
    if not release:
        raise Trouble(f"Ubuntu's {KERNEL} doesn't say which kernel it is")
    chosen["image"], chosen["modules"] = (pin(f"linux-{part}-{release[1]}") for part in ("image", "modules"))
    if version(chosen["image"]) != version(chosen["modules"]):
        raise Trouble("Ubuntu's kernel and its modules are of different versions")
    for key, new in chosen.items():
        name, ours = PACKAGES.get(key, KERNEL), version(have[key])
        if not newer(ours, version(new)):
            continue
        # A list names only the newest version of a package. While that is still
        # watched, the one before it, which Sona has, is on no list.
        if name not in tried or not newer(tried[name]["Version"], ours):
            raise Trouble(f"Ubuntu has {os.path.basename(new['path'])} as the newest, but Sona has version "
                          f"{ours}. Did Ubuntu take that back? A person has to look")
        chosen[key] = have[key]
    if chosen["shim"] != have["shim"] and not fits(chosen["shim"]):
        say(f"Ubuntu's shim {version(chosen['shim'])} is not signed with Microsoft's key of 2011, so PCs from "
            f"before 2023 would not start with it. Sona keeps {version(have['shim'])}.")
        chosen["shim"] = have["shim"]
    return chosen


# ----- the work -----

def say(text):
    print(f"secure-boot/refresh.py: {text}", file=sys.stderr, flush=True)


def write(pins):
    PINS.write_text(json.dumps(pins, indent=2) + "\n")


def fingerprint(name):
    """What the files that Sona takes out of the packages have for a
    fingerprint: Nix unpacks them, with the checks of ubuntu.nix, and says so."""
    said = subprocess.run([*NIX, "build", "--no-link", "--print-build-logs", f"{HERE.parent}#sona-ubuntu-{name}"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace").stderr
    for wrong, right in re.findall(r"specified:\s*(\S+)\s+got:\s*(\S+)", said):
        if wrong == FAKE:
            return right
    # What the check said, or else what Nix did.
    told = [s.split("> ", 1)[1] for s in said.splitlines() if re.match(r"(sona-ubuntu-loader|linux-ubuntu-\S+)> ", s)]
    raise Trouble(" ".join((told or said.strip().splitlines() or ["no reason given"])[-3:]))


def main(arguments):
    if arguments not in ([], ["--look"]):
        sys.exit(__doc__)
    if any(not shutil.which(tool) for tool in TOOLS) and "SONA_REFRESH_TOOLS" not in os.environ:
        os.environ["SONA_REFRESH_TOOLS"] = "from Nix"
        command = [*NIX, "shell", "--inputs-from", str(HERE.parent),
                   *(f"nixpkgs#{package}" for package in sorted(set(TOOLS.values()))),
                   "--command", sys.executable, __file__, *arguments]
        os.execvp(command[0], command)

    before = PINS.read_text()
    have = json.loads(before)
    with tempfile.TemporaryDirectory(prefix="ubuntu-") as folder:
        suites = [SUITE, SUITE + "-updates", SUITE + "-security"]
        with concurrent.futures.ThreadPoolExecutor() as pool:
            asked = [pool.submit(packages, suite, Path(folder)) for suite in suites]
            entries = [entry for answer in asked for entry in answer.result()]
    chosen = choose(entries, have, shim_for_all)
    if all(chosen[key] == have[key] for key in chosen):
        say(f"Sona has the newest already: {words(chosen)}.")
        return
    if arguments:
        print(words(chosen))
        return
    pins = {"version": words(chosen), **chosen, "loader": have["loader"], "kernel": have["kernel"]}
    try:
        # The kernel's checks need the loader, so that comes first.
        for name, parts in (("loader", ("grub", "shim")), ("kernel", ("image", "modules"))):
            if any(chosen[part] != have[part] for part in parts):
                pins[name] = FAKE
                write(pins)
                pins[name] = fingerprint(name)
        write(pins)
    except BaseException:
        PINS.write_text(before)
        raise
    say(f"{have['version']} → {pins['version']}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Trouble as trouble:
        sys.exit(f"secure-boot/refresh.py: error: {trouble}")

#!/usr/bin/env python3
"""checks/secure-boot-refresh-test.py [SONA-FOLDER]

How Sona gets Ubuntu's newest signed kernel, GRUB and shim
(secure-boot/refresh.py): only from a list that Ubuntu's own key signed and that
is not an old one; the kernel that Ubuntu itself installs, with modules of the
same version; nothing that Ubuntu still tries on a part of its computers; never
back to an older version; and never a shim with which PCs from before 2023
would not start. Ubuntu's lists, its key and Nix are stand-ins. It needs gpg
and dpkg."""

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import types

TOP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("refresh", TOP / "secure-boot" / "refresh.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
SCRATCH = tempfile.TemporaryDirectory(prefix="ub-")       # gone when the test ends
FOLDER = Path(SCRATCH.name)
failures, spoken = [], []
m.say = spoken.append


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or more == "" else f": {more}"))
    if not ok:
        failures.append(what)


def trouble(do, *arguments):
    """What it says when it goes wrong."""
    try:
        return f"nothing went wrong: {do(*arguments)}"
    except m.Trouble as why:
        return str(why)


# ----- what is in Sona now -----

pins = json.loads((TOP / "secure-boot" / "ubuntu.json").read_text())
check("ubuntu.json says the versions that its files have", pins["version"] == m.words(pins), pins["version"])
check("its fingerprints are real ones", all(pins[k].startswith("sha256-") and pins[k] != m.FAKE
                                           for k in ("loader", "kernel")))
(FOLDER / "real.gpg").write_bytes(m.keyring(m.KEY.read_text()))


def gpg(home, *arguments, **more):
    return subprocess.run(["gpg", "--homedir", home, "--batch", "--quiet", "--passphrase", "", "--pinentry-mode",
                           "loopback", *arguments], check=True, capture_output=True, **more).stdout


def fingerprint_of(home, *arguments):
    listed = gpg(home, "--with-colons", *arguments).decode().splitlines()
    return next(line for line in listed if line.startswith("fpr:")).split(":")[9]


def new_key(name):
    home = FOLDER / name
    home.mkdir(mode=0o700)
    gpg(home, "--quick-generate-key", f"{name} <{name}@example.invalid>", "ed25519", "sign", "never")
    return home


ours, theirs = new_key("ours"), new_key("theirs")
check("the key in Sona is Ubuntu's archive key", fingerprint_of(ours, "--show-keys", FOLDER / "real.gpg") == m.SIGNER)

# ----- the lists -----

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)


def signed(home, suite="resolute-updates", *, origin="Ubuntu", age=timedelta(hours=6)):
    text = (f"Origin: {origin}\nLabel: Ubuntu\nSuite: {suite}\nDate: {format_datetime(NOW - age, usegmt=True)}\n"
            f"SHA256:\n {'a' * 64} 1088728 {m.LIST}\n")
    return gpg(home, "--clearsign", input=text.encode())


m.KEY, m.SIGNER = FOLDER / "ours.asc", fingerprint_of(ours, "--list-keys")
m.KEY.write_bytes(gpg(ours, "--armor", "--export"))


def read(text, suite="resolute-updates"):
    folder = Path(tempfile.mkdtemp(dir=FOLDER))
    return trouble(m.checked, suite, text, folder, NOW)


said = read(signed(ours))
check("a list that Ubuntu signed today is read", said.startswith("nothing went wrong") and m.LIST in said, said)
said = read(signed(theirs))
check("one that somebody else signed is not", said.startswith("gpgv did not work"), said)
said = read(signed(ours).replace(b"Label: Ubuntu", b"Label: Ubunto"))
check("one that was changed on the way is not", said.startswith("gpgv did not work"), said)
both = FOLDER / "both.asc"
both.write_bytes(gpg(ours, "--armor", "--export"))
gpg(theirs, "--import", input=both.read_bytes())
m.KEY = FOLDER / "two.asc"
m.KEY.write_bytes(gpg(theirs, "--armor", "--export"))
said = read(signed(theirs))
check("nor one by another key, should the file have two", "unexpected key" in said, said)
m.KEY = FOLDER / "ours.asc"
said = read(signed(ours, "resolute-security"))
check("another list than the one that was asked for is not", "not the list resolute-updates" in said, said)
said = read(signed(ours, origin="LP-PPA"))
check("nor one of somebody's own archive", "not the list" in said, said)
said = read(signed(ours, age=timedelta(days=9)))
check("an old list is not, as it hides what is newer", "is of 2026-12-17" in said, said)
said = read(signed(ours, age=timedelta(days=-1)))
check("nor one of tomorrow", "is of 2026-12-27" in said, said)
said = read(signed(ours, "resolute", age=timedelta(days=247)), "resolute")
check("but the first list of all stays as it was", said.startswith("nothing went wrong"), said)

# ----- which ones -----


def entry(name, version, **more):
    return {"Package": name, "Version": version, "Filename": f"pool/main/x/x/{name}_{version}_amd64.deb",
            "SHA256": f"of {name} {version}", **{k.replace("_", "-"): v for k, v in more.items()}}


def kernel(number, modules=None, **more):
    release = f"7.0.0-{number}-generic"
    return [entry("linux-image-" + release, f"7.0.0-{number}.{number}", **more),
            entry("linux-modules-" + release, modules or f"7.0.0-{number}.{number}", **more)]


def meta(number, **more):
    return entry("linux-image-generic", f"7.0.0-{number}.{number}",
                 Depends=f"linux-image-7.0.0-{number}-generic, linux-modules-7.0.0-{number}-generic, linux-firmware",
                 **more)


GRUB, SHIM = entry("grub-efi-amd64-signed", "1.215+2.14-2ubuntu1"), entry("shim-signed", "1.59+15.8-0ubuntu2")
FIRST = [GRUB, SHIM, *kernel(9), meta(9)]
HAVE = m.choose(FIRST, {key: {"path": "x_0_x", "sha256": ""} for key in ("grub", "shim", "image", "modules")},
                fits=lambda pin: True)
check("the four packages are found", [m.version(HAVE[k]) for k in ("grub", "shim", "image", "modules")]
      == ["1.215+2.14-2ubuntu1", "1.59+15.8-0ubuntu2", "7.0.0-9.9", "7.0.0-9.9"], str(HAVE))
check("with their places and fingerprints", HAVE["image"] == {
    "path": "pool/main/x/x/linux-image-7.0.0-9-generic_7.0.0-9.9_amd64.deb",
    "sha256": "of linux-image-7.0.0-9-generic 7.0.0-9.9"}, str(HAVE["image"]))


def chosen(*more, fits=lambda pin: True):
    return m.words(m.choose([*FIRST, *more], HAVE, fits=fits))


OLD = "kernel 7.0.0-9.9, GRUB 1.215+2.14-2ubuntu1, shim 1.59+15.8-0ubuntu2"
check("nothing new: all stays", chosen() == OLD, chosen())
said = chosen(*kernel(10), meta(10))
check("a newer kernel is taken: 10 comes after 9", said == OLD.replace("7.0.0-9.9", "7.0.0-10.10"), said)
said = chosen(*kernel(10), meta(10), *kernel(12))
check("a kernel that Ubuntu doesn't install by itself yet is not", said.startswith("kernel 7.0.0-10.10"), said)
said = chosen(*kernel(10), meta(10, Phased_Update_Percentage="20"))
check("nor one that it still tries on a part of its computers", said == OLD, said)
said = chosen(entry("grub-efi-amd64-signed", "1.215.1+2.14-2ubuntu1.1"))
check("a newer GRUB is taken", "GRUB 1.215.1+2.14-2ubuntu1.1" in said, said)
SHIM_16 = entry("shim-signed", "1.60+16.1-0ubuntu1")
said = chosen(SHIM_16)
check("a newer shim is taken if older PCs start with it", said.endswith("shim 1.60+16.1-0ubuntu1") and not spoken, said)
said = chosen(SHIM_16, *kernel(10), meta(10), fits=lambda pin: "15.8" in pin["path"])
check("if not, the old one stays, and the newer kernel comes all the same",
      said == OLD.replace("7.0.0-9.9", "7.0.0-10.10"), said)
check("and that is said", len(spoken) == 1 and "PCs from before 2023" in spoken[0], str(spoken))


def choose(entries, have=HAVE):
    return trouble(m.choose, entries, have, lambda pin: True)


# Ubuntu's list of updates names only the newest version of a package. While that
# one is tried out, the one before it is not there, and the first list of all
# still has the very first.
NEW_GRUB = entry("grub-efi-amd64-signed", "1.215.1+2.14-2ubuntu1.1")
UPDATED = m.choose([*FIRST, NEW_GRUB, *kernel(10), meta(10)], HAVE, lambda pin: True)
TRIED = [entry("grub-efi-amd64-signed", "1.215.2+2.14-2ubuntu1.2", Phased_Update_Percentage="20"),
         *kernel(11), meta(11, Phased_Update_Percentage="20")]
said = choose([*FIRST, *TRIED], UPDATED)
check("while newer ones are tried out, Sona keeps those that it has", said == f"nothing went wrong: {UPDATED}", said)
said = choose([*FIRST, TRIED[0], *kernel(12), meta(12)], UPDATED)
check("and a newer kernel comes all the same", "1.215.1+2.14" in said and "linux-modules-7.0.0-12-" in said, said)
said = choose([*FIRST, *kernel(10), meta(10), entry("grub-efi-amd64-signed", "1.215.1+2.14-2ubuntu1.1",
                                                    Phased_Update_Percentage="0")], UPDATED)
check("but if Ubuntu stops the one that Sona has, that is trouble", "take that back" in said, said)

said = choose([GRUB, SHIM, *kernel(10, modules="7.0.0-10.11"), meta(10)])
check("a kernel with modules of another version is trouble", "different versions" in said, said)
said = choose([GRUB, SHIM, *kernel(8), meta(8)])
check("an older kernel as the newest is trouble: did Ubuntu take one back?",
      "linux-image-7.0.0-8-generic" in said and "take that back" in said, said)
check("so is a package that is gone", "don't have shim-signed" in choose([GRUB, *kernel(9), meta(9)]))
check("or a kernel that isn't named", "doesn't say which kernel" in choose([GRUB, SHIM, *kernel(9)]))
check("or whose files are not on the list yet", "don't have linux-image-7.0.0-10-generic" in choose([*FIRST, meta(10)]))

# ----- shim's signatures -----

UEFI = " - /C=US/ST=Washington/L=Redmond/O=Microsoft Corporation/CN=Microsoft "
LISTED = {"old": f"signature 1\nimage signature issuers:\n{UEFI}Corporation UEFI CA 2011\n",
          "new": f"signature 1\nimage signature issuers:\n{UEFI}UEFI CA 2023\n"}
LISTED["both"] = LISTED["old"] + LISTED["new"].replace("signature 1", "signature 2")
LISTED["wrong way round"] = LISTED["new"] + LISTED["old"].replace("signature 1", "signature 2")
real_run, m.fetched = m.run, lambda url, digest: b""
for which, fits in (("old", True), ("both", True), ("new", False), ("wrong way round", False)):
    m.run = lambda tool, *arguments: LISTED[which].encode() if tool == "sbverify" else b""
    check(f"a shim with these signatures: {which}. {'It fits' if fits else 'It does not'}",
          m.shim_for_all({"path": "pool/x.deb", "sha256": ""}) is fits)
m.run = real_run

# ----- all of it -----

m.PINS = FOLDER / "ubuntu.json"
START = json.dumps({"version": OLD, **HAVE, "loader": "sha256-old", "kernel": "sha256-old"}, indent=2) + "\n"
m.shutil = types.SimpleNamespace(which=lambda tool: "/bin/" + tool)
m.shim_for_all = lambda pin: True
# Nix finds the fingerprint of what was unpacked to be another than the made-up
# one, or a check of ubuntu.nix says no.
(FOLDER / "bin").mkdir()
nix = FOLDER / "bin" / "nix"
nix.write_text(f"""#!/bin/sh
echo "$*" >> {FOLDER}/asked
for what; do :; done      # the last word
if [ -e {FOLDER}/says-no ] && case "$*" in *kernel) true ;; *) false ;; esac; then
  echo "linux-ubuntu-7.0.0-10-generic> Ubuntu's kernel no longer has the setting IA32_EMULATION=y." >&2
  echo "error: Cannot build '/nix/store/x.drv'." >&2
  exit 1
fi
echo "error: hash mismatch in fixed-output derivation '/nix/store/x.drv':
         specified: {m.FAKE}
            got:    sha256-new-${{what##*-}}" >&2
exit 1
""")
nix.chmod(nix.stat().st_mode | stat.S_IXUSR)
os.environ["PATH"] = f"{FOLDER}/bin:{os.environ['PATH']}"


def whole(*arguments, new=()):
    m.PINS.write_text(START)
    (FOLDER / "asked").write_text("")
    m.packages = lambda suite, folder: [*FIRST, *new] if suite == m.SUITE else []
    spoken.clear()
    return trouble(m.main, list(arguments))


whole()
check("with nothing newer, the file stays as it is", m.PINS.read_text() == START and "newest already" in spoken[0])
whole("--look", new=[*kernel(10), meta(10)])
check("a look writes nothing", m.PINS.read_text() == START and not (FOLDER / "asked").read_text())
whole(new=[*kernel(10), meta(10)])
now = json.loads(m.PINS.read_text())
check("a newer kernel is written down, with its new fingerprint, and the loader keeps its own",
      now["version"].startswith("kernel 7.0.0-10.10, ") and m.version(now["modules"]) == "7.0.0-10.10"
      and (now["loader"], now["kernel"]) == ("sha256-old", "sha256-new-kernel"), str(now))
check("in the same order as before", list(now) == list(json.loads(START)))
check("and it says what changed", spoken and "7.0.0-9.9" in spoken[-1].split("→")[0]
      and "7.0.0-10.10" in spoken[-1].split("→")[1], str(spoken))
whole(new=[*kernel(10), meta(10), SHIM_16])
now = json.loads(m.PINS.read_text())
check("with a new shim, both get a new one",
      (now["loader"], now["kernel"]) == ("sha256-new-loader", "sha256-new-kernel"), str(now))
check("the loader first, as the kernel's checks need it",
      [line.rsplit("-", 1)[1] for line in (FOLDER / "asked").read_text().splitlines()] == ["loader", "kernel"])
(FOLDER / "says-no").touch()
said = whole(new=[*kernel(10), meta(10)])
check("a kernel that lacks what Sona needs is trouble, in the words of the check",
      "no longer has the setting IA32_EMULATION" in said, said)
check("and the file is as it was", m.PINS.read_text() == START)

for home in (ours, theirs):
    subprocess.run(["gpgconf", "--homedir", home, "--kill", "gpg-agent"], capture_output=True)
if failures:
    print(f"\n{len(failures)} failed.")
    sys.exit(1)
print("\nAll good.")

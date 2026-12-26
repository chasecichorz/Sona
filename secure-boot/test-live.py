#!/usr/bin/env python3
"""Starts the install disc on hidden PCs of each kind (machine.py), and looks
which kernel runs, whether Secure Boot is on, and whether Linda speaks.

    nix build .#sona-secure-boot-iso -o /tmp/disc
    python3 secure-boot/test-live.py /tmp/disc/iso/sona-secure-boot.iso NEW-FOLDER [KIND ...]

The kinds (left out: all of them):
    stick-2014      a USB stick in a PC as sold in 2014: Secure Boot on, and
                    only Microsoft's keys of 2011
    cd-2014         the disc on a CD in it
    partition-2014  a stick whose CD start record is gone, so that the firmware
                    has to use the partition table, as many do
    record-2014     a stick whose partition table is gone, so that it has to
                    use the CD start record
    stick-updated   the same PC with every update until today (with
                    --refused FILE also Microsoft's newest list of what must
                    not start any more)
    stick-off       Secure Boot switched off
    stick-bios      a PC of 2008 without UEFI, with 4 GB of memory
    cd-bios         the disc on a CD in it
    unsigned        Secure Boot on, and the regular kernel asked for by hand:
                    GRUB must refuse it
    stick-2023      a PC that knows only Microsoft's keys of 2023: its firmware
                    must refuse the disc. (Nothing of Ubuntu's starts there
                    yet. When this one fails, it is good news.)

In NEW-FOLDER are, for each, the serial line, a picture of the screen, the
recorded sound (KIND.wav) and what whisper heard in it (KIND.txt).
"""

import argparse
import concurrent.futures
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave

import machine

UBUNTU, REGULAR = r"\d+\.\d+\.\d+-\d+-generic", r"\d+\.\d+(\.\d+)?"
# Processors: a PC of 2014 (Haswell) and one of 2008 (Penryn).
KINDS = {
    "stick-2014": dict(keys="2014", kernel=UBUNTU, cpu="Haswell-noTSX"),
    "cd-2014": dict(keys="2014", kernel=UBUNTU, cpu="Haswell-noTSX", plug=machine.cd),
    "partition-2014": dict(keys="2014", kernel=UBUNTU, cpu="Haswell-noTSX", without="record"),
    "record-2014": dict(keys="2014", kernel=UBUNTU, cpu="Haswell-noTSX", without="table"),
    "stick-updated": dict(keys="updated", kernel=UBUNTU, cpu="Haswell-noTSX"),
    "stick-off": dict(keys="2014", secure_boot=False, kernel=REGULAR, cpu="Haswell-noTSX"),
    "stick-bios": dict(keys=None, kernel=REGULAR, cpu="Penryn"),
    "cd-bios": dict(keys=None, kernel=REGULAR, cpu="Penryn", plug=machine.cd),
    "unsigned": dict(keys="2014", refuse="GRUB"),
    "stick-2023": dict(keys="2023", refuse="firmware"),
}


def beeps(wav):
    """How often the PC speaker beeped at 440 Hz in the first half minute."""
    import array
    import math
    with wave.open(str(wav)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        samples = array.array("h", w.readframes(30 * rate))[::channels]
    step, count, was = rate // 50, 0, False
    for at in range(0, len(samples) - step, step):
        part = samples[at:at + step]
        total = sum(x * x for x in part) / step
        turn = 2 * math.pi * 440 / rate
        real = sum(x * math.cos(turn * i) for i, x in enumerate(part)) * 2 / step
        imaginary = sum(x * math.sin(turn * i) for i, x in enumerate(part)) * 2 / step
        now = total > 10000 and (real * real + imaginary * imaginary) / 2 > total / 2
        count += now and not was
        was = now
    return count


def try_kind(kind, iso, out, refused):
    plan = KINDS[kind]
    lines, ok = [], True

    def check(good, what):
        nonlocal ok
        ok = ok and bool(good)
        lines.append(f"{'ok  ' if good else 'FAIL'} {kind}: {what}")

    with tempfile.TemporaryDirectory(prefix="sb-", dir="/tmp") as folder:
        folder = Path(folder)
        drive, form = iso, "raw"
        if "without" in plan:
            # A thin copy, without the partition tables or without the name
            # that makes the CD start record one. (The rest of the record
            # stays: a disc with a hole there can't be read any more.)
            drive, form = folder / "changed.qcow2", "qcow2"
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-b", iso, "-F", "raw", drive], check=True)
            at, size = (17 * 2048, 512) if plan["without"] == "record" else (0, 16 * 2048)
            with open(iso, "rb") as disc:
                disc.seek(at)
                part = disc.read(size)
            name = b"EL TORITO SPECIFICATION"
            part = part.replace(name, bytes(len(name))) if name in part else bytes(size)
            (folder / "part").write_bytes(part)
            subprocess.run(["qemu-io", "-c", f"write -s part {at} {size}", drive], check=True, cwd=folder,
                           stdout=subprocess.DEVNULL)
        settings = plan["keys"] and machine.firmware(
            folder, plan["keys"], secure_boot=plan.get("secure_boot", True),
            refused=refused if plan["keys"] == "updated" else None)
        with machine.Machine(folder, kind, plan.get("plug", machine.stick)(drive, form), settings=settings,
                             cpu=plan.get("cpu", "host"), record="kernel" in plan) as m:
            try:
                m.wait_for_firmware()
                if plan.get("refuse") == "firmware":
                    said = m.wait_for("Access Denied", "Security Violation", "Sona, with Secure Boot", limit=40)
                    check(said in ("Access Denied", "Security Violation"), "the firmware refuses the disc")
                elif plan.get("refuse") == "GRUB":
                    check(m.wait_for("Sona, with Secure Boot"), "GRUB shows its menu")
                    # The regular kernel's place on the disc, typed at GRUB's
                    # command line.
                    menu = subprocess.run(["bsdtar", "-xOf", iso, "boot/grub/grub.cfg"], check=True,
                                          stdout=subprocess.PIPE, text=True).stdout
                    kernel = re.search(r"^\s*linux (\S+)", menu, re.M)[1]
                    m.press("c", pause=1)
                    m.type(f"linux {kernel}")
                    m.press("ret")
                    check(m.wait_for("bad shim lock signature", limit=30), "GRUB refuses the regular kernel")
                else:
                    came = m.wait_for("Sona, with Secure Boot", "Sona with Ubuntu's kernel", "Automatic boot in")
                    seconds = time.monotonic() - m.began
                    check(came and seconds < 20, f"the disc's menu comes (after {seconds:.0f} seconds)")
                    m.press("ret")
                    seconds = m.wait_for_system()
                    linda = machine.linda_runs(m, "nixos")
                    time.sleep(25)      # what she says first
                    found = machine.state(m)
                    lines.append(f"     {kind}: kernel {found['Kernel']} after {seconds} seconds, {found['Processor']}, "
                                 f"{found['Firmware']}, Secure Boot {found.get('SecureBoot', 'unknown')}, "
                                 f"lockdown {found['Lockdown']}")
                    on = plan["keys"] and plan.get("secure_boot", True)
                    check(re.fullmatch(plan["kernel"], found["Kernel"]),
                          "Ubuntu's kernel runs" if plan["kernel"] == UBUNTU else "the regular kernel runs")
                    check(found["Firmware"] == ("UEFI" if plan["keys"] else "BIOS"), "started as it should")
                    if on:
                        check(found.get("SecureBoot") == "1" and found.get("SetupMode") == "0", "Secure Boot is on")
                        check(found["Lockdown"] == "integrity", "the kernel is locked down")
                        check(found["Unsigned"] == "0", "every module is signed")
                    else:
                        check(found.get("SecureBoot", "0") == "0", "Secure Boot is off")
                    check(found["Desktop"] == "active", "the desktop runs")
                    check(linda, "Linda runs")
            except (OSError, RuntimeError, TimeoutError) as error:
                check(False, str(error))
        if "kernel" in plan and (folder / f"{kind}.wav").exists():
            wav = folder / f"{kind}.wav"
            if plan["keys"]:
                count = beeps(wav)
                check(count == 2, f"the start menu beeps twice (heard: {count})")
            said = machine.heard(wav)
            if said is None:
                lines.append(f"     {kind}: no whisper model here, so nobody listened")
            else:
                (folder / f"{kind}.txt").write_text(said + "\n")
                check(len(said.split()) > 12, f"Linda is heard: {said[:300]}")
        for file in folder.glob(f"{kind}.*"):
            shutil.copy(file, out)
    print("\n".join(lines), flush=True)
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("iso", type=Path)
    parser.add_argument("out", type=Path, help="a new folder")
    parser.add_argument("kinds", nargs="*", metavar="KIND")
    parser.add_argument("--refused", type=Path, help="Microsoft's list (DBXUpdate-amd64.bin)")
    parser.add_argument("--at-once", type=int, default=3, help="how many PCs run at once (4 GB of memory each)")
    options = parser.parse_args()
    if unknown := set(options.kinds) - set(KINDS):
        parser.error("no such kind: " + ", ".join(sorted(unknown)))
    machine.TOOLS["bsdtar"] = "libarchive"
    machine.with_tools()
    os.environ["SONA_OVMF"] = str(machine.ovmf())
    options.out.mkdir()
    iso, refused = options.iso.resolve(strict=True), options.refused and options.refused.resolve(strict=True)
    with concurrent.futures.ThreadPoolExecutor(options.at_once) as pool:
        good = list(pool.map(lambda kind: try_kind(kind, iso, options.out, refused), options.kinds or KINDS))
    print("ALL PASSED" if all(good) else "FAILED")
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())

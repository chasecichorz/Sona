#!/usr/bin/env python3
"""without-window.py: what the installer does after its pages, without its
window.

It runs the installer's own code (MAIN: lib/calamares/modules/nixos/main.py
of calamares-nixos-extensions, as patch-calamares.py left it), and stands in
for Calamares, which that code asks for the person's answers. So nothing that
wants to know what the installer does needs a copy of it. A copy was wrong
twice: tools/test-install-disc.py wrote a new computer's settings itself,
without some lines that the installer writes. Because of them Minimal Sona
could not be installed (until December 20, 2026), nor Full Sona without the
internet (December 26), and the test said that all was well.

    without-window.py install MAIN < ANSWERS

installs Sona: on the install disc, as root, with the new disk mounted at
ANSWERS["rootMountPoint"]. What comes before and after that, the disk and the
passwords, Calamares does itself. (tools/test-install-disc.py)

    without-window.py settings MAIN FOLDER VERSION < COMPUTERS

installs nothing. It writes the settings of new computers, {NAME: COMPUTER},
as FOLDER/NAME/etc/nixos/configuration.nix, for NixOS VERSION. A COMPUTER has
"answers", and may have what the installer finds by itself: "graphics" (as
graphics() in sona-hardware.py gives them), "laptop", and "machines" (true:
the lines for every virtual machine that the installer knows).
(offline-install.nix)

ANSWERS have the names that Calamares' pages give them, such as "username",
"localeConf" and "partitions"; "also" is for lines to add to the settings."""

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import types


class Written(Exception):
    """The settings are written, and no more is wanted."""


def load(main, answers, run, say, progress):
    """The installer's code, with a stand-in for what it imports from Calamares."""
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(value=answers.get, insert=answers.__setitem__)
    calamares.job = types.SimpleNamespace(setprogress=progress)
    calamares.utils = types.SimpleNamespace(
        gettext_path=lambda: "", gettext_languages=lambda: [], host_env_process_output=run,
        debug=say, warning=say, error=say)
    sys.modules["libcalamares"] = calamares
    spec = importlib.util.spec_from_file_location("sona_installer", main)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install(main, answers):
    began = time.monotonic()

    def say(text):
        print(text, flush=True)

    def run(command, callback=None, words=None):
        if words is not None and command[-1].endswith("/configuration.nix"):
            words = words.replace("\n  system.stateVersion", answers.get("also", "") + "\n  system.stateVersion")
        subprocess.run(command, input=None if words is None else words.encode(), check=True)
        return 0

    installer = load(main, answers, run, say,
                     lambda done: say(f"SONA-PROGRESS {time.monotonic() - began:.0f} {done:.4f}"))
    fault = installer.run()     # nothing, or what the window says about it
    if fault:
        say("\n".join(fault))
    return 1 if fault else 0


def settings(main, folder, version, computers):
    for name, computer in computers.items():
        root = os.path.join(folder, name)
        os.makedirs(os.path.join(root, "etc", "nixos"))

        def write(path, words):
            with open(path, "w", encoding="utf-8") as f:
                f.write(words)

        def run(command, callback=None, words=None):
            if command[:2] == ["cp", "/dev/stdin"]:
                write(command[2], words)
                if command[2].endswith("/configuration.nix"):
                    open_questions = set(re.findall(r"@@(\w+)@@", words))
                    if open_questions:
                        sys.exit(f"without-window: {name} has no answer to a question that the installer asks: "
                                 + ", ".join(sorted(open_questions)))
                    raise Written
            return 0

        def output(command, **more):
            if "nixos-generate-config" in command:
                write(os.path.join(root, "etc", "nixos", "hardware-configuration.nix"), "{ }\n")
            return b""

        installer = load(main, {**computer["answers"], "rootMountPoint": root}, run,
                         lambda text: None, lambda done: None)
        # Nothing is really run here, and this computer's own hardware is
        # not looked at.
        installer.subprocess = types.SimpleNamespace(
            check_output=output, getoutput=lambda command: version, STDOUT=subprocess.STDOUT,
            CalledProcessError=subprocess.CalledProcessError)
        installer.graphics = lambda sysfs="": [tuple(card) for card in computer.get("graphics", [])]
        installer.is_laptop = lambda sysfs="": computer.get("laptop", False)
        installer.module_loaded = lambda driver, sysfs="": True
        installer.secure_boot = lambda sysfs="": False
        for_one = installer.sona_hardware

        def for_all():
            machines = {tuple(guest["lines"]): kind for kind, guest in installer.GUESTS.items()}
            text = []
            for machine in machines.values() if computer.get("machines") else [""]:
                installer.virtual_machine = lambda: machine
                text.append(for_one())
            return "".join(text)

        installer.sona_hardware = for_all
        try:
            fault = installer.run()
        except Written:
            continue
        sys.exit(f"without-window: no settings were written for {name}: {fault}")
    return 0


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "install":
        return install(sys.argv[2], json.load(sys.stdin))
    if len(sys.argv) == 5 and sys.argv[1] == "settings":
        return settings(sys.argv[2], sys.argv[3], sys.argv[4], json.load(sys.stdin))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

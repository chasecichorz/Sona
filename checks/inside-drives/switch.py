#!/usr/bin/env python3
# SONA-STANDIN: nixos-rebuild in checks/inside-drives-vm-test.py's machine only.
#
# Nothing is built in the machine. The test's machine was built with one
# system for each step of the test (specialisation drives0 to drives5,
# from checks/inside-drives/N/sona-hardware.json, through sona-extra.nix as
# on a real Sona). This takes the drives Sona Manager has just written in
# /etc/nixos/sona-hardware.json and switches, for real, to the system that
# was built from exactly those drives (switch-to-configuration test: it
# mounts what is new and unmounts what went). When Sona Manager wrote
# anything else, no system matches, and this fails, as a build would.
import json
import os
import subprocess
import sys

with open("/var/log/sona-test-rebuild.log", "a") as log:
    log.write("nixos-rebuild " + " ".join(sys.argv[1:]) + "\n")
try:
    with open("/etc/nixos/sona-hardware.json") as f:
        wanted = json.load(f).get("drives") or {}
except (OSError, ValueError):
    wanted = {}
base = open("/var/lib/sona-test/base").read().strip()
systems = {"": base}
for name in sorted(os.listdir(os.path.join(base, "specialisation"))):
    systems[name] = os.path.join(base, "specialisation", name)
for name, top in systems.items():
    try:
        with open(os.path.join(top, "etc", "sona-test", "sona-hardware.json")) as f:
            built = json.load(f).get("drives") or {}
    except (OSError, ValueError):
        built = {}
    if built == wanted:
        print(f"stand-in nixos-rebuild: switching to {name or 'the system with no drives'}",
              flush=True)
        sys.exit(subprocess.run([os.path.join(top, "bin", "switch-to-configuration"),
                                 "test"]).returncode)
print("error: stand-in nixos-rebuild: no system was built for these drives: "
      + json.dumps(wanted, sort_keys=True), flush=True)
sys.exit(1)

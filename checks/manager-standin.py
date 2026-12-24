#!/usr/bin/env python3
# SONA-STANDIN: logs its name and arguments, changes nothing real.
# checks/manager-no-terminal-test.py's stand-in for every program Sona Manager
# could change something with (flake.nix, the manager-window check links each
# name to this file). Each one writes its name and arguments to
# $STANDIN_CALLS, and some answer the way the real one would.
import json, os, sys
name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
with open(os.environ.get("STANDIN_CALLS") or os.path.join(os.path.dirname(os.path.realpath(sys.argv[0])), "calls"), "a") as f:
    f.write(name + " " + " ".join(args) + "\n")
KIDS_TILES = "kids" in args and args[args.index("kids") + 1:args.index("kids") + 2] == ["tiles"]
if name == "fprintd-verify":
    print("Using device /net/reactivated/Fprint/Device/0")
    print("Verify result: verify-match (done)")
elif name == "fprintd-enroll":
    print("Enroll result: enroll-stage-passed")
    print("Enroll result: enroll-stage-passed")
    print("Enroll result: enroll-completed")
elif name == "sona-sound" and args[:1] in (["follow"], ["ask"]):
    path = os.path.expanduser("~/.config/sona/sound.json")
    try:
        data = json.load(open(path))
    except (OSError, ValueError):
        data = {}
    if args[1:2] in (["on"], ["off"]):
        data[args[0]] = args[1] == "on"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(data, open(path, "w"))
    print("on" if data.get(args[0]) is not False else "off")
elif name == "sona-tray" and args in (["on"], ["off"]):
    print("Programs are offered the system tray." if args == ["on"] else
          "Programs are no longer offered the system tray.")
elif name == "sona-wifi" and args[:1] == ["check"]:
    print("No Wi-Fi drops from 6 GHz in the last hour.")
elif name == "systemctl" and "is-active" in args:
    print("inactive")
    sys.exit(3)
elif name in ("pkexec", "sudo") and KIDS_TILES:
    # "sona kids tiles NAME [save | reset]", which root runs as the child:
    # here the real sona-kids, in the child's made-up home folder.
    import subprocess
    rest = args[args.index("kids") + 2:]
    env = dict(os.environ, HOME=os.path.join(os.environ["STANDIN_KIDS_HOMES"], rest[0]))
    env.pop("XDG_CONFIG_HOME", None)
    got = subprocess.run([os.environ["STANDIN_SONA_KIDS"], "tiles", *rest[1:]], env=env,
                         stdin=sys.stdin, capture_output=True, text=True)
    sys.stdout.write(got.stdout)
    sys.stdout.write(got.stderr)
    sys.exit(got.returncode)
elif name == "pkexec" and "user-shell" in args:
    # "sona user-shell NAME SHELL" through the password window; the real one
    # rebuilds the computer.
    who, shell = args[args.index("user-shell") + 1:][:2]
    print(f"{who}'s terminal shell is {shell.capitalize()} now. Terminals opened from now on "
          "start it.")
elif name == "pkexec" and "tailscale-operator" in args:
    print("Done: " + args[-1] + " can sign Tailscale in.")
elif name in ("sudo", "pkexec"):
    print("stand-in: no root here")
    sys.exit(1)
elif name == "tailscale" and args[:1] == ["up"]:
    import time
    print("", flush=True)
    print("To authenticate, visit:", flush=True)
    print("", flush=True)
    print("\thttps://login.tailscale.com/a/1a2b3c4d", flush=True)
    time.sleep(20)
    print("Success.", flush=True)

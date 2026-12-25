#!/usr/bin/env python3
"""What may go into Sona's store of ready-built parts (ready-built.py)?

    ready-built-test.py ROOT

Run by Nix as a part of the check "programs". Made-up parts, no network."""

import importlib.util
import os
import sys

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("ready_built", os.path.join(sys.argv[1], "ready-built.py"))
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)
failures = 0


def check(what, got, wanted):
    global failures
    print(("ok   " if got == wanted else "FAIL ") + what + ("" if got == wanted else f": {got}, not {wanted}"))
    failures += got != wanted


def part(name):
    return f"/nix/store/{abs(hash(name)):032d}-{name}"


def chosen(parts, at_nixos=(), at_sona=()):
    """(what is uploaded, in order; {what is not: why})"""
    new, out = rb.choose({part(p): [part(n) for n in needs] for p, needs in parts.items()},
                         {part(p) for p in at_nixos}, {part(p) for p in at_sona})
    return [rb.name_of(p) for p in new], {rb.name_of(p): why for p, why in out.items()}


glibc = "glibc-2.44"
check("what a part needs goes up before it; what NixOS has does not",
      chosen({"fenrir-1": ["voice-1", glibc], "voice-1": [glibc], glibc: []}, at_nixos=[glibc]),
      (["voice-1", "fenrir-1"], {}))
check("what Sona's store has is not put up again",
      chosen({"fenrir-1": ["voice-1"], "voice-1": []}, at_sona=["voice-1"]), (["fenrir-1"], {}))
check("what is not ours to pass on stays out, and so does what needs it",
      chosen({"talk-window-1": ["teamtalk-5"], "teamtalk-5": [], "voice-1": []}),
      (["voice-1"], {"teamtalk-5": "it is not ours to pass on", "talk-window-1": "it needs teamtalk-5"}))
check("Steam Audio is free, unlike Steam",
      chosen({"sona-mud-1.0": ["steam-audio-4.8.1"], "steam-audio-4.8.1": [], "steam-1.0": []}),
      (["steam-audio-4.8.1", "sona-mud-1.0"], {"steam-1.0": "it is not ours to pass on"}))
check("codex-acp is free: without a Codex in it, it goes up",
      chosen({"codex-acp-2.9.0": ["nothing-here"], "nothing-here": []}),
      (["nothing-here", "codex-acp-2.9.0"], {}))
check("with one in it, it does not",
      chosen({"codex-acp-2.9.0": ["codex-0.180.0"], "codex-0.180.0": []}),
      ([], {"codex-0.180.0": "it is not ours to pass on", "codex-acp-2.9.0": "it needs codex-0.180.0"}))
sys.exit(1 if failures else 0)

#!/usr/bin/env python3
"""Does Codex's voice part find the speaker and the microphone?

    codex-voice-test.py CODEX PIPEWIRE

CODEX is the folder of the Codex package, PIPEWIRE that of PipeWire. Run by
Nix as a part of the check "codex-window".

Codex listens and speaks through a small program of its own
(codex-resources/voice). As OpenAI ships it, that program looks for the way
to the sound system in /usr. On NixOS it found no speaker and no microphone
there, and said nothing about it (codex.nix has the cure). So this starts
the program the way Codex does, beside a PipeWire that has nothing to do
with the computer's own sound, and asks what it can hear and speak with.
A real talk needs an account and is not tried here."""

import json
import os
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import time

CODEX, PIPEWIRE = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
VOICE = os.path.join(CODEX, "codex-resources", "voice", "bin", "codex-voice-host")
SCRATCH = tempfile.mkdtemp(prefix="cv-")
os.chmod(SCRATCH, 0o700)
# Nothing of the person's own session: not their sound, not their D-Bus.
OWN = {"HOME": SCRATCH, "XDG_RUNTIME_DIR": SCRATCH, "PATH": os.environ.get("PATH", "")}
# What Codex gives the program (codex-rs/realtime-webrtc, RUNTIME_ENVIRONMENT).
GIVEN = {"GST_PLUGIN_PATH": "", "GST_PLUGIN_PATH_1_0": "", "GST_PLUGIN_SYSTEM_PATH": "",
         "GST_PLUGIN_SYSTEM_PATH_1_0": "", "GST_REGISTRY": "/dev/null",
         "GST_REGISTRY_UPDATE": "no", "GST_REGISTRY_FORK": "no"}
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"), flush=True)
    if not ok:
        failures.append(what)


def ask(message):
    """One question and its answer: a length of four bytes, then JSON."""
    def read(size):
        got = b""
        while len(got) < size:
            if not select.select([voice.stdout], [], [], 30)[0]:
                raise EOFError(f"no answer to {message['type']}")
            more = os.read(voice.stdout.fileno(), size - len(got))
            if not more:
                raise EOFError(f"it stopped at {message['type']}, code {voice.wait()}")
            got += more
        return got
    words = json.dumps(message).encode()
    voice.stdin.write(struct.pack(">I", len(words)) + words)
    return json.loads(read(struct.unpack(">I", read(4))[0]))


sound = subprocess.Popen([os.path.join(PIPEWIRE, "bin", "pipewire")], env=OWN, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
voice = None
try:
    until = time.monotonic() + 30
    while not os.path.exists(os.path.join(SCRATCH, "pipewire-0")) and time.monotonic() < until:
        time.sleep(0.05)
    check("a PipeWire of the test's own runs", os.path.exists(os.path.join(SCRATCH, "pipewire-0")))
    build = subprocess.run([VOICE, "--build-commit"], env=OWN, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=60).stdout.strip()
    with open(os.path.join(SCRATCH, "words"), "w+b") as words:
        voice = subprocess.Popen([VOICE], env=OWN | GIVEN, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=words, bufsize=0)
        try:
            check("the voice part starts", ask({"type": "hello", "protocol": 1, "buildCommit": build})
                  == {"type": "ready"})
            check("its sound programs load", ask({"type": "initializeRuntime"}) == {"type": "runtimeReady"})
            for kind, name in (("output", "speaker"), ("input", "microphone")):
                found = ask({"type": "listDevices", "kind": kind}).get("devices") or []
                check(f"it finds the {name} chosen in Sona", [
                    (d["name"], d["isDefault"]) for d in found] == [
                        ("The speaker and microphone chosen in Sona", True)], json.dumps(found))
            check("it ends by itself", ask({"type": "close"}) == {"type": "closed"} and voice.wait(30) == 0)
        except (EOFError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as trouble:
            check("the voice part answers", False, str(trouble))
        if failures:
            words.seek(0)
            print(words.read().decode(errors="replace")[-3000:])
finally:
    for program in (voice, sound):
        if program and program.poll() is None:
            program.terminate()
            program.wait(30)
    shutil.rmtree(SCRATCH, ignore_errors=True)
if failures:
    sys.exit(1)
print("Codex can hear and speak through the computer's sound system.")

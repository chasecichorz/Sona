# checks/voices-heard-test.py: old speech engines, asked to say a sentence:
# is there really speech in what they make?
#
#     python3 checks/voices-heard-test.py WORK NAME=COMMAND ...
#
# Each COMMAND writes sound: {out} in it stands for the file. A name ending
# in ":RATE" (dectalk:11025) means that the file is plain 16-bit sound at
# that rate, any other that it is a WAV file. Nothing is played, and it
# needs no screen, no sound card and no network.
#
# Why it matters: the daily version refresh (refresh.nix) brings new
# versions of these by itself, and the core's own test only listens to the
# voices that every computer has. An engine that builds can still say
# nothing, and then the person who chose it sits in silence.

import array
import math
import os
import shlex
import subprocess
import sys
import wave

LOUD = 300          # of 32767: speech is far above, silence and hum below
SHORTEST = 0.8      # seconds of it that the sentence must have at least
work, voices = sys.argv[1], sys.argv[2:]
failures = []

for voice in voices:
    name, command = voice.split("=", 1)
    name, _, rate = name.partition(":")
    out = os.path.join(work, name + ".sound")
    r = subprocess.run([part.replace("{out}", out) for part in shlex.split(command)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                       timeout=300)
    why, heard, length = "", 0.0, 0.0
    if r.returncode != 0:
        why = f"it ended with code {r.returncode}"
    elif not os.path.exists(out):
        why = "it made no sound file"
    else:
        channels, wide = 1, 2
        if rate:
            with open(out, "rb") as f:
                data = f.read()
        else:
            with wave.open(out) as f:
                rate, channels, wide = f.getframerate(), f.getnchannels(), f.getsampwidth()
                data = f.readframes(f.getnframes())
        if wide == 1:         # 8-bit sound goes from 0 to 255
            samples = [(s - 128) * 256 for s in data][::channels]
        else:
            samples = array.array("h", data[:len(data) // 2 * 2])[::channels]
        # A twentieth of a second at a time: how much of it is loud?
        size = int(rate) // 20
        pieces = [samples[i:i + size] for i in range(0, len(samples), size)]
        length = len(samples) / int(rate)
        heard = sum(math.sqrt(sum(s * s for s in p) / len(p)) > LOUD for p in pieces) / 20
        if heard < SHORTEST:
            why = f"only {heard:.1f} of its {length:.1f} seconds are speech"
    if why:
        failures.append(name)
        print(f"FAIL {name}: {why}\n{(r.stdout + r.stderr)[-3000:]}")
    else:
        print(f"ok   {name}: {heard:.1f} seconds of speech in {length:.1f}")

if failures:
    sys.exit("Not heard: " + ", ".join(failures))

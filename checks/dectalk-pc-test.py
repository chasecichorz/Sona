# checks/dectalk-pc-test.py: DECtalk PC (dectalk-pc.nix), driven the way
# speech-dispatcher drives an output module: each of its sixteen releases
# must load, list its nine voices in its own language, and say a sentence,
# with real sound (not silence) streamed to the server as it is made; and a
# stop must end the speech at once.
#
#     python3 checks/dectalk-pc-test.py PACKAGE [SOURCE]
#
# SOURCE, its download from the dtpc1 repository, must not name a Nix
# store path: Nix refuses such a download on every computer that fetches
# it fresh, and adding DECtalk PC then ends in "The change didn't work".
# A computer that already has the download never fetches it again, so
# only looking finds it (December 23, 2026).
#
# PACKAGE is the built dectalk-pc. Nothing is played: the sound comes back
# in the module's 705 AUDIO blocks, as it goes to speech-dispatcher, and is
# measured here. It needs no screen, no sound card and no network.
#
# Why it matters: a voice that loads and says nothing is a person left in
# silence, and an exit code of 0 says nothing about what was heard.

import array
import math
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time

PACKAGE = os.path.abspath(sys.argv[1])
SOURCE = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
MODULE = os.path.join(PACKAGE, "libexec", "speech-dispatcher-modules", "sd_dtpc1")
CONFS = os.path.join(PACKAGE, "etc", "speech-dispatcher", "modules")
SCRATCH = tempfile.mkdtemp(prefix="sona-dectalk-pc-test-")
ENV = dict(os.environ, HOME=SCRATCH, XDG_CACHE_HOME=os.path.join(SCRATCH, "cache"))
LANGUAGE = {"dtpc1-46-uk": "en-GB", "dtpc1-46-sp": "es-ES", "dtpc1-46-la": "es-MX",
            "dtpc1-46-nws-la": "es-MX", "dtpc1-46-gr": "de-DE"}
SENTENCE = {"en": "Hello. This is DECtalk, from the DECtalk PC card.",
            "es": "Hola. Esto es DECtalk, de la tarjeta DECtalk PC.",
            "de": "Hallo. Hier spricht DECtalk, von der DECtalk PC Karte."}

failures = []
passed = [0]


def check(what, ok, more=""):
    if ok:
        passed[0] += 1
    else:
        failures.append(what)
        print(f"FAIL: {what} {more}")


class Module:
    """One sd_dtpc1, as speech-dispatcher runs it: its configuration file
    as its argument, the protocol on its standard input and output."""

    def __init__(self, conf):
        self.proc = subprocess.Popen([MODULE, conf], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env=ENV)
        self.lines = queue.Queue()
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for raw in self.proc.stdout:
            self.lines.put(raw)
        self.lines.put(None)

    def send(self, *lines):
        self.proc.stdin.write("".join(line + "\n" for line in lines).encode())
        self.proc.stdin.flush()

    def line(self, timeout=60):
        try:
            raw = self.lines.get(timeout=timeout)
        except queue.Empty:
            return None
        return raw

    def until(self, final, timeout=60):
        """Lines up to one starting with final (a reply code such as
        "299 "), as text."""
        out = []
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            raw = self.line(max(0.1, end - time.monotonic()))
            if raw is None:
                break
            text = raw.decode("utf-8", "replace").rstrip("\n")
            out.append(text)
            if text.startswith(final):
                return out
        return out

    def speak(self, text, stop_after_first=False, timeout=60):
        """Says text: (events, samples, rate, seconds until the stop was
        answered or None)."""
        self.send("SPEAK")
        got = self.until("202 ", 10)
        if not got or not got[-1].startswith("202 "):
            return got, array.array("h"), 0, None
        self.send(f"<speak>{text}</speak>", ".")
        events, pcm, rate, stopped_in, asked = [], bytearray(), 0, None, None
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            raw = self.line(max(0.1, end - time.monotonic()))
            if raw is None:
                break
            if raw.startswith(b"705-sample_rate="):
                rate = int(raw.split(b"=", 1)[1])
            elif raw.startswith(b"705-AUDIO\x00"):
                pcm += unescape(raw[len(b"705-AUDIO\x00"):-1])
                if stop_after_first and asked is None:
                    asked = time.monotonic()
                    self.send("STOP")
            elif raw.startswith(b"705"):
                continue
            else:
                text_line = raw.decode("utf-8", "replace").rstrip("\n")
                events.append(text_line)
                if text_line in ("702 END", "703 STOP"):
                    if asked is not None and text_line == "703 STOP":
                        stopped_in = time.monotonic() - asked
                    break
        samples = array.array("h")
        samples.frombytes(bytes(pcm[:len(pcm) // 2 * 2]))
        if sys.byteorder != "little":
            samples.byteswap()
        return events, samples, rate, stopped_in

    def quit(self):
        try:
            self.send("QUIT")
            self.until("210 ", 10)
        except OSError:
            pass
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def unescape(body):
    """The server's escaping undone: 7Dh and the byte with bit 5 flipped."""
    out = bytearray()
    flip = False
    for b in body:
        if flip:
            out.append(b ^ 0x20)
            flip = False
        elif b == 0x7D:
            flip = True
        else:
            out.append(b)
    return out


def loudness(samples):
    if not samples:
        return 0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


if SOURCE:
    store_path = re.compile(rb"/nix/store/[0-9a-df-np-sv-z]{32}-")
    named = []
    for folder, _dirs, files in os.walk(SOURCE):
        for f in files:
            path = os.path.join(folder, f)
            if not os.path.islink(path):
                with open(path, "rb") as fh:
                    if store_path.search(fh.read()):
                        named.append(os.path.relpath(path, SOURCE))
    check("its download names no Nix store path", not named, str(named))

confs = sorted(f[:-5] for f in os.listdir(CONFS) if f.endswith(".conf"))
check("sixteen releases, each a module", len(confs) == 16, str(confs))
for name in confs:
    module = Module(os.path.join(CONFS, name + ".conf"))
    try:
        module.send("INIT")         # what the server always says first
        hello = module.until("299 ", 30)
        check(f"{name}: loads", bool(hello) and hello[-1] == "299 OK LOADED SUCCESSFULLY",
              str(hello[-3:]))
        module.send("AUDIO")
        module.until("207 ", 10)
        module.send("audio_output_method=server", ".")
        check(f"{name}: sends its sound to the server",
              (module.until("203 ", 10) or [""])[-1] == "203 OK AUDIO INITIALIZED")
        module.send("LIST VOICES")
        voices = [v[4:] for v in module.until("200 OK VOICE LIST SENT", 10)
                  if v.startswith("200-")]
        language = LANGUAGE.get(name, "en-US")
        check(f"{name}: nine voices, in {language}", len(voices) == 9
              and all(v.split("\t")[1] == language for v in voices), str(voices))
        events, samples, rate, _stop = module.speak(SENTENCE[language[:2]])
        seconds = len(samples) / rate if rate else 0
        check(f"{name}: says the sentence to its end",
              events[:2] == ["200 OK SPEAKING", "701 BEGIN"] and events[-1] == "702 END",
              str(events[-4:]))
        check(f"{name}: real sound, as long as a sentence ({seconds:.1f} s)",
              1.0 < seconds < 20, f"rate {rate}, {len(samples)} samples")
        check(f"{name}: not silence (loudness {loudness(samples):.0f})",
              loudness(samples) > 300)
        if name == "dtpc1-46-us":
            events, samples, rate, stopped_in = module.speak(
                "This is a long sentence that goes on and on, so that there is time to "
                "stop it in the middle, as a screen reader does when a key is pressed. " * 3,
                stop_after_first=True)
            check(f"{name}: a stop is answered at once ({stopped_in})",
                  stopped_in is not None and stopped_in < 1.0, str(events[-3:]))
            events, samples, rate, _stop = module.speak("And it speaks again after a stop.")
            check(f"{name}: and it speaks again after a stop",
                  events[-1:] == ["702 END"] and loudness(samples) > 300, str(events[-3:]))
    finally:
        module.quit()

print(f"{passed[0]} passed, {len(failures)} failed"
      + (": " + "; ".join(failures) if failures else ""))
sys.exit(1 if failures else 0)

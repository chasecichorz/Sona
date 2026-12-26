#!/usr/bin/env python3
"""checks/mic-effects-test.py: Sona's microphone effects (sona-mic-effects)
in a private PipeWire of their own, with made-up microphones and a made-up
headset that lead nowhere. Never the person's own sound.

    python3 checks/mic-effects-test.py SONA

Needs on PATH: pipewire, pipewire-pulse, wireplumber, pactl, pw-play,
pw-record and dbus-run-session; and the plugins in SONA_LADSPA_PATH
(RNNoise's, the SWH plugins and Rubber Band's). Where a computer has sound
cards (/dev/snd), bwrap hides them from the test too.

What is checked:
  - Turning noise removal on makes "Sona microphone (with effects)" and
    makes it the default microphone; the speakers are not touched.
  - Choosing another microphone while it runs: the effects follow it and
    stay the default. That microphone unplugged: they go to the other one,
    and never to themselves. Plugged in again: back to it.
  - Turning everything off takes it away and gives the chosen microphone
    back as the default; nothing is left running.
  - What each effect does to a test sound: noise removal makes white noise
    much quieter; deep and high voice move a tone's pitch; robot turns a
    tone into two others; radio takes away the low tones; big hall leaves
    a tail; even volume makes a soft tone louder; echo removal lets speech
    through. Hear yourself plays the microphone into the headset.
  - A program recording from the effects microphone (a voice chat) while
    the effects are changed, again and again: it stays with the effects
    microphone all the time and never hears the plain one, the effects
    microphone is never made again, each change takes, and the last one is
    what runs. Changes started all at once (quick clicks) all take, and
    leave one effects microphone. Stopped while it starts: nothing is left.
"""

import json
import math
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave

RATE = 48000
failures = []
started = []   # process numbers this test started; only these are stopped


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


# ---------- sounds ----------

def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-32767, min(32767, s * 32767))))
                               for s in samples))


def tone(freq, seconds, level=0.3, then_silence=0.0):
    n = int(RATE * seconds)
    out = [level * math.sin(2 * math.pi * freq * i / RATE) * min(1.0, i / 480, (n - i) / 480)
           for i in range(n)]
    return out + [0.0] * int(RATE * then_silence)


def noise(seconds, level=0.3):
    rnd = random.Random(7)
    return [level * (rnd.random() * 2 - 1) for _ in range(int(RATE * seconds))]


def read_wav(path):
    try:
        with wave.open(path, "rb") as w:
            ch, sw, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
            raw = w.readframes(w.getnframes())
    except (OSError, wave.Error, EOFError):
        return [], RATE
    if sw == 2:
        vals = struct.unpack(f"<{len(raw) // 2}h", raw)
        vals = [v / 32768 for v in vals]
    elif sw == 4:
        vals = list(struct.unpack(f"<{len(raw) // 4}f", raw))
    else:
        return [], rate
    return vals[::ch], rate


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / len(xs)) if xs else 0.0


def db(x):
    return 20 * math.log10(max(x, 1e-9))


def goertzel(xs, freq, rate):
    k = 2 * math.cos(2 * math.pi * freq / rate)
    s1 = s2 = 0.0
    for x in xs:
        s1, s2 = x + k * s1 - s2, s1
    return math.sqrt(max(0.0, s1 * s1 + s2 * s2 - k * s1 * s2)) / max(1, len(xs))


def loud_part(xs, rate, threshold=0.01):
    """The samples from the first to the last that is louder than threshold."""
    idx = [i for i, x in enumerate(xs) if abs(x) > threshold]
    return xs[idx[0]:idx[-1] + 1] if idx else []


def middle(xs, rate, seconds=0.6):
    """A steady piece from the middle of what was heard."""
    part = loud_part(xs, rate)
    if len(part) < rate * 0.3:
        return part
    n = min(len(part) // 2, int(rate * seconds))
    start = (len(part) - n) // 2
    return part[start:start + n]


# ---------- the private sound system ----------

def sh(*cmd, timeout=15):
    try:
        r = subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ""
    return r.stdout if r.returncode == 0 else ""


def background(cmd, log):
    p = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    started.append(p)
    return p


def stop(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def wait_for(fn, seconds=10, step=0.1):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = fn()
        if got:
            return got
        time.sleep(step)
    return fn()


def sources():
    try:
        return json.loads(sh("pactl", "-f", "json", "list", "sources") or "[]")
    except ValueError:
        return []


def source_names():
    return {s.get("name") for s in sources()}


def default_source():
    return sh("pactl", "get-default-source").strip()


def capture_source(node="sona_mic_effects_capture"):
    """The name of the microphone the effects take their sound from."""
    names = {str(s.get("index")): s.get("name") for s in sources()}
    try:
        outs = json.loads(sh("pactl", "-f", "json", "list", "source-outputs") or "[]")
    except ValueError:
        outs = []
    for so in outs:
        if (so.get("properties") or {}).get("node.name") == node:
            return names.get(str(so.get("source")), "")
    return ""


def sink_names(text):
    # (The made-up microphones' own NAME_in outputs come and go.)
    return sorted(line.split("\t")[1] for line in text.splitlines()
                  if "\t" in line and not line.split("\t")[1].endswith("_in"))


def fake_mic(name):
    """A made-up microphone: an output that leads nowhere (NAME_in), and a
    microphone that hears what is played into it (NAME). Gives back the
    numbers of the two modules; unloading them is unplugging it."""
    a = sh("pactl", "load-module", "module-null-sink", f"sink_name={name}_in", "rate=48000",
           "channel_map=mono", f"sink_properties=device.description={name}_in").strip()
    b = sh("pactl", "load-module", "module-remap-source", f"master={name}_in.monitor",
           f"source_name={name}", "channel_map=mono",
           f"source_properties=device.description={name}").strip()
    wait_for(lambda: name in source_names())
    return [b, a]


def unplug(mods):
    for m in mods:
        sh("pactl", "unload-module", m)


def through(scratch, src, samples, record_from, extra_seconds=0.6, also=None):
    """Play samples into src (a made-up microphone's NAME_in), and give
    back what record_from heard meanwhile."""
    inp = os.path.join(scratch, "in.wav")
    outp = os.path.join(scratch, "out.wav")
    write_wav(inp, samples)
    if os.path.exists(outp):
        os.remove(outp)
    with open(os.path.join(scratch, "pw.log"), "a") as log:
        rec = background(["pw-record", "--target", record_from, "--rate", str(RATE),
                          "--channels", "1", "--format", "s16", outp], log)
        # And the same from a second place at once, to compare the time.
        rec2 = also and background(["pw-record", "--target", also, "--rate", str(RATE),
                                    "--channels", "1", "--format", "s16", outp + "2.wav"], log)
        # Until they really record, and a tenth of a second is written. (On
        # a busy computer that takes longer than any fixed time.)
        files = [outp] + ([outp + "2.wav"] if also else [])
        wait_for(lambda: all(os.path.exists(f) and os.path.getsize(f) > RATE // 5 for f in files),
                 20, 0.02)
        play = background(["pw-play", "--target", src, inp], log)
        try:
            play.wait(len(samples) / RATE + 10)
        except subprocess.TimeoutExpired:
            pass
        stop(play)
        time.sleep(extra_seconds)
        for r in (rec, rec2):
            if not r:
                continue
            r.send_signal(signal.SIGINT)
            try:
                r.wait(5)
            except subprocess.TimeoutExpired:
                stop(r)
    if also:
        return read_wav(outp), read_wav(outp + "2.wav")
    return read_wav(outp)


def tool(sona, *args, timeout=40):
    try:
        r = subprocess.run([sys.executable, os.path.join(sona, "sona-tools", "sona-mic-effects"),
                            *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, "timed out"
    return r.returncode, r.stdout + r.stderr


def state(home):
    try:
        with open(os.path.join(home, ".config", "sona", "mic-effects.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def daemon_pid(run_dir):
    try:
        with open(os.path.join(run_dir, "sona-mic-effects", "pid")) as f:
            pid = int(f.read())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def inner(sona, scratch):
    run_dir = os.environ["XDG_RUNTIME_DIR"]
    home = os.environ["HOME"]
    # Prove first that this is the private sound system and nothing else.
    assert run_dir.startswith(scratch) and home.startswith(scratch), "not private"
    assert os.environ.get("PULSE_SERVER") == f"unix:{run_dir}/pulse/native"
    assert not os.environ.get("PIPEWIRE_REMOTE")
    assert shutil.which("systemctl") == os.path.join(scratch, "bin", "systemctl"), \
        "the stand-in systemctl is not the one found"
    if os.path.isdir("/dev/snd") and os.listdir("/dev/snd"):
        raise SystemExit("Sound cards can be seen here; stopping.")
    log = open(os.path.join(scratch, "sound.log"), "a")
    background(["pipewire"], log)
    if not wait_for(lambda: os.path.exists(os.path.join(run_dir, "pipewire-0")), 10):
        raise SystemExit("The private PipeWire did not start.")
    background(["wireplumber", "-p", "policy"], log)
    background(["pipewire-pulse"], log)
    info = wait_for(lambda: sh("pactl", "info"), 15)
    check(f"Server String: unix:{run_dir}/pulse/native" in info,
          "pactl talks to the private sound system and no other")
    if f"Server String: unix:{run_dir}/pulse/native" not in info:
        print(info)
        return
    sh("pactl", "load-module", "module-null-sink", "sink_name=headset", "rate=48000",
       "sink_properties=device.description=headset")
    wait_for(lambda: "headset" in sh("pactl", "list", "short", "sinks"))
    sh("pactl", "set-default-sink", "headset")
    fake_mic("mic1")
    sh("pactl", "set-default-source", "mic1")
    check(wait_for(lambda: default_source() == "mic1"), "the made-up microphone is the default")
    sinks_before = sh("pactl", "list", "short", "sinks")
    sink_default_before = sh("pactl", "get-default-sink").strip()

    # The plain microphone, for comparing.
    white = noise(2.0, 0.25)
    plain_noise, rate = through(scratch, "mic1_in", white, "mic1")
    check(len(plain_noise) > rate, "a recording of the plain microphone was made")

    # ----- on: noise removal -----
    code, out = tool(sona, "on", "noise")
    check(code == 0, "sona-mic-effects on noise works: " + out.strip().replace("\n", " "))
    check("sona_mic_effects" in source_names(), "Sona microphone (with effects) is there")
    desc = next((s.get("description") for s in sources() if s.get("name") == "sona_mic_effects"), "")
    check(desc == "Sona microphone (with effects)", f"it is called {desc!r}")
    check(default_source() == "sona_mic_effects", "and it is the default microphone")
    check(state(home).get("mic") == "mic1", "the microphone used before is remembered")
    check(capture_source() == "mic1", "the effects take their sound from it")
    check(not os.path.exists(os.path.join(home, ".config", "pipewire")),
          "nothing was written into the person's own PipeWire settings")
    cleaned, rate = through(scratch, "mic1_in", white, "sona_mic_effects")
    a, b = rms(middle(plain_noise, rate)), rms(cleaned[int(rate * 0.8):int(rate * 2.2)])
    check(len(cleaned) > rate and db(a) - db(b) > 12,
          f"noise removal makes white noise much quieter ({db(a):.1f} dB to {db(b):.1f} dB)")

    # ----- following the microphone -----
    mic2 = fake_mic("mic2")
    sh("pactl", "set-default-source", "mic2")
    check(wait_for(lambda: capture_source() == "mic2" and default_source() == "sona_mic_effects", 8),
          "another microphone chosen: the effects follow it and stay the default")
    check(state(home).get("mic") == "mic2", "the new choice is remembered")
    unplug(mic2)
    check(wait_for(lambda: capture_source() == "mic1", 8),
          "that microphone unplugged: the effects go to the other one")
    time.sleep(1)
    check(capture_source() not in ("sona_mic_effects", ""),
          "and never to themselves (no loop)")
    check(default_source() == "sona_mic_effects", "the effects are still the default")
    mic2 = fake_mic("mic2")
    check(wait_for(lambda: capture_source() == "mic2", 8),
          "plugged in again: back to the chosen microphone")
    # The same with echo removal, whose first step takes the microphone.
    tool(sona, "on", "echo")
    check(wait_for(lambda: capture_source("sona_mic_effects_echo_capture") == "mic2", 8),
          "with echo removal too, the effects take their sound from it")
    unplug(mic2)
    check(wait_for(lambda: capture_source("sona_mic_effects_echo_capture") == "mic1", 8),
          "with echo removal, unplugged: they go to the other one")
    check(default_source() == "sona_mic_effects", "and stay the default")
    mic2 = fake_mic("mic2")
    check(wait_for(lambda: capture_source("sona_mic_effects_echo_capture") == "mic2", 8),
          "and come back when it is plugged in again")
    tool(sona, "off", "echo")

    # ----- off -----
    code, out = tool(sona, "off")
    check(code == 0, "sona-mic-effects off works")
    check(wait_for(lambda: "sona_mic_effects" not in source_names(), 8),
          "the effects microphone is gone")
    check(default_source() == "mic2", f"the chosen microphone is the default again ({default_source()})")
    check(wait_for(lambda: daemon_pid(run_dir) is None, 5), "nothing of it is left running")
    check(not any(n and n.startswith("sona_mic_effects") for n in source_names()),
          "no part of it is left in the sound system")

    # From here on mic1 is the microphone.
    sh("pactl", "set-default-source", "mic1")
    wait_for(lambda: default_source() == "mic1")

    def with_effect(args, samples, what):
        code, out = tool(sona, *args)
        if code != 0 or default_source() != "sona_mic_effects":
            check(False, f"{what}: could not turn on ({out.strip()})")
            return [], RATE
        heard = through(scratch, "mic1_in", samples, "sona_mic_effects")
        tool(sona, "off")
        wait_for(lambda: "sona_mic_effects" not in source_names(), 8)
        sh("pactl", "set-default-source", "mic1")
        wait_for(lambda: default_source() == "mic1")
        return heard

    # ----- voice effects -----
    t440 = tone(440, 1.5)
    heard, rate = with_effect(["on", "deep"], t440, "deep voice")
    m = middle(heard, rate)
    want = 440 * 2 ** (-5 / 12)
    e_new, e_old = goertzel(m, want, rate), goertzel(m, 440, rate)
    check(len(m) > rate * 0.3 and e_new > 4 * e_old,
          f"deep voice moves 440 Hz down to about {want:.0f} Hz ({e_new:.4f} against {e_old:.4f})")
    heard, rate = with_effect(["on", "high"], t440, "high voice")
    m = middle(heard, rate)
    want = 440 * 2 ** (5 / 12)
    e_new, e_old = goertzel(m, want, rate), goertzel(m, 440, rate)
    check(len(m) > rate * 0.3 and e_new > 4 * e_old,
          f"high voice moves 440 Hz up to about {want:.0f} Hz ({e_new:.4f} against {e_old:.4f})")
    heard, rate = with_effect(["on", "robot"], t440, "robot")
    m = middle(heard, rate)
    side = goertzel(m, 390, rate) + goertzel(m, 490, rate)
    check(len(m) > rate * 0.3 and side > 2 * goertzel(m, 440, rate),
          "robot turns a 440 Hz tone into 390 and 490 Hz")
    low_high = [a + b for a, b in zip(tone(100, 1.5, 0.2), tone(1000, 1.5, 0.2))]
    heard, rate = with_effect(["on", "radio"], low_high, "radio")
    m = middle(heard, rate)
    lo, hi = goertzel(m, 100, rate), goertzel(m, 1000, rate)
    check(len(m) > rate * 0.3 and hi > 10 * lo,
          f"radio takes away the low tones (100 Hz {db(lo):.0f} dB, 1000 Hz {db(hi):.0f} dB)")
    burst = tone(440, 0.4, 0.3, then_silence=2.0)
    dry, rate = through(scratch, "mic1_in", burst, "mic1")
    heard, rate2 = with_effect(["on", "hall"], burst, "big hall")
    d_len = len(loud_part(dry, rate, 0.003)) / rate
    h_len = len(loud_part(heard, rate2, 0.003)) / rate2
    check(h_len > d_len + 0.5, f"big hall leaves a tail ({d_len:.2f} s becomes {h_len:.2f} s)")

    # ----- even volume -----
    soft = tone(1000, 1.5, 0.01)
    plain, rate = through(scratch, "mic1_in", soft, "mic1")
    heard, rate2 = with_effect(["on", "volume"], soft, "even volume")
    a, b = rms(plain[int(rate * 0.8):int(rate * 1.8)]), rms(heard[int(rate2 * 0.8):int(rate2 * 1.8)])
    check(db(b) - db(a) > 6, f"even volume makes a soft tone louder ({db(a):.1f} dB to {db(b):.1f} dB)")
    loud = tone(1000, 1.5, 0.95)
    heard, rate2 = with_effect(["on", "volume"], loud, "even volume, loud")
    check(heard and max(abs(x) for x in heard) < 0.95,
          "and a loud one is kept under the top (the limiter)")

    # ----- echo removal -----
    heard, rate = with_effect(["on", "echo"], tone(700, 1.5, 0.3), "echo removal")
    check(rms(middle(heard, rate)) > 0.01, "with echo removal the voice still comes through")
    check(not any(n and n.startswith("sona_mic_effects") for n in source_names()),
          "echo removal off leaves nothing behind")

    # ----- all at once, and Hear yourself -----
    tool(sona, "on", "noise")
    tool(sona, "on", "echo")
    tool(sona, "on", "volume")
    code, out = tool(sona, "on", "deep")
    check(code == 0 and default_source() == "sona_mic_effects", "all effects together start")
    check("sona_mic_effects_echo" in source_names(), "with echo removal as its first step")
    # How much later the voice comes out, with everything on: little
    # enough for talking to people.
    click = tone(440, 0.3, 0.5, then_silence=0.5)
    (wet, rate), (dry, _r) = through(scratch, "mic1_in", click, "sona_mic_effects", also="mic1")
    on_w = next((i for i, x in enumerate(wet) if abs(x) > 0.02), None)
    on_d = next((i for i, x in enumerate(dry) if abs(x) > 0.02), None)
    if on_w is not None and on_d is not None:
        delay = (on_w - on_d) / rate * 1000
        print(f"     (the effects add {delay:.0f} ms)")
        check(delay < 150, f"all effects together add little delay ({delay:.0f} ms)")
    else:
        check(False, "the delay could be measured")
    code, out = tool(sona, "hear", "on")
    check(code == 0, "Hear yourself turns on")
    heard, rate = through(scratch, "mic1_in", tone(440, 1.5), "headset.monitor")
    check(rms(middle(heard, rate)) > 0.005, "Hear yourself plays the microphone into the headset")
    tool(sona, "hear", "off")
    code, out = tool(sona, "status")
    check("Microphone effects on" in out and "Hear yourself: off" in out,
          "status says what is on: " + out.strip().replace("\n", " "))
    tool(sona, "off")
    check(wait_for(lambda: daemon_pid(run_dir) is None, 5) and
          not any(n and n.startswith("sona_mic_effects") for n in source_names()),
          "all off: nothing is left")
    check(default_source() == "mic1", "and the microphone is given back")

    # ----- changes while a program records (a voice chat, a recorder) -----
    prog = os.path.join(sona, "sona-tools", "sona-mic-effects")
    code, out = tool(sona, "on", "noise")
    check(code == 0 and default_source() == "sona_mic_effects", "noise removal on again")
    # (Named, so that it can be told from the others.)
    chat = background(["pw-record", "-P", "{ node.name = test_voice_chat }", "--rate", str(RATE),
                       "--channels", "1", "--format", "s16", os.path.join(scratch, "chat.wav")],
                      log)

    def chat_source():
        """The microphone the recording program takes its sound from, or
        None when that could not be asked."""
        names = {str(x.get("index")): x.get("name") for x in sources()}
        try:
            outs = json.loads(sh("pactl", "-f", "json", "list", "source-outputs") or "")
        except ValueError:
            return None
        for so in outs:
            if (so.get("properties") or {}).get("node.name") == "test_voice_chat":
                return names.get(str(so.get("source")), "(none)")
        return "(gone)"

    check(wait_for(lambda: chat_source() == "sona_mic_effects", 8),
          "a program records from the effects microphone, as a voice chat does")
    first_id = [x.get("index") for x in sources() if x.get("name") == "sona_mic_effects"]
    seen = set()
    watching = [True]

    def follow():
        while watching[0]:
            got = chat_source()
            if got is not None:
                seen.add(got)
            time.sleep(0.05)
    follower = threading.Thread(target=follow, daemon=True)
    follower.start()
    changes = [["on", "deep"], ["strength", "voice", "strong"], ["on", "robot"],
               ["off", "noise"], ["on", "volume"], ["hear", "on"], ["hear", "off"]]
    results = [tool(sona, *args) for args in changes]
    watching[0] = False
    follower.join()
    failed = [" ".join(args) + ": " + o.strip().replace("\n", " ")
              for args, (c, o) in zip(changes, results) if c != 0]
    check(not failed, "each change while it records takes" + (f" ({failed})" if failed else ""))
    check(seen == {"sona_mic_effects"},
          f"the program stays with the effects microphone all the time ({sorted(seen)})")
    now_id = [x.get("index") for x in sources() if x.get("name") == "sona_mic_effects"]
    check(now_id == first_id and len(now_id) == 1,
          f"the effects microphone is never made again, and there is one ({first_id} {now_id})")
    st = state(home)
    check(st.get("voice") == "robot" and st.get("volume") and not st.get("noise"),
          "what was chosen last is what is chosen")
    heard, rate = through(scratch, "mic1_in", t440, "sona_mic_effects")
    m = middle(heard, rate)
    side, e_old = goertzel(m, 390, rate) + goertzel(m, 490, rate), goertzel(m, 440, rate)
    check(len(m) > rate * 0.3 and side > 2 * e_old,
          f"and the last change is what is heard (robot: {side:.4f} against {e_old:.4f}, "
          f"in {len(m) / rate:.2f} s of {len(heard) / rate:.2f})")
    check(chat_source() == "sona_mic_effects", "the program still records from it")
    stop(chat)

    # ----- changes started all at once (quick clicks) -----
    quick = [subprocess.Popen([sys.executable, prog, "on", v], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
             for v in ("deep", "high", "chipmunk", "hall", "radio")]
    codes, said = [], []
    for q in quick:
        try:
            out, _ = q.communicate(timeout=150)
            codes.append(q.returncode)
            if q.returncode:
                said.append(out.strip().replace("\n", " ")[-300:])
        except subprocess.TimeoutExpired:
            stop(q)
            codes.append("timed out")
    check(codes == [0] * 5, f"five changes at once all take ({codes}{said or ''})")
    check(len([x for x in sources() if x.get("name") == "sona_mic_effects"]) == 1,
          "and leave one effects microphone")
    code, conf = tool(sona, "config")
    try:
        running = open(os.path.join(run_dir, "sona-mic-effects", "pipewire.conf")).read()
    except OSError:
        running = ""
    check(code == 0 and conf == running, "and what runs is what was chosen last")
    tool(sona, "off")
    check(wait_for(lambda: daemon_pid(run_dir) is None, 10)
          and not any(n and n.startswith("sona_mic_effects") for n in source_names()),
          "all off after them: nothing is left")
    sh("pactl", "set-default-source", "mic1")
    wait_for(lambda: default_source() == "mic1")

    # ----- stopped while it starts -----
    st = state(home)
    st.update(noise=True, echo=True)
    with open(os.path.join(home, ".config", "sona", "mic-effects.json"), "w") as f:
        json.dump(st, f)
    with open(os.path.join(scratch, "early.log"), "a") as elog:
        early = subprocess.Popen([sys.executable, prog, "run"], stdout=elog, stderr=elog,
                                 stdin=subprocess.DEVNULL)
    started.append(early)
    wait_for(lambda: daemon_pid(run_dir), 5, 0.02)
    early.send_signal(signal.SIGTERM)
    try:
        early.wait(10)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
    check(ended, "stopped while it starts: it stops at once")
    check(wait_for(lambda: not any(n and n.startswith("sona_mic_effects")
                                   for n in source_names()), 8),
          "and nothing of it is left in the sound system")
    st.update(noise=False, echo=False)
    with open(os.path.join(home, ".config", "sona", "mic-effects.json"), "w") as f:
        json.dump(st, f)
    sh("pactl", "set-default-source", "mic1")
    wait_for(lambda: default_source() == "mic1")

    # ----- Sona Manager's side (sona-tools/sona, loaded, not started) -----
    import importlib.machinery
    import importlib.util
    import contextlib
    import io
    loader = importlib.machinery.SourceFileLoader("sona_cli_mod", os.path.join(sona, "sona-tools", "sona"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    mod.backend = mod.NixOSBackend()
    # Never the real sudo or a rebuild, whatever happens.
    mod.as_root = lambda argv: 1
    check(mod.mic_effects_usable(), "Sona Manager finds the microphone effects")
    with contextlib.redirect_stdout(io.StringIO()):
        code = mod.cli(["mic-effects", "on", "noise"])
        mod.cli(["mic-effects", "on", "echo"])
    check(code == 0 and default_source() == "sona_mic_effects", "sona mic-effects on noise works")
    inputs = [d[1] for d in mod.sound_devices() if d[0] == "input"]
    check("sona_mic_effects" in inputs and "sona_mic_effects_echo" not in inputs,
          f"the Microphones list has the effects microphone, not its steps ({inputs})")
    check(mod.mic_effects_running(), "Sona Manager sees the effects running")
    how = mod.sound_set_default("input", "mic2")
    check(how == "effects" and wait_for(
        lambda: capture_source("sona_mic_effects_echo_capture") == "mic2"
        and default_source() == "sona_mic_effects", 8),
          "Use this microphone, with effects on: they now come from it and stay in use")
    with contextlib.redirect_stdout(io.StringIO()):
        code = mod.cli(["mic-effects", "off"])
    check(code == 0 and wait_for(lambda: "sona_mic_effects" not in source_names(), 8)
          and default_source() == "mic2", "sona mic-effects off gives back the microphone chosen last")
    for query in ("noise", "mic effects", "voice changer"):
        hits = mod.search_manager_topics(query)
        check(hits and hits[0][0] == "miceffects", f"Jump to a Setting: {query!r} finds Microphone Effects")

    # The outputs were never touched.
    check(sh("pactl", "get-default-sink").strip() == sink_default_before,
          "the default output is as it was")
    check(sink_names(sh("pactl", "list", "short", "sinks")) == sink_names(sinks_before),
          "the outputs are as they were")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--inner":
        sona, scratch = sys.argv[2], sys.argv[3]
        try:
            inner(sona, scratch)
        finally:
            pid = daemon_pid(os.environ["XDG_RUNTIME_DIR"])
            if pid:
                os.kill(pid, signal.SIGTERM)
                time.sleep(1)
            for p in reversed(started):
                stop(p)
        if failures:
            print(f"{len(failures)} FAILED")
            return 1
        print("All microphone effects checks passed.")
        return 0
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona = os.path.abspath(sys.argv[1])
    for prog in ("pipewire", "pipewire-pulse", "wireplumber", "pactl", "pw-play",
                 "pw-record", "dbus-run-session"):
        if not shutil.which(prog):
            print(f"{prog} is missing, so this check can't run.")
            return 1
    # A short folder: a socket's whole path may be 108 letters at most.
    scratch = tempfile.mkdtemp(prefix="mfx-", dir="/tmp" if os.path.isdir("/tmp") else None)
    try:
        run_dir = os.path.join(scratch, "run")
        home = os.path.join(scratch, "home")
        bindir = os.path.join(scratch, "bin")
        for d in (home, bindir, os.path.join(scratch, "state"), os.path.join(scratch, "config"),
                  os.path.join(scratch, "data")):
            os.makedirs(d)
        os.makedirs(run_dir, mode=0o700)
        # Stand-ins: systemctl (so the effects start as a plain background
        # process here, never as the person's service) and spd-say.
        for name in ("systemctl", "spd-say"):
            path = os.path.join(bindir, name)
            with open(path, "w") as f:
                f.write(f"#!/bin/sh\necho \"{name} $*\" >> {scratch}/standins.log\nexit 1\n")
            os.chmod(path, 0o755)
        pw = os.path.realpath(shutil.which("pipewire"))
        wp = os.path.realpath(shutil.which("wireplumber"))
        env = {k: v for k, v in os.environ.items()
               if k not in ("DISPLAY", "WAYLAND_DISPLAY", "PIPEWIRE_REMOTE", "PULSE_COOKIE",
                            "DBUS_SESSION_BUS_ADDRESS", "PIPEWIRE_RUNTIME_DIR", "JACK_DEFAULT_SERVER")}
        env.update({
            "HOME": home, "XDG_RUNTIME_DIR": run_dir, "PIPEWIRE_RUNTIME_DIR": run_dir,
            "XDG_CONFIG_HOME": os.path.join(scratch, "config"),
            "XDG_STATE_HOME": os.path.join(scratch, "state"),
            "XDG_DATA_HOME": os.path.join(scratch, "data"),
            "PULSE_SERVER": f"unix:{run_dir}/pulse/native",
            "PULSE_RUNTIME_PATH": os.path.join(run_dir, "pulse"),
            "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={run_dir}/no-system-bus",
            # The settings of the programs themselves, not this computer's
            # (/etc/pipewire, /etc/wireplumber).
            "PIPEWIRE_CONFIG_DIR": os.path.join(os.path.dirname(os.path.dirname(pw)), "share", "pipewire"),
            "WIREPLUMBER_CONFIG_DIR": os.path.join(os.path.dirname(os.path.dirname(wp)), "share", "wireplumber"),
            "SONA_MIC_EFFECTS_NO_SERVICE": "1",
            "PATH": bindir + ":" + os.environ.get("PATH", ""),
            "GIO_USE_VFS": "local",
        })
        # dbus-run-session's own settings, which a build box has no
        # /etc/dbus-1 for.
        conf = os.path.join(os.path.dirname(os.path.dirname(
            os.path.realpath(shutil.which("dbus-run-session")))), "share", "dbus-1", "session.conf")
        cmd = ["dbus-run-session"] + ([f"--config-file={conf}"] if os.path.exists(conf) else []) + [
            "--", sys.executable, os.path.abspath(__file__), "--inner", sona, scratch]
        if os.path.isdir("/dev/snd") and os.listdir("/dev/snd"):
            # This computer's sound cards are hidden from the test.
            if not shutil.which("bwrap"):
                print("This computer has sound cards and bwrap is missing to hide them, "
                      "so this check does not run here.")
                return 1
            cmd = ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/dev/snd",
                   "--die-with-parent", "--"] + cmd
        r = subprocess.run(cmd, env=env, timeout=900)
        if r.returncode != 0:
            for name in ("sound.log", "run/sona-mic-effects/log"):
                p = os.path.join(scratch, name)
                if os.path.exists(p):
                    print(f"--- {name} (last lines)")
                    print("".join(open(p, errors="replace").readlines()[-40:]))
        return r.returncode
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

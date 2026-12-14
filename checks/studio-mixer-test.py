#!/usr/bin/env python3
"""checks/studio-mixer-test.py: Sona Studio's mixing console: the Mixer's
lines and channel strips, phase, width, input trim, the pan law, the
meters, Sona Studio's own effects and channel strips, and plugin delay
compensation (sona-studio/sonastudio/mixer.py, ui_mixer.py, sounds.py;
engine/mixer.h, effects.h, pan.h).

    python3 checks/studio-mixer-test.py SONA
        the model, with no window and no engine (the programs check):
        the Mixer's lines in every word mode, channel strip changes,
        undo, the song file, the words of the meters
    python3 checks/studio-mixer-test.py --engine STUDIO
        the same, then the real sound engine with no sound card (the
        studio check): the meters read known levels within half a
        decibel while playing, overs are counted, true peak, loudness,
        the mono check; the equalizer boosts a band by what is set, the
        compressor and limiter bring peaks down as set, width 0 is mono,
        a phase-inverted copy cancels, the pan laws, the gate, every
        effect plays; and a track with a limiter that looks ahead stays
        in time with one without, to the sample

Settings go to a scratch XDG_CONFIG_HOME, never the person's own. Nothing
is played out loud.
"""

import math
import os
import struct
import sys
import tempfile
import time
import wave

failures = []
RATE = 44100


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def same(got, want, what):
    check(got == want, f"{what}: {got!r}" + ("" if got == want else f" (wanted {want!r})"))


def near(a, b, by):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= by


def tone_loop(name="Tone", beats=16, bpm=120):
    return {"kind": "audio", "source": "mine", "id": "mine:" + name + ".wav", "name": name, "file": name + ".wav",
            "sound": "audio-mine", "category": "My loops", "seconds": beats * 60 / bpm, "lufs": None, "bpm": bpm,
            "file_bpm": bpm, "beats": beats, "stretch": False, "key": None, "key_sure": False, "gain_db": 0.0}


# ----- the model -----

def model_tests(S, mixer, sounds, words, loops):
    song = S.Song()
    song.tempo = 120
    song.paste(loops.BY_ID["drums-basic"], 0, 0, times=2)
    bass = next(lp for lp in loops.LOOPS if lp["sound"] != "drums")
    song.paste(bass, 0, 0, new_track=True)
    from sonastudio import mixing, pan
    _i, said = mixing.new_bus(song, "Reverb bus")
    drums, bassline, bus = song.tracks
    mixing.add_send(song, 0, bus["id"])
    song.step_volume(1, -3)
    pan.step(song, 1, -1)
    pan.step(song, 1, -1)
    sounds.add_effect(song, 1, {"kind": "builtin", "type": "sonaEq", "name": "Equalizer"})
    sounds.add_effect(song, 1, {"kind": "builtin", "type": "sonaCompressor", "name": "Compressor"})
    bassline["mute"] = True

    same(mixer.line_ids(song), [drums["id"], bassline["id"], bus["id"], "song"], "the Mixer: each track, the bus, then the song")
    line = mixer.line_words(song, bassline["id"])
    check(line.startswith(f"{bassline['name']}: 3 decibels quieter, left, 2 effects")
          and line.endswith(", muted"), f"a track's line: {line!r}")
    check("sends to Reverb bus" in mixer.line_words(song, drums["id"]), f"  sends: {mixer.line_words(song, drums['id'])!r}")
    check(mixer.line_words(song, bus["id"]).endswith(", bus"), f"  a bus: {mixer.line_words(song, bus['id'])!r}")
    meter = {"peak_now": -6.04, "short": -14.2, "true_peak_now": -5.9}
    check("peak minus 6, loudness minus 14.2" in mixer.line_words(song, drums["id"], meter),
          f"  with the meter: {mixer.line_words(song, drums['id'], meter)!r}")
    same(mixer.line_words(song, "song"), "The whole song: normal volume", "the song's line")
    drums["solo"] = True
    check(mixer.line_words(song, bus["id"]).endswith("solo-safe"), f"  a bus stays on while a track is solo: "
          f"{mixer.line_words(song, bus['id'])!r}")
    drums["solo"] = False

    # Word modes.
    for mode in words.MODES:
        words.set_mode(mode)
        line = mixer.line_words(song, bassline["id"])
        check(line.startswith(bassline["name"] + ":") and len(line) > 20, f"  in {mode} words: {line!r}")
        strip = [mixer.strip_words(song, bassline["id"], k) for k in mixer.strip_keys(song, bassline["id"])]
        check(all(strip), f"  its strip in {mode} words: {strip[2]!r}")
    words.set_mode("jazz")
    check("laying out" in mixer.line_words(song, bassline["id"]), f"  jazz: muted is laying out: {mixer.line_words(song, bassline['id'])!r}")
    words.set_mode("producer")

    # The channel strip: phase, width, trim, with undo.
    before = len(song.undo_stack)
    said = mixer.step_width(song, 1, -10)
    mixer.step_width(song, 1, -10)
    same(said, f"{bassline['name']}: width 90 percent, narrower.", "width a step narrower")
    same(len(song.undo_stack), before + 1, "  two steps are one thing to undo")
    same(mixer.width_of(song.tracks[1]), 80, "  80 percent")
    same(mixer.set_width(song, 1, 0), f"{bassline['name']}: width mono.", "  width 0 is mono")
    same(mixer.step_width(song, 1, -10), f"{bassline['name']}: width mono, it goes no further.", "  no further")
    same(mixer.step_trim(song, 1, 3), f"{bassline['name']}: input trim plus 3 decibels.", "input trim")
    same(mixer.step_invert(song, 1, 1), f"{bassline['name']}: phase left side inverted.", "phase, one step")
    same(mixer.step_invert(song, 1, 2), f"{bassline['name']}: phase both sides inverted.", "  then both")
    words_now = mixer.strip_words(song, bassline["id"], "invert")
    same(words_now, "Phase: both sides inverted (Left and Right change it)", "  the strip's line")
    et = song.engine_tracks("/d", "/p")[1]
    same((et.get("trim_db"), et.get("invert"), et.get("width")), (3.0, 3, 0.0), "the engine is given trim, phase, width")
    check("trim_db" not in song.engine_tracks("/d", "/p")[0], "  not for a track that has none")
    song.undo()
    same(mixer.invert_of(song.tracks[1]), 1, "undo: the phase step back")
    song.undo()
    song.undo()
    same((mixer.trim_of(song.tracks[1]), mixer.width_of(song.tracks[1])), (0, 0), "  then the trim")
    song.undo()
    same(mixer.width_of(song.tracks[1]), 100, "  then the width: its steps, one after another, as one")
    mixer.set_width(song, 1, 80)
    same(mixer.strip_reset(song, 1, "width"), f"{song.tracks[1]['name']}: width 100 percent, as it is.",
         "Backspace: as it comes")
    mixer.set_width(song, 1, 150)
    mixer.set_trim(song, 1, -4)
    mixer.set_invert(song, 1, 2)

    # The pan law.
    said = mixer.set_pan_law(song, 1)
    check(said.startswith("Pan law: Minus 3 decibels in the centre") and "classic" in said, f"the pan law: {said[:60]!r}")
    same(song.undo(), "Undid: pan law Sona Studio's own (equal loudness, centre as it is) to Minus 3 decibels in the "
         "centre (equal power).", "  undone")
    mixer.set_pan_law(song, 2)
    check("pan law minus 6 decibels in the centre" in mixer.line_words(song, "song"),
          f"  on the song's line: {mixer.line_words(song, 'song')!r}")

    # A channel strip preset.
    first, said = sounds.add_strip(song, 0, "vocal")
    check(said.startswith("Channel strip: vocal added to") and first, f"a channel strip: {said!r}")
    fx = song.tracks[0]["effects"]
    same([e["type"] for e in fx], ["sonaHighPass", "sonaEq", "sonaCompressor", "sonaDeesser"], "  its effects")
    spec = sounds.engine_effects(fx)[2]
    same(spec.get("settings", {}).get("ratio"), 3, "  the engine is given their settings")
    n = len(song.undo_stack)
    song.undo()
    same((len(song.tracks[0]["effects"]), len(song.undo_stack)), (0, n - 1), "  one thing to undo")
    song.redo()
    for key, _name, parts in sounds.STRIPS:
        check(all(t in sounds.BUILTIN_NAMES for t, _n, _s in parts), f"  strip {key}: every effect is one offered")

    # The song file.
    path = os.path.join(SCRATCH, "mixer.sona-song")
    song.save(path)
    again = S.Song.load(path)
    same(again.to_json(), song.to_json(), "the song file keeps phase, width, trim, the pan law and strip settings")
    t = again.tracks[1]
    same((t.get("width"), t.get("trim"), t.get("invert"), again.pan_law), (150, -4, 2, 2), "  as they were")
    same(again.tracks[0]["effects"][2]["settings"]["ratio"], 3.0, "  a strip's settings")
    import json
    with open(path) as f:
        data = json.load(f)
    data["tracks"][1].update(width=900, trim="x", invert=True)
    data["pan_law"] = 9
    with open(path, "w") as f:
        json.dump(data, f)
    bad = S.Song.load(path)
    same((bad.tracks[1].get("width"), bad.tracks[1].get("trim"), bad.tracks[1].get("invert"), bad.pan_law),
         (200, None, None, 0), "  wrong values are kept inside their limits or left out")
    plain = S.Song()
    plain.new_track("drums")
    check("width" not in json.dumps(plain.to_json()) and "pan_law" not in plain.to_json(),
          "  a song without them is written as it always was")

    # The meters, in words.
    msg = {"tracks": {drums["id"]: {"overs": 3, "over_db": 1.23}},
           "song": {"peak": -3.2, "true_peak": -0.4, "integrated": -11.6, "short": -12.0, "loudest_short": -9.5,
                    "loudest_beat": 32.0, "peak_beat": 37.0, "correlation_lowest": -0.6, "overs": 0}}
    report = mixer.report_words(song, msg)
    for part in ("peak minus 3.2", "true peak minus 0.4", "integrated loudness minus 11.6 LUFS",
                 "the 3 seconds from bar 9", "at minus 9.5 LUFS", "highest peak was at bar 10 beat 2",
                 "MP3", "cancel", f"{drums['name']} went over 3 times, highest plus 1.2."):
        check(part in report, f"  the report says {part!r}")
    same(mixer.overs_words("Bass", {"overs": 1, "over_db": 0.4}), "Bass went over once, highest plus 0.4.", "one over")
    same(mixer.overs_words("Bass", {"overs": 0}), None, "  none: nothing said")
    same(mixer.level_words({"peak_now": -150}), "silent", "  silence")
    check(mixer.correlation_words(0.98).endswith("safe in mono"), "  correlation in words")


def model(root):
    global SCRATCH
    sys.path.insert(0, root)
    SCRATCH = tempfile.mkdtemp(prefix="studio-mixer-")
    os.environ["XDG_CONFIG_HOME"] = os.path.join(SCRATCH, "config")
    os.environ["XDG_STATE_HOME"] = os.path.join(SCRATCH, "state")
    from sonastudio import loops, mixer, sounds, words
    from sonastudio import song as S
    words.set_mode("producer")
    model_tests(S, mixer, sounds, words, loops)


# ----- the engine -----

def write_wav(path, left, right):
    data = bytearray(len(left) * 4)
    for i, (a, b) in enumerate(zip(left, right)):
        struct.pack_into("<hh", data, i * 4, max(-32767, min(32767, int(32767 * a))),
                         max(-32767, min(32767, int(32767 * b))))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(data))


def sine(seconds, freq, level, phase=0.0, bursts=None):
    out = []
    for i in range(int(seconds * RATE)):
        t = i / RATE
        on = bursts is None or (t % (bursts[0] + bursts[1])) < bursts[0]
        out.append(level * math.sin(2 * math.pi * freq * t + phase) if on else 0.0)
    return out


def read_pcm(path):
    with wave.open(path, "rb") as w:
        rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        data = w.readframes(n)
    if width == 2:
        s = [x / 32768.0 for x in struct.unpack(f"<{len(data) // 2}h", data)]
    elif width == 3:
        s = [int.from_bytes(data[i:i + 3], "little", signed=True) / 8388608.0 for i in range(0, len(data), 3)]
    else:
        s = list(struct.unpack(f"<{len(data) // 4}f", data))
    if ch == 1:
        return s, s, rate
    return s[0::2], s[1::2], rate


def db_rms(x, a, b, rate=RATE):
    part = x[int(a * rate):int(b * rate)]
    r = math.sqrt(sum(v * v for v in part) / len(part)) if part else 0
    return 20 * math.log10(r) if r > 0 else -200.0


def db_peak(x, a=0.0, b=None, rate=RATE):
    part = x[int(a * rate):int(b * rate) if b else None]
    p = max((abs(v) for v in part), default=0)
    return 20 * math.log10(p) if p > 0 else -200.0


def engine(studio):
    sys.path.insert(0, os.environ.get("SONA_STUDIO_PY") or os.path.join(studio, "share", "sona-studio"))
    from sonastudio import mixer, sounds
    from sonastudio import song as S
    from sonastudio.engine import Engine
    scratch = tempfile.mkdtemp(prefix="studio-mixer-engine-")
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": scratch, "TMPDIR": scratch, "XDG_RUNTIME_DIR": scratch,
        "XDG_CONFIG_HOME": os.path.join(scratch, "config"), "XDG_DATA_HOME": os.path.join(scratch, "data"),
        "SONA_STUDIO_AUDIO": "null",
    }
    log = open(os.path.join(scratch, "engine.log"), "w")
    eng = Engine(os.path.join(studio, "bin", "sona-studio-engine"), env=env, stderr=log)
    check(eng.ready.wait(60) and not eng.gone, "the engine starts")
    files = {}

    def wav(name, left, right=None):
        path = os.path.join(scratch, name + ".wav")
        write_wav(path, left, left if right is None else right)
        files[name + ".wav"] = path

    wav("Tone", sine(8, 997, 0.25))
    wav("Loud", sine(8, 997, 0.5))
    wav("Bursts", sine(8, 997, 0.9, bursts=(0.4, 0.6)))
    wav("Quarter", sine(8, RATE / 4, 0.5, phase=math.pi / 4))
    wav("Apart", sine(8, 440, 0.25), sine(8, 660, 0.25))
    wav("Quiet", sine(8, 997, 0.003))
    clicks = [0.0] * (8 * RATE)
    for k in range(32):
        clicks[k * RATE // 4 + 1000] = 0.5     # (after the first 5 ms: see 9)
    wav("Clicks", clicks)

    def resolve(loop):
        return files.get(loop["file"])

    def tone_song(*names, volume=6):
        song = S.Song()
        song.tempo = 120
        song.volume = volume            # the master at 0 dB: what a track does is what is heard
        for n in names:
            song.paste(tone_loop(n), 0, len(song.tracks), new_track=True)
        return song

    def send(song):
        tracks = song.engine_tracks("/d", "/p", resolve)
        return eng.call("song", timeout=120, bpm=song.tempo, tempos=song.engine_tempos(), master_db=song.master_db(),
                        effects=song.engine_effects(), automation=song.engine_automation(), tracks=tracks,
                        meter=song.meter.engine(), pan_law=mixer.pan_law(song))

    def render(song, name, end=8, alone=None, **more):
        tracks = song.engine_tracks("/d", "/p", resolve)
        if alone is not None:
            for i, t in enumerate(tracks):
                t["audible"] = i == alone
        r = eng.call("song", timeout=120, bpm=song.tempo, tempos=song.engine_tempos(), master_db=song.master_db(),
                     effects=song.engine_effects(), automation=song.engine_automation(), tracks=tracks,
                     meter=song.meter.engine(), pan_law=mixer.pan_law(song))
        if not r.get("ok"):
            return r, None
        path = os.path.join(scratch, name)
        return eng.call("render", timeout=300, path=path, start=0, end=end, tail=0.2, **more), path

    def play_for(song, seconds):
        r = send(song)
        check(r.get("ok"), f"  the song is taken: {r.get('problems', '')}")
        eng.call("play", **{"from": 0})
        time.sleep(seconds)
        m = eng.call("meters")
        eng.call("stop")
        return m

    # 1. The meters while playing: a steady tone of known level.
    song = tone_song("Tone", volume=0)      # the master at -6 dB, as songs start
    m = play_for(song, 4.0)
    t = m["tracks"][song.tracks[0]["id"]]
    s = m["song"]
    want = 20 * math.log10(0.25)            # -12.04
    # A 997 Hz sine on both sides: K-weighting adds 0.691 dB there, which
    # the -0.691 of BS.1770 takes away, so its loudness is its peak level.
    lufs = want
    check(near(t["peak"], want, 0.5) and near(t["peak_now"], want, 0.5),
          f"a track's meter while playing: peak {t['peak']:.2f} dB (wanted {want:.2f})")
    check(near(s["peak"], want - 6, 0.5), f"  the whole song's, after the master at -6: {s['peak']:.2f}")
    check(near(t["short"], lufs, 0.5) and near(t["momentary"], lufs, 0.5),
          f"  loudness: short-term {t['short']:.2f}, momentary {t['momentary']:.2f} LUFS (wanted {lufs:.2f})")
    check(near(s["integrated"], lufs - 6, 0.5), f"  the song's integrated loudness {s['integrated']:.2f} (wanted {lufs - 6:.2f})")
    check(near(t["true_peak"], want, 0.5), f"  true peak of a slow sine is its peak: {t['true_peak']:.2f}")
    check(near(s.get("correlation"), 1.0, 0.01), f"  the same on both sides: correlation {s.get('correlation')}")
    check(t.get("overs") == 0, "  no overs")
    r, path = render(song, "tone.wav", measure=True)
    check(near(r.get("lufs"), s["integrated"], 0.5), f"  the meter agrees with the measured file: {r.get('lufs')}")
    words_now = mixer.line_words(song, song.tracks[0]["id"], t)
    check("peak minus 12" in words_now, f"  said on its line: {words_now!r}")
    again = eng.call("meters")["tracks"][song.tracks[0]["id"]]
    check(again["peak_now"] < -100, f"  'now' starts again once read, after stopping: {again['peak_now']}")
    eng.call("meters", reset=True)
    check(eng.call("meters")["song"]["peak"] < -100, "  reset: nothing measured")

    # 2. True peak: a tone at a quarter of the rate, between its samples.
    song = tone_song("Quarter")
    m = play_for(song, 1.5)
    t = m["tracks"][song.tracks[0]["id"]]
    check(near(t["peak"], -9.03, 0.5) and near(t["true_peak"], -6.02, 0.6),
          f"true peak above the samples: peak {t['peak']:.2f}, true peak {t['true_peak']:.2f} (wanted -9.03, -6.02)")

    # 3. Overs: bursts at +5.1 dB (Tracktion's volume goes up to +6), three
    # in 2.5 seconds.
    song = tone_song("Bursts")
    song.tracks[0]["volume"] = 6
    m = play_for(song, 2.5)
    t = m["tracks"][song.tracks[0]["id"]]
    check(t["overs"] == 3 and near(t["over_db"], 5.11, 0.5), f"overs counted: {t['overs']}, highest {t['over_db']:.2f}")
    said = mixer.overs_words("Tone", t)
    check(said == "Tone went over 3 times, highest plus 5.1.", f"  said: {said!r}")
    check(isinstance(m["song"].get("peak_beat"), (int, float)) and m["song"]["peak_beat"] < 5.5,
          f"  where the highest peak was: beat {m['song'].get('peak_beat')}")
    report = mixer.report_words(song, m)
    check("went over 3 times" in report and "true peak" in report, f"  the report: {report[:120]!r}")

    # 4. Phase invert cancels a copy; and correlation sees it.
    song = tone_song("Tone", "Tone")
    song.tracks[1]["invert"] = 3
    r, path = render(song, "cancel.wav")
    L, R, rate = read_pcm(path)
    check(db_peak(L, 0.5, 7.5) < -80, f"a copy with its phase inverted cancels: {db_peak(L, 0.5, 7.5):.1f} dB")
    song = tone_song("Tone")
    song.tracks[0]["invert"] = 2
    m = play_for(song, 1.5)
    c = m["song"].get("correlation_lowest")
    check(near(c, -1.0, 0.05), f"  one side inverted: correlation {c} (wanted -1)")
    check("cancel" in mixer.correlation_words(c), f"  said: {mixer.correlation_words(c)!r}")

    # 5. Width: 0 is mono; trim.
    song = tone_song("Apart")
    r, path = render(song, "apart.wav")
    L, R, _ = read_pcm(path)
    diff_before = max(abs(a - b) for a, b in zip(L[RATE:2 * RATE], R[RATE:2 * RATE]))
    song.tracks[0]["width"] = 0
    r, path = render(song, "mono.wav")
    L, R, _ = read_pcm(path)
    diff = max(abs(a - b) for a, b in zip(L[RATE:2 * RATE], R[RATE:2 * RATE]))
    check(diff_before > 0.1 and diff < 0.001, f"width 0 makes it mono: left and right differ by {diff:.5f} "
          f"(before {diff_before:.3f})")
    song = tone_song("Tone")
    base = db_rms(read_pcm(render(song, "base.wav")[1])[0], 1, 3)
    song.tracks[0]["trim"] = -6
    trimmed = db_rms(read_pcm(render(song, "trim.wav")[1])[0], 1, 3)
    check(near(trimmed - base, -6, 0.2), f"input trim minus 6: {trimmed - base:.2f} dB")

    # 6. The pan laws: hard left and the centre.
    def left_right(law, place):
        song = tone_song("Tone")
        song.pan_law = law
        if place:
            song.tracks[0]["pan"] = place
        L, R, _ = read_pcm(render(song, f"law{law}{place}.wav")[1])
        return db_rms(L, 1, 3) - base, db_rms(R, 1, 3) - base
    got = {law: (left_right(law, 0), left_right(law, -100)) for law in range(4)}
    want = {0: ((0, 0), (3.01, None)), 1: ((-3.01, -3.01), (0, None)), 2: ((-6.02, -6.02), (0, None)),
            3: ((0, 0), (0, None))}
    for law, ((cl, cr), (hl, _hr)) in want.items():
        (gcl, gcr), (ghl, ghr) = got[law]
        check(near(gcl, cl, 0.3) and near(gcr, cr, 0.3) and near(ghl, hl, 0.3) and ghr < -60,
              f"pan law {law}: centre {gcl:.1f} {gcr:.1f}, hard left {ghl:.1f} and {ghr:.0f} dB")

    # 7. Sona Studio's own effects.
    def with_effect(name, etype, settings, file="Tone", **more):
        song = tone_song(file)
        sounds.add_effect(song, 0, {"kind": "builtin", "type": etype, "name": etype, "settings": settings})
        r, path = render(song, name, **more)
        check(r.get("ok"), f"  {etype} renders: {r.get('error', '')}")
        return read_pcm(path) if r.get("ok") else ([0.0], [0.0], RATE)
    L, R, _ = with_effect("eq.wav", "sonaEq", {"mid_freq": 997, "mid_gain": 6, "mid_q": 1})
    check(near(db_rms(L, 1, 3) - base, 6, 0.5), f"the equalizer boosts its band by 6: {db_rms(L, 1, 3) - base:.2f} dB")
    L, R, _ = with_effect("eqcut.wav", "sonaEq", {"highmid_freq": 3000, "highmid_gain": -12, "highmid_q": 4})
    check(near(db_rms(L, 1, 3) - base, 0, 0.5), f"  a band far away leaves it: {db_rms(L, 1, 3) - base:.2f} dB")
    L, R, _ = with_effect("hp.wav", "sonaHighPass", {"freq": 1994, "slope": 3})
    check(db_rms(L, 1, 3) - base < -40, f"  a 48 dB high-pass an octave above: {db_rms(L, 1, 3) - base:.1f} dB")
    L, R, _ = with_effect("comp.wav", "sonaCompressor", {"threshold": -20, "ratio": 4, "attack": 1, "release": 150,
                                                          "knee": 0, "makeup": 0}, file="Loud")
    loud = 20 * math.log10(0.5)
    check(near(db_peak(L, 2, 3), loud - 10.5, 1.5),
          f"the compressor: -6 dB over a threshold of -20 at 4 to 1 comes out at {db_peak(L, 2, 3):.1f} (wanted {loud - 10.5:.1f})")
    L, R, _ = with_effect("comp-makeup.wav", "sonaCompressor", {"threshold": -20, "ratio": 4, "attack": 1,
                                                                 "release": 150, "knee": 0, "makeup": 6}, file="Loud")
    check(near(db_peak(L, 2, 3), loud - 4.5, 1.5), f"  with 6 of makeup: {db_peak(L, 2, 3):.1f}")
    L, R, _ = with_effect("limit.wav", "sonaLimiter", {"ceiling": -1, "gain": 12, "release": 50}, file="Loud")
    check(-1.6 < db_peak(L, 0.0, 7.5) <= -0.98, f"the limiter: +6 dB in, ceiling -1, out at {db_peak(L, 0.0, 7.5):.2f}")
    L, R, _ = with_effect("gate.wav", "sonaGate", {"threshold": -40, "range": 60, "ratio": 20}, file="Quiet",
                          bits=24)
    q = db_rms(read_pcm(render(tone_song("Quiet"), "quiet.wav", bits=24)[1])[0], 1, 3)
    check(db_rms(L, 1, 3) - q < -50, f"the gate silences what is under its threshold: {db_rms(L, 1, 3) - q:.1f} dB")
    L, R, _ = with_effect("imager.wav", "sonaImager", {"width": 0}, file="Apart")
    check(max(abs(a - b) for a, b in zip(L[RATE:2 * RATE], R[RATE:2 * RATE])) < 0.001, "  the stereo width effect at 0: mono")
    for etype in ("sonaDeesser", "sonaSaturation", "sonaLowPass", "sonaTremolo", "sonaVibrato", "sonaFlanger"):
        L, R, _ = with_effect(etype + ".wav", etype, {})
        level = db_rms(L, 1, 3)
        check(-60 < level < 6 and all(v == v for v in L[:1000]), f"  {etype} plays: {level:.1f} dB")

    # 8. Their settings in words, and typed.
    song = tone_song("Tone")
    uid, _w = sounds.add_effect(song, 0, {"kind": "builtin", "type": "sonaEq", "name": "Equalizer"})
    send(song)
    ps = eng.call("params", track=song.tracks[0]["id"], effect=uid).get("params", [])
    names = [p["name"] for p in ps]
    texts = {p["name"]: p["text"] for p in ps}
    check("Low middle: frequency" in names and texts.get("Low middle: frequency") == "300 hertz"
          and texts.get("Middle: boost or cut") == "0 decibels" and texts.get("Low cut: slope") == "off",
          f"the equalizer's settings in words: {[(n, texts[n]) for n in names[:5]]}")
    n = names.index("High middle: frequency")
    r = eng.call("param", track=song.tracks[0]["id"], effect=uid, n=n, text="2.5k")
    check(r.get("text") == "2.5 kilohertz", f"  typed 2.5k: {r.get('text')!r}")
    n = names.index("Middle: boost or cut")
    r = eng.call("param", track=song.tracks[0]["id"], effect=uid, n=n, text="minus 3")
    check(r.get("text") == "minus 3 decibels", f"  typed minus 3: {r.get('text')!r}")
    first, _w = sounds.add_strip(song, 0, "bass")
    send(song)
    ps = eng.call("params", track=song.tracks[0]["id"], effect=song.tracks[0]["effects"][3]["uid"]).get("params", [])
    ratio = next((p["text"] for p in ps if p["name"] == "Ratio"), None)
    check(ratio == "4 to 1", f"  a channel strip's compressor is set as the strip says: {ratio!r}")
    r, path = render(song, "strip.wav")
    check(r.get("ok") and db_rms(read_pcm(path)[0], 1, 3) > -40, "  and plays")

    # 9. Plugin delay compensation: a limiter that looks 5 ms ahead. Tracktion
    # runs what comes before such a plugin that much ahead of the rest, so
    # everything comes out together; the first 5 ms after where playing or
    # a render starts are not heard on that track (README.md, "The mixing
    # console"), so the clicks start later.
    song = tone_song("Clicks", "Clicks")
    sounds.add_effect(song, 0, {"kind": "builtin", "type": "sonaLimiter", "name": "Limiter",
                                "settings": {"ceiling": 0, "gain": 0}})
    _r, a = render(song, "pdc-a.wav", alone=0)
    _r, b = render(song, "pdc-b.wav", alone=1)
    A, _x, _ = read_pcm(a)
    B, _y, _ = read_pcm(b)

    def first_click(x):
        return next((i for i, v in enumerate(x) if abs(v) > 0.1), None)
    fa, fb = first_click(A), first_click(B)
    check(fa is not None and fb is not None and abs(fa - fb) <= 1,
          f"a track with a 5 ms look-ahead limiter and one without are in time: clicks at samples {fa} and {fb}")
    lat = eng.call("meters").get("latency_samples", 0)
    send(song)
    eng.call("play", **{"from": 0})
    time.sleep(0.5)
    lat = eng.call("meters").get("latency_samples", 0)
    eng.call("stop")
    check(lat >= 220, f"  Tracktion counts the limiter's delay: {lat} samples")
    song.tracks[1]["invert"] = 3
    r, path = render(song, "pdc-cancel.wav")
    L, _R, _ = read_pcm(path)
    check(db_peak(L, 0.2, 7.5) < -60, f"  the two together, one inverted, cancel: {db_peak(L, 0.2, 7.5):.1f} dB")
    song = tone_song("Clicks", "Clicks")
    sounds.add_effect(song, 0, {"kind": "builtin", "type": "sonaVibrato", "name": "Vibrato", "settings": {"depth": 0}})
    _r, a = render(song, "pdc-va.wav", alone=0)
    _r, b = render(song, "pdc-vb.wav", alone=1)
    fa, fb = first_click(read_pcm(a)[0]), first_click(read_pcm(b)[0])
    check(fa is not None and fb is not None and abs(fa - fb) <= 1, f"  and with the vibrato's 5 ms: {fa} and {fb}")

    eng.call("quit")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--engine"] and len(args) == 2:
        here = os.environ.get("SONA_STUDIO_PY") or os.path.join(args[1], "share", "sona-studio")
        model(here)
        engine(args[1])
    elif len(args) == 1:
        model(os.path.join(args[0], "sona-studio"))
    else:
        print(__doc__)
        sys.exit(2)
    if failures:
        print(f"\n{len(failures)} failed:")
        for f in failures:
            print("  " + f)
        sys.exit(1)
    print("\nAll passed.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""checks/studio-sampler-test.py: Sona Studio's sampler, drum sampler, slicer,
sound to notes, and My instruments (sonastudio/sampler.py).

    python3 checks/studio-sampler-test.py SONA
        Model checks (no sound engine, no external binaries). Part of the
        programs check.
    python3 checks/studio-sampler-test.py --engine SONA STUDIO --sfizz SFIZZ
        Real ffmpeg, aubio, sfizz and sona-studio-engine: pitch finding,
        onset slicing, melody and drum transcription, and rendering sampler
        and drum kit tracks through sfizz (with spaces in file paths).
        Part of the studio flake check.
"""

import array
import math
import os
import random
import shutil
import sys
import tempfile
import wave

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def write_wav(path, samples, rate=48000):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = array.array("h", (max(-32767, min(32767, int(round(x * 32767)))) for x in samples))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def read_wav_mono(path):
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())
    if sw == 2:
        a = array.array("h")
        a.frombytes(raw)
        vals = [x / 32768.0 for x in a]
    elif sw == 3:
        vals = []
        for i in range(0, len(raw), 3):
            v = int.from_bytes(raw[i:i + 3], "little", signed=True)
            vals.append(v / 8388608.0)
    else:
        raise ValueError(f"unsupported sample width {sw}")
    if ch > 1:
        vals = [sum(vals[i:i + ch]) / ch for i in range(0, len(vals), ch)]
    return vals, rate


def rms(samples):
    if not samples:
        return 0.0
    return math.sqrt(sum(x * x for x in samples) / len(samples))


def zcr_hz(samples, rate):
    if len(samples) < 2:
        return 0.0
    crossings = sum(1 for a, b in zip(samples, samples[1:]) if (a < 0) != (b < 0))
    return crossings / 2.0 / (len(samples) / rate)


def sine_wave(freq, seconds, rate=48000, amp=0.6):
    n = int(round(seconds * rate))
    fade = min(n // 10, int(0.01 * rate))
    out = []
    for i in range(n):
        env = 1.0
        if i < fade:
            env = i / float(fade)
        elif i >= n - fade:
            env = (n - 1 - i) / float(fade)
        out.append(amp * env * math.sin(2.0 * math.pi * freq * i / rate))
    return out


def model_tests(sona):
    sys.path.insert(0, os.path.join(sona, "sona-studio"))
    from sonastudio import notes, parts, recordings, sampler, song as song_mod, sounds, touchpads

    scratch = tempfile.mkdtemp(prefix="sampler-model-")
    try:
        rec_dir = os.path.join(scratch, "Recordings")
        studio_dir = os.path.join(scratch, "Studio")
        cache_dir = os.path.join(scratch, "Cache")
        os.makedirs(rec_dir, exist_ok=True)
        os.makedirs(studio_dir, exist_ok=True)
        sampler.FOLDERS["recordings"] = rec_dir
        sampler.FOLDERS["studio"] = studio_dir
        sampler.FOLDERS["cache"] = cache_dir

        # Create a real dummy WAV file in a path with SPACES
        wav_rel = "My song/Sampler/my voice.wav"
        wav_path = os.path.join(rec_dir, wav_rel)
        write_wav(wav_path, sine_wave(440.0, 0.5))

        # 1. keys_spec, sfz_text (spaces in path), sfz_file
        spec = sampler.keys_spec(wav_rel, 0.5, start=0.05, end=0.45, root=69, cents=12, found=True)
        check(spec["mode"] == "keys" and spec["root"] == 69 and spec["found"] is True, "keys_spec fields")
        sfz = sampler.sfz_text(spec)
        check(sfz is not None and f"\nsample={wav_path}\n" in sfz, "sfz_text puts sample= path with spaces on its own line")
        check("pitch_keycenter=69" in sfz and "tune=-12" in sfz and "loop_mode=no_loop" in sfz,
              "sfz_text has root, tune, and no_loop")
        spec_loop = dict(spec, loop=True, loop_start=0.1, loop_end=0.4)
        sfz_loop = sampler.sfz_text(spec_loop)
        check("loop_mode=loop_continuous" in sfz_loop and "loop_start=" in sfz_loop, "sfz_text loop opcodes")
        sfz_p = sampler.sfz_file(spec)
        check(sfz_p is not None and os.path.isfile(sfz_p), "sfz_file writes cached .sfz")
        check(sampler.sfz_file(spec) == sfz_p, "sfz_file returns same path for same spec")
        check(sampler.sfz_file(spec_loop) != sfz_p, "sfz_file returns new path for changed spec")

        # 2. give, set_value, undo, sounds.engine_sound, sounds.plugin_of
        s = song_mod.Song()
        s.tempo = 120
        idx, words = sampler.give(s, 0, "My voice", spec, drums=False)
        check(idx == 0 and len(s.tracks) == 1 and sampler.is_sampler(s.tracks[0]["instrument"]),
              f"give creates notes track with sampler: {words}")
        check(sounds.plugin_of(s.tracks[0]) == "My voice (Sampler)",
              f"sounds.plugin_of names Sampler: {sounds.plugin_of(s.tracks[0])}")
        es = sounds.engine_sound(s.tracks[0]["instrument"], s.tracks[0]["sound"], "", "")
        check(es.get("plugin") == "sfizz" and es.get("sfz") == sfz_p, "sounds.engine_sound returns sfizz + sfz")

        run_undo = []
        w1 = sampler.set_value(s, 0, "root", 60, run=run_undo)
        w2 = sampler.set_value(s, 0, "loop", True, run=run_undo)
        w3 = sampler.set_value(s, 0, "attack", 0.1, run=run_undo)
        w4 = sampler.set_value(s, 0, "release", 1.0, run=run_undo)
        check("C 4" in w1 and "Loops" in w2 and "100 milliseconds" in w3 and "1 second" in w4,
              "set_value updates root, loop, attack, release")
        check(sampler.of(s.tracks[0])["root"] == 60 and sampler.of(s.tracks[0])["loop"] is True,
              "set_value persisted on track")
        s.undo()
        check(sampler.of(s.tracks[0])["root"] == 69 and sampler.of(s.tracks[0])["loop"] is False,
              "single undo reverts grouped SamplerWindow edits")
        check(sampler.step(spec, "attack", 1) == 0.02 and sampler.step(spec, "release", 1) == 0.6,
              "step advances attack and release")
        check(abs(sampler.step(spec, "start", 1, fine=True) - 0.051) < 1e-6, "fine step is 1 ms")

        # 3. Drum sampler kit, pads, pad_names, touchpads, parts.Notes, notes.played_words
        kspec = sampler.kit_spec(slices=False)
        kidx, kwords = sampler.give(s, 0, "My kit", kspec, drums=True)
        check(kidx == 1 and s.tracks[1]["sound"] == "drums", f"give creates new drum track for kit: {kwords}")
        kick_rel = "My song/Sampler/my kick.wav"
        write_wav(os.path.join(rec_dir, kick_rel), sine_wave(70.0, 0.2))
        w_pad = sampler.set_pad(s, kidx, 0, kick_rel, 0.2, name="boom kick")
        check("Pad 1, boom kick" in w_pad, f"set_pad words: {w_pad}")
        check(sampler.pad_names(s.tracks[kidx]) == {36: "boom kick"}, "pad_names returns custom pad name")
        tpads = touchpads.drum_pads(s.tracks[kidx])
        check(tpads[0] == (36, "boom kick") and "empty" in tpads[1][1], f"touchpads.drum_pads uses custom names: {tpads[:2]}")
        pw = notes.played_words({36}, False, True, pad_names=sampler.pad_names(s.tracks[kidx]))
        check(pw == "boom kick", f"notes.played_words uses custom pad name: {pw}")
        # Add a part on the kit track and check parts.Notes
        part = parts.make("Beat", "drums", [{"pitch": 36, "beat": 0.0, "length": 0.25, "velocity": 100}], 4.0)
        s.tracks[kidx]["items"].append({"start": 0.0, "loop": part})
        ns = parts.Notes(s, kidx, s.tracks[kidx]["items"][0])
        check(ns.line(ns.notes[0]).startswith("boom kick,"), f"parts.Notes uses custom pad name: {ns.line(ns.notes[0])}")
        sampler.rename_pad(s, kidx, 0, "sub kick")
        check(sampler.pad_names(s.tracks[kidx]) == {36: "sub kick"}, "rename_pad updates name")
        sampler.clear_pad(s, kidx, 0)
        check(sampler.pad_names(s.tracks[kidx]) == {}, "clear_pad removes pad")
        s.undo()
        check(sampler.pad_names(s.tracks[kidx]) == {36: "sub kick"}, "undo restores cleared pad")

        # 4. Slicer model: slices_by_hits, slices_by_beats, slice_to_kit + origin=0.0
        cuts_h = sampler.slices_by_hits([0.0, 0.25, 0.5, 0.75], 0.0, 1.0)
        check(len(cuts_h) == 4 and cuts_h[0] == (0.0, 0.25) and cuts_h[-1] == (0.75, 1.0),
              f"slices_by_hits: {cuts_h}")
        cuts_b = sampler.slices_by_beats(0.0, 2.0, 0.5, 0.5)
        check(len(cuts_b) == 8 and cuts_b[0] == (0.0, 0.25), f"slices_by_beats: {len(cuts_b)} slices")
        # Create an audio clip with lead > 0 to verify origin=0.0 works properly
        rec_track = s.new_track(recordings.SOUND)
        rec_lp = recordings.take_loop(1, wav_rel, {"seconds": 1.0, "lead": 0.2}, 120)
        rec_item = {"start": 4.0, "loop": rec_lp}
        rec_track["items"].append(rec_item)
        sidx, swords = sampler.slice_to_kit(s, len(s.tracks) - 1, rec_item, wav_rel, 1.0, cuts_h, "Loop", origin=0.0)
        check(sidx is not None and "4 slices" in swords, f"slice_to_kit: {swords}")
        sliced_notes = s.tracks[sidx]["items"][0]["loop"]["notes"]
        check(len(sliced_notes) == 4 and sliced_notes[0]["beat"] == 0.0 and sliced_notes[1]["beat"] == 0.5,
              f"sliced part notes aligned to beats: {sliced_notes[:2]}")

        # 5. Sound to notes model: hit_kind, ends_in_silence, place_notes
        rate = sampler.ANALYSIS_RATE
        kick_sig = sine_wave(70.0, 0.08, rate=rate)
        rng = random.Random(42)
        hat_sig = [0.5 * (rng.random() * 2 - 1) for _ in range(int(0.08 * rate))]
        snare_sig = sine_wave(700.0, 0.08, rate=rate)
        check(sampler.hit_kind(kick_sig, 0.0, rate) == "kick", f"hit_kind kick: {sampler.hit_kind(kick_sig, 0.0, rate)}")
        check(sampler.hit_kind(hat_sig, 0.0, rate) == "hihat", f"hit_kind hihat: {sampler.hit_kind(hat_sig, 0.0, rate)}")
        check(sampler.hit_kind(snare_sig, 0.0, rate) == "snare", f"hit_kind snare: {sampler.hit_kind(snare_sig, 0.0, rate)}")

        sig = sine_wave(440.0, 0.2, rate=rate) + [0.0] * int(0.8 * rate)
        trimmed = sampler.ends_in_silence([(69, 0.0, 1.0)], sig, rate=rate)
        check(trimmed[0][2] < 0.35, f"ends_in_silence cuts trailing silence: {trimmed}")

        beat_of = sampler.seconds_to_beats(s, 0.0)
        m_notes = sampler.notes_from_melody([(60, 0.0, 0.45), (64, 0.5, 0.95)], sig, 0.0, beat_of)
        pidx, pwords = sampler.place_notes(s, 0, 0.0, m_notes, drums=False, tidy=True, name="Hummed")
        check(pidx is not None and "2 notes" in pwords and "C 4" in pwords and "E 4" in pwords,
              f"place_notes melody: {pwords}")
        d_notes = sampler.notes_from_hits([0.0], kick_sig, beat_of)
        didx, dwords = sampler.place_notes(s, kidx, 4.0, d_notes, drums=True, tidy=True, name="Tapped")
        check(didx is not None and "1 hit: 1 kick" in dwords, f"place_notes drums: {dwords}")

        # 6. My instruments: save_mine, my_list, sounds.kinds, adopt
        check(sampler.my_list() == [], "My instruments empty at start")
        check(not any(k["label"] == "My instruments" for k in sounds.kinds("electric-piano", [], "")),
              "sounds.kinds hides My instruments when empty")
        saved_w = sampler.save_mine(spec, "Warm voice")
        check(saved_w and "Kept Warm voice" in saved_w, f"save_mine: {saved_w}")
        check(sampler.save_mine(spec, "Warm voice", replace=False) is None, "save_mine asks before replacing")
        ml = sampler.my_list()
        check(len(ml) == 1 and ml[0]["name"] == "Warm voice" and not ml[0]["drums"], f"my_list: {ml}")
        check(any(k["label"] == "My instruments" for k in sounds.kinds("electric-piano", [], "")),
              "sounds.kinds includes My instruments when non-empty")
        minst = sampler.mine_instrument(ml[0])
        check(minst["sampler"]["file"].startswith(sampler.MINE), "mine_instrument uses mine: prefix")
        adopted = sampler.adopt(s, minst, "Other song")
        check(adopted["sampler"]["file"].startswith("Other song/Sampler/"), f"adopt copies into song folder: {adopted['sampler']['file']}")
        check(sampler.file_path(adopted["sampler"]["file"]) is not None, "adopted sound exists on disk")

        # 7. Missing files
        os.remove(wav_path)
        check(sampler.sfz_text(spec) is None, "sfz_text returns None when sound missing")
        mw = sampler.missing_words(s)
        check(mw is not None and "missing" in mw, f"missing_words reports missing sampler sound: {mw}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def engine_tests(sona, studio, sfizz_path):
    sys.path.insert(0, os.path.join(sona, "sona-studio"))
    from sonastudio import engine as eng_mod, parts, recordings, sampler, song as song_mod

    scratch = tempfile.mkdtemp(prefix="sampler-engine-")
    try:
        rec_dir = os.path.join(scratch, "Recordings")
        studio_dir = os.path.join(scratch, "Studio")
        cache_dir = os.path.join(scratch, "Cache")
        src_dir = os.path.join(scratch, "Sources")
        os.makedirs(rec_dir, exist_ok=True)
        os.makedirs(studio_dir, exist_ok=True)
        os.makedirs(src_dir, exist_ok=True)
        sampler.FOLDERS["recordings"] = rec_dir
        sampler.FOLDERS["studio"] = studio_dir
        sampler.FOLDERS["cache"] = cache_dir

        # 1. Generate a 440 Hz (A 4 = MIDI 69) tone with leading/trailing silence
        a4_src = os.path.join(src_dir, "a4 tone.wav")
        a4_sig = [0.0] * int(0.15 * 48000) + sine_wave(440.0, 0.6) + [0.0] * int(0.15 * 48000)
        write_wav(a4_src, a4_sig)

        song_rel = "Test song with spaces"
        smp_folder = os.path.join(rec_dir, song_rel, sampler.FOLDER)
        spec = sampler.make_keys_from_file(a4_src, smp_folder, song_rel, "A4 Voice")
        check(spec["root"] == 69 and abs(spec["cents"]) <= 15 and spec["found"],
              f"aubiopitch finds A 4 (69): root={spec['root']} cents={spec['cents']} found={spec['found']}")
        check(0.10 <= spec["start"] <= 0.17 and 0.72 <= spec["end"] <= 0.85,
              f"sound_edges trims silence: start={spec['start']:.3f} end={spec['end']:.3f}")

        # 2. Generate a 3-note melody (C 4, E 4, G 4) and run analyze_to_notes
        mel_src = os.path.join(src_dir, "melody.wav")
        gap = [0.0] * int(0.08 * 48000)
        mel_sig = (sine_wave(261.63, 0.42) + gap +
                   sine_wave(329.63, 0.42) + gap +
                   sine_wave(392.00, 0.42) + gap)
        write_wav(mel_src, mel_sig)
        s = song_mod.Song()
        s.tempo = 120
        found_mel = sampler.analyze_to_notes(mel_src, s, 0.0, drums=False)
        pitches = [n["pitch"] for n in found_mel]
        check(len(found_mel) >= 3 and 60 in pitches and 64 in pitches and 67 in pitches,
              f"aubionotes transcribes C 4, E 4, G 4: {pitches}")

        # 3. Generate a 4-hit percussive loop and test slice_clip + analyze_to_notes(drums=True)
        drum_src = os.path.join(src_dir, "drums.wav")
        rng = random.Random(7)
        hit_k = [0.8 * math.exp(-i / 1400.0) * math.sin(2 * math.pi * 65 * i / 48000) for i in range(4800)]
        hit_s = [0.7 * math.exp(-i / 1200.0) * (0.5 * math.sin(2 * math.pi * 650 * i / 48000) + 0.5 * (rng.random() * 2 - 1))
                 for i in range(4800)]
        hit_h = [0.6 * math.exp(-i / 600.0) * (rng.random() * 2 - 1) for i in range(4800)]
        pad_z = [0.0] * (24000 - 4800)  # 0.5 s per beat at 120 BPM
        drum_sig = hit_k + pad_z + hit_s + pad_z + hit_h + pad_z + hit_s + pad_z
        write_wav(drum_src, drum_sig)

        found_hits = sampler.analyze_to_notes(drum_src, s, 0.0, drums=True)
        check(len(found_hits) >= 3, f"aubioonset finds drum hits: {len(found_hits)} hits")

        rec_rel = f"{song_rel}/drums_clip.wav"
        shutil.copyfile(drum_src, os.path.join(rec_dir, rec_rel))
        rt = s.new_track(recordings.SOUND)
        rlp = recordings.take_loop(1, rec_rel, {"seconds": 2.0, "lead": 0.0}, 120)
        ritem = {"start": 0.0, "loop": rlp}
        rt["items"].append(ritem)
        sidx, swords = sampler.slice_clip(s, 0, ritem, os.path.join(rec_dir, rec_rel), smp_folder, song_rel, mode="hits")
        check(sidx is not None and len(sampler.of(s.tracks[sidx])["pads"]) >= 3,
              f"slice_clip by hits creates pads: {len(sampler.of(s.tracks[sidx])['pads'])} pads")
        bidx, _bw = sampler.slice_clip(s, 0, ritem, os.path.join(rec_dir, rec_rel), smp_folder, song_rel,
                                       mode="beats", beats_each=0.5)
        check(bidx is not None and len(sampler.of(s.tracks[bidx])["pads"]) == 8,
              f"slice_clip by beats creates 8 eighth-note pads: {len(sampler.of(s.tracks[bidx])['pads'])}")

        # 4. Real engine + sfizz rendering!
        env = dict(os.environ)
        env["HOME"] = scratch
        env["SONA_STUDIO_PLUGIN_PATH"] = sfizz_path
        env["SONA_STUDIO_FAKE_AUDIO"] = "1"
        log = open(os.path.join(scratch, "engine.log"), "w")
        e = eng_mod.Engine(os.path.join(studio, "bin", "sona-studio-engine"), env=env, stderr=log)
        check(e.ready.wait(60) and not e.gone, "sona-studio-engine starts with sfizz")
        scan = e.call("scan", timeout=120, fresh=True)
        check(scan.get("ok"), f"engine scans sfizz: {scan.get('ok')}")

        def render_notes(inst, note_list, out_name):
            rs = song_mod.Song()
            rs.tempo = 120
            tr = rs.new_track("drums" if inst["sampler"]["mode"] == "kit" else "electric-piano")
            tr["instrument"] = inst
            tr["items"].append({"start": 0.0, "loop": parts.make("P", tr["sound"], note_list, 2.0)})
            r1 = e.call("song", timeout=120, bpm=rs.tempo, tempos=rs.engine_tempos(), master_db=0.0,
                        tracks=rs.engine_tracks("", "", lambda lp: None), meter=rs.meter.engine())
            check(r1.get("ok"), f"engine loads song for {out_name}")
            out_wav = os.path.join(scratch, out_name)
            r2 = e.call("render", timeout=120, path=out_wav, start=0.0, end=2.0, tail=0, bits=16, rate=48000)
            check(r2.get("ok") and os.path.isfile(out_wav), f"engine renders {out_name}")
            return read_wav_mono(out_wav)

        # Render keys sampler at A 4 (69, root -> 440 Hz) and A 5 (81, octave up -> 880 Hz)
        keys_inst = sampler.instrument("A4 Voice", spec)
        w_low, rate_l = render_notes(keys_inst, [{"pitch": 69, "beat": 0.0, "length": 1.0, "velocity": 110}], "keys_a4.wav")
        w_high, rate_h = render_notes(keys_inst, [{"pitch": 81, "beat": 0.0, "length": 1.0, "velocity": 110}], "keys_a5.wav")
        check(rms(w_low) > 0.02, f"keys sampler renders non-silent A 4 (rms={rms(w_low):.4f})")
        check(rms(w_high) > 0.02, f"keys sampler renders non-silent A 5 (rms={rms(w_high):.4f})")
        # Measure pitch in the middle of the note (0.05s..0.25s: A 5 plays at 2x speed, so 0.6s -> 0.3s)
        hz_low = zcr_hz(w_low[int(0.05 * rate_l):int(0.25 * rate_l)], rate_l)
        hz_high = zcr_hz(w_high[int(0.05 * rate_h):int(0.25 * rate_h)], rate_h)
        check(380 <= hz_low <= 500, f"A 4 plays near 440 Hz (measured {hz_low:.1f} Hz)")
        check(780 <= hz_high <= 980, f"A 5 plays near 880 Hz (measured {hz_high:.1f} Hz)")

        # Render drum kit sampler (sliced kit from above)
        kit_inst = s.tracks[sidx]["instrument"]
        pad0 = sampler.KIT_NOTES[0]
        pad1 = sampler.KIT_NOTES[1]
        w_p0, _ = render_notes(kit_inst, [{"pitch": pad0, "beat": 0.0, "length": 0.5, "velocity": 110}], "kit_p0.wav")
        w_p1, _ = render_notes(kit_inst, [{"pitch": pad1, "beat": 0.0, "length": 0.5, "velocity": 110}], "kit_p1.wav")
        check(rms(w_p0) > 0.003 and rms(w_p1) > 0.003,
              f"kit sampler renders non-silent pads (p0={rms(w_p0):.4f}, p1={rms(w_p1):.4f})")
        diff = rms([a - b for a, b in zip(w_p0, w_p1)])
        check(diff > 0.003, f"different kit pads produce different audio (diff rms={diff:.4f})")

        e.close()
        log.close()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main():
    args = sys.argv[1:]
    if args and args[0] == "--engine":
        sona = os.path.abspath(args[1])
        studio = os.path.abspath(args[2])
        sfizz = args[args.index("--sfizz") + 1] if "--sfizz" in args else os.environ.get("SONA_STUDIO_PLUGIN_PATH", "")
        engine_tests(sona, studio, sfizz)
    else:
        sona = os.path.abspath(args[0] if args else os.path.join(os.path.dirname(__file__), ".."))
        model_tests(sona)
    print(f"{len(failures)} failure(s)" if failures else "all passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

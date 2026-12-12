#!/usr/bin/env python3
"""checks/studio-chords-test.py: Sona Studio's chord track
(sona-studio/sonastudio/chords.py, song.py, bars.py, miditools.py,
words.py), with no window.

    python3 checks/studio-chords-test.py SONA
    python3 checks/studio-chords-test.py --engine STUDIO

SONA is the Sona folder; STUDIO the built sona-studio package. The model
part checks chord parsing (letters, sharps/flats, qualities, slash chords,
Roman numerals, N.C., progressions), naming in all four word sets, putting,
changing, removing, clearing, bar splitting in 4/4 and 3/4, key chords,
guessing chords from notes (whole bars and split bars), fitting notes to
chords, toggling follow_chords, hearing and making a track from the chords,
moving chords with bars (insert, delete, copy/paste), note generators using
the chord track, song file round-trip, and undo/redo. The engine part
renders a track following the chord track (and without it), the heard pad
track, and a track made from the chords.
"""

import math
import os
import struct
import sys
import tempfile
import wave

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def same(got, want, what):
    check(got == want, f"{what}: {got!r}" + ("" if got == want else f" (wanted {want!r})"))


def near(a, b, by=1e-5):
    return abs(a - b) <= by


def parse_tests(S, C):
    s = S.Song()
    s.root, s.mode = 0, "major"

    c = C.parse_one("C", s)
    same((c["root"], c["quality"], c.get("bass")), (0, "", None), "C parses as C major")
    c = C.parse_one("Am", s)
    same((c["root"], c["quality"]), (9, "m"), "Am parses as A minor")
    c = C.parse_one("F7", s)
    same((c["root"], c["quality"]), (5, "7"), "F7 parses as F dominant 7")
    c = C.parse_one("Bb maj7", s)
    same((c["root"], c["quality"], c.get("flats")), (10, "maj7", True), "Bb maj7 parses with flats")
    c = C.parse_one("F sharp minor 7", s)
    same((c["root"], c["quality"]), (6, "m7"), "F sharp minor 7 parses")
    c = C.parse_one("G/B", s)
    same((c["root"], c["quality"], c.get("bass")), (7, "", 11), "G/B parses as slash chord")
    c = C.parse_one("C over E", s)
    same((c["root"], c["quality"], c.get("bass")), (0, "", 4), "C over E parses as slash chord")
    c = C.parse_one("Dm7b5", s)
    same((c["root"], c["quality"]), (2, "m7b5"), "Dm7b5 parses as half-diminished")
    c = C.parse_one("Cdim7", s)
    same((c["root"], c["quality"]), (0, "dim7"), "Cdim7 parses")
    c = C.parse_one("Gaug", s)
    same((c["root"], c["quality"]), (7, "aug"), "Gaug parses")
    c = C.parse_one("Dsus4", s)
    same((c["root"], c["quality"]), (2, "sus4"), "Dsus4 parses")
    c = C.parse_one("Asus2", s)
    same((c["root"], c["quality"]), (9, "sus2"), "Asus2 parses")
    c = C.parse_one("E5", s)
    same((c["root"], c["quality"]), (4, "5"), "E5 power chord parses")
    c = C.parse_one("Cadd9", s)
    same((c["root"], c["quality"]), (0, "add9"), "Cadd9 parses")
    c = C.parse_one("Cmmaj7", s)
    same((c["root"], c["quality"]), (0, "mmaj7"), "Cmmaj7 parses")
    c = C.parse_one("N.C.", s)
    same(c["root"], None, "N.C. parses as no chord")
    c = C.parse_one("no chord", s)
    same(c["root"], None, "no chord parses as no chord")

    # Roman numerals follow the song's key.
    c = C.parse_one("V7", s)
    same((c["root"], c["quality"]), (7, "7"), "V7 in C major is G7")
    s.root = 7
    c = C.parse_one("V7", s)
    same((c["root"], c["quality"]), (2, "7"), "V7 in G major is D7")
    c = C.parse_one("ii", s)
    same((c["root"], c["quality"]), (9, "m"), "ii in G major is Am")
    s.root = 0

    # Bad chord names raise ChordError.
    for bad in ("", "H7", "G/Z", "banana"):
        raised = False
        try:
            C.parse_one(bad, s)
        except C.ChordError:
            raised = True
        check(raised, f"bad chord {bad!r} raises ChordError")

    # Multi-bar progressions.
    bars = C.parse("C Am F G", s)
    same(len(bars), 4, "C Am F G is 4 bars")
    same([b[0]["root"] for b in bars], [0, 9, 5, 7], "  roots C, A, F, G")
    bars = C.parse("C | Am | F G", s)
    same([len(b) for b in bars], [1, 1, 2], "C | Am | F G: 3 bars, F and G share bar 3")
    bars = C.parse("C, Am, F G", s)
    same([len(b) for b in bars], [1, 1, 2], "C, Am, F G with commas: same 3 bars")
    bars = C.parse("Bb maj7 C7", s)
    same(len(bars), 2, "Bb maj7 C7 is 2 bars (longest chord match)")


def word_set_tests(S, C, W):
    s = S.Song()
    s.root, s.mode = 0, "major"
    c_inv = C.parse_one("C/E", s)
    g7 = C.parse_one("G7", s)
    dm7 = C.parse_one("Dm7", s)

    old = W.mode()
    try:
        W.set_mode("producer")
        check(C.name(g7, s) == "G seventh", f"producer G7: {C.name(g7, s)}")
        check(C.name(c_inv, s) == "C major over E", f"producer C/E: {C.name(c_inv, s)}")
        check(W.text("Chord track") == "Chord track", "producer says Chord track")

        W.set_mode("classical")
        check(C.name(g7, s) == "G dominant seventh", f"classical G7: {C.name(g7, s)}")
        check(C.name(c_inv, s) == "C major, first inversion", f"classical C/E: {C.name(c_inv, s)}")
        check(W.text("Chord track") == "Chord chart", "classical says Chord chart")

        W.set_mode("jazz")
        check("minor 7" in C.name(dm7, s), f"jazz Dm7: {C.name(dm7, s)}")
        check(W.text("Chord track") == "Chord chart", "jazz says Chord chart")

        W.set_mode("band")
        check(C.name(g7, s) == "G 7", f"band G7: {C.name(g7, s)}")
        check(W.text("Chord track") == "Chord chart", "band says Chord chart")
    finally:
        W.set_mode(old)

    same(C.symbol(C.parse_one("Bb maj7", s), flats=True), "Bbmaj7", "symbol Bbmaj7")
    same(C.symbol(C.parse_one("G/B", s), flats=False), "G/B", "symbol G/B")
    same(C.symbol(C.parse_one("N.C.", s)), "N.C.", "symbol N.C.")


def editing_tests(S, C):
    s = S.Song()
    check("No chords yet" in C.here_words(s, 0.0), "here_words on empty chord track")

    words = C.put(s, 0.0, C.parse("C | Am | F G", s))
    check("bar 1" in words.lower() and "bar 3" in words.lower(), f"put 3 bars: {words}")
    same(len(s.chords), 4, "4 chords stored")
    same([c["beat"] for c in s.chords], [0, 4, 8, 10], "beats 0, 4, 8, 10 in 4/4")
    same(C.at(s, 6.0)["root"], 9, "at beat 6 is Am")
    same(C.at(s, 10.0)["root"], 7, "at beat 10 is G")
    hw = C.here_words(s, 0.0)
    check("C major" in hw and "A minor" in hw, f"here_words at bar 1 names C and next Am: {hw}")

    # Bar split in 3/4 time: 2 chords share bar -> beat 1 and beat 3 (0 and 2).
    s3 = S.Song()
    s3.meter.set_from(1, (3, 4))
    same(C.bar_split(s3, 1, 2), [0.0, 2.0], "3/4 split for 2 chords: beats 1 and 3")

    # Change one chord, undo, redo.
    c_am = s.chords[1]
    words = C.change_one(s, c_am, C.parse_one("Em", s))
    check("E minor" in words and "was A minor" in words, f"change_one: {words}")
    same(s.chords[1]["root"], 4, "bar 2 is now Em")
    s.undo()
    same(s.chords[1]["root"], 9, "undo restores Am")
    s.redo()
    same(s.chords[1]["root"], 4, "redo restores Em")

    # Remove a chord: the one before goes on.
    words = C.remove(s, s.chords[1])
    check("C major goes on there" in words, f"remove says chord before goes on: {words}")
    same(len(s.chords), 3, "3 chords left after remove")

    # Clear marked bars (bar 3 = beats 8..12): F and G inside bar 3 go,
    # G carries on from bar 4 (beat 12).
    C.clear(s, 8.0, 12.0)
    same([(c["beat"], c["root"]) for c in s.chords], [(0, 0), (12, 7)],
         "clear bar 3 removes chords inside bar 3, G carries on at bar 4")
    C.clear(s)
    same(s.chords, [], "clear all empties chord track")
    s.undo()
    same(len(s.chords), 2, "undo clear restores chords")


def key_chords_tests(S, C):
    s = S.Song()
    s.root, s.mode = 0, "major"
    kc = C.key_chords(s)
    check(len(kc) >= 14, f"C major has diatonic triads, sevenths and borrowed chords ({len(kc)})")
    check(any(lbl == "1" and c["root"] == 0 and c["quality"] == "" for lbl, c in kc), "1 is C major")
    check(any(lbl == "5" and c["root"] == 7 and c["quality"] == "7" for lbl, c in kc), "5 has G7")
    check(any(lbl == "borrowed" and c["root"] == 10 and c["quality"] == "" for lbl, c in kc), "borrowed Bb major")
    lines = C.key_chord_lines(s)
    check(lines[-1][0]["root"] is None, "key_chord_lines ends with No chord")


def guess_tests(S, C, P):
    s = S.Song()
    s.root, s.mode = 0, "major"
    t = s.new_track("electric-piano")
    # Bar 1: C major (C4, E4, G4); Bar 2: Am (A3, C4, E4); Bar 3: F then G (split bar)
    notes = [
        {"pitch": 60, "beat": 0.0, "length": 4.0, "velocity": 100},
        {"pitch": 64, "beat": 0.0, "length": 4.0, "velocity": 100},
        {"pitch": 67, "beat": 0.0, "length": 4.0, "velocity": 100},
        {"pitch": 57, "beat": 4.0, "length": 4.0, "velocity": 100},
        {"pitch": 60, "beat": 4.0, "length": 4.0, "velocity": 100},
        {"pitch": 64, "beat": 4.0, "length": 4.0, "velocity": 100},
        {"pitch": 53, "beat": 8.0, "length": 2.0, "velocity": 100},
        {"pitch": 57, "beat": 8.0, "length": 2.0, "velocity": 100},
        {"pitch": 60, "beat": 8.0, "length": 2.0, "velocity": 100},
        {"pitch": 55, "beat": 10.0, "length": 2.0, "velocity": 100},
        {"pitch": 59, "beat": 10.0, "length": 2.0, "velocity": 100},
        {"pitch": 62, "beat": 10.0, "length": 2.0, "velocity": 100},
    ]
    t["items"].append({"start": 0.0, "loop": P.make("Chords", "electric-piano", notes, 12)})
    words = C.guess_into(s, 0.0, 12.0)
    check("percent" in words, f"guess_into reports confidence: {words}")
    same([(c["beat"], c["root"], c["quality"]) for c in s.chords],
         [(0, 0, ""), (4, 9, "m"), (8, 5, ""), (10, 7, "")],
         "guessed C, Am, F, G (including split bar 3)")
    s.undo()
    same(s.chords, [], "undo guess_into clears guessed chords")

    # Drums only: cannot guess.
    sd = S.Song()
    dt = sd.new_track("drums")
    dt["items"].append({"start": 0.0, "loop": P.make("Beat", "drums",
                       [{"pitch": 36, "beat": 0.0, "length": 1.0, "velocity": 100}], 4)})
    check("no notes" in C.guess_into(sd, 0.0, 4.0).lower(), "guess_into ignores drums")


def follow_and_fit_tests(S, C, P):
    s = S.Song()
    s.root, s.mode = 0, "major"
    t = s.new_track("electric-piano")
    orig = [
        {"pitch": 60, "beat": 0.0, "length": 4.0, "velocity": 90},
        {"pitch": 64, "beat": 0.0, "length": 4.0, "velocity": 90},
        {"pitch": 67, "beat": 0.0, "length": 4.0, "velocity": 90},
    ]
    t["items"].append({"start": 0.0, "loop": P.make("Triad", "electric-piano", orig, 4)})
    C.put(s, 0.0, C.parse("Dm", s))

    fitted = C.fit_notes(s, orig, 0.0)
    pcs = sorted(n["pitch"] % 12 for n in fitted)
    same(pcs, [2, 5, 9], "C major triad fitted to Dm gives D, F, A")
    same([n["pitch"] for n in orig], [60, 64, 67], "original notes are not mutated")

    # Slash chord puts lowest root on the bass note.
    C.put(s, 0.0, C.parse("G/B", s))
    fitted_slash = C.fit_notes(s, orig, 0.0)
    pcs_slash = sorted(n["pitch"] % 12 for n in fitted_slash)
    check(11 in pcs_slash and 2 in pcs_slash, f"G/B has B and D: {pcs_slash}")

    # N.C. leaves notes untouched.
    C.put(s, 0.0, C.parse("N.C.", s))
    fitted_nc = C.fit_notes(s, orig, 0.0)
    same([n["pitch"] for n in fitted_nc], [60, 64, 67], "N.C. leaves notes as written")

    # Toggle follow on note track vs drums.
    C.put(s, 0.0, C.parse("Am", s))
    w1 = C.toggle_follow(s, t)
    check(C.follows(t) and "follows the chord track" in w1, f"toggle_follow turns on: {w1}")
    check("following the chords" in s.row_words(t), f"row_words says following the chords: {s.row_words(t)}")
    check("A minor" in s.what_is_at(0.0), f"what_is_at includes chord: {s.what_is_at(0.0)}")
    w2 = C.toggle_follow(s, t)
    check(not C.follows(t) and "plays as written" in w2, f"toggle_follow turns off: {w2}")

    dt = s.new_track("drums")
    wd = C.toggle_follow(s, dt)
    check(not C.follows(dt) and "drums" in wd.lower(), f"drums cannot follow chords: {wd}")


def hearing_and_make_track_tests(S, C):
    s = S.Song()
    C.put(s, 0.0, C.parse("C Am F G", s))
    check(C.engine_track(s, "", "") is None, "engine_track is None when chords_heard is off")
    s.chords_heard = True
    et = C.engine_track(s, "", "")
    check(et is not None and et["id"] == "chord-track" and len(et["clips"][0]["notes"]) >= 16,
          f"engine_track has voiced notes when chords_heard is on ({len(et['clips'][0]['notes']) if et else 0})")
    idx, words = C.make_track(s)
    same(idx, 0, "make_track creates track 0")
    check("Chords" in words and len(s.tracks) == 1 and s.tracks[0]["items"], f"make_track words: {words}")
    s.undo()
    same(len(s.tracks), 0, "undo make_track removes track")


def bars_and_miditools_and_json_tests(S, C, B, M, P):
    s = S.Song()
    t0 = s.new_track("electric-piano")
    t0["items"].append({"start": 0.0, "loop": P.make("Part", "electric-piano",
                        [{"pitch": 60, "beat": 0.0, "length": 16.0, "velocity": 90}], 16)})
    C.put(s, 0.0, C.parse("C Am F G", s))
    # Insert 2 bars at bar 2 (beat 4).
    B.insert(s, 4.0, 2)
    same([c["beat"] for c in s.chords], [0, 12, 16, 20], "bars.insert shifts chords at/after bar 2 by 8 beats")
    # Delete 2 bars at bar 2 (beats 4..12).
    B.delete(s, 4.0, 2)
    same([c["beat"] for c in s.chords], [0, 4, 8, 12], "bars.delete shifts chords back")
    # Copy bars 1-2 and paste at bar 5 (beat 16).
    clip, _w = B.copy_bars(s, 0.0, 2)
    same([c["root"] for c in clip["chords"]], [0, 9], "copy_bars copies C and Am")
    B.paste_bars(s, clip, 16.0)
    same(C.at(s, 16.0)["root"], 0, "pasted bar 5 has C")
    same(C.at(s, 20.0)["root"], 9, "pasted bar 6 has Am")

    # Note generator with mood="track".
    s2 = S.Song()
    t = s2.new_track("electric-piano")
    C.put(s2, 0.0, C.parse("F G", s2))
    notes, words = M.generated(s2, t, 0.0, 8.0, {"kind": "chords", "mood": "track", "bars": 2})
    check(notes and "F major" in words and "G major" in words, f"generator follows chord track: {words}")

    # Song file round-trip.
    t["follow_chords"] = True
    s2.chords_heard = True
    s2.chords_sound = "organ"
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "test.sona-song")
        s2.save(p)
        s3 = S.Song.load(p)
    same([(c["beat"], c["root"], c["quality"]) for c in s3.chords], [(0, 5, ""), (4, 7, "")], "song file round-trip chords")
    same((s3.chords_heard, s3.chords_sound), (True, "organ"), "song file round-trip chords_heard and chords_sound")
    same(bool(s3.tracks[0].get("follow_chords")), True, "song file round-trip follow_chords")

    # Damaged chord entries are skipped safely.
    bad = C.read([{"beat": -1, "root": 0, "quality": ""}, {"beat": 0, "root": 0, "quality": "bogus"},
                  {"beat": 4, "root": 7, "quality": "7"}, "not-a-dict"])
    same(len(bad), 1, "damaged chord entries skipped cleanly")


def model(studio_dir):
    sys.path.insert(0, studio_dir)
    from sonastudio import bars, chords, miditools, parts, song, words
    parse_tests(song, chords)
    word_set_tests(song, chords, words)
    editing_tests(song, chords)
    key_chords_tests(song, chords)
    guess_tests(song, chords, parts)
    follow_and_fit_tests(song, chords, parts)
    hearing_and_make_track_tests(song, chords)
    bars_and_miditools_and_json_tests(song, chords, bars, miditools, parts)


def read_pcm(path):
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    n = len(raw) // 2
    vals = struct.unpack(f"<{n}h", raw)
    if ch == 2:
        L = [vals[i] / 32768.0 for i in range(0, n, 2)]
        R = [vals[i + 1] / 32768.0 for i in range(0, n, 2)]
        return L, R, rate
    m = [v / 32768.0 for v in vals]
    return m, m, rate


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / max(1, len(xs)))


def engine(studio):
    sys.path.insert(0, os.path.join(studio, "share", "sona-studio"))
    from sonastudio import chords, parts, song as S
    from sonastudio.engine import Engine

    drums = os.path.join(studio, "share", "sona-studio", "drums")
    scratch = tempfile.mkdtemp(prefix="studio-chords-engine-")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": scratch, "TMPDIR": scratch,
           "XDG_RUNTIME_DIR": scratch, "XDG_CONFIG_HOME": os.path.join(scratch, "config"),
           "XDG_DATA_HOME": os.path.join(scratch, "data"), "SONA_STUDIO_AUDIO": "null"}
    log = open(os.path.join(scratch, "engine.log"), "w")
    eng = Engine(os.path.join(studio, "bin", "sona-studio-engine"), env=env, stderr=log)
    check(eng.ready.wait(60) and not eng.gone, "the engine starts")

    def render(s, name, start, end, extra_tracks=()):
        tracks = s.engine_tracks(drums, "") + list(extra_tracks)
        r = eng.call("song", timeout=120, bpm=s.tempo, tempos=s.engine_tempos(), master_db=s.master_db(),
                     effects=s.engine_effects(), automation=s.engine_automation(),
                     tracks=tracks, meter=s.meter.engine())
        if not r.get("ok"):
            return r, None
        path = os.path.join(scratch, name)
        return eng.call("render", timeout=300, path=path, start=start, end=end, tail=0.2), path

    # 1. Track following the chord track renders differently from as-written.
    s = S.Song()
    s.tempo = 120
    t = s.new_track("electric-piano")
    orig = [{"pitch": p, "beat": 0.0, "length": 2.0, "velocity": 100} for p in (60, 64, 67)]
    t["items"].append({"start": 0.0, "loop": parts.make("Triad", "electric-piano", orig, 4)})
    chords.put(s, 0.0, chords.parse("F#m", s))
    r1, p1 = render(s, "as-written.wav", 0, 2)
    check(bool(r1.get("ok")), f"rendered as-written: {r1.get('error', '')}")
    t["follow_chords"] = True
    r2, p2 = render(s, "following.wav", 0, 2)
    check(bool(r2.get("ok")), f"rendered following F#m: {r2.get('error', '')}")
    if p1 and p2:
        L1, _R1, _rt = read_pcm(p1)
        L2, _R2, _rt = read_pcm(p2)
        n = min(len(L1), len(L2))
        diff = rms([L1[i] - L2[i] for i in range(n)])
        check(rms(L1) > 0.001 and rms(L2) > 0.001 and diff > 0.001,
              f"following F#m sounds different from C major (rms {rms(L1):.4f}, {rms(L2):.4f}, diff {diff:.4f})")

    # 2. Hear the chords (engine_track) is audible when passed, not in export (engine_tracks alone).
    s2 = S.Song()
    s2.tempo = 120
    chords.put(s2, 0.0, chords.parse("C Am", s2))
    s2.chords_heard = True
    check(s2.engine_tracks(drums, "") == [], "export tracks do not include heard chord pad")
    r3, _p3 = render(s2, "export-no-pad.wav", 0, 2)
    check(not r3.get("ok") and "nothing to export" in r3.get("error", "").lower(),
          f"exporting empty song with chords_heard has nothing to export: {r3.get('error', '')}")
    ct = chords.engine_track(s2, drums, "")
    r4, p4 = render(s2, "live-with-pad.wav", 0, 2, extra_tracks=[ct])
    check(bool(r4.get("ok")), f"rendered live playback with heard chord pad: {r4.get('error', '')}")
    if r4.get("ok") and p4:
        L4, _R4, _rt = read_pcm(p4)
        check(rms(L4) > 0.001, f"heard chord pad is audible (rms {rms(L4):.4f})")

    # 3. Make a track from the chords IS audible in export.
    chords.make_track(s2)
    r5, p5 = render(s2, "made-track.wav", 0, 2)
    check(bool(r5.get("ok")), f"rendered song after make_track: {r5.get('error', '')}")
    if r5.get("ok") and p5:
        L5, _R5, _rt = read_pcm(p5)
        check(rms(L5) > 0.001, f"made chord track is audible in export (rms {rms(L5):.4f})")

    eng.close(timeout=5)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--engine"] and len(args) == 2:
        engine(args[1])
    elif len(args) == 1:
        model(os.path.join(args[0], "sona-studio"))
    else:
        print(__doc__)
        return 2
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

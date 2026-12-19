#!/usr/bin/env python3
"""checks/sound-editor-test.py: Sona Sound Editor (sona-studio/sona-sound-editor,
sonastudio/sounddoc.py, sonastudio/soundeditor.py).

    python3 checks/sound-editor-test.py SONA
        no ffmpeg, no engine, no window (part of the programs check): its
        list of commands and keys (each key on one command, every key one
        the menus can show, the access keys on one thing each), the key
        list in the program's own words has every command's key and no
        other, every command does something in the window and nothing is
        greyed out, the guide's list of commands, times in words and typed,
        the silences between stretches of sound, recording (no microphone),
        its settings
    python3 checks/sound-editor-test.py --engine SONA STUDIO
        with ffmpeg and the real engine, no sound card (part of the
        "studio" check): a sound file opened at its own rate and channels;
        delete closes the gap sample for sample, undo and redo put it back
        exactly; cut, copy, paste (into another file too, at another rate),
        mix paste, keep only the selection, insert silence; each effect
        heard doing what it says (volume, normalize, fades, reverse, mono,
        pitch, tempo, speed); background noise reduced in a sound with known
        noise, the tone kept; strip silence; saving back as WAV, FLAC, MP3,
        Ogg and Opus; the engine plays the sound as it is, at its own level
        and place, and finds its sounds and silences
"""

import ast
import math
import os
import random
import struct
import sys
import tempfile
import wave
from array import array

failures = 0
passes = 0


def check(ok, what):
    global failures, passes
    if ok:
        passes += 1
    else:
        failures += 1
    print(("ok   " if ok else "FAIL ") + what, flush=True)


def finish():
    print(f"{passes} passed, {failures} failed" if failures else f"all {passes} passed")
    return 1 if failures else 0


# ----- no ffmpeg, no engine -----

def plain_tests(sona):
    studio = os.path.join(sona, "sona-studio")
    sys.path.insert(0, studio)
    sys.dont_write_bytecode = True
    os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="sound-editor-config-")
    from sonastudio import soundeditor as se, sounddoc as sd

    C = se.COMMANDS
    ids = [c.id for c in C]
    check(len(ids) == len(set(ids)), f"every command has an id of its own ({len(ids)} commands)")
    menus = [m for m, _ in se.MENUS]
    check(all(c.menu in menus for c in C) and all(se.in_menu(m) for m in menus),
          f"every command is in a menu, and no menu is empty: {menus}")
    check(all(c.label and c.label[0].isupper() for c in C), "every line begins with a capital")
    check(all(c.kind in ("do", "check") for c in C), "every command is a do or a check")
    seen, twice = {}, []
    for c in C:
        for k in c.keys:
            if se.key_of(k) in seen:
                twice.append(f"{k}: {seen[se.key_of(k)]} and {c.id}")
            seen[se.key_of(k)] = c.id
    check(not twice, f"no key is on two commands: {twice}")
    bad = [k for c in C for k in c.keys if se.accelerator(k) is None]
    check(not bad, f"every key is one the menus can show: not {bad}")
    wrong = [(k, c.id) for c in C for k in c.keys if se.command_for(se.key_of(k)[3], *se.key_of(k)[:3]) != c.id]
    check(not wrong, f"every key finds its command: not {wrong}")
    check(se.command_for("less", False, True, False) == "play-before"
          and se.command_for("KP_Page_Down", False, False, False) == "on-long"
          and se.command_for("S", False, False, False) == "say-selection"
          and se.command_for("Right", True, True, False) is None,
          "keys by their other names (Shift+Comma as GTK names it, the number pad), and no key that isn't one")
    letters = [mn[mn.index("_") + 1].lower() for _m, mn in se.MENUS]
    parts = [label[label.index("_") + 1].lower() for _p, label, _k in se.PARTS]
    check(len(set(letters + parts)) == len(letters + parts), f"no access key is on two things: {letters + parts}")
    alt_keys = {se.key_of(k)[3] for c in C for k in c.keys if se.key_of(k)[2]}
    check(not (alt_keys & set(letters + parts)), "no command's Alt key is an access key")
    check(all(f"Alt+{p.upper()}" == k for (p, (_i, _l, k)) in zip(parts, se.PARTS)), "the parts' keys are their letters")

    # The key list (the program's own words) and the commands.
    source = open(os.path.join(studio, "sona-sound-editor"), encoding="utf-8").read()
    tree = ast.parse(source)
    doc = ast.get_docstring(tree)
    keys_part = doc.split("Keys:\n", 1)[1]
    absent = sorted({k for c in C for k in c.keys if k not in keys_part})
    check(not absent, f"every command's key is in the key list (Shift+F1, --help): not there: {absent}")
    import re
    column = []
    for line in keys_part.splitlines():
        m = re.match(r"^    (\S.*?)(?:\s{2,}|$)", line)
        if m and re.match(r"^(Control|Shift|Alt|F\d|Left|Right|Page|Comma|Home|Space|Delete|Escape|Slash|S$|\[)",
                          m.group(1)):
            column += [p.strip() for p in re.split(r",\s*|\s+and\s+|\s+or\s+", m.group(1)) if p.strip()]
    known = {k for c in C for k in c.keys} | {"Alt+" + x.upper() for x in letters + parts} | {"F10"}
    check(len(column) > 40 and not sorted(set(column) - known),
          f"every key the key list names is a command's ({len(column)} read): not {sorted(set(column) - known)}")
    methods = {n.name[4:].replace("_", "-") for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
               and n.name.startswith("cmd_")}
    doing = {c.id for c in C if c.kind == "do"}
    check(not sorted(doing - methods), f"every command does something: not {sorted(doing - methods)}")
    check(not sorted(methods - set(ids)), f"nothing does something that is not a command: {sorted(methods - set(ids))}")
    check({c.id for c in C if c.kind == "check"} <= set(se.DEFAULTS), "every check line is a setting kept")
    check("set_sensitive" not in source, "nothing in the window is greyed out (screen readers pass over it)")
    check("own_letter_keys" in source, "the sound's list leaves its letters to the program (Linda searches a list box)")

    guide = open(os.path.join(studio, "sound-editor-guide.html"), encoding="utf-8").read()
    if se.GUIDE_START in guide and se.GUIDE_END in guide:
        block = guide.split(se.GUIDE_START, 1)[1].split(se.GUIDE_END, 1)[0].strip()
        check(block == se.guide_html().strip(), "the guide's list of commands is the one made from the list now "
              "(python3 sona-studio/tools/commands-in-guide.py writes it)")
    else:
        check(False, "the guide has its list of commands, between its two markers")
    desktop = open(os.path.join(studio, "sona-sound-editor.desktop"), encoding="utf-8").read()
    check("Name=Sona Sound Editor" in desktop and "Exec=sona-sound-editor %f" in desktop,
          "a menu entry of its own, opening a file it is given")
    package = open(os.path.join(studio, "package.nix"), encoding="utf-8").read()
    check("bin/sona-sound-editor" in package and "sona-sound-editor.desktop" in package
          and "sound-editor-guide.html" in package, "Sona Studio's package installs it, its menu entry and guide")

    # Times.
    tw = sd.time_words
    check(tw(0) == "0 seconds" and tw(0.25) == "250 milliseconds" and tw(1) == "1 second"
          and tw(3.25) == "3.25 seconds" and tw(63.25) == "1 minute 3.25 seconds"
          and tw(120) == "2 minutes" and tw(3725.5) == "1 hour 2 minutes 5.5 seconds" and tw(0.0004) == "0 seconds",
          f"times in words: {tw(0.25)!r}, {tw(63.25)!r}, {tw(3725.5)!r}")
    check(sd.clock(63.25) == "1:03.250" and sd.clock(0) == "0:00.000", f"times on the line: {sd.clock(63.25)}")
    pt = sd.parse_time
    check(pt("83.5") == 83.5 and pt("1:23.5") == 83.5 and pt("1:02:03") == 3723 and pt("90s") == 90
          and pt("2m") == 120 and pt("250ms") == 0.25 and pt("1,5") == 1.5 and pt("abc") is None and pt("") is None
          and pt("-3") is None, "times typed: 83.5, 1:23.5, 1:02:03, 90s, 2m, 250ms, 1,5; not abc or -3")
    sounds = [(0.5, 1.0), (2.0, 2.5)]
    gaps = sd.silences(sounds, 3.0)
    check(gaps == [(0.0, 0.5), (1.0, 2.0), (2.5, 3.0)], f"the silences between sounds: {gaps}")
    check(sd.next_of(sounds, 0, 1) == (0.5, 1.0) and sd.next_of(sounds, 0.5, 1) == (2.0, 2.5)
          and sd.next_of(sounds, 2.0, 1) is None and sd.next_of(sounds, 2.2, -1) == (2.0, 2.5)
          and sd.next_of(sounds, 2.0, -1) == (0.5, 1.0) and sd.next_of(sounds, 0.4, -1) is None,
          "the next and previous sound, from the cursor")
    check(sd.next_of(gaps, 0.6, 1) == (1.0, 2.0) and sd.next_of(gaps, 1.0, -1) == (0.0, 0.5),
          "the next and previous silence")

    # Settings.
    path = os.path.join(tempfile.mkdtemp(prefix="sound-editor-settings-"), "s", "settings.json")
    check(se.load_settings(path) == se.DEFAULTS, "nothing kept yet: as it comes (moves and edits heard)")
    s = se.load_settings(path)
    s["hear-moves"] = False
    se.save_settings(s, path)
    check(se.load_settings(path)["hear-moves"] is False and se.load_settings(path)["hear-edits"] is True,
          "a setting is kept for next time")
    with open(path, "w") as f:
        f.write("not json")
    check(se.load_settings(path) == se.DEFAULTS, "a damaged settings file: as it comes, no harm")
    # Recording: what parecord wrote goes in at the cursor (no microphone
    # here: a raw file written as parecord writes one).
    rd = sd.SoundDoc(tempfile.mkdtemp(prefix="sound-editor-rec-"))
    rd.new(48000, 1)
    raw = rd.record_file()
    cmd = rd.record_command(raw)
    check(cmd[0] == "parecord" and "--raw" in cmd and "--format=float32le" in cmd and "--rate=48000" in cmd
          and "--channels=1" in cmd and cmd[-1] == raw, f"recording: parecord, raw floats in the sound's own rate "
          f"and channels: {cmd}")
    with open(raw, "wb") as f:
        f.write(array("f", [0.25] * 24000).tobytes() + b"\x00\x00")     # (and half a frame, cut off)
    words = rd.insert_recording(raw)
    check(rd.frames == 24000 and rd.selection() == (0, 24000) and set(floats(rd.read(0, 10))) == {0.25}
          and "Recorded 500 milliseconds at 0 seconds" in words and not os.path.exists(raw),
          f"  what was recorded is in at the cursor, selected, whole frames only ({words})")
    words = rd.undo()
    check(rd.frames == 0 and "Undid: record 500 milliseconds" in words, f"  undo takes the recording away: {words}")
    empty = rd.record_file()
    open(empty, "wb").close()
    try:
        rd.insert_recording(empty)
        check(False, "an empty recording is refused")
    except sd.EditError as e:
        check("Nothing was recorded" in str(e) and rd.frames == 0, f"  an empty recording: said why: {e}")
    rd.close()

    song = se.engine_song("/x.wav", 2.5)
    check(song["bpm"] == 60 and song["master_db"] == 0.0 and song["tracks"][0]["clips"][0]["length"] == 2.5
          and song["tracks"][0]["gain_db"] == 0.0, "the engine is given the sound alone, at its own level, a beat a second")
    return finish()


# ----- sound files -----

def write_wav(path, sides, rate, width=3):
    with wave.open(path, "wb") as w:
        w.setnchannels(len(sides))
        w.setsampwidth(width)
        w.setframerate(rate)
        full = (1 << (8 * width - 1)) - 1
        frames = bytearray()
        for i in range(len(sides[0])):
            for side in sides:
                v = int(round(max(-1.0, min(1.0, side[i])) * full))
                frames += struct.pack("<i", v)[:width]
        w.writeframes(bytes(frames))


def floats(data):
    a = array("f")
    a.frombytes(data)
    return a


def side(data, channels, c):
    return floats(data)[c::channels]


def rms_db(xs):
    if not xs:
        return -200.0
    r = math.sqrt(sum(x * x for x in xs) / len(xs))
    return 20 * math.log10(r) if r > 0 else -200.0


def hz(xs, rate):
    crossings = sum(1 for x, y in zip(xs, xs[1:]) if (x < 0) != (y < 0))
    return crossings / 2 / (len(xs) / rate)


def tone(n, rate, f, level, at=0):
    return [level * math.sin(2 * math.pi * f * (i + at) / rate) for i in range(n)]


def engine_tests(sona, studio):
    sys.path.insert(0, os.path.join(studio, "share", "sona-studio"))
    sys.dont_write_bytecode = True
    from sonastudio import sounddoc as sd, soundeditor as se
    from sonastudio.engine import Engine
    scratch = tempfile.mkdtemp(prefix="sound-editor-")
    R = 48000

    # A stereo test sound: 0.5 s silence, a 440 Hz tone to 1.0 s, silence
    # to 2.0 s, a 660 Hz tone to 2.5 s, silence to 3.0 s; the right side
    # half as loud.
    left = [0.0] * (3 * R)
    for i in range(R // 2, R):
        left[i] = 0.5 * math.sin(2 * math.pi * 440 * i / R)
    for i in range(2 * R, 2 * R + R // 2):
        left[i] = 0.5 * math.sin(2 * math.pi * 660 * i / R)
    src = os.path.join(scratch, "test sound.wav")
    write_wav(src, [left, [x * 0.5 for x in left]], R)

    work = os.path.join(scratch, "work")
    d = sd.SoundDoc(work)
    words = d.open(src)
    check(d.rate == R and d.channels == 2 and d.frames == 3 * R and "3 seconds, stereo, 48 kilohertz" in words,
          f"a 24-bit stereo WAV opens at its own rate and channels: {words}")
    whole = d.read(0, d.frames)
    L = side(whole, 2, 0)
    check(max(abs(L[i] - left[i]) for i in range(0, 3 * R, 7)) < 1e-6, "  every sample as it is in the file")

    # Delete closes the gap, sample for sample.
    d.cursor = R // 2
    d.mark_start()
    d.cursor = R
    words = d.mark_end()
    check(d.selection() == (R // 2, R) and "Selected 500 milliseconds" in words, f"[ and ] mark a selection: {words}")
    words = d.delete()
    now = d.read(0, d.frames)
    check(d.frames == 3 * R - R // 2 and now == whole[:R // 2 * 8] + whole[R * 8:],
          f"delete: half a second shorter, and what came after moved up, sample for sample ({words})")
    check(d.cursor == R // 2 and d.selection() is None, "  the cursor where it was, nothing selected")
    words = d.undo()
    check(d.read(0, d.frames) == whole and d.selection() == (R // 2, R) and "Undid: delete 500 milliseconds" in words,
          f"undo puts it back exactly, with the selection: {words}")
    d.redo()
    check(d.read(0, d.frames) == now, "redo deletes it again")
    d.undo()

    # Cut and paste: the 660 Hz tone moved to the start.
    d.start, d.end = 2 * R, 2 * R + R // 2
    clip, words = d.cut()
    check(d.frames == 3 * R - R // 2 and clip.frames == R // 2 and "Control+V pastes it" in words, f"cut: {words}")
    d.cursor = 0
    words = d.paste(clip)
    check(d.frames == 3 * R and d.read(0, R // 2) == whole[2 * R * 8:(2 * R + R // 2) * 8]
          and d.read(R // 2, 3 * R) == whole[:2 * R * 8] + whole[(2 * R + R // 2) * 8:]
          and d.selection() == (0, R // 2), f"paste at the cursor: in, what was after moved on, and selected ({words})")
    d.undo()
    d.undo()
    check(d.read(0, d.frames) == whole, "two undos: as it was")
    try:
        d.clear_selection()
        d.delete()
        check(False, "delete with nothing selected is refused")
    except sd.EditError as e:
        check("Nothing is selected to delete" in str(e), f"delete with nothing selected: said why: {e}")

    # Keep only the selection; insert silence; mix paste.
    d.start, d.end = R // 2, R
    d.trim()
    check(d.frames == R // 2 and d.read(0, d.frames) == whole[R // 2 * 8:R * 8] and d.selection() == (0, R // 2),
          "keep only the selection: the 440 Hz tone alone, all of it selected")
    d.undo()
    d.cursor = R
    d.clear_selection()
    d.insert_silence(0.25)
    check(d.frames == 3 * R + R // 4 and set(d.read(R, R + R // 4)) == {0} and d.read(R + R // 4, d.frames) == whole[R * 8:],
          "insert silence: a quarter of a second of nothing at the cursor")
    d.undo()
    d.start, d.end = R // 2, R
    c440 = d.copy()
    d.clear_selection()
    d.cursor = 2 * R
    d.mix_paste(c440)
    mixed = side(d.read(2 * R, 2 * R + R // 2), 2, 0)
    want = [left[2 * R + i] + left[R // 2 + i] for i in range(R // 2)]
    check(d.frames == 3 * R and max(abs(a - b) for a, b in zip(mixed, want)) < 1e-5,
          "mix paste: the 440 Hz tone mixed into the 660 Hz one, the length kept")
    d.undo()

    # Into another file at another rate: a mono 22,050 Hz file takes it in its own rate.
    mono = os.path.join(scratch, "mono.wav")
    write_wav(mono, [[0.0] * 22050], 22050, width=2)
    d2 = sd.SoundDoc(os.path.join(scratch, "work2"))
    d2.open(mono)
    d2.cursor = 0
    d2.paste(c440)
    got = side(d2.read(0, d2.frames), 1, 0)
    check(d2.channels == 1 and d2.frames == 22050 + 11025 and abs(hz(got[500:10500], 22050) - 440) < 5,
          f"pasted into a mono file at 22,050 Hz: half a second there too, still 440 Hz ({d2.frames} frames)")
    d2.close()
    check(not os.path.exists(os.path.join(scratch, "work2")), "  closing takes its working files away")

    # Effects on the 440 Hz tone (the selection).
    def on_tone(fn, *args):
        d.start, d.end = R // 2, R
        words = fn(*args)
        out = d.read(d.start, d.end) if d.selection() else d.read(0, d.frames)
        return words, side(out, 2, 0), side(out, 2, 1)

    base = side(whole[R // 2 * 8:R * 8], 2, 0)
    words, a, _b = on_tone(d.volume, 6.0)
    ratio = max(map(abs, a)) / max(map(abs, base))
    check(abs(ratio - 10 ** 0.3) < 0.01 and d.frames == 3 * R and "6 decibels louder" in words,
          f"volume 6 decibels louder: {ratio:.3f} times ({words})")
    check(d.read(0, R // 2) == whole[:R // 2 * 8] and d.read(R, d.frames) == whole[R * 8:],
          "  only the selection changed")
    d.undo()
    words, a, _b = on_tone(d.normalize)
    peak = 20 * math.log10(max(map(abs, a)))
    check(abs(peak + 1.0) < 0.1 and "a decibel under full level" in words, f"normalize: its loudest at {peak:.2f} dB")
    d.undo()
    _w, a, _b = on_tone(d.fade, "in")
    q = len(a) // 4
    check(abs(a[0]) < 0.01 and rms_db(a[q:q + 2000]) < rms_db(base[q:q + 2000]) - 9
          and abs(rms_db(a[-2000:]) - rms_db(base[-2000:])) < 0.5,
          "fade in: silent at its start, quieter a quarter in, as it was at its end")
    d.undo()
    _w, a, _b = on_tone(d.fade, "out")
    check(abs(a[-1]) < 0.01 and abs(rms_db(a[:2000]) - rms_db(base[:2000])) < 0.5, "fade out: as it was, then silent")
    d.undo()
    _w, a, _b = on_tone(d.reverse)
    check(max(abs(x - y) for x, y in zip(a, reversed(base))) < 1e-6, "reverse: backwards, sample for sample")
    d.undo()
    _w, a, b = on_tone(d.mono)
    check(max(abs(x - y) for x, y in zip(a, b)) < 1e-6 and abs(max(map(abs, a)) - 0.375) < 0.01,
          "mono: both sides the same, each the mean of the two")
    d.undo()
    words, a, _b = on_tone(d.pitch, 12)
    check(len(a) == R // 2 and abs(hz(a[2000:-2000], R) - 880) < 15, f"pitch an octave higher: {hz(a[2000:-2000], R):.0f} Hz, "
          f"the same length ({words})")
    d.undo()
    words, a, _b = on_tone(d.tempo, 200)
    check(abs(len(a) - R // 4) < 200 and abs(hz(a[1000:-1000], R) - 440) < 15 and d.frames < 3 * R,
          f"tempo 200 percent: half as long ({len(a)} frames), still 440 Hz ({words})")
    d.undo()
    words, a, _b = on_tone(d.speed, 200)
    check(abs(len(a) - R // 4) < 50 and abs(hz(a[1000:-1000], R) - 880) < 15,
          f"speed 200 percent: half as long, an octave higher ({hz(a[1000:-1000], R):.0f} Hz)")
    d.undo()
    check(d.read(0, d.frames) == whole and d.frames == 3 * R, "  every effect undone: as it was, sample for sample")

    # Strip silence (as the engine's scan would find it).
    d.clear_selection()
    d.strip_silence([(0.5, 1.0), (2.0, 2.5)], 0.010, 0.060)
    # Each sound, 10 ms before it and 60 ms after: 0.57 seconds each.
    first = side(d.read(0, d.frame_at(0.01)), 2, 0)
    check(abs(d.seconds() - 1.14) < 0.002 and max(map(abs, first)) < 1e-6
          and abs(hz(side(d.read(d.frame_at(0.62), d.frame_at(1.0)), 2, 0), R) - 660) < 10,
          f"strip silence: the two sounds and a moment round each, {d.seconds():.3f} seconds")
    d.undo()

    # Background noise, known: 1 s of noise alone, then a tone in the noise.
    random.seed(7)
    noisy = [random.gauss(0, 0.02) for _ in range(4 * R)]
    for i in range(int(1.5 * R), 3 * R):
        noisy[i] += 0.3 * math.sin(2 * math.pi * 440 * i / R)
    npath = os.path.join(scratch, "noisy.wav")
    write_wav(npath, [noisy], R)
    dn = sd.SoundDoc(os.path.join(scratch, "work3"))
    dn.open(npath)

    def levels():
        x = side(dn.read(0, dn.frames), 1, 0)
        return rms_db(x[int(0.2 * R):int(1.3 * R)]), rms_db(x[int(1.7 * R):int(2.8 * R)])
    noise0, tone0 = levels()
    dn.start, dn.end = int(0.1 * R), int(1.0 * R)
    words = dn.learn_noise()
    check("Learned the background noise" in words, f"the noise learned from a selection of noise alone: {words}")
    dn.clear_selection()
    words = dn.reduce_noise("strong")
    noise1, tone1 = levels()
    check(noise1 < noise0 - 12 and abs(tone1 - tone0) < 1.0 and dn.frames == 4 * R,
          f"strong: the noise {noise0:.1f} to {noise1:.1f} dB, the tone kept ({tone0:.1f} to {tone1:.1f} dB): {words}")
    dn.undo()
    dn.noise = None
    words = dn.reduce_noise("light")
    noise2, tone2 = levels()
    check(noise0 - 8 < noise2 < noise0 - 2 and abs(tone2 - tone0) < 1.0 and "quietest stretch" in words,
          f"light, learned from the quietest stretch by itself: the noise {noise0:.1f} to {noise2:.1f} dB ({words})")
    dn.undo()
    dn.close()

    # Saving back.
    for ext, codec in ((".wav", "pcm_s24le"), (".flac", "flac"), (".mp3", "mp3"), (".ogg", "vorbis"), (".opus", "opus")):
        out = os.path.join(scratch, "saved" + ext)
        words = d.save_to(out)
        info = sd.probe(out)
        check(info["codec"] == codec and abs(info["seconds"] - 3.0) < 0.1 and info["channels"] == 2,
              f"saved as {ext}: {info['codec']}, {info['seconds']:.2f} seconds ({words})")
    d.path = src
    d.info = sd.probe(src)
    d.start, d.end = 0, R // 2
    d.delete()
    d.save_to(src)
    again = sd.SoundDoc(os.path.join(scratch, "work4"))
    again.open(src)
    back = side(again.read(0, again.frames), 2, 0)
    check(again.frames == 2 * R + R // 2 and sd.probe(src)["codec"] == "pcm_s24le"
          and max(abs(x - y) for x, y in zip(back, left[R // 2:])) < 1e-6,
          "Save over the file it came from: the same kind (24-bit WAV), the change in it, every sample")
    again.close()
    check(not d.changed, "  nothing left unsaved")
    left_over = [n for n in os.listdir(scratch) if n.startswith(".") and ".part" in n]
    check(not left_over, f"  no half-written file left beside it: {left_over}")

    # The engine: what is played is the sound as it is; its sounds and silences.
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": scratch, "TMPDIR": scratch,
           "XDG_RUNTIME_DIR": scratch, "XDG_CONFIG_HOME": scratch + "/config", "XDG_DATA_HOME": scratch + "/data",
           "XDG_CACHE_HOME": scratch + "/cache", "SONA_STUDIO_AUDIO": "null"}
    log = open(os.path.join(scratch, "engine.log"), "a")
    e = Engine(os.path.join(studio, "bin", "sona-studio-engine"), env=env, stderr=log)
    check(e.ready.wait(60) and not e.gone, "the engine starts")
    d.undo()        # (the test sound again)
    r = e.call("song", timeout=120, **se.engine_song(d.work, d.seconds()))
    out = os.path.join(scratch, "played.wav")
    rr = e.call("render", timeout=300, path=out, start=0, end=d.seconds(), tail=0, bits=32, rate=R, format="wav")
    played = sd.SoundDoc(os.path.join(scratch, "work5"))
    played.open(out)
    pl = side(played.read(0, played.frames), 2, 0)
    pr = side(played.read(0, played.frames), 2, 1)
    worst = max(abs(pl[i] - left[i]) for i in range(0, min(len(pl), 3 * R), 3))
    worst_r = max(abs(pr[i] - left[i] * 0.5) for i in range(0, min(len(pr), 3 * R), 3))
    check(r.get("ok") and rr.get("ok") and abs(played.frames - 3 * R) < 10 and worst < 0.002 and worst_r < 0.002,
          f"played by the engine, the sound is as it is: at its own level and place ({worst:.5f}, {worst_r:.5f} apart)")
    played.close()
    sc = e.call("file_scan", file=d.work, threshold_db=-45, min_silence=0.2)
    sounds = [tuple(x) for x in sc.get("sounds") or []]
    check(sc.get("ok") and len(sounds) == 2 and abs(sounds[0][0] - 0.5) < 0.01 and abs(sounds[1][0] - 2.0) < 0.01,
          f"the engine finds the two sounds of the working file: {sounds}")
    gaps = sd.silences(sounds, d.seconds())
    nxt = sd.next_of(sounds, 0.0, 1)
    sil = sd.next_of(gaps, 0.6, 1)
    check(nxt and abs(nxt[0] - 0.5) < 0.01 and sil and abs(sil[0] - 1.0) < 0.01 and abs(sil[1] - 2.0) < 0.01,
          f"  from the start the next sound is at 0.5 s; from 0.6 s the next silence is at 1 s, a second long ({sil})")
    d.start, d.end = d.frame_at(sil[0]), d.frame_at(sil[1])
    d.delete()
    sc = e.call("file_scan", file=d.work, threshold_db=-45, min_silence=0.2)
    sounds = [tuple(x) for x in sc.get("sounds") or []]
    check(len(sounds) == 1 and abs(sounds[0][1] - 1.5) < 0.02,
          f"  that silence deleted: the two tones are one sound now, to 1.5 s ({sounds})")
    e.close()
    d.close()
    check(not os.path.exists(work), "closing takes the working files away")
    return finish()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--engine":
        return engine_tests(sys.argv[2], sys.argv[3])
    return plain_tests(sys.argv[1])


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Checks for Sona Studio's song packages (songpackage.py), DAWproject
export/import (dawproject.py), and sound from videos (video.py).

Model checks (part of checks.x86_64-linux.programs):
    python3 checks/studio-sharing-test.py REPO

Engine checks (part of checks.x86_64-linux.studio):
    python3 checks/studio-sharing-test.py --engine REPO STUDIO
"""

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zipfile

PASS = FAIL = 0


def check(ok, label, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"ok   {label}")
    else:
        FAIL += 1
        print(f"FAIL {label}" + (f": {detail}" if detail else ""))


def make_wav(path, seconds=1.0, rate=48000, freq=440.0, amp=0.25):
    n = int(round(seconds * rate))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            v = int(round(amp * 32767 * math.sin(2.0 * math.pi * freq * i / rate)))
            frames += struct.pack("<h", v)
        w.writeframes(bytes(frames))
    return path


def wav_rms_db(path):
    with wave.open(path, "rb") as w:
        sw = w.getsampwidth()
        n = w.getnframes() * w.getnchannels()
        raw = w.readframes(w.getnframes())
    if n == 0 or sw != 2:
        return -120.0
    samples = struct.unpack(f"<{n}h", raw)
    rms = math.sqrt(sum((s / 32768.0) ** 2 for s in samples) / n)
    return 20.0 * math.log10(rms) if rms > 1e-9 else -120.0


def model_tests(repo):
    sys.path.insert(0, os.path.join(repo, "sona-studio"))
    from sonastudio import audioedit, clips, dawproject, mixing, parts, recordings, songpackage, video
    from sonastudio.song import Song

    with tempfile.TemporaryDirectory(prefix="studio-sharing-") as tmp:
        # ----- 1. Song packages -----
        rec_dir = os.path.join(tmp, "Recordings")
        lib_dir = os.path.join(tmp, "Library")
        mine_dir = os.path.join(tmp, "MyLoops")
        studio_a = os.path.join(tmp, "StudioA")
        studio_b = os.path.join(tmp, "StudioB")
        rec_b = os.path.join(tmp, "RecordingsB")

        rec_wav = make_wav(os.path.join(rec_dir, "Demo", "vocal.wav"), 1.0, freq=330.0)
        take_wav = make_wav(os.path.join(rec_dir, "Demo", "vocal-take2.wav"), 1.0, freq=350.0)
        frozen_wav = make_wav(os.path.join(rec_dir, "Demo", "frozen.wav"), 1.0, freq=220.0)
        lib_wav = make_wav(os.path.join(lib_dir, "drums", "beat.wav"), 1.0, freq=180.0)
        mine_wav = make_wav(os.path.join(mine_dir, "riff.wav"), 1.0, freq=520.0)
        preset_file = os.path.join(tmp, "my-patch.fxp")
        with open(preset_file, "wb") as f:
            f.write(b"FXP-DATA-12345")

        s = Song("Demo")
        s.tempo = 120
        t_rec = s.new_track(recordings.SOUND)
        t_rec["name"] = "Vocals"
        lp_rec = audioedit.file_loop("Vocal", "Demo/vocal.wav", 1.0, s.tempos, 0.0)
        lp_rec["takes"] = [{"name": "Take 2", "file": "Demo/vocal-take2.wav", "seconds": 1.0}]
        t_rec["items"].append({"start": 0.0, "loop": lp_rec})

        t_lib = s.new_track("audio-drums")
        t_lib["name"] = "Loop drums"
        lp_lib = {"kind": "audio", "source": "library", "id": "lib:1", "name": "Club beat",
                  "file": "drums/beat.wav", "sound": "audio-drums", "beats": 4.0, "seconds": 1.0, "stretch": False}
        lp_mine = {"kind": "audio", "source": "mine", "id": "mine:1", "name": "My riff",
                   "file": "riff.wav", "sound": "audio-drums", "beats": 4.0, "seconds": 1.0, "stretch": False}
        t_lib["items"].append({"start": 0.0, "loop": lp_lib})
        t_lib["items"].append({"start": 4.0, "loop": lp_mine})

        t_synth = s.new_track("electric-piano")
        t_synth["name"] = "Lead"
        t_synth["instrument"] = {"kind": "surge", "name": "My lead", "patch": preset_file[:-4]}
        t_synth["frozen"] = {"file": "Demo/frozen.wav", "start": 0.0, "seconds": 1.0}
        t_synth["effects"] = [
            {"uid": "e1", "kind": "plugin", "plugin": "VST3 Windows:PaidComp:123", "name": "PaidComp"},
            {"uid": "e2", "kind": "plugin", "plugin": "LV2:http://lsp-plug.in/plugins/lv2/para_equalizer_x16_stereo", "name": "LSP EQ"},
            {"uid": "e3", "kind": "plugin", "plugin": "VST3:MyOwnPaidSynth:999", "name": "MyOwnPaidSynth"},
        ]
        t_synth["items"].append({"start": 0.0, "loop": parts.make("Melody", "electric-piano", [
            {"pitch": 60, "beat": 0.0, "length": 1.0, "velocity": 100},
            {"pitch": 64, "beat": 1.0, "length": 1.0, "velocity": 90},
        ], 4.0)})

        def base_resolve(lp):
            if lp.get("source") == "library":
                p = os.path.join(lib_dir, lp["file"])
                return p if os.path.isfile(p) else None
            if lp.get("source") == "mine":
                p = os.path.join(mine_dir, lp["file"])
                return p if os.path.isfile(p) else None
            return None

        resolve_a = recordings.resolver(base_resolve, rec_dir)
        data = s.to_json()
        col = songpackage.collect(data, resolve_a, rec_dir)
        check(len(col["files"]) == 6, "songpackage collects recording, take, frozen, library, mine, preset",
              str([f["arc"] for f in col["files"]]))
        check(not col["missing"], "songpackage has no missing files", str(col["missing"]))

        n_list = songpackage.needs(data)
        kinds = {n["kind"] for n in n_list}
        check({"windows", "pack", "own"}.issubset(kinds), "songpackage classifies windows, pack and own plugins",
              str(kinds))

        pkg_path = os.path.join(studio_a, "Demo" + songpackage.EXTENSION)
        os.makedirs(studio_a, exist_ok=True)
        size = songpackage.write(pkg_path, data, col)
        check(os.path.isfile(pkg_path) and size > 1000, "songpackage writes archive", str(size))

        manifest, read_song = songpackage.read(pkg_path)
        check(manifest["format"] == songpackage.FORMAT and len(manifest["files"]) == 6,
              "songpackage read validates manifest and files")
        sw = songpackage.send_words("Demo.sona-song-package", size, col, data)
        check("Packed the song" in sw and "Cannot travel" in sw and "Free for the other person" in sw,
              "songpackage send_words names contents, non-traveling and free packs", sw)

        # Unpack onto a fresh computer with NO library and NO My loops
        song_path_b, man_b = songpackage.unpack(pkg_path, studio_b, rec_b)
        check(os.path.isfile(song_path_b), "songpackage unpack writes song file")
        loaded = Song.load(song_path_b)
        check(len(loaded.tracks) == 3, "unpacked song loads all tracks")

        resolve_b = recordings.resolver(lambda _lp: None, rec_b)
        check(not loaded.missing(resolve_b), "unpacked song resolves recordings AND packed library/mine loops",
              str(loaded.missing(resolve_b)))
        # Verify the unpacked preset file exists and was re-pointed
        unpacked_patch = loaded.tracks[2]["instrument"]["patch"] + ".fxp"
        check(os.path.isfile(unpacked_patch) and unpacked_patch.startswith(rec_b),
              "unpacked own preset is re-pointed inside Recordings", unpacked_patch)
        # Re-unpack same package: gets free name "Demo 2"
        song_path_b2, _ = songpackage.unpack(pkg_path, studio_b, rec_b)
        check(os.path.basename(song_path_b2) == "Demo 2.sona-song", "second unpack gets free name Demo 2",
              os.path.basename(song_path_b2))
        # Re-packing an unpacked song passes along packed library/mine loops
        col_b = songpackage.collect(loaded.to_json(), resolve_b, rec_b)
        check(len(col_b["files"]) == 6 and not col_b["missing"],
              "re-packing unpacked song keeps all 6 files including packed loops", str(col_b["missing"]))

        # Security checks on songpackage
        bad_trav = os.path.join(tmp, "trav.sona-song-package")
        with zipfile.ZipFile(bad_trav, "w") as z:
            z.writestr("../evil.txt", "boom")
        try:
            songpackage.read(bad_trav)
            check(False, "songpackage rejects path traversal")
        except songpackage.PackageError as e:
            check("outside" in str(e), "songpackage rejects path traversal with plain words", str(e))

        bad_sym = os.path.join(tmp, "sym.sona-song-package")
        with zipfile.ZipFile(bad_sym, "w") as z:
            zi = zipfile.ZipInfo("files/recordings/link")
            zi.external_attr = (0o120777 << 16)
            z.writestr(zi, "/etc/passwd")
        try:
            songpackage.read(bad_sym)
            check(False, "songpackage rejects symlinks")
        except songpackage.PackageError as e:
            check("link" in str(e), "songpackage rejects symlinks with plain words", str(e))

        # Tampered checksum
        bad_sha = os.path.join(tmp, "sha.sona-song-package")
        with zipfile.ZipFile(pkg_path, "r") as zin, zipfile.ZipFile(bad_sha, "w") as zout:
            for item in zin.infolist():
                raw = zin.read(item.filename)
                if item.filename.endswith("vocal.wav"):
                    raw = b"X" + raw[1:]
                zout.writestr(item, raw)
        before_entries = set(os.listdir(rec_b))
        try:
            songpackage.unpack(bad_sha, studio_b, rec_b)
            check(False, "songpackage rejects tampered checksum")
        except songpackage.PackageError as e:
            check("not as it was packed" in str(e), "songpackage rejects tampered checksum", str(e))
        check(set(os.listdir(rec_b)) == before_entries, "failed unpack leaves no temp folder behind")

        # ----- 2. DAWproject -----
        dp_song = Song("Exchange")
        dp_song.tempo = 120
        dp_song.tempos.set([{"beat": 8, "bpm": 140}, {"beat": 16, "bpm": 100, "ramp": 4}], first=120)
        dp_song.meter.set([(1, (4, 4)), (3, (3, 4))])
        dp_song.markers = [{"beat": 0, "name": "Intro"}, {"beat": 8, "name": "Chorus"}]
        dp_song.volume = -3

        b_idx, _ = mixing.new_bus(dp_song, "Reverb Bus")
        bus_id = dp_song.tracks[b_idx]["id"]
        dp_song.tracks[b_idx]["volume"] = -4

        tr_p = dp_song.new_track("electric-piano")
        tr_p["name"] = "Piano"
        tr_p["volume"] = -2
        tr_p["pan"] = -50
        tr_p["sends"] = [{"to": bus_id, "db": -6, "pre": False}]
        tr_p["automation"] = [
            {"what": "volume", "points": [{"beat": 0.0, "value": -2.0, "shape": "line"},
                                          {"beat": 8.0, "value": -8.0, "shape": "line"}]},
            {"what": "pan", "points": [{"beat": 0.0, "value": -50.0, "shape": "line"},
                                       {"beat": 8.0, "value": 50.0, "shape": "line"}]},
            {"what": "mute", "points": [{"beat": 0.0, "value": 0.0, "shape": "jump"},
                                        {"beat": 12.0, "value": 1.0, "shape": "jump"}]},
        ]
        tr_p["items"].append({"start": 0.0, "loop": parts.make("Chords", "electric-piano", [
            {"pitch": 60, "beat": 0.0, "length": 2.0, "velocity": 100},
            {"pitch": 67, "beat": 2.0, "length": 2.0, "velocity": 80},
        ], 4.0)})

        tr_a = dp_song.new_track(recordings.SOUND)
        tr_a["name"] = "Guitar"
        lp_g = audioedit.file_loop("Guitar take", "Demo/vocal.wav", 1.0, dp_song.tempos, 4.0)
        clips._store(lp_g, {"db": 0.0, "fade_in": 0.25, "fade_out": 0.5})
        lp_g["cut"] = {"from_seconds": 0.1}
        tr_a["items"].append({"start": 4.0, "loop": lp_g})

        dp_path = os.path.join(studio_a, "Exchange.dawproject")
        dp_info = dawproject.export(dp_song, dp_path, resolve=resolve_a)
        check(os.path.isfile(dp_path) and dp_info["tracks"] == 2 and dp_info["buses"] == 1
              and dp_info["midi_clips"] == 1 and dp_info["audio_clips"] == 1 and dp_info["notes"] == 2,
              "dawproject export counts tracks, buses, midi and audio clips", str(dp_info))
        ew = dawproject.export_words("Exchange.dawproject", dp_info)
        check("Bitwig" in ew and "2 tracks" in ew, "dawproject export_words is plain English", ew)

        dp_out_studio = os.path.join(tmp, "DPStudio")
        dp_out_rec = os.path.join(tmp, "DPRec")
        dp_song_path, imp_info = dawproject.unpack(dp_path, dp_out_studio, dp_out_rec)
        check(os.path.isfile(dp_song_path), "dawproject unpack writes song file")
        imp = Song.load(dp_song_path)
        check(imp.tempo == 120 and len(imp.tempos.changes) == 2,
              "dawproject round-trip keeps tempo and tempo changes (jump + ramp)", str(imp.tempos.changes))
        check(imp.meter.sig_at_bar(1) == (4, 4) and imp.meter.sig_at_bar(3) == (3, 4),
              "dawproject round-trip keeps time signature changes", str(imp.meter.changes))
        check(len(imp.markers) == 2 and imp.markers[1]["name"] == "Chorus",
              "dawproject round-trip keeps markers", str(imp.markers))
        check(imp.volume == -3, "dawproject round-trip keeps master volume", str(imp.volume))
        buses_imp = [t for t in imp.tracks if mixing.is_bus(t)]
        piano_imp = next((t for t in imp.tracks if t["name"] == "Piano"), None)
        guitar_imp = next((t for t in imp.tracks if t["name"] == "Guitar"), None)
        check(len(buses_imp) == 1 and buses_imp[0]["volume"] == -4, "dawproject round-trip keeps bus")
        check(piano_imp is not None and piano_imp["volume"] == -2 and abs(piano_imp.get("pan", 0) + 50) <= 1,
              "dawproject round-trip keeps track volume and pan", str(piano_imp))
        check(piano_imp and len(piano_imp.get("sends") or []) == 1 and piano_imp["sends"][0]["db"] == -6,
              "dawproject round-trip keeps sends", str(piano_imp.get("sends") if piano_imp else None))
        check(piano_imp and len(piano_imp.get("automation") or []) == 3,
              "dawproject round-trip keeps volume, pan and mute automation",
              str(piano_imp.get("automation") if piano_imp else None))
        check(piano_imp and len(piano_imp["items"][0]["loop"]["notes"]) == 2
              and piano_imp["items"][0]["loop"]["notes"][0]["pitch"] == 60,
              "dawproject round-trip keeps MIDI notes")
        resolve_dp = recordings.resolver(lambda _lp: None, dp_out_rec)
        check(guitar_imp is not None and not imp.missing(resolve_dp),
              "dawproject round-trip extracts and resolves audio clip")
        cs_imp = clips.settings(guitar_imp["items"][0]["loop"])
        check(abs(cs_imp["fade_in"] - 0.25) < 1e-3 and abs(cs_imp["fade_out"] - 0.5) < 1e-3,
              "dawproject round-trip keeps clip fades", str(cs_imp))

        # External DAWproject with DOCTYPE rejected
        xxe_path = os.path.join(tmp, "xxe.dawproject")
        with zipfile.ZipFile(xxe_path, "w") as z:
            z.writestr("project.xml", '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY x "a">]><Project version="1.0"/>')
        try:
            dawproject.unpack(xxe_path, dp_out_studio, dp_out_rec)
            check(False, "dawproject rejects DOCTYPE/ENTITY XML")
        except dawproject.DawProjectError as e:
            check("unsafe XML" in str(e), "dawproject rejects DOCTYPE/ENTITY XML", str(e))

        # External DAWproject (Bitwig style: seconds, decibels, Devices)
        ext_path = os.path.join(tmp, "bitwig.dawproject")
        ext_xml = """<?xml version="1.0" encoding="UTF-8"?>
<Project version="1.0">
  <Application name="Bitwig Studio" version="5.2"/>
  <Transport><Tempo id="t" value="120" unit="bpm"/><TimeSignature id="ts" numerator="4" denominator="4"/></Transport>
  <Structure>
    <Track id="tr1" name="Drums" contentType="notes">
      <Channel id="c1" role="regular"><Volume value="-6" unit="decibel"/><Pan value="0.5" unit="normalized"/>
        <Devices><Vst3Plugin deviceName="Serum"/></Devices>
      </Channel>
    </Track>
  </Structure>
  <Arrangement id="a"><Lanes timeUnit="seconds"><Lanes track="tr1">
    <Clips><Clip time="2.0" duration="2.0" name="Beat"><Notes>
      <Note time="0.0" duration="0.5" key="36" vel="0.9"/>
    </Notes></Clip></Clips>
  </Lanes></Lanes></Arrangement>
</Project>"""
        with zipfile.ZipFile(ext_path, "w") as z:
            z.writestr("project.xml", ext_xml)
        ext_song_path, ext_info = dawproject.unpack(ext_path, dp_out_studio, dp_out_rec)
        ext_song = Song.load(ext_song_path)
        check(ext_song.tracks[0]["sound"] == "drums" and ext_song.tracks[0]["volume"] == -6
              and abs(ext_song.tracks[0]["items"][0]["start"] - 4.0) < 1e-4,
              "external DAWproject converts seconds to beats, decibels, and guesses drums sound")
        ow = dawproject.open_words(ext_song.name, ext_info)
        check("Bitwig Studio" in ow and "Serum" in ow, "dawproject open_words reports app and plugins", ow)

        # ----- 3. Video timecode, chapters, and ffmpeg probe/extract -----
        check(video.timecode_text(83.5, 24.0) == "00:01:23:12", "video timecode at 24 fps",
              video.timecode_text(83.5, 24.0))
        check(video.timecode_text(3661.0, 25.0) == "01:01:01:00", "video timecode hours/minutes/seconds")
        check("1 minute, 23 seconds and frame 12" in video.timecode_words(83.5, 24.0),
              "video timecode_words is plain English")
        check(video.fps_words(29.97) == "29.97 frames a second", "video fps_words")

        vs = Song("Film")
        vs.tempo = 120
        vinfo = {"seconds": 10.0, "fps": 25.0, "audio": True,
                 "chapters": [{"start": 0.0, "end": 4.0, "title": "Opening"},
                              {"start": 4.0, "end": 10.0, "title": "Chase"}]}
        vidx, vwords = video.put(vs, 0, 4.0, "Trailer", "Film/Trailer.wav", vinfo)
        check(vidx == 0 and "25 frames a second" in vwords and "2 chapters" in vwords,
              "video.put adds video clip with plain words", vwords)
        check("begins at bar 2" in video.here_words(vs, 0.0), "video timecode before clip start",
              video.here_words(vs, 0.0))
        check("00:00:02:00" in video.here_words(vs, 8.0), "video timecode inside clip at 120 bpm",
              video.here_words(vs, 8.0))
        check("Past the end" in video.here_words(vs, 40.0), "video timecode past clip end",
              video.here_words(vs, 40.0))

        cm_words = video.chapter_markers(vs, 4.0)
        check("Made 2 markers" in cm_words and len(vs.markers) == 2
              and vs.markers[0]["beat"] == 4 and vs.markers[1]["beat"] == 12
              and vs.markers[1]["name"] == "Chase",
              "video chapter_markers places markers at right beats", f"{cm_words} / {vs.markers}")
        vs.undo()
        check(len(vs.markers) == 0, "video chapter_markers undoes as one step")

        # Real ffmpeg video probe + extract if ffmpeg is available
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = video.ffprobe_next_to(ffmpeg) if ffmpeg else None
        if ffmpeg and shutil.which(ffprobe) if not os.path.isabs(ffprobe or "") else os.path.exists(ffprobe or ""):
            vid_path = os.path.join(tmp, "sample.mkv")
            meta_txt = os.path.join(tmp, "ffmeta.txt")
            with open(meta_txt, "w", encoding="utf-8") as f:
                f.write(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle=Intro\n"
                        "[CHAPTER]\nTIMEBASE=1/1000\nSTART=1000\nEND=2000\ntitle=Scene 2\n")
            r = subprocess.run([
                ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=2",
                "-i", meta_txt, "-map_metadata", "2", "-map", "0:v", "-map", "1:a",
                "-c:v", "mpeg4", "-c:a", "pcm_s16le", vid_path
            ], capture_output=True, text=True)
            check(r.returncode == 0 and os.path.isfile(vid_path), "ffmpeg creates test video with chapters", r.stderr)
            pinfo = video.probe(vid_path, ffprobe=ffprobe)
            check(pinfo["audio"] and abs(pinfo["seconds"] - 2.0) < 0.2
                  and pinfo["fps"] is not None and abs(pinfo["fps"] - 25.0) < 0.5
                  and len(pinfo["chapters"]) == 2 and pinfo["chapters"][1]["title"] == "Scene 2",
                  "video.probe reads duration, fps, audio and chapters from real video", str(pinfo))
            out_wav = os.path.join(tmp, "extracted.wav")
            video.extract(vid_path, out_wav, ffmpeg=ffmpeg)
            with wave.open(out_wav, "rb") as w:
                check(w.getframerate() == 48000 and w.getsampwidth() == 3 and w.getnframes() > 80000,
                      "video.extract writes 48 kHz 24-bit WAV",
                      f"{w.getframerate()}Hz {w.getsampwidth()*8}bit {w.getnframes()}f")

        # Keep unused variable quiet
        _ = (rec_wav, take_wav, frozen_wav, lib_wav, mine_wav)


def engine_tests(repo, studio):
    sys.path.insert(0, os.path.join(repo, "sona-studio"))
    from sonastudio import audioedit, dawproject, parts, recordings, songpackage, video
    from sonastudio.song import Song

    eng_bin = os.path.join(studio, "bin", "sona-studio-engine")
    drums_dir = os.path.join(studio, "share", "sona-studio", "drums")
    surge_patches = ""
    env = dict(os.environ)
    env["SONA_STUDIO_AUDIO"] = "null"
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)

    proc = subprocess.Popen([eng_bin], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, env=env)

    def send(cmd, **kw):
        msg = {"cmd": cmd, **kw}
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        while True:
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("engine exited")
            data = json.loads(line)
            if "event" in data:
                continue
            return data

    try:
        ready = json.loads(proc.stdout.readline())
        check(ready.get("event") == "ready", "engine ready for sharing tests")

        with tempfile.TemporaryDirectory(prefix="studio-sharing-eng-") as tmp:
            rec_a = os.path.join(tmp, "RecA")
            lib_a = os.path.join(tmp, "LibA")
            studio_a = os.path.join(tmp, "StudioA")
            studio_b = os.path.join(tmp, "StudioB")
            rec_b = os.path.join(tmp, "RecB")
            os.makedirs(studio_a, exist_ok=True)

            make_wav(os.path.join(rec_a, "Eng", "tone.wav"), 1.0, freq=440.0, amp=0.3)
            make_wav(os.path.join(lib_a, "loop.wav"), 1.0, freq=260.0, amp=0.3)

            s = Song("Eng")
            s.tempo = 120
            tr1 = s.new_track(recordings.SOUND)
            tr1["items"].append({"start": 0.0, "loop": audioedit.file_loop("Tone", "Eng/tone.wav", 1.0, s.tempos, 0.0)})
            tr2 = s.new_track("audio-drums")
            tr2["items"].append({"start": 2.0, "loop": {"kind": "audio", "source": "library", "id": "lib:x",
                                                        "name": "Loop", "file": "loop.wav", "sound": "audio-drums",
                                                        "beats": 2.0, "seconds": 1.0, "stretch": False}})

            def res_a(lp):
                if lp.get("source") == "library":
                    return os.path.join(lib_a, lp["file"])
                return None

            resolve_a = recordings.resolver(res_a, rec_a)
            pkg = os.path.join(studio_a, "Eng.sona-song-package")
            songpackage.write(pkg, s.to_json(), songpackage.collect(s.to_json(), resolve_a, rec_a))

            # Unpack on machine B (no library!) and render through engine
            unpacked_path, _ = songpackage.unpack(pkg, studio_b, rec_b)
            s_b = Song.load(unpacked_path)
            resolve_b = recordings.resolver(lambda _lp: None, rec_b)
            r = send("song", bpm=s_b.tempo, tempos=s_b.engine_tempos(),
                     tracks=s_b.engine_tracks(drums_dir, surge_patches, resolve_b), effects=s_b.engine_effects(),
                     master_db=s_b.master_db(), meter=s_b.meter.engine())
            check(r.get("ok"), "engine loads unpacked song package")
            out_wav = os.path.join(tmp, "pkg-render.wav")
            r = send("render", path=out_wav, start=0.0, end=4.0, tail=0)
            check(r.get("ok") and wav_rms_db(out_wav) > -35.0,
                  "unpacked song package renders non-silent audio", f"{wav_rms_db(out_wav):.1f} dB")

            # DAWproject round-trip render (audio + MIDI)
            dp = os.path.join(studio_a, "Eng.dawproject")
            tr3 = s.new_track("drums")
            tr3["items"].append({"start": 0.0, "loop": parts.make("Kick", "drums", [
                {"pitch": 36, "beat": 0.0, "length": 0.5, "velocity": 110},
                {"pitch": 36, "beat": 1.0, "length": 0.5, "velocity": 110},
            ], 2.0)})
            dawproject.export(s, dp, resolve=resolve_a)
            dp_studio = os.path.join(tmp, "DPStudio")
            dp_rec = os.path.join(tmp, "DPRec")
            dp_song_path, _ = dawproject.unpack(dp, dp_studio, dp_rec)
            s_dp = Song.load(dp_song_path)
            res_dp = recordings.resolver(lambda _lp: None, dp_rec)
            r = send("song", bpm=s_dp.tempo, tempos=s_dp.engine_tempos(),
                     tracks=s_dp.engine_tracks(drums_dir, surge_patches, res_dp), effects=s_dp.engine_effects(),
                     master_db=s_dp.master_db(), meter=s_dp.meter.engine())
            check(r.get("ok"), "engine loads imported DAWproject")
            dp_wav = os.path.join(tmp, "dp-render.wav")
            r = send("render", path=dp_wav, start=0.0, end=4.0, tail=0)
            check(r.get("ok") and wav_rms_db(dp_wav) > -35.0,
                  "imported DAWproject renders non-silent audio", f"{wav_rms_db(dp_wav):.1f} dB")

            # Video extracted audio render
            ffmpeg = shutil.which("ffmpeg")
            if ffmpeg:
                vid_path = os.path.join(tmp, "clip.mkv")
                subprocess.run([
                    ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=1",
                    "-f", "lavfi", "-i", "sine=frequency=500:sample_rate=48000:duration=1",
                    "-c:v", "mpeg4", "-c:a", "pcm_s16le", vid_path
                ], check=True, capture_output=True)
                v_rec = os.path.join(tmp, "VRec")
                os.makedirs(os.path.join(v_rec, "Vid"), exist_ok=True)
                v_wav = os.path.join(v_rec, "Vid", "clip.wav")
                vinfo = video.probe(vid_path, ffprobe=video.ffprobe_next_to(ffmpeg))
                video.extract(vid_path, v_wav, ffmpeg=ffmpeg)
                sv = Song("Vid")
                sv.tempo = 120
                video.put(sv, 0, 0.0, "clip", "Vid/clip.wav", vinfo)
                res_v = recordings.resolver(lambda _lp: None, v_rec)
                r = send("song", bpm=sv.tempo, tempos=sv.engine_tempos(),
                         tracks=sv.engine_tracks(drums_dir, surge_patches, res_v), effects=sv.engine_effects(),
                         master_db=sv.master_db(), meter=sv.meter.engine())
                check(r.get("ok"), "engine loads song with video audio")
                v_out = os.path.join(tmp, "vid-render.wav")
                r = send("render", path=v_out, start=0.0, end=2.0, tail=0)
                check(r.get("ok") and wav_rms_db(v_out) > -35.0,
                      "video audio renders non-silent audio", f"{wav_rms_db(v_out):.1f} dB")
    finally:
        try:
            proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
            proc.stdin.flush()
            proc.wait(timeout=5)
        except Exception:
            proc.terminate()
            proc.wait(timeout=5)


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--engine":
        engine_tests(sys.argv[2], sys.argv[3])
    else:
        repo = sys.argv[1] if len(sys.argv) > 1 else "."
        model_tests(repo)
    print(f"\n{PASS} passed, {FAIL} failed")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()

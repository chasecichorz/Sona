#!/usr/bin/env python3
"""Automated test suite for Sona MUD (Steam Audio HRTF, Telnet, MUSHclient/Lua 5.1)."""

from __future__ import annotations

import http.server
import json
import math
import os
import socket
import socketserver
import struct
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import wave
import zipfile
import zlib
from pathlib import Path

from sonamud.audio import AudioEngine, SoundIndex
from sonamud.catalog import (
    OFFICIAL_SOUNDPACKS,
    OnDemandSoundFetcher,
    download_official_soundpack,
    describe_update,
    download_soundpack_candidate,
    match_official_soundpack,
    search_soundpacks_online,
)
from sonamud import github_pack
from sonamud.github_pack import GithubPackSource, PackError, explain_error, git_blob_sha
from sonamud.mush_compat import HistoryManager, MushRuntime
from sonamud.soundpack import import_soundpack
from sonamud.speech import SpeechBridge
from sonamud.telnet import (
    DO,
    DONT,
    GA,
    IAC,
    OPT_ECHO,
    OPT_GMCP,
    OPT_MCCP2,
    OPT_TTYPE,
    SB,
    SE,
    TTYPE_SEND,
    WILL,
    WONT,
    TelnetParser,
)
from sonamud.worlds import WorldConfig, WorldStore


def make_sine_wav(path: Path, freq: float = 440.0, duration_s: float = 0.5, rate: int = 48000) -> None:
    n = int(rate * duration_s)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            sample = int(20000.0 * math.sin(2.0 * math.pi * freq * i / rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def stereo_rms(interleaved: list[float]) -> tuple[float, float]:
    n = len(interleaved) // 2
    assert n > 0
    lsum = 0.0
    rsum = 0.0
    for i in range(n):
        lv = interleaved[i * 2]
        rv = interleaved[i * 2 + 1]
        lsum += lv * lv
        rsum += rv * rv
    return math.sqrt(lsum / n), math.sqrt(rsum / n)


def test_steam_audio_hrtf(tmp: Path) -> None:
    wav_path = tmp / "tone.wav"
    make_sine_wav(wav_path, freq=600.0, duration_s=0.6)

    engine = AudioEngine(open_device=False)
    assert engine.available, "libsonamudaudio.so / Steam Audio failed to load"
    assert engine.hrtf_enabled, "Steam Audio HRTF should be enabled by default"

    try:
        # 1. Hard left pan (-100) with Steam Audio HRTF
        h_left = engine.play(str(wav_path), loop=False, pan=-100.0, vol=1.0)
        assert h_left > 0
        assert engine.is_playing(h_left)
        samples_l = engine.render_frames(4096)
        l_rms, r_rms = stereo_rms(samples_l)
        assert l_rms > 0.05, f"HRTF left signal too quiet: {l_rms}"
        assert l_rms > r_rms * 1.4, f"HRTF pan -100 should favor left ear: L={l_rms:.4f}, R={r_rms:.4f}"
        engine.stop(h_left)
        assert not engine.is_playing(h_left)

        # 2. Hard right pan (+100) with Steam Audio HRTF
        h_right = engine.play(str(wav_path), loop=False, pan=100.0, vol=1.0)
        assert h_right > 0
        samples_r = engine.render_frames(4096)
        l_rms, r_rms = stereo_rms(samples_r)
        assert r_rms > 0.05, f"HRTF right signal too quiet: {r_rms}"
        assert r_rms > l_rms * 1.4, f"HRTF pan +100 should favor right ear: L={l_rms:.4f}, R={r_rms:.4f}"
        engine.stop_all()

        # 3. True 3D coordinates: +X is right, -X is left, -Z is forward
        h_3d_l = engine.play_3d(str(wav_path), x=-5.0, y=0.0, z=-1.0, loop=True, vol=1.0)
        assert h_3d_l > 0
        samples_3dl = engine.render_frames(4096)
        l3, r3 = stereo_rms(samples_3dl)
        assert l3 > r3 * 1.4, f"3D (-5,0,-1) should favor left ear: L={l3:.4f}, R={r3:.4f}"

        # Move same voice live to right (+5, 0, -1)
        assert engine.set_pos(h_3d_l, 5.0, 0.0, -1.0)
        engine.render_frames(1024)  # settle crossfade
        samples_3dr = engine.render_frames(4096)
        l3r, r3r = stereo_rms(samples_3dr)
        assert r3r > l3r * 1.4, f"3D (+5,0,-1) should favor right ear: L={l3r:.4f}, R={r3r:.4f}"

        # Pause produces silence
        assert engine.pause(h_3d_l, True)
        engine.render_frames(512)
        paused_l, paused_r = stereo_rms(engine.render_frames(1024))
        assert paused_l < 1e-4 and paused_r < 1e-4, "Paused voice should be silent"
        assert engine.pause(h_3d_l, False)

        # Slide volume down to 0 over 0.05s
        assert engine.slide_vol(h_3d_l, 0.0, 0.05)
        engine.render_frames(4096)
        quiet_l, quiet_r = stereo_rms(engine.render_frames(1024))
        assert quiet_l < 1e-3 and quiet_r < 1e-3, f"Volume slide to 0 failed: {quiet_l}, {quiet_r}"
        engine.stop_all()

        # 4. Toggle HRTF off -> equal-power stereo speaker mode
        assert not engine.set_hrtf(False)
        assert not engine.hrtf_enabled
        h_st = engine.play(str(wav_path), loop=False, pan=-100.0, vol=1.0)
        assert h_st > 0
        st_l, st_r = stereo_rms(engine.render_frames(4096))
        assert st_l > 0.1 and st_r < 0.01, f"Stereo hard left should isolate left: L={st_l:.4f}, R={st_r:.4f}"
        engine.stop_all()

        # Silence after stop_all
        sil_l, sil_r = stereo_rms(engine.render_frames(1024))
        assert sil_l < 1e-5 and sil_r < 1e-5
    finally:
        engine.close()


def test_telnet_protocol() -> None:
    sent: list[bytes] = []
    lines: list[tuple[str, bool]] = []
    gmcp_events: list[tuple[str, object]] = []
    echo_states: list[bool] = []

    parser = TelnetParser(
        send_raw=sent.append,
        on_line=lambda line, is_prompt: lines.append((line, is_prompt)),
        on_gmcp=lambda pkg, data: gmcp_events.append((pkg, data)),
        on_echo_change=echo_states.append,
    )

    # ANSI stripping + normal line
    parser.feed(b"\x1b[1;32mPrometheus Station\x1b[0m\r\n")
    assert lines == [("Prometheus Station", False)], lines

    # Prompt with IAC GA
    parser.feed(b"Command> " + bytes([IAC, GA]))
    assert lines[-1] == ("Command> ", True)

    # ECHO password masking
    parser.feed(bytes([IAC, WILL, OPT_ECHO]))
    assert echo_states == [True]
    assert bytes([IAC, DO, OPT_ECHO]) in sent
    parser.feed(bytes([IAC, WONT, OPT_ECHO]))
    assert echo_states == [True, False]
    assert bytes([IAC, DONT, OPT_ECHO]) in sent

    # TTYPE negotiation
    parser.feed(bytes([IAC, DO, OPT_TTYPE, IAC, SB, OPT_TTYPE, TTYPE_SEND, IAC, SE]))
    assert any(b"Sona-MUD" in pkt for pkt in sent), sent

    # GMCP JSON decode
    gmcp_pkt = (
        bytes([IAC, WILL, OPT_GMCP])
        + bytes([IAC, SB, OPT_GMCP])
        + b'Char.Vitals {"hp": 100, "shields": 85}'
        + bytes([IAC, SE])
    )
    parser.feed(gmcp_pkt)
    assert gmcp_events == [("Char.Vitals", {"hp": 100, "shields": 85})], gmcp_events

    # MCCP2 mid-stream zlib decompression
    compressed = zlib.compress(b"Hyperdrive engaged!\r\n")
    parser.feed(bytes([IAC, WILL, OPT_MCCP2, IAC, SB, OPT_MCCP2, IAC, SE]) + compressed)
    assert any(line == "Hyperdrive engaged!" for line, _p in lines), lines


def test_soundpack_and_mush_compat(tmp: Path) -> None:
    wav_src = tmp / "engine_src.wav"
    make_sine_wav(wav_src, freq=520.0, duration_s=0.5)

    plugin_xml = """<?xml version="1.0" encoding="iso-8859-1"?>
<!DOCTYPE muclient>
<muclient>
<plugin name="PrometheusTest" id="111122223333444455556666" language="Lua">
</plugin>
<variables>
  <variable name="ship_name">Enterprise</variable>
</variables>
<triggers>
  <trigger name="missile_alert" match="^Incoming missile from (starboard|port)!$" regexp="y" enabled="y" script="on_missile" />
  <trigger name="gag_heartbeat" match="*HEARTBEAT*" omit_from_output="y" enabled="y">
    <send></send>
  </trigger>
</triggers>
<aliases>
  <alias name="jump_alias" match="^jump (.*)$" regexp="y" enabled="y">
    <send>engage hyperdrive %1</send>
  </alias>
</aliases>
<script><![CDATA[
function on_missile(name, line, wildcards)
  local side = wildcards[1]
  local x = (side == "starboard") and 6.0 or -6.0
  local h = LuaAudio.play3D("Ship\\\\Engine_Hum.wav", x, 0, -1, false, 100)
  world.SetVariable("last_handle", tostring(h))
  MushReader.say("Missile on " .. side .. " for " .. (world.GetVariable("ship_name") or ""), true)
  History.add("Combat", line)
end
]]></script>
</muclient>
"""

    zip_path = tmp / "prometheus-pack.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(wav_src, r"PromPack\Sounds\Ship\Engine_Hum.WAV")
        zf.writestr(r"PromPack\Worlds\Plugins\prometheus_test.xml", plugin_xml)

    packs_dir = tmp / "packs"
    info = import_soundpack(zip_path, dest_base=packs_dir)
    assert info.sound_count >= 1
    assert len(info.xml_plugins) == 1

    # Case-insensitive Windows path resolution tests
    idx: SoundIndex = info.sound_index
    for probe in (
        r"Ship\Engine_Hum.wav",
        r"sounds\ship\engine_hum.wav",
        r"C:\MUSH\worlds\sounds\SHIP\ENGINE_HUM",
        "engine_hum.wav",
    ):
        found = idx.resolve(probe)
        assert found and os.path.isfile(found), f"Failed to resolve {probe!r}"

    # Full MUSHclient + Lua 5.1 + Steam Audio HRTF runtime integration
    spoken: list[tuple[str, bool]] = []
    sent_cmds: list[str] = []
    notes: list[str] = []

    audio = AudioEngine(open_device=False)
    speech = SpeechBridge(callback=lambda txt, intr: spoken.append((txt, intr)), use_spd_say=False)
    history = HistoryManager()
    runtime = MushRuntime(
        audio=audio,
        speech=speech,
        history=history,
        on_send=sent_cmds.append,
        on_note=notes.append,
        compat_log_path=tmp / "compat.log",
    )

    try:
        runtime.load_soundpack(info.root)
        assert runtime.variables.get("ship_name") == "Enterprise"

        # Starboard missile trigger -> Lua 5.1 -> Steam Audio 3D right ear + MushReader + Combat buffer
        show = runtime.process_server_line("Incoming missile from starboard!")
        assert show is True
        h = int(runtime.variables.get("last_handle", "0"))
        assert h > 0, "LuaAudio.play3D should return a valid audio handle"
        l_rms, r_rms = stereo_rms(audio.render_frames(4096))
        assert r_rms > l_rms * 1.4, f"Starboard 3D missile should be louder on right ear: L={l_rms:.4f}, R={r_rms:.4f}"
        assert any("Missile on starboard for Enterprise" in s for s, _i in spoken), spoken
        audio.stop_all()

        # Switch history buffer to Combat and read item
        buf_name, count = history.switch_buffer(1)
        assert buf_name == "Combat" and count == 1
        assert history.step_item(0) == "Incoming missile from starboard!"

        # Gagged trigger returns False
        assert runtime.process_server_line("SYS HEARTBEAT OK") is False

        # Built-in Prometheus/Cosmic Rage #$#soundpack protocol line -> gagged & plays left pan via HRTF
        assert runtime.process_server_line(r"#$#soundpack play Ship\Engine_Hum.wav vol=90 pan=-90") is False
        pl_l, pl_r = stereo_rms(audio.render_frames(4096))
        assert pl_l > pl_r * 1.4, f"#$#soundpack pan=-90 should be louder on left ear: L={pl_l:.4f}, R={pl_r:.4f}"
        audio.stop_all()

        # Built-in Cosmic Rage / MSP !!SOUND(...) protocol line -> gagged & plays audio
        assert runtime.process_server_line(r"!!SOUND(Ship\Engine_Hum.wav V=90 L=1 PAN=80)") is False
        msp_l, msp_r = stereo_rms(audio.render_frames(4096))
        assert msp_r > msp_l * 1.3, f"MSP PAN=80 should be louder on right ear: L={msp_l:.4f}, R={msp_r:.4f}"
        assert runtime.process_server_line("!!SOUND(Off)") is False
        sil_l, sil_r = stereo_rms(audio.render_frames(1024))
        assert sil_l < 1e-4 and sil_r < 1e-4

        # Alias + semicolon command stacking
        runtime.process_user_command("look;jump alpha")
        assert sent_cmds == ["look", "engage hyperdrive alpha"], sent_cmds
    finally:
        runtime.close()
        audio.close()


def test_worlds_store(tmp: Path) -> None:
    store = WorldStore(path=tmp / "worlds.json")
    assert len(store.worlds) >= 20, f"Expected full blind-accessible MUD preset directory, got {len(store.worlds)}"
    for wid, host, port in (
        ("prometheus", "prometheus-enterprises.com", 2223),
        ("cosmic-rage", "cosmicrage.nathantech.net", 7777),
        ("alter-aeon", "alteraeon.com", 3010),
        ("miriani", "toastsoft.net", 1234),
        ("star-conquest", "moo.squidsoft.net", 7777),
        ("chatmud", "chatmud.com", 7777),
        ("procedural-realms", "proceduralrealms.com", 3000),
        ("dungeon-smartmonsters", "dungeon.smartmonsters.com", 9294),
        ("erion", "erionmud.com", 1234),
        ("materia-magica", "materiamagica.com", 4000),
        ("aardwolf", "aardmud.org", 4000),
        ("empiremud", "empiremud.net", 4000),
        ("discworld", "discworld.starturtle.net", 4242),
        ("sindome", "moo.sindome.org", 5555),
        ("achaea", "achaea.com", 23),
        ("cleft-of-dimensions", "cleftofdimensions.net", 4354),
        ("legends-of-the-jedi", "legendsofthejedi.com", 5656),
        ("batmud", "batmud.bat.org", 23),
        ("3kingdoms", "3k.org", 3000),
        ("coffee-mud", "coffeemud.net", 2323),
    ):
        w = store.get(wid)
        assert w is not None, f"Missing built-in world {wid}"
        assert w.host == host and w.port == port, f"Unexpected {wid}: {w.host}:{w.port}"

    # Deleting a built-in preset keeps it deleted across reloads (never restored on update)
    assert store.delete("batmud") is True
    reloaded = WorldStore(path=tmp / "worlds.json")
    assert reloaded.get("batmud") is None

    # Upgrading an older 3-world worlds.json preserves custom settings and merges new presets
    old_path = tmp / "old-worlds.json"
    old_path.write_text(
        json.dumps(
            {
                "version": 1,
                "worlds": [
                    {
                        "id": "prometheus",
                        "name": "My Prometheus",
                        "host": "prometheus-enterprises.com",
                        "port": 2223,
                        "hrtf": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    upgraded = WorldStore(path=old_path)
    assert upgraded.get("prometheus").name == "My Prometheus"
    assert upgraded.get("prometheus").hrtf is False
    assert upgraded.get("miriani") is not None and upgraded.get("procedural-realms") is not None

    custom = WorldConfig(id="test-moo", name="Test MOO", host="example.org", port=4000, use_tls=True)
    store.upsert(custom)
    reloaded2 = WorldStore(path=tmp / "worlds.json")
    assert reloaded2.get("test-moo") is not None
    assert reloaded2.get("test-moo").use_tls is True
    assert reloaded2.delete("test-moo") is True
    assert WorldStore(path=tmp / "worlds.json").get("test-moo") is None


def test_prometheus_real_structure_and_includes(tmp: Path) -> None:
    """Test real Prometheus soundpack layout: <include>, Sound.lua case mismatch, PPI, integer loop."""
    pack_zip = tmp / "prometheus-real.zip"
    wav_sniper = tmp / "sniper.wav"
    make_sine_wav(wav_sniper, freq=660.0, duration_s=0.5)

    # Mimic GitHub archive root prometheus-main/prometheus/...
    with zipfile.ZipFile(pack_zip, "w") as zf:
        zf.write(wav_sniper, "prometheus-main/prometheus/sounds/Combat/Ground/DrawSniper.wav")
        # Windows DLL wrapper that must be skipped cleanly
        zf.writestr(
            "prometheus-main/prometheus/worlds/plugins/LuaAudio.xml",
            """<?xml version="1.0"?>
<muclient>
<plugin name="Lua_Audio" id="aedf0cb0be5bf045860d54b7" language="Lua"></plugin>
<script><![CDATA[
function OnPluginInstall()
  assert(package.loadlib("audio.dll", "luaopen_audio"))()
end
]]></script>
</muclient>""",
        )
        zf.writestr(
            "prometheus-main/prometheus/worlds/plugins/constants.lua",
            "PROM_CONST_LOADED = 42\n",
        )
        zf.writestr(
            "prometheus-main/prometheus/worlds/plugins/prometheus/combat.xml",
            """<?xml version="1.0"?>
<muclient>
<triggers>
  <trigger name="prom_oob" match="#$#soundpack *" enabled="y" omit_from_output="y" script="OnOOBmsg" />
</triggers>
</muclient>""",
        )
        zf.writestr(
            "prometheus-main/prometheus/worlds/plugins/Prometheus.xml",
            """<?xml version="1.0"?>
<muclient>
<plugin name="Prometheus" id="ad8f25246eb08f268411d690" language="Lua"></plugin>
<include name="constants.lua"/>
<include name="prometheus/combat.xml"/>
<script><![CDATA[
require("prometheus.core.sound")
]]></script>
</muclient>""",
        )
        # Deliberately uppercase S in Sound.lua while required as lowercase 'sound'
        zf.writestr(
            "prometheus-main/prometheus/lua/prometheus/core/Sound.lua",
            """
local Path = require("pl.path")
local PPI = require("ppi")
Audio = PPI.Load("aedf0cb0be5bf045860d54b7")
SoundFolder = string.gsub(GetInfo(74), "\\\\", "/")
function OnPluginConnect()
  SetVariable("connected_flag", "yes")
end
function OnOOBmsg(name, line, wildcards)
  if line == "#$#soundpack combat | ground | sniper | draw" then
    local file = SoundFolder .. "Combat/Ground/DrawSniper.wav"
    assert(Path.isfile(file), "Expected sound file to exist: " .. file)
    local h = Audio.play(file, 0, -90, 85)
    SetVariable("oob_handle", tostring(h))
    SetVariable("oob_playing", tostring(Audio.isPlaying(h)))
    Audio.setVol(95, h)
    Execute("tts_interrupt Sniper drawn!")
  end
end
""",
        )

    # Serve the zip over a local HTTP server to test download_official_soundpack() end-to-end
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            data = pack_zip.read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _fmt: str, *_args: object) -> None:
            return

    with socketserver.TCPServer(("127.0.0.1", 0), Handler) as httpd:
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            progress_events: list[str] = []
            info = download_official_soundpack(
                "prometheus",
                dest_base=tmp / "downloaded-packs",
                on_progress=lambda stage, _pct, _msg: progress_events.append(stage),
                url_override=f"http://127.0.0.1:{port}/prometheus.zip",
            )
        finally:
            httpd.shutdown()

    assert "done" in progress_events
    assert info.root.name == "prometheus", f"Should unwrap to prometheus/, got {info.root}"
    assert info.sounds_dir is not None and info.sounds_dir.is_dir()

    spoken: list[tuple[str, bool]] = []
    audio = AudioEngine(open_device=False)
    speech = SpeechBridge(callback=lambda txt, intr: spoken.append((txt, intr)), use_spd_say=False)
    runtime = MushRuntime(
        audio=audio,
        speech=speech,
        compat_log_path=tmp / "prom-compat.log",
        world_id="prometheus",
    )
    try:
        runtime.load_soundpack(info.root)
        runtime.fire_connect()
        assert runtime.variables.get("connected_flag") == "yes"
        assert runtime._lua.eval("PROM_CONST_LOADED") == 42

        # Real Prometheus #$#soundpack line handled by Lua OnOOBmsg, gagged from text output
        show = runtime.process_server_line("#$#soundpack combat | ground | sniper | draw")
        assert show is False
        assert int(runtime.variables.get("oob_handle", "0")) > 0
        assert runtime.variables.get("oob_playing") == "1"
        assert any("Sniper drawn!" in s and intr for s, intr in spoken), spoken

        # Verify Steam Audio HRTF rendered the left-panned sniper sound
        l_rms, r_rms = stereo_rms(audio.render_frames(4096))
        assert l_rms > r_rms * 1.4, f"Prometheus sniper pan=-90 should favor left ear: L={l_rms:.4f}, R={r_rms:.4f}"
    finally:
        runtime.close()
        audio.close()


def test_cosmic_rage_sphook_and_on_demand(tmp: Path) -> None:
    """Test Cosmic Rage $sphook play/loop/stop, $buffer, @sp-register mudlet, and on-demand fetch."""
    wav_laser = tmp / "laser.wav"
    make_sine_wav(wav_laser, freq=1200.0, duration_s=0.5)

    # Serve laser audio via local HTTP server mimicking Nathan Tech sp_backend.php
    class CRHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            data = wav_laser.read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _fmt: str, *_args: object) -> None:
            return

    spoken: list[tuple[str, bool]] = []
    sent: list[str] = []
    audio = AudioEngine(open_device=False)
    speech = SpeechBridge(callback=lambda txt, intr: spoken.append((txt, intr)), use_spd_say=False)
    history = HistoryManager()
    runtime = MushRuntime(
        audio=audio,
        speech=speech,
        history=history,
        on_send=sent.append,
        compat_log_path=tmp / "cr-compat.log",
        world_id="cosmic-rage",
    )

    with socketserver.TCPServer(("127.0.0.1", 0), CRHandler) as httpd:
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            fetcher = OnDemandSoundFetcher(
                cache_root=tmp / "cr-cache",
                base_url=f"http://127.0.0.1:{port}/sp_backend.php?format=wav&file=",
                extension=".wav",
            )
            runtime.set_on_demand_fetcher(fetcher)

            # Cosmic Rage login line automatically registers soundpack hook
            assert runtime.process_server_line(
                "New synaptic signal verified. Prepare yourself... For Cosmic Rage!"
            ) is True
            assert "@sp-register mudlet" in sent, sent

            # $buffer line is gagged from main output, added to Buffers, and spoken
            assert runtime.process_server_line("$buffer [OOC] Welcome aboard!") is False
            assert any("[OOC] Welcome aboard!" in s for s, _i in spoken), spoken

            # $sphook loop with missing file triggers on-demand fetch & plays on right ear (pan=+90)
            assert runtime.process_server_line("$sphook loop:ship/laser:90:100:90:laser1") is False
            deadline = time.monotonic() + 3.0
            while "laser1" not in runtime._sphook_voices and time.monotonic() < deadline:
                time.sleep(0.05)
            assert "laser1" in runtime._sphook_voices, "On-demand Cosmic Rage sound did not start"

            l_rms, r_rms = stereo_rms(audio.render_frames(4096))
            assert r_rms > l_rms * 1.25, f"Cosmic Rage $sphook pan=+90 should favor right ear: L={l_rms:.4f}, R={r_rms:.4f}"

            # $sphook stop by keyed ID silences that exact voice
            assert runtime.process_server_line("$sphook stop:ship/laser:0:0:0:laser1") is False
            sil_l, sil_r = stereo_rms(audio.render_frames(1024))
            assert sil_l < 1e-4 and sil_r < 1e-4, "Cosmic Rage $sphook stop did not stop voice"
        finally:
            httpd.shutdown()
            runtime.close()
            audio.close()

    assert {"prometheus", "cosmic-rage", "alter-aeon", "miriani", "star-conquest"}.issubset(
        set(OFFICIAL_SOUNDPACKS.keys())
    )


def test_autodiscover_and_online_search(tmp: Path) -> None:
    """Test auto-detection by hostname/name, ranked GitHub search, rate-limit handling, and candidate install."""
    # 1. Hostname and name auto-detection for newly added custom worlds
    m_cr = match_official_soundpack(world_id="my-space-moo", name="Space Game", host="cosmicrage.earth")
    assert m_cr is not None and m_cr.world_id == "cosmic-rage"
    m_mir = match_official_soundpack(world_id="custom-mir", name="Miriani", host="toastsoft.net")
    assert m_mir is not None and m_mir.world_id == "miriani"
    m_sc = match_official_soundpack(world_id="custom-sc", name="Star Conquest", host="squidsoft.net")
    assert m_sc is not None and m_sc.world_id == "star-conquest"
    assert match_official_soundpack(world_id="brand-new", name="Unknown Realm", host="unknownrealm.example") is None

    # 2. Mock GitHub Search API + downloadable candidate archive
    wav_sample = tmp / "nova.wav"
    make_sine_wav(wav_sample, freq=500.0, duration_s=0.3)
    cand_zip = tmp / "nova-pack.zip"
    with zipfile.ZipFile(cand_zip, "w") as zf:
        zf.write(wav_sample, "nova-pack-main/sounds/alarm.wav")
        zf.writestr(
            "nova-pack-main/worlds/plugins/nova.xml",
            '<muclient><triggers><trigger name="t1" match="Alarm!" enabled="y"/></triggers></muclient>',
        )

    rate_limit_mode = {"on": False}

    class MockGitHub(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/search/repositories"):
                if rate_limit_mode["on"]:
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b'{"message":"API rate limit exceeded"}')
                    return
                payload = {
                    "total_count": 3,
                    "items": [
                        {
                            "full_name": "someone/novamud-tintin",
                            "name": "novamud-tintin",
                            "default_branch": "main",
                            "description": "NovaMUD soundpack for TinTin++",
                            "stargazers_count": 1,
                            "size": 1200,
                            "owner": {"login": "someone"},
                            "html_url": "https://github.com/someone/novamud-tintin",
                        },
                        {
                            "full_name": "blinddev/novamud-mushclient",
                            "name": "novamud-mushclient",
                            "default_branch": "main",
                            "description": "NovaMUD MUSHclient soundpack with Lua triggers",
                            "stargazers_count": 5,
                            "size": 4500,
                            "owner": {"login": "blinddev"},
                            "html_url": "https://github.com/blinddev/novamud-mushclient",
                        },
                        {
                            "full_name": "random/unrelated-notes",
                            "name": "unrelated-notes",
                            "default_branch": "main",
                            "description": "Unrelated repo",
                            "stargazers_count": 0,
                            "size": 10,
                            "owner": {"login": "random"},
                        },
                    ],
                }
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path == "/nova.zip":
                raw = cand_zip.read_bytes()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, _fmt: str, *_args: object) -> None:
            return

    with socketserver.TCPServer(("127.0.0.1", 0), MockGitHub) as httpd:
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            found, warn = search_soundpacks_online(
                "NovaMUD",
                host="play.novamud.org",
                api_base=f"http://127.0.0.1:{port}",
            )
            assert warn is None, warn
            assert len(found) == 2, f"Unrelated repo should be filtered out, got {[c.title for c in found]}"
            assert found[0].title == "blinddev/novamud-mushclient", "MUSHclient pack must rank first"
            assert "MUSHclient" in found[0].client_hint

            # Download and install top candidate via local mock zip URL
            info = download_soundpack_candidate(
                found[0],
                world_slug="novamud",
                dest_base=tmp / "searched-packs",
                url_override=f"http://127.0.0.1:{port}/nova.zip",
            )
            assert info.sound_count >= 1
            assert len(info.xml_plugins) == 1

            # Rate-limit warning returns plain-English message without crashing
            rate_limit_mode["on"] = True
            found_rl, warn_rl = search_soundpacks_online(
                "Miriani",
                host="toastsoft.net",
                api_base=f"http://127.0.0.1:{port}",
            )
            assert warn_rl and "hourly search limit" in warn_rl.lower(), warn_rl
            assert any(c.world_id == "miriani" for c in found_rl), "Curated match must still be returned when rate-limited"
        finally:
            httpd.shutdown()


def _blob_sha(data: bytes) -> str:
    import hashlib
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def test_github_soundpack_install_and_update(tmp: Path) -> None:
    """A soundpack kept on GitHub (like Starfall Frontier's): only the game's files are
    installed, each checked by its git fingerprint; on connect an update is found and only
    what changed is downloaded; files the pack dropped are removed; the pack's own version
    file is written; a damaged download and GitHub being unreachable are said plainly."""
    # The Starfall Frontier entry and preset
    spec = OFFICIAL_SOUNDPACKS["starfall-frontier"]
    assert spec.github is not None and spec.github.repo == "jlvp1998/frontier-soundpack"
    m = match_official_soundpack(world_id="custom", name="My Starfall", host="adultlife.chrisduffley.com")
    assert m is not None and m.world_id == "starfall-frontier"
    store = WorldStore(tmp / "starfall-worlds.json")
    sf = next(w for w in store.load() if w.id == "starfall-frontier")
    assert sf.host == "adultlife.chrisduffley.com" and sf.port == 4000

    wav = tmp / "sf-beep.wav"
    make_sine_wav(wav, freq=610.0, duration_s=0.4)
    beep = wav.read_bytes()
    # Two versions of a repository; only worlds/game/ and one plugin are wanted.
    v1 = {
        "worlds/game/sounds/Ship/Launch.wav": beep,
        "worlds/game/sounds/old/gone.wav": beep,
        "worlds/game/map.lua": b"-- v1\n",
        "worlds/plugins/game.xml": b"<muclient/>\n",
        "MUSHclient.exe": b"MZ windows program, not wanted",
        "worlds/plugins/other.xml": b"<muclient/>\n",
    }
    v2 = dict(v1)
    del v2["worlds/game/sounds/old/gone.wav"]
    v2["worlds/game/map.lua"] = b"-- v2, new sounds\n"
    v2["worlds/game/sounds/Ship/Dock.wav"] = beep[:-200] + b"\0" * 200
    commits = {"a" * 40: v1, "b" * 40: v2}
    state = {"head": "a" * 40, "corrupt": "", "down": False, "api_calls": 0}

    class MockGitHub(http.server.BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if state["down"]:
                self._send(503, b"busy")
                return
            path = self.path
            if path.startswith("/api/"):
                state["api_calls"] += 1
            if path == "/api/repos/o/pack/commits/main":
                self._send(200, state["head"].encode(), "text/plain")
                return
            for sha, files in commits.items():
                if path == f"/api/repos/o/pack/git/trees/{sha}?recursive=1":
                    tree = [{"path": p, "type": "blob", "sha": _blob_sha(d), "size": len(d)} for p, d in files.items()]
                    self._send(200, json.dumps({"tree": tree, "truncated": False}).encode())
                    return
            if path == f"/api/repos/o/pack/compare/{'a' * 40}...{'b' * 40}":
                body = {"commits": [{"commit": {"message": "Add docking sounds\n\nlong text"}},
                                    {"commit": {"message": "New ship map"}}]}
                self._send(200, json.dumps(body).encode())
                return
            if path.startswith("/raw/o/pack/"):
                sha, _, rel = path[len("/raw/o/pack/"):].partition("/")
                rel = urllib.parse.unquote(rel)
                data = commits.get(sha, {}).get(rel)
                if data is None:
                    self._send(404, b"no")
                    return
                if rel == state["corrupt"]:
                    data = data[:-1] + b"X"
                self._send(200, data, "application/octet-stream")
                return
            self._send(404, b"{}")

        def log_message(self, _fmt: str, *_args: object) -> None:
            return

    src = GithubPackSource(repo="o/pack", paths=("worlds/game/", "worlds/plugins/game.xml"),
                           version_file="updater/installed.txt")
    root = tmp / "gh-pack"
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), MockGitHub) as httpd:
        httpd.daemon_threads = True
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        api = f"http://127.0.0.1:{port}/api"
        raw = f"http://127.0.0.1:{port}/raw"
        try:
            # A file that arrives damaged is refused; nothing is recorded as installed.
            state["corrupt"] = "worlds/game/map.lua"
            try:
                github_pack.install(src, root, api_base=api, raw_base=raw)
                raise AssertionError("a damaged download must fail")
            except PackError as exc:
                assert "damaged" in str(exc), exc
            assert not (root / github_pack.MANIFEST_NAME).exists()
            state["corrupt"] = ""

            # Install: only the wanted files, then resumed without downloading again
            progress: list[str] = []
            commit = github_pack.install(src, root, on_progress=lambda s, p, msg: progress.append(msg),
                                         api_base=api, raw_base=raw)
            assert commit == "a" * 40
            assert (root / "worlds/game/sounds/Ship/Launch.wav").read_bytes() == beep
            assert not (root / "MUSHclient.exe").exists() and not (root / "worlds/plugins/other.xml").exists()
            assert (root / "updater/installed.txt").read_text().strip() == "a" * 40
            assert git_blob_sha(root / "worlds/game/map.lua") == _blob_sha(b"-- v1\n")
            assert any("installed" in m.lower() for m in progress), progress
            assert not list(root.rglob("*.part")), "no half-written files may be left"
            again: list[str] = []
            github_pack.install(src, root, on_progress=lambda s, p, msg: again.append(msg), api_base=api, raw_base=raw)
            assert any("already here" in m for m in again), again

            # Connecting with the newest pack: one small request, nothing to do
            calls = state["api_calls"]
            assert github_pack.check_for_update(src, root, api_base=api) is None
            assert state["api_calls"] == calls + 1, "an up-to-date check must cost one GitHub request"

            # A new version: only new and changed files, and the authors' notes
            state["head"] = "b" * 40
            upd = github_pack.check_for_update(src, root, api_base=api)
            assert upd is not None
            assert upd.changed == ["worlds/game/map.lua", "worlds/game/sounds/Ship/Dock.wav"], upd.changed
            assert upd.removed == ["worlds/game/sounds/old/gone.wav"], upd.removed
            assert upd.notes == ["New ship map", "Add docking sounds"], upd.notes
            text = describe_update(upd)
            assert "2 new or changed files" in text and "1 files removed" in text and "Add docking sounds" in text, text

            # An update that fails keeps the sounds from before
            state["down"] = True
            try:
                github_pack.apply_update(src, root, upd, api_base=api, raw_base=raw)
                raise AssertionError("an update with GitHub down must fail")
            except Exception as exc:
                assert "problem" in explain_error(exc) or "error 503" in explain_error(exc), explain_error(exc)
            assert (root / "worlds/game/map.lua").read_bytes() == b"-- v1\n"
            assert (root / "updater/installed.txt").read_text().strip() == "a" * 40
            state["down"] = False

            github_pack.apply_update(src, root, upd, api_base=api, raw_base=raw)
            assert (root / "worlds/game/map.lua").read_bytes() == b"-- v2, new sounds\n"
            assert (root / "worlds/game/sounds/Ship/Dock.wav").is_file()
            assert not (root / "worlds/game/sounds/old/gone.wav").exists()
            assert (root / "worlds/game/sounds/Ship/Launch.wav").read_bytes() == beep
            assert (root / "updater/installed.txt").read_text().strip() == "b" * 40
            assert github_pack.check_for_update(src, root, api_base=api) is None
        finally:
            httpd.shutdown()

    # Plain words for the usual problems
    assert "hourly limit" in explain_error(urllib.error.HTTPError("u", 403, "x", {}, None))
    assert "not found" in explain_error(urllib.error.HTTPError("u", 404, "x", {}, None))
    assert "internet" in explain_error(urllib.error.URLError(socket.gaierror(-2, "Name or service not known")))
    assert "disk space" in explain_error(OSError(28, "No space left on device"))
    assert "damaged" in explain_error(zipfile.BadZipFile("bad"))


def test_frontier_style_scripts(tmp: Path) -> None:
    """Scripts written for MUSHclient on Windows, as Starfall Frontier's are: the plugin runs
    dofile(GetInfo(56) .. "worlds\\game\\game.lua"), which finds sounds with io.open on
    backslash paths in any letter case, plays them through PPI and LuaAudio, and asks
    IsConnected() while it loads."""
    root = tmp / "frontier-style"
    (root / "worlds/game/sounds/Footsteps").mkdir(parents=True)
    (root / "worlds/plugins").mkdir(parents=True)
    make_sine_wav(root / "worlds/game/sounds/Footsteps/Planet1.wav", freq=700.0, duration_s=0.4)
    (root / "worlds/game/game.lua").write_text(r"""
PPI = require("ppi")
local function packdir() return string.gsub(GetInfo(56), "[\\/]+$", "") .. "\\worlds\\game\\" end
local function findsound(name)
  local p = packdir() .. "sounds\\" .. name:gsub("/", "\\") .. ".wav"
  local f = io.open(p, "rb")
  if f then f:close() return p end
  return nil
end
function sp_tag(name, line, wc)
  local f = findsound(wc[2])
  if f then PPI.Load("aedf0cb0be5bf045860d54b7").play(f, 0, 0, 100) end
end
function sp_version()
  local f = io.open(string.gsub(GetInfo(56), "[\\/]+$", "") .. "\\updater\\installed.txt", "r")
  if f then SendNoEcho("soundpack version " .. f:read("*l")) f:close() end
end
if IsConnected() then Note("connected while loading") end
SaveState()
loaded_to_the_end = "yes"
""")
    (root / "worlds/plugins/game.xml").write_text(r"""<?xml version="1.0" encoding="iso-8859-1"?>
<!DOCTYPE muclient>
<muclient>
<plugin name="Game_Soundpack" id="b41ebfa1a04047bd9d50f4f6" language="Lua"></plugin>
<triggers>
  <trigger enabled="y" match="^#\$#sp (\w+) ?(.*)$" omit_from_output="y" regexp="y" script="sp_tag" sequence="1"></trigger>
</triggers>
<script><![CDATA[
dofile(GetInfo(56) .. "worlds\\game\\game.lua")
]]></script>
</muclient>
""")
    (root / "updater").mkdir()
    (root / "updater/installed.txt").write_text("c0ffee1\n")

    sent: list[str] = []
    audio = AudioEngine(open_device=False)
    rt = MushRuntime(
        audio=audio,
        speech=SpeechBridge(callback=lambda _t, _i: None, use_spd_say=False),
        history=HistoryManager(),
        on_send=sent.append,
        on_note=lambda _m: None,
        compat_log_path=tmp / "frontier-compat.log",
    )
    try:
        rt.load_soundpack(root)
        log = (tmp / "frontier-compat.log").read_text() if (tmp / "frontier-compat.log").exists() else ""
        assert "Lua error" not in log, log
        # Lower case, as a game may send it; the file is Footsteps/Planet1.wav
        assert rt.process_server_line("#$#sp play footsteps/planet1") is False
        l_rms, r_rms = stereo_rms(audio.render_frames(4096))
        assert l_rms > 1e-3 and r_rms > 1e-3, f"the sound must play: L={l_rms}, R={r_rms}"
        audio.stop_all()
        rt.fire_connect()
        rt._lua.execute("sp_version()")
        assert sent == ["soundpack version c0ffee1"], sent
        assert rt._lua.eval("loaded_to_the_end") == "yes", "the script must run to its end"
        assert rt._lua.eval("IsConnected()") is True
        rt.fire_disconnect()
        assert rt._lua.eval("IsConnected()") is False
    finally:
        rt.close()
        audio.close()


def test_history_and_soundpack_keys(tmp: Path) -> None:
    """Channel history reads the newest message first and says where it ends;
    soundpack keys (MUSHclient Accelerator) are understood and run."""
    from sonamud.keys import gtk_key, parse_accelerator

    h = HistoryManager(max_items=5)
    assert h.step_item(-1) is None  # nothing yet
    for i in range(1, 4):
        h.add("All", f"line {i}")
    assert h.step_item(-1) == "line 3", "the first step back must read the newest message"
    assert h.step_item(-1) == "line 2"
    h.add("All", "line 4")  # a new message does not pull the reader away
    assert h.step_item(-1) == "line 1"
    assert h.step_item(-1) is None, "past the oldest: None, so the window says Top"
    assert h.step_item(1) == "line 2"
    assert h.jump(to_end=True) == "line 4"
    assert h.step_item(1) is None, "past the newest: None, so the window says Bottom"
    assert h.jump(to_end=False) == "line 1"
    for i in range(5, 12):
        h.add("All", f"line {i}")  # older ones drop off; the position follows
    assert len(h.buffers["All"]) == 5
    assert h.step_item(0) == "line 7"

    cases = {
        "alt + up": (("alt",), "up"),
        "shift+alt + right": (("alt", "shift"), "right"),
        "Numpad8": ((), "numpad8"),
        "F9": ((), "f9"),
        "Ctrl+Shift+L": (("ctrl", "shift"), "l"),
        "alt+\\": (("alt",), "\\"),
        "Decimal": ((), "decimal"),
        "alt + 0": (("alt",), "0"),
        "ctrl + enter": (("ctrl",), "enter"),
        "alt + pageup": (("alt",), "pageup"),
    }
    for text, want in cases.items():
        assert parse_accelerator(text) == want, (text, parse_accelerator(text))
    assert parse_accelerator("hyper+q") is None
    assert gtk_key("KP_8", False, False, False) == ((), "numpad8")
    assert gtk_key("Up", False, True, False) == (("alt",), "up")
    assert gtk_key("backslash", False, True, True) == (("alt", "shift"), "\\")
    assert gtk_key("Prior", False, True, False) == parse_accelerator("alt + pageup")
    assert gtk_key("F9", False, False, False) == parse_accelerator("F9")

    sent: list[str] = []
    audio = AudioEngine(open_device=False)
    rt = MushRuntime(audio=audio, speech=SpeechBridge(callback=lambda _t, _i: None),
                     on_send=sent.append, compat_log_path=tmp / "keys-compat.log")
    rt._lua.execute('''
        Accelerator("Numpad8", "north")
        AcceleratorTo("F9", "keyvol = (keyvol or 0) - 5", sendto.script)
        Accelerator("alt+shift+t", "gone")
        Accelerator("alt+shift+t", "")
    ''')
    act = rt.accelerator_for(gtk_key("KP_8", False, False, False))
    assert act == ("north", 1), act
    rt.run_accelerator(*act)
    assert sent == ["north"], sent
    rt.run_accelerator(*rt.accelerator_for(parse_accelerator("f9")))
    assert rt._lua.eval("keyvol") == -5
    assert rt.accelerator_for(parse_accelerator("alt+shift+t")) is None, "an empty Accelerator removes the key"
    rt.reset_plugins()
    assert rt.accelerator_for(parse_accelerator("Numpad8")) is None, "another world must not keep this pack's keys"
    rt.close()
    audio.close()


def test_reconnect_does_not_close_new_connection() -> None:
    """Reconnecting (or choosing another world) while connected: the old
    connection must not close the new one or report it as disconnected."""
    from sonamud.telnet import MudConnection

    accepted: list[socket.socket] = []
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    port = srv.getsockname()[1]

    def serve() -> None:
        while True:
            try:
                c, _a = srv.accept()
            except OSError:
                return
            accepted.append(c)
            n = len(accepted)
            try:
                c.sendall(f"Welcome {n}\r\n".encode())
            except OSError:
                pass

    threading.Thread(target=serve, daemon=True).start()
    lines: list[str] = []
    gone: list[str] = []
    status: list[str] = []
    switched = threading.Event()

    def on_line(line: str, _p: bool) -> None:
        lines.append(line)
        if line == "Welcome 1":
            # Keep the first connection's reader busy until the second
            # connection is made, as a slow game or a busy computer would.
            switched.wait(3)

    conn = MudConnection(on_line=on_line, on_status=status.append, on_disconnect=gone.append)
    try:
        conn.connect("127.0.0.1", port)
        deadline = time.time() + 5
        while "Welcome 1" not in lines and time.time() < deadline:
            time.sleep(0.02)
        assert "Welcome 1" in lines, lines
        conn.connect("127.0.0.1", port)  # Control+R while connected
        switched.set()
        deadline = time.time() + 5
        while "Welcome 2" not in lines and time.time() < deadline:
            time.sleep(0.02)
        assert "Welcome 2" in lines, lines
        time.sleep(0.8)  # the old connection's thread has long finished now
        assert conn.connected, "the old connection closed the new one"
        assert gone == [], f"the old connection was reported as the new one going away: {gone}"
        accepted[-1].sendall(b"Still here\r\n")
        deadline = time.time() + 5
        while "Still here" not in lines and time.time() < deadline:
            time.sleep(0.02)
        assert "Still here" in lines, lines
        conn.send_line("look")
        accepted[-1].settimeout(3)
        assert accepted[-1].recv(100).startswith(b"look"), "commands must go to the new connection"
        conn.disconnect()
        assert gone == ["Disconnected."], gone
    finally:
        conn.disconnect(quiet=True)
        srv.close()
        for c in accepted:
            c.close()


def test_soundpack_script_fidelity(tmp: Path) -> None:
    """What MUSHclient soundpacks rely on: their own ini.lua, files named
    relative to the pack, XML includes, ImportXML, send-to numbers, quoted
    wildcards in scripts, keep-evaluating per plugin, and a fresh Lua for
    each pack."""
    pack = tmp / "fidelity-pack"
    (pack / "lua" / "prometheus").mkdir(parents=True)
    (pack / "worlds" / "plugins").mkdir(parents=True)
    (pack / "sounds").mkdir()
    (pack / "Config.txt").write_text("")  # left empty by Sona MUD 1.0
    (pack / "lua" / "ini.lua").write_text(
        "return { read = function(f) local h = io.open(f, 'r'); if not h then return nil end "
        "local t = h:read('*a'); h:close(); return { raw = t } end, "
        "write = function(f, d) local h = io.open(f, 'w'); h:write('[Settings]\\nVolume=' .. d.Volume .. '\\n'); "
        "h:close(); return true end }\n"
    )
    (pack / "worlds" / "plugins" / "constants.lua").write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE script>\n<script>\n<![CDATA[\nsendto_from_constants = 12\n]]>\n</script>\n'
    )
    plugin_a = """<?xml version="1.0"?>
<!DOCTYPE muclient>
<muclient>
<plugin name="A" id="aaaaaaaaaaaaaaaaaaaaaaaa" language="Lua"></plugin>
<include name="constants.lua"/>
<triggers>
  <trigger name="a1" match="^(.*) says, (.*)$" regexp="y" enabled="y" sequence="10" send_to="12"><send>said_text = "%2"</send></trigger>
  <trigger name="a2" match="^(.*) says, (.*)$" regexp="y" enabled="y" sequence="20" send_to="12"><send>a2_ran = true</send></trigger>
  <trigger name="pad" match="^Write this down$" regexp="y" enabled="y" send_to="5"><send>notepad text</send></trigger>
  <trigger name="exe" match="^Run it$" regexp="y" enabled="y" send_to="10"><send>shortcut</send></trigger>
</triggers>
<aliases>
  <alias name="sc" match="^shortcut$" regexp="y" enabled="y"><send>the long command</send></alias>
</aliases>
<script><![CDATA[
local Ini = require("ini")
ini_has_read = (Ini.read ~= nil) and (Ini.write ~= nil)
Ini.write("Config.txt", { Volume = 7 })
local back = Ini.read("Config.txt")
ini_roundtrip = back and back.raw or ""
names = {}
for n in require("pl.path").dir(GetInfo(66) .. "sounds") do table.insert(names, n) end
AppendToNotepad("Output", "a line")
ImportXML([[<aliases><alias name="imported" match="sphelp" enabled="y"><send>help from import</send></alias></aliases>]])
AddTrigger("t1", "^Bell (.*)$", "", 1 + 32, -1, 0, "", "bell_one")
AddTrigger("t2", "^Bell (.*)$", "", 1 + 32, -1, 0, "", "bell_two")
bells = 0
function bell_one() bells = bells + 1 end
function bell_two() bells = bells + 10 end
function only_in_pack_one() return 1 end
]]></script>
</muclient>
"""
    plugin_b = """<?xml version="1.0"?>
<!DOCTYPE muclient>
<muclient>
<plugin name="B" id="bbbbbbbbbbbbbbbbbbbbbbbb" language="Lua"></plugin>
<triggers>
  <trigger name="b1" match="^(.*) says, (.*)$" regexp="y" enabled="y" sequence="5" send_to="12"><send>b1_ran = true</send></trigger>
</triggers>
</muclient>
"""
    (pack / "worlds" / "plugins" / "a.xml").write_text(plugin_a)
    (pack / "worlds" / "plugins" / "b.xml").write_text(plugin_b)
    (pack / "sounds" / "ding.wav").write_bytes(b"")

    sent: list[str] = []
    audio = AudioEngine(open_device=False)
    rt = MushRuntime(audio=audio, speech=SpeechBridge(callback=lambda _t, _i: None),
                     on_send=sent.append, compat_log_path=tmp / "fidelity.log")
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        rt.load_soundpack(pack)
    finally:
        os.chdir(cwd)
    lua = rt._lua.eval
    log = (tmp / "fidelity.log").read_text() if (tmp / "fidelity.log").exists() else ""
    assert "Lua error" not in log, log
    assert lua("sendto_from_constants") == 12, "an XML include named .lua must run its <script>"
    assert lua("ini_has_read") is True, "the pack's own ini.lua (with read and write) must be used"
    assert "Volume=7" in (pack / "Config.txt").read_text(), "a relative file must be written in the pack"
    assert not (tmp / "Config.txt").exists(), "nothing may be written where Sona MUD was started"
    assert "Volume=7" in lua("ini_roundtrip")
    assert "ding.wav" in list(lua("names").values()), list(lua("names").values())

    rt.process_server_line('Bob says, "hi" and "bye" \\o/')
    assert lua("said_text") == '"hi" and "bye" \\o/', lua("said_text")
    assert lua("a2_ran") is None, "a trigger without keep evaluating stops its own plugin's next one"
    assert lua("b1_ran") is True, "but not another plugin's"
    rt.process_server_line("Bell rings")
    assert lua("bells") == 1, f"AddTrigger without the keep-evaluating flag must stop the next: {lua('bells')}"

    rt.process_server_line("Write this down")
    assert sent == [], f"notepad text must never go to the game: {sent}"
    rt.process_server_line("Run it")
    assert sent == ["the long command"], f"send to execute goes through aliases: {sent}"
    rt.process_user_command("sphelp")
    assert sent[-1] == "help from import", "ImportXML must add its aliases"

    rt.reset_plugins()
    assert rt._lua.eval("only_in_pack_one") is None, "the next pack must get a fresh Lua"
    (pack / "Config.txt").write_text("")
    rt.load_soundpack(pack)  # lua/prometheus: the empty file is the old bug's
    assert "Volume=7" in (pack / "Config.txt").read_text()
    rt.close()
    audio.close()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="sona-mud-test-") as td:
        tmp = Path(td)
        test_steam_audio_hrtf(tmp)
        test_telnet_protocol()
        test_soundpack_and_mush_compat(tmp)
        test_prometheus_real_structure_and_includes(tmp)
        test_cosmic_rage_sphook_and_on_demand(tmp)
        test_autodiscover_and_online_search(tmp)
        test_github_soundpack_install_and_update(tmp)
        test_frontier_style_scripts(tmp)
        test_worlds_store(tmp)
        test_history_and_soundpack_keys(tmp)
        test_reconnect_does_not_close_new_connection()
        test_soundpack_script_fidelity(tmp)
    print("sona-mud checks passed: Steam Audio HRTF, Telnet/MCCP2/GMCP, soundpacks, auto-detect/search, "
          "GitHub soundpack install and updates, Windows-style soundpack scripts, worlds, "
          "history and soundpack keys, reconnecting, MUSHclient script fidelity.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

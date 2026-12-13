#!/usr/bin/env python3
"""Automated test suite for Sona MUD (Steam Audio HRTF, Telnet, MUSHclient/Lua 5.1)."""

from __future__ import annotations

import math
import os
import struct
import tempfile
import wave
import zipfile
import zlib
from pathlib import Path

from sonamud.audio import AudioEngine, SoundIndex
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
    prom = store.get("prometheus")
    assert prom is not None
    assert prom.host == "prometheus-enterprises.com" and prom.port == 2223
    cr = store.get("cosmic-rage")
    assert cr is not None
    assert cr.host == "cosmicrage.nathantech.net" and cr.port == 7777
    aa = store.get("alter-aeon")
    assert aa is not None
    assert aa.host == "alteraeon.com" and aa.port == 3010

    custom = WorldConfig(id="test-moo", name="Test MOO", host="example.org", port=4000, use_tls=True)
    store.upsert(custom)
    reloaded = WorldStore(path=tmp / "worlds.json")
    assert reloaded.get("test-moo") is not None
    assert reloaded.get("test-moo").use_tls is True
    assert reloaded.delete("test-moo") is True
    assert WorldStore(path=tmp / "worlds.json").get("test-moo") is None


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="sona-mud-test-") as td:
        tmp = Path(td)
        test_steam_audio_hrtf(tmp)
        test_telnet_protocol()
        test_soundpack_and_mush_compat(tmp)
        test_worlds_store(tmp)
    print("sona-mud checks passed: Steam Audio HRTF, Telnet/MCCP2/GMCP, MUSHclient XML/Lua 5.1, soundpacks, worlds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

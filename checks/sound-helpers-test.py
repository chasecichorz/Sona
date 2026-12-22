#!/usr/bin/env python3
"""checks/sound-helpers-test.py: tests the Sound helpers in sona-tools/sona
(microphone silence/quiet/good/distorting check, per-app volume and mute,
left-right balance, Bluetooth music vs call mode, and mono audio toggle) in an
isolated scratch environment with a stand-in pactl (never touches real audio).

    python3 checks/sound-helpers-test.py SONA
"""

import importlib.machinery
import importlib.util
import json
import math
import os
import shutil
import stat
import struct
import sys
import tempfile
import wave

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def write_wav(path, amplitude, rate=8000, seconds=0.25):
    n = int(rate * seconds)
    frames = bytearray()
    for i in range(n):
        val = int(max(-32767, min(32767, amplitude * math.sin(2 * math.pi * 440 * i / rate))))
        frames += struct.pack("<h", val)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona_dir = os.path.abspath(sys.argv[1])
    scratch = tempfile.mkdtemp(prefix="sona-sound-helpers-")
    try:
        bindir = os.path.join(scratch, "bin")
        os.makedirs(bindir)
        state_path = os.path.join(scratch, "pactl-state.json")
        calls_path = os.path.join(scratch, "pactl-calls.log")

        init_state = {
            "default_sink": "alsa_output.speakers",
            "sinks": [
                {
                    "name": "alsa_output.speakers",
                    "description": "Built-in Speakers",
                    "mute": False,
                    "volume": {
                        "front-left": {"value_percent": "80%"},
                        "front-right": {"value_percent": "80%"},
                    },
                },
                {
                    "name": "alsa_output.surround51",
                    "description": "Surround 5.1",
                    "mute": False,
                    "channel_map": "front-left,front-right,rear-left,rear-right,front-center,lfe",
                    "volume": {c: {"value_percent": "50%"} for c in (
                        "front-left", "front-right", "rear-left", "rear-right", "front-center", "lfe")},
                },
            ],
            "sink_inputs": [
                {
                    "index": 17,
                    "mute": False,
                    "volume": {"front-left": {"value_percent": "65%"}, "front-right": {"value_percent": "65%"}},
                    "properties": {"application.name": "Firefox", "media.name": "YouTube"},
                }
            ],
            "cards": [
                {
                    "name": "bluez_card.AA_BB_CC_DD_EE_FF",
                    "active_profile": "a2dp-sink",
                    "properties": {"device.description": "Sony Headphones"},
                    "profiles": {
                        "a2dp-sink": {"available": True},
                        "headset-head-unit-msbc": {"available": True},
                    },
                }
            ],
            "modules": [],
        }
        with open(state_path, "w") as f:
            json.dump(init_state, f)

        pactl_path = os.path.join(bindir, "pactl")
        with open(pactl_path, "w") as f:
            f.write(f"""#!{sys.executable}
import json, sys

STATE = {state_path!r}
CALLS = {calls_path!r}
args = sys.argv[1:]
with open(CALLS, "a") as lf:
    lf.write(" ".join(args) + "\\n")
st = json.load(open(STATE))

if args == ["get-default-sink"]:
    print(st["default_sink"])
elif args == ["-f", "json", "list", "sinks"]:
    print(json.dumps(st["sinks"]))
elif args == ["-f", "json", "list", "sink-inputs"]:
    print(json.dumps(st["sink_inputs"]))
elif args == ["-f", "json", "list", "cards"]:
    print(json.dumps(st["cards"]))
elif args == ["-f", "json", "list", "modules"]:
    print(json.dumps(st["modules"]))
elif args == ["list", "short", "modules"]:
    for m in st["modules"]:
        print(f"{{m['index']}}\\tmodule-remap-sink\\t{{m['argument']}}")
elif len(args) >= 3 and args[0] == "set-sink-volume":
    # As the real pactl: one value, or exactly one per channel.
    name, vals = args[1], args[2:]
    for s in st["sinks"]:
        if s["name"] == name:
            chans = list(s["volume"])
            if len(vals) not in (1, len(chans)):
                sys.exit(1)
            for c, v in zip(chans, vals * len(chans) if len(vals) == 1 else vals):
                s["volume"][c]["value_percent"] = v
    json.dump(st, open(STATE, "w"))
elif len(args) == 3 and args[0] == "set-sink-input-mute":
    for si in st["sink_inputs"]:
        if str(si["index"]) == args[1]:
            si["mute"] = not si["mute"]
    json.dump(st, open(STATE, "w"))
elif len(args) == 3 and args[0] == "set-sink-input-volume":
    for si in st["sink_inputs"]:
        if str(si["index"]) == args[1]:
            cur = int(si["volume"]["front-left"]["value_percent"].rstrip("%"))
            delta = int(args[2].rstrip("%"))
            nxt = f"{{max(0, cur + delta)}}%"
            si["volume"]["front-left"]["value_percent"] = nxt
            si["volume"]["front-right"]["value_percent"] = nxt
    json.dump(st, open(STATE, "w"))
elif len(args) == 3 and args[0] == "set-card-profile":
    for c in st["cards"]:
        if c["name"] == args[1]:
            c["active_profile"] = args[2]
    json.dump(st, open(STATE, "w"))
elif len(args) >= 2 and args[0] == "load-module" and args[1] == "module-remap-sink":
    st["modules"].append({{"index": 99, "argument": " ".join(args[2:])}})
    st["sinks"].append({{"name": "sona_mono", "description": "Mono Audio", "mute": False, "volume": {{"front-left": {{"value_percent": "80%"}}, "front-right": {{"value_percent": "80%"}}}}}})
    json.dump(st, open(STATE, "w"))
    print("99")
elif len(args) == 2 and args[0] == "unload-module":
    st["modules"] = [m for m in st["modules"] if str(m["index"]) != args[1]]
    st["sinks"] = [s for s in st["sinks"] if s["name"] != "sona_mono"]
    json.dump(st, open(STATE, "w"))
elif len(args) == 2 and args[0] == "set-default-sink":
    st["default_sink"] = args[1]
    json.dump(st, open(STATE, "w"))
""")
        os.chmod(pactl_path, os.stat(pactl_path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        os.environ["PATH"] = f"{bindir}:{os.environ.get('PATH', '')}"
        os.environ["HOME"] = os.path.join(scratch, "home")
        os.makedirs(os.environ["HOME"])

        # Load sona module (bypassing GTK main)
        loader = importlib.machinery.SourceFileLoader("sona_sh_mod", os.path.join(sona_dir, "sona-tools", "sona"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        mod.SOUND_HELPERS_STATE = os.path.join(scratch, "sound-helpers.json")

        # Prove our stand-in pactl is used
        check(shutil.which("pactl") == pactl_path, "stand-in pactl is first on PATH")

        # 1. Microphone WAV analysis: silent, quiet, good, distorting
        for label, amp, want in (
            ("silent", 0, "silent"),
            ("quiet", 1200, "quiet"),
            ("good", 14000, "good"),
            ("distorting", 38000, "distorting"),
        ):
            wp = os.path.join(scratch, f"{label}.wav")
            write_wav(wp, amp)
            got_kind, got_msg = mod.analyze_mic_wav(wp)
            check(got_kind == want and bool(got_msg), f"mic check classifies {label}: {got_kind} ({got_msg})")

        # 2. Per-app streams + volume/mute
        streams = mod.sound_app_streams()
        check(streams == [("17", "Firefox: YouTube", 65, False)], f"lists active app streams: {streams}")
        mod.sound_app_volume("17", "+5%")
        mod.sound_app_volume("17", "toggle")
        streams2 = mod.sound_app_streams()
        check(streams2 == [("17", "Firefox: YouTube", 70, True)], f"updates per-app volume and mute: {streams2}")

        # 3. Left-right balance
        check(mod.sound_sink_balances() == {}, "centered sink reports no uneven balance")
        msg_l = mod.set_sink_balance("alsa_output.speakers", "left")
        check("left 80 percent, right 70 percent" in msg_l, f"shift balance left: {msg_l}")
        bals = mod.sound_sink_balances()
        check(bals.get("alsa_output.speakers") == "balance left 80% right 70%", f"balance reported in list: {bals}")
        msg_c = mod.set_sink_balance("alsa_output.speakers", "center")
        check("centered at 80 percent" in msg_c and mod.sound_sink_balances() == {}, f"center balance: {msg_c}")
        msg_c2 = mod.set_sink_balance("alsa_output.speakers", "center")
        check("centered at 80 percent" in msg_c2, f"center again still answers: {msg_c2}")
        # A 5.1 output: one value per channel, centre and bass left alone.
        msg_51 = mod.set_sink_balance("alsa_output.surround51", "left")
        vol51 = {c: v["value_percent"] for c, v in json.load(open(state_path))["sinks"][1]["volume"].items()}
        check("left 50 percent, right 40 percent" in msg_51 and vol51 == {
            "front-left": "50%", "front-right": "40%", "rear-left": "50%",
            "rear-right": "40%", "front-center": "50%", "lfe": "50%"},
            f"5.1 balance sets every channel: {msg_51} {vol51}")
        # A pactl that fails: said, not reported as done.
        real_run_quick = mod.run_quick
        mod.run_quick = lambda cmd: False
        msg_fail = mod.set_sink_balance("alsa_output.speakers", "left")
        mod.run_quick = real_run_quick
        check("could not be changed" in msg_fail, f"failed balance change is reported: {msg_fail}")

        # 4. Bluetooth music vs call mode
        cards = mod.bluetooth_audio_cards()
        check(len(cards) == 1 and cards[0]["mode"] == "music" and cards[0]["call_profile"] == "headset-head-unit-msbc",
              f"detects Bluetooth headset card and profiles: {cards}")
        msg_call = mod.set_bluetooth_audio_mode(cards[0]["name"], "call")
        check("call mode" in msg_call and mod.bluetooth_audio_cards()[0]["mode"] == "call",
              f"switches Bluetooth headset to call mode: {msg_call}")
        msg_music = mod.set_bluetooth_audio_mode(cards[0]["name"], "music")
        check("music mode" in msg_music and mod.bluetooth_audio_cards()[0]["mode"] == "music",
              f"switches Bluetooth headset back to music mode: {msg_music}")

        # 5. Mono audio toggle
        check(not mod.mono_audio_on(), "mono audio starts off")
        msg_on = mod.set_mono_audio(True)
        check("Mono audio is on" in msg_on and mod.mono_audio_on(), f"turns mono audio on: {msg_on}")
        msg_off = mod.set_mono_audio(False)
        check("Mono audio is off" in msg_off and not mod.mono_audio_on(), f"turns mono audio off and restores stereo: {msg_off}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if failures:
        print(f"\n{len(failures)} failed")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

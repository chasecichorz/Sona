#!/usr/bin/env python3
"""sona-sound: speakers and headphones behind another setting of a sound
card, a stuck headphone socket, and following unplugged headphones.

The machines are acted out by a stand-in pactl and amixer in a scratch
folder; real sound is never touched. Usage: sound-outputs-test.py ROOT

1. A laptop like the Acer Nitro ANV15-52 (December 20, 2026): its card
   keeps the headphones and the speakers in two settings (UCM profiles),
   and its headphone socket always says "plugged in". Its speakers must be
   offered, choosing them must turn their setting on and the card's
   auto-mute off, and choosing the headphones again turns it back on.
2. The same laptop with a socket that works: pulling the headphones out
   must move the sound to the speakers (sona-sound watch), and say so.
3. A laptop whose one output has both sockets (no UCM): both are offered.
4. A desktop like Chase's: digital and pro-audio settings and unplugged
   sockets must not add anything, and the names stay what they were, so a
   choice made before still counts.
5. sona-sound watch ends with the desktop that started it, and its
   "pactl subscribe" ends with it: asked to stop, killed, or left behind by
   its desktop. Until December 24, 2026 that pactl stayed after a log out,
   kept the person's sound server and the sound card, and the login screen
   was silent after them.
"""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

# The check of watch waits for real; the other checks make sona-sound's
# sleeps (time.sleep, the same module) do nothing.
REAL_SLEEP = time.sleep

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUND = os.path.join(ROOT, "sona-tools", "sona-sound")
FAILED = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILED.append(what)


# The stand-in pactl. Its machine is in $FAKE_SOUND (JSON): cards, each
# with profiles (name -> {priority, available, sinks: [{name, description,
# ports}]}), ports (name -> {description, type, availability, profiles}),
# active_profile and alsa number; "default" (a sink name); "calls".
PACTL = r'''#!PYTHON
import json, os, sys
args = sys.argv[1:]
if args == ["subscribe"]:
    # Like the real one, it runs until it is ended. It notes who it is.
    import time
    with open(os.environ.get("FAKE_SUBSCRIBE", os.devnull), "a") as f:
        f.write(f"{os.getpid()}\n")
    time.sleep(600)
    sys.exit(0)
path = os.environ["FAKE_SOUND"]
m = json.load(open(path))
m["calls"].append(args)

def sinks():
    found = []
    for name, c in m["cards"].items():
        for s in c["profiles"][c["active_profile"]].get("sinks", []):
            ports = [dict(c["ports"][p], name=p) for p in s["ports"]]
            active = m.get("active_port", {}).get(s["name"]) or s["ports"][0]
            found.append({"name": s["name"], "description": s["description"],
                          "flags": ["HARDWARE"], "properties": {"device.name": name},
                          "ports": ports, "active_port": active})
    return found

def cards():
    return [{"name": n, "active_profile": c["active_profile"],
             "properties": {"device.description": c["description"],
                            "api.alsa.card": str(c["alsa"])},
             "profiles": {p: {"priority": v["priority"], "available": v["available"],
                              "sinks": len(v.get("sinks", []))} for p, v in c["profiles"].items()},
             "ports": c["ports"]} for n, c in m["cards"].items()]

out = ""
if args[:2] == ["-f", "json"] and args[2:4] == ["list", "sinks"]:
    out = json.dumps(sinks())
elif args[:2] == ["-f", "json"] and args[2:4] == ["list", "cards"]:
    out = json.dumps(cards())
elif args == ["get-default-sink"]:
    names = [s["name"] for s in sinks()]
    out = m["default"] if m["default"] in names else (names[0] if names else "")
elif args[:1] == ["set-default-sink"]:
    m["default"] = args[1]
elif args[:1] == ["get-sink-volume"]:
    out = "Volume: front-left: 65536 / 100% / 0.00 dB"
elif args[:1] == ["set-card-profile"]:
    c = m["cards"][args[1]]
    c["active_profile"] = args[2]
    first = (c["profiles"][args[2]].get("sinks") or [{}])[0].get("name")
    if first:
        m["default"] = first      # as WirePlumber does
elif args[:1] == ["set-sink-port"]:
    m.setdefault("active_port", {})[args[1]] = args[2]
json.dump(m, open(path, "w"))
print(out)
'''

AMIXER = r'''#!PYTHON
import json, os, sys
path = os.environ["FAKE_SOUND"]
m = json.load(open(path))
args = sys.argv[1:]
m["calls"].append(["amixer"] + args)
number = args[args.index("-c") + 1]
card = next(c for c in m["cards"].values() if str(c["alsa"]) == number)
if "sget" in args:
    if "automute" in card:
        print("Simple mixer control 'Auto-Mute Mode',0\n  Items: 'Disabled' 'Enabled'\n"
              "  Item0: '%s'" % ("Enabled" if card["automute"] else "Disabled"))
elif "sset" in args:
    card["automute"] = args[-1] == "Enabled"
json.dump(m, open(path, "w"))
'''

SILENT = "#!/bin/sh\nexit 0\n"
# The stand-in loginctl: the session's state is in $FAKE_SESSION_STATE.
LOGINCTL = '#!/bin/sh\ncat "$FAKE_SESSION_STATE" 2>/dev/null || echo active\n'
SPD_SAY = '#!/bin/sh\necho "$@" >> "$FAKE_SAID"\n'


def acer(stuck=True):
    """Acer Nitro ANV15-52: UCM keeps headphones and speakers apart."""
    hp_sink = {"name": "alsa_output.acer.HiFi__Headphones__sink", "description": "Raptor Lake Headphones",
               "ports": ["[Out] Headphones"]}
    sp_sink = {"name": "alsa_output.acer.HiFi__Speaker__sink", "description": "Raptor Lake Speaker",
               "ports": ["[Out] Speaker"]}
    hdmi = {"name": "alsa_output.acer.HiFi__HDMI1__sink", "description": "Raptor Lake HDMI 1",
            "ports": ["[Out] HDMI1"]}
    hp_profile = "HiFi (HDMI1, HDMI2, HDMI3, Headphones, Mic1, Mic2)"
    sp_profile = "HiFi (HDMI1, HDMI2, HDMI3, Mic1, Mic2, Speaker)"
    return {"default": hp_sink["name"], "calls": [], "cards": {
        "alsa_card.acer": {
            "description": "Raptor Lake-P/U/H cAVS", "alsa": 1, "automute": True,
            "active_profile": hp_profile,
            "profiles": {"off": {"priority": 0, "available": True},
                         "pro-audio": {"priority": 1, "available": True,
                                       "sinks": [{"name": "pro", "description": "Pro",
                                                  "ports": ["[Out] Speaker"]}]},
                         hp_profile: {"priority": 10300, "available": True, "sinks": [hp_sink, hdmi]},
                         sp_profile: {"priority": 10200, "available": True, "sinks": [sp_sink, hdmi]}},
            "ports": {"[Out] Headphones": {"description": "Headphones", "type": "Headphones",
                                           "availability": "available" if stuck else "not available",
                                           "profiles": [hp_profile]},
                      "[Out] Speaker": {"description": "Speaker", "type": "Speaker",
                                        "availability": "availability unknown",
                                        "profiles": [sp_profile, "pro-audio"]},
                      "[Out] HDMI1": {"description": "HDMI 1", "type": "HDMI",
                                      "availability": "not available",
                                      "profiles": [hp_profile, sp_profile]},
                      "[In] Mic1": {"description": "Microphone", "type": "Mic",
                                    "availability": "availability unknown",
                                    "profiles": [hp_profile, sp_profile]}}}}}


def one_output_laptop():
    sink = {"name": "alsa_output.pci.analog-stereo", "description": "Built-in Audio Analog Stereo",
            "ports": ["analog-output-speaker", "analog-output-headphones"]}
    return {"default": sink["name"], "calls": [],
            "active_port": {sink["name"]: "analog-output-headphones"}, "cards": {
        "alsa_card.pci": {
            "description": "Built-in Audio", "alsa": 0, "automute": True,
            "active_profile": "output:analog-stereo",
            "profiles": {"output:analog-stereo": {"priority": 6500, "available": True, "sinks": [sink]}},
            "ports": {"analog-output-speaker": {"description": "Speakers", "type": "Speaker",
                                                "availability": "availability unknown",
                                                "profiles": ["output:analog-stereo"]},
                      "analog-output-headphones": {"description": "Headphones", "type": "Headphones",
                                                   "availability": "available",
                                                   "profiles": ["output:analog-stereo"]}}}}}


def desktop():
    """Like Chase's desktop: a USB headset, HDMI, and an onboard card
    whose analog sockets are unplugged and which is on its digital output."""
    a50 = {"name": "alsa_output.usb-A50.analog-stereo", "description": "A50 Analog Stereo",
           "ports": ["analog-output"]}
    spdif = {"name": "alsa_output.pci-80.iec958-stereo", "description": "ACE Digital Stereo",
             "ports": ["iec958-stereo-output"]}
    analog = {"name": "alsa_output.pci-80.analog-stereo", "description": "ACE Analog Stereo",
              "ports": ["analog-output-lineout", "analog-output-headphones"]}
    return {"default": a50["name"], "calls": [], "cards": {
        "alsa_card.usb-A50": {
            "description": "A50", "alsa": 2, "active_profile": "output:analog-stereo",
            "profiles": {"output:analog-stereo": {"priority": 6500, "available": True, "sinks": [a50]},
                         "output:iec958-stereo": {"priority": 5500, "available": True,
                                                  "sinks": [{"name": "a50-spdif", "description": "x",
                                                             "ports": ["iec958-stereo-output"]}]},
                         "pro-audio": {"priority": 1, "available": True}},
            "ports": {"analog-output": {"description": "Analog Output", "type": "Analog",
                                        "availability": "availability unknown",
                                        "profiles": ["output:analog-stereo"]},
                      "iec958-stereo-output": {"description": "Digital Output (S/PDIF)", "type": "SPDIF",
                                               "availability": "availability unknown",
                                               "profiles": ["output:iec958-stereo"]}}},
        "alsa_card.pci-80": {
            "description": "800 Series ACE", "alsa": 3, "automute": True,
            "active_profile": "output:iec958-stereo",
            "profiles": {"output:analog-stereo": {"priority": 6500, "available": False, "sinks": [analog]},
                         "output:iec958-stereo": {"priority": 5500, "available": True, "sinks": [spdif]},
                         "pro-audio": {"priority": 1, "available": True}},
            "ports": {"analog-output-lineout": {"description": "Line Out", "type": "Line",
                                                "availability": "not available",
                                                "profiles": ["output:analog-stereo"]},
                      "analog-output-headphones": {"description": "Headphones", "type": "Headphones",
                                                   "availability": "not available",
                                                   "profiles": ["output:analog-stereo"]},
                      "iec958-stereo-output": {"description": "Digital Output (S/PDIF)", "type": "SPDIF",
                                               "availability": "availability unknown",
                                               "profiles": ["output:iec958-stereo"]}}}}}


def main():
    scratch = tempfile.mkdtemp(prefix="sona-sound-outputs-")
    try:
        run(scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if FAILED:
        print(f"{len(FAILED)} failed")
        return 1
    print("all passed")
    return 0


def run(scratch):
    bindir = os.path.join(scratch, "bin")
    os.makedirs(bindir)
    for name, text in (("pactl", PACTL), ("amixer", AMIXER), ("spd-say", SPD_SAY),
                       ("paplay", SILENT), ("pw-metadata", SILENT), ("loginctl", LOGINCTL)):
        path = os.path.join(bindir, name)
        with open(path, "w") as f:
            f.write(text.replace("#!PYTHON", "#!" + sys.executable))
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    machine = os.path.join(scratch, "machine.json")
    said = os.path.join(scratch, "said.txt")
    home = os.path.join(scratch, "home")
    os.makedirs(home)
    os.environ.update(PATH=bindir + os.pathsep + os.environ.get("PATH", ""), HOME=home,
                      FAKE_SOUND=machine, FAKE_SAID=said,
                      XDG_RUNTIME_DIR=scratch, XDG_CONFIG_HOME=os.path.join(home, ".config"))
    for name in ("pactl", "amixer", "spd-say", "paplay", "pw-metadata", "loginctl"):
        check(shutil.which(name) == os.path.join(bindir, name), f"stand-in {name} is the one found")
    if FAILED:
        return

    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("sona_sound", SOUND)
    spec = importlib.util.spec_from_loader("sona_sound", loader)
    snd = importlib.util.module_from_spec(spec)
    loader.exec_module(snd)
    snd.STATE = os.path.join(home, ".config", "sona", "sound.json")
    snd.time.sleep = lambda seconds: None

    def load(m):
        with open(machine, "w") as f:
            json.dump(m, f)
        if os.path.exists(snd.STATE):
            os.remove(snd.STATE)
        open(said, "w").close()

    def now():
        with open(machine) as f:
            return json.load(f)

    def spoken():
        with open(said) as f:
            return f.read()

    # 1. The Acer, stuck socket.
    load(acer(stuck=True))
    found = snd.outputs()
    names = [o["name"] for o in found]
    check("alsa_card.acer#[Out] Speaker" in names,
          "the speakers behind the card's other setting are offered")
    check(all(o["card"] != "alsa_card.acer" or "#" in o["name"] for o in found),
          "the card's outputs are named after their socket")
    check(not any(o.get("profile") == "pro-audio" for o in found), "pro-audio is never offered")
    speaker = next(o for o in found if o["name"] == "alsa_card.acer#[Out] Speaker")
    sink = snd.use_output(speaker)
    m = now()
    check(m["cards"]["alsa_card.acer"]["active_profile"].endswith("Speaker)"),
          "choosing the speakers turns on the setting with the speakers")
    check(sink == "alsa_output.acer.HiFi__Speaker__sink" and m["default"] == sink,
          "the speakers are the output in use")
    check(m["cards"]["alsa_card.acer"]["automute"] is False,
          "the card's auto-mute is off, as the socket says headphones are plugged in")
    check(snd.load_state().get("auto_mute_off") == ["alsa_card.acer"],
          "Sona remembers it turned auto-mute off")
    names_after = [o["name"] for o in snd.outputs()]
    check(names_after == names, "the choices keep their names and order when the setting changes")
    check([o["description"] for o in snd.outputs()] == [o["description"] for o in found],
          "and they are said the same way")
    check(snd.current_name() == "alsa_card.acer#[Out] Speaker", "the speakers are known as in use")
    # Control+Alt+S from the speakers goes round to the headphones.
    hp = next(o for o in snd.outputs() if o["name"] == "alsa_card.acer#[Out] Headphones")
    snd.use_output(hp)
    m = now()
    check(m["cards"]["alsa_card.acer"]["active_profile"].endswith("Mic2)"),
          "choosing the headphones turns their setting on again")
    check(m["cards"]["alsa_card.acer"]["automute"] is True and not snd.load_state().get("auto_mute_off"),
          "auto-mute comes back with the headphones")
    # next_output goes through every choice and says each.
    load(acer(stuck=True))
    count = len(snd.outputs())
    for _ in range(count):
        snd.next_output()
    check(snd.current_name() == "alsa_card.acer#[Out] Headphones",
          "Control+Alt+S comes round to where it started")
    check("Speaker" in spoken(), "Control+Alt+S says the speakers' name")
    # At login, auto-mute is turned off again where Sona turned it off.
    load(acer(stuck=True))
    snd.save_state({"auto_mute_off": ["alsa_card.acer"]})
    snd.keep_auto_mute_off()
    check(now()["cards"]["alsa_card.acer"]["automute"] is False, "auto-mute stays off after a restart")
    # Nobody answers the chooser: back on the headphones' setting.
    load(acer(stuck=True))
    before = snd.current_output()
    snd.use_output(next(o for o in snd.outputs() if o["port"] == "[Out] Speaker"))
    snd.leave_as_it_was(before, "")
    check(now()["cards"]["alsa_card.acer"]["active_profile"].endswith("Mic2)")
          and now()["default"] == "alsa_output.acer.HiFi__Headphones__sink",
          "leaving the sound as it was turns the first setting back on")
    # The stuck socket never says unplugged: watch does nothing.
    load(acer(stuck=True))
    snd.follow_unplugged({})
    check(not any(c[:1] == ["set-card-profile"] for c in now()["calls"]),
          "watch leaves plugged-in headphones alone")

    # 2. The Acer with a working socket, headphones pulled out.
    load(acer(stuck=False))
    snd.follow_unplugged({})
    m = now()
    check(m["default"] == "alsa_output.acer.HiFi__Speaker__sink",
          "unplugged headphones: the sound goes to the speakers")
    check("unplugged" in spoken() and "Speaker" in spoken(), "and it is said")
    check(m["cards"]["alsa_card.acer"]["automute"] is True,
          "auto-mute is left alone when the socket says unplugged")
    load(acer(stuck=False))
    snd.save_state({"follow": False})
    snd.follow_unplugged({})
    check(now()["default"] == "alsa_output.acer.HiFi__Headphones__sink",
          "sona-sound follow off: watch does nothing")
    load(acer(stuck=False))
    with open(snd.choosing_file(), "w") as f:
        f.write(str(os.getpid()))
    snd.follow_unplugged({})
    os.remove(snd.choosing_file())
    check(now()["default"] == "alsa_output.acer.HiFi__Headphones__sink",
          "watch waits while the chooser goes through the outputs")
    load(acer(stuck=False))
    tried = {}
    snd.follow_unplugged(tried)
    m = now()
    m["cards"]["alsa_card.acer"]["active_profile"] = "HiFi (HDMI1, HDMI2, HDMI3, Headphones, Mic1, Mic2)"
    m["default"] = "alsa_output.acer.HiFi__Headphones__sink"
    m["calls"] = []
    with open(machine, "w") as f:
        json.dump(m, f)
    snd.follow_unplugged(tried)
    check(not any(c[:1] == ["set-card-profile"] for c in now()["calls"]),
          "watch does not try the same output again at once")

    # 3. One output with both sockets.
    load(one_output_laptop())
    found = snd.outputs()
    check([o["name"] for o in found] == ["alsa_card.pci#analog-output-headphones",
                                         "alsa_card.pci#analog-output-speaker"],
          "an output with speakers and headphones gives a choice for each")
    snd.use_output(found[1])
    m = now()
    check(m.get("active_port", {}).get("alsa_output.pci.analog-stereo") == "analog-output-speaker",
          "choosing the speakers picks their socket")
    check(m["cards"]["alsa_card.pci"]["automute"] is False, "and turns the stuck auto-mute off")

    # 4. The desktop: nothing new, names as before.
    load(desktop())
    found = snd.outputs()
    check([o["name"] for o in found] == ["alsa_output.usb-A50.analog-stereo",
                                         "alsa_output.pci-80.iec958-stereo"],
          "a desktop gets no new choices, and the outputs keep their names")
    snd.save_state({"chosen": "alsa_output.usb-A50.analog-stereo",
                    "seen": ["alsa_output.usb-A50.analog-stereo", "alsa_output.pci-80.iec958-stereo"]})
    check(snd.should_ask(found) is False, "a choice made before still counts: no question at login")
    snd.follow_unplugged({})
    check(not any(c[:1] in (["set-card-profile"], ["set-default-sink"]) for c in now()["calls"]),
          "watch changes nothing on the desktop")
    # The Acer's choice made before this change (a sink's name) still counts.
    load(acer(stuck=True))
    snd.save_state({"chosen": "alsa_output.acer.HiFi__Headphones__sink",
                    "seen": ["alsa_output.acer.HiFi__Headphones__sink",
                             "alsa_output.acer.HiFi__HDMI1__sink"]})
    check(snd.should_ask(snd.outputs()) is True,
          "the Acer's speakers are new: the chooser asks once at login")
    snd.remember()
    check(snd.should_ask(snd.outputs()) is False, "and not again after that")

    # 5. watch ends with its desktop, and so does its pactl subscribe.
    watch_ends(scratch, load, acer)


def gone(pid):
    """Whether a process has ended (a zombie waiting for init counts)."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] in ("Z", "X")
    except (OSError, IndexError):
        return True


def end(pid, mark):
    """Stop what a failed check left running: only if it is still there
    and is one of this check's own (its command line has mark in it)."""
    import signal
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            line = f.read().decode("utf-8", "replace")
    except OSError:
        return
    if mark in line and not gone(pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def wait_for(test, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if test():
            return True
        REAL_SLEEP(0.1)
    return test()


def watch_ends(scratch, load, acer):
    import signal
    time.sleep = REAL_SLEEP
    pids = os.path.join(scratch, "subscribe.pids")
    state = os.path.join(scratch, "session-state")
    stand_in = os.path.join(scratch, "bin", "pactl")
    os.environ.update(FAKE_SUBSCRIBE=pids, FAKE_SESSION_STATE=state, XDG_SESSION_ID="7")

    def subscriber():
        with open(pids) as f:
            found = f.read().split()
        return int(found[-1]) if found else None

    def start():
        load(acer(stuck=False))
        open(pids, "w").close()
        with open(state, "w") as f:
            f.write("active\n")
        w = subprocess.Popen([sys.executable, SOUND, "watch"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        running = wait_for(lambda: subscriber() is not None, 15)
        check(running, "watch runs pactl subscribe")
        if not running:
            w.kill()
            w.wait()
            return None, None
        return w, subscriber()

    for how in ("asked to stop (the desktop ends)", "killed",
                "left behind by its session (logind says closing)"):
        w, pid = start()
        if not w:
            return
        if how == "killed":
            w.kill()
        elif how.startswith("asked"):
            w.send_signal(signal.SIGTERM)
        else:
            with open(state, "w") as f:
                f.write("closing\n")
        try:
            w.wait(timeout=25)
            check(True, f"watch {how}: it ends")
        except subprocess.TimeoutExpired:
            check(False, f"watch {how}: it ends")
            w.kill()
            w.wait()
        check(wait_for(lambda: gone(pid), 10), f"watch {how}: its pactl subscribe ends too")
        end(pid, stand_in)

    # And it keeps running while its session does.
    w, pid = start()
    if w:
        REAL_SLEEP(12)
        check(w.poll() is None and not gone(pid), "watch keeps running while its session is active")
        w.send_signal(signal.SIGTERM)
        try:
            w.wait(timeout=10)
        except subprocess.TimeoutExpired:
            w.kill()
            w.wait()
        wait_for(lambda: gone(pid), 10)
        end(pid, stand_in)


if __name__ == "__main__":
    sys.exit(main())

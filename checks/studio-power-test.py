#!/usr/bin/env python3
"""checks/studio-power-test.py: Sona Studio's things for power users, with
no window and no engine (Python only; part of the programs check):

    - keys.py: keys as written and as pressed, the person's own keys over
      the commands' own, which command a key is in which place, clashes,
      the keys the screen reader, the Sona desktop and the window keep;
    - macros.py: recording, the file, editing steps, one undo for all;
    - the undo history (song.py): its steps and going to any of them;
    - verbosity.py: the three levels and their words;
    - scripts.py and scriptapi.py: the examples, a script's changes as one
      step, errors and a script that never ends changing nothing;
    - surface.py: Mackie Control read and answered, with a made-up host;
    - controls.knob_kind: endless knobs told from those that turn to a place;
    - MPE on a track: undone, kept in the song file, told to the engine.

    python3 checks/studio-power-test.py SONA
"""

import json
import os
import sys
import tempfile
import textwrap

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


SONA = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(SONA, "sona-studio"))
scratch = tempfile.mkdtemp(prefix="studio-power-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(scratch, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(scratch, "data")
os.environ["HOME"] = scratch

from sonastudio import commands, controls, keys, loops, macros, parts, scripts, surface, verbosity  # noqa: E402
from sonastudio.song import Song  # noqa: E402

# ----- keys as words -----
check(keys.canonical("shift+control+v") == "Control+Shift+V", "a key in any order is written Control, Alt, Shift")
check(keys.parse("Alt+Shift+Left") == (frozenset({"Alt", "Shift"}), "Left"), "a key is read")
check(keys.parse("Control+") is None and keys.parse("Hyper+K") is None, "  what is not a key is not read")
check(keys.expand("Control+1 to Control+9") == [f"Control+{n}" for n in range(1, 10)], "a range is its keys")
pressed = {
    ("v", True, True, False): "Control+Shift+V", ("V", True, True, False): "Control+Shift+V",
    ("less", False, True, False): "Shift+Comma", ("plus", False, True, False): "Plus",
    ("Page_Down", False, False, False): "Page Down", ("bracketleft", False, False, False): "[",
    ("ISO_Left_Tab", False, True, False): "Shift+Tab", ("KP_End", False, False, False): "Numpad End",
    ("Return", False, False, False): "Enter", ("F10", False, True, False): "Shift+F10",
    ("m", False, True, True): "Alt+Shift+M", ("z", True, False, True): "Control+Alt+Z",
}
wrong = {k: keys.from_event(*k) for k, v in pressed.items() if keys.from_event(*k) != v}
check(not wrong, f"keys pressed are written as the guide writes them: {wrong or 'all'}")
check(keys.from_event("Shift_L", False, True) is None and keys.from_event("Control_R", True) is None,
      "  a modifier pressed alone is no key")
# Every command's key, as GTK would give it when pressed, is read back as written.
unread = []
for c in commands.everything():
    for k in c.keys:
        for single in keys.expand(k):
            if keys.canonical(single) != single and single not in ("Control+Y",):
                unread.append(single)
check(not unread, f"every command's key is written as keys.py writes keys: {unread or 'all'}")

# ----- whose a key is -----
k = keys.Keys(os.path.join(scratch, "keys.json"))
every = commands.everything()
mute = commands.BY_ID["mute"]
check(k.command_for("M", "Song", every).id == "mute" and k.command_for("M", "", every) is None,
      "M is Mute in Song, and nothing elsewhere")
check(k.command_for("P", "Song", every).id == "sound-settings" and k.command_for("P", "Loops", every).id == "preview",
      "P is the sound's settings in Song and previews in Loops")
check(k.command_for("Equal", "", every).id == "faster", "the = key is Plus (tempo faster), as the window takes it")
check(k.command_for("Control+5", "", every).id == "marker-number", "Control+5 is one of the range Control+1 to 9")
check(k.what_to_do("M", "Song", every) is None, "nothing changed: the window does with every key what it always did")
k.set(mute, ["Control+Shift+K"])
check(k.keys_of(mute) == ("Control+Shift+K",) and k.changed("mute"), "Mute is given Control+Shift+K")
check(k.what_to_do("Control+Shift+K", "Song", every) == ("run", mute), "  that key now does Mute, in Song")
check(k.what_to_do("Control+Shift+K", "Loops", every) is None, "  and nothing in Loops (Mute works in Song)")
check(k.what_to_do("M", "Song", every) == ("free", mute), "  M does nothing now: it is said where Mute went")
check(k.what_to_do("S", "Song", every) is None, "  S is still Solo, as the window always did it")
solo = commands.BY_ID["solo"]
check([c.id for c in k.clashes("Control+Shift+K", solo, every)] == ["mute"],
      "giving Control+Shift+K to Solo clashes with Mute (both in Song)")
check(not k.clashes("Control+Shift+K", commands.BY_ID["preview"], every),
      "  not with Preview, which works in Loops only")
check([c.id for c in k.clashes("Control+S", solo, every)] == ["save"], "  Control+S is Save, everywhere: a clash")
k.save()
again = keys.Keys(k.path)
check(again.mine == {"mute": ("Control+Shift+K",)}, f"kept in keys.json and read back: {again.mine}")
k.set(mute, ["M"])
check(not k.changed("mute"), "given its own key again, Mute is as it came (nothing kept)")
k.set(solo, [])
check(k.keys_of(solo) == () and k.what_to_do("S", "Song", every) == ("free", solo), "no key for Solo: S is free")
k.reset_all()
check(not k.any_changed(), "reset all")
markers = commands.BY_ID["marker-number"]
marker_keys = keys.canonical_all(markers.keys)
k.set(markers, [*markers.keys, "F6"])
check(k.take_from(markers, ["Control+5"]), "take one shortcut from the numbered markers")
k.set(mute, ["Control+5"])
k.save()
again = keys.Keys(k.path)
check(all(again.command_for(key, "Song", every) == (mute if key == "Control+5" else markers)
          for key in [*marker_keys, "F6"]), "the other eight markers and the extra shortcut survive a restart")
check(all(again.what_to_do(key, "Song", every) is None for key in marker_keys if key != "Control+5"),
      "each remaining number still goes directly to its numbered marker")
again.set(markers, marker_keys)
check(not again.changed(markers.id), "restoring all nine markers restores the original range")
faster = commands.BY_ID["faster"]
check(k.take_from(faster, ["Equal"]) and not k.keys_of(faster), "taking the equals shortcut also releases Plus")
with open(k.path, "w") as f:
    f.write("{damaged")
check(keys.Keys(k.path).mine == {}, "a damaged keys.json is no keys, not an error")
k2 = keys.Keys(os.path.join(scratch, "keys2.json"))
fake_macro = commands.Command("macro:Verse", "Macros", "Verse (2 steps)", (), "", "do", 0)
k2.set(fake_macro, ["Alt+Shift+1"])
check(k2.what_to_do("Alt+Shift+1", "Song", every + [fake_macro]) == ("run", fake_macro),
      "a macro's key works anywhere, Song too")
k2.rename("macro:Verse", "macro:Chorus")
check(k2.mine == {"macro:Chorus": ("Alt+Shift+1",)}, "  a macro renamed keeps its key")

# ----- keys that can't be given -----
desktop = keys.sxhkd_keys(textwrap.dedent(open(os.path.join(SONA, "sona-desktop.nix"), encoding="utf-8").read()
                                          .split("keys = ''", 1)[1].split("'';", 1)[0]))
check({"Control+Alt+T", "Control+Alt+N", "Alt+Shift+D", "Super+Space", "Alt+F2", "Control+Alt+K", "Print",
       "Control+Alt+Shift+S"} <= set(desktop), f"the Sona desktop's keys are read from sona-desktop.nix: {desktop}")
check(set(keys.sxhkd_keys(keys.DESKTOP_FALLBACK)) <= set(desktop) | {"Control+Alt+Shift+S"},
      "  and the copy kept for when /etc/sona/keys can't be read is among them")
cases = {"Insert": "screen reader", "Control+Insert+K": None, "Numpad 5": "screen reader",
         "Control+Alt+Left": "screen reader", "Control+Alt+N": "screen reader", "Alt+Shift+D": "Sona desktop",
         "Alt+F4": "Sona desktop", "Super+K": "Sona desktop", "Tab": "window", "Escape": "window",
         "F10": "window", "Alt+F": "window", "Alt+C": "window", "Down": "window", "Control+Shift+K": "", "Alt+Shift+1": "",
         "F6": ""}
bad = {}
for key_word, who in cases.items():
    why = keys.not_allowed(key_word, desktop)
    if who is None:
        continue
    if (who == "" and why) or (who and (not why or who not in why)):
        bad[key_word] = why
check(not bad, f"the screen reader's, the desktop's and the window's own keys can't be given; others can: {bad or 'all'}")
own = [k3 for c in every for k3 in c.keys for k3 in keys.expand(k3) if keys.not_allowed(k3, desktop)
       and not c.id.startswith("go-") and k3 not in ("Escape",)]
check(not own, f"no command of Sona Studio has a key it could not be given: {own}")

# ----- the key list and the guide with the person's keys -----
k3 = keys.Keys(os.path.join(scratch, "keys3.json"))
k3.set(commands.BY_ID["split"], ["Control+Shift+K"])
listed = commands.key_list(k3.keys_of, extra=[fake_macro])
check("Split the clip at the playhead: Control+Shift+K in Song" in listed and "Your own keys are shown" in listed
      and "Macros (Find a command, F3)" in listed and "Verse (2 steps)" in listed,
      "Shift+F1 lists the person's keys, and their macros")
check("<kbd>Control+Shift+K</kbd>" in commands.guide_html(k3.keys_of)
      and "<kbd>Control+Shift+K</kbd>" not in commands.guide_html(), "the guide's copy has them too; the guide not")

# ----- macros -----
path = os.path.join(scratch, "macros.json")
ms = macros.Macros(path)
r = macros.Recorder()
r.start()
for cid in ("louder", "find", "macro-record", "macro:Other", "script:X", "bar-next"):
    r.note(cid)
steps = r.stop()
check(steps == ["louder", "bar-next"] and not r.on,
      f"a macro keeps the commands done, not Find a command, macros or scripts: {steps}")
m = ms.add("Lift", steps)
ms.add("Second", ["go-start"])
ms.save()
ms2 = macros.Macros(path)
check([x["name"] for x in ms2.items] == ["Lift", "Second"] and ms2.get("lift")["steps"] == ["louder", "bar-next"],
      "kept in macros.json, found by name in any case")
check(ms2.move_step("Lift", 1, -1) == 0 and ms2.get("Lift")["steps"] == ["bar-next", "louder"], "a step moved up")
check(ms2.move_step("Lift", 0, -1) is None, "  not above the first")
check(ms2.insert_step("Lift", 1, "go-end") and ms2.get("Lift")["steps"] == ["bar-next", "go-end", "louder"],
      "a step added after another")
check(ms2.remove_step("Lift", 0) == "bar-next" and ms2.get("Lift")["steps"] == ["go-end", "louder"], "a step removed")
check(not ms2.rename("Lift", "Second") and ms2.rename("Lift", "Lift up"), "renamed, but not to a name taken")
check([c.id for c in ms2.as_commands()] == ["macro:Lift up", "macro:Second"]
      and ms2.as_commands()[0].label == "Lift up (2 steps)", "macros are commands for Find a command")
check(macros.step_label("louder") == "Track > Louder", "a step is said by its menu and line")
with open(path, "w") as f:
    f.write('{"format": "sona-studio-macros", "macros": [{"name": "  A  b ", "steps": ["louder", 3, "find"]}, "x"]}')
check(macros.Macros(path).items == [{"name": "A b", "steps": ["louder"]}], "a file with odd things in it: kept tidy")
song = Song()
song.paste(loops.BY_ID["drums-basic"], 0, 0)
before = len(song.undo_stack)
song.step_volume(0, 1)
song.paste(loops.BY_ID["drums-basic"], 4, 0)
song.step_volume(0, 1)
check(macros.squash_undo(song, before, "the macro Lift") and [w for w, _s in song.undo_stack][-1] == "the macro Lift"
      and len(song.undo_stack) == before + 1, "the changes of a macro are one step to undo")
song.undo()
check(len(song.tracks[0]["items"]) == 1 and not song.tracks[0].get("volume"), "  one undo takes all of them back")

# ----- the undo history -----
song = Song()
song.paste(loops.BY_ID["drums-basic"], 0, 0)
song.paste(loops.BY_ID["keys-pop-chords"], 0, 1)
song.set_tempo(120)
song.undo()
h = song.history()
check([d for _w, d in h] == [True, True, False] and len(h) == 3, f"the history: two done, one undone: {h}")
check(song.steps_to(0) == -2 and song.steps_to(3) == 1 and song.steps_to(2) == 0, "how far to each step")
check(song.set_volume(0, 7) == "Drum kit: 7 decibels louder." and song.set_volume(0, 99).endswith("12 decibels louder.")
      and song.set_volume(None, -3).startswith("The whole song"), "a volume set from a fader, within its limits")

# ----- verbosity -----
verbosity.set_level("full")
check(verbosity.level() == "full" and verbosity.cycle().startswith("Say less") and verbosity.level() == "short"
      and verbosity.cycle().startswith("Say the least") and verbosity.cycle().startswith("Say everything"),
      "Alt+Shift+V goes round: everything, less, the least")
with open(verbosity.path()) as f:
    check(json.load(f) == {"level": "full"}, "  kept for next time")
song = Song()
song.paste(loops.BY_ID["drums-basic"], 0, 0)
song.step_volume(0, 2)
t = song.tracks[0]
check(verbosity.track_line(song, t, "Basic beat", "full") == "Drum kit, 2 decibels louder: Basic beat"
      and verbosity.track_line(song, t, "Basic beat", "short") == "Drum kit: Basic beat"
      and verbosity.track_line(song, t, "Basic beat", "minimal") == "Drum kit",
      "a track's line: everything, less, the least")
check(verbosity.place("Bar 5, Chorus, Basic beat", "Bar 5", ", Chorus", at="short") == "Bar 5, Chorus"
      and verbosity.place("x", "Bar 5, beat 3", "", at="minimal") == "5, beat 3", "the playhead: less, the least")
check(verbosity.track_change("Drum kit muted.", "Drum kit", "short") == "Muted."
      and verbosity.track_change("Drum kit: 3 decibels louder.", "Drum kit", "minimal") == "3 decibels louder."
      and verbosity.track_change("Drum kit muted.", "Drum kit", "full") == "Drum kit muted.",
      "mute and volume without the track's name, when less is said")

# ----- scripts -----
song = Song()
song.paste(loops.BY_ID["drums-basic"], 0, 0, times=8)
song.paste(loops.BY_ID["keys-pop-chords"], 0, 1, times=2)
item = song.tracks[1]["items"][0]
item["loop"] = parts.from_loop(item["loop"], song.root, song.mode)
names = [n for n, _p, _own in scripts.found()]
check(names == ["Markers every 8 bars", "Part doubled an octave up"], f"the example scripts are found: {names}")
check([c.id for c in scripts.as_commands()] == ["script:Markers every 8 bars", "script:Part doubled an octave up"],
      "  and are commands for Find a command")
ex = {n: p for n, p, _own in scripts.found()}
r = scripts.run(ex["Markers every 8 bars"], song)
check(r["ok"] and r["changed"] and r["said"] == ["1 marker, every 8 bars to bar 8."] and not song.markers,
      f"a script runs on a copy: the song is not changed by running it: {r.get('said')}")
check(scripts.apply(song, r, "Markers every 8 bars") and song.markers == [{"beat": 0, "name": "Bar 1"}]
      and song.undo_stack[-1][0] == "the script Markers every 8 bars", "  what it did is put in as one step")
song.undo()
check(not song.markers, "  and one undo takes it back")
n0 = len(song.tracks[1]["items"][0]["loop"]["notes"])
r = scripts.run(ex["Part doubled an octave up"], song, playhead=0.0, track=1)
scripts.apply(song, r, "Part doubled an octave up")
notes = song.tracks[1]["items"][0]["loop"]["notes"]
check(len(notes) == 2 * n0 and notes == sorted(notes, key=lambda n: (n["beat"], n["pitch"])),
      f"the other example doubles the part's notes, kept in order: {n0} to {len(notes)}")
r = scripts.run(ex["Part doubled an octave up"], song, playhead=0.0, track=0)
check(r["ok"] and not r["changed"] and "no part at the playhead on Drum kit" in r["said"][0],
      f"  on a track with no part, it says so and changes nothing: {r['said']}")


def script(text, name="Test.py", **kw):
    p = os.path.join(scratch, name)
    with open(p, "w") as f:
        f.write(text)
    return scripts.run(p, song, **kw)


before = song.to_json()
r = script("studio.tracks[0].name = 'Beat'\nstudio.tracks[0].volume = 'loud'\n")
check(not r["ok"] and r["error"] == "line 2: A volume must be a number, not 'loud'." and song.to_json() == before,
      f"a script with an error: the line and what was wrong; the song is as it was: {r.get('error')}")
r = script("for x in\n")
check(not r["ok"] and r["error"].startswith("line 1: it is not Python as written"), f"one that is not Python: {r['error']}")
r = script("while True:\n    pass\n", timeout=2)
check(not r["ok"] and "longer than 2 seconds" in r["error"] and song.to_json() == before, "one that never ends is stopped")
r = script("import sys\nsys.exit(3)\n")
check(not r["ok"] and song.to_json() == before, f"one that quits: {r.get('error')}")
r = script("print('hello there')\nstudio.say('Done.')\n")
check(r["ok"] and not r["changed"] and r["said"] == ["Done."], "what a script prints does not get in the way")
r = script("t = studio.tracks[1]\nc = t.add_part(studio.beat_of_bar(9), 4, [(60, 0, 1), (64, 1, 1, 90)], 'New')\n"
           "studio.add_marker('Here', c.start)\nstudio.tempo = 96\nt.pan = -30\nstudio.track = 0\n"
           "studio.bar = 9\nstudio.say(f'{len(c.notes)} notes at bar {c.bar}')\n")
check(r["ok"] and r["changed"] and r["said"] == ["2 notes at bar 9"] and r["track"] == 0 and r["playhead"] == 32.0,
      f"a script adds a part, a marker, changes the tempo, the pan and where you are: {r.get('said')} {r.get('error')}")
scripts.apply(song, r, "Test")
check(song.tempo == 96 and song.tracks[1]["pan"] == -30 and song.markers[0]["name"] == "Here"
      and song.tracks[1]["items"][-1]["loop"]["name"] == "New", "  all of it is in the song")
song.undo()
r = script("studio._song.tracks[0]['items'].append({'start': 'nowhere', 'loop': {}})\n")
check(not r["ok"] and song.to_json() != {} and len(song.tracks[0]["items"]) == 8,
      f"one that damages the song (reaching inside it) changes nothing: {r.get('error')}")
folder = scripts.make_folder()
check(os.path.isfile(os.path.join(folder, "README.txt")) and folder.startswith(os.environ["XDG_DATA_HOME"]),
      "the scripts folder is made with a README")
with open(os.path.join(folder, "Markers every 8 bars.py"), "w") as f:
    f.write("# Mine instead\nstudio.say('mine')\n")
found = {n: (p, own) for n, p, own in scripts.found()}
check(found["Markers every 8 bars"][1] and scripts.about(found["Markers every 8 bars"][0]) == "Mine instead",
      "one of the person's own with an example's name is used instead of it")

# ----- a control surface (Mackie Control) -----
check(surface.decode([0xE3, 0x00, 0x40]) == {"what": "fader", "strip": 3, "value": 8192 / 16383}
      and surface.decode([0xE8, 0x7F, 0x7F])["strip"] == "master", "faders, and the master fader")
check(surface.decode([0xB0, 18, 0x43]) == {"what": "vpot", "strip": 2, "clicks": -3}
      and surface.decode([0xB0, 16, 0x02])["clicks"] == 2, "a knob: clicks one way and the other")
check(surface.decode([0x90, 17, 127]) == {"what": "button", "strip": 1, "name": "mute", "down": True}
      and surface.decode([0x90, 94, 0])["down"] is False and surface.decode([0x90, 105, 127])["what"] == "touch",
      "buttons, let go, and a touched fader")
check(surface.decode([0x90, 60, 0]) is None and surface.decode([0xC0, 3]) is None, "what is not Mackie is left")
check(surface.fader_db(1.0) == 12 and surface.fader_db(0.0) == -30 and surface.fader_db(1.0, master=True) == 6
      and abs(surface.db_fader(0) - 30 / 42) < 1e-6, "a fader's place is a volume, and back")
check(surface.short_name("Electric piano") == "Elepia " and surface.short_name("Bass") == "Bass   ",
      "a track's name in a strip's seven letters")


class Host:
    def __init__(self):
        self.song = Song()
        for _ in range(10):
            self.song.paste(loops.BY_ID["drums-basic"], 0, len(self.song.tracks), new_track=True)
        self.at = 0
        self.said, self.sent, self.did = [], [], []
        self.now_playing = False

    def tracks(self):
        return self.song.tracks

    def current(self):
        return self.at

    def select(self, i):
        self.at = i
        self.did.append(("select", i))

    def set_volume(self, i, db):
        return self.song.set_volume(i, db)

    def song_volume(self):
        return self.song.volume

    def pan_by(self, i, amount):
        from sonastudio import pan
        return pan.set_to(self.song, i, pan.of(self.song.tracks[i]) + amount)

    def pan_centre(self, i):
        from sonastudio import pan
        return pan.centre(self.song, i)

    def toggle(self, i, what):
        return self.song.toggle(i, what)

    def arm(self, i):
        self.did.append(("arm", i))
        return "armed"

    def transport(self, name):
        self.did.append(name)
        return f"did {name}"

    def playing(self):
        return self.now_playing

    def say(self, words):
        self.said.append(words)

    def send(self, message):
        self.sent.append(message)


clock = [0.0]
host = Host()
desk = surface.Surface(host, clock=lambda: clock[0])
desk.refresh(everything=True)
check([0x90, surface.MUTE, 0] in host.sent and surface.display(0, "".join(surface.short_name(t["name"])
                                                                           for t in host.song.tracks[:8])) in host.sent
      and surface.fader_message(0, round(surface.db_fader(0), 3)) in host.sent,
      "the desk is told its faders, lights and the tracks' names")
host.sent.clear()
desk.incoming([0xE0, 0x7F, 0x7F])
check(host.song.tracks[0]["volume"] == 12 and desk.due() == [], "a fader moves the volume at once; it is not said yet")
clock[0] += 1
check(desk.due() == ["Drum kit: 12 decibels louder."], "  and said once it rests")
desk.incoming([0x90, surface.MUTE + 1, 127])
check(host.song.tracks[1]["mute"] and host.said[-1].endswith("muted.") and [0x90, surface.MUTE + 1, 127] in host.sent,
      "Mute on the second strip mutes the second track, says so, and lights it")
desk.incoming([0x90, surface.SOLO + 1, 0])
check(not host.song.tracks[1]["solo"], "  a button let go does nothing")
desk.incoming([0xB0, surface.VPOT_CC + 2, 4])
clock[0] += 1
check(host.song.tracks[2].get("pan") == 20 and desk.due() == ["Drum kit 3: 20 percent right."],
      f"a knob pans its track, said when it rests: {host.song.tracks[2].get('pan')}")
desk.incoming([0x90, surface.VPOT_PUSH + 2, 127])
check(not host.song.tracks[2].get("pan"), "  pressed: back to the centre")
desk.incoming([0x90, surface.SELECT + 3, 127])
check(host.at == 3, "Select: the keyboard to that track")
desk.incoming([0x90, surface.PLAY, 127])
desk.incoming([0x90, surface.REWIND, 127])
desk.incoming([0xB0, surface.JOG_CC, 0x42])
check(host.did[-4:] == ["play", "start", "beat-previous", "beat-previous"], f"transport and the jog wheel: {host.did[-4:]}")
desk.incoming([0x90, surface.BANK_RIGHT, 127])
check(desk.bank == 8 and host.said[-1] == "Strips: tracks 9 to 10.", f"Bank right: the next eight: {host.said[-1]}")
desk.incoming([0x90, surface.MUTE, 127])
check(host.song.tracks[8]["mute"], "  and the first strip is the ninth track now")
desk.incoming([0xE7, 0x7F, 0x7F])
check(all(not t.get("volume") for t in host.song.tracks[9:]) and [0xE7, 0, 0] in host.sent,
      "a fader of a strip with no track: nothing changes, and it goes back down")
desk.incoming([0x90, surface.BANK_RIGHT, 127])
desk.incoming([0x90, surface.CHANNEL_LEFT, 127])
check(desk.bank == 8, f"Channel left: one track back ({desk.bank})")
desk.incoming([0x90, surface.TOUCH, 127])
check(host.said[-1].startswith("Drum kit 9, fader"), f"touching a fader says its track: {host.said[-1]}")
check(surface.load_device() is None, "no control surface at first")
surface.save_device("X-Touch")
check(surface.load_device() == "X-Touch", "  the one chosen is kept")

# ----- endless knobs -----
kinds = {(1, 1, 2, 1): "endless", (127, 127, 126): "endless", (65, 65, 66): "endless-64", (63, 62, 63): "endless-64",
         (40, 41, 42, 44): "", (90, 88, 85): "", (1,): "endless", (65,): "endless-64", (50,): "",
         (1, 65, 1, 1): "endless", (1, 2, 3, 4): ""}
wrong = {v: controls.knob_kind(list(v)) for v, want in kinds.items() if controls.knob_kind(list(v)) != want}
check(not wrong, f"endless knobs are told from knobs that turn to a place by what they send: {wrong or 'all'}")
song = Song()
song.new_track("lead")
said = controls.bind(song, ("track", 0), {"id": "p1", "name": "Cutoff"},
                     {"kind": "cc", "channel": 1, "number": 21, "mode": "endless"})
eng = controls.engine_bindings(song)
check(said.startswith("Endless knob 21 now turns Cutoff") and eng[0]["mode"] == "endless",
      f"an endless knob is said so and the engine is told: {said!r}")
p = os.path.join(scratch, "Endless.sona-song")
song.save(p)
check(Song.load(p).tracks[0]["controls"][0]["mode"] == "endless", "  kept in the song file")

# ----- MPE on a track -----
song = Song()
song.new_track("lead")
song.paste(loops.BY_ID["drums-basic"], 0, 1, new_track=True)
said = song.toggle_mpe(0)
check(song.tracks[0]["mpe"] and said.startswith("MPE on for Lead synth") and song.undo_stack[-1][0] == "MPE on for Lead synth",
      f"MPE on for a track, undone as a step: {said!r}")
t = song.engine_tracks(os.path.join(scratch, "drums"), None)
check(t[0].get("mpe") is True and "mpe" not in t[1], "the engine is told which track plays MPE")
p = os.path.join(scratch, "Mpe.sona-song")
song.save(p)
check(Song.load(p).tracks[0].get("mpe") is True and "mpe" not in Song.load(p).tracks[1], "kept in the song file")
song.undo()
check(not song.tracks[0].get("mpe"), "  undone")

print(f"{len(failures)} failure(s)" if failures else "all passed")
sys.exit(1 if failures else 0)

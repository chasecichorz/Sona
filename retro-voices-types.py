#!/usr/bin/env python3
"""retro-voices-types.py: gives the Retro TTS Pack's voices their own
Speech Dispatcher voice types (retro-voices.nix runs it on each engine's
NAME-generic.conf).

Speech Dispatcher chooses a generic engine's voice by type (male 1 to 3,
female 1 to 3, child male, child female), not by name, when a program
doesn't name one: Sona Manager's Speech category, spd-say -t, the default
voice. The pack calls nearly every voice MALE1, and Speech Dispatcher keeps
only the last AddVoice line of a type, so a type could only ever speak one
odd voice (SAM's Extra Terrestrial, Tiger's Zarvox).

And it found none of them at all: programs ask for
"en-US" (the computer's language), the voices are listed for "en", and
without a GenericLanguage line for "en" the generic module looks the type
up under "en-US", finds nothing and speaks the DefaultVoice for every
type. So each language the voices are listed for gets a GenericLanguage
line, which makes "en-US" find "en".

Here each engine's main voices get a type of their own, by whether the
voice is a man's, a woman's or a child's. MALE1, the type Speech
Dispatcher speaks when none is chosen, is the engine's main man's voice
(Apple Tiger's is Fred; Vicki, its own default, is FEMALE1). Every other voice keeps its line,
so programs that choose by name (Linda, Orca) still find all of them, but
those lines come first: Speech Dispatcher keeps the last line of a type, so
the chosen voices, which come after them, are the ones the types speak.

Usage: retro-voices-types.py ENGINE < pack.conf > sona.conf
"""

import re
import sys

TYPES = ["MALE1", "MALE2", "MALE3", "FEMALE1", "FEMALE2", "FEMALE3",
         "CHILD_MALE", "CHILD_FEMALE"]

APPLE = {"MALE1": "Fred", "MALE2": "Bruce", "MALE3": "Ralph",
         "FEMALE1": "Vicki", "FEMALE2": "Victoria", "FEMALE3": "Agnes",
         "CHILD_MALE": "Junior", "CHILD_FEMALE": "Princess"}

# Engine (as the pack's file is named) -> {voice type: voice name}, English.
CHOSEN = {
    "sam": {"MALE1": "Sam", "MALE2": "Stuffy Guy", "MALE3": "Extra Terrestrial",
            "FEMALE1": "Little Old Lady", "CHILD_MALE": "Little Robot",
            "CHILD_FEMALE": "Elf"},
    "stspeech": {"MALE1": "STSpeech"},
    "bestspeech": {"MALE1": "fred", "MALE2": "hary", "MALE3": "dexter",
                   "FEMALE1": "sara", "FEMALE2": "wendy", "FEMALE3": "martha",
                   "CHILD_MALE": "kit", "CHILD_FEMALE": "granny"},
    "truevoice": {"MALE1": "Peter", "MALE2": "Sidney", "MALE3": "Deep Douglas",
                  "FEMALE1": "Wanda", "FEMALE2": "Julia",
                  "CHILD_MALE": "Eager Eddie"},
    "microsoft-sapi5": {"MALE1": "Sam", "MALE2": "Mike", "FEMALE1": "Mary"},
    "sapi4": {"MALE1": "Sam", "MALE2": "Mike", "MALE3": "Male Whisper",
              "FEMALE1": "Mary", "FEMALE2": "Mary (for Telephone)",
              "FEMALE3": "Female Whisper"},
    "microsoft-speech-platform": {"MALE1": "David", "MALE2": "Mark",
                                  "FEMALE1": "Zira"},
    "tigerspeech": APPLE,
    "leopardspeech": dict(APPLE, MALE1="Alex", MALE2="Fred", MALE3="Bruce"),
    "lionspeech": dict(APPLE, MALE1="Alex", MALE2="Fred", MALE3="Bruce"),
}

LINE = re.compile(r'\s*AddVoice\s+"en"\s+"([A-Za-z0-9_]+)"\s+"([^"]+)"\s*$')


def convert(engine, text):
    chosen = CHOSEN[engine]
    by_name = {name: kind for kind, name in chosen.items()}
    found = set()
    out, others, last = [], [], []
    at = None  # where the English voice lines go: where the first one was
    for line in text.splitlines():
        m = LINE.match(line)
        if not m:
            out.append(line)
            continue
        if at is None:
            at = len(out)
        name = m.group(2)
        if name in by_name:
            found.add(name)
            last.append((TYPES.index(by_name[name]), name))
        else:
            others.append(line)
    missing = set(by_name) - found
    if missing:
        sys.exit(f"{engine}: the pack has no voice named {', '.join(sorted(missing))}")
    voices = others + [f'AddVoice "en" "{TYPES[i]}" "{name}"' for i, name in sorted(last)]
    # Every language the voices are listed for, so that "en-US" finds "en"
    # (and "fr-FR" finds "fr"). The name is only used for $LANGUAGE, which
    # the pack's commands don't take.
    langs = []
    for line in text.splitlines():
        m = re.match(r'\s*AddVoice\s+"([^"]+)"', line)
        if m and m.group(1) not in langs:
            langs.append(m.group(1))
    have = {m.group(1) for m in re.finditer(r'(?m)^\s*GenericLanguage\s+"([^"]+)"', text)}
    out[at:at] = ([f'GenericLanguage "{lang}" "{lang}" "utf-8"'
                   for lang in langs if lang not in have] + voices)
    # The voice Speech Dispatcher's default type (MALE1) speaks: the same one
    # a program asking for no voice at all gets.
    main = chosen.get("MALE1") or chosen["FEMALE1"]
    out = [f'DefaultVoice "{main}"' if ln.startswith("DefaultVoice") else ln for ln in out]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.write(convert(sys.argv[1], sys.stdin.read()))

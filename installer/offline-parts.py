#!/usr/bin/env python3
"""offline-parts.py < EXAMPLES: what the big disc must carry besides Sona's
programs, so that Sona installs from it without the internet.

offline-install.nix runs this while the disc is worked out. EXAMPLES, as JSON:

    {"pairs": [[RECIPE, RECIPE], ...], "others": [RECIPE, ...]}

Each RECIPE (a .drv file) is that of a whole Sona computer. The two of a pair
are of one kind, and their people answered every question of the installer
differently. The others show what else the installer can set up.

An installation copies most of a system from the disc, but it also makes some
of it on the new computer:

  - what NixOS wants made there, and never fetched ("allowSubstitutes" is
    false): the small files of the settings and services, and the folders in
    which all programs come together. That holds however often it was made
    before, so it does not help to have it on the disc;
  - what depends on the person's answers: the parts that differ within a pair,
    such as the languages of the C library, or the first file system. (Those
    of the others are known by the same names.)

Everything that goes into those parts has to be on the disc, down to a
compiler here and there. This prints it, as JSON: [[RECIPE, OUTPUT, PATH], ...]

Nothing here knows what those parts are. So it stays right when NixOS changes
them, which a list written by hand would not."""

import ast
import functools
import json
import os
import sys


@functools.lru_cache(None)
def read(recipe):
    """A recipe's outputs, {recipe: its outputs} of what goes into it, and
    what its builder is told."""
    with open(recipe, encoding="utf-8", errors="surrogateescape") as f:
        text = f.read()
    outputs, inputs, _, _, _, _, told = ast.literal_eval(text.removeprefix("Derive"))
    told = dict(told)
    if "__json" in told:
        told = json.loads(told["__json"])
    return {o[0]: o[1:] for o in outputs}, {i[0]: i[1] for i in inputs}, told


def name(recipe):
    """without the letters and digits that make it unique"""
    return os.path.basename(recipe)[33:].removesuffix(".drv")


def downloaded(recipe):
    """Whether its result is known before it is made, as only that of a
    download is."""
    return any(output[2] for output in read(recipe)[0].values())


def made_here(recipe):
    """Whether NixOS never fetches this."""
    return read(recipe)[2].get("allowSubstitutes", True) in (False, "")


def everything(recipe):
    """The recipes of a system, down to the first compiler."""
    seen, left = set(), [recipe]
    while left:
        one = left.pop()
        if one not in seen:
            seen.add(one)
            left += read(one)[1]
    return seen


def answered(pairs):
    """The names of the parts that depend on what the person answered. Only of
    those that could be fetched if they did not."""
    names = set()
    for one, two in pairs:
        parts = everything(one) ^ everything(two)
        packages = {name(part) for part in parts if downloaded(part)}
        if packages or not parts:
            sys.exit(f"offline-parts: {name(one)} and {name(two)} have to be of one kind, and differ "
                     "in what their people answered. They differ in "
                     + (", ".join(sorted(packages)) + ", which is downloaded." if packages else "nothing."))
        names |= {name(part) for part in parts if not made_here(part)}
    return names


def parts(systems, names):
    """{(recipe, output): path} of all that goes into what is made on the new
    computer, for these systems, and that is not made there itself."""
    needed, seen, left = {}, set(), list(systems)
    while left:
        one = left.pop()
        if one in seen:
            continue
        seen.add(one)
        for part, outputs in read(one)[1].items():
            if made_here(part) or name(part) in names:
                if downloaded(part):
                    sys.exit(f"offline-parts: each installation downloads {name(part)} itself, "
                             "so Sona can't be installed without the internet.")
                left.append(part)
            else:
                for output in outputs:
                    needed[part, output] = read(part)[0][output][0]
    return needed


def main():
    examples = json.load(sys.stdin)
    systems = [one for pair in examples["pairs"] for one in pair] + examples["others"]
    needed = parts(systems, answered(examples["pairs"]))
    json.dump(sorted([*which, path] for which, path in needed.items()), sys.stdout, indent=0)


if __name__ == "__main__":
    main()

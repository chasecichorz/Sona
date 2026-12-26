#!/usr/bin/env python3
"""offline-parts.py < COMPUTERS: what the big disc must carry besides Sona's
programs, so that Sona installs from it without the internet.

offline-install.nix runs this while the disc is worked out. COMPUTERS, as
JSON, are the recipes (.drv files) of whole Sona systems: [RECIPE, ...]. They
are those of people who answered the installer's questions differently, and
of computers with other hardware.

An installation copies most of a system from the disc, but it also makes some
of it on the new computer:

  - what NixOS wants made there, and never fetched ("allowSubstitutes" is
    false): the small files of the settings and services, and the folders in
    which all programs come together. That holds however often it was made
    before, so it does not help to have it on the disc;
  - what each computer has in a form of its own, such as the languages of the
    C library, the first file system, or the folder that Steam runs in: a part
    that two of the systems have by the same name, but not by the same recipe.
    The new computer may need yet another one.

Everything that goes into those parts has to be on the disc, down to a
compiler here and there. This prints it, as JSON: [[RECIPE, OUTPUT, PATH], ...]

Nothing here knows what those parts are. So it stays right when NixOS changes
them, which a list written by hand would not."""

import ast
import collections
import functools
import itertools
import json
import os
import sys

Recipe = collections.namedtuple("Recipe", "outputs inputs download here")


@functools.lru_cache(None)
def read(recipe):
    """What is in a recipe: {output: its path}; {recipe: its outputs} of what
    goes into it; whether it is a download (only of that the result is known
    before it is made); and whether NixOS never fetches the result."""
    with open(recipe, encoding="utf-8", errors="surrogateescape") as f:
        text = f.read()
    outputs, inputs, _, _, _, _, told = ast.literal_eval(text.removeprefix("Derive"))
    told = dict(told)
    if "__json" in told:
        told = json.loads(told["__json"])
    return Recipe({o[0]: o[1] for o in outputs}, dict(inputs), any(o[2] for o in outputs),
                  told.get("allowSubstitutes", True) in (False, ""))


def name(recipe):
    """without the letters and digits that make it unique"""
    return os.path.basename(recipe)[33:].removesuffix(".drv")


def everything(recipe):
    """The recipes of a system, down to the first compiler."""
    seen, left = set(), [recipe]
    while left:
        one = left.pop()
        if one not in seen:
            seen.add(one)
            left += read(one).inputs
    return seen


def own(systems):
    """The names of the parts that each computer has in a form of its own."""
    names = set()
    for one, two in itertools.combinations([everything(system) for system in systems], 2):
        here, there = ({name(part) for part in parts if not read(part).download}
                       for parts in (one - two, two - one))
        names |= here & there
    if not names:
        sys.exit("offline-parts: these computers are all the same, so they don't show what differs between computers.")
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
        for part, outputs in read(one).inputs.items():
            if read(part).here and read(part).download:
                sys.exit(f"offline-parts: each installation downloads {name(part)} itself, "
                         "so Sona can't be installed without the internet.")
            if read(part).here or (name(part) in names and not read(part).download):
                left.append(part)
            else:
                for output in outputs:
                    needed[part, output] = read(part).outputs[output]
    return needed


def main():
    systems = json.load(sys.stdin)
    needed = parts(systems, own(systems))
    json.dump(sorted([*which, path] for which, path in needed.items()), sys.stdout, indent=0)


if __name__ == "__main__":
    main()

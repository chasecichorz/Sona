#!/usr/bin/env python3
"""checks/whats-changed-search-test.py: tests the 'What changed' tracker and
plain-language Sona Manager search in sona-tools/sona, using an isolated
scratch folder (never touches the real user's seen file).

    python3 checks/whats-changed-search-test.py SONA
"""

import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona_dir = os.path.abspath(sys.argv[1])
    loader = importlib.machinery.SourceFileLoader("sona_wc_mod", os.path.join(sona_dir, "sona-tools", "sona"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)

    scratch = tempfile.mkdtemp(prefix="sona-whats-changed-")
    try:
        seen = os.path.join(scratch, "whats-new-seen.json")
        v1 = """What's new in Sona
==================

December 11, 2026
-----------------

- First existing feature with a second
  wrapped line.
- Second existing feature.
"""
        v2 = """What's new in Sona
==================

December 12, 2026
-----------------

- Brand new feature from today's update.
- Another new feature today.

December 11, 2026
-----------------

- First existing feature with a second
  wrapped line.
- Second existing feature.
"""
        # 1. Parsing dates and wrapped entries
        dated = mod.news_entries_dated(v1)
        check(len(dated) == 2 and dated[0] == ("December 11, 2026", "First existing feature with a second wrapped line."),
              f"parses dated wrapped WHATS-NEW entries: {dated}")

        # 2. First run initializes seen silently (does not flood user with old entries)
        first = mod.unseen_whats_new(text=v1, seen_path=seen, init_if_missing=True)
        check(first == [] and os.path.isfile(seen), "first run initializes seen file without flooding old entries")

        # 3. After an update adds 2 new entries, unseen returns ONLY those 2
        after = mod.unseen_whats_new(text=v2, seen_path=seen, init_if_missing=True)
        check(len(after) == 2 and after[0][0] == "December 12, 2026" and "Brand new feature" in after[0][1],
              f"after update returns only the 2 new entries: {after}")

        # 4. Formatting output
        formatted = mod.format_whats_new_items(after)
        check("December 12, 2026" in formatted and "- Brand new feature" in formatted
              and "First existing feature" not in formatted,
              "formatted text contains only unseen entries")

        # 5. Marking seen clears unseen
        mod.mark_whats_new_seen(text=v2, seen_path=seen)
        check(mod.unseen_whats_new(text=v2, seen_path=seen) == [], "marking seen clears unseen entries")

        # 5b. A weekly update: several days' headings arrive at once. Every
        # entry not seen yet is shown, newest day first, each under its
        # own day, and an entry seen before stays out.
        week = v2.replace("December 12, 2026\n-----------------\n", """December 19, 2026
-----------------

- Sunday's change.

December 15, 2026
-----------------

- Wednesday's first change.
- Wednesday's second change,
  on two lines.

December 13, 2026
-----------------

- Monday's change.

December 12, 2026
-----------------
""", 1)
        weekly = mod.unseen_whats_new(text=week, seen_path=seen)
        check([d for d, _ in weekly] == ["December 19, 2026", "December 15, 2026",
                                          "December 15, 2026", "December 13, 2026"]
              and weekly[2][1] == "Wednesday's second change, on two lines.",
              f"a week of entries at once: all four new ones, newest first: {weekly}")
        shown = mod.format_whats_new_items(weekly)
        check(all(shown.count(day) == 1 for day in ("December 19, 2026", "December 15, 2026",
                                                     "December 13, 2026"))
              and "December 12, 2026" not in shown and "Brand new feature" not in shown
              and shown.index("December 19") < shown.index("December 15") < shown.index("December 13"),
              "a week of entries is shown under each day's heading, once")
        mod.mark_whats_new_seen(text=week, seen_path=seen)
        check(mod.unseen_whats_new(text=week, seen_path=seen) == [], "and after that, nothing")

        # 6. Real repo WHATS-NEW.txt parses cleanly
        real_text = open(os.path.join(sona_dir, "WHATS-NEW.txt"), encoding="utf-8").read()
        real_items = mod.news_entries_dated(real_text)
        check(len(real_items) >= 20 and bool(real_items[0][0]),
              f"real WHATS-NEW.txt parsed ({len(real_items)} entries, newest date {real_items[0][0]!r})")

        # 7. Plain-language and Windows-style search in Sona Manager
        for query, expected_tabs in (
            ("task manager", {"startup", "all"}),
            ("add or remove programs", {"installed"}),
            ("default browser", {"defaults"}),
            ("wifi", {"network"}),
            ("speech speed", {"speech"}),
            ("windows update", {"update"}),
            ("microphone", {"sound"}),
            ("dark mode", {"display"}),
            ("disk cleanup", {"disk"}),
            ("aira", {"support"}),
            ("sticky keys", {"keyboard"}),
            ("start menu", {"menu"}),
            ("noise", {"miceffects"}),
            ("mic effects", {"miceffects"}),
            ("voice changer", {"miceffects"}),
        ):
            hits = mod.search_manager_topics(query)
            top2 = {h[0] for h in hits[:2]}
            check(bool(top2 & expected_tabs), f"search {query!r} -> top matches {[h[0] for h in hits[:3]]}")

        # 8. sona.nix installs /etc/sona/WHATS-NEW.txt
        sona_nix = open(os.path.join(sona_dir, "sona.nix"), encoding="utf-8").read()
        check('environment.etc."sona/WHATS-NEW.txt".source = ./WHATS-NEW.txt;' in sona_nix,
              "sona.nix installs /etc/sona/WHATS-NEW.txt")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if failures:
        print(f"\n{len(failures)} failed")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

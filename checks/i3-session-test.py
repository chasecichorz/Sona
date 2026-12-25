#!/usr/bin/env python3
"""checks/i3-session-test.py: sona-tools/sona-i3-session, the start of i3 with I38, with a
stand-in I38 and a stand-in i3, in a scratch home folder (never the real one).

    python3 checks/i3-session-test.py SONA

What it proves:
  - At the first log in to i3, I38's setup makes the person's settings, and the copy of I38
    they came from is noted.
  - The startup entry I38's setup writes for the first screen reader it finds (Orca here, with
    dex -c, into ~/.config/autostart) is taken away again: the screen reader is Sona's to
    start, and Orca would talk over Linda in every desktop. An entry of the person's own that
    was there before stays.
  - At a later log in nothing of the settings is made again.
"""
import os
import shutil
import subprocess
import sys
import tempfile

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


sona = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
session = os.path.join(sona, "sona-tools", "sona-i3-session")
scratch = tempfile.mkdtemp(prefix="i3-session-test-")
try:
    i38 = os.path.join(scratch, "i38")
    bindir = os.path.join(scratch, "bin")
    home = os.path.join(scratch, "home")
    for d in (i38, bindir, home):
        os.makedirs(d)
    with open(os.path.join(i38, "sona-i38-rev"), "w") as f:
        f.write("abc123+def456\n")
    # I38's setup with its defaults (-d): the settings, and an Orca entry made as dex -c makes it.
    with open(os.path.join(i38, "i38.sh"), "w") as f:
        f.write("""#!/bin/bash
c="${XDG_CONFIG_HOME:-$HOME/.config}"
echo "i38.sh $*" >> "$c/../i38-calls"
mkdir -p "$c/i3" "$c/autostart"
echo "exec --no-startup-id dex --autostart --environment i3" > "$c/i3/config"
printf '[Desktop Entry]\\nType=Application\\nName=orca\\nExec=/usr/bin/orca\\n' > "$c/autostart/orca.desktop"
[ -e "$c/autostart/cthulhu.desktop" ] || printf '[Desktop Entry]\\nType=Application\\nName=cthulhu\\nExec=/usr/bin/cthulhu\\n' > "$c/autostart/cthulhu.desktop"
""")
    with open(os.path.join(bindir, "i3"), "w") as f:
        f.write("#!/bin/sh\necho started >> \"$HOME/i3-started\"\n")
    os.chmod(os.path.join(bindir, "i3"), 0o755)
    config = os.path.join(home, ".config")
    os.makedirs(os.path.join(config, "autostart"))
    # The person's own Cthulhu entry, there before.
    with open(os.path.join(config, "autostart", "cthulhu.desktop"), "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=mine\nExec=cthulhu\n")
    env = {"PATH": f"{bindir}:/usr/bin:/bin:" + os.environ.get("PATH", ""), "HOME": home,
           "XDG_CONFIG_HOME": config, "XDG_STATE_HOME": os.path.join(home, ".local", "state"),
           "SONA_I38": i38, "SONA_I38_PYTHON_DIR": bindir, "TMPDIR": scratch}
    r = subprocess.run(["bash", session], env=env, capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, f"sona-i3-session ran ({r.returncode}) {r.stderr.strip()[:200]}")
    check(os.path.isfile(os.path.join(config, "i3", "config")), "I38's settings are made at the first log in")
    check(open(os.path.join(home, ".local", "state", "sona", "i38-rev")).read().strip() == "abc123+def456",
          "the copy of I38 they came from is noted")
    check(not os.path.exists(os.path.join(config, "autostart", "orca.desktop")),
          "the Orca entry I38's setup wrote is taken away again")
    with open(os.path.join(config, "autostart", "cthulhu.desktop")) as f:
        check("Name=mine" in f.read(), "an entry of the person's own that was there before stays")
    log = open(os.path.join(home, ".local", "state", "sona", "i3-setup.log")).read()
    check("took away I38's startup entry for orca" in log and "for cthulhu" not in log,
          "the log says what was taken away, and only that")
    check(os.path.isfile(os.path.join(home, "i3-started")), "then i3 starts")
    calls = open(os.path.join(home, "i38-calls")).read()
    r = subprocess.run(["bash", session], env=env, capture_output=True, text=True, timeout=60)
    check(open(os.path.join(home, "i38-calls")).read() == calls,
          "at a later log in nothing of the settings is made again")
finally:
    shutil.rmtree(scratch, ignore_errors=True)

if failures:
    print(f"\n{len(failures)} failed")
    sys.exit(1)
print("\ni3 session: all passed")

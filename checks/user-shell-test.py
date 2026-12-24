#!/usr/bin/env python3
"""checks/user-shell-test.py: choosing the shell a person's terminals start
(Sona Manager, Accounts, Terminal shell: Zsh or Bash; sona user-shell),
with no real account touched.

  - NixOS: the choice goes in sona-users.json ("shell") and is rebuilt
    (flake.nix checks that sona-extra.nix makes it the login shell); the
    same shell again changes nothing; a made-up name or shell is refused.
  - Arch: usermod sets a shell that is installed and in /etc/shells, and
    one that is not installed is refused with where to get it.

    python3 checks/user-shell-test.py [SONA]   (part of the programs check)
"""
import io
import json
import os
import platform
import runpy
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

TOP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
sys.dont_write_bytecode = True
patch("urllib.request.urlopen", side_effect=OSError("no network in tests")).start()
cli = runpy.run_path(str(TOP / "sona-tools/sona"))["cli"]
manager = cli.__globals__
failures = 0


def check(ok, what, detail=""):
    global failures
    if not ok:
        failures += 1
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""),
          flush=True)


def refused(fn):
    try:
        fn()
    except RuntimeError as e:
        return str(e)
    return ""


with tempfile.TemporaryDirectory() as tmp:
    users = os.path.join(tmp, "sona-users.json")
    with open(users, "w") as f:
        json.dump({"pat": {"admin": True}}, f)
    changed = []

    def json_change(path, new, log, done):
        changed.append((path, new))
        return done

    shells = {"pat": "zsh"}
    with patch.dict(manager, {"USERS_FILE": users, "json_change": json_change,
                              "people": lambda: [("pat", "Pat", True, False)],
                              "login_shell": lambda n: shells.get(n, "")}):
        do = manager["do_user_shell"]
        said = do("pat", "bash", None)
        check(changed and changed[-1][1] == {"pat": {"admin": True, "shell": "bash"}},
              "Bash is written for pat in sona-users.json, with what was there kept",
              repr(changed))
        check("terminal shell is Bash now" in said, "and it says so", said)
        changed.clear()
        said = do("pat", "zsh", None)
        check(not changed and "already Zsh" in said,
              "Zsh again, when it is already Zsh, changes nothing", said)
        check("nobody called" in refused(lambda: do("sam", "bash", None)),
              "a made-up name is refused")
        check("zsh or bash" in refused(lambda: do("pat", "fish", None)),
              "a shell that isn't offered is refused")
    with patch.object(platform, "freedesktop_os_release", return_value={"ID": "nixos"}):
        manager["backend"] = manager["detect_backend"]()
    for args, what in ((["user-shell", "pat", "fish"], "sona user-shell pat fish says how to use it"),
                       (["user-shell", "pat"], "and so does a missing shell")):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli(args)
        check(code == 2 and "sona user-shell USERNAME zsh (or bash)" in out.getvalue(), what,
              out.getvalue())

# ----- Arch -----
with patch.object(platform, "freedesktop_os_release", return_value={"ID": "arch"}):
    arch = manager["detect_backend"]()
with tempfile.TemporaryDirectory() as tmp:
    listed = Path(tmp) / "shells"
    listed.write_text("/bin/sh\n/bin/bash\n/usr/bin/bash\n")
    with patch.dict(arch.login_shell.__globals__, {"SHELLS": listed}), \
            patch("os.access", return_value=True), \
            patch.object(arch, "query", return_value=[]) as query:
        said = arch.login_shell("pat", "bash")
        check(query.call_args.args[0] == ["usermod", "-s", "/usr/bin/bash", "--", "pat"],
              "Arch: usermod sets /usr/bin/bash", repr(query.call_args))
        query.reset_mock()
        check("Install the zsh package" in refused(lambda: arch.login_shell("pat", "zsh"))
              and not query.called,
              "Arch: Zsh not installed is refused, with where to get it")
        listed.write_text("/bin/bash\n/usr/bin/zsh\n")
        arch.login_shell("pat", "zsh")
        check(query.call_args.args[0] == ["usermod", "-s", "/usr/bin/zsh", "--", "pat"],
              "Arch: once in /etc/shells, Zsh is set")
        check("zsh or bash" in refused(lambda: arch.login_shell("pat", "fish")),
              "Arch: a shell that isn't offered is refused")

print(f"\n{failures} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)

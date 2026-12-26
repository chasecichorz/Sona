#!/usr/bin/env python3
"""checks/shell-completion-test.py: verifies Sona's Zsh default shell and
screen-reader-friendly tab completion in both Zsh and Bash, using an isolated
scratch HOME and real interactive PTYs.

    python3 checks/shell-completion-test.py SONA
"""

import contextlib
import importlib.machinery
import io
import importlib.util
import os
import pty
import select
import shutil
import signal
import sys
import tempfile
import time

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def drain(fd, words, wait=30):
    """What the shell writes, until all of WORDS are in it and it is quiet
    again. (Not until it is quiet: on a busy computer a shell writes back
    the keys, and needs a good while for the answer.)"""
    out = b""
    deadline = time.monotonic() + wait
    while True:
        rem = deadline - time.monotonic()
        if rem <= 0:
            break
        done = all(word in out for word in words)
        r, _, _ = select.select([fd], [], [], min(rem, 0.1) if done else rem)
        if not r:
            break
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    return out.decode("utf-8", "replace")


def run_pty_session(argv, env, cwd, prompt, steps):
    """What the shell writes before it asks for the first command, and then
    for each of the steps: what is typed, and the words to wait for."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execve(argv[0], argv, env)
    outputs = []
    try:
        # Initial prompt
        outputs.append(drain(fd, [prompt]))
        for send, words in steps:
            os.write(fd, send)
            outputs.append(drain(fd, words))
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        for sig in (signal.SIGHUP, signal.SIGKILL):
            try:
                os.kill(pid, sig)
            except OSError:
                break
            for _ in range(10):
                p, _ = os.waitpid(pid, os.WNOHANG)
                if p == pid:
                    break
                time.sleep(0.05)
            else:
                continue
            break
    return outputs


def load_sona_module(sona_dir):
    path = os.path.join(sona_dir, "sona-tools", "sona")
    loader = importlib.machinery.SourceFileLoader("sona_cli_mod", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    sona = os.path.abspath(sys.argv[1])

    # 1. Static checks on sona.nix and sona-desktop.nix
    sona_nix = open(os.path.join(sona, "sona.nix"), encoding="utf-8").read()
    desktop_nix = open(os.path.join(sona, "sona-desktop.nix"), encoding="utf-8").read()
    check("programs.zsh = {" in sona_nix and "enable = true;" in sona_nix,
          "sona.nix enables programs.zsh")
    check("users.defaultUserShell = lib.mkOverride 900 pkgs.zsh;" in sona_nix,
          "sona.nix sets defaultUserShell to pkgs.zsh (override 900 so user config wins)")
    check("zsh-newuser-install() { :; }" in sona_nix,
          "sona.nix suppresses zsh-newuser-install wizard on fresh accounts")
    check("NO_LIST_AMBIGUOUS" in sona_nix and "matcher-list 'm:{a-zA-Z}={A-Za-z}'" in sona_nix,
          "sona.nix configures single-Tab listing and case-insensitive completion in Zsh")
    check("programs.bash.completion.enable = true;" in sona_nix,
          "sona.nix enables programs.bash.completion")
    check("set show-all-if-ambiguous on" in sona_nix and "set completion-ignore-case on" in sona_nix,
          "sona.nix configures single-Tab listing and case-insensitive completion in Bash")
    check("programs.zsh.vteIntegration = lib.mkDefault true;" in desktop_nix,
          "sona-desktop.nix enables VTE integration for Zsh")

    # 2. Core package protection includes zsh and its completions
    mod = load_sona_module(sona)
    # sona changes lists the numbers sona revert takes, and sona revert
    # refuses "²" (a digit to isdigit()) and unknown numbers before it asks
    # for the password.
    hist_dir = tempfile.mkdtemp(prefix="sona-history-test-")
    mod.HISTORY = os.path.join(hist_dir, "history.json")
    with open(mod.HISTORY, "w") as f:
        f.write('[{"id": 3, "time": 0, "text": "Installed Firefox", "before": {}}]')
    mod.backend = mod.NixOSBackend()
    asked = []
    mod.as_root = lambda argv: asked.append(argv) or 0
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mod.cli(["changes"])
    lines = out.getvalue().splitlines()
    check(code == 0 and lines and lines[0].startswith("Change 3, ")
          and lines[0].endswith(": Installed Firefox"), f"sona changes shows the number: {lines}")
    for word in ("\u00b2", "3a", "4"):
        check(mod.cli(["revert", word]) != 0 and not asked,
              f"sona revert {word!r} refused before the password")
    shutil.rmtree(hist_dir, ignore_errors=True)
    zsh_text = open(os.path.join(sona, "sona-tools", "completions", "_sona"), encoding="utf-8").read()
    check("generation" not in zsh_text and "'changes:" in zsh_text,
          "Zsh completion describes revert by change number, and offers changes")
    for pkg in ("zsh", "zsh-completions", "nix-zsh-completions"):
        check(mod.core_package_reason(pkg) is not None, f"CORE_GROUPS protects {pkg}")

    # 2b. "sona user-admin NAME yes" (anything but on or off) must not take
    #     admin rights away: it says how to say it and ends with an error.
    mod.backend = mod.NixOSBackend()
    did = []
    mod.do_user_admin = lambda *a, **kw: did.append(a) or "done"
    mod.do_user_accessibility = lambda *a, **kw: did.append(a) or "done"
    # Never the real sudo, also if the check ever lets a word through.
    mod.as_root = lambda argv: did.append(argv) or 0
    for word in ("yes", "On", "true", ""):
        for cmd in ("user-admin", "user-accessibility"):
            code = mod.cli([cmd, "someone", word])
            check(code == 2 and not did, f"sona {cmd} someone {word!r} refused (exit {code})")
    zsh_src = open(os.path.join(sona, "sona-tools", "completions", "_sona"), encoding="utf-8").read()
    bash_src = open(os.path.join(sona, "sona-tools", "completions", "sona.bash"), encoding="utf-8").read()
    check("'user-admin:" in zsh_src and "user-admin|user-accessibility)" in zsh_src
          and "user-admin user-accessibility" in bash_src and "user-admin|user-accessibility)" in bash_src,
          "both completions offer user-admin and user-accessibility, with on and off")

    # 3. Scratch HOME + workspace for live PTY completion tests
    scratch = tempfile.mkdtemp(prefix="sona-shell-test-")
    try:
        home = os.path.join(scratch, "home")
        os.makedirs(os.path.join(home, "Documents"))
        open(os.path.join(home, "apple.txt"), "w").close()
        open(os.path.join(home, "apricot.txt"), "w").close()
        comp_dir = os.path.join(sona, "sona-tools", "completions")
        check(os.path.isfile(os.path.join(comp_dir, "_sona")), "Zsh completion _sona exists")
        check(os.path.isfile(os.path.join(comp_dir, "sona.bash")), "Bash completion sona.bash exists")

        base_env = {
            "HOME": home,
            "USER": "testuser",
            "TERM": "xterm-256color",
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": "C.UTF-8",
        }

        # 3a. Live Zsh PTY test
        zsh_bin = shutil.which("zsh")
        check(zsh_bin is not None, f"zsh found on PATH ({zsh_bin})")
        if zsh_bin:
            zdot = os.path.join(scratch, "zdot")
            os.makedirs(zdot)
            # Simulate Sona's /etc/zshrc settings cleanly with our _sona on fpath
            with open(os.path.join(zdot, ".zshrc"), "w") as f:
                f.write(
                    f"fpath=({comp_dir!r} $fpath)\n"
                    "setopt AUTO_MENU AUTO_LIST NO_LIST_AMBIGUOUS COMPLETE_IN_WORD ALWAYS_TO_END NO_BEEP NO_LIST_BEEP\n"
                    "autoload -U compinit && compinit -i -d " + repr(os.path.join(scratch, "zcompdump")) + "\n"
                    "zsh-newuser-install() { :; }\n"
                    "zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=*'\n"
                    "PS1='ZPROMPT> '\n"
                )
            zenv = dict(base_env, ZDOTDIR=zdot)
            outs = run_pty_session(
                [zsh_bin, "-i"],
                zenv,
                home,
                b"ZPROMPT>",
                [
                    (b"echo doc\t\n", [b"Documents", b"ZPROMPT>"]),
                    (b"ls ap\t", [b"apple.txt", b"apricot.txt"]),
                ],
            )
            # Also test sona subcommand completion directly at command position
            outs2 = run_pty_session(
                [zsh_bin, "-i"],
                zenv,
                home,
                b"ZPROMPT>",
                [
                    (b"sona sp\t", [b"speech-rate"]),
                    (b"\x15sona mic-effects on chi\t", [b"chipmunk"]),
                ],
            )
            check("ZPROMPT>" in outs[0] and "zsh-newuser-install" not in outs[0],
                  "Zsh starts cleanly without newuser wizard")
            check("Documents" in outs[1], f"Zsh case-insensitive single-Tab completes Documents (got {outs[1]!r})")
            check("apple.txt" in outs[2] and "apricot.txt" in outs[2],
                  f"Zsh ambiguous single-Tab immediately lists matches (got {outs[2]!r})")
            check("speech-rate" in outs2[1],
                  f"Zsh completes 'sona sp<Tab>' to 'sona speech-rate' (got {outs2[1]!r})")
            check("chipmunk" in outs2[2],
                  f"Zsh completes 'sona mic-effects on chi<Tab>' to chipmunk (got {outs2[2]!r})")

        # 3b. Live Bash PTY test
        bash_bin = shutil.which("bash")
        check(bash_bin is not None, f"bash found on PATH ({bash_bin})")
        if bash_bin:
            rcfile = os.path.join(scratch, "bashrc")
            with open(rcfile, "w") as f:
                f.write(
                    "bind 'set completion-ignore-case on'\n"
                    "bind 'set completion-map-case on'\n"
                    "bind 'set show-all-if-ambiguous on'\n"
                    "bind 'set show-all-if-unmodified on'\n"
                    f"source {os.path.join(comp_dir, 'sona.bash')!r}\n"
                    "PS1='BPROMPT> '\n"
                )
            outs = run_pty_session(
                [bash_bin, "--rcfile", rcfile, "-i"],
                base_env,
                home,
                b"BPROMPT>",
                [
                    (b"echo doc\t\n", [b"Documents", b"BPROMPT>"]),
                    (b"ls ap\t", [b"apple.txt", b"apricot.txt"]),
                    (b"\x15sona sp\t", [b"speech-rate"]),
                    (b"\x15sona mic-effects on chi\t", [b"chipmunk"]),
                ],
            )
            check("BPROMPT>" in outs[0], "Bash starts cleanly with Sona readline settings")
            check("Documents" in outs[1], f"Bash case-insensitive single-Tab completes Documents (got {outs[1]!r})")
            check("apple.txt" in outs[2] and "apricot.txt" in outs[2],
                  f"Bash ambiguous single-Tab immediately lists matches (got {outs[2]!r})")
            check("speech-rate" in outs[3],
                  f"Bash completes 'sona sp<Tab>' to 'sona speech-rate' (got {outs[3]!r})")
            check("chipmunk" in outs[4],
                  f"Bash completes 'sona mic-effects on chi<Tab>' to chipmunk (got {outs[4]!r})")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if failures:
        print(f"\n{len(failures)} failed")
        return 1
    print("\nall passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

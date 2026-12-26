"""Exercise Manager's distribution dispatch without running any package manager."""
import contextlib
import datetime
import http.client
import io
import re
import json
import os
import platform
import tempfile
import threading
import runpy
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch, Mock, MagicMock

# No test reads the internet: Arch's news (sona_arch.arch_news) is offline unless a test gives it.
patch("urllib.request.urlopen", side_effect=OSError("no network in tests")).start()
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
cli = runpy.run_path(str(root / "sona-tools/sona"))["cli"]
manager = cli.__globals__


def invoke(distro, args, output="", code=0, error=""):
    with patch.object(platform, "freedesktop_os_release", return_value={
            "ID": distro, "ID_LIKE": "arch"}):
        manager["backend"] = manager["detect_backend"]()
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream), \
            patch("shutil.which", side_effect=lambda name: name if name == "checkupdates" else None), \
            patch("subprocess.run", return_value=subprocess.CompletedProcess(
                [], code, output, error)) as run, \
            patch.dict(manager, {"as_root": lambda *a: sys.exit("unexpected privilege request")}):
        status = cli(args)
    return status, stream.getvalue(), [call.args[0] for call in run.call_args_list]


# Sona's Arch edition names itself in os-release (ID=sona, ID_LIKE=arch) and gets the Arch
# backend; another system that is only like Arch does not.
with patch.object(platform, "freedesktop_os_release", return_value={"ID": "sona", "ID_LIKE": "arch"}):
    assert manager["detect_backend"]().is_arch
with patch.object(platform, "freedesktop_os_release", return_value={"ID": "manjaro", "ID_LIKE": "arch"}):
    assert not getattr(manager["detect_backend"](), "is_arch", False)
with patch.object(platform, "freedesktop_os_release", return_value={"ID": "sona"}):
    assert not getattr(manager["detect_backend"](), "is_arch", False)

status, text, commands = invoke("arch", ["find", "vim"],
    "extra/gvim 1-1\n    Graphical editor\ncore/vim 2-1 [installed]\n"
    "    Editor\nother/vim 3-1\n    Duplicate\n")
assert status == 0 and text.index("vim: Editor") < text.index("gvim:")
assert "Duplicate" not in text and "sona add" in text
assert commands == [["pacman", "-Ss", "--color", "never", "--", "vim"]]
assert invoke("arch", ["find", "--help"], code=1)[2][0][-2:] == ["--", "--help"]
assert "Nothing found" in invoke("arch", ["find", "absent"], code=1)[1]
assert invoke("arch", ["find", "vim"], code=1, error="broken database")[0] == 1
assert invoke("arch", ["list"], "vim\n")[2] == [["pacman", "-Qqe"]]
assert "None." in invoke("arch", ["list"], code=1)[1]
status, text, commands = invoke("arch", ["check"], "vim 1 -> 2\n")
assert status == 10 and "vim" in text and "sona update" in text
assert commands[0] == ["checkupdates"]
assert invoke("arch", ["check"], code=2)[0] == 0
assert invoke("arch", ["check"], code=1)[0] == 1
for args in (["undo"], ["undo", "0"], ["undo", "-1"], ["update", "--ignore"],
             ["try", "--bad"], ["remove", "linda"], ["remove", "vim", "orca"],
             ["remove", "pipewire-pulse"], ["uninstall", "sona-desktop"], ["remove", "brltty"],
             ["add"], ["remove"], ["add", "flatpak:app"], ["install", "/tmp/path"],
             ["install", "--config"], ["remove", "vim\nTarget = *"]):
    status, text, commands = invoke("arch", args)
    assert status and not commands, (args, text, commands)
assert "Sona protects" in invoke("arch", ["remove", "linda-git"])[1]
assert "whole system" in invoke("arch", ["help"])[1]
with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="no"):
    assert "Cancelled" in invoke("arch", ["upgrade"])[1]
with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="yes"), \
        patch("os.geteuid", return_value=1000):
    assert invoke("arch", ["install", "vim"])[2] == [
        ["/usr/bin/sudo", "--", "/usr/bin/sona", "add", "--confirmed", "vim"]]
    assert invoke("arch", ["add", "--confirmed", "vim"])[2] == []

arch = manager["backend"]
with patch.dict(manager, {"run_gui": Mock(return_value=0)}):
    assert cli([]) == 0 and cli(["gui"]) == 0
    assert manager["run_gui"].call_count == 2
    # MATE runs "sona support-key" for Control+Alt+H. Exercise the real shortcut
    # handler with a private timestamp and without launching an assist session.
    with tempfile.TemporaryDirectory() as runtime, \
            patch.dict("os.environ", {"XDG_RUNTIME_DIR": runtime}), \
            patch("shutil.which", return_value=None):
        assert cli(["support-key"]) == 0
        manager["run_gui"].assert_called_with(tab="support")


def refuses(fn, reason):
    try:
        fn()
    except RuntimeError as exc:
        assert reason in str(exc), exc
    else:
        raise AssertionError("should have refused " + reason)


with tempfile.TemporaryDirectory() as tmp:
    config = Path(tmp) / "root"
    with patch.dict(arch.change.__globals__, {"SNAP_CONFIG": config}), \
            patch.object(arch, "query", return_value=["vim"]) as query, \
            patch.object(arch, "without_list", return_value=[]), \
            patch.object(arch, "transaction") as transaction:
        refuses(lambda: arch.change("remove", ["orca"], print), "protects")
        refuses(lambda: arch.change("add", ["group"], print), "Not found")
        refuses(lambda: arch.change("snapshot", [], print), "needs Snapper")
        transaction.assert_not_called()
        config.write_text('SUBVOLUME="/"\nFSTYPE="btrfs"\n')
        with patch("shutil.which", return_value="/bin/tool"):
            query.return_value = ["1,date,other", "2,date,Sona Manager - manual"]
            assert arch.snapshots() == {"2": "date manual"}
            refuses(lambda: arch.restore("1"), "unavailable")
            query.side_effect = [["2,date,Sona Manager - manual"], ["subvol=@"]]
            refuses(lambda: arch.restore("2"), "pins")
            query.side_effect = RuntimeError("snapshot failed")
            refuses(lambda: arch.change("update", [], print), "snapshot failed")
            transaction.assert_not_called()
            query.side_effect = [["vim"], ["42"]]
            arch.change("add", ["vim"], lambda _: None)
            transaction.assert_called_once()


# Arch renames a package by giving the new one "replaces" (sdl2 became sdl2-compat in December
# 2026), and pacman -Syu removes the old one. Sona's guard stopped every Arch update then, on
# every computer with sdl2 (found by tools/test-arch.py). Now the full upgrade runs again with
# just that removal allowed, when Arch's or Sona's signed repositories ask for it; a replacement
# from another or an unsigned source, of a package Sona protects, a second stop, or a stop while
# removing still ends it. A removal that no such replacement explains stops at once, and Sona
# Manager names what would have gone, in plain words.
REAL_RUN = subprocess.run


def fake_pacman(replies, hooks_seen):
    def run(command, **kw):
        folder = command[command.index("--hookdir") + 1]
        hook = Path(folder, "00-sona-protect.hook").read_text()
        hooks_seen.append(hook)
        text, code, *going = replies.pop(0)
        if going:
            # As real pacman does with NeedsTargets: the guard's command gets the names of the
            # packages that would be removed on its input, one per line (tried with pacman 7 in
            # an Arch container, December 24, 2026). The guard's own script is run here.
            assert "NeedsTargets\n" in hook, hook
            command_line = next(line for line in hook.splitlines() if line.startswith("Exec = "))
            shell, script = command_line.split()[2:]
            assert shell == "/bin/sh" and Path(script).parent == Path(folder), command_line
            stopped = REAL_RUN([shell, script], input="".join(n + "\n" for n in going[0]), text=True)
            assert stopped.returncode != 0, "the guard must stop pacman"
        kw["stdout"].write(text)
        return subprocess.CompletedProcess(command, code)
    return run


blocked = (":: Replace sdl2 with extra/sdl2-compat? [Y/n] \n:: Running pre-transaction hooks...\n"
           "(1/1) Sona blocked an unexpected package removal\nerror: command failed to execute correctly\n"
           "error: failed to commit transaction (failed to run transaction hooks)\n", 1)


def pacman_conf(command, *rest, **kw):
    # As Arch writes pacman.conf: [options] requires signatures and Arch's sources have no SigLevel
    # of their own (pacman-conf --repo extra SigLevel says nothing); Sona's says it again; Jenux's
    # and an unsigned one do not require them.
    if command[:2] == ["pacman-conf", "--repo"]:
        return {"extra": [], "sona": ["Required", "DatabaseOptional"],
                "jenux": ["Optional", "TrustAll"]}.get(command[2], ["Optional"])
    if command == ["pacman-conf", "SigLevel"]:
        return ["Required", "DatabaseOptional"]
    return []


with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "pacman.log"
    with patch.dict(arch.transaction.__globals__, {"PACMAN_OUTPUT": log, "HOOK_SCRATCH": tmp}), \
            patch.object(arch, "holds", return_value=set()), patch.object(arch, "query", side_effect=pacman_conf):
        said, hooks = [], []
        with patch("subprocess.run", side_effect=fake_pacman([blocked, ("upgraded\n", 0)], hooks)) as run:
            assert arch.transaction("update", [], said.append) is False
        # The second try: only sdl2 may go, and the same package lists (-Su, no new -y).
        assert [c.args[0][1] for c in run.call_args_list] == ["-Syu", "-Su"], run.call_args_list
        assert "Target = !sdl2\n" not in hooks[0] and "Target = !sdl2\n" in hooks[1], hooks
        assert any("sdl2 is replaced by sdl2-compat" in line for line in said), said
        assert "Replace sdl2" in log.read_text() and "upgraded" in log.read_text(), "the log keeps both tries"
        for refused, why in ((blocked[0].replace("extra/", "jenux/"), "replacing sdl2 with jenux/sdl2-compat"),
                             (blocked[0].replace("sdl2 with extra/sdl2-compat", "sdl2 with unsigned/sdl2-compat"),
                              "unsigned/sdl2-compat"),
                             (blocked[0].replace("sdl2 with", "speech-dispatcher with"),
                              "replacing speech-dispatcher with extra/sdl2-compat")):
            with patch("subprocess.run", side_effect=fake_pacman([(refused, 1)], hooks)) as run:
                refuses(lambda: arch.transaction("update", [], print), why)
            assert run.call_count == 1
        with patch.dict(arch.transaction.__globals__, {"REPLACERS": frozenset({"unsigned"})}), \
                patch("subprocess.run", side_effect=fake_pacman(
                    [(blocked[0].replace("extra/", "unsigned/"), 1)], hooks)) as run:
            refuses(lambda: arch.transaction("update", [], print), "unsigned/sdl2-compat")
        with patch("subprocess.run", side_effect=fake_pacman([blocked, blocked], hooks)) as run:
            refuses(lambda: arch.transaction("add", ["vim"], print), "Sona stopped the transaction")
        assert run.call_count == 2
        with patch("subprocess.run", side_effect=fake_pacman([blocked], hooks)) as run:
            refuses(lambda: arch.transaction("remove", ["vim"], print), "Sona stopped the transaction")
        assert run.call_count == 1
        # What the guard was told goes into the words. Arch replaces sdl2, but pacman would also
        # remove python-foo, which nothing replaces: that stops at once (no second try), and the
        # person hears its name, and sdl2 is not counted against it.
        with patch("subprocess.run", side_effect=fake_pacman(
                [(*blocked, ["sdl2", "python-foo"])], hooks)) as run:
            refuses(lambda: arch.transaction("update", [], print),
                    "Pacman would remove python-foo, and nothing would take its place")
        assert run.call_count == 1
        try:
            with patch("subprocess.run", side_effect=fake_pacman(
                    [(*blocked, ["sdl2", "python-foo"])], hooks)):
                arch.transaction("update", [], print)
        except RuntimeError as exc:
            assert "sdl2" not in str(exc).split("place")[0], exc
            assert "nothing was changed" in str(exc) and "Installed Programs" in str(exc), exc
        else:
            raise AssertionError("an unexplained removal must stop the update")
        # Only sdl2, which Arch replaces: the second try, as before; it stops again for libfoo,
        # and says so.
        with patch("subprocess.run", side_effect=fake_pacman(
                [(*blocked, ["sdl2"]), (*blocked, ["libfoo", "libbar"])], hooks)) as run:
            refuses(lambda: arch.transaction("update", [], print),
                    "Pacman would remove libbar and libfoo, and nothing would take their place")
        assert run.call_count == 2 and "Target = !sdl2\n" in hooks[-1], hooks[-1]
        # Removing vim, pacman would take two more with it.
        with patch("subprocess.run", side_effect=fake_pacman([(*blocked, ["gvim", "vim-runtime"])], hooks)):
            refuses(lambda: arch.transaction("remove", ["vim"], print), "would remove gvim and vim-runtime")
        # One name per line, as pacman gives them; capital letters are allowed (makepkg allows
        # them); past ten names, how many more.
        many = [f"Lib{n:02d}" for n in range(12)]
        with patch("subprocess.run", side_effect=fake_pacman([(*blocked, many)], hooks)):
            refuses(lambda: arch.transaction("remove", ["vim"], print),
                    "would remove Lib00, Lib01, Lib02, Lib03, Lib04, Lib05, Lib06, Lib07, Lib08, Lib09 "
                    "and 2 more, and nothing would take their place")
        # The guard's list is not kept for the next change.
        assert not any(Path(tmp).glob("sona-hooks-*")), list(Path(tmp).iterdir())
# pacman gives up on every source when a single one does not answer, so one small server that is
# down stopped the updates of the whole of Arch (packages.stormux.org, December 25, 2026). After
# a second try such a source is left out for that time, and the person hears it. Never Arch's or
# Sona's own: Arch would move ahead of the desktop and the screen reader. The words are those of
# pacman 7.1 in an Arch container, where all of this was tried for real.
SOURCES = {"jenux": ["https://repo.jenux.dev", "https://me:secret@second.example:81/packages"],
           "core": ["https://mirror.example/core/os/x86_64"], "sona": ["https://sonalinux.com/arch/x86_64"],
           "stormux": ["https://packages.stormux.org/x86_64"]}
# pacman takes a program from the first source that has it: brltty from jenux, vim from core.
HAVE = {"jenux": ["brltty"], "core": ["vim", "brltty", "cowsay"], "stormux": ["openevv-git", "vim"]}
SOURCES_CONF = "[options]\nArchitecture = auto\n" + "".join(
    f"\n[{name}]\n" + "".join(f"Server = {s}\n" for s in servers) for name, servers in SOURCES.items())


HOSTS = {"jenux": ["repo.jenux.dev", "second.example:81"], "core": ["mirror.example"], "sona": ["sonalinux.com"],
         "stormux": ["packages.stormux.org"]}


def no_answer(*sources, file=None, last="error: failed to synchronize all databases (failed to retrieve some files)\n"):
    """What pacman says when none of these sources' servers answers. A pair: the source and one server."""
    return ":: Synchronizing package databases...\n" + "".join(
        f"error: failed retrieving file '{file or source + '.db'}' from {host} : Connection timed out\n"
        for source, hosts in ((x, HOSTS[x]) if isinstance(x, str) else (x[0], [x[1]]) for x in sources)
        for host in hosts) + last


unlisted = set()  # the sources whose lists were never fetched


def asked(command, *rest, **kw):
    if command[:2] == ["pacman-conf", "--repo"] and command[3:] == ["Server"]:
        return SOURCES[command[2]]
    if command[:2] == ["pacman", "-Slq"]:
        return [n for source in command[2:] or SOURCES for n in HAVE.get(source, [])]
    if command == ["pacman", "-Sl"]:
        return [f"{source} {n} 1-1 [installed]" for source in SOURCES if source not in unlisted
                for n in HAVE.get(source, [])]
    if command == ["pacman", "-Qq"]:
        return ["brltty", "openevv-git", "vim"]
    if command == ["checkupdates"]:
        raise RuntimeError("==> ERROR: Cannot fetch updates")
    return []


with tempfile.TemporaryDirectory() as tmp:
    log, conf = Path(tmp) / "pacman.log", Path(tmp) / "pacman.conf"
    conf.write_text(SOURCES_CONF)
    runs = []

    def pacman(replies):
        def run(command, **kw):
            used = Path(command[command.index("--config") + 1]).read_text() if "--config" in command else SOURCES_CONF
            runs.append((command, [r["name"] for r in arch.change.__globals__["repo_list"](used) if r["on"]],
                         re.findall(r"(?m)^IgnorePkg = (.*)$", used)))
            text, code = replies.pop(0)
            if kw.get("stdout"):
                kw["stdout"].write(text)
            return subprocess.CompletedProcess(command, code, "", text)
        runs.clear()
        return patch("subprocess.run", side_effect=run)

    with patch.dict(arch.transaction.__globals__, {"PACMAN_OUTPUT": log, "HOOK_SCRATCH": tmp, "PACMAN_CONF": conf,
                                                   "PENDING": Path(tmp) / "rollback", "SNAP_CONFIG": Path(tmp) / "none"}), \
            patch.object(arch, "holds", return_value=set()), patch.object(arch, "query", side_effect=asked), \
            patch("shutil.which", return_value="/bin/tool"):
        said = []
        silent = no_answer("stormux")
        with pacman([(silent, 1), (silent, 1), ("upgraded\n", 0)]):
            text = arch.change("update", [], said.append)
        assert [r[1] for r in runs] == [["jenux", "core", "sona", "stormux"]] * 2 + [["jenux", "core", "sona"]], runs
        # What comes from it stays as it is, and only that: the silent source also has a vim, but Arch's comes first.
        assert [r[2] for r in runs] == [[], [], ["openevv-git"]], runs
        assert all(r[0][1] == "-Syu" for r in runs), runs
        assert text == ("Arch update completed. The software source stormux did not work, so its programs stay as "
                        "they are. The next update tries again."), text
        assert any("stormux does not answer. Trying once more." in line for line in said), said
        assert log.read_text().count("Synchronizing") == 2 and "upgraded" in log.read_text(), "the log keeps all tries"
        # It answered the second time: nothing is left out, and nothing is said of it.
        with pacman([(silent, 1), ("upgraded\n", 0)]):
            assert arch.change("update", [], print) == "Arch update completed."
        # Then another one, whose second server has a password in its address. That one comes
        # before Arch in pacman.conf: Arch's brltty may not take the place of its own.
        ignored = "warning: brltty: ignoring package upgrade (1-1 => 2-1)\nupgraded\n"
        with pacman([(silent, 1), (silent, 1), (no_answer("jenux"), 1), (ignored, 0)]):
            text = arch.change("add", ["vim"], print)
        assert runs[-1][1:] == (["core", "sona"], ["brltty", "openevv-git"]), runs
        assert "warnings" not in text, text
        assert "The software sources stormux and jenux did not work, so their programs" in text, text
        # One of the two servers of jenux is down as well, but the other one answers: it stays.
        with pacman([(no_answer("stormux", ("jenux", "repo.jenux.dev")), 1)] * 2 + [("upgraded\n", 0)]):
            text = arch.change("update", [], print)
        assert runs[-1][1] == ["jenux", "core", "sona"] and "jenux" not in text, (runs, text)
        # A program that the silent source has, also when another one has it: pacman would take that one's,
        # as IgnorePkg does not hold for a program that is asked for.
        with pacman([(silent, 1), (silent, 1)]):
            refuses(lambda: arch.change("add", ["vim", "openevv-git"], print),
                    "stormux does not work now, and openevv-git comes from there. Nothing was changed.")
        with pacman([(no_answer("jenux"), 1)] * 2):
            refuses(lambda: arch.change("add", ["vim", "brltty"], print), "and brltty comes from there.")
        # The list came, and a package did not. The file's name says whose it is: here two sources have one server.
        failed = "error: failed to commit transaction (failed to retrieve some files)\n"
        package = no_answer("stormux", file="openevv-git-1:3.3-2-x86_64.pkg.tar.zst", last=failed)
        with patch.dict(SOURCES, sona=["https://sonalinux.com/arch"], jenux=SOURCES["stormux"]), \
                pacman([(package, 1), (package, 1), ("upgraded\n", 0)]):
            assert "stormux did not work" in arch.change("update", [], print)
        assert runs[-1][1] == ["jenux", "core", "sona"], runs
        # After some errors pacman asks a server for nothing more, and does not name every file.
        for why in ("too many errors", "fatal error"):
            with pacman([(f"warning: {why} from packages.stormux.org, skipping for the remainder of this "
                          "transaction\n" + failed, 1)] * 2 + [("upgraded\n", 0)]):
                assert "stormux did not work" in arch.change("update", [], print)
        # One whose list was never fetched: before Arch's sources, nobody can say which programs are its own.
        unlisted.update(["jenux", "stormux"])
        with pacman([(no_answer("jenux"), 1)]):
            refuses(lambda: arch.change("update", [], print), "failed to synchronize all databases")
        with pacman([(silent, 1), (silent, 1), ("upgraded\n", 0)]):
            assert "stormux did not work" in arch.change("update", [], print)
        unlisted.clear()
        # Arch's or Sona's own server: no second try, and nothing is left out.
        for source in ("core", "sona"):
            with pacman([(no_answer(source), 1)]):
                refuses(lambda: arch.change("update", [], print), "failed to synchronize all databases")
        # No internet at all: the last try says so.
        everything = no_answer("core", "sona", "stormux", "jenux")
        with pacman([(everything, 1)] * 3):
            refuses(lambda: arch.change("update", [], print), "failed to synchronize all databases")
        # A mirror that did not answer, with the next one in its place, is no error.
        with pacman([(no_answer("core", last="upgraded\n"), 0)]):
            assert arch.change("update", [], print) == "Arch update completed."
        with pacman([("error: something else\n", 0)]):
            refuses(lambda: arch.change("update", [], print), "reported an error after processing")

        # The check for updates, as a person without root, where pacman gives another reason.
        silent = no_answer("stormux", last="error: failed to synchronize all databases (unexpected error)\n")
        waiting = ["vim 1-1 -> 1-2", "held 1-1 -> 1-2 [ignored]"]
        with patch.object(arch, "query", side_effect=lambda c, *a, **k: waiting if "-Qu" in c else asked(c)), \
                pacman([(silent, 1), ("", 0)]):
            assert arch.updates() == ["vim"]
        assert arch.unchecked() == ("The software source stormux did not work, so there may be more updates from "
                                    "it."), arch.unchecked()
        assert [r[1:] for r in runs] == [(["jenux", "core", "sona", "stormux"], []),
                                         (["jenux", "core", "sona"], ["openevv-git"])], runs
        assert all(r[0][:3] == ["fakeroot", "--", "pacman"] and "--dbpath" in r[0] for r in runs), runs
        with pacman([(everything, 1)] * 2):
            refuses(arch.updates, "Cannot fetch updates")
        with pacman([("error: something else\n", 1)]):
            refuses(arch.updates, "Cannot fetch updates")
        assert not arch.unchecked(), "a new check starts afresh"
        # "sona check" says it, so that nobody takes "up to date" for the whole truth.
        def looked(found, out):
            def look():
                arch.left_out = out
                return found
            with patch.object(arch, "updates", side_effect=look), patch.dict(manager, detect_backend=lambda: arch):
                return invoke("arch", ["check"])[1]
        said = looked([], ["stormux"])
        assert "up to date" not in said and "stormux did not work" in said, said
        said = looked(["vim"], ["stormux"])
        assert "Updates are available for: vim." in said and "stormux did not work" in said, said
        assert "Everything is up to date." in looked([], [])
assert not hasattr(arch, "run_window"), "Arch must use the shared keyboard-accessible window"
assert invoke("arch", ["service"], "sshd.service enabled disabled\n")[1].startswith("ssh: SSH, on")
assert invoke("arch", ["service", "--all", "cups"], "cups.service disabled disabled\n")[1].startswith(
    "cups.service: off")
assert invoke("arch", ["service", "ssh", "bad"])[0] == 2
assert invoke("arch", ["kids", "reader", "alice", "typo"])[0] == 2
assert invoke("arch", ["kids", "add", "alice", "Alice", "typo"])[0] == 2
assert invoke("arch", ["face", "add"])[0] == 2
assert invoke("arch", ["autologin"])[0] == 2
assert invoke("arch", ["password", "one", "two"])[0] == 2
assert invoke("arch", ["hold", "--hookdir"])[0] == 1
assert invoke("arch", ["user-add"])[0] == 2
assert invoke("arch", ["user-accessibility", "root", "offf"])[0] == 2

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    with patch.dict(arch.change.__globals__, {"STATE": folder, "ETC": folder, "DATA": folder,
                                             "PENDING": folder / "rollback"}), \
            patch.object(arch, "query", return_value=["linda-git"]) as query:
        arch.change("hold", ["linda-git"], print)
        assert arch.holds() == {"linda-git"}
        arch.change("unhold", ["linda-git"], print)
        assert arch.holds() == set()
        (folder / "rollback").touch()
        refuses(lambda: arch.before_change("user-add"), "Restart")
        refuses(lambda: arch.before_change("sighted-help"), "Restart")
        arch.before_change("sighted-help", ["stop"])
        arch.accessibility("alex", False)
        arch.accessibility("pat", False)
        arch.accessibility("pat", True)
        assert not manager["reader_at_login"](arch.accounts()["alex"])
        assert "pat" not in arch.accounts()
        assert (folder / "no-reader-users").read_text() == "alex\n"
        assert arch.setting_command("services.timesyncd.enable", False) == ["timedatectl", "set-ntp", "0"]
        refuses(lambda: arch.setting_command("time.timeZone", "../etc"), "not supported")
        refuses(lambda: arch.setting_command("networking.hostName", "--help"), "not supported")
        refuses(lambda: arch.setting_command("boot.loader", True), "not supported")
        query.return_value = ["sshd.service enabled disabled", "cups.service disabled disabled",
                              "sensitive.service static -", "a@.service disabled disabled"]
        assert arch.units() == {"sshd.service": True, "cups.service": False}
        refuses(lambda: arch.service("--root=/tmp", True, print), "not an installed")
        with patch.object(arch, "change", return_value="Installed.") as change, \
                patch.object(Path, "glob", return_value=[Mock(read_text=lambda: "linux")]):
            arch.hardware({"id": "nvidia", "config": {"nvidia": {"open": True}}}, print)
            change.assert_called_once_with("add", ["nvidia-open-dkms", "nvidia-utils", "linux-headers"], print)
            refuses(lambda: arch.hardware({"id": "nvidia", "config": {"nvidia": {"open": False}}},
                                          print), "legacy")
            arch.hardware({"id": "broadcom-wl"}, print)
            change.assert_called_with("add", ["broadcom-wl-dkms", "linux-headers"], print)
        with patch.object(arch, "change") as change:
            arch.service("fingerprint", True, print)
            change.assert_called_once_with("add", ["fprintd"], print)
        arch.clean_timer(True, home=True)
        query.assert_called_with(["systemctl", "--user", "enable", "--now", "sona-clean-home.timer"])
        arch.clean_timer(False, home=False)
        query.assert_called_with(["systemctl", "disable", "--now", "sona-clean-system.timer"])
        arch.service("ssh", False, print)
        query.assert_called_with(["systemctl", "disable", "--", "sshd.service"])
        refuses(lambda: arch.parse_setup('{"packages":["--patch"],"services":{},"settings":{}}'), "exact")
        refuses(lambda: arch.parse_setup('{"packages":[],"services":{"shell":true},"settings":{}}'),
                "Arch setup")
        refuses(lambda: arch.parse_setup('{"packages":[],"services":{},"settings":{"cmd":"x"}}'),
                "not supported")
        (folder / "catalog.json").write_text(
            '[{"id":"system-tray","name":"System Tray","minimal":false,"about":"status"},'
            '{"id":"dictation","name":"Dictation","minimal":true,"about":"speech"}]')
        (folder / "team.json").write_text('{"missing":{"name":"Not built","about":"sample","by":"test"}}')
        query.side_effect = [["sona-tray 1", "linda-git 2"], ["linda-git", "sona-tray"],
                             ["/no-lists-here/"], ["/no-lists-here/"], [], ["sona-tray", "sona-dictate"]]
        assert [p["id"] for p in arch.edition(True)] == ["sona-dictate"]
        assert [p["id"] for p in arch.edition(False)] == ["sona-tray", "sona-dictate"]
        assert not arch.catalog()[-1]["available"]
        assert arch.installed_rows() == [("linda-git", "2", False, ""), ("sona-tray", "1", False, "status")]
        assert arch.popular([["Sona", "dictation", "Dictation", "speech"]])[0][1] == "sona-dictate"
        # Sona's picks under the names that Arch has for them. Until December 26, 2026 these four
        # were left out on Arch without a word, because their nixpkgs names were looked for.
        named = {"anki-bin": "anki", "bitwarden-desktop": "bitwarden",
                 "proton-vpn": "proton-vpn-gtk-app", "tor-browser": "torbrowser-launcher"}
        with patch.object(arch, "inventory", return_value=({}, set(), set(named.values()))):
            assert [row[1] for row in arch.popular([["", name, "", ""] for name in named])] == [*named.values()]
        assert "not available" in manager["removable_state"](arch.catalog()[-1])
        arch.refresh()
        query.side_effect = None
        query.return_value = ["linda-git"]
        arch.save_setup(folder)
        assert arch.parse_setup((folder / "arch.json").read_text())[0] == ["linda-git"]

# Only test a private seat. A different manager or a manually configured seat must win.
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    session = root / "sona.desktop"
    session.touch()
    seat = root / "lightdm.conf.d/50-sona.conf"
    seat.parent.mkdir()
    dm = root / "display-manager.service"
    people = [("adult", "Parent", True, False), ("kid", "Child", False, True)]
    with patch.dict(arch.change.__globals__, {"ETC": root, "STATE": root, "LIGHTDM": root,
                    "DISPLAY_MANAGER": dm, "SONA_SESSION": session, "KIDS_FILES": [session],
                    "LIGHTDM_DEFAULTS": root / "defaults", "HOWDY": root / "howdy",
                    "HOWDY_CONFIGS": [root / "config.ini"]}), \
            patch.object(arch, "people", return_value=people), \
            patch.object(arch, "is_caller", return_value=False), \
            patch("grp.getgrnam", return_value=Mock(gr_mem=["adult"])), \
            patch.object(arch, "query", return_value=[]) as query:
        refuses(lambda: arch.autologin("adult"), "LightDM")
        dm.symlink_to("lightdm.service")
        refuses(lambda: arch.autologin("root"), "local login")
        seat.write_text("[Seat:*]\nuser-session=other\n")
        refuses(lambda: arch.autologin("adult"), "Unrecognized")
        original = "# Written by sona-setup. Delete this file to undo.\n[Seat:*]\nuser-session=sona\n"
        seat.write_text(original)
        arch.autologin("adult")
        assert arch.auto_user() == "adult" and "autologin-session=sona" in seat.read_text()
        arch.autologin(None)
        assert seat.read_text() == original and arch.auto_user() is None
        (root / "lightdm.conf").write_text("[Seat:*]\nautologin-user=other\n")
        refuses(lambda: arch.autologin("adult"), "left alone")
        assert seat.read_text() == original
        query.assert_not_called()
        refuses(lambda: arch.kids("adult", True), "administrator")
        refuses(lambda: arch.kids("kid", True), "Set a password")
        query.return_value = ["adult P"]
        arch.accessibility("kid", False)
        arch.kids("kid", True)
        assert not manager["reader_at_login"](arch.accounts()["kid"])
        assert '"parent": "adult"' in (root / "kids.json").read_text()
        arch.accessibility("kid", True)
        assert manager["reader_at_login"](arch.accounts()["kid"])
        refuses(lambda: arch.account("user-admin", ["kid", "on"], None, None), "Kids off")
        refuses(lambda: arch.account("user-admin", ["adult", "off"], None, None), "parent")
        arch.kids("kid", False)
        assert arch.accounts()["kid"] == {"readerAtLogin": False}
        assert not (root / "kids-reader-users").read_text()
        refuses(lambda: arch.face(True), "configured Howdy")
        (root / "howdy").touch()
        conf = root / "config.ini"
        conf.write_text("[core]\ndisabled = true\n")
        assert arch.face_status() == "off"
        def howdy(argv):
            assert argv[:2] == [str(root / "howdy"), "disable"]
            conf.write_text("[core]\ndisabled = " + argv[2] + "\n")
        query.side_effect = howdy
        arch.face(True)
        assert arch.face_status() == "on"
        arch.face(False)
        assert arch.face_status() == "off"
        query.side_effect = None
        query.return_value = ["avahi"]
        with patch.object(arch, "change", return_value="Installed.") as change, \
                patch.object(arch, "units", return_value={"avahi-daemon.service": False}):
            log = Mock()
            arch.service("airplay", True, log)
            change.assert_called_once_with("add", ["sona-bt-pair", "uxplay"], log)
            query.assert_called_with(["systemctl", "enable", "--", "avahi-daemon.service"])
            arch.service("airplay", False, print)
            change.assert_called_with("remove", ["uxplay"], print)

# Software sources (pacman.conf's repositories) with no terminal: turn on and off, order, add,
# remove, multilib and undo, on Arch's own pacman.conf; pacman checks the file (and, when a
# source is added or turned on, reads every list into a scratch database) before it is used.
arch_globals = arch.change.__globals__
ARCH_CONF = """[options]
HoldPkg     = pacman glibc
Architecture = auto
SigLevel    = Required DatabaseOptional
LocalFileSigLevel = Optional

# Repository entries are of the format:
#       [repo-name]
#       Server = ServerName
#       Include = IncludePath

#[core-testing]
#Include = /etc/pacman.d/mirrorlist

[core]
Include = /etc/pacman.d/mirrorlist

[extra]
Include = /etc/pacman.d/mirrorlist

#[multilib]
#Include = /etc/pacman.d/mirrorlist

# An example of a custom package repository.
#[custom]
#SigLevel = Optional TrustAll
#Server = file:///home/custompkgs

[sona]
SigLevel = Required DatabaseOptional
Server = https://sonalinux.com/arch/$arch
"""
edit, listed = arch_globals["repo_edit"], arch_globals["repo_list"]
names = lambda text: [(r["name"], r["on"]) for r in listed(text)]
assert names(ARCH_CONF) == [("core-testing", False), ("core", True), ("extra", True),
                            ("multilib", False), ("sona", True)], names(ARCH_CONF)
assert listed(ARCH_CONF)[1]["where"] == "Arch's mirrors" and listed(ARCH_CONF)[4]["where"].startswith("https://")
text = edit(ARCH_CONF, "on", "multilib")
assert "\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n" in text and "#[custom]\n#SigLevel" in text, text
assert edit(edit(text, "off", "multilib"), "on", "multilib") == text
text = edit(text, "add", "stormux", ("https://packages.stormux.org/$arch", "signed"))
text = edit(text, "add", "jenux", ("https://repo.jenux.dev", "unsigned"))
assert text.endswith("[jenux]\nSigLevel = Optional TrustAll\nServer = https://repo.jenux.dev\n"), text
moved = edit(text, "up", "jenux")
assert [n for n, _ in names(moved)][-3:] == ["sona", "jenux", "stormux"], names(moved)
assert edit(moved, "down", "jenux") == text
off = edit(text, "off", "stormux")
assert "#[stormux] # off (Sona Manager)\n#~ SigLevel" in off and ("stormux", False) in names(off)
assert edit(off, "on", "stormux") == text
assert "jenux" not in edit(text, "remove", "jenux")
for args, reason in ((("off", "core"), "Arch's own"), (("remove", "extra"), "Arch's own"),
                     (("remove", "sona"), "Sona's updates"), (("up", "core"), "keep their order"),
                     (("up", "sona"), "already the first"), (("on", "core"), "on already"),
                     (("off", "custom"), "no software source"), (("add", "core", ("https://a.b", "signed")), "already")):
    refuses(lambda: edit(text, *args), reason)
validate = arch_globals["ArchBackend"].validate
for args in (["on", "x"], ["add", "x", "https://a.example/$repo/os/$arch", "unsigned"],
             ["add", "x", "https://a.example", "signed", "A" * 40], ["multilib", "on"], ["undo"]):
    validate("repo", args)
for args in ([], ["on"], ["on", "x; rm"], ["add", "x", "http://plain.example", "signed"],
             ["add", "x", "https://a.example\nServer = https://evil", "unsigned"],
             ["add", "x", "https://a.example", "unsigned", "A" * 40], ["add", "x", "https://a", "signed", "short"],
             ["multilib", "maybe"], ["undo", "x"], ["wipe", "x"]):
    refuses(lambda: validate("repo", args), "Say it like this")
assert "not signed" in arch.question("repo", ["add", "x", "https://a.example", "unsigned"])
assert arch.question("repo", ["multilib", "on"]).startswith("Turn on Arch's 32-bit programs")

with tempfile.TemporaryDirectory() as tmp:
    conf = Path(tmp) / "pacman.conf"
    conf.write_text(ARCH_CONF)
    checked = []
    with patch.dict(arch_globals, {"PACMAN_CONF": conf, "STATE": Path(tmp) / "state",
                                   "PENDING": Path(tmp) / "rollback"}), \
            patch.object(arch, "check_sources", side_effect=lambda t, log, sync: checked.append(sync)), \
            patch.object(arch, "query", return_value=[]) as query, \
            patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1, "", "")):
        assert "Multilib, Arch's 32-bit programs, is on." in arch.change("repo", ["multilib", "on"], print)
        assert ("multilib", True) in names(conf.read_text()) and checked == [True]
        assert arch.repos()[3] == {"name": "multilib", "on": True, "where": "Arch's mirrors", "arch": True}
        arch.change("repo", ["add", "stormux", "https://packages.stormux.org/$arch", "signed", "A" * 40], print)
        assert ["pacman-key", "--recv-keys", "A" * 40] in [c.args[0] for c in query.call_args_list]
        assert ["pacman-key", "--lsign-key", "A" * 40] in [c.args[0] for c in query.call_args_list]
        assert ("stormux", True) in names(conf.read_text()) and checked[-1] is True
        arch.change("repo", ["off", "stormux"], print)
        assert checked[-1] is False and ("stormux", False) in names(conf.read_text())
        arch.change("repo", ["undo"], print)
        assert ("stormux", True) in names(conf.read_text())
        assert "stormux: on, https://packages.stormux.org/$arch" in arch.repos_text()
    # A source that can't be read: pacman.conf stays as it was, and a key fetched for it goes.
    before = conf.read_text()
    with patch.dict(arch_globals, {"PACMAN_CONF": conf, "STATE": Path(tmp) / "state",
                                   "PENDING": Path(tmp) / "rollback"}), \
            patch.object(arch, "check_sources", side_effect=RuntimeError("could not all be read")), \
            patch.object(arch, "query", return_value=[]), \
            patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1, "", "")) as run:
        refuses(lambda: arch.change("repo", ["add", "bad", "https://bad.example", "signed", "B" * 40], print),
                "could not all be read")
        assert conf.read_text() == before
        assert ["pacman-key", "--delete", "B" * 40] in [c.args[0] for c in run.call_args_list]
    # check_sources itself: the file through pacman-conf, the lists into a scratch database.
    with patch.dict(arch_globals, {"SCRATCH": tmp}), \
            patch.object(arch, "query", return_value=["/var/lib/pacman/"]) as query, \
            patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
        arch.check_sources(ARCH_CONF, print, True)
        command = run.call_args.args[0]
        assert command[:2] == ["pacman", "-Sy"] and "--dbpath" in command and "-u" not in command, command
        run.return_value = subprocess.CompletedProcess([], 1, "", "error: failed to synchronize all databases")
        refuses(lambda: arch.check_sources(ARCH_CONF, print, True), "failed to synchronize")
        run.reset_mock()
        arch.check_sources(ARCH_CONF, print, False)
        run.assert_not_called()

assert invoke("arch", ["repo", "on", "x;y"])[0] == 1
assert "Say it like this" in invoke("arch", ["repo", "wipe", "x"])[1]
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "pacman.conf").write_text(ARCH_CONF)
    manager["backend"] = arch  # invoke() loads the module again; this one is patched
    stream = io.StringIO()
    with patch.dict(arch_globals, {"PACMAN_CONF": Path(tmp) / "pacman.conf"}), \
            contextlib.redirect_stdout(stream):
        status = cli(["repos"])
    text = stream.getvalue()
    assert status == 0 and "core: on, Arch's mirrors" in text and "multilib: off" in text, text
# Arch's news before a full update: only what came after the last full upgrade, in plain words;
# nothing for other changes, and nothing (no waiting) without the internet.
arch_globals = arch.change.__globals__
FEED = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Arch Linux: Recent news updates</title>
<item><title>foo 2.0 needs a manual step</title>
<description>&lt;p&gt;Remove &lt;code&gt;foo-old&lt;/code&gt; first, then update.&lt;/p&gt;</description>
<pubDate>Mon, 21 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Older news</title><description>old</description>
<pubDate>Tue, 01 Dec 2026 10:00:00 -0000</pubDate></item>
</channel></rss>"""
reply = MagicMock()
reply.__enter__.return_value = reply
reply.read.return_value = FEED
ask_update = "Update the whole Arch system from its configured repositories?"


def full_update(when, done=True):
    """What pacman writes down for one. An update that failed, or that the person did not want
    after all, ends after the second line."""
    lines = ["[PACMAN] Running 'pacman -Syu'", "[PACMAN] starting full system upgrade"]
    lines += ["[ALPM] transaction started", "[ALPM] transaction completed"] if done else []
    return "".join(f"[{when}] {line}\n" for line in lines)


with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "pacman.log"
    # The full update of December 22 came to nothing, and the program put on after it is no full
    # update either: the news of December 21 is still to read.
    log.write_text("[2026-11-01T09:00:00-0600] [PACMAN] Running 'pacman -S base'\n"
                   + full_update("2026-12-10T09:00:00-0600")
                   + full_update("2026-12-22T09:00:00-0600", done=False)
                   + "[2026-12-22T09:05:00-0600] [PACMAN] Running 'pacman -S vim'\n"
                   "[2026-12-22T09:05:01-0600] [ALPM] transaction completed\n")
    with patch.dict(arch_globals, {"PACMAN_LOG": log}), \
            patch("urllib.request.urlopen", return_value=reply):
        text = arch.question("update", [])
        assert text.endswith(ask_update), text
        assert "December 21, 2026: foo 2.0 needs a manual step. Remove foo-old first, then update." in text, text
        assert "Older news" not in text and "<" not in text, text
        assert "foo 2.0" in arch.question("add", ["vim"])
        assert arch.question("remove", ["vim"]) == "Remove vim from this computer?"
        # Updated since the news: nothing to read.
        log.write_text(full_update("2026-12-22T09:00:00+0000"))
        assert arch.question("update", []) == ask_update
        # A new computer, never fully updated: the news since its log began.
        log.write_text("[2026-11-30T09:00:00-0600] [PACMAN] Running 'pacstrap'\n")
        text = arch.question("update", [])
        assert "foo 2.0" in text and "Older news" in text and text.index("foo 2.0") < text.index("Older news")
    with patch.dict(arch_globals, {"PACMAN_LOG": log}):
        assert arch.question("update", []) == ask_update  # offline

# The install disc leaves no lists of programs. Then nothing can be found or installed, and no app
# updated, until each software source gave its list. Those that are there stay as they are.
with tempfile.TemporaryDirectory() as tmp:
    lists, conf, log = Path(tmp) / "sync", Path(tmp) / "pacman.conf", Path(tmp) / "pacman.log"
    lists.mkdir()
    conf.write_text("[options]\n" + "".join(f"\n[{name}]\nServer = https://{name}.example\n"
                                            for name in ("core", "extra", "jenux", "sona")))
    log.write_text("[2026-12-25T09:00:00-0600] [PACMAN] Running 'pacman -Rdd calamares'\n")  # by the installer
    fetched, dead, ran = [], {"jenux"}, []
    here = {"bash": "1-1", "sona-jukebox": "1-1", "talking-maps": "1-1", "virtual-cables": "1-1"}
    new = {name: "2-1" for name in here}
    needs = {"virtual-cables": ["python-brand-new"]}  # new in Arch
    gone, clash, upset, once = set(), set(), set(), set()

    def pacman(command, **how):
        """pacman with four software sources, of which one never answers."""
        text, code, said = "", 0, ""
        if command[0] == "timeout":
            assert command[1:3] == ["--signal=INT", "--kill-after=30"]
            command = command[4:]
        used = conf.read_text()
        if "--config" in command:
            used = Path(command[command.index("--config") + 1]).read_text()
        on = [name for name in re.findall(r"^\[(\w+)\]$", used, re.M) if name != "options"]
        there = [name for name in on if (lists / f"{name}.db").exists()]
        without = [name for name in on if name not in there]
        said = "".join(f"warning: database file for '{name}' does not exist (use '-Sy' to download)\n"
                       for name in without)
        names = command[command.index("--") + 1:] if "--" in command else []
        if command[0] == "pacman-conf":
            said = ""
            text = {"DBPath": tmp + "/\n", "--repo-list": "\n".join(on), "HookDir": "/etc/pacman.d/hooks/\n",
                    "--repo": f"Server = https://{'sonalinux.com/arch' if command[2:3] == ['sona'] else 'x.example'}\n",
                    "CacheDir": tmp + "\n",
                    None: f"RootDir = /\nDBPath = {tmp}/\nNoUpgrade = x\n"}[(command[1:] or [None])[0]]
        elif command[1] == "-Sy":
            assert "NoUpgrade" not in used and used.startswith("[options]\nRootDir = /\n"), used
            name, = on  # one source and no other
            fetched.append(name)
            code = 1 if name in dead or name in once else 0
            once.discard(name)
            code or (lists / f"{name}.db").touch()
        elif command[1] == "-Slq":
            text = ("nano\n" if "extra" in there else "") + ("\n".join(new) if "sona" in there else "")
        elif command[1] == "-Sl":
            text = "".join(f"{name} {name}-thing 1-1\n" for name in there if name in on)
        elif command[1] == "-Ss":
            text = "extra/nano 9-1\n    Editor\n" if "extra" in there and command[-1] in ("nano", "never") else ""
            code = 0 if text else 1
        elif command[1] in ("-Qq", "-Qqe"):
            text = "".join(f"{name}\n" for name in here)
        elif command[1] == "-Q":
            text = "".join(f"{name} {version}\n" for name, version in here.items())
        elif command[1] == "-Qlq":
            text = f"/usr/bin/{command[2]}\n"
        elif command[1] == "-Qi":
            said, code = "error: package was not found\n", 1
        elif command[1] == "-Si":
            said, code = said + "error: package was not found\n", 1
        elif command[1] == "-T":
            text = "".join(f"{name}\n" for name in names if name not in here)
            code = 127 if text else 0
        elif command[1] == "-Qu":
            text = "".join(f"{name} {here[name]} -> {new[name]}\n" for name in here if here[name] != new[name]
                           and ("core" if name == "bash" else "sona") in there)
            code = 0 if text else 1
        elif without:  # as pacman has it: with any of them missing it works out no change
            said, code = "error: failed to prepare transaction (could not find database)\n", 1
        elif command[1:3] == ["-S", "--print"]:
            text = "\n".join([*names, *needs.get(names[0], ())]) + "\n"
        elif command[1] == "-Sp":
            words = command[command.index("--print-format") + 1]
            text = "".join(words.replace("%n", name).replace("%v", "9-1").replace("%r", "extra").replace("%s", "2048")
                           .replace("%f", f"{name}-9-1-x86_64.pkg.tar.zst") + "\n" for name in names)
        elif command[1] == "-Sw":
            code = 1 if gone.intersection(names) else 0
        elif command[1:3] == ["-S", "--needed"]:
            ran.append(names)
            code = 1 if clash.intersection(names) else 0
            how["stdout"].write("error: failed to commit transaction (conflicting files)\n" if code else
                                "error: command failed to execute correctly\n" if upset.intersection(names) else "done\n")
            code or here.update({name: new[name] for name in names})
        else:
            raise AssertionError(command)
        return subprocess.CompletedProcess(command, code, text, said)

    def update_apps():
        """What happens to the apps, by the first letters of the words for it."""
        ran.clear()
        plan = arch.update_apps(told.append, lambda files: set())
        return {what: names for what, names in plan.items() if names}

    def picks(opened=True):
        """Whether each of Sona's picks can be had, as Sona Manager sees it when it is opened
        (or, not opened: in the window that was open all the time)."""
        if opened:
            arch.refresh()
        return {p["id"]: p["available"] for p in arch.catalog()}

    def said_of(name):
        """What Sona Manager says of this pick's state."""
        arch.refresh()
        return manager["removable_state"]({p["id"]: p for p in arch.catalog()}[name])
    told = []
    (Path(tmp) / "catalog.json").write_text(json.dumps(
        [{"id": name, "name": name, "about": "x"} for name in ("nano", "nowhere", "jukebox")]))
    with patch("subprocess.run", side_effect=pacman), patch.dict(arch_globals, {
            "DATA": Path(tmp),
            "HOOK_SCRATCH": tmp, "PACMAN_CONF": conf, "PACMAN_LOG": log, "PACMAN_OUTPUT": Path(tmp) / "said",
            "PENDING": Path(tmp) / "none", "STATE": Path(tmp) / "state", "SNAP_CONFIG": Path(tmp) / "none"}):
        shop = arch_globals["software"]()
        patch.object(shop, "aur_info", side_effect=lambda names: {
            "thing": {"Name": "thing", "Version": "1-1", "Depends": ["nano"]}} if names == ["thing"] else {}).start()
        try:
            arch.search(["nano"])
        except RuntimeError as e:
            assert "no list of Arch's programs yet" in str(e), e
            assert "first line of Programs" in str(e) and "sona repo lists" in str(e), e  # how to get it
        else:
            raise AssertionError("nothing was said")
        assert shop.everything() == [] and arch.without_list() == ["core", "extra", "jenux", "sona"]
        # Nobody can say yet what this computer can get. Until December 26, 2026 Sona Manager said
        # "not available in your Arch repositories" of every pick of Sona's, and refused them all.
        assert arch.no_lists_yet() and picks() == {"nano": None, "nowhere": None, "sona-jukebox": None}
        assert "not available" not in said_of("nano") + said_of("nowhere"), said_of("nano")
        assert "Enter picks it to install" in said_of("nano"), said_of("nano")
        for work in (lambda: arch.plan_add(["nano"]), lambda: arch.aur_plan(["thing"]), lambda: shop.needs("nano"),
                     lambda: arch.download_trial("nano"), lambda: arch.try_program("nano", told.append)):
            refuses(work, "no list of Arch's programs yet")  # and before any password is asked for
        assert arch.time_to_ask()  # a new computer is as old as its install disc
        dead.add("extra")  # without Arch's own, no app either: is this one good enough for it?
        for work in (update_apps, lambda: arch.change("add", ["nano"], told.append)):
            try:
                work()
            except RuntimeError as e:
                assert "lists of Arch's programs. Is the internet" in str(e), e
            else:
                raise AssertionError("it went on without Arch's lists")
        dead.discard("extra")
        with patch.object(arch, "transaction", return_value=False) as go:
            assert "Installed" in arch.change("add", ["nano"], lambda line: None)
        assert fetched == ["core", "extra", "extra", "extra", "jenux", "sona"], fetched
        assert go.call_args.args[:2] == ("add", ["nano"])
        # A window that was open while the lists came (a job of the computer gets them) knows it.
        assert picks(opened=False) == {"nano": True, "nowhere": None, "sona-jukebox": True}, picks(opened=False)
        assert arch.search(["nano"]) == [("nano", "9-1", "Editor")] and arch.search(["nothing"]) == []
        assert [row["name"] for row in shop.everything()] == ["nano"]
        # With a single source that has given no list, pacman works out no change of anything
        # ("could not find database", tried with pacman 7.1). All the same, a program can be
        # installed or tried, and one from the AUR be built: that source is left out.
        assert arch.without_list() == ["jenux"]
        assert arch.plan_add(["nano"]) == ([("nano", "9-1", "extra")], "2.0 KB")
        repo, order = arch.aur_plan(["thing"])
        assert repo == ["base-devel", "nano"] and [item["name"] for item in order] == ["thing"], (repo, order)
        (Path(tmp) / "nano-9-1-x86_64.pkg.tar.zst").touch()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            arch.download_trial("nano")
        assert out.getvalue() == f"Trial target: {tmp}/nano-9-1-x86_64.pkg.tar.zst\n", out.getvalue()
        refuses(lambda: shop.needs("nowhere"), "No repository or the AUR has")
        # What none of the others has may be in the source that has no list, and is said so.
        assert not arch.no_lists_yet() and picks() == {"nano": True, "nowhere": None, "sona-jukebox": True}
        # An edition picks only what is there for sure: one that isn't found would stop them all.
        assert arch.edition_picks(False) == ({"nano": "nano"}, " Unavailable in your repositories: nowhere. The "
            "software source jenux did not answer, so what only it has can't be found yet."), arch.edition_picks(False)
        try:
            arch.change("add", ["nowhere"], lambda line: None)
        except RuntimeError as e:
            assert "Not found" in str(e) and "nowhere" in str(e) and "jenux" in str(e), e
        else:
            raise AssertionError("nothing was said")
        # The lists that are missing can be asked for alone (All Software's first line does it).
        del fetched[:]
        assert "jenux did not" in arch.change("repo", ["lists"], lambda line: None) and fetched == ["jenux"], fetched
        dead.discard("jenux")
        text = arch.change("repo", ["lists"], lambda line: None)
        assert "lists of programs" in text and "jenux" not in text and arch.without_list() == [], text
        # With all of them there, what is in none of them can't be had.
        assert picks(opened=False) == picks() == {"nano": True, "nowhere": False, "sona-jukebox": True}
        assert arch.edition_picks(False) == ({"nano": "nano"}, " Unavailable in your repositories: nowhere.")
        # Another thread of the window may forget what is known just while it is read.
        with patch.object(arch, "without_list", side_effect=lambda: arch.refresh() or []):
            assert picks() == {"nano": True, "nowhere": False, "sona-jukebox": True}
        # A list that could not be read (it is damaged, say) says nothing, until a new one is there.
        with patch.object(arch, "without_list", side_effect=RuntimeError("could not read it")):
            assert picks() == {"nano": None, "nowhere": None, "sona-jukebox": None}
        os.utime(lists / "extra.db", (time.time() + 9,) * 2)
        assert picks(opened=False) == {"nano": True, "nowhere": False, "sona-jukebox": True}, picks(opened=False)
        assert "not available" in said_of("nowhere") and "Enter picks it" in said_of("nano")
        assert conf.read_text().count("Server") == 4 and not (Path(tmp) / "state").exists()  # nothing else changed
        (lists / "jenux.db").unlink()
        dead.add("jenux")
        # From now on: only the one that has none is asked again. It is left out, and that is said.
        del fetched[:]
        assert arch.lists_ahead()
        assert update_apps() == {"update": ["sona-jukebox", "talking-maps"], "failed": ["virtual-cables"]}
        assert fetched == ["jenux", "sona"] and ran == [["sona-jukebox", "talking-maps"]], (fetched, ran)
        assert "The software source jenux did not work" in told[-1], told
        # Once the whole system was updated after those lists came, a new package may come too.
        log.write_text(full_update(f"{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%dT%H:%M:%S}+0000"))
        for name in ("core", "extra"):
            os.utime(lists / f"{name}.db", (time.time() - 3600,) * 2)
        assert not arch.lists_ahead() and not arch.time_to_ask()
        assert update_apps() == {"update": ["virtual-cables"]}
        # One app whose file is gone, and one that can't be installed: the others get theirs.
        new.update({name: "3-1" for name in new if name != "bash"})
        gone.add("talking-maps"), clash.add("sona-jukebox")
        assert update_apps() == {"update": ["virtual-cables"], "later": ["talking-maps", "sona-jukebox"]}
        assert ran == [["sona-jukebox", "virtual-cables"], ["sona-jukebox"], ["virtual-cables"]], ran
        assert any("sona-jukebox could not be updated. Pacman failed" in line for line in told), told
        assert told[-1].startswith("Updated: virtual-cables."), told
        try:
            update_apps()  # none of them can be installed: that is no "tries again"
        except RuntimeError as e:
            assert "conflicting files" in str(e) and arch.stuck == ["sona-jukebox"], (e, arch.stuck)
        else:
            raise AssertionError("nothing was said")
        # An error after the change (a hook that failed) is said, and nothing is done twice for it.
        gone.clear(), clash.clear(), upset.add("sona-jukebox")
        try:
            update_apps()
        except RuntimeError as e:
            assert "error after processing packages" in str(e), e
        else:
            raise AssertionError("nothing was said")
        assert ran == [["sona-jukebox", "talking-maps"]], ran
        # Sona's own list came only with the second try: it is used all the same.
        upset.clear(), once.add("sona"), fetched.clear()
        (lists / "sona.db").unlink()
        new["talking-maps"] = "4-1"
        assert update_apps() == {"update": ["talking-maps"]} and fetched == ["jenux", "sona", "sona"], fetched
        arch.left_out = []
        dead.add("sona")
        try:
            update_apps()
        except RuntimeError as e:
            assert "list of Sona's apps" in str(e), e
        else:
            raise AssertionError("it went on without Sona's list")

# At login (sona notify) Arch's updates are asked about once a week, not each day that something
# is new, and a few of the packages are named, not hundreds.
with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "pacman.log"
    now = datetime.datetime.now(datetime.timezone.utc)
    with patch.dict(arch_globals, {"PACMAN_LOG": log}):
        assert arch.time_to_ask()  # nobody knows when the last update was
        for days, ask in ((8, True), (6, False)):
            when = now - datetime.timedelta(days=days)
            log.write_text(full_update(f"{when:%Y-%m-%dT%H:%M:%S}+0000")
                           + full_update(f"{now:%Y-%m-%dT%H:%M:%S}+0000", done=False))
            assert arch.time_to_ask() is ask, days
assert arch.what_is_new(["vim"]) == "vim"
menu = Mock(desktop_entries=Mock(return_value={"thunar": "", "firefox": ""}))
with patch.dict(arch_globals, {"software": lambda: menu}):
    said = arch.what_is_new(["acl", "bash", "curl", "dbus", "expat", "firefox", "thunar"])
    assert said == "7 packages, acl, bash, curl, firefox and thunar among them", said


class Enough(Exception):
    """The first five minutes are over."""


def notify(**parts):
    """sona notify on Arch, up to its first look at the news of the apps."""
    def nap(seconds):
        if seconds == 300:
            raise Enough
    done = {name: Mock(return_value=[]) for name in (
        "clear_interrupted_assist", "note_session_system", "cloud_accounts", "old_help_key_once",
        "google_notice_once", "show_whats_new_after_update", "guest_tools_offer", "app_update_notice")}
    done["toast"] = Mock(return_value=True)
    done.update(parts)
    with patch.dict(manager, done), patch("time.sleep", side_effect=nap):
        try:
            assert cli(["notify"]) == 0
        except Enough:
            pass
    return done


# Between its looks it only sleeps, until it has shown a window. From then on the accessibility
# bus asks it things. So whatever takes long is done beside GLib's main loop, which answers.
with patch("time.sleep") as sleep, patch.dict(sys.modules):
    answering, here = manager["answering"], threading.current_thread()
    sys.modules.pop("gi.repository.Gtk", None)
    assert answering(threading.current_thread) is here
    glib = Mock()
    sys.modules.update({"gi": Mock(), "gi.repository": Mock(GLib=glib), "gi.repository.Gtk": Mock()})
    loop = glib.MainLoop.return_value
    assert answering(threading.current_thread) is not here
    loop.run.assert_called_once_with()
    glib.idle_add.assert_called_once_with(loop.quit)
    manager["rest"](300)
    sleep.assert_called_once_with(300)
    for trouble in (RuntimeError("no internet"), SystemExit("no flake")):
        try:
            answering(Mock(side_effect=trouble))
        except (RuntimeError, SystemExit) as e:
            assert e is trouble
        else:
            raise AssertionError("the trouble was swallowed")
    assert glib.idle_add.call_count == 4  # it never waits for good
with tempfile.TemporaryDirectory() as tmp, \
        patch.dict(manager, {"STATE_DIR": tmp, "LAST_CHECK": str(Path(tmp) / "last"),
                             "PENDING_UPDATES": str(Path(tmp) / "pending")}):
    with patch.object(arch, "time_to_ask", return_value=False), patch.object(arch, "updates") as look:
        done = notify()
        assert not look.called and not done["toast"].called
        assert done["app_update_notice"].called and done["show_whats_new_after_update"].called
        # These two are about NixOS's own ways.
        assert not done["guest_tools_offer"].called and not done["note_session_system"].called
        # While the window with what is new is open, nothing talks over it, for ten minutes at most.
        for closed, looks in (([None, None, 0], 3), ([None] * 400, 300)):
            window, told = Mock(poll=Mock(side_effect=closed)), []
            notify(show_whats_new_after_update=Mock(return_value=window),
                   app_update_notice=lambda window=window, told=told: told.append(window.poll.call_count))
            assert told == [looks], told
    with patch.object(arch, "time_to_ask", return_value=True), \
            patch.object(arch, "updates", return_value=[]):
        assert notify()["toast"].call_args.args[0] == "Sona is up to date"
        with patch.object(arch, "left_out", ["friends"], create=True):
            said = " ".join(notify()["toast"].call_args.args)
            assert "Nothing to install was found" in said and "friends" in said, said
        with patch("os.path.isdir", side_effect=lambda path: path == "/run/archiso"):
            assert not notify()["app_update_notice"].called  # the install disc
    # A package on hold stops every update of the whole system. Then there is nothing to ask: a
    # notice says why, once a week, not at each login.
    with patch.object(arch, "time_to_ask", return_value=True), \
            patch.object(arch, "updates", return_value=["bash", "linda"]), \
            patch.object(arch, "holds", return_value={"linda", "vim"}), \
            patch.dict(manager, {"HOLDS_TOLD": str(Path(tmp) / "told")}):
        notify(toast=Mock(return_value=False))  # nobody saw this one: it comes again
        said = " ".join(notify()["toast"].call_args.args)
        assert "bash and linda. linda is on hold" in said and "release the hold" in said, said
        assert not notify()["toast"].called
        os.utime(Path(tmp) / "told", (1, 1))
        assert notify()["toast"].called
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            assert cli(["check"]) == 10
        assert "linda is on hold" in said.getvalue() and "Run sona update" not in said.getvalue()
        with patch.object(arch, "holds", return_value={"vim"}):
            assert arch.holds_in_the_way(["bash", "linda"]) == ""
    # What was found and not installed is kept for the button of the Updates page, until the
    # system is updated, also in another way: with pacman in a terminal, say.
    log, pending = Path(tmp) / "pacman.log", Path(tmp) / "pending"
    with patch.dict(arch_globals, {"PACMAN_LOG": log}):
        assert manager["pending_updates"]() == ""
        manager["set_pending_updates"]("7 packages, vim among them")
        os.utime(pending, (now.timestamp() - 3600,) * 2)
        early = now - datetime.timedelta(hours=2)
        log.write_text(full_update(f"{early:%Y-%m-%dT%H:%M:%S}+0000")
                       + full_update(f"{now:%Y-%m-%dT%H:%M:%S}+0000", done=False))
        assert manager["pending_updates"]() == "7 packages, vim among them"
        log.write_text(full_update(f"{now:%Y-%m-%dT%H:%M:%S}+0000"))
        assert manager["pending_updates"]() == "" and not pending.exists()
        pending.write_text('["bash", "vim"]')  # as Sona wrote it before
        os.utime(pending, (now.timestamp() + 60,) * 2)
        assert manager["pending_updates"]() == "bash, vim"

# The AUR's newer versions are never built by themselves, so they are said: in Check for updates,
# after an update, and in a notice once for each version, once a week at most.
aur = Mock(aur_outdated=Mock(return_value=[("google-chrome", "142.0-1", "143.0-1")]))
with patch.dict(arch_globals, {"software": lambda: aur}), tempfile.TemporaryDirectory() as tmp:
    said = manager["what_waits"]()
    assert said == ("The AUR has a newer version of google-chrome. You can update it in Sona "
                    "Manager, All Software: Update AUR packages."), said
    with patch.object(arch, "updates", return_value=[]), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        assert cli(["check"]) == 0
    assert said in out.getvalue() and "Everything else is up to date." in out.getvalue(), out.getvalue()
    with patch.dict(manager, {"WAITS_TOLD": str(Path(tmp) / "told"), "toast": Mock(return_value=True)}):
        def told():
            """What the notice says now, or None."""
            manager["toast"].reset_mock()
            manager["tell_what_waits"]()
            return manager["toast"].call_args and manager["toast"].call_args.args[1]
        manager["toast"].return_value = False
        assert told() == said and manager["tell_what_waits"]() is False
        manager["toast"].return_value = True  # nobody saw it until now
        assert told() == said and told() is None and manager["tell_what_waits"]() is True
        aur.aur_outdated.return_value = [("google-chrome", "142.0-1", "144.0-1")]
        assert told() is None  # a newer one still, in the same week
        week = json.loads((Path(tmp) / "told").read_text())
        (Path(tmp) / "told").write_text(json.dumps(dict(week, time=week["time"] - 8 * 86400)))
        assert told() == said and told() is None
        aur.aur_outdated.return_value = []
        assert told() is None
    # Whatever goes wrong with asking, an update that worked isn't said to have failed.
    for trouble in (RuntimeError("no internet"), KeyError("rev"), http.client.IncompleteRead(b"")):
        aur.aur_outdated.side_effect = trouble
        assert manager["what_waits"]() == "", trouble

# On NixOS the same of Sona Community. It looks at any moment, so it must forget nothing (installed).
shop = Mock(installed=Mock(return_value={"hello": {"rev": "a"}}),
            waiting=Mock(return_value=[(["hello b"], "Sona Community has a newer version of hello.", False)]))
with patch.dict(manager, {"community_module": lambda: shop, "backend": manager["NixOSBackend"]()}):
    assert manager["what_waits"]() == "Sona Community has a newer version of hello."
    shop.installed.assert_called_once_with(forget=False)
    shop.waiting.assert_called_once_with(shop.load_catalog.return_value, shop.installed.return_value)
    shop.installed.return_value = {}  # nobody asks GitHub for a computer that has none
    assert manager["what_waits"]() == "" and shop.load_catalog.call_count == 1


def asked_after(hours, *answers):
    """The hours of a login that long in which it is asked what waits, when the first times go so."""
    start, clock, asked, answers = time.time(), [0], [], list(answers)

    def nap(seconds):
        clock[0] += seconds
        if clock[0] > hours * 3600:
            raise Enough

    def tell():
        asked.append(round(clock[0] / 3600))
        answer = answers.pop(0) if answers else True
        if isinstance(answer, Exception):
            raise answer
        return answer
    quiet = {name: Mock(return_value=[]) for name in (
        "clear_interrupted_assist", "cloud_accounts", "old_help_key_once", "google_notice_once",
        "show_whats_new_after_update", "app_update_notice", "check_once")}
    with patch.dict(manager, quiet | {"tell_what_waits": tell}), patch("time.sleep", nap), \
            patch("time.time", lambda: start + clock[0]), patch("time.monotonic", lambda: clock[0]), \
            contextlib.redirect_stderr(io.StringIO()):
        try:
            cli(["notify"])
        except Enough:
            return asked


# Once a day while the person is logged in, and in the next hour again if it didn't work. (Tied to
# the clock of the update check, it was once an hour on Arch, where that one mostly rests.)
assert asked_after(50) == [0, 20, 40], asked_after(50)
assert asked_after(50, OSError("no internet"), False) == [0, 1, 2, 22, 42]

# Package upkeep with no terminal: new versions of settings files (.pacnew), pacman's lock and
# the package keys.
with tempfile.TemporaryDirectory() as tmp:
    etc, state = Path(tmp) / "etc", Path(tmp) / "state"
    (etc / "pacman.d").mkdir(parents=True)
    (etc / "a.conf").write_text("mine\n")
    (etc / "a.conf.pacnew").write_text("new\n")
    (etc / "pacman.d" / "mirrorlist.pacnew").write_text("Server = x\n")
    (Path(tmp) / "outside.pacnew").write_text("no\n")
    (etc / "link.pacnew").symlink_to(Path(tmp) / "outside.pacnew")
    with patch.dict(arch_globals, {"ETC_ROOT": etc, "STATE": state, "PENDING": Path(tmp) / "rollback"}):
        assert arch.pacnews() == [str(etc / "a.conf.pacnew"), str(etc / "link.pacnew"),
                                  str(etc / "pacman.d" / "mirrorlist.pacnew")], arch.pacnews()
        for bad in (["keep", str(etc / "link.pacnew")], ["keep", str(Path(tmp) / "outside.pacnew")],
                    ["keep", str(etc / "a.conf")], ["use", str(etc / "pacman.d/../../outside.pacnew")],
                    ["wipe", str(etc / "a.conf.pacnew")], ["keep"]):
            refuses(lambda: validate("pacnew", bad), "Say it like this")
        assert "Keep your" in arch.question("pacnew", ["keep", str(etc / "a.conf.pacnew")])
        assert "Kept your" in arch.change("pacnew", ["keep", str(etc / "pacman.d" / "mirrorlist.pacnew")], print)
        assert not (etc / "pacman.d" / "mirrorlist.pacnew").exists()
        assert "the new version now" in arch.change("pacnew", ["use", str(etc / "a.conf.pacnew")], print)
        assert (etc / "a.conf").read_text() == "new\n" and not (etc / "a.conf.pacnew").exists()
        assert (state / "pacnew-replaced" / "a.conf").read_text() == "mine\n"
        (Path(tmp) / "db.lck").touch()
        with patch.object(arch, "query", return_value=[tmp]), \
                patch.object(arch, "pacman_running", return_value=["pacman"]):
            refuses(lambda: arch.change("unlock", [], print), "pacman is still running")
            assert (Path(tmp) / "db.lck").exists()
            arch.pacman_running.return_value = []
            assert "lock is removed" in arch.change("unlock", [], print)
            assert not (Path(tmp) / "db.lck").exists()
            assert "not locked" in arch.change("unlock", [], print)
        refuses(lambda: validate("unlock", ["now"]), "Unexpected")
        rings = Path(tmp) / "keyrings"
        rings.mkdir()
        for k in ("archlinux", "sona-archive", "stormux"):
            (rings / (k + ".gpg")).touch()
        (Path(tmp) / "pubring.kbx").touch()
        with patch.dict(arch_globals, {"KEYRINGS": rings}), \
                patch.object(arch, "query", side_effect=lambda c, *a, **k: [tmp] if c[0] == "pacman-conf" else []) as query, \
                patch.object(arch, "change", wraps=arch.change) as change, \
                patch.object(arch, "transaction", return_value=False) as transaction, \
                patch.dict(arch_globals, {"SNAP_CONFIG": Path(tmp) / "no-snapper"}):
            text = arch.upkeep_change("keyring-fix", [], print)
            commands = [c.args[0] for c in query.call_args_list if c.args[0][0] != "pacman-conf"]
            assert commands[0] == ["pacman-key", "--populate", "archlinux", "sona-archive", "stormux"], commands
            assert commands[1][:2] == ["pacman", "-Sy"] and commands[1][-1] == "archlinux-keyring", commands
            assert ["pacman-key", "--init"] not in commands
            transaction.assert_called_once_with("update", [], print)
            assert text.startswith("The package keys are made again. Arch update completed."), text
        assert "signatures" in arch.question("keyring-fix", [])

# Arch's mirrors with no terminal: the fastest from Arch's mirror status (by country or anywhere),
# tried here with rankmirrors, checked by pacman, and back to the list before.
STATUS = {"urls": [
    {"url": "https://fast.example/arch/", "protocol": "https", "active": True, "completion_pct": 1.0,
     "score": 0.5, "country_code": "DE", "country": "Germany"},
    {"url": "https://slow.example/arch/", "protocol": "https", "active": True, "completion_pct": 1.0,
     "score": 3.0, "country_code": "DE", "country": "Germany"},
    {"url": "https://old.example/arch/", "protocol": "https", "active": True, "completion_pct": 0.5,
     "score": 0.1, "country_code": "DE", "country": "Germany"},
    {"url": "http://plain.example/arch/", "protocol": "http", "active": True, "completion_pct": 1.0,
     "score": 0.1, "country_code": "DE", "country": "Germany"},
    {"url": "https://us.example/arch/", "protocol": "https", "active": True, "completion_pct": 1.0,
     "score": 1.0, "country_code": "US", "country": "United States"},
    {"url": "https://bad.example/a b/", "protocol": "https", "active": True, "completion_pct": 1.0,
     "score": 0.2, "country_code": "US", "country": "United States"}]}
reply = MagicMock()
reply.__enter__.return_value = reply
reply.read.return_value = json.dumps(STATUS).encode()
with patch("urllib.request.urlopen", return_value=reply):
    assert [u["url"] for u in arch.mirror_status()] == [
        "https://fast.example/arch/", "https://slow.example/arch/", "https://us.example/arch/"]
    assert arch.mirror_countries() == [("DE", "Germany"), ("US", "United States")]
for args in (["fastest", "DE"], ["fastest", "all"], ["undo"]):
    validate("mirrors", args)
for args in ([], ["fastest"], ["fastest", "de"], ["fastest", "DEU"], ["fastest", "DE", "x"], ["undo", "x"]):
    refuses(lambda: validate("mirrors", args), "Say it like this")
assert "in DE" in arch.question("mirrors", ["fastest", "DE"])
with tempfile.TemporaryDirectory() as tmp:
    mirrorlist, conf = Path(tmp) / "mirrorlist", Path(tmp) / "pacman.conf"
    mirrorlist.write_text("## Worldwide\nServer = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n#Server = https://x/\n")
    conf.write_text(ARCH_CONF.replace("/etc/pacman.d/mirrorlist", str(mirrorlist)))
    seen = []
    ranked = subprocess.CompletedProcess([], 0, "# ranked\nServer = https://slow.example/arch/$repo/os/$arch\n"
                                         "Server = https://fast.example/arch/$repo/os/$arch\n", "")
    with patch.dict(arch_globals, {"MIRRORLIST": mirrorlist, "PACMAN_CONF": conf, "STATE": Path(tmp) / "state",
                                   "SCRATCH": tmp, "PENDING": Path(tmp) / "rollback"}), \
            patch("urllib.request.urlopen", return_value=reply), \
            patch("shutil.which", return_value="/usr/bin/rankmirrors"), \
            patch("subprocess.run", return_value=ranked) as run, \
            patch.object(arch, "check_sources", side_effect=lambda text, log, sync: seen.append(
                Path(re.search(r"^Include = (\S+)", text, re.M)[1]).read_text())):
        assert arch.mirror_list() == ["https://geo.mirror.pkgbuild.com/$repo/os/$arch"]
        text = arch.change("mirrors", ["fastest", "DE"], print)
        assert text.endswith("slow.example, fast.example."), text
        assert run.call_args.args[0][:5] == ["rankmirrors", "-n", "6", "-m", "3"]
        tried = Path(run.call_args.args[0][-1]).name
        assert tried.startswith("sona-mirrors-"), tried
        assert arch.mirror_list() == ["https://slow.example/arch/$repo/os/$arch",
                                      "https://fast.example/arch/$repo/os/$arch"]
        assert "Server = https://fast.example/arch/$repo/os/$arch" in seen[-1]  # pacman tried the new list
        refuses(lambda: arch.change("mirrors", ["fastest", "FR"], print), "no up-to-date https mirror in FR")
        arch.change("mirrors", ["undo"], print)
        assert arch.mirror_list() == ["https://geo.mirror.pkgbuild.com/$repo/os/$arch"]
        # A list pacman can't read through is not kept.
        arch.check_sources.side_effect = RuntimeError("could not all be read")
        refuses(lambda: arch.change("mirrors", ["fastest", "US"], print), "could not all be read")
        assert arch.mirror_list() == ["https://geo.mirror.pkgbuild.com/$repo/os/$arch"]

# An older version of a package: from the package cache and the Arch Linux Archive, older ones
# only, newest first; then pacman -U of that one file, with a restore point first.
def fake_vercmp(command, *a, **k):
    if command[0] == "vercmp":
        key = lambda v: [int(x) for x in re.findall(r"[0-9]+", v)]
        a_, b_ = key(command[1]), key(command[2])
        return subprocess.CompletedProcess(command, 0, str((a_ > b_) - (a_ < b_)), "")
    return subprocess.CompletedProcess(command, 0, "", "")
LISTING = (b'<a href="nano-8.1-1-x86_64.pkg.tar.zst">x</a> <a href="nano-8.1-1-x86_64.pkg.tar.zst.sig">x</a>'
           b'<a href="nano-8.2-1-x86_64.pkg.tar.zst">x</a> <a href="nano-9.0-1-x86_64.pkg.tar.zst">x</a>'
           b'<a href="nano-syntax-1.0-1-any.pkg.tar.zst">x</a>')
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp) / "pkg"
    cache.mkdir()
    (cache / "nano-8.3-1-x86_64.pkg.tar.zst").write_text("cached")
    (cache / "nano-9.0-1-x86_64.pkg.tar.zst").write_text("installed one")
    (cache / "nanox-1.0-1-x86_64.pkg.tar.zst").write_text("other")
    def fake_query(command, *a, **k):
        return {"pacman-conf": [str(cache)], "pacman": ["nano 9.0-1"]}[command[0]]
    listing = MagicMock()
    listing.__enter__.return_value = listing
    listing.read.return_value = LISTING
    with patch.dict(arch_globals, {"SNAP_CONFIG": Path(tmp) / "no-snapper", "PENDING": Path(tmp) / "rollback"}), \
            patch.object(arch, "query", side_effect=fake_query), \
            patch("subprocess.run", side_effect=fake_vercmp), \
            patch("urllib.request.urlopen", return_value=listing), \
            patch.object(arch, "transaction", return_value=False) as transaction:
        assert arch.versions("nano") == [("8.3-1", "the package cache"), ("8.2-1", "the Arch Linux Archive"),
                                         ("8.1-1", "the Arch Linux Archive")], arch.versions("nano")
        text = arch.change("downgrade", ["nano", "8.3-1"], print)
        transaction.assert_called_once_with("downgrade", [str(cache / "nano-8.3-1-x86_64.pkg.tar.zst")], print)
        assert text.startswith("nano is at version 8.3-1 now."), text
        refuses(lambda: arch.change("downgrade", ["nano", "7.0-1"], print), "isn't in the package cache")
        # From the archive: the file and its signature are fetched into the cache first.
        listing.read.side_effect = [LISTING, LISTING, LISTING]
        downloads = []
        def fetch(url, *a, **k):
            if isinstance(url, str) and url.endswith((".zst", ".sig")):
                downloads.append(url)
                return io.BytesIO(b"package bytes")
            return listing
        with patch("urllib.request.urlopen", side_effect=fetch):
            arch.change("downgrade", ["nano", "8.1-1"], print)
        assert downloads == ["https://archive.archlinux.org/packages/n/nano/nano-8.1-1-x86_64.pkg.tar.zst",
                             "https://archive.archlinux.org/packages/n/nano/nano-8.1-1-x86_64.pkg.tar.zst.sig"], downloads
        assert (cache / "nano-8.1-1-x86_64.pkg.tar.zst").read_bytes() == b"package bytes"
        assert transaction.call_args.args[1] == [str(cache / "nano-8.1-1-x86_64.pkg.tar.zst")]
for args in (["nano", "8.1-1"], ["python-gobject", "1:3.50.0-1"]):
    validate("downgrade", args) if args[0] == "nano" else None
for args, why in ((["nano"], "Say it like this"), (["nano", "8.1"], "Say it like this"),
                  (["nano", "8.1-1; rm"], "Say it like this"), (["../x", "1-1"], "Say it like this"),
                  (["linux", "6.1-1"], "restore point"), (["linda-git", "1-1"], "restore point")):
    refuses(lambda: validate("downgrade", args), why)
assert "restore point is made first" in arch.question("downgrade", ["nano", "8.1-1"])

# Kernels: add one (with its headers when DKMS builds drivers), remove one that is not running
# when another is left, and the boot menu made again.
with tempfile.TemporaryDirectory() as tmp:
    grub = Path(tmp) / "grub.cfg"
    grub.touch()
    have = [{"name": "linux", "version": "6.18-1", "running": True}]
    dkms = {"on": True}

    def pacman_q(command, *a, **k):
        installed = {"dkms"} if dkms["on"] else set()
        installed |= {"linux-lts-headers"}
        return subprocess.CompletedProcess(command, 0 if command[-1] in installed else 1, "", "")
    with patch.dict(arch_globals, {"GRUB_CFG": grub, "SNAP_CONFIG": Path(tmp) / "no-snapper",
                                   "PENDING": Path(tmp) / "rollback"}), \
            patch.object(arch, "kernels", side_effect=lambda: have), \
            patch.object(arch, "query", side_effect=lambda c, *a, **k: [
                "linux", "linux-lts", "linux-lts-headers", "linux-zen"] if c[:2] == ["pacman", "-Slq"] else []) as query, \
            patch("shutil.which", return_value="/usr/bin/grub-mkconfig"), \
            patch("subprocess.run", side_effect=pacman_q), \
            patch.object(arch, "transaction", return_value=False) as transaction:
        text = arch.change("kernel", ["add", "linux-lts"], print)
        assert transaction.call_args.args[:2] == ("add", ["linux-lts", "linux-lts-headers"]), transaction.call_args
        assert ["grub-mkconfig", "-o", str(grub)] in [c.args[0] for c in query.call_args_list]
        assert text.startswith("Added linux-lts. The boot menu lists it now"), text
        assert "here already" in arch.change("kernel", ["add", "linux"], print)
        refuses(lambda: arch.change("kernel", ["remove", "linux"], print), "running now")
        have.append({"name": "linux-lts", "version": "6.12-1", "running": False})
        transaction.reset_mock()
        assert arch.change("kernel", ["remove", "linux-lts"], print).startswith("Removed linux-lts.")
        transaction.assert_called_once_with("remove", ["linux-lts", "linux-lts-headers"], print)
        have[:] = [{"name": "linux-lts", "version": "6.12-1", "running": False}]
        refuses(lambda: arch.change("kernel", ["remove", "linux-lts"], print), "only kernel")
        grub.unlink()
        dkms["on"] = False
        have[:] = [{"name": "linux", "version": "6.18-1", "running": True}]
        text = arch.change("kernel", ["add", "linux-zen"], print)
        assert transaction.call_args.args[:2] == ("add", ["linux-zen"]) and "doesn't boot with GRUB" in text
for args in (["add"], ["add", "linux-ck"], ["wipe", "linux"], ["add", "linux", "x"]):
    refuses(lambda: validate("kernel", args), "Say it like this")
assert "boot menu" in arch.question("kernel", ["add", "linux-lts"])

# A language is generated before it is chosen: its line in locale.gen turned on, or added from
# glibc's list, then locale-gen; one that is there already is left alone.
with tempfile.TemporaryDirectory() as tmp:
    gen, supported = Path(tmp) / "locale.gen", Path(tmp) / "SUPPORTED"
    gen.write_text("#  de_DE.UTF-8 UTF-8\n#de_DE.UTF-8 UTF-8\n#fr_FR.UTF-8 UTF-8\nen_US.UTF-8 UTF-8\n")
    supported.write_text("de_DE.UTF-8 UTF-8\nnl_NL.UTF-8 UTF-8\n")
    calls = []

    def fake_locale(command, *a, **k):
        calls.append(command)
        return ["C", "C.utf8", "POSIX", "en_US.utf8"] if command == ["locale", "-a"] else []
    with patch.dict(arch_globals, {"LOCALE_GEN": gen, "LOCALES_SUPPORTED": supported, "STATE": Path(tmp) / "state"}), \
            patch.object(arch, "query", side_effect=fake_locale), \
            patch.object(arch, "system_state", return_value={}):
        arch.set_setting("i18n.defaultLocale", "fr_FR.UTF-8")
        assert "\nfr_FR.UTF-8 UTF-8\n" in gen.read_text() and calls[-2:] == [
            ["locale-gen"], ["localectl", "set-locale", "LANG=fr_FR.UTF-8"]], calls
        arch.set_setting("i18n.defaultLocale", "nl_NL.UTF-8")
        assert gen.read_text().endswith("nl_NL.UTF-8 UTF-8\n")
        calls.clear()
        arch.set_setting("i18n.defaultLocale", "en_US.UTF-8")
        assert ["locale-gen"] not in calls, calls
        refuses(lambda: arch.set_setting("i18n.defaultLocale", "xx_XX.UTF-8"), "no language called")

# The firewall with no terminal: nftables with Sona's own table only (never "flush ruleset"),
# its settings in /etc/sona/firewall.json, Sona's own ports in one step, and a person's own
# nftables.conf or another firewall left alone.
validate = arch_globals["ArchBackend"].validate
for args in (["on"], ["off"], ["sona"], ["open", "8080/tcp"], ["open", "53/udp", "my DNS"], ["close", "22/tcp"]):
    validate("firewall", args)
for args in ([], ["open"], ["open", "0/tcp"], ["open", "70000/tcp"], ["open", "80/sctp"], ["open", "80"],
             ["close", "80/tcp", "x"], ["open", "80/tcp", "bad; name\n"], ["on", "now"], ["flush"]):
    refuses(lambda: validate("firewall", args), "Say it like this")
rules = arch.firewall_rules([{"port": 47830, "proto": "tcp", "name": ""}, {"port": 22, "proto": "tcp", "name": ""},
                             {"port": 5353, "proto": "udp", "name": ""}])
assert "tcp dport { 22, 47830 } accept" in rules and "udp dport { 5353 } accept" in rules
assert "policy drop" in rules and "flush ruleset" not in rules and rules.startswith("# Made by Sona Manager")
assert "delete table inet sona_firewall" in rules
with tempfile.TemporaryDirectory() as tmp:
    etc, conf = Path(tmp) / "etc", Path(tmp) / "nftables.conf"
    etc.mkdir()
    ran, active = [], set()

    def fake_run(command, *a, **k):
        ran.append(command)
        if command[:2] == ["systemctl", "is-active"]:
            return subprocess.CompletedProcess(command, 0 if command[-1] in active else 3, "", "")
        if command[:2] == ["pacman", "-Q"]:
            return subprocess.CompletedProcess(command, 0 if command[-1] == "sona-jukebox" else 1, "", "")
        if command[:2] == ["systemctl", "is-enabled"]:
            return subprocess.CompletedProcess(command, 0 if command[-1] == "sshd.service" else 1, "", "")
        return subprocess.CompletedProcess(command, 0, "", "")
    queried = []
    pacman_qii = ["Backup Files    : /etc/nftables.conf [unmodified]"]

    def fake_query(command, *a, **k):
        queried.append(command)
        return pacman_qii if command[:2] == ["pacman", "-Qii"] else []
    with patch.dict(arch_globals, {"ETC": etc, "NFT_CONF": conf, "SCRATCH": tmp, "PENDING": Path(tmp) / "rollback"}), \
            patch("subprocess.run", side_effect=fake_run), \
            patch("shutil.which", return_value="/usr/bin/nft"), \
            patch.object(arch, "query", side_effect=fake_query):
        assert arch.firewall() == {"on": False, "ports": []}
        # Off: opening a port only writes it down; nftables.conf is not made.
        assert "counts when it is turned on" in arch.change("firewall", ["open", "8080/tcp", "my web page"], print)
        assert not conf.exists() and arch.firewall()["ports"] == [{"port": 8080, "proto": "tcp", "name": "my web page"}]
        # Sona's ports, for what is here: mDNS always, the Jukebox (installed), SSH (turned on).
        assert {(p["port"], p["proto"]) for p in arch.sona_ports()} == {
            (5353, "udp"), (47830, "tcp"), (47831, "tcp"), (47830, "udp"), (47832, "udp"), (22, "tcp")}
        arch.change("firewall", ["sona"], print)
        assert len(arch.firewall()["ports"]) == 7
        # On, over Arch's own unchanged nftables.conf: checked, written, loaded, enabled.
        conf.write_text("#!/usr/bin/nft -f\n# Arch's\nflush ruleset\n")
        assert arch.change("firewall", ["on"], print) == "The firewall is on."
        assert conf.read_text().startswith("# Made by Sona Manager") and "8080" in conf.read_text()
        assert [c[:2] for c in queried if c[0] == "nft"] == [["nft", "-c"], ["nft", "-f"]], queried
        assert ["systemctl", "enable", "nftables.service"] in queried and arch.firewall()["on"]
        assert "The firewall is on. Open ports:" in arch.firewall_text()
        queried.clear()
        arch.change("firewall", ["close", "8080/tcp"], print)
        assert "8080" not in conf.read_text() and ["nft", "-f", str(conf)] in queried
        # Off: only Sona's table goes, never every program's rules.
        arch.change("firewall", ["off"], print)
        assert ["nft", "delete", "table", "inet", "sona_firewall"] in ran
        assert not any(c[:2] == ["systemctl", "stop"] or "flush" in c for c in ran), ran
        assert not arch.firewall()["on"]
        # A person's own rules are left alone, and so is another firewall.
        conf.write_text("table inet mine {}\n")
        pacman_qii[:] = ["Backup Files    : /etc/nftables.conf [modified]"]
        refuses(lambda: arch.change("firewall", ["on"], print), "wrote by hand")
        assert conf.read_text() == "table inet mine {}\n" and not arch.firewall()["on"]
        active.add("ufw.service")
        refuses(lambda: arch.change("firewall", ["on"], print), "Another firewall (ufw)")
with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1, "", "")):
    assert arch.question("firewall", ["sona"]) == (
        "Open Sona's own ports: 5353/udp (finding printers and AirPlay on the network)?")

# Sona Chat and terminal Barnard are Sona's own Arch packages, which update with Sona's apps.
arch_globals = arch.change.__globals__
assert arch_globals["package"]("barnard") == "sona-chat"
assert arch_globals["package"]("barnard-terminal") == "barnard"
assert {"sona-chat", "barnard"} <= arch_globals["APP_PACKAGES"]

# Reset this computer on Sona on Arch: the programs, services and settings back to the note of
# how the computer was set up (sona reset-record), at today's versions; the accounts' settings,
# or the accounts, at the next start (sona-reset finish, the sona package's service).
class FakePacman:
    """pacman's packages: name -> (explicit, needs)."""
    def __init__(self, packages, repo):
        self.packages, self.repo, self.calls = dict(packages), set(repo), []

    def query(self, cmd, empty_code=None, timeout=120):
        self.calls.append(cmd)
        explicit = sorted(n for n, (e, _) in self.packages.items() if e)
        if cmd == ["pacman", "-Qqe"]:
            return explicit
        if cmd == ["pacman", "-Qq"]:
            return sorted(self.packages)
        if cmd == ["pacman", "-Slq"]:
            return sorted(self.repo)
        if cmd == ["pacman", "-Qdtq"]:
            needed = {d for _, needs in self.packages.values() for d in needs}
            return sorted(n for n, (e, _) in self.packages.items() if not e and n not in needed)
        if cmd[:3] == ["pacman", "-D", "--asdeps"] or cmd[:3] == ["pacman", "-D", "--asexplicit"]:
            for n in cmd[4:]:
                self.packages[n] = (cmd[2] == "--asexplicit", self.packages[n][1])
            return []
        if cmd[:1] == ["systemctl"]:
            return []
        raise AssertionError(cmd)

    def transaction(self, action, args, log):
        self.calls.append([action, *args])
        for n in args:
            if action == "remove":
                needed = {d for m, (_, needs) in self.packages.items() if m not in args for d in needs}
                assert n not in needed, f"pacman would refuse to remove {n}"
                del self.packages[n]
            else:
                self.packages[n] = (True, ())
        return False


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "usr").mkdir()
    for name in ("sona-setup", "sona-reset"):
        (tmp / "usr" / name).write_text("")
    paths = {"INSTALLED": tmp / "installed.json", "RESET_PENDING": tmp / "reset-pending.json",
             "FIRST_START": tmp / "first-start", "SONA_RESET": tmp / "usr" / "sona-reset",
             "SONA_SETUP": tmp / "usr" / "sona-setup", "STATE": tmp / "state", "ETC": tmp / "etc",
             "PENDING": tmp / "rollback", "SNAP_CONFIG": tmp / "no-snapper"}
    (tmp / "etc").mkdir()
    fake = FakePacman({"base": (True, ()), "sona": (True, ("linda",)), "linda": (False, ()),
                       "gnome-calculator": (True, ()), "nvidia-open-dkms": (True, ()),
                       "fenrir": (True, ()), "steam": (True, ("lib32-glibc",)),
                       "lib32-glibc": (False, ()), "vim": (True, ("vim-runtime",)),
                       "vim-runtime": (False, ()), "python-shared": (True, ()),
                       "postroom": (False, ("python-shared",))},
                      repo={"base", "sona", "linda", "gnome-calculator", "evolution", "vim"})
    states = {"ssh": False, "printing": True}
    with patch.dict(arch_globals, paths), \
            patch.object(arch, "query", side_effect=fake.query), \
            patch.object(arch, "transaction", side_effect=fake.transaction), \
            patch.object(arch, "service_states", side_effect=lambda: dict(states)), \
            patch.object(arch, "units", return_value={"sshd.service": True, "cups.service": True}), \
            patch.object(arch, "pacman_running", return_value=[]):
        (tmp / "usr" / "sona-setup").unlink()
        refuses(lambda: arch.reset("keep-files", print, restart=False), "part of Sona on Arch")
        (tmp / "usr" / "sona-setup").write_text("")
        refuses(lambda: arch.reset("keep-files", print, restart=False), "no note yet")
        # The note, as the installer makes it; then the person changes things.
        fake.packages["evolution"] = (True, ())
        fake.packages["postroom"] = (True, ("python-shared",))
        del fake.packages["steam"], fake.packages["lib32-glibc"]
        del fake.packages["vim"], fake.packages["vim-runtime"]
        del fake.packages["nvidia-open-dkms"], fake.packages["fenrir"], fake.packages["python-shared"]
        fake.packages["python-shared"] = (False, ())
        print(arch.record_install("disc"))
        record = json.loads(paths["INSTALLED"].read_text())
        assert record["how"] == "disc" and "evolution" in record["packages"] and "linda" not in record["packages"]
        assert record["services"]["printing"] is True and record["services"]["ssh"] is False
        assert "kept as it was" in arch.record_install("update")
        assert json.loads(paths["INSTALLED"].read_text())["how"] == "disc"
        del fake.packages["evolution"]
        fake.packages.update({"steam": (True, ("lib32-glibc",)), "lib32-glibc": (False, ()),
                              "vim": (True, ("vim-runtime",)), "vim-runtime": (False, ()),
                              "nvidia-open-dkms": (True, ()), "fenrir": (True, ()),
                              "python-shared": (True, ())})
        fake.packages["postroom"] = (False, ("python-shared",))
        states["ssh"] = True
        assert "when Sona was installed" in arch.reset_words("keep-files")
        assert "Your files stay" in arch.reset_words("keep-files")
        assert "Every account on this computer is removed" in arch.reset_words("everything")
        with patch.object(arch, "changed", return_value={"time.timeZone": {"value": "Asia/Tokyo",
                                                                           "previous": "UTC"},
                                                        "services.xserver.xkb.layout": {"value": "de",
                                                                                        "previous": "us"}}), \
                patch.object(arch, "set_setting", return_value="Changed the setting.") as setting:
            done = arch.reset("keep-files", print, restart=False)
        # Added since: steam and vim go, with what only they needed; the driver and Fenrir stay;
        # postroom, now installed by name, goes back to being a dependency and stays (it was one).
        assert "steam" not in fake.packages and "lib32-glibc" not in fake.packages
        assert "vim" not in fake.packages and "vim-runtime" not in fake.packages
        assert fake.packages["nvidia-open-dkms"][0] and fake.packages["fenrir"][0]
        assert "python-shared" in fake.packages and "postroom" in fake.packages
        assert fake.packages["evolution"] == (True, ()), "a removed program comes back"
        assert ["add", "evolution"] in fake.calls
        assert ["systemctl", "disable", "--", "sshd.service"] in fake.calls
        setting.assert_called_once_with("time.timeZone", None, undo=True)
        pending = json.loads(paths["RESET_PENDING"].read_text())
        assert pending["mode"] == "keep-files" and pending["keepWifi"] and "system" not in pending
        assert not paths["FIRST_START"].exists()
        assert "Removed 4 programs, put back 1" in done and "before anyone logs in" in done, done
        refuses(lambda: arch.reset("everything", print, restart=False), "already waiting")
        paths["RESET_PENDING"].unlink()
        (tmp / "etc" / "kids-users").write_text("kim\n")
        with patch.object(arch, "changed", return_value={}):
            done = arch.reset("everything", print, restart=False, keep_wifi=False)
        assert paths["FIRST_START"].exists() and not (tmp / "etc" / "kids-users").exists()
        pending = json.loads(paths["RESET_PENDING"].read_text())
        assert pending["mode"] == "everything" and pending["keepWifi"] is False
        assert "first-start setup makes a new account" in done
    # sona reset-record is for root only, and says how.
    status, text, _ = invoke("sona", ["reset-record", "disc"])
    assert status == 2 and "as root" in text

# Disk Space, Drives on Arch: a drive inside the computer opened at every start
# is a line in /etc/fstab, by UUID and with nofail, after Sona Manager's own
# line saying so; Stop opening it at start takes only that out again.
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    fstab = tmp / "fstab"
    mine = "UUID=1111 / ext4 defaults 0 1\n# my own comment\nLABEL=data /data xfs defaults 0 2"
    fstab.write_text(mine)
    media = tmp / "media"
    media.mkdir()
    part = {"path": "/dev/sdb1", "name": "sdb1", "kind": "ext4", "label": "Photos",
            "uuid": "44444444-0000-4000-8000-000000000004", "partuuid": "", "partlabel": "",
            "size": 2000396746752, "mounts": [], "used": None, "member": "", "held": False,
            "system": False, "elsewhere": False, "disk": "/dev/sdb", "model": "WDC WD20EZRZ",
            "at_start": "", "sona": False}
    drive = {"path": "/dev/sdb", "name": "sdb", "model": "WDC WD20EZRZ", "serial": "WD-1",
             "size": 2000398934016, "identity": "WD-1", "system": False, "parts": [part],
             "busy": ""}
    mounts = []

    def fake_run(argv, *a, **k):
        mounts.append(argv)
        if argv[:1] == ["mount"] and len(argv) == 2:
            Path(argv[1]).joinpath(".mounted").write_text("")
        return subprocess.CompletedProcess(argv, 0, "", "")
    with patch.object(platform, "freedesktop_os_release", return_value={
            "ID": "arch", "ID_LIKE": "arch"}):
        manager["backend"] = manager["detect_backend"]()
    arch = manager["backend"]
    with patch.dict(manager, {"FSTAB": str(fstab), "MEDIA_DIR": str(media),
                              "find_inside": lambda dev: (drive, part),
                              "drive_trial_open": lambda *a: (
                                  "ext4", manager["drive_options"]("ext4", 1000, 1000),
                                  800 << 30, 1800 << 30, "")}), \
            patch.dict(arch.write_fstab.__globals__, {"FSTAB": fstab}), \
            patch("os.geteuid", return_value=0), patch("subprocess.run", side_effect=fake_run), \
            patch("os.path.ismount", side_effect=lambda f: Path(f, ".mounted").exists()):
        done = manager["drive_use"]("/dev/sdb1", "Photos", print)
        text = fstab.read_text()
        assert text.startswith(mine + "\n"), text
        assert text.endswith("# Sona Manager, Disk Space, Drives: Photos\n"
                             f"UUID={part['uuid']} {media}/Photos ext4 "
                             "nofail,x-systemd.device-timeout=10s,x-gvfs-show,nosuid,nodev 0 2\n"), text
        assert ["systemctl", "daemon-reload"] in mounts and ["mount", f"{media}/Photos"] in mounts
        assert "Photos opens at every start now" in done and "Stop opening it at start" in done
        assert "Undo is in Recent Changes" not in done, done
        assert manager["drives_at_start"]() == {part["uuid"]: {
            "folder": f"{media}/Photos", "kind": "ext4", "name": "Photos",
            "options": ["nofail", "x-systemd.device-timeout=10s", "x-gvfs-show", "nosuid", "nodev"]}}
        # Someone else's line for the same place, or a name with odd letters: refused.
        refuses(lambda: manager["drive_use"]("/dev/sdb1", "a;b", print), "letters and numbers")
        Path(f"{media}/Photos", ".mounted").unlink()
        done = manager["drive_stop"](part["uuid"], print)
        assert fstab.read_text() == mine + "\n", fstab.read_text()
        assert "doesn't open at start any more" in done and not (media / "Photos").exists()
        refuses(lambda: manager["drive_stop"](part["uuid"], print), "doesn't open that drive")
        # A line that is not Sona Manager's is never taken out.
        fstab.write_text(mine + "\nUUID=2222 /media/Other ext4 nofail 0 2\n")
        refuses(lambda: manager["drive_stop"]("2222", print), "doesn't open that drive")
        assert "UUID=2222" in fstab.read_text()
    # What is never erased or used, from lsblk's tree alone: a drive that is wholly a RAID
    # member (an md device on it), a Btrfs over two drives that is not open, a BIOS boot
    # part; and a line in /etc/fstab with a quoted UUID counts as one.
    fstab.write_text('UUID="7777" /data ext4 defaults 0 2\n')
    disk = lambda name, **kw: dict({"name": name, "path": f"/dev/{name}", "type": "disk",
                                    "size": 1000, "rm": False, "tran": "sata"}, **kw)
    tree = [disk("sdb", fstype="linux_raid_member", uuid="5555",
                 children=[{"name": "md127", "path": "/dev/md127", "type": "raid1",
                            "fstype": "ext4", "mountpoints": ["/srv"]}]),
            disk("sdc", fstype="btrfs", uuid="6666"), disk("sdd", fstype="btrfs", uuid="6666"),
            disk("sde", children=[{"name": "sde1", "path": "/dev/sde1", "type": "part",
                                   "parttype": "21686148-6449-6E6F-744E-656564454649"}]),
            disk("sdf", children=[{"name": "sdf1", "path": "/dev/sdf1", "type": "part",
                                   "fstype": "ext4", "uuid": "7777"}]),
            disk("sdg", serial="S1", wwn="0x5000", size=2000)]
    with patch.dict(manager, {"FSTAB": str(fstab)}):
        found = {d["name"]: d for d in manager["inside_drives"](tree)}
    assert "part of a RAID" in found["sdb"]["busy"], found["sdb"]
    assert "Empty" not in manager["inside_drive_words"](found["sdb"])
    assert "shares its file system" in found["sdc"]["busy"], found["sdc"]
    assert "shares its file system" in found["sdd"]["busy"], found["sdd"]
    assert "BIOS boot" in found["sde"]["busy"], found["sde"]
    assert "set to open at every start, at /data" in found["sdf"]["busy"], found["sdf"]
    assert found["sdg"]["busy"] == "" and found["sdg"]["identity"] == "S1-0x5000-2000"
    # exFAT takes 11 letters at most (mkfs.exfat refuses more, after the erase).
    assert manager["drive_label_problem"]("exfat", "Backup Drive")
    assert manager["drive_label_problem"]("exfat", "Backup 2024") is None
    # Every drive opened at every start: nosuid and nodev, as udisks does.
    for kind in ("ext4", "btrfs", "ntfs3", "exfat", "vfat"):
        assert {"nosuid", "nodev", "nofail"} <= set(manager["drive_options"](kind, 1000, 100))
    # The fstab words, without the window: a folder with a space, and Sona's own line found.
    entry = {"folder": "/media/My Music", "kind": "exfat", "name": "Music", "check": False,
             "options": manager["drive_options"]("exfat", 1000, 1000)}
    text = manager["fstab_with_drive"]("LABEL=x /x ext4 defaults 0 2", "ABCD-1234", entry)
    assert "UUID=ABCD-1234 /media/My\\040Music exfat nofail,x-systemd.device-timeout=10s," \
           "x-gvfs-show,nosuid,nodev,uid=1000,gid=1000,umask=022 0 0" in text, text
    found = manager["fstab_entries"](text)
    assert found[1]["where"] == "/media/My Music" and found[1]["sona"] == "Music"
    assert found[0]["sona"] is None
    assert manager["fstab_without_drive"](text, "ABCD-1234") == "LABEL=x /x ext4 defaults 0 2\n"

assert invoke("unknown", ["find", "vim"])[0] == 1
status, text, commands = invoke("nixos", ["find", "kate"],
    '{"legacyPackages.x.kdePackages.kate":{"description":"Editor"},'
    '"legacyPackages.x.pythonPackages.kate":{}}')
assert status == 0 and "kdePackages.kate: Editor" in text and "pythonPackages" not in text
# The system's own nixpkgs (nixpkgs_ref: the registry's store path), or "nixpkgs".
searches = [c for c in commands if c[:2] == ["nix", "search"]]
assert len(searches) == 1 and searches[0][3:] == ["kate", "--json"] and (
    searches[0][2] == "nixpkgs" or searches[0][2].startswith("path:/")), commands
print("Sona Manager backend tests passed.")

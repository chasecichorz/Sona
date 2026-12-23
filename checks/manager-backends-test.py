"""Exercise Manager's distribution dispatch without running any package manager."""
import contextlib
import io
import platform
import tempfile
import runpy
import subprocess
import sys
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
assert commands == [["checkupdates"]]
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
                             ["sona-tray", "sona-dictate"]]
        assert [p["id"] for p in arch.edition(True)] == ["sona-dictate"]
        assert [p["id"] for p in arch.edition(False)] == ["sona-tray", "sona-dictate"]
        assert not arch.catalog()[-1]["available"]
        assert arch.installed_rows() == [("linda-git", "2", False, ""), ("sona-tray", "1", False, "status")]
        assert arch.popular([["Sona", "dictation", "Dictation", "speech"]])[0][1] == "sona-dictate"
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
with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / "pacman.log"
    log.write_text("[2026-11-01T09:00:00-0600] [PACMAN] Running 'pacman -S base'\n"
                   "[2026-12-10T09:00:00-0600] [PACMAN] starting full system upgrade\n"
                   "[2026-12-11T09:00:00-0600] [PACMAN] Running 'pacman -S vim'\n")
    with patch.dict(arch_globals, {"PACMAN_LOG": log}), \
            patch("urllib.request.urlopen", return_value=reply):
        text = arch.question("update", [])
        assert text.endswith(ask_update), text
        assert "December 21, 2026: foo 2.0 needs a manual step. Remove foo-old first, then update." in text, text
        assert "Older news" not in text and "<" not in text, text
        assert "foo 2.0" in arch.question("add", ["vim"])
        assert arch.question("remove", ["vim"]) == "Remove vim from this computer?"
        # Updated since the news: nothing to read.
        log.write_text("[2026-12-22T09:00:00+0000] [PACMAN] starting full system upgrade\n")
        assert arch.question("update", []) == ask_update
        # A new computer, never fully updated: the news since its log began.
        log.write_text("[2026-11-30T09:00:00-0600] [PACMAN] Running 'pacstrap'\n")
        text = arch.question("update", [])
        assert "foo 2.0" in text and "Older news" in text and text.index("foo 2.0") < text.index("Older news")
    with patch.dict(arch_globals, {"PACMAN_LOG": log}):
        assert arch.question("update", []) == ask_update  # offline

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

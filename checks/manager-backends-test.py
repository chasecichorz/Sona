"""Exercise Manager's distribution dispatch without running any package manager."""
import contextlib
import io
import platform
import tempfile
import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch, Mock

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
             ["service"], ["try", "vim"], ["remove", "linda"], ["remove", "vim", "orca"],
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
assert invoke("unknown", ["find", "vim"])[0] == 1
status, text, commands = invoke("nixos", ["find", "kate"],
    '{"legacyPackages.x.kdePackages.kate":{"description":"Editor"},'
    '"legacyPackages.x.pythonPackages.kate":{}}')
assert status == 0 and "kdePackages.kate: Editor" in text and "pythonPackages" not in text
assert commands == [["nix", "search", "nixpkgs", "kate", "--json"]]
print("Sona Manager backend tests passed.")

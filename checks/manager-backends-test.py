"""Exercise Manager's distribution dispatch without running any package manager."""
import contextlib
import io
import platform
import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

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
assert "Duplicate" not in text and "sona add" not in text
assert commands == [["pacman", "-Ss", "--color", "never", "--", "vim"]]
assert invoke("arch", ["find", "--help"], code=1)[2][0][-2:] == ["--", "--help"]
assert "Nothing found" in invoke("arch", ["find", "absent"], code=1)[1]
assert invoke("arch", ["find", "vim"], code=1, error="broken database")[0] == 1
assert invoke("arch", ["list"], "vim\n")[2] == [["pacman", "-Qqe"]]
assert "None." in invoke("arch", ["list"], code=1)[1]
status, text, commands = invoke("arch", ["check"], "vim 1 -> 2\n")
assert status == 10 and "vim" in text and "sona update" not in text
assert commands == [["checkupdates"]]
assert invoke("arch", ["check"], code=2)[0] == 0
assert invoke("arch", ["check"], code=1)[0] == 1
for args in ([], ["gui"], ["add", "vim"], ["undo"], ["remove", "linda"],
             ["update"], ["upgrade"], ["service"], ["try", "vim"]):
    status, text, commands = invoke("arch", args)
    assert status == 1 and not commands and "read-only" in text
assert invoke("unknown", ["find", "vim"])[0] == 1
status, text, commands = invoke("nixos", ["find", "kate"],
    '{"legacyPackages.x.kdePackages.kate":{"description":"Editor"},'
    '"legacyPackages.x.pythonPackages.kate":{}}')
assert status == 0 and "kdePackages.kate: Editor" in text and "pythonPackages" not in text
assert commands == [["nix", "search", "nixpkgs", "kate", "--json"]]
print("Sona Manager backend tests passed.")

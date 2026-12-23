# checks/places-test.py: Places in the Sona Main Menu (sona-tools/sona-menu),
# as MATE's Places menu has them, from a scratch home folder.
#
#     python3 checks/places-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs only Python:
# no window is opened, no drive is looked at (drives are tried in the
# desktop keys test, in a virtual machine), and only a scratch folder is
# read. It proves the order and the names, that every place opens in Caja
# without Caja's own Desktop, that folders that aren't there are left out,
# that the person's bookmarks are listed with their own names and not
# twice, and that Connect to Server is Caja's window for it.

import atexit
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
TMP = tempfile.mkdtemp(prefix="sona-places-test-")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)

loader = importlib.machinery.SourceFileLoader("sona_menu", os.path.join(ROOT, "sona-tools", "sona-menu"))
spec = importlib.util.spec_from_loader("sona_menu", loader)
menu = importlib.util.module_from_spec(spec)
loader.exec_module(menu)

count = 0
failures = []


def check(name, got, want):
    global count
    count += 1
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


home = os.path.join(TMP, "home")
for d in ("Desktop", "Documents", "Downloads", "Music", "Bilder", "Projects"):
    os.makedirs(os.path.join(home, d))
os.makedirs(os.path.join(home, ".config", "gtk-3.0"))
with open(os.path.join(home, ".config", "user-dirs.dirs"), "w") as f:
    f.write('XDG_DESKTOP_DIR="$HOME/Desktop"\n'
            'XDG_PICTURES_DIR="$HOME/Bilder"\n'
            'XDG_VIDEOS_DIR="$HOME/"\n')
with open(os.path.join(home, ".config", "gtk-3.0", "bookmarks"), "w") as f:
    f.write(f"file://{home}/Projects\n"
            f"file://{home}/Music\n"
            "sftp://example.org/srv Work server\n"
            "\n")
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")

got = menu.places(home, with_drives=False)
names = [p[0] if p else "-" for p in got]
check("the order and names", names,
      ["Home Folder", "Desktop", "Documents", "Downloads", "Music", "Pictures",
       "Projects", "Work server", "-", "Computer", "-", "Network", "Connect to Server"])
by = {p[0]: p[1] for p in got if p}
check("Home opens in Caja, without its Desktop", by["Home Folder"], ["caja", "--no-desktop", home])
check("Pictures is where xdg-user-dirs says", by["Pictures"],
      ["caja", "--no-desktop", os.path.join(home, "Bilder")])
check("Videos set to the home folder is left out", "Videos" in by, False)
check("a bookmark opens its address", by["Work server"], ["caja", "--no-desktop", "sftp://example.org/srv"])
check("a bookmark without a name is named by its folder", by["Projects"][2], f"file://{home}/Projects")
check("Computer", by["Computer"], ["caja", "--no-desktop", "computer:///"])
check("Network", by["Network"], ["caja", "--no-desktop", "network:///"])
check("Connect to Server is Caja's window", by["Connect to Server"], ["caja-connect-server"])
check("every place opens in Caja", all(a[0] in ("caja", "caja-connect-server") for a in by.values()), True)

# The classic menu as text has Places, and no "Files" any more.
import io  # noqa: E402
out = io.StringIO()
menu.print_tree([], {}, "groups", out)
text = out.getvalue().splitlines()
check("the menu as text has Places", "Places" in text, True)
check("Files is gone (Places has Home Folder)", "Files" in text, False)

for f in failures:
    print("FAIL:", f)
print(f"places-test: {count - len(failures)} of {count} passed")
sys.exit(1 if failures else 0)

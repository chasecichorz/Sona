# checks/tray-test.py: tests the parts of Sona's system tray
# (sona-tools/sona-tray) that need no session bus and no screen: how an
# icon is named and read, how a program's menu is understood, and the
# on/off setting.
#
#     python3 checks/tray-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). Nothing outside a
# scratch folder is read or written, and nothing is spoken.

import atexit
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), ".."))
HOME = tempfile.mkdtemp(prefix="sona-tray-test-")
atexit.register(shutil.rmtree, HOME, ignore_errors=True)
os.environ["HOME"] = HOME
sys.dont_write_bytecode = True

loader = importlib.machinery.SourceFileLoader(
    "sona_tray", os.path.join(ROOT, "sona-tools/sona-tray"))
spec = importlib.util.spec_from_loader("sona_tray", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

count = 0
failures = []


def check(name, got, want):
    global count
    count += 1
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


# ----- Where an icon is -----
check("a bus name", m.item_key("org.kde.StatusNotifierItem-12-1", ":1.5"),
      "org.kde.StatusNotifierItem-12-1/StatusNotifierItem")
check("a path only", m.item_key("/org/ayatana/NotificationItem/x", ":1.9"),
      ":1.9/org/ayatana/NotificationItem/x")
check("a unique name", m.item_key(":1.7", ":1.7"), ":1.7/StatusNotifierItem")
check("nothing", m.item_key("", ":1.7"), None)
check("split", m.split_key(":1.9/org/ayatana/NotificationItem/x"),
      (":1.9", "/org/ayatana/NotificationItem/x"))
check("split a bare name", m.split_key(":1.9"), (":1.9", "/StatusNotifierItem"))

# ----- How an icon is named and read -----
zoom = {"Title": "zoom", "Id": "zoom",
        "ToolTip": ("", [], "Zoom Workplace", "")}
check("the tooltip's name first", m.item_name(zoom), "Zoom Workplace")
check("a title alone", m.item_name({"Title": "Discord"}), "Discord")
check("an id alone", m.item_name({"Id": "slack"}), "slack")
check("the program alone", m.item_name({}, "telegram-desktop"), "telegram-desktop")
check("no name at all", m.item_name({}), "A program with no name")
check("the tooltip's words, without markup",
      m.item_line({"Title": "Chat", "ToolTip": ("", [], "Chat", "<b>3</b> unread &amp; more"),
                   "Status": "NeedsAttention"}),
      "Chat, 3 unread & more, needs attention")
check("words not said twice",
      m.item_line({"ToolTip": ("", [], "Zoom", "Zoom")}), "Zoom")
check("a broken tooltip", m.item_line({"Title": "X", "ToolTip": "nonsense"}), "X")

# ----- Menu lines -----
check("the key's underscore is not said", m.menu_label("_Quit Zoom"), "Quit Zoom")
check("a doubled one is one", m.menu_label("snake__case"), "snake_case")
layout = (0, {"children-display": "submenu"}, [
    (1, {"label": "_Open"}, []),
    (2, {"type": "separator"}, []),
    (3, {"label": "Mute", "toggle-type": "checkmark", "toggle-state": 1}, []),
    (4, {"label": "Hidden", "visible": False}, []),
    (5, {"label": "More", "children-display": "submenu"}, [
        (6, {"label": "Off", "enabled": False}, [])]),
])
tree = m.parse_layout(layout)
check("menu lines", [c["id"] for c in tree["children"]], [1, 2, 3, 4, 5])
check("a separator", tree["children"][1]["type"], "separator")
check("a check mark", (tree["children"][2]["toggle"], tree["children"][2]["state"]),
      ("checkmark", 1))
check("hidden", tree["children"][3]["visible"], False)
check("a submenu", (tree["children"][4]["submenu"], tree["children"][4]["children"][0]["enabled"]),
      (True, False))
check("no exit", m.find_exit(tree["children"]), None)
zoom_menu = m.parse_layout((0, {}, [
    (1, {"label": "Open Zoom"}, []),
    (2, {"label": "Settings", "children-display": "submenu"}, [
        (3, {"label": "E_xit Zoom"}, [])]),
    (4, {"label": "Quit (unavailable)", "enabled": False}, []),
    (5, {"label": "_Quit Zoom Workplace"}, [])]))
check("Quit at the top level first", m.find_exit(zoom_menu["children"])["id"], 5)
check("Exit in a submenu", m.find_exit(m.parse_layout((0, {}, [
    (1, {"label": "Open"}, []),
    (2, {"label": "More", "children-display": "submenu"}, [(3, {"label": "E_xit"}, [])])]))["children"])["id"], 3)
check("Quitter is not Quit", m.find_exit(m.parse_layout((0, {}, [
    (1, {"label": "Quitters"}, [])]))["children"]), None)
check("a broken layout", m.parse_layout("nonsense"), None)

# ----- The setting -----
check("on when never set", m.tray_wanted(), True)
m.set_tray_wanted(False)
check("off", m.tray_wanted(), False)
m.set_tray_wanted(True)
check("on again", m.tray_wanted(), True)
with open(m.CONFIG, "w") as f:
    f.write("{broken")
check("a broken file is on", m.tray_wanted(), True)

# ----- Processes -----
check("this process is alive", m.alive(os.getpid()), True)
check("its name", bool(m.proc_name(os.getpid())), True)
check("its command line", bool(m.proc_cmdline(os.getpid())), True)

# ----- X11 tray icons: their names -----
linda = ["/nix/store/x-python3-env/bin/python3", "-I", "-B",
         "/nix/store/x-linda/share/linda/linda.py", "-f", "/home/a/nvda.log"]
check("Linda's program", m.program_word(linda, "python3.13"), "linda")
check("a plain program", m.program_word(["/usr/bin/pidgin"], "pidgin"), "pidgin")
check("a Windows program", m.program_word(["C:\\Games\\game.exe"], "game.exe"), "game")
check("java -jar", m.program_word(["java", "-jar", "/opt/tux/tuxguitar.jar"]), "tuxguitar")
check("python -m", m.program_word(["python3", "-m", "someapp"]), "someapp")
check("no command line", m.program_word([], "xchat"), "xchat")
check("the icon's title first", m.xembed_name("Stand-in Status", ("x", "X"), linda), "Stand-in Status")
check("GTK's title from the file", m.xembed_name("Linda.py", ("linda.py", "Linda.py"), linda), "Linda")
check("then its class", m.xembed_name("", ("pidgin", "Pidgin"), []), "Pidgin")
check("a class of a script", m.xembed_name("", ("linda.py", "Linda.py"), linda), "Linda")
check("an interpreter's class is passed over", m.xembed_name("", ("python3", "Python3"), linda), "Linda")
check("python -c says nothing", m.xembed_name("", ("-c", "-c"), ["python3", "-c", "x"], "python3"), "")
check("small letters get a capital", m.xembed_name("", None, ["/usr/bin/xchat"]), "Xchat")
check("Linda is a screen reader", m.is_screen_reader(linda, "python3.13"), True)
check("Orca is a screen reader", m.is_screen_reader(["/usr/bin/python3", "/usr/bin/orca"]), True)
check("Pidgin is not", m.is_screen_reader(["/usr/bin/pidgin"], "pidgin"), False)

if failures:
    print("\n".join(failures))
    sys.exit(f"tray test: {len(failures)} of {count} checks failed")
print(f"tray test: all {count} checks passed")

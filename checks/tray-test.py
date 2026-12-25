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

# ----- The lines about the computer: the network (nmcli -t) -----
def network(general, devices=(), aps=()):
    line = m.network_status(m.nm_fields(general), [m.nm_fields(d) for d in devices],
                            [m.nm_fields(a) for a in aps])
    return line.text if line else None


WIFI_UP = ("wlp1s0:wifi:connected:Home", "lo:loopback:connected (externally):lo",
           "enp0s31f6:ethernet:unavailable:")
check("Wi-Fi with internet",
      network("running:connected:full:enabled:enabled", WIFI_UP, ["*:Home Net:53:wlp1s0"]),
      "Wi-Fi: connected to Home Net, signal 53 percent, internet access")
check("a colon in the network's name",
      network("running:connected:full:enabled:enabled", WIFI_UP, ["*:Cafe\\:Free:40:wlp1s0"]),
      "Wi-Fi: connected to Cafe:Free, signal 40 percent, internet access")
check("only the network in use",
      network("running:connected:limited:enabled:enabled", WIFI_UP,
              [" :Neighbour:90:wlp1s0", "*:Home Net:20:wlp1s0"]),
      "Wi-Fi: connected to Home Net, signal 20 percent, no internet access")
check("a network that asks to sign in",
      network("running:connected:portal:enabled:enabled", WIFI_UP, ["*:Hotel:70:wlp1s0"]),
      "Wi-Fi: connected to Hotel, signal 70 percent, the network asks you to sign in")
check("not heard in the list: the connection's name",
      network("running:connected:unknown:enabled:enabled", WIFI_UP, []),
      "Wi-Fi: connected to Home")
check("wired", network("running:connected:full:enabled:enabled",
                       ["enp0s31f6:ethernet:connected:Wired connection 1"]),
      "Wired network: connected, internet access")
check("wired, Wi-Fi switched off",
      network("running:connected:full:disabled:enabled",
              ["enp0s31f6:ethernet:connected:Wired connection 1", "wlp1s0:wifi:unavailable:"]),
      "Wired network: connected, internet access, Wi-Fi off")
check("wired and Wi-Fi",
      network("running:connected:full:enabled:enabled",
              ["enp0s31f6:ethernet:connected:Wired", "wlp1s0:wifi:connected:Home"],
              ["*:Home:61:wlp1s0"]),
      "Network: wired, and Wi-Fi connected to Home, signal 61 percent, internet access")
check("Wi-Fi switched off", network("running:disconnected:none:disabled:enabled",
                                    ["wlp1s0:wifi:unavailable:"]), "Wi-Fi: off")
check("Wi-Fi joining", network("running:connecting:none:enabled:enabled",
                               ["wlp1s0:wifi:connecting (configuring):Home"]),
      "Wi-Fi: connecting to Home")
check("Wi-Fi not connected", network("running:disconnected:none:enabled:enabled",
                                     ["wlp1s0:wifi:disconnected:"]), "Wi-Fi: not connected")
check("no Wi-Fi, cable out", network("running:disconnected:none:enabled:enabled",
                                     ["enp0s31f6:ethernet:unavailable:"]),
      "Network: not connected")
check("wired, set up outside NetworkManager",
      network("running:connected (site only):limited:enabled:enabled",
              ["eth1:ethernet:connected (externally):eth1"]),
      "Wired network: connected, no internet access")
check("a mobile broadband modem", network("running:connected:full:enabled:enabled",
                                          ["cdc-wdm0:gsm:connected:Carrier"]),
      "Network: connected, internet access")
check("the loopback is no network", network("running:disconnected:none:enabled:enabled",
                                            ["lo:loopback:connected (externally):lo"]),
      "Network: not connected")
check("networking off", network("running:asleep:none:enabled:disabled", WIFI_UP), "Network: off")
check("NetworkManager not running", network("stopped:unknown:unknown:enabled:enabled"), None)
check("nothing from nmcli", network(""), None)
line = m.network_status(m.nm_fields("running:connected:full:enabled:enabled"),
                        [m.nm_fields(d) for d in WIFI_UP], [])
check("the menu knows Wi-Fi is on", (line.key, line.facts), ("status:network",
                                                             {"wifi": True, "wifi_on": True}))

# ----- The volume and the microphone (pactl -f json) -----
SPEAKERS = {"name": "alsa_output.x", "description": "Built-in Audio Analog Stereo", "mute": False,
            "volume": {"front-left": {"value_percent": "80%"},
                       "front-right": {"value_percent": "82%"}}}


def sound(kind, device, name):
    line = m.sound_status(kind, device, name)
    return line.text if line else None


check("the volume", sound("volume", SPEAKERS, "alsa_output.x"),
      "Volume: 82 percent, Built-in Audio Analog Stereo")
check("muted", sound("volume", dict(SPEAKERS, mute=True), "alsa_output.x"),
      "Volume: muted, Built-in Audio Analog Stereo")
check("no description", sound("volume", {"name": "x", "volume": {}}, "x"), "Volume: x")
check("no sound card", sound("volume", SPEAKERS, "auto_null"), None)
check("nothing found", sound("volume", None, "alsa_output.x"), None)
MIC = {"name": "alsa_input.x", "description": "USB Headset", "mute": False, "monitor_source": "",
       "volume": {"mono": {"value_percent": "20%"}}}
check("the microphone", sound("microphone", MIC, "alsa_input.x"), "Microphone: 20 percent, USB Headset")
check("a monitor is no microphone",
      sound("microphone", dict(MIC, monitor_source="alsa_output.x"), "alsa_output.x.monitor"), None)
line = m.sound_status("volume", SPEAKERS, "alsa_output.x")
check("the level and the device for the keys", (line.facts["level"], line.facts["device"]),
      (82, "alsa_output.x"))
check("louder", m.level_after(80, 5), 85)
check("quieter", m.level_after(80, -5), 75)
check("not past 100", m.level_after(98, 5), 100)
check("above 100 is left alone by louder", m.level_after(120, 5), 120)
check("quieter from above 100", m.level_after(120, -5), 115)
check("not below 0", m.level_after(3, -5), 0)
check("a new level, read", m.sound_line("microphone", 25, False, "USB Headset", "in").text,
      "Microphone: 25 percent, USB Headset")

# ----- The battery (UPower) -----
def battery(on_battery=False, **props):
    line = m.battery_status(dict({"Type": 2, "IsPresent": True}, **props), on_battery)
    return line.text if line else None


check("full", battery(Percentage=100.0, State=4), "Battery: 100 percent, fully charged")
check("charging", battery(Percentage=79.6, State=1, TimeToFull=2400),
      "Battery: 80 percent, charging, 40 minutes until full")
check("charging, no estimate", battery(Percentage=50.0, State=1), "Battery: 50 percent, charging")
check("on battery", battery(True, Percentage=64.0, State=2, TimeToEmpty=7800),
      "Battery: 64 percent, 2 hours 10 minutes left")
check("on battery, no estimate", battery(True, Percentage=64.0, State=2),
      "Battery: 64 percent, on battery")
check("low", battery(True, Percentage=8.0, State=2, TimeToEmpty=900, WarningLevel=3),
      "Battery: 8 percent, low, 15 minutes left")
check("very low", battery(True, Percentage=3.0, State=2, TimeToEmpty=30, WarningLevel=4),
      "Battery: 3 percent, very low, less than a minute left")
check("plugged in, not charging", battery(Percentage=80.0, State=5),
      "Battery: 80 percent, plugged in, not charging")
check("empty", battery(True, Percentage=0.0, State=3), "Battery: empty")
check("no battery", m.battery_status({"Type": 2, "IsPresent": False}, False), None)
check("a desktop's power supply only", m.battery_status({"Type": 1, "IsPresent": True}, False), None)
check("one hour", m.duration_words(3600), "1 hour")
check("one minute", m.duration_words(70), "1 minute")

# ----- Bluetooth (BlueZ) -----
ADAPTER = {"/org/bluez/hci0": {"org.bluez.Adapter1": {"Powered": True, "Alias": "laptop"}}}


def bluetooth(objects):
    line = m.bluetooth_status(objects)
    return line.text if line else None


check("Bluetooth on", bluetooth(ADAPTER), "Bluetooth: on, nothing connected")
check("Bluetooth off", bluetooth({"/org/bluez/hci0": {"org.bluez.Adapter1": {"Powered": False}}}),
      "Bluetooth: off")
check("no adapter", bluetooth({}), None)
check("connected, with a battery", bluetooth(dict(ADAPTER, **{
    "/org/bluez/hci0/dev_1": {"org.bluez.Device1": {"Connected": True, "Alias": "AirPods Pro"},
                              "org.bluez.Battery1": {"Percentage": 80}},
    "/org/bluez/hci0/dev_2": {"org.bluez.Device1": {"Connected": True, "Name": "K380"}},
    "/org/bluez/hci0/dev_3": {"org.bluez.Device1": {"Connected": False, "Alias": "Old speaker"}}})),
      "Bluetooth: on, connected to AirPods Pro, battery 80 percent, and to K380")
line = m.bluetooth_status(ADAPTER)
check("the menu knows the adapter", line.facts, {"adapter": "/org/bluez/hci0", "on": True})

# ----- The time -----
import datetime  # noqa: E402
morning = datetime.datetime(2026, 12, 25, 7, 5)
check("12 hours", m.clock_status(morning, False).text, "7:05 AM, Friday, December 25, 2026")
check("noon", m.clock_status(morning.replace(hour=12), False).text,
      "12:05 PM, Friday, December 25, 2026")
check("midnight", m.clock_status(morning.replace(hour=0), False).text,
      "12:05 AM, Friday, December 25, 2026")
check("24 hours", m.clock_status(morning.replace(hour=13), True).text,
      "13:05, Friday, December 25, 2026")
check("the Talking Clock's setting is followed when there is none", m.read_clock().key,
      "status:clock")

# ----- Each line has its page in Sona Manager, a title and a place -----
for kind in m.STATUS_ORDER:
    check(f"{kind} is complete", (kind in m.SETTINGS, kind in m.STATUS_TITLES), (True, True))

if failures:
    print("\n".join(failures))
    sys.exit(f"tray test: {len(failures)} of {count} checks failed")
print(f"tray test: all {count} checks passed")

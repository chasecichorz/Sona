# checks/tray-x11-test.py: Sona's system tray takes the older X11 tray
# (XEmbed) too (sona-tools/sona-tray): a GtkStatusIcon program and a
# wxPython TaskBarIcon program (as Linda's own icon is) put their icons in
# it, the System Tray window lists them by name, and Enter on one opens the
# program's own menu, where a line chosen by keyboard runs.
#
#     dbus-run-session -- python3 checks/tray-x11-test.py SONA-TRAY XVFB XDOTOOL FOLDER [wx]
#
# SONA-TRAY is the sona-tray program (run with this Python, which needs
# pygobject3, GTK 3 and python-xlib; wxPython too for "wx"), XVFB and
# XDOTOOL the programs, FOLDER an empty scratch folder. Everything runs on
# a hidden display of its own, with its own HOME and XDG_RUNTIME_DIR, on
# the session bus dbus-run-session gives it; nothing is spoken (spd-say is
# a stand-in) and no screen reader is started.

import os
import signal
import subprocess
import sys
import time

SONA_TRAY, XVFB, XDOTOOL, WORK = sys.argv[1:5]
WITH_WX = "wx" in sys.argv[5:]
# wm=PROGRAM: a window manager on the hidden display too (Marco, as on the
# Sona desktop).
WM = next((a[3:] for a in sys.argv[5:] if a.startswith("wm=")), None)

OUT = os.path.join(WORK, "out")
BIN = os.path.join(WORK, "bin")
for folder in (OUT, BIN, os.path.join(WORK, "home"), os.path.join(WORK, "run")):
    os.makedirs(folder, exist_ok=True)
os.chmod(os.path.join(WORK, "run"), 0o700)

# The stand-in for spd-say: what would be said is written down.
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({os.path.join(OUT, 'said')!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)

GTK_ICON = r'''
import os, sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
out = sys.argv[1]
def mark(name):
    with open(os.path.join(out, name), "a") as f:
        f.write("x\n")
icon = Gtk.StatusIcon.new_from_icon_name("dialog-information")
icon.set_title("Stand-in Status")
icon.set_tooltip_text("Stand-in Status")
menu = Gtk.Menu()
for label, name in (("Say hello", "gtk-hello"), ("Quit", "gtk-quit")):
    entry = Gtk.MenuItem(label=label)
    entry.connect("activate", lambda w, n=name: (mark(n), n == "gtk-quit" and Gtk.main_quit()))
    menu.append(entry)
menu.show_all()
menu.connect("show", lambda w: mark("gtk-menu"))
def popup(icon, button, stamp):
    menu.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, stamp)
icon.connect("popup-menu", popup)
icon.connect("activate", lambda i: mark("gtk-activated"))
icon.connect("notify::embedded", lambda i, p: mark("gtk-embedded" if i.is_embedded() else "gtk-unembedded"))
Gtk.main()
'''

# Made as Linda's (gui/__init__.py, SysTrayIcon): a left or a right click
# on the icon pops its menu up.
WX_ICON = r'''
import os, sys
import wx, wx.adv
out = sys.argv[1]
def mark(name):
    with open(os.path.join(out, name), "a") as f:
        f.write("x\n")
class Icon(wx.adv.TaskBarIcon):
    def __init__(self):
        super().__init__()
        bitmap = wx.Bitmap(16, 16)
        self.SetIcon(wx.Icon(bitmap), "Stand-in Linda")
        self.menu = wx.Menu()
        hello = self.menu.Append(wx.ID_ANY, "&Hello from wx")
        self.Bind(wx.EVT_MENU, lambda e: mark("wx-hello"), hello)
        self.Bind(wx.adv.EVT_TASKBAR_LEFT_DOWN, self.onActivate)
        self.Bind(wx.adv.EVT_TASKBAR_RIGHT_DOWN, self.onActivate)
    def onActivate(self, evt):
        mark("wx-menu")
        self.PopupMenu(self.menu)
app = wx.App(False)
app.SetAppName("standin-linda")
frame = wx.Frame(None)
icon = Icon()
app.MainLoop()
'''

failures = []
count = 0


def check(name, ok, detail=""):
    global count
    count += 1
    if not ok:
        failures.append(f"{name} {detail}".strip())
        print(f"FAIL: {name} {detail}", flush=True)
    else:
        print(f"ok: {name}", flush=True)


def wait(test, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = test()
        if got:
            return got
        time.sleep(0.1)
    return test()


def marks(name):
    try:
        with open(os.path.join(OUT, name)) as f:
            return len(f.read().split())
    except OSError:
        return 0


started = []


def start(args, **kw):
    p = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, **kw)
    started.append(p)
    return p


# The hidden display: a free number, chosen by Xvfb.
read_fd, write_fd = os.pipe()
xvfb = subprocess.Popen([XVFB, "-displayfd", str(write_fd), "-screen", "0", "1024x768x24",
                         "-nolisten", "tcp"], pass_fds=(write_fd,),
                        stdout=subprocess.DEVNULL, stderr=open(os.path.join(WORK, "xvfb.log"), "w"))
os.close(write_fd)
number = os.read(read_fd, 32).decode().strip()
os.close(read_fd)
if not number.isdigit():
    print("Xvfb did not start", file=sys.stderr)
    sys.exit(1)

env = {
    "PATH": BIN + ":" + os.path.dirname(sys.executable) + ":" + os.environ.get("PATH", ""),
    "HOME": os.path.join(WORK, "home"),
    "XDG_RUNTIME_DIR": os.path.join(WORK, "run"),
    "XDG_CONFIG_HOME": os.path.join(WORK, "home", ".config"),
    "DISPLAY": f":{number}",
    "DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"],
    "NO_AT_BRIDGE": "1",
    "GDK_BACKEND": "x11",
    "GTK_A11Y": "none",
    "LANG": "C.UTF-8",
}
for name in ("GI_TYPELIB_PATH", "PYTHONPATH", "XDG_DATA_DIRS", "GDK_PIXBUF_MODULE_FILE"):
    if name in os.environ:
        env[name] = os.environ[name]

# Only the stand-in spd-say is found.
found = subprocess.run(["sh", "-c", "command -v spd-say"], env=env, capture_output=True,
                       text=True).stdout.strip()
check("the stand-in spd-say is the one found", found == os.path.join(BIN, "spd-say"), found)

import gi  # noqa: E402
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def dcall(name, path, interface, method, args=None, reply=None):
    result = bus.call_sync(name, path, interface, method, args,
                           GLib.VariantType.new(reply) if reply else None,
                           Gio.DBusCallFlags.NONE, 3000, None)
    return result.unpack() if result is not None else None


def items():
    try:
        return dcall("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
                     "org.freedesktop.DBus.Properties", "Get",
                     GLib.Variant("(ss)", ("org.kde.StatusNotifierWatcher",
                                           "RegisteredStatusNotifierItems")), "(v)")[0]
    except GLib.Error:
        return None


def xembed_items():
    return [k for k in items() or [] if "/org/sona/XEmbedTray/" in k]


def title_of(key):
    at = key.find("/")
    props = dcall(key[:at], key[at:], "org.freedesktop.DBus.Properties", "GetAll",
                  GLib.Variant("(s)", ("org.kde.StatusNotifierItem",)), "(a{sv})")[0]
    return props


def item_named(title):
    for key in xembed_items():
        try:
            if title_of(key).get("Title") == title:
                return key
        except GLib.Error:
            pass
    return None


def click(key, method):
    at = key.find("/")
    dcall(key[:at], key[at:], "org.kde.StatusNotifierItem", method, GLib.Variant("(ii)", (0, 0)))


def keys(*names):
    for name in names:
        subprocess.run([XDOTOOL, "key", name], env=env, check=False)
        time.sleep(0.3)


def pointer():
    from Xlib import display
    d = display.Display(env["DISPLAY"])
    try:
        got = d.screen().root.query_pointer()
        return got.root_x, got.root_y
    finally:
        d.close()


def x_tray_owner():
    from Xlib import display
    d = display.Display(env["DISPLAY"])
    try:
        owner = d.get_selection_owner(d.intern_atom("_NET_SYSTEM_TRAY_S0"))
        return getattr(owner, "id", owner)
    finally:
        d.close()


log = open(os.path.join(WORK, "daemon.log"), "w")
try:
    if WM:
        wm_log = open(os.path.join(WORK, "wm.log"), "w")
        start([WM, "--no-composite"] if WM.endswith("marco") else [WM],
              stdout=wm_log, stderr=wm_log)
        time.sleep(2)
    daemon = start([sys.executable, SONA_TRAY, "daemon"], stdout=log, stderr=log)
    check("the tray is on the bus", wait(lambda: items() is not None))
    check("the X11 tray is taken", wait(lambda: x_tray_owner()))

    gtk_log = open(os.path.join(WORK, "gtk-icon.log"), "w")
    gtk_icon = start([sys.executable, "-c", GTK_ICON, OUT], stdout=gtk_log, stderr=gtk_log)
    check("the GtkStatusIcon is embedded", wait(lambda: marks("gtk-embedded")))
    gtk_key = wait(lambda: item_named("Stand-in Status"))
    check("the GtkStatusIcon is listed by its title", gtk_key, repr(xembed_items()))
    if gtk_key:
        props = title_of(gtk_key)
        check("its program is told", props.get("SonaProcessId") == gtk_icon.pid,
              repr(props.get("SonaProcessId")))
        check("it has no menu on the bus", props.get("Menu") == "/")

        where = pointer()
        click(gtk_key, "ContextMenu")
        check("ContextMenu opens the GtkStatusIcon's own menu", wait(lambda: marks("gtk-menu")))
        check("the mouse pointer has not moved", pointer() == where, f"{where} {pointer()}")
        log.flush()
        check("GTK 3 is clicked with XTEST", "Stand-in Status: button 3, clicked with XTEST"
              in open(os.path.join(WORK, "daemon.log")).read())
        keys("Down", "Return")
        check("a line of its menu chosen by keyboard runs", wait(lambda: marks("gtk-hello")))
        click(gtk_key, "Activate")
        check("Activate is a left click on it", wait(lambda: marks("gtk-activated")))

        # The window, as Super+B opens it: Enter on the program.
        window_log = open(os.path.join(WORK, "window.log"), "w")
        window = start([sys.executable, SONA_TRAY, "show"], stdout=window_log,
                       stderr=window_log)
        shown = wait(lambda: subprocess.run([XDOTOOL, "search", "--onlyvisible", "--name",
                                             "^System Tray$"], env=env, capture_output=True,
                                            text=True).stdout.split())
        check("the System Tray window opens", shown)
        if shown:
            if not WM:
                subprocess.run([XDOTOOL, "windowfocus", "--sync", shown[0]], env=env,
                               check=False)
            time.sleep(1)
            before = marks("gtk-menu")
            keys("Return")
            check("Enter in the window opens the program's own menu",
                  wait(lambda: marks("gtk-menu") > before))
            check("the window closes for it", wait(lambda: window.poll() is not None))
            keys("Down", "Return")
            check("and its line runs", wait(lambda: marks("gtk-hello") >= 2))

    if WITH_WX:
        wx_log = open(os.path.join(WORK, "wx-icon.log"), "w")
        # A file of its own, as Linda's linda.py is: the icon is named after it.
        script = os.path.join(WORK, "standin-linda.py")
        with open(script, "w") as f:
            f.write(WX_ICON)
        start([sys.executable, "-I", "-B", script, OUT], stdout=wx_log, stderr=wx_log)
        wx_key = wait(lambda: next((k for k in xembed_items() if k != gtk_key), None))
        check("the wxPython icon is listed", wx_key)
        if wx_key:
            name = title_of(wx_key).get("Title")
            print(f"the wxPython icon is called {name!r}")
            check("it is named after its program", name == "Standin-linda", repr(name))
            click(wx_key, "ContextMenu")
            check("ContextMenu opens the wxPython icon's menu", wait(lambda: marks("wx-menu")))
            keys("Down", "Return")
            check("a line of the wxPython menu chosen by keyboard runs",
                  wait(lambda: marks("wx-hello")))

    # The tray stops: the icons are given back, and their programs carry on.
    daemon.send_signal(signal.SIGTERM)
    check("the tray stops when asked", wait(lambda: daemon.poll() is not None) and daemon.poll() == 0,
          repr(daemon.poll()))
    check("the X11 tray is let go of", wait(lambda: not x_tray_owner()))
    check("the GtkStatusIcon program carries on", gtk_icon.poll() is None)
    check("and knows its tray has gone", wait(lambda: marks("gtk-unembedded")))
finally:
    for p in reversed(started):
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
    xvfb.terminate()
    xvfb.wait(5)
    log.close()

for name in ("daemon.log", "window.log", "gtk-icon.log", "wx-icon.log", "wm.log"):
    path = os.path.join(WORK, name)
    if failures and os.path.exists(path):
        print(f"--- {name}:\n" + open(path).read())
if failures:
    print(f"{len(failures)} of {count} checks failed.")
    sys.exit(1)
print(f"All {count} X11 tray checks passed.")

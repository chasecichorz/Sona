# checks/i38-ocr-test.py: Read Screen Text (Storm Dragon's ocr.py from
# I38, i38-ocr.nix, Super+O) reads the words in a window on the screen
# and says them, and puts them on the clipboard.
#
#     dbus-run-session -- python3 checks/i38-ocr-test.py XVFB OCR FOLDER
#
# XVFB is the Xvfb program, OCR the i38-ocr program, FOLDER an empty
# scratch folder. A window with large words is shown on a hidden display
# of its own (Xvfb picks a free number), with its own HOME and
# XDG_RUNTIME_DIR and no accessibility bus; i38-ocr --screen must say
# them (spd-say is a stand-in that writes down what it was given). This
# Python needs pygobject3 and GTK 3. flake.nix runs it in the build's
# sandbox (checks.i38-ocr), where nothing else is running.

import os
import signal
import subprocess
import sys
import time

XVFB, OCR, WORK = sys.argv[1:4]
WORDS = "Sona reads this window"

BIN = os.path.join(WORK, "bin")
HOME = os.path.join(WORK, "home")
RUN = os.path.join(WORK, "run")
SAID = os.path.join(WORK, "said")
for folder in (BIN, HOME, RUN):
    os.makedirs(folder, exist_ok=True)
os.chmod(RUN, 0o700)
with open(os.path.join(BIN, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({SAID!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(os.path.join(BIN, "spd-say"), 0o755)

read_end, write_end = os.pipe()
xvfb = subprocess.Popen([XVFB, "-displayfd", str(write_end), "-screen", "0", "1024x768x24",
                         "-nolisten", "tcp"], pass_fds=(write_end,),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.close(write_end)
number = os.read(read_end, 16).decode().strip()
os.close(read_end)

env = dict(os.environ)
env.update({"DISPLAY": f":{number}", "HOME": HOME, "XDG_RUNTIME_DIR": RUN,
            "XDG_CONFIG_HOME": os.path.join(HOME, ".config"), "NO_AT_BRIDGE": "1",
            "GDK_BACKEND": "x11", "PATH": BIN + ":" + os.environ.get("PATH", "")})
env.pop("WAYLAND_DISPLAY", None)

WINDOW = f'''
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
w = Gtk.Window(title="OCR test")
w.set_default_size(1000, 300)
label = Gtk.Label()
label.set_markup('<span size="40000" foreground="black">{WORDS}</span>')
w.add(label)
css = Gtk.CssProvider()
css.load_from_data(b"window {{ background-color: white; }}")
Gtk.StyleContext.add_provider_for_screen(w.get_screen(), css, 600)
w.connect("destroy", Gtk.main_quit)
w.show_all()
Gtk.main()
'''

window = subprocess.Popen([sys.executable, "-c", WINDOW], env=env, start_new_session=True)
try:
    time.sleep(3)
    # Its output to a file: xclip stays behind to hold the clipboard, and
    # would keep a pipe open.
    with open(os.path.join(WORK, "ocr.log"), "w") as log:
        subprocess.run([OCR, "--screen"], env=env, timeout=120, stdin=subprocess.DEVNULL,
                       stdout=log, stderr=subprocess.STDOUT)
    print(open(os.path.join(WORK, "ocr.log")).read())
    said = open(SAID).read() if os.path.exists(SAID) else ""
    print("said:", said)
    clip = subprocess.run(["xclip", "-selection", "clipboard", "-o"], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=10).stdout
    print("clipboard:", clip)
finally:
    os.killpg(window.pid, signal.SIGTERM)
    window.wait()
    xvfb.terminate()
    xvfb.wait()

lines = said.splitlines()
assert lines and "performing OCR" in lines[0], f"It did not say it was starting: {said!r}"
assert any(WORDS.lower() in line.lower() for line in lines[1:]), f"The words were not said: {said!r}"
assert WORDS.lower() in clip.lower(), f"The words are not on the clipboard: {clip!r}"
print("Read Screen Text said the words on the screen and put them on the clipboard.")

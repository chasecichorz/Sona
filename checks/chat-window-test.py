#!/usr/bin/env python3
"""checks/chat-window-test.py: Sona Chat's window (sona-barnard) on Sona
Chat's engine (sona-chat-engine), with no terminal Barnard under it.

The real window on a hidden display of the check's own, the real engine,
a Mumble server of the check's own on 127.0.0.1 with the channels Support
and Quiet, and a PulseAudio server of the check's own (a pipe with a tone
is the microphone, the speakers are a null sink: nothing is heard). Bob, a
second engine driven straight over its control link, is in Support and
sees what the window does:

- sona-barnard --server ... --username "Ann Smith" --channel Support
  connects as Ann Smith (no name is set) with Ann's certificate
  (~/.config/barnard/barnard.pem) and goes into Support; the server goes
  in the list once, under Sona's name; the window runs the engine with
  a command pipe, and no terminal Barnard;
- --command "say ..." and a line in the command pipe write to the channel;
- --talk turns talking on and off; with push to talk on, holding
  Control+T talks (keys typed on the hidden display only);
- recording what is heard (Bob talks with the tone): a WAV file with sound;
- a person's volume (louder for Bob) is kept in ~/.barnard.toml;
- started again with --channel Quiet, the window already open moves there;
- Sona Assist's voice help (assist/sona-assist voice_start, pointed at
  this server) opens a private window beside it: no certificate, talking
  at once, nothing added to the server list, and the usual window is not
  thrown off; voice_stop ends it and its engine;
- wrong options are refused.

    python3 checks/chat-window-test.py WINDOW ENGINE MUMBLE-SERVER XVFB PULSEAUDIO-BIN XDOTOOL SONA-ASSIST SCRATCH

Run it inside dbus-run-session, with HOME set to a scratch folder, and
openssl on PATH. Only its own processes are stopped.
"""

import importlib.machinery
import importlib.util
import json
import math
import os
import re
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import wave

WINDOW, ENGINE, MURMUR, XVFB, PULSE_BIN, XDOTOOL, ASSIST, T = sys.argv[1:9]
PORT = 64911
DISPLAY = ":61"
procs = []
fails = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        fails.append(what)


def stop_all():
    for p in reversed(procs):
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def server_log():
    return read(T + "/m/murmur.log")


def wait_for(cond, secs):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.3)
    return False


def wait_log(pattern, secs):
    return wait_for(lambda: re.search(pattern, server_log()), secs)


def said_count(text, log="said.txt"):
    return read(f"{T}/{log}").count(text)


def said(text, secs=15, log="said.txt", more_than=0):
    return wait_for(lambda: said_count(text, log) > more_than, secs)


class Bob:
    """A second engine, driven over its control link as the window does."""

    def __init__(self, env):
        self.msgs, self.state, self.tree = [], {}, []
        self.lock = threading.Lock()
        ours, theirs = socket.socketpair()
        self.sock = ours
        os.makedirs(T + "/bob", exist_ok=True)
        with open(T + "/bob/barnard.toml", "w") as f:
            f.write("NotifyCommand = ''\n")
        self.proc = subprocess.Popen(
            [ENGINE, "-server", f"127.0.0.1:{PORT}", "-insecure", "-username", "Bob",
             "-channel", "Support", "-certificate", "", "-config", T + "/bob/barnard.toml",
             "-sound-volume", "0", "-gui-fd", str(theirs.fileno())],
            pass_fds=(theirs.fileno(),), env=env, stdin=subprocess.DEVNULL,
            stdout=open(T + "/bob/out.txt", "w"), stderr=subprocess.STDOUT)
        procs.append(self.proc)
        theirs.close()
        threading.Thread(target=self.reader, daemon=True).start()

    def reader(self):
        buf = b""
        while True:
            try:
                data = self.sock.recv(65536)
            except OSError:
                return
            if not data:
                return
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                with self.lock:
                    self.msgs.append(m)
                    if m.get("t") == "state":
                        self.state = m
                    elif m.get("t") == "tree":
                        self.tree = m.get("items") or []

    def send(self, cmd):
        self.sock.sendall((cmd + "\n").encode())

    def line(self, text, secs=20):
        def has():
            with self.lock:
                return any(m.get("t") == "line" and text in m.get("text", "") for m in self.msgs)
        return wait_for(has, secs)

    def person(self, name):
        with self.lock:
            return next((it for it in self.tree if it.get("kind") == "user" and it.get("name") == name), None)


def feed_tone(path, seconds):
    """The microphone: a 440 Hz tone into the pipe, as long as it is read."""
    rate, chunk = 48000, 4800
    try:
        f = open(path, "wb")
    except OSError:
        return
    try:
        for start in range(0, rate * seconds, chunk):
            frames = bytearray()
            for i in range(start, start + chunk):
                v = int(12000 * math.sin(2 * math.pi * 440 * i / rate))
                frames += struct.pack("<hh", v, v)
            f.write(frames)
            f.flush()
            time.sleep(chunk / rate * 0.9)
    except OSError:
        pass    # PulseAudio has stopped: the check is over
    finally:
        try:
            f.close()
        except OSError:
            pass


def no_terminal_barnard():
    """No process of ours is terminal Barnard."""
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            exe = os.readlink(f"/proc/{pid}/exe")
        except OSError:
            continue
        if os.path.basename(exe) in ("barnard", ".barnard-wrapped"):
            return False
    return True


home = os.environ["HOME"]
run = T + "/run"
os.makedirs(run, mode=0o700, exist_ok=True)
os.makedirs(T + "/bin", exist_ok=True)
os.makedirs(T + "/rec", exist_ok=True)

# The server, with its two channels put in its database before it starts.
os.makedirs(T + "/m", exist_ok=True)
ini = T + "/m/murmur.ini"
with open(ini, "w") as f:
    f.write(f"database={T}/m/db.sqlite\nlogfile={T}/m/murmur.log\npidfile=\n"
            f"host=127.0.0.1\nport={PORT}\nusers=20\nbonjour=false\n")
subprocess.run([MURMUR, "-ini", ini, "-supw", "supersecret"], capture_output=True, timeout=30)
first = subprocess.Popen([MURMUR, "-fg", "-ini", ini], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
time.sleep(2)
first.terminate()
first.wait(10)
db = sqlite3.connect(T + "/m/db.sqlite")
for cid, name in ((1, "Support"), (2, "Quiet")):
    db.execute("insert into channels (server_id, channel_id, parent_id, name, inheritacl) "
               "values (1, ?, 0, ?, 1)", (cid, name))
db.commit()
db.close()
# In the foreground it writes its log to its output, not to logfile.
murmur = subprocess.Popen([MURMUR, "-fg", "-ini", ini], stdout=open(T + "/m/murmur.log", "w"),
                          stderr=subprocess.STDOUT)
procs.append(murmur)

# The sound: a PulseAudio of the check's own, only on its own socket.
pulse = run + "/pulse.sock"
penv = dict(os.environ, XDG_RUNTIME_DIR=run, PULSE_SERVER="unix:" + pulse)
pa = subprocess.Popen(
    [PULSE_BIN + "/pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--disable-shm=yes",
     "--use-pid-file=no", "-L", f"module-native-protocol-unix socket={pulse} auth-anonymous=1",
     "-L", f"module-pipe-source source_name=tonemic file={T}/mic.fifo format=s16le rate=48000 channels=2",
     "-L", "module-null-sink sink_name=nowhere", "-L", "module-always-sink"],
    env=penv, stdout=open(T + "/pulse.log", "w"), stderr=subprocess.STDOUT)
procs.append(pa)
wait_for(lambda: os.path.exists(pulse), 20)
info = subprocess.run([PULSE_BIN + "/pactl", "info"], env=penv, capture_output=True, text=True)
check(f"unix:{pulse}" in info.stdout, "the check's own PulseAudio answers (nothing reaches real speakers)")
for what, name in (("set-default-source", "tonemic"), ("set-default-sink", "nowhere")):
    subprocess.run([PULSE_BIN + "/pactl", what, name], env=penv, capture_output=True)
threading.Thread(target=feed_tone, args=(T + "/mic.fifo", 180), daemon=True).start()

xvfb = subprocess.Popen([XVFB, DISPLAY, "-nolisten", "tcp", "-screen", "0", "1024x768x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
procs.append(xvfb)
time.sleep(2)

# Ann's settings: Barnard's own file, her certificate, push to talk on.
with open(home + "/.barnard.toml", "w") as f:
    f.write(f"NotifyCommand = ''\nRecordingFormat = 'wav'\nRecordingDirectory = '{T}/rec'\n")
os.makedirs(home + "/.config/barnard", mode=0o700, exist_ok=True)
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "30",
                "-subj", "/CN=Ann", "-keyout", home + "/.config/barnard/barnard.pem",
                "-out", T + "/crt.pem"], capture_output=True, check=True)
with open(home + "/.config/barnard/barnard.pem", "a") as f:
    f.write(read(T + "/crt.pem"))
os.makedirs(home + "/.config/sona", exist_ok=True)
with open(home + "/.config/sona/barnard.json", "w") as f:
    json.dump({"push_to_talk": True}, f)

# The engine, through a stand-in that writes down how it was started.
with open(T + "/bin/engine", "w") as f:
    f.write(f"#!{sys.executable}\nimport os, sys, json\n"
            f"open({T + '/engine-args'!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
            f"os.execv({ENGINE!r}, [{ENGINE!r}] + sys.argv[1:])\n")
os.chmod(T + "/bin/engine", 0o755)
# spd-say, should the window use it: a stand-in that only writes it down.
with open(T + "/bin/spd-say", "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\n"
            f"open({T + '/spd-say.txt'!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n")
os.chmod(T + "/bin/spd-say", 0o755)
os.symlink(WINDOW, T + "/bin/sona-chat")

env = dict(os.environ, DISPLAY=DISPLAY, GDK_BACKEND="x11", NO_AT_BRIDGE="1",
           XDG_RUNTIME_DIR=run, PULSE_SERVER="unix:" + pulse, ALSOFT_DRIVERS="pulse",
           PATH=T + "/bin:" + os.environ.get("PATH", ""),
           SONA_CHAT_ENGINE=T + "/bin/engine", SONA_SAY_LOG=T + "/said.txt",
           # The check's server has a certificate of its own making.
           SONA_BARNARD_EXTRA_ARGS="-insecure",
           SONA_CHAT_SERVER=f"127.0.0.1:{PORT}")
env.pop("WAYLAND_DISPLAY", None)
env.pop("SONA_BARNARD_BIN", None)
address = f"127.0.0.1:{PORT}"


def engine_runs():
    return [json.loads(line) for line in read(T + "/engine-args").splitlines() if line.strip()]


def value_after(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def window_says(*args):
    return subprocess.run([WINDOW] + list(args), env=env, capture_output=True, text=True, timeout=30)


try:
    bob = Bob(dict(env))
    check(wait_for(lambda: bob.state.get("channel") == "Support", 30), "Bob is in Support")

    window = subprocess.Popen([WINDOW, "--server", address, "--username", "Ann Smith",
                               "--channel", "Support"], env=env,
                              stdout=open(T + "/window.out", "w"), stderr=subprocess.STDOUT)
    procs.append(window)
    check(wait_log(r"Moved Ann Smith:\d+\(-1\) to Support\[1:0\]", 40),
          "the window connects as Ann Smith and goes into Support")
    check(bob.line("Ann Smith joined Support"), "Bob sees Ann come in")
    servers = read(home + "/.config/barnard/servers.conf")
    check(servers.count("127.0.0.1") == 1, "the server is in the list once")
    check("Sona Community" in servers, "it is listed under Sona's server name")

    runs = engine_runs()
    first_args = runs[0] if runs else []
    check(value_after(first_args, "-certificate") == home + "/.config/barnard/barnard.pem",
          "the usual window connects with the person's certificate")
    pipe = value_after(first_args, "-fifo")
    check(pipe == run + "/sona-chat/commands", "and with the command pipe in XDG_RUNTIME_DIR")
    check(no_terminal_barnard(), "no terminal Barnard runs under the window")

    time.sleep(1.5)
    r = window_says("--command", "say hello from the command line")
    check(r.returncode == 0, "--command is handed to the open window")
    check(bob.line("Ann Smith: hello from the command line"), "Bob gets Ann's message")
    time.sleep(1.5)
    if pipe and os.path.exists(pipe):
        with open(pipe, "w") as f:
            f.write("say hello from a script\n")
    check(bob.line("Ann Smith: hello from a script"), "a line in the command pipe is sent too")

    window_says("--talk")
    check(said("Talking"), "--talk: Ann talks (the window says so)")
    window_says("--talk")
    check(said("Stopped talking"), "--talk again: she stopped")

    # Push to talk, with keys typed on the hidden display only.
    wid = subprocess.run([XDOTOOL, "search", "--name", "^Sona Chat$"], env=env,
                         capture_output=True, text=True).stdout.split()
    if wid:
        subprocess.run([XDOTOOL, "windowfocus", "--sync", wid[0]], env=env, capture_output=True)
        before = said_count("Talking")
        subprocess.run([XDOTOOL, "keydown", "ctrl+t"], env=env, capture_output=True)
        check(said("Talking", 10, more_than=before), "push to talk: holding Control+T talks")
        time.sleep(1)
        stopped = said_count("Stopped talking")
        subprocess.run([XDOTOOL, "keyup", "ctrl+t"], env=env, capture_output=True)
        check(said("Stopped talking", 10, more_than=stopped), "letting go stops it")
    else:
        check(False, "the window is on the hidden display")

    # Recording what Ann hears: Bob talks (the tone).
    window_says("--command", "record")
    check(said("Recording to"), "Ann records")
    check(wait_for(lambda: (bob.person("Ann Smith") or {}).get("recording"), 10),
          "Bob sees that Ann records")
    bob.send("toggle")
    check(wait_for(lambda: bob.state.get("tx"), 10), "Bob talks")
    time.sleep(4)
    bob.send("toggle")
    window_says("--command", "record")
    time.sleep(2)
    recs = [f for f in os.listdir(T + "/rec") if f.endswith(".wav")]
    check(len(recs) == 1, "a WAV recording was written")
    if recs:
        with wave.open(f"{T}/rec/{recs[0]}") as w:
            data = w.readframes(w.getnframes())
        peak = max((abs(x) for x in struct.unpack("<%dh" % (len(data) // 2), data)), default=0)
        check(peak > 1000, f"it holds Bob's voice (peak {peak})")

    # A person's volume is kept in Barnard's settings file.
    bob_session = (bob.person("Bob") or {}).get("session")
    window_says("--command", f"user {bob_session} up")
    check(wait_for(lambda: "Username = 'Bob'\nBoost = 2" in read(home + "/.barnard.toml"), 10),
          "Bob louder for Ann is kept in ~/.barnard.toml")

    again = window_says("--server", address, "--channel", "Quiet")
    check(again.returncode == 0, "the second start hands its options over and ends")
    check(wait_log(r"Moved Ann Smith:\d+\(-1\) to Quiet\[2:0\]", 20),
          "the window already open moves to Quiet")
    authenticated = len(re.findall(r"Authenticated", server_log()))
    check(authenticated == 2, "it stays on the same connection (Bob and Ann only)")
    check(window.poll() is None, "the window is still open")

    # Sona Assist's voice help, pointed at this server.
    loader = importlib.machinery.SourceFileLoader("sona_assist", ASSIST)
    spec = importlib.util.spec_from_loader("sona_assist", loader)
    assist = importlib.util.module_from_spec(spec)
    loader.exec_module(assist)
    assist.MUMBLE = address
    toml_before = read(home + "/.barnard.toml")
    saved_env = dict(os.environ)
    os.environ.update(env)
    os.environ["SONA_SAY_LOG"] = T + "/said-private.txt"
    command, problem = assist.voice_command("Ann Smith")
    check(command is not None and command[0] == T + "/bin/sona-chat" and "--private" in command
          and "--transmit" in command, "voice help uses Sona Chat's private window")
    helper, problem = assist.voice_start("Ann Smith")
    os.environ.clear()
    os.environ.update(saved_env)
    check(helper is not None, "voice help starts")
    check(bob.line("Ann Smith, Sona Assist joined", 40) or
          wait_for(lambda: bob.person("Ann Smith, Sona Assist") is not None, 5),
          "it connects as 'Ann Smith, Sona Assist'")
    check(said("Talking", 20, "said-private.txt"), "and talks at once")
    runs = engine_runs()
    private_args = runs[-1] if len(runs) > 1 else []
    check(value_after(private_args, "-certificate") == "", "voice help connects without a certificate")
    check("-auto-transmit" in private_args and "-fifo" not in private_args and "-no-save" in private_args,
          "it transmits at once, has no command pipe and saves no settings")
    check(read(home + "/.config/barnard/servers.conf") == servers, "nothing is added to the server list")
    time.sleep(3)
    check("ghost" not in server_log().lower(), "the server does not throw the usual window off")
    check(window.poll() is None and bob.person("Ann Smith") is not None, "Ann's usual window stays on")
    check(read(home + "/.barnard.toml") == toml_before, "~/.barnard.toml is left as it was")
    assist.voice_stop(helper)
    check(helper.poll() is not None, "voice_stop ends voice help's window")
    check(wait_for(lambda: bob.person("Ann Smith, Sona Assist") is None, 15),
          "and it has left the server")

    bad = window_says("--bogus")
    check(bad.returncode == 2 and "unknown option --bogus" in bad.stderr, "a wrong option is refused")
    check(window_says("--channel", "Support").returncode == 2, "--channel without --server is refused")
    check(window_says("--private").returncode == 2, "--private without --server is refused")

    window.terminate()
    try:
        window.wait(15)
    except subprocess.TimeoutExpired:
        pass
    check(wait_for(lambda: bob.person("Ann Smith") is None, 15), "closing the window takes Ann off the server")
finally:
    stop_all()

if fails:
    print("--- window output ---")
    print(read(T + "/window.out"))
    print("--- engine runs ---")
    print(read(T + "/engine-args"))
    print("--- what was said ---")
    print(read(T + "/said.txt"))
    print("--- server log ---")
    print(server_log())
    sys.exit(1)
print("ALL PASSED")

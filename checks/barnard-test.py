#!/usr/bin/env python3
"""checks/barnard-test.py: Barnard's control link (gui.go in Sona Chat), which
the Barnard window (sona-barnard) uses.

Two Barnards in tone-test mode (no sound card) on a Mumble server of the
check's own, on 127.0.0.1 only: connecting, the channel and people list,
the actions menu and its questions (an administrator makes a channel),
channel passwords (set, refused, asked, wrong, right, saved, removed),
channel information, and roles and permissions for people,
moving, channel and private messages, local mute and volume reset, self
mute, transmission, "remember transmission state", the microphone level,
and quitting, by command and by closing the link.

    python3 checks/barnard-test.py BARNARD MUMBLE-SERVER SCRATCH-FOLDER

Run it with HOME set to a scratch folder whose .barnard.toml says
NotifyCommand = '' (no event sounds). Only its own processes are stopped.
"""

import fcntl
import json
import os
import socket
import struct
import subprocess
import sys
import termios
import time

BARNARD = sys.argv[1]
MURMUR = sys.argv[2]
T = sys.argv[3]            # scratch folder
PORT = 64901
procs = []
fails = []

def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        fails.append(what)

os.makedirs(T + "/m", exist_ok=True)
ini = T + "/m/murmur.ini"
open(ini, "w").write(f"""database={T}/m/db.sqlite
logfile={T}/m/murmur.log
pidfile=
host=127.0.0.1
port={PORT}
welcometext="Welcome to the test server"
users=20
bonjour=false
""")
subprocess.run([MURMUR, "-ini", ini, "-supw", "supersecret"], capture_output=True, timeout=30)
murmur = subprocess.Popen([MURMUR, "-fg", "-ini", ini], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
procs.append(murmur)
time.sleep(1.5)

class Client:
    def __init__(self, name, password="", certificate=False):
        self.name = name
        self.msgs = []
        self.state = {}
        self.tree = []
        self.menu = None
        ours, theirs = socket.socketpair()
        master, slave = os.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
        args = [BARNARD, "-server", f"127.0.0.1:{PORT}", "-insecure", "-username", name,
                "--tone-test", "--tone-out", f"{T}/{name}.pcm", "--gui-fd", str(theirs.fileno())]
        if certificate:
            # Registration needs one (roles and permissions).
            pem = f"{T}/{name}.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                            "-subj", f"/CN={name}", "-keyout", pem, "-out", pem + ".crt"],
                           check=True, capture_output=True)
            with open(pem, "a") as f:
                f.write(open(pem + ".crt").read())
            args += ["-certificate", pem]
        if password:
            pf = f"{T}/{name}.pw"
            open(pf, "w").write(password)
            os.chmod(pf, 0o600)
            args += ["-password-file", pf]
        def pre():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        self.err = open(f"{T}/{name}.err", "w")
        self.proc = subprocess.Popen(args, stdin=slave, stdout=slave, stderr=self.err,
                                     pass_fds=(theirs.fileno(),), preexec_fn=pre, env=dict(os.environ, TERM="xterm"))
        procs.append(self.proc)
        theirs.close(); os.close(slave)
        self.sock, self.master, self.buf = ours, master, b""
        os.set_blocking(master, False)
        ours.setblocking(False)

    def pump(self):
        try:
            while os.read(self.master, 65536): pass
        except (BlockingIOError, OSError): pass
        try:
            data = self.sock.recv(65536)
        except BlockingIOError:
            return
        if not data:
            self.eof = True
            return
        self.buf += data
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            m = json.loads(line)
            self.msgs.append(m)
            if m["t"] == "state": self.state = m
            if m["t"] == "tree": self.tree = m["items"]
            if m["t"] == "menu": self.menu = m

    def send(self, cmd):
        self.sock.setblocking(True); self.sock.sendall((cmd + "\n").encode()); self.sock.setblocking(False)

    def lines(self):
        return [m["text"] for m in self.msgs if m["t"] == "line"]

def pump_all(clients, secs, until=None):
    end = time.time() + secs
    while time.time() < end:
        for c in clients: c.pump()
        if until and until(): return True
        time.sleep(0.05)
    return until() if until else True

def find(items, kind, name):
    return next((i for i in items if i["kind"] == kind and i["name"] == name), None)

try:
    a = Client("Tester", certificate=True)
    b = Client("SuperUser", "supersecret")
    cl = [a, b]
    ok = pump_all(cl, 15, lambda: a.state.get("connected") and b.state.get("connected"))
    check(ok, "both clients connected")
    check(any(m["t"] == "hello" and m["version"] == 1 for m in a.msgs), "hello with version 1")
    check(any(l.startswith("Connected to") for l in a.lines()), "a 'Connected to' log line")
    check(any("Welcome" in l for l in a.lines()), "welcome message line")
    check(any(m["t"] == "event" and m["event"] == "connect" for m in a.msgs), "connect event")
    pump_all(cl, 1)
    check(find(a.tree, "user", "SuperUser") is not None and find(a.tree, "channel", "Root") is not None,
          "tree has Root and the other person")
    check(a.state.get("name") == "Tester" and a.state.get("channel") == "Root", "state: name and channel")

    # B (admin) makes a channel through Barnard's actions menu and its question.
    b.send("menu channel 0")
    pump_all(cl, 1.5)
    labels = json.dumps(b.menu)
    check(b.menu and b.menu.get("open") and "Create child channel" in labels, "admin menu has Create child channel")
    check("Open keyboard help" not in labels and "Close actions menu" not in labels, "terminal-only items left out")
    def find_item(items, label):
        for it in items:
            if it["label"] == label: return it
            r = find_item(it.get("children", []), label)
            if r: return r
    item = find_item(b.menu["items"], "Create child channel")
    b.send(f"menuact {item['id']} {item['label']}")
    check(pump_all(cl, 3, lambda: any(m["t"] == "prompt" for m in b.msgs)), "action asks its question (prompt event)")
    b.send("prompt Lobby")
    check(pump_all(cl, 3, lambda: find(a.tree, "channel", "Lobby")), "new channel Lobby appears for the other client")
    b.send("menuact 99 Nothing")
    pump_all(cl, 0.5)
    check(any("menu changed" in l for l in b.lines()), "stale menu choice refused")
    b.send("menuclose")

    # A goes to Lobby; B hears about it.
    lobby = find(a.tree, "channel", "Lobby")
    n_b = len(b.lines())
    a.send(f"join {lobby['id']}")
    check(pump_all(cl, 3, lambda: a.state.get("channel") == "Lobby"), "join: state says Lobby")
    pump_all(cl, 1)
    print("     B heard:", b.lines()[n_b:])
    check(any("Tester" in l for l in b.lines()[n_b:]), "the other client logs the move")
    b.send(f"join {lobby['id']}")
    pump_all(cl, 1.5)
    n_a = len(a.lines())
    print("     A heard:", a.lines()[-3:])

    # Chat.
    b.send("say hello from the admin")
    check(pump_all(cl, 3, lambda: "SuperUser: hello from the admin" in a.lines()), "channel message arrives")
    check(any(m["t"] == "event" and m["event"] == "msg" for m in a.msgs), "msg event")
    sess_a = a.state["session"]
    b.send(f"pm {sess_a} a secret")
    check(pump_all(cl, 3, lambda: "pm/SuperUser/Tester: a secret" in a.lines()), "private message arrives")
    check("pm/SuperUser/Tester: a secret" in b.lines(), "sender's log shows the private message")
    b.send(f"select {sess_a}")
    check(pump_all(cl, 2, lambda: b.state.get("pm_name") == "Tester"), "select: private messages to Tester")
    b.send("select none")
    check(pump_all(cl, 2, lambda: "pm_name" not in b.state), "select none")
    b.send("slash nosuchcommand")
    check(pump_all(cl, 2, lambda: "Unknown command: /nosuchcommand" in b.lines()), "slash: unknown command reported")

    # A mutes B locally, volume, reset.
    sess_b = b.state["session"]
    a.send(f"user {sess_b} mute")
    check(pump_all(cl, 2, lambda: (find(a.tree, "user", "SuperUser") or {}).get("local_muted")), "local mute shows in tree")
    check(any("Locally muted SuperUser" in l for l in a.lines()), "local mute log line")
    a.send(f"user {sess_b} reset")
    check(pump_all(cl, 2, lambda: not (find(a.tree, "user", "SuperUser") or {}).get("local_muted")), "reset unmutes")
    a.send(f"channel {lobby['id']} mute")
    check(pump_all(cl, 2, lambda: (find(a.tree, "channel", "Lobby") or {}).get("muted")), "channel mute")
    a.send(f"channel {lobby['id']} reset")
    pump_all(cl, 1)

    # Self: mute, deafen, transmission, remember.
    a.send("mute")
    check(pump_all(cl, 2, lambda: a.state.get("self_muted")), "self mute in state")
    check(pump_all(cl, 2, lambda: (find(b.tree, "user", "Tester") or {}).get("self_muted")), "the other sees Tester muted")
    a.send("mute")
    pump_all(cl, 1)
    a.send("toggle")
    check(pump_all(cl, 2, lambda: a.state.get("tx")), "toggle: transmitting")
    a.send("toggle")
    check(pump_all(cl, 2, lambda: not a.state.get("tx")), "toggle: not transmitting")
    before = a.state.get("remember_tx")
    a.send("remember")
    check(pump_all(cl, 2, lambda: a.state.get("remember_tx") == (not before)), "remember transmission state toggles")
    a.send("micvolume down")
    check(pump_all(cl, 2, lambda: a.state.get("mic_volume") == 90), "mic volume down to 90")
    a.send("micvolume reset")
    pump_all(cl, 1)

    # Menu for a person, as a plain user: no admin items.
    a.send(f"menu user {sess_b}")
    pump_all(cl, 1.5)
    labels = json.dumps(a.menu)
    check("Request user comment for SuperUser" in labels, "user menu has information actions")
    check("Kick SuperUser" not in labels, "plain user does not get Kick")
    a.send("menuclose")

    # Channel passwords (Sona Chat, channels.go): the admin makes a
    # channel and puts a password on it; the other person is refused, is
    # asked for the password with the typing hidden, a wrong one is
    # refused and not kept, the right one lets them in and is saved.
    b.send("menu channel 0")
    pump_all(cl, 1.5)
    item = find_item(b.menu["items"], "Create child channel")
    b.send(f"menuact {item['id']} {item['label']}")
    pump_all(cl, 1.5)
    b.send("prompt Secret")
    check(pump_all(cl, 3, lambda: find(a.tree, "channel", "Secret")), "channel Secret made")
    secret = find(b.tree, "channel", "Secret")
    b.send(f"menu channel {secret['id']}")
    pump_all(cl, 1.5)
    labels = json.dumps(b.menu)
    check("Set channel password" in labels and "Remove channel password" in labels,
          "admin menu has Set and Remove channel password")
    check("Channel information for Secret" in labels, "menu has Channel information")
    check("Set channel position" in labels, "menu has Set channel position")
    n_prompts = sum(1 for m in b.msgs if m["t"] == "prompt")
    item = find_item(b.menu["items"], "Set channel password")
    b.send(f"menuact {item['id']} {item['label']}")
    check(pump_all(cl, 3, lambda: any(m["t"] == "prompt" and m.get("secret")
                                       for m in b.msgs[n_prompts:] if True)),
          "Set channel password asks with the typing hidden")
    b.send("prompt open-sesame")
    check(pump_all(cl, 4, lambda: any("Channel password set for Secret" in l for l in b.lines())),
          "the password is set")
    check(not any("open-sesame" in l for l in b.lines() + a.lines()), "the password is never shown")
    b.send("menuclose")
    pump_all(cl, 1)

    n_msgs = len(a.msgs)
    a.send(f"join {secret['id']}")
    check(pump_all(cl, 4, lambda: any(m["t"] == "prompt" and m.get("secret") and "password" in m["label"]
                                       for m in a.msgs[n_msgs:])),
          "refused at the door, the person is asked for the password")
    check(a.state.get("channel") != "Secret", "without the password they stay out")
    n_msgs = len(a.msgs)
    a.send("prompt wrong-word")
    check(pump_all(cl, 4, lambda: any(m["t"] == "prompt" and "wrong" in m["label"]
                                       for m in a.msgs[n_msgs:])),
          "a wrong password is refused and asked again")
    a.send("prompt open-sesame")
    check(pump_all(cl, 4, lambda: a.state.get("channel") == "Secret"), "the right password lets them in")
    check(pump_all(cl, 2, lambda: any("password is saved" in l for l in a.lines())), "the password is saved")
    toml = open(os.path.join(os.environ["HOME"], ".barnard.toml")).read()
    check("open-sesame" in toml and "wrong-word" not in toml,
          "the settings keep the right password and not the wrong one")

    a.send(f"menu channel {secret['id']}")
    pump_all(cl, 1.5)
    item = find_item(a.menu["items"], "Channel information for Secret")
    a.send(f"menuact {item['id']} {item['label']}")
    check(pump_all(cl, 3, lambda: any(l.startswith("Channel Secret; 1 person;") for l in a.lines())),
          "Channel information says the channel and its people")
    check("Set channel password" not in json.dumps(a.menu), "a plain user can't set passwords")
    a.send("menuclose")

    b.send(f"menu channel {secret['id']}")
    pump_all(cl, 1.5)
    item = find_item(b.menu["items"], "Remove channel password")
    b.send(f"menuact {item['id']} {item['label']}")
    check(pump_all(cl, 4, lambda: any("Channel password removed for Secret" in l for l in b.lines())),
          "the password is removed")
    b.send("menuclose")
    pump_all(cl, 1)
    lobby_id = find(a.tree, "channel", "Lobby")["id"]
    a.send(f"join {lobby_id}")
    pump_all(cl, 2)

    # Roles and permissions (Sona Chat, people.go): the admin registers
    # Tester, makes them a server administrator, lists the administrators,
    # denies them speaking in a channel, reads it back, and takes it all
    # away again.
    def act(c, target, label, wait=1.5):
        c.send(f"menu {target}")
        pump_all(cl, 1.5)
        item = find_item(c.menu["items"], label) if c.menu else None
        if not item:
            c.send("menuclose")
            return False
        c.send(f"menuact {item['id']} {item['label']}")
        pump_all(cl, wait)
        c.send("menuclose")
        pump_all(cl, 0.5)
        return True
    sess_a = a.state["session"]
    check(act(b, f"user {sess_a}", "Register Tester", 2), "an unregistered person can be registered from Roles")
    check(pump_all(cl, 4, lambda: act(b, f"user {sess_a}", "Make Tester a server administrator", 2)),
          "a registered person can be made a server administrator")
    check(pump_all(cl, 3, lambda: any("Tester is now a server administrator" in l for l in b.lines())),
          "the admin hears that Tester is a server administrator")
    act(b, "channel 0", "List server administrators", 2)
    check(any(l.startswith("Server administrators (1): Tester") for l in b.lines()),
          "List server administrators names Tester")
    a.send("menu channel 0")
    pump_all(cl, 2)
    check("Create child channel" in json.dumps(a.menu), "as an administrator, Tester can make channels")
    a.send("menuclose")
    lobby_id = find(a.tree, "channel", "Lobby")["id"]
    a.send(f"join {lobby_id}")
    pump_all(cl, 2)
    check(act(b, f"user {sess_a}", "Deny Tester to speak", 2), "Permissions has Deny Tester to speak")
    check(any("Tester may no longer speak in Lobby" in l for l in b.lines()), "speaking denied for Tester in Lobby")
    act(b, f"user {sess_a}", "Say Tester's roles and permissions in Lobby", 2)
    check(any(l.startswith("Tester in Lobby:") and "may not speak" in l for l in b.lines()),
          "Tester's roles and permissions are read back")
    act(b, f"user {sess_a}", "Let the channel's usual rules decide whether Tester may speak", 2)
    check(any("the channel's usual rules decide who may speak in Lobby" in l for l in b.lines()),
          "a permission can be left to the channel's rules")
    check(act(b, f"user {sess_a}", "Remove Tester as server administrator", 2) and
          any("Tester is no longer a server administrator" in l for l in b.lines()),
          "a server administrator can be removed")

    # Leaving.
    n_b = len(b.lines())
    a.send("exit")
    try:
        a.proc.wait(5)
        check(True, "exit command ends Barnard")
    except subprocess.TimeoutExpired:
        check(False, "exit command ends Barnard")
    pump_all([b], 2)
    print("     B heard:", b.lines()[n_b:])
    check(any("Tester" in l for l in b.lines()[n_b:]), "the other client hears Tester leave")
    # Closing the link ends Barnard too.
    b.sock.close()
    try:
        b.proc.wait(5)
        check(True, "closing the control link ends Barnard")
    except subprocess.TimeoutExpired:
        check(False, "closing the control link ends Barnard")
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
            try: p.wait(3)
            except subprocess.TimeoutExpired: p.kill()
print("FAILED:" if fails else "ALL PASSED", fails if fails else "")
sys.exit(1 if fails else 0)

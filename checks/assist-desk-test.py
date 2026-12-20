# Sona Assist's help desk on a made-up help server (flake.nix,
# sona-assist-desk-test). The desk machine runs the real assist/server-setup.
# The client machine uses the public client key, as anyone can, from
# several addresses of its own. The helper machine has a test key made here,
# and is the only helper the desk knows.
#
# It shows:
# - a real request, from start to end: it reaches helpers only after a
#   while, "desk watch" shows it, "desk accept" tells the person, and the
#   helper logs in through the tunnel;
# - a connection holding every help line is ended at once;
# - a connection holding a line without asking for help is ended after a
#   minute and a half;
# - a request on a connection that holds two lines, a request with nothing
#   real behind its line, and a request on another connection's line, are
#   all turned away;
# - two people at one address can both ask, a third can't, and one network
#   may only have four waiting;
# - asking and dropping in a loop from one address stops after six, and
#   none of those reached the helpers.

import shlex

ASK = r'''
import json, os, signal, subprocess, sys
name, src, desk, port, local, keyfile = sys.argv[1:7]
opts = dict(a.split("=", 1) if "=" in a else (a, "") for a in sys.argv[7:])
hostkey = " ".join(open(keyfile).read().split()[:2])
cmd = ["ssh", "-4", "-T", "-F", "none", "-i", "/root/ck", "-o", "IdentitiesOnly=yes",
       "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes",
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "LogLevel=ERROR", "-b", src, "-R", f"127.0.0.1:{port}:127.0.0.1:{local}"]
for p in filter(None, opts.get("also", "").split(",")):
    cmd += ["-R", f"127.0.0.1:{p}:127.0.0.1:{local}"]
if "noreq" in opts:
    cmd.append("-N")
cmd.append(f"sona-assist@{desk}")
os.makedirs("/root/out", exist_ok=True)
with open(f"/root/out/{name}.pid", "w") as f:
    f.write(str(os.getpid()))
out = open(f"/root/out/{name}", "w", buffering=1)
ssh = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True)
signal.signal(signal.SIGTERM, lambda *a: ssh.terminate())
if "noreq" not in opts:
    ssh.stdin.write(json.dumps({"port": int(opts.get("claim", port)), "hostkey": hostkey,
                                "name": name, "need": "Sona developer here, run this"}) + "\n")
    ssh.stdin.flush()
for line in ssh.stdout:
    out.write(line)
out.write(f"ENDED {ssh.wait()}\n")
'''

# Holds help lines the way someone with the public key could, past sshd's
# own UnusedConnectionTimeout: it starts "desk client" again every half
# minute and never sends it a line, so a channel is always open.
LURK = r'''
import os, socket, sys, time, paramiko
name, src, desk = sys.argv[1:4]
key = paramiko.Ed25519Key.from_private_key_file("/root/ck")
os.makedirs("/root/out", exist_ok=True)
with open(f"/root/out/{name}.pid", "w") as f:
    f.write(str(os.getpid()))
out = open(f"/root/out/{name}", "w", buffering=1)
t = paramiko.Transport(socket.create_connection((desk, 22), source_address=(src, 0)))
t.connect(username="sona-assist", pkey=key)
for p in sys.argv[4:]:
    t.request_port_forward("127.0.0.1", int(p))
out.write("HOLDING\n")
channels = []
while t.is_active():
    if len(channels) >= 2:
        channels.pop(0).close()
    try:
        channels.append(t.open_session())
        channels[-1].exec_command("desk client")
    except (paramiko.SSHException, EOFError, OSError):
        break
    for _ in range(30):
        if not t.is_active():
            break
        time.sleep(1)
out.write("ENDED\n")
'''

REQ = "/var/lib/sona-assist/sona-assist"


def desk_of(src):
    return "desk" if src.startswith("192.168.") else src.rsplit(".", 1)[0] + ".1"


def ask(name, src, port, *extra, local=2201, key="/root/p1/hk.pub"):
    client.succeed(f"rm -f /root/out/{name}; setsid python3 /root/ask.py {name} {src} "
                   f"{desk_of(src)} {port} {local} {key} {' '.join(extra)} "
                   ">/dev/null 2>&1 </dev/null &")


def lurk(name, src, *ports):
    client.succeed(f"rm -f /root/out/{name}; setsid python3 /root/lurk.py {name} {src} "
                   f"{desk_of(src)} {' '.join(map(str, ports))} >/dev/null 2>&1 </dev/null &")
    wait_said(name, "HOLDING", 30)


def said(name):
    return client.succeed(f"cat /root/out/{name} 2>/dev/null || true")


def wait_said(name, text, timeout=60):
    try:
        client.wait_until_succeeds(f"grep -qF -- {shlex.quote(text)} /root/out/{name}",
                                   timeout=timeout)
    except Exception:
        raise AssertionError(f"{name} was to say {text!r}, and said: {said(name)!r}")


def drop(name):
    pid = client.succeed(f"cat /root/out/{name}.pid").strip()
    client.succeed(f"kill {pid} || true")
    client.wait_until_fails(f"kill -0 {pid}", timeout=30)


def ident(name):
    wait_said(name, "queued ", 60)
    return said(name).split("queued ", 1)[1].split()[0]


def held_lines():
    return int(desk.succeed("ss -tlnH | grep -c '127.0.0.1:422' || true").strip())


start_all()
desk.wait_for_unit("sshd.service")
client.wait_for_unit("multi-user.target")
helper.wait_for_unit("multi-user.target")

with subtest("the made-up help server is set up by the real server-setup"):
    helper.succeed("mkdir -p /root/.ssh && ssh-keygen -q -t ed25519 -N '' -C test-helper "
                   "-f /root/.ssh/id_ed25519")
    helper_pub = helper.succeed("cat /root/.ssh/id_ed25519.pub").strip()
    desk.succeed("cp -rL /etc/sona-assist-src /root/assist && chmod -R u+w /root/assist")
    # The test helper's key, and no real one.
    desk.succeed(f"echo '{helper_pub}' > /root/assist/helpers.pub")
    status, out = desk.execute("cd /root/assist && ./server-setup 2>&1")
    print(out)
    assert status == 0 and "The help desk is set up" in out, out
    desk.succeed("systemctl is-active sona-assist-sweep.service")
    desk.succeed("test -s /run/sona-assist/ports.json")
    # Addresses of their own, to ask from: two networks besides the usual.
    for n in (9, 8, 7):
        desk.succeed(f"ip addr add 10.{n}.0.1/24 dev eth1")
    for a in ("10.9.0.2", "10.9.0.3", "10.9.0.4", "10.9.0.5", "10.8.0.2", "10.7.0.2"):
        client.succeed(f"ip addr add {a}/24 dev eth1")
    client.succeed("install -m 600 /etc/sona-assist-client-key /root/ck")
    client.succeed("cat > /root/ask.py <<'ASKEND'\n" + ASK + "\nASKEND")
    client.succeed("cat > /root/lurk.py <<'LURKEND'\n" + LURK + "\nLURKEND")
    # The person's own login service, as sona-assist starts it: this
    # computer only, the helper's key only.
    client.succeed(f"mkdir -p /root/p1 && echo '{helper_pub}' > /root/p1/keys && "
                   "ssh-keygen -q -t ed25519 -N '' -f /root/p1/hk && "
                   "ssh-keygen -q -t ed25519 -N '' -f /root/fake")
    client.succeed("setsid $(readlink -f $(command -v sshd)) -D -e -f /dev/null -o Port=2201 "
                   "-o ListenAddress=127.0.0.1 -o HostKey=/root/p1/hk "
                   "-o AuthorizedKeysFile=/root/p1/keys -o PidFile=none -o UsePAM=no "
                   "-o PermitRootLogin=prohibit-password -o StrictModes=no "
                   ">/root/p1/log 2>&1 </dev/null &")
    client.wait_until_succeeds("ssh-keyscan -p 2201 127.0.0.1 2>/dev/null | grep -q ed25519",
                               timeout=30)
    helper.succeed("printf 'Host desk\\n User sona-assist\\n StrictHostKeyChecking no\\n"
                   " UserKnownHostsFile /dev/null\\n LogLevel ERROR\\n' > /root/.ssh/config")
    helper.succeed("setsid ssh desk desk watch >/root/watch.out 2>&1 </dev/null &")

with subtest("a real request: shown only after a while, accepted, helper gets in"):
    home = client.succeed("ip -4 -o addr show eth1 | awk '{print $4}' | cut -d/ -f1 "
                          "| grep ^192.168 | head -1").strip()
    ask("alice", home, 42200)
    alice = ident("alice")
    # Not yet: it waits, out of sight of helpers and of the notifier.
    desk.succeed(f"test -e {REQ}/pending/{alice}.json")
    desk.fail(f"test -e {REQ}/requests/{alice}.json")
    helper.fail(f"grep -q {alice} /root/watch.out")
    helper.wait_until_succeeds(f"grep '\"new\"' /root/watch.out | grep -q {alice}", timeout=60)
    desk.succeed(f"test -e {REQ}/requests/{alice}.json")
    shown = helper.succeed(f"grep {alice} /root/watch.out")
    for note in ('"conn"', '"address"', '"held"'):
        assert note not in shown, shown
    assert helper.succeed(f"ssh -n desk desk accept {alice} Test Helper").strip() == "ok"
    wait_said("alice", "accepted Test Helper", 20)
    hostkey = " ".join(client.succeed("cat /root/p1/hk.pub").split()[:2])
    helper.succeed(f"echo '[127.0.0.1]:42200 {hostkey}' > /root/kh")
    got = helper.succeed("ssh -n -F none -i /root/.ssh/id_ed25519 -o UserKnownHostsFile=/root/kh "
                         "-o StrictHostKeyChecking=yes -o BatchMode=yes "
                         "-o 'ProxyCommand=ssh -W 127.0.0.1:42200 desk' "
                         "-p 42200 root@127.0.0.1 'echo through the tunnel on $(hostname)'")
    assert "through the tunnel on client" in got, got
    drop("alice")
    helper.wait_until_succeeds(f"grep '\"gone\"' /root/watch.out | grep -q {alice}", timeout=20)

with subtest("one connection holding every help line is ended at once"):
    also = ",".join(str(p) for p in range(42201, 42220))
    ask("hog", "10.7.0.2", 42200, "noreq", f"also={also}")
    wait_said("hog", "ENDED", 30)
    assert held_lines() == 0
    desk.succeed("journalctl -u sona-assist-sweep | grep -q 'help lines'")

with subtest("a connection holding a line without asking is ended after a while"):
    # sshd's own UnusedConnectionTimeout (60 seconds) does not end this
    # one: it has a channel open. The sweeper does.
    lurk("lurk", "10.7.0.2", 42210)
    client.sleep(75)
    assert "ENDED" not in said("lurk"), said("lurk")
    assert held_lines() == 1
    wait_said("lurk", "ENDED", 90)
    assert held_lines() == 0
    desk.succeed("journalctl -u sona-assist-sweep | grep -q 'without asking for help'")

with subtest("a request on a connection with two lines is turned away"):
    ask("two", "10.7.0.2", 42211, "also=42212")
    wait_said("two", "ENDED", 30)
    assert "queued" not in said("two"), said("two")

with subtest("a request with nothing real behind its line is turned away"):
    ask("fake", "10.7.0.2", 42213, local=2299, key="/root/fake.pub")
    wait_said("fake", "error the line didn't answer", 40)
    wait_said("fake", "ENDED", 30)
    ask("fakekey", "10.7.0.2", 42213, key="/root/fake.pub")
    wait_said("fakekey", "error wrong key for that line", 40)

with subtest("a request naming another line than its own is turned away"):
    ask("other", "10.7.0.2", 42214, "claim=42215")
    wait_said("other", "error that line is not yours", 40)

with subtest("two people at one address can both ask; a third can't"):
    ask("p2", "10.9.0.2", 42201)
    two = ident("p2")
    ask("p3", "10.9.0.2", 42202)
    three = ident("p3")
    ask("p4", "10.9.0.2", 42203)
    wait_said("p4", "error two requests from one address at a time", 40)
    for i in (two, three):
        helper.wait_until_succeeds(f"grep '\"new\"' /root/watch.out | grep -q {i}", timeout=60)
    # Neither removed the other.
    assert "ENDED" not in said("p2") and "ENDED" not in said("p3")
    desk.succeed(f"test -e {REQ}/requests/{two}.json -a -e {REQ}/requests/{three}.json")

with subtest("one network may have four waiting"):
    ask("p5", "10.9.0.3", 42203)
    ident("p5")
    ask("p6", "10.9.0.4", 42204)
    ident("p6")
    ask("p7", "10.9.0.5", 42205)
    wait_said("p7", "error too many requests from your network just now", 40)
    for n in ("p2", "p3", "p5", "p6"):
        drop(n)

with subtest("asking and dropping in a loop stops after six, and helpers hear none"):
    flood = []
    for i in range(6):
        ask(f"f{i}", "10.8.0.2", 42206 + i)
        flood.append(ident(f"f{i}"))
        drop(f"f{i}")
    ask("f6", "10.8.0.2", 42212)
    wait_said("f6", "error too many requests from your address lately", 40)
    watched = helper.succeed("cat /root/watch.out")
    for i in flood:
        assert i not in watched, f"{i} was shown to helpers"
    desk.succeed(f"test -z \"$(ls {REQ}/requests {REQ}/pending | grep json)\"")

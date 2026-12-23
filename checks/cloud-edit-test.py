# checks/cloud-edit-test.py: tests changing a cloud account, and the folder
# it starts in, in Sona Manager's Cloud Storage (sona-tools/sona), against
# a stand-in rclone.
#
#     python3 checks/cloud-edit-test.py [FOLDER]
#
# FOLDER is the Sona folder (this one if left out). It needs Python only.
# Everything happens in a scratch folder that is its own home folder: the
# real rclone, the real rclone settings and the real Cloud folder are never
# used. rclone and systemctl are stand-ins, written below. The stand-in
# rclone pretends another computer with the folders "", "/", "/home" and
# "www", which only the user "kevin" or "root" may sign in to.
#
# What it proves: an account can start in another folder (/ for the whole
# computer), written so systemd reads it back exactly; a folder that isn't
# there is refused when adding, and nothing is added; user name, port and
# password can be changed; settings that don't work, or a folder that
# doesn't start, leave the account exactly as it was; passwords are
# scrambled and never on a command line; a saved password can be
# forgotten; removing an account takes its start folder away; other
# accounts are left alone.

import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import stat
import sys
import tempfile

TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                      else os.path.join(os.path.dirname(__file__), ".."))
scratch = tempfile.mkdtemp(prefix="cloud-edit-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
HOME = os.path.join(scratch, "home")
BIN = os.path.join(scratch, "bin")
LOG = os.path.join(scratch, "calls.log")
os.makedirs(HOME)
os.makedirs(BIN)
os.environ.update(HOME=HOME, XDG_CONFIG_HOME=os.path.join(HOME, ".config"),
                  XDG_STATE_HOME=os.path.join(HOME, ".local/state"),
                  STANDIN_LOG=LOG, PATH=BIN + os.pathsep + os.environ.get("PATH", ""))
os.environ.pop("RCLONE_CONFIG", None)

RCLONE = r'''#!PYTHON
# A stand-in for rclone: keeps its settings in a file the way rclone does,
# and pretends another computer behind every SFTP account.
import configparser, json, os, sys
home = os.environ["HOME"]
path = os.path.join(home, ".config", "rclone", "rclone.conf")
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps(["rclone"] + sys.argv[1:]) + "\n")
def load():
    c = configparser.RawConfigParser(delimiters=("=",))
    c.optionxform = str
    c.read(path)
    return c
def save(c):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        c.write(f)
    os.chmod(path, 0o600)
a = sys.argv[1:]
if a[:2] == ["listremotes", "--long"]:
    c = load()
    for n in c.sections():
        print(f"{n}: {c[n]['type']}")
elif a[:2] == ["config", "dump"]:
    c = load()
    print(json.dumps({n: dict(c[n]) for n in c.sections()}))
elif a[:2] == ["config", "file"]:
    print("Configuration file is stored at:")
    print(path)
elif a[:2] == ["config", "create"]:
    c = load()
    name, kind = a[2], a[3]
    c[name] = {"type": kind}
    for kv in a[4:]:
        if "=" in kv:
            k, v = kv.split("=", 1)
            c[name][k] = v
    save(c)
elif a[:2] == ["config", "delete"]:
    c = load()
    c.remove_section(a[2])
    save(c)
elif a[:2] == ["obscure", "-"]:
    print("obscured-" + sys.stdin.read().strip())
elif a[:3] == ["lsf", "--max-depth", "1"]:
    name, _, folder = a[3].partition(":")
    s = load()[name]
    if s.get("user") not in ("kevin", "root"):
        sys.stderr.write("ERROR : : error reading source root directory: couldn't "
                         "connect SSH: ssh: handshake failed: ssh: unable to "
                         "authenticate, attempted methods [none password]\n")
        sys.exit(1)
    if s.get("port", "22") != "22" and s.get("port") != "4141":
        sys.stderr.write("couldn't connect SSH: dial tcp 1.2.3.4:%s: connect: "
                         "connection refused\n" % s.get("port"))
        sys.exit(1)
    if folder not in ("", "/", "/home", "www", 'odd "name" $HOME `x` back\\slash'):
        sys.stderr.write("ERROR : : error listing: directory not found\n")
        sys.exit(3)
    print("a-file")
else:
    sys.exit(f"stand-in rclone: not expected: {a}")
'''.replace("PYTHON", sys.executable)

SYSTEMCTL = r'''#!/bin/sh
printf '["systemctl"' >> "$STANDIN_LOG"
for a in "$@"; do printf ', "%s"' "$a" >> "$STANDIN_LOG"; done
printf ']\n' >> "$STANDIN_LOG"
if [ "$2" = start ] && [ -n "$STANDIN_START_FAILS" ]; then
  echo "Job for $3 failed." >&2
  exit 1
fi
exit 0
'''
for name, text in (("rclone", RCLONE), ("systemctl", SYSTEMCTL)):
    p = os.path.join(BIN, name)
    with open(p, "w") as f:
        f.write(text)
    os.chmod(p, stat.S_IRWXU)
assert shutil.which("rclone") == os.path.join(BIN, "rclone"), "stand-in rclone not first"
assert shutil.which("systemctl") == os.path.join(BIN, "systemctl"), \
    "stand-in systemctl not first"

loader = importlib.machinery.SourceFileLoader("sona_manager",
                                              os.path.join(TOP, "sona-tools/sona"))
spec = importlib.util.spec_from_loader("sona_manager", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
assert m.CLOUD_DIR.startswith(HOME), "Cloud folder is not the scratch one"
assert m.CLOUD_FOLDERS.startswith(HOME), "start folders are not in the scratch home"

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def calls():
    try:
        with open(LOG) as f:
            return [json.loads(line) for line in f]
    except FileNotFoundError:
        return []


def settings(name):
    return m.cloud_settings().get(name)


def env_file(name):
    try:
        with open(m.cloud_folder_file(name)) as f:
            return f.read()
    except FileNotFoundError:
        return None


def fails(f, *a):
    try:
        f(*a)
    except RuntimeError as e:
        return str(e)
    return None


# 1. Adding an SFTP account that starts at the top of the other computer.
m.cloud_add("box", "sftp", {"host": "box.example", "port": "22", "user": "root",
                            "pass": "secret1"}, log=lambda *_: None, folder="/")
check(settings("box") is not None, "an SFTP account with a start folder is added")
check(env_file("box") == 'SONA_CLOUD_FOLDER="/"\n', "its start folder / is written down")
check(m.cloud_folder("box") == "/", "and read back as /")
check(["systemctl", "--user", "start", "sona-cloud@box.service"] in calls(),
      "its folder in Cloud is started")
m.cloud_add("other", "sftp", {"host": "other.example", "user": "kevin"},
            log=lambda *_: None)
check(env_file("other") is None, "an account with no start folder gets no file")
check(m.cloud_folder("other") == "", "and starts where it starts by itself")
other_before = settings("other")

# 2. A start folder that isn't there: nothing is added.
e = fails(m.cloud_add, "bad", "sftp", {"host": "h", "user": "root"}, print, None, "/nope")
check(e and "no folder /nope" in e, f"a folder that isn't there is refused ({e})")
check(settings("bad") is None and env_file("bad") is None, "and nothing is added")

# 3. Changing the user name, port and password.
open(LOG, "w").close()
r = m.cloud_change("box", {"host": "box.example", "port": "4141", "user": "kevin",
                           "pass": "secret2"}, "/home", log=lambda *_: None)
s = settings("box")
check(s["user"] == "kevin" and s["port"] == "4141", f"user and port changed ({r})")
check(s["pass"] == "obscured-secret2", "the new password is kept scrambled")
check(m.cloud_folder("box") == "/home", "the start folder changed to /home")
c = calls()
check(["systemctl", "--user", "stop", "sona-cloud@box.service"] in c
      and ["systemctl", "--user", "start", "sona-cloud@box.service"] in c,
      "its folder was closed and opened again")
check(not any("secret2" in json.dumps(call) for call in c),
      "the password was never on a command line")

# 4. Settings that don't work: nothing changes.
before = settings("box")
e = fails(m.cloud_change, "box", {"user": "nobody"}, "/home")
check(e and "not accepted" in e and "Nothing was changed" in e,
      f"a user name that is refused is said plainly ({e})")
check(settings("box") == before, "and the account is exactly as it was")
e = fails(m.cloud_change, "box", {"port": "2"}, "/home")
check(e and "couldn't be reached" in e, f"a wrong port is said plainly ({e})")
check(settings("box") == before, "and the account is exactly as it was")
e = fails(m.cloud_change, "box", {}, "/not-there")
check(e and "no folder /not-there" in e, f"a start folder that isn't there ({e})")
check(m.cloud_folder("box") == "/home", "leaves the start folder as it was")

# 5. The folder in Cloud doesn't start: everything goes back.
os.environ["STANDIN_START_FAILS"] = "1"
e = fails(m.cloud_change, "box", {"user": "root"}, "www")
del os.environ["STANDIN_START_FAILS"]
check(e and "Nothing was changed" in e, f"a folder that won't start is said ({e})")
check(settings("box") == before and m.cloud_folder("box") == "/home",
      "and the settings and start folder are put back")

# 6. Nothing to change.
r = m.cloud_change("box", {"user": "kevin", "port": "4141"}, "/home")
check("Nothing to change" in r, f"the same settings change nothing ({r})")

# 7. Forgetting the saved password; clearing the start folder.
r = m.cloud_change("box", {"pass": None, "key_file": "/k/id_ed25519"}, "")
s = settings("box")
check("pass" not in s and s["key_file"] == "/k/id_ed25519",
      "the saved password is forgotten, the key file is set")
check(env_file("box") is None and m.cloud_folder("box") == "",
      "an empty start folder takes the file away")

# 8. A folder with characters systemd treats specially is read back exactly.
odd = 'odd "name" $HOME `x` back\\slash'
m.cloud_change("box", {}, odd)
check(m.cloud_folder("box") == odd, "a folder with quotes, $, ` and \\ reads back exactly")
text = env_file("box")
check(text == 'SONA_CLOUD_FOLDER="odd \\"name\\" \\$HOME \\`x\\` back\\\\slash"\n',
      f"and is escaped for systemd: {text.strip()}")
check(m.cloud_folder_problem("a\nb") is not None, "a folder over two lines is refused")

# 8b. A settings file edited by hand, or encrypted, is reported plainly,
# as a ValueError the callers turn into a message, and is not changed.
for what, text in (("edited by hand", "[box]\ntype = sftp\nthis line has no equals\n[box\n"),
                   ("encrypted", "# Encrypted rclone configuration File\n\n"
                                 "RCLONE_ENCRYPT_V0:\nAbCdEf0123==\n"),
                   ("without the account", "[other]\ntype = sftp\n")):
    bad = os.path.join(scratch, "bad.conf")
    with open(bad, "w") as f:
        f.write(text)
    try:
        m.cloud_set_hidden("box", {"pass": "x"}, path=bad)
        e = None
    except ValueError as err:
        e = str(err)
    except Exception as err:   # noqa: BLE001 - anything else is the bug
        e = f"not caught: {type(err).__name__}"
    with open(bad) as f:
        same = f.read() == text
    check(e is not None and "not caught" not in e and "rclone" in e and same,
          f"a settings file {what} is said plainly and left alone ({e})")

# 9. Other accounts are left alone; removing takes the start folder away.
check(settings("other") == other_before, "the other account was not touched")
m.cloud_remove("box")
check(settings("box") is None and env_file("box") is None,
      "removing an account takes its start folder away too")

# 10. The program behind the folder reads the start folder (home.nix).
with open(os.path.join(TOP, "home.nix")) as f:
    nix = f.read()
check('EnvironmentFile = "-%h/.config/sona/cloud/%i.env";' in nix
      and "rclone mount %i:\\${SONA_CLOUD_FOLDER} %h/Cloud/%i" in nix,
      "sona-cloud@ mounts the account from its start folder")

if failures:
    print(f"\n{len(failures)} failed")
    sys.exit(1)
print("\nall passed")

#!/usr/bin/env python3
"""checks/installer-speech-test.py [SONA-FOLDER]

What is said aloud while the installer works (installer/sona-install-speech.py):
each step and each ten percent once, the end, a failure, and, when the log
stands still for a minute, that the work goes on. With logs as Calamares
writes them, and a clock that the test turns forward. And how it is said: by
the screen reader, or by speech-dispatcher when no reader is there. Both are
stand-ins here. Nothing is spoken."""

import ast
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading

TOP = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("speech", os.path.join(TOP, "installer", "sona-install-speech.py"))
speech = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(speech)
failures = []


def check(what, ok, more=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or not more else f": {more}"))
    if not ok:
        failures.append(what)


# From the log of a real installation.
START = "\n\n\n=== START CALAMARES 3.4.2\n"
DISK = '''\
2026-12-25 - 12:53:17 [6]:     There are 14 jobs, total weight 104 
2026-12-25 - 12:53:17 [6]:     Starting job "Managing auto-mount settings…" ( 1 / 14 ) 
2026-12-25 - 12:53:17 [6]:     Starting job "Clearing all temporary mounts…" ( 2 / 14 ) 
2026-12-25 - 12:53:17 [6]:     Starting job "Clear mounts for partitioning operations on /dev/vda" ( 3 / 14 ) 
2026-12-25 - 12:53:17 [6]:     Starting job "Creating new msdos partition table on /dev/vda…" ( 4 / 14 ) 
2026-12-25 - 12:53:18 [6]:     Starting job "Create new 81919MiB partition on /dev/vda (vda) with file system ext4" ( 5 / 14 ) 
2026-12-25 - 12:53:18 [6]:     Starting job "Format partition /dev/vda1 (file system: ext4, size: 81919 MiB) on /dev/vda." ( 6 / 14 ) 
2026-12-25 - 12:53:19 [6]:     Starting job "Set flags on partition /dev/vda1" ( 7 / 14 ) 
2026-12-25 - 12:53:20 [6]:     Starting job "Set partition information" ( 8 / 14 ) 
2026-12-25 - 12:53:20 [6]:     Starting job "Managing auto-mount settings…" ( 9 / 14 ) 
2026-12-25 - 12:53:20 [6]:     Starting job "mount" ( 10 / 14 ) 
2026-12-25 - 12:53:20 [6]:     Starting job "nixos" ( 11 / 14 ) 
'''
DISK_SAID = ["Preparing the disk.", "Partitioning the disk.", "Formatting the disk.", "Getting the disk ready.",
             "Installing Sona. This takes a while. Progress will be said as it goes."]
END = '''\
2026-12-25 - 12:58:40 [6]: [PYTHON JOB]: "SONA-SAY: Sona is installed." 
2026-12-25 - 12:58:40 [6]:     Starting job "Set password for user patt" ( 12 / 14 ) 
2026-12-25 - 12:58:41 [6]:     Starting job "Set password for user root" ( 13 / 14 ) 
2026-12-25 - 12:58:41 [6]:     Starting job "Unmounting file systems…" ( 14 / 14 ) 
'''
FINISHED = "2026-12-25 - 12:58:42 [6]:     Notification not sent; completion: succeeded \n"
# With everything that was printed once more at the end, as it is.
FAILED = '''\
2026-12-25 - 12:53:44 [6]: [PYTHON JOB]: "SONA-SAY: The installation failed. The installer's window says why." 
2026-12-25 - 12:53:44 [6]:     Skipping non-emergency job "Set password for user patt" 
2026-12-25 - 12:53:44 [6]:     Skipping non-emergency job "Set password for user root" 
2026-12-25 - 12:53:44 [6]:     Starting EMERGENCY JOB "Unmounting file systems…" ( 14 / 14 ) 
2026-12-25 - 12:53:44 [1]:     ERROR: Installation failed: "Sona could not be installed." 
2026-12-25 - 12:53:44 [6]:     .. - message: "Sona could not be installed." 
2026-12-25 - 12:53:44 [6]:     .. - details: 
SONA-SAY: A newer Sona is out, from December 21.
building the flake...
error: no room left on the disk

2026-12-25 - 12:53:44 [6]:     Notification not sent; completion: failed 
'''


def percent(n):
    return f'2026-12-25 - 12:53:24 [6]: [PYTHON JOB]: "SONA-SAY: Installing Sona, {n} percent." \n'


def printed(text):
    """A line that sona-nixos-install or nixos-install printed."""
    return f'2026-12-25 - 12:53:20 [6]: [PYTHON JOB]: "nixos-install: {text}" \n'


class Try:
    """One log and one clock, and all that was said."""

    def __init__(self):
        self.now, self.said, self.runs = 1000.0, [], True
        self.speaker = speech.Speaker("nobody")
        self.speaker.say = self.once
        self.installation = speech.Installation(self.once, lambda: self.now)

    def once(self, text):
        # As Speaker does it: the same twice in a row is said once.
        if not self.said or self.said[-1] != text:
            self.said.append(text)

    def log(self, text):
        self.installation.read(text.splitlines(True))
        return self

    def wait(self, seconds):
        for _ in range(seconds):
            self.now += 1
            self.installation.quiet(lambda: self.runs)
        return self


print("An installation that works:")
t = Try().log(START).wait(600)
check("nothing is said before Install is pressed", t.said == [], t.said)
t.log(DISK).wait(20)
check("each step is said once", t.said == DISK_SAID, t.said)
t.said.clear()
t.log(printed("SONA-SAY: A newer Sona is out, from December 21.") + printed("building the flake...")).wait(20)
check("what sona-nixos-install has to say is said", t.said == ["A newer Sona is out, from December 21."], t.said)
t.said.clear()
t.log(percent(10)).wait(30).log(percent(20)).wait(59)
check("each ten percent is said, and nothing between them while they come",
      t.said == ["Installing Sona, 10 percent.", "Installing Sona, 20 percent."], t.said)
t.log(END).wait(5).log(FINISHED)
check("the end is said", t.said[2:] == ["Sona is installed.", "Finishing up.", speech.FINISHED], t.said)
t.said.clear()
t.wait(1200)
check("and then it is quiet", t.said == [], t.said)

print("A log that stands still:")
t = Try().log(START + DISK)
t.said.clear()
t.wait(59)
check("not a word for the first minute", t.said == [], t.said)
t.wait(1)
check("then it is said that the work goes on", t.said == ["Still working. 1 minute so far."], t.said)
t.log(percent(90)).wait(180)
check("every minute, with how long and how far", t.said[1:] == [
    "Installing Sona, 90 percent.", "Still working. 2 minutes so far, 90 percent done.",
    "Still working. 3 minutes so far, 90 percent done.", "Still working. 4 minutes so far, 90 percent done."], t.said)
t.said.clear()
t.log(printed("this path will be fetched")).wait(60)
check("lines that are not said do not count as words", t.said == ["Still working. 5 minutes so far, 90 percent done."],
      t.said)
t.log(printed("SONA-SAY: The newest Sona could not be installed.")).wait(60)
check("when it begins again, the old percentage is not repeated", t.said[-1] == "Still working. 6 minutes so far.",
      t.said)
t.log(END).wait(60)
check("also while the disk is finished", t.said[-1] == "Still working. 7 minutes so far.", t.said)
t.said.clear()
t.log(FINISHED).wait(600)
check("but not after the end", t.said == [speech.FINISHED], t.said)

print("An installation that fails:")
t = Try().log(START + DISK + percent(40))
t.said.clear()
t.log(FAILED).wait(600)
check("it is said once, and nothing after it, whatever the log repeats", t.said == [speech.FAILED], t.said)
t = Try().log(START + DISK).log(printed("error: Installation failed: of the package x")).log(
    printed('.. Starting job "Unmounting" ( 1 / 1 )'))
check("what nixos-install prints is not taken for the installer's words", t.said == DISK_SAID, t.said)
t.said.clear()
t.runs = False
t.wait(600)
check("an installer that is gone is said once", t.said == [speech.CLOSED], t.said)

print("An encrypted disk:")
LOCKED = "2026-12-25 - 12:53:20 [6]: SONA-LOCKED \n"      # after the step "Set partition information"
t = Try().log(START + DISK + LOCKED + percent(10))
check("nothing about it while it installs", t.said == DISK_SAID + ["Installing Sona, 10 percent."], t.said)
t.said.clear()
t.log(END).log(FINISHED).wait(600)
check("at the end it is said that the computer will wait for the passphrase", t.said == [
    "Sona is installed.", "Finishing up.", f"{speech.READY} {speech.LOCKED} {speech.RESTART}"], t.said)
check("before the key that restarts it", 0 < t.said[-1].index("passphrase") < t.said[-1].index("Alt+D"), t.said)
t.log(START + DISK + END + FINISHED)
check("and not after another installation, without one", t.said[-1] == speech.FINISHED, t.said)
# On Arch it is always there, and does nothing without encryption.
check("the step that sets up its key is not said", speech.phrase(
    '2026-12-25 - 12:53:20 [6]:     Starting job "Configuring LUKS key file." ( 11 / 30 ) \n') is None)
with open(os.path.join(TOP, "installer", "calamares-spoken.patch"), encoding="utf-8") as f:
    check("the installer writes that line", '\n+            cDebug() << "SONA-LOCKED";\n' in f.read())

print("The same log again:")
folder = tempfile.TemporaryDirectory()
path = os.path.join(folder.name, "session.log")
t, follower = Try(), speech.Follower(path)
check("a log that isn't there yet is waited for", follower.lines() == [])
with open(path, "w") as f:
    f.write(START + DISK + percent(40) + FAILED)
t.log("".join(follower.lines()))
check("the first try is said", t.said == DISK_SAID + ["Installing Sona, 40 percent.", speech.FAILED], t.said)
t.said.clear()
# Calamares shortens a long log when it starts: a new file, with the end
# of the old one in it.
with open(path, encoding="utf-8") as f:
    old = f.read()
os.rename(path, path + ".old")
with open(path, "w") as f:
    f.write(old[200:] + START)
t.log("".join(follower.lines())).wait(600)
check("opening the installer again does not say the first try again", t.said == [], t.said)
with open(path, "a") as f:
    f.write(DISK + "    .. Starting jo")
t.log("".join(follower.lines()))
check("the second try is said", t.said == DISK_SAID, t.said)
with open(path, "a") as f:
    f.write('b "Unmounting file systems." ( 9 / 9 )\n')
t.log("".join(follower.lines()))
check("a line written in two pieces is read as one", t.said[-1] == "Finishing up.", t.said)

print("Whether the installer still runs:")
check("a log that nobody has open is not in use", not speech.in_use(path))
other = subprocess.Popen([sys.executable, "-c", "import sys; f = open(sys.argv[1], 'a'); print(flush=True); input()",
                          path], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
other.stdout.readline()
check("one that another program has open is", speech.in_use(path))
other.communicate(b"\n")
check("until that program ends", not speech.in_use(path))

for wrong in ([], ["--test"]):
    try:
        end = subprocess.run([sys.executable, os.path.join(TOP, "installer", "sona-install-speech.py"), *wrong],
                             timeout=20, capture_output=True, text=True, check=False)
    except subprocess.TimeoutExpired:
        end = None
    check(f"started with {wrong or 'nothing'}, it says how to use it, and does not wait for ever",
          end and end.returncode and "Use: " in end.stderr, end)

print("Who says it:")
home = os.path.join(folder.name, "run")
tools = os.path.join(folder.name, "tools")
os.makedirs(home, mode=0o700)
os.makedirs(tools)
spoken = os.path.join(folder.name, "spoken")
with open(os.path.join(tools, "spd-say"), "w") as f:
    f.write(f"#!{sys.executable}\nimport sys\nopen({spoken!r}, 'a').write(repr(sys.argv[1:]))\n")
os.chmod(os.path.join(tools, "spd-say"), 0o755)


def said_by_dispatcher(answer=None):
    """Has one sentence said, with a reader that gives ANSWER, or with none.
    What the reader got, and what the stand-in for spd-say did."""
    if os.path.exists(spoken):
        os.remove(spoken)
    got, reader = [], socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    path = os.path.join(home, "sona-agent-speech.sock")
    if answer is not None:
        reader.bind(path)
        reader.listen()

        def read():
            with reader.accept()[0] as line, line.makefile() as text:
                got.append(json.loads(text.readline()))
                line.sendall(answer)
        thread = threading.Thread(target=read)
        thread.start()
    subprocess.run([sys.executable, os.path.join(TOP, "installer", "sona-install-speech.py"), "--say",
                    "-20 percent, \"done\""], check=True, env={"PATH": tools, "XDG_RUNTIME_DIR": home})
    if answer is not None:
        thread.join()
        os.remove(path)
    reader.close()
    return got, open(spoken).read() if os.path.exists(spoken) else None


SENTENCE = '-20 percent, "done"'
got, other = said_by_dispatcher(b"ok\n")
check("the screen reader says it, as one of Sona's notifications", got == [
    {"kind": "alert", "text": SENTENCE, "source": "Notifications", "pids": []}], got)
check("and speech-dispatcher does not say it as well", other is None, other)
DISPATCHER = repr(["-P", "message", "--", SENTENCE])
got, other = said_by_dispatcher()
check("without a reader, speech-dispatcher says it", other == DISPATCHER, other)
got, other = said_by_dispatcher(b"no: too busy\n")
check("so it does when the reader won't", len(got) == 1 and other == DISPATCHER, (got, other))
ran = []
speech.subprocess = type("Stand", (), {"run": staticmethod(lambda command, **more: ran.append((command, more)))})
speaker = speech.Speaker(speech.pwd.getpwuid(os.getuid()).pw_name)
for text in ("One.", "One.", "Two."):
    speaker.say(text)
check("the service says each sentence once, as the person whose reader it is",
      [command[2:] for command, more in ran] == [["--say", "One."], ["--say", "Two."]]
      and all(more["env"]["XDG_RUNTIME_DIR"] == f"/run/user/{os.getuid()}" for command, more in ran), ran)

print("Why it failed, in the installer's window:")
with open(os.path.join(TOP, "installer", "patch-calamares.py"), encoding="utf-8") as f:
    patch = f.read()
check("the installer says a failure in the same words, so it is said once", speech.FAILED in patch)
# The functions that the patch adds to the installer.
its = {"os": os, "re": re}
for part in ast.parse(patch).body:
    if isinstance(part, ast.Assign) and part.targets[0].id in ("why", "names", "lasting"):
        exec(ast.literal_eval(part.value), its)


def why(output):
    first, last = "Sona could not be installed. ", "To begin again, close this window, and open Install Sona in the menu."
    text = its["sona_why"](output)
    return text[len(first):-len(last)] if text.startswith(first) and text.endswith(last) else text


check("the first fault that Nix names, not what follows from it", why(
    "copying\nwarning: error: slow; retrying\nerror: unable to download x: no such host\n"
    "error: 1 dependency of y failed\n") == "The reason: unable to download x: no such host. ")
check("also when it stands on a later line", why(
    "error:\n       … while calling z\n\n       error: undefined variable 'foo'\n") ==
    "The reason: undefined variable 'foo'. ")
check("what sona-nixos-install says goes before that", why(
    "error: Cannot build '/nix/store/0abc-x.drv'.\n  Reason: builder failed.\n"
    "sona-nixos-install: The reason: A file for x could not be downloaded.\n") ==
    "The reason: A file for x could not be downloaded. ")
check("without one, the last line", why("one\ntwo\n\n") == "The reason: two. ")
check("nothing when there is nothing", why("") == "")
check("nothing that looks like HTML", why("error: no <nixpkgs>") == "The reason: no &lt;nixpkgs>. ")
check("and not a whole book", len(why("error: " + "x" * 5000)) < 330)

print("Any name can be typed, and goes into the new computer's settings:")
for typed, there in (
        ("Anna Smith", "Anna Smith"), ("Zoë Müller-Lüdenscheidt", "Zoë Müller-Lüdenscheidt"),
        ("O'Neil", "O'Neil"), ('Anna "Annie" Smith', 'Anna "Annie" Smith'), ("back\\slash\\", "back\\slash\\"),
        ("${builtins.abort}", "${builtins.abort}"), ("$${x} $", "$${x} $"), ("\\${x}", "\\${x}"), ("''${x}''", "''${x}''"),
        ("Smith: Anna", "Smith Anna"), ("  Anna \t Smith\n", "Anna Smith"), (":", ""), ("", "")):
    written = '"' + its["sona_full_name"](typed) + '"'
    done = subprocess.run(["nix-instantiate", "--store", "dummy://", "--eval", "--json", "-"], input=written,
                          capture_output=True, encoding="utf-8", timeout=60)
    check(f"{typed!r}", done.returncode == 0 and json.loads(done.stdout) == there, (written, done.stdout, done.stderr))

print("The boot loader's disk, by a name that it keeps:")
links = os.path.join(folder.name, "by-id")
os.mkdir(links)
for link, disk in (("wwn-0x5002", "sdb"), ("ata-Some_Disk_1TB_S3R1AL", "sdb"), ("ata-Some_Disk_1TB_S3R1AL-part1", "sdb1"),
                   ("ata-A\\x20Disk", "sdb"), ("ata-Another", "sda"), ("dm-name-x", "gone")):
    os.symlink("../" + disk, os.path.join(links, link))
for disk in "sda", "sdb", "sdb1", "sdc":
    open(os.path.join(folder.name, disk), "w").close()
name = its["sona_lasting_name"]
check("the disk's own, not one of its partitions', and none that Nix would read otherwise",
      name(folder.name + "/sdb", links) == links + "/ata-Some_Disk_1TB_S3R1AL", name(folder.name + "/sdb", links))
check("a disk without such a name keeps the one it has", name(folder.name + "/sdc", links) == folder.name + "/sdc")
check("so it does on a computer without that folder", name("/dev/vda", links + "/none") == "/dev/vda")
folder.cleanup()
if failures:
    sys.exit(f"{len(failures)} failed")
print("The installer says what it does, that it goes on, and how it ends.")

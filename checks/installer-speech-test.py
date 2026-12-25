#!/usr/bin/env python3
"""checks/installer-speech-test.py [SONA-FOLDER]

What is said aloud while the installer works (installer/sona-install-speech.py):
each step and each ten percent once, the end, a failure, and, when the log
stands still for a minute, that the work goes on. With logs as Calamares
writes them, and a clock that the test turns forward. Nothing is spoken."""

import importlib.util
import os
import subprocess
import sys
import tempfile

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


START = "\n\n\n=== START CALAMARES 3.4.2\n"
DISK = '''\
2026-12-25 - 11:05:01 [6]: void Calamares::JobThread::run()
    .. Starting job "Clear mounts for partitioning operations on /dev/vda" ( 1 / 9 )
    .. Starting job "Create new GPT partition table on /dev/vda" ( 2 / 9 )
    .. Starting job "Create new 1024MiB partition on /dev/vda" ( 3 / 9 )
    .. Starting job "Format partition sda1 (fat32, 1024MiB)" ( 4 / 9 )
    .. Starting job "Mounting partitions" ( 5 / 9 )
    .. Starting job "Installing NixOS" ( 6 / 9 )
'''
DISK_SAID = ["Preparing the disk.", "Partitioning the disk.", "Formatting the disk.", "Getting the disk ready.",
             "Installing Sona. This takes a while. Progress will be said as it goes."]
END = '''\
2026-12-25 - 11:30:00 [6]: Python: SONA-SAY: Sona is installed.
    .. Starting job "Set up users" ( 8 / 9 )
    .. Starting job "Unmounting file systems." ( 9 / 9 )
'''
FINISHED = "2026-12-25 - 11:31:00 [6]:     Sending notification of completion: succeeded\n"
FAILED = '''\
2026-12-25 - 11:07:00 [6]: Python: SONA-SAY: The installation failed. The installer's window says why.
    .. Skipping non-emergency job "Set up users"
    .. Starting EMERGENCY JOB "Unmounting file systems." ( 9 / 9 )
2026-12-25 - 11:07:01 [1]: void Calamares::ViewManager::onInstallationFailed(const QString&, const QString&)
    ERROR: Installation failed: "nixos-install failed"
2026-12-25 - 11:07:02 [6]:     Sending notification of completion: failed
'''


def percent(n):
    return f"2026-12-25 - 11:06:00 [6]: Python: SONA-SAY: Installing Sona, {n} percent.\n"


def printed(text):
    """A line that sona-nixos-install or nixos-install printed."""
    return f"2026-12-25 - 11:06:00 [6]: Python: nixos-install: {text}\n"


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
check("it is said once, and nothing goes on after it", t.said == [speech.FAILED], t.said)
t = Try().log(START + DISK).log(printed("error: Installation failed: of the package x")).log(
    printed('.. Starting job "Unmounting" ( 1 / 1 )'))
check("what nixos-install prints is not taken for the installer's words", t.said == DISK_SAID, t.said)
t.said.clear()
t.runs = False
t.wait(600)
check("an installer that is gone is said once", t.said == [speech.CLOSED], t.said)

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

with open(os.path.join(TOP, "installer", "patch-calamares.py"), encoding="utf-8") as f:
    check("the installer says a failure in the same words, so it is said once", speech.FAILED in f.read())
folder.cleanup()
if failures:
    sys.exit(f"{len(failures)} failed")
print("The installer says what it does, that it goes on, and how it ends.")

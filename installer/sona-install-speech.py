# Says what the installer (Calamares) is doing, so it isn't silent after
# Install is pressed. Runs on the live ISO as a system service.
#
# Calamares writes a log as it works: a "Starting job" line for each step
# (partitioning, formatting, installing), and Sona's patch to the installer
# adds "SONA-SAY:" lines with the percentage while Sona is installed. This
# reads that log and says each step once. The end is said too, and so is a
# failed installation. A line "SONA-LOCKED" (calamares-spoken.patch) means
# that the new computer has an encrypted disk.
#
# The screen reader says it, in its own voice: it hands over what it was
# reading and goes on with that afterwards. Speech-dispatcher, which said it
# until December 2026, is a second voice that talks at the same time: the
# most important sentence, that Sona is ready, could not be understood while
# the reader read the last page. It is only used when no reader is there.
#
# On a slow disk or a slow connection the log can stand still for many
# minutes. Silence sounds like a computer that has stopped, so after a
# minute without a word it is said that the work goes on, for how long, and
# how far it was; or that the installer is gone, when it is.
#
#   sona-install-speech USER [LOG...]
#   sona-install-speech --say TEXT      (used by itself, as that user)
#
# checks/installer-speech-test.py tests it.
import json
import os
import pwd
import re
import socket
import subprocess
import sys
import time

LOG = "/root/.cache/calamares/session.log"
# The first line that Calamares writes each time it starts.
START = "=== START CALAMARES"
# This many seconds without a word, and it is said that the work goes on.
QUIET = 60

JOB = re.compile(r'Starting (job|EMERGENCY JOB)\s+"?(.*?)"?\s*\(\s*\d+\s*/\s*\d+\s*\)')
SAY = re.compile(r"SONA-SAY: (.*)$")
PERCENT = re.compile(r"Installing Sona, (\d+) percent")
# Said when the installation fails. Calamares shows why in a window; this
# makes sure the failure is heard, wherever the focus is. Sona's patch to
# the installer writes the same words as a SONA-SAY line when the step that
# installs Sona fails, and the same phrase twice in a row is said once.
FAILED = "The installation failed. The installer's window says why."
READY = "All done. Sona is ready."
RESTART = "Press Alt+D to restart the computer, and take out the USB stick while it starts again."
FINISHED = f"{READY} {RESTART}"
# When the disk is encrypted. A computer that waits for the passphrase is
# silent, and sounds like one that does not start. So this is said before
# the key that restarts it.
LOCKED = ("Your disk is encrypted. At each start the computer waits for the passphrase before it can speak: "
          "wait a minute, type the passphrase, and press Enter.")
CLOSED = ("The installer closed before it was finished, so Sona is not installed. "
          "To begin again, open Install Sona in the menu.")

# Calamares' own step names are long and full of disk names, so each is
# said as one of a few plain phrases. Steps not listed here are not said.
STEPS = [
    ("auto-mount", None),
    ("temporary mounts", "Preparing the disk."),
    ("unmount", "Finishing up."),
    ("clear mounts", "Preparing the disk."),
    ("partition table", "Partitioning the disk."),
    ("create new", "Partitioning the disk."),
    ("delete partition", "Partitioning the disk."),
    ("resize", "Partitioning the disk."),
    ("format", "Formatting the disk."),
    ("mount", "Getting the disk ready."),
    ("nixos", "Installing Sona. This takes a while. Progress will be said as it goes."),
]


def phrase(line):
    """What to say for one log line, or None."""
    m = SAY.search(line)
    if m:
        return m.group(1).strip().strip('"')
    if "nixos-install:" in line:
        # Something nixos-install printed, which the installer repeats in
        # its log. The rest here looks for Calamares' own lines.
        return None
    # Calamares' own report that the installation failed.
    if "Installation failed:" in line:
        return FAILED
    # Its last page, "All done", has opened: "Sending notification of
    # completion: succeeded", or "Notification not sent; completion: ...".
    if "completion: succeeded" in line:
        return FINISHED
    m = JOB.search(line)
    if m:
        if m.group(1) != "job":
            # Calamares only starts an "EMERGENCY JOB" after a step has
            # failed: the tidying up it still does then, unmounting as a
            # rule, which must not be heard as "Finishing up."
            return FAILED
        name = m.group(2).lower()
        for key, said in STEPS:
            if key in name:
                return said
    return None


def tell(text):
    """Has TEXT said in the session of the user that this runs as."""
    # As one of Sona's notifications (sona-notify): Linda says it at once and
    # then goes on where she was, Orca after what it is saying.
    request = json.dumps({"kind": "alert", "text": text, "source": "Notifications", "pids": []})
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as reader:
            reader.settimeout(2)
            reader.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], "sona-agent-speech.sock"))
            reader.sendall(request.encode() + b"\n")
            if reader.recv(16) == b"ok\n":
                return
    except (OSError, KeyError):
        pass
    subprocess.run(["spd-say", "-P", "message", "--", text], check=False)


class Speaker:
    def __init__(self, user):
        self.user = user
        self.last = None

    def say(self, text):
        # The same phrase twice in a row (several partitioning steps) is said
        # once.
        if text == self.last:
            return
        self.last = text
        try:
            # The reader listens only to its own user, and this runs as root.
            who = pwd.getpwnam(self.user)
            other = {"user": who.pw_uid, "group": who.pw_gid, "extra_groups": []} if os.getuid() == 0 else {}
            subprocess.run([sys.executable, os.path.abspath(__file__), "--say", text], timeout=15, check=False,
                           env={**os.environ, "HOME": who.pw_dir, "XDG_RUNTIME_DIR": f"/run/user/{who.pw_uid}"},
                           **other)
        except Exception as e:  # never stop over one failed sentence
            print(f"could not say {text!r}: {e}", file=sys.stderr)


class Follower:
    """New lines of one log, from its start, waiting for it to exist and
    starting over if Calamares replaces it."""

    def __init__(self, path):
        self.path, self.f, self.inode = path, None, None

    def lines(self):
        try:
            st = os.stat(self.path)
        except FileNotFoundError:
            return []
        if self.f is None or st.st_ino != self.inode or st.st_size < self.f.tell():
            if self.f:
                self.f.close()
            self.f = open(self.path, errors="replace")
            self.inode = st.st_ino
        out = []
        while True:
            line = self.f.readline()
            if not line.endswith("\n"):
                # A line still being written: read it again next time.
                self.f.seek(self.f.tell() - len(line.encode(errors="replace")))
                return out
            out.append(line)


def in_use(path):
    """Whether another program has this file open. Calamares keeps its log
    open for as long as it runs."""
    path = os.path.realpath(path)
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            files = os.listdir(f"/proc/{pid}/fd")
        except OSError:     # it ended just now
            continue
        for n in files:
            try:
                if os.readlink(f"/proc/{pid}/fd/{n}") == path:
                    return True
            except OSError:     # it closed this one just now
                continue
    return False


class Installation:
    """What one log tells: each step as it comes, and, when nothing came for
    a while, that the work goes on."""

    def __init__(self, say, clock=time.monotonic):
        self.say, self.clock = say, clock
        self.began = None       # when the first step started; None: nothing runs
        self.over = False       # it ended, well or not
        self.locked = False     # the new computer will ask for a passphrase
        self.percent = None     # how far it was when it last said so
        self.spoke = 0

    def read(self, lines):
        # When Calamares starts it keeps the end of its old log. What an
        # earlier try wrote was said then, and is not said again.
        starts = [n for n, line in enumerate(lines) if line.startswith(START)]
        if starts:
            lines, self.began, self.over, self.locked = lines[starts[-1]:], None, False, False
        for line in lines:
            self.locked = self.locked or "SONA-LOCKED" in line
            # After a failure Calamares writes down once more all that was
            # printed, with the sentences that were said long before.
            text = None if self.over else phrase(line)
            if not text:
                continue
            found = PERCENT.search(text)
            self.percent = found.group(1) if found else None
            self.spoke = self.clock()
            if text in (FAILED, FINISHED):
                self.began, self.over = None, True
            elif self.began is None:
                self.began = self.spoke
            self.say(f"{READY} {LOCKED} {RESTART}" if text == FINISHED and self.locked else text)

    def quiet(self, runs):
        """Says something when it was quiet for too long. RUNS tells
        whether the installer still runs."""
        now = self.clock()
        if self.began is None or now - self.spoke < QUIET:
            return
        self.spoke = now
        if not runs():
            self.began = None
            self.say(CLOSED)
            return
        minutes = int(now - self.began) // 60
        self.say(f"Still working. {minutes} {'minute' if minutes == 1 else 'minutes'} so far"
                 + (f", {self.percent} percent done." if self.percent else "."))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--say":
        tell(sys.argv[2])
        return
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit("Use: sona-install-speech USER [LOG...], or sona-install-speech --say TEXT")
    user = sys.argv[1]
    # The installer's log: the live user's when it opens by itself, root's
    # when it is started from the menu (pkexec).
    paths = sys.argv[2:] or [os.path.expanduser(f"~{user}") + "/.cache/calamares/session.log", LOG]
    speaker = Speaker(user)
    logs = [(Follower(path), Installation(speaker.say)) for path in paths]
    while True:
        for follower, installation in logs:
            installation.read(follower.lines())
            installation.quiet(lambda path=follower.path: in_use(path))
        time.sleep(0.5)


if __name__ == "__main__":
    main()

# Rules for AI assistants on a Sona computer

Sona puts this file on every Sona computer, so that Claude Code, Codex,
Gemini, Antigravity and any other AI helper follow the same rules. It is
kept up to date by Sona's updates. Your own notes stay yours: add them to
your own rules file, outside the part Sona marks as its own.

The person at this computer may be blind and may hear everything through
a screen reader (Linda, or Orca). If you break the screen reader or the
sound, they cannot read your apology, cannot see what went wrong, and
cannot fix it. Their accessibility comes before your task, every time.
Every rule below comes from something that really went wrong.

## Never do these

- Never stop programs by name or pattern (pkill, killall, pkill -f,
  "kill all python"). The screen reader and the desktop run programs with
  ordinary names (python3, marco, metacity, Xvfb, speech-dispatcher,
  gnome-keyring-daemon). Stop only the process numbers you started.
- Never start Linda yourself on the person's desktop, not even
  "linda --version" or "linda --help". A second Linda makes the running
  one quit, and the person is left in silence. To ask whether Linda is
  running use "linda -k" or "sona-reader", which are safe.
- Never start your own accessibility bus, D-Bus session, screen reader
  or window manager with the person's real XDG_RUNTIME_DIR, HOME or
  DISPLAY. A test that ran at-spi-bus-launcher with the real
  XDG_RUNTIME_DIR deleted the real accessibility bus when it stopped, and
  the screen reader could read nothing after that. Give every test its
  own folders (XDG_RUNTIME_DIR, HOME, XDG_CONFIG_HOME), its own D-Bus
  session and its own hidden display (Xvfb), and check that it really
  uses them before you start anything.
- Never test windows on the person's real display (:0) with xdotool or
  similar. It types into whatever they are doing. Use a hidden Xvfb
  display. If there is no other way, say so aloud first
  (spd-say -w "I am about to use the keyboard, please don't type"), and
  say again when you are finished.
- Never change the sound output, the volume, keyboard settings, key
  grabs or accessibility settings of the running session without saying
  so. Sound sent to the wrong output means the screen reader goes silent.
- Never run "nixos-rebuild switch", "sona update" or change /etc/nixos
  without the person's clear yes. "nix build" and "nix eval" are fine.
- Never restart or log out the desktop session, and never reboot,
  without asking. Your own terminal may be in that session too.
- Never make made-up hardware on the person's computer: no uinput
  touchscreens or keyboards, no mac80211_hwsim Wi-Fi radios. The real
  desktop takes them as its own. Do that only inside a virtual machine.
- Never let a test that may speak run with a private XDG_RUNTIME_DIR on
  the person's desktop unless spd-say is a stand-in. It starts a second
  speech-dispatcher of its own, which talks over the screen reader.
- Do not leave backup copies (.bak, .orig, .old) lying around.

## If the screen reader goes silent because of you

1. Say so at once, aloud: spd-say "The screen reader stopped. I am
   fixing it." (speech-dispatcher works without the screen reader).
2. If spd-say is silent too, the sound is likely going to the wrong
   output (an HDMI monitor, a headset that was off at startup). Check
   "pactl get-default-sink" and "pactl list short sinks", set the output
   the person really listens on with "pactl set-default-sink NAME", and
   move running sounds there with "pactl move-sink-input".
3. If Linda's log (~/.local/state/linda/nvda.log) says "cannot connect
   to the accessibility bus": systemctl --user restart
   at-spi-dbus-bus.service
4. Start the screen reader again, detached from your own terminal:
   setsid -f sona-reader restart
5. Check with "sona-reader" and say the result aloud. Programs opened
   while the accessibility bus was missing must be closed and opened
   again; tell the person which.

## Talking with the person

- They likely use a screen reader. Write short, plain sentences. No
  tables, no emoji, no box drawing, no decorative symbols. Simple lists.
- When you need an answer, put "I have a question." on its own line,
  then one short plain question, and wait.
- A question from them ("can we...", "what does... do") is not an order
  to build something. Explain, then offer.
- Give short updates often during long jobs.

## Testing tricks that matter here

- Hidden virtual machines (QEMU, the NixOS test driver): unset DISPLAY
  and WAYLAND_DISPLAY first, or a window opens on the person's screen.
- When speech is the point of a change, record it and turn it into text
  (QEMU wavcapture, then whisper). An exit code of 0 does not mean
  anything was said.
- A Unix socket's whole path may be 108 characters at most. Use a short
  folder such as /tmp/NAME for sockets.
- On NixOS, "bash -c" with a bare environment reads /etc/bashrc and sets
  PATH anew, so stand-in programs on PATH can be bypassed. Run test
  scripts as files and prove first that only the stand-in is found.

## When you work on Sona or one of its programs

- Before you change Sona, or any program from github.com/sona-linux or
  github.com/sona-groop, read AGENTS.md and LESSONS.md in Sona's
  repository (github.com/sona-linux/Sona). They say how to take on a
  job, how to test on both NixOS and Arch, and when a change counts as
  done. Follow them in that program's own repository too.
- If there is no copy of Sona's repository on this computer, read the
  two files on GitHub, or ask the person.

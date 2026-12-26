# Lessons learned while building Sona

This file is for every AI helper (and every person) working on Sona. It
holds what was learned the hard way: what went wrong, why, and what to
do instead. Read AGENTS.md and ai-rules/on-a-sona-computer.md first; this
file does not repeat them.

When you learn something new the hard way, add it here, in the section it
belongs to, by pull request. Keep to the style: short sentences, no
tables, no emoji. Say what goes wrong, why, and what to do instead. Leave
out anything personal: no server names, addresses, ports, keys, account
names or home folders. Write "the download server" or "a private folder
such as /tmp/NAME" instead.

Throughout, /tmp/NAME means a short private folder of your own, and :NN
means a free hidden display number such as :91 or :93, never :0.


## 1. Before you start

- Look at the real state first. Run "git fetch" and look at origin/main
  before you judge anything. A helper once reported "Sona's build is
  broken" from a checkout that was days old. Main moves many times a day.
- Several helpers often work at once, each in its own worktree. Before
  you change a file, check whether an open pull request or a known branch
  changes it too (gh pr list; git log origin/main..BRANCH). Two branches
  that both touch sona-tools/sona, sona-tools.nix, sona.nix, home.nix,
  sona-desktop.nix, README.txt or WHATS-NEW.txt will clash. The second
  one merged needs main merged into it first, keeping both sides.
- A clash in a file you did not write: keep both sides, then run the
  checks again on the joined version, not only on each branch.
- Many notes about Sona in old handoff files are history. Linda's Wine
  Access add-on, "Get help from the developer" and the testing branch
  were taken out. MATE was taken out on December 5, 2026, was Sona's
  desktop again from December 18 to 19, and since December 19 is
  installed next to the Sona desktop as a second choice; Orca came back
  as a choice. HOW-SONA-WORKS.txt describes what is there today.
- With MATE installed next to the Sona desktop, everything MATE puts in
  /etc/xdg/autostart (its settings daemon, power manager, screen lock,
  password window) says "only in MATE". sona-session used to count MATE
  as its own name and would have started all of them; it now answers to
  "Sona" only. A Sona part meant for MATE only says OnlyShowIn=MATE, and
  one for the Sona desktop only says OnlyShowIn=Sona (the menu, the Super
  key). Check both sessions when you add a startup entry.


## 2. Speech and the screen reader

- An exit code of 0 does not mean anything was spoken. The network
  installer "passed" two test runs while, in truth, two voices talked over
  each other and ten minutes of hash codes were read aloud. Nobody had
  listened. For any change whose point is speech, record it and turn the
  recording into text (section 5). Then read the text as a blind person
  would hear it.
- The same percentage is not the same speed in two programs. The speed
  chooser says its samples through Speech Dispatcher, and then gave Linda
  the same number. "50 percent" was heard at 177 words a minute, and
  Linda's 50 percent, with her rate boost, was 1443. So from December 12
  to 25, 2026 whoever picked a speed on the install disc got a reader that
  nobody can follow. The tests passed, as they compared the numbers.
  Compare what is heard: how many seconds each program takes for the same
  sentence. OpenEVV's libeci.so with a callback that only counts the
  samples tells it without any sound.
- One voice at a time. On the text consoles Fenrir reads the screen. A
  console program must only print plain sentences and let Fenrir read
  them. If it also calls spd-say, the two voices talk at once (Fenrir
  runs as root with its own speech-dispatcher, spd-say goes through the
  user's). Send tool output (parted, mkfs, nix) to a log file, never to
  the screen, or Fenrir reads every line and falls minutes behind. One
  progress line a minute is enough.
- The same on the desktop. The installer said its steps with spd-say, and
  at the end two voices talked over each other: its "All done", and the
  screen reader reading the last page. Nobody could understand either. A
  program in the background hands its words to the running reader, which
  says them in its own voice and then goes on where it was: one line of
  JSON to $XDG_RUNTIME_DIR/sona-agent-speech.sock, answered with "ok".
  Only when nobody answers there is it spd-say's turn ("tell" in
  installer/sona-install-speech.py is all it takes).
- Graphical Sona programs speak through the accessibility layer (an
  announcement that Linda reads), not through spd-say. So a test that
  listens for spd-say hears nothing from them. Read what they said from
  their own log page, or listen on the accessibility bus (section 4).
- A window that a background program opens (an update notice, the Wi-Fi
  watcher, an alarm, a help request) does not get the keyboard from the
  window manager unless it carries the X server's current time. Without
  it the window opens behind the others, and the screen reader never
  reads it. Do what sona-tools/sona-wifi does:
  window.present_with_time(GdkX11.x11_get_server_time(window.get_window()))
- Anything that runs at every start must be listened to at every start.
  udiskie was tried for USB drives and taken out again: it spoke a floppy
  drive error at every login. The Desktop (sona-desktop) now handles USB
  drives itself.
- Before you tell anyone a Linda key, look it up in Linda's own source
  (globalCommands.py and the add-ons' gestures). Do not guess from NVDA.
  Example: switching control in a Linda Remote session is Linda+Alt+Tab,
  not F11 (F11 was the old NVDA Remote add-on). Linda+Alt+R disconnects.
- Linda's first-letter search in a GTK 3 list takes every key that types
  a character, not only letters: Plus, Minus and Equals too (typedCharacter
  in Linda's NVDAObjects/AtSpi/typeAhead.py: any printable character but
  Space). So Plus and Minus on a line of such a list never reach the
  window while Linda runs, and a test without Linda passes all the same.
  The System Tray changes the volume with Left and Right Arrow, which
  Linda leaves to the window; AGENTS.md, Keys, says what to do when a list
  needs letters of its own.
- A menu that a GTK 3 program makes itself (Gtk.Menu) can open in silence.
  Sona Telegram's main menu did, with Orca on Fedora (December 25, 2026):
  nothing was said for its first entry nor for the second, and from the
  third on all was read. GTK makes what a screen reader sees of an entry
  only when something asks for it, and an entry that was chosen before
  that is never told. So ask for all of it when the menu is built, before
  it opens: item.get_accessible() for every entry, and
  menu.get_accessible(). The list of a Gtk.ComboBoxText is such a menu
  too: combo.get_popup_accessible().get_widget(). A test that listens to
  an entry's "select" signal passes all the same; let it listen to
  "selection-changed" of menu.get_accessible(), which is what a screen
  reader gets (menus.py in Sona Telegram's repository does both).
- Linda accepts only one Linda Remote session at a time. A helper session
  started while the person is already in one fails silently. Check for an
  existing connection first and say so in words.
- "linda --setup-wine" is safe beside a running Linda (it hands off before
  Linda's single-instance lock). Plain "linda" with any other argument is
  not (see ai-rules/on-a-sona-computer.md).
- Speech Dispatcher is set up in sona.nix (services.speechd.config) with
  explicit AddModule lines: OpenEVV (the default, the same voice as
  Linda), RHVoice and eSpeak NG. That also turns off its search for other
  voices, so a new engine needs its own AddModule line. Pico is left out
  on purpose: it is hard to understand, and its module crashed and held
  spd-say for ten seconds at a time. To restart it:
  systemctl --user restart speech-dispatcher.service
- A running Speech Dispatcher reads its settings, and starts its engines,
  only when it starts. DECtalk PC, added in Sona Manager on December 22,
  2026, was in /etc and on the Speech page, but not in Orca, Linda's
  Speech Dispatcher choice or "spd-say -O" until the next login. Speech
  Dispatcher 0.12 reads its settings again on SIGHUP ("systemctl --user
  reload speech-dispatcher.service", the unit's ExecReload): it ends its
  engines, reads the file, starts the engines it names, and every
  program stays connected. Only what is being said at that moment is
  cut off. "sona speech-refresh" does that when the engines it has are
  not the ones named (speechd_reload_changed). New engines need no
  restart, and a restart drops every connection.
- Speech Dispatcher's speed was measured on December 22, 2026, in a
  private sound system with a null output (section 3), ten times each,
  from the SPEAK command to the first sound. OpenEVV, as Sona sets it up:
  a short word 12 ms, a long paragraph 15 ms, a cold start of the whole
  server 184 ms (213 ms with the ten retro voices), CANCEL then new
  speech (what arrowing feels like) 73 ms, CANCEL to silence 39 ms.
  eSpeak NG: 8, 22, and 51 ms to new speech after CANCEL. What did not
  help, and why:
  1. Timeout: the person's Speech Dispatcher is started by systemd's
     socket with "-s -t 0", so it never quits after 5 seconds. Cold start
     happens once a login, and after a voice change in Sona Manager.
  2. AudioOutputMethod "pipewire": stop 39 to 16 ms and new speech after
     CANCEL 73 to 58 ms, a short word 13 to 18 ms. But its PipeWire
     output never checks that it reached PipeWire. With no PipeWire of
     its own (Fenrir runs as root, the login voice has its own runtime
     folder) it says it is fine and is silent; "pipewire,libao" does not
     fall back for the same reason. After PipeWire restarts it stays
     silent until Speech Dispatcher restarts (libao comes back by itself).
     RHVoice has no PipeWire output and needs libao anyway. Never use it.
     The "pulse" output is not built into the NixOS package.
  3. Smaller libao buffers (buffer_time 10 or 5 ms in libao.conf, 20 is
     the default): no steady gain (110 and 68 ms after CANCEL).
  4. LogLevel 1 instead of 3, and no symbol dictionaries: no difference
     (within 3 ms). The symbol lookup costs nothing you can measure.
  5. Smaller OpenEVV audio pieces (512 instead of 2048 samples): no
     difference. OpenEVV already streams: it hands over each piece as it
     is made, it does not make the whole message first.
  6. The retro voices' engines add about 30 ms to a cold start only, and
     are only there when the retro voices are installed.
  Still open: after a CANCEL in the middle of OpenEVV speech, OpenEVV's
  next messages start about 30 ms later than usual (40 to 45 ms instead
  of 10 to 12, eSpeak NG 20 instead of 8) for as long as was measured.
  That is in OpenEVV or sd_openevv (Linda's OpenEVV), not in Sona's
  settings.

- A voice that needs a Python of its own (Pocket TTS needs another Python
  version and PyTorch) cannot be loaded into Linda. Run it as a helper
  process with that program's Python, and talk through pipes: lines of
  JSON in, sound frames out (pockettts-linda.nix). Find the Python by
  reading the installed program; on NixOS it is the .NAME-wrapped script
  next to it, with its site folders. Let the helper end when its stdin
  closes, so it is never left behind when Linda stops or crashes.
- Measure a neural voice on a modest processor before trusting it. Pocket
  TTS on a four-core Core i5 of 2014 made speech slower than real time,
  so it would stutter. With int8 quantization (quantize=True) it made one
  second of speech in 0.42 seconds, and spoke within a tenth of a second.
- Neural voices make up sounds for text with nothing to say in it.
  Pocket TTS turned "?!" and "..." into noises. Send no text without a
  letter or digit. A letter alone is read as a word ("a" as "uh"); send
  it as a capital with a full stop, so it is read by its name.
- whisper.cpp cannot follow speech four times as fast. Prove a rate
  setting by the length of the sound, and the words at normal speed.
- A check has no internet, so it cannot download a voice model. A
  stand-in program shaped like the real one (the same wrapper lines, a
  stand-in module that makes a tone as long as the text) still tests
  the driver, the helper, the pipes, cancelling and the index marks
  (checks/pockettts-addon-test.py).
- Hugging Face's sign-up page is behind Amazon's bot check (AWS WAF). Its
  audio puzzle said only "Error" to a screen reader user, again and
  again, in Chrome. What helps: focus mode before typing, every word
  heard in order in small letters, Tab to the confirm button and Space
  instead of Enter, and an answer within a minute. Otherwise, a sighted
  helper (Be My Eyes, Aira), or Hugging Face's support. A Hugging Face
  token can be saved from the clipboard into ~/.cache/huggingface/token
  without being shown (xclip -o -selection clipboard), so it never has
  to be typed or pasted into a chat.
- PyTorch's int8 quantization (FBGEMM) needs AVX2. On an older processor
  the helper does not raise an error: it dies with "Illegal instruction"
  as soon as it speaks. Choose by torch.backends.cpu.get_cpu_capability()
  ("AVX2" or "AVX512"), speak one unheard sentence at the start to prove
  it, and have the driver start the helper once more without quantization
  if it dies while starting. An older processor can be tried without
  another computer: qemu-x86_64 -cpu Nehalem PROGRAM (QEMU's user mode,
  nixpkgs#qemu-user) runs one program on an emulated processor of 2008.
- pocket-tts 4.0.1 from pip asks for "tokenizers 0.21 or newer", and
  tokenizers 1.0 broke it ("no attribute 'get_vocab_size'"). nixpkgs has
  0.23. On Arch: pipx runpip pocket-tts install "tokenizers<1" ("pipx
  inject" does not change a library that is already there).
- Something that should also work on Arch can be tried in Arch without a
  virtual machine: Arch's bootstrap image (archlinux-bootstrap-x86_64,
  from an Arch mirror, checked against its sha256sums.txt), unpacked into
  /tmp/NAME and entered with bubblewrap as root of a private user
  namespace (--uid 0 --unshare-all --share-net, with no display, sound or
  session bus). pacman needs --disable-sandbox there. It has Arch's own
  Python and C library and no /nix, so it shows what a NixOS check
  cannot: a library or a path that only exists on NixOS.
- A library that was built on a Sona computer has the name of a folder of
  the Nix store in it. In somebody's repository it keeps Sona from fetching
  the repository at all: "fixed-output derivations must not reference
  store paths". That was so with DECtalk PC, and two days later with Pocket
  TTS. Take the file out while fetching (postFetch in pockettts-linda.nix).
- Before you merge a recipe with a new source, make its mirror, and let Nix
  fetch the source from there: nix build --rebuild with the recipe's "src".
  What is in your own Nix store already is not fetched again, so nothing
  tells you that it can't be. Pocket TTS went in without its mirror. No
  other pull request could pass the checks then, and an update failed on
  every computer that had pocket-tts.

## 3. Sound

- "No speech at all" very often means the sound went to the wrong output,
  not that the screen reader broke. It happened when a computer started
  while its USB headset was switched off: the sound card chooser
  (sona-sound pick --once) got no answer and left the HDMI monitor as the
  default, so the headset stayed silent when it came back. Check
  "pactl get-default-sink" first. sona-sound now moves the sound back to
  the chosen card when it reappears.
- Test anything with sound in a private sound system of its own, never in
  the person's. The method that works:
  1. Make /tmp/NAME/run (mode 700), /tmp/NAME/home, /tmp/NAME/state and
     /tmp/NAME/config.
  2. Start a private message bus with those folders:
     env -u DISPLAY -u WAYLAND_DISPLAY XDG_RUNTIME_DIR=/tmp/NAME/run
     HOME=/tmp/NAME/home GIO_USE_VFS=local dbus-run-session -- ./rig.sh
  3. In rig.sh: set PIPEWIRE_RUNTIME_DIR=/tmp/NAME/run and
     PULSE_SERVER=unix:/tmp/NAME/run/pulse/native, then start pipewire,
     "wireplumber -p policy" and pipewire-pulse, each in the background,
     and remember their process numbers.
  4. Before anything else, prove it: "pactl info" must name your private
     server string, and "command -v spd-say" must find your stand-in. If
     not, stop at once.
  5. Make outputs that go nowhere: pactl load-module module-null-sink
     sink_name=headset sink_properties=device.description=headset.
     Unloading the module is a headset being switched off.
  6. Record what was played with parecord from an output's monitor, and
     measure it (sox FILE -n stat gives the RMS amplitude; 0 is silence),
     or test tones with a Goertzel filter.
  7. Stop only the process numbers you started.
  This is how a MIDI rescan that stopped Sona Studio songs after about
  three seconds was found, and how Virtual Cables' on-air modes were
  checked tone by tone.
- Several programs that each need their own microphone and speakers (a
  group of SonoBus instances): give each a whole private PipeWire, with its
  own XDG_RUNTIME_DIR, rather than sorting them out inside one. Each then
  uses its default devices, as on a real computer, and what one sends is
  measured at another's null sink. SonoBus's tests (tests/sbtest.py in
  sona-linux/sonobus) do this for three instances on a connection server
  of their own, inside bubblewrap with --unshare-net, so no real server or
  group can be reached.
- A voice chat test needs a microphone, and OpenAL Soft's "wave" backend
  (the usual way to keep a test silent) has none: talking then fails with
  "no microphone was found", and every check that only looked at chat
  passed. Give the test a PulseAudio server of its own instead, started
  with -n and only these modules: its own socket in the test folder,
  module-pipe-source fed with a tone from a pipe (the microphone), and
  module-null-sink (the speakers). Let the pipe source make its pipe: a
  pipe made before makes the module fail ("File exists"). Prove with
  "pactl info" that it is the one answering. checks/chat-window-test.py
  does this, also inside the Nix build sandbox.
- A sound filter of Sona's own (microphone effects, sona-mic-effects)
  runs as a second, small PipeWire: "pipewire -c FILE" with only the
  filter modules in FILE. A file in ~/.config/pipewire/pipewire.conf.d
  would only work after restarting the person's PipeWire, and that
  silences the screen reader for a moment and can leave it silent.
  checks/mic-effects-test.py shows how to test such a filter:
  - "wireplumber -p policy": the policy without the sound card monitors,
    so the private session never opens a real sound card. Where the
    computer has sound cards, the test also hides /dev/snd with bwrap.
    PIPEWIRE_CONFIG_DIR and WIREPLUMBER_CONFIG_DIR point at the programs'
    own settings, so /etc/pipewire of the computer is not used either.
  - A made-up microphone that hears what is played into it: a null sink
    NAME_in, and module-remap-source master=NAME_in.monitor
    source_name=NAME. Playing into an Audio/Source/Virtual null sink
    (pw-play --target) links nothing and records silence.
  - Unloading those two modules is a microphone being unplugged.
  - node.dont-fallback = true on a filter's capture stream makes
    WirePlumber end the stream when its microphone goes away, and
    filter-chain then takes itself away completely. Leave it out:
    WirePlumber never links a filter to itself or to anything that
    leads back to it (node.link-group, checked along the chain), so no
    loop can happen.
  - In a build box there is no /etc/dbus-1: give dbus-run-session
    --config-file with the session.conf of its own package.
- To test the real sound cards being absent, the hardware can be hidden
  from a test with an empty /dev/snd in a bubblewrap box.
- mpv and VLC can be told to play to nothing: mpv --ao=null (or ao=null
  in a scratch ~/.config/mpv/mpv.conf), VLC --aout=dummy. Sona Media
  Center passes SONA_MEDIA_MPV_ARGS and SONA_MEDIA_VLC_ARGS on to them.
- A virtual microphone that is made again on every change sends the
  programs recording from it to the real microphone: people in a voice
  chat heard the person's plain voice after each change of effects.
  sona-mic-effects keeps "Sona microphone (with effects)" in a part that
  stays (a loopback whose input waits for the effects, with
  node.dont-fallback and node.linger) and makes only the effects again.
  Without node.linger, WirePlumber destroys a stream whose target is not
  there, instead of letting it wait.
- A background program told to stop while it is still starting must look
  at the stop in every wait. sona-mic-effects once noticed a stop only at
  the next sound event, and meanwhile a new one started next to it: two
  effects microphones, and programs and the default taking either. Hand
  it changes (a signal), one at a time, and never restart it for them:
  systemd refuses a sixth start within ten seconds.
- Two writers of one temporary file lose: one replace fails, and that
  change is lost. Give each writer its own (tempfile.mkstemp), as
  sona-mic-effects' save_state does.
- One sound card, one sound server at a time. Before anyone logs in,
  the person's own sound server runs ("linger"), and the login screen's
  voice (sona-login voice) and Fenrir speak through it. Fenrir and
  RHVoice's Speech Dispatcher module keep a stream playing all the time
  (silence, but playing), so whichever sound server they use keeps the
  card. Any other account's sound server then finds no card and plays
  into "Dummy Output": the login screen's own Speech Dispatcher, in the
  lightdm account, was unheard every time it spoke by itself (issue 496,
  December 24, 2026). And a sound server that stays after its person
  logged out keeps the card from everyone after them. Look with "wpctl
  status" as each account (XDG_RUNTIME_DIR=/run/user/UID): the account
  that has "Built-in Audio" under Devices has the card.
- A background program that starts a child must end it when it ends,
  however it ends (PR_SET_PDEATHSIG, as sona-sound's die_with_parent).
  sona-sound watch was ended at each log out, but its "pactl subscribe"
  stayed: it kept the session "closing" (loginctl session-status shows
  what is left in the session's scope), so the person's user manager and
  sound server never stopped, and the login screen after them was silent.
- Calls between two computers (WebRTC) need no ready-built library:
  GStreamer's webrtcbin does them (gst-plugins-bad and libnice; Sona
  Telegram's callengine.py). What it does not do for you:
  - It does not listen to a stranger in between, who has another
    certificate than the one that was told, but it sends your voice there
    all the same. Compare the certificate yourself (the remote-certificate
    of its DTLS transport), and keep the microphone off until it fits.
  - A side that sends no sound, like a call on hold, still says that it is
    there, but only every 2.5 to 7.5 seconds. Who calls it lost after four
    seconds says "the connection is gone" for nothing.
  - libnice ties its sockets to a network card. A helper program on the
    same computer must listen on that card's address: 127.0.0.1 can't be
    reached from there.
- Sound that comes too late is thrown away, and nobody is told. PipeWire
  does that with what programs send it in PulseAudio's way (GStreamer's
  pulsesink does). Sona Telegram's calls passed every test with a stand-in
  for the speaker, and were fine on a quiet computer. On a busy one they
  had gaps, and with a long way to the ear nothing at all was heard, with
  no error anywhere. Many Bluetooth headphones need a quarter of a second.
  - Try all sound that is live (calls, streams) with such a way, in a
    hidden machine and never on the person's computer: "pactl
    set-port-latency-offset CARD PORT 250000" (microseconds; "pactl list
    cards" has the names). Record the output's monitor, count the gaps,
    and do it again while other programs keep the computer busy.
  - pulsesink by itself wants each sound to be heard at a certain time,
    with the whole way counted in. For live sound give the pipeline the
    system's clock, set slave-method to none, and keep a little sound
    waiting before it. Speaker in Sona Telegram's callaudio.py does this,
    and its PLAN.md says why.
  - In a voice chat, try what happens when one person goes silent and
    another goes on. A mixer waits for the silent one until the last
    moment, and then everybody else is late.
  - What takes out the echo (webrtcdsp) has to know how late the sound
    comes out of the speaker. Tell it before anybody speaks: each time it
    is told, it begins anew, and the others hear themselves for some
    seconds. Test it with something like a voice; it takes out tones.
- Nobody presses a key during a call, so the desktop switches the screen
  off, locks it and goes to sleep in the middle of it. Ask it not to, for
  as long as the call goes on (Gtk.Application.inhibit; on KDE
  org.freedesktop.ScreenSaver).
- A window that comes to the front by itself, like that of a call, comes
  while the person types somewhere else. Let its plain keys do nothing for
  a second, and as long as they go on typing: a space must not take the
  call.
- "Do not disturb" is each desktop's own: GNOME, MATE and Cinnamon keep it
  in their settings, KDE's part for notices says it (Inhibited). A program
  that speaks or rings by itself has to look (quiet.py in Sona Telegram).


## 4. Testing windows on a private display

The rule is in ai-rules/on-a-sona-computer.md. This is how to do it.

- A rig that has worked many times:
  1. Private folders: HOME, XDG_RUNTIME_DIR (mode 700, short path),
     XDG_CONFIG_HOME, XDG_STATE_HOME, XDG_DATA_HOME, XDG_CONFIG_DIRS.
  2. A folder of stand-ins first on PATH, one for every program that
     would speak, play sound or change the computer: spd-say, paplay,
     pactl, systemctl, loginctl, sudo, pkexec, nix, sona, sona-reader,
     linda, xsecurelock and so on. Each one only writes the time, its
     name and its arguments to a log file.
  3. Check before starting anything that each stand-in is found first
     (command -v NAME must print your stand-in), and stop if not.
  4. Xvfb :NN -screen 0 1280x800x24 -nolisten tcp, started in the
     background; remember its process number; wait until "xprop -root"
     answers.
  5. DBUS_SYSTEM_BUS_ADDRESS=unix:path=/tmp/NAME/run/no-system-bus and
     PULSE_SERVER=unix:/nonexistent, so nothing reaches the real system.
  6. dbus-run-session -- ./inner.sh, which starts a window manager (Marco), the program,
     and then the key presses (xdotool) and checks.
  7. Stop Xvfb by its process number.
- When the test needs what the screen reader would read, start the
  accessibility bus inside the private session (at-spi-bus-launcher, only
  with the private XDG_RUNTIME_DIR), and read the window with pyatspi:
  names, roles, focus, and announcements. A small listener that writes
  every focus change and announcement to a file, plus a driver that
  presses keys and checks the file after each step, has tested most of
  Sona's windows. To read what is on the screen, save a picture:
  nix shell nixpkgs#imagemagick -c import -window root FILE.png
- Without a window manager, xdotool cannot give a window the keyboard.
  Start a window manager (Marco) in the rig, or use "xdotool windowfocus" first.
- Without a window manager, "xdotool windowquit" does not close a
  window the way Alt+F4 does: it asks the window manager, and there is
  none. Send the window a WM_DELETE_WINDOW message yourself (a few lines
  of ctypes and libX11: tests/x11_close.py in Sona Telegram), and the
  program gets its delete-event as it would on a desktop.
- In a GTK 3 list box, Tab went from row to row through the whole list
  (Sona Telegram's chats, 2026-12-22), so a screen reader user had to
  Tab past every chat to reach the next box. Handle Tab and Shift+Tab on
  the rows yourself and move to the next part of the window, and check
  the Tab order in the window test.
- A stand-in on PATH does not help when a packaged program starts through
  a compiled wrapper that puts the real program first on its own PATH.
  Sona Media Center does this with mpv. Use the real program made silent
  (section 3) instead.
- A test window that opens a web link once started a real web browser.
  Put a stand-in browser in the test's ~/.config/mimeapps.list (and set
  BROWSER) before any test that can open a link.
- GLib in nixpkgs always reads the system's list of programs from
  /nix/var/nix/profiles/system, whatever XDG_DATA_DIRS says. For a test
  that needs only made-up programs (the Main Menu), run the session in
  bubblewrap with that folder hidden. Nothing on the computer changes.
- Changing XDG_CONFIG_HOME for a test that uses the real gh makes gh look
  signed out. Set GH_CONFIG_DIR to the real gh folder in that case.
- Tests that use a real AI agent (claude, codex, agy) must use a scratch
  HOME, must not sign in to anything, and should be few: each real
  message uses the owner's paid allowance, and leaves a conversation
  behind to archive.
- Never let two jobs share a log folder. A test script that empties its
  own log folder at the start deleted the log of another job that was
  still running.
- For GTK programs a test does not need to read, NO_AT_BRIDGE=1,
  GTK_A11Y=none and GSETTINGS_BACKEND=memory keep them off every bus.
- Sona Manager logs where the keyboard focus goes when started with
  SONA_DEBUG_FOCUS=1. Useful for key tests. The "page:" at the end of a
  focus line is the page open when the focus moved, and Alt and a letter
  moves the focus first: after Alt+L the line names the new category but
  the old page. Check the name, not the page. A dialog's focus is not
  logged; look for its window by title (xdotool search --name).
- Sona Manager's window can be tested inside Nix's own sandbox, where no
  real sudo, sona or systemctl exists at all: the manager-window check
  (checks/manager-no-terminal-test.py, stand-ins in
  checks/manager-standin.py). bubblewrap works inside the sandbox, and
  binds a private folder over /etc, for the made-up accounts and an
  os-release that says NixOS (Sona Manager picks its NixOS or Arch part
  from os-release, and there is none in the sandbox). The sandbox has no
  /usr/bin/env either: give the copies under test a real first line. Add
  new Sona Manager window tests to that file rather than a rig in /tmp,
  which a restart loses.
- GTK gives the keyboard to a combo box's own button, which has no name
  of its own (the combo box has it, for a screen reader), so a focus log
  shows "toggle-button | None" there. In the hidden-display rig, with no
  window manager, Tab did not leave a combo box in a form opened over
  another dialog. Sona Manager's usual list (choose_from) has no such
  trouble, and reads better too.
- Menus can be tested without keys at all: pyatspi doAction on the menu
  (ShowMenu). An early real-keys test of TeamTalk knocked the screen
  reader out and needed a restart of the computer.
- Clicking an X11 tray icon for someone (sona-tray): GTK 3 programs,
  wxPython and Linda among them, do not ask for the core button events
  XSendEvent can send; GTK 3 listens for XInput 2 events instead (KDE's
  xembedsniproxy says the same). Only a real click reaches them. Move the icon's window under the pointer, on
  top, and click with XTEST where the pointer already is; never move the
  pointer, or the screen reader reads whatever is under it. Wine and
  GTK 2 do take sent events. checks/tray-x11-test.py tries both a
  GtkStatusIcon and a wxPython icon, with and without Marco.
- To read what a program that uses libspeechd itself says (not spd-say),
  give the test its own speech-dispatcher with a generic module that
  only writes the text: speech-dispatcher -s -t 0 -c unix_socket -S
  /tmp/NAME/run/sd.sock -C /tmp/NAME/conf, and SPEECHD_ADDRESS=
  unix_socket:/tmp/NAME/run/sd.sock for the program. In the module's
  conf: GenericExecuteSynth "echo \'$RATE|$DATA\' >> FILE". The generic
  module still opens a sound output and stops answering when that fails
  (no spd_alsa in nixpkgs, no pulse in a private runtime folder): set
  AudioOutputMethod "libao" in speechd.conf and put default_driver=null
  in the private HOME's .libao. It splits text at full stops, so join the
  lines before comparing. LogLevel 5 also logs every message received
  and its priority. Tux Typing's speech was tested this way (2026-12-22).
- Reading a window's controls with pyatspi: ask for STATE_VISIBLE, not
  STATE_SHOWING. GTK 3 says "not showing" for a control scrolled out of
  view, so a check of every control's name skipped the SonoBus window's
  message box and found nothing wrong.
- Two mnemonics with the same letter in one window (Alt+W for "WAV" and
  for "The mix without you"): GTK then only moves between them, and
  chooses neither. The menu bar's letters count too. Give each its own.
- In a GTK 3 dialog, Enter on a check box or radio button toggles it and
  does not press OK. Windows users expect OK. The SonoBus window catches
  Enter on those in its dialogs and answers OK (enter_is_ok); Space still
  toggles.
- A label's mnemonic for a GtkListBox focuses the list box, not a line in
  it, so the keys meant for a line go nowhere. Connect the list box's
  "mnemonic-activate" and give the selected line the keyboard.
- Xvfb -displayfd FD picks a free display number itself and writes it
  to FD. No number to guess, and no clash with :0 or another helper's.
  Inside a Nix build's sandbox it often picks :0, which there is the
  sandbox's own; do not make a test fail on that.
- GTK takes a window's class (WM_CLASS, which a menu entry's
  StartupWMClass names) from the program's name when GTK starts, that
  is, at "from gi.repository import Gtk". GLib.set_prgname after that
  changes nothing; set it before. Without it a program started from the
  Nix store gets a class like "0rcn...-sona-task-manager".
- Whether a program still answers can be asked the window manager's
  way: a _NET_WM_PING message to its window. The answer goes to the root
  window, and any client that selects SubstructureNotify on the root
  sees it, so a second program (sona-task-manager) can ask too, without
  disturbing the window manager. checks/task-manager-test.py makes a
  stand-in stop answering by sleeping in its main loop.
- Linda reads a GTK 4 switch (Gtk.Switch) wrongly, by its source: GTK
  4.24 gives a switch that is on the AT-SPI role "switch" and the state
  "checked", and Linda's AT-SPI code maps the role but looks for "on",
  so a switch that is on would be "switch, checked, off". Until Linda
  turns "checked" into "on" for switches, give a GTK 4 switch the check
  box role when it is made (Gtk.Switch(accessible_role=
  Gtk.AccessibleRole.CHECKBOX)): it still looks like a switch, and Linda
  and Orca say "checked" or "not checked" (Postroom's account switch).
- GTK 4 sends a window's "destroy" only when its last reference goes. A
  Python list or dict that holds the window keeps it, so "destroy" never
  came and Postroom's sent message windows stayed "sending" for good.
  Closing and destroying both unrealize a window at once: listen for
  "unrealize" to know it is gone.
- Anything in a test process that joins the session bus GLib shares
  (Gio.bus_get, and Gio.DesktopAppInfo.launch, which announces each
  start there) ends the whole process when that bus goes away: GLib's
  exit-on-close raises SIGTERM. A test that points the session bus at a
  private dbus-daemon and stops it afterwards must do such things in a
  child process. And subprocess.run(capture_output=True) of something
  that starts a program which keeps running waits for good: that program
  holds the pipe. Send its output to a file.
- GIO hands a link of an unknown scheme to GApplication's open as
  "scheme:///path?query" ("postroom:open?..." came as
  "postroom:///open?..."). Parse it with urlsplit, not by its start.
- In a GTK 3 dialog, Enter in a list box presses the dialog's default
  button; the row is not activated. So the button must take the row that
  has the keyboard, not the one that was selected before.
- A page that is drawn anew must put back the selected row of its lists.
  Sona Telegram's page of blocked people lost it, and its button then
  worked on the first person instead of the chosen one. Test it: choose
  the second row, make the page draw itself again, press the button, and
  look at what was asked for.
- An empty GTK list box takes no keyboard, so a person who tabs there
  hears nothing. While it is empty, set_can_focus(True), and let it say
  why it is empty.
- When a check box or a choice asks a server and the server says no, put
  the box back to what it was, or it tells the person a lie.
- A program that is registered for a kind of link (tg:, mailto:) must
  never give a link of that kind that it does not know to xdg-open: the
  desktop hands it right back, for ever.
- Tests that say "today" or "tomorrow" fail around midnight, and in the
  Nix sandbox midnight is UTC's. Give the whole test a time zone in which
  it is three in the afternoon now, such as TZ=TST-5:30 (clock_at in
  tests/driver.py of Sona Telegram).
- A stand-in for a server or a library only proves what you believed
  about it. Sona Telegram's checks every request and every answer against
  the library's own description (tests/tl.py), and all requests of the
  tests were given to the real library with nobody logged in, which says
  which it can't read. Both found mistakes that every test had passed.
- Let the stand-in hold back its answers when the test says so, and go on
  using the window meanwhile. Late answers that came to the wrong page,
  and pages that stayed empty, were found only that way.
- A made-up new message must be newer than everything that was read, also
  by its number. The listening test sent one with an old number: the
  program rightly said nothing, and the test looked broken.
- The Nix sandbox is the barest computer there is: no icons, no list of
  file types, no sound. A window test in "nix flake check" finds what a
  package forgets to bring along.
- A GStreamer bus watch and its handler have to be taken off when a
  player stops, or its files stay open. AAC sound, which most videos
  have, needs gst-libav; without it the pipeline ends as if it had played,
  so tell "it ended" from "it can't be played".


- A program made with Qt (the installer is one) has faults of its own:
  - A drop-down list has no name, whatever stands beside it, unless its
    label is its buddy (QLabel::setBuddy). Everything else gets one with
    setAccessibleName.
  - What appears without the focus moving there is not said. Send a
    QAccessibleAnnouncementEvent. But Linda says a new name of the thing
    that has the focus by itself; announced as well, it is said twice.
  - "1 of 4" comes from the attributes posinset and setsize, which Qt 6.8
    passes on from QAccessibleAttributesInterface. Qt keeps what it was
    told when it first asked, so the factory has to be there before the
    widget is made, and the widget needs its parent from the start.
  - setFocusProxy makes Tab jump over all that stands before the proxy.
    It has to be the first thing on the page.
  - A screen reader asks a list about its contents far more often than it
    is drawn, also while another thread is changing them. Calamares looked
    at the disks in the background, and crashed when somebody pressed an
    arrow key meanwhile, only with Linda running. So nobody who can see
    ever met it. Never change in another thread what a window shows; if
    another thread has to, take the list out of its views first
    (setModel(nullptr)), or they still answer with what is gone.
  - Keys that were pressed while the window was busy come all at once, and
    before anything that was put off (a timer, a posted event, a signal
    from another thread). So what is left to do after a wait has to be done
    before the next key is let in (AfterScan in Calamares'
    ScanningDialog.cpp). Without it two quick keys made a plan to erase the
    disk while the page showed another choice. Trying it by hand never
    found that. A hundred rows of random keys did in two minutes, on made-up
    disks, with the page's plan compared to its choice after each row.
  - A list makes its first line the current one as soon as it gets the
    focus, and goes to a line whose first letter is typed. Where the
    current line is a choice, the Tab key alone then chooses, here a
    partition to be replaced. Let only the arrow keys do it
    (PartitionLabelsView.cpp).
  - Ask a list nothing when it says that it is about to be built anew
    (modelAboutToBeReset). Calamares' list of partitions has locked itself
    by then, and the window stands still for ever.


## 5. Hidden virtual machines

### The NixOS tests in the flake

- The tests: sona-vm-test (Sona starts, reaches the desktop and talks;
  checks/vm-test.py), sona-desktop-keys-test (every key of the desktop),
  sona-login-test (the talking login screen), sona-touch-test (a made-up
  touchscreen), sona-braille-test, sona-kids-vm-test, and programs by
  keyboard with Linda: sona-studio-keys-test, sona-mud-keys-test,
  sona-telegram-keys-test (the shortest: start a new one from it). Run
  each with:
  env -u DISPLAY -u WAYLAND_DISPLAY nix build -L --no-link .#NAME
- Stand-ins for nixos-rebuild prove the files, not the rebuild. The first
  real Reset this computer (tools/test-reset-e2e.py: a Sona installed from
  the disc in a hidden machine, real builds, real restarts, keys typed on
  the machine's keyboard with QEMU's sendkey, its sound written to a wav
  file) found a bug every stand-in test had passed: a failed build in the
  first-start setup could not be tried again. Run it for changes to reset
  or the first-start setup.
- "linda -k" asks the desktop's X server, so from a text console or SSH
  (no DISPLAY) it says Linda isn't running even when it is. A change made
  to Linda's settings from there is written over when Linda quits. Give
  such commands DISPLAY=:0 (tools/test-reset-e2e.py does).
- A NixOS test machine has no switch-to-configuration (the test framework
  turns system.switch.enable off). A test of something that runs it, even
  as a stand-in put over it with mount --bind, must set
  system.switch.enable = true (checks/reset-keep-test.py).
- The same test with another setting is a few lines (extendNixOS in
  flake.nix, sona-ubuntu-kernel-test). It needs "specialArgs = sonaArgs"
  once more, or Nix stops with "infinite recursion encountered".
- Only one test driver at a time on a computer. A second one hangs at
  "start all VLans".
- To try a changed test script without rebuilding the machine:
  d=$(nix build --no-link --print-out-paths .#sona-desktop-keys-test.driver)
  mkdir -p /tmp/NAME/vm /tmp/NAME/out; cd /tmp/NAME/vm
  env -u DISPLAY -u WAYLAND_DISPLAY TMPDIR=/tmp/NAME/vm \
    $d/bin/nixos-test-driver --test-script SCRIPT -o /tmp/NAME/out
  The output folder gets Linda's log, the recordings and a picture of the
  screen for each failed check.
- To write such a test step by step, without a minute of starting for each
  try: let SCRIPT start the machine and Linda, and then loop: while a file
  FOLDER/held is there, look for FOLDER/cmd.py, rename it, and run it with
  exec(compile(text, "cmd.py", "exec"), globals()). Then a few steps at a
  time go into cmd.py, on the machine that stays on.
- A shortened copy of checks/desktop-keys-test.py (to try one new
  check) must keep the part that starts "linda --debug-logging": without
  it Linda writes nothing of what it says, and every "Linda said" check
  fails, old ones too.
- In the machine, "sona-test-as 'COMMAND'" runs a command as the logged-in
  person inside their desktop, and "sona-test-loudness FILE.wav" says how
  loud a recording is (0 is silence). Both are defined in flake.nix.
- The test machine has a sound card that leads nowhere
  (-audiodev none). What it plays can be recorded inside the machine with
  parecord from @DEFAULT_MONITOR@ (vm-test.py), or from outside with the
  QEMU monitor command "wavcapture FILE nowhere 44100 16 2"
  (login-test.py).
- A recording that "passed" by its loudness may hold the wrong sound.
  The login test recorded from before the second person logged out, and
  their screen reader's last words made it loud, while the login screen
  after them said nothing (December 24, 2026). Start the recording once
  the old session is gone, have the screen say something (Alt+W on the
  login screen), and turn the recording into text in pieces of a few
  seconds: whisper hears music or nothing in a long one.
- After a log out and back in inside the test, machine.wait_for_window
  fails: the test's own key to the screen (xauth) belongs to the old
  session. Look for windows as the person instead:
  person("xdotool search --name NAME"). And to hear the screen reader
  read something just after a login, open a window with keys (Alt+F2).
  A calculator started from outside, just after a login, was twice met
  with silence while Orca read the Run window at once (December 19, 2026;
  the likely cause is that the window did not get the keyboard).
- xdotool "key Super_L" inside the machine may press a second, made-up
  Super key that the desktop does not treat as the real one. For Super and
  Caps Lock use the machine's own keyboard: machine.send_key("meta_l").
- A command started with "su - sona" has no password window (polkit
  agent) behind it, so pkexec fails. Start such commands from inside the
  desktop, for example through the Run window.
- NixOS restarts polkit whenever the installed programs change
  (restartTriggers = system.path), and a restarted polkit forgets every
  password window. sona-password registered only at login, so after the
  first install every pkexec failed at once with "No authentication agent
  found" (exit 127), which Sona Manager called a wrong password. Anything
  that registers with a system service must watch its bus name and
  register again when it comes back. A test that does one change and
  stops will not see this; restart the service in the test.
- What the reader says can be read as text, word for word and with the
  time, without a recording. In the machine, end Linda, put "loggingLevel =
  IO" under [general] in ~/.config/linda/nvda.ini, and start her again (she
  writes her settings when she ends, so a change made while she runs is
  lost). Each "Speaking [...]" in ~/.local/state/linda/nvda.log is one
  utterance, each "Input:" one key. It says what she meant to say. That
  it is heard, and that only one voice talks, still takes a recording.
- Rare faults need many runs. The keyring program crashed once in about
  sixteen runs of the big test. A loop of sixty first logins, before and
  after a change, was the only way to say anything about it. When a fault
  cannot be reproduced, say in the pull request that the fix is a
  safeguard that could not be proven.
- In a NixOS test, a command that reads its input (ssh without -n, for
  one) can swallow what the test driver sends the machine next, and the
  test hangs with nothing in the log. It passed once and hung the next
  time. Give every such command -n or "</dev/null".
- sshd's UnusedConnectionTimeout ends a connection that holds tunnel
  ports and has no open channel, but not one that keeps starting its
  forced command again. Test a limit like that with a client that tries
  to get around it (paramiko can), not only with "ssh -N".
  checks/assist-desk-test.py does this for the help desk.
- On NixOS, /etc/systemd/system is read only. A script written for Debian
  that puts units there (assist/server-setup) writes them to
  /run/systemd/system when it runs in a test machine.
- checks/agent-windows-test.py "Copy conversation" failed now and then
  with JSON cut short: several stand-ins (a second app server, a
  suggestion run) append to the same log, and the test read a line that
  was still being written. Fixed 2026-12-22: each stand-in writes a log
  line in one os.write in append mode, and the test leaves an unfinished
  last line for the next read. Do the same in any new stand-in. And let
  it keep in a file only what the real program does: one wrote there which
  conversation it was closing, was ended before it was done, and the next
  one believed it. That failed only on a busy computer; running the test
  sixty times at once showed it.
- A busy disk makes a program slower than a busy processor does. Codex
  writes through to the disk 45 times before its first answer, and while an
  install disc was packed on the same computer, a minute was not enough:
  checks/codex-real-test.py failed. Let a test wait minutes for an answer,
  which costs nothing when all is well, and only seconds once one wait was
  in vain. (Sona Manager waits for the disk too: it writes its settings
  through when a category opens, and a window took more than 40 seconds to
  open. Start such a program with python -X faulthandler and end it with
  SIGABRT when the wait was in vain: it writes down where it stands.)
  To try a program with a slow disk: strace -f -qq -o /dev/null
  -e trace=fsync,fdatasync -e inject=fsync,fdatasync:delay_exit=1500000
  PROGRAM (each such write then takes 1.5 seconds longer).
- Claude Code takes a reasoning effort per run with --effort LEVEL, and
  in a stream-json conversation with the control request
  apply_flag_settings, settings {"effortLevel": LEVEL} (null for its own
  default). Neither writes settings.json; "update_settings" would, so
  the window never uses it. The levels each model has are in the
  "initialize" answer (supportedEffortLevels).

- The NixOS test driver checks the test script with a linter before it
  runs anything, and stops on an f-string with nothing in it. Run pyflakes
  on a new test script first: it finds the same.
- A removable USB stick in a NixOS VM test: QEMU's usb-storage device
  ("-device qemu-xhci", "-drive if=none,id=stick,file=stick.img",
  "-device usb-storage,drive=stick,removable=on" in
  virtualisation.qemu.options). QEMU runs in machine.state_dir, so the
  test script makes the file there before start_all()
  (checks/drives-vm-test.py). virtualisation.emptyDiskImages are drives
  inside the computer.
- A NixOS test machine's own mounts (qemu-vm.nix) replace every other
  fileSystems definition: it sets fileSystems with mkVMOverride. A
  module's drives (sona-extra.nix's "drives") were silently left out of
  the machine's /etc/fstab, and nothing said why. Give them again at the
  same priority in the test (lib.mkVMOverride on each; flake.nix,
  sona-inside-drives-test). A real Sona has no such override.
- "Only one test driver at a time" (above) is about its network: the
  driver puts its vde_switch socket in XDG_RUNTIME_DIR. Run outside the
  sandbox, it used the person's real runtime folder, and a second driver
  then hung at "start all VLans". Give each driver its own
  (XDG_RUNTIME_DIR=/tmp/NAME/run, mode 700); then two run side by side.
- Sona Manager in a test machine with no login screen thinks a change of
  how it logs in waits for a restart (login_change_waiting), and runs
  "nixos-rebuild boot", which opens nothing now. Tell it the machine
  logs in at the text console (sona.textConsoleLogin in
  /etc/nixos/sona-settings.json), as checks/inside-drives-vm-test.py does.
- The test driver runs commands with pipefail: "yes | btrfstune" failed
  although btrfstune worked, because yes lost its pipe. Use "echo y |".
- Restart a test machine into another prebuilt system: set
  os.environ["QEMU_KERNEL_PARAMS"] = "init=TOPLEVEL/init" before
  machine.start(); the last init= on the kernel's line wins
  (checks/inside-drives-vm-test.py, into a specialisation).
- Sona's NixOS with Linux 7.1 or later gets the newer NTFS tools
  (ntfsprogs-plus: ntfsck, mkntfs), and no ntfsfix and no ntfs-3g. Sona
  Manager's NTFS check called ntfsfix, which was missing on every real
  Sona, while the test machine, which added ntfs3g itself, passed. Set a
  test machine up as Sona is (boot.kernelPackages, supportedFilesystems)
  instead of adding the tools by hand.

### Hand-made QEMU, for the install discs

- Start it hidden and silent, with a serial console and a monitor on
  short sockets:
  qemu-system-x86_64 -enable-kvm -cpu host -machine q35 -smp 8 -m 8G
    -display none -vga std
    -audiodev none,id=a -device intel-hda -device hda-output,audiodev=a
    -drive file=disk.qcow2,if=virtio -cdrom IMAGE.iso
    -netdev user,id=n -device virtio-net-pci,netdev=n
    -chardev socket,id=s,path=/tmp/NAME/serial.sock,server=on,wait=off,logfile=/tmp/NAME/serial.log
    -serial chardev:s -monitor unix:/tmp/NAME/mon.sock,server=on,wait=off
    -pidfile /tmp/NAME/qemu.pid -daemonize
  For UEFI add the OVMF firmware as two pflash drives (OVMF_CODE.fd read
  only, and a writable copy of OVMF_VARS.fd).
- Record the sound: in the monitor, "wavcapture /tmp/NAME/x.wav a". With
  two sound cards (two intel-hda devices with ids, and bus=hda1.0 and
  bus=hda2.0 on their outputs), capture each one to learn which card
  played what.
- Turn the recording into text with whisper.cpp (nixpkgs#whisper-cpp):
  convert to 16 kHz mono with sox, then
  whisper-cli -m ggml-small.en-q5_1.bin -f x.wav -mc 0
  Sona's dictation keeps that model in ~/.local/share/sona-dictate.
  Without "-mc 0", or across a long silence, whisper prints
  [BLANK_AUDIO] for everything after. Cut long recordings at the silences,
  for example a minute at a time.
- A sound at the very start of a recording (the login sound) can make
  whisper write only "[MUSIC PLAYING]" for the speech that follows it:
  Linda's whole welcome after a reset seemed missing. Transcribe in pieces
  of about 15 seconds (tools/test-reset.py in the Arch packaging does), and
  accept "Lindo" too: whisper mishears the name.
- Linda also speaks faster than whisper is used to. Then it writes words
  that nobody said ("I'm going to go to the next one"), or only "you". Give
  it each part between two silences by itself, at three quarters of the
  speed and louder (sox: tempo -s 0.75 norm -3), the short parts too:
  "Settings, submenu" takes less than a second. heard() in
  secure-boot/machine.py does that. And run one whisper at a time: several
  at once, beside the hidden machines, ended with errors. A test that asks
  for a certain word is worth more than one that counts words.
- Only let the sound be heard if the person asks: -audiodev pa,id=a plays
  on their default output while wavcapture still records. Say so aloud
  before it starts and when it is over.
- The serial console: send a command, then close the socket at once. An
  open socket that nobody reads stalls the guest's console. Never type
  into it before the system is up: under UEFI the boot menu listens on the
  serial console too, and gets edited.
- What is on the machine's first text console:
  sudo fold -w COLUMNS /dev/vcs1 (from the serial shell).
- Keys on the machine's own screen: the monitor command "sendkey", for
  example "sendkey ctrl-alt-t". A picture: "screendump FILE.ppm". The
  big install disc has no serial shell, so this is the only way in.
- A whole install needs a big disk image: it peaked at 35 GB in the test
  and settles at about 22 GB after its own garbage collection. Use a
  sparse qcow2 of 60 GB.
- Every network install uses about twenty of GitHub's unsigned requests
  (section 8). Do not run several in a row.
- For sendkey, the context menu key is called "compose".
- pkexec gives the program that it starts a new environment. The installer
  starts nixos-install with it, so variables that a test sets don't arrive:
  one thought that GitHub was cut off, and it wasn't. Bind a file over
  /etc/nix/nix.conf instead, refuse GitHub's addresses with iptables, and
  look in the installer's log whether it was so.
- "mount" without "-t" asks udev what kind of file system it is. That may
  not know it yet when it was made a moment ago, so name the kind.
- xdotool sends Alt+F2 when it is asked for F2 on some newer keyboard
  descriptions (Fedora 44). Press function keys by their key code there.
- When speech is recorded, also print what the program itself says it
  said (a test log). Whisper loses its way in single letters that a
  screen reader echoes while text is typed, and only the two together
  show whether the program or the listening went wrong.
- A real Fedora, hidden: Sona Telegram's repository has
  tools/test-fedora.py (Fedora's cloud image: builds the RPM, installs it
  with dnf, runs the tests there) and tools/test-fedora-speech.py
  (Fedora's own desktop disc with Orca, keys typed on the machine's
  keyboard, its speech recorded and compared). Both need only Nix. For
  another program that is to work on Fedora, start from them.
- A package for Fedora that brings its own package source (a .repo file)
  has to make that source's key known as well, with rpmkeys --import after
  the installation. Fedora's Software program can't ask about a key: then
  it installs no updates at all, not even Fedora's own, and says nothing.
  The list of keys is locked while the package is being installed, so it
  has to happen a moment later (systemd-run in %posttrans; see
  packaging/fedora/sona-telegram.spec in Sona Telegram).

### Sona on Arch in a hidden machine (tools/test-arch.py)

- The test drives the machine from inside, not from outside: a small
  drive labelled SONATEST carries the scripts (tools/arch-test). Sona's
  Arch disc runs its run.sh when started with sona.test=1, and run.sh
  puts a starter on the new disk that runs agent.sh from the same drive
  at every start. So a later run brings its own agent, and an installed
  disk kept with --keep can be used again with --disk.
- Each start of the installed machine is its own QEMU run, which the
  agent ends with a power off. Each start then has its own recording, and
  the agent's "MARK" lines on the serial line say which part of it is
  which (the start, each Sona Manager step, the update's result).
- A program started from a system service (runuser, su) has no password
  window behind it (section 5 above). Sona Manager is opened the way a
  person opens it, with Control+Alt+H in the desktop, so its pkexec finds
  the desktop's password window. The test's own script only types keys
  (at-spi's generate_keyboard_event, in the machine's own X server) and
  reads the accessibility bus.
- Follow the keyboard with the accessibility bus's focus events
  ("object:state-changed:focused"), not by walking Sona Manager's whole
  tree: every page is in it, with every installed program, and a walk
  takes many seconds each time.
- QEMU's wavcapture with "-audiodev none" leaves out the time when
  nothing plays: a start of two and a half minutes gave 89 seconds of
  recording. The clock then says nothing about where a step is in the
  recording. Take the recording's own length (its file size) when a step
  starts. Whisper's phrases can be ten seconds long and then fall into
  the step before; "-ml 60 -sow -ocsv" gives short phrases with times.
- Give Linda time to read a dialog before a key closes it (six to eight
  seconds). The first runs pressed Enter at once, and whisper heard only
  "Information" instead of "Arch update completed".
- It is quick: the install from the disc took two minutes (Calamares
  copies the live system) and a whole run six, on December 24, 2026. So
  run it for every change that touches Arch.
- What the first runs found on Arch, December 24, 2026:
  1. Sona Manager's update stopped on every Arch computer with sdl2:
     Arch replaced it with sdl2-compat ("replaces"), pacman accepts that
     by itself, and Sona Manager's guard against unexpected removals then
     stopped the whole update, with no way through but the terminal. Fixed
     in the pull request "Sona Manager on Arch: updates go through when
     Arch replaces a package".
  2. A system installed from the disc of December 23 says "Arch Linux"
     (ID=arch) in os-release until its first update, and has no package
     lists (pacman's sync databases) until then. Anything that asks
     pacman -Sl which repository a package came from gets nothing there,
     no program is found, and as long as a single source has no list,
     pacman -S ends with "could not find database". Sona Manager gets the
     missing ones by itself (fetch_missing_lists in
     sona-tools/sona_arch.py), and leaves out a source that gives none.
  3. /etc/os-release is an absolute link. Read from a mounted disk (the
     live disc after the install), it leads to the live disc's own file;
     follow it inside the mount instead.
  4. Linda's welcome dialog comes back at every start until someone
     presses OK in it. That is what is heard first after every restart.
  5. pacman -Syu updates nothing at all when a single source gives no
     answer: one friend's server was slow for some seconds on December 25,
     2026, and Arch's own updates stopped with it, on every computer and in
     the automatic rebuild. checkupdates fails too, and does not say why.
     Sona Manager now leaves such a source out for that time (transaction
     and updates in sona-tools/sona_arch.py). pacman's reason differs: "failed to
     retrieve some files" as root, "unexpected error" without. When a mirror
     fails and the next one works, pacman still writes a line that starts
     with "error:", and ends well. With a source off, pacman takes a program
     of the same name from the next one, so what comes from the silent one
     is held (IgnorePkg); that does not hold for a program asked for by
     name with --noconfirm. A test that needs a dead server puts
     "Server = http://127.0.0.1:9" in the container's pacman.conf.
  6. Without --sona-tools, the update is made by the Sona Manager that the
     published disc installed, not today's. The disc of December 23 has
     one from before the fix in point 1, so a run without --sona-tools
     (with only --package, for example) stops at sdl2-compat, whatever the
     packages under test are. That is a finding about computers installed
     from that disc, not about the change being tested. Run with
     "--sona-tools ." to test today's Sona Manager; when a run fails at
     the update, its log now shows pacman's questions and its list of
     packages ("pacman asked"), with any "[removal]", from every try.
  7. "No package lists yet" has many faces. The fix of December 25 let a
     fresh computer search and add. But Sona Manager still said of each of
     Sona's picks that it was "not available in your Arch repositories",
     and refused it before it came to the part that gets the lists: 72 of
     81 on Chase's own machine, the day after. When something is missing
     that many parts read, look at every part that reads it (here: each
     pacman -S), and at what a person hears there, not only at the parts
     that ended with an error. Ask the real pacman, in Arch's bootstrap
     folder (section 2): without lists -Slq ends well and prints nothing,
     and -Si and -Sp say that there is no such program. With a single
     list missing, -Sp and -S say "could not find database" for every
     program there is (lists_there in sona-tools/sona_arch.py).
     And what is missing may come while the window is open: keep an answer
     only as long as what it was read from is unchanged (lists_now, there).


## 6. Made-up hardware

None of these may ever be made on the person's real computer. Only inside
a virtual machine.

- Wi-Fi, with no Wi-Fi card: in the machine,
  sudo modprobe mac80211_hwsim radios=2
  gives two made-up cards, wlan0 and wlan1, that hear each other. Make
  wlan1 the test network, apart from NetworkManager, so the program under
  test has only wlan0 as on a real computer:
  nmcli device set wlan1 managed no; a wpa_supplicant of its own on wlan1
  with mode=2 (access point), key_mgmt=WPA-PSK and a psk; an address on
  wlan1 (ip addr add 10.99.0.1/24 dev wlan1); dnsmasq on wlan1; and the
  firewall stopped, or no addresses are handed out. Do not use
  "nmcli device wifi hotspot" for the test network: "nmcli device wifi
  connect" may then pick wlan1 itself. Expect: the network is listed, a
  wrong password is "not accepted", the right one gives an address and
  "connected, but no internet".
- A touchscreen: checks/touch.py makes one with the kernel's uinput, which
  X takes for a real one. It asks the accessibility layer where a line or
  button is, so it touches exactly what the screen reader reads. X's test
  extension (xdotool) cannot make touch events at all.
- Sound cards: null sinks in a private PipeWire (section 3).
- Braille displays: checks/braille-standin.py and braille-client.py
  (sona-braille-test).
- Computers in general: checks/hardware-test.py feeds the installer's
  hardware detection made-up laptops, desktops, NVIDIA cards old and new,
  and virtual machines.
- Windows: a Windows 11 evaluation image installs unattended in QEMU with
  OVMF in about 25 minutes, with an autounattend.xml on a second CD. Keep
  the installed image as a base and start each test on a thin copy
  (qemu-img create -b base.qcow2 -F qcow2 -f qcow2 test.qcow2). At "Press
  any key to boot from CD" send only one or two Enters through the
  monitor; more reach Setup's Cancel button. A script on the test CD,
  run at every logon, can write results to the serial port. The window of
  a Windows program is checked through UI Automation (names, access
  keys, focus).
- A made-up Windows disk for Linux-side tests: a sparse image with an EFI
  partition (with a stand-in bootmgfw.efi), MSR, a "C:" and a Recovery
  partition filled with byte patterns. Afterwards the patterns must be
  unchanged, which proves nothing of Windows was touched.


## 7. Nix, Home Manager and startup

- Before anyone logs in there is no sound server: the person's runs only
  in their session, or with "linger". The first-start setup (reset.nix)
  starts the user manager of a system account of its own, sona-setup (in
  the audio group), with systemctl start user@UID, and runs Speech
  Dispatcher there. Root then talks to that through its socket.
- Keep the login away while something runs on the first text screen: the
  first-start setup sets ConditionPathExists=! on display-manager and on
  Fenrir, rather than ordering them after itself. It runs Type=simple, so
  the start of the computer is not held up waiting for a person to type.
- A person's settings can't be put back while they are logged in: Linda,
  the desktop and Sona's programs write theirs back when they close, so
  the old ones return at the log out. Reset this computer (reset.nix,
  sona-tools/sona-reset) does it at the next start instead, in a service
  ordered before systemd-user-sessions.service (no login, and no
  "linger" sound server, yet) and before each home-manager-NAME.service,
  so that Home Manager then puts Sona's own settings in. It runs as the
  person (setpriv), so a link in their home folder can't make root
  write somewhere else.
- Before anyone logs in, run a command as a person with setpriv
  (--reuid, --regid, --init-groups, --reset-env), not runuser: runuser
  opens a login session, which waits for the login service, and that isn't
  up yet. On Arch each account's part of a reset waited about 25 seconds
  ("Failed to issue io.systemd.Login.CreateSession varlink call: Timer
  expired"). sona-reset uses setpriv since December 24, 2026.
- Linda on Arch has no OpenEVV driver (only eSpeak and Speech
  Dispatcher). Sona's own starting settings (linda/nvda.ini) choose
  OpenEVV, so on Arch Linda falls back to eSpeak and logs an error at
  every start. The Arch packages give a reset and a new account Linda's
  own starting settings instead.
- Anything that runs while a person logs in must have a time limit and
  must never wait on something that might not answer. Home Manager's step
  once read a setting through "dbus-run-session dconf read". It hung, the
  Home Manager service timed out after five minutes, and the login sat
  silent for those five minutes. The cause: GIO started its file helpers
  (gvfsd-fuse) on that short-lived bus, and they crashed when it went
  away. Now home.nix uses sona-dconf: GIO_USE_VFS=local, no pipes, and
  "timeout" on every call. Do the same for every new activation step.
- Home Manager refuses to replace a file it does not own, and then stops:
  none of the person's Sona settings were put in place, at that start or
  any later one. flake.nix sets home-manager.backupFileExtension =
  "kept-by-sona" and overwriteBackup, so the old file is kept aside. Keep
  that. Also, a restore of someone's files must never overwrite a link
  into /nix/store, and a backup must not follow such links.
- "dconf read" gives the system's defaults too, not only what the person
  chose. Since Sona's defaults for MATE are in a system database
  (programs.dconf.profiles in sona-desktop.nix), carrying a person's MATE
  settings over to the Sona desktop "carried over" those defaults for
  every new account, and the vm-test caught it. sona-settings carry-over
  now reads with a profile that has the person's own database only
  (DCONF_PROFILE pointing at a file that says "user-db:user"). Do the
  same wherever "set by the person" matters.
- A download in a recipe (fetchFromGitHub, fetchzip, fetchurl: a
  fixed-output derivation) must not contain a /nix/store path. Nix
  refuses it ("fixed-output derivations must not reference store paths")
  on every computer that downloads it. A computer that already has it
  never downloads it again, so every check there passes, and "nix flake
  prefetch" puts it there under the same name and hash. DECtalk PC,
  December 22, 2026: a library in its repository kept the text of an old
  /nix/store/...-glibc RUNPATH, and adding it failed everywhere else.
  Before you pin a new download, run it again from nothing: nix build
  --rebuild DRV^out (DRV is the recipe's .src.drvPath). Clean store paths
  out of files in a repository the way nixpkgs' nuke-refs does.

- On a switch, a person's Home Manager service runs again only if their
  home settings changed. A step that has to follow a system setting must
  carry it: home.nix's speechdRefresh has a hash of
  services.speechd.config in a comment, so adding DECtalk or the Retro
  voices (which change nothing else in home.nix) still refreshes the
  person's speech settings and the running Speech Dispatcher.
- Changes to how a computer logs in (automatic login, the login screen,
  the text console) are applied with "nixos-rebuild boot", never live. A
  live switch killed the desktop in a test machine.
- Never switch off networking.wireless.enable on a system that has
  NetworkManager. In this NixOS that is the wpa_supplicant NetworkManager
  needs. With it off, the card is "unavailable" and no networks are ever
  found. The network installer shipped like that and found no Wi-Fi on
  the first two real laptops it met (see the comment in netinst.nix).
- The installer's changes (installer.nix, installer/patch-calamares.py)
  are fitted to exact lines of the NixOS installer. When nixpkgs moves a
  line, the installer check fails. That is on purpose: fix the patch, do
  not weaken the check.
- TeamTalk crashed in Qt 6.12's accessibility code when the screen reader
  read it. teamtalk.nix carries Ubuntu's Qt 6.11, pinned by hash. Turning
  accessibility off was not an option: the screen reader must read it.
  Check this again before moving TeamTalk to a newer Qt.
- A Unix socket path that is too long does not always give a clear error.
  mpv's control socket under a long XDG_RUNTIME_DIR broke silently, and
  Sona Media Center then said YouTube would not play.
- "nix eval" of the system and the ISO catches most mistakes in .nix
  files in a minute. It does not catch a program that starts and then
  says nothing. That is what the virtual machine tests are for.
- LightDM reads lightdm.conf only when it starts, and NixOS never restarts
  display-manager.service in a rebuild. So a rebuild that changes the
  desktop that starts ("sona desktop kde") does nothing at the next log
  out unless LightDM starts again. On December 25, 2026 the Sona desktop
  ended without Sona's own Log out after "sona desktop kde" removed it,
  and LightDM started the removed desktop: no window manager. Since then
  LightDM notes the settings it read (/run/sona-login-settings) and its
  session cleanup starts it again when they changed (login-screen.nix).
  To check by hand: compare that file with readlink -f
  /etc/lightdm/lightdm.conf.
- The Sona desktop, MATE and i3 are not "systemd-aware" to NixOS, so
  their start marks the graphical session as running
  (nixos-fake-graphical-session.target), and nothing took the mark away at
  the end. The person's systemd keeps running between logins (linger), so
  in the next desktop, KDE's startup programs (they wait only for
  graphical-session.target) all started before KDE's screen was there,
  Linda too ("Unable to access the X Display"). LightDM's session cleanup
  now stops the mark (login-screen.nix). When a startup program falls over
  at once in one desktop and not another, look at
  "systemctl --user show graphical-session.target -p ActiveEnterTimestamp"
  first.
- Restarting display-manager by hand while KDE runs: KDE runs as the
  person's own systemd services, which outlive LightDM, and its Xwayland
  keeps display :0. The new LightDM's X server then cannot start ("server
  already running"), and after 3 tries systemd gives up (start-limit-hit),
  leaving no screen and no speech. End KDE first, or restart the computer.


## 8. Updates, GitHub and the store of ready-built parts

- GitHub answers 60 unsigned API requests an hour per internet address.
  Every "github:" flake input costs one request at each update, and a
  network install uses about twenty. Many homes share one address with
  strangers, so the count can be used up without the person doing
  anything. The error is "HTTP error 403". Check with:
  curl -s https://api.github.com/rate_limit
  The network installer checks this before it starts, and Sona Manager
  says in plain words when the limit is the reason. Do not run several
  installs or "nix flake lock" in a row.
- The daily refresh (.github/workflows/refresh-versions.yml) merges new
  versions by itself. The programs part merges once they build, start
  and pass their own tests, and Sona's checks pass. The core (nixpkgs,
  Linda, Home Manager, and the programs that speak) merges only if a
  whole system builds too, and then starts and speaks in a virtual
  machine, because a system that builds can still be silent. Do not
  weaken that gate. It can be run by hand with: gh workflow run
  refresh-versions.yml, or on a Sona computer, in a checkout, with
  tools/refresh-programs.py (look: what has a newer version; run: move
  and prove, committing nothing).
- What the refresh taught us (December 2026): a typed list of names goes
  out of date. Five flake inputs, the 25 team programs and 15 recipes were
  not in it, and stayed old without a word; one game was at 1.5.0 while
  1.9.0 was out. So the lists are worked out now, and a check stops what
  is missing (refresh.nix, checks/refresh-programs-test.py). And one new
  version that did not build held back all the others, for days: now each
  is judged alone, and a fault in Sona itself is told apart from a fault
  in a new version.
- That a program builds says little. Gypsy Princess Rescue 3 built without
  a word with three of its files missing, and would have ended at once on
  everybody's computer. The menu entries of three team programs named the
  home folder of the person who wrote them, so choosing them in the Main
  Menu did nothing, for weeks. So the refresh starts every program from
  its menu entry, hidden inside a build (program-starts.nix), and looks
  for its window. Lessons from it:
  - The build must have what every Sona computer has, or a good program
    fails: a sound server (without one, NVGT games open a window called
    "Compilation error"), a speech service, an accessibility bus, a system
    bus, /etc/machine-id, nix-ld's libraries. A window whose name speaks
    of an error is no success.
  - A web browser that opens its window may still be silent: its pages
    reach a screen reader over the accessibility bus. So Brave has to open
    a small page there, and its heading, link, text field and button must
    be found. Chromium's programs (Brave, Chrome, Electron) join that bus
    only if a client listens for events as they start (IsEnabled), and
    show what is in their windows only once somebody has asked for the
    attributes of a part (GetAttributes). A test that does neither sees an
    empty window. libatspi also remembers the window as it was at the
    first look; without its main loop it never hears of the page that came
    later (set_cache_mask NONE).
  - When the refresh holds a version back, make sure that nothing else
    brings it. Brave's recipe first said "or NixOS's, if that is newer", and
    so the very version that failed here would have come with the next
    NixOS.
  - The refresh asks for a new version with a made-up fingerprint, and Nix
    names the right one. A recipe that takes NixOS's own package when it has
    the same version must compare the fingerprint too. Else NixOS's fits,
    nothing is named, and the program stays old just when NixOS was quick.
    lostFingerprints in refresh.nix tries it.
  - A file that every Sona needs must still be there when its maker takes
    it back. One that is gone stops an installation, and the whole update of
    each computer that doesn't have it yet, Linda and the security fixes
    with it. So its address is a copy in sona-linux (tools/mirrors.conf),
    or has one behind it (urls of brave in sona.nix).
  - A recipe copies all of a program's files and leaves out what it knows
    it doesn't need. A list of files to copy is old at the next version.
  - A test with all of Sona in it (sonaTestRoot, or a NixOS machine) looks
    changed when anything in Sona changed. Whether a program is another
    one now, its packages say.
  - Two programs that go together fail together, and a program can fail
    for the fault of another. Try the ones that were put back once more
    at the end, and prove the version Sona has before the new one is
    blamed.
- "nix build -f FILE" of a set with lists in it, or with store paths as
  names, builds nothing and still ends with 0. Look for the results, or
  build the .drv files by name ("nix build /nix/store/X.drv^*").
- A Go or Rust program's fingerprint of its parts (vendorHash, cargoHash)
  must travel with its source. Typed in Sona, it is wrong the day the
  program changes its parts. Put it in program-versions.json, or read it
  from the program's own repository (sona-chat-modules.nix).
- Sona keeps a store of ready-built parts (ready-built.nix,
  ready-built.py, .github/workflows/ready-built.yml). Lessons from it:
  - Only free software may go in. ready-built.py has a list of words
    (NEVER) as a second lock. A part with one of these words in its name
    is left out, and so is everything that needs it. So a package with
    "claude" in its name inside Sona Manager's closure would push Sona
    Manager out of the store. That is why the Claude Code Window talks to
    the "claude" program instead of using a Python package with that name.
  - The list also catches what is free. Such names go into FREE beside it
    (codex-acp, which has no Codex in it). The job says "Left out:" and why;
    read those lines after you add something to sona.readyBuilt.
  - The license on a program's page is not all of it. Steam Audio is Apache
    2.0, but the library that Valve hands out has a part of Intel's in it
    (IPP) that is not free. So it stays out, and Sona MUD with it. Look for
    a THIRDPARTY file in what you pass on.
  - The secret signing key is only in GitHub's secrets. Never in the
    repository, never in a log.
  - "nix copy" refuses a part whose needs are not in the same store.
    ready-built.py first fetches the narinfo files of those needs, then
    copies with --no-recursive, and uploads nar files before narinfos.
  - When the store's server is down, Nix does not simply build the parts.
    It ends with an error, if it asked that store in the last seven days
    (we had long believed "slower, never broken"). So everything in Sona
    that builds asks the stores first and runs Nix without one that is
    down (nix_env in sona-tools/sona), never without cache.nixos.org.
  - An install disc only uses the store if it was built after the store
    was added. Old discs build everything.
- A timer that was missed fires the moment a laptop wakes up, some seconds
  before its Wi-Fi is back. network-online.target does not help: it was
  reached at the last start. The daily and the nightly update found no
  internet then, and waited for the next day, when it was the same again.
  So what a timer starts waits for the internet itself, before it takes
  the lock (update_by_timer in sona-tools/sona). What fails all the same
  leaves a file, and a half-hourly timer looks at that, also after the
  computer was switched off. Not with Restart= in the service: while
  systemd waits to start it again, each switch to a new NixOS says "the
  following units failed" and ends with 4.
- Nix gives a download five tries, all within a second or two. A Wi-Fi
  that drops for a moment ends an update that was at work for an hour. So
  everything that builds goes through run_nix, which waits for the
  connection and runs Nix again; what it has by then stays. It must know a
  lost connection by Nix's words, so checks/updates-connection-test.py has
  them. If Nix words them anew one day, only the waiting is lost.
- "Nothing new" and "I could not ask" look the same in Nix. When GitHub
  can't be reached, but Nix still knows its last answer, "nix flake update
  --refresh" only warns ("using cached version") and ends with 0. The lock
  file is as before, and Sona said "up to date" for days on a computer
  whose GitHub was blocked. old_answer in sona-tools/sona looks for these
  words. Test such things with the server really away (unshare -rn is
  enough for Nix), not with a stand-in that ends with 1.
- Take nothing away before the new one is there. The update of a community
  program removed the old one, and then built the new one: without the
  internet both were gone.
- Claude Code, Codex and the other agents are updated by the daily
  refresh. The agent windows (sona-claude, sona-codex, sona-antigravity)
  depend on their headless modes (flags and message shapes), and a change
  there breaks a window. For Codex a check notices it: the code of the
  Codex Window and the GPT Window, and Codex Access in a terminal, talk
  with the real Codex, without an account, with a make-believe model
  (checks/codex-real-test.py). The others have only stand-ins. When one of
  those windows stops working after an update, look there first.
- "It answered without an error" does not mean that it did what was asked.
  Codex says nothing about a field it does not know: with "approvalPolicy"
  misspelled it went on in a permission mode of its own choice, and the
  check was green. So look up each field in the program's own description
  of its language (codex app-server generate-json-schema), let it say
  which mode it is in, and compare. For its settings it has a strict way
  of reading (--strict-config). Then break the window on purpose, once for
  each promise the check makes, and see it fail.
- Test the command that a person types, as their computer has it. That
  check was handed Codex itself, and passed. But on a computer the command
  "codex" is Codex Access, which had taken NixOS's old Codex and would have
  gone on running it. So take the programs from the computer's own list
  (environment.systemPackages), and compare the version it says.
- A part of a test that is left out must say so. The part of that check
  that types into a terminal ran only with a variable set, and the check
  itself cleared all variables that begin with CODEX_. So it was never
  tried, and everything was "ok". Then break something, and see each part
  fail once.
- Do not put a newer program over NixOS's own in an overlay when other
  packages are built with it. Codex in the overlay made codex-acp, and all
  else that names it, another package at every new Codex: each computer
  would have built those for minutes, and one that fails would have stopped
  the update. Give the newer one a name of its own in sona.nix (codex.nix),
  and a helper that needs it a small wrapper that says where it is
  (codex-acp.nix).
- No file may change when Git checks it out. daily-updater had "eol=crlf"
  in its .gitattributes, so four files had other line endings in a
  checkout than inside Git. Nix keeps one fingerprint for each version,
  whichever way it reads it: after "nix build .#..." in a clean checkout,
  "git+file://...?rev=" of the same version stopped with "the contents
  have changed" or "NAR hash mismatch". The daily app list would not have
  gone out on a day when main and stable are the same version. Use
  "-text", and keep the file as it is used (checks/programs.sh looks).
- A maker can swap a download without a new version number. Google handed
  out another build of Antigravity 1.6.5 under the same number. Compare all
  that names the download (version and build, or the fingerprint), not only
  the version.
- A stand-in never changes. A test with one proves that two halves of
  Sona agree, not that Sona agrees with the real program. Codex marks a
  command it runs itself "unifiedExecStartup"; the stand-in said "agent",
  the window took every other word for the person, and so it was silent
  about Codex's commands while all its tests passed. Let the real program
  answer in at least one check, and test for the one word that means the
  person ("userShell"), not for the words that mean the program.
- A ready-made Linux program that speaks or listens may have ALSA built
  in, which looks for its settings in /usr. On NixOS it then finds no
  sound at all, and often says nothing about it. ALSA_CONFIG_PATH with a
  small file shows it the way to PipeWire (codex.nix;
  checks/codex-voice-test.py asks it for its devices beside a PipeWire of
  the test's own).
- GitHub's own checks take ten minutes or more and repeat what can be
  run locally. Run them locally on every pull request, also other
  people's, checked out in a worktree of your own.
- Weekly updates (December 2026): most computers follow the stable
  branch, which lags main by up to a week. Moving a computer from main
  to stable, or from daily to weekly, would take it back to an older
  Sona, with older NixOS parts. Sona Manager keeps the newer one instead
  (hold_back in sona-tools/sona). When it keeps an old flake.lock, the
  Sona node's "original" must name the new branch (ref "stable"), or Nix
  sees a lock that does not match flake.nix and fetches the older
  version anyway. The install disc's flake.lock (installer.nix) names
  stable for the same reason.
- A merge made with GitHub's own token (merge-approved-prs.yml, the
  daily refresh) starts no other workflow, not even one that listens for
  merged pull requests. ("gh workflow run" with that token does start
  one.) The weekly release therefore also looks every hour for an
  "urgent" pull request that is merged and not on stable.
- GitHub runs a timetable line when it can, not when it says: on
  December 23, 2026 the hourly line of the weekly release did not run
  once in six hours, and the every-15-minutes merge job ran twice in ten.
  So nothing may depend on one line alone. The weekly release also looks
  at each push to main (a merge by a person; seconds when there is
  nothing to do), and starts a Monday release that GitHub never started.
  To send an urgent fix at once: gh workflow run weekly-release.yml.
- Weekly updates must say what waits. A computer kept its newer Sona when
  it moved to weekly, so its check found nothing all week and people
  heard only "up to date" and thought updates had stopped. Sona now
  counts the What's new entries Daily updates have and this computer
  lacks (main's WHATS-NEW.txt from raw.githubusercontent.com, which does
  not use the API's hourly 60), says when Monday's release comes, and
  offers sona update early. A change that makes something quieter needs
  a sentence that is still said.
- GitHub's timetable (cron) is in UTC only. For 4 AM in Chicago all year
  the weekly release has two lines, 09:00 and 10:00 UTC on Monday, and
  goes on for the line that matches Chicago's offset that day (not the
  clock time now, because GitHub sometimes starts a job late).
- A test of "github:" inputs with the real Nix and no internet: a
  stand-in GitHub inside the virtual machine (checks/fake-github.py),
  with a certificate from a made-up authority the machine trusts, and
  /etc/hosts sending github.com and api.github.com to it. Nix asks
  api.github.com/repos/OWNER/REPO/commits/REF (it needs "sha" and
  "commit.tree.sha", and checks the tree), then downloads
  github.com/OWNER/REPO/archive/REV.tar.gz, whose file times become
  lastModified (git archive gives the commit's time).
- Sona and its programs moved from github.com/chasecichorz to the
  sona-linux organization on December 23, 2026. GitHub sends the old
  names on to the new ones (web pages, git, the API and Nix's
  github:chasecichorz/NAME), and that is what keeps older computers
  working. Never make a new repository with a moved repository's old
  name (chasecichorz/Sona, chasecichorz/postroom and the others): the
  new one takes the name, the redirect stops, and older computers fetch
  from the wrong place or nothing. Sona Manager reads the old address
  as the new one (sona_url in sona-tools/sona) and writes only the new
  one, never for the owner alone. In flake.lock, moving an input to its
  new owner means changing "owner" in "locked" and "original" only; the
  rev and narHash stay, because the content is the same.

- Daily app updates (December 2026) keep the apps' newer versions in
  /etc/nixos/sona-app-pins.json, not in flake.lock. In a computer's
  flake.lock the nodes of Sona's own inputs are worked out again from
  Sona's flake.lock each time Sona moves, so editing them there would be
  undone by the next core update; and nested overrides in the computer's
  flake.nix would have to be written into every flake.nix. Instead Sona's
  flake.nix reads the list (app-pins.nix) and fetches each app with
  builtins.fetchTree { type = "github"; owner; repo; rev; narHash; }. That
  is allowed in pure evaluation, because rev and narHash pin it exactly,
  and gives the same store path as the flake input would, so only the
  apps' own builds change. The list carries the time of the main commit
  it was made from and is passed over once the core is as new, so a
  weekly update never takes an app back and the list needs no cleaning.
- What a second pair of eyes found in those app updates, all on December
  25, 2026, before anyone was hurt by it:
  - A version that is kept while the list around it moves on (the app was
    open, or its update failed) needs a time of its own. Without one, an
    old version would one day be built by the recipe of a newer Sona, and
    if that failed, no update of Sona itself would go in either.
  - "Undo" of something that a timer did has to be remembered, or the
    timer does it again the next day.
  - A rebuild builds from the files, not from what runs. Someone who chose
    an older version in the boot menu, because the newest gave them
    trouble, would have been taken back to it by the app timer.
  - "Keep the three newest versions" kept no way back any more once the
    apps made a new version every day: all three had the same Sona.
  - A computer must never wait for something it does not have: only the
    apps that are installed there are spoken of, or rebuilt for.
  - What a new version was proven with is part of the proof. A new version
    built by main's new recipe says nothing about the weekly Sona's old
    recipe, so the publisher builds and starts each one with that too.
- Moving a source to a mirror changes nothing on any computer if the
  revs and hashes stay the same (December 23, 2026). A fixed-output
  download (fetchgit, fetchFromGitHub, fetchurl, fetchzip) is named only
  by its name and hash, and Nix leaves its address out of the
  fingerprints of everything built from it; a flake input's store path
  depends only on its narHash. So keep the name: fetchgit names its
  download after the last part of the address (".../I38" makes
  "I38-cea346f"), so the mirror of git.stormux.org/storm/I38 is
  sona-linux/I38, not i38. In flake.lock, change owner and repo in both
  "locked" and "original" and leave rev and narHash; "nix flake lock"
  then changes nothing. Prove it with nix-diff of the system before and
  after: only Sona's own source should differ. To prove the mirror has
  the right files, fetch from it with substitutes off
  (nix build --rebuild --option substitute false ...src), because a copy
  already in the store is never fetched again.
- A mirror only moves when tools/sync-mirrors.sh runs: twice a day, by a
  timer on Chase's computer (sona-mirror-sync.timer). The daily version
  refresh (refresh-versions.yml) reads the mirrors, so if the sync stops,
  Linda and the other mirrored programs stop getting newer, without any
  error. If a refresh finds nothing new for weeks, look at that timer, or
  run the sync by hand.
- What stands between a new version and the computers must be about those
  computers. The check of the installer stood before every daily refresh,
  before the daily app list and before the weekly release. A new Calamares,
  which only the install disc has in it, would have kept NixOS's security
  fixes from everybody until somebody had mended Sona's changes to it. Such
  a check is told (an issue, and a job that fails, so that GitHub sends an
  email), and holds back nothing.
- It must not hang on luck either. In one evening (December 25, 2026) three
  tests failed once each while other work kept the computer busy, and none
  of them because of the change that was checked. The shell's took a
  silence of 80 milliseconds for the end of the answer, the dictation's
  stopped the recording after a fixed time, and the microphone's played its
  sound before the recorder listened. On a Monday, one such failure would
  have kept the week's updates from most computers. So the weekly release and
  the daily app list try what fails a second time, as the daily refresh does.
  And a test waits until what it waits for is there, for a good while at
  most, and never for a fixed time. To find such tests:
  nix build -L --impure -f tools/busy-checks.nix runs them all while the
  computer is kept busy, and names each one that fails.
- Each way to install a program needs a way to update it. Sona Manager
  installed programs from Flathub, but those are in the person's home
  folder, where no update of the system comes, and nothing else updated
  them. They stayed as they were on the day they were installed. On Arch,
  Sona Manager said that Sona's apps update every day, and its package had
  no timer that did it. Nobody heard of either until somebody looked, on
  December 25, 2026: an old version makes no sound. So when you add a way
  to install, or write that something happens by itself, put an old one on
  a machine and see it move. And what must not update by itself, because
  nobody at Sona checks it (community programs, the AUR), needs a word that
  there is a newer one (waits_for_you in sona-tools/sona).
- A program whose words you read may speak the person's language. Flatpak
  says "Updating" on an English computer and "wird aktualisiert" on a
  German one, where Sona then found nothing in its words. LC_ALL=C.UTF-8
  makes it English. But look at what else the program takes from the
  language: Flatpak also chooses which translations to download, so
  LANGUAGE still has to name the person's (flatpak_env in sona-tools/sona).
- An update changes the services that run updates. Sona's nightly update
  runs in a service that names Sona Manager, so nearly every update has a
  new version of it, and the switch to the new system stopped the old one,
  with the update inside it, and started it again. A service that waits
  for an update to be done is "at work" for systemd too: the switch
  started it again and waited for it, while it waited for the switch. So
  every service here that changes the system, or waits its turn to do so,
  says restartIfChanged = false, as NixOS's own nightly upgrade does. No
  test had a real switch, so nobody saw it. checks/app-updates-vm-test.py
  has one now: a specialisation is a second system version that is there
  from the start, and its switch-to-configuration is the real one.
- A part of Sona Manager that runs by itself on NixOS does not run on Arch
  because it is in the program. "sona notify" asks about updates at login.
  On Arch it was not in the list of commands that work there
  (ArchBackend.commands), no package started it, and its first lines ended
  it, because it looked for a flake.nix. So nobody on Arch heard that there
  were updates. Three places, and each one alone keeps it silent. When you
  add such a part, look at all three, and start it once in the Arch
  container.
- "starting full system upgrade" in /var/log/pacman.log does not say that
  an upgrade was done. pacman writes it before it looks for conflicts and
  asks whether to go on, so one that failed, or was answered with no, has
  it too. Only "transaction completed" after it says so
  (last_full_update in sona_arch.py).
- A program that has shown a window is known to the accessibility bus from
  then on. If it then only sleeps, it no longer answers there, and a
  screen reader that asks it something waits. "Disabling unresponsive app"
  from at-spi2-registryd names it. The same while it does something that
  takes long, such as asking the internet. So do that beside GLib's main
  loop (answering and rest in sona-tools/sona; work in Sona Manager's
  window).
- Two things that Sona says at the same moment are one thing said. At login
  the notice about updated apps came in the same second as the window with
  what is new, on Arch each time. The screen reader read the window, nobody
  heard the notice, and a notice is given once. The log said that it was
  given; only the recording showed that it could not be heard. So a thing
  that comes by itself waits until the one before it is closed.
- Look inside a big download that "only changes when its contents do".
  Open World's sounds were a fetchgit of the folder sounds, with
  sparseCheckout = [ "sounds" ]. That is Git's "cone mode", which always
  adds the files next to the folder too: here the game's code. So each
  change of the code was a new 2 GB download for every computer. In nine
  days ten copies, 18 GB, filled the server, while the sounds that had
  really changed were 42 MB. Use nonConeMode = true with a pattern that
  starts with "/", cut a big download into pieces, and let the build look
  at what is in each (open-world.nix). "ls" of the store path shows it at
  once.
- Git without the files (fetch --filter=blob:none) can still download
  them all by itself: to find renamed files, it compares what is in them.
  Say --no-renames with git log, diff and diff-tree. To ask which files a
  sparse checkout would hold, without a checkout: git sparse-checkout
  check-rules --no-cone --rules-file FILE.
- Taking a part out of the store of ready-built parts is safe if it can be
  built or fetched from elsewhere: Nix finds it gone (also when it still
  remembers it from before), and builds it. Tried on December 25, 2026,
  with the part itself and with a part that needs it. The game downloads
  (sonalinux.com/games) have no other source: a missing one stops the
  update or the installation. Before one goes, look which version the
  install disc and the last weeks of stable ask for.

## 9. Install discs and releases

- Two discs: the big one (nix build .#sona-iso, about 7.5 GB, with the
  graphical installer) and the network installer (nix build
  .#sona-netinst-iso, text only, Fenrir talking, kept under 2 GB). A CD is
  impossible: the Linux firmware alone is about 880 MB.
- The network installer builds a lot on the computer: about ten minutes on
  a 12-core desktop, perhaps an hour on an old laptop. The ready-built
  store cut a test install from 8.5 to 5.5 minutes.
- The voice chosen in the network installer is not carried into the
  installed system.
- The regular discs can't start with Secure Boot on. The one that can is
  .#sona-secure-boot-iso ("Secure Boot", at the end of this section). The
  Windows installer starts the regular disc, so it only detects Secure
  Boot and explains how to turn it off.
- The Windows side (github.com/sona-linux/sona-linux-installer) needs
  a network installer built from a branch that has its support in it.
  A published disc older than that cannot be used by it.
- Uploading discs is only done when the owner asks. When it is: one
  upload at a time, the network installer first and the big disc last,
  so that the download site's "latest" stays the big disc. GitHub cannot
  hold the discs (2 GB limit on release files). The website's two
  download buttons name the release's files and must be changed at each
  release (website/index.html).
- Before anyone uploads, start the disc hidden (section 5) and listen to
  it: both discs must talk.
- An installation works a whole system out before it builds anything.
  Whatever that working out downloads, every installation needs, and
  Nix does not take it from the disc. Linda's own eSpeak NG got its
  sources with builtins.fetchTree, which downloads from GitHub while
  the system is worked out. So every installation stopped with "unable
  to download https://github.com/nvaccess/espeak-ng/archive/..." when
  GitHub could not be reached, Minimal Sona and Full Sona alike, though
  the disc carried the eSpeak NG built from that source. Nobody saw it
  in a test, because every test had GitHub. linda-package.nix reads
  Linda's recipe with that fetch replaced by one Nix makes only when
  eSpeak NG is built, and the check linda-sources fails if it stops
  fitting Linda. Flake inputs are not the problem: the disc carries them,
  and Nix does take those from the disc.
- The installer's own pages (Calamares) are changed by
  installer/calamares-spoken.patch; its first lines say how to change it.
  installer/patch-calamares.py changes the words, the settings and the
  part that installs NixOS. No new disc is needed to hear a change, which
  takes two minutes instead of twenty: start any Sona disc in a hidden
  machine (section 5), build
  .#nixosConfigurations.sona-iso.pkgs.calamares-nixos, bring it into the
  machine (nix copy, or a web server on this computer), and put its
  bin/calamares over the disc's with "mount --bind".
- Listen to an installation that fails, and to the second try after it,
  not only to one that works. A stand-in for sona-nixos-install that
  prints a few lines and ends with 1 is enough. The disk stayed mounted
  after a failure, so the second time only "Manual partitioning" was
  offered, without a word why; and what the window showed as the reason
  was a page of download addresses. Do it with an encrypted disk too.
- A window that closes does not end what it started. After Cancel,
  nixos-install and Nix would have gone on writing to the disk, which the
  next try then erases under them. sona-nixos-install.py sees that nobody
  reads its words any more, or that it is told to stop, and ends all that
  it started. Test it by closing the window in the middle, and look at what
  still runs. In every part of the middle: the first version stopped
  nixos-install, but not the clearing up between two tries.
- Read the whole plan before a disk is touched, not only the part that the
  page shows. With two disks, a partition deleted by hand on the second one
  stayed in the plan of "Erase disk" for the first; the page showed the
  first disk only. Calamares cleared the plan of the chosen disk, and
  nobody had tried two. So a test of the disk page has two disks and
  changes its mind, and compares the plan for all of them.
- And test rules, not examples. Three rounds of walking through that page
  by hand each found a fault that the round before had not: two start-up
  partitions after Back and another choice, the boot loader on a memory card
  of a computer without UEFI, "/" on two disks. Then a program pressed the
  page's buttons by chance, two hundred times in each walk, and held each
  plan against a few rules: every place ("/", "/boot") is there once, no
  other disk is touched, the start-up partition and the boot loader are
  where the page says, and after Back the page still shows the same. It
  found all of them in about a minute, on made-up disks, with and without
  UEFI. Run it on the old program too: rules that find nothing there are
  worth nothing.
- Start the new computer without the install disc, and with the disks in
  another order, and then do what an update does. Without UEFI the installer
  wrote "/dev/sdb" into the settings as the boot loader's disk. The computer
  started, updates worked, and the first one with another GRUB would have
  failed, because the disk was /dev/sda without the USB stick. Try it with
  NIXOS_INSTALL_BOOTLOADER=1 /run/current-system/bin/switch-to-configuration
  boot. Names under /dev/disk/by-id stay (a disk of QEMU's has one only when
  it gets a serial number).
- When you are done with a page, look at what else it offers. Calamares'
  buttons for volume groups were never tried by anybody: a new group whose
  name came before the disks' names closed the installer.
- What a person types ends up in a Nix file. A name such as Ann "Annie" Lee
  or Family: Smith ended the installation, when the disk was erased
  already. Let the real Nix read back a dozen odd names
  (checks/installer-speech-test.py).
- How far an installation is: count bytes, not packages. The bar stood at
  90 percent for seven of ten minutes, because the many small packages
  came first. Nix says how many bytes it expects and has
  (--log-format internal-json; class Nix in sona-nixos-install.py).
- A disc gets old. A computer installed from a disc of three weeks ago got
  three weeks old programs, and its first update fetched nearly all of
  them again. So the disc runs installer/sona-nixos-install.py in place of
  nixos-install. It locks the newest commit of "stable" into the new
  computer's flake.lock, puts the app-pins list beside it, and falls back
  to what the disc has. Two things it had to get right: "nix flake lock
  --override-input sona github:.../COMMIT" changes only "locked" and
  leaves "original" (the branch), so later updates still follow the
  branch; and GitHub's API allows only 60 questions an hour for a whole
  address, so it asks the address git asks (info/refs), which has no such
  limit.
- A test disc is as new as your last commit, so it never finds a newer
  Sona. To test that, build the disc from a commit with an old date
  (GIT_COMMITTER_DATE), in a worktree of its own.
- The installer's log can stand still for many minutes: on a slow disk, or
  at the end, when the start menu is written. Whoever can't see the bar
  hears nothing, and thinks the computer has stopped. Anything that takes
  longer than a minute must say so every minute, and must notice when what
  it waits for is gone (sona-install-speech.py: is the log still open in
  another program?). Otherwise it goes on saying "still working" about a
  program that crashed.
- To find such a download: work the system out as the administrator with
  an empty download cache, and look for "unpacking ... into the Git
  cache". Nothing should be unpacked:
  sudo env XDG_CACHE_HOME=/tmp/empty nix eval --raw
  /etc/nixos#nixosConfigurations.sona.config.system.build.toplevel.drvPath
- A real installation from a disc, hidden, in about ten minutes:
  tools/test-install-disc.py DISC.iso full nogithub
  (its first lines say how to run it). It installs Minimal Sona or Full
  Sona as the installer does, with the internet working, with GitHub cut
  off, with Sona's own server gone, with a network that drops again and
  again, or with no network card. Run it with "nogithub", "nosona" and
  "drops" before a disc is uploaded, and when the installer or what an
  installation needs changes.
  The big disc's Minimal Sona choice was merged without one installation
  of it; this is the test that was missing. For the big disc run it with
  "full nonet" and "full deadnet", and go through the window too, with no
  network: its Wi-Fi window had no way on without a connection, and the
  installer asked for one as well.
- "Installing Full Sona from the big disc needs no internet" stood on the
  website for a week, and was not true until December 26, 2026. Nix takes
  parts from nowhere when the computer has no address, not even from the
  disc, unless it is told to ("--option substitute true"). And a part of
  every system is made on the new computer, out of compilers and "-dev"
  parts that no running system has (offline-install.nix finds them).
- That test was run, and it said "installed". It asked bash's PIPESTATUS
  in a zsh, where it is empty, so every installation counted as a good
  one. Its other lines told the truth, and were read over: installed in 0
  minutes, 0.5 GB of the new disk. So: let a test look at what was made,
  and not at an exit status alone; see it fail once, on purpose; and when
  a number can't be right, stop there.
- With that mended the test installed Sona without the internet, and the
  installer's window still could not. The test wrote the new computer's
  settings itself, as a copy of what the installer writes, and the copy
  lacked one line: "programs.firefox.enable". It had lacked others before
  (December 20). A copy of what a program does tests the copy. Now the
  test, and the list of what the big disc carries, run the installer's own
  code (installer/without-window.py). And going through the window once
  belongs to it still: that is how this was found.
- Test what people do. "nogithub" was the test before each upload, but
  with Minimal Sona, which the installer had stopped offering. With Full
  Sona it failed (December 26, 2026): Steam Audio, Codex and RS Games come
  from GitHub, and the disc may not carry them. Five other servers can end
  an installation in the same way (Google's, Ubuntu's, BearWare's and
  more). Now such a program is left out, by name (sona-programs.json).
- Nix does not wait for the internet. It tries a file five times, all in
  about one second, and then the installation is over; what a Wi-Fi does
  when it drops for a moment. What it has by then stays, so
  sona-nixos-install.py waits until cache.nixos.org answers, and runs it
  again. Worse is the store's very first answer (nix-cache-info): without
  it Nix goes on without that store and builds everything from its
  sources, beginning with a compiler for the compiler: 621 builds for
  "hello". So the installer stops Nix at the warning "unable to download
  '.../nix-cache-info'" that has no "retrying" in it. To see all this in
  seconds: "nix copy" a small package to file:///tmp/x, serve that folder
  with a few lines of Python that can refuse to answer, and build the
  package with --store /tmp/y --substituters http://127.0.0.1:PORT.
- A store that answered before, and is down now, ends every work of Nix
  that needs a part which the other stores don't have, even when the part
  could be made here: "error: unable to download '.../x.narinfo'". Nix
  keeps a store's first answer for seven days, and then takes for granted
  that it is there. Only a store that it never asked is passed over with a
  warning, so a test with a new, empty cache shows the wrong thing. When
  Sona's own server is silent for three minutes, the installer leaves it
  out ("substituters" in NIX_CONFIG), and Nix makes the parts itself.
- Making them needs memory. Nix makes as many parts at once as there are
  cores, each with as many processes, and "nix build" of a whole system
  holds 4 GB meanwhile. With 6 GB of memory the kernel ended Nix (exit
  status 137), and the installation with it. Now it makes only as much at
  the same time as fits (less_at_once), and when the memory is full all
  the same, it goes on where it was: what is made by then is kept.
- The big disc takes 7 GB of memory to work out, for the computers in
  offline-install.nix, and "nix build" keeps it until the disc is packed.
  Work it out first, and build the recipe that comes out:
  nix build "$(nix eval --raw .#packages.x86_64-linux.sona-mega-iso.drvPath)^*"


### Secure Boot (secure-boot/)

- What it is: Sona with Ubuntu's shim, GRUB and kernel, as Microsoft and
  Canonical signed them. Nobody else has their keys, and nobody needs
  them. ubuntu.nix says who signed what, live.nix is the disc,
  installed.nix and install-loader.py are the installed computer, and
  refresh.py brings newer versions. LOG.md says how each was tried.
- A newer shim is worse. PCs from before 2023 know only Microsoft's key of
  2011, and Microsoft signs new ones with that of 2023. Of two signatures,
  older firmware looks only at the first. So ubuntu.nix and refresh.py
  refuse a shim whose first signature is not of the key of 2011. That this
  key ran out in June 2026 does no harm: firmware doesn't look at the date.
- "sbverify --cert WHO FILE" passes a file that somebody else has signed,
  when the signature has its own chain of certificates with it. signed-by
  (ubuntu.nix) looks at who stands at the end. Let such a check say no
  once, on purpose, in the same build.
- A kernel that is not one of NixOS's own must say what it can
  (passthru.features, such as ia32Emulation), or Nix refuses to work the
  system out. The first test installed Minimal Sona, which has no 32 bit
  programs, and passed. Full Sona, which is what the installer installs,
  could not be installed at all.
- Give a hidden PC the keys that a real one of its age has. The settings
  that come with QEMU's firmware have the new keys too. machine.py makes
  its own (virt-fw-vars): "2014", "updated" and "2023".
- Firmware finds a disc in two ways: by the partition table (a USB stick)
  or by the CD's start record (El Torito). test-live.py tries each without
  the other. To take the record away, change only its name, "EL TORITO
  SPECIFICATION": without that whole sector GRUB can't read the disc.
- One time in twenty QEMU's UEFI firmware stands still for a minute before
  it reads anything. Count the time from "BdsDxe: loading" on the serial
  line (wait_for_firmware in machine.py). A few starts in a hundred then fail
  to read, too: "Failed to read header: Unsupported", "Device Error", or no
  word at all. That is not the disc: a bare stick with only Ubuntu's shim and
  GRUB does the same. (Compare with such a stick before you look for a fault in
  the disc, or say that it is QEMU's.) After standing still it can also have
  lost "Sona" from its list of systems; the start files in EFI/BOOT start it
  then. (Seen in 5 of 48 restarts, each time after standing still.)
- QEMU leaves the silence out of a recording when the computer is busy, so two
  beeps can sound like one. Measure how long it beeps in all.
- GRUB reads ext4 without its journal. What was written a moment ago may be
  only in there, so "sync" comes before the menu that names it. Otherwise a
  power cut leaves a menu whose files GRUB can't find.
  checks/secure-boot-menu-test.py cuts the power after every step.
- While Sona is being installed, the new system has no udev, and "lsblk"
  has no partition numbers then. Sona never got onto the firmware's list of
  systems, and nothing said so. On an empty disk it started all the same;
  next to Windows, the computer would have gone on starting Windows.
  "blkid -p" reads the disk itself. So test with a second system there.
- "bootctl update", which NixOS runs, stops when systemd-boot is not on the
  start partition. After another boot menu, NIXOS_INSTALL_BOOTLOADER=1 puts
  it there anew. That first takes over how the computer starts, and only then
  copies the kernels of all versions. If they don't fit, it ends there, with a
  computer that starts an old version or nothing. So Sona puts its own menu
  back then (install-loader.py --stay).
- nixos-rebuild makes a new system the newest version before the boot menu is
  written. When that fails (exit status 1), "nothing was changed" isn't true
  yet: the newest version is one that never ran, and Clean Up, which could
  make room on a full start partition, refuses to work. back_to_version in
  sona-tools/sona goes back to the version before, and removes the new one.
  "nix-env --rollback" is not that: it goes to the next lower number, which
  can be another one that never ran.
- Before a boot loader is taken away, ask whose it is. systemd-boot can be
  another Linux's, though it has no entries on the start partition: they can
  be on a partition of their own (its kind is XBOOTLDR).
- A start partition is full at some size that nobody thought of. The test of
  the menu gives its made-up partition a size, and writing past the end fails.
  Give the old versions their real size too: with tiny ones "enough room" was
  always there, and the test hid that a menu without any version came first.
- Before the old way to start goes, ask what starts the new one. The firmware
  may refuse an entry for its list (its memory is full), or have no list, and
  the place where it looks by itself may be Windows's.
- A computer whose firmware demands a setting must not lose it. Look for
  every way to lose it: Settings, Reset This Computer, Restore My Setup,
  Undo, a rollback by hand, the fix for another thing. Here each of them
  needed something.
- The start partition's EFI/BOOT is what firmware starts when it has lost its
  list. A real Ubuntu has the same shim there, byte for byte, as Sona. What
  tells them apart is beside it: fbx64.efi, which shim starts before GRUB, and
  which lists every system with a BOOTX64.CSV again.
- Whether Linux refuses drivers from elsewhere is in
  /sys/kernel/security/lockdown. Secure Boot alone doesn't say so: Ubuntu's
  kernel refuses them then, Arch's doesn't.
- Ubuntu hands an update out to a part of its computers first
  ("Phased-Update-Percentage" in its lists). As long as it does, the version
  before that one is on no list at all, only the very first is.
- Two lists tell a PC which start files to refuse: the firmware's (dbx), and
  shim's (SbatLevel), which goes by generations: "strings" shows a file's own
  in its section .sbat, such as grub,5. shim's lists are in its repository
  (SbatLevel_Variable.txt), and "virt-fw-vars --set-sbat-level FILE" gives one
  to a pretend PC. On December 26, 2026 Ubuntu's GRUB started with all lists
  up to that of May 2025, and not with the newer ones (grub,6 and grub,7),
  which shim 17 brings. All of Ubuntu's releases have that same GRUB.
- What is unpacked from another system's package needs a fingerprint of its
  own (outputHash in ubuntu.nix), not only the package. Without it, each
  update of NixOS unpacked the same kernel again, and downloaded its 190 MB
  for that, because the package had been cleaned away.

## 10. Wine and Windows games

- Linda has its own Wine bridge. Sona's "sona game add" sets a game up
  with "linda --setup-wine" in a prefix of its own.
- NixOS's Wine has no Mono and no Gecko. Without them, wineboot hangs on
  Mono's installer window, which a screen reader user cannot see. sona.nix
  links them into /usr/share/wine.
- Games that speak through accessible_output2 crash on Wine's own
  incomplete SAPI. Sona removes HKEY_CLASSES_ROOT\SAPI.SpVoice in that
  game's prefix (sona-tools/sona, SAPI_KEYS).
- Removing SAPI.SpVoice is not enough when a game asks for the voice by
  its CLSID. Raw Life (FILTALK) does, then calls
  ISpVoice::GetOutputStream, which Wine has never written (a stub up to
  12.0-rc3). It gets no stream, uses it anyway and quits with "system
  exception". Switching off Wine's sapi.dll for the game
  ("overrides": {"sapi": "d"} in sona-game.json) fixes it. Find such a
  crash with WINEDEBUG=+seh,+sapi: the last sapi line before the access
  violation names the call.
- winetricks hangs on "wineserver -w", because Linda's bridge keeps the
  prefix alive. "winetricks speechsdk" refuses 64-bit prefixes.
- To stop a game, use "wineserver -k" with WINEPREFIX set. Never pkill
  the game's name: the pattern matches your own shell too.


## 11. Notes on single programs

- Sona Media Center is one Python file
  (sona-media-center in its own repository). It imports GTK only inside its
  window code, so a check file can import it as a module with plain
  python3. Keep it so. Each online source has a check file in checks/
  that runs against a stand-in website on 127.0.0.1 inside the test
  (checks/audiovault-test.py shows the pattern). Every message goes
  through self.say, so it is logged and spoken.
- SonoBus (sona-linux/sonobus and sonobus-window): a person's volume is
  applied twice on its way out, so -6 dB is heard 12 dB quieter, as in
  SonoBus's own window (heard_gain_db). A person's pan follows their own
  layout when they change between mono and stereo, again as in SonoBus's
  window. SonoBus remembered each person's settings only for people who
  had left; a headless SonoBus now also keeps them for those still there
  when it quits (commitAllPeerCaches). "Reset Dropped" resets only the
  dropped packets, so the control socket counts the received ones from
  the reset itself (packet_loss_percent).
- Many helpers changing one big file at once: give each helper one place
  for its new code and let it touch shared lines one line each. Keep
  README.txt and WHATS-NEW.txt out of their hands; the one who merges
  writes those. The merges then stay easy.
- The desktop's keys are run by sxhkd, which keeps each key where its
  letter was on the layout it started with. sona-session starts it again
  when the layout changes (ReloadKeys). Keep that if you touch keys.
- sxhkd is not handed /etc/sona/keys and ~/.config/sona/keys side by side
  any more: with the same key in both, which one wins is sxhkd's affair.
  sona-session writes what they come to together (sona_keys.merged, the
  person's key winning) into XDG_RUNTIME_DIR/sona-keys and starts sxhkd
  on that. Sona Manager's Keyboard Shortcuts page writes only the
  person's file, and asks for ReloadKeys after a change. checks/keys-test.py
  tests the files.
- A key that sxhkd holds never reaches a window, so a window that asks
  "press the new key" cannot see Control+Alt+T while sxhkd runs. The page
  asks the session to let go of the keys (PauseKeys true) while it asks,
  and to take them back after (PauseKeys false); the session takes them
  back by itself after two minutes in case the window never says so.
- sxhkd loses a SIGTERM in its first 25 thousandths of a second: it sets
  "running" only after it has taken its keys, and that overwrites the
  order to stop. PauseKeys false starts it and ReloadKeys stops it that
  quickly, so it went on with the old list. sona-session tells it again
  until it is gone (stop_part). A program that starts and stops others
  should check that they really went.
- sona-super-tap (a tap of Super opens the Main Menu) replaced xcape,
  which lost taps. With --mate-menu (in MATE) it sends MATE's panel the
  same message Marco sends for Alt+F1. Check a change to it with
  sona-desktop-keys-test.
- Caja draws its own Desktop (a window of class desktop_window) only when
  the desktop is MATE (it looks at XDG_CURRENT_DESKTOP), so on the Sona
  desktop it opens folders without covering sona-desktop's list. The
  menu's Places and the folder handler pass --no-desktop as well. The
  vm-test and the desktop keys test check that no desktop_window appears.
- I38's setup (i38.sh), at a first log in to i3, finds the first screen
  reader on the computer (Cthulhu or Orca) and writes a startup entry for
  it into ~/.config/autostart with dex -c. Every desktop reads that
  folder, so Orca then started beside Linda everywhere. sona-i3-session
  takes that entry away again (checks/i3-session-test.py); the screen
  reader is sona-reader's to start.
- MATE, when it is chosen: its media-keys "power" key is Control+Alt+Delete
  and opens a shut down question that powers off by itself after 60
  seconds (Sona sets it to nothing); MATE ignores Logout while it is
  still starting; a MATE log out restarts the person's PipeWire and
  D-Bus; Marco's process is plainly "marco"; and gsettings in an "su"
  shell says "No schemas installed", so tests read with dconf.
- sona-keyring sends the keyring program a harmless Ping first and tries
  again if it goes away, because gnome-keyring-daemon once aborted at
  login when the first real call came too early.
- Never open a window from an early-phase startup entry
  (X-Sona-Autostart-Phase=Initialization). Those run before the window
  manager and the screen reader, and the session waits for them, so the
  window is never heard and never answered. Until December 22, 2026
  sona-keyring asked its keyring question there, and every automatic
  login began with a silent wait. Ask from a normal startup entry
  instead, a little later, with bring_forward.
- Sona Assist is the part where a mistake is a security problem. Read
  every change to assist/ line by line. The relay's part only takes effect
  when its owner runs server-setup on the relay; never run it yourself.
- Sona Studio's engine test (nix build .#checks.x86_64-linux.studio)
  builds the sound engine, so it is not one of the quick checks. Run it
  for any change to sona-studio.

- nmcli trims spaces and tabs from both ends of every line its editor
  ("nmcli connection edit") is given, so a Wi-Fi password that starts or
  ends with a space was saved wrong by the installer. A passwd-file
  ("nmcli connection up ... passwd-file FILE") trims too, but keeps
  escaped letters: write each space, tab and backslash as a backslash and
  three octal digits (\040, \011, \134). installer/sona-start-installer.py
  does this in a 0600 file it removes afterwards (passwd_file_text), and
  checks/installer-wifi-test.py's stand-in nmcli trims as the real one
  does. Never put a password on a command line: every program can read it.
- Gemini CLI 0.47, asked over the Agent Client Protocol to load a
  conversation (session/load), first starts that conversation's record
  afresh and then looks for it. The conversation is lost, and it answers
  "No previous sessions found for this project." The Gemini Window
  (sona-gemini) never asks it to: a conversation still open in the
  running gemini goes on as it is, and any other is carried on in a new
  one, with what was said in it (read from Gemini CLI's own record under
  ~/.gemini/tmp) given with the first message. checks/acp-windows-test.py
  checks that session/load is never sent. Try it again when Gemini CLI is
  updated, and keep the check until it is fixed.
- codex-acp does not use OPENAI_BASE_URL. A test that set it to a
  stand-in server sent a request to OpenAI's real server instead, with a
  made-up key. Point Codex at a stand-in with a model_provider in a
  private CODEX_HOME's config.toml, and run any test with a real agent
  program with no network at all: unshare --user --map-root-user --net,
  then "ip link set lo up" inside.
- An error from a program that speaks JSON-RPC may say only "Internal
  error", with what went wrong in its data (data.details). Gemini CLI's
  "Cannot enable privileged approval modes in an untrusted folder." came
  that way. Say both (error_words in sonaagent/acp.py).
- OpenCode with no xAI key answers a new conversation with "No models are
  available". The Grok Window takes that as "not signed in", so the
  person hears how to sign in, not an error.

- Sona Manager's Alt and a letter goes to the category with that
  underlined letter before GTK looks at anything else, the menu bar
  included (Alt+A Actions, Alt+B Backup, Alt+H Help). A new category, or a
  new mnemonic on a page, must use a letter that no category and no menu
  uses, or none at all. Feedback has none for that reason.
- A category that is not in the GROUPS list of Sona Manager has a page,
  but no line in the Categories list: All Software was reachable only by
  Alt+L from December 21 to 23, 2026. Add every new category to GROUPS.
  It also shared Alt+L with the Log, which lost it without a word (the
  category added first wins). checks/all-software-page-test.py and
  checks/software-categories-test.py now cover All Software.
- In nixpkgs, nine packages in ten are in pkgs/by-name, so the folder of
  a recipe says little about what kind of program it is. All Software's
  categories use, in this order, a menu entry's freedesktop Categories,
  the folder, Arch's package groups, and the words of the description
  (sona-tools/sona, software_category). Reading every recipe's folder,
  menu entries, main program and whether it uses GTK's or Qt's wrapper
  (sona-tools/software-categories.nix, with nix-instantiate --eval) takes
  about 6 seconds and 2.5 GB of memory; it is kept per nixpkgs in
  ~/.cache/sona-manager. It reads only attributes (meta, desktopItems'
  text, the names of nativeBuildInputs), never a package's outPath, so
  nothing is built or instantiated.
- Text people send in from Sona (the Feedback category) is posted on
  GitHub by a GitHub job, never by Sona's server, so the server holds no
  GitHub key. Anything that may be a password or personal detail stays
  private, and the phone message about it never holds its words: a
  notification can show on a locked phone.
- On Sona's own web server, the file in nginx's sites-enabled is a file
  of its own, not a link to sites-available, and the two differ. A setup
  script that edited sites-available changed nothing, and "nginx -t"
  passed anyway. Edit what nginx really reads (readlink -f on the
  sites-enabled file), and check the new address answers from outside.

- Sona Chat (Mumble) on Linux is one engine, sona-chat-engine, the same
  core as SonaChat.exe for Windows; the window (sona-barnard) only drives
  it over its control link, and scripts over its command pipe. Put new
  Mumble features in the engine's core (chasecichorz/sona-chat, core/),
  not in the window and not in terminal Barnard, so both platforms get
  them. The engine keeps Barnard's own settings file (~/.barnard.toml),
  so terminal Barnard and the window share it. In that file, keys are
  written as Barnard's key names (ctrl_t, alt_m, f9), not as "Ctrl+T": a
  key it does not know makes Barnard and the engine refuse to start.
- Sona Chat's tests run in tests/private.sh, which gives them a /tmp of
  their own. A test script or worktree under /tmp is not found inside
  ("No such file or directory"). Keep the checkout for those tests
  outside /tmp, for example under ~/.cache.
- Two Mumble clients with the same certificate are one person to the
  server: it throws one off for the other, both come back at once, and
  the server bans the address. Anything that opens a second client next
  to Sona Chat (voice help) connects with no certificate (sona-chat
  --private, or the engine's -certificate "").
- Postroom's "Tell me about new mail when Postroom is closed" starts
  `postroom --background` at login from an XDG autostart entry that
  Postroom writes in ~/.config/autostart, and removes when every switch
  is off; it is not a systemd user unit, which would start without the
  graphical session (or with linger, with nobody there). Its tests run
  the real background check against a real IMAP server on 127.0.0.1 with
  TLS, a stand-in notification service and private session and system
  buses (postroom's tests/test_background_service.py): a pattern for any
  program that talks to a mail or chat server. Python 3.14's imaplib
  keeps a SELECT's own "* N EXISTS" in untagged_responses (it uses get,
  not pop): clear it, or news looked for there is always "new".

## 12. Working with other AI helpers

- Codex in its sandbox can write only inside its worktree, and the
  worktree's .git is shared and outside it. It could not commit. A way
  that worked: it committed into a git bundle inside the worktree, and
  the lead fetched from it:
  git fetch WORKTREE/NAME.bundle refs/heads/BRANCH:refs/heads/BRANCH
  It also cannot run Nix or a display there, so its check files must be
  plain Python, and the lead runs the window tests afterwards.
- A helper's report is only as good as its tests. Read the commits
  yourself before pushing, above all for security (Assist) and for
  anything that runs at login. Run the tests again on the joined branch.
- A local model on a small graphics card does small, clear pieces well
  and big jobs badly. Give big jobs to a bigger model.
- Give each helper its own scratch folders, display number and log
  folder, written down in its brief, so two helpers never meet.
- Sona Manager (sona-tools/sona) puts /run/wrappers/bin and
  /run/current-system/sw/bin first on PATH when it starts. A stand-in
  nix or gh put first on PATH by a test is then bypassed, and the real
  one runs. Sona Community's tests hand stand-ins over by name instead
  (SONA_COMMUNITY_NIX, SONA_COMMUNITY_GH), and check that they are used.

Sona
====

Sona is a Linux system made by and for blind people. It talks from the
moment you log in, so you never need sighted help to use it, install it, or
fix it.

Sona is built on NixOS. Sona is not an official NixOS project; questions
about Sona go to the Sona people, not to NixOS.


Download
--------

Website: https://sonalinux.com
Download the ISO: https://sonalinux.com/sona.iso
Contact: support@sonalinux.com, or by phone: (832) 205-8101

Write the ISO to a USB stick of 16 GB or more (on Windows with Rufus, in
"DD Image mode", not "ISO Image mode"; balenaEtcher does not work at the
moment; on Mac or Linux with dd), start the computer from it, and Sona
talks straight away. See "Installing Sona" below.


What you get
------------

- The Sona desktop: Sona's own, made for the keyboard and a screen
  reader, with the Windows XP look. It has no panel and no icons to
  hunt for: the menu, the Desktop, notifications and the time are each
  one key away (see "The Sona desktop" below).
- Sound packs to choose from: Oxygen (the default), Sona's own five
  (Coffee House, Arcade, Orchestra, Woodland and Country; see
  https://github.com/sona-linux/sound-packs), Windows XP, Ocean, Yaru and freedesktop. Pick one in Sona Manager's Sound category, under Sound
  pack. The log in, log out and USB plug-in sounds follow your choice. To
  add your own pack, put a sound theme folder in ~/.local/share/sounds.
- For deaf and hard of hearing people, in the same Sound category: the
  window can flash when a program rings the bell, and a short notice can
  show what Sona's own sounds mean (log in and out, USB, power). Both are
  off unless switched on.
- Linda, the screen reader. Linda is NVDA made to run on Linux, with the
  openevv voice. It starts by itself when you log in. Sona is made for
  Linda: its own programs and keys are built around it. Orca, the GNOME
  screen reader, is there too for those who prefer it: Control+Alt+O
  starts Orca at once, and Control+Alt+N goes back to Linda. Which one
  starts when you log in is chosen in Sona Manager's Speech category,
  under Screen reader. If Orca ever fails to start from Control+Alt+O or
  Sona Manager, Linda starts in its place. Cthulhu, Storm Dragon's
  screen reader, is a third choice: add it in Sona Manager, Installed
  Programs, then choose it under Screen reader, or press Control+Alt+C.
  Its settings and add-ons (tentacles) are kept in
  ~/.local/share/cthulhu. In other desktops, such as
  GNOME, the screen reader that starts is the one their own settings say. Sona also watches the accessibility
  bus, which every screen reader listens through: if it stops, it is
  started again by itself, and so is your screen reader, and Sona says
  so aloud. On the
  text consoles (Control+Alt+F2 to F6) a third screen reader, Fenrir,
  talks, so there is speech even if the desktop doesn't start.
- Linda Remote, which Sona Assist uses when a Sona helper connects (see below).
- Braille displays over USB and Bluetooth, with Linda (BRLTTY; see
  "Braille displays" below).
- Dictation: press Alt+Shift+D, talk, and press Alt+Shift+D again. What
  you said is typed where you are. It runs on this computer; nothing you
  say is sent anywhere. It writes down while you talk, so the text comes
  soon after you stop, and it uses the graphics card when that is faster.
  With a fast graphics card it fetches a more accurate speech model once
  (about 550 MB). To keep the small one: Sona Manager, Speech,
  "Dictation's speech model", Small.
- Programs made for Sona: Sona Manager (everything about the computer,
  see below), the Sona Main Menu, Sona Media Center (radio, podcasts,
  YouTube, music, audiobooks, films and television with audio
  description from Audio Vault, free audiobooks from LibriVox, radio
  from all over the world, old time radio from the Internet Archive,
  Spotify with a Premium account, SiriusXM with your own subscription,
  your Bandcamp purchases in FLAC, recording the radio, and CDs; F1 in
  it lists every key), Talking Maps (weather, places
  nearby, directions and weather alerts), the Talking Clock (chimes,
  alarms and timers; it can say the time in a recorded voice from Steve's
  Talking Clock's packs, added in Sona Manager, Clock Sounds), Postroom (email, made for screen readers; it can
  tell you about new mail while it is closed, a switch for each account
  in its File, Edit Account), Virtual
  Cables, the Claude Code Window, the Codex Window and the Antigravity
  Window (the AI helpers Claude Code, Codex and Antigravity, each in a
  window, see below), and Sona Assist
  (help from a person, see below).
- More programs: Brave (web browser), Evolution (email, contacts and
  calendar), Thunderbird (email), Spotify, TeamTalk 5, Sona Chat
  (Mumble voice chat made for screen readers, with Sona's own server
  first in its list: Internet in the Main Menu, see "Sona Chat" below),
  RS Games
  (accessible online games, under Games in the menu), Elten (the
  EltenLink social network for blind people, Elten 3 for Linux, under
  Internet; not installed unless added: Sona Manager, All Software, or
  sona add elten; see "Elten" below), Tux Typing
  (talking) (Tux4Kids' typing game for children, with speech added by
  Sona, under Games; see "Tux Typing (talking)" below), BrailleBlaster
  (APH's braille transcription program, under Office; not installed
  unless added: Sona Manager, All Software, Office and study, or sona
  add brailleblaster), Google Voice (calls, texts
  and voicemail with a Google Voice number, in an app window of your
  web browser, Brave first; calls ring while it is open; not installed
  unless added: Sona Manager, All Software, Chat and calls, or sona add
  google-voice), the Gemini Window, the GPT
  Window and the Grok Window (Google's Gemini CLI, OpenAI's GPT through
  Codex, and xAI's Grok through OpenCode, each in a window like the
  Claude Code Window; each needs a paid key or account of its own; not
  installed unless added: Sona Manager, All Software, Made by the Sona
  team, or sona add gemini-cli, sona add gpt-window, sona add
  grok-window; see below), Retro voices (Devin Prater's
  Retro TTS Pack: SAM, Atari ST, BeSTspeech, TruVoice, Microsoft Sam,
  Mike, Mary, David, Zira and Mark, and Apple's Tiger, Leopard and Lion
  voices, for Linda's Speech Dispatcher choice, Orca and Fenrir; about
  1.3 GB, downloaded and set up on your computer; not installed unless
  added: Sona Manager, All Software, Speech and voices, or sona add
  retro-voices; to hear one, Sona Manager, Speech, Speech Dispatcher
  engine, Enter, then the arrow keys play a sample of each; in a
  terminal: retro-tts --engine lionspeech --text hello), DECtalk (the classic DECtalk
  voices, Perfect Paul, Beautiful Betty, Huge Harry, Frank, Dennis, Kit
  the Kid, Ursula, Rita and Wendy, for Linda's Speech Dispatcher choice,
  Orca and Fenrir; built from its source on your computer; not
  installed unless added: Sona Manager, All Software, Speech and voices,
  or sona add dectalk; to hear one, Sona Manager, Speech, Speech
  Dispatcher voice; in a terminal: dectalk-say betty hello), DECtalk PC (the DECtalk PC card of 1991,
  emulated, from Brandon Hennis's DECtalk PC1: sixteen releases of its
  software, 4.0 to 4.6, in US and British English, Spanish, Latin
  American Spanish and German, each a voice of its own for Linda's Speech
  Dispatcher choice, Orca and Fenrir, with Paul, Betty, Harry, Frank,
  Dennis, Kit, Ursula, Rita and Wendy; and a voice for Linda itself, in
  Linda's Voice settings, which starts speaking sooner; not installed
  unless added: in Sona Manager's All Software, under Speech and
  voices, or sona add dectalk-pc; its voices are in Speech Dispatcher at
  once, without logging out; to hear one, Sona Manager, Speech, Speech
  Dispatcher engine; in a terminal: spd-say -o dtpc1-46-us hello), Pocket TTS (Kyutai's small neural voice, which runs on the processor,
  as a voice for Linda itself: after the pocket-tts program is added in
  Sona Manager's All Software, Pocket TTS is in Linda's Select
  Synthesizer, Linda+Control+S, the next time Linda starts; choosing it
  takes about five seconds while the model loads, and the first time it
  downloads the model, about 400 MB; 27 voices, and Jason's voice, shared
  by its speaker; your own voices, from a recording of 15 to 30 seconds,
  go in the folder pocket-tts-voices in ~/.local/share, and need a free
  Hugging Face account for Kyutai's voice cloning model; it uses about
  1.1 GB of memory; on Sona for Arch it is not put in place by itself
  yet: the add-on's page, github.com/kb3icc/pockettts-linda, says how to
  install it there, and how to make your own voices), Sona MUD (an
  accessible Linux-native MUD and MOO client under Games, pre-loaded
  with twenty active blind-accessible MUDs and MOOs including
  Prometheus, Cosmic Rage, Alter Aeon, Miriani, Star Conquest, Starfall
  Frontier, ChatMUD, Procedural Realms, Dungeon, Erion, Materia Magica,
  Aardwolf, and more, with Valve Steam Audio 3D HRTF binaural sound for
  headphones, custom SOFA HRTF support, one-click automatic official
  soundpack setup via Control+G, automatic soundpack detection and
  online soundpack search for newly added MUDs via Control+F, and .zip
  or .exe soundpack importing. Starfall Frontier's soundpack comes from
  GitHub (jlvp1998/frontier-soundpack): Sona MUD offers to download it
  before you first connect, checks for a newer version each time you
  connect and downloads only what changed, and spupdate and spcheck in
  the game do the same. If a soundpack can't be downloaded, imported
  or updated, Sona MUD says why and offers to try again or to connect
  without sounds; a failed update keeps the sounds you had. In the
  command box Control+Left and Control+Right move by word as in any
  text box; the channel history is on Alt+Left and Alt+Right (which
  buffer) and Alt+Up and Alt+Down (older and newer messages), as in
  MUSHclient soundpacks; keys a soundpack sets for itself, such as
  walking on the number pad with Num Lock on, work too. Press F1
  inside Sona MUD for its keyboard shortcuts), an audio game by
  Josh (Open World, also under Games), Space Battles
  (an audio space combat game in 3D sound, played with a controller or
  the keyboard, under Games; F1 in the game says its keys), two
  programs by Carol (Purple Desserts, three games for all ages, under Games; Story Shelf,
  to write, read aloud and publish stories, poems and novels, under
  Office; see
  Carol's repositories at https://github.com/sona-groop), VLC, Wine (Windows
  programs talk with Linda), Steam, Syncthing, MATE Terminal and Terminator, the Onboard on-screen
  keyboard, the AI coding helpers Claude Code and Codex for the terminal,
  which read their replies aloud, CodeRabbit's code reviewer, and many command line tools (git,
  yt-dlp, sox, wormhole and more), and Magic Wormhole, Storm Dragon's window for
  sending a file to someone with a short code (from his I38 project).
- More of Storm Dragon's programs from I38: Notes, Password Manager,
  Reminders, AI Assistant, Create Desktop Shortcut and Record Sound as
  Video (see "Storm Dragon's programs from I38" below).
- From Storm Dragon's I38 too: Clipboard History (Super+V) and Game
  Controller Battery (see "Storm Dragon's programs from I38" below).
- From Storm Dragon's I38 too: Read Screen Text, on Super+O (see "Storm
  Dragon's programs from I38" below).
- Programs made by members of the Sona team, which come with Sona and can
  be removed if you don't want them (see "Programs made by the Sona
  team" under Sona Manager): by Josh, Sona Media Center, Talking Maps,
  Sona Jukebox, Open World and the Talking Clock's sound
  packs; by Carol Weeks, Sona Bluetooth Pairing, Story
  Shelf and Purple Desserts.
- Automatic login, so Linda can start talking straight away. If you turn
  it off, a login screen that talks by itself asks for your password (see
  "Logging in").
- A welcome window the first time you log in.
- The boot menu beeps when it appears, so you know the computer is about
  to start (on computers with a PC speaker or a sound chip that passes the
  beep on).
- Secure Boot can stay on: Sona can start with the files that Ubuntu and
  Microsoft have signed (see "Secure Boot").


Sona Kids
---------

Sona Kids is a safe, locked mode for a small, sighted child. A kids
account logs in to a full-screen grid of big, colourful tiles instead of
the normal desktop. Each tile opens one program you chose, full-screen;
closing the program comes back to the grid. There is no way from Sona Kids
to the terminal, a web browser, the file manager or anyone else's files,
and the child cannot quit to the normal desktop. It is made for the
touchpad and touchscreen.

The tiles Sona ships with are Learn and Play (GCompris), Draw (Tux Paint),
Stickers (KTuberling), Memory Match (Carol's Purple Desserts) and Music (a
simple offline player for songs in the child's Music folder).

To choose a child's tiles: Sona Manager, Family, select the child, then
"Choose the tiles for the selected account". Each line is a tile, in the
order Sona Kids shows them. Space or Enter turns the selected tile on or
off. "Add a program" adds one from the menu (programs that open in a
terminal can't be tiles, and a web browser is asked about first), Delete
takes off one you added, and "Move up" and "Move down" change the order.
"Put back Sona's tiles" goes back to the ones Sona ships with. Save keeps
them; Sona Kids shows them the next time it has the screen. You may be
asked for your password, as the list is in the child's home folder.

For people who use a terminal: the list is the child's own
~/.config/sona/kids-tiles.json, or /etc/sona/kids.json for the whole
computer, and each tile is a label, a command, and an icon and colour.
"sona kids tiles NAME" shows a child's list.

To make a kids account: Sona Manager, Family, "Make a new kids account".
Or, for an account that already exists, select it there and "Turn Sona
Kids on". The child's files (drawings, game progress) are kept, like any
account's. In a terminal:

  sona kids add conner "Conner" then a password
  sona kids on USERNAME        (or off)
  sona kids list
  sona kids tiles USERNAME     (save takes a list on its input, reset puts
                                back Sona's tiles)

Leaving Sona Kids needs a grown-up: press Control+Alt+Shift+Q, or press
and hold the top-left corner for two seconds, then type the parent's
password. Control+Alt+Shift+Q works everywhere, also inside a game that
fills the screen. A small window then offers to close the game that is
open (if one is), the settings (Sona Manager), the screen reader, or
logging out.

The screen reader is off in Sona Kids, because the child can see. A parent
can turn it on for a kids account (Sona Manager, Family, "Screen reader in
Sona Kids on or off"; in a terminal, sona kids reader USERNAME on), from
the grown-up window, or with Control+Alt+N at any time, so a blind parent
can use Sona Kids too.

There is also a dedicated "Sona Kids" image that boots straight into kids
mode. It is for people who build Sona themselves (in the Sona source
folder: nix build .#sona-kids-iso); a Family account in Sona Manager
does the same on any Sona computer.


Storm Dragon's programs from I38
--------------------------------

Storm Dragon makes I38, the accessible setup of the i3 desktop for
Stormux (https://git.stormux.org/storm/I38, GPL 3; Sona builds it from its
copy, github.com/sona-linux/I38). Sona has some of its
programs for everyone, whatever the desktop, in the Main Menu. They are
his, as they are in I38, and get newer with it.

- Magic Wormhole: send a file to someone, or receive one, with a short
  code.
- Notes: short notes, kept in .config/stormux/I38 in your home folder.
- Password Manager: your passwords in pass, the standard Unix password
  store (.password-store in your home folder), locked with your own
  GnuPG key. If you have no key yet: Sona Manager, Sign-in and Security,
  "Make a key for Password Manager". Type your name, your email address
  and a passphrase twice; it makes the key and sets Password Manager to
  use it, so Password Manager opens straight to your passwords. (With a
  key of your own already, Password Manager asks for it the first time:
  its email address or ID.) Copy password puts it on the clipboard for 45
  seconds. A window asks for the key's passphrase when it is needed. Keep
  the passphrase safe: without it the passwords can't be read.
- Reminders: reminders for one day and time, or every day, week or
  month, kept in the file .reminders in your home folder (for the remind
  program). When one is due it comes as a notification, which Sona says
  aloud. What tells you starts at login when you have reminders; Sona
  Manager, Startup, "Reminders" switches it off.
- AI Assistant: ask Claude Code, Codex or Ollama (a local AI on your own
  computer) a question, or about the screen, a picture or a file. It
  uses your own sign-in to Claude Code or Codex (sign in once with the
  Sign in button of the Claude Code Window or the Codex Window); Sona has
  no account of its own for it.
  Choose which in its Settings tab.
- Create Desktop Shortcut: a shortcut on the Desktop (Super+D) to a web
  page, a file, a folder, a program or a Windows program in Wine.
- Record Sound as Video: start it from the menu and, after a count of
  three, it records what the computer plays together with your
  microphone. Start it again to stop: it makes a video of the sound,
  with Stormux pictures, in your Videos folder, for sites such as
  YouTube.
- Clipboard History: Super+V (see "Keys worth knowing").
- Game Controller Battery: says the battery of a PlayStation controller
  (DualShock 4 or DualSense), over USB or Bluetooth. To hear it by
  itself every ten minutes when it has changed, and when it is low or
  full, switch on "Game Controller Battery" in Sona Manager, Startup; it
  is off until then, and says nothing while no controller is connected.
- Read Screen Text: Super+O and Super+Shift+O (see "Keys worth
  knowing").

Keys worth knowing
------------------

These work anywhere on the desktop.

- Super (the Windows key), tapped and let go, or Super+Space: the Sona
  Main Menu.
- Control+Alt+N: start Linda, or start it again if it has stopped
  talking. If Orca or Cthulhu is running, it quits first, so only one
  talks.
- Control+Alt+O: start Orca, or start it again. If Linda is running, it
  quits first. If Orca doesn't come up, Linda starts and says so. Neither
  key changes which screen reader starts when you log in: that is chosen
  in Sona Manager, Speech, Screen reader.
- Control+Alt+C: start Cthulhu the same way, when it is installed
  (Sona Manager, Installed Programs). If it doesn't come up, Linda starts
  and says so.
- Control+Alt+S: go to the next sound output and say its name through it.
  Press it until you hear speech.
- Control+Alt+H: get help from a person (Sona Manager's Get Support).
  Pressed twice, or when no screen reader is running: Sona Assist, which
  speaks by itself.
- Control+Alt+K: the time and date.
- Alt+Shift+D: dictation. Press it, talk, press it again.
- Control+Alt+T: a terminal.
- Control+Alt+E: email. Control+Alt+W: the web browser.
  Control+Shift+Alt+H: your home folder.
- Super+D: the Desktop, where the Sona Manual and What's new in Sona are.
- Super+Alt+M: the magnifier, on or off, for low vision (Sona
  Magnifier). While it is on: Super+Alt+Equals and Super+Alt+Minus
  zoom in and out (up to 32 times), Super+Alt+V switches between full
  screen and a lens that follows the pointer, Super+Alt+I inverts the
  colors, Super+Alt+C goes to the next color scheme (grayscale, black on
  white, yellow on black and others), Super+Alt+Right and Left Bracket
  make the lens bigger and smaller, Super+Alt+S reads the highlighted
  text aloud (again: stop), Super+Alt+O opens its settings. Super+Alt+P
  changes the style of the mouse pointer (with an outline, one color,
  the opposite color of what is under it, or inverting it), and
  Super+Alt+Period and Comma make it bigger and smaller; a chosen pointer
  stays, also when the magnification is off and after you log in again.
  It follows the mouse, the keyboard focus and the text cursor, and Linda
  says each change. Its settings (also in Sona Manager, Display) can turn
  it on when you log in. On MATE, Super+Alt+M starts it, and its other
  keys work from then on; on KDE (Wayland) it does not work. It can be
  removed in Sona Manager, Installed Programs; its keys go with it.
- Super+V: Clipboard History, as on Windows: the last 50 things you
  copied. Up and Down go through them, Enter puts the one you are on
  back on the clipboard, to paste with Control+V (1 to 9 and 0 do it
  for the first ten), and typing searches.
  It keeps what you copy only once it has started: Super+V starts it,
  and Sona Manager, Startup, "Clipboard History" starts it at every log
  in. It is off until then, because what you copy (a password too) is
  kept in .local/share/i38-clipboard in your home folder. It is Storm
  Dragon's, from his I38 project (see "Storm Dragon's programs from
  I38").
- Super+O: Read Screen Text. It takes a picture of the window you are
  in, finds the words in it (OCR, English) and says them; Super+Shift+O
  does the whole screen. The words go on the clipboard too, to paste
  into a text editor. It is for what the screen reader can't read: a
  picture, a game, a program that tells Linda nothing. It is Storm
  Dragon's, from his I38 project (see "Storm Dragon's programs from
  I38"), and in the Main Menu as Read Screen Text (the whole screen).
- Super+B: the System Tray, once it is installed (Sona Manager, All
  Software, Made by the Sona team, System Tray, or "sona add system-tray"). The programs that keep running in the
  background after their window is closed (Zoom Workplace, Discord,
  Slack...). Enter, the Applications key, Shift+F10 or a right click
  opens a program's own menu, the one its tray icon has on Windows,
  where Quit or Exit usually is. The Exit button chooses that Quit or
  Exit for you;
  its last line, "Quit completely", makes a program stop that has no
  Quit. The Open button brings back its window. Programs with an older
  kind of tray icon are listed too: Linda's own icon (Enter opens the
  Linda menu, as NVDA+N does), wxWidgets and GTK programs, Wine
  programs. For those, Enter opens the program's own menu, which has the
  keyboard; Exit opens it too. A program shows up here only if it was
  started after the tray was, except the older kind, which shows up at
  once. Sona Manager, Desktops, "Offer programs the System Tray" turns
  the tray off and on (in a terminal: sona-tray off, sona-tray on).
  After the programs come the lines the right end of the taskbar shows
  on Windows, each only when the computer has it: the network ("Wi-Fi:
  connected to Home, signal 53 percent, internet access"), the volume
  and the microphone (their level or muted, and which speakers or
  headset), the battery (its level, charging, or the time left),
  Bluetooth (on or off, and what is connected, with its battery when it
  says), and the time and date. Left and Right Arrow on the volume or
  the microphone make it quieter or louder, 5 percent at a time, and
  unmute it. Enter on a line opens what can be done with it: Mute or
  Unmute, Turn Wi-Fi off or on, Turn Bluetooth off or on, and its page
  in Sona Manager (the Open button opens that page too). The lines are
  read afresh each time Super+B is pressed.
- Control+Shift+Escape: the Task Manager, as on Windows, for a program
  that is stuck. It opens on the program you were in. The Programs tab
  lists the open programs, one line each: the name, the window's title,
  "not responding" when the program has stopped answering, and the
  memory and processor it uses. Delete (or Alt+E, End task) asks the
  program to close; after five seconds you hear whether it has ended.
  If it has not, Shift+Delete (or Alt+F, Force close) makes it stop at
  once, with the helpers it started; anything not saved in it is lost.
  Enter (or Alt+S) switches to the program. The Background programs tab
  (Alt+B) lists your other programs, the ones without a window. Only
  your own programs are listed. The screen reader, its voices, the
  sound system and the desktop itself are listed too, but the Task
  Manager won't end them, and says why. Pressed while it is open,
  Control+Shift+Escape brings it forward. It is also in the Main Menu
  (System Tools, Task Manager), and in MATE on the same key.
- Super+N: the list of notifications. Super+Shift+N says the newest one
  again. Super+Control+N switches "do not disturb" on and off.
- Alt+Tab: go to another window. Hold Alt and press Tab: a list of every
  open window appears, the one you used last first, and the screen
  reader reads the window you would go to. Each Tab goes one further,
  Shift+Tab goes back, the arrow keys work too. Let go of Alt to go
  there; Escape (with Alt still held) stays where you were. A quick
  Alt+Tab goes back to the window you were in before. Two windows of the
  same program are two lines, and minimized windows are there too.
  Super+Tab does the same.
- Alt+F4: close the window; on the Desktop it asks about shutting down,
  as on Windows. Alt+F2: run a command. Alt+F1: the Sona Main Menu, like
  the Super key.
- Super+Page Down and Super+Page Up: the next and the previous
  workspace, for those who use more than one. Control+Alt with the arrow
  keys is left to Linda, which uses it to move through tables.
- Control+Alt+Delete: shut down, restart, log out or sleep.
- Control+Alt+L: lock the screen. Sona says "Screen locked"; type your
  password and press Enter to unlock.
- Print Screen: a picture of the screen, saved in your Pictures folder.
- The keyboard's volume keys change the volume. Its music keys (play,
  pause, next, previous) work for the program that is playing, and say
  so when nothing is open to play. Its brightness keys say the new
  brightness.
- Shift+F10: the context menu (the right-click menu), in every program,
  for keyboards with no Applications key. While a menu is open, the keys
  in this list wait: press Escape to close the menu first.
- Control+Alt+F2: a text console, where Fenrir talks. Control+Alt+F1 goes
  back to the desktop.
- When the computer starts, the boot menu beeps. Down Arrow and then
  Enter right after the beep starts the system as it was before the last
  change (see "How Sona is put together").


Linda keys
----------

Linda uses the laptop keyboard layout. The Linda key is Caps Lock or
Insert. Most NVDA commands work the same, for example:

- Linda+N: the Linda menu, with all settings.
- Linda+Q: quit Linda.
- Control: stop speaking.
- Linda+1: input help. While it is on, pressing a key tells you what it
  does instead of doing it. Press Linda+1 again to turn it off.
- Linda+Alt+A: say the last reply of Claude Code or Codex again. Pressed
  twice, it opens in a window you can read with the arrow keys. With
  Orca it is Orca+Alt+A (Orca's key is Insert).


Braille displays
----------------

Linda shows braille on a braille display through BRLTTY, which Sona
starts for you. (Linda's own display drivers, from NVDA, only work on
Windows. On Linux, BRLTTY is the way in.)

- Over USB: plug the display in and switch it on. BRLTTY starts by
  itself for it, and Linda finds it a few seconds later. Nothing to set
  up.
- Over Bluetooth: first pair the display, in Sona Manager, Devices,
  Bluetooth: put the display in pairing mode, choose Search for devices,
  then select it and press Enter. Then go to Devices, Braille Display
  (the "Pair a display in Bluetooth" button there takes you to
  Bluetooth), select your display in the list and press Enter. From then
  on BRLTTY looks for it at every start of the computer, and finds it
  again by itself, within a few seconds, when it is switched on or comes
  back in range. A USB display still works while one is chosen.
  HumanWare displays that connect as a Bluetooth keyboard-like device
  (Brailliant BI 20X and 40X, BrailleOne, Chameleon 20, Mantis Q40, NLS
  eReader) work this way too.
- "Any display over USB or Bluetooth" in the same list lets BRLTTY look
  for a display by its Bluetooth name. "USB only" goes back to how it
  was at first.
- In a terminal: sona braille says how it is set up, sona braille list
  shows the paired Bluetooth devices, and sona braille bluetooth ADDRESS
  NAME, sona braille auto or sona braille usb changes it.

In Linda: Linda+N, Preferences, Settings, Braille.
- Braille display: Automatic (as Sona sets it) or BRLTTY. Either one
  uses BRLTTY. If you chose another display there, braille won't show.
- Output table and Input table: the braille code. For contracted
  English braille choose "English (Unified English Braille Code) grade
  2" for both, to read and to type in grade 2.

If no braille shows: check that Braille displays is On in Sona Manager,
Services; that the Bluetooth display is paired and switched on; and
that Linda's braille display is Automatic or BRLTTY.


Getting help when you are stuck: Sona Assist
-------------------------------------------

Sona Assist is for when something is wrong that you can't fix, even when
the screen reader is not talking. It speaks by itself.

1. Press Control+Alt+H. Sona Manager opens on its Get Support category.
   Press the first button, Ask a Sona helper to connect. (Or type
   sona-assist in a terminal.)
   If nothing is talking, press Control+Alt+H twice. Then the Sona Assist
   window opens straight away and speaks by itself: every field, every
   key you type and every message. It does the same when no screen
   reader is running. F1 in the window switches that on and off.
2. A window opens with a few fields: what you need help with, how to
   reach you, and your name. Tab moves between them.
3. Type your password in the last field. This step needs an
   administrator. Your password is never spoken.
4. Press Ask for help.
5. Wait. A trusted Sona helper is told that you are waiting. When one
   connects, you are told. The helper works on your computer from a
   command line, as the administrator, so they can read and change
   anything on it. If it suits the problem better, the helper can also
   switch on Linda Remote for you, and then hears and controls your
   desktop the way you do. Linda restarts when that happens.
6. Press End the help session to end it. After that nobody can connect.

Nothing is left behind afterwards: no account, no password, no setting.
It also ends by itself after four hours, or when you restart. How it works
is written out in the file /etc/sona/sona-assist.txt. The idea comes from
SAS, by Storm Dragon.

Getting help from a sighted helper
----------------------------------

For Aira, Be My Eyes or a sighted friend, who use TeamViewer rather than
NVDA Remote. TeamViewer's own window doesn't work with screen readers, so
Sona Manager does it for you:

1. In Sona Manager, choose Get Help from a Sighted Helper (in the Actions
   menu, or the button in the Get Support category). The first time, it
   installs TeamViewer, which takes a few minutes.
2. A window shows the TeamViewer ID and a new password, spelled out.
   Copy the ID and password puts them on the clipboard, to paste in a
   message.
3. Your helper connects with them.
4. When you're done, choose Stop sighted help. That ends the connection
   and changes the password to one nobody knows, so nobody can connect
   again until you start it.

In a terminal: sona sighted-help, and sona sighted-help stop.

Telling the Sona team about a problem, or asking for a feature
--------------------------------------------------------------

Sona Manager's Feedback category (Control+J, then type feedback,
bug, report a problem, feature request or suggest) sends a problem report
or a feature request to the Sona team. No account is needed.

1. Choose Report a problem or Request a feature.
2. Type a title (5 to 120 characters) and a description (20 to 5000
   characters; Enter starts a new line, Tab leaves the box).
3. "Include basic details about this computer" is checked at first. The
   read-only box under it shows exactly what is sent: the versions of
   Sona, Linda and Linux, and the main hardware. Never the computer's
   name, your name, your files or your network addresses.
4. Check "This is private: send it only to the Sona team" if it is not
   for everyone. Otherwise it becomes public: it is posted on GitHub
   (github.com/sona-linux/Sona/issues), with a label, within about 15
   minutes, for anyone to read.
5. Press Send. The answer is said and shown in the Result box.

Sona's server keeps a report private by itself, and says why, when it
seems to hold a password, a key, a card number, a phone number or an
email address, or when it looks like spam. If many people send the same
thing, it is counted as one report with a "+1". At most 5 can be sent in
an hour, and 20 in a day, from one internet address.

In a terminal: sona feedback asks the same questions.


Installing Sona
---------------

1. Start the computer from the Sona USB stick. Sona boots straight to the
   desktop at a clear 70 percent default speaker volume and Linda starts
   talking. The installer opens by itself. It is also in the menu: System
   Tools, Install Sona.
   First, a "Choose speech speed" window cycles from 10 percent to 100
   percent in steps of 10, speaking a sample at each speed. Press Enter to
   pick the speed you hear, Right arrow or F if it is too slow, Left arrow
   or S if it is too fast, R to repeat, or Escape to keep the default.
   Linda then speaks as fast as the sample did, and so does Speech
   Dispatcher, here and on your installed Sona computer. 10 percent is
   about 145 words a minute, the slowest that Linda speaks, and 100
   percent about 1,050. You can run the same chooser anytime later in Sona
   Manager's Speech category ("Choose speech speed by listening") or with
   "sona speech-rate pick" in a terminal.
   Installing needs the internet. If the computer isn't online yet, a
   window "Connect to the internet to install Sona" comes first, with the
   Wi-Fi networks in range, strongest first. Arrow to yours and press
   Enter, type its password (it is not shown or read out) and press Enter
   again. The installer starts by itself once the internet works, and so
   it does if you plug in a network cable instead. Keys: Alt+W the list,
   Alt+P the password, Alt+C Connect, Alt+L look for networks again,
   Escape stops installing, after asking once (the question's first
   answer is Go back). A network that doesn't show its name: choose "Other
   network" at the end of the list and type its name (Alt+N) and password.
   It also works with a mouse or a touchscreen: double click or double tap
   a network, or choose it and press Connect. The Wi-Fi network you join
   here is kept for the installed Sona, so it is online from its first
   start. On Sona's big disc (sona-full.iso) the window has one more
   button, "Install without the internet" (Alt+I).
2. The installer has one page for each question: your language, your
   location, your keyboard, and your name and password. Each page says its
   name when it opens and starts on its first question. Tab goes on to
   the next one, Alt+N to the next page, Alt+B back. (These letters are
   for English. In another language the screen reader says others with the
   buttons.) While something is still missing on a page, Alt+N says that
   Next is not available yet. If something is wrong, such as two passwords
   that are not the same, it is said when you leave the field. Your
   password can be as short as you like. It is the administrator's
   (root's) too, unless you untick the box for that.
3. Partitions: the page starts on the list of disks, with the first one
   that is big enough for Sona. "Erase disk" removes everything on the
   chosen disk and installs Sona there. Check that it's the right disk:
   everything on it is gone afterwards. Sona needs a disk of 32 GB or
   more; a smaller one says so. Further on with Tab,
   "Encrypt system" asks for a passphrase. The computer then waits for it
   at each start before it can speak, so there is nothing to hear: turn it
   on, wait a minute, type the passphrase and press Enter. A wrong one
   makes no sound either. If Sona doesn't speak three minutes later, type
   it once more. "Current" and "After" tell what is on the disk now and
   what will be on it. When the disk has partitions already, there is more
   to choose from. "Replace a partition" puts Sona in the place of one:
   pick it with the arrow keys under "Current" (Tab alone picks nothing
   there).
   "Install alongside" makes one smaller, and puts Sona beside it: pick it
   in the same way, then Tab goes to the border between the two, and the
   arrow keys move it.
   On an older computer that starts without UEFI, "Bootloader location"
   is where the program that starts Sona goes. It names the disk you
   chose, and is best left at that.
   "Manual partitioning" is for making partitions, file systems and swap
   space yourself.
4. Summary: all that is going to happen, read to you as a whole when the
   page opens. Control stops the reading. Nothing has been changed yet:
   Alt+B goes back, and Alt+I installs.
5. Install. Each step is said, and then every ten percent. When there was
   nothing to say for a minute, on a slow disk or a slow connection, you
   hear that it is still working, for how long, and how far it is. At the
   end you hear "All done. Sona is ready." Alt+D restarts the computer.
   Take out the USB stick while it starts again.
   If it fails, a window says why, and the arrow keys read the details.
   Close it, open Install Sona in the menu, and you can try again at once.
   Cancel (Alt+C) stops it too, after asking. Whatever was on the disk
   before may be gone by then.

Sona installs every Sona program except Evolution (which you can add
later). Anything you don't want can be removed afterwards in Sona Manager,
Installed Programs. The programs come from the internet while installing,
so the computer needs a connection. They are the newest ones, however old
your USB stick is: the installer looks for the newest weekly Sona and the
newest versions of the apps, and says so when it finds a newer Sona than
the one on the stick. If the newest can't be had, it installs the one on
the stick. If the connection drops in the middle, the installer says so,
waits for it for up to an hour, and goes on by itself where it was. Some
programs come from their makers' own servers (Sona MUD's sound library,
TeamTalk and Codex, for example). If one of those does not answer, Sona is
installed without that program. The installer says which one, and you can
add it later in Sona Manager, Installed Programs. If Sona's own server is
down, your computer makes the parts from there itself, which takes longer.
Sona's big disc (sona-full.iso) installs without a connection, exactly
what is on it. The first update then brings what is newer.

On an Intel Mac, hold the Option key at the startup chime and choose
"EFI Boot". Both install discs carry Broadcom's Wi-Fi driver, which most
Macs from about 2008 to 2015 need, and the installed Sona keeps it. That
driver is old and has known security holes; a USB Wi-Fi adapter is the
safer choice. Macs from 2018 on (with Apple's T2 chip) do not work yet.

If the computer won't start from the USB stick, or says "Secure Boot
violation", switch Secure Boot off in the computer's setup screen first.
Sona's regular disc can't start while it is on. (There is another disc
that can: see "Secure Boot" below.) On a Lenovo, press F2 or F1 right
after turning on (or the small Novo button on some models), then look
under Security. F12 picks the USB stick to start from.

The installer finds your hardware by itself: disks, Wi-Fi, sound,
graphics and so on.
- AMD and Intel graphics work as they are.
- NVIDIA graphics: NVIDIA's own driver is not on the USB stick, which
  keeps it smaller. Sona runs without it: GTX 16, RTX and newer cards use
  the basic display (the free nouveau driver can freeze the screen on
  them), older cards use nouveau, and speech works either way. After
  installing, Sona asks once whether to set NVIDIA's driver up, and Sona
  Manager's Hardware category always offers it, when the internet is
  connected. GTX 16, RTX and newer cards get NVIDIA's current driver; GTX
  750, GTX 900 and GTX 1000 cards get NVIDIA's 580 driver, the last one
  made for them. On a laptop that also has Intel or AMD graphics, it sets
  up PRIME offload: the built-in graphics run the desktop, which saves
  battery. To run a program on the NVIDIA card (a game, say): in the Main
  Menu, on the program, press the Menu key (or Shift+F10) and choose
  "Open on the NVIDIA card". In a terminal: nvidia-offload PROGRAM, for
  example "nvidia-offload steam".
- NVIDIA cards older than the GTX 750 and GTX 900 series stay on the free
  nouveau driver. Their last NVIDIA driver no longer works with Sona's
  Linux kernel.
- In a virtual machine, Sona gets that machine's guest tools by itself:
  shared clipboard, the screen size following the window, and a clean
  shut down from the virtual machine's program.
  - VMware: VMware's guest tools for Linux (open-vm-tools).
  - QEMU/KVM, also from virt-manager, GNOME Boxes, Proxmox and vmctl:
    the QEMU guest agent, and SPICE's agent, which virt-viewer and
    remote-viewer need for the clipboard and the screen size.
  - VirtualBox: VirtualBox's Guest Additions, with shared folders.
  - Hyper-V: Hyper-V's guest services.
  When Sona runs in a virtual machine without them (installed some other
  way, or moved to another kind of virtual machine), it asks once at
  login whether to add them, and Sona Manager's Hardware category offers
  them too.
The installer writes what it found into configuration.nix, under headings
that say "found by the installer".


Installing from Windows, without a USB stick
--------------------------------------------

The Sona Linux Installer is a Windows program that installs Sona from a
running Windows 10 or 11, with no USB stick: next to Windows, or in place
of it. It works with NVDA and Narrator, and speaks each step itself when
no screen reader is running. Download SonaLinuxInstaller.exe from
https://sonalinux.com/ (the download page), or from
https://github.com/sona-linux/sona-linux-installer/releases.

1. Run SonaLinuxInstaller.exe and say yes when Windows asks to let it make
   changes. It checks the computer and says plainly what is in the way:
   it needs a UEFI computer with a GPT disk, Secure Boot off (a sighted
   helper switches it off in the firmware settings; the program can
   restart straight into them), the charger plugged in, the internet for
   the download, and about 7 GB free on drive C.
2. Choose "Next to Windows" (pick how many gigabytes Sona gets, at least
   40) or "Replace Windows" (it asks twice, naming the disk, and offers to
   copy your Documents, Desktop, Music, Pictures, Videos and Downloads to
   a USB drive first). Then your user name, password and computer name.
   If Windows is on Wi-Fi, it offers to carry that network over to Sona.
3. It downloads Sona's install disc (about 5 GB, from sonalinux.com) and
   checks its fingerprint, reads you a summary, and only then changes
   anything: it shrinks drive C with Windows' own tools, makes a 6 GB
   partition called SONAWIN, copies the disc onto it, deletes the download
   from drive C, and adds a startup entry used once. If anything goes
   wrong before the restart, it puts everything back.
4. The computer restarts into the install disc, which starts as from a
   USB stick: the Sona desktop with Linda talking. Instead of the usual
   installer, a window opens that says what is going to happen and gives
   you 30 seconds to press Escape and stop before anything is changed.
   Then Sona installs from that partition by itself, says how far it is,
   and restarts into Sona. The newest Sona comes from the internet, so
   the disc connects first, by cable or to the Wi-Fi network carried over
   from Windows; with no internet it stops before changing anything.
5. At Sona's first start, the SONAWIN partition is removed and Sona gets
   its space. (It can't go sooner: the install runs from it.)

Sona next to Windows
--------------------

Next to Windows, every start of the computer beeps (on computers that
pass the beep on) and shows a boot menu for 5 seconds: Sona first (the
menu calls it NixOS), then Windows. To start Windows, press W (or the Down arrow),
then Enter. Easier: in Sona, the window that asks "Shut down, restart, log
out or sleep?" (Control+Alt+Delete) also has "Restart into Windows"
(Alt+W), which restarts straight into Windows once; the next start is
Sona again. In a terminal:
sona-session windows. From Windows, just restart to come back to Sona.

If BitLocker is on, Windows may ask for its recovery key when started
from Sona's boot menu: save the key first, or turn BitLocker off.

Sona opens Windows' drives (NTFS) and exFAT USB sticks, in Files and in
the terminal. To check, repair or format one: Sona Manager, Disk Space,
"Drives: use, check, repair or format". The same window opens a drive
inside the computer at every start ("Use this drive as it is"). If Windows' drive opens read only, or can't be opened,
Windows didn't fully shut down (Fast Startup or hibernation). Start
Windows and shut it down while holding Shift, or turn Fast Startup off
for good: Control Panel, Power Options, "Choose what the power buttons
do", "Change settings that are currently unavailable", then clear "Turn
on fast startup". Never force such a drive open for writing: Windows
can lose files. Opening Windows' own drive inside the computer asks for
your password; that is normal.


Secure Boot
-----------

Secure Boot is a lock in the computer's firmware. With it on, the computer
starts only what Microsoft has signed, or somebody whom Microsoft trusts.
Nearly every PC that came with Windows 8, 10 or 11 has it, switched on.
To switch it off you need the computer's setup screen, which doesn't talk.

Sona can start with Secure Boot on. It then uses the start files and the
Linux kernel of Ubuntu, just as Microsoft and Ubuntu signed them. So there
is nothing to set up in the firmware, and old PCs can do it too, also one
of 2014 that never got an update of its firmware. All the rest is the same
Sona, with the same updates.

Installing it: the disc for this is sona-secure-boot.iso. It is not on
sonalinux.com yet. With Nix, this makes it:

    nix build github:sona-linux/Sona#sona-secure-boot-iso

It is for every 64 bit PC: with Secure Boot on, with Secure Boot off, and
for older ones without UEFI. Two beeps say that it has started (on
computers that pass them on), and Sona comes by itself ten seconds later.
When Secure Boot was on, the Sona that you install from it starts with
Secure Boot on too. When it was off, you get the regular Sona. If Sona
doesn't come up on an old PC, start the disc again, press Down Arrow once
within those ten seconds, and then Enter: that starts it with Ubuntu's
kernel, and what you install then uses that one as well.

On a computer that has Sona already:

1. In Sona Manager, Settings (Alt+G), search for "secure boot", and switch
   on sona.secureBoot.enable. In a terminal:
   sona set sona.secureBoot.enable true
2. Restart the computer.
3. Switch Secure Boot on in the computer's setup screen.

To go back, do it the other way round: first Secure Boot in the setup
screen, and then the setting. While Secure Boot is on, Sona refuses to
switch the setting off, also with Undo, because the computer would not
start any more. Without the setting, Sona needs more room on the small
partition that the computer starts from. If there isn't enough, as on many
that Windows made, Sona says so, and everything stays as it is. Reset This
Computer and Restore My Setup don't change the setting.

What is different with it:

- Only the drivers that are part of Ubuntu's kernel work. NVIDIA's own
  driver is not. Sona runs without it, as it does before you set it up.
  Nor is Broadcom's own Wi-Fi driver, which a few cards need: the
  BCM43142, BCM4352 and BCM4360. For those, use a cable, a USB Wi-Fi
  adapter, or a phone that shares its internet over a USB cable. The
  installer and Sona Manager's Hardware category say so when your computer
  has such a card. If you had set one of these drivers up before, it works
  again once the setting is off.
- The boot menu is another one. The keys are nearly the same: after the
  beep, Down Arrow and Enter start the version before. Next to Windows, W
  starts Windows at once, without Enter. "Restart into Windows" in Sona
  doesn't make BitLocker ask for its recovery key; starting Windows from
  the boot menu can.
- The versions of Sona from before you switched the setting on start only
  with Secure Boot off. While it is on, the boot menu leaves them out.
- The computer can't hibernate. It sleeps instead.
- Secure Boot checks the start files, the Linux kernel and the drivers. It
  does not check the rest of Sona. So it is no reason to leave out
  "Encrypt system", if somebody else could get hold of the computer.

If the disc doesn't start with Secure Boot on, there are no beeps and no
speech. These are the reasons, and with Secure Boot off it starts in each
case:
- Some PCs from about 2022 on trust only Windows at first. Their setup
  screen has a switch for the others; on a Lenovo it is "Allow Microsoft
  3rd Party UEFI CA".
- A new PC that knows only Microsoft's key of 2023 can't start it yet,
  because Ubuntu has nothing for those so far.
- A PC can have a list of older start files that it must refuse. It gets
  one from another Linux, or from Windows. The newest list, of autumn 2026,
  has Ubuntu's present files on it too, until Ubuntu brings new ones.

If the disc starts and the Sona that you installed from it doesn't: some
Acer computers want to be told about each new system. It is in their setup
screen, "Select an UEFI file as trusted for executing": choose EFI, then
sona, then shimx64.efi.


If you hear nothing: more than one sound card
---------------------------------------------

A computer can have several sound outputs: its speakers or headphone
jack, a monitor's HDMI sound, a USB headset. If Sona picks one you can't
hear, the computer seems dead.

- When the live USB starts on a computer with more than one output, and
  the first time you log in on one after installing, Sona goes through
  the outputs one at a time. It first says "Choose a sound card. Escape
  leaves the sound as it was." Then, on each output, it plays a chime
  and says "Press Enter to use this sound card", and waits a few
  seconds. Press Enter when you hear it, or Escape to keep the sound as
  it was. It goes round three times, then leaves things as they were.
  Only sound cards are offered: a virtual cable is not one of them.
- After you have chosen, it does not ask again at every log in. It asks
  only when a sound output appears that was never there before (a new
  USB headset, say), or when the one you chose is gone. To stop it asking
  at all, open Sona Manager, Sound, and switch off "Ask which sound card
  to use when a new one is found". The button "Choose a sound card by
  listening" there starts it whenever you want.
- If the one you chose is away when you log in (a USB headset that is
  switched off) and you don't answer, the sound is on another output
  only until yours returns. Switch the headset on, and the sound and
  your screen reader go back to it by themselves.
- At any time, Control+Alt+S goes to the next sound output and says its
  name through it. Press it until you hear speech.
- A laptop's speakers and headphones are each a choice of their own,
  also on laptops whose sound card keeps them in two separate settings.
  Choosing the speakers works even when the headphone socket wrongly says
  headphones are plugged in: Sona then turns the card's auto-mute off,
  and turns it back on when you choose the headphones again.
- When you pull your headphones out and nothing else on that sound card
  could be heard, the sound goes to the laptop's speakers, and Sona says
  so. To turn this off: Sona Manager, Sound, the Sounds list, "Switch to
  the speakers when headphones are pulled out" (Enter turns it off and
  on). In a terminal: sona-sound follow off, and sona-sound follow on.
- Sona Manager's Sound category has the same outputs in a list, with
  volume, mute, left-right balance, and test buttons. Testing a
  microphone records four seconds and tells you if your microphone
  sounded silent, too quiet, clear, or distorting before playing it
  back. The Sound category also includes an Apps playing sound list for
  per-app volume and mute, a Bluetooth headset mode button to switch
  between music mode (high quality stereo) and call mode (headset
  microphone on), and a Mono audio switch in the Sounds list to combine
  left and right channels into both ears.
- Sona Manager's Headset category (in the Devices group) is for USB and
  wireless gaming headsets from Logitech, SteelSeries, HyperX, Corsair,
  Sony, Audeze and others. It tells you the battery level and changes
  what your headset allows: sidetone (hearing your own voice), the
  microphone noise filter, lights, voice prompts and more. In a
  terminal, the same is done by the headsetcontrol command.


Microphone effects: noise removal and voice effects
---------------------------------------------------

Sona Manager's Microphone Effects category (in the Sound and Speech
group, after Sound) cleans up your voice, or changes it, in every
program that records: TeamTalk, Mumble and Sona Chat, Zoom, and
recorders. While an effect is on, programs use a microphone called
"Sona microphone (with effects)", made from your own microphone. When
all effects are off it goes away, and your own microphone is used again.
Your speakers and headphones are never changed, so Linda sounds as
before.

- Noise removal (RNNoise) takes away fans, typing and traffic. Its
  strength is Light, Medium or Strong; Strong also silences everything
  between your words.
- Echo removal (WebRTC) is for talking with speakers instead of a
  headset: what the other people say is taken out of your microphone.
- Even volume makes soft and loud speech come out at the same level,
  and never too loud. Light, Medium or Strong.
- One voice effect at a time: Robot, Deep voice, High voice, Chipmunk,
  Big hall, and Radio or telephone. Voice effect strength makes it
  stronger. None turns it off.
- "Hear yourself in your headphones" plays the microphone, with its
  effects, into the output in use, so you can try them. It is off by
  default. Use headphones or a headset: on speakers the microphone hears
  itself and can howl loudly. Sona asks first when the output in use
  doesn't look like headphones.
- The effects follow your microphone: choose another one (in Sona
  Manager's Sound category, or anywhere else), or plug in a headset you
  chose before, and they come from that one. Programs keep using Sona
  microphone (with effects). If your microphone is unplugged, the effects
  use the next one until it is back.
- Changing the effects while a program records (a voice chat, a
  recorder) is fine: the program keeps Sona microphone (with effects)
  through every change, with only a moment of silence while the new
  effects start, never your plain microphone. Changes made quickly one
  after another all take, and the last one is what you get.
- Each effect adds a little delay: about 20 milliseconds for echo
  removal, 35 for noise removal and 60 for a deep or high voice, and the
  effects microphone itself about 10 more, which is fine for talking to
  people.
- "Turn all effects off" switches every effect off and gives your
  microphone back.

In a terminal: "sona mic-effects" says what is on; "sona mic-effects on
noise" (or echo, volume, robot, deep, high, chipmunk, hall, radio) turns
one on, "sona mic-effects on deep strong" with a strength, "sona
mic-effects off noise" turns one off and "sona mic-effects off" all of
them; "sona mic-effects hear on" (or off) is Hear yourself, and "sona
mic-effects list" lists them. What you chose is kept in
~/.config/sona/mic-effects.json. The effects run as two small PipeWires
of their own (the sona-mic-effects user service), only while an effect is
on: one holds Sona microphone (with effects), and stays; the other makes
the effects, and is made again when they change. Your own PipeWire is not
restarted and its settings are not written. On Arch, the category is there once the sona-manager package
includes sona-mic-effects.


Logging in
----------

Sona logs you in by itself when the computer starts (automatic login).
You can turn that off in Sona Manager: Accounts, Automatic login. Then,
and whenever you log out, Sona's login screen comes up. It talks by
itself, before any screen reader is running:

- It says "Sona login". If only one person uses the computer, it says
  "Password for" and their name straight away. If several people do, it
  says who is in the list: choose yourself with the up and down arrows
  and press Enter.
- Type your password and press Enter. For each letter it only says
  "star", never the letter. Backspace says "deleted". If Caps Lock is
  switched on or off, it says so.
- A wrong password: it says "Wrong password, try again", with a sound.
- The right one: it says "Logging in", your desktop starts, and Linda
  talks as always. Your keyring (saved passwords) is opened with the
  password you typed.

Keys on the login screen:

- F1 or Alt+H: say the keys.
- Alt+W: say again where you are.
- Escape: back to the list of people, or to typing a user name.
- Alt+E: someone who isn't in the list; type the user name. The letters
  of a user name are said as you type them.
- Alt+S: shut down. Alt+R: restart. Both ask first: Enter does it,
  Escape goes back.
- Tab: the buttons, which are said as you reach them. Control: stop
  speaking.

Sighted people can use it with the mouse or a touch screen too: it has a
large field for the password and large buttons.

The login screen speaks with the voice and on the sound card of the
person the computer logged in automatically (or used to), the same way
Fenrir does on the text consoles. Its sounds follow that person's sound
pack, and Event sounds switched off in Sona Manager means no sounds.

When nothing talks at all, press Control+Alt+H twice: Sona Assist opens
speaking by itself, so a Sona helper can connect and fix the computer.

The text consoles are still there: Control+Alt+F2 to F6, where Fenrir
talks. While you are at one, the login screen (and the desktop that logs
in by itself) does not take the screen away from you: if it was about to
start, it waits, and starts when you come back with Control+Alt+F1. The
login screen says nothing while another screen is in front, and says
where you are each time you come back to it. After logging in at a text
console, the Sona console menu opens by
itself. Nothing has to be typed: Up and Down arrows go through the
choices and Fenrir says each one, Enter picks it, and Escape goes back (a
choice's number picks it at once too). Its choices: start the Sona
desktop (the first one), restart desktop speech and the accessibility
bus, pick a sound card and unmute the volume, join a Wi-Fi network, undo
changes made with Sona Manager (the changes are listed to pick from), start
or stop Sona Assist remote help, check speech, sound, network and disk
status, read why the desktop did not start, and restart or shut down.
"Go to the command prompt" (or Escape) leaves it; type sona-repair to open
it again. Its choice "Open this menu when I log in at a text console"
turns the menu off and on; when it is off, logging in only says how to
open it.
If you would rather the computer started at a text console when
automatic login is off, as Sona did before December 2026, turn on the
setting sona.textConsoleLogin (Sona Manager, Settings) and restart. After
logging in there, Start the Sona desktop in the console menu starts the
desktop (or type start-sona).


The Sona Main Menu
------------------

Tap the Super key (the Windows key) and let go, or press Super+Space. The
Sona Main Menu opens. It is a plain menu, laid out like the Windows 2000
Start menu:

- Programs: your programs, in groups such as Internet and Office, or as
  one list from A to Z. The last entry in Programs switches between the
  two.
- Settings: everything that changes how the computer works, with every
  category of Sona Manager (Sound, Speech, Network and Wi-Fi, Accounts,
  Desktops, Updates and the others), each opening Sona Manager there.
  Sona Manager itself is in Programs, System Tools.
- Places: as in MATE's Places menu. Home Folder, Desktop, Documents,
  Downloads, Music, Pictures and Videos, then your bookmarks (the ones
  you made in Caja, the file manager, or in any file window), Computer,
  the USB sticks and drives that are plugged in, Network, and Connect to
  Server. Each opens in Caja. Connect to Server opens Caja's window for
  a shared folder on another computer or a server (Windows shares, SSH,
  FTP, WebDAV); what you connect to is then in Caja and in Network.
- Search: one list of everything with a "Type to search" box. Type a few
  letters; when you stop, the best match is said. Enter starts it, and
  Down Arrow goes into the list. Sona Manager's categories are found too,
  by everyday words: "night light", "uninstall" or "captions" finds
  "Display, in Sona Manager" and the like, and Enter opens Sona Manager
  there.
- Help, Run, Log Out, and Shut Down or Restart.

Arrow keys move. Right Arrow or Enter opens a submenu and Left Arrow goes
back. A letter jumps to the entries that start with it. Escape closes,
and so do Alt+F4 and the key that opened it (Super, Super+Space or
Alt+F1).

Sona Manager's Main Menu category chooses the style (this menu, or the
search list straight away) and how Programs are shown. Alt+F1 opens the
Sona Main Menu too.

Arranging the menu your way. On any program, setting or group, press the
Menu key or Shift+F10 (or right click, or hold a finger on it). A small
menu of actions opens:

- On a program or setting: Open; Rename; Edit (its name, the command that
  starts it, its description, its group, and words to find it by); Move
  up and Move down; Move to group; Add to Desktop; Hide from the menu; and
  Delete, for an entry you made yourself.
- On a group: New entry here; Rename group; Move group up and down; and
  Delete group, for a group you made (its programs go back to the groups
  they came from).
- Everywhere: New program entry; New group; Show a hidden entry; and
  Restore the original menu, which undoes all of it. Entries you made
  yourself are kept.

Keys that do the same at once: F2 renames, Alt+Enter edits, Alt+Up and
Alt+Down move, Delete hides (or deletes an entry you made, after asking),
and Control+N makes a new program entry. They work in the search list
too. Each change is said aloud, and the menu opens again on the entry you
were on.

Your changes are kept the standard way, so every program that lists
programs agrees: a .desktop file of your own in ~/.local/share/applications
(Sona's own files are never changed). Your own order and your own groups
are in ~/.config/sona/menu-layout.json. Add to Desktop puts a launcher in
your Desktop folder; the Desktop starts it with Enter.


The Sona desktop
----------------

Sona has a desktop of its own. It used to run inside the MATE desktop;
what you chose there (the look, the sounds, keyboard, mouse and power
settings, keys you made) was carried over.

MATE is still installed, as a second choice, and i3 with I38 (Stormux's
accessible setup for the i3 window manager), KDE Plasma and LinDeck
Classic can be installed too. Sona Manager's Desktops category (in the
System group) lists the five, says which are installed, and chooses which one starts
when you log in. Install the selected desktop and Remove the selected
desktop rebuild Sona with only the desktops you keep (any one can go,
even the Sona desktop, as long as one stays; Sona Kids accounts keep the
Sona desktop). The Sona desktop, MATE or i3 is your own account's
choice, from your next log in. In i3, Alt+F1 opens I38's menu and
Alt+Escape its launcher keys; its guide opens at your first log in and
with Alt+Shift+F1, and its settings are made for you then and are yours
from then on (in .config/i3 in your home folder). KDE is chosen for the whole computer, because it
runs on Wayland and the login screen starts it in another way. In KDE,
Linda reads through its key service, and KDE's own keys and menu take
the place of Sona's. In a terminal: sona desktop, sona desktop mate,
sona desktop sona, sona desktop i3, sona desktop kde, sona desktop add
kde, sona desktop remove mate. In MATE, Sona's keys are MATE keyboard shortcuts, a tap of the
Super key opens MATE's menu, and USB drives are said aloud. Your
settings in each desktop are kept apart. The login screen's list of
sessions has "Sona desktop" and "MATE" too.

On Sona on Arch, i3 with I38 is the sona-i3 package. The Desktops
category lists it even before it is installed: Install the selected
desktop installs it (with an update of the whole system, as Arch needs)
and Remove the selected desktop removes it; then Use the selected desktop
chooses it for your account, as on NixOS. MATE comes from Arch (sudo
pacman -S mate). I38's setup, at your first log in to i3, writes a
startup entry for the first screen reader it finds (Orca, if it is
installed) into .config/autostart in your home folder, which every
desktop reads, so Orca would talk over Linda. Sona takes that entry away
again at once, on NixOS and Arch: the screen reader is the one you chose
(Control+Alt+Shift+S switches).

- The Desktop (Super+D) is one plain list of what is in your Desktop
  folder, with your home folder and the trash at the top. Enter opens
  the selected one. The Menu key or Shift+F10 shows what else can be
  done, and has "Shut down, restart or log out" too. Delete moves it
  to the trash, F2 renames it, and a letter jumps to the next name that
  starts with it.
- Files is Caja, MATE's file manager. It starts in its list view, one
  file on a line. Its side pane has your folders, the trash, and USB
  sticks and drives. File, Connect to Server reaches shared folders on
  other computers and servers. Caja's own Desktop of icons is only drawn
  in MATE, never over the Sona desktop's list.
- Notifications are said aloud when they come, and kept. Super+N opens
  the list: Enter does what the notification offers, Tab goes to its
  other buttons, Delete removes it, Escape closes the list.
  Super+Control+N (or the Do not disturb box in that window) stops them
  being said; they are still kept. Press it again to hear them again.
  In the same window, "Speak notifications" (Alt+S) and "Play a sound
  for each one" (Alt+U) turn the speaking and the sound off for good,
  each on its own.
  With Orca, Orca says them in its own voice and also keeps them in its
  own list of notifications, for those who use Orca's keys for that.
- A USB stick or drive is ready to use when you plug it in, and Sona
  says so. It is on the Desktop, after the trash, and in Files; it no
  longer opens a window by itself. Before you unplug it, press the Menu
  key on it on the Desktop and choose Safely remove; Sona says when it
  can be unplugged. Sticks and drives formatted on Windows (NTFS, exFAT,
  FAT32) work too.
- There is no panel. The time: Control+Alt+K. Sound, network, Bluetooth
  and the battery: Sona Manager. Open windows: Alt+Tab (hold Alt, and
  each Tab reads the next window).
- The look (theme, icons, window borders, text size) is in Sona
  Manager's Display category. Its first row, Whole look, changes them all
  in one step: Windows XP (Sona's own), Light, Dark, High contrast black on
  white, and High contrast white on black. The dark ones also ask web
  browsers and newer programs for their dark style. Each part can still
  be changed on its own below it. "Make everything bigger" draws windows,
  buttons and the pointer twice as big, and "Text scale" makes all text
  bigger, from 125 to 200 percent. "Pointer" picks the mouse pointer's
  look: black, white or amber Bibata pointers come with Sona. Its size is
  in the Keyboard category. "Night light" makes the screen warmer, easier
  on the eyes, in the evenings and at night (8 PM to 7 AM) or always, in
  the Sona desktop; "Night light warmth" says how warm.
  "Accent color" picks the color of highlights and the selected item:
  blue, teal, green, yellow, orange, red, pink, purple or slate, or the
  theme's own. Programs started after the change show it.
- The programs: Pluma for text files, Atril for PDFs, Eye of MATE for
  pictures, Engrampa for archives such as .zip files, MATE Terminal
  (Control+Alt+T; Terminator is still installed), and Calculator. They
  come with MATE.
- The battery: Sona says when it is low (10 percent) and very low
  (3 percent).
- The screen lock is off unless you switch it on (Sona Manager, Power:
  "Lock the screen when not in use"). A locked screen says
  nothing: type your password and press Enter. A rising tone means it
  is waiting for the password, a falling tone that the password was
  wrong.
- When a program needs the administrator's permission (installing,
  changing the time, pkexec), the window "Administrator password needed"
  comes up and has the keyboard. It says what is asked. Type your
  password and press Enter, or press Escape to say no. A wrong password
  is said ("That password was not right. Try again."), and after three
  wrong ones the window closes and nothing is done. If more than one
  account may answer, Alt+A goes to the list of them (your own is
  chosen). Alt+S shows the password as you type it. With a fingerprint
  reader set up, the window first says "Place your finger on the
  reader", and your finger is enough. If another program asks while the
  window is open, its window comes next, after the first one has gone.
- Keyboard shortcuts: Sona Manager's Keyboard Shortcuts category (in the
  Devices group) lists every key of the Sona desktop as "what it does,
  key", for example "Terminal, Control+Alt+T". Enter (or Change the key)
  asks for the new key: press it. The Copilot key of newer laptops works
  too, and is called the Copilot key. Escape cancels, and Backspace turns
  the shortcut off. A key that is already used, by another shortcut or by the
  window manager, is refused, and you hear which one has it. Add a
  shortcut makes your own: a name, the command, or Choose a program from
  the menu's programs, then the key. Remove my shortcut takes one of your
  own away, and Back to Sona's key puts one of Sona's back. Changes work
  at once. In MATE, the category opens MATE's own Keyboard Shortcuts
  window instead.
- Your own keys are kept in the file .config/sona/keys in your home
  folder, and you can write it by hand too. Write the key on one line
  and, under it, moved in by a few spaces, what it should run; a comment
  line above it is its name. For example:

      # Text editor
      ctrl + alt + j
          pluma

  A key of yours wins over Sona's on the same key. To move one of Sona's
  keys, the Keyboard Shortcuts category writes a line such as
  "# sona: instead of ctrl + alt + t" above it, and "# sona: off ctrl +
  alt + k" switches one of Sona's off. Sona's own list, /etc/sona/keys,
  is never changed. Keys written by hand work after you log in again.
  Keys you had made in MATE's Keyboard Shortcuts were put in that file
  for you.


LinDeck Classic
---------------

LinDeck Classic is Aaron's desktop that works as Windows XP and 7 do, for
screen reader users: a taskbar with the Start button, Explorer, Notepad,
Calculator, Command Prompt, Picture Viewer, Task Manager and Control
Panel. It is not installed unless you choose it: Sona Manager, Desktops,
LinDeck Classic, Install the selected desktop (in a terminal: sona
desktop add lindeck), then Use the selected desktop (sona desktop
lindeck), and log out. The login screen's list of sessions has "LinDeck
Classic" too. Remove the selected desktop takes it away again.

Its keys are Windows' own: the Windows key opens the Start menu,
Windows+E Explorer, Windows+R Run, Windows+D the desktop, Alt+Tab
switches windows, Windows+L locks the computer, Control+Alt+Delete opens
LinDeck Security (Lock Computer, Log Off, Shut Down, Change Password, Task
Manager), and Control+Shift+Escape opens Task Manager. Sona's own keys
(such as the Super key menu and Control+Alt+N) are not in it; Linda's
keys are.

On Sona it works with Sona's own parts:
- The screen reader is the one you chose in Sona Manager, Speech, started
  by Sona as in its other desktops, so only one ever talks. An account
  with accessibility off gets none.
- The lock screen (Windows+L) asks for your password, if your account
  has one; without one, Enter unlocks it.
- Control Panel's Add or Remove Programs finds, installs and removes
  programs with Sona Manager. Date and Time changes the time zone, and
  Change Password your password, through Sona Manager too. Each may ask
  for your password first, in Sona's password window, and each says in a
  message box how it went.
- Shut Down offers Log off, Shut down (the computer turns off) and
  Restart.
- Command Prompt is the terminal for programs that need one, but only in
  LinDeck Classic: the other desktops keep MATE Terminal.

On Sona on Arch, LinDeck Classic is the lindeck-classic package, which
Sona installs; the Desktops category chooses it, as on NixOS. Sona builds
it from Chase's copy of Aaron's work, with the changes listed in
/usr/share/doc/lindeck-classic/SONA-CHANGES.txt (on NixOS in the package's
share/doc folder).


The Claude Code Window
----------------------

Claude Code is Anthropic's AI helper: you tell it in plain words what you
want done on the computer or in your code, and it does it, asking first.
In a terminal (type claude) its replies scroll by. The Claude Code Window
is the same Claude Code in a window made for screen readers. It is in the
menu under Programming, or type sona-claude.

The window has two parts. The conversation is a plain text that you read
with the arrow keys, like a document. The message box is where you type.

- Enter sends your message. Shift+Enter starts a new line.
- Each reply is read aloud when it is finished. Linda+Alt+A repeats it
  (Orca+Alt+A with Orca).
  The "Read aloud" button chooses what is spoken: replies, everything
  Claude does, or nothing.
- F6 goes between the message box and the conversation. After a new
  reply it puts you at the start of that reply. In the conversation,
  Alt+Up Arrow and Alt+Down Arrow go to the message before or after and
  read it.
- Enter in the conversation opens a link on that line in your web
  browser, such as a GitHub page Claude names. If the line has several
  and the cursor is on none of them, a list asks which.
- Up Arrow in the empty message box brings back the messages you sent
  before; Alt+Up Arrow and Alt+Down Arrow do so at any time. "My
  messages" lists them.
- Enter says "Message sent" with what you wrote. While Claude is
  working, Enter queues the message instead ("Message queued", with what
  you wrote). When Claude finishes, queued messages are sent one at a
  time, each with "Queued message being sent". Escape stops Claude and
  puts queued messages back in the message box.
- Each thing Claude does is said the same way, with the file's name and
  then its folder: "Claude is editing sona.nix, in ~/Projects/Sona",
  "Claude is deleting old.txt, in ~/Documents". When Claude runs tests
  or waits on GitHub's checks, the window says every minute that they
  are still running, and then whether they ended with an error.
- Escape stops Claude while it works. F2 says what it is doing.
- When Claude wants to run a command or change a file, a dialog says
  what it wants to do. Allow lets it once. Allow always stops it asking
  about the same kind of thing, and the dialog says what that covers.
  Deny refuses. When Claude has a question for you, the choices come as
  a dialog too.
- After each reply up to three suggested follow-ups appear as buttons
  right after the message box. Alt+1, Alt+2 and Alt+3 send them. They
  come from a second, small request to Claude, which is given your last
  message and the reply. "Suggest follow-ups" switches this off.
- The other buttons: New conversation, Resume (carry on an earlier
  conversation, also one from the terminal), Model, Permission mode,
  Folder (where Claude works), Commands (Claude Code's slash commands),
  Copy last reply and Save conversation. Each has an Alt key, and F1
  reads all of this in the window.
- Reasoning effort, next to Model (Control+Shift+E): how long Claude
  thinks before it answers. Default is what Claude Code is set to use;
  Low, Medium, High, Extra high and Maximum are offered as the model has
  them. Higher levels think longer and use more of your Claude plan. The
  choice counts from your next message, also in a conversation already
  going. It is passed to Claude Code for this window only (claude
  --effort), and never written to your Claude Code settings. The button
  and F2 say what is chosen.
- Remote Control lets you carry on the conversation from the Claude app
  on your phone, or at claude.ai/code in a web browser, while Claude
  keeps working on this computer with its files. Control+Shift+R, or the
  Remote Control button, turns it on and off; typing /rc or
  /remote-control in the message box does the same, and /rc with a name
  after it gives the conversation that name on your phone. When it is
  on, the window says so: open the Claude app or claude.ai/code and
  choose the conversation. Its link is written in the conversation, and
  Control+Shift+L copies it. What you type on the phone appears in the
  window as "From your phone or the web", and is read aloud; Claude's
  replies are shown and read in the window as always. When it is turned
  off on the phone, or the connection is lost or comes back, that is
  said. The button and F2 say whether it is on. To have it on by itself
  each time Claude Code starts, here and in the terminal, choose "Remote
  Control every time" in Commands (Alt+D); Enter on it again
  turns that off. It is Claude Code's own remoteControlAtStartup setting
  in ~/.claude/settings.json, and the rest of that file is kept. It needs
  Claude Code signed in with a claude.ai account.

It uses your own Claude account. If Claude Code is not signed in yet, the
window says so, and its Sign in button (Alt+I) opens Claude's sign-in
page in your web browser; no terminal is needed. Sona shows a box for the
code the page may give: paste it and press Enter. If the page signs you
in by itself, the box closes by itself. The box also has the page's
address, to open again or copy.

What you chose in the window (folder, model, reasoning effort,
permission mode, what is read aloud) is kept in claude.json in the folder .config/sona in your
home folder. Next to it are claude-history.json, the messages you sent,
and claude-sessions.json, which conversations were started in the
window. The conversations themselves are kept by Claude Code, as always.
Resume lists the ones from the window and from the terminal, not the
ones other programs start in the background.


Claude Chat
-----------

Claude Chat is a plain conversation with Claude, as in the Claude app or
at claude.ai: ask questions, talk things through, have something written
or explained. It is in the menu as Claude Chat, or type sona-claude --chat.
It is the same window as the Claude Code Window (the same keys, replies
read aloud, Resume, Reasoning effort, Copy last reply, Save conversation
and suggested follow-ups), but Claude can't see or change anything on the computer: it
has no files and runs no commands. It can search the web and read web
pages. It uses Claude Code's sign-in, so it comes with your Claude plan
and costs nothing more; the first time, Sign in (Alt+I) opens Claude's
sign-in page in your web browser, as in the Claude Code Window. Its chats are kept apart from the Claude Code Window's
conversations. F1 in the window reads its keys.

The Codex Window
----------------

Codex is OpenAI's AI helper for code, used with your ChatGPT account. In
a terminal (type codex) it has Sona's Codex keys and overlay. The Codex
Window is the same Codex in a window made like the Claude Code Window:
the same two parts, the same keys, the same dialogs, and replies read
aloud the same way. It is in the menu under Programming, or type
sona-codex.

Everything above for the Claude Code Window is true of the Codex Window
too, with Codex in place of Claude. What is Codex's own:

- Permission mode: Read only, Ask before commands, Auto (Codex's own
  choice, where it changes files and runs commands in the folder and
  asks before anything else), or Full access (it never asks; the window
  asks you first whether you mean it).
- Reasoning effort, next to Model: how long Codex thinks before it
  answers.
- Control+Shift+Enter sends a message at once while Codex works, to
  change what it is doing, instead of queuing it.
- Its own buttons, each with a key: Review (Control+Shift+R; a code
  review of the changes not committed, against a branch, of a commit, or
  of what you describe), Show changes (Control+Shift+D; what Codex
  changed, to read, copy or save), Shorten conversation
  (Control+Shift+K), Usage and limits (Control+Shift+L; how much of your
  plan's Codex limits is used, and when they start again), Attach files
  (Control+Shift+A; files and pictures for your next message), Web
  search (Control+Shift+W), Skills (Control+Shift+S), Tool servers
  (Control+Shift+M), Copy conversation (Control+Shift+F; try another
  way and keep this one), Take back (Control+Shift+Z; Codex forgets your
  last message, files stay as they are), Run a command (Control+Shift+X;
  you run it, and Codex sees what it wrote) and Fast mode
  (Control+Shift+T). Write AGENTS.md (Control+Shift+I), Name
  conversation (Control+Shift+N), Archive conversation and Sign out are
  in Commands, which lists all of them with their keys.
- If Codex is not signed in, its Sign in button opens ChatGPT's sign-in
  page in your web browser.
- Codex is the program OpenAI itself hands out, and Sona brings each new
  one. So Codex does not look for new versions itself, and nothing of it
  keeps running after you close it. One command in a terminal is
  different: codex agents, the list of all your conversations. It puts a
  second Codex, 500 MB, into the folder .codex, which stays running and
  updates itself. "codex agents --no-daemon" shows the same list without
  that.

The window and Sona's Codex overlay for the terminal don't get in each
other's way, and a reply is never read twice. What you chose is kept in
codex.json in .config/sona, next to codex-history.json and
codex-sessions.json. Conversations are kept by Codex, so one started in
the window can be carried on in the terminal (codex resume) and the other
way round.


The Antigravity Window
----------------------

Antigravity is Google's AI helper for code, used with your Google
account. In a terminal, type agy. The Antigravity Window is the same
Antigravity in a window made like the Claude Code Window: the same two
parts, the same keys, the same dialogs, and replies read aloud the same
way. It is in the menu under Programming, or type sona-antigravity.

Everything above for the Claude Code Window is true of the Antigravity
Window too, with Antigravity in place of Claude. What is Antigravity's
own:

- Permission mode: Ask first (Antigravity's own choice, following your
  permission settings), Accept edits (it changes files in the folder
  without asking), Plan (it plans carefully and shows you the plan
  first), Auto (it works in its sandbox by itself; not every account has
  it yet, and the window says so if yours does not), or Full access (it
  never asks; the window asks you first whether you mean it).
- Reasoning effort, next to Model: how long Antigravity thinks before it
  answers. Which efforts there are depends on the model.
- Its own buttons, each with a key; where the Codex Window has the same
  thing, the key is the same: Show changes (Control+Shift+D), Shorten
  conversation (Control+Shift+K), Usage and account (Control+Shift+L),
  Attach files (Control+Shift+A; files and pictures for your next
  message), Reasoning effort (Control+Shift+E), Commands and skills
  (Control+Shift+S; Antigravity's own, such as /goal, /plan, /browser
  and /grill-me, put in the message box), Tool servers (Control+Shift+M;
  switch on or off, add, remove), Plugins (Control+Shift+P; install,
  switch on or off, uninstall, or bring in Claude Code's), Agent
  (Control+Shift+G; Antigravity's own, or one of yours, from the next
  new conversation), Sandbox (Control+Shift+B; the commands Antigravity
  runs are held in its terminal sandbox), Workspace folders
  (Control+Shift+O; more folders it may work in), Continue last
  conversation (Control+Shift+C), What's new in Antigravity
  (Control+Shift+H) and Open in a terminal (Control+Shift+Y; for what
  only works there: remote agents and projects, /usage, /rewind, /fork).
  Remote control and Sign out are in Commands, which lists all of them
  with their keys, and Antigravity's slash commands after them.
- If Antigravity is not signed in, its Sign in button offers the ways it
  has: your Google account in your web browser (the usual one), Gemini
  Enterprise, or with a code: the web browser opens Google's page, and
  you paste the code it gives in Sona's box. No terminal is needed.
- Suggested follow-ups are off at first in this window, because
  Antigravity keeps each request for them as a conversation of its own.
  "Suggest follow-ups" switches them on; Resume leaves those
  conversations out.

What you chose is kept in antigravity.json in .config/sona, next to
antigravity-history.json and antigravity-sessions.json. Conversations
are kept by Antigravity, so one started in the window can be carried on
in the terminal (/resume, or Open in a terminal) and the other way round.


The Gemini Window
-----------------

Gemini CLI is Google's AI helper for code. It is not installed unless
you add it: Sona Manager, All Software, Made by the Sona team, Gemini
CLI (or "sona add gemini-cli" in a terminal). Then open the Gemini
Window (or type gemini in a terminal): the
same Gemini CLI in a window made like the Claude Code Window, with the
same two parts, the same keys, the same dialogs, and replies read aloud
the same way. It is in the menu under Programming, or type sona-gemini.

Since June 18, 2026, Google no longer lets personal Google accounts, or
Google AI Pro and Ultra, use Gemini CLI. It works with a paid Gemini API
key from Google AI Studio, with Google Cloud (Vertex AI), or with a work
account that has Gemini Code Assist Standard or Enterprise. With a
personal Google account, use the Antigravity Window instead. Vertex AI is
only for people who already use Google Cloud and set it up with its
gcloud program, in a terminal; everyone else uses an API key or a work
account, which need no terminal.

Everything above for the Claude Code Window is true of the Gemini Window
too, with Gemini in place of Claude. What is Gemini's own:

- Permission mode: Ask first (Gemini's own choice), Accept edits (it
  changes files without asking), Plan (it only reads and plans), or
  Allow all (it never asks; the window asks you first whether you mean
  it). Gemini CLI allows Accept edits and Allow all only in folders it
  trusts. When you choose one of them in another folder, the window asks
  whether to trust it; Gemini CLI in a terminal then trusts it too.
- Model: Default is Gemini's own choice (Auto); the list has the models
  Gemini offers you.
- Its own buttons, each with a key; where the other windows have the same
  thing, the key is the same: Show changes (Control+Shift+D), Shorten
  conversation (Control+Shift+K), Usage and account (Control+Shift+L),
  Attach files (Control+Shift+A), Gemini's commands (Control+Shift+S),
  Tool servers (Control+Shift+M; add, remove, switch on or off),
  Extensions (Control+Shift+P; install, update, switch on or off,
  uninstall), Workspace folders (Control+Shift+O), Continue last
  conversation (Control+Shift+C) and Open in a terminal
  (Control+Shift+Y). Sign out is in Commands.
- Sign in offers a Gemini API key, typed into a box that does not show
  it and kept in .gemini/.env in your home folder, where Gemini CLI in a
  terminal finds it too; a work Google account in your web browser; or
  Vertex AI.
- Resume and Continue last conversation carry an earlier conversation
  on in a new one: Gemini is given all that was said in it with your
  next message. Gemini CLI 0.47 loses a conversation it is asked to open
  again from a program, so the window never asks it to. The earlier one
  is kept as it was, and Open in a terminal, This conversation, opens it
  in Gemini CLI itself.

What you chose is kept in gemini.json in .config/sona, next to
gemini-history.json and gemini-sessions.json.


The GPT Window
--------------

GPT is OpenAI's AI. The GPT Window has it work through Codex, OpenAI's
helper for code, as the Codex Window does, but by way of codex-acp,
which lets Codex speak the same language as the Gemini and Grok Windows.
It is not installed unless you add it: Sona Manager, All Software, Made
by the Sona team, GPT Window (or "sona add gpt-window"). It is in the
menu under Programming, or type sona-gpt. Its Codex is the same one, and
as new, as in the Codex Window.

It signs in the way Codex does, and shares that with the Codex Window and
Codex in a terminal: with your ChatGPT account (in your web browser, or
with a code to type on a web page), or with an OpenAI API key, typed into
a box that does not show it.

Everything above for the Claude Code Window is true of the GPT Window
too, with GPT in place of Claude. What is its own:

- Permission mode: Read only, Workspace access (the usual one: it
  changes files in the folder, and asks before anything outside it or on
  the internet), Auto review (it asks only about actions that look
  unsafe), or Full access (it never asks; the window asks you first).
- Reasoning effort, next to Model.
- Its own buttons: Show changes (Control+Shift+D), Shorten conversation
  (Control+Shift+K), Usage and account (Control+Shift+L), Attach files
  (Control+Shift+A), Fast mode (Control+Shift+T; faster answers that use
  more of your limits), Commands and skills (Control+Shift+S), Tool
  servers (Control+Shift+M), Workspace folders (Control+Shift+O),
  Continue last conversation (Control+Shift+C) and Open in a terminal
  (Control+Shift+Y). Reasoning effort (Control+Shift+E) and Sign out are
  in Commands too.

What you chose is kept in gpt.json in .config/sona, next to
gpt-history.json and gpt-sessions.json. Conversations are kept by Codex,
so one started here can be carried on in a terminal (codex resume, or
Open in a terminal) and the other way round.


The Grok Window
---------------

Grok is xAI's AI. The Grok Window has it work as a helper for code
through OpenCode, which reads and changes files, runs commands and looks
on the web; here it is set to use only xAI's models. It is not installed
unless you add it: Sona Manager, All Software, Made by the Sona team,
Grok Window (or "sona add grok-window"). It is in the menu under Programming, or type sona-grok.

Grok needs an xAI API key, which costs money: make one at console.x.ai,
under API Keys. Press Sign in (Alt+I) and paste it. The window checks it
with xAI and keeps it in grok-key in .config/sona, which only you can
read. (XAI_API_KEY, when it is set, is used instead.) Sign out, in
Commands, forgets it.

Everything above for the Claude Code Window is true of the Grok Window
too, with Grok in place of Claude. What is its own:

- Permission mode: Ask first (it asks before it changes files, runs
  commands or uses the web), Accept edits, Plan (it only reads and
  plans), or Allow all (it never asks; the window asks you first).
  Changing between them starts OpenCode again, carrying on the
  conversation.
- Reasoning effort, next to Model. The models are xAI's Grok models.
- Its own buttons: Show changes (Control+Shift+D), Shorten conversation
  (Control+Shift+K), Usage and account (Control+Shift+L; your key, and
  what this conversation has cost), Attach files (Control+Shift+A),
  Commands and skills (Control+Shift+S), Tool servers (Control+Shift+M;
  kept by the window and handed to OpenCode), Workspace folders
  (Control+Shift+O), Continue last conversation (Control+Shift+C) and
  Open in a terminal (Control+Shift+Y; OpenCode's own screen, which is
  harder to use with a screen reader). Reasoning effort
  (Control+Shift+E) and Sign out are in Commands too.
- Grok is given Sona's rules for AI helpers, and told that its replies
  are read aloud.

What you chose is kept in grok.json in .config/sona, next to
grok-history.json and grok-sessions.json. Conversations are kept by
OpenCode, so one started here can be carried on in a terminal
(sona-grok --terminal) and the other way round.


CodeRabbit in the terminal
--------------------------

CodeRabbit is an AI code reviewer. On GitHub it reviews pull requests.
Its terminal program, coderabbit, is part of Sona. It is a tool for
programmers, and has no window: nothing else in Sona needs it, and you
can leave it alone if you don't write programs. Type these in a
terminal, inside a git folder:

- coderabbit auth login: sign in with your CodeRabbit account, once.
- coderabbit review: review the changes you have not sent up yet, in
  plain text.
- coderabbit pullrequest NUMBER --show-prompts: what CodeRabbit found on
  a GitHub pull request, in the form AI helpers such as Claude Code and
  Codex can act on.
- coderabbit doctor: check that everything is ready.

Sona's updates bring new versions of it. Its own "coderabbit update"
can't change the copy Sona installed.


Sona Media Center
-----------------

Radio, podcasts, YouTube, Spotify, SiriusXM, Bandcamp, your music,
audiobooks, described films and CDs in one window. It is in the Main
Menu under Sound and Video. F1 in it lists every key; the main ones:

- Alt and a letter goes to a category, for example Alt+F Favorites,
  Alt+I iHeartRadio, Alt+O Podcasts, Alt+Y YouTube, Alt+M Music
  Library, Alt+Q Spotify, Alt+Z SiriusXM, Alt+K Bandcamp, Alt+L Log.
- Enter plays what is selected. Control+P pauses, Control+S stops,
  Control+I says what is playing, Control+Up and Control+Down change the
  volume, Control+D adds a station to Favorites.
- Control+O plays an address: a radio stream, or a YouTube or other page
  whose sound can be played. Control+Shift+C copies the address of what
  is playing, to send to someone.
- Control+Shift+O plays a file: choose one or more sound or video files
  anywhere on the computer, and they play at once, one after another.
- Show Queue (in the list of categories) is for running a radio show:
  build the running order ahead of time, move songs, play one next, save
  and load it as an M3U8 playlist. Each song that plays is written in a
  play log, one plain text file a day in Music, Shows, Play logs. The
  Menu key or a right click on the list shows everything it can do.
- Crossfade (Media menu, or the Show Queue page): off, or 2 to 10
  seconds of each song fading into the next, for music only. Books,
  podcasts, films, CDs and the radio never overlap.
- SiriusXM needs your own subscription; type your SiriusXM email address
  and password on its page. It uses the same way in as SiriusXM's own
  web player, so it may stop working for a while when SiriusXM changes
  that. SiriusXM channels can't be recorded.
- Bandcamp lists what you bought there and downloads it in FLAC into
  your Music folder. Sign in at bandcamp.com in your web browser first;
  the page then takes that sign in from the browser.
- Spotify plays at 320 kilobits a second for Premium accounts, the best
  Spotify allows players other than its own apps. Its lossless sound
  can't be had outside Spotify's own apps.


Sona Sound Editor: editing a sound file
---------------------------------------

Sona Sound Editor edits one sound file at a time, by ear and with the
keyboard: a recording, a podcast, a voice message, a song. It comes with
Sona Studio, and is in the Main Menu under Sound and Video. It opens
straight into a file: choose one with Control+O, or open a sound file
with it from the file manager. There are no tracks, bars or tempo:
places are said in minutes, seconds and milliseconds. F1 opens its
guide in the web browser; Shift+F1 lists every key.

- Moving: Left and Right a tenth of a second, Control+Left and
  Control+Right a second, Page Up and Page Down ten seconds, Comma and
  Period ten milliseconds, Home and End. Each move says where you are
  and plays a moment there. Control+G goes to a time, Slash says where
  you are.
- Alt+Right and Alt+Left go to the next and previous sound after a
  silence, Alt+Shift+Right and Alt+Shift+Left to the next and previous
  silence: for finding pauses, ums and coughs.
- Space plays from the cursor and stops, Shift+Space stops where it is,
  Control+Space plays the selection, Shift+Comma and Shift+Period play
  the two seconds before and after the cursor.
- [ and ] mark the start and the end of the selection, and say how long
  it is. S says it again, Control+A selects all, Escape clears it.
- Delete takes the selection away and the gap closes. Control+X,
  Control+C and Control+V cut, copy and paste; Control+Shift+V mixes
  what was copied into the sound. Control+T keeps only the selection,
  Control+I inserts silence. Control+R records from the microphone at
  the cursor, and Control+R again stops. Control+Z and Control+Y undo and
  redo, saying what.
- The Effects menu (Alt+C) works on the selection, or on the whole sound
  when nothing is selected: volume in decibels, normalize, fade in, fade
  out, reverse, mono, pitch, tempo, speed, reduce background noise
  (light, medium or strong) and strip silence.
- Control+S writes the changes back over the file, in its own kind; it
  asks once first. Control+Shift+S saves as another file.
- Moves and edits play a moment of sound; Play, Hear a moment of sound
  after each move and Hear each edit turn that off, and the choice is
  kept.


Sona Studio: making music from loops
------------------------------------

An early first version, to try. Sona Studio makes songs the way Logic
does with loops: hear loops, copy one, go to a bar of the song, paste it.
It is in the Main Menu under Sound and Video. It comes with 50 loops
made by Sona itself (drums, bass, keys and synths), played by the free
Surge XT synthesizer and Sona's own drum kit. Every loop follows the
song's tempo, and every loop but the drums follows its key, so loops
always fit together. Loops with the same name at the start ("Pop
chords", "Pop bass", "Pop pad") are made to be played together.

F1 in Sona Studio opens its guide in the web browser: every part of
Sona Studio explained step by step, in sections with headings, starting
with "Start here: your first song in five minutes", and ending with every
key by window. Shift+F1 shows the short list of keys in a window instead. What follows here is a summary.

The menu bar: F10, or Alt pressed and let go alone, opens it at File.
Every command of Sona Studio is in it, each line with its key: File,
Edit, Clip, Song, Track, Mix, Tools, View and Help, opened straight away
with Alt+F, Alt+E, Alt+C, Alt+N, Alt+T, Alt+X, Alt+O, Alt+V and Alt+H. No line is
greyed out: one that can't act says why. F3, Find a command: type a few
letters of what you want ("loud", "marker", "control+x"), Down goes to
the commands found, each with its menu and its key, and Enter does one.
View shows and hides parts of the window you don't use (Library, Search
and filters, the list of loops, the Tempo, Key and Time signature boxes,
Messages, the status line); a hidden part leaves the Tab order too, and
the choice is kept.

Words: View, Words chooses how Sona Studio
speaks. Automatic, from the song, is the default: each song speaks the
words of its style, from the genre it was started from (Control+Shift+N)
or from the styles of the first loops and grooves added to it, and says
so once, for example "Jazz words, from your loops". Once decided, a
song's words stay, and are kept in the song file. Song, This song's
words changes them, or decides again. Or choose one way for every song,
which always wins: Producer words (bars, decibels, tracks). Classical
words say measures, parts, dynamics like mezzo forte and tempo markings
like Allegro. Jazz words say bars and beats as counted ("the and of
three"), parts and takes, levels like medium loud, tempos like medium or
up-tempo, keys like "in F", chord symbols like D minor 7, and choruses
when the loop goes round the whole song. Band words say bars, parts and
takes, verse and chorus, levels like medium or loud, tempos like
mid-tempo or upbeat, keys like "in G", chords like E minor or D 7, and
"sitting out" for a muted part. Electronic music and hip hop get producer
words, orchestral and cinematic music classical words, jazz, blues, funk,
soul and gospel jazz words, and pop, rock, country, folk, Latin, reggae
and live or world loops band words. A choice made before stays as it was.

Tab moves between Library (it was called Loop kinds), Loops, Song,
Tempo, Key, Time signature and Messages (and Search and the filters, for
recorded loops). Alt+B (or Alt+K) goes straight to Library, Alt+R to
Search, Alt+L to Loops, Alt+S to Song, Alt+P to Tempo (it was Alt+E,
which now opens Edit), Alt+Y to Key, Alt+M to Time signature and Alt+A
to Messages (they shared Alt+M before). The main keys:

- In Loops: Up and Down play each loop (a recorded loop as it was
  recorded; it follows the song's tempo and key once pasted);
  Space or Escape stops it. Control+C copies the loop.
- While the song plays, Up and Down in Loops play each loop (and each
  groove) along with the song, in time, as it would sound pasted in: from
  the next bar line (a loop shorter than a bar: the next beat), at the
  song's tempo, a little under the song's level. Another loop takes over
  on its own next bar line. Escape stops the loop and the song plays on;
  Space stops both. P in Loops switches this off and on (then a loop
  stops the song and plays alone, as before); Control+Up and
  Control+Down make previews louder and quieter. The View menu has
  these and "Previews follow the song's key".
- In Song: Up and Down go through the tracks, each saying what it has at
  the playhead. Left and Right move the playhead a bar and say the bar
  number; Control+Left and Control+Right move it a beat. Home and End go
  to the start and the end of the song.
- Control+V pastes the copied loop at the playhead, on the track you are
  on. Where that track already has a loop, it goes on right after it, so
  pressing Control+V again and again carries the track on, and Sona
  Studio says where it went. It need not be the loop the track started
  with: any loop of notes goes on any track of notes and is played by
  that track's sound (a bass line pasted on the piano track is played
  by the piano), any drum loop goes on a drum track, and any recorded
  loop goes on a track of recorded loops. What a track can't play goes
  on a track with its own sound, and Sona Studio says why, for example
  "Pasted Basic beat on Drum kit, bars 5 to 8. A drum loop can't go on
  Electric piano: it has no drums."
- Control+T pastes the copied loop on a new track, with its own sound:
  to lay a loop on top of another one, or to give a bass line a bass of
  its own. It is in the track's menu too (Enter on the track).
  Control+Shift+V asks how many times to paste a loop, one after
  another. Control+G goes to a bar. In Song, Control+X cuts the loop or
  part at the playhead: it is copied, and taken away.
- Time signatures. A new song is in four-four. The Time signature box,
  after Key, sets the whole song's time (4/4, 3/4, 2/4, 6/8, 12/8, 9/8,
  2/2, 5/4, 7/8 and more, Grouped for additive rhythms like 2+2+3/8 or
  3+2/4, or Other). Control+Shift+T sets the time from the playhead's
  bar on: type 1 to 32 over 1 to 64 (like 3/4, 11/32, or tuplet bottoms
  like 4/3, 5/6 and 7/12), or a grouped time like 2+2+3/8, and Sona
  Studio says, for example, "Now in three-four time from bar 9" or
  "seven-eight time as two plus two plus three". Both standard and
  grouped time signatures are in the Song menu too, and Control+Z undoes
  them. Six-eight, nine-eight and twelve-eight are counted in dotted
  quarters, each three eighths; grouped times are counted by their
  groups; two-two in half notes; ungrouped seven-eight in eighths. Bars,
  beats, Control+Left and Right, the loop marks, inserting and copying
  bars, the count-in before recording, the click (a higher click on each
  bar's first beat, and the first note of each dotted beat or group
  louder) and MIDI files all follow it. Sona Studio's own loops and the
  loop library's are in four-four: pasted into a song in another time,
  Sona Studio says so and how many times to paste one so it ends on a
  bar line.
- W says what is at the playhead on every track, for example "Bar 9:
  Drum kit, Basic beat; Electric bass, Pop bass". T says the tempo where
  you are (and the next tempo change), the key, the time signature and
  where you are.
- Tempo changes. Shift+T sets a tempo change at the playhead: type the
  tempo (20 to 400, decimals too, like 92.5), then choose "At once" or
  "Gradually, over some bars" and how many bars. Sona Studio says it,
  for example "Bar 29: slowing down to 80 beats a minute over 4 bars".
  Control+Shift+P lists the tempo changes: Enter changes one, Delete
  takes it away. Inside a gradual change T says "slowing down, now 95
  beats a minute, to 80 by bar 33". Notes, loops (recorded loops are
  stretched piece by piece), the click, the count-in, Auto pan,
  recordings and the exported sound file all follow the tempo where they
  are. Classical words say ritardando, accelerando and a tempo.
- Markers: Control+J puts a marker at the playhead (while the song plays,
  where it is), named Marker 1, Marker 2 and so on, with no question. J
  and Shift+J in Song go to the next marker and the one before;
  Control+1 to Control+9 go to the first nine. Control+Shift+J lists
  them: Enter goes to one, F2 renames it, Delete takes it away. A marker
  is said when you land on it and as the song plays past it.
- Chord track: Control+Shift+C opens the song's chords as a list (also
  in Song). Type chords (C, Am, F7, Bb maj7, G/B, V7, N.C., or several at
  once like C Am F G or C, Am, F G), pick from the chords of the song's
  key (Down from the box), or press G to guess them from the parts in the
  marked bars or the whole song. Shift+C says the chord at the playhead
  and the next one. Shift+F on a track of notes in Song makes its loops
  and parts follow the chord track without changing them; Shift+F again
  plays them as written. H in the chord track hears the chords on a pad
  while the song plays (never in an export; Song, Sound for hearing the
  chords picks Warm pad, Electric piano or Organ), and Make a track from
  the chords writes them onto a track of their own. Note generators (G in
  Song) use the chord track too. Chords move with inserted, deleted,
  copied and pasted bars, and are saved with the song.
- Space plays from the playhead and stops. Square brackets mark where a
  loop of bars starts and ends ([ at the first bar, ] at the last), and L
  turns that loop on and off. With no bars marked, L loops the whole
  song, from bar 1 to its last bar. Shift+L forgets the marked bars. M mutes a track, S plays it alone (solo).
- Control+Up and Control+Down make the track you are on louder or
  quieter, one decibel a press, and say where it is now, for example
  "Drum kit: 3 decibels quieter". Control+Shift+Up and
  Control+Shift+Down do the same for the whole song. "Normal volume" is
  how a sound comes. A track's line in Song says its volume when it is
  not the normal one. Volumes are saved with the song, and Control+Z
  undoes them.
- Alt+Left and Alt+Right move the track you are on to the left or to
  the right (its "pan"), a step a press: a little left, left, hard
  left, and the same on the right. Alt+Down puts it back in the centre.
  With Shift too, the steps are finer and are said as a number, for
  example "45 percent left". A track's line in Song says where it is
  when it is not in the centre. A sound moved to one side stays as loud
  as it was. It is heard at once while the song plays, saved with the
  song, and in the sound file you export; Control+Z undoes it. The
  whole song stays in the centre. For a sound that moves left and right
  by itself, see Auto pan under effects, below.
- Shift+Up and Shift+Down move the track you are on an octave higher or
  lower: its loops, its parts, and what you play on it with a MIDI
  keyboard or the computer's keys. Sona Studio says where it is now, for
  example "Electric piano: an octave lower", and the track's line in
  Song says it too, until it is back "as it comes". It goes three
  octaves each way. Use it when a sound sits too low or too high: a
  bass line you gave to bells stays low until you move the track up.
  What you record on such a track plays back as you heard it. The Drum
  kit has no octave (its notes are drums), nor has a track of recorded
  loops. It is saved with the song, and Control+Z undoes it.
- Shift+Page Up and Shift+Page Down put the track in another key: each
  press goes to the next note of the song's scale (in a song in C: C, D,
  E, F; in G: G, A, B, C), and Sona Studio says it, for example "Bass:
  in E, 4 half steps higher". Control+Shift+Page Up and Down move it a
  half step. The track's menu, Key, picks one of the twelve keys by name,
  or "As it comes" puts the track back, octaves and all. Like the octave
  it moves the loops, the parts and what you play on the track.
- C turns a click on each beat on and off, with a higher click on the
  first beat of each bar. It is heard while the song plays, not while
  you hear a loop in Loops, and it is never in the sound file you
  export. It is off each time Sona Studio starts.
- Too loud: when the song gets so loud that the sound distorts, Sona
  Studio says so once while it plays, with the bar and by about how
  much, for example "Too loud at bar 9, by about 3 decibels". It says
  it two seconds after it began, so that the number is the most it was
  over in that time. Turn the whole song down by that much with
  Control+Shift+Down, or one track with Control+Down. It speaks again
  only when you changed a volume, or muted a track, and the song is
  still too loud. Exporting checks the sound file too, and says so if
  it is too loud.
- Delete removes the loop at the playhead on the track; Control+Delete
  removes the whole track. Control+Z undoes and says what it undid;
  Control+Y does it again.
- Minus and Plus change the tempo by 5 (the tempo the playhead is in,
  when the song changes tempo); the Tempo and Key fields set them
  exactly.
- Control+S saves the song, Control+O opens one, Control+N starts a new
  one, and Control+E makes a sound file of the whole song (a WAV file,
  until other choices are made with Control+Shift+F). Songs and sound
  files go in Music, Sona Studio. (MIDI files: see "MIDI files" below.)

Bars and sections: a chorus in the middle of a song

A song grows in the middle as well as at its end. These keys work on
the whole song, every track at once, at the bar the playhead is in. The Edit
and Song menus have every one of them; they are also the last line of a
track's menu.

- Control+I inserts empty bars. It asks how many (8, unless you type
  another number). Everything from the playhead's bar on moves that much
  later, on every track, and Sona Studio says, for example, "Inserted 8
  empty bars at bar 17. What was there now starts at bar 25." Fill the
  new bars with other loops; after them the song carries on exactly as
  it did. A loop that began before that bar and ran across it is cut in
  two there: what you heard before the bar stays, and the rest moves on
  with everything else. Sona Studio says which loop that was.
- Control+D deletes bars: it asks how many, takes them out on every
  track, and what came after moves earlier to close the gap. It says
  what went with them.
- Control+B copies bars of the whole song, every track, from the
  playhead's bar. Control+Shift+B pastes them at the playhead: it makes
  room there first, as Control+I does, so nothing is covered. To have a
  chorus again later in the song, copy it once, go to the bar where it
  should come, and press Control+Shift+B.
- Control+H gives the bar at the playhead a name, such as Verse or
  Chorus. A section starts there and runs to the next name. When the
  playhead comes into a section its name is said after the bar number
  ("Bar 17, Chorus"), also while the song plays; T says the section you
  are in. H goes to the next section and Shift+H to the one before.
  Control+Shift+H lists the sections with their bars: Enter goes to
  one, F2 gives it another name, Delete takes the name away.
- On a bar where a section starts, Control+D and Control+B offer the
  length of that section, so deleting or copying a whole chorus is one
  key and Enter. Where bars marked with [ start, they offer those.
- Section names, and the bars marked with [ and ], move with inserted
  and deleted bars. Each of these is undone with Control+Z. Section
  names are saved with the song.
- While Play notes is on, H is a note: use the Song menu then (Alt+N),
  or turn Play notes off with N first.

Mixing: buses, sends, sidechain, automation, export choices, autosave
---------------------------------------------------------------------

- Shift+B makes a bus: a track of its own kind, said "bus", that plays
  no loops and mixes what tracks send to it (one reverb for many tracks,
  a drums bus). It has effects (E), volume, pan, mute and solo. Buses
  stay on when another track is solo ("solo-safe").
- B on a track opens its Sends: A or Insert adds a send to a bus, Left
  and Right make it a decibel quieter or louder, Enter types a level, P
  takes it before or after the track's volume, Delete takes it away. The
  last line is where the track's sound goes: to the whole song, or into
  a bus.
- An effect that can listen to another track (Sona Studio's own
  Compressor, the Calf Sidechain compressor, gate and limiter) has
  "Listens to" as the first line of its settings: Enter there chooses
  the track, for example a kick that ducks the bass.
- A on a track opens its Automation (Shift+A: the whole song's): volume,
  pan, mute, each send, and any setting of its sound or effects that
  moves by itself as the song plays. Each is a list of points, "Bar 9:
  3 decibels quieter, straight line to the next point". Insert or A adds
  a point at the playhead, Left and Right change it, Enter types a value,
  Shift+Left and Shift+Right move it, C chooses a straight line, a
  smooth curve or a jump, Delete takes it away, Control+C and Control+V
  copy and paste points. Control+Shift+A records automation while the
  song plays: what you move (volume, pan, mute, a setting, a MIDI knob)
  is written as points, in touch mode at first (latch and write are in
  the Mix menu, How recording writes).
- Control+Shift+F: export choices, kept with the song: WAV, FLAC, MP3,
  Ogg Vorbis or Opus; 44.1, 48 or 96 kHz; 16, 24 or 32-bit; dither; the
  quality; a loudness target (minus 14 LUFS for streaming and others);
  the whole song, the marked bars or between two markers; and each track
  and each bus as a file of its own.
- Shift+F2 renames a track or bus; Alt+Shift+Up and Alt+Shift+Down move
  it up or down.
- A song with unsaved changes is autosaved every 2 minutes to a file of
  its own, never over your song; if Sona Studio stops without saving, it
  offers the song back the next time. Saving over a song keeps the last
  5 saves in Music, Sona Studio, Backups. Both are changed in the File
  menu: Autosave, Backups kept.

Clips, how loud, exports and templates (ideas from REAPER and OSARA)
-----------------------------------------------------------------------

A clip is one thing on a track: a loop, a part you played, or a
recording.

- Page Down and Page Up in Song go to the next and the previous clip on
  the track you are on, and say its name, its bar and which of how many
  it is, for example "Pop bass, bar 9, clip 3 of 5".
- Shift+Left and Shift+Right move the clip at the playhead a beat earlier
  or later; with Control as well, a bar. The playhead goes with it. A
  clip does not go over another one or before the start of the song.
- Control+K splits the clip at the playhead in two there. Delete then
  takes the half at the playhead away: that is how a recording is
  trimmed. Control+Z undoes either.
- Micro edits, by the nudge amount: one setting for every nudge key, from
  a beat down to a tick (960 ticks to a quarter note). Alt+Comma and
  Alt+Period make it coarser and finer (it starts at a sixteenth note and
  is kept for every song). Comma and Period move the clip at the playhead
  earlier and later; Shift+Comma and Shift+Period slip what is inside it,
  the clip staying where it is; Control+Comma and Control+Period trim its
  start, Control+Shift+Comma and Control+Shift+Period its end. Each says
  exactly where, for example "bar 3, beat 2, plus 12 ticks". Slash says
  where exactly the playhead and the clip are. In the Notes list (F2),
  Shift+Left, Shift+Right, Shift+L and Shift+S go by the nudge amount,
  and G puts the note at a place typed as bar.beat.tick, like 5.2.480.
- Positions as bars, beats and ticks: Alt+Slash (or the View menu) has
  every place said as three numbers, "5, 2, 480", as Pro Tools, Logic and
  Cakewalk show them. Off at first; Alt+Slash again turns it off.
- The loop library's timing was checked: loops that came in late or
  early, or whose tempo or length was a little off, now land on the click.
  I on a loop says "Timing checked", what was put right, or "Timing
  uncertain" (no clear beat: it plays as it came). The Timing filter can
  show only the checked ones.
- Shift+Enter opens the clip's menu (it is also in the track's menu).
  For a recording, a recorded loop or one of My loops it also has: its
  own volume louder and quieter, Normalize (its loudest moment a decibel
  below the top), Fade in and Fade out (from a sixteenth note to 4 bars),
  and As it came. These are kept with the song and go with the clip when
  it is copied. I says them.
- Audio editing, in the Clip menu (Alt+C) and the clip's menu: Alt+[ and
  Alt+] trim the clip's start and end to the playhead; the nudge amount
  goes on past a tick to a grid step, 10 milliseconds and 1 sample; fade
  shapes (even, slow at first, fast at first, S-curve); a crossfade with
  the clip just before (10 to 500 milliseconds); the clip's own volume
  typed in decibels; Reverse; pitch in semitones and cents, its speed
  kept; Phase invert; Mono; stretch a recording to the song's tempo or to
  a length in bars; Strip silence (what counts as silence and for how
  long, as plain choices); Alt+Page Down and Alt+Page Up go from peak to
  peak in the clip, Alt+Home to its loudest moment. Bring in sound files
  at the playhead (several at once each on a track of its own, lined
  up); Bounce this track in place (a recording of it on a new track
  below, the track muted and kept); F freezes the track you are on, or
  unfreezes it. After each edit about three seconds from just before it
  are played, so it is heard; Clip, Hear each edit turns that off. Each
  is undone with Control+Z and saved with the song.
- Shift+Space while the song plays stops it and leaves the playhead where
  it stopped, so a place found by ear can be worked on. Space still stops
  and goes back to where playing began.
- Control+L says how loud the whole song is: the bar of its loudest
  moment and how far below the top that is, and its loudness in LUFS,
  with what streaming services would do with it (they play songs at about
  minus 14). Control+Shift+L says the same of the track you are on,
  alone. Nothing is played aloud: it is measured in a moment.
- F7 opens the Mixer: one line for each track and bus, then the whole
  song, each saying its volume, pan, effects, sends, output, mute and
  solo. Control+Up and Down, Alt and the arrows, M and S work on its lines
  as in Song; E opens a line's effects, B its sends; Enter its channel
  strip: phase invert, stereo width (0 mono to 200 percent) and input
  trim, besides the others. Mix, Pan law chooses how loud the two sides
  are as a track moves (Sona Studio's own stays the first choice).
- Meters, said only when asked: F8 the levels now of the track you are on
  and the whole song (in the Mixer, of its line), Shift+F8 of every line,
  Control+F8 the whole song since playing began (peak, true peak,
  integrated loudness, the loudest moment, the mono check, overs). When
  the song stops, a track that went over is said.
- Sona Studio's own effects, with no pack: Equalizer (named bands, low and
  high cut), Compressor (knee, makeup), Limiter, Gate and expander,
  De-esser, Saturation, Stereo width, High-pass and Low-pass filters (12
  to 48 decibels an octave), Tremolo, Vibrato, Flanger; and channel strips
  for vocal, drums, bass and the whole song, several of them at once,
  already set.
- The File menu also has: Export the marked bars (the bars marked
  with [ and ], as a sound file of their own); Export each track as a
  sound file of its own (in a folder "SONG tracks", each as long as the
  song so they line up in another program); Save as a template (the
  tracks with their sounds, effects, volume and pan, and the tempo and
  key, with nothing on them); and New song from a template. Templates are
  in Music, Sona Studio, Templates.
- Any style of music: Control+Shift+N (or File, New song from a genre)
  makes a new song from one of 31 genres and variants: pop, rock, metal,
  blues (also a slow twelve eight blues), jazz (also a jazz waltz), swing
  and big band, funk, soul and R and B (also a six eight ballad), gospel
  (also a twelve eight ballad), country (also a country waltz),
  bluegrass, folk, salsa, bossa nova, cumbia, reggaeton, reggae, hip hop,
  trap, house, techno, drum and bass, ambient, orchestral and film, a
  string quartet and a minuet. It asks the genre, tempo, key and length
  (the genre's own are offered), then makes the band's tracks with real
  instruments and a calm first arrangement in named sections, written as
  notes in your key. Grooves, in Library, has every genre's drum
  grooves and fills, bass lines, chords and melodies one at a time: Enter
  goes into a genre and a player, Up and Down play each pattern,
  Control+C copies, Control+V pastes on your track, Control+T on a new
  track with the band's instrument, Backspace goes back, I says what it
  is. Each style is in its own time signature: a new waltz song is in
  three-four, the soul ballad in six-eight, the slow blues and the gospel
  ballad in twelve-eight. The last line of Grooves is Played grooves:
  about 8,000 drum grooves and fills played by ten real drummers, kept as
  notes with every hit where it was played (Magenta's Groove MIDI
  Dataset, CC BY 4.0, credited when you export). Enter gets them the
  first time (3 MB), then shows them by style and tempo, said like "Funk,
  96 beats a minute, 4 bars, drummer 3, beat"; two lines at the top show
  beats or fills only, or one length only. Up and Down play them,
  Control+C, Control+V and Control+T as above; they play on the kit of
  the drum track they land on.

Another sound for a track, its settings, and effects

A track starts with the sound of the first loop you paste on it. In Song,
on a track, these open a window each (and Enter or the Menu key on a
track opens a menu with all of them, with playing and recording notes,
and with copy, mute, solo, louder, quieter, an octave higher or lower,
and delete):

- O: Sounds. On the left are the kinds of sound: Sona Studio's own;
  then "Real instruments", 128 of them by family (pianos, organs,
  guitars, basses, strings, brass, reeds, flutes and more); then
  everything in Surge XT, the synthesizer that comes with Sona Studio
  (about 3,000 sounds, by kind: basses, keys, leads, pads and so on);
  then every other instrument plugin on the computer. Four more
  synthesizers come with Sona Studio, each under its own name: Dexed,
  the DX7 synthesizer of the 1980s; Odin2, with about 260 sounds of its
  own ("NAME, preset in GROUP", such as Bass, Pads, Leads, Keys);
  ZynAddSubFX, with 1,150 sounds ("NAME, BANK"); and Vitalium, the free
  version of Vital, which has no sounds of its own: you start from its
  plain sound and shape it with P.
- Sampler, drum sampler, slicer and sound to notes (Tools and Clip menus,
  and Shift+Enter on an audio clip): play any recording or sound file
  across the keys (root note found for you, loop, start and end, attack
  and release; press P on the track to adjust it), build a 16-pad drum kit
  from your own sounds (Enter puts a sound on a pad, H hears it, F2 renames
  it, Delete clears it), slice a recorded loop or drum break at its hits or
  into equal parts onto drum pads with a part to rearrange in F2, or turn a
  melody or tapped rhythm into notes. Press K in the Sampler or Drum
  sampler window to keep an instrument in Music, Sona Studio, My
  instruments, so it appears in Sounds (O) and Library, Instruments for any
  song.
  Tab goes to Search, and again to the sounds of the kind. Up and Down
  play each
  sound with the track's own notes, so you hear what your song would
  sound like; Space stops it or plays it again. Enter takes the sound,
  Escape leaves the track as it was. The track takes the sound's name.
  Words typed in Search find sounds in every kind; Down goes to them.
  A sound you take is made about as loud as the one before it, so your
  song stays balanced. Loops you paste later on a track whose sound you
  chose are played by that sound. A new sound plays the same notes as
  the old one, as high or as low as they were; Shift+Up and Shift+Down
  in Song move the track an octave. A drum track is offered drum kits:
  Sona Studio's own, and five kits of real recorded drums (Black Pearl,
  Red Zeppelin, Blonde Bop, Blonde Bop HotRod, and Buskman's Holiday
  percussion), and four synthesized kits made by Geonkick (Time kit,
  Dark Side of Synth kit, Unfa's kit, Digital samba kit). A drum track
  also has "Synthesized kicks, made by Geonkick": 44 kick drums, each of
  which plays only the kick drum of the loops on its track. Geonkick's
  kits and most of its kicks ask for credit when you share a song (CC
  BY); Sona Studio writes the credits file when you export. A track of
  recorded loops has its own sound and none to
  choose. A plugin's own sounds (programs and presets, and VST3 preset
  files in .vst3/presets in your home folder or /usr/share/vst3/presets)
  are listed under its name. When the track has only a few notes, Up
  and Down play a demo made for that kind of instrument (chords, a bass
  line, a tune or a groove, in the song's key); D switches between
  "Hear it with your track's notes" and "Hear its demo", and the choice
  is kept.
- Instruments, the last lines of Library: every sound a track can
  have, to browse like loops. Enter goes into a kind, Backspace goes
  back, Up and Down play each instrument's demo, Search finds them.
  Control+C copies one; in Song, Control+V gives the track you are on
  that sound (a drum kit goes on a drum track), Control+T makes a new
  track with it, and in an empty song Control+V makes that track.
- Sampled instruments: real recorded instruments, free for any music.
  They are downloaded once, when you ask: in Sounds (O), the kind "Get
  sampled instruments" has a line for each collection, with what is in
  it and how big it is; Enter asks, then gets it, and says the progress
  while you go on working (Enter again stops it; what came is kept, and
  it goes on after Sona Studio was closed). Several can be got at the
  same time: Enter on another line starts it too; three are got at once
  and the others wait their turn. Each line says how far it is, and
  progress is said in one sentence for all of them ("3 downloads: 40, 12
  and 5 percent"). The last line, Get everything, gets every collection
  not here yet: it says the whole size and the free room first, and warns
  plainly when it will not fit, but does not refuse. The
  collections: Pianos (about 850 MB: the Salamander concert grand, an
  upright, an old honky-tonk piano, two electric pianos); Guitars,
  basses, organs and drums (about 590 MB: classical and electric guitars,
  ukulele, two basses, four organs, accordion, tenor saxophone, clarinet,
  and MuldjordKit, a real drum kit); Percussion, world instruments and
  synthesizers (about 210 MB); Orchestra (about 2.2 GB, VSCO 2
  Community Edition: strings, brass, woodwinds, harp, orchestral
  percussion, pipe organ); Versilian keyboards (about 1.3 GB, from the
  Versilian Community Sample Library: a Kawai grand, a Yamaha upright,
  five harpsichords, a Renaissance organ, three FM pianos); Versilian
  folk and world instruments (about 760 MB: recorders, ocarina,
  harmonicas, didgeridoo, harps, dan tranh, psaltery, kalimbas, mbiras,
  balafon, vibraphone, marimba, chimes and more); Karoryfer guitars and
  basses (about 900 MB: Growlybass, Emilyguitar, Black and Green
  Guitars); Karoryfer strings, brass and reeds (about 1 GB: a double bass,
  a cello, a tuba, alto and baritone saxophones, bagpipes, String
  Cyborgs); and Osiris piano (about 490 MB). All of these new ones are
  CC0, free for any music. Their instruments are then in
  Sounds as "Sampled instruments: Pianos" and so on; drum kits are
  offered on drum tracks. DrumGizmo kits are there too, one line each:
  big drum kits recorded with a microphone on every drum, played by
  DrumGizmo, which comes with Sona Studio. The DRS kit (a rock and pop
  kit, 2.8 GB to download, about 410 MB stays), MuldjordKit 3 (metal and
  rock, 2.5 GB, about 480 MB stays), Aasimonster (death metal, 2.4 GB,
  about 400 MB stays), CrocellKit (a big metal and rock kit, 5.6 GB to
  download, about 16 GB free needed while it is made ready, about
  1.3 GB stays), the Shitty kit (a raw garage kit, 370 MB) and the
  Sommerhack kit (things that are not drums, 12 MB). When one has downloaded, Sona Studio mixes its microphones into
  left and right and removes what it does not need, which takes a minute
  or so and is said; it is then offered on drum tracks. The Salamander
  piano, MuldjordKit and the DrumGizmo kits ask for credit when you
  share a song (CC BY): Sona Studio writes the credits file when you
  export. A song whose sampled instrument is not on this
  computer says so when it is opened; that track plays its own sound
  meanwhile. They are kept in .local/share/sona-studio/samples in your
  home folder.
- P: the settings of the track's sound, every one of them as a line,
  for example "A Filters: A Filter 1 Cutoff: 454.53 Hz". Surge XT has
  several hundred, so there is a Search field above the list. Left and
  Right make the setting a little lower or higher and say the new
  value; Page Down and Page Up change it more; Home and End go to the
  lowest and the highest; Enter lets you type a value (a number the way
  the line shows it, a name such as "Saw", or a percentage such as
  "50%"); Backspace puts it back. Space plays the song and stops it, so
  you hear the change. Escape closes the window; what you changed is
  kept with the song, and Control+Z then undoes the whole visit.
- E: the effects of the track; Shift+E: the effects of the whole song.
  A adds one: Reverb (the sound of a room), Echo, Tone (bass, middle,
  treble), Compressor (evens out loud and quiet), Chorus, Phaser,
  Low-pass filter, Auto pan, and then every effect plugin on the
  computer. Auto pan moves the sound left and right by itself, in time
  with the song; its two settings are how fast (from once every 4 bars
  to twice a beat) and how wide. Some
  come with Sona Studio: the Dragonfly reverbs (a hall, a room, a
  plate), and Automatic mastering, which belongs on the whole song
  (Shift+E): it makes a finished song even and loud enough by itself.
  Effects work one after another. Enter opens an effect's settings,
  the same kind of list as above. B switches an effect off and on
  without taking
  it away, Alt+Up and Alt+Down move it earlier or later, Delete takes
  it away. Each of these can be undone.

F1 in each of these windows says its keys. Sounds and effects are kept
in the song file, and they are in the sound file you export. What you
play on a MIDI keyboard or on the computer's keys, and the parts you
record, are played by the sound the track has, through its effects.
While Play notes is on, the letters play notes, E, O and P among them:
open Sounds, Settings and Effects from the track's menu then (Enter or
the Menu key), or turn Play notes off with N first.

Plugins: Sona Studio uses instruments and effects in the VST3, CLAP, LV2
and VST2 formats. It finds those installed with Sona Manager, and those
you put in these folders in your home folder: .vst3 (VST3), .clap (CLAP,
files that end in .clap), .lv2 (LV2), and .vst or .lxvst (VST2 for Linux:
files that end in .so). A plugin that is there in more than one format is
offered once: VST3 first, then CLAP, then LV2, then VST2. A VST2
plugin's own programs (its presets) are sounds in the Sounds window, as
any plugin's are. CLAP plugins run natively with their settings, saved
state, automation and crash guard, and are scanned in a separate process.
The first time you open
the Sounds window or the Effects window, Sona Studio looks for plugins
by itself, and says "Looking for plugins." if that takes more than a
moment. F5 in the Sounds window
or the Effects window looks for new ones and says what it found. A
plugin that crashes, or never answers, while it is being looked at is
left out and named; the song plays on meanwhile. Shift+F5 also tries
those again. If a song uses a
plugin that is not on this computer, Sona Studio says which one when
the song is opened, and plays the rest. Plugins you buy that are made for
Linux, such as Pianoteq or the u-he synthesizers, work the same way: put
them in .vst3 or .lv2 in your home folder and press F5. Kontakt does not
work (it is made for Windows and Mac, and is used through its own
window), but many Kontakt libraries also come as SFZ files, which sfizz
plays: the sampled instruments above are SFZ too.

More effects: seven packs of free effects can be added when you want
them (they are not installed at first, and not on the install disc). In
the Effects window (E or Shift+E), press A; the line above "Windows
plugins..." at the end of the list is "Get more effects...". Enter on it
lists the packs, each with whether it is installed, its size and what is
in it:
- Studio effects: LSP (about 105 MB): compressors, limiters, gates,
  expanders, de-essers, equalizers, multiband dynamics, delays, chorus,
  flanger, phaser.
- Studio effects: Calf (about 150 MB): reverb, vintage delay, compressor,
  equalizers, chorus, rotary speaker, tape, saturator, vinyl and more.
- Studio effects: x42 (about 110 MB): an equalizer, a peak limiter, a
  compressor, autotune, stereo balance.
- Studio effects: Airwindows (about 45 MB): about 180 small effects.
- Studio effects: Chow (about 95 MB): tape machine, phaser, Centaur
  overdrive.
- Studio effects: ZamAudio (about 70 MB): ZamVerb (a convolution reverb
  with real rooms built in), a maximizer, compressors, equalizers and
  more.
- Studio effects: Guitar (about 65 MB): Guitarix and GxPlugins, guitar
  and bass amplifiers, cabinets and pedals.
Enter installs the one that is chosen, as Sona Manager does (the
password window asks first, if your computer needs a password); Alt+A,
Install all packs, installs every one not installed, after saying the
whole size and the free room. Sona
Studio says how far it has got, then looks for the new effects by
itself and says how many came, for example "18 new effects in the list
of effects to add". Delete removes a pack again. The most useful effects
of each pack have a plain name and say what they do, such as "LSP
Compressor (evens out loud and quiet)", and come first in the list. The
packs are also in Sona Manager's All Software, under Making audio
and video, or: sona add sona-studio-effects-lsp (or calf, x42,
airwindows, chow, zam, guitar).

More instruments: in the Sounds window (O), the last kind but one is
"Get more instruments...". Enter on it lists packs of free instruments,
each with whether it is installed, its size and what is in it; Enter
installs one as Sona Manager does, Delete removes it, Alt+A installs all
that are not installed (after saying the whole size and the free room):
- Studio instruments: OB-Xd and TAL-NoiseMaker (about 75 MB): two
  analog-style synthesizers and Wolpertinger; TAL-NoiseMaker's 347 sounds
  are named by kind ("Dirty Snow, lead"), basses first.
- Studio instruments: String Machine (about 50 MB): the string ensemble
  keyboards of the 1970s, 18 sounds.
- Studio instruments: Helm (about 150 MB): a synthesizer with 274
  sounds, by kind.
- Studio instruments: JC303 acid bass (about 80 MB): the TB-303 bass.
- Studio instruments: synthv1 (about 690 MB, it brings Qt): a classic
  two-oscillator synthesizer with many settings.
- Studio instruments: FluidR3 sound set (about 220 MB) and MuseScore
  General sound set (about 285 MB): other recordings for the 128 Real
  instruments. The kind just before the Real instruments, "Real
  instruments' sound set", chooses which set they come from (GeneralUser
  GS, which comes with Sona Studio, at first). The choice is yours, for
  every song; a track keeps the set it was given. A song whose set is not
  on this computer plays GeneralUser GS and says so when it is opened.
After installing, Sona Studio looks for the new instruments and says
how many came; after removing one, its instruments leave the list when
Sona Studio is opened again. The packs are also in Sona Manager's
All Software, under Making audio and video, or: sona add
sona-studio-instruments-helm (or obxd-tal, string-machine, jc303,
synthv1, gm-fluidr3, gm-musescore).

Hardware MIDI output and MIDI clock: Shift+O on a track in Song (also in
Track and the track's menu) routes that track's notes and live playing to
a connected hardware synthesizer or drum machine on a chosen MIDI channel
(1 to 16), with optional program and bank, and a switch to keep or silence
the track's own software sound. Tools, MIDI clock to hardware sends 24
pulses per quarter note MIDI clock (following tempo changes) and Start,
Stop and Continue messages to chosen MIDI outputs. Tools, All notes off
(hardware MIDI panic) silences stuck notes on every hardware MIDI output.

Windows plugins: instruments and effects made for Windows, in the VST3
or the VST2 format, can be used too. They run in Wine, through a program called
yabridge. This needs an extra program that is not installed by itself,
because it takes about 1.9 GB: in Sona Manager, go to All Software,
and under Making audio and video choose "Windows plugins for Sona
Studio". In Sona Studio, the last line of the kinds in the Sounds window
(O), and the last line of the effects to add in the Effects window (E,
then A), is "Windows plugins...". Enter on it opens a small window:
- When the extra program is not installed, the window says so and how
  to get it, and has a button that opens Sona Manager on All
  Software. Press Look again, or F5, when it is installed.
- When it is, the window lists your Windows plugins. A adds one, and
  asks where it comes from: an installer (.exe or .msi) or a zip file;
  an installer, going through its own window; or a folder. A VST2
  plugin's .dll file can also be chosen on its own. From a zip file or a
  folder, Sona Studio takes whatever in it ends in .vst3, and each .dll
  that is a VST2 plugin (not the other .dll files beside it). An
  installer is run without showing its window when it is of a kind that
  can be; Sona Studio then says whether a plugin appeared. If none did,
  add it again the second way: the installer's own window opens, which
  is a Windows window that the screen reader reads; choose the 64-bit
  VST3 version there if it asks (VST2 works too), and leave the folder
  as it suggests. The
  first time, Wine needs a minute to get ready.
- Sona Studio then looks for the plugin and says whether it can be used,
  for example "Glass Pad is ready: an instrument." In the list, a VST2
  plugin has "(VST2)" after its name. It is then among the
  kinds of sound, or the effects to add, with "(Windows)" after its name
  in the Sounds window.
- Delete removes the plugin that is chosen, after asking. Songs that
  use it then play without it. F5 makes the plugins ready again and
  looks for them.
Sona Studio keeps Windows plugins in a Wine folder of its own (in your
home folder, .local/share/sona-studio/wine), apart from your games and
other Windows programs. VST2 plugins go in its folder Program Files,
VstPlugins, which installers are told about; Sona Studio also looks in
the other usual VST2 folders there. Only 64-bit plugins can be used. Not every Windows plugin works this way, and plugins with strong
copy protection often do not. If the Windows side of
a plugin crashes, Sona Studio deals with it as with any plugin that
crashes (below).

If a plugin crashes: plugins are programs by other people, and one that
crashes while your song plays, or while it is loaded, stops Sona Studio's
sound engine. So does one that stops answering while the song plays: the
sound would stop for good, so after fifteen seconds Sona Studio treats
it the same way, and says "stopped answering" instead of "crashed". Your
song is not in that engine, and is never lost. Sona
Studio starts the engine again by itself, switches that plugin off in
your song, and says so in one sentence, for example "The plugin Fuzz
crashed. Sona Studio started its sound engine again and switched Fuzz
off on Electric piano. Your song is safe." The song is stopped; Space
plays it again, without that plugin.
- An effect that crashed stays in the Effects window, as "switched off
  after it crashed". B switches it on again when you want to try it
  once more.
- An instrument that crashed is set aside, with its settings. Its track
  plays Sona Studio's own sound meanwhile, and its line in Song says
  "its sound NAME crashed and is switched off". The track's menu (Enter)
  has "Switch NAME on again"; taking the same sound again in the Sounds
  window (O) does the same.
- A plugin that crashes while you are only hearing it in the Sounds
  window changes nothing in your song. Sona Studio leaves that plugin
  alone until it is opened again.
All of this is kept with the song and can be undone. If the engine stops
again right away and Sona Studio cannot tell why, or three times in a
row, it stops trying, and asks you to save the song (Control+S) and to
close Sona Studio and open it again.

The loop library: about 8,000 recorded loops

Besides its own loops, Sona Studio can have about 8,000 loops recorded
by people (drums, bass, keys, guitar, synths, pads, vocals and other
sounds), from the Freesound Loop Dataset. They are not part of Sona: in
Library, the last line is "Get the loop library"; press Enter on it (or
Tools, Get the loop library).
It is downloaded once from Zenodo, a research archive: 8.8 GB. Then the
loops are unpacked and made ready, which takes a few minutes, and the
download is removed; about 4 GB stays. While it is made it needs about
13 GB free; Sona Studio says so first if there is not enough room.
Progress is said every 5 percent, and you can go on making music
meanwhile. Enter on that line again stops it; if Sona Studio is closed
while it downloads, it goes on from where it was the next time.

Only loops that anyone may use in songs are kept: those given to
everyone (CC0) and those that ask to be credited (CC BY). When you export
a song that uses loops of the second kind, Sona Studio also writes NAME
credits.txt next to the sound file. If you share the song, put those
credits with it, for example in its description.

- In Library, the recorded loops come after Sona Studio's own, one
  line for each kind of instrument, and "All recorded loops".
- Then come Search, Style, Tempo, Key and Sort. Type words in Search (a
  name, an instrument, a style, who made it); Down or Enter goes to the
  loops found. Tempo can be "Near the song's tempo".
- Each line says the name, the instrument, the tempo, the key and the
  length, for example "Funky guitar riff, Guitar, 96 beats a minute, A
  minor, 2 bars". A long list shows 200 at a time; Enter on the last
  line, "More loops", shows the next ones.
- Up and Down play each loop as it was recorded, at its own speed and
  key. Pasted in the song, it plays at the song's tempo and in the
  song's key (never moved more than 6 semitones, and drums never). K,
  anywhere, turns the key part off and on: then recorded loops keep
  their own key.
- I says who made the loop, its licence, its style and its Freesound
  page. In Song, I says it for the loop at the playhead.
- Control+C and Control+V copy and paste them like any loop; they go on
  tracks called Recorded drums, Recorded bass and so on.
- A song that uses a recorded loop that is not on this computer (for
  example a song from someone else) says which loops are missing when it
  is opened; the rest plays, and nothing is lost when it is saved.

Your own loops: put .wav, .flac, .ogg or .mp3 files in Music, Sona
Studio, My loops (the folder is there already), and they are in Loop
kinds under My loops. A tempo in the file name, like "Funk 95 bpm.wav"
or "120BPM beat.flac", makes a loop follow the song's tempo. Without one
it plays once, as it is.

Playing notes, and recording what you play

A MIDI keyboard works as soon as it is plugged in, before or after Sona
Studio starts. Sona Studio says "MIDI keyboard connected" and its name.
From then on its keys play the track you are on in Song, through that
track's instrument, whether the song is playing or not. Its pedal, pitch
bend and modulation wheel work too. On the Drum kit track the keys hit
the drums. A track of recorded loops has no instrument, and Sona Studio
says so. Control+M says which keyboards are connected.

No MIDI keyboard? In Song, N turns "Play notes" on: the computer's keys
become a piano for the track you are on.

- The middle row of letters, A S D F G H J K, is the white keys from C.
  W, E, T, Y and U, in the row above, are the black keys between them.
  L and the semicolon go on up, with O and P as their black keys.
- Z and X move the keys an octave down and up. V and C move where the
  keys start, up and down by a note name: the A key plays C; press V and
  it plays D, then E, F, G, A, B and C an octave up. With Shift, a half
  step (C sharp). The other keys move with it, so every note can be
  reached; Sona Studio says "The A key is D 4". Only the computer's keys
  move, not the track. Comma and period play softer and louder.
- Several keys together make a chord. (Some computer keyboards can't
  tell more than a few keys held down at once.)
- On the Drum kit track the middle row hits the drums: A kick, S snare,
  D closed hi-hat, F open hi-hat, G clap, H and J toms, K crash, L ride.
- Space, the arrow keys, C for the click and M for mute still do what
  they always do. N or Escape turns Play notes off; so does leaving
  Song.
- In a song with no tracks yet, N first makes a track to play on: with
  the sound of the loop you copied or chose in Loops, or else an
  electric piano.

F4 turns "say notes" on and off: each note is said as you play it ("C
4"), and a chord by its name ("C major"). It is off unless you turn it
on, because speech always comes a moment after the music.

Touch pads: Control+Shift+D (or Tools, Touch pads) opens pads to play
with your fingers on a touchscreen, several at once, or with the mouse or
the keys. They play the track you were on in Song. F11 fills the screen
with them; F1 says the keys; Escape closes. Four pages: Alt+D Drum pads,
Alt+X the XY pad, Alt+N the notes pad, Alt+B drum pads and XY pad side by
side.

- Drum pads: 16 pads, pad 1 at the bottom left. On a drum track each is a
  drum, on another track a note of the song's scale. Struck higher up a
  pad is louder (or by how hard it is pressed, if the touchscreen tells).
  Keys: Z X C V pads 1 to 4, A S D F 5 to 8, Q W E R 9 to 12, 1 2 3 4 13
  to 16, held as long as the key. Comma and period: softer and louder.
  Each pad is a button the screen reader reads, "Pad 1, kick".
- The XY pad: one finger on a square moves two settings. At first the
  filter of the Touch effects (across: how open, up: how much it rings);
  the Effect drop-down (Alt+E) also has Echo, Beat repeat (a stutter) and
  Gate, all in time with the song, or Settings you choose (Alt+A for
  across and Alt+P for up: any setting of the track's sound, its effects
  or the whole song's effects). On (Alt+O): the whole song, or this track.
  The first move adds the Touch effects there and says so (Control+Z
  takes them away); at rest they leave the sound exactly as it was.
  Lifting the finger (Alt+L) goes back to the start, or holds. Slash, or
  a tap with a second finger, says where the point is: "cutoff 60
  percent, resonance 30 percent". From the keys: the arrow keys move the
  point while held (Shift slower, Control faster); letting go is lifting
  the finger.
- The notes pad: two rows of 8 notes of the song's scale, the upper an
  octave higher. A finger sliding along a row plays each note it comes
  to. Keys: A to K the lower row, Q to I the upper; Z and X an octave
  down and up.
- Control+R records what you play on the pads into the track, as R in
  Song does, and the XY pad's moves as automation; Space or Control+R
  stops. With automation recording on (Control+Shift+A), the XY pad's
  moves are written whenever the song plays.

Recording: R, in Song, records what you play on the track you are on,
from the bar the playhead is in. You hear four clicks, one bar, and then
it records, while the rest of the song plays along. After the four
clicks the click is on or off as you set it with C. Space or R ends the
recording. Sona Studio then says, for example, "Recorded 14 notes on
Electric piano, bars 5 to 8".

- What you recorded is a part. It sits on the track like a loop: Left
  and Right find it, W names it, Delete removes it, and Control+Z undoes
  the recording.
- If the track already has a loop where you played, the part goes on a
  new track with the same sound, and Sona Studio says so.
- Notes land where you played them. Q quantizes the part at the
  playhead: at first every note moves to the nearest sixteenth note.
  Shift+Q chooses the grid (quarter to thirty-second notes, or
  triplets), the strength (100 percent onto the grid, 50 half way) and
  the swing (0 to 75 percent; 33 is a triplet shuffle); the song keeps
  the choice for Q. U humanizes the part: each note a few milliseconds
  earlier or later and a little softer or harder, the same every time;
  Shift+U chooses how much. Control+Z brings your own timing back.
- Control+C in Song copies the loop or part at the playhead on the track
  you are on; Control+V pastes it at another bar, as with loops.
- A part keeps its own notes when you change the song's key. It follows
  the tempo.
- Notes are recorded, and how hard you played them. A note held by the
  pedal is as long as the pedal held it. Pitch bend and the modulation
  wheel are heard while you play, but they are not recorded.

Notes as a list: F2, in Song, opens the notes of the part at the
playhead, one line for each note, said the way a musician would say it:
"C 4, bar 1 beat 2, a quarter note, loud".

- Up and Down go through the notes, and each is played as you come to
  it. Space plays it again.
- Left and Right move the note earlier and later by a sixteenth note.
- U and D move it up and down a semitone; with Shift, an octave. On the
  Drum kit track they go to the next and the previous drum.
- L and S make it longer and shorter. Plus and Minus make it louder and
  softer.
- A adds a note after the one you are on. A key played on a MIDI
  keyboard adds that note, so a tune can be put in one note at a time.
- Delete removes the note. Escape closes the list; one Control+Z then
  takes back everything you changed there.
- E (or Shift+Insert) adds a controller (sustain pedal, modulation,
  expression and the rest), a pitch bend or a program change. Each is a
  line too, like "Sustain pedal down, bar 2 beat 1": Left and Right move
  it, U and D change it, Enter types its value, Delete removes it. They
  are played with the part and kept in MIDI files.
- K: each note says its scale degree ("the 3rd of the scale"), or not.

F2 on one of Sona Studio's own loops shows its notes too. If you change
them, that loop becomes a part of this song, with the notes it has now.

MIDI tools, in Song, on the track you are on (also in its menu, Enter).
They write notes in the song's scale, at the playhead or in the bars
marked with [ and ], and each is one Control+Z. Their windows have Hear
it (Alt+H): it plays the change with the song before you keep it.

- D: a hi-hat roll, the quick trap "brrr": its rate (sixteenths to
  sixty-fourths, triplets, or a ratchet that speeds up), length, drum or
  note, velocity shape, pitch rising or falling, and a pan sweep, from
  the left into the centre at first, written as pan automation. With a
  sweep it goes on a track of its own, so only the roll moves. Presets:
  trap roll, triplet roll, ratchet, build-up, 808 roll. Shift+D: the last
  roll again.
- G: generate a rhythm, a Euclidean rhythm, an arpeggio, a chord
  progression of a mood, a melody or a bass line. The same take number
  makes the same notes; Shift+G makes the next take.
- X: transform the part at the playhead: transpose, move by scale steps,
  invert, reverse, twice as long or half, legato, staccato, randomise,
  strum, velocity rising, falling or swelling, snap to the scale,
  arpeggiate.
- V: a variation of the part or groove at the playhead; V again for the
  next.
- Shift+K: the song's scale on its key (dorian, pentatonics, blues and
  more), snapping the notes played with N to it, and scale degrees in
  the Notes list.

Grooves (Loop kinds) now have ten drum grooves and roll fills, eight
bass lines, eight chord patterns and six tunes for every genre's players.

Knobs, sliders and buttons of a MIDI controller

A MIDI keyboard or controller with knobs, sliders or buttons can turn the
settings of a sound or an effect, and start and stop the song.

- A knob for a setting: open the settings of a track's sound (P) or of
  an effect (Enter on it in Effects), go to a setting, and press L. Sona
  Studio says "Move a knob or a slider on your MIDI controller". Move
  one, and it says, for example, "Knob 74 on Launchkey now turns Filter
  Cutoff". From then on that knob turns that setting, over its whole
  range, whichever track you are on and whether the song plays or not.
  A moment after you stop turning, Sona Studio says the new value once.
  The setting's line shows its knob ("... , knob 74").
- L again on that setting, or Shift+Delete, takes the knob away. Escape
  stops learning. A knob has one job: learned for another setting, it
  leaves the first.
- Knobs are kept with the song, on the sound or the effect they belong
  to, and what a knob changed is kept too and undone with Control+Z.
- Control+Shift+M opens MIDI controls. Its first list is the buttons
  for every song: Play and stop, Record, Click on and off, Go to the
  start. Enter on a line, then press a button, a pad or a key on your
  controller: that button does that from now on, in every song. Delete
  takes it away. Its second list (Tab) is the knobs set in this song,
  for example "Knob 74: Electric piano, Filter Cutoff"; Enter or Delete
  on one takes it away.
- If your controller has Play, Stop and Record buttons that send the
  standard messages (MIDI Machine Control), they work without learning.
- A knob or button that has a job no longer plays or changes the
  instrument itself.
- Endless knobs (rotary encoders, which send how far they turned, not
  where they are): turn one a few clicks while it is learned, and Sona
  Studio tells it from an ordinary knob by what it sends. It says
  "Endless knob 21 now turns ...", and each click then moves the setting
  a step from where it is.

A mixing desk (Mackie Control): Tools, Control surface chooses a MIDI
device that speaks Mackie Control (Behringer X-Touch, Icon Platform,
PreSonus FaderPort in Mackie mode and others). Its eight strips are
eight tracks: a fader is the volume (said once it rests; touching it
says the track), a knob is pan (pressed: the centre), Mute, Solo, Rec
and Select; the master fader is the whole song. Play, Stop, Record,
Rewind, Fast forward, Cycle (Loop), Click, the arrows and the jog wheel
move about the song; Bank and Channel move the strips along the tracks.
The desk's motor faders, lights and display follow the song. Tools,
Control surface, None makes it an ordinary MIDI device again. Not yet
tried with a real desk.

MPE: on a track, Track, MPE (or F3 and "MPE") lets an MPE controller
(ROLI Seaboard, Osmose, LinnStrument and others) play each note with its
own bend, pressure and slide, on Surge XT (Sona Studio's own sounds) and
Vitalium. It is kept with the song and undone with Control+Z. The
expression is heard while playing; recording keeps the notes only.
Not yet tried with a real MPE controller.

Your own way of working (Tools, Keys; Alt+Shift+M; Control+Alt+Z;
Alt+Shift+V)

- Tools, Keys lists every command with its key. Type to find one; Enter
  and then the new key changes it (Alt+A adds one, Delete leaves it with
  no key, Alt+R puts back its own, Alt+L every key as it came). A key
  another command has is asked about first. Escape keeps both assignments.
  For example, giving Control+5 to Mute leaves the other eight numbered
  marker shortcuts working. Keys the screen reader, the
  Sona desktop or the window keep for themselves (Insert, the number
  pad, Control+Alt with the arrows, Super, Alt+F4, Tab, Escape, F10 and
  the like) can't be given, and Sona Studio says why. The menu bar, Find
  a command, Shift+F1 and the guide show your keys.
- Macros: Alt+Shift+M starts recording; do the commands; Alt+Shift+M
  again and give it a name (and, if you want, a key). Find a command
  (F3) and Tools, Run a macro run it; one Control+Z takes back all it
  changed. Tools, Macros renames, removes, and changes the steps (move,
  remove, add).
- Scripts: small Python files in the scripts folder (Tools, Open the
  scripts folder: .local/share/sona-studio/scripts) change the song:
  tracks, clips, notes of parts, tempo, markers, where you are, and say
  something when they end. They are in Find a command and Tools, Run a
  script, and can be given keys. A script runs apart, on a copy of the
  song, for at most half a minute: one Control+Z takes it back, and one
  that fails changes nothing and says the line and what was wrong. Two
  examples come with Sona Studio; the guide's section 21 lists what a
  script can do.
- Control+Alt+Z, the undo history: every step by name, oldest first;
  Enter on one goes back (or on) to the song as it was after it.
- Alt+Shift+V: how much is said on each move: everything, less (a
  track's line is its name and what is at the playhead; the playhead says
  the bar and a section or marker; mute, solo and volume leave out the
  track's name), or the least (a track's name; the bar's number). View,
  How much is said chooses too. Kept for next time.

MIDI files

Sona Studio reads and writes MIDI files (.mid): the files of notes that
music programs and keyboards pass to one another, and that can be found
for many songs.

- Control+Shift+O imports a MIDI file into the song you have open, from
  the bar the playhead is in. Each track of the file becomes a track of
  the song, with one part holding its notes. (A file that keeps
  everything in one track gets a track for each instrument.) Its drums
  go on a drum track with Sona Studio's drum kit. Every other track gets
  the instrument the file asks for, from the 128 real instruments, and
  is named as the file names it, or else for its instrument. Sona Studio
  then says, for example, "Imported Yesterday.mid: 5 tracks, 812 notes,
  bars 1 to 64". One Control+Z takes the whole import back.
- The tempo: an empty song takes the file's tempo, and its key if the
  file names one. If your song already has loops or parts, Sona Studio
  asks whether to keep the song's tempo or take the file's; either way
  the notes keep their places in the bars.
- If the file changes its tempo on the way, an empty song (or one that
  takes the file's tempo) takes the changes too; a song that keeps its
  own tempo keeps it, and Sona Studio says so. The file's markers become
  the song's. Exporting writes the song's tempo changes (a gradual one as
  small steps, read back as one gradual change) and markers. An empty song takes the file's time
  signatures too, with every change. Imported into a song in another
  time, the song keeps its own, and Sona Studio says the file's bars are
  not the song's. Exporting a MIDI file writes the song's time
  signatures.
- Control+O opens a MIDI file as a new song: the same, into an empty
  song. Control+S then saves it as a Sona Studio song.
- What you imported are parts like those you record: F2 shows their
  notes, Q tidies them, O gives a track another sound, Shift+Up and
  Shift+Down move it an octave, and they can be copied and pasted.
- Control+Shift+E exports your song as a MIDI file: NAME.mid in Music,
  Sona Studio, where the sound file from Control+E goes too. It has one
  track for each track of the song that has notes: its loops as they
  sound in the song's key, its parts, in the octave the track is in,
  with the song's tempo and key. Each track is given the standard
  (General MIDI) instrument it plays, or the nearest to its sound, and
  drums are where other programs expect them. Tracks of recorded loops
  hold sound, not notes, and are left out; so are tracks that are
  muted. Sona Studio says which.

Sending a song, DAWproject and sound from videos

- Control+Shift+K (File, Send a song) packs the song and every sound
  file it uses into one file (NAME.sona-song-package in Music, Sona
  Studio) to send to someone else. Control+O opens a song package,
  unpacking its sounds into Recordings and saying plainly if any paid
  or Windows plugins or free Sona packs are missing on this computer.
- File, Export as a DAWproject writes NAME.dawproject in Music, Sona
  Studio to exchange songs with Bitwig, Studio One, Cubase, REAPER and
  other studios (tracks, buses, volume, pan, mute, solo, sends, tempo
  changes, time signatures, markers, note clips, audio clips and
  automation). Control+O opens a .dawproject file.
- File, Bring in the sound of a video takes the sound out of a video
  file (MP4, MOV, MKV, WebM and more) and places it at the playhead in
  step with the picture. Alt+Shift+T (and T) says the video time
  code at the playhead in hours, minutes, seconds and frames. Song,
  Markers from the video's chapters adds a marker for each chapter.

Recording from a microphone

Sona Studio records your voice, or an instrument, from a microphone or
from any sound input: a headset, a USB microphone, a sound interface, a
line in. Nothing is ever recorded unless you press Control+R, and the
microphone is only open while you check it or record from it.

First check the microphone: Control+Shift+R, anywhere. It lists the
computer's sound inputs by name. The first line, "The computer's
microphone", is whichever one the computer itself uses (the one chosen
in Sona Manager, Sound).

- Up and Down go through the inputs. Enter uses the one you are on from
  now on, and listens to it for three seconds: speak or play as you will
  when you record. Then Sona Studio says "Good level", "Too quiet: move
  closer, or turn the input up", or "Too loud: it distorts". There is no
  meter to look at; this is it. The input's volume is in Sona Manager,
  Sound, in the list of microphones. Listen again after you change
  something.
- If it says "Nothing was heard", the microphone is switched off, muted,
  or not the one you think.
- H turns "Hear yourself while recording" on and off (it is also a
  check box there). It is off unless you turn it on: with speakers
  instead of headphones the microphone would hear itself, and it howls.
  With it on you hear yourself a moment late; many people prefer it
  off.
- Escape closes the list. Your choices are kept.

Then record: in Song, go to the bar where you want to come in, and
press Control+R. You hear four clicks, one bar, and then it records,
while the song plays along. After the four clicks the click is on or
off as you set it with C. Space or Control+R ends the recording (so do
the Stop and Record buttons of a MIDI controller, if you gave it some).
Sona Studio then says, for example, "Recorded 12 seconds on Microphone,
bars 5 to 9". Use headphones, or the microphone records the song as
well.

- The recording goes on the track you are on if that is a Microphone
  track with room there. Recorded again from the same bar, over a
  recording that is there, it becomes a take of that recording (see
  "Several tracks at once, punch, loop recording and takes" below). If
  the track is taken there otherwise, it goes on a new track
  (Microphone 2), and stays where you sang it. From another kind
  of track it goes on a Microphone track with room, or a new one.
- It sits on the track like a loop: Left and Right find it, W names it,
  I says when it was recorded and where its sound file is, Delete
  removes it, Control+C and Control+V copy and paste it, and Control+Z
  undoes the recording.
- It plays as it was recorded. It is not moved when you change the
  song's tempo or key, so set those before you record.
- What you play on the click lands on the beat: Sona Studio takes into
  account how long the sound takes to reach you and to come back. If
  you come in a little early, that is kept too.
- If it was too loud, or came in quiet, Sona Studio says so after the
  recording. If nothing was heard at all, nothing is kept, and it says
  so.
- Each recording is a sound file (WAV) in Music, Sona Studio,
  Recordings, in a folder with the song's name: take 1, take 2 and so
  on. For a song you have not saved yet, the folder has the song's name
  and the time; those recordings stay there when you save the song
  later. Sona Studio never removes a recording's sound file, also not
  when you delete or undo it in the song: remove the ones you don't
  want in Files.
- An exported song (Control+E) has your recordings in it. A song whose
  recording files are gone says which are missing when it is opened;
  the rest plays.
- If the microphone you chose is not plugged in, Sona Studio says so
  and records nothing. It never records from another one instead.
- If a plugin crashes while you record (or the sound engine stops for
  any other reason), what you recorded until about a second before is
  kept and put in the song, and the sentence about the crash ends with
  "The recording from the microphone stopped there, and what came
  before is kept", and where it is. If nothing could be kept, it says
  so.
- Both keys are in the track's menu too, near its end (Enter or the
  Menu key on a track): just before its last line, the whole song's
  menu, so Up twice from its first line reaches them.

Several tracks at once, punch, loop recording and takes

- Shift+R in Song arms the track you are on (again: not armed). With
  tracks armed, Control+R records all of them at once, each from its
  own input, all landing together on the beat. A track of notes that is
  armed records what MIDI keyboards play at the same time. One
  Control+Z takes the whole recording back. With no track armed,
  Control+R records the microphone on the track you are on, as above.
- Shift+I chooses a track's input: the sound input (L listens to it),
  its channels ("Channel 3, mono" for a microphone on a sound
  interface's third input, "Channels 1 and 2, stereo"), and monitoring.
  For a track of notes: the MIDI keyboard it records, and whether a new
  recording over a part is a new take, is merged into it, or replaces
  its notes in those bars.
- Shift+M: monitoring off, on, or automatic (while armed, when the song
  is stopped or recording). You hear the input through the track's
  effects, volume and pan, and Sona Studio says how late it is heard.
  Use headphones. It is never in an exported file.
- Shift+P: punch in and out. Mark bars with [ and ], press Shift+P, and
  Control+R keeps only what comes in between them; what is outside
  stays. Control+Shift+I, Recording options, types the punch points
  (bar.beat.tick, or from the markers), and sets the pre-roll, the
  post-roll and the count-in (none, one or two bars).
- With Loop on, Control+R is loop recording: each time round the marked
  bars is a take, said as it begins ("Take 2").
- Y and Shift+Y in Song: the next take of the recording or part at the
  playhead, and the one before, said with when it was recorded.
- Control+Shift+Y: the Takes window. The takes and the sections of the
  comp as lists: Left and Right choose each section's take, Space hears
  the section with the song, K cuts a section, J joins it to the next,
  Plus and Minus change the crossfades, F flattens the comp into one
  recording. All of it can be undone.
- Shift+W says what is armed and how the next recording goes.


Radio shows with Virtual Cables
-------------------------------

Virtual Cables can send any cable to an Icecast radio server, with the
title of the song that is playing. Open Virtual Cables (Sound and Video
in the menu), select a cable and press S, or use the "Send to Icecast"
button. The first time, it asks for the server, port, mount point, user
name (usually "source") and password; Control+Shift+S, or the "Stream
settings" button, changes them later. A whole address with port and
mount point can be pasted as the server. MP3 at 128 kilobits is the
default. The cable's line says "sending to Icecast" while it is on the
air. If the connection drops it connects again by itself and says so.
A wrong password stops it and says so. It goes on sending when the
window is closed; while the window is closed or in the background, it
tells you of changes in a notification.

Song titles: Sona Media Center, and most other media players, tell the
desktop what they play. Virtual Cables sends "Artist - Title" to the
station each time the song changes, from whichever player started
playing last. A "title between songs" can be set for while nothing
plays. Titles work with MP3 and AAC streams only.

The password is kept apart from the other settings, in a file only you
can read (~/.config/virtual-cables/stream-passwords.json), and is never
on a command line.

Set up a radio show (in the Actions menu, F10, or the button) makes
three cables for a live show with TeamTalk callers. Show: your
microphone and the music (play Sona Media Center into Show Input).
Callers: TeamTalk plays into it, and you hear it. On air: Show and
Callers together; send this one to Icecast. TeamTalk hears Show Output,
so callers never hear themselves come back. If TeamTalk is running, it
is moved there for you; you can also choose a program to play into Show.
Use headphones: speakers would let your microphone pick up the callers.


Station: radio broadcasting
---------------------------

Station is an optional program for people who broadcast: live radio
shows from the terminal, made for screen readers. It has a playlist, a
music library, carts (jingles on the function keys), a link that puts
TeamTalk callers on the air without them hearing themselves back,
recording in several formats, and streaming to an AzuraCast or Icecast
server with song titles.

It is not installed by default. To add it: Sona Manager, All
Software, Made by the Sona team, Station. Or in a terminal: sona add
sona-station. It then appears in the menu under Sound and Video. It is a
text-screen program, so the menu opens it in a text window of its own;
nothing has to be typed to start it. Press h inside it for every key,
one per line, and capital Q to quit. Its guide is
/run/current-system/sw/share/doc/station/README.txt.


SonoBus: playing music and talking together
-------------------------------------------

SonoBus (sonobus.net) sends high-quality sound between people over the
internet with very little delay, so a band can rehearse, or friends can
sing or talk together, each at home. Everyone joins the same "group" by
name, with a password if the group has one. SonoBus's own window cannot
be read by a screen reader, so Sona has a window of its own for it,
called SonoBus in the menu. It runs SonoBus in the background, from
Sona's copy of SonoBus with a control socket
(github.com/sona-linux/sonobus).

It is not installed by default. To add it: Sona Manager, All
Software, Made by the Sona team, SonoBus. Or in a terminal: sona add
sona-sonobus. It then appears in the menu under Sound and Video.

The window has seven parts, from top to bottom: your saved Groups, the
People in the group, Sending, Receiving, Metronome and recording, the
Chat, and Messages. Tab goes through everything, F6 from part to part,
and Alt+1 to Alt+7 straight to one. F10 opens the menus, where each action
has its key written next to it, and F1 lists every key. Every action also
has a control you can see and click.

- Groups: Control+N adds a group: a name for your list, the group name
  everyone uses, the password, your name as the others see it, the server
  (normally aoo.sonobus.net, the free public SonoBus server), and whether
  it is public (anyone on the server can find it). Enter on a group joins
  it, or leaves it. Control+K copies the group's link to send to the
  others (the password is in it), Control+Shift+N adds a group from a
  link, and Control+G shows the public groups of a server.
- People: each line says the person, their volume, their pan, and
  whether you muted them, hear only them (solo) or do not send to them.
  Left and Right change their volume, Shift+Left and Shift+Right their
  pan, M mutes them for you, S is solo, D sends them your sound or not,
  Q is the quality you ask them to send you (kept, and asked again the
  next time), Shift+Q the quality you send them, B their jitter buffer
  (automatic, or fixed in milliseconds), R resets it, P writes them a
  private message. L says their level, delay and packet loss now; they
  are not read out all the time. Alt+Enter or F4 shows all of one
  person's settings together.
- Sending: Control+Shift+S is your send quality: Opus, from 16 to 256
  kilobits a second for each channel (96 is a good choice; less is not
  recommended), or PCM 16, 24 or 32 bit, uncompressed, with the least
  delay and the most network. Control+Shift+O sends in mono or stereo.
  Control+Shift+M mutes your sending, Control+Shift+Up and Down make your
  microphone louder or quieter, Control+Shift+H lets you hear yourself,
  and Alt+Shift+Up and Down change how loud.
- Receiving: Control+Shift+E mutes everyone, Control+Shift+Page Up and
  Page Down make everyone louder or quieter, Control+Shift+B is the jitter
  buffer for people who join, Control+Shift+R resets everyone's buffer,
  and F5 says everyone's level, delay and packet loss.
- Metronome and recording: Control+Shift+K turns the metronome on or off,
  Alt+Shift+Right and Left change its tempo, Alt+Shift+Page Up and Page
  Down its level, and Control+Shift+T lets the others hear it.
  Control+R starts and stops recording, into Music, SonoBus; F7 chooses
  the file format (FLAC, WAV or OGG), 16 or 24 bit, what is recorded (the
  whole mix, the mix without you, only you, or each person in a file of
  their own) and the folder.
- Control+T goes to the message box; Enter sends. New messages are
  spoken. Control+I says where you are and how you send.

SonoBus uses your default microphone and speakers. F8, Sound Device, lets
you choose devices for SonoBus alone, which can be a little faster, and
the buffer size. F9, Options, sets the volume new people start at and a
fixed network port, for a router that forwards one. Use headphones: with
speakers, the others hear themselves back. Your choices are kept: SonoBus
keeps your send quality, levels, buffers, metronome, recording choices and
each person's volume, pan and buffer, in ~/.config/sonobus. The window
keeps your saved groups, with their passwords, and the quality you asked
each person for, in ~/.config/sona/sonobus.json, which only you can read.

For a group on your own network, sonobus-aooserver (installed with it)
is a connection server of your own: run "sonobus-aooserver -p 10998" on
one computer, and give the others its address as the server, for
example 192.168.1.20:10998.


Sona Chat: Mumble voice chat
----------------------------

Mumble is voice chat on servers with channels: you go into a channel and
talk with everyone in it, or write to them. Sona Chat is a Mumble program
made for screen reader users, based on Barnard by Storm Dragon. It is
the same program as Sona Chat for Windows: since December 23, 2026 its
window runs on the same engine (sona-chat-engine) as the Windows one, so
both have the same features and sound.

Sona Chat in the menu (Internet), or sona-chat, is its window, by Kevin.
It shows the list of channels and people and the log, and the screen
reader speaks what is said: connecting, who joins and leaves, messages,
who mutes or records. The event sounds play on the speakers you chose in
Settings, at the volume you chose there. The first time, Sona's own
server, Sona Community (sonalinux.com), is put first in the server list;
remove it and it stays removed. It comes with Full Sona; if it was
removed, Sona Manager, Installed Programs, Enter on Sona Chat, puts it
back (or in a terminal: sona add barnard).

Barnard in the terminal: "Barnard (terminal Mumble client)" in Sona
Manager, or "sona add barnard-terminal", is the same program for the
text console and SSH (with Fenrir or Speakup) and for scripts: type
barnard, or barnard-ui for its list of servers, or sona-voice-chat to go
straight onto Sona's server. It is not installed by default any more;
Sona Chat's window does not need it. Both use the same servers,
settings and certificate.

On Sona on Arch both are Sona's own packages, built from the same Sona
Chat as on NixOS: sona-chat (the window and its engine) and barnard
(terminal Barnard, barnard-ui and sona-voice-chat, with Sona's changes;
it takes the place of barnard-git). Sona Manager installs them by their
usual names (Sona Chat, and Barnard (terminal Mumble client)), and they
update with Sona's other apps.

Scripts and shortcuts: "sona-chat --talk" turns talking on or off in the
open window. To talk from any program, give it a key in Sona Manager,
Keyboard Shortcuts, Add a shortcut, with the command sona-chat --talk; "sona-chat --command 'say Hello'" gives the window a
command; a line written to the command pipe
$XDG_RUNTIME_DIR/sona-chat/commands does the same. F1 in the window
lists the commands. sona-chat-engine is Sona Chat without a window, for
scripts and bots.

Channel passwords: on a channel you run, the actions menu (Menu key)
has Set channel password and Remove channel password. The password is
typed hidden and has no spaces. Someone who goes to that channel is asked
for the password; the right one is saved for that server, so next time
they go straight in, and a wrong one is not kept. The channel's
administrators always get in. The same menu has Channel information (who
and how many are in it, the limit, links, whether you may enter, the
description), Set channel position (the order of channels), and Link or
Unlink a channel with yours (linked channels hear each other).

Roles and permissions: the Menu key on a registered person has Roles and
permissions. There you make them a server administrator (they can run
every channel) or an administrator of the channel they are in, or take
it away. Permissions for them in that channel: go in, speak, write
messages, make channels, move people, mute and deafen others, kick and
ban, each allowed, denied, or left to the channel's usual rules. "Say
their roles and permissions" reads back what they have. Someone who is
not registered can be registered there first; they need a certificate
(Settings makes one). On the server, Server administrators lists them.

Sound quality: Sona Chat sends at the best quality the server allows, by
itself. Sona's server allows Mumble's best. A stereo microphone is sent
in stereo, other people are heard in stereo, and sound files are played
into the channel in stereo. Noise suppression (F9) takes out fans and
typing. Settings has the packet length and the incoming buffer for a
slow connection.

The window has views; Tab moves between them: Servers (the same list as
barnard-ui), Channels and people, the Log, and the message box. F10
opens the menus, F1 lists every key. Barnard's own keys work anywhere:

- Control+T transmits (talks) or stops. With "Remember transmission
  state" on (Settings), the next connection starts as you left it. With
  "Push to talk" on (Settings), you talk only while you hold Control+T.
- Alt+M mutes yourself, Alt+D deafens yourself, Control+R records, F9 is
  noise suppression, F12 automatic gain control, Control+Shift+Up and
  Down the microphone level, Control+I says where you are.
- F8 is Monitor my audio: while you talk you hear yourself, exactly as
  the others hear you (after the audio quality), to check your level,
  the quality and noise. Shift+F8 is Test my microphone: the same when
  you are not talking or not connected, and nothing is sent. Alt+Shift+Up
  and Down change the monitor volume. The two check boxes and a slider
  under the message box do the same, and so do the Self menu and
  Settings. Both are off until you turn them on; use headphones, as from
  speakers you get an echo.
- In Servers: Enter connects or disconnects, Control+N adds a server, F2
  changes it, Delete removes it.
- In Channels and people: Enter on a channel goes there; Enter on a
  person sends your messages to them privately (Escape in the message
  box goes back to the channel). Left and Right change the volume,
  Backspace resets it, M mutes for you only. The Menu key or Shift+F10
  opens Barnard's actions menu for the line (F10 in Barnard): comments,
  statistics, and for administrators kick, ban, channels and the rest.
- Settings (Control+Comma) has your name on servers, the sound devices,
  event sounds and their volume, push to talk, recording (WAV, FLAC or
  Opus), and whether every log line is spoken. A server with a
  certificate of its own making is offered to be trusted once, by its
  fingerprint, as on Windows. The Log
  menu saves session logs (shared with barnard-ui) and shows past ones;
  the Settings menu makes, shows or imports your certificate.

Sona Chat's settings, and the channel passwords that worked, stay in
~/.barnard.toml (only you can read it), the servers in
~/.config/barnard/servers.conf (only you can read it, as server
passwords are in it), and the window's own choices in
~/.config/sona/barnard.json.

Elten
-----

Elten is the desktop client of EltenLink (elten.link), the social network
for blind people, by Dawid Pieper and the Prowadnica Foundation: forums,
blogs, private messages and voice conferences. It is not installed
unless added: Sona Manager, All Software, or sona add elten. Open it
from Internet in the menu, or type elten in a terminal.

Sona gives you Elten 3 for Linux. The old Elten 2 ran in Wine, but its
updater asks the Elten server for an address that no longer exists, so it
cannot update any more.

- The first start downloads Elten from the Elten server (about 200 MB)
  and checks it against the server's own fingerprint of it. Sona says
  so aloud, and Elten starts by itself when it is ready.
- Elten talks by itself, through Speech Dispatcher, with its own keys and
  sounds. The screen reader has nothing to read while it is open, and
  stays quiet.
- Elten updates itself, as on any computer. No password is asked: Elten
  runs in a private view of the files in which its own folder in your
  home is /opt/elten, where its updater puts the new version.
- Its program files are in ~/.local/share/sona-elten, and your settings,
  login and logs in ~/.local/share/elten. Removing Elten leaves both. To
  start again from a fresh download, delete ~/.local/share/sona-elten.

Tux Typing (talking)
--------------------

Tux Typing is the typing game for children by the Tux4Kids team
(github.com/tux4kids/tuxtype). Sona adds speech to it, through Speech
Dispatcher, so a child who cannot see the screen can play by ear. Open
it from Games in the menu, or type tuxtype in a terminal. The arrow keys,
Enter and Escape are all you need.

What it says:

- Menus and lists: the screen title, then each item as you move to it,
  for example "Comet Zap, 2 of 5". F1 says the keys.
- Lessons and Phrase Typing: the lesson text, the phrase to type, then
  each letter as it is due ("next: capital T"). A wrong key says the key
  you pressed and the key wanted. At the end of a phrase: words per
  minute and accuracy.
- Fish Cascade and Comet Zap: each new word as it appears, then spelled,
  with a short tick from the left or the right speaker where it falls.
  "Hurry" about three seconds before a word lands, the word when you hit
  it, "missed" when one lands, and the level, score and lives. F2 says
  them again. Escape or the Pause key pauses; Space goes back to the game.

Keys in the menus:

- F5 turns speech off (for children who can see the screen) and on.
- F6 and F7 make speech slower or faster.
- F8 and F9 make the games slower or faster while speech is on. They
  start at 70 percent of their normal speed.

These are kept in ~/.tuxtype/settings.txt. In a terminal: tuxtype
--nospeech, tuxtype --speech-rate 20, tuxtype --game-speed 50.

Remove it in Sona Manager, Installed Programs, or with: sona remove
tux-typing. The word list editor does not speak yet.


Windows audio games
-------------------

Sona Manager's Audio Games category sets up a Windows audio game so that
Linda reads it. Give it the game's zip file, its installer or its folder.
The game then appears in the menu under Games.

Every game gets its own Windows folder (a Wine prefix), inside Games in
your home folder. Nothing a game installs or changes can reach another
game or program, and removing a game removes all of it.

If a game doesn't work, select it and choose Fixes for the selected game.
Each fix changes that one game only:

- Read the log from the last time it ran.
- Run it once with a detailed log, to see why it crashes. Read the log
  afterwards; Copy all of it puts it on the clipboard to send to someone.
- Windows version the game sees: Windows XP, 7, 8.1, 10 or 11. Some old
  games only start when they think they are on an older Windows.
- Windows' own voices (SAPI): off or on. Sona turns them off for games
  that talk to a screen reader, because Wine's own voices make some of
  those crash at the start, and Linda reads them anyway. Off also
  switches off Wine's speech part (sapi.dll) for that game, which some
  games, like Raw Life, need to start at all. Turn them on for a game
  that only talks with SAPI voices.
- Speed hack alert fix: off or on. Some games (Ambush, by Altai Studio)
  say "Security Alert, Speed Hack" about half a minute after starting,
  and stop. They are wrong: their cheat check trips over how Wine keeps
  time. The fix gives that one game its own timing file. It is for
  64-bit games.
- Install a part of Windows the game needs: the Visual C++ runtimes, the
  Visual Basic 6 runtime (many older audio games), .NET Framework 4.8,
  DirectX 9 extras, DirectMusic, XACT and XAudio, or DirectShow. These are
  downloaded from Microsoft.
- Run another installer or program in the game's Windows folder: an
  .exe or .msi file the game needs, such as SAPI 5 voices, a runtime of
  its own, a patch or an update. It goes into that game's Windows folder
  only. Its windows open on the desktop as usual. If Windows' own voices
  are off for the game, Sona then offers to turn them on, because
  installed voices can't be heard while they are off. In a terminal:
  sona game install NAME FILE.
- Open the game's folder.

In a terminal: sona game (it lists what it can do).


TeamTalk sound packs
--------------------

Sona Manager's TeamTalk category adds sound packs to TeamTalk 5. Give it
the pack's zip, 7z or rar file, or its folder. If the file has several
packs in it, each one gets its own folder. Then in TeamTalk, choose the
pack under Preferences, Sound Events, Sound pack. If TeamTalk is open,
close it and start it again first, so it sees the new pack.

A TeamTalk sound pack is a folder of .wav files named after TeamTalk's
sound events, like user_msg.wav or newuser.wav. Files with other names
are left out. Sounds in .ogg, .mp3 or .flac are turned into .wav.

The packs are in the .tt5/sounds folder in your home folder; Open the
sound packs folder in the TeamTalk category opens it. TeamTalk runs from a
copy in .tt5/program, because it only finds packs next to its own
program. Your TeamTalk settings stay in .config/BearWare.dk.

In a terminal: sona teamtalk-sounds (list, add FILE-OR-FOLDER, remove
NAME, folder).


Zoom meetings with Linda
------------------------

Linda comes with Zoom Enhancements, an add-on like the Zoom Accessibility
Enhancements add-on for NVDA on Windows. In a Zoom meeting it says who
enters the waiting room, who is admitted, joins and leaves, who leaves
the waiting room without being admitted, when someone mutes, unmutes or
starts or stops video, host and co-host changes, recording, screen
sharing, raised hands, chat messages, breakout rooms, remote control of
a screen, and Team Chat messages. You hear these even when you are in
another window. It also says when the Participants panel
(Alt+U) or the Chat panel (Alt+H) opens or closes, and puts you in the
participant list when it opens. On a person in the list, Linda reads
their state after their name, such as "phone, muted, video off". When
you press Enter in the chat's message box, it says what was sent, such
as "Message sent to everyone: hello", or "File sent to everyone:
notes.pdf" for files you picked with the chat's File button. Zoom
itself is in Sona Manager's All Software.

When someone shares their screen, Linda says "NAME has started screen
sharing" and, when it ends, "NAME has stopped screen sharing", as the
add-on does on Windows. Zoom also shows its small annotate toolbar then,
and takes the keyboard into it each time you come back to the meeting
window. Linda gives the keyboard straight back to the meeting, so Zoom's
keys and Tab keep working there. That can be turned off in the settings.
On the shared screen itself, Tab and Shift+Tab go on to the video tiles
and the meeting's buttons, which Zoom alone does not do.

Keep the Participants panel open for the most: Zoom for Linux only shows
names, mute and video in that list. With it closed you still hear who
joins and leaves, but not their state, and not someone giving up in the
waiting room.

- Linda+Alt+Shift+A: go to the Admit button for someone in the waiting
  room. From another program's window it tells you to go to the Zoom
  window and press Space.
- Linda+Alt+Shift+Z: switch between speaking all Zoom alerts, speaking
  only the kinds you chose, a beep, and off.
- Linda+Alt+Z: the last Zoom alert. Pressed twice, the recent ones in a
  window you can read with the arrow keys.
- Linda+Control+Shift+Z: the Zoom Enhancements settings, also in Linda's
  Preferences. Choose there which kinds of alert are spoken.

If something is not said that should be, turn on "Log Zoom events for
tuning" in the settings, have a meeting, and send the file
.local/state/linda/zoom-events.log from your home folder to Sona's
developer. It holds what Zoom said, including chat, so read it first.


Sona Manager: adding programs, updating, undoing
------------------------------------------------

Sona Manager does the everyday upkeep for you. Open it from the menu:
System, Administration, Sona Manager. The categories are in a list down
the left side, in six groups: Software, Sound and Speech, Devices, Network
and Accounts, System, and Updates and Help. On a group, the Right arrow
key (or Enter) opens it and its categories appear under it; the Left
arrow key closes it again. Tab from a group reaches a button for each of
its categories. Control+Page Down goes to the next category, Control+Page Up to the
one before, and Alt with a letter goes straight to one (F1 lists them).
Tab moves around inside the category you are on; in a list, the arrow keys
move and Tab leaves the list. The Categories menu (F10, then Right
arrow) hides the categories you don't use.

You never have to know a shortcut. After each list there are buttons for
what you can do with the line you are on, such as Change the selected
setting, Switch on or off, Uninstall or Try it; Tab from the list reaches
them. The keys named below (Enter, Space, Delete, T, Plus, Minus, M) are
shortcuts for those same buttons.

- Find New Software (Alt+N): type what you want (for example: email,
  or audio editor) and press Enter. In the results, Space or Enter picks
  a program (press it again to unpick it), and T tries it once without
  installing it. When you have picked everything you want, Install
  picked programs (Control+Enter in the list, or the button below it)
  asks once and installs them all together; No clears your picks.
- All Software (Alt+L, or Alt+P, the key of Popular Software, which it
  took the place of): Sona's app store, every program there is, in
  categories. First comes the list Software categories: Recommended
  (Sona's own picks), Made by the Sona team (apps, games and learning
  tools from the team's repositories), Included with Sona (what came
  with Sona, also what you removed), then Speech and voices,
  Accessibility, Sound and Music, Video, Internet, Chat and calls,
  Games, Office, Education, Graphics, Programming, Science, Passwords and
  security, Files and cloud, System, Utilities, Fonts and themes and
  Other. After them: Everything, nixpkgs with the programming libraries
  too, Sona's programs, Flathub (by search, when Flatpak is on), and what
  is installed (all of it, what you added, what came with Sona).
  The arrow keys choose a category, and its programs are listed: Sona's
  picks first, marked Recommended or Made by the Sona team, then every
  other program that belongs there, by name. Enter (or Tab) goes on to
  them, and says how many. Each line says the name, the version, where
  it is from, whether it is installed, and what it is.
  Where a program belongs comes from its menu entry (the freedesktop
  Categories of a program with a window), the folder of its recipe in
  nixpkgs (pkgs/applications/audio is Sound and Music), and last the
  words of its description. Programming libraries and other parts that
  are not programs are in no category; a search finds them.
  The search box searches everything, whatever category is chosen, and
  Flathub too. In the list of programs: Enter says what a program needs
  and what on this computer uses it; Space picks it (or switches a
  service such as Mullvad VPN on or off), and Control+Enter installs your
  picks after asking; Delete removes it after asking, with a warning for
  core parts of Sona; T tries programs that support a trial. Install the
  selected one first says what it downloads, then rebuilds the system
  with it. Core system packages are hidden under Included with Sona
  unless "Show core system packages (advanced)" is checked; a search
  finds them too. TeamTalk 5 is under Chat and calls. Sona Studio's
  extra effects and instruments are under Sound and Music. For Orca
  Bridge, install it here, then approve it in Orca's User Extensions
  preferences. The first time, reading nixpkgs takes about 20 seconds;
  after that it is kept (also without the internet) until nixpkgs
  changes. Control+J finds it by "app store", "store" or "software", and
  "sona gui --tab all-software" opens it (the old --tab popular too).
- Installed Programs (Alt+I): every program on the computer. Uninstall
  (or Delete) removes any program, including core parts of Sona (after a
  warning first). Enter on a removed program puts it back. Try it (or T)
  runs one.
- Startup Programs (Alt+O): the programs that start when you log in.
  Enter or Space switches one on or off; Add a program adds one.
- Recommended Services (Alt+M): see Services below.
- All Services (Alt+V): every service NixOS has, see below.
- Accounts (Alt+U): the people who can log in. Add a person, change a
  password, make someone an administrator or not, choose who logs in
  automatically, choose the shell their terminals start (Terminal shell:
  Zsh or Bash), or remove a person you added (their files stay).
  Accessibility on or off (Alt+E) chooses whether the screen reader
  starts when the selected person logs in. Add a person asks the same
  thing. It is on unless you turn it off, for someone who doesn't need
  it, and Control+Alt+N still starts the screen reader for them. The
  list says "accessibility on" or "off" for each person. In a terminal:
  sona user-accessibility USERNAME on (or off).
  "Password for system changes" chooses whether administrators type
  their password before changing the system; Sona asks for it unless
  you turn that off.
- Family (Alt+F): kids accounts and Sona Kids, see Sona Kids above.
- Sound (Alt+S): speakers, headphones and microphones. Each list has
  buttons to use the selected one, make it louder or quieter, mute it
  and test it; in the list, Enter uses it, Plus and Minus change its
  volume, M mutes it, and T tests it (a microphone test records four
  seconds and plays it back).
- Speech (Alt+E): Linda's voice, speed, pitch, volume and punctuation,
  and Speech Dispatcher's speed, pitch, volume and voice. Voices added
  from All Software, Speech and voices (DECtalk, DECtalk PC, Retro
  voices), are in its list at once, without logging out.
- Network (Alt+W): Wi-Fi networks in range; Connect to the selected
  network (or Enter) connects. Saved networks: Forget the selected
  saved network (or Delete) forgets one. Also turns Wi-Fi on or off.
- Main Menu: the Sona Main Menu's style, and how its Programs are shown.
- Desktops: which desktops this computer has (the Sona desktop, MATE,
  i3 with I38, KDE Plasma, LinDeck Classic), and which starts when you log in. Enter (or Use the
  selected desktop) chooses one; it starts the next time you log in.
  Install the selected desktop and Remove the selected desktop (or
  Delete) rebuild Sona with only the desktops you keep. In a terminal:
  sona desktop, sona desktop mate, sona desktop add kde, sona desktop
  remove mate.
- Keyboard Shortcuts: every key of the Sona desktop, to change, switch
  off or put back, and shortcuts of your own (see "The Sona desktop").
- Printers and Scanners (Alt+C): add a printer (most printers on your
  network or plugged in work without a driver), print a test page,
  choose the default, and scan a page into your Documents folder.
- System (Alt+Y): computer name, language and keyboard layout. Enter
  changes the selected one.
- Date and Time, right after System: the date and time now (Enter says
  them), the time zone, "Set the time from the internet" (on unless you
  turn it off), whether the time is said in 12- or 24-hour time (the
  talking clock's own setting, for you alone), and "This computer also
  starts Windows", which keeps the hardware clock in local time so the
  clock doesn't jump by hours after using Windows. With the time from
  the internet off, "Set the date and time by hand" sets them. In a
  terminal: sona set-time "2026-12-16 16:45".
  Below them is a summary of the computer's hardware, like the summary
  in Windows' System Information: model, processor, memory, graphics,
  screen, sound, network, drives, battery, camera, fingerprint reader
  and USB devices. Copy the summary puts it on the clipboard, to paste
  into a message to someone helping you.
- Disk Space (Alt+D): what is using the drive, and buttons to clean
  up old system versions, empty the trash and clear the cache.
  "Remove all older system versions" keeps only the version the
  computer is running: use it when everything works and you want a
  short boot menu. Until the next change there is then no older version
  in the boot menu to fall back on.
  "Drives: use, check, repair or format" lists USB drives, memory cards
  and the drives inside the computer: each drive's model and size and
  whether the computer runs from it, then each part's file system, name,
  how full it is, whether it is open, and whether it opens at every
  start. The buttons, in this order:
  - Use this drive as it is: a drive inside the computer (one moved over
    from another computer, say) opens at every start, with nothing on it
    changed, in a folder you name in /media (the drive's own name is
    offered), which the file manager shows. ext4, Btrfs, NTFS, exFAT and
    FAT32. A drive that is gone never stops the computer starting.
  - Stop opening it at start: takes that back; nothing on the drive is
    changed. On Sona (NixOS), Undo in Recent Changes does the same. On
    Arch it is a line in /etc/fstab, by UUID and with nofail, after a line
    that says Sona Manager put it there.
  - Check the selected drive looks for problems and changes nothing;
    Repair fixes what it can (NTFS, exFAT and FAT32).
  - Erase and format: a USB drive or memory card's part is formatted as
    exFAT (for Windows, Mac and Linux), NTFS or FAT32, with a name. A
    drive inside the computer is erased whole and formatted as ext4,
    Btrfs, exFAT or NTFS, with a name: first Sona Manager says what is on
    it (each part, how much is used and its first folders) and asks, with
    No as the answer Enter gives; then you type the word erase, after a
    last warning. Then it offers to open the drive at every start. The
    drive the computer runs from, and a drive with a part that is open, in
    use as swap, or part of LVM, RAID or encryption, are never erased.
  A USB drive that is open is closed first and opened again after. The
  parts the computer starts and runs from are not listed. In a terminal:
  sona drives, sona drive-use PART NAME, sona drive-stop UUID, sona
  drive-look DRIVE and sona drive-erase.
- Health Check (Alt+K): checks the internet, sound, Linda, disk space,
  background services, battery, clock and updates, and says what to do
  about anything wrong. Copy the report gives it to you to paste into a
  message to someone helping you. On the live USB, Test This Computer in
  the menu opens it, to try a computer before installing.
- Settings (Alt+G, advanced): every setting NixOS has with a simple
  value (on or off, a number, words, or a choice from a list): about
  10,000 of them. Search, then press Enter on one: the window says what
  it is now and what it does. Save changes it, and Put back Sona's
  default undoes your change. If a change breaks something, Undo last
  change puts the system back.
- Recent Changes (Alt+R): the changes made with Sona Manager, newest
  first. Undo the selected change (or Enter on one) goes back to how
  things were before it.
- Reset This Computer: puts Sona back to how it was right after it was
  installed, as Windows' "Reset this PC" does. "Reset, keeping my files"
  (or "sona reset keep-files" in a terminal) removes the programs you
  added, brings back the ones you removed, and puts the services,
  desktops and settings you changed in Sona Manager back to Sona's own.
  For every account, the desktop's settings, Sona's settings and Linda's
  settings go back to Sona's starting ones; Linda keeps its voice,
  speed, sound output, braille display and keyboard layout, and Sona
  keeps the speech settings, the screen reader you chose and the sound
  output. What stays: your files (Documents, Desktop, Downloads, Music,
  Pictures, Videos and everything else that isn't a setting), the
  accounts and passwords, how you log in, the keyboard layout, the Wi-Fi
  networks, the hardware fixes, the setting for Secure Boot, and Sona's
  version. It explains all of
  this and asks before anything changes, then asks for your password,
  makes the new system and restarts the computer; the accounts' settings
  are put back at that start, before anyone logs in. Recent Changes can
  undo the system part afterwards (not the accounts' settings). Only for
  a Sona installed from the install disc: a computer whose /etc/nixos was
  changed by hand (more files of its own, or a flake.nix with parts of
  its own) is told so, and nothing is changed.
  "Remove everything" (or "sona reset everything") removes every account
  with all its files and settings, and puts Sona back to how it was
  installed. "Keep Wi-Fi networks" (on unless you untick it; "--no-wifi"
  in a terminal) keeps the saved Wi-Fi networks so the computer can still
  get online. It asks twice: yes or no, then type the word everything.
  At the next start, before anyone can log in, the first-start setup
  opens in a window that Linda reads. When the computer has more than one
  sound output, it first asks which one you hear. Then it asks how fast
  to speak, said by itself before Linda starts (the install disc's speed
  chooser: Right arrow or F faster, Left arrow or S slower, Enter picks
  the speed heard, Escape keeps the usual one). From then on Linda reads
  every page: your name, the account name (Enter takes the one it
  suggests), a password twice ("star" is said for each letter), whether
  the computer logs you in by itself (Yes or No, or Y and N), a Wi-Fi
  network if the computer is not online, and the computer's name. Ready
  reads your answers, each with a Change button, and Make my account
  makes it. Every page has buttons as well as keys: Use the text setup
  (Alt+T), Back (Alt+B or Escape), Repeat question (Alt+R or F1) and Next
  (Alt+N or Enter). The window runs in an account of the setup's own,
  sona-setup, which never has a password and is logged in by itself only
  while the setup waits. If the graphics or Linda don't come up (when the
  login screen fails, or after 45 seconds), or after Alt+T, the talking
  text setup takes over on the first text screen: it asks the same
  questions, F1 says the question again, and Escape goes back. A computer
  where the window didn't come up goes straight to the text setup at the
  next start too. Either way the account is made as the installer makes
  it, as an administrator with the screen reader on, and the computer
  restarts. If the power goes halfway, the setup starts again from the
  beginning at the next start (the speed is kept), and an account it had
  not finished is removed first.
- Get Support: every way of getting help from a person: a Sona helper
  who connects and fixes the computer (Sona Assist), or a sighted helper
  with TeamViewer. Control+Alt+H opens
  Sona Manager here from anywhere.
- Feedback (Control+J, feedback): report a problem or request a feature for the Sona
  team, publicly on GitHub or privately. See "Telling the Sona team
  about a problem" above.
- Updates (Alt+T): check for updates, undo the last change, and choose
  how Sona and Linda update. Check for updates looks for new versions and, if there
  are any, asks whether to install them now. If you say not now, an
  "Install pending updates" button appears here for later. Sona also
  checks each time you log in, and a notification says whether there
  are updates.
  "Linda updates" chooses whether Linda is updated with Sona, about
  once a week after Sona has tried it, or comes straight from Linda's
  developers, with their newest at every update.
  "Weekly or daily updates" chooses how often Sona itself changes.
  Weekly updates, which most computers have: Sona's changes come once a
  week, on Monday at 4 AM Chicago time, and only if they pass Sona's
  checks. Urgent fixes come within the hour. Daily updates: every change the day
  it is made, for the Sona team and people who like to try things first.
  In a terminal: sona track says which one this computer has, and sona
  track weekly or sona track daily changes it (the old names stable and
  testing work too). Going from daily to weekly keeps the Sona you have
  until the weekly version is newer.
  On weekly updates, when there is nothing new this week, Check for
  updates (and the notification at login, and sona check) says how many
  of Sona's changes Daily updates already have, and that they come with
  the weekly update on Monday at 4 AM Chicago time (said in your own
  time). The window then offers "Get this week's changes now" and "Choose
  Daily updates". "Get this week's changes now", also a button here on
  weekly updates, brings them in once and keeps weekly updates: the
  weekly versions that follow keep this newer Sona until one is newer
  than it. In a terminal: sona update early.
  "Update apps now" updates only the apps: Sona's own programs, the
  team's (Sona Studio, Sona Media Center, Postroom, Carol's and Josh's
  programs and the rest), and Brave, Claude Code, Codex, Antigravity,
  TeamTalk, BrailleBlaster, RS Games and the online games, to the newest
  versions that passed Sona's checks, without the rest of Sona. An app
  that is open is left alone and updated after you close it. (Brave and
  the AI helpers Claude Code, Codex and Antigravity are not waited for:
  the new one runs the next time you start it.) One that can't be
  updated on this computer keeps the version it has, and is tried again
  two days later.
  Your programs from Flathub are updated with them, and with every
  update of Sona. One that is open goes on as it is; the new one runs
  the next time you start it. Everyone on the computer hears only of
  their own. In a terminal, without a password: sona update flathub.
  "Update apps by myself every day" does the same quietly every day,
  between noon and 4 PM (or at the next start if the computer was off);
  it is on unless you turn it off. If there is no internet just then, as
  when a laptop was opened a moment ago, Sona waits for it, and tries
  again every half hour until it works. App updates ask nothing and show no
  "update available"; each one is in Recent Changes, where it can be
  taken back. A version you took back doesn't come again by itself; the
  next newer one does. (Programs from Flathub are not part of the
  system, so Recent Changes doesn't have them. They are not fetched by
  themselves while the connection is paid for by the amount, such as a
  phone's.) Afterwards a short notification says which apps
  were updated ("Postroom was updated."); Do not disturb keeps it
  silent, and "Tell me when apps were updated by themselves" turns it
  off for you. In a terminal: sona update apps updates the apps now,
  sona app-updates says whether they update by themselves, sona
  app-updates off (or on) changes it, and sona app-updates notices off
  (or on) the notification. sona update, and sona update core, update
  Sona itself.
  When an update changes something that only takes effect after a
  restart, or after logging out and back in, the window at the end says
  what changed and offers to restart or log out now.
- Log: everything Sona Manager has said (no key of its own: Alt+L is
  All Software's).
- F1: keyboard help. F10: the menus.

Installing, updating and undoing ask for your password and can take a
few minutes. A message tells you when they are done.

When you log in, Sona checks for updates once a day. If there are any, a
window asks whether to update now. Choose Update now, or Not now to be
asked again tomorrow. To check yourself: Check for Updates in Sona
Manager's Actions menu, or sona check in a terminal. (On Arch something is
new nearly every day, so there the window comes once a week: when your last
update of the whole system is seven days old.)

Sona Manager on Arch Linux

Install the sona-manager package. Run sona gui or open Sona Manager.
On the Sona desktop, press Control+Alt+H to open Get Support.
On Arch and NixOS the same window opens. F1 gives keyboard help. Use
Control+Page Down and Control+Page Up to change categories. In Find New
Software, type a name and press Enter. Space picks programs. Control+Enter
reviews and installs your picks. T tries a program. Pacman downloads it
and any missing dependencies without installing them. The trial runs
with your account's permissions. Some programs need to be installed to
work. Delete removes a program in Installed Programs.

In All Software, choose Made by the Sona team or pick the Minimal
or Full set. Review the list before installing. This adds available
programs and keeps your other programs. Some Sona programs have no
Arch build yet. Manager says which ones are missing. Try sona edition
to read both lists. If Flatpak is installed, you can also use Flathub.

A computer that was just installed has no lists of Arch's programs yet,
and without them most programs can't be found. It gets them by itself
soon after it starts with the internet. Until then the first line of
Programs, in All Software, is "Get the lists of Arch's programs". Press
Enter on it. In a terminal: sona repo lists.

All Software (Alt+L, or Alt+P) is the same app store as on NixOS: the
Software categories first (Recommended, Made by the Sona team, Included
with Sona, and the kinds of program, from Speech and voices to Other),
then Everything, each repository (core, extra, multilib, Sona's and any
other this computer uses), the AUR, and what is installed: all of it,
what you asked for, what came as a dependency, what nothing needs any
more, and what came from the AUR or a file. On Arch, where a package
belongs comes from its menu entry (for installed programs, and for the
others when pacman's files database is there: pacman -Fy), its package
groups (pro-audio, kde-games and the like) and the words of its
description; python-, perl-, lib and similar packages are in no
category, and a search finds them. Each line says the name, the version,
where it is from, whether it is installed, and what it is. The search
box searches everything and the AUR. Enter on a package says what it
needs and what needs it. Before installing or removing, Sona Manager
says what comes with it (and how much it downloads) or what goes with
it, and asks. Remove what nothing needs takes away the dependencies no
package needs any more.

AUR packages are built on this computer, as you and never as root, from
recipes (PKGBUILDs) that anyone can write and nobody checks. Read its AUR
recipe shows the recipe before you build it. What an AUR package needs
from the repositories is installed first, then the AUR packages it needs,
then the package. Update AUR packages builds the newer versions. An
update of everything does not, but Sona Manager says after it when the AUR
has newer ones, and a notice after you log in does, once a week at most. In
a terminal: sona aur-find WORDS, sona aur-add NAME, sona aur-updates, and
sona needs NAME for what a package needs.

Recommended Services and All Services change what starts at the next
boot. Turning on a missing recommended service can install its package
and update Arch. Accounts can add people, set passwords, change wheel
membership and choose whether speech starts at the next Sona login.
Removing an account keeps its files. Your login manager and sudo rules
still decide who can sign in and administer this computer.

System and Date and Time use Arch's system tools. Hardware can set up
supported NVIDIA and Broadcom drivers. Check the warning about older
Broadcom drivers first. Enable Braille displays in Recommended Services
to use BRLTTY. Health Check checks speech, sound and Arch updates.

Use the Backup menu for files and for your setup. Restore My Setup
installs missing packages, restores recommended services, system
settings changed here, Linda settings and your Flathub list. Use a
trusted Arch backup. Use What's New in Help to read about changes.

Use sona find WORDS to search configured repository lists, sona list for
explicitly installed packages, and sona check for pending updates. A check
uses checkupdates from pacman-contrib and leaves the live database alone.
Use sona add NAME to install and fully update Arch, sona remove NAME to
remove just that package, and sona update for a full system upgrade.
If a software source that is neither Arch's nor Sona's own does not work,
an update leaves it out that time, updates everything else and says so.
What you have from that source stays as it is until it works again. It
does not keep you from installing programs from the others either.
Type yes to confirm in a terminal. Manager refuses to remove core speech,
sound and desktop packages. It stops if pacman proposes extra removals.
Review replacements separately. See /var/log/sona-manager-pacman.log
for details of the last transaction. AUR helpers are outside this tool.

Use Updates to hold a package that breaks speech. Or type sona hold NAME,
sona holds and sona unhold NAME. If a held package would change, Manager
stops the entire transaction, so nothing else is updated either. A notice
after you log in tells you so, once a week, until you release the hold.
Running pacman outside Manager bypasses these holds. Nightly updates are
off unless you turn them on in Services.

Recovery is optional. Without a configured Snapper root, there are no
automatic restore points. With a Btrfs root config, Manager makes one
before each package change and stops if it cannot. Use sona snapshot to
make a point, sona snapshots to list points and sona undo NUMBER to
select one for the next boot. Back up your files separately. Restoring
affects the entire root, including system settings and data stored there.

Automatic rollback requires a bootloader using the default Btrfs
subvolume, no fixed root subvolume in fstab or the kernel arguments,
a shared root for /boot, /usr, /etc and /var/lib/pacman, and persistent
separate mounts for /home and /.snapshots. On other layouts use manual
recovery. Save your work and restart after selecting a point. Manager
does not restart the computer. Recent Changes lists Sona restore points.

Reset This Computer works on Sona on Arch too (the sona package; not on
Arch with only Sona's programs). Arch can't make its system again from
its settings as NixOS does, so Sona keeps a note of how the computer was
set up: the programs installed by name, and the services. The installer
makes it, so does convert.sh, and on a computer set up before December
24, 2026 the first update that brings this makes it (the reset then says
that day). "Reset, keeping my files" (sona reset keep-files) removes the
programs added since then, with what only they needed, brings back the
ones removed (with an update of the whole system, as Arch needs), turns
the services back as they were and puts back the system settings changed
in Sona Manager, except the keyboard layout. The kernels, drivers and
firmware, the firewall, the software sources, the screen readers and the
braille display stay as they are, and so do the accounts, passwords, how
you log in and the Wi-Fi networks. With a Snapper root it makes a restore
point first. Then the computer restarts, and before anyone logs in, each
account's desktop, Sona and Linda settings go back to the ones a new
account starts with, as on NixOS (on Arch that is Linda's own starting
settings; Linda's voice and speed stay). "Remove everything" (sona reset
everything, --no-wifi for the Wi-Fi networks too) does the same, then at
the restart removes every account and its files, and the talking
first-start setup on the first text screen makes a new account, as on
NixOS. On Arch it gives the account its login as the installer does, the
computer its name, and the speed chosen to the new account's Linda and
Speech Dispatcher.

The repair menu (sona-repair, and the console menu after logging in at a
text console) works on Arch too. There its Undo choice is "Go back to a
restore point": it lists Sona's Snapper restore points (with your
password) and chooses one for the next start. Sona Assist is not offered,
because it is part of Sona on NixOS only.

In Accounts, choose Automatic login to set who LightDM signs in at the
next start. Or run sona autologin USER or sona autologin off. Anyone at
the computer can use an account that logs in automatically. LightDM may
not speak when it asks for a password. Manager leaves another login
manager or a separately configured automatic login alone.

In Family, add a child or turn Sona Kids on for a regular account. Choose
Sona at login. Other desktops and text consoles remain available outside
the Sona session. This is not a system-wide restriction. Control+Alt+N
starts the screen reader. Use the Family screen reader button to save
that choice. Control+Alt+Shift+Q asks for the adult administrator's
password to leave. Install gcompris-qt or ktuberling for Learn and Play
or Stickers. Missing games appear as unavailable. Turn Sona Kids off to
return to the regular desktop at the next login. The child's files stay.

In Bluetooth, choose Your phone on this computer. Android uses scrcpy
and android-tools. For iPhone, choose Let an iPhone show its screen here.
This installs UxPlay and enables Avahi at the next start. It leaves your
firewall alone. On a trusted network the receiver needs TCP 7000, 7001
and 7100 and UDP 5353, 6000, 6001 and 7011. Choose Start phone screen
and sound in the phone window. Close that window to stop. Turning the
iPhone option off removes UxPlay and keeps Avahi for other programs.

Sign-in and Security can enroll your face with an infrared camera and
an existing Howdy setup. Manager does not change authentication rules.
Turning Howdy on or off affects everyone and keeps saved faces. A
password is safer. Sighted help requires an existing TeamViewer setup.
Disk Space can schedule
cleaning of old package downloads, logs, trash and cache. Cleaning is
off until you choose it. Pick Never to turn it off. Advanced Software
needs Nix. Other optional tools need their matching packages.

On NixOS these commands work in a terminal:

    sona find audio editor
    sona add audacity
    sona remove audacity
    sona list
    sona try audacity
    sona check
    sona update
    sona undo
    sona changes

The programs you add are kept in /etc/nixos/sona-apps.json.

Telegram is under Chat and calls in All Software. It detects your
screen reader whether you install it or choose Try. To turn this off,
open Telegram's Settings, then Advanced, and choose "Disable screen
reader mode".

Community programs
------------------

Sona Community is a list of programs made by people in Sona's community,
a little like Arch's AUR. It lives at
https://github.com/sona-linux/sona-community. In Sona Manager it is the
Community Programs category, under Software.

Each program there is labelled "Community program, not checked by the
Sona team". Automatic checks only make sure it is free software, that it
builds from an exact commit of its own repository, and that it is a
plain program: no system service, nothing that runs as root, nothing
written outside the program itself. Once installed, a program can do
whatever your account can do, so install only programs you trust. The
first time you install one, Sona Manager asks once whether you want to
go on.

Programs from here are installed for your account only (with Nix's
profile), not for everyone on the computer, and need no password. If one
has a window, it is in the menu. Enter installs the selected program,
Delete removes it. Updates are offered on the page, never made by
themselves. If the Sona team takes a program down, Sona Manager warns
you and offers to remove it. You hear of both without opening the page:
Check for updates says it, and so does a notice after you log in, once
for each version and once a week at most (a warning comes at once). The
same goes for a program that Sona now has as its own. The list is kept,
so it still shows when GitHub can't be reached.

Submit a program, on the same page, adds your own. Fill in its name, one
line about it, your name and the address of its public GitHub
repository, and a branch or tag if you want one. Sona Manager reads the
license from the repository (it stops if there is none), works out the
exact commit and its hash, and tries the build, saying how far it has
got. Then it opens the pull request on GitHub for you, and gives you its
address to open or copy. If you aren't signed in to GitHub, Sign in to
GitHub opens GitHub's page in your web browser and shows GitHub's
one-time code in a box in Sona Manager, with a Copy button. When the checks pass, the pull request is merged by
itself. Sona Community's README.txt says how to write a program's file
by hand.

A community program can later be promoted into Sona's own programs: a
Sona team reviewer opens the promotion pull request in Sona, using the
community entry's pinned commit and hash. Then Sona Manager prefers
Sona's own one, and offers to switch your community copy to it.

In a terminal:

    sona community list
    sona community search WORDS
    sona community install NAME
    sona community remove NAME
    sona community update
    sona community submit https://github.com/YOUR-NAME/PROGRAM

Removing and putting back programs that come with Sona
------------------------------------------------------

Any program on a Sona computer can be removed and put back later. Core
system packages that run speech, sound, networking, updates and the
desktop are hidden by default in All Software and Installed Programs
so they are not removed by mistake; check "Show core system packages
(advanced)" to see and manage them. Core packages are clearly labelled as
recommended to keep, and removing one shows a warning explaining what that
package handles before going ahead. Your choice stays through every update
until you put the program back. Existing computers keep all of their
programs until you remove one. New installations get Full Sona
(everything except Evolution), and can add or remove any program
afterwards. Computers installed as Minimal Sona before December 21, 2026
stay Minimal Sona.

To remove one, find it in All Software or Installed Programs and
press Delete or Uninstall. After uninstalling, Sona Manager offers to remove older system
versions to free disk space. To put a removed program back: select it in
Installed Programs and press Enter (or pick it in All Software), or
run in a terminal:

    sona remove talking-maps
    sona add talking-maps
    sona list                   (also says what you removed, or if Minimal Sona is active)

The programs with their own Sona names (alongside any package name from
Installed Programs, such as linda or yaru):

- brave, dictation, orca, talking-clock, terminal, calculator,
  developer-tools, claude-code, codex, antigravity, postroom,
  thunderbird, evolution, vlc, spotify, sona-studio, virtual-cables,
  teamtalk, barnard (Sona Chat), barnard-terminal, rs-games, elten, tux-typing, wine, steam, appimage,
  cloud-storage, iphone, onboard, space-battles.

- media-center: Sona Media Center, by Josh. Your music, recordings and
  bookmarks stay in your home folder when you remove it.
- sona-teamtalk-bot: Kevin's StreamerBot adapted for Sona. It normally
  comes with Media Center. You can add or remove it separately.
- audiovault-desktop: the Audio Vault program for described movies.
- talking-maps: Talking Maps, by Josh. Its weather and traffic alerts
  stop while it is removed.
- jukebox: Sona Jukebox, by Josh. The network ports it opens for a
  room at home (TCP 47830 and 47831, UDP 47830 and 47832) close with it.
- open-world: Open World, Josh's audio game.
- tux-typing: Tux Typing (talking), Tux4Kids' typing game with Sona's
  speech. Your settings stay in ~/.tuxtype.
- clock-sounds: the Talking Clock's sound packs, by Josh (grandfather
  clock, church bells, cuckoo clock, farmyard, digital and calm). The
  Talking Clock stays, with its Standard sounds: the Westminster chime
  and your desktop sound pack's alarm. A clock set to one of the packs
  uses the Standard sounds instead.
- bluetooth-pairing: Sona Bluetooth Pairing, by Carol Weeks. Without
  it, Bluetooth still pairs, but Blueman's own windows ask the pairing
  questions again, and a screen reader may not always reach them. Your
  Phone on This Computer goes with it; in Sona Manager's Bluetooth page,
  its button offers to put it back.
- storyshelf and purple-desserts:
  Carol's programs. While a Sona Kids account shows Memory Match, Purple
  Desserts stays installed for it, even if it was removed.
- system-tray: the System Tray, by Kevin. Optional: it is installed only
  when added (All Software, Made by the Sona team, or "sona add
  system-tray"), and works from the next log in. Super+B, or System Tray
  in the Main Menu, lists the programs running in the background, then
  the network, the volume, the microphone, the battery, Bluetooth and
  the time (see the Super+B key). Removed, Super+B does nothing and no
  tray is offered to programs.

Your choices (base, removed, added) are kept in
/etc/nixos/sona-programs.json.

Fun with Language
-----------------

Optional, under All Software, Made by the Sona team; or in a
terminal: sona add fun-with-language (and sona remove fun-with-language
to take it away). It is Chase's talking word tool with word games
(github.com/sona-linux/fun-with-language). Open it from the menu
(Education or Games, Fun with Language) or with fun-with-language WORD.

- The main menu: D Dictionary, T Thesaurus, S Spelling Help, I Word Info,
  O Sound by Sound, W Wildcard Search, X Mixed-up Words, M My Word List,
  R Recent Words, G Grammar Guide, A Games, E Settings, Q Quit.
- Escape goes back, F1 gives help, Control+R repeats, Control+C copies a
  definition, Control+Q quits. In the Dictionary, Alt+S spells the word
  letter by letter and Alt+P with the phonetic alphabet, Alt+M adds it to
  My Word List, Alt+X shows words it is easy to mix up with, and Alt+Y
  its word family. In any result, Enter on the word at the caret looks
  that word up; Escape comes back.
- Spelling Help finds words you can only spell by ear: fonetik finds
  phonetic. Wildcard Search helps with crosswords: c?t, *tion, un*able.
- Word Info gives syllables, split points (pho-net-ic), forms (run, runs,
  ran, running), sound-alikes and rhymes. Sound by Sound steps through a
  word's sounds with the arrow keys: w, as in wet.
- My Word List takes any word, names too, can be split into two lists,
  and the games can use either list.
- Games: Hangman, Anagrams, Word Builder, Jumble, Spelling Bee, Word Quiz,
  Letter Race, Deduction, Word Deduction, Flashcards, Letris, Memory
  Challenge, Word Blaster, Word Train, Keyboard Wizard and Grammar Quiz,
  each easy, medium or hard. Best scores are kept in
  ~/.local/share/fun-with-language. Games with a clock pause with Alt+P.
- Your screen reader reads every screen. Its own voice speaks game words
  and answers; in Settings it can speak everything, or nothing but the
  Spelling Bee's words. It uses Keynote Gold when Retro voices are
  installed, with its own rate, pitch and volume.
- Two sound schemes: Soft, gentle tones (the usual), and 8-bit, like an
  old game console. In Settings (E), Alt+C, Sound scheme, and the up and
  down arrows choose; each choice plays a short sample and is kept. Alt+O
  (Hear the sounds) plays the sample again, Alt+S turns the sounds off.
- Word data: WordNet 3.0, the CMU Pronouncing Dictionary, Hunspell en_US
  and the en_US hyphenation patterns, all free; the licenses are in its
  README.

Sona Telegram
-------------

Optional: Sona Manager, All Software, Made by the Sona team, Sona
Telegram, Install (Installed Programs, Uninstall, takes it away). In a
terminal: sona add sona-telegram, and sona remove sona-telegram. It is
Chase's Telegram program for screen readers
(github.com/sona-linux/sona-telegram). Its window is laid out like
Unigram, the Telegram program for Windows, and has its keys. Open it from
the menu (Internet, Sona Telegram) or with sona-telegram. Telegram's own
library, TDLib, does all of Telegram's work. It works on Fedora too: its
own page on GitHub says how to get it there.

- Telegram gives each program an API ID. Sona Telegram gets Sona's by
  itself the first time, and keeps it in your own folder. With no
  internet, the window says so and offers Try again. (For people who
  made their own at https://my.telegram.org: it goes in
  ~/.config/sona-telegram/api.json, as {"api_id": 1234567, "api_hash":
  "..."}, and Sona Telegram then uses that one.)
- Logging in: your phone number with its country code, then the code
  Telegram sends, then your two-step password if you have one. Log out is
  the last page of the settings.
- The window: on the left the main menu button, Search, New message, the
  chat folders, your chats, and Chats and Settings at the bottom. On the
  right the open chat: its name, its buttons, the messages, and the
  message box. Tab goes through them in that order; a list or a row of
  buttons is one stop, and the arrow keys go through it.
- The menu key, or Shift+F10, on a chat, a message, a folder or a member
  opens a menu with everything you can do with it. Everything also has a
  button. F1 lists all keys.
- Everywhere: Control+E searches; Control+N writes to somebody or makes a
  group; Alt+1 goes to the chats, Alt+2 to the last message, Alt+3 to the
  first unread one, Alt+D to the message box and back; Alt+T says which
  chat is open; Control+comma opens the settings; F10 the main menu;
  Escape goes one step back; Control+W closes the window, Control+Q
  quits.
- In the messages: Up and Down arrows read; what you type goes into the
  message box; Enter replies, Backspace edits your own, Delete deletes
  after a question, Space plays or opens, Alt+F forwards, Control+C
  copies, Control+S saves, Control+Space chooses several, F2 says it
  again, Control+F searches the chat. The menu has reactions, quotes,
  translation, voice messages as text, pinning and more.
- In the message box: Enter sends, Shift+Enter starts a new line,
  Control+R records a voice message and sends it, Control+O sends files,
  Alt+Shift+A has everything you can send. After @, a colon or a slash
  come suggestions; the Down arrow goes through them and Tab takes one.
  @gif cat or @wiki Texas asks a bot, and Tab sends what it found.
- Control+M shows everything shared in a chat by kind, Control+I what the
  chat is and its members, with Manage for a group you run.
- Stories: the first row of your chats says how many chats have some.
  Enter shows those chats, and Enter on one its stories, a row for each.
  Enter plays or shows a story, typing answers it, and New story posts a
  photo of yours. Whoever posted a story sees that you were on it.
- Several accounts, each with its own phone number: Add an account, in the
  main menu (F10), logs in to one more. The window shows one at a time.
  The main menu, or Control+Shift+1, 2 and so on, goes to another. New
  messages of all are said, with the name of the account; Settings,
  Accounts, can switch that off, and logs out of one.
- Calls: Call, beside the name of a person in your chat with them, or
  Alt+Shift+C, calls them. When somebody calls you, it rings, a window
  comes to the front, and your screen reader says who it is. Alt+Y takes
  the call, Alt+N does not, or hangs up; Alt+A switches your microphone
  off and on; F2 says how the call is; Escape goes to your chats while you
  talk on. With headphones they don't hear your screen reader. Calls, in
  the main menu, has all calls so far. Settings, Calls: who may call you,
  whether it rings here, the microphone and the speaker. You talk without
  a picture.
- Voice chats of groups, and live streams of channels: the list of chats
  says "voice chat now" when one goes on. In that group, Join the voice
  chat, or Alt+Shift+C, takes you in, with your microphone off. Alt+A
  switches it on and off, or raises your hand where you may only listen;
  Alt+N leaves; F2 says who speaks; Escape goes to your chats while it
  goes on. Tab goes to the people: Left and Right arrows make one quieter
  or louder for you, and Enter has more. Alt+D writes to everybody there.
  In a group or channel you run, Start a voice chat, beside its name,
  starts one, now or later. Where very many people listen, you hear
  everybody about three seconds late, until an admin lets you speak. What
  somebody sends with another program, like OBS, is heard too; to send
  like that yourself, check Send with another program when you start one,
  and you get the server and the key for it.
- New messages: the one in the chat you are reading is read out; one in
  another chat gets your sound pack's message sound and a spoken notice.
  Muted chats stay quiet. Settings, Notifications and sounds: say new
  messages of all chats, only private chats, or none, and the sound on or
  off. Do not disturb (Super+Control+N, or its box in the Notifications
  window) silences it too, and calls don't ring then.
- While its window is in front, others see you online, as with every
  Telegram program.
- It starts when you log in, so notices come while its window is
  closed; closing the window keeps it running. Switch that off in its
  settings, or in Sona Manager, Startup Programs (Sona Telegram). Without
  a login, it does not stay running.
- Your login and chats are in ~/.local/share/sona-telegram, which only
  you can read. Nothing is logged with message text. A passcode can lock
  the window: Settings, Privacy and security.
- Not in it yet: pictures in calls, voice chats and live streams.

Berry Burst Radio
-----------------

Optional: Sona Manager, All Software, Made by the Sona team, Berry Burst
Radio, Install (Installed Programs, Uninstall, takes it away). In a
terminal: sona add berry-burst-radio, and sona remove berry-burst-radio.
It is Jessica Mangan's radio program
(github.com/blindgamer/berry-burst-radio, GPL-3.0-or-later). Open it
from the menu (Sound and Video, Berry Burst Radio) or with
berry-burst-radio.

- It plays live radio stations from all over the world and any internet
  radio stream by its address, and can make a station sound like one of
  3,991 real radios, police scanners and weather radios among them. It
  records what you listen to.
- Every control has a name your screen reader reads, and song titles
  are announced. F6 and Shift+F6 move between the sidebar, the page and
  the player bar; Control+1 to Control+9 open the pages; Control+P plays
  or pauses; Control+I says what is playing; F1 opens its help.
- Favorites and settings are in ~/.local/share/Berry Burst Radio, and
  recordings in the Berry Burst Radio folder in your Music folder.

Android and virtual machines
----------------------------

Both are optional under All Software, Made by the Sona team.

- Accessible Waydroid runs Android 17 on Sona with Carol Weeks's desktop
  integration. After installing it, open Android Setup from the Main
  Menu or run android-setup. It asks for administrator permission,
  downloads about 1.4 GB for the Android system and turns on BackTalk
  with eSpeak in Android. Use Android from the Main Menu after that.
  For a first setup on a computer that needs software rendering, you
  can run android-setup --standard to use Waydroid's standard Android
  image. Close the window or run android-stop when finished. To read
  the window's log, run journalctl --user -u sona-waydroid-window.
- vmctl is Kevin's terminal program for creating and managing Windows
  and Linux virtual machines with QEMU and KVM. An administrator can run
  sudo vmctl check to check the host, then sudo vmctl create to start the
  numbered prompts. For the command list, run vmctl --help. Windows
  setup can install NVDA so that the guest speaks at sign-in. Run
  vmctl-view NAME from your desktop to open the guest in remote-viewer.
  sudo vmctl import IMAGE makes a virtual machine from a disk image that
  already has Windows or Linux on it, such as a PC copied to an .img
  file, or a .vmdk, .vdi, .vhdx or .ova file. It adds the VirtIO drivers
  and the guest agent when they are missing, turns on Remote Desktop,
  and installs NVDA only if the image does not have it yet. A data disk
  image can be attached too, as it is. Windows 10 and 11 images whose
  system files are compressed (Compact OS) start in compatibility mode
  on Sona for now.
  On Sona you can also use Virtual Machine Manager instead of
  remote-viewer. sudo vmctl check (and create, and import) offers to
  install it with sona add virt-manager if it is not there yet. Open it
  from the Main Menu and choose the QEMU/KVM connection: vmctl's virtual
  machines are listed there to open, start and stop. It asks for your
  administrator password, and the screen asks for the VM's remote-viewer
  password, which sudo vmctl info NAME shows.
  New connections default to this computer. Administrators can specify
  other allowed addresses as needed. The host CPU must support KVM.
- Sona Virtual Machines is Chase's window for QEMU and KVM virtual
  machines (github.com/sona-linux/sona-virtual-machines), made for screen
  readers and laid out like VMware Workstation: a list of machines, with
  menus. Install it with Sona Manager, All Software, Made by the Sona
  team, Sona Virtual Machines (or sona add sona-virtual-machines), then
  open it from the Main Menu or with sona-virtual-machines. Its machines
  are your own: they run in your own libvirt session, with no
  administrator password, and their disks are in
  ~/.local/share/sona-virtual-machines/disks. Installing it also lets a
  machine take a USB device you plug in (SPICE USB redirection). It makes
  Windows and Linux machines from an installer disc (Windows can install
  itself, with NVDA talking at the first sign-in), takes snapshots,
  shares folders with a machine, imports VMware machines, OVA files and
  disk images, and lists vmctl's machines too when vmctl is installed.
  In the list: Enter starts a machine or opens its screen, Control+N
  makes a new one, Alt+Enter opens its settings, Control+Shift+T takes a
  snapshot, Control+Shift+H lists the snapshots, and F1 lists every key.
  On a machine's screen, Control+Alt+G captures the keyboard and mouse,
  so that every key goes to the machine, also the screen reader's;
  Control and Alt pressed together, alone, let them go again, and
  Shift+F12 goes back to the list.

Removing any of them through All Software leaves its saved Android data
or virtual machine disks available for a later reinstall.


Services
--------

Sona Manager's Recommended Services category switches things on and off. Select one and
press Enter or Space; it asks before changing anything.

- SSH: log in to this computer from another one. On.
- Syncthing: keep folders in sync with your other devices. On.
- Bluetooth, Printing, Fingerprint reader, Braille displays: On.
- Flatpak: many more programs from Flathub. When it is on, Find programs
  also searches Flathub, and Flathub programs install for your account
  without a password. They are updated with your other apps. Off.
- Tailscale: reach your computers from anywhere. After switching it on,
  press Sign in to Tailscale, below the list: your web browser opens
  Tailscale's sign-in page, and Sona Manager shows its address to copy.
  Sign in there once. Off.
- Docker: containers. Off.
- File sharing: the Shared folder in your home folder can be read by
  Windows and Mac computers on your network, without a password. Off.
- Automatic updates: update every night at 3:30 by itself. If the computer
  is off then, or has no internet, it updates as soon as it can. Off.
- iPhone screen mirroring: an iPhone can show its screen and play its
  sound here (AirPlay), from Your phone on this computer. It announces
  this computer on your home network and opens the ports AirPlay uses
  (see Bluetooth, pairing and your phone). Off.

In a terminal: sona service lists them, and sona service ssh off (or on)
switches one. Your changes are kept in /etc/nixos/sona-services.json.

All Services (advanced): this category lists every service and switch NixOS
has, about 1500 of them. Type words in its Find box (for example: media
server) and press Enter, then Tab to the list, and press Enter or Space
on one to switch it on or off. Most are for servers, so only switch on
what you know you need. Some need more settings than a switch; if one
won't switch on, nothing is changed and the Log category says why. Services
that are part of Sona itself can't be switched off here.

In a terminal: sona service --all media lists the matching ones, and
sona service services.jellyfin on switches one on. These are kept in
/etc/nixos/sona-extra-services.json.

The Accounts, System and Settings categories keep their changes in
/etc/nixos/sona-users.json and /etc/nixos/sona-settings.json. They win
over Sona's own settings, so nothing else has to be edited.


Faster Google Drive with your own Google key
--------------------------------------------

Sona Manager, Cloud Storage, shows Google Drive as a folder in Cloud in
your home folder. Out of the box it signs in to Google with a key that
rclone (the program behind the Cloud folder) shares with everybody who
uses it. Google lets that shared key ask only so many questions, for all
of them together, so folders are slow to show their files, and Google
has said it will close that shared key one day.

A Google key of your own fixes both. It is free, and made once, in about
ten minutes, in your web browser. Nothing changes for an account until
you choose it: an account you already have keeps the shared key until
you select it in Cloud Storage and press "Use my own Google key".

When you add a Google Drive account, Sona Manager asks how it should
sign in: "With my own Google key" or "With rclone's shared key". The
window for your own key shows these steps too, with a button that
copies them and one that opens Google's Cloud console. The Client
secret box shows dots, and the screen reader does not read it back.

You do this once, in your web browser, signed in to the Google account
whose Drive you want. It is free. Google's Cloud console is a big web
page; your screen reader's headings and buttons lists help to find
things on it. The names in quotes are the names Google shows.

1. Go to console.cloud.google.com/projectcreate
   If Google asks you to agree to its terms first, agree.
   In "Project name", type a name, for example My Sona Drive.
   Press "Create". Wait until Google says the project is made, and
   make sure it is the project selected at the top of the page.

2. Turn on Google Drive for the project.
   Go to console.cloud.google.com/apis/library/drive.googleapis.com
   Press "Enable".

3. Say who the key is for.
   Go to console.cloud.google.com/auth/overview
   Press "Get started".
   "App name": type a name, for example Sona Drive.
   "User support email": choose your own address. Press "Next".
   "Audience": choose "External". Press "Next".
   "Contact information": type your own address. Press "Next".
   Check the box to agree to Google's user data policy.
   Press "Continue", then "Create".

4. Add yourself as a test user.
   In the list of pages on the left, go to "Audience".
   Under "Test users", press "Add users", type your own Google
   address, and press "Save".

5. Publish it. Don't skip this: without it, Google signs Sona out
   of your Drive every 7 days.
   Still on "Audience", under "Publishing status", press
   "Publish app", then "Confirm".
   Google does not need to check your app. It is used by you alone.

6. Make the key.
   In the list of pages on the left, go to "Clients".
   Press "Create client".
   "Application type": choose "Desktop app".
   "Name": type a name, for example Sona.
   Press "Create".
   Google now shows "Client ID" and "Client secret". Copy both, or
   press "Download JSON" to keep them in a file: Google may show the
   secret only this once.

7. Put the key into Sona.
   In Sona Manager, Cloud Storage: when you add a Google Drive
   account, choose "With my own Google key". For an account you
   already have, select it and press "Use my own Google key".
   Paste the Client ID (it ends in .apps.googleusercontent.com) and
   the Client secret, and press "Sign in".

8. Sign in. Your web browser opens Google's sign in page.
   Google says "Google hasn't verified this app". That is expected:
   the app is your own. Press "Advanced", then "Go to" and your app's
   name ("unsafe" is part of that link's name).
   If Google asks which parts of your Google account the app may use,
   check the box for your Google Drive files, then press "Continue".
   When the browser says "Success", come back to Sona Manager.

Your key is kept on this computer only, in rclone's settings file in
your home folder, which only you can read. To stop using it, select
the account in Cloud Storage, press "Use my own Google key", and
choose to go back to rclone's shared key.

Each line of the Cloud Storage list says which key a Google Drive
account uses.


Changing a cloud account, and which folder it starts in
-------------------------------------------------------

In Sona Manager, Cloud Storage, "Change the selected account" opens the
settings of the account selected in the list. For another computer over
SFTP (SSH) that is its address, port, user name, password, key file and
the key file's passphrase; for Nextcloud and other WebDAV servers, the
address, user name and password. Password boxes start empty: leave one
empty to keep the password saved. "Forget the saved password and
passphrase" is for changing to signing in with a key file only.

Every kind of account has "Start in which folder". Over SFTP an account
starts in the home folder of the user it signs in as (for root that is
/root), and you can't go above it. Type / to see the whole other
computer, or a folder such as /home or /var/www to start there. For
Google Drive, Dropbox and the others, a folder name such as Work shows
only that folder of the account. Leave it empty to start where it
started before. "Add a cloud account" asks the same question for SFTP
and WebDAV accounts.

The new settings are tried before they are saved. If they don't work
(the password is refused, or the folder isn't there), the account is
left exactly as it was, and Sona Manager says why. The start folder is
kept in ~/.config/sona/cloud/NAME.env.


Backups and saving your setup
-----------------------------

Sona Manager's Backup menu:

- Back Up My Files: copies Desktop, Documents, Downloads, Music,
  Pictures and Videos to a folder you choose, for example a USB drive.
  Doing it again only copies what changed.
- Restore My Files: copies them back. Files you changed since the backup
  are kept.
- Save My Setup: saves the programs you added, your services, your Linda
  settings and your Flathub programs.
- Restore My Setup: on a new Sona computer, puts all of that back.

In a terminal: sona backup DIR, sona restore-files DIR, sona save-setup
DIR, sona restore-setup DIR.


Bluetooth, pairing and your phone
---------------------------------

Sona Manager, Devices, Bluetooth lists your Bluetooth devices. Search for
devices finds new ones in pairing mode; Enter on one pairs, trusts and
connects it (or connects or disconnects one that is paired), and Delete
forgets it. Let other devices find this computer gets it ready to pair
for 3 minutes: Bluetooth on, visible, and ready to be asked.

When a device asks to pair, Sona Bluetooth Pairing says the device's name
and its code aloud and asks in an ordinary window, which the screen reader
reads: Enter is "Yes, pair" and Escape is "No, refuse". Choose yes only if
the device shows the same code. Nothing pairs unless you say yes, and a
device you said yes to is trusted, so it reconnects by itself later. A
headset that needs a code is offered 0000; press Enter to use it. A
device that was never paired asks before it connects. Blueman's own
pairing pop-ups are switched off for this (in Blueman's plugin list,
AuthAgent; switch it back on there if you prefer them).

The same program can also look for devices itself. Open Your Phone on This
Computer in the Main Menu, and in Pair headphones, keyboards, mice and
braille displays choose the kind: Headphones or speakers, Keyboard, Mouse
or trackpad, or Braille display. Put the device in pairing mode and choose
Search for devices: it looks for 20 seconds and says each one it finds.
Choose yours in Devices found, then Pair and connect. For a keyboard, type
the code you hear on that keyboard and press Enter on it. After headphones
it asks whether all sound should play through them (Play sound on this
computer again goes back), and after a braille display whether the screen
reader should use it. Forget this device removes one.

Your phone on this computer (the button on the Bluetooth page, or Your
Phone on This Computer in the Main Menu) opens the same program at that
part. Choose My phone is an iPhone, or an Android phone, then:

- Start phone keyboard: this computer becomes a Bluetooth keyboard called
  Sona Keyboard. Pair it on the phone, then go to the Phone keyboard
  button: every key goes to the phone, and F1 to F12 send VoiceOver or
  TalkBack commands (F1 says them; F12 leaves).
- Start phone screen and sound, iPhone: the phone's screen and sound,
  VoiceOver too, come to this computer as "Sona Computer" (Control
  Center, Screen Mirroring). This needs Let an iPhone show its screen
  here on the Bluetooth page switched on once (a password is asked). It
  announces this computer on your home network and opens TCP ports 7000,
  7001 and 7100 and UDP ports 5353, 6000, 6001 and 7011. Nothing answers
  on them until you start the phone screen, and it stops when you choose
  Stop or close the window. Switch it off the same way.
- Start phone screen, sound and control, Android: with a USB cable and USB
  debugging on, or Connect Android over Wi-Fi (Wireless debugging), the
  phone's screen opens in a window called Android phone; its sound plays
  here (Android 11 and newer) and what you type there goes to the phone.
- How to use this explains each step for your kind of phone.

Sona Bluetooth Pairing is by Carol Weeks, a Sona user
(github.com/carol-weeks/sona-bt-pair), under the GNU Affero General Public
License, version 3; Sona builds it from the team's copy,
github.com/sona-groop/sona-bt-pair. Its licence and
README are in /run/current-system/sw/share/doc/sona-bt-pair. It can be
removed (Sona Manager, Installed Programs, Uninstall, or "sona remove
bluetooth-pairing"; see Programs made by the Sona team); Blueman's own pairing pop-ups then ask again.


Fingerprint reader
------------------

If your computer has a fingerprint reader, you can use your finger
instead of typing your password for sudo and password windows. To set it
up: Sona Manager, Sign-in and Security, Set up fingerprint (or the
Actions menu, Set Up Fingerprint). Sona Manager tells you when to put
your finger on the reader and lift it, about ten times. Test my
fingerprint and Remove my fingerprints are next to it. In a terminal:
sona fingerprint (and sona fingerprint test, sona fingerprint remove).

When sudo asks for your finger and you would rather type your password,
press Control+C once and it asks for the password instead. In the
"Administrator password needed" window, the password field is ready to
type in once the reader stops waiting for a finger (or when it does not
know the finger); until then the window says "Place your finger on the
reader".


Maker Tuning: your computer's own sound settings from its maker
---------------------------------------------------------------

Makers tune every model in its Windows sound driver: an equalizer that
makes small laptop speakers sound full (Dolby on many Lenovo laptops),
and how the sound chip's sockets and speakers are wired. Maker Tuning
gets the same for Linux, without Windows.

Sona Manager, Devices, Maker Tuning:

- Check this computer: finds your computer's maker and model, looks it up
  in the maker's own driver list (the one the maker's Windows updater
  reads), downloads the sound driver made for it (usually 100 to 500 MB),
  reads what Linux can use, and deletes the download. Nothing is changed
  and nothing from the driver is run. The list then says what was found.
- Listen without the tuning, Listen with the tuning: a short sample
  (a beat, a chord and a hi-hat) on the built-in speakers.
- Apply the speaker tuning, Undo the speaker tuning: the tuning becomes
  a sound output of its own, "Built-in speakers, tuned by the maker's
  settings", which plays into the built-in speakers only. Headphones,
  USB headsets and Bluetooth are never changed, and when headphones are
  plugged into the laptop's own socket the tuning steps aside by itself.
- Apply the pin settings, Undo the pin settings: only when the maker's
  driver wires the sound chip differently from your BIOS. It asks for an
  administrator's password, takes a few minutes and works after a
  restart; it can also be undone in Updates.

It also mentions what else it noticed (a newer BIOS, a battery charge
limit or power modes Linux supports) without changing anything.

In a terminal: sona-tune check, sona-tune listen before (or after),
sona-tune apply, sona-tune undo, sona-tune status.

So far ASUS (motherboards and laptops) and Lenovo computers are looked
up, and Dolby's tuning is read. Other makers, and Realtek's, Waves' and
Bang and Olufsen's tunings, are listed as "not yet". Most desktops have
no built-in speakers, so there they find nothing to tune.


How Sona is put together
------------------------

Sona itself (the desktop, Sona Manager, Linda and the programs) comes
from github.com/sona-linux/Sona. That is how updates bring new Sona
features as well as fixes: every Sona computer gets the new Sona the next
time it updates.

Sona comes out in two ways. Weekly updates follow Sona's stable branch:
once a week, on Monday at 4 AM Chicago time, a job on GitHub checks
Sona's main branch with the same checks every change must pass, and
only then moves stable up to it. An urgent fix goes out the same way at
once. Daily updates follow main: every change the day it is made. Which
one a computer has is one line in /etc/nixos/flake.nix:
github:sona-linux/Sona/stable for weekly, github:sona-linux/Sona/main
for daily. Choose it in Sona Manager, Updates, Weekly or daily updates,
or with sona track weekly or sona track daily.

New installs get weekly updates. A computer installed before December
23, 2026 has the bare address github:chasecichorz/Sona, which is main; if
nobody chose, its next update moves it to weekly updates once, and says
so. A computer whose flake.nix was set up by hand is never moved, and a
choice someone made is never changed. Moving to weekly never takes Sona
back to an older version: a computer that already has a newer Sona keeps
it until the weekly version is newer. (The testing version, taken out on
December 7, 2026, is now daily updates.)

Sona's code moved from github.com/chasecichorz to github.com/sona-linux
on December 23, 2026. GitHub sends the old address on to the new one, so
a computer with github:chasecichorz/Sona in its flake.nix keeps working,
and Sona treats it just like the new address: same weekly or daily
updates, and nothing is changed for the new name alone. When Sona writes
the line (a new choice of weekly or daily, or the move to weekly), it
writes the new address.

Apps update every day, apart from the rest. The apps are Sona's own
programs and the team's, each in a repository of its own (Sona Studio,
Sona Media Center, Postroom, Virtual Cables and the others, and the team
programs in Sona Manager's catalog), and the programs from others whose
versions Sona keeps itself (Brave, Claude Code, Codex, Antigravity,
TeamTalk, BrailleBlaster, RS Games, Freight Fate and the online games).
Everything else is the core: NixOS, Linda, the desktop and Sona Manager
itself, which comes weekly or daily as chosen above. Every day, after
main passed Sona's checks, a job on GitHub builds and starts each new
version on the weekly Sona, runs the weekly Sona's own tests of it (the
Codex Window with the new Codex, for one), and publishes main's app
versions on Sona's app-pins branch. Each computer then takes them (sona
update apps, by a timer every day unless the person turned it off): it
writes them to /etc/nixos/sona-app-pins.json, which Sona reads next to
flake.lock, and builds only the apps from it. flake.lock, and so the
core, is not touched. An app that is open is updated after it closes. An
app whose new version needs a newer core waits for the weekly release.
Each app update is a change in Recent Changes, so Undo, sona revert and
the boot menu's older versions take it back like any other. While the
computer runs an older version from the boot menu, the apps stay as they
are too. On Arch, the same buttons update Sona's installed app packages
from Sona's repository, apart from the rest of Arch.

The programs from Flathub are not in the system at all. Each person's are
in their own home folder (~/.local/share/flatpak), where Flatpak installs
and updates them. After an update of the apps or of everything, Sona
starts "sona update flathub" as each person who has some, never as root,
because root must not touch what is in someone's home folder. Those that
were installed for everybody, with Flatpak itself, are updated too.

Your computer's own part is in /etc/nixos:

- configuration.nix: your own settings, written by the installer: your
  user name, language, time zone and disks. This is the file you change.
- hardware-configuration.nix: your computer's hardware, found by the
  installer. You normally leave it alone.
- flake.nix: says this computer is a Sona computer, and gets Sona from
  GitHub.
- flake.lock: which version of Sona this computer has. Updating changes
  it; Sona's own flake.lock then picks the versions of NixOS, Linda and
  Home Manager that go with it.
- sona-apps.json, sona-services.json, sona-settings.json and the other
  sona-*.json files: what you changed with Sona Manager.

Every change you make creates a new version of the system. The old
versions stay in the boot menu, so if a change breaks something, restart
and pick the previous version. The boot menu lists the newest version
first. You don't need to see the screen: right after the boot menu beeps,
press Down Arrow once and then Enter to start the version before. Press
Down Arrow twice for the one before that.


Changing your system
--------------------

Everything here can be done in Sona Manager, with no terminal:
- Programs: All Software and Find New Software install them; Installed
  Programs removes them.
- Any NixOS setting: the Settings category (about 10,000 of them), with
  Save and Put back Sona's default.
- NVIDIA graphics: the Hardware category sets up the right driver.
- Going back: Recent Changes and Updates, Undo last change.

For people who like to edit the system by hand, the advanced way:

1. Edit /etc/nixos/configuration.nix (for example: sudo nano
   /etc/nixos/configuration.nix).
2. Apply it:

       sudo nixos-rebuild switch --flake /etc/nixos#sona

To add a program by hand, find its name at search.nixos.org (Packages),
and add it to the "packages" list of your user in configuration.nix, for
example:

    packages = with pkgs; [ audacity ];

The installer sets up NVIDIA graphics by itself. If you add an NVIDIA
card (GTX 16, RTX or newer) to a computer later, Sona Manager's Hardware
category sets it up. By hand, these lines in configuration.nix do the
same:

    services.xserver.videoDrivers = [ "nvidia" ];
    hardware.nvidia.open = true;
    hardware.nvidia.modesetting.enable = true;

For a GTX 750, GTX 900 or GTX 1000 card, NVIDIA's 580 driver with its
closed modules instead:

    services.xserver.videoDrivers = [ "nvidia" ];
    hardware.nvidia.open = false;
    hardware.nvidia.modesetting.enable = true;
    hardware.nvidia.package = config.boot.kernelPackages.nvidiaPackages.legacy_580;


Trying a program without installing it
--------------------------------------

In Sona Manager, select a program in All Software or Find New Software and
press T (or Try it). It runs without being installed; when you close it,
it is gone. In a terminal the same is:

    nix shell nixpkgs#audacity -c audacity


Updating
--------

Check for updates in Sona Manager, and saying yes when it asks, gets the
newest Sona (this week's, with weekly updates; today's, with daily
updates): new Sona Manager features, and the newest fixes for NixOS, Linda and your programs. After an update adds new entries to What's new in Sona, a "What changed in Sona" window opens at login reading only the new entries you have not seen yet (you can also open it anytime from Sona Manager's Help menu, Updates category, or "sona whats-new" in a terminal). Inside Sona Manager, press Control+J (Actions, Jump to a Setting or Category) and type everyday or Windows names like "task manager", "wifi", "default browser", "speech speed", or "uninstall" to jump straight to the right page. In a
terminal, updating is:

    sona update

If something is wrong after an update, restart and pick the previous
version in the boot menu: right after it beeps, press Down Arrow once and
then Enter.


Good to know
------------

- sudo asks for your password.
- Zsh is the default terminal shell on Sona, with full tab completion
  (including the sona command, Nix commands, and standard tools),
  case-insensitive matching, matches shown on the first Tab press,
  shared history, and Up/Down history search by prefix. Bash stays
  installed with the same single-Tab and case-insensitive completion
  fixes. To switch an account to Bash (or back to Zsh): Sona Manager,
  Accounts, select the person, then "Terminal shell: Zsh or Bash".
  Terminals opened after that start the one chosen. In a terminal: sona
  user-shell YOURNAME bash (or zsh). (chsh alone does not last on NixOS:
  the next update puts the shell back.)
- Sona's own programs (Linda, the voices, Sona Manager and the others)
  are downloaded ready-built from Sona's own server, so an update does
  not have to build them on your computer. Each one is signed, and a
  changed one is refused. If the server is down, they are built on your
  computer instead. To switch this off: Sona Manager, Settings, search
  for ready-built.
- SSH is on, so you can log in to your computer from another computer on
  your network with your user name and password.
- Syncthing runs for your user. Open it from the menu (Syncthing Web UI).
  Only you can open its page; other accounts on the computer cannot.
- Old system versions are cleaned up once a week (you can change this in
  Sona Manager, Disk Space, Scheduled cleaning). The current version and
  the two before it are kept, and also the last one with the Sona from
  before this one and the one the computer was started with, so the boot
  menu always has a way back. Other old versions, such as per-person
  installs and desktop settings, are deleted after 30 days.

Helping with Sona
-----------------

Anyone can help, and most ways need no programming: reporting a
problem, asking for a feature, testing on daily updates, trying Sona on
your own computer, helping other people, improving this manual, sharing
a program you made, or changing Sona itself. CONTRIBUTING.txt explains
each way, step by step, in plain text:
https://github.com/sona-linux/Sona/blob/main/CONTRIBUTING.txt

Adding your own program to Sona
-------------------------------

Made an accessible program with a free license? Anyone can offer it to
Sona, without waiting for the Sona team. Keep it in its own public
repository on GitHub, and open a pull request on Sona that adds one
entry to team-software/catalog.json and, if it needs one, one recipe
file. An automatic check on GitHub tries it and says in a comment what
to fix. When it passes and a trusted Sona reviewer approves it, it is
merged by itself, and every Sona computer offers it under All
Software, Made by the Sona team. CONTRIBUTING.txt has every step, for
the gh command or the GitHub website, and also says how to update a
program or take it out:
https://github.com/sona-linux/Sona/blob/main/CONTRIBUTING.txt

How Sona works underneath
-------------------------

For the technically curious: what in Sona is NixOS and what is Sona's
own, how Sona Manager's choices become NixOS settings, how the Main Menu
finds programs, and how updates stay current. It is in HOW-SONA-WORKS.txt
(on a Sona computer: /run/current-system/sw/share/doc/sona/how-sona-works.txt)
and on the website: https://sonalinux.com/how-sona-works.html

Licence
-------

Sona is free software under the GNU General Public License, version 3 or
(at your option) any later version. The full text is in the file LICENSE.
You may use, study, share and change Sona under its terms.

A few parts carry their own licence file and keep it:
- teamtalk-bot: MIT licence (it began as Gumerov Amir Eduardovich's
  TTMediaBot). MIT allows it to be shared as part of Sona.
- Programs and data Sona brings in from elsewhere (NixOS, Linda, voices,
  sound packs taken from other projects, the loop library and so on) keep
  their own licences.

Where Sona gets other people's work
-----------------------------------

Sona downloads what it builds from only two places on GitHub: Sona's own
organization, github.com/sona-linux, and Carol and Josh's,
github.com/sona-groop. NixOS (nixpkgs) and Home Manager come from their
own homes. For the work of other people, sona-linux keeps an unchanged
copy, a mirror, that is brought up to date from the original
(tools/sync-mirrors.sh). Each program stays its authors' work, under its
own licence, and the original is where it is made:
- Linda, the screen reader, by its developers: github.com/getlinda/linda
  (Sona's copy: github.com/sona-linux/linda).
- Cthulhu, Fenrir and I38, by Storm Dragon: git.stormux.org/storm/cthulhu,
  git.stormux.org/storm/fenrir and git.stormux.org/storm/I38 (copies:
  sona-linux/cthulhu, sona-linux/fenrir and sona-linux/I38).
- DECtalk: github.com/dectalk/dectalk (copy: sona-linux/dectalk).
- DECtalk PC card emulation, by Brandon Hennis: github.com/kc0usm-collab/dtpc1
  (copy: sona-linux/dtpc1). Its DECtalk ROMs and software are DIGITAL's,
  free to use and pass on but never to be sold; its README says so.
- Retro voices, by Devin Prater: github.com/devinprater/retro-tts-pack
  (copy: sona-linux/retro-tts-pack), with numtide's flake-utils and
  nix-systems (copies: sona-linux/flake-utils, sona-linux/nix-systems).
- The Windows XP theme and icons, by the B00merang Project:
  github.com/B00merang-Project/Windows-XP and
  github.com/B00merang-Artwork/Windows-XP (copies:
  sona-linux/windows-xp-theme, sona-linux/windows-xp-icons).
- The CMU Pronouncing Dictionary in Fun with Language, by Carnegie Mellon
  University: github.com/cmusphinx/cmudict (copy: sona-linux/cmudict).
- Ready-made program files, kept as releases: BrailleBlaster by the
  American Printing House for the Blind (sona-linux/brailleblaster-releases,
  from github.com/aphtech/brailleblaster), the RS Games Client by RS Games
  (sona-linux/rsgames-client-releases), Steam Audio by Valve
  (sona-linux/steam-audio-releases) and Freight Fate by Orinks
  (sona-linux/freight-fate-releases, from github.com/orinks-games/Freight-Fate).

# Rules for AI assistants working on Sona

This file is for every AI helper that works on Sona's code: Claude Code,
Codex, Gemini, Antigravity, and any other. CLAUDE.md and GEMINI.md in this
folder point here, so there is one set of rules for all of them. When you
learn a lesson the hard way, add it here (by pull request), so that every
helper of every developer learns it too.

## First: the rules for any Sona computer

Read and follow ai-rules/on-a-sona-computer.md before anything else. On a
Sona computer it is already loaded for you. It says how not to break the
screen reader of the person you work with, and how to fix it if you do.

## Then: what was learned the hard way

LESSONS.md holds what earlier helpers learned while building and testing
Sona: what went wrong, why, and what to do instead, by area (speech,
sound, private test displays, hidden virtual machines, made-up hardware,
Nix and startup, updates, install discs, Wine). Read the sections that
touch your work before you start, and add new lessons there.

## Who Sona is for

Sona is a Linux, built on NixOS, for blind people. Its developers use
screen readers too. Speech and keyboard access are the product: a change
that looks finished but is not read aloud is not finished.

## How changes go in

- CONTRIBUTING.txt is the guide for people: every way to help, and the
  same rules as here, in plain words. When a rule here changes in a way
  a person contributing would notice (how changes go in, the checks,
  where things are), change CONTRIBUTING.txt in the same pull request.
- Programs that are not a core part of Sona live in repositories of
  their own (since December 16, 2026), and Sona builds them from there:
  Sona Studio, Sona Media Center, Sona MUD, Sona Jukebox, Talking Maps,
  AudioVault Desktop, Virtual Cables, the SonoBus window, the TeamTalk
  bot, Codex Access, CodeRabbit and the sound packs (all
  github.com/sona-linux/NAME), Carol's programs (github.com/sona-groop),
  Open World and the rest of the team's games. Change a program in its
  own repository; Sona's daily version refresh brings it in (flake.nix,
  sonaApps). The checks for them stay here, and get them in their old
  folders (sonaTestRoot in flake.nix). New programs get a repository of
  their own too, not a folder here.
- Sona downloads its sources from only github.com/sona-linux (Sona's
  own organization) and github.com/sona-groop (Carol and Josh's), plus
  NixOS/nixpkgs and nix-community/home-manager, which stay where they
  are (their size, and their own security). Other people's work comes
  from unchanged copies in sona-linux, listed in tools/mirrors.conf and
  kept up to date by tools/sync-mirrors.sh (fast-forwards and new tags
  only; never a force-push or a deletion). A new outside source gets a
  mirror first (the top of tools/sync-mirrors.sh says how), then the
  recipe, flake input or catalog entry names the mirror. Credits and
  homepages stay with the real authors. Release files (fetchurl of
  someone's GitHub release) go into sona-linux/NAME-releases, which
  tools/sync-mirrors.sh fills with each new version.
- No program is held at an old version (Chase, December 25, 2026; only
  the Linux kernel may be, when a new one breaks something). A daily job
  (.github/workflows/refresh-versions.yml, tools/refresh-programs.py)
  moves everything Sona is made of to its newest version, and refresh.nix
  says what proves that it works: it builds, it starts
  (program-starts.nix), and its own tests pass. So don't type a version or a
  fingerprint in a recipe: put them in program-versions.json, with where
  newer ones come from ("from"; the top of tools/refresh-programs.py
  explains each kind), read them in the recipe through sonaVersions, and
  add the program to refresh.nix. A new flake input needs a line in
  refresh.nix too. The "programs" check stops a program that is missing.
  A version that did not work is held back alone, and an open issue with
  the label "versions held back" says which and why.
- Never push to main. Work on a branch, in a git worktree of your own
  (git worktree add), not in the person's main checkout.
- Most Sona computers follow the stable branch (weekly updates), not
  main. Every Monday at 4 AM Chicago time, .github/workflows/
  weekly-release.yml runs the required checks on main (but for those of the
  install disc) and, only if they pass, moves stable up to that commit
  (tools/promote-stable.sh). What fails is tried a second time; if it
  passes then, the page of the run says so, and that test needs mending. So a
  merged change reaches most people up to a week later; Chase, the team
  and testers choose Daily updates (sona track daily), which follow main.
  Pull requests still go to main; never push to stable or open pull
  requests against it.
- Apps update daily, the core weekly. The apps are the app inputs in
  flake.nix (lib.appInputNames), the pinned entries of
  team-software/catalog.json, and the programs of program-versions.nix
  that don't say "part": "core"; the core is everything else (NixOS,
  Linda, the desktop, Sona Manager). Every day .github/workflows/app-pins.yml
  checks main and publishes its app versions on the app-pins branch
  (tools/publish-app-pins.sh); computers take them with "sona update
  apps" into /etc/nixos/sona-app-pins.json (app-pins.nix), never into
  flake.lock. So a fix in an app's own repository reaches weekly
  computers the next day, but a change in this repository (including how
  an app is built) waits for the weekly release. The job builds and starts
  each new version on stable first; an app whose new version needs a newer
  recipe or core keeps the one it had until then. Never push to app-pins
  by hand. A fix that cannot wait a week gets the label
  "urgent": once merged, it sends all of main to stable after the same
  checks. A merge by a person starts that at once; a merge by GitHub's own
  token starts nothing, and waits for the next merge or GitHub's hourly
  look, which GitHub runs seldom. Then start it by hand:
  gh workflow run weekly-release.yml.
- Changes go up as pull requests to main. Never merge one unless the
  owner (Chase) has said "merge" for it. Never force push, never delete
  someone else's branch.
- Name pull requests in plain English for what a user notices, and refer
  to them by name, not only by number.
- Every change a user can notice gets a plain-English entry at the top of
  WHATS-NEW.txt, under the heading for the day, newest first. Say what it
  is and how to turn it off or change it. When two branches both add
  entries, keep both sets under the one heading.
- Update README.txt when keys, programs or behaviour change.
- Never change a choice a user already made, in an update (their sound
  pack, their screen reader, a switch they turned off). New things are
  offered, not forced.
- Sona is not always the only desktop or the only system. The same
  programs run on Arch (Sona's Arch packages, sonalinux.com/arch), next
  to GNOME, KDE or anything else the person has. So:
  - Never write over a setting the person made outside Sona: another
    desktop's theme, font, keys or screen reader settings. Write into
    another program's settings only where nobody set them, or where Sona
    wrote them before (sona-settings: share_setting does this for GNOME's
    look; checks/shared-settings-test.py).
  - Never start, restart or keep alive something the person closed (a
    screen reader quit with Insert+Q stays quit).
  - Do not assume NixOS: no /run/current-system or /nix paths written into
    a program, and no writing to /etc/nixos except through Sona Manager.
- Ask before big changes that reach every Sona user (swapping a part of
  the desktop, removing a feature or a program).
- Do not change servers you were not given (Sona's help desk relay and
  download servers belong to other people). Never run assist/server-setup
  anywhere real. Never upload install discs unless asked.
- Never commit secrets, keys or personal details.
- Before you take away a server, an address, a store of ready-built
  parts or a download that Sona computers use, find out what still
  uses it. Computers that have not updated yet still use the old one.
  Put a redirect in place first, or keep the old one working for some
  weeks. On December 8, 2026 the old store of ready-built parts was
  removed the night everything moved to sonalinux.com. Computers that
  had not updated then had to build everything themselves, and the
  updates failed on the weaker ones until a redirect was added.
- When you report a change, say how far it has got: merged, on stable
  (weekly updates), on the install disc, or really on the person's
  computer. A fix that is
  merged does nothing on a computer until it updates.

## How to take on a job

Sona's developers often give their helpers several jobs at once, and
each one must hold up on NixOS and on Arch. Work like this, whoever you
are working for.

- Know what "done" means before you start. Write it in one or two
  sentences at the top of your plan or pull request: what works, on
  which systems, and which test proves it. If the person did not say,
  use this: it works on NixOS and on Arch; a test fails before the
  change and passes after it; and where speech matters, the speech was
  recorded and turned back into text (LESSONS.md, sections 2 and 5).
- Both systems, every time. Sona Manager, the apps and everything else
  that also ships on Arch get checked on both ("On both systems", below,
  says what exists today). Never say "works on both" when only one was
  tested.
- Proof, not promises. Write the test first and see it fail, then make
  the fix. "It builds" and "exit code 0" say nothing about what a person
  hears.
- One goal, one branch, one pull request. Jobs that have nothing to do
  with each other get a worktree and a pull request each, even when they
  came in one message. In a bug hunt, each bug gets its own pull request.
- Put a limit on open jobs. "Find and fix bugs" or "make it rock solid"
  has no end. Take an area and a limit (at most ten bugs, unless the
  person set another), fix those, then stop and list what is left, with
  the cause where you know it.
- Big jobs: plan first. Write the plan to a file: steps in order, each
  small enough for one pull request, each with its own "done". Get the
  person's yes, then do one step at a time. Keep the plan file up to
  date, so that another helper can carry on from it.
- Expect to be stopped. Helpers have a limit on how many steps they may
  take, and computers restart. Commit and push your work in progress
  before long builds and when you are near your limit. Then say exactly
  where you stopped and what comes next.
- Main moves often. Just before you mark a pull request ready, merge
  origin/main into it again. Then run every required check and both
  evaluations again on the result, not only the parts the merge touched.
- A second opinion for risky changes. Before merging a change to
  updates, the installer, login, Assist or anything that runs as root,
  have a helper that did not write it review it. In Claude Code, that is
  /code-review followed by the pull request's number.
- Report in a few plain sentences, with no tables:
  - what changed
  - the pull request's name and number
  - what was tested, and on which system
  - what was not tested
  - how far it has got (see the end of the section above)

A job given well looks like this, and you can suggest it to the person:

  "Goal: the Updates page works the same on NixOS and on Arch. Done
  means a test that fails before the fix and passes after, on both. Run
  the required checks and a hidden virtual machine on each. Record what
  Linda says where speech matters. One pull request per fix, merge when
  everything passes. Tell me what was not tested."

When a job you are given is vague, write it out like this yourself.
Before a big change, check it with the person.

## Before you call something done

Run these from inside your worktree:

- One Python file:
  nix shell --inputs-from . nixpkgs#python3Packages.pyflakes -c pyflakes FILE
- The checks every pull request must pass:
  nix build --no-link .#checks.x86_64-linux.programs .#checks.x86_64-linux.hardware .#checks.x86_64-linux.installer .#checks.x86_64-linux.linda-sources
- That a whole system and the install disc still evaluate:
  nix eval --raw .#sona-system.drvPath
  nix eval --raw .#nixosConfigurations.sona-iso.config.system.build.toplevel.drvPath
- For changes to the installer, or to what an installation needs: a real
  installation from the install disc in a hidden virtual machine, with
  GitHub cut off (the top of the script says more), one with "full drops"
  (the network goes away again and again), and one with "full nosona"
  (Sona's own server goes away in the middle).
  nix build .#sona-iso
  nix shell --inputs-from . nixpkgs#qemu nixpkgs#libarchive -c python3 tools/test-install-disc.py result/iso/*.iso full nogithub
  The big disc (.#sona-mega-iso) has to install without any internet: test
  it with "full nonet" instead.
- For changes to secure-boot/, or to what it shares with the regular Sona
  (the install disc, the installer, the boot menu, kernel parts): the hidden
  PCs of 2014, with Secure Boot on, off and without UEFI. The first is quick
  and has the installed computer (updates, going back, Windows beside it);
  the other two start the disc and install from it. Each script's top says
  more.
  nix build -L --no-link .#sona-secure-boot-test
  nix build .#sona-secure-boot-iso
  python3 secure-boot/test-live.py result/iso/sona-secure-boot.iso NEW-FOLDER
  python3 secure-boot/test-install.py result/iso/sona-secure-boot.iso NEW-FOLDER
- For changes to startup, the desktop, keys or speech, the big test: a
  whole Sona in a hidden virtual machine that must reach the desktop and
  speak. Unset DISPLAY and WAYLAND_DISPLAY first.
  nix build -L --no-link .#sona-vm-test
  nix build -L --no-link .#sona-desktop-keys-test
- For changes to the keys or the lists of a program's window, the keys
  typed on the virtual machine's own keyboard with the screen reader
  running (Sona Studio, Virtual Cables, Sona Manager; then Sona Telegram):
  nix build -L --no-link .#sona-studio-keys-test
  nix build -L --no-link .#sona-telegram-keys-test
- Windows are tested on a private Xvfb display with stand-ins for every
  command that would change something, never on the real display.
- Stand-ins on PATH are not enough for Sona Manager (sona-tools/sona): it
  puts /run/wrappers/bin and /run/current-system/sw/bin first on its own
  PATH when it starts, so it finds the real sudo, pactl and systemctl.
  On December 8, 2026 a window test pressed a button that ran the real
  "sudo sona ..." and rebuilt the computer. Cover the real programs in a
  private view of the files instead (bubblewrap: --ro-bind STAND-IN
  "$(readlink -f /run/wrappers/bin/sudo)", and the same for each program
  in /run/current-system/sw/bin), and check inside that the real paths
  now are the stand-ins before the window starts.

- Tools you build only for a test ("nix build --no-link") can vanish
  while you still use them: Sona cleans the store once a day (the
  sona-clean timer), and takes what nothing points to. Build them with
  "-o" and a result link in your scratch folder, which keeps them.

### On both systems

Everything above runs on NixOS. For Arch, today:

- The Arch side of Sona Manager (sona-tools/sona_arch.py) and the app
  updates on Arch are tested with stand-ins for pacman and the rest, in
  checks/manager-backends-test.py, checks/app-updates-test.py and
  checks/software-categories-test.py. Add your Arch case there when you
  change what Sona does on Arch. The window itself, as Arch has it, is
  typed at on a hidden display in checks/all-software-arch-test.py (part
  of the manager-window check).
- The hidden Arch virtual machine test, tools/test-arch.py, is Arch's
  sona-vm-test. Sona is installed from Sona's Arch disc (the published
  one), and Linda must be heard at the first start (wavcapture and
  whisper). Then Sona Manager is used with keys typed in the machine
  (Get Support, Updates, Speech, Installed Programs, System), and it
  updates the whole computer with its own Updates category, password
  window and all, from Arch's mirrors and sonalinux.com/arch. After the
  restart Linda must be heard again, and Check for updates must say
  nothing is left. It needs only Nix, and took 6 minutes on December 24,
  2026 (the update grows as the published disc gets older):
    env -u DISPLAY -u WAYLAND_DISPLAY python3 tools/test-arch.py --sona-tools .
  "--sona-tools ." puts this checkout's sona-tools in place before the
  checks (and keeps them there through the update). "--package FILE"
  does the same for a package you built. "--keep" keeps the installed
  disk, and "--disk FOLDER/installed.qcow2" skips the install the next
  time. The top of the script says more.
- Run it for changes to Sona Manager, the Sona desktop, speech, the
  update or anything else that also ships on Arch. A pull request that
  touches Arch says "Arch: tested in the hidden Arch machine" and what
  the run checked, or, when it was not run, "Arch: tested with stand-ins
  only" and what a person should try on a real Arch computer.
- Code that also runs on Arch must not take NixOS for granted (see "How
  changes go in").

Say plainly in the pull request what was tested and what was not (real
hardware, a real screen reader, a real account).

## Keys

Before giving a key to anything, check that Linda, Orca and the Sona
desktop do not already use it (Linda's own gestures, sona-desktop.nix,
checks/desktop-keys-test.py). Control+Alt with the arrow keys belongs to
the screen reader (tables).

A window test that reads the window with no screen reader running cannot
see a key the screen reader keeps for itself. Linda searches a GTK 3 list
box by first letter (as Windows lists do) and takes every key typed on
its rows that types a character, letters and Plus, Minus and Equals alike
(not Space): L, M, S and the other letter keys of Sona Studio's lists
never arrived, nor Plus, Minus, M and T in Sona Manager's Sound page, and
every window test passed. A list whose rows have such keys of their own
gets the plain role "list" (own_letter_keys in sona-studio's
sonastudio/a11y.py; the same in virtual-cables, and in sona-tools/sona's
make_list(letter_keys=True) and keyed(), which does it for any list it
gives such a key), which Linda reads the same and does not search. A key is only proven when it was typed with Linda running:
checks/studio-keys-test.py does that, and also proves it can tell, by
typing the same letters at the programs as they were before. Add new
letter keys there.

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
  someone's GitHub release) go into sona-linux/NAME-releases: after
  changing such a recipe's version and hash, run
  tools/sync-mirrors.sh NAME-releases before the build can find it.
- Never push to main. Work on a branch, in a git worktree of your own
  (git worktree add), not in the person's main checkout.
- Most Sona computers follow the stable branch (weekly updates), not
  main. Every Monday at 4 AM Chicago time, .github/workflows/
  weekly-release.yml runs the required checks on main and, only if they
  pass, moves stable up to that commit (tools/promote-stable.sh). So a
  merged change reaches most people up to a week later; Chase, the team
  and testers choose Daily updates (sona track daily), which follow main.
  Pull requests still go to main; never push to stable or open pull
  requests against it.
- Apps update daily, the core weekly. The apps are the app inputs in
  flake.nix (lib.appInputNames) and the pinned entries of
  team-software/catalog.json; the core is everything else (NixOS, Linda,
  the desktop, Sona Manager). Every day .github/workflows/app-pins.yml
  checks main and publishes its app versions on the app-pins branch
  (tools/publish-app-pins.sh); computers take them with "sona update
  apps" into /etc/nixos/sona-app-pins.json (app-pins.nix), never into
  flake.lock. So a fix in an app's own repository reaches weekly
  computers the next day, but a change in this repository (including how
  an app is built) waits for the weekly release. Never push to app-pins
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
  GitHub cut off (the top of the script says more).
  nix build .#sona-iso
  nix shell --inputs-from . nixpkgs#qemu nixpkgs#libarchive -c python3 tools/test-install-disc.py result/iso/*.iso minimal nogithub
- For changes to startup, the desktop, keys or speech, the big test: a
  whole Sona in a hidden virtual machine that must reach the desktop and
  speak. Unset DISPLAY and WAYLAND_DISPLAY first.
  nix build -L --no-link .#sona-vm-test
  nix build -L --no-link .#sona-desktop-keys-test
- For changes to the keys or the lists of a program's window, the keys
  typed on the virtual machine's own keyboard with the screen reader
  running (Sona Studio, Virtual Cables, Sona Manager):
  nix build -L --no-link .#sona-studio-keys-test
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

Say plainly in the pull request what was tested and what was not (real
hardware, a real screen reader, a real account).

## Keys

Before giving a key to anything, check that Linda, Orca and the Sona
desktop do not already use it (Linda's own gestures, sona-desktop.nix,
checks/desktop-keys-test.py). Control+Alt with the arrow keys belongs to
the screen reader (tables).

A window test that reads the window with no screen reader running cannot
see a key the screen reader keeps for itself. Linda searches a GTK 3 list
box by first letter (as Windows lists do) and takes every letter typed on
its rows: L, M, S and the other letter keys of Sona Studio's lists never
arrived, and every window test passed. A list whose rows have letter keys
of their own gets the plain role "list" (own_letter_keys in
sona-studio's sonastudio/a11y.py; the same in virtual-cables and in
sona-tools/sona's make_list), which Linda reads the same and does not
search. A key is only proven when it was typed with Linda running:
checks/studio-keys-test.py does that, and also proves it can tell, by
typing the same letters at the programs as they were before. Add new
letter keys there.

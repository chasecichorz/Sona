# home.nix: your own settings, looked after by Home Manager.
#
# configuration.nix sets up the whole computer. This file sets up your own
# account: the desktop's settings, the sound packs, and what plays when
# you log in and out or plug in a USB device. It is applied every time you
# run nixos-rebuild, so a new computer gets the same desktop as the old one.
#
# The desktop keeps its settings in a settings store called dconf. Each
# group below under "dconf.settings" is one folder of that store. The ones
# written here go back to these values at the next rebuild. To keep a
# change for good, change it here instead.
#
# What is a matter of taste is not written there: the look of the desktop,
# the screen lock, Num Lock, the sounds, the keyboard and mouse. Those are
# Sona's own settings (sona-tools/org.sona.desktop.gschema.xml says where
# a new account starts), changed in Sona Manager, and no update touches
# what someone chose. In MATE, the second choice of desktop, they are
# MATE's own (sona-desktop.nix says where a new account starts there).

{ pkgs, lib, osConfig ? { }, sonaApps, ... }:

let
  xp = pkgs.callPackage ./xp-theme.nix { };

  # sona-sounds plays the desktop's sounds (log in, log out, USB devices,
  # windows), from the sound pack chosen in Sona Manager's Sound category.
  sona-sounds = pkgs.writeShellScriptBin "sona-sounds" ''
    export SONA_SOUND_PLAYER=${pkgs.pulseaudio}/bin/paplay
    export SONA_DCONF=${pkgs.dconf}/bin/dconf
    export GI_TYPELIB_PATH=${pkgs.glib.out}/lib/girepository-1.0
    exec ${pkgs.python3.withPackages (p: [ p.pygobject3 p.pyudev p.xlib ])}/bin/python3 ${./sona-sounds.py} "$@"
  '';

  # sona-dconf: reads or sets one of this account's desktop settings (they
  # are kept in a store called dconf) from a place where no desktop is
  # running: Home Manager's steps, at startup and at every update.
  #
  #   sona-dconf read KEY           prints the value; nothing if it has none
  #   sona-dconf default KEY VALUE  gives KEY this value only if it has none
  #   sona-dconf undo KEY VALUE     clears KEY only if it has exactly this
  #                                 value (the one Sona gave it), so a value
  #                                 someone chose themselves stays
  #
  # Why it exists. The settings tool used to be started with a message bus
  # of its own (dbus-run-session), inside "$( )" to catch what it printed.
  # The tool asks that bus for the desktop's file helpers (gvfs), which
  # nothing here needs, and they outlive the bus. Sometimes one of them
  # kept the "$( )" open, and the step never finished. Home Manager gave up
  # after five minutes, and logging in waits for Home Manager, so the
  # computer sat silent for five minutes at startup. That happened on one
  # start in four in the test virtual machine (checks/vm-test.py). On other
  # starts the helper crashed instead: the "gvfsd-fuse" crash in the logs
  # after every start.
  #
  # So reading is done without a bus, which it never needed. Setting needs
  # the bus, but what it prints goes nowhere, so nothing can wait on it.
  # The file helpers are switched off for both. And every call has a time
  # limit, so whatever else goes wrong, startup carries on.
  sona-dconf = pkgs.writeShellScript "sona-dconf" ''
    export GIO_USE_VFS=local
    dconf=${pkgs.dconf}/bin/dconf
    limit="${pkgs.coreutils}/bin/timeout 20"
    case "''${1:-}" in
      read)
        $limit $dconf read "$2" 2>/dev/null < /dev/null || true
        ;;
      default)
        if [ -z "$($limit $dconf read "$2" 2>/dev/null < /dev/null || true)" ]; then
          if [ -n "''${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
            $limit $dconf write "$2" "$3" > /dev/null 2>&1 < /dev/null || true
          else
            $limit ${pkgs.dbus}/bin/dbus-run-session --dbus-daemon=${pkgs.dbus}/bin/dbus-daemon \
              $dconf write "$2" "$3" > /dev/null 2>&1 < /dev/null || true
          fi
        fi
        ;;
      undo)
        if [ "$($limit $dconf read "$2" 2>/dev/null < /dev/null || true)" = "$3" ]; then
          if [ -n "''${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
            $limit $dconf reset "$2" > /dev/null 2>&1 < /dev/null || true
          else
            $limit ${pkgs.dbus}/bin/dbus-run-session --dbus-daemon=${pkgs.dbus}/bin/dbus-daemon \
              $dconf reset "$2" > /dev/null 2>&1 < /dev/null || true
          fi
        fi
        ;;
    esac
    exit 0
  '';

  # The sound packs. Pick one in Sona Manager's Sound category, under Sound
  # pack. Add your own by putting a sound theme folder in
  # ~/.local/share/sounds.
  # Sona's own packs (Coffee House, Arcade, Orchestra, Woodland, Country);
  # sound-packs/README.txt says how they were made.
  sonaSoundPacks = pkgs.runCommand "sona-sound-packs" { } ''
    mkdir -p $out/share/sounds
    cp -r ${sonaApps.sound-packs}/sona-* $out/share/sounds/
  '';
  # April 1st: on that day only, every desktop sound effect is a cow's moo
  # (sound-packs/april/SOURCES.txt). This is a hidden sound theme,
  # sona-april: the moos, and under every sound name any pack here uses a
  # link to one of them, so programs that play sounds by name through the
  # desktop (libcanberra) moo too while sona-settings points them at it.
  # Sona Manager does not offer it as a pack (Hidden=true).
  aprilSounds = pkgs.runCommand "sona-april-sounds" { } ''
    theme=$out/share/sounds/sona-april
    mkdir -p $theme/moos $theme/stereo
    cp ${sonaApps.sound-packs}/april/moo-*.oga $theme/moos/
    cp ${sonaApps.sound-packs}/april/index.theme ${sonaApps.sound-packs}/april/SOURCES.txt $theme/
    moos=($theme/moos/moo-*.oga)
    i=0
    for f in ${lib.concatMapStringsSep " " (p: "${p}/share/sounds/*/stereo/*") soundPacks}; do
      name=$(basename "$f"); name=''${name%%.*}
      [ -e "$theme/stereo/$name.oga" ] && continue
      ln -s "../moos/$(basename "''${moos[i % ''${#moos[@]}]}")" "$theme/stereo/$name.oga"
      i=$((i + 1))
    done
  '';
  soundPacks = [
    sonaSoundPacks                       # Sona's own five
    xp                                   # Windows XP
    pkgs.kdePackages.oxygen-sounds       # Oxygen, from KDE
    pkgs.kdePackages.ocean-sound-theme   # Ocean, from KDE
    pkgs.yaru-theme                      # Yaru, from Ubuntu
    pkgs.sound-theme-freedesktop         # freedesktop, the plain standard set
  ];
  rawRemoved = osConfig.sona.programChoice.removed or [ ];
  keptCommands = osConfig.sona.programsKeptCommands or [ ];
in
{
  options.home.packages = lib.mkOption {
    apply = xs:
      if rawRemoved == [ ] then
        xs
      else
        lib.filter (p: let n = p.pname or (lib.getName p); in !(builtins.elem n rawRemoved) || builtins.elem n keptCommands) xs;
  };

  config = {
  # Install the XP theme and icons, the sound packs and sona-sounds into
  # your account.
  home.packages = [ sona-sounds aprilSounds ] ++ soundPacks;

  dconf.settings = {
    # ===== Screen readers =====

    # Programs made for GNOME check these. Accessibility on, and Orca does
    # not start by itself, so it never talks over Linda. (GNOME had turned
    # this on, which is why Orca and Linda started together.)
    "org/gnome/desktop/interface" = {
      toolkit-accessibility = true;
    };
    "org/gnome/desktop/a11y/applications" = {
      screen-reader-enabled = false;
    };

    # ===== Keys =====

    # Sona's keys (Control+Alt+T, Control+Alt+N and the rest) are listed
    # in sona-desktop.nix, with the window manager's (Marco's) in
    # sona-desktop.nix too (wmSettings). Until December 20, 2026 the window
    # manager was Metacity, whose keys were set here, in GNOME's settings.

    # (MATE's own settings, Sona's keys in MATE among them, are defaults
    # for every account in sona-desktop.nix, so that a person's own
    # choices win. Until December 18, 2026 some were written here.)

    # ===== Log out, restart and shut down =====
    # Make sure nothing has hidden Log Out, Switch User or the command
    # line from programs that ask. These go back on at every update, in
    # case a setting got changed by mistake.
    "org/gnome/desktop/lockdown" = {
      disable-log-out = false;
      disable-user-switching = false;
      disable-lock-screen = false;
      disable-command-line = false;
    };
  };

  # ===== Cloud storage =====

  # Each cloud account added in Sona Manager's Cloud Storage category shows
  # up as a folder in ~/Cloud, from login on. sona-cloud@NAME runs
  # "rclone mount" for the account called NAME.
  systemd.user.services."sona-cloud@" = lib.mkIf (osConfig.sona.programs.cloud-storage.enable or true) {
    Unit = {
      Description = "Cloud storage %i, in the Cloud folder";
      After = [ "network-online.target" ];
    };
    Service = {
      Type = "notify";
      Environment = "PATH=/run/wrappers/bin";
      # If the program behind a cloud folder is ever killed (the computer
      # ran out of memory, say), the folder is left behind "not connected":
      # nothing can be done with it, and starting again failed for ever,
      # until the next login. So a leftover is let go of first, and again
      # whenever the program stops for any reason. The "-" in front means:
      # carry on when there was nothing to let go of (-q: and say nothing).
      ExecStartPre = [
        "-/run/wrappers/bin/fusermount3 -uzq %h/Cloud/%i"
        "${pkgs.coreutils}/bin/mkdir -p %h/Cloud/%i"
      ];
      # A folder's list of files is remembered for a day instead of five
      # minutes. Asking the service again is slow (Google Drive can take
      # half a minute), and meanwhile the folder looks empty. Changes made
      # elsewhere still show up: rclone asks the service what changed once
      # a minute, for the services that can say (Google Drive, OneDrive,
      # Dropbox, Box, pCloud).
      # The folder of the account to start in, if it isn't its top (over
      # SFTP: the user's home folder). Sona Manager writes it, when one is
      # chosen in Add a cloud account or Change the selected account; "/"
      # is the whole other computer. "-": no file, start at the top.
      EnvironmentFile = "-%h/.config/sona/cloud/%i.env";
      ExecStart = "${pkgs.rclone}/bin/rclone mount %i:\${SONA_CLOUD_FOLDER} %h/Cloud/%i --vfs-cache-mode full --dir-cache-time 24h --poll-interval 1m";
      ExecStop = "/run/wrappers/bin/fusermount3 -u %h/Cloud/%i";
      ExecStopPost = "-/run/wrappers/bin/fusermount3 -uzq %h/Cloud/%i";
      Restart = "on-failure";
      RestartSec = 15;
    };
    # No [Install] here: Home Manager would try to start the template itself.
    # Sona Manager starts each account at login with a link of its own in
    # default.target.wants (cloud_link in sona-tools/sona).
  };

  # ===== Scheduled cleaning of the trash and the cache =====

  # Once a day this runs "sona clean-home-scheduled", which does nothing
  # unless cleaning the trash or the cache was turned on in Sona Manager
  # (Disk Space, Scheduled cleaning) and it is due.
  systemd.user.services.sona-clean-home = {
    Unit.Description = "Sona's scheduled cleaning of the trash and the cache";
    Service = {
      Type = "oneshot";
      ExecStart = "/run/current-system/sw/bin/sona clean-home-scheduled";
    };
  };
  systemd.user.timers.sona-clean-home = {
    Unit.Description = "Sona's scheduled cleaning of the trash and the cache, checked once a day";
    Timer = {
      OnCalendar = "daily";
      Persistent = true;
      RandomizedDelaySec = "30m";
    };
    Install.WantedBy = [ "timers.target" ];
  };

  # ===== The menu =====

  # Sona Manager's tabs have their own menu entries (sona-tools.nix). These
  # entries do the same jobs, so they are hidden from the menu to avoid
  # two of each. They still work if started another way.
  xdg.dataFile = lib.genAttrs
    (map (id: "applications/${id}.desktop") (
      [
        "system-config-printer"     # Print Settings: Printers and Scanners
        "cups"                      # Manage Printing (a web page): the same
        "blueman-manager"           # Bluetooth Manager: Sona's Bluetooth tab
        "blueman-adapters"          # Bluetooth Adapters: the same tab
      ]
      ++ lib.optional (!(osConfig.sona.programs.claude-code.enable or true)) "sona-claude"
      ++ lib.optional (!(osConfig.sona.programs.codex.enable or true)) "sona-codex"
      ++ lib.optional (!(osConfig.sona.programs.antigravity.enable or true)) "sona-antigravity"
      ++ lib.optional (!(osConfig.sona.programs.gemini-cli.enable or false)) "sona-gemini"
      ++ lib.optional (!(osConfig.sona.programs.gpt-window.enable or false)) "sona-gpt"
      ++ lib.optional (!(osConfig.sona.programs.grok-window.enable or false)) "sona-grok"
      ++ lib.optional (!(osConfig.sona.programs.talking-clock.enable or true)) "sona-clock"
    ))
    (path: {
      text = ''
        [Desktop Entry]
        Type=Application
        Name=Hidden
        NoDisplay=true
      '';
    })
    // lib.optionalAttrs (osConfig.sona.programs.orca-bridge.enable or false) {
      # Orca discovers the extension here and asks the user to approve it.
      "orca/extensions/remote".source =
        let packages = import ./team-software/packages.nix { inherit pkgs; pins = osConfig.sona.appCatalogPins or { }; }; in
        "${packages.orca-bridge}/share/orca-bridge/remote";
    };

  # Older Sona Manager versions linked each cloud account straight to the
  # template's file in /nix/store. Once an update cleaned that file away,
  # the account never started again. Point those links at Home Manager's
  # copy of the template instead, which always follows the current one.
  home.activation.cloudLinks = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
    d="$HOME/.config/systemd/user"
    for f in "$d"/sona-cloud@?*.service "$d"/default.target.wants/sona-cloud@?*.service; do
      [ -L "$f" ] || continue
      case "$(readlink "$f")" in
        /nix/store/*-sona-cloud-.service/*) ;;
        *) continue ;;
      esac
      run rm -f "$f"
      case "$f" in
        */default.target.wants/*) run ln -s "$d/sona-cloud@.service" "$f" ;;
      esac
    done
    # Sona versions before December 2, 2026 ran "systemctl --user add-wants
    # default.target", which also left a link named default.target here,
    # pointing at the copy of systemd of that day. Once an update cleaned that
    # copy away, the link pointed nowhere and the person's whole session
    # manager failed at login: no sound, so no speech. The link only ever
    # repeated systemd's own default.target, so taking it away changes nothing
    # else. A default.target the person made themselves is left alone.
    f="$d/default.target"
    if [ -L "$f" ]; then
      case "$(readlink "$f")" in
        /nix/store/*-systemd-*/example/systemd/user/default.target) run rm -f "$f" ;;
      esac
    fi
  '';

  # Your speech-dispatcher choices from Sona Manager's Speech category sit
  # on top of the system's settings file, which says where this version's
  # speech engines are. After each update the personal file is rebuilt from
  # the new system file, so it never points at engines that were removed,
  # and a speech-dispatcher that is running reads its settings again when
  # its engines changed (speechd_reload_changed in sona-tools/sona), so a
  # voice added in Sona Manager is there at once, not at the next login.
  # The system settings' fingerprint is in this step so that it runs again
  # whenever they change: adding DECtalk or the Retro voices changes
  # nothing else here, and an unchanged step is not run on a switch.
  home.activation.speechdRefresh = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    # System speech-dispatcher settings: ${builtins.hashString "sha256" (osConfig.services.speechd.config or "")}
    if [ -x /run/current-system/sw/bin/sona ]; then
      /run/current-system/sw/bin/sona speech-refresh || true
    fi
  '';

  # DECtalk PC (dectalk-pc-module.nix) is a voice for Linda itself too:
  # its synthesizer add-on, dtpc1, starts speaking sooner than the same card
  # through Speech Dispatcher. It is put in Linda's add-ons while DECtalk PC
  # is installed, fresh each time so it follows Sona's updates, and taken
  # out again when DECtalk PC is removed. Sona's copy has a mark in it
  # (.sona-dectalk-pc): a dtpc1 the person installed themselves, which has
  # none, is never touched. Linda picks it up the next time it starts.
  home.activation.dectalkPcAddon = lib.hm.dag.entryAfter [ "writeBoundary" ] (
    let dest = "$HOME/.config/linda/addons/dtpc1"; in
    if osConfig.sona.programs.dectalk-pc.enable or false then ''
      if [ ! -e "${dest}" ] || [ -e "${dest}/.sona-dectalk-pc" ]; then
        mkdir -p "$HOME/.config/linda/addons"
        rm -rf "${dest}"
        cp -r --no-preserve=mode,ownership ${pkgs.callPackage ./dectalk-pc.nix { }}/share/linda/addons/dtpc1 "${dest}"
        touch "${dest}/.sona-dectalk-pc"
      fi
    '' else ''
      if [ -e "${dest}/.sona-dectalk-pc" ]; then
        rm -rf "${dest}"
      fi
    '');

  # Pocket TTS (pockettts-linda.nix) is a voice for Linda while the
  # pocket-tts program is installed (Sona Manager, Installed Programs). Its
  # add-on, pocketTTS, is put in Linda's add-ons, fresh each time so it
  # follows Sona's updates, and taken out again when pocket-tts is
  # removed. As with DECtalk PC above, Sona's copy has a mark in it
  # (.sona-pockettts), and a pocketTTS the person installed themselves is
  # never touched. The person's own voices are in
  # ~/.local/share/pocket-tts-voices, which this never touches either.
  # Linda picks it up the next time it starts.
  home.activation.pocketTtsAddon = lib.hm.dag.entryAfter [ "writeBoundary" ] (
    let dest = "$HOME/.config/linda/addons/pocketTTS"; in
    if lib.elem "pocket-tts" (osConfig.sona.apps or [ ]) then ''
      if [ ! -e "${dest}" ] || [ -e "${dest}/.sona-pockettts" ]; then
        mkdir -p "$HOME/.config/linda/addons"
        rm -rf "${dest}"
        cp -r --no-preserve=mode,ownership ${pkgs.callPackage ./pockettts-linda.nix { }}/share/linda/addons/pocketTTS "${dest}"
        touch "${dest}/.sona-pockettts"
      fi
    '' else ''
      if [ -e "${dest}/.sona-pockettts" ]; then
        rm -rf "${dest}"
      fi
    '');

  # Since December 19, 2026 the desktops start the screen reader from
  # ordinary startup entries (sona.nix, reader.nix). Someone who chose
  # Orca before then has no entries of their own yet, so they are written
  # once here, and Orca, not Linda, starts at their next login. Entries
  # Sona wrote are put right again too (taken away if Orca was removed).
  # Nothing is done for anyone who chose Linda, or nothing, and has no
  # such entries.
  home.activation.readerLoginEntries = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    reader=$(tr -d '[:space:]' < "$HOME/.config/sona/reader" 2>/dev/null || true)
    if [ -x /run/current-system/sw/bin/sona-reader ] && { [ "$reader" = orca ] \
        || grep -qsx 'X-Sona-Reader-Choice=true' "$HOME/.config/autostart/linda.desktop" \
             "$HOME/.config/autostart/sona-orca.desktop" \
             "$HOME/.config/autostart/sona-cthulhu.desktop"; }; then
      run env -u XDG_CONFIG_HOME timeout 20 /run/current-system/sw/bin/sona-reader login-entries || true
    fi
  '';

  # ===== Rules for AI helpers =====
  #
  # Codex reads ~/.codex/AGENTS.md, Gemini and Antigravity read
  # ~/.gemini/GEMINI.md. Sona keeps its rules for AI helpers
  # (/etc/sona/ai-rules.md: how not to break the screen reader) in those
  # files, between two marker lines, and brings that part up to date at each
  # update. Everything outside the markers is the person's own and is never
  # touched. A file that is a link somewhere else is left alone.
  home.activation.aiRules = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    rules=/etc/sona/ai-rules.md
    if [ -r "$rules" ]; then
      begin="<!-- Sona's rules for AI helpers: kept up to date by Sona, do not edit between these lines -->"
      end="<!-- End of Sona's rules for AI helpers -->"
      for f in "$HOME/.codex/AGENTS.md" "$HOME/.gemini/GEMINI.md"; do
        [ -L "$f" ] && continue
        mkdir -p "$(dirname "$f")"
        tmp=$(mktemp "$f.XXXXXX")
        if [ -f "$f" ]; then
          ${pkgs.gawk}/bin/awk -v b="$begin" -v e="$end" '
            $0 == b { skip = 1; next }
            $0 == e { skip = 0; next }
            !skip' "$f" > "$tmp"
        fi
        { printf '%s\n' "$begin"; cat "$rules"; printf '%s\n' "$end"; cat "$tmp"; } > "$tmp.new"
        rm -f "$tmp"
        if [ -f "$f" ] && cmp -s "$tmp.new" "$f"; then
          rm -f "$tmp.new"
        else
          mv "$tmp.new" "$f"
        fi
      done
    fi
  '';

  # Antigravity's terminal sandbox (agy --sandbox, and Sandbox in the
  # Antigravity Window) lets commands see only the usual places of a Linux
  # (/usr, /bin, /etc) and the work folder. Sona's programs, bash and ls
  # among them, are in /run/current-system and /etc/profiles, so in the
  # sandbox every command failed with "not found". Two read_file rules (the
  # way Antigravity's documentation gives for this) let it read, not
  # change, those two folders. They are added to the person's
  # ~/.gemini/antigravity-cli/settings.json once each, next to their own
  # rules; nothing else in the file changes. A file that is a link, or not
  # valid JSON, is left alone. Only once for an account: someone who takes
  # the lines out again keeps it that way.
  home.activation.antigravitySandbox = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    f="$HOME/.gemini/antigravity-cli/settings.json"
    marker="''${XDG_STATE_HOME:-$HOME/.local/state}/sona/antigravity-sandbox-rules"
    if [ ! -e "$marker" ] && [ ! -L "$f" ]; then
      ${pkgs.coreutils}/bin/mkdir -p "''${f%/*}"
      [ -e "$f" ] || printf '{}\n' > "$f"
      tmp=$(${pkgs.coreutils}/bin/mktemp "$f.XXXXXX")
      if ${pkgs.jq}/bin/jq '
          if type != "object" then error("not an object") else . end
          | .permissions = (.permissions // {})
          | .permissions.allow = ((.permissions.allow // [])
              + (["read_file(/run/current-system)", "read_file(/etc/profiles)"]
                 - (.permissions.allow // [])))' "$f" > "$tmp" 2>/dev/null \
          && ! ${pkgs.diffutils}/bin/cmp -s "$tmp" "$f"; then
        ${pkgs.coreutils}/bin/mv "$tmp" "$f"
      else
        ${pkgs.coreutils}/bin/rm -f "$tmp"
      fi
      if ${pkgs.jq}/bin/jq -e '.permissions.allow | index("read_file(/run/current-system)")' \
          "$f" > /dev/null 2>&1; then
        ${pkgs.coreutils}/bin/mkdir -p "''${marker%/*}"
        : > "$marker"
      fi
    fi
  '';

  # ===== The sound pack, log in and log out sounds, USB sounds =====

  # Home Manager's own settings step (dconfSettings) starts the settings
  # tool with a message bus of its own, too. This runs before it and
  # switches the desktop's file helpers off for the rest of the run, so
  # that step no longer starts them either, only for them to crash when
  # the bus goes away (see sona-dconf at the top of this file).
  home.activation.noFileHelpers = lib.hm.dag.entryBefore [ "dconfSettings" ] ''
    export GIO_USE_VFS=local
  '';

  # ===== Settings carried over from MATE =====

  # Sona used to run inside MATE and kept people's choices in MATE's
  # settings: the look, the sound pack and Event sounds, the keyboard,
  # mouse and touchpad, the power settings, the screen lock, Num Lock, and
  # keys they made themselves. The first time this runs for an account,
  # each of those is copied to Sona's own setting of the same meaning
  # (sona-settings carry-over), so nobody's desktop changes by the change
  # of desktop. Only once: after that, Sona's settings are the person's.
  #
  # Like sona-dconf above: the file helpers are off, there is a time
  # limit, and what it prints is not waited for.
  home.activation.carryOverFromMate = lib.hm.dag.entryAfter [ "dconfSettings" ] ''
    marker="''${XDG_STATE_HOME:-$HOME/.local/state}/sona/carried-over-from-mate"
    if [ ! -e "$marker" ] && [ -x /run/current-system/sw/bin/sona-settings ]; then
      if GIO_USE_VFS=local ${pkgs.coreutils}/bin/timeout 120 \
          /run/current-system/sw/bin/sona-settings carry-over > /dev/null 2>&1 < /dev/null; then
        ${pkgs.coreutils}/bin/mkdir -p "''${marker%/*}"
        : > "$marker"
      fi
    fi
  '';

  # Sona Manager on the desktop, for every account. Given once: a marker
  # says it was, so someone who deletes it never gets it back. An account
  # that already has one, under either name, is left as it is.
  home.activation.sonaManagerOnDesktop = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    marker="''${XDG_STATE_HOME:-$HOME/.local/state}/sona/desktop-sona-manager-given"
    if [ ! -e "$marker" ]; then
      desk="$HOME/Desktop"
      if [ ! -e "$desk/Sona Manager.desktop" ] && [ ! -e "$desk/sona-manager.desktop" ]; then
        ${pkgs.coreutils}/bin/mkdir -p "$desk"
        ${pkgs.coreutils}/bin/cat > "$desk/Sona Manager.desktop" <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=Sona Manager
    Comment=Find, install, try and remove programs, update Sona, and undo changes
    Exec=sona gui
    Icon=system-software-install
    Terminal=false
    Categories=Settings;System;PackageManager;
    EOF
        ${pkgs.coreutils}/bin/chmod 755 "$desk/Sona Manager.desktop"
      fi
      ${pkgs.coreutils}/bin/mkdir -p "''${marker%/*}"
      : > "$marker"
    fi
  '';

  # Where a new account's windows start: the title bar's buttons where
  # MATE had them (menu on the left; minimize, maximize and close on the
  # right) and its font. Set once, then left alone.
  home.activation.windowDefaults = lib.hm.dag.entryAfter [ "carryOverFromMate" ] ''
    ${sona-dconf} default /org/gnome/desktop/wm/preferences/button-layout "'menu:minimize,maximize,close'"
    ${sona-dconf} default /org/gnome/desktop/wm/preferences/titlebar-font "'Sans Bold 10'"
  '';

  # Bluetooth pairing questions are asked by Sona Bluetooth Pairing
  # (sona-bt-pair, see sona.nix), which says the code aloud and asks in an
  # ordinary window. Blueman's own pairing questions (its AuthAgent part)
  # come as pop-ups a screen reader often can't reach, and the two would
  # take the questions from each other. So Blueman's is off where nobody
  # has chosen Blueman's parts themselves; someone who has keeps their
  # choice.
  #
  # Sona Bluetooth Pairing can be removed (sona-programs.nix). Then
  # Blueman's own pairing questions are switched back on, or nothing at all
  # would answer a device that asks to pair: Sona's own setting is taken
  # away again, and a list someone made themselves is left as it is.
  home.activation.bluetoothPairingDefaults = lib.hm.dag.entryAfter [ "dconfSettings" ]
    (if osConfig.sona.programs.bluetooth-pairing.enable or true then ''
      ${sona-dconf} default /org/blueman/general/plugin-list "['!AuthAgent']"
    '' else ''
      ${sona-dconf} undo /org/blueman/general/plugin-list "['!AuthAgent']"
    '');

  # The log in sound. This makes a startup entry.
  xdg.configFile."autostart/sona-login-sound.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Log in sound
    Exec=${sona-sounds}/bin/sona-sounds login
    NoDisplay=true
  '';

  # USB device sounds, and the log out sound when you log out, restart or
  # shut down. sona-sounds asks the session to tell it when the session is
  # about to end and plays the sound then, before the sound system stops.
  # (A service that played it as it was stopped came too late: by then the
  # sound system was already gone.)
  xdg.configFile."autostart/sona-sounds.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Desktop sounds
    Exec=${sona-sounds}/bin/sona-sounds session
    NoDisplay=true
    X-Sona-AutoRestart=true
    X-MATE-AutoRestart=true
  '';

  # The Home Manager release this file was first written for. Like
  # system.stateVersion, leave it alone.
  home.stateVersion = "26.11";
  };
}

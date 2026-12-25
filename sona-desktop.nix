# sona-desktop.nix: the Sona desktop. What you are logged in to.
#
# Sona's own desktop, made of small parts that each do one job:
#
#   sona-session    starts everything at log in, and asks about shutting
#                   down, restarting and logging out   (sona-tools/sona-session)
#   Marco           the window manager: windows, Alt+F4 (MATE's; Metacity
#                   until December 20, 2026)
#   sxhkd           the keys: Control+Alt+N and the rest (the list is below)
#   sona-settings   makes the settings take effect: the look, keyboard,
#                   mouse, touchpad, power, the lock   (sona-tools/sona-settings)
#   sona-notify     says notifications aloud and keeps a list of them
#   sona-desktop    the Desktop: your Desktop folder as one plain list. It
#                   also makes USB sticks and drives ready when plugged in
#   sona-switch     Alt+Tab: the list of open windows, read by the screen
#                   reader as you go   (sona-tools/sona-switch)
#   sona-tray       the system tray, with no panel: Super+B lists the
#                   programs running in the background, then Wi-Fi, the
#                   volume, the battery and the time    (sona-tools/sona-tray)
#   sona-task-manager  Control+Shift+Escape: the open programs, and
#                   ending one that is stuck   (sona-tools/sona-task-manager)
#   sona-password   the password window for administrator tasks (polkit's
#                   agent)   (sona-tools/sona-password)
#   sona-menu       the Sona Main Menu, on a tap of the Super key, with
#                   Programs, Settings and Places
#   Caja            the file manager (MATE's; File, Connect to Server)
#
# There is no panel. What the panel showed is said by keys instead: the
# time (Control+Alt+K), notifications (Super+N), the menu (the Super key),
# the system tray (Super+B).
#
# History: Sona ran inside MATE until December 5, 2026, then on this
# desktop (with Thunar and Xed), and on MATE again from December 18. On
# December 19 Chase brought this desktop back ("just felt like a better
# project"), with Caja as its file manager instead of Thunar, and MATE's
# programs, which MATE brings anyway: Pluma for text, Atril for PDFs, Eye
# of MATE for pictures, Engrampa for archives, MATE Terminal, and GNOME's
# calculator.
#
# MATE stays installed, as a second choice: Sona Manager's Desktops page
# (or ~/.config/sona/desktop saying "mate") starts MATE instead, from the
# next log in, with Sona's keys as MATE keyboard shortcuts, the Super key
# opening MATE's menu, USB drives said aloud and the accessibility guard
# (the MATE part of this file, below). The login screen's list of sessions
# has "Sona desktop" and "MATE".
#
# Caja draws a Desktop of its own (a field of icons) only in MATE: it does
# that only when the desktop is MATE, and on the Sona desktop the Desktop
# is sona-desktop's plain list. Every folder opened from Sona says
# "--no-desktop" as well.
#
# Sona Kids accounts (kids.nix) get Sona's own locked session (sona-session)
# with MATE's window manager, Marco, and a locked settings profile.

{ config, lib, pkgs, ... }:

let
  # What the login screen (or start-sona) runs to start the desktop: the
  # Sona desktop; MATE for a person who chose it (Sona Manager, Desktops);
  # for a Sona Kids account, Sona's own locked session.
  sessionStart = pkgs.writeShellScript "sona-session-start" ''
    export XDG_SESSION_TYPE=x11
    # Lets older (GTK 2) programs be read by a screen reader.
    export GTK_MODULES=gail:atk-bridge
    # The environment every program in the session is started with is
    # written down here, before sona-session's own start-up adds the
    # folders of its helpers to it (see clean_environment there).
    write_env() {
      if [ -n "''${XDG_RUNTIME_DIR:-}" ] && [ -d "$XDG_RUNTIME_DIR" ]; then
        env -0 > "$XDG_RUNTIME_DIR/sona-session-env" 2>/dev/null \
          && export SONA_SESSION_ENV="$XDG_RUNTIME_DIR/sona-session-env"
      fi
    }
    me=$(${pkgs.coreutils}/bin/id -un)
    if [ -r /etc/sona/kids-users ] && \
        ${pkgs.coreutils}/bin/tr -s ' \t' '\n\n' < /etc/sona/kids-users | ${pkgs.gnugrep}/bin/grep -qxF "$me"; then
      export XDG_CURRENT_DESKTOP=Sona
      export XDG_SESSION_DESKTOP=sona
      export DESKTOP_SESSION=sona
      # The kids' own locked settings (kids.nix), and MATE's settings
      # daemon, which sona-session starts for them.
      export DCONF_PROFILE=sona-kids
      export SONA_MATE_SETTINGS_DAEMON=${pkgs.mate-settings-daemon-wrapped}/libexec/mate-settings-daemon
      ${pkgs.dbus}/bin/dbus-update-activation-environment --systemd \
        XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP DESKTOP_SESSION XDG_SESSION_TYPE GTK_MODULES DCONF_PROFILE || true
      write_env
      exec /run/current-system/sw/bin/sona-session
    fi

    # The desktop the person chose (Sona Manager, Desktops): "mate", or
    # anything else (or no file) for the Sona desktop.
    choice=$(${pkgs.coreutils}/bin/head -n 1 "''${XDG_CONFIG_HOME:-$HOME/.config}/sona/desktop" 2>/dev/null \
      | ${pkgs.coreutils}/bin/tr -d ' \t\r')
    ${lib.optionalString (!config.sona.desktops.sona) ''
      # The Sona desktop was removed (Sona Manager, Desktops): MATE, i3 or
      # LinDeck Classic.
      case "$choice" in
        mate|i3|lindeck) ;;
        *) choice=${if config.sona.desktops.mate then "mate" else if config.sona.desktops.i3 then "i3" else "lindeck"} ;;
      esac
    ''}
    other=""
    if [ "$choice" = mate ] && [ -x /run/current-system/sw/bin/mate-session ]; then
      other=mate-session
      export XDG_CURRENT_DESKTOP=MATE
      export XDG_SESSION_DESKTOP=mate
      export DESKTOP_SESSION=mate
    elif [ "$choice" = i3 ] && [ -x /run/current-system/sw/bin/sona-i3-session ]; then
      # i3 with I38 (i38.nix).
      other=sona-i3-session
      export XDG_CURRENT_DESKTOP=i3
      export XDG_SESSION_DESKTOP=i3
      export DESKTOP_SESSION=i3
    elif [ "$choice" = lindeck ] && [ -x /run/current-system/sw/bin/lindeck-session ]; then
      # LinDeck Classic (lindeck-classic.nix). Its session starts no screen
      # reader itself: Sona's linda.desktop does, as in the other desktops.
      other=lindeck-session
      export XDG_CURRENT_DESKTOP=LinDeck
      export XDG_SESSION_DESKTOP=lindeck-classic
      export DESKTOP_SESSION=lindeck-classic
    fi
    if [ -n "$other" ]; then
      ${pkgs.dbus}/bin/dbus-update-activation-environment --systemd \
        XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP DESKTOP_SESSION XDG_SESSION_TYPE GTK_MODULES || true
      mark="''${XDG_RUNTIME_DIR:-/tmp}/sona-relogin"
      ${pkgs.coreutils}/bin/rm -f "$mark"
      began=$(${pkgs.coreutils}/bin/date +%s)
      "/run/current-system/sw/bin/$other"
      # "Log out" in Sona's leave window (Control+Alt+Delete) and in Sona
      # Manager after an update logs straight back in when this computer
      # logs in automatically (sona-session relogin leaves the mark). A
      # session that ended within seconds is not started again, so a
      # desktop that can't start doesn't start over and over.
      if [ -e "$mark" ]; then
        ${pkgs.coreutils}/bin/rm -f "$mark"
        if [ $(( $(${pkgs.coreutils}/bin/date +%s) - began )) -ge 15 ]; then
          if [ -n "''${SONA_STARTX:-}" ]; then
            state="''${XDG_STATE_HOME:-$HOME/.local/state}/sona"
            ${pkgs.coreutils}/bin/mkdir -p "$state" && : > "$state/relogin"
          elif [ "$(${pkgs.coreutils}/bin/cat /etc/sona/login 2>/dev/null || echo automatic)" = automatic ]; then
            ${pkgs.systemd}/bin/systemctl --no-block --no-ask-password restart display-manager.service || true
          fi
        fi
      fi
      exit 0
    fi

    export XDG_CURRENT_DESKTOP=Sona
    export XDG_SESSION_DESKTOP=sona
    export DESKTOP_SESSION=sona
    # Tell the services that start by themselves (the message bus's and
    # systemd's) which desktop this is.
    ${pkgs.dbus}/bin/dbus-update-activation-environment --systemd \
      XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP DESKTOP_SESSION XDG_SESSION_TYPE GTK_MODULES || true
    write_env
    # The password window for administrator tasks: Sona's own
    # (sona-tools/sona-password).
    export SONA_POLKIT_AGENT=sona-password
    exec /run/current-system/sw/bin/sona-session
  '';

  # The entry the login screen lists, next to MATE's own ("MATE").
  xsession = (pkgs.writeTextFile {
    name = "sona-xsession";
    destination = "/share/xsessions/sona.desktop";
    text = ''
      [Desktop Entry]
      Type=Application
      Name=Sona desktop
      Comment=The Sona desktop
      Exec=${sessionStart}
      DesktopNames=Sona
    '';
  }).overrideAttrs (_: { passthru.providedSessions = [ "sona" ]; });

  on = id: config.sona.programs.${id}.enable;

  # The desktops chosen in Sona Manager (desktops.nix).
  desks = config.sona.desktops;
  # The Sona desktop or MATE: what the "sona" login session starts, and
  # what needs MATE's programs (Caja, Pluma, Marco and the rest).
  xDesktop = desks.sona || desks.mate || desks.i3 || desks.lindeck;

  # MATE's programs the Sona desktop uses when MATE itself was not chosen:
  # the list NixOS's MATE module installs, without MATE's session, panel,
  # applets, menu editor, screen saver, notices and password window
  # (the Sona desktop has its own of each).
  mateParts = with pkgs; [
    marco                       # the window manager (marco-sona.patch)
    mate-desktop                # MATE's settings, which Sona's look uses
    mate-settings-daemon
    mate-settings-daemon-wrapped
    mate-power-manager          # the lid, power button and battery
    mate-control-center         # windows Sona Manager opens
    mate-themes
    mate-icon-theme
    mate-system-monitor
    mate-utils
    mate-media
    atril
    caja-extensions
    (caja-with-extensions.override { extensions = [ ]; })
    engrampa
    eom
    mate-terminal
    pluma
    desktop-file-utils
    glib
    gtk3.out
    shared-mime-info
    xdg-user-dirs
    yelp
  ];

  # The window manager is Marco, MATE's (Metacity until December 20,
  # 2026: Marco is MATE's copy of it, looked after more, and Sona Kids and
  # MATE use it anyway). It has two small changes (marco-sona.patch, in
  # the overlay below, so MATE and Sona Kids get the same Marco): Alt+F4
  # on Sona's Desktop asks whether to shut down, as on Windows (it did
  # nothing there, and said nothing), and the window menu (Alt+Space)
  # opens with its first line chosen, so the screen reader reads it.
  #
  # Marco reads the same settings in the Sona desktop as in MATE, where
  # Sona's keys are Marco's own (keyDefaults below). In the Sona desktop
  # sxhkd has those keys, and two programs can't take the same key; so
  # Marco alone (sona-session starts it so) reads a profile of its own,
  # sona-desktop-wm: the person's settings, with Marco's copies of Sona's
  # keys switched off and locked. MATE's own Marco is not touched by it.
  wmOff = "disabled";
  wmSettings = {
    "org/mate/marco/global-keybindings" = {
      # Sona's window switcher (sona-switch), the Main Menu, the Run
      # window and the Desktop (Super+D, Control+Alt+D) are Sona's keys.
      switch-windows = wmOff;
      switch-windows-backward = wmOff;
      panel-main-menu = wmOff;
      panel-run-dialog = wmOff;
      show-desktop = wmOff;
      run-command-terminal = wmOff;
      # Print Screen is Sona's (sona-settings screenshot).
      run-command-screenshot = wmOff;
      run-command-window-screenshot = wmOff;
      # Control+Alt with the arrows belongs to the screen reader (tables).
      switch-to-workspace-left = "<Mod4>Page_Up";
      switch-to-workspace-right = "<Mod4>Page_Down";
      switch-to-workspace-up = wmOff;
      switch-to-workspace-down = wmOff;
    } // lib.genAttrs (map (n: "run-command-${toString n}") (lib.range 1 12)) (_: wmOff);
    "org/mate/marco/window-keybindings" = {
      move-to-workspace-left = "<Mod4><Shift>Page_Up";
      move-to-workspace-right = "<Mod4><Shift>Page_Down";
      move-to-workspace-up = wmOff;
      move-to-workspace-down = wmOff;
      # Super with the arrow keys are Sona's (sona-switch, which says where
      # the window went), not Marco's MATE copies of them.
      tile-to-side-w = wmOff;
      tile-to-side-e = wmOff;
      maximize = wmOff;
    };
  };

  # ===== The keys of the Sona desktop =====
  #
  # One key on a line, and under it, moved in, what it runs. A person's own
  # keys go in ~/.config/sona/keys, written the same way; that file is
  # read too.
  keys = ''
    # Control+Alt+T: a terminal (MATE Terminal; Terminator stays
    # installed).
    ctrl + alt + t
        mate-terminal

    # Control+Alt+N starts Linda, as it starts NVDA on Windows: if it was
    # closed it comes back, and if it is running it restarts. Orca, if it
    # or Cthulhu runs, it quits first, so only one talks (sona-reader
    # linda, reader.nix).
    ctrl + alt + n
        sona-reader linda

    # Control+Alt+O starts Orca the same way, and Linda quits first. If
    # Orca doesn't come up, Linda is started and says so (sona-reader
    # orca). What starts at login is chosen in Sona Manager, Speech.
    ctrl + alt + o
        sona-reader orca

    # Control+Alt+C starts Cthulhu the same way, when it is installed.
    ctrl + alt + c
        sona-reader cthulhu

    # Alt+Shift+D: dictation. Press it, talk, and press it again; what you
    # said is typed into the window you are in.
    alt + shift + d
        sona-dictate

    # Control+Alt+K: the Talking Clock says the time and date.
    ctrl + alt + k
        sona-clock now

    # Super+Space: the Sona Main Menu. A tap of the Super (Windows) key
    # alone does the same (sona-super-tap, sona-tools.nix). Alt+F1 too, as in MATE.
    super + space
        sona-menu
    alt + F1
        sona-menu

    # Alt+Tab: Sona's window switcher. Hold Alt: each Tab goes to the next
    # window in the list (the one used last first), Shift+Tab back, and the
    # screen reader reads each one. Letting go of Alt goes there; Escape
    # stays where you were. Super+Tab does the same. Marco's own switcher
    # is switched off in the Sona desktop (wmSettings above).
    alt + Tab
        sona-switch next
    alt + shift + Tab
        sona-switch previous
    super + Tab
        sona-switch next
    super + shift + Tab
        sona-switch previous

    # Super+D (Windows+D) and Control+Alt+D: the Desktop, as on Windows;
    # pressed again, the windows come back.
    super + d
        sona-switch desktop
    ctrl + alt + d
        sona-switch desktop

    # Super+H: hide (minimize) the window you are in, as on Windows.
    # Alt+F9 does the same (the window manager's own key).
    super + h
        sona-switch minimize

    # Super with the arrow keys, as on Windows: the window you are in goes
    # to the left or right half of its screen, fills it (Up), or goes back
    # to the size it had (Down). Each is said aloud (sona-switch).
    super + Left
        sona-switch left
    super + Right
        sona-switch right
    super + Up
        sona-switch maximize
    super + Down
        sona-switch restore

    # Super+F: find the mouse pointer. A bright square closes in on it
    # (sona-switch pointer).
    super + f
        sona-switch pointer

    # Alt+F2: run a command.
    alt + F2
        sona-desktop run

    # Control+Alt+S: the next sound output, said through it. For when
    # speech went to a sound card you can't hear.
    ctrl + alt + s
        sona-sound next

    # Control+Alt+H: Get Support. Sona Manager opens on that category, with
    # every way of getting help from a person. Without a screen reader
    # running, or pressed twice, Sona Assist opens instead, speaking by
    # itself, so it works when the screen reader doesn't.
    ctrl + alt + h
        sona support-key

    # Super+N: the list of notifications. Super+Shift+N says the newest
    # one again. Super+Control+N switches "do not disturb" on and off:
    # while it is on, notifications are kept but not said.
    super + n
        sona-notify show
    super + shift + n
        sona-notify last
    super + ctrl + n
        sona-notify quiet toggle

    # Super+V: Clipboard History, as on Windows: the last things you
    # copied, to paste again (Storm Dragon's, from I38,
    # i38-background.nix). Linda, Orca and Marco use no Super+V.
    super + v
        i38-clipboard-history

    # Super+O: Read Screen Text (OCR) of the window you are in, said
    # aloud and put on the clipboard; Super+Shift+O the whole screen
    # (Storm Dragon's, from I38, i38-ocr.nix). Linda, Orca and Marco use
    # no Super+O.
    super + o
        i38-ocr
    super + shift + o
        i38-ocr --screen

    # Super+B: the System Tray window, as on Windows (when the System Tray
    # is installed: Sona Manager, Made by the Sona team). The programs that
    # keep running in the background after their window is closed (Zoom
    # Workplace, Discord...), each with its own menu, where Quit is, and
    # "Quit completely" for one that won't; then the network, the volume,
    # the microphone, the battery, Bluetooth and the time (sona-tray).
    super + b
        sona-tray

    # Control+Shift+Escape: the Task Manager, as on Windows: the open
    # programs, "not responding" for one that is stuck, and End task and
    # Force close for it (sona-task-manager). Pressed while it is open, it
    # comes forward. Linda, Orca and Marco use no Control+Shift+Escape.
    ctrl + shift + Escape
        sona-task-manager

    # Super+Alt: Sona Magnifier, the screen magnifier (when it is
    # installed: Sona Manager, Installed Programs). The first press starts
    # it; until then nothing runs. M turns magnification on and off, Equals
    # and Minus zoom, V switches full screen and lens, I inverts colors, C
    # is the next color scheme, S reads the highlighted text aloud (again:
    # stop), the brackets make the lens bigger and smaller, P is the next
    # pointer style (outlined, one color, opposite of the background,
    # inverting; it works with magnification off too), Period and Comma
    # make the pointer bigger and smaller, O opens its settings. Plus
    # (Shift+Equals) and the keypad's Plus and Minus zoom too. Linda, Orca
    # and Marco use no Super+Alt keys.
    super + alt + m
        sona-magnifier --toggle
    super + alt + equal
        sona-magnifier --zoom-in
    super + alt + shift + equal
        sona-magnifier --zoom-in
    super + alt + KP_Add
        sona-magnifier --zoom-in
    super + alt + minus
        sona-magnifier --zoom-out
    super + alt + KP_Subtract
        sona-magnifier --zoom-out
    super + alt + v
        sona-magnifier --view
    super + alt + i
        sona-magnifier --invert
    super + alt + c
        sona-magnifier --next-colors
    super + alt + s
        sona-magnifier --speak
    super + alt + bracketright
        sona-magnifier --lens-bigger
    super + alt + bracketleft
        sona-magnifier --lens-smaller
    super + alt + p
        sona-magnifier --next-pointer
    super + alt + period
        sona-magnifier --pointer-bigger
    super + alt + comma
        sona-magnifier --pointer-smaller
    super + alt + o
        sona-magnifier --settings

    # Control+Alt+E opens email, Control+Alt+W the web browser (the ones
    # chosen in Sona Manager's Default Programs) and Control+Shift+Alt+H
    # your home folder.
    ctrl + alt + e
        sona-desktop open email
    ctrl + alt + w
        sona-desktop open web
    ctrl + shift + alt + h
        sona-desktop open home

    # Control+Alt+Delete: shut down, restart, log out or sleep?
    ctrl + alt + Delete
        sona-session quit shutdown

    # Control+Alt+L: lock the screen.
    ctrl + alt + l
        sona-settings lock

    # The Print Screen key: a picture of the screen, saved in Pictures.
    Print
        sona-settings screenshot

    # The keys some keyboards have for volume, music, brightness and
    # programs.
    XF86AudioRaiseVolume
        sona-settings volume up
    XF86AudioLowerVolume
        sona-settings volume down
    XF86AudioMute
        sona-settings volume mute
    XF86AudioPlay
        sona-settings media play-pause
    XF86AudioPause
        sona-settings media pause
    XF86AudioStop
        sona-settings media stop
    XF86AudioNext
        sona-settings media next
    XF86AudioPrev
        sona-settings media previous
    XF86MonBrightnessUp
        sona-settings brightness up
    XF86MonBrightnessDown
        sona-settings brightness down
    XF86PowerOff
        sona-settings button power
    XF86Calculator
        gnome-calculator
    XF86Mail
        sona-desktop open email
    XF86HomePage
        sona-desktop open web
    XF86WWW
        sona-desktop open web
    XF86Explorer
        sona-desktop open home
  '';

  # ===== MATE, the second choice: its keys =====
  #
  # In MATE (when it is chosen instead of the Sona desktop):
  # Sona's keys, as MATE's window manager's commands: each "run-command-N"
  # is the key, and "command-N" what it runs. They are defaults: a person
  # can change any of them in MATE's Keyboard Shortcuts, and their choice
  # stays. A program that is removed takes its key with it.
  commands = lib.filter (c: c.when) [
    # Control+Alt+N starts Linda, as it starts NVDA on Windows: if it was
    # closed it comes back, and if it is running it restarts. Orca quits
    # first (sona-reader, reader.nix).
    { key = "<Primary><Alt>n"; run = "sona-reader linda"; when = true; }
    # Control+Alt+O starts Orca the same way, and Linda quits first.
    { key = "<Primary><Alt>o"; run = "sona-reader orca"; when = on "orca"; }
    # Alt+Shift+D: dictation. Press it, talk, and press it again.
    { key = "<Alt><Shift>d"; run = "sona-dictate"; when = on "dictation"; }
    # Control+Alt+K: the Talking Clock says the time and date.
    { key = "<Primary><Alt>k"; run = "sona-clock now"; when = on "talking-clock"; }
    # Control+Alt+S: the next sound output, said through it.
    { key = "<Primary><Alt>s"; run = "sona-sound next"; when = true; }
    # Control+Alt+H: Get Support (Sona Manager, or Sona Assist if no
    # screen reader is running or it is pressed twice).
    { key = "<Primary><Alt>h"; run = "sona support-key"; when = true; }
    # Control+Alt+Delete: shut down, restart, log out or sleep? Sona's
    # window, which also offers restarting into Windows next to Windows.
    { key = "<Primary><Alt>Delete"; run = "sona-session quit shutdown"; when = true; }
    # Super+Alt+M: Sona Magnifier, on or off. Once it runs, it takes its
    # other Super+Alt keys itself (on Sona's desktop sxhkd has them all).
    { key = "<Mod4><Alt>m"; run = "sona-magnifier --toggle"; when = on "magnifier"; }
    # Control+Shift+Escape: the Task Manager, as on Windows.
    { key = "<Primary><Shift>Escape"; run = "sona-task-manager"; when = true; }
    # Super+V: Clipboard History, as on Windows.
    { key = "<Mod4>v"; run = "i38-clipboard-history"; when = true; }
    # Super+O: Read Screen Text (OCR) of the window; Super+Shift+O the
    # whole screen.
    { key = "<Mod4>o"; run = "i38-ocr"; when = true; }
    { key = "<Mod4><Shift>o"; run = "i38-ocr --screen"; when = true; }
  ];
  numbered = lib.imap1 (n: c: c // { inherit n; }) commands;

  none = "disabled";
  keyDefaults = {
    "org/mate/marco/global-keybindings" = {
      # Control+Alt+T: MATE Terminal.
      run-command-terminal = "<Primary><Alt>t";
      # Super+D (Windows+D): show the desktop, as on Windows.
      show-desktop = "<Mod4>d";
      # Control+Alt with the arrow keys belongs to the screen reader: it
      # moves through the rows and columns of a table. MATE took those
      # keys for moving to another workspace. Workspaces move to
      # Super+Page Up and Super+Page Down instead.
      switch-to-workspace-left = "<Mod4>Page_Up";
      switch-to-workspace-right = "<Mod4>Page_Down";
      switch-to-workspace-up = none;
      switch-to-workspace-down = none;
    } // lib.listToAttrs (map (c: lib.nameValuePair "run-command-${toString c.n}" c.key) numbered);
    # (Moving a window to another workspace is a window key in Marco: until
    # December 20, 2026 these were written with the others above, where
    # Marco never read them.)
    "org/mate/marco/window-keybindings" = {
      move-to-workspace-left = "<Mod4><Shift>Page_Up";
      move-to-workspace-right = "<Mod4><Shift>Page_Down";
      move-to-workspace-up = none;
      move-to-workspace-down = none;
      # Super with the arrow keys, as on Windows: Marco's own tiling in
      # MATE (the Sona desktop uses sona-switch, which also says it).
      # (Super+Down is not here: Marco has one key for "unmaximize", and it
      # is Alt+F5, which stays.)
      tile-to-side-w = "<Mod4>Left";
      tile-to-side-e = "<Mod4>Right";
      maximize = "<Mod4>Up";
    };
    "org/mate/marco/keybinding-commands" =
      lib.listToAttrs (map (c: lib.nameValuePair "command-${toString c.n}" c.run) numbered);
    "org/mate/settings-daemon/plugins/media-keys" = {
      # Control+Alt+E opens email, Control+Alt+W the web browser (the ones
      # chosen in Sona Manager's Default Programs) and Control+Shift+Alt+H
      # your home folder.
      email = "<Primary><Alt>e";
      www = "<Primary><Alt>w";
      home = "<Primary><Shift><Alt>h";
      # Control+Alt+Delete is Sona's leave window (above), not MATE's shut
      # down question, which shuts down by itself after 60 seconds when
      # nobody answers.
      power = "";
    };
  };

  # ===== The rest of Sona's defaults in MATE =====
  otherDefaults = {
    # Programs tell the screen reader what is on the screen.
    "org/mate/desktop/interface" = {
      accessibility = true;
      # Sona's look (xp-theme.nix).
      gtk-theme = "Windows XP Luna";
      icon-theme = "Windows XP";
    };
    "org/mate/marco/general" = {
      theme = "Windows XP Luna";
    };
    # Sona's sound pack, with event sounds (log in, log out, USB...).
    "org/mate/desktop/sound" = {
      theme-name = "oxygen";
      event-sounds = true;
    };
    # The screen lock is off unless a person turns it on: a lock screen
    # that comes on by itself, after a few minutes of listening to
    # something, would leave a blind person at a password question they
    # didn't expect.
    "org/mate/screensaver" = {
      idle-activation-enabled = false;
      lock-enabled = false;
    };
    "org/mate/desktop/peripherals/keyboard" = {
      numlock-state = "off";
    };
    # The file manager shows a folder as a list, one file on a line, which
    # a screen reader reads best.
    "org/mate/caja/preferences" = {
      default-folder-viewer = "list-view";
    };
  };

  settingsMenu = ''
    <!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN"
     "http://www.freedesktop.org/standards/menu-spec/1.0/menu.dtd">
    <Menu>
      <Name>Desktop</Name>
      <Directory>mate-menu-system.directory</Directory>
      <DefaultAppDirs/>
      <DefaultDirectoryDirs/>
      <DefaultMergeDirs/>
      <MergeDir>preferences-merged</MergeDir>
      <Menu>
        <Name>Preferences</Name>
        <Directory>mate-settings.directory</Directory>
        <Include>
          <And>
            <Category>Settings</Category>
            <Not>
              <Or>
                <Category>System</Category>
                <Filename>matecc.desktop</Filename>
                <Filename>sona-manager.desktop</Filename>
                <Filename>mate-volume-control.desktop</Filename>
                <Filename>org.pulseaudio.pavucontrol.desktop</Filename>
                <Filename>mate-display-properties.desktop</Filename>
                <Filename>mate-appearance-properties.desktop</Filename>
                <Filename>mate-keyboard.desktop</Filename>
                <Filename>mate-settings-mouse.desktop</Filename>
                <Filename>mate-power-preferences.desktop</Filename>
                <Filename>mate-screensaver-preferences.desktop</Filename>
                <Filename>mate-session-properties.desktop</Filename>
                <Filename>mate-time-admin.desktop</Filename>
                <Filename>mate-default-applications-properties.desktop</Filename>
                <Filename>mozo.desktop</Filename>
                <Filename>blueman-manager.desktop</Filename>
                <Filename>blueman-adapters.desktop</Filename>
                <Filename>mate-at-properties.desktop</Filename>
              </Or>
            </Not>
          </And>
        </Include>
        <MergeFile>mate-preferences-categories.menu</MergeFile>
      </Menu>
      <Menu>
        <Name>Administration</Name>
        <Directory>mate-settings-system.directory</Directory>
        <Include>
          <Filename>sona-manager.desktop</Filename>
        </Include>
      </Menu>
      <Layout>
        <Menuname>Preferences</Menuname>
        <Menuname>Administration</Menuname>
        <Merge type="menus"/>
        <Merge type="files"/>
      </Layout>
    </Menu>
  '';

  # The main menu (Applications on the panel, and the Super key): every
  # program from A to Z in one list, with no groups. Settings stay where
  # MATE puts them, under System. Sona Manager is in both. A person's own
  # menu (~/.config/menus, from MATE's Main Menu editor) comes first.
  applicationsMenu = ''
    <!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN"
     "http://www.freedesktop.org/standards/menu-spec/1.0/menu.dtd">
    <Menu>
      <Name>Applications</Name>
      <Directory>mate-menu-applications.directory</Directory>
      <KDELegacyDirs/>
      <LegacyDir>/etc/X11/applnk</LegacyDir>
      <LegacyDir>/usr/share/mate/apps</LegacyDir>
      <DefaultAppDirs/>
      <DefaultDirectoryDirs/>
      <DefaultMergeDirs/>
      <MergeDir>applications-merged</MergeDir>
      <Include>
        <And>
          <All/>
          <Not><Category>Settings</Category></Not>
          <Not><Category>Screensaver</Category></Not>
        </And>
        <Filename>sona-manager.desktop</Filename>
      </Include>
    </Menu>
  '';
in
{
  options.sona.sessionStart = lib.mkOption {
    type = lib.types.path;
    internal = true;
    readOnly = true;
    default = sessionStart;
    description = "The script that starts the Sona desktop (start-sona uses it too).";
  };

  config = lib.mkMerge [ {
    # The X11 graphics system, which Linda reads best. (Sona's talking
    # login screen runs on it too, also when KDE is the only desktop.)
    services.xserver.enable = true;
    # One Marco for the Sona desktop, MATE and Sona Kids, with Sona's two
    # changes (above).
    nixpkgs.overlays = [
      (final: prev: {
        marco = prev.marco.overrideAttrs (old: {
          patches = (old.patches or [ ]) ++ [ ./marco-sona.patch ];
        });
      })
    ];
  }

  (lib.mkIf (xDesktop && !desks.mate) {
    # MATE's programs without MATE's desktop (mateParts above).
    environment.systemPackages = lib.filter (p: !(builtins.elem p config.environment.mate.excludePackages)) mateParts;
    services.udev.packages = [ pkgs.mate-settings-daemon ];
    services.gnome.at-spi2-core.enable = true;
    security.polkit.enablePkexecWrapper = lib.mkDefault true;
  })

  (lib.mkIf xDesktop {
    # MATE, when it was chosen (Sona Manager, Desktops), and then where
    # Caja, the file manager, and the programs come from. Its own entry
    # ("MATE") is in the login screen's list too; "Sona desktop" is the
    # one started, and starts MATE for whoever chose it.
    services.xserver.desktopManager.mate.enable = desks.mate;
    services.displayManager.sessionPackages = [ xsession ];
    services.displayManager.defaultSession = "sona";

    # MATE's calculator is left out: Sona's is GNOME's (Calculator in Sona
    # Manager's list of programs, which Sona Kids' tiles use too).
    environment.mate.excludePackages = [ pkgs.mate-calc ];

    # A program that is removed takes its key with it. (The list above
    # loses its common indentation: each key starts its line, and what it
    # runs is moved in four spaces.)
    environment.etc."sona/keys".text =
      let
        off = id: !(config.sona.programs.${id}.enable);
        magnifierKeys = map (k: "super + alt + ${k.key}\n    sona-magnifier --${k.run}\n") [
          { key = "m"; run = "toggle"; } { key = "equal"; run = "zoom-in"; }
          { key = "shift + equal"; run = "zoom-in"; } { key = "KP_Add"; run = "zoom-in"; }
          { key = "minus"; run = "zoom-out"; } { key = "KP_Subtract"; run = "zoom-out"; }
          { key = "v"; run = "view"; }
          { key = "i"; run = "invert"; } { key = "c"; run = "next-colors"; }
          { key = "s"; run = "speak"; } { key = "bracketright"; run = "lens-bigger"; }
          { key = "bracketleft"; run = "lens-smaller"; } { key = "p"; run = "next-pointer"; }
          { key = "period"; run = "pointer-bigger"; } { key = "comma"; run = "pointer-smaller"; }
          { key = "o"; run = "settings"; }
        ];
      in
      lib.replaceStrings
        (lib.optionals (off "dictation") [ "alt + shift + d\n    sona-dictate\n" ]
          ++ lib.optionals (off "talking-clock") [ "ctrl + alt + k\n    sona-clock now\n" ]
          ++ lib.optionals (off "calculator") [ "XF86Calculator\n    gnome-calculator\n" ]
          ++ lib.optionals (off "system-tray") [ "super + b\n    sona-tray\n" ]
          ++ lib.optionals (off "orca") [ "ctrl + alt + o\n    sona-reader orca\n" ]
          ++ lib.optionals (off "cthulhu") [ "ctrl + alt + c\n    sona-reader cthulhu\n" ]
          ++ lib.optionals (off "magnifier") magnifierKeys)
        (lib.optionals (off "dictation") [ "" ]
          ++ lib.optionals (off "talking-clock") [ "" ]
          ++ lib.optionals (off "calculator") [ "" ]
          ++ lib.optionals (off "system-tray") [ "" ]
          ++ lib.optionals (off "orca") [ "" ]
          ++ lib.optionals (off "cthulhu") [ "" ]
          ++ lib.optionals (off "magnifier") (map (_: "") magnifierKeys))
        keys;
  })

  (lib.mkIf desks.mate {
    # ===== MATE, the second choice =====
    # Sona's keys and other defaults in MATE (above), in the settings every
    # account starts with. The Sona desktop doesn't read them, except
    # Caja's list view, which is the file manager's own setting. They are only defaults: what a person sets for
    # themselves wins, and stays through updates.
    programs.dconf.profiles.user.databases = [
      { settings = keyDefaults // otherDefaults; }
    ];

    # The main menu, from A to Z (applicationsMenu above).
    # Both menu files are copied into /etc, not linked: MATE's menu editor
    # (mozo) finds a menu by the name of the file the link points to, and
    # a Nix store name ("...-etc-xdg-menus-mate-applications.menu") made it
    # stop at start with an error, so Sona Manager's Edit the menu button
    # did nothing.
    environment.etc."xdg/menus/mate-applications.menu" = {
      text = applicationsMenu;
      mode = "0444";
    };
    # The System menu: Preferences, and Administration with Sona Manager
    # only (Chase, December 18, 2026: everything there was something Sona
    # Manager already does). Preferences leaves out MATE's Control Center
    # and what Sona Manager already does (Sound and Volume Control,
    # Displays, Appearance, Keyboard, Mouse, Power Management, Screensaver,
    # Startup Applications, Time and Date, Preferred Applications, Main
    # Menu, Bluetooth), and Assistive Technologies, which can switch off
    # the accessibility bus the screen reader needs (Chase, December 18,
    # 2026). They stay installed: Sona Manager opens some of them. What is
    # left is what only MATE has, such as Keyboard Shortcuts and Windows.
    environment.etc."xdg/menus/mate-settings.menu" = {
      text = settingsMenu;
      mode = "0444";
    };

    # In MATE, started at log in: the tap of the Super key that opens the
    # main menu, the notices for USB drives, and the guard that brings
    # the accessibility bus back if it goes. (Sona Kids' session starts
    # what it needs itself.)
    environment.etc."xdg/autostart/sona-mate-menu-key.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Super key opens the menu
      Exec=sona-super-tap --mate-menu
      OnlyShowIn=MATE;
      NoDisplay=true
      X-MATE-AutoRestart=true
    '';
    environment.etc."xdg/autostart/sona-drives.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=USB drives said aloud
      Exec=sona-desktop drives
      OnlyShowIn=MATE;
      NoDisplay=true
      X-MATE-AutoRestart=true
    '';
    environment.etc."xdg/autostart/sona-reader-guard.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Screen reader guard
      Exec=sona-reader guard
      OnlyShowIn=MATE;
      NoDisplay=true
      X-MATE-AutoRestart=true
    '';

    # The screens as they were saved in Sona Manager's Display category,
    # put back at log in (sona display-restore; MATE's own screen plugin
    # skips them on some computers).
    environment.etc."xdg/autostart/sona-display-restore.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Saved screen layout
      Exec=sona display-restore
      OnlyShowIn=MATE;
      NoDisplay=true
    '';
  })

  # In i3 (I38): Sona's password window for administrator tasks, and its
  # notifications, which are said aloud. (KDE has its own of both.)
  (lib.mkIf desks.i3 {
    environment.etc."xdg/autostart/sona-i3-password.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Password window for administrator tasks
      Exec=sona-password
      OnlyShowIn=i3;
      NoDisplay=true
    '';
    environment.etc."xdg/autostart/sona-i3-notify.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Notifications, said aloud
      Exec=sona-notify daemon --replace
      OnlyShowIn=i3;
      NoDisplay=true
    '';
  })

  # In LinDeck Classic: Sona's password window for administrator tasks
  # (LinDeck's Add or Remove Programs, Date and Time and Change Password
  # ask Sona Manager, which asks for the password there), and the guard of
  # the accessibility bus. LinDeck has its own notifications, which Linda
  # reads.
  (lib.mkIf desks.lindeck {
    environment.etc."xdg/autostart/sona-lindeck-password.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Password window for administrator tasks
      Exec=sona-password
      OnlyShowIn=LinDeck;
      NoDisplay=true
    '';
    environment.etc."xdg/autostart/sona-lindeck-reader-guard.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Screen reader guard
      Exec=sona-reader guard
      OnlyShowIn=LinDeck;
      NoDisplay=true
    '';
  })

  # In KDE and i3: the accessibility guard; in KDE the spoken USB drive
  # notices too (I38 says them itself).
  (lib.mkIf (desks.kde || desks.i3) {
    environment.etc."xdg/autostart/sona-kde-reader-guard.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Screen reader guard
      Exec=sona-reader guard
      OnlyShowIn=KDE;i3;
      NoDisplay=true
    '';
    environment.etc."xdg/autostart/sona-kde-drives.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=USB drives said aloud
      Exec=sona-desktop drives
      OnlyShowIn=KDE;
      NoDisplay=true
    '';
  })

  {
    # ===== What the desktop is made of =====

    # The Sona desktop's window manager, keys, settings and screen lock,
    # when it was chosen (MATE and KDE have their own).
    environment.systemPackages = lib.optionals desks.sona [ pkgs.marco pkgs.sxhkd pkgs.xsettingsd pkgs.xsecurelock ] ++ (with pkgs; [
      # (Num Lock, sticky keys and the other typing help, and how long
      # since a key was used, are Sona's own: sona-keyboard and
      # sona-settings. xkbset, numlockx and xprintidle did it before.)
      # With every desktop:
      playerctl         # the keyboard's music keys
      libnotify         # notify-send
      dconf
      # (MATE's module brings desktop-file-utils, glib, gtk-launch,
      # shared-mime-info, xdg-user-dirs and yelp.)
      xdg-utils
      # Looks to choose from: the standard GTK ones (Adwaita, and High
      # Contrast for low vision), next to MATE's own.
      gnome-themes-extra
      adwaita-icon-theme
      # Mouse pointers in black, white and amber, easy to see for low vision
      # (Sona Manager, Display, Look, Pointer).
      bibata-cursors
      # The programs (Pluma, Atril, Eye of MATE, Engrampa, MATE Terminal and
      # Caja) come with MATE, or mateParts above.
    ]) ++ lib.optional config.sona.programs.calculator.enable pkgs.gnome-calculator;
  }

  (lib.mkIf xDesktop {
    # ===== The services a desktop needs (MATE's module asks for most of them too) =====

    programs.dconf.enable = true;
    # Marco's profile in the Sona desktop (wmSettings above).
    programs.dconf.profiles.sona-desktop-wm.databases = lib.mkIf desks.sona [
      { settings = wmSettings; lockAll = true; }
    ];
    # Shell integration for VTE terminals (Terminator).
    programs.bash.vteIntegration = lib.mkDefault true;
    programs.zsh.vteIntegration = lib.mkDefault true;
    programs.system-config-printer.enable = lib.mkIf config.services.printing.enable (lib.mkDefault true);
    services.gnome.glib-networking.enable = true;
    services.gnome.gnome-keyring.enable = true;
    services.gnome.gcr-ssh-agent.enable = lib.mkDefault true;
    # (The same fix NixOS applies for other desktops that systemd doesn't
    # start: tell programs where the SSH key agent is.)
    environment.extraInit = lib.optionalString config.services.gnome.gcr-ssh-agent.enable ''
      if [ -z "$SSH_AUTH_SOCK" ] && [ -n "$XDG_RUNTIME_DIR" ]; then
        export SSH_AUTH_SOCK="$XDG_RUNTIME_DIR/gcr/ssh"
      fi
    '';
    # The trash, USB sticks, phones and network folders in the file manager.
    services.gvfs.enable = true;
    services.udisks2.enable = true;
    # Battery and lid information.
    services.upower.enable = true;
    services.libinput.enable = lib.mkDefault true;
    security.polkit.enable = true;
    environment.pathsToLink = [ "/share" ];

    # Flatpak programs ask the desktop for file windows and settings
    # through "portals"; Sona answers with the plain GTK ones.
    xdg.portal.config.common.default = lib.mkDefault [ "gtk" ];
  }) ];
}

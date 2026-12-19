# sona-desktop.nix: the Sona desktop. What you are logged in to.
#
# Since December 18, 2026 that is MATE, with MATE's own parts doing their
# own jobs: the session, the window manager (Marco), the panel, the menu,
# the file manager and Desktop (Caja), notifications, the screen lock,
# power, and the programs (Pluma, Atril, Eye of MATE, Engrampa). From
# December 5 to 18 Sona had a desktop of its own instead; MATE had never
# had a problem with the screen reader, and its own parts are used and
# tested by many more people.
#
# Sona adds only this on top:
#
#   - its keys, as MATE keyboard shortcuts (Control+Alt+N and the rest,
#     listed below), set as defaults that a person can change;
#   - a tap of the Super (Windows) key opens MATE's main menu
#     (sona-super-tap --mate-menu);
#   - the main menu lists every program from A to Z, with no groups
#     (mate-applications.menu below; settings stay under System);
#   - a USB stick or drive that is plugged in or removed is said aloud
#     (sona-desktop drives), since MATE only plays a sound;
#   - Sona's look, sound pack, and the screen lock off, as defaults;
#   - the guard that brings the accessibility bus back (sona-reader guard).
#
# Sona Kids accounts (kids.nix) still get Sona's own locked session
# (sona-session) instead of MATE.

{ config, lib, pkgs, ... }:

let
  # What the login screen (or start-sona) runs to start the desktop: MATE,
  # or for a Sona Kids account, Sona's own locked session.
  sessionStart = pkgs.writeShellScript "sona-session-start" ''
    export XDG_SESSION_TYPE=x11
    # Lets older (GTK 2) programs be read by a screen reader.
    export GTK_MODULES=gail:atk-bridge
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
      # The environment every program in the session is started with is
      # written down here, before sona-session's own start-up adds the
      # folders of its helpers to it (see clean_environment there).
      if [ -n "''${XDG_RUNTIME_DIR:-}" ] && [ -d "$XDG_RUNTIME_DIR" ]; then
        env -0 > "$XDG_RUNTIME_DIR/sona-session-env" 2>/dev/null \
          && export SONA_SESSION_ENV="$XDG_RUNTIME_DIR/sona-session-env"
      fi
      exec /run/current-system/sw/bin/sona-session
    fi

    export XDG_CURRENT_DESKTOP=MATE
    export XDG_SESSION_DESKTOP=mate
    export DESKTOP_SESSION=mate
    ${pkgs.dbus}/bin/dbus-update-activation-environment --systemd \
      XDG_CURRENT_DESKTOP XDG_SESSION_DESKTOP DESKTOP_SESSION XDG_SESSION_TYPE GTK_MODULES || true
    mark="''${XDG_RUNTIME_DIR:-/tmp}/sona-relogin"
    ${pkgs.coreutils}/bin/rm -f "$mark"
    began=$(${pkgs.coreutils}/bin/date +%s)
    /run/current-system/sw/bin/mate-session
    # "Log out" in Sona's leave window (Control+Alt+Delete) and in Sona
    # Manager after an update logs straight back in when this computer
    # logs in automatically (sona-session relogin leaves the mark). A
    # session that ended within seconds is not started again, so a desktop
    # that can't start doesn't start over and over.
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
  '';

  # The entry the login screen lists: one session, called Sona.
  xsession = (pkgs.writeTextFile {
    name = "sona-xsession";
    destination = "/share/xsessions/sona.desktop";
    text = ''
      [Desktop Entry]
      Type=Application
      Name=Sona
      Comment=The Sona desktop
      Exec=${sessionStart}
      DesktopNames=Sona
    '';
  }).overrideAttrs (_: { passthru.providedSessions = [ "sona" ]; });

  on = id: config.sona.programs.${id}.enable;

  # ===== The keys =====
  #
  # Sona's keys, as MATE's window manager's commands: each "run-command-N"
  # is the key, and "command-N" what it runs. They are defaults: a person
  # can change any of them in MATE's Keyboard Shortcuts, and their choice
  # stays. A program that is removed takes its key with it.
  commands = lib.filter (c: c.when) [
    # Control+Alt+N starts the screen reader, as it starts NVDA on
    # Windows: if it was closed it comes back, and if it is running it
    # restarts (sona-reader, reader.nix).
    { key = "<Primary><Alt>n"; run = "sona-reader restart"; when = true; }
    # Control+Alt+Shift+S switches the screen reader: Linda to Orca, or
    # Orca to Linda.
    { key = "<Primary><Alt><Shift>s"; run = "sona-reader switch"; when = true; }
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
  ];
  numbered = lib.imap1 (n: c: c // { inherit n; }) commands;

  # The same keys, and MATE's own that matter, as a plain list in the
  # format Sona's keys program used (one key on a line, what it does moved
  # in under it). It is written to /etc/sona/keys for programs that must
  # not give their own commands a key the desktop already uses: Sona
  # Studio reads it (and the test of Sona Studio reads this list).
  keys = ''
    ctrl + alt + t
        a terminal
    ctrl + alt + n
        sona-reader restart
    ctrl + alt + shift + s
        sona-reader switch
    alt + shift + d
        sona-dictate
    ctrl + alt + k
        sona-clock now
    super + space
        (kept free: it opened the menu before December 18, 2026)
    super
        MATE's main menu (sona-super-tap --mate-menu)
    alt + F1
        MATE's main menu
    alt + Tab
        MATE's window switcher
    alt + shift + Tab
        MATE's window switcher, backwards
    alt + F2
        MATE's Run window
    ctrl + alt + s
        sona-sound next
    ctrl + alt + h
        sona support-key
    super + n
        (kept free: the notification list before December 18, 2026)
    super + d
        show the desktop
    ctrl + alt + e
        email
    ctrl + alt + w
        the web browser
    ctrl + shift + alt + h
        the home folder
    ctrl + alt + Delete
        sona-session quit shutdown
    ctrl + alt + l
        lock the screen
    ctrl + alt + Tab
        MATE's panels
    Print
        a picture of the screen
  '';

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
      move-to-workspace-left = "<Mod4><Shift>Page_Up";
      move-to-workspace-right = "<Mod4><Shift>Page_Down";
      move-to-workspace-up = none;
      move-to-workspace-down = none;
    } // lib.listToAttrs (map (c: lib.nameValuePair "run-command-${toString c.n}" c.key) numbered);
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

  config = {
    # The X11 graphics system, which Linda reads best.
    services.xserver.enable = true;
    # MATE. Its own entry in the login screen's list ("MATE") is there
    # too; "Sona" is the one used, which starts MATE (sessionStart above).
    services.xserver.desktopManager.mate.enable = true;
    services.displayManager.sessionPackages = [ xsession ];
    services.displayManager.defaultSession = "sona";

    # MATE's calculator is left out: Sona's is GNOME's (Calculator in Sona
    # Manager's list of programs, which Sona Kids' tiles use too). The
    # terminal is MATE's own, MATE Terminal (Chase, December 18, 2026: "it
    # works lovely"); Terminator stays installed as before.
    environment.mate.excludePackages = [ pkgs.mate-calc ];

    # Sona's keys and other defaults (above), in the settings every
    # account starts with. They are only defaults: what a person sets for
    # themselves wins, and stays through updates.
    programs.dconf.profiles.user.databases = [
      { settings = keyDefaults // otherDefaults; }
    ];

    # The desktop's keys, for programs that must not take them (keys above).
    environment.etc."sona/keys".text = keys;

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

    # ===== What else the desktop needs =====
    environment.systemPackages = (with pkgs; [
      playerctl         # the keyboard's music keys
      libnotify         # notify-send
      xdg-utils
      # Looks to choose from: the standard GTK ones (Adwaita, and High
      # Contrast for low vision), next to MATE's own.
      gnome-themes-extra
      adwaita-icon-theme
    ]) ++ lib.optional (on "calculator") pkgs.gnome-calculator;

    # ===== The services a desktop needs =====
    # (MATE's module brings the rest: the keyring, the trash and network
    # folders, the accessibility bus, polkit.)
    # Shell integration for VTE terminals (Terminator).
    programs.bash.vteIntegration = lib.mkDefault true;
    programs.zsh.vteIntegration = lib.mkDefault true;
    services.udisks2.enable = true;
    # Battery and lid information.
    services.upower.enable = true;

    # Flatpak programs ask the desktop for file windows and settings
    # through "portals"; Sona answers with the plain GTK ones.
    xdg.portal.config.common.default = lib.mkDefault [ "gtk" ];
  };
}

# sona.nix: Sona, the part every Sona computer shares.
#
# This is the accessible desktop itself: the Sona desktop (sona-desktop.nix),
# the screen readers (Linda, Orca for those who choose it, and Fenrir on
# the text consoles), sound, and the programs. Chase's own computers use it through
# configuration.nix, and the Sona live ISO uses it through iso.nix.
#
# Things that only fit Chase (his account and password-free sudo) are in
# configuration.nix, not here.

{ config, lib, options, pkgs, linda, postroom, sona-bt-pair, station, sonobus, space-battles, sonaApps, ... }:

let
  # Which services are on (Sona Manager's Services list, sona-tools.nix).
  on = config.sona.services;
  # Which of the programs that can be removed are installed
  # (sona-programs.nix): all of them, unless their person removed one.
  have = id: config.sona.programs.${id}.enable;

  # Start at the text console instead of the login screen: only for
  # someone who chose that (sona.textConsoleLogin, login-screen.nix) and
  # doesn't log in automatically.
  textLogin = config.sona.textConsoleLogin && !config.services.displayManager.autoLogin.enable;

  # The packages NixOS doesn't have, built from the recipe files next to
  # this one, and the Wine Sona uses.
  wine = pkgs.wineWow64Packages.unstable;
  # Wine's Mono (its stand-in for Microsoft .NET) and Gecko (its web
  # engine), in the versions this Wine asks for. Without them Wine opens
  # an "install Mono" window in every new Windows folder, and Sona
  # Manager's game setup waited behind it until it gave up. The files and
  # their versions come from NixOS's own Wine recipe, so they follow every
  # Wine update by themselves.
  wineSources = (import "${pkgs.path}/pkgs/applications/emulators/wine/sources.nix" {
    inherit pkgs;
  }).unstable;
  wine-addons =
    assert lib.assertMsg (wineSources.version == wine.version)
      "Wine ${wine.version} and its Mono and Gecko recipe (${wineSources.version}) differ.";
    pkgs.linkFarm "sona-wine-addons" (map (f: {
      name = "${f.dir}/${baseNameOf f.file.url}";
      path = f.file;
    }) [
      { dir = "mono"; file = wineSources.mono; }
      { dir = "gecko"; file = wineSources.gecko32; }
      { dir = "gecko"; file = wineSources.gecko64; }
    ]);
  virtual-cables = pkgs.callPackage "${sonaApps.virtual-cables}/package.nix" { };
  teamtalk = pkgs.callPackage ./teamtalk.nix { };
  rsgames = pkgs.callPackage ./rsgames.nix { };
  elten = pkgs.callPackage ./elten.nix { };
  # Tux Typing, Tux4Kids' typing game, with Sona's speech patch.
  tuxtype-accessible = pkgs.callPackage ./tuxtype-accessible.nix { };
  brailleblaster = pkgs.callPackage ./brailleblaster.nix { };
  # Codex, as OpenAI builds it, and so as new as OpenAI's. Not in place of
  # NixOS's own (pkgs.codex): what NixOS builds with that would then be
  # built on each computer at every new Codex. And codex-acp, by which the
  # GPT Window talks with it.
  codex = pkgs.callPackage ./codex.nix { };
  codex-acp = pkgs.callPackage ./codex-acp.nix { };
  google-voice = pkgs.callPackage ./google-voice.nix { };
  # Sona Magnifier, the screen magnifier (its keys: sona-desktop.nix).
  sona-magnifier = pkgs.callPackage "${sonaApps.sona-magnifier}/package.nix" { };
  # Sona Virtual Machines (github.com/sona-linux/sona-virtual-machines),
  # offered in All Software; see "Virtual machines" below.
  sona-virtual-machines = pkgs.callPackage "${sonaApps.sona-virtual-machines}/package.nix" { };
  coderabbit = pkgs.callPackage "${sonaApps.coderabbit}/package.nix" { };
  barnard = pkgs.callPackage ./barnard.nix { src = sonaApps.sona-chat; };
  # Sona Chat: its window (barnard-window.nix) and the engine under it, the
  # same core as Sona Chat for Windows (sona-chat-engine.nix).
  sona-chat-engine = pkgs.callPackage ./sona-chat-engine.nix { src = sonaApps.sona-chat; };
  sona-barnard = pkgs.callPackage ./barnard-window.nix { inherit sona-chat-engine; src = sonaApps.barnard-window; };
  fenrir = pkgs.callPackage ./fenrir.nix { };

  # start-sona: start the desktop after logging in at a text console. It
  # runs the same session setup the login screen runs, then the Sona
  # desktop (sona-desktop.nix).
  # The keyboard descriptions the desktop uses (xkeyboard-config), with one
  # change: Shift+F10 gives the Menu key (the applications key). GTK
  # programs open the context menu on Shift+F10 themselves, but Qt programs
  # such as TeamTalk only do it for the Menu key, which many laptop
  # keyboards don't have. Plain F10, and Shift+F10 with Control or Alt, are
  # as before.
  sonaXkb = pkgs.runCommand "sona-xkb" { } ''
    cp -rL ${pkgs.xkeyboard-config}/share/X11/xkb $out
    chmod -R u+w $out

    # A key type like CTRL+ALT (which F10 has, for Control+Alt+F10), but
    # with Shift alone picking the second symbol and being used up by it,
    # so programs see Menu and not Shift+Menu.
    cat > type <<'EOF'
        type "SONA_SHIFT_F10_MENU" {
    	modifiers = Shift + LevelThree + Control + Alt;
    	map[None] = Level1;
    	map[Shift] = Level2;
    	map[LevelThree] = Level3;
    	map[LevelThree+Shift] = Level4;
    	preserve[LevelThree+Shift] = Shift;
    	map[Control] = Level1;
    	preserve[Control] = Control;
    	map[Control+Shift] = Level1;
    	preserve[Control+Shift] = Control+Shift;
    	map[Control+LevelThree] = Level3;
    	preserve[Control+LevelThree] = Control;
    	map[Control+LevelThree+Shift] = Level4;
    	preserve[Control+LevelThree+Shift] = Control+Shift;
    	map[Alt] = Level1;
    	map[Alt+Shift] = Level1;
    	preserve[Alt+Shift] = Shift;
    	map[Alt+LevelThree] = Level3;
    	map[Alt+LevelThree+Shift] = Level4;
    	preserve[Alt+LevelThree+Shift] = Shift;
    	map[Control+Alt] = Level5;
    	map[Control+Alt+Shift] = Level1;
    	preserve[Control+Alt+Shift] = Control+Shift;
    	map[Control+Alt+LevelThree] = Level3;
    	preserve[Control+Alt+LevelThree] = Control;
    	map[Control+Alt+LevelThree+Shift] = Level4;
    	preserve[Control+Alt+LevelThree+Shift] = Control+Shift;
    	level_name[Level1] = "Base";
    	level_name[Level2] = "Shift";
    	level_name[Level3] = "AltGr";
    	level_name[Level4] = "Shift AltGr";
    	level_name[Level5] = "Ctrl+Alt";
        };

    EOF
    grep -q '^    type "CTRL+ALT" {' $out/types/pc
    sed -i '/^    type "CTRL+ALT" {/{
      e cat type
    }' $out/types/pc

    grep -q 'key <FK10>.*XF86_Switch_VT_10' $out/symbols/srvr_ctrl
    sed -i 's|^\( *\)key <FK10>.*XF86_Switch_VT_10.*$|\1key <FK10>	{ type[group1] = "SONA_SHIFT_F10_MENU", [ F10, Menu, F10, F10, XF86_Switch_VT_10 ] };|' $out/symbols/srvr_ctrl
    grep -q 'SONA_SHIFT_F10_MENU' $out/symbols/srvr_ctrl
    grep -q 'SONA_SHIFT_F10_MENU' $out/types/pc
  '';

  sonaXinitrc = pkgs.writeShellScript "sona-xinitrc" ''
    export XDG_SESSION_TYPE=x11
    # Tells sona-session that start-sona started it, so that "log out and
    # straight back in" asks start-sona to start the desktop again.
    export SONA_STARTX=1
    exec ${config.services.displayManager.sessionData.wrapper} ${config.sona.sessionStart}
  '';
  # Is a keyboard plugged in that Fenrir can use? Fenrir stops with an error
  # when it finds none, so its service asks this first. It is the same test
  # Fenrir makes: a device with the A, Z and Enter keys, or the number pad's
  # 7, 5 and 1. The kernel lists each device's keys in
  # /sys/class/input/event*/device/capabilities/key, as hexadecimal words,
  # the last word being keys 0 to 63 and the one before it keys 64 to 127.
  fenrirKeyboardThere = pkgs.writeShellScript "fenrir-keyboard-there" ''
    for d in /sys/class/input/event*/device; do
      read -r name < "$d/name" 2>/dev/null || continue
      case "$name" in "fenrir "*|fenrir-uinput) continue ;; esac   # Fenrir's own
      read -r -a w < "$d/capabilities/key" 2>/dev/null || continue
      n=''${#w[@]}
      [ "$n" -ge 1 ] || continue
      lo=$((16#''${w[n-1]}))
      hi=0
      [ "$n" -ge 2 ] && hi=$((16#''${w[n-2]}))
      has() {
        if [ "$1" -lt 64 ]; then [ $(( (lo >> $1) & 1 )) -eq 1 ]
        else [ $(( (hi >> ($1 - 64)) & 1 )) -eq 1 ]; fi
      }
      # A=30, Z=44, Enter=28; number pad 7=71, 5=76, 1=79.
      if { has 30 && has 44 && has 28; } || { has 71 && has 76 && has 79; }; then
        exit 0
      fi
    done
    echo "No keyboard is plugged in, so Fenrir is waiting. It starts when one is."
    exit 1
  '';

  start-sona = pkgs.writeShellScriptBin "start-sona" ''
    case "$(tty 2>/dev/null)" in
      /dev/tty[0-9]*) ;;
      *) echo "start-sona starts the desktop from a text console. This is not a text console."
         exit 1 ;;
    esac
    if [ -n "$DISPLAY" ] || ${pkgs.procps}/bin/pgrep -u "$(id -u)" -f 'bin/[.]?(sona|mate)-session' >/dev/null; then
      echo "Your desktop is already running."
      exit 1
    fi
    if ! command -v startx >/dev/null; then
      # LightDM starts the desktop on this computer (login-screen.nix).
      # When it is on the screen already, say where; never start it again
      # under someone else's desktop.
      if systemctl --quiet is-active display-manager.service; then
        echo "The Sona login screen is already running. Press Control+Alt+F1 to go to it."
        exit 0
      fi
      if [ "$(cat /etc/sona/login 2>/dev/null)" = automatic ]; then
        echo "Starting the Sona desktop. You are logged in automatically, and this text screen closes."
      else
        echo "Starting the Sona login screen. It talks, and this text screen closes."
      fi
      if systemctl --no-ask-password restart display-manager.service; then
        exit 0
      fi
      echo "The desktop could not be started from here. Restart the computer: in the"
      echo "Sona console menu, Restart or shut down the computer (or type systemctl reboot)."
      exit 1
    fi
    log="''${XDG_STATE_HOME:-$HOME/.local/state}/sona"
    mkdir -p "$log"
    # sona-session leaves this behind when it logs out to be started again
    # (after an update, from Sona Manager): then the desktop starts again
    # here instead of leaving the person at the console.
    again="$log/relogin"
    while :; do
      rm -f "$again"
      echo "Starting the Sona desktop."
      began=$(date +%s)
      startx ${sonaXinitrc} -- -keeptty "vt$XDG_VTNR" -xkbdir ${sonaXkb} > "$log/start-sona.log" 2>&1
      [ -e "$again" ] && [ $(( $(date +%s) - began )) -ge 15 ] || break
    done
    rm -f "$again"
    if [ $(( $(date +%s) - began )) -lt 15 ]; then
      echo "The desktop did not start. The reason is at the end of the file"
      echo "$log/start-sona.log"
    else
      echo "The desktop has closed. Start the Sona desktop in the menu starts it again."
    fi
  '';
  # Sona Bluetooth Pairing, by Carol Weeks (bt-pair.nix); its source is the
  # flake's sona-bt-pair input.
  sona-bt-pair-app = pkgs.callPackage ./bt-pair.nix { src = sona-bt-pair; };
  # Postroom, the email program; its source is the flake's postroom input.
  postroom-mail = pkgs.callPackage ./postroom.nix { src = postroom; };
  # Sona Media Center (once Sona Radio): radio, podcasts, music,
  # audiobooks and CDs. Its code lives in Sona, in the sona-media-center
  # folder; package.nix there says how it is built.
  sona-media-center-app = pkgs.callPackage "${sonaApps.sona-media-center}/package.nix" { };
  audiovault-desktop = pkgs.callPackage "${sonaApps.audiovault-desktop}/package.nix" { };
  # The TeamTalk bot that Media Center's TeamTalk Bot page runs: StreamerBot
  # (by kcrpine), made to run on a Sona computer (the teamtalk-bot folder),
  # with BearWare's TeamTalk SDK, which each computer fetches from
  # bearware.dk itself (teamtalk-sdk.nix). Media Center finds it on the
  # PATH, so Media Center itself stays in the ready-built store and these
  # never are.
  teamtalk-sdk = pkgs.callPackage ./teamtalk-sdk.nix { };
  sona-teamtalk-bot = pkgs.callPackage "${sonaApps.teamtalk-bot}/package.nix" { inherit teamtalk-sdk; };
  # Talking Maps: weather, maps, places nearby, directions and alerts. Its
  # code lives in Sona, in the talking-maps folder; package.nix there says
  # how it is built.
  talking-maps-app = pkgs.callPackage "${sonaApps.talking-maps}/package.nix" { };
  # Sona Jukebox: a listening room shared by the computers in a home. Its
  # code is in the sona-jukebox folder.
  sona-jukebox-app = pkgs.callPackage "${sonaApps.sona-jukebox}/package.nix" { };
  # Sona Studio: make songs from loops, by ear and with the keyboard (an
  # early first version). Its code is in the sona-studio folder.
  sona-studio-app = pkgs.callPackage "${sonaApps.sona-studio}/package.nix" { };
  # Valve Steam Audio C SDK (Apache 2.0, libphonon) and Sona MUD: native Linux
  # accessible MUD/MOO client with Steam Audio 3D HRTF and MUSHclient / MUSH-Z
  # soundpack support (the sona-mud folder).
  steam-audio = pkgs.callPackage ./steam-audio.nix { };
  sona-mud-app = pkgs.callPackage "${sonaApps.sona-mud}/package.nix" { inherit steam-audio; };
  # Carol's programs (the carol folder): Story Shelf, to write, read aloud and publish stories; and Purple
  # Desserts, three games in one window.
  carolApps = pkgs.callPackage ./carol.nix { inherit sonaApps; };
  storyshelf-app = carolApps.storyshelf;
  purple-desserts-game = carolApps.purple-desserts;

  # Josh's audio game, from its own GitHub. To bring new versions in:
  #     tools/update-open-world.sh (open-world.nix says why it is built here)
  open-world-game = pkgs.callPackage ./open-world.nix { };
  # Chase's audio space combat game, from its own GitHub:
  #     nix flake update space-battles
  space-battles-game = pkgs.callPackage "${space-battles}/sona/package.nix" { };
  # Linda, from its own flake, with the sources of its eSpeak NG fetched
  # when eSpeak NG is built and not while this system is worked out, so that
  # installing does not need GitHub (linda-package.nix).
  sona-linda = (import ./linda-package.nix { inherit linda; }).package;
  # OpenEVV for Speech Dispatcher, from the same OpenEVV source Linda uses.
  openevv-speechd = pkgs.callPackage ./openevv-speechd.nix { src = linda.inputs.openevv; };
  # RHVoice with English only: its 8 English voices (Alan, BDL, CLB, Dasha,
  # Evgeniy, KSP, Lyubov, SLT) instead of every language, which is about
  # 1 GB. To add a language later, keep its folder here too.
  #
  # Two fixes to its Speech Dispatcher module (Chase, December 19, 2026: "it
  # does not change from Alan and not all the voices are listed"):
  #   - Speech Dispatcher sends the language as "en-us"; the module only
  #     knew "en", found no voice for it, and always spoke with its first
  #     voice, Alan. It now takes the part before "-" or "_".
  #   - Speech Dispatcher has three male and three female voice types and
  #     RHVoice has four of each: the child types pick the fourth male and
  #     the fourth female voice, so all eight can be chosen (Sona
  #     Manager's Speech category names them).
  rhvoice-english = pkgs.rhvoice.overrideAttrs (old: {
    postPatch = (old.postPatch or "") + ''
      substituteInPlace src/sd_module/config_command.cpp \
        --replace-fail 'bool result=conf.set(name,*it);' \
          'std::string value(*it); if(name=="language") value=value.substr(0,value.find_first_of("-_")); bool result=conf.set(name,value);'
      substituteInPlace src/sd_module/tts_params.hpp \
        --replace-fail 'voice_male3=-3,' 'voice_male4=-4, voice_male3=-3,' \
        --replace-fail 'voice_female3=3' 'voice_female3=3, voice_female4=4' \
        --replace-fail 'voice_id.define("female3",voice_female3);' \
          'voice_id.define("female3",voice_female3); voice_id.define("child_male",voice_male4); voice_id.define("child_female",voice_female4);'
    '';
    postFixup = (old.postFixup or "") + ''
      cd $out/share/RHVoice
      for d in languages/*; do
        [ "$(basename "$d")" = English ] || rm -rf "$d"
      done
      for v in voices/*; do
        grep -q -i -E '^[[:space:]]*language[[:space:]]*=[[:space:]]*English' "$v/voice.info" || rm -rf "$v"
      done
    '';
  });
  sona-dictate = pkgs.callPackage ./dictate.nix { };
  # Cthulhu, the third screen reader to choose (cthulhu.nix).
  cthulhu = pkgs.callPackage ./cthulhu.nix { };
  sona-reader = pkgs.callPackage ./reader.nix {
    withOrca = have "orca";
    inherit cthulhu;
    withCthulhu = have "cthulhu";
  };
  sona-assist = pkgs.callPackage ./assist.nix { };
  # Runs a Windows program with Wine when it's opened in the file manager.
  # Wine's own entry misses the type file managers give .exe files
  # (application/x-msdownload), so .exe files opened in the archive manager.
  windows-program-types = [
    "application/x-msdownload" "application/x-ms-dos-executable"
    "application/vnd.microsoft.portable-executable" "application/x-msi"
    "application/x-ms-shortcut" "application/x-bat"
  ];
  wine-open = pkgs.makeDesktopItem {
    name = "sona-wine";
    desktopName = "Wine (Windows program)";
    comment = "Run a Windows program; Linda reads it";
    exec = "wine start /unix %f";
    icon = "wine";
    noDisplay = true;
    mimeTypes = windows-program-types;
  };

  # Syncthing's web page for its own person only (see services.syncthing).
  syncthingGui = config.services.syncthing.guiAddress;
  syncthingGuiOwnOnly = config.services.syncthing.enable
    && !(lib.hasPrefix "unix://" syncthingGui);
  syncthingGuiPort = lib.last (lib.splitString ":" syncthingGui);
  syncthingGuiRulesOff = ''
    ip46tables -D OUTPUT -o lo -p tcp --dport ${syncthingGuiPort} -j sona-syncthing-gui 2>/dev/null || true
    ip46tables -F sona-syncthing-gui 2>/dev/null || true
    ip46tables -X sona-syncthing-gui 2>/dev/null || true
  '';
in
{
  # Sona Manager (sona-tools.nix).
  imports = [ ./sona-tools.nix ./reset.nix ./desktops.nix ./sona-desktop.nix ./login-screen.nix ./ready-built.nix ./braille.nix "${sonaApps.codex-access}/module.nix" ./kids.nix ./sona-programs.nix ./team-software/virtual-machines/module.nix ./secure-boot/installed.nix ./assist-login.nix ./retro-voices-module.nix ./dectalk-module.nix ./dectalk-pc-module.nix ];

  # In a terminal, "codex" is Codex Access, which speaks, and has this Codex
  # behind it (not NixOS's own).
  sona.codexAccess = {
    enable = lib.mkDefault (have "codex");
    codex = lib.mkDefault codex;
  };

  # ===== Network, time and language =====

  # NetworkManager: Sona Manager's Network category, and nmcli.
  networking.networkmanager.enable = true;

  # Sona Jukebox: other computers at home find a room (47830 and 47832),
  # join it (47830) and fetch its songs and sounds (47831). Nothing
  # listens on these until someone hosts a room, and joining needs the
  # room's code.
  # Closed when Sona Jukebox was removed (sona-programs.nix).
  networking.firewall.allowedTCPPorts = lib.mkIf (have "jukebox") [ 47830 47831 ];
  networking.firewall.allowedUDPPorts = lib.mkIf (have "jukebox") [ 47830 47832 ];

  # The Wi-Fi country, from the time zone (America/Chicago is the US), set
  # at startup. Without it Wi-Fi starts out in a careful worldwide mode
  # where 6 GHz networks can't be found, and only learns the country from
  # a router after connecting, then forgets it on every disconnect. So a
  # computer set to use 6 GHz (sona-wifi band 6) could start with no
  # Wi-Fi.
  hardware.wirelessRegulatoryDatabase = true;
  # Not on the install disc: its time zone is always the built-in one
  # (US Central), wherever it is started, and the wrong country's rules
  # can hide networks. An installed computer has the time zone its owner
  # chose.
  systemd.services.sona-wifi-country = lib.mkIf (config.sona.flake != "") {
    description = "Set the Wi-Fi country from the time zone";
    wantedBy = [ "multi-user.target" ];
    before = [ "NetworkManager.service" ];
    after = [ "systemd-modules-load.service" ];
    path = [ pkgs.iw pkgs.kmod pkgs.coreutils pkgs.gawk ];
    serviceConfig.Type = "oneshot";
    # It takes about 5 seconds. 10 was too tight on a slow or busy computer
    # (it failed the test on GitHub's machines on 2026-12-13), so it gets
    # 60. If a Wi-Fi driver really hangs, the network waits that long once.
    serviceConfig.TimeoutStartSec = 60;
    script = ''
      zone=$(readlink -f /etc/localtime)
      zone=''${zone#*/zoneinfo/}
      country=$(awk -F'\t' -v z="$zone" '$3 == z { print $1; exit }' \
        ${pkgs.tzdata}/share/zoneinfo/zone.tab)
      if [ -n "$country" ]; then
        modprobe cfg80211 || true
        iw reg set "$country" || true
        echo "Wi-Fi country: $country (time zone $zone)"
      fi
    '';
  };

  # iPhone and iPad: internet through the phone's Personal Hotspot over a
  # USB cable, and access to the phone's files. usbmuxd pairs with the
  # phone (the phone asks "Trust this computer?"); after that the phone
  # shows up in NetworkManager as a wired connection.
  services.usbmuxd.enable = have "iphone";

  # These four are defaults: the installer replaces them with your choices.
  time.timeZone = lib.mkDefault "America/Chicago";
  i18n.defaultLocale = lib.mkDefault "en_US.UTF-8";
  console.keyMap = lib.mkDefault "us";

  # ===== The desktop =====

  # The Sona desktop itself is in sona-desktop.nix.
  # The terminal is MATE Terminal (since December 18, 2026; it was
  # Terminator, which stays installed). Linda reads it well (it is a VTE
  # terminal). Control+Alt+T opens it (sona-desktop.nix). Programs that
  # need a terminal (Terminal=true in their menu entry) open in it too.
  xdg.terminal-exec = {
    enable = true;
    settings.default = [ "mate-terminal.desktop" ];
  };
  # LightDM starts the desktop. Each computer turns on automatic login for
  # its own user, so you go straight to the desktop. Its login screen is
  # Sona's own, which talks (login-screen.nix): with automatic login off,
  # after a log out, and for anyone else who uses the computer.
  services.xserver.displayManager.lightdm.enable = !textLogin;
  # "Log out and straight back in" (sona-session relogin, after an update)
  # with automatic login on starts LightDM again, which logs in by itself
  # as when the computer starts, and so does start-sona at a text console.
  # This lets the person who logs in automatically do that without a
  # password, and nobody else.
  security.polkit.extraConfig =
    let user = config.services.displayManager.autoLogin.user; in
    lib.mkIf (!textLogin && user != null) ''
      polkit.addRule(function(action, subject) {
        if (action.id == "org.freedesktop.systemd1.manage-units" &&
            action.lookup("unit") == "display-manager.service" &&
            action.lookup("verb") == "restart" &&
            subject.user == "${user}" && subject.local && subject.active) {
          return polkit.Result.YES;
        }
      });
    '';

  # ===== Logging in at the text console =====

  # For whoever chose it (sona.textConsoleLogin, login-screen.nix), with
  # automatic login off, the computer starts at the text console, where
  # Fenrir reads the login. After logging in, "start-sona" starts the
  # desktop. (Before Sona's login screen talked, this was what automatic
  # login off meant.) The text consoles on Control+Alt+F2 to F6 are there
  # in every case.
  services.xserver.displayManager.startx.enable = textLogin;
  # Changing between the login screen and the text console in a running
  # system would take the login screen away, or bring it back, under the
  # desktop someone is working in and end it. So Sona Manager makes that
  # change for the next start instead of right away ("rebuild" in
  # sona-tools/sona). If you change sona.textConsoleLogin by hand, use
  # "nixos-rebuild boot" and restart.
  # Said by Fenrir above the place to type the user name.
  services.getty.helpLine = ''
    Welcome to Sona. Type your user name and press Enter, then type your
    password and press Enter. The password is not read out.
  '';
  # After logging in at a text console, the Sona console menu opens: Start
  # the Sona desktop first, then the repair menu's choices, all with the
  # arrow keys and Enter (sona-repair console). Escape, or "Go to the
  # command prompt", leaves it; its own last choice stops it opening at
  # login, and then only the two lines below are said. Only a shell that
  # login itself started opens it: "sudo -i" or "su -" at a text console
  # are login shells too, and must not open the menu again as root.
  environment.loginShellInit = ''
    case "$(tty 2>/dev/null)" in
      /dev/tty[0-9]*)
        if [ -z "$DISPLAY" ]; then
          if [ -t 0 ] && [ -t 1 ] && command -v sona-repair >/dev/null 2>&1 \
             && [ "$(cat /proc/$PPID/comm 2>/dev/null)" = login ]; then
            sona-repair console
          else
            echo "To start the Sona desktop, type start-sona and press Enter."
            echo "For the Sona repair menu, type sona-repair and press Enter."
          fi
        fi ;;
    esac
  '';

  # ===== Shell and tab completion =====

  # Zsh is the default shell on Sona, with full tab completion and usability
  # defaults tailored for screen reader users (plain prompt, no ghost text,
  # case-insensitive completion, matches listed on the first Tab, and Up/Down
  # prefix history search). Using lib.mkDefault keeps any shell someone
  # explicitly chose in /etc/nixos/configuration.nix.
  programs.zsh = {
    enable = true;
    enableCompletion = true;
    enableBashCompletion = true;
    enableLsColors = true;
    histSize = 10000;
    setOptions = [
      "HIST_IGNORE_DUPS"
      "HIST_IGNORE_SPACE"
      "HIST_REDUCE_BLANKS"
      "SHARE_HISTORY"
      "APPEND_HISTORY"
      "INC_APPEND_HISTORY"
      "AUTO_CD"
      "INTERACTIVE_COMMENTS"
      "AUTO_MENU"
      "AUTO_LIST"
      "NO_LIST_AMBIGUOUS"
      "COMPLETE_IN_WORD"
      "ALWAYS_TO_END"
      "NO_BEEP"
      "NO_LIST_BEEP"
    ];
    promptInit = lib.mkDefault ''
      PS1='%n@%m:%~%# '
      unset RPS1 RPROMPT
    '';
    loginShellInit = ''
      if [ -r "$HOME/.profile" ] && [ ! -e "$HOME/.zprofile" ]; then
        emulate sh -c '. "$HOME/.profile"'
      fi
      if [ -d "$HOME/.local/bin" ]; then
        case ":$PATH:" in
          *":$HOME/.local/bin:"*) ;;
          *) export PATH="$HOME/.local/bin:$PATH" ;;
        esac
      fi
    '';
    # Do not ambush brand-new accounts with zsh's interactive first-run
    # wizard. It must be in /etc/zshenv: zsh starts the wizard right after
    # that file and before /etc/zshrc, and skips it only if this function
    # already exists. In interactiveShellInit it came too late, and a new
    # account's first terminal opened in the wizard, where Control+D does
    # not close it.
    shellInit = ''
      zsh-newuser-install() { :; }
    '';
    interactiveShellInit = ''
      # Ensure ~/.local/bin is on PATH in non-login interactive terminals too.
      if [ -d "$HOME/.local/bin" ]; then
        case ":$PATH:" in
          *":$HOME/.local/bin:"*) ;;
          *) export PATH="$HOME/.local/bin:$PATH" ;;
        esac
      fi

      # Case-insensitive and partial-word tab completion, and automatic command
      # rehash so newly installed programs complete right away.
      zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=*'
      zstyle ':completion:*' rehash true
      zstyle ':completion:*' squeeze-slashes true
      zstyle ':completion:*' special-dirs true

      # Up and Down arrows search history by what has been typed so far.
      autoload -U up-line-or-beginning-search down-line-or-beginning-search
      zle -N up-line-or-beginning-search
      zle -N down-line-or-beginning-search
      bindkey '^[[A' up-line-or-beginning-search
      bindkey '^[[B' down-line-or-beginning-search
      bindkey '^[OA' up-line-or-beginning-search
      bindkey '^[OB' down-line-or-beginning-search
      [[ -n "''${terminfo[kcuu1]:-}" ]] && bindkey "''${terminfo[kcuu1]}" up-line-or-beginning-search
      [[ -n "''${terminfo[kcud1]:-}" ]] && bindkey "''${terminfo[kcud1]}" down-line-or-beginning-search
    '';
  };
  # Priority 900 overrides NixOS bash.nix's mkDefault (1000) while still letting
  # a plain users.defaultUserShell or users.users.<name>.shell in
  # /etc/nixos/configuration.nix (priority 100) take precedence.
  users.defaultUserShell = lib.mkOverride 900 pkgs.zsh;

  # Bash stays installed with working, screen-reader-friendly tab completion
  # for anyone who uses Bash: list all matches on the first Tab (instead of
  # sitting silent when bell-style is none), match case-insensitively, and
  # search history by prefix with Up and Down.
  programs.bash.completion.enable = true;
  programs.bash.interactiveShellInit = ''
    bind 'set completion-ignore-case on' 2>/dev/null || true
    bind 'set completion-map-case on' 2>/dev/null || true
    bind 'set show-all-if-ambiguous on' 2>/dev/null || true
    bind 'set show-all-if-unmodified on' 2>/dev/null || true
    bind 'set mark-symlinked-directories on' 2>/dev/null || true
    bind 'set skip-completed-text on' 2>/dev/null || true
    bind '"\e[A": history-search-backward' 2>/dev/null || true
    bind '"\e[B": history-search-forward' 2>/dev/null || true
  '';
  # Fenrir speaks through the first user's sound server (see Fenrir below).
  # "linger" starts that sound server when the computer starts, so there is
  # speech before anyone has logged in.
  # (It is set next to the scanner groups further down: users.users.NAME.linger.)
  # US keyboard layout in the desktop.
  services.xserver.xkb.layout = lib.mkDefault "us";
  # Shift+F10 opens the context menu in every program (see sonaXkb above).
  services.xserver.xkb.dir = lib.mkDefault "${sonaXkb}";
  environment.sessionVariables.XKB_CONFIG_ROOT = lib.mkDefault "${sonaXkb}";

  # ===== Screen reader and speech =====

  # The accessibility bus, which lets screen readers read programs. Linda's
  # instructions say it must be on.
  services.gnome.at-spi2-core.enable = true;

  # Linda starts at every login in Sona's own desktops: the Sona desktop
  # (sona-session starts it before the other startup programs), MATE, i3,
  # KDE and LinDeck Classic (whose own start of Linda is off on Sona). It
  # is a plain startup entry, so the desktop itself starts it, and nothing
  # stands between them. Other desktops (GNOME, Cinnamon and
  # the rest) start the screen reader their own settings say.
  #
  # To turn it off for yourself: Sona Manager, Startup Programs, or a
  # linda.desktop of your own in ~/.config/autostart with Hidden=true.
  # Choosing Orca in Sona Manager (Speech, Screen reader) does exactly
  # that, and adds an entry that starts Orca instead (sona-reader use,
  # reader.nix); so does choosing Cthulhu. Control+Alt+N starts Linda,
  # Control+Alt+O Orca and Control+Alt+C Cthulhu at any time, whatever
  # starts at login.
  #
  # "sona-reader at-login linda" (reader.nix) starts nothing for an account
  # with accessibility off in Sona Manager's Accounts tab
  # (/etc/sona/no-reader-users, sona-extra.nix), in every one of these
  # desktops, and is Linda itself (exec) for everyone else.
  environment.etc."xdg/autostart/linda.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Screen reader
    Comment=Starts Linda at login. To turn it off, choose another screen reader in Sona Manager, Speech, or switch it off in Startup Programs
    Exec=sona-reader at-login linda
    OnlyShowIn=Sona;MATE;i3;KDE;LinDeck;
    NoDisplay=true
  '';

  # Linda is the screen reader everyone starts with. Orca is installed
  # too, for people who choose it (Sona Manager's Speech category, or
  # Control+Alt+O to start it at once); GNOME's own setting that starts it
  # is off (home.nix), so it starts only from the person's own entry or a
  # key. (Orca was taken out on December 6, 2026, and came back as a
  # choice on December 8.)

  # speech-dispatcher, the speech service other programs talk through:
  # Fenrir on the text consoles, RS Games, TeamTalk's announcements, spd-say.
  # Linda has OpenEVV built in and doesn't need this.
  services.speechd.enable = true;
  # Its voice is OpenEVV (Eloquence), the same voice as Linda. RHVoice (8
  # English voices) and eSpeak NG are there too, for programs that let you
  # pick a voice. Only these three are loaded, so speech-dispatcher can never
  # fall back to the Pico voice, which is hard to understand.
  # Its sound goes out through libao, the package's first choice. Its own
  # PipeWire output is a little quicker to stop (16 instead of 39 ms) but
  # goes silent for good when PipeWire restarts, and also wherever there is
  # no PipeWire of its own (Fenrir's and the login screen's), so it is not
  # used (LESSONS.md, section 2; the "programs" check keeps it out).
  services.speechd.config =
    builtins.readFile "${config.services.speechd.package}/etc/speech-dispatcher/speechd.conf"
    + ''
      AddModule "openevv" "${openevv-speechd}/libexec/speech-dispatcher-modules/sd_openevv" "openevv.conf"
      AddModule "rhvoice" "${rhvoice-english}/libexec/speech-dispatcher-modules/sd_rhvoice" "rhvoice.conf"
      AddModule "espeak-ng" "sd_espeak-ng" "espeak-ng.conf"
      DefaultModule openevv
      DefaultLanguage "en"
      DefaultRate 50
    '';
  services.speechd.modules.openevv =
    builtins.readFile "${openevv-speechd}/etc/speech-dispatcher/modules/openevv.conf";
  services.speechd.modules.rhvoice = "";
  services.speechd.modules.espeak-ng =
    builtins.readFile "${config.services.speechd.package}/etc/speech-dispatcher/modules/espeak-ng.conf";

  # One MBROLA voice per language instead of all of them (about 680 MB
  # less), the same as NixOS's installer ISO does. Sona's voices are
  # OpenEVV, RHVoice and eSpeak NG; MBROLA is only an eSpeak NG extra.
  # Matching the ISO also means installing copies speech-dispatcher, eSpeak
  # NG, TeamTalk and RS Games from the ISO instead of downloading them.
  nixpkgs.overlays = [
    (_: prev: {
      mbrola-voices = prev.mbrola-voices.override { languages = [ "*1" ]; };
    })
    # The versions of the programs whose recipes are in this folder
    # (program-versions.nix). The recipes ask for them by this name.
    (_: _: { sonaVersions = import ./program-versions.nix lib // config.sona.appProgramPins; })
    # Claude Code, the newest version. NixOS's stable branch moves it only
    # now and then, so Sona keeps its own copy of the version list that
    # NixOS's recipe is built from (claude-code.json), and the daily
    # version refresh brings it up to date (tools/update-claude-code.sh).
    (final: prev: {
      claude-code = prev.claude-code.override {
        manifest = final.sonaVersions.claude-code;
      };
    })
    # Antigravity (agy), the newest version, with NixOS's own recipe.
    # Google numbers each build of a version, and the number is part of its
    # address (newest_antigravity in tools/refresh-programs.py finds both).
    (final: prev: {
      antigravity-cli = prev.antigravity-cli.overrideAttrs (_:
        let new = final.sonaVersions.antigravity-cli; in {
          inherit (new) version;
          src = final.fetchurl {
            url = "https://storage.googleapis.com/antigravity-public/antigravity-cli/"
              + "${new.version}-${new.build}/linux-x64/cli_linux_x64.tar.gz";
            inherit (new) hash;
          };
        });
    })
    # Brave, Sona's web browser, the newest version, with NixOS's own recipe.
    # Its mends are nearly all for security, and NixOS has them some days
    # later; most computers then had them with the next weekly Sona. This is
    # the package that Brave makes for Debian and Ubuntu (newest_brave in
    # tools/refresh-programs.py).
    # When NixOS has the same version, NixOS's it is: its store has that one
    # ready-built. The fingerprint has to be the same, too: the refresh asks
    # for a new version with a made-up one first, to learn the right one
    # (lostFingerprints in refresh.nix). When NixOS has a newer version, it
    # stays with Sona's: then the newer one was tried, and a screen reader
    # could not read a page in it.
    # Sona's copy of the file is for the day when Brave takes a version back.
    # Without it, a computer that does not have that version yet could not
    # be updated at all, and nothing could be installed.
    (final: prev: {
      brave =
        let
          new = final.sonaVersions.brave;
          file = "brave-browser_${new.version}_amd64.deb";
        in
        if new.version == prev.brave.version && new.hash == prev.brave.src.outputHash then prev.brave
        else prev.brave.overrideAttrs (_: {
          inherit (new) version;
          src = final.fetchurl {
            urls = [
              "https://brave-browser-apt-release.s3.brave.com/pool/main/b/brave-browser/${file}"
              "https://github.com/sona-linux/brave-releases/releases/download/v${new.version}/${file}"
            ];
            inherit (new) hash;
          };
        });
    })
    # Google Chrome (All Software in Sona Manager) only shows Linda its
    # web pages when it is told a screen reader is there, and it doesn't
    # notice Linda by itself, so pages read as nothing. This starts it with
    # its accessibility always on, however it is opened.
    (_: prev: {
      google-chrome = prev.google-chrome.override {
        commandLineArgs = "--force-renderer-accessibility";
      };
    })
    # Telegram checks for ScreenReaderEnabled on the X11 accessibility bus.
    # The bus on Sona only exposes IsEnabled. Tell Telegram a reader is
    # present in its own launcher, including when D-Bus starts it for a link.
    (_: prev: {
      telegram-desktop = prev.telegram-desktop.overrideAttrs (old: {
        preFixup = (old.preFixup or "") + ''
          qtWrapperArgs+=(--set QT_LINUX_ACCESSIBILITY_ALWAYS_ON 1)
        '';
      });
    })
    # Sona's own programs that are not installed by default. Sona Manager
    # adds them by these names (All Software, or "sona add NAME"); the
    # names are also in SONA_PROGRAMS in sona-tools/sona.
    (final: _: {
      sona-station = final.callPackage ./station.nix { src = station; };
      sona-sonobus = final.callPackage ./sonobus.nix { src = sonobus; windowSrc = sonaApps.sonobus-window; };
      # Windows plugins for Sona Studio (yabridge and the Wine it needs,
      # about 1.9 GB: never on the install disc).
      sona-studio-windows-plugins = final.callPackage "${sonaApps.sona-studio}/windows-plugins.nix" { };
    })
    # Papa Sangre, Papa Sangre II, The Nightjar and Audio Defence: players'
    # Linux ports, downloaded on each computer (audio-game-ports.nix).
    # (The names are written out: an overlay's names must not depend on
    # what it makes.)
    (final: _:
      let ports = final.callPackage ./audio-game-ports.nix { }; in
      lib.genAttrs [ "sona-papa-sangre" "sona-papa-sangre-2" "sona-the-nightjar" "sona-audio-defence" ]
        (name: ports.${name}))
    # Chase's NVGT games, which play on sonalinux.com: The Killer (the-killer.nix,
    # port 10000) and Mega City, the new game made from it (mega-city.nix, port 10001).
    (final: _: { sona-the-killer = final.callPackage ./the-killer.nix { };
                 sona-mega-city = final.callPackage ./mega-city.nix { }; })
    # More effects for Sona Studio, one pack at a time (none on the install
    # disc): sona-studio-effects-lsp, -calf, -x42, -airwindows, -chow, -zam
    # and -guitar (sona-studio/effect-packs.nix).
    # (The names are written out: an overlay's names must not depend on
    # what it makes.)
    (final: _:
      let packs = final.callPackage "${sonaApps.sona-studio}/effect-packs.nix" { }; in
      lib.genAttrs' [ "lsp" "calf" "x42" "airwindows" "chow" "zam" "guitar" ]
        (id: lib.nameValuePair "sona-studio-effects-${id}" packs.${id}))
    # More instruments for Sona Studio, the same way (none on the install
    # disc): sona-studio-instruments-obxd-tal, -string-machine, -helm,
    # -jc303, -synthv1, -gm-fluidr3 and -gm-musescore
    # (sona-studio/instrument-packs.nix).
    (final: _:
      let packs = final.callPackage "${sonaApps.sona-studio}/instrument-packs.nix" { }; in
      lib.genAttrs' [ "obxd-tal" "string-machine" "helm" "jc303" "synthv1" "gm-fluidr3" "gm-musescore" ]
        (id: lib.nameValuePair "sona-studio-instruments-${id}" packs.${id}))
  ];

  # ===== Fenrir, the screen reader for the text consoles =====

  # Linda reads the desktop. Fenrir reads the text consoles (Control+Alt+F2
  # to F6; F1 is the desktop), so there is still speech if the desktop
  # doesn't start. It lets go
  # of the keyboard by itself whenever the desktop is on the screen, so it
  # never gets in Linda's way. Sona Manager's Services list can switch it off.
  #
  # Fenrir needs a keyboard and stops with an error without one. So with no
  # keyboard plugged in (a wireless one whose receiver is out, say) it is
  # not started at all, instead of failing and being started again every
  # few seconds for as long as the computer is on. The udev rule below
  # starts it when a keyboard is plugged in.
  systemd.services.fenrir = lib.mkIf on.fenrir {
    description = "Fenrir, the console screen reader";
    wantedBy = [ "multi-user.target" ];
    after = [ "systemd-udev-settle.service" "systemd-vconsole-setup.service" "sound.target" ]
      ++ lib.optional textLogin "user@1000.service";
    wants = lib.optional textLogin "user@1000.service";
    # Fenrir runs as root, and so does the speech-dispatcher it starts for
    # its voice. Root has no sound server of its own, so both use the first
    # user's (uid 1000, the account the installer makes), which is running
    # because Sona logs in by itself, or, with automatic login off, because
    # of "linger" above.
    environment.PULSE_SERVER = "unix:/run/user/1000/pulse/native";
    # Not while the first-start setup is on the first text screen
    # (reset.nix): it talks by itself, and there is no account yet.
    unitConfig.ConditionPathExists = "!/var/lib/sona/first-start";
    path = [ pkgs.speechd ];
    serviceConfig = {
      # The OpenEVV voice, like Linda.
      ExecCondition = fenrirKeyboardThere;
      ExecStart = "${fenrir}/bin/fenrir -f -speech-module openevv";
      Restart = "on-failure";
      RestartSec = 3;
      StateDirectory = "fenrir";   # /var/lib/fenrir, its clipboard
    };
  };
  # Fenrir's settings, keyboard layouts and punctuation, copied the first time
  # so they can be changed afterwards.
  system.activationScripts.fenrirSettings = lib.mkIf on.fenrir ''
    if [ ! -e /etc/fenrirscreenreader ]; then
      cp -r ${fenrir}/etc/fenrirscreenreader /etc/fenrirscreenreader
      chmod -R u+w /etc/fenrirscreenreader
    fi
  '';
  # A keyboard was plugged in: start Fenrir, if it isn't running already.
  services.udev.extraRules = lib.mkIf on.fenrir ''
    ACTION=="add", SUBSYSTEM=="input", KERNEL=="event*", ENV{ID_INPUT_KEYBOARD}=="1", ATTRS{name}!="fenrir*", TAG+="systemd", ENV{SYSTEMD_WANTS}+="fenrir.service"
  '';
  # Fenrir sends keys back through uinput.
  hardware.uinput.enable = lib.mkIf on.fenrir true;

  # BRLTTY, for braille displays: USB ones start it when plugged in,
  # Bluetooth ones are chosen in Sona Manager, Braille display. The rest
  # is in braille.nix.
  services.brltty.enable = on.braille;

  # ===== Sound =====

  # PipeWire, the sound system. Virtual Cables runs on it.
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    # 32-bit sound, for Wine and Steam. mkOverride 90, as for printing
    # below: the installer's configuration.nix says alsa.support32Bit =
    # true for every desktop, and on Minimal Sona (no Wine, no Steam) the
    # two disagreed and the install stopped ("install failed"); a Full Sona
    # with Wine and Steam both removed couldn't update either.
    alsa.support32Bit = lib.mkOverride 90 (have "wine" || have "steam");
    # Lets PulseAudio programs (TeamTalk, pactl, pavucontrol) use PipeWire.
    pulse.enable = true;
  };
  # Lets PipeWire run at high priority, so sound doesn't crackle.
  security.rtkit.enable = true;

  # ntsync: the kernel's help for Windows programs in Wine. Wine uses it by
  # itself when /dev/ntsync is there, so games and other Windows programs
  # wait for each other faster and stutter less. Without Wine it does
  # nothing.
  boot.kernelModules = [ "ntsync" ];

  # Intel's VMD (Volume Management Device): many laptops (an Acer Nitro
  # ANV15, for one) come with it switched on in the firmware, and then the
  # internal NVMe drive is only seen through Linux's vmd driver. Without it
  # in the first start-up stage, the drive wasn't there in time: Sona
  # started from Windows (the Sona Linux Installer's SONAWIN partition), or
  # installed on such a drive, ended in emergency mode. Windows has the
  # driver built in, which is why Windows saw the drive (until December 20,
  # 2026). On a computer without VMD it does nothing.
  boot.initrd.availableKernelModules = [ "vmd" ];

  # Windows drives: NTFS (Windows' own disks and many external drives) and
  # exFAT (most USB sticks and memory cards over 32 GB). Files opens both
  # with the kernel's own drivers already; this adds the tools to check,
  # format and name them in a terminal, and mounting them there too
  # (December 21, 2026: a Windows drive could not be opened in a terminal).
  # mkDefault: one computer can still turn either off. Btrfs too, so
  # Sona Manager's Drives can format a drive inside the computer as Btrfs
  # and open one at every start (December 24, 2026).
  boot.supportedFilesystems = {
    ntfs = lib.mkDefault true;
    exfat = lib.mkDefault true;
    btrfs = lib.mkDefault true;
  };

  # ===== Graphics =====

  # Graphics support, plus 32-bit graphics for Wine and Steam.
  hardware.graphics.enable = true;
  hardware.graphics.enable32Bit = have "wine" || have "steam";

  # NVIDIA's driver refuses to start the desktop when it finds no monitor:
  # none plugged in, one that is switched off, or one behind a switch box.
  # Many blind people run a computer with no monitor at all. For them that
  # meant no desktop, so no screen reader either: a computer that started
  # up silent, with nothing to say why. This tells the driver to start
  # anyway. The live ISO always had it (iso.nix), so Sona talked from the
  # USB stick and then went silent once it was installed. It applies
  # wherever NVIDIA's driver is used: set up by the installer, by Sona
  # Manager's Hardware category, or by hand.
  services.xserver.screenSection = lib.mkIf (lib.elem "nvidia" config.services.xserver.videoDrivers) ''
    Option "AllowEmptyInitialConfiguration"
  '';

  # Intel and AMD graphics with no monitor plugged in: unlike NVIDIA, X starts,
  # but every output stays "disconnected", so SDL2 games (such as Freight Fate),
  # Qt apps (such as TeamTalk) and Wine programs see zero displays and refuse
  # to launch. Before the display manager starts, if no real monitor is
  # connected on any KMS/DRM card, enable one virtual display output. When a
  # real monitor is plugged in, this does nothing.
  systemd.services.sona-headless-display = {
    description = "Enable a virtual display on headless Intel or AMD graphics";
    wantedBy = [ "multi-user.target" ];
    before = [ "display-manager.service" ];
    after = [ "systemd-udev-settle.service" ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${pkgs.python3}/bin/python3 ${./sona-tools/sona-headless-display}";
    };
  };

  services.xserver.displayManager.setupCommands = lib.mkAfter ''
    if ${pkgs.xrandr}/bin/xrandr --query 2>/dev/null | ${pkgs.gnugrep}/bin/grep -q ' connected' \
       && ! ${pkgs.xrandr}/bin/xrandr --query 2>/dev/null | ${pkgs.gnugrep}/bin/grep -q '\*'; then
      ${pkgs.xrandr}/bin/xrandr --auto 2>/dev/null || true
    fi
  '';

  # ===== Everyday services =====

  # What Enter on a file in the file manager opens it with, for an account
  # that hasn't chosen for itself. People can still pick another program
  # in Default Programs or the file manager's Open With; their choice wins.
  #
  # A Windows program (.exe, .msi, .bat, shortcuts) runs with Wine.
  xdg.mime.defaultApplications = lib.optionalAttrs (have "wine") (lib.genAttrs windows-program-types (t: "sona-wine.desktop"))
    # Text files, scripts and program source open in Pluma, the plain text
    # editor. Left to itself the desktop picked gVim, the first program in
    # its list that says it reads text, which is no editor to land in by
    # accident. A script opens to be read, not run.
    // lib.genAttrs [
      "text/plain" "text/english" "application/x-shellscript" "text/x-c" "text/x-c++"
      "text/x-c++hdr" "text/x-c++src" "text/x-chdr" "text/x-csrc" "text/x-java"
      "text/x-makefile" "text/x-moc" "text/x-pascal" "text/x-tcl" "text/x-tex"
      "text/x-python" "text/x-log" "text/markdown" "text/csv" "application/json"
    ] (t: "pluma.desktop")
    # Pictures open in the picture viewer, not the web browser.
    // lib.genAttrs [
      "image/jpeg" "image/png" "image/gif" "image/webp" "image/bmp" "image/tiff"
      "image/svg+xml"
    ] (t: "eom.desktop")
    # Music and video open in VLC, and stay with it if another program that
    # plays them is installed later.
    // lib.optionalAttrs (have "vlc") (lib.genAttrs [
      "audio/mpeg" "audio/mp4" "audio/aac" "audio/flac" "audio/x-flac" "audio/ogg"
      "audio/x-vorbis+ogg" "audio/opus" "audio/x-opus+ogg" "audio/x-wav" "audio/wav"
      "audio/x-ms-wma" "audio/x-m4a" "audio/x-aiff" "audio/x-mpegurl" "audio/x-scpls"
      "video/mp4" "video/mpeg" "video/x-matroska" "video/webm" "video/quicktime"
      "video/x-msvideo" "video/x-ms-wmv" "video/x-flv" "video/ogg" "video/mp2t"
      "video/3gpp"
    ] (t: "vlc.desktop"))
    // {
    # PDFs open in Atril, the document viewer, and folders in Caja, the
    # file manager.
    "application/pdf" = "atril.desktop";
    "inode/directory" = "caja-folder-handler.desktop";
  } // lib.optionalAttrs (have "postroom") {
    # Postroom is the email program: Control+Alt+E and mail links open it.
    # People can pick Evolution or Thunderbird in Default Programs instead.
    "x-scheme-handler/mailto" = "io.github.postroom.Postroom.desktop";
  };

  # AppImages (single-file programs from websites) run when opened, like on
  # other Linux systems. Sona Manager's Advanced Software category has
  # "Run an AppImage" too.
  programs.appimage = {
    enable = have "appimage";
    binfmt = true;
  };

  # Power modes (Power saver, Balanced, Performance), the standard Linux
  # service that GNOME and KDE use too. Sona Manager's Power category
  # switches between them.
  services.power-profiles-daemon.enable = true;

  # Bluetooth. Blueman runs in the background (its tray icon, sound
  # devices, sending files). Pairing questions are asked by Carol Weeks's
  # Sona Bluetooth Pairing (bt-pair.nix) instead of Blueman's pop-ups,
  # which a screen reader often can't reach: it says the device's name and
  # code aloud and asks in an ordinary window, Enter for yes and Escape for
  # no. It starts at login; home.nix switches Blueman's own pairing
  # questions (its AuthAgent part) off, so the two don't compete. Sona
  # Manager's Bluetooth page pairs through it, and opens its "Your phone
  # on this computer" (sona-bt-pair --window --phone).
  hardware.bluetooth.enable = on.bluetooth;
  services.blueman.enable = on.bluetooth;
  # When its person removed Sona Bluetooth Pairing (sona-programs.nix),
  # Blueman asks the pairing questions again (home.nix).
  environment.etc."xdg/autostart/sona-bt-pair.desktop" = lib.mkIf (on.bluetooth && have "bluetooth-pairing") {
    text = ''
      [Desktop Entry]
      Type=Application
      Name=Sona Bluetooth Pairing
      Comment=Says a Bluetooth device's pairing code aloud and asks in a window
      Exec=${sona-bt-pair-app}/bin/sona-bt-pair
      NoDisplay=true
    '';
  };

  # Printing, and finding printers on the network by themselves (most new
  # printers work without a driver this way).
  # mkOverride 90: the installer's configuration.nix says
  # services.printing.enable = true too, and without this, switching
  # Printing off in Sona Manager made the two disagree and the change fail.
  services.printing.enable = lib.mkOverride 90 on.printing;
  services.avahi = lib.mkIf on.printing {
    enable = true;
    nssmdns4 = true;
    openFirewall = true;
  };

  # Scanners, including network scanners that need no driver.
  hardware.sane = lib.mkIf on.scanning {
    enable = true;
    extraBackends = [ pkgs.sane-airscan ];
  };
  # (Nothing is set here when nobody logs in automatically, so that
  # clearing the automatic login doesn't stop the system building.)
  users.users = let user = config.services.displayManager.autoLogin.user; in
    lib.optionalAttrs (user != null) {
      ${user} = {
        extraGroups = lib.mkIf on.scanning [ "scanner" "lp" ];
        # For speech before anyone has logged in: the login screen's voice
        # (login-screen.nix) and Fenrir's on the text consoles both use this
        # person's sound server, which would otherwise only run while they
        # are logged in. With automatic login too: after a log out, the
        # login screen still needs it.
        linger = true;
      };
    };

  # Evolution, for email, contacts and calendar. Turning it on this way
  # also starts the background services it needs.
  programs.evolution.enable = have "evolution";

  # The GnuPG agent, with a password window that the screen reader reads
  # (GNOME's prompt, GTK 3), so that pass and Storm Dragon's Password
  # Manager (i38-tools.nix) can unlock a GnuPG key outside a terminal.
  programs.gnupg.agent = {
    enable = true;
    pinentryPackage = pkgs.pinentry-gnome3;
  };

  # Fingerprint readers: once you set up your finger (Sona Manager, Set Up
  # Fingerprint, or "sona fingerprint"), it works instead of typing your
  # password for sudo and password windows. Harmless without a reader.
  services.fprintd.enable = on.fingerprint;

  # Compressed swap in memory.
  zramSwap.enable = true;

  # Lets programs downloaded from the internet, which expect a normal Linux
  # system, run on NixOS anyway. On top of the libraries nix-ld gives them
  # already, these are added, which games made for blind players look
  # for: sound (ALSA, PulseAudio, PipeWire), D-Bus, speech-dispatcher,
  # and a window with graphics (X11, Wayland, OpenGL, Vulkan). The Linux
  # builds of Freight Fate (its alpha and beta snapshots,
  # linux-x64.tar.gz) do not start without ALSA and D-Bus, and without
  # the rest they have no window, no sound and no voice.
  programs.nix-ld.enable = true;
  programs.nix-ld.libraries = options.programs.nix-ld.libraries.default
    ++ map lib.getLib (with pkgs; [
      alsa-lib dbus libpulseaudio pipewire speechd-minimal
      libx11 libxext libxcursor libxi libxrandr libxfixes libxscrnsaver
      libxinerama libxrender libxcb libxkbcommon libdecor wayland
      libGL vulkan-loader libdrm libgbm
    ]);

  # ===== Wine =====

  # Linda reads Windows programs in Wine by itself (its own Wine bridge,
  # since December 2026), so Wine Access is no longer part of Sona.

  # Programs' helper folders in /run/current-system/sw/libexec. Added for
  # Wine Access once; kept, as other programs' helpers are found there now.
  environment.pathsToLink = [ "/libexec" ];

  # ===== Virtual machines =====

  # Sona Virtual Machines, when it is installed (Sona Manager, All
  # Software, or "sona add sona-virtual-machines"). Its machines run in
  # the person's own libvirt session (qemu:///session), which the program
  # starts itself, with the QEMU, libvirt, UEFI firmware (Secure Boot
  # with Microsoft's keys too) and TPM emulator it brings. So no system
  # service and no group are needed, and no password is asked. What it
  # cannot bring: the helper that lets a person hand a USB device to a
  # machine (spice-client-glib-usb-acl-helper, a setuid program in
  # /run/wrappers/bin). Removing the program takes that away again.
  virtualisation.spiceUSBRedirection.enable = lib.mkIf (have "sona-virtual-machines") true;

  # ===== Virtual Cables =====

  # The background services that keep each virtual cable running
  # (virtual-cable@, virtual-cable-listen@ and virtual-cable-feed@).
  systemd.packages = lib.optional (have "virtual-cables") virtual-cables;

  # ===== Programs =====

  # Allow programs that are free to use but not open source, like TeamTalk,
  # Brave, Steam and Claude Code.
  nixpkgs.config.allowUnfree = true;

  # Sona's own parts that are offered ready-built (ready-built.nix): the
  # ones NixOS's store does not have, that take time to build, and that we
  # may pass on. Left out on purpose: TeamTalk, RS Games and the Windows XP
  # look, which are not ours to hand out. Each computer goes on making
  # those from their makers' own downloads.
  sona.readyBuilt = [
    sona-linda
    openevv-speechd
    rhvoice-english
    fenrir
    barnard
    sona-barnard
    sona-chat-engine
    virtual-cables
    postroom-mail
    sona-media-center-app
    sona-magnifier
    audiovault-desktop
    talking-maps-app
    sona-jukebox-app
    sona-studio-app
    steam-audio
    sona-mud-app
    # (Carol's programs are left out until she has given them a license;
    # see carol/LICENSE-PENDING.txt. They are quick to make on each
    # computer.)
    open-world-game
    space-battles-game
    tuxtype-accessible
    sona-dictate
    sona-reader
    sona-assist
    codex-acp.bare
    pkgs.sona-station
    pkgs.sona-sonobus
    sonaXkb
  ];

  environment.systemPackages = [
    # "How Sona works underneath" (HOW-SONA-WORKS.txt), for the curious:
    # /run/current-system/sw/share/doc/sona/how-sona-works.txt
    (pkgs.writeTextDir "share/doc/sona/how-sona-works.txt" (builtins.readFile ./HOW-SONA-WORKS.txt))
    # Linda, from its own flake (sona-linda above).
    sona-linda
    # eSpeak NG's own commands, espeak and espeak-ng. Programs that speak by
    # running "espeak" need them: RetroArch's menu reading (accessibility
    # on) was silent without (December 21, 2026).
    pkgs.espeak-ng
  ]
  # Wine and winetricks.
  ++ lib.optionals (have "wine") [ wine pkgs.winetricks ]
  # Virtual Cables.
  ++ lib.optional (have "virtual-cables") virtual-cables
  # TeamTalk 5, from BearWare's official Linux download (teamtalk.nix).
  ++ lib.optional (have "teamtalk") teamtalk
  # RS Games, accessible online games, from its official Linux build
  # (rsgames.nix).
  ++ lib.optional (have "rs-games") rsgames
  # Elten, the EltenLink client: not installed unless added (elten.nix).
  ++ lib.optional (have "elten") elten
  # Tux Typing (talking): Tux4Kids' typing game for children, made to
  # speak through Speech Dispatcher (tuxtype-accessible.nix).
  ++ lib.optional (have "tux-typing") tuxtype-accessible
  # BrailleBlaster, APH's braille transcription program, from its official
  # Linux build (brailleblaster.nix). Offered, not installed by default.
  ++ lib.optional (have "brailleblaster") brailleblaster
  # Google Voice in a window of its own (google-voice.nix). Offered, not
  # installed by default.
  ++ lib.optional (have "google-voice") google-voice
  # Sona Magnifier: full screen or a lens, color filters, following the
  # focus, reading highlighted text aloud. Waits for Super+Alt+M; nothing
  # runs until then (the desktop's key starts it).
  ++ lib.optional (have "magnifier") sona-magnifier
  # Sona Virtual Machines: QEMU and KVM machines in a window made for
  # screen readers (offered, not installed by default).
  ++ lib.optional (have "sona-virtual-machines") sona-virtual-machines
  # iPhone and iPad tools: idevicepair (pairing) and ifuse (the phone's
  # files).
  ++ lib.optionals (have "iphone") [ pkgs.libimobiledevice pkgs.ifuse ]
  # Dictation: Alt+Shift+D, talk, Alt+Shift+D again (dictate.nix).
  ++ lib.optional (have "dictation") sona-dictate
  ++ [ sona-reader ]
  ++ lib.optional (have "orca") pkgs.orca
  # Cthulhu: not installed unless someone adds it (Installed Programs).
  ++ lib.optional (have "cthulhu") cthulhu
  ++ [
    # Sona Assist: ask a trusted helper to connect and fix this computer,
    # even when the screen reader isn't talking (assist.nix).
    sona-assist
  ]
  # Programs that come with Sona and that their person can remove
  # (sona-programs.nix; Sona Manager, or "sona remove NAME").
  # Sona Media Center: radio, podcasts, music, audiobooks and CDs in one
  # window, laid out like Sona Manager (the sona-media-center folder).
  # Its sona-radio command still works. Its TeamTalk Bot page runs
  # sona-teamtalk-bot (teamtalk-bot/package.nix), when installed.
  ++ lib.optional (have "media-center") sona-media-center-app
  ++ lib.optional (have "audiovault-desktop") audiovault-desktop
  ++ lib.optional (have "sona-teamtalk-bot") sona-teamtalk-bot
  # Talking Maps: weather, maps, nearby places, directions, and alerts for
  # rain, sunny days, severe weather and traffic (the talking-maps folder).
  ++ lib.optional (have "talking-maps") talking-maps-app
  # Sona Jukebox: every computer at home plays the same queue together
  # (the sona-jukebox folder).
  ++ lib.optional (have "jukebox") sona-jukebox-app
  # Sona Studio: copy a loop, go to a bar, paste; songs from loops that
  # follow the song's tempo and key (the sona-studio folder).
  ++ lib.optional (have "sona-studio") sona-studio-app
  # Sona MUD: native Linux accessible MUD/MOO client with Steam Audio 3D HRTF
  # and MUSHclient / MUSH-Z soundpack support (the sona-mud folder).
  ++ lib.optional (have "sona-mud") sona-mud-app
  # Josh's audio game: Open World (removable).
  ++ lib.optional (have "open-world") open-world-game
  # Chase's audio space combat game, Space Battles.
  ++ lib.optional (have "space-battles") space-battles-game
  # Carol's programs (the carol folder): Purple Desserts
  # in Games, Story Shelf in Office (removable).
  ++ lib.optional (have "storyshelf") storyshelf-app
  ++ lib.optional (have "purple-desserts") purple-desserts-game
  # Opening a Windows program in the file manager runs it with Wine.
  ++ lib.optional (have "wine") wine-open
  # Cloud storage (Google Drive, OneDrive, Dropbox...) for Sona Manager's
  # Cloud Storage category.
  ++ lib.optional (have "cloud-storage") pkgs.rclone
  # Sona Chat, Mumble voice chat in a window (barnard-window.nix, with
  # its engine, sona-chat-engine.nix, from Chase's sona-chat).
  ++ lib.optional (have "barnard") sona-barnard
  # Barnard in the terminal (barnard.nix, the same code), with barnard-ui
  # and sona-voice-chat: optional since December 23, 2026, for the console
  # and SSH (Fenrir, Speakup) and for scripts. Sona Chat does not need it.
  ++ lib.optional (have "barnard-terminal") barnard
  ++ [
    # Fenrir, the console screen reader (fenrir.nix); it runs as a service
    # set up further up.
    fenrir
    # start-sona: starts the desktop from a text console.
    start-sona
  ]
  # Postroom, the email program made for screen readers (postroom.nix).
  ++ lib.optional (have "postroom") postroom-mail
  ++ lib.optionals (on.bluetooth && have "bluetooth-pairing") [
    # Sona Bluetooth Pairing (see Bluetooth above): sona-bt-pair,
    # sona-bt-pair-now, and its window with "Your phone on this computer".
    sona-bt-pair-app
    # Its window in the Main Menu, opened at "Your phone on this computer".
    (pkgs.makeDesktopItem {
      name = "sona-bt-pair";
      desktopName = "Your Phone on This Computer";
      genericName = "Bluetooth pairing and phone link";
      comment = "Pair a Bluetooth device, or see, hear and control your iPhone or Android phone here";
      exec = "${sona-bt-pair-app}/bin/sona-bt-pair --window --phone";
      icon = "phone";
      categories = [ "Utility" ];
    })
  ]
  # Web browser.
  ++ lib.optional (have "brave") pkgs.brave
  # Thunderbird, another email program (Postroom and Evolution are the
  # others).
  ++ lib.optional (have "thunderbird") pkgs.thunderbird
  # Spotify.
  ++ lib.optional (have "spotify") pkgs.spotify
  # Terminal tools, and Terminator, the terminal itself.
  ++ lib.optional (have "terminal") pkgs.terminator
  ++ lib.optionals (have "developer-tools") [ pkgs.git pkgs.vim ]
  ++ (with pkgs; [
    zsh-completions
    nano
    wget
    curl
    rsync
    screen
    socat
    w3m
    _7zz
    unzip
    unrar
    cabextract
    # More kinds of archive for the archive manager (Xarchiver), which uses
    # whichever of these it finds: zip makes .zip files (unzip only opens
    # them), and the rest open and make less common kinds.
    zip
    lzip
    lzop
    lz4
    lhasa
    arj
    brotli
    yt-dlp
    sox
    magic-wormhole
    # Storm Dragon's Magic Wormhole window, from I38.
    (callPackage ./magic-wormhole-window.nix { })
    # More of Storm Dragon's I38 programs: Notes, Password Manager,
    # Reminders, AI Assistant, Create Desktop Shortcut and Record Sound as
    # Video (i38-tools.nix).
    (callPackage ./i38-tools.nix { })
    # Storm Dragon's Clipboard History (Super+V) and Game Controller
    # Battery, from I38; both off at login until switched on
    # (i38-background.nix).
    (callPackage ./i38-background.nix { })
    # Storm Dragon's Read Screen Text (OCR), from I38: Super+O and
    # Super+Shift+O (i38-ocr.nix).
    (callPackage ./i38-ocr.nix { })
    translate-shell
    xdotool
    python3
  ])
  # Sound and media.
  ++ lib.optional (have "vlc") pkgs.vlc
  ++ [ pkgs.pavucontrol ]
  # The on-screen keyboard.
  ++ lib.optional (have "onboard") pkgs.onboard
  # The GitHub command line, and AI coding helpers for the terminal:
  # Claude Code (claude), OpenAI's Codex (codex) and Google's Antigravity
  # (agy). Claude Code and Codex read their replies aloud (sona-tools.nix).
  # Antigravity's graphical editor isn't usable with a screen reader, so
  # it's the terminal version. All three also have windows of Sona's
  # own, the Claude Code Window (sona-claude), the Codex Window
  # (sona-codex) and the Antigravity Window (sona-antigravity), in
  # sona-tools.nix, which run these same claude, codex and agy programs.
  # And CodeRabbit's command line (coderabbit), which reviews changes
  # before they go up and reads CodeRabbit's findings on a pull request
  # (coderabbit/package.nix).
  ++ lib.optionals (have "developer-tools") [ pkgs.gh ]
  ++ lib.optional (have "claude-code") pkgs.claude-code
  # (bubblewrap: Codex keeps the commands it runs in a sandbox with it, and
  # complains at each start when it isn't there.)
  ++ lib.optionals (have "codex") [ codex pkgs.bubblewrap ]
  ++ lib.optional (have "antigravity") pkgs.antigravity-cli
  # The helpers behind the Gemini, GPT and Grok Windows (sona-gemini,
  # sona-gpt and sona-grok, in sona-tools.nix), each with its catalog entry:
  # Google's Gemini CLI; codex-acp, which lets the GPT Window drive OpenAI's
  # Codex (the same one as above); and OpenCode, which the Grok Window
  # runs with xAI's models only. They are offered in Sona Manager, not
  # installed by themselves: each needs an account or a key that costs
  # money. Gemini CLI is marked for removal in nixpkgs (since June 2026
  # Google serves personal accounts only in Antigravity): when it is gone,
  # the Gemini Window says it is not installed, and the system still builds.
  ++ lib.optional (have "gemini-cli" && pkgs ? gemini-cli
                   && (builtins.tryEval pkgs.gemini-cli.outPath).success) pkgs.gemini-cli
  ++ lib.optional (have "gpt-window") codex-acp
  ++ lib.optional (have "grok-window") pkgs.opencode
  ++ lib.optionals (have "developer-tools") [ coderabbit ]
  ++ [
    # Headset settings (battery, sidetone).
    pkgs.headsetcontrol
  ]
  # Game tools.
  ++ lib.optionals (have "steam") [ pkgs.mangohud pkgs.umu-launcher ];

  # The offline Sona Manual (HTML pages built from README.txt) at
  # /etc/sona/manual, the plain-text source at /etc/sona/README.txt, and
  # how Sona Assist works at /etc/sona/sona-assist.txt.
  environment.etc."sona/manual".source = pkgs.runCommand "sona-manual"
    { nativeBuildInputs = [ pkgs.python3 ]; }
    ''
      python3 -I ${./website/make-manual.py} --offline \
        --style ${./website/how-sona-works.html} ${./README.txt} $out
    '';
  environment.etc."sona/README.txt".source = ./README.txt;
  environment.etc."sona/WHATS-NEW.txt".source = ./WHATS-NEW.txt;
  # The rules every AI helper on a Sona computer follows (Claude Code,
  # Codex, Gemini, Antigravity): how not to break the screen reader, and how
  # to fix it. Claude Code reads /etc/claude-code/CLAUDE.md by itself; for
  # the others, home.nix puts the same text into their own rules files.
  environment.etc."sona/ai-rules.md".source = ./ai-rules/on-a-sona-computer.md;
  environment.etc."claude-code/CLAUDE.md".source = ./ai-rules/on-a-sona-computer.md;
  environment.etc."sona/sona-assist.txt".source = ./assist/README.txt;

  # Turns on flakes, the way this setup is organized.
  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  # A download that died (the Wi-Fi dropped for a moment, a server hung)
  # is begun again after one silent minute. Nix would wait for five: an
  # update stood still that long for one file of 36 KB. (Measured on
  # December 25, 2026: with 25 downloads at once on a line of 3 megabits,
  # none was taken for dead by mistake.)
  nix.settings.stalled-download-timeout = lib.mkDefault 60;

  # ===== More programs and services =====

  systemd.tmpfiles.rules = lib.mkMerge [
    # Wine looks for its Mono and Gecko installers in /usr/share/wine, so a
    # new Windows folder gets them at once, with no download and no window
    # to answer. One link per folder, so an update replaces both.
    (lib.mkIf (have "wine") [
      "d /usr/share/wine 0755 root root -"
      "L+ /usr/share/wine/mono - - - - ${wine-addons}/mono"
      "L+ /usr/share/wine/gecko - - - - ${wine-addons}/gecko"
    ])
    # The Claude desktop app is no longer part of Sona (December 2026: it
    # was unstable). While it was, Sona made /opt/claude-desktop with two
    # links into the app, because the app wrote that location into its
    # "open at login" entry. Left behind, the links would go on starting
    # the old app at login for a while, until its files were cleaned away,
    # and then lead nowhere. These take away what Sona put there: the two
    # links, and the folder if nothing else is in it. Anything of yours is
    # left alone, the app's own settings in your home folder too. (Tried
    # on a scratch folder: with something else in the folder, the folder
    # and that file stay, and systemd writes one line in its log about
    # it; on a computer that never had the folder nothing happens.)
    [
      "r /opt/claude-desktop/claude-desktop"
      "r /opt/claude-desktop/resources"
      "r /opt/claude-desktop"
    ]
    # VMware Workstation left Sona on 2026-12-20. Its guest tools discs,
    # which Sona Manager downloaded for it, are taken away with it: only
    # VMware used them, and together they could be 560 MB.
    [ "R /var/lib/sona/vmware-tools" ]
  ];

  # Usually the newest Linux kernel (linuxPackages_latest), not the
  # long-term one: newer kernels support newer hardware (Wi-Fi, Bluetooth,
  # graphics). A computer can go back to the long-term kernel with the
  # Settings tab or "boot.kernelPackages = lib.mkForce pkgs.linuxPackages;".
  #
  # HELD ON 7.3 since 2026-12-24. With kernel 7.4, a laptop with Realtek's
  # RTL8922AE Wi-Fi (rtw89_8922ae, an HP OmniBook 5) joined the network
  # and got an address, but no name lookup worked: no internet. Back on
  # 7.3.9 it worked at once; nothing else for the network had changed.
  # Go back to linuxPackages_latest once a 7.4 release fixes it, tested
  # on such a laptop. When nixpkgs drops 7.3 (it stops being looked
  # after), this line fails to build on purpose, so that someone decides.
  # (The test machine in flake.nix, "As on a Sona", follows this line.)
  boot.kernelPackages = pkgs.linuxPackages_7_3;

  # Steam, with the extra parts games need.
  programs.steam.enable = have "steam";
  # GameMode, which speeds the computer up while a game runs.
  programs.gamemode.enable = have "steam";

  # SSH, so you can log in to this computer from another one.
  services.openssh.enable = on.ssh;

  # Sona Assist's own login service, also with SSH switched off
  # (assist-login.nix).
  sona.assistLogin.sshOff = !on.ssh;

  # Lets headsetcontrol talk to your headset without root.
  services.udev.packages = [ pkgs.headsetcontrol ];

  # Syncthing, which keeps folders in sync with your other devices. It runs
  # as the person who logs in automatically, with its settings in
  # ~/.local/state/syncthing. Open it from the menu (Syncthing Web UI).
  # It needs someone to run as, so it stays off when nobody logs in
  # automatically.
  services.syncthing = let user = config.services.displayManager.autoLogin.user; in lib.mkIf (user != null) {
    enable = on.syncthing;
    inherit user;
    # Lets other devices on your network find and sync with this one.
    openDefaultPorts = true;
    dataDir = "/home/${user}";
    configDir = "/home/${user}/.local/state/syncthing";
  };
  # Syncthing's web page has no password, and it can see and share the
  # whole home folder. Only its own person (and root) may open it: other
  # accounts on this computer get "connection refused". The menu's
  # Syncthing Web UI keeps working, as it opens the page as that person.
  networking.firewall.extraCommands = lib.mkIf syncthingGuiOwnOnly ''
    ${syncthingGuiRulesOff}
    ip46tables -N sona-syncthing-gui
    ip46tables -A sona-syncthing-gui -m owner --uid-owner ${config.services.syncthing.user} -j RETURN
    ip46tables -A sona-syncthing-gui -m owner --uid-owner 0 -j RETURN
    ip46tables -A sona-syncthing-gui -p tcp -j REJECT --reject-with tcp-reset
    ip46tables -A OUTPUT -o lo -p tcp --dport ${syncthingGuiPort} -j sona-syncthing-gui
  '';
  networking.firewall.extraStopCommands = lib.mkIf syncthingGuiOwnOnly syncthingGuiRulesOff;

  # ===== Keeping NixOS tidy =====

  # Stores identical files only once, which saves disk space.
  nix.settings.auto-optimise-store = true;
  # Scheduled cleaning. Once a day a timer runs "sona clean-scheduled",
  # which cleans when it is due. Unless it was changed in Sona Manager
  # (Disk Space, Scheduled cleaning) that is once a week: keep the current
  # system version and the two before it (for Undo and the boot menu), the
  # last one with the Sona from before this one and the one the computer was
  # started with, delete the older ones, then delete anything nothing uses
  # any more. Other old versions (per-person installs, desktop settings) go
  # after 30 days.
  # Each person's trash and cache have their own timer (home.nix).
  systemd.services.sona-clean = {
    description = "Sona's scheduled cleaning";
    # It waits for an update that is at work, so that one must not start it
    # again and wait for it (sona-tools.nix, the update services).
    restartIfChanged = false;
    path = [ config.nix.package config.systemd.package ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "/run/current-system/sw/bin/sona clean-scheduled";
    };
  };
  systemd.timers.sona-clean = {
    description = "Sona's scheduled cleaning, checked once a day";
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnCalendar = "daily";
      # If the computer was off at the time, do it after it starts.
      Persistent = true;
      RandomizedDelaySec = "1h";
    };
  };
}

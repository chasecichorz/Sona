# login-screen.nix: Sona's talking login screen (sona-tools/sona-login).
#
# LightDM is what starts the desktop, with or without automatic login.
# Its login screen (its "greeter") is Sona's own: it says "Sona login",
# asks for the password out loud, says "star" for each letter of it, says
# when a password is wrong, and has keys for help, shutting down and
# restarting. So when automatic login is off (Sona Manager, Accounts,
# Automatic login), and after a log out, the computer waits at a screen
# that talks, and nobody needs to know how to start a screen reader.
#
# Before December 2026 the login screen didn't talk, so with automatic
# login off the computer started at the text console instead, where
# Fenrir reads the login, and "start-sona" started the desktop. That is
# still there for whoever wants it: sona.textConsoleLogin (below).

{ config, lib, pkgs, ... }:

let
  dm = config.services.displayManager;
  # The person whose sound server the login screen speaks through: the one
  # who logs in automatically, or did before that was turned off (Sona
  # Manager only turns "enable" off and keeps the name). sona.nix keeps
  # their sound server running from the start of the computer ("linger").
  person = dm.autoLogin.user;
  lightdm = config.services.xserver.displayManager.lightdm.enable;

  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
  speechd = config.services.speechd.package;

  sona-login = pkgs.stdenv.mkDerivation {
    pname = "sona-login";
    version = "2026.12.24";
    src = ./sona-tools/sona-login;
    dontUnpack = true;
    dontBuild = true;
    nativeBuildInputs = [ pkgs.gobject-introspection pkgs.wrapGAppsHook3 ];
    buildInputs = [ pkgs.gtk3 python pkgs.lightdm ];
    installPhase = ''
      install -Dm755 $src $out/bin/sona-login
    '';
    preFixup = ''
      # Speech Dispatcher's own Python library, to talk to it.
      gappsWrapperArgs+=(--prefix PYTHONPATH : "${speechd}/${python.sitePackages}")
      # systemctl: whether its voice helper is still starting, and to let go
      # of the sound card when the helper takes over (sona-tools/sona-login).
      gappsWrapperArgs+=(--prefix PATH : "${lib.makeBinPath [ pkgs.systemd ]}")
    '';
  };

  # The login screen speaks through the person's sound server, which runs
  # from the start of the computer ("linger"). A sound server keeps the
  # sound card while it runs, so when someone else logged in, their own
  # sound server found no card and played into a dummy output: their screen
  # reader started, and nothing was heard (December 16, 2026). So LightDM
  # runs this, as root, when a desktop starts ("setup") and when it ends
  # ("cleanup"): for anyone but the person, the person's sound server and
  # the login screen's voice stop first, and start again after the log out,
  # once the leaving person's sound server has let go of the card. While
  # someone else is logged in, Fenrir on the text consoles, which speaks
  # through the person's sound server too, is silent.
  handOver = step: pkgs.writeShellScript "sona-login-${step}" ''
    PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.procps pkgs.util-linux pkgs.systemd ]}
    person=${lib.escapeShellArg person}
    [ -n "''${USER:-}" ] && [ "$USER" != "$person" ] || exit 0
    uid=$(id -u "$person") || exit 0
    theirs() {
      runuser -u "$person" -- env XDG_RUNTIME_DIR=/run/user/$uid \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus systemctl --user "$@"
    }
    ${if step == "setup" then ''
      echo "sona-login: $USER logs in; the sound card goes to them"
      systemctl stop sona-login-voice.service
      theirs stop pipewire-pulse.socket pipewire.socket \
        pipewire-pulse.service wireplumber.service pipewire.service
    '' else ''
      # LightDM runs this after a wrong password too: then nothing was
      # handed over, and the voice still runs.
      systemctl -q is-active sona-login-voice.service && exit 0
      # Wait (up to 20 seconds) until the leaving person's sound server
      # has let go of the card.
      for _ in $(seq 40); do
        pgrep -u "$USER" -x 'pipewire|wireplumber|pipewire-pulse' >/dev/null || break
        sleep 0.5
      done
      echo "sona-login: $USER logged out; the sound card goes back to the login screen"
      theirs start pipewire.socket pipewire-pulse.socket wireplumber.service
      systemctl start sona-login-voice.service
    ''}
    exit 0
  '';

  # The X server that LightDM starts, for the login screen or for the
  # automatic login, always brings its own screen to the front as it
  # starts (Xorg's xf86OpenConsole). Someone at a text console (Control+Alt+F2
  # to F6) was taken away from it, and what they typed went into the login
  # screen (December 24, 2026). So the X server, just before it starts,
  # waits while one of those text consoles is in front, and starts once the
  # first screen is (Control+Alt+F1), where the login screen then talks.
  # LightDM waits for it as long as that takes. At a normal start of the
  # computer the first screen is in front, and nothing waits. Not during
  # the first-start setup (reset.nix), which has the first screen anyway.
  xWaitsForScreen = pkgs.writeShellScript "X" ''
    front() { ${pkgs.coreutils}/bin/cat /sys/class/tty/tty0/active 2>/dev/null; }
    away() { case "$(front)" in tty[2-6]) return 0 ;; esac; return 1; }
    if [ ! -e /var/lib/sona/first-start ] && away; then
      ${pkgs.util-linux}/bin/logger -t sona-login "someone is at the text console $(front); the login screen starts when the first screen is in front (Control+Alt+F1)"
      while away; do ${pkgs.coreutils}/bin/sleep 0.3; done
      ${pkgs.util-linux}/bin/logger -t sona-login "$(front) is in front now; the login screen starts"
    fi
    exec ${pkgs.xorg.xorgserver.out}/bin/X "$@"
  '';

  # Where Sona notes which settings LightDM read when it started. LightDM
  # reads /etc/lightdm/lightdm.conf only then, and NixOS does not restart
  # it in a rebuild (it would end the desktop someone is working in). So
  # after "sona desktop kde" (or any change to what the login screen
  # starts) LightDM keeps the old settings until it starts again.
  settingsSeen = "/run/sona-login-settings";

  # What, in LightDM's settings, decides which desktop starts and for whom:
  # the session lines, and the names of the desktops it can start. Not the
  # file's own place in the store, which changes with almost every update
  # (the sessions folder holds every desktop's package): only a change here
  # is worth starting LightDM again for.
  loginSummary = pkgs.writeShellScript "sona-login-summary" ''
    PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.gnugrep pkgs.gnused ]}
    # The same order wherever it runs: LightDM's start has no language set,
    # its cleanup has the person's (sona.desktop and sona-first-start.desktop
    # came out the other way round).
    export LC_ALL=C
    conf=/etc/lightdm/lightdm.conf
    grep -hE '^[[:space:]]*(user-session|autologin-session|autologin-user|autologin-user-timeout|greeter-session)[[:space:]]*=' \
      "$conf" /etc/lightdm/lightdm.conf.d/*.conf 2>/dev/null | tr -d ' \t' | sort
    dirs=$(sed -n 's/^[[:space:]]*sessions-directory[[:space:]]*=[[:space:]]*//p' "$conf" | tail -n 1)
    IFS=:
    for d in $dirs; do
      [ -d "$d" ] && ls "$d"
    done | sort -u
  '';

  # What LightDM runs, as root, when a desktop starts ("setup") and ends
  # ("cleanup"): the sound card handed over (handOver, for anyone but the
  # person), and at the end of a desktop:
  #   - The leaving person's graphical session is marked as over, when
  #     they have no other one. The Sona desktop, MATE and i3 mark it as
  #     running (nixos-fake-graphical-session.target) and nothing took the
  #     mark away: on December 25, 2026, KDE started after the Sona desktop
  #     on the same computer, and every startup program in it (Linda too)
  #     started at once, before KDE's screen was there, and fell over.
  #   - LightDM is started again when the desktop it starts changed since it
  #     started (loginSummary), so the next login starts the desktop now
  #     chosen. On December 25, 2026 the Sona desktop ended without Sona's
  #     own Log out after "sona desktop kde", and LightDM started the Sona
  #     desktop that had just been removed: no window manager. (Sona's own
  #     Log out with automatic login starts LightDM again anyway:
  #     sona-session relogin.) Not while what the ended desktop left behind
  #     still holds the screen: KDE's Xwayland kept display :0 that morning,
  #     and the new LightDM could not start at all (no screen, no speech).
  # LightDM runs "cleanup" after a wrong password too; the mark "setup"
  # leaves tells the two apart. Everything here has a time limit: LightDM
  # shows the login screen only once this has finished.
  sessionStep = step: pkgs.writeShellScript "sona-login-session-${step}" ''
    PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.util-linux pkgs.systemd pkgs.procps pkgs.diffutils pkgs.gnugrep pkgs.gnused ]}
    ${lib.optionalString (person != null) "${handOver step} || true"}
    [ -n "''${USER:-}" ] || exit 0
    uid=$(id -u "$USER") || exit 0
    mark=/run/sona-login-session-$uid
    ${if step == "setup" then ''
      : > "$mark"
    '' else ''
      [ -e "$mark" ] || exit 0
      rm -f "$mark"
      # Another desktop of theirs still open (another seat, or one started
      # at a text console with start-sona): leave their session be. The one
      # that just ended may still be listed: it is LightDM's, on this seat.
      # Logins over the network are no desktop.
      seat=''${XDG_SEAT:-seat0}
      still=""
      for s in $(loginctl show-user "$USER" -p Sessions --value 2>/dev/null); do
        info=$(loginctl show-session "$s" -p Type -p State -p Remote -p Service -p Seat -p Class 2>/dev/null)
        field() { printf '%s\n' "$info" | sed -n "s/^$1=//p"; }
        case "$(field Type)" in x11|wayland|tty) ;; *) continue ;; esac
        [ "$(field Remote)" = no ] && [ "$(field Class)" = user ] || continue
        case "$(field State)" in active|online) ;; *) continue ;; esac
        case "$(field Service)" in
          lightdm*) [ "$(field Seat)" = "$seat" ] && continue ;;
        esac
        still=yes
      done
      if [ -z "$still" ] && [ -S "/run/user/$uid/bus" ]; then
        echo "sona-login: $USER's desktop ended; their graphical session is marked as over"
        timeout 20 runuser -u "$USER" -- env XDG_RUNTIME_DIR="/run/user/$uid" \
          DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
          systemctl --user stop nixos-fake-graphical-session.target graphical-session.target \
          || echo "sona-login: the graphical session did not end in time"
      fi
      # LightDM is stopping or starting again already (Sona's Log out, a
      # restart of the computer): nothing more to do.
      [ "$(systemctl is-active display-manager.service)" = active ] || exit 0
      case "$(systemctl is-system-running 2>/dev/null)" in
        stopping) exit 0 ;;
      esac
      seen=$(cat ${settingsSeen} 2>/dev/null || true)
      now=$(${loginSummary} 2>/dev/null || true)
      # (A note from before December 26, 2026 was the file's place in the
      # store: it says nothing about the desktop, so it does not count.)
      case "$seen" in /nix/store/*) exit 0 ;; esac
      [ -n "$seen" ] && [ -n "$now" ] && [ "$seen" != "$now" ] || exit 0
      # KDE's own screen (Xwayland) and window manager end with its
      # services, above; give them a moment.
      for _ in $(seq 40); do
        pgrep -u "$uid" -x 'Xwayland|kwin_wayland|kwin_x11' >/dev/null || break
        sleep 0.5
      done
      if pgrep -u "$uid" -x 'Xwayland|kwin_wayland|kwin_x11' >/dev/null; then
        echo "sona-login: the desktop now chosen starts after a restart: the last one still holds the screen"
        exit 0
      fi
      echo "sona-login: the desktop that starts changed since the login screen started; it starts again"
      diff <(printf '%s\n' "$seen") <(printf '%s\n' "$now") | grep '^[<>]' | head -n 6 | sed 's/^/sona-login:   /' || true
      systemctl --no-block restart display-manager.service || true
    ''}
    exit 0
  '';

  # What LightDM looks in for its login screen: a folder with one entry.
  greeter = pkgs.writeTextDir "sona-login.desktop" ''
    [Desktop Entry]
    Name=Sona login
    Comment=Sona's talking login screen
    Exec=${sona-login}/bin/sona-login greeter
    Type=Application
  '';
in
{
  options.sona.textConsoleLogin = lib.mkOption {
    type = lib.types.bool;
    default = false;
    description = ''
      With automatic login off, start at the text console, where Fenrir
      reads the login, instead of Sona's talking login screen. After
      logging in there, "start-sona" starts the desktop. (This is how Sona
      worked before December 2026.) Takes effect at the next start of the
      computer.
    '';
  };

  config = lib.mkMerge [
    {
      # How this computer logs in, for sona-session and Sona Manager:
      # automatic, talking (Sona's login screen) or console.
      environment.etc."sona/login".text =
        if !lightdm then "console"
        else if dm.autoLogin.enable then "automatic"
        else "talking";
      environment.systemPackages = [ sona-login ];
      sona.readyBuilt = [ sona-login ];
    }
    (lib.mkIf lightdm {
      services.xserver.displayManager.lightdm.greeter = {
        package = greeter;
        name = "sona-login";
      };
      services.xserver.displayManager.lightdm.greeters.gtk.enable = false;
      # Not while someone is at another text console (xWaitsForScreen above).
      # (NixOS names its X server here itself; this runs it after the wait.)
      services.xserver.displayManager.xserverBin = lib.mkForce "${xWaitsForScreen}";
      # The desktop the login screen starts: Sona's.
      services.xserver.displayManager.lightdm.extraSeatDefaults =
        lib.optionalString (dm.defaultSession != null) "user-session = ${dm.defaultSession}\n"
        # The sound card handed over, the end of a desktop (sessionStep).
        + ''
          session-setup-script = ${sessionStep "setup"}
          session-cleanup-script = ${sessionStep "cleanup"}
        '';

      # What LightDM starts, as it read it when it started (settingsSeen).
      systemd.services.display-manager.preStart = lib.mkAfter ''
        ${loginSummary} > ${settingsSeen} || true
      '';

      # The login screen's voice (see "Its voice" in sona-tools/sona-login).
      # Only the lightdm account (the login screen) and the person can open
      # the folder its door is in.
      systemd.tmpfiles.rules = lib.mkIf (person != null) [
        "d /run/sona-login 2750 ${person} lightdm -"
      ];
      systemd.services.sona-login-voice = lib.mkIf (person != null) {
        description = "The voice of Sona's login screen";
        wantedBy = [ "display-manager.service" ];
        after = [ "systemd-tmpfiles-setup.service" "user.slice" ];
        path = [ speechd pkgs.pulseaudio "/run/current-system/sw" ];
        serviceConfig = {
          User = person;
          # Its own Speech Dispatcher, apart from the one in the person's
          # desktop, which lives in /run/user/NUMBER.
          RuntimeDirectory = "sona-login-voice";
          Environment = [ "XDG_RUNTIME_DIR=/run/sona-login-voice" ];
          ExecStart = pkgs.writeShellScript "sona-login-voice" ''
            # The person's sound server (it runs from the start of the
            # computer, see "linger" in sona.nix): where Fenrir speaks too.
            export PULSE_SERVER="unix:/run/user/$(id -u)/pulse/native"
            exec ${sona-login}/bin/sona-login voice
          '';
          Restart = "always";
          RestartSec = 2;
          UMask = "0077";
        };
      };
    })
  ];
}

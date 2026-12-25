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

  # Where Sona notes which settings LightDM read when it started. LightDM
  # reads /etc/lightdm/lightdm.conf only then, and NixOS does not restart
  # it in a rebuild (it would end the desktop someone is working in). So
  # after "sona desktop kde" (or any change to what the login screen
  # starts) LightDM keeps the old settings until it starts again.
  settingsSeen = "/run/sona-login-settings";

  # What LightDM runs, as root, when a desktop starts ("setup") and ends
  # ("cleanup"): the sound card handed over (handOver, for anyone but the
  # person), and at the end of a desktop:
  #   - The leaving person's graphical session is marked as over, when
  #     they have no other one. The Sona desktop, MATE and i3 mark it as
  #     running (nixos-fake-graphical-session.target) and nothing took the
  #     mark away: on December 25, 2026, KDE started after the Sona desktop
  #     on the same computer, and every startup program in it (Linda too)
  #     started at once, before KDE's screen was there, and fell over.
  #   - LightDM is started again when its settings changed since it
  #     started, so the next login starts the desktop now chosen. On
  #     December 25, 2026 the Sona desktop ended without Sona's own Log out
  #     after "sona desktop kde", and LightDM started the Sona desktop that
  #     had just been removed: no window manager. (Sona's own Log out with
  #     automatic login starts LightDM again anyway: sona-session relogin.)
  # LightDM runs "cleanup" after a wrong password too; the mark "setup"
  # leaves tells the two apart.
  sessionStep = step: pkgs.writeShellScript "sona-login-session-${step}" ''
    PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.util-linux pkgs.systemd ]}
    ${lib.optionalString (person != null) "${handOver step} || true"}
    [ -n "''${USER:-}" ] || exit 0
    uid=$(id -u "$USER") || exit 0
    mark=/run/sona-login-session-$uid
    ${if step == "setup" then ''
      : > "$mark"
    '' else ''
      [ -e "$mark" ] || exit 0
      rm -f "$mark"
      # Another desktop of theirs still open (a second seat): leave it be.
      # The one that just ended can still be listed; it is the one on this
      # display (LightDM gives the script the display; a Wayland desktop
      # has none).
      still=""
      for s in $(loginctl show-user "$USER" -p Sessions --value 2>/dev/null); do
        case "$(loginctl show-session "$s" -p Type --value 2>/dev/null)" in
          x11|wayland) ;;
          *) continue ;;
        esac
        [ "$(loginctl show-session "$s" -p Display --value 2>/dev/null)" = "''${DISPLAY:-}" ] && continue
        leader=$(loginctl show-session "$s" -p Leader --value 2>/dev/null)
        [ -n "$leader" ] && [ -e "/proc/$leader" ] || continue
        case "$(loginctl show-session "$s" -p State --value 2>/dev/null)" in
          active|online) still=yes ;;
        esac
      done
      if [ -z "$still" ] && [ -S "/run/user/$uid/bus" ]; then
        echo "sona-login: $USER's desktop ended; their graphical session is marked as over"
        runuser -u "$USER" -- env XDG_RUNTIME_DIR="/run/user/$uid"           DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus"           systemctl --user stop nixos-fake-graphical-session.target graphical-session.target || true
      fi
      # LightDM is stopping or starting again already (Sona's Log out, a
      # restart of the computer): nothing more to do.
      [ "$(systemctl is-active display-manager.service)" = active ] || exit 0
      case "$(systemctl is-system-running 2>/dev/null)" in
        stopping) exit 0 ;;
      esac
      seen=$(cat ${settingsSeen} 2>/dev/null || true)
      now=$(readlink -f /etc/lightdm/lightdm.conf 2>/dev/null || true)
      if [ -n "$seen" ] && [ -n "$now" ] && [ "$seen" != "$now" ]; then
        echo "sona-login: the login screen's settings changed since it started; it starts again with the new ones"
        systemctl --no-block restart display-manager.service || true
      fi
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
      # The desktop the login screen starts: Sona's.
      services.xserver.displayManager.lightdm.extraSeatDefaults =
        lib.optionalString (dm.defaultSession != null) "user-session = ${dm.defaultSession}\n"
        # The sound card handed over, the end of a desktop (sessionStep).
        + ''
          session-setup-script = ${sessionStep "setup"}
          session-cleanup-script = ${sessionStep "cleanup"}
        '';

      # Which settings LightDM read when it started (settingsSeen).
      systemd.services.display-manager.preStart = lib.mkAfter ''
        ${pkgs.coreutils}/bin/readlink -f /etc/lightdm/lightdm.conf > ${settingsSeen} || true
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

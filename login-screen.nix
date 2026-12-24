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

  # The X server that LightDM starts for the login screen (or for the
  # automatic login) always brings its own screen to the front, and
  # LightDM does too: someone at a text console (Control+Alt+F2 to F6) was
  # taken away from it, and what they typed went into the login screen
  # (December 24, 2026). So while the screen in front is a text console
  # with someone at it (a login prompt, a login or a shell on it), LightDM
  # waits, and starts once they come back to the first screen
  # (Control+Alt+F1), where the login screen then talks. At a normal start
  # of the computer the first screen is in front, and nothing waits.
  waitForScreen = pkgs.writeShellScript "sona-login-wait-for-screen" ''
    PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.procps ]}
    front() { cat /sys/class/tty/tty0/active 2>/dev/null; }
    # A text console other than the first, with someone at it.
    away() {
      case "$1" in tty[2-9]|tty[1-9][0-9]) ;; *) return 1 ;; esac
      [ -n "$(ps -t "$1" -o pid= 2>/dev/null)" ]
    }
    vt=$(front)
    away "$vt" || exit 0
    echo "sona-login: someone is at the text console $vt; the login screen starts when they come back to the first screen (Control+Alt+F1)"
    while vt=$(front); away "$vt"; do
      sleep 0.5
    done
    echo "sona-login: $vt is in front now; the login screen starts"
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
      # Not while someone is at another text console (waitForScreen above).
      # It waits for them as long as it takes.
      systemd.services.display-manager = {
        preStart = lib.mkAfter "${waitForScreen}";
        serviceConfig.TimeoutStartSec = "infinity";
      };
      # The desktop the login screen starts: Sona's.
      services.xserver.displayManager.lightdm.extraSeatDefaults =
        lib.optionalString (dm.defaultSession != null) "user-session = ${dm.defaultSession}\n"
        # Someone else logging in gets the sound card (see handOver below).
        + lib.optionalString (person != null) ''
          session-setup-script = ${handOver "setup"}
          session-cleanup-script = ${handOver "cleanup"}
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

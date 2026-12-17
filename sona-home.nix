# sona-home.nix: home settings for a Sona user (the live ISO's user, and
# later anyone who installs Sona). Chase's own account doesn't use this.

{ pkgs, lib, ... }:

{
  # The Sona Manual on the desktop: opens the local offline HTML pages
  # (/etc/sona/manual/index.html) in the web browser.
  home.file."Desktop/Sona Manual.desktop" = {
    executable = true;
    text = ''
      [Desktop Entry]
      Type=Application
      Name=Sona Manual
      Comment=Read the Sona Manual offline in your web browser
      Exec=sona manual
      Icon=help-contents
      Terminal=false
      Categories=Documentation;
    '';
  };
  # What's new in Sona, newest first. Each update that brings something new
  # adds to WHATS-NEW.txt, so this file on the desktop grows with it.
  home.file."Desktop/What's new in Sona.txt".source = ./WHATS-NEW.txt;

  # Linda's starting settings: the openevv voice, and Linda Remote set up
  # for support: server sonalinux.com, a key Sona Manager makes new each time you ask for help, as the one being
  # helped (follower). It only connects when the user asks for help (Sona
  # Manager, Get Help, which switches on "connect when Linda starts" and
  # restarts Linda). The server's certificate is trusted in advance, so
  # there's no question about it.
  #
  # Linda writes to this file itself, so it is copied in once, the first
  # time, and after that left alone. If a speech speed was chosen on the
  # install disc (/etc/nixos/sona-speech-rate.json), apply it to the fresh
  # Linda and Speech Dispatcher settings without ever touching an existing
  # user's saved settings.
  home.activation.lindaSettings = ''
    if [ ! -e "$HOME/.config/linda/nvda.ini" ]; then
      mkdir -p "$HOME/.config/linda"
      install -m 600 ${./linda/nvda.ini} "$HOME/.config/linda/nvda.ini"
      if [ -f /etc/nixos/sona-speech-rate.json ]; then
        ${pkgs.python3}/bin/python3 -I - "$HOME" /etc/nixos/sona-speech-rate.json /etc/speech-dispatcher/speechd.conf <<'EOF' || true
    import json, os, re, sys
    home, rate_file, sys_speechd = sys.argv[1], sys.argv[2], sys.argv[3]
    try:
        data = json.load(open(rate_file))
        linda_rate = int(data["linda_rate"])
        speechd_rate = int(data["speechd_rate"])
    except (OSError, ValueError, KeyError, TypeError):
        sys.exit(0)
    if not (10 <= linda_rate <= 100 and -100 <= speechd_rate <= 100):
        sys.exit(0)

    # Apply to the freshly copied Linda nvda.ini (under openevv and espeak).
    ini_path = os.path.join(home, ".config", "linda", "nvda.ini")
    if os.path.isfile(ini_path):
        lines = open(ini_path, newline="").read().splitlines()
        section = []
        out = []
        for line in lines:
            m = re.match(r"^\s*(\[+)([^\]]+)(\]+)\s*$", line)
            if m and len(m.group(1)) == len(m.group(3)):
                depth = len(m.group(1))
                section = section[:depth - 1] + [m.group(2).strip()]
                out.append(line)
                continue
            if section in (["speech", "openevv"], ["speech", "espeak"]) and re.match(r"^\s*rate\s*=", line):
                indent = line[:len(line) - len(line.lstrip())]
                out.append(f"{indent}rate = {linda_rate}")
            else:
                out.append(line)
        fd = os.open(ini_path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", newline="") as f:
            f.write("\r\n".join(out) + "\r\n")
        os.replace(ini_path + ".tmp", ini_path)

    # Apply to Speech Dispatcher if the user has no personal settings yet.
    choices_path = os.path.join(home, ".config", "sona", "speechd.json")
    user_conf = os.path.join(home, ".config", "speech-dispatcher", "speechd.conf")
    if not os.path.exists(choices_path) and not os.path.exists(user_conf):
        os.makedirs(os.path.dirname(choices_path), exist_ok=True)
        with open(choices_path, "w") as f:
            json.dump({"DefaultRate": str(speechd_rate)}, f, indent=2)
            f.write("\n")
        if os.path.isfile(sys_speechd):
            os.makedirs(os.path.dirname(user_conf), exist_ok=True)
            sys_lines = [ln for ln in open(sys_speechd).read().splitlines()
                         if not (ln.split(None, 1)[:1] == ["DefaultRate"])]
            sys_lines.append("# Set by Sona Manager's Speech category")
            sys_lines.append(f"DefaultRate {speechd_rate}")
            with open(user_conf, "w") as f:
                f.write("\n".join(sys_lines) + "\n")
    EOF
      fi
    fi
  '';

  # Claude Code's own settings file (~/.claude/settings.json) gets:
  # - "axScreenReader": true, Claude Code's Screen Reader Mode: flat text,
  #   no borders or animations. Claude Code only takes this from your own
  #   settings file, not from the settings Sona sets for everyone
  #   (sona-tools.nix).
  # - "terminalProgressBarEnabled": false, no progress bar in the terminal.
  # - CLAUDE_CODE_DISABLE_TERMINAL_TITLE, so Claude Code doesn't put the
  #   spinning circles and the session name in the terminal's title while
  #   it thinks, where Linda would read them.
  # Each is only added when your file doesn't have it yet, so a setting you
  # changed yourself (for example "axScreenReader": false) stays. Nothing
  # else in the file is touched. Only when Claude Code is installed.
  home.activation.claudeScreenReader = ''
    if [ -x /run/current-system/sw/bin/claude ] || [ -x "$HOME/.nix-profile/bin/claude" ] \
        || [ -x "/etc/profiles/per-user/$USER/bin/claude" ]; then
      # "|| true": whatever goes wrong here must not stop the rest of the
      # person's settings from being put in place.
      ${pkgs.python3}/bin/python3 -I - "$HOME/.claude/settings.json" <<'EOF' || true
    import json, os, sys, tempfile
    path = sys.argv[1]
    try:
        with open(path) as f:
            settings = json.load(f)
    except FileNotFoundError:
        settings = {}
    except (OSError, ValueError) as e:
        print(f"Sona: left {path} alone, it couldn't be read ({e}).")
        sys.exit(0)
    if not isinstance(settings, dict):
        sys.exit(0)
    changed = False
    for key, value in (("axScreenReader", True), ("terminalProgressBarEnabled", False)):
        if key not in settings:
            settings[key] = value
            changed = True
    env = settings.get("env")
    if env is None:
        env = settings["env"] = {}
    if isinstance(env, dict) and "CLAUDE_CODE_DISABLE_TERMINAL_TITLE" not in env:
        env["CLAUDE_CODE_DISABLE_TERMINAL_TITLE"] = "1"
        changed = True
    if changed:
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".settings.json.")
        with os.fdopen(fd, "w") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    EOF
    fi
  '';

  # Linda's add-ons that come with Sona:
  # - agentSpeech speaks AI coding helpers (Claude Code, Codex) with Linda's
  #   own voice (sona-agent-speech hands it the text).
  # - zoomEnhancements speaks what happens in a Zoom meeting: who joins and
  #   leaves, host changes, being muted, chat and so on.
  # - sonaMud leaves Alt+Up and Alt+Down to Sona MUD's channel history in
  #   its own text boxes, instead of Linda reading by sentence there too.
  # Linda only looks for add-ons in the user's own folder, and wants to be
  # able to write there, so each is copied in, fresh each time so it follows
  # Sona's updates. Linda picks them up the next time it starts.
  home.activation.lindaAddons = ''
    mkdir -p "$HOME/.config/linda/addons"
    rm -rf "$HOME/.config/linda/addons/agentSpeech"
    cp -r --no-preserve=mode,ownership ${./linda/addons/agentSpeech} "$HOME/.config/linda/addons/agentSpeech"
    rm -rf "$HOME/.config/linda/addons/zoomEnhancements"
    cp -r --no-preserve=mode,ownership ${./linda/addons/zoomEnhancements} "$HOME/.config/linda/addons/zoomEnhancements"
    rm -rf "$HOME/.config/linda/addons/sonaMud"
    cp -r --no-preserve=mode,ownership ${./linda/addons/sonaMud} "$HOME/.config/linda/addons/sonaMud"
  '';

  # Orca's extension that comes with Sona, for those who chose Orca:
  # sona_agent_speech.py, the twin of Linda's agentSpeech. It speaks the AI
  # helpers (the agent windows, Claude Code and Codex in a terminal) and
  # the notifications with Orca's own voice, where without it they went to
  # speech-dispatcher. Copied in fresh each time, like Linda's add-ons.
  # Orca only loads an extension whose SHA-256 it was told to trust, so
  # this one's is added to Orca's approved list (approve-extension.py says
  # how, and how a person's "Revoke" in Orca's Preferences is kept). Orca
  # picks it up the next time it starts.
  home.activation.orcaExtensions = ''
    orcaExtensions="''${XDG_DATA_HOME:-$HOME/.local/share}/orca/extensions"
    mkdir -p "$orcaExtensions"
    install -m 644 ${./orca/extensions/sona_agent_speech.py} "$orcaExtensions/sona_agent_speech.py"
    PATH="${lib.makeBinPath [ pkgs.coreutils pkgs.dconf pkgs.dbus ]}:$PATH" \
      GI_TYPELIB_PATH=${pkgs.glib.out}/lib/girepository-1.0 \
      ${pkgs.python3.withPackages (p: [ p.pygobject3 ])}/bin/python3 -I ${./orca/approve-extension.py} \
        sona_agent_speech.py ${builtins.hashFile "sha256" ./orca/extensions/sona_agent_speech.py} \
        "''${XDG_STATE_HOME:-$HOME/.local/state}/sona/orca-extension-approved" || true
  '';
}

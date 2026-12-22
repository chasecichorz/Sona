# i38-tools.nix: more of Storm Dragon's programs from I38
# (https://git.stormux.org/storm/I38, GPL 3), for everyone, whatever
# their desktop, as magic-wormhole-window.nix does for his Magic Wormhole
# window. They are the scripts of the same I38 that i38.nix brings, so
# they get newer with it, and they are used as they are: each one here is
# only started with what it needs (its Python modules and the programs it
# runs on PATH), and given a menu entry.
#
#   i38-notes             Notes: a window of short notes, kept in
#                         ~/.config/stormux/I38/notes.sqlite (notes.py).
#   i38-passwords         Password Manager: a window for pass, the standard
#                         Unix password store in ~/.password-store, locked
#                         with your own GnuPG key (passmanager.py). The
#                         GnuPG agent and its password window are switched
#                         on in sona.nix.
#   i38-reminders         Reminders: dated, daily, weekly and monthly
#                         reminders in ~/.reminders, for the remind program
#                         (reminder.sh). When one is due it is a
#                         notification, which Sona says aloud.
#   i38-reminders-daemon  What tells you: remind, waiting in the background
#                         (I38's launch_remind.sh starts it with a path in
#                         ~/.config/i3, so this does the same with ours).
#                         Started at login, when there are reminders, by
#                         the startup entry "Reminders" (Sona Manager,
#                         Startup, switches it off), and after the
#                         Reminders window is closed.
#   i38-ai-assistant      AI Assistant: ask Claude Code, Codex or a local
#                         Ollama about the screen, a picture or a file
#                         (ai.py). It uses the person's own Claude Code or
#                         Codex sign-in: Sona ships no key.
#   i38-desktop-shortcut  Create Desktop Shortcut: a shortcut on the Desktop
#                         to a web page, a file, a folder, a program or a
#                         Windows program (shortcut_creator.py). Folders
#                         open in the first file manager found.
#   i38-record-video      Record Sound as Video: started once, it records
#                         what the computer plays and the microphone;
#                         started again, it stops and makes a video of it
#                         with Stormux pictures in ~/Videos, for sites like
#                         YouTube (slideshow_record_toggle.sh).

{ lib, stdenvNoCC, callPackage, makeWrapper, runtimeShell, python3, gtk3
, pango, gdk-pixbuf, at-spi2-core, harfbuzz, glib, gobject-introspection
, pass, gnupg, git, xclip, remind, yad, sox, libnotify, coreutils, procps
, util-linux, scrot, which, ffmpeg, pulseaudio, gnugrep, gawk }:

let
  i38 = callPackage ./i38.nix { };
  scripts = "${i38}/share/i38/scripts";
  python = python3.withPackages (p: [ p.pygobject3 p.i3ipc p.requests ]);
  typelibs = lib.makeSearchPath "lib/girepository-1.0" (map lib.getLib [
    gtk3 pango gdk-pixbuf at-spi2-core harfbuzz glib gobject-introspection
  ]);
  remindersPath = lib.makeBinPath [
    remind yad sox libnotify xclip coreutils procps util-linux
  ];

  entry = { file, name, comment, exec, icon, categories, keywords }: ''
    install -Dm644 /dev/stdin $out/share/applications/${file}.desktop <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=${name}
    Comment=${comment} (by Storm Dragon, from I38)
    Exec=${exec}
    Icon=${icon}
    Terminal=false
    Categories=${categories}
    Keywords=${keywords}
    EOF
  '';
in
stdenvNoCC.mkDerivation {
  pname = "i38-tools";
  inherit (i38) version;

  dontUnpack = true;
  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    lib=$out/libexec/i38-tools
    mkdir -p $lib $out/bin
    for f in notes.py passmanager.py ai.py shortcut_creator.py shortcuts.py; do
      install -m644 ${scripts}/$f $lib/$f
    done

    py() {  # py NAME SCRIPT PROGRAMS...: NAME runs SCRIPT with Sona's Python
      name=$1 script=$2; shift 2
      makeWrapper ${python}/bin/python3 $out/bin/$name \
        --add-flags $lib/$script \
        --prefix GI_TYPELIB_PATH : ${typelibs} \
        --prefix PATH : "$(IFS=:; echo "$*")"
    }
    py i38-notes notes.py ${coreutils}/bin
    py i38-passwords passmanager.py ${lib.makeBinPath [ pass gnupg git xclip ]}
    py i38-ai-assistant ai.py ${lib.makeBinPath [ scrot sox xclip which ]}

    # A folder shortcut needs a file manager, which I38 is told of in its
    # setup: here the first one that is installed.
    cat > $out/bin/i38-desktop-shortcut <<EOF
    #!${runtimeShell}
    export GI_TYPELIB_PATH=${typelibs}\''${GI_TYPELIB_PATH:+:\$GI_TYPELIB_PATH}
    for fm in caja nautilus nemo thunar pcmanfm-qt pcmanfm dolphin; do
      if command -v "\$fm" >/dev/null 2>&1; then
        exec ${python}/bin/python3 $lib/shortcut_creator.py --file-manager "\$fm" "\$@"
      fi
    done
    exec ${python}/bin/python3 $lib/shortcut_creator.py "\$@"
    EOF

    # The Reminders window, or (given words) the notification that remind
    # asks for. After the window, the one that tells you is started, if it
    # isn't running yet.
    cat > $out/bin/i38-reminders <<EOF
    #!${runtimeShell}
    export PATH=${remindersPath}:\$PATH
    if [ "\$#" -gt 0 ]; then
      exec ${scripts}/reminder.sh "\$@"
    fi
    ${scripts}/reminder.sh
    status=\$?
    setsid -f $out/bin/i38-reminders-daemon </dev/null >/dev/null 2>&1
    exit "\$status"
    EOF

    # remind in the background, as I38's launch_remind.sh starts it: once
    # for each person, and only when they have reminders. It reads
    # ~/.reminders again by itself when the file changes.
    cat > $out/bin/i38-reminders-daemon <<EOF
    #!${runtimeShell}
    export PATH=${remindersPath}:\$PATH
    [ -r "\$HOME/.reminders" ] || exit 0
    # (remind is .remind-wrapped when it runs, in NixOS.)
    pgrep -u "\$(id -u)" -x 'remind|\.remind-wrapped' >/dev/null 2>&1 && exit 0
    exec remind -z "-k:$out/bin/i38-reminders %s &" "\$HOME/.reminders" </dev/null >/dev/null 2>&1
    EOF
    chmod 755 $out/bin/i38-desktop-shortcut $out/bin/i38-reminders $out/bin/i38-reminders-daemon

    makeWrapper ${scripts}/slideshow_record_toggle.sh $out/bin/i38-record-video \
      --prefix PATH : ${lib.makeBinPath [ ffmpeg pulseaudio yad sox coreutils gnugrep gawk ]}

    ${entry {
      file = "i38-notes"; name = "Notes"; exec = "i38-notes"; icon = "accessories-text-editor";
      comment = "Write short notes and find them again";
      categories = "Utility;"; keywords = "notes;note;memo;jot;write;sticky;";
    }}
    ${entry {
      file = "i38-passwords"; name = "Password Manager"; exec = "i38-passwords";
      icon = "dialog-password";
      comment = "Keep your passwords in pass, locked with your own GnuPG key";
      categories = "Utility;Security;";
      keywords = "password;passwords;pass;gpg;gnupg;login;secret;vault;";
    }}
    ${entry {
      file = "i38-reminders"; name = "Reminders"; exec = "i38-reminders";
      icon = "appointment-new";
      comment = "Reminders for a day and time, or every day, week or month";
      categories = "Utility;"; keywords = "reminders;reminder;remind;appointment;calendar;date;remember;";
    }}
    ${entry {
      file = "i38-ai-assistant"; name = "AI Assistant"; exec = "i38-ai-assistant";
      icon = "dialog-question";
      comment = "Ask Claude Code, Codex or Ollama about the screen, a picture or a file";
      categories = "Utility;";
      keywords = "ai;assistant;claude;codex;ollama;describe;screen;picture;image;question;";
    }}
    ${entry {
      file = "i38-desktop-shortcut"; name = "Create Desktop Shortcut";
      exec = "i38-desktop-shortcut"; icon = "user-desktop";
      comment = "Put a shortcut to a web page, file, folder or program on the Desktop";
      categories = "Utility;";
      keywords = "shortcut;desktop;link;launcher;web page;url;wine;windows program;";
    }}
    ${entry {
      file = "i38-record-video"; name = "Record Sound as Video";
      exec = "i38-record-video"; icon = "media-record";
      comment = "Record the computer's sound and your microphone, then make a video of it; open again to stop";
      categories = "AudioVideo;Recorder;";
      keywords = "record;recording;video;youtube;sound;desktop audio;microphone;slideshow;";
    }}

    # Reminders, at login, when there are any (Sona Manager, Startup).
    install -Dm644 /dev/stdin $out/etc/xdg/autostart/i38-reminders.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Reminders
    Comment=Says your reminders from the Reminders window when they are due
    Exec=$out/bin/i38-reminders-daemon
    EOF
    runHook postInstall
  '';

  meta = {
    description = "Storm Dragon's notes, passwords, reminders, AI, shortcut and recording tools, from I38";
    homepage = "https://git.stormux.org/storm/I38";
    license = lib.licenses.gpl3Plus;
  };
}

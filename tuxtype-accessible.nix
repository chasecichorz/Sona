# tuxtype-accessible.nix: Tux Typing (tuxtype), the typing game for
# children by the Tux4Kids team (github.com/tux4kids/tuxtype, GPL 3), with
# speech added for Sona, so blind children can play it by ear.
#
# tuxtype-accessible.patch, next to this file, makes it talk through
# Speech Dispatcher (libspeechd), the same speech the screen readers use:
#   - menus and lists: the screen title, then each item as it is
#     highlighted ("Comet Zap, 2 of 5"); arrows, Enter and Escape are
#     enough. F1 says the keys.
#   - lessons and Phrase Typing: the text and the phrase, then each letter
#     as it is due ("next: capital T"); a wrong key says the key pressed
#     and the key wanted; at the end, words per minute and accuracy.
#   - Fish Cascade and Comet Zap: each new word as it appears, spelled,
#     with a short tick placed left to right where it falls; "hurry" about
#     three seconds before one lands, the word on a hit, "missed" on a
#     miss, the level, score and lives (F2 says them again). Escape or the
#     Pause key pauses and says "paused".
#   - F5 turns speech off (for sighted children) and on, F6 and F7 change
#     its rate, F8 and F9 the game speed while speech is on (70 percent at
#     first). They are kept in ~/.tuxtype/settings.txt. Also on the
#     command line: --nospeech, --speech-rate N, --game-speed N.
# Menus stop older speech; game words queue so none are dropped. Only
# Tux Typing's own speech is ever stopped, never the screen reader's.
#
# The patch is Sona's own; it was not sent upstream.

{ lib, tuxtype, speechd-minimal }:

tuxtype.overrideAttrs (old: {
  patches = (old.patches or [ ]) ++ [ ./tuxtype-accessible.patch ];

  buildInputs = old.buildInputs ++ [ speechd-minimal ];

  # Its own menu entry, so the talking version is easy to find.
  postInstall = (old.postInstall or "") + ''
    install -Dm644 icon.png $out/share/pixmaps/tuxtype.png
    mkdir -p $out/share/applications
    cat > $out/share/applications/tuxtype.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Tux Typing (talking)
    GenericName=Typing game for children
    Comment=Learn to type with Tux, by ear: menus, lessons and games talk. By Tux4Kids.
    Exec=tuxtype
    Icon=tuxtype
    Terminal=false
    Categories=Game;KidsGame;Education;
    EOF
  '';

  meta = old.meta // {
    description = "Tux Typing by Tux4Kids, with speech for blind children (Sona)";
  };
})

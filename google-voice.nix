# google-voice.nix: Google Voice, in a window of its own (sona-google-voice).
#
# Google Voice has no program for Linux, and lets no other program answer
# its calls: it works in a web browser, at voice.google.com, calls too.
# So this opens that page as an app window of the person's own web
# browser: their default one if it is Firefox (a window of its own), else
# Brave (Sona's), Google Chrome or Chromium (an app window). Their own
# browser keeps their Google sign-in, and a call rings while the window
# is open. With none of those browsers the page opens in the default
# web browser instead, and that is said.
#
# Offered in Sona Manager (Popular Software, Chat and calls), not
# installed by default: sona add google-voice.

{ writeShellApplication, makeDesktopItem, symlinkJoin, speechd, xdg-utils }:

let
  program = writeShellApplication {
    name = "sona-google-voice";
    runtimeInputs = [ speechd xdg-utils ];
    text = ''
      url=https://voice.google.com/
      # The person's default browser first. Firefox has no app windows:
      # Google Voice gets a Firefox window of its own.
      default=$(xdg-settings get default-web-browser 2>/dev/null || true)
      case "$default" in
        *firefox*)
          if command -v firefox >/dev/null 2>&1; then
            exec firefox --new-window "$url"
          fi ;;
      esac
      # --class names the window, so the desktop and the screen reader
      # call it Google Voice, not the browser.
      for browser in brave brave-browser google-chrome-stable google-chrome chromium; do
        if command -v "$browser" >/dev/null 2>&1; then
          exec "$browser" --app="$url" --class=google-voice "$@"
        fi
      done
      spd-say -P important "Google Voice opens in your web browser, as a page." || true
      exec xdg-open "$url"
    '';
  };
  desktop = makeDesktopItem {
    name = "sona-google-voice";
    desktopName = "Google Voice";
    comment = "Calls, texts and voicemail with your Google Voice number";
    exec = "sona-google-voice";
    icon = "call-start";
    categories = [ "Network" "Telephony" ];
    startupWMClass = "google-voice";
  };
in
symlinkJoin {
  name = "sona-google-voice";
  paths = [ program desktop ];
  meta.mainProgram = "sona-google-voice";
}

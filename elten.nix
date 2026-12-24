# elten.nix: Elten, the desktop client of EltenLink (elten.link), the social
# network for blind people: forums, blogs, messages and voice conferences.
#
# Elten talks by itself (through Speech Dispatcher) and has no window for a
# screen reader to read, so Linda stays quiet while it runs.
#
# Elten 2 ran in Wine. It is now a legacy version, and its updater asks the
# Elten server for an address that no longer exists, so it can never update.
# Elten 3 has an official Linux build with its own updater, and that is what
# this starts. The start script (elten):
#   - On the first start, asks the Elten server for its Linux installer (the
#     same question Elten's own updater asks), downloads it, checks its size
#     and SHA-256 against the server's answer, and unpacks it with the
#     installer's own --install-root into ~/.local/share/sona-elten. That
#     needs no root. Elten's own data (settings, login, logs) is in
#     ~/.local/share/elten, as on any Linux.
#   - Starts Elten in a private view of the files (bubblewrap) in which that
#     folder is /opt/elten, and ~/.local/share/sona-elten/applications is
#     /usr/share/applications. Elten's updater downloads the new installer
#     and runs it without --install-root, and the installer writes to
#     /opt/elten itself when it may write there (it does, in that view), so
#     no root password is asked and the update lands in the person's folder.
#     The updater then starts /opt/elten/elten again, still in the view.
#     Nothing else changes: every other folder is the real one.
#   - Runs it through nix-ld, which Sona turns on (sona.nix), with the few
#     libraries it needs that nix-ld does not already give: SDL2 (keys and
#     its window), GMP and libcrypt (its Ruby), libffi and libyaml.
#
# Elten's program files are not kept in Sona's store: they hold the BASS
# sound library, which may not be passed on, and Elten replaces them itself
# at each update. They stay in the home folder when Elten is removed.

{ lib, stdenvNoCC, writeShellScript, makeDesktopItem, copyDesktopItems, symlinkJoin,
  bubblewrap, coreutils, curl, jq, gnutar, gzip, gnugrep, gnused, findutils,
  desktop-file-utils, SDL2, gmp, libxcrypt-legacy, libffi, libyaml }:

let
  # The libraries it needs, in one folder for nix-ld.
  libs = symlinkJoin {
    name = "elten-libs";
    paths = map lib.getLib [ SDL2 gmp libxcrypt-legacy libffi libyaml ];
  };

  start = writeShellScript "elten" ''
    set -u
    # Its own tools first; the rest of PATH (spd-say, speech-dispatcher) after.
    PATH=${lib.makeBinPath [ coreutils curl jq gnutar gzip gnugrep gnused findutils desktop-file-utils ]}:$PATH
    export PATH

    server=https://api.elten.link
    root="''${XDG_DATA_HOME:-$HOME/.local/share}/sona-elten"
    app="$root/opt/elten"

    say() {
      echo "Elten: $1" >&2
      timeout 30 spd-say -P important -w -- "$1" >/dev/null 2>&1 9>&- || true
    }
    fail() {
      say "$1"
      exit 1
    }

    install_elten() {
      say "Downloading Elten. It is about 200 megabytes, so this can take a few minutes. Elten starts by itself when it is ready."
      meta=$(curl -fsS --max-time 60 "$server/api/v1/system/installer?branch=stable&os=linux") ||
        fail "Elten could not be downloaded. Is the internet connected?"
      url=$(printf '%s' "$meta" | jq -er '.data.url') &&
        sha=$(printf '%s' "$meta" | jq -er '.data.sha256') &&
        size=$(printf '%s' "$meta" | jq -er '.data.size') ||
        fail "The Elten server gave an answer Sona does not understand, so Elten was not installed."
      case "$url" in
        "$server"/*) ;;
        *) fail "The Elten server named a download somewhere else, so Elten was not installed." ;;
      esac
      mkdir -p "$root"
      work=$(mktemp -d "$root/download.XXXXXX") || fail "Elten could not be installed: the home folder is not writable."
      trap 'rm -rf "$work"' EXIT
      curl -fsSL --retry 3 --max-time 3600 -o "$work/elten.run" "$url" ||
        fail "The Elten download stopped before it was finished. Start Elten again to try again."
      [ "$(stat -c %s "$work/elten.run")" = "$size" ] &&
        [ "$(sha256sum "$work/elten.run" | cut -d' ' -f1)" = "$sha" ] ||
        fail "The Elten download was damaged, so it was not installed. Start Elten again to try again."
      # The installer unpacks below the folder it is given, as opt/elten
      # and usr/share/applications, and needs no root for that.
      mkdir -p "$work/root"
      sh "$work/elten.run" --silent --install-root "$work/root" >"$work/install.log" 2>&1 &&
        [ -x "$work/root/opt/elten/elten" ] ||
        fail "The Elten installer did not finish, so Elten was not installed."
      rm -rf "$app"
      mkdir -p "$root/opt"
      mv "$work/root/opt/elten" "$app"
      rm -rf "$work"
      trap - EXIT
    }

    [ -x "$app/elten" ] || install_elten
    mkdir -p "$root/applications"

    # Started through nix-ld, with the libraries it needs added to the ones
    # nix-ld already gives every downloaded program.
    export NIX_LD_LIBRARY_PATH="${libs}/lib:''${NIX_LD_LIBRARY_PATH:-/run/current-system/sw/share/nix-ld/lib}"

    # The view: every top-level folder as it is, except /opt and /usr/share/applications
    # (see the top of elten.nix).
    view=(--tmpfs /)
    for d in /*; do
      case "$d" in
        /opt|/usr) ;;
        *) if [ -L "$d" ]; then view+=(--symlink "$(readlink "$d")" "$d"); else view+=(--dev-bind "$d" "$d"); fi ;;
      esac
    done
    view+=(--dir /usr)
    for d in /usr/*; do
      [ "$d" = /usr/share ] || view+=(--dev-bind "$d" "$d")
    done
    view+=(--dir /usr/share)
    for d in /usr/share/*; do
      [ -e "$d" ] && [ "$d" != /usr/share/applications ] && view+=(--dev-bind "$d" "$d")
    done
    view+=(--bind "$root/applications" /usr/share/applications)
    view+=(--dir /opt --bind "$app" /opt/elten)
    view+=(--chdir "$HOME")

    # No --die-with-parent: Elten's updater goes on after Elten closes.
    exec ${bubblewrap}/bin/bwrap "''${view[@]}" /opt/elten/elten "$@"
  '';
in
stdenvNoCC.mkDerivation {
  pname = "elten";
  version = "3";
  dontUnpack = true;
  nativeBuildInputs = [ copyDesktopItems ];
  desktopItems = [
    (makeDesktopItem {
      name = "elten";
      desktopName = "Elten";
      comment = "EltenLink, the social network for blind people";
      exec = "elten";
      categories = [ "Network" "Chat" ];
    })
  ];
  installPhase = ''
    runHook preInstall
    install -Dm755 ${start} $out/bin/elten
    runHook postInstall
  '';
  meta = {
    description = "Elten, the desktop client of EltenLink, the social network for blind people";
    homepage = "https://elten.link";
    license = lib.licenses.gpl3Only;
    platforms = [ "x86_64-linux" ];
    mainProgram = "elten";
  };
}

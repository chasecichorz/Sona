# reader.nix: sona-reader, which starts, stops and chooses the screen reader.
#
# Sona's usual screen reader is Linda. Someone who would rather use Orca or
# Cthulhu can choose it in Sona Manager's Speech category ("Screen
# reader"), or with "sona-reader use orca" or "use cthulhu". Each person on
# the computer has their own choice, kept as one word in
# ~/.config/sona/reader.
# (Orca was taken out of Sona on December 6, 2026, and came back as a
# choice on December 8. Cthulhu, Storm Dragon's screen reader, became the
# third choice on December 20.)
#
#     sona-reader linda          Control+Alt+N: Linda now (the others quit first)
#     sona-reader orca           Control+Alt+O: Orca now
#     sona-reader cthulhu        Control+Alt+C: Cthulhu now
#     sona-reader use NAME       change to linda, orca or cthulhu, now and at login
#     sona-reader login-entries  write the login entries for the choice kept
#     sona-reader start          the chosen one, now (Sona Kids)
#     sona-reader at-login NAME  what the login entries run (below)
#     sona-reader restart        the one running again, or else the chosen one
#     sona-reader restart-running  the one running again, and nothing if none
#                                is (after an update: one the person quit
#                                stays quit)
#     sona-reader switch         to the next one installed: Linda, Orca, Cthulhu
#     sona-reader guard          keeps the accessibility bus alive (below)
#     sona-reader                say which one is chosen
#
# What starts at login is not decided here, since December 19, 2026. The
# desktops start it, from ordinary startup entries (XDG autostart): Sona's
# own linda.desktop in /etc/xdg/autostart starts Linda in the Sona desktop,
# MATE, i3 and KDE (sona.nix). "sona-reader use orca" writes two entries
# into the person's own ~/.config/autostart: a linda.desktop that switches
# Sona's one off (Hidden=true), and sona-orca.desktop, which starts Orca
# ("use cthulhu": sona-cthulhu.desktop instead).
# Both carry the line X-Sona-Reader-Choice=true. "sona-reader use linda"
# takes away only files with that line, never one the person made.
# Other desktops (GNOME, Cinnamon and the rest) start whatever their own
# screen reader settings say.
#
# The entries run "sona-reader at-login linda" (or orca, cthulhu), not the
# screen reader itself. That does nothing for an account listed in
# /etc/sona/no-reader-users (accessibility off in Sona Manager's Accounts
# tab), and for everyone else turns straight into the screen reader (exec),
# just as the entry used to start it. A missing or unreadable list, or a
# name not in it, always means: start it. (Before December 22, 2026 only
# the Sona desktop read the list; MATE, i3 and KDE started the reader
# anyway.)
#
# The rule that matters most: nobody is left with a silent computer. With
# no choice made, or a choice this doesn't know, Linda is the one. If Orca
# is asked for and doesn't come up, Linda is started in its place and says
# so. The same for Cthulhu.
#
# The guard. Every screen reader hears the programs through the
# accessibility bus (at-spi). If that bus dies, or its socket file is
# deleted, every program goes silent and nothing says why. "sona-reader
# guard" runs for the whole session (sona-session starts it) and every
# five seconds asks the session bus where the accessibility bus is, and
# that bus whether it answers. Two failures in a row: the bus is started
# again, and so is the screen reader, if one was running, and spd-say
# (which needs no screen reader) says so aloud. It leaves alone
# a screen reader that is starting or switching (they hold the same lock),
# and only ever looks at the bus, never at whether a screen reader runs.

{
  lib,
  writeShellApplication,
  coreutils,
  procps,
  util-linux,
  speechd,
  dbus,
  orca,
  withOrca ? true,
  # Cthulhu (cthulhu.nix), Storm Dragon's screen reader.
  cthulhu ? null,
  withCthulhu ? cthulhu != null,
}:

writeShellApplication {
  name = "sona-reader";
  # Linda itself comes from the system (sona.nix installs it), so that this
  # always starts the same Linda as everything else. systemctl and xprop
  # come from the system too.
  runtimeInputs = [ coreutils procps util-linux speechd dbus ] ++ lib.optional withOrca orca
    ++ lib.optional withCthulhu cthulhu;
  text = ''
    file="''${XDG_CONFIG_HOME:-$HOME/.config}/sona/reader"
    me=$(id -u)
    # Whether Orca is installed (Sona Manager, Installed Programs).
    orca_installed=${if withOrca then "yes" else "no"}
    cthulhu_installed=${if withCthulhu then "yes" else "no"}
    # One lock for everything that starts or stops a screen reader, so a
    # second key press, or the guard, never gets in the middle of one.
    lock="''${XDG_RUNTIME_DIR:-/tmp}/sona-reader-$me.lock"

    say_log() {
      echo "sona-reader: $*" >&2
      logger -t sona-reader -- "$*" 2>/dev/null || true
    }

    # The screen reader chosen: one word in the file. Anything else,
    # or no file, means Linda.
    chosen() {
      local word
      word=$(cat "$file" 2>/dev/null || true)
      case "''${word//[[:space:]]/}" in
        orca) echo orca ;;
        cthulhu) echo cthulhu ;;
        *) echo linda ;;
      esac
    }

    name_of() {
      case "$1" in
        orca) echo Orca ;;
        cthulhu) echo Cthulhu ;;
        *) echo Linda ;;
      esac
    }

    installed() {
      case "$1" in
        orca) [ "$orca_installed" = yes ] ;;
        cthulhu) [ "$cthulhu_installed" = yes ] ;;
        *) return 0 ;;
      esac
    }

    # The next one for "switch", of those installed: Linda, Orca, Cthulhu,
    # then Linda again.
    next_of() {
      local order="linda orca cthulhu linda orca cthulhu" seen="" r
      for r in $order; do
        if [ -n "$seen" ] && [ "$r" != "$1" ] && installed "$r"; then echo "$r"; return; fi
        [ "$r" = "$1" ] && seen=yes
      done
      echo linda
    }

    keep() {
      mkdir -p "$(dirname "$file")"
      echo "$1" > "$file"
    }

    running() {
      case "$1" in
        orca) pgrep -u "$me" -x orca >/dev/null 2>&1 ;;
        # Its process is named .cthulhu-wrapped (cut to 15 letters) when
        # Nix wraps it, cthulhu otherwise; never its braille or input
        # helpers.
        cthulhu) pgrep -u "$me" '^(cthulhu|\.cthulhu-wrappe)$' >/dev/null 2>&1 ;;
        *) timeout 10 linda -k >/dev/null 2>&1 ;;
      esac
    }

    # Start one, and leave it running after this program ends. (9>&- so
    # the screen reader doesn't keep the lock held for good.)
    begin() {
      case "$1" in
        orca) setsid orca --replace >/dev/null 2>&1 9>&- & ;;
        # Never --tentacles or --no-tentacles: they set aside the add-ons
        # (tentacles) the person installed.
        cthulhu) setsid cthulhu --replace >/dev/null 2>&1 9>&- & ;;
        *) setsid linda >/dev/null 2>&1 9>&- & ;;
      esac
    }

    end() {
      case "$1" in
        orca)
          # Orca's own way first: its D-Bus Quit. Then the polite signal
          # it shuts down cleanly on, and only at the very end the hard one.
          timeout 5 dbus-send --session --print-reply --reply-timeout=3000 \
            --dest=org.gnome.Orca1.Service /org/gnome/Orca1/Service \
            org.gnome.Orca1.Service.Quit >/dev/null 2>&1 || true
          for _ in $(seq 20); do running orca || return 0; sleep 0.25; done
          pkill -TERM -u "$me" -x orca >/dev/null 2>&1 || true
          for _ in $(seq 20); do running orca || return 0; sleep 0.25; done
          pkill -KILL -u "$me" -x orca >/dev/null 2>&1 || true
          ;;
        cthulhu)
          # The same for Cthulhu, which has a D-Bus Quit like Orca's.
          timeout 5 dbus-send --session --print-reply --reply-timeout=3000 \
            --dest=org.stormux.Cthulhu1.Service /org/stormux/Cthulhu1/Service \
            org.stormux.Cthulhu1.Service.Quit >/dev/null 2>&1 || true
          for _ in $(seq 20); do running cthulhu || return 0; sleep 0.25; done
          pkill -TERM -u "$me" '^(cthulhu|\.cthulhu-wrappe)$' >/dev/null 2>&1 || true
          for _ in $(seq 20); do running cthulhu || return 0; sleep 0.25; done
          pkill -KILL -u "$me" '^(cthulhu|\.cthulhu-wrappe)$' >/dev/null 2>&1 || true
          ;;
        *) timeout 15 linda -q >/dev/null 2>&1 9>&- || true ;;
      esac
      for _ in $(seq 40); do running "$1" || return 0; sleep 0.25; done
      return 0
    }

    # True once it is running, and still running a few seconds later (a
    # screen reader that starts and falls over is not running).
    came_up() {
      for _ in $(seq 60); do
        if running "$1"; then
          sleep 4
          running "$1" && return 0
          return 1
        fi
        sleep 0.5
      done
      return 1
    }

    # Start the one asked for. If it isn't Linda and doesn't come up, start
    # Linda and say so. Returns 1 when Linda had to step in. (Linda is
    # waited for too, for at most half a minute, so that the lock is held
    # until it is up: a second key press then can't start Orca beside a
    # Linda that is still starting.)
    begin_safely() {
      if [ "$1" = linda ]; then
        begin linda
        for _ in $(seq 60); do running linda && break; sleep 0.5; done
        return 0
      fi
      begin "$1"
      if came_up "$1"; then
        return 0
      fi
      end "$1"
      begin linda
      sleep 6
      timeout 20 spd-say -w -- "$(name_of "$1") did not start, so Linda was started." >/dev/null 2>&1 9>&- || true
      return 1
    }

    # The one running now, if any: Orca first, because Linda's own check is
    # the slower one.
    now_running() {
      if running orca; then echo orca
      elif running cthulhu; then echo cthulhu
      elif running linda; then echo linda
      fi
    }

    # One screen reader now: the others quit first, so only one talks, and
    # this one starts, or starts again if it was running. Called with the
    # lock held. Returns 1 when Linda had to step in.
    bring() {
      local want="$1" other stopped=""
      for other in linda orca cthulhu; do
        [ "$other" = "$want" ] && continue
        installed "$other" || [ "$other" = linda ] || continue
        if running "$other"; then
          end "$other"
          stopped=yes
        fi
      done
      if [ -n "$stopped" ]; then
        # Said while no screen reader runs, so it is heard on its own.
        timeout 15 spd-say -w -- "Starting $(name_of "$want")." >/dev/null 2>&1 9>&- || true
      fi
      if running "$want"; then end "$want"; fi
      begin_safely "$want"
    }

    # ----- what starts at login -----

    # The person's own startup folder. Sona's entries there carry this
    # line; a file without it is the person's own and is never touched.
    autostart="''${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
    mark="X-Sona-Reader-Choice=true"

    ours() {
      [ -f "$1" ] && grep -qx -- "$mark" "$1"
    }

    # Write one entry, if the place is free or already Sona's. Written in
    # one step, so that a write cut short never leaves half a file.
    put_entry() {
      local path="$autostart/$1" text="$2"
      if [ -e "$path" ] || [ -L "$path" ]; then
        if ! ours "$path"; then
          say_log "$path is your own, so it was left as it is."
          return 0
        fi
        [ "$(cat "$path")" = "$text" ] && return 0
      fi
      mkdir -p "$autostart"
      printf '%s\n' "$text" > "$path.sona-new"
      mv -f "$path.sona-new" "$path"
    }

    drop_entry() {
      local path="$autostart/$1"
      if ours "$path"; then rm -f "$path"; fi
    }

    # The entries for one choice. Linda: none (Sona's own linda.desktop
    # starts it). Orca or Cthulhu: Sona's Linda entry switched off, and the
    # chosen one's own; the other one's entry goes.
    login_entries() {
      if [ "$1" = orca ] || [ "$1" = cthulhu ]; then
        put_entry linda.desktop "[Desktop Entry]
Type=Application
Name=Screen reader
Comment=Linda does not start at login, because $(name_of "$1") is your screen reader (Sona Manager, Speech, Screen reader)
Exec=linda
NoDisplay=true
Hidden=true
$mark"
      else
        drop_entry linda.desktop
      fi
      if [ "$1" = orca ]; then
        put_entry sona-orca.desktop "[Desktop Entry]
Type=Application
Name=Orca screen reader
Comment=Orca starts at login, because you chose it in Sona Manager, Speech, Screen reader
Exec=sona-reader at-login orca
TryExec=orca
OnlyShowIn=Sona;MATE;i3;KDE;
NoDisplay=true
$mark"
      else
        drop_entry sona-orca.desktop
      fi
      if [ "$1" = cthulhu ]; then
        put_entry sona-cthulhu.desktop "[Desktop Entry]
Type=Application
Name=Cthulhu screen reader
Comment=Cthulhu starts at login, because you chose it in Sona Manager, Speech, Screen reader
Exec=sona-reader at-login cthulhu
TryExec=cthulhu
OnlyShowIn=Sona;MATE;i3;KDE;
NoDisplay=true
$mark"
      else
        drop_entry sona-cthulhu.desktop
      fi
    }

    # The choice kept, as far as login goes: Orca or Cthulhu only while it
    # is installed, so a login never starts with Linda switched off and no
    # screen reader.
    login_choice() {
      local reader
      reader=$(chosen)
      installed "$reader" || reader=linda
      echo "$reader"
    }

    # ----- the login entries -----

    # Whether accessibility is off for this account (Sona Manager's
    # Accounts tab writes the list; sona-extra.nix on NixOS). Anything
    # that goes wrong here means "no": the screen reader starts.
    reader_off_here() {
      local list="''${SONA_NO_READER_USERS:-/etc/sona/no-reader-users}" who
      who=$(id -un 2>/dev/null || true)
      [ -n "$who" ] && [ -r "$list" ] || return 1
      # The names are words, one or more to a line (as sona-session reads them).
      grep -qxF -- "$who" <(tr -s '[:space:]' '\n' < "$list" 2>/dev/null || true) 2>/dev/null
    }

    # ----- the guard -----

    # Where the session bus says the accessibility bus is. (Asking also
    # starts it, if it isn't running.)
    a11y_address() {
      timeout 5 dbus-send --session --print-reply=literal --reply-timeout=4000 \
        --dest=org.a11y.Bus /org/a11y/bus org.a11y.Bus.GetAddress 2>/dev/null \
        | tr -d '[:space:]'
    }

    # Whether that bus is really there: its socket file exists (when it has
    # one), and it answers.
    a11y_answers() {
      local addr="$1" path
      [ -n "$addr" ] || return 1
      case "$addr" in
        *path=*)
          path=''${addr#*path=}
          path=''${path%%,*}
          [ -S "$path" ] || return 1
          ;;
      esac
      # (Hello is the first thing every program says to a bus; dbus-send
      # doesn't say it by itself on a bus given by its address.)
      timeout 5 dbus-send --address="$addr" --print-reply --reply-timeout=4000 \
        --dest=org.freedesktop.DBus /org/freedesktop/DBus \
        org.freedesktop.DBus.Hello >/dev/null 2>&1
    }

    # The desktop is still there (at log out the bus goes away first, and
    # that is no reason to start anything).
    desktop_alive() {
      [ -n "''${DISPLAY:-}" ] && timeout 5 xprop -root _NET_SUPPORTING_WM_CHECK >/dev/null 2>&1
    }

    # The screen reader again, after the bus came back. Called with the
    # lock held.
    reader_again() {
      local which="$1"
      end "$which"
      # Said while no screen reader runs, so it is heard on its own.
      timeout 15 spd-say -w -- "The accessibility bus had stopped. It is started again, and so is $(name_of "$which")." >/dev/null 2>&1 9>&- || true
      begin_safely "$which" || true
    }

    guard() {
      local every="''${SONA_GUARD_EVERY:-5}" fails=0 good="" addr which
      exec 9>"$lock"
      while sleep "$every"; do
        # A screen reader is starting, stopping or switching: not now.
        if ! flock -n 9; then
          fails=0
          continue
        fi
        addr=$(a11y_address)
        if a11y_answers "$addr"; then
          if [ -n "$good" ] && [ "$addr" != "$good" ]; then
            # The bus was started again by something else (it died and
            # was started anew). The screen reader still listens to the
            # old one, so it hears nothing: start it again.
            which=$(now_running)
            say_log "The accessibility bus moved ($good to $addr)."
            if [ -n "$which" ]; then
              say_log "$(name_of "$which") is started again to hear the new one."
              reader_again "$which"
            fi
          fi
          good=$addr
          fails=0
          flock -u 9
          continue
        fi
        fails=$((fails + 1))
        if [ "$fails" -lt 2 ] || ! desktop_alive; then
          flock -u 9
          continue
        fi
        which=$(now_running)
        say_log "The accessibility bus does not answer (''${addr:-no address}). Starting it again."
        systemctl --user restart at-spi-dbus-bus.service >/dev/null 2>&1 \
          || say_log "systemctl could not restart at-spi-dbus-bus.service."
        good=""
        for _ in $(seq 20); do
          addr=$(a11y_address)
          if a11y_answers "$addr"; then good=$addr; break; fi
          sleep 0.5
        done
        if [ -z "$good" ]; then
          say_log "The accessibility bus did not come back."
          timeout 15 spd-say -w -- "The accessibility bus has stopped, and could not be started again. Screen readers cannot read programs now. Logging out and in again should help." >/dev/null 2>&1 9>&- || true
        elif [ -n "$which" ]; then
          say_log "The accessibility bus is back ($good). $(name_of "$which") is started again."
          reader_again "$which"
        else
          say_log "The accessibility bus is back ($good). No screen reader was running."
        fi
        fails=0
        flock -u 9
        # A little time for everything to settle before looking again.
        sleep 25
      done
    }

    # Orca or Cthulhu isn't installed (Sona Manager, Installed Programs):
    # said, and nothing changes. True when it isn't.
    not_installed() {
      installed "$1" && return 1
      timeout 15 spd-say -w -- "$(name_of "$1") is not installed. You can add it in Sona Manager, Installed Programs." >/dev/null 2>&1 9>&- || true
      echo "$(name_of "$1") is not installed. You can add it in Sona Manager, Installed Programs."
    }

    case "''${1:-}" in
      linda|orca|cthulhu)
        want="$1"
        if not_installed "$want"; then exit 1; fi
        exec 9>"$lock"
        # A press while a screen reader is still starting or stopping is
        # let go (a second press must not undo the first), but never in
        # silence.
        if ! flock -w 2 9; then
          timeout 10 spd-say -- "One moment: the screen reader is still starting. Press again when it talks." >/dev/null 2>&1 9>&- || true
          exit 0
        fi
        bring "$want" || exit 1
        ;;
      restart-running)
        # After an update brought a newer version (Sona Manager,
        # restart_after_update): the one running, started again. Asked with
        # the lock held, so a screen reader the person quit a moment ago is
        # never started.
        exec 9>"$lock"
        flock -w 60 9 || true
        reader=$(now_running)
        if [ -z "$reader" ]; then
          echo "No screen reader is running, so none was started."
          exit 3
        fi
        bring "$reader" || exit 1
        ;;
      start|restart)
        exec 9>"$lock"
        flock -w 60 9 || true
        reader=""
        # Restart: the one running now, if any; else the chosen one.
        if [ "$1" = restart ]; then reader=$(now_running); fi
        [ -n "$reader" ] || reader=$(chosen)
        if not_installed "$reader" >/dev/null; then reader=linda; fi
        bring "$reader" || exit 1
        ;;
      switch)
        exec 9>"$lock"
        if ! flock -w 2 9; then
          timeout 10 spd-say -- "One moment: the screen reader is still starting. Press again when it talks." >/dev/null 2>&1 9>&- || true
          exit 0
        fi
        was=$(now_running)
        [ -n "$was" ] || was=$(chosen)
        want=$(next_of "$was")
        bring "$want" || exit 1
        ;;
      use)
        want="''${2:-}"
        case "$want" in
          linda|orca|cthulhu) ;;
          *) echo "Say linda, orca or cthulhu, for example: sona-reader use orca"; exit 2 ;;
        esac
        if not_installed "$want"; then exit 1; fi
        exec 9>"$lock"
        flock -w 60 9 || true
        was=$(chosen)
        if [ "$want" = "$was" ] && running "$want"; then
          login_entries "$want"
          echo "$(name_of "$want") is already your screen reader."
          exit 0
        fi
        # The new one is started before the choice is kept, so a screen
        # reader that doesn't work is never what starts at the next login.
        if bring "$want"; then
          keep "$want"
          login_entries "$want"
          echo "$(name_of "$want") is now your screen reader. It starts when you log in."
        else
          keep linda
          login_entries linda
          echo "$(name_of "$want") did not start, so Linda was started and stays your screen reader."
          exit 1
        fi
        ;;
      at-login)
        # What a login entry runs: nothing for an account with
        # accessibility off, else the screen reader itself, as before.
        if reader_off_here; then
          say_log "Accessibility is off for $(id -un) in Sona Manager, Accounts: no screen reader at login (Control+Alt+N starts it)."
          exit 0
        fi
        case "''${2:-}" in
          orca) exec orca --replace ;;
          cthulhu) exec cthulhu --replace ;;
          *) exec linda ;;
        esac
        ;;
      login-entries)
        # Only files: no screen reader is started or stopped.
        login_entries "$(login_choice)"
        ;;
      guard)
        guard
        ;;
      "")
        reader=$(chosen)
        if running "$reader"; then
          echo "Your screen reader is $(name_of "$reader"). It is running."
        else
          echo "Your screen reader is $(name_of "$reader"). It is not running."
        fi
        ;;
      name)
        chosen
        ;;
      *)
        echo "sona-reader linda, orca, cthulhu, use linda, use orca, use cthulhu, login-entries, start, restart, restart-running, switch, guard, or nothing to say which is chosen."
        exit 2
        ;;
    esac
  '';
}

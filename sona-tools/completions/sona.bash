# Bash tab completion for the "sona" command (Sona Manager).
_sona_complete() {
  local cur prev commands words
  COMPREPLY=()
  cur="${COMP_WORDS[COMP_CWORD]}"
  prev="${COMP_WORDS[COMP_CWORD-1]}"
  commands="add install remove uninstall update check undo revert changes reset clean find search list info manual repair whats-new speech-rate mic-effects wifi braille fingerprint face game gethelp stophelp sighted-help feedback backup restore-files save-setup restore-setup service hardware linda-updates track app-updates desktop teamtalk-sounds community kids user-admin user-accessibility gui tour help"

  if [ "$COMP_CWORD" -eq 1 ]; then
    # shellcheck disable=SC2207
    COMPREPLY=( $(compgen -W "$commands" -- "$cur") )
    return 0
  fi

  case "${COMP_WORDS[1]}" in
    add|install|remove|uninstall)
      if [ -r /etc/sona/programs.json ]; then
        local ids
        ids=$(python3 -c 'import json; d = json.load(open("/etc/sona/programs.json")); print(" ".join(p["id"] for p in d.get("programs", []) if p.get("id")))' 2>/dev/null)
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "$ids" -- "$cur") )
      fi
      ;;
    reset)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "keep-files everything" -- "$cur") )
      fi
      ;;
    speech-rate)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "pick 10 20 30 40 50 60 70 80 90 100" -- "$cur") )
      fi
      ;;
    mic-effects)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "status list on off strength hear" -- "$cur") )
      elif [ "$COMP_CWORD" -eq 3 ]; then
        case "$prev" in
          on) words="noise echo volume none robot deep high chipmunk hall radio" ;;
          off) words="all noise echo volume voice hear" ;;
          strength) words="noise volume voice" ;;
          hear) words="on off" ;;
          *) words="" ;;
        esac
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "$words" -- "$cur") )
      elif [ "$COMP_CWORD" -eq 4 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "light medium strong" -- "$cur") )
      fi
      ;;
    community)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "list search install remove update submit" -- "$cur") )
      elif [ "$COMP_CWORD" -eq 3 ]; then
        case "$prev" in
          install|remove|update)
            local index="${XDG_CACHE_HOME:-$HOME/.cache}/sona/community/index.json"
            if [ -r "$index" ]; then
              words=$(python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); print(" ".join(p["name"] for p in d.get("programs", []) if p.get("name")))' "$index" 2>/dev/null)
              # shellcheck disable=SC2207
              COMPREPLY=( $(compgen -W "$words" -- "$cur") )
            fi
            ;;
        esac
      fi
      ;;
    braille)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "on off status" -- "$cur") )
      fi
      ;;
    user-admin|user-accessibility)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -u -- "$cur") )
      elif [ "$COMP_CWORD" -eq 3 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "on off" -- "$cur") )
      fi
      ;;
    linda-updates)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "direct sona status" -- "$cur") )
      fi
      ;;
    track)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "weekly daily status" -- "$cur") )
      fi
      ;;
    update|upgrade)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "apps core early flathub" -- "$cur") )
      fi
      ;;
    app-updates)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "on off status notices" -- "$cur") )
      elif [ "$COMP_CWORD" -eq 3 ] && [ "$prev" = notices ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "on off" -- "$cur") )
      fi
      ;;
    desktop)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "sona mate i3 kde lindeck add remove start" -- "$cur") )
      elif [ "$COMP_CWORD" -eq 3 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "sona mate i3 kde lindeck" -- "$cur") )
      fi
      ;;
    gui|window)
      if [ "$COMP_CWORD" -eq 2 ]; then
        # shellcheck disable=SC2207
        COMPREPLY=( $(compgen -W "--tab --update" -- "$cur") )
      fi
      ;;
    backup|restore-files|save-setup|restore-setup)
      # shellcheck disable=SC2207
      COMPREPLY=( $(compgen -d -- "$cur") )
      ;;
  esac
  return 0
}
complete -F _sona_complete sona

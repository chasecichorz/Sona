# dectalk-module.nix: DECtalk on a Sona computer, when added in Sona
# Manager (sona add dectalk). The engine is built from source on the
# computer itself (dectalk.nix says why). It becomes one more Speech
# Dispatcher engine, "dectalk-generic", for Linda's Speech Dispatcher
# choice, Orca, Fenrir and Sona Manager's Speech category:
#   - dectalk-speak takes Speech Dispatcher's voice, rate and volume and
#     the text, and streams DECtalk's speech straight to PipeWire (DECtalk
#     starts in about 45 ms and writes 20 seconds of speech in 50 ms);
#   - DECtalk's nine voices, each with a voice type of its own where
#     there is one, and a GenericLanguage line so "en-US" finds them (the
#     retro voices taught this: retro-voices-types.py);
#   - the dectalk-say command, for trying a voice in a terminal.

{ config, lib, pkgs, ... }:

let
  enabled = config.sona.programs.dectalk.enable;
  dectalk = pkgs.callPackage ./dectalk.nix { };

  # DECtalk's speaker numbers (src/dapi/src/api/ttsapi.h).
  voices = { paul = 0; betty = 1; harry = 2; frank = 3; dennis = 4;
             kit = 5; ursula = 6; rita = 7; wendy = 8; };

  speak = pkgs.writeShellScript "dectalk-speak" ''
    # dectalk-speak VOICE RATE VOLUME TEXT: RATE and VOLUME are Speech
    # Dispatcher's, from -100 to 100.
    voice=$(printf '%s' "$1" | ${pkgs.coreutils}/bin/tr '[:upper:]' '[:lower:]')
    case "$voice" in
      ${lib.concatStringsSep "\n      " (lib.mapAttrsToList (n: v: "${n}) speaker=${toString v} ;;") voices)}
      *) speaker=0 ;;
    esac
    rate=''${2:-0}; volume=''${3:-0}
    case "$rate" in (*[!0-9-]*|"") rate=0 ;; esac
    case "$volume" in (*[!0-9-]*|"") volume=0 ;; esac
    # 0 is DECtalk's usual 180 words a minute; -100 its slowest (75) and
    # 100 its fastest (600).
    if [ "$rate" -lt 0 ]; then wpm=$((180 + rate * 105 / 100))
    else wpm=$((180 + rate * 420 / 100)); fi
    vol=$(( (volume + 100) / 2 ))
    # Square brackets start DECtalk's own commands ([:np], [:phoneme on]):
    # text from a web page or a file must not give it commands.
    printf '%s\n' "$4" | ${pkgs.coreutils}/bin/tr '[]' '()' \
      | ${dectalk}/say -s "$speaker" -r "$wpm" -v "$vol" -fo stdout:raw - \
      | ${pkgs.pipewire}/bin/pw-play --raw --rate 11025 --channels 1 --format s16 -
  '';

  say = pkgs.writeShellScriptBin "dectalk-say" ''
    # dectalk-say [VOICE] TEXT: try a DECtalk voice (Paul, Betty, Harry,
    # Frank, Dennis, Kit, Ursula, Rita, Wendy).
    if [ $# -ge 2 ]; then exec ${speak} "$1" 0 60 "$2"; fi
    exec ${speak} paul 0 60 "$*"
  '';

  conf = pkgs.writeText "dectalk-generic.conf" ''
    # DECtalk for Speech Dispatcher (Sona: dectalk-module.nix).
    GenericExecuteSynth "${speak} '$VOICE' $RATE $VOLUME \'$DATA\'"
    GenericCmdDependency "${speak}"
    GenericDefaultCharset "utf-8"
    GenericRateForceInteger 1
    GenericVolumeForceInteger 1
    GenericLanguage "en" "en" "utf-8"
    # Speech Dispatcher keeps the last voice of each type: Dennis and Wendy
    # (chosen by name) first, the voices each type speaks after them.
    AddVoice "en" "MALE1" "Dennis"
    AddVoice "en" "FEMALE1" "Wendy"
    AddVoice "en" "MALE1" "Paul"
    AddVoice "en" "MALE2" "Harry"
    AddVoice "en" "MALE3" "Frank"
    AddVoice "en" "FEMALE1" "Betty"
    AddVoice "en" "FEMALE2" "Ursula"
    AddVoice "en" "FEMALE3" "Rita"
    AddVoice "en" "CHILD_FEMALE" "Kit"
    DefaultVoice "Paul"
  '';
in
{
  config = lib.mkIf enabled {
    environment.systemPackages = [ say ];
    services.speechd.config = lib.mkAfter ''
      AddModule "dectalk-generic" "sd_generic" "dectalk-generic.conf"
    '';
    environment.etc."speech-dispatcher/modules/dectalk-generic.conf".source = conf;
  };
}

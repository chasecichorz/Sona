# retro-voices-module.nix: Retro voices on a Sona computer, when added in
# Sona Manager (sona add retro-voices). The engines come from
# retro-voices.nix (the Retro TTS Pack, one copy for every account):
#   - Speech Dispatcher's settings name each engine (Sona's settings name
#     their engines, so Speech Dispatcher finds no others by itself), and
#     each engine's settings go in /etc/speech-dispatcher/modules;
#   - retro-tts-server, which keeps the engines ready so speech starts
#     quickly, runs for each person while they are logged in;
#   - the retro-tts command, for trying a voice in a terminal.

{ config, lib, pkgs, sonaApps, ... }:

let
  enabled = config.sona.programs.retro-voices.enable;
  retro-voices = pkgs.callPackage ./retro-voices.nix {
    retro-tts-pack = sonaApps.retro-tts-pack.packages.${pkgs.stdenv.hostPlatform.system}.default;
  };
  names = map (e: "${e}-generic") retro-voices.engines;
in
{
  config = lib.mkIf enabled {
    environment.systemPackages = [ retro-voices ];
    services.speechd.config = lib.mkAfter (lib.concatMapStrings (n: ''
      AddModule "${n}" "sd_generic" "${n}.conf"
    '') names);
    environment.etc = lib.listToAttrs (map (n: {
      name = "speech-dispatcher/modules/${n}.conf";
      value.source = "${retro-voices}/share/speech-dispatcher/modules/${n}.conf";
    }) names);
    systemd.user.services.retro-tts = {
      description = "Retro voices: keeps the old speech engines ready (Retro TTS Pack)";
      wantedBy = [ "default.target" ];
      serviceConfig = {
        ExecStart = "${retro-voices}/bin/retro-tts-server";
        Restart = "on-failure";
        RestartSec = 1;
        KillMode = "mixed";
        TimeoutStopSec = 3;
      };
    };
  };
}

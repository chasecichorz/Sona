# dectalk-pc-module.nix: DECtalk PC on a Sona computer, when added in Sona
# Manager (sona add dectalk-pc). The card comes from dectalk-pc.nix.
#   - Each of the sixteen releases of the DECtalk PC software is a Speech
#     Dispatcher engine of its own (dtpc1-40 ... dtpc1-46-gr), for Linda's
#     Speech Dispatcher choice, Orca, Fenrir and Sona Manager's Speech
#     category. One module program (sd_dtpc1) serves them all, and is only
#     loaded when one of them is first asked to speak.
#   - The same card as a synthesizer add-on for Linda (dtpc1), which
#     starts speaking sooner than through Speech Dispatcher: home.nix puts
#     it in each person's Linda add-ons, unless they installed their own.
# Try one in a terminal: spd-say -o dtpc1-46-us "Hello."

{ config, lib, pkgs, ... }:

let
  enabled = config.sona.programs.dectalk-pc.enable;
  dectalk-pc = pkgs.callPackage ./dectalk-pc.nix { };
in
{
  config = lib.mkIf enabled {
    services.speechd.config = lib.mkAfter (lib.concatMapStrings (n: ''
      AddModule "${n}" "${dectalk-pc}/libexec/speech-dispatcher-modules/sd_dtpc1" "${n}.conf"
    '') dectalk-pc.modules);
    environment.etc = lib.listToAttrs (map (n: {
      name = "speech-dispatcher/modules/${n}.conf";
      value.source = "${dectalk-pc}/etc/speech-dispatcher/modules/${n}.conf";
    }) dectalk-pc.modules);
  };
}

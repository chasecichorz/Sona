# dectalk-pc.nix: DECtalk PC, the 1991 DECtalk PC card, emulated: its
# 80C186 with the card's boot ROM, a megabyte of card memory, and the
# TMS320C15 speech processor, running sixteen releases of DIGITAL's DECtalk
# PC software (4.0 of 1992 to 4.6; US and British English, Spanish, Latin
# American Spanish and German). By Brandon Hennis, from his repository
# github.com/kc0usm-collab/dtpc1, one exact commit of it.
#
# Its own code is GPL-3.0 (the repository's LICENSE), the Unicorn emulator
# in it GPL-2.0, and the card's ROMs and the DECtalk PC software DIGITAL's,
# with DIGITAL's permission to use them free of charge as long as they are
# not sold and nothing is done with them for money (as its author says, in
# the repository's README). That is not free software, so as a whole it is
# marked unfree (redistributable). Like DECtalk (dectalk.nix: Chase allowed
# Sona to use it, 2026-12-21), it is never put in Sona's store of
# ready-built parts (ready-built.py) and is not carried on the install
# disc: each computer that adds it fetches and puts it together itself.
#
# Nothing fetched here may name a Nix store path: Nix refuses such a
# download ("fixed-output derivations must not reference store paths"), and
# then DECtalk PC can't be added anywhere it isn't already downloaded. Until
# December 23, 2026 the Unicorn emulator's libatomic.so.1 kept the text of
# an old /nix/store/...-glibc RUNPATH, and every computer that added it got
# "The change didn't work". The check (checks/dectalk-pc-test.py) looks.
#
# What is kept:
#   share/dectalk-pc/_dtpc1   the card (Python, with its own Linux build of
#                             the Unicorn emulator, the ROMs and the
#                             firmware)
#   share/dectalk-pc/sd_dtpc1 the speech-dispatcher module: one process for
#                             the session, sound streamed to the server as
#                             it is made, a stop in under a millisecond;
#                             one module per release (dtpc1-40 ...
#                             dtpc1-46-gr), each told its release by its
#                             configuration file
#   libexec/speech-dispatcher-modules/sd_dtpc1   what speech-dispatcher runs
#   etc/speech-dispatcher/modules/dtpc1-*.conf   one per release
#   share/linda/addons/dtpc1  the same card as a synthesizer add-on for
#                             Linda (dectalk-pc-module.nix and home.nix)

{ lib, stdenvNoCC, fetchFromGitHub, python3, runtimeShell
, sonaVersions ? import ./program-versions.nix lib }:

stdenvNoCC.mkDerivation (finalAttrs: {
  pname = "dectalk-pc";
  inherit (sonaVersions.dectalk-pc) version;

  # From Sona's copy of github.com/kc0usm-collab/dtpc1 (tools/mirrors.conf).
  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "dtpc1";
    inherit (sonaVersions.dectalk-pc) rev hash;
  };

  dontBuild = true;
  # The Unicorn library finds its libatomic beside itself ($ORIGIN), and
  # its bytes are the ones the card was checked with: left as they are.
  dontPatchELF = true;
  dontStrip = true;

  installPhase = ''
    runHook preInstall
    share=$out/share/dectalk-pc
    mkdir -p $share $out/libexec/speech-dispatcher-modules \
      $out/etc/speech-dispatcher/modules $out/share/linda/addons
    # The card itself (the module's _dtpc1 is a link to this one).
    cp -r dtpc1/synthDrivers/_dtpc1 $share/_dtpc1
    install -m644 dtpc1-speechd/sd_dtpc1 $share/sd_dtpc1
    cp dtpc1-speechd/modules/*.conf $out/etc/speech-dispatcher/modules/
    cat > $out/libexec/speech-dispatcher-modules/sd_dtpc1 <<EOF
    #!${runtimeShell}
    exec ${python3}/bin/python3 -I $share/sd_dtpc1 "\$@"
    EOF
    chmod 755 $out/libexec/speech-dispatcher-modules/sd_dtpc1
    # The Linda add-on, as it is in the repository.
    cp -r dtpc1 $out/share/linda/addons/dtpc1
    find $out -name __pycache__ -prune -exec rm -rf {} +
    for m in ${lib.concatStringsSep " " finalAttrs.passthru.modules}; do
      test -f $out/etc/speech-dispatcher/modules/$m.conf
    done
    runHook postInstall
  '';

  # The speech-dispatcher modules, one per release (dectalk-pc-module.nix
  # names each to speech-dispatcher). Written out rather than read from the
  # source, so that working out a system never has to fetch it; the build
  # checks that each has its configuration file.
  passthru.modules = [
    "dtpc1-40" "dtpc1-41" "dtpc1-41c" "dtpc1-42b" "dtpc1-42bb" "dtpc1-42c"
    "dtpc1-42cd" "dtpc1-45-us" "dtpc1-45-nws-us" "dtpc1-46-us"
    "dtpc1-46-nws-us" "dtpc1-46-uk" "dtpc1-46-sp" "dtpc1-46-la"
    "dtpc1-46-nws-la" "dtpc1-46-gr"
  ];

  meta = {
    description = "DECtalk PC card emulation, as speech-dispatcher voices and a Linda add-on";
    homepage = "https://github.com/kc0usm-collab/dtpc1";
    license = with lib.licenses; [ gpl3Only gpl2Only unfreeRedistributable ];
    platforms = [ "x86_64-linux" ];
  };
})

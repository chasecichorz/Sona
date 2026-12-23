# retro-voices.nix: the Retro TTS Pack's voices for every account on a
# Sona computer (Sona Manager: "Retro voices"; sona add retro-voices).
#
# The pack (github.com/devinprater/retro-tts-pack, by Devin Prater) brings
# old speech synthesizers to Speech Dispatcher. Its NixOS package
# (retro-tts-pack in flake.nix) holds every engine and the voice data it
# may fetch itself. Its own installer is made for one person at a time: it
# copies all of it, about 1.2 GB, into that person's home folder and
# builds parts with a C compiler there. Sona instead uses the one copy in
# the package for everyone, the way the pack's README says other NixOS
# integrations should:
#   - the parts the installer would build are built here: the quick
#     Speech Dispatcher client, TruVoice's tv_cli and the pause shortener;
#   - retro-tts (the command) and retro-tts-server (the renderer that keeps
#     the engines warm) are wrappers that point into the package, with the
#     same RETRO_TTS_* settings the installer writes;
#   - share/speech-dispatcher/modules has a NAME-generic.conf for each
#     engine that works without files the person must bring, calling the
#     quick client. sona.nix names them in Speech Dispatcher's settings and
#     starts retro-tts-server for each person (systemd user service).
#
# Engines: SAM, Atari ST Speech, BeSTspeech, Centigram TruVoice, Microsoft
# Sam, Mike and Mary (SAPI 5, and SAPI 4 with its modes), Microsoft David,
# Zira and Mark, and Apple's Tiger, Leopard and Lion voices (natively,
# through Panthera's host). The rest of the pack's engines need original
# files the person must obtain; this doesn't offer those.
#
# The Microsoft and Apple voice data are not free software. Nothing here
# is put in Sona's store of ready-built parts (sona.readyBuilt): each
# computer fetches them itself from the places the pack names.

{ lib, stdenv, python3, pipewire, retro-tts-pack }:

let
  pack = "${retro-tts-pack}/share/retro-tts-pack";
  # The engine names as Speech Dispatcher knows them (config/modules).
  engines = [
    "sam" "stspeech" "bestspeech" "truevoice" "microsoft-sapi5" "sapi4"
    "microsoft-speech-platform" "tigerspeech" "leopardspeech" "lionspeech"
  ];
in
stdenv.mkDerivation {
  pname = "sona-retro-voices";
  version = retro-tts-pack.version or "1";
  dontUnpack = true;

  buildPhase = ''
    runHook preBuild
    # The pack's build scripts work in their own folder: a writable copy.
    cp -r ${pack}/native native
    chmod -R u+w native
    $CC -O2 -Wall -o retro-tts-client ${pack}/app/retro_tts_client.c
    OUT=$PWD/opentv CC=$CC sh native/opentv/build.sh
    OUT=$PWD/audio CC=$CC sh native/audio/build.sh
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/lib $out/share/speech-dispatcher/modules
    install -m755 retro-tts-client $out/bin/retro-tts-client
    install -m755 opentv/tv_cli $out/bin/tv_cli
    install -m755 audio/libretro_audio.so $out/lib/libretro_audio.so

    # The settings the pack's installer writes, pointing into the package.
    cat > $out/share/retro-tts-env <<EOF
    export PYTHONPATH="${pack}/app/src:${pack}/vendor\''${PYTHONPATH:+:\$PYTHONPATH}"
    export LD_LIBRARY_PATH="${pack}/vendor/unicorn/lib\''${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
    export RETRO_TTS_BESTSPEECH_CLI=${pack}/bin/bst_cli
    export RETRO_TTS_AUDIO_LIB=$out/lib/libretro_audio.so
    export RETRO_TTS_TRUEVOICE_CLI=$out/bin/tv_cli
    export RETRO_TTS_MSSAM_CLI=${pack}/bin/sam_say
    export RETRO_TTS_MSSAM_DATA=${pack}/assets/mssam
    export RETRO_TTS_SAPI4_CLI=${pack}/bin/sapi4_speak
    export RETRO_TTS_SAPI4_DATA=${pack}/assets/sapi4
    export RETRO_TTS_ONECORE_CLI=${pack}/bin/zira_say
    export RETRO_TTS_ONECORE_DATA=${pack}/assets/onecore
    export RETRO_TTS_LEOPARD_HOST=${pack}/bin/panthera_host
    export RETRO_TTS_LEOPARD_BACKEND=native
    export RETRO_TTS_LEOPARD_TREE=${pack}/assets/leopardspeech/leopardspeech-data
    export RETRO_TTS_LEOPARD_VOICE=Alex
    export RETRO_TTS_TIGER_HOST=${pack}/bin/panthera_host
    export RETRO_TTS_TIGER_BACKEND=native
    export RETRO_TTS_TIGER_TREE=${pack}/assets/tigerspeech/tigerspeech-data
    export RETRO_TTS_TIGER_VOICE=Vicki
    export RETRO_TTS_LION_HOST=${pack}/bin/panthera_host
    export RETRO_TTS_LION_BACKEND=native
    export RETRO_TTS_LION_TREE=${pack}/assets/lionspeech/lionspeech-data
    export RETRO_TTS_LION_VOICE=Alex
    # The renderer plays TruVoice itself, with pw-play: a service's PATH
    # has no sound players, and TruVoice stayed silent.
    export PATH="${pipewire}/bin\''${PATH:+:\$PATH}"
    EOF

    for name in retro-tts:retro_tts.cli retro-tts-server:retro_tts.server; do
      cat > $out/bin/''${name%%:*} <<EOF
    #!${stdenv.shell}
    . $out/share/retro-tts-env
    exec ${python3}/bin/python3 -m ''${name#*:} "\$@"
    EOF
      chmod 755 $out/bin/''${name%%:*}
    done

    # Each engine's main voices get a voice type of their own
    # (retro-voices-types.py says why).
    for engine in ${lib.concatStringsSep " " engines}; do
      sed "s|retro-tts|$out/bin/retro-tts-client|g" \
        ${pack}/config/modules/$engine-generic.conf \
        | ${python3}/bin/python3 ${./retro-voices-types.py} $engine \
        > $out/share/speech-dispatcher/modules/$engine-generic.conf
    done
    runHook postInstall
  '';

  passthru = { inherit engines; };

  meta = {
    description = "Retro TTS Pack voices for Speech Dispatcher, for every account";
    homepage = "https://github.com/devinprater/retro-tts-pack";
    platforms = [ "x86_64-linux" ];
    mainProgram = "retro-tts";
  };
}

# codex.nix: Codex, OpenAI's AI helper for code (the command codex), as
# OpenAI itself builds it.
#
# NixOS builds Codex from its source. That takes hours, and its stable
# branch brings a new one only now and then: it had 0.171.0 while 0.180.0
# was out. OpenAI's own download is complete in itself, so it needs nothing
# from NixOS, takes a quarter less room (518 MB, not 691), and can be as new
# as OpenAI's. It comes from Sona's copy (tools/mirrors.conf); its version
# is in program-versions.json, and the daily refresh moves it. The check
# "codex-window" (checks/codex-real-test.py) proves each new one: Sona's
# Codex Window and GPT Window must still be able to talk with it.
#
# Codex would start a service of its own in the background, and say at its
# start that a newer Codex is out. NixOS's build leaves the first out, and
# Sona does the updating, so both are off in /etc/codex/config.toml
# (sona-tools.nix); a person can switch them on again in their own
# ~/.codex/config.toml. What no setting stops: the command "codex agents"
# puts a copy of Codex (494 MB) into ~/.codex, and leaves a service and
# something that updates that copy running ("codex app-server daemon stop"
# ends only the first; "codex agents --no-daemon" starts neither).

{ lib, stdenv, fetchurl, writeText, zstd, autoPatchelfHook, makeBinaryWrapper
, installShellFiles, versionCheckHook, pipewire
, sonaVersions ? import ./program-versions.nix lib }:

let
  # For the part that listens and speaks. It looks for the way to the sound
  # system in /usr, where NixOS has nothing, so it found no speaker and no
  # microphone. This shows it PipeWire, which knows the ones the person
  # chose. Codex clears nearly all settings before it starts that part, so
  # a wrapper around the part itself has to set this one.
  voiceSound = writeText "codex-voice-sound.conf" ''
    pcm_type.pipewire { lib "${pipewire}/lib/alsa-lib/libasound_module_pcm_pipewire.so" }
    ctl_type.pipewire { lib "${pipewire}/lib/alsa-lib/libasound_module_ctl_pipewire.so" }
    pcm.!default {
      type pipewire
      hint {
        show on
        description "The speaker and microphone chosen in Sona"
      }
    }
    ctl.!default { type pipewire }
  '';
in
stdenv.mkDerivation {
  pname = "codex";
  inherit (sonaVersions.codex) version;

  src = fetchurl {
    url = "https://github.com/sona-linux/codex-releases/releases/download/rust-v${sonaVersions.codex.version}/codex-package-x86_64-unknown-linux-musl.tar.zst";
    inherit (sonaVersions.codex) hash;
  };
  sourceRoot = ".";

  nativeBuildInputs = [ zstd autoPatchelfHook makeBinaryWrapper installShellFiles ];
  buildInputs = [ stdenv.cc.cc.lib ];
  dontConfigure = true;
  dontBuild = true;
  dontStrip = true;
  dontAutoPatchelf = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out
    cp -a bin codex-path codex-resources codex-package.json $out/
    runHook postInstall
  '';

  postInstall = ''
    export HOME=$TMPDIR CODEX_HOME=$TMPDIR
    installShellCompletion --cmd codex \
      --bash <($out/bin/codex completion bash) \
      --fish <($out/bin/codex completion fish) \
      --zsh <($out/bin/codex completion zsh)
  '';

  # Only the part that listens and speaks needs anything of the system; the
  # rest stays as it came.
  postFixup = ''
    autoPatchelf $out/codex-resources/voice
    wrapProgram $out/codex-resources/voice/bin/codex-voice-host \
      --set-default ALSA_CONFIG_PATH ${voiceSound}
  '';

  doInstallCheck = true;
  nativeInstallCheckInputs = [ versionCheckHook ];

  meta = {
    description = "OpenAI's AI helper for code, in the terminal";
    homepage = "https://github.com/openai/codex";
    changelog = "https://github.com/openai/codex/releases";
    license = lib.licenses.asl20;
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    platforms = [ "x86_64-linux" ];
    mainProgram = "codex";
  };
}

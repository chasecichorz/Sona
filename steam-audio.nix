# steam-audio.nix: Valve's open-source Steam Audio C library (libphonon,
# Apache 2.0), for binaural 3D HRTF headphone audio in Sona MUD and Sona's
# audio games.

{
  lib,
  stdenv,
  fetchzip,
  autoPatchelfHook,
  sonaVersions ? import ./program-versions.nix lib,
}:

stdenv.mkDerivation rec {
  pname = "steam-audio";
  inherit (sonaVersions.steam-audio) version;

  # From Sona's copy (github.com/sona-linux/steam-audio-releases, tools/mirrors.conf)
  # of Valve's release files (github.com/ValveSoftware/steam-audio).
  # The version is in program-versions.json; the daily refresh moves it.
  src = fetchzip {
    url = "https://github.com/sona-linux/steam-audio-releases/releases/download/v${version}/steamaudio_${version}.zip";
    inherit (sonaVersions.steam-audio) hash;
  };

  nativeBuildInputs = [ autoPatchelfHook ];
  buildInputs = [ stdenv.cc.cc.lib ];

  dontBuild = true;
  dontConfigure = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/include $out/lib
    cp -r include/*.h $out/include/
    install -Dm755 lib/linux-x64/libphonon.so $out/lib/libphonon.so
    runHook postInstall
  '';

  meta = {
    description = "Valve Steam Audio C SDK (binaural HRTF spatial audio)";
    homepage = "https://valvesoftware.github.io/steam-audio/";
    license = lib.licenses.asl20;
    platforms = [ "x86_64-linux" ];
  };
}

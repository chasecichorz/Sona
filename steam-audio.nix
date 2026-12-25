# steam-audio.nix: Valve's open-source Steam Audio C library (libphonon,
# Apache 2.0), for binaural 3D HRTF headphone audio in Sona MUD and Sona's
# audio games.

{
  lib,
  stdenv,
  fetchzip,
  autoPatchelfHook,
  spdx-license-list-data,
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
    # Sona passes this on ready-built (ready-built.nix): 40 MB instead of
    # Valve's 180 MB file with every other system's too. So its license and
    # its thanks to others go along.
    install -Dm644 ${spdx-license-list-data.text}/text/Apache-2.0.txt $out/share/doc/steam-audio/LICENSE
    install -Dm644 THIRDPARTY.md -t $out/share/doc/steam-audio
    runHook postInstall
  '';

  meta = {
    description = "Valve Steam Audio C SDK (binaural HRTF spatial audio)";
    homepage = "https://valvesoftware.github.io/steam-audio/";
    license = lib.licenses.asl20;
    platforms = [ "x86_64-linux" ];
  };
}

# steam-audio.nix: Valve's open-source Steam Audio C library (libphonon,
# Apache 2.0), for binaural 3D HRTF headphone audio in Sona MUD and Sona's
# audio games.

{
  lib,
  stdenv,
  fetchzip,
  autoPatchelfHook,
}:

stdenv.mkDerivation rec {
  pname = "steam-audio";
  version = "4.8.1";

  # From Sona's copy (github.com/sona-linux/steam-audio-releases, tools/mirrors.conf)
  # of Valve's release files (github.com/ValveSoftware/steam-audio). For a new version: change "version",
  # put in the hash of upstream's file (nix store prefetch-file --unpack URL), then run
  # tools/sync-mirrors.sh steam-audio-releases, which copies the file there
  # if its hash is the one here.
  src = fetchzip {
    url = "https://github.com/sona-linux/steam-audio-releases/releases/download/v${version}/steamaudio_${version}.zip";
    hash = "sha256-bVrQsP70sH7YDdJqcWqoGYKMh1J2uaXyX+znzp6dZMA=";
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

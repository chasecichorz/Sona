# Sona MUD: native Linux accessible MUD and MOO client with Valve Steam Audio
# 3D HRTF spatial audio (libphonon) and MUSHclient / MUSH-Z soundpack support.
{ lib, stdenv, python3, gtk3, gobject-introspection, wrapGAppsHook3
, steam-audio, libsndfile, libpulseaudio, speechd, innoextract }:

let
  python = python3.withPackages (ps: [ ps.pygobject3 ps.lupa ]);
in
stdenv.mkDerivation {
  pname = "sona-mud";
  version = "1.0";
  src = ./.;

  nativeBuildInputs = [ gobject-introspection wrapGAppsHook3 ];
  buildInputs = [ gtk3 python steam-audio libsndfile libpulseaudio ];
  dontWrapGApps = true;

  buildPhase = ''
    runHook preBuild
    $CC -O2 -Wall -Wextra -Werror -shared -fPIC \
      -I${steam-audio}/include \
      -o libsonamudaudio.so audio_engine.c \
      -L${steam-audio}/lib -Wl,-rpath,${steam-audio}/lib \
      -lphonon -lsndfile -lpulse-simple -lpulse -lpthread -lm
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    install -Dm755 libsonamudaudio.so $out/lib/libsonamudaudio.so
    mkdir -p $out/lib/sona-mud
    cp -r sonamud $out/lib/sona-mud/
    install -Dm755 sona-mud $out/bin/sona-mud
    substituteInPlace $out/bin/sona-mud \
      --replace-fail "#!/usr/bin/env python3" "#!${python}/bin/python3"
    install -Dm644 sona-mud.desktop $out/share/applications/sona-mud.desktop
    runHook postInstall
  '';

  postFixup = ''
    wrapProgram $out/bin/sona-mud "''${gappsWrapperArgs[@]}" \
      --prefix PYTHONPATH : "$out/lib/sona-mud" \
      --set SONA_MUD_AUDIO_LIB "$out/lib/libsonamudaudio.so" \
      --suffix PATH : "${lib.makeBinPath [ speechd innoextract ]}"
  '';

  passthru = {
    inherit python steam-audio;
  };

  meta = {
    description = "Accessible Linux-native MUD and MOO client with Steam Audio 3D HRTF and MUSHclient soundpack support";
    homepage = "https://github.com/chasecichorz/Sona/tree/main/sona-mud";
    mainProgram = "sona-mud";
    license = lib.licenses.gpl3Plus;
    platforms = [ "x86_64-linux" ];
  };
}

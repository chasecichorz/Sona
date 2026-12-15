# Sona Media Center: the window (Python and GTK 3). mpv plays radio,
# podcasts and music; VLC plays audio CDs, and anything mpv can't;
# pianobar plays Pandora; cdparanoia and ffmpeg rip CDs; yt-dlp finds and
# downloads YouTube; go-librespot plays Spotify (or steers Spotify's own app,
# on an Xvfb display nobody sees, clicked with xdotool); spd-say speaks.
{ lib, stdenv, fetchFromGitHub, python3, gtk3, gobject-introspection, wrapGAppsHook3
, mpv, vlc, pianobar, cdparanoia, ffmpeg-headless, yt-dlp, util-linux, speechd
, go-librespot, xvfb, xdotool }:

let
  # Spotify search needs go-librespot 0.10.8 or newer (its own /search,
  # instead of Spotify's public Web API, which turns shared sign ins away
  # with "too many searches"). Until NixOS has it, build it here.
  go-librespot' =
    if lib.versionAtLeast go-librespot.version "0.10.8" then go-librespot
    else go-librespot.overrideAttrs (old: rec {
      version = "0.10.8";
      src = fetchFromGitHub {
        owner = "devgianlu";
        repo = "go-librespot";
        rev = "v${version}";
        hash = "sha256-jPoCg93PvlWGI16YE4Th27izpseAVs84oxRFTg44eDE=";
      };
      vendorHash = "sha256-CZI3Xv1N5dZ0YV9le7mw3+awgRC2SPLxwCbS/0464+E=";
    });
  # discid reads a CD's table of contents for MusicBrainz; mutagen reads
  # music files' tags; yt-dlp's cookie reader takes the Bandcamp sign in
  # from your web browser; websockets talks to the Firefox window Apple
  # Music plays in.
  python = python3.withPackages (ps: [ ps.pygobject3 ps.discid ps.mutagen ps.yt-dlp ps.websockets ]);
in
stdenv.mkDerivation {
  pname = "sona-media-center";
  version = "2.0";
  src = ./.;

  nativeBuildInputs = [ gobject-introspection wrapGAppsHook3 ];
  buildInputs = [ gtk3 python ];
  dontWrapGApps = true;

  installPhase = ''
    runHook preInstall
    install -Dm755 sona-media-center $out/bin/sona-media-center
    install -Dm755 sona-media-center-pandora-event $out/bin/sona-media-center-pandora-event
    substituteInPlace $out/bin/sona-media-center \
      --replace-fail "#!/usr/bin/env python3" "#!${python}/bin/python3"
    install -Dm644 sona-media-center.desktop $out/share/applications/sona-media-center.desktop
    install -Dm644 README.md $out/share/doc/sona-media-center/README.md
    runHook postInstall
  '';

  postFixup = ''
    # speechd, not speechd-minimal: that one is only the library, with no
    # spd-say in it.
    wrapProgram $out/bin/sona-media-center "''${gappsWrapperArgs[@]}" \
      --prefix PATH : ${lib.makeBinPath [ mpv vlc pianobar cdparanoia ffmpeg-headless yt-dlp go-librespot' xvfb xdotool ]} \
      --suffix PATH : ${lib.makeBinPath [ util-linux speechd ]} \
      --set SONA_MEDIA_EVENT_HELPER $out/bin/sona-media-center-pandora-event
    # Sona Radio's command, for anyone (or any keyboard shortcut) still
    # using the old name.
    ln -s sona-media-center $out/bin/sona-radio
  '';

  meta = {
    description = "Radio, podcasts, YouTube, music, audiobooks and CDs in one accessible window";
    homepage = "https://github.com/chasecichorz/Sona/tree/main/sona-media-center";
    mainProgram = "sona-media-center";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
  };
}

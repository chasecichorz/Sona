# sona-chat-engine.nix: Sona Chat's engine for Linux, the Mumble client
# under Sona Chat's window (barnard-window.nix).
#
# It is built from Chase's Sona Chat (github.com/chasecichorz/sona-chat, the
# "sona-chat" input in flake.nix), from the same core the Windows window
# (SonaChat.exe) is built on: the connection, stereo sound both ways,
# RNNoise noise suppression, stereo file playback, recording, event sounds,
# channels, channel passwords, roles and permissions and Barnard's actions
# menu. Since December 23, 2026 the window drives it over a control link,
# instead of a terminal Barnard on a hidden terminal (barnard.nix is now
# only for people who want Barnard in the terminal). It keeps the person's
# settings where Barnard keeps them (~/.barnard.toml), so both share them.
#
# vendorHash is the same as barnard.nix's (the same Go modules). When
# they change, set it to "" and rebuild; Nix prints the right one.

{
  lib,
  buildGoModule,
  pkg-config,
  openal,
  libopus,
  opusfile,
  rnnoise,
  libogg,
  makeWrapper,
  ffmpeg-headless,
  src,
}:

buildGoModule {
  pname = "sona-chat-engine";
  version = "sona-chat";

  inherit src;
  vendorHash = "sha256-jIksvqa4zUesSIOzCPBK+Wj+3m6dhSrv13Bh/j9ESlU=";

  subPackages = [ "cmd/sona-chat-engine" ];

  nativeBuildInputs = [ pkg-config makeWrapper ];
  buildInputs = [ openal libopus opusfile libogg rnnoise ];

  # ffmpeg reads sound files to play into a channel and writes FLAC and
  # Opus recordings (WAV needs nothing). A computer's own comes first.
  postInstall = ''
    wrapProgram $out/bin/sona-chat-engine \
      --suffix PATH : ${lib.makeBinPath [ ffmpeg-headless ]}
  '';

  # Its tests need a Mumble server: Sona's check chat-window runs it.
  doCheck = false;

  meta = {
    description = "Sona Chat's engine: Mumble voice chat for Sona Chat's window and for scripts";
    homepage = "https://github.com/chasecichorz/sona-chat";
    license = lib.licenses.gpl2Only;
    platforms = lib.platforms.linux;
    mainProgram = "sona-chat-engine";
  };
}

# barnard.nix: the recipe for Barnard, a talking-friendly terminal client
# for Mumble voice chat, as Sona Chat.
#
# NixOS doesn't have Barnard, so it is built here, from Chase's Sona Chat
# (github.com/chasecichorz/sona-chat, the "sona-chat" input in flake.nix):
# Storm Dragon's continuation of Barnard (git.stormux.org/storm/barnard)
# with Sona's changes, the same code Sona Chat for Windows is built from.
# It is written in Go, and uses OpenAL for sound, Opus for Mumble's voice
# and RNNoise for noise suppression.
#
# Sona's changes live there now (they were patches here until December
# 20, 2026): the event sounds work and a chat message can never run as a
# command; the control link (--gui-fd, gui.go) that Sona Chat's window
# (sona-barnard) drives; channel passwords, channel information, position
# and links (channels.go).
#
# Sona's daily version refresh brings in new Sona Chat versions. When its
# Go modules change, vendorHash must be set again: set it to "" and
# rebuild; Nix prints the right one.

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
  openssl,
  sox,
  coreutils,
  runtimeShell,
  gnused,
  gnugrep,
  getent,
  src,
}:

buildGoModule {
  pname = "barnard";
  version = "sona-chat";

  inherit src;
  vendorHash = "sha256-jIksvqa4zUesSIOzCPBK+Wj+3m6dhSrv13Bh/j9ESlU=";

  # barnard itself and barnard-ui, as Barnard's own build-barnard.sh builds.
  subPackages = [ "." "cmd/barnard-ui" ];

  # Saved notify commands that name the usual place of the sound script
  # (/usr/share/barnard, which NixOS does not have) run the copy
  # installed here, and so does Barnard's default.
  ldflags = [ "-X main.soundScript=${placeholder "out"}/share/barnard/barnard-sound.sh" ];
  postPatch = ''
    substituteInPlace config/notification_unix.go \
      --replace-fail "/usr/share/barnard/barnard-sound.sh" "$out/share/barnard/barnard-sound.sh"
  '';

  nativeBuildInputs = [ pkg-config makeWrapper ];
  buildInputs = [ openal libopus opusfile libogg rnnoise ];

  # The sounds (sox's play); spoken notices are left off, because the
  # screen reader already reads Barnard's window (the script's notify=0
  # meant "on").
  postInstall = ''
    install -Dm755 extras/barnard-sound.sh $out/share/barnard/barnard-sound.sh
    substituteInPlace $out/share/barnard/barnard-sound.sh \
      --replace-fail "notify=0" "notify=" \
      --replace-fail "#!/bin/bash" "#!${runtimeShell}"
    wrapProgram $out/share/barnard/barnard-sound.sh \
      --prefix PATH : ${lib.makeBinPath [ sox coreutils ]}
    # barnard-ui runs openssl to generate, view and import client certificates.
    # sona-voice-chat (voice-chat/): Barnard in the terminal straight onto
    # Sona's Mumble server, with Sona's starting settings the first time.
    # Its own menu entry went on December 20, 2026: Sona Chat's window
    # lists Sona's server first.
    install -Dm755 ${./voice-chat/sona-voice-chat} $out/bin/sona-voice-chat
    install -Dm644 ${./voice-chat/barnard.toml} $out/share/sona-voice-chat/barnard.toml
    wrapProgram $out/bin/sona-voice-chat \
      --prefix PATH : ${lib.makeBinPath [ coreutils gnused gnugrep getent ]}:$out/bin \
      --set-default SONA_VOICE_TEMPLATE $out/share/sona-voice-chat/barnard.toml
    wrapProgram $out/bin/barnard-ui \
      --prefix PATH : ${lib.makeBinPath [ openssl ]}
  '';

  # Its tests need a sound card and a Mumble server.
  doCheck = false;

  meta = {
    description = "Terminal client for Mumble voice chat, made for screen reader users";
    homepage = "https://git.stormux.org/storm/barnard";
    license = lib.licenses.gpl2Only;
    platforms = lib.platforms.linux;
    mainProgram = "barnard";
  };
}

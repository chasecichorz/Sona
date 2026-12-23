# cthulhu.nix: Cthulhu, Storm Dragon's screen reader (git.stormux.org,
# GPL 3), a third choice next to Linda and Orca (reader.nix; Sona Manager,
# Speech, Screen reader; Control+Alt+C). NixOS doesn't have it, so it is
# built here. It is written in Go, with GTK, at-spi, GStreamer for its
# sounds, liblouis and BRLTTY for braille, and talks to speech-dispatcher
# itself.
#
# To update: change "rev" to a newer commit or release, set both hashes to
# "" and rebuild; Nix prints the right ones.
#
# Its settings are in ~/.local/share/cthulhu (user-settings-go.toml), and
# its add-ons, tentacles, in the list tentacles.toml there. Never start it
# with --tentacles or --no-tentacles: they set that list aside.
{
  lib,
  buildGoModule,
  go_1_27,
  fetchgit,
  pkg-config,
  makeWrapper,
  wrapGAppsHook3,
  gtk3,
  glib,
  at-spi2-core,
  gst_all_1,
  liblouis,
  brltty,
  libx11,
  libxtst,
  libxi,
  libxfixes,
  libxres,
  libxkbcommon,
  xclip,
  git,
  tesseract,
}:

let
  # OCR: English only. Full tesseract with every language adds about 1 GB.
  tesseractEng = tesseract.override { enableLanguages = [ "eng" ]; };
in
(buildGoModule.override { go = go_1_27; }) rec {
  pname = "cthulhu";
  version = "2026.12.09-unstable-2026-12-09";

  # From Sona's copy of git.stormux.org/storm/cthulhu (tools/mirrors.conf).
  src = fetchgit {
    url = "https://github.com/sona-linux/cthulhu.git";
    rev = "ce3e4c7aca1831d52254a086acd6d724f3a81e69";
    hash = "sha256-kPgNylOivSntPiyZf//zKJG4CZGCeIL0dVcV3QRT6k8=";
  };

  vendorHash = "sha256-98YSHmfb73tDqUJlUFuIK1qsHBADkQFZ59WubtE0Fs4=";

  subPackages = [
    "cmd/cthulhu"
    "cmd/cthulhu-braille"
    "cmd/cthulhu-input-helper"
  ];
  # cthulhu-braille needs the brlapi tag; harmless for the other two.
  tags = [ "brlapi" ];

  env.CGO_ENABLED = "1";
  ldflags = [ "-s" "-w" ];

  nativeBuildInputs = [ pkg-config makeWrapper wrapGAppsHook3 ];
  buildInputs = [
    gtk3
    glib
    at-spi2-core
    gst_all_1.gstreamer
    gst_all_1.gst-plugins-base
    gst_all_1.gst-plugins-good
    liblouis
    brltty
    libxkbcommon
    libx11
    libxtst
    libxi
    libxfixes
    libxres
  ];

  # Upstream tests start a private D-Bus session; never in the Nix sandbox.
  doCheck = false;

  # Helpers are looked up next to the executable (os.Executable), so the
  # wrapper must keep them in the same bin directory, which it does.
  dontWrapGApps = true;
  postFixup = ''
    wrapProgram $out/bin/cthulhu \
      "''${gappsWrapperArgs[@]}" \
      --prefix PATH : ${lib.makeBinPath [ xclip git tesseractEng ]}
  '';

  postInstall = ''
    install -Dm644 LICENSE $out/share/licenses/cthulhu/LICENSE
    install -Dm644 AUTHORS $out/share/doc/cthulhu/AUTHORS
  '';

  meta = {
    description = "Desktop-agnostic screen reader with speech, Braille and Tentacle support";
    homepage = "https://git.stormux.org/storm/cthulhu";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
    mainProgram = "cthulhu";
  };
}

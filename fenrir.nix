# fenrir.nix: the recipe for Fenrir, the console screen reader.
#
# NixOS's "fenrir" package is an unrelated tool, so Fenrir is built here
# from Storm Dragon's source on git.stormux.org. It is written in Go, and
# uses libevdev (the keyboard), libvterm and X11, and ALSA.
#
# Fenrir looks for its sounds and scripts in /usr/share, which NixOS
# doesn't have, so those paths are pointed at this package. Its settings
# go in /etc/fenrirscreenreader (sona.nix copies them there the first time,
# so they can be changed).
#
# Its version is in program-versions.json; the daily refresh moves it, after
# the virtual machine test heard it speak (tools/refresh-programs.py).

{
  lib,
  buildGoModule,
  fetchgit,
  pkg-config,
  libevdev,
  libx11,
  libvterm-neovim,
  alsa-lib,
  sonaVersions ? import ./program-versions.nix lib,
}:

buildGoModule (finalAttrs: {
  pname = "fenrir";
  inherit (sonaVersions.fenrir) version vendorHash;

  # From Sona's copy of git.stormux.org/storm/fenrir (tools/mirrors.conf).
  src = fetchgit {
    url = "https://github.com/sona-linux/fenrir.git";
    inherit (sonaVersions.fenrir) rev hash;
  };

  subPackages = [ "cmd/fenrir" ];

  nativeBuildInputs = [ pkg-config ];
  buildInputs = [ libevdev libx11 libvterm-neovim alsa-lib ];

  # Its tests need a console, keyboards and a sound server.
  doCheck = false;

  postPatch = ''
    for f in $(grep -rl -e /usr/share/fenrirscreenreader -e /usr/share/sounds/fenrir --include='*.go' --include='*.toml' .); do
      substituteInPlace "$f" \
        --replace-quiet /usr/share/sounds/fenrirscreenreader "$out/share/sounds/fenrirscreenreader" \
        --replace-quiet /usr/share/sounds/fenrir "$out/share/sounds/fenrirscreenreader" \
        --replace-quiet /usr/share/fenrirscreenreader "$out/share/fenrirscreenreader"
    done
  '';

  postInstall = ''
    mkdir -p $out/etc/fenrirscreenreader $out/share/sounds/fenrirscreenreader $out/share/fenrirscreenreader
    cp -r config/settings config/keyboard config/punctuation $out/etc/fenrirscreenreader/
    cp -r config/sound/. $out/share/sounds/fenrirscreenreader/
    cp -r config/scripts $out/share/fenrirscreenreader/
    install -Dm644 docs/fenrir.1 $out/share/man/man1/fenrir.1
  '';

  meta = {
    description = "Console screen reader for Linux";
    homepage = "https://git.stormux.org/storm/fenrir";
    license = lib.licenses.gpl3Only;
    platforms = lib.platforms.linux;
    mainProgram = "fenrir";
  };
})

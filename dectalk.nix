# dectalk.nix: DECtalk, the classic speech synthesizer (Perfect Paul,
# Beautiful Betty and the others), built from the source kept at
# github.com/dectalk/dectalk (its develop branch: the Linux build).
#
# DECtalk's licence is Fonix's own, not a free one. Chase allowed Sona to
# use it built from that source (2026-12-21). So, like the Microsoft and
# Apple voices of the retro pack, it is never put in Sona's store of
# ready-built parts: each computer builds it itself.
#
# What is kept: the engine (lib/libtts.so, with US and UK English,
# Spanish, Latin American Spanish, German and French), its dictionaries
# and DECtalk.conf, and the say sample program, which can stream the
# speech out (-fo stdout:raw).

{ lib, stdenv, fetchFromGitHub, autoconf, automake, pkg-config, libpulseaudio, alsa-lib }:

stdenv.mkDerivation {
  pname = "dectalk";
  version = "4.99-unstable-2026-10-08";

  # From Sona's copy of github.com/dectalk/dectalk (tools/mirrors.conf).
  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "dectalk";
    rev = "986ea12ec8dac85881394d7bd7daf1f1d5098b9a";
    hash = "sha256-/6IaMJoTeIAXopqVdo65Tgi+Ldtw768lFK9RiBMFhY4=";
  };

  nativeBuildInputs = [ autoconf automake pkg-config ];
  buildInputs = [ libpulseaudio alsa-lib ];

  # configure.ac asks git for the version, and the source here is no git
  # checkout: an empty version makes autoconf look for a file named DECtalk.
  postPatch = ''
    substituteInPlace src/configure.ac \
      --replace-fail "m4_esyscmd_s(echo \$(git describe --always)\$(git status --porcelain | awk '{if (\$1 == \"M\") {print \"-dirty\";exit}}'))" "4.99"
  '';

  preConfigure = ''
    cd src
    sh ./autogen.sh
  '';

  buildPhase = ''
    runHook preBuild
    make
    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    # Only what speaking needs. Not the manuals (37 MB), the developer
    # tools, headers and sample sources, the pictures of its old window,
    # or the build's own links in usr/bin (they point where it was built).
    mkdir -p $out
    cp -r ../dist/say ../dist/DECtalk.conf ../dist/README ../dist/dic ../dist/lib $out/
    runHook postInstall
  '';

  meta = {
    description = "DECtalk speech synthesizer, built from source";
    homepage = "https://github.com/dectalk/dectalk";
    license = lib.licenses.unfree;
    platforms = [ "x86_64-linux" "aarch64-linux" ];
  };
}

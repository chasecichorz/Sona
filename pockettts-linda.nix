# Pocket TTS for Linda: Kyutai's small neural voice (the pocket-tts
# program, which people add in Sona Manager) as a voice of Linda itself.
# The add-on starts the installed pocket-tts in a helper process with that
# program's own Python, and does rate and pitch with Sonic. It brings
# Jason's voice (a ready-made Pocket TTS voice, shared by its speaker), and
# reads a person's own voices from ~/.local/share/pocket-tts-voices.
#
# From Sona's copy of github.com/kb3icc/pockettts-linda (tools/mirrors.conf).
# Its version is in program-versions.json; the daily refresh moves it.
# That repository has a build of Sonic in it; Sona uses its own instead. The
# other one is taken out while fetching: it was made on a Sona computer and
# names a folder of the Nix store (its glibc), and Nix refuses a download
# with such a name in it ("fixed-output derivations must not reference
# store paths"). Then nobody could add pocket-tts.
#
#   share/linda/addons/pocketTTS   the add-on, as Linda wants it
#                                  (home.nix puts it in place)
{ lib, stdenvNoCC, fetchFromGitHub, sonic
, sonaVersions ? import ./program-versions.nix lib }:

stdenvNoCC.mkDerivation {
  pname = "linda-addon-pockettts";
  inherit (sonaVersions.pockettts-linda) version;

  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "pockettts-linda";
    inherit (sonaVersions.pockettts-linda) rev hash;
    postFetch = "rm -f $out/addon/synthDrivers/pockettts/libsonic.so";
  };

  dontBuild = true;

  installPhase = ''
    runHook preInstall
    addon=$out/share/linda/addons/pocketTTS
    mkdir -p $out/share/linda/addons
    cp -r addon $addon
    chmod -R u+w $addon
    install -m644 ${sonic}/lib/libsonic.so $addon/synthDrivers/pockettts/libsonic.so
    find $out -name __pycache__ -prune -exec rm -rf {} +
    test -f $addon/manifest.ini
    test -f $addon/synthDrivers/pockettts/worker.py
    test -f $addon/synthDrivers/pockettts/_find.py
    ls $addon/synthDrivers/pockettts/voices/*.safetensors
    runHook postInstall
  '';
}

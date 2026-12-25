# Pocket TTS for Linda: Kyutai's small neural voice (the pocket-tts
# program, which people add in Sona Manager) as a voice of Linda itself.
# The add-on starts the installed pocket-tts in a helper process with that
# program's own Python, and does rate and pitch with Sonic. It brings
# Jason's voice (a ready-made Pocket TTS voice, shared by its speaker), and
# reads a person's own voices from ~/.local/share/pocket-tts-voices.
#
# From Sona's copy of github.com/kb3icc/pockettts-linda (tools/mirrors.conf).
# That repository has a build of Sonic in it; Sona uses its own instead.
#
#   share/linda/addons/pocketTTS   the add-on, as Linda wants it
#                                  (home.nix puts it in place)
{ stdenvNoCC, fetchFromGitHub, sonic }:

stdenvNoCC.mkDerivation {
  pname = "linda-addon-pockettts";
  version = "0.3.0";

  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "pockettts-linda";
    rev = "162d17b1f01ba1f05441216955153d1e9933243d";
    hash = "sha256-1qSpCdubE59cQHxJSPoASy+KstHbrF38BmlVNDVWHnU=";
  };

  dontBuild = true;

  installPhase = ''
    runHook preInstall
    addon=$out/share/linda/addons/pocketTTS
    mkdir -p $out/share/linda/addons
    cp -r addon $addon
    chmod -R u+w $addon
    rm $addon/synthDrivers/pockettts/libsonic.so
    install -m644 ${sonic}/lib/libsonic.so $addon/synthDrivers/pockettts/libsonic.so
    find $out -name __pycache__ -prune -exec rm -rf {} +
    test -f $addon/manifest.ini
    test -f $addon/synthDrivers/pockettts/worker.py
    test -f $addon/synthDrivers/pockettts/_find.py
    ls $addon/synthDrivers/pockettts/voices/*.safetensors
    runHook postInstall
  '';
}

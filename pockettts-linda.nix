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
  version = "0.2.0";

  src = fetchFromGitHub {
    owner = "sona-linux";
    repo = "pockettts-linda";
    rev = "49dc88c18ddf8aacf33d4a9bacbec805a65ee558";
    hash = "sha256-ZoPA2Lnjs7B6vnrqMTCvg8gJQ1d9fh+df+AloJI0OC8=";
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
    ls $addon/synthDrivers/pockettts/voices/*.safetensors
    runHook postInstall
  '';
}

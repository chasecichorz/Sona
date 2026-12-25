# open-world.nix: Open World, Josh and Carol's accessible driving and life
# game (github.com/sona-groop/open-world, AGPL-3.0-or-later).
#
# Why Sona builds it here and not from the game's own default.nix: almost
# all of the game is its sounds, about 2 GB in 604 files, and the code is a
# few hundred kilobytes. As a flake input the whole repository had to be
# downloaded during every update's evaluation, on every Sona computer, each
# time the game changed, even before anything was built and even on
# computers without the game (December 16, 2026: about 45 minutes on a slow
# line). Now:
#   - nothing is downloaded to evaluate Sona;
#   - the code and the sounds are two separate downloads, each named only by
#     its contents (fixed-output fetchgit). When an update changes the code
#     but not the sounds, the sounds keep the same store path, so nobody
#     downloads them again;
#   - the finished game is in Sona's store of ready-built parts
#     (sona.readyBuilt), so computers get it from sonalinux.com.
#
# Which version: open-world.json (rev, version and the two fingerprints).
# tools/update-open-world.sh brings it up to date; the daily refresh runs it.

{ lib, fetchgit, python3Packages, wrapGAppsHook3, gobject-introspection, gtk3,
  at-spi2-core, gsettings-desktop-schemas, gst_all_1, glib-networking,
  espeak-ng, procps, sonaVersions ? import ./program-versions.nix lib }:

let
  pin = sonaVersions.open-world;
  url = "https://github.com/sona-groop/open-world.git";

  # The game's code and its few small files: everything but the sounds,
  # the tests and the tools.
  code = fetchgit {
    name = "open-world-code";
    inherit url;
    inherit (pin) rev;
    sparseCheckout = [ "/*" "!/sounds/" "!/tests/" "!/tools/" ];
    nonConeMode = true;
    hash = pin.codeHash;
  };

  # The sounds. Their store path depends only on their contents.
  sounds = fetchgit {
    name = "open-world-sounds";
    inherit url;
    inherit (pin) rev;
    sparseCheckout = [ "sounds" ];
    hash = pin.soundsHash;
  };
in
python3Packages.buildPythonApplication {
  pname = "open-world";
  inherit (pin) version;
  format = "other";
  src = code;

  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection ];
  buildInputs = [
    gtk3 at-spi2-core gsettings-desktop-schemas
    gst_all_1.gstreamer gst_all_1.gst-plugins-base gst_all_1.gst-plugins-good
    gst_all_1.gst-libav glib-networking
  ];
  propagatedBuildInputs = [ python3Packages.pygobject3 python3Packages.numpy ];

  dontWrapGApps = true;
  # Every module next to open_world.py goes in, so a new one in a new
  # version needs no change here (the game's own default.nix lists them).
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/open-world $out/bin
    for f in *.py; do
      [ "$f" = open_world.py ] || install -Dm644 "$f" "$out/share/open-world/$f"
    done
    install -Dm755 open_world.py $out/bin/open-world
    install -Dm644 open-world.desktop $out/share/applications/open-world.desktop
    ln -s ${sounds}/sounds $out/share/open-world/sounds
    runHook postInstall
  '';
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --prefix PYTHONPATH : $out/share/open-world --prefix PATH : ${lib.makeBinPath [ espeak-ng procps ]})
  '';

  passthru = { inherit code sounds; };

  meta = {
    description = "Open World: accessible driving, apartment rent, jobs, bank account, phones, homes, jail, courthouse, and life game";
    homepage = "https://github.com/sona-groop/open-world";
    license = lib.licenses.agpl3Plus;
    mainProgram = "open-world";
  };
}

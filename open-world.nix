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
#   - the code and the sounds are separate downloads, each named only by its
#     contents (fixed-output fetchgit). When an update changes the code but
#     not the sounds, the sounds keep the same store path, so nobody
#     downloads them again;
#   - the sounds come in pieces (soundPieces, below), so a new sound brings
#     its own piece again, at most about 60 MB, and not all 2 GB. The music,
#     three quarters of it, is a piece by itself;
#   - the finished game is in Sona's store of ready-built parts
#     (sona.readyBuilt), so computers get it from sonalinux.com.
#
# (Until December 25, 2026 the sounds were one download, and it had the
# game's code in it too: Git's usual way of taking one folder, "cone mode",
# always adds the files next to that folder. So every change of the code
# was 2 GB again for every computer, and ten copies filled the server.
# Hence nonConeMode, and the look at each piece in "sounds" below.)
#
# Which version: open-world.json (rev, version and the fingerprints).
# tools/update-open-world.sh brings it up to date; the daily refresh runs it.

{ lib, fetchgit, symlinkJoin, python3Packages, wrapGAppsHook3, gobject-introspection, gtk3,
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

  # The pieces of the sounds: which files are in each, in the words of
  # Git's sparse checkout. Every file belongs to exactly one piece, also one
  # with a name nobody thought of ("other"); tools/update-open-world.sh
  # stops if not. The fingerprint of piece NAME is NAMESoundsHash in
  # open-world.json. Its name must end in "Hash": app-pins.nix then takes a
  # newer version only with all of them.
  soundPieces = {
    music = [ "/sounds/music/" ];
    ab = [ "/sounds/[ab]*" ];
    c = [ "/sounds/c*" ];
    df = [ "/sounds/[d-f]*" ];
    gh = [ "/sounds/[gh]*" ];
    il = [ "/sounds/[i-l]*" ];
    m = [ "/sounds/m*" "!/sounds/music/" ];
    nr = [ "/sounds/[noqr]*" ];
    p = [ "/sounds/p*" "!/sounds/page_*" ];
    pageAL = [ "/sounds/page_[a-l]*" ];
    pageM = [ "/sounds/page_m*" ];
    pageRest = [ "/sounds/page_*" "!/sounds/page_[a-m]*" ];
    s = [ "/sounds/s*" ];
    tz = [ "/sounds/[tuw-z]*" ];
    v = [ "/sounds/v*" ];
    other = [ "/sounds/*" "!/sounds/[a-z]*" ];
  };
  pieces = lib.mapAttrs (name: files: fetchgit {
    name = "open-world-sounds-${name}";
    inherit url;
    inherit (pin) rev;
    sparseCheckout = files;
    nonConeMode = true;
    hash = pin."${name}SoundsHash";
  }) soundPieces;

  # All of them as one folder of links. A piece with anything next to its
  # sounds would change with every version of the game: that stops here.
  sounds = symlinkJoin {
    name = "open-world-sounds";
    paths = map (piece: "${piece}/sounds") (lib.attrValues pieces);
    postBuild = ''
      for piece in ${toString (lib.attrValues pieces)}; do
        if [ "$(ls -A "$piece")" != sounds ]; then
          echo "$piece holds more than sounds:" $(ls -A "$piece" | head -n 5) >&2
          exit 1
        fi
      done
    '';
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
    ln -s ${sounds} $out/share/open-world/sounds
    runHook postInstall
  '';
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --prefix PYTHONPATH : $out/share/open-world --prefix PATH : ${lib.makeBinPath [ espeak-ng procps ]})
  '';

  passthru = { inherit code sounds soundPieces pieces; };

  meta = {
    description = "Open World: accessible driving, apartment rent, jobs, bank account, phones, homes, jail, courthouse, and life game";
    homepage = "https://github.com/sona-groop/open-world";
    license = lib.licenses.agpl3Plus;
    mainProgram = "open-world";
  };
}

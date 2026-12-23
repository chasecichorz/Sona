# brailleblaster.nix: the recipe that installs BrailleBlaster on NixOS.
#
# BrailleBlaster (brailleblaster.org) is APH's free braille transcription
# program: it turns documents (Word, EPUB, NIMAS, text) into braille, to
# read on a braille display, emboss or save as BRF. It is open source
# (GPL 3, github.com/aphtech/brailleblaster).
#
# This takes APH's official Linux build from their GitHub release page, a
# ready-made program with its own Java inside, and makes it run on NixOS:
# it is started through nix-ld (which Sona turns on), with the system
# libraries it expects (GTK, X11, ALSA and the rest that APH's .deb asks
# for). Its window is made with SWT, which draws GTK 3 widgets, so screen
# readers read it through the accessibility bus.
# Its settings, logs and recent files go in ~/.config/brlblst.

{
  lib,
  stdenv,
  fetchurl,
  symlinkJoin,
  alsa-lib,
  at-spi2-atk,
  atk,
  cairo,
  fontconfig,
  freetype,
  gdk-pixbuf,
  glib,
  gtk3,
  harfbuzz,
  libglvnd,
  libx11,
  libxext,
  libxi,
  libxrender,
  libxtst,
  libxxf86vm,
  pango,
  zlib,
}:

let
  version = "3.3.0";

  # The system libraries it needs, in one folder for nix-ld.
  libs = symlinkJoin {
    name = "brailleblaster-libs";
    paths = map lib.getLib [
      alsa-lib at-spi2-atk atk cairo fontconfig freetype gdk-pixbuf glib gtk3
      harfbuzz libglvnd libx11 libxext libxi libxrender libxtst libxxf86vm
      pango zlib stdenv.cc.cc
    ];
  };
in
stdenv.mkDerivation {
  pname = "brailleblaster";
  inherit version;

  # From Sona's copy (github.com/sona-linux/brailleblaster-releases, tools/mirrors.conf)
  # of APH's release files (github.com/aphtech/brailleblaster). For a new version: change "version",
  # put in the hash of upstream's file (nix store prefetch-file URL), then run
  # tools/sync-mirrors.sh brailleblaster-releases, which copies the file there
  # if its hash is the one here.
  src = fetchurl {
    url = "https://github.com/sona-linux/brailleblaster-releases/releases/download/release/${version}/brailleblaster-${version}-linux-amd64.tar.gz";
    hash = "sha256-0X9rp6bYHPOdSk9OrwMiEwkQLbHKBWGUYN/RWGR2VtQ=";
  };

  # The program finds its parts through the folder it is in, so it is
  # copied as it is.
  dontBuild = true;
  dontPatchELF = true;
  dontStrip = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/brailleblaster
    cp -r bin lib $out/share/brailleblaster/

    mkdir -p $out/bin
    for prog in brailleblaster brailleblaster-cli; do
      cat > $out/bin/$prog <<EOF
    #!${stdenv.shell}
    # Started through nix-ld, with the libraries it needs added to the ones
    # nix-ld already gives every downloaded program.
    export NIX_LD_LIBRARY_PATH="${libs}/lib:\''${NIX_LD_LIBRARY_PATH:-/run/current-system/sw/share/nix-ld/lib}"
    # GTK's own settings and icons, for its file dialogs.
    export XDG_DATA_DIRS="\''${XDG_DATA_DIRS:+\$XDG_DATA_DIRS:}${gtk3}/share/gsettings-schemas/${gtk3.name}"
    exec $out/share/brailleblaster/bin/$prog "\$@"
    EOF
      chmod 755 $out/bin/$prog
    done

    # The menu entry (under Office) and icons, from APH.
    cp -r share $out/
    substituteInPlace $out/share/applications/org.aph.brailleblaster.desktop \
      --replace-quiet "/usr/lib/aph/brailleblaster/bin/brailleblaster" "brailleblaster"
    runHook postInstall
  '';

  meta = {
    description = "BrailleBlaster: APH's free braille transcription program";
    homepage = "https://brailleblaster.org";
    license = lib.licenses.gpl3Only;
    sourceProvenance = [ lib.sourceTypes.binaryBytecode lib.sourceTypes.binaryNativeCode ];
    platforms = [ "x86_64-linux" ];
    mainProgram = "brailleblaster";
  };
}

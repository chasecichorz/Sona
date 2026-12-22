# i38-ocr.nix: "Read Screen Text", Storm Dragon's OCR (ocr.py) from I38
# (https://git.stormux.org/storm/I38, GPL 3), for everyone, whatever their
# desktop, as magic-wormhole-window.nix does for his Magic Wormhole
# window. It is the script of the same I38 that i38.nix brings, so it gets
# newer with it, and it is used as it is.
#
# It takes a picture of the window you are in (or with --screen, the whole
# screen), reads the text in it with Tesseract (English), says it
# (spd-say) and puts it on the clipboard. Linda and Orca read only what a
# program tells them; this is for the rest: a picture, a game, a program
# that tells them nothing. Super+O reads the window, Super+Shift+O the
# whole screen (sona-desktop.nix).

{ lib, stdenvNoCC, callPackage, makeWrapper, python3, tesseract, scrot, xclip }:

let
  i38 = callPackage ./i38.nix { };
  # ocr.py reads English only, and Tesseract with every language is over
  # 1 GB: English, and the page layout data, are about 30 MB. (pytesseract
  # has Tesseract's path written into it, so it gets this one too; its own
  # tests want French as well.)
  tesseractEnglish = tesseract.override { enableLanguages = [ "eng" "osd" ]; };
  python = python3.withPackages (p: [
    p.pillow p.pyperclip
    ((p.pytesseract.override { tesseract = tesseractEnglish; }).overridePythonAttrs { doCheck = false; })
  ]);
in
stdenvNoCC.mkDerivation {
  pname = "i38-ocr";
  inherit (i38) version;

  dontUnpack = true;
  nativeBuildInputs = [ makeWrapper ];

  installPhase = ''
    runHook preInstall
    install -Dm644 ${i38}/share/i38/scripts/ocr.py $out/libexec/i38-ocr/ocr.py
    makeWrapper ${python}/bin/python3 $out/bin/i38-ocr \
      --add-flags $out/libexec/i38-ocr/ocr.py \
      --prefix PATH : ${lib.makeBinPath [ tesseractEnglish scrot xclip ]}
    install -Dm644 /dev/stdin $out/share/applications/i38-ocr.desktop <<'EOF'
    [Desktop Entry]
    Type=Application
    Name=Read Screen Text
    Comment=Read aloud the text in a picture of the whole screen, and copy it; Super+O for one window (by Storm Dragon, from I38)
    Exec=i38-ocr --screen
    Icon=scanner
    Terminal=false
    Categories=Utility;Accessibility;
    Keywords=ocr;text recognition;read screen;screen text;picture text;image text;tesseract;
    EOF
    runHook postInstall
  '';

  meta = {
    description = "Storm Dragon's OCR of the screen, from I38";
    homepage = "https://git.stormux.org/storm/I38";
    license = lib.licenses.gpl3Plus;
    mainProgram = "i38-ocr";
  };
}

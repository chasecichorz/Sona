# Fun with Language (github.com/sona-linux/fun-with-language), optional
# team program. A copy of the package.nix in its own repository; keep the
# two the same. packages.nix gives it the pinned source from catalog.json.
{ lib, stdenvNoCC, fetchurl, makeWrapper, wrapGAppsHook3, gobject-introspection
, gtk3, gsettings-desktop-schemas, python3, wordnet, hunspellDicts, speechd, pipewire
, enchant, src, version ? "1.1.0" }:

let
  python = python3.withPackages (p: [ p.pygobject3 p.pycairo p.pyenchant p.pyphen ]);
  # The CMU Pronouncing Dictionary (BSD-style license), pinned.
  # From Sona's copy of github.com/cmusphinx/cmudict (tools/mirrors.conf).
  cmudict = fetchurl {
    url = "https://raw.githubusercontent.com/sona-linux/cmudict/74790861f652b15e4ac49015a90074ad62a27690/cmudict.dict";
    hash = "sha256-gZF4Q8f0TOKwlKxjhzwsekz4AgQHksRVujykBokcPSI=";
  };
  hunspell = hunspellDicts.en_US;
in
stdenvNoCC.mkDerivation {
  pname = "fun-with-language";
  inherit version src;

  nativeBuildInputs = [ makeWrapper wrapGAppsHook3 gobject-introspection python ];
  buildInputs = [ gtk3 gsettings-desktop-schemas enchant ];
  dontWrapGApps = true;

  buildPhase = ''
    runHook preBuild
    python3 -m fun_with_language.build_index \
      --wordnet ${wordnet}/dict --cmudict ${cmudict} \
      --hunspell ${hunspell}/share/hunspell/en_US.dic \
      --out fun_with_language/words.sqlite
    python3 -m fun_with_language.sounds fun_with_language/sounds
    runHook postBuild
  '';

  doCheck = true;
  checkPhase = ''
    runHook preCheck
    HOME=$TMPDIR DICPATH=${hunspell}/share/hunspell \
      FWL_DB=fun_with_language/words.sqlite python3 -m unittest discover -s tests -v
    runHook postCheck
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/fun-with-language
    cp -r fun_with_language $out/share/fun-with-language/
    find $out/share/fun-with-language -name __pycache__ -prune -exec rm -rf {} +
    install -Dm644 data/fun-with-language.desktop $out/share/applications/fun-with-language.desktop
    install -Dm644 data/fun-with-language.svg $out/share/icons/hicolor/scalable/apps/fun-with-language.svg
    install -Dm644 LICENSE $out/share/licenses/fun-with-language/LICENSE
    install -Dm644 README.md $out/share/doc/fun-with-language/README.md
    install -Dm644 DATA-LICENSES.txt $out/share/licenses/fun-with-language/DATA-LICENSES.txt
    install -Dm644 ${wordnet}/lib/wnres/license.txt $out/share/licenses/fun-with-language/WordNet-LICENSE.txt
    install -Dm644 ${hunspell}/share/doc/*.txt $out/share/licenses/fun-with-language/SCOWL-README.txt
    install -Dm644 ${python3.pkgs.pyphen}/${python3.sitePackages}/pyphen/dictionaries/README_hyph_en_US.txt \
      $out/share/licenses/fun-with-language/hyph_en_US-README.txt
    runHook postInstall
  '';

  postFixup = ''
    makeWrapper ${python}/bin/python3 $out/bin/fun-with-language \
      "''${gappsWrapperArgs[@]}" \
      --add-flags "-m fun_with_language" \
      --prefix PYTHONPATH : "$out/share/fun-with-language:${speechd}/${python3.sitePackages}" \
      --set-default DICPATH ${hunspell}/share/hunspell \
      --suffix PATH : ${lib.makeBinPath [ pipewire ]}
  '';

  meta = {
    description = "Talking dictionary, thesaurus, spelling help and word games";
    homepage = "https://github.com/sona-linux/fun-with-language";
    license = with lib.licenses; [ gpl3Plus ];
    mainProgram = "fun-with-language";
    platforms = lib.platforms.linux;
  };
}

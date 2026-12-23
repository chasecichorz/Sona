# Optional Linux apps from the team repositories. Fetch the pinned sources
# only when the user installs an app.
#
# A program contributed by pull request (CONTRIBUTING.txt) needs no line
# here: its entry in catalog.json and its recipe, team-software/ID.nix,
# are enough. The recipe is called like a nixpkgs package (callPackage),
# and may also ask for:
#   app   its entry in catalog.json
#   src   its source, fetched from repo at rev and checked against hash
#
# pins: newer versions (rev, hash, version) for some entries, from daily app
# updates (sona.appCatalogPins, app-pins.nix).
{ pkgs, pins ? { } }:

let
  inherit (pkgs) lib;
  catalog = lib.mapAttrs (id: app: app // (pins.${id} or { }))
    (builtins.fromJSON (builtins.readFile ./catalog.json));
  srcFor = app: pkgs.fetchzip {
    url = "https://codeload.github.com/${app.repo}/tar.gz/${app.rev}";
    extension = "tar.gz";
    inherit (app) hash;
  };

  gtk = id: {
    interpreter, files, entry, module ? null, desktop ? "", icon ? "", runtime ? [ ],
    libraries ? [ ], wrapperArgs ? "", extraInstall ? "", license ? lib.licenses.agpl3Plus,
  }:
    let app = catalog.${id}; in
    pkgs.stdenvNoCC.mkDerivation {
      pname = id;
      inherit (app) version;
      src = srcFor app;
      nativeBuildInputs = [ pkgs.makeWrapper pkgs.gobject-introspection pkgs.wrapGAppsHook3 ];
      buildInputs = with pkgs; [ gtk3 gsettings-desktop-schemas ] ++ libraries;
      dontBuild = true;
      dontWrapGApps = true;
      installPhase = ''
        runHook preInstall
        mkdir -p "$out/share/${id}"
        cp -r ${files} "$out/share/${id}/"
        ${lib.optionalString (desktop != "") ''
          install -Dm644 ${desktop} "$out/share/applications/${baseNameOf desktop}"
        ''}
        ${lib.optionalString (icon != "") ''
          install -Dm644 ${icon} "$out/share/icons/hicolor/scalable/apps/${baseNameOf icon}"
        ''}
        ${extraInstall}
        if [ -f LICENSE ]; then
          install -Dm644 LICENSE "$out/share/licenses/${id}/LICENSE"
        fi
        runHook postInstall
      '';
      postFixup = ''
        makeWrapper ${interpreter} "$out/bin/${id}" \
          "''${gappsWrapperArgs[@]}" \
          --add-flags ${if module == null then ''"$out/share/${id}/${entry}"'' else ''"-m ${module}"''} \
          --prefix PATH : ${lib.makeBinPath (with pkgs; [ espeak-ng speechd procps ] ++ runtime)} \
          ${wrapperArgs}
      '';
      meta = {
        inherit license;
        description = app.about;
        homepage = "https://github.com/${app.repo}";
        mainProgram = id;
        platforms = lib.platforms.linux;
      };
    };

  python = ps: pkgs.python3.withPackages (p: [ p.pygobject3 p.pycairo ] ++ ps p);
  pythonApp = id: args: gtk id ({
    interpreter = "${python (_: [ ])}/bin/python3";
    entry = lib.replaceStrings [ "-" ] [ "_" ] id + ".py";
    desktop = "${id}.desktop";
    files = "app_voices.py " + (lib.replaceStrings [ "-" ] [ "_" ] id) + ".py";
  } // args);
  gstLibraries = with pkgs.gst_all_1; [ gstreamer gst-plugins-base gst-plugins-good ];
  jsApp = id: desktopId: args: gtk id ({
    interpreter = "${pkgs.gjs}/bin/gjs";
    files = "www linux";
    entry = "linux/main.js";
    desktop = "data/${desktopId}.desktop";
    icon = "data/${desktopId}.svg";
    libraries = gstLibraries;
    runtime = [ pkgs.python3 ];
    license = lib.licenses.gpl3Plus;
  } // args);
  lessonApp = id: desktopId:
    let module = lib.replaceStrings [ "-" ] [ "_" ] id; in
    pythonApp id {
      files = module;
      inherit module;
      desktop = "data/${desktopId}.desktop";
      icon = "data/${desktopId}.svg";
      wrapperArgs = ''--set PYTHONPATH "$out/share/${id}"'';
      license = lib.licenses.gpl3Plus;
    };
  spelling = with pkgs; {
    interpreter = "${python (p: [ p.pyenchant ])}/bin/python3";
    libraries = [ enchant ];
    wrapperArgs = ''--set DICPATH ${hunspellDicts.en_US}/share/hunspell:${hunspellDicts.en_GB-ise}/share/hunspell'';
  };
  helperApp = id: prefix: files: runtime:
    let upper = lib.toUpper prefix; in
    pythonApp id {
      inherit files runtime;
      # Upstream does not specify redistribution terms. Users build from
      # the upstream source as with Sona's other unfree packages.
      license = lib.licenses.unfree;
      extraInstall = ''
        mkdir -p "$out/libexec"
        makeWrapper ${pkgs.python3}/bin/python3 "$out/libexec/${id}-helper" \
          --add-flags "-Es $out/share/${id}/${prefix}_helper.py" \
          ${lib.optionalString (runtime != [ ]) "--set PATH ${lib.makeBinPath runtime}"}
      '';
      wrapperArgs = ''--set ${upper}_HELPER "$out/libexec/${id}-helper"'';
    };

  # Programs with a recipe file of their own and no line below.
  contributed = explicit: lib.mapAttrs (id: app:
    let
      recipe = ./. + "/${id}.nix";
      f = import recipe;
    in
    pkgs.callPackage recipe (builtins.intersectAttrs (lib.functionArgs f) {
      inherit app;
      src = srcFor app;
    })
  ) (lib.filterAttrs (id: _: !(explicit ? ${id}) && builtins.pathExists (./. + "/${id}.nix")) catalog);
  withContributed = explicit: explicit // contributed explicit;
in
withContributed {
  arrow-shooter = pkgs.callPackage ./arrow-shooter.nix { };
  by-faith-not-by-sight = pythonApp "by-faith-not-by-sight" {
    files = "app_voices.py by_faith.py bf_*.py";
    entry = "by_faith.py";
  };
  dice-dash-party = pythonApp "dice-dash-party" { };
  gypsy-princess-rescue = pythonApp "gypsy-princess-rescue" {
    files = "realm_game.py minigames.py profiles.py assets";
    entry = "realm_game.py";
    desktop = "";
    libraries = gstLibraries;
    license = lib.licenses.gpl3Plus;
    extraInstall = ''
      install -Dm644 www/manual.js "$out/share/gypsy-princess-rescue/www/manual.js"
      install -Dm644 ${pkgs.makeDesktopItem {
        name = "gypsy-princess-rescue";
        desktopName = "Gypsy Princess Rescue";
        exec = "gypsy-princess-rescue";
        categories = [ "Game" ];
      }}/share/applications/gypsy-princess-rescue.desktop "$out/share/applications/gypsy-princess-rescue.desktop"
    '';
  };
  health-access = pythonApp "health-access" spelling;
  museum-mystery = pythonApp "museum-mystery" { };
  pink-rainbows-fantasy = jsApp "pink-rainbows-fantasy" "pink-rainbows-fantasy" {
    desktop = "";
    extraInstall = ''
      install -Dm644 ${pkgs.makeDesktopItem {
        name = "pink-rainbows-fantasy";
        desktopName = "Pink Rainbows Fantasy";
        exec = "pink-rainbows-fantasy";
        icon = "pink-rainbows-fantasy";
        categories = [ "Game" ];
      }}/share/applications/pink-rainbows-fantasy.desktop "$out/share/applications/pink-rainbows-fantasy.desktop"
    '';
  };
  sona-arcade = jsApp "sona-arcade" "org.sona.Arcade" { };
  sona-education = lessonApp "sona-education" "org.sona.Education";
  sona-education-2 = lessonApp "sona-education-2" "org.sona.Education2";
  sona-education-3 = lessonApp "sona-education-3" "org.sona.Education3";
  sona-kids-education = lessonApp "sona-kids-education" "org.sona.KidsEducation";
  sona-kids-storybook = lessonApp "sona-kids-storybook" "org.sona.KidsStorybook";
  sona-kids-tv = jsApp "sona-kids-tv" "org.sona.KidsTV" { license = lib.licenses.agpl3Plus; };
  sona-quiz = pythonApp "sona-quiz" {
    files = "sona_quiz.py quiz_core.py songs.json";
    wrapperArgs = ''--set SONA_QUIZ_DATA "$out/share/sona-quiz"'';
    license = lib.licenses.gpl3Plus;
  };
  spell-buddy = pythonApp "spell-buddy" spelling;
  thunder-ridge-heroes = jsApp "thunder-ridge-heroes" "org.sona.ThunderRidgeHeroes" { };
  time-for-gold-bible = pythonApp "time-for-gold-bible" {
    files = "app_voices.py time_for_gold_bible.py lamp_data.py data";
  };
  treetop-scramble = pythonApp "treetop-scramble" { };
  uefi-settings = helperApp "uefi-settings" "uefi_settings" "uefi_*.py" [ ];
  usb-utility = helperApp "usb-utility" "usb_utility" "usb_*.py" (with pkgs; [
    util-linux dosfstools exfatprogs ntfs3g hfsprogs dmg2img _7zz ms-sys wimlib e2fsprogs coreutils systemd
  ]);
  orca-bridge = pkgs.stdenvNoCC.mkDerivation {
    pname = "orca-bridge";
    inherit (catalog.orca-bridge) version;
    src = srcFor catalog.orca-bridge;
    nativeBuildInputs = [ pkgs.python3 pkgs.unzip ];
    dontBuild = true;
    installPhase = ''
      bash build-orca-ext.sh . "$TMPDIR/remote.orca-ext"
      mkdir -p "$out/share/orca-bridge"
      unzip "$TMPDIR/remote.orca-ext" -d "$out/share/orca-bridge/remote"
    '';
    meta.license = lib.licenses.lgpl21Plus;
  };
  freight-fate = pkgs.callPackage ./freight-fate.nix { };
  fun-with-language = pkgs.callPackage ./fun-with-language.nix {
    src = srcFor catalog.fun-with-language;
    inherit (catalog.fun-with-language) version;
  };
  accessible-waydroid = import ./virtual-machines/waydroid.nix {
    inherit pkgs;
    app = catalog.accessible-waydroid;
  };
  vmctl = import ./virtual-machines/vmctl.nix {
    inherit pkgs;
    app = catalog.vmctl;
    src = srcFor catalog.vmctl;
  };
}

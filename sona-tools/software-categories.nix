# Where every nixpkgs program belongs, for Sona Manager's All Software
# categories. Sona Manager evaluates this once for each nixpkgs it meets and
# keeps the answer in ~/.cache/sona-manager, so the page opens at once and
# works offline after that. Nothing is built or downloaded: it reads only
# the package recipes.
#
# For each package name: [ folder desktopCategories hasMainProgram hasWindow ]
#   folder: where its recipe is in nixpkgs, for example
#           "pkgs/applications/audio" (by-name packages: "pkgs/by-name");
#   desktopCategories: the Categories= of the menu entries the recipe
#           makes itself (makeDesktopItem), for example "AudioVideo;Audio;";
#   hasMainProgram: true when the recipe names the program it runs;
#   hasWindow: true when the recipe uses GTK's or Qt's wrapper or makes
#           menu entries, so the program opens a window.
# Python (sona-tools/sona, software_category) turns that into a category.
{ nixpkgs, groups ? [ ] }:
let
  pkgs = import nixpkgs {
    config = { allowUnfree = true; allowAliases = false; allowBroken = false; };
    overlays = [ ];
  };
  inherit (builtins) tryEval isAttrs attrNames concatMap filter head match
    stringLength substring isString isList listToAttrs;
  root = toString nixpkgs + "/";
  folder = pos:
    let
      file = head (match "([^:]*):.*" pos);
      rel = if substring 0 (stringLength root) file == root
            then substring (stringLength root) (-1) file else file;
      m = match "(pkgs/by-name)/.*" rel;
      d = match "(pkgs/[^/]+/[^/]+)/.*" rel;
      top = match "(pkgs/[^/]+)/.*" rel;
    in if m != null then head m else if d != null then head d
       else if top != null then head top else "";
  categoriesOf = item:
    let
      text = item.text or "";
      m = if isString text then match "(.*\n)?Categories=([^\n]*).*" text else null;
    in if m == null then "" else builtins.elemAt m 1;
  info = v:
    let
      meta = v.meta or { };
      pos = meta.position or "";
      items = v.desktopItems or [ ];
    in [
      (if isString pos && pos != "" then folder pos else "")
      (builtins.concatStringsSep "" (map categoriesOf (if isList items then items else [ ])))
      (meta ? mainProgram)
      (builtins.any (d: graphical (d.pname or d.name or "")) (v.nativeBuildInputs or [ ]))
    ];
  # A recipe that uses one of these makes a program with a window.
  graphical = n: isString n && match "(wrap-?[Gg][Aa]pps-?[Hh]ook.*|wrap-qt.*|copy-?[Dd]esktop-?[Ii]tems.*|desktop-file-utils.*|wrapQtAppsHook|wrapGAppsHook.*|copyDesktopItems)" n != null;
  one = prefix: set: name:
    let
      r = tryEval (
        let v = set.${name}; in
        if isAttrs v && (v.type or "") == "derivation"
        then let i = info v; in builtins.deepSeq i i
        else null);
    in if r.success && r.value != null then [ { name = prefix + name; value = r.value; } ] else [ ];
  inSet = prefix: set: concatMap (one prefix set) (attrNames set);
  grouped = concatMap (g:
    let r = tryEval (isAttrs (pkgs.${g} or null)); in
    if r.success && r.value then inSet (g + ".") pkgs.${g} else [ ]) groups;
in
listToAttrs (inSet "" pkgs ++ grouped)

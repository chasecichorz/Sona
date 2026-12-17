# carol.nix: Carol Weeks's programs, built from her own repositories in
# sona-groop (flake.nix: purple-desserts, storyshelf).
#
# Carol, a Sona user, wrote these programs for people who use a screen
# reader, and asked for them to come with Sona. They are hers; Sona only
# packages them. They are under the GNU General Public License, version 3.
# Until December 16, 2026 Sona kept copies of them in a carol folder; now
# it builds each from her repository, so what she changes there reaches
# Sona with its daily version refresh.
#
# What Sona adds is its own Main Menu entry for each, so they stay where
# they were in the menu: Games, and Office for Story Shelf.
{ lib, pkgs, stdenv, python3, gtk3, gobject-introspection, wrapGAppsHook3,
  libcanberra-gtk3, makeWrapper, writeTextDir, sonaApps }:

let
  entry = name: text: writeTextDir "share/applications/${name}.desktop" text;
  # Puts Sona's menu entry in place of the program's own, if it has one.
  # (At the end of installPhase itself: Carol's recipes write their own
  # installPhase without "runHook postInstall".)
  withEntry = name: text: drv: drv.overrideAttrs (old: {
    installPhase = (old.installPhase or "") + ''
      install -Dm644 ${entry name text}/share/applications/${name}.desktop \
        $out/share/applications/${name}.desktop
      if [ -f README.md ]; then install -Dm644 README.md $out/share/doc/${name}/README.md; fi
    '';
    meta = (old.meta or { }) // { license = lib.licenses.gpl3Only; platforms = lib.platforms.linux; };
  });
  python = python3.withPackages (ps: [ ps.pygobject3 ]);
in
{
  # Purple Desserts, her games in one window, with the recipe from her
  # repository (default.nix), which has no menu entry of its own.
  purple-desserts = withEntry "purple-desserts" ''
    [Desktop Entry]
    Type=Application
    Name=Purple Desserts
    GenericName=Games for all ages
    Comment=Memory Match, Dress Up Shop and Cupcake Corner
    Exec=purple-desserts
    Icon=applications-games
    Terminal=false
    Categories=Game;KidsGame;
  '' (import "${sonaApps.purple-desserts}/default.nix" { inherit pkgs; });

  # Story Shelf, to write, read aloud and publish stories, poems and
  # novels, with Spell Buddy, with the recipe from her repository.
  storyshelf = withEntry "storyshelf" ''
    [Desktop Entry]
    Type=Application
    Name=Story Shelf
    GenericName=Story writer
    Comment=Write, read and publish stories, poems and novels
    Exec=storyshelf
    Icon=accessories-text-editor
    Terminal=false
    Categories=Office;WordProcessor;
  '' (import "${sonaApps.storyshelf}/default.nix" { inherit pkgs; });
}

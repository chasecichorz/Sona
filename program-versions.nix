# program-versions.nix: the version of every program whose recipe is here
# and which is not a flake input, by name (what the recipes get as
# "sonaVersions").
#
#   program-versions.json   most of them. For each: its version and
#                           fingerprints, and where newer ones come from
#                           ("from"; tools/refresh-programs.py says what
#                           each kind means).
#   claude-code.json        Claude Code (tools/update-claude-code.sh)
#   open-world.json         Open World (tools/update-open-world.sh)
#
# No recipe has a version written in it, so nothing is forgotten: the
# daily version refresh (.github/workflows/refresh-versions.yml) looks for
# newer ones of all of them (checks/refresh-programs-test.py stops a
# recipe that is left out). On a computer, sona.nix hands the recipes these
# versions, or the newer ones its daily app updates brought (app-pins.nix).
lib:

lib.importJSON ./program-versions.json // {
  claude-code = lib.importJSON ./claude-code.json;
  open-world = lib.importJSON ./open-world.json;
}

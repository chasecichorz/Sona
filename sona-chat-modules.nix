# sona-chat-modules.nix: the fingerprint of the Go modules Sona Chat is
# built with (vendorHash in barnard.nix and sona-chat-engine.nix), read
# from Sona Chat's own flake.nix. Its own builds need the right one there,
# so it always goes with the source. When it was typed in Sona's recipes,
# a Sona Chat with newer modules could not be built until somebody
# noticed and changed it here.
{ lib, src }:

let
  line = lib.findFirst (lib.hasInfix "vendorHash = \"sha256-") null
    (lib.splitString "\n" (builtins.readFile "${src}/flake.nix"));
in
if line == null
then throw "Sona Chat's flake.nix no longer says vendorHash = \"sha256-...\" (sona-chat-modules.nix reads it there)."
else builtins.elemAt (lib.splitString "\"" line) 1

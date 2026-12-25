# codex-acp.nix: codex-acp, by which the GPT Window (sona-tools/sona-gpt)
# talks with OpenAI's Codex, with Sona's own Codex (codex.nix).
#
# NixOS's codex-acp brings NixOS's Codex: 690 MB, and older than the one
# Sona has. Built with Sona's, it would be another package at every new
# Codex, and each computer would build it for minutes. So it is built with
# no Codex at all, once (that part is in Sona's store of ready-built parts),
# and the rest here is one small file that says where Codex is. Its own
# tests want a Codex, so they are left out; the check "codex-window"
# (checks/codex-real-test.py) tries it with the real one instead.
{ callPackage, codex-acp, makeBinaryWrapper, runCommand, writeShellScriptBin }:

let
  noCodex = (writeShellScriptBin "codex" ''
    echo "codex-acp was started without Codex (CODEX_PATH is not set)." >&2
    exit 1
  '').overrideAttrs { name = "nothing-here"; };
  bare = (codex-acp.override { codex = noCodex; }).overrideAttrs { doCheck = false; };
in
runCommand "codex-acp-${codex-acp.version}" {
  nativeBuildInputs = [ makeBinaryWrapper ];
  passthru = { inherit bare; };
  meta = { inherit (codex-acp.meta) description homepage license mainProgram; };
} ''
  makeWrapper ${bare}/bin/codex-acp $out/bin/codex-acp \
    --set-default CODEX_PATH ${callPackage ./codex.nix { }}/bin/codex
''

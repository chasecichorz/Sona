# tools/busy-checks.nix: which of Sona's tests fail by chance. All tests of
# the "programs" check, on a computer that is kept busy, and without
# stopping at the first failure:
#
#     nix build -L --no-link --impure -f tools/busy-checks.nix
#
# Run it in the top folder of Sona. Each test that fails is named in a line
# with "FAILED WHEN BUSY", in the log and in the result. It keeps so many
# processors busy ("busy", 16 if nothing is said), and the computer is slow
# meanwhile. For another run of the same: --argstr run 2.
{ busy ? 16, run ? "1" }:
let
  checks = (builtins.getFlake "git+file://${toString ../.}").checks.x86_64-linux;
in
checks.programs.overrideAttrs (old: {
  name = "sona-busy-checks-${run}";
  buildCommand = ''
    set +e
    busy=()
    for _ in $(seq ${toString busy}); do
      while :; do :; done &
      busy+=($!)
    done
    trap 'echo "FAILED WHEN BUSY: $BASH_COMMAND" | tee -a "$NIX_BUILD_TOP/failed"' ERR
    ${old.buildCommand}
    trap - ERR
    kill "''${busy[@]}"
    touch "$NIX_BUILD_TOP/failed"
    rm -rf "$out"
    cp "$NIX_BUILD_TOP/failed" "$out"
  '';
})

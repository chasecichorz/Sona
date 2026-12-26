# mega-iso.nix: Sona's mega install disc (.#sona-mega-iso, sona-full.iso):
# the regular disc (iso.nix) with everything on it.
#   - Full Sona: every program of Full Sona is on the disc, and what each
#     installation makes the rest from (offline-install.nix), so installing
#     Full Sona needs no internet. (The regular disc carries Minimal Sona
#     since December 19, 2026, and Full Sona's programs come from the
#     internet while installing.)
#   - NVIDIA's drivers: NVIDIA's current driver and its 580 driver, the
#     right one chosen at startup (mega-hardware.nix, which the regular disc
#     carried until December 20, 2026). The installer sets the new computer
#     up with the same driver, from the disc. The regular disc's nouveau
#     rule (live-graphics.nix) is not used here; mega-hardware.nix does
#     that job.
# It is much bigger than the regular disc (about 11 GB, against 4.9).
{ lib, ... }:
{
  disabledModules = [ ./live-graphics.nix ];
  imports = [ ./mega-hardware.nix ./offline-install.nix ];

  # Full Sona, as the installer's "Full Sona (recommended)" installs it.
  sona.programChoice = lib.mkForce {
    base = "full";
    removed = [ "evolution" ];
    added = [ ];
  };

  # Whoever takes this disc wants to install Sona without fetching it. So
  # the installer does not ask for the internet, and does not look for a
  # newer Sona (installer.nix); the first update brings what is newer.
  sona.fullDisc = true;

  image.baseName = lib.mkOverride 40 "sona-full";
}

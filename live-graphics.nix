# live-graphics.nix: graphics on Sona's install disc (iso.nix), which
# carries no NVIDIA driver (Chase, December 20, 2026: for a smaller disc).
# NVIDIA's own driver is offered on the installed computer instead: once at
# login, and in Sona Manager's Hardware category (installer/sona-hardware.py).
#
# Until December 20, 2026 the disc carried NVIDIA's current driver and its
# 580 driver, a second copy of every kernel module for the 580 one, and
# chose at startup (mega-hardware.nix, in git history).
#
# What still needs choosing is nouveau, the free NVIDIA driver. It faults on
# new NVIDIA cards (an RTX 5070, for one) soon after the desktop starts, and
# the screen, and with it Linda, stops responding. So nouveau doesn't load
# by itself here; at startup sona-live-graphics asks sona-hardware.py which
# card this is (live_graphics):
#   - GTX 16, RTX and newer (Turing, 2018, and later; "stable", where
#     NVIDIA's current driver would be the one): no nouveau. The display
#     runs on the computer's basic framebuffer (simpledrm), with no speed-up,
#     which a screen reader doesn't need. These computers all have UEFI,
#     which gives that framebuffer;
#   - older NVIDIA cards ("legacy_580", "nouveau"): nouveau, which runs
#     them well enough, and is what lets the screen work at all on an older
#     computer started the old (BIOS) way;
#   - no NVIDIA card ("none"): nothing is loaded here; the usual drivers
#     load by themselves.
# The installed computer keeps the same rule until NVIDIA's driver is set up
# (sona-hardware.py writes "nvidia-basic" into sona-hardware.json).

{ pkgs, ... }:

{
  boot.blacklistedKernelModules = [ "nouveau" ];

  systemd.services.sona-live-graphics = {
    description = "Choose whether the free NVIDIA driver (nouveau) runs on this computer";
    requiredBy = [ "display-manager.service" ];
    before = [ "display-manager.service" ];
    after = [ "systemd-modules-load.service" ];
    serviceConfig = {
      Type = "oneshot";
      RemainAfterExit = true;
    };
    path = [ pkgs.kmod pkgs.python3 ];
    script = ''
      # none, nouveau, stable or legacy_580 (installer/sona-hardware.py).
      # Should the question itself fail, nouveau stays off: the basic
      # display works on every card that UEFI started.
      choice="$(python3 -I ${./installer/sona-hardware.py} --live-graphics)" || choice=stable
      case "$choice" in
        legacy_580|nouveau)
          echo "Older NVIDIA card: the nouveau driver."
          modprobe nouveau || echo "nouveau didn't load."
          ;;
        stable)
          echo "New NVIDIA card: the basic display, without nouveau (NVIDIA's driver is offered after installing)."
          ;;
        *)
          echo "No NVIDIA card: the usual drivers."
          ;;
      esac
    '';
  };

  # The display server picks a driver for each card itself (modesetting on
  # nouveau or on the basic framebuffer); fbdev is there for the rare
  # computer whose framebuffer has no DRM device.
  services.xserver.modules = [ pkgs.xf86-video-fbdev ];
}

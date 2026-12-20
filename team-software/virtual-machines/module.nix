{ config, lib, pkgs, ... }:

let
  vmctl = (import ../packages.nix { inherit pkgs; }).vmctl;
  state = "/var/lib/sona-vmctl";
in
{
  config = lib.mkMerge [
    # Built once by GitHub for Sona's store of ready-built parts
    # (ready-built.nix), even where vmctl is off: its image tools
    # (libguestfs's appliance, virt-v2v, guestfs-tools) are not in NixOS's
    # own store, and building them takes a long time on each computer.
    { sona.readyBuilt = [ vmctl ]; }
    (lib.mkIf config.sona.programs.accessible-waydroid.enable {
      virtualisation.waydroid = {
        enable = true;
        # Sona's current kernels use nftables for the Android bridge.
        package = lib.mkDefault pkgs.waydroid-nftables;
      };
    })
    (lib.mkIf config.sona.programs.vmctl.enable {
      virtualisation.libvirtd = {
        enable = true;
        qemu.swtpm.enable = true;
      };
      environment.systemPackages = [ pkgs.virt-viewer ];
      # Administrators may use the system's virtual machines without a
      # password question (Chase, December 19, 2026), so programs such as
      # Sona Virtual Machines can show vmctl's machines. Only
      # administrators: running system machines is as strong as being one.
      # Ordinary and Sona Kids accounts are left out.
      users.groups.libvirtd.members = lib.attrNames (lib.filterAttrs
        (_: u: u.isNormalUser && builtins.elem "wheel" (u.extraGroups or [ ]))
        config.users.users);

      boot.kernelModules = [ "kvm" "tun" "loop" "vhost_net" "nf_tables" ];
      boot.kernel.sysctl."net.ipv4.ip_forward" = lib.mkDefault 1;
      systemd.tmpfiles.rules = [ "d ${state} 0700 root root -" ];

      systemd.services.vmctl-forwards = {
        description = "Restore networking for vmctl virtual machines";
        wantedBy = [ "multi-user.target" ];
        after = [ "firewall.service" "nftables.service" "libvirtd.service" ];
        partOf = [ "firewall.service" "nftables.service" ];
        path = with pkgs; [ iptables nftables ];
        script = ''
          if [ -s ${state}/vmctl.conf ]; then
            ${lib.getExe vmctl} apply
          fi
        '';
        preStop = ''
          if [ ! -s ${state}/vmctl.conf ]; then exit 0; fi
          nft delete table ip vmctl 2>/dev/null || true
          iptables -D FORWARD -j VMCTL-FWD 2>/dev/null || true
          iptables -D INPUT -j VMCTL-IN 2>/dev/null || true
          for chain in VMCTL-FWD VMCTL-IN; do
            iptables -F "$chain" 2>/dev/null || true
            iptables -X "$chain" 2>/dev/null || true
          done
        '';
        serviceConfig = {
          Type = "oneshot";
          RemainAfterExit = true;
        };
      };

      systemd.services.vmctl-snapshots = {
        description = "Save daily snapshots of vmctl virtual machines";
        after = [ "libvirtd.service" ];
        unitConfig.ConditionPathExists = "${state}/vmctl.conf";
        serviceConfig = {
          Type = "oneshot";
          ExecStart = "${lib.getExe vmctl} _auto-snapshot";
        };
      };
      systemd.timers.vmctl-snapshots = {
        wantedBy = [ "timers.target" ];
        timerConfig = {
          OnCalendar = "*-*-* 04:00:00";
          Persistent = true;
        };
      };
    })
  ];
}

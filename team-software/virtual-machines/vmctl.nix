{ pkgs, app, src }:

let
  inherit (pkgs) lib;
  runtime = with pkgs; [
    acl bash coreutils cdrkit curl diffutils findutils gawk gnugrep gnused gzip
    iproute2 iptables kmod libvirt nftables openssl procps qemu swtpm systemd
    tesseract util-linux virt-manager virtiofsd wimlib xorriso jq
    # vmctl import: look inside disk images, convert them, unpack archives
    virt-v2v guestfs-tools gnutar unzip xz zstd bzip2
    (python3.withPackages (p: [ p.pillow p.guestfs ]))
  ];
in
pkgs.stdenvNoCC.mkDerivation {
  pname = "vmctl";
  inherit (app) version;
  inherit src;
  patches = [ ./vmctl-sona.patch ];
  nativeBuildInputs = [ pkgs.makeWrapper ];
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    install -Dm755 vmctl "$out/libexec/vmctl"
    patchShebangs "$out/libexec"
    substituteInPlace "$out/libexec/vmctl" \
      --replace-fail '@bash@' '${pkgs.bash}/bin/bash' \
      --replace-fail '@virtiofsd@' '${lib.getExe pkgs.virtiofsd}' \
      --replace-fail '@sharePath@' '${lib.makeBinPath (with pkgs; [ coreutils util-linux ])}'
    makeWrapper "$out/libexec/vmctl" "$out/bin/vmctl" \
      --set PATH "${lib.makeBinPath runtime}" \
      --set LIBGUESTFS_PATH "${pkgs.libguestfs-appliance}"
    install -Dm755 ${./vmctl-view.sh} "$out/libexec/vmctl-view"
    patchShebangs "$out/libexec/vmctl-view"
    substituteInPlace "$out/libexec/vmctl-view" \
      --replace-fail '@vmctl@' "$out/bin/vmctl" \
      --replace-fail '@remoteViewer@' '${pkgs.virt-viewer}/bin/remote-viewer'
    makeWrapper "$out/libexec/vmctl-view" "$out/bin/vmctl-view" \
      --set PATH "${lib.makeBinPath (with pkgs; [ coreutils gnused ])}"
    install -Dm644 LICENSE "$out/share/licenses/vmctl/LICENSE"
    runHook postInstall
  '';
  doInstallCheck = true;
  installCheckPhase = ''
    bash -n "$out/libexec/vmctl"
    "$out/bin/vmctl" --help | grep -F 'create a VM'
    "$out/bin/vmctl" create --help | grep -F -- '--iso'
    "$out/bin/vmctl" import --help | grep -F -- '--data-image'
  '';
  meta = {
    description = app.about;
    homepage = "https://github.com/${app.repo}";
    license = lib.licenses.mit;
    mainProgram = "vmctl";
    platforms = [ "x86_64-linux" ];
  };
}

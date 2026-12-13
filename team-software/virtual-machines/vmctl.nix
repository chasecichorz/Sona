{ pkgs, app, src }:

let
  inherit (pkgs) lib;
  runtime = with pkgs; [
    acl bash coreutils cdrkit curl diffutils findutils gawk gnugrep gnused gzip
    iproute2 iptables kmod libvirt nftables openssl procps qemu swtpm systemd
    tesseract util-linux virt-manager virtiofsd wimlib xorriso jq
    (python3.withPackages (p: [ p.pillow ]))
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
      --set PATH "${lib.makeBinPath runtime}"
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
  '';
  meta = {
    description = app.about;
    homepage = "https://github.com/${app.repo}";
    license = lib.licenses.mit;
    mainProgram = "vmctl";
    platforms = [ "x86_64-linux" ];
  };
}

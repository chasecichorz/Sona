# Arrow Shooter for Sona and other Linux systems, packaged with Nix.
# Uses the ready-built Linux version (ArrowShooter-Linux.tar.gz, made with
# "nvgt -c -plinux arrow_shooter.nvgt"), and gives it the libraries it needs.
# Speech goes to the running screen reader: Linda answers the Orca speak
# service the game uses, and so does Orca. With no screen reader running,
# it speaks through speech-dispatcher.
{ lib, stdenv, fetchurl, makeWrapper, bundle ? null
, dbus, libarchive, libx11, libxext, libxcursor, libxi, libxrandr, libxfixes
, libxscrnsaver, libxrender, libxinerama, libxkbcommon, wayland, libGL
, libpulseaudio, alsa-lib, pipewire, speechd-minimal, udev, libdecor }:

let
  version = "1.5.0";
  libs = [ dbus.lib libarchive.lib libx11 libxext libxcursor libxi libxrandr
    libxfixes libxscrnsaver libxrender libxinerama libxkbcommon wayland libGL
    libpulseaudio alsa-lib pipewire speechd-minimal udev.out libdecor ];
in stdenv.mkDerivation {
  pname = "arrow-shooter";
  inherit version;
  src = if bundle != null then bundle else fetchurl {
    url = "https://github.com/sona-groop/arrow-shooter/releases/download/v${version}/ArrowShooter-Linux.tar.gz";
    hash = "sha256-352zlO/fu129Ttl2yag6cfDeSvZg6508Xfu9MiSi274=";
  };
  sourceRoot = ".";
  nativeBuildInputs = [ makeWrapper ];
  # The game keeps its script at the end of the program file: leave it whole.
  dontStrip = true;
  dontPatchELF = true;
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/arrow-shooter $out/bin $out/share/applications
    cp -r ArrowShooter sounds README.txt $out/share/arrow-shooter/
    chmod +x $out/share/arrow-shooter/ArrowShooter
    makeWrapper $out/share/arrow-shooter/ArrowShooter $out/bin/arrow-shooter \
      --chdir $out/share/arrow-shooter \
      --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath libs}
    install -m644 ${./arrow-shooter.desktop} $out/share/applications/arrow-shooter.desktop
    runHook postInstall
  '';
  meta = {
    description = "Accessible bug-shooting audio game you play by ear";
    homepage = "https://github.com/sona-groop/arrow-shooter";
    license = lib.licenses.agpl3Plus;
    platforms = [ "x86_64-linux" ];
    mainProgram = "arrow-shooter";
  };
}

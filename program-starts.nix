# program-starts.nix: the proof that a program really starts, not only that
# it can be put together (checks/program-starts-test.py says how it is
# done). It is a package to build, and building it is the test:
#
#     programStarts = import ./program-starts.nix { inherit pkgs; };
#     programStarts teamPrograms.gypsy-princess-rescue
#
# libraries: what a Sona computer has for programs that were not made for
# NixOS (programs.nix-ld.libraries of its settings, sona.nix).
#
# refresh.nix uses it for the programs that the daily version refresh
# moves, and tools/publish-app-pins.sh for the apps that go to the weekly
# computers.
{ pkgs, libraries ? [ pkgs.stdenv.cc.cc ] }:

let
  inherit (pkgs) lib;
  # NAME = why it can't be started in a build. All others are, if they have
  # a menu entry.
  notStarted = {
    accessible-waydroid = "Its Android has to be set up on the computer first.";
    rsgames = "It ends when it can't reach its game server, and a build has no internet.";
  };
  forOthers = pkgs.buildEnv {
    name = "program-starts-libraries";
    pathsToLink = [ "/lib" ];
    paths = map lib.getLib libraries;
    ignoreCollisions = true;
  };
  # ALSA's plugins that hand a program's sound to the sound server.
  pulse = "${pkgs.alsa-plugins}/lib/alsa-lib/libasound_module";
  # What a program finds on every Sona computer: letters, a name for the
  # computer, a person, sound, and below icons, GTK's own settings, a
  # graphics driver, the accessibility bus and the loader for programs that
  # were not made for NixOS.
  etc = pkgs.runCommand "program-starts-etc" { } ''
    mkdir -p "$out/fonts"
    cp ${pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; }} "$out/fonts/fonts.conf"
    echo 0123456789abcdef0123456789abcdef > "$out/machine-id"
    printf 'ID=nixos\nNAME=NixOS\n' > "$out/os-release"
    printf '127.0.0.1 localhost\n' > "$out/hosts"
    printf 'root:x:0:0:root:/root:/bin/sh\nsona:x:1000:100:Sona:/build/t:/bin/sh\n' > "$out/passwd"
    printf 'root:x:0:\nusers:x:100:\n' > "$out/group"
    cat > "$out/asound.conf" <<'ALSA'
    pcm_type.pulse { libs.native = ${pulse}_pcm_pulse.so }
    ctl_type.pulse { libs.native = ${pulse}_ctl_pulse.so }
    pcm.!default { type pulse }
    ctl.!default { type pulse }
    ALSA
  '';
in
program:
let name = lib.getName program; in
if notStarted ? ${name} then
  pkgs.runCommand "${name}-starts" { } "echo ${lib.escapeShellArg "Not started: ${notStarted.${name}}"} | tee $out"
else
pkgs.runCommand "${name}-starts"
  {
    nativeBuildInputs = [
      (pkgs.python3.withPackages (ps: [ ps.xlib ps.pygobject3 ]))
      pkgs.dbus
      pkgs.bubblewrap
      pkgs.systemd          # systemctl, which some programs ask at the start
    ];
    inherit program;
    XDG_DATA_DIRS = lib.concatStringsSep ":" [
      "${pkgs.adwaita-icon-theme}/share"
      "${pkgs.hicolor-icon-theme}/share"
      "${pkgs.shared-mime-info}/share"
      "${pkgs.at-spi2-core}/share"
      "${pkgs.dconf}/share"
      "${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}"
      "${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}"
    ];
    # The accessibility bus, for a web browser's page.
    GI_TYPELIB_PATH = lib.makeSearchPath "lib/girepository-1.0" [
      pkgs.at-spi2-core
      pkgs.glib.out
      pkgs.gobject-introspection-unwrapped
    ];
    LANG = "C.UTF-8";
    NIX_LD = pkgs.stdenv.cc.bintools.dynamicLinker;
    NIX_LD_LIBRARY_PATH = "${forOthers}/lib";
  } ''
  export WORK=$TMPDIR/t
  export HOME=$WORK
  export XDG_RUNTIME_DIR=$WORK/run
  mkdir -p -m 700 "$WORK" "$XDG_RUNTIME_DIR"
  bwrap --bind /nix /nix --bind /build /build --bind /tmp /tmp --dev-bind /dev /dev \
    --proc /proc --ro-bind /bin /bin --ro-bind ${etc} /etc \
    --symlink ${pkgs.coreutils}/bin/env /usr/bin/env \
    --symlink ${pkgs.nix-ld}/libexec/nix-ld /lib64/ld-linux-x86-64.so.2 \
    --symlink ${pkgs.mesa} /run/opengl-driver \
    -- dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf \
    -- python3 ${./checks/program-starts-test.py} "$program" ${pkgs.xvfb}/bin/Xvfb \
      ${pkgs.speechd}/bin/speech-dispatcher ${pkgs.pulseaudio}/bin/pulseaudio "$WORK"
  touch "$out"
''

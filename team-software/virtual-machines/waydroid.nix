{ pkgs, app, waydroid ? pkgs.waydroid-nftables }:

let
  inherit (pkgs) lib;
  withPaths = file: values: lib.replaceStrings
    (map (key: "@${key}@") (lib.attrNames values))
    (map toString (lib.attrValues values))
    (builtins.readFile file);
  espeak = pkgs.fetchurl {
    url = "https://f-droid.org/repo/com.reecedunn.espeak_22.apk";
    hash = "sha256-Cngi/sVNf3rnWf/tya/qp3+AlYexcfshAZmHh4Iex5A=";
  };
  backtalk = pkgs.fetchurl {
    url = "https://github.com/trypsynth/backtalk/releases/download/latest/backtalk.apk";
    hash = "sha256-dabYwQJpOTtwV8JwVjTOGRdso5Udatb08yVaiKkY/gs=";
  };
  window = pkgs.writeShellApplication {
    name = "sona-android-window";
    runtimeInputs = [ pkgs.coreutils pkgs.gnugrep pkgs.weston waydroid ];
    text = builtins.readFile ./android-window.sh;
  };
  start = pkgs.writeShellApplication {
    name = "android-start";
    runtimeInputs = [ pkgs.systemd pkgs.speechd pkgs.gnugrep waydroid ];
    text = withPaths ./android-start.sh { window = lib.getExe window; };
  };
  stop = pkgs.writeShellApplication {
    name = "android-stop";
    runtimeInputs = [ pkgs.systemd ];
    text = ''systemctl --user stop sona-waydroid-window.service'';
  };
  admin = pkgs.writeShellApplication {
    name = "sona-android-admin";
    runtimeInputs = with pkgs; [ coreutils gnugrep gnused util-linux waydroid ];
    text = builtins.readFile ./android-admin.sh;
  };
  setup = pkgs.writeShellApplication {
    name = "android-setup";
    runtimeInputs = [ pkgs.coreutils pkgs.speechd pkgs.util-linux waydroid ];
    text = withPaths ./android-setup.sh {
      inherit espeak backtalk;
      start = lib.getExe start;
      admin = lib.getExe admin;
    };
  };
  android = pkgs.makeDesktopItem {
    name = "sona-android";
    desktopName = "Android";
    exec = "android-start";
    icon = "phone";
    categories = [ "System" "Emulator" ];
  };
  installer = pkgs.makeDesktopItem {
    name = "sona-android-setup";
    desktopName = "Android Setup";
    exec = "android-setup";
    terminal = true;
    icon = "phone";
    categories = [ "System" "Emulator" ];
  };
in pkgs.symlinkJoin {
  name = "accessible-waydroid-${app.version}";
  paths = [ start stop setup android installer ];
  meta = {
    description = app.about;
    mainProgram = "android-start";
    platforms = [ "x86_64-linux" ];
  };
}

# checks/restart-test-app.nix: a small program with a window, for the tests
# of what an update starts again (checks/restart-after-update-vm-test.py,
# checks/restart-window-test.py). It writes which version it is to
# /tmp/test-app-PID, or $SONA_TEST_APP_LOG/test-app-PID when that is set,
# and quits when its window is closed.
{ stdenv, python3, wrapGAppsHook3, gobject-introspection, gtk3, version }:

stdenv.mkDerivation {
  pname = "sona-restart-test-app";
  inherit version;
  dontUnpack = true;
  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection ];
  buildInputs = [ gtk3 ];
  installPhase = ''
    mkdir -p $out/bin $out/share/applications
    cat > $out/bin/sona-restart-test-app <<'END'
    #!${python3.withPackages (ps: [ ps.pygobject3 ])}/bin/python3
    import os, gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    folder = os.environ.get("SONA_TEST_APP_LOG") or "/tmp"
    with open(os.path.join(folder, f"test-app-{os.getpid()}"), "w") as f:
        f.write("${version}")
    w = Gtk.Window(title="Restart Test App ${version}")
    w.add(Gtk.Label(label="The restart test's program, version ${version}"))
    w.connect("destroy", Gtk.main_quit)
    w.show_all()
    Gtk.main()
    END
    chmod +x $out/bin/sona-restart-test-app
    cat > $out/share/applications/sona-restart-test-app.desktop <<'END'
    [Desktop Entry]
    Type=Application
    Name=Restart Test App
    Exec=sona-restart-test-app
    END
  '';
}

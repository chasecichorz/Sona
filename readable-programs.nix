# readable-programs.nix: programs by others that Sona changes a little, so
# that a screen reader can read them. An overlay of nixpkgs (sona.nix), also
# used on the newest versions of programs that people add
# (newest-programs.nix). They are changed in how they start and not in what
# they are, so they still come ready-built.
_: prev: {
  # Google Chrome (All Software in Sona Manager) only shows Linda its
  # web pages when it is told a screen reader is there, and it doesn't
  # notice Linda by itself, so pages read as nothing. This starts it with
  # its accessibility always on, however it is opened.
  google-chrome = prev.google-chrome.override {
    commandLineArgs = "--force-renderer-accessibility";
  };
  # Telegram checks for ScreenReaderEnabled on the X11 accessibility bus.
  # The bus on Sona only exposes IsEnabled. Tell Telegram a reader is
  # present in its own launcher, including when D-Bus starts it for a link.
  telegram-desktop = prev.telegram-desktop.overrideAttrs (old: {
    preFixup = (old.preFixup or "") + ''
      qtWrapperArgs+=(--set QT_LINUX_ACCESSIBILITY_ALWAYS_ON 1)
    '';
  });
}

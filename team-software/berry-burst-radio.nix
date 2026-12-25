# Berry Burst Radio, by Jessica Mangan (github.com/blindgamer/berry-burst-radio,
# GPL-3.0-or-later), optional team program. Sona fetches it from its mirror,
# sona-linux/berry-burst-radio (tools/mirrors.conf), and builds it with the
# package.nix in its own repository, as it is.
{ callPackage, src }:

callPackage "${src}/package.nix" { }

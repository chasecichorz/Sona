# VMware's guest tools discs: what "Install VMware Tools" puts in a virtual
# machine's CD drive, so the guest gets its drivers, the right screen size,
# a shared clipboard and shared folders.
#
# On other systems VMware downloads these the first time one is needed, into
# its own folder. On NixOS that folder can't be written to. Together the
# discs are about 560 MB, which would make Sona's install disc too big for
# an 8 GB USB stick, so they are not part of Sona. This file is only the
# list of them: where VMware publishes each one (packages.vmware.com), its
# SHA-256, and which guests it is for. Sona Manager's "VMware Guest Tools"
# category downloads the ones someone asks for into
# /var/lib/sona/vmware-tools, where VMware's folder has links to them (see
# sona.nix).
#
# "name" is what VMware's own list (isoimages_manifest.txt) calls the disc.
# "usual" discs are the ones most people need. "frozen" discs are VMware's
# last ones for systems it no longer updates.
# Arch reads this same manifest without needing Nix.
(builtins.fromJSON (builtins.readFile ./sona-tools/vmware-tools.json)).discs

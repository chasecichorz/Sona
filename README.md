# Sona

An accessible Linux system that talks from the moment it starts, with no command line to learn.

**Website and full guide: https://sonalinux.com**

## What Sona is

Sona is a free Linux system made by and for blind and low-vision people. When you start a computer from Sona, the Linda screen reader is already talking, so you are never left in silence. Linda is NVDA brought to Linux, so most NVDA commands work the way you expect.

Everything you need is set up for you: a desktop made for the keyboard and a screen reader, email, a web browser, music, TeamTalk, RS Games, and dictation. A program called Sona Manager lets you install software, change settings, manage your sound, Wi-Fi, printers and accounts, check the computer's health, and get help from a trusted Sona helper or a sighted helper, all in plain windows that a screen reader reads. You never have to type a command.

Sona is built on NixOS. Sona is not an official NixOS project; questions about Sona go to the Sona people, not to NixOS.

## Download

Download Sona (about 9 GB): https://sonalinux.com/sona.iso

This is a disk image (an ISO file) for a 64-bit PC or an Intel Mac. You can try Sona from it before you install. Installing needs an internet connection, by network cable or Wi-Fi; the installer helps you join a Wi-Fi network first.

- Check the download (optional): compare it with https://sonalinux.com/sona.iso.sha256
- Second copy: https://sourceforge.net/projects/sona-linux/files/sona.iso/download
- See what's new: https://sonalinux.com/whats-new.html

## Install from Windows, without a USB stick

If your computer runs Windows 10 or 11, the Sona Linux Installer can put Sona on it with no USB stick: next to Windows, or in place of it. It works with NVDA and Narrator, and speaks each step itself when no screen reader is running.

Download the installer: https://sonalinux.com/SonaLinuxInstaller.exe

Source code: https://github.com/sona-linux/sona-linux-installer

Full steps are on the website: https://sonalinux.com

## Put Sona on a USB stick

You need a USB stick of 16 GB or more. Writing Sona to it erases everything already on the stick.

- Windows: use Rufus, in "Write in DD Image mode", not "ISO Image mode". balenaEtcher does not make a working Sona stick at the moment.
- Mac: use `dd`, for example `sudo dd if=sona.iso of=/dev/rdisk4 bs=4m`
- Linux: use GNOME Disks (Restore Disk Image), or `sudo dd if=sona.iso of=/dev/sdX bs=4M status=progress oflag=sync`

Start your computer from the USB stick. Sona starts talking by itself. Try it first with *Test This Computer*, then choose *Install Sona* when you are ready. Trying Sona from the USB stick changes nothing on your computer until you choose to install.

## What is included

- **Linda**, the screen reader, talking from the start, with the OpenEVV voice. Control+Alt+N brings Linda back if it ever stops. Orca is there too, and Fenrir talks on the text consoles.
- **The Sona desktop**, Sona's own, made for the keyboard and a screen reader. There is no panel and no field of icons to hunt through: the menu is on the Windows key, the Desktop is one plain list, notifications are spoken and kept in a list you can go back to, and the time is one key away.
- **Sona Manager**, a single accessible window for finding and installing software, sound, speech, Wi-Fi, printers and scanners, system information, disk space, a health check, settings, and getting help.
- **Getting help:** press Control+Alt+H anywhere and Sona Manager opens on Get Support. With Sona Assist, a trusted Sona helper connects and fixes the computer, even when the screen reader is not talking. A sighted helper such as Aira can connect with TeamViewer, set up for you with one button.
- **Dictation:** press Alt+Shift+D, talk, and press it again, and your words are typed for you. It runs on your own computer, so nothing you say is sent anywhere.
- **Programs made for Sona:** Sona Media Center (radio, podcasts, YouTube, music, audiobooks and CDs), Talking Maps (weather, places nearby, directions and weather alerts), the Talking Clock (chimes, alarms and timers), Postroom (email made for screen readers), and Sona Jukebox.
- **AI helpers that talk:** the Claude Code Window puts Claude Code in a window made for screen readers, with each reply read aloud; Claude Code and Codex in the terminal read their replies aloud too.
- **Talking and games:** TeamTalk 5 for voice chat, and RS Games, the accessible online games.
- **Everyday programs:** Brave (web browser), Postroom, Evolution and Thunderbird (email), Spotify, VLC, Steam, and Wine, so Windows programs talk with Linda. Many more are a click away in Sona Manager.
- **Sound packs:** choose Oxygen, Windows XP, Ocean, Yaru or freedesktop for your desktop sounds.
- **Hardware set up for you:** the installer sets up NVIDIA's driver by itself for GTX 16, RTX and newer cards, Sona Manager sets it up afterwards for GTX 900 and 1000 cards, and the installer adds the guest tools for VMware, VirtualBox and QEMU virtual machines. On Intel Macs that need it, Broadcom's Wi-Fi driver is set up for you.

## For developers

This repository is the source code for Sona.

Build the ISO with:

```sh
nix build .#sona-iso
```

## Contributing

Anyone can help, and most ways need no programming: bug reports, ideas, testing, trying Sona on your hardware, the manual, your own programs, or Sona's code. [CONTRIBUTING.txt](CONTRIBUTING.txt) explains every way, step by step.

## Getting help and keeping in touch

Sona is made by a small group of blind users. If you have a question, want to help, or hit a problem, get in touch:

- Email: support@sonalinux.com
- Website: https://sonalinux.com
- Project page: https://sourceforge.net/projects/sona-linux
- Source code: https://github.com/sona-linux/Sona

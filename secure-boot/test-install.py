"""Install Sona from the Secure Boot disc onto an empty disk in a hidden
QEMU/KVM guest with Secure Boot on (Microsoft's keys enrolled), then start
the installed disk by itself.

    python3 test-install.py DISC.iso OVMF-FV-FOLDER NEW-OUTPUT-FOLDER

On the disc, through the guest agent, it does what the installer does once
Install is pressed: a GPT disk with an EFI system partition and a root
partition, nixos-generate-config, the disc's sona-install files in
/etc/nixos with Minimal Sona, sona-hardware.json from the installer's own
hardware code (which must say "secure-boot", as the guest started with
Secure Boot on), a configuration.nix with the boot loader lines the
installer writes (systemd-boot; Sona's Secure Boot takes its place), and
nixos-install --flake /mnt/etc/nixos#sona.

Then the installed disk starts alone: Secure Boot on, not in setup mode,
the kernel locked down and Ubuntu's, Sona's boot menu, the desktop
running, and Linda says it is running. Its sound is recorded (boot.wav).

The guest's network is QEMU's own user network (installing fetches what
the disc lacks). Nothing on the host is started but QEMU, inside its own
D-Bus session, with a stand-in spd-say on PATH; only copies of the
firmware's variables and the new disk are written.
"""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

spec = importlib.util.spec_from_file_location("live", Path(__file__).with_name("test-live.py"))
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)
Channel = live.Channel

fails = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    if not cond:
        fails.append(what)


CONFIGURATION = """{ config, pkgs, ... }:
{
  imports = [ ./hardware-configuration.nix ];
  # As the installer writes it. Sona's Secure Boot takes its place.
  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;
  networking.hostName = "sona-sb";
  networking.networkmanager.enable = true;
  time.timeZone = "America/Chicago";
  i18n.defaultLocale = "en_US.UTF-8";
  services.xserver.xkb = { layout = "us"; variant = ""; };
  users.users.tester = { isNormalUser = true; description = "Tester"; extraGroups = [ "networkmanager" "wheel" "audio" "video" "brlapi" ]; };
  services.displayManager.autoLogin.enable = true;
  services.displayManager.autoLogin.user = "tester";
  nixpkgs.config.allowUnfree = true;
  # For this test: the guest agent answers it.
  services.qemuGuest.enable = true;
  system.stateVersion = "26.11";
}
"""

INSTALL = r"""
set -eux
export PATH=/run/current-system/sw/bin:/run/wrappers/bin
d=/dev/vda
printf 'label: gpt\n,512M,U\n,,L\n' | sfdisk --wipe always $d
udevadm settle
mkfs.fat -F 32 -n ESP ${d}1
mkfs.ext4 -q -F -L nixos ${d}2
mount ${d}2 /mnt
mkdir -p /mnt/boot
mount -o umask=077 ${d}1 /mnt/boot
nixos-generate-config --root /mnt
cp -r /run/current-system/sw/share/sona-install/. /mnt/etc/nixos/
chmod -R u+w /mnt/etc/nixos
sed -i 's/@@username@@/tester/' /mnt/etc/nixos/flake.nix
python3 /run/current-system/sw/share/sona/sona_hardware.py --json > /mnt/etc/nixos/sona-hardware.json
echo '{"base": "minimal", "removed": [], "added": []}' > /mnt/etc/nixos/sona-programs.json
cat > /mnt/etc/nixos/configuration.nix <<'NIX'
@CONFIGURATION@
NIX
echo "HARDWARE $(cat /mnt/etc/nixos/sona-hardware.json)"
nixos-install --flake /mnt/etc/nixos#sona --no-root-passwd --no-channel-copy > /tmp/install.log 2>&1 \
  || { tail -60 /tmp/install.log; exit 1; }
tail -5 /tmp/install.log
ls /mnt/boot/EFI /mnt/boot/EFI/ubuntu /mnt/boot/EFI/BOOT
grep -c '^menuentry' /mnt/boot/EFI/ubuntu/grub.cfg
umount -R /mnt
echo INSTALLED
"""

REPORT = r"""
set -u
export PATH=/run/current-system/sw/bin:/run/wrappers/bin
echo "Kernel $(uname -r)"
for variable in SecureBoot SetupMode; do
  file=/sys/firmware/efi/efivars/$variable-8be4df61-93ca-11d2-aa0d-00e098032b8c
  echo "$variable=$(od -An -tu1 -j4 -N1 "$file" | tr -d ' ')"
done
cat /sys/kernel/security/lockdown
echo "Desktop $(systemctl is-active display-manager)"
echo "Entries $(grep -c '^menuentry' /boot/EFI/ubuntu/grub.cfg)"
efibootmgr | grep -i '^Boot.*sona' || true
set -- /tmp/.X11-unix/X*
if [ -S "$1" ]; then
  display=${1##*/X}
  userdir=/run/user/$(id -u tester)
  runuser -u tester -- env DISPLAY=":$display" HOME=/home/tester XDG_RUNTIME_DIR="$userdir" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$userdir/bus" sona-reader
else
  echo "No X display"
fi
"""


def run(agent, script, timeout):
    pid = agent.call('guest-exec', path='/bin/sh', arg=['-c', script],
                     **{'capture-output': True})['pid']
    end = time.time() + timeout
    while time.time() < end:
        status = agent.call('guest-exec-status', pid=pid)
        if status['exited']:
            out = base64.b64decode(status.get('out-data', '')).decode(errors='replace')
            err = base64.b64decode(status.get('err-data', '')).decode(errors='replace')
            return status.get('exitcode'), out + err
        time.sleep(2)
    raise TimeoutError('the guest took too long')


def qemu(tmp, out, name, media, steps, record=False):
    cmd = ['dbus-run-session', '--', 'qemu-system-x86_64', '-enable-kvm', '-cpu', 'host',
           '-machine', 'q35,smm=on', '-global', 'driver=cfi.pflash01,property=secure,value=on',
           '-m', '6144', '-smp', '4', '-display', 'none', '-vga', 'std',
           '-nic', 'user,model=virtio-net-pci',
           '-audiodev', 'none,id=a', '-device', 'intel-hda', '-device', 'hda-output,audiodev=a',
           '-drive', 'if=pflash,format=raw,unit=0,file=code.fd,readonly=on',
           '-drive', 'if=pflash,format=raw,unit=1,file=vars.fd',
           '-drive', 'if=virtio,format=raw,file=disk.img',
           '-device', 'virtio-serial-pci', '-chardev', 'socket,id=ga,path=agent,server=on,wait=off',
           '-device', 'virtserialport,chardev=ga,name=org.qemu.guest_agent.0',
           '-serial', f'file:serial-{name}.log', '-qmp', 'unix:qmp,server=on,wait=off',
           '-no-reboot', '-S', *media]
    env = dict(HOME=str(tmp / 'home'), XDG_CONFIG_HOME=str(tmp / 'config'),
               XDG_RUNTIME_DIR=str(tmp / 'run'), PATH=str(tmp / 'bin') + ':' + os.environ['PATH'])
    for sock in ('agent', 'qmp'):
        (tmp / sock).unlink(missing_ok=True)
    qmp = None
    with (out / f'qemu-{name}.log').open('w') as log, subprocess.Popen(
            cmd, cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            for _ in range(100):
                if (tmp / 'qmp').is_socket():
                    break
                time.sleep(.1)
            qmp = Channel(tmp / 'qmp', 10)
            json.loads(qmp.reader.readline())
            qmp.call('qmp_capabilities')
            if record:
                qmp.call('human-monitor-command', **{'command-line': 'wavcapture boot.wav a'})
            qmp.call('cont')
            agent = Channel(tmp / 'agent', 15)
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError(f'QEMU stopped, see serial-{name}.log')
                if agent.call('guest-ping') is not None:
                    break
            else:
                raise TimeoutError(f'No guest agent ({name})')
            steps(agent)
        finally:
            if qmp and process.poll() is None:
                for command in ([('screendump', dict(filename=f'screen-{name}.png', format='png'))]
                                + ([('human-monitor-command', {'command-line': 'stopcapture 0'})]
                                   if record else [])
                                + [('quit', {})]):
                    try:
                        qmp.call(command[0], **command[1])
                    except (OSError, ValueError, RuntimeError):
                        pass
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.terminate()
            for f in (f'serial-{name}.log', f'screen-{name}.png', 'boot.wav'):
                if (tmp / f).exists():
                    shutil.move(tmp / f, out / f)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disc', type=Path)
    parser.add_argument('firmware', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix='sbt.', dir='/tmp') as folder:
        tmp = Path(folder)
        for sub in ('home', 'run', 'config', 'bin'):
            (tmp / sub).mkdir(mode=0o700)
        stub = tmp / 'bin/spd-say'
        stub.write_text('#!/bin/sh\nexit 1\n')
        stub.chmod(0o700)
        if shutil.which('spd-say', path=str(tmp / 'bin') + ':' + os.environ['PATH']) != str(stub):
            raise RuntimeError('Missing speech stand-in')
        shutil.copyfile(args.firmware / 'OVMF_VARS.ms.fd', tmp / 'vars.fd')
        os.symlink((args.firmware / 'OVMF_CODE.ms.fd').resolve(strict=True), tmp / 'code.fd')
        os.symlink(args.disc.resolve(strict=True), tmp / 'disc.iso')
        with open(tmp / 'disk.img', 'wb') as f:
            f.truncate(64 << 30)

        def install(agent):
            print('The disc answers. Installing Minimal Sona (this takes a while).', flush=True)
            code, text = run(agent, INSTALL.replace('@CONFIGURATION@', CONFIGURATION), 4 * 3600)
            (out / 'install.txt').write_text(text)
            print(text[-3000:], flush=True)
            check(code == 0 and 'INSTALLED' in text, 'Sona installs from the Secure Boot disc')
            check('"secure-boot": true' in text, 'the installer saw Secure Boot and noted it')
            try:
                agent.call('guest-shutdown')
            except (OSError, ValueError, RuntimeError):
                pass

        def installed(agent):
            print('The installed disk answers. Waiting for the desktop.', flush=True)
            time.sleep(45)
            code, text = run(agent, REPORT, 120)
            (out / 'state.txt').write_text(text)
            print(text, flush=True)
            lines = text.splitlines()
            check('SecureBoot=1' in lines and 'SetupMode=0' in lines, 'installed: Secure Boot is on')
            check('[integrity]' in text or '[confidentiality]' in text, 'installed: the kernel is locked down')
            check(any(x.startswith('Kernel ') and x.endswith('-generic') for x in lines),
                  "installed: Ubuntu's kernel runs")
            check('Entries 1' in lines, 'installed: the boot menu lists the version')
            check('Desktop active' in lines, 'installed: the desktop is running')
            check('Your screen reader is Linda. It is running.' in text, 'installed: Linda is running')

        qemu(tmp, out, 'install', ['-cdrom', 'disc.iso', '-boot', 'once=d'], install)
        if not fails:
            qemu(tmp, out, 'installed', [], installed, record=True)
    if fails:
        raise SystemExit('FAILED: ' + '; '.join(fails))
    print('ALL PASSED')


if __name__ == '__main__':
    main()

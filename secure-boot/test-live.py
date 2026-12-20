"""Boot the live ISO without touching the host display, audio or firmware.

Run from the worktree as documented in LOG.md. The guest has no network
or writable disk. Its own QEMU guest agent reports the firmware state.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import select
import shutil
import socket
import subprocess
import tempfile
import time


class Channel:
    def __init__(self, path, timeout):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(timeout)
        self.sock.connect(str(path))
        self.reader = self.sock.makefile('rb')
        self.request = 0

    def call(self, command, **args):
        self.request += 1
        data = dict(execute=command, arguments=args, id=self.request)
        self.sock.sendall((json.dumps(data) + '\n').encode())
        if command == 'guest-ping' and not select.select([self.sock], [], [], 2)[0]:
            return None
        while True:
            msg = json.loads(self.reader.readline())
            if msg.get('id') != self.request:
                continue
            if 'error' in msg:
                raise RuntimeError(msg['error'])
            if 'return' in msg:
                return msg['return']


def report(agent):
    script = """
    set -eu
    export PATH=/run/current-system/sw/bin
    echo "Kernel $(uname -r)"
    echo "System $(readlink -f /run/current-system)"
    for variable in SecureBoot SetupMode; do
      file=/sys/firmware/efi/efivars/$variable-8be4df61-93ca-11d2-aa0d-00e098032b8c
      echo "$variable=$(od -An -tu1 -j4 -N1 "$file" | tr -d ' ')"
    done
    cat /sys/kernel/security/lockdown
    systemctl is-active display-manager
    findmnt -n -o FSTYPE /iso
    cat /proc/asound/cards
    echo "Audio module signature type: $(modinfo -F sig_id snd_hda_intel)"
    # Linda tracks a separate lock per display. This is the guest's X socket.
    set -- /tmp/.X11-unix/X*
    test -S "$1"
    display=${1##*/X}
    userdir=/run/user/$(id -u nixos)
    runuser -u nixos -- env DISPLAY=":$display" HOME=/home/nixos XDG_RUNTIME_DIR="$userdir" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=$userdir/bus" sona-reader
    """
    pid = agent.call('guest-exec', path='/bin/sh', arg=['-c', script],
                     **{'capture-output': True})['pid']
    for _ in range(50):
        status = agent.call('guest-exec-status', pid=pid)
        if status['exited']:
            out = base64.b64decode(status.get('out-data', '')).decode()
            if status.get('exitcode') != 0:
                raise RuntimeError(out + base64.b64decode(status.get('err-data', '')).decode())
            return out
        time.sleep(.2)
    raise TimeoutError('guest status')


def boot(args, tmp):
    out = args.output.resolve()
    out.mkdir(mode=0o700)
    for folder in ('home', 'run', 'config', 'bin'):
        (tmp / folder).mkdir(mode=0o700)
    stub = tmp / 'bin/spd-say'
    stub.write_text('#!/bin/sh\nexit 1\n')
    stub.chmod(0o700)
    env = dict(HOME=str(tmp / 'home'), XDG_CONFIG_HOME=str(tmp / 'config'),
               XDG_RUNTIME_DIR=str(tmp / 'run'), PATH=str(tmp / 'bin') + ':' + os.environ['PATH'])
    if shutil.which('spd-say', path=env['PATH']) != str(stub):
        raise RuntimeError('Missing speech stand-in')
    shutil.copyfile(args.firmware / 'OVMF_VARS.ms.fd', tmp / 'vars.fd')
    # Only a temporary copy of the firmware variables is ever writable.
    os.symlink(args.image.resolve(strict=True), tmp / 'live.iso')
    os.symlink((args.firmware / 'OVMF_CODE.ms.fd').resolve(strict=True), tmp / 'code.fd')
    media = ['-cdrom', 'live.iso']
    if args.usb:
        media = ['-device', 'qemu-xhci', '-drive', 'if=none,id=usb,format=raw,readonly=on,file=live.iso',
                 '-device', 'usb-storage,drive=usb,removable=on,bootindex=1']
    cmd = ['dbus-run-session', '--', 'qemu-system-x86_64', '-enable-kvm', '-cpu', 'host',
           '-machine', 'q35,smm=on', '-global', 'driver=cfi.pflash01,property=secure,value=on',
           '-m', '6144', '-smp', '4', '-display', 'none', '-vga', 'std', '-nic', 'none',
           '-audiodev', 'none,id=a', '-device', 'intel-hda', '-device', 'hda-output,audiodev=a',
           '-drive', 'if=pflash,format=raw,unit=0,file=code.fd,readonly=on',
           '-drive', 'if=pflash,format=raw,unit=1,file=vars.fd',
           '-device', 'virtio-serial-pci', '-chardev', 'socket,id=ga,path=agent,server=on,wait=off',
           '-device', 'virtserialport,chardev=ga,name=org.qemu.guest_agent.0',
           '-serial', 'file:serial.log', '-qmp', 'unix:qmp,server=on,wait=off',
           '-no-reboot', '-S', *media]
    qmp = None
    with (out / 'qemu.log').open('w') as log, subprocess.Popen(
            cmd, cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            for _ in range(100):
                if (tmp / 'qmp').is_socket():
                    break
                if process.poll() is not None:
                    raise RuntimeError('See qemu.log')
                time.sleep(.1)
            qmp = Channel(tmp / 'qmp', 10)
            if 'QMP' not in json.loads(qmp.reader.readline()):
                raise RuntimeError('Could not connect to QEMU')
            qmp.call('qmp_capabilities')
            reply = qmp.call('human-monitor-command', **{'command-line': 'wavcapture boot.wav a'})
            if reply.strip() and "deprecated" not in reply:
                raise RuntimeError(reply)
            qmp.call('cont')
            if args.expect_rejection:
                for _ in range(60):
                    serial = (tmp / 'serial.log').read_text(errors='replace')
                    if 'error: bad shim lock signature' in serial.lower():
                        print('GRUB rejected the unsigned kernel.')
                        return
                    time.sleep(.5)
                raise RuntimeError('No explicit GRUB signature rejection. See serial.log and desktop.png')
            # Firmware and the virtio driver may discard early messages.
            # Keep retrying the harmless ping until the guest replies.
            agent = Channel(tmp / 'agent', 15)
            for _ in range(60):
                if agent.call('guest-ping') is not None:
                    break
            else:
                raise TimeoutError('No guest agent after 120 seconds')
            print('Guest agent ready. Recording desktop startup.', flush=True)
            time.sleep(32)
            state = report(agent)
            (out / 'state.txt').write_text(state)
            print(state, flush=True)
            if not {'SecureBoot=1', 'SetupMode=0', 'active', 'iso9660'}.issubset(state.splitlines()):
                raise RuntimeError('Unexpected boot state')
            if 'Your screen reader is Linda. It is running.' not in state:
                raise RuntimeError('Linda did not report running')
            if '[integrity]' not in state and '[confidentiality]' not in state:
                raise RuntimeError('Kernel lockdown is off')
        finally:
            if qmp and process.poll() is None:
                try:
                    qmp.call('screendump', filename='desktop.png', format='png')
                    qmp.call('human-monitor-command', **{'command-line': 'stopcapture 0'})
                except (OSError, ValueError, RuntimeError):
                    pass
                try:
                    qmp.call('quit')
                except (OSError, ValueError, RuntimeError):
                    pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
            for name in ('serial.log', 'desktop.png', 'boot.wav'):
                if (tmp / name).exists():
                    shutil.move(tmp / name, out / name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('firmware', type=Path, help='OVMFFull.fd/FV directory')
    parser.add_argument('output', type=Path, help='new evidence folder')
    parser.add_argument('--usb', action='store_true')
    parser.add_argument('--expect-rejection', action='store_true', help='test an unsigned control kernel')
    with tempfile.TemporaryDirectory(prefix='sb.', dir='/tmp') as folder:
        boot(parser.parse_args(), Path(folder))

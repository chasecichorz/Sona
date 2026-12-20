"""Boot an installed disk with Sona's Secure Boot loader (installed.nix) in a
hidden QEMU/KVM guest with Microsoft's keys enrolled, and try what an
installed computer does with it:

1. The first boot (from the firmware's fallback, as after an install):
   Secure Boot on, not in setup mode, the kernel locked down, version
   "one", one entry in the boot menu.
2. Switch to version "two" (as an update does): two entries, two first;
   the firmware gets a "Sona" entry. Then an unsigned version: the loader
   refuses it and the menu stays as it was.
3. Boot again: version "two" runs, by the "Sona" entry.
4. Go back (as Sona Manager's undo does): boot again, version "one".

    python3 test-installed.py DISK.img OVMF-FV-FOLDER NEW-OUTPUT-FOLDER ONE TWO UNSIGNED

ONE, TWO and UNSIGNED are the store paths of the three versions (see
sona-secure-boot-disk in flake.nix). The guest has no network and no
display; only a copy of the disk and of the firmware's variables is
written. Nothing on the host is started but QEMU, inside its own D-Bus
session, with a stand-in spd-say on PATH.
"""
import argparse
import base64
import importlib.util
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


def run(agent, script, timeout=300):
    """A shell script in the guest: (exit code, output)."""
    pid = agent.call('guest-exec', path='/bin/sh',
                     arg=['-c', 'export PATH=/run/current-system/sw/bin\n' + script],
                     **{'capture-output': True})['pid']
    end = time.time() + timeout
    while time.time() < end:
        status = agent.call('guest-exec-status', pid=pid)
        if status['exited']:
            out = base64.b64decode(status.get('out-data', '')).decode(errors='replace')
            err = base64.b64decode(status.get('err-data', '')).decode(errors='replace')
            return status.get('exitcode'), out + err
        time.sleep(.3)
    raise TimeoutError(script)


STATE = """
for variable in SecureBoot SetupMode; do
  file=/sys/firmware/efi/efivars/$variable-8be4df61-93ca-11d2-aa0d-00e098032b8c
  echo "$variable=$(od -An -tu1 -j4 -N1 "$file" | tr -d ' ')"
done
cat /sys/kernel/security/lockdown
echo "Version $(cat /etc/sona-sb-version)"
echo "Entries $(grep -c '^menuentry' /boot/EFI/ubuntu/grub.cfg)"
echo "Current $(efibootmgr | grep '^BootCurrent' | cut -d' ' -f2)"
efibootmgr | grep -i 'sona' || true
"""


def boot(tmp, out, name, steps):
    """One boot of the disk; steps(agent) runs once the guest answers.
    The guest is shut down from inside at the end."""
    cmd = ['dbus-run-session', '--', 'qemu-system-x86_64', '-enable-kvm', '-cpu', 'host',
           '-machine', 'q35,smm=on', '-global', 'driver=cfi.pflash01,property=secure,value=on',
           '-m', '2048', '-smp', '2', '-display', 'none', '-vga', 'std', '-nic', 'none',
           '-drive', 'if=pflash,format=raw,unit=0,file=code.fd,readonly=on',
           '-drive', 'if=pflash,format=raw,unit=1,file=vars.fd',
           '-drive', 'if=virtio,format=raw,file=disk.img',
           '-device', 'virtio-serial-pci', '-chardev', 'socket,id=ga,path=agent,server=on,wait=off',
           '-device', 'virtserialport,chardev=ga,name=org.qemu.guest_agent.0',
           '-serial', f'file:serial-{name}.log', '-no-reboot']
    env = dict(HOME=str(tmp / 'home'), XDG_CONFIG_HOME=str(tmp / 'config'),
               XDG_RUNTIME_DIR=str(tmp / 'run'), PATH=str(tmp / 'bin') + ':' + os.environ['PATH'])
    (tmp / 'agent').unlink(missing_ok=True)
    with (out / f'qemu-{name}.log').open('w') as log, subprocess.Popen(
            cmd, cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            for _ in range(100):
                if (tmp / 'agent').is_socket():
                    break
                time.sleep(.1)
            agent = Channel(tmp / 'agent', 15)
            for _ in range(90):
                if process.poll() is not None:
                    raise RuntimeError(f'QEMU stopped, see serial-{name}.log')
                if agent.call('guest-ping') is not None:
                    break
            else:
                raise TimeoutError(f'No guest agent in boot {name}')
            steps(agent)
            try:
                agent.call('guest-shutdown')
            except (OSError, ValueError, RuntimeError):
                pass
            process.wait(timeout=120)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=20)
            if (tmp / f'serial-{name}.log').exists():
                shutil.copy(tmp / f'serial-{name}.log', out)


def state(agent, name, out):
    code, text = run(agent, STATE)
    (out / f'state-{name}.txt').write_text(text)
    print(text, flush=True)
    lines = text.splitlines()
    check('SecureBoot=1' in lines and 'SetupMode=0' in lines, f'{name}: Secure Boot is on')
    check('[integrity]' in text or '[confidentiality]' in text, f'{name}: the kernel is locked down')
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disk', type=Path)
    parser.add_argument('firmware', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('one')
    parser.add_argument('two')
    parser.add_argument('unsigned')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix='sbi.', dir='/tmp') as folder:
        tmp = Path(folder)
        for sub in ('home', 'run', 'config', 'bin'):
            (tmp / sub).mkdir(mode=0o700)
        stub = tmp / 'bin/spd-say'
        stub.write_text('#!/bin/sh\nexit 1\n')
        stub.chmod(0o700)
        shutil.copyfile(args.firmware / 'OVMF_VARS.ms.fd', tmp / 'vars.fd')
        os.symlink((args.firmware / 'OVMF_CODE.ms.fd').resolve(strict=True), tmp / 'code.fd')
        shutil.copyfile(args.disk, tmp / 'disk.img')
        (tmp / 'disk.img').chmod(0o600)

        def first(agent):
            lines = state(agent, 'one', out)
            check('Version one' in lines, 'one: the first version runs')
            check('Entries 1' in lines, 'one: the menu lists one version')
            code, text = run(agent, f"""
                nix-env -p /nix/var/nix/profiles/system --set {args.two}
                /nix/var/nix/profiles/system/bin/switch-to-configuration boot
                """)
            print(text, flush=True)
            check(code == 0, 'switching to version two works')
            code, text = run(agent, "grep '^menuentry' /boot/EFI/ubuntu/grub.cfg; efibootmgr")
            print(text, flush=True)
            entries = [x for x in text.splitlines() if x.startswith('menuentry')]
            check(len(entries) == 2, 'the menu lists two versions')
            check(bool(entries) and 'version 2' in entries[0], 'the new version is first')
            check('Sona' in text, 'the firmware has a Sona entry')
            before = run(agent, 'cat /boot/EFI/ubuntu/grub.cfg')[1]
            code, text = run(agent, f"""
                nix-env -p /nix/var/nix/profiles/system --set {args.unsigned}
                /nix/var/nix/profiles/system/bin/switch-to-configuration boot
                """)
            print(text, flush=True)
            check(code != 0 and 'not Ubuntu' in text, 'an unsigned kernel is refused')
            check(run(agent, 'cat /boot/EFI/ubuntu/grub.cfg')[1] == before,
                  'the menu stays as it was')
            # As after a failed update: the profile goes back to two.
            code, text = run(agent, """
                nix-env -p /nix/var/nix/profiles/system --rollback
                /nix/var/nix/profiles/system/bin/switch-to-configuration boot
                """)
            check(code == 0, 'back on version two for the next boot')

        def second(agent):
            lines = state(agent, 'two', out)
            check('Version two' in lines, 'two: the update runs after a restart')
            code, text = run(agent, """
                nix-env -p /nix/var/nix/profiles/system --rollback
                /nix/var/nix/profiles/system/bin/switch-to-configuration boot
                """)
            print(text, flush=True)
            check(code == 0, 'going back works')

        def third(agent):
            lines = state(agent, 'back', out)
            check('Version one' in lines, 'back: the earlier version runs again')

        boot(tmp, out, 'one', first)
        boot(tmp, out, 'two', second)
        boot(tmp, out, 'back', third)
    if fails:
        raise SystemExit('FAILED: ' + '; '.join(fails))
    print('ALL PASSED')


if __name__ == '__main__':
    main()

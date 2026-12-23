"""Print candidate Ubuntu package pins after checking the signed archive.

This does not write to the repository. Compare the result with ubuntu.json
and test the new ISO before accepting an update. Requires gpg, gpgv, dpkg
and curl. The normal Nix build uses only the reviewed, fixed hashes.
"""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import lzma
from pathlib import Path
import re
import subprocess
import tempfile


SIGNER = 'F6ECB3762474EDA9D21B7022871920D1991BC93C'
INDEX = 'main/binary-amd64/Packages.xz'
SUITE = 'resolute'


def fetch(url):
    return subprocess.check_output(['curl', '-fsSL', '--proto', '=https', '--retry', '2',
                                    '--max-time', '90', url])


def archive(directory):
    key = fetch('https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x' + SIGNER)
    keyring = directory / 'archive.gpg'
    subprocess.run(['gpg', '--homedir', directory, '--batch', '--no-autostart',
                    '--output', keyring, '--dearmor'], input=key, check=True)
    for suite in (SUITE, SUITE + '-updates', SUITE + '-security'):
        mirror = 'security' if suite.endswith('-security') else 'archive'
        base = f'https://{mirror}.ubuntu.com/ubuntu/dists/{suite}/'
        signed = fetch(base + 'InRelease')
        release = directory / suite
        status = subprocess.run(['gpgv', '--keyring', keyring, '--status-fd', '1',
                                 '--output', release, '-'], input=signed,
                                stdout=subprocess.PIPE, check=True).stdout
        if not any(line.startswith(b'[GNUPG:] VALIDSIG ' + SIGNER.encode() + b' ')
                   for line in status.splitlines()):
            raise ValueError(f'{suite} was signed with an unexpected key')
        lines = release.read_text().splitlines()
        if f'Suite: {suite}' not in lines or 'Origin: Ubuntu' not in lines:
            raise ValueError(f'Wrong archive for {suite}')
        # The original LTS release stays frozen. The two moving lists must
        # be recent, even when the server omits a Valid-Until field.
        date = parsedate_to_datetime(next(s[6:] for s in lines if s.startswith('Date: ')))
        age = datetime.now(timezone.utc) - date
        if age < -timedelta(hours=1) or (suite != SUITE and age > timedelta(days=7)):
            raise ValueError(f'Unexpected date for {suite}: {date}')
        digest, size, _ = next(s.split() for s in lines
                               if s.endswith(' ' + INDEX) and len(s.split()[0]) == 64)
        data = fetch(base + INDEX)
        if len(data) != int(size) or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'Package list mismatch for {suite}. Retry after mirrors sync.')
        for entry in lzma.decompress(data).decode().split('\n\n'):
            if entry.startswith('Package: '):
                yield dict(s.split(': ', 1) for s in entry.splitlines()
                           if ': ' in s and not s.startswith(' '))


def select(entries):
    packages = {}
    for entry in entries:
        name = entry['Package']
        if not (name in {'grub-efi-amd64-signed', 'shim-signed', 'linux-image-generic'}
                or re.fullmatch(r'linux-(?:image|modules)-[0-9.-]+-generic', name)):
            continue
        old = packages.get(name)
        if old and subprocess.run(['dpkg', '--compare-versions', entry['Version'],
                                   'le', old['Version']], check=False).returncode == 0:
            continue
        packages[name] = entry
    release = re.search(r'\blinux-image-([0-9.-]+-generic)\b',
                        packages['linux-image-generic']['Depends']).group(1)
    names = {'grub': 'grub-efi-amd64-signed', 'shim': 'shim-signed',
             'image': 'linux-image-' + release, 'modules': 'linux-modules-' + release}
    if packages[names['image']]['Version'] != packages[names['modules']]['Version']:
        raise ValueError('Kernel and modules are from different builds')
    return {key: {'path': packages[name]['Filename'], 'sha256': packages[name]['SHA256']}
            for key, name in names.items()}


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(select(archive(Path(work))), indent=2))

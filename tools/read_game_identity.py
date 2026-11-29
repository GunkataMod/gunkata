#!/usr/bin/env python3
"""Read what identifies the installed copy of Pistol Whip on a connected Quest, and print it as JSON.

    python3 tools/read_game_identity.py [--adb PATH] [--serial SERIAL] [--skip-hashes]
    python3 tools/read_game_identity.py --fill app/core/data/ownership.json

The desktop app accepts only a copy bought from the Meta Quest Store (app/core/src/ownership.rs). Its
reference values, in app/core/data/ownership.json, come from running this once against such a copy.

Every query is read-only: device properties, `dumpsys package`, `pm list packages -i`, `pm path`, a few
kilobytes of the APK's signing block, and checksums computed on the headset. Nothing is installed, changed,
pulled or written on the headset, and the APK is not copied to this computer.

The output holds nothing personal: no serial number, no account or user names, no user ids. From
`dumpsys` only the named fields below are kept; the dump itself is never printed. It holds the signing
certificate's digests only, never its subject.

    device          manufacturer, model, device      (ro.product.*)
    package         name, version_name, version_code
    install_source  listed_installer (pm list packages -i), installer_package_name,
                    initiating_package_name, originating_package_name (dumpsys package; null when not printed)
    signing         apk_signing_version, signature_hashes (the short hashes dumpsys prints),
                    certificate_sha256 (from the APK's signing block)
    apk             path, size, sha256
    obb             path, size, sha256

`--fill FILE` also writes the reference fields of that file from what was read. It refuses when the copy
does not look like a store install, so a sideloaded copy can never become the reference.
"""
import argparse
import hashlib
import json
import shlex
import shutil
import struct
import subprocess
import sys

PACKAGE = 'com.cloudheadgames.pistolwhip'
OBB_PATH = f'/sdcard/Android/obb/{PACKAGE}/main.2105.{PACKAGE}.obb'
SIGNING_BLOCK_MAGIC = b'APK Sig Block 42'
SCHEME_IDS = (0x7109871a, 0xf05368c0, 0x1b93ad61)      # APK Signature Scheme v2, v3, v3.1
SIDELOAD_INSTALLERS = ('com.android.shell', 'adb', 'com.android.packageinstaller', 'com.google.android.packageinstaller')


class Failure(Exception):
    pass


class Adb:
    def __init__(self, program, serial=None):
        self.base = [program] + (['-s', serial] if serial else [])

    def run(self, *args, check=True, timeout=600):
        try:
            result = subprocess.run(self.base + list(args), capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError:
            raise Failure(f'adb was not found at {self.base[0]}. Pass --adb PATH.')
        except subprocess.TimeoutExpired:
            raise Failure('The headset did not answer in time.')
        if check and result.returncode != 0:
            raise Failure('adb failed: ' + ((result.stderr or result.stdout).strip().splitlines() or ['no output'])[-1])
        return result.stdout

    def shell(self, line, check=True):
        return self.run('shell', line, check=check)


def parse_dump(text, package=PACKAGE):
    """The named fields of the package's own entry in `dumpsys package`. Fields the system did not print are None."""
    found = {'installed': False, 'version_name': None, 'version_code': None, 'installer_package_name': None,
             'initiating_package_name': None, 'originating_package_name': None, 'apk_signing_version': None, 'signature_hashes': []}
    names = {'versionName': 'version_name', 'versionCode': 'version_code', 'installerPackageName': 'installer_package_name',
             'initiatingPackageName': 'initiating_package_name', 'originatingPackageName': 'originating_package_name',
             'apkSigningVersion': 'apk_signing_version'}
    inside = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith('Package ['):
            if inside:
                break
            inside = stripped.startswith(f'Package [{package}]')
            continue
        if not inside:
            continue
        if stripped and not line.startswith(' '):
            break
        if stripped.startswith('signatures='):
            found['signature_hashes'] = signature_hashes(stripped)
            continue
        for word in stripped.split():
            key, equals, value = word.partition('=')
            if equals and key in names and found[names[key]] is None:
                found[names[key]] = value
    found['installed'] = found['version_name'] is not None
    for key in ('version_code', 'apk_signing_version'):
        found[key] = int(found[key]) if found[key] and found[key].isdigit() else None
    for key in ('installer_package_name', 'initiating_package_name', 'originating_package_name'):
        if found[key] == 'null':
            found[key] = None                      # the system printed "null": no such package
    return found


def signature_hashes(text):
    """The hashes in `PackageSignatures{1a2b version:2, signatures:[e1f8fb05], past signatures:[]}`."""
    for marker in (' signatures:[', '{signatures:['):
        at = text.find(marker)
        if at >= 0:
            inner = text[at + len(marker):].split(']')[0]
            hashes = [item.strip().lower() for item in inner.split(',')]
            return [item for item in hashes if item and len(item) <= 8 and all(c in '0123456789abcdef' for c in item)]
    return []


def listed_installer(text, package=PACKAGE):
    """The installer in `pm list packages -i`: "package:<name>  installer=<installer>". None when not printed or "null"."""
    for line in text.splitlines():
        words = line.split()
        if words and words[0] == f'package:{package}':
            for word in words[1:]:
                if word.startswith('installer='):
                    value = word[len('installer='):]
                    return None if value == 'null' else value
    return None


def prefixed(data):
    """A length-prefixed (u32) slice at the front of `data`: (the slice, the rest)."""
    if len(data) < 4:
        raise ValueError('short')
    length = struct.unpack_from('<I', data)[0]
    if 4 + length > len(data):
        raise ValueError('short')
    return data[4:4 + length], data[4 + length:]


def certificates_in_block(block):
    """SHA-256 of each signer's first certificate in an APK signing block (v2, v3 and v3.1 signers start alike)."""
    digests = []
    at, end = 8, len(block) - 24
    while at + 12 <= end:
        length = struct.unpack_from('<Q', block, at)[0]
        pair = block[at + 8:at + 8 + length]
        if len(pair) < 4 or len(pair) != length:
            break
        if struct.unpack_from('<I', pair)[0] in SCHEME_IDS:
            try:
                signers, _ = prefixed(pair[4:])
                while signers:
                    signer, signers = prefixed(signers)
                    signed_data, _ = prefixed(signer)
                    _, after_digests = prefixed(signed_data)
                    certificates, _ = prefixed(after_digests)
                    certificate, _ = prefixed(certificates)
                    digest = hashlib.sha256(certificate).hexdigest()
                    if digest not in digests:
                        digests.append(digest)
            except ValueError:
                pass
        at += 8 + length
    return digests


def read_range(adb, path, start, count):
    """Bytes start..start+count of a file on the headset, as hex text so nothing binary passes through the shell."""
    text = adb.shell(f'tail -c +{start + 1} {shlex.quote(path)} | head -c {count} | od -An -v -tx1')
    data = bytes(int(pair, 16) for pair in text.split())
    if len(data) != count:
        raise Failure('The headset did not return the bytes that were asked for.')
    return data


def device_certificates(adb, path, size):
    """The signing certificates' SHA-256 digests, from the signing block of the APK on the headset. [] when it has none."""
    tail_length = min(size, 65557)
    tail = read_range(adb, path, size - tail_length, tail_length)
    at = tail.rfind(b'PK\x05\x06')
    if at < 0 or at + 22 > len(tail):
        raise Failure('The package on the headset is not a readable APK.')
    directory = struct.unpack_from('<I', tail, at + 16)[0]
    if not 32 <= directory <= size:
        return []
    footer = read_range(adb, path, directory - 24, 24)
    if footer[8:] != SIGNING_BLOCK_MAGIC:
        return []
    block_size = struct.unpack_from('<Q', footer)[0] + 8
    if not 32 <= block_size <= min(directory, 8 << 20):
        return []
    return certificates_in_block(read_range(adb, path, directory - block_size, block_size))


def remote_size(adb, path):
    text = adb.shell(f'wc -c < {shlex.quote(path)}', check=False).strip()
    return int(text) if text.isdigit() else None


def remote_sha256(adb, path):
    words = adb.shell(f'sha256sum {shlex.quote(path)}', check=False).split()
    return words[0].lower() if words and len(words[0]) == 64 else None


def read_identity(adb, skip_hashes=False):
    properties = adb.shell('getprop ro.product.manufacturer; getprop ro.product.model; getprop ro.product.device').splitlines()
    properties = [line.strip() for line in properties] + ['', '', '']
    dump = parse_dump(adb.shell(f'dumpsys package {PACKAGE}', check=False))
    if not dump['installed']:
        raise Failure('Pistol Whip is not installed on this headset.')
    paths = [line.strip()[len('package:'):] for line in adb.shell(f'pm path {PACKAGE}', check=False).splitlines() if line.strip().startswith('package:')]
    apk_path = next((path for path in paths if path.endswith('/base.apk')), None)
    apk_size = remote_size(adb, apk_path) if apk_path else None
    certificates = device_certificates(adb, apk_path, apk_size) if apk_size else []
    obb_size = remote_size(adb, OBB_PATH)
    return {
        'schema': 1,
        'device': {'manufacturer': properties[0], 'model': properties[1], 'device': properties[2]},
        'package': {'name': PACKAGE, 'version_name': dump['version_name'], 'version_code': dump['version_code']},
        'install_source': {'listed_installer': listed_installer(adb.shell(f'pm list packages -i {PACKAGE}', check=False)),
                           'installer_package_name': dump['installer_package_name'],
                           'initiating_package_name': dump['initiating_package_name'],
                           'originating_package_name': dump['originating_package_name']},
        'signing': {'apk_signing_version': dump['apk_signing_version'], 'signature_hashes': dump['signature_hashes'],
                    'certificate_sha256': certificates},
        'apk': {'path': apk_path, 'size': apk_size, 'sha256': None if skip_hashes or not apk_size else remote_sha256(adb, apk_path)},
        'obb': {'path': OBB_PATH, 'size': obb_size, 'sha256': None if skip_hashes or obb_size is None else remote_sha256(adb, OBB_PATH)},
    }


def fill_problem(identity):
    """Why this copy must not become the reference, or None."""
    source = identity['install_source']
    installer = source['installer_package_name'] or source['listed_installer']
    if not installer:
        return 'the system records no installer for the game: this copy was sideloaded, not installed by the store'
    named = [source[key] for key in ('listed_installer', 'installer_package_name', 'initiating_package_name', 'originating_package_name')]
    if any(name in SIDELOAD_INSTALLERS for name in named):
        return 'the game was installed with adb or a package installer, not by the store'
    if source['listed_installer'] and source['installer_package_name'] and source['listed_installer'] != source['installer_package_name']:
        return 'the two installer queries disagree'
    if not identity['signing']['signature_hashes'] and not identity['signing']['certificate_sha256']:
        return 'no signing certificate could be read'
    return None


def fill(path, identity):
    problem = fill_problem(identity)
    if problem:
        raise Failure(f'Not written: {problem}.')
    with open(path, encoding='utf-8') as handle:
        reference = json.load(handle)
    source = identity['install_source']
    reference['version_name'] = identity['package']['version_name']
    reference['version_code'] = identity['package']['version_code']
    reference['store_installers'] = [source['installer_package_name'] or source['listed_installer']]
    reference['signature_hashes'] = identity['signing']['signature_hashes']
    reference['signing_certificate_sha256'] = identity['signing']['certificate_sha256']
    if identity['apk']['size'] and identity['apk']['sha256']:
        reference['apk'] = {'size': identity['apk']['size'], 'sha256': identity['apk']['sha256']}
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(reference, handle, indent=1)
        handle.write('\n')


def choose_device(program, serial):
    """The serial to talk to. It is used on the command line only and never printed."""
    if serial:
        return serial
    lines = Adb(program).run('devices').splitlines()[1:]
    ready = [line.split()[0] for line in lines if line.split()[1:2] == ['device']]
    if not ready:
        raise Failure('No headset is connected and authorised. Connect it, put it on and allow USB debugging.')
    if len(ready) > 1:
        raise Failure('More than one device is connected. Pass --serial for the headset (see `adb devices`).')
    return ready[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--adb', default=shutil.which('adb') or 'adb', help='the adb program (default: the one on PATH)')
    parser.add_argument('--serial', help='which device, when more than one is connected (not printed)')
    parser.add_argument('--skip-hashes', action='store_true', help='leave out the SHA-256 of the APK and of the game data file (each takes a few seconds)')
    parser.add_argument('--fill', metavar='FILE', help='also write the reference fields of app/core/data/ownership.json')
    args = parser.parse_args(argv)
    try:
        identity = read_identity(Adb(args.adb, choose_device(args.adb, args.serial)), args.skip_hashes)
        print(json.dumps(identity, indent=1))
        if args.fill:
            fill(args.fill, identity)
            print(f'Wrote the reference values to {args.fill}.', file=sys.stderr)
    except Failure as failure:
        print(str(failure), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

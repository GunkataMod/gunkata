"""tools/read_game_identity.py against the app's fake adb. No device is contacted."""
import hashlib
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import stat
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import read_game_identity as identity  # noqa: E402

SERIAL = 'SECRETSERIAL123'
PACKAGE = identity.PACKAGE
CERTIFICATE = b'0\x82 A STAND-IN FOR THE DER BYTES OF A CERTIFICATE'
OBB = b'ORIGINAL GAME DATA FOR 1.6.0.2'


def prefixed(data):
    return struct.pack('<I', len(data)) + data


def fake_apk(certificate, scheme=0x7109871a):
    signed_data = prefixed(prefixed(b'digest')) + prefixed(prefixed(certificate)) + prefixed(b'')
    signer = prefixed(signed_data) + prefixed(b'signatures') + prefixed(b'public key')
    value = prefixed(prefixed(signer))
    pair = lambda number, body: struct.pack('<QI', len(body) + 4, number) + body
    pairs = pair(0x42726577, bytes(300)) + pair(scheme, value)
    size = struct.pack('<Q', len(pairs) + 24)
    head = bytes([7]) * 5000 + size + pairs + size + b'APK Sig Block 42'
    directory = b'PK\x01\x02 central directory'
    return head + directory + b'PK\x05\x06' + bytes(4) + b'\x01\x00\x01\x00' + struct.pack('<II', len(directory), len(head)) + bytes(2)


class Headset:
    """A fake headset: by default the reference copy, a store install on a Quest 3."""

    def __init__(self, folder, **changes):
        self.home = Path(folder) / 'adb-home'
        root = self.home / SERIAL
        (root / 'sdcard/Android/obb' / PACKAGE).mkdir(parents=True)
        (root / 'data/app').mkdir(parents=True)
        (root / 'sdcard/Android/obb' / PACKAGE / f'main.2105.{PACKAGE}.obb').write_bytes(OBB)
        self.apk = fake_apk(CERTIFICATE)
        (root / 'data/app/base.apk').write_bytes(self.apk)
        device = {'serial': SERIAL, 'state': 'device', 'model': 'Quest_3', 'product': 'eureka', 'version': '1.6.0.2', 'apk': True}
        device.update(changes)
        (self.home / 'state.json').write_text(json.dumps({'devices': [device]}))
        self.adb = Path(folder) / 'adb'
        self.adb.write_text(f"#!/bin/sh\nFAKE_ADB_HOME='{self.home}' exec '{sys.executable}' '{ROOT / 'app/core/tests/fake_adb.py'}' \"$@\"\n")
        self.adb.chmod(self.adb.stat().st_mode | stat.S_IXUSR)

    def run(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = identity.main(['--adb', str(self.adb), *args])
        return code, out.getvalue(), err.getvalue()

    def calls(self):
        return (self.home / 'calls.log').read_text()


@unittest.skipIf(os.name == 'nt', 'the fake adb is a shell script')
class ReadGameIdentity(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def test_it_prints_the_fields_of_the_reference_copy(self):
        headset = Headset(self.folder.name)
        code, out, err = headset.run()
        self.assertEqual((code, err), (0, ''))
        found = json.loads(out)
        apk_path = f'/data/app/~~FAKEfake==/{PACKAGE}-FAKE==/base.apk'
        self.assertEqual(found, {
            'schema': 1,
            'device': {'manufacturer': 'Oculus', 'model': 'Quest 3', 'device': 'eureka'},
            'package': {'name': PACKAGE, 'version_name': '1.6.0.2', 'version_code': 2105},
            'install_source': {'listed_installer': 'com.oculus.ocms', 'installer_package_name': 'com.oculus.ocms',
                               'initiating_package_name': 'com.oculus.ocms', 'originating_package_name': None},
            'signing': {'apk_signing_version': 2, 'signature_hashes': ['e1f8fb05'],
                        'certificate_sha256': [hashlib.sha256(CERTIFICATE).hexdigest()]},
            'apk': {'path': apk_path, 'size': len(headset.apk), 'sha256': hashlib.sha256(headset.apk).hexdigest()},
            'obb': {'path': identity.OBB_PATH, 'size': len(OBB), 'sha256': hashlib.sha256(OBB).hexdigest()},
        })
        # What the fake answers by default is what the reference file holds.
        reference = json.loads((ROOT / 'app/core/data/ownership.json').read_text())
        self.assertEqual(reference['store_installers'], [found['install_source']['installer_package_name']])
        self.assertEqual(reference['signature_hashes'], found['signing']['signature_hashes'])
        self.assertEqual((reference['version_name'], reference['version_code']), ('1.6.0.2', 2105))

    def test_nothing_personal_is_printed_and_nothing_is_changed(self):
        headset = Headset(self.folder.name)
        _, out, err = headset.run()
        for private in (SERIAL, 'userId', '10123', 'User 0', 'ceDataInode'):
            self.assertNotIn(private, out + err)
        # Read-only: no push, pull, install, rm or write of any kind was sent to the headset.
        for line in headset.calls().splitlines():
            words = line.replace(f'-s {SERIAL} ', '').split()
            self.assertIn(words[0], ('devices', 'shell'), line)
            self.assertFalse(any(word in ('rm', 'mv', 'cp', 'install', 'uninstall', 'push', 'pull', 'am', 'setprop', 'mkdir', '>') for word in words), line)
        self.assertEqual((headset.home / SERIAL / 'data/app/base.apk').read_bytes(), headset.apk)

    def test_other_systems_and_copies_are_read_without_guessing(self):
        # An older system prints only installerPackageName; a v3 signature is read like a v2 one.
        headset = Headset(self.folder.name, dump_style='legacy', signature=None)
        (headset.home / SERIAL / 'data/app/base.apk').write_bytes(fake_apk(CERTIFICATE, scheme=0xf05368c0))
        found = json.loads(headset.run('--skip-hashes')[1])
        self.assertEqual(found['install_source'], {'listed_installer': 'com.oculus.ocms', 'installer_package_name': 'com.oculus.ocms',
                                                   'initiating_package_name': None, 'originating_package_name': None})
        self.assertEqual(found['signing'], {'apk_signing_version': None, 'signature_hashes': [], 'certificate_sha256': [hashlib.sha256(CERTIFICATE).hexdigest()]})
        self.assertEqual((found['apk']['sha256'], found['obb']['sha256']), (None, None))
        self.assertNotIn('sha256sum', headset.calls())

    def test_a_sideloaded_copy_is_reported_as_such_and_never_becomes_the_reference(self):
        reference = Path(self.folder.name) / 'ownership.json'
        original = (ROOT / 'app/core/data/ownership.json').read_text()
        for number, changes in enumerate(({'installer': None}, {'installer': 'com.android.shell'}, {'installer': 'com.oculus.ocms', 'initiating': 'com.android.shell'})):
            folder = Path(self.folder.name) / f'side{number}'
            folder.mkdir()
            headset = Headset(folder, **changes)
            reference.write_text(original)
            code, out, err = headset.run('--skip-hashes', '--fill', str(reference))
            self.assertEqual(code, 1)
            self.assertIn('Not written', err)
            self.assertEqual(reference.read_text(), original)
            self.assertEqual(json.loads(out)['install_source']['installer_package_name'], changes['installer'])

    def test_fill_writes_the_reference_values_from_a_store_copy(self):
        headset = Headset(self.folder.name)
        reference = Path(self.folder.name) / 'ownership.json'
        blank = json.loads((ROOT / 'app/core/data/ownership.json').read_text())
        blank.update(store_installers=[], signature_hashes=[], signing_certificate_sha256=[], version_code=None)
        blank.pop('apk')
        reference.write_text(json.dumps(blank))
        code, _, err = headset.run('--fill', str(reference))
        self.assertEqual(code, 0, err)
        written = json.loads(reference.read_text())
        self.assertEqual((written['store_installers'], written['signature_hashes'], written['version_code']), (['com.oculus.ocms'], ['e1f8fb05'], 2105))
        self.assertEqual(written['signing_certificate_sha256'], [hashlib.sha256(CERTIFICATE).hexdigest()])
        self.assertEqual(written['apk'], {'size': len(headset.apk), 'sha256': hashlib.sha256(headset.apk).hexdigest()})
        self.assertEqual(written['sideload_installers'], blank['sideload_installers'])

    def test_no_game_or_no_headset_is_said_plainly(self):
        headset = Headset(self.folder.name, version=None)
        code, out, err = headset.run()
        self.assertEqual((code, out), (1, ''))
        self.assertIn('not installed', err)
        (headset.home / 'state.json').write_text(json.dumps({'devices': []}))
        code, _, err = headset.run()
        self.assertEqual(code, 1)
        self.assertIn('No headset is connected', err)


if __name__ == '__main__':
    unittest.main()

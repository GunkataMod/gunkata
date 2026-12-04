#!/usr/bin/env python3
"""A stand-in for adb, for tests. It never talks to a device.

The "headset" is a folder: FAKE_ADB_HOME/state.json describes the connected devices and
FAKE_ADB_HOME/<serial>/sdcard is that device's storage. Shell lines are run by the local
/bin/sh with /sdcard mapped into that folder, so quoting mistakes fail here as they would
on a headset. Every call is appended to FAKE_ADB_HOME/calls.log.

On Windows the shell is the `sh` of Git for Windows (FAKE_ADB_SH names another, or one on the PATH is used),
and the folder is written with forward slashes, which that shell and its tools read.

state.json:
  {"devices": [{"serial": "QUEST1", "state": "device", "model": "Quest_3", "product": "eureka",
                "version": "1.6.0.2",           # Pistol Whip version, null when not installed
                "corrupt_push": false,          # true: pushed files arrive one byte short
                "drop_push": false}]}           # true: a push is cut off part-way (a pulled cable). As a real headset
                                                # does, the device then deletes what had arrived: no file is left.

Without more keys the device answers like the reference copy: a Quest 3 with the game installed by the
Meta Quest Store (tools/read_game_identity.py printed these values for a purchased copy). Optional keys:
  "manufacturer": "Oculus", "model_name": "Quest 3"    ro.product.manufacturer / ro.product.model
  "version_code": 2105
  "installer": "com.oculus.ocms"       null: the system prints installerPackageName=null (sideloaded)
  "initiating": ...                    default: the installer, or com.android.shell when that is null
  "originating": null
  "listed_installer": ...              what `pm list packages -i` prints; default: the installer
  "signature": "e1f8fb05"              the short hash in signatures:[...]; null: the line is not printed
  "dump_style": "modern"               "legacy": only installerPackageName (Android 10); "none": no installer fields
  "apk": true                          <serial>/data/app/base.apk exists and `pm path` names it

A top-level "starts_server": true makes `devices` behave like the first adb command on a computer with no adb
server: it "starts" one (the file FAKE_ADB_HOME/server-running) and says so on stderr. `kill-server` removes it.
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

HOME = Path(os.environ['FAKE_ADB_HOME'])
WINDOWS = os.name == 'nt'


def shell_program():
    choices = [os.environ.get('FAKE_ADB_SH'), None if WINDOWS else '/bin/sh', shutil.which('sh'),
               r'C:\Program Files\Git\bin\sh.exe', r'C:\Program Files\Git\usr\bin\sh.exe']
    for choice in choices:
        if choice and os.path.isfile(choice):
            return choice
    print('fake adb: no sh to run the headset\'s shell lines with (set FAKE_ADB_SH)', file=sys.stderr)
    sys.exit(1)


def run_shell(script, log):
    """Run `script` with sh. -> (status, stdout, stderr). On Windows it goes through a file: a command line there
    is one string that each program splits for itself, and a script with quotes in it does not survive that."""
    env = {**os.environ, 'FAKE_LOG': log}
    if not WINDOWS:
        result = subprocess.run([shell_program(), '-c', script], capture_output=True, text=True, env=env)
        return result.returncode, result.stdout, result.stderr
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'line.sh'
        file.write_bytes(script.encode('utf-8'))
        result = subprocess.run([shell_program(), file.as_posix()], capture_output=True, env=env)
    return result.returncode, result.stdout.decode('utf-8', 'replace'), result.stderr.decode('utf-8', 'replace')


def emit(stream, text):
    """Write as a headset does: the bytes as they are, with no line endings of this system's put in."""
    stream.flush()
    stream.buffer.write(text.encode('utf-8', 'replace'))
    stream.flush()
PACKAGE = 'com.cloudheadgames.pistolwhip'
PRELUDE = '''
sha256sum() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$@"; else command sha256sum "$@"; fi; }
stat() { if [ "$1" = "-c" ] && [ "$2" = "%Y" ] && [ "$(uname)" = "Darwin" ]; then [ -e "$3" ] && /usr/bin/stat -f '%m' "$3";
  elif [ "$1" = "-c" ] && [ "$(uname)" = "Darwin" ]; then [ -e "$3" ] && /usr/bin/stat -f '%z %m' "$3"; else command stat "$@"; fi; }
am() { echo "am $*" >> "$FAKE_LOG"; }
'''


def dump(device, installer):
    """`dumpsys package` as a Quest prints it, cut down to the game's entry and a neighbour that must not be read."""
    name = lambda value: 'null' if value is None else value
    style = device.get('dump_style', 'modern')
    lines = ['Packages:', f'  Package [{PACKAGE}] (abc1234):', '    userId=10123', '    pkg=Package{abc1234 ' + PACKAGE + '}',
             f"    versionCode={device.get('version_code', 2105)} minSdk=29 targetSdk=32", f"    versionName={device['version']}"]
    if device.get('signature', 'e1f8fb05') is not None:
        lines += ['    apkSigningVersion=2',
                  '    signatures=PackageSignatures{f00d123 version:2, signatures:[' + device.get('signature', 'e1f8fb05') + '], past signatures:[]}']
    if style != 'none':
        lines.append(f'    installerPackageName={name(installer)}')
    if style == 'modern':
        lines += [f"    initiatingPackageName={name(device.get('initiating', installer if installer else 'com.android.shell'))}",
                  f"    originatingPackageName={name(device.get('originating'))}"]
    lines += ['    User 0: ceDataInode=1 installed=true hidden=false', '  Package [com.other.app] (def5678):', '    versionName=9.9',
              '    installerPackageName=com.android.shell', '    signatures=PackageSignatures{bad version:2, signatures:[deadbeef], past signatures:[]}',
              '', 'Queries:', '  system apps queryable: false']
    return '\n'.join(lines)


def main():
    args = sys.argv[1:]
    state = json.loads((HOME / 'state.json').read_text(encoding='utf-8'))
    with open(HOME / 'calls.log', 'a', encoding='utf-8', newline='\n') as log:
        log.write(' '.join(args) + '\n')
    serial = None
    if args[:1] == ['-s']:
        serial, args = args[1], args[2:]
    if args == ['version']:
        print('Android Debug Bridge version 1.0.41 (fake)')
        return 0
    if args == ['kill-server']:
        # The server "runs" while this file exists (a `devices` with "starts_server" made it).
        (HOME / 'server-running').unlink(missing_ok=True)
        return 0
    if args[:1] == ['devices']:
        if state.get('starts_server') and not (HOME / 'server-running').exists():
            # As the real adb does when no server answers: it starts one and says so on stderr.
            (HOME / 'server-running').write_text('1', encoding='utf-8')
            print('* daemon not running; starting now at tcp:5037\n* daemon started successfully', file=sys.stderr)
        print('List of devices attached')
        for device in state['devices']:
            if device['state'] == 'no permissions':
                print(f"{device['serial']}  no permissions (missing udev rules? user is in the plugdev group); see [http://developer.android.com/tools/device.html] usb:1-1")
            elif device['state'] == 'device':
                print(f"{device['serial']}  device usb:1-1 product:{device.get('product', 'x')} "
                      f"model:{device.get('model', 'X')} device:{device.get('product', 'x')} transport_id:1")
            else:
                print(f"{device['serial']}  {device['state']} usb:1-1 transport_id:1")
        print()
        return 0
    usable = [device for device in state['devices'] if serial in (None, device['serial'])]
    if not usable:
        print(f"adb: device '{serial}' not found", file=sys.stderr)
        return 1
    if serial is None and len(usable) > 1:
        print('adb: more than one device/emulator', file=sys.stderr)
        return 1
    device = usable[0]
    if device['state'] != 'device':
        print(f"adb: device {device['state']}.", file=sys.stderr)
        return 1
    root = HOME / device['serial']
    sdcard = root / 'sdcard'

    def local(path):
        if not path.startswith('/sdcard/'):
            print(f'adb: fake has no {path}', file=sys.stderr)
            sys.exit(1)
        return sdcard / path[len('/sdcard/'):]

    if args[:1] == ['shell']:
        line = ' '.join(args[1:])
        installer = device.get('installer', 'com.oculus.ocms')
        if line.startswith('dumpsys package'):
            if line.split()[-1] == PACKAGE and device.get('version'):
                print(dump(device, installer))
            else:
                print(f'Unable to find package: {line.split()[-1]}')
            return 0
        listed = device.get('listed_installer', installer)
        apk = f'/data/app/~~FAKEfake==/{PACKAGE}-FAKE==/base.apk'
        has_game = bool(device.get('version'))
        functions = f'''
getprop() {{ case "$1" in ro.product.manufacturer) echo {shlex.quote(device.get('manufacturer', 'Oculus'))};;
  ro.product.model) echo {shlex.quote(device.get('model_name', device.get('model', 'X').replace('_', ' ')))};;
  ro.product.device) echo {shlex.quote(device.get('product', 'x'))};; esac; }}
pm() {{ if [ "$1 $2 $3" = "list packages -i" ]; then {('echo "package:' + PACKAGE + '  installer=' + str(listed if listed is not None else 'null') + '"; echo "package:' + PACKAGE + '.demo  installer=com.android.shell"') if has_game else 'true'};
  elif [ "$1" = "path" ]; then {('echo "package:' + apk + '"') if has_game and device.get('apk') else 'return 1'}; fi; }}
'''
        script = PRELUDE + functions + line.replace('/sdcard/', sdcard.as_posix() + '/').replace(apk, (root / 'data/app/base.apk').as_posix())
        status, out, error = run_shell(script, (HOME / 'calls.log').as_posix())
        emit(sys.stdout, out.replace(sdcard.as_posix() + '/', '/sdcard/'))
        emit(sys.stderr, error.replace(sdcard.as_posix() + '/', '/sdcard/'))
        return status
    if args[:1] == ['push'] and len(args) == 3:
        target = local(args[2])
        if not target.parent.is_dir():
            print(f"adb: error: failed to copy: remote couldn't create file: No such file or directory", file=sys.stderr)
            return 1
        if device.get('drop_push'):
            # Seen on a Quest 3: adbd unlinks the file it was writing when the copy stops, and adb says nothing useful.
            target.unlink(missing_ok=True)
            return 1
        data = Path(args[1]).read_bytes()
        target.write_bytes(data[:-1] if device.get('corrupt_push') else data)
        print(f'{args[1]}: 1 file pushed, 0 skipped.')
        return 0
    if args[:1] == ['pull'] and len(args) == 3:
        source = local(args[1])
        if not source.is_file():
            print(f"adb: error: failed to stat remote object '{args[1]}': No such file or directory", file=sys.stderr)
            return 1
        shutil.copyfile(source, args[2])
        print(f'{args[1]}: 1 file pulled, 0 skipped.')
        return 0
    print(f'fake adb: unsupported: {args}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())

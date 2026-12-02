#!/usr/bin/env python3
"""A stand-in for yt-dlp. It downloads nothing: what it "fetches" is a local file named by the test.

`--version` prints a version. Otherwise it reads `--output TEMPLATE` and the address (the last argument)
and acts on the address's path: /right and /wrong (and /right2, /wrong2 and so on: anything that starts so) copy FAKE_YTDLP_RIGHT and FAKE_YTDLP_WRONG to the
template (with the source file's own extension); /dead, /blocked, /outdated, /offline and /noformat fail with the
words the real program uses; /huge exits quietly with no file, as the real one does over --max-filesize.
Every call is appended to FAKE_YTDLP_LOG.
"""
import os
import shutil
import sys
from urllib.parse import urlsplit

args = sys.argv[1:]
with open(os.environ['FAKE_YTDLP_LOG'], 'a', encoding='utf-8', newline='\n') as log:
    log.write(' '.join(args) + '\n')
if args == ['--version']:
    print(os.environ.get('FAKE_YTDLP_VERSION', '2026.11.01'))
    sys.exit(0)
assert args[-2] == '--', 'the address must come after "--"'
assert '--no-playlist' in args and '--ignore-config' in args
template = args[args.index('--output') + 1]
kind = urlsplit(args[-1]).path.strip('/').split('/')[-1]
errors = {
    'dead': 'ERROR: [youtube] abc: Video unavailable. This video is no longer available',
    'blocked': 'ERROR: [youtube] abc: Video unavailable. The uploader has not made this video available in your country',
    'outdated': 'ERROR: [youtube] abc: Sign in to confirm you’re not a bot. Use --cookies-from-browser',
    'offline': 'ERROR: Unable to download webpage: <urlopen error [Errno 8] nodename nor servname provided, or not known>',
    'noformat': 'ERROR: [youtube] abc: Requested format is not available. Use --list-formats for a list of available formats',
    'odd': 'ERROR: something nobody has seen before',
}
if kind in errors:
    print(errors[kind], file=sys.stderr)
    sys.exit(1)
if kind == 'huge':
    sys.exit(0)
source = os.environ['FAKE_YTDLP_WRONG' if kind.startswith('wrong') else 'FAKE_YTDLP_RIGHT']
print('GUNKATA-PROGRESS  50.0%', flush=True)
shutil.copy(source, template.replace('%(ext)s', source.rsplit('.', 1)[-1]))
print('GUNKATA-PROGRESS 100.0%', flush=True)

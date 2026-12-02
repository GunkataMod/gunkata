"""The level index repository's tools (docs/index-repo/tools): ratings from fixture API answers, and the
maintainer's review commands against a fake ``gh``. Nothing here contacts GitHub."""
import contextlib
import importlib.util
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'docs' / 'index-repo' / 'tools'
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'github'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ratings = load('index_ratings', TOOLS / 'ratings.py')
review = load('index_review', TOOLS / 'review.py')
API = 'https://api.github.com'


class FakeGitHub:
    """Answers API addresses from a table and remembers what was asked."""

    def __init__(self, table):
        self.table = table
        self.asked = []

    def __call__(self, url):
        assert url.startswith(API), url
        path = url[len(API):]
        self.asked.append(path)
        if path not in self.table:
            raise ratings.FetchError(f'{url} answered HTTP 404')
        answer = self.table[path]
        if isinstance(answer, Exception):
            raise answer
        return answer


class RatingsTests(unittest.TestCase):
    def setUp(self):
        self.table = json.loads((FIXTURES / 'ratings_api.json').read_text())

    def test_each_persons_latest_rating_counts_and_bots_do_not(self):
        github = FakeGitHub(self.table)
        notes = []
        result = ratings.collect('o/r', github, known={'neon-run', 'quiet-hall', 'odd-votes'}, warn=notes.append)
        self.assertEqual(result['format'], 1)
        self.assertEqual(result['repository'], 'o/r')
        # ann's later 3 replaces her 5; bob 4; dee 4; the bot and the comment without a rating are left out.
        self.assertEqual(result['levels']['neon-run'],
                         {'average': 3.67, 'count': 3, 'thread': 'https://github.com/o/r/issues/3'})
        # A thread nobody has rated still has an address for "Rate this level".
        self.assertEqual(result['levels']['quiet-hall'],
                         {'average': None, 'count': 0, 'thread': 'https://github.com/o/r/issues/4'})
        # 0, 6, "five", a sentence and 4.5 are not ratings.
        self.assertEqual(result['levels']['odd-votes']['count'], 0)
        # A level that is no longer in the library, a pull request and an issue naming no level are left out.
        self.assertEqual(sorted(result['levels']), ['neon-run', 'odd-votes', 'quiet-hall'])
        self.assertTrue(any('second thread for neon-run' in note and 'issue 3 is used' in note for note in notes), notes)
        # Threads without comments, the duplicate and the dropped level cost no request.
        self.assertEqual(sorted(path for path in github.asked if '/comments' in path),
                         ['/repos/o/r/issues/3/comments?per_page=100&page=1',
                          '/repos/o/r/issues/8/comments?per_page=100&page=1'])

    def test_long_lists_are_read_page_by_page(self):
        base = '/repos/o/r/issues'
        issues = [{'number': n, 'html_url': f'https://github.com/o/r/issues/{n}', 'comments': 0,
                   'body': f'<!-- gunkata-level: level-{n} -->'} for n in range(1, 131)]
        issues[0]['comments'] = 150
        comments = [{'user': {'login': f'user{n}', 'type': 'User'}, 'body': f'Rating: {1 + n % 5}',
                     'created_at': '2026-01-01T00:00:00Z'} for n in range(150)]
        github = FakeGitHub({
            f'{base}?labels=level-rating&state=all&per_page=100&page=1': issues[:100],
            f'{base}?labels=level-rating&state=all&per_page=100&page=2': issues[100:],
            f'{base}/1/comments?per_page=100&page=1': comments[:100],
            f'{base}/1/comments?per_page=100&page=2': comments[100:]})
        result = ratings.collect('o/r', github)
        self.assertEqual(len(result['levels']), 130)
        self.assertEqual(result['levels']['level-1'], {'average': 3.0, 'count': 150,
                                                       'thread': 'https://github.com/o/r/issues/1'})
        self.assertEqual(len(github.asked), 4)

    def test_the_file_is_the_same_bytes_every_time_and_has_no_date(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch) / 'ratings.json'
            levels = Path(scratch) / 'levels'
            for slug in ('neon-run', 'quiet-hall'):
                (levels / slug).mkdir(parents=True)
                (levels / slug / 'manifest.json').write_text('{}')
            argv = ['--repo', 'o/r', '--out', str(out), '--levels', str(levels)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ratings.main(argv, get=FakeGitHub(self.table)), 0)
                first = out.read_bytes()
                self.assertEqual(ratings.main(argv, get=FakeGitHub(self.table)), 0)
            self.assertEqual(out.read_bytes(), first)
            written = json.loads(first)
            self.assertEqual(sorted(written['levels']), ['neon-run', 'quiet-hall'])
            self.assertEqual(sorted(written), ['format', 'levels', 'repository'])

    def test_a_rate_limit_writes_nothing_and_keeps_the_old_file(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch) / 'ratings.json'
            out.write_text('OLD')
            table = dict(self.table)
            table['/repos/o/r/issues/8/comments?per_page=100&page=1'] = ratings.FetchError(
                'https://api.github.com/... answered HTTP 403 (rate limit reached or access refused)')
            errors = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                status = ratings.main(['--repo', 'o/r', '--out', str(out)], get=FakeGitHub(table))
            self.assertEqual(status, 1)
            self.assertIn('Nothing was written', errors.getvalue())
            self.assertEqual(out.read_text(), 'OLD')
            self.assertEqual(os.listdir(scratch), ['ratings.json'])

    def test_http_errors_become_fetch_errors(self):
        import urllib.error
        from unittest import mock
        for code in (403, 429, 500):
            error = urllib.error.HTTPError('https://api.github.com/x', code, 'no', {}, None)
            with mock.patch('urllib.request.urlopen', side_effect=error):
                with self.assertRaises(ratings.FetchError) as caught:
                    ratings.http_get('https://api.github.com/x')
            self.assertEqual('rate limit' in str(caught.exception), code != 500)

    def test_the_token_is_sent_only_when_there_is_one(self):
        from unittest import mock
        seen = []

        class Answer(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        def opened(request, timeout):
            seen.append(request.get_header('Authorization'))
            return Answer(b'[]')
        with mock.patch('urllib.request.urlopen', side_effect=opened):
            ratings.http_get('https://api.github.com/x')
            ratings.http_get('https://api.github.com/x', 'secret')
        self.assertEqual(seen, [None, 'Bearer secret'])

    def test_the_thread_body_names_the_level_and_is_found_again(self):
        body = ratings.thread_body('neon-run', 'Neon Run')
        self.assertEqual(ratings.MARKER.search(body).group(1), 'neon-run')
        self.assertIn('Rating: 4', body)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ratings.main(['thread-body', 'neon-run', 'Neon Run']), 0)
        self.assertEqual(out.getvalue(), body)
        self.assertIsNone(ratings.rating_of(body), 'the instructions in the thread are not themselves a rating')


# ---------------------------------------------------------------- review

FAKE_GH = '''#!/usr/bin/env python3
import json, os, sys
home = os.environ['FAKE_GH_HOME']
with open(os.path.join(home, 'calls.jsonl'), 'a') as log:
    log.write(json.dumps(sys.argv[1:]) + '\\n')
state = json.load(open(os.path.join(home, 'state.json')))
args = sys.argv[1:]
if args[:2] == ['issue', 'list']:
    print(json.dumps(state['issues']))
elif args[:2] == ['issue', 'view']:
    found = [issue for issue in state['issues'] if str(issue['number']) == args[2]]
    if not found:
        print('GraphQL: Could not resolve to an issue', file=sys.stderr)
        sys.exit(1)
    print(json.dumps(found[0]))
elif args[:2] == ['issue', 'close']:
    print('closed')
else:
    print('unexpected call', file=sys.stderr)
    sys.exit(1)
'''

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_share as share_helpers
    HAVE_AUDIO_TOOLS = share_helpers.np is not None and bool(share_helpers.FFMPEG)
except Exception:                                   # pragma: no cover - the share tests are being edited
    share_helpers, HAVE_AUDIO_TOOLS = None, False
finally:
    sys.path.pop(0)

ATTACHED = 'https://github.com/user-attachments/files/123456/test-song-test-stage.gunkata-submission.zip'


def submission_zip(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, body in entries:
            archive.writestr(zipfile.ZipInfo(name), body)
    return buffer.getvalue()


class SubmissionFileTests(unittest.TestCase):
    """What a submission ZIP may hold. Needs no audio tools: the contents are never read as a level here."""

    GOOD = [('a-level/manifest.json', b'{}'), ('a-level/level.gunkata.zip', b'PK'), ('a-level/cover.png', b'x'),
            ('a-level/preview-1.png', b'x'), ('a-level/audio.ogg', b'x')]

    def refused(self, entries):
        with self.assertRaises(review.ReviewError) as caught:
            review.read_submission(submission_zip(entries))
        return str(caught.exception)

    def test_fetch_lists_the_links_and_the_backup_links(self):
        with tempfile.TemporaryDirectory() as scratch:
            pack = Path(scratch)
            (pack / 'manifest.json').write_text(json.dumps({
                'source': {'kind': 'link', 'url': 'https://example.org/a'}, 'release': 'Album version',
                'backup_sources': [{'kind': 'link', 'url': 'https://example.org/b'}, {'kind': 'link', 'url': 'https://example.net/c'}]}))
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                review.say_links(pack)
            self.assertEqual(said.getvalue().splitlines(), [
                'Link to the recording: https://example.org/a', '  backup link 1: https://example.org/b',
                '  backup link 2: https://example.net/c', '  release: Album version'])
            (pack / 'manifest.json').write_text(json.dumps({'source': None}))
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                review.say_links(pack)
            self.assertEqual(said.getvalue(), 'Link to the recording: none\n')

    def test_a_plain_pack_is_read(self):
        slug, files = review.read_submission(submission_zip(self.GOOD))
        self.assertEqual(slug, 'a-level')
        self.assertEqual(sorted(files), ['audio.ogg', 'cover.png', 'level.gunkata.zip', 'manifest.json', 'preview-1.png'])

    def test_a_levels_own_packs_are_read_as_data_files_and_nothing_else(self):
        packs = [('a-level/packs/me.squad/pack.json', b'{}'), ('a-level/packs/me.squad/meshes/body.mesh', b'x'),
                 ('a-level/packs/me.squad/flat.mesh', b'x'), ('a-level/pack-me.squad.png', b'x'),
                 ('a-level/packs/', b''), ('a-level/packs/me.squad/', b''), ('a-level/packs/me.squad/meshes/', b'')]
        slug, files = review.read_submission(submission_zip(self.GOOD + packs))
        self.assertEqual(sorted(name for name in files if 'pack' in name),
                         ['pack-me.squad.png', 'packs/me.squad/flat.mesh', 'packs/me.squad/meshes/body.mesh', 'packs/me.squad/pack.json'])
        with tempfile.TemporaryDirectory() as scratch:
            review.unpack(files, Path(scratch) / slug)
            self.assertEqual((Path(scratch) / slug / 'packs' / 'me.squad' / 'meshes' / 'body.mesh').read_bytes(), b'x')
        for name in ('a-level/packs/me.squad/run.sh', 'a-level/packs/me.squad/tool.exe', 'a-level/packs/me.squad/notes.txt',
                     'a-level/packs/me.squad/meshes/deeper/x.mesh', 'a-level/packs/Me.Squad/pack.json',
                     'a-level/packs/me.squad/../../../x.mesh', 'a-level/packs/loose.mesh', 'a-level/packs/me.squad/pack.json.sh',
                     'a-level/pack-me.squad.exe', 'a-level/packs/me.squad/meshes/body.mesh/'):
            with self.subTest(name=name):
                self.assertIn(name.rstrip('/').rsplit('/', 1)[-1], self.refused(self.GOOD + [(name, b'x')]))

    def test_hostile_files_are_refused(self):
        good = self.GOOD
        self.assertIn("'../x'", self.refused(good + [('../x', b'x')]))
        self.assertIn('a-level/../../x', self.refused(good + [('a-level/../../x', b'x')]))
        self.assertIn('/etc/passwd', self.refused(good + [('/etc/passwd', b'x')]))
        self.assertIn('notes.txt', self.refused(good + [('a-level/notes.txt', b'x')]))
        self.assertIn('run.sh', self.refused(good + [('a-level/run.sh', b'#!/bin/sh')]))
        self.assertIn('song.mp3', self.refused(good + [('a-level/song.mp3', b'x')]))
        self.assertIn('deeper', self.refused(good + [('a-level/deeper/manifest.json', b'{}')]))
        self.assertIn('exactly one level folder', self.refused(good + [('other/manifest.json', b'{}')]))
        self.assertIn('exactly one level folder', self.refused([('Bad Name/manifest.json', b'{}'),
                                                               ('Bad Name/level.gunkata.zip', b'x')]))
        self.assertIn('manifest.json', self.refused(good[1:]))
        self.assertIn('limits', self.refused(good + [('a-level/preview-2.png', b'\0' * (review.MAX_UNPACKED_BYTES + 1))]))
        self.assertIn('limits', self.refused([(f'a-level/packs/me.pack/m{n}.mesh', b'x') for n in range(review.MAX_ENTRIES + 1)]))
        self.assertIn('not a ZIP', self.refused_bytes(b'not a zip at all'))
        # A symbolic link, and the same name twice.
        link = zipfile.ZipInfo('a-level/cover.png')
        link.external_attr = 0o120777 << 16
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('a-level/manifest.json', b'{}')
            archive.writestr('a-level/level.gunkata.zip', b'x')
            archive.writestr(link, b'/etc/passwd')
        self.assertIn('cover.png', self.refused_bytes(buffer.getvalue()))

    def refused_bytes(self, data):
        with self.assertRaises(review.ReviewError) as caught:
            review.read_submission(data)
        return str(caught.exception)

    def test_only_a_github_attachment_address_is_taken_from_the_issue(self):
        self.assertEqual(review.attachment_url(f'Here it is: [file]({ATTACHED}) thanks'), ATTACHED)
        older = 'https://github.com/some-one/gunkata-levels/files/99/my-level.gunkata-submission.zip'
        self.assertEqual(review.attachment_url(older), older)
        for body in ('', 'https://evil.example/files/1/x.gunkata-submission.zip',
                     'https://github.com/user-attachments/files/12/level.zip',
                     'https://github.com.evil.example/user-attachments/files/1/x.gunkata-submission.zip',
                     'http://github.com/user-attachments/files/1/x.gunkata-submission.zip'):
            with self.assertRaises(review.ReviewError):
                review.attachment_url(body)
        with self.assertRaises(review.ReviewError):
            review.attachment_url(ATTACHED + ' and ' + ATTACHED.replace('123456', '7'))


@unittest.skipUnless(HAVE_AUDIO_TOOLS, 'needs numpy and ffmpeg to pack a level')
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix='gunkata-review-test-'))
        share = share_helpers.share
        ogg = cls.scratch / 'charted.ogg'
        share.encode_ogg(share_helpers.FFMPEG, share_helpers.song(21), share_helpers.RATE, ogg)
        level = share_helpers.kit_level_zip(cls.scratch / 'level.zip', ogg.read_bytes())
        cls.pack = share.pack(level, cls.scratch / 'packed', previews=False,
                              source_url='https://example.org/watch?v=abc')
        (cls.pack / 'preview-1.png').write_bytes(share_helpers.png(96, 64))
        manifest = json.loads((cls.pack / 'manifest.json').read_text())
        manifest['files']['previews'] = ['preview-1.png']
        (cls.pack / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
        cls.slug = cls.pack.name
        cls.submission = submission_zip([(f'{cls.slug}/{path.name}', path.read_bytes())
                                         for path in sorted(cls.pack.iterdir())])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(dir=self.scratch))
        (self.root / 'levels').mkdir()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.home = Path(tempfile.mkdtemp(dir=self.scratch))
        gh = self.home / 'gh'
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.issues = [
            {'number': 12, 'title': 'Submission: Test Song - Test Stage', 'author': {'login': 'mapper1'},
             'createdAt': '2026-11-20T10:00:00Z', 'url': 'https://github.com/o/r/issues/12',
             'body': f'### Level title\n\nTest Song\n\n### Submission file\n\n[file]({ATTACHED})\n'},
            {'number': 13, 'title': 'Submission: No file', 'author': {'login': 'mapper2'},
             'createdAt': '2026-11-21T10:00:00Z', 'url': 'https://github.com/o/r/issues/13', 'body': 'I forgot it'}]
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        self.environment = {'GUNKATA_GH': str(gh), 'FAKE_GH_HOME': str(self.home),
                            'GUNKATA_SHARE_TOOL': str(share_helpers.TOOL)}
        self.downloads = []

    def run_tool(self, *argv, data=None):
        from unittest import mock

        def fake_download(url):
            self.downloads.append(url)
            return self.submission if data is None else data
        out, errors = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self.environment), mock.patch.object(review, 'download', fake_download), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(errors):
            status = review.main(['--root', str(self.root), *argv])
        return status, out.getvalue(), errors.getvalue()

    def calls(self):
        path = self.home / 'calls.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    def staged(self):
        return subprocess.run(['git', '-C', str(self.root), 'diff', '--cached', '--name-only'], check=True,
                              capture_output=True, text=True).stdout.split()

    def test_list_shows_open_submissions(self):
        status, out, _ = self.run_tool('list')
        self.assertEqual(status, 0)
        self.assertIn('#12', out)
        self.assertIn('mapper1', out)
        self.assertIn('2 open', out)
        self.assertEqual(self.calls()[0][:4], ['issue', 'list', '--label', 'submission'])

    def test_fetch_downloads_unpacks_and_validates(self):
        status, out, errors = self.run_tool('fetch', '12')
        self.assertEqual(status, 0, out + errors)
        self.assertEqual(self.downloads, [ATTACHED])
        folder = self.root / 'review' / f'12-{self.slug}'
        self.assertEqual(sorted(path.name for path in (folder / self.slug).iterdir()),
                         sorted(path.name for path in self.pack.iterdir()))
        record = json.loads((folder / 'review.json').read_text())
        self.assertEqual(sorted(record), ['attachment', 'author', 'fetched', 'intake', 'issue', 'ok', 'packs', 'problems',
                                          'sha256', 'skipped', 'slug', 'title', 'url'])
        self.assertIsNone(record['intake'], 'no automatic check has commented')
        self.assertEqual((record['issue'], record['author'], record['slug'], record['ok'], record['problems']),
                         (12, 'mapper1', self.slug, True, []))
        self.assertRegex(record['fetched'], r'^\d{4}-\d{2}-\d{2}$')
        self.assertIn('passes every check', out)
        self.assertIn('Maintainer', out)
        # Fetching again replaces the folder; the list marks it as fetched.
        self.assertEqual(self.run_tool('fetch', '12')[0], 0)
        self.assertIn('fetched', self.run_tool('list')[1].splitlines()[0])

    def intake_comment(self, sha, ok=True, login='github-actions'):
        return {'author': {'login': login}, 'body': f'<!-- gunkata-intake sha256={sha} ok={int(ok)} -->\nchecked'}

    def test_fetch_checks_the_file_against_the_intake_comment_and_prints_the_accept_line(self):
        import hashlib
        sha = hashlib.sha256(self.submission).hexdigest()
        self.issues[0]['comments'] = [self.intake_comment('f' * 64, login='mapper1'), self.intake_comment(sha)]
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        status, out, errors = self.run_tool('fetch', '12')
        self.assertEqual(status, 0, out + errors)
        self.assertIn(f'/accept {sha[:16]}', out)
        self.assertIn('the automatic check passed', out)
        record = json.loads((self.root / 'review' / f'12-{self.slug}' / 'review.json').read_text())
        self.assertEqual(record['intake'], {'sha256': sha, 'ok': True, 'replace': False})
        self.assertNotIn(' replace', out)
        # A file that would replace someone else's level: fetch prints the explicit form.
        self.issues[0]['comments'] = [{'author': {'login': 'github-actions'},
                                       'body': f'<!-- gunkata-intake sha256={sha} ok=1 replace=1 -->\nchecked'}]
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        status, out, _ = self.run_tool('fetch', '12')
        self.assertEqual(status, 0)
        self.assertIn(f'/accept {sha[:16]} replace', out)
        # The attachment changed after the check: refused, unless asked for.
        self.issues[0]['comments'] = [self.intake_comment('e' * 64)]
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        status, _, errors = self.run_tool('fetch', '12')
        self.assertEqual(status, 2)
        self.assertIn('not the one the automatic check names', errors)
        status, out, _ = self.run_tool('fetch', '12', '--any-file')
        self.assertEqual(status, 0)
        # A marker typed by anyone but the bot does not count.
        self.issues[0]['comments'] = [self.intake_comment('e' * 64, login='mapper1')]
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        status, out, _ = self.run_tool('fetch', '12')
        self.assertEqual(status, 0)
        self.assertIn('No automatic check has commented', out)

    def test_rating_thread_prints_the_command_and_posts_only_when_asked(self):
        shutil.copytree(self.pack, self.root / 'levels' / self.slug)
        status, out, _ = self.run_tool('rating-thread', self.slug)
        self.assertEqual(status, 0)
        self.assertIn('issue create --label level-rating', out)
        self.assertIn(f'gunkata-level: {self.slug}', out)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.run_tool('rating-thread', 'not-listed')[0], 2)

    def test_fetch_takes_a_file_and_reports_a_level_that_fails(self):
        manifest = json.loads((self.pack / 'manifest.json').read_text())
        manifest['source'] = None
        entries = [(f'{self.slug}/{path.name}', path.read_bytes()) for path in sorted(self.pack.iterdir())
                   if path.name != 'manifest.json'] + [(f'{self.slug}/manifest.json', json.dumps(manifest).encode())]
        file = self.root / 'mine.gunkata-submission.zip'
        file.write_bytes(submission_zip(entries))
        status, out, _ = self.run_tool('fetch', '13', '--file', str(file))
        self.assertEqual(status, 1)
        self.assertEqual(self.downloads, [])
        record = json.loads((self.root / 'review' / f'13-{self.slug}' / 'review.json').read_text())
        self.assertFalse(record['ok'])
        self.assertEqual([problem['code'] for problem in record['problems']], ['no_source'])
        self.assertIn('no_source', out)
        # It cannot be accepted.
        status, _, errors = self.run_tool('accept', '13')
        self.assertEqual(status, 2)
        self.assertIn('not accepted', errors)
        self.assertEqual(list((self.root / 'levels').iterdir()), [])

    def test_fetch_refuses_an_issue_without_a_file_and_a_hostile_file(self):
        status, _, errors = self.run_tool('fetch', '13')
        self.assertEqual(status, 2)
        self.assertIn('no attached', errors)
        hostile = submission_zip([(f'{self.slug}/manifest.json', b'{}'), (f'{self.slug}/level.gunkata.zip', b'x'),
                                  ('../escaped.txt', b'x')])
        status, _, errors = self.run_tool('fetch', '12', data=hostile)
        self.assertEqual(status, 2)
        self.assertIn('Nothing was unpacked', errors)
        self.assertFalse((self.root / 'review').exists())
        self.assertFalse((self.root.parent / 'escaped.txt').exists())
        status, _, errors = self.run_tool('fetch', '99')
        self.assertEqual(status, 2)
        self.assertIn('failed', errors)

    def test_accept_adds_the_level_stages_it_and_runs_no_github_command(self):
        self.assertEqual(self.run_tool('accept', '12')[0], 2, 'a submission must be fetched first')
        self.assertEqual(self.run_tool('fetch', '12')[0], 0)
        before = len(self.calls())
        status, out, errors = self.run_tool('accept', '12')
        self.assertEqual(status, 0, errors)
        target = self.root / 'levels' / self.slug
        manifest = json.loads((target / 'manifest.json').read_text())
        self.assertRegex(manifest['added'], r'^\d{4}-\d{2}-\d{2}$')
        index = json.loads((self.root / 'levels' / 'index.json').read_text())
        self.assertEqual([(level['slug'], level['added']) for level in index['levels']],
                         [(self.slug, manifest['added'])])
        self.assertTrue((self.root / 'levels' / 'index.html').is_file())
        staged = self.staged()
        self.assertIn('levels/index.json', staged)
        self.assertIn(f'levels/{self.slug}/manifest.json', staged)
        self.assertFalse(any(name.startswith('review/') for name in staged))
        # The commands are printed for the maintainer. None of them ran: no commit, no call to gh.
        for command in ('tools/publish_site.sh -m', 'gh issue close 12 --comment', 'gh issue create --label level-rating'):
            self.assertIn(command, out)
        self.assertIn(f'gunkata-level: {self.slug}', out)
        self.assertEqual(len(self.calls()), before)
        log = subprocess.run(['git', '-C', str(self.root), 'log', '--oneline'], capture_output=True, text=True)
        self.assertEqual(log.stdout.strip(), '', 'nothing was committed')
        # The accepted level still passes as part of the library.
        whole = share_helpers.share.validate(all_in=self.root / 'levels', strict=True)
        self.assertTrue(whole['ok'], whole)
        # A second accept needs --replace.
        status, _, errors = self.run_tool('accept', '12')
        self.assertEqual(status, 2)
        self.assertIn('--replace', errors)
        status, out, _ = self.run_tool('accept', '12', '--replace')
        self.assertEqual(status, 0)
        self.assertNotIn('gh issue create', out)

    def pack_submission(self, title, pack_id=None, set_name=None, version='1.0.0'):
        """(slug, submission bytes) of a level that brings an asset pack: the test level's own, or a small new one."""
        share = share_helpers.share
        folder = Path(tempfile.mkdtemp(dir=self.scratch))
        source = share_helpers.TEST_PACK
        if pack_id:
            source = folder / 'source' / pack_id
            share_helpers.skeleton_fixture.small_pack(source, pack_id, set_name, version=version)
        pack = share.read_pack(source)
        level = folder / 'Level.zip'
        share_helpers.level_zip(level, (self.scratch / 'charted.ogg').read_bytes(), title=title,
                                enemy_set=pack.provides['enemy_sets'][0], packs=[share_helpers.needs(pack)])
        shutil.copytree(source, folder / 'Level.packs' / pack.id)
        shared = share.pack(level, folder / 'packed', previews=False, source_url='https://example.org/watch?v=abc')
        (shared / 'preview-1.png').write_bytes(share_helpers.png(96, 64))
        (shared / f'pack-{pack.id}.png').write_bytes(share_helpers.png(96, 64))
        manifest = json.loads((shared / 'manifest.json').read_text())
        manifest['files']['previews'] = ['preview-1.png']
        manifest['packs'][0]['preview'] = f'pack-{pack.id}.png'
        (shared / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
        entries = [(f'{shared.name}/{path.relative_to(shared).as_posix()}', path.read_bytes())
                   for path in sorted(shared.rglob('*')) if path.is_file()]
        return shared.name, pack, submission_zip(entries)

    def test_a_submission_with_a_pack_is_listed_validated_and_accepted_with_its_pack(self):
        slug, pack, data = self.pack_submission('Sentinel Song - Stage')
        status, out, errors = self.run_tool('fetch', '12', data=data)
        self.assertEqual(status, 0, out + errors)
        folder = self.root / 'review' / f'12-{slug}'
        self.assertIn(f'BRINGS A PACK: {pack.id} 1.0.0  "Sentinel Squad" by Gunkata', out)
        self.assertIn('enemy sets: Sentinels', out)
        self.assertIn(str(folder / slug / f'pack-{pack.id}.png'), out)
        record = json.loads((folder / 'review.json').read_text())
        self.assertEqual([(entry['id'], entry['sha256'], entry['triangles']) for entry in record['packs']],
                         [(pack.id, pack.sha256, pack.triangles)])
        self.assertTrue((folder / slug / 'packs' / pack.id / 'pack.json').is_file())
        status, out, errors = self.run_tool('accept', '12', '--dry-run')
        self.assertEqual(status, 0, out + errors)
        self.assertIn(f'add the pack {pack.id} 1.0.0 in the catalogue', out)
        self.assertFalse((self.root / 'levels' / slug).exists())
        status, out, errors = self.run_tool('accept', '12')
        self.assertEqual(status, 0, errors)
        index = json.loads((self.root / 'levels' / 'index.json').read_text())
        self.assertEqual((index['format'], [(entry['id'], entry['sha256'], entry['path'], entry['levels']) for entry in index['packs']]),
                         (4, [(pack.id, pack.sha256, f'{slug}/packs/{pack.id}', [slug])]))
        self.assertEqual(index['levels'][0]['packs'][0]['id'], pack.id)
        staged = self.staged()
        self.assertIn(f'levels/{slug}/packs/{pack.id}/pack.json', staged)
        self.assertIn(f'levels/{slug}/pack-{pack.id}.png', staged)
        self.assertIn(f'with the pack {pack.id} 1.0.0', out)
        self.assertTrue(share_helpers.share.validate(all_in=self.root / 'levels', strict=True)['ok'])

    def test_a_pack_that_takes_a_name_the_library_holds_is_refused_at_fetch_and_at_accept(self):
        slug, pack, data = self.pack_submission('Sentinel Song - Stage')
        self.assertEqual(self.run_tool('fetch', '12', data=data)[0], 0)
        # Another submission wants the same enemy-set name. Before the first is accepted it passes ...
        other_slug, other, other_data = self.pack_submission('Impostor - Stage', 'tests.impostor', 'Sentinels')
        self.issues.append(dict(self.issues[0], number=14, title='Submission: Impostor'))
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        self.assertEqual(self.run_tool('fetch', '14', data=other_data)[0], 0)
        self.assertEqual(self.run_tool('accept', '12')[0], 0)
        # ... and once the name is taken it does not: at accept, and at a new fetch.
        status, out, errors = self.run_tool('accept', '14')
        self.assertEqual(status, 2)
        self.assertIn('pack_collision', out)
        self.assertIn("'Sentinels' already belongs to the pack example.sentinel-squad", out)
        self.assertFalse((self.root / 'levels' / other_slug).exists())
        status, out, _ = self.run_tool('fetch', '14', data=other_data)
        self.assertEqual(status, 1)
        self.assertIn('pack_collision', out)
        record = json.loads((self.root / 'review' / f'14-{other_slug}' / 'review.json').read_text())
        self.assertEqual((record['ok'], [problem['code'] for problem in record['problems']]), (False, ['pack_collision']))
        # The same pack, byte for byte, brought by another level is fine, and is in the catalogue once.
        again_slug, _, again = self.pack_submission('Second Sentinel Song - Stage')
        self.issues.append(dict(self.issues[0], number=15, title='Submission: Second'))
        (self.home / 'state.json').write_text(json.dumps({'issues': self.issues}))
        self.assertEqual(self.run_tool('fetch', '15', data=again)[0], 0)
        status, out, errors = self.run_tool('accept', '15', '--dry-run')
        self.assertIn(f'reuse the pack {pack.id} 1.0.0', out)
        self.assertEqual(self.run_tool('accept', '15')[0], 0)
        index = json.loads((self.root / 'levels' / 'index.json').read_text())
        self.assertEqual([(entry['id'], entry['levels']) for entry in index['packs']], [(pack.id, sorted([slug, again_slug]))])

    def test_a_submission_with_a_program_in_its_pack_is_not_unpacked(self):
        slug, pack, data = self.pack_submission('Sentinel Song - Stage')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = [(info.filename, archive.read(info)) for info in archive.infolist()]
        status, _, errors = self.run_tool('fetch', '12', data=submission_zip(entries + [(f'{slug}/packs/{pack.id}/run.sh', b'#!/bin/sh')]))
        self.assertEqual(status, 2)
        self.assertIn('run.sh', errors)
        self.assertFalse((self.root / 'review').exists())

    def test_reject_prints_the_command_and_posts_only_when_asked(self):
        status, out, _ = self.run_tool('reject', '12', '--reason', 'The link is dead.')
        self.assertEqual(status, 0)
        self.assertIn('Nothing was posted', out)
        self.assertIn("issue close 12 --reason 'not planned' --comment", out)
        self.assertIn('The link is dead.', out)
        self.assertEqual(self.calls(), [])
        status, out, _ = self.run_tool('reject', '12', '--reason', 'The link is dead.', '--post')
        self.assertEqual(status, 0)
        call = self.calls()[-1]
        self.assertEqual(call[:5], ['issue', 'close', '12', '--reason', 'not planned'])
        self.assertIn('The link is dead.', call[-1])
        self.assertEqual(self.run_tool('reject', '12', '--reason', '  ')[0], 2)

    def test_a_posted_reject_removes_the_fetched_copy(self):
        self.assertEqual(self.run_tool('fetch', '12')[0], 0)
        folder = self.root / 'review' / f'12-{self.slug}'
        self.assertEqual(self.run_tool('reject', '12', '--reason', 'No.')[0], 0)
        self.assertTrue(folder.is_dir(), 'printing the command changes nothing')
        status, out, _ = self.run_tool('reject', '12', '--reason', 'No.', '--post')
        self.assertEqual(status, 0)
        self.assertFalse(folder.exists())
        self.assertIn('Removed', out)

    def test_accept_dry_run_shows_what_would_be_added_and_changes_nothing(self):
        self.assertEqual(self.run_tool('fetch', '12')[0], 0)
        before = len(self.calls())
        status, out, errors = self.run_tool('accept', '12', '--dry-run')
        self.assertEqual(status, 0, errors)
        self.assertIn('DRY RUN', out)
        self.assertIn(f'add levels/{self.slug}/', out)
        self.assertIn('manifest.json', out)
        self.assertIn('0 -> 1 levels', out)
        self.assertIn('still pass validate --strict', out)
        self.assertEqual(list((self.root / 'levels').iterdir()), [], 'levels/ is untouched')
        self.assertEqual(self.staged(), [])
        self.assertEqual(len(self.calls()), before, 'no call to gh')
        # On a level that is already listed it needs --replace, like the real thing, and says "replace".
        self.assertEqual(self.run_tool('accept', '12')[0], 0)
        listed = (self.root / 'levels' / 'index.json').read_bytes()
        self.assertEqual(self.run_tool('accept', '12', '--dry-run')[0], 2)
        status, out, _ = self.run_tool('accept', '12', '--dry-run', '--replace')
        self.assertEqual(status, 0)
        self.assertIn(f'replace levels/{self.slug}/', out)
        self.assertIn('1 -> 1 levels', out)
        self.assertEqual((self.root / 'levels' / 'index.json').read_bytes(), listed)


class DownloadTests(unittest.TestCase):
    """A Python without its own certificates (common on macOS) falls back to the system's bundle."""

    def test_a_certificate_failure_is_retried_with_the_system_bundle(self):
        import ssl
        import urllib.error
        from unittest import mock
        for module in (review, ratings):
            seen = []

            def opened(request, timeout, context=None):
                seen.append(context)
                if context is None:
                    raise urllib.error.URLError(ssl.SSLCertVerificationError('unable to get local issuer certificate'))
                return 'answer'
            with tempfile.NamedTemporaryFile() as bundle, mock.patch.object(module, 'CA_BUNDLES', (bundle.name,)), \
                    mock.patch.object(module.ssl, 'create_default_context', lambda cafile: f'context:{cafile}'), \
                    mock.patch.object(module.urllib.request, 'urlopen', opened):
                self.assertEqual(module.open_url('request', 5), 'answer')
                self.assertEqual(seen, [None, f'context:{bundle.name}'])
            # No bundle to fall back on, or another kind of failure: the error stands.
            with mock.patch.object(module, 'CA_BUNDLES', ()), mock.patch.object(module.urllib.request, 'urlopen', opened):
                self.assertRaises(urllib.error.URLError, module.open_url, 'request', 5)

            def refused(request, timeout, context=None):
                raise urllib.error.URLError('connection refused')
            with mock.patch.object(module.urllib.request, 'urlopen', refused):
                self.assertRaises(urllib.error.URLError, module.open_url, 'request', 5)


class SampleFilesTests(unittest.TestCase):
    """The files meant for the index repository agree with what the tools and the app expect."""

    def test_the_issue_form_has_the_fields_the_app_fills(self):
        text = (ROOT / 'docs' / 'index-repo' / '.github' / 'ISSUE_TEMPLATE' / 'level-submission.yml').read_text()
        for field in ('level_title', 'song_title', 'artist', 'mapper', 'source_url', 'description', 'tags',
                      'audio_declaration', 'licence', 'kit_pull_request', 'submission_file', 'checks', 'backup_urls'):
            self.assertIn(f'    id: {field}\n', text)
        self.assertIn('labels: ["submission"]', text)
        # GitHub fills text fields from the address the app opens, and nothing else: a dropdown stays empty
        # and loses its default. So every field the app fills is an input or a textarea.
        fields = {name: kind for kind, name in re.findall(r'  - type: (\w+)\n    id: (\w+)\n', text)}
        for field in ('level_title', 'song_title', 'artist', 'mapper', 'source_url', 'description', 'tags',
                      'audio_declaration', 'licence', 'kit_pull_request', 'backup_urls'):
            # the audio question is a two-option choice the submitter may click; GitHub does not fill it from the
            # address, and the automatic check reads the answer from the file
            self.assertIn(fields[field], ('dropdown',) if field == 'audio_declaration' else ('input', 'textarea'), field)
        # How long review takes, that a level's own enemies come in the file, and what still needs a kit change: on the form and in the guide.
        guide = (ROOT / 'docs' / 'index-repo' / 'CONTRIBUTING.md').read_text()
        for words in ('This can take up to five days. You will get a reply on your submission either way.',
                      'A level can bring its own enemies: they are in the submission file as an asset pack',
                      'Only a level that needs something a pack cannot express (a new mechanism, player guns, sounds) also needs a pull request'):
            self.assertIn(words, text)
            self.assertIn(words, guide)
        self.assertEqual(review.LABEL, 'submission')
        self.assertEqual((ratings.LABEL, review.RATING_LABEL), ('level-rating', 'level-rating'))

    def test_the_workflows_say_where_they_stand_and_never_paste_issue_text_into_a_script(self):
        folder = ROOT / 'docs' / 'index-repo' / '.github' / 'workflows'
        for name in ('levels.yml', 'submission.yml', 'accept.yml'):
            text = (folder / name).read_text()
            self.assertNotIn('pull_request_target', text.replace('never pull_request_target', ''))
        # The publishing workflow has never run to the end and is disabled.
        levels = (folder / 'levels.yml').read_text()
        self.assertTrue(levels.startswith('# UNTESTED SAMPLE'))
        self.assertIn('DISABLED', levels)
        self.assertIn('tools/publish_site.sh', levels)
        # The intake workflows read the issue and the comment from the event file, never from an expression, and
        # pass no expression into a run: line. tools/intake.py does the work (docs/index-repo/tests/test_intake.py).
        for name in ('submission.yml', 'accept.yml'):
            text = (folder / name).read_text()
            self.assertNotIn('github.event.issue.body', text)
            self.assertIn('tools/intake.py', text)
            self.assertNotIn('upload-artifact', text)
            # A step's run: (step keys sit eight spaces in; a job output named "run" sits six in and may hold one).
            for block in re.findall(r'\n(        )run: ([|>]-?\n(?:\1 +.*\n)+|.*\n)', text):
                self.assertNotIn('${{', block[1])
            for action in re.findall(r'uses: (\S+)', text):
                self.assertRegex(action, r'@[0-9a-f]{40}$')


if __name__ == '__main__':
    unittest.main()


class PublishScriptTests(unittest.TestCase):
    """tools/publish_site.sh against a local "origin": the dry run changes nothing, a real run commits, pushes
    main and puts the levels/ tree on gh-pages. The wait for the public site is not run here."""

    def test_it_reads_the_pin_and_refuses_an_unclean_or_unpinned_clone(self):
        script = TOOLS / 'publish_site.sh'
        self.assertTrue(os.access(script, os.X_OK))
        self.assertEqual(subprocess.run(['bash', '-n', str(script)]).returncode, 0)
        scratch = Path(tempfile.mkdtemp(prefix='gunkata-publish-test-'))
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        origin, clone = scratch / 'origin.git', scratch / 'clone'
        git = lambda *argv, cwd=clone: subprocess.run(
            ['git', '-c', 'user.name=T', '-c', 'user.email=t@example.org', *argv], cwd=cwd, check=True,
            capture_output=True, text=True).stdout
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(clone)], check=True)
        shutil.copytree(TOOLS, clone / 'tools', ignore=shutil.ignore_patterns('__pycache__'))
        (clone / 'levels').mkdir()
        (clone / 'levels' / 'index.json').write_text('{"levels": []}\n')
        (clone / '.github' / 'workflows').mkdir(parents=True)
        shutil.copy(ROOT / 'docs' / 'index-repo' / '.github' / 'workflows' / 'submission.yml', clone / '.github' / 'workflows')
        git('add', '-A')
        git('commit', '-q', '-m', 'start')
        git('remote', 'add', 'origin', str(origin))
        git('push', '-q', 'origin', 'main')
        run = lambda *argv, **env: subprocess.run(['bash', str(clone / 'tools' / 'publish_site.sh'), *argv], cwd=scratch,
                                                  capture_output=True, text=True,
                                                  env={**os.environ, 'GUNKATA_API': 'http://127.0.0.1:9', 'GIT_AUTHOR_EMAIL': 't@example.org', 'GIT_AUTHOR_NAME': 'T',
                                                       'GIT_COMMITTER_EMAIL': 't@example.org', 'GIT_COMMITTER_NAME': 'T', **env})
        # origin is not a GitHub address here, and the sample workflow carries no pinned commit: both are refused.
        result = run('-n')
        self.assertEqual(result.returncode, 1)
        self.assertIn('not a GitHub repository address', result.stderr)
        git('remote', 'set-url', 'origin', 'https://github.com/o/r.git')
        git('config', 'url.' + str(origin) + '.insteadOf', 'https://github.com/o/r.git')
        result = run('-n')
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('GUNKATA_REF', result.stderr)
        # A change outside levels/ stops it before anything else.
        (clone / 'tools' / 'review.py').write_text('changed\n')
        result = run('-n')
        self.assertEqual(result.returncode, 1)
        self.assertIn('outside levels/', result.stderr)
        git('checkout', '--', 'tools/review.py')
        # With a tool named, the dry run builds and validates a scratch copy and leaves the clone as it was.
        result = run('-n', GUNKATA_SHARE_TOOL=str(share_helpers.TOOL), GITHUB_TOKEN='', GUNKATA_GH='false',
                     GUNKATA_API='http://127.0.0.1:9')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Nothing was committed or pushed', result.stdout)
        self.assertEqual(git('status', '--porcelain'), '')
        self.assertEqual((clone / 'levels' / 'index.json').read_text(), '{"levels": []}\n')

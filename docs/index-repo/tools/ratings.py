#!/usr/bin/env python3
"""Collect the ratings of every level into one static file, ratings.json.

    python3 tools/ratings.py --repo OWNER/REPO --out levels/ratings.json [--levels levels] [--api URL]
    python3 tools/ratings.py thread-body SLUG TITLE

Each level has one issue in this repository, its rating thread: an issue labelled ``level-rating``
whose body holds the line ``<!-- gunkata-level: SLUG -->``. A rating is a comment with a line
``Rating: N`` where N is 1 to 5. One rating counts per person: their latest. Bots do not count.

Issues are used, not Discussions: GitHub serves issues and their comments through its REST API
without a token (60 requests an hour for one address), while Discussions need a token. In GitHub
Actions the GITHUB_TOKEN environment variable is used when set (1000 requests an hour for the
repository). One run costs one request per hundred threads plus one per hundred comments of each
thread that has comments.

The app never calls GitHub for ratings: it reads the file this script writes. The file holds no
dates, so an unchanged set of ratings gives the same bytes. If anything cannot be fetched the
script exits with status 1 and writes nothing, so the last good file stays.

``thread-body`` prints the body a new rating thread should have.
"""
import argparse
import json
import os
from pathlib import Path
import re
import ssl
import sys
import urllib.error
import urllib.request

FORMAT = 1
LABEL = 'level-rating'
MARKER = re.compile(r'<!--\s*gunkata-level:\s*([a-z0-9]+(?:-[a-z0-9]+)*)\s*-->')
RATING = re.compile(r'^\s*rating\s*:\s*([0-9]+)\s*(?:/\s*5)?\s*$', re.IGNORECASE | re.MULTILINE)
REPOSITORY = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
PER_PAGE = 100
MAX_PAGES = 50              # 5000 threads, or 5000 comments on one thread
MAX_RESPONSE_BYTES = 8 << 20


class FetchError(Exception):
    """GitHub could not be read. Nothing is written when this is raised."""


CA_BUNDLES = ('/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt')


def open_url(request, timeout):
    """urlopen, and once more with the system's certificate bundle when this Python has none of its own
    (python.org and Xcode builds on macOS: "certificate verify failed: unable to get local issuer")."""
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ssl.SSLCertVerificationError):
            raise
        bundle = next((path for path in CA_BUNDLES if os.path.isfile(path)), None)
        if not bundle:
            raise
        return urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context(cafile=bundle))


def http_get(url, token=None):
    """One page of the GitHub API as parsed JSON."""
    headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
               'User-Agent': 'gunkata-ratings'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    try:
        with open_url(urllib.request.Request(url, headers=headers), 30) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        limited = error.code in (403, 429)
        raise FetchError(f'{url} answered HTTP {error.code}'
                         + (' (rate limit reached or access refused)' if limited else '')) from None
    except (urllib.error.URLError, OSError) as error:
        raise FetchError(f'{url} could not be reached: {error}') from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise FetchError(f'{url} answered with more than {MAX_RESPONSE_BYTES} bytes')
    try:
        return json.loads(body)
    except ValueError:
        raise FetchError(f'{url} did not answer with JSON') from None


def pages(get, url):
    """Every item of a paged list. ``get`` takes a URL and returns the parsed page."""
    items = []
    for page in range(1, MAX_PAGES + 1):
        batch = get(f"{url}{'&' if '?' in url else '?'}per_page={PER_PAGE}&page={page}")
        if not isinstance(batch, list):
            raise FetchError(f'{url} did not answer with a list')
        items += batch
        if len(batch) < PER_PAGE:
            return items
    raise FetchError(f'{url} has more than {MAX_PAGES} pages')


def rating_of(text):
    """The rating a comment gives, 1 to 5, or None. The first ``Rating: N`` line decides."""
    found = RATING.search(text or '')
    if not found:
        return None
    value = int(found.group(1))
    return value if 1 <= value <= 5 else None


def tally(comments):
    """(average or None, count) of a thread's comments: each person's latest rating, bots left out."""
    latest = {}
    for comment in comments:
        user = comment.get('user') or {}
        value = rating_of(comment.get('body'))
        if value is None or user.get('type') == 'Bot' or not user.get('login'):
            continue
        when = str(comment.get('created_at') or '')
        if user['login'] not in latest or when >= latest[user['login']][0]:
            latest[user['login']] = (when, value)
    values = [value for _, value in latest.values()]
    return (round(sum(values) / len(values), 2) if values else None), len(values)


def collect(repository, get, api='https://api.github.com', known=None, warn=lambda text: None):
    """The contents of ratings.json. ``known`` (a set of slugs) drops threads of levels that are gone."""
    base = f"{api.rstrip('/')}/repos/{repository}"
    threads = {}
    for issue in sorted(pages(get, f'{base}/issues?labels={LABEL}&state=all'), key=lambda item: item.get('number', 0)):
        if 'pull_request' in issue:
            continue
        found = MARKER.search(issue.get('body') or '')
        if not found:
            warn(f"issue {issue.get('number')} is labelled {LABEL} and names no level; left out")
            continue
        slug = found.group(1)
        if slug in threads:
            warn(f"issue {issue.get('number')} is a second thread for {slug}; issue "
                 f"{threads[slug]['number']} is used")
            continue
        if known is not None and slug not in known:
            continue
        threads[slug] = issue
    levels = {}
    for slug in sorted(threads):
        issue = threads[slug]
        comments = pages(get, f"{base}/issues/{issue['number']}/comments") if issue.get('comments') else []
        average, count = tally(comments)
        levels[slug] = {'average': average, 'count': count, 'thread': issue.get('html_url', '')}
    return {'format': FORMAT, 'repository': repository, 'levels': levels}


def thread_body(slug, title):
    return (f'<!-- gunkata-level: {slug} -->\n'
            f'Ratings for **{title}**.\n\n'
            'Add a comment with a line `Rating: 4` (1 to 5). Your latest rating counts.\n\n'
            'Say what you liked or what went wrong in the same comment if you want to. '
            'To report a broken link or a bug in the level, open a new issue instead.\n')


def main(argv=None, get=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['thread-body']:
        if len(argv) != 3:
            print('usage: ratings.py thread-body SLUG TITLE', file=sys.stderr)
            return 2
        print(thread_body(argv[1], argv[2]), end='')
        return 0
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', required=True, help='OWNER/REPO of the level index.')
    parser.add_argument('--out', type=Path, required=True, help='Where to write ratings.json.')
    parser.add_argument('--levels', type=Path, help='The levels folder: threads of levels not in it are left out.')
    parser.add_argument('--api', default='https://api.github.com')
    args = parser.parse_args(argv)
    if not REPOSITORY.fullmatch(args.repo):
        print(f'{args.repo!r} is not OWNER/REPO.', file=sys.stderr)
        return 2
    known = None
    if args.levels is not None:
        known = {entry.name for entry in args.levels.iterdir() if (entry / 'manifest.json').is_file()}
    token = os.environ.get('GITHUB_TOKEN') or None
    fetch = get or (lambda url: http_get(url, token))
    try:
        result = collect(args.repo, fetch, args.api, known, warn=lambda text: print(f'Note: {text}', file=sys.stderr))
    except FetchError as error:
        print(f'Error: {error}. Nothing was written.', file=sys.stderr)
        return 1
    text = json.dumps(result, indent=1, sort_keys=True, ensure_ascii=False) + '\n'
    partial = args.out.with_name(args.out.name + '.part')
    partial.write_bytes(text.encode('utf-8'))
    os.replace(partial, args.out)
    rated = sum(1 for level in result['levels'].values() if level['count'])
    print(f"{len(result['levels'])} rating threads, {rated} with ratings, written to {args.out}")
    return 0


if __name__ == '__main__':
    sys.exit(main())

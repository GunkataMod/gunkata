#!/usr/bin/env python3
"""A stand-in for the GitHub CLI (`gh`): only `gh api`, answered from a JSON file. Nothing reaches GitHub.

FAKE_GH_STATE names a JSON file: {"signed_in": true, "user": {...}, "repos": {"o/r": {...}},
"get": {"<path>": <answer>}}. A POST to .../issues/N/comments appends the comment to "posted" in that file and
answers it with an id. Every call is appended to FAKE_GH_LOG, one JSON list of arguments a line.
"""
import json
import os
import sys

state_file = os.environ['FAKE_GH_STATE']
with open(state_file, encoding='utf-8') as handle:
    state = json.load(handle)
with open(os.environ['FAKE_GH_LOG'], 'a', encoding='utf-8') as log:
    log.write(json.dumps(sys.argv[1:]) + '\n')

args = sys.argv[1:]
if not args or args[0] != 'api':
    print('fake gh: only "gh api" is stood in for', file=sys.stderr)
    sys.exit(2)
if not state.get('signed_in', True):
    print('To get started with GitHub CLI, please run:  gh auth login', file=sys.stderr)
    sys.exit(4)
args = args[1:]
method, fields, path = 'GET', {}, None
index = 0
while index < len(args):
    word = args[index]
    if word in ('--method', '-X'):
        method = args[index + 1]
        index += 2
    elif word in ('-f', '--raw-field'):
        name, _, value = args[index + 1].partition('=')
        fields[name] = value
        index += 2
    else:
        path = word
        index += 1

if method == 'POST' and path and path.endswith('/comments'):
    posted = state.setdefault('posted', [])
    comment = {'id': 9000 + len(posted), 'body': fields.get('body', ''), 'path': path, 'user': {'login': state['user']['login'], 'type': 'User'}}
    posted.append(comment)
    with open(state_file, 'w', encoding='utf-8') as handle:
        json.dump(state, handle)
    print(json.dumps(comment))
elif method == 'GET' and path == 'user':
    print(json.dumps(state['user']))
elif method == 'GET' and path.startswith('repos/') and path.count('/') == 2:
    print(json.dumps(state['repos'].get(path[len('repos/'):], {})))
elif method == 'GET' and path in state.get('get', {}):
    print(json.dumps(state['get'][path]))
else:
    print(f'fake gh: nothing stands in for {method} {path} (HTTP 404)', file=sys.stderr)
    sys.exit(1)

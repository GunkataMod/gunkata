#!/usr/bin/env python3
"""Scenery names and event firings that the game's loader is known to choke on.

    python3 tools/check_scenery_ids.py "local-scenes/Name.zip" [--max-per-listener 3]

Found on a headset (Derezzed Chase, a playtest): the level froze after "level loading complete" in four takes, and
loaded once two things in its scenery were fixed together (local-scenes/chase/load_freeze/ROUND2.md, "DZ candidate"):

1. 57 props whose `key` differed from their `object.name`, so that the same object name stood under up to ten keys
   (every loading level we know has key == name, all unique);
2. two event ids (RimRezLeft, RimRezRight) fired 36 times each for 6 listeners (no loading level fires an id that has
   listeners more often than it has them).

Either fix alone also loaded once; the cause is not fully understood, so both are kept and this check fails a build
that brings either back:

- MUST FIX `name`: a prop whose object name is not its key;
- MUST FIX `repeat`: an object name used by more than one prop;
- MUST FIX `fired`: an event id that has listeners and fires more than `--max-per-listener` times per listener
  (default 3). Firings above one per listener are listed as WARN `surplus` (receivers stop listening after one, so
  the rest do nothing).

Exit status 1 while a MUST FIX remains.
"""
import argparse
import json
import sys
import zipfile
from collections import Counter


def _receivers(node, counts):
    for component in node.get('components', ()):
        if component.get('type') == 'LevelEventReceiver':
            counts[component['EventId']] += 1
    for child in node.get('children', ()):
        _receivers(child, counts)


def listeners(art):
    """Placed receivers per event id: each prop's receivers times the number of times it is placed."""
    per_prop = {}
    for model in art.get('propsDictionary', ()):
        counts = Counter()
        _receivers(model.get('object', {}), counts)
        per_prop[model['key']] = counts
    total = Counter()
    members = [*art.get('staticProps', ()), *art.get('dynamicProps', ())]
    for key in ('staticCullingRanges', 'dynamicCullingRanges'):
        for group in art.get(key, ()):
            members.extend(group.get('members', ()))
    for member in members:
        total.update(per_prop.get(member['name'], {}))
    return total


def firings(events):
    """How often each event id is fired across the event tracks."""
    count = Counter()
    for track in events.get('eventsData', ()):
        for event in track.get('events', ()):
            count[event['payload']] += 1
    return count


def check(art, events, max_per_listener=3.0):
    """Findings: (level, code, text) with level 'MUST FIX' or 'WARN'."""
    found = []
    props = art.get('propsDictionary', ())
    for model in props:
        name = model.get('object', {}).get('name')
        if name != model['key']:
            found.append(('MUST FIX', 'name', f'prop {model["key"]!r}: object name {name!r}'))
    names = Counter(model.get('object', {}).get('name') for model in props)
    for name, n in sorted(names.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        if n > 1:
            found.append(('MUST FIX', 'repeat', f'object name {name!r} on {n} props'))
    heard = listeners(art)
    for event_id, n in sorted(firings(events).items()):
        k = heard.get(event_id, 0)
        if not k:
            continue
        if n > max_per_listener * k:
            found.append(('MUST FIX', 'fired', f'event {event_id!r} fired {n} times for {k} listeners'))
        elif n > k:
            found.append(('WARN', 'surplus', f'event {event_id!r} fired {n} times for {k} listeners'))
    return found


def read_zip(path):
    with zipfile.ZipFile(path) as archive:
        level = json.loads(archive.read('level.pw'))
        art = json.loads(archive.read(level['sharedLevelArt']))
        events = json.loads(archive.read(level['maps'][0] + '.pw_event'))
    return art, events


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('zip')
    parser.add_argument('--max-per-listener', type=float, default=3.0)
    args = parser.parse_args(argv)
    art, events = read_zip(args.zip)
    found = check(art, events, args.max_per_listener)
    for level, code, text in found:
        print(f'{level:8s} {code:8s} {text}')
    must = sum(1 for level, _, _ in found if level == 'MUST FIX')
    print(f'{len(art.get("propsDictionary", ()))} props, {sum(firings(events).values())} event firings: '
          f'{must} must fix, {len(found) - must} warnings')
    return 1 if must else 0


if __name__ == '__main__':
    sys.exit(main())

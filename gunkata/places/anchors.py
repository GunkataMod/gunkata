"""Read and write named stands from Ringfall or a paper design."""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Anchor:
    """A stand and its optional approach, in world metres."""
    label: str
    kind: str
    place: str
    x: float
    y: float
    z: float
    start: tuple
    appear: float
    arrival: str
    bar: int
    beat: float
    group: str
    raw: dict


def normalise_kind(kind):
    """Map doorway, balcony, ledge, cover, pylon and other descriptions to stand kinds."""
    text = kind.strip().lower()
    for prefixes, result in ((('doorway', 'door'), 'door'), (('balcony',), 'balcony'),
                             (('ledge', 'wall top'), 'ledge'), (('cover',), 'cover'),
                             (('pylon', 'standing tower', 'top of structure'), 'top'),
                             (('gap',), 'gap'), (('bridge',), 'bridge'), (('formation',), 'formation')):
        if text.startswith(prefixes):
            return result
    return 'floor'


def _anchor(row):
    """Convert one original enemy record to a named stand."""
    label = row.get('anchor', '')
    start = row.get('start')
    return Anchor(label, normalise_kind(row.get('kind', '')), row.get('place', ''), row['x'], row['y'], row['z'],
                  tuple(start) if start is not None else None, row.get('appear', 0), row.get('arrival', ''),
                  row.get('bar', 0), row.get('beat', 0), label.split(':', 1)[0], dict(row))


class _Places(list):
    """Retain the non-enemy fields of an anchors document for round trips."""


def load_anchors(path):
    """Load original places and enemy anchors without dropping other document fields."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    places = _Places(data['places'])
    places.document = data
    return places, [_anchor(row) for row in data['enemies']]


def save_anchors(path, places, anchors):
    """Save original document fields and the current anchor records."""
    data = dict(getattr(places, 'document', {}))
    data['places'] = list(places)
    data['enemies'] = [dict(a.raw) for a in anchors]
    Path(path).write_text(json.dumps(data, indent=0), encoding='utf-8')


def from_design(design):
    """Build enemy stands from design rows, using the song's metres-per-second speed."""
    result = []
    for row in design.rows:
        if row['kind'] != 'enemy':
            continue
        appear = row['t'] - row['appears_s_before']
        data = dict(row)
        data.update(kind=row['anchor_kind'], z=row['world_z'], appear=appear,
                    start=[row['start_x'], appear * design.song.speed + row['start_ahead']])
        result.append(_anchor(data))
    return result

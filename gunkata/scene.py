"""Read scene metadata and timed events without extracting or modifying archives."""
from collections import Counter
from pathlib import Path
import json
import math
import re
import zipfile

MAX_JSON_BYTES = 32 * 1024 * 1024
MAX_MEMBERS = 10000
MAX_TOTAL_JSON_BYTES = 96 * 1024 * 1024
WINDOW_SECONDS = 30
LENIENT_TOKENS = re.compile(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])', re.DOTALL)


def _parse_json(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Preserve strings verbatim. Some Pistol Mix exports leave trailing commas.
        cleaned = LENIENT_TOKENS.sub(lambda match: "" if match[0] == "," else match[0], text)
        return json.loads(cleaned)


class SceneError(ValueError):
    pass


def _tally(objects, field):
    counts = Counter(str(obj.get(field, '(missing)')) for obj in objects if isinstance(obj, dict))
    return dict(sorted(counts.items()))


def _beat_summary(name, data, warnings):
    entries = data['beatData']
    if not isinstance(entries, list):
        warnings.append(f'{name}: beatData is not a list')
        return None
    targets, obstacles, times = [], [], []
    windows = {}
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            warnings.append(f'{name}: entry {index} is not an object')
            continue
        counts = {}
        for field, destination in (('targets', targets), ('obstacles', obstacles)):
            items = entry.get(field, [])
            if isinstance(items, list):
                objects = [item for item in items if isinstance(item, dict)]
                counts[field] = len(objects)
                destination.extend(objects)
                if len(objects) != len(items):
                    warnings.append(f'{name}: entry {index} has non-object {field}')
            else:
                warnings.append(f'{name}: entry {index} {field} is not a list')
        try:
            t = float(entry['time'])
            if math.isfinite(t):
                times.append(t)
                if 0 <= t < 3600 and any(counts.values()):
                    start = int(t // WINDOW_SECONDS) * WINDOW_SECONDS
                    window = windows.setdefault(start, {"start": start, "targets": 0, "obstacles": 0})
                    for field, count in counts.items():
                        window[field] += count
        except (ValueError, TypeError, KeyError, OverflowError):
            pass
    return {'file': name, 'entries': len(entries), 'targets': len(targets),
            'obstacles': len(obstacles), 'first_time': min(times) if times else None,
            'last_time': max(times) if times else None,
            'enemy_types': _tally(targets, 'enemyType'),
            'obstacle_types': _tally(obstacles, 'type'),
            'obstacle_placements': _tally(obstacles, 'placement'),
            'activity_windows': [windows[key] for key in sorted(windows)]}


def inspect_scene(path):
    path = Path(path)
    warnings, beat_data, scene_name = [], [], None
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if len(members) > MAX_MEMBERS:
                raise SceneError('Archive contains too many entries')
            names = [member.filename for member in members if not member.is_dir()]
            if len(names) != len(set(names)):
                warnings.append('Archive contains duplicate filenames')
            total_json_bytes = 0
            for member in members:
                name = member.filename
                if member.is_dir() or not (name.lower().endswith('.pw') or name.lower().endswith('.pw_beat')):
                    continue
                if member.file_size > MAX_JSON_BYTES:
                    warnings.append(f'{name}: skipped; exceeds 32 MiB JSON limit')
                    continue
                total_json_bytes += member.file_size
                if total_json_bytes > MAX_TOTAL_JSON_BYTES:
                    warnings.append('Stopped after reaching the scene JSON reading limit.')
                    break
                try:
                    data = _parse_json(archive.read(member).decode('utf-8-sig'))
                except (UnicodeDecodeError, json.JSONDecodeError, RuntimeError, RecursionError, zipfile.BadZipFile) as exc:
                    warnings.append(f'{name}: could not read JSON: {exc}')
                    continue
                if not isinstance(data, dict):
                    warnings.append(f'{name}: expected a JSON object')
                    continue
                if name.lower().endswith('.pw'):
                    label = data.get('sceneDisplayName')
                    if isinstance(label, str):
                        scene_name = label
                if 'beatData' in data:
                    summary = _beat_summary(name, data, warnings)
                    if summary is not None:
                        beat_data.append(summary)
            if not beat_data:
                warnings.append('No readable .pw_beat beatData found; format or archive may differ')
            return {'archive': str(path), 'scene_name': scene_name, 'files': names,
                    'beat_data': beat_data, 'warnings': warnings}
    except (zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise SceneError(f'Not a readable ZIP archive: {exc}') from exc

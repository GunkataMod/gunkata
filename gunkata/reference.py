"""Read shipped reference aggregates or a compatible local study."""
import json
import os
from pathlib import Path

SHIPPED = Path(__file__).parent / 'data' / 'reference'
LOCAL = Path(__file__).resolve().parent.parent / 'local-data' / 'study' / 'reference'
_cache = {}


def _local_directory():
    if 'GUNKATA_STUDY_DIR' in os.environ:
        return Path(os.environ['GUNKATA_STUDY_DIR']) / 'reference'
    return LOCAL


def load(name):
    local = _local_directory()
    key = (name, str(local), str(SHIPPED))
    if key in _cache:
        return _cache[key]
    shipped_path = SHIPPED / (name + '.json')
    local_path = local / (name + '.json')
    shipped = json.loads(shipped_path.read_text()) if shipped_path.exists() else None
    try:
        own = json.loads(local_path.read_text()) if local_path.exists() else None
    except (OSError, ValueError):
        own = None
    compatible = own is not None and shipped is not None and own.get('schema') == shipped.get('schema')
    result = own if compatible else shipped
    if result is None:
        raise FileNotFoundError('No reference data found for ' + name)
    _cache[key] = result
    return result


def source(name):
    path = _local_directory() / (name + '.json')
    shipped_path = SHIPPED / (name + '.json')
    if path.exists() and shipped_path.exists():
        try:
            local_schema = json.loads(path.read_text()).get('schema')
            shipped_schema = json.loads(shipped_path.read_text()).get('schema')
            if local_schema == shipped_schema:
                return "your game's built-in levels (local-data/study)"
        except (ValueError, OSError):
            pass
    return 'shipped aggregates (run python3 -m gunkata study for your own)'


def bounds(gate, level_kind):
    bound = load('gates')['gates'][gate]['bounds'][level_kind]
    return bound['lo'], bound['hi']

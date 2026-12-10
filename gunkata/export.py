"""Pack an original v0.4 Pistol Mix scene from a Gunkata draft and Ogg Vorbis audio."""
from collections.abc import Mapping
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import zipfile
import zlib

from .blocking import mark_offset

VERSION = '0.4'
WORLD_UNITS_PER_SECOND = 3
MAX_AUDIO_BYTES = 80 * 1024 * 1024
TARGET_SEQUENCE = 'Stationary'
TARGET_TYPES = {'Normal', 'Tough', 'Minigun Turret', 'Shield'}
DIFFICULTIES = ('Normal', 'Easy', 'Hard')
ENEMY_COLOR = '000000'
PALETTES = {
    'Warm-up': '536FBD',
    'Steady': '925EAB',
    'Leg focus': 'B86C91',
    'Push': 'C69148',
    'Recovery': '527D9B',
    'Cooldown': '697DB0',
}
GLOW_COLOR = 'EBE9FF'


class ExportError(ValueError):
    """An unsupported audio stream or malformed workout draft."""


def _ogg_info(audio):
    if len(audio) > MAX_AUDIO_BYTES:
        raise ExportError('Audio file exceeds 80 MiB.')
    rate = serial = None
    offset = 0
    last_sample = -1
    last_page = False
    while offset < len(audio):
        if last_page or offset + 27 > len(audio) or audio[offset:offset + 5] != b'OggS\x00':
            raise ExportError('Expected a single Ogg Vorbis audio stream.')
        flags = audio[offset + 5]
        sample, stream_serial = struct.unpack_from('<qI', audio, offset + 6)
        segments = offset + 27
        payload = segments + audio[offset + 26]
        if payload > len(audio):
            raise ExportError('Ogg page header is truncated.')
        end = payload + sum(audio[segments:payload])
        if end > len(audio):
            raise ExportError('Ogg page is truncated.')
        if serial is None:
            if not flags & 2 or end - payload < 30 or audio[payload:payload + 7] != b'\x01vorbis':
                raise ExportError('Audio must use the Vorbis codec in an Ogg container.')
            rate = struct.unpack_from('<I', audio, payload + 12)[0]
            if rate <= 0 or audio[payload + 11] not in (1, 2):
                raise ExportError('Audio must be mono or stereo Ogg Vorbis with a valid sample rate.')
            serial = stream_serial
        elif serial != stream_serial or flags & 2:
            raise ExportError('Use a single Ogg Vorbis stream.')
        if sample >= 0:
            if sample < last_sample:
                raise ExportError('Ogg sample positions must be in order.')
            last_sample = sample
        last_page = bool(flags & 4)
        offset = end
    if not last_page or last_sample <= 0:
        raise ExportError('Ogg Vorbis audio is empty or incomplete.')
    return last_sample / rate, rate


def ogg_duration(audio):
    """Read the duration of one complete, nonmultiplexed Ogg Vorbis stream."""
    return _ogg_info(audio)[0]


def _num(value):
    return f'{value:.7f}'.rstrip('0').rstrip('.')


def _sample(seconds, rate):
    return round(seconds * rate)


def _beat_data(draft, rate, sequence_names):
    if 'beat_data' in draft:
        # Charts written with gunkata.chartkit carry finished Pistol Mix rows.
        return [{**group, 'sample': str(_sample(float(group['time']), rate))} for group in draft['beat_data']]
    groups = []
    last_time = -1
    lanes = {'left': -1, 'center': 0, 'right': 1}
    for event in draft['events']:
        time, kind, lane = event['time'], event['kind'], event['lane']
        if not math.isfinite(time) or not 0 <= time < draft['duration'] or time < last_time:
            raise ExportError('Workout events must be in order and within the music.')
        if kind not in ('target', 'duck', 'sidestep') or lane not in lanes:
            raise ExportError('Workout event has an unsupported kind or lane.')
        if time != last_time:
            groups.append({'time': _num(time), 'sample': str(_sample(time, rate)), 'label': '',
                           'targets': [], 'obstacles': [], 'dynamicObstacles': []})
        group = groups[-1]
        if kind == 'target':
            enemy_type = event.get('enemy_type', 'Normal')
            if enemy_type not in TARGET_TYPES:
                raise ExportError(f'Unsupported target type: {enemy_type}')
            column = event.get('target_column', lanes[lane])
            height = event.get('target_height', 0)
            distance = event.get('target_distance', 'Middle')
            if (type(column) is not int or not -3 <= column <= 3 or
                    type(height) is not int or not -2 <= height <= 2 or
                    distance not in ('Near', 'Middle', 'Far')):
                raise ExportError('Invalid target placement or distance.')
            motion = event.get('target_motion')
            if motion not in (None, 'approach'):
                raise ExportError('Unsupported target motion.')
            placement = f'{column},{height}'
            offset = f'0,{_num(event.get("floor_y", 0))},0,0,1,0,-4.371139E-08'
            if 'target_position' in event:
                placement = '0,0'
                offset = ','.join(_num(v) for v in mark_offset(event['target_position'], time, distance))
                label = event['landmark']
                group['label'] = ' / '.join(filter(None, (group['label'], label)))
            sequence_name = event.get('target_sequence', 'Approach' if motion == 'approach' else TARGET_SEQUENCE)
            if sequence_name not in sequence_names:
                raise ExportError(f'Unknown enemy sequence: {sequence_name}')
            group['targets'].append({
                'enemyType': enemy_type, 'distance': distance, 'placement': placement,
                'enemyOffset': offset,
                'enemySequence': sequence_names[sequence_name],
                'bonusEnemy': 'False', 'shielded': 'False', 'noGround': str(bool(event.get('target_no_ground'))),
                'noCarve': str(bool(event.get('target_no_carve'))),
            })
        elif kind == 'duck':
            group['obstacles'].append({'type': 'LimboShort', 'placement': 'Center'})
        elif lane in ('left', 'right'):
            # Put the obstacle opposite the requested movement so the other side is open.
            placement = 'Right' if lane == 'left' else 'Left'
            group['obstacles'].append({'type': 'Sidestep', 'placement': placement})
        else:
            raise ExportError('Sidestep events require a left or right direction.')
        last_time = time
    return groups


def _tempo_sections(draft, rate):
    base = {'start': draft['offset'], 'bpm': draft['bpm']}
    sections = draft.get('tempo_sections', [base])
    if not sections or sections[0] != base:
        raise ExportError('The first tempo section must match the starting grid.')
    result = []
    for section in sections:
        start, bpm = section['start'], section['bpm']
        if not math.isfinite(start) or not 0 <= start < draft['duration'] or not math.isfinite(bpm) or bpm <= 0:
            raise ExportError('Invalid tempo section.')
        sample = _sample(start, rate)
        if result and sample <= result[-1]['startSample']:
            raise ExportError('Tempo sections must be in chronological order.')
        result.append({'startSample': sample, 'samplesPerBeat': round(rate * 60 / bpm, 5), 'beatsPerMeasure': 4})
    return result


def stationary_fire_delay(bpm):
    """Seconds between placement and the standard sequence's shot."""
    beat = 60 / bpm
    return beat + math.ceil(3 / beat - 1e-9) * beat


def _sequence(bpm, *, approach=False, fire_after=None):
    beat = 60 / bpm
    move_duration = (2 if approach else 1) * beat
    origin = '0,0,0'
    end_point = f'0,0,{_num(4 * move_duration)}'

    def action(name, start, *, duration=0, position=end_point, **details):
        return {'enemyAction': f'EnemyAction{name}', 'properties': {
            'Duration': _num(duration), 'LocalStartingPoint': position,
            'LocalStartingRotation': '0,0,0,1', 'LocalEndingPoint': end_point,
            'LocalEndingRotation': '0,0,0,1', 'SequenceStartTime': _num(start),
            **details,
        }}

    # This sequence and a clear stage displayed grounded Normal targets on Quest 3.
    default_fire = stationary_fire_delay(bpm)
    fire = default_fire if fire_after is None else fire_after
    aim_hold = fire - move_duration
    if aim_hold <= 0:
        raise ExportError('A ranged enemy needs time to aim after entering.')
    recovery = default_fire + 2 - fire
    actions = [
        action('Move', 0, duration=move_duration, position=origin, destinationPoint=end_point,
               destionationRotation='', speed='1', facing='Forward',
               isOverrideAnimationSpeed='False', animationSpeedOverride='0'),
        action('AimStart', move_duration),
        action('Wait', move_duration, duration=aim_hold, waitTime=_num(aim_hold)),
        action('Fire', fire),
        action('Wait', fire, duration=recovery, waitTime=_num(recovery)),
    ]
    return {'name': 'Approach' if approach else TARGET_SEQUENCE, 'playerActionLerp': 0.1, 'enemySequence': actions}


def _open_geometry():
    # An empty chunk and slice satisfy the runtime layout without adding world meshes.
    mesh = {'verts': [], 'meshSizes': [0], 'tris': []}
    return {'version': VERSION, 'chunkData': [{'id': '-3,-3,-1', **mesh}],
            'chunkSlices': [{'id': -1, **mesh}]}


def _cover():
    """Render a simple original PNG poster using a repeating pulse motif."""
    width, height = 180, 320
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            wave = 8 * abs(math.sin((x - 16) / 20)) + 66 * math.exp(-((x - 91) / 19) ** 2)
            if abs(y - height / 2 - wave * math.sin(x / 9)) < 3:
                color = (112, 248, 209)
            elif x % 20 == 0 or y % 20 == 0:
                color = (37, 58, 77)
            else:
                color = (15 + y // 44, 26 + y // 32, 45 + y // 25)
            raw.extend(color)

    def chunk(name, content):
        return struct.pack('>I', len(content)) + name + content + struct.pack('>I', zlib.crc32(name + content))

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def _color_sections(draft, stage, audio_seconds):
    palettes = stage.colors if stage else PALETTES
    lighting = stage.lighting or {} if stage else {}
    cues = stage.palette_cues if stage else ()
    enemy_color = stage.enemy_color if stage else ENEMY_COLOR
    last_end = 0
    # The draft may run up to a quarter second past the audio: a cue that does is cut to fit.
    cues = tuple((cue[0], min(cue[1], audio_seconds), *cue[2:5], min(cue[5], max(0, audio_seconds - cue[0])), *cue[6:])
                 if audio_seconds < cue[1] <= audio_seconds + .25 and cue[0] < audio_seconds else cue for cue in cues)
    # A cue is (start, end, main, fog, glow, fade) and may end with its own enemy colour.
    for start, end, _, _, _, fade, *_ in cues:
        if not (last_end <= start < end <= audio_seconds and 0 <= fade <= end - start):
            raise ExportError('Scenery palette cues must be ordered and stay within the music.')
        last_end = end

    phases = draft['phases']
    sections = []
    for index, phase in enumerate(phases):
        start = phase['start']
        end = audio_seconds if index == len(phases) - 1 else min(phase['end'], audio_seconds)
        main = palettes[phase['name']]
        fog, glow = lighting.get(phase['name'], (main, GLOW_COLOR))
        active = [cue for cue in cues if cue[0] < end and cue[1] > start]
        bounds = sorted({start, end} | {point for cue in active for point in cue[:2] if start < point < end})
        for left, right in zip(bounds, bounds[1:]):
            override = next((cue for cue in active if cue[0] <= left < cue[1]), None)
            main_rgb, fog_rgb, glow_rgb = (main, fog, glow) if override is None else override[2:5]
            transition = 0 if override is None or left != override[0] else override[5]
            start_unit = math.floor(left * WORLD_UNITS_PER_SECOND)
            end_unit = max(start_unit, math.floor(right * WORLD_UNITS_PER_SECOND) - 1)
            sections.append({'start': start_unit, 'end': end_unit, 'secondsStart': left,
                             'secondsEnd': right, 'mainColor': main_rgb, 'fogColor': fog_rgb,
                             'glowColor': glow_rgb,
                             'enemyColor': override[6] if override is not None and len(override) > 6 else enemy_color,
                             'transitionTime': transition})
    return sections


def _validate_duration(draft, audio_seconds):
    if abs(audio_seconds - draft['duration']) > 0.25:
        raise ExportError(f'Audio lasts {audio_seconds:.2f}s but the draft lasts {draft["duration"]:.2f}s.')


def _chart_sequences(draft):
    if 'sequence_dictionary' in draft:
        sequences = list(draft['sequence_dictionary'])
        named = {target['enemySequence'] for group in draft.get('beat_data', ()) for target in group['targets']}
        missing = named - {sequence['name'] for sequence in sequences}
        if missing:
            raise ExportError(f'Enemy sequences named but not defined: {", ".join(sorted(missing))}')
        return sequences
    sequences = [_sequence(draft['bpm'])]
    if any(event.get('target_motion') == 'approach' for event in draft['events']):
        sequences.append(_sequence(draft['bpm'], approach=True))
    if any(event.get('target_sequence') == 'Release' for event in draft['events']):
        release = _sequence(draft['bpm'])
        release['name'] = 'Release'
        release['enemySequence'] = [a for a in release['enemySequence'] if a['enemyAction'] != 'EnemyActionFire']
        sequences.append(release)
    sequences.extend(draft.get('target_sequences', ()))
    sequence_names = {item['name'] for item in sequences}
    if len(sequence_names) != len(sequences):
        raise ExportError('Enemy sequence names must be unique.')
    return sequences


def _stage_sets(stage):
    return (stage.enemy_set, stage.obstacle_set, stage.material_set) if stage else ('Normal', 'Normal', 'Default')


def _difficulties(draft, stage, difficulty, variants, audio_seconds, colors):
    if difficulty not in DIFFICULTIES:
        raise ExportError('Choose Easy, Normal or Hard difficulty.')
    charts = {difficulty: (draft, stage)}
    if variants is None:
        return charts
    if not isinstance(variants, Mapping) or variants.keys() - set(DIFFICULTIES) or difficulty in variants:
        raise ExportError('Specify each extra difficulty once using Easy, Normal or Hard.')
    for name in DIFFICULTIES:
        if name not in variants:
            continue
        variant = variants[name]
        if not isinstance(variant, (tuple, list)) or len(variant) != 2 or not isinstance(variant[0], Mapping):
            raise ExportError(f'{name} needs a draft and a stage. Use None to inherit the primary stage.')
        chart, scenery = variant
        if scenery is None:
            scenery = stage
        _validate_duration(chart, audio_seconds)
        if chart['bpm'] != draft['bpm']:
            raise ExportError('Charts in one scene must use the same headline tempo.')
        if ((scenery.art if scenery else None) != (stage.art if stage else None) or
                _stage_sets(scenery) != _stage_sets(stage) or
                _color_sections(chart, scenery, audio_seconds) != colors):
            raise ExportError('Difficulties in one scene share props, palette and game asset sets.')
        charts[name] = (chart, scenery)
    return charts


def _shared_sequences(charts):
    definitions, bindings = {}, {}
    for difficulty, (draft, _) in charts.items():
        names = bindings[difficulty] = {}
        for sequence in _chart_sequences(draft):
            source = sequence['name']
            name = source
            suffix = 1
            while name in definitions and definitions[name] != {**sequence, 'name': name}:
                name = f'{difficulty}_{source}' if suffix == 1 else f'{difficulty}_{source}_{suffix}'
                suffix += 1
            names[source] = name
            definitions.setdefault(name, {**sequence, 'name': name})
    return list(definitions.values()), bindings


def _receiver_counts(art):
    """How many placed receivers listen for each event id.

    The game hands each firing of an event to a single receiver, which then
    stops listening. A set piece with several moving parts therefore needs the
    event once per part, per placed copy.
    """
    per_prop = {}

    def walk(node, counts):
        for component in node.get('components', ()):
            if component.get('type') == 'LevelEventReceiver':
                counts[component['EventId']] = counts.get(component['EventId'], 0) + 1
        for child in node.get('children', ()):
            walk(child, counts)

    for model in art.get('propsDictionary', ()):
        walk(model['object'], per_prop.setdefault(model['key'], {}))
    members = [*art.get('staticProps', ()), *art.get('dynamicProps', ())]
    for key in ('staticCullingRanges', 'dynamicCullingRanges'):
        for group in art.get(key, ()):
            members.extend(group['members'])
    totals = {}
    for member in members:
        for event_id, count in per_prop.get(member['name'], {}).items():
            totals[event_id] = totals.get(event_id, 0) + count
    return totals


def _chart_files(draft, stage, name, rate, audio_seconds, sequence_names):
    stage_events = []
    if stage:
        listeners = _receiver_counts(stage.art)
        used = set()
        for time, event_id in sorted(stage.events):
            if not 0 <= time < audio_seconds:
                raise ExportError('A scenery event is outside the track.')
            first = _sample(time, rate)
            for _ in range(max(1, listeners.get(event_id, 1))):
                while first in used:
                    first += 1
                used.add(first)
                stage_events.append({'startSample': str(first), 'endSample': str(first), 'payload': event_id})
    return {
        f'{name}.pw_beat': {'version': VERSION, 'beatData': _beat_data(draft, rate, sequence_names)},
        f'{name}.pw_event': {
            'version': VERSION,
            'eventsData': [{'track': 'NoBeat', 'events': []},
                           {'track': 'Event', 'events': stage_events},
                           {'track': 'GameplayProp', 'events': []}],
            'tempoSections': _tempo_sections(draft, rate),
        },
        f'{name}.pw_geo': stage.geometry if stage and stage.geometry else _open_geometry(),
    }


def build_scene(draft, *, title, audio, artist='', stage=None, difficulty='Normal', variants=None):
    """Build a Remix ZIP with a primary chart and optional difficulty variants.

    Provide variants as difficulty names mapped to (draft, stage) pairs. A None
    stage uses the primary stage. All charts use the same scene art and audio.
    """
    audio_seconds, rate = _ogg_info(audio)
    _validate_duration(draft, audio_seconds)
    title = str(title).strip()
    artist = str(artist).strip()
    if not title or len(title) > 80 or len(artist) > 80:
        raise ExportError('Use a scene title of 1–80 characters and an artist of at most 80 characters.')
    colors = _color_sections(draft, stage, audio_seconds)
    charts = _difficulties(draft, stage, difficulty, variants, audio_seconds, colors)
    sequences, bindings = _shared_sequences(charts)
    identity = hashlib.sha256(audio)
    enemy_set, obstacle_set, material_set = _stage_sets(stage)
    stage_identity = [stage.colors, stage.art, stage.events, stage.enemy_set, stage.lighting, stage.geometry] if stage else None
    identity.update(json.dumps([title, artist, draft, sequences, stage_identity],
                               sort_keys=True, allow_nan=False).encode())
    if stage and (stage.palette_cues or stage.description or stage.preview_time or stage.cover):
        identity.update(json.dumps([stage.palette_cues, stage.description, stage.preview_time],
                                   allow_nan=False).encode())
        identity.update(stage.cover)
    if (obstacle_set, material_set, colors[0]['enemyColor']) != ('Normal', 'Default', ENEMY_COLOR):
        identity.update(json.dumps([obstacle_set, material_set, colors[0]['enemyColor']]).encode())
    multiple = len(charts) > 1
    if multiple or difficulty != 'Normal':
        identity.update(difficulty.encode())
        for name, (alternate, scenery) in charts.items():
            if name != difficulty:
                alternate_stage = (scenery.events, scenery.geometry) if scenery else None
                identity.update(json.dumps([name, alternate, alternate_stage],
                                           sort_keys=True, allow_nan=False).encode())
    map_name = f'Gunkata-{identity.hexdigest()[:12]}'
    map_names = {name: f'{name}/{map_name}' + (f'_{name}' if name != 'Normal' else '')
                 if multiple else map_name for name in charts}
    art_name = f'{map_name}_SharedArt.pw_art'
    sequence_name = f'{map_name}_sequenceDictionary.pw_seq'
    first = colors[0]
    menu_main = first['mainColor'] if stage else PALETTES['Steady']
    menu_fog = first['fogColor'] if stage else menu_main
    files = {
        'level.pw': {
            'version': VERSION, 'sceneDisplayName': title, 'songDisplayName': title,
            'songLength': _num(audio_seconds), 'songLocation': 'song.ogg',
            'description': (stage.description or 'An original Gunkata cinematic Remix.' if stage
                            else 'An original Gunkata draft for Pistol Whip playtesting.'),
            'mapper': 'Gunkata', 'songArtist': artist, 'tempo': _num(draft['bpm']),
            # The game's level list reads previewTime as an integer and silently skips the level otherwise.
            'previewTime': int(round(stage.preview_time)) if stage else 0, 'art': 'cover.png', 'intendedStyle': [],
            'maps': list(map_names.values()),
            'sharedLevelArt': art_name, 'sequenceDictionary': sequence_name,
            'obstacleSet': obstacle_set, 'materialPropertiesSet': material_set, 'enemySet': enemy_set,
            'moveMode': 'Moving',
            **({} if multiple else {'difficulty': difficulty}),
            'customMainMenuColor': {'Main': menu_main, 'Fog': menu_fog,
                                    'Glow': first['glowColor'], 'Enemies': first['enemyColor']},
        },
    }
    for name, (chart, scenery) in charts.items():
        base = map_names[name]
        files.update(_chart_files(chart, scenery, base, rate, audio_seconds, bindings[name]))
        if multiple:
            # Cloudhead's multi-difficulty sample includes a local prop list
            # for every map. All authored scenery here lives in shared art.
            files[f'{base}.pw_art'] = {'version': VERSION, 'props': []}
    files.update({
        sequence_name: {'version': VERSION, 'sequences': sequences},
        'do_not_ship.pw_meta': {
            'NORMALSection': [{'name': 'Empty', 'distance': '-12', 'properties': [{'startUnit': '-12'}]}],
            'Volume': [], 'Decor': [], 'DecorGroups': [],
        },
    })
    if stage and stage.packs:
        # What the level needs added to the game: the packs by id, version and hash (docs/packs.md). The game
        # does not read this entry (level.pw names no such file); the share tool and the desktop app do.
        from .packkit import META_NAME, meta

        files[META_NAME] = meta(stage.packs)
    if draft.get('due_marks'):
        # Enemies written with a spawn lead of their own: their designer's times (a level without any adds nothing).
        files['gunkata_due.pw_meta'] = {'format': 1, 'due': draft['due_marks']}
    art = stage.art if stage else {'staticProps': [], 'staticCullingRanges': [], 'propsDictionary': []}
    files[art_name] = {'version': VERSION, 'colors': colors, **art}
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as archive:
        for name, contents in files.items():
            encoded = json.dumps(contents, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
            archive.writestr(zipfile.ZipInfo(name), encoded, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr(zipfile.ZipInfo('cover.png'), stage.cover if stage and stage.cover else _cover())
        archive.writestr(zipfile.ZipInfo('song.ogg'), audio)
    return result.getvalue()


def write_scene(output_path, draft, *, title, audio_path, artist='', stage=None, difficulty='Normal', variants=None):
    """Build a scene ZIP and save it to a new file."""
    with Path(audio_path).open('rb') as stream:
        audio = stream.read(MAX_AUDIO_BYTES + 1)
    result = build_scene(draft, title=title, audio=audio, artist=artist, stage=stage,
                         difficulty=difficulty, variants=variants)
    with Path(output_path).open('xb') as stream:
        stream.write(result)

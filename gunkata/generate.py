"""Build deterministic, beat-aligned workout drafts independent of ZIP export."""
from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class WorkoutProfile:
    duck_pattern: tuple
    active_targets_per_second: float
    movement_spacing: float


PROFILES = {
    'cardio': WorkoutProfile((True, False, True, False), 1.15, 3.5),
    'intervals': WorkoutProfile((False, True, False, True), 1.45, 2.8),
    'legs': WorkoutProfile((True, True, False, True), 0.95, 3.0),
}


class DraftError(ValueError):
    """Invalid workout settings."""


def _bounded(value, lower, upper, label):
    if isinstance(value, bool):
        raise DraftError(f'{label} must be a number.')
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DraftError(f'{label} must be a number.') from exc
    if not math.isfinite(number) or not lower <= number <= upper:
        raise DraftError(f'{label} must be between {lower:g} and {upper:g}.')
    return number


def _phases(duration, profile):
    warm_up = min(12, duration * 0.2)
    cool_down = min(14, duration * 0.2)
    end_of_work = duration - cool_down
    spans = [('Warm-up', 0, warm_up)]
    if profile == 'intervals':
        start = warm_up
        # Short songs still demonstrate one recovery phase if there is room.
        work_seconds = min(20, (end_of_work - start) * 0.66)
        recovery_seconds = min(10, (end_of_work - start) - work_seconds)
        while start < end_of_work - 1e-6:
            end = min(end_of_work, start + work_seconds)
            spans.append(('Push', start, end))
            if end < end_of_work:
                start = min(end_of_work, end + recovery_seconds)
                spans.append(('Recovery', end, start))
            else:
                start = end
    else:
        spans.append(('Steady' if profile == 'cardio' else 'Leg focus', warm_up, end_of_work))
    spans.append(('Cooldown', end_of_work, duration))
    return spans


def plan(*, bpm, duration, profile='cardio', offset=0.0, seed=0, density=1.0):
    """Build a workout draft on a constant tempo grid. Offset is beat-zero time in seconds."""
    bpm = _bounded(bpm, 45, 240, 'BPM')
    duration = _bounded(duration, 12, 900, 'Duration')
    density = _bounded(density, 0.6, 1.35, 'Density')
    beat_seconds = 60 / bpm
    offset = _bounded(offset, 0, beat_seconds, 'Offset')
    if offset == beat_seconds:
        raise DraftError('Offset must be shorter than one beat.')
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise DraftError('Seed must be an integer between 0 and 4294967295.')
    if not isinstance(profile, str) or profile not in PROFILES:
        raise DraftError('Profile must be cardio, intervals, or legs.')
    workout = PROFILES[profile]
    phases = _phases(duration, profile)
    rng = random.Random(seed)
    next_step = rng.choice(('left', 'right'))
    movement_index = 0
    last_move = -math.inf
    last_target = -math.inf
    target_lane = None
    counts = dict.fromkeys(('target', 'duck', 'sidestep'), 0)
    events = []

    def add(beat, time, kind, lane):
        counts[kind] += 1
        events.append({'beat': beat, 'time': round(time, 6), 'kind': kind, 'lane': lane})

    beats = [(beat, offset + beat * beat_seconds)
             for beat in range(math.ceil(duration / beat_seconds))]
    # Leave the first and last seconds clear. Choreography can then be previewed from rest.
    beats = [(beat, time) for beat, time in beats if 1.5 <= time <= duration - 1.25]
    movements = []
    for beat, time in beats:
        phase = next(name for name, start, end in phases if start <= time < end)
        if phase not in ('Steady', 'Push', 'Leg focus') or beat % 2:
            continue
        spacing = max(2.5, workout.movement_spacing / density)
        if time - last_move + 1e-9 < spacing:
            continue
        duck = workout.duck_pattern[movement_index % len(workout.duck_pattern)]
        if duck:
            add(beat, time, 'duck', 'center')
        else:
            add(beat, time, 'sidestep', next_step)
            next_step = 'right' if next_step == 'left' else 'left'
        movements.append(time)
        last_move = time
        movement_index += 1

    upcoming = 0
    for beat, time in beats:
        phase = next(name for name, start, end in phases if start <= time < end)
        while upcoming < len(movements) and movements[upcoming] < time - 0.8:
            upcoming += 1
        if upcoming < len(movements) and movements[upcoming] <= time + 0.8:
            continue
        rate = workout.active_targets_per_second * density
        if phase in ('Warm-up', 'Recovery', 'Cooldown'):
            rate = min(rate * 0.65, 0.8)
        if time - last_target + 1e-9 < 1 / rate:
            continue
        target_lane = rng.choice([lane for lane in ('left', 'center', 'right') if lane != target_lane])
        add(beat, time, 'target', target_lane)
        last_target = time

    return {
        'bpm': bpm, 'duration': duration, 'offset': offset, 'seed': seed,
        'profile': profile, 'density': density, 'counts': counts,
        'phases': [{'name': name, 'start': round(start, 6), 'end': round(end, 6)}
                   for name, start, end in phases],
        'events': sorted(events, key=lambda event: event['time']),
    }

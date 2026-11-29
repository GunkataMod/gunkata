"""Compare the aggregate pacing of native Pistol Mix ZIPs."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path, PurePosixPath
from statistics import median
import sys
from zipfile import BadZipFile, ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gunkata.rhythm import peak_in_window
from gunkata.scene import MAX_JSON_BYTES, MAX_MEMBERS, MAX_TOTAL_JSON_BYTES, _parse_json


MELEE_TYPE = "Shield"
FIRE_ACTIONS = {"EnemyActionFire", "EnemyActionAimAndFire"}


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


class ArchiveCharts:
    def __init__(self, archive):
        members = archive.infolist()
        paths = [item.filename for item in members if not item.is_dir()]
        if len(members) > MAX_MEMBERS or len(set(paths)) != len(paths):
            raise ValueError("Expected a ZIP without duplicate paths and with at most 10,000 entries.")
        self.archive = archive
        self.names = set(paths)
        self.bytes_read = 0
        self.header = self.read("level.pw")

    def read(self, name):
        if name not in self.names:
            raise ValueError(f"Missing {name} in the ZIP.")
        item = self.archive.getinfo(name)
        self.bytes_read += item.file_size
        if item.file_size > MAX_JSON_BYTES or self.bytes_read > MAX_TOTAL_JSON_BYTES:
            raise ValueError(f"{name} exceeds the chart reader's JSON limit.")
        data = _parse_json(self.archive.read(item).decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError(f"{name} must contain a JSON object.")
        return data

    def charts(self):
        maps = self.header.get("maps")
        if isinstance(maps, list) and all(isinstance(name, str) for name in maps):
            files = [name + ".pw_beat" for name in maps]
        else:
            files = sorted(name for name in self.names if name.endswith(".pw_beat"))
        if not files:
            raise ValueError("No .pw_beat chart found.")
        for name in files:
            path = PurePosixPath(name)
            difficulty = next((part.title() for part in path.parts[:-1]
                               if part.lower() in {"easy", "normal", "hard"}), None)
            yield difficulty or self.header.get("difficulty") or path.stem, self.read(name)

    def fire_sequences(self):
        name = self.header.get("sequenceDictionary")
        if not isinstance(name, str) or name not in self.names:
            return {}
        definitions = self.read(name).get("sequences", [])
        result = {}
        for item in definitions:
            delays = []
            for action in item.get("enemySequence", []):
                kind = action.get("enemyAction")
                if kind in FIRE_ACTIONS:
                    properties = action.get("properties", {})
                    delay = _number(properties.get("SequenceStartTime"))
                    if delay is not None and delay >= 0:
                        if kind == "EnemyActionAimAndFire":
                            fire_time = _number(properties.get("fireTime"))
                            delay += max(0, fire_time or 0)
                        delays.append(round(delay, 4))
            if isinstance(item.get("name"), str):
                result[item["name"]] = tuple(sorted(delays))
        return result


def _gaps(times, duration, rest):
    distinct = sorted(set(times))
    gaps = [end - start for start, end in zip(distinct, distinct[1:])]
    complete = [0, *distinct, duration]
    interval_gaps = [end - start for start, end in zip(complete, complete[1:])]
    return {"timestamps": len(distinct), "minimum_gap": round(min(gaps), 3) if gaps else None,
            "median_gap": round(median(gaps), 3) if gaps else None,
            "longest_internal_gap": round(max(gaps), 3) if gaps else None,
            "longest_gap_including_ends": round(max(interval_gaps), 3),
            "gaps_at_least_rest_seconds": sum(gap >= rest for gap in interval_gaps)}


def _direction(obstacle):
    kind = str(obstacle.get("type", "")).casefold()
    placed = str(obstacle.get("placement", "")).casefold()
    if "limbo" in kind:
        return "duck"
    if kind == "sidestep":
        if placed.endswith("left"):
            return "move-right"
        if placed.endswith("right"):
            return "move-left"
        if placed == "center":
            return "choose-side"
    return "unclassified"


def _activity(rows, duration, window, rest, bpm, sequences):
    if not isinstance(rows, list):
        raise ValueError("Expected a beatData array.")
    targets, movement, fire = [], [], []
    movement_groups = {}
    target_types, target_sequences = Counter(), Counter()
    placed_obstacles, cues, signatures = Counter(), Counter(), Counter()
    known_firing = repeated = dynamic_count = 0
    for row in rows:
        at = _number(row.get("time"))
        if at is None or not 0 <= at <= duration:
            raise ValueError("A chart row has a missing time or a time outside the song.")
        for target in row.get("targets", []):
            targets.append(at)
            target_types[str(target.get("enemyType", "(missing)"))] += 1
            sequence = str(target.get("enemySequence", ""))
            target_sequences[sequence] += 1
            delays = sequences.get(sequence)
            if delays is None:
                continue
            known_firing += 1
            within_song = [delay for delay in delays if at + delay <= duration]
            if within_song:
                signatures[tuple(within_song)] += 1
                fire.extend(at + delay for delay in within_song)
                repeated += len(within_song) > 1
        for obstacle in row.get("obstacles", []):
            movement.append(at)
            direction = _direction(obstacle)
            movement_groups.setdefault(at, set()).add(direction)
            cues[direction] += 1
            placed_obstacles[str(obstacle.get("type", "(missing)"))] += 1
        dynamic = row.get("dynamicObstacles", [])
        if dynamic:
            movement.extend([at] * len(dynamic))
            movement_groups.setdefault(at, set()).add("dynamic")
            dynamic_count += len(dynamic)
            cues["dynamic"] += len(dynamic)

    left, right = {"move-left"}, {"move-right"}
    directed_changes = 0
    movement_times = sorted(movement_groups)
    for previous, current in zip(movement_times, movement_times[1:]):
        first, second = movement_groups[previous], movement_groups[current]
        directed_changes += (first == left and second == right) or (first == right and second == left)
    target_set = set(targets)
    movement_gaps = _gaps(movement, duration, rest)
    movement_median = movement_gaps["median_gap"]
    dominant_target_sequence, dominant_target_count = next(iter(target_sequences.most_common(1)), (None, 0))
    main_fire, fire_signature_count = next(iter(signatures.most_common(1)), (None, 0))
    return {
        "targets": len(targets),
        "targets_per_minute": round(len(targets) * 60 / duration, 1),
        "target_types": dict(target_types),
        "melee_only_shield_targets": target_types[MELEE_TYPE],
        "obstacles": len(movement),
        "obstacles_per_minute": round(len(movement) * 60 / duration, 1),
        "static_obstacle_types": dict(placed_obstacles),
        "dynamic_obstacles": dynamic_count,
        "movement_directions": dict(cues),
        "successive_lateral_reversals": directed_changes,
        "movement_timestamps_with_target_spawn": len(target_set.intersection(movement_groups)),
        "peak_targets_in_window": peak_in_window(sorted(targets), window),
        "peak_obstacles_in_window": peak_in_window(sorted(movement), window),
        "peak_movement_timestamps_in_window": peak_in_window(movement_times, window),
        "target_spawn_spacing_seconds": _gaps(targets, duration, rest),
        "movement_spacing_seconds": movement_gaps,
        "movement_median_at_nominal_beats": round(movement_median * bpm / 60, 2)
        if movement_median is not None and bpm else None,
        "spawn_or_obstacle_spacing_seconds": _gaps(targets + movement, duration, rest),
        "dominant_target_sequence": dominant_target_sequence,
        "dominant_target_sequence_targets": dominant_target_count,
        "targets_with_sequence_data": known_firing,
        "scheduled_fire_actions": len(fire) if known_firing else None,
        "targets_with_multiple_fire_actions": repeated if known_firing else None,
        "peak_fire_actions_in_window": peak_in_window(sorted(fire), window) if known_firing else None,
        "most_common_fire_delays_seconds": main_fire,
        "targets_with_most_common_fire_delays": fire_signature_count,
    }


def compare(path, *, window=8, rest=4):
    with ZipFile(path) as archive:
        charts = ArchiveCharts(archive)
        header = charts.header
        duration = _number(header.get("songLength"))
        if duration is None or duration <= 0:
            raise ValueError("The ZIP needs a positive songLength to compare rates and rests.")
        bpm = _number(header.get("tempo"))
        sequences = charts.fire_sequences()
        return [{
            "scene": header.get("sceneDisplayName") or Path(path).stem,
            "difficulty": difficulty,
            "duration_seconds": duration,
            "nominal_bpm": bpm,
            "burst_window_seconds": window,
            "rest_threshold_seconds": rest,
            **_activity(chart.get("beatData"), duration, window, rest, bpm, sequences),
        } for difficulty, chart in charts.charts()]


def _table(reports, window):
    print("Aggregate chart timings. Fire counts assume the scripted enemies survive. Runtime shots and player movement vary.")
    print(f"{'Scene / difficulty':46} {'Targets':>8} {'/min':>5} {'Obstacles':>9} {'/min':>5} "
          f"{'Target peak':>11} {'Move peaks':>10} {'Fire peak':>10} {'Move median':>12} {'Cue rest':>9}")
    for row in reports:
        title = f'{row["scene"]} / {row["difficulty"]}'
        interval = row["movement_spacing_seconds"]["median_gap"]
        interval = f"{interval:.2f}s" if interval is not None else "—"
        quiet = row["spawn_or_obstacle_spacing_seconds"]["longest_gap_including_ends"]
        fires = row["peak_fire_actions_in_window"]
        move_peaks = f'{row["peak_obstacles_in_window"]}/{row["peak_movement_timestamps_in_window"]}'
        print(f'{title:46.46} {row["targets"]:>8} {row["targets_per_minute"]:>5.1f} '
              f'{row["obstacles"]:>9} {row["obstacles_per_minute"]:>5.1f} '
              f'{row["peak_targets_in_window"]:>11} {move_peaks:>10} '
              f'{fires if fires is not None else "—":>10} {interval:>12} {quiet:>8.2f}s')
        sides = ", ".join(f"{kind} {count}" for kind, count in sorted(row["movement_directions"].items()))
        shared = row["movement_timestamps_with_target_spawn"]
        repeats = row["targets_with_multiple_fire_actions"]
        print(f'  {sides or "No obstacle cues"}. Lateral reversals {row["successive_lateral_reversals"]}. '
              f'Movement cues shared with target spawns {shared}. Multi-fire scripts {repeats if repeats is not None else "unknown"}.')
        delays = row["most_common_fire_delays_seconds"]
        if delays:
            timer = ", ".join(f"{delay:g}s" for delay in delays)
            group = row["targets_with_most_common_fire_delays"]
            print(f"  Most common fire offsets from spawn {timer} across {group} targets.")
    print(f"Peak counts use rolling {window:g}s windows. Move peaks are obstacle objects and distinct timestamps.")
    print("Cue rest is the longest spawn-or-obstacle gap, including the ends.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, nargs="+")
    parser.add_argument("--window", type=float, default=8, help="Rolling burst window in seconds.")
    parser.add_argument("--rest", type=float, default=4, help="Minimum seconds to count an empty interval.")
    parser.add_argument("--json", action="store_true", help="Print aggregate metrics as JSON.")
    args = parser.parse_args()
    if not all(math.isfinite(value) and value > 0 for value in (args.window, args.rest)):
        parser.error("Window and rest threshold must be positive numbers.")
    reports = []
    for path in args.package:
        try:
            reports.extend(compare(path, window=args.window, rest=args.rest))
        except (KeyError, TypeError, AttributeError, OSError, ValueError, RuntimeError, BadZipFile) as error:
            parser.error(f"Could not compare {path.name} ({error}).")
    if args.json:
        print(json.dumps(reports, indent=2, allow_nan=False))
    else:
        _table(reports, args.window)


if __name__ == "__main__":
    main()

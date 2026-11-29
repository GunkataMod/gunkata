"""Review the reach and grounding of close encounters in an exported Gunkata ZIP."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from zipfile import BadZipFile, ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.check_sightlines import _landmark_names
from tools.preview_scene import chart_name, record
from tools.target_pose import WORLD_SPEED, pose, sequence_moves, target_position
from gunkata.authoring import load_plan
from gunkata.footing import _height, _select_visible
from gunkata.productions import SONGS, song_scene


CONTACT_LABEL = re.compile(r"\b(?:punch|whip|close-range guard)\b", re.IGNORECASE)
# Levels exported before the project was renamed carry the mapper tag and the name prefix "WhipFit".
MAPPERS = ("Gunkata", "WhipFit")
_CONTACT_NAMES = ("CloseQuarters", "GridCross", "GridRush", "GridCounter", "HotelDiagonal", "HotelStraight",
                  "SiegeCharge", "SiegeCounter")
CONTACT_SEQUENCES = tuple(prefix + name for prefix in MAPPERS for name in _CONTACT_NAMES)
SAMPLE_OFFSETS = tuple(index * .03 for index in range(-6, 7))
SIDESTEP_SAMPLE_X = (-.75, 0, .75)
CONTACT_X = .34
CONTACT_Z = (.30, .42)
SUPPORT_TOLERANCE = .04
EPSILON = 1e-6


def _is_contact(label, sequence):
    return bool(CONTACT_LABEL.search(label)) or sequence.startswith(CONTACT_SEQUENCES)


def _surface_height(index, x, y, z):
    """Nearest walkable surface below the foot or just above a sunk foot."""
    heights = (_height(face, x, z) for _, face in index.at(x, z))
    return max((height for height in heights if height is not None and height <= y + .12), default=None)


def _support(visible, collision, x, y, z):
    heights = {name: _surface_height(index, x, y, z)
               for name, index in (("visual_y", visible), ("collider_y", collision))}
    failures = [name for name, height in heights.items()
                if height is None or abs(height - y) > SUPPORT_TOLERANCE + EPSILON]
    return {name: round(height, 4) if height is not None else None for name, height in heights.items()}, failures


def _current_name(sequence):
    """A sequence name as the charts write it now: an old export's "WhipFit…" is today's "Gunkata…"."""
    return "Gunkata" + sequence[len("WhipFit"):] if sequence.startswith("WhipFit") else sequence


def _expected(draft):
    result = {}
    for event in draft["events"]:
        if event["kind"] != "target":
            continue
        label, sequence = event.get("landmark", ""), event.get("target_sequence", "")
        if not _is_contact(label, sequence):
            continue
        strike = event.get("intended_hit", event.get("impact_time"))
        if strike is None or not label:
            raise ValueError(f'Close target "{label or sequence}" needs an intended strike time and landmark.')
        key = label, sequence, round(event["time"], 6)
        if key in result:
            raise ValueError(f'Close target "{label}" is duplicated at {event["time"]:g}s.')
        result[key] = strike
    return result


def check(package, *, track=None, plan=None, difficulty=None):
    """Return contact, terrain and collision checks for the archived chart."""
    with ZipFile(package) as archive:
        level = record(archive, "level.pw")
        if level.get("mapper") not in MAPPERS:
            raise ValueError("Choose a ZIP exported by Gunkata (or by WhipFit, its former name).")
        name = chart_name(level, difficulty)
        duration = float(level["songLength"])
        rows = record(archive, name + ".pw_beat")["beatData"]
        art = record(archive, level["sharedLevelArt"])
        geometry = record(archive, name + ".pw_geo")
        dictionary = record(archive, level["sequenceDictionary"])["sequences"]
    title = level["sceneDisplayName"]
    if plan:
        draft = load_plan(plan, duration)
    else:
        if not track:
            track = next((key for key, (song_title, _) in SONGS.items()
                          if title.casefold().startswith(song_title.casefold().split(" v")[0])), None)
        if not track:
            raise ValueError("Pass --track or --plan to provide the intended strike times.")
        draft, _ = song_scene(track, duration)
        if track == "derezzed" and (name.startswith("Hard/") or level.get("difficulty") == "Hard"):
            from gunkata.grid_hard import hard_grid

            draft = hard_grid(draft)

    expected = _expected(draft)
    visible, collision, _ = _select_visible(SimpleNamespace(art=art), geometry)
    moves = sequence_moves(package, level["sequenceDictionary"])
    lifetimes = {sequence["name"]: max((float(action["properties"]["SequenceStartTime"]) +
                                        float(action["properties"]["Duration"])
                                        for action in sequence["enemySequence"]), default=0)
                 for sequence in dictionary}
    failures, contacts, sidesteps = [], [], []
    matched = set()
    for row in rows:
        spawn = float(row["time"])
        names = _landmark_names(row)
        for index, target in enumerate(row["targets"]):
            label, sequence = names.get(index, ""), target["enemySequence"]
            if not _is_contact(label, sequence):
                continue
            key = label, _current_name(sequence), round(spawn, 6)
            if key not in expected or key in matched:
                failures.append(f'Unexpected close target at {spawn:g}s ({label or sequence}).')
                continue
            matched.add(key)
            strike = expected[key]
            origin, facing = target_position(target, spawn)
            results = []
            for offset in SAMPLE_OFFSETS:
                time = strike + offset
                x, y, z = origin + facing @ pose(moves.get(sequence, ()), time - spawn)
                forward = z - time * WORLD_SPEED
                support, problems = _support(visible, collision, x, y, z)
                if abs(x) > CONTACT_X + EPSILON:
                    problems.append("reach_x")
                if not CONTACT_Z[0] - EPSILON <= forward <= CONTACT_Z[1] + EPSILON:
                    problems.append("reach_z")
                if not spawn - EPSILON <= time <= min(spawn + lifetimes.get(sequence, 0), duration) + EPSILON:
                    problems.append("lifetime")
                results.append({"at": round(time, 5), "foot_x": round(float(x), 4), "foot_y": round(float(y), 4),
                                "ahead": round(float(forward), 4), **support, "failures": problems})
            contacts.append({"landmark": label, "strike": strike, "sequence": sequence, "samples": results,
                             "passed": all(not result["failures"] for result in results)})
        for obstacle in row["obstacles"]:
            if obstacle["type"] != "Sidestep":
                continue
            probes = []
            for x in SIDESTEP_SAMPLE_X:
                heights, problems = _support(visible, collision, x, 0, spawn * WORLD_SPEED)
                probes.append({"x": x, **heights, "failures": problems})
            sidesteps.append({"at": spawn, "placement": obstacle["placement"], "probes": probes,
                              "passed": all(not probe["failures"] for probe in probes)})

    for label, _, spawn in sorted(expected.keys() - matched):
        failures.append(f'Missing intended close target at {spawn:g}s ({label}).')
    counts = Counter(issue for contact in contacts for result in contact["samples"] for issue in result["failures"])
    return {"scene": title, "package": str(package), "passed": not failures and
            all(entry["passed"] for entry in contacts + sidesteps), "issues": failures, "sample_failures": dict(counts),
            "expected_close_targets": len(expected), "contacts": contacts, "sidesteps": sidesteps}


def _describe(report):
    contacts, sidesteps = report["contacts"], report["sidesteps"]
    close_count = sum(contact["passed"] for contact in contacts)
    step_count = sum(sidestep["passed"] for sidestep in sidesteps)
    result = "PASS" if report["passed"] else "FAIL"
    print(f'{result} {report["scene"]} | {close_count}/{report["expected_close_targets"]} close targets '
          f'| {step_count}/{len(sidesteps)} sidestep ground checks')
    for error in report["issues"]:
        print(f"  {error}")
    for contact in contacts:
        if not contact["passed"]:
            samples = [sample for sample in contact["samples"] if sample["failures"]]
            reasons = sorted({reason for sample in samples for reason in sample["failures"]})
            print(f'  {contact["strike"]:.3f}s {contact["landmark"]} · {len(samples)}/'
                  f'{len(contact["samples"])} samples failed ({", ".join(reasons)})')
    for entry in sidesteps:
        if not entry["passed"]:
            xs = [f'{probe["x"]:+g}' for probe in entry["probes"] if probe["failures"]]
            print(f'  {entry["at"]:.3f}s Sidestep {entry["placement"]} · unsupported route x {", ".join(xs)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="+", type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--track", choices=SONGS, help="Use the specified song draft for each ZIP.")
    source.add_argument("--plan", type=Path, help="Use the source JSON plan's intended strike times.")
    parser.add_argument("--difficulty", choices=("Easy", "Normal", "Hard"), help="Choose the chart to check.")
    parser.add_argument("--json", action="store_true", help="Output every reach and support sample.")
    args = parser.parse_args()
    reports = []
    for package in args.package:
        try:
            reports.append(check(package, track=args.track, plan=args.plan, difficulty=args.difficulty))
        except (ValueError, KeyError, OSError, BadZipFile) as error:
            parser.error(f"{package.name}: {error}")
    if args.json:
        print(json.dumps(reports, indent=2, allow_nan=False))
    else:
        print("Desktop pose estimate over ±0.18s per strike. Sidestep probes test the route at x = −0.75, 0, +0.75.")
        for report in reports:
            _describe(report)
    return 0 if all(report["passed"] for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Review musical cues, player demand, and cinematic focus in a scene draft."""

import argparse
from bisect import bisect_left
from dataclasses import dataclass
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gunkata.authoring import load_plan
from gunkata.export import TARGET_SEQUENCE, ogg_duration, stationary_fire_delay
from gunkata.productions import SONGS, song_scene
from gunkata.rhythm import peak_in_window


@dataclass(frozen=True)
class Focus:
    signal: str
    seconds: float
    lead_in: float
    minimum_attacks: int


# These are the uninterrupted seconds each set piece needs after its trigger.
# Other scenic cues can play alongside a fight.
FOCUS = {
    "derezzed": (
        Focus("GunkataGridLaunchOpen", 2.4, 3.0, 4),
        Focus("GunkataGridRelayTrip", 3.4, 3.7, 4),
        Focus("GunkataGridCarrierBreak", 1.0, 3.2, 3),
    ),
    "genesis": (
        Focus("HotelMirrorballBreak", 3.9, 3.0, 4),
        Focus("HotelSecurityBreach", 1.8, 8.0, 3),
    ),
    "emperor": (
        Focus("FortressCounterweight", 6.5, 7.0, 3),
        Focus("FortressCarrierBreak", 2.2, 12.0, 4),
    ),
}


def movement_phrases(draft, spawns, *, gap_beats=2.5):
    """Describe directions and obstructions inside continuous movement bursts."""
    bpm = draft["bpm"]
    groups = []
    for event in sorted(draft["events"], key=lambda e: e["time"]):
        if event["kind"] == "target":
            continue
        at = event["time"]
        tempo = next((section["bpm"] for section in reversed(draft.get("tempo_sections", ()))
                      if section["start"] <= at), bpm)
        if not groups or at - groups[-1][-1][0] > gap_beats * 60 / tempo:
            groups.append([])
        direction = "duck" if event["kind"] == "duck" else event["lane"]
        groups[-1].append((at, direction))
    results = []
    for events in groups:
        if len(events) < 3:
            continue
        start, end = events[0][0], events[-1][0]
        actions = [action for _, action in events]
        results.append({
            "start": start,
            "end": end,
            "directions": actions,
            "direct_lateral_reversals": sum({first, second} == {"left", "right"}
                                           for first, second in zip(actions, actions[1:])),
            "target_spawns": sum(start <= at <= end for at in spawns),
            "shortest_interval": round(min(b[0] - a[0] for a, b in zip(events, events[1:])), 3),
        })
    return results


def review(draft, events=(), focuses=(), onsets=()):
    """Separate attack, movement, and scenic load on the same timeline."""
    movements, spawns, attacks, explicit_attacks, return_fire = [], [], [], [], []
    standard_delay = (stationary_fire_delay(draft["bpm"]),)
    delays = {TARGET_SEQUENCE: standard_delay, "Approach": standard_delay, "Release": ()}
    for sequence in draft.get("target_sequences", ()):
        delays[sequence["name"]] = tuple(
            float(action["properties"]["SequenceStartTime"])
            for action in sequence["enemySequence"] if action["enemyAction"] == "EnemyActionFire"
        )
    for event in draft["events"]:
        at = event["time"]
        intended = event.get("impact_time", event.get("intended_hit"))
        if event["kind"] != "target":
            movements.append(at)
            continue
        spawns.append(at)
        attacks.append(at if intended is None else intended)
        sequence = event.get("target_sequence", "Approach" if event.get("target_motion") else TARGET_SEQUENCE)
        return_fire.extend(at + delay for delay in delays[sequence])
        if intended is not None:
            explicit_attacks.append(intended)
    spawns.sort()
    attacks.sort()
    movements.sort()
    active = sorted(set(attacks + movements))
    at_by_signal = {signal: at for at, signal in events}
    focus_report = []
    for focus in focuses:
        at = at_by_signal[focus.signal]
        end = min(draft["duration"], at + focus.seconds)
        approach = bisect_left(attacks, at) - bisect_left(attacks, at - focus.lead_in)
        overlaps = [moment for moment in active if at <= moment < end]
        fire = sorted(round(moment, 3) for moment in return_fire if at <= moment < end)
        focus_report.append({
            "signal": focus.signal, "start": at, "end": end,
            "attack_cues_in_lead": approach, "required_lead_cues": focus.minimum_attacks,
            "overlapping_play_cues": overlaps,
            "scheduled_return_fire": fire,
            "ready": approach >= focus.minimum_attacks and not overlaps and not fire,
        })
    bounds = [0, *active, draft["duration"]]
    unexplained_gaps = [
        {"start": round(left, 3), "end": round(right, 3)}
        for left, right in zip(bounds, bounds[1:])
        if right - left >= 4 and not any(left <= at <= right for at in at_by_signal.values())
    ]
    positions = sorted(row["at"] for row in onsets)
    intended = sorted(explicit_attacks + movements)
    misses = []
    if positions:
        for cue in intended:
            index = bisect_left(positions, cue)
            near = positions[max(index - 1, 0):index + 1]
            if min(abs(cue - value) for value in near) > .055:
                misses.append(round(cue, 3))
    return {
        "static_movement_peak_8s": peak_in_window(movements, 8),
        "target_spawn_peak_8s": peak_in_window(spawns, 8),
        "movement_phrases": movement_phrases(draft, spawns),
        "phrases": [
            {
                "name": section["name"], "start": section["start"], "end": section["end"],
                "attack_cues": sum(section["start"] <= start < section["end"] for start in attacks),
                "body_cues": sum(section["start"] <= start < section["end"] for start in movements),
            }
            for section in draft["phases"]
        ],
        "focus_windows": focus_report,
        "gaps_without_a_play_or_scenery_cue": unexplained_gaps,
        "timing": {"checked": len(intended), "farther_than_55ms": misses} if positions else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    recipe = parser.add_mutually_exclusive_group(required=True)
    recipe.add_argument("--track", choices=SONGS)
    recipe.add_argument("--plan", type=Path)
    clock = parser.add_mutually_exclusive_group(required=True)
    clock.add_argument("--duration", type=float, help="Exact recording length in seconds.")
    clock.add_argument("--ogg", type=Path, help="Read the duration from an exported Ogg soundtrack.")
    parser.add_argument("--rhythm", type=Path, help="Optional local JSON from gunkata rhythm.")
    parser.add_argument("--difficulty", choices=("Normal", "Hard"), default="Normal",
                        help="Review Grid Pursuit's alternate chart.")
    parser.add_argument("--strict-focus", action="store_true", help="Fail if a declared focus window conflicts.")
    args = parser.parse_args()
    if args.difficulty == "Hard" and args.track != "derezzed":
        parser.error("The authored Hard chart is available for Grid Pursuit.")
    duration = ogg_duration(args.ogg.read_bytes()) if args.ogg else args.duration
    onsets = []
    if args.rhythm:
        measured = json.loads(args.rhythm.read_text(encoding="utf-8"))
        if abs(measured["duration"] - duration) > .05:
            parser.error("Rhythm analysis and chart use different recording lengths.")
        onsets = measured["onsets"]
    if args.track:
        draft, stage = song_scene(args.track, duration)
        if args.difficulty == "Hard":
            from gunkata.grid_hard import hard_grid

            draft = hard_grid(draft)
        report = review(draft, stage.events, FOCUS[args.track], onsets)
    else:
        report = review(load_plan(args.plan, duration), onsets=onsets)
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(args.strict_focus and any(not item["ready"] for item in report["focus_windows"]))


if __name__ == "__main__":
    raise SystemExit(main())

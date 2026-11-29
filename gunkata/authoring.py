"""Compile an editable player-action plan into an original Remix draft."""

import json
import math
from pathlib import Path

from .blocking import DEPTH, SPEED
from .cinematic import Stage
from .export import VERSION
from .melee import SEQUENCE, STEP, WINDUP, close_sequence
from .terrain import SLICE, _face, _mesh


class PlanError(ValueError):
    """A plan has invalid data or asks for conflicting player actions."""


LANES = ("left", "center", "right")
KINDS = ("shoot", "punch", "duck", "sidestep")
ENEMIES = {"normal": "Normal", "armored": "Tough", "shield": "Shield"}
PALETTES = (
    ("25364D", "344C64", "A6E8F5"),
    ("35445B", "415675", "C2D7FF"),
    ("3E4057", "514A69", "F0CDE6"),
    ("334A52", "436168", "C2EBDE"),
)
SAME_HAND = .65
MOVEMENT_SPACING = .70
SECTION_TOLERANCE = .001
END_TOLERANCE = .05


def _object(value, fields, label):
    if not isinstance(value, dict):
        raise PlanError(f"{label} must be an object.")
    unknown = value.keys() - fields
    if unknown:
        names = ", ".join(sorted(unknown))
        raise PlanError(f"{label} has unrecognized fields {names}.")
    return value


def _text(value, label, *, blank=False):
    if not isinstance(value, str) or len(value.strip()) > 80:
        raise PlanError(f"{label} must be text up to 80 characters.")
    value = value.strip()
    if (not value and not blank) or (value and not value.isprintable()):
        raise PlanError(f"{label} must be readable text on one line.")
    return value


def _number(value, label):
    try:
        if type(value) in (int, float) and math.isfinite(value):
            return float(value)
    except OverflowError:
        pass
    raise PlanError(f"{label} must be a finite number of seconds or beats.")


def _choice(value, allowed, label):
    if not isinstance(value, str) or value not in allowed:
        raise PlanError(f"{label} must be one of {', '.join(allowed)}.")
    return value


def _sections(value, duration):
    if not isinstance(value, list) or not value:
        raise PlanError("sections must contain at least one section.")
    result = []
    cursor = 0.0
    for index, section in enumerate(value, 1):
        label = f"Section {index}"
        item = _object(section, {"name", "start", "end"}, label)
        name = _text(item.get("name"), f"{label} name")
        start = _number(item.get("start"), f"{label} start")
        end = _number(item.get("end"), f"{label} end")
        if abs(start - cursor) > SECTION_TOLERANCE or start < 0:
            raise PlanError(f"{label} must start at {cursor:g}s to cover the audio in order.")
        final = index == len(value)
        if final and abs(end - duration) > END_TOLERANCE:
            raise PlanError(f"{label} must end at the audio duration of {duration:.3f}s.")
        end = duration if final else end
        if not cursor < end <= duration:
            raise PlanError(f"{label} end must be after its start and within the audio.")
        result.append({"name": name, "start": cursor, "end": end})
        cursor = end
    return result


def _tempo(value, duration, bpm, offset):
    base = {"start": offset, "bpm": bpm}
    if not isinstance(value, list) or not value:
        raise PlanError("tempo_sections must be a nonempty list beginning at offset.")
    result = []
    for index, section in enumerate(value, 1):
        label = f"Tempo section {index}"
        item = _object(section, {"start", "bpm"}, label)
        start = _number(item.get("start"), f"{label} start")
        rate = _number(item.get("bpm"), f"{label} bpm")
        if not 0 <= start < duration or not 1 <= rate <= 1000:
            raise PlanError(f"{label} needs a start within the audio and a bpm from 1 to 1000.")
        if result and start - result[-1]["start"] < .001:
            raise PlanError(f"{label} must follow the previous tempo change by at least .001s.")
        result.append({"start": start, "bpm": rate})
    if result[0] != base:
        raise PlanError("The first tempo section must match the plan's offset and bpm.")
    return result


def _number_beats(events, tempo):
    index = 0
    beats = 0.0
    for event in events:
        at = event["time"]
        while index + 1 < len(tempo) and at >= tempo[index + 1]["start"]:
            first, following = tempo[index:index+2]
            beats += (following["start"] - first["start"]) * first["bpm"] / 60
            index += 1
        current = tempo[index]
        event["beat"] = round(beats + (at - current["start"]) * current["bpm"] / 60, 6)


def _actions(value, duration):
    if not isinstance(value, list) or not value:
        raise PlanError("actions must contain at least one player action.")
    result = []
    for index, item in enumerate(value, 1):
        label = f"Action {index}"
        item = _object(item, {"at", "kind", "lane", "enemy", "hand", "lead", "distance"}, label)
        at = _number(item.get("at"), f"{label} at")
        if not 0 <= at < duration:
            raise PlanError(f"{label} at must be within the {duration:.3f}s track.")
        kind = _choice(item.get("kind"), KINDS, f"{label} kind")
        lane = _choice(item.get("lane"), LANES, f"{label} lane")
        if kind == "duck" and lane != "center":
            raise PlanError(f"{label} duck must use the center lane.")
        if kind == "sidestep" and lane == "center":
            raise PlanError(f"{label} sidestep must name the left or right lane to move into.")
        allowed_extras = {
            "shoot": {"enemy", "lead", "distance"},
            "punch": {"enemy", "hand"},
            "duck": set(),
            "sidestep": set(),
        }
        extras = item.keys() - {"at", "kind", "lane"} - allowed_extras[kind]
        if extras:
            raise PlanError(f"{label} {kind} does not accept {', '.join(sorted(extras))}.")
        result.append((at, index, {**item, "kind": kind, "lane": lane}))
    return sorted(result)


def _spacing(now, earlier, minimum):
    if earlier is None:
        return
    at, index, _ = now
    last_at, last_index, _ = earlier
    if at - last_at + 1e-8 < minimum:
        raise PlanError(f"Actions {last_index} and {index} need {minimum:g}s apart "
                        f"({last_at:g}s and {at:g}s).")


def _event(row, last, hands):
    at, index, item = row
    kind, lane = item["kind"], item["lane"]
    label = f"Action {index}"
    start = at
    event = {"kind": "target" if kind in ("shoot", "punch") else kind,
             "lane": lane, "impact_time": at}
    if kind == "shoot":
        previous = last.get("shoot")
        if previous:
            delta = abs(LANES.index(lane) - LANES.index(previous[2]["lane"]))
            _spacing(row, previous, (.12, .14, .18)[delta])
        _spacing(row, last.get("punch"), .32)
        _spacing(row, last.get("motion"), .26)
        lead = _number(item.get("lead", min(.65, at)), f"{label} lead")
        if not 0 <= lead <= min(3, at):
            raise PlanError(f"{label} lead must be 0–3s and cannot start before the audio.")
        start = at - lead
        enemy = _choice(item.get("enemy", "normal"), ("normal", "armored"), f"{label} enemy")
        distance = _choice(item.get("distance", "middle"), ("near", "middle", "far"),
                           f"{label} distance")
        event.update(enemy_type=ENEMIES[enemy], target_distance=distance.title(), floor_y=0)
    elif kind == "punch":
        _spacing(row, last.get("punch"), .28)
        _spacing(row, last.get("shoot"), .32)
        _spacing(row, last.get("motion"), .44)
        default_hand = (lane if lane != "center" else
                        min(hands, key=lambda hand: hands[hand][0] if hands[hand] else -math.inf))
        hand = _choice(item.get("hand", default_hand), ("left", "right"), f"{label} hand")
        _spacing(row, hands[hand], SAME_HAND)
        hands[hand] = row
        if at < WINDUP:
            raise PlanError(f"{label} punch needs its {WINDUP:g}s approach before contact.")
        start = round(at - WINDUP, 9)
        enemy = _choice(item.get("enemy", "normal"), ENEMIES, f"{label} enemy")
        x = (LANES.index(lane) - 1) * STEP
        sequence = SEQUENCE if x == 0 else SEQUENCE + lane.title()
        event.update(enemy_type=ENEMIES[enemy], target_distance="Near", target_sequence=sequence,
                     target_position=(x, 0, start * SPEED + DEPTH["Near"]),
                     landmark=f"Close-range guard {index}", hand=hand)
    else:
        _spacing(row, last.get("motion"), MOVEMENT_SPACING)
        _spacing(row, last.get("punch"), .44)
        _spacing(row, last.get("shoot"), .26)
    event["time"] = start
    last["motion" if kind in ("duck", "sidestep") else kind] = row
    return event


def load_plan(path, duration):
    """Read a JSON plan and compile intended player actions into an export draft."""
    duration = _number(duration, "Audio duration")
    if duration <= 0:
        raise PlanError("Audio duration must be positive.")
    source = Path(path)
    try:
        data = json.loads(source.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        message = f"{source.name} has invalid JSON at line {error.lineno}, column {error.colno}."
        raise PlanError(message) from error
    except (OSError, UnicodeError) as error:
        raise PlanError(f"Could not read {source.name} ({error}).") from error
    fields = {"title", "artist", "bpm", "offset", "sections", "actions", "tempo_sections"}
    data = _object(data, fields, "Plan")
    title = _text(data.get("title"), "title")
    artist = _text(data.get("artist", ""), "artist", blank=True)
    bpm = _number(data.get("bpm"), "bpm")
    offset = _number(data.get("offset", 0), "offset")
    if not 1 <= bpm <= 1000:
        raise PlanError("bpm must be from 1 to 1000.")
    if not 0 <= offset < duration:
        raise PlanError("offset must be within the audio.")
    sections = _sections(data.get("sections"), duration)
    tempo = _tempo(data.get("tempo_sections", [{"start": offset, "bpm": bpm}]), duration, bpm, offset)
    hands, last = {"left": None, "right": None}, {}
    events = [_event(row, last, hands) for row in _actions(data.get("actions"), duration)]
    events.sort(key=lambda event: (event["time"], not bool(event.get("landmark"))))
    _number_beats(events, tempo)
    sequences = {}
    for event in events:
        if "hand" in event:
            name = event["target_sequence"]
            x = event["target_position"][0]
            if name not in sequences:
                sequences[name] = close_sequence(name, WINDUP, x, x)
    counts = {kind: sum(event["kind"] == kind for event in events)
              for kind in ("target", "duck", "sidestep")}
    return {"title": title, "artist": artist, "bpm": bpm, "offset": offset, "duration": duration,
            "phases": sections, "events": events, "counts": counts, "tempo_sections": tempo,
            "target_sequences": list(sequences.values())}


def plan_stage(draft):
    """Build an open, original route with native walking and collision surfaces."""
    names = list(dict.fromkeys(section["name"] for section in draft["phases"]))
    palette = {name: PALETTES[index % len(PALETTES)] for index, name in enumerate(names)}
    colors = {name: values[0] for name, values in palette.items()}
    lighting = {name: values[1:] for name, values in palette.items()}
    slices, chunks = [], []
    # The strip continues past the last gameplay cue. Its floor uses the first
    # native submesh, the convention observed in official routes.
    last = math.ceil((draft["duration"] * SPEED + 32) / SLICE)
    profile = ((-18, -1.25), (-7.5, 0), (7.5, 0), (18, -1.25))
    for index in range(-1, last + 1):
        z = index * SLICE
        near, far = z, z + SLICE
        visible = _mesh(index)
        for (left, y), (right, next_y) in zip(profile, profile[1:]):
            _face(visible, ((left, y, near), (left, y, far), (right, next_y, far),
                            (right, next_y, near)), (0, 0, z))
        visible["meshSizes"] = [len(visible["tris"]), 0]
        slices.append(visible)
        for cy in range(-3, 3):
            for cx in range(-3, 3):
                chunk = _mesh(f"{cx},{cy},{index}")
                if cy == 0 and cx in (-1, 0):
                    left, right = (-7.5, 0) if cx < 0 else (0, 7.5)
                    _face(chunk, ((left, 0, near), (left, 0, far), (right, 0, far), (right, 0, near)),
                          (cx * SLICE, 0, z))
                    chunk["meshSizes"] = [len(chunk["tris"]), 0]
                chunks.append(chunk)
    geometry = {"version": VERSION, "chunkData": chunks, "chunkSlices": slices}
    art = {"staticProps": [], "staticCullingRanges": [], "propsDictionary": []}
    return Stage(colors, art, (), "Normal", lighting=lighting, geometry=geometry,
                 description="An original Gunkata player-action chart.")

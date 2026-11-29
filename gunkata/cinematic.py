"""The original Night Run showcase and its electric circuit set pieces."""

from dataclasses import dataclass
import math

from .cinematic_audio import CINEMATIC_BPM, CINEMATIC_DURATION

ACTS = (
    ("Arrival", 0, 16, "3E54A2"),
    ("Pursuit", 16, 48, "99577F"),
    ("Blackout", 48, 64, "347F88"),
    ("Finale", 64, 96, "BE875D"),
)
TITLE = "Night Run"
GLOW_MATERIAL = "(DoNotEdit)LiveMat_Glow"
BODY_MATERIAL = "(DoNotEdit)LiveMat_Props"
ACT_COLORS = {name: color for name, _, _, color in ACTS}


def draft():
    """Place gameplay cues by hand against the score's four acts."""
    events = []

    def add(time, kind, lane, *, enemy_type="Normal"):
        event = {"time": time, "beat": time * 2, "kind": kind, "lane": lane}
        if kind == "target" and enemy_type != "Normal":
            event["enemy_type"] = enemy_type
        events.append(event)

    def targets(start, pairs):
        for offset, lane in pairs:
            add(start + offset, "target", lane)

    targets(0, [(3, "center"), (6, "left"), (9, "right"), (11.5, "center"), (13, "left")])

    for index, start in enumerate(range(16, 48, 8)):
        left, right = ("left", "right") if index % 2 == 0 else ("right", "left")
        targets(start, [(0, left), (1, right), (3.5, "center"), (5, right), (7.5, left)])
        add(start + 2, "duck", "center")
        add(start + 6, "sidestep", right)
    add(45, "target", "center", enemy_type="Tough")

    # A breathing space before the pulse and walkway return.
    add(55.5, "target", "center")
    add(57, "sidestep", "left")
    targets(58, [(0.5, "right"), (2, "left"), (3.5, "center")])

    for index, start in enumerate(range(64, 88, 8)):
        left, right = ("left", "right") if index % 2 == 0 else ("right", "left")
        targets(start, [(0, left), (1, right), (3.25, "center"), (4, left),
                        (5.5, right), (7.75, left)])
        add(start + 2, "duck", "center")
        add(start + 4.75, "sidestep", left)
        add(start + 6.75, "duck" if index % 2 else "sidestep",
            "center" if index % 2 else right)
    add(70, "target", "center", enemy_type="Tough")
    add(86, "target", "center", enemy_type="Tough")
    targets(88, [(0, "left"), (1, "right"), (2, "center"), (3, "left")])
    add(92, "duck", "center")

    return _arrangement(events)


def _arrangement(events):
    # There should be an empty beat on either side of each obstacle.
    obstacle_times = [event["time"] for event in events if event["kind"] != "target"]
    events = [event for event in events if event["kind"] != "target" or
              all(abs(event["time"] - time) >= 0.75 for time in obstacle_times)]
    events.sort(key=lambda event: event["time"])
    return {
        "bpm": CINEMATIC_BPM, "duration": CINEMATIC_DURATION, "offset": 0,
        "seed": 0, "profile": "cinematic", "density": 1,
        "phases": [{"name": name, "start": start, "end": end}
                   for name, start, end, _ in ACTS],
        "counts": {kind: sum(event["kind"] == kind for event in events)
                   for kind in ("target", "duck", "sidestep")},
        "events": events,
    }


def siege_draft():
    """Stage advances and armor waves separately from Night Run's lane sweeps."""
    events = []

    def cue(time, kind, lane, armored=False):
        event = {"time": time, "beat": time * 2, "kind": kind, "lane": lane}
        if armored:
            event["enemy_type"] = "Tough"
        events.append(event)

    for time, lane in ((3, "center"), (6, "left"), (9, "right"), (13, "center")):
        cue(time, "target", lane, time == 13)
    for turn, start in enumerate((16, 24, 32, 40, 64, 72, 80, 88)):
        left, right = ("left", "right") if turn % 2 == 0 else ("right", "left")
        cue(start, "target", "center", turn % 2 == 0)
        cue(start + 1.5, "sidestep", left)
        cue(start + 2.5, "target", right)
        cue(start + 3.5, "target", left)
        cue(start + 4.5, "duck", "center")
        cue(start + 5.75, "target", "center", start >= 64)
        if start < 88:
            cue(start + 7, "target", right)
    cue(57, "target", "center", True)
    cue(61, "sidestep", "right")
    return _arrangement(events)


def _point(values):
    return ",".join(f"{value:.5g}" for value in values)


def _transform():
    return {"type": "Transform", "values": "0,0,0,0,0,0,1,1,1,1"}


class Mesh:
    """Small, flat-shaded original model assembled from boxes and ring panels."""

    def __init__(self):
        self.verts = []
        self.tris = []
        self.normals = []

    def face(self, corners, normal):
        start = len(self.verts)
        self.verts.extend(_point(corner) for corner in corners)
        self.normals.extend([_point(normal)] * 4)
        self.tris.extend(start + index for index in (0, 1, 2, 0, 2, 3))

    def box(self, center, size):
        x, y, z = center
        a, b, c = (value / 2 for value in size)
        v = [(x + dx, y + dy, z + dz) for dx, dy, dz in (
            (-a, -b, -c), (a, -b, -c), (a, b, -c), (-a, b, -c),
            (-a, -b, c), (a, -b, c), (a, b, c), (-a, b, c),
        )]
        faces = (
            ((0, 3, 2, 1), (0, 0, -1)), ((4, 5, 6, 7), (0, 0, 1)),
            ((0, 4, 7, 3), (-1, 0, 0)), ((1, 2, 6, 5), (1, 0, 0)),
            ((0, 1, 5, 4), (0, -1, 0)), ((3, 7, 6, 2), (0, 1, 0)),
        )
        for corners, normal in faces:
            self.face([v[index] for index in corners], normal)

    def wheel(self, z):
        for side in (-1, 1):
            for index in range(12):
                a, b = (2 * math.pi * angle / 12 for angle in (index, index + 1))
                corners = [(side * 0.24, 0.85 + r * math.sin(angle), z + r * math.cos(angle))
                           for angle, r in ((a, 0.78), (b, 0.78), (b, 0.59), (a, 0.59))]
                self.face(corners if side == -1 else corners[::-1], (side, 0, 0))

    def child(self, name, material):
        return {
            "name": name, "children": [],
            "components": [
                _transform(),
                {"type": "MeshRenderer", "materials": [material]},
                {"type": "MeshFilter", "verts": self.verts, "tris": self.tris,
                 "normals": self.normals, "subMeshes": [
                     {"IndexStart": 0, "IndexCount": len(self.tris),
                      "Topology": "Triangles", "BaseVertex": 0},
                 ]},
            ],
        }


def _prop(name, *children):
    return {"key": name, "object": {"name": name, "components": [_transform()],
                                    "children": list(children)}}


def _bike():
    body, light = Mesh(), Mesh()
    body.box((0, 0.88, 0), (0.72, 0.42, 2.6))
    body.box((0, 1.18, 0.22), (0.94, 0.38, 1.27))
    body.box((0, 1.49, -0.45), (0.62, 0.17, 0.94))
    body.box((0, 1.69, 1.02), (0.89, 0.17, 0.25))
    # An angular original riding suit with a narrow illuminated face stripe.
    body.box((0, 1.77, -0.24), (0.50, 0.54, 0.42))
    body.box((0, 2.16, -0.05), (0.42, 0.38, 0.42))
    body.box((0, 2.33, -0.13), (0.32, 0.16, 0.38))
    for side in (-1, 1):
        body.box((side * 0.24, 1.60, 0.20), (0.20, 0.20, 0.68))
    light.box((0, 2.20, 0.172), (0.39, 0.085, 0.04))
    for z in (-1.13, 1.13):
        light.wheel(z)
    for x in (-0.47, 0.47):
        light.box((x, 1.13, 0), (0.055, 0.06, 2.55))
    light.box((0, 1.19, 1.52), (0.57, 0.10, 0.08))
    return body.child("Fairing", BODY_MATERIAL), light.child("Ion rings", GLOW_MATERIAL)


def _tower():
    body, light = Mesh(), Mesh()
    body.box((0, 2.75, 0), (0.62, 5.5, 0.66))
    body.box((0, 0.21, 0), (1.68, 0.42, 1.52))
    body.box((0, 4.84, 0), (1.12, 0.28, 0.89))
    light.box((0.32, 2.4, 0), (0.035, 3.92, 0.095))
    light.box((-0.32, 2.4, 0), (0.035, 3.92, 0.095))
    light.box((0, 5.56, 0), (0.92, 0.13, 0.87))
    return body.child("Tower", BODY_MATERIAL), light.child("Beacon strip", GLOW_MATERIAL)


def _placement(name, x, y, z, yaw=0, scale=1):
    return {
        "name": name, "point": _point((x, y, z, 0, math.sin(yaw / 2), 0, math.cos(yaw / 2))),
        "scale": _point((scale, scale, scale)),
    }


@dataclass(frozen=True)
class Stage:
    colors: dict
    art: dict
    events: tuple
    enemy_set: str = "Normal"
    lighting: dict = None
    geometry: dict = None
    palette_cues: tuple = ()
    description: str = ""
    preview_time: int = 0
    cover: bytes = b""
    material_set: str = "Default"
    obstacle_set: str = "Normal"
    enemy_color: str = "000000"
    packs: tuple = ()               # asset packs the level needs, as gunkata.packkit.resolve returns them


def stage(phase_plan=None, *, theme="circuit", motion=False, enemy_set="Normal"):
    """Place off-route props. Moving decor is an opt-in hardware probe."""
    phase_plan = phase_plan or draft()
    duration = phase_plan["duration"]
    stretch = duration / CINEMATIC_DURATION
    finale_time = phase_plan["phases"][-1]["start"]
    props = []
    colors = ACT_COLORS
    for z in (15, 29, 43, 62, 80, 98, 116, 134, 170, 194, 212, 238, 266, 281):
        props.append(_placement("GunkataRelayTower", -10.5, -0.55, z * stretch))
        props.append(_placement("GunkataRelayTower", 10.5, -0.55, z * stretch))
    models = [
        _prop("GunkataRelayTower", *_tower()),
    ]
    if theme == "circuit":
        for x, z, yaw in ((-8.6, 58, 0.3), (8.7, 81, -0.25), (-8.7, 110, 0.17),
                          (8.9, 199, -0.32), (-9.1, 231, 0.42), (8.7, 263, -0.2)):
            props.append(_placement("GunkataIonBike", x, -0.3, z * stretch, yaw, 1.45))
        models.append(_prop("GunkataIonBike", *_bike()))
    elif theme == "monument":
        colors = dict(zip(ACT_COLORS, ("71638C", "AD795B", "4C7886", "D99959")))
        light, stone = Mesh(), Mesh()
        stone.box((0, 2.5, 0), (2.8, 5.0, 1.15))
        stone.box((0, 5.7, 0), (1.4, 1.4, 1.15))
        light.box((0, 3.0, -0.61), (0.22, 4.75, 0.04))
        light.box((0, 4.85, -0.61), (2.15, 0.12, 0.04))
        light.box((0, 5.65, -0.61), (0.65, 0.12, 0.04))
        models.append(_prop("GunkataSignalMonument", stone.child("Stone", BODY_MATERIAL),
                            light.child("Inscription", GLOW_MATERIAL)))
        for z in (40, 72, 105, 142, 180, 215, 254, 275):
            props.extend(_placement("GunkataSignalMonument", x, -0.4, z * stretch, scale=2)
                         for x in (-14, 14))
    else:
        raise ValueError(f"Unknown stage theme: {theme}")

    art = {"staticProps": props, "staticCullingRanges": [], "propsDictionary": models}
    events = ()
    if motion and theme == "circuit":
        bike = {"name": "Vehicle", "children": list(_bike()), "components": [
            _transform(),
            {"type": "ScriptedTween", "Name": "Overtake", "Script": "TVehicle;0,0,0;0,0,34;3;"},
            {"type": "LevelEventReceiver", "EventId": "GunkataOvertake", "ActionType": "ScriptedTweenTrigger"},
        ]}
        models.append(_prop("GunkataOvertakeBike", bike))
        art["dynamicProps"] = [_placement("GunkataOvertakeBike", 9.5, 0.05, 3 * finale_time + 12, 0, 1.6)]
        art["dynamicCullingRanges"] = []
        events = ((finale_time, "GunkataOvertake"),)
    return Stage(colors, art, events, enemy_set)

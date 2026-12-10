"""Data types and stock tables for paper designs."""
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ENEMIES = {
    'grunt': {'tier': 1, 'label': 'runt (1 hit)'},
    'elite': {'tier': 2, 'label': 'champion (2 hits)'},
    'brute': {'tier': 4, 'label': 'brute (4 hits)'},
    'jackal': {'tier': 0, 'label': 'shield man'},
    'ghost': {'tier': 1, 'label': 'bike rider (1 hit)'},
}
DEFAULT_ARRIVALS = {
    'run': {'lead_s': 1.25, 'label': 'runs in'},
    'pop': {'lead_beats': 2.0, 'label': 'appears'},
    'drop': {'lead_s': 0.5, 'label': 'drops from above'},
    'guard': {'lead_s': 1.25, 'label': 'runs down the centre'},
    'rider': {'lead_s': 1.1, 'label': 'rides past'},
}
DEFAULT_BEHAVIOURS = {
    'def': {'fires_s_from_due': 0.5},
    'rfs': {'fires_s_from_due': -0.4, 'punch_ok': True},
    'nofire': {'fires_s_from_due': None, 'punch_ok': True},
    'bs': {'fires_from_appear_s': 1.0},
    'drop': {'fires_s_from_due': 1.0},
    'shield': {'fires_s_from_due': None, 'punch_ok': True, 'guard': True},
    'rideBeat': {'fires_s_from_due': 0.0},
    'rideLate': {'fires_s_from_due': 0.35},
}
DEFAULT_BEHAVIOUR_FOR_ARRIVAL = {
    'pop': 'bs',
    'run': 'def',
    'drop': 'drop',
    'guard': 'shield',
    'rider': 'rideBeat',
}

@dataclass
class Song:
    bpm: float
    offset: float
    speed: float
    first_bar: int
    last_bar: int
    drift: tuple = ()      # (beat, seconds) corrections as Chart(drift=...) takes them
    @property
    def beat_s(self):
        return 60 / self.bpm
    def shift(self, beat):
        """Seconds of drift correction at a beat index, as Chart.time interpolates it."""
        if not self.drift:
            return 0.0
        pts = sorted(self.drift)
        if beat <= pts[0][0]:
            return pts[0][1]
        for (b0, s0), (b1, s1) in zip(pts, pts[1:]):
            if beat <= b1:
                return s0 + (s1 - s0) * (beat - b0) / (b1 - b0)
        return pts[-1][1]
    def t(self, bar, beat=1.0):
        index = (bar - 1) * 4 + beat - 1
        return self.offset + index * self.beat_s + self.shift(index)
    def bar_beat(self, t):
        beats = (t - self.offset) / self.beat_s
        if self.drift:
            lo, hi = beats - 8, beats + 8
            for _ in range(48):
                mid = (lo + hi) / 2
                if self.offset + mid * self.beat_s + self.shift(mid) < t:
                    lo = mid
                else:
                    hi = mid
            beats = (lo + hi) / 2
        bar = int(beats // 4) + 1
        beat = round(beats - (bar - 1) * 4 + 1, 2)
        if beat >= 5:
            return bar + 1, 1.0
        return bar, beat

@dataclass
class Section:
    name: str
    first: int
    last: int
    rest: bool = False

@dataclass
class Place:
    key: str
    first_bar: int
    last_bar: int
    name: str
    kind: str
    hue: str
    lane_half: float
    act: str
    anchors: list
    note: str

@dataclass
class Figure:
    name: str
    use: str
    stands_in: str
    comes_out_of: str
    ladder: str
    text: str
    aliases: tuple = ()

@dataclass
class Design:
    folder: Path
    key: str
    title: str
    level_kind: str
    song: Song
    sections: list
    places: list
    enemies: dict
    arrivals: dict
    behaviours: dict
    default_behaviour: dict
    rules: dict
    loudness: dict
    rows: list
    motifs: list
    identity: dict
    palette: list
    problems: list
    notes: list

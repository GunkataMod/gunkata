"""Original workout choreography measured against two locally supplied recordings."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Track:
    bpm: float
    offset: float
    duration: float
    pursuit: float
    blackout: float
    finale: float


TRACKS = {
    # Offsets mark the main percussion attack, rather than the bass peak after it.
    'derezzed': Track(120, 0.170, 105.047, 33.170, 79.170, 92.170),
    'genesis': Track(117, 0.230, 235.009, 38.692, 184.845, 216.365),
}
PHASES = ('Arrival', 'Pursuit', 'Blackout', 'Finale')
KINDS = ('target', 'duck', 'sidestep')
LANES = {'L': 'left', 'C': 'center', 'R': 'right'}
MIRROR = {'L': 'R', 'R': 'L', 'C': 'C'}


@dataclass(frozen=True)
class Cue:
    pulse: float
    lane: str
    kind: str = 'target'
    height: int = 0
    distance: str = 'Middle'
    wide: bool = False
    armored: bool = False
    approach: bool = False


def shot(pulse, lane, *, height=0, distance='Middle', wide=False, armored=False, approach=False):
    return Cue(pulse, lane, height=height, distance=distance, wide=wide, armored=armored, approach=approach)


def duck(pulse):
    return Cue(pulse, 'C', kind='duck')


def step(pulse, lane):
    return Cue(pulse, lane, kind='sidestep')


class Chart:
    def __init__(self, track, duration):
        self.track = track
        self.duration = duration
        self.unit = 60 / track.bpm
        self.events = []
        self.boundary = duration

    def put(self, time, kind, lane, tough=False, *, snap=True):
        self._place(time, Cue(0, lane, kind=kind, armored=tough), snap=snap)

    def phrase(self, start, cues, *, mirror=False, snap=True):
        for cue in cues:
            if not isinstance(cue, Cue):
                pulse, kind, lane, *armor = cue
                cue = Cue(pulse, lane, kind=kind, armored=bool(armor))
            self._place(start + cue.pulse * self.unit, cue, mirror=mirror, snap=snap)

    def timed(self, cues):
        """Place cues against explicit second marks for a passage off the main grid."""
        for cue in cues:
            self._place(cue.pulse, cue, snap=False)

    def _place(self, time, cue, *, mirror=False, snap=True):
        beat = round((time - self.track.offset) / self.unit * 2) / 2
        if snap:
            time = self.track.offset + beat * self.unit
        if not 1.5 <= time < min(self.boundary, self.duration - 1.4):
            return
        lane = MIRROR[cue.lane] if mirror else cue.lane
        event = {'time': round(time, 6), 'beat': beat, 'kind': cue.kind, 'lane': LANES[lane]}
        if cue.kind == 'target':
            if cue.armored:
                event['enemy_type'] = 'Tough'
            if cue.height:
                event['target_height'] = cue.height
            if cue.distance != 'Middle':
                event['target_distance'] = cue.distance
            if cue.wide:
                event['target_column'] = {'L': -2, 'C': 0, 'R': 2}[lane]
            if cue.approach:
                event['target_motion'] = 'approach'
        self.events.append(event)

    def finish(self):
        # Near an obstacle, leave a clear response window even at phrase boundaries.
        ordered = sorted(self.events, key=lambda event: event['time'])
        occupied = [event['time'] for event in ordered if event['kind'] != 'target']
        return [event for event in ordered if event['kind'] != 'target' or
                all(abs(event['time'] - time) >= 0.749 for time in occupied)]


def _derezzed(chart):
    # This particular recording opens on the pulsing drums, then removes the
    # kick for ~22 s before the full-band entrance. Give each statement its own shape.
    chart.phrase(2.17, (
        shot(0, 'C', distance='Far'), shot(2, 'L'), shot(4, 'R'),
        shot(8, 'L', distance='Near'), shot(8, 'R', distance='Near'),
        shot(12, 'R'), shot(13, 'C'), shot(14, 'L'), shot(16, 'C', armored=True),
    ))
    # 11.17–33.17: isolated synth answers, then an audible acceleration from
    # whole bars to quarter notes. The first 5 s of the break have no new cue.
    chart.phrase(16.17, (
        shot(0, 'L', distance='Far'), shot(8, 'R', distance='Far'),
        step(12, 'L'), shot(16, 'C'), shot(20, 'L'), shot(24, 'R'),
        shot(26, 'C'), shot(28, 'L'), shot(30, 'R'), shot(31, 'C'),
        shot(32, 'L'), shot(33, 'R'),
    ))

    # Each tuple lands on a distinct attack. Tight adjacent-lane runs use
    # one-hit targets. The short empty bars give the hands time to reset.
    chart.phrase(33.17, (
        shot(0, 'C', armored=True), shot(1, 'L'), shot(2, 'C'), shot(3, 'R'),
        shot(5, 'R'), shot(6, 'C'), shot(6.5, 'L'),
        # The shutter and head-on rider have a bar to themselves.
        shot(13, 'L'), shot(14, 'R'), shot(16, 'C', distance='Near'),
        duck(19), shot(21, 'L'), shot(22, 'C'), shot(23, 'R'),
    ))
    chart.phrase(45.17, (
        shot(0, 'L'), shot(1, 'C'), shot(1.5, 'R'), shot(2, 'C'),
        shot(4, 'R'), shot(5, 'C'), shot(6, 'L'),
        shot(12, 'R', distance='Far', approach=True),
        shot(14, 'C'), shot(16, 'L'), shot(18, 'C'), shot(19, 'R'),
        step(22, 'R'), shot(24, 'R', armored=True),
    ))
    chart.phrase(58.17, (
        shot(0, 'L'), shot(1, 'C'), shot(2, 'L'), shot(2.5, 'C'),
        shot(3, 'R'), shot(4, 'C'), shot(5, 'L'),
        shot(8, 'L', distance='Far'), shot(10, 'R'), shot(12, 'C'),
        step(15, 'L'), shot(18, 'R'), shot(19, 'C'),
    ))
    chart.phrase(71.17, (
        shot(0, 'L'), shot(1, 'C'), shot(2, 'R'), shot(4, 'L'),
        shot(4.5, 'C'), shot(5, 'R'), shot(6, 'C'), shot(8, 'R'),
        shot(9, 'C'), shot(10, 'L'), shot(12, 'C', armored=True),
        shot(14, 'L'), shot(15, 'R'),
    ))

    # The upper synth keeps climbing as the kick thins at 79 s. Clear the road
    # first, answer with two isolated silhouettes, then tighten the pickup.
    chart.phrase(84.17, (
        shot(0, 'R', distance='Far'), shot(6, 'L', distance='Far'),
        shot(11, 'C'), shot(13, 'R'), shot(14, 'C'), shot(15, 'L'),
    ))
    chart.phrase(92.17, (
        shot(0, 'L'), shot(0, 'R'), shot(1, 'L'), shot(2, 'C'),
        shot(3, 'R'), shot(4, 'L'), shot(4.5, 'C'), shot(5, 'R'),
        shot(6, 'C'), shot(8, 'R'), shot(10, 'L'), shot(10, 'R'), shot(11, 'C'),
        shot(12, 'L'), shot(12, 'R'),
        # The carrier ruptures on beat 14. The last three shots resolve in depth.
        shot(16, 'R', distance='Middle'), shot(17, 'L', distance='Near'),
        shot(18, 'C', distance='Near', armored=True),
    ))

    # These notes end the outgoing phrase. Keep late return fire out of the
    # exposed starts of the two breaks and the soundtrack's tail.
    for cue in chart.events:
        if cue['kind'] == 'target' and any(start <= cue['time'] < end for start, end in
                                           ((7.6, 11.2), (75.5, 79.2), (97, 105))):
            cue['target_sequence'] = 'Release'


def _genesis(chart):
    t = chart.track
    # Brass and fragments of the drum loop play over the lobby. Let the last
    # brass tail clear before the broad-band attack on the ballroom entrance.
    chart.boundary = t.pursuit
    chart.timed((
        shot(4.33, 'C', distance='Far'),
        shot(8.965, 'L', wide=True, distance='Far'), shot(11.783, 'R'),
        shot(13.694, 'C', distance='Far'), shot(14.193, 'R'), shot(14.722, 'L', distance='Near'),
        step(16.255, 'L'), shot(18.696, 'R', distance='Near'), shot(20.124, 'R', distance='Far'),
        shot(21.416, 'L'), shot(22.404, 'R'), shot(22.928, 'C'), shot(23.447, 'L'),
        duck(25.746), shot(27.034, 'R'), shot(28.325, 'L', distance='Near'),
        shot(30.461, 'C', distance='Far', armored=True),
        shot(32.023, 'L', wide=True, distance='Far'), shot(32.023, 'R', wide=True, distance='Far'),
    ))

    # Each sixteen-beat passage follows a distinct turn in the arrangement.
    # Fractional pulses retain the syncopated late-sixteenth bass attacks.
    chart.boundary = t.blackout
    ballroom = (
        # Full-spectrum drop, then an answering run across the first catwalk.
        (shot(0, 'L', distance='Far'), shot(0, 'R', distance='Far', approach=True),
         shot(2, 'L', distance='Far'), shot(2, 'R', distance='Far'), shot(3.75, 'R'),
         shot(5.25, 'R'), shot(5.75, 'L', distance='Near'),
         shot(8, 'R', distance='Far'), shot(10, 'C', distance='Far', approach=True),
         shot(11.75, 'L'), shot(12.25, 'C'), shot(13.75, 'C', distance='Near')),
        # Lean off the first kick, then duck the answering beat before raising aim.
        (shot(0, 'L', distance='Far'), step(2, 'R'),
         shot(3.75, 'L', distance='Far'), shot(4.25, 'R', distance='Near'), shot(5.75, 'R'),
         duck(8), shot(10, 'C'), shot(11.75, 'L'), shot(12.25, 'C', distance='Near'),
         shot(13.75, 'R', distance='Far', approach=True)),
        (shot(0, 'R'), shot(2, 'L', distance='Far'), shot(3.75, 'C'),
         shot(4.25, 'L', distance='Far'), shot(5.75, 'R', distance='Near'),
         duck(8), shot(10, 'R'), shot(11.75, 'L', distance='Far'),
         shot(12.25, 'C'), shot(13.75, 'L', distance='Near')),
        # Leave space as the bass drops out, with one exposed strike at 69.32.
        (shot(0, 'L', distance='Far'), shot(2, 'R'), shot(3.75, 'L', distance='Near'),
         shot(4.25, 'C'), shot(5.75, 'R', distance='Far'), shot(11.75, 'R', distance='Far')),
        # Return on the right; 74–75 s tightens from eighths into a stagger.
        (shot(0, 'R', distance='Near'), shot(2, 'C', distance='Far', approach=True), shot(5.25, 'L'),
         shot(5.75, 'C'), shot(7.25, 'R', distance='Near'), shot(8, 'R', distance='Far'),
         duck(10), shot(13.75, 'R', distance='Far'), shot(15.25, 'L', distance='Near')),
        (shot(0, 'C', distance='Far'), shot(2.25, 'L', distance='Far'),
         shot(5.25, 'R', distance='Near'), shot(5.75, 'L', distance='Far'),
         shot(9.5, 'C', distance='Far', approach=True), shot(11.25, 'L'), shot(11.75, 'R', distance='Near'),
         step(14, 'L')),
        # The close pass takes the leading fill. Give it the last word before the catwalk.
        (shot(0, 'R', distance='Far'), shot(2, 'L', distance='Near'),
         shot(8, 'C'), shot(10.25, 'R'), shot(10.75, 'L', distance='Far'),
         shot(11.75, 'R', distance='Near'), shot(12.25, 'L'), shot(13.75, 'C'),
         shot(15.25, 'R', distance='Far')),
        # One bass impact ends the fill at 102.15; the VIP response waits.
        (shot(0, 'L', distance='Far', approach=True), step(2.25, 'L'),
         shot(5.25, 'L', distance='Near'), shot(5.75, 'C'),
         shot(9.5, 'R', distance='Near'), shot(11.75, 'C', distance='Far', armored=True)),
        (shot(3, 'L', distance='Far'), shot(3, 'R', distance='Far'),
         shot(4, 'L', distance='Near'), shot(5.75, 'L', distance='Far'),
         shot(7.75, 'R'), shot(8.25, 'C', distance='Near'),
         shot(10, 'C', distance='Far', approach=True), shot(11.75, 'L'), shot(12.25, 'C', distance='Near'),
         shot(13.75, 'R', distance='Far')),
        (shot(0, 'L', distance='Near'), shot(2, 'R'), shot(3.75, 'L', distance='Far'),
         shot(4.25, 'R'), shot(5.75, 'C'), duck(8),
         shot(11.75, 'L', distance='Near'), shot(12.25, 'C'), shot(14, 'R', distance='Far')),
        # A short answering run under the DJ riser. Let the thinner phrase trail off.
        (shot(2, 'R', distance='Far'), shot(4.25, 'L', distance='Far'),
         shot(5.25, 'R'), shot(5.75, 'L', distance='Near'), shot(7.75, 'L'),
         shot(10, 'C'), step(13.25, 'R')),
        (shot(0, 'L', distance='Near'), shot(2, 'R', distance='Far'),
         shot(4.25, 'C'), shot(5.75, 'R', distance='Far'), shot(7.25, 'L')),
        # The bass returns after a four-second opening. Answer it around the booths.
        (shot(0, 'C', distance='Far'), shot(2, 'R', distance='Near'), shot(3.25, 'L'),
         shot(4, 'R'), duck(6), shot(8, 'C', distance='Far'), shot(9.75, 'L'),
         shot(12, 'C'), shot(13.75, 'R', distance='Far', approach=True), shot(14.25, 'C', distance='Near')),
        # Reverse the lean over the two big stops with single shots in between.
        (step(0, 'L'), shot(2, 'L', distance='Far'), shot(3.25, 'C'), shot(4, 'R'),
         step(6, 'R'), shot(9.75, 'L', distance='Far'),
         shot(11.75, 'L', distance='Near'), shot(11.75, 'R', distance='Far'),
         shot(13.75, 'L'), shot(14.25, 'R', distance='Near')),
        (shot(2, 'L'), shot(3.25, 'R', distance='Far'), shot(4, 'L', distance='Near'),
         duck(6), shot(8, 'L'),
         shot(9.75, 'C', distance='Far', approach=True), shot(12, 'R', distance='Near'),
         shot(13.75, 'L'), shot(14.25, 'R', distance='Far')),
        (step(0, 'L'), shot(2, 'L'), shot(3.25, 'R', distance='Far'),
         shot(4, 'C'), shot(6, 'R', distance='Far'), shot(6.75, 'L', distance='Near'),
         shot(7.25, 'C'), shot(8, 'R'), shot(10, 'L'), shot(13.75, 'C', distance='Far')),
        # Cut across the last lit bay, then expose the service threshold as a pair.
        (shot(0, 'R', distance='Near'), shot(2, 'L', distance='Far'),
         shot(3.25, 'R'), shot(4, 'C'), shot(6, 'L', distance='Near'), shot(6.75, 'R'),
         shot(7.25, 'L'), shot(8, 'R'), step(10, 'R'), shot(14.25, 'C', distance='Far')),
        (shot(0, 'R'), shot(1, 'L', distance='Far'), shot(1, 'R', distance='Far'),
         shot(2, 'L'), shot(2.75, 'C'), shot(3.25, 'R'), shot(4, 'R', distance='Near'),
         duck(6), shot(10, 'R', distance='Far')),
    )
    for index, cues in enumerate(ballroom):
        chart.phrase(t.pursuit + index * 16 * chart.unit, cues, snap=False)

    # In the back hall, a few isolated transients cut through the thin percussion.
    # No cue interrupts the open passage between the lift and the prep line.
    chart.boundary = t.finale
    chart.timed((
        shot(185.883, 'C', distance='Far'), shot(188.686, 'R', distance='Near'),
        shot(194.174, 'L', distance='Near'), shot(196.753, 'R', distance='Far'), duck(198.529),
        shot(202.375, 'C', distance='Far'), shot(203.398, 'R', distance='Near'),
        shot(204.949, 'L'), step(206.735, 'L'), shot(210.581, 'L'),
        shot(211.095, 'R', distance='Near'), shot(213.151, 'C'),
        shot(214.946, 'L', distance='Far'), shot(214.946, 'R', distance='Far'),
    ))

    # The street coda moves off the 117 BPM grid. Use its measured attack
    # times, leaving a gap before the accelerating drum roll in the last run.
    chart.boundary = chart.duration
    chart.timed((
        shot(216.468, 'L', distance='Far', approach=True), shot(216.468, 'R', distance='Far'),
        shot(216.997, 'C', distance='Near'), shot(217.995, 'R'), shot(218.533, 'L'),
        shot(219.047, 'C', distance='Far'), shot(219.556, 'L'), shot(220.075, 'R', distance='Near'),
        shot(221.102, 'L', armored=True), shot(222.125, 'R'), shot(222.639, 'C'),
        shot(222.988, 'L', distance='Far'),
        shot(227.254, 'L'), shot(227.737, 'R'),
        shot(229.688, 'R', distance='Far'), shot(230.541, 'L'),
        # The gate breaks on the exposed snare before the remaining drum roll.
        shot(232.731, 'C'), shot(232.980, 'R'),
        shot(233.220, 'L'), shot(233.469, 'C', distance='Far'),
    ))

    # Finish these cues without return fire over the coming rest, whip, or set piece.
    quiet_spawns = ((30.4, 32.1), (87.9, 89), (100.9, 102.2), (131.8, 132.7),
                    (183.3, 185.9), (196.7, 196.8), (227.2, 233.5))
    for event in chart.events:
        if event['kind'] == 'target' and any(lo <= event['time'] < hi for lo, hi in quiet_spawns):
            event.pop('target_motion', None)
            event['target_sequence'] = 'Release'


def track_draft(name, duration):
    """Build a cinematic draft for the measured recording of the requested track."""
    if name not in TRACKS:
        raise ValueError('Choose derezzed or genesis.')
    track = TRACKS[name]
    if not math.isfinite(duration) or abs(duration - track.duration) > 0.35:
        raise ValueError(f'The {name} chart expects the {track.duration:.2f}-second recording.')
    chart = Chart(track, duration)
    if name == 'derezzed':
        _derezzed(chart)
    else:
        _genesis(chart)
    events = chart.finish()
    boundaries = (0, track.pursuit, track.blackout, track.finale, duration)
    return {
        'bpm': track.bpm, 'duration': duration, 'offset': track.offset,
        'seed': 0, 'profile': 'cinematic', 'density': 1,
        'phases': [{'name': phase, 'start': start, 'end': end}
                   for phase, start, end in zip(PHASES, boundaries, boundaries[1:])],
        'counts': {kind: sum(event['kind'] == kind for event in events) for kind in KINDS},
        'events': events,
    }

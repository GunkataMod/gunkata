"""Grid drift for the hear tools, in the form tools/listen.py takes: ``--drift beat:seconds,beat:seconds``.

Beats count from the grid's offset (beat 0 is the offset), and the seconds are added to the constant grid's time,
linearly interpolated and held beyond the first and last pair: the same as ``Chart(..., drift=...)``."""


def parse_drift(text):
    """'8:0.02,64:0.05' to [(8.0, 0.02), (64.0, 0.05)] (sorted); '' or None to []."""
    out = []
    for pair in (text or '').split(','):
        if not pair.strip():
            continue
        try:
            beat, seconds = pair.split(':')
            out.append((float(beat), float(seconds)))
        except ValueError:
            raise ValueError(f'--drift wants beat:seconds pairs separated by commas, got {pair!r}') from None
    return sorted(out)


def shift(drift, beat):
    """Seconds of correction at a beat index."""
    if not drift:
        return 0.0
    if beat <= drift[0][0]:
        return drift[0][1]
    for (b0, s0), (b1, s1) in zip(drift, drift[1:]):
        if beat <= b1:
            return s0 + (s1 - s0) * (beat - b0) / (b1 - b0) if b1 > b0 else s1
    return drift[-1][1]


def beat_at(t, bpm, offset, drift):
    """The (fractional) beat index at a time: shift() inverted by bisection."""
    beat = (t - offset) * bpm / 60
    if not drift:
        return beat
    lo, hi = beat - 16, beat + 16
    for _ in range(50):
        mid = (lo + hi) / 2
        if offset + mid * 60 / bpm + shift(drift, mid) < t:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

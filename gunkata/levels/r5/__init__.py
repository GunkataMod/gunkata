"""Round-5 trial charts, one module per level: `chart(duration)`. A level plays its own when GUNKATA_<KEY>_CHART=r5."""


def temper_early(chart, cap=0.30):
    """Keep pop-ins that fire a quarter second after appearing (`bsE`) to at most `cap` of the chart's shooters.

    The second pass, told that `bsE` is the built-in charts' usual pop-in, made half of two levels' enemies fire
    early. Measured on the 43 built-in Hard charts: `bsE` is a median 8% of shooters, 34% at the 90th percentile
    (Majesty 33%, Shred 25%). Past that a level stops reading as varied and starts reading as unfair. The excess goes
    back to plain `bs` (fires a second after appearing; it stands in the same place at the same time, so nothing
    about what can be seen changes): Near ones first, then every other one in time order, so no passage loses all
    of its early fire. Returns how many were changed."""
    early, plain = 'BeatSpawn_Stationary_Early', 'BeatSpawn_Stationary'
    shooters = [t for _, row in sorted(chart.rows.items()) for t in row['targets'] if t.get('enemyType') != 'Shield']
    mine = [t for t in shooters if t.get('enemySequence') == early]
    excess = len(mine) - int(cap * len(shooters))
    if excess <= 0:
        return 0
    near = [t for t in mine if t.get('distance') == 'Near']
    rest = [t for t in mine if t.get('distance') != 'Near']
    order = near + rest[1::2] + rest[0::2]
    for t in order[:excess]:
        t['enemySequence'] = plain
    return excess

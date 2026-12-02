"""Hotel After Hours' round-4 chart: the brawler's punches kept, the body locked to the funk backbeat.

`gunkata/scenes.py` selects it (`GENESIS_CHART = 'r4'`); `genesis_chart_r3` there is the chart it replaces, one
line away. It weaves the pilot's dodge craft (gunkata/levels/genesis_pilot_chart.py) with the round-3 chart's punch
runs instead of trading one for the other (docs/patterns.md, "What the tens do"):

- every punch run of round 3 is kept (the drop, the stomp build, the fill brawl, the build's strikes on the kicks,
  the drop's return, the riser, the Toughs answered by strikes, the four kicks into the impact, the garage);
  only Fists' closing bar gives its four strikes to the corridor's figure;
- a lean on a snare carries a guard on the side the body goes to (`|L&s+`): lean and punch on one beat, the hotel's
  own two-at-once move, and leans lead into the strike runs (dodge, then punch);
- the shooting passages take the pilot's backbeat body: a lean on the snares (beats 2 and 4) carrying a Near target,
  a shot across the body on the kick after it (a runner), a lean held over pillars, a lean with a duck to close
  a passage, Toughs dead ahead beside an outer pillar, and the slalom's chains with a centre pillar;
- the corridor's one-bar cell plays three bars running, and its figure comes back in Fists.

Every staging hook the hotel's world reads from the chart is kept (the third guest-room door opens two beats
earlier, on the cell's kick): the lifts, doors, skylights, side
doors, the wreck crew, the stunts, the trolley and the chandelier, the duck at the blast and the clap guard after it.
"""


def genesis_chart_r4(duration):
    from .scenes import _HotelChart, GENESIS_DRIFT, GENESIS_DROP, GENESIS_CHANDELIER, GENESIS_BLAST
    c = _HotelChart(117, 0.230, duration, drift=GENESIS_DRIFT, side_entry=False)

    def m(beat):
        return GENESIS_DROP + beat

    def staged(beat, tokens, **options):
        """A phrase whose enemies stand exactly where the world stages them (no crowd offset)."""
        c.keep_grid = True
        try:
            c.phrase(beat, tokens, **options)
        finally:
            c.keep_grid = False

    def run(start, rows):
        for index, row in enumerate(rows):
            phrase, step, flip = (row, 1, False) if isinstance(row, str) else row
            c.phrase(m(start + index * 8), phrase, step=step, mirror=flip)

    c.lifts, c.skylights, c.doors = [], [], []

    def lift(beat, side, kind='n'):
        """Someone steps out of a lift in the side wall: written on the beat to shoot them."""
        c.keep_grid = True
        c.foe(beat, 2 * side, 0, kind, 'M', 'bs')
        c.keep_grid = False
        seconds = c.time(beat - c.pop_lead)
        c.lifts.append((seconds, side, seconds * 3 + 12))

    from .hotel_stunts import bike_stop, guest_doors

    rooms = guest_doors(c.time, GENESIS_DROP)

    def door(beat, side, ahead=10.0):
        """Somebody steps out of a guest-room door as it is flung open: written on the beat to shoot them."""
        seconds = c.time(beat - c.pop_lead)
        z = min(rooms, key=lambda room: abs(room - c.time(beat) * 3 - ahead))
        c.foe(beat, side, 0, 'n', 'M', 'bs', dx=side * 1.35, dz=z - (seconds * 3 + 12))
        c.doors.append((seconds, side, z))

    def skylight(beat, tokens='n-1:drop&n+1:drop'):
        """A roof light bursts and they drop through it, landing a beat before this one."""
        staged(beat, tokens)
        seconds = c.time(beat - c.pop_lead) - .28
        c.skylights.append((seconds, c.time(beat - c.pop_lead) * 3 + 12))

    c.service_doors = []

    def service_door(beat, side, kind='t', ahead=4.5):
        """Somebody comes out of a steel door in the service corridor wall, `ahead` metres off on the beat."""
        seconds = c.time(beat - c.pop_lead)
        z = c.time(beat) * 3 + ahead
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * 1.25, dz=z - (seconds * 3 + 12))
        c.service_doors.append((seconds, side, z))

    c.side_doors = []

    def side_door(beat, side, kind='n'):
        """Somebody runs out of a doorway in the side wall to column `side` (±1), arriving on the beat."""
        c.keep_grid = True
        c.foe(beat, side, 0, kind, 'M', None, yaw=90 if side < 0 else 270)
        c.keep_grid = False
        c.side_doors.append((c.time(beat) - 1.25, side, c.time(beat) * 3 + 12))

    # The lobby. Brass alone, no drums at all: a figure on a balcony for each phrase, pairs on the floor, a heavy.
    # Then footwork through the last brass line, closing on a lean with a duck, and eight beats of nothing.
    c.section('Lobby', 0)
    c.phrase(8, 'nF0^ . . . . . . . n-1^ . . . nF+1^ . . . t0 . n-2^ . . . n-2 . n-1^ . n+1^ . - . . .')
    bike_stops = c.time(14 - c.pop_lead)
    _, x, z = bike_stop(c.time, GENESIS_DROP, bike_stops)
    c.foe(14, 1, 0, 'n', 'M', 'bs', dx=x - 3, dz=z - (bike_stops * 3 + 12))
    lift(28, 1)
    c.phrase(40, 'c0 n-1 . . . . . . n-2^ . n+2^ . t+1 . . . n-1&n+1 . . .')
    c.rising(60, 'Sidestep', x=-.375)
    c.phrase(62, '|R . |L . |R&_ .')

    # From the drop on the funk kit plays K . S . K . S . (score bar 19 on), so the body's beat is the snare,
    # m(odd). A pillar on a snare either carries a guard on the side the body goes to (lean and punch at once)
    # or a target on that side; a guard never comes in the 1.9 s before a pillar on its own half (it would run
    # through it), so a lean-punch keeps the body on its side for the next bar. A shot across the body is a
    # runner a beat after the lean: a pop-in appears a beat early, and on the lean's beat the pillar hides its
    # side; and nobody is shot just before a pillar on their side, which would hide them half a second later.

    # The ballroom (bars 19-26). The drop lands on the punch: a guard for each hand as the limousine comes
    # through the wall, two centre guards, then the wall (the owner's fix: nothing shootable in the bar before).
    # The second punch, then the body joins the backbeat: a lean on a snare before the floor's wall, and one
    # before the Toughs, the second of them arriving across the body.
    c.section('Ballroom verse', m(0))
    run(0, ('s-&s+ s0 s0 . n-1&t0&n+1 . . .', 'n-2^&t0&n+2^ . s-&s+ s0 . . . n+2^',
            '. . . |R n-1&t0&n+1 . n+1^ n0^', 't-1:rfs |R t+1:rfs . cN0 . n+2^ .'))
    side_door(m(7), -1)
    side_door(m(13), 1)
    lift(m(16), 1)
    lift(m(18), -1, 't')

    # Chorus: the van's two shooters on the left, then the stomp build: a lean on the snare into the centre run,
    # a lean into the widening run, both hands in turn to the break. The rope wall on the one kick of the
    # two-bar break, and nothing.
    c.section('Ballroom chorus', m(32))
    run(32, ('n-1 n-2 n-2^ |R s0 s0 s0 s0', '. n+2 n+2^ |L s0 s- s+ s0', 's- s+ s- s+ . n+1^ n+2^ .'))
    side_door(m(40), 1)
    staged(m(56), 'n-1^&n0^&n+1^')          # the three the ropes drop to, on the gallery over the doors

    # Close quarters (bars 35-42). The corridor's walls are 4.7 m out and its ceiling 4.4 m up: everyone on the
    # floor in columns 0 and 1. A call and response, then the body passage, a one-bar cell three times over
    # (bars 36-38, the middle one mirrored): a lean on the snare with a Near one on the side the body goes to,
    # a shot across the body on the kick after it, a lean back on the next snare and a guest-room door flung
    # open on that side on the kick, the doors on alternate walls. Polish (round 4 review): the cell plays five
    # bars running, exactly, the last mirror pair a repeat of the first (bars 37-40 of the review are 37-38
    # again), and grows into a lean held into a lean with a duck as the breach wall goes, the heavy after it.
    c.section('Close quarters', m(64))
    cell = '. |L&nN+1 nN-1 |R'       # one bar: lean right with its target, across on the kick, lean left
    mirror = '. |R&nN-1 nN+1 |L'
    run(64, ('n-1 tN-1 . . ' + cell, mirror + ' ' + cell, mirror + ' ' + cell,
             '. |R |R |L&- cN0 . n+1 .'))
    for beat, side in ((68, 1), (72, -1), (76, 1), (80, -1)):      # each on the side the body has just leant to
        door(m(beat), side)
    c.phrase(m(84), 'n+1:bs')     # the fourth bar's kick: the open side, before the cell grows

    # Fists (bars 43-50), the loudest groove. A pair and a Tough, then Near Toughs on every beat with a lean on
    # each snare (the one on the kick between across the body), a wall, both hands, the side-blast Tough and a
    # bar of air. Then a lean that punches into the centre run, and the corridor's figure again, a lean on each
    # snare with a shot across the body on the kick after it.
    c.section('Fists', m(96))
    run(96, ('n-1&n+1 . t0 . tN+1 |EL&tN+1 tN-1 |R&tN-1', 'n-1&t0&n+1 tN0 . . s-&s+ . . .',
             't-1 |ER&s- s0 s0 s0 s0 . n+1', '. |L&nN+1 n-1 |R&nN-1:bs n+1 |L . .'))
    skylight(m(127), 'n-1:drop&n0:bs&n+1:drop')

    # The bar (bars 51-66). Bars 51-52 are a breath while the roof light's three are shot. Then the slalom: a
    # lean held over two pillars into a lean with a duck, a centre pillar with a duck (choose your side) into a
    # lean and a lean with a duck, each three dodges a beat apart on the kicks and snares coming back.
    c.section('Bar', m(128))
    # Polish: the roof light's three are shot on m(127); the stomp under bars 52-53 is loud, so a Tough charges in
    # at arm's length on its kick (a pillar here would hide the roof light's three), and then the backbeat lean
    # comes back (the corridor's cell, up on the bar's galleries: one on the lean's open side and one across on
    # the kick; floor pop-ins there stood behind the roof light's wreck and the slalom's bar, and runners would
    # close the slalom's gate; an outer pillar on m(133), where the roof light's centre one stands), leading
    # into the slalom.
    c.phrase(m(128), '. . tN-1 . . |ER&n-1^ n+1^ |L')
    c.phrase(m(137), '|L |L |R&- |C&- |L |R&-')
    # The build (bars 55-58) ramps bar by bar with the drums: a pair up on the galleries with the body on the
    # snares, then twice as many with the floor joining in (the first across the body), then the heavies out of
    # the lifts with the floor on the snares and a strike on the next kick, and both hands on the crash.
    c.phrase(m(144), 'n-2^ |L n+2^ |R')
    c.phrase(m(148), 'n+1 . . . . n-2^ . . n-1 . . . n+2^ . . .', step=.25)
    lift(m(152), -1, 'c')
    lift(m(156), 1, 'c')
    c.phrase(m(153), 'n+1 s0 n-1^ . n-1 s0 s-&s+')
    skylight(m(161), 'n-1:drop&n+1:drop')
    staged(m(163), 't0:drop')
    # The drop's figure comes back escalated: both hands, a step up, centre guards; then a Tough popping up dead
    # ahead beside an outer pillar, and the riser (bars 64-65) closes in: up on the gallery, the floor, a guard
    # on the kick, both hands on the last kick before the drums drop out. Bar 66 is
    # the chandelier's alone: it falls from m(185.9), and nothing stands in the lane in front of it.
    c.phrase(m(164), 'n-1 . s-&s+ s0 s0 . n+1^ . s-&s+ s0 s0 s0 n+1 |EL&tN0:bs . .')
    c.phrase(m(180), 'n+2^ n-1 s0 . s-&s+')

    # The gallery (bars 67-90). Out from under the chandelier a stream of pop-ins, then the music turns in
    # four-bar units (a groove bar, a snare fill, two loud bars) three times. The first unit is the brawl on the
    # fill, a held lean carrying the stair up into a lean-punch; the second the body's (the fill shot on its own
    # notes, a Tough charging dead ahead past an outer pillar, another across the body, a lean held into a lean
    # with a duck, the tank heavy a beat after); the third the Toughs answered by strikes, a lean leading them
    # in. Then the helicopter's passage with its leans, and a strike on each of the four kicks into the impact.
    c.section('Gallery', m(192))
    c.phrase(m(192), 'n-2:bs n-1:bs n0:bs n+1:bs . . . . n+2^ n+1^ n0^ n-1^ n-2 . t+1:walk .', step=.5)
    skylight(m(200))
    c.phrase(m(202), 'n-1:rbs&n0:rbs&n+1:rbs')
    for beat in (205, 205.75, 207):      # the fill: the snare on 2, the dotted one, the snare on 4
        c.shield(m(beat))
    c.phrase(m(208), 's0 s0 s0 s0 n+2^ |EL&n+1^ |EL&n0^ |L&s+ s0 s0 s-&s+ .')      # the old stair as the answer
    c.phrase(m(221), 'n+1 . . n-1 . . . . n-2^&n+2^', step=.25)      # the next fill is shot, on its own notes
    c.phrase(m(224), '. |ER&tN0 n+2 |EL tN-1 |ER |ER |L&-')
    c.phrase(m(232), 'cN0 . n+2^ .')
    skylight(m(236))                    # four beats after the tank heavy
    c.phrase(m(239), 's0')                 # the snare that leads into the Toughs
    # Toughs pop in on the kicks and the strikes answer on the snare and the next kick, on the far side from
    # the Tough just shot; the body leans toward the second before the first answer.
    c.phrase(m(240), 't-1:bs |ER t+1:bs s- s+ . s- s+ t+1:bs s- t-1:bs .')
    c.phrase(m(254), 'nF-1^:stE&nF+1^:stE')
    # The helicopter is the opponent from m(254) to the impact (gunkata/hotel_boss.py): its gun walks a burst
    # along the glass toward the player over m(264)-m(266), and the pillar that follows is on the left, so the
    # lean is away from the fire. The two Toughs of the skylight come down its ropes.
    c.phrase(m(256), '. n-2 n-2^ |R . |L . n-2')
    side_door(m(256), -1)
    side_door(m(260), 1)
    c.phrase(m(264), 'n+2^ . |L . . n-1&n+1 . . n-1 |R&nN-1 n+2 . . . . |R')      # low ceiling: all on the floor
    skylight(m(276), 't-1:drop&t+1:drop')
    c.phrase(m(280), 'cN0 . . . s0 s- s+ s0 n-1&n+1')

    # The service corridors: the breather. The drums are down to single hits and each one is somebody close:
    # a Tough at arm's length, a Tough out of a steel door, both hands on the last. Polish: the backbeat lean at
    # its sparest, one lean a hit: the lean carries the Tough at arm's length on the side the body goes to, and
    # the next leans toward the steel door that opens on that side; then the same mirrored.
    c.section('Service corridors', m(288))
    from .hotel_stunts import wreck_crew

    c.wreck = []      # (seconds each appears, x, z), for the tests and the simulator
    crew = wreck_crew(c.time(m(288)))
    for beat, spot, kind, seq in ((290, 'hatch', 'n', 'bs'), (291, 'roof', 't', 'bs'), (292, 'nose', 'n', 'bs')):
        x, z = crew[spot]
        appears = c.time(m(beat) - c.pop_lead)
        col = round(x / 3)
        c.foe(m(beat), col, 0, kind, 'M', seq, dx=x - col * 3, dz=z - (appears * 3 + 12))
        c.wreck.append((appears, x, z))
    for seconds, token in ((194.18, '|L&tN+1'), (198.53, -1), (202.38, '|R&tN-1'), (206.74, 1), (210.59, 's-&s+')):
        beat = round(c.beat_at(seconds) * 2) / 2
        if isinstance(token, str):
            c.phrase(beat, token)
        else:
            c.phrase(beat, '|R' if token < 0 else '|L')
            service_door(beat, token)
    c.rising(m(GENESIS_CHANDELIER), 'Sidestep')     # comes up inside the fallen chandelier
    c.duck(m(GENESIS_BLAST))
    c.shield(m(GENESIS_BLAST + 1.5), dx=.5)      # the clap that starts the garage's pattern, a bar early

    # The garage: the last brawl. The clap falls every two beats, half a beat late: a guard on each, hands in
    # turn with a centre guard between. A pillar each way on the glitched kicks (the second with a guard: lean
    # and punch), the heavy where the tempo breaks, five guards on the stutter, both hands on the gate crash.
    # Polish: everything from the clap's last on is on the quarter-beat grid, on a drum hit; the two leans are a
    # second apart (the lean-punch on the big kick and snare), and the heavy two beats after it.
    c.section('Garage', m(344))
    c.phrase(m(344), 'n+1')
    for index, dx in enumerate((-.5, 0, .5, 0, -.5, 0, .5, 0)):
        c.shield(m(345.5 + 2 * index), dx=dx)
    c.shield(437.5, dx=.5)
    c.phrase(440.5, '|L')
    c.phrase(442.5, '|R&s--')
    c.phrase(444.5, 'cN0')
    for beat, side in ((446.25, -.5), (447.25, .5), (448.25, 0), (449.0, -.5), (450.25, .5)):
        c.shield(beat, dx=side)
    c.phrase(452.0, 's-&s+')

    # Scenery events (seconds), each in a rest or on an accent. gunkata/hotel_stunts.py builds them.
    c.stunts = {
        'bike': bike_stops,
        'mezzanine': c.time(38),
        'trolley': c.time(60),
        'tank': c.time(m(232)),
        'alarm': (c.time(m(296)), c.time(m(342))),
        'heli_pass': ((c.time(44), -1), (c.time(m(140)), 1)),
        'traffic': ((c.time(m(348)), 1, True), (c.time(m(351)), -1, False), (c.time(m(354)), 1, True),
                    (c.time(m(357)), -1, False), (226.0, 1, True), (229.5, -1, False)),
        'van': c.time(m(32)),
        'ropes': c.time(m(55)),
        'doors': c.time(m(60)),
        'breach': c.time(m(89)),
        'side_blast': (c.time(m(111)), c.time(m(112))),
        'shelf': c.time(m(183)),
        'heli_crash': c.time(m(288)),
        'cart': 200.4,
        'car': 225.05,
    }
    return c

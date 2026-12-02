"""A pilot rechart of `genesis` (Hotel After Hours) by the tens' grammar (docs/patterns.md, "What the tens do").

Built only by `python3 tools/build_pilot.py genesis "local-scenes/Genesis - Hotel After Hours (pilot).zip" ...`, so
the owner can play it straight after the registered level. The registered chart (`gunkata/scenes.py`,
`genesis_chart`) and the level's world are unchanged; this chart keeps every staging hook the hotel reads
(the lifts, doors, skylights, side doors, the wreck crew, the stunts and their times).
"""


def pilot_chart(duration):
    from ..scenes import _HotelChart, GENESIS_DRIFT, GENESIS_DROP, GENESIS_CHANDELIER, GENESIS_BLAST, TRIPLES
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

    from ..hotel_stunts import bike_stop, guest_doors

    rooms = guest_doors(c.time, GENESIS_DROP)

    def door(beat, side, ahead=10.0):
        """Somebody steps out of a guest-room door as it is flung open: written on the beat to shoot them.

        They stand in front of the door on that side nearest to `ahead` metres from the player on
        that beat, and appear a beat earlier, as the lifts' people do.
        """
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
        """Somebody runs out of a doorway in the side wall to column `side` (±1), arriving on the beat.

        The run starts five metres out to that side (x ±8), inside a doorway the world builds there
        (gunkata/hotel_galleries.py), so the jamb hides them until they step out (docs/layout.md, "A").
        """
        c.keep_grid = True
        c.foe(beat, side, 0, kind, 'M', None, yaw=90 if side < 0 else 270)
        c.keep_grid = False
        c.side_doors.append((c.time(beat) - 1.25, side, c.time(beat) * 3 + 12))

    # The lobby. Brass alone, no drums at all: a figure on a balcony for each phrase,
    # pairs on the floor, a heavy. Then footwork through the last brass line, and
    # eight beats of nothing, because the recording goes quiet before the drop.
    c.section('Lobby', 0)
    # The pair before the duck are on balconies: on the floor they would be behind its beam.
    # The first of the floor pair steps out of a lift in the right wall; the second runs in on the left.
    # The Tough is answered from the left balcony on the next brass note, so the phrase before the duck is shooting alone.
    c.phrase(8, 'nF0^ . . . . . . . n-1^ . . . nF+1^ . . . t0 . n-2^ . . . n-2 . n-1^ . n+1^ . - . . .')
    # A motorbike comes in through a window on the right in that first rest and skids to a stop. Its
    # rider gets off: he appears where the bike stops, a beat before the brass note he is shot on.
    bike_stops = c.time(14 - c.pop_lead)
    _, x, z = bike_stop(c.time, GENESIS_DROP, bike_stops)
    c.foe(14, 1, 0, 'n', 'M', 'bs', dx=x - 3, dz=z - (bike_stops * 3 + 12))
    lift(28, 1)
    # The heavy has a neighbour on the kick a beat later, not three silent beats (patterns.md, "Feel").
    c.phrase(40, 'c0 n-1 . . . . . . n-2^ . n+2^ . t+1 . . . n-1&n+1 . . .')
    # The first pillar of the footwork is a luggage trolley shoved down the carpet: it comes up inside it.
    c.rising(60, 'Sidestep', x=-.375)
    c.phrase(62, '|R . |L . |R&_ .')

    # From the drop on (docs/patterns.md, "What the tens do"): the brawler's level keeps its punches, but
    # rationed (0.4 a bar) into cells on the drums, and the body joins the music. The funk kit plays
    # K . S . K . S . from the drop (score bar 19) to the chandelier, so the body's cell is a lean on each
    # snare (beats 2 and 4 of the bar: m(odd)), alternating sides two beats apart, carrying a Near enemy
    # (on the side the body goes to, or dead ahead beside an outer pillar), a shot across the body on the
    # kick between once it has grown, and a pillar with a shallow bar (lean and duck at once) to close a
    # passage, the Near one up a beat after it. The cell comes back each time the loop does: close
    # quarters, Fists, the bar's groove, the gallery's loud bars. Strikes: the drop's punch and its
    # return, the stomp build, the fill, the four kicks into the impact and the garage.
    # Score bar b is m(4 * (b - 19)); the music's repeats are in ~/.gunkata/tmp/round4/pack/structure.
    body = '. |L&nN+1 . |R&nN-1'          # one bar: lean right, lean left, each with its target
    cross = '. |L&nN+1 n-1 |R&nN-1'       # grown: a shot on the kick between, on the side the body left

    # The ballroom (bars 19-26). The drop lands on the punch (a guard for each hand as the limousine comes
    # through the wall, two centre guards), then the wall. The riff the lobby taught comes back dry, a
    # lean on a snare in each bar, the side door's runner arriving across the body on the first.
    c.section('Ballroom verse', m(0))
    run(0, ('s-&s+ s0 s0 . n-1&t0&n+1 . . .', 'n-2^&t0&n+2^ . . . . |FR . n+2^',
            '. . . |R n-1&t0&n+1 . n+1^ n0^', 't-1:rfs . t+1:rfs . cN0 . n+2^ .'))
    side_door(m(7), -1)
    side_door(m(13), 1)
    lift(m(16), 1)
    lift(m(18), -1, 't')

    # Chorus: the van's two shooters on the left, then the stomp build, rationed: a guard on each snare,
    # the mirrored sweep, a lean on the last snare, a guard on every beat (lean, then punch) and the
    # hand-off up and out on the side of the last. The rope wall on the one kick of the break.
    c.section('Ballroom chorus', m(32))
    run(32, ('n-1 n-2 n-2^ . . s- . s+', '. n+2 n+2^ . . . . |R', 's- s+ s- s+ . n+1^ n+2^ .'))
    side_door(m(40), 1)
    staged(m(56), 'n-1^&n0^&n+1^')          # the three the ropes drop to, on the gallery over the doors

    # Close quarters (bars 35-42). The corridor's walls are 4.7 m out and its ceiling 4.4 m up, so
    # everyone is on the floor in columns 0 and 1. A call and response, then the body passage the
    # rechart exists for: a lean on every snare for four bars, most with a Near enemy on the side the
    # body goes to, then the lean held over a pillar on every beat while a guest-room door is flung open
    # on the open side, the cell grown with a shot across on the kick, and a lean held into a lean with a
    # duck as the breach wall goes, the heavy a beat after it.
    c.section('Close quarters', m(64))
    run(64, ('n-1 tN-1 . . . |L nN+1 .', body + ' . |L&nN+1 |L |L', '|R |R&nN-1 |R |R . |L&nN+1 nN-1 |R&nN-1',
             '. |R |R |L&- cN0 . n+1 .'))
    door(m(68), 1)
    door(m(72), -1)
    door(m(78), 1)
    door(m(82), -1, 6.0)      # the nearer door: the far one is beyond the duck bar

    # Fists (bars 43-50), the loudest groove. A pair and a Tough, Near Toughs on every beat, a wall, both
    # hands, the side-blast Tough and a bar of air. Then the cell again, grown: a shot across the body on
    # each kick after a lean.
    c.section('Fists', m(96))
    run(96, ('n-1&n+1 . t0 . tN-1 tN+1 tN-1 tN+1', 'n-1&t0&n+1 tN0 . . s-&s+ . . .',
             't-1 . . . . . . n+1', cross + ' n+1 |L . .'))
    # The wall that closes Fists comes down through a roof light just inside the bar, seen from the corridor.
    # The middle one stands under the light as the other two land: a drop there would fall through the glass.
    skylight(m(127), 'n-1:drop&n0:bs&n+1:drop')

    # The bar (bars 51-66). Bars 51-52 are a breath while the roof light's three are shot. Then the
    # slalom: a lean held over two pillars into a lean with a duck, a centre pillar with a duck (choose
    # your side) into a lean and a lean with a duck, each three dodges a beat apart. The build: leans on
    # the snares with a shot across between, the stream, the heavies out of the lifts with the floor
    # between, both hands on the crash. The groove's return takes three through the roof light; the
    # drop's punch comes back, then the cell with Toughs popping up dead ahead beside outer pillars and a
    # shot across on the kick, a lean with a duck and the Near one after it, the riser, a guard on the
    # last kick before the drums drop out.
    c.section('Bar', m(128))
    c.phrase(m(137), '|L |L |R&- . |C&- |L |R&-')
    c.phrase(m(144), '. |L n-1 |R&n-2^')
    c.phrase(m(148), 'n-1 . . . . n+2^ . . n+1 . . . n-2^ . . .', step=.25)
    lift(m(152), -1, 'c')
    lift(m(156), 1, 'c')
    c.phrase(m(153), 'n+1 . n-1^ . n-1 . s-&s+')
    skylight(m(161), 'n-1:drop&n+1:drop')
    staged(m(163), 't0:drop')
    c.phrase(m(164), 'n-1 . s-&s+ s0 s0 . n+1^ . . |EL&tN0:bs n-2 |ER&tN0:bs . |EL . |R&- nN0 n+2^ . . s0')
    # Bar 66 is the chandelier's alone: it falls from m(185.9), and nothing stands in the lane in front of it.

    # The gallery (bars 67-90). Out from under the chandelier a stream of pop-ins, then the music turns
    # in four-bar units: a groove bar, a snare fill, two loud bars. The side doors with a lean on the
    # snare before each, the helicopter's lean, the cell's last statement, a lean before the heavy, and a
    # strike on each of the four kicks into the impact.
    c.section('Gallery', m(192))
    c.phrase(m(192), 'n-2:bs n-1:bs n0:bs n+1:bs . . . . n+2^ n+1^ n0^ n-1^ n-2 . t+1:walk .', step=.5)
    skylight(m(200))
    c.phrase(m(202), 'n-1:rbs&n0:rbs&n+1:rbs')
    for beat in (205, 205.75, 207):      # the fill: the snare on 2, the dotted one, the snare on 4
        c.shield(m(beat))
    # The gallery's four-bar unit comes round three times (bars 69-72, 73-76, 77-80), so its figure does
    # too, on the same sixteenths each time: shots on the kicks, the fill's own rhythm, then a move on each
    # snare of the loud bars and a shot on the kick between. The first time the fill is punched and the aim
    # walks left to right through the loud bars (it learns the rhythm the body takes next); the second the
    # fill is shot and the body takes the snares, Toughs popping up dead ahead beside outer pillars, a lean
    # held into a lean with a duck, the tank heavy a beat after it; the third the cell at full size with a
    # shot across the body on the kick, the Near one up after the duck. The side doors, the helicopter's
    # passage and the cell's last statement keep the same sixteenths as the bars four before them.
    c.phrase(m(208), '. n-1^ n-1 n0^ . n+1 n0 n+1')
    c.phrase(m(216), 'n-1&t0&n+1 . n-2^&n+2^ .')
    c.phrase(m(221), 'n+1 . . n-1 . . . . n-2^&n+2^', step=.25)      # the next fill is shot, on the fill's own notes
    c.phrase(m(224), '. |ER&tN0:bs n+2 |EL&tN0:bs . |ER |ER |L&-')
    c.phrase(m(232), 'cN0 . n+2^ .')
    skylight(m(236))                    # four beats after the tank heavy
    c.phrase(m(237), 'n+1 . . n-1 . . . . n0^', step=.25)      # the fill shot again under the skylight's pair
    c.phrase(m(240), '. |ER&tN-1:bs n+2 |L&tN+1 . |R |R |L&- nN+1 . n-1')
    c.phrase(m(254), 'nF-1^:stE&nF+1^:stE')
    # The helicopter is the opponent from m(254) to the impact (gunkata/hotel_boss.py): its gun walks a
    # burst along the glass toward the player over m(264)-m(266), and the pillar that follows is on the
    # left, so the lean is away from the fire. The two Toughs of the skylight come down its ropes.
    c.phrase(m(256), '. n-2 n-2^ |R . |L&n+2 n+2^ n-2')
    side_door(m(256), -1)
    side_door(m(260), 1)
    c.phrase(m(264), 'n+2^ . |L . . n-1&n+1 . . n-1 |R&nN-1 n+2 . . . . |R')      # low ceiling here: everyone on the floor
    skylight(m(276), 't-1:drop&t+1:drop')
    c.phrase(m(280), 'cN0 . . . s0 s- s+ s0 n-1&n+1')

    # The service corridors: the breather. The drums are down to single hits and each one is
    # somebody close: a Tough at arm's length, a Tough out of a steel door, both hands on the last.
    c.section('Service corridors', m(288))
    # The helicopter has come through the glass on the impact and its crew get out: one under the side
    # hatch as it is flung open, one out of the cabin door, one round the nose. The recording is silent
    # here (the next drum is seven seconds on, by when the wreck is behind the player), so they are on
    # the three beats after the wreck comes to rest, while it is still ahead, nearer the lane each time.
    from ..hotel_stunts import wreck_crew

    c.wreck = []      # (seconds each appears, x, z), for the tests and the simulator
    crew = wreck_crew(c.time(m(288)))
    for beat, spot, kind, seq in ((290, 'hatch', 'n', 'bs'), (291, 'roof', 't', 'bs'), (292, 'nose', 'n', 'bs')):
        x, z = crew[spot]
        appears = c.time(m(beat) - c.pop_lead)
        col = round(x / 3)
        c.foe(m(beat), col, 0, kind, 'M', seq, dx=x - col * 3, dz=z - (appears * 3 + 12))
        c.wreck.append((appears, x, z))
    # The two Toughs come out of steel doors in the corridor walls as they are flung open.
    for seconds, token in ((194.18, 'tN0'), (198.53, -1), (202.38, 'tN0'), (206.74, 1), (210.59, 's-&s+')):
        beat = round(c.beat_at(seconds) * 2) / 2
        if isinstance(token, str):
            c.phrase(beat, token)
        else:
            service_door(beat, token)
    c.rising(m(GENESIS_CHANDELIER), 'Sidestep')     # comes up inside the fallen chandelier
    c.duck(m(GENESIS_BLAST))
    c.shield(m(GENESIS_BLAST + 1.5), dx=.5)      # the clap that starts the garage's pattern, a bar early

    # The garage: the last brawl. The clap falls every two beats, half a beat late (345.5, 347.5 ...):
    # a guard on each, hands in turn with a centre guard between. The glitched kick roll takes one
    # strikes, the tempo breaks up on a heavy, five guards on the stutter, both hands on the gate crash.
    c.section('Garage', m(344))
    c.phrase(m(344), 'n+1')
    for index, dx in enumerate((-.5, 0, .5, 0, -.5, 0, .5, 0)):
        c.shield(m(345.5 + 2 * index), dx=dx)
    c.shield(c.beat_at(224.60), dx=.5)
    # The loudest bars: a pillar each way on the glitched kicks (each on the half of the lane the last
    # guard was not, or two seconds after it), the heavy where the tempo breaks, then the stutter.
    c.phrase(c.beat_at(226.22), '|L')
    c.phrase(c.beat_at(226.86), '|R&s--')
    c.phrase(c.beat_at(227.255), 'cN0')
    # The stutter's own beats: five of its kicks, the first a second and a half after the heavy.
    for seconds, side in ((228.78, .5), (229.21, -.5), (230.18, .5), (230.58, 0), (231.16, -.5)):
        c.shield(c.beat_at(seconds), dx=side)
    c.phrase(c.beat_at(232.10), 's-&s+')

    # Scenery events (seconds), each in a rest or on an accent. gunkata/hotel_stunts.py builds them.
    c.stunts = {
        'bike': bike_stops,                 # the second it stops; through a lobby window in the first rest, 0.64 s before
        'mezzanine': c.time(38),            # the rest between the lobby's duck and its heavy
        'trolley': c.time(60),              # the first step of the footwork
        'tank': c.time(m(232)),             # the gallery heavy's downbeat: the aquarium beside it bursts
        'alarm': (c.time(m(296)), c.time(m(342))),      # the alarm lamps, from the two silent bars to the blast
        # After the lobby heavy; through the bar's footwork. Its third visit is the gallery's boss passage.
        'heli_pass': ((c.time(44), -1), (c.time(m(140)), 1)),
        # Cars on the street outside the garage: (seconds alongside, side, True if it overtakes).
        'traffic': ((c.time(m(348)), 1, True), (c.time(m(351)), -1, False), (c.time(m(354)), 1, True),
                    (c.time(m(357)), -1, False), (226.0, 1, True), (229.5, -1, False)),
        'van': c.time(m(32)),               # the chorus downbeat: through the wall where its first two appear
        'ropes': c.time(m(55)),             # the three on the balcony for the one kick of the break
        'doors': c.time(m(60)),             # kicked open in the silence, a bar before close quarters
        'breach': c.time(m(89)),            # the heavy's four beats of air: the wall goes and it comes through
        'side_blast': (c.time(m(111)), c.time(m(112))),     # a rest in Fists: the wall goes beside the Tough due a beat later
        'shelf': c.time(m(183)),            # the rest before the chandelier
        'heli_crash': c.time(m(288)),       # the impact, the biggest hit in the recording
        'cart': 200.4,                      # between two single hits of the breather
        'car': 225.05,                      # where the tempo breaks up, before the heavy
    }
    return c

"""The three song scenes, charted in beats on the game's own grid and sequences.

Each chart is written as repeating eight-beat phrases that follow the
recording's sections, the way the built-in Hard charts are: sweeps that carry
the aim across the body, a body move on the phrase boundary, shield guards
that arrive in whipping range on a downbeat, and room to watch each set piece.
"""
import os
from dataclasses import replace

from .chartkit import Chart, stock_sequences  # noqa: F401

SONGS = {
    'derezzed': ('Derezzed - Grid Pursuit', 'Daft Punk'),
    'genesis': ('Genesis - Hotel After Hours', 'Justice'),
    'emperor': ('For The Emperor - Scrap Basilica', 'Nerdburglars'),
}
# Each level's own version. It is not part of the title: it goes into the share manifest
# (`tools/share_level.py pack --level-version`), so a level keeps its name and its slug when it is revised.
VERSIONS = {'derezzed': '4.0.0', 'genesis': '3.0.1', 'emperor': '3.0.0'}
# Fantasy is the knights, shield maidens and demons, and is known to load in a custom scene on Quest.
ENEMY_SETS = {'derezzed': 'Robots', 'genesis': 'Normal', 'emperor': 'Fantasy'}
# Rocks is the one obstacle set whose pillars and bars can rise at the last moment, which a prop
# the player must dodge needs. Its ordinary obstacles are hidden in shells in the scene's style.
OBSTACLE_SETS = {'derezzed': 'Rocks', 'genesis': 'Rocks'}
SHELL_STYLES = {'derezzed': 'grid', 'genesis': 'hotel'}
# Enemy sets the mod kit adds to the game. A mod-kit build uses them; the stock build keeps the game's own.
MODKIT_ENEMY_SETS = {'emperor': 'Marines', 'derezzed': 'Programs'}
# Asset packs a mod-kit build needs beyond what its enemy set implies (docs/packs.md): a level's own enemies.
# The kit's own packs (Marines, Programs) are found from the enemy set and need no entry.
LEVEL_PACKS = {}
PERCH_STYLES = {'derezzed': 'grid', 'genesis': 'hotel', 'emperor': 'basilica'}
# key -> foothold style or footholds.Footholds (Level.footholds): the build makes what raised enemies stand on,
# opens their paths through repeated scenery and gives them entrances (gunkata/footholds.py, docs/layout.md).
FOOTHOLDS = {}
# Mod-kit builds of the Basilica: invisible obstacles in painted shells, painted perches. The stock
# build keeps the Castle set's own stone and has no shells.
MODKIT_SHELL_STYLES = {'emperor': 'basilica'}
MODKIT_PERCH_STYLES = {'emperor': 'reliquary'}
# The beat index of a bar line in each chart, for Chart.thinned: which cues are downbeats.
DOWNBEATS = {'derezzed': 2, 'genesis': 3, 'emperor': 0}
ENDS = {}                            # key -> seconds where a level ends before its recording does (Level.ends)
# key -> ((check, name pattern, reason), ...): findings of tools/check_world.py a level makes on purpose
# (Level.checks_allow; docs/worlds.md, "Checking the world"). An example level's entry is set below its builder.
WORLD_ALLOW = {}

# The shared vocabulary, each phrase eight beats unless noted. They are shapes the
# built-in charts return to: one thing moves at a time, heavy enemies get air,
# and an idea lasts two to seven bars (docs/charting.md).
VERSE = 'n-2 . t+2:rfs . n-1 . t+1 .'                  # two-beat left/right, the Tough always the answer
RIFF = 'n-1 n+1 n-2 n+2 n-2^ n+2^ . _'               # six shots widening and rising, air, a duck as the full stop
SWEEP_TO_STRIKES = 'n-1 n-2 n-2^ . . s- s+ s-'       # sweep out and up, two beats to recentre, three strikes
KATA = 'n-1 n-2 n-2^ . s- s+ n+1 n+2'                # sweep out and up, two strikes, and the shots step out on the side of the last one
DOUBLE = 's--&s++'                                   # a guard for each hand at once
STRIKE_WALK = 's- . s+ . s- . s+ .'                  # a guard every two beats, alternate hands
BACKBEAT = '. s- . s+ . s- . s+'                     # the same on beats two and four, where the snare is
HALF_TIME = 't-1 . s0 . t+1 . s0 .'                  # a Tough on each downbeat, a strike on each half-time snare
STRIKE_ROLL = 's0 . s0 . s- s+ s- s+'                # every two beats, then every beat: a build
STRIKE_TRIPLES = 's- s+ s- . s+ s- s+ .'             # triples that start on alternate hands; keep them 0.3 s or more apart
STRIKE_SLALOM = '|R&s-- . |L&s++ . |R&s-- . |L&s++ .'   # lean round each pillar into a guard wide on the open side
SLALOM = '|L . |R . |L . - .'                        # footwork only
NEAR_LEANS = 'nN+1&|L . nN-1&|R . nN+1&|L . nN-1&|R .'   # a near enemy on the open side of each pillar: the lean brings the gun onto it
INWARD = 'n-2 n-1 n0 . n+2 n+1 n0 . n-2^ n-1^ n0^ . n+3^ n+2^ n+1^ .'   # four-note sweeps to centre, then the same one row up (step 0.5)
TRIPLES = 'n+1 n+1 . . n0 t-1 . . n0 t0 . . n-1 t+1 . .'         # three on a spot, the Tough third (step 0.5)
RAINBOW = 'n-2 n-2^ n-1^^ n0^^ n+1^^ n+2^ n+2 .'     # one arc over the lane
HIGH_FAR = 'nF-2^ . nF+2^ . nF-1^^ . nF+1^^ .'       # far perches, two beats apart
HEAVY_BREATH = '. . . . cN0 . . .'                   # air, then a heavy on its own

# --------------------------------------------------------------------------
# Derezzed: 120 BPM, first pulse at 0.170 s
# --------------------------------------------------------------------------
# The riff starts on beat 2, and every entry after it (the filter cut at 22, the
# drop at 66, each return of the kick at 82, 102, 118 and 138) falls on beat
# 2 + 4n. Phrases start there. The finale restarts the count on beat 184.
# Which chart the level uses: 'r4' (the round 4 rechart: the light-cycle turn) or 'r3' (the chart before it, kept
# so that one line reverts it).
DEREZZED_CHART = 'r4'


def derezzed_chart(duration, version=None):
    if os.environ.get('GUNKATA_DEREZZED_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_DEREZZED_CHART=r4 builds the one before
        from .levels.r5.derezzed import chart as _r5
        from .levels.r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    version = version or DEREZZED_CHART
    c = Chart(120, 0.170, duration)
    c.pods = []       # (seconds the enemy appears, x, y, z, hover, slant): a pod of light brings each (grid_arrivals)

    def pod(beat, col, row=0, dist='M', hover=0.0, slant=(-.4, .5), runner=False):
        """The enemy written at `beat` in this column comes down in a pod: one that lands and opens
        round a pop-in, or (with `hover`) stops overhead and lets a `:drop` enemy fall out of it.
        A `runner` steps out of a pod that lands where its run starts: five metres out to its own
        side, a second and a quarter before the beat."""
        reach = {'N': 4.0, 'M': 12.0, 'F': 24.0}[dist]
        if runner:
            side = -1 if col < 0 else 1
            c.pods.append((c.time(beat) - 1.25, col * 3.0 + side * 5.0, 0.0, c.time(beat) * 3 + reach, hover, slant))
            return
        pop = c.time(beat - c.pop_lead)
        c.pods.append((pop, col * 3.0, row * 4.0, pop * 3 + reach, hover, slant))

    def crew(beat, ship):
        """One of a landed ship's crew on each wing, for each hand. They appear when it is down, and
        it does not lift again until the player is under it."""
        from .grid_chase import FLYOVERS, LIMBO_CENTER_AHEAD

        wing_z = FLYOVERS[ship][1] * 3 + LIMBO_CENTER_AHEAD - .3
        for side in (-1, 1):
            c.foe(beat, side, 0, 'n', 'M', 'bs', dx=side * .6, dy=2.32,
                  dz=wing_z - (c.time(beat - c.pop_lead) * 3 + 12), perch=False)

    def placed(start, tokens, nudges, step=1.0):
        """A phrase whose enemies stand off their grid points like a crowd, not a chessboard: `nudges` are
        (dx, dz) metres for the shot enemies in the order they are written (guards and riders are left as
        they are); None leaves one where it is. The world (gunkata/grid_places.py) builds what each raised
        one stands on where it ends up."""
        queue, plain = list(nudges), c.foe

        def foe(beat, col=0, row=0, kind='n', dist='M', seq=None, **kw):
            if kind not in 'sbm' and queue:
                nudge = queue.pop(0)
                if nudge:
                    kw['dx'], kw['dz'] = kw.get('dx', 0.0) + nudge[0], kw.get('dz', 0.0) + nudge[1]
            return plain(beat, col, row, kind, dist, seq, **kw)

        c.foe = foe
        try:
            c.phrase(start, tokens, step)
        finally:
            del c.foe
        if queue:
            raise ValueError(f'{len(queue)} nudges left over at beat {start}')

    def r3():
        """Round 3's chart, kept selectable (DEREZZED_CHART = 'r3')."""
        # Identity: the light-cycle duel, a shooting level at speed. Each passage has one verb. The duel is
        # pairs either side of the lane and call and response (a group on one side answered by the other);
        # the speed is half-beat streams on the arpeggio and a near rush at the loudest bar. Footwork
        # only where the drums are gone (a light-wall corridor), and the punches in three places that
        # grow: four alternating guards on the kick, eight centred ones (backbeat, then every beat), and
        # both hands against the carrier.

        # Beats 2-21. The riff alone. No one to shoot yet: a slalom on the riff's own
        # two-beat pulse, so the body is already moving when the level starts.
        c.section('Launch slalom', 0)
        c.phrase(2, '|R . |L . |R . |L . |R . - . |L . |R . ~ . |R .')      # the last duck is a ribbon of light a skimmer lays across the lane

        # Beats 22-37. The filter closes and the drums are gone. The slalom goes on,
        # now with a squat closing each phrase.
        c.section('Filter slalom', 22)
        c.phrase(22, '|R . |L . |R . _ . |L . |R . |L . - .')

        # Beats 38-53. Still no drums. The first shots, single and answered, the body still moving: a
        # runner each side out of its pod as you lean round a pillar, a far one each side, then raised
        # ones between leans and one up out of a squat.
        c.section('First shots', 38)
        # Each raised one on a floating block of the disc arena (grid_places), staggered in depth.
        placed(38, '|L n-2 |R n+2 . nF+2^ . nF-2^ |R n+1^ |L n-1^ |R - . n+1^',      # a lean round a pillar into each, then up out of a squat
               (None, None, (0, 1.5), (0, -1.0), (0, 1.0), (0, 2.0), (0, -1.0)))
        pod(39, -2, runner=True)                       # the first two enemies of the level step out of pods of light,
        pod(41, 2, runner=True, slant=(.4, .5))        # one each side, eleven metres out

        # Beats 54-65. The build: a lean every two beats, then a squat each, and the
        # bar before the drop holds no one.
        c.section('Build', 54)
        c.phrase(54, '|L . |R . |L . |R . _ . - .')      # leans stay two beats apart: a lean takes that long to undo

        # Beats 66-81. The drop lands on a wall, two close in front of the derez wall as it falls and one over it; the light cycles pass with a
        # rider beside each; pairs either side; then the duel proper: a group on the left climbing a
        # row a step, answered by the same on the right.
        c.section('Arena riff', 66)
        # The arena's tiers carry the pairs, its jump ramps over the lane the ones in the middle columns
        # (grid_places); the runners come out from under the tiers, a little wide of their columns.
        placed(66, 'nN-1&nN+1 . m-:rideBeat m+:rideBeat n-2^&n+2^ . n-1&n+1 . '
                   't-2:rfs n-1^ n-2^^ . t+2:rfs n+1^ n+2^^ .',
               ((-.6, 0), (.6, 1.0), None, (0, 2.0), (-.6, 0), (.6, 0), None, (0, 1.0), (0, -1.0),
                None, (0, 1.5), (0, -1.0)))
        # The Tough of the drop stands on the derez wall's lintel (5.2 m up) as its panels fall away under him.
        from .grid_craft import DEREZ_LINTEL
        c.foe(66, 0, 1, 't', 'M', 'bs', dy=DEREZ_LINTEL - 4.0, dz=c.time(66) * 3 + 7.0 - (c.time(66 - c.pop_lead) * 3 + 12))

        # Beats 82-97. The kick comes back: the same verb, a new figure. A stream of four on the half
        # beat sweeping in from a pad on the left, a climb up the left answered on the right, the stream
        # mirrored, and a near rush.
        # Nothing while the kick is out at 98.
        c.section('Kata', 82)
        # In the End of Line Club (grid_places): the raised ones on its balconies and the DJ's bridge, the
        # pop-ins behind the bar and the stair landing, the runners out of its doors.
        placed(82, 'n-2^ n-1:rss n0:rss t+1:rfs . . . .', ((0, 1.0), (-.5, 0), (.6, 0), None), step=.5)
        placed(86, 'n-1:bs n-2^ n+1 n+2^', ((0, -1.0), (0, 1.5), (.6, 0), (0, -1.0)))  # one row up, not two (a causeway crosses overhead at 47.5 s)
        # The third of the stream is up on the DJ's bridge: one running down the middle of the floor went
        # through the pillars beyond it.
        placed(90, 'n+2^ n+1:bs n0^ t-1:rfs . . . .', ((0, 1.5), (0, 6.0), None, None), step=.5)   # +1 by the stair landing
        # A first near rush to close it: two pop in close, and a Tough runs in from the right-hand door (down
        # the middle it ran through the pillars of the next bar).
        placed(94, 'nN-1:bs nN+1:bs tN+1 .', ((-.4, 0), (.4, 0), (.6, 0)))

        # Beats 102-109. The kick returns after the gunship: the first punches of the level, out of the
        # club's exit gate. A cell on the kick, two beats then one (left, right, then a pair a beat apart and
        # wide: left wide, right wide), a shot on the gatehouse between the second and third, and the
        # hand-off on the side of the last strike. A rival cycle passes on the first.
        c.section('Stutter', 102)
        c.phrase(100, '|L |R')                                      # footwork alone while the kick is out (after the near Tough has passed)
        c.phrase(102, 's- . s+ . s-- s++ . .')
        placed(105, 'n-2^', ((0, -8.0),))               # up on the end of the club's balcony, between the strikes
        placed(109, 'n+2^', ((0, 1.0),))                # the hand-off, on a tower ledge as the viaduct opens

        # Beats 110-125. The viaduct, the loudest bars yet. Pairs high on the pads either side of the
        # landed ships, eight metres up so the hull hides no one, never on the beat the crew's beams
        # strike and nobody while a ship lifts overhead; the ducks under the ships are the only dodges.
        c.section('Viaduct', 110)
        # On the towers' ledges either side (grid_places), eight metres up so the landed ships' hulls hide no
        # one: after the stutter's hand-off, the crew, a pair high, a bar of air while the first ship lifts,
        # the second crew and a pair high again, then nobody while the player is under the second ship.
        # Eight metres up while the ships are down, so no hull hides them.
        placed(110, '. . . . n-2^^&n+2^^ . ~ . . . . . n-2^^&n+2^^ . ~ .', (None, (0, 1.0), None, None))
        crew(113, 0)       # on the wings of the first ship, a second and a half after it sets down
        crew(121, 1)       # and of the second

        # Beats 126-137. Pursuit peak, straight out from under the second ship on the loudest bar of the
        # track: a fan stepping out to the left at half-beat pace, then the near rush, Toughs sprinting in
        # close from either side on every beat once the ship is clear overhead; then a heavy on the one
        # kick left in the gap.
        c.section('Pursuit peak', 126)
        # The Toughs sprint out of the alleys between the towers (grid_places).
        placed(126, 'n0 n-1 n-2^ . tN+1 . tN-1 . tN+1 . tN-1 .',
               ((.5, 0), (-.6, 0), (0, 1.5), (.6, 0), (-.6, 0), (.4, 1.0), (-.4, 1.0)), step=.5)
        c.phrase(134, 'cN0:drop')
        pod(134, 0, dist='N', hover=4.4, slant=(0, 2.0))     # out of a pod that comes in down the road and stops overhead

        # Beats 138-160. The escape lane, the last loud run before the break: the level's punch block,
        # eight centred guards, on the backbeat and then on every beat, while the cycles race past. No
        # obstacle anywhere in it. Then two streams stepping out from the centre, right then left, and
        # the wall on the lift.
        c.section('Escape lane', 138)
        # The guards charge out of a tunnel of light frames (grid_places). A cell: two beats on the backbeat,
        # then every beat, and both hands as the cadence; then the hand-off up on the last frame, a bar of
        # air, and two streams stepping out from the centre, right then left.
        c.phrase(138, '|EL s0 |ER s0 |EL s0 |ER s0 s0 s0 s-&s+ .')     # an outer pillar before each backbeat guard: lean, punch
        placed(150, 'n+2^', ((0, 2.0),))                # on a tower ledge just past the frames
        placed(153, 'n0 n+1 n+2^ n+2^^', ((.5, 0), (.6, 0), (0, 1.0), (0, -.5)), step=.5)
        placed(156, 'n0 n-1 n-2^ n-2^^', ((-.5, -3.0), (-.6, -3.0), (0, -3.0), (0, -4.0)), step=.5)   # short of the relay switch
        c.phrase(160, 'n-1^&n0^&n+1^')                  # appears on the lift deck as it stops (arrivals['lift'])

        # Beats 161-183. No drums: the breather, and the light-wall corridor comes back. A far one and a
        # heavy as the drums stop; then footwork, broken once by the second heavy with its four beats of
        # air: three pillars on the same side, each further in, squeeze you away from them, and the same
        # from the other side, then two leans into the finale. Every pillar while a heavy stands is on
        # the other half of the lane from it, so it is never hidden.
        c.section('Relay break', 161)
        placed(162, 'nF-2^ . c-1:drop . |ER . |FR . |R . c+1:drop . . . |EL . |FL . |L . |R |L', ((0, 1.0), None, None))
        pod(164, -1, hover=4.4, slant=(-.5, .4))       # each heavy falls out of a pod the gunship and the barge leave behind
        pod(172, 1, hover=4.4, slant=(.5, .4))

        # Beats 184-206. The carrier arrives on the biggest hit of the track: both
        # hands, then cycles and riders either side. Each falling fin throws a guard
        # at you with one shot between; a heavy, the lane clear while the carrier
        # breaks apart, and both hands again on the last loud bar, which sends the player into the portal.
        # The one passage that mixes all three.
        c.section('Carrier', 184)
        c.phrase(184, 's-&s+ . m+:rideBeat m-:rideBeat n-2^ n+2^ . |R s+ n+1 |L s- cN0:drop |ER . . '
                      '|L . s-&s+')               # a lean on the last salvo, one round the deck plate, the last guards
        # The last pair, up on the Recognizer (nudged along the lane onto its platform and its cockpit roof:
        # grid_places.recognizer carries them), before the lean: a guard for each hand needs the shots out of the
        # way 0.7 s before it.
        # One on the right of the platform and one in the cockpit window up on top (the plate hides the left then).
        placed(199, 'n+1^&n0^^', ((0, 2.2), (0, 7.0)))
        # The carrier is the opponent, and each thing it does has its answer in the chart (grid_arrivals):
        #   184 it arrives: both hands.          185 its guns range in either side of the lane.
        #   186-187 its cycles and riders.       188-189 two escort pods land on the pads: a shot each.
        #   190 it fires again.                  191-195 a shot-off fin, a guard, a shot; the other fin, a guard.
        #   196 it drops a heavy on the lane.    197 a last salvo (a lean).   198 the hull cracks and a deck plate comes down.
        #   199 one on the Recognizer's platform, one on its roof.   200 lean round the plate.
        #   202 both hands on the downbeat of the last loud bar: the core goes and the Recognizer breaks up.
        # Then nothing to shoot: the ride into the portal (gunkata/grid_portal.py). The grid lines stream up its
        # column from 203, it flares on 204, the white closes round the eye on 205, and on the music's final hit
        # (206) it drains away and the player is standing in a dark arcade to the end of the recording (105.05 s;
        # the recording has two seconds after that hit).
        pod(188, -2, 1, slant=(-.9, 1.2))
        pod(189, 2, 1, slant=(-1.1, 1.2))
        pod(196, 0, dist='N', hover=4.4, slant=(-.5, 2.0))

    def r4():
        """Round 4: the light-cycle turn (docs/patterns.md, "What the tens do"). The identity is still the duel at
        speed, now given a body: the body cuts one way on the snare and the gun draws the light wall back across
        the lane on the arpeggio. A lean on the snare carries an enemy on its open side, then a half-beat stream
        walks across the centre to the pillar's side, the last a beat after the lean, when the pillar has passed
        (a pop-in appears one beat early at 120 BPM). It is taught in the drumless head, full size at the drop,
        as the duel's answer, on the loudest bar and at full size in the tension peak. The body rests where the
        drums are gone and works where they play: every lean in the drum bars is on a kick or a snare."""
        from .grid_craft import DEREZ_LINTEL

        # Bars 1-5, beats 3-19. The riff alone, nobody to shoot: the slalom on the beat-2 snare and the beat-4
        # kick, a lean with a shallow duck on 13, and the ribbon's duck (18) in a lean-duck-lean chain.
        c.section('Launch slalom', 0)
        c.phrase(3, '|R . |L . |R . |L . |R - |L&- . |R . |L ~ |R')

        # Bars 6-9, beats 22-37. The filter closes and the drums go: one move a bar, on the downbeat, and a
        # lean with a squat to close it. Nobody to shoot.
        c.section('Filter slalom', 22)
        c.phrase(22, '|R . . . |L . . . . . . . |R&_ . . .')

        # Bars 10-13, beats 38-53. Still no drums: the turn taught at quarter-note pace. Each lean carries a
        # near one on its open side and the runner out of its pod comes a beat later on the pillar's side;
        # far ones each side; the raised ones on the disc arena's blocks (grid_places), the same across the body.
        c.section('First shots', 38)
        placed(38, '|L&n+1^ n-2 |R&n-1^ n+2 . nF+2^ . nF-2^ |R n+1^ |L n-1^ . . . n+1^',
               (None, None, None, None, (0, 1.5), (0, -1.0), (0, 1.0), (0, 2.0), (0, -1.0)))
        pod(39, -2, runner=True)                       # the first two runners step out of pods of light,
        pod(41, 2, runner=True, slant=(.4, .5))        # one each side, eleven metres out

        # Bars 14-16, beats 54-65. The build: the squeeze (three pillars on one side, each further in, a beat
        # apart), a lean with a shallow duck on the last bar's downbeat, then air into the drop.
        c.section('Build', 54)
        c.phrase(58, '|ER |FR |R . |L&- . . .')

        # Bars 17-20, beats 66-81. The drop lands on the derez wall (two close, a Tough on its lintel), the cycles
        # pass with their riders; then the turn at full size, twice, on the snares of bars 18 and 19, the second
        # ending on a centre and outer pillar; the across shot of bar 20, then air into the kick's return. The
        # stream's middle is n+1, not n0: a col-0 enemy cued in the four seconds before the centre pillar
        # stands behind it.
        c.section('Arena riff', 66)
        # Polish (round 4 review): the drop is the turn itself, not a wall. One close on the downbeat with the Tough
        # on the lintel, then the lean on the snare carrying one on its open side, the next half a beat on, and the
        # light cycle's rider on the pillar's side a beat after the lean. The second turn of bar 19 crosses to the
        # pillar's side in two shots.
        placed(66, 'nN+1 . |L&n+2 n+1 m-:rideBeat . m+:rideBeat', ((.3, -1.5), (.6, 0), (.6, 0)), step=.5)
        c.foe(66, 0, 1, 't', 'M', 'bs', dy=DEREZ_LINTEL - 4.0, dz=c.time(66) * 3 + 7.0 - (c.time(66 - c.pop_lead) * 3 + 12))
        placed(70, 'n+1 . |L&n+2^ n+1^ n-1 . |R . n+1 . |L&n+2^ . n-1 n-2 . .',
               ((.5, 0), None, (0, -3.0), (-.6, 0), (.5, 0), (0, 3.0), (-.6, 0), (0, 2.0)), step=.5)
        placed(78, '|C&|ER n+1', ((.4, 0),))

        # Bars 21-24, beats 82-97. The duel: the two four-shot streams are the call, and each is answered on the
        # bar's last beat (the snare in bars 22-24) by a lean carrying the one on its open side; the next
        # downbeat's shot is across the body. In the End of Line Club (grid_places): balconies, the DJ's bridge,
        # the bar and the landing; one row up, not two (a causeway crosses overhead at 47.5 s).
        c.section('Kata', 82)
        # Polish: bars 21-24 are one drum bar four times, so the duel is one cell stated four times, mirrored each
        # bar: the turn on the bar's last beat (the beat-4 snare), the stream walking across to the pillar's side on
        # the next downbeat and a near Tough charging in on its half beat. The fourth grows into the bar the kick is
        # out: the one the lean carries is a Tough too.
        placed(82, 'n-1:rss t+1:rss', ((-.5, 0), (.5, 0)), step=.5)
        for lean, cell, nudges in ((85, '|L&n+2^ n+1:rss n-1:bs tN-1:rfs', ((0, 1.0), (.5, 0), (0, -1.0), (-.4, 0))),
                                   (89, '|R&n-2^ n-1:bs n+1:bs tN+1:rfs', ((0, 1.0), (0, -1.0), (.3, 6.0), (.4, 0))),
                                   (93, '|L&n+2^ n+1:bs n-1:bs tN-1:bs', ((0, 1.5), (.3, 6.0), (-.5, 3.0), (-.4, 0))),
                                   (97, '|R&t-2^ n-1:bs n+1:bs tN+1:bs', ((0, 1.0), (-.5, 3.0), (.6, 0), (.4, 0)))):
            placed(lean, cell, nudges, step=.5)

        # Bar 25, beats 98-101: the kick is out (the gunship). Footwork alone, no duck.
        # Bars 26-27, beats 102-109: the stutter, the first punches, out of the club's exit gate (kept as it was).
        c.section('Stutter', 102)
        c.phrase(100, '|L |R')
        c.phrase(102, 's- . s+ . s-- s++ . .')
        placed(105, 'n-2^', ((0, -8.0),))
        placed(109, 'n+2^', ((0, 1.0),))

        # Bars 28-31, beats 110-125. The viaduct: a lean on the snare before each ship's duck (polish: the first
        # ship's too, on bar 29's snare), and a centre and outer pillar on the loudest bars' opening snare; the
        # crews on the wings, the pairs eight metres up.
        c.section('Viaduct', 110)
        placed(110, '. |L . . n-2^^&n+2^^ |R ~ . |C&|ER . . . n-2^^&n+2^^ |L ~ |R', (None, (0, 1.0), None, None))
        crew(113, 0)
        crew(121, 1)

        # Bars 32-34, beats 126-137. Pursuit peak on the loudest bar: the fan's last one carried by a lean on the
        # first snare, the near Tough rush, the second on the open side of an outer pillar on the second snare;
        # then the heavy on the one kick left in the gap, and the half-valley's air.
        c.section('Pursuit peak', 126)
        # Polish: the turn the right way round on the second snare (the lean carries the one on the body's side, the
        # stream walks to the pillar's side, a near Tough across the body a beat on), a near Tough on the last snare, the heavy on the one kick
        # of the half-valley, then a whole bar of air.
        placed(126, '. . |R&n-2^ n-1 tN+1 . tN-1',
               ((0, 1.5), (-.6, 0), (.6, 0), (-.4, 1.0)), step=.5)
        c.phrase(130, 'cN0:drop')
        pod(130, 0, dist='N', hover=4.4, slant=(0, 2.0))

        # Bars 35-40, beats 138-160. The escape lane: the lean-punch cell (an outer pillar before each centred
        # backbeat guard), the hand-off up on the last frame, then the turn at full size on the two streams of
        # the tension peak, each starting on a lean and walking across the body; the wall on the lift.
        c.section('Escape lane', 138)
        # Polish: one lean-punch cell a bar (an outer pillar on the kick, centred guards on the next beat and the
        # bar's last), three times, mirrored; the third grows to both hands on the snare.
        c.phrase(138, '|EL s0 . s0 |ER s0 . s0 |EL s0 . s-&s+')
        placed(151, 'n+2^', ((0, .5),))               # the hand-off a beat later than before: both hands are on 149
        placed(153, '|L&n+2^ n+1 n0 n-2^', ((0, 1.0), (.6, 0), (-.6, 0), (0, -.5)), step=.5)
        placed(156, '|R&n-2^ n-1 n0:bs n+2^', ((0, -3.0), (-.6, -3.0), (-.5, -3.0), (0, -4.0)), step=.5)
        c.phrase(160, 'n-1^&n0^&n+1^')

        # Bars 41-46, beats 161-183. No drums: the break. A far one and a heavy as the drums stop; the two
        # squeezes, each carrying one up on the data trench's rim on its open side; the second heavy and its
        # air; one lean with a shallow duck, then air before the carrier. Every pillar while a heavy stands is on
        # the other half of the lane from it.
        c.section('Relay break', 161)
        placed(162, 'nF-2^ . c-1:drop . |ER&nF-2^ . . . |R&n-2^ . c+1:drop . . . |EL&n+2^ . . . |L . |L&- .',
               ((0, 1.0), None, None, None, None, (0, -1.5)))
        pod(164, -1, hover=4.4, slant=(-.5, .4))
        pod(172, 1, hover=4.4, slant=(.5, .4))

        # Beats 184-206. The carrier (kept as it was): the opponent's script and the lean-then-punch across the
        # body (191 |R then 192 s+, 194 |L then 195 s-).
        c.section('Carrier', 184)
        c.phrase(184, 's-&s+ . m+:rideBeat m-:rideBeat n-2^ n+2^ . |R s+ n+1 |L s- cN0:drop |ER . . '
                      '|L . s-&s+')
        placed(199, 'n+1^&n0^^', ((0, 2.2), (0, 7.0)))
        pod(188, -2, 1, slant=(-.9, 1.2))
        pod(189, 2, 1, slant=(-1.1, 1.2))
        pod(196, 0, dist='N', hover=4.4, slant=(-.5, 2.0))

    {'r3': r3, 'r4': r4}[version]()

    # Enemy craft and set pieces (seconds), in rests and on the returns of the kick. gunkata/grid_craft.py builds them.
    at = c.time
    c.stunts = {
        'drones': ((at(8), 1), (at(170), -1)),           # over the opening slalom; through the break
        'ribbon': at(18),                                # the slalom's full stop
        'sentinels': ((at(30), 1), (at(150), -1)),       # standing watch over the filter slalom and the escape lane
        'barges': ((at(56), -1), (at(174), 1)),          # alongside through the build and the break
        'derez': at(66),                                 # the wall across the road goes as the drop lands
        'gunships': ((at(98), 1), (at(164), -1)),        # the bar the kick is out; the start of the break
    }
    # Arrivals and the carrier's fire (gunkata/grid_arrivals.py).
    c.arrivals = {
        'pods': c.pods,
        'lift': at(159),                                 # the deck under the wall that closes the escape lane
        # The carrier's guns, on the rests: (impact, side, metres ahead of the player).
        'bolts': ((at(185), -1, 10), (at(185.5), 1, 11), (at(190), 1, 9), (at(190.5), -1, 10),
                  (at(197), -1, 9), (at(197.5), 1, 10)),
        'core': at(202),                                 # the last strike
    }
    from .grid_portal import finale_times
    c.finale = finale_times(at)                          # the ride into the portal (gunkata/grid_portal.py)
    # Light cycles race past each time the kick comes back in: a pair on the drop, rivals at the peak and
    # the finale. (seconds level with the player, lane x, rival). Each trails a wall of light thirty
    # metres long, and a wall is solid: its lane is a metre outside column 2, where people stand, and
    # any runner whose way in from the side would cross one comes straight down its column instead.
    c.cycle_passes = [(at(68), -7.0, False), (at(69), 7.0, False), (at(102), 7.0, True), (at(119), -7.0, True),
                      (at(121), 7.0, True), (at(140), -7.0, False), (at(141), 7.0, False), (at(186), 10.0, True),
                      (at(187), -10.0, True)]     # the rivals of the finale run outside the portal pylons and the Recognizer's legs
    from .grid_setpieces import straighten
    from .sequences import used

    data = c.beat_data()
    c.straightened = straighten(data, used(stock_sequences(), {t['enemySequence'] for row in data for t in row['targets']}),
                                c.cycle_passes)
    # Life in the middle distance (gunkata/grid_life.py): never in the lane, nothing to answer.
    c.life = {
        'causeways': ((24.0, 1, False), (47.5, -1, True), (76.0, 1, False), (90.5, -1, True)),
        'flights': ((14.0, 1, 13, 22), (37.0, -1, 14, 24), (60.5, 1, 15, 24), (84.0, -1, 13, 22), (97.0, 1, 16, 26)),
        'searchlights': ((36.0, 1), (41.0, 1), (44.5, -1), (48.5, -1)),
    }
    return c


def derezzed_chart_r3(duration):
    return derezzed_chart(duration, 'r3')


def _derezzed(duration, modkit=False):
    from .grid_chase import grid_chase
    from .terrain import street_geometry
    from .track_choreography import track_draft

    old = track_draft('derezzed', duration)
    stage = grid_chase(old, modkit, legacy=False)
    stage = replace(stage, geometry=street_geometry(old, 'derezzed', themed=True))
    chart = derezzed_chart(duration)
    from .grid_craft import GridPalette
    from .grid_places import places

    # The places the route runs through, built round the chart: they carry its raised enemies (moving
    # those spots from chart.perches to chart.on_scenery) and give its runners doors.
    place_models, place_static, place_active, place_events = places(chart, GridPalette(modkit), duration)
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    from .grid_setpieces import light_cycles, wall_crossings
    from .sequences import used

    data = chart.beat_data()
    crossed = wall_crossings(data, used(stock_sequences(), {t['enemySequence'] for row in data for t in row['targets']}),
                             chart.cycle_passes)
    if crossed:
        raise ValueError('Enemies in a light wall:\n  ' + '\n  '.join(crossed))
    models, active, events = light_cycles(chart.cycle_passes, modkit)
    from .grid_craft import grid_craft, recolour

    craft, flying, cues = grid_craft(chart.stunts, modkit)
    models, active, events = models + craft + place_models, active + flying + place_active, events + cues + place_events
    from math import floor

    from . import grid_arrivals as arrivals, grid_life as life, grid_places as gp, grid_portal as portal
    from .grid_craft import GridPalette

    p, static = GridPalette(modkit), list(place_static)
    plan = chart.arrivals
    # Every raised pop-in is written in by a column of light, except the two a pod brings.
    parts = [arrivals.rez_beams(arrivals.spots(chart.beat_data()), p, skip=[(pod[0], pod[1]) for pod in plan['pods']]),
             arrivals.pods(plan['pods'], p),
             arrivals.lift_deck(plan['lift'], plan['lift'] * 3 + 12, p),
             arrivals.bolts([(t, (side * 5.4, t * 3 + ahead), _carrier_at(t)) for t, side, ahead in plan['bolts']], p),
             # The carrier is thirty-seven metres off on the last hit, which is in the fog: the ring opens
             # on the line to it, seventeen metres ahead and well above the lane, so that it is seen.
             arrivals.core_blast(plan['core'], (2.5, 11.0, plan['core'] * 3 + 17), p),
             life.flights(chart.life['flights'], p),
             life.searchlights(chart.life['searchlights'], p),
             # The ending: the portal at the end of the bridge, the Recognizer's blocks, the white.
             portal.portal(chart.finale, p),
             portal.shatter(chart.finale, p, gp.RECOGNIZER_FRONT),
             portal.lining(chart.finale, p),
             portal.arcade(chart.finale, p, duration)]
    roads, crossings, moving, cues = life.causeways(chart.life['causeways'], p)
    static += crossings
    parts.append((roads, moving, cues))
    for more, flying, cues in parts:
        models, active, events = models + list(more), active + list(flying), events + list(cues)
    art = dict(stage.art)
    if modkit:
        recolour(art['propsDictionary'])
    groups = list(art.get('staticCullingRanges', ()))
    for member in static:
        cell = floor(float(member['point'].split(',')[2]) / 16)
        groups.append({'range': f'{max(-1, cell - 5)},{cell + 1}', 'members': [member]})
    art.update(propsDictionary=[*art['propsDictionary'], *models], staticCullingRanges=groups,
               dynamicCullingRanges=[*art.get('dynamicCullingRanges', ()), *_awake(active)])
    stage = replace(stage, art=art, events=tuple(stage.events) + tuple(events))
    return chart, phases, stage


def _carrier_at(seconds):
    """Roughly where the relay carrier's hull is: it comes in from the left over 7 s from 92.17 s
    (grid_chase places and moves it), then drifts on as it breaks up."""
    first = min(1.0, max(0.0, (seconds - 92.17) / 7.0))
    second = min(1.0, max(0.0, (seconds - 99.17) / 4.65))
    return (-31 + 35.8 * first + 6.6 * second, 21.5 - 2.2 * first - 1.6 * second, 346.0)


# The replay check plays the level again from the state the last run left its props in. The headset recording of
# round 3 did not bear that reading out (each run fades in looking the same), and the put-backs it asked for are
# waits inside scripts, which a restart breaks (docs/worlds.md, "Set pieces must survive a restart"). Grid Pursuit's
# set pieces have no put-backs: each change is its own event, and these parts end the run where their motion
# leaves them. What the replay check would see, and why it is allowed:
_REPLAY_FREE = 'no put-back after a wait (docs/worlds.md, "Set pieces must survive a restart"): '
WORLD_ALLOW['derezzed'] = (
    ('replay', 'GridRezBeam*/GridRezBeam*Column', _REPLAY_FREE + 'the column is put up by its own node and taken away '
     'on a later event by the node round it (Fade); left as a run ends, the two together hide it (the check looks '
     'at one node at a time)'),
    ('replay', 'GridLightPod*/GridLightPod*Ray', _REPLAY_FREE + 'the ray is put out by the node round it (RayOut) on '
     'its own event; left as a run ends, the two together hide it'),
    ('replay', 'GridDerezWall/GridDerezWall*', _REPLAY_FREE + 'the wall\'s blocks fall through the floor on their own '
     'events; left as a run ends they lie under the floor and nothing stands in the lane'),
    ('replay', 'GridLaunchLocks/*Leg*', _REPLAY_FREE + 'the launch locks open in legs and stay open, outside the lane'),
    ('replay', 'GridRelayDisconnect/*Leg*', _REPLAY_FREE + 'the relay panels drop away in legs and stay down, '
     'outside the lane'),
    ('replay', 'GridRibbonCutter/*', _REPLAY_FREE + 'the ribbon stays across the road 28 m ahead of the start; its '
     'sweep comes round again at 6.3 s, before the player is within 9 m of it'),
    ('replay', 'GridSentinel*/GridSentinel*HeadLeg*', _REPLAY_FREE + 'a sentinel\'s head ends looking up the road'),
    ('replay', 'GridLiftDeck/GridLiftDeckRise', _REPLAY_FREE + 'the deck rises once and stays up, beside the lane'),
    ('replay', 'Grid*Interdictor/Leave*', _REPLAY_FREE + 'the ship lifts off on its own event half a second after '
     'the player is under it, and stays gone, behind the player'),
    ('replay', 'Grid*Fin/Louver*', _REPLAY_FREE + 'the louver swings away on its own event after the player is past, '
     'and stays beside the road behind the player'),
    ('replay', 'GridFallingPanel/PanelRoll', _REPLAY_FREE + 'the deck plate lies beside the lane where it fell'),
    ('replay', 'GridRecognizer/GridRecognizerDerez', _REPLAY_FREE + 'the Recognizer\'s hull is gone once it breaks '
     'into blocks, inside the ending'),
    ('replay', 'GridPortalWhite/GridPortalWhiteClose', _REPLAY_FREE + 'the white is opened by its own node and drained '
     'by the node round it (Drain) on the final hit; left as a run ends, the two together hide it'),
    ('replay', 'GridArcade/GridArcadeHall', _REPLAY_FREE + 'the arcade stands from the white to the end of the level'),
)


# --------------------------------------------------------------------------
# Genesis: 117 BPM. The groove's first downbeat is beat 75 (38.692 s).
# --------------------------------------------------------------------------
# The brass introduction sits about 50 ms behind the groove's grid and the
# closing section about 95 ms behind it.
GENESIS_DRIFT = ((0, .052), (60, .052), (66, 0.0), (360, 0.0), (372, .095))
GENESIS_DROP = 75
GENESIS_CHANDELIER, GENESIS_BLAST = 190, 342      # beats after the drop


class _HotelChart(Chart):
    """The hotel's chart: people stand about like a crowd, not on a chessboard (docs/patterns.md, "Feel").

    Every Normal, Tough and heavy written without an offset of its own is moved off its grid point by an
    amount chosen from its beat and spot (so a rebuild places it the same): a metre or two in depth, so a
    line arrives as a ragged volley, and up to half a metre sideways. Raised ones move along the lane only,
    so they stay on the deck edge the hotel builds for them (gunkata/hotel_galleries.py). Enemies whose place
    is staged (a lift, a door, a skylight, the ropes) are written with `keep_grid` set, or with an offset.
    """
    keep_grid = False

    def foe(self, beat, col=0, row=0, kind='n', dist='M', seq=None, *, dx=0.0, dy=0.0, dz=0.0, **options):
        if kind in 'ntc' and not (dx or dy or dz or self.keep_grid):
            dx, dz = _hotel_crowd(beat, col, row, dist)
        return super().foe(beat, col, row, kind, dist, seq, dx=dx, dy=dy, dz=dz, **options)


def _hotel_crowd(beat, col, row, dist):
    key = (round(beat * 4) * 7 + col * 3 + row * 5) % 10
    if key < 3:
        return 0.0, 0.0                                          # three in ten stay on the grid point
    if dist == 'N':
        depth = (.6, 1.0, 1.4, .8, 1.2, .5, 1.1)[key - 3]           # a near one only ever further off
    elif row:
        depth = (-1.2, .9, 1.5, -.7, 1.1, -1.4, .6)[key - 3]
    else:
        depth = (-2.0, 1.4, 2.4, -1.2, 1.8, -.9, 2.8)[key - 3]
    if row or (col == 0 and dist == 'N'):
        side = 0.0
    else:
        side = (.45, -.35, .6, -.5, .3, -.6, .4)[key - 3]
        if abs(col) >= 2:
            side = -abs(side) * (1 if col > 0 else -1)              # the wide ones only ever step toward the lane
    return side, depth


# Which chart the hotel plays: 'r4' (gunkata/hotel_chart.py, the round-4 rechart: the punches kept, the body on
# the backbeat) or 'r3' (genesis_chart_r3 below, the chart before it). One line to go back.
GENESIS_CHART = 'r4'


def genesis_chart(duration):
    if os.environ.get('GUNKATA_GENESIS_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_GENESIS_CHART=r4 builds the one before
        from .levels.r5.genesis import chart as _r5
        from .levels.r5 import temper_early
        _c = _r5(duration)
        temper_early(_c)
        return _c
    if GENESIS_CHART == 'r3':
        return genesis_chart_r3(duration)
    from .hotel_chart import genesis_chart_r4
    return genesis_chart_r4(duration)


def genesis_chart_r3(duration):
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
    c.phrase(62, '|R . |L . _ .')

    # From the drop on, the hotel is the brawler's level (docs/patterns.md, "Choosing an identity"):
    # the fight comes in blocks, one verb at a time. Punch sequences of guards ride the stomp (kick on
    # 1 and 3, snare on 2 and 4; a whole beat apart, as half a beat is under the 0.28 s guards need),
    # mostly centred, and build the way Shred's do. Between the brawls the shooting is pure: walls,
    # pairs, doors answered across the corridor, a near rush, a burst of pop-ins. Dodging is
    # rationed: the lobby's footwork, one lean-duck in close quarters, one slalom in the bar, the
    # helicopter's lean, two pillars in the garage's climax. Palette: strike chains of 4 to 15
    # (centre runs, a guard for each hand on the downbeats, one-hand doubles), a wall then both hands,
    # Toughs popping in answered by strikes, walls and pairs. A passage changes verb on bar 4 of a
    # musical phrase or in a rest, so each four-bar block of the chart is one thing.
    # Signatures: the wall then both hands (m(0)), the stomp build (m(32)), the bar's brawl of doubles
    # under the roof light (m(166)), the fill brawl (m(205)), Toughs answered by strikes (m(240)), and
    # the garage's guards, pillars, heavy and stutter (from m(345.5)).

    # The ballroom (bars 19-26). The drop lands on a punch: a guard for each hand bursts out of the
    # ballroom's colonnade on the downbeat as the limousine comes through the wall, then two centre
    # guards on the snare and the kick, and only then the shooting, a wall on beat 5 (the owner,
    # round 3: "you see the guys coming in the distance and you can shoot them ... no one's going to
    # do that"). A guard is in view 1.25 s before its cue, so nothing can be picked off in the empty
    # bar before the drop: the first shooter's run starts after the downbeat. Then both hands and a
    # centre guard again (The Way Home), answered at once, with two beats of air. Then a shooting
    # block: a step out and up, the lifts, a wall, Toughs, the heavy on beat 5 of its phrase.
    c.section('Ballroom verse', m(0))
    # Each strike is handed to a shot: the wall steps out two beats after the drop's run, and so on.
    run(0, ('s-&s+ s0 s0 . n-1&t0&n+1 . . .', 'n-2^&t0&n+2^ . s-&s+ s0 . . . n+2^',
            '. . . . n-1&t0&n+1 . . .', 't-1:rfs . t+1:rfs . cN0 . n+2^ .'))
    side_door(m(7), -1)
    side_door(m(13), 1)
    c.phrase(m(22), 'n+1^ n0^')

    lift(m(16), 1)
    lift(m(18), -1, 't')

    # Chorus: the van's two shooters on the left, then the stomp build: a guard on the half-time
    # snare, then on 1 and 3, then every beat, then hands alternating. Two beats of air, a step out
    # and up, the rope wall on the one kick of the two-bar break, and nothing.
    c.section('Ballroom chorus', m(32))
    # The kata the owner liked before the rechart, with the centre guards of now: a sweep out and up, three
    # strikes, the mirrored sweep, three more that widen, then both hands in turn to the break.
    run(32, ('n-1 n-2 n-2^ . s0 s0 s0 s0', '. n+2 n+2^ . s0 s- s+ s0', 's- s+ s- s+ . n+1^ n+2^ .'))
    side_door(m(40), 1)
    staged(m(56), 'n-1^&n0^&n+1^')          # the three the ropes drop to, on the gallery over the doors

    # Close quarters (bars 35-42). The corridor's walls are 4.7 m out and its ceiling 4.4 m up, so
    # everyone is on the floor in columns 0 and 1. Call and response: two on one side, a guest-room
    # door flung open on the other and one more beside it, and so on across. Then the level's one
    # lean-duck, each door and the near one on the open side of its pillar, a near one straight after
    # the duck, and the breach heavy with its air.
    c.section('Close quarters', m(64))
    run(64, ('n-1 tN-1 n0 . . . nN+1 .', '. . tN-1:rss . n+1:brss . |L .', 'nN-1&|R . |R . |L . _ nN+1',
             '. . . . cN0 . n+1 .'))
    door(m(68), 1)
    door(m(72), -1)
    door(m(78), 1)
    door(m(82), -1, 6.0)      # the nearer door: the far one is beyond the duck bar

    # Fists (bars 43-50), the loudest groove. Three bars of shooting: a pair, a Tough, a near rush of
    # Toughs on every beat, a wall. Then the brawl: both hands, the side-blast Tough, and centre runs
    # with a guard for each hand on the third beat. Three beats of air, and the skylight wall.
    c.section('Fists', m(96))
    run(96, ('n-1&n+1 . t0 . tN-1 tN+1 tN-1 tN+1', 'n-1&t0&n+1 tN0 . . s-&s+ . . .',
             't-1 . s0 s0 s0 s0 . n+1', 's0 n-1 . s-&s+ . s0 . .'))
    # The wall that closes Fists comes down through a roof light just inside the bar, seen from the corridor.
    # The middle one stands under the light as the other two land: a drop there would fall through the glass.
    skylight(m(127), 'n-1:drop&n0:bs&n+1:drop')

    # The bar (bars 51-66). The band thins out to the kick alone (bars 51-54): a breath, then the
    # level's slalom, footwork only. Then the drums come back a piece at a time (bars 55-58: snare
    # pickups, the backbeat, two crashes, the singer, the sweep) until the groove returns on bar 59,
    # and the chart builds with them (round 3: "the action's ramping up in terms of the music, but
    # nothing's ramping up on screen"): a pair up on the galleries, then twice as many with the floor
    # joining in, then the heavies out of the lifts with the floor on the snares and a strike on the next kick,
    # and both hands on the crash that ends the build. Bar 59 is no jump in level (+0.8 dB), so
    # the build's last bar is not emptied: it ends on a strike, the cadence, and the groove's return
    # takes the three through the roof light. Then the drop's figure comes back escalated: the drop
    # through the roof is the wall, and the brawl is a guard for each hand on every downbeat with
    # centre guards between. Bars 64-65 climb again under the riser, then bar 66 is the chandelier's.
    c.section('Bar', m(128))
    # Bars 51-52 are a breath while the roof light's three are shot. Then lean, lean, duck, twice: the
    # first pillar is beyond the spot the three stand on, so nothing in the lane hides them.
    c.phrase(m(136), '|L . |R - |L |R _')                 # on the kicks, the second pair quicker
    # The build. Out wide and up first, every two beats: nothing in the middle of the lane stands behind the
    # duck bar. Then twice as many, answered across on the notes, the floor joining the galleries; then the
    # heavies with the floor on the snares between. (Far perches would start it as smudges in the fog.)
    c.phrase(m(144), 'n-2^ . n+2^ .')
    c.phrase(m(148), 'n-1 . . . . n+2^ . . n+1 . . . n-2^ . . .', step=.25)
    lift(m(152), -1, 'c')
    lift(m(156), 1, 'c')
    # The floor on the snares between: each heavy answered by a strike on the next kick, both hands on the crash.
    c.phrase(m(153), 'n+1 s0 n-1^ . n-1 s0 s-&s+')
    skylight(m(161), 'n-1:drop&n+1:drop')
    staged(m(163), 't0:drop')
    # The statement and its answer: both hands, a step up, a centre guard; both hands, two centre, then out.
    c.phrase(m(164), 'n-1 . s-&s+ s0 s0 . n+1^ . s-&s+ s0 s0 s0 n+1 n+2^ . .')
    # The riser (bars 64-65): the fight closes in, one up on the gallery, one on the floor, a guard on the
    # kick, the shelf letting go on the snare with nobody to strike, and both hands on the last kick before
    # the drums drop out. The left gallery stays empty over the shelf. Then bar 66 is the chandelier's
    # alone: it falls from m(185.9), and nothing stands in the lane in front of it (charting.md, Method 8).
    c.phrase(m(180), 'n+2^ n-1 s0 . s-&s+')

    # The gallery (bars 67-90). Snare fills every few bars. Four-bar blocks in turn: shooting (a burst
    # of pop-ins shot as a stream, the same a row up, the skylight pair, a wall), the brawl on the fills
    # (the fill's own syncopation, every beat, one-hand doubles, both hands), shooting (the fill, triples,
    # the tank heavy, a skylight), Toughs popping in answered by strikes (Good News), then the
    # helicopter boss as a shooting passage with its one lean.
    c.section('Gallery', m(192))
    # Out from under the fallen chandelier, a burst of pop-ins shot as a stream; then the same a row up.
    c.phrase(m(192), 'n-2:bs n-1:bs n0:bs n+1:bs . . . . n+2^ n+1^ n0^ n-1^ n-2 . t+1:walk .', step=.5)
    skylight(m(200))
    c.phrase(m(202), 'n-1:rbs&n0:rbs&n+1:rbs')
    for beat in (205, 205.75, 207):      # the fill: the snare on 2, the dotted one, the snare on 4
        c.shield(m(beat))
    c.phrase(m(208), 's0 s0 s0 s0 n+2^ n+1^ n0^ s+ s0 s0 s-&s+ .')      # the old stair as the answer
    c.phrase(m(221), 'n-1&t0&n+1')     # the next fill is shot, after two beats of air
    c.phrase(m(223), 'n-2^&n+2^')
    c.phrase(m(224), TRIPLES, step=.5)
    c.phrase(m(232), 'cN0 . n+2^ .')
    skylight(m(236))                    # four beats after the tank heavy
    c.phrase(m(239), 's0')                 # the snare that leads into the Toughs
    # Toughs pop in on the kicks and the strikes answer on the snare and the next kick, on the far side
    # from the Tough just shot. The kick drops out after it: a far pair on the fill's note.
    c.phrase(m(240), 't-1:bs . t+1:bs s- s+ . s- s+ t+1:bs s- t-1:bs .')
    c.phrase(m(254), 'nF-1^:stE&nF+1^:stE')
    # The helicopter is the opponent from m(254) to the impact (gunkata/hotel_boss.py). It holds the
    # player's pace outside the left windows through the kata; its gun walks a burst along the glass
    # toward the player over m(264)-m(266), and the pillar that follows is on the left, so the lean is
    # away from the fire. It climbs over the roof during the fill, and the two Toughs of this phrase
    # come down its ropes through a roof light. A second burst while the heavy is finished, then it
    # peels away and comes back through the glass on the impact: a strike on each of the four kicks
    # that build to it, and a pair on the impact itself.
    c.phrase(m(256), '. n-2 n-2^ . . n+2 n+2^ .')
    side_door(m(256), -1)
    side_door(m(260), 1)
    c.phrase(m(264), 'n+2^ . |L . . n-1&n+1 . .')
    c.phrase(m(272), 'n+1 n-1 n+2 n-2 . . . .')      # low ceiling here: everyone on the floor
    skylight(m(276), 't-1:drop&t+1:drop')
    c.phrase(m(280), 'cN0 . . . s0 s- s+ s0 n-1&n+1')

    # The service corridors: the breather. The drums are down to single hits and each one is
    # somebody close: a Tough at arm's length, a Tough out of a steel door, both hands on the last.
    c.section('Service corridors', m(288))
    # The helicopter has come through the glass on the impact and its crew get out: one under the side
    # hatch as it is flung open, one out of the cabin door, one round the nose. The recording is silent
    # here (the next drum is seven seconds on, by when the wreck is behind the player), so they are on
    # the three beats after the wreck comes to rest, while it is still ahead, nearer the lane each time.
    from .hotel_stunts import wreck_crew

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


# Hotel After Hours' set pieces have no put-backs: each change is its own event, and the one-shot pieces end the run in
# their final pose. What the replay check would see, and why it is allowed, is in gunkata/hotel_setpieces.py.
from .hotel_setpieces import REPLAY_ALLOW as _HOTEL_REPLAY_ALLOW  # noqa: E402

WORLD_ALLOW['genesis'] = _HOTEL_REPLAY_ALLOW


def _genesis(duration, modkit=False):
    from .hotel import hotel
    from .terrain import street_geometry
    from .track_choreography import track_draft

    old = track_draft('genesis', duration)
    stage = hotel(old)
    if stage.geometry is None:
        stage = replace(stage, geometry=street_geometry(old, 'genesis', themed=True))
    chart = genesis_chart(duration)
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    from .hotel_setpieces import setpieces

    from .hotel_dressing import dress
    from .hotel_stunts import hotel_plan

    plan, stunts = hotel_plan(chart, GENESIS_DROP, GENESIS_BLAST, duration)
    from .hotel_galleries import claim

    claim(chart, plan)          # galleries, boxes and bridges carry the raised spots: no pole perch under them
    models, active, events = setpieces(chart.time(GENESIS_DROP), chart.time(GENESIS_DROP + GENESIS_CHANDELIER),
                                       chart.time(GENESIS_DROP + GENESIS_BLAST), chart.lifts, chart.skylights,
                                       modkit=modkit, stunts=stunts)
    dressing = dress(chart.beat_data(), modkit, plan)
    furniture, groups = dressing.result()
    art = dict(stage.art)
    art.update(propsDictionary=[*art['propsDictionary'], *models, *furniture],
               staticCullingRanges=[*art.get('staticCullingRanges', ()), *groups],
               dynamicCullingRanges=[*art.get('dynamicCullingRanges', ()), *_awake(active)])
    stage = replace(stage, art=art, events=tuple(stage.events) + tuple(events))
    return chart, phases, stage


def _awake(active):
    """Culling ranges that keep each animated prop alive from before its first cue until well past it."""
    from math import floor

    groups = []
    for member, first_cue in active:
        first = floor(first_cue * 3 / 16) - 2
        last = floor(float(member['point'].split(',')[2]) / 16) + 4
        groups.append({'range': f'{max(-1, first)},{max(last, first + 4)}', 'members': [member]})
    return groups


# --------------------------------------------------------------------------
# For The Emperor: 150 BPM, first pulse at 0.070 s, 162 bars
# --------------------------------------------------------------------------
# A played recording: the kick sits behind the grid by the amounts below
# (beat, seconds), measured per sixteen beats, and the outro slows down.
EMPEROR_DRIFT = (
    (40, -.003), (56, -.013), (72, .002), (88, -.007), (104, -.002), (152, .002), (168, -.006), (184, -.009),
    (216, -.005), (232, -.014), (264, -.021), (280, -.004), (296, -.012), (344, -.013), (360, -.007),
    (376, -.024), (408, -.030), (424, -.026), (440, -.037), (456, -.042), (488, -.055), (504, -.063),
    (520, -.067), (536, -.074), (552, -.073), (568, -.060), (576, -.044), (584, -.021), (592, -.020),
    (596, 0.0), (600, .025), (608, .040), (616, .050), (620, .075), (624, .085), (632, .100))
# The drums stop on the final heavy (252.97 s) and the keep's exit beacon lights at 253.09 s; the recording
# then runs on for seven seconds of tail. The level ends two seconds after the beacon.
ENDS['emperor'] = 255.1


# Which chart the level uses: 'r4' (the round-4 rechart, gunkata/imperium_chart.py: the rampart and the volley)
# or 'r3' (the chart before it, below). One line to revert.
EMPEROR_CHART = 'r4'


def emperor_chart(duration, modkit=False):
    if os.environ.get('GUNKATA_EMPEROR_CHART', 'r5') == 'r5':     # the chart the level plays; GUNKATA_EMPEROR_CHART=r4 builds the one before
        from .levels.r5.emperor import chart as _r5
        from .levels.r5 import temper_early
        _c = _r5(duration, modkit)
        temper_early(_c)
        return _c
    if EMPEROR_CHART == 'r3':
        return emperor_chart_r3(duration, modkit)
    from .imperium_chart import emperor_chart_r4

    return emperor_chart_r4(duration, modkit)


def emperor_chart_r3(duration, modkit=False):
    c = Chart(150, 0.070, duration, drift=EMPEROR_DRIFT, side_entry=False)
    bar = c.bar

    # The obstacle inside a prop the player dodges. In the Castle set it is stone that stands in the
    # lane and the prop comes down on it. In a mod-kit build it is invisible and rises inside the
    # prop, which is then the only thing there to see: no shell is added for it.
    c.piers = []      # mod kit: bars that need their two end posts shown, because the prop is only a beam

    def prop_duck(seconds, posts=True):
        if not modkit:
            return c.duck_at(seconds)
        c.rising(c.beat_at(seconds), 'LimboShort')
        if posts:
            c.piers.append(seconds)

    def prop_pillar(seconds, where):
        if modkit:
            c.rising(c.beat_at(seconds), 'Sidestep', x={'L': -.375, 'R': .375}[where])
        else:
            c.pillar_at(seconds, where)

    def run(start, rows):
        for index, row in enumerate(rows):
            phrase, step, flip = (row, 1, False) if isinstance(row, str) else row
            c.phrase(bar(start + index * 2), phrase, step=step, mirror=flip)

    # Arrivals (gunkata/imperium_events.py builds them). Each is written on the beat its enemy is shot
    # on; the enemy appears in place two beats earlier, as the doors open.
    c.pods, c.bunkers = [], []

    def pod(beat, col, kind='n', dx=0.0):
        """A drop pod slams down behind this spot and its doors blow open on whoever it carried."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, col, 0, kind, 'M', 'bs', dx=dx)
        side = -1 if col < 0 else 1
        c.pods.append((appears, col * 3.0 + dx + side * .9, appears * 3.0 + 12.0 + 2.3))

    def bunker(beat, side, kind='n'):
        """A trench bunker's blast door drops and one steps out beside the lane."""
        appears = c.time(beat - c.pop_lead)
        c.foe(beat, side, 0, kind, 'M', 'bs', dx=side * .4)
        c.bunkers.append((appears, side, side * 5.3, appears * 3.0 + 12.0))

    # Identity: a siege barrage, and the hardest-working level for the body. Gunfire comes in walls (three on
    # one cue: lines, arcs, a Tough in the centre), rolling walls (three, then two half a beat later) and
    # volleys (wall, single, wall, single); heavies stand alone with room; Toughs rush in at Near range.
    # Between the volleys the barrage comes in: shell bars to duck with raised enemies to shoot on the way up
    # (duck-shots), rampart pillars to lean round with the enemy on the open side (lean-shots). When the
    # line is charged it is met hand to hand: short syncopated chains of alternating guards on the drums,
    # each with its own hand pattern, and a guard for each hand where the band stops dead, on the missile,
    # at the breach and on the boss. Each passage is one of these, or a deliberate pair: shooting with
    # dodging. The breach and the gallop are the two passages that mix all three.
    def double(beat):
        """A guard for each hand at once: nothing to shoot within 0.7 s either side."""
        c.shield(beat, dx=-.5)
        c.shield(beat, dx=.5)

    def chain(start, steps):
        """A punch sequence: (beats after `start`, hand) pairs, hand -1, 0, 1 or 2 for both at once."""
        for at, hand in steps:
            if hand == 2:
                double(start + at)
            else:
                c.shield(start + at, dx=.5 * hand)

    # Placement like a crowd, not a chessboard (docs/patterns.md, "Feel"). `ph` is c.phrase, except that
    # every shooter is put off its grid point: the enemies of a wall or pair arrive as a ragged volley, two
    # or four metres apart in depth (a runner in column 0 keeps its depth: a bar or pillar ahead of it is
    # in its five-metre run); a single steps half a metre to a metre sideways, out from the bar posts in
    # column ±1 and in from the walls in column ±2. `@dx,dz` after a token (metres; dx mirrored with the
    # phrase) places one by hand.
    WALL_DZ = ((0.0, 2.0, 4.0), (4.0, 2.0, 0.0), (2.0, 4.0, 0.0), (0.0, 4.0, 2.0))
    SOLO_DX = (.7, .5, .9, .6, .8)
    RAISED_DX = (.6, -.8, 1.0, -.5, .9, -1.1)
    turn = [0]

    def ph(start, tokens, step=1.0, mirror=False):
        sign = -1 if mirror else 1
        for index, cell in enumerate(tokens.split()):
            beat = start + index * step
            shooters = []
            for token in cell.split('&'):
                if token == '.':
                    continue
                if token[0] not in 'ntc':
                    c.phrase(beat, token, mirror=mirror)
                    continue
                token, _, at = token.partition('@')
                body, _, seq = token.partition(':')
                rest = body[1:]
                dist = rest[0] if rest[:1] in ('N', 'F') else 'M'
                rest = rest.lstrip('NF')
                row = rest.count('^') - rest.count('v')
                col = sign * int(rest.replace('^', '').replace('v', '') or 0)
                fixed = None
                if at:
                    values = [float(v) for v in at.split(',')] + [0.0]
                    fixed = (sign * values[0], values[1])
                shooters.append((col, row, body[0], dist, seq or None, fixed))
            free = [i for i in sorted(range(len(shooters)), key=lambda i: shooters[i][0]) if shooters[i][5] is None]
            place = {}
            if len(free) > 1:
                pattern = WALL_DZ[turn[0] % len(WALL_DZ)]
                for k, i in enumerate(free):
                    col, row, _, dist, _, _ = shooters[i]
                    if row > 0:
                        # A raised group keeps one depth (a deck in front hides a figure two metres behind
                        # it): it is staggered sideways instead.
                        lean = RAISED_DX[(turn[0] + k) % len(RAISED_DX)]
                        if abs(col) >= 2:
                            lean = -abs(lean) if col > 0 else abs(lean)      # in from the wall-walk's edge
                        place[i] = (lean, 0.0)
                    else:
                        place[i] = (0.0, 0.0 if col == 0 else pattern[k] * (.5 if dist == 'N' else 1))
                turn[0] += 1
            elif free and shooters[free[0]][0]:
                col = shooters[free[0]][0]
                out = 1 if abs(col) == 1 else -1
                size = SOLO_DX[turn[0] % len(SOLO_DX)]
                if out > 0:
                    size = min(size, .55)       # column ±1 stays inside the report's 'out wide' line (x 3.6 m)
                place[free[0]] = (out * (1 if col > 0 else -1) * size, 0.0)
                turn[0] += 1
            for i, (col, row, kind, dist, seq, fixed) in enumerate(shooters):
                dx, dz = fixed if fixed is not None else place.get(i, (0.0, 0.0))
                c.foe(beat, col, row, kind, dist, seq, dx=dx, dz=dz)

    # Bars 1-8. The first volleys: a knight, a wall, a single, a wall on the kick's return, a far heavy
    # alone, and an arc on the fill into the verse.
    c.section('Ash field', 0)
    ph(bar(1, 4), 'n0 n-1&t0&n+1 . . . n-2 . . . . . . . n+2 . . .')
    ph(bar(4), 'n-1&t0&n+1 . . . . . . . cF0^ . . . . . . .')
    ph(bar(7), 'n-2 . n+2 .')
    ph(bar(8), 'n-2^&n0^^&n+2^ . . .')

    # Bars 9-16. Verse: a left group answered by a right one, a wall, and again; then the first charge
    # reaches the line, punch sequence one, taught: a guard on each kick, a raised answer, both hands, and
    # a centre guard as the cadence, with a raised shot up to the right after it. The verse closes on a duck.
    c.section('Trench verse', bar(9))
    # The Castle set's bars are stone that stands in the lane from far off, and a bar's beam is at eye
    # height: nobody on the floor in the middle columns for the three seconds before one. The verse's first
    # knight steps out of a bunker on the left.
    bunker(bar(9), -1)
    ph(bar(9), '. . n+1&t+2 . t-2&n-1 . n+1 n+2 n-1&t0&n+1 . n-2 n-2 n-2^ n+1 n+2^ .')
    ph(bar(13), 's- . s+ s- n-1^ . s-&s+ . s0 . n+1^ . . _ . .')

    # Bars 17-24. Chorus, the barrage: a rolling wall of five (three, then two half a beat later), a knight
    # out wide on each side of a raised pair, then the shells come in: three ducks with nobody to shoot.
    # Then mirrored, the ducks a beat apart. A bar's beam hides the floor of the middle columns for four
    # seconds before it: the knights before the ducks stand out in column ±2, and the centre Tough of the
    # wall appears in place (a runner down column 0 would pass through the first bar's shell).
    c.section('Trench chorus', bar(17))
    for start, flip in ((17, False), (21, True)):
        # The second time its Tough stands at its own end: the duck just before would hide a centre pop-in.
        ph(bar(start), 'n-2&n-1&t-1 n+1&n+2' if flip else 'n-2&n-1&t0:bs n+1&n+2', .5, mirror=flip)
        ph(bar(start + 1), 'n-2 n-2^&n+2^ . n+2^', mirror=flip)
    ph(bar(19), '. . . _ . - . _ . . . . . . . . . . . _ - - . .')
    double(bar(25) + .5)            # the band stops dead: the first snare hit

    # Bars 26-32. The band returns on a heavy at arm's length and a knight on the right hands over to punch
    # sequence two: a centre guard, then alternating hands on the kick, widening, ending on both. A Near rush
    # of Toughs closing on a Near wall (its centre Tough appears in place: the shallow bar is in a runner's
    # path), a duck and a raised arc on the way up, and a shallow duck into the barrage.
    c.section('Curtain wall', bar(26))
    ph(bar(26), 'cN0 . . . s0 . s+ . s-- s+ s- s-&s+')
    ph(bar(29, 2), 'tN-1:rfs . tN+1:rfs nN-1&tN0:bs&nN+1 . . . - . . n-2^&t0^^&n+2^ . . . -')

    # Bars 33-40. Barrage: the volley, wall, single, a pickup stepping toward the next wall, wall, single,
    # the second wall raised into an arc; then mirrored. Then under the shells: round a pillar each way with
    # a raised enemy on the open side, two ducks, and the Near heavy before the walker.
    c.section('Barrage', bar(33))
    ph(bar(33), 'n-1&t0&n+1 . n-2 n-1 n-1^&t0^^&n+1^^ . n+2 n+1 n-2&n-1&t0:bs . n+2^ n+1 n+2^&n+1^^&t0^^ . n-2^ n-1')
    ph(bar(38), '|R . . |L n+1^ _ . -')
    ph(bar(40), 'cN0')      # near: at Middle range it would stand behind the walker's first yoke

    # Bars 41-48. The slag walker: its two sweeps and kicked plate set the body moves (fixed below). Nobody
    # where a sweep or the plate would hide them. Up from the first sweep into a pair of strikes on the kick
    # and snare, handed to knights on the left; the Tough before the plate on the side the lean opens, the
    # set piece's guard on the snare just past the plate, raised knights out of the second sweep, a raised
    # knight on the way up into two strikes on the backbeat, a wall on the right, and the heavy with air.
    c.section('Slag walker', bar(41))
    ph(bar(41), 'n-1^&n+1^ . . . . . . n-1 n-2 . t-1 . . . . n-2^ n+1^')
    prop_duck(65.671)
    prop_pillar(68.863, 'R')
    # Wide on the open side of the kicked plate, a beat after it: on the plate's own beat the plate hid half of
    # him. The lean is still held, so it carries the strike.
    c.shield(c.beat_at(68.863) + 1, dx=-.8)
    prop_duck(71.547)
    ph(bar(46), '. s- . s+ n-1^&n+1&n+2^ . . s- cN0 . . .')

    # Bars 49-56. The winch yard: look up. A far arc and a far Tough, a stair up each side from a pillar (the
    # Thunderhawk passes in bar 51), two ducks; then under the singer a squeeze each way: three pillars a
    # beat apart, each further out, so the lean grows.
    c.section('Winch yard', bar(49))
    ph(bar(49), 'nF-2^&nF0^^&nF+2^ . . . tF+1^ . . . |L&n+2 n+2^ n+1^^ . |R&n-2 n-2^ n-1^^ . '
                '. . . . _ . - . |L |FL |EL . |R |FR |ER .')

    # Bars 57-64. The nave, first peak: the volley returns at full weight, its walls raised into arcs, a
    # pickup on beat 4 stepping toward each next wall; a stack out of a shallow duck, a heavy, a wall.
    # Shooting from end to end.
    c.section('Nave sweeps', bar(57))
    ph(bar(57), 'n-1&t0&n+1 . n-2 n-1 n-1^&t0^^&n+1^^ . n+2 n+1 n-2&n-1&t0:bs . n+2^ n+1 n+2^&n+1^^&t0^^ . n-2^ . '
                '. . . - . . n-2^&n-1^^&t0^^ . cN0 . . . . . n-1&t0&n+1 .')

    # Bars 65-70. Cavalry: riders either side, the pod wall, a wall of Toughs, riders again, a pillar in the
    # empty bar and the second dead stop.
    c.section('Nave cavalry', bar(65))
    # The wall's two outer knights come out of drop pods that land either side as the riders pass; the
    # first right-hand rider gallops inside the pod.
    ph(bar(65), 'm- . . . t0^ . . . n-2&t-1&t+1 . m+:rideBeat . m-:rideBeat . n-1^ n-2')
    c.rider(bar(65, 3), 1, lane=3.8)
    pod(bar(65, 5), -2)
    pod(bar(65, 5), 2)
    c.phrase(bar(69), '|R')          # nothing in the middle or on the right for four seconds before it
    double(bar(70) + .5)

    # Bars 71-78. The band returns and the charge reaches the line: punch sequence three, a guard for each hand
    # on the kick and two on the kick and snare, twice, the second time wider and the other way round, handed
    # to a knight on the left. Then the demons dive: a heavy, and a squeeze each way (three pillars, each
    # further out) with a demon rushing in close on the open side; out of the last pillar a lean into a guard,
    # a guard on the left, and two Toughs.
    c.section('Demon gallery', bar(71))
    ph(bar(71), 's-&s+ . s- s+ s-&s+ . s++ s-- n-1 . cN+1 . |R&nN-1 |FR |ER nN-2 . . tN-1 . '
                '|L&nN+1 |FL |EL s++ . . tN+1 . s- . t-2&t-1 .')

    # Bars 79-86. The charge: riders and demons with a lean toward each rider, a Near rush, riders and a
    # wall of Toughs; then a pillar and two ducks as the singer leaves.
    c.section('The charge', bar(79))
    ph(bar(79), 'm-:rideBeat&|R . b+1 . m+:rideBeat&|L . b-1 . nN-2:rss nN-1:rss . . nN+2:rss nN+1:rss . . '
                'm+:rideBeat . m-:rideBeat n+2 n-2@0,2&t-1@0,0&t+1@0,0 . . . |R . . . _ . . -')

    # Bars 87-96. Half time: Toughs march in on the downbeats, round a pillar toward each; a Near rush of
    # Toughs into a wall; the heavy, the crusher clamp and a raised arc straight out of it, a Tough, and the
    # Toughs reach the line.
    c.section('Half time', bar(87))
    ph(bar(87), '|R t+1:walk . . |L t-1:walk . tN0 . tN-1 . tN+1 n-1&t0&n+1 . . .')
    ph(bar(91), 'cN0')      # near: the clamp is already down on its bar twelve metres on
    prop_duck(147.250, posts=False)       # the clamp's own jaws stand where the posts are
    ph(bar(93) + 3, 'n-2^&n0^^&n+2^ . . t-1 s+')
    # Punch sequence four on the half-time kit as the kick comes back: kick, kick, snare, widening, then both
    # hands on the kick after the one, handed to a knight out on the right. Both hands come early enough that
    # their guards start their run short of the Warhound's first bar.
    ph(bar(95), 's- . s0 . s+ . . . . s-&s+ . . . . n+2^', .5)

    # Bars 97-102. A Warhound wades across the road ahead: far heavies with all the room in the world, one
    # each side, a duck and a pillar each way under its footfalls, then a wall.
    c.section('Warhound', bar(97))
    ph(bar(97), 'cF-2^ . . _ |R . |L . cF+2^ . . . |L . |R . n-1@0,0&t0:bs&n+1 . n-2^&n+2^ . . . . .')

    # Bars 103-110. The breakdown: the kick only on the one. Heavies in drop pods and footwork, then
    # guards on the fill's kick and snare, both hands on its last snare, and a shot on its last kick.
    c.section('Breakdown', bar(103))
    ph(bar(103), '. . . . nF+2^ . |L . . . |L . nF-2^ . |R . _ . . n-1^ . . . n+1^')      # footwork on the third beat
    pod(bar(103), -1, 'c', dx=-.6)
    pod(bar(105), 1, 'c', dx=.6)
    chain(bar(109), ((0, -1), (1.25, 1), (4, 2)))
    ph(bar(110, 3.25), 'n-1')        # on the fill's kick, a second clear of the next strike

    # Bars 111-118. Half time again, heavier: the bunkers, and the Toughs reach the line again; a raised
    # arc, then round a pillar each way into a Near Tough on its open side, a duck and a raised arc once its
    # beam has passed, and a Near heavy.
    c.section('Last stand', bar(111))
    bunker(bar(111), -1)
    bunker(bar(111), 1)
    # Punch sequence five on the half-time kit, handed over by the bunkers: the kick, the snare, the next kick
    # in the centre, both hands on the snare, then a knight out on the right.
    ph(bar(111), '. s+ s- . s0 . s-&s+ . n+2 n+1 n-1^&t0^^&n+1^ . . . |R tN-1 . . |L tN+1 . . . _ '
                 '. . n-2^&t0^^&n+2^ . cN-1')

    # Bars 119-126. The drums stop: the breather. A Thunderhawk crosses the left flank: a slalom of its
    # strafing first, then its ordnance comes down the lane at the player, the built-in charts' figures (one,
    # a row across the head, one, a diagonal, a column). A bomb flies four seconds down the lane on its side
    # of the rail, so they come once the last pillar on their side is behind the player. Both hands on the
    # one snare hit that launches the missile.
    c.section('Thunderhawk', bar(119))
    ph(bar(119), '|R . |L . |R . |L')
    ph(bar(121), 'b0 . . . b-1&b0&b+1 . . . b0 . . . . . b-1^&b0&b+1v . . . . . . b0 . . . . . . . . . . . . '
                 'b0v&b0&b0^', .5)
    c.phrase(bar(126), 's-&s+')

    # Bars 128-132. The breach, the first passage that mixes all three: a wall (its left knight a metre in from
    # the Thunderhawk's flank), a knight out wide either side of both hands, Near Toughs before the lintel (at
    # Middle they would be behind its posts), the centre one appearing short of it, both hands beyond.
    c.section('Breach', bar(128))
    ph(bar(128), 'n-1@1,0&t0&n+1@0,0 n+2 n+1 . s-&s+ . . . nN+1:rss@0,0&nN-1:rss@0,0 . tN0:bs . . . . . . s-&s+')
    prop_duck(208.910)

    # Bars 133-140. Sanctuary, the third peak and the longest punch sequence: centred guards on the
    # backbeat, then a strike and a raised answer on each beat, then every beat, widening, ending on both
    # hands. Then the volley once more, now all Toughs, riders and a heavy alone.
    c.section('Sanctuary', bar(133))
    ph(bar(133), 's- s0 s+ s0 s- n-1^ s+ n+1^ s- s+ s0 . s+ . s-&s+ .')
    ph(bar(137), 't-1&t0&t+1 . n-2 n-1 t+1^&t0^^&t-1^ . n+2 n+1 m+:rideBeat . m-:rideBeat . cN0 . . .')

    # Bars 141-149. The gate Warhound is the opponent (its guns have been firing once a bar since bar 139:
    # gunkata/imperium_stage.py). Two knights down the trench while it plants a foot in the lane, a clear
    # lane while its hull comes down, two gunners on the ram bar under the hull, on the right, the open
    # side of the foot; round the foot, under the bar, both hands on the way out as it goes up behind
    # you, an arc of three over the lane beyond it, and a heavy on the far side.
    c.section('Under the Warhound', bar(141))
    from .imperium_stage import BOSS_DUCK, BOSS_PILLAR, BOSS_RIDERS_Y

    ph(bar(141), 'n-1 n-2 n-2 .')
    # Both at its right-hand end: the tilt plate hangs in front of the middle of the bar.
    for beat, kind, x in ((bar(143), 't', 1.35), (bar(143, 3), 'n', 1.9)):
        # They stand on the bar, which has been down and still since the middle of bar 142.
        appears = c.time(beat - c.pop_lead) * 3.0 + 12.0
        c.foe(beat, 0, 0, kind, 'M', 'bs', dx=x, dy=BOSS_RIDERS_Y, dz=BOSS_DUCK * 3.0 + .5 - appears, perch=False)
    prop_pillar(BOSS_PILLAR, 'L')       # the stanchion on the inside of the planted foot
    prop_duck(BOSS_DUCK, posts=False)       # the bar's own stabilisers stand where the posts are
    ph(bar(145), '. . s-&s+ . n-1^ n0^^ n+1^ . c+1 . . . . s- . s+')

    ph(bar(149), 'n-1^&n0^&n+1^')        # three on the perches as the band winds up

    # Bars 150-158. The gallop, the second passage that mixes all three: four walls a bar apart (line, line,
    # arc, arc), each handed on beat 4 to a guard on the far side (a wall of three is a second clear of a
    # strike, and its Tough stands at its own end, not in front of the guard); then punch sequence seven on
    # the gallop's backbeat, widening, both hands as the cadence, a raised shot on the open side of the keep's
    # plate, and the lean into the plate carrying the last strike; the yoke, and one heavy on the final hit.
    c.section('Gallop', bar(150))
    ph(bar(150), 'n-2&n-1&t-1 . . . n+2&n+1&t+1 . . s- n-2^&n-1^^&t0^^ . . s+ n+2^&n+1^^&t0^^ . . s-&s+ '
                 '. s0 . s- . s+ . . . n+1^ . s++')
    prop_pillar(249.653, 'L')
    prop_duck(251.668)
    c.phrase(round(c.beat_at(252.95) * 2) / 2, 'c0')
    return c


def _emperor(duration, modkit=False):
    from math import floor

    from .fortress import fortress
    from .imperium_stage import imperium
    from .siege_choreography import TRACK, emperor_draft

    # The stage is laid out on the whole recording; the level itself ends at ENDS['emperor'], where the
    # song is cut, so the chart is built on what is left of it.
    old = emperor_draft(max(duration, TRACK.duration))
    stage = fortress(old, modkit)
    art = dict(stage.art)
    models, static, active, events = imperium(modkit)
    chart = emperor_chart(duration, modkit)
    from .imperium_events import imperium_events

    arrivals, arriving, cues = imperium_events(chart, modkit)
    models, active, events = models + arrivals, active + arriving, events + cues
    # The built works: gatehouses, galleries, wall-walks and broken arches under the raised enemies, which
    # then need no perch (gunkata/basilica_works.py), and gateways the guards charge out of.
    from .basilica_works import works

    built, built_at, chart.works_notes = works(chart, modkit)
    models = models + built
    static = static + built_at
    if chart.piers:
        from .imperium_stage import _placement
        from .obstacle_shells import basilica_piers

        piers = basilica_piers()
        models.append(piers)
        static += [_placement(piers['key'], 0, 0, seconds * 3.0 + .5) for seconds in chart.piers]
    # The Thunderhawk takes the old carrier's place; the Warhound walks where a scrap engine stood.
    def keep(member):
        z = float(member['point'].split(',')[2])
        return not (member['name'] == 'FortressFractureCarrier' or
                    (member['name'] == 'FortressScrapEngine' and abs(z - 158.6 * 3) < 1))

    def cleaned(groups):
        return [{**group, 'members': [m for m in group['members'] if keep(m)]} for group in groups]

    static_groups = cleaned(art['staticCullingRanges'])
    for member in static:
        cell = floor(float(member['point'].split(',')[2]) / 16)
        reach = 9 if 'Warhound' in member['name'] else 4
        static_groups.append({'range': f'{max(-1, cell - reach)},{cell + 2}', 'members': [member]})
    dynamic_groups = cleaned(art['dynamicCullingRanges']) + _awake(active)
    art.update(staticCullingRanges=static_groups, dynamicCullingRanges=dynamic_groups,
               propsDictionary=[m for m in art['propsDictionary'] if m['key'] != 'FortressFractureCarrier'] + models)
    skip = {'AshfieldFleetPass', 'FortressCarrierBreak'}
    stage = replace(stage, art=art,
                    events=tuple(e for e in stage.events if e[1] not in skip) + tuple(events))
    phases = [(p['name'], p['start'], p['end']) for p in old['phases']]
    return chart, phases, stage


# The Basilica's set pieces have no put-backs either (see the note above WORLD_ALLOW['derezzed']): these parts end
# the run where their motion leaves them, and the replay check's reading is allowed for each, with the reason.
WORLD_ALLOW['emperor'] = (
    ('replay', 'ImperiumBunker*/BunkerDoor*', _REPLAY_FREE + 'a bunker\'s blast door drops on its event and stays '
     'down, beside the trench'),
    ('replay', 'ImperiumDropPod*/PodFall*', _REPLAY_FREE + 'a drop pod stays where it landed, behind its enemy and '
     'outside the lane'),
    ('replay', 'BasilicaSlagWalker/*', _REPLAY_FREE + 'the slag walker ends its advance on its own pad'),
    ('replay', 'Basilica*Sweep/SweepOut', _REPLAY_FREE + 'a yoke is lifted clear on its own event as the player '
     'passes under it, and stays clear above the trench bank'),
    ('replay', 'BasilicaBoardingYoke/SweepOut', _REPLAY_FREE + 'the yoke is lifted clear as the player passes'),
    ('replay', 'Basilica*GuardPlate/PlateSwing', _REPLAY_FREE + 'a plate is thrown clear on its own event as the '
     'player passes, and stays beside the road'),
    ('replay', 'FortressYardWinch/CounterweightDrop', _REPLAY_FREE + 'the counterweight stays down in its yard'),
    ('replay', 'FortressCrusherClamp/RamLift', _REPLAY_FREE + 'the ram is lifted clear on its own event as the '
     'player passes under it, and stays up on its gantry'),
    ('replay', 'FortressScrapCrusher/Scrap*', _REPLAY_FREE + 'the crusher\'s jaw ends shut after its bite'),
    ('replay', 'ImperiumWarhoundStrider/*', _REPLAY_FREE + 'the strider ends its walk where it stops, off the road'),
    ('replay', 'ImperiumWarhoundGate/*', _REPLAY_FREE + 'the gate Warhound ends crouched, behind the player once '
     'it is blown apart'),
    ('replay', 'BasilicaBreachLintel/LintelClear', _REPLAY_FREE + 'the lintel is thrown clear as the player passes '
     'under it, and lies beside the road'),
    ('replay', 'FortressCrownShutter/Crown', _REPLAY_FREE + 'the crown shutter opens on the breach and stays open'),
    ('replay', 'FortressDoor*/Panel', _REPLAY_FREE + 'the breach doors open on the breach and stay open'),
    ('replay', 'FortressKeepLock*/KeepLock', _REPLAY_FREE + 'the keep\'s locks open and stay open, outside the lane'),
    ('replay', 'BasilicaBoardingRig/*', _REPLAY_FREE + 'the boarding rig crawls, drops its ramp and lights its '
     'furnace each on its own cue at the end, and the level ends with it so'),
)


# --------------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------------
# key: builder(duration, modkit) -> (chart, phases, stage). Levels in gunkata/levels/ join it below.
BUILDERS = {'derezzed': _derezzed, 'genesis': _genesis, 'emperor': _emperor}


def resolve_track(track):
    """The registered key that builds `track` (a level being reworked can hand its key to another registration).
    Derezzed 4.0.0 is the chase (gunkata/levels/derezzed_chase.py, key derezzed_chase, the same title and slug):
    `--track derezzed` builds it. GUNKATA_DEREZZED_CHASE=0 builds the 3.x grid level below, for comparison only."""
    if track == 'derezzed' and os.environ.get('GUNKATA_DEREZZED_CHASE', '1').lower() not in ('0', 'off', 'legacy'):
        return 'derezzed_chase'
    return track


def song_scene(track, duration, accents=None, modkit=False, difficulty='Hard', places_only=False):
    """Return (draft, stage, report) for a supported recording.

    `accents` is a map saved by tools/listen.py; with it the report says which strikes land on no
    drum and the lighting follows the music. `difficulty` chooses the chart in the draft: the
    Hard chart as written, or the Normal or Easy chart thinned from it. The stage is the same for
    all three, so one scene's difficulties can share its art.
    """
    from .lighting import accent_cues, baked, check
    from .productions import BRIEFINGS, FAMILIES, PALETTE_CUES

    track = resolve_track(track)
    if track not in BUILDERS:
        raise ValueError(f'No chart for {track}. Registered: {", ".join(BUILDERS)}.')
    from .places import places_only as environment_places_only
    only = (places_only or environment_places_only()
            or (track == 'derezzed_chase' and os.environ.get('GUNKATA_DEREZZED_CHASE') == 'places'))
    previous = os.environ.get('GUNKATA_PLACES_ONLY')
    try:
        if only:
            os.environ['GUNKATA_PLACES_ONLY'] = '1'
        chart, phases, stage = BUILDERS[track](duration, modkit)
    finally:
        if previous is None:
            os.environ.pop('GUNKATA_PLACES_ONLY', None)
        else:
            os.environ['GUNKATA_PLACES_ONLY'] = previous
    if only:
        from .chartkit import Chart
        original = chart
        chart = Chart(original.bpm, original.offset, original.duration, drift=original.drift,
                      side_entry=original.side_entry)
        chart.sections = list(original.sections)
    text, problems = chart.report()
    if problems:
        raise ValueError('Chart problems:\n' + text)
    if accents:
        text += '\n' + '\n'.join(chart.against(accents))
    text += '\n' + '\n'.join(chart.workout()[0])
    text += '\n' + '\n'.join(chart.texture(DOWNBEATS[track])[0])
    # Every obstacle stays in the easier charts: each has a shell, a prop or a perch in the shared art.
    charts = {'Hard': chart}
    for name in ('Normal', 'Easy'):
        easier = charts[name] = chart.thinned(name, downbeat=DOWNBEATS[track])
        wrong = easier.report()[1]
        if wrong:
            raise ValueError(f'{name} chart problems:\n  ' + '\n  '.join(wrong))
        text += (f'\n  {name}: {len(easier.hits)} enemies, {chart.kept(easier) * 100:.0f}% of the cue moments'
                 + (' (this build)' if name == difficulty else ''))
    if difficulty not in charts:
        raise ValueError('Choose Easy, Normal or Hard.')
    art = dict(stage.art)
    if not only and track in FOOTHOLDS:
        from .footholds import apply as footholds

        # Before the perches: every raised spot it carries leaves chart.perches for chart.on_scenery.
        art, line = footholds(chart, art, stage.geometry, FOOTHOLDS[track], modkit=modkit, track=track)
        text += '\n' + line
    if chart.perches:
        from math import floor

        from .perches import perches

        style = (MODKIT_PERCH_STYLES.get(track) if modkit else None) or PERCH_STYLES.get(track)
        if not style:
            raise ValueError(f'The {track} chart has raised enemies and the level has no perch style. Set one '
                             '(perch_style in its Level, or PERCH_STYLES): docs/worlds.md, "Perches".')
        models, placements = perches(style, chart.perches)
        groups = list(art.get('staticCullingRanges', ()))
        for member in placements:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            groups.append({'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': [member]})
        art.update(staticCullingRanges=groups, propsDictionary=[*art['propsDictionary'], *models])
    else:
        placements = []
    floating = chart.floating(placements)
    if floating:
        raise ValueError('Enemies floating in mid-air:\n  ' + '\n  '.join(floating))
    shell_style = SHELL_STYLES.get(track) or (MODKIT_SHELL_STYLES.get(track) if modkit else None)
    if shell_style and not only:
        from math import floor

        from .obstacle_shells import shells

        # With the mod kit's invisible obstacles the shell is exactly the collider: what you see is what you hit.
        models, placements = shells(shell_style, chart.beat_data(), .75 if modkit else .86)
        groups = list(art.get('staticCullingRanges', ()))
        for member in placements:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            groups.append({'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': [member]})
        art.update(staticCullingRanges=groups, propsDictionary=[*art['propsDictionary'], *models])
        stage = replace(stage, obstacle_set='Hidden' if modkit else OBSTACLE_SETS[track])
    # The game expects every culling range to hold something.
    for key in ('staticCullingRanges', 'dynamicCullingRanges'):
        art[key] = [group for group in art.get(key, ()) if group['members']]
    stage = replace(stage, art=art)
    # Lighting: from the accent map when there is one, else the cues baked from it for the stock
    # levels (gunkata/data/lighting.json), else the hand-written cues.
    family = FAMILIES.get(track)
    if accents and family:
        cues, source = accent_cues(accents, family, duration), 'the accent map'
    else:
        cues, source = (baked(track, family, duration) if family else None), 'gunkata/data/lighting.json'
    if cues:
        # The map's length is rounded: the last cue ends with this recording.
        cues = tuple(cue if cue[1] <= duration else (cue[0], duration, *cue[2:5], min(cue[5], duration - cue[0]), *cue[6:])
                     for cue in cues if cue[0] < duration - .5)
        wrong = check(cues, duration)
        if wrong:
            raise ValueError('Lighting cues:\n  ' + '\n  '.join(wrong))
        text += f'\n  lighting: {len(cues)} colour cues from {source}'
    else:
        cues = PALETTE_CUES[track]
        text += f'\n  lighting: {len(cues)} hand-written colour cues'
    preview, description = BRIEFINGS[track]
    from .cover import cover_for

    # gunkata/covers/KEY.png when there is one, else a default made from the title and the opening colours.
    cover, made = cover_for(track, SONGS[track][0], stage, phases)
    if made:
        text += f'\n  cover: {made}'
    events = tuple(sorted(set(stage.events) | set(chart.events)))
    enemy_set = MODKIT_ENEMY_SETS.get(track, ENEMY_SETS[track]) if modkit else ENEMY_SETS[track]
    packs = ()
    if modkit:
        from . import packkit

        # Every pack is read and checked by the kit's own reader here: a level never builds with a pack the kit
        # would refuse, or with an enemy set no pack of its own provides.
        try:
            packs = tuple(packkit.resolve(LEVEL_PACKS.get(track, ()), enemy_set, key=track))
        except packkit.PackKitError as error:
            raise ValueError(f'Enemy packs: {error}') from error
        if packs:
            text += '\n  enemy packs: ' + ', '.join(f"{pack['id']} {pack['version']}" + (' (built in)' if pack['builtin'] else '')
                                                    for pack in packs)
    stage = replace(stage, events=events, enemy_set=enemy_set, packs=packs,
                    preview_time=preview, description=description,
                    palette_cues=cues, cover=cover)
    return charts[difficulty].draft(phases), stage, text


# Levels written as modules of gunkata/levels/ (python3 -m gunkata new-level) join the registries above.
from .levels import install as _install_levels  # noqa: E402

_install_levels()

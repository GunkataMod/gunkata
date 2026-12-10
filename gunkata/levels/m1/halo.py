"""Ring Assault, method take 1: a fresh chart, written from the music map and the world's places alone.

Selected by GUNKATA_HALO_CHART=m1; the level's default chart, title and version are unchanged. The world, its set
pieces and its staged arrivals (carriers' bays, barricades, the hall's wall bays, the shaft's ledges, the walker's
belly, its beam and lance, the sentinels' volley) are the level's own; this chart only says who arrives where and when.

The take in a sentence: a mixed-range level that fights close in the vault, the hall and beside the walker, and
shoots out and up on the beach, the landing zone and the bridge of light. Close enemies are there to be punched:
they come out of doorways, wall bays and the canyon's sides a column off the lane, mostly on the kick and the snare,
in runs, and in the body passages the body leans into them (lean, then punch). Nobody pops up close in front of the
player; the only close enemy straight ahead is the heavy that answers the walker's hit.

Verbs: leans (two slaloms and a held lean), ducks under what the world throws across the lane, and a short run of
shield guards on each drum fill that hands one section to the next. One squeeze of two gates, in the hall.
Behaviours: runners (most), runners that stop and shoot close up, standing sentries on ledges and in doorways,
pop-ins from cover that fire early when they are far and high, and drops from the carriers and the walker.

Bars are 1-based, as the repo counts them; beats inside a phrase are quarters (`P`) or eighths (`E`). The song:
  1-2 an opening hit; 3-20 the chant, no drums, quiet; 21-36 the strings, no drums; 37-51 the first break
  (kick 1 and 3-and, snare 2 and 4, a bass stab on the and of 1); 52 a fill; 53-66 the theme at full level, no
  drums; 67-68 a snare build into a fill; 69-84 the drop; 85 a cut; 86-100 the break again, thinner; 101-108 a
  hush; 109-110 a kick roll; 111-114 a drumless build; 115 a hit; 117-130 the break back (the stomp); 131 a cut;
  132 a fill; 133-164 the last drop, the first drop's music again, fading from 158.
"""
from ...chartkit import Chart
from ..halo_chart import SPEED, _finish, _kit, far


def chart(duration):
    c, P, bay, _cover, _alcove, _pad, belly, beam, volley, lance = _kit(duration)
    c.pop_lead = 0                                       # a pop-in appears on the beat it is written on
    c.side_entry = False                                 # runners come down the route from ahead, not through the walls
    E = lambda bar, tokens: P(bar, tokens, step=.5)      # one bar in eighths

    def spot(shot, col):
        appears = c.time(shot - c.pop_lead)
        return appears, col * 3.0, appears * SPEED + 12.0

    def cover(bar, beat, col, kind='n', seq='bs'):
        """Somebody who steps out from behind an energy barricade."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, col, 0, kind, 'M', seq)
        c.covers.append(spot(shot, col))

    def alcove(bar, beat, side, kind='n', seq='bs'):
        """Somebody who steps out of a wall bay of the hall, two columns out."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, 2 * side, 0, kind, 'M', seq)
        appears, _, z = spot(shot, 2 * side)
        c.alcoves.append((appears, side, z))

    def pad(bar, beat, col, kind='n', seq='stE'):
        """A sentry on a ledge of the shaft wall, level with the bridge (it stands still: there is no floor to run on)."""
        shot = c.bar(bar, beat)
        Chart.foe(c, shot, col, 0, kind, 'M', seq)
        _, x, z = spot(shot, col)
        c.pads.append((x, 0.0, z))

    # ================================================================ THE CHANT, ON THE BEACH (3-20)
    # No drums and little to hear but the chant's swells. One target at a time on a whole beat, every other bar or so,
    # out from behind the wrecks on the left and up on the cliff on the right; the quietest bars stay empty.
    c.section('Beach', c.bar(3))
    P(4, '. . . n-1:bs')
    P(6, 'n+1:bs . . .')
    P(7, '. . n-2^:once .')
    P(9, 't0:bs . . .')                                  # the first swell: a Tough in the middle distance
    P(10, '. . nF+2^:bsE .')                             # high on the cliff, far off
    P(12, '. . . n+2:bs')
    P(13, 'n-2:bs . . .')
    P(14, '. . . n+1^:stE')
    P(15, 'n+2&n-2 . . .')                                   # a runner along the shore
    P(18, 'n-1:bs&n+1:bs . . .')                         # the second swell: one each side
    P(19, '. . nF0^^:bsE .')
    # 20: empty, before the strings

    # ================================================================ THE STRINGS, THE LANDING ZONE (21-36)
    # The strings' chord on each bar head, a pickup on the 4. A carrier drops three on the beat after the strings'
    # hit (21); then one arrival on the head and one on the 4 or the 3: runners out of the gatehouses and along the
    # ledges, out from behind barricades, the first close ones a column to the side. The strings hold a chord (28-29):
    # the body holds a lean one way, then the other, with somebody on the side it went to.
    c.section('Landing zone', c.bar(21))
    bay(1, 21, 2, 'n-1')
    bay(1, 21, 2, 'c0')
    bay(1, 21, 2, 'n+1')
    P(22, 'n-2:stE . n+2^:once .')
    P(23, 'n+1 nN-1:rss . t-1^:once')
    P(24, 'nN+1:rss n+2 . n-1&n+1')
    P(25, 'n+2 . n+1 n-1')
    cover(26, 1, -2)
    P(26, '. . . c+1')
    P(27, 'nN-1:rss . n-1 n-2:stE')
    P(28, '|R |R |R&n-2^:stE .')
    bay(2, 29, 1, 't+1')
    P(29, '. |L |L&n+1 .')
    bay(2, 30, 1, 'n-1')
    bay(2, 30, 1, 'n+1')
    P(30, '. . n-1&n+1 .')
    cover(31, 1, 2, 't')
    cover(31, 4, -1)
    P(31, '. . n+1&n-1 .')
    P(32, 'nN-1:rss . t+1 n+2')
    P(33, 'n+1 . n-1 n-2^:once')
    P(34, 'n-1&n+1 . t0 n+1')
    P(35, 'n-2 . t+2 n-1&n+1')
    # 36: empty, before the drums come in

    # ================================================================ THE FIRST BREAK (37-51)
    # The drums lead: kick on 1 and 3-and, snare on 2 and 4, the bass's stab on the and of 1. The section opens on a
    # high far group firing early; then one to three a bar on the kick, the snare and the stab, close ones a column
    # out among them; a heavy on the section's return (45); a third carrier drops two (46). The body comes in as
    # single leans (41-44), then a held lean right (46-47), left (48), right again (49-51) with a target on the side
    # it went to, and close ones standing just short of the vault's gate.
    c.section('First break', c.bar(37))
    P(37, 'nF-2^^:bsE&nF0^^:bsE&nF+2^^:bsE . . .')
    E(38, '. n+2^:once t-1 . . . nN+1:rss .')
    P(39, 'nN-1 . nN+1 n+2^:once')
    P(40, 'n-2&n+2 . t+1 nN-1:rss')
    P(41, 'nN+1 . |L n+2^:bs')
    E(42, '|L . t+1 . . n-2^:stE nN+1 .')
    E(43, '. . nN-1:rss . . n+1 . .')
    P(44, 'nN-1 t+1 . |L&n+2^:once')
    P(45, 'c+1 . . .')
    bay(4, 46, 1, 'n-1')
    bay(4, 46, 3, 't-1')
    P(46, '. . . |R')
    P(47, '|R . n-2^:once |R')
    P(48, '. |L n+1 |L')
    P(49, 'n-2 |R . nN-1:rss')
    P(50, '|R&n-1:stE . tN+1:rss .')
    P(51, '. tN-1:stE . |R')
    # 52, the fill (kick out), is left to the gate opening: a guard there would run through it, and one later would
    # run through the vault's first pillars.

    # ================================================================ THE VAULT (53-60): THE FIRST SLALOM
    # The theme at full level with no drums. Pillars every two beats on whole beats, two on one side then two on the
    # other (a pillar never stands between the body and the one it leans to). Twice a sentry stands in a doorway of
    # the corridor where the body leans to, on the first pillar of a pair: lean, then punch (or shoot point blank).
    # Two bars of shooting in the middle.
    c.section('Vault', c.bar(53))
    P(53, '|R&nN-1:stE . |R .')
    P(54, '|L . |L n-1^:once')
    P(55, '|R&n-1^:stE . |R .')
    P(56, 'n-1&n+1 . . .')
    P(57, 'n-1 . n-1^:once .')
    P(58, '|R&nN-1:stE . |R .')
    P(59, '|L . |L n-1^:stE')
    P(60, '|R . n0^:stE n0^:bs')

    # ================================================================ THE BRIDGE OF LIGHT (61-68)
    # Out over the shaft: no floor beside the lane, so sentries on the shaft's ledges and on the builders' spans,
    # pop-ins firing early when far. The body rests (one lean); the fill at 68 brings two guards, hands in
    # turn.
    c.section('Light bridge', c.bar(61))
    P(61, 'nF0^^:bsE . . .')
    pad(61, 4, -2)
    pad(62, 1, 2, 't')
    P(62, '. . n-1^:once .')
    pad(63, 1, -2)
    pad(63, 1, 2)
    P(63, '. . t0 |L')
    P(64, '. n-1^:stE&n+1^:stE . .')
    pad(64, 4, -2)
    P(65, 'c0 . . n-2^:stE')
    pad(66, 1, 2, 't')
    P(66, '. . n0 .')
    pad(67, 3, 2)
    P(67, 'n0 . . .')
    E(68, 's-- . . s++ . . . .')

    # ================================================================ THE DROP, ON THE BRIDGE (69-84)
    # The loudest music: drums, and the stab on the and of 1. A heavy down the bridge on the drop's first snare;
    # then one to three a bar up on the spans and on the shaft's ledges, the aim stepping side to side. The second
    # statement (77-80) keeps the anchors with new kinds and sides. Then a held lean (81-82), right then left, a
    # sentry on the side the body went to as it begins; the last two bars empty (the far gate is still shut).
    c.section('The drop', c.bar(69))
    P(69, '. c0 . .')
    E(70, '. . n-2^:once . . . . n+2^:bsE')
    pad(71, 1, -2)
    pad(71, 1, 2, 't')
    P(71, '. . . t0^:stE')
    pad(72, 1.5, 2)
    E(72, '. . . . t-1^:stE . n0^:bs .')
    P(73, 'nF+2^^:bsE . n0^^:stE n-1^:stE')
    P(74, '. n0 . n-1^:stE')
    pad(74, 3, 2, 't')
    E(75, 'n-2^:once . . . . n+1^:stE . .')
    P(76, '. t0 . .')
    pad(77, 2, -2, 't')
    pad(77, 2, 2, 't')
    E(78, '. . t+2^:stE . . . . n-2^:bsE')
    pad(79, 1, -2, 't')
    P(79, '. . . n0^:stE')
    pad(80, 1.5, 2)
    pad(80, 3, -2, 't')
    E(80, '. . . . . . n+1^^:stE .')
    P(81, '. |L&n+1^:stE |L |L')
    P(82, '. |R&n-1^:stE |R |R')
    # 84-85: empty (beyond the far gate, still shut, nobody is to be seen; the cut)

    # ================================================================ THE HALL OF SENTINELS (86-100)
    # Inside again, and close. The drums come back on the 3-and: under the sentinels' beam. Then a run of close ones
    # down the hall on the kick and the snare, side to side, to punch or shoot point blank: a heavy first, the squeeze
    # (88-89) with a close one a beat past each gate. Then bays opening two columns out, the roof hatch letting three
    # down (95), air, a Tough standing in the hall as the break falls away.
    c.section('Hall of sentinels', c.bar(86))
    volley(86, 3.5)
    P(87, 'cN-1:rss . . .')
    P(88, '|G nN+1:stE . .')
    P(89, '|G nN-1:stE . nN+1:rss')
    P(90, 'nN-1:rss . . nN+1:rss')
    P(91, 'nN-1:rss . . nN+1:rss')
    alcove(92, 1, 1)
    P(92, '. . nN-1:rss .')
    alcove(93, 1, -1, 'c')
    P(93, '. . n+1&n-1 .')
    P(94, 'nN+1:rss . t-1 .')
    P(95, 'n-1:drop&n0:drop&n+1:drop . . .')
    # 96: air
    P(97, '. t+1:stE . n-2')
    alcove(98, 1, 1)
    P(98, '. . . nN-1:rss')
    P(99, 'n-2^:bs . . .')
    P(100, '. . n+1 .')

    # ================================================================ THE CONTROL ROOM, THE HUSH (101-108)
    # No drums, the music falls away: one target a bar or so from behind the room's terminals, a Tough on the swell.
    c.section('Control room', c.bar(101))
    P(101, 'n+1:bs . . .')
    P(102, 'n-2:bs . . .')
    P(103, '. . n-1:bs .')
    P(104, '. . n+2:bs .')
    P(105, '. . t+1:bs .')

    # ================================================================ THE WALKER COMES (109-116)
    # A pair high and far as the kicks roll in; down, and a close one, on the roll. The drumless build: a sweep, one target a
    # beat walking left to right across the canyon, quicker in its last bar; the bar before the hit empty; the hit
    # answered by the one heavy that comes straight at the player, close: punch it.
    c.section('The walker comes', c.bar(109))
    P(109, 'nF-1^^:bsE&nF+1^^:bsE . . .')
    P(110, '_ nN+1:rss n-1 .')
    P(111, '. . n-2:bs n-1:bs')
    P(112, 'n0:bs . n+1:bs .')
    P(113, 'n+2:bs . n+1^:bs n+2^:bs')
    # 114: empty
    P(115, 'cN0:stE . . .')
    # 116: holds its breath (the heavy stands in the lane: nothing may rise here)

    # ================================================================ BESIDE THE WALKER (117-132): THE SECOND SLALOM
    # The stomp. Down under the first hit; then pillars on the kick and the snare, side to side never quicker than two
    # beats; three times a close runner out of the canyon's side on the side the body goes, at the lean. The walker
    # plants a beam on the right half (123: lean away), a bar of shooting between the halves, its beam across the lane
    # (129: duck). The cut (131) empty; the fill (132) brings three guards, hands changed.
    # (The fills grow: none at 52, where the vault's gate and pillars leave no room, two at 68, three at 132.)
    c.section('Beside the walker', c.bar(117))
    P(117, '_ . . .')
    E(118, '|R&nN-1:rss . . . . |L . .')
    P(119, 'n-2 |R . |L')
    P(120, '. nN-1:rss . |L')
    E(121, '|L&nN+1:rss . . . . |R . .')
    P(122, '. |L . |R')
    lance(123, 1, 1)
    P(123, '. . nN-1:rss .')
    P(124, 'n-1 . n-2^:stE .')
    E(125, '|R . . . . |L&nN+1:rss . .')
    P(126, '. |R . |L')
    P(127, '. . . nN+1:rss')
    P(128, '. . . |L')
    beam(129, 1)
    P(129, '. |R . nN-1:rss')
    P(130, '. n-2^:bs . |R')
    # 131: the cut, empty
    E(132, 's0 . . s-- . . s++ .')

    # ================================================================ UNDER THE WALKER, AND THE ESCAPE (133-164)
    # The first drop's music again, its anchors kept, a new job each time. Under the walker: its crew
    # dropping out of the belly on the drop's rhythm (133-135); out from under, a heavy. Next statement: close ones
    # take the anchors, two heavies a column out (141-144). Last: the body comes in, the vault's slalom of held pairs
    # again with runners to lean into (149-152); a held lean (155-156); a wall of three as the dropship comes (157);
    # two bars of side-to-side leans; down once; sparse targets to the last kick.
    c.section('Under the walker', c.bar(133))
    belly(133, 2, 't0')
    belly(134, 2, 'n-1')
    belly(134, 4.5, 'n+1')
    P(135, 'n-1&n+1 . . nN+1:rss')
    E(136, '. t+1^:once . . n-1^:bsE . . .')
    P(137, 'nF-2^:bsE . c0 n+1^:bs')
    P(138, '. n+1 t-1 nN-1:rss')
    c.section('Out from under', c.bar(139))
    E(139, 'c0 . . . . n+2:bs . .')
    # 140: air
    P(141, 'cN-1:rss . . n+1')
    E(142, '. . nN+1:rss . . . . n-2^:bsE')
    P(143, 'cN-1:rss . . nN+1:rss')
    E(144, '. n+2^:stE . . t0 . . .')
    c.section('Escape', c.bar(145))
    P(145, 'nF+1^^:bsE&nF-1^^:bsE . n-1 .')
    P(146, '. n-2 t+2&t-2 n+1^:once')
    E(147, 'n+1^:once . . . . t-1 . .')
    P(148, 'n-1 nN+1:rss . .')
    P(149, '|R&nN-1:rss . |R .')
    E(150, '. . |L . . |L . .')
    P(151, '. |R&nN-1:rss . |R')
    P(152, '. |L . n+1')
    P(153, 'n+2^:stE |L t-2&t-1 .')
    # 154: air
    P(155, 'n+1:stE&n+2:stE |L . |L')
    P(156, '. |L |L&n+2^:stE .')
    P(157, 'n-2^:bsE&n+1&n+2^:bsE . . .')
    # 158: air
    P(159, '|L . |R .')
    P(160, '|L . |R .')
    P(161, '_ . . .')
    P(162, '. t-1 . nN+1:rss')
    P(163, 'n-2 . n+1&n-1 .')
    P(164, 'nN-1:rss . t+1:stE .')
    return _finish(c)

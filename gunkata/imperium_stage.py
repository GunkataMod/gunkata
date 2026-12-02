"""Stage the Imperial models in the Scrap Basilica: placements, motion and cues.

Times are seconds in the recording. The player rides the rail at 3 m/s, so a
prop that should be beside the player at time t sits at z = 3 t.

Restarts (docs/worlds.md, "Set pieces must survive a restart"): each visible change is its own event at its own
song time, on its own node, with no wait inside a script: each shot of a Warhound's guns, the gate Warhound's
stomp and its crouch, the bursts after a hit. Long continuous motions (a flight, a walk, a slow turn) stay one
script. Nothing is put back after a wait: each part ends where its motion leaves it.
"""
from math import asin, atan2, cos, degrees, radians, sin

from .imperium import ANKLE, HIP, KNEE, banner, palette, thunderhawk, titan
from .modelkit import BODY, GLOW, INVERT, PAINT_RED, Node, _apply, _mul, euler, prop

SPEED = 3.0

HAWK_ARRIVES = 189.60       # the drums have just stopped
HAWK_BREAKS = 201.607       # the downbeat after the snare roll, the biggest hit in the recording
HAWK_SIGNAL, HAWK_BREAK_SIGNAL = 'ImperiumHawkInbound', 'ImperiumHawkBreaks'
# What brings it down: a missile from the rubble on the right flank, launched on the first snare of
# the roll and in the air for three beats. Metres from the Thunderhawk's placement (the player is
# fifteen behind it on the hit); the strike is a point on the hull's belly, in the craft's own frame.
MISSILE_SIGNAL = 'ImperiumHawkMissile'
MISSILE_FLIGHT = 1.2
MISSILE_FROM = (11.0, 1.5, -7.0)
MISSILE_STRIKES = (.6, 2.2, -2.2)
MISSILE_LENGTH, MISSILE_SCALE = 2.4, 1.35
STRIDER_WALKS = 153.645     # beat 384: a foot comes down on every other beat from 386, with the half-time snare
STRIDER_SIGNAL = 'ImperiumStriderWalks'
STRIDER_Z = 486             # where it crosses the road
GATE_TITAN_AT = 231.0       # the player passes between its legs here
GATE_TITAN_SIGNAL = 'ImperiumGateTitanFires'
GATE_TITAN_SCALE = 1.3
# The boss passage (bars 139-145). The gate Warhound's guns open on the downbeat of bar 139 and fire
# once a bar: the bolter on beat 1, the plasma gun on beat 3. It plants its left foot in the lane
# (a pillar), drops onto its haunches so the ram bar under its hull is across the lane (a duck), and
# is blown apart behind the player on the two-handed strike that ends the passage.
BOSS_FIRE = 220.797         # bar 139 beat 1
BOSS_STOMP = 224.805        # bar 141 beat 3: the foot lifts, and is down 0.4 s later
BOSS_CROUCH = 225.607       # bar 142 beat 1: the hull comes down
BOSS_PILLAR = 229.622       # bar 144 beat 3: the player passes the planted foot
BOSS_DUCK = 230.426         # bar 145 beat 1: under the ram bar
BOSS_DEATH = 231.232        # bar 145 beat 3: both hands, and it goes up behind you
BOSS_SIGNAL, BOSS_DEATH_SIGNAL = 'ImperiumGateTitanStomps', 'ImperiumGateTitanDies'
BOSS_SINK = 2.82            # model metres the hull drops: the ram bar's underside ends at the duck bar's
BOSS_RIDERS_Y = 2.19        # the top of the ram bar once it is down (1.39 m underside + 0.8 m): two gunners stand on it
BOSS_CROUCH_SIGNAL = 'ImperiumGateTitanCrouches'      # the hull comes down: its own event (no wait after the stomp)
BOSS_BURST_SIGNAL = 'ImperiumGateTitanWreckBursts'    # the thrown pieces land, in bursts
BOSS_BURST_AFTER = .98
STRIDER_SHOTS, GATE_SHOTS, SHOT_GAP, PLASMA_LAG = 6, 7, 1.6, .8


def shot_signal(signal, label, shot):
    """The event of one shot of one arm (`label` 'R' the bolter, 'L' the plasma gun)."""
    return f'{signal}{label}{shot}'


def shot_events(signal, fired, shots):
    """[(seconds, event id)] of every shot of both arms of a Warhound whose guns open at `fired`."""
    return [(round(fired + lag + shot * SHOT_GAP, 4), shot_signal(signal, label, shot))
            for label, lag in (('R', 0.0), ('L', PLASMA_LAG)) for shot in range(shots)]


def clear_of(z, margin=6.0):
    """The moment the player is `margin` metres past `z`."""
    return (z + margin) / SPEED


def _placement(name, x, y, z, yaw=0, scale=1.0):
    half = radians(yaw) / 2
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,{sin(half):.6g},0,{cos(half):.6g}',
            'scale': f'{scale:.4g},{scale:.4g},{scale:.4g}'}


def _find(node, name):
    if node.name == name:
        return node
    for child in node.children:
        found = _find(child, name)
        if found:
            return found
    return None


# --------------------------------------------------------------------------
# Thunderhawk: a long head-on approach, then a missile hits it and it comes apart
# --------------------------------------------------------------------------
def hawk_prop(modkit=False):
    root = thunderhawk(modkit)
    craft = _find(root, 'HawkCraft')
    approach = HAWK_BREAKS - HAWK_ARRIVES
    # It crosses the open left flank, banks in over the road and is hit just short of the breach.
    far, mid, over = (-170, 70, 90), (-40, 20, 30), (0, 8, 0)
    headings = ((-9, -64, 14), (-6, -58, 6), (2, -52, -4), (8, -45, -12))
    craft.rot = euler(*headings[0])
    # A wrapper carries the flight path so the bank can run on the craft at the same time.
    flight = Node('HawkFlight', at=far)
    root.children.remove(craft)
    root.children.append(flight)
    flight.children.append(craft)
    # One flight, the long approach and the drift after the hit; nothing is put back after it.
    script = [('T', far, mid, approach * .62), ('T', mid, over, approach * .38), ('T', over, (3, 7, -1), 2.2)]
    flight.tween(HAWK_SIGNAL, script)
    script = [('R', headings[0], headings[1], approach * .62), ('R', headings[1], headings[2], approach * .38),
              ('R', headings[2], headings[3], 2.2)]
    craft.tween(HAWK_SIGNAL, script)
    # Where each section rests in the craft's frame, where it comes down beside the
    # trench (metres right and ahead of the break point), and how far it tumbles.
    throws = {
        'HawkNose': ((0, 4.2, -9.2), (10.5, -4), (65, -25, 40)),
        'HawkMid': ((0, 4.2, -.5), (-9.5, 1), (-20, 35, -75)),
        'HawkTail': ((0, 4.6, 8.6), (-15, 6), (-50, -30, 60)),
        'HawkWingL': ((-7.2, 5.0, 5.2), (-24, -3), (30, 80, 110)),
        'HawkWingR': ((7.2, 5.0, 5.2), (20, 4), (-40, -70, -115)),
    }
    yaw = radians(headings[2][1])
    for name, (rest, (right, ahead), tumble) in throws.items():
        section, spin = _find(root, name), _find(root, name + 'Spin')
        # Undo the craft's heading so the landing spots are given in road terms.
        land = (cos(yaw) * right - sin(yaw) * ahead, -over[1] + .5, sin(yaw) * right + cos(yaw) * ahead)
        arc = tuple((a + b) / 2 + (0, 3.0, 0)[i] for i, (a, b) in enumerate(zip(rest, land)))
        script = [('T', rest, arc, .8), ('T', arc, land, 1.1)]
        section.tween(HAWK_BREAK_SIGNAL, script)
        half = tuple(v / 2 for v in tumble)
        script = [('R', (0, 0, 0), half, .8), ('R', half, tumble, 1.1)]
        spin.tween(HAWK_BREAK_SIGNAL, script)
    # The hit itself: a fireball that swells and collapses amidships.
    blast = craft.child('HawkBlast', at=(0, 5, 0), scale=.01)
    blast.shape(INVERT).dome((0, 0, 0), (5.5, 5.5, 5.5), sides=8, bands=4, sweep=180)
    blast.shape(GLOW).dome((0, 0, 0), (3.2, 3.2, 3.2), sides=6, bands=3, sweep=180)
    tiny, full = (.01, .01, .01), (1, 1, 1)
    blast.tween(HAWK_BREAK_SIGNAL, [('S', tiny, full, .16), ('S', full, (1.5, 1.3, 1.5), .35),
                                    ('S', (1.5, 1.3, 1.5), tiny, .5)])
    _missile(root, tuple(a + b for a, b in zip(over, _apply(euler(*headings[2]), MISSILE_STRIKES))))
    return prop('ImperiumThunderhawk', root)


def _missile(root, strike):
    """The missile that hits the Thunderhawk at `strike` as HAWK_BREAK_SIGNAL fires, and the flash there.

    It waits out of sight below the field, jumps to its launch point on its own cue and is gone on
    the hit. Its trail is a ribbon laid from the launch point that grows at the missile's own speed
    and thins away after the hit.
    """
    path = tuple(b - a for a, b in zip(MISSILE_FROM, strike))
    reach = sum(v * v for v in path) ** .5
    aim = tuple(v / reach for v in path)
    rot = euler(x=degrees(asin(aim[1])), y=degrees(atan2(-aim[0], -aim[2])))      # the nose is local -z
    burn = reach - MISSILE_LENGTH * MISSILE_SCALE                                 # how far the tail travels
    end = tuple(a + v * burn for a, v in zip(MISSILE_FROM, aim))
    away = (70.0, -30.0, -20.0)
    tiny, full = (.001, .001, .001), (1, 1, 1)

    missile = root.child('HawkMissile', at=away, rot=rot, scale=MISSILE_SCALE)
    body, glow = missile.shape(BODY), missile.shape(GLOW)
    body.tube((0, 0, -.1), (0, 0, -1.9), .2, sides=6)
    body.tube((0, 0, -1.9), (0, 0, -MISSILE_LENGTH), .2, .03, sides=6)            # warhead
    missile.shape(INVERT).tube((0, 0, -1.55), (0, 0, -1.75), .215, sides=6)       # a band behind the warhead
    for turn in (0, 90):
        body.box((0, 0, -.4), (.9, .04, .6), taper=(.5, 1), rot=euler(z=turn))    # fins
    glow.lathe((0, 0, -.15), (0, 0, 1.5), ((0, .2), (.2, .42), (1, .04)), sides=6)   # exhaust
    missile.shape(INVERT).lathe((0, 0, 0), (0, 0, .7), ((0, .12), (.3, .22), (1, .03)), sides=5)
    missile.tween(MISSILE_SIGNAL, [('T', away, MISSILE_FROM, .01), ('T', MISSILE_FROM, end, MISSILE_FLIGHT),
                                   ('T', end, away, .01)])

    trail = root.child('HawkMissileTrail', at=MISSILE_FROM, rot=rot, scale=.001)
    for turn in (0, 90):
        trail.shape(GLOW).box((0, 0, -burn / 2), (.5, .05, burn), rot=euler(z=turn))
    trail.tween(MISSILE_SIGNAL, [('S', (1, 1, .001), full, MISSILE_FLIGHT),
                                 ('S', full, (.001, .001, 1), .55), ('S', (.001, .001, 1), tiny, .01)])

    puff = root.child('HawkMissileLaunch', at=MISSILE_FROM, scale=.001)
    puff.shape(INVERT).dome((0, 0, 0), (1.3, 1.1, 1.3), sides=6, bands=3, sweep=180)
    puff.shape(GLOW).dome((0, 0, 0), (.7, .6, .7), sides=6, bands=3, sweep=180)
    puff.tween(MISSILE_SIGNAL, [('S', tiny, full, .06), ('S', full, (1.4, 1.4, 1.4), .2),
                                ('S', (1.4, 1.4, 1.4), tiny, .3)])

    # The hit: a white-hot burst on the hull where the nose goes in, swelling as the sections start to part.
    flash = root.child('HawkMissileHit', at=strike, scale=.001)
    flash.shape(GLOW).dome((0, 0, 0), (1.5, 1.5, 1.5), sides=6, bands=3, sweep=180)
    flash.shape(INVERT).dome((0, 0, 0), (2.3, 2.3, 2.3), sides=8, bands=3, sweep=180)
    for index in range(6):
        spike = euler(x=20 + 55 * (index % 3), y=60 * index, z=0)
        flash.shape(GLOW).tube((0, 0, 0), (0, 0, -3.6), .34, .02, sides=4, rot=spike)
    flash.tween(HAWK_BREAK_SIGNAL, [('S', tiny, full, .05), ('S', full, (1.8, 1.8, 1.8), .25),
                                    ('S', (1.8, 1.8, 1.8), tiny, .35)])


# --------------------------------------------------------------------------
# Warhound titans
# --------------------------------------------------------------------------
def _sink(node, name):
    """A child of `node` at no offset that takes over its shapes and children: a joint inside a joint, so a
    second motion of the same part can be a node (and an event) of its own."""
    inner = Node(name)
    inner.shapes, node.shapes = node.shapes, {}
    inner.children, node.children = node.children, []
    node.children.append(inner)
    return inner


def _fire(arm_node, signal, label, shots):
    """One heavy recoil per shot: a kick and a slow return (0.7 s), each shot its own event (`shot_signal`) on its
    own joint, nested inside the arm (turns about x add): the arm itself kicks on the first shot.

    Quick small recoils several times a second read as a glitching model, not as gunfire.
    """
    rest, kick = (9, 0, 0), (-7, 0, 0)
    arm_node.tween(shot_signal(signal, label, 0), [('R', rest, kick, .1), ('R', kick, rest, .6)])
    joint = arm_node
    for shot in range(1, shots):
        joint = _sink(joint, f'{arm_node.name}Shot{shot}')
        joint.tween(shot_signal(signal, label, shot), [('R', (0, 0, 0), (-16, 0, 0), .1), ('R', (-16, 0, 0), (0, 0, 0), .6)])


# Where each arm's fire leaves the barrel, in the arm's own frame, and how thick it is.
MUZZLES = {'L': ((0, -2.2, -6.9), 1.0), 'R': ((0, -2.2, -6.1), .62)}
TRACER_REACH, TRACER_TIME = 42.0, .25      # model metres: the Warhounds are placed at 1.25 and 1.3 scale


HIDE = (0.0, -240.0, 0.0)       # where a flash or tracer waits between shots: far below the field, never drawn


def _shots(node, name, signal, label, shots, steps):
    """A chain of shot joints inside `node`, one per shot, each on that shot's event: `steps(here)` is the joint's
    script given the move that brings the part up from HIDE to the muzzle. Every script ends where it began, so
    only the joint of the shot under way moves the part. -> the innermost joint, to carry the part's shapes."""
    joint = node
    for shot in range(shots):
        joint = joint.child(f'{name}Shot{shot}')
        joint.tween(shot_signal(signal, label, shot), steps(f'{name}Shot{shot}'))
    return joint


def _gunfire(root, label, signal, shots):
    """A muzzle flash and a tracer bolt for one arm, in step with `_fire`. Each part is drawn once and waits far
    below the field (HIDE); for each shot a joint of its own, on that shot's event, brings it up to the muzzle,
    flashes or flies it, and takes it back down (no wait inside a script, no node on two events).

    Both hang from the torso beside the arm, not from the arm: the recoil dips the barrel
    sixteen degrees, and a bolt riding on it would be swung down toward the road.
    """
    arm, torso = _find(root, 'TitanArm' + label), _find(root, 'TitanTorso')
    muzzle, bore = MUZZLES[label]
    mount = torso.child('TitanFire' + label, at=arm.at, rot=euler(x=9))
    tiny, full = (.001, .001, .001), (1, 1, 1)
    hidden = tuple(m + h for m, h in zip(muzzle, HIDE))
    up = tuple(-h for h in HIDE)

    flash_base = mount.child('TitanFlash' + label, at=hidden)
    flash = _shots(flash_base, 'TitanFlash' + label, signal, label, shots, lambda name: [
        ('S', full, tiny, .01), ('T', (0, 0, 0), up, .01), ('S', tiny, full, .04), ('S', full, tiny, .08),
        ('T', up, (0, 0, 0), .01), ('S', tiny, full, .01)])
    flash.shape(INVERT).dome((0, 0, 0), (bore * 2.6, bore * 2.6, bore * 1.6), sides=8, bands=3, sweep=180)
    flash.shape(GLOW).lathe((0, 0, .4), (0, 0, -bore * 6), ((0, bore * 1.3), (.25, bore * 1.7), (1, .05)), sides=6)

    reach = (0.0, 0.0, -TRACER_REACH)
    gone = tuple(u + r for u, r in zip(up, reach))
    tracer_base = mount.child('TitanTracer' + label, at=hidden)
    tracer = _shots(tracer_base, 'TitanTracer' + label, signal, label, shots, lambda name: [
        ('T', (0, 0, 0), up, .02), ('T', up, gone, TRACER_TIME), ('T', gone, (0, 0, 0), .02)])
    bolt, sheath = tracer.shape(GLOW), tracer.shape(INVERT)
    if label == 'L':
        # Plasma: one fat bolt with a hot head.
        bolt.lathe((0, 0, 0), (0, 0, -7.5), ((0, .12), (.55, .55), (.9, .62), (1, .2)), sides=6)
        sheath.dome((0, 0, -7.0), (.9, .9, 1.3), sides=6, bands=3, sweep=180)
    else:
        # Mega-bolter: a burst of short streaks from both barrel clusters.
        for dx, lead in ((-.74, 0), (.74, 2.2)):
            for index in range(3):
                z = -lead - index * 4.2
                bolt.tube((dx, 0, z), (dx, 0, z - 2.6), .17, .22, sides=5)
                sheath.tube((dx, 0, z - 2.6), (dx, 0, z - 3.0), .26, .1, sides=5)


def _volleys(root, signal, shots):
    """Both arms fire in turn, once every SHOT_GAP seconds: the bolter first, the plasma gun PLASMA_LAG behind it.
    The events are `shot_events(signal, fired, shots)`."""
    for label in ('R', 'L'):
        _fire(_find(root, 'TitanArm' + label), signal, label, shots)
        _gunfire(root, label, signal, shots)


def strider_prop(modkit=False):
    """A Warhound that strides across the battlefield beside the route, firing as it goes."""
    root = titan(modkit)
    walker = _find(root, 'TitanWalker')
    step, stride = .8, 5.4                     # two beats per footfall at 150 BPM
    steps = 14
    path, here = [], (0.0, 0.0, 0.0)
    for index in range(steps):
        rise = (here[0], .35, here[2] - stride * .5)
        land = (here[0], 0, here[2] - stride)
        path += [('T', here, rise, step * .5), ('T', rise, land, step * .5)]
        here = land
    walker.tween(STRIDER_SIGNAL, path)          # one walk, a continuous motion; it ends where it stops
    for label, phase in (('L', 0), ('R', 1)):
        leg, shin = _find(root, 'TitanLeg' + label), _find(root, 'TitanShin' + label)
        swing, shin_swing = [], []
        fore, aft = (20, 0, 0), (-17, 0, 0)
        a, b = (aft, fore) if phase == 0 else (fore, aft)
        # Legs start neutral, then alternate a quick reach with a slow push.
        swing.append(('R', (0, 0, 0), a, step * .5))
        shin_swing.append(('R', (0, 0, 0), (8, 0, 0), step * .5))
        for index in range(steps):
            swing.append(('R', a, b, step))
            lift = (-16, 0, 0) if (index + phase) % 2 == 0 else (8, 0, 0)
            shin_swing += [('R', (8, 0, 0), lift, step * .5), ('R', lift, (8, 0, 0), step * .5)]
            a, b = b, a
        leg.tween(STRIDER_SIGNAL, swing)
        shin.tween(STRIDER_SIGNAL, shin_swing)
    torso = _find(root, 'TitanTorso')
    # It walks across the road ahead; the torso swings round to watch the player go by.
    script = [('R', (-9, 0, 0), (-9, 35, 0), 3.2), ('R', (-9, 35, 0), (-7, 70, 0), 4.8),
              ('R', (-7, 70, 0), (-9, 95, 0), 3.2)]
    torso.tween(STRIDER_SIGNAL, script)
    _volleys(root, STRIDER_SIGNAL, STRIDER_SHOTS)
    return prop('ImperiumWarhoundStrider', root)


def _leg_pose(side, target, start=(0.0, 0.0, 0.0)):
    """Hip pitch, hip roll and knee pitch (degrees) that put a Warhound's ankle at `target`.

    `target` is in the walker's frame, model metres. Solved numerically from `start`, so the
    knee stays on the side it was on. Also returns the foot's Euler angles that keep it flat.
    """
    hip = (side * HIP[0], HIP[1], HIP[2])
    knee = (side * KNEE[0] - hip[0], KNEE[1] - hip[1], KNEE[2] - hip[2])
    ankle = (0, ANKLE[1] - KNEE[1], ANKLE[2] - KNEE[2])

    def reach(pose):
        leg, shin = euler(x=pose[0], z=pose[1]), euler(x=pose[2])
        bend = _apply(shin, ankle)
        return tuple(h + v for h, v in zip(hip, _apply(leg, tuple(k + b for k, b in zip(knee, bend)))))

    pose = list(start)
    for _ in range(60):
        here = reach(pose)
        miss = [t - h for t, h in zip(target, here)]
        if max(abs(v) for v in miss) < 1e-6:
            break
        columns = []
        for index in range(3):
            nudged = list(pose)
            nudged[index] += .01
            columns.append([(a - b) / .01 for a, b in zip(reach(nudged), here)])
        # Solve the 3 x 3 system by Cramer's rule.
        def det(a, b, c):
            return (a[0] * (b[1] * c[2] - b[2] * c[1]) - b[0] * (a[1] * c[2] - a[2] * c[1])
                    + c[0] * (a[1] * b[2] - a[2] * b[1]))
        whole = det(*columns)
        steps = [det(*(miss if k == index else columns[k] for k in range(3))) / whole for index in range(3)]
        scale = min(1.0, 12 / max(1e-9, max(abs(v) for v in steps)))
        pose = [p + v * scale for p, v in zip(pose, steps)]
    else:
        raise ValueError('The Warhound cannot reach that footing.')
    flat = _mul(euler(x=pose[0], z=pose[1]), euler(x=pose[2]))
    back = tuple(tuple(flat[j][i] for j in range(3)) for i in range(3))
    foot = (degrees(asin(max(-1.0, min(1.0, -back[1][2])))), degrees(atan2(back[0][2], back[2][2])),
            degrees(atan2(back[1][0], back[1][1])))
    return tuple(pose), foot


def _boss(root, modkit):
    """The gate Warhound as an opponent: a stomp, a hull slam, and its end."""
    pal = palette(modkit, PAINT_RED)
    scale = GATE_TITAN_SCALE
    hips, walker = _find(root, 'TitanHips'), _find(root, 'TitanWalker')
    # The ram bar slung under the hull, with a stabiliser at each end. Once the hull is down the bar is
    # exactly the duck bar's beam and the stabilisers its two end posts.
    low = 1.39 / scale + BOSS_SINK - hips.at[1]
    z = (BOSS_DUCK * SPEED + .5 - GATE_TITAN_AT * SPEED) / scale - hips.at[2]
    bar, edge = hips.shape(pal['frame']), hips.shape(pal['trim'])
    bar.box((0, low + .40 / scale, z), (4.0 / scale, .80 / scale, .76 / scale))
    edge.box((0, low + .05 / scale, z - .39 / scale), (2.5 / scale, .10 / scale, .03))
    for x in (-1.625, 1.625):
        bar.box((x / scale, low - .69 / scale, z), (.75 / scale, 1.38 / scale, .76 / scale))
        edge.box((x / scale, low - .10 / scale, z - .39 / scale), (.75 / scale, .10 / scale, .03))

    # The left foot comes forward and in, onto the left half of the lane: the shin's inner face is the
    # lane's centre line and the ankle block stands where the pillar is.
    rest = {side: (side * ANKLE[0], ANKLE[1], ANKLE[2]) for side in (-1, 1)}
    plant = (-1.46 / scale, ANKLE[1], (BOSS_PILLAR * SPEED + .5 - GATE_TITAN_AT * SPEED) / scale + .35)
    lift = tuple((a + b) / 2 + (0, 1.3, 0)[i] for i, (a, b) in enumerate(zip(rest[-1], plant)))
    # The leg leans in toward the hip, so above the ankle block there is nothing where the pillar stands.
    # A stanchion on the inside of that foot is the pillar: the same size, in the same place once planted.
    foot = _find(root, 'TitanFootL')
    post = ((-.375 + 1.46) / scale, -ANKLE[1] + 2.0 / scale, -.35)
    foot.shape(pal['frame']).box(post, (.75 / scale, 4.0 / scale, .75 / scale))
    foot.shape(pal['trim']).box((post[0], post[1] + .3, post[2] - .375 / scale - .01), (.75 / scale, .1, .03))
    foot.shape(pal['trim']).box((post[0], post[1] - 1.1, post[2] - .375 / scale - .01), (.75 / scale, .1, .03))
    up = (0, BOSS_SINK, 0)
    paths = {-1: [lift, plant, tuple(a + b for a, b in zip(plant, up))],
             1: [tuple(a + b for a, b in zip(rest[1], up))]}
    stomp, sink = (.22, .2), .45
    # Two moments, two events: the stomp (the left foot lifts and is planted, BOSS_SIGNAL) and the crouch (the
    # hull comes down and both legs fold, BOSS_CROUCH_SIGNAL). The left leg's fold is a joint of its own inside
    # each of its parts (`_sink`), turning from where the stomp left it.
    crouching = []
    for side, label in ((-1, 'L'), (1, 'R')):
        poses, here = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))], (0.0, 0.0, 0.0)
        for target in paths[side]:
            pose, foot = _leg_pose(side, target, here)
            poses.append((pose, foot))
            here = pose

        def angles(pose):
            (a, foot) = pose
            return {'Leg': (a[0], 0, a[1]), 'Shin': (a[2], 0, 0), 'Foot': foot}

        steps = [angles(pose) for pose in poses]
        for part in ('Leg', 'Shin', 'Foot'):
            node = _find(root, f'Titan{part}{label}')
            if side < 0:
                node.tween(BOSS_SIGNAL, [('R', steps[0][part], steps[1][part], stomp[0]),
                                         ('R', steps[1][part], steps[2][part], stomp[1])])
                crouching.append((node, steps[2][part], steps[3][part]))
            else:
                node.tween(BOSS_CROUCH_SIGNAL, [('R', steps[0][part], steps[1][part], sink)])
    for node, start, end in crouching:
        fold = _sink(node, node.name + 'Crouch')
        fold.tween(BOSS_CROUCH_SIGNAL, [('R', (0, 0, 0), _turn_between(start, end), sink)])
    walker.tween(BOSS_CROUCH_SIGNAL, [('T', (0, 0, 0), (0, -BOSS_SINK, 0), sink)])

    # Its end: two pieces of the carapace are thrown over the player's head and come down either side of
    # the road ahead, each in a burst (its own event as they land). The wreck itself is behind the player by then.
    tiny, full = (.001, .001, .001), (1, 1, 1)
    start = (0, 9.5, 0)
    for label, x, ahead in (('Left', -10.4, 15.5), ('Right', 10.0, 19.0)):
        land = (x / scale, .5, ahead / scale)
        arc = (land[0] * .5, 11.5, land[2] * .55)
        chunk = root.child('TitanWreck' + label, at=start, scale=.001)
        chunk.shape(pal['armour']).box((0, 0, 0), (2.6, .7, 2.0), taper=(.7, .8), rot=euler(18, 30, 12))
        chunk.shape(pal['frame']).tube((-.4, .2, -.9), (.6, .5, 1.5), .45, .3, sides=6)
        chunk.shape(INVERT).box((0, .42, 0), (1.5, .12, 1.1), rot=euler(18, 30, 12))
        chunk.tween(BOSS_DEATH_SIGNAL, [('S', tiny, full, .03), ('T', start, arc, .5), ('T', arc, land, .5)])
        burst = root.child('TitanWreckBurst' + label, at=land, scale=.001)
        burst.shape(INVERT).dome((0, 0, 0), (2.0, 2.6, 2.0), sides=8, bands=3, sweep=180)
        burst.shape(GLOW).dome((0, .3, 0), (1.1, 1.5, 1.1), sides=6, bands=3, sweep=180)
        burst.tween(BOSS_BURST_SIGNAL, [('S', tiny, full, .08), ('S', full, (1.3, 1.5, 1.3), .25),
                                        ('S', (1.3, 1.5, 1.3), tiny, .45)])


def _euler_of(matrix):
    """Euler degrees (x, y, z) that `euler` turns into `matrix` (the convention `_leg_pose` uses for the foot)."""
    return (degrees(asin(max(-1.0, min(1.0, -matrix[1][2])))), degrees(atan2(matrix[0][2], matrix[2][2])),
            degrees(atan2(matrix[1][0], matrix[1][1])))


def _turn_between(start, end):
    """The turn, in Euler degrees, of a joint inside a part turned `start` that brings the part to `end`."""
    a = euler(*start)
    back = tuple(tuple(a[j][i] for j in range(3)) for i in range(3))
    return tuple(round(v, 4) + 0.0 for v in _euler_of(_mul(back, euler(*end))))


def gate_titan_prop(modkit=False):
    """A Warhound planted astride the route. Its guns hammer over the player's head."""
    root = titan(modkit)
    _boss(root, modkit)
    torso, head = _find(root, 'TitanTorso'), _find(root, 'TitanHead')
    # The torso only turns. It never bows: the arms stay level, so every bolt leaves eleven metres up
    # and holds that height the length of its flight, far above the lane.
    script = [('R', (-9, 0, 0), (-9, -9, 0), 2.4), ('R', (-9, -9, 0), (-9, 9, 0), 4.0),
              ('R', (-9, 9, 0), (-8, 0, 0), 3.2)]
    torso.tween(GATE_TITAN_SIGNAL, script)         # one slow traverse of the guns, a continuous motion
    script = [('R', (12, 0, 0), (20, 12, 0), 2.4), ('R', (20, 12, 0), (26, -10, 0), 4.0),
              ('R', (26, -10, 0), (30, 0, 0), 3.2)]
    head.tween(GATE_TITAN_SIGNAL, script)
    _volleys(root, GATE_TITAN_SIGNAL, GATE_SHOTS)
    return prop('ImperiumWarhoundGate', root)


def statue_titan_prop(modkit=False):
    return prop('ImperiumWarhound', titan(modkit))


# --------------------------------------------------------------------------
# Shellfire for the two bars where the band stops dead
# --------------------------------------------------------------------------
STOPS = (38.667, 110.663)        # the first snare hit of bars 25 and 70
BARRAGE_SIGNALS = ('ImperiumBarrageOne', 'ImperiumBarrageTwo')
BARRAGE_SECOND = .6              # the stop's second hit, after its first


def barrage_prop(name, signal):
    """Two shell bursts either side of the road, one on each hit of the stop."""
    root = Node(name)
    tiny = (.01, .01, .01)
    for label, x in (('Left', -8.0), ('Right', 8.5)):
        burst = root.child(f'{name}{label}', at=(x, 1.2, 0), scale=.01)
        burst.shape(INVERT).dome((0, 0, 0), (4.6, 5.4, 4.6), sides=8, bands=4, sweep=180)
        burst.shape(GLOW).dome((0, .4, 0), (2.6, 3.2, 2.6), sides=6, bands=3, sweep=180)
        # The second on the stop's second hit, on an event of its own (no wait in a script).
        burst.tween(signal + ('Second' if label == 'Right' else ''),
                    [('S', tiny, (1, 1, 1), .1), ('S', (1, 1, 1), (1.35, 1.6, 1.35), .3), ('S', (1.35, 1.6, 1.35), tiny, .5)])
    return prop(name, root)


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
# War banners along the trench, outside the outermost column: (time, x, yaw). No Marine statues stand
# beside the route: the mod kit's enemies are Marines, and a statue facing the player reads as a target.
BANNER_POSTS = ((12.5, -10.4, 12), (19.5, 10.6, -12), (51.0, 10.6, -10), (77.5, -10.4, 12), (129.5, 10.4, -12),
                (171.0, -10.6, 12), (218.5, -10.2, 10), (218.5, 10.2, -10), (245.0, -10.2, 10), (245.0, 10.2, -10))


def imperium(modkit=False):
    """Return (models, static placements, (animated placement, first cue) pairs, events).

    `modkit` paints the models with the patched game's materials and adds the banners,
    which are nothing without colour.
    """
    models = [hawk_prop(modkit), strider_prop(modkit), gate_titan_prop(modkit), statue_titan_prop(modkit)]
    static = []
    if modkit:
        models.append(prop('ImperiumBanner', banner()))
        static += [_placement('ImperiumBanner', x, 0, at * SPEED, yaw) for at, x, yaw in BANNER_POSTS]
    # A distant Warhound watches the trench approach from the left skyline.
    static.append(_placement('ImperiumWarhound', -46, -1.5, 62 * SPEED, yaw=28, scale=1.6))
    static.append(_placement('ImperiumWarhound', 52, -1.5, 118 * SPEED, yaw=-34, scale=1.7))
    active = [
        (_placement('ImperiumThunderhawk', 0, 0, HAWK_BREAKS * SPEED + 15), HAWK_ARRIVES),
        # The strider wades across the road from the left and crosses the lane about fourteen
        # metres ahead of the player. Any farther and the game's fog hides it.
        (_placement('ImperiumWarhoundStrider', -26, -.4, STRIDER_Z, yaw=-90, scale=1.25), STRIDER_WALKS),
        (_placement('ImperiumWarhoundGate', 0, 0, GATE_TITAN_AT * SPEED, scale=GATE_TITAN_SCALE),
         BOSS_FIRE),
    ]
    events = [(HAWK_ARRIVES, HAWK_SIGNAL), (HAWK_BREAKS, HAWK_BREAK_SIGNAL),
              (HAWK_BREAKS - MISSILE_FLIGHT - .01, MISSILE_SIGNAL),
              (STRIDER_WALKS, STRIDER_SIGNAL), (BOSS_FIRE, GATE_TITAN_SIGNAL),
              (BOSS_STOMP, BOSS_SIGNAL), (BOSS_CROUCH, BOSS_CROUCH_SIGNAL), (BOSS_DEATH, BOSS_DEATH_SIGNAL),
              (round(BOSS_DEATH + BOSS_BURST_AFTER, 4), BOSS_BURST_SIGNAL)]
    events += shot_events(STRIDER_SIGNAL, STRIDER_WALKS, STRIDER_SHOTS)
    events += shot_events(GATE_TITAN_SIGNAL, BOSS_FIRE, GATE_SHOTS)
    for at, signal in zip(STOPS, BARRAGE_SIGNALS):
        name = signal + 'Prop'
        models.append(barrage_prop(name, signal))
        active.append((_placement(name, 0, 0, at * SPEED + 15), at - 1))
        events += [(at - .05, signal), (round(at - .05 + BARRAGE_SECOND, 4), signal + 'Second')]
    return models, static, active, events

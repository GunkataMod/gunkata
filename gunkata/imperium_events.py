"""Arrivals and middle-distance life for the Scrap Basilica.

Arrivals explain where a group of enemies came from: a drop pod slams down behind them and
its doors blow open as they appear, or a trench bunker's blast door drops and one steps out.
The chart records each one (`Chart.pods`, `Chart.bunkers`) where it writes the enemy.

Life is what goes on beside and above the trench while the player is busy: tracer fire
crossing overhead, shell bursts on the flanks on the snare, a second Thunderhawk passing.
None of it enters the lane and all of it is within about twenty-five metres, inside the fog.

Every placed copy gets its own model and signal, because the game hands each firing of an
event to one listener only (docs/format.md).

Restarts (docs/worlds.md, "Set pieces must survive a restart"): each visible change is its own event at its own
moment, carried by its own node, with no wait inside a script; a pod's doors and dust, each tracer of a volley
and each shell of a salvo go on events of their own. Nothing is put back after a wait.
"""
from .imperium import palette, thunderhawk
from .imperium_stage import SPEED, _find, _placement
from .modelkit import BODY, GLOW, INVERT, PAINT_RED, Node, euler, prop

TINY, FULL = (.001, .001, .001), (1, 1, 1)
POD_FALL = .4               # seconds from the sky to the ground
POD_LEAD = .75              # the pod's signal fires this long before its enemy appears
BUNKER_LEAD = .32           # the blast door starts down this long before its enemy appears
# Bars whose downbeat starts a volley of tracers over the trench: the loud passages.
# 33 and 79 are there for the eye: open ground before Fists, and the charge in the middle of 28 s with no event.
TRACER_BARS = (17, 21, 33, 57, 61, 79, 133, 150, 154)
# Shell bursts on the flanks, one on each snare: (bar, beats into the bar of each snare).
BURST_BARS = ((35, (1, 3, 5, 7)), (67, (1, 3, 5, 7)), (87, (2, 6, 10, 14)), (111, (2, 6, 10, 14)),
              (128, (1, 3, 5, 7)))
HAWK_PASS_BAR = 51          # the winch yard's stair of shots up each side: the player is already looking up


def _burst(parent, name, at, size=1.0):
    node = parent.child(name, at=at, scale=.001)
    node.shape(INVERT).dome((0, 0, 0), (2.2 * size, 2.6 * size, 2.2 * size), sides=8, bands=3, sweep=180)
    node.shape(GLOW).dome((0, .2, 0), (1.2 * size, 1.5 * size, 1.2 * size), sides=6, bands=3, sweep=180)
    return node


def drop_pod(index, modkit=False, fired=0.0):
    """A drop pod that falls out of the sky, lands in a burst and throws its three doors open.

    Three events from `fired`: the fall, the dust as it lands, the doors a moment later. It stays where it
    landed with its doors open. -> (model, signal, [(seconds, event id)] after the first)."""
    pal = palette(modkit, PAINT_RED)
    key, signal = f'ImperiumDropPod{index}', f'ImperiumPodLands{index}'
    root = Node(key)
    rest, start = (0, 150, 60), (0, 46, 16)
    pod = root.child(f'PodFall{index}', at=rest)
    hull, frame, trim = pod.shape(pal['armour']), pod.shape(pal['frame']), pod.shape(pal['trim'])
    frame.lathe((0, 0, 0), (0, .5, 0), ((0, .7), (1, 1.15)), sides=6)                     # retro ring
    hull.lathe((0, 2.3, 0), (0, 3.5, 0), ((0, .95), (.6, .6), (1, .38)), sides=6)        # engine cowl
    frame.tube((0, 3.5, 0), (0, 3.9, 0), .3, .42, sides=6)
    pod.shape(INVERT).tube((0, 3.9, 0), (0, 3.96, 0), .34, sides=6)
    for turn in (60, 180, 300):                                                           # the three ribs between doors
        frame.box((0, 1.4, -1.02), (.28, 1.9, .24), rot=euler(y=turn), taper=(1, 1), top_shift=(0, .16))
    trim.lathe((0, 2.22, 0), (0, 2.32, 0), ((0, 1.0), (1, 1.0)), sides=6)
    pod.shape(GLOW).box((0, 1.3, 0), (.5, 1.5, .5))                                       # the lit hold behind the doors
    pod.tween(signal, [('T', rest, start, .01), ('T', start, (0, 0, 0), POD_FALL)])
    doors, landed = signal + 'Doors', signal + 'Dust'
    for number, turn in enumerate((0, 120, 240)):
        mount = pod.child(f'PodDoorMount{index}_{number}', rot=euler(y=turn))
        door = mount.child(f'PodDoor{index}_{number}', at=(0, .45, -1.05), rot=euler(x=12))
        door.shape(pal['armour']).hull([[(-.62, 0, -.05), (.62, 0, -.05), (.62, 0, .05), (-.62, 0, .05)],
                                        [(-.42, 1.75, -.05), (.42, 1.75, -.05), (.42, 1.75, .05), (-.42, 1.75, .05)]])
        door.shape(pal['trim']).box((0, .9, -.06), (.5, .12, .03))
        door.tween(doors, [('R', (12, 0, 0), (-96, 0, 0), .2)])
    dust = _burst(root, f'PodDust{index}', (0, .3, 0), .9)
    dust.tween(landed, [('S', TINY, FULL, .08), ('S', FULL, (1.4, .9, 1.4), .22), ('S', (1.4, .9, 1.4), TINY, .35)])
    return prop(key, root), signal, [(round(fired + POD_FALL, 4), landed), (round(fired + POD_FALL + .03, 4), doors)]


def bunker(index, modkit=False):
    """A trench bunker. Its blast door, on the side facing -x, drops into the ground to show a lit doorway, on
    its event, and stays down. -> (model, signal, [])."""
    pal = palette(modkit, PAINT_RED)
    key, signal = f'ImperiumBunker{index}', f'ImperiumBunkerOpens{index}'
    root = Node(key)
    wall, frame, trim = root.shape(BODY), root.shape(pal['frame']), root.shape(pal['trim'])      # the place's stone, not bone
    wall.box((0, 1.3, 0), (2.4, 2.6, 3.2), taper=(.9, .92))
    frame.box((0, 2.75, 0), (2.7, .3, 3.5), taper=(.92, .92))                              # roof slab
    for z in (-.78, .78):
        frame.box((-1.2, 1.15, z), (.22, 2.3, .26))                                        # door jambs
    frame.box((-1.2, 2.32, 0), (.22, .22, 1.82))
    trim.box((-1.32, 2.32, 0), (.03, .1, 1.3))
    root.shape(GLOW).box((-1.17, 1.1, 0), (.06, 2.1, 1.28))                                # the doorway, lit from inside
    root.shape(INVERT).box((0, 2.05, -1.56), (1.3, .16, .06))                              # firing slit toward the player
    door = root.child(f'BunkerDoor{index}')
    door.shape(pal['armour']).box((-1.25, 1.12, 0), (.12, 2.2, 1.34))
    door.shape(pal['trim']).box((-1.33, 1.5, 0), (.03, .12, 1.0))
    door.tween(signal, [('T', (0, 0, 0), (0, -2.35, 0), .25)])
    return prop(key, root), signal, []


def tracer_volley(index, beat, at=0.0):
    """Five tracers crossing high over the trench, one on each beat, from alternate flanks: each its own event
    from `at`. -> (model, signal, [(seconds, event id)] after the first)."""
    key, signal = f'ImperiumTracers{index}', f'ImperiumTracersFly{index}'
    root = Node(key)
    rest = (0, -40, 0)
    later = []
    for number, (side, y, z, wait) in enumerate(((1, 7.5, 16, 0), (-1, 9.0, 21, 1), (1, 8.2, 26, 2), (-1, 7.0, 19, 4),
                                                 (1, 9.4, 24, 5))):
        streak = root.child(f'Tracer{index}_{number}', at=rest)
        streak.shape(GLOW).tube((-1.7, 0, 0), (1.7, 0, 0), .09, .09, sides=5)
        streak.shape(INVERT).tube((side * 1.7, 0, 0), (side * 2.1, 0, 0), .16, .05, sides=5)
        start, end = (-side * 24, y, z), (side * 24, y + 1.2, z + 3)
        event = f'{signal}_{number}' if wait else signal
        streak.tween(event, [('T', rest, start, .01), ('T', start, end, .4), ('T', end, rest, .01)])
        if wait:
            later.append((round(at + wait * beat, 4), event))
    return prop(key, root), signal, later


def flank_bursts(index, waits, at=0.0):
    """Shell bursts beyond the trench walls, alternate sides, `waits` seconds after `at`: each its own event.
    -> (model, signal, [(seconds, event id)] after the first)."""
    key, signal = f'ImperiumFlankShells{index}', f'ImperiumFlankShellsLand{index}'
    root = Node(key)
    later = []
    for number, wait in enumerate(waits):
        side = -1 if number % 2 == 0 else 1
        burst = _burst(root, f'FlankShell{index}_{number}', (side * (12.5 + 1.5 * (number % 3)), 1.0,
                                                               wait * SPEED + 17 + 2.5 * (number % 2)), 1.7)
        event = f'{signal}_{number}' if wait else signal
        burst.tween(event, [('S', TINY, FULL, .08), ('S', FULL, (1.3, 1.6, 1.3), .28), ('S', (1.3, 1.6, 1.3), TINY, .45)])
        if wait:
            later.append((round(at + wait, 4), event))
    return prop(key, root), signal, later


def hawk_pass(modkit=False):
    """A second Thunderhawk that crosses over the trench ahead, right to left, and is gone."""
    signal = 'ImperiumSecondHawkPasses'
    root = thunderhawk(modkit)
    craft = _find(root, 'HawkCraft')
    craft.rot = euler(-3, 76, -12)                  # nose to the left and a little toward the player, banked
    # The player covers fourteen metres while it crosses, so the path runs away from them: it stays about
    # twenty metres ahead and eleven up, inside the fog and inside the field of view.
    rest, start, end = (260, 80, 0), (62, 5, 24), (-66, 7, 36)        # the hull rides five metres above this
    flight = Node('SecondHawkFlight', at=rest)
    root.children.remove(craft)
    root.children.append(flight)
    flight.children.append(craft)
    # One crossing, then out of sight far off on the other side, where it stays.
    flight.tween(signal, [('T', rest, start, .01), ('T', start, end, 4.6), ('T', end, (-260, 80, 0), .01)])
    return prop('ImperiumThunderhawkPass', root), signal, []


def imperium_events(chart, modkit=False):
    """Return (models, (animated placement, first cue) pairs, events) for a chart's arrivals and the life around it."""
    models, active, events = [], [], []

    def stage(model, signal, later, x, z, at, yaw=0):
        models.append(model)
        active.append((_placement(model['key'], x, 0, z, yaw), at))
        events.append((at, signal))
        events.extend(later)

    for index, (appears, x, z) in enumerate(chart.pods):
        stage(*drop_pod(index, modkit, appears - POD_LEAD), x, z, appears - POD_LEAD)
    for index, (appears, side, x, z) in enumerate(chart.bunkers):
        stage(*bunker(index, modkit), x, z, appears - BUNKER_LEAD, yaw=0 if side > 0 else 180)
    beat = chart.unit
    for index, number in enumerate(TRACER_BARS):
        at = chart.time(chart.bar(number))
        stage(*tracer_volley(index, beat, at), 0, at * SPEED, at)
    for index, (number, beats) in enumerate(BURST_BARS):
        first = chart.time(chart.bar(number) + beats[0])
        waits = [round(chart.time(chart.bar(number) + b) - first, 3) for b in beats]
        stage(*flank_bursts(index, waits, first - .04), 0, first * SPEED, first - .04)
    at = chart.time(chart.bar(HAWK_PASS_BAR))
    stage(*hawk_pass(modkit), 0, at * SPEED, at)
    return models, active, events

"""Take 23: light cycles through the riff (the owner, take 22: "it's the same two punches over and over again ... If
some light bikes were driving by ... light bikes go below and on the normal level of the light bike track ... going
above and below you").

The first statement is plain (state, then restate with something new); from the second on, one thing happens on each: a cycle overtakes on the side track, rides the deck below the lane,
crosses a bridge over it, or runs under a gallery and drops the guards. Each cycle is its own prop with its own event
(one listener per event, object name = prop key: tools/check_scenery_ids.py), rests far off to the side and high if its
event never comes, and never enters the lane or comes near the player: side tracks at |x| 8-9.6, the deck below at
y -2.7, bridges at y 6.5, the gallery's cycle at |x| 4.6 under its roof.

`RIDES` are (event time, kind, side, z of the place it happens, relative to the player at the event): kinds
'overtake' (ground side track, from behind to far ahead), 'below' (the lower deck, alongside and away), 'bridge'
(across the lane overhead, far ahead), 'gallery' (under the gallery, ahead of the player, where the guards come out).
"""
from ..modelkit import BODY, GLOW, Node, euler
from . import derezzed_chase_slice as slice_t
from .derezzed_chase_chart import SPEED

TRACK_X = (8.0, 9.6)            # the riff's side tracks, outside the galleries' posts (6.5)
BELOW_Y = -2.7
BRIDGE_Y = 6.5
GALLERY_X = 4.6


def _model(root, name, modkit, rival, trail_length=8.0):
    from .. import modelkit as mk
    hull = (mk.PAINT_BLACK if rival else mk.PAINT_BLUE) if modkit else BODY
    trail = mk.FLAT_RED if rival and modkit else GLOW
    shell, light = root.shape(hull), root.shape(trail)
    shell.profile(((-1.55, .28), (-1.25, .78), (-.55, .98), (.25, 1.02), (.95, .82), (1.5, .5),
                   (1.45, .26), (.6, .2), (-.7, .2)), -.24, .24, bevel=.06)
    for z in (-1.0, 1.05):
        shell.lathe((-.2, .52, z), (.2, .52, z), ((0, .5), (1, .5)), sides=10)
        light.lathe((-.215, .52, z), (.215, .52, z), ((0, .36), (1, .36)), sides=10)
    shell.profile(((-.75, .92), (-.55, 1.32), (.15, 1.5), (.45, 1.28), (.2, .98)), -.2, .2, bevel=.05)
    shell.dome((0, 1.42, -.72), (.17, .18, .2), sides=6, bands=3, sweep=180)
    light.box((0, 1.44, -.9), (.26, .05, .04))
    for side in (-1, 1):
        light.box((side * .25, .62, 0), (.02, .06, 2.3))
    # the wall of light behind it (shorter than the overtaking set piece's: it must stay inside the draw depth)
    light.box((0, .5, 1.6 + trail_length / 2), (.06, .7, trail_length))


def rides():
    """The riff's rides: (event time, kind, side, bar)."""
    from .derezzed_chase_chart import time
    out = []
    plan = {7: [('below', 1)], 8: [('bridge', 1)], 9: [('below', -1), ('below', 1)],
            10: [('gallery', 1)], 11: [('below', -1)], 12: [('bridge', -1), ('bridge', 1)],
            13: [('overtake', 1), ('below', 1)], 14: [('gallery', -1)], 15: [('bridge', 1), ('below', -1)],
            16: [('overtake', -1), ('overtake', 1)]}
    for bar, items in plan.items():
        at = round(time(bar) + .1, 5)      # after the section's first downbeat (a restart point)
        for kind, side in items:
            out.append((at, kind, side, bar))
    return out


def stage(world, modkit, below_spans, guard_starts):
    """Stage every ride. `below_spans` are the riff's lower-deck z spans (the void under the narrowed road);
    `guard_starts` maps a bar to its first guard's run-in start and appearance (x, z, seconds), for the gallery cycles."""
    if not slice_t.TAKE23:
        return []
    staged = []
    for index, (at, kind, side, bar) in enumerate(rides(), 1):
        name = f'RiffCycle{index}'
        z0 = at * SPEED                     # the player's z when the event comes
        root = Node(name)
        away = (side * 90, 30, 0)
        if kind == 'overtake':
            x, y = side * (sum(TRACK_X) / 2), 0.0
            path = [((x, y, -6), (x, y, 40), 3.2)]           # 14.4 m/s: from beside him to far ahead
            yaw = 180
        elif kind == 'below':
            span = next(((a, b) for a, b in below_spans if a - 16 <= z0 + 12 <= b + 4), None)
            if span is None:
                continue
            x, y = side * 5.6, BELOW_Y
            a, b = span
            path = [((x, y, a - z0 - 2), (x, y, b - z0 + 4), 2.6)]
            yaw = 180
        elif kind == 'bridge':
            zc = 22.0
            path = [((side * 30, BRIDGE_Y, zc), (-side * 30, BRIDGE_Y, zc), 2.4)]
            yaw = 90 * side          # travels toward -side: the model's nose is its local -z
        else:   # gallery: under the roof on the guards' side, coming at him, passing where they jump off
            sx, sz, appear = guard_starts[bar]
            at = round(appear - 1.0, 5)
            z0 = at * SPEED
            x = side * GALLERY_X
            path = [((x, 0, sz - z0 + 14), (x, 0, sz - z0 + 1), 1.0), ((x, 0, sz - z0 + 1), (x, 0, sz - z0 - 9), 1.6)]
            yaw = 0
        run = root.child(name + 'Ride', at=away, rot=euler(0, yaw, 0))
        _model(run, name, modkit, rival=index % 2 == 0, trail_length=3.0 if kind == 'gallery' else 8.0)
        steps = [('T', away, path[0][0], .01)]
        for start, end, seconds in path:
            steps.append(('T', start, end, seconds))
        steps.append(('T', path[-1][1], away, .01))
        run.tween(name, steps)
        length = sum(p[2] for p in path)
        world.stage(root, None, at, 0, z0, wake=1.0, until=at + length + .5)
        world.chart.event_at(at, name)
        world.events.append((at, name))
        staged.append((at, kind, side, name))
    return staged

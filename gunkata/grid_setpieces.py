"""Light cycles that streak past the lane on a wall of light at each change of section."""
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
START, TRAVEL, SECONDS = -24.0, 84.0, 9.3      # metres relative to where the player is on the beat


def _cycle(name, signal, lane, rival, modkit=False):
    """A rider and cycle that overtakes the player from behind, trailing a wall of light.

    It gains nine metres a second on the player, so it is alongside for a couple of
    seconds and in view for five. Anything faster is a blink at the edge of the eye.
    """
    from . import modelkit as mk

    root = Node(name)
    # It waits far out to the side, not parked on the road ahead, and goes back there afterwards.
    away = (lane + (90 if lane > 0 else -90), 30, START)
    run = root.child(name + 'Run', at=away, rot=euler(0, 180, 0))
    # Mod-kit builds have two sides: the player's cyan on blue, the rivals' red on black.
    hull = (mk.PAINT_BLACK if rival else mk.PAINT_BLUE) if modkit else BODY
    trail = mk.FLAT_RED if rival and modkit else INVERT if rival else GLOW
    shell, light = run.shape(hull), run.shape(trail)
    # Low wedge body between two hubless wheels, drawn as a side profile (z, y).
    shell.profile(((-1.55, .28), (-1.25, .78), (-.55, .98), (.25, 1.02), (.95, .82), (1.5, .5),
                   (1.45, .26), (.6, .2), (-.7, .2)), -.24, .24, bevel=.06)
    for z in (-1.0, 1.05):
        shell.lathe((-.2, .52, z), (.2, .52, z), ((0, .5), (1, .5)), sides=10)
        light.lathe((-.215, .52, z), (.215, .52, z), ((0, .36), (1, .36)), sides=10)
    # Rider folded over the tank: back, helmet and arms.
    shell.profile(((-.75, .92), (-.55, 1.32), (.15, 1.5), (.45, 1.28), (.2, .98)), -.2, .2, bevel=.05)
    shell.dome((0, 1.42, -.72), (.17, .18, .2), sides=6, bands=3, sweep=180)
    light.box((0, 1.44, -.9), (.26, .05, .04))
    for side in (-1, 1):
        shell.tube((side * .2, 1.3, -.3), (side * .26, .95, -1.0), .07, sides=5)
        light.box((side * .25, .62, 0), (.02, .06, 2.3))
    # The wall of light it lays down behind it.
    light.box((0, .62, 15.5), (.07, 1.15, 28))
    start, end = (lane, 0, START), (lane, 0, START + TRAVEL)
    run.tween(signal, [('T', away, start, .01), ('T', start, end, SECONDS), ('T', end, away, .01)])
    return prop(name, root)


def light_cycles(passes, modkit=False):
    """`passes` are (seconds, lane x, rival). Returns models, (placement, first cue) pairs and events."""
    models, active, events = [], [], []
    for index, (at, lane, rival) in enumerate(passes, 1):
        name, signal = f'GridLightCycle{index}', f'GunkataGridLightCycle{index}'
        models.append(_cycle(name, signal, lane, rival, modkit))
        # Cued so the cycle is level with the player on the beat.
        cue = at + START / (TRAVEL / SECONDS)
        member = {'name': name, 'point': f'0,0,{at * SPEED:.6g},0,0,0,1', 'scale': '1,1,1'}
        active.append((member, cue - 1))
        events.append((cue, signal))
    return models, active, events

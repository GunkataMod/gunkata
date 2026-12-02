"""The captain's arrivals: the four-hit enemy of the level, the cursed captain of the black ship with the sea-creature
face, never pops in. Each time he comes up out of the sea where he will stand: a whirlpool opens in the floor, a
column of seawater bursts up, what the floor is made of (flagstones, coins, deck planks) is thrown aside, and he
rises slowly through the water to his full height, dark against a sheet of lit spray at his back. Then the water
falls, and he is the enemy on that second; the spray behind him holds a breath longer.

Written as ordinary scripts with waits; pirates_places.events_not_waits makes each run of them its own event on
its own node (the whirlpool opening and closing, the jets bursting and falling, the floor thrown, the rise, the
hand-over), so nothing depends on a wait inside a script.

A prop, like the other arrivals (pirates_port.rises_from_surf, pirates_cave.rises_from_gold): the figure is the
scenery copy of the level's own four-hit enemy (pirates_crowd), scaled away a tenth of a second before the enemy
appears on the same spot. Every part rests at its authored state and ends the script there, so a replay starts
clean (docs/worlds.md, "Set pieces must survive a replay"). Beside his spot stands something of the place he comes
up through (a well-head on the quay, a heap of the hoard in the cave, the hatch's companion hood on the deck), out
of the lane beside him, so he is never seen coming out of nothing.
"""
from math import cos, radians, sin

from ..modelkit import Node
from . import pirates_crowd as K
from .pirates_palette import AWAY, FULL, TINY

RISE = 2.4                          # seconds from the whirlpool opening to the enemy appearing
BESIDE, AHEAD = 2.7, .6            # the setting stands this far out to his side (out of the lane) and beyond his spot


def _well(node, p):
    """A stone well-head on the quay, the harbour water slopping in it: a ring wall 1.1 m tall."""
    stone, navy, moon = node.shape(p.stone), node.shape(p.navy), node.shape(p.moon)
    for k in range(8):
        u = radians(k * 45)
        stone.box((cos(u) * .6, .55, sin(u) * .6), (.36, 1.1, .5))
    stone.lathe((0, 1.08, 0), (0, 1.2, 0), ((0, .82), (1, .82)), sides=8)
    navy.lathe((0, .9, 0), (0, .92, 0), ((0, .6), (1, .6)), sides=8)
    moon.box((.1, .93, 0), (.5, .02, .08))


def _hoard(node, p):
    """A heap of the hoard 1.2 m high: coins, a chest's lid, a goblet."""
    gold, wood, flame = node.shape(p.gold), node.shape(p.wood), node.shape(p.flame)
    gold.dome((0, 0, 0), (.75, 1.15, 1.1), sides=7, bands=3, sweep=90)
    wood.box((.5, .6, .2), (.8, .12, .5))
    gold.lathe((-.4, .9, .1), (-.4, 1.3, .1), ((0, .06), (.6, .05), (1, .14)), sides=5)
    flame.box((.1, 1.12, 0), (.1, .03, .1))


def _hood(node, p):
    """The companion hood of a hatch on the deck: a timber box 1.3 m high with a sliding top, its door open."""
    wood, black, iron = node.shape(p.wood), node.shape(p.black), node.shape(p.iron)
    wood.box((0, .65, 0), (1.3, 1.3, 1.1))
    wood.box((0, 1.36, 0), (1.4, .12, 1.2))
    black.box((0, .6, -.56), (.7, 1.1, .04))
    iron.box((.42, .7, -.57), (.05, .12, .03))


SETTINGS = {'quay': (_well, 'stone'), 'cave': (_hoard, 'gold'), 'deck': (_hood, 'wood')}


def arrives(world, index, appears, x, z, setting):
    """The captain comes up out of the sea on his spot (x, z) and becomes the enemy at `appears`."""
    p = world.p
    build, debris = SETTINGS[setting]
    out = -1 if x <= 0 else 1
    world.put(world.model(f'PiratesCaptainStands{setting.title()}', build), x + out * BESIDE, z + AHEAD)
    name = f'PiratesCaptain{index}'
    signal = name + 'Rises'
    root = Node(name)
    # The whirlpool: a ring of sea light spreading on the floor, turning.
    pool = root.child(name + 'Pool', at=(0, .03, 0), scale=.001)
    turn = pool.child(name + 'Turn')
    for k in range(3):
        u = radians(k * 120)
        turn.shape(p.sea).box((cos(u) * .8, 0, sin(u) * .8), (1.2, .02, .16))
    turn.shape(p.moon).lathe((0, 0, 0), (0, .02, 0), ((0, 1.5), (1, 1.5)), sides=10)
    pool.tween(signal, [('S', TINY, FULL, .3), ('W', 1.8), ('S', FULL, TINY, .3)])
    turn.tween(signal, [('R', (0, 0, 0), (0, 120, 0), .8), ('R', (0, 120, 0), (0, 240, 0), .8), ('R', (0, 240, 0), (0, 359, 0), .8),
                        ('R', (0, 359, 0), (0, 0, 0), .01)])
    # The seawater bursting up round him: a ring of jets leaning out, foam at their crowns, so he is seen inside it.
    column = root.child(name + 'Column', scale=.001)
    for k in range(6):
        u = radians(k * 60)
        foot, crown = (cos(u) * .75, 0, sin(u) * .75), (cos(u) * 1.25, 2.6 + .5 * (k % 2), sin(u) * 1.25)
        column.shape(p.sea).tube(foot, crown, .2, .05, sides=4)
        column.shape(p.white).dome(crown, (.22, .18, .22), sides=4, bands=2, sweep=180)
    column.shape(p.white).lathe((0, 0, 0), (0, .35, 0), ((0, 1.2), (1, .9)), sides=8)
    column.tween(signal, [('W', .3), ('S', TINY, FULL, .35), ('W', 1.25), ('S', FULL, (1.5, .05, 1.5), .4), ('S', (1.5, .05, 1.5), TINY, .02)])
    # The sea standing up behind him, lit: a fan of tall jets and a sheet of white spray at his back, so his outline
    # (the hat, the coat, the claw) shows dark against it as he rises and for a breath after he takes over.
    back = root.child(name + 'Back', at=(0, 0, 1.15), scale=.001)
    for k in range(7):
        u = radians(200 + k * 23.3)
        foot, crown = (cos(u) * .9, 0, sin(u) * .5 + .2), (cos(u) * 1.5, 3.3 + .4 * (k % 2), sin(u) * .7 + .5)
        back.shape(p.moon).tube(foot, crown, .16, .05, sides=4)
    back.shape(p.moon).plate([(-1.3, .2, .35), (1.3, .2, .35), (1.1, 3.1, .5), (-1.1, 3.1, .5)], .04)
    back.shape(p.white).lathe((0, 3.0, .45), (0, 3.6, .45), ((0, 1.0), (1, .3)), sides=6)
    back.tween(signal, [('W', .3), ('S', TINY, FULL, .35), ('W', RISE - .65 + 1.4), ('S', FULL, (1.2, .05, 1.2), .3), ('S', (1.2, .05, 1.2), TINY, .02)])
    # The floor thrown aside.
    for k in range(6):
        u = radians(k * 60 + 15)
        piece = root.child(f'{name}Bit{k}', at=AWAY)
        piece.shape(getattr(p, debris)).box((0, 0, 0), (.4, .14, .3))
        up = (cos(u) * 1.6, 1.4 + .4 * (k % 2), sin(u) * 1.6)
        land = (cos(u) * 2.4, .05, sin(u) * 2.4)
        piece.tween(signal, [('W', .3), ('T', AWAY, (0, .1, 0), .01), ('T', (0, .1, 0), up, .3), ('T', up, land, .4), ('W', 1.0), ('T', land, AWAY, .01)])
    # He rises: slowly, through the water, and stands.
    body = root.child(name + 'Body', at=AWAY)
    K.figure(body, p, 'brute')
    deep, up = (0, -2.3, 0), (0, -.02, 0)
    hold = RISE - .6 - .01 - 1.5 - .02 - .1
    body.tween(signal, [('W', .6), ('T', AWAY, deep, .01), ('T', deep, up, 1.5), ('W', hold), ('S', FULL, TINY, .02), ('T', up, AWAY, .01),
                        ('S', TINY, FULL, .01)])
    world.stage(root, signal, appears - RISE, x, z, wake=2.0, until=appears + 2.5)

"""Materials of System Failure by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour whatever the
lighting does, and the level's own pack adds a few more (matrix_enemies.enemy_pack: prop materials): the lobby's
green-grey marble, asphalt, concrete, dark tower glass and the flat green of the falling code. `land` is left on
the palette on purpose: the lobby floor, the roof's tar and the road take each act's main colour, which is green.
"""
from ..modelkit import (BODY, FLAT_BLUE, FLAT_BONE, FLAT_GOLD, FLAT_RED, GLOW, INVERT, PAINT_BLACK, PAINT_BLUE, PAINT_BONE,
                        PAINT_GOLD, PAINT_GREEN, PAINT_GUNMETAL, PAINT_RED, PAINT_WHITE, prop)

SPEED = 3.0
TINY, FULL = (.001, .001, .001), (1, 1, 1)
AWAY = (0, -90, 0)                  # where a moving part waits: far under the ground
ROAD = -1.45                        # the freeway's road surface: the trailer deck and the car roofs are at y = 0

# Paints the level's own pack adds (name, kind, linear RGB). matrix_enemies.enemy_pack writes them.
PACK_MATERIALS = (('Marble', 'paint', (.16, .21, .18)),        # the lobby's dark green-grey marble
                  ('MarbleVein', 'paint', (.42, .47, .43)),    # its pale veins and the floor's light squares
                  ('Asphalt', 'paint', (.035, .04, .04)),
                  ('Concrete', 'paint', (.34, .36, .33)),
                  ('Glass', 'paint', (.03, .09, .08)),         # the towers' dark green glass
                  ('Code', 'flat', (.12, 1.0, .3)))            # the falling code: crisp through the fog


class Palette:
    def __init__(self, modkit=True):
        pick = lambda paint, plain=BODY: paint if modkit else plain
        own = lambda name, kind='Paint', plain=BODY: pick(f'(DoNotEdit)LiveMat_{kind}_{name}', plain)
        self.modkit = modkit
        self.steel = pick(PAINT_GUNMETAL)       # machines, rails, the helicopter
        self.black = pick(PAINT_BLACK)          # suits, tyres, the dark of doorways
        self.white = pick(PAINT_WHITE)          # shirts, the twins' car, road lines
        self.bone = pick(PAINT_BONE)            # pale stone, plaster
        self.gold = pick(PAINT_GOLD)            # brass of the lobby, taxis
        self.red = pick(PAINT_RED)              # tail lights, warning paint
        self.blue = pick(PAINT_BLUE)            # police
        self.green = pick(PAINT_GREEN)          # road signs, plants
        self.marble = own('Marble')
        self.vein = own('MarbleVein')
        self.asphalt = own('Asphalt')
        self.concrete = own('Concrete')
        self.glass = own('Glass')
        self.land = BODY                        # takes the palette: green everywhere inside the simulation
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; fire and blasts
        self.code = own('Code', 'Flat', GLOW)   # the falling code
        self.amber = pick(FLAT_GOLD, GLOW)      # lamps, muzzle flashes, tracer
        self.ember = pick(FLAT_RED, INVERT)     # tail lights, the sentinels' eyes, fire
        self.pale = pick(FLAT_BONE, GLOW)       # white light, windows
        self.cyan = pick(FLAT_BLUE, GLOW)       # police lights, screens


def entry(root):
    return prop(root.name, root)

"""Materials of Rebel Run by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour whatever the
lighting does. `land` is left on the palette on purpose: dunes, snowfield and forest floor take each act's main
colour, so the ground is sand in the desert, blue-white on the ice and brown-green under the trees.
"""
from ..modelkit import (BODY, FLAT_BLUE, FLAT_BONE, FLAT_GOLD, FLAT_RED, GLOW, INVERT, PAINT_BLACK, PAINT_BLUE, PAINT_BONE,
                        PAINT_GOLD, PAINT_GREEN, PAINT_GUNMETAL, PAINT_RED, PAINT_WHITE, prop)

SPEED = 3.0
TINY, FULL = (.001, .001, .001), (1, 1, 1)
AWAY = (0, -90, 0)                  # where a moving part waits: far under the ground


class Palette:
    def __init__(self, modkit=True):
        pick = lambda paint, plain=BODY: paint if modkit else plain
        self.modkit = modkit
        self.adobe = pick(PAINT_BONE)           # sand-coloured plaster, pale stone, the desert's domes
        self.gold = pick(PAINT_GOLD)            # dunes in the sun, brass
        self.steel = pick(PAINT_GUNMETAL)       # machines, the empire's grey
        self.black = pick(PAINT_BLACK)
        self.white = pick(PAINT_WHITE)          # snow, the walker's armour lit by the snow, troopers
        self.red = pick(PAINT_RED)              # rust on the crawler, markings
        self.blue = pick(PAINT_BLUE)            # the rebels' colour: speeders, the generator's dish
        self.green = pick(PAINT_GREEN)          # leaves, ferns, moss
        self.land = BODY                        # takes the palette: it is the ground of each place
        # Two paints the level's own pack adds (saga_enemies.enemy_pack: prop materials): brown robes and rust.
        self.robe = pick('(DoNotEdit)LiveMat_Paint_RobeBrown', BODY)
        self.rust = pick('(DoNotEdit)LiveMat_Paint_RustBrown', BODY)
        # The desert's own paints, also from the pack, so that it reads warm whatever the lighting does: the bone
        # paint and a pale palette tint read as snow in the headset (the first playtest called the desert "Hoth-like").
        self.sand = pick('(DoNotEdit)LiveMat_Paint_DesertSand', BODY)          # the open sand and the dunes: deep ochre
        self.packed = pick('(DoNotEdit)LiveMat_Paint_PackedSand', BODY)        # the hard-packed track down the lane
        self.sandstone = pick('(DoNotEdit)LiveMat_Paint_Sandstone', BODY)      # domes, walls, rocks: warm tan plaster
        self.sun = pick('(DoNotEdit)LiveMat_Flat_SunPale', GLOW)               # the smaller sun: pale gold, not white
        self.sky = pick('(DoNotEdit)LiveMat_Flat_SkyBlue', GLOW)               # the high sky over the desert
        self.haze = pick('(DoNotEdit)LiveMat_Flat_SkyHaze', GLOW)              # its lower band, paler and warmer
        self.bark = BODY                       # takes the palette: brown under the trees
        # See-through light from the pack (additive: added to what is behind, not fogged; kit 0.10, Quest only): the
        # station's fireball and its ring of fire. None in the stock game, where the flat gold stands in.
        self.blast = pick('(DoNotEdit)LiveMat_Additive_BlastGlow', None)
        self.ring = pick('(DoNotEdit)LiveMat_Additive_RingFire', None)
        self.core = pick('(DoNotEdit)LiveMat_Additive_CoreWhite', None)
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; fire and blasts
        self.amber = pick(FLAT_GOLD, GLOW)      # lamps, the suns, tracer of the rebels
        self.ember = pick(FLAT_RED, INVERT)     # the empire's bolts, warning lights
        self.pale = pick(FLAT_BONE, GLOW)       # white light
        self.cyan = pick(FLAT_BLUE, GLOW)       # screens, the generator's field


def entry(root):
    return prop(root.name, root)

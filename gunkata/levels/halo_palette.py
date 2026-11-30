"""Materials of Ring Assault by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour. `cov` is
left on the palette on purpose: the invaders' hulls take the act's main colour, which is purple wherever they fly.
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
        # The human side: olive hulls, grey steel, black rubber and glass.
        self.unsc = pick(PAINT_GREEN)
        self.steel = pick(PAINT_GUNMETAL)
        self.black = pick(PAINT_BLACK)
        self.white = pick(PAINT_WHITE)
        self.bone = pick(PAINT_BONE)            # sand, pale stone, old builders' plating
        self.gold = pick(PAINT_GOLD)
        self.red = pick(PAINT_RED)
        self.navy = pick(PAINT_BLUE)            # the invaders' second colour: dark blue plates on purple hulls
        self.green = pick(PAINT_GREEN)          # grass and pines
        # The invaders' hulls: the palette's main colour (purple in their acts).
        self.cov = BODY
        self.rock = BODY                        # takes the palette: it is the land
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; fire and plasma bursts
        self.blue = pick(FLAT_BLUE, GLOW)       # lines of light that stay blue: the builders' work
        self.amber = pick(FLAT_GOLD, GLOW)      # tracer, lamps, holograms
        self.ember = pick(FLAT_RED, INVERT)
        self.pale = pick(FLAT_BONE, GLOW)       # white light


def entry(root):
    return prop(root.name, root)

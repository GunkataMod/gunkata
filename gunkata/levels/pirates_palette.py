"""Materials of the level `pirates` by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour and flat
colours that read as light. `wood` and `rock` are left on the palette on purpose: timber, rock and the sea's floor
take the act's main colour, so each place tints its own (blue under the moon, orange in the fires).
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
        self.black = pick(PAINT_BLACK)          # the black ship, its sails, iron, cannon
        self.iron = pick(PAINT_GUNMETAL)        # cannon, chains, the fort's guns, the beast's skin
        self.stone = pick(PAINT_GUNMETAL)       # the fort and the cave's carved stone
        self.white = pick(PAINT_WHITE)          # plastered walls, sails of the ship we stand on
        self.bone = pick(PAINT_BONE)            # sand, rope, bone, the beast's suckers, figures
        self.gold = pick(PAINT_GOLD)            # treasure, brass, gilding
        self.red = pick(PAINT_RED)              # roof tiles, the beast's throat, flags
        self.navy = pick(PAINT_BLUE)            # the sea
        self.green = pick(PAINT_GREEN)          # weed, copper gone green, palms
        # The beach's sand, paints the level's own pack adds (pirates_enemies.enemy_pack: prop materials): the bone
        # paint read as white in the headset. The stock build leaves them on the palette.
        self.sand = pick('(DoNotEdit)LiveMat_Paint_BeachSand')       # dry sand: golden tan
        self.wet_sand = pick('(DoNotEdit)LiveMat_Paint_WetSand')     # wet sand by the surf, the ripples
        self.wood = BODY                        # timber takes the palette
        self.rock = BODY                        # and so does rock
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; fire and bursts
        self.fire = pick(FLAT_RED, INVERT)      # flames, muzzle fire
        self.flame = pick(FLAT_GOLD, INVERT)    # lanterns, the hot heart of a flash, sparks, gold's glint
        self.moon = pick(FLAT_BONE, GLOW)       # moonlight, foam, the moon
        self.sea = pick(FLAT_BLUE, GLOW)        # light in the water, the maelstrom's glow


def entry(root):
    return prop(root.name, root)

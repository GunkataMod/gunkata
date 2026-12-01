"""Materials of the level `rapture` by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour and flat
colours that read as light, and the level's own pack (rapture_enemies.enemy_pack) adds eight more: a deep teal and a
deeper sea paint, dark wood, copper, and four neon lights (teal, pink, green, amber). `stone` is left on the palette
on purpose: the plaster and marble of each place take the act's main colour.
"""
from ..modelkit import (BODY, FLAT_BLUE, FLAT_BONE, FLAT_GOLD, FLAT_RED, GLOW, INVERT, PAINT_BLACK, PAINT_BLUE, PAINT_BONE,
                        PAINT_GOLD, PAINT_GREEN, PAINT_GUNMETAL, PAINT_RED, PAINT_WHITE, prop)

SPEED = 3.0
TINY, FULL = (.001, .001, .001), (1, 1, 1)
AWAY = (0, -90, 0)                  # where a moving part waits: far under the ground
PACK = lambda kind, name: f'(DoNotEdit)LiveMat_{kind}_{name}'


class Palette:
    def __init__(self, modkit=True):
        pick = lambda paint, plain=BODY: paint if modkit else plain
        self.modkit = modkit
        self.brass = pick(PAINT_GOLD)           # brass and bronze: the city's trim, the statues, the bathysphere's bands
        self.steel = pick(PAINT_GUNMETAL)       # rivets, machinery, the turret, the guardian's suit
        self.black = pick(PAINT_BLACK)
        self.white = pick(PAINT_WHITE)          # marble, plaster figures, tiles
        self.bone = pick(PAINT_BONE)            # cream plaster, posters' paper
        self.red = pick(PAINT_RED)              # banners, velvet, the clown's mouth
        self.navy = pick(PAINT_BLUE)            # deep glass, the tunnel's frames
        self.green = pick(PAINT_GREEN)          # kelp, the office's leather and lamps
        self.teal = pick(PACK('Paint', 'DecoTeal'), PAINT_BLUE if modkit else BODY)       # the city's teal enamel and tiles
        self.sea = pick(PACK('Paint', 'DeepSea'), PAINT_BLACK if modkit else BODY)        # the dark water beyond the glass
        self.wood = pick(PACK('Paint', 'DecoWood'))                                        # panelling, the desk, the stage
        self.copper = pick(PACK('Paint', 'DecoCopper'), PAINT_GOLD if modkit else BODY)   # the bathysphere, the guardian's helmet
        self.stone = BODY                       # takes the palette: plaster, marble and rock take the act's main colour
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; sparks, fire
        self.pale = pick(FLAT_BONE, GLOW)       # white light: lamps, the windows' glare
        self.amber = pick(PACK('Flat', 'Amber'), GLOW)     # warm lit windows, the guardian's portholes when calm
        self.gold = pick(FLAT_GOLD, GLOW)       # gilded light
        self.ember = pick(FLAT_RED, INVERT)     # warning lights, the guardian's portholes when angry
        self.cyan = pick(FLAT_BLUE, GLOW)       # the core's light, electricity
        self.neon_teal = pick(PACK('Flat', 'NeonTeal'), GLOW)
        self.neon_pink = pick(PACK('Flat', 'NeonPink'), INVERT)
        self.neon_green = pick(PACK('Flat', 'NeonGreen'), GLOW)


def entry(root):
    return prop(root.name, root)

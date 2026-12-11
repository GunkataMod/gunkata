"""Road finish and architectural kit for the ten chase places."""
from math import pi

from .. import grid_chase as chase, grid_places as grid
from ..grid_craft import GridPalette
from . import derezzed_chase_slice as slice_t
from ..lighting import Look
from ..modelkit import (BODY, GLOW, FLAT_BLUE, FLAT_GOLD, FLAT_RED,
                        PAINT_BLACK, PAINT_BLUE, PAINT_GREEN, PAINT_GUNMETAL,
                        PAINT_RED)

# Main, fog and glow belong to the lighting family. The paint and trim keep
# each structure identifiable when it is seen from the preceding place.
LOOKS = {
    'launch': Look('163B5F', '226183', '70DBFF'),
    'glass': Look('436D8E', '6389AD', '66CFFF'),
    'span': Look('326C70', '4B9995', '66F2E2'),
    'ramp': Look('204D42', '3D7960', '83F0C6'),
    'arena': Look('543378', '784DAD', 'C77AFF'),
    'club': Look('79384F', 'A65369', 'FF759B'),
    'city': Look('243C53', '3E6785', '6DDCFF'),
    'viaduct': Look('624022', '9C6035', 'FFAE5A'),
    'trench': Look('232C63', '384F93', '83B5FF'),
    'bridge': Look('326B70', '478D91', '66F0EA'),
}
FINISHES = {
    # Body, shoulder, trim, secondary trim.
    'launch': (PAINT_BLACK, PAINT_GUNMETAL, FLAT_BLUE, GLOW),
    'glass': (PAINT_BLUE, PAINT_GUNMETAL, GLOW, FLAT_BLUE),
    'span': (PAINT_GREEN, PAINT_GUNMETAL, GLOW, FLAT_BLUE),
    'ramp': (PAINT_GREEN, PAINT_GUNMETAL, GLOW, FLAT_BLUE),
    'arena': (PAINT_GUNMETAL, PAINT_BLACK, GLOW, FLAT_BLUE),
    'club': (PAINT_RED, PAINT_GUNMETAL, GLOW, FLAT_RED),
    'city': (PAINT_BLACK, PAINT_GUNMETAL, GLOW, FLAT_BLUE),
    'viaduct': (PAINT_GUNMETAL, PAINT_BLACK, FLAT_GOLD, FLAT_BLUE),
    'trench': (PAINT_BLUE, PAINT_BLACK, GLOW, FLAT_BLUE),
    'bridge': (PAINT_GUNMETAL, PAINT_GREEN, GLOW, FLAT_BLUE),
}


class PlacePalette(GridPalette):
    def __init__(self, key, modkit):
        super().__init__(modkit)
        if modkit:
            self.ally, self.plate, self.trim, self.signal = FINISHES[key]
        else:
            self.trim = self.signal = self.glow


def _road(kit, half, key):
    """Give the wearing course and its lane markings the scale of the place."""
    width = 3.1 if key == 'span' else half - .3 if key == 'club' else 2.2
    name = 'ChaseRoad'

    def build(root):
        centre, shoulder = root.shape(kit.p.ally), root.shape(kit.p.plate)
        line, seam = root.shape(kit.p.trim), root.shape(kit.p.signal)
        centre.box((0, .002, 0), (2 * width, .006, 6))
        for side in (-1, 1):
            shoulder.box((side * (half + width) / 2, .002, 0), (half - width, .006, 6))
            if key in ('span', 'club', 'trench'):
                line.box((side * width, .012, 0), (.10, .012, 6))
            elif key in ('ramp', 'arena', 'viaduct'):
                for z in (-2, 0, 2):
                    line.box((side * 2.34, .012, z), (.14, .012, .85))
                    seam.box((side * (half - .4), .012, z), (.20, .012, 1.2))
            else:
                line.box((side * 2.34, .012, 0), (.065, .012, 3.8))
                seam.box((side * (half - .35), .012, 0), (.095, .012, 6))
        if key in ('span', 'club', 'bridge'):
            seam.box((0, .008, -2.94), (2 * width, .008, .07))
    kit.part(name, build)
    return name


def _grid_panel(kit):
    def build(root):
        hull, light = root.shape(kit.p.hull), root.shape(kit.p.trim)
        hull.box((0, -.08, 0), (15, .08, 12))
        for x in range(-6, 7, 3):
            light.box((x, -.033, 0), (.025, .016, 12))
        for z in (-6, -3, 0, 3):
            light.box((0, -.033, z), (15, .016, .025))
    kit.part('ChaseOuterGrid', build)


def _rim_platform(kit):
    def build(root):
        frame, deck, light = (root.shape(material) for material in
                              (kit.p.plate, PAINT_BLUE if kit.p.modkit else BODY, kit.p.trim))
        outline = ((-1.5, -1.2), (-1, -1.7), (1, -1.7), (1.5, -1.2),
                   (1.5, 1.2), (1, 1.7), (-1, 1.7), (-1.5, 1.2))
        deck.profile(outline, -.06, .06, axis='y')
        for (x, z), (xx, zz) in zip(outline, outline[1:] + outline[:1]):
            frame.tube((x, -.12, z), (xx, -.12, zz), .15, sides=4)
            light.tube((x, -.03, z), (xx, -.03, zz), .045, sides=4)
        frame.tube((-.85, -.1, 0), (1.1, -.7, 0), .13, sides=4)
        frame.tube((1.1, -.7, 0), (1.45, -.12, 0), .13, sides=4)
    kit.part('ChaseRimPlatform', build)


def _frame(kit):
    def build(root):
        body, light, red, amber = (root.shape(material) for material in
                                   (kit.p.ally, kit.p.signal, kit.p.trim, kit.p.hot))
        for side in (-1, 1):
            x = side * 8.4
            body.box((x, 2.65, 0), (1.4, 5.3, 1.65))
            body.tube((x, 5.0, 0), (side * 6.5, 7.3, 0), .76, sides=4)
            light.box((x - side * .46, 2.75, -.84), (.105, 4.75, .07))
            red.box((x + side * .45, 3.02, -.86), (.105, 3.55, .07))
            amber.box((x, 4.65, -.87), (.42, .42, .11))
        body.box((0, 7.35, 0), (13.6, .78, 1.3))
        red.box((0, 7.57, -.665), (12.8, .09, .06))
        for x in (-4.5, 0, 4.5):
            light.box((x, 7.15, -.67), (3.4, .12, .06))
    kit.part('ChaseLightFrame', build)


def _channel(kit):
    def build(root):
        plate, light = root.shape(kit.p.ally), root.shape(kit.p.glow)
        tracer = root.shape(FLAT_BLUE if kit.p.modkit else kit.p.glow)
        plate.box((.35, .33, 0), (.7, .66, 5.9))
        plate.box((.45, .68, 0), (.95, .14, 5.9), taper=(.75, 1))
        light.box((-.027, .57, 0), (.04, .09, 5.9))
        tracer.box((.05, .77, 0), (.09, .025, 5.9))
        for z in (-2.4, -.25, 1.9):
            plate.box((-.025, .31, z), (.07, .33, .6))
            light.box((-.06, .31, z), (.03, .13, .38))
        # Cooling fins turn the low edging into a readable open channel.
        for z in (-2.2, 2.2):
            plate.box((.63, .35, z), (1.3, .65, .29), taper=(.6, 1))
            tracer.box((.73, .51, z - .17), (.89, .07, .05))
            root.shape(kit.p.line).box((.25, .70, z - .18), (.38, .065, .05))
    kit.part('ChaseChannelRim', build)


def _launch_fork(kit):
    def build(root):
        metal, rail, beacon = (root.shape(m) for m in (kit.p.ally, kit.p.trim, kit.p.signal))
        for side in (-1, 1):
            knee = (side * 7.5, 5.2, 0)
            for foot, tip in (((side * 8.5, 0, 0), knee),
                              (knee, (side * 3.0, 7.6, 0)),
                              (knee, (side * 6.0, 9.0, .6))):
                metal.tube(foot, tip, .70, sides=4)
                rail.tube((*foot[:2], foot[2] - .68), (*tip[:2], tip[2] - .68), .11, sides=4)
            beacon.box((side * 3.0, 7.6, -.12), (.62, .25, .40))
    kit.part('ChaseLaunchFork', build)


def _span_support(kit):
    def build(root):
        body = root.shape(kit.p.plate)
        light = root.shape(kit.p.trim)
        body.box((0, -1.1, 0), (.24, 2.2, .30))
        body.tube((0, -2.15, 0), (0, -.1, 2.8), .14, sides=4)
        light.tube((-.07, -1.93, -.14), (-.07, -.12, -.14), .085, sides=4)
    kit.part('ChaseSpanSupport', build)


def _span_mast(kit):
    def build(root):
        body, light = root.shape(kit.p.plate), root.shape(kit.p.trim)
        body.tube((0, -2.7, 0), (.22, 4.5, 0), .29, sides=4)
        light.tube((-.16, -.15, -.22), (.06, 4.55, -.22), .075, sides=4)
        for z in (-4.5, 4.5):
            light.tube((.22, 4.5, 0), (-.70, -.11, z), .043, sides=4)
    kit.part('ChaseSpanMast', build)


def paint_structure(model, palette):
    """Use the city's solid colours on a legacy place model."""
    def paint(node):
        for part in node['components']:
            if part['type'] == 'MeshRenderer':
                part['materials'] = [materials.get(mat, mat) for mat in part['materials']]
        for child in node['children']:
            paint(child)

    materials = {chase.BODY_MATERIAL: palette.ally, chase.ACCENT_MATERIAL: palette.line}
    paint(model['object'])
    return model


def _beacon(kit):
    """A red signal canister with an amber window on the approach face."""
    def build(root):
        body, red, amber = (root.shape(material) for material in (kit.p.ally, kit.p.line, kit.p.hot))
        body.box((0, 0, 0), (.88, 1.28, .82), taper=(.78, .9))
        for x in (-.37, .37):
            red.box((x, 0, -.43), (.105, 1.10, .09))
        amber.box((0, .17, -.435), (.47, .28, .09))
        body.box((0, .93, 0), (.09, .74, .14))
    kit.part('ChaseSignalBeacon', build)


def _arena_stands(kit):
    """Stepped seating and floodlight banks stay outside the open track."""
    def build(root):
        structure, seats = root.shape(kit.p.plate), root.shape(kit.p.ally)
        edge = root.shape(kit.p.trim)
        for tier in range(5):
            x, y = .68 + tier * 1.18, .55 + tier * .64
            structure.box((x, y / 2, 0), (1.24, y, 5.45))
            edge.box((x - .63, y - .08, 0), (.05, .08, 5.43))
            for z in (-1.92, -1.28, -.64, 0, .64, 1.28, 1.92):
                seats.box((x + .16, y + .13, z), (.54, .26, .43))
    kit.part('ChaseArenaBleachers', build)

    def bank(root):
        structure, lamps = root.shape(kit.p.ally), root.shape(kit.p.signal)
        structure.box((0, 3.70, 0), (.27, 7.4, .3))
        structure.box((-.21, 7.16, 0), (.52, .63, 2.5))
        for z in (-.87, -.29, .29, .87):
            lamps.box((-.48, 7.17, z), (.10, .34, .43))
    kit.part('ChaseArenaFloodlights', bank)


def _overpass_trim(kit):
    def build(root):
        body, red, amber = (root.shape(material) for material in (kit.p.ally, kit.p.line, kit.p.hot))
        for z in (-.86, .86):
            body.box((0, -.22, z), (17.5, .45, .35))
            red.box((0, -.42, z - .18), (16.95, .10, .08))
        for x in (-7.2, 7.2):
            body.box((x, -.10, -1.29), (1.28, .52, .23))
            amber.box((x, -.10, -1.44), (.90, .26, .08))
    kit.part('ChaseOverpassTrim', build)


def _pylon_trim(kit):
    def build(root):
        red, cyan = (root.shape(material) for material in (kit.p.signal, kit.p.glow))
        for z in (-1.02, 1.02):
            red.box((.07, 2.98, z), (.10, 5.92, .06))
            red.box((.74, 5.94, z), (1.40, .15, .06))
        cyan.box((-.022, 5.68, 0), (.095, .12, 2.04))
    kit.part('ChasePylonTrim', build)


def _fortress_trim(kit):
    def build(root):
        body, red, cyan, amber = (root.shape(material) for material in
                                  (kit.p.ally, kit.p.line, kit.p.glow, kit.p.hot))
        body.box((0, 2.10, .08), (2.23, 3.74, .17))
        for x in (-1.05, 1.05):
            red.box((x, 2.1, 0), (.10, 3.6, .08))
        red.box((0, .35, 0), (2.15, .10, .08))
        cyan.box((0, 3.90, 0), (2.15, .13, .08))
        amber.box((0, 3.5, 0), (.64, .16, .09))
    kit.part('ChaseFortressTrim', build)


def architecture(palette, place, zbar):
    kit = grid.Kit(palette)
    kit.dark = palette.hull
    kit.white = palette.ally  # The club wall uses the place's rose paint.
    _grid_panel(kit)
    _rim_platform(kit)
    _frame(kit)
    _channel(kit)
    _launch_fork(kit)
    _span_support(kit)
    _span_mast(kit)
    _beacon(kit)
    _arena_stands(kit)
    _overpass_trim(kit)
    _pylon_trim(kit)
    _fortress_trim(kit)
    grid._sky_bridge(kit)
    grid._disc_stack(kit)
    grid._disc_block(kit)
    grid._light_bridge(kit)
    grid._ledge(kit)
    grid._club_wall(kit)
    grid._club_bar(kit)
    grid._dj_bridge(kit)
    grid._pylon(kit)
    grid._trench_wall(kit)
    grid._trench_wall(kit, door=True)
    towers = [grid._tower(kit, height, door=True) for height in (12, 18, 24)]
    ramp, viaduct, crown = chase._ramp(), chase._viaduct(), chase._core_crown()
    inset = chase._viaduct_inset('ChaseViaductChevron', 1)
    for model in (ramp, viaduct, inset, crown):
        kit.models[model['key']] = paint_structure(model, palette)

    key, half = place['key'], place['lane_half']
    start, stop = zbar(place['first_bar']), zbar(place['last_bar'] + 1)
    road = _road(kit, half, key)
    for bay in range(round((stop - start) / 6)):
        z = start + 3 + 6 * bay
        if slice_t.in_void(z - 3, z + 3):
            # slice T: the road narrows over a lower deck (take 23: never under the scale the loading builds hold, 1.3/6)
            narrow = max(slice_t.ROAD_NARROW / half, slice_t.ROAD_NARROW / 6) if slice_t.TAKE23 else slice_t.ROAD_NARROW / half
            kit.put(road, 0, z, scale=(narrow, 1, 1))
        else:
            kit.put(road, 0, z)
        for side in (-1, 1):
            if bay % 2 == 0 and key not in ('bridge', 'span', 'club'):
                kit.put('ChaseOuterGrid', side * (half + 7.5), z + 3, y=-3.5 if key == 'span' else 0)
            if key == 'glass':
                kit.side('GridDiscStack', side * 13.3, z)
                kit.put('ChaseRimPlatform', side * 9.6, z - 1.0, y=2.7 + bay % 2 * 1.25,
                        yaw=side * pi / 6, scale=(1.50, 1.0, 1.33))
                kit.side('GridLightBridge', side * 11.25, z - 1.0, y=3.5 + bay % 2 * 1.2,
                         scale=(2.0, 1, 1))
            elif key == 'span':
                kit.side('ChaseSpanSupport', side * 5.72, z)
                if bay in (0, 3):
                    kit.side('ChaseSpanMast', side * 6.3, z)
            elif key == 'ramp' and bay in (1, 3):
                # Leave both service-gate approaches on the flat road beside the ramps.
                kit.put('GridServiceRamp', side * 12, z + side * .8, yaw=side * pi / 24,
                        scale=(1.45, 1.25, 1.0))
            elif key == 'arena':
                kit.side('ChaseArenaBleachers', side * (half + .85), z)
                if bay % 2 == (side > 0):
                    kit.side('ChaseArenaFloodlights', side * (half + 6.2), z)
            elif key == 'club':
                if slice_t.dress_clear(side, z - 3, z + 3):
                    kit.side('GridClubWall', side * 8.95, z)
            elif key in ('city', 'viaduct') and (key == 'city' or bay % 2 == 0):
                # Stagger the depth as well as the height so the tower profiles separate in fog.
                kit.side(towers[(bay + (side > 0)) % 3], side * (11.5 + bay % 2 * 1.8),
                         z + side * 1.05)
            elif key == 'trench':
                wall = 'GridTrenchWallDoor' if bay % 3 == 2 else 'GridTrenchWall'
                # Stagger the coolant rim heights to leave sky around the flyover.
                height = .58 if (bay + (side > 0)) % 3 == 1 else .38
                if slice_t.crossing_clear(side, 8.6, 10.0, z - 3, z + 3):     # take 17: no wall across a runner's path
                    kit.side(wall, side * 9.3, z, scale=(1, height, 1))
                if bay % 2 == 0:
                    kit.side(towers[(bay + (side > 0)) % 3], side * 15, z + side * 1.3)
            elif key == 'bridge':
                pylon_z = z + side * 1.5
                kit.side('GridPortalPylon', side * 8.6, pylon_z)
                kit.side('ChasePylonTrim', side * 8.6, pylon_z)


        if key == 'viaduct':
            # The first bays make the pinch. Later ones clear the diagonal runners' full paths.
            width = 1.03 if bay < 3 else 1.06
            if slice_t.dress_clear(-1, z, z + 5) and slice_t.dress_clear(1, z, z + 5):     # slice T: not across a wide man's sight
                kit.put('ChaseLightFrame', 0, z + 2.5, scale=(width, .65, 1))
            kit.put('ChaseViaductChevron', 0, z - .7, yaw=pi if bay % 2 else 0)
            if bay in (2, 6):
                side = -1 if bay == 2 else 1
                kit.side('GridFractureDeck', side * 14.1, z, scale=(1, .9, .86))
    if key == 'launch':
        for z in (start + 13, start + 26):
            kit.put('ChaseLaunchFork', 0, z)
    elif key == 'glass':
        kit.side('GridDiscBlock', -8.4, start + 17.8, y=2.9, scale=(1.3, 1, 1.6))
        kit.put('ChaseSignalBeacon', -5.9, start + 20.4, y=3.45)
    elif key == 'span':
        kit.put('ChaseSignalBeacon', 4.75, start + 13.8, y=3.30)
    elif key == 'ramp':
        kit.put('ChaseSignalBeacon', -5.4, start + 23, y=3.35)
    elif key == 'club':
        if slice_t.TAKE != '17':           # take 17: the bar hid and was run through by the transplanted right trio
            kit.side('GridClubBar', 8.05, start + 19)
        kit.put('GridDJBridge', 0, start + 30, y=2.4, scale=(1.65, 1, 1))
        kit.put('ChaseSignalBeacon', 5.2, start + 8.2, y=3.25)
    elif key == 'city':
        z = start + 11.5
        if slice_t.TAKE != '17':           # take 17: the sky bridge hid and was run through by the raised men at 58-60 s
            kit.put('GridSkyBridge', 0, z, scale=(1.14, .64, 1.0))
            kit.put('ChaseOverpassTrim', 0, z, y=4.86)
        kit.side('GridLedge', -8.4, z - 3.1, y=3.25, scale=(.95, 1, 1.6))
        kit.put('ChaseSignalBeacon', -5.15, z - 2.3, y=3.45)
    elif key == 'trench':
        if slice_t.TAKE != '17':           # take 17: it stood in front of the right gantry's men at 82.7-83
            kit.put('ChaseSignalBeacon', 5.05, start + 14.7, y=3.45)
    elif key == 'bridge':
        z = start + 48
        kit.put('GridCoreCrown', 0, z, scale=(.65, .52, .68))
        for side in (-1, 1):
            kit.put('ChaseFortressTrim', side * 9.45, z - 2.43)
    return kit

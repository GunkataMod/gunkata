"""Original foreground wreckage, ruins, and scrap defenses for Scrap Basilica."""

from math import cos, pi, sin, sqrt

from .battlefield import _hull, _tusk
from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _prop
from .city import SolidMesh


OXBLOOD_MATERIAL = '(DoNotEdit)LiveMat_PedestriansAlt'


def _panel(mesh, outline, depth):
    """Thicken a convex, dented armor plate or a folded section of cloth."""
    front = [(x, y, z - depth / 2) for x, y, z in outline]
    back = [(x, y, z + depth / 2) for x, y, z in outline]
    mesh.face(front[::-1])
    mesh.face(back)
    for index in range(len(front)):
        following = (index + 1) % len(front)
        mesh.face((front[index], front[following], back[following], back[index]))


def _beam(mesh, start, end, width, depth=None):
    """A solid brace with arbitrary tilt and a square-cut end."""
    dx, dy, dz = (last - first for first, last in zip(start, end))
    length = sqrt(dx * dx + dy * dy + dz * dz)
    horizontal = sqrt(dx * dx + dz * dz)
    side = (-dz / horizontal, 0, dx / horizontal) if horizontal else (1, 0, 0)
    across = (dy * side[2] / length, (dz * side[0] - dx * side[2]) / length,
              -dy * side[0] / length)
    depth = width if depth is None else depth

    def ring(point):
        return [tuple(value + w * width / 2 * a + d * depth / 2 * b
                      for value, a, b in zip(point, side, across))
                for w, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    front, back = ring(start), ring(end)
    mesh.face(front[::-1])
    mesh.face(back)
    for i in range(4):
        j = (i + 1) % 4
        mesh.face((front[i], front[j], back[j], back[i]))


def _stone(mesh, x, z, radius, levels, *, lean=(0, 0)):
    """Uneven masonry courses with battered corners and a broken top."""
    uneven = (.89, 1.04, .88, 1.14, 1.02, .93, 1.08)
    rings = []
    for index, (height, size) in enumerate(levels):
        fraction = index / (len(levels) - 1)
        ring = []
        for point, edge in enumerate(uneven):
            angle = point * 2 * pi / len(uneven)
            raise_top = (.25 * sin(point * 2.1) - .09 * cos(point * 3)) if fraction == 1 else 0
            grain = radius * size * edge
            ring.append((x + lean[0] * fraction + cos(angle) * grain,
                         height + raise_top,
                         z + lean[1] * fraction + sin(angle) * grain))
        rings.append(ring)
    for low, high in zip(rings, rings[1:]):
        for point in range(len(uneven)):
            following = (point + 1) % len(uneven)
            mesh.face((low[point], high[point], high[following], low[following]))
    mesh.face(rings[-1][::-1])


def _ruins():
    masonry, iron = SolidMesh(), SolidMesh()
    _stone(masonry, -1.85, -.9, 1.60, ((-1.1, 1.22), (.50, 1.19), (1.33, .90),
                    (5.82, .68), (7.54, .51)), lean=(.48, -.18))
    _stone(masonry, 1.74, .7, 1.37, ((-.92, 1.36), (.47, 1.18), (1.24, .91),
                    (3.12, .79), (4.28, .64)), lean=(-.42, -.28))
    # Part of the arch tore away with the pier, exposing a tooth of its vault.
    _panel(masonry, ((-2.02, 5.90, -.88), (-1.09, 5.96, -.74),
                     (.57, 8.35, -.55), (-.26, 8.60, -.74), (-1.44, 7.90, -.98)), .74)
    _beam(iron, (-1.35, 7.66, -.68), (-.33, 10.28, -1.04), .17)
    _beam(iron, (1.53, 3.48, -.20), (.59, 4.93, -.65), .18)
    for x, z, size in ((-2.9, -2.75, .70), (-.68, -2.46, .85), (2.38, -1.3, 1.03),
                      (2.81, 2.40, .76), (0, 2.52, .94)):
        _stone(masonry, x, z, size, ((-.42, 1.18), (.34, 1.02), (.76 + .27*size, .63)), lean=(.18, -.27))
    return _prop("BasilicaBrokenReliquary", masonry.child("Broken vault and masonry", BODY_MATERIAL),
                 iron.child("Exposed tie rods", OXBLOOD_MATERIAL))


def _barricade():
    scrap = SolidMesh()
    for x, z, size in ((-3.35, .35, .88), (-1.31, -.25, 1.04), (1.04, .10, .83), (3.32, .67, .70)):
        _stone(scrap, x, z, size, ((-.68, 1.32), (.35, 1.03), (.81 + size, .70)), lean=(.22, -.46))
    for x, y, z, width, height in ((-2.93, .62, -.83, 2.78, 2.22), (-.71, 1.05, -1.48, 2.31, 2.72),
                                   (1.32, .50, -.89, 2.23, 1.59), (3.19, .73, -.38, 1.86, 2.39)):
        _panel(scrap, ((x-width*.51, y-.75, z+.22), (x+width*.46, y-.58, z+.18),
                       (x+width*.42, y+height, z-.35),
                       (x-width*.47, y+height*.76, z-.20)), .24)
        for rib in (-.28, 0, .28):
            base = x + width*rib
            _beam(scrap, (base, y-.40, z-.09), (base-.11, y+height*.72, z-.34), .085, .16)
    _beam(scrap, (-3.84, .20, -.55), (-1.32, 4.88, .74), .40, .24)
    _beam(scrap, (2.42, .55, -.92), (3.47, 4.52, .15), .39, .24)
    _beam(scrap, (-.71, 1.28, -1.62), (3.03, 2.17, -.95), .19)
    for x, z, length in ((-3.91, 2.24, 1.16), (-.4, 2.0, .98), (3.76, 1.48, 1.34)):
        _beam(scrap, (x, -.66, z), (x - .77, 2.03 + length, z-1.45), .23)
    return _prop("BasilicaWeldedRoadblock", scrap.child("Corrugated rail and dirty armor", BODY_MATERIAL))


def _wreck():
    body, track = SolidMesh(), SolidMesh()
    body.loft(((-5.22, 1.72, -.48, .77), (-3.66, 2.36, -.12, 1.64),
               (-.10, 2.72, .42, 2.21), (2.81, 2.59, .75, 2.83), (4.20, 1.86, 1.24, 2.38)))
    _hull(body, ((-1.91, 1.14, 1.70, 3.04), (-.56, 1.74, 1.87, 3.67),
                 (1.58, 1.38, 2.39, 4.26), (2.52, .72, 2.55, 4.06)), center_x=.64)
    _beam(body, (.97, 3.24, -.51), (2.70, 3.83, -4.12), .77)
    _beam(body, (2.58, 3.80, -3.96), (3.61, 3.39, -5.10), .55)
    _panel(body, ((-.92, 3.01, 1.17), (.38, 3.08, 1.61), (.76, 4.70, 1.89),
                  (-.54, 4.99, 1.32)), .26)
    for side in (-1, 1):
        x = side * 2.88
        _hull(track, ((-4.69, .53, -.46, .72), (-3.62, .77, -.46, 1.07),
                      (2.94, .74, .30, 1.89), (4.52, .56, .60, 1.80)), center_x=x)
        for index, z in enumerate((-4.05, -3.32, -2.59, -1.86, -1.13, -.40, .33, 1.06, 1.79, 2.52, 3.25, 3.98)):
            if side < 0 and index in (2, 3, 6):
                continue
            track.box((x+side*.045*(index % 4), .83 + .104*(z+4), z), (1.57, .29, .53))
        for z, y in ((-3.17, .23), (-1.06, .45), (1.09, .75), (3.01, 1.14)):
            _beam(track, (x, y, z), (x+side*.88, y-.02, z+.06), .91, .83)
    _panel(body, ((-3.34, .03, -1.7), (-2.69, .31, -1.67), (-2.70, 1.37, -3.18),
                  (-4.05, .83, -3.47)), .18)
    _beam(body, (-1.42, 2.84, 2.14), (-1.67, 5.37, 3.13), .082)
    return _prop("BasilicaBurntSiegeCrawl", body.child("Fire-scarred assault hull", BODY_MATERIAL),
                 track.child("Broken belts and road wheels", BODY_MATERIAL))


def _crater():
    earth, remnants = SolidMesh(), SolidMesh()
    variation = (.84, 1.03, 1.16, .92, .97, 1.21, 1.05, .89, 1.11, 1.)
    rings = []
    for width, y in ((1.16, -.12), (2.36, .92), (3.32, .34), (3.52, -.68)):
        ring = []
        for index, size in enumerate(variation):
            angle = index * 2 * pi / len(variation)
            ring.append((width*size*cos(angle), y + .28*sin(index*2.21)*(width/3.52),
                         width*.87*size*sin(angle)))
        rings.append(ring)
    for inside, outside in zip(rings, rings[1:]):
        for i in range(len(variation)):
            j = (i + 1) % len(variation)
            earth.face((outside[i], inside[i], inside[j], outside[j]))
    earth.face(rings[0][::-1])
    for x, z, lift in ((-2.29, -1.08, .63), (1.45, -2.08, 1.06), (.75, 2.08, .76), (2.25, .42, 1.30)):
        _stone(earth, x, z, .59, ((-.54, 1.2), (.62, 1), (lift+.47, .48)), lean=(-.23, .09))
    _panel(remnants, ((-.64, .43, -2.23), (.32, .45, -2.16), (.88, 1.74, -2.62),
                      (-.43, 1.42, -2.96)), .16)
    _beam(remnants, (-1.97, .40, 1.09), (-1.56, 2.16, 2.42), .18, .09)
    return _prop("BasilicaShellCrater", earth.child("Fractured shell berm", BODY_MATERIAL),
                 remnants.child("Embedded iron shards", OXBLOOD_MATERIAL))


def _banners():
    frame, cloth, patch = SolidMesh(), SolidMesh(), SolidMesh()
    _stone(frame, 0, 0, 1.54, ((-.86, 1.1), (.41, 1.03), (.78, .67)), lean=(.15, -.05))
    _beam(frame, (-.10, -.65, .16), (-.24, 4.74, .23), .34, .39)
    _beam(frame, (-.24, 4.74, .23), (.52, 8.02, -.41), .27, .30)
    _tusk(frame, (.52, 7.95, -.41), (.71, 9.05, -.31), .62)
    _beam(frame, (.30, 7.43, -.31), (3.89, 7.02, -.84), .19, .22)
    _beam(frame, (-.67, .20, 1.32), (-.24, 4.74, .23), .16, .21)
    # The free lower edge is cut into torn strips. Every panel has a visible fold.
    top = ((.58, 7.43, -.44), (1.24, 7.38, -.67), (1.93, 7.31, -.68),
           (2.65, 7.20, -.46), (3.30, 7.10, -.61), (3.87, 7.04, -.86))
    middle = ((.56, 5.60, -.30), (1.25, 5.63, -.83), (1.94, 5.61, -.92),
              (2.69, 5.52, -.43), (3.29, 5.43, -.49), (3.84, 5.38, -.73))
    hem = ((.64, 3.56, -.33), (1.28, 3.49, -.60), (1.96, 3.54, -.62),
           (2.75, 3.51, -.44), (3.42, 4.13, -.56), (3.72, 4.72, -.94))
    for i in range(len(top) - 1):
        j = i + 1
        _panel(cloth, (middle[i], middle[j], top[j], top[i]), .047)
        rip = (hem[j][0]-.045, hem[j][1] + (.66 if i in (1, 3) else .17), hem[j][2])
        _panel(cloth, (hem[i], rip, middle[j], middle[i]), .043)
    for start, stop, size in (((1.70, 6.42, -.93), (2.83, 6.40, -.68), .24),
                              ((1.68, 6.38, -.93), (2.17, 4.93, -.84), .20),
                              ((2.17, 4.93, -.84), (2.84, 6.36, -.70), .19),
                              ((2.26, 6.33, -.89), (2.25, 5.69, -.96), .15)):
        _beam(patch, start, stop, size, .096)
    return _prop("BasilicaTornCampaignFlag", frame.child("Bent flagstaff and spike", BODY_MATERIAL),
                 cloth.child("Torn campaign pennant", OXBLOOD_MATERIAL),
                 patch.child("Stitched split-shield mark", BODY_MATERIAL))


def _redoubt():
    stone, scrap, ember = SolidMesh(), SolidMesh(), SolidMesh()
    _stone(stone, -3.64, .27, 2.49, ((-1.1, 1.18), (.61, 1.16), (1.59, .93),
                    (4.1, .71), (5.84, .58)), lean=(-.33, .56))
    _stone(stone, 3.05, .76, 2.27, ((-.90, 1.20), (.80, 1.08), (2.43, .92),
                    (5.35, .76)), lean=(.27, -.63))
    _hull(stone, ((.10, 4.30, -.65, 1.20), (2.07, 4.92, -.56, 3.54),
                  (4.04, 3.73, -.40, 3.27)))
    for x, y, z, width, height in ((-3.54, 1.42, -1.98, 2.97, 3.62), (3.00, 1.18, -1.92, 2.53, 3.08),
                                   (-.36, .36, -2.54, 4.11, 1.83)):
        _panel(scrap, ((x-width/2, y-1.14, z+.32), (x+width*.46, y-.94, z+.17),
                       (x+width*.55, y+height*.78, z-.18),
                       (x-width*.39, y+height, z-.64)), .32)
    _beam(scrap, (-3.76, 5.39, .42), (.52, 7.04, -.61), .47)
    _beam(scrap, (.52, 7.04, -.61), (4.17, 4.99, .34), .55)
    _beam(scrap, (-4.36, .14, 3.25), (-3.75, 6.04, .18), .33)
    # One tusk is snapped and the opposing cheek is built out of heavier plates.
    _tusk(scrap, (-3.66, 3.78, -3.02), (-5.51, 8.97, -2.80), 1.33)
    _tusk(scrap, (3.47, 3.07, -3.10), (4.37, 6.33, -2.87), 1.69)
    for x, height in ((-2.06, 2.73), (-.98, 3.52), (.28, 2.74), (1.51, 3.11)):
        _tusk(scrap, (x, 1.56, -3.12), (x+.28, height, -3.60), .69)
    for x, z, h in ((-4.07, 1.42, 8.50), (-2.22, 2.06, 7.02), (2.90, 1.18, 7.36), (4.55, 2.33, 8.51)):
        _tusk(scrap, (x, 4.44, z), (x + x*.12, h, z+.55), .51)
    _beam(ember, (-2.56, 3.44, -2.69), (-1.82, 3.36, -2.66), .16, .08)
    return _prop("BasilicaScrapRedoubt", stone.child("Buried redoubt foundation", BODY_MATERIAL),
                 scrap.child("Tusked scrap parapet", BODY_MATERIAL),
                 ember.child("Coal under the parapet", GLOW_MATERIAL))


def basilica_battlefield():
    """Return original props and (key, x, route seconds, y, yaw, scale) placements."""
    models = [_ruins(), _barricade(), _wreck(), _crater(), _banners(), _redoubt()]
    ruins, barricade, wreck, crater, banners, redoubt = [model["key"] for model in models]
    placements = (
        # Ash road and trench launch. Distinct road profiles alternate left and right.
        (wreck, -15.2, 7.7, -.63, -.36, 1.24), (crater, 10.8, 11.1, -.19, .05, 1.10),
        (banners, -11.0, 15.6, -.38, -.20, 1.08), (barricade, 13.2, 17.9, -.67, .21, 1.06),
        (ruins, -13.4, 23.9, -.68, -.62, 1.06), (barricade, -12.4, 28.1, -.74, -.19, 1.05),
        (wreck, 15.9, 31.7, -.84, -1.39, 1.24), (banners, 11.6, 37.9, -.72, 2.88, 1.10),
        (crater, -11.2, 42.1, .09, -.02, .91), (redoubt, -16.9, 45.6, -.72, -.54, 1.22),
        # Ravaged battery and exposed yard before the winch.
        (barricade, 12.6, 52.8, -.48, .20, .96), (ruins, 13.0, 58.4, -.69, -.22, 1.08),
        (banners, -11.0, 65.2, -.52, .28, 1.08), (wreck, -15.8, 68.6, -.63, -1.06, 1.17),
        (crater, 10.2, 73.7, .09, .18, .91), (barricade, 13.6, 77.2, -.61, -.29, 1.15),
        (redoubt, 17.8, 83.4, -.79, -.51, 1.39), (crater, -10.9, 88.5, .08, .53, .89),
        (banners, 12.0, 96.2, -.71, 2.95, 1.15),
        # Broken abbey stone and cloth near the nave entrances.
        (ruins, -12.7, 101.1, -.76, -.30, 1.18), (ruins, 13.3, 107.6, -.77, .52, 1.22),
        (banners, -11.3, 114.0, -.55, -.29, 1.17), (ruins, -12.2, 119.6, -.71, .85, 1.06),
        (barricade, 13.4, 126.3, -.72, -.52, 1.13), (ruins, 13.1, 133.6, -.66, .40, 1.17),
        # Furnace basin and foundry patrols.
        (crater, -11.7, 139.2, .09, -.62, 1.10), (wreck, 17.6, 143.4, -.78, .99, 1.22),
        (banners, -11.6, 151.1, -.62, -.20, 1.17), (barricade, 13.0, 160.1, -.69, -.72, 1.12),
        (redoubt, 18.7, 166.7, -.91, -1.05, 1.35), (barricade, -12.9, 171.3, -.66, .25, 1.07),
        (banners, 11.8, 177.8, -.60, 2.85, 1.14), (ruins, -13.3, 184.7, -.68, -.42, 1.04),
        # Carrier runway and the ruined outer keep.
        (wreck, -17.0, 190.5, -.77, -.38, 1.26), (crater, 10.5, 196.6, .09, -.88, .92),
        (barricade, 13.4, 207.8, -.58, .25, 1.05), (ruins, -13.5, 213.8, -.69, .30, 1.18),
        (banners, 11.9, 221.8, -.62, 2.91, 1.08), (crater, -11.0, 228.0, .08, .65, .98),
        (redoubt, -17.9, 234.1, -.78, -.64, 1.32), (wreck, 16.8, 241.9, -.67, .51, 1.26),
        (barricade, -13.6, 246.1, -.58, -.24, 1.03), (banners, 11.8, 256.1, -.58, 2.92, 1.21),
    )
    return models, placements

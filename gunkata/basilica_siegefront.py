"""Original distant siege machinery for the exposed road to the hangar."""

from math import cos, pi, sin

from .basilica_battlefield import OXBLOOD_MATERIAL, _beam, _panel
from .battlefield import _hull
from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _prop
from .city import SolidMesh
from .grid_finale import _motion, _path

CRAWLER_NAME = 'BasilicaHorizonCrawler'
REDOUBT_NAME = 'BasilicaEmberRedoubt'
CRAWLER_SIGNAL = 'BasilicaSiegeHorizonRumbles'
REDOUBT_SIGNAL = 'BasilicaSiegeFiresRise'
MOTION_MODELS = (CRAWLER_NAME, REDOUBT_NAME)


def _billow(mesh, center, size, phase):
    """Overlap faceted non-emissive masses into a single legible column of soot."""
    x, y, z = center
    sx, sy, sz = size
    rings = []
    for radius, level in ((.37, -.82), (.82, -.53), (1, -.02), (.83, .52), (.39, .78)):
        ring = []
        for i in range(8):
            angle = i * pi / 4
            grain = radius * (1 + .14 * sin(phase + i * 3.78 + level * 2))
            ring.append((x + sx * grain * cos(angle), y + sy * (level + .07 * sin(i * 4.2)),
                         z + sz * grain * sin(angle)))
        rings.append(ring)
    mesh.face(rings[0])
    for bottom, top in zip(rings, rings[1:]):
        for i in range(8):
            j = (i + 1) % 8
            mesh.face((bottom[i], top[i], top[j], bottom[j]))
    mesh.face(rings[-1][::-1])


def _smoke_column(mesh, x, y, z, size, lean):
    layers = ((0, 0, 0, .52), (.38, .69, .14, .89), (1.05, 1.44, .46, 1.07),
              (1.84, 2.13, .72, 1.15), (2.64, 2.67, 1.05, 1.21))
    for i, (side, height, depth, spread) in enumerate(layers):
        center = (x + side * size * lean, y + height * size, z + depth * size)
        _billow(mesh, center, (spread * size, .92 * spread * size, .70 * spread * size),
                i * 1.47 + x)


def _horizon_crawler():
    body, panels, soot, fire = (SolidMesh() for _ in range(4))
    body.loft(((-11.2, 4.18, -.43, 3.12), (-8.84, 5.71, -.54, 4.61),
               (3.29, 6.19, -.41, 6.44), (8.87, 4.7, -.36, 5.07)))
    for side in (-1, 1):
        lane = side * (5.77 if side > 0 else 5.09)
        _hull(body, ((-10.17, .77, -.39, 1.42), (-8.22, 1.65, -.44, 2.61),
                     (6.22, 1.61, -.43, 3.18), (8.67, .86, -.39, 2.08)), center_x=lane)
        for i, z in enumerate((-8.61, -7.09, -5.57, -4.05, -2.53, -1.01, .51, 2.03, 3.55, 5.07, 6.59, 8.11)):
            body.box((lane, .63, z), (3.37 + .14 * (i % 2), 1.51, .38))
        _panel(panels, ((lane - 1.60, 1.18, -9.02), (lane + 1.44, 1.26, -8.76),
                        (lane + 1.55, 3.32, -8.51), (lane - 1.07, 3.65, -8.80)), .37)
        _beam(body, (lane, 3.47, -7.54), (lane * .76, 7.95, -2.86), .92, 1.49)
    # An uneven headframe, broad kiln intake and two sloping galleries break
    # the silhouette into machinery even at the longest viewing distance.
    _hull(body, ((-6.18, 3.87, 3.34, 7.96), (-3.97, 4.91, 3.64, 10.44),
                 (3.87, 4.06, 3.39, 11.62), (6.87, 3.19, 3.62, 8.71)), center_x=-.74)
    _hull(body, ((-2.50, 2.54, 10.39, 15.67), (-.48, 2.67, 10.53, 18.38),
                 (3.86, 2.21, 9.79, 17.03), (5.76, 1.79, 9.86, 16.1)), center_x=-1.41)
    for x, height in ((-3.71, 19.64), (-1.66, 22.33), (1.06, 17.61)):
        body.column(x, 2.53, ((12.13, 1.05), (height - .48, .72),
                              (height - .42, 1.14), (height, 1.04)), 7)
        fire.column(x, 2.53, ((height + .025, .59), (height + .085, .45)), 7)
    _beam(body, (-3.5, 13.3, -1.62), (4.95, 24.33, 1.24), .66, .87)
    _beam(body, (3.58, 6.53, -3.45), (4.95, 24.33, 1.24), .76, 1.03)
    _beam(body, (1.18, 15.56, -1.22), (6.71, 20.65, -.65), .50, .60)
    body.box((3.92, 21.49, -1.19), (3.48, .82, 2.22))
    body.box((6.33, 20.45, -.48), (1.04, 2.20, 1.06))
    for x, y, z, w in ((-3.03, 6.54, -6.22, .98), (-1.65, 6.89, -6.23, .87),
                       (-.18, 7.18, -6.26, .82), (1.42, 7.10, -6.24, .75)):
        body.box((x, y, z + .19), (w + .43, 1.02, .63))
        fire.box((x, y, z - .16), (w, .43, .13))
    _panel(panels, ((-4.84, 6.12, -6.43), (2.81, 6.33, -6.33),
                    (2.41, 7.28, -6.45), (-4.12, 7.52, -6.52)), .16)
    _smoke_column(soot, -1.66, 22.51, 2.86, 2.38, -1)
    _smoke_column(soot, 1.06, 18.03, 2.83, 1.60, -1)
    parts = [body.child('Broken-tread iron war engine and iron headframe', BODY_MATERIAL),
             panels.child('Fire-scarred skirting', OXBLOOD_MATERIAL),
             soot.child('Crawling stack exhaust', BODY_MATERIAL),
             fire.child('Recessed kiln mouths', GLOW_MATERIAL)]
    traverse = _path('T', 'CrawlerTravel', (0, 0, 0), (
        ((3.75, 0, 4.90), 6.55), ((12.25, -.22, 13.26), 13.15),
    ))
    return _prop(CRAWLER_NAME, _motion('CrawlerTravel', CRAWLER_SIGNAL, parts, traverse))


def _support_hauler():
    shell, plates = SolidMesh(), SolidMesh()
    shell.loft(((-3.86, 1.36, -.22, 1.81), (-2.64, 2.43, -.34, 2.41),
                (1.88, 2.38, -.31, 2.53), (3.18, 1.54, -.25, 1.96)))
    _hull(shell, ((-2.55, 1.32, 1.92, 3.19), (-1.4, 1.41, 2.07, 4.91),
                  (1.14, 1.27, 2.19, 4.46)), center_x=.28)
    for side in (-1, 1):
        x = side * 2.24
        shell.box((x, .68, .07), (1.15, 1.7, 5.75))
        for z in (-2.52, -1.53, -.54, .45, 1.44, 2.43):
            shell.box((x, 1.16, z), (1.28, .33, .46))
        _panel(plates, ((x-.69, .35, -2.88), (x+.72, .35, -2.91),
                         (x+.45, 1.58, -2.79), (x-.55, 1.53, -2.76)), .17)
    shell.column(-1.28, 1.33, ((2.21, .28), (4.5, .22), (4.66, .39)), 6)
    return _prop('BasilicaSiegeCoalHauler', shell.child('Small brimstone tender', BODY_MATERIAL),
                 plates.child('Tender skirting', OXBLOOD_MATERIAL))


def _ember_redoubt():
    masonry, soot, backlight = SolidMesh(), SolidMesh(), SolidMesh()
    masonry.loft(((-6.2, 5.30, -.54, 3.21), (-4.17, 6.67, -.62, 4.18),
                  (4.18, 6.69, -.31, 4.93), (7.41, 4.55, -.25, 4.02)))
    for x, zz, height, width in ((-4.63, .76, 14.85, 2.37), (.18, 1.83, 16.67, 1.66),
                                  (3.33, -.16, 11.85, 1.91)):
        masonry.column(x, zz, ((3.66, width * 1.16), (5.84, width * .86),
                        (height - 1.05, width * .60), (height - .88, width * .77),
                        (height, width * .71)), 7)
        _smoke_column(soot, x, height + .27, zz, width * 1.24, 1)
        _beam(masonry, (x+width*.68, 3.37, zz - .2), (x+width*.56, height*.8, zz), .46)
    for x, size in ((-3.32, 1.04), (-.83, 1.05), (1.64, 1.18), (3.82, .88)):
        masonry.box((x, 2.87, -5.70), (size * 1.7, 1.75, .95))
        backlight.box((x, 0, 0), (size, .76, .065))
    breathe = _path('T', 'SootRise', (0, 0, 0), (
        ((.14, .41, .06), 4.80), ((.48, .85, .21), 6.60),
    ))
    rise = _motion('SootRise', REDOUBT_SIGNAL, [soot.child('Dense furnace soot', BODY_MATERIAL)], breathe)
    intensity = _path('S', 'RedoubtEmbers', (.12, .12, .12), (((1, 1, 1), 3.40),))
    # The light is a single gentle reveal. It never flashes or crosses the road.
    embers = _motion('RedoubtEmbers', REDOUBT_SIGNAL, [backlight.child('Shielded bakehouse mouths', GLOW_MATERIAL)],
                     intensity, point=(0, 2.93, -6.19), scale=.12)
    return _prop(REDOUBT_NAME, masonry.child('Smelting battery and chimney redoubt', BODY_MATERIAL),
                 rise, embers)


def basilica_siegefront():
    """Return models, ordinary battlefield placements, and distant siege cues."""
    models = (_horizon_crawler(), _support_hauler(), _ember_redoubt())
    placements = (
        (CRAWLER_NAME, -33.6, 183.7, -1.95, -.31, 1.08),
        ('BasilicaSiegeCoalHauler', -20.1, 171.88, -1.34, -.46, 1.02),
        ('BasilicaSiegeCoalHauler', -27.7, 180.45, -1.65, -.28, 1.04),
        ('BasilicaSiegeCoalHauler', 26.7, 173.9, -1.66, .92, 1.08),
        ('BasilicaSiegeCoalHauler', 21.82, 196.8, -1.50, .79, 1.08),
        (REDOUBT_NAME, 32.5, 205.7, -2.41, .34, 1.07),
    )
    events = ((160.435, CRAWLER_SIGNAL), (187.254, REDOUBT_SIGNAL))
    return models, placements, events

"""Ringfall take 6: the look (the owner after take 5: "enviroments visuals took a serious downgrade ... the outdoor
area at the end doesnt look like one ... the cave area really doesnt"). The old level's props (halo_relics,
halo_allies, halo_raiders), placed where no enemy stands or runs and where no sight line to an enemy passes, so the
chart and every sight line stay as they were:

- the shore: cliffs behind the dunes, pines and sea rocks, a builders' tower on the skyline;
- the landing zone and the avenue: builders' towers and beam emitters out past the walls, pines and boulders;
- the shaft: the bridge's hanging decks either side (as the old shaft had);
- the snow, the pylon field, under the walker and the run: far ridges of cliff and ice, towers and beam emitters on
  the skyline inside the draw depth, boulders, drifts and pines in the middle distance, a trodden track on the snow.
"""
from . import halo_places as L, halo_relics as R, halo_allies as U, halo_raiders as A


def _grass_shore(node, p):
    """take 9: sixteen metres of the shore as GRASS (the sand and white foam read as snow in the headset): green turf to the
    wet line, a narrow strip of sand and the sea beyond, dark tufts and a worn earth path."""
    SEA = L.SEA
    node.shape(p.green).box((1.0, -.03, 0), (24.5, .1, 16.0))
    node.shape(p.bone).box((SEA + 1.2, .0, 0), (1.4, .05, 16.0))                       # a strip of sand at the water
    node.shape(p.navy).box((SEA - 19, -.05, 0), (38.0, .1, 16.0))
    for index, (x, z, long) in enumerate(((-12.2, -5, 5.5), (-14.5, 2, 7.0), (-17.5, -3, 6.0), (-21, 5, 8.0), (-12.8, 6.5, 3.0))):
        node.shape(p.blue).box((x, .03, z), (.22, .03, long))                          # light on the swell, no white foam
    for x, z, w, l in ((-4.6, -3, 1.6, 2.2), (5.2, 2, 1.8, 2.6), (-6.4, 5, 1.2, 1.8), (7.4, -5, 1.4, 1.6), (-2.2, 6.5, 1.0, 1.4)):
        node.shape(p.black).box((x, .02, z), (w, .06, l), taper=(.7, .7))              # dark tufts and scorch
    for x, z in ((-2.9, -6), (2.6, -1), (-2.7, 4.5), (3.0, 7)):                        # the path: flat stones in the turf
        node.shape(p.steel).box((x, .03, z), (.8, .05, 1.3), taper=(.8, .8))


def _grass_meadow(node, p):
    """take 9: the canyon floor as grass first: the pale path is a narrow worn track (it was 5 m of pale stone)."""
    node.shape(p.green).box((0, -.03, 0), (25.0, .1, 16.0))
    node.shape(p.steel).box((0, .0, 0), (2.6, .06, 16.0))
    for x, z, w, l in ((-3.4, -5, 1.1, 2.6), (3.6, 1, .9, 3.2), (-3.2, 5.5, 1.3, 2.2), (6.8, -3, 1.6, 1.6), (-7.4, 2.5, 1.4, 2.0)):
        node.shape(p.black).box((x, .0, z), (w, .07, l), taper=(.7, .7))
    for side in (-1, 1):
        node.shape(p.steel).box((side * 10.6, .1, 0), (2.4, .3, 16.0), taper=(.6, 1))


def grey_spire(builder):
    """take 9: the builders' towers in the facility's grey (white plating turns white under the headset's pulse): the same
    model with its white paint swapped for the gunmetal."""
    def fill(node, p, *args, **more):
        import copy
        q = copy.copy(p)
        q.white, q.pale = p.steel, p.steel
        return builder(node, q, *args, **more)
    return fill

DRAW = 46.0        # nothing is placed where it could only be seen past the draw depth


def _clear(w, sights, x, z, half, tall, radius):
    box = ((x - half, x + half), (0.0, tall), (z - half, z + half))
    return w.free(x, z, radius) and L._blocks(sights, box) == 0


def _on_a_run(x, z, reach):
    """True when (x, z) lies within `reach` of the straight path of any enemy who runs to his spot."""
    from .halo_ringfall import DATA
    for e in DATA['enemies']:
        if e['arrival'] not in ('run', 'guard', 'rider'):
            continue
        (sx, sz), (ex, ez) = e['start'], (e['x'], e['z'])
        dx, dz = ex - sx, ez - sz
        n = dx * dx + dz * dz
        t = 0.0 if n < 1e-9 else max(0.0, min(1.0, ((x - sx) * dx + (z - sz) * dz) / n))
        if ((x - sx - t * dx) ** 2 + (z - sz - t * dz) ** 2) ** .5 < reach:
            return True
    return False


def _put(w, sights, name, x, z, half, tall, yaw=0.0, radius=1.6, scale=1.0, y=0.0, overhead=False):
    if overhead:
        # The crossbar and the two feet are checked separately, so an empty
        # lane below a 9 m crossbar is not mistaken for a solid wall.
        bar = ((x - 7.0, x + 7.0), (9.3, 10.1), (z - .7, z + .7))
        feet = all(_clear(w, sights, x + side * 6.5, z, .5, 9.4, 1.0) for side in (-1, 1))
        clear = feet and not L._blocks(sights, bar)
    else:
        clear = _clear(w, sights, x, z, half * scale, tall * scale + y, radius)
    if clear and _on_a_run(x, z, half * scale + .6):
        clear = False           # take 6 (real build): nothing stands across a runner's path (check_paths)
    if clear:
        w.put(name, x, z, y, yaw, scale)
        return True
    return False


def _crystal(node, p):
    # Faceted prongs stay within the clearance box passed to _put.
    for x, z, height, width in ((0, 0, 4.2, 1.1), (-.55, .15, 2.8, .65), (.5, .2, 3.2, .65)):
        node.shape(p.cov).box((x, height / 2, z), (width, height, width), taper=(.08, .08))
        node.shape(p.glow).box((x, height * .55, z - width * .51), (width * .22, height * .65, .035), taper=(.15, 1))


def _pink_pillar(node, p):
    node.shape(p.cov).box((0, 2.8, 0), (1.1, 5.6, 1.1), taper=(.65, .65))
    node.shape(p.glow).box((0, 2.8, -.57), (.55, 4.6, .06))
    node.shape(p.hot).box((0, 5.75, 0), (1.4, .35, 1.4), taper=(.5, .5))


def _snow_track(node, p):
    L._snow_ground(node, p)
    for x in (-1.3, 1.3):
        node.shape(p.black).box((x, .055, 0), (1.25, .06, 16.0))



def _outpost(node, p):
    """A low, layered roadside station, with the light facing the player."""
    node.shape(p.black).box((0, 1.1, 0), (3.4, 2.2, 2.8))
    node.shape(p.steel).box((0, 2.4, 0), (3.8, .45, 3.1), taper=(.85, .85))
    node.shape(p.bone).box((0, 1.4, -1.42), (2.6, .9, .04))
    node.shape(p.blue).box((0, 2.16, -1.46), (3.1, .09, .04))
    node.shape(p.blue).box((0, .38, -1.46), (2.8, .07, .04))
    node.shape(p.steel).box((.7, 3.0, .3), (1.2, .8, 1.2))


def _shards(node, p):
    for x, z, height in ((0, 0, 3.8), (-.8, .3, 2.3), (.8, .4, 2.8)):
        node.shape(p.gold).box((x, height / 2, z), (.65, height, .75), taper=(.05, .12))
        node.shape(p.amber).box((x, height * .45, z - .39), (.12, height * .65, .025))


def _wall_detail(node, p):
    # Thin wall-facing panels; placed beyond the lane and checked against sight lines.
    node.shape(p.black).box((0, 2.0, 0), (.08, 2.8, 3.0))
    node.shape(p.navy).box((-.05, 2.0, 0), (.04, 2.2, 2.3))       # take 14: dark blue, not bone (the facility went white)
    for y in (.65, 3.35):
        node.shape(p.blue).box((-.08, y, 0), (.04, .07, 3.0))


def _gantry(node, p):
    # Entire crosspiece is above 9 m; its supports are outside the travelled lane.
    node.shape(p.steel).box((0, 9.7, 0), (14.0, .7, 1.2))
    node.shape(p.blue).box((0, 9.32, -.62), (13.5, .07, .05))
    for x in (-6.5, 6.5):
        node.shape(p.black).box((x, 5.0, 0), (.5, 9.4, .8))


def _shaft_tiers(node, p):
    # Narrow wall-side galleries, broken into short stretches between piers.
    for y in (3.8, 6.8, 9.8, 12.8):
        node.shape(p.steel).box((0, y, 0), (1.0, .45, 5.0))
        node.shape(p.blue).box((-.52, y - .1, 0), (.05, .1, 4.7))
    node.shape(p.navy).box((0, 7.8, 0), (.7, 11.0, .35))           # take 14: dark blue, not bone


def _catwalk(node, p):
    node.shape(p.steel).box((0, 6.2, 0), (2.0, .45, 5.0))
    node.shape(p.blue).box((-.95, 6.42, 0), (.08, .08, 4.8))
    node.shape(p.black).box((.7, 3.2, 0), (.3, 6.0, .35))


def _corridor_rib(node, p):
    node.shape(p.steel).box((0, 3.4, 0), (.45, 6.8, .65))
    node.shape(p.blue).box((-.24, 3.6, 0), (.04, 5.2, .12))


def _slender_pillar(node, p):
    node.shape(p.black).box((0, 3.8, 0), (.45, 7.6, .45), taper=(.65, .65))
    node.shape(p.blue).box((0, 4.0, -.24), (.1, 6.4, .04))


def _ridge_light(node, p):
    node.shape(p.steel).box((0, 5.2, 0), (3.0, 10.4, 2.2), taper=(.6, .8))
    node.shape(p.amber).box((0, 10.4, -.15), (2.4, .18, 1.8))
    node.shape(p.blue).box((0, 6.4, -1.12), (.12, 5.0, .05))


def _landmark(node, p):
    for y, width in ((2.0, 3.0), (5.3, 2.3), (8.1, 1.5)):
        node.shape(p.green).box((0, y, 0), (width, 2.7, 1.8), taper=(.65, .8))
        node.shape(p.black).box((0, y + 1.37, 0), (width * 1.1, .22, 2.0))
        node.shape(p.glow).box((0, y, -.92), (.16, 1.9, .05))
    node.shape(p.gold).box((0, 10.0, 0), (.8, 1.2, .8), taper=(.1, .1))


def _pad(node, p):
    # Flat nested discs sit on the control room walkway and do not obstruct it.
    for y, radius, material in ((.09, 3.1, p.black), (.105, 2.85, p.blue),
                                (.12, 2.5, p.steel), (.135, 1.95, p.amber),
                                (.15, 1.65, p.steel), (.165, .55, p.blue)):
        node.shape(material).lathe((0, y, 0), (0, y + .012, 0), ((0, radius), (1, radius)), sides=24)

def _window_bay(node, p):
    # A shallow inset and angled ribs on the existing wall face.
    from gunkata.modelkit import euler
    node.shape(p.black).box((0, 2.5, 0), (.045, 2.3, 2.5))
    for z in (-1.35, 1.35):
        node.shape(p.steel).box((0, 0, 0), (.13, 3.6, .22),
                                rot=euler(z=8), at=(-.12, 2.5, z))
        node.shape(p.blue).box((-.2, 2.5, z), (.04, 2.8, .055))
    for y in (.18, 1.25, 3.75):
        node.shape(p.blue).box((-.12, y, 0), (.05, .07, 2.9))


def _upper_platform(node, p):
    node.shape(p.steel).box((0, 0, 0), (3.4, .4, 3.2))
    node.shape(p.black).box((0, -.24, 0), (2.8, .1, 2.7))
    node.shape(p.blue).box((0, -.22, -1.61), (3.2, .09, .04))
    node.shape(p.blue).box((-1.71, -.22, 0), (.04, .09, 3.0))


def _cross_span(node, p):
    node.shape(p.steel).box((0, 0, 0), (16, .8, 3.0))
    node.shape(p.black).box((0, -.48, 0), (12, .2, 2.6))
    node.shape(p.blue).box((0, -.43, -1.51), (15, .12, .05))
    for x in (-6, 0, 6):
        node.shape(p.bone).box((x, -.57, 0), (.3, .2, 2.8))


def _overhead(w, sights, name, x, z, halfx, halfz, bottom, top):
    """Check the elevated volume, leaving the lane below it open."""
    box = ((x - halfx, x + halfx), (bottom, top), (z - halfz, z + halfz))
    if not L._blocks(sights, box):
        w.put(name, x, z, y=(bottom + top) / 2)


def _grey_tier_deck(node, p):
    """take 14: the shaft's hanging decks (halo_places._tier_deck) without their white tops."""
    from .halo_ringfall_dress import _repaint
    _repaint(p, {'white': p.steel, 'pale': p.blue}, L._tier_deck, node, p)


def _grey_hall_floor(node, p):
    """take 14: the hall's floor (halo_places._hall_floor) without its white plates either side of the track (white in
    the headset from 131 s): gunmetal plates, the seams across in the saturated blue."""
    from .halo_ringfall_dress import _repaint
    _repaint(p, {'white': p.steel, 'pale': p.blue}, L._hall_floor, node, p)


def _brown_cliff(node, p, variant=0):
    from .halo_ringfall_dress import _repaint
    _repaint(p, {'bone': p.rock}, R.cliff, node, p, variant)


def _brown_boulder(node, p, variant=0):
    from .halo_ringfall_dress import _repaint
    _repaint(p, {'bone': p.rock}, R.boulder, node, p, variant)


def dress(G, w):
    from .halo_ringfall import Z, EXIT_GATE
    sights = L._sights(w.chart)
    cliffs = [w.model(f'RingCliff{v}', R.cliff, v) for v in range(3)]
    # release, item 1: the shore's, the pass's and the spans' cliffs in brown rock (the land's colour, the act's main),
    # not pale bone ("light tan, white ... like light beach sand")
    brown = [w.model(f'RingCliffBrown{v}', _brown_cliff, v) for v in range(3)]
    crags = [w.model(f'RingIceCrag{v}', R.ice_crag, v) for v in range(2)]
    rocks = [w.model(f'RingBoulder{v}', R.boulder, v) for v in range(3)]
    drifts = [w.model(f'RingSnowDrift{v}', R.snow_drift, v) for v in range(2)]
    pine, spire = w.model('RingPine8', R.pine, 8.0), w.model('RingSpire', grey_spire(R.spire))
    emitter, sea_rock = w.model('RingBeamEmitter', R.beam_emitter), w.model('RingSeaRock', R.sea_rock)

    # The shore (z 0-83): cliffs behind the dunes on the right, sea rocks on the left, pines between, a tower far off.
    for index, z in enumerate(range(6, 80, 11)):
        _put(w, sights, brown[index % 3], 19.0 + index % 2 * 2.0, z, 4.0, 10.5, 180, radius=3.0)
        _put(w, sights, sea_rock, -16.0 - index % 3, z + 4, 2.0, 3.0, 40 * index, radius=2.0)
        _put(w, sights, pine, 11.5 + index % 3 * 1.2, z + 6, 1.4, 8.0, 31 * index)
    _put(w, sights, spire, -26.0, 70.0, 2.5, 11.0, 60, radius=3.0, scale=1.8)

    # The pass and the spans: the old canyon's faceted cliffs stand behind the walls' top, their faces 4 m out (every
    # man on a wall top or a span is within 2.5 m of the lane: no sight line reaches them), a broken skyline of pale
    # stone in beds above the slabs.
    for index, z in enumerate(range(96, 146, 8)):       # from 96: the wreck-E runners come out of the mouth's bays
        for side in (-1, 1):
            w.side(brown[(index + (side > 0)) % 3], side, 4.8 + (index % 2) * .6, z + 4.0)

    # One saturated, outline-readable piece each: the invaders' pink crystal barricades, giant, off every sight line,
    # in the landing zone and the avenue; their comm tower on the shore.
    crystal = w.model('RingCrystalGiant', _crystal)
    placed = 0
    for x, z in ((-6.0, 179.0), (-8.0, 208.0), (-13.0, 160.0), (12.5, 176.0), (-12.0, 198.0), (13.0, 210.0), (-16.0, 168.0), (16.0, 186.0),
                 (-16.5, 204.0), (17.0, 158.0)):
        placed += _put(w, sights, crystal, x, z, .9, 4.2, 30 if x < 0 else 210, radius=2.5, scale=2.4)
    pillar = w.model('RingPinkPillar', _pink_pillar)
    for x, z in ((11.5, 177.0), (-10.5, 207.0), (-9.0, 172.0), (9.0, 205.0)):
        _put(w, sights, pillar, x, z, .8, 6.0, radius=2.0)
    w.crystals_placed = placed
    comm = w.model('RingCommSpire', R.__dict__.get('comm_spire') or __import__('gunkata.levels.halo_raiders', fromlist=['x']).comm_spire)
    _put(w, sights, comm, 8.5, 52.0, 1.5, 9.0, 200, radius=2.0)

    # The landing zone and the avenue (z 150-215): towers and emitters out past the walls, pines and boulders.
    for index, z in enumerate(range(152, 214, 10)):
        side = -1 if index % 2 == 0 else 1
        _put(w, sights, spire, side * 17.0, z + 3, 2.5, 11.0, 55 if side < 0 else 125, radius=3.0, scale=1.3)
        _put(w, sights, emitter, -side * 13.5, z + 6, 1.4, 10.0, 0, radius=2.0)
        _put(w, sights, pine, side * 11.0, z + 8, 1.4, 8.0, 31 * index)
        _put(w, sights, rocks[index % 3], -side * 9.5, z + 1, 1.5, 2.0, 55 * index)

    # The shaft: the bridge's hanging decks either side, clear of the piers (as the old shaft had them).
    deck = w.model('RingTierDeck', _grey_tier_deck)
    for index, z in enumerate(range(254, 340, 8)):
        side = -1 if index % 2 == 0 else 1
        _put(w, sights, deck, side * (10.4 + (index % 3) * .5), z + 2.0, 2.5, 3.0, 90 * (index % 2),
             y=(-3.5, 1.5, -1.5, 2.5)[index % 4], radius=3.0)

    # Shaft tiers stay outside the piers and are checked as individual pieces.
    tiers = w.model('RingShaftTiers3', _shaft_tiers)
    for z in range(255, 344, 7):
        for side in (-1, 1):
            _put(w, sights, tiers, side * 12.7, z, 2.6, 13.2,
                 yaw=0 if side > 0 else 180, radius=1.0)
    catwalk = w.model('RingHallCatwalk3', _catwalk)
    for z in range(358, 410, 8):
        for side in (-1, 1):
            _put(w, sights, catwalk, side * 7.5, z, 2.6, 6.6,
                 yaw=0 if side > 0 else 180, radius=1.5)
    rib = w.model('RingCorridorRib3', _corridor_rib)
    for z in range(224, 247, 4):
        for side in (-1, 1):
            _put(w, sights, rib, side * 5.8, z, .4, 6.9, radius=.6)
    pillar3 = w.model('RingSlenderPillar3', _slender_pillar)
    _put(w, sights, pillar3, .8, 245, .3, 7.7, radius=.5)
    for x, z in ((-9, 435), (9, 438), (-10, 442), (10, 443)):
        _put(w, sights, pillar3, x, z, .3, 7.7, radius=.7, scale=1.6)
    ridge = w.model('RingRidgeLight3', _ridge_light)
    for z in range(468, int(Z(165)), 19):
        for side in (-1, 1):
            _put(w, sights, ridge, side * 19, z, 1.6, 10.6, radius=2.5)
    landmark = w.model('RingSegmentedLandmark3', _landmark)
    for x, z in ((-9, Z(159)), (9, Z(162))):
        _put(w, sights, landmark, x, z, 1.7, 11, radius=2.5)

    # Layered architecture along the route. Every freestanding prop goes through
    # _put, which checks both the enemy spaces and the chart's sight lines.
    station = w.model('RingRoadOutpost', _outpost)
    detail = w.model('RingWallPanel', _wall_detail)
    gantry = w.model('RingHighGantry', _gantry)
    shards = w.model('RingGoldShards', _shards)
    wreck = w.model('RingRoadWreck', U.wreck, 0)
    bike = w.model('RingRoadBike', A.hover_bike)
    for index, z in enumerate(range(18, int(Z(165)), 13)):
        side = -1 if index % 2 else 1
        if z < 83 or 150 < z < 215 or z > EXIT_GATE:
            _put(w, sights, station, side * 11.0, z, 2.0, 3.5, radius=3.0)
            _put(w, sights, wreck if index % 2 else bike, -side * 12.5, z + 5, 3.0, 4.5, yaw=35, radius=3.5)
        if 255 < z < 340 or 350 < z < 410:
            for s in (-1, 1):
                _put(w, sights, detail, s * (8.5 if z < 340 else 5.3), z, 1.6, 3.5,
                     yaw=0 if s > 0 else 180, radius=2.0)
        if z > EXIT_GATE:
            _put(w, sights, shards, side * 9.0, z + 8, 1.8, 4.0, radius=2.5)
        if (150 < z < 215 and index % 2 == 0) or (z > EXIT_GATE and index % 3 == 0):
            _put(w, sights, gantry, 0, z, 7.0, 10.2, radius=7.0, overhead=True)
    # A large, segmented beacon at the end, away from the enemy lanes.
    for x, z in ((-10.0, Z(157)), (10.0, Z(161))):
        _put(w, sights, comm, x, z, 1.6, 7.2, radius=3.0, scale=2.0)
    pad = w.model('RingControlPad', _pad)
    w.put(pad, 0, 430.6)

    # The outdoor end (z 447 on): ridges far out, towers and beam emitters on the skyline, rock and drifts nearer.
    z0, z1 = EXIT_GATE + 4.0, Z(165)
    for index, z in enumerate(range(int(z0), int(z1), 14)):
        for side in (-1, 1):
            far = 30.0 + (index + (side > 0)) % 3 * 3.0
            _put(w, sights, crags[index % 2] if z < Z(149) else cliffs[index % 3], side * far, z + side * 3,
                 5.0, 12.0, 90 if side < 0 else 270, radius=4.0, scale=1.6)
        side = -1 if index % 2 == 0 else 1
        if index % 2 == 0:
            _put(w, sights, spire, side * 24.0, z + 7, 2.5, 11.0, 55 if side < 0 else 125, radius=3.0, scale=1.7)
        else:
            _put(w, sights, emitter, side * 22.0, z + 7, 1.4, 10.0, 0, radius=2.0, scale=1.6)
        _put(w, sights, pine, -side * (13.0 + index % 3), z + 4, 1.4, 8.0, 31 * index)
        _put(w, sights, rocks[index % 3], side * (10.0 + index % 2 * 2), z + 10, 1.5, 2.0, 55 * index)
        _put(w, sights, drifts[index % 2], -side * 9.0, z + 11, 2.0, 1.5, 85 + 10 * index, radius=1.6)
    # The ground in two tones with a path, as the old level laid it (16 m pieces along the lane): sand and the sea on
    # the shore, turf with a pale path through the pass, the spans, the landing zone and the avenue, snow with a track
    # of bare rock and ruts from the exit gate to the run. Beyond them the land takes the palette's colour.
    beach, meadow = w.model('RingBeachGround', _grass_shore), w.model('RingMeadowGround', _grass_meadow)
    snow = w.model('RingSnowGround', _snow_track)
    for z in range(8, 84, 16):
        w.put(beach, 0, z)
    for z in range(91, 216, 16):
        w.put(meadow, 0, z)
    # Floors of the builders' plates with channels of light, as the old vault and hall had: the corridor and the hall.
    from .halo_ringfall import Z as _Z
    vault, hall = w.model('RingVaultFloor', L._vault_floor), w.model('RingHallFloor', _grey_hall_floor)
    for z in range(int(_Z(53)) + 4, int(_Z(61)) - 3, 8):
        w.put(vault, 0, z)
    from . import halo_ringfall_slice as SLICE_T, halo_ringfall_take12 as TK
    for z in range(int(_Z(85)) + 5, int(_Z(101)) - 3, 8):
        if any(a - 4.5 < z < b + 4.5 for a, b in SLICE_T.voids() + TK.voids()):
            continue                      # Halo slice T: the hall's floor opens on the pit there
        w.put(hall, 0, z)
    z = EXIT_GATE + 9.0
    while z < Z(165) - 8:
        w.put(snow, 0, z)
        z += 16.0

    # Round four: window bays leave openings and sight lines clear.
    bay = w.model('RingWindowBay4', _window_bay)
    for z in range(224, 247, 3):
        for side in (-1, 1):
            x = side * 1.24
            box = ((min(side * .95, side * 1.32), max(side * .95, side * 1.32)),
                   (0, 4.4), (z - 1.5, z + 1.5))
            if w.free(x, z, 1.5) and not L._blocks(sights, box) and not _on_a_run(x, z, 1.0):    # take 10: runs
                w.put(bay, x, z, yaw=0 if side > 0 else 180)

    platform = w.model('RingUpperPlatform4', _upper_platform)
    for i, z in enumerate(range(356, 411, 6)):
        for side in (-1, 1):
            _overhead(w, sights, platform, side * (2.9 + (i % 2) * .8), z,
                      1.75, 1.65, 7.1 - .3 * (i % 2), 7.6 - .3 * (i % 2))

    cross = w.model('RingCrossSpan4', _cross_span)
    for z, height in ((99, 12.5), (109.1, 10.55), (319, 13), (330, 14),
                      (464, 11), (480, 11.5), (496, 11)):
        _overhead(w, sights, cross, 0, z, 8.1, 1.6, height, height + .8)

    from .halo_ringfall_look2 import dress_more
    # release, item 1: the shore's cliffs and sea-side rocks here (the only place dress_more puts them) are brown
    brown_rocks = [w.model(f'RingBoulderBrown{v}', _brown_boulder, v) for v in range(3)]
    models = {**{f'cliff{i}': name for i, name in enumerate(brown)},
              **{f'rock{i}': name for i, name in enumerate(brown_rocks)},
              'spire': spire, 'emitter': emitter, 'crystal': crystal,
              'outpost': station, 'shards': shards, 'deck': deck}

    def put_more(name, x, z, half, tall, **kwargs):
        return _put(w, sights, models[name], x, z, half, tall, **kwargs)
    dress_more(w, sights, put_more, models)

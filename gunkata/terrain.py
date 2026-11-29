"""Original route surfaces and district skylines for the three song-length scenes."""
from math import ceil, floor, sin

from .blocking import ROAD_Y
from .export import VERSION, WORLD_UNITS_PER_SECOND

SLICE = 16
# Width of the open street, height of the bank and height of the distant district.
# Gates, reservoirs and plazas open space around the close-up prop landmarks.
DISTRICTS = {
    "derezzed": ((9, .45, 12), (8, .85, 24), (13, -.95, 7), (8, .55, 31)),
    "genesis": ((11, .35, 10), (8, 1.1, 24), (14, -.8, 8), (9, .80, 30)),
    "emperor": ((7, .8, 10), (6.4, 1.6, 15), (11, .4, 5), (7.5, 1.1, 19)),
}


def _mesh(identifier):
    return {"id": identifier, "verts": [], "meshSizes": [0, 0], "tris": []}


def _face(mesh, vertices, origin):
    """Serialize a convex polygon in local coordinates, preserving its winding."""
    first = len(mesh["verts"])
    for point in vertices:
        mesh["verts"].append(",".join(f"{v - o:.5g}" for v, o in zip(point, origin)))
    for i in range(1, len(vertices) - 1):
        mesh["tris"].extend((first, first + i, first + i + 1))
    mesh["meshSizes"][1] = len(mesh["tris"])


def _profile(track, slice_id, district):
    width, height, _ = district
    profile = []
    for side in (-1, 1):
        variation = sin(slice_id * .71 + side)
        bank = height + variation * .15
        if track == "emperor":
            # The player travels on the trench floor. The lower shoulders give a view
            # over the berm toward the vehicles; earthworks break up its outer face.
            half = [(0, ROAD_Y), (width, ROAD_Y), (width + 1.3, bank),
                    (width + 2.1, bank - .10), (width + 4, ROAD_Y - .65),
                    (28, ROAD_Y - 1.6), (47.5, -2.8)]
        else:
            half = [(0, ROAD_Y), (width, ROAD_Y), (width + .60, bank),
                    (width + 2.8, bank), (width + 4, ROAD_Y - .23),
                    (29, ROAD_Y - .23), (47.5, ROAD_Y - 1.0)]
        if side == -1:
            profile.extend((-x, y) for x, y in reversed(half))
        else:
            profile.extend(half[1:])
    return profile


def _tower(mesh, z, left, right, bottom, top, near, far, taper=0, skew=0):
    """A stepped or battered solid rising from the far side of the district."""
    base = [(left, bottom, near), (left, bottom, far),
            (right, bottom, far), (right, bottom, near)]
    cap = [(x + skew + (taper if x == left else -taper), top,
            depth + (taper if depth == near else -taper)) for x, _, depth in base]
    origin = (0, 0, z)
    _face(mesh, cap, origin)
    for i in range(4):
        j = (i + 1) % 4
        _face(mesh, (base[i], base[j], cap[j], cap[i]), origin)


def _backdrop(mesh, z, index, district, track):
    _, _, height = district
    for side in (-1, 1):
        # Each block has an articulated roofline at a second depth behind the hero props.
        k = (index * 7 + side * 3) % 11
        near = z + 1.1 + k % 3
        far = z + 13.9 + .4 * (k % 2)
        x = side * (33 + k % 5)
        half = 2.8 + .45 * (k % 4)
        roof = height * (.50 + .11 * k)
        if track == "emperor":
            # Broken walls and bastion shells on opposing ridges.
            _tower(mesh, z, x - half, x + half, -3, roof * .55, near, far, .9)
            _tower(mesh, z, x - half + 1, x + half - .9, roof * .55, roof * .83,
                   near + 1.8, far - 1.9, .55, side * .35)
            if k % 3 == 0:
                _tower(mesh, z, x - 1.4, x + 1.4, roof * .83, roof + 3,
                       near + 3.3, far - 3.2, .9)
        else:
            # Office blocks and podium rooftops for the circuit; stepped civic
            # buildings and tapered crowns along the monumental avenue.
            taper = .25 if track == "derezzed" else .85
            _tower(mesh, z, x - half, x + half, -1.55, roof * .72, near, far, taper)
            _tower(mesh, z, x - half + 1, x + half - 1, roof * .72, roof,
                   near + 1.4, far - 1.5, taper, side * .30)
            if k % 3 != 0:
                outer = side * (44 + k % 2)
                _tower(mesh, z, outer - 2.6, outer + 2.6, -1.55,
                       roof + 4 + k % 4, z + .6, z + 9, taper)


# Cut the roof at musical entrances so the player actually crosses the threshold.
PASSAGES = {
    "derezzed": ((13.17, 24.17), (63.17, 76.17)),
    "genesis": ((12.54, 28.95), (87.92, 107.41), (160.24, 178.70)),
    "emperor": ((21.67, 34.47), (104.85, 117.65), (181.25, 189.25)),
}


def _passage(mesh, z, track):
    for start, end in PASSAGES[track]:
        near = max(z, start * WORLD_UNITS_PER_SECOND)
        far = min(z + SLICE, end * WORLD_UNITS_PER_SECOND)
        if far <= near:
            continue
        # A solid inverted U has a broad underside at height, flared shoulders
        # and a thickness readable against the sky at its entrance and exit.
        if track == "emperor":
            contour = [(-14, -.55), (-11, -.55), (-11, 7.5), (-4, 9.4),
                       (4, 9.4), (11, 7.5), (11, -.55), (14, -.55),
                       (14, 9.3), (5, 11.1), (-5, 11.1), (-14, 9.3)]
        else:
            height = 10.5 if track == "genesis" else 8.5
            contour = [(-15, -.55), (-13.2, -.55), (-13.2, height - 3.5),
                       (-7, height), (7, height), (13.2, height - 3.5),
                       (13.2, -.55), (15, -.55), (15, height - 2.2),
                       (7.5, height + 1.5), (-7.5, height + 1.5), (-15, height - 2.2)]
        origin = (0, 0, z)

        def shell_section(first_z, last_z, *, rib):
            # Leave large, genuinely open bays below the roof. The road, skyline
            # and storefronts are visible between the supports from both eyes.
            outside = list(contour)
            if not rib:
                # Trim each supporting leg to a short high fascia.
                for foot, upper in ((0, 11), (1, 2), (6, 5), (7, 8)):
                    x, _ = outside[foot]
                    outside[foot] = (x, contour[upper][1] - .8)
            pairs = [(0, 1), (11, 2), (10, 3), (9, 4), (8, 5), (7, 6)]
            for i, point in enumerate(outside):
                other = outside[(i + 1) % len(outside)]
                if point[1] == other[1] == ROAD_Y:
                    continue
                _face(mesh, ((*point, first_z), (*other, first_z),
                             (*other, last_z), (*point, last_z)), origin)
            for (a, b), (c, d) in zip(pairs, pairs[1:]):
                if first_z == start * WORLD_UNITS_PER_SECOND:
                    _face(mesh, tuple((*outside[j], first_z) for j in (a, c, d, b)), origin)
                if last_z == end * WORLD_UNITS_PER_SECOND:
                    _face(mesh, tuple((*outside[j], last_z) for j in (a, b, d, c)), origin)
            if rib:
                # Reveal the sides of the columns at transitions into window bays.
                for a, b, c, d in ((0, 1, 2, 11), (6, 7, 8, 5)):
                    cross = (outside[a], outside[b], (outside[c][0], outside[c][1] - .8),
                             (outside[d][0], outside[d][1] - .8))
                    if first_z != start * WORLD_UNITS_PER_SECOND:
                        _face(mesh, tuple((*v, first_z) for v in reversed(cross)), origin)
                    if last_z != end * WORLD_UNITS_PER_SECOND:
                        _face(mesh, tuple((*v, last_z) for v in cross), origin)

        # Bays are continuous across slice boundaries. Track first/last faces by
        # world position so adjacent slices meet without duplicate depth surfaces.
        for cell in range(floor(near / 8), ceil(far / 8)):
            for left, right, rib in ((0, 1.6, True), (1.6, 8, False)):
                z0, z1 = max(near, cell * 8 + left), min(far, cell * 8 + right)
                if z1 > z0:
                    shell_section(z0, z1, rib=rib)


def _circuit_deck(index, plan):
    # The launch concourse narrows into a raised raceway. Beyond the two bike
    # lanes, the cutaway exposes a much lower, faceted data trench.
    time = index * SLICE / WORLD_UNITS_PER_SECOND
    broken = 51 <= time <= plan["phases"][-1]["start"]
    width = 12.2 if broken else 15.7
    depth = -7.0 if broken else -2.2
    half = [(0, ROAD_Y), (width, ROAD_Y), (width + .8, ROAD_Y - .5),
            (width + 1.5, depth), (25, depth), (29, -1.0), (48, -1.0)]
    return [(-x, y) for x, y in reversed(half)] + half[1:]


def street_geometry(plan, track, *, themed=False):
    """Encode visible meshes per 16-unit slice and solid ground below the play area."""
    if track not in DISTRICTS:
        raise ValueError(f"street_geometry: no DISTRICTS entry for {track}. Add one (half width of the road, bank "
                         "height, skyline height) per phase: `districts` in the level's Level, or DISTRICTS in "
                         "gunkata/terrain.py.")
    districts = DISTRICTS[track]
    cuts = [phase["start"] for phase in plan["phases"]]
    if len(districts) < len(cuts):
        raise ValueError(f"street_geometry: DISTRICTS[{track!r}] has {len(districts)} entries and the level has "
                         f"{len(cuts)} phases. It needs one (half width, bank height, skyline height) per phase, "
                         "in order.")

    def district_at(index):
        # Smooth terrain joins across musical changes over one 16-unit cell.
        time = index * SLICE / WORLD_UNITS_PER_SECOND
        act = sum(time >= start for start in cuts[1:])
        return districts[act]

    # The end of a street is visible well before the last cue. Carry the road
    # to the far landmark so there is a horizon throughout the musical outro.
    last = ceil((plan["duration"] * WORLD_UNITS_PER_SECOND + 36) / SLICE)
    slices, chunks = [], []
    for index in range(-1, last + 1):
        z = index * SLICE
        near = _profile(track, index, district_at(index))
        far = _profile(track, index + 1, district_at(index + 1))
        if themed and track == "genesis":
            near = far = [(-48, ROAD_Y), (0, ROAD_Y), (48, ROAD_Y)]
        elif themed and track == "derezzed":
            near, far = _circuit_deck(index, plan), _circuit_deck(index + 1, plan)
        mesh = _mesh(index)
        for i in range(len(near) - 1):
            _face(mesh, ((*near[i], z), (*far[i], z + SLICE),
                         (*far[i + 1], z + SLICE), (*near[i + 1], z)), (0, 0, z))
        if not themed:
            _backdrop(mesh, z, index, district_at(index), track)
            _passage(mesh, z, track)
        elif track == "genesis" and z >= plan["phases"][-1]["start"] * WORLD_UNITS_PER_SECOND:
            _backdrop(mesh, z, index, district_at(index), track)
        elif track == "derezzed":
            for side in (-1, 1):
                station = (index + 2 * side) % 5
                if station in (0, 1, 3):
                    # Widely spaced server vanes leave genuine sky between silhouettes.
                    axis = side * (36 + station)
                    roof = (11, 21, 0, 28)[station]
                    _tower(mesh, z, axis - 3, axis + 3, -1.55, roof, z + 2, z + 13.5, .8, side * 2)
                    _tower(mesh, z, axis - 1, axis + 2.3, roof, roof + 4.2, z + 4, z + 10, .5, side)

        slices.append(mesh)
        # A level-ground collider spans the central six units on either side.
        # Shoulders and buildings beyond the play area are visual geometry.
        for cy in range(-3, 3):
            for cx in range(-3, 3):
                chunk = _mesh(f"{cx},{cy},{index}")
                if cy == floor(ROAD_Y / SLICE) and cx in (-1, 0):
                    low, high = (-6, 0) if cx == -1 else (0, 6)
                    _face(chunk, ((low, ROAD_Y, z), (low, ROAD_Y, z + SLICE),
                                  (high, ROAD_Y, z + SLICE), (high, ROAD_Y, z)),
                          (cx * SLICE, cy * SLICE, z))
                chunks.append(chunk)
    return {"version": VERSION, "chunkData": chunks, "chunkSlices": slices}

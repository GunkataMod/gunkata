"""halo_ringfall_look2.py — extra set dressing per reviewer notes."""

import random

RNG = random.Random(11)


def _try(put, name, x, z, half, tall, yaw=0.0, radius=1.6, scale=1.0, y=0.0):
    for dx in (0.0, 1.5, -1.5, 3.0, -3.0, 4.5, -4.5):
        if put(name, x + dx, z, half, tall, yaw=yaw, radius=radius, scale=scale, y=y):
            return True
    return False


def dress_more(w, sights, put, models):
    """Add reviewer-requested dressing: shore cliffs/spires, landing-zone
    crystals, snow outposts+shards, pylon-field outposts/towers, high spans."""

    RNG.seed(11)  # Repeatable when several levels are built in one process.
    # ---- shore (z 0..83): cliffs right, sea rocks/spires left ----
    z = 4.0
    while z < 83.0:
        z += 9.0 + RNG.uniform(-2.0, 2.0)
        # right-side cliffs facing the lane
        cx = RNG.uniform(9.0, 16.0)
        if abs(cx) < 20:
            _try(put, "cliff%d" % RNG.randint(0, 2), cx, z, 4.0, 10.0,
                 yaw=180.0 + RNG.uniform(-15.0, 15.0), radius=4.0)
        else:
            w.put("cliff%d" % RNG.randint(0, 2), cx, z, yaw=180.0)
        # left-side sea rocks and spires
        sx = RNG.uniform(-18.0, -10.0)
        if RNG.random() < 0.5:
            name = "spire"
            half, tall = 1.5, 11.0
        else:
            name = "rock%d" % RNG.randint(0, 2)
            half, tall = 1.0, 2.0
        if abs(sx) < 20:
            _try(put, name, sx, z + RNG.uniform(-3.0, 3.0), half, tall,
                 yaw=RNG.uniform(0.0, 360.0), scale=RNG.uniform(1.0, 1.6))
        else:
            w.put(name, sx, z, yaw=RNG.uniform(0.0, 360.0))

    # ---- landing zone (z 150..182): big pink crystals flanking ----
    for z in range(150, 183, 6):
        for side in (-1.0, 1.0):
            x = side * RNG.uniform(7.0, 12.0)
            _try(put, "crystal", x, z + RNG.uniform(-2.0, 2.0), 2.0, 8.0,
                 yaw=RNG.uniform(0.0, 360.0),
                 scale=RNG.uniform(2.5, 3.0), radius=4.0)

    # ---- snow (z 447..500): outposts in rows + shards between ----
    for z in range(447, 501, 12):
        for side in (-1.0, 1.0):
            x = side * RNG.uniform(8.0, 12.0)
            _try(put, "outpost", x, z, 2.0, 3.0,
                 yaw=RNG.uniform(0.0, 360.0), radius=2.2)
        # shards between rows, both sides
        for side in (-1.0, 1.0):
            x = side * RNG.uniform(8.0, 13.0)
            _try(put, "shards", x, z + 6.0, 1.5, 3.0,
                 yaw=RNG.uniform(0.0, 360.0), scale=RNG.uniform(1.0, 1.4))

    # ---- pylon field (z 500..612): outposts + spires/emitters on verges ----
    for z in range(500, 613, 10):
        for side in (-1.0, 1.0):
            x = side * RNG.uniform(7.0, 11.0)
            if RNG.random() < 0.5:
                name = "spire" if RNG.random() < 0.6 else "emitter"
            else:
                name = "outpost"
            _try(put, name, x, z + RNG.uniform(-2.0, 2.0), 2.0, 11.0,
                 yaw=RNG.uniform(0.0, 360.0), radius=2.0)

    # ---- spans (z 116..150): high cross-canyon decks ----
    for z in range(116, 151, 10):
        for side in (-1.0, 1.0):
            x = side * RNG.uniform(3.0, 8.0)
            y = RNG.uniform(11.0, 14.0)
            if abs(x) < 20:
                _try(put, "deck", x, z, 2.5, 0.6,
                     yaw=RNG.uniform(70.0, 110.0), y=y)
            else:
                w.put("deck", x, z, y=y, yaw=90.0)

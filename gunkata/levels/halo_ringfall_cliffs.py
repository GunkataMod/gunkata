# halo_ringfall_cliffs.py
# Faceted cliff relief for the canyon pass walls.
# Deterministic, seeded; nothing protrudes inside |x| < 1.25,
# nothing above y=4 inside |x| < 2.6, keeps z-clearance from enemies.

import math
import random


def faceted_faces(G, enemies, Z):
    """Add faceted pale-stone relief to both canyon walls: bone beds with
    thin dark strata, tilted slabs, steel-capped ledges, and a broken
    skyline of tapered crags. Deterministic via random.Random(7)."""
    rng = random.Random(7)

    Z0, Z1 = 96.0, 148.0

    # Enemy z positions that need clearance (all three placements).
    ez = []
    for place in ('pass', 'spans', 'shore'):
        for e in enemies(place):
            if abs(e['x']) < 3.2:
                ez.append(e['z'])

    def zok(z, half):
        """True if a piece centred at z with half-length `half` is clear."""
        return all(abs(z - e) >= 1.2 + half for e in ez)

    def segs(lo, hi, maxlen):
        """Split [lo,hi] avoiding enemy z windows, then into <= maxlen runs."""
        cuts = [lo]
        for e in ez:
            cuts.append(e - 2.8)   # 1.2 clearance + 1.6 max piece half
            cuts.append(e + 2.8)
        cuts.append(hi)
        cuts = sorted(c for c in cuts if lo <= c <= hi)
        out = []
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 0.3:
                continue
            n = max(1, int(math.ceil((b - a) / maxlen)))
            L = (b - a) / n
            for i in range(n):
                out.append((a + i * L, a + (i + 1) * L))
        return out

    def panel(mat, xa, xb, y0, y1, z0, z1):
        G.panel(mat,
                (min(xa, xb), max(xa, xb),
                 min(y0, y1), max(y0, y1),
                 min(z0, z1), max(z0, z1)))

    # ------------------------------------------------------------------
    # Face beds, y 0..4: bands of bone ~1.3 m tall with thin black strata.
    # Flush with the wall face at 1.2; never inside the lane.
    # ------------------------------------------------------------------
    ybands = []
    y = 0.0
    while y < 3.8:
        ytop = min(y + 1.3, 4.0)
        if ytop - y >= 0.3:
            ybands.append((y, ytop))
        y = ytop

    for side in (-1, 1):
        s = side
        for (ya, yb) in ybands:
            for (a, b) in segs(Z0, Z1, 6.0):
                half = (b - a) * 0.5
                zc = (a + b) * 0.5
                if not zok(zc, half):
                    continue
                # Main bone bed slab.
                panel('bone', s * (1.20 if a < 116 else 1.30), s * (1.25 if a < 116 else 1.72), ya, yb - 0.15, a, b)
                # Dark stratum at the top of the bed.
                panel('black', s * (1.20 if a < 116 else 1.28), s * (1.25 if a < 116 else 1.75), yb - 0.15, yb, a, b)

    # ------------------------------------------------------------------
    # Tilted slabs and steel-capped ledges on the face, y 0..4,
    # alternating z spacing 1.5-3.0 m, tilts 5-12 degrees.
    # ------------------------------------------------------------------
    for side in (-1, 1):
        s = side
        i = 0
        z = Z0 + 1.0
        while z < Z1 - 0.5:
            step = 1.5 + 1.5 * (i % 2)
            half = step * 0.45
            ya, yb = ybands[i % len(ybands)]
            if zok(z, half):
                tx = rng.uniform(5.0, 12.0)
                tz = rng.uniform(-3.0, 3.0)
                yaw = rng.uniform(-4.0, 4.0)
                G.shape('bone',
                        (s * 1.80, (ya + yb) * 0.5, z),
                        (0.45, yb - ya, step * 0.85),
                        yaw=yaw, taper=(1.0, 1.0),
                        tilt=(tx, tz))
                # Every other column: a protruding ledge with a steel top.
                if i % 2 == 0 and zok(z, step * 0.35):
                    G.shape('bone',
                            (s * 2.05, yb - 0.12, z),
                            (0.70, 0.22, step * 0.70),
                            yaw=0.0, taper=(1.0, 1.0),
                            tilt=(rng.uniform(-2.0, 2.0), 0.0))
                    panel('steel',
                          s * 1.72, s * 2.40,
                          yb, yb + 0.06,
                          z - step * 0.35, z + step * 0.35)
            z += step
            i += 1

    # ------------------------------------------------------------------
    # Broken skyline: tapered, tilted crags above y=4, x in 2.6..9,
    # heights 4.5-11.5 m, z spacing ~2-3.2 m.
    # ------------------------------------------------------------------
    z = Z0 + 1.2
    while z < Z1 - 0.8:
        step = rng.uniform(2.0, 3.2)
        half = step * 0.55
        if zok(z, half + 0.3):
            for side in (-1, 1):
                s = side
                tall = rng.random() < 0.28
                H = rng.uniform(8.0, 11.5) if tall else rng.uniform(4.5, 7.5)
                sx = rng.uniform(2.5, 4.2)
                cx = s * max(2.6 + sx * 0.5 + 0.1,
                             min(9.0 - sx * 0.5 - 0.1,
                                 rng.uniform(3.5, 7.0)))
                sz = step * rng.uniform(0.85, 1.0)
                G.shape('bone',
                        (cx, 4.0 + H * 0.5, z),
                        (sx, H, sz),
                        yaw=rng.uniform(-8.0, 8.0),
                        taper=(rng.uniform(0.5, 0.9),
                               rng.uniform(0.6, 1.0)),
                        tilt=(rng.uniform(-6.0, 6.0),
                              rng.uniform(-6.0, 6.0)))
                # Occasional dark stratum crag for silhouette variety.
                if rng.random() < 0.3:
                    G.shape('black',
                            (cx, 4.0 + H * 0.22, z),
                            (sx * 1.05, H * 0.18, sz * 1.02),
                            yaw=rng.uniform(-6.0, 6.0),
                            taper=(1.0, 1.0),
                            tilt=(0.0, 0.0))
        z += step

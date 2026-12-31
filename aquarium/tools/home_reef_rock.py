"""home-reef: a piece of live rock as a solid and a skin: the anemones' own rocks and the island round them.

From the film (pale, young rock: cream, craggy, standing in ribs and knobs with deep holes between, an ochre and olive film where it is old and
low) and photographs 1, 2, 4 and 8 of the set sheet (Commons: Kerinin DSCF0287, Live Rock, Oolite dunes; Dieter Karner, Reef Aquarium).

    from aquarium.tools import home_reef_rock as K
    rock = K.Rock(centre, radii, seed=2, sockets=[...], step=.003)      # an ellipsoid of the layout made into rock: nothing moves
    rock.points, rock.faces, rock.colours (linear), rock.open           # `open` 0..1: how much of the light all round reaches a point
    rock.skin()                                                         # for aquarium/tools/scene_film.py

The rock is a solid, not a skin pushed in and out: the distance to its surface (`_solid`, metres, negative inside) is the layout's ellipsoid
with its space bent, ribs and knobs laid on, and round hollows of three sizes taken out of it, so that it has overhangs, holes that go in
and arches. Its surface is then drawn off a grid (`_net`: one point in each cell that the surface crosses). The colour is a number a point,
at the grid's step (3 mm is 7 pixels on the TV at the glass): cream, darkened by how closed in the point is, which the solid itself tells.
What is finer than the step is the engine's own tiled rock map, laid on by place.

A `socket` is where an anemone has its foot: the rock rises to meet the column, and is hollowed to the shape of the disc's underside.
"""
from __future__ import annotations

import numpy as np
from numba import njit

_srgb = lambda *c: np.where(np.array(c) / 255 <= .04045, np.array(c) / 255 / 12.92, ((np.array(c) / 255 + .055) / 1.055) ** 2.4)
CREAM, OCHRE, OLIVE, DARK, PLUM = _srgb(204, 182, 136), _srgb(158, 118, 68), _srgb(112, 106, 56), _srgb(52, 38, 25), _srgb(138, 72, 98)
BROWN, TURF, CHALK = _srgb(122, 92, 58), _srgb(78, 88, 44), _srgb(240, 230, 204)          # old low stone; the short green algae on it; the bare points of the crests


@njit(cache=True)
def _nearest(q, seed):
    """Distance from each point to the nearest of one random point a unit cell (noise.worley's first number, 50 times faster)."""
    out = np.empty(len(q))
    for i in range(len(q)):
        x, y, z = q[i]
        a, b, c = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        best = 9.0
        for u in range(a - 1, a + 2):
            for v in range(b - 1, b + 2):
                for w in range(c - 1, c + 2):
                    h = (u * 73856093) ^ (v * 19349663) ^ (w * 83492791) ^ (seed * 26544357)
                    s = 0.0
                    for k, p in ((u, x), (v, y), (w, z)):
                        h = (h * 1103515245 + 12345) & 0x7fffffff
                        e = k + .05 + .9 * ((h >> 8) & 0xffff) / 65536.0 - p
                        s += e * e
                    if s < best:
                        best = s
        out[i] = np.sqrt(best)
    return out


def _ellipsoid(P, c, r):
    q = P - c
    a, b = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / (r * r), axis=-1)
    return a * (a - 1) / np.maximum(b, 1e-9)


def _smax(a, b, k):
    """The greater of two, the crease between them rounded over `k` metres."""
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def _solid(P, centre, radii, seed, sockets, plain):
    """Metres from the rock's surface at points P: negative inside. `plain` is the bent ellipsoid's distance there, already worked out."""
    from aquarium.tools import noise as N
    rng = np.random.default_rng(seed)
    q = P * [1.0, .72, 1.0] + rng.uniform(-50, 50, 3)                      # taller than wide: the film's ribs stand upright
    lobe = N.fbm(q / .105, 3, seed)
    wander = N.fbm3(q / .034, 2, seed + 20)                                # nothing in it is round: every place is led astray first
    qa = q + .016 * wander
    rib = 1 - np.abs(N.fbm(qa / .055, 2, seed + 1)) * 2.8                  # ribs with sharp crests
    small = 1 - np.abs(N.fbm(qa / .020, 2, seed + 6)) * 2.6
    knob = .55 - _nearest(qa / .034, seed + 30)                            # and knobs the size of a thumb's end
    grit = 1 - np.abs(N.fbm(qa / .0085, 2, seed + 8)) * 2.6                # and a crust, sharp at every size down to the grid's own
    worn = N.smoothstep(-.25, .35, N.fbm(q / .06, 2, seed + 12))           # the crust is thick in places and worn in others
    fine = 1 - np.abs(N.fbm(q / .0052, 2, seed + 2)) * 2.6                 # its own finest edges, a few millimetres
    rise = .024 * lobe + .012 * rib + .0060 * small + .007 * knob + (.0024 + .0030 * worn) * grit + (.0012 + .0020 * worn) * fine
    near = np.full(len(P), 9.0)                                            # how far from an anemone's foot, disc radii
    d = plain + .009 - rise                                                # drawn in a little, so that what stands out still keeps near the layout's own ellipsoid
    for at, disc, Q in sockets:                                            # a shoulder of the same stone under the column, up to the disc's edge
        rel = (P - np.asarray(at, float)) @ Q
        foot = (np.linalg.norm((rel - np.array([0, -.75 * disc, 0])) / [1.0, .62, 1.0], axis=-1) - 1.62 * disc) * .75
        d = -_smax(-d, -(foot + .006 - 1.15 * rise), .010)
        near = np.minimum(near, np.linalg.norm(rel, axis=-1) / disc)
    cuts = np.full(len(P), -1.0)                                           # above the disc's underside: what the sockets take off (positive there)
    for at, disc, Q in sockets:                                            # nothing of the rock above the disc's underside
        from aquarium.service.world import home_reef_crown as HC
        rel = (P - np.asarray(at, float)) @ Q
        rad, phi = np.hypot(rel[..., 0], rel[..., 2]) / disc, np.arctan2(rel[..., 2], rel[..., 0])
        # mend (run 5): the stone's own small relief (lobes excepted) both ways, everywhere: under the disc sunk 24 mm so that nothing reaches its
        # underside, beyond it standing as it would. The cut had kept a plane with dents only (the lobes keep `rise` above the dents' mark over
        # a whole crown): a smooth pale seat
        small_rise = rise - .024 * lobe
        under = 1 - N.smoothstep(1.0, 1.3, rad)                           # round 3: under the disc 24 mm down and the relief whole (it was clamped flat at 10)
        cut = rel[..., 1] - (HC._level(np.minimum(rad, 1.0), phi, disc)[..., 1] - (.15 - .06 * np.clip(rad, 0, 1)) * disc - .30 * disc * np.clip(rad - 1.05, 0, None)
                             - .024 * under + np.clip(small_rise - .002, -.02, .010 + .014 * under))
        cuts = np.maximum(cuts, np.where(rad < 1.75, cut, -1.0))
    ref = np.maximum(plain, cuts)                                          # the surface as it will be: the hollows are carved near it, cut or not
    for size, share, deep in ((.060, .25, .55), (.028, .27, .6), (.013, .29, .6), (.0068, .33, .6)):          # hollows, big to small, ragged, never round
        far = _nearest((q + .55 * size * N.fbm3(q / (size * .8), 2, seed + 21)) / (size * np.array([1.0, 1.25, 1.0])), seed + 3 + int(size * 1e4))
        far = far + .42 * N.fbm(q / (size * .42), 2, seed + 9 + int(size * 1e4))
        patch = N.fbm(q / (size * 3.0), 2, seed + 7 + int(size * 1e4))     # not everywhere: in some places crowded, in others none
        ball = (share + .30 * patch - .05 - far) * size                    # positive inside the hollow
        ball = ball - .7 * np.maximum(-ref - .4 * deep * size, 0) - .5 * size * N.smoothstep(.75, .55, near)        # narrowing as it goes in; none where the column stands (mend: was out to 1.24 disc radii, then .9, a smooth seat)
        d = _smax(d, ball, size * .03)
    d = _smax(d, cuts, .004)
    return d


def _net(V, lo, step):
    """The surface where V crosses 0, off a grid: one point in every cell it crosses, a square across every grid edge that it crosses."""
    n = V.shape
    inside = V < 0
    a, w = np.zeros(tuple(k - 1 for k in n) + (3,), np.float32), np.zeros(tuple(k - 1 for k in n), np.float32)
    quads = []
    for ax in range(3):
        lower, upper = [slice(None)] * 3, [slice(None)] * 3
        lower[ax], upper[ax] = slice(None, -1), slice(1, None)
        A, B = V[tuple(lower)], V[tuple(upper)]
        at = np.argwhere(inside[tuple(lower)] != inside[tuple(upper)])
        t = A[tuple(at.T)] / (A[tuple(at.T)] - B[tuple(at.T)])
        p = at.astype(np.float32)
        p[:, ax] += t
        u, v = [(1, 2), (2, 0), (0, 1)][ax]
        ring = []
        for du, dv in ((0, 0), (-1, 0), (-1, -1), (0, -1)):                # the four cells round that edge
            c = at.copy()
            c[:, u] += du
            c[:, v] += dv
            ok = ((c >= 0) & (c < np.array(n) - 1)).all(1)
            np.add.at(a, tuple(c[ok].T), p[ok])
            np.add.at(w, tuple(c[ok].T), 1)
            ring.append(np.where(ok, np.ravel_multi_index(np.maximum(np.minimum(c, np.array(n) - 2), 0).T, w.shape), -1))
        ring = np.stack(ring, 1)
        flip = A[tuple(at.T)] >= 0
        ring[flip] = ring[flip][:, ::-1]
        quads.append(ring[(ring >= 0).all(1)])
    quads = np.concatenate(quads)
    used = np.flatnonzero(w.ravel() > 0)
    index = np.full(w.size, -1)
    index[used] = np.arange(len(used))
    pts = a.reshape(-1, 3)[used] / w.ravel()[used, None] * step + lo
    q = index[quads]
    return pts.astype(np.float64), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def _build(centre, radii, seed, sockets, step):
    from scipy.ndimage import map_coordinates
    from aquarium.tools import noise as N
    centre, radii = np.asarray(centre, float), np.asarray(radii, float)
    out = .055
    lo, hi = centre - radii - out, centre + radii + out
    axes = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
    shape = tuple(len(a) for a in axes)
    V = np.empty(shape, np.float32)
    for i, x in enumerate(axes[0]):                                        # a slice at a time: little memory
        Y, Z = np.meshgrid(axes[1], axes[2], indexing="ij")
        P = np.stack([np.full_like(Y, x), Y, Z], -1)
        plain = _ellipsoid(P, centre, radii)
        band = (plain > -.075) & (plain < .075)
        s = np.where(plain < 0, -.05, .05)
        if band.any():
            p = P[band]
            bent = p + .045 * N.fbm3(p / .15, 2, seed + 40)
            s[band] = _solid(p, centre, radii, seed, sockets, _ellipsoid(bent, centre, radii))
        V[i] = s
    pts, faces = _net(V, lo, step)
    # the crumbs that the hollows cut loose: keep the one big piece
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]]])
    _, tag = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(pts),) * 2), directed=False)
    big = np.bincount(tag).argmax()
    keep = np.flatnonzero(tag == big)
    new = np.full(len(pts), -1)
    new[keep] = np.arange(len(keep))
    faces = new[faces[tag[faces[:, 0]] == big]]
    pts = pts[keep]
    look = lambda Q: map_coordinates(V, ((Q - lo) / step).T, order=1, mode="nearest")
    g = np.stack([look(pts + np.eye(3)[k] * step) - look(pts - np.eye(3)[k] * step) for k in range(3)], 1)
    n = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    # how open it lies: how far the solid leaves room, a little way out and further out, and toward the light
    room = lambda far, way: np.clip(look(pts + way * far) / far, 0, 1)
    up = np.array([0.0, 1.0, 0.0])
    sky = .5 * n + up * .87
    open_ = np.clip(.22 + .30 * room(.006, n) + .28 * room(.018, n) + .30 * np.minimum(room(.030, sky), 1), 0, 1)
    # The film's rock is cream only where the light falls on it and it is young, high up; lower down it is ochre and brown, with an olive and
    # green film, and speckled everywhere: no two neighbouring centimetres alike.
    age = np.clip(.42 - .62 * (pts[:, 1] - centre[1]) / radii[1] + .75 * N.fbm(pts / .085, 3, seed + 55) - .20 * n[:, 1], 0, 1)
    speck, blot = N.fbm(pts / .0042, 2, seed + 50), N.fbm(pts / .013, 2, seed + 56)
    c = CREAM + (OCHRE - CREAM) * N.smoothstep(.15, .60, age + .30 * blot)[:, None]
    c = c + (BROWN - c) * (.85 * N.smoothstep(.50, .95, age + .35 * blot))[:, None]
    crest = N.smoothstep(.78, .98, open_) * N.smoothstep(.1, .5, speck + .35)
    c = c + (CHALK - c) * (.34 * crest * (1 - .7 * age))[:, None]
    c = c * (1 + .55 * speck + .22 * blot)[:, None]
    film = N.smoothstep(.0, .5, N.fbm(pts / .070, 3, seed + 52) + .12 * n[:, 1] - .02)            # the film of old low rock: ochre, olive in its thickest
    c = c + (OCHRE - c) * (.45 * film)[:, None]
    green = N.smoothstep(-.05, .35, N.fbm(pts / .035, 3, seed + 53) + .25 * blot + .25 * (age - .5))
    c = c + (OLIVE - c) * (.62 * green)[:, None]
    c = c + (TURF - c) * (.60 * N.smoothstep(.30, .60, N.fbm(pts / .026, 3, seed + 57) + .30 * age + .15 * n[:, 1]))[:, None]
    crust = N.smoothstep(.22, .34, N.fbm(pts / .045, 3, seed + 54) - .25 * n[:, 1])               # a little plum crust on the shaded sides
    c = c + (PLUM - c) * (.55 * crust * (1 + .5 * speck))[:, None]
    shut = np.clip((.72 - open_) / .5, 0, 1)
    c = c + (DARK - c) * (.88 * shut)[:, None]
    for at, disc, Q in sockets:                                            # the crown's own shade: patchy, and light (mend: was 0.62 even out to 1.45 radii, a grey disc; the engine casts its own)
        far = np.linalg.norm(pts - np.asarray(at, float), axis=1) / disc
        c = c + (DARK - c) * (.30 * N.smoothstep(1.20, .85, far + .25 * blot))[:, None]
    return {"points": pts, "faces": faces.astype(np.int64), "colours": np.clip(c, 0, 1), "open": open_, "normals": n}


class Rock:
    def __init__(self, centre, radii, seed=2, sockets=(), step=.003):
        """`sockets`: (the middle of an anemone's disc, the disc's radius, home_reef_crown.frame of its tilt) each."""
        import hashlib
        from aquarium.service.world import home_reef_crown as HC
        from aquarium.tools import scene_film as F
        self.centre, self.radii, self.seed = np.asarray(centre, float), np.asarray(radii, float), seed
        what = hashlib.sha1(repr((self.centre.round(5).tolist(), self.radii.round(5).tolist(), seed, step,
                                  [(np.round(a, 5).tolist(), d, np.round(Q, 5).tolist()) for a, d, Q in sockets])).encode()).hexdigest()[:10]
        self.__dict__.update(F.kept(f"home_reef_rock_{what}", lambda: _build(centre, radii, seed, sockets, step), __file__, HC.__file__))

    def skin(self):
        from aquarium.tools import scene_film as F
        return F.Plain(self.points, self.faces, self.colours * (.35 + .65 * self.open[:, None]))      # that drawing casts no shadows

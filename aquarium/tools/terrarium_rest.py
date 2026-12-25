"""The rest of the terrarium's set as shapes: every branch, root and stump but the log, the rocks, the wet back wall, the moss (24 Dec 2026, stage "shapes").

All of it stands where the scene's file has it (aquarium/scene/terrarium.json, tanks[k].solids): the animals walk on, lie on and swim round those same
capsules and rocks, so a surface here strays from them by a few millimetres and no more.

    limbs(screen), rocks(screen), wall(screen), moss(screen) -> {"points", "faces", "uv", "maps"[, "tile"]}     "tile": the map repeats (uv runs past 1)
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import map_coordinates

from aquarium.tools import scene_glb as G
from aquarium.tools import terrarium_sketch as S
from aquarium.tools.terrarium_draw import mix, noise, ramp
from aquarium.tools.terrarium_turtle import quads
from aquarium.tools.terrarium_wood import enclosure, scan

TILE = .42                                               # metres a copy of the bark's and of the stone's map


@functools.lru_cache(1)
def bark(n=1024):
    """Dark wet bark for the thin limbs: the weathered-wood scan darkened, with shreds and lenticels; it repeats both ways."""
    rng = np.random.default_rng(61)
    c, d = scan("rough_wood", 12)
    k = len(c) // n
    c, d = c[:n * k].reshape(n, k, -1, k, 3).mean((1, 3))[:, :n], d[:n * k].reshape(n, k, -1, k).mean((1, 3))[:, :n]
    W = (True, True)
    f = {s: noise((n, n), (s * 2.6, s), rng, W) for s in (5, 16, 60, 200)}
    plate = ramp(-.2, .5, f[16] + .5 * f[60])
    c = c * np.array([.34, .285, .235]) * (1 + .12 * f[60] + .12 * f[200])[..., None]
    c = mix(c, np.array([.030, .021, .015]) * (1 + .2 * f[5])[..., None], .55 * plate)
    c = mix(c, np.array([.030, .048, .014]), .55 * ramp(.2, 1.4, f[200] + .4 * f[16]))                           # algae
    c = mix(c, np.array([.11, .12, .09]), .30 * ramp(1.1, 1.9, f[60] + .5 * f[5]))                       # lichen
    return {"color": np.clip(c, 0, 1), "relief": .7 * d + .0014 * plate + .0004 * f[5], "rough": np.clip(.50 - .12 * plate + .04 * f[16], .25, .9)}


@functools.lru_cache(1)
def stone(n=1024):
    rng = np.random.default_rng(62)
    W = (True, True)
    f = {s: noise((n, n), s, rng, W) for s in (3, 8, 26, 80, 260)}
    c = mix(np.array([.150, .138, .118]), np.array([.072, .064, .054]), ramp(-1.2, 1.3, .8 * f[80] + .6 * f[26]))
    c = mix(c, np.array([.175, .130, .080]), .4 * ramp(.3, 1.6, f[260] + .5 * f[26]))
    c = c * (1 + .12 * f[8] + .10 * f[3])[..., None]
    crack = np.exp(-(f[80] / .045) ** 2) * ramp(-.2, .8, f[260])
    c = c * (1 - .6 * crack)[..., None]
    c = mix(c, np.array([.055, .075, .022]), .55 * ramp(.5, 1.6, f[80] * .5 + f[260] * .9 + .3 * f[8]))        # green film
    return {"color": np.clip(c, 0, 1), "relief": .0011 * f[26] + .0004 * f[8] + .0002 * f[3] - .0022 * crack, "rough": np.clip(.60 + .05 * f[26], .3, .9)}


def _join(parts, maps, tile=True):
    n0 = np.cumsum([0] + [len(p) for p, _, _ in parts])
    return {"points": np.concatenate([p for p, _, _ in parts]), "faces": np.concatenate([f + n for (_, f, _), n in zip(parts, n0)]), "uv": np.concatenate([u for _, _, u in parts]), "maps": maps, "tile": tile}


def _outward(p, f):
    c = p.mean(0)
    a, b, d = (p[f[:, i]] - c for i in range(3))
    return f if np.einsum("ij,ij->i", a, np.cross(b, d)).sum() > 0 else f[:, ::-1]


@functools.lru_cache(1)
def limbs(screen=0):
    room = enclosure(screen)
    solids = [(s, q["name"]) for s, q in zip(room.solids(False), room.tank["solids"]) if s["k"] == "cap"]
    solids = solids[6:] if screen == 0 else solids      # south's first six are the log's own (terrarium_wood)
    parts = []
    for i, (s, name) in enumerate(solids):
        rng = np.random.default_rng(500 + 40 * screen + i)
        a, b, r = s["a"], s["b"], float(s["r"])
        long = float(np.linalg.norm(b - a))
        t = (b - a) / long
        x = np.cross((0, 1.0, 0) if abs(t[1]) < .9 else (0, 0, 1.0), t)
        x /= np.linalg.norm(x)
        y = np.cross(t, x)
        nu = max(int(2 * np.pi * r / .0075), 14)
        nv = max(int((long + 1.4 * r) / .008), 20)
        big, fine = noise((nv, nu + 1), (.09 / .008, 5), rng, (False, True)), noise((nv, nu + 1), (3, 3), rng, (False, True))
        big[:, -1], fine[:, -1] = big[:, 0], fine[:, 0]
        v = np.linspace(-.7 * r, long + .7 * r, nv)
        core, tip = np.clip(v, 0, long), np.clip(np.abs(v - np.clip(v, 0, long)) / r, 0, 1)
        th = np.linspace(0, 2 * np.pi, nu + 1)
        rr = r * np.sqrt(1 - .92 * tip ** 2)[:, None] + np.clip(.0035 * big + .0014 * fine, -.006, .006) * min(1, r / .035) * (1 - tip[:, None] ** 2)
        way = .30 * min(r, .035) * np.sin(np.pi * core / long)
        mid = a + core[:, None] * t + (v - core)[:, None] * t + (x * (way * np.sin(5.1 * core / long + i))[:, None] + y * (way * np.cos(3.7 * core / long + 2 * i))[:, None])
        p = mid[:, None] + rr[..., None] * (np.cos(th)[None, :, None] * x + np.sin(th)[None, :, None] * y)
        if tip.max() > 0:                               # a broken end
            p += (np.where(v > long, 1, -1)[:, None] * tip[:, None] ** 3 * np.clip(.006 * fine + .004 * big, -.010, .010) * min(1, r / .05))[..., None] * t
        p[..., 0] = np.clip(p[..., 0], -S.HALF_W + .003, S.HALF_W - .003)
        p[..., 2] = np.clip(p[..., 2], -room.depth + .003, -.003)
        turns = max(round(2 * np.pi * r / TILE * 1.4), 1)
        uv = np.stack([np.repeat((th / (2 * np.pi) * turns)[None], nv, 0) + .37 * i, np.repeat((v / TILE)[:, None], nu + 1, 1) + .21 * i], -1)
        p = p.reshape(-1, 3)
        parts.append((p, _outward(p, quads(nv, nu + 1)), uv.reshape(-1, 2)))
        for k in (0, nv - 1):                            # closed ends
            c = p[k * (nu + 1):(k + 1) * (nu + 1)]
            m = c[:-1].mean(0)[None]
            j = np.arange(nu)
            q = np.concatenate([c, m])
            f = np.stack([j, j + 1, np.full(nu, nu + 1)], 1)
            parts.append((q, f if k == 0 else f[:, ::-1], np.concatenate([.5 + .1 * np.stack([np.cos(th), np.sin(th)], 1), [[.5, .5]]])))
    return _join(parts, bark())


@functools.lru_cache(1)
def rocks(screen=0):
    room = enclosure(screen)
    parts = []
    for i, s in enumerate(q for q in room.solids(False) if q["k"] == "ell"):
        rng = np.random.default_rng(560 + 40 * screen + i)
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 97), np.linspace(0, np.pi, 61))
        ball = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], -1)
        q = 0
        for size, much in ((1.6, .5), (3.2, .32), (7, .16), (15, .08)):
            k = rng.normal(0, size, (5, 3))
            q = q + much * np.sin(ball @ k.T + rng.uniform(0, 6, 5)).sum(-1) / 2.2
        plane = rng.normal(0, 1, (7, 3))
        plane /= np.linalg.norm(plane, axis=1, keepdims=True)
        cut = np.minimum(1, (rng.uniform(.93, 1.0, 7) / np.maximum(ball @ plane.T, .05)).min(-1))     # a few faces where it split: stone, not dough
        r = s["r"]
        thick = np.clip(.0060 * q / r.min(), -.10, .10)
        p = (ball * (cut * (1 + thick))[..., None] * r) @ s["rot"].T + s["c"]
        p[..., 0] = np.clip(p[..., 0], -S.HALF_W + .003, S.HALF_W - .003)
        p[..., 2] = np.clip(p[..., 2], -room.depth + .003, -.003)
        uv = np.stack([a / (2 * np.pi) * max(round(2 * np.pi * r.mean() / TILE), 1) + .31 * i, b / np.pi * np.pi * r.mean() / TILE + .17 * i], -1)
        p = p.reshape(-1, 3)
        parts.append((p, _outward(p, quads(61, 97)), uv.reshape(-1, 2)))
    return _join(parts, stone())


# ---------------------------------------------------------------------------------------------------------------- the walls

FOOT, TOP = -.46, .98                                    # metres from the waterline: from the bed to above what a standing eye sees of the back


def _long(screen):
    return 2 * S.HALF_W + 2 * enclosure(screen).depth


@functools.lru_cache(1)
def _bulge(screen):
    """How far the cladding stands out from the tank's own walls, metres, over (height, way along: left end from the glass, back, right end to the glass):
    slabs of cork and packed fibre, hollows between them. Thin on the end walls and under water, where the turtles rub along it."""
    room = enclosure(screen)
    rng = np.random.default_rng(90 + screen)
    n, m = 300, 740
    f = {s: noise((n, m), s, rng) for s in (6, 16, 45, 110)}
    slab = ramp(-.35, .15, f[45] + .35 * f[16]) * .55 + ramp(.2, .7, f[45] + .3 * f[16] - .25 * f[110]) * .45
    d = np.clip(.008 + .026 * slab + .0035 * f[16] + .0016 * f[6], .004, .044)
    h, s = np.linspace(FOOT, TOP, n)[:, None], np.linspace(0, _long(screen), m)[None]
    end = np.maximum(ramp(room.depth + .02, room.depth - .10, s), ramp(room.depth + 2 * S.HALF_W - .02, room.depth + 2 * S.HALF_W + .10, s))
    return d * (1 - .55 * ramp(.22, .10, h)) * (1 - .60 * end) * (1 - .45 * end * ramp(.12, .02, h))


def wall_point(screen, s, y):
    """A place on the cladding (`s` metres along it from the left end's glass edge) and the way it faces there."""
    room = enclosure(screen)
    s, y = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float))
    b, D_, W = _bulge(screen), room.depth, 2 * S.HALF_W
    i, j = (y - room.wl - FOOT) / (TOP - FOOT) * (b.shape[0] - 1), s / _long(screen) * (b.shape[1] - 1)
    out = map_coordinates(b, [i.ravel(), j.ravel()], order=1, mode="nearest").reshape(s.shape)
    r = .05                                              # the corners are filled round
    left, right = s < D_, s > D_ + W
    x, z = np.where(left, -S.HALF_W, np.where(right, S.HALF_W, s - D_ - S.HALF_W)), np.where(left, -s, np.where(right, -(2 * D_ + W - s), -D_))
    turn = np.pi / 2 * (.5 * ramp(D_ - r, D_ + r, s) + .5 * ramp(D_ + W - r, D_ + W + r, s)) * 2          # which way it faces: +x, +z, -x
    nx, nz = np.cos(turn), np.sin(turn)
    near = np.maximum(np.exp(-((s - D_) / r) ** 2), np.exp(-((s - D_ - W) / r) ** 2))
    out = out + .018 * near
    return np.stack([x + nx * out, y, z + nz * out], -1), np.stack([nx, 0 * nx, nz], -1)


def wall_at(screen, x, y):
    return wall_point(screen, enclosure(screen).depth + S.HALF_W + np.asarray(x, float), y)[0][..., 2]


@functools.lru_cache(1)
def wall(screen=0, n=2048):
    """The back and both ends of the enclosure: cork bark and packed fibre, black with wet, greener where the water runs. The map is twice as wide as high."""
    room = enclosure(screen)
    rng = np.random.default_rng(95 + screen)
    long = _long(screen)
    s, y = np.linspace(.003, long - .003, 420), np.linspace(room.wl + FOOT, room.wl + TOP, 170)
    A, Y = np.meshgrid(s, y)
    p = wall_point(screen, A, Y)[0].reshape(-1, 3)
    p[:, 0], p[:, 2] = np.clip(p[:, 0], -S.HALF_W + .0015, S.HALF_W - .0015), np.minimum(p[:, 2], -.0015)
    g = p.reshape(170, 420, 3)                              # and both ends meet the glass at the picture's very edge
    g[:, 0, 0], g[:, -1, 0] = np.sign(g[:, 0, 0]) * S.HALF_W, np.sign(g[:, -1, 0]) * S.HALF_W
    g[:, [0, -1], 2] = .004
    uv = np.stack([A / long, 1 - (Y - y[0]) / (y[-1] - y[0])], -1).reshape(-1, 2)
    f = quads(170, 420)
    q0 = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    if (q0 * wall_point(screen, A, Y)[1].reshape(-1, 3)[f[:, 0]]).sum() < 0:
        f = f[:, ::-1]
    mud, dm = scan("mud_forest", 28)
    wood, dw = scan("rough_wood", 12)
    w = 2 * n
    U, V = np.meshgrid((np.arange(w) + .5) / w * long, (np.arange(n) + .5) / n * (TOP - FOOT))
    lay = lambda m, sx, sy: np.stack([map_coordinates(m[..., i], [(V / sy % 1) * (len(m) - 1), (U / sx % 1) * (len(m) - 1)], order=1) for i in range(m.shape[2])], -1)      # noqa: E731
    k = n / 2048
    q = {s_: noise((n, w), s_ * k, rng) for s_ in (6, 24, 90, 300)}
    run = noise((n, w), (420 * k, 16 * k), rng)          # where water runs down it
    slab = map_coordinates(_bulge(screen)[::-1], [np.clip(V / (TOP - FOOT) * 299, 0, 299), np.clip(U / long * 739, 0, 739)], order=1)
    slab = slab / np.maximum(map_coordinates(np.maximum(_bulge(screen)[::-1].max(0, keepdims=True), .01), [0 * U, np.clip(U / long * 739, 0, 739)], order=1), 1e-3) * .036
    out = ramp(.012, .030, slab)
    a, da = lay(mud, 1.1, 1.1), lay(dm[..., None], 1.1, 1.1)[..., 0]
    b, db = lay(wood, .9, .6), lay(dw[..., None], .9, .6)[..., 0]
    c = mix(a * np.array([.50, .50, .48]), b * np.array([.40, .32, .26]), out)
    crust = ramp(.1, .9, q[24] + .4 * q[6]) * out
    c = c * (1 + .12 * q[24] + .08 * q[6] + .14 * q[90])[..., None] * (1 - .35 * crust)[..., None]
    c = c * (1 - .62 * ramp(.016, .006, slab))[..., None]                                                       # the hollows are black
    wet = ramp(.1, 1.3, run + .4 * q[300])
    c = c * (1 - .35 * wet)[..., None]
    c = mix(c, np.array([.030, .052, .012]) * (1 + .35 * q[6])[..., None], .72 * ramp(.25, 1.35, .7 * q[90] + .5 * q[24] + .5 * q[300] + .3 * wet - .15))     # film of algae and young moss
    return {"points": p, "faces": f, "uv": uv, "maps": {"color": np.clip(c, 0, 1), "relief": .5 * da * (1 - out) + .9 * db * out + .0012 * crust + .0004 * q[6], "rough": np.clip(.60 - .30 * wet + .05 * q[24], .2, .9)}}


# ---------------------------------------------------------------------------------------------------------------- moss

@functools.lru_cache(1)
def _moss_map(n=512):
    """Left half: a cushion's own surface. Right half: one shoot, dark at its foot, yellow green at its tip."""
    rng = np.random.default_rng(64)
    f = {s: noise((n, n // 2), s, rng) for s in (2, 6, 20, 70)}
    c = mix(np.array([.018, .036, .008]), np.array([.055, .088, .016]), ramp(-1, 1.6, f[6] + .6 * f[20] + .5 * f[2]))
    v = ((np.arange(n) + .5) / n)[:, None] * np.ones((1, n // 2))
    s = mix(np.array([.012, .024, .006]), np.array([.100, .150, .026]), ramp(0, 1, v)) * (1 + .12 * f[20])[..., None]
    return {"color": np.clip(np.concatenate([c, s], 1), 0, 1), "relief": np.concatenate([.0012 * f[6] + .0006 * f[2], 0 * v], 1), "rough": np.full((n, n), .78)}


def _grown(points, faces, keep, seed, thick=.62, long=.0075, dense=1.0):
    """Moss on a mesh: a skin of cushion where a slow noise says so, bristling with shoots. `keep(P, N)`: where it may grow (0..1)."""
    rng = np.random.default_rng(seed)
    P, F = np.asarray(points), np.asarray(faces)
    N = G.smooth(P, F)
    k = rng.normal(0, 1, (9, 3)) * np.array([14, 14, 14, 30, 30, 30, 62, 62, 62])[:, None] / 1.7
    w = np.array([.6, .6, .6, .4, .4, .4, .22, .22, .22])
    patch = (np.sin(P @ k.T + rng.uniform(0, 6, 9)) * w).sum(1) / 1.05 + keep(P, N) * 1.3 - 1.3
    m = ramp(.25 - thick * .5, .75 - thick * .5, patch) * ramp(.02, .25, keep(P, N))
    on = (m[F] > .30).all(1)
    f = F[on]
    if not len(f):
        return []
    use, inv = np.unique(f, return_inverse=True)
    lift = -.0045 + .0125 * m[use] * (1 + .35 * np.sin(P[use] @ (k[6:].T * 3.1)).sum(1) / 2)
    q = P[use] + N[use] * lift[:, None]
    uv = np.stack([.02 + .46 * ((P[use, 0] * 5.1 + P[use, 1] * 2.3) % 1), (P[use, 2] * 5.3 + P[use, 1] * 3.1) % 1], 1)
    out = [(q, inv.reshape(-1, 3), uv)]
    a, b, c = (P[f[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    count = rng.poisson(area * 3.6e5 * dense * m[f].mean(1))                                        # a shoot each 2.8 square millimetres
    who = np.repeat(np.arange(len(f)), count)
    u, v = rng.uniform(0, 1, (2, len(who)))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    at = a[who] * (1 - u - v)[:, None] + b[who] * u[:, None] + c[who] * v[:, None]
    n = N[f[who]].mean(1)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    mm = m[f[who]].mean(1)
    way = n + rng.normal(0, .42, n.shape) + np.array([0, .45, 0])
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.cross(way, rng.normal(0, 1, way.shape))
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    root = at + n * (-.0045 + .0115 * mm)[:, None]
    tall = long * rng.uniform(.5, 1.25, len(at)) * (.5 + .5 * mm)
    p = np.stack([root - side * .0009, root + side * .0009, root + way * tall[:, None]], 1).reshape(-1, 3)
    e = rng.uniform(.55, .95, len(at))
    uv = np.stack([np.stack([e, e, e], 1), np.tile([.02, .02, .98], (len(at), 1)) * rng.uniform(.55, 1, (len(at), 1))], -1).reshape(-1, 2)
    out.append((p, np.arange(len(p)).reshape(-1, 3), uv))
    return out


@functools.lru_cache(1)
def moss(screen=0):
    """On the wood, the rocks and the banks, by a slow noise; never where a turtle lies or climbs (the scene file's lying places)."""
    from aquarium.tools import terrarium_wood as W
    room = enclosure(screen)
    lying = np.array(room.tank["turtles"]["places"], float)
    path = lying if screen else np.concatenate([lying, [[-.12, .48], [-.28, .47], [.23, .50], [.46, .52]]])

    def free(P):
        d = np.hypot(P[:, None, 0] - path[None, :, 0], -P[:, None, 2] - path[None, :, 1]).min(1)
        return ramp(.10, .16, d)

    def keep(P, N, up=.15):
        dry = ramp(.012, .035, P[:, 1] - room.wl)
        return dry * ramp(up - .25, up + .15, N[:, 1]) * np.maximum(free(P), ramp(.70, .45, N[:, 1]) if screen == 0 else 0)
    parts = []
    if screen == 0:
        m = W.log(512)
        parts += _grown(m["points"], m["faces"], lambda P, N: keep(P, N, -.05) * (.55 + .45 * ramp(.0, .55, P[:, 0])), 700, .66)
    for i, (make, thick) in enumerate(((limbs, .50), (rocks, .80))):
        m = make(screen)
        parts += _grown(m["points"], m["faces"], lambda P, N: keep(P, N, .25), 701 + i + 10 * screen, thick)
    m = wall(screen, 512)
    parts += _grown(m["points"], m["faces"], lambda P, N: ramp(.02, .06, P[:, 1] - room.wl) * (.70 + .3 * ramp(.6, .1, P[:, 1] - room.wl)), 720 + screen, .30, dense=.45)
    from aquarium.tools import terrarium_ground as GR
    m = GR.ground(screen, 1024)
    inland = lambda P: ramp(.02, .10, P[:, 1] - room.wl) * free(P)      # noqa: E731
    parts += _grown(m["points"][:len(m["grid"][2].ravel())], m["faces"][(m["faces"] < len(m["grid"][2].ravel())).all(1)], lambda P, N: inland(P), 705 + screen, .58 if screen == 0 else .44, dense=.55)
    out = _join(parts, _moss_map(), tile=False)
    p = out["points"]
    p[:, 0], p[:, 2] = np.clip(p[:, 0], -S.HALF_W + .002, S.HALF_W - .002), np.clip(p[:, 2], -room.depth + .002, -.003)
    return out

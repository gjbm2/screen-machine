"""The deep sea's clear animals as meshes, and the one sum that places each of their points: the film (deep_sea_film.py), the shaders
(Shaders/deep_sea_comb_move.hlsl, deep_sea_strand_move.hlsl) and the check between them (deep_sea_move_check.py) all use it.

SM_DeepSea_Comb       a comb jelly one metre long (the instance is scaled by its length), axes as every fish's: x its right, y its back, z toward its
                      tail; the mouth and its two lobes at -z. Parts (colour R x 32): 0 the clear shell, 1 the eight comb rows (thin strips on the shell),
                      2 its gut and canals (fine dots in its middle). UV1 (u, v): where on the shell (u round it, turns 0..1; v from the mouth -.5 to the
                      top .5). UV2: for a strip, which side of it (-1, 1); for a dot, its corner (x, y of -1..1), which it stands at, DOT_HALF from its middle, at rest. The lobes open by the record's pamp:
                      `comb_at`.
SM_DeepSea_Nanomia,   a string drawn from its points (the shape message: deep_sea.py SHAPES), at its kind's middle size (the instance's scale is how much
SM_DeepSea_Rope       thicker it is). The rest shape is only for the bounds: the shader places every vertex from the points and these numbers:
                      UV0 (a, b)   part's own (below)
                      UV1 (t, part)  t: where along the string, in points (2.5: half way from point 2 to 3); part 0 the stem, 1 a bell, 2 a leaf
                                     (bract), 3 a fishing thread
                      UV2, UV3     part's own (below)
                      colour       its own colour, linear / COLOUR_MOST; A: for a thread, which side of its ribbon (0 or 1)
                      stem   UV2 (angle round it, radius m)
                      bell   UV2 (x, y), UV3 (z, sign x grow): its point on a small egg; t is its point
                      leaf   UV2 (angle round the stem, how far it leans along), UV3 (length m, out), UV0.x across
                      thread UV2 (s along it 0..1, its own phase), UV3 (side x, side y), UV0 (side z, length m)

The frame at a point: T along the string (the points' central difference), A = the reference less its part along T, B = T x A. The reference is the
instance's own right for the small one (its bells lie along its own z), the world's up for the rope (it lies about level), and for the rope the instance's
right where T comes within 11 degrees of upright.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

SCENE = json.loads((Path(__file__).resolve().parents[1] / "scene" / "deep-sea.json").read_text())
ROWS = {r["name"]: r for r in SCENE["species"]}
COLOUR_MOST = 1.25                                    # the palest leaf is 1.25 x white in the lamps
KINDS = {"nanomia": dict(bell=(.009, .009, .020), stem=.0011, leaves=9, leaf=(.003, .009), threads=20, spread=1.0, ref="own", orange=.35),
         "rope": dict(bell=(.017, .017, .042), stem=.0030, leaves=24, leaf=(.010, .028), threads=2, spread=0.0, ref="up", orange=.12)}
THREAD_HALF = .00035                                  # half a thread's width, m
COMB_ROW_HALF = .030                                  # half a comb row's width, radians round the shell
COMB_OUT = 1.012                                      # the rows stand this far out of the shell, so that they lie on it
DOT_HALF = .009                                       # half a gut dot, of its length


# ------------------------------------------------------------------------------------------------------------------ comb jelly

def comb_at(u, v, lobes, wide, thick, out=1.0):
    """A point of the shell (u radians round, v -.5 mouth .. .5 top) with its lobes `lobes` open, one metre long."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    r = np.sqrt(np.clip(1 - (2 * v) ** 2, 0, 1)) * (1 - .25 * np.clip(-v, 0, 1)) * out
    lobe = np.clip(-v - .05, 0, .5) / .45
    c, s = np.cos(u), np.sin(u)
    x = c * r * wide / 2 * (1 + .55 * lobes * lobe) + np.sign(c) * np.abs(c) ** 2 * lobe * .16 * lobes
    y = s * r * thick / 2 * (1 - .25 * lobes * lobe)
    z = v - .10 * lobes * lobe * np.abs(c) ** 2
    return np.stack([x, y, z], -1)


def comb_mesh(shape=None, nu=48, nv=17, rows=8, along=60, dots=90):
    """The comb jelly at rest (lobes shut): P, faces, uv1 (u turns, v), uv2, part."""
    shape = shape or ROWS["comb"]["shape"]
    wide, thick = shape["wide"], shape["thick"]
    P, F, U1, U2, part = [], [], [], [], []

    def add(p, f, u1, u2, k):
        F.append(np.asarray(f) + sum(len(q) for q in P))
        P.append(p), U1.append(u1), U2.append(u2), part.append(np.full(len(p), k))
    # the shell: a grid that stops short of each pole, and a point at each
    vs = np.linspace(-.5, .5, nv + 2)[1:-1]
    uu, vv = np.meshgrid(np.arange(nu) / nu, vs, indexing="ij")
    uv = np.stack([uu.ravel(), vv.ravel()], 1)
    uv = np.concatenate([uv, [[0, -.5], [0, .5]]])
    i, j = (g.ravel() for g in np.meshgrid(np.arange(nu), np.arange(nv - 1), indexing="ij"))
    a, b, c, d = i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1
    f = [np.stack([a, c, b], 1), np.stack([a, d, c], 1)]
    lo, hi, k = nu * nv, nu * nv + 1, np.arange(nu)
    f += [np.stack([np.full(nu, lo), k * nv, ((k + 1) % nu) * nv], 1), np.stack([np.full(nu, hi), ((k + 1) % nu) * nv + nv - 1, k * nv + nv - 1], 1)]
    add(comb_at(uv[:, 0] * 2 * np.pi, uv[:, 1], 0, wide, thick), np.concatenate(f), uv, np.zeros((len(uv), 2)), 0)
    # the comb rows: a strip on the shell, from near the mouth to near the top
    v = np.linspace(-.40, .44, along)
    for r_ in range(rows):
        u0 = (r_ + .5) / rows
        side = np.tile([-1.0, 1.0], along)
        uv = np.stack([np.repeat(np.full(along, u0), 2), np.repeat(v, 2)], 1)
        p = comb_at(uv[:, 0] * 2 * np.pi + side * COMB_ROW_HALF, uv[:, 1], 0, wide, thick, COMB_OUT)
        q = 2 * np.arange(along - 1)[:, None]
        add(p, np.concatenate([q + [0, 1, 3], q + [0, 3, 2]]), uv, np.stack([side, 0 * side], 1), 1)
    # the gut and its canals: pale dots down its middle, fixed in the body
    g = np.random.default_rng(8).normal(size=(dots, 3)) * (.030, .022, .16)
    corner = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
    p = np.repeat(g, 4, 0) + np.c_[np.tile(corner, (dots, 1)) * DOT_HALF, np.zeros(4 * dots)]        # its corners at rest: a card of a size (the shader turns it)
    q = 4 * np.arange(dots)[:, None]
    add(p, np.concatenate([q + [0, 1, 2], q + [0, 2, 3]]), np.zeros((4 * dots, 2)), np.tile(corner, (dots, 1)), 2)
    return {"P": np.concatenate(P), "F": np.concatenate(F).astype(np.int64), "uv1": np.concatenate(U1), "uv2": np.concatenate(U2), "part": np.concatenate(part),
            "wide": wide, "thick": thick}


def comb_place(m, lobes):
    """Every point of the comb jelly mesh `m` with its lobes `lobes` open, in its own axes, one metre long (the gut's dots: their middles)."""
    P = m["P"].copy()
    dot = m["part"] == 2
    P[dot, :2] -= m["uv2"][dot] * DOT_HALF
    on = m["part"] < 2
    side = np.where(m["part"] == 1, m["uv2"][:, 0], 0.0)
    out = np.where(m["part"] == 1, COMB_OUT, 1.0)
    P[on] = comb_at(m["uv1"][on, 0] * 2 * np.pi + side[on] * COMB_ROW_HALF, m["uv1"][on, 1], lobes, m["wide"], m["thick"], out[on])
    return P


# ------------------------------------------------------------------------------------------------------------------ strings

def strand_mesh(name, seed=0):
    """The string's mesh: its numbers for the shader (see the top), and a rest shape hanging straight down for the bounds."""
    row, K = ROWS[name], KINDS[name]
    n, bells = row["strand"]["points"], row["strand"]["bells"]
    rng = np.random.default_rng([seed, 5])
    parts = []
    # the stem: rings round every point from the second on
    ang = np.arange(6) * 2 * np.pi / 6
    t = np.repeat(np.arange(1, n, dtype=float), 6)
    i, j = (g.ravel() for g in np.meshgrid(np.arange(n - 2), np.arange(6), indexing="ij"))
    p, q, r, s = i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + j, (i + 1) * 6 + (j + 1) % 6
    parts.append(dict(t=t, part=0, a=np.tile(ang, n - 1), b=np.full(len(t), K["stem"]), F=np.concatenate([np.stack([p, q, s], 1), np.stack([p, s, r], 1)]),
                      colour=np.tile([.75, .62, .55] if name == "nanomia" else [.70, .68, .66], (len(t), 1))))
    # the bells: a small egg at each of the first points, standing off the stem to alternate sides
    nu, nv = 10, 7
    uu, vv = np.meshgrid(np.linspace(0, 2 * np.pi, nu, endpoint=False), np.linspace(-.5, .5, nv), indexing="ij")
    rr = np.sqrt(np.clip(1 - 4 * vv.ravel() ** 2, 0, 1))
    egg = np.stack([np.cos(uu).ravel() * rr, np.sin(uu).ravel() * rr, vv.ravel()], 1)
    i, j = (g.ravel() for g in np.meshgrid(np.arange(nu), np.arange(nv - 1), indexing="ij"))
    a, b_, c, d = i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1
    ef = np.concatenate([np.stack([a, b_, c], 1), np.stack([a, c, d], 1)])
    for k in range(bells):
        grow = min(.45 + .14 * k, 1.0) * (1 if k % 2 else -1)
        parts.append(dict(t=np.full(len(egg), float(k)), part=1, a=egg[:, 0], b=egg[:, 1], c=egg[:, 2], d=np.full(len(egg), grow), F=ef, colour=np.ones((len(egg), 3))))
    # the leaves: small bracts all along the stem, to every side, some orange
    m = K["leaves"] * (n - bells)
    at = np.sort(rng.uniform(bells - .5, n - 1.01, m))
    ang = rng.uniform(0, 2 * np.pi, m)
    lean = rng.uniform(.0, .9, m)
    long = rng.uniform(*K["leaf"], m)
    orange = rng.uniform(0, 1, m) < K["orange"]
    C = np.where(orange[:, None], [.85, .34, .16], [1.25, 1.18, 1.08]) * rng.uniform(.3, 1.0, (m, 1)) / COLOUR_MOST
    out_, across = np.array([0, .55, 1, .55]), np.array([0, .22, 0, -.22])
    q = 4 * np.arange(m)[:, None]
    parts.append(dict(t=np.repeat(at, 4), part=2, a=np.repeat(ang, 4), b=np.repeat(lean, 4), c=np.repeat(long, 4), d=np.tile(out_, m), e=np.tile(across, m),
                      F=np.concatenate([q + [0, 1, 2], q + [0, 2, 3]]), colour=np.repeat(C, 4, 0)))
    # the fishing threads: fine lines from the stem, hanging, with bright beads
    rng = np.random.default_rng([3, 0 if name == "nanomia" else 1])
    many = K["threads"] if name == "nanomia" else K["threads"] * (n - bells)
    at = np.sort(rng.uniform(0, n - bells - 1.01, many)) + bells
    u1 = rng.uniform(0, 1, many)
    long = .03 + .11 * u1 ** 2 if name == "nanomia" else .02 + .13 * u1 ** 3
    side = rng.normal(0, 1, (many, 3)) * (1, .3, 1)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    ss, ks = np.linspace(.03, 1, 26), 26
    phase = rng.uniform(0, 6.28, many)
    bead = np.where(rng.uniform(0, 1, (many, ks)) < .18, 1.6, .28)
    colour = bead[..., None] * (np.array([.8, .50, .36]) if name == "nanomia" else np.array([.75, .66, .56])) / COLOUR_MOST / 1.6 * COLOUR_MOST
    ribbon = np.tile([0.0, 1.0], many * ks)
    q = 2 * (np.arange(many)[:, None] * ks + np.arange(ks - 1)[None])
    q = q.ravel()[:, None]
    parts.append(dict(t=np.repeat(np.repeat(at, ks), 2), part=3, a=np.repeat(np.tile(ss, many), 2), b=np.repeat(np.repeat(phase, ks), 2),
                      c=np.repeat(np.repeat(side[:, 0], ks), 2), d=np.repeat(np.repeat(side[:, 1], ks), 2), e=np.repeat(np.repeat(side[:, 2], ks), 2),
                      f=np.repeat(np.repeat(long, ks), 2), F=np.concatenate([q + [0, 1, 3], q + [0, 3, 2]]), colour=np.repeat(colour.reshape(-1, 3), 2, 0), ribbon=ribbon))
    out = {k: [] for k in ("t", "part", "uv0", "uv2", "uv3", "colour", "ribbon", "F")}
    first = 0
    for p_ in parts:
        L = len(p_["t"])
        z = np.zeros(L)
        g = lambda k: p_.get(k, z)                                                                    # noqa: E731
        if p_["part"] == 0:
            uv0, uv2, uv3 = np.stack([z, z], 1), np.stack([g("a"), g("b")], 1), np.stack([z, z], 1)
        elif p_["part"] == 1:
            uv0, uv2, uv3 = np.stack([z, z], 1), np.stack([g("a"), g("b")], 1), np.stack([g("c"), g("d")], 1)
        elif p_["part"] == 2:
            uv0, uv2, uv3 = np.stack([g("e"), z], 1), np.stack([g("a"), g("b")], 1), np.stack([g("c"), g("d")], 1)
        else:
            uv0, uv2, uv3 = np.stack([g("e"), g("f")], 1), np.stack([g("a"), g("b")], 1), np.stack([g("c"), g("d")], 1)
        out["t"].append(p_["t"]), out["part"].append(np.full(L, p_["part"])), out["uv0"].append(uv0), out["uv2"].append(uv2), out["uv3"].append(uv3)
        out["colour"].append(p_["colour"]), out["ribbon"].append(p_.get("ribbon", z)), out["F"].append(p_["F"] + first)
        first += L
    m = {k: np.concatenate(v) for k, v in out.items()}
    m["F"] = m["F"].astype(np.int64)
    m.update(name=name, n=n, bells=bells, **{k: v for k, v in K.items()})
    # the rest shape: the string hanging straight down, a metre of it every so many points
    long = np.mean(row["length_range"])
    rest = np.stack([np.linspace(0, 0, n), -np.linspace(0, long, n), np.zeros(n)], 1)
    w = np.full(n, 100.0)
    R = np.eye(3)
    m["P"] = strand_place(m, rest, w, R, 1.0)
    return m


def frames(P, R, ref):
    """T, A, B at every point of a string: P (n, 3) metres; R the instance's axes (columns right, up, tail)."""
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    own = np.broadcast_to(R[:, 0], T.shape)
    if ref == "own":
        r = own
    else:
        up = np.broadcast_to(np.array([0.0, 1.0, 0.0]), T.shape)
        r = np.where((np.abs(T[:, 1]) > .98)[:, None], own, up)
    A = r - T * (r * T).sum(1, keepdims=True)
    A /= np.maximum(np.linalg.norm(A, axis=1, keepdims=True), 1e-12)
    return T, A, np.cross(T, A)


def strand_place(m, P, w, R, scale, eye=None):
    """Every vertex of string mesh `m` from its points P (n, 3, metres, the scene's axes), their fourth numbers w (0..100), the instance's axes R and its
    scale. eye: a thread's ribbon is turned to it; without, a thread is its middle line."""
    T, A, B = frames(P, R, m["ref"])
    t, part = m["t"], m["part"]
    i = np.minimum(np.floor(t).astype(int), len(P) - 2)
    f = (t - i)[:, None]
    root = P[i] + (P[i + 1] - P[i]) * f
    Ti, Ai, Bi, wi = T[i], A[i], B[i], w[i]
    a, b = m["uv2"][:, :1], m["uv2"][:, 1:]
    c, d = m["uv3"][:, :1], m["uv3"][:, 1:]
    e, g = m["uv0"][:, :1], m["uv0"][:, 1:]
    out = np.empty_like(root)
    # the stem
    on = part == 0
    out[on] = (root + scale * b * (np.cos(a) * Ai + np.sin(a) * Bi))[on]
    # a bell: it stands off the stem, mouth back and out, the young ones small; squeezed as it squirts
    on = part == 1
    sign, grow = np.sign(d), np.abs(d)
    side = Ai * sign
    up = -Ti * .6 + side * .8
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-12)
    x = np.cross(up, Bi)
    sq = 1 - .10 * wi[:, None] / 100
    size = np.asarray(m["bell"])
    bell = root + scale * grow * (side * size[0] * .75 + a * size[0] * sq * x + b * size[1] * sq * Bi + c * size[2] * up)
    out[on] = bell[on]
    # a leaf
    on = part == 2
    away = np.cos(a) * Ai + np.sin(a) * Bi
    o = away * .85 + Ti * b
    across = np.cross(Ti, away)
    long = c * (.6 + .4 * wi[:, None] / 100) * scale
    out[on] = (root + o * long * d + across * long * e)[on]
    # a thread: from the stem out to one side, then hanging, with a slow wave in it
    on = part == 3
    s = np.clip(a, 0, None)                                                                       # (only a thread's a is its s)
    lng = g * (1 - m["spread"] + m["spread"] * (.15 + .85 * wi[:, None] / 100)) * scale
    wave = b + 5 * s
    hang = np.concatenate([.05 * np.sin(wave), -s ** 1.3 * .9, .05 * np.cos(wave)], 1)
    th = root + lng * ((.55 * (1 - np.exp(-3 * s))) * np.concatenate([c, d, e], 1) + hang)
    if eye is not None:
        ds = 1.0 / 25
        nxt = root + lng * ((.55 * (1 - np.exp(-3 * (s + ds)))) * np.concatenate([c, d, e], 1) + np.concatenate([.05 * np.sin(wave + 5 * ds), -(s + ds) ** 1.3 * .9, .05 * np.cos(wave + 5 * ds)], 1))
        way = nxt - th
        across_ = np.cross(way, np.asarray(eye) - th)
        across_ /= np.maximum(np.linalg.norm(across_, axis=1, keepdims=True), 1e-12)
        th = th + across_ * THREAD_HALF * scale * (2 * m["ribbon"][:, None] - 1)
    out[on] = th[on]
    return out


def strand_points(q, X):
    """A row of the shape message (cm, Unreal's axes, from the head) back into metres in the scene's axes."""
    q = np.asarray(q, float)
    return np.stack([q[:, 1], q[:, 2], -q[:, 0]], 1) / 100 + np.asarray(X, float), q[:, 3]

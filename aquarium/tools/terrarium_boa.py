"""The emerald tree boa as one soft skin: a body that is laid along the line of 64 points the world sends, and a head on its front end (24 Dec 2026, stage
"shapes"). From open photographs (boa_013, _016, _030, _034 in <workspace>/assets/terrarium/references/photos/boa; credits in its sources.json).

    build()                          -> the mesh at rest: {"p": n x 3, "faces", "uv", "kind"}
        body points (kind 0): p = (s: 0 the tail's tip .. 1 the nape; angle round it: 0 the belly's middle, pi the back; its half width's share there)
        head points (kind 1), eyes (2): p = (right, up, tail) from the snout, in head lengths
    pose(m, line, thick, at, axes)   -> n x 3, world metres. line 64 x 3 and thick 64 are SHAPE row 0 (tail to snout); at, axes: the record's place and turn
    maps(n)                          -> {"color", "relief", "rough"}: left half the body, .45 m of it, repeating along v; right half above the head, below an eye

The back's middle turns away from the inside of every bend, a little toward up (`backs`): so the white bars lie along the outside of the coil, as in
the photographs, and nothing about the twist has to be sent.
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

from aquarium.tools.terrarium_draw import mix, noise, ramp
from aquarium.tools.terrarium_turtle import quads
from aquarium.tools.terrarium_turtle_skin import _pebbles

HEAD = .058                                              # metres, snout to the back of the jaw
TILE = .45                                               # metres of body one copy of its map covers
NAPE = .93                                               # of the head's length: where the body's skin meets the head's
_U = np.array([-.02, .02, .08, .18, .30, .42, .54, .66, .78, .90, 1.02])          # back from the snout
_W = np.array([.0, .115, .155, .185, .200, .218, .262, .305, .315, .270, .200])   # half width
_T = np.array([.0, .070, .100, .118, .130, .150, .176, .188, .184, .170, .165])   # the top over the mouth's level
_B = np.array([.0, -.060, -.085, -.105, -.122, -.138, -.156, -.170, -.172, -.165, -.165])
EYE = (.345, .078, .052)                                 # back from the snout, up, how big
_h = {k: PchipInterpolator(_U, v) for k, v in (("w", _W), ("t", _T), ("b", _B))}


def _lip(u):
    return -.020 - .055 * np.clip(u / .6, 0, 1) ** 1.4 - .03 * np.clip((u - .5) / .2, 0, 1)


def head_at(u, ph):
    """A place on the head: (right, up, back) in head lengths; `ph` 0 the throat .. pi the crown."""
    w, t, b = (_h[k](np.clip(u, -.02, 1.02)) for k in "wtb")
    c, s = np.sin(ph), -np.cos(ph)
    x = w * np.sign(c) * np.abs(c) ** (.72)
    y = np.where(s > 0, t, -b) * np.sign(s) * np.abs(s) ** .80
    side = np.abs(x) / np.maximum(w, 1e-6)
    d = np.hypot(u - EYE[0], y - EYE[1])
    out = side ** 3 * (.020 * np.exp(-(d / .085) ** 2) - .022 * np.exp(-(d / .046) ** 4)                                       # brow and socket
                       + .016 * np.exp(-((y - _lip(u) - .022) / .018) ** 2) * ramp(.03, .10, u) * ramp(.62, .50, u)              # the swollen upper lip
                       - .010 * np.exp(-((y - _lip(u)) / .008) ** 2) * ramp(.62, .52, u))                                      # the mouth's line
    hump = .030 * np.exp(-((u - .66) / .13) ** 2) * np.clip(s, 0, 1) * np.exp(-((np.abs(x) - .13) / .07) ** 2)                  # the two jaw muscles behind the eyes
    furrow = -.014 * np.exp(-((u - .60) / .16) ** 2) * np.clip(s, 0, 1) ** 2 * np.exp(-(x / .045) ** 2)
    return np.stack([x + np.sign(x) * out, y + hump + furrow, u + 0 * x], -1)


@functools.lru_cache(1)
def build(rows=560, girth=32, hv=72, hu=72):
    P, F, UV, K = [], [], [], []
    n = 0

    def add(p, f, uv, k):
        nonlocal n
        P.append(p.reshape(-1, 3)), F.append(f + n), UV.append(uv.reshape(-1, 2)), K.append(np.full(p.size // 3, k))
        n += p.size // 3
    s, a = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 2 * np.pi, girth + 1), indexing="ij")
    add(np.stack([s, a, np.ones_like(s)], -1), quads(rows, girth + 1, True), np.stack([a / (2 * np.pi) * .5, s], -1), 0)              # v is set by the length: uv_of
    q = np.linspace(0, 1, hv)
    u, ph = np.meshgrid(-.02 + (NAPE + .02) * q ** 1.35, np.linspace(0, 2 * np.pi, hu + 1), indexing="ij")
    p = head_at(u, ph)
    add(p, quads(hv, hu + 1), np.stack([.5 + .5 * np.clip(ph / (2 * np.pi), .002, .998), .5 * np.clip((u + .02) / (NAPE + .02), .002, .998)], -1), 1)
    for side in (-1, 1):
        c = head_at(np.array(EYE[0]), np.array(np.pi / 2 + .42))
        c = np.array([side * (abs(c[0]) - .018), EYE[1], EYE[0]])
        out = np.array([side * .93, .16, -.28])
        out /= np.linalg.norm(out)
        x = np.cross((0, 1, 0), out)
        x /= np.linalg.norm(x)
        y = np.cross(out, x)
        t, b = np.meshgrid(np.linspace(0, 2 * np.pi, 25), np.linspace(0, 1.7, 12))
        p = c + EYE[2] * (np.cos(b)[..., None] * out + np.sin(b)[..., None] * (np.cos(t)[..., None] * x + np.sin(t)[..., None] * y))
        k = np.clip(b / 1.7, 0, 1) * .24
        add(p, quads(12, 25, True), np.stack([.75 + k * np.cos(t), .75 - k * np.sin(t)], -1), 2)
    return {"p": np.concatenate(P), "faces": np.concatenate(F), "uv": np.concatenate(UV), "kind": np.concatenate(K)}


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def backs(line, t):
    """Which way its back faces at each of the line's points."""
    d2 = np.zeros_like(line)
    q = np.pad(line, ((3, 3), (0, 0)), mode="edge")
    d2 = q[6:] - 2 * q[3:-3] + q[:-6]
    d = -d2 / np.maximum(np.linalg.norm(q[6:] - q[:-6], axis=1, keepdims=True), 1e-6) + np.array([0, .30, 0])
    d = gaussian_filter1d(d, 1.6, axis=0, mode="nearest")
    return _unit(d - (d * t).sum(1, keepdims=True) * t)


def pose(m, line, thick, at, axes):
    line, thick, at, axes = (np.asarray(q, float) for q in (line, thick, at, axes))
    out = np.empty_like(m["p"])
    k = np.flatnonzero(m["kind"] == 0)
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    stop = long[-1] - NAPE * HEAD
    t = _unit(np.gradient(line, axis=0))
    up = backs(line, t)
    w = ramp(long[-1] - .20, long[-1] - .06, long)[:, None]                    # near the head its back is the head's
    up = _unit(up * (1 - w) + axes[:, 1] * w)
    s, a = m["p"][k, 0], m["p"][k, 1]
    q = np.minimum(np.maximum(s, 0), 1) * stop
    at_ = lambda v: np.stack([np.interp(q, long, v[:, c]) for c in range(3)], 1)      # noqa: E731
    c, tt, n = at_(line), _unit(at_(t)), at_(up)
    tt = _unit(tt * (1 - (e_ := ramp(stop - .05, stop, q)[:, None])) - axes[:, 2] * e_)               # the last ring lies square on the head's own
    n = _unit(n - (n * tt).sum(1, keepdims=True) * tt)
    b = np.cross(tt, n)
    r = np.interp(q, long, thick)
    nape = np.array([_h["w"](NAPE), (_h["t"](NAPE) - _h["b"](NAPE)) / 2]) * HEAD
    j = ramp(stop - .05, stop, q)
    rx, ry = r * (1 - j) + nape[0] * j, r * (1 - j) + nape[1] * j
    mid = (_h["t"](NAPE) + _h["b"](NAPE)) / 2 * HEAD
    end = at + axes @ (np.array([0, mid / HEAD, NAPE]) * HEAD)
    e = ramp(stop - .05, stop, q)[:, None]
    c = c + (end - np.array([np.interp(stop, long, line[:, x]) for x in range(3)])) * e
    flat = 1 - .16 * np.clip(np.cos(a), 0, 1) ** 2                              # flatter below
    ridge = 1 + .05 * np.exp(-((a - np.pi) / .35) ** 2)                         # and a low ridge along the spine
    out[k] = c + b * (rx * np.sin(a))[:, None] - n * (ry * np.cos(a) * flat * ridge)[:, None]
    k = np.flatnonzero(m["kind"] > 0)
    out[k] = at + (m["p"][k] * HEAD) @ axes.T
    return out


def uv_of(m, line):
    """The body's v runs with its length: metres over TILE."""
    long = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum()) - NAPE * HEAD
    uv = m["uv"].copy()
    k = m["kind"] == 0
    uv[k, 1] = m["p"][k, 0] * long / TILE
    return uv


GREEN, DEEP, LIME, STRAW, WHITE = (np.array(q) for q in ((.105, .335, .016), (.034, .165, .014), (.250, .470, .022), (.520, .480, .075), (.66, .67, .58)))


def _scales(across, along, U, V, rng, wrap=False):
    """Overlapping diamond scales: (height 0..1, the number of the scale each texel is in, its place along the scale 0..1)."""
    x, y = U * across, V * along * 2
    row = np.floor(y)
    best_h, best_i, best_v = np.zeros(U.shape), np.zeros(U.shape, np.int64), np.zeros(U.shape)
    for k in (0, -1, 1):                                 # each row lies over the next one back
        r = row + k
        sh = (r % 2) / 2
        cx = np.floor(x - sh) + .5 + sh
        v, w = (y - r) / 2 + .0, np.abs(x - cx) * 2
        inside = (v > -.02) & (v < 1) & (w < np.minimum(1.0, 1.55 * np.sqrt(np.clip(1 - v, 0, 1))))
        h = np.where(inside, (1 - w ** 2.6) * (.30 + .70 * v) * ramp(0, .12, 1 - v - w * .15), 0)
        over = inside & (h >= best_h)
        best_h, best_v = np.where(over, h, best_h), np.where(over, v, best_v)
        ident = (r % (along * 2)) * 4096 + np.floor(cx) % across
        best_i = np.where(over, ident.astype(np.int64), best_i)
    return best_h, best_i, best_v


@functools.lru_cache(2)
def maps(n=2048):
    rng = np.random.default_rng(31)
    m = n // 2
    # -- the body: u 0..1 round it (0 and 1 the belly's middle, .5 the back), v .45 m along it
    U, V = np.meshgrid((np.arange(m) + .5) / m, (np.arange(n) + .5) / n)
    f = {s: noise((n, m), (s * n / 2048, s * n / 2048), rng, (True, True)) for s in (4, 14, 50, 180)}
    across, along = 52, 82
    h, ident, _ = _scales(across, along, U, V, rng)
    _, inv = np.unique(ident, return_inverse=True)
    inv = inv.reshape(U.shape)
    count = np.maximum(np.bincount(inv.ravel()), 1)
    mean = lambda q: (np.bincount(inv.ravel(), q.ravel()) / count)[inv]      # noqa: E731      # one colour a scale
    back = np.abs(U - .5) * 2                            # 0 the back's middle .. 1 the belly's
    # the white: a bar across the back every 5 to 7 cm, a short arm along the back from it, each with ragged edges a scale wide
    white = np.zeros(U.shape)
    at = 0.0
    while at < 1 - .05:
        w, reach, side = rng.uniform(.0028, .0052), rng.uniform(.22, .46), rng.choice([-1, 1])
        lean, arm = rng.uniform(-.05, .05), rng.uniform(.005, .040)
        d = (V - at - lean * back + .010 * f[50] + .5) % 1 - .5
        bar = ramp(1.3, .7, np.abs(d) / w + .30 * f[14]) * ramp(reach + .05, reach - .05, back + .04 * f[50])
        a = ramp(1.3, .7, np.abs((U - .5) * 2 + .02 * f[50]) / .036 + .3 * f[14]) * ((d * side > 0) & (d * side < arm))
        foot = ramp(1.2, .7, np.hypot(d / (w * 2.2), (back - reach) / .10) + .3 * f[14])
        white = np.maximum(white, np.maximum(np.maximum(bar, a), foot))
        at += rng.uniform(.115, .175)
    near = mean(ramp(.05, .6, white))
    white = (mean(white) > .42) * 1.0
    dusk = np.clip(.5 - .9 * back + .40 * f[180] + .12 * f[50], 0, 1)
    c = mix(mix(GREEN, DEEP, .60 * dusk), LIME, ramp(.36, .78, back + .05 * f[50]))
    c = mix(c, STRAW, ramp(.78, .90, back + .03 * f[50]))
    c = c * mean(1 + .13 * rng.normal(0, 1, U.shape) * np.sqrt(count[inv]))[..., None].clip(.75, 1.25)
    dark = mean(ramp(1.0, 2.0, f[14] + f[50])) * ramp(.75, .4, back)
    c = mix(c, np.array([.012, .030, .010]), .50 * dark)
    c = mix(c, np.array([.010, .045, .012]), .55 * near * (1 - white))
    c = mix(c, WHITE, white)
    belly = ramp(.885, .90, back)                        # the belly's broad plates
    plate = np.abs((V * 60) % 1 - .5) * 2
    h = h * (1 - belly) + belly * ramp(1.0, .82, plate)
    c = c * (.42 + .66 * ramp(0, .45, h))[..., None]
    c = c * (1 + .05 * f[4])[..., None]
    body = np.clip(c, 0, 1), .00075 * h, np.clip(.36 + .04 * f[14] + .10 * (h < .1), .2, .9)
    # -- the head: u round it (0 the throat, .5 the crown), v snout to nape
    uu, vv = np.meshgrid((np.arange(m) + .5) / m, (np.arange(m) + .5) / m)
    u, ph = vv * (NAPE + .02) - .02, uu * 2 * np.pi
    p = head_at(u, ph)
    x, y = p[..., 0], p[..., 1]
    g = {s: noise((m, m), s * n / 2048, rng, (False, True)) for s in (4, 14, 50)}
    w = np.maximum(_h["w"](np.clip(u, 0, 1)), .05)
    arc = (uu - .5) * 2 * np.pi * (w + .13) * .62
    e, i = _pebbles(arc + .004 * g[50], u + .004 * g[50], (.043, .043), rng, .36)
    e2, i2 = _pebbles(arc, u, (.036, .036), rng, .30)
    big = ramp(.34, .22, u) * ramp(-.03, .02, y)
    h1, h2 = ramp(0, .30, e), ramp(0, .30, e2)
    hh = h1 * big + h2 * (1 - big)
    c = mix(GREEN * 1.30, DEEP * 1.5, ramp(-.3, 1.7, g[50] + .6 * g[14]) * .45) * (1 + .10 * g[14])[..., None]
    lip = _lip(u)
    upper = ramp(lip - .004, lip + .004, y) * ramp(lip + .050, lip + .040, y) * ramp(.66, .56, u)
    lower = ramp(lip + .002, lip - .004, y) * ramp(lip - .075, lip - .050, y) * ramp(.66, .56, u)
    pits = ramp(.75, .92, np.abs((u * 17) % 1 - .5) * 2)                                     # the heat pits: dark slits between the lip's plates
    c = mix(c, np.array([.46, .47, .10]), .90 * np.maximum(upper, lower))
    c = mix(c, LIME * 1.1, .5 * ramp(.09, .05, np.abs(y - lip)) * (1 - np.maximum(upper, lower)))
    c = c * (1 - .62 * pits * np.maximum(upper, lower))[..., None]
    c = mix(c, STRAW * .95, ramp(lip - .075, lip - .105, y))
    c = c * (1 - .85 * np.exp(-((y - lip) / .006) ** 2) * ramp(.64, .56, u))[..., None]
    hole = np.exp(-(np.hypot(u - .055, y - .040) / .014) ** 2) * (np.abs(x) > .03)
    c = c * (1 - .93 * hole)[..., None] * (1 - (.46 - .16 * ramp(.62, .98, u / NAPE)) * (1 - hh))[..., None]
    lips = np.maximum(upper, lower)
    rr = (.0009 - .0004 * ramp(.7, 1, u / NAPE)) * hh * (1 - lips) + lips * (.0010 * (1 - pits)) - .0016 * hole
    head = np.clip(c, 0, 1), rr, np.clip(.34 + .05 * g[14], .2, .9)
    # -- an eye: pale, dusted with grey, a slit
    a, b = np.meshgrid((np.arange(m) + .5) / m, (np.arange(m) + .5) / m)
    q, t = np.hypot(a - .5, b - .5) / .48, np.arctan2(b - .5, a - .5)
    dust = noise((m, m), 7 * n / 2048, rng)
    iris = mix(np.array([.33, .34, .20]), np.array([.17, .19, .11]), ramp(.2, .62, q)) * (1 + .20 * dust)[..., None]
    slit = ramp(1.2, .8, np.abs(a - .5) / (.020 * np.sqrt(np.clip(1 - ((b - .5) / .24) ** 2, 0, 1)) + 1e-6))
    ec = mix(mix(iris, np.array([.004, .004, .004]), slit), np.array([.012, .030, .008]), ramp(.60, .68, q))
    eye = np.clip(ec, 0, 1), 0 * q, np.full(q.shape, .05)
    return {k: np.concatenate([body[j], np.concatenate([head[j], eye[j]], 0)], 1) for j, k in enumerate(("color", "relief", "rough"))}


def still(night=0.0):
    """The boa as the world begins: (line, thick, at, axes) in the left enclosure's own frame."""
    from aquarium.service.world import base
    from aquarium.service.world import solids as SO
    from aquarium.service.world import terrarium_small as SM
    from aquarium.tools.terrarium_wood import enclosure
    room = enclosure(0)
    row = next(s for s in base.read("terrarium")["species"] if s["name"] == "boa")
    caps = [q for q in room.solids(False) if q["k"] == "cap"]
    box = (-.825, .825, -.47, .47, -room.depth, 0.0)
    S = SO.make(rooms=[{"box": box, "air": False, "bed": [-.47, -.47]}], solids=[{"form": "capsule", "room": 0, "from": q["a"], "to": q["b"], "radius": q["r"], "what": 1} for q in caps])
    b = SM.Boa(row, room.at, 0, S, np.random.default_rng(3), night)
    for _ in range(600):
        b.tick(1 / 60)
    return (*b.line(64), *b.head())

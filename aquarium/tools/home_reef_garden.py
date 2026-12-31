"""home-reef: what grows in the two tanks and is no animal of the cast: the sea fans the seahorses hold on to, the weed, the coral heads.

    from aquarium.tools import home_reef_garden as GD
    for piece in GD.pieces(tank): piece.name, .points (the tank's frame, metres), .faces, .colours (linear), .sway, .skin()

Each stands where the scene file's `solids` of kind fan, plant and coral say, in their size, so what an animal keeps clear of is what is seen; every perch of the
scene file that lies on a fan gets a twig that runs through it. `sway` (n, 2): how far a point goes with the water, 0 at its foot .. 1, and a number of its
own (0..1) for its timing: the material leans it by the tank's water.
Sizes and habits: <workspace>/assets/home-reef/references/ (set sheet) and what the kinds are: a gorgonian (Gorgonia, Muricea), Caulerpa and turtle grass,
a torch and a hammer coral (Euphyllia), star polyps, a young Acropora.
"""
from __future__ import annotations

import numpy as np

from aquarium.tools import noise as N


def _lin(*c):
    c = np.array(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _mix(c, d, k):
    return c + (d - c) * np.clip(k, 0, 1)[..., None]


def tubes(x, r, sides, side=None, flat=1.0):
    """Tubes along (n, m, 3) lines of radius r (n, m): points (n, m, sides, 3), their outward ways, and faces."""
    t = np.empty_like(x)
    t[:, 1:-1], t[:, 0], t[:, -1] = x[:, 2:] - x[:, :-2], x[:, 1] - x[:, 0], x[:, -1] - x[:, -2]
    t = _unit(t)
    ref = np.array([0, 0, 1.0]) if side is None else side
    a = np.cross(t, np.broadcast_to(ref, t.shape))
    bad = np.linalg.norm(a, axis=-1) < .2
    a[bad] = np.cross(t[bad], [0, 1.0, 0])
    a = _unit(a)
    b = np.cross(t, a)
    g = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    way = np.cos(g)[None, None, :, None] * a[:, :, None] + flat * np.sin(g)[None, None, :, None] * b[:, :, None]
    n, m = x.shape[:2]
    i, j = np.meshgrid(np.arange(m - 1), np.arange(sides), indexing="ij")
    j1 = (j + 1) % sides
    q = np.stack([i * sides + j, i * sides + j1, (i + 1) * sides + j, (i + 1) * sides + j1], -1).reshape(-1, 4)
    f = np.concatenate([q[:, [0, 1, 2]], q[:, [1, 3, 2]]])
    return x[:, :, None] + r[:, :, None, None] * way, way, (f[None] + (np.arange(n) * m * sides)[:, None, None]).reshape(-1, 3)


class Piece:
    def __init__(self, name, points, faces, colours, sway, what):
        self.name, self.points, self.faces, self.colours, self.sway, self.what = name, points, faces, np.clip(colours, 0, 1), sway, what

    def skin(self):
        from aquarium.tools import scene_film as F
        return F.Plain(self.points, self.faces, self.colours)


# ---------------------------------------------------------------------------------------------------------------- a sea fan

FANS = ((_lin(128, 58, 132), _lin(222, 190, 220)), (_lin(196, 128, 36), _lin(250, 226, 150)), (_lin(150, 50, 46), _lin(244, 200, 176)), (_lin(110, 66, 140), _lin(216, 196, 230)))      # its flesh, its polyps


def _grow(centre, r, foot, rng, step=.0052, reach=.030):
    """A fan's branches, as such a fan grows: into the room that no branch has yet, each new tip from the nearest twig, all in one plane. Nodes and each one's parent."""
    n = int(900 * r[0] * r[1] / .046)
    q = rng.uniform(-1, 1, (n * 2, 2))
    q = q[(q ** 2).sum(1) < 1][:n]
    q[:, 0] *= .72 + .28 * np.clip(q[:, 1] + 1, 0, 1)                      # narrower at its foot
    goal = np.asarray(centre)[:2] + q * r[:2]
    X, parent = [np.asarray(foot, float)[:2]], [-1]
    while np.linalg.norm(X[-1] - (np.asarray(centre)[:2] - [0, r[1]])) > step * 1.2 and X[-1][1] < centre[1] - r[1]:      # the stem
        X.append(X[-1] + step * _unit(np.asarray(centre)[:2] - [0, .9 * r[1]] - X[-1]) + rng.normal(0, .0003, 2))
        parent.append(len(X) - 2)
    alive = np.ones(len(goal), bool)
    for _ in range(400):
        P = np.array(X)
        d = np.linalg.norm(goal[alive][:, None] - P[None], axis=2)
        if not d.size:
            break
        near = d.argmin(1)
        far = d[np.arange(len(near)), near]
        pull = np.zeros_like(P)
        w = _unit(goal[alive] - P[near])
        close = far < max(reach, 1.2 * far.min())
        np.add.at(pull, near[close], w[close])
        tips = np.flatnonzero(np.abs(pull).sum(1) > 1e-9)
        if not len(tips):
            break
        grown = 0
        for i in tips:
            new = P[i] + step * _unit(_unit(pull[i]) + rng.normal(0, .16, 2))
            if np.linalg.norm(np.array(X) - new, axis=1).min() > .62 * step:
                X.append(new), parent.append(i)
                grown += 1
        gone = np.linalg.norm(goal[:, None] - np.array(X)[None], axis=2).min(1) < 1.25 * step
        alive &= ~gone
        if not grown or not alive.any():
            break
    return np.array(X), np.array(parent)


def fan(name, centre, r, foot, holds, seed):
    rng = np.random.default_rng(seed)
    X2, parent = _grow(centre, r, foot, rng)
    z = centre[2] + .006 * N.fbm(np.stack([X2[:, 0] / .05, X2[:, 1] / .05, 0 * X2[:, 0] + seed], 1), 2, seed) * np.clip((X2[:, 1] - foot[1]) / .05, 0, 1)
    X = np.column_stack([X2, z])
    load = np.ones(len(X)) * .0
    kids = np.bincount(parent[1:], minlength=len(X))
    load[kids == 0] = 1.0
    for i in range(len(X) - 1, 0, -1):                                    # a branch is as thick as all it carries
        load[parent[i]] += load[i]
    rad = np.clip(.00105 * load ** .37, .00105, .0085)
    # its branches as lines: from each fork or tip back to the fork before
    lines, radii = [], []
    ends = [i for i in range(len(X)) if kids[i] != 1]
    for e in ends:
        run = [e]
        while parent[run[-1]] >= 0:
            run.append(parent[run[-1]])
            if kids[run[-1]] != 1:
                break
        if len(run) > 1:
            lines.append(X[run[::-1]]), radii.append(np.minimum(rad[run[::-1]], rad[run[1]] * 1.25 if len(run) > 1 else 1))
    for h in holds:                                                       # the twig a seahorse holds: out of the nearest branch, through the hold and a little past it
        h = np.asarray(h, float)
        d = np.linalg.norm(X - h, axis=1) + .02 * (rad < .0015)
        a = X[np.argmin(d)]
        across = np.array([np.sign(h[0] - centre[0]) or 1.0, .35, .25])
        lines.append(np.stack([a, a + .55 * (h - a) + [0, .004, 0], h - .010 * _unit(across), h, h + .012 * _unit(across), h + .026 * _unit(across + [0, .5, .1])]))
        radii.append(np.array([.0026, .0024, .0022, .0021, .0018, .0010]))
    flesh, polyp = FANS[seed % len(FANS)]
    P, F, C, S, n = [], [], [], [], 0
    top = max(centre[1] + r[1] - foot[1], .01)
    for l, w in zip(lines, radii):
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
        m = max(int(s[-1] / .0011), 3)
        g = np.linspace(0, s[-1], m)
        x = np.stack([np.interp(g, s, l[:, k]) for k in range(3)], 1)
        x[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4
        ww = np.interp(g, s, w)
        ww[-1] *= .25
        q, way, f = tubes(x[None], ww[None], 8)
        q, way = q[0], way[0]
        k = N.worley(q.reshape(-1, 3) / .0016, seed + 5)[0].reshape(m, 8)      # its polyps: little pale stars, about 2 mm apart, that stand out of it
        star = N.smoothstep(.40, .16, k)
        q = q + way * (.00060 * star + .00025 * N.fbm(q / .004, 2, seed + 6))[..., None]
        c = np.broadcast_to(flesh, q.shape) * (1 + .30 * N.fbm(q / .008, 2, seed + 7))[..., None]
        c = _mix(c, polyp, .42 * star)
        P.append(q.reshape(-1, 3)), F.append(f + n), C.append(c.reshape(-1, 3))
        u = np.clip((q[..., 1] - foot[1]) / top, 0, 1)
        S.append(np.stack([.35 * u ** 1.6, np.full(u.shape, .5)], -1).reshape(-1, 2))
        n += q.shape[0] * 8
    return Piece(name, np.concatenate(P), np.concatenate(F), np.concatenate(C), np.concatenate(S), "a sea fan, with a twig through every perch the scene file has on it")


# ---------------------------------------------------------------------------------------------------------------- weed

def weed(name, centre, r, seed, holds=()):
    """A clump of ribbon blades, each folded a little along its middle, curling over at the tip. `holds`: perches in it: a tougher,
    narrow blade stands up through each, for a seahorse's tail."""
    rng = np.random.default_rng(seed)
    n, m = 34 + len(holds), 26
    s = np.linspace(0, 1, m)
    foot = np.stack([rng.uniform(-1, 1, n) * r[0] * .5, np.full(n, -r[1]), rng.uniform(-1, 1, n) * r[2] * .7], 1)
    tall, turn = 2 * r[1] * rng.uniform(.45, 1.0, n), rng.uniform(0, 6.28, n)
    lean = np.stack([foot[:, 0] * .9 + rng.normal(0, .012, n), np.zeros(n), foot[:, 2] * .9 + rng.normal(0, .010, n)], 1)
    curl = rng.uniform(-.045, .045, (n, 2)) * (tall / .3)[:, None] ** .5
    line = (np.asarray(centre) + foot)[:, None] + lean[:, None] * s[None, :, None]
    line = line + np.stack([curl[:, :1] * s ** 3 + .004 * np.sin(5 * s + turn[:, None]), tall[:, None] * (s - .10 * s ** 4), curl[:, 1:] * s ** 3 + .004 * np.cos(4 * s + turn[:, None])], -1)
    wide = np.interp(s, [0, .10, .5, .85, .96, 1], [.45, .75, 1.0, .85, .45, .05])[None] * rng.uniform(.0030, .0050, n)[:, None]
    for i, h in enumerate(holds):                                         # the last blades are the ones that are held
        h, b = np.asarray(h, float), len(line) - 1 - i
        base = np.array([h[0] + .25 * (centre[0] - h[0]), centre[1] - r[1], h[2] + .5 * (centre[2] - h[2])])
        top = h[1] + .055 - base[1]
        at = (h[1] - base[1]) / top
        side = _unit(np.array([h[0] - base[0] + 1e-4, 0, h[2] - base[2]]))
        line[b] = base + (h - base) * [1, 0, 1] * np.minimum(s / at, 1.15)[:, None] ** 1.5 + np.stack([0 * s, top * s, 0 * s], 1) + side * (.012 * np.clip((s - at) / (1 - at), 0, 1) ** 2)[:, None]
        wide[b] = np.interp(s, [0, .10, .85, .97, 1], [.0022, .0024, .0021, .0014, .0002])
    across = _unit(np.stack([np.cos(turn), 0 * turn, np.sin(turn)], 1))
    v = np.linspace(-1, 1, 7)
    P, C, S, F, k = [], [], [], [], 0
    for face in (1, -1):
        t = np.gradient(line, axis=1)
        a = _unit(across[:, None] - t * (across[:, None] * t).sum(-1, keepdims=True) / np.maximum((t * t).sum(-1, keepdims=True), 1e-12))
        nrm = _unit(np.cross(a, t))
        Q = line[:, :, None] + v[None, None, :, None] * wide[:, :, None, None] * a[:, :, None] + ((v ** 2 * .35)[None, None] * wide[:, :, None] + face * .00018)[..., None] * nrm[:, :, None]
        old = rng.uniform(0, 1, n)[:, None, None]
        c = _mix(np.broadcast_to(_lin(88, 138, 40), Q.shape), _lin(170, 190, 70), N.smoothstep(.2, 1.0, s[None, :, None] + .6 * old - .4 + 0 * v))
        c = _mix(c, _lin(120, 96, 44), .7 * N.smoothstep(.80, 1.0, s[None, :, None] + .25 * old) + 0 * Q[..., 0])      # browned tips
        c = c * (1 - .16 * np.exp(-(v / .16) ** 2) + .12 * N.fbm(Q / .004, 2, seed))[..., None]
        i, j = np.meshgrid(np.arange(m - 1), np.arange(6), indexing="ij")
        q = np.stack([i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j, (i + 1) * 7 + j + 1], -1).reshape(-1, 4)
        f = np.concatenate([q[:, [0, 1, 2]], q[:, [1, 3, 2]]])
        f = f if face < 0 else f[:, ::-1]
        F.append((f[None] + (np.arange(n) * m * 7)[:, None, None]).reshape(-1, 3) + k)
        P.append(Q.reshape(-1, 3)), C.append(c.reshape(-1, 3))
        S.append(np.stack(np.broadcast_arrays(s[None, :, None] ** 1.4, (turn / 6.2832)[:, None, None] + 0 * v), -1).reshape(-1, 2))
        k += n * m * 7
    return Piece(name, np.concatenate(P), np.concatenate(F), np.concatenate(C), np.concatenate(S), "weed: ribbon blades that lean with the water")


# ---------------------------------------------------------------------------------------------------------------- coral heads

HEADS = {       # fingers, their length and radius (metres), how the tip swells and how it is shaped, flesh, tip
    "torch": (150, .040, .0022, 1.9, 1.0, _lin(104, 98, 46), _lin(196, 232, 150)),
    "hammer": (150, .030, .0021, 1.5, 2.3, _lin(92, 82, 60), _lin(150, 214, 168)),
    "polyps": (300, .0085, .0011, 1.5, 1.0, _lin(70, 120, 60), _lin(150, 236, 120))}


def head(name, centre, r, kind, seed):
    """A stony coral with its flesh out: a dome of fingers over a lump of stone."""
    rng = np.random.default_rng(seed)
    n, long_, thick, swell, bar, flesh, tip = HEADS[kind]
    g = np.arange(n) + .5                                                 # evenly over the dome's upper part
    up = 1 - g / n * (1.05 if kind != "polyps" else .85)
    az = g * 2.399963 + rng.normal(0, .18, n)
    way = np.stack([np.sqrt(np.maximum(1 - up ** 2, 0)) * np.cos(az), up, np.sqrt(np.maximum(1 - up ** 2, 0)) * np.sin(az)], 1)
    core = np.asarray(r) - (.8 * long_ if kind != "polyps" else .004)
    root = np.asarray(centre) + way * core
    m, s = 15, np.linspace(0, 1, 15)
    L = long_ * rng.uniform(.75, 1.15, n)
    drift = np.stack([rng.normal(-.25, .25, n), rng.normal(.1, .15, n), rng.normal(0, .25, n)], 1)      # all lean a little with the pump's water
    line = root[:, None] + (way[:, None] * s[None, :, None] + drift[:, None] * (s ** 2)[None, :, None]) * L[:, None, None]
    body = np.interp(s, [0, .6, .80, .90, .97, 1], [1.15, .80, .85, swell, swell * .75, .05])
    P, w, F = tubes(line, (body[None] * thick * rng.uniform(.85, 1.15, n)[:, None]), 9)
    if bar > 1:                                                           # a hammer's tip is a bar across the finger
        a = (P - line[:, :, None]) * (w @ np.array([1.0, 0, 0]))[..., None]
        k = N.smoothstep(.82, .90, s)[None, :, None, None]
        P = P + k * (bar - 1) * a
    c = _mix(np.broadcast_to(flesh, P.shape), tip, N.smoothstep(.80, .90, s)[None, :, None] + 0 * P[..., 0]) * (1 + .2 * N.fbm(P / .004, 2, seed))[..., None]
    c = c * np.interp(s, [0, .5, 1], [.35, .8, 1.0])[None, :, None, None]
    v, u = np.meshgrid(np.linspace(0, np.pi, 40), np.linspace(0, 2 * np.pi, 64, endpoint=False), indexing="ij")
    d = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1)
    Q = np.asarray(centre) + d * core * (1 + .10 * N.fbm(d * 3, 3, seed + 1))[..., None]
    i, j = np.meshgrid(np.arange(39), np.arange(64), indexing="ij")
    q = np.stack([i * 64 + j, i * 64 + (j + 1) % 64, (i + 1) * 64 + j, (i + 1) * 64 + (j + 1) % 64], -1).reshape(-1, 4)
    stone = np.broadcast_to(flesh * .55, Q.shape) * (1 + .4 * N.fbm(Q / .006, 2, seed + 2))[..., None]
    pts = np.concatenate([P.reshape(-1, 3), Q.reshape(-1, 3)])
    sway = np.concatenate([np.stack(np.broadcast_arrays(s[None, :, None] ** 1.6 * .6, rng.uniform(0, 1, n)[:, None, None] + np.zeros(9)), -1).reshape(-1, 2), np.zeros((Q.size // 3, 2))])
    return Piece(name, pts, np.concatenate([F, np.concatenate([q[:, [0, 1, 2]], q[:, [1, 3, 2]]]) + P.size // 3]), np.concatenate([c.reshape(-1, 3), stone.reshape(-1, 3)]), sway,
                 {"torch": "a torch coral's head", "hammer": "a hammer coral's head", "polyps": "a mat of star polyps"}[kind])


def branching(name, centre, r, seed):
    """A young stagshorn: short branches out of one foot, set with little cups, the growing tips pale."""
    rng = np.random.default_rng(seed)
    foot = np.asarray(centre) - [0, r[1], 0]
    lines, rad = [], []

    def grow(p, d, w, left):
        long_ = rng.uniform(.016, .026) * (1.0 if left else 1.25)
        x = p + np.linspace(0, 1, 10)[:, None] * d * long_ + (np.linspace(0, 1, 10) ** 2)[:, None] * np.array([0, .003, 0])
        lines.append(x), rad.append(np.linspace(w, w * .72, 10))
        if left:
            for _ in range(int(rng.integers(2, 4))):
                grow(x[-1] if rng.random() < .6 else x[6], _unit(d + rng.normal(0, .55, 3) + [0, .28, 0]), w * .76, left - 1)
    for a in np.linspace(0, 6.28, 7, endpoint=False):
        grow(foot + .010 * np.array([np.cos(a), 0, np.sin(a)]), _unit(np.array([.8 * np.cos(a), 1.0, .8 * np.sin(a)])), .0058, 2)
    m = 44
    g, h = np.linspace(0, 1, m), np.linspace(0, 1, 10)
    X = np.array([np.stack([np.interp(g, h, l[:, k]) for k in range(3)], 1) for l in lines])
    W = np.array([np.interp(g, h, w) for w in rad]) * np.interp(g, [0, .90, .97, 1], [1, 1, .72, .08])[None]
    P, way, F = tubes(X, W, 14)
    k = N.worley(P.reshape(-1, 3) / .0030, seed)[0].reshape(P.shape[:3])
    cup = N.smoothstep(.50, .22, k)
    P = P + way * (.0010 * cup - .0008 * N.smoothstep(.16, .05, k))[..., None]
    ends = np.array([l[-1][1] for l in lines])[:, None, None]
    c = _mix(np.broadcast_to(_lin(112, 74, 132), P.shape), _lin(222, 206, 236), .75 * N.smoothstep(.70, 1.0, g)[None, :, None] * (ends > np.median(ends)) + .30 * cup)
    c = c * (1 + .2 * N.fbm(P / .005, 2, seed + 1))[..., None]
    P = np.asarray(centre) + (P - centre) * 1.0
    return Piece(name, P.reshape(-1, 3), F, c.reshape(-1, 3), np.zeros((P.size // 3, 2)), "a young stagshorn coral")


def pieces(tank, k):
    """Everything that grows in tank k of the scene file (`tank` is its row). Kept until a number of the row, or this file, changes."""
    import hashlib
    from aquarium.tools import scene_film as F
    key = hashlib.sha1(repr([k, tank["solids"], tank.get("perches")]).encode()).hexdigest()[:10]

    def make():
        for p in _pieces(tank, k):
            yield from ((f"{p.name}|{p.what}|{a}", getattr(p, a)) for a in ("points", "faces", "colours", "sway"))
    d = F.kept(f"home_reef_garden_{key}", lambda: dict(make()), __file__)
    names = dict.fromkeys(tuple(q.split("|")[:2]) for q in d)
    return [Piece(n, *(d[f"{n}|{w}|{a}"] for a in ("points", "faces", "colours", "sway")), w) for n, w in names]


def _pieces(tank, k):
    out, solids, holds = [], tank["solids"], [p["at"] for p in tank.get("perches", [])]
    fans = [(n, q) for n, q in enumerate(solids) if q["kind"] == "fan" and q["shape"] == "e"]
    owner = [min(fans, key=lambda f: np.linalg.norm((np.array(h) - f[1]["at"]) / (np.array(f[1]["r"]) + .03)))[0] if fans else -1 for h in holds]
    on = [np.linalg.norm((np.array(h) - solids[o]["at"])[:2] / (np.array(solids[o]["r"][:2]) + .02)) < 1.05 for h, o in zip(holds, owner)] if fans else []
    letters = iter("ABCDEFGH")
    for n, q in fans:
        stem = min((s for s in solids if s["kind"] == "fan" and s["shape"] == "p"), key=lambda s: abs(s["at"][0] - q["at"][0]))
        out.append(fan(f"Fan{next(letters)}", np.array(q["at"], float), np.array(q["r"], float), np.array(stem["at"], float) - [0, .02, 0], [h for h, o, y in zip(holds, owner, on) if o == n and y], 3 + n))
    letters = iter("ABCDEFGH")
    for n, q in enumerate(solids):
        if q["kind"] == "plant":
            mine = [h for h, y in zip(holds, on) if not y and np.linalg.norm((np.array(h) - q["at"]) / (np.array(q["r"]) + .05)) < 1.3]
            out.append(weed(f"Weed{next(letters)}", np.array(q["at"], float), np.array(q["r"], float), 40 + n, mine))
    for n, q in enumerate(solids):
        if q["kind"] == "coral":
            c, r = np.array(q["at"], float), np.array(q["r"], float)
            kind = next((w for w in ("torch", "hammer", "polyps") if w in q["is"]), None)
            out.append(head(kind.capitalize(), c, r, kind, 60 + n) if kind else branching("Stagshorn", c, r, 60 + n))
    return out

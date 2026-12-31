"""The south pool's basking log as one piece of weathered wood: shape, colour, relief, roughness (24 Dec 2026, Run 2, stage "shapes").

The log is part of the turtles' motion: its lip, its crosswise root butt and its two prongs are what they hang on, tip over and push from. So its shape is
not drawn here again: it is read from the scene's file (aquarium/scene/terrarium.json, tank 0, solids: the log, its run up to the bank, the butt, two prongs, a
broken limb), melted together where they meet, and roughened by no more than `ROUGH` (6 mm).

How: each capsule is a tube of points; each point goes out from its tube's middle line to the surface of all the capsules melted together, so two tubes
lie on one another where they join, and the wood's look at a place is a mix of the looks of the tubes near it, taken in space. The joins do not show.
What a tube's own skin looks like is laid out flat, along it and round it: a scan of weathered wood (Poly Haven's rough_wood, CC0; two offset copies, so that it
does not repeat to the eye) with the grain bent round knots of our own, shreds of bark; the ends have rings and splits, and the butt's near end is rotted hollow. Height
over the water paints the wet foot, the algae, the tide mark.
Photographs: the film (2AKQH7Fr4wk), turtle_015, turtle_inat_015, _014, _003.

    log(n) -> {"points", "faces", "uv", "maps"}        points in the enclosure's frame (x right, y up from the pane's middle, z = 0 the glass)
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from aquarium.service.world import terrarium_set as TS
from aquarium.tools import terrarium_sketch as S
from aquarium.tools.common import workspace
from aquarium.tools.terrarium_draw import mix, noise, ramp

SURFACES = workspace() / "assets" / "terrarium" / "surfaces"      # Poly Haven, CC0: SOURCES.json there

ROUGH = .006
MELT = .045                                             # metres: how softly two pieces run into one another
#        name    from the sketch's solids      box on the sheet          points along, round
PIECES = (("log", (0.0, 0.0, .50, .62), 300, 168), ("bank", (.50, .46, .90, .74), 130, 120), ("butt", (.50, 0.0, 1.0, .46), 210, 168),
          ("prong1", (0.0, .62, .22, 1.0), 130, 72), ("prong2", (.22, .62, .44, 1.0), 130, 72), ("limb", (.44, .74, .62, 1.0), 110, 52))
GUT = .004


MOST = 4096                                              # texels of a scan that are read; the sheets of the rounds set it lower: memory


@functools.lru_cache
def scan(name, mm):
    """A scanned surface: colour (linear) and relief in metres about its middle, `mm` its whole depth in millimetres. Both run round at their edges."""
    from PIL import Image
    im = Image.open(SURFACES / f"{name}_diffuse.jpg").convert("RGB")
    im = im.resize((min(im.width, MOST), min(im.height, MOST)), Image.LANCZOS) if max(im.size) > MOST else im
    c = np.asarray(im, np.float32) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    d = np.asarray(Image.open(SURFACES / f"{name}_displacement.png").resize(c.shape[1::-1]), np.float32)
    d = d[..., 0] if d.ndim == 3 else d
    d = d / (65535 if d.max() > 255 else 255)
    return c.astype(np.float32), ((d - np.median(d)) * mm / 1000).astype(np.float32)


def level():
    """The waterline, metres from the middle of the glass."""
    return TS.level(S.SCENE, S.panes()[S.SCREENS[0]]["height"])


@functools.lru_cache
def enclosure(k):
    return TS.Enclosure(S.SCENE["tanks"][k], level())


@functools.lru_cache
def capsules():
    """The log's six capsules, in PIECES' order: the scene file's first six solids of the south tank (named there)."""
    c = enclosure(0).solids(False)[:6]
    order = (0, 1, 2, 3, 4, 5)
    out = []
    for i in order:
        a, b = c[i]["a"], c[i]["b"]
        t = (b - a) / np.linalg.norm(b - a)
        up = np.array([0, 1.0, 0]) if abs(t[1]) < .9 else np.array([0, 0, 1.0])
        x = np.cross(up, t)
        x /= np.linalg.norm(x)
        out.append(dict(a=a, b=b, r=float(c[i]["r"]), t=t, x=x, y=np.cross(t, x), long=float(np.linalg.norm(b - a))))
    return out


def _local(P, c):
    """(distance outside the capsule, place along its skin from one end's pole to the other's 0..1, angle round it 0..1)"""
    q = P - c["a"]
    s = q @ c["t"]
    o = q - np.clip(s, 0, c["long"])[..., None] * c["t"]
    d = np.linalg.norm(o, axis=-1)
    ang = np.arctan2(o @ c["x"], -(o @ c["y"])) / (2 * np.pi) + .5                                # 0 (the seam) along the top, .5 underneath
    r = c["r"]
    whole = c["long"] + np.pi * r
    end = np.arcsin(np.clip((s - np.clip(s, 0, c["long"])) / np.maximum(d, 1e-6), -1, 1)) * r        # over the rounded ends: along the arc
    return d - r, (np.pi * r / 2 + np.clip(s, 0, c["long"]) + end) / whole, ang


def _weights(D):
    """How much of each piece's look a place has."""
    w = np.exp(-(D - D.min(0)) / (MELT * .22))
    return w / w.sum(0)


def _melted(P):
    D = np.stack([_local(P, c)[0] for c in capsules()])
    m = D.min(0)
    return m - MELT * .30 * np.log(np.exp(-(D - m) / (MELT * .30)).sum(0))


# ---------------------------------------------------------------------------------------------------------------- one piece's own skin

class Skin:
    """A piece's look drawn flat: rows along it (both rounded ends counted), columns round it."""

    def __init__(self, k, n):
        c = capsules()[k]
        name = PIECES[k][0]
        rng = np.random.default_rng(700 + k)
        r, whole = c["r"], c["long"] + np.pi * c["r"]
        px = n                                           # texels a metre
        h, w = int(whole * px), int(2 * np.pi * r * px)
        self.shape = (h, w)
        W = (False, True)
        mm = px / 1000
        v, u = np.meshgrid((np.arange(h) + .5) / h * whole, (np.arange(w) + .5) / w * 2 * np.pi * r, indexing="ij")
        big = noise((h, w), (260 * mm, 90 * mm), rng, W)
        mid = noise((h, w), (80 * mm, 40 * mm), rng, W)
        # knots: the grain is bent round them
        bend, knot = np.zeros((h, w)), np.zeros((h, w))
        girth = 2 * np.pi * r
        for _ in range({"log": 5, "bank": 2, "butt": 4, "limb": 2}.get(name, 1)):
            kv, ku, kr = rng.uniform(.18, .82) * whole, rng.uniform(.15, .85) * girth, rng.uniform(.10, .20) * r + .004
            du = (u - ku + girth / 2) % girth - girth / 2
            q = np.hypot((v - kv) / 1.7, du) / kr
            knot = np.maximum(knot, np.exp(-(q / .95) ** 4))
            bend += np.sign(du) * kr * 1.1 * np.exp(-(q / 2.1) ** 2) * np.minimum(np.abs(du) / kr * 2, 1)
        wander = .012 * big + .004 * mid + bend + .10 * r * np.sin(v / whole * 5 + k)                          # and wanders and twists

        wood, deep = scan("rough_wood", 12)
        n0 = len(wood)
        times = max(round(girth / .45), 1)               # whole copies round it; along it the same scale
        tile = girth / times

        def lay(m, shift, flip):
            x = ((u + wander) / tile + shift[0]) % 1 * n0
            y = (v / tile * (-1 if flip else 1) + shift[1]) % 1 * n0
            q = np.concatenate([m, m[:, :1]], 1)
            q = np.concatenate([q, q[:1]], 0)
            return map_coordinates(q, [y, x], order=1) if m.ndim == 2 else np.stack([map_coordinates(q[..., i], [y, x], order=1) for i in range(3)], -1)
        g = np.random.default_rng(40 + k)
        s1, s2 = g.uniform(0, 1, 2), g.uniform(0, 1, 2)
        which = ramp(-.35, .35, big * .8 + .5 * mid)     # where the second copy shows
        c_ = mix(lay(wood, s1, False), lay(wood, s2, True), which)
        d_ = mix(lay(deep, s1, False), lay(deep, s2, True), which)
        c_ = c_ * np.array([1.50, 1.36, 1.16]) * (1 + .10 * big + .07 * mid)[..., None]
        pits = noise((h, w), (4 * mm, 3 * mm), rng, W)
        barky = noise((h, w), (16 * mm, 7 * mm), rng, W)
        torn = noise((h, w), (34 * mm, 4 * mm), rng, W)  # what is left of the bark comes off in long torn strips, never in a clean outline
        bark = ramp(.62, .72, .8 * big + .45 * mid + .42 * torn + .12 * barky - {"log": .70, "bank": .10, "butt": .90}.get(name, .9))
        lip = np.clip(bark * (1 - bark) * 4, 0, 1)
        ring = np.sin(26 * knot)
        self.relief = d_ * (1 - .8 * bark) + bark * (.0030 + .0016 * np.abs(barky) + .0004 * pits) + knot * (.0018 + .0006 * ring)
        c_ = mix(c_, np.array([.105, .072, .046]) * (1 + .25 * barky + .12 * pits)[..., None], .82 * bark)
        c_ = c_ * (1 - .55 * lip * ramp(-.5, .5, mid))[..., None]
        c_ = mix(c_, np.array([.100, .070, .046]) * (1 + .3 * ring)[..., None], .60 * knot)
        # splits along the grain, open and dark, and the rotten lower side of the two thick pieces
        thick = name in ("log", "butt")
        a_ = -np.cos((u / girth - .5) * 2 * np.pi)         # 1 on top, -1 underneath
        split = np.zeros((h, w))
        for _ in range(9 if thick else 4):
            ku, k0, kl = rng.uniform(.08, .92) * girth, rng.uniform(.05, .8) * whole, rng.uniform(.10, .38)
            wide = (rng.uniform(.0016, .0040) if thick else .0012) * np.clip(np.sin(np.pi * np.clip((v - k0) / kl, 0, 1)), 0, 1) ** .6
            du = np.abs((u + wander * .8 + .0035 * mid + .0012 * barky - ku + girth / 2) % girth - girth / 2)
            split = np.maximum(split, ramp(1.25, .55, du / np.maximum(wide, 1e-5)) * (wide > 1e-4))
        self.relief = self.relief - .0065 * split
        c_ = c_ * (1 - .82 * split)[..., None]
        grey = c_.mean(-1, keepdims=True) * np.array([1.20, 1.13, 1.02]) * 1.16
        c_ = mix(c_, grey, (.55 * ramp(.0, .8, a_ + .25 * big) * (1 - bark))[..., None] * np.ones(3))                    # the sun side, weathered grey
        rot = ramp(.10, -.45, a_ + .30 * big + .16 * mid) if thick else np.zeros((h, w))
        crumb = .6 * noise((h, w), (26 * mm, 5 * mm), rng, W) + .5 * noise((h, w), (7 * mm, 5 * mm), rng, W)      # rotten wood breaks in little bricks along the grain
        self.relief = self.relief + rot * (.0022 * crumb - .0015)
        c_ = mix(c_, np.array([.095, .052, .028]) * (1 + .30 * crumb + .15 * pits)[..., None], .62 * rot)
        dull = np.zeros((h, w))                          # the hollow: rotten, never a shine
        self.end = np.zeros((h, w))                      # metres the ends are broken back
        # the two ends: rings, splits running out from the middle, and the butt's near one is rotten
        for pole, end in ((0.0, v), (1.0, whole - v)):
            q = end / (np.pi * r / 2)                    # 0 the pole .. 1 where the side begins
            if (q < 1).any():
                # a broken end, not a sawn one: bundles of fibre snapped at different depths, the splits running out from the middle; dark and hollow inside the butt
                th = u / r
                px_, py_ = q * r * np.cos(th) + .004 * mid, q * r * np.sin(th) + .004 * big
                g2 = np.random.default_rng(60 + k)
                m = max(int((r / .0055) ** 2 * 1.6), 16)
                seeds = g2.uniform(-1.15 * r, 1.15 * r, (m, 2))
                near, ids = cKDTree(seeds).query(np.stack([px_.ravel(), py_.ravel()], 1), k=2)
                own = g2.normal(0, 1, m)[ids[:, 0]].reshape(h, w)
                flat = np.stack([(px_ / (1.2 * r) + 1) / 2 * 399, (py_ / (1.2 * r) + 1) / 2 * 399])          # across the face, not round its middle: no rays
                across = lambda size: map_coordinates(noise((400, 400), max(size / (2.4 * r) * 400, 1), g2), flat, order=1, mode="nearest")      # noqa: E731
                crumb_, pits_ = across(.010), across(.0035)
                gap = ramp(.0, .0011, (near[:, 1] - near[:, 0])).reshape(h, w)
                face = ramp(.72, .60, q + .05 * mid + .03 * own)
                star = ramp(.955, 1.0, np.cos(th * 4 + 1.9 * big + .8 * mid + k)) * ramp(.05, .3, q) * ramp(.8, .5, q)
                e = mix(np.array([.185, .135, .088]), np.array([.085, .060, .040]), ramp(-1.2, 1.6, own + .6 * mid)) * (1 + .18 * pits_ + .16 * crumb_)[..., None]
                e = e * (.72 + .28 * gap)[..., None] * (1 - .8 * star)[..., None]
                er = .0009 * own + .0009 * pits_ + .0012 * crumb_ - .0009 * (1 - gap) - .005 * star
                back = (.007 if name == "butt" and pole == HOLLOW_END else .0018) * gaussian_filter(own, .0016 * n, mode="nearest") * face
                if name == "butt" and pole == HOLLOW_END:
                    hole = ramp(.50, .36, q + .09 * mid + .05 * np.sin(th * 3 + 1) + .03 * own)
                    e, er = mix(e, np.array([.020, .013, .009]), .92 * hole), er * (1 - .75 * hole)
                    dull = np.maximum(dull, hole)
                    back = back + HOLLOW * ramp(.50, .22, q + .07 * mid + .05 * np.sin(th * 3 + 1))
                self.end = self.end + back
                c_, self.relief = mix(c_, e, face), self.relief * (1 - face) + er * face
        self.color = np.clip(c_, 0, 1)
        self.rough = np.clip(.72 + .05 * mid - .06 * knot, .4, .95) + 1.5 * dull
        # what the shape itself takes of it: only what a point of the mesh can hold
        self.lump = np.clip(.45 * big + .35 * mid, -1.6, 1.6) * .5 + .5 * bark + np.clip(d_ / .007, -1.4, .5) - 1.3 * split - rot * (.5 + 1.1 * np.clip(mid, 0, 1.5))

    def at(self, v, u, what):
        m = getattr(self, what)
        y, x = np.clip(v, 0, 1) * self.shape[0] - .5, u % 1 * self.shape[1] - .5
        x = np.where(x < 0, x + self.shape[1], x)
        one = lambda a: map_coordinates(np.concatenate([a, a[:, :2]], 1), [y, x], order=1, mode="nearest")      # noqa: E731
        return one(m) if m.ndim == 2 else np.stack([one(m[..., i]) for i in range(3)], -1)


HOLLOW_END = 0.0                                         # the butt runs away from the glass: its first end faces the room
CUT = .62                                                # where an end is broken off: this share of the radius beyond the last middle point
HOLLOW = .085                                            # metres deep


def _looks(P, skins, what):
    """A quality of the wood at places P (m x 3): the mix of the pieces' own."""
    L = [_local(P, c) for c in capsules()]
    w = _weights(np.stack([x[0] for x in L]))
    out = 0
    for k, (_, v, u) in enumerate(L):
        use = np.flatnonzero(w[k] > .004)
        if not len(use):
            continue
        val = skins[k].at(v[use], u[use], what)
        full = np.zeros((len(P),) + val.shape[1:])
        full[use] = val * (w[k][use] if val.ndim == 1 else w[k][use, None])
        out = out + full
    return out


def _surface(k, v, u, skins, bumps=True):
    """Points on the melted surface that belong to piece k at (v along its skin 0..1, u round it 0..1). -> (points, how much each is that piece's own)"""
    c = capsules()[k]
    r, whole = c["r"], c["long"] + np.pi * c["r"]
    s = v * whole - np.pi * r / 2
    core = np.clip(s, 0, c["long"])
    tip = np.clip((s - core) / r, -np.pi / 2, np.pi / 2)
    a = (u - .5) * 2 * np.pi
    out = np.cos(tip)[..., None] * (np.sin(a)[..., None] * c["x"] - np.cos(a)[..., None] * c["y"]) + np.sin(tip)[..., None] * c["t"]
    axis = c["a"] + core[..., None] * c["t"]
    shape = out.shape[:-1]
    out, axis = out.reshape(-1, 3), axis.reshape(-1, 3)
    d = np.full(len(out), r)
    for _ in range(12):                                  # outward to where the melted distance is nothing
        d = np.clip(d - _melted(axis + out * d[:, None]) * .9, .6 * r, 1.5 * r)
    P = axis + out * d[:, None]
    W = _weights(np.stack([_local(P, q)[0] for q in capsules()]))[k]
    if bumps:
        lump = _looks(P, skins, "lump")
        P = P + out * (np.clip(lump, -2.8, 1.0) * ROUGH * min(1, r / .08))[:, None]
        # each end broken off short of the capsule's round one, on a slope (what is climbed on, the round's shoulder, stays)
        for sign, pole in ((-1, c["a"]), (1, c["b"])):
            beyond = sign * ((P - pole) @ c["t"])
            side = ((P - pole) @ c["x"]) * .22 + ((P - pole) @ c["y"]) * .30
            cut = CUT * r + side + (skins[k].at(v.reshape(-1), u.reshape(-1), "end") * -1)
            stop = np.where(beyond > 0, np.minimum(beyond, cut), beyond)
            P = P + c["t"] * (sign * (stop - beyond))[:, None]
        if abs(c["t"][0]) > .3:                          # and no wood goes through the tank's end wall: it is butted against it
            over = np.sign(P[:, 0]) * np.maximum(np.abs(P[:, 0]) - (S.HALF_W - .010), 0)
            P = P - c["t"] * (over / c["t"][0])[:, None]
        if r < .06:                                      # the thin ones are neither straight nor even
            own = ramp(.75, .98, W)
            t_ = v.reshape(-1)
            P = P + ((c["x"] * .34 * r) * np.sin(2 * np.pi * (1.35 * t_ + .17 * k))[:, None] + (c["y"] * .28 * r) * np.sin(2 * np.pi * (2.1 * t_ + .31 * k))[:, None]) * own[:, None]
    return P.reshape(*shape, 3), W.reshape(shape)


@functools.lru_cache(1)
def log(n=2048):
    """The whole log. `n`: the sheet's texels each way (4096 to keep: 2,300 a metre at the log's own scale; 2048 for the rounds)."""
    skins = [Skin(k, int(n * .56)) for k in range(6)]
    wl = level()
    P, F, UV, at = [], [], [], 0
    color, relief, rough = np.zeros((n, n, 3)), np.zeros((n, n)), np.full((n, n), .8)
    for k, (name, box, nv, nu) in enumerate(PIECES):
        v, u = np.meshgrid(np.linspace(0, 1, nv), np.linspace(0, 1, nu + 1), indexing="ij")
        p, w = _surface(k, v, u, skins)
        x0, y0, x1, y1 = box
        uv = np.stack([x0 + (x1 - x0) * (GUT + (1 - 2 * GUT) * u), y0 + (y1 - y0) * (GUT + (1 - 2 * GUT) * v)], -1)
        i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
        q = i * (nu + 1) + j
        a, b, c, d = q, q + 1, q + nu + 1, q + nu + 2
        f = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
        f = f[w.reshape(-1)[f].max(1) > .30]             # what lies inside another piece is not drawn
        c_ = p[:-1].mean((0, 1))
        A, B, C = (p.reshape(-1, 3)[f[:, m]] - c_ for m in range(3))
        if np.einsum("ij,ij->i", A, np.cross(B, C)).sum() < 0:
            f = f[:, ::-1]
        P.append(p.reshape(-1, 3)), F.append(f + at), UV.append(uv.reshape(-1, 2))
        at += p.size // 3
        # the sheet: every texel's place in space, and the wood's look there
        r0, r1, c0, c1 = round(y0 * n), round(y1 * n), round(x0 * n), round(x1 * n)
        tv = np.clip(((np.arange(r1 - r0) + .5) / (r1 - r0) - GUT) / (1 - 2 * GUT), 0, 1)
        tu = np.clip(((np.arange(c1 - c0) + .5) / (c1 - c0) - GUT) / (1 - 2 * GUT), 0, 1)
        for lo in range(0, len(tv), 256):                # in strips: memory
            vv, uu = np.meshgrid(tv[lo:lo + 256], tu, indexing="ij")
            q, _ = _surface(k, vv, uu, skins, False)
            q = q.reshape(-1, 3)
            sh = vv.shape
            rng = np.random.default_rng(9)
            c_, r_, g_ = _looks(q, skins, "color"), _looks(q, skins, "relief"), _looks(q, skins, "rough")
            y = (q[:, 1] - wl) + .010 * np.sin(q[:, 0] * 23) * np.sin(q[:, 2] * 31 + 1) + 3.0 * r_
            damp = ramp(.030, .004, y)                   # the wet foot of it
            c_ = c_ * (1 - .56 * damp)[:, None]
            green = ramp(.022, -.01, y) * ramp(-.0040, .0020, r_ + .0012 * np.sin(q[:, 0] * 90) * np.sin(q[:, 2] * 70))
            c_ = mix(c_, np.array([.050, .062, .022]), .62 * green)
            under = ramp(-.02, -.10, y)                  # deeper: brown silt lying on the upper sides
            c_ = mix(c_, np.array([.090, .070, .040]), .45 * under)
            tide = np.exp(-((y - .034) / .006) ** 2)
            c_ = mix(c_, np.array([.36, .34, .29]), .16 * tide)
            color[r0 + lo:r0 + lo + sh[0], c0:c1] = np.clip(c_, 0, 1).reshape(*sh, 3)
            relief[r0 + lo:r0 + lo + sh[0], c0:c1] = r_.reshape(sh)
            rough[r0 + lo:r0 + lo + sh[0], c0:c1] = np.minimum(g_ * (1 - .55 * damp), .95).reshape(sh)
    return {"points": np.concatenate(P), "faces": np.concatenate(F), "uv": np.concatenate(UV), "maps": {"color": color, "relief": relief, "rough": rough}}

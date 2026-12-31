"""The terrarium's two enclosures as plain grey solids through the real TVs, without Unreal: for arranging the set (24 Dec 2026).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_sketch [--width 640] [--empty] [--out x.jpg]

The TV's face IS the front glass of the tank (owner, 24 Dec): a glass box 1.65 m wide and 0.93 m high, exactly the picture, and DEPTH deep, dressed as
an Amazon riverbank with a pool over its bottom third. Its end walls start at the picture's edges; its lid lies along the top; its bed meets the glass at the
bottom. Nothing in front of or around the glass, no lamp in view. South (the left TV) has the boa and turtles; north (the right TV) turtles, fish and frogs. Rays from the
eye of somebody standing in front of that TV (owner, 24 Dec, 09:35; aquarium/service/panes.py), so both end walls show alike,
against flat walls, ellipsoids, capsules and a ground that is one height function per enclosure. Below the waterline a ray bends at the glass
as light does (1.33), so the pool is as deep and as wide as it will look; from above, the surface is a half mirror. Prints each window's shares.

Each enclosure has its own frame: u to the viewer's right from the middle of its pane, y up from the pane's middle, d back from the glass.
The glass lies in the pane's own plane (RETURN is 0). Every number of the layout, the water's height and the eye are aquarium/scene/terrarium.json's, read
through aquarium/service/world/terrarium_set.py (since the world stage, 24 Dec); here are only the greys and the stand-in animals.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as service_panes
from aquarium.service.world import base
from aquarium.service.world import terrarium_set as T
from aquarium.tools.common import renders

SCENE = base.read("terrarium")
SCREENS = tuple(t["screen"] for t in SCENE["tanks"])  # the left TV, the right TV
WATER_SHARE = SCENE["water_share"]                   # of the pane's height, from its bottom edge
EYE_BACK, EYE_DROP, EYE_STRENGTH = SCENE["eye_back"], SCENE["eye_drop"], SCENE["eye_strength"]       # what aquarium/service/panes.py is given
RETURN = 0.0                                         # the glass is the pane: nothing between them (owner, 24 Dec)
HALF_W, HALF_H = 0.825, 0.464                        # the tank's front is the TV's picture
DEPTH = SCENE["tanks"][0]["shell"]["depth"]          # front to back, inside
N_WATER = 1.33
MURK = 0.85                                          # of a thing's light lost per metre of pool water (tea-coloured, clear)
VEIL = 0.13                                          # the water's own grey
FLOOR, WATER, SURFACE, SET, WALL, RIM, ANIMAL, LAMP, SECTION, LID = T.FLOOR, T.WATER, T.SURFACE, T.SET, T.WALL, T.RIM, T.ANIMAL, T.LAMP, T.SECTION, T.LID
ALBEDO = {FLOOR: .40, SET: .33, WALL: .60, RIM: .07, ANIMAL: .78, LAMP: 1.0, SECTION: .22, LID: .30}

# ---------------------------------------------------------------------------------------------------------------------------------------
# The layout. One record per enclosure; `side` only says which way the first layout leaned (`place` uses it).

def _tank(k: int, side: int) -> dict:
    t = SCENE["tanks"][k]
    return {"name": t["about"], "side": side, "tank": t, "back": t["shell"]["depth"], "ceiling": HALF_H, "left": (-HALF_W, -HALF_W), "right": (HALF_W, HALF_W),
            "lamps": [(tuple(p[:3]), p[3]) for p in t["lamps"]], "deep": t["ground"]["deep"]}


SOUTH, NORTH = _tank(0, -1), _tank(1, 1)
_cap, _ell, _quad = T.cap, T.ell, T.quad


def place(e, wl, u, h, d):
    """A place given for the first, bigger enclosure (1.45 to 1.60 m deep, its far wall splayed) in this tank: what stood far back comes forward, and the
    sides come in with the walls. `h` is above the waterline."""
    deep = 1.45 if e is SOUTH else 1.60
    far = max(d, 0.0) / deep
    wall = (0.92 + 0.30 * far) if u * e["side"] > 0 else 0.92 + 0.08 * far
    d2 = d if d <= 0.5 else 0.5 + (d - 0.5) * (DEPTH - 0.04 - 0.5) / (deep - 0.05 - 0.5)
    return np.array([u if abs(u) < 0.7 else np.sign(u) * (0.7 + (abs(u) - 0.7) * (HALF_W - 0.7) / max(wall - 0.7, 0.05)), wl + min(h, HALF_H - wl), -d2])


def _turtle(at, yaw=0.0, pitch=0.0, size=0.36):
    """A stand-in: a shell `size` long, a head on a short neck. `at` is the middle of the shell."""
    at = np.array(at, float)
    f = np.array([np.cos(yaw) * np.cos(pitch), np.sin(pitch), -np.sin(yaw) * np.cos(pitch)])
    return [_ell(at, (size / 2, size * 0.19, size * 0.38), ANIMAL, yaw, pitch),
            _cap(at + f * size * 0.42, at + f * size * 0.62 + (0, size * 0.04, 0), size * 0.055, ANIMAL)]


def _coil(mid, along, radius, tube, n=14):
    """The boa at rest: loops laid over a branch that runs along `along`, hanging lower at each side, the head in the middle."""
    mid, along = np.array(mid, float), np.array(along, float) / np.linalg.norm(along)
    side = np.cross((0, 1, 0), along)
    out = []
    for k, (rad, lift) in enumerate(((radius, 0.0), (radius * 0.70, tube * 1.1), (radius * 0.40, tube * 2.0))):
        pts = []
        for a in np.linspace(0, 2 * np.pi, n + 1):
            off = rad * np.sin(a)
            pts.append(mid + along * rad * np.cos(a) + side * off + (0, lift + tube - 0.45 * off * off / max(radius, 1e-6), 0))
        out += [_cap(p, q, tube * (1 - 0.1 * k), ANIMAL) for p, q in zip(pts[:-1], pts[1:])]
    out.append(_ell(mid + (0, tube * 3.3, 0) + along * 0.02, (tube * 1.5, tube * 0.8, tube * 1.0), ANIMAL))
    return out


def _fish(at, n, spread, size, seed):
    rng = np.random.default_rng(seed)
    return [_ell(np.array(at) + rng.uniform(-1, 1, 3) * spread, (size / 2, size * 0.42, size * 0.12), ANIMAL, rng.uniform(-0.5, 0.5)) for _ in range(n)]


def solids(e: dict, wl: float, animals: bool = True) -> list[dict]:
    """Everything but the ground, in the enclosure's own frame (u, y, -d). The animals are the sketch's stand-ins."""
    def at(u, h, d):                                 # h above the waterline, a place of the first, bigger layout
        return place(e, wl, u, h, d)
    B, C = e["back"], e["ceiling"]
    (l0, l1), (r0, r1) = e["left"], e["right"]
    low = wl - e["deep"] - 0.3
    out = [_quad((l0, low, 0), (l1 - l0, 0, -B), (0, C - low, 0)), _quad((r0, low, 0), (r1 - r0, 0, -B), (0, C - low, 0)),
           _quad((l1, low, -B), (r1 - l1, 0, 0), (0, C - low, 0)), _quad((l1, C, 0), (r1 - l1, 0, 0), (0, 0, -B), LID)]
    out += T.Enclosure(e["tank"], wl).solids()
    if e is SOUTH:
        if animals:
            out += _coil(at(-0.36, 0.36 + 0.036, 0.845), (1.34, -0.03, 0.50), 0.14, 0.032)
            out += _turtle(at(0.44, 0.236, 0.446), yaw=0.13, pitch=0.15)                                 # basking, up on the log
            out += _turtle(at(-0.30, 0.03, 0.347), yaw=0.13, pitch=0.75)                               # half out, hanging on the log's lip
            out += _turtle(at(-0.62, -0.11, 0.62), yaw=2.6, pitch=0.25, size=0.30)                      # in the cove, coming up for air
            out += _fish(at(-0.42, -0.14, 0.40), 12, (0.26, 0.06, 0.14), 0.05, 35)                      # tetras (the owner's line has none here)
    else:
        if animals:
            out += _turtle(at(0.50, 0.105, 0.82), yaw=-0.5, pitch=0.12)                                 # on the beach
            out += _turtle(at(0.47, 0.01, 0.56), yaw=-1.25, pitch=0.30, size=0.40)                      # walking out, half in the water
            out += _turtle(at(-0.52, -0.22, 0.34), yaw=0.2, pitch=-0.1, size=0.33)                      # swimming
            out += _fish(at(0.02, -0.24, 0.52), 10, (0.30, 0.09, 0.20), 0.13, 31)                       # silver dollars
            out += _fish(at(-0.40, -0.08, 0.90), 16, (0.30, 0.05, 0.16), 0.05, 33)                      # tetras under the roots
            out += [_ell(at(0.98, 0.19, 0.70), (0.022, 0.016, 0.018), ANIMAL), _ell(at(0.72, 0.245, 0.36), (0.022, 0.016, 0.018), ANIMAL)]  # frogs
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------
# Rays


def _hit(pr: dict, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(metres along each ray, the surface's normal there); inf where it misses."""
    t = np.full(len(o), np.inf)
    n = np.zeros_like(o)
    if pr["k"] == "quad":
        nn = np.cross(pr["e1"], pr["e2"])
        nn /= np.linalg.norm(nn)
        den = d @ nn
        with np.errstate(divide="ignore", invalid="ignore"):
            tt = ((pr["p"] - o) @ nn) / den
        q = o + tt[:, None] * d - pr["p"]
        a, b = (q @ pr["e1"]) / (pr["e1"] @ pr["e1"]), (q @ pr["e2"]) / (pr["e2"] @ pr["e2"])
        ok = (tt > 1e-5) & (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)
        t[ok] = tt[ok]
        n[:] = nn
        n[den > 0] *= -1
    elif pr["k"] == "ell":
        oo, dd = ((o - pr["c"]) @ pr["rot"]) / pr["r"], (d @ pr["rot"]) / pr["r"]
        a, b, c = (dd * dd).sum(1), (oo * dd).sum(1), (oo * oo).sum(1) - 1
        h = b * b - a * c
        ok = h > 0
        tt = (-b[ok] - np.sqrt(h[ok])) / a[ok]
        good = tt > 1e-5
        i = np.flatnonzero(ok)[good]
        t[i] = tt[good]
        n[i] = ((oo[i] + tt[good, None] * dd[i]) / pr["r"]) @ pr["rot"].T
    else:
        ba, oa = pr["b"] - pr["a"], o - pr["a"]
        baba, bard, baoa, rdoa, oaoa = ba @ ba, d @ ba, oa @ ba, (d * oa).sum(1), (oa * oa).sum(1)
        A, Bq, Cq = baba - bard * bard, baba * rdoa - baoa * bard, baba * oaoa - baoa * baoa - pr["r"] ** 2 * baba
        h = Bq * Bq - A * Cq
        ok = (h >= 0) & (np.abs(A) > 1e-12)
        tt = np.where(ok, (-Bq - np.sqrt(np.maximum(h, 0))) / np.where(ok, A, 1), np.inf)
        y = baoa + tt * bard
        body = ok & (y > 0) & (y < baba) & (tt > 1e-5)
        t[body] = tt[body]
        for end, yy in ((pr["a"], y <= 0), (pr["b"], y >= baba)):       # the rounded ends
            oc = o - end
            b2, c2 = (d * oc).sum(1), (oc * oc).sum(1) - pr["r"] ** 2
            h2 = b2 * b2 - c2
            cap = ok & yy & (h2 > 0)
            t2 = -b2 - np.sqrt(np.maximum(h2, 0))
            cap &= (t2 > 1e-5) & (t2 < t)
            t[cap] = t2[cap]
        i = np.isfinite(t)
        pa = o[i] + t[i, None] * d[i] - pr["a"]
        n[i] = pa - np.clip(pa @ ba / baba, 0, 1)[:, None] * ba
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return t, n / np.maximum(ln, 1e-12)


class Room:
    """One enclosure: its solids, its ground, its waterline."""

    def __init__(self, e: dict, wl: float, animals: bool = True):
        self.e, self.wl = e, wl
        self.solids, self.set = solids(e, wl, animals), T.Enclosure(e["tank"], wl)

    def height(self, p: np.ndarray) -> np.ndarray:
        return self.set.height(p)

    def trace(self, o: np.ndarray, d: np.ndarray, surface: bool = False, limit: np.ndarray | None = None, ground: bool = True):
        """(t, class, normal) of the first thing each ray meets. `surface`: the water's top counts, for rays in air."""
        t = np.full(len(o), np.inf) if limit is None else limit.astype(float).copy()
        cls = np.full(len(o), -1)
        n = np.zeros_like(o)
        for pr in self.solids:
            tt, nn = _hit(pr, o, d)
            near = tt < t
            t[near], cls[near], n[near] = tt[near], pr["cls"], nn[near]
        if not ground:
            return t, cls, n
        # the ground: walk each ray to its first solid, find where it first goes under, close in
        reach = np.where(np.isfinite(t), t, 4.0)
        lo, found = np.zeros(len(o)), np.zeros(len(o), bool)
        steps = 56
        for k in range(1, steps + 1):
            tk = reach * k / steps
            p = o + tk[:, None] * d
            under = ~found & (p[:, 1] < self.height(p))
            lo = np.where(found | under, lo, tk)
            hi_new = under
            if k == 1:
                hi = np.where(hi_new, tk, reach)
            else:
                hi = np.where(hi_new, tk, hi)
            found |= under
        for _ in range(7):
            mid = (lo + hi) / 2
            p = o + mid[:, None] * d
            und = p[:, 1] < self.height(p)
            hi, lo = np.where(und, mid, hi), np.where(und, lo, mid)
        g = found & (hi < t)
        if g.any():
            p = o[g] + hi[g, None] * d[g]
            eps = 0.01
            hx = (self.height(p + (eps, 0, 0)) - self.height(p - (eps, 0, 0))) / (2 * eps)
            hz = (self.height(p + (0, 0, eps)) - self.height(p - (0, 0, eps))) / (2 * eps)
            nn = np.stack([-hx, np.ones(len(p)), -hz], 1)
            t[g], cls[g], n[g] = hi[g], FLOOR, nn / np.linalg.norm(nn, axis=1, keepdims=True)
        if surface:
            with np.errstate(divide="ignore", invalid="ignore"):
                ts = np.where(d[:, 1] < -1e-6, (self.wl - o[:, 1]) / d[:, 1], np.inf)
            top = (ts > 1e-5) & (ts < t)
            t[top], cls[top] = ts[top], SURFACE
            n[top] = (0, 1, 0)
        return t, cls, n

    def shade(self, p: np.ndarray, n: np.ndarray, cls: np.ndarray, wet: np.ndarray) -> np.ndarray:
        """Grey of each point: two lamps with their shadows, a little light from everywhere. `wet`: the point is under water."""
        e = self.e
        alb = np.zeros(len(p))
        for c, a in ALBEDO.items():
            alb[cls == c] = a
        wall = cls == WALL
        line = wall & (np.abs(p[:, 1] - self.wl) < 0.007)                 # the stain along the walls at the waterline
        seam = wall & (np.abs((-p[:, 2]) % 0.72 - 0.36) < 0.004) & (np.abs(n[:, 2]) < 0.6)   # the end walls are plain, with seams
        alb[line | seam] *= 0.6
        alb[wall & (p[:, 1] < self.wl)] *= 0.75
        out = 0.20 * (0.65 + 0.35 * n[:, 1])
        for k, ((u, y, dd), power) in enumerate(e["lamps"]):
            to = np.array([u, y - 0.03, -dd]) - p
            dist = np.linalg.norm(to, axis=1)
            to /= dist[:, None]
            cos = np.clip((n * to).sum(1), 0, 1)
            lit = cos > 0
            sh = np.ones(len(p))
            if lit.any() and k == 0:
                tt, cc, _ = self.trace(p[lit] + n[lit] * 2e-3, to[lit], limit=(dist * np.clip((e["ceiling"] - 0.004 - p[:, 1]) / (y - 0.03 - p[:, 1]), 0, 1))[lit], ground=False)     # the lid is a mesh: light comes through
                sh[np.flatnonzero(lit)[cc >= 0]] = 0.0
            out += power * cos * sh * 0.45 / (0.25 + dist * dist)
        out = alb * out * np.where(wet, 0.62, 1.0)
        lid = cls == LID                                                  # the mesh lid from below: dark bars, and the lamps' light in it where they stand above
        if lid.any():
            q = p[lid]
            bars = np.minimum(np.abs((q[:, 0] + .03) % .06 - .03), np.abs((-q[:, 2] + .03) % .06 - .03)) < .008
            glow = sum(power * np.exp(-((q[:, 0] - u) ** 2 + (-q[:, 2] - dd) ** 2) / (2 * .09 ** 2)) for (u, _, dd), power in e["lamps"])
            out[lid] = np.where(bars, .05, .09 + .16 * glow)
        return out


def panes() -> dict[str, dict]:
    """Each TV at life size, each in the frame of its own enclosure: the pane's middle, width and height, and the eye that looks through it.
    The windows are aquarium/service/panes.py's and nothing else, given this view's eye."""
    out = {}
    wins = service_panes.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP, strength=EYE_STRENGTH)
    for s in SCREENS:
        w = wins[s]
        eye = w["eye"] - w["mid"]
        out[s] = {"mid_x": float(w["mid"][0]), "width": w["width"], "height": w["height"], "eye": np.array([eye[0], eye[1], RETURN + eye[2]])}
    return out


def window(e: dict, pane: dict, size: tuple[int, int], animals: bool, keep: dict | None = None, extra=()) -> tuple[np.ndarray, dict]:
    """(the grey picture through one pane, each kind's share of it). `extra`: more solids (terrarium_motion's still animals). `keep`: a dict
    that is given what a film needs to draw a moving thing into this still picture, each H x W: `kind`, `depth` (metres behind the glass of what
    is seen; for the water's surface, of the surface), `under` (seen through the glass below the waterline), and for the surface seen from above
    `mirror` (its share of mirror), `seen` (the grey in the mirror), `down` (the grey through the water), `su`, `sd` (where on the surface)."""
    W, H = size
    w, h, eye = pane["width"], pane["height"], pane["eye"]
    wl = -h / 2 + WATER_SHARE * h
    room = Room(e, wl, animals)
    room.solids += list(extra)
    K = {k: np.zeros(W * H) for k in ("depth", "mirror", "seen", "down", "su", "sd")}
    gx, gy = np.meshgrid(((np.arange(W) + .5) / W - .5) * w, (.5 - (np.arange(H) + .5) / H) * h)
    o = np.stack([gx.ravel(), gy.ravel(), np.full(W * H, RETURN)], 1)
    d = o - eye
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    img, kind, under = np.zeros(W * H), np.full(W * H, -1), np.zeros(W * H, bool)
    far = np.zeros(W * H, bool)                                       # seen through more than half a metre of water
    # the return: four dark faces from the pane's edge back to the glass
    tg = -o[:, 2] / d[:, 2]
    g = o + tg[:, None] * d
    inside = (np.abs(g[:, 0]) <= w / 2) & (np.abs(g[:, 1]) <= h / 2)
    kind[~inside], img[~inside] = RIM, 0.035 + 0.05 * (g[~inside, 1] < -h / 2)                 # the sill catches a little light
    live = np.flatnonzero(inside)
    g, d = g[live], d[live]
    soil = g[:, 1] < room.height(g)
    below = (g[:, 1] < wl) & ~soil
    kind[live[soil]] = SECTION
    img[live[soil]] = ALBEDO[SECTION] * (0.8 + 0.25 * np.sin(g[soil, 1] * 90 + 3 * np.sin(g[soil, 0] * 7)))   # the bank cut by the glass, in layers
    under[live[below]] = True

    def bend(v, axis):                                                # into water through a flat face whose normal is `axis`
        s = v / N_WATER
        s[:, axis] = -np.sqrt(np.maximum(1 - (np.delete(s, axis, 1) ** 2).sum(1), 0))
        return s

    def through_water(i, at, way):
        """The grey seen along rays that start under water: what they meet, dimmed and veiled by the water between."""
        t, c, n = room.trace(at, way)
        t = np.where(np.isfinite(t), t, 3.0)
        p = at + t[:, None] * way
        up = p[:, 1] > wl                                             # met the surface from below first: a mirror (rare from this eye)
        col = np.where(c >= 0, room.shade(p, n, np.where(c >= 0, c, WALL), ~up), 0.0)
        keep = np.exp(-MURK * t)
        return col * keep + VEIL * (1 - keep), c, t

    if below.any():
        i = np.flatnonzero(below)
        col, c, t = through_water(i, g[i], bend(d[i].copy(), 2))
        img[live[i]] = col
        K["depth"][live[i]] = -t * bend(d[i].copy(), 2)[:, 2]
        k = np.where(c == WALL, WATER, c)                             # water to the far wall: open water
        kind[live[i]] = k
        far[live[i]] = t > 0.5
    air = ~soil & ~below
    if air.any():
        i = np.flatnonzero(air)
        t, c, n = room.trace(g[i], d[i], surface=True)
        t = np.where(np.isfinite(t), t, 3.0)
        p = g[i] + t[:, None] * d[i]
        col = np.zeros(len(i))
        dry = c != SURFACE
        col[dry] = np.where(c[dry] >= 0, room.shade(p[dry], n[dry], np.where(c[dry] >= 0, c[dry], WALL), np.zeros(dry.sum(), bool)), 0.0)
        if (~dry).any():
            j = np.flatnonzero(~dry)
            way = d[i][j]
            cos = np.abs(way[:, 1])
            mirror = 0.02 + 0.98 * (1 - cos) ** 5
            up = way * (1, -1, 1)
            t2, c2, n2 = room.trace(p[j] + (0, 1e-4, 0), up)
            t2 = np.where(np.isfinite(t2), t2, 3.0)
            seen = np.where(c2 >= 0, room.shade(p[j] + t2[:, None] * up, n2, np.where(c2 >= 0, c2, WALL), np.zeros(len(j), bool)), 0.0)
            ripple = 1 + 0.10 * np.sin(p[j][:, 0] * 46 + 5 * np.sin(p[j][:, 2] * 23)) * np.sin(p[j][:, 2] * 61)
            down, _, _ = through_water(j, p[j] - (0, 1e-4, 0), bend(way.copy(), 1))
            col[j] = mirror * seen * ripple + (1 - mirror) * down
            for name, val in (("mirror", mirror), ("seen", seen * ripple), ("down", down), ("su", p[j][:, 0]), ("sd", -p[j][:, 2])):
                K[name][live[i][j]] = val
        img[live[i]] = col
        kind[live[i]] = c
        K["depth"][live[i]] = -p[:, 2]
    img = img.reshape(H, W)
    kind2 = kind.reshape(H, W)
    # the line the water draws on the glass: bright above, dark below
    row = int(round((0.5 - (wl / h)) * H - 0.5))
    wetglass = (g[:, 1] < wl + h / H * 2) & ~soil
    cols = np.zeros(W * H, bool)
    cols[live[wetglass]] = True
    cols = cols.reshape(H, W)
    if 1 <= row < H - 1:
        on = cols[min(row + 2, H - 1)] & (kind2[row] != RIM)
        img[row - 1, on] = np.minimum(img[row - 1, on] + 0.22, 1)
        img[row, on] *= 0.45
    if keep is not None:
        keep.update({k: v.reshape(H, W) for k, v in K.items()}, kind=kind2.copy(), under=under.reshape(H, W).copy(), waterline=wl)
    n = float(W * H)
    wetm = under
    share = {
        "floor": ((kind == FLOOR) | (kind == SECTION)).sum() / n, "open water": (kind == WATER).sum() / n, "water surface": (kind == SURFACE).sum() / n,
        "set": (kind == SET).sum() / n, "walls": (kind == WALL).sum() / n, "rim": ((kind == RIM) | (kind == LAMP)).sum() / n,
        "animals": (kind == ANIMAL).sum() / n, "under water": wetm.sum() / n, "through over 0.5 m of water": far.sum() / n,
        "floor under water": ((kind == FLOOR) & wetm).sum() / n, "set under water": ((kind == SET) & wetm).sum() / n,
        "bank cut by the glass": (kind == SECTION).sum() / n, "nothing": (kind < 0).sum() / n,
    }
    surf = (kind2 == SURFACE).sum(0)
    share["surface band, tallest"] = float(surf.max()) / H
    share["surface band, middle"] = float(np.median(surf[surf > 0])) / H if (surf > 0).any() else 0.0
    return img, share


def _font(px: int):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(p).is_file():
            return ImageFont.truetype(p, px)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--empty", action="store_true", help="the set alone, no stand-ins for the animals")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    size = a.width, a.width * 9 // 16
    ps = panes()
    shots = []
    for s, e in zip(SCREENS, (SOUTH, NORTH)):
        p = ps[s]
        img, share = window(e, p, size, not a.empty)
        print(f"{s}: pane {p['width']:.2f} x {p['height']:.2f} m; eye {p['eye'][0]:+.2f} m to the side, {p['eye'][1] - (-p['height'] / 2 + WATER_SHARE * p['height']):+.3f} m above the water, "
              f"{p['eye'][2] - RETURN:.2f} m back", flush=True)
        print("   " + "; ".join(f"{k} {v:.1%}" for k, v in share.items()), flush=True)
        shots.append((e["name"], img))
    gap, head = 16, max(22, size[0] // 22)
    sheet = Image.new("RGB", (2 * size[0] + gap, size[1] + head + 6), (12, 12, 12))
    dr = ImageDraw.Draw(sheet)
    for k, (name, img) in enumerate(shots):
        x = k * (size[0] + gap)
        sheet.paste(Image.fromarray((255 * np.clip(img, 0, 1) ** (1 / 2.2)).astype(np.uint8)).convert("RGB"), (x, head + 6))
        dr.text((x + 4, 3), name, fill=(230, 230, 230), font=_font(head - 6))
    out = Path(a.out) if a.out else renders() / "terrarium_sketch.jpg"
    sheet.save(out, quality=92)
    print(out)


if __name__ == "__main__":
    main()

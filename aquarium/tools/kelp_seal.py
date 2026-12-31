"""The kelp forest's harbour seal, Phoca vitulina: one soft skin. A spindle with a round dog's head, the hind flippers in one with its end and swept with it
from side to side like a tail, the fore flippers grown out of the lower flank and lying back along it. Its shape is one field (body, muzzle, four flippers melted
into each other: `field`), so there is no seam or joint anywhere; the skin bends by the platform's own rule for a body with a tail (fins_move.hlsl: each slice
across it turns with the spine), and it holds as a scene_fish.Fish, so that what draws, checks and writes a fish does the same for it.

Measured on the film's seal (Kelp Forest Seal Encounter, 0:01.6 to 0:02.6 and 0:07.6 to 0:09: straightened along its spine, in body lengths) and on open
photographs (<workspace>/assets/kelp/references/animals/seal, credits in rows.json): 007, 022, 029 the coat, 019, 025, 037 the face, 039 the whole side.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seal look OUT.jpg       # beside the film's frames
    (meshes and maps: aquarium/tools/kelp_fish.py write)
"""
from __future__ import annotations

import sys

import numpy as np
from numba import njit
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import hx, mix
from aquarium.tools.assets_surface import _height_normal, unit

step = N.smoothstep
END = .888                                                    # where the body ends and only the hind flippers go on
# along the straight seal, snout 0, flipper tips 1; its back, its belly, half its width
FORM = np.array([
    (0, -.0050, -.0110, .0030), (.004, .0040, -.0200, .0125), (.010, .0095, -.0270, .0200), (.020, .0155, -.0350, .0285), (.035, .0230, -.0425, .0360), (.050, .0325, -.0485, .0412),
    (.065, .0435, -.0535, .0465), (.080, .0525, -.0575, .0515), (.100, .0600, -.0620, .0570), (.130, .0650, -.0690, .0630), (.170, .0685, -.0775, .0705), (.210, .0765, -.0865, .0830),
    (.270, .0940, -.0985, .1015), (.340, .1080, -.1070, .1155), (.420, .1120, -.1095, .1200), (.500, .1060, -.1020, .1140), (.580, .0920, -.0870, .1000), (.660, .0735, -.0685, .0800),
    (.740, .0520, -.0475, .0585), (.800, .0350, -.0315, .0435), (.840, .0235, -.0205, .0340), (.870, .0140, -.0110, .0235), (END, .0030, .0000, .0080)])
_top, _low, _wide = (PchipInterpolator(np.sqrt(FORM[:, 0]), FORM[:, k]) for k in (1, 2, 3))      # over the root of the way along: the snout is blunt
EYE = {"s": .084, "y": .0260, "r": .0150, "sunk": .0112}
PADS = [((.0150, -.0125, .0235), (.0150, .0135, .0190)), ((0, -.0245, .0230), (.0150, .0100, .0170)), ((0, -.0010, .0120), (.0105, .0085, .0100))]      # whisker pads, chin, nose (centre; half sizes)
SIDE = -1.0, 1.0


def form(s):
    q = np.sqrt(np.clip(s, 0, END))
    return _top(q), _low(q), _wide(q)


class Flipper:
    """A soft paddle: where it is rooted, the way it points, the way across it to its front edge; half its width and its tip along it; its five fingers."""

    def __init__(self, root, arm, chord, long, wide, tip, thick, curl):
        self.root, self.long, self.wide, self.tip, self.thick, self.curl = np.array(root, float), long, np.array(wide, float), tip, thick, curl
        self.e = unit(np.array(arm, float))
        c = np.array(chord, float)
        self.c = unit(c - self.e * (c @ self.e))
        self.n = np.cross(self.e, self.c)

    def turned(self, P, side):
        """Points in its own measure: along it (0 root .. 1), across it (-1 back edge .. 1 front edge), off its face (body lengths)."""
        q = P * [side, 1, 1] - self.root
        e = (q @ self.e) / self.long
        n = q @ self.n + self.curl * np.clip(e, 0, 1.2) ** 2
        return e, (q @ self.c) / np.interp(e, self.wide[:, 0], self.wide[:, 1]), n

    def ends(self, c):
        return np.interp(np.clip(c, -1.15, 1.15), self.tip[0], self.tip[1])

    def far(self, P, side, least=0.0):
        """How far outside it a point is; `least`: the thinnest a coarse mesh can hold."""
        e, c, n = self.turned(P, side)
        w = np.interp(e, self.wide[:, 0], self.wide[:, 1])
        finger = np.cos(c * 2.5 * 2 * np.pi * .8)                                        # five ridges
        web = step(.45, 1.0, e)
        tip = self.ends(c) + .022 * finger * web
        th = np.interp(e, [0, .3, .7, 1.0], self.thick) * (1 - .35 * np.clip(np.abs(c), 0, 1) ** 2) * (1 + .22 * finger * step(.1, .5, e))
        th = np.maximum(th, least)
        edge = np.maximum((np.abs(c) - 1) * w, (e - tip) * self.long)
        edge = np.maximum(edge, (-.45 - e) * self.long)
        return np.sqrt(np.maximum(edge + th, 0) ** 2 + n * n) - th


FORE = Flipper((.0800, -.0500, .305), (.42, -.40, .80), (.10, -.80, -.55), .158, [(-.5, .030), (0, .029), (.35, .0265), (.7, .0275), (1.1, .0240)],
               ([-1, -.5, 0, .5, 1], [.74, .83, .91, .98, .97]), (.0125, .0085, .0048, .0032), .012)
HIND = [Flipper((.0165, .000, .825), (.13, up, .99), (0, 1, 0), .172, [(-.5, .014), (0, .0180), (.25, .0215), (.55, .0360), (.8, .0545), (1.1, .0660)], ([-1, -.6, 0, .6, 1], [.99, .94, .90, .94, .99]),
                (.0145, .0095, .0052, .0036), curl) for up, curl in ((.20, .006), (-.20, -.004))]          # the left is spread a little lower than the right, as the film has them
PADDLES = [(FORE, -1.0), (FORE, 1.0), (HIND[1], -1.0), (HIND[0], 1.0)]


def _melt(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def field(P, least=0.0, body_only=False):
    """How far outside the seal a point is (body lengths, x to its right, y up, z tailward from the snout)."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    top, low, wide = form(z)
    mid, tall = (top + low) / 2, np.maximum((top - low) / 2, 1e-3)
    wide = np.maximum(wide, 1e-3)
    r = np.sqrt((x / wide) ** 2 + ((y - mid) / tall) ** 2 + 1e-12)
    d = (r - 1) * np.sqrt((x * x + (y - mid) ** 2 + 1e-9) / (r * r))                        # along the way out from its middle line
    d = np.maximum(d, np.maximum(-z, z - END))
    for (cx, cy, cz), (hx_, hy, hz) in PADS:
        q = np.stack([(np.abs(x) - cx) / hx_, (y - cy) / hy, (z - cz) / hz], -1)
        k = np.linalg.norm(q, axis=-1)
        d = _melt(d, (k - 1) * min(hx_, hy, hz), .006)
    brow = np.sqrt((np.abs(x) - .0430) ** 2 + (y - EYE["y"]) ** 2 + (z - EYE["s"]) ** 2)       # the eye lies in a shallow bowl
    d = d + .0030 * np.exp(-(brow / .0150) ** 2)
    if body_only:
        return d
    for f, side in PADDLES:
        d = _melt(d, f.far(P, side, least), .016 if f is FORE else .012)
    return d


def slope(P, least=0.0, e=4e-4):
    return np.stack([(field(P + d, least) - field(P - d, least)) / (2 * e) for d in np.eye(3) * e], -1)


# ------------------------------------------------------------------------------------------------------------------ the coat

@njit(cache=True, fastmath=True)
def specks(P, size, seed):
    """Scattered points in space `size` apart: how far the nearest is (in sizes), and a number of its own 0..1."""
    out = np.empty((len(P), 2))
    for i in range(len(P)):
        a, b, c = P[i, 0] / size, P[i, 1] / size, P[i, 2] / size
        ia, ib, ic = int(np.floor(a)), int(np.floor(b)), int(np.floor(c))
        best, who = 9.0, 0.0
        for da in range(-1, 2):
            for db in range(-1, 2):
                for dc in range(-1, 2):
                    h = ((ia + da) * 73856093) ^ ((ib + db) * 19349663) ^ ((ic + dc) * 83492791) ^ (seed * 2654435)
                    r0 = ((h * 1103515245 + 12345) >> 8) & 0xFFFF
                    r1 = ((r0 * 69069 + 1 + h) >> 4) & 0xFFFF
                    r2 = ((r1 * 69069 + 7 + h) >> 5) & 0xFFFF
                    r3 = ((r2 * 69069 + 3 + h) >> 3) & 0xFFFF
                    d = np.sqrt((ia + da + .15 + .7 * r0 / 65535 - a) ** 2 + (ib + db + .15 + .7 * r1 / 65535 - b) ** 2 + (ic + dc + .15 + .7 * r2 / 65535 - c) ** 2)
                    if d < best:
                        best, who = d, r3 / 65535
        out[i, 0], out[i, 1] = best, who
    return out


def coat(P, paddle):
    """Colour (linear), roughness and relief (body lengths) at points of the skin. `paddle`: 0 on the body .. 1 on a flipper; its spots stop at their roots."""
    flat = P.reshape(-1, 3)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    top, low, _ = form(z)
    t = np.clip((top - y) / np.maximum(top - low, 2e-3), 0, 1)                             # 0 back .. 1 belly
    warp = flat + .0035 * N.fbm3(flat / .016, 2, 5)
    look = lambda size, seed: np.moveaxis(specks(warp / [1, 1, 1.25], size, seed).reshape(P.shape[:-1] + (2,)), -1, 0)      # noqa: E731
    soft = N.fbm(flat / .055, 3, 3).reshape(P.shape[:-1])
    fur = N.fbm(flat / [.0011, .0011, .007], 2, 9).reshape(P.shape[:-1])                   # its short hair lies back
    silver, grey, cream = hx("#BDBBB0"), hx("#96968F"), hx("#D8D3C5")
    c = np.broadcast_to(silver, P.shape).copy()
    c = mix(c, grey, step(.42, .02, t + .10 * soft) * .75)
    c = mix(c, cream, step(.52, .88, t + .10 * soft) * .8)
    head = 1 - step(.13, .20, z)
    many = (.42 + .46 * step(.75, .10, t)) * (1 - .45 * head)                              # how many of the places have a spot
    on = np.zeros(P.shape[:-1])
    pale = np.zeros(P.shape[:-1])
    for size, seed, share, big in ((.0165, 1, .85, .46), (.0110, 2, 1.0, .46), (.0075, 3, .90, .44)):
        d, who = look(size, seed)
        has = who < many * share
        ring = has & (((who * 977) % 1) < .45)                                             # some are rings, dark round a paler heart
        spot = 1 - step(big - .14, big, d + .10 * fur)
        hole = 1 - step(.12, .26, d)
        on = np.maximum(on, has * spot * (1 - .85 * ring * hole) * (.55 + .45 * ((who * 313) % 1)))
        pale = np.maximum(pale, has * step(big + .26, big + .06, d) * (1 - spot))
    dark = hx("#2C2C2B")
    clear = 1 - step(.15, .75, paddle)
    c = mix(c, cream, pale * .40 * clear)                                                  # each spot has a paler hem
    c = mix(c, dark, on * .80 * clear)
    # the face
    ax = np.abs(x)
    d = np.sqrt((ax - .0445) ** 2 + (y - EYE["y"]) ** 2 + (z - EYE["s"]) ** 2)
    c = mix(c, hx("#26231F"), (1 - step(.0150, .0205, d)) * .92)                           # the dark lids
    c = mix(c, cream, step(.032, .024, d) * step(.019, .024, d) * .35)
    slit = np.hypot(ax - .0052 - .45 * (y + .0035) * (y > -.0035), np.maximum(np.abs(y + .001) - .0050, 0))      # nostrils: a V
    nose = step(.0165, .0060, z) * step(.0125, .0075, np.hypot(ax, y + .0015))
    c = mix(c, hx("#3B3633"), nose * .85)
    c = mix(c, hx("#0C0A09"), (1 - step(.0010, .0021, slit)) * step(.022, .012, z))
    lip = -.0225 - .10 * z + .0045 * np.exp(-(ax / .005) ** 2)                             # the mouth's line, up at its middle, down and back to its corners
    mouth = (1 - step(.0004, .0016, np.abs(y - lip))) * step(.052, .044, z)
    c = mix(c, hx("#2A2522"), mouth * .8)
    rows = (1 - step(.0006, .0013, np.sqrt(np.min([(y + .008 + .0062 * k + .05 * z) ** 2 for k in range(4)], 0) + (np.mod(z + .0016 * np.floor((y + .008) / .0062), .0066) - .0033) ** 2)))
    pad = step(.020, .012, np.hypot(y + .0145, (z - .0240) * 1.0)) * (ax > .012)
    c = mix(c, hx("#4A433C"), rows * pad * .8)                                             # where the whiskers stand
    ear = np.sqrt((y - .012) ** 2 + (z - .122) ** 2) * 1.0
    c = mix(c, hx("#2A2724"), (1 - step(.0016, .0034, ear)) * (ax > .02) * .8)
    crease = sum(np.exp(-((z - a - .10 * (y - .02) - .006 * soft) / .0022) ** 2) * w for a, w in ((.178, 1.0), (.198, .6), (.163, .45))) * step(.95, .5, t)
    c = c * (1 - .16 * crease * clear)[..., None]
    c = c * (1 + .16 * soft + .20 * fur)[..., None]
    height = .00016 * fur - .0010 * crease * clear - .0012 * mouth - .0016 * (1 - step(.0008, .0024, slit)) * step(.022, .012, z) + .0004 * rows * pad - .0002 * on
    return np.clip(c, 0, 1), np.full(P.shape[:-1], .46) - .10 * nose, height


def paddle_coat(f, side, P):
    """A flipper's: the same coat, darker toward its tip, creased between the fingers, five dark claws."""
    e, c, _ = f.turned(P, side)
    k = step(.0, .45, e)
    col, rough, height = coat(P, k)
    soft = N.fbm(P.reshape(-1, 3) / [.004, .004, .012], 3, 14).reshape(P.shape[:-1])
    fold = .5 - .5 * np.cos(c * 2.5 * 2 * np.pi * .8)                                      # 1 between two fingers
    skin = mix(np.broadcast_to(hx("#918F86"), P.shape), hx("#5E5C57"), step(.35, 1.0, e))
    skin = skin * (1 - .22 * fold * step(.2, .6, e) + .22 * soft)[..., None]
    col = mix(col, skin, k * .75)
    finger = np.abs(np.mod(c * 2 + .5, 1) - .5) / 2
    claw = (1 - step(.018, .040, finger)) * step(.040, .028, np.abs(e - f.ends(c) + .020)) * (f is FORE)
    col = mix(col, hx("#17130F"), claw * .85)
    return col, rough, height - .0009 * fold * step(.2, .6, e) + .0011 * claw + .0002 * soft


# ------------------------------------------------------------------------------------------------------------------ mesh and maps

BODY_H = .68                                                  # the body's share of the map, from the top; under it the fore flipper's two faces, the hind one's two, the eye
CHARTS = {("fore", 0): (.0, .69, .33, .15), ("fore", 1): (.0, .845, .33, .15), ("hind", 0): (.34, .69, .33, .15), ("hind", 1): (.34, .845, .33, .15), ("eye", 0): (.69, .69, .14, .14),
          ("hair", 0): (.86, .69, .04, .04)}
REACH = (-.35, 1.10), (-1.12, 1.12)


def _chart(P, normal):
    """Which piece of the map each face is on: 0 the body, 1.. the paddles' two faces."""
    d = np.stack([field(P, body_only=True) - .004, *(f.far(P, side) for f, side in PADDLES)], 1)
    who = d.argmin(1)
    face = np.zeros(len(P), int)
    for k, (f, side) in enumerate(PADDLES, 1):
        on = who == k
        e, c, _ = f.turned(P[on], side)
        ok = (e > REACH[0][0] + .02) & (e < REACH[0][1] - .01) & (np.abs(c) < REACH[1][1])
        i = np.flatnonzero(on)
        who[i[~ok]] = 0
        face[i] = (normal[i] * [side, 1, 1]) @ f.n < 0
    return who, face


def _uv(P, who, face):
    top, low, wide = form(P[:, 2])
    mid, tall = (top + low) / 2, np.maximum((top - low) / 2, 1e-3)
    uv = np.stack([np.clip(P[:, 2] / END, 0, 1), np.arctan2(P[:, 0] / np.maximum(wide, 1e-3), (P[:, 1] - mid) / tall) / (2 * np.pi) + .5], 1)      # the seam runs along its belly
    uv = np.stack([.004 + .992 * uv[:, 0], (.004 + .992 * uv[:, 1]) * BODY_H], 1)
    for k, (f, side) in enumerate(PADDLES, 1):
        on = who == k
        e, c, _ = f.turned(P[on], side)
        u, v = (e - REACH[0][0]) / (REACH[0][1] - REACH[0][0]), (c - REACH[1][0]) / (REACH[1][1] - REACH[1][0])
        for q in (0, 1):
            x, y, w, h = CHARTS["fore" if k < 3 else "hind", q]
            m = face[on] == q
            i = np.flatnonzero(on)[m]
            uv[i] = np.stack([x + u[m] * w, y + v[m] * h], 1)
    return uv


def _skin(cell, least):
    """The one skin: points (body lengths, snout at 0), faces, normals."""
    from aquarium.tools.reef_mesh import compact, surface_nets
    def lines(spans):                                                                     # noqa: E306
        out = [spans[0][0]]
        for a, b, h in spans:
            out += list(np.linspace(a, b, max(int(round((b - a) / (h * cell))), 2) + 1)[1:])
        return np.array(out)
    zs = lines([(-.008, .13, .5), (.13, .30, .9), (.30, .80, 1.3), (.80, 1.035, .75)])
    half = lines([(0, .055, .62), (.055, .185, 1.0)])
    xs, ys = np.concatenate([-half[:0:-1], half]), lines([(-.135, -.06, .8), (-.06, .06, .62), (.06, .13, 1.0)])
    D = np.empty((len(xs), len(ys), len(zs)), np.float32)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    for a in range(0, len(zs), 8):
        z = zs[a:a + 8]
        D[:, :, a:a + 8] = field(np.stack(np.broadcast_arrays(X[..., None], Y[..., None], z[None, None]), -1), least)
    v, f = surface_nets(D, np.zeros(3), 1.0)
    v, f = compact(v, f)[:2]
    P = np.stack([np.interp(v[:, k], np.arange(len(q)), q) for k, q in enumerate((xs, ys, zs))], 1)
    for _ in range(4):                                                                    # onto the skin itself
        g = slope(P, least)
        P = P - np.clip(field(P, least) / np.maximum((g * g).sum(1), .2), -.002, .002)[:, None] * g
    n = unit(slope(P, least))
    a, b, c = P[f[:, 0]], P[f[:, 1]], P[f[:, 2]]
    out = (np.cross(b - a, c - a) * n[f[:, 0]]).sum(1) < 0
    if out.mean() > .5:
        f = f[:, ::-1]
    return P, f, n


def _hairs(rng):
    """Whiskers: from the pads out, down and back in a long bow; and a few over each eye. Three-sided, tapering."""
    pts, nor, fac, s_ = [], [], [], 0
    roots = [((.0195, -.0085 - .0050 * r, .0140 + .0062 * k), (.75, -.12 - .16 * r, .10 + .20 * k), .062 + .010 * k - .006 * r) for r in range(4) for k in range(5 - (r == 0))]
    roots += [((.0285, .0365, .0790 + .003 * k), (.55, .85, .15 + .25 * k), .030) for k in range(3)]
    for side in SIDE:
        for root, way, long in roots:
            p, way = np.array(root) + rng.normal(0, .0006, 3), unit(np.array(way) + rng.normal(0, .08, 3))
            long, m = long * rng.uniform(.8, 1.1), 9
            line = [p]
            for _ in range(m - 1):
                way = unit(way + np.array([-.06, -.075, .20]) * (9 / m))
                line.append(line[-1] + way * long / (m - 1))
            line = np.array(line)
            for _ in range(6):                                                            # its root goes in to the skin
                d = field(line[:1], body_only=True)
                line[0] -= (d + .0008) * [1, 0, 0]
            t = np.gradient(line, axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            a = unit(np.cross(t, [0, 1.0, 0]))
            b = np.cross(t, a)
            r = .00065 * (1 - .8 * np.linspace(0, 1, m) ** 1.5)
            ring = np.stack([line + r[:, None] * (np.cos(q) * a + np.sin(q) * b) for q in (0, 2.094, 4.189)], 1)
            rn = np.stack([np.cos(q) * a + np.sin(q) * b for q in (0, 2.094, 4.189)], 1)
            i = np.arange(3 * (m - 1)).reshape(m - 1, 3) + s_
            j = np.roll(i, -1, 1)
            F = np.concatenate([np.stack([i, i + 3, j], -1).reshape(-1, 3), np.stack([j, i + 3, j + 3], -1).reshape(-1, 3)])
            flip = np.array([side, 1, 1])
            pts.append(ring.reshape(-1, 3) * flip), nor.append(rn.reshape(-1, 3) * flip), fac.append(F if side < 0 else F[:, ::-1])
            s_ += 3 * m
    P, n, F = np.concatenate(pts), np.concatenate(nor), np.concatenate(fac)
    a, b, c = (P[F[:, k]] for k in range(3))
    F = np.where(((np.cross(b - a, c - a) * n[F[:, 0]]).sum(1) < 0)[:, None], F[:, ::-1], F)
    return P, n, F


def _eyes(n=20):
    """The two eyes: balls that fill their bowls, the pupil outward and a little ahead and up."""
    out = []
    for side in SIDE:
        gaze = unit(np.array([.86, .28, -.42]))
        a = unit(np.cross([0, 1.0, 0], gaze))
        b = np.cross(gaze, a)
        th, ph = np.meshgrid(np.linspace(0, 1.75, n), np.linspace(0, 2 * np.pi, 2 * n + 1), indexing="ij")
        way = np.cos(th)[..., None] * gaze + np.sin(th)[..., None] * (np.cos(ph)[..., None] * a + np.sin(ph)[..., None] * b)
        mid = np.array([.0445, EYE["y"], EYE["s"]])
        for _ in range(12):
            mid = mid - gaze * (field(mid[None], body_only=True)[0] + EYE["sunk"])
        P = (mid + EYE["r"] * way) * [side, 1, 1]
        j = np.arange(n * (2 * n + 1)).reshape(n, 2 * n + 1)
        q = [j[:-1, :-1].ravel(), j[1:, :-1].ravel(), j[1:, 1:].ravel(), j[:-1, 1:].ravel()]
        F = np.concatenate([np.stack([q[0], q[1], q[2]], 1), np.stack([q[0], q[2], q[3]], 1)])
        nor = (way * [side, 1, 1]).reshape(-1, 3)
        P = P.reshape(-1, 3)
        F = F[np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) > 1e-11]
        turn = (np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * nor[F[:, 0]]).sum(1) < 0
        F = np.where(turn[:, None], F[:, ::-1], F)
        x, y, w, h = CHARTS["eye", 0]
        disc = np.stack([x + w * (.5 + .47 * np.sin(np.minimum(th, 1.55)) * np.cos(ph)), y + h * (.5 + .47 * np.sin(np.minimum(th, 1.55)) * np.sin(ph))], -1).reshape(-1, 2)
        out.append((P, F, nor, disc))
    return out


def make(px: int, levels=((.0032, .0), (.0062, .0045), (.0125, .0085))) -> dict:
    out = {}
    for i, (cell, least) in enumerate(levels):
        P, F, n = _skin(cell, least)
        who, face = _chart(P[F].mean(1), unit(n[F].sum(1)))
        # a point on two pieces of the map, or on both sides of the belly's seam, is two points
        side = np.zeros(len(F), int)
        ang = np.arctan2(P[:, 0], P[:, 1] - sum(form(P[:, 2])[:2]) / 2)[F]
        seam = (who == 0) & (np.ptp(ang, axis=1) > np.pi)
        key = who * 4 + face * 2 + side
        flat, tag = F.reshape(-1), np.repeat(key, 3)
        pair, back = np.unique(np.stack([flat, tag], 1), axis=0, return_inverse=True)
        back = np.asarray(back).reshape(-1)
        F2 = back.reshape(-1, 3)
        uv = _uv(P[pair[:, 0]], pair[:, 1] // 4, (pair[:, 1] // 2) % 2)
        extra_p, extra_uv, extra_i, more = [], [], [], len(pair)
        for t in np.flatnonzero(seam):                                                    # the seam's faces get their own points, carried past the edge of the map
            c = F2[t]
            q = uv[c].copy()
            far = q[:, 1] < .5 * BODY_H
            q[far, 1] += .992 * BODY_H
            extra_p.append(pair[c, 0]), extra_uv.append(q), extra_i.append(t)
        Q, nn = P[pair[:, 0]], n[pair[:, 0]]
        if extra_i:
            e = np.concatenate(extra_p)
            F2[np.array(extra_i)] = more + np.arange(len(e)).reshape(-1, 3)
            Q, nn, uv = np.concatenate([Q, P[e]]), np.concatenate([nn, n[e]]), np.concatenate([uv, np.concatenate(extra_uv)])
        parts = [(Q, F2, nn, uv, 0)]
        parts += [(*q, 1) for q in _eyes(20 if i == 0 else 10)]
        if i == 0:
            hp, hn, hf = _hairs(np.random.default_rng(4))
            x, y, w, h = CHARTS["hair", 0]
            parts.append((hp, hf, hn, np.tile([x + w / 2, y + h / 2], (len(hp), 1)) + (hp[:, :2] % .01), 0))
        count, m = 0, {k: [] for k in ("points", "faces", "normals", "uv0", "uv1", "uv2", "colours", "fan")}
        for p, f, nn, uv, part in parts:
            m["points"].append(p), m["faces"].append(f + count), m["normals"].append(nn), m["uv0"].append(uv)
            m["uv1"].append(np.stack([np.clip(p[:, 2], 0, 1), np.full(len(p), float(part))], 1)), m["uv2"].append(np.zeros((len(p), 2)))
            m["colours"].append(np.tile([0.0, 0.0, float(part), 1.0], (len(p), 1))), m["fan"].append(np.zeros(len(p)))
            count += len(p)
        out.update({f"{i}:{k}": np.concatenate(v) for k, v in m.items()})
    out.update(maps(px))
    out["density"] = np.array(px / END)
    return out


def maps(px: int) -> dict:
    from aquarium.tools.assets_gltf import image, linear_to_srgb
    base, nrm = np.full((px, px, 3), .3, np.float32), np.zeros((px, px, 3), np.float32) + np.array([0, 0, 1], np.float32)
    orm = np.zeros((px, px, 3), np.float32) + np.array([1, .5, 0], np.float32)

    def put(x0, y0, w, h, at, paint, out, wrap=False, bleed=6):
        """One piece of the map in strips: at(u, v) -> points, paint(points) -> colour, rough, relief; out(points) -> the way outward."""
        for a in range(-bleed, h + bleed, 256):
            b = min(a + 256, h + bleed)
            r, c = np.arange(a - 2, b + 2), np.arange(-bleed, w + bleed)
            v, u = (r + .5) / h, (c + .5) / w
            U, V = np.meshgrid(u if wrap is None else np.clip(u, -.01, 1.01), v if wrap else np.clip(v, 0, 1))
            P = at(U, V)
            col, rough, height = paint(P)
            Pu, Pv = np.gradient(P, axis=1) * w, np.gradient(P, axis=0) * h
            nn = unit(np.cross(Pv, Pu))
            nn = np.where((nn * out(P)).sum(-1, keepdims=True) < 0, -nn, nn)
            t = _height_normal(Pu, Pv, nn, height, w, h)
            rr, cc = r[2:-2] + y0, c + x0
            keep_r, keep_c = (rr >= 0) & (rr < px), (cc >= 0) & (cc < px)
            ix = np.ix_(rr[keep_r], cc[keep_c])
            cut = np.ix_(np.flatnonzero(keep_r) + 2, np.flatnonzero(keep_c))
            base[ix], nrm[ix] = col[cut], t[cut]
            orm[ix[0], ix[1], 1] = rough[cut]

    def body_at(U, V):
        s = np.clip((U - .004) / .992, 0, 1) * END
        a = ((V - .004) / .992 - .5) * 2 * np.pi
        top, low, wide = form(s)
        return np.stack([np.sin(a) * wide, (top + low) / 2 + np.cos(a) * (top - low) / 2, s], -1)

    near = [(f, 1.0) for f in (FORE, HIND[0])]

    def body_paint(P):
        root = np.zeros(P.shape[:-1])
        for f, _ in near:
            Q = np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1)
            root = np.maximum(root, 1 - step(-.002, .009, f.far(Q, 1.0)))
        return coat(P, root)
    h = int(BODY_H * px)
    put(0, 0, px, h, body_at, body_paint, lambda P: P - np.stack([0 * P[..., 0], sum(form(P[..., 2])[:2]) / 2, P[..., 2]], -1), wrap=True, bleed=int(.006 * px))
    for name, f in (("fore", FORE), ("hind", HIND[0])):
        for q in (0, 1):
            x, y, w, hh = (int(k * px) for k in CHARTS[name, q])

            def at(U, V, f=f, q=q):
                e, c = REACH[0][0] + U * (REACH[0][1] - REACH[0][0]), REACH[1][0] + V * (REACH[1][1] - REACH[1][0])
                w_ = np.interp(e, f.wide[:, 0], f.wide[:, 1])
                th = np.interp(e, [0, .3, .7, 1.0], f.thick) * (1 if q == 0 else -1) - f.curl * np.clip(e, 0, 1.2) ** 2
                return f.root + e[..., None] * f.long * f.e + (c * w_)[..., None] * f.c + th[..., None] * f.n
            put(x, y, w, hh, at, lambda P, f=f: paddle_coat(f, 1.0, P), lambda P, f=f, q=q: np.broadcast_to(f.n * (1 if q == 0 else -1), P.shape))
    x, y, w, hh = (int(k * px) for k in CHARTS["eye", 0])
    U, V = np.meshgrid((np.arange(w) + .5) / w * 2 - 1, (np.arange(hh) + .5) / hh * 2 - 1)
    r = np.hypot(U, V)
    c = mix(np.broadcast_to(hx("#050404"), U.shape + (3,)), hx("#140D09"), step(.50, .62, r) * .8)      # a wide pupil in a dark brown eye
    c = mix(c, hx("#0E0B0A"), step(.74, .82, r))
    base[y:y + hh, x:x + w] = c
    orm[y:y + hh, x:x + w, 1] = .06
    x, y, w, hh = (int(k * px) for k in CHARTS["hair", 0])
    base[y:y + hh, x:x + w] = hx("#E4E0D2")
    return {"base": np.concatenate([np.asarray(image(linear_to_srgb(base)))[..., :3], np.full((px, px, 1), 255, np.uint8)], 2), "normal": np.asarray(image(nrm * .5 + .5))[..., :3], "orm": np.asarray(image(orm))[..., :3]}


def build(size: int | None = None):
    """The seal as a scene_fish.Fish, swimming by its own row's numbers."""
    from aquarium.service.world import base
    from aquarium.tools import scene_film
    from aquarium.tools import scene_fish as F
    row = next(s for s in base.read("kelp")["species"] if s["name"] == "seal")
    size = size or 4096
    d = scene_film.kept(f"kelp_seal_{size}", lambda: make(size), __file__)
    stroke = F.from_row(row["body"])["stroke"]
    kind = F.Kind(build, stroke=stroke, row=None, sheen=(.15, 0.0, .15, 1.0), length=float(np.mean(row["length_range"])), size=size)
    level = [{k.split(":")[1]: (d[k] if k.split(":")[1] != "points" else d[k] - [0, 0, stroke["pivot"]]) for k in d if k.startswith(f"{i}:")} for i in range(3)]
    return F.Fish(level, {k: d[k] for k in ("base", "normal", "orm")}, kind, float(d["density"]))


def outline(stations=(0, .03, .08, .15, .22, .30, .40, .50, .60, .70, .78, .85, .92, 1.0)) -> list:
    """scene_fish's outline for the scene's row, of the spindle and the hind flippers; the fore flippers lie to the side and are the row's `wings`."""
    top, low, wide = form(np.array(stations))
    return [[s, *(round(float(v), 4) for v in ((max(a, .002), max(-b, .002), 2 * c, float(np.interp(s, [.83, .92, 1.0], [0, .085, .19])))))] if s < END else [s, .01, .01, .03, float(np.interp(s, [.83, .92, 1.0], [0, .085, .19]))]
            for s, a, b, c in zip(stations, top, low, wide)]


FRAMES = ((2.1, (350, 180, 920, 400)), (1.6, (380, 140, 960, 400)), (7.6, (400, 250, 620, 360)))     # the film's moments and where the seal is in them (960 x 540)


def frame_picture(width, k=0):
    """The film's seal, `width` pixels long."""
    import subprocess
    from PIL import Image
    from aquarium.tools.common import workspace
    clip = workspace() / "assets" / "kelp" / "references" / "candidates" / "47Hz-gGnig8-5.mp4"
    t, box = FRAMES[k]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(clip), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    im = Image.frombytes("RGB", (1280, 720), raw).crop([int(q * 4 / 3) for q in box])
    return im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)


def look(out, size=2048):
    """The film's seal above ours, from the same sides; then its face, from ahead, below, above."""
    from PIL import Image
    from aquarium.tools import scene_fish as F
    fish = build(size)
    print({k: len(v["faces"]) for k, v in enumerate(fish.level)}, "triangles")
    W, H = 760, 420
    top = []
    for q in range(len(FRAMES)):
        im = frame_picture(W, q)
        k = min(W / im.width, H / im.height)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        g = Image.new("RGB", (W, H))
        g.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
        top.append(np.asarray(g))
    pic = lambda view, state=(.2, .25, 0, 0, 0, (0, 0, 0), (0, 0)), **k: F.picture(fish, (W, H), state=state, view=view, water=(.02, .16, .24), light=2.6, room=(2.6, .32, .30, 5.0), **k)      # noqa: E731
    face = dict(fill=(48.0, 0))
    n = -fish.numbers["Body"][0] * fish.kind.length * 100
    rows = [np.concatenate(top, 1),
            np.concatenate([pic((90, 0), roll=0), pic((62, 0), (.6, .4, .3, 0, 0, (0, 0, 0), (0, 0))), pic((-55, 5), (.1, .5, -.4, 0, 0, (0, 0, 0), (0, 0)))], 1),
            np.concatenate([pic((40, 5), centre=(-n - 10, 0, 0), **face), pic((3, 5), centre=(-n - 8, 0, 0), **face), pic((88, 4), centre=(-n - 12, 0, 0), **face)], 1),
            np.concatenate([pic((90, 80)), pic((90, -70)), pic((150, 12), (.4, .8, 0, 0, 0, (0, 0, 0), (0, 0)))], 1)]
    Image.fromarray(np.concatenate(rows).astype(np.uint8)).save(out, quality=90)
    print("wrote", out)


if __name__ == "__main__":
    from aquarium.tools import kelp_seal as me
    a = sys.argv[1:]
    if a[:1] == ["look"] and len(a) > 1:
        me.look(a[1], int(a[2]) if len(a) > 2 else 2048)
    else:
        raise SystemExit(__doc__)

"""The sphere's own gear outside the deep sea's two windows, and the thick pane's edge: shapes and skins. Places are the sketch's (deep_sea_sketch.GEAR).

    from aquarium.tools import deep_sea_gear as G
    g = G.piece("rail")        # left window: a titanium guard rail with an instrument housing clamped to it, its cable strapped along the rail
    g = G.piece("tray")        # right window: the corner of the sample tray: frame, drilled plate, push cores in their block, a lidded box, a float on a post
    g = G.piece("rim_left")    # the pane's thick edge as it looks through acrylic, its polished lip and the seat behind it; rim_right the same

A piece is a dict of arrays: P, F, N, uv (points of a 2048 map), stuff (what each point is made of), clear faces; `maps(name, size)` draws its maps.
Every shape is a turned part, a pipe or a bevelled block, each laid out on a rectangle of the map of its own size, and painted by its stuff and its place:
machined ends, weld beads, scuffs down to bare metal on the edges, the bloom that seawater leaves on aluminium, chips in yellow paint.
World metres, as the sketch: the glass z = 0, the sea z < 0, x to the viewer's right, y up from the TVs' middle.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_angler_skin as K
from aquarium.tools import deep_sea_sketch as SK
from aquarium.tools import scene_film as F

SIZE = 2048
TITANIUM, STEEL, BLACK, YELLOW, WHITE, CLEAR, ZINC, ALU, BRASS, ACRYLIC, LIP, SEAT = range(12)
PIECES = ("rail", "tray", "rim_left", "rim_right")
_v = lambda *a: np.array(a, float)


class Build:
    def __init__(self):
        self.rows, self.count = [], 0

    def grid(self, G, stuff, hard=False, tag=0.0, turn=False):
        """A sheet of points (nu x nv x 3) as a surface; `turn` if it faces the wrong way. Its map rectangle is as large as it is."""
        nu, nv = G.shape[:2]
        i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing="ij")
        a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
        f = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
        if turn:
            f = f[:, ::-1]
        du = np.linalg.norm(np.diff(G, axis=0), axis=-1).max(1)
        dv = np.linalg.norm(np.diff(G, axis=1), axis=-1).max(0)
        u, v = np.r_[0, np.cumsum(du)], np.r_[0, np.cumsum(dv)]
        U = np.stack(np.meshgrid(u, v, indexing="ij"), -1).reshape(-1, 2)
        self.rows.append((G.reshape(-1, 3), f, U, np.full(nu * nv, float(stuff)), np.full(nu * nv, float(tag))))

    def turned(self, a, b, outline, stuff, n=32, tag=0.0):
        """A turned part on the axis from a to b: outline [(along metres, radius), ...]. An edge between two straight runs is rounded a little."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        w = A._d(b - a)
        e = A._d(np.cross(w, [.31, .92, .17]))
        g = np.cross(w, e)
        o = np.asarray(outline, float)
        rows = [o[0]]
        for k in range(1, len(o) - 1):                                                            # each corner in three points
            for q, m in ((o[k - 1], 1), (o[k + 1], 0)):
                r = min(.0016, .3 * np.linalg.norm(q - o[k]))
                rows.append(o[k] + (q - o[k]) * r / max(np.linalg.norm(q - o[k]), 1e-9))
        rows.append(o[-1])
        o = np.array(rows)
        t = np.linspace(0, 2 * np.pi, n + 1)
        ring = np.cos(t)[:, None] * e + np.sin(t)[:, None] * g
        G = a + o[None, :, :1] * w + ring[:, None] * o[None, :, 1:]
        self.grid(G, stuff, tag=tag)

    def pipe(self, line, r, stuff, n=24, tag=0.0, rough=0.0):
        """A pipe along a line of points."""
        line = np.asarray(line, float)
        t = np.gradient(line, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        a = A._d(np.cross(t[0], [.31, .92, .17]))
        ang = np.linspace(0, 2 * np.pi, n + 1)
        G = np.empty((n + 1, len(line), 3))
        r = np.broadcast_to(r, (len(line),))
        for i in range(len(line)):
            a = A._d(a - t[i] * (a @ t[i]))
            b = np.cross(t[i], a)
            G[:, i] = line[i] + r[i] * (np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * b)
        self.grid(G, stuff, tag=tag)

    def block(self, c, half, stuff, bevel=.003, tag=0.0, axes=np.eye(3)):
        """A block with rounded edges: six faces, each reaching round its own bevels."""
        c, half = np.asarray(c, float), np.asarray(half, float)
        for k in range(3):
            for sign in (-1, 1):
                i, j = (k + 1) % 3, (k + 2) % 3
                def edge(h):
                    n = max(int(h / .02), 1)
                    return np.r_[-h, -h + bevel, np.linspace(-h + bevel, h - bevel, n + 1)[1:-1], h - bevel, h]
                u, v = np.meshgrid(edge(half[i]), edge(half[j]), indexing="ij")
                q = np.zeros(u.shape + (3,))
                lost = bevel * .42 * ((np.abs(u) >= half[i] - 1e-9) | (np.abs(v) >= half[j] - 1e-9))
                q[..., i], q[..., j], q[..., k] = u - np.sign(u) * lost, v - np.sign(v) * lost, sign * (half[k] - lost)
                self.grid(c + q @ np.asarray(axes).T, stuff, tag=tag, turn=sign < 0)

    def bolt(self, at, way, r=.005, h=.004, stuff=STEEL):
        """A socket cap screw's head on its washer."""
        at, way = np.asarray(at, float), A._d(np.asarray(way, float))
        self.turned(at, at + way, [(0, r * 1.7), (.0009, r * 1.7), (.0010, r), (h, r), (h, r * .52), (h * .45, r * .50), (h * .45, 0)], stuff, 14)

    def done(self, wide=2032, gap=5):
        """All of it as one mesh, its rectangles packed on the map as large as they will go."""
        size = [r[2].max(0) for r in self.rows]
        order = sorted(range(len(size)), key=lambda k: -min(size[k]))
        lo, hi = 50.0, 8000.0
        for _ in range(26):
            s, x, y, shelf, put, ok = (lo + hi) / 2, 0.0, 0.0, 0.0, {}, True
            for k in order:
                w, h = size[k] * s
                turn = h > w
                if turn:
                    w, h = h, w
                if w > wide - 2 * gap and w <= 3.2 * wide:                                        # a very long part is laid down shorter than it is
                    w = wide - 2 * gap
                if x + w + 2 * gap > wide:
                    x, y, shelf = 0.0, y + shelf, 0.0
                if w + 2 * gap > wide + 1e-6 or y + h + 2 * gap > wide:
                    ok = False
                    break
                put[k] = (x + gap, y + gap, turn, w, h)
                x, shelf = x + w + 2 * gap, max(shelf, h + 2 * gap)
            if ok:
                lo, best = s, put
            else:
                hi = s
        P, Fs, U, S, T, n = [], [], [], [], [], 0
        for k, (p, f, u, stuff, tag) in enumerate(self.rows):
            x, y, turn, w, h = best[k]
            q = u / np.maximum(u.max(0), 1e-9)
            q = q[:, ::-1] if turn else q
            P.append(p); Fs.append(f + n); U.append(q * [w, h] + [x + 8, y + 8]); S.append(stuff); T.append(tag)
            n += len(p)
        P, Fs, U, S, T = (np.concatenate(v) for v in (P, Fs, U, S, T))
        real = np.linalg.norm(np.cross(P[Fs[:, 1]] - P[Fs[:, 0]], P[Fs[:, 2]] - P[Fs[:, 0]]), axis=1) > 1e-12
        Fs = Fs[real]
        _, same = np.unique(np.round(P, 5), axis=0, return_inverse=True)
        same = same.ravel()
        return {"P": P, "F": Fs, "uv": U, "stuff": S, "tag": T, "scale": np.array(lo), "same": same}


def bend_line(points, r=.09, n=9):
    """A line through these points, its corners rounded to radius r."""
    points = [np.asarray(p, float) for p in points]
    out = [points[0]]
    for a, b, c in zip(points[:-2], points[1:-1], points[2:]):
        u, v = A._d(a - b), A._d(c - b)
        d = min(r / np.tan(np.arccos(np.clip(u @ v, -1, 1)) / 2), .45 * np.linalg.norm(a - b), .45 * np.linalg.norm(c - b))
        t = np.linspace(0, 1, n)[:, None]
        out += list((1 - t) ** 2 * (b + u * d) + 2 * t * (1 - t) * b + t ** 2 * (b + v * d))
    out.append(points[-1])
    return fill(np.array(out), .05)


def fill(line, gap):
    out = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        n = max(int(np.ceil(np.linalg.norm(b - a) / gap)), 1)
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return np.array(out)


def weld(b, at, axis, r, wide=.006):
    """The bead round a pipe where it was welded on: a rope of small ripples."""
    e = A._d(np.cross(axis, [.31, .92, .17]))
    g = np.cross(A._d(np.asarray(axis, float)), e)
    t = np.linspace(0, 2 * np.pi, 97)
    b.pipe(np.asarray(at) + (r + wide * .15) * (np.cos(t)[:, None] * e + np.sin(t)[:, None] * g), wide * (.80 + .16 * np.cos(t * 24)), TITANIUM, 8, tag=.9)


def rail():
    b = Build()
    y, z = -.46, -.55
    run = bend_line([(-4.40, y, z), (-2.15, y, z), (-2.15, y, -.10)], .085)
    b.pipe(run, .030, TITANIUM, 40)
    b.pipe(fill(np.array([(-3.05, y - .02, z + .01), (-3.05, -.84, -.12)]), .04), .022, TITANIUM, 32)
    weld(b, (-3.05, y - .028, z + .0235), _v(0, -.34, .39), .0222)
    # the clamp: two half shells round the rail, a saddle under the housing, four screws
    x = -2.72
    b.turned((x - .034, y, z), (x + .034, y, z), [(0, .031), (0, .044), (.068, .044), (.068, .031)], BLACK, 40)
    b.block((x, y + .040, z), (.032, .014, .036), ALU, .003)
    for dx in (-.022, .022):
        for dz in (-.026, .026):
            b.bolt((x + dx, y + .054, z + dz), (0, 1, 0), .0046, .005)
    b.block((x, y + .0445, z + .026 + .012), (.032, .007, .004), ALU, .0015)
    # the housing: titanium, ringed end caps, two straps with a screw each, connectors on the cap that faces the window
    cy = y + .054 + .009 + .055
    a, e = _v(x, cy, -.50 + .012), _v(x, cy, -.76)
    L = .272
    b.turned(a, e, [(.000, 0), (.000, .047), (.004, .051), (.024, .051), (.0245, .0485), (.027, .0485), (.0275, .055), (.2445, .055), (.245, .0485), (.2475, .0485), (.248, .051), (.268, .051), (L, .047), (L, 0)],
             TITANIUM, 72)
    for dz in (.030, .226):
        b.turned(a + _v(0, 0, -dz), a + _v(0, 0, -dz - .016), [(0, .0552), (0, .0572), (.016, .0572), (.016, .0552)], STEEL, 64, tag=.3)
        b.block(a + _v(.050, -.036, -dz - .008), (.010, .006, .0072), STEEL, .0012)
        b.bolt(a + _v(.050, -.030, -dz - .008), (0, 1, 0), .0038, .004)
    b.block((x, cy - .058, a[2] - .128), (.026, .008, .105), WHITE, .002)
    for i in range(8):
        t = 2 * np.pi * (i + .5) / 8
        b.bolt(a + _v(.041 * np.cos(t), .041 * np.sin(t), 0), (0, 0, 1), .0036, .0036)
    for (dx, dy), r in (((-.012, .012), .0125), ((.017, -.010), .0095)):                            # wet connectors: a steel shell, a rubber boot, the cable
        p = a + _v(dx, dy, 0)
        b.turned(p, p + _v(0, 0, 1), [(0, r * 1.25), (.005, r * 1.25), (.0055, r), (.020, r), (.0205, r * .8)], BRASS if r < .01 else STEEL, 28)
        b.turned(p + _v(0, 0, .018), p + _v(0, 0, 1.018), [(0, r * 1.02), (.020, r * .98), (.023, r * .80), (.036, r * .55), (.044, r * .42), (.044, 0)], BLACK, 28)
    p = a + _v(-.012, .012, .055)
    loop = np.array([p, p + _v(-.004, .004, .030), p + _v(-.045, -.010, .058), p + _v(-.110, -.070, .045), p + _v(-.150, -.112, .010), (x - .19, y + .036, z + .012), (x - .30, y + .037, z),
                     (-3.30, y + .036, z + .006), (-3.62, y + .037, z), (-4.4, y + .036, z + .004)])
    b.pipe(_spline(loop, 90), .0056, BLACK, 14, tag=.5)
    p = a + _v(.017, -.010, .055)
    loop = np.array([p, p + _v(.004, -.002, .030), p + _v(.050, -.030, .052), p + _v(.120, -.075, .030), (x + .19, y + .034, z + .020), (x + .32, y + .036, z + .002), (-2.26, y + .036, z + .006),
                     (-2.180, y + .036, z + .050), (-2.153, y + .035, z + .13), (-2.150, y + .035, -.10)])
    b.pipe(_spline(loop, 90), .0042, YELLOW, 12, tag=.5)
    for px in (-2.33, -2.52, -2.93, -3.02, -3.36, -3.70):                                          # cable ties, their tails left long
        t = np.linspace(0, 2 * np.pi, 41)
        b.grid(np.stack([np.stack([np.full(41, px + dx), y + .0325 * np.cos(t) + .008 * np.clip(np.cos(t), 0, 1) ** 6, z + .0325 * np.sin(t)], -1) for dx in (-.0026, .0026)], 1), BLACK, tag=.7)
        b.block((px, y + .042, z + .012), (.0042, .003, .005), BLACK, .0008, tag=.7)
        b.pipe(_spline(np.array([(px, y + .045, z + .012), (px + .004, y + .064, z + .020), (px + .012, y + .074, z + .036)]), 8), .0013, BLACK, 6, tag=.7)
    # a zinc bolted under the rail's elbow: every hull carries them, eaten and pale
    b.block((-2.47, y - .052, z), (.062, .020, .020), ZINC, .006)
    b.block((-2.47, y - .031, z), (.090, .003, .012), STEEL, .001)
    for dx in (-.078, .078):
        b.bolt((-2.47 + dx, y - .034, z), (0, -1, 0), .0046, .005)
    return b.done()


def _spline(k, n):
    from scipy.interpolate import CubicSpline
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1) ** .6)]
    return CubicSpline(s, k)(np.linspace(0, s[-1], n))


def tray():
    b = Build()
    top, x0, z1 = -.570, 2.50, -1.02                                                              # the sketch's block: its top, its inner side, its far side
    b.block((3.05, top - .012, -.62), (.532, .006, .382), ALU, .002, tag=.6)                      # the drilled plate
    r = .019
    b.pipe(bend_line([(x0, top, -.10), (x0, top, z1), (3.75, top, z1)], .07), r, ALU, 28)
    b.pipe(bend_line([(x0, top - .15, -.10), (x0, top - .15, z1), (3.75, top - .15, z1)], .07), r, ALU, 28)
    for p in ((x0, z1 + .10), (x0 + .12, z1), (x0, -.45), (3.12, z1)):
        b.pipe(np.array([(p[0], top - .010, p[1]), (p[0], top - .14, p[1])]), .013, ALU, 20)
        weld(b, (p[0], top - .0175, p[1]), _v(0, -1, 0), .0133, .005)
    # the float on its post: a yellow trawl float, two half shells with a seam and lugs
    x, z = 2.62, -.86
    b.turned((x, top - .006, z), (x, 0, z), [(0, .034), (.008, .034), (.010, .0245), (.030, .0245), (.032, .018), (.130, .018), (.132, 0)], TITANIUM, 32)
    for t in np.arange(4) * np.pi / 2 + .5:
        b.bolt((x + .029 * np.cos(t), top + .0022, z + .029 * np.sin(t)), (0, 1, 0), .0036, .004)
    c, R = _v(x, -.35, z), .085
    t = np.linspace(0, np.pi, 49)
    o = np.stack([R * (1 - np.cos(t)), R * np.sin(t)], 1)
    seam = np.abs(o[:, 0] - R) < .0045
    o[seam, 1] += .0045
    ring = np.linspace(0, 2 * np.pi, 97)
    G = np.stack([np.stack([c[0] + rr * np.cos(ring), np.full(97, c[1] - R + h), c[2] + rr * np.sin(ring)], -1) for h, rr in o], 1)
    b.grid(G, YELLOW, turn=True)
    for s in (-1, 1):                                                                             # the lugs, and a lashing through the upper one
        t = np.linspace(-.35, np.pi + .35, 25)
        b.pipe(np.stack([c[0] + .017 * np.cos(t), c[1] + s * (R - .003) + s * .021 * np.sin(t), np.full(25, c[2])], 1), .0058, YELLOW, 14, tag=.2)
    k = np.array([(x, c[1] + R + .010, z - .012), (x + .004, c[1] + R + .009, z + .012), (x + .030, c[1] + R - .010, z + .034), (x + .060, c[1] + R * .30, z + .050), (x + .050, c[1] - R * .55, z + .052),
                  (x + .022, c[1] - R - .040, z + .022), (x + .010, c[1] - R - .085, z + .021), (x - .012, c[1] - R - .092, z + .020), (x - .021, c[1] - R - .110, z)])
    b.pipe(_spline(k, 60), .0032, WHITE, 10, tag=.8)
    for dy in (-.118, -.126, -.134):
        t = np.linspace(0, 2 * np.pi, 41)
        b.pipe(np.stack([x + .0212 * np.cos(t), c[1] - R + dy + .001 * np.sin(t * 2), z + .0212 * np.sin(t)], 1), .0032, WHITE, 10, tag=.8)
    # the push cores: clear tubes in a drilled block, a cap and a T handle on each
    bx, bz = 3.02, -.80
    b.block((bx, top + .032, bz), (.150, .032, .055), WHITE, .004)
    for i, dx in enumerate((-.105, -.035, .035, .105)):
        p = _v(bx + dx, top + .064, bz + (.004 if i % 2 else -.006))
        up = A._d(_v(.02 * (i - 1.4), 1, .015 * (i % 3 - 1)))
        lift = (.0, .012, -.004, .0)[i]
        b.turned(p, p + up, [(0, .0300), (.118 + lift, .0300)], CLEAR, 40)
        b.turned(p + up * (.112 + lift), p + up * 2, [(0, .0305), (0, .0345), (.030, .0345), (.034, .030), (.036, .012), (.058, .012), (.058, 0)], WHITE if i != 2 else BLACK, 40)
        g = p + up * (.112 + lift + .064)
        side = A._d(_v(1, 0, (-.35, .2, .55, -.1)[i]))
        b.turned(g - side * .046, g + side * .046, [(0, 0), (0, .0095), (.092, .0095), (.092, 0)], BLACK if i != 2 else YELLOW, 22, tag=.4)
        t = np.linspace(0, 2 * np.pi, 33)
        for h in (.10,):                                                                          # numbers are painted on as bands: one to four
            for j in range(i + 1):
                y = h - .009 * j
                b.turned(p + up * y, p + up * (y + .004), [(0, .03012), (.004, .03012)], BLACK, 40)
    # a lidded box behind them
    b.block((3.42, top + .085, -.78), (.155, .085, .115), WHITE, .008)
    b.block((3.42, top + .182, -.78), (.163, .013, .123), WHITE, .006, tag=.3)
    b.pipe(_spline(np.array([(3.36, top + .197, -.665), (3.36, top + .215, -.70), (3.36, top + .218, -.78), (3.36, top + .215, -.86), (3.36, top + .197, -.895)]), 24), .006, BLACK, 12)
    return b.done()


def rim(left=True):
    """The pane's edge: from the room's face of the glass back to where its far face looks to be, the bright polished lip there, and the dark seat round it."""
    from aquarium.service import panes as PN
    w = SK.panes()["south-screen" if left else "north-screen"]
    b = Build()
    mid = (np.asarray(w["lr"]) + np.asarray(w["ul"])) / 2
    hw, hh = np.linalg.norm(w["lr"] - w["ll"]) / 2, np.linalg.norm(w["ul"] - w["ll"]) / 2
    deep, r = SK.GLASS_M / SK.GLASS_N, SK.CORNER_M

    def ring(grow, n=22):
        rr = max(r + grow, .001)
        q = []
        for cx, cy, a0 in ((1, 1, 0), (-1, 1, np.pi / 2), (-1, -1, np.pi), (1, -1, 1.5 * np.pi)):
            t = a0 + np.linspace(0, np.pi / 2, n)
            q += list(np.stack([cx * (hw - r) + rr * np.cos(t), cy * (hh - r) + rr * np.sin(t)], 1))
        q = np.array(q + [q[0]])
        return fill(np.c_[q, 0 * q[:, 0]], .08)
    base = ring(0)
    out = base / 1.0
    n = np.gradient(base[:, :2], axis=0)
    n = np.stack([n[:, 1], -n[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

    def sheet(rows, stuff, turn):
        G = np.stack([np.c_[mid[0] + out[:, 0] + n[:, 0] * g, mid[1] + out[:, 1] + n[:, 1] * g, np.full(len(out), z)] for g, z in rows], 1)
        b.grid(G, stuff, turn=turn)
    sheet([(0, 0.0), (0, -deep * .30), (0, -deep * .62), (0, -deep * (1 - SK.LIP))], ACRYLIC, False)
    sheet([(0, -deep * (1 - SK.LIP)), (-.0035, -deep * (1 - SK.LIP * .55)), (-.0055, -deep * (1 - SK.LIP * .30)), (-.0065, -deep)], LIP, False)
    # the room's face past the corners: the seat, flush with the glass
    far = np.stack([np.clip(out[:, 0] * 3, -hw, hw), np.clip(out[:, 1] * 3, -hh, hh)], 1)
    G = np.stack([np.c_[mid[0] + out[:, 0], mid[1] + out[:, 1], np.zeros(len(out))], np.c_[mid[0] + far[:, 0], mid[1] + far[:, 1], np.zeros(len(out))]], 1)
    b.grid(G, SEAT, turn=True)
    return b.done()


@functools.lru_cache(None)
def piece(name):
    g = F.kept(f"deep-sea-gear-{name}", {"rail": rail, "tray": tray, "rim_left": lambda: rim(True), "rim_right": lambda: rim(False)}[name], __file__, SK.__file__)
    g["F"] = np.ascontiguousarray(g["F"].astype(np.int64))
    return g


# ------------------------------------------------------------------------------------------------------------------ what it is made of

rgb, mix, step = K.rgb, K.mix, A.step


def paint(P, N, stuff, tag):
    P = P.astype(np.float64)
    n = lambda s, seed, a=(1, 1, 1): A.noise(P, s * a[0], s * a[1], s * a[2], seed)
    dirt = .5 * n(.09, 1) + .3 * n(.03, 2) + .2 * n(.010, 3)
    fine = .6 * n(.0028, 4) + .4 * n(.0013, 5)
    lines = np.clip(1 - np.abs(n(.020, 6, (6, .22, .22))) * 9, 0, 1) + np.clip(1 - np.abs(n(.020, 7, (.25, .25, 5))) * 9, 0, 1)      # scuffs, long and thin
    worn = step(.30, .75, n(.05, 8) + .35 * n(.012, 9))
    up = N[:, 1]
    silt = step(.35, .95, up) * step(-.5, .5, dirt)                                               # snow settles on whatever faces up
    c, b, r = np.zeros((len(P), 3), np.float32), np.zeros(len(P)), np.full(len(P), .5)
    t = np.zeros(len(P))
    for s in np.unique(np.rint(stuff)).astype(int):
        on = np.rint(stuff) == s
        d, f, l, w, g = dirt[on], fine[on], lines[on], worn[on], tag[on]
        if s == TITANIUM:
            q = rgb(.176, .174, .170) * (1 + .22 * d + .10 * f)[:, None]
            q = mix(q, rgb(.34, .33, .32), np.clip(l * w, 0, 1) * .55)
            q = mix(q, rgb(.16, .11, .19), (g > .8) * .55)                                         # heat colours by a weld
            c[on], b[on], r[on] = q, .00006 * f - .00010 * l * w, .42 + .10 * d - .12 * np.clip(l * w, 0, 1)
        elif s == STEEL:
            c[on], b[on], r[on] = rgb(.36, .35, .34) * (1 + .20 * d + .08 * f)[:, None], .00003 * f - .00006 * l * w, .28 + .10 * d
        elif s == BLACK:
            q = rgb(.016, .016, .018) * (1 + .3 * d + .3 * f)[:, None]
            c[on], b[on], r[on] = mix(q, rgb(.08, .08, .085), np.clip(l * w, 0, 1) * .4), .00005 * f, .55 + .08 * d
        elif s == YELLOW:
            e = P[on] + .006 * np.stack([A.noise(P[on], .009, .009, .009, 23 + k) for k in range(3)], 1)      # chips with ragged edges, in a few places
            near, one = A.cells(e, .034, 26)
            chip = step(.0015, .0002, near + .0022 * A.noise(P[on], .003, .003, .003, 27) - .0072 * np.clip((one - .60) / .40, 0, 1) ** 1.6 * (one > .60))
            q = rgb(.72, .40, .030) * (1 + .13 * d + .05 * f)[:, None]
            q = mix(q, rgb(.80, .62, .30), np.clip(l * w, 0, 1) * .35)
            q = mix(q, rgb(.42, .30, .12), step(.1, .7, d) * .45)
            q = mix(q, rgb(.30, .26, .13), step(-.02, -.30, N[on, 1]) * (.35 + .25 * d))                     # a brown film where nothing rubs it
            c[on], b[on], r[on] = mix(q, rgb(.27, .25, .21), chip * (g < .15) * .8), -.00025 * chip * (g < .15) + .00004 * f, .40 + .15 * chip
        elif s == WHITE:
            q = rgb(.40, .40, .37) * (1 + .10 * d + .05 * f)[:, None]
            q = mix(q, rgb(.21, .19, .15), step(-.05, .7, d) * .6)
            streak = step(.15, .75, .7 * n(.012, 28, (1, 9, 1))[on] + .5 * d) * (np.abs(N[on, 1]) < .5) * (g < .75)      # rust and dirt run down its sides
            q = mix(q, rgb(.155, .115, .075), streak * .5)
            q = mix(q, rgb(.30, .29, .27), np.clip(l * w, 0, 1) * .4)
            twist = np.cos((P[on] @ np.array([1100., 1500., 900.]))) if (g > .75).any() else 0.0
            c[on], b[on], r[on] = q * np.where(g > .75, .85 + .15 * twist, 1)[:, None], .00005 * f - .00012 * l * w + np.where(g > .75, .0004 * twist, 0), .55 + .1 * d
        elif s == CLEAR:
            c[on], r[on], t[on] = rgb(.20, .235, .24) * (1 + .3 * d)[:, None], .10, .80 - .20 * np.clip(l * w, 0, 1) - .12 * (d > .3)
        elif s == ZINC:
            near, one = A.cells(P[on] + .004 * n(.012, 33)[on][:, None], .0100, 31)
            pit = step(1.0, .45, near / (.0010 + .0052 * one ** 2))
            q = rgb(.30, .30, .29) * (1 + .22 * d + .16 * f)[:, None]
            c[on], b[on], r[on] = mix(q, rgb(.12, .12, .12), pit * .7), .0008 * n(.011, 32)[on] + .0002 * f - .0008 * pit, .85
        elif s == ALU:
            bloom = step(.15, .75, d + .4 * n(.018, 41)[on])
            q = mix(rgb(.20, .205, .21) * (1 + .10 * f + .2 * d)[:, None], rgb(.40, .42, .41), bloom * .5)
            q = mix(q, rgb(.62, .63, .64), np.clip(l * w, 0, 1) * .5)
            hole = np.zeros(on.sum())
            if (g > .5).any():                                                                    # the plate is drilled right through on a 4 cm square
                x, z = (P[on, 0] / .040) % 1 - .5, (P[on, 2] / .040) % 1 - .5
                hole = step(.0095, .0085, np.hypot(x, z) * .040) * (g > .5) * (np.abs(N[on, 1]) > .5)
            c[on], b[on], r[on] = mix(q, rgb(.006, .008, .010), hole), .00005 * f + .00008 * bloom - .0010 * hole, .48 + .25 * bloom
        elif s == BRASS:
            c[on], r[on] = rgb(.36, .24, .09) * (1 + .2 * d)[:, None], .35
        elif s == ACRYLIC:
            z = P[on, 2]
            q = rgb(.0030, .0052, .0060) * (1 + .5 * n(.12, 51, (1, 1, .12))[on])[:, None]
            c[on], b[on], r[on] = mix(q, rgb(.010, .022, .026), step(-.02, -.12, z)), 0, .14
        elif s == LIP:
            c[on], b[on], r[on] = rgb(.30, .42, .45) * (1 + .12 * d)[:, None], 0, .16
        elif s == SEAT:
            c[on], r[on] = rgb(.0022, .0024, .0026), .7
    soft = silt * np.isin(np.rint(stuff), (TITANIUM, STEEL, BLACK, YELLOW, WHITE, ALU, ZINC)) * (.30 + .3 * fine)
    c = mix(c, rgb(.19, .18, .155), np.clip(soft, 0, 1))
    kind = np.rint(stuff)                                                                         # long in the water: a dark film on everything, so that the eye goes past it (the keeper, 24 Dec, 22:00)
    c = c * np.where(kind == YELLOW, .20, np.where(np.isin(kind, (TITANIUM, STEEL, WHITE, ALU, ZINC, CLEAR)), .38, 1.0))[:, None]
    return np.clip(c, .001, 1), b, np.clip(r, .08, .95), t


@functools.lru_cache(None)
def maps(name, size=2048):
    return F.kept(f"deep-sea-gear-{name}-skin-{size}", lambda: _make(name, size), __file__, SK.__file__, K.__file__, A.__file__)


def _make(name, size):
    from scipy.ndimage import distance_transform_edt
    g = piece(name)
    k = size / SIZE
    N = normals(g)
    P, Nm, E, on = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32), np.zeros((size, size, 2), np.float32), np.zeros((size, size), np.uint8)
    K._lay(np.ascontiguousarray(g["uv"] * k), g["F"], g["P"], N, np.stack([g["stuff"], g["tag"]], 1), size, on, P, Nm, E)
    on = on > 0
    out = {n: np.zeros((size, size) + s, np.float32) for n, s in (("colour", (3,)), ("bump", ()), ("rough", ()), ("clear", ()), ("shut", ()))}
    at = np.nonzero(on.ravel())[0]
    for i in range(0, len(at), 500000):
        j = at[i:i + 500000]
        nn = Nm.reshape(-1, 3)[j]
        nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        e = E.reshape(-1, 2)[j]
        out["colour"].reshape(-1, 3)[j], out["bump"].ravel()[j], out["rough"].ravel()[j], out["clear"].ravel()[j] = paint(P.reshape(-1, 3)[j], nn, e[:, 0], e[:, 1])
    d, (iy, ix) = distance_transform_edt(~on, return_indices=True)
    pad = (~on) & (d < 6)
    for a in out.values():
        a[pad] = a[iy[pad], ix[pad]]
    m, metre = out["bump"], 1 / (float(g["scale"]) * k)
    e = np.stack([m[:, np.r_[1:size, size - 1]] - m[:, np.r_[0, 0:size - 1]], m[np.r_[1:size, size - 1]] - m[np.r_[0, 0:size - 1]]], -1) / (2 * metre)
    nm = np.concatenate([-np.clip(e, -2, 2), np.ones((size, size, 1), np.float32)], -1)
    return {**out, "normal": (nm / np.linalg.norm(nm, axis=-1, keepdims=True)).astype(np.float32)}


def normals(g, sharp=38.0):
    """Each point's normal, shared with the points at its place whose own faces look nearly the same way (so an edge stays an edge)."""
    P, Fc = g["P"], g["F"]
    N = F.normals(np.ascontiguousarray(P), np.ascontiguousarray(Fc))
    same = g["same"]
    o = np.argsort(same, kind="stable")
    first = np.searchsorted(same[o], np.arange(same.max() + 2))
    out = N.copy()
    for a, b in zip(first[:-1], first[1:]):
        if b - a > 1:
            i = o[a:b]
            near = (N[i] @ N[i].T) > np.cos(np.radians(sharp))
            out[i] = near.astype(float) @ N[i]
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def thing(name, size=2048):
    """A piece for deep_sea_look.draw()."""
    from aquarium.tools import deep_sea_look as L
    g = piece(name)
    clear = (np.rint(g["stuff"][g["F"]]) == CLEAR).all(1)
    return L.Thing(np.ascontiguousarray(g["P"]), g["F"], np.ascontiguousarray(g["uv"] * A.SIZE / SIZE), maps(name, size), clear, np.zeros(len(g["P"])), None)


if __name__ == "__main__":
    for n in PIECES:
        g = piece(n)
        print(n, len(g["P"]), "points", len(g["F"]), "faces", g["P"].min(0).round(3), g["P"].max(0).round(3), f"{float(g['scale']):.0f} map points a metre")

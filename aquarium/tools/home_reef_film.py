"""The home reef's world as plain grey bodies: films, strips of stills and the twelve-frame sheet beside the film. For judging how the animals live
and move; not the look (their real shapes and skins are the shapes stage's).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film film  OUT.mp4 START SECONDS [--view=both] [--size=640x360] [--fps=15]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film strip OUT.jpg START STEP COUNT [--view=close] [--cols=4]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film sheet OUT.jpg T1 T2 T3 T4 [--above=film-sheet.jpg]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film auto  OUT.jpg SECONDS [--above=...]       # find the four moments, then the sheet
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film find  SECONDS            # the film's four moments in this world, by its numbers

--view: both (the two TVs side by side), left, right, close (the film's framing of the anemone, 30 cm across), horses (the right tank's middle, 70 cm).
--seed=1, --night=0. SCENE_FILM_SS=1 in front draws at single size: a third of the cost.

The world is kept every 10 s of its time (aquarium/tools/kept.py), so a picture of second 200 steps the world once. Drawn with aquarium/tools/scene_film.py through the panes and the eye of aquarium/scene/home-reef.json.
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service.world import home_reef as H
from aquarium.service.world import home_reef_core as C_
from aquarium.service.world import fins as FN
from aquarium.service.world import tank_shell as TS
from aquarium.tools import home_reef_sketch as SK
from aquarium.tools import kept
from aquarium.tools import scene_film as F

_unit = H._unit


# ---------------------------------------------------------------------------------------------------------------- the world at a second

def world_at(t, seed=1, night=0.0):
    return kept.world_at(H.World, t, seed=seed, night=night)


# ---------------------------------------------------------------------------------------------------------------- grey shapes

def _grid(rows, cols, wrap=False):
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols if wrap else cols - 1), indexing="ij")
    j1 = (j + 1) % cols
    a, b, c, d = i * cols + j, i * cols + j1, (i + 1) * cols + j, (i + 1) * cols + j1
    return np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


def _join(parts):
    P, Fs, C, n = [], [], [], 0
    for p, f, c in parts:
        P.append(p), Fs.append(f + n), C.append(np.broadcast_to(np.asarray(c, float), (len(p), 3)))
        n += len(p)
    return np.concatenate(P), np.concatenate(Fs), np.concatenate(C)


def _ellipsoid(c, r, nu=22, nv=13, rough=0.0, seed=0):
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    P = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], -1).reshape(-1, 3)
    if rough:                                                            # lumps cut into it, never out of it: what stands on it still stands
        rng = np.random.default_rng(seed)
        k = rng.normal(size=(7, 3)) * 3.5
        P = P * (1 - rough * (.5 + .5 * np.sin(P @ k.T + rng.uniform(0, 6.28, 7)).mean(1) * 2.2).clip(0, 1))[:, None]
    return P * r + c, _grid(nv, nu, True)


def tubes(x, r, sides=5, side=None):
    """Tubes along (n, m, 3) lines, of radius r (n, m) or (m,): their points; `tube_faces(n, m, sides)` are their faces."""
    x = np.asarray(x, float)
    t = np.empty_like(x)
    t[:, 1:-1], t[:, 0], t[:, -1] = x[:, 2:] - x[:, :-2], x[:, 1] - x[:, 0], x[:, -1] - x[:, -2]
    t = _unit(t)
    ref = np.where(np.abs(t[..., 1:2]) < .8, [0, 1.0, 0], [1.0, 0, 0]) if side is None else np.broadcast_to(side, t.shape)
    a = _unit(np.cross(t, ref))
    b = np.cross(t, a)
    g = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    r = np.broadcast_to(r, x.shape[:2])[:, :, None, None]
    return (x[:, :, None] + r * (np.cos(g)[None, None, :, None] * a[:, :, None] + np.sin(g)[None, None, :, None] * b[:, :, None])).reshape(-1, 3)


def tube_faces(n, m, sides=5):
    return (_grid(m, sides, True)[None] + (np.arange(n) * m * sides)[:, None, None]).reshape(-1, 3)


GREYS = {"rock": .10, "coral": .19, "fan": .24, "plant": .17, "sand": .34}


def _fan_lines(c, r, rng):
    """A sea fan's branches in its own plane: lines from its foot, forking, inside its outline."""
    out = []

    def grow(p, a, step, w, left):
        for _ in range(int(rng.integers(2, 4))):
            q = p + step * np.array([np.sin(a), np.cos(a)])
            if ((q / r[:2]) ** 2).sum() > 1:
                return
            out.append((p, q, w))
            p, a = q, a + rng.normal() * .16
        if left:
            for da in (-.42, .38):
                grow(p, a + da * rng.uniform(.6, 1.3), step * .88, w * .74, left - 1)
    for a in (-.75, -.2, .3, .85):
        grow(np.array([0, -r[1]]), a * .8, r[1] * .17, .0042, 5)
    return [(np.array([[c[0] + p[0], c[1] + p[1], c[2]], [c[0] + q[0], c[1] + q[1], c[2]]]), w) for p, q, w in out]


class Set:
    """One tank's still parts, and its seaweed, which leans with the water."""

    def __init__(self, w, k):
        o, t = w.origin[k], w.scene["tanks"][k]
        parts = []
        rng = np.random.default_rng(k + 5)
        self.blades = []
        for n, q in enumerate(t["solids"]):
            g = GREYS[q["kind"]]
            if q["kind"] == "fan" and q["shape"] == "e":
                lines = _fan_lines(o + q["at"], np.array(q["r"]), rng)
                parts.append((tubes(np.array([l for l, _ in lines]), np.array([[r, r] for _, r in lines]), 4), tube_faces(len(lines), 2, 4), (g,) * 3))
            elif q["shape"] == "p":
                a = o + np.array(q["at"])
                parts.append((tubes([[a, a + [0, q["height"], 0]]], q["radius"], 6), tube_faces(1, 2, 6), (g,) * 3))
            elif q["kind"] == "plant":
                self.blades.append((o + np.array(q["at"]), np.array(q["r"]), rng.uniform(-1, 1, (26, 2)), rng.uniform(.55, 1.0, 26), rng.uniform(0, 6.28, (26, 2))))
            else:
                P, Fc = _ellipsoid(o + q["at"], np.array(q["r"]), rough=.16 if q["kind"] == "rock" else .08, seed=n)
                parts.append((P, Fc, (g,) * 3))
        shell = w.tanks[k].shell
        (s0, s1), wide, deep = shell.substrate, shell.width, shell.depth
        x, z = np.meshgrid(np.linspace(-wide / 2, wide / 2, 9), np.linspace(0, -deep, 7), indexing="ij")
        parts.append((np.stack([x, s0 + (s1 - s0) * (-z / deep), z], -1).reshape(-1, 3) + o, _grid(9, 7)[:, ::-1], (GREYS["sand"],) * 3))
        front = np.array([[-wide / 2, 0, -.001], [wide / 2, 0, -.001], [-wide / 2, s0, -.001], [wide / 2, s0, -.001]]) + o      # the bed's cut face at the glass
        parts.append((front, np.array([[0, 1, 3], [0, 3, 2]]), (GREYS["sand"] * .8,) * 3))
        tips = np.concatenate([p.reshape(-1, 4, 3).mean(1) for p, _, g in parts if len(p) % 4 == 0 and g[0] == GREYS["fan"]] or [np.zeros((0, 3))])
        for q in w.perches[k]:                                           # the branch each hold is on
            if len(tips):
                a = tips[np.argmin(np.linalg.norm(tips - q, axis=1))]
                parts.append((tubes([[a, (a + q) / 2 + [0, .004, 0], q, q + _unit(q - a) * .012]], .0022, 4), tube_faces(1, 4, 4), (GREYS["fan"],) * 3))
        for a in np.flatnonzero(w.nem_k == k):                           # the anemones' columns
            col = w.nem_size[a]
            parts.append((*_ellipsoid(w.nem_c[a] - .028 * col * w.nem_lee[a, 3:], np.array([.048, .030, .048]) * col, 14, 8), (.07,) * 3))
        P, Fc, C = _join(parts)
        self.skin, self.points = F.Plain(P, Fc, C), P
        n = sum(len(b[3]) for b in self.blades)
        self.weed = F.Plain(np.zeros((n * 6 * 4, 3)), tube_faces(n, 6, 4), (GREYS["plant"],) * 3) if n else None
        self.k = k

    def things(self, w):
        out = [(self.skin, self.points, np.eye(3))]
        if self.weed:
            lines, r = [], []
            for c, rad, foot, tall, ph in self.blades:
                u = np.array(C_._free(*c, w.t, self.k, w.HW))
                for (fx, fz), h, p in zip(foot, tall, ph):
                    s = np.linspace(0, 1, 6)
                    bend = np.array([u[0], u[2]]) * 1.1 + .05 * np.sin(np.array([.9, .7]) * w.t + p)
                    root = c + [fx * rad[0] * .45, -rad[1], fz * rad[2] * .6]
                    lean = np.array([fx * rad[0] * .6, fz * rad[2] * .5])
                    lines.append(np.stack([root[0] + lean[0] * s + bend[0] * s ** 2 * rad[1], root[1] + 2 * rad[1] * h * s, root[2] + lean[1] * s + bend[1] * s ** 2 * rad[1]], 1))
                    r.append(np.interp(s, [0, .4, 1], [.0022, .0034, .0010]))
            out.append((self.weed, tubes(np.array(lines), np.array(r), 4), np.eye(3)))
        return out


def fish_rest(b, kind):
    """A rower at rest, in lengths: (across, up, along) points, faces, greys, from its outline in the scene file."""
    parts = []
    out = np.array(b["outline"], float)
    top, low, wide, soft = (lambda z, q=q: np.interp(z, out[:, 0], out[:, q]) for q in (1, 2, 3, 4))
    root = b.get("tail_from", .80)
    s = np.linspace(0, root, 21)
    u = np.linspace(0, 2 * np.pi, 10, endpoint=False)
    high = np.where(np.sin(u)[None] > 0, top(s)[:, None], low(s)[:, None])
    P = np.stack([wide(s)[:, None] / 2 * np.cos(u)[None], high * np.sin(u)[None], np.broadcast_to(s[:, None], (21, 10))], -1).reshape(-1, 3)
    z = P[:, 2]
    if kind == "clown":
        c = np.where(((z > .165) & (z < .245)) | ((z > .43) & (z < .535)) | ((z > .715) & (z < .79)), .85, .07)
    elif kind == "tang":
        c = np.full(len(z), .55)
    else:
        c = np.where(np.sin(34 * z + 9 * P[:, 1]) > .3, .45, .10)
    parts.append((P, _grid(21, 10, True), np.repeat(c[:, None], 3, 1)))
    fin = {"clown": .28, "tang": .42, "mandarin": .30}[kind]

    def sheet(along, lo, hi):
        Q = np.stack([np.zeros((len(along), 3)), lo[:, None] + (hi - lo)[:, None] * np.linspace(0, 1, 3)[None], np.broadcast_to(along[:, None], (len(along), 3))], -1)
        parts.append((Q.reshape(-1, 3), _grid(len(along), 3), (fin,) * 3))
    z = np.linspace(root - .01, 1.0, 6)
    h = np.interp(z, [root, root + .05, .90, .95, 1.0], np.array([.4, .8, 1.0, 1.0, .85]) * max((top(q) + low(q) + soft(q)) for q in (.9, .93, .96)) / 2)
    sheet(z, -h, h)
    z = np.linspace(.22, root - .03, 12)
    more = soft(z) * np.interp(z, [.22, .30, root - .08, root - .03], [.2, 1, 1, .2])
    sheet(z, top(z) - .01, top(z) + .6 * more)
    z = np.linspace(.48, root - .03, 7)
    sheet(z, -low(z) - .6 * soft(z) * np.interp(z, [.48, .54, root - .08, root - .03], [.1, 1, 1, .2]), -low(z) + .01)
    z = np.linspace(.30, .44, 4)
    sheet(z, -low(z) - np.interp(z, [.30, .36, .44], [.0, .075, .05]), -low(z) + .01)
    return _join(parts)


_FAN = np.linspace(-.62, .62, 5)


class Rower:
    """A fish of fins.py's: its line is the body's own, its side fins stand where fins.blade says (the shader's law too)."""

    def __init__(self, w, b):
        self.b, self.kind = b, w.life.name[b]
        self.body = w.cast.by_name[self.kind]["body"]
        self.rest, Fc, C = fish_rest(self.body, self.kind)
        n = len(self.rest)
        fan = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
        self.skin = F.Plain(np.zeros((n + 12, 3)), np.concatenate([Fc, fan + n, fan + n + 6]), np.concatenate([C, np.full((12, 3), .55)]))
        self.law = [float(self.body["side"].get(k, v)) for k, v in FN.BLADE.items()]

    def points(self, w):
        B, b, side = w.b, self.b, self.body["side"]
        L, g = B.L[b], B.groups[B.kind[b]]
        line = [q[b - g.first] for q in g.spine.line()]
        grid = np.linspace(0, 1, len(line[0]))

        def at(s):
            x, y, z, a, e = (np.interp(s, grid, q) for q in line)
            across = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], -1)
            up = np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], -1)
            return np.stack([x, y, z], -1), across, up
        mid, across, up = at(self.rest[:, 2])
        out = [(mid + self.rest[:, :1] * across + self.rest[:, 1:2] * up) * L]
        mid, across, up = at(np.array(side["at"]))
        tail = np.cross(across, up)
        wide = np.interp(side["at"], [q[0] for q in self.body["outline"]], [q[3] for q in self.body["outline"]])
        N = B.now
        for q in (0, 1):
            a, d, f = FN.blade(N.pect[b], q, N.cmd[b, 2 * q], N.cmd[b, 2 * q + 1], N.work[b], N.brake[b], *self.law)
            v = FN.blade_axes(q, a, d, f)
            along, face = (v[i] * across + v[i + 1] * up + v[i + 2] * tail for i in (0, 3))
            chord = np.cross(face, along)
            root = (mid + (-1 if q == 0 else 1) * wide / 2 * across + side["up"] * up) * L
            rays = np.cos(_FAN)[:, None] * along + np.sin(_FAN)[:, None] * chord
            out.append(np.concatenate([root[None], root + rays * (side["long"] * L * (1 - .3 * (_FAN / .62) ** 2))[:, None]]))
        return np.concatenate(out) @ B.R[b].T + B.X[b]


class Horse:
    M = 26

    def __init__(self, w, h):
        self.h = h
        Fc = np.concatenate([tube_faces(1, self.M, 8), tube_faces(1, 6, 6) + self.M * 8, _grid(6, 2) + self.M * 8 + 36])
        C = np.concatenate([np.full(self.M * 8, .42), np.full(36, .42), np.full(12, .6)])
        self.skin = F.Plain(np.zeros((len(C), 3)), Fc, np.repeat(C[:, None], 3, 1))

    def points(self, w):
        h, L = self.h, w.Lh[self.h]
        bow, turn = .30 * w.bow[h], .8 * w.head[h]
        # the trunk's line in the body (up, back): crown of the neck, chest forward, tail base, and the tail's curl round its hold
        line = [(.41, .00), (.385, .035), (.33, .045), (.27, .02), (.20, -.02), (.12, -.03), (.04, -.015), (-.04, .01), (-.12, .01), (-.18, -.015), (-.22, -.03)]
        rad = [.030, .032, .036, .052, .070, .074, .062, .040, .028, .021, .017]
        c = w.curl[h]
        turns = np.linspace(0, 1, 9)[1:]
        r0 = .035
        for q in turns:                                                  # round the branch when it holds; hanging down with a loose hook when it swims
            a = q * (1.6 + 5.0 * c)
            line.append((-.22 - r0 * np.sin(a) * (1 - .4 * q) - (1 - c) * .12 * q, -.03 - r0 * (1 - np.cos(a)) * (1 - .4 * q)))
            rad.append(.016 - .011 * q)
        line = np.array(line)
        P = np.stack([np.zeros(len(line)), line[:, 0], line[:, 1]], 1)
        s = np.linspace(0, len(P) - 1, self.M)
        P = np.stack([np.interp(s, np.arange(len(P)), P[:, i]) for i in range(3)], 1)
        body = tubes(P[None], np.interp(s, np.arange(len(rad)), rad)[None], 8, side=np.array([1.0, 0, 0]))
        a = np.linspace(0, 1, 6)                                         # the head and its snout, bowed on the neck
        neck = np.array([0, .395, .005])
        ang = -.42 - bow + .5 * w.snap[h]
        d = np.array([np.sin(turn) * np.cos(ang), np.sin(ang), -np.cos(turn) * np.cos(ang)])
        head = tubes((neck + a[:, None] * d * (.20 + .02 * w.snap[h]))[None], np.interp(a, [0, .3, .5, 1], [.034, .040, .016, .013])[None], 6)
        z = np.linspace(.08, .28, 6)                                     # the back fin
        back = np.interp(z, line[::-1, 0][-11:], line[::-1, 1][-11:]) + np.interp(z, line[::-1, 0][-11:], np.array(rad[:11])[::-1])
        wave = .012 * w.effort[h, 0] * np.sin(2 * np.pi * (w.phase_h[h, 0] - z / .06))
        fin = np.stack([np.stack([0 * z, z, back - .005], 1), np.stack([wave, z, back + .045 * np.sin(np.pi * (z - .06) / .24)], 1)], 1).reshape(-1, 3)
        return np.concatenate([body, head, fin]) * L @ w.hswim.R[h].T + w.hswim.X[h]


class Shrimp:
    def __init__(self, j):
        self.j = j
        Fc = np.concatenate([tube_faces(1, 7, 6), tube_faces(6, 3, 4) + 42, tube_faces(4, 6, 3) + 42 + 72])
        C = np.concatenate([np.full(42, .55), np.full(72, .5), np.full(72, .9)])
        self.skin = F.Plain(np.zeros((len(C), 3)), Fc, np.repeat(C[:, None], 3, 1))

    def points(self, w):
        j = self.j
        L = w.sh_L[j]
        A = w.shrimp_axes(j)
        c = w.sh_pos[j] + w.sh_normal[j] * .3 * L
        z = np.linspace(-.38, .5, 7)
        body = tubes(np.stack([0 * z, .06 - .22 * np.clip(z, 0, 1) ** 1.5, z], 1)[None], np.interp(z, [-.38, -.2, .1, .4, .5], [.03, .075, .07, .035, .05])[None], 6)
        g, legs = 2 * np.pi * w.sh_gait[j], []
        for side in (-1, 1):
            for n in range(3):
                step = .06 * np.sin(g + 2.1 * n + (np.pi if side > 0 else 0)) * min(np.linalg.norm(w.sh_vel[j]) / .01, 1)
                x = -.12 + .14 * n
                legs.append([(side * .04, .02, x), (side * .20, .04, x + .02), (side * .24, -.30, x + step)])
        feel = []
        for f, side in enumerate((-1, 1)):
            a = .55 + .45 * w.feel[j, f]                                    # swept back .. forward and out
            for up in (.35, .12):
                q = np.linspace(0, 1, 6)[:, None]
                d = _unit(np.array([side * (1.15 - .75 * a), up, .9 - 2.0 * a]))
                feel.append(np.array([side * .02, .08, -.36]) + q * d * 1.5 + np.array([0, -.35, 0]) * q ** 2 * .5)
        P = np.concatenate([body, tubes(np.array(legs), .012, 4), tubes(np.array(feel), np.linspace(.013, .008, 6), 3)])
        return P * L @ A.T + c


# a finger's thickness along itself: a waist, the swelling two thirds out, the blunt nipple
_ALONG = np.linspace(0, 1, 9)
_THICK = np.array([.95, .85, .78, .74, .72, .80, 1.30, .80, .42])


class Fingers:
    def __init__(self, w, k):
        self.ix = np.flatnonzero(w.nem_k[w.nof] == k)
        S = len(self.ix)
        c = np.interp(_ALONG, [0, .5, .8, 1], [.09, .16, .24, .50])
        self.skin = F.Plain(np.zeros((S * 45, 3)), tube_faces(S, 9, 5), np.repeat(np.tile(np.repeat(c, 5), S)[:, None], 3, 1))

    def points(self, w):
        return tubes(w.nx[self.ix], w.nrad[self.ix][:, None] * _THICK[None], 5)


class Shapes:
    """Every grey body of a world. `things(world, k)`: what tank k has now, for scene_film."""

    def __init__(self, w):
        self.sets = [Set(w, k) for k in range(len(w.tanks))]
        self.fingers = [Fingers(w, k) if (w.nem_k == k).any() else None for k in range(len(w.tanks))]
        self.fish = [Rower(w, b) for b in range(w.F)]
        self.horses = [Horse(w, h) for h in range(w.H)]
        self.shrimps = [Shrimp(j) for j in range(w.n_shrimp)]

    def things(self, w, k):
        eye = np.eye(3)
        out = self.sets[k].things(w)
        if self.fingers[k]:
            out.append((self.fingers[k].skin, self.fingers[k].points(w), eye))
        out += [(q.skin, q.points(w), eye) for q in self.fish if w.room[q.b] == k]
        out += [(q.skin, q.points(w), eye) for q in self.horses if w.room[w.ho0 + q.h] == k]
        out += [(q.skin, q.points(w), eye) for q in self.shrimps if w.sh_tank[q.j] == k]
        return out


# ---------------------------------------------------------------------------------------------------------------- cameras

WATER = F.Water(np.array([.80, .90, 1.0]), np.array([.05, .11, .17]), np.array([.9, .9, .9]))


class Camera:
    """view -> pictures. left, right: a real TV, the tank's water drawn 1/1.36 as deep, its walls and surface behind. close, horses: a camera in the water."""

    def __init__(self, w, view, size):
        self.view, self.size = view, size
        if view in ("left", "right"):
            i = 0 if view == "left" else 1
            self.pane = list(H.windows(w.scene).values())[i]
            self.k = next(k for k, t in enumerate(w.scene["tanks"]) if t["screen"] == i)
            self.squash = np.array([1, 1, 1 / TS.K])
            tank = dict([SK.ANEMONE, SK.SEAHORSE][self.k], solids=[])
            img, _ = SK.look(tank, SK.panes()[SK.TVS[i]], size[0])
            if img.shape[0] != size[1]:
                img = np.stack([np.asarray(Image.fromarray(img[..., c].astype(np.float32)).resize(size, Image.BILINEAR)) for c in range(3)], -1)
            veil = np.ones_like(img) * WATER.water
            self.back = lambda s, t, p: (img, veil)
        else:
            if view == "close":
                self.k = int(w.nem_k[np.argmax(w.nem_size)])
                c, wide, off = w.nem_c[np.argmax(w.nem_size)] + [.005, .050, 0], .30, np.array([0, .09, .80])
            else:
                self.k = next(k for k, t in enumerate(w.scene["tanks"]) if t.get("perches"))
                c, wide, off = w.origin[self.k] + [-.22, .40, -.25], .70, np.array([0, .03, 1.2])
            h = wide * size[1] / size[0]
            self.pane = {"eye": c + off, "ll": c + [-wide / 2, -h / 2, 0], "lr": c + [wide / 2, -h / 2, 0], "ul": c + [-wide / 2, h / 2, 0]}
            self.squash = np.ones(3)
            img = np.ascontiguousarray(np.broadcast_to(np.linspace(1.25, .8, size[1])[:, None, None] * np.array([.035, .075, .13])[None, None], (size[1], size[0], 3)))
            self.back = lambda s, t, p: (img, img)

    def shot(self, w, shapes):
        th = [(s, P * self.squash, A) for s, P, A in shapes.things(w, self.k)]
        return F.picture(th, self.pane, w.t, self.back, WATER, self.size)


def cameras(w, view, size):
    return [Camera(w, v, size) for v in (("left", "right") if view == "both" else (view,))]


def shot(cams, w, shapes):
    return np.concatenate([c.shot(w, shapes) for c in cams], 1)


# ---------------------------------------------------------------------------------------------------------------- films, strips, sheets

def _font(n, bold=False):
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf", n)


def film(path, start, seconds, view="both", size=(640, 360), fps=15, seed=1, night=0.0):
    import time
    w = world_at(start, seed, night)
    shapes, cams = Shapes(w), cameras(w, view, size)
    out = F.Film(path, (size[0] * len(cams), size[1]), fps)
    began = time.time()
    for i in range(int(round(seconds * fps))):
        while w.tick < round((start + i / fps) * 60):
            w.step()
        out.add(shot(cams, w, shapes))
        if i % (5 * fps) == 0:
            print(f"  {i / fps:.0f} s of film, {time.time() - began:.0f} s", flush=True)
    out.close()
    print("wrote", path, f"{time.time() - began:.0f} s", flush=True)


def strip(path, start, step, count, view="close", cols=4, size=(640, 360), seed=1, night=0.0):
    w = world_at(start, seed, night)
    shapes, cams = Shapes(w), cameras(w, view, size)
    W_, gap, foot = size[0] * len(cams), 6, 20
    rows = -(-count // cols)
    img = Image.new("RGB", (cols * (W_ + gap) + gap, rows * (size[1] + foot + gap) + gap), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    for i in range(count):
        t = start + i * step
        while w.tick < round(t * 60):
            w.step()
        x, y = gap + (i % cols) * (W_ + gap), gap + (i // cols) * (size[1] + foot + gap)
        img.paste(Image.fromarray(shot(cams, w, shapes)), (x, y))
        do = " ".join(f"{a['kind'][:2]}{a['slot']}:{a['do']}" for a in w.animals())
        dr.text((x + 3, y + size[1] + 2), f"{t:.2f} s  {do}"[:int(W_ / 6.4)], fill=(225, 225, 225), font=_font(12))
    img.save(path, quality=90)
    print("wrote", path, flush=True)


# the film's sheet: four moments, three frames each, at these seconds after each moment's first frame
SPACING = ((0, .5, 1.0), (0, .5, 1.0), (0, .66, 2.64), (0, .75, 1.75))
TITLES = ("1  It ploughs in and turns in its own length", "2  The tentacles close over it",
          "3  A gust throws the whole crown over, and it stands up again", "4  It lies in the hollow with tentacles across its back")


def sheet(path, starts, above=None, seed=1, size=(768, 432), night=0.0):
    font, small = _font(22, True), _font(18)
    gap, head, foot, top = 8, 34, 28, 44
    W_ = 3 * size[0] + 4 * gap
    img = Image.new("RGB", (W_, top + 4 * (head + size[1] + foot)), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    dr.text((gap, 10), "Ours, the world in grey: the same four moments, the same spacing in time, the film's framing", fill=(240, 240, 240), font=font)
    for r, s0 in enumerate(starts):
        w = world_at(s0, seed, night)
        shapes, cams = Shapes(w), cameras(w, "close", size)
        y = top + r * (head + size[1] + foot)
        dr.text((gap, y + 4), TITLES[r], fill=(255, 214, 150), font=font)
        for c, dt in enumerate(SPACING[r]):
            while w.tick < round((s0 + dt) * 60):
                w.step()
            x = gap + c * (size[0] + gap)
            img.paste(Image.fromarray(shot(cams, w, shapes)), (x, y + head))
            dr.text((x + 4, y + head + size[1] + 3), f"{s0 + dt:.2f} s", fill=(230, 230, 230), font=small)
    if above:
        a = Image.open(above).convert("RGB")
        a = a.resize((W_, round(a.height * W_ / a.width)), Image.LANCZOS)
        both = Image.new("RGB", (W_, a.height + img.height), (16, 16, 16))
        both.paste(a, (0, 0)), both.paste(img, (0, a.height))
        img = both
    img.save(path, quality=88)
    print("wrote", path, flush=True)


def find(seconds, seed=1, night=0.0, quiet=False):
    """The film's four moments in this world, by its numbers: (plough in, closed over, gust, lying in the hollow), and a log line a second."""
    w = world_at(10, seed, night)
    a = int(np.argmax(w.nem_size))
    lo, hi = w.nem_strands[a]
    clowns = range(w.cast.slots("clown").start, w.cast.slots("clown").stop)
    rows = []
    while w.t < seconds:
        w.step()
        if w.tick % 6 == 0:
            row = [w.t, w.gust_level(int(w.nem_k[a]))]
            for b in clowns:
                d = w.lX[b] - w.nem_c[a]
                # finger points in front of this fish as the room sees it, within its outline: how covered it is
                q = w.nx[lo:hi].reshape(-1, 3) - w.lX[b]
                cover = int(((np.abs(q[:, 0]) < .03) & (np.abs(q[:, 1]) < .015) & (q[:, 2] > 0)).sum())
                row += [float(np.hypot(d[0], d[2])), float(d[1]), float(np.linalg.norm(w.lV[b])), cover]
            rows.append(row)
    R = np.array(rows)
    t, g = R[:, 0], R[:, 1]
    best = {}
    on = np.flatnonzero((g[1:] > .02) & (g[:-1] <= .02))
    best["gusts begin"] = [round(float(t[i]), 1) for i in on]
    plough, closed, lying = [], [], []
    for c in range(len(clowns)):
        far, up, v, cov = R[:, 2 + 4 * c], R[:, 3 + 4 * c], R[:, 4 + 4 * c], R[:, 5 + 4 * c]
        for i in range(0, len(t) - 28):
            if g[i:i + 20].max() > .02:
                continue
            if far[i] > .10 and far[i + 8] < .07 and .0 < up[i + 8] < .10:
                plough.append((float(cov[i + 8] - 40 * far[i + 8]), round(float(t[i]), 1), c))
            closed.append((float(cov[i + 5] - cov[i] + .3 * cov[i + 5]), round(float(t[i]), 1), c))
            lying.append((float(np.minimum(cov[i:i + 18], 12).sum() - 900 * v[i:i + 18].mean() - 400 * np.abs(up[i:i + 18] - .045).mean() - 300 * far[i:i + 18].mean()), round(float(t[i]), 1), c))
    for k, v in (("plough", plough), ("closed", closed), ("lying", lying)):
        out = []
        for s, tt, c in sorted(v, reverse=True):
            if all(abs(tt - q[0]) > 2 for q in out):
                out.append((tt, f"clown{c}", round(s, 1)))
            if len(out) == 5:
                break
        best[k] = out
    for k, v in best.items():
        print(k, v)
    if quiet:
        return best
    print("seconds 1..: gust | each clownfish: metres from the crown's axis, above the disc, m/s, finger points in front")
    for r in R[::10]:
        print(f"{r[0]:6.1f} {r[1]:.1f} | " + " | ".join(f"{r[2 + 4 * c]:.2f} {r[3 + 4 * c]:+.2f} {r[4 + 4 * c]:.2f} {int(r[5 + 4 * c]):3d}" for c in range(len(clowns))))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    a = [x for x in argv if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in argv if x.startswith("--") and "=" in x)
    kw = {"seed": int(o.get("seed", 1)), "night": float(o.get("night", 0))}
    if "size" in o:
        kw["size"] = tuple(int(q) for q in o["size"].split("x"))
    what = a[0] if a else ""
    if what == "film":
        film(a[1], float(a[2]), float(a[3]), o.get("view", "both"), fps=int(o.get("fps", 15)), **kw)
    elif what == "strip":
        strip(a[1], float(a[2]), float(a[3]), int(a[4]), o.get("view", "close"), int(o.get("cols", 4)), **kw)
    elif what == "sheet":
        sheet(a[1], [float(q) for q in a[2:6]], o.get("above"), **kw)
    elif what == "find":
        kw.pop("size", None)
        find(float(a[1]), quiet="quiet" in o, **kw)
    elif what == "auto":                                                 # find the four moments, then the sheet of them
        size = kw.pop("size", (768, 432))
        b = find(float(a[2]), quiet=True, **kw)
        gust = next((g for g in b["gusts begin"] if g > 15), 20.0)
        when = lambda k: b[k][0][0] if b[k] else gust + 5.0              # none of that kind in so short a time: any moment after the gust
        sheet(a[1], [when("plough"), when("closed"), gust, when("lying")], o.get("above"), size=size, **kw)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

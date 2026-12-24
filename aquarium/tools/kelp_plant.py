"""Giant kelp and the rock it stands on, as shapes: a blade, its float, the stipe, the growing tip, the holdfast, a boulder and the ledge.
Each is cut where the motion model (kelp_motion.py) moves it, and `build()` lays them on that model's own nodes, so a still of the shapes is
a still of the moving plant. Stage note: aquarium/handover/wip/kelp/shapes.md. The skin is kelp_plant_skin.py; the drawing is kelp_look.py.

    from aquarium.tools import kelp_plant as P
    scene = P.forest()                           # the motion model's forest where its last run left it (nothing is stepped)
    mesh = P.build(scene, eye)                   # everything in the world: points, faces, map places, colours, which part
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_plant export      # the meshes and maps into <workspace>/assets/kelp/

The parts, and how the motion holds each (kelp_motion: a blade is `att` on the rope, the float's node, then four ribbon nodes):
- A BLADE is a sheet with sections from the float (s = 0) to the tip (s = 1). It bends across its width at every section and never
  edgewise: a point of it is  middle(s) + side(s) * a * width + face(s) * y * width,  where middle is the smooth curve through the
  float's node and the four ribbon nodes, face is the ribbon's face there, and (a, y) are the blade's own: a across (-0.5 .. 0.5 at
  its widest), y its ruffle out of its plane. Its margin is longer than its middle (it grows so), which is the ruffle.
- A FLOAT is rigid, from `att` (its stalk on the rope) to the float's node, turned so the blade's base leaves it flat.
- A STIPE is a tube along a frond's rope nodes, a smooth curve through them.
- The GROWING TIP sits rigid on a frond's last link, curled over like a crook, in the plane of the rope's own frame.
- The HOLDFAST and the rock do not move.

Sizes are the motion model's (a blade's length is its ribbon's; its width is that over the photographed proportion, kelp_plant_skin.LONG).
"""
from __future__ import annotations

import argparse
import functools
import json

import numpy as np

from aquarium.tools import kelp_plant_skin as S
from aquarium.tools import kelp_sketch as K

BLADE, FLOAT, STIPE, TIP, HOLD, ROCK = range(6)
MARGIN = 0.045                                   # blade widths of mesh outside the margin: the teeth are in the map's mask
RUFFLE = 0.13                                    # blade widths the margin stands out of the blade's plane, at most
DETAIL = [(2.5, 41, 9, 4, 6), (6.0, 17, 5, 2, 4), (99.0, 9, 3, 2, 3)]     # nearer than: blade sections along, across; stipe pieces a link, sides
COPIES = ((0.0,), (0.0, 2.4), (0.0, 2.0, 4.1))     # a far plant is drawn this many times over, turned about its own column (radians)
NOMINAL = 0.12                                   # metres: the blade width the exported meshes are made at


# ---------------------------------------------------------------------------------------------------------------- templates

def _grid(ns, na, first=0):
    i, j = np.meshgrid(np.arange(ns - 1), np.arange(na - 1), indexing="ij")
    a, b, c, d = i * na + j, i * na + j + 1, (i + 1) * na + j, (i + 1) * na + j + 1
    return np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3) + first


def blade(kind, ns=41, na=9, seed=0):
    """One blade's own shape, in blade widths: a (ns x na) across, y out of its plane, the map place of each point, s along."""
    rng = np.random.default_rng(1000 + 37 * kind + seed)
    left, right = S.margins(kind)
    s = np.linspace(0, 1, ns)
    grid = np.linspace(0, 1, len(left))
    # the margin's teeth and wobble must stay inside the mesh: the widest the margin gets near each section
    span = max(1, len(left) // (ns - 1))
    wide = lambda m: np.array([m[max(0, int(x * (len(m) - 1)) - span):int(x * (len(m) - 1)) + span + 1].max() for x in s])
    lo, hi = -(wide(left) + MARGIN), wide(right) + MARGIN
    j = np.linspace(0, 1, na)
    a = lo[:, None] + (hi - lo)[:, None] * j[None]
    half = np.where(a < 0, np.interp(s, grid, left)[:, None], np.interp(s, grid, right)[:, None]) + 1e-3
    q = np.clip(np.abs(a) / half, 0, 1.15)
    env = S.step(0.06, 0.30, s)[:, None]
    waves = rng.uniform(1.6, 3.0, 2)
    phase = rng.uniform(0, 6.28, 3)
    edge = np.where(a < 0, np.sin(6.2832 * waves[0] * s + phase[0])[:, None], np.sin(6.2832 * waves[1] * s + phase[1])[:, None])
    y = RUFFLE * rng.uniform(0.75, 1.2) * env * q ** 1.8 * edge
    y += 0.05 * rng.choice([-1, 1]) * env * (a / 0.5) ** 2                      # cupped a little across
    y += 0.035 * np.sin(6.2832 * 1.3 * s + phase[2])[:, None] * env              # and a slow wave along
    bend = np.zeros(ns)
    if kind == 4:
        y *= 0.4
    uv = np.stack([a / S.MAP_WIDE + 0.5, np.broadcast_to(s[:, None], a.shape)], -1)
    return {"a": a, "y": y, "uv": uv, "s": s, "bend": bend, "faces": _grid(ns, na)}


def float_shape(nz=13, nr=10):
    """A float: z 0 (its stalk on the rope) .. 1 (where the blade leaves it); radius as a share of its widest; how far it is the blade's flat neck."""
    z = np.linspace(0, 1, nz)
    t = np.clip((z - 0.16) / 0.84, 0, 1)
    bulb = np.sin(np.pi * t ** 0.78) ** 0.72
    r = np.maximum(bulb, 0.17 * (1 - S.step(0.8, 1.0, z)))
    neck = S.step(0.84, 1.0, z)
    ang = np.linspace(0, 2 * np.pi, nr, endpoint=False)
    i, j = np.meshgrid(np.arange(nz - 1), np.arange(nr), indexing="ij")
    a, b, c, d = i * nr + j, i * nr + (j + 1) % nr, (i + 1) * nr + j, (i + 1) * nr + (j + 1) % nr
    return {"z": z, "r": r, "neck": neck, "ang": ang, "faces": np.concatenate([np.stack([a, d, b], -1), np.stack([a, c, d], -1)]).reshape(-1, 3)}


def _hash(i, seed):
    n = i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 1442695041
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1


def noise3(p, seed=0):
    """Smooth random -1..1 in space, one change a unit."""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(i + np.array([dx, dy, dz]), seed)
    return out


def fbm(p, seed=0, octaves=4, gain=0.5):
    out, amp, p = 0.0, 1.0, np.asarray(p, float)
    for k in range(octaves):
        out = out + amp * noise3(p * 2 ** k, seed + k)
        amp *= gain
    return out


def tube(line, radius, sides, frame=None):
    """A tube along a line of points. -> points, faces (rings of `sides`)."""
    line = np.asarray(line, float)
    n = len(line)
    t = np.gradient(line, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    e = np.broadcast_to(np.array([0.31, 0.2, 0.93]) if frame is None else frame, t.shape)
    e = e - (e * t).sum(1, keepdims=True) * t
    bad = np.linalg.norm(e, axis=1) < 1e-6
    e = np.where(bad[:, None], np.cross(t, [0.0, 1.0, 0.0]), e)
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
    g = np.cross(t, e)
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    r = np.broadcast_to(np.asarray(radius, float), (n,))[:, None, None]
    P = line[:, None] + r * (np.cos(ang)[None, :, None] * e[:, None] + np.sin(ang)[None, :, None] * g[:, None])
    i, j = np.meshgrid(np.arange(n - 1), np.arange(sides), indexing="ij")
    a, b, c, d = i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + j, (i + 1) * sides + (j + 1) % sides
    return P.reshape(-1, 3), np.concatenate([np.stack([a, d, b], -1), np.stack([a, c, d], -1)]).reshape(-1, 3)


def lump(centre, r, squash, rough, seed, nu=40, nv=24, scale=2.2):
    """A boulder: a ball pushed in and out by noise at several sizes, with a few flat breaks."""
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    d = np.stack([np.sin(v) * np.cos(u), np.cos(v) * squash, np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    rng = np.random.default_rng(seed)
    k = 1 + rough * fbm(d * scale + rng.uniform(0, 50, 3), seed, 5, 0.6)
    for _ in range(4):                                                            # breaks: the rock stops at a few planes
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        k = np.minimum(k, rng.uniform(0.72, 0.95) / np.maximum(d @ n, 0.2))
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, c, dd = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    return np.asarray(centre, float) + r * d * k[:, None], np.concatenate([np.stack([a, b, dd], -1), np.stack([a, dd, c], -1)]).reshape(-1, 3)


def rock_colour(P, N=None, seed=0):
    """Rock under kelp, from the photographs (sheet 2, 43 to 45): grey brown stone, a pink crust of coralline algae in patches on the
    faces the light reaches, dark red turf, pale shell sand in the hollows."""
    P = np.asarray(P, float)
    big = fbm(P * 1.3 + 11, seed + 5, 3)
    mid = fbm(P * 6.0 + 3, seed + 9, 3)
    fine = fbm(P * 28.0, seed + 13, 2)
    stone = np.array([0.105, 0.098, 0.088]) * (1 + 0.30 * mid[:, None] + 0.18 * fine[:, None])
    up = np.ones(len(P)) if N is None else np.clip(N[:, 1] * 0.7 + 0.3, 0, 1)
    pink = S.step(0.05, 0.45, big + 0.5 * mid)[:, None] * up[:, None]
    col = stone * (1 - 0.8 * pink) + np.array([0.27, 0.105, 0.125]) * (1 + 0.25 * fine[:, None]) * 0.8 * pink
    turf = S.step(0.15, 0.6, -big + 0.6 * fbm(P * 9.0 + 40, seed + 21, 2))[:, None]
    col = col * (1 - 0.7 * turf) + np.array([0.060, 0.030, 0.022]) * 0.7 * turf
    return np.clip(col, 0.004, 0.9)


@functools.lru_cache(maxsize=64)
def holdfast(R=0.26, H=0.22, seed=0, detail=1.0):
    """The holdfast: a mound of root-like fingers that fork as they run out and down to the rock (photographs 16 and 17: a pile of pale
    cords, each a finger thick, the outer and youngest the palest). Its middle is at the origin, on the rock; y is up. -> points, faces, colours."""
    rng = np.random.default_rng(300 + seed)
    Ps, Fs, Cs, n = [], [], [], 0
    core, cf = lump([0, 0.10 * H, 0], 0.62 * R, 0.70 * H / (0.62 * R), 0.18, seed + 1, 18, 10)
    core[:, 1] = np.maximum(core[:, 1], -0.01)
    Ps.append(core), Fs.append(cf), Cs.append(np.broadcast_to([0.050, 0.034, 0.016], core.shape).copy())
    n += len(core)
    thick = 0.0085 * (R / 0.26) ** 0.5

    def cord(start, end, r0, r1, level, pieces=7):
        nonlocal n
        t = np.linspace(0, 1, pieces + 1)[:, None]
        line = start + (end - start) * t
        line[:, 1] = end[1] + (start[1] - end[1]) * (1 - t[:, 0] ** 2.3)             # out first, then down: a dome
        wig = rng.normal(0, 0.012 * R / 0.26, (pieces + 1, 3)) * np.sin(np.pi * t)
        line = line + wig
        line[:, 1] = np.maximum(line[:, 1], 0.4 * r1)
        P, F = tube(line, np.linspace(r0, r1, pieces + 1), 5 if detail >= 1 else 3)
        pale = np.clip(0.25 + 0.3 * level + rng.uniform(-0.15, 0.25), 0, 1) * (0.55 + 0.45 * np.repeat(t[:, 0], len(P) // (pieces + 1)))[:, None]
        Cs.append(np.array([0.085, 0.058, 0.022]) * (1 - pale) + np.array([0.46, 0.36, 0.115]) * pale)
        Ps.append(P), Fs.append(F + n)
        n += len(P)
        return line

    for k in range(int(38 * detail)):
        th = rng.uniform(0, 2 * np.pi)
        rho0, y0 = R * rng.uniform(0.05, 0.22), H * rng.uniform(0.35, 1.0)
        start = np.array([rho0 * np.cos(th), y0, rho0 * np.sin(th)])
        rho1 = R * rng.uniform(0.6, 1.05)
        th1 = th + rng.normal(0, 0.25)
        end = np.array([rho1 * np.cos(th1), 0.0, rho1 * np.sin(th1)])
        line = cord(start, end, thick, 0.7 * thick, 0)
        if detail < 0.5:
            continue
        for _ in range(2):                                                         # each forks, and the forks fork
            i = rng.integers(2, 5)
            th2 = th1 + rng.normal(0, 0.45)
            rho2 = R * rng.uniform(0.55, 1.1)
            l2 = cord(line[i], np.array([rho2 * np.cos(th2), 0.0, rho2 * np.sin(th2)]), 0.75 * thick, 0.5 * thick, 1, 5)
            if detail >= 1 and rng.uniform() < 0.7:
                th3 = th2 + rng.normal(0, 0.5)
                rho3 = R * rng.uniform(0.7, 1.15)
                cord(l2[rng.integers(1, 4)], np.array([rho3 * np.cos(th3), 0.0, rho3 * np.sin(th3)]), 0.55 * thick, 0.38 * thick, 2, 4)
    return np.concatenate(Ps), np.concatenate(Fs), np.concatenate(Cs)


@functools.lru_cache(maxsize=2)
def ledge(seed=2, nx=150, nd=120):
    """The rock of the layout (kelp_sketch): the ledge's top with its humps and cobbles, its face down to the forest's bed, and the bed.
    -> points, faces, colours."""
    far, wide = 15.0, 13.0
    d = 0.05 + far * np.linspace(0, 1, nd) ** 1.6
    u = np.linspace(0, 1, nx) ** 1.4 * wide
    D, U = np.meshgrid(d, u, indexing="ij")
    X = K.EDGE_X - K.EDGE_RUN * D + U
    Y = K.LEDGE_Y + K.LEDGE_RISE * D
    p = np.stack([X, np.zeros_like(X), -D], -1)
    hump = 0.10 * fbm(p * 0.9 + 7, seed, 3) + 0.035 * np.abs(fbm(p * 4.0, seed + 3, 3)) + 0.012 * fbm(p * 14, seed + 6, 2)
    edge = S.step(0.0, 0.5, U)                                                    # rounded over at the ledge's lip
    top = np.stack([X, Y + hump * (0.4 + 0.6 * edge) - 0.18 * (1 - edge) ** 2, -D], -1).reshape(-1, 3)
    Ps, Fs = [top], [_grid(nd, nx)]
    n = len(top)
    # the face: from the lip down to the bed, pushed in and out
    nh = 36
    h = np.linspace(0, 1, nh)
    D2, Hh = np.meshgrid(d, h, indexing="ij")
    lip = top.reshape(nd, nx, 3)[:, 0]
    Yf = lip[:, 1][:, None] + (K.DEEP - 0.05 - lip[:, 1][:, None]) * Hh
    q = np.stack([np.zeros_like(D2), Yf, -D2], -1)
    out = 0.22 * fbm(q * 0.8 + 3, seed + 11, 4) + 0.06 * fbm(q * 3.5, seed + 14, 3)
    Xf = lip[:, 0][:, None] - 0.25 * Hh + out * np.sin(np.pi * np.clip(Hh * 1.1, 0, 1)) - 0.3 * Hh ** 3
    face = np.stack([Xf, Yf, -D2], -1).reshape(-1, 3)
    ff = _grid(nd, nh)[:, ::-1]
    Ps.append(face), Fs.append(ff + n)
    n += len(face)
    # the bed
    nb = 60
    ub = -np.linspace(0, 1, nb) ** 1.3 * 16.0
    D3, Ub = np.meshgrid(d, ub, indexing="ij")
    foot = face.reshape(nd, nh, 3)[:, -1, 0]
    Xb = foot[:, None] + Ub
    pb = np.stack([Xb, np.zeros_like(Xb), -D3], -1)
    bed = np.stack([Xb, K.DEEP + 0.10 * fbm(pb * 0.7, seed + 20, 3) + 0.03 * np.abs(fbm(pb * 3.0, seed + 23, 2)), -D3], -1).reshape(-1, 3)
    Ps.append(bed), Fs.append(_grid(nd, nb)[:, ::-1] + n)
    P, F = np.concatenate(Ps), np.concatenate(Fs)
    return P, F, rock_colour(P, None, seed)


# ---------------------------------------------------------------------------------------------------------------- the forest, clothed

def forest(only=None):
    """The motion model's forest as its last run left it. Nothing is stepped here, and the kept file is not written."""
    from aquarium.tools import kelp_motion as M
    scene = M.Scene(only=only)
    path = scene.kept()
    if path.exists():
        f = scene.f
        with np.load(path) as k:
            f.x[:], f.v[:], f.nrm[:], f.att[:], scene.t = k["x"], k["v"], k["nrm"], k["att"], float(k["t"])
            f.shed[:] = k["shed"]
    else:
        scene.settle(0.0)
    return scene


def _spline(ctl, ns):
    """The motion model's own curve through a blade's nodes (kelp_motion.draw), at ns places. ctl: nb x 7 x 3."""
    s = np.linspace(0, 1, ns)
    k = np.minimum((s * 4).astype(int), 3)
    u = s * 4 - k
    b = np.stack([(1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u * u + 4) / 6, (-3 * u ** 3 + 3 * u * u + 3 * u + 1) / 6, u ** 3 / 6], 1)
    cen = sum(b[None, :, q, None] * ctl[:, k + q] for q in range(4))
    return cen, k, u


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def blade_frames(scene, sel, ns):
    """For the chosen blades: the middle line, the side and the face at ns places along each (nb x ns x 3)."""
    f = scene.f
    fl = scene.bl_node[sel]
    ctl = np.stack([f.att[fl], f.x[fl], f.x[fl + 1], f.x[fl + 2], f.x[fl + 3], f.x[fl + 4], 2 * f.x[fl + 4] - f.x[fl + 3]], 1)
    cen, k, u = _spline(ctl, ns)
    here = f.nrm[fl[:, None] + k[None] + 1]
    other = np.where((u < 0.5)[None, :, None], f.nrm[fl[:, None] + np.maximum(k, 1)[None]], f.nrm[fl[:, None] + np.minimum(k + 2, 4)[None]])
    share = np.abs(u - 0.5)[None, :, None]
    sign = np.where((here * other).sum(-1, keepdims=True) >= 0, 1.0, -1.0)
    nor = here * (1 - share) + other * share * sign
    for i in range(1, ns):
        flip = (nor[:, i] * nor[:, i - 1]).sum(-1) < 0
        nor[flip, i] *= -1
    t = _unit(np.gradient(cen, axis=1))
    side = _unit(np.cross(t, nor))
    nor = np.cross(side, t)
    long = np.linalg.norm(np.diff(cen, axis=1), axis=-1).sum(1)
    return cen, side, nor, long, fl


class Mesh:
    """Everything drawn, in the world. kind: a face's map (a blade kind of kelp_plant_skin, or -1: plain, the point's own colour).
    col: a blade's tint of its map, or a plain thing's colour. thk: a blade's share of its map's thickness; a plain thing's own thickness
    to light, or -1 where no light passes. part: which part a point belongs to."""

    def __init__(self):
        self.P, self.F, self.uv, self.kind, self.col, self.thk, self.part, self.owner, self.n = [], [], [], [], [], [], [], [], 0

    def add(self, P, F, col, thk=-1.0, part=ROCK, uv=None, kind=-1, owner=-1):
        P = np.asarray(P, float).reshape(-1, 3)
        F = np.asarray(F, np.int64).reshape(-1, 3)
        self.P.append(P), self.F.append(F + self.n)
        self.uv.append(np.zeros((len(P), 2)) if uv is None else np.asarray(uv, float).reshape(-1, 2))
        self.kind.append(np.broadcast_to(np.asarray(kind, np.int64), (len(F),)).copy())
        self.col.append(np.broadcast_to(np.asarray(col, float), (len(P), 3)).copy())
        self.thk.append(np.broadcast_to(np.asarray(thk, float), (len(P),)).copy())
        self.part.append(np.broadcast_to(np.asarray(part, np.int64), (len(P),)).copy())
        self.owner.append(np.broadcast_to(np.asarray(owner, np.int64), (len(P),)).copy())
        self.n += len(P)

    def done(self):
        c = np.concatenate
        return {"P": np.ascontiguousarray(c(self.P)), "F": np.ascontiguousarray(c(self.F)), "uv": np.ascontiguousarray(c(self.uv)),
                "kind": np.ascontiguousarray(c(self.kind)), "col": np.ascontiguousarray(c(self.col)), "thk": np.ascontiguousarray(c(self.thk)),
                "part": np.ascontiguousarray(c(self.part)), "owner": np.ascontiguousarray(c(self.owner))}


def build(scene, eye, plants=None, rock=True, far=99.0, seed=4):
    """The forest in the world, clothed. plants: which (by the layout's number; None: all). far: plants further behind the glass are left out."""
    from aquarium.tools import kelp_motion as M
    f = scene.f
    rng = np.random.default_rng(seed)
    out = Mesh()
    nplants = len(f.plants)
    keep = np.array([(plants is None or k in plants) and f.plants[k][1] <= far for k in range(nplants)])
    level = np.array([next(i for i, row in enumerate(DETAIL) if d < row[0]) for (x, d, foot, tall) in f.plants])
    firsts = np.array([fr[0] for fr in f.fronds])
    counts = np.array([fr[1] for fr in f.fronds])
    # -- blades and their floats
    rope = f.par[scene.bl_node]
    fi = np.searchsorted(firsts, rope, side="right") - 1
    along = (rope - firsts[fi] + f.pf[scene.bl_node]) / np.maximum(counts[fi] - 1, 1)            # 0 at the holdfast, 1 at the frond's tip
    nb = len(scene.bl_node)
    r = rng.uniform(size=nb)
    kind = np.where(along > 0.90, 1, np.where(r < np.clip(0.45 - 0.6 * along, 0.04, 0.4), 2, np.where(r > 0.80, 3, 0)))
    shape = rng.integers(0, 3, nb)
    mirror = rng.choice([-1.0, 1.0], nb)
    tint = rng.uniform(0.82, 1.2, nb)[:, None] * (1 + rng.normal(0, 0.05, (nb, 3)))
    dense = rng.uniform(0.85, 1.3, nb)
    for lv, (_, ns, na, sub, sides) in enumerate(DETAIL):
        fs = float_shape() if lv == 0 else float_shape(7, 6)
        mine = keep[scene.bl_plant] & (level[scene.bl_plant] == lv)
        if not mine.any():
            continue
        for kd in range(4):
            for sh in range(3):
                sel = np.flatnonzero(mine & (kind == kd) & (shape == sh))
                if not len(sel):
                    continue
                tpl = blade(kd, ns, na, sh)
                # the motion model gives a far plant fewer, bigger ribbons (one for two beyond 2.5 m, one for three beyond 6 m): each is
                # drawn as that many blades end to end along it, as blades hang one after another down a frond
                thin = lv + 1
                cen, side, nor, long, fl = blade_frames(scene, sel, (ns - 1) * thin + 1)
                for piece in range(thin):
                    part = slice(piece * (ns - 1), (piece + 1) * (ns - 1) + 1)
                    w = (long / thin / S.LONG[kd] * (1.0 if thin == 1 else 1.15))[:, None, None, None]
                    a = tpl["a"][None, :, :, None] * (mirror[sel] * (-1.0) ** piece)[:, None, None, None]
                    P = cen[:, part, None] + side[:, part, None] * a * w + nor[:, part, None] * tpl["y"][None, :, :, None] * w
                    uv = np.broadcast_to(tpl["uv"][None], (len(sel), ns, na, 2))
                    faces = (tpl["faces"][None] + (np.arange(len(sel)) * ns * na)[:, None, None]).reshape(-1, 3)
                    out.add(P, faces, np.repeat(tint[sel], ns * na, 0), np.repeat(dense[sel], ns * na), BLADE, uv, kd, np.repeat(scene.bl_plant[sel], ns * na))
                long = long / thin
                if lv == 2:
                    continue
                # the float: from its stalk on the rope to where the blade leaves it
                base, ax = f.att[fl], f.x[fl] - f.att[fl]
                t = _unit(ax)
                n0 = _unit(nor[:, 0] - (nor[:, 0] * t).sum(-1, keepdims=True) * t)
                s0 = np.cross(t, n0)
                R = (0.009 + 0.022 * scene.bl_wide[sel])[:, None, None]
                neck_x = np.maximum(0.03 * long / S.LONG[kd], 0.004)[:, None, None]
                rz, nk = fs["r"][None, :, None], fs["neck"][None, :, None]
                rx = R * rz * (1 - nk) + neck_x * nk
                ry = R * rz * (1 - nk) + 0.002 * nk
                ca, sa = np.cos(fs["ang"])[None, None, :], np.sin(fs["ang"])[None, None, :]
                Pf = (base[:, None, None] + ax[:, None, None] * fs["z"][None, :, None, None] + s0[:, None, None] * (rx * ca)[..., None]
                      + n0[:, None, None] * (ry * sa)[..., None])
                per = len(fs["z"]) * len(fs["ang"])
                ff = (fs["faces"][None] + (np.arange(len(sel)) * per)[:, None, None]).reshape(-1, 3)
                gold = np.array([0.20, 0.145, 0.04]) * (0.75 + 0.5 * S.step(0.15, 0.5, fs["z"]))[:, None]
                colf = np.broadcast_to(gold[None, :, None], (len(sel), len(fs["z"]), len(fs["ang"]), 3)) * tint[sel][:, None, None]
                thf = np.broadcast_to((2.6 - 1.5 * S.step(0.15, 0.4, fs["z"]))[None, :, None], (len(sel), len(fs["z"]), len(fs["ang"])))
                out.add(Pf, ff, colf.reshape(-1, 3), thf.reshape(-1), FLOAT, owner=np.repeat(scene.bl_plant[sel], per))
    # -- stipes and growing tips
    tip = blade(4, 25, 7, 0)
    for (first, count, which) in f.fronds:
        if not keep[which]:
            continue
        lv = level[which]
        sub, sides = DETAIL[lv][3], DETAIL[lv][4]
        X = f.x[first:first + count]
        if sub > 1:                                                              # a smooth curve through the rope's nodes
            Xp = np.concatenate([2 * X[:1] - X[1:2], X, 2 * X[-1:] - X[-2:-1]])
            u = np.linspace(0, 1, sub, endpoint=False)[None, :, None]
            p0, p1, p2, p3 = Xp[:-3, None], Xp[1:-2, None], Xp[2:-1, None], Xp[3:, None]
            line = 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)
            line = np.concatenate([line.reshape(-1, 3), X[-1:]])
        else:
            line = X
        s = np.linspace(0, 1, len(line))
        long = (count - 1) * float(f.rest[first + 1])
        radius = 0.0025 + 0.0030 * np.clip(1 - s * long / 1.2, 0, 1) ** 2                 # thicker in its first metre
        Pt, Ft = tube(line, radius * (1.0 if lv == 0 else 1.3 if lv == 1 else 1.8), sides, f.nrm[first])
        tone = np.array([0.15, 0.095, 0.03]) * rng.uniform(0.8, 1.25)
        out.add(Pt, Ft, tone, 3.0, STIPE, owner=which)
        if lv == 2 or count < 3:
            continue
        # the growing tip, on the last link, curled over in the rope's own frame
        t = _unit(X[-1] - X[-2])
        e = f.nrm[first + count - 1]
        e = _unit(e - (e @ t) * t)
        sd = np.cross(t, e)
        Lt = rng.uniform(0.12, 0.20)
        wt = Lt / S.LONG[4]
        ss = tip["s"]
        th = 2.2 * ss ** 1.2
        way = np.cos(th)[:, None] * t + np.sin(th)[:, None] * e
        cen = X[-1] + np.concatenate([[np.zeros(3)], np.cumsum((way[1:] + way[:-1]) / 2 * np.diff(ss)[:, None] * Lt, 0)])
        nrm = -np.sin(th)[:, None] * t + np.cos(th)[:, None] * e
        Pb = cen[:, None] + sd[None, None] * (tip["a"] * wt)[..., None] + nrm[:, None] * (tip["y"] * wt)[..., None]
        out.add(Pb, tip["faces"], np.array([0.9, 0.9, 0.9]) * rng.uniform(0.9, 1.1), 1.2, TIP, tip["uv"], 4, which)
    # -- a far plant, which the motion model made of fewer fronds, is drawn several times over, each turned about its own column
    m = out.done()
    for k in range(nplants):
        if not keep[k] or len(COPIES[level[k]]) < 2:
            continue
        idx = np.flatnonzero(m["owner"] == k)
        if not len(idx):
            continue
        fm = m["owner"][m["F"][:, 0]] == k
        back = np.full(len(m["P"]), -1, np.int64)
        back[idx] = np.arange(len(idx))
        first, count, _ = max((fr for fr in f.fronds if fr[2] == k), key=lambda fr: fr[1])
        X = f.x[first:first + count]
        order = np.argsort(X[:, 1] + 1e-6 * np.arange(count))
        Pk = m["P"][idx]
        cx, cz = np.interp(Pk[:, 1], X[order, 1], X[order, 0]), np.interp(Pk[:, 1], X[order, 1], X[order, 2])
        for turn in COPIES[level[k]][1:]:
            ca, sa = np.cos(turn), np.sin(turn)
            dx, dz = Pk[:, 0] - cx, Pk[:, 2] - cz
            Q = np.stack([cx + ca * dx - sa * dz, Pk[:, 1], cz + sa * dx + ca * dz], 1)
            out.add(Q, back[m["F"][fm]], m["col"][idx], m["thk"][idx], m["part"][idx], m["uv"][idx], m["kind"][fm], k)
    # -- holdfasts
    for k, (x, d, foot, tall) in enumerate(f.plants):
        if not keep[k]:
            continue
        R, H = (0.26, 0.22) if tall else (0.13, 0.12)
        Ph, Fh, Ch = holdfast(R, H, k, 1.0 if level[k] == 0 else 0.6 if level[k] == 1 else 0.3)
        out.add(Ph + [x, foot - 0.01, -d], Fh, Ch, -1.0, HOLD)
    if rock:
        Pl, Fl, Cl = ledge()
        out.add(Pl, Fl, Cl, -1.0, ROCK, kind=-2)
        for k, (x, d, r, sunk) in enumerate(K.BOULDERS):
            if d > far:
                continue
            Pb, Fb = lump([x, float(K.ledge_top(x, d)) + r * (1 - 2 * sunk), -d], r, 0.8, 0.16, 40 + k, 72 if d < 5 else 40, 44 if d < 5 else 24)
            out.add(Pb, Fb, rock_colour(Pb, None, 40 + k), -1.0, ROCK, kind=-2)
    return out.done()


# ---------------------------------------------------------------------------------------------------------------- the meshes, written

def export():
    """Every mesh and map into <workspace>/assets/kelp/, and what each is in kelp-shapes.json."""
    from aquarium.tools import scene_glb as G
    out = G.folder("kelp")
    rows = []

    def put(name, P, F, uvs, col, what, data):
        P = np.asarray(P, float)
        G.glb(out / f"{name}.glb", name, P, F, G.smooth(P, F), uvs, col)
        c = G.check(out / f"{name}.glb")
        rows.append({"file": f"{name}.glb", "what": what, "size_m": [round(float(b - a), 4) for a, b in zip(c["min"], c["max"])], "points": c["points"],
                     "triangles": c["faces"], "vertex_data": data, "check": {k: c[k] for k in ("finite", "normal_length", "winding_agrees", "flat_faces", "uv_sets")}})

    blade_data = ("x across, y out of the blade's plane (its ruffle), z from the float to the tip. UV0: its place in the maps (its kind is the "
                  "k-th fifth of the width). UV1: (a, s): a across in blade widths (0 its middle line), s 0 at the float .. 1 at the tip: the motion "
                  "puts a point at middle(s) + side(s) * a * width + face(s) * y * width. Colour: red 0.5 + y / 0.5 (the ruffle, in blade widths), green "
                  "|a| / 0.6 (how far out toward the margin), blue the ribbon link it lies on (0, 1/3, 2/3, 1 by quarters of s), alpha 1. "
                  "It bends about x at every section; nothing bends edgewise.")
    for kind in range(S.KINDS):
        for lv, (_, ns, na, _, _) in enumerate(DETAIL if kind < 4 else [(0, 25, 7, 0, 0)]):
            t = blade(kind, ns, na, 0)
            W, L = NOMINAL, NOMINAL * S.LONG[kind]
            P = np.stack([t["a"] * W, t["y"] * W, np.broadcast_to(t["s"][:, None], t["a"].shape) * L], -1).reshape(-1, 3)
            uv0 = t["uv"].reshape(-1, 2) * [1 / S.KINDS, 1] + [kind / S.KINDS, 0]
            uv1 = np.stack([t["a"], np.broadcast_to(t["s"][:, None], t["a"].shape)], -1).reshape(-1, 2)
            link = np.minimum((uv1[:, 1] * 4).astype(int), 3) / 3
            col = np.stack([0.5 + t["y"].reshape(-1) / 0.5, np.abs(uv1[:, 0]) / 0.6, link, np.ones(len(P))], -1)
            name = f"SM_KelpBlade_{S.NAMES[kind].capitalize()}_L{lv}" if kind < 4 else "SM_KelpTip"
            put(name, P, t["faces"], [uv0, uv1], col, f"a blade, kind '{S.NAMES[kind]}', {ns} sections by {na} across, made {W} m wide and {L:.3f} m long", blade_data)
    fs = float_shape()
    R, Lf = 0.014, 0.055
    ca, sa = np.cos(fs["ang"])[None], np.sin(fs["ang"])[None]
    rx = (R * fs["r"] * (1 - fs["neck"]) + 0.0045 * fs["neck"])[:, None]
    ry = (R * fs["r"] * (1 - fs["neck"]) + 0.002 * fs["neck"])[:, None]
    P = np.stack([rx * ca, ry * sa, np.broadcast_to(fs["z"][:, None] * Lf, (len(fs["z"]), len(fs["ang"])))], -1).reshape(-1, 3)
    uv = np.stack([np.broadcast_to(fs["ang"][None] / 6.2832, (len(fs["z"]), len(fs["ang"]))), np.broadcast_to(fs["z"][:, None], (len(fs["z"]), len(fs["ang"])))], -1).reshape(-1, 2)
    col = np.stack([np.repeat(fs["r"], len(fs["ang"])), np.repeat(fs["neck"], len(fs["ang"])), np.zeros(len(P)), np.ones(len(P))], -1)
    put("SM_KelpFloat", P, fs["faces"], [uv, uv], col, "a float with its stalk: 5.5 cm long, 2.8 cm across; z 0 at the rope, the blade leaves it at z 0.055",
        "rigid: it turns about its foot (z 0) with the blade's first section. x is the blade's side, y its face. UV: round it, along it. "
        "Colour: red its radius as a share of the widest, green how far the point is the blade's flat neck (scale that part to the blade's base).")
    line = np.stack([np.zeros(33), np.zeros(33), np.linspace(0, 1, 33)], 1)
    P, F = tube(line, 0.0035, 6)
    uv = np.stack([np.tile(np.arange(6) / 6, 33), np.repeat(np.linspace(0, 1, 33), 6)], 1)
    put("SM_KelpStipe", P, F, [uv, uv], np.ones((len(P), 4)), "a metre of stipe, 7 mm thick, straight along z: 32 pieces, 6 sides",
        "UV: round it, along it (v 0..1 is its length). Bent by the frond's rope: a point goes to rope(v) + its own x and y in the rope's frame.")
    for name, R, H in (("SM_KelpHoldfast", 0.26, 0.22), ("SM_KelpHoldfast_Young", 0.13, 0.12)):
        P, F, C = holdfast(R, H, 0, 1.0)
        z = np.zeros((len(P), 2))
        put(name, P, F, [z, z], np.concatenate([C ** (1 / 2.2), np.ones((len(P), 1))], 1), f"a holdfast {2 * R:.2f} m across and {H:.2f} m high, y up, its middle on the rock at the origin",
            "does not move. Colour: its own (sRGB), the pale young cords outside.")
    P, F = lump([0, 0, 0], 0.5, 0.8, 0.16, 40, 56, 34)
    z = np.zeros((len(P), 2))
    put("SM_KelpBoulder", P, F, [z, z], np.concatenate([rock_colour(P, None, 40) ** (1 / 2.2), np.ones((len(P), 1))], 1), "a boulder about a metre across, y up",
        "does not move. Colour: its own (sRGB): stone, pink crust, dark turf.")
    P, F, C = ledge()
    z = np.stack([P[:, 0] / 4, P[:, 2] / 4], 1)
    put("SM_KelpLedge", P, F, [z, z], np.concatenate([C ** (1 / 2.2), np.ones((len(P), 1))], 1), "the layout's rock in the world's own place: the ledge's top, its face, the forest's bed",
        "does not move. UV: a quarter turn a metre over the plan. Colour: its own (sRGB).")
    maps = S.write(out)
    doc = {"made_by": "aquarium/tools/kelp_plant.py export", "maps": maps,
           "maps_are": "T_KelpBlade_C: colour and, in alpha, where the blade is (five kinds side by side: strap, young, old, broad, tip). T_KelpBlade_T: red thickness "
                       "to light (0..1 = 0..4 sheets; what passes is exp(-thickness * (0.50, 0.68, 3.0))), green relief height. T_KelpBlade_N: the relief as normals.",
           "blade_long_over_wide": dict(zip(S.NAMES, S.LONG)), "meshes": rows}
    (out / "kelp-shapes.json").write_text(json.dumps(doc, indent=1))
    for r in rows:
        print(f"{r['file']:34s} {r['triangles']:6d} triangles  {r['size_m']}  {r['check']}")
    print(out / "kelp-shapes.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("export", "count"))
    a = ap.parse_args()
    if a.what == "export":
        return export()
    scene = forest()
    m = build(scene, None)
    print({k: v.shape for k, v in m.items()}, {n: int((m["part"] == i).sum()) for i, n in enumerate(("blade", "float", "stipe", "tip", "holdfast", "rock"))})
    f = scene.f
    long = np.array([f.rest[b + 1:b + 5].sum() for b in scene.bl_node])
    for k in sorted(set(scene.bl_plant.tolist())):
        mine = long[scene.bl_plant == k]
        x, d, foot, tall = f.plants[k]
        fr = [c for a, c, w in f.fronds if w == k]
        print(f"plant {k:2d} at x {x:5.2f}, {d:4.1f} m behind the glass, {'tall' if tall else 'young'}: {len(fr)} fronds, {len(mine)} blades, "
              f"lengths m: least {mine.min():.2f}, quarter {np.percentile(mine, 25):.2f}, middle {np.median(mine):.2f}, three quarters {np.percentile(mine, 75):.2f}, most {mine.max():.2f}")


if __name__ == "__main__":
    main()

"""The jellies' meshes and drawings for Unreal: writes <workspace>/assets/jellies/ (glb, png, jellies.json). No Unreal and no graphics card needed.
What each part's coordinates mean is in aquarium/handover/jellies-contract.md, section 3.

    nice -n 19 python -m aquarium.tools.jellies_export [mesh] [drawing] [spec] [check] [picture OUT.png]     # default: the first four

The shader puts every point where the texture of points says, so a rest position only has to be sensible: an open bell 16 cm across, its strands and arms
hanging, origin at the crown. Frame as docs/AQUARIUM.md: metres, back +Y; angle a round the bell is at x = cos a, z = sin a.
Vertex colour (not in the contract, nothing has to read it): r a strand's own random number, g how many of the nearest level's strands it stands for, / 8.
"""
from __future__ import annotations

import json
import math
import struct
import sys

import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline

from aquarium.tools import unreal_run as ur
from aquarium.tools.common import assets, win

OUT = assets() / "jellies"
TAU = 2 * math.pi
RADIUS = 0.08                                   # the open bell, metres
# rows from crown to rim, steps round | strands, steps along | arms: steps along, across | mouth skirt: steps along, round
LEVELS = {"Moon": [dict(dome=(24, 128), under=(28, 128), strands=(300, 10), arms=(64, 10)),
                   dict(dome=(12, 48), under=(14, 48), strands=(120, 5), arms=(24, 5)),
                   dict(dome=(6, 32), under=(7, 32), strands=(48, 3), arms=(12, 4))],
          "Crystal": [dict(dome=(24, 96), under=(26, 96), strands=(72, 26), skirt=(10, 72)),
                      dict(dome=(12, 48), under=(14, 48), strands=(48, 12), skirt=(5, 48)),
                      dict(dome=(6, 32), under=(7, 32), strands=(24, 8), skirt=(3, 24))]}
MOST = {"Moon": (25000, 5000, 1650), "Crystal": (15000, 5000, 1650)}     # triangles
SWITCH = (420, 140)                             # the bell's width in lines of a 2160-line picture at which the next level takes over
REACH = {"Moon": 0.60, "Crystal": 0.90}         # half the box an animal is culled by: it can hang any way, and the instance never turns
SPECKS = (576, 16)                              # texels, rows
TANK = ((-4.0, 4.0), (-1.6, 1.6), (-5.0, 0.0))  # where the specks lie at rest
FULL = {"Moon": (1.0, 1.5, 1.0), "Crystal": (1.0, 1.0, 1.0)}             # what 255 stands for in each channel of the drawings
NU, NPHI = 1024, 4096


# ---------------------------------------------------------------- the open bell and what hangs from it, in radii

def profile(u):
    """(radius, height) of the outer skin at arc share u: the prototype's open bell (clip/bell.py OPEN), with the crown at 0."""
    s = np.linspace(0, 1, 401)
    a = np.radians(np.interp(s, [0, .2, .5, .8, 1], [2, 10, 24, 36, 40]))
    a = CubicSpline(s[::50], a[::50], bc_type="natural")(s)
    r, y = (np.r_[0, np.cumsum((f[1:] + f[:-1]) / 2)] for f in (np.cos(a), -np.sin(a)))
    return np.interp(u, s, r / r[-1]), np.interp(u, s, y / r[-1])


def gel(kind, u):
    """How far the under sheet lies below the skin."""
    u = np.clip(u, 0, 1)
    return 0.30 * (1 - u ** 2.4) ** 0.8 + 0.012 if kind == "Moon" else 0.40 * (1 - u * u) ** 0.9 + 0.012


def tentacles():
    """The crystal jelly's 72, uneven, and which of them stand in a gap of the broken rim line: every third (the far level's 24) always does."""
    r = np.random.default_rng(31)
    at = (np.arange(72) + r.uniform(-0.30, 0.30, 72) + 0.5) / 72
    gap = np.arange(72) % 3 == 0
    gap[r.choice(np.flatnonzero(~gap), 29, replace=False)] = True
    return at, gap


def strands(kind, level):
    """(position round the rim 0..1, random number, how many it stands for). Each level keeps some of the last one's, so none of them moves when the level changes."""
    n = [lv["strands"][0] for lv in LEVELS[kind]]
    k = np.arange(n[0])
    at = ((k + 0.4 * np.sin(k * 2.4)) / n[0]) % 1 if kind == "Moon" else tentacles()[0]
    own = np.random.default_rng(32).uniform(0, 1, n[0])
    keep = k
    for a, b in zip(n[:level], n[1:level + 1]):
        keep = keep[(np.arange(b) * a) // b]
    return at[keep], own[keep], n[0] / n[level]


class Sheets:
    """Grids of points joined into one mesh, each part with its own corners."""
    def __init__(self):
        self.p, self.f, self.n, self.uv0, self.uv1, self.c, self.count = [], [], [], [], [], [], 0

    def grid(self, P, uv0, uv1, colour=(0, 0.125), crown=False):
        """P [rows, columns, 3] seen from its front with rows going down and columns to the right; crown: the first row is one place."""
        a, b = P.shape[:2]
        i, j = (g.ravel() for g in np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij"))
        q = i * b + j
        w = ((i + j) % 2 == 0)[:, None]                             # the diagonal alternates, so no slant shows when it folds
        one = np.where(w, np.stack([q, q + b, q + b + 1], 1), np.stack([q, q + b, q + 1], 1))
        two = np.where(w, np.stack([q, q + b + 1, q + 1], 1), np.stack([q + 1, q + b, q + b + 1], 1))
        if crown:                                                   # one triangle there, not two
            one[i == 0] = np.stack([q, q + b, q + b + 1], 1)[i == 0]
            two = two[i > 0]
        f = np.concatenate([one, two])
        n = np.zeros((a * b, 3))
        p = P.reshape(-1, 3)
        fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
        for c in range(3):
            np.add.at(n, f[:, c], fn)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
        if crown:
            n[:b] = 0, 1, 0
        full = lambda *v: np.stack([np.broadcast_to(x, (a, b)).ravel() for x in v], -1)
        self.p.append(p); self.f.append(f + self.count); self.n.append(n)
        self.uv0.append(full(*uv0)); self.uv1.append(full(*uv1)); self.c.append(full(*colour, 0, 1))
        self.count += a * b

    def done(self):
        return dict(zip(("points", "faces", "normals", "uv0", "uv1", "colours"), (np.concatenate(x) for x in (self.p, self.f, self.n, self.uv0, self.uv1, self.c))))


def ring(a):
    return np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], -1)


def animal(kind, level):
    size, s = LEVELS[kind][level], Sheets()
    up = np.array([0, 1.0, 0])
    for part, name in enumerate(("dome", "under")):
        rows, round_ = size[name]
        u = (1 - (1 - np.arange(rows + 1) / rows) ** 2)[:, None]    # bunched to the rim, where it bends
        t = np.arange(round_ + 1) / round_                          # the seam doubled
        r, y = profile(u)
        if part:
            r, y = r * (1 - 0.55 * gel("Moon", u)), y - gel(kind, u)
        P = (r[..., None] * ring(t * TAU)[None] + y[..., None] * up) * RADIUS
        # looked at from outside, angle grows to the left: the outside is the front of both sheets
        s.grid(P[:, ::-1], (u, t[None, ::-1]), (part, 0), crown=True)
    rim_r, rim_y = (float(v) for v in profile(1.0))
    n, steps = strands(kind, level)[0].size, size["strands"][1]
    along = np.arange(steps + 1) / steps
    for at, own, many in zip(*strands(kind, level)[:2], [strands(kind, level)[2]] * n):
        out, side = ring(np.array(at * TAU)), ring(np.array(at * TAU + TAU / 4))
        length = (0.40 * (0.35 + 0.9 * own)) if kind == "Moon" else 1.0 + 1.6 * own
        q = along[:, None] * length
        line = (rim_r + 0.10 * np.sin(q * 1.6 + own * 0.6)) * out + (rim_y - 0.97 * q) * up
        half = 0.004 * side
        s.grid(np.stack([line + half, line - half], 1) * RADIUS, (along[:, None], np.array([[0.0, 1.0]])), (2, at), (own, many / 8))
    if kind == "Moon":
        steps, wide = size["arms"]
        q, v = (np.arange(steps + 1) / steps)[:, None], (np.arange(wide + 1) / wide)[None]
        half = 0.27 * (0.35 + 0.65 * np.sin(np.pi * np.minimum(1, 0.12 + 1.1 * q)) ** 2) * (1 - 0.75 * q * q)
        for a in range(4):
            c = TAU * (a + 0.5) / 4
            out, side = ring(np.array(c)), ring(np.array(c + TAU / 4))
            x = 2 * v - 1
            frill = np.abs(x) ** 1.6 * np.minimum(1, 0.15 + 3.5 * q) * half * (0.45 * np.sin(31 * q + 2.4 * np.sin(6 * q + a) + np.where(x > 0, 1, 2.3)) + 0.45 * x * x)
            P = (0.16 + 0.12 * q + frill)[..., None] * out + (half * -x)[..., None] * side + (-0.34 - 1.75 * q + 0 * x)[..., None] * up
            s.grid(P * RADIUS, (q, v), (3, a))
    t = np.arange(size["under"][1] + 1) / size["under"][1]
    P = rim_r * ring(t * TAU)[None] + (rim_y - 0.012 + np.array([0.006, -0.006]))[:, None, None] * up
    s.grid(P[:, ::-1] * RADIUS, (np.array([[0.0], [1.0]]), t[None, ::-1]), (4, 0))
    if kind == "Crystal":                                           # a short frilled skirt from the stomach's edge
        steps, round_ = size["skirt"]
        q, t = (np.arange(steps + 1) / steps)[:, None], (np.arange(round_ + 1) / round_)[None]
        r0, y0 = profile(0.33)
        r = 0.80 * r0 * (1 - 0.45 * q) * (1 + q * (0.16 * np.sin(8 * TAU * t + 2 * q) + 0.07 * np.sin(17 * TAU * t + 1)))
        y = y0 - gel(kind, 0.33) - 0.30 * q * (1 + 0.15 * np.sin(5 * TAU * t))
        P = r[..., None] * ring(t * TAU) + (y + 0 * t)[..., None] * up
        s.grid(P[:, ::-1] * RADIUS, (q, t[:, ::-1]), (5, 0))
    return s.done()


def specks():
    wide, rows = SPECKS
    r = np.random.default_rng(33)
    lo, hi = np.array(TANK).T
    at = lo + (hi - lo) * r.uniform(0, 1, (wide * rows, 3))
    at[:2] = lo, hi                                                 # so the mesh's bounds are the whole tank
    corner = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])
    P = at[:, None] + np.concatenate([(corner - 0.5) * [0.001, -0.001], np.zeros((4, 1))], 1)
    row, x = np.divmod(np.arange(wide * rows), wide)
    f = (np.arange(wide * rows)[:, None, None] * 4 + np.array([[0, 2, 1], [0, 3, 2]])).reshape(-1, 3)
    n = np.tile([0, 0, 1.0], (len(at) * 4, 1))
    return {"points": P.reshape(-1, 3), "faces": f, "normals": n, "uv0": np.tile(corner, (len(at), 1)), "uv1": np.repeat(np.stack([x, 64 + row], 1), 4, 0).astype(float),
            "colours": np.ones((len(n), 4))}


# ---------------------------------------------------------------- files

def write(name, m):
    """One mesh, no material, two coordinate sets in 32-bit floats."""
    blob, views, acc = bytearray(), [], []

    def add(a, ctype, kind, target, **extra):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(acc) - 1

    p = m["points"].astype("<f4")
    at = {"POSITION": add(p, 5126, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": add(m["normals"].astype("<f4"), 5126, "VEC3", 34962),
          "TEXCOORD_0": add(m["uv0"].astype("<f4"), 5126, "VEC2", 34962), "TEXCOORD_1": add(m["uv1"].astype("<f4"), 5126, "VEC2", 34962),
          "COLOR_0": add(np.rint(np.clip(m["colours"], 0, 1) * 255).astype("u1"), 5121, "VEC4", 34962, normalized=True)}
    index = add(m["faces"].astype("<u4").reshape(-1), 5125, "SCALAR", 34963)
    doc = {"asset": {"version": "2.0", "generator": "screen-machine aquarium"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
           "meshes": [{"name": name, "primitives": [{"attributes": at, "indices": index}]}], "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    path = OUT / f"{name}.glb"
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)
    print(f"{path.name}: {len(p)} points, {len(m['faces'])} triangles, {path.stat().st_size / 1e6:.2f} MB", flush=True)


def read(name):
    """The file back again, as the importer will find it."""
    b = (OUT / f"{name}.glb").read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    doc, body = json.loads(b[20:20 + n]), b[28 + n:]

    def get(i):
        a, v = doc["accessors"][i], doc["bufferViews"][doc["accessors"][i]["bufferView"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(body, {5126: "<f4", 5125: "<u4", 5121: "u1"}[a["componentType"]], a["count"] * wide, v["byteOffset"]).reshape(-1, wide)
    p = doc["meshes"][0]["primitives"][0]
    out = {k: get(p["attributes"][g]) for k, g in (("points", "POSITION"), ("normals", "NORMAL"), ("uv0", "TEXCOORD_0"), ("uv1", "TEXCOORD_1"), ("colours", "COLOR_0"))}
    return {**out, "faces": get(p["indices"]).reshape(-1, 3)}


def names(kind):
    return [f"SM_Jelly{kind}" + (f"_L{i}" if i else "") for i in range(3)]


def mesh():
    for kind in LEVELS:
        for i, name in enumerate(names(kind)):
            write(name, animal(kind, i))
    write("SM_JellySpecks", specks())


# ---------------------------------------------------------------- the drawings: angle across, u down, light given off

def lay(tex, row, p, s, amp):
    """One row of a soft line at angle p, exp(-(d / s)^2). Lines join, they do not add up where they cross."""
    k = int(3 * s / TAU * NPHI) + 2
    c = round(p / TAU * NPHI)
    j = np.arange(c - k, c + k + 1)
    a = amp * np.exp(-(((j + 0.5) / NPHI * TAU - p) / s) ** 2)
    tex[row, j % NPHI] = 1 - (1 - tex[row, j % NPHI]) * (1 - a)


def rows():
    return ((np.arange(NU) + 0.5) / NU)[:, None], (np.arange(NPHI) + 0.5) / NPHI * TAU


def moon_drawing():
    """R branching canals and the ring canal, G the four horseshoes, B fine muscle streaks. The prototype's drawing (clip/glow.py canals), its net
    of canals filled out to the owner's picture."""
    r = np.random.default_rng(10)
    u, phi = rows()
    lines = np.zeros((NU, NPHI), np.float32)

    def trace(p0, u0, u1, p1, amp, wide):
        a, b = r.uniform(0, TAU, 2)
        for i in range(int(u0 * NU), int(u1 * NU)):
            t = (i / NU - u0) / (u1 - u0)
            p = p0 + (p1 - p0) * (1 - (1 - t) ** 2) + min(1, 6 * t) * (0.008 * math.sin(7 * t + a) + 0.0016 * math.sin(19 * t + b))
            lay(lines, i, p, max(wide / max(i / NU, 0.05), 0.0026), amp * min(1, (i / NU - u0) / 0.02 + 0.3))

    def fork(p, u0, u1, p1, amp, wide, deep):
        """A canal and what branches from it, each time two finer ones, one to each side."""
        trace(p, u0, u1, p1, amp, wide)
        for side in (-1, 1) if deep else ():
            s = r.uniform(*((0.44, 0.54), (0.60, 0.74), (0.78, 0.88))[3 - deep])
            q = p + (p1 - p) * (1 - (1 - (s - u0) / (u1 - u0)) ** 2)
            fork(q, s, u1, q + side * r.uniform(*((0.15, 0.22), (0.045, 0.075), (0.015, 0.028))[3 - deep]), amp * 0.78, wide * 0.87, deep - 1)
    for k in range(16):
        p = TAU * (k + 0.5) / 16 + r.normal(0, 0.02)
        if k % 2:                                                   # nearly straight ones between the branched ones
            fork(p, 0.42, 0.99, p + r.normal(0, 0.02), 0.7, 0.0035, 1)
        else:
            fork(p, 0.40, 0.99, p, 1.0, 0.0045, 3)
    lines = 1 - (1 - lines) * (1 - 0.7 * np.exp(-((u - 0.985) / 0.007) ** 2))
    n = np.zeros(NPHI)
    for f, a in ((180, 1), (260, .8), (410, .6)):
        n += a * np.cos(f * phi + 2.5 * np.sin(3 * phi + r.uniform(0, 6)) + r.uniform(0, 6))
    streak = (0.5 + 0.5 * np.tanh(n)) * np.clip((u - 0.45) / 0.2, 0, 1) * np.clip((0.96 - u) / 0.1, 0, 1)
    x, y = u * np.cos(phi), u * np.sin(phi)
    gonad = np.zeros((NU, NPHI))
    for k in range(4):
        a = TAU * k / 4 + r.normal(0, 0.05)
        dx, dy = x - 0.235 * math.cos(a), y - 0.235 * math.sin(a)
        lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        ly = ly * r.uniform(0.92, 1.08)
        d, th = np.hypot(lx, ly), np.arctan2(ly, lx)                # th 0 points outward; the opening is toward the middle
        rad = 0.108 * (1 + 0.05 * np.cos(3 * th + r.uniform(0, 6)))
        shut = np.clip((2.35 - np.abs(th)) / 0.35, 0, 1)
        shut = shut * shut * (3 - 2 * shut)
        gonad += shut * (np.exp(-((d - rad) / 0.020) ** 2) + 0.35 * np.exp(-((d - rad) / 0.045) ** 2)) * (1 + 0.07 * np.cos(23 * th + 2 * np.sin(5 * th)))
        gonad += 0.18 * np.clip((rad - d) / 0.03, 0, 1)
    return np.stack([lines, gonad, streak], -1)


def crystal_drawing():
    """R the stomach and its unbranched spokes, G the rim's broken line, B the gonads that run along the spokes."""
    r = np.random.default_rng(21)
    u, phi = rows()
    n = int(r.integers(72, 81))
    gaps = r.lognormal(0, 0.26, n)
    at = (np.cumsum(gaps) - gaps / 2) / gaps.sum() * TAU + 0.05
    room = np.minimum(gaps, np.roll(gaps, 1)) / gaps.sum() * TAU    # to the nearer neighbour, about
    spokes, gonad = np.zeros((NU, NPHI), np.float32), np.zeros((NU, NPHI), np.float32)
    start = 0.33
    for k in range(n):
        amp, wide = r.uniform(0.45, 1.0), room[k] * r.uniform(0.15, 0.27)
        a, b, c, lean = r.uniform(0, TAU), r.uniform(0, TAU), r.uniform(0, TAU), r.normal(0, 0.10) * room[k]
        g0, g1, fat, many = r.uniform(0.46, 0.58), r.uniform(0.82, 0.92), r.uniform(0.7, 1.15), r.uniform(5, 9)
        strong = r.uniform(0.55, 1.0)
        for i in range(int((start - 0.05) * NU), int(0.985 * NU)):
            v = (i + 0.5) / NU
            t = max((v - start) / (1 - start), 0)
            p = at[k] + lean * t + 0.07 * room[k] * math.sin(5 * t + a) * min(1, 4 * t)
            fade = np.clip((v - start + 0.05) / 0.09, 0, 1)
            lay(spokes, i, p, wide * (1.35 - 0.55 * t), amp * fade * (1 - 0.45 * t) * (1 + 0.10 * math.sin(11 * t + b)))
            if g0 < v < g1:
                e = math.sin(math.pi * (v - g0) / (g1 - g0)) ** 0.7
                lump = 0.75 + 0.25 * math.sin(many * TAU * (v - g0) + c)
                lay(gonad, i, p, wide * fat * (0.7 + 0.8 * e) * (0.85 + 0.15 * lump), strong * e * lump)
    edge = start * (1 + 0.035 * np.cos(5 * phi + 1) + 0.02 * np.cos(9 * phi + 4) + 0.012 * np.cos(23 * phi))
    q = u / edge
    step = np.clip((1.04 - q) / 0.12, 0, 1)
    stomach = step * step * (3 - 2 * step) * (0.34 + 0.10 * np.cos(3 * phi + 4 * q) * q) + 0.42 * np.exp(-((q - 0.99) / 0.055) ** 2)
    spokes = 1 - (1 - spokes) * (1 - stomach) * (1 - 0.35 * np.exp(-((u - 0.977) / 0.006) ** 2))
    where, gap = tentacles()
    where = where[gap] * TAU
    line = np.zeros(NPHI)
    soft = 0.0042
    for k, a in enumerate(where):                                   # one dash from each gap to the next
        b = where[(k + 1) % len(where)] + (TAU if k + 1 == len(where) else 0)
        lo, hi = a + min(0.30 * (b - a), r.uniform(0.010, 0.028)), b - min(0.30 * (b - a), r.uniform(0.010, 0.028))
        bright = r.uniform(0.55, 1.0) if r.uniform() > 0.10 else r.uniform(0.12, 0.3)
        d = (phi - a) % TAU + a
        line += bright * 0.25 * (1 + np.tanh((d - lo) / soft)) * (1 - np.tanh((d - hi) / soft)) * (1 + 0.12 * np.sin(150 * d + k * 2.1))
    band = 0.5 + 0.5 * np.tanh((u - 0.985) / 0.0025)                 # full to the very edge, where the rim's ribbon reads it
    print(f"crystal: {n} spokes, {len(where)} dashes")
    return np.stack([spokes, line * band, gonad], -1)


def drawing():
    for kind, make in (("Moon", moon_drawing), ("Crystal", crystal_drawing)):
        a = make()
        print(f"{kind} drawing: most {a.max((0, 1)).round(3)}, middle {a.mean((0, 1)).round(4)}, seam {np.abs(a[:, 0] - a[:, -1]).max():.3f}, inside {np.abs(np.diff(a, axis=1)).max():.3f}")
        Image.fromarray(np.rint(np.clip(a / FULL[kind], 0, 1) * 255).astype(np.uint8)).save(OUT / f"jelly_{kind.lower()}_drawing.png")


# ---------------------------------------------------------------- what the Unreal builder reads

def spec():
    file = lambda f: {"file": win(f), "stamp": ur.stamp(f)}
    # "mask": linear, BC7. The angle wraps, u does not
    textures = {f"T_Jelly{k}Drawing": {**file(OUT / f"jelly_{k.lower()}_drawing.png"), "kind": "mask", "address": ["wrap", "clamp"], "full": FULL[k]} for k in LEVELS}
    meshes, lods, bounds, wpo = {}, {}, {}, {}
    for kind in (*LEVELS, "Specks"):
        for name in names(kind) if kind in LEVELS else ["SM_JellySpecks"]:
            meshes[name] = {"folder": "Jellies", **file(OUT / f"{name}.glb"), "nanite": False, "triangles": len(read(name)["faces"])}
        p = read(f"SM_Jelly{kind}")["points"] @ ur.C.T * 100                # centimetres, Unreal's axes
        lo, hi = p.min(0), p.max(0)
        want = REACH.get(kind, 0) * 100
        more = 60.0 if kind == "Specks" else 0
        minus, plus = (np.maximum(want + lo, 0), np.maximum(want - hi, 0)) if want else (np.full(3, more), np.full(3, more))
        bounds[f"SM_Jelly{kind}"] = {"min": lo.round(2).tolist(), "max": hi.round(2).tolist(), "extend_negative": minus.round(1).tolist(), "extend_positive": plus.round(1).tolist()}
        wpo[f"SM_Jelly{kind}"] = 0                                  # no limit: a point may go anywhere, and only shadows and Nanite would ask
        if want:
            lods[f"SM_Jelly{kind}"] = {"from": names(kind)[1:], "screen": [1.0 if i == 0 else round(2 * math.sqrt(3) * REACH[kind] / (2 * RADIUS) * SWITCH[i - 1] / 2160, 3) for i in range(3)],
                                       "strands": [lv["strands"][0] for lv in LEVELS[kind]]}
    for v in lods.values():
        v["screen"][0] = max(1.0, round(v["screen"][1] * 1.5, 3))   # it only has to be more than the next
    d = {"textures": textures, "meshes": meshes, "lods": lods, "bounds": bounds, "wpo_cm": wpo, "rest_radius_cm": RADIUS * 100,
         "import": {"use_full_precision_u_vs": True, "generate_lightmap_u_vs": False, "remove_degenerates": False, "recompute_normals": False, "collision": False, "nanite": False},
         "numbers": {"JM_GONADS": FULL["Moon"][1], "JM_STREAKS": 0.10, "JM_GEL": [0.30, 2.4, 0.8, 0.012], "JC_GEL": [0.40, 2.0, 0.9, 0.012], "JM_FRINGE": 300, "JC_TENTACLES": 72,
                     "JC_STOMACH": 0.33, "SPECK_TEXELS": SPECKS[0], "SPECK_ROW": 64, "SPECK_ROWS": SPECKS[1], "POINT_ROWS": 80}}
    (OUT / "jellies.json").write_text(json.dumps(d, indent=1, default=float))
    print("jellies.json:", ", ".join(f"{k} {v['triangles']}" for k, v in meshes.items()))


def check():
    """The files read back: counts, coordinates, no triangle without a size, faces and normals agree, the levels' strands are the nearest level's."""
    for kind in LEVELS:
        kept = None
        for i, name in enumerate(names(kind)):
            m, size = read(name), LEVELS[kind][i]
            p, f, uv0, uv1 = m["points"].astype(float), m["faces"], m["uv0"], m["uv1"]
            fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
            area = np.linalg.norm(fn, axis=1) / 2
            assert len(f) <= MOST[kind][i], (name, len(f))
            assert f.max() == len(p) - 1 and np.unique(f).size == len(p) - 2     # each crown leaves one corner over
            assert area.min() > 1e-10, (name, area.min())           # square metres: a tenth of a millimetre square is 1e-8
            assert ((fn * m["normals"][f].mean(1)).sum(1) > 0).all()
            assert np.isfinite(p).all() and np.allclose(np.linalg.norm(m["normals"], axis=1), 1, atol=1e-3)
            assert uv0.min() == 0 and uv0.max() == 1
            part = uv1[:, 0]
            assert set(np.unique(part)) == ({0, 1, 2, 3, 4} if kind == "Moon" else {0, 1, 2, 4, 5}) and (part[f] == part[f][:, :1]).all()
            assert (uv1[np.isin(part, (0, 1, 4, 5)), 1] == 0).all()
            for k, n in ((0, "dome"), (1, "under")):
                a, b = size[n]
                t = uv0[part == k].reshape(a + 1, b + 1, 2)
                assert (t[:, 0, 1] == 1).all() and (t[:, -1, 1] == 0).all() and np.allclose(p[part == k].reshape(a + 1, b + 1, 3)[:, 0], p[part == k].reshape(a + 1, b + 1, 3)[:, -1], atol=1e-7)
                assert np.unique(t[..., 0]).size == a + 1
            at = np.unique(uv1[part == 2, 1])
            assert at.size == size["strands"][0] and 0 <= at[0] and at[-1] < 1 and (part == 2).sum() == size["strands"][0] * 2 * (size["strands"][1] + 1)
            assert kept is None or np.isin(at, kept).all()
            kept = at
            if kind == "Moon":
                assert set(np.unique(uv1[part == 3, 1])) == {0, 1, 2, 3}
            # nothing the engine would merge: no two corners at one place with the same coordinates to 1/1024 and the same normal
            key = np.c_[np.round(p / 2e-7), np.round(np.c_[uv0, uv1] * 1024)]
            assert np.unique(key, axis=0).shape[0] == len(p), name
            print(f"{name}: {len(f)} triangles, {len(p)} points, smallest {area.min() * 1e6:.4f} mm2; by part", {int(k): int((part[f[:, 0]] == k).sum()) for k in np.unique(part)})
    m = read("SM_JellySpecks")
    assert len(m["faces"]) == 2 * SPECKS[0] * SPECKS[1] and np.unique(m["uv1"], axis=0).shape[0] == SPECKS[0] * SPECKS[1]
    assert m["uv1"].min(0).tolist() == [0, 64] and m["uv1"].max(0).tolist() == [575, 79] and set(np.unique(m["uv0"])) == {0, 1}
    p, f = m["points"].astype(float), m["faces"]
    assert (np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])[:, 2] > 1e-7).all()
    print(f"SM_JellySpecks: {len(f)} triangles")
    for k in LEVELS:
        with Image.open(OUT / f"jelly_{k.lower()}_drawing.png") as im:
            assert im.size == (NPHI, NU) and im.mode == "RGB"
            a = np.asarray(im, float) / 255
        assert np.abs(a[:, 0] - a[:, -1]).max() < 1.2 * np.abs(np.diff(a, axis=1)).max(), "a seam"
        for size in (1, 4, 16):                                     # what the engine's smaller copies keep of the lines at u 0.8, as light and as contrast
            b = a.reshape(NU // size, size, NPHI // size, size, 3).mean((1, 3))[int(0.8 * NU / size)]
            print(f"{k} 1/{size}: at u 0.8 middle {b.mean(0).round(3)}, brightest {b.max(0).round(3)}")


# ---------------------------------------------------------------- a picture to look at

def picture(out):
    """The drawings, each wrapped on its bell from above and from the side, and the three levels at rest with light added as the real one adds it."""
    def draw(m, tex, full, size, tilt, scale, colours, top=0.30):
        img = np.zeros((size, size, 3))
        p = m["points"]
        c, s = math.cos(tilt), math.sin(tilt)
        v = np.stack([p[:, 0], p[:, 1] * c - p[:, 2] * s, p[:, 1] * s + p[:, 2] * c], 1) / RADIUS
        f = m["faces"]
        r = np.random.default_rng(1)
        a = v[f]
        area = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1) / 2
        n = 600_000
        k = r.choice(len(f), n, p=area / area.sum())
        b = r.uniform(0, 1, (n, 2))
        b = np.where(b.sum(1, keepdims=True) > 1, 1 - b, b)
        w = np.c_[1 - b.sum(1), b]
        at = (a[k] * w[..., None]).sum(1)
        uv, part = (m["uv0"][f[k]] * w[..., None]).sum(1), m["uv1"][f[k, 0], 0].astype(int)
        t = tex[np.minimum((uv[:, 0] * NU).astype(int), NU - 1), (uv[:, 1] * NPHI).astype(int) % NPHI] / 255 * full
        e = np.zeros((n, 3))
        e[part == 0] = [.004, .012, .06]
        e[part == 1] = np.array([.002, .005, .02]) + t[part == 1] @ np.array(colours)
        e[part == 2] = [.10, .2, .6]
        e[part == 3] = [.03, .06, .2]
        rim = tex[NU - 1, (uv[:, 1] * NPHI).astype(int) % NPHI] / 255
        e[part == 4] = [.3, .5, 1.2] if colours[1][1] < .9 else 0
        if colours[1][1] > .9:
            e[part == 4] = rim[part == 4][:, 1:2] * [.1, 2.4, 1.0]
        e[part == 5] = [.10, .03, .30]
        x, y = size / 2 + at[:, 0] * scale, size * top - at[:, 1] * scale
        ok = (x > 0) & (x < size - 1) & (y > 0) & (y < size - 1)
        for c in range(3):
            np.add.at(img[..., c], (y[ok].astype(int), x[ok].astype(int)), e[ok, c] * area.sum() * scale * scale / n)
        return (255 * (1 - np.exp(-2.2 * img)) ** (1 / 2.2)).astype(np.uint8)
    show = {"Moon": [[.045, .09, .30], [.26, .32, .55], [.0045, .009, .030]], "Crystal": [[.15, .035, .55], [.02, .95, .42], [.09, .02, .30]]}
    wall = []
    for kind in LEVELS:
        with Image.open(OUT / f"jelly_{kind.lower()}_drawing.png") as im:
            tex = np.asarray(im)
        wall.append(np.asarray(Image.fromarray(tex).resize((2400, 600), Image.Resampling.BOX)))
        one = [draw(read(names(kind)[0]), tex, FULL[kind], 800, math.radians(a), sc, show[kind], top) for a, sc, top in ((88, 370, .5), (-28, 190, .3), (40, 190, .3))]
        far = [draw(read(n), tex, FULL[kind], 800, math.radians(-12), 190, show[kind]) for n in names(kind)]
        wall += [np.hstack(one), np.hstack(far)]
    Image.fromarray(np.vstack(wall)).save(out)
    print(out)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ["picture"]:
        picture(sys.argv[2])
    else:
        for n, do in (("mesh", mesh), ("drawing", drawing), ("spec", spec), ("check", check)):
            if n in (sys.argv[1:] or ["mesh", "drawing", "spec", "check"]):
                do()

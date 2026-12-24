"""The open ocean's school and its sharks as a plain film, drawn on the processor: every fish a dash whose flank mirrors the water's light. For judging
how the school moves; the look is Unreal's. The light and the fish's formula are open_ocean_fish.py's, so a wave that shows here shows there.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.open_ocean_film"
    $PY tape T.npz --seconds 10 --warm 60 --count 8000 --sharks 3 --seed 1 --fps 15      # the world runs and is written down
    $PY film T.npz OUT.mp4 --screen south-screen --size 640 360                          # `--screen both` lays the two TVs side by side
    $PY sheet T.npz OUT.jpg --every .5                                                   # twelve frames, laid out in time
    $PY plan OUT.png --seconds 96 --count 10000 --row '{"align": 1.5}'                    # the whole school from above and from the front

`--water open-ocean` puts the water builder's own water behind them (open_water.py, from Unreal's shaders: 6 s a plate, one plate every 3 s) and its light
on them. Its small waves stand still in the plates; here they are made to tremble. Without it: a plain water, for judging.
"""
from __future__ import annotations

import argparse
import json
import math
import time

import numpy as np
from numba import njit

from aquarium.service import panes
from aquarium.tools import open_ocean_fish as O
from aquarium.tools import scene_film as F

SURFACE = 2.2


# ------------------------------------------------------------------------------------------------- the world, written down

def tape(path, seconds=10.0, warm=60.0, count=8000, sharks=3, seed=1, fps=15, row=None, surface=SURFACE, scene=""):
    """scene: the open ocean's own world (`own`: its file; or a scene file's path), its fish, sharks and all; without it, a bare school of `row`."""
    from aquarium.service.world.open_ocean_school import ROW, School
    from aquarium.tools.open_ocean_sharks import Sharks
    if scene:
        from aquarium.service.world.open_ocean import World
        world = World(None, seed, scene=None if scene == "own" else scene)
        school, hunt = world.school, world.sharks if world.sharks.all else None
        warm = max(warm - world.t, 0)

        def step():
            world.step()
    else:
        row = {**ROW, **(row or {}), "count": count}
        school = School(row, seed, surface)
        hunt = Sharks(sharks, seed + 100, surface, row["water"], seed=seed) if sharks else None

        def step():
            if hunt:
                hunt.step(1 / 60, school)
            school.step(1 / 60, hunt.hunters() if hunt else None)
    every = 60 // fps
    keep = {k: [] for k in ("p", "h", "roll", "phase", "bend", "amp", "place", "X", "A", "beat")}
    begun = time.time()
    for n in range(int(warm * 60) + int(seconds * 60)):
        step()
        m = n - int(warm * 60)
        if m < 0 or m % every:
            continue
        for k in ("p", "h", "roll", "phase", "bend", "amp", "place"):
            keep[k].append(getattr(school, k).astype(np.float32).copy())
        if hunt:
            keep["X"].append([s.pos for s in hunt.all])
            keep["A"].append([s.A for s in hunt.all])
            keep["beat"].append([(s.phase, s.amp, s.bend) for s in hunt.all])
    np.savez(path, L=school.L, fps=fps, surface=surface, **{k: np.asarray(v, np.float32) for k, v in keep.items()})
    print(path, "%.0f s of world in %.0f s" % (warm + seconds, time.time() - begun), school.report())


# ------------------------------------------------------------------------------------------------- drawing

@njit(cache=True, fastmath=True)
def _dashes(pic, zb, order, a, b, r, up, z, flank, back):
    """Far ones first. Each a tapered dash: the flank's light, and along its upper side the dark back. Thinner than a point: fainter instead."""
    H, W = zb.shape
    for i in order:
        if z[i] < .3:
            continue
        ax, ay, bx, by = a[i, 0], a[i, 1], b[i, 0], b[i, 1]
        wide = max(r[i], .45)
        faint = r[i] / wide
        x0, x1 = int(max(min(ax, bx) - wide - 1, 0)), int(min(max(ax, bx) + wide + 2, W - 1))
        y0, y1 = int(max(min(ay, by) - wide - 1, 0)), int(min(max(ay, by) + wide + 2, H - 1))
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy + 1e-6
        long = math.sqrt(l2)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if z[i] > zb[y, x]:
                    continue
                px, py = x + .5 - ax, y + .5 - ay
                s = (px * dx + py * dy) / l2
                end = min(max((1 - s) * long + .5, 0.), 1.)                                    # cut square: a tail has no round end
                s = min(max(s, 0.), 1.)
                ox, oy = px - s * dx, py - s * dy
                d = math.sqrt(ox * ox + oy * oy)
                here = wide * (math.sqrt(s * 4 * (2 - s * 4)) if s < .25 else 1 - 1.1 * (s - .25) if s < .84 else .18 + 5.2 * (s - .84))   # snout, body, stalk, tail
                q = min(max(here + .5 - d, 0.), 1.) * faint * end
                if s > .92:                                                                    # the fork
                    q *= min(max(d - wide * 7.0 * (s - .92) + .8, 0.), 1.)
                if q <= 0:
                    continue
                side = (ox * up[i, 0] + oy * up[i, 1]) / max(here, .5)                         # -1 belly .. 1 back
                g = min(max((side - .22) * 3.0, 0.), 1.) if s < .84 else .55
                shine = .80 + .55 * math.exp(-((side - .02) / .22) ** 2) if s < .84 else .7      # one streak along the upper flank
                for k in range(3):
                    c = flank[i, k] * shine * (1 - g) + back[i, k] * g
                    pic[y, x, k] += (c - pic[y, x, k]) * q


class Pane:
    def __init__(self, name, size, eye=()):
        self.f = F.frame(panes.panes(scale=1.0, **dict(zip(("eye_back", "eye_drop", "strength"), eye)))[name])
        self.w, self.h = size

    def __call__(self, p):
        eye, ll, right, up, out, width, height, glass = self.f
        rel = p - eye
        k = -(rel @ out)
        hit = rel * (glass / np.maximum(k, .05))[:, None] + (eye - ll)
        return np.stack([hit @ right / width * self.w, (1 - hit @ up / height) * self.h], 1), k

    def rays(self):
        eye, ll, right, up, out, width, height, glass = self.f
        u, v = (np.arange(self.w) + .5) / self.w * width, (1 - (np.arange(self.h) + .5) / self.h) * height
        d = ll - eye + u[None, :, None] * right + v[:, None, None] * up
        return d / np.linalg.norm(d, axis=2, keepdims=True)


def sky(pane, t, light, surface):
    """The water behind everything, and above it the underside of a broken surface with the sun behind it: enough to tell up from down."""
    d = pane.rays()
    flat = d.reshape(-1, 3)
    back = light.sea(O.to_unreal(flat))
    rise = flat[:, 1]
    hit = np.flatnonzero(rise > .02)
    eye = pane.f[0]
    m = (surface - eye[1]) / rise[hit]
    x, z = eye[0] + flat[hit, 0] * m, eye[2] + flat[hit, 2] * m
    far = m < 60
    hit, m, x, z = hit[far], m[far], x[far], z[far]
    wave = sum(np.sin(x * a + z * b + t * c + e) for a, b, c, e in ((1.1, .7, 1.4, 0), (-.8, 1.9, 1.9, 1), (2.3, -1.2, 2.6, 2), (.4, 3.1, 3.0, 4), (3.7, 1.4, 3.7, 5))) / 5
    sun = np.exp(-((x + 1.0) ** 2 + (z + 11) ** 2) / 40)
    bright = np.clip(.45 + .55 * wave + 1.6 * sun * (.6 + .4 * wave), 0, 3)[:, None] * np.array([.45, .92, .95])
    keep = np.exp(-.075 * m)[:, None]
    back[hit] = back[hit] * (1 - keep) + bright * keep
    return back.reshape(pane.h, pane.w, 3)


class Water:
    """The scene's water behind the fish, as plates that melt into one another, and its light on the fish."""
    EVERY, SIZE = 3.0, (960, 540)

    def __init__(self, scene, screen, eye, first, seconds):
        import ctypes
        import tempfile
        from pathlib import Path
        from scipy.ndimage import gaussian_filter
        from aquarium.service.world import flow
        from aquarium.tools import open_water as W
        self.w, self.light, self.first = W.block(scene), O.Sea(scene), first
        lib = W.build(self.w, Path(tempfile.mkdtemp(prefix="open-ocean-film-")))
        keep = W.give_maps(lib, W.renders() / "sea" / "round_b050")
        pane = panes.panes(scale=1.0, **dict(zip(("eye_back", "eye_drop", "strength"), eye)))[screen]
        at = np.concatenate([W._unreal(np.asarray(pane[k], float)) for k in ("eye", "ll", "lr", "ul")]).astype(np.float32)
        tide, nobody, real = flow.Flow(self.w, 1), np.zeros((0, 16), np.float32), ctypes.c_float

        def draw(size, steps, t):
            out, kind, s = np.zeros((size[1], size[0], 3), np.float32), np.zeros((size[1], size[0]), np.float32), tide.params(t)
            swell = np.array([-s[1], s[0], 100 * s[2], s[3] / 100], np.float32)
            lib.draw(*size, W._ptr(at), real(t), 0, W._ptr(nobody), steps, real(float(s[4]) * t - float(s[5])), W._ptr(swell), W._ptr(out), W._ptr(kind))
            return out, kind
        self.plates = []
        for k in range(int(seconds / self.EVERY) + 2):
            t = 100 + first + k * self.EVERY
            fine, self.kind = draw(self.SIZE, 0, t)                     # the surface sharp, the beams coarse: they are soft
            small = (self.SIZE[0] // 4, self.SIZE[1] // 4)
            beams = gaussian_filter(draw(small, 64, t)[0] - draw(small, 0, t)[0], (2, 2, 0), mode="nearest").astype(np.float32)
            self.plates.append(np.maximum(fine + _larger(beams, self.SIZE[1], self.SIZE[0]), 0))
        del keep
        q = Pane(screen, self.SIZE, eye)
        d, e = q.rays(), q.f[0]
        self.m = np.where(self.kind == 1, (self.w["surface"] - e[1]) / np.maximum(d[..., 1], 1e-3), 1e9).astype(np.float32)
        self.x, self.z = (e[0] + d[..., 0] * self.m).astype(np.float32), (e[2] + d[..., 2] * self.m).astype(np.float32)

    def behind(self, t, w, h):
        k = max(t - self.first, 0) / self.EVERY
        i = min(int(k), len(self.plates) - 2)
        return _lay(self.plates[i], self.plates[i + 1], np.float32(k - i), self.m, self.x, self.z, np.float32(t), h, w)


@njit(cache=True, fastmath=True)
def _larger(a, h, w):
    out = np.empty((h, w, 3), np.float32)
    for y in range(h):
        v = min(max((y + .5) * a.shape[0] / h - .5, 0.), a.shape[0] - 1.001)
        for x in range(w):
            u = min(max((x + .5) * a.shape[1] / w - .5, 0.), a.shape[1] - 1.001)
            j, i = int(v), int(u)
            p, q = v - j, u - i
            for k in range(3):
                out[y, x, k] = (a[j, i, k] * (1 - q) + a[j, i + 1, k] * q) * (1 - p) + (a[j + 1, i, k] * (1 - q) + a[j + 1, i + 1, k] * q) * p
    return out


@njit(cache=True, fastmath=True)
def _lay(a, b, mix, m, X, Z, t, h, w):
    """Two plates in one, as large as the picture; the surface trembles as short waves run over it."""
    c = a * (1 - mix) + b * mix
    H, W = a.shape[:2]
    out = np.empty((h, w, 3))
    for y in range(h):
        for x in range(w):
            v, u = (y + .5) * H / h - .5, (x + .5) * W / w - .5
            j, i = min(max(int(v), 0), H - 1), min(max(int(u), 0), W - 1)
            if m[j, i] < 40:
                p, q = X[j, i], Z[j, i]
                s = math.sin(5.1 * p + 3.0 * q - 7.6 * t) + .8 * math.sin(-3.3 * p + 6.4 * q - 8.4 * t) + 1.3 * math.sin(1.9 * p + 2.4 * q - 5.5 * t)
                e = math.cos(4.1 * p - 2.2 * q - 6.8 * t) + 1.2 * math.cos(2.0 * p + 1.1 * q - 4.7 * t)
                k = .012 * W / m[j, i] * min(min(j, H - 1 - j, i, W - 1 - i) * .06, 1.)
                v, u = v + 1.3 * k * s, u + k * 2.0 * e
            v, u = min(max(v, 0.), H - 1.001), min(max(u, 0.), W - 1.001)
            j, i = int(v), int(u)
            p, q = v - j, u - i
            for k in range(3):
                out[y, x, k] = (c[j, i, k] * (1 - q) + c[j, i + 1, k] * q) * (1 - p) + (c[j + 1, i, k] * (1 - q) + c[j + 1, i + 1, k] * q) * p
    return out


_CURVE = []


def developed(pic):
    """Unreal's film curve (open_water.developed), worked out once for a cube of colours: a hundredth of the time."""
    if not _CURVE:
        from aquarium.tools.open_water import developed as slow
        g = (np.exp(np.linspace(0, math.log(3201), 48)) - 1) / 200
        _CURVE.append(slow(np.stack(np.meshgrid(g, g, g, indexing="ij"), -1)).astype(np.float32))
    return _curve(np.ascontiguousarray(pic, float), _CURVE[0])


@njit(cache=True, fastmath=True)
def _curve(pic, cube):
    H, W = pic.shape[:2]
    out, n = np.empty((H, W, 3), np.uint8), cube.shape[0]
    f = (n - 1) / math.log(3201)
    for y in range(H):
        for x in range(W):
            a, b, c = (min(f * math.log(1 + 200 * max(pic[y, x, 0], 0.)), n - 1.001), min(f * math.log(1 + 200 * max(pic[y, x, 1], 0.)), n - 1.001),
                       min(f * math.log(1 + 200 * max(pic[y, x, 2], 0.)), n - 1.001))
            i, j, k = int(a), int(b), int(c)
            a, b, c = a - i, b - j, c - k
            for e in range(3):
                s = 0.
                for u in range(2):
                    for v in range(2):
                        s += (a if u else 1 - a) * (b if v else 1 - b) * (cube[i + u, j + v, k, e] * (1 - c) + cube[i + u, j + v, k + 1, e] * c)
                out[y, x, e] = int(s + .5)
    return out


def _side(p, ax, eye, seed, shade, sea, height, glass):
    """open_ocean_fish.flank for a scene's own water: the skin's shader at one height of the flank, for every fish."""
    v = eye - p
    far = np.linalg.norm(v, axis=1)
    V, up, side = O.to_unreal(v / far[:, None]), O.to_unreal(ax[:, 2]), O.to_unreal(ax[:, 1])
    sk = np.stack([np.full(len(p), .4), np.full(len(p), .5 + .5 * height), np.where((V * side).sum(1) < 0, .05, .95), np.zeros(len(p))], -1)
    return np.asarray(sea.skin(V, np.maximum(far - glass, 0), up, side, sk, seed, shade, O.to_unreal(p)), float)


def followed(tp, times=2):
    """A tape with more fish than the world has, as Unreal draws them (Shaders/open_ocean_fish_follow.hlsl): the second in the free place beside each,
    a third .6 to 1.8 lengths off by the room's directions, drifting slowly round. Each has its leader's nose and speed, and a beat and a hair's difference of roll of its own."""
    n, own, F32 = len(tp["L"]), np.random.default_rng(3), np.float32
    t = np.arange(len(tp["p"]))[:, None] / float(tp["fps"])
    u = own.random((5, n))
    way, lift = 2 * np.pi * (u[0] + np.sign(u[1] - .5) * (.006 + .012 * u[2]) * t), .9 * np.sin(2 * np.pi * (u[3] + .01 * t))
    third = (tp["L"] * (.6 + 1.2 * np.sqrt(u[4])))[None, :, None] * np.stack([np.cos(way) * np.cos(lift), np.sin(lift), np.sin(way) * np.cos(lift)], 2)
    more = {k: np.concatenate([tp[k]] * times, 1) for k in ("h", "bend", "amp")}
    more["p"] = np.concatenate([tp["p"], tp["p"] + tp["place"], (tp["p"] + third).astype(F32)][:times], 1)
    more["roll"] = np.concatenate([tp["roll"]] + [tp["roll"] + own.normal(0, .05, n).astype(F32) for _ in range(times - 1)], 1)
    more["phase"] = np.concatenate([tp["phase"]] + [tp["phase"] + own.random(n).astype(F32) for _ in range(times - 1)], 1)
    more["L"] = np.concatenate([tp["L"]] + [tp["L"] * own.uniform(.93, 1.03, n).astype(F32) for _ in range(times - 1)])
    return {**tp, **more}


def picture(tp, n, pane, light=None, shark=None, water=None):
    light = light or O.Light()
    t = n / float(tp["fps"])
    pic = water.behind(t, pane.w, pane.h) if water else sky(pane, t, light, float(tp["surface"]))
    zb = np.full((pane.h, pane.w), 1e9)
    eye, glass = pane.f[0], pane.f[7]
    if shark is not None and tp["X"].size:
        P0, faces, tone = shark
        from aquarium.tools import bigtank_shark as BS
        from aquarium.tools.open_ocean_sharks import WHALER
        for X, A, (ph, am, be) in zip(tp["X"][n], tp["A"][n], tp["beat"][n]):
            P = BS.swim(P0, float(ph), float(am), float(be), BS.KINDS[WHALER].wave) * BS.KINDS[WHALER].metres @ A.T.astype(float) + X
            xy, z = pane(P)
            if z.min() < .1:
                continue
            N = F.normals(P, faces)
            v = P - eye
            m = np.linalg.norm(v, axis=1)
            N *= np.where((N * v).sum(1) > 0, -1, 1)[:, None]
            if water:
                far, up = np.maximum(m - glass, 0)[:, None], ((.5 + .5 * N[:, 1]) ** 2)[:, None]
                loss = np.array(water.w["loss"])
                c = tone * (up * np.array([.7, 1.9, 2.0]) + (1 - up) * np.array([.01, .10, .12])) * np.exp(-loss * far) + water.light.sea(O.to_unreal(v / m[:, None])) * (1 - np.exp(-loss.min() * far))
                _mesh(pic, zb, xy, z, faces, c)
                continue
            c = light.falls(O.to_unreal(N)) * tone * light.lost(np.maximum(m - glass, 0)) + light.veil(O.to_unreal(v / m[:, None]), np.maximum(m - glass, 0))
            _mesh(pic, zb, xy, z, faces, c)
    p, h, L = tp["p"][n].astype(float), tp["h"][n].astype(float), tp["L"].astype(float)
    ax = O.axes(np.arctan2(h[:, 0], -h[:, 2]), np.arcsin(np.clip(h[:, 1], -1, 1)), tp["roll"][n])
    xy, z = pane(p)
    on = np.flatnonzero((z > .5) & (xy[:, 0] > -40) & (xy[:, 0] < pane.w + 40) & (xy[:, 1] > -40) & (xy[:, 1] < pane.h + 40))
    shade = O.overhead(p, L)
    if not len(on):
        return pic
    p, ax, L, shade, z = p[on], ax[on], L[on], shade[on], z[on]
    a, _ = pane(p + ax[:, 0] * (.42 * L)[:, None])
    beat = .09 * L * np.sin(2 * np.pi * (tp["phase"][n][on] - .8)) * tp["amp"][n][on] + .16 * L * tp["bend"][n][on]
    b, _ = pane(p - ax[:, 0] * (.50 * L)[:, None] + ax[:, 1] * beat[:, None])
    u, _ = pane(p + ax[:, 2] * .05)
    mid, _ = pane(p)
    v = (p - eye) / np.linalg.norm(p - eye, axis=1)[:, None]
    scale = pane.w / pane.f[5] * pane.f[7] / z
    r = .5 * L * scale * np.hypot(.17 * (v * ax[:, 1]).sum(1), .095 * (v * ax[:, 2]).sum(1))
    seed = (on * .61803) % 1
    flank = _side(p, ax, eye, seed, shade, water.light, .1, glass) if water else O.flank(p, ax, eye, seed, shade, light, height=.1, glass=glass)
    m = np.linalg.norm(p - eye, axis=1)
    back = _side(p, ax, eye, seed, shade, water.light, .97, glass) if water else (light.falls(O.to_unreal(ax[:, 2])) * (np.array([.03, .085, .105]) * (1 - shade)[:, None]) * light.lost(np.maximum(m - glass, 0))
            + light.veil(O.to_unreal(v), np.maximum(m - glass, 0)))
    up = (u - mid) * scale[:, None] ** 0
    up /= np.linalg.norm(up, axis=1)[:, None] + .3 * .05 * scale[:, None]
    _dashes(pic, zb, np.argsort(-z), a, b, r, up, z, flank, back)
    return pic


@njit(cache=True, fastmath=True)
def _mesh(pic, zb, xy, z, faces, c):
    H, W = zb.shape
    for f in faces:
        i, j, k = f
        ax, ay, bx, by, cx, cy = xy[i, 0], xy[i, 1], xy[j, 0], xy[j, 1], xy[k, 0], xy[k, 1]
        s = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(s) < 1e-9:
            continue
        for y in range(int(max(min(ay, by, cy), 0)), int(min(max(ay, by, cy) + 1, H - 1)) + 1):
            for x in range(int(max(min(ax, bx, cx), 0)), int(min(max(ax, bx, cx) + 1, W - 1)) + 1):
                px, py = x + .5, y + .5
                v = ((px - ax) * (cy - ay) - (py - ay) * (cx - ax)) / s
                w = ((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / s
                if v < 0 or w < 0 or v + w > 1:
                    continue
                q = (1 - v - w) * z[i] + v * z[j] + w * z[k]
                if q < zb[y, x]:
                    zb[y, x] = q
                    for e in range(3):
                        pic[y, x, e] = (1 - v - w) * c[i, e] + v * c[j, e] + w * c[k, e]


def shark_mesh():
    from aquarium.tools import bigtank_shark as BS
    from aquarium.tools.open_ocean_sharks import WHALER
    m = BS.shape("blacktip", 70, 7)
    N = F.normals(np.asarray(m["points"], float), np.asarray(m["faces"], np.int64))
    y = m["points"][:, 1]
    pale = 1 / (1 + np.exp((y + .012) * 260))
    tone = (.10 + .55 * pale)[:, None] * np.array([.9, 1.0, 1.0])
    del N
    return np.asarray(m["points"], float), np.asarray(m["faces"], np.int64), tone


def frames(tp, screens, size, which, ss=1, eye=(), water=None):
    which = list(which)
    ps = [Pane(s, (size[0] * ss, size[1] * ss), eye) for s in screens]
    shark = shark_mesh() if tp["X"].size else None
    fps = float(tp["fps"])
    ws = [Water(water, s, eye, which[0] / fps, (which[-1] - which[0]) / fps) if water else None for s in screens]
    for n in which:
        row = []
        for q, w in zip(ps, ws):
            pic = picture(tp, n, q, shark=shark, water=w)
            if ss > 1:
                pic = pic.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
            row.append(pic)
            row.append(np.zeros((size[1], max(size[0] // 60, 4), 3)))
        yield developed(np.concatenate(row[:-1], 1))


def plan(path, row, seconds=96.0, warm=30.0, sharks=0, seed=1, size=(420, 260), across=22.0, surface=SURFACE):
    """Twelve moments of the whole school from straight above (left of each) and from the front (right), every fish a point in the colour of its
    heading: how the school lies and folds, which no window shows. Sharks white."""
    import colorsys
    from aquarium.service.world.open_ocean_school import School
    from aquarium.tools.open_ocean_sharks import Sharks
    school = School(row, seed, surface)
    hunt = Sharks(sharks, seed + 100, surface, school.row["water"], seed=seed) if sharks else None
    wheel = np.array([colorsys.hsv_to_rgb(k / 256, .75, 1) for k in range(256)])
    pics, w, h = [], *size
    for n in range(int((warm + seconds) * 60)):
        if hunt:
            hunt.step(1 / 60, school)
        school.step(1 / 60, hunt.hunters() if hunt else None)
        if n >= warm * 60 and (n - int(warm * 60)) % int(seconds * 5) == 0 and len(pics) < 12:
            pic = np.zeros((h, w, 3))
            c = wheel[((np.arctan2(school.h[:, 0], -school.h[:, 2]) / (2 * np.pi)) % 1 * 255.99).astype(int)]
            k = w / across
            for y in (h * .36 + (school.p[:, 2] + 8) * k, h * .86 - (school.p[:, 1] - .3) * k):
                x = w / 2 + school.p[:, 0] * k
                on = (x > 0) & (x < w - 1) & (y > 0) & (y < h - 1)
                np.add.at(pic, (y[on].astype(int), x[on].astype(int)), .5 * c[on])
            for s in (hunt.all if hunt else ()):
                for u in np.linspace(-.5, .5, 25):
                    q = s.pos - s.A[:, 2] * u * s.bl
                    for y in (h * .36 + (q[2] + 8) * k, h * .86 - (q[1] - .3) * k):
                        if 1 < y < h - 1 and 1 < w / 2 + q[0] * k < w - 1:
                            pic[int(y), int(w / 2 + q[0] * k)] = 1.5
            pic[int(h * .72)] = .2
            pic[int(min(h * .36 + 8 * k, h - 1))] = .4                          # the house's wall
            pic[:, -1] = .3
            pics.append((np.clip(pic, 0, 1) * 255).astype(np.uint8))
    F.save(np.concatenate([np.concatenate(pics[k:k + 4], 1) for k in range(0, 12, 4)]), path)
    print(path, school.report())


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=("tape", "film", "sheet", "plan"))
    a.add_argument("files", nargs="+")
    for k, v in dict(seconds=10., warm=60., count=8000, sharks=3, seed=1, fps=15, every=.5, first=0., ss=1).items():
        a.add_argument("--" + k, type=type(v), default=v)
    a.add_argument("--screen", default="south-screen")
    a.add_argument("--size", type=int, nargs=2, default=(640, 360))
    a.add_argument("--row", default="{}")
    a.add_argument("--times", type=int, default=1, help="2 or 3: so many fish drawn for each of the world's, as Unreal draws them")
    a.add_argument("--water", default="", help="a view's own water: open-ocean")
    a.add_argument("--scene", default="", help="own: the tape is of the scene's own world; or a scene file")
    a.add_argument("--eye", type=float, nargs="+", default=(), help="m back from the glass, m below its middle, how far aside it follows the room (0..1); without it the room's eye")
    q = a.parse_args(argv)
    if q.do == "plan":
        return plan(q.files[0], {"count": q.count, **json.loads(q.row)}, q.seconds, q.warm, q.sharks, q.seed)
    if q.do == "tape":
        return tape(q.files[0], q.seconds, q.warm, q.count, q.sharks, q.seed, q.fps, json.loads(q.row), scene=q.scene)
    with np.load(q.files[0]) as f:
        tp = {k: f[k] for k in f.files}
    if q.times > 1:
        tp = followed(tp, q.times)
    screens = ("south-screen", "north-screen") if q.screen == "both" else (q.screen,)
    fps, total = int(tp["fps"]), len(tp["p"])
    begun = time.time()
    if q.do == "film":
        out = None
        first = int(q.first * fps)
        which = range(first, min(total, first + int(q.seconds * fps)))
        for pic in frames(tp, screens, q.size, which, q.ss, q.eye, q.water):
            if out is None:
                pic = pic[:, :pic.shape[1] // 2 * 2]
                out = F.Film(q.files[1], (pic.shape[1], pic.shape[0]), fps)
            out.add(np.ascontiguousarray(pic[:, :pic.shape[1] // 2 * 2]))
        out.close()
    else:
        which = [int((q.first + k * q.every) * fps) for k in range(12)]
        pics = list(frames(tp, screens, q.size, [n for n in which if n < total], q.ss, q.eye, q.water))
        pics += [pics[-1] * 0] * (12 - len(pics))
        F.save(np.concatenate([np.concatenate(pics[k:k + 3], 1) for k in range(0, 12, 3)]), q.files[1])
    print(q.files[1], "in %.0f s" % (time.time() - begun))


if __name__ == "__main__":
    main()

"""What lies on the terrarium's ground: fallen leaves, curled and drying, and river stones half sunk in it, as shapes of their own (24 Dec 2026, stage "shapes", round 2 of the ground:
leaves printed on the ground read as printed).

    litter(screen) -> {"points", "faces", "uv", "maps"}        screen 0 south, 1 north. One sheet: six leaves in the upper half, the stones' surface in the lower.

Leaves lie on the bank and a few at the water's edge and drowned on the bed; stones lie where the bank is steep and on the bed. All at rest: nothing here moves.
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import gaussian_filter

from aquarium.service.world import terrarium_set as TS
from aquarium.tools import terrarium_sketch as S
from aquarium.tools.terrarium_draw import mix, noise, ramp
from aquarium.tools.terrarium_ground import surface
from aquarium.tools.terrarium_turtle import quads
from aquarium.tools.terrarium_wood import enclosure, scan

KINDS = 6
#        half width at places along the blade, the leaf's colours (linear): dry, and its darker blotches; how much it curls
WIDTH = [(.0, .10, .17, .21, .20, .15, .08, .0), (.0, .07, .115, .135, .13, .10, .055, .0), (.0, .16, .24, .27, .24, .17, .085, .0),
         (.0, .09, .15, .185, .185, .15, .09, .0), (.0, .06, .09, .105, .10, .08, .05, .0), (.0, .12, .20, .24, .235, .19, .11, .0)]
TONE = [((.185, .100, .048), (.060, .034, .020)), ((.140, .082, .046), (.050, .030, .020)), ((.115, .066, .038), (.040, .026, .018)),
        ((.235, .150, .075), (.090, .052, .028)), ((.165, .118, .068), (.070, .048, .030)), ((.090, .056, .036), (.034, .023, .017))]


def _wide(k, t):
    from scipy.interpolate import PchipInterpolator
    return np.maximum(PchipInterpolator(np.linspace(0, 1, 8), WIDTH[k])(np.clip(t, 0, 1)), .004)


@functools.lru_cache(1)
def sheet(n=1536):
    """Leaves in 3 x 2 cells over the upper two thirds, stones in the lower third. (colour, relief in metres, rough), n x n."""
    rng = np.random.default_rng(88)
    c, r, q = np.zeros((n, n, 3)), np.zeros((n, n)), np.full((n, n), .75)
    m = n // 3
    for k in range(KINDS):
        v, u = np.meshgrid((np.arange(m) + .5) / m, (np.arange(m) + .5) / m, indexing="ij")          # v along the leaf, u across it, -1..1 of its own half width
        x = u * 2 - 1
        f = {s: noise((m, m), s * m / 512, rng) for s in (4, 14, 60, 180)}
        ribs = v * 11 - np.abs(x) * _wide(k, .45) * 17
        vein = np.exp(-(((ribs + .5) % 1 - .5) / (.07 + .03 * np.abs(x))) ** 2) * ramp(1.0, .7, np.abs(x)) * ramp(.02, .10, v) * ramp(1, .9, v)
        mid = np.exp(-(x / .050) ** 2)
        net = np.abs(f[4])
        dry, dark = (np.array(z) for z in TONE[k])
        a = mix(dry * (1 + .12 * f[60] + .07 * f[14])[..., None], dark, .75 * ramp(.1, 1.5, .8 * f[60] + .5 * f[14] + .5 * f[180] + .5 * ramp(.7, 1, np.abs(x))))
        a = a * (1 - .12 * net)[..., None]
        a = mix(a, dry * 1.55, (.50 * np.maximum(mid, .55 * vein))[..., None])
        a = mix(a, np.array([.016, .012, .010]), .7 * ramp(1.9, 2.3, f[14] + .5 * f[4]))                # spots of rot
        i, j = divmod(k, 3)
        s = np.s_[i * m:(i + 1) * m, j * m:(j + 1) * m]
        c[s], r[s], q[s] = np.clip(a, 0, 1), .00020 * mid - .00007 * vein + .00004 * f[60] + .00002 * f[14], .62 + .06 * f[14]
    stone, _ = scan("ganges_river_pebbles", 30)
    h, w = n - 2 * m, n
    # one stone's worth of its surface at a time is what the mesh uses: soft speckle, the scan's own colours blurred to big patches
    f = {s: noise((h, w), s * n / 1536, rng, (False, True)) for s in (3, 9, 60, 200)}
    g = mix(np.array([.125, .118, .104]), np.array([.235, .205, .165]), ramp(-1, 1.2, f[200]))
    g = mix(g, np.array([.085, .072, .058]), .6 * ramp(-.2, 1.4, f[60] + .4 * f[9])) * (1 + .10 * f[9] + .10 * f[3])[..., None]
    g = g * np.array([.50, .50, .48])
    c[2 * m:], r[2 * m:], q[2 * m:] = np.clip(g * (.5 + .5 * stone.mean((0, 1)) / stone.mean()), 0, 1), .00022 * f[9] + .0005 * f[60], .60
    return {"color": c, "relief": r, "rough": q}


def _leaf(k, long, curl, cup, twist, rng, nv=13, nu=7):
    """A leaf lying along +z from its stalk, metres: points (nv x nu x 3) and uv."""
    v, u = np.meshgrid(np.linspace(0, 1, nv), np.linspace(-1, 1, nu), indexing="ij")
    w = _wide(k, v) * long
    wave = .06 * np.sin(v * rng.uniform(7, 13) + rng.uniform(0, 6)) * np.abs(u) ** 1.5
    a = curl * (v - .4)                                  # bent along its length
    y0, z0 = np.cumsum(np.sin(a), 0) / nv * long, np.cumsum(np.cos(a), 0) / nv * long
    th = cup * u * (1 + .5 * v)                          # and across it
    x, y = w * np.sin(th) / np.maximum(np.abs(cup), .05) * np.sign(cup + 1e-9) if abs(cup) > .05 else w * u, w * (1 - np.cos(th)) / max(abs(cup), .05) * np.sign(cup)
    y = y0 + y + wave * long * .35
    t = twist * (v - .5)
    x, y = x * np.cos(t) - (y - y0) * np.sin(t), y0 + (y - y0) * np.cos(t) + x * np.sin(t)
    i, j = divmod(k, 3)
    g = .02
    return np.stack([x, y, z0], -1), np.stack([(j + g + (1 - 2 * g) * (u + 1) / 2) / 3, (i + g + (1 - 2 * g) * v) / 3], -1)


def _put(top, x, z):
    """Height and the two slopes of the ground there."""
    e = .02
    y = top(x, z)
    return y, (top(x + e, z) - top(x - e, z)) / (2 * e), (top(x, z + e) - top(x, z - e)) / (2 * e)


@functools.lru_cache(1)
def litter(screen=0):
    room = enclosure(screen)
    gx, gd, Y = surface(screen)

    def top(x, z):
        from scipy.ndimage import map_coordinates
        i, j = (-np.asarray(z) - gd[0]) / (gd[1] - gd[0]), (np.asarray(x) - gx[0]) / (gx[1] - gx[0])
        return map_coordinates(Y, [np.atleast_1d(i), np.atleast_1d(j)], order=1, mode="nearest")
    rng = np.random.default_rng(300 + screen)
    P, F, UV, at = [], [], [], 0
    logs = room.solids(False)[:6] if screen == 0 else []

    def under_log(x, y, z):
        q = np.array([x, y, z])
        for c in logs:
            s = np.clip((q - c["a"]) @ (c["b"] - c["a"]) / ((c["b"] - c["a"]) @ (c["b"] - c["a"])), 0, 1)
            if np.linalg.norm(q - c["a"] - s * (c["b"] - c["a"])) < c["r"] + .004:
                return True
        return False
    # leaves: in drifts, most on the dry bank, fewer below the water
    want = 460 if screen == 0 else 170
    drift = gaussian_filter(rng.normal(0, 1, (48, 82)), 3.0)
    drift = drift / drift.std()
    n = tries = 0
    while n < want and tries < 22000:
        tries += 1
        x, d = rng.uniform(-S.HALF_W + .03, S.HALF_W - .03), rng.uniform(.060, room.depth - .05)
        y, sx, sz = (float(q[0]) for q in _put(top, x, -d))
        over = y - room.wl
        inland = float(-(-d) - TS.edge(room.g["edge"], np.array([x]))[0])
        p = (.95 if over > .012 else .10) if screen == 0 else (.9 * float(ramp(.06, .30, np.array(inland))) if over > .010 else .05)
        p *= float(ramp(-1.0, 1.2, drift[int(d / room.depth * 47), int((x / S.HALF_W + 1) / 2 * 81)]))
        if rng.uniform() > p or np.hypot(sx, sz) > .75 or under_log(x, y + .004, -d):
            continue
        k, long = int(rng.integers(KINDS)), rng.uniform(.040, .095)
        wet = over < .012
        q, uv = _leaf(k, long, rng.normal(0, .35) if wet else rng.normal(-.2, .85), rng.normal(0, .25) if wet else rng.normal(.45, .75), rng.normal(0, .5), rng)
        q = q - q.mean((0, 1)) * np.array([1, 0, 1])
        a = rng.uniform(0, 2 * np.pi)
        q = np.stack([q[..., 0] * np.cos(a) + q[..., 2] * np.sin(a), q[..., 1], -q[..., 0] * np.sin(a) + q[..., 2] * np.cos(a)], -1)
        lean = rng.normal(0, .12, 2)
        yy = q[..., 1] + (sx + lean[0]) * q[..., 0] + (sz + lean[1]) * q[..., 2]
        base = top(x + q[..., 0].ravel(), -d + q[..., 2].ravel()).reshape(yy.shape)
        yy = yy + np.quantile(base - yy, .82) + .0012          # it rests on its lowest places, a little settled in
        q = np.stack([np.clip(q[..., 0] + x, -S.HALF_W + .001, S.HALF_W - .001), np.maximum(yy, base + .0006), np.clip(q[..., 2] - d, -room.depth + .001, -.002)], -1)
        P.append(q.reshape(-1, 3)), UV.append(uv.reshape(-1, 2))
        f = quads(*q.shape[:2])
        F += [f + at]
        at += len(P[-1])
        n += 1
    # stones
    want = 58 if screen == 0 else 34
    n = tries = 0
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 21), np.linspace(0, np.pi, 13))
    ball = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], -1)
    while n < want and tries < 6000:
        tries += 1
        x, d = rng.uniform(-S.HALF_W + .05, S.HALF_W - .05), rng.uniform(.04, room.depth - .04)
        y, sx, sz = (float(q[0]) for q in _put(top, x, -d))
        over, steep = y - room.wl, np.hypot(sx, sz)
        p = (.12 if over > .02 else .25 + .9 * min(steep, 1)) * float(ramp(1.0, -.8, drift[int(d / room.depth * 47), int((x / S.HALF_W + 1) / 2 * 81)]))
        if rng.uniform() > p or under_log(x, y, -d):
            continue
        r = np.exp(rng.normal(np.log(.013), .55))
        r = float(np.clip(r, .006, .034))
        shape = np.array([rng.uniform(.90, 1.25), rng.uniform(.55, .80), rng.uniform(.85, 1.1)])
        k1, k2, k3 = rng.normal(0, 1, (3, 3))
        lump = 1 + .09 * np.sin(ball @ k1 * 2 + k2[0]) + .07 * np.sin(ball @ k2 * 3 + k1[0]) + .04 * np.sin(ball @ k3 * 5)
        q = ball * lump[..., None] * shape * r
        t = rng.uniform(0, 2 * np.pi)
        q = np.stack([q[..., 0] * np.cos(t) + q[..., 2] * np.sin(t), q[..., 1] + np.clip(sx, -.45, .45) * q[..., 0] * .6 + np.clip(sz, -.45, .45) * q[..., 2] * .6, -q[..., 0] * np.sin(t) + q[..., 2] * np.cos(t)], -1)
        q = q + np.array([x, y + r * shape[1] * rng.uniform(-.55, .12), -d])
        q[..., 2] = np.minimum(q[..., 2], -.002)
        u0, v0 = rng.uniform(0, .80), rng.uniform(2 / 3 + .01, .86)
        s = min(r * 4, .12)
        P.append(q.reshape(-1, 3)), UV.append(np.stack([u0 + s * (.5 + .42 * (ball[..., 0] + .5 * ball[..., 1])), v0 + s * (.5 + .42 * (ball[..., 2] - .5 * ball[..., 1]))], -1).reshape(-1, 2))
        F.append(quads(13, 21, True) + at)
        at += len(P[-1])
        n += 1
    return {"points": np.concatenate(P), "faces": np.concatenate(F), "uv": np.concatenate(UV), "maps": sheet()}

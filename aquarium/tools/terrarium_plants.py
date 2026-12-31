"""The terrarium's plants: what makes the enclosure read as one (24 Dec 2026, stage "shapes"; the keeper: "a terrarium is mostly leaves").

Made from open photographs (<workspace>/assets/terrarium/references/photos/plants, credits in rows.json) and the zoo's river tank at Saint-Malo (set_002):
  heart     a climbing philodendron, glossy, 7 to 16 cm (plants 011, 014, 019, 022)
  velvet    its dark, quilted cousin with pale veins, 5 to 9 cm (003, 010, 016)
  monstera  a swiss-cheese vine: long leaves with a row of holes each side of the rib (077, 080, 083)
  fig       creeping fig, 1.5 to 3 cm leaves shingled on the wet back wall (059, 065, 069, 071)
  fern      sword fern: arching fronds of paired leaflets, hanging from the wall's top (031, 036, 041; set_002)
  strap     a bromeliad's rosette on wood
Where they stand is the scene's file (aquarium/scene/terrarium.json: tanks[k].plants, .low, .hangs, .creeper, .vines). Nothing grows where the turtles walk, over the
boa or in front of the lying places.

    plants(screen) -> {"points", "faces", "uv", "maps"}       one sheet for both tanks; leaves are single sheets: the material is two-sided and lets light through
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools import terrarium_sketch as S
from aquarium.tools.terrarium_draw import mix, noise, ramp
from aquarium.tools.terrarium_wood import enclosure

GRID = 5                                                 # cells each way on the sheet
CELL = {"heart": 0, "heart2": 1, "velvet": 2, "velvet2": 3, "monstera": 4, "monstera2": 5, "fig": 6, "fig2": 7, "pinna": 8, "pinna2": 9, "strap": 10, "strap2": 11, "stem": 12, "root": 13, "heart3": 14, "heart4": 15, "velvet3": 16, "monstera3": 17, "pinna3": 18, "fig3": 19}
SPAN = 1.06                                              # leaf lengths across a cell
#          half width at v 0 .. 1 in leaf lengths, where the stalk joins, lateral veins a leaf, how they slant and bend
KIND = {
    "heart": dict(w=((0, .05), (.03, .17), (.10, .30), (.20, .375), (.32, .385), (.46, .33), (.62, .235), (.78, .125), (.90, .045), (1, .0)), joint=.13, veins=8, slant=.72, bow=.50),
    "velvet": dict(w=((0, .06), (.03, .19), (.10, .31), (.22, .375), (.36, .385), (.52, .335), (.68, .235), (.82, .125), (.92, .045), (1, .0)), joint=.13, veins=8, slant=.80, bow=.55),
    "monstera": dict(w=((0, .02), (.04, .15), (.12, .25), (.26, .315), (.42, .32), (.58, .275), (.74, .19), (.88, .085), (1, .0)), joint=.04, veins=9, slant=.55, bow=.45),
    "fig": dict(w=((0, .03), (.05, .17), (.15, .28), (.32, .35), (.50, .345), (.68, .28), (.84, .165), (.94, .07), (1, .0)), joint=.02, veins=6, slant=.60, bow=.40),
    "pinna": dict(w=((0, .055), (.05, .115), (.12, .100), (.35, .092), (.60, .080), (.82, .052), (.94, .022), (1, .0)), joint=0.0, veins=16, slant=.45, bow=0.0),
    "strap": dict(w=((0, .060), (.10, .048), (.30, .045), (.60, .042), (.80, .032), (.92, .017), (1, .0)), joint=0.0, veins=0, slant=0.0, bow=0.0),
}


def wide(kind, v):
    from scipy.interpolate import PchipInterpolator
    a = np.array(KIND[kind]["w"])
    return np.maximum(PchipInterpolator(a[:, 0], a[:, 1])(np.clip(v, 0, 1)), 0)


def notch(kind, v):
    """Half the gap between the two lobes behind the stalk."""
    j = KIND[kind]["joint"]
    if j < .10:
        return 0 * v
    return .105 * np.clip(1 - v / j, 0, 1) ** .55


# ---------------------------------------------------------------------------------------------------------------- the sheet

TONES = {                                                # linear: the blade, its darker side, its veins
    "heart": ((.048, .135, .018), (.022, .075, .010), (.15, .27, .070)), "heart2": ((.085, .190, .026), (.045, .120, .014), (.21, .34, .090)),
    "heart3": ((.024, .072, .014), (.012, .040, .008), (.080, .16, .045)), "heart4": ((.150, .200, .024), (.075, .125, .014), (.26, .32, .080)),
    "velvet3": ((.022, .046, .022), (.008, .022, .010), (.11, .19, .08)), "monstera3": ((.024, .078, .013), (.011, .042, .007), (.080, .16, .040)),
    "pinna3": ((.030, .090, .015), (.014, .050, .009), (.065, .13, .030)), "fig3": ((.018, .048, .013), (.008, .024, .007), (.055, .10, .035)),
    "velvet": ((.036, .072, .030), (.012, .034, .014), (.17, .27, .11)), "velvet2": ((.062, .105, .034), (.026, .052, .018), (.21, .30, .12)),
    "monstera": ((.040, .125, .016), (.018, .066, .009), (.13, .24, .055)), "monstera2": ((.080, .195, .026), (.038, .115, .013), (.19, .32, .075)),
    "fig": ((.030, .080, .018), (.012, .038, .010), (.085, .150, .050)), "fig2": ((.075, .150, .026), (.034, .080, .015), (.15, .23, .07)),
    "pinna": ((.050, .150, .020), (.024, .085, .012), (.10, .20, .045)), "pinna2": ((.100, .205, .030), (.055, .130, .018), (.17, .28, .06)),
    "strap": ((.045, .100, .020), (.022, .055, .012), (.10, .16, .05)), "strap2": ((.115, .085, .022), (.120, .018, .014), (.16, .12, .05))}


def _paint(name, m, rng):
    kind = name.rstrip("234")
    k = KIND[kind]
    v, u = np.meshgrid((np.arange(m) + .5) / m, (np.arange(m) + .5) / m, indexing="ij")
    v, x = (v - .5) * SPAN + .5, (u - .5) * SPAN
    f = {s: noise((m, m), s * m / 512, rng) for s in (3, 10, 40, 150)}
    blade, dark, vein = (np.array(c) for c in TONES[name])
    w = np.maximum(wide(kind, v), .02)
    out = np.clip(np.abs(x) / w, 0, 1.3)
    mid = np.exp(-(x / (.0085 + .010 * (1 - np.clip(v, 0, 1)))) ** 2) * (v > k["joint"] - .01)
    c = mix(blade, dark, np.clip(.45 + .22 * f[150] + .16 * f[40] + .25 * out ** 3, 0, 1))
    r = .00004 * f[10] + .00010 * f[40]
    if k["veins"]:
        ph = ((v - k["joint"]) - k["slant"] * np.abs(x) + k["bow"] * x * x / .4 + .004 * f[40] + .012) * k["veins"]
        near = np.abs((ph + .5) % 1 - .5) / k["veins"]
        thin = .0050 if kind != "pinna" else .0035
        lat = np.exp(-(near / (thin * (1.15 - .6 * np.clip(out, 0, 1)))) ** 2) * ramp(1.02, .80, out) * (ph > -2.5)
        puff = np.cos(2 * np.pi * ph)                    # the blade swells between its veins
        net = np.abs(np.sin(ph * np.pi * 5 + 1.6 * f[10]) * np.sin(x * 95 + 2 * f[10]))
        deep = {"velvet": .0010, "heart": .00045, "monstera": .00045, "fig": .0005, "pinna": .0003}[kind]
        r = r - deep * .55 * (puff * .5 + .5) * ramp(1, .8, out) - .0007 * mid - deep * .5 * lat - .00006 * (net < .12)
        c = c * (1 - .16 * puff * ramp(1, .8, out) * (.6 if kind != "velvet" else 1.3))[..., None]
        c = mix(c, vein, (np.clip(.42 * lat + .80 * mid, 0, 1) * (.65 if kind == "fig" else .85)))
        c = c * (1 - .10 * (net < .10))[..., None]
    else:
        line = np.sin(x * 900 + 2 * f[40])
        c = c * (1 + .10 * line + .06 * f[10])[..., None]
        r = r + .00005 * line - .0006 * mid
        if name == "strap2":
            c = mix(c, np.array([.050, .110, .020]), ramp(.25, .70, v + .05 * f[40]))
    c = c * (1 + .10 * f[10] + .05 * f[3])[..., None]
    edge = ramp(.93, 1.0, out)
    c = mix(c, vein * .8, .45 * edge)
    spot = ramp(2.15, 2.5, f[10] + .5 * f[40])           # a few old marks
    c = mix(c, np.array([.10, .070, .025]), .7 * spot)
    rough = {"velvet": .58, "heart": .36, "monstera": .36, "fig": .42, "pinna": .46, "strap": .34}[kind] + .05 * f[40] + .10 * mid
    return np.clip(c, 0, 1), r, np.clip(rough, .2, .9)


@functools.lru_cache(1)
def sheet(n=2048):
    c, r, q = np.zeros((n, n, 3)), np.zeros((n, n)), np.full((n, n), .6)
    m = n // GRID
    rng = np.random.default_rng(77)
    for name, i in CELL.items():
        a, b = divmod(i, GRID)
        s = np.s_[a * m:(a + 1) * m, b * m:(b + 1) * m]
        if name in ("stem", "root"):
            f = noise((m, m), (120 * m / 512, 6 * m / 512), rng, (False, True))
            g = noise((m, m), (16 * m / 512, 16 * m / 512), rng, (False, True))
            a_, b_ = ((.060, .110, .022), (.095, .075, .035)) if name == "stem" else ((.075, .050, .030), (.030, .021, .014))
            c[s], r[s], q[s] = mix(np.array(a_), np.array(b_), ramp(-.4, 1.3, f + .6 * g)), .0003 * f + .0002 * g, .55
        else:
            c[s], r[s], q[s] = _paint(name, m, rng)
    return {"color": np.clip(c, 0, 1), "relief": r, "rough": q}


# ---------------------------------------------------------------------------------------------------------------- leaves and stems

def _uv(name, x, v):
    a, b = divmod(CELL[name], GRID)
    return np.stack([(b + .5 + np.clip(x / SPAN, -.495, .495)) / GRID, (a + .5 + np.clip((v - .5) / SPAN, -.495, .495)) / GRID], -1)


def leaf(name, long, rng, cup=.25, curl=.8, wave=.02, nv=12, nu=4):
    """A leaf lying along +z from its stalk's joint at the origin, its face up (+y): points, faces, uv."""
    kind = name.rstrip("234")
    k, j = KIND[kind], KIND[kind]["joint"]
    holes = kind == "monstera" and long > .07
    if holes:
        nv, nu = k["veins"] * 4 + 1, 5
    vs = np.linspace(0, 1, nv) if holes or nv < 6 else np.r_[np.linspace(0, j, 4)[:3] if j > .1 else [0.0], np.linspace(max(j, .04), 1, nv - (3 if j > .1 else 1))]
    P, F, UV, at = [], [], [], 0
    one, two = rng.uniform(5, 9), rng.uniform(0, 6)
    open_ = {s: rng.uniform(size=40) < .85 for s in (-1, 1)}
    torn = {s: rng.uniform(size=40) < .55 for s in (-1, 1)}                # and of those, open to the leaf's edge: older leaves are split
    for side in (-1, 1):
        a = np.linspace(0, 1, nu + 1)
        A, B = np.meshgrid(a, vs)
        if holes:                                        # the missing cells' edges are drawn round: a hole, not a slot
            i, q = np.meshgrid(np.arange(nv), np.arange(nu + 1), indexing="ij")
            e, g = (i % 4) - 2.0, (q - 2.5) / 1.5
            rim = (np.abs(e) <= 1) & (np.abs(g) <= 1) & (i > 5) & (i < nv - 8)
            e1, g1 = e * np.sqrt(np.maximum(1 - g * g / 2, 0)) * .92, g * np.sqrt(1 - np.minimum(e * e, 1) / 2)
            A = np.where(rim, (2.5 + 1.5 * g1 * .92) / nu * .92, A)
            B = np.where(rim, B + (e1 - e) / (nv - 1), B)
        v = B
        if holes:                                        # rows run along the veins, so that a hole lies between two of them
            x = A * wide(kind, B)
            for _ in range(6):
                v = np.clip(B + k["slant"] * x - k["bow"] * x * x / .4, 0, 1)
                x = A * wide(kind, v)
        n0 = notch(kind, v)
        w = np.maximum(wide(kind, v), n0)
        x = n0 + (w - n0) * A
        ang = curl * (v - j)
        # the bend along the blade, worked out along the rib
        g = np.linspace(-.2, 1, 121)
        yy, zz = np.cumsum(-np.sin(curl * (g - j))) * .01, np.cumsum(np.cos(curl * (g - j))) * .01
        y0, z0 = np.interp(v, g, yy) - np.interp(j, g, yy), np.interp(v, g, zz) - np.interp(j, g, zz)
        up = cup * x * (1 - .6 * x / .4) + wave * np.sin(one * v + two + 2 * side) * (x / np.maximum(w, 1e-3)) ** 2 * w / .35
        p = np.stack([side * x, y0 + up * np.cos(ang), z0 + up * np.sin(ang)], -1) * long
        i, q = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
        keep = np.ones(i.shape, bool)
        if holes:
            row = i % 4
            keep = ~(((row == 1) | (row == 2)) & (q >= 1) & ((q <= 3) | torn[side][i // 4]) & open_[side][i // 4] & (i > 5) & (i < nv - 9))
        i, q = i[keep], q[keep]
        c0 = at + i * (nu + 1) + q
        f = np.concatenate([np.stack([c0, c0 + 1, c0 + nu + 2], 1), np.stack([c0, c0 + nu + 2, c0 + nu + 1], 1)])
        P.append(p.reshape(-1, 3)), UV.append(_uv(name, side * x, v).reshape(-1, 2)), F.append(f if side < 0 else f[:, ::-1])
        at += p.size // 3
    return np.concatenate(P), np.concatenate(F), np.concatenate(UV)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Heap:
    def __init__(self, room, screen):
        self.P, self.F, self.UV, self.n, self.room, self.screen = [], [], [], 0, room, screen

    def add(self, p, f, uv):
        r = self.room
        p = p.copy()
        p[:, 0] = np.clip(p[:, 0], -S.HALF_W + .002, S.HALF_W - .002)          # it leans on the end walls, the back wall and the glass
        p[:, 2] = np.clip(p[:, 2], -r.depth + .004, -.004)
        self.P.append(p), self.F.append(f + self.n), self.UV.append(uv)
        self.n += len(p)

    def leaf(self, name, long, at, tip, face, rng, **kw):
        p, f, uv = leaf(name, long, rng, **kw)
        z = unit(tip)
        y = unit(np.asarray(face, float) - (np.asarray(face, float) @ z) * z)
        self.add(np.asarray(at) + p @ np.stack([np.cross(y, z), y, z]), f, uv)

    def tube(self, path, r0, r1, name="stem", nu=6):
        path = np.asarray(path, float)
        t = unit(np.gradient(path, axis=0))
        a = unit(np.cross(t, (.31, .22, .93)))
        b = np.cross(t, a)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        r = np.linspace(r0, r1, len(path))
        th = np.linspace(0, 2 * np.pi, nu + 1)
        p = path[:, None] + r[:, None, None] * (np.cos(th)[None, :, None] * a[:, None] + np.sin(th)[None, :, None] * b[:, None])
        i, q = np.meshgrid(np.arange(len(path) - 1), np.arange(nu), indexing="ij")
        c = (i * (nu + 1) + q).ravel()
        f = np.concatenate([np.stack([c, c + 1, c + nu + 2], 1), np.stack([c, c + nu + 2, c + nu + 1], 1)])
        uv = _uv(name, np.repeat((th / (2 * np.pi) - .5)[None] * .5, len(path), 0), np.repeat((np.abs((s / .30) % 2 - 1))[:, None], nu + 1, 1))
        self.add(p.reshape(-1, 3), f, uv.reshape(-1, 2))


def _pick(name, rng, young=.3):
    """The same leaf at another age: young and bright, old and dark, a few going yellow."""
    a = rng.uniform()
    return name + ("2" if a < young else "3" if a > 1 - .45 * (1 - young) and name != "strap" else "4" if name == "heart" and a > 1 - .45 * (1 - young) - .05 else "")


def clump(H, at, size, n, seed, lean=(0, 0), kind="heart", **_):
    """A crown on the ground or a ledge: stalks fan out and up, a blade nods at the end of each."""
    rng = np.random.default_rng(seed)
    at, n = np.asarray(at, float), round(1.7 * n)
    lean = np.array([lean, 0, 0]) if np.isscalar(lean) else np.array([lean[0], 0, lean[1]])
    for i in range(n):
        yaw = 2.4 * i + rng.uniform(-.4, .4)
        age = (i + .5) / n                               # the young ones stand up in the middle
        out = np.array([np.cos(yaw), 0, np.sin(yaw)]) * (.25 + .75 * age) + lean * 1.2
        reach = size * rng.uniform(.30, .74)
        top = at + reach * unit(out * (.35 + .8 * age) + np.array([0, 1.15 - .55 * age, 0]))
        t = np.linspace(0, 1, 9)[:, None]
        mid = at + np.array([0, reach * .55, 0]) + out * reach * .12
        path = (1 - t) ** 2 * at + 2 * t * (1 - t) * mid + t ** 2 * top
        H.tube(path, .0032 * size / .3, .0016 * size / .3)
        tip = unit(out + np.array([0, -.55 - .5 * age + rng.uniform(-.25, .25), 0]) + rng.normal(0, .12, 3))
        H.leaf(_pick(kind, rng, .5 * (1 - age)), size * rng.uniform(.22, .48), top, tip, unit(np.array([0, 1.0, .35]) + .5 * out), rng, cup=rng.uniform(.12, .4), curl=rng.uniform(.5, 1.2), wave=.025)


def vine(H, at, long, seed, kind="heart", size=.10, out=.06, step=.055, **_):
    """A stem that hangs down from `at` (or climbs, it is the same to the eye), leaves by turns left and right, tips down, faces to the light."""
    rng = np.random.default_rng(seed)
    n = max(int(long / .02), 4)
    sway = np.cumsum(rng.normal(0, .0042, (n, 2)), 0)
    sway[:, 1] = np.abs(sway[:, 1]) * .8 + out * np.linspace(0, 1, n) ** .7
    path = np.asarray(at, float) + np.stack([sway[:, 0] * 1.6, -np.linspace(0, long, n), sway[:, 1]], 1)
    H.tube(path, .0030, .0014)
    s, side = .02, rng.choice([-1, 1])
    while s < long:
        p = path[min(int(s / long * (n - 1)), n - 1)]
        d = np.array([side * rng.uniform(.6, 1.1), rng.uniform(-.1, .5), rng.uniform(.35, 1.1)])
        stalk = size * rng.uniform(.35, .75)
        q = p + unit(d) * stalk
        t = np.linspace(0, 1, 6)[:, None]
        H.tube((1 - t) ** 2 * p + 2 * t * (1 - t) * (p + unit(d + np.array([0, .7, 0])) * stalk * .6) + t ** 2 * q, .0015, .0011, nu=5)
        age = s / long
        z = size * rng.uniform(.75, 1.2) * (1 - .45 * age ** 2)
        H.leaf(_pick(kind, rng, .15 + .5 * age), z, q, unit(np.array([side * .35, -1.0, .30]) + rng.normal(0, .22, 3)), unit(np.array([side * .25, .55, 1.0]) + rng.normal(0, .15, 3)), rng,
               cup=rng.uniform(.05, .35), curl=rng.uniform(.2, .9), wave=.02)
        s += step * rng.uniform(.7, 1.3) * size / .10
        side = -side


def fern(H, at, size, n, seed, hang=.9, lean=(0, .4), kind="pinna", **_):
    """Fronds that arch out of one crown and hang by their own weight, each a rib with some thirty pairs of leaflets, smaller towards both ends."""
    rng = np.random.default_rng(seed)
    at = np.asarray(at, float)
    lean = (lean, 0.0) if np.isscalar(lean) else lean
    for i in range(n):
        yaw = 2.4 * i + rng.uniform(-.5, .5)
        L = size * rng.uniform(.62, 1.08)
        out = unit(np.array([np.cos(yaw) + lean[0] * 1.5, rng.uniform(.5, 1.5), np.sin(yaw) + lean[1] * 1.5]))
        t = np.linspace(0, 1, 40)[:, None]
        drop = hang * rng.uniform(.75, 1.25)
        path = at + L * (out * (t - .18 * t ** 2) * (1 - .30 * drop) - np.array([0, 1.0, 0]) * drop * t ** 2.1)
        H.tube(path[::4], .0018, .0006, nu=4)
        tan = unit(np.gradient(path, axis=0))
        flat = unit(np.cross(tan, np.cross((0, 1.0, .25), tan) + 1e-6))            # the way across which the leaflets lie level
        across = unit(np.cross(tan, (0, 1.0, .2)))
        m = int(24 + 10 * L / .4)
        name = _pick(kind, rng, .35)
        for s in np.linspace(.07, .985, m):
            k = int(s * 39)
            big = L * .155 * min(1, .45 + 5 * s) * (1 - s ** 2.6) ** .8 + .003
            for side in (-1, 1):
                d = unit(across[k] * side + tan[k] * (.22 + .35 * s) - np.array([0, .16, 0]) + rng.normal(0, .06, 3))
                H.leaf(name, big * rng.uniform(.92, 1.06), path[k] + across[k] * side * .0008, d, flat[k] * np.sign(flat[k][1] + .3 * flat[k][2] + 1e-6), rng, cup=.10, curl=.35, wave=.01, nv=5, nu=1)


def strap(H, at, size, n, seed, **_):
    rng = np.random.default_rng(seed)
    at = np.asarray(at, float)
    for i in range(n):
        yaw, age = 2.4 * i + rng.uniform(-.2, .2), (i + .5) / n
        out = np.array([np.cos(yaw), 0, np.sin(yaw)])
        d = unit(out * (.35 + .75 * age) + np.array([0, 1.05 - .5 * age, 0]))
        H.leaf("strap2" if age < .55 else "strap", size * rng.uniform(.75, 1.05), at + out * .006, d, unit(np.array([0, 1.0, 0]) - out * .8), rng, cup=.9, curl=rng.uniform(.8, 1.5) * (.5 + age), wave=0.0, nv=14, nu=2)


def creeper(H, screen, u, h, count, seed, name="fig", size=(.015, .029), **_):
    """Creeping fig: runners that wander over the wet walls, leaves shingled on them by turns, thick in places and bare in others. `u`: along the back from
    its middle, and past the corners along the ends to the glass; `h`: over the water."""
    from aquarium.tools import terrarium_rest as R
    rng = np.random.default_rng(seed)
    (x0, x1), (y0, y1), room = u, h, H.room
    thick = noise((60, max(int(60 * (x1 - x0) / (y1 - y0)), 20)), 13, rng)
    mid = room.depth + S.HALF_W
    made = tries = 0
    while made < count and tries < 3000:
        tries += 1
        x, y, a = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(0, 2 * np.pi)
        at, way = [], []
        for step in range(int(rng.uniform(14, 46))):
            a += rng.normal(0, .32) + .06 * np.sin(np.pi / 2 - a)
            x, y = x + .0125 * np.cos(a), y + .0125 * np.sin(a)
            if not (x0 < x < x1 and y0 < y < y1):
                break
            at.append((x, y)), way.append(a)
        if len(at) < 4:
            continue
        at = np.array(at)
        P, N = R.wall_point(H.screen, mid + at[:, 0], room.wl + at[:, 1])
        P = P + N * .004
        side = 1
        for step in range(len(at)):
            i, j = int((at[step, 1] - y0) / (y1 - y0) * (thick.shape[0] - .1)), int((at[step, 0] - x0) / (x1 - x0) * (thick.shape[1] - .1))
            side = -side
            if thick[i, j] < -.25 + .5 * rng.normal():
                continue
            a, z = way[step], rng.uniform(*size) * (1.15 - .4 * step / 46)
            along = np.array([-N[step, 2] * -1, 0, -N[step, 0]])          # to the right along the wall
            d = along * (-np.sin(a) * side + .6 * np.cos(a)) + np.array([0, 1.0, 0]) * (np.cos(a) * side + .6 * np.sin(a) - .35) + N[step] * rng.uniform(.05, .45)
            H.leaf(_pick(name, rng, .22), z, P[step] + N[step] * .002, d, N[step] + np.array([0, .35, 0]) + rng.normal(0, .25, 3), rng, cup=.2, curl=rng.uniform(.0, .7), wave=.01, nv=5, nu=2)
            made += 1
        H.tube(P, .0013, .0007, nu=4)


def roots(H, at, width, n, top, seed, **_):
    """Aerial roots that hang down the back wall, each splitting into finer ones near its end."""
    rng = np.random.default_rng(seed)
    for _i in range(n):
        x = at[0] + rng.uniform(-.5, .5) * width
        long = top - at[1] - rng.uniform(.0, .30)
        y1 = at[1] + top
        m = 22
        t = np.linspace(0, 1, m)
        wander = np.cumsum(rng.normal(0, .0035, (m, 2)), 0)
        p = np.stack([x + wander[:, 0] + rng.uniform(-.06, .06) * t, y1 - long * t, at[2] + .015 + np.abs(wander[:, 1]) + rng.uniform(.0, .10) * t], 1)
        H.tube(p, rng.uniform(.0035, .0075), .0018, "root")
        for _j in range(rng.integers(2, 6)):
            k = rng.integers(6, m - 2)
            s = np.linspace(0, 1, 9)
            q = p[k] + np.stack([rng.uniform(-.05, .05) * s + .004 * np.sin(9 * s), -rng.uniform(.08, .25) * s, rng.uniform(0, .04) * s], 1)
            H.tube(q, .0016, .0005, "root", nu=4)


@functools.lru_cache(1)
def plants(screen=0):
    room = enclosure(screen)
    tank = room.tank
    H = Heap(room, screen)
    make = {"heart": clump, "velvet": clump, "monstera": clump, "fern": fern, "strap": strap}
    for p in tank.get("plants", ()):
        kind = p.get("kind", "heart")
        kw = {k: v for k, v in p.items() if k not in ("at", "kind")}
        make[kind](H, room.at(p["at"]), **kw, **({"kind": kind} if make[kind] is clump else {}))
    for p in tank.get("low", ()):                        # small ones on the banks, rooted wherever the ground is
        kw = {k: v for k, v in p.items() if k not in ("on", "kind")}
        at = np.array([p["on"][0], 0.0, -p["on"][1]])
        at[1] = float(room.height(at[None])[0]) - .004
        make[p["kind"]](H, at, **kw, **({"kind": p["kind"]} if make[p["kind"]] is clump else {"hang": .5}))
    for p in tank.get("hangs", ()):
        vine(H, room.at(p["at"]), **{k: v for k, v in p.items() if k != "at"})
    for v in tank.get("vines", ()):
        roots(H, room.at(v["at"]), v["width"], v["n"], v["top"], v["seed"])
    for c in tank.get("creeper", ()):
        creeper(H, screen, **c)
    return {"points": np.concatenate(H.P), "faces": np.concatenate(H.F), "uv": np.concatenate(H.UV), "maps": sheet()}

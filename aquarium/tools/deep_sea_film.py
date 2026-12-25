"""The deep sea's world as films and sheets, plain, through the room's two real TVs: what it sends (tools/kept.py's tape), drawn. The processor; no Unreal.

    G=aquarium/tools/builder_cpu.sh; M="python -W ignore -m aquarium.tools.deep_sea_film"
    $G $M scout SEEDS SECONDS                          # what is in each TV, every 20 s, so that a stretch can be chosen (1,2,3 240)
    $G env SCENE_FILM_SS=1 $M sheets SEED START NAME   # NAME_both.jpg: twelve moments of 20 s through both TVs, under the film's twelve
                                                       # NAME_beat.jpg: the nearest anglerfish at 8 pictures a second, under the film's beat
                                                       # START may be `auto`, and SEED several (1,2): the stretch that shows an anglerfish best
    $G env SCENE_FILM_SS=1 $M clip SEED START SECONDS NAME [width 640] [fps 15]      # a cheap film to judge by
    $G $M film SEED START [PIECE 0..3]                 # <workspace>/review/deep-sea-world/world.mp4: 20 s, 960 x 540 a TV, 30 a second. In four pieces, one turn of the
                                                       # gate each (each writes world_N.mp4 beside the sheets); then `$M join` puts them together
    $G $M close SEED START                             # <workspace>/review/deep-sea-world/fish.mp4: 15 s of the one fish nearest the glass, nothing else
    $G env SCENE_FILM_SS=1 $M strand SEED START NAME   # the strings and the comb jellies, closer, every 2 s

The anglerfish is the shapes stage's mesh (deep_sea_angler.py) posed by the numbers of the record alone, through deep_sea_angler.pose() of the world: so
this is also the proof that the record says enough. The others are plain stand-ins of the right size. Light, haze, rim and gear: the motion stage's Drawer.
"""
from __future__ import annotations

import sys
import time

import numpy as np

from aquarium.service.world import deep_sea as D
from aquarium.service.world import deep_sea_angler as AN
from aquarium.service.world import flow
from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_motion as M
from aquarium.tools import deep_sea_sketch as SK
from aquarium.tools import kept
from aquarium.tools import scene_film as F

SCREENS = M.SCREENS
JAW = (np.radians(30), np.radians(-6))                # the mesh's jaw, shut and wide (deep_sea_angler.JAW)
GREY = np.array([.075, .55, .10, .02, .11, .16, 1.0])                        # the anglerfish's skin, teeth, gills, eyes, fans, rod, lure
LURE_LIGHT = .00055                                   # the lure's own light on its brow, against the lamps'


def folder():
    from aquarium.tools.common import workspace
    p = workspace() / "assets" / "deep-sea" / "world"
    p.mkdir(parents=True, exist_ok=True)
    return p


class Specks(M.Specks):
    """Its grains ride the world's own water, eddies and all."""

    water = None
    glint = .55

    def __init__(self, pane, seed):
        super().__init__(pane, seed, fine=2600)
        n = 2600                                                                         # most grains are hardly there; a few are plain (the film: a dozen or two to a picture, no even rain)
        self.size[:n] *= np.exp(np.random.default_rng([seed, 10]).normal(-.35, .55, n))

    gear = None                                                                          # how near the sphere's gear is at each point of this picture (0: none), set with it
    clear = ((), ())                                                                     # what this picture has of clear things: (shells, lines of light), set just before it

    def step(self, dt, t):
        self.x += (self.water.velocity(self.x, t) + self.fall) * dt

    def draw(self, pic, zb, pane, rim, k):
        """The clear bodies first: they hide nothing, they only add the light that their edges and lines catch. Then the specks."""
        shells, lines = self.clear
        if self.gear is not None:
            zb = np.maximum(zb, np.repeat(np.repeat(self.gear, F.SS, 0), F.SS, 1))
        if len(shells) or len(lines):
            h, w = pic.shape[:2]
            eye, ll, right, up, toward, width, height, glass = F.frame(pane)

            def on(P):
                rel = eye - P
                dep = np.maximum(rel @ toward, 1e-3)
                hit = eye - rel * (glass / dep)[:, None] - ll
                return hit @ right / width * w, (1 - hit @ up / height) * h, dep
            acc = np.zeros((h, w, 3))
            if len(shells):
                H, W2 = zb.shape
                z2, ids, bary = np.zeros((H, W2)), np.full((H, W2), -1), np.zeros((H, W2, 2))
                first = 0
                for P, faces, light in shells:
                    px, py, dep = on(P)
                    F.cover(np.ascontiguousarray(np.stack([px, py], 1) * F.SS), np.ascontiguousarray(dep), faces, first, z2, ids, bary)
                    first += len(faces)
                big, first = np.zeros((H, W2, 3)), 0
                for P, faces, light in shells:
                    M._flat(big, first, ids, bary, faces, np.ascontiguousarray(light))
                    first += len(faces)
                big[(zb > z2) | (z2 <= 0)] = 0
                acc += big.reshape(h, F.SS, w, F.SS, 3).mean((1, 3))
            for x, wide, area, colour in lines:
                px, py, dep = on(x)
                ok = (px >= 1) & (px < w - 1) & (py >= 1) & (py < h - 1) & (dep - glass > .1)
                if not ok.any():
                    continue
                px, py, dep = px[ok], py[ok], dep[ok]
                z = zb[(py * F.SS).astype(int), (px * F.SS).astype(int)]
                metres = width / w * dep / glass
                lum = colour[ok] * (np.asarray(area)[ok] / metres ** 2)[:, None] * ((z <= 0) | (1 / dep > z))[:, None]
                M._splat(acc, px, py, np.maximum(np.asarray(wide)[ok] / metres * .5, .55), lum)
            acc[rim] = 0
            code = pic.astype(float) / 255
            lin = np.where(code <= .04045, code / 12.92, ((code + .055) / 1.055) ** 2.4) + acc
            seen = acc.sum(2) > 1e-6
            pic[seen] = F.CURVE[(np.sqrt(np.clip(lin[seen], 0, 1)) * 4095).astype(int)].astype(np.uint8)
        return super().draw(pic, zb, pane, rim, k)


# ------------------------------------------------------------------------------------------------------------------ plain shapes

def tube(P, radius, n=6):
    """A round tube through points; radius one for each point. (points, faces, how squarely each point looks away: its own normal)"""
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    a = np.cross(t, np.where(np.abs(t[:, 1:2]) < .9, [[0, 1.0, 0]], [[1.0, 0, 0]]))
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    b = np.cross(t, a)
    ang = np.arange(n) * 2 * np.pi / n
    G = P[:, None] + np.asarray(radius)[:, None, None] * (np.cos(ang)[None, :, None] * a[:, None] + np.sin(ang)[None, :, None] * b[:, None])
    k = len(P)
    i, j = (g.ravel() for g in np.meshgrid(np.arange(k - 1), np.arange(n), indexing="ij"))
    p, q, r, s = i * n + j, i * n + (j + 1) % n, (i + 1) * n + j, (i + 1) * n + (j + 1) % n
    return G.reshape(-1, 3), np.concatenate([np.stack([p, q, s], 1), np.stack([p, s, r], 1)])


def skin_colours(mesh):
    """The colour of each point of the anglerfish, off its own maps (deep_sea_angler_skin.py)."""
    from aquarium.tools import deep_sea_angler_skin as K
    size = 2048
    m = K.maps(size)["colour"]
    at = np.clip((mesh["uv"] * size / A.SIZE).astype(int), 0, size - 1)
    c = np.stack([m[np.clip(at[:, 1] + i, 0, size - 1), np.clip(at[:, 0] + j, 0, size - 1)] for i in (-2, 0, 2) for j in (-2, 0, 2)]).mean(0).astype(float)
    return c * (1 - .7 * mesh["shade"] * (mesh["kind"] == 0))[:, None]


def egg(nu=48, nv=17):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu, endpoint=False), np.linspace(-.5, .5, nv), indexing="ij")
    i, j = (g.ravel() for g in np.meshgrid(np.arange(nu), np.arange(nv - 1), indexing="ij"))
    a, b, c, d = i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1
    return u, v, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


EGG = egg()
SMALL_EGG = egg(10, 7)


def comb(L, shape, lobes):
    """A lobed egg: its two lobes stand open at the mouth (v -.5) as far as `lobes` says."""
    u, v, faces = EGG
    r = np.sqrt(np.clip(1 - (2 * v) ** 2, 0, 1)) * (1 - .25 * np.clip(-v, 0, 1))
    lobe = np.clip(-v - .05, 0, .5) / .45
    x = np.cos(u) * r * shape["wide"] / 2 * (1 + .55 * lobes * lobe) + np.sign(np.cos(u)) * np.abs(np.cos(u)) ** 2 * lobe * .16 * lobes
    y = np.sin(u) * r * shape["thick"] / 2 * (1 - .25 * lobes * lobe)
    z = v - .10 * lobes * lobe * np.abs(np.cos(u)) ** 2
    return np.stack([x, y, z], -1).reshape(-1, 3) * L, faces


def small_fish(L, outline, swing, amp, phase, bend):
    """A lanternfish: its outline lofted, on the wave its record tells."""
    o = np.asarray(outline)
    s, n = o[:, 0], 10
    ang = np.arange(n) * 2 * np.pi / n
    side = amp * (swing[0] + swing[1] * s + swing[2] * s * s) * np.sin(2 * np.pi * (phase - .95 * s)) + .25 * bend * np.clip(s - .3, 0, 1) ** 2
    x = side[:, None] + o[:, 3:4] / 2 * np.cos(ang)
    y = np.where(np.sin(ang) > 0, o[:, 1:2], o[:, 2:3]) * np.sin(ang) * .9
    P = np.stack([x, y, np.broadcast_to((s - .4)[:, None], x.shape)], -1).reshape(-1, 3) * L
    k = len(s)
    i, j = (g.ravel() for g in np.meshgrid(np.arange(k - 1), np.arange(n), indexing="ij"))
    p, q, r, t = i * n + j, i * n + (j + 1) % n, (i + 1) * n + j, (i + 1) * n + (j + 1) % n
    return P, np.concatenate([np.stack([p, q, t], 1), np.stack([p, t, r], 1)])


# ------------------------------------------------------------------------------------------------------------------ the picture

def with_gear(lay, size):
    """The layout with the shapes stage's real gear and pane edge (deep_sea_gear.py) in the place of the plain solids."""
    def make():
        from aquarium.tools import deep_sea_gear as G
        from aquarium.tools import deep_sea_look as LK
        out, wide = {}, max(size[0], 640)                                            # small pictures take a small part of one drawn once
        full = (wide, wide * 9 // 16)
        bare = M._layout(size, True)
        panes = M.room_panes()
        for s, n, e in (("south-screen", "rail", "rim_left"), ("north-screen", "tray", "rim_right")):
            gear, edge = G.thing(n, 2048), G.thing(e, 512)
            pic = LK.through(s, [gear, edge], (0, 0, 1, 1), full, bare=True, lay=size[0], rim_drawn=True)
            from PIL import Image
            pic = np.asarray(Image.fromarray(pic).resize(size, Image.BOX if wide > size[0] else Image.BICUBIC)).astype(float) / 255
            lin = np.where(pic <= .04045, pic / 12.92, ((pic + .055) / 1.055) ** 2.4)
            eye, ll, right, up, toward, width, height, glass = F.frame(panes[s])
            rel = eye - gear.P
            k = np.maximum(rel @ toward, 1e-3)
            hit = eye - rel * (glass / k)[:, None] - ll
            w, h = size
            zb, ids, bary = np.zeros((h, w)), np.full((h, w), -1), np.zeros((h, w, 2))
            F.cover(np.ascontiguousarray(np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)), np.ascontiguousarray(k), np.ascontiguousarray(gear.F), 0, zb, ids, bary)
            rim, on = bare[s + "__rim"], zb > 0
            out[s + "__back"] = np.where((on | rim)[..., None], lin, bare[s + "__back"])
            out[s + "__z_set"] = np.where(on, glass - 1 / np.maximum(zb, 1e-9), bare[s + "__z_set"])
            out[s + "__veil"], out[s + "__rim"] = bare[s + "__veil"], rim
        out["k"] = np.array(bare["k"])
        return out
    from aquarium.tools import deep_sea_gear, deep_sea_look
    return F.kept(f"deep-sea-geared-1-{SK.LOOK}-{size[0]}x{size[1]}", make, deep_sea_gear.__file__, deep_sea_look.__file__, SK.__file__)


class Drawer(M.Drawer):
    def __init__(self, tape, seed, size=(960, 540), bare=False):
        super().__init__(size, True, seed, bare)
        if not bare:
            self.lay = with_gear(self.lay, size)
        self.tape, self.cast = tape, D.Cast(seed)
        self.row = self.cast.by_name
        self.mesh = A.angler()
        kind = self.mesh["kind"].astype(int)
        clear = A.clear_at(self.mesh["part"], self.mesh["u"], self.mesh["s"], kind)
        self.grey, self.thin, self.glow = GREY[kind], clear, kind == 6
        self.colour = skin_colours(self.mesh)
        f = self.mesh["F"]
        self.solid = clear[f].mean(1) < .5
        self.L = self.cast.length
        water = flow.Flow(self.cast.scene["water"], seed)
        self.specks = {s: Specks(self.panes[s], seed + n) for n, s in enumerate(SCREENS)}
        for s in self.specks.values():
            s.water = water

    def gear_at(self, screen, part, size):
        """1 / metres from the eye to the gear, at each point of the picture (0: none there)."""
        from PIL import Image
        z = self.lay[f"{screen}__z_set"]
        if part is not None:
            l, b, pw, ph = part
            H, Wd = z.shape
            z = np.asarray(Image.fromarray(np.maximum(z, -1e6).astype(np.float32)).resize(size, Image.NEAREST, box=(l * Wd, (1 - b - ph) * H, (l + pw) * Wd, (1 - b) * H)))
        glass = F.frame(self.panes[screen])[-1]
        return np.where(z > -1e3, 1 / (glass - np.maximum(z, -1e3)), 0.0)

    def light(self, x, wide, area, colour, eye):
        """Points of a fine clear thing that catches the lamps: (places, width, each one's area, the light it sends)."""
        arrive, _ = SK.lamplight(x)
        behind = np.maximum(-x[:, 2], 0)
        return x, np.full(len(x), wide), area, colour * arrive / np.pi * np.exp(-(SK.ABSORB + SK.SCATTER) * behind[:, None]) * self.k * 1.15

    def shell(self, P, N, eye, much):
        """A clear skin's own light at each point: next to nothing square on, a bright line where it is seen along."""
        to = eye - P
        to /= np.linalg.norm(to, axis=1, keepdims=True)
        rim = 1 - np.abs((N * to).sum(1))
        _, _, _, c = self.light(P, 1, 1, much * (.008 + .05 * rim ** 2 + .45 * rim ** 7)[:, None] * np.array([.85, .95, 1.0]), eye)
        return c

    def pose(self, f):
        a = self.tape["angler"]
        return AN.pose(a.phase[f], a.amp[f], a.bend[f], a.k[f], a.x[f])

    def angler(self, f, i, pose=None):
        a = self.tape["angler"]
        s = self.L[self.cast.slots("angler")][i] / AN.FULL
        jaw = JAW[0] + float(a.x[f, i, 16]) * (JAW[1] - JAW[0])
        P = A.posed(self.mesh, pose or self.pose(f), i, jaw)
        P = np.ascontiguousarray((P * s) @ a.R[f, i].T + a.X[f, i])
        N = A.joined(F.normals(P, self.mesh["F"]))
        C = M.lit(P, N, np.ones(len(P)), self.thin, self.glow, self.k, self.colour)
        at = P[self.glow].mean(0)                                                   # the lure's own small light on its face
        to = at - P
        r2 = np.maximum((to ** 2).sum(1), 2.5e-4)
        own = LURE_LIGHT * np.clip((N * to).sum(1) / np.sqrt(r2) * .7 + .3, 0, 1) / r2
        to = np.asarray(self.panes[SCREENS[0] if at[0] < 0 else SCREENS[1]]["eye"], float) - P
        face = np.clip((N * to).sum(1) / np.linalg.norm(to, axis=1), 0, 1)                                    # a pearl, not a disc (the film, 0:17.2): its top third white,
        cap = np.clip(N[:, 1] + .1, 0, 1) ** 3                                                                  # the rest grey-violet (110 to 150 of 255 there), its rim going into the dark
        bulb = (face ** 1.2 * (.06 + 1.1 * cap))[:, None] * (1 - (1 - cap[:, None]) * np.array([.10, .14, 0.0]))
        C = np.where(self.glow[:, None], C * bulb, C)
        C = C + np.where(self.glow, 0, own)[:, None] * np.array([.75, .85, 1.0]) * self.colour / .05
        return P, self.mesh["F"], C, self.solid

    def shapes(self, f, eye):
        """Everybody at frame f but the anglerfish: [(points, faces, light, which faces are not seen through)]"""
        T, out = self.tape, []
        self.shells, self.lines = [], []
        c = T["comb"]
        who = np.arange(self.L.size)[self.cast.slots("comb")]
        for i in range(c.X.shape[1]):
            P, faces = comb(self.L[who[i]], self.row["comb"]["shape"], c.pamp[f, i])
            P = np.ascontiguousarray(P @ c.R[f, i].T + c.X[f, i])
            N = F.normals(P, faces)
            u, v, _ = EGG
            self.shells.append((P, faces, self.shell(P, N, eye, 1.0)))
            nu, nv = EGG[0].shape
            v = np.linspace(-.40, .44, 60)
            G = P.reshape(nu, nv, 3)
            run = 2 * np.pi * (5 * v + c.phase[f, i])                                  # the beating combs split the lamps' light: colours run down each row
            band = np.stack([.5 + .5 * np.cos(run - a) for a in (0, 2.1, 4.2)], 1) ** 2
            rows = []
            for r_ in range(8):
                q = G[int(round((r_ + .5) * nu / 8)) % nu]
                rows.append(np.stack([np.interp(v, np.linspace(-.5, .5, nv), q[:, e]) for e in range(3)], 1))
            x = np.concatenate(rows)
            L_ = self.L[who[i]]
            shine = .03 + .48 * np.tile(band, (8, 1)) * c.amp[f, i]
            self.lines.append(self.light(x, .0022 * L_ / .12, np.full(len(x), .0022 * L_ / .12 * L_ * .84 / 60), shine, eye))
            g = np.random.default_rng([i, 8]).normal(size=(90, 3)) * (.030, .022, .16)          # its gut and the canals off it, pale threads down its middle
            x = (g * L_) @ c.R[f, i].T + c.X[f, i]
            self.lines.append(self.light(x, .003 * L_ / .12, np.full(len(x), 1.1e-5 * (L_ / .12) ** 2), np.tile([.034, .031, .030], (len(x), 1)), eye))
        n = T["lanternfish"]
        who, body = np.arange(self.L.size)[self.cast.slots("lanternfish")], self.row["lanternfish"]["body"]
        for i in range(n.X.shape[1]):
            P, faces = small_fish(self.L[who[i]], body["outline"], body["swing"], 1.3 * n.amp[f, i], n.phase[f, i], n.bend[f, i])
            P = np.ascontiguousarray(P @ n.R[f, i].T + n.X[f, i])
            N = F.normals(P, faces)
            up = np.tile(np.sin(np.arange(10) * 2 * np.pi / 10), len(P) // 10)
            skin = np.where(up[:, None] > .4, np.array([.035, .04, .05]), np.array([.13, .15, .17]) * (1 + .5 * (np.abs(up[:, None]) < .35)))              # a black back over a silvery side
            out.append((P, faces, M.lit(P, N, np.zeros(len(P)), np.zeros(len(P), bool), np.zeros(len(P)), self.k, skin), np.ones(len(faces), bool)))
        for n_, (P, w, kind) in enumerate(self.strings(f)):
            bells = self.row[("nanomia", "rope")[kind]]["strand"]["bells"]
            out += self.frilled(P, w, kind, bells, n_, eye)
            self.threads(P[bells:], w[bells:], kind, eye)
        return out

    def frilled(self, P, w, kind, bells, n, eye):
        """A string as photographs show one: clear bells in two rows at its head, then a stem thick with small leaves, pale and here and there orange."""
        T = np.gradient(P, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        A_ = np.empty_like(P)                                                        # a side that is carried along the stem, so that its leaves do not spin
        a = np.array([.3, .1, .95])
        for i in range(len(P)):
            a = a - T[i] * (a @ T[i])
            a = a / max(np.linalg.norm(a), 1e-6)
            A_[i] = a
        B = np.cross(T, A_)
        out = []
        u, v, faces = SMALL_EGG
        r = np.sqrt(np.clip(1 - 4 * v.ravel() ** 2, 0, 1))
        shape = np.stack([np.cos(u).ravel() * r, np.sin(u).ravel() * r, v.ravel()], 1)
        size = np.array([.009, .009, .020]) if kind == 0 else np.array([.017, .017, .042])
        many = []
        for j in range(bells):
            i, squirt = j, 1 - .10 * w[j] / 100
            side = A_[i] * (1 if j % 2 else -1)
            up = -T[i] * .6 + side * .8                                              # each bell stands off the stem, its mouth back and out
            up = up / np.linalg.norm(up)
            x = np.cross(up, B[i])
            grow = min(.45 + .14 * j, 1.0)                                           # the young ones at the top are small
            many.append(P[i] + side * size[0] * .75 * grow + (shape * size * [squirt, squirt, 1] * grow) @ np.stack([x, B[i], up]))
        G = np.concatenate(many)
        Fc = np.concatenate([faces + j * len(shape) for j in range(bells)])
        N = F.normals(np.ascontiguousarray(G), Fc)
        self.shells.append((np.ascontiguousarray(G), Fc, self.shell(G, N, eye, 1.6)))
        G, Fc = tube(P[1:], np.full(len(P) - 1, .0011 if kind == 0 else .0030))
        N = F.normals(np.ascontiguousarray(G), Fc)
        pale = np.array([.75, .62, .55]) if kind == 0 else np.array([.70, .68, .66])
        out.append((G, Fc, M.lit(G, N, np.zeros(len(G)), np.ones(len(G), bool), np.zeros(len(G)), self.k, np.tile(pale, (len(G), 1))), np.zeros(len(Fc), bool)))
        rng = np.random.default_rng([n, 5])
        m = 24 * (len(P) - bells) if kind else 9 * (len(P) - bells)
        at = np.sort(rng.uniform(bells - .5, len(P) - 1.01, m))
        i = at.astype(int)
        root = P[i] + (P[i + 1] - P[i]) * (at - i)[:, None]
        ang = rng.uniform(0, 2 * np.pi, m)
        away = np.cos(ang)[:, None] * A_[i] + np.sin(ang)[:, None] * B[i]
        out_ = away * .85 + T[i] * rng.uniform(.0, .9, (m, 1))
        across = np.cross(T[i], away)
        long = (rng.uniform(.003, .009, m) if kind == 0 else rng.uniform(.010, .028, m))[:, None] * (.6 + .4 * w[i] / 100)[:, None]
        V = np.stack([root, root + out_ * long * .55 + across * long * .22, root + out_ * long, root + out_ * long * .55 - across * long * .22], 1).reshape(-1, 3)
        q = 4 * np.arange(m)[:, None]
        Fc = np.concatenate([q + [0, 1, 2], q + [0, 2, 3]])
        orange = rng.uniform(0, 1, m) < (.35 if kind == 0 else .12)
        C = np.where(orange[:, None], [.85, .34, .16], [1.25, 1.18, 1.08]) * rng.uniform(.3, 1.0, (m, 1))
        out.append((V, Fc, M.lit(V, np.repeat(np.cross(out_, across), 4, 0), np.zeros(len(V)), np.ones(len(V), bool), np.zeros(len(V)), self.k, np.repeat(C, 4, 0)), np.zeros(len(Fc), bool)))
        return out

    def threads(self, P, w, kind, eye):
        """The fishing threads: fine lines that leave the stem to any side and hang, with bright beads on them, as long as the string has let them out."""
        rng = np.random.default_rng([3, kind])
        many = 20 if kind == 0 else 2 * len(P)
        at = np.sort(rng.uniform(0, len(P) - 1.01, many))
        i = at.astype(int)
        root = P[i] + (P[i + 1] - P[i]) * (at - i)[:, None]
        long = (.03 + .11 * rng.uniform(0, 1, many) ** 2) * (.15 + .85 * w[i] / 100) if kind == 0 else .02 + .13 * rng.uniform(0, 1, many) ** 3
        side = rng.normal(0, 1, (many, 3)) * (1, .3, 1)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        s, m = np.linspace(.03, 1, 26), 26
        wave = rng.uniform(0, 6.28, many)[:, None] + 5 * s
        x = root[:, None] + long[:, None, None] * ((.55 * (1 - np.exp(-3 * s)))[None, :, None] * side[:, None] + np.stack([.05 * np.sin(wave), -np.broadcast_to(s ** 1.3, wave.shape) * .9, .05 * np.cos(wave)], -1))
        bead = np.where(rng.uniform(0, 1, (many, m)) < .18, 1.6, .28)
        colour = bead[..., None] * (np.array([.8, .50, .36]) if kind == 0 else np.array([.75, .66, .56]))
        area = np.repeat(.0007 * long / m, m)
        self.lines.append(self.light(x.reshape(-1, 3), .0007, area, colour.reshape(-1, 3), eye))

    def strings(self, f):
        """[(points in the world, their fourth number, 0 a small one or 1 a rope)], from the shape message and the records alone."""
        T, out = self.tape, []
        metres = lambda q: np.stack([q[:, 1], q[:, 2], -q[:, 0]], 1).astype(float) / 100                     # noqa: E731
        for i in range(self.row["nanomia"]["count"]):
            q = T.rows[2][f][40 * i:40 * (i + 1)]
            out.append((metres(q) + T["nanomia"].X[f, i], q[:, 3], 0))
        for i in range(self.row["rope"]["count"]):
            q = T.rows[i][f][:self.row["rope"]["strand"]["points"]]
            out.append((metres(q) + T["rope"].X[f, i], q[:, 3], 1))
        return out

    def seen(self, screen, X, grow=.35):
        """Which of these places this TV could show."""
        eye, ll, right, up, toward, width, height, glass = F.frame(self.panes[screen])
        rel = eye - np.asarray(X)
        k = np.maximum(rel @ toward, 1e-3)
        hit = eye - rel * (glass / k)[:, None] - ll
        g = grow * glass / k
        return (hit @ right > -g) & (hit @ right < width + g) & (hit @ up > -g) & (hit @ up < height + g)

    def on(self, screen, X):
        eye, ll, right, up, toward, width, height, glass = F.frame(self.panes[screen])
        rel = eye - np.asarray(X)
        hit = eye - rel * (glass / (rel @ toward))[..., None] - ll
        return hit @ right / width, hit @ up / height

    def shot(self, f, screens=SCREENS, part=None, size=None):
        """The picture of frame f on each screen."""
        self.drift(float(self.tape.t[f]))
        a, pose = self.tape["angler"], self.pose(f)
        fish = {}
        pics = []
        for s in screens:
            eye = np.asarray(self.panes[s]["eye"], float)
            things, halo = [], []
            for i in np.flatnonzero(self.seen(s, a.X[f])):
                if i not in fish:
                    fish[i] = self.angler(f, i, pose)
                things.append(fish[i])
                at = fish[i][0][self.glow].mean(0)                                   # the light the water round its lure sends on: a glow that falls off, wide and faint over small and bright
                for r, much in ((.010, .30), (.024, .07), (.075, .007)):
                    halo.append((at[None], np.array([2 * r]), np.array([np.pi * r * r]), much * np.exp(-M.LOSS * max(-at[2], 0))[None] * np.array([.80, .92, 1.0])))
            for t in self.shapes(f, eye):
                if self.seen(s, t[0][:: max(len(t[0]) // 40, 1)]).any():
                    things.append(t)
            self.specks[s].clear = [q for q in self.shells if self.seen(s, q[0][:: max(len(q[0]) // 40, 1)]).any()], halo + [q for q in self.lines if self.seen(s, q[0][:: max(len(q[0]) // 40, 1)]).any()]
            self.specks[s].gear = self.gear_at(s, part, size or self.size)
            pics.append(self.picture([(P, np.ascontiguousarray(q.astype(np.int64)), C, solid) for P, q, C, solid in things], s, f / 30, part, size))
        return pics


# ------------------------------------------------------------------------------------------------------------------ what to film

def scout(seeds, seconds):
    """Every 20 s of these worlds: who is in each TV, how near, and whether the nearest anglerfish shows its lure."""
    for seed in seeds:
        w = D.World(None, seed)
        panes = M.room_panes()
        log = []
        while w.t < seconds:
            for _ in range(30):
                w.step()
            log.append((w.t, w.swim.X.copy(), -w.swim.R[:, :, 2].copy(), w.F.X.copy(), w.S.P.copy(), w.S.V.copy()))
        nA = w.A.n
        frames = {s: F.frame(panes[s]) for s in SCREENS}

        def deep(s, X):
            eye, ll, right, up, toward, width, height, glass = frames[s]
            rel = eye - X
            k = np.maximum(rel @ toward, 1e-3)
            hit = eye - rel * (glass / k)[:, None] - ll
            x, y = hit @ right / width, hit @ up / height
            return np.where((x > .05) & (x < .95) & (y > .08) & (y < .92), k - glass, np.nan)
        for a in range(0, len(log) - 39, 20):
            line = []
            for s in SCREENS:
                rows = log[a:a + 40]
                dA = np.array([deep(s, r[1][:nA]) for r in rows])
                dC = np.array([deep(s, r[1][nA:]) for r in rows])
                dL = np.array([deep(s, r[3]) for r in rows])
                dS = np.array([deep(s, r[4]) for r in rows])
                cut = int(w.S.count[w.S.kind == 0].sum())
                share = np.isfinite(dA).mean(0)
                near = ""
                if (share > .5).any():
                    i = int(np.nanargmin(np.where(share > .5, np.nanmean(np.where(np.isfinite(dA), dA, np.nan), 0) if np.isfinite(dA).any() else 9, 9)))
                    near = f"angler{i} {np.nanmin(dA[:, i]):.1f}-{np.nanmax(dA[:, i]):.1f}m {share[i]:.0%}"
                many = int((share > .3).sum())
                line.append(f"{near:<26} anglers {many} comb {np.nanmin(np.where(np.isfinite(dC), dC, 9)):.1f}m x{np.isfinite(dC).sum(1).mean():.1f} lf x{np.isfinite(dL).sum(1).mean():.1f}"
                            f" nan {np.isfinite(dS[:, :cut]).any(1).mean():.0%} rope {np.isfinite(dS[:, cut:]).any(1).mean():.0%}")
            print(f"seed {seed} {log[a][0]:5.0f} s | {line[0]} | {line[1]}", flush=True)


def pick(seed, upto=300.0, length=20.0):
    """The start, to 10 s, of the stretch of this world that shows an anglerfish best: well inside a window, near, all of it."""
    panes, at = M.room_panes(), []
    for t in np.arange(10.0, upto + 1, 10.0):
        w = kept.world_at(D.World, float(t), seed)
        n = w.A.n
        X, tail = w.swim.X[:n], w.swim.R[:n, :, 2] * w.A.N[:, AN.SCALE][:, None]
        row = []
        for s in SCREENS:
            eye, ll, right, up, toward, width, height, glass = F.frame(panes[s])
            inside, near = np.ones(n, bool), np.zeros(n)
            for off in (-.16, .36):                                                     # its jaw and its tail fan
                rel = eye - (X + tail * off)
                k = np.maximum(rel @ toward, 1e-3)
                hit = eye - rel * (glass / k)[:, None] - ll
                x, y = hit @ right / width, hit @ up / height
                inside &= (x > .06) & (x < .94) & (y > .06) & (y < .94)
                near = k - glass
            to = eye - X
            crown = np.einsum("ij,ij->i", w.swim.R[:n, :, 1], to / np.linalg.norm(to, axis=1)[:, None])      # its crown and its lure toward the glass, as the film has it
            row.append(np.where(inside, 1 + np.clip(3.0 - near, 0, 2.2) + 1.5 * np.clip(crown + .3, 0, 1), 0))
        at.append(row)
    at = np.array(at)                                                                   # (moments, screens, fish)
    m = int(length // 10) + 1
    score = np.array([at[i:i + m].min(0).max() * 2 + at[i:i + m].mean(0).max() for i in range(len(at) - m + 1)])
    start = 10.0 * (1 + int(np.argmax(score)))
    print("world", seed, "best from", start, "s, score", round(float(score.max()), 2), "; by moment", np.round(score, 1), flush=True)
    return start, float(score.max())


def tape_of(seed, start, seconds, fps=30):
    w = kept.world_at(D.World, start, seed)
    t = kept.tape(w, seconds, fps)
    print("world", seed, "at", round(start), "s:", w.report()["counts"], flush=True)
    return t


def nearest(d: Drawer):
    """(anglerfish, screen) to look at: the one nearest the glass that is well inside a window for most of the tape."""
    X = d.tape["angler"].X
    best = None
    for s in SCREENS:
        for i in range(X.shape[1]):
            x, y = d.on(s, X[:, i])
            inside = ((x > .1) & (x < .9) & (y > .1) & (y < .9)).mean()
            if inside > .5:
                m = float(-X[:, i, 2].mean()) + 2 * (1 - inside)
                if best is None or m < best[0]:
                    best = (m, i, s)
    return best[1:] if best else (int(np.argmax(X[:, :, 2].mean(0))), SCREENS[0])


def sheets(seed, start, name, seconds=20.0):
    from PIL import Image, ImageDraw
    t0 = time.time()
    tape = tape_of(seed, start, seconds)
    d = Drawer(tape, seed)
    print("tape and drawer", round(time.time() - t0), "s", flush=True)
    font, last = SK.font(16), len(tape.t) - 1
    # the beat first: it is the sheet that matters
    hero, s = nearest(d)
    X = tape["angler"].X[:, hero]
    per = 30 / 8
    x, y = d.on(s, X)
    ok = (x > .15) & (x < .85) & (y > .15) & (y < .85)
    span = int(19 * per)
    score = [ok[a:a + span].mean() + .25 * X[a:a + span, 2].mean() for a in range(0, last - span, 15)]
    a = 15 * int(np.argmax(score))
    frames = [int(a + round(i * per)) for i in range(20)]
    cell, tall = (250, 280), .62
    wide = tall * cell[0] / cell[1] * 540 / 960
    x, y = x[frames], y[frames] + .06
    part = (float(np.clip((x.min() + x.max()) / 2 - wide / 2, 0, 1 - wide)), float(np.clip((y.min() + y.max()) / 2 - tall / 2, 0, 1 - tall)), wide, tall)
    film = film_strip(16.8, 8, 20, cell, "crop=640:716:500:0")
    sheet = Image.new("RGB", (10 * cell[0], 4 * cell[1] + 50), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 3), "The film, 0:16.8 on, 8 frames a second", fill=(230, 230, 230), font=font)
    dr.text((6, 2 * cell[1] + 28), f"The world, the same spacing: anglerfish {hero}, the {'left' if s == SCREENS[0] else 'right'} TV, from {tape.t[a]:.0f} s, {-X[frames, 2].mean():.1f} m behind the glass",
            fill=(230, 230, 230), font=font)
    for i, f in enumerate(frames):
        at = ((i % 10) * cell[0], (i // 10) * cell[1])
        if i < len(film):
            sheet.paste(Image.fromarray(film[i]), (at[0], at[1] + 25))
        sheet.paste(Image.fromarray(d.shot(f, (s,), part, cell)[0]), (at[0], at[1] + 2 * cell[1] + 50))
    sheet.save(folder() / f"{name}_beat.jpg", quality=90)
    print("beat", round(time.time() - t0), "s", flush=True)
    # both TVs whole, twelve moments
    cell, d.at = (640, 180), None
    out = Image.new("RGB", (4 * 420 + 4, 2 * 240 + 6 * 0 + 6 * (cell[1] + 4) + 60), (16, 16, 18))
    dr = ImageDraw.Draw(out)
    dr.text((6, 3), "The film, eight moments of 0:08 to 0:32", fill=(230, 230, 230), font=font)
    for i, t in enumerate(np.linspace(8.6, 31.5, 8)):
        out.paste(Image.fromarray(M.film_frame(float(t), (416, 234))), (4 + (i % 4) * 420, 26 + (i // 4) * 238))
    y0 = 26 + 2 * 238 + 24
    dr.text((6, y0 - 22), f"The world {seed} from {tape.t[0]:.0f} s: both TVs, every {seconds / 11:.1f} s", fill=(230, 230, 230), font=font)
    w2 = (out.width - 12) // 2
    small = (w2 // 2 - 1, (w2 // 2 - 1) * 9 // 16)
    for i in range(12):
        l, r = d.shot(int(i * last / 11), SCREENS, (0, 0, 1, 1), small)
        at = (4 + (i % 2) * (w2 + 4), y0 + (i // 2) * (small[1] + 4))
        if at[1] + small[1] > out.height:
            grown = Image.new("RGB", (out.width, at[1] + (6 - i // 2) * (small[1] + 4)), (16, 16, 18))
            grown.paste(out)
            out = grown
        out.paste(Image.fromarray(np.concatenate([l, r], 1)), at)
    out.save(folder() / f"{name}_both.jpg", quality=90)
    print("both", round(time.time() - t0), "s", flush=True)


def film_strip(t0, fps, count, cell, crop=None):
    import subprocess
    from aquarium.tools.common import workspace
    src = workspace() / "assets" / "deep-sea" / "references" / "film" / M.FILM
    vf = f"fps={fps}," + (crop + "," if crop else "") + f"scale={cell[0]}:{cell[1]}"
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t0}", "-i", str(src), "-frames:v", str(count), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, cell[1], cell[0], 3)


def strand(seed, start, name, seconds=20.0):
    """Eleven moments of what else lives there, closer: the nearest small siphonophore, comb jelly, lanternfish and the rope, each in the TV that shows it best."""
    from PIL import Image, ImageDraw
    tape = tape_of(seed, start, seconds)
    d = Drawer(tape, seed)
    font, last, rows = SK.font(14), len(tape.t) - 1, []
    for kind, wide in (("nanomia", .34), ("comb", .22), ("lanternfish", .16), ("rope", .8)):
        X = tape[kind].X if kind != "rope" else np.stack([d.strings(f)[-1][0][::10] for f in range(0, last + 1, 30)])
        if kind == "rope":
            X = X[np.minimum(np.arange(last + 1) // 30, len(X) - 1)]
        best = None
        for s in SCREENS:
            x, y = d.on(s, X.reshape(-1, 3))
            x, y = x.reshape(X.shape[:2]), y.reshape(X.shape[:2])
            inside = ((x > .08) & (x < .92) & (y > .1) & (y < .9)).mean(0)
            i = int(np.argmax(inside * 3 + np.minimum(X[:, :, 2].mean(0), -.2) * .5))
            if best is None or inside[i] > best[0]:
                best = (inside[i], i, s, x[:, i], y[:, i])
        rows.append((kind, wide, best))
    cell = (300, 170)
    sheet = Image.new("RGB", (8 * (cell[0] + 4), len(rows) * (cell[1] + 24) + 4), (16, 16, 18))
    dr = ImageDraw.Draw(sheet)
    for r, (kind, wide, (inside, i, s, x, y)) in enumerate(rows):
        dr.text((6, r * (cell[1] + 24) + 3), f"{kind} {i}, {'left' if s == SCREENS[0] else 'right'} TV, in the picture {inside:.0%}, {-float(tape[kind].X[:, min(i, tape[kind].X.shape[1] - 1), 2].mean()):.1f} m deep",
                fill=(220, 220, 220), font=font)
        d.at = None
        for n in range(8):
            f = int(n * last / 7)
            a, b = (float(x[f]), float(y[f])) if kind != "rope" else (.5, .5)
            part = (float(np.clip(a - wide / 2, 0, 1 - wide)), float(np.clip(b - wide / 2, 0, 1 - wide)), wide, wide)
            d.at = None
            sheet.paste(Image.fromarray(d.shot(f, (s,), part, cell)[0]), (n * (cell[0] + 4), r * (cell[1] + 24) + 22))
    sheet.save(folder() / f"{name}_others.jpg", quality=90)
    print("wrote", folder() / f"{name}_others.jpg", flush=True)


def close(seed, start, seconds=15.0):
    """The one fish nearest the glass, as large as the TV shows it, for as long as this lasts: <workspace>/review/deep-sea-world/fish.mp4."""
    from aquarium.tools.common import workspace
    tape = tape_of(seed, start, seconds)
    d = Drawer(tape, seed)
    hero, s = nearest(d)
    X, R = tape["angler"].X[:, hero], tape["angler"].R[:, hero]
    at = [d.on(s, X + R[:, :, 2] * off) for off in (-.16, .10, .36)]
    x, y = np.stack([a[0] for a in at]), np.stack([a[1] for a in at])
    tall = float(np.clip(max(np.ptp(y) + .10, (np.ptp(x) + .06) * 16 / 9 * 1.0, .5), .5, 1))
    wide = tall * 9 / 16 * 1.0                                                          # a square of the pane
    part = (float(np.clip((x.min() + x.max()) / 2 - wide / 2, 0, 1 - wide)), float(np.clip((y.min() + y.max()) / 2 - tall / 2, 0, 1 - tall)), wide, tall)
    print("anglerfish", hero, s, "part", np.round(part, 2), "metres behind", np.round(-X[[0, len(X) // 2, -1], 2], 2), flush=True)
    d.shapes, d.shells, d.lines = (lambda f, eye: []), [], []                                                    # it alone
    out = workspace() / "review" / "deep-sea-world" / "fish.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    video = F.Film(out, (720, 720), 30)
    for f in range(len(tape.t)):
        video.add(np.ascontiguousarray(d.shot(f, (s,), part, (720, 720))[0]))
    video.close()
    print("wrote", out, flush=True)


def clip(seed, start, seconds, name, width=640, fps=15, path=None, which=None):
    tape = tape_of(seed, start, seconds, fps)
    size = (width, width * 9 // 16)
    d = Drawer(tape, seed, size)
    video = F.Film(path or folder() / f"{name}.mp4", (2 * width, size[1]), fps)
    t0 = time.time()
    n, of = which or (0, 1)                                                              # a long film in pieces: the specks are let drift from its start, so the pieces join
    a, b = len(tape.t) * n // of, len(tape.t) * (n + 1) // of
    for f in range(a):
        d.drift(float(tape.t[f]))
    for f in range(a, b):
        video.add(np.ascontiguousarray(np.concatenate(d.shot(f), 1)))
        if f == a + 4:
            print(f"{(time.time() - t0) / 5:.2f} s a frame, {b - a} frames", flush=True)
    video.close()
    print("wrote", path or folder() / f"{name}.mp4", round(time.time() - t0), "s", flush=True)


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "scout":
        scout([int(x) for x in a[1].split(",")], float(a[2]))
    elif a[0] == "sheets":
        if a[2] == "auto":                                                              # the best stretch of the first so many worlds
            got = [(*pick(int(k)), int(k)) for k in a[1].split(",")]
            start, _, seed = max(got, key=lambda q: q[1])
            sheets(seed, start, a[3])
        else:
            sheets(int(a[1]), float(a[2]), a[3])
    elif a[0] == "strand":
        strand(int(a[1]), float(a[2]), a[3])
    elif a[0] == "close":
        close(int(a[1]), float(a[2]))
    elif a[0] == "clip":
        clip(int(a[1]), float(a[2]), float(a[3]), a[4], *(int(x) for x in a[5:7]))
    elif a[0] == "film":
        from aquarium.tools.common import workspace
        out = workspace() / "review" / "deep-sea-world"
        out.mkdir(parents=True, exist_ok=True)
        if len(a) > 3:
            clip(int(a[1]), float(a[2]), 20.0, "", 960, 30, folder() / f"world_{int(a[3])}.mp4", (int(a[3]), 4))
        else:
            clip(int(a[1]), float(a[2]), 20.0, "", 960, 30, out / "world.mp4")
    elif a[0] == "join":
        import subprocess
        from aquarium.tools.common import workspace
        (folder() / "world.txt").write_text("".join(f"file 'world_{n}.mp4'\n" for n in range(4)))
        out = workspace() / "review" / "deep-sea-world" / "world.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(folder() / "world.txt"), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
        print("wrote", out)


if __name__ == "__main__":
    main()

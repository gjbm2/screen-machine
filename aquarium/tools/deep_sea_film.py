"""The deep sea's world as films and sheets, grey, through the room's two real TVs: what it sends (tools/kept.py's tape), drawn. The processor; no Unreal.

    G=aquarium/tools/builder_cpu.sh; M="python -W ignore -m aquarium.tools.deep_sea_film"
    $G $M scout SEEDS SECONDS                          # what is in each TV, every 20 s, so that a stretch can be chosen (1,2,3 240)
    $G env SCENE_FILM_SS=1 $M sheets SEED START NAME   # NAME_both.jpg: twelve moments of 20 s through both TVs, under the film's twelve
                                                       # NAME_beat.jpg: the nearest anglerfish at 8 pictures a second, under the film's beat
                                                       # START may be `auto`, and SEED several (1,2): the stretch that shows an anglerfish best
    $G env SCENE_FILM_SS=1 $M clip SEED START SECONDS NAME [width 640] [fps 15]      # a cheap film to judge by
    $G $M film SEED START                              # <workspace>/review/deep-sea-world/world.mp4: 20 s, 960 x 540 a TV, 30 a second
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

    def step(self, dt, t):
        self.x += (self.water.velocity(self.x, t) + self.fall) * dt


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


def egg(nu=48, nv=17):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu, endpoint=False), np.linspace(-.5, .5, nv), indexing="ij")
    i, j = (g.ravel() for g in np.meshgrid(np.arange(nu), np.arange(nv - 1), indexing="ij"))
    a, b, c, d = i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1
    return u, v, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


EGG = egg()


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

class Drawer(M.Drawer):
    def __init__(self, tape, seed, size=(960, 540), bare=False):
        super().__init__(size, True, seed, bare)
        self.tape, self.cast = tape, D.Cast(seed)
        self.row = self.cast.by_name
        self.mesh = A.angler()
        kind = self.mesh["kind"].astype(int)
        self.grey, self.thin, self.glow = GREY[kind], kind == 4, kind == 6
        f = self.mesh["F"]
        self.solid = kind[f].max(1) != 4
        self.L = self.cast.length
        water = flow.Flow(self.cast.scene["water"], seed)
        self.specks = {s: Specks(self.panes[s], seed + n) for n, s in enumerate(SCREENS)}
        for s in self.specks.values():
            s.water = water

    def _fades(self, P, N, eye, grey, edge):
        """A clear body: only its edges and what stands on it catch the light. Light in the lamps' own strength."""
        to = eye - P
        to /= np.linalg.norm(to, axis=1, keepdims=True)
        rim = (1 - np.abs((N * to).sum(1))) ** 1.6
        return M.lit(P, N, grey * (edge + (1 - edge) * rim), np.ones(len(P), bool), np.zeros(len(P)), self.k)

    def pose(self, f):
        a = self.tape["angler"]
        return AN.pose(a.phase[f], a.amp[f], a.bend[f], a.k[f], a.x[f])

    def angler(self, f, i, pose=None):
        a = self.tape["angler"]
        s = self.L[self.cast.slots("angler")][i] / AN.FULL
        jaw = JAW[0] + float(a.x[f, i, 16]) * (JAW[1] - JAW[0])
        P = A.posed(self.mesh, pose or self.pose(f), i, jaw)
        P = np.ascontiguousarray((P * s) @ a.R[f, i].T + a.X[f, i])
        N = F.normals(P, self.mesh["F"])
        C = M.lit(P, N, self.grey, self.thin, self.glow, self.k)
        at = P[self.glow].mean(0)                                                   # the lure's own small light on its face
        to = at - P
        r2 = np.maximum((to ** 2).sum(1), 2.5e-4)
        own = LURE_LIGHT * np.clip((N * to).sum(1) / np.sqrt(r2) * .7 + .3, 0, 1) / r2
        C = C + np.where(self.glow, 0, own * self.grey / .075)[:, None] * np.array([.75, .85, 1.0])
        return P, self.mesh["F"], C, self.solid

    def shapes(self, f, eye):
        """Everybody at frame f but the anglerfish: [(points, faces, light, which faces are not seen through)]"""
        T, out = self.tape, []
        c = T["comb"]
        who = np.arange(self.L.size)[self.cast.slots("comb")]
        for i in range(c.X.shape[1]):
            P, faces = comb(self.L[who[i]], self.row["comb"]["shape"], c.pamp[f, i])
            P = np.ascontiguousarray(P @ c.R[f, i].T + c.X[f, i])
            N = F.normals(P, faces)
            u, v, _ = EGG
            on = np.clip((np.abs(np.cos(4 * u)).ravel() - .93) / .07, 0, 1) * np.clip(1 - np.abs(v.ravel() / .42), 0, 1) ** .3
            band = .5 + .5 * np.cos(2 * np.pi * (5 * v.ravel() + c.phase[f, i]))
            C = self._fades(P, N, eye, np.full(len(P), .9), .10) + M.lit(P, N, on * (.6 + 2.6 * band * c.amp[f, i] * 2), np.ones(len(P), bool), np.zeros(len(P)), self.k)
            out.append((P, faces, C, np.zeros(len(faces), bool)))
        n = T["lanternfish"]
        who, body = np.arange(self.L.size)[self.cast.slots("lanternfish")], self.row["lanternfish"]["body"]
        for i in range(n.X.shape[1]):
            P, faces = small_fish(self.L[who[i]], body["outline"], body["swing"], 1.3 * n.amp[f, i], n.phase[f, i], n.bend[f, i])
            P = np.ascontiguousarray(P @ n.R[f, i].T + n.X[f, i])
            N = F.normals(P, faces)
            out.append((P, faces, M.lit(P, N, np.full(len(P), .45), np.zeros(len(P), bool), np.zeros(len(P)), self.k), np.ones(len(faces), bool)))
        for P, w, kind in self.strings(f):
            bells = self.row[("nanomia", "rope")[kind]]["strand"]["bells"]
            j = np.arange(len(P))
            thick = (.0045 if kind == 0 else .0075) * np.ones(len(P))
            thick[:bells] = (.012 if kind == 0 else .017) * (1 + .22 * np.where(j[:bells] % 2, 1, -1)) * (1 - .10 * w[:bells] / 100)
            G, faces = tube(P, thick)
            N = F.normals(np.ascontiguousarray(G), faces)
            out.append((G, faces, self._fades(G, N, eye, np.full(len(G), 1.1), .30), np.zeros(len(faces), bool)))
            out.append(self.threads(P[bells:], w[bells:], kind, eye))
        return out

    def threads(self, P, w, kind, eye):
        """The fishing threads: fine hanging lines, as long as the string has let them out."""
        rng = np.random.default_rng(3)
        at = np.linspace(0, len(P) - 1, 16 if kind == 0 else 2 * len(P))
        i = np.minimum(at.astype(int), len(P) - 2)
        root = P[i] + (P[i + 1] - P[i]) * (at - i)[:, None]
        long = (.035 + .09 * rng.uniform(0, 1, len(at))) * (.15 + .85 * w[i] / 100) if kind == 0 else (.03 + .07 * rng.uniform(0, 1, len(at)))
        drop = np.stack([rng.normal(0, .25, len(at)), -np.ones(len(at)), rng.normal(0, .25, len(at))], 1)
        wide = np.cross(drop, eye - root)
        wide *= (.0008 / np.linalg.norm(wide, axis=1))[:, None]
        tip = root + drop * long[:, None]
        V = np.stack([root - wide, root + wide, tip + wide, tip - wide], 1).reshape(-1, 3)
        b = 4 * np.arange(len(at))[:, None]
        faces = np.concatenate([b + [0, 1, 2], b + [0, 2, 3]])
        N = np.repeat((eye - root) / np.linalg.norm(eye - root, axis=1)[:, None], 4, 0)
        return V, faces, M.lit(V, N, np.full(len(V), .7), np.ones(len(V), bool), np.zeros(len(V)), self.k), np.zeros(len(faces), bool)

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
            things = []
            for i in np.flatnonzero(self.seen(s, a.X[f])):
                if i not in fish:
                    fish[i] = self.angler(f, i, pose)
                things.append(fish[i])
            for t in self.shapes(f, eye):
                if self.seen(s, t[0][:: max(len(t[0]) // 40, 1)]).any():
                    things.append(t)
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
            row.append(np.where(inside, 1 + np.clip(3.0 - near, 0, 2.2), 0))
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


def clip(seed, start, seconds, name, width=640, fps=15, path=None):
    tape = tape_of(seed, start, seconds, fps)
    size = (width, width * 9 // 16)
    d = Drawer(tape, seed, size)
    video = F.Film(path or folder() / f"{name}.mp4", (2 * width, size[1]), fps)
    t0 = time.time()
    for f in range(len(tape.t)):
        video.add(np.ascontiguousarray(np.concatenate(d.shot(f), 1)))
        if f == 4:
            print(f"{(time.time() - t0) / 5:.2f} s a frame, {len(tape.t)} frames", flush=True)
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
    elif a[0] == "clip":
        clip(int(a[1]), float(a[2]), float(a[3]), a[4], *(int(x) for x in a[5:7]))
    elif a[0] == "film":
        from aquarium.tools.common import workspace
        out = workspace() / "review" / "deep-sea-world"
        out.mkdir(parents=True, exist_ok=True)
        clip(int(a[1]), float(a[2]), 20.0, "", 960, 30, out / "world.mp4")


if __name__ == "__main__":
    main()

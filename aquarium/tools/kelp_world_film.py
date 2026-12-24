"""The kelp forest's world as a plain grey film through both real TVs: its animals (aquarium/service/world/kelp.py, bodies that move only by
what they do to the water) among the motion stage's plants and rock (aquarium/tools/kelp_motion.py), in the same water. For judging how the
animals live and move, beside the film. Not the look.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film moments  --minutes 6                 # find when things happen, nothing drawn
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film strip    --at 95 --out STRIP.jpg     # frames of both TVs across some seconds
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film compare  --at 95 --out COMPARE.jpg   # the film's twelve frames above ours, left TV
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film film     --at 80 --out WORLD.mp4     # both TVs side by side
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film columns                              # where the drawn plants stand beside the world's rule

`--at`: the world's own second at which the pictures begin (the world runs there first without drawing; the plants are then given the same
water clock and 15 s to take it up). `--no-kelp`: the animals and the rock only (a tenth of the cost; the plants are the dear part).
A long film in pieces of one turn at the processor each: `--skip 0 --seconds 5`, `--skip 5 --seconds 5` ... with the same `--at` and seed; the
same steps are taken undrawn, so the pieces join (`ffmpeg -f concat`).
`--seed`, `--width` (pixels a TV), `--seconds`, `--fps`, `--n`, `--every`, `--screen`, `--crop l,t,r,b`.

The animals' grey skins are made here from the same outlines the bodies are cut from (kelp_body.outline): a body of oval slices along its
middle line as it bends, a flat tail fin, and the two side fins as plates where the rowing has them just now.
"""
from __future__ import annotations

import argparse
import os
import time

import numpy as np

from aquarium.service import panes as room
from aquarium.service.world import kelp as KW
from aquarium.service.world import kelp_body as KB
from aquarium.tools import kelp_motion as KM
from aquarium.tools import scene_film as F
from aquarium.tools.common import renders, workspace

RING = 8
GREY = {"blacksmith": .012, "perch": .035, "senorita": .045, "rockfish": .010, "garibaldi": .060, "gopher": .020, "shark": .022, "seal": .016}
PLANT_WARM = 15.0             # seconds the drawn plants are given to take up the world's water clock


class Skins:
    """Every animal of a world as one grey mesh."""

    def __init__(self, world):
        self.w, b = world, world.bodies
        n, g = world.n, len(KB.Coarse.GRID)
        S = KB.Coarse.GRID
        self.hh, self.hw = np.zeros((n, g)), np.zeros((n, g))
        cols = np.zeros((n, 3))
        for k, r in enumerate(world.rows):
            depth, width, tall = (np.interp(S, KB.STATIONS, a) for a in KB.outline(r["body"]))
            high = np.where(S > KB.END, depth, tall + .5 * (depth - tall))
            wide = np.where(S > KB.END, .012, width)
            who = world.who[k]
            self.hh[who], self.hw[who] = .5 * high[None] * world.L[who, None], .5 * wide[None] * world.L[who, None]
            cols[who] = GREY.get(r["name"], .03)
        self.ang = np.linspace(0, 2 * np.pi, RING, endpoint=False)
        per = g * RING + 8
        self.per, self.n, self.g = per, n, g
        i, j = np.meshgrid(np.arange(g - 1), np.arange(RING), indexing="ij")
        a, bb, c, d = i * RING + j, i * RING + (j + 1) % RING, (i + 1) * RING + j, (i + 1) * RING + (j + 1) % RING
        one = np.concatenate([np.stack([a, bb, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3),
                              g * RING + np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]])])
        self.faces = (one[None] + (np.arange(n) * per)[:, None, None]).reshape(-1, 3)
        self.P = np.zeros((n * per, 3))
        self.skin = F.Plain(self.P, self.faces, np.repeat(cols, per, 0))
        # each side fin: its piece, its length and its width (a plate: along the piece's `t`, across along its `b`)
        self.fin_piece = (np.arange(n)[:, None] * KB.PER + KB.NS + np.where(b.rows[:, None], 2, 0) + np.arange(2)[None])
        long, wide_ = np.zeros(n), np.zeros(n)
        for k, r in enumerate(world.rows):
            who, rw = world.who[k], r.get("row")
            if rw:
                long[who], wide_[who] = rw["long"] * world.L[who], rw["area"] / rw["long"] * world.L[who]
            else:
                wing = r["body"].get("wing", .006)
                long[who], wide_[who] = np.sqrt(2 * wing) * world.L[who], np.sqrt(wing / 2) * world.L[who] * 1.6
        self.fin_long, self.fin_wide = long, wide_

    def points(self):
        b = self.w.bodies
        line = b.lines()                                                           # (n, g, 3)
        right, up = b.R[:, :, 0], b.R[:, :, 1]
        ring = (line[:, :, None, :] + (np.cos(self.ang)[None, None, :, None] * self.hw[:, :, None, None]) * right[:, None, None, :]
                + (np.sin(self.ang)[None, None, :, None] * self.hh[:, :, None, None]) * up[:, None, None, :])
        P = self.P.reshape(self.n, self.per, 3)
        P[:, :self.g * RING] = ring.reshape(self.n, -1, 3)
        p = b.p
        for side in range(2):
            e = self.fin_piece[:, side]
            mid = b.X + np.einsum("bij,bj->bi", b.R, p.r[e])
            t, c = np.einsum("bij,bj->bi", b.R, p.t[e]), np.einsum("bij,bj->bi", b.R, p.b[e])
            rows = b.rows[:, None]
            # a rowing plate runs out along its arm from the root (the piece is 0.6 of the way out); a fixed fin is drawn about its middle, spanwise along `b`
            root = np.where(rows, mid - .6 * self.fin_long[:, None] * t, mid - .5 * self.fin_long[:, None] * c)
            tip = np.where(rows, root + self.fin_long[:, None] * t, mid + .5 * self.fin_long[:, None] * c)
            across = np.where(rows, c, t) * (.5 * self.fin_wide)[:, None]
            q = self.g * RING + 4 * side
            P[:, q], P[:, q + 1], P[:, q + 2], P[:, q + 3] = root - .3 * across, tip - across, tip + across, root + .3 * across
        return self.P


class Both:
    """The world and the drawn plants, stepped together on one water clock."""

    def __init__(self, seed=1, at=0.0, kelp=True, night=0.0, quiet=False):
        began = time.time()
        self.world = KW.World(None, seed, room.as_views(KM.panes()), night=night)
        self.run_to(at)
        self.skins = Skins(self.world)
        self.forest = KM.Scene() if kelp else None
        if kelp:                                                                   # the plants as the motion stage left them, on the world's clock
            f, path = self.forest.f, self.forest.kept()
            if path.exists():
                with np.load(path) as k:
                    f.x[:], f.v[:], f.nrm[:], f.att[:], self.forest.specks[:] = k["x"], k["v"], k["nrm"], k["att"], k["specks"]
                    f.shed[:] = k["shed"]
                self.forest.t = self.world.t + self.world.sea0 - PLANT_WARM
                self.forest.advance(PLANT_WARM)
            else:
                self.forest.t = self.world.t + self.world.sea0 - 70.0
                self.forest.advance(70.0)
                path.parent.mkdir(parents=True, exist_ok=True)                     # so that the next picture of these plants starts from a leaning forest
                part = path.with_name(f"{path.stem}.{os.getpid()}.part.npz")
                np.savez(part, x=f.x, v=f.v, nrm=f.nrm, att=f.att, specks=self.forest.specks, t=self.forest.t, shed=f.shed)
                part.replace(path)
        else:
            self.rock = Rock()
        if not quiet:
            print(f"the world at {self.world.t:.1f} s, {self.world.n} animals{', the plants on its clock' if kelp else ''}, in {time.time() - began:.0f} s", flush=True)

    def run_to(self, t):
        w = self.world
        while w.t < t - 1e-9:
            w.step()

    def advance(self, seconds):
        w = self.world
        self.run_to(w.t + seconds)
        if self.forest is not None:
            self.forest.advance(w.t + w.sea0 - self.forest.t, 1 / 30)

    def things(self):
        back = self.forest.things() if self.forest is not None else [(self.rock.skin, self.rock.P, np.eye(3))]
        return back + [(self.skins.skin, self.skins.points(), np.eye(3))]

    def shot(self, pane, size, edge=None):
        t = self.world.t + self.world.sea0
        g = F.picture(self.things(), pane, t, KM.background, KM.WATER, size).astype(np.float32).mean(2)
        edge = KM.rim(size, pane) if edge is None else edge
        g[edge[1]] = 235
        g[edge[0]] = 0
        return g.astype(np.uint8)

    def both(self, ps, size, edges=None, gap=16):
        a, b = (self.shot(ps[s], size, None if edges is None else edges[s]) for s in KM.SCREENS)
        return np.concatenate([a, np.full((size[1], gap), 20, np.uint8), b], 1)


class Rock:
    """The set's rock alone (the motion stage's meshes, without its plants), for the cheap pictures."""

    def __init__(self):
        K = KM.K
        far, wide = 15.0, 17.0
        y0, y1, ex0, ex1 = K.LEDGE_Y, K.LEDGE_Y + K.LEDGE_RISE * far, K.EDGE_X, K.EDGE_X - K.EDGE_RUN * far
        still = [(np.array(q, float), np.array([[0, 1, 2], [0, 2, 3]])) for q in (
            [(ex0, y0, 0), (wide, y0, 0), (wide, y1, -far), (ex1, y1, -far)], [(ex0, K.DEEP, 0), (ex0, y0, 0), (ex1, y1, -far), (ex1, K.DEEP, -far)],
            [(-wide, K.DEEP, 0), (ex0, K.DEEP, 0), (ex1, K.DEEP, -far), (-wide, K.DEEP, -far)])]
        for k, (x, d, r, sunk) in enumerate(K.BOULDERS):
            still.append(KM.ball([x, float(K.ledge_top(x, d)) + r * (1 - 2 * sunk), -d], r, 0.85, 0.10, k))
        # the plants as thin poles where the world believes their stems are (at rest), so that a picture without kelp still shows them
        geo = KW.geometry(K.SCENE)
        for c in geo["cols"]:
            ys = np.linspace(c[2], c[3], 9)
            f = (ys - c[2]) / (c[3] - c[2])
            mid = np.stack([c[0] + c[5] * np.minimum(1, 1.6 * f) ** 1.5, ys, np.full(9, c[1])], 1)
            ang = np.linspace(0, 2 * np.pi, 5, endpoint=False)
            p = (mid[:, None] + geo["stem"] * np.stack([np.cos(ang), 0 * ang, np.sin(ang)], 1)[None]).reshape(-1, 3)
            i, j = np.meshgrid(np.arange(8), np.arange(5), indexing="ij")
            a, b, cc, dd = i * 5 + j, i * 5 + (j + 1) % 5, (i + 1) * 5 + j, (i + 1) * 5 + (j + 1) % 5
            still.append((p, np.concatenate([np.stack([a, b, dd], -1), np.stack([a, dd, cc], -1)]).reshape(-1, 3)))
        faces, n = [], 0
        for p, fc in still:
            faces.append(fc + n)
            n += len(p)
        self.P = np.concatenate([p for p, _ in still])
        self.skin = F.Plain(self.P, np.concatenate(faces), np.full((n, 3), KM.GREY["rock"]))


# ---------------------------------------------------------------------------------------------------------------- what a TV sees

def seen(P, half, pane, sight):
    """Which of the points P (n, 3) are in this TV's picture: on its glass through the eye, widened by half their size, and near enough
    that the water has not taken them (`sight` metres of water)."""
    eye, ll, right, up, out, width, height, glass = F.frame(pane)
    rel = eye - P
    k = rel @ out
    hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
    x, y = hit @ right, hit @ up
    grow = half * glass / np.maximum(k, 1e-3)
    water = np.linalg.norm(rel, axis=1) * (1 - glass / np.maximum(k, 1e-3))
    return (x > -grow) & (x < width + grow) & (y > -.5 * grow) & (y < height + .5 * grow) & (k > glass) & (water < sight)


def sight(scene) -> float:
    """Metres of water through which a dark thing still counts as seen (the layout's rule)."""
    w = scene["water"]
    return float(w["sight"] * np.log(w["seen"]) / np.log(.02))


def moments(seed, minutes, at=0.0):
    """Run the world without drawing and say when things happen in each TV: for choosing what to draw."""
    both = Both(seed, at, kelp=False, quiet=True)
    w, ps = both.world, KM.panes()
    far = sight(w.scene)
    rows = []
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 30:
            continue
        b = w.bodies
        moving = np.linalg.norm(b.xi[:, :3] - b.vel, axis=1) / w.L
        line = [f"{w.t:6.1f}"]
        for s in KM.SCREENS:
            inside = seen(b.X, .5 * w.L, ps[s], far)
            who = [f"{w.names[w.kind[i]]}{'*' if moving[i] > .6 else ''}@{-b.X[i, 2]:.1f}" for i in np.flatnonzero(inside) if w.names[w.kind[i]] != "blacksmith"]
            line.append(f"{int((inside & (w.kind == 0)).sum()):2d} blacksmith " + " ".join(who))
        rows.append(" | ".join(line))
    print("\n".join(rows))
    print("urges:", [h for h in w.history if not h[1].endswith("_move")][-40:])


def columns(seed=1):
    """Where the motion stage's plants really stand (their ropes' mean place by height, now) beside where the world's rule puts each stem:
    the numbers to put in the scene's `set` leans."""
    both = Both(seed, 0.0, kelp=True)
    f, w = both.forest.f, both.world
    b = w.bodies
    b.waters(w.t + w.sea0)
    cols = w.geo["cols"]
    print("plant   x, behind    at heights 0.25 0.5 0.75 0.95 of the plant: drawn x - rule x (m) | drawn z - rule z | the lean the rule would need at the top")
    for c, (px, pd, foot, tall) in enumerate(f.plants):
        mine = [fr for fr in f.fronds if fr[2] == c]
        x = np.concatenate([f.x[a:a + n] for a, n, _ in mine])
        out, need = [], []
        for frac in (.25, .5, .75, .95):
            y = cols[c, 2] + frac * (cols[c, 3] - cols[c, 2])
            near = np.abs(x[:, 1] - y) < .25
            if not near.any():
                out.append((np.nan, np.nan))
                continue
            ax, az = KB._axis(c, y, cols, b.sway, w.geo["table"])
            out.append((x[near, 0].mean() - ax, x[near, 2].mean() - az))
            need.append((x[near, 0].mean() - (ax - cols[c, 5] * min(1.0, 1.6 * frac) ** 1.5)) / min(1.0, 1.6 * frac) ** 1.5)
        print(f"{c:3d}  {px:+6.2f} {pd:5.1f}   " + " ".join(f"{o[0]:+.2f}" for o in out) + "  |  " + " ".join(f"{o[1]:+.2f}" for o in out)
              + f"  |  {np.mean(need[1:]) if len(need) > 1 else float('nan'):+.2f} (now {cols[c, 5]:+.2f})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("moments", "strip", "compare", "film", "still", "columns"))
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--at", type=float, default=60.0)
    ap.add_argument("--minutes", type=float, default=5.0)
    ap.add_argument("--width", type=int, default=0)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--skip", type=float, default=0.0, help="film: seconds after --at to run undrawn: a long film in pieces, each with the same --at")
    ap.add_argument("--budget", type=float, default=0.0, help="film: minutes after which it ends this piece at a whole second and says where the next begins")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--every", type=float, default=1 / 3)
    ap.add_argument("--cols", type=int, default=0)
    ap.add_argument("--screen", default="")
    ap.add_argument("--crop", default="")
    ap.add_argument("--no-kelp", action="store_true")
    ap.add_argument("--night", type=float, default=0.0)
    ap.add_argument("--film", default=str(workspace() / "assets" / "kelp" / "references" / "film-lnP38P34_vw-33m20s-34m00s.mp4"))
    ap.add_argument("--film-at", type=float, default=1.3)
    a = ap.parse_args()
    began = time.time()
    if a.what == "moments":
        return moments(a.seed, a.minutes, a.at)
    if a.what == "columns":
        return columns(a.seed)
    from PIL import Image
    ps = KM.panes()
    both = Both(a.seed, a.at, kelp=not a.no_kelp, night=a.night)
    w = a.width or (960 if a.what == "film" else 480)
    size = (w, w * 9 // 16)
    edges = {s: KM.rim(size, ps[s]) for s in KM.SCREENS}
    stamp = lambda k: f"{a.at + k * a.every:6.1f} s"                               # noqa: E731
    if a.what == "still":
        out = a.out or str(renders() / "kelp_world_still.jpg")
        Image.fromarray(both.both(ps, size, edges)).save(out, quality=90)
        return print(out, f"{time.time() - began:.0f} s")
    if a.what in ("strip", "compare"):
        cells = []
        box = [float(v) for v in a.crop.split(",")] if a.crop else None
        for k in range(a.n):
            if k:
                both.advance(a.every)
            if a.what == "compare" or a.screen:
                s = a.screen or KM.SCREENS[0]
                big = size if box is None else (size[0] * 2, size[1] * 2)
                im = Image.fromarray(both.shot(ps[s], big, None if box is None else KM.rim(big, ps[s]))).convert("RGB")
                cells.append(im if box is None else KM.crop_to(im, box, size))
            else:
                cells.append(Image.fromarray(both.both(ps, size, edges)).convert("RGB"))
            print(f"   {k + 1} of {a.n}, {time.time() - began:.0f} s", flush=True)
        ours = KM.sheet_of(cells, a.cols or (4 if a.what == "compare" or a.screen else 2), stamp)
        if a.what == "compare":
            theirs = [c.resize(size, Image.LANCZOS) for c in KM.film_frames(a.film, a.film_at, a.every, a.n, 1280)]
            top = KM.sheet_of(theirs, a.cols or 4, lambda k: f"the film, {k * a.every:4.1f} s")
            sheet = Image.new("RGB", (max(top.width, ours.width), top.height + ours.height + 10), (16, 16, 16))
            sheet.paste(top, (0, 0))
            sheet.paste(ours, (0, top.height + 10))
            ours = sheet
        out = a.out or str(renders() / f"kelp_world_{a.what}.jpg")
        ours.save(out, quality=88)
        return print(out, ours.size, f"{time.time() - began:.0f} s")
    out = a.out or str(renders() / "kelp_world.mp4")
    film = F.Film(out, (2 * w + 16, size[1]), a.fps)
    first = int(round(a.skip * a.fps))
    for k in range(first + int(round(a.seconds * a.fps))):
        if k:
            both.advance(1 / a.fps)
        if k < first:
            continue
        if a.budget and k > first and k % a.fps == 0 and time.time() - began > 60 * a.budget:
            print(f"the turn is over: the next piece is --skip {k // a.fps} --seconds {a.skip + a.seconds - k // a.fps:g}")
            break
        film.add(np.repeat(both.both(ps, size, edges)[..., None], 3, 2))
        if k % a.fps == 0:
            print(f"   {k / a.fps:5.1f} s drawn, {time.time() - began:.0f} s", flush=True)
    film.close()
    print(out)


if __name__ == "__main__":
    main()

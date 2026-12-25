"""The goldfish tanks living by their own habits (aquarium/service/world/goldfish.py), kept as a take and drawn on the processor through both real TVs: real shapes
moved by the engine's own shader text from the numbers that the world sends, plain vertex colours, grey tanks. To judge how they live, not the scene's look.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_film"
    $CPU take OUT.npz [SECONDS=40] [--seed=1] [--after=20] [--night=0]        # and how they spent it
    $CPU film TAKE.npz OUT.mp4 [T0=0] [SECONDS=20] [PIXELS=960] [FPS=30]      # both TVs side by side, the left TV on the left (SCENE_FILM_SS=1 for a cheap one)
    $CPU strip TAKE.npz OUT.jpg [T0=0] [EVERY=1.5] [N=12] [PIXELS=640]        # the same as stills in a grid
    $CPU near TAKE.npz OUT.jpg FISH T0 [EVERY=.1] [N=24] [PIXELS=320]         # one fish from beside, as the film's camera has it
    $CPU real TAKE.npz OUT.mp4 LEFT|RIGHT X Y WIDE [T0] [SECONDS=15] [PIXELS=1280] [FPS=30]     # the painted fish in the real tank: a piece of that TV's picture, WIDE metres
                                                                              # across, its middle X, Y metres from the TV's (OUT.jpg: twelve stills, a second apart).
                                                                              # --still=FILE keeps the tank's own picture, three minutes' work, for the next part
    $CPU where TAKE.npz                                                       # which fish is close to the glass, and where, second by second: to choose the piece
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import goldfish as G
from aquarium.service.world import goldfish_body as GB
from aquarium.tools import goldfish_sketch as S

FPS = 60


def frame(w):
    b, tail = w.b, GB.now(w.b)
    st = b.state()
    return {"X": b.X - w.origin[w.tank] + [S.TANK["width"] / 2, 0, 0], "R": b.R.copy(), "pect": st["pect"].copy(), "pamp": st["pamp"].copy(), "k": st["k"].copy(), "x": st["x"].copy(), "mouth": w.mouth.copy(), **tail}


def take(path, seconds=40.0, seed=1, after=20.0, night=0.0):
    t0 = time.thread_time()
    w = G.World(None, seed, PN.as_views(S.panes()), night=night)
    for _ in range(int(after * 60)):
        w.step()
    w._forget()
    began, frames, do = w.t, [], []
    for _ in range(int(seconds * FPS)):
        frames.append(frame(w))
        do.append([o or "" for o in w.life.on])
        w.step()
    log = [(round(t - began, 1), int(i), what) for t, what, i in w.history]
    np.savez_compressed(path, L=w.L, tank=w.tank, look=w.cast.variant, do=np.array(do), log=json.dumps(log), **{k: np.stack([f[k] for f in frames]) for k in frames[0]})
    print(f"{seconds:.0f} s of {w.cast.n} fish, {time.thread_time() - t0:.0f} s of processor: {path}\n", "counts:", dict(w.counts), "touched per animal-minute:", w.touched())
    print("happened:", " ".join(f"{t}:{i}({'LR'[w.tank[i]]}) {what}" for t, i, what in log))


class Cast:
    def __init__(self, d, level):
        from aquarium.tools import goldfish_fish as GF
        from aquarium.tools import scene_film as F
        from aquarium.tools.assets_gltf import srgb_to_linear
        self.d, self.level, self.mover, self.fish, self.skin = d, level, GF.Mover(), {}, {}
        for look in sorted(set(d["look"].tolist())):
            f = GF.fish(int(look), 512)
            m, base = f.level[level], f.maps["base"]
            uv = np.clip((m["uv0"] * base.shape[0]).astype(int), 0, base.shape[0] - 1)
            self.fish[look] = f
            self.skin[look] = F.Plain(np.zeros((len(m["points"]), 3)), m["faces"], srgb_to_linear(base[uv[:, 1], uv[:, 0], :3].astype(float) / 255))

    def pose(self, f, i):
        d = self.d
        return {"mouth": d["mouth"][f, i], "swing": d["swing"][f, i], "trail": d["trail"][f, i], "open": d["open"][f, i], "sail": d["sail"][f, i], "wave": d["wave"][f, i], "cloth": d["cloth"][f, i], "pect": d["pect"][f, i], "pamp": d["pamp"][f, i],
                "k": np.clip(d["k"][f, i], -1, 1), "x": np.clip(d["x"][f, i], -1, 1)}

    def thing(self, f, i, view, ground):
        d = self.d
        look = int(d["look"][i])
        P, _ = self.mover.points(self.fish[look], float(d["L"][i]), self.pose(f, i), self.level)
        P = P @ d["R"][f, i].T + d["X"][f, i]
        down = P.copy()
        down[:, 1] = ground(P)
        high = float(d["X"][f, i, 1] - ground(d["X"][f, i][None])[0])
        part = self.fish[look].level[self.level]["uv1"][:, 1]
        return (self.skin[look], view.place(P), d["R"][f, i]), [(view.place(down[part == 0]), high), (view.place(down[part == 4]), high)]


def real(d, out, tank, crop, t0, seconds, px, fps, keep=None):
    from aquarium.tools import goldfish_fish as GF
    from aquarium.tools import goldfish_props as GP
    from aquarium.tools import scene_film as F
    if keep and Path(keep).exists():
        still = pickle.loads(Path(keep).read_bytes())
    else:
        still = GP.Still(S.SCREENS[tank], px, 2, 1.0, crop)
        if keep:
            Path(keep).write_bytes(pickle.dumps(still))
    still.once()
    mv, who, stills = GF.Mover(), np.flatnonzero(d["tank"] == tank), out.endswith(".jpg")
    cast = Cast.__new__(Cast)
    cast.d = d
    fish = {k: GF.fish(int(k), 1024) for k in set(d["look"][who].tolist())}
    ts = t0 + (np.arange(12) if stills else np.arange(0, seconds - 1e-6, 1 / fps))
    film, pics, began = None if stills else F.Film(out, (px, px * 9 // 16), fps), [], time.time()
    for n, t in enumerate(ts):
        f = min(round(t * FPS), len(d["X"]) - 1)
        swim = []
        for i in who:
            at = d["X"][f, i] - [S.TANK["width"] / 2, 0, 0]
            (c,), _ = still.project(at[None])
            if -.2 * px < c[0] < 1.2 * px and -.2 * px < c[1] < .8 * px:
                swim.append((fish[int(d["look"][i])], mv, at, d["R"][f, i], float(d["L"][i]), cast.pose(f, i)))
        p = still.frame(swim, 0 if px * .17 / crop[2] > 120 else 1)                # (Run 5: at 330 most fish were drawn from the coarse level, their outlines faceted)
        if stills:
            pics.append(p)
        else:
            film.add(p)
        if n % 30 == 0:
            print(f"{n} of {len(ts)}, {time.time() - began:.0f} s", flush=True)
    if stills:
        from aquarium.tools import goldfish_motion as M
        F.save(M.sheet(pics, 3), out)
    else:
        film.close()
    print("wrote", out)


def where(d):
    """Fish within 22 cm of the front glass, each second: its number, its paint, right of the TV's middle and up (cm), what it does."""
    for s in range(len(d["X"]) // FPS):
        f = s * FPS
        X = d["X"][f] - [S.TANK["width"] / 2, S.TANK["height"] / 2, 0]
        print(f"{s:3d}", "  ".join(f"{'LR'[d['tank'][i]]}{i}/{d['look'][i]} {100 * X[i, 0]:+.0f},{100 * X[i, 1]:+.0f} {d['do'][f, i]}" for i in np.flatnonzero(X[:, 2] > -.22)))


def ground(screen):
    from aquarium.service.world import goldfish_set as GS
    t = S.LAYOUT[screen]["tank"]
    return lambda P: GS.bed(t, P[:, 0] - S.TANK["width"] / 2, P[:, 2]) + .001


def both(cast, f, views, grounds):
    pics = []
    for k, v in enumerate(views):
        bodies, shadows = [], []
        for i in np.flatnonzero(cast.d["tank"] == k):
            t, s = cast.thing(f, i, v, grounds[k])
            bodies.append(t)
            shadows += s
        pics.append(v.draw(bodies, shadows, f / FPS))
    return np.concatenate(pics, 1)


def main(a):
    o = dict(x[2:].split("=", 1) for x in a if x.startswith("--") and "=" in x)
    a = [x for x in a if not x.startswith("--")]
    num = lambda i, v: float(a[i]) if len(a) > i else v      # noqa: E731
    if a[:1] == ["take"]:
        return take(a[1], num(2, 40), int(o.get("seed", 1)), float(o.get("after", 20)), float(o.get("night", 0)))
    if a[:1] == ["where"]:
        return where(dict(np.load(a[1], allow_pickle=False)))
    if a[:1] == ["real"]:
        return real(dict(np.load(a[1], allow_pickle=False)), a[2], int(a[3].upper() == "RIGHT"), (float(a[4]), float(a[5]), float(a[6])), num(7, 0), num(8, 15), int(num(9, 1280)), int(num(10, 30)), o.get("still"))
    from aquarium.tools import goldfish_motion as M
    from aquarium.tools import scene_film as F
    if a[:1] not in (["film"], ["strip"], ["near"]):
        raise SystemExit(__doc__)
    d = dict(np.load(a[1], allow_pickle=False))
    if a[0] == "near":
        i, t0, every, n, px = int(a[3]), float(a[4]), num(5, .1), int(num(6, 24)), int(num(7, 320))
        cast = Cast(d, 1)
        tank = M.Tank(S.SCREENS[int(d["tank"][i])])
        g = ground(S.SCREENS[int(d["tank"][i])])
        fs = [round((t0 + j * every) * FPS) for j in range(n)]
        mid = len(fs) // 2
        side = d["R"][fs[mid], i][:, 0]
        view = M.close_view(tank, d["X"][fs, i].mean(0), side if side[2] > 0 else -side, (px, px * 9 // 16))
        pics = []
        for f in fs:
            t, s = cast.thing(f, i, view, g)
            pics.append(M._label(view.draw([t], s, f / FPS), f"{f / FPS:.1f} {d['do'][f, i]}", 11))
        return F.save(M.sheet(pics, 8), a[2])
    t0, px = num(3, 0), int(num(5, 960) if a[0] == "film" else num(6, 640))
    size = (px, px * 9 // 16)
    cast, views, grounds = Cast(d, 1 if px > 700 else 2), [M.tv_view(s, size) for s in S.SCREENS], [ground(s) for s in S.SCREENS]
    if a[0] == "film":
        seconds, fps = num(4, 20), int(num(6, 30))
        film = F.Film(a[2], (2 * px, px * 9 // 16), fps)
        for t in np.arange(t0, t0 + seconds - 1e-6, 1 / fps):
            film.add(both(cast, round(t * FPS), views, grounds))
        film.close()
        print("wrote", a[2])
    else:
        every, n = num(4, 1.5), int(num(5, 12))
        F.save(M.sheet([M._label(both(cast, round((t0 + j * every) * FPS), views, grounds), f"{t0 + j * every:.1f} s") for j in range(n)], 2), a[2])


if __name__ == "__main__":
    main(sys.argv[1:])

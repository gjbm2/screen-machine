"""The penguins' pool filmed, plain and grey, from what the world sends: both windows, one of them, a strip of stills, or one bird followed closely.

    G=aquarium/tools/builder_cpu.sh
    $G python -m aquarium.tools.penguins_film tape OUT.npz [seconds=20] [--at=100] [--seed=1] [--fps=30]     # live, and keep what is sent
    SCENE_FILM_SS=1 $G python -m aquarium.tools.penguins_film both TAPE.npz OUT.mp4 [--width=640] [--fps=15] [--from=0] [--for=10]
    $G python -m aquarium.tools.penguins_film sheet TAPE.npz OUT.jpg [--every=1] [--from=0] [--count=12] [--tv=south-screen|north-screen|both]
    $G python -m aquarium.tools.penguins_film near TAPE.npz OUT.jpg|OUT.mp4 --bird=3 [--from=2] [--rate=8] [--count=12]     # as the film's camera would stand
    $G python -m aquarium.tools.penguins_film find TAPE.npz                                               # what happens in it, before which window

A bird is the view's own soft-skinned one (penguins_bird.py), drawn from its record alone (penguins_body.from_record), so what is wrong with the record shows. The air is drawn by the scenes' own bubble
shader (bubbles_film.Lib), each point of a trail moved to where the dome shows it. The set is the sketch's.
"""
from __future__ import annotations

import functools
import sys

import numpy as np

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.world import base
from aquarium.tools import kept
from aquarium.tools import penguins_motion as M
from aquarium.tools import penguins_sketch as K

@functools.lru_cache(4)
def bird(level=1):
    """The view's own bird, its one soft skin and its markings (a colour a point): (penguins_bird.Bird, scene_film's skin)."""
    from aquarium.tools import penguins_bird as B
    from aquarium.tools import penguins_bird_skin as K_
    from aquarium.tools import scene_film as F
    b, m = B.Bird(level), K_.maps()
    lin = lambda a: ((a[: a.shape[0] // 32 * 32].reshape(-1, 32, a.shape[1] // 32, 32, 3) / 255.0) ** 2.2).mean((1, 3))      # noqa: E731
    col = np.zeros((b.n, 3))
    for q, a in ((0, lin(m["body_a"])), (1, lin(m["limbs"]))):
        on = b.sheet == q
        h, w = a.shape[:2]
        col[on] = a[np.clip((b.uv[on, 1] * h).astype(int), 0, h - 1), np.clip((b.uv[on, 0] * w).astype(int), 0, w - 1)]
    col[b.band] = (.60, .06, .05)
    return b, F.Plain(b.P, b.faces, col * .9 + .006)


BIG = np.array(base.read("penguins")["species"][0]["length_range"]).mean() / M.LEN


class Tape:
    """Frames as they were sent: t (f,), rec (f, n), air: for each frame its trails' texels (rows, width, 4); mode, does: words from the world, for finding moments."""

    def __init__(self, t, rec, air, does):
        self.t, self.rec, self.air, self.does = t, rec, air, does
        self.b = kept.Part(rec)

    def save(self, path):
        count = np.array([len(a) for a in self.air])
        np.savez_compressed(path, t=self.t, rec=self.rec, count=count, air=np.concatenate([a for a in self.air if len(a)] or [np.zeros((0, 256, 4), np.float32)]), does=self.does)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as f:
            at = np.concatenate([[0], np.cumsum(f["count"])])
            air = f["air"]
            return cls(f["t"], f["rec"], [air[a:b] for a, b in zip(at, at[1:])], f["does"])


def record(w, seconds, fps=30) -> Tape:
    t, recs, air, does = [], [], [], []
    for k in range(int(round(seconds * fps))):
        got = shapes.split(w.message(k, w.t))
        recs.append(P.unpack_state(*got[0])[1][0][2].copy())
        rows = [a.copy() for _, _, _, a in shapes.unpack_shapes(*got[1])] if len(got) > 1 else []
        air.append(np.stack(rows) if rows else np.zeros((0, 256, 4), np.float32))
        t.append(w.t)
        d = w.doing()
        does.append([f"{d.get(i, '')}/{int(w.will.mode[i])}" for i in range(w.cast.n)])
        for _ in range(60 // fps):
            w.step()
    return Tape(np.array(t), np.stack(recs), air, np.array(does))


class Draw:
    def __init__(self, tape: Tape, width=640, air=True):
        self.tape, self.win = tape, M.Windows(width)
        self.bird, self.win.skin = bird(1)
        self.lib = None
        if air:
            from aquarium.tools import bubbles_film as BF
            self.lib, self.BF = BF.Lib(), BF
        self.bright = np.array([.80, .97, 1.0])

    def birds(self, f):
        """[(place, axes, how its points are made)] of frame f."""
        b, out = self.tape.b, []
        for i in np.flatnonzero(b.there[f]):
            shape = lambda i=i: self.bird.posed(M.sent(b.bend[f, i], b.k[f, i], b.x[f, i])) * BIG      # noqa: E731
            out.append((b.X[f, i], b.R[f, i], shape))
        return out

    def _air(self, name, f):
        """The trails over the picture, before the wall: every point moved along to where the dome shows it."""
        texels = self.tape.air[f]
        pane, g = self.win.tvs[name], self.win.glass[name]
        w, h = self.win.size

        def over(_, pic):
            if not len(texels):
                return pic
            eye = np.asarray(pane["eye"], float)
            wide = g.width
            tan = wide / 2 / eye[2]
            new = []
            for tx in texels:
                tx = tx.copy()
                at, more = tx[0::2], tx[1::2]
                on = more[:, 1] > 0
                if not on.any():
                    continue
                Q = np.stack([at[on, 1], at[on, 2], -at[on, 0]], 1).astype(float) / 100
                V, ok = g.seen(Q)
                deep = np.maximum(eye[2] - V[:, 2], .05)
                hit = eye[:2] + (V[:, :2] - eye[:2]) * (eye[2] / deep)[:, None] - g.mid[:2]          # its place on the TV, from the TV's middle
                U = np.stack([hit[:, 0] / eye[2] * deep, hit[:, 1] / eye[2] * deep, -deep], 1)
                U[~ok] = [0, 0, 5.0]
                at[on, :3] = self.BF.UE(U).astype(np.float32)
                more[np.flatnonzero(on)[~ok], 1] = 0
                new.append(tx)
            if not new:
                return pic
            new = np.stack(new)
            water = {"top": (*(1.1 * self.bright), 0), "side": tuple(K.VEIL), "deep": tuple(.8 * K.VEIL), "loss": tuple(K.LOSS)}
            water = {k: np.array(v[:4] if k == "top" else v[:3], float) for k, v in water.items()}
            view = self.lib.view((0, 0, 0), (0, 0, -1.0), (w, h), 2 * np.arctan(tan), {k: (v if k == "top" else tuple(v)) for k, v in water.items()},
                                 self.win.top + 50, near=(eye[2] + .22) * 100, t=float(self.tape.t[f]), points=new.shape[1] // 2)
            lin = (pic.astype(np.float32) / 255) ** 2.2
            lin = np.ascontiguousarray(lin, np.float32)
            self.lib.draw(view, np.ascontiguousarray(new, np.float32), lin, np.zeros((h, w), np.float32))
            return (np.clip(lin, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
        return over

    def window(self, name, f):
        return self.win.picture(name, self.birds(f), float(self.tape.t[f]), self._air(name, f) if self.lib else None)

    def both(self, f):
        return np.concatenate([self.window("south-screen", f), np.zeros((self.win.size[1], 8, 3), np.uint8), self.window("north-screen", f)], 1)


class Near:
    """One bird of a tape as the film's camera stood: a metre and a half off, following it."""

    def __init__(self, tape, i, first, side=None, size=(480, 270), field=44):
        b = tape.b
        self.tape, self.i = tape, i
        ahead = -b.R[first, i][:, 2] * [1, 0, 1]
        ahead /= max(np.linalg.norm(ahead), 1e-6)
        right = np.array([-ahead[2], 0, ahead[0]])
        side = 1.0 if side is None else side
        top = M.PS.ring_middle(K.SCENE["window"], 0.0, 1.65) + K.SCENE["set"]["level"]
        at = b.X[first, i] + right * 1.5 * side + ahead * .7
        at[1] = min(b.X[first, i, 1] - .05, top - .18)
        self.cam = M.Camera(at, size, np.radians(field), top - 1.7, top)
        self.bird, self.cam.skin = bird(0)

    def picture(self, f):
        b, who = self.tape.b, [self.i]
        who += [j for j in np.flatnonzero(b.there[f]) if j != self.i and np.linalg.norm(b.X[f, j] - b.X[f, self.i]) < 4 and np.linalg.norm(b.X[f, j] - self.cam.at) > .6]
        state = {"X": b.X[f, who], "R": b.R[f, who], "P": [self.bird.posed(M.sent(b.bend[f, i], b.k[f, i], b.x[f, i])) * BIG for i in who]}
        return self.cam.picture(state, float(self.tape.t[f]))


def label(img, text):
    return M._label(img, text)


def sheet(tape, path, every=1.0, start=0.0, count=12, tv="both", width=480, cols=None):
    d = Draw(tape, width)
    tiles = []
    for k in range(count):
        f = int(np.argmin(np.abs(tape.t - tape.t[0] - start - k * every)))
        pic = d.both(f) if tv == "both" else d.window(tv, f)
        tiles.append(label(pic, f"{tape.t[f] - tape.t[0]:.2f} s"))
    M.sheet(tiles, cols or (2 if tv == "both" else 4), path)


def film(tape, path, fps=15, start=0.0, seconds=None, width=640):
    from aquarium.tools import scene_film as F
    d, last = Draw(tape, width), tape.t[-1] - tape.t[0]
    seconds = min(seconds or last, last - start)
    out = F.Film(path, (2 * d.win.size[0] + 8, d.win.size[1]), fps)
    for k in range(int(seconds * fps)):
        out.add(d.both(int(np.argmin(np.abs(tape.t - tape.t[0] - start - k / fps)))))
    out.close()
    print(path)


def near(tape, path, i, start=0.0, rate=8.0, count=12, side=None):
    from aquarium.tools import scene_film as F
    t0 = tape.t[0]
    f0 = int(np.argmin(np.abs(tape.t - t0 - start)))
    n = Near(tape, i, f0, side)
    tiles, film_ = [], str(path).endswith(".mp4")
    out = F.Film(path, n.cam.size, int(rate)) if film_ else None
    for k in range(count):
        f = int(np.argmin(np.abs(tape.t - t0 - start - k / rate)))
        n.cam.pane(tape.b.X[f, i])
        pic = n.picture(f)
        out.add(pic) if film_ else tiles.append(label(pic, f"bird {i}  {tape.t[f] - t0:.2f} s  {tape.does[f][i]}"))
    out.close() if film_ else M.sheet(tiles, 4, path)


def find(tape):
    """What each bird does, stretch by stretch, and when it is within 3 m of a window's glass."""
    win = {n: M.PS.Glass(p, K.SCENE["window"]) for n, p in K.panes()[0].items() if n in ("south-screen", "north-screen")}
    b, t = tape.b, tape.t - tape.t[0]
    for i in range(tape.rec.shape[1]):
        if not b.there[:, i].any():
            continue
        words = tape.does[:, i]
        cut = np.flatnonzero(np.concatenate([[True], words[1:] != words[:-1]]))
        print(f"bird {i}: " + "  ".join(f"{t[k]:.1f} {words[k]}" for k in cut if words[k]))
        for name, g in win.items():
            d = np.linalg.norm(b.X[:, i] - g.gc, axis=1)
            k = int(np.argmin(np.where(b.there[:, i], d, 99)))
            if d[k] < 2.5:
                print(f"      {name}: nearest {d[k]:.2f} m at {t[k]:.1f} s")


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--"))
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "tape":
        from aquarium.service.world.penguins import World
        w = kept.world_at(World, float(o.get("at", 0)) or World(None, int(o.get("seed", 1))).t, int(o.get("seed", 1)))
        tp = record(w, float(a[2]) if len(a) > 2 else 20.0, int(o.get("fps", 30)))
        tp.save(a[1])
        find(tp)
        return
    tp = Tape.load(a[1])
    if a[0] == "both":
        film(tp, a[2], int(o.get("fps", 15)), float(o.get("from", 0)), float(o["for"]) if "for" in o else None, int(o.get("width", 640)))
    elif a[0] == "sheet":
        sheet(tp, a[2], float(o.get("every", 1)), float(o.get("from", 0)), int(o.get("count", 12)), o.get("tv", "both"), int(o.get("width", 480)))
    elif a[0] == "near":
        near(tp, a[2], int(o["bird"]), float(o.get("from", 0)), float(o.get("rate", 8)), int(o.get("count", 12)), float(o["side"]) if "side" in o else None)
    elif a[0] == "find":
        find(tp)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

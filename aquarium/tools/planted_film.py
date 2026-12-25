"""The planted tanks' world as grey pictures through both TVs: the whole cast living by its own habits (aquarium/service/world/planted.py), recorded and then
drawn with the movement stage's grey fish (planted_motion.py: the same shapes and sheets, so that the two stages can be laid side by side).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_film tape TAPE.npz 60 [--seed=1] [--after=20] [--night=0]      the poses, thirty a second, and the film's figures
    ... python -m aquarium.tools.planted_film figures TAPE.npz
    ... python -m aquarium.tools.planted_film film OUT.mp4 TAPE.npz FROM TO [--width=960] [--fps=30] [--tv=both|left|right]
    ... python -m aquarium.tools.planted_film still OUT.jpg TAPE.npz AT [--width=640] [--tv=both]
    ... python -m aquarium.tools.planted_film sheet OUT.jpg TAPE.npz [CLOSE_AT WIDE_AT]          twelve frames laid out as the film's sheet; then: compare
    ... python -m aquarium.tools.planted_film compare OUT.jpg SHEET.jpg                          the film's twelve frames above ours
    ... python -m aquarium.tools.planted_film rows OUT.jpg TAPE.npz FROM STEP N [--width=640] [--tv=right] [--across=4]      N stills, STEP seconds apart
    ... python -m aquarium.tools.planted_film clip OUT.mp4 TAPE.npz [--long=20]                  the most eventful twenty seconds of a tape, by rule

SCENE_FILM_SS=1 in front draws at single size: for films to judge by. What a tape keeps is what the bodies are, not what the wire sends of them.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import fins as FN
from aquarium.service.world import planted as WP
from aquarium.tools import planted_motion as M
from aquarium.tools import planted_sketch as S
from aquarium.tools import scene_film as F

FPS = M.FPS
MODE = {"hang": 0, "look": 0, "join": 1, "cross": 1, "follow": 1, "pick": 2, "show": 4, "yields": 6, "flee": 1, "sleep": 0}


def world(seed=1, night=0.0, scene=None):
    return WP.World(None, seed, PN.as_views(S.panes()), night=night, scene=scene)


def frame(w) -> dict:
    b, tt, life = w.b, w.tetras, w.life
    side = b.first_piece[:, None] + FN.SIDE + np.arange(2)
    return {"dX": b.X.copy(), "dR": b.R.copy(), "oar_e": b.p.b[side], "oar_c": b.p.t[side], "oar_n": b.p.n[side], "couple": b.now.couple.copy(),
            "dline": np.einsum("bij,bki->bkj", b.R, b.lines() - b.X[:, None])[:, :, 0] / b.L[:, None],
            "mode": np.array([1 if not life.hang[i] and MODE.get(o, 0) == 0 else MODE.get(o, 0) for i, o in enumerate(life.on)]),
            "asked": w.tip.copy(), "spread": w.fins_up.copy(), "dark": w.bars.copy(), "tX": tt.X.copy(), "tR": tt.R.copy(),
            "tline": np.einsum("bij,bki->bkj", tt.R, tt.lines() - tt.X[:, None])[:, :, 0] / tt.L[:, None],
            "lX": w.leaves.X.copy() if w.leaves else np.zeros((0, 3)), "lR": w.leaves.R.copy() if w.leaves else np.zeros((0, 3, 3))}


def tape(path, seconds, seed=1, after=20.0, night=0.0, scene=None):
    t0 = time.thread_time()
    w = world(seed, night, scene)
    for _ in range(int(after * 60)):
        w.step()
    w._forget()
    frames, began, t1 = [], w.t, time.thread_time()
    for k in range(int(seconds * 60)):
        if k % (60 // FPS) == 0:
            frames.append(frame(w))
        w.step()
    ms = (time.thread_time() - t1) / seconds / 60 * 1000
    out = {k: np.stack([f[k] for f in frames]).astype(np.float32) for k in frames[0]}
    log = [(round(t - began, 1), what, int(i)) for t, what, i in w.history]
    np.savez_compressed(path, seed=seed, L=w.b.L, tL=w.tetras.L, twhich=w.tetras.room, log=json.dumps(log), **out)
    print(f"{seconds:g} s of {w.cast.n} fish, {time.thread_time() - t0:.0f} s of processor, {ms:.2f} ms a tick with the taping: {path}")
    print("what happened:", " ".join(f"{t}:{i} {what}" for t, what, i in log), "\ncounts:", dict(w.counts), "\ntouches per animal-minute:", w.touched(),
          "tetras' deepest touch, mm (set, discus, each other):", (1000 * w.tetras.deepest).round(1), "kicks a minute:", w.stats()["kicks a tetra a minute"])
    figures(load(path))


def load(path) -> dict:
    d = dict(np.load(path, allow_pickle=False))
    for k, v in d.items():
        if v.dtype == np.float32:
            d[k] = v.astype(float)
    return d


def figures(tp):
    """The motion stage's figures, whose film values are in brackets; and how often the group as a whole moved."""
    M.busy(tp)
    M.stats(tp)
    if "asked" in tp:
        nose = np.degrees(np.arcsin(np.clip(-tp["dR"][:, :, 1, 2], -1, 1)))
        off, rate = nose - np.degrees(tp["asked"]), np.abs(np.diff(nose, axis=0)) * FPS
        print(f"the nose: it wishes {np.degrees(np.percentile(tp['asked'], 5)):.0f} to {np.degrees(np.percentile(tp['asked'], 95)):.0f} degrees; it is off its wish by {off.std():.1f} (one time in twenty over {np.percentile(np.abs(off), 95):.1f}); it turns {np.percentile(rate, 50):.1f} degrees a second in the middle, {np.percentile(rate, 95):.0f} one time in twenty")
    X, L = tp["dX"], tp["L"].mean()
    mid = X.mean(1)
    k = 20 * FPS
    if len(mid) > 2 * k:
        far = np.linalg.norm(mid[k:] - mid[:-k], axis=1) / L
        print(f"the whole group's middle, over 20 s: moves {np.median(far):.2f} lengths in the middle, {np.percentile(far, 90):.2f} one time in ten, {far.max():.2f} at most; its place along the tank {mid[:, 0].min() - S.panes()[M.LEFT]['mid'][0]:+.2f} to {mid[:, 0].max() - S.panes()[M.LEFT]['mid'][0]:+.2f} m from the middle")


# ---------------------------------------------------------------------------------------------------------------- the pictures

class Held:
    """A tape's frame as Shape.points asks for a discus."""

    def __init__(self, tp, k):
        self.tp, self.k, self.n, self.L = tp, k, len(tp["L"]), tp["L"]
        self.tail = np.zeros(self.n)
        self.t = k / FPS

    def fin(self, side):
        return tuple(self.tp[a][self.k][:, side] for a in ("oar_e", "oar_c", "oar_n"))

    def ripple(self, which, s):
        """The soft fins' wave: a slow one always, stronger and the way it presses when it tips the fish."""
        c = self.tp["couple"][self.k] * (1 if which == 0 else -1)
        s = np.asarray(s)[None]
        grow = np.clip((s - M.RIP_FROM) / (.86 - M.RIP_FROM), 0, 1)
        phase = .7 * self.t + .37 * np.arange(self.n) + .5 * which
        return (M.RIP_AMP * (.5 + .5 * np.abs(c))[:, None] * grow * np.sin(2 * np.pi * (phase[:, None] - s / M.RIP_WAVE)),)


class Painter(M.Painter):
    """The motion stage's, with the body's own bend, and its backdrops kept by the layout's numbers (not by the habits' in the same file)."""

    def __init__(self, tp, width=960, part=None, screens=(M.LEFT, M.RIGHT)):
        was, M.Pose, M.backdrop = (M.Pose, M.backdrop), Held, backdrop
        try:
            super().__init__(tp, width, part, screens)
        finally:
            M.Pose, M.backdrop = was

    def things(self, k, which):
        was, points = M.Pose, self.shape.points
        grid = np.linspace(0, 1, self.tp["dline"].shape[2])
        n = len(self.shape.s)
        along = np.concatenate([self.shape.s, self.shape.s, self.shape.tail_s])                # the plate and the tail fin; the oars and threads sit where it hardly bends

        def bent(body, i):
            P = points(body, i)
            P[:2 * n + len(self.shape.tail_s), 0] += np.interp(along, grid, self.tp["dline"][k, i]) * body.L[i]
            return P
        M.Pose, self.shape.points = Held, bent
        try:
            return super().things(k, which)
        finally:
            M.Pose = was
            del self.shape.points


def backdrop(screen, size, part=(0.0, 0.0, 1.0, 1.0)):
    n = S.NUMBERS
    key = hashlib.sha1(json.dumps([n["tanks"], n["eye_back"], n["eye_drop"], n["eye_strength"]], sort_keys=True).encode()).hexdigest()[:10]

    def make():
        img, what, deep = S.window(S.panes()[screen], S.TANKS[screen], size, False, part=part)
        return {"img": img, "deep": deep, "what": what}
    cut = "" if tuple(part) == (0, 0, 1, 1) else "-" + "-".join(f"{int(round(1000 * x))}" for x in part)
    return F.kept(f"planted-world-{screen}-{size[0]}{cut}-{key}", make, S.__file__, PN.__file__)


def shot(pt, k, tv):
    return pt.both(k) if tv == "both" else pt.picture(k, 0 if tv == "left" else 1)


def screens(tv):
    return {"both": (M.LEFT, M.RIGHT), "left": (M.LEFT,), "right": (M.RIGHT,)}[tv]


def film(path, tp, first, last, width=960, fps=FPS, tv="both"):
    pt = Painter(tp, width, screens=screens(tv))
    out = F.Film(path, (pt.size[0] * (2 if tv == "both" else 1), pt.size[1]), fps)
    for k in range(int(round(first * FPS)), min(int(round(last * FPS)), len(tp["dX"])), FPS // fps):
        out.add(shot(pt, k, tv))
    out.close()
    print(path)


def rows(path, tp, first, step, n, width=640, tv="right", across=4):
    from PIL import Image
    pt = Painter(tp, width, screens=screens(tv))
    cells = [M._label(Image.fromarray(shot(pt, int(round((first + j * step) * FPS)), tv)), f"{first + j * step:.1f} s") for j in range(n)]
    page = Image.new("RGB", (across * cells[0].width, -(-n // across) * cells[0].height))
    for j, c in enumerate(cells):
        page.paste(c, (j % across * c.width, j // across * c.height))
    page.save(path, quality=88)
    print(path)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if not a:
        raise SystemExit(__doc__)
    M.Painter = Painter                                                                       # its sheets, with this stage's painter
    width, tv, fps = int(o.get("width", 0)), o.get("tv"), int(o.get("fps", FPS))
    if a[0] == "tape":
        tape(a[1], float(a[2]), int(o.get("seed", 1)), float(o.get("after", 20)), float(o.get("night", 0)), o.get("scene"))
    elif a[0] == "figures":
        figures(load(a[1]))
    elif a[0] == "film":
        film(a[1], load(a[2]), float(a[3]), float(a[4]), width or 960, fps, tv or "both")
    elif a[0] == "clip":
        tp, long = load(a[2]), float(o.get("long", 20))
        at = M.clip_from(tp, long)
        print(f"filming {at:.0f} to {at + long:.0f} s")
        film(a[1], tp, at, at + long, width or 960, fps, tv or "both")
    elif a[0] == "still":
        from PIL import Image
        Image.fromarray(shot(Painter(tp := load(a[2]), width or 640, screens=screens(tv or "both")), int(round(float(a[3]) * FPS)), tv or "both")).save(a[1], quality=92)
        print(a[1])
    elif a[0] == "rows":
        rows(a[1], load(a[2]), float(a[3]), float(a[4]), int(a[5]), width or 640, tv or "right", int(o.get("across", 4)))
    elif a[0] == "sheet":
        tp = load(a[2])
        if len(a) > 4:
            M.sheet(a[1], tp, float(a[3]), float(a[4]))
        else:
            M.sheet(a[1], tp, None, None)
    elif a[0] == "compare":
        M.compare(a[1], a[2])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

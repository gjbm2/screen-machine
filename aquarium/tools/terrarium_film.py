"""The terrarium's whole world as grey films through both real TVs: every animal drawn from what the engine would be sent, and nothing else (24 Dec 2026, Run 2,
stage "world"). The still set, the water and how things under it are seen are terrarium_motion_film.py's.

    G=aquarium/tools/builder_cpu.sh
    $G python -m aquarium.tools.terrarium_film take OUT.npz [seconds=20] [--seed=1] [--after=30] [--night=0] [--fps=15] [--ask=turtle_climb,boa_look]
    $G python -m aquarium.tools.terrarium_film clip OUT.npz FILM.mp4 [--width=640] [--only=0|1] [--crop=x0,y0,x1,y1] [--from=0] [--for=20]
    $G python -m aquarium.tools.terrarium_film stills OUT.npz SHEET.jpg t,t,... [--width=640] [--only=0|1] [--crop=...] [--cols=2]
    $G python -m aquarium.tools.terrarium_film compare OUT.npz SHEET.jpg t1,..,t12 [--only=0] [--crop=...]      under the film's twelve frames
SCENE_FILM_SS=1 in front for one to judge by. `take` prints what happened, second by second.
"""
from __future__ import annotations

import functools
import json
import sys

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import terrarium as Q
from aquarium.tools import kept
from aquarium.tools import scene_film as F
from aquarium.tools import terrarium_motion as M
from aquarium.tools import terrarium_motion_film as MF
from aquarium.tools import terrarium_sketch as S

TONE = {"boa": .95, "dollar": 1.15, "tetra": 1.0, "frog": .6}


def views():
    """The two TVs as a world is given them, with this scene's eye."""
    sc = S.SCENE
    return PN.as_views({k: v for k, v in PN.panes(scale=1.0, eye_back=sc["eye_back"], eye_drop=sc["eye_drop"], strength=sc["eye_strength"]).items() if k in S.SCREENS})


def take(path, seconds=20.0, seed=1, after=30.0, night=0.0, fps=15, ask=""):
    w = kept.world_at(Q.World, after, seed, views=views(), night=night)
    if ask:                                                        # asked at once, then the tape runs
        for name in ask.split(","):
            print("asked", name, w.event(name))
    began = w.t
    tp = kept.tape(w, seconds, fps)
    tp.save(path)
    np.save(path + ".middle.npy", w.middle)
    for t, what, who in w.history:
        if t >= began:
            print(f"  {t - began:5.1f} s {what} ({who})")
    print(json.dumps(w.report())[:900])


# ---------------------------------------------------------------------------------------------------------------- shapes from the record

def _fish(row, R, X, L, phase, amp, bend, k, x, pect):
    """A fish: rings round the middle line that the record gives, its soft fins as thin sheets."""
    b = row["body"]
    o = np.array(b["outline"], float)
    s = np.linspace(0, 1, 18)
    top, low, wide, soft = (np.interp(s, o[:, 0], o[:, c]) for c in range(1, 5))
    a0, a1, a2 = b["swing"]
    env, wave, piv = a0 + a1 * s + a2 * s * s, b["wave"], b["pivot"]
    am, be = amp * b["does"].get("amp_most", 1.0), bend * b["does"].get("bend_most", 1.5)
    ph = 2 * np.pi * (phase - s / wave)
    ang = np.arctan(am * ((a1 + 2 * a2 * s) * np.sin(ph) - env * 2 * np.pi / wave * np.cos(ph))) + be * (s - piv)
    d = s[1]
    xx, zz = (np.r_[0, np.cumsum((f(ang)[1:] + f(ang)[:-1]) / 2)] * d for f in (np.sin, np.cos))
    xx += np.interp(piv, s, am * env * np.sin(ph)) - np.interp(piv, s, xx)
    zz -= np.interp(piv, s, zz)
    n = 10
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    h = np.where(np.sin(a)[None] > 0, top[:, None] + soft[:, None] / 2, low[:, None] + soft[:, None] / 2) * np.sin(a)[None]
    thick = np.where(np.abs(np.sin(a))[None] > .8, .25, 1.0) * wide[:, None] / 2 * np.cos(a)[None]
    P = np.stack([xx[:, None] + np.cos(ang)[:, None] * thick, h, zz[:, None] - np.sin(ang)[:, None] * thick], -1).reshape(-1, 3)
    faces = [M._ring_faces(i * n, (i + 1) * n, n) for i in range(len(s) - 1)]
    side = b["side"]
    for sd in (-1, 1):                                             # its two side fins, swinging
        sweep = .75 - .45 * np.sin(2 * np.pi * pect) * min(abs(k[0 if sd < 0 else 1]) + .15, 1)
        root = np.array([sd * .05, side["up"], side["at"] - piv])
        e = np.array([sd * np.cos(sweep), -.35, np.sin(sweep)]) * side["long"]
        c = np.array([0, .30, .10]) * side["long"]
        m = len(P)
        P = np.concatenate([P, [root, root + e + c, root + e - c]])
        faces.append(np.array([[m, m + 1, m + 2]]))
    return P * L @ R.T + X, np.concatenate(faces)


def _frog(R, X, L, reach, crouch):
    """A frog: a body with its nose up, two hind legs that fold or stretch, two arms."""
    parts = []
    tilt = np.radians(28 * (1 - reach))
    f, u = np.array([0, np.sin(tilt), -np.cos(tilt)]), np.array([0, np.cos(tilt), np.sin(tilt)])
    r = np.array([1.0, 0, 0])
    up = np.array([0, (.10 - .10 * crouch) * L, 0])
    parts.append(M._blob(up, np.stack([r * .21 * L, u * .19 * L, f * .42 * L], 1), 12, 8))
    parts.append(M._blob(up + f * .33 * L + u * .06 * L, np.stack([r * .17 * L, u * .12 * L, f * .18 * L], 1), 10, 6))
    for sd in (-1, 1):
        parts.append(M._blob(up + f * .38 * L + u * .15 * L + r * sd * .12 * L, np.eye(3) * .055 * L, 6, 5))
        hip = up - f * .32 * L + r * sd * .10 * L
        knee = hip + (r * sd * .30 * (1 - reach) + f * .30 * (1 - 1.9 * reach) - np.array([0, .02, 0]) * (1 - reach)) * L
        foot = hip + (r * sd * (.16 - .06 * reach) + np.array([0, -.26, .05]) * (1 - reach) - f * .85 * reach) * L
        parts.append(M._tube([hip, knee, foot, foot + (np.array([sd * .05, 0, -.20]) * (1 - reach) - f * .22 * reach) * L], np.array([.075, .06, .04, .025]) * L, 6))
        sh = up + f * .18 * L + r * sd * .15 * L
        parts.append(M._tube([sh, sh + (r * sd * .10 - np.array([0, .12, 0]) * (1 - reach) + f * .10 * reach) * L, sh + (r * sd * .12 - np.array([0, .33, .04]) * (1 - reach) + f * .30 * reach) * L],
                             np.array([.05, .04, .03]) * L, 6))
    n0 = np.cumsum([0] + [len(p) for p, _ in parts])
    return np.concatenate([p for p, _ in parts]) @ R.T + X, np.concatenate([q + n for (_, q), n in zip(parts, n0)])


@functools.lru_cache(1)
def _turtle():
    """The turtle's own mesh (what the engine draws), and each face's grey: its skin's maps, much smaller, as brightness."""
    from aquarium.tools import terrarium_turtle as TU
    from aquarium.tools import terrarium_turtle_skin as K
    m = TU.build()
    c = K.maps(256)["color"] @ np.array([.21, .72, .07])
    u = np.clip((m["uv"][m["faces"]].mean(1) * c.shape[0]).astype(int), 0, c.shape[0] - 1)
    return m, np.clip(.42 * (c[u[:, 1], u[:, 0]] / .05) ** .5, .12, 1.5)


def things(tp, cast, middle, f, room):
    """Every animal of one tank at frame f, as grey shapes in the enclosure's frame."""
    from aquarium.tools import terrarium_boa as B
    from aquarium.tools import terrarium_turtle as TU
    out, off = [], middle[room]
    t, L, tank = tp["turtle"], cast.length, cast.tank
    at = cast.slots("turtle").start
    for i in range(t.X.shape[1]):
        if tank[at + i] != room:
            continue
        Li, R = L[at + i], t.R[f, i]
        m, tone = _turtle()
        p = TU.pose(m, **TU.of_record(t.x[f, i], np.r_[t.k[f, i], t.bend[f, i]], R, Li)) * Li
        out.append((p @ R.T + t.X[f, i] - off, m["faces"], tone))
    tone = lambda pf, v: (pf[0] - off, pf[1], np.full(len(pf[1]), v))      # noqa: E731
    if tank[cast.slots("boa").start] == room:
        row = tp.rows[0][f] / 100
        P = np.column_stack([row[:, 1], row[:, 2], -row[:, 0]])
        b, m = tp["boa"], B.build()
        X, R = b.X[f, 0], b.R[f, 0]
        out.append(tone((B.pose(m, P, row[:, 3], X, R), m["faces"]), TONE["boa"]))
        if b.amp[f, 0] > .05:
            tip = X - R[:, 2] * (.006 + .035 * b.amp[f, 0]) + R[:, 1] * .012 * np.sin(2 * np.pi * b.phase[f, 0]) * b.amp[f, 0]
            out.append(tone(M._tube([X, tip], [.0016, .0010], 4), .1))
    for name in ("dollar", "tetra"):
        s, row, who = tp[name], cast.by_name[name], cast.slots(name).start
        for i in range(s.X.shape[1]):
            if tank[who + i] == room:
                out.append(tone(_fish(row, s.R[f, i], s.X[f, i], L[who + i], s.phase[f, i], s.amp[f, i], s.bend[f, i], s.k[f, i], s.x[f, i], s.pect[f, i]), TONE[name]))
    s, who = tp["frog"], cast.slots("frog").start
    for i in range(s.X.shape[1]):
        if tank[who + i] == room:
            out.append(tone(_frog(s.R[f, i], s.X[f, i], L[who + i], s.amp[f, i], max(s.bend[f, i], 0)), TONE["frog"]))
    return out


class Look:
    """Both TVs (or one, or a part of one), ready to draw any frame of a tape."""

    def __init__(self, path, width=640, only=None, crop=None, seed=1):
        self.tp, self.middle = kept.Tape.load(path), np.load(path + ".middle.npy")
        self.cast = Q.Cast(seed)
        self.scenes = [MF.Scene(s, width, MF.Ripples(3 + k), crop, animals=False) for k, s in enumerate(MF.ROOMS) if only is None or k == only]
        self.fps = 1 / float(np.median(np.diff(self.tp.t)))

    def frame(self, f):
        t = float(self.tp.t[f] - self.tp.t[0])
        pics = []
        for s in self.scenes:
            row = self.tp.rows[1 + s.room][f]
            s.ripples.rings = [(t - z / 10, y / 100 - self.middle[s.room][0], x / 100 + self.middle[s.room][2], 1.6 * w / 100) for x, y, z, w in row if w > 0]
            pics.append(s.picture(things(self.tp, self.cast, self.middle, f, s.room), t))
        return np.concatenate(pics, 1)


def clip(path, out, width=640, only=None, crop=None, first=0.0, seconds=99.0):
    look = Look(path, width, only, crop)
    a, b = int(first * look.fps), min(int(round((first + seconds) * look.fps)), len(look.tp.t))
    film = None
    for f in range(a, b):
        pic = np.repeat(look.frame(f)[..., None], 3, 2)
        film = film or F.Film(out, (pic.shape[1], pic.shape[0]), look.fps)
        film.add(pic)
    film.close()
    print("wrote", out, pic.shape, b - a, "frames")


def stills(path, out, times, width=640, only=None, crop=None, cols=2):
    from PIL import Image, ImageDraw
    look = Look(path, width, only, crop)
    pics = []
    for t in times:
        im = Image.fromarray(look.frame(min(int(round(t * look.fps)), len(look.tp.t) - 1))).convert("RGB")
        ImageDraw.Draw(im).text((5, 3), f"{t:.2f} s", fill=(255, 230, 120))
        pics.append(im)
    w, h = pics[0].size
    sheet = Image.new("RGB", (cols * (w + 3), -(-len(pics) // cols) * (h + 3)))
    for k, im in enumerate(pics):
        sheet.paste(im, ((k % cols) * (w + 3), (k // cols) * (h + 3)))
    sheet.save(out, quality=88)
    print("wrote", out, sheet.size)
    return pics


def compare(path, out, times, only=0, crop=None, width=640):
    """The film's twelve frames above ours."""
    from PIL import Image, ImageDraw
    look = Look(path, width, only, crop)
    mine = [Image.fromarray(look.frame(min(int(round(t * look.fps)), len(look.tp.t) - 1))).convert("RGB") for t in times]
    theirs = MF.film_frames(MF.FILM_12, 480)
    cw = 480
    mine = [im.resize((cw, round(cw * im.height / im.width)), Image.LANCZOS) for im in mine]
    hf, ho = theirs[0].height, mine[0].height
    page = Image.new("RGB", (4 * (cw + 4), 3 * (hf + 4) + 3 * (ho + 4) + 30), (15, 15, 15))
    dr = ImageDraw.Draw(page)
    for k, (im, t) in enumerate(zip(theirs, MF.FILM_12)):
        page.paste(im, ((k % 4) * (cw + 4), (k // 4) * (hf + 4))), dr.text(((k % 4) * (cw + 4) + 5, (k // 4) * (hf + 4) + 3), f"film {t} s", fill=(255, 255, 0))
    y = 3 * (hf + 4) + 26
    dr.text((5, y - 18), "the film above; the world through the TV below", fill=(255, 255, 255))
    for k, (im, t) in enumerate(zip(mine, times)):
        page.paste(im, ((k % 4) * (cw + 4), y + (k // 4) * (ho + 4))), dr.text(((k % 4) * (cw + 4) + 5, y + (k // 4) * (ho + 4) + 3), f"ours {t} s", fill=(255, 255, 0))
    page.save(out, quality=88)
    print("wrote", out, page.size)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--"))
    draw = {"width": int(o.get("width", 640)), "only": int(o["only"]) if "only" in o else None, "crop": [float(x) for x in o["crop"].split(",")] if "crop" in o else None}
    if len(a) >= 2 and a[0] == "take":
        take(a[1], float(a[2]) if len(a) > 2 else 20.0, int(o.get("seed", 1)), float(o.get("after", 30)), float(o.get("night", 0)), int(o.get("fps", 15)), o.get("ask", ""))
    elif len(a) >= 3 and a[0] == "clip":
        clip(a[1], a[2], **draw, first=float(o.get("from", 0)), seconds=float(o.get("for", 99)))
    elif len(a) >= 4 and a[0] == "stills":
        stills(a[1], a[2], [float(x) for x in a[3].split(",")], **draw, cols=int(o.get("cols", 2)))
    elif len(a) >= 4 and a[0] == "compare":
        compare(a[1], a[2], [float(x) for x in a[3].split(",")], draw["only"] or 0, draw["crop"], draw["width"])
    else:
        raise SystemExit(__doc__)

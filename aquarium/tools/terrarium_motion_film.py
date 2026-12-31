"""The terrarium's grey clip: terrarium_motion's turtles drawn into the grey layout (terrarium_sketch) through both real TVs (24 Dec 2026).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion_film back 320          # the still layout, kept (slow: once a size)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion_film stills TRACE.npz OUT.jpg [width] [t,t,t] [screen,x0,y0,x1,y1]   # a few moments
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion_film clip TRACE.npz OUT.mp4 [first] [seconds] [width] [every] [both|0|1] [x0,y0,x1,y1]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion_film sheet TRACE.npz OUT.jpg t,t,...(12) [screen] [x0,y0,x1,y1]   # ours under the film's
TRACE.npz is terrarium_motion's (`python -m aquarium.tools.terrarium_motion trace TRACE.npz 60 clip`).

The layout is still, so it is drawn once a size by the sketch tool's rays and kept (~/.cache/sm-aquarium-film), with each pixel's depth and
kind. A frame is then only the turtles: scene_film's rasteriser (`cover`) for each of four ways a turtle is seen, laid into the still picture:
  1. above the water, straight through the air;
  2. below the water, through the glass: the sight line bends at the glass (1.33), solved for each point, so the part under water sits where
     it will look and a turtle half out shows the break at the line;
  3. below the water, from above through the surface (weak: from this low eye the surface is mostly mirror);
  4. its mirror image in the surface.
The glass is the TV's own face (owner, 24 Dec): nothing stands in front of it.
The surface itself moves: a few trains of fine ripples all the time, and rings from wherever a turtle breaks the surface (terrarium_motion
gives the breaks; the rings travel at the speed of ripples of their length). It bends the mirror; it is drawn as a shift of the still mirror.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

from aquarium.service.world import terrarium_set as T
from aquarium.tools import scene_film as F
from aquarium.tools import terrarium_sketch as S

BACK = "4"                                            # raise to throw the kept layouts away
SET = hashlib.sha1(json.dumps([S.SCENE["tanks"], S.SCENE["water_share"], S.SCENE["eye_back"], S.SCENE["eye_drop"]]).encode()).hexdigest()[:8]      # of the numbers that shape the still picture
ROOMS = {"south-screen": S.SOUTH, "north-screen": S.NORTH}
SS = int(os.environ.get("SCENE_FILM_SS", "2"))        # drawn this many times finer than kept; 1 for a film to judge by


def waterline(pane):
    return -pane["height"] / 2 + S.WATER_SHARE * pane["height"]


def still_animals(e, wl):
    """The animals that do not move in twenty seconds, as the sketch's solids: the boa's coil, the frogs."""
    at = lambda u, h, d: S.place(e, wl, u, h, d)                        # noqa: E731
    if e is S.SOUTH:
        return S._coil(at(-0.36, 0.36 + 0.036, 0.845), (1.34, -0.03, 0.50), 0.14, 0.032)
    return [S._ell(at(0.98, 0.19, 0.70), (0.022, 0.016, 0.018), S.ANIMAL), S._ell(at(0.72, 0.245, 0.36), (0.022, 0.016, 0.018), S.ANIMAL)]


def back(screen, width=960, animals=True):
    """The still layout through one TV: the picture (linear grey) and what `terrarium_sketch.window` keeps of each pixel. `animals`: with the boa and the frogs
    lying still in it (the turtles' own films; the world's film draws them as they live)."""
    pane = S.panes()[screen]
    e = ROOMS[screen]

    def make():
        keep = {}
        img, _ = S.window(e, pane, (width, width * 9 // 16), False, keep, still_animals(e, waterline(pane)) if animals else ())
        keep.pop("waterline")
        return dict(keep, img=img)
    return F.kept(f"terrarium-back{BACK}{'' if animals else 'e'}-{SET}-{screen}-{width}", make, S.__file__, T.__file__), pane, e



# ---------------------------------------------------------------------------------------------------------------- where a point is seen

def _snell(near, far, across):
    """A sight line from air into water through a flat face: `near` the eye's distance from the face, `far` the point's beyond it, `across`
    their distance along the face. -> how far along the face the line crosses it, from the eye's foot."""
    lo, hi = np.zeros_like(across), across.copy()
    for _ in range(26):
        x = (lo + hi) / 2
        f = x / np.sqrt(x * x + near * near) - S.N_WATER * (across - x) / np.sqrt((across - x) ** 2 + far * far + 1e-12)
        lo, hi = np.where(f < 0, x, lo), np.where(f < 0, hi, x)
    return (lo + hi) / 2


def seen(P, pane, size, how, wl):
    """Where points (m, 3) of an enclosure show in the picture (pixels of `size`), and how far off they are (metres from the eye's plane).
    `how`: "air" straight; "glass" bent at the glass (for what is under water, seen side-on); "surface" bent at the water's top (for what is
    under water, seen from above); "mirror" its image in the water's top."""
    eye, w, h = pane["eye"], pane["width"], pane["height"]
    P = np.asarray(P, float)
    if how == "mirror":
        P = P * (1, -1, 1) + (0, 2 * wl, 0)
    if how == "glass":
        lat = P[:, :2] - eye[:2]
        D = np.maximum(np.linalg.norm(lat, axis=1), 1e-9)
        x = _snell(eye[2], np.maximum(-P[:, 2], 1e-4), D)
        G = np.concatenate([eye[:2] + lat * (x / D)[:, None], np.zeros((len(P), 1))], 1)
    elif how == "surface":
        flat = P[:, [0, 2]] - eye[[0, 2]]
        D = np.maximum(np.linalg.norm(flat, axis=1), 1e-9)
        x = _snell(eye[1] - wl, np.maximum(wl - P[:, 1], 1e-4), D)
        at = eye[[0, 2]] + flat * (x / D)[:, None]
        G = np.stack([at[:, 0], np.full(len(P), wl), at[:, 1]], 1)
        G = np.where((P[:, 1] < wl)[:, None], G, P)
    else:
        G = P
    k = (eye[2] - S.RETURN) / np.maximum(eye[2] - G[:, 2], 1e-3)
    hit = eye + (G - eye) * k[:, None]
    scr = np.stack([(hit[:, 0] / w + .5) * size[0], (.5 - hit[:, 1] / h) * size[1]], 1)
    return scr, eye[2] - P[:, 2]


# ---------------------------------------------------------------------------------------------------------------- the water's top

class Ripples:
    """The pool's surface as slopes: a few trains of fine ripples that never stop (a pump, a drip, air moving), and a ring from every place a
    turtle breaks the surface, travelling out at the speed of ripples of its length and dying in a few seconds."""

    def __init__(self, seed=3):
        rng = np.random.default_rng(seed)
        self.trains = []
        for lam, amp in ((.085, 1.0), (.055, .8), (.036, .6), (.12, .7), (.024, .35)):
            k = 2 * np.pi / lam
            a = rng.uniform(0, 2 * np.pi)
            self.trains.append((k * np.cos(a), k * np.sin(a), np.sqrt(9.81 * k + 7.3e-5 * k ** 3), rng.uniform(0, 6.28), amp))
        self.rings = []                                   # (start, u, d, strength)

    def add(self, t, u, d, strength):
        self.rings.append((t, u, d, strength))

    def slope(self, u, d, t):
        s = np.zeros_like(u)
        for ku, kd, om, ph, amp in self.trains:
            s += amp * np.sin(ku * u + kd * d - om * t + ph)
        s *= .5
        k, c = 2 * np.pi / .045, .25
        for t0, ru, rd, strength in self.rings:
            age = t - t0
            if age <= 0 or age > 5:
                continue
            r = np.hypot(u - ru, d - rd)
            width = .025 + .22 * c * age
            s += strength * 3.0 * np.exp(-age / 1.6) * np.exp(-((r - c * age) / width) ** 2) * np.sin(k * (r - c * age)) / np.sqrt(1 + r / .08)
        return s

    def breaks(self, d, room):
        """Rings from a trace (terrarium_motion.trace): wherever a piece of a turtle of this room moves at the waterline."""
        from aquarium.tools import terrarium_motion as M
        fps, wl = int(d["fps"]), float(d["wl"])
        P = d["P"][:, :, :M.CON]                                           # frames, turtles, pieces
        last = np.full(P.shape[1:3], -9.0)
        for f in range(1, len(P)):
            v = np.linalg.norm(P[f] - P[f - 1], axis=-1) * fps
            for i in np.flatnonzero(d["room"] == room):
                size = np.where(np.arange(M.CON) < M.N_STA, .07, .03) * d["L"][i] / .36
                at = (np.abs(P[f, i, :, 1] - wl) < size) & (v[i] > .025) & (f / fps - last[i] > .22)
                for j in np.flatnonzero(at):
                    self.add(f / fps, P[f, i, j, 0], -P[f, i, j, 2], float(min(v[i, j] / .12, 2.0) * size[j] / .05))
                    last[i, j] = f / fps


# ---------------------------------------------------------------------------------------------------------------- a frame

ALBEDO = 1.25                                         # the turtles' grey at tone 1 (terrarium_motion gives each part its own: shell darkest, belly palest)


class Scene:
    """One TV's still layout and how to lay moving turtles into it."""

    def __init__(self, screen, width=960, ripples=None, crop=None, animals=True):
        """`crop` (x0, y0, x1, y1, shares of the TV's picture): only that part is drawn, at the size it has in a picture `width` wide."""
        self.screen, self.width = screen, width
        self.b, self.pane, self.e = back(screen, width, animals)
        self.full = (width, width * 9 // 16)
        x0, y0, x1, y1 = (0, 0, *self.full) if crop is None else (2 * int(round(c * n / 2)) for c, n in zip(crop, self.full * 2))
        self.at, self.size = (x0, y0), (x1 - x0, y1 - y0)
        self.b = {k: v[y0:y1, x0:x1] if getattr(v, "shape", ())[:2] == (self.full[1], self.full[0]) else v for k, v in self.b.items()}
        self.wl = waterline(self.pane)
        self.room = list(ROOMS).index(screen)
        b = self.b
        self.surface = np.flatnonzero((b["kind"] == S.SURFACE).ravel())
        self.rows, self.cols = np.unravel_index(self.surface, b["kind"].shape)
        self.ripples = ripples or Ripples()
        self.up = lambda a: np.repeat(np.repeat(a, SS, 0), SS, 1)      # noqa: E731
        self.big = tuple(self.up(b[k]) for k in ("kind", "under", "depth"))

    def water(self, t):
        """The still picture with the surface as it is now: the mirror image shifted by the slope of the water there, and a glint."""
        b = self.b
        img = b["img"].copy()
        if not len(self.surface):
            return img, b["seen"]
        H = img.shape[0]
        sl = self.ripples.slope(b["su"].ravel()[self.surface], b["sd"].ravel()[self.surface], t)
        shift = np.rint(sl * 2.6 * self.width / 960).astype(int)
        r2 = np.clip(self.rows + shift, 0, H - 1)
        ok = b["kind"][r2, self.cols] == S.SURFACE
        r2 = np.where(ok, r2, self.rows)
        seen2 = b["seen"].copy()
        seen2[self.rows, self.cols] = b["seen"][r2, self.cols] * (1 + .10 * sl)
        m = b["mirror"][self.rows, self.cols]
        img[self.rows, self.cols] = m * seen2[self.rows, self.cols] + (1 - m) * b["down"][self.rows, self.cols]
        return img, seen2

    def light(self, P, N, wet):
        """The sketch's own light on a grey animal: its two lamps and a little from everywhere (no shadows)."""
        out = .20 * (.65 + .35 * N[:, 1])
        for (u, y, dd), power in self.e["lamps"]:
            to = np.array([u, y - .03, -dd]) - P
            dist = np.linalg.norm(to, axis=1)
            out += power * np.clip((N * to).sum(1) / dist, 0, 1) * .45 / (.25 + dist * dist)
        return ALBEDO * out * np.where(wet, .62, 1.0)

    def picture(self, things, t):
        """things: [(points in this enclosure (m, 3), faces, each face's grey)]. -> the picture as h x w bytes (grey)."""
        b, (w, h), wl = self.b, self.size, self.wl
        img, seen2 = self.water(t)
        if things:
            P, tone = np.concatenate([p for p, _, _ in things]), np.concatenate([t_ for _, _, t_ in things])
            n0 = np.cumsum([0] + [len(p) for p, _, _ in things])
            Fc = np.ascontiguousarray(np.concatenate([f + n for (_, f, _), n in zip(things, n0)]), np.int64)
            N = F.normals(np.ascontiguousarray(P), Fc)
            big = self.up(img)
            kind, under, depth = self.big
            eye = self.pane["eye"]
            for how in ("surface", "mirror", "glass", "air"):
                scr, dep = seen(P, self.pane, (self.full[0] * SS, self.full[1] * SS), how, wl)
                scr = scr - np.array(self.at) * SS
                zb, ids, bary = np.zeros((h * SS, w * SS)), np.full((h * SS, w * SS), -1), np.empty((h * SS, w * SS, 2))
                F.cover(np.ascontiguousarray(scr), np.ascontiguousarray(dep), Fc, 0, zb, ids, bary)
                yy, xx = np.nonzero(ids >= 0)
                if not len(yy):
                    continue
                f = Fc[ids[yy, xx]]
                u, v = bary[yy, xx, 0], bary[yy, xx, 1]
                q = 1 - u - v
                at = P[f[:, 0]] * u[:, None] + P[f[:, 1]] * v[:, None] + P[f[:, 2]] * q[:, None]
                nn = N[f[:, 0]] * u[:, None] + N[f[:, 1]] * v[:, None] + N[f[:, 2]] * q[:, None]
                nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
                view = (eye * (1, -1, 1) + (0, 2 * wl, 0) if how == "mirror" else eye) - at          # whatever the faces' winding: the side that is seen is lit
                nn = np.where(((nn * view).sum(1) < 0)[:, None], -nn, nn)
                wet = at[:, 1] < wl
                col = self.light(at, nn, wet) * tone[ids[yy, xx]]
                far = -at[:, 2]
                k, un, bd = kind[yy, xx], under[yy, xx], depth[yy, xx]
                if how == "air":
                    ok = ~wet & ~un & (k != S.RIM) & (k != S.SECTION) & (far < bd + .004)
                    new = col
                elif how == "glass":
                    ok = wet & un & (k != S.SECTION) & (far < bd + .004)
                    keep = np.exp(-S.MURK * far * 1.06)
                    new = col * keep + S.VEIL * (1 - keep)
                else:
                    sy, sx = yy // SS, xx // SS
                    m = b["mirror"][sy, sx]
                    if how == "mirror":
                        ok = ~wet & (k == S.SURFACE)
                        new = big[yy, xx] + m * (col * .9 - seen2[sy, sx])
                    else:
                        ok = wet & (k == S.SURFACE)
                        keep = np.exp(-S.MURK * (wl - at[:, 1]) * 1.4)
                        new = big[yy, xx] + (1 - m) * (col * keep + S.VEIL * (1 - keep) - b["down"][sy, sx])
                big[yy[ok], xx[ok]] = new[ok]
            img = big.reshape(h, SS, w, SS).mean((1, 3))
        return (255 * np.clip(img, 0, 1) ** (1 / 2.2)).astype(np.uint8)


def things_at(d, f, room):
    """The turtles of one enclosure at frame f of a trace, as grey shapes in the enclosure's frame."""
    from aquarium.tools import terrarium_motion as M
    out = []
    for i in np.flatnonzero(d["room"] == room):
        p, faces, tone = M.mesh(float(d["L"][i]), d["foot"][f, i], d["az"][f, i], d["spread"][f, i], float(d["out"][f, i]), d["look"][f, i], d["R"][f, i][1])
        out.append((p @ d["R"][f, i].T + d["X"][f, i], faces, tone))
    return out


def scenes(d, width, only=None, crop=None):
    out = []
    for room, screen in enumerate(ROOMS):
        if only is not None and room != only:
            continue
        r = Ripples(3 + room)
        r.breaks(d, room)
        out.append(Scene(screen, width, r, crop))
    return out


def both(sc, d, f):
    """Both TVs at frame f, the left TV on the left."""
    fps = int(d["fps"])
    return np.concatenate([s.picture(things_at(d, f, s.room), f / fps) for s in sc], 1)


def clip(trace, out, first=0.0, seconds=20.0, width=960, every=1, screen=None, crop=None):
    """A film of the trace: both TVs side by side, or one (`screen` 0 left, 1 right), or a part of one (`crop` x0, y0, x1, y1, shares of its
    picture, `width` is then the whole TV's). `every`: one state in so many (the trace keeps 30 a second)."""
    d = dict(np.load(trace))
    sc = scenes(d, width) if screen is None else scenes(d, width, screen, crop)
    fps = int(d["fps"])
    size = (sum(s.size[0] for s in sc), sc[0].size[1])
    film = F.Film(out, size, fps / every)
    for f in range(int(round(first * fps)), min(int(round((first + seconds) * fps)), len(d["X"])), every):
        film.add(np.repeat(np.concatenate([s.picture(things_at(d, f, s.room), f / fps) for s in sc], 1)[..., None], 3, 2))
    film.close()
    print("wrote", out, size)


def stills(trace, out, width=320, times=(0.0,), crop=None):
    """A few moments, one above the other (both TVs each), to look at before any film. `crop`: (screen index, x0, y0, x1, y1) as shares."""
    from PIL import Image, ImageDraw
    d = dict(np.load(trace))
    sc = scenes(d, width, int(crop[0]) if crop else None)
    fps = int(d["fps"])
    rows = []
    for t in times:
        f = min(int(round(t * fps)), len(d["X"]) - 1)
        if crop:
            s = sc[0]
            pic = s.picture(things_at(d, f, s.room), f / fps)
            hh, ww = pic.shape
            pic = pic[int(crop[2] * hh):int(crop[4] * hh), int(crop[1] * ww):int(crop[3] * ww)]
        else:
            pic = both(sc, d, f)
        im = Image.fromarray(pic).convert("RGB")
        ImageDraw.Draw(im).text((5, 3), f"{t:.1f} s", fill=(255, 230, 120))
        rows.append(im)
    cols = 1 if not crop else min(len(rows), 4)
    n = -(-len(rows) // cols)
    sheet = Image.new("RGB", (cols * rows[0].width, n * rows[0].height))
    for k, im in enumerate(rows):
        sheet.paste(im, ((k % cols) * im.width, (k // cols) * im.height))
    sheet.save(out, quality=90)
    print("wrote", out, sheet.size)


FILM = "lake-haul-out-2AKQH7Fr4wk.mp4"
FILM_12 = (28, 30, 32, 34, 36, 38, 40, 186, 206, 210, 214, 220)       # the view's twelve frames: one climbs out; a big one hangs, then heaves up


def film_frames(times, width=640):
    """Frames of the view's film (the workspace's references; never the repo) at `times` seconds."""
    import subprocess
    from PIL import Image
    from aquarium.tools.common import workspace
    ref = workspace() / "assets" / "terrarium" / "references"
    out = []
    for t in times:
        f = ref / "motion" / f"film-{t:07.2f}.jpg"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{t:.3f}", "-i", str(ref / "film" / FILM), "-frames:v", "1", "-q:v", "2", "-y", str(f)], check=True)
        im = Image.open(f).convert("RGB")
        out.append(im.resize((width, round(width * im.height / im.width)), Image.LANCZOS))
    return out


FILM_CROP = (.40, 0.0, 1.0, .60)                      # the part of the film's picture the climbers are in: its turtles then stand about as big as ours


def sheet(trace, out, ours, film=FILM_12, screen=0, width=640, cols=4, crop=None, title=""):
    """The film's frames above ours at the same spacing in time: `film` and `ours` are seconds, one of ours for each of the film's.
    `trace`: one trace, or two ("a.npz+b.npz": the film's first seven moments are one climb, its last five another; ours likewise).
    `crop` (x0, y0, x1, y1, shares of our TV's picture) frames ours as the film is framed."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    names = trace.split("+")
    ds = [dict(np.load(n)) for n in names]
    render = width if crop is None else 640 if SS == 1 else min(int(round(width / (crop[2] - crop[0]) / 32)) * 32, 1600)
    scs = [scenes(d, render, screen, crop)[0] for d in ds]
    mine = []
    for k, t in enumerate(ours):
        w = 1 if len(ds) > 1 and k >= 7 else 0
        d, sc, fps = ds[w], scs[w], int(ds[w]["fps"])
        f = max(0, min(int(round(t * fps)), len(d["X"]) - 1))
        pic = sc.picture(things_at(d, f, sc.room), f / fps)
        im = Image.fromarray(pic).convert("RGB")
        mine.append(im.resize((width, round(width * im.height / im.width)), Image.LANCZOS))
    theirs = []
    for im in film_frames(film, 640):
        w, h = im.size
        im = im.crop((int(FILM_CROP[0] * w), int(FILM_CROP[1] * h), int(FILM_CROP[2] * w), int(FILM_CROP[3] * h)))
        theirs.append(im.resize((width, round(width * im.height / im.width)), Image.LANCZOS))
    stamp = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"      # noqa: E731
    lab, pad, head = 30, 4, 40
    rows = -(-len(film) // cols)
    hf, ho = theirs[0].height, mine[0].height
    page = Image.new("RGB", (cols * (width + pad) + pad, 2 * head + rows * (hf + ho + 2 * lab + 2 * pad)), (14, 14, 14))
    dr = ImageDraw.Draw(page)
    dr.text((8, 6), title or "The film (above) and ours through the TV (below), moment for moment; the times are under each", fill=(240, 240, 240), font=font)
    y = head
    for name, frames, times, hh in (("film", theirs, film, hf), ("ours", mine, ours, ho)):
        for k, (im, t) in enumerate(zip(frames, times)):
            x, yy = pad + (k % cols) * (width + pad), y + (k // cols) * (hh + lab + pad)
            page.paste(im, (x, yy))
            dr.text((x + 4, yy + hh + 2), f"{name} {stamp(t)}", fill=(255, 225, 130) if name == "ours" else (200, 220, 255), font=font)
        y += rows * (hh + lab + pad) + head // 2
    page.save(out, quality=88)
    print("wrote", out, page.size)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "back":
        import time
        for s in ROOMS:
            t0 = time.time()
            b, pane, e = back(s, int(a[1]) if len(a) > 1 else 960)
            print(s, b["img"].shape, "%.0f s" % (time.time() - t0), flush=True)
    elif len(a) >= 3 and a[0] == "clip":
        num = lambda k, v: float(a[k]) if len(a) > k else v      # noqa: E731
        clip(a[1], a[2], num(3, 0.0), num(4, 20.0), int(num(5, 960)), int(num(6, 1)), int(a[7]) if len(a) > 7 and a[7] != "both" else None,
             [float(x) for x in a[8].split(",")] if len(a) > 8 else None)
    elif len(a) >= 3 and a[0] == "stills":
        stills(a[1], a[2], int(a[3]) if len(a) > 3 else 320, [float(x) for x in a[4].split(",")] if len(a) > 4 else (0.0,),
               [float(x) for x in a[5].split(",")] if len(a) > 5 else None)
    elif len(a) >= 4 and a[0] == "sheet":
        sheet(a[1], a[2], [float(x) for x in a[3].split(",")], screen=int(a[4]) if len(a) > 4 else 0,
              crop=[float(x) for x in a[5].split(",")] if len(a) > 5 else None)
    else:
        raise SystemExit(__doc__)

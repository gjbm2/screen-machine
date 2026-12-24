"""The cichlid tanks' grey pictures: a take of cichlid_motion drawn through the real TVs (24 Dec 2026, Run 2, stage "motion").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw sheet TAKE.npz OUT.jpg --fish 0 --at 12.0 [--n 12] [--step 0.3333] [--wide 0.5]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw still TAKE.npz OUT.jpg --at 12.0
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw clip TAKE.npz OUT.mp4 --at 5.0 [--seconds 20]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw film FILM.mp4 OUT.jpg --at 14.0 [--n 12] [--step 0.3333]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_draw compare FILM_SHEET.jpg OUR_SHEET.jpg OUT.jpg

Grey only: a plain shape that is good enough to read the motion (outline from the photographs, the tail fan, the back and anal fins and the
two side fins separate and lighter). The tank is cichlid_sketch's (box, sand, lamp, surface) as the background; the stones are drawn again
here as solids, so a fish that goes behind one is hidden by it. The panes are aquarium/service/panes.py's; the drawing is
aquarium/tools/scene_film.py's. Under water everything is drawn 1.36 times shallower than it is, as the sketch does.

`sheet` is for judging beside the film: a still camera's view of half a metre of the tank round one fish, frames a third of a second apart,
laid out as the film's sheet is. `clip` is both TVs whole, at life size, side by side.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PANES
from aquarium.tools import cichlid_motion as M
from aquarium.tools import cichlid_sketch as S
from aquarium.tools import scene_film as F

K = S.K
EYE_BACK, EYE_DROP = S.EYE_BACK, S.EYE_DROP      # this view's eye, written once in cichlid_sketch
WATER_GREY = .10                                # the tank's back as the sketch's grey: dark, so that a pale fish reads against it
BODY, FIN, EYE, STONE = .60, .88, .02, .20      # greys, linear: pale fish, their fins paler, darker stone
LOSS = .55 * K                                  # the sketch's haze (0.55 a true metre), per drawn metre
GREY = F.Water(np.ones(3), np.full(3, .10), np.full(3, LOSS))


def _linear(shade):
    """cichlid_sketch's greys (shown with a 1/1.6 curve) as linear light for scene_film."""
    d = np.clip(shade, 0, 1) ** (1 / 1.6)
    return np.where(d <= .04045, d / 12.92, ((d + .055) / 1.055) ** 2.4)


# ------------------------------------------------------------------------------------------------ the fish's grey shape
def fish_mesh():
    """In lengths. Points that ride the spine: (across, above the middle line, along 0..1); the side fins' own outline: (along the fin, across it).
    Faces and colours for the whole fish: the spine's points first, then the left fin, then the right."""
    ring = 14
    along = np.array([0, .012, .03, .055, .08, .115, .15, .185, .22, .26, .30, .35, .40, .45, .50, .55, .60, .65, .70, .74, .78])
    top, low, wide, _, _ = M.outline(along)
    u = np.linspace(0, 2 * np.pi, ring, endpoint=False)
    P, Fc, C = [], [], []
    for i, s in enumerate(along):
        y = np.where(np.sin(u) > 0, top[i], low[i]) * np.sin(u)
        x = wide[i] / 2 * np.cos(u) * (1 - .25 * np.sin(u) ** 2 * (np.sin(u) > 0))        # the back is narrower than the belly
        P += [(x[j], y[j], s) for j in range(ring)]
        C += [BODY] * ring
    for i in range(len(along) - 1):
        for j in range(ring):
            a, b, c, d = i * ring + j, i * ring + (j + 1) % ring, (i + 1) * ring + j, (i + 1) * ring + (j + 1) % ring
            Fc += [(a, b, d), (a, d, c)]
    P = np.array(P)
    C = np.array(C)
    P, C = list(map(tuple, P)), list(C)
    for sg in (-1, 1):                                                        # an eye each side: a small dark disc just off the skin
        base, w = len(P), float(np.interp(.115, M.AT, M.WIDE)) / 2
        P.append((sg * (w * .93 + .004), .052, .115))
        P.extend((sg * (w * .93 + .004 - .010 * abs(np.sin(q))), .052 + .017 * np.sin(q), .115 + .017 * np.cos(q)) for q in np.linspace(0, 2 * np.pi, 8, endpoint=False))
        C.extend([EYE] * 9)
        Fc.extend((base, base + 1 + q, base + 1 + (q + 1) % 8) for q in range(8))

    def sheet(rows):
        """A thin fin from rows of points (each row along the body); one layer, seen from both sides."""
        base = len(P)
        n = len(rows[0])
        for r in rows:
            P.extend(r)
            C.extend([FIN] * n)
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                a, b, c, d = base + i * n + j, base + i * n + j + 1, base + (i + 1) * n + j, base + (i + 1) * n + j + 1
                Fc.extend([(a, b, d), (a, d, c)])

    s = np.linspace(.26, .78, 15)                                             # the back fin: low, then a taller soft lobe
    t, _, _, h, _ = M.outline(s)
    sheet([[(0, t[j] - .012, s[j]) for j in range(len(s))], [(0, t[j] + h[j], s[j] + .03 * h[j] / .085) for j in range(len(s))]])
    s = np.linspace(.54, .77, 8)                                              # the anal fin
    _, l, _, _, h = M.outline(s)
    sheet([[(0, -l[j] + .012, s[j]) for j in range(len(s))], [(0, -l[j] - h[j], s[j] + .04 * h[j] / .08) for j in range(len(s))]])
    rows = []                                                                 # the tail: a fan, its end a little hollow
    for v in np.linspace(-1, 1, 7):
        end = 1.0 - .045 * (1 - v * v)
        ss = .76 + (end - .76) * np.linspace(0, 1, 6)
        t, l, _, _, _ = M.outline(np.minimum(ss, 1.0))
        rows.append([(0, v * (t[j] if v > 0 else l[j]), ss[j]) for j in range(6)])
    sheet(rows)
    for sg in (-1, 1):                                                        # the belly fins: small, trailing
        _, l, _, _, _ = M.outline([.36, .43, .50])
        base = len(P)
        P.extend([(sg * .035, -l[0] + .01, .36), (sg * .035, -l[1] + .005, .44), (sg * .05, -l[2] - .045, .50)])
        C.extend([FIN] * 3)
        Fc.append((base, base + 1, base + 2))
    spine_points = np.array(P)
    # a side fin: a leaf from its root
    l = np.array([0, .25, .5, .75, .92, 1.0]) * M.FIN_LEN
    c = np.array([.18, .55, .9, 1.0, .7, .0]) * M.FIN_CHORD / 2
    leaf = np.array([(l[i], sgn * c[i]) for i in range(6) for sgn in (-1, 1)])
    lf = []
    for i in range(5):
        a, b, cc, d = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        lf += [(a, b, d), (a, d, cc)]
    n0, nl = len(spine_points), len(leaf)
    faces = np.array(Fc + [(a + n0, b + n0, c_ + n0) for a, b, c_ in lf] + [(a + n0 + nl, b + n0 + nl, c_ + n0 + nl) for a, b, c_ in lf])
    colours = np.concatenate([np.array(C), np.full(2 * nl, FIN + .08)])
    return spine_points, leaf, faces, np.repeat(colours[:, None], 3, 1)


class Fish:
    """Every fish of a take as points in its tank's metres, at any frame."""

    def __init__(self, take):
        self.d = take
        self.L = take["metres"]
        self.n = len(self.L)
        self.body = M.Body(self.L)                                            # only for the spine's own middle line: the shape the physics used
        self.pts, self.leaf, self.faces, self.colours = fish_mesh()
        self.s = self.pts[:, 2]

    def at(self, i):
        """Frame i: a list, one per fish, of world points (the tank's own metres)."""
        d, sp = self.d, self.body.spine
        sp.phase[:], sp.amp[:], sp.bend[:], sp.arch[:] = d["phase"][i], d["amp"][i], d["bend"][i], d["arch"][i]
        x, y, z, ang, rise = sp.line()
        grid, out = sp.GRID, []
        for f in range(self.n):
            L = self.L[f]
            cx, cy, cz, a, e = (np.interp(self.s, grid, q[f]) for q in (x, y, z, ang, rise))
            right = np.stack([np.cos(a), 0 * a, -np.sin(a)], 1)
            up = np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], 1)
            body = (np.stack([cx, cy, cz], 1) + self.pts[:, :1] * right + self.pts[:, 1:2] * up) * L
            fins = []
            for side in (0, 1):
                root, e_, face = d["root"][i, f, side], d["e"][i, f, side], d["face"][i, f, side]
                chord = np.cross(e_, face)
                fins.append(root + (self.leaf[:, :1] * e_ + self.leaf[:, 1:] * chord) * L)
            p = np.concatenate([body] + fins)
            out.append(p @ d["R"][i, f].T + d["X"][i, f])
        return out


# ------------------------------------------------------------------------------------------------ the tank's solids and its background
def stones(tank: M.Tank):
    """The boulders as one solid, cut off at the sand: points (the tank's metres), faces."""
    nv, nu = 11, 18
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    ball = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    tri = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    P, Fc = [], []
    for k, r in enumerate(tank.rocks):
        p = r[:3] + ball * r[3:]
        sand = tank.sand(p[:, 2])
        under = p[:, 1] < sand
        p[:, 1] = np.maximum(p[:, 1], sand)
        keep = ~under[tri].all(1)
        Fc.append(tri[keep] + k * len(ball))
        P.append(p)
    return np.concatenate(P), np.concatenate(Fc)


def _draw(points, mid):
    """The tank's own metres to the world's, as they look through the glass: 1.36 times shallower."""
    return points * (1.0, 1.0, 1 / K) + mid


class Tank:
    """One TV's tank ready to draw: its pane, its stones, its background at any size."""

    def __init__(self, screen):
        self.screen = screen
        self.pane = PANES.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP)[screen]
        self.tank = M.Tank(screen, self.pane["width"])
        p, f = stones(self.tank)
        self.stone = F.Plain(p, f, (STONE,) * 3)
        self.stone_points = _draw(p, self.pane["mid"])
        self.backs = {}

    def back(self, width):
        """The sketch's picture of the whole pane, `width` across, in linear light. Kept between runs."""
        if width not in self.backs:
            def make():
                old = S.GREY["water"]
                S.GREY["water"] = WATER_GREY
                try:
                    shade, _, _ = S.window(self.pane, S.LAYOUTS[self.screen], dict(S.TANK), (width, width * 9 // 16))
                finally:
                    S.GREY["water"] = old
                return {"back": _linear(shade).astype(np.float32)}
            self.backs[width] = F.kept(f"cichlid-back-{self.screen}-{width}-{WATER_GREY}", make, S.__file__)["back"].astype(float)
        return self.backs[width]

    def view(self, size, centre=None, wide=None, full=1920):
        """(pane, background) for the whole TV, or for a still camera's window `wide` metres across round `centre` (x, y in the tank's metres)."""
        if centre is None:
            back = self.back(size[0])
            pane = self.pane
        else:
            whole = self.back(full)
            p, per = self.pane, full / self.pane["width"]
            high = wide * size[1] / size[0]
            x0 = float(np.clip(centre[0] - wide / 2, -p["width"] / 2, p["width"] / 2 - wide))
            y0 = float(np.clip(centre[1] - high / 2, -p["height"] / 2, p["height"] / 2 - high))
            ll = p["mid"] + np.array([x0, y0, 0.0])
            pane = {"eye": p["eye"], "ll": ll, "lr": ll + [wide, 0, 0], "ul": ll + [0, high, 0]}
            c0, r1 = int(round((x0 + p["width"] / 2) * per)), int(round((p["height"] / 2 - y0) * per))
            crop = whole[r1 - int(round(high * per)):r1, c0:c0 + int(round(wide * per))]
            back = np.asarray(Image.fromarray(crop.astype(np.float32), "F").resize(size, Image.BILINEAR), float)
        back3 = np.repeat(back[..., None], 3, 2)
        veil = np.full_like(back3, float(_linear(np.array(.36))))
        return pane, (lambda size_, t, pane_: (back3, veil))

    def picture(self, fish: Fish, i, who, size, centre=None, wide=None):
        """Frame i of a take through this tank's glass: grey, h x w bytes."""
        pane, background = self.view(size, centre, wide)
        pts = fish.at(i)
        things = [(self.stone, self.stone_points, np.eye(3))]
        if len(who):
            P = np.concatenate([_draw(pts[f], self.pane["mid"]) for f in who])
            n = len(fish.pts) + 2 * len(fish.leaf)
            faces = np.concatenate([fish.faces + k * n for k in range(len(who))])
            things.append((F.Plain(P, faces, np.tile(fish.colours, (len(who), 1))), P, np.eye(3)))
        pic = F.picture(things, pane, i / float(fish.d["fps"]), background, GREY, size)
        return (pic.astype(float) @ [.30, .59, .11]).astype(np.uint8)


def load(path):
    d = np.load(path, allow_pickle=False)
    return {k: d[k] for k in d.files}


def _font(px):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", px)
    except OSError:
        return ImageFont.load_default()


def grid(frames, labels, cols=4, bar=30, title=None):
    """Frames (PIL) laid out as the film's sheet is: `cols` across, each with its time under it."""
    w, h = frames[0].size
    rows = (len(frames) + cols - 1) // cols
    head = 34 if title else 0
    out = Image.new("RGB", (cols * w + (cols - 1) * 6, head + rows * (h + bar)), (16, 16, 16))
    dr = ImageDraw.Draw(out)
    if title:
        dr.text((6, 5), title, fill=(235, 235, 235), font=_font(20))
    for k, (f, lab) in enumerate(zip(frames, labels)):
        x, y = (k % cols) * (w + 6), head + (k // cols) * (h + bar)
        out.paste(f.convert("RGB"), (x, y))
        dr.text((x + 6, y + h + 4), lab, fill=(240, 240, 240), font=_font(20))
    return out


def sheet(take, out, fish=0, at=0.0, n=12, step=1 / 3, wide=.5, size=(640, 360), cols=4, centre=None, title=None):
    d = load(take)
    fs = Fish(d)
    fps = float(d["fps"])
    screen = str(d["screens"][d["tank_of"][fish]])
    tk = Tank(screen)
    who = [f for f in range(fs.n) if d["tank_of"][f] == d["tank_of"][fish]]
    idx = [int(round((at + k * step) * fps)) for k in range(n)]
    if centre is None:                                                        # a still camera: the middle of where the fish is over these frames
        c = d["X"][idx[0]:idx[-1] + 1, fish]
        centre = ((c[:, 0].min() + c[:, 0].max()) / 2, (c[:, 1].min() + c[:, 1].max()) / 2)
    frames = [Image.fromarray(tk.picture(fs, i, who, size, centre, wide)) for i in idx]
    g = grid(frames, [f"{i / fps:.2f} s" for i in idx], cols, title=title)
    g.save(out, quality=90)
    print(out, "fish", fish, "through", screen, "centre %.2f %.2f, %.2f m across" % (*centre, wide))


def still(take, out, at=0.0, size=(960, 540)):
    d = load(take)
    fs = Fish(d)
    i = int(round(at * float(d["fps"])))
    both = [Tank(s).picture(fs, i, [f for f in range(fs.n) if str(d["screens"][d["tank_of"][f]]) == s], size) for s in ("south-screen", "north-screen")]
    Image.fromarray(np.concatenate(both, 1)).save(out, quality=90)
    print(out)


def clip(take, out, at=0.0, seconds=20.0, size=(960, 540)):
    """Both TVs whole, the left TV on the left, life size, 30 frames a second, H.264."""
    d = load(take)
    fs = Fish(d)
    fps = float(d["fps"])
    tanks = [(Tank(s), [f for f in range(fs.n) if str(d["screens"][d["tank_of"][f]]) == s]) for s in ("south-screen", "north-screen")]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{2 * size[0]}x{size[1]}", "-r", str(int(fps)),
                          "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                         stdin=subprocess.PIPE)
    first = int(round(at * fps))
    for i in range(first, first + int(round(seconds * fps))):
        p.stdin.write(np.concatenate([t.picture(fs, i, who, size) for t, who in tanks], 1).tobytes())
        if (i - first) % 60 == 0:
            print("frame", i - first, flush=True)
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")
    print(out)


def film(path, out, at=14.0, n=12, step=1 / 3, size=(640, 360), cols=4, crop=None, title=None):
    """Frames of the real film laid out the same way. `crop`: x,y,w,h as shares of the film's picture."""
    frames = []
    for k in range(n):
        t = at + k * step
        vf = f"scale={size[0]}:{size[1]}" if crop is None else f"crop=iw*{crop[2]}:ih*{crop[3]}:iw*{crop[0]}:ih*{crop[1]},scale={size[0]}:{size[1]}"
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        frames.append(Image.frombytes("RGB", size, raw))
    grid(frames, [f"0:{at + k * step:05.2f}" for k in range(n)], cols, title=title).save(out, quality=90)
    print(out)


def compare(top, bottom, out, width=2560):
    a, b = Image.open(top).convert("RGB"), Image.open(bottom).convert("RGB")
    w = min(width, max(a.width, b.width))
    a, b = (im.resize((w, round(im.height * w / im.width)), Image.LANCZOS) for im in (a, b))
    o = Image.new("RGB", (w, a.height + b.height + 8), (0, 0, 0))
    o.paste(a, (0, 0))
    o.paste(b, (0, a.height + 8))
    o.save(out, quality=88)
    print(out, o.size)


def moments(take, fish=0, seconds=20.0, show=True):
    """Found by stepping, not by drawing. The film's four seconds were chosen for what they show, by a camera that looks along the glass at
    fish side on; ours are chosen the same way, among the larger fish of both tanks:
    - the hop: (fish, the second its dart begins): a dart of one to two and a half lengths that goes across the picture, by a fish that hung
      side on for two seconds before it and hangs after it;
    - the bites: [(fish, the second it begins to tip)]: a tip that ends in a bite held on the stone, nose down, seen from the side, best first;
    - the clip: the start of the `seconds` in which `fish` is both near the glass and further off."""
    d = load(take)
    fps, Ls = float(d["fps"]), d["metres"]
    T = len(d["gait"])
    grip = d["grip"] if "grip" in d else np.zeros_like(d["gait"], bool)
    best, hop, found = -9.0, None, []
    for f in np.flatnonzero(Ls >= .089):
        L, X, gait, state, speed = Ls[f], d["X"][:, f], d["gait"][:, f], d["state"][:, f], d["speed"][:, f]
        yaw, pitch, _ = M.yaw_pitch_roll(d["R"][:, f])
        side, still = np.abs(np.sin(yaw)), speed < .35
        for a in np.flatnonzero((gait[1:] == 1) & (gait[:-1] == 0)) + 1:
            if a < 2 * fps or a > T - 2.2 * fps:
                continue
            e = a
            while e < T - 1 and gait[e] != 0:
                e += 1
            go = X[e] - X[a]
            far = np.linalg.norm(go) / L
            before = slice(a - int(2 * fps), a)
            score = (still[before].mean() + still[e:e + int(1.5 * fps)].mean() + (.5 if 1.0 < far < 2.6 else 0) - .3 * abs((e - a) / fps - .5)
                     + 1.0 * abs(go[0]) / max(np.linalg.norm(go), 1e-6) + .8 * side[before].mean() + .5 * side[a:e + 1].mean()
                     - 1.0 * max(-X[before, 2].mean() - .35, 0) - 2.0 * (state[a - int(fps):e + int(fps)] != 0).any())
            if score > best:
                best, hop = score, (int(f), a / fps)
        for a in np.flatnonzero((state[1:] == 2) & (state[:-1] != 2)) + 1:
            if not fps < a < T - 3.2 * fps:
                continue
            e = a
            while e < T - 1 and state[e] == 2:
                e += 1
            if state[e] != 3:
                continue
            z = e
            while z < T - 1 and state[z] == 3:
                z += 1
            score = (min((z - e) / fps, 1.5) * grip[e:z].mean() + min(-np.degrees(pitch[e:z].mean()), 55) / 30 + side[e:z].mean()
                     - 2.0 * max(-X[e:z, 2].mean() - .35, 0) - .5 * max((e - a) / fps - 1.5, 0))
            found.append((score, int(f), a / fps))
    tips = [(f, t) for _, f, t in sorted(found, reverse=True)]
    X, state, still = d["X"][:, fish], d["state"][:, fish], d["speed"][:, fish] < .35
    n, clip, most = int(seconds * fps), 0.0, -1.0
    for a in range(0, max(T - n, 1), int(fps)):
        z = -X[a:a + n, 2]
        near, back = (z < .14).mean(), (z > .27).mean()
        score = min(near, back) + .3 * min(near + back, .6) + .1 * (state[a:a + n] == 3).any() + .1 * still[a:a + n].mean()
        if score > most:
            most, clip = score, a / fps
    z = -X[int(clip * fps):int(clip * fps) + n, 2]
    if show:
        print(f"the hop: {hop}; bites (fish, second), best first: {[(f, round(t, 1)) for f, t in tips][:8]}; fish {fish}'s clip from {clip:.0f} s "
              f"(within 14 cm of the glass {(z < .14).mean():.0%}, further than 27 cm {(z > .27).mean():.0%}, from {z.min() * 100:.0f} to {z.max() * 100:.0f} cm)")
    return hop, tips, clip


FILM = "assets/cichlid/references/film/HKDAhA_sqyY.mp4"


def round_(take, name, fish=0):
    """One round of looking, in one job: our frames laid out as the film's are, the film's above ours, for the hang and hop (the film's
    0:14 to 0:18, where the big blue fish hangs two seconds and hops at 0:16.0), for the hop itself at ten frames a second, and for the bite."""
    from aquarium.tools.common import workspace
    out = Path(take).parent
    film_path = workspace() / FILM
    hop, tips, clip_at = moments(take, fish)
    made = {}
    for key, at, n, step, crop in (("hang", 14.0, 12, 1 / 3, None), ("hop", 15.8, 8, .1, (.16, .12, .52, .52)), ("bite", 16.0, 8, .25, (.10, .30, .52, .52))):
        made[key] = out / f"film_{key}.jpg"
        if not made[key].exists():
            film(film_path, made[key], at, n, step, crop=crop, title="the film" + ("" if crop is None else ", closer"))
    if hop is not None:
        who, at = hop
        sheet(take, out / f"{name}_hang.jpg", who, at - 2.0, title=f"ours ({name}): the same two seconds of hanging, then the hop")
        compare(made["hang"], out / f"{name}_hang.jpg", out / f"{name}_compare_hang.jpg")
        sheet(take, out / f"{name}_hop.jpg", who, at - .2, 8, .1, .30, title=f"ours ({name}): the hop, ten frames a second")
        compare(made["hop"], out / f"{name}_hop.jpg", out / f"{name}_compare_hop.jpg")
    if tips:
        who, at = tips[0]
        sheet(take, out / f"{name}_bite.jpg", who, at - .25, 8, .25, .30, title=f"ours ({name}): tipping onto the nose to bite")
        compare(made["bite"], out / f"{name}_bite.jpg", out / f"{name}_compare_bite.jpg")
    still(take, out / f"{name}_both.jpg", clip_at + 3.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("sheet", "still", "clip", "film", "compare", "moments", "round"))
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--fish", type=int, default=0)
    ap.add_argument("--at", type=float, default=0.0)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--step", type=float, default=1 / 3)
    ap.add_argument("--wide", type=float, default=.5)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--size", default="")
    ap.add_argument("--centre", default="")
    ap.add_argument("--crop", default="")
    ap.add_argument("--title", default=None)
    a = ap.parse_args()
    size = tuple(int(v) for v in a.size.split("x")) if a.size else None
    if a.what == "sheet":
        sheet(a.paths[0], a.paths[1], a.fish, a.at, a.n, a.step, a.wide, size or (640, 360), a.cols,
              tuple(float(v) for v in a.centre.split(",")) if a.centre else None, a.title)
    elif a.what == "still":
        still(a.paths[0], a.paths[1], a.at, size or (960, 540))
    elif a.what == "clip":
        clip(a.paths[0], a.paths[1], a.at if a.at >= 0 else moments(a.paths[0], a.fish, a.seconds)[2], a.seconds, size or (960, 540))
    elif a.what == "film":
        film(a.paths[0], a.paths[1], a.at, a.n, a.step, size or (640, 360), a.cols, tuple(float(v) for v in a.crop.split(",")) if a.crop else None, a.title)
    elif a.what == "moments":
        moments(a.paths[0], a.fish, a.seconds)
    elif a.what == "round":
        round_(a.paths[0], a.paths[1], a.fish)
    else:
        compare(*a.paths[:3])


if __name__ == "__main__":
    main()

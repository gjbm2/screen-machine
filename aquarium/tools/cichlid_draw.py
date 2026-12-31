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

`round` is a round of looking: the film's frames above ours for each kind of movement the film shows. `clip` is both TVs whole, at life size, side
by side; `close` is one fish's part of one TV, larger.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service.world import base
from aquarium.tools import cichlid_motion as M
from aquarium.tools import cichlid_sketch as S
from aquarium.tools import scene_film as F

K = S.K
WATER_GREY = .10                                # the tank's back as the sketch's grey: dark, so that a pale fish reads against it
BODY, FIN, SIDE, EYE, STONE = .60, .88, .70, .02, .20      # greys, linear: pale fish, their fins paler, darker stone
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
    for sg in (-1, 1):                                                        # the belly fins: the pale blades that hang under a hovering mbuna (the film)
        _, l, _, _, _ = M.outline([.34, .41, .46])
        base = len(P)
        P.extend([(sg * .025, -l[0] + .01, .34), (sg * .025, -l[1] + .01, .41), (sg * .055, -l[2] - .115, .47)])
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
    colours = np.concatenate([np.array(C), np.full(2 * nl, SIDE)])            # the side fins are clear in life: hardly paler than the body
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
def stones(screen):
    """The boulders as one solid, cut off at the sand: points (the tank's metres), faces."""
    nv, nu = 11, 18
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    ball = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    tri = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    P, Fc = [], []
    for k, (at, half, turn) in enumerate(zip(*S.solids(screen))):
        p = at + (ball * half) @ turn.T
        sand = S._sand(p[:, 2]) - S.TANK["h"] / 2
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
        self.pane = S.panes()[screen]                                      # this view's eye: cichlid_sketch.EYE
        p, f = stones(screen)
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
            self.backs[width] = F.kept(f"cichlid-back-{self.screen}-{width}-{WATER_GREY}", make, S.__file__, str(base.SCENES / "cichlid.json"), str(base.SCENES / "cichlid_stones.json"))["back"].astype(float)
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


def grid(frames, labels, cols=4, bar=26, title=None):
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
        e = tk.pane["eye"] - tk.pane["mid"]
        q = d["X"][idx[0]:idx[-1] + 1, fish] * (1, 1, 1 / K)
        c = e + (q - e) * (e[2] / (e[2] - q[:, 2]))[:, None]                   # on the glass, where its sight line meets it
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


def clip(take, out, at=0.0, seconds=20.0, size=(960, 540), step=1):
    """Both TVs whole, the left TV on the left, life size, 30 frames a second (`step` 2: every other frame, 15), H.264."""
    d = load(take)
    fs = Fish(d)
    fps = float(d["fps"])
    tanks = [(Tank(s), [f for f in range(fs.n) if str(d["screens"][d["tank_of"][f]]) == s]) for s in ("south-screen", "north-screen")]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{2 * size[0]}x{size[1]}", "-r", str(int(fps / step)),
                          "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                         stdin=subprocess.PIPE)
    first = int(round(at * fps))
    for i in range(first, first + int(round(seconds * fps)), step):
        p.stdin.write(np.concatenate([t.picture(fs, i, who, size) for t, who in tanks], 1).tobytes())
        if (i - first) % 60 == 0:
            print("frame", i - first, flush=True)
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")
    print(out)


def close(take, out, fish=0, at=0.0, seconds=20.0, wide=.6, size=(1280, 720), step=1):
    """One fish's part of one TV through a still camera, `wide` metres of the glass across, standing where the fish is over these seconds."""
    d = load(take)
    fs, fps = Fish(d), float(d["fps"])
    screen = str(d["screens"][d["tank_of"][fish]])
    tk, who = Tank(screen), [f for f in range(fs.n) if d["tank_of"][f] == d["tank_of"][fish]]
    first, last = int(round(at * fps)), int(round((at + seconds) * fps))
    pane = tk.pane                                                            # where its sight line meets the glass: what the camera must hold
    e = pane["eye"] - pane["mid"]
    q = d["X"][first:last, fish] * (1, 1, 1 / K)
    on = e + (q - e) * (e[2] / (e[2] - q[:, 2]))[:, None]
    centre = (on[:, 0].min() + on[:, 0].max()) / 2, (on[:, 1].min() + on[:, 1].max()) / 2
    print(f"fish {fish} through {screen}, the camera at {centre[0]:+.2f} {centre[1]:+.2f}, {wide} m across; the fish covers {np.ptp(on[:, 0]):.2f} x {np.ptp(on[:, 1]):.2f} m of the glass", flush=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{size[0]}x{size[1]}", "-r", str(int(fps / step)),
                          "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                         stdin=subprocess.PIPE)
    for i in range(first, last, step):
        p.stdin.write(tk.picture(fs, i, who, size, centre, wide).tobytes())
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


# What the film shows, kind by kind (looked at again on 24 Dec at its full rate): (film, its first second, the step between eight frames, the part
# of the picture). `hang` is the card's twelve frames, whole.
FILMS = {"tank": "assets/cichlid/references/film/HKDAhA_sqyY.mp4", "graze": "assets/cichlid/references/film/n3mDIA7pqfQ.mp4"}
SHOWS = {
    "swim": ("tank", 15.8, 4 / 15, (.28, .20, .45, .45), "the yellow one swims at its ease and tips under the striped one"),
    "dart": ("tank", 15.64, 1 / 15, (.36, .38, .40, .40), "the small blue one on the right darts in"),
    "turn": ("tank", 17.10, 2 / 15, (.33, .42, .40, .40), "the barred one turns about on the spot"),
    "graze": ("graze", 0.2, .4, (.40, .20, .36, .40), "grazing: the mouth on the rock, the body out from it"),
}


def moments(take, show=True):
    """Found by stepping, not by drawing. The film's seconds were chosen for what they show, by a camera that looks along the glass at fish side
    on; ours are chosen the same way, among the larger fish not far from the glass. {kind: (fish, the second the eight frames begin)}."""
    d = load(take)
    fps, Ls = float(d["fps"]), d["metres"]
    T, out = len(d["gait"]), {}
    best = dict.fromkeys(SHOWS, -9.0)

    def offer(kind, score, f, i):
        if score > best[kind] and 0 <= i <= T - 1 - int(np.ceil(7 * SHOWS[kind][2] * fps)):
            best[kind], out[kind] = score, (int(f), i / fps)

    for f in np.flatnonzero(Ls >= .075):
        L, X, gait, state = Ls[f], d["X"][:, f], d["gait"][:, f], d["state"][:, f]
        yaw, pitch, _ = M.yaw_pitch_roll(d["R"][:, f])
        side, yaw, near = np.abs(np.sin(yaw)), np.unwrap(yaw), -1.5 * np.maximum(-X[:, 2] - .30, 0) / .1
        v = np.linalg.norm(np.diff(X, axis=0, append=X[-1:]), axis=1) * fps / L
        for i in np.flatnonzero((gait[1:] == 1) & (gait[:-1] == 0)) + 1:
            e = i
            while e < T - 1 and gait[e] != 0:
                e += 1
            go = X[e] - X[i]
            far = np.linalg.norm(go) / L
            offer("dart", 1.5 * abs(go[0]) / max(np.linalg.norm(go), 1e-6) + side[i:e + 1].mean() + near[i] - .6 * abs(far - 1.5), f, i - 2)
        n = int(7 * SHOWS["turn"][2] * fps)
        for i in range(0, T - n, 2):
            if (gait[i:i + n] == 0).all():
                round_, there = abs(yaw[i + n] - yaw[i]), np.linalg.norm(X[i + n] - X[i]) / L
                offer("turn", min(np.degrees(round_), 150) / 50 + near[i] + .5 * side[i] + .5 * side[i + n] - .5 * max(there - .7, 0) - .02 * v[i], f, i)
        n = int(7 * SHOWS["swim"][2] * fps)
        for i in range(0, T - n, 3):
            w = slice(i, i + n)
            if (gait[w] == 0).all() and (state[w] <= 1).all():
                offer("swim", min(abs(X[i + n, 0] - X[i, 0]) / L, 1.6) + side[w].mean() + near[i], f, i)
        n = int(7 * SHOWS["graze"][2] * fps)
        for i in range(0, T - n, 5):
            w = slice(i, i + n)
            offer("graze", 1.5 * (state[w] == 3).mean() + .7 * np.isin(state[w], (2, 3)).mean() + .5 * side[w].mean() + near[i] - .3 * np.abs(np.cos(yaw[w])).mean(), f, i)
    if show:
        print("moments (fish, second):", {k: (f, round(t, 1), round(best[k], 1)) for k, (f, t) in out.items()})
    return out


def hero(take, seconds=20.0, show=True):
    """(fish, the second its `seconds` begin): the larger fish and the stretch with the most to see, a stretch near the glass and one further off.
    Chosen from what they did, never the other way round."""
    d = load(take)
    fps, best = float(d["fps"]), (-9.0, 0, 0.0)
    n = int(seconds * fps)
    for f in np.flatnonzero(d["metres"] >= .085):
        z, state, X = -d["X"][:, f, 2], d["state"][:, f], d["X"][:, f]
        yaw = M.yaw_pitch_roll(d["R"][:, f])[0]
        for a in range(0, max(len(z) - n, 1), int(fps)):
            w = slice(a, a + n)
            score = (min((z[w] < .15).mean(), .4) + min((z[w] > .24).mean(), .3) + .8 * min((state[w] == 3).mean(), .35) + .6 * (state[w] == 4).any() + .5 * min((state[w] == 0).mean(), .5)
                     + .4 * np.abs(np.sin(yaw[w])).mean() + .5 * min(np.ptp(X[w, 0]), .35) - 1.5 * max(np.ptp(X[w, 0]) - .5, 0) - 2 * max(z[w].max() - .42, 0) / .1)
            if score > best[0]:
                best = (score, int(f), a / fps)
    if show:
        _, f, a = best
        z = -d["X"][int(a * fps):int(a * fps) + n, f, 2]
        print(f"the clip: fish {f} from {a:.0f} s, {z.min() * 100:.0f} to {z.max() * 100:.0f} cm behind the glass (score {best[0]:.2f})")
    return best[1], best[2]


def round_(take, name, kinds=None):
    """One round of looking, in one job: for each kind of movement eight frames of the film above eight of ours, the same step apart; the film's
    twelve frames above twelve of ours; and both TVs whole."""
    from aquarium.tools.common import workspace
    out = Path(take).parent
    at = moments(take)
    hero(take)
    for kind in (kinds or SHOWS):
        which, first, step, crop, words = SHOWS[kind]
        top = out / f"film_{kind}2.jpg"
        if not top.exists():
            film(workspace() / FILMS[which], top, first, 8, step, size=(480, 270), crop=crop, title=f"the film, {step:.2f} s apart: {words}")
        if kind in at:
            f, t = at[kind]
            sheet(take, out / f"{name}_{kind}.jpg", f, t, 8, step, 3.4 * float(load(take)["metres"][f]), size=(480, 270), title=f"ours ({name}): fish {f}")
            compare(top, out / f"{name}_{kind}.jpg", out / f"{name}_compare_{kind}.jpg")
    if kinds is None:
        still(take, out / f"{name}_both.jpg", 10.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("sheet", "still", "clip", "close", "film", "compare", "moments", "round"))
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--fish", type=int, default=-1, help="-1: the one `hero` finds (clip, close)")
    ap.add_argument("--every", type=int, default=1, help="2: every other frame, 15 a second")
    ap.add_argument("--kinds", default="", help="of a round: swim,dart,turn,graze")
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
        sheet(a.paths[0], a.paths[1], max(a.fish, 0), a.at, a.n, a.step, a.wide, size or (640, 360), a.cols,
              tuple(float(v) for v in a.centre.split(",")) if a.centre else None, a.title)
    elif a.what == "still":
        still(a.paths[0], a.paths[1], a.at, size or (960, 540))
    elif a.what == "clip":
        clip(a.paths[0], a.paths[1], a.at if a.fish >= 0 else hero(a.paths[0], a.seconds)[1], a.seconds, size or (960, 540), a.every)
    elif a.what == "close":
        who, at = (a.fish, a.at) if a.fish >= 0 else hero(a.paths[0], a.seconds)
        close(a.paths[0], a.paths[1], who, at, a.seconds, a.wide, size or (1280, 720), a.every)
    elif a.what == "film":
        film(a.paths[0], a.paths[1], a.at, a.n, a.step, size or (640, 360), a.cols, tuple(float(v) for v in a.crop.split(",")) if a.crop else None, a.title)
    elif a.what == "moments":
        moments(a.paths[0])
        hero(a.paths[0], a.seconds)
    elif a.what == "round":
        round_(a.paths[0], a.paths[1], a.kinds.split(",") if a.kinds else None)
    else:
        compare(*a.paths[:3])


if __name__ == "__main__":
    main()

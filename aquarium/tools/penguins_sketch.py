"""The penguin pool's window as plain grey solids through both real TVs, without Unreal: for composing the view. About 12 s of processor at
--width 640, 30 s at 960 (minutes of waiting on a crowded PC).

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.penguins_sketch [--marker] [--bulge 1.0] [--ring 0.9] [--out sketch.jpg]

One pool behind the wall, a round window for each TV (docs/AQUARIUM_VIEWS.md, `penguins`). Each ray leaves the room's eye (aquarium/service/panes.py
with this view's EYE_BACK and EYE_DROP below: life size, nothing copied), crosses the TV's surface, and either stops on the dark rock or the pale rim, or runs
down the bore to the glass, bends there (air to water at a dome: Snell, the acrylic's thickness left out) and goes on through the pool to its
floor, rocks, walls or the surface from below. Water by distance. Prints each window's shares of the picture.

Metres. x to the viewer's right, 0 midway between the TVs; y up, 0 the TVs' middle; the TV's surface is z = 0 and the pool is behind it.
The layout's numbers are the constants below until the scene has a file of its own.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from aquarium.service import views
from aquarium.service import panes as room_panes            # the room's screens as panes: the only source of a window
from aquarium.tools.common import renders

# ---- the eye. Written ONCE, here, until aquarium/scene/penguins.json exists (then it moves there and this file reads it). Everything of this
# view is drawn through panes(): this sketch, penguins_motion.py's films, later the world and the scene's record.
EYE_BACK = 2.5         # metres from the TV's surface: where the room's viewpoint stands (24 Dec)
EYE_DROP = 0.065       # metres below the TV's middle: its height against the TVs'


def panes() -> tuple[dict[str, dict], None]:
    """Each TV's window at life size, from aquarium/service/panes.py and nothing else: {"eye", "ll", "lr", "ul", "mid", "width", "height"}."""
    return room_panes.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP), None


# ---- the window. The first two are the owner's to choose (research note, section 11): the other values are --ring 0.90, --bulge 1.0
RING = 1.10            # the opening across, at the TV's surface. Taller than the TV: its lowest part is cut off by the TV's edge
BULGE = 0.66           # the dome's height over the glass's radius: 1.0 a hemisphere, 0 flat glass
RING_TOP = 0.03        # the opening's top edge, below the top of the TV
RIM_DEEP = 0.22        # TV surface to the glass: the rim is the bore's wall. At 0.30 the rim took 21% of the picture and the water 33%
GLASS = 1.00           # the glass across: less than RING, so the bore narrows and the rim faces the room
LEAN = 0.3             # how far the glass's middle is moved towards the eye's side, as a share of what would make the rim even all round.
#                        0: a bore square to the wall; the room's eye is about 1 m to one side, and the near rim is then a hairline
N_WATER = 1.333

# ---- the pool, one for both windows. Heights from the glass's middle
LEVEL = 0.80           # the water's surface above it
FLOOR = 0.60           # the floor below it, at the wall
TROUGH = 0.45          # how much deeper the floor gets, 1.2 to 4.5 m out
SHELF = 1.45           # and how much it climbs again 6.5 to 13 m out: a far bank, so the floor rises away from the viewer
FAR, RIGHT = 14.0, 13.0        # the pool's far wall, out from the near one; its right end (x)
BEACH = (-9.0, -3.2)   # x where the beach leaves the water, and where its slope meets the pool's floor: left of the left window
BANK = (5.5, 10.5)     # x where the floor starts to climb on the right, and where that bank leaves the water: right of the right window
HOLLOW = (3.4, 3.2, 0.45)      # x, metres out, extra depth: the deep place in front of the right window
GRILLE = (2.7, 3.9, 3.9, 4.9)  # a dark floor grille: x from, to; metres out from, to. Nearer than 3 m it is below the TV's bottom edge
PIPE = (4.4, 3.4, 0.07, 0.40)  # the inlet: x, metres out, radius, height
# The room's eye stands between the TVs, so the two views fan apart: the left one sees 38 degrees to the left and 19 to the right, the right one
# 13 to the left and 40 to the right. Nothing within 14 m is in both. Each window's things are placed inside its own fan.
# rocks: x, metres out, radii (x, y, z), how far the middle sits above the floor (in y radii)
ROCKS = (
    (-5.0, 5.5, (0.70, 1.60, 0.60), 0.80),      # left window: a slim stack that breaks the surface, in its left third
    (-3.8, 3.0, (0.50, 0.35, 0.45), 0.30),      # a boulder at the foot of the beach
    (-6.8, 8.0, (1.40, 1.00, 1.20), 0.30),      # on the beach's slope, in the haze
    (-1.0, 8.0, (1.00, 0.80, 0.90), 0.40),      # far and low, to the right
    (5.8, 5.8, (0.75, 1.70, 0.65), 0.80),       # right window: a stack through the surface, near its right edge
    (4.3, 3.2, (0.50, 0.35, 0.45), 0.30),
    (1.2, 8.0, (1.00, 0.80, 0.90), 0.40),       # far and low, to the left
)
READ = 9.0             # metres of water through which a thing still reads as itself (nearly half its green left): beyond, it counts as open water
LOSS = np.array([.30, .085, .080])          # of a thing's own light, per metre (start values from the note; to be fitted to the owner's picture)
VEIL = np.array([.05, .47, .50])            # what the water itself sends back when it is deep enough. Darker than the pale floor, as in the film
BIRD = (0.65, 0.20, 0.18)                   # the marker: a Humboldt's length, depth and breadth

KINDS = ("rock wall", "rim", "floor", "open water", "surface", "set", "marker")
ROCKWALL, RIM, FLOORK, OPEN, SURF, SET, MARK = range(7)


def ss(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Pool:
    """The pool as distances, for one window's rays. `gy` is the height of the glass's middle."""

    def __init__(self, gy: float, deep: float):
        self.top, self.deep = gy + LEVEL, deep
        self.rocks = []
        for x, out, r, up in ROCKS:
            z = -(deep + out)
            y = float(self.floor(np.array([x]), np.array([z]))[0]) + up * r[1]
            self.rocks.append((np.array([x, y, z]), np.array(r)))
        x, out, r, h = PIPE
        z = -(deep + out)
        self.pipe = (np.array([x, float(self.floor(np.array([x]), np.array([z]))[0]), z]), r, h)

    def floor(self, x, z):
        out = -(z + self.deep)
        depth = LEVEL + FLOOR + TROUGH * ss(out, 1.2, 4.5) - SHELF * ss(out, 6.5, 13.0)
        depth = depth + HOLLOW[2] * np.exp(-((x - HOLLOW[0]) / 2.6) ** 2 - ((out - HOLLOW[1]) / 2.0) ** 2)
        depth = depth + 0.05 * np.sin(1.3 * x + 0.4) * np.sin(0.9 * out)                      # never a billiard table
        ramp = ss(x, *BEACH) * (1 - ss(x, *BANK))
        return self.top - (depth * ramp - 0.30 * (1 - ramp))

    def parts(self, p):
        """Distance to each part: floor, rocks, pipe, walls."""
        fl = 0.6 * (p[:, 1] - self.floor(p[:, 0], p[:, 2]))
        rk = np.full(len(p), 1e9)
        for c, r in self.rocks:
            q = (p - c) / r
            n = np.linalg.norm(q, axis=1)
            rk = np.minimum(rk, (n - 1) * r.min() * 0.9)
        c, r, h = self.pipe
        dr = np.hypot(p[:, 0] - c[0], p[:, 2] - c[2]) - r
        dy = np.abs(p[:, 1] - c[1] - h / 2) - h / 2
        pipe = np.minimum(np.maximum(dr, dy), 0) + np.hypot(np.maximum(dr, 0), np.maximum(dy, 0))
        wall = np.minimum.reduce([p[:, 2] + self.deep + FAR, RIGHT - p[:, 0], -self.deep - p[:, 2]])
        return fl, rk, pipe, wall

    def dist(self, p):
        return np.minimum.reduce(self.parts(p))


def march(o, d, dist, far=40.0, steps=260):
    """(metres along each ray to the first thing, whether there is one)."""
    t, live = np.zeros(len(d)), np.arange(len(d))
    hit = np.zeros(len(d), bool)
    for _ in range(steps):
        if not len(live):
            break
        s = dist(o[live] + t[live, None] * d[live])
        done = s < 0.003 + 0.001 * t[live]
        hit[live[done]] = True
        t[live[~done]] += np.clip(s[~done], 0.006, 1.0)
        live = live[~done]
        live = live[t[live] < far]
    return t, hit


def shade(pool: Pool, o, d, t, hit):
    """(each ray's own light before the water, its kind) for rays that met something under water."""
    p = o + t[:, None] * d
    e = 0.01
    g = np.stack([pool.dist(p + e * np.eye(3)[k]) - pool.dist(p - e * np.eye(3)[k]) for k in range(3)], -1)
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    fl, rk, pipe, wall = pool.parts(p)
    which = np.argmin(np.stack([fl, rk, pipe, wall]), 0)
    out = -(p[:, 2] + pool.deep)
    grille = (which == 0) & (p[:, 0] > GRILLE[0]) & (p[:, 0] < GRILLE[1]) & (out > GRILLE[2]) & (out < GRILLE[3])
    net = 1 - np.abs(np.sin(2.6 * p[:, 0] + 1.4 * np.sin(1.9 * p[:, 2])) * np.sin(2.3 * p[:, 2] + 1.2 * np.sin(2.1 * p[:, 0])))
    own = np.select([grille, which == 0, which == 1, which == 2], [.06, .78 + .22 * net ** 5, .38, .20], .50)
    kind = np.where((which == 0) & ~grille, FLOORK, SET)
    light = (0.50 + 0.50 * np.clip(g[:, 1], 0, 1)) * np.exp(-0.10 * np.clip(pool.top - p[:, 1], 0, 9))
    return np.where(hit, own * light, 0.0), np.where(hit, kind, OPEN)


def bend(d, n, eta):
    """Snell: `n` is the surface's normal, against the ray."""
    ci = -(d * n).sum(1)
    k = 1 - eta * eta * (1 - ci * ci)
    return eta * d + (eta * ci - np.sqrt(np.clip(k, 0, 1)))[:, None] * n


def dome(o, d, gc, glass, bulge):
    """Where each ray down the bore meets the glass, and the way it goes on in the water. `gc` is the middle of the glass's flat base."""
    a = glass / 2
    if bulge <= 0:
        t = (gc[2] - o[:, 2]) / d[:, 2]
        n = np.broadcast_to(np.array([0, 0, 1.0]), d.shape)
    else:
        h = bulge * a
        rs = (a * a + h * h) / (2 * h)
        c = gc + np.array([0, 0, rs - h])                       # the sphere's middle: in front of the base unless a full hemisphere
        oc = o - c
        b = (oc * d).sum(1)
        t = -b + np.sqrt(np.clip(b * b - (oc * oc).sum(1) + rs * rs, 0, None))
        n = (c - (o + t[:, None] * d)) / rs
    return o + t[:, None] * d, bend(d, n, 1 / N_WATER)


def window(pane: dict, a) -> tuple[np.ndarray, np.ndarray, dict]:
    """One TV's picture (h, w, 3 linear), each pixel's kind, and some numbers."""
    w, h = a.width, a.width * 9 // 16
    wide, tall = pane["width"], pane["width"] * views.ASPECT
    mid, eye = pane["mid"], pane["eye"]
    u, v = (g.ravel() for g in np.meshgrid((np.arange(w) + .5) / w - .5, .5 - (np.arange(h) + .5) / h))
    o = np.stack([mid[0] + u * wide, mid[1] + v * tall, np.zeros_like(u)], 1)
    d = o - eye
    d /= np.linalg.norm(d, axis=1)[:, None]
    r0, rg = a.ring / 2, a.glass / 2
    rc = np.array([mid[0], mid[1] + tall / 2 - RING_TOP - r0])                    # the opening's middle, on the TV's surface
    even = (eye[:2] - rc) * a.deep / eye[2]                                        # the glass moved this far would look central from the eye
    gc = np.array([*(rc + LEAN * even * np.array([1, 0.0])), -a.deep])             # sideways only: the uneven top and bottom stay
    pool = Pool(gc[1], a.deep)
    img = np.zeros((len(u), 3))
    kind = np.full(len(u), ROCKWALL)

    # the rock face: dark, in broad lumps; pool light on the first hand's breadth round the opening
    rel = o[:, :2] - rc
    rr = np.linalg.norm(rel, axis=1)
    lump = np.sin(5.1 * o[:, 0] + 2 * np.sin(3.3 * o[:, 1])) * np.sin(4.3 * o[:, 1] + 1.7 * np.sin(2.9 * o[:, 0] + 1))
    crack = (np.abs(np.sin(2.3 * o[:, 0] + 1.9 * o[:, 1] + 1.3 * np.sin(4 * o[:, 1]))) < 0.012) & (np.sin(1.7 * o[:, 0] - 0.9 * o[:, 1]) > 0.2)
    face = np.clip(0.050 + 0.022 * lump - 0.025 * crack, 0.012, 1)
    spill = 0.10 * np.exp(-np.clip(rr - r0, 0, 9) / 0.10)
    img[:] = face[:, None] * np.array([1.0, .86, .74]) + spill[:, None] * np.array([.45, .95, 1.0])

    # the bore: a cone from the opening to the glass, its axis from rc to gc
    ins = rr < r0
    m = d[:, :2] / -d[:, 2:3] - (gc[:2] - rc) / a.deep                              # sideways travel for each metre of depth, about the axis
    k = (r0 - rg) / a.deep
    A, B, C = (m * m).sum(1) - k * k, (rel * m).sum(1) + k * r0, rr * rr - r0 * r0
    disc = B * B - A * C
    s = -C / (B + np.sqrt(np.clip(disc, 0, None)) + 1e-12)                          # depth at which the ray meets the bore's wall
    on_rim = ins & (disc >= 0) & (s > 0) & (s < a.deep)
    frac = np.clip(s / a.deep, 0, 1)
    ang = np.arctan2(rel[:, 1] + s * m[:, 1], rel[:, 0] + s * m[:, 0])             # round the bore: pi/2 is the top
    low = np.clip(-np.sin(ang), 0, 1)                                              # the bottom of the bore catches the pool's light
    rim = 0.13 + 0.27 * frac ** 1.5 + 0.15 * low * (0.4 + 0.6 * frac)
    stain = (np.sin(ang) > 0.60) & (frac < 0.32 + 0.12 * np.sin(7 * ang))          # the orange-brown stain along the top, by the room
    col = np.where(stain[:, None], np.array([.42, .17, .04]) * 0.55, rim[:, None] * np.array([.80, .97, 1.0]))
    img[on_rim], kind[on_rim] = col[on_rim], RIM

    # through the glass
    thru = ins & ~on_rim
    i = np.flatnonzero(thru)
    ph, dw = dome(o[i], d[i], gc, a.glass, a.bulge)
    edge = np.linalg.norm(ph[:, :2] - gc[:2], axis=1) > rg - 0.014                 # the acrylic's edge, seen as a bright line
    ph = ph + 0.02 * dw                                                            # a step into the water: the glass's edge lies in the pool's own wall
    t, hit = march(ph, dw, pool.dist)
    own, kd = shade(pool, ph, dw, t, hit)
    up = dw[:, 1] > 1e-4
    ts = np.where(up, (pool.top - ph[:, 1]) / np.where(up, dw[:, 1], 1), 1e9)
    top = ts < np.where(hit, t, 1e9)
    # the surface from below is a mirror at these angles: what it shows is the pool under it, and streaks of sky where ripples are steep
    j = np.flatnonzero(top)
    ps = ph[j] + ts[j, None] * dw[j]
    dm = dw[j] * np.array([1, -1, 1])
    t2, hit2 = march(ps - 0.01 * np.array([0, 1, 0]), dm, pool.dist)
    own2, _ = shade(pool, ps, dm, t2, hit2)
    rip = np.sin(5.0 * ps[:, 0] + 1.7 * np.sin(2.1 * ps[:, 2])) * np.sin(3.1 * ps[:, 2] + 1.3 * np.sin(1.7 * ps[:, 0]))
    sky = 0.55 * np.clip(rip - 0.25, 0, 1) / 0.75 + 0.16
    path = np.where(hit, t, 60.0)
    path[j] = ts[j] + np.where(hit2, t2, 60.0)
    own[j] = 0.92 * own2
    keep = np.exp(-LOSS * path[:, None])
    c = own[:, None] * keep + VEIL * (1 - keep)
    c[j] += sky[:, None] * np.exp(-LOSS * ts[j, None]) * np.array([.85, 1.0, 1.0])
    kd = np.where(top, SURF, kd)
    kd = np.where(np.where(top, ts, path) > READ, OPEN, kd)

    info = {"glass_mid": gc, "sight": None, "marker_cm": None}
    mid_ray = np.argmin(np.linalg.norm(ph[:, :2] - gc[:2], axis=1))
    info["sight"] = np.degrees(np.arctan2(dw[mid_ray, 0], -dw[mid_ray, 2]))
    info["looks"] = (np.degrees(np.arcsin(dw[:, 1].max())), np.degrees(np.arcsin(-dw[:, 1].min())),
                     np.degrees(np.arctan2(dw[:, 0], -dw[:, 2]).min()), np.degrees(np.arctan2(dw[:, 0], -dw[:, 2]).max()))
    if a.marker:                                                                   # a bird's size and place: 1 m out from the glass's base, side on
        cm = ph[mid_ray] + dw[mid_ray] * ((-(a.deep + 1.0) - ph[mid_ray, 2]) / dw[mid_ray, 2])
        r = np.array(BIRD) / 2
        oq, dq = (ph - cm) / r, dw / r
        qa, qb, qc = (dq * dq).sum(1), (oq * dq).sum(1), (oq * oq).sum(1) - 1
        dd = qb * qb - qa * qc
        tm = (-qb - np.sqrt(np.clip(dd, 0, None))) / qa
        on = (dd > 0) & (tm > 0) & (tm < np.where(top, ts, path))
        nrm = (oq + tm[:, None] * dq) / r
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        back = np.where(nrm[:, 1] > 0.15, 0.10, 0.85) * (0.6 + 0.4 * np.clip(nrm[:, 1], 0, 1) + 0.25 * np.clip(-nrm[:, 1], 0, 1))
        km = np.exp(-LOSS * tm[:, None])
        c[on] = (back[:, None] * km + VEIL * (1 - km))[on]
        kd = np.where(on, MARK, kd)
        if on.any():
            xs = o[i][on][:, 0]
            info["marker_cm"] = 100 * (xs.max() - xs.min() + wide / w)
    c[edge] = c[edge] * 0.5 + 0.5 * np.array([.75, 1.0, 1.0])
    kd = np.where(edge, RIM, kd)
    img[i], kind[i] = c, kd
    cut = max(0.0, (mid[1] - tall / 2) - (rc[1] - r0))
    info["circle_shown"] = 1 - cut / a.ring
    return np.clip(img, 0, 1).reshape(h, w, 3), kind.reshape(h, w), info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=800)
    ap.add_argument("--ring", type=float, default=RING)
    ap.add_argument("--glass", type=float, default=0.0, help="across; default keeps its share of the ring")
    ap.add_argument("--bulge", type=float, default=BULGE)
    ap.add_argument("--deep", type=float, default=RIM_DEEP)
    ap.add_argument("--marker", action="store_true", help="a bird-sized grey body 1 m out in each window, and its size on the TV")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    a.glass = a.glass or a.ring * GLASS / RING
    tvs, _ = panes()
    shots = []
    for name, side in (("south-screen", "left TV (south)"), ("north-screen", "right TV (north)")):
        pane = tvs[name]
        img, kind, info = window(pane, a)
        share = {k: float((kind == n).mean()) for n, k in enumerate(KINDS)}
        water = sum(share[k] for k in ("floor", "open water", "surface", "set", "marker"))
        print(f"{side}: eye {np.round(pane['eye'] - np.array([pane['mid'][0], pane['mid'][1], 0]), 3)} from the pane's middle; "
              f"{info['circle_shown']:.0%} of the circle's height on the TV")
        print("   of the whole picture: " + ", ".join(f"{k} {share[k]:.1%}" for k in KINDS if share[k] or k != "marker")
              + f"; through the glass {water:.1%}")
        print("   of what is through the glass: " + ", ".join(f"{k} {share[k] / water:.0%}" for k in ("floor", "open water", "surface", "set")))
        lk = info["looks"]
        print(f"   in the water it looks {lk[0]:.0f} deg up, {lk[1]:.0f} down, {-lk[2]:.0f} left, {lk[3]:.0f} right; straight through the middle goes "
              f"{abs(info['sight']):.0f} deg to the {'left' if info['sight'] < 0 else 'right'}")
        if info["marker_cm"]:
            print(f"   a {BIRD[0] * 100:.0f} cm bird side-on, 1 m out, is drawn {info['marker_cm']:.0f} cm long on the TV")
        shots.append((side, img))
    h, w = shots[0][1].shape[:2]
    gap, foot = 16, 34
    sheet = Image.new("RGB", (2 * w + gap, h + foot), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    for n, (side, img) in enumerate(shots):
        sheet.paste(Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8)), (n * (w + gap), 0))
        draw.text((n * (w + gap) + 8, h + 10), f"{side}: ring {a.ring:.2f} m, dome {a.bulge:.2f}, rim {a.deep:.2f} m deep", fill=(210, 210, 210))
    out = Path(a.out) if a.out else renders() / "penguins_sketch.jpg"
    sheet.save(out, quality=92)
    print(out)


if __name__ == "__main__":
    main()

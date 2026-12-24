"""The penguin pool's window as plain grey solids through both real TVs, without Unreal: for composing the view. About 12 s of processor at
--width 640, 30 s at 960 (minutes of waiting on a crowded PC).

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.penguins_sketch [--marker] [--bulge 1.0] [--ring 0.9] [--out sketch.jpg]

One pool behind the wall, a round window for each TV (docs/AQUARIUM_VIEWS.md, `penguins`). Each ray leaves the eye of somebody standing in front of
that TV (aquarium/service/panes.py with the scene file's `eye`: life size, nothing copied), crosses the TV's surface, and either stops on the dark rock or the pale rim, or runs
down the bore to the glass, bends there (air to water at a dome: Snell, the acrylic's thickness left out) and goes on through the pool to its
floor, rocks, walls or the surface from below. Water by distance. Prints each window's shares of the picture.

Metres. x to the viewer's right, 0 midway between the TVs; y up, 0 the TVs' middle; the TV's surface is z = 0 and the pool is behind it.
The layout's numbers are in aquarium/scene/penguins.json (`eye`, `window`, `set`); the pool itself is aquarium/service/world/penguins_set.py.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from aquarium.service import views
from aquarium.service.world import base
from aquarium.service.world import penguins_set as PS
from aquarium.service.world.penguins_set import dome                    # noqa: F401  the glass's bend, where the world keeps it
from aquarium.tools.common import renders

# Every number of the layout is in aquarium/scene/penguins.json (`eye`, `window`, `set`): the birds live in what is drawn here.
SCENE = base.read("penguins")
_W, _S = SCENE["window"], SCENE["set"]
EYE_BACK, EYE_DROP, STRENGTH = (SCENE["eye"][k] for k in ("back", "drop", "strength"))      # somebody standing in front of that TV (owner, 24 Dec, 09:35)
RING, BULGE, RING_TOP, RIM_DEEP, GLASS = (_W[k] for k in ("ring", "bulge", "ring_top", "rim_deep", "glass"))
GRILLE = _S["grille"]
READ = 9.0             # metres of water through which a thing still reads as itself (nearly half its green left): beyond, it counts as open water
LOSS, VEIL = np.array(_S["loss"]), np.array(_S["veil"])      # of a thing's own light, per metre; what the water itself sends back
BIRD = (0.65, 0.20, 0.18)                   # the marker: a Humboldt's length, depth and breadth


def panes() -> tuple[dict[str, dict], None]:
    """Each TV's window at life size, from aquarium/service/panes.py and nothing else: {"eye", "ll", "lr", "ul", "mid", "width", "height"}."""
    return PS.panes_of(SCENE), None


KINDS = ("rock wall", "rim", "floor", "open water", "surface", "set", "marker")
ROCKWALL, RIM, FLOORK, OPEN, SURF, SET, MARK = range(7)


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


def shade(pool, o, d, t, hit):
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
    gc = np.array([*rc, -a.deep])                                                  # the glass stands straight behind it: the rim is even all round
    pool = PS.Pool({**SCENE, "window": {**_W, "rim_deep": a.deep}}, gc[1])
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
    col = rim[:, None] * np.array([.80, .97, 1.0]) * np.where(stain[:, None], np.array([.92, .80, .68]), 1.0)      # faint here: in grey a full one reads as an eyebrow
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
    info["far"] = np.zeros(len(u))                                                  # metres from the glass to the first thing, or to the surface
    info["far"][i] = np.where(top, ts, np.where(hit, t, 60.0))
    info["far"] = info["far"].reshape(h, w)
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

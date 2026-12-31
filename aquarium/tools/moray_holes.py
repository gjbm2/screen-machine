"""Look for holes for the moray in the built reef, prove them, and write aquarium/scene/moray.json. After every new layout:

    python -m aquarium.tools.moray_holes --work <folder> [--mesh moray.glb] [--not l3,r5]       (about 20 minutes on a busy PC; the reef is
                                                                                               kept in <folder> for the next time)
It reads the meshes that are drawn (reef_near.py), a hand's breadth at a time, since the animals' grid cannot tell a hole from a wall.
A hole is a place in a real window, 1.1 to 4.4 m behind the glass, where
  - rock or coral stands on nearly all sides across, 12 cm or less away, and it is dark a few centimetres in;
  - the body has a way in for some centimetres, and from there back every bit of it is behind something, 1.5 cm at least, in every posture:
    nothing cut can show;
  - before it there is room for head and neck without touching anything: how far aside, up and down is measured, posture by posture;
  - the head is in the picture, and most of it is seen.
"""
from __future__ import annotations

import argparse
import json
import math
import pickle
from pathlib import Path

import numba as nb
import numpy as np
from PIL import Image

from aquarium.service.world import moray as W
from aquarium.tools import moray_shape as M
from aquarium.tools.common import workspace
from aquarium.tools.reef_near import BIG, Lens, Near, Shot, Solid, Sunlight, _fan, picture, window_view

NEAR_M, FAR_M = 1.1, 4.4
SCREENS = {"l": "devtest-l", "r": "devtest-r"}
BOX = {"l": ((-9.0, -1.35, -5.2), (-1.6, 1.9, -0.3)), "r": ((1.6, -1.35, -5.2), (9.0, 1.9, -0.3))}
PIX = (1920, 1080)
OUTS = np.array([0.02, 0.05, 0.08, 0.11, 0.14, 0.17, 0.20, 0.24, 0.28, 0.32, 0.36])


class Window:
    """One window's reef, worked out once and kept."""

    def __init__(self, work: Path, side: str):
        self.side, f = side, lambda n: work / f"{n}_{side}"         # noqa: E731
        p = f("near").with_suffix(".pkl")
        if p.exists():
            self.near = None
        else:
            self.near = Near(*BOX[side])
            pickle.dump(self.near, open(p, "wb"), 4)
        if not f("solid").with_suffix(".npz").exists():
            s = Solid(self.near)
            np.savez(f("solid").with_suffix(".npz"), dist=s.dist, lo=s.lo, h=s.h)
        q = np.load(f("solid").with_suffix(".npz"))
        self.solid = Solid.__new__(Solid)
        self.solid.dist, self.solid.lo, self.solid.h = q["dist"], q["lo"], float(q["h"])
        if not f("shot").with_suffix(".npz").exists():
            self.near = self.near or pickle.load(open(p, "rb"))
            sun = Sunlight(self.near)
            np.savez(f("sun").with_suffix(".npz"), depth=sun.depth.astype(np.float32))
            sh = Shot(self.near, self.solid, sun, window_view(SCREENS[side]), PIX)
            np.savez(f("shot").with_suffix(".npz"), z=sh.z.astype(np.float32), who=sh.who, open=sh.open.astype(np.float32), rgb=sh.rgb.astype(np.float32))
            Image.fromarray(picture(sh.rgb)).save(work / f"win_{side}.png")
        self.z = np.load(f("shot").with_suffix(".npz"))["z"].astype(np.float64)
        self.z[self.z > 1e8] = BIG
        self.lens = Lens(window_view(SCREENS[side]), PIX)

    def seen(self, p: np.ndarray, slack: float = 0.0) -> np.ndarray:
        """1 seen, 0 behind something (by more than slack), -1 outside the picture."""
        q, d = self.lens.project(p)
        x, y = np.floor(q[..., 0]).astype(int), np.floor(q[..., 1]).astype(int)
        inside = (x >= 0) & (y >= 0) & (x < PIX[0]) & (y < PIX[1])
        z = self.z[np.clip(y, 0, PIX[1] - 1), np.clip(x, 0, PIX[0] - 1)]
        return np.where(inside, (d < z + slack).astype(int), -1)


# ---------------------------------------------------------------------------------------------------- places

@nb.njit(cache=True)
def _dist(dist, lo, h, x, y, z):
    i, j, k = int((x - lo[0]) / h), int((y - lo[1]) / h), int((z - lo[2]) / h)
    if 0 <= i < dist.shape[0] and 0 <= j < dist.shape[1] and 0 <= k < dist.shape[2]:
        return dist[i, j, k]
    return 0.0


@nb.njit(cache=True)
def _seen(px, py, pz, e, n, d, ll, x, y, zb, slack):
    rx, ry, rz = px - e[0], py - e[1], pz - e[2]
    dep = -(rx * n[0] + ry * n[1] + rz * n[2])
    if dep < d:
        return 1
    k = d / dep
    hx, hy, hz = rx * k + e[0] - ll[0], ry * k + e[1] - ll[1], rz * k + e[2] - ll[2]
    u = (hx * x[0] + hy * x[1] + hz * x[2]) / (x[0] ** 2 + x[1] ** 2 + x[2] ** 2)
    v = 1 - (hx * y[0] + hy * y[1] + hz * y[2]) / (y[0] ** 2 + y[1] ** 2 + y[2] ** 2)
    if u < 0 or v < 0 or u >= 1 or v >= 1:
        return -1
    return 1 if dep < zb[int(v * zb.shape[0]), int(u * zb.shape[1])] + slack else 0


@nb.njit(cache=True)
def _search(at, dist, lo, h, ways, e, n, d, ll, x, y, zb):
    out = []
    for m in range(len(at)):
        px, py, pz = at[m]
        tx, ty, tz = e[0] - px, e[1] - py, e[2] - pz
        L = math.sqrt(tx * tx + ty * ty + tz * tz)
        best, way, sides, deep_ = 0.0, -1, 0.0, 0.0
        for a in range(len(ways)):
            dx, dy, dz = ways[a]
            face = (dx * tx + dy * ty + dz * tz) / L
            if face < 0.05:
                continue
            ok = True
            for s in (0.03, 0.06, 0.09, 0.12, 0.16, 0.20, 0.25, 0.30):          # room before it
                if _dist(dist, lo, h, px + dx * s, py + dy * s, pz + dz * s) < (0.035 if s < 0.07 else 0.045):
                    ok = False
                    break
            if not ok:
                continue
            ux, uy, uz = -dy * dx, 1 - dy * dy, -dy * dz
            q = math.sqrt(ux * ux + uy * uy + uz * uz) + 1e-9
            ux, uy, uz = ux / q, uy / q, uz / q
            rx, ry, rz = dy * uz - dz * uy, dz * ux - dx * uz, dx * uy - dy * ux
            for s in (0.09, 0.12, 0.16, 0.21, 0.27, 0.34, 0.42, 0.52, 0.62):    # behind it, out of sight all round
                for w in range(8):
                    c, g = math.cos(w * math.pi / 4) * 0.04, math.sin(w * math.pi / 4) * 0.036
                    if _seen(px - dx * s + rx * g + ux * c, py - dy * s + ry * g + uy * c, pz - dz * s + rz * g + uz * c, e, n, d, ll, x, y, zb, 0.015) == 1:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                continue
            shut = 0.0
            for w in range(16):                                                 # what stands across, on how many sides
                c, g = math.cos(w * math.pi / 8), math.sin(w * math.pi / 8)
                for s in (0.03, 0.045, 0.06, 0.075, 0.09, 0.105, 0.12):
                    if _dist(dist, lo, h, px - dx * .02 + (rx * g + ux * c) * s, py - dy * .02 + (ry * g + uy * c) * s, pz - dz * .02 + (rz * g + uz * c) * s) < 0.012:
                        shut += 1 / 16
                        break
            deep = 0.0
            while deep < 0.4 and _dist(dist, lo, h, px - dx * deep, py - dy * deep, pz - dz * deep) > 0.02:
                deep += h
            if shut < 0.72 or deep < 0.10:                                      # a dent in the rock is no hole
                continue
            worth = shut * (0.4 + 0.6 * face) * (0.4 + min(deep, 0.25) / 0.25 * .6) / L * 3
            if worth > best:
                best, way, sides, deep_ = worth, a, shut, deep
        if way >= 0:
            out.append((best, m, way, sides, deep_))
    return out


def places(w: Window, many: int) -> list[dict]:
    from scipy import ndimage
    s, L = w.solid, w.lens
    lab, _ = ndimage.label(s.dist > 0.030)                      # where a neck fits, joined to the open water
    free = lab == np.bincount(lab.ravel())[1:].argmax() + 1
    at = s.centre(np.argwhere(free & (s.dist < 0.075)))
    at = at[(at[:, 2] < -NEAR_M) & (at[:, 2] > -FAR_M)]
    q, _ = L.project(at)
    at = at[(q[:, 0] > 0.025 * PIX[0]) & (q[:, 0] < 0.975 * PIX[0]) & (q[:, 1] > 0.03 * PIX[1]) & (q[:, 1] < 0.97 * PIX[1])]
    at = at[w.seen(at) == 1]
    at = at[np.random.default_rng(0).random(len(at)) < 0.3]     # a centimetre apart they are all the same hole
    ways = _fan(120)
    ways = np.concatenate([ways, ways * [1, -1, 1]])
    ways = ways[np.abs(ways[:, 1]) < 0.62]                      # it leans out of a wall; it does not stand on its tail
    found = _search(at, s.dist, s.lo, s.h, ways, L.e, L.n, L.d, L.ll, L.x, L.y, w.z)
    found.sort(reverse=True)
    out: list[dict] = []
    for score, m, a, shut, deep in found:
        p, d = at[m], ways[a]
        if any(np.linalg.norm(p - o["lip"]) < 0.16 for o in out):
            continue
        dark = s.openness([p - d * 0.02, p - d * 0.06, p - d * 0.12])
        if dark[1] > 0.32:
            continue
        out.append(dict(lip=p, way=d, shut=round(float(shut), 2), deep=round(float(deep), 2), dark=dark.round(2).tolist(), score=float(score)))
        if len(out) == many:
            break
    return out


# ---------------------------------------------------------------------------------------------------- proof

def few(body) -> tuple:
    """Enough of the mesh to ask where the animal is: every eighth vertex, and the whole of the cut end."""
    k = np.unique(np.r_[np.arange(0, len(body.v), 8), np.flatnonzero(body.v[:, 0] < -49.5)])
    return body.v[k], body.jaw[k]


def place(hole: W.Hole, v, jaw, out, yaw, pitch, bend=(0, 0, 0), gape=0.24):
    """The mesh in the world in this posture, and how far before the lip each vertex is, m."""
    p, _, before = M.pose(v, jaw, out * W.U, bend, (hole.lean[0] - yaw, hole.lean[1] - pitch), gape, -1.0)
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    f = hole.f * (cp * cy) + hole.r * (cp * sy) + hole.u * sp
    r, u = hole.r * cy - hole.f * sy, hole.u * cp - (hole.f * cy + hole.r * sy) * sp
    return hole.lip + (p[:, :1] * f + p[:, 1:2] * r + p[:, 2:] * u) / W.U, before / W.U


def fits(w: Window, hole, v, jaw, out, yaw, pitch, bend=(0, 0, 0)) -> bool:
    """Nothing touched outside, nothing cut in sight."""
    q, before = place(hole, v, jaw, out, yaw, pitch, bend)
    away = before > 0.075                                       # nearer the lip it may lie against the rock, as they do
    if away.any() and (w.solid.at(q[away]) < 0.004).any():
        return False
    if (q[:, 2] > -0.25).any():
        return False
    back = before < -0.10
    return not (w.seen(q[back], 0.012) == 1).any()


def box(ok: np.ndarray, ys, ps):
    """The largest box of yaw and pitch, all of it possible, with its middle not far from straight on."""
    best, most = None, 0.0
    for a in range(len(ys)):
        for b in range(a, len(ys)):
            for c in range(len(ps)):
                for d in range(c, len(ps)):
                    if not ok[a:b + 1, c:d + 1].all():
                        break
                    wide, high = ys[b] - ys[a] + 0.05, ps[d] - ps[c] + 0.05
                    worth = min(wide, 0.9) * min(high, 0.6) * math.exp(-((ys[a] + ys[b]) ** 2 + (ps[c] + ps[d]) ** 2) / 1.5)
                    if worth > most:
                        best, most = (ys[a], ys[b], ps[c], ps[d]), worth
    return best


def prove(w: Window, c: dict, v, jaw, near_objects) -> dict | None:
    """The hole with its measured freedom, or None."""
    h = W.Hole(dict(lip=c["lip"], way=c["way"], most=0.3, aim=[[0, 0, 0, 0, 0]]))
    for inside in (-0.08, -0.10, -0.119):                       # drawn in as far as that, not a bit of it shows
        q, _ = place(h, v, jaw, inside, 0, 0)
        hidden = w.seen(q, 0.004) != 1
        if hidden.mean() > 0.985:
            break
    ys, ps = np.arange(-0.7, 0.71, 0.14), np.arange(-0.48, 0.49, 0.12)
    rows = []
    for out in OUTS:
        ok = np.array([[fits(w, h, v, jaw, out, y, p) for p in ps] for y in ys])
        b = box(ok, ys, ps)
        if b is None:
            break
        rows.append([float(out), *(round(float(x), 3) for x in b)])
    if len(rows) < 6:                                           # 17 cm at least: the head and a hand of neck
        return None
    most = rows[-1][0]
    rest = min(0.19, 0.72 * most)
    h.most, h.table, h.rest = most, rows, rest
    lo, hi, dn, up = h.limits(rest)
    y0, p0 = (lo + hi) / 2, (dn + up) / 2
    free = lambda t, n: all(fits(w, h, v, jaw, o, y, p, (0, t, n)) for o in (rest, 0.8 * most) for y in (0.5 * (lo + y0), 0.5 * (hi + y0)) for p in (p0,))    # noqa: E731
    lim = {}
    for key, steps, at in (("turn", (1.0, 0.8, 0.6, 0.4, 0.25), 0), ("nod", (0.55, 0.4, 0.25, 0.12), 1)):
        lim[key] = [next((round(s * a, 2) for a in steps if free(*((s * a, 0.0) if at == 0 else (0.0, s * a)))), 0.0) for s in (-1, 1)]
    q, before = place(h, v, jaw, rest, y0, p0)
    head = before > rest - 0.15
    shown = float((w.seen(q[head], 0.03) == 1).mean())          # the near half of it hides the other by itself: asked with room for that
    xy, z = w.lens.project(q[head].mean(0))
    if shown < 0.6 or not (0.02 * PIX[0] < xy[0] < 0.98 * PIX[0] and 0.02 * PIX[1] < xy[1] < 0.98 * PIX[1]):
        return None
    at = np.asarray(c["lip"], float)
    near = sorted((float(np.linalg.norm(np.array(p) - at)), n, *p) for n, p in near_objects)[:12]
    aim = np.array(rows)
    freedom = float(np.mean([(r[2] - r[1]) * (r[4] - r[3]) for r in rows[3:]]))
    face = float(np.dot(h.f, (w.lens.e - at) / np.linalg.norm(w.lens.e - at)))
    size = 1080 / 1.485 * w.lens.d / float(z)                   # pixels a metre at 1080 lines
    worth = c["shut"] * (0.6 + 0.4 * min(c["deep"] / 0.25, 1)) * shown * (1.1 - c["dark"][1]) * (0.35 + min(freedom, 0.35)) * size ** 1.0 / 100 * (0.7 + 0.3 * math.sin(max(math.acos(np.clip(face, -1, 1)), 0.0)))
    return dict(screen=SCREENS[w.side], lip=[round(float(x), 4) for x in at], way=[round(float(x), 4) for x in h.f], lean=[0.0, 0.0], most=most, rest=round(rest, 3),
                **{"in": inside}, aim=aim.tolist(), **lim, near=[[n, *(round(x, 3) for x in p)] for _, n, *p in near],
                proof=dict(sides=c["shut"], deep_m=c["deep"], open_in_2_6_12_cm=c["dark"], head_seen=round(shown, 2), pixel=[int(x) for x in xy], behind_glass_m=round(float(z - w.lens.d), 2),
                           hidden_when_in=round(float(hidden.mean()), 3), faces_us=round(face, 2)), worth=round(worth, 3))


def main() -> None:
    from aquarium.tools.moray_view import Body
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--mesh", type=Path, required=True)
    ap.add_argument("--places", type=int, default=45)
    ap.add_argument("--keep", type=int, default=4, help="holes a window")
    ap.add_argument("--not", dest="veto", default="", help="holes that did not look right in moray_view's pictures: x,y pixels, e.g. l1509/885")
    ap.add_argument("--out", type=Path, default=W.HOLES)
    a = ap.parse_args()
    made = json.loads((workspace() / "scene" / "reef.json").read_text())["objects"]
    objects = [(o["asset"].rsplit("/", 1)[-1], [o["unreal"]["location_cm"][1] / 100, o["unreal"]["location_cm"][2] / 100, -o["unreal"]["location_cm"][0] / 100])
               for o in made if o["role"] not in ("rock", "sand")]
    v, jaw = few(Body(a.mesh))
    veto = [(q[0], *map(int, q[1:].split("/"))) for q in a.veto.split(",") if q]
    kept = []
    for side in BOX:
        w = Window(a.work, side)
        f = a.work / f"places_{side}.pkl"
        found = pickle.load(open(f, "rb")) if f.exists() else places(w, a.places)
        pickle.dump(found, open(f, "wb"))
        good = [h for h in (prove(w, c, v, jaw, objects) for c in found) if h]
        good.sort(key=lambda h: -h["worth"])
        mine: list = []
        for h in good:
            x, y = h["proof"]["pixel"]
            if len(mine) < a.keep and not any(s == side and abs(x - i) + abs(y - j) < 25 for s, i, j in veto) \
                    and all(math.dist(h["lip"], o["lip"]) > 0.45 for o in mine):
                mine.append(h)
                print(side, h["proof"], "worth", h["worth"], "most", h["most"], "in", h["in"], "turn", h["turn"], "nod", h["nod"], "aim at rest", W.Hole(h).limits(h["rest"]), flush=True)
        print(side, len(found), "places,", len(good), "proved,", len(mine), "kept", flush=True)
        kept += mine
    a.out.write_text(json.dumps({"about": "made by aquarium/tools/moray_holes.py from the built reef; do not edit", "holes": kept}, indent=1) + "\n")


if __name__ == "__main__":
    main()

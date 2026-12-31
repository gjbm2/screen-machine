"""The terrarium's river turtles, run by themselves and looked at (24 Dec 2026). The turtle itself, its body and its urges, lives in
aquarium/service/world/terrarium_turtle.py since the world stage: read that file's header for how it moves. Here: short casts for a trial, the trace, the trace in
words, stick figures, the chatter check, and the grey shape that the films draw.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion trace OUT.npz [seconds] [cast] [seed]    # run a cast, keep 30 states a second
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion tell OUT.npz [every]                     # the trace in words
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion sticks OUT.npz PIC.jpg [who] [t0] [t1] [cols] [rows]   # stick figures from the side
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_motion chatter OUT.npz                          # do its reflexes chatter (the plan's check)

Frames and sizes: as terrarium_turtle.py's (each enclosure's own frame; shell lengths unless metres are said).
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import terrarium_set as T
from aquarium.service.world import terrarium_turtle as TT
from aquarium.service.world.terrarium_turtle import (AZ0, AZ1, CON, DOME, FEET, FLOOR_Y, HEAD, HEAD_AT, HIP, LEG, N_STA, NECK, NECK_AT, PER, RIM_Y, SIDE, STA,      # noqa: F401
                                                     STA_DS, STA_MID, STA_TALL, STA_WIDE, TOUCH, WIDE, clip, wrap, yawed)
from aquarium.tools import terrarium_sketch as S

CASTS = {
    # each: (room 0 south / 1 north, where: u, metres above the waterline or None (on what is there), metres behind the glass, yaw in degrees, urge, shell in metres)
    "climb": [(0, -.68, -.06, .38, 80.0, "bask", .36)],
    "two": [(0, -.68, -.06, .38, 80.0, "bask", .36), (0, .52, None, .456, 82.0, "lie", .32)],
    "swim": [(1, -.45, -.13, .30, 80.0, "roam", .36)],
    "beach": [(1, .02, -.12, .24, 70.0, "bask", .32)],
    "clip": [(0, -.68, -.06, .38, 80.0, "bask", .36), (0, .52, None, .456, 82.0, "lie", .32), (1, .02, -.12, .24, 70.0, "bask", .32), (1, -.45, -.12, .22, 80.0, "roam", .33)],
}


class World:
    """One cast in the scene's two sets, with the scene's urges. step(): a sixtieth of a second."""

    def __init__(self, cast="climb", seed=5, **numbers):
        """`numbers`: any of the turtle's KNOBS by name, to try another value without compiling again."""
        rows = CASTS[cast] if isinstance(cast, str) else cast
        self.wl = T.level(S.SCENE, 2 * S.HALF_H)
        pools = [TT.Pool(T.Enclosure(t, self.wl), S.HALF_W) for t in S.SCENE["tanks"]]
        urges = next(s for s in S.SCENE["species"] if s["name"] == "turtle")["urges"]
        self.t_ = TT.Turtles(pools, [t["turtles"] for t in S.SCENE["tanks"]], [r[0] for r in rows], [r[6] for r in rows], [r[1:6] for r in rows], urges, seed, **numbers)
        self.n, self.room, self.L, self.swim, self.s = self.t_.n, self.t_.room, self.t_.L, self.t_.swim, self.t_.s

    def step(self):
        self.t_.tick()

    def keep(self):
        """What a film and a check need of this moment."""
        t, s, sw = self.t_, self.s, self.swim
        P = sw.X[:, None] + np.einsum("nij,nkj->nki", sw.R, t.p.r.reshape(self.n, PER, 3)[:, :CON])
        out = {"X": sw.X, "R": sw.R, "xi": sw.xi, "foot": s["q"], "P": P, "out": t.nerve[:, 6], "look": t.look, "go": t.nerve[:, 0], "turn": t.nerve[:, 1], "leg": s["state"]}
        out.update({k: s[k] for k in ("az", "spread", "under", "load", "effort", "pull", "grounded", "why")})
        return {k: np.array(v, copy=True) for k, v in out.items()}


def run(seconds=30.0, cast="climb", seed=5, fps=30, **numbers):
    """Run the world and keep `fps` states a second."""
    w = World(cast, seed, **numbers)
    kept = []
    for _ in range(int(round(seconds * fps))):
        for _ in range(60 // fps):
            w.step()
        kept.append(w.keep())
        if not np.isfinite(w.swim.X).all():
            print("it blew up at", w.t_.t)
            break
    return dict({k: np.array([s[k] for s in kept]) for k in kept[0]}, fps=fps, room=w.room, L=w.L, wl=w.wl)


def degrees(R):
    """Yaw, pitch and roll (right side up) of a frame, degrees."""
    f = -R[:, 2]
    return np.degrees([np.arctan2(f[0], -f[2]), np.arcsin(clip(f[1], -1, 1)), np.arcsin(clip(R[1, 0], -1, 1))])


def tell(d, every=1.0):
    fps, wl = int(d["fps"]), float(d["wl"])
    for i in range(len(d["L"])):
        print(f"turtle {i}, room {d['room'][i]}, shell {d['L'][i]:.2f} m")
        for k in range(0, len(d["X"]), max(int(fps * every), 1)):
            X, (yaw, pitch, roll) = d["X"][k, i], degrees(d["R"][k, i])
            print(f" {k / fps:5.1f} s u {X[0]:+.3f} up {X[1] - wl:+.3f} back {-X[2]:.3f} yaw {yaw:+4.0f} pitch {pitch:+3.0f} roll {roll:+3.0f} {np.linalg.norm(d['xi'][k, i, :3]) * 100:4.1f} cm/s "
                  f"under {d['under'][k, i]:.2f} go {d['go'][k, i]:.1f} {''.join('.rH'[x] for x in d['leg'][k, i])} load {' '.join('%.1f' % x for x in d['load'][k, i])} eff {d['effort'][k, i]:.2f} rests {d['grounded'][k, i]} let go {d['why'][k, i]}")


def chatter(d, i=0, t0=5.0, t1=25.0):
    """The plan's check: over a steady stretch, the share of samples in which the step-to-step change reverses sign (over 10 to 20 % is chatter)."""
    a, b = int(t0 * d["fps"]), int(t1 * d["fps"])
    rev = lambda v: float(np.mean((np.diff(v[1:], axis=0) * np.diff(v[:-1], axis=0) < 0) & (np.abs(np.diff(v[1:], axis=0)) > 1e-4)))      # noqa: E731
    print("turning", " ".join(f"{rev(d['xi'][a:b, i, 3 + c]):.0%}" for c in range(3)), " turn asked", f"{rev(d['turn'][a:b, i]):.0%}", " neck", f"{rev(d['look'][a:b, i, 0]):.0%}")


def sticks(d, out, who=0, t0=0.0, t1=None, cols=6, rows=4, sc=430.0, cw=330, ch=200):
    """One turtle from the glass side, the camera still, with the solids it is among cut where its middle line runs, and the waterline."""
    from PIL import Image, ImageDraw
    fps, wl, L = int(d["fps"]), float(d["wl"]), float(d["L"][who])
    pool = TT.Pool(T.Enclosure(S.SCENE["tanks"][int(d["room"][who])], wl), S.HALF_W)
    n = len(d["X"])
    k0, k1 = int(t0 * fps), n - 1 if t1 is None else min(int(t1 * fps), n - 1)
    ks = np.linspace(k0, k1, cols * rows).astype(int)
    mid = float((d["X"][ks, who, 0].min() + d["X"][ks, who, 0].max()) / 2)
    sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    lp, lq = np.polyfit(d["X"][ks, who, 0], d["X"][ks, who, 2], 1) if np.ptp(d["X"][ks, who, 0]) > .05 else (0.0, float(d["X"][ks, who, 2].mean()))
    gx, gy = np.meshgrid(mid + (np.arange(cw // 3) * 3 + 1.5 - cw / 2) / sc, wl + (ch * .62 - np.arange(ch // 3 + 1) * 3 - 1.5) / sc)
    solid = (pool.touch(np.stack([gx.ravel(), gy.ravel(), lp * gx.ravel() + lq], 1), hard=False)[0] > 0).reshape(gx.shape)
    back = np.zeros((ch, cw, 3), np.uint8) + 22
    back[np.repeat(np.repeat(solid, 3, 0), 3, 1)[:ch, :cw]] = (92, 78, 56)
    for q, k in enumerate(ks):
        X, R = d["X"][k, who], d["R"][k, who]
        ox, oy = (q % cols) * cw, (q // cols) * ch
        sheet.paste(Image.fromarray(back), (ox, oy))
        to = lambda p: (ox + cw / 2 + (p[0] - mid) * sc, oy + ch * .62 - (p[1] - wl) * sc)      # noqa: E731
        w = lambda p: X + R @ np.asarray(p, float)                                              # noqa: E731
        dr.line([ox, oy + ch * .62, ox + cw, oy + ch * .62], fill=(70, 110, 170))
        dome = [w(np.array([0, RIM_Y + DOME * np.sin(a), -.5 * np.cos(a)]) * L) for a in np.linspace(0, np.pi, 13)]
        dr.line([to(p) for p in dome + [w(np.array([0, FLOOR_Y, .4]) * L), w(np.array([0, FLOOR_Y, -.4]) * L), dome[0]]], fill=(225, 225, 225), width=2)
        dr.line([to(w(np.array([-.38, RIM_Y, 0]) * L)), to(w(np.array([.38, RIM_Y, 0]) * L))], fill=(120, 120, 160))
        look = d["look"][k, who]
        nd = np.array([np.sin(look[0]) * np.cos(look[1]), np.sin(look[1]), -np.cos(look[0]) * np.cos(look[1])])
        dr.line([to(w(NECK_AT * L)), to(w((NECK_AT + nd * (d["out"][k, who] * NECK + HEAD)) * L))], fill=(240, 200, 120), width=4)
        for j in range(4):
            col = ((255, 120, 120), (255, 220, 90), (120, 255, 120))[int(d["leg"][k, who, j])]
            dr.line([to(w(HIP[j] * L)), to(w(d["foot"][k, who, j]))], fill=col, width=3 if j % 2 else 1)
        dr.text((ox + 4, oy + 3), f"{k / fps:.1f}s go {d['go'][k, who]:.1f} eff {d['effort'][k, who]:.1f} roll {degrees(R)[2]:.0f}", fill=(235, 235, 235))
    sheet.save(out, quality=88)
    print(out)


# ---------------------------------------------------------------------------------------------------------------- the grey shape

def _ring_faces(a, b, n):
    """Faces between two rings of n points starting at indices a and b."""
    j = np.arange(n)
    k = (j + 1) % n
    return np.concatenate([np.stack([a + j, a + k, b + k], 1), np.stack([a + j, b + k, b + j], 1)])


def _tube(points, radii, n=8, up=(0.0, 1.0, 0.0)):
    """A tube through `points` (m, 3) with `radii` (m,), closed at both ends."""
    points, radii = np.asarray(points, float), np.asarray(radii, float)
    m = len(points)
    tang = np.gradient(points, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    side = np.cross(tang, up)
    bad = np.linalg.norm(side, axis=1) < 1e-3
    side[bad] = np.cross(tang[bad], (1.0, 0.0, 0.0))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(tang, side)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = (points[:, None] + radii[:, None, None] * (np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * other[:, None])).reshape(-1, 3)
    F = [_ring_faces(i * n, (i + 1) * n, n) for i in range(m - 1)]
    P = np.concatenate([P, points[:1], points[-1:]])
    j = np.arange(n)
    F.append(np.stack([np.full(n, m * n), (j + 1) % n, j], 1))
    F.append(np.stack([np.full(n, m * n + 1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n], 1))
    return P, np.concatenate(F)


def _blob(centre, axes, nu=10, nv=6):
    """An ellipsoid: `axes` (3, 3), its half axes as columns."""
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    Q = np.stack([np.sin(v) * np.cos(u), np.sin(v) * np.sin(u), np.cos(v)], -1).reshape(-1, 3)
    F = [_ring_faces(i * nu, (i + 1) * nu, nu) for i in range(nv - 1)]
    return Q @ np.asarray(axes, float).T + centre, np.concatenate(F)


def _shell_mesh(nu=144):
    """The carapace and plastron, shell lengths: a low dome, widest a little behind the middle, a flat rim standing out all round (more at the back), the
    seams between its plates, a pale flat plate below. -> (points, faces, each face's grey)."""
    a = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    out = lambda k: np.stack([WIDE / 2 * k * np.cos(a) * (1 + .09 * np.sin(a)), 0 * a, .5 * (k ** .9) * np.sin(a)], 1)      # noqa: E731
    back = np.maximum(np.sin(a), 0)
    rings = []
    ks = np.array([(1.0, 0.0), (.955, .022), (.90, .052), (.86, .085), (.80, .118), (.73, .150), (.65, .180), (.56, .207), (.46, .230), (.35, .248), (.24, .260), (.12, .268)])
    fine = np.linspace(0, len(ks) - 1, 3 * len(ks) - 2)
    for k, y in np.stack([np.interp(fine, np.arange(len(ks)), ks[:, c]) for c in (0, 1)], 1):
        r = out(np.full(nu, k))
        r[:, 1] = RIM_Y + y * DOME / .27 - .016 * back * max(1 - y / .10, 0)          # the back rim sits a touch lower: flared
        rings.append(r)
    rings.reverse()
    low = out(np.full(nu, .93))
    low[:, 1] = RIM_Y - .022
    side = out(np.full(nu, .80))
    side[:, 1] = RIM_Y - .055
    bottom = out(np.full(nu, .72))
    bottom[:, 1] = FLOOR_Y
    rings += [low, side, bottom]
    P = np.concatenate(rings + [[[0, RIM_Y + DOME, 0.0]], [[0, FLOOR_Y, 0.0]]])
    m = len(rings)
    F = [_ring_faces(i * nu, (i + 1) * nu, nu)[:, ::-1] for i in range(m - 1)]
    j = np.arange(nu)
    F.append(np.stack([np.full(nu, m * nu), j, (j + 1) % nu], 1))
    F.append(np.stack([np.full(nu, m * nu + 1), (m - 1) * nu + (j + 1) % nu, (m - 1) * nu + j], 1))
    F = np.concatenate(F)
    c = P[F].mean(1)
    for i in range(m - 1):                                                  # both halves of a small square take the same grey: clean seams
        a_, b_ = slice(2 * i * nu, (2 * i + 1) * nu), slice((2 * i + 1) * nu, (2 * i + 2) * nu)
        c[a_] = c[b_] = (c[a_] + c[b_]) / 2
    x, z, r = np.abs(c[:, 0]), c[:, 2], np.hypot(c[:, 0] / (WIDE / 2), c[:, 2] / .5)
    tone = np.full(len(F), SHELL)
    top = c[:, 1] > RIM_Y - .012
    seam = lambda v, at, w: (np.abs(v[:, None] - np.array(at)) < w).any(1)      # noqa: E731
    middle = x < .13
    dark = (middle & seam(z, (-.30, -.10, .11, .30), .008)) | (~middle & (r < .84) & seam(z, (-.21, .0, .21), .008)) | (np.abs(x - .13) < .008) & (r < .84) | (np.abs(r - .87) < .012)
    turn = np.degrees(np.arctan2(c[:, 2], c[:, 0])) % 15.0
    dark |= (r > .87) & (turn < 2.4)
    tone[top & (r > .87)] = SHELL * 1.35                                    # the plates of the rim
    tone[top & dark] = SHELL * .55
    tone[~top] = PLASTRON
    return P, F, tone


SHELL, PLASTRON, SKIN, CLAW = .42, .95, .60, .95              # how light each part is, of the film tool's ALBEDO: only so the parts read apart
_SHELL = _shell_mesh()


def mesh(L, foot, az, spread, out, look, up=(0.0, 1.0, 0.0)):
    """One turtle's grey shape in its body frame, metres: (points, faces, each face's grey). The shell is stiff; the neck, the legs and the feet are
    separate parts. `up`: which way is up, in its own frame: a turtle carries its head level however its shell hangs."""
    up = np.asarray(up, float)
    parts = [(_SHELL[0] * L, _SHELL[1], _SHELL[2])]
    skin = lambda pf, tone=SKIN: parts.append((pf[0], pf[1], np.full(len(pf[1]), tone)))      # noqa: E731
    nd = np.array([np.sin(look[0]) * np.cos(look[1]), np.sin(look[1]), -np.cos(look[0]) * np.cos(look[1])])
    base = NECK_AT * L + np.array([0, .005 * L, .07 * L])
    reach = (.05 + out * NECK) * L
    p1 = base + np.array([0, 0, -1.0]) * (.07 * L + reach * .15)
    p3 = p1 + (nd * .8 + np.array([0, 0, -.2])) * reach * .70
    hd = nd - .75 * (nd @ up) * up                                          # the head: along the neck, but nearer level
    hd /= max(np.linalg.norm(hd), 1e-9)
    p4 = p3 + (.6 * hd + .4 * nd) * .06 * L
    p2 = (p1 + p3) / 2 + (nd - hd) * .035 * L
    skin(_tube([base, p1, (p1 + p2) / 2 + (nd - hd) * .01 * L, p2, p3, p4], np.array([.125, .105, .088, .075, .066, .058]) * L, 12))
    side = np.cross(hd, up)
    side /= max(np.linalg.norm(side), 1e-9)
    crown = np.cross(side, hd)
    hc = p4 + hd * HEAD * .30 * L
    skin(_blob(hc, np.stack([side * .066 * L, crown * .053 * L, hd * HEAD * .50 * L], 1), 12, 8))
    skin(_blob(hc + (hd * HEAD * .36 + crown * .004) * L, np.stack([side * .036 * L, crown * .034 * L, hd * HEAD * .24 * L], 1)))
    for s_ in (-1, 1):
        skin(_blob(hc + (hd * HEAD * .22 + side * s_ * .047 + crown * .018) * L, np.eye(3) * .014 * L, 6, 5), .10)
    for j in range(4):
        fore = j < 2
        hip = HIP[j] * L + np.array([-SIDE[j] * .11, .0, .07 if fore else -.07]) * L       # the shoulder and hip joints are well inside the shell: a limb comes out of its corner
        f = np.asarray(foot[j], float)
        d = f - hip
        far = np.linalg.norm(d)
        l1 = max((LEG[j] + .06) * L * .53, far * .5 + 1e-4)         # two bones; the elbow goes out and back, the knee out and forward
        bend = np.sqrt(max(l1 ** 2 - (far / 2) ** 2, 0.0))
        pole = np.array([SIDE[j] * .6, .10, .55 if fore else -.55])
        pole -= (pole @ d) / max(far ** 2, 1e-9) * d
        pole /= max(np.linalg.norm(pole), 1e-9)
        knee = hip + d / 2 + pole * bend
        r = np.array([.085, .080, .066, .057, .052]) if fore else np.array([.105, .100, .078, .062, .054])
        skin(_tube([hip, (hip + knee) / 2, knee, (knee + f) / 2, f], r * L, 10))
        toe = d / max(far, 1e-9)
        lower = (f - knee) / max(np.linalg.norm(f - knee), 1e-9)
        toe = .5 * toe + .5 * lower
        toe /= max(np.linalg.norm(toe), 1e-9)
        face = np.array([SIDE[j] * np.cos(az[j]), 0.0, np.sin(az[j])])
        face -= (face @ toe) * toe
        face /= max(np.linalg.norm(face), 1e-9)
        wide = np.cross(toe, face)
        size = (.075 if fore else .095) * L
        half = size * (.62 + .35 * spread[j])
        skin(_blob(f + toe * size * .45, np.stack([wide * half, face * .026 * L, toe * size], 1), 10, 6))
        for c in np.linspace(-.75, .75, 5 if fore else 4):          # the claws: they show which way a foot holds
            at = f + toe * size * (1.28 - .35 * c * c) + wide * half * c
            skin(_tube([at, at + (toe + .25 * wide * c) * .024 * L, at + (toe + .3 * wide * c) * .046 * L], np.array([.009, .007, .002]) * L, 5), CLAW)
    tail = np.array([0, RIM_Y - .01, .47]) * L
    skin(_tube([tail, tail + np.array([0, -.01, .05]) * L, tail + np.array([0, -.02, .10]) * L], np.array([.040, .025, .006]) * L, 6))
    n0 = np.cumsum([0] + [len(p[0]) for p in parts])
    return np.concatenate([p[0] for p in parts]), np.concatenate([p[1] + n for p, n in zip(parts, n0)]), np.concatenate([p[2] for p in parts])


if __name__ == "__main__":
    a = sys.argv[1:]
    num = lambda k, v: float(a[k]) if len(a) > k else v      # noqa: E731
    if len(a) >= 2 and a[0] == "trace":
        import time
        t_ = time.time()
        d_ = run(num(2, 30.0), a[3] if len(a) > 3 else "climb", int(num(4, 5)))
        np.savez(a[1], **d_)
        print("wrote", a[1], "in %.1f s" % (time.time() - t_))
        tell(d_)
    elif len(a) >= 2 and a[0] == "tell":
        tell(dict(np.load(a[1])), num(2, 1.0))
    elif len(a) >= 2 and a[0] == "chatter":
        chatter(dict(np.load(a[1])))
    elif len(a) >= 3 and a[0] == "sticks":
        sticks(dict(np.load(a[1])), a[2], int(num(3, 0)), num(4, 0.0), num(5, None), int(num(6, 6)), int(num(7, 4)))
    else:
        raise SystemExit(__doc__)

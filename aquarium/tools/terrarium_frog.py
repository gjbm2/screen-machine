"""The terrarium's dart frog (Dendrobates tinctorius) as one soft skin over eleven bones (24 Dec 2026, stage "shapes"). From open photographs frog_023, _009,
_007 and _012 in <workspace>/assets/terrarium/references/photos/frog (credits in its rows.json).

    build()                  -> the mesh as it is made, legs half out: {"p": n x 3, "faces", "bone": n x 2, "share": n (of the second), "eye": n}
    pose(m, reach, crouch)   -> n x 3, in body lengths (snout to vent), x right, y up, z to the tail; the ground is at y = -GROUND while it sits
    colours(m, look)         -> n x 3 linear (look 0: black with two yellow lines and blue legs; 1: yellow with a black saddle), rough
`reach` is the record's `amp` (0 sitting .. 1 legs straight, in the air), `crouch` its `bend` (0 .. 1, low for the push and on landing). pose() is the shader: each point
follows two bones by its share, and the bones' places come from `skeleton`, a dozen lines of two-bone reaches. The colour is on the points (a pixel of the TV apart).
"""
from __future__ import annotations

import functools
import math

import numpy as np

from aquarium.tools.terrarium_draw import mix, ramp

GROUND = .27
TILT = math.radians(34)
THIGH, SHANK, FOOT, UPPER, FORE, HAND = .37, .36, .34, .20, .20, .17
STEP = .0088                                                    # the lattice it is cut from, body lengths
BODY = 0                                                        # bones: 0 body; then for each side: thigh, shank, foot, upper arm, forearm (with the hand)
_S = np.array([-.01, .03, .08, .15, .22, .32, .42, .55, .68, .80, .92, 1.0, 1.03])           # along the body from the snout
_W = np.array([.0, .070, .108, .144, .152, .148, .165, .190, .195, .170, .110, .045, .0])
_H = np.array([.0, .052, .078, .098, .108, .125, .145, .160, .155, .130, .085, .035, .0])


def _unit(v):
    return v / np.linalg.norm(v)


def _bend(a, b, la, lb, pole):
    """The middle joint of a limb from a to b, on the side of `pole`; b comes nearer if it is too far."""
    d = b - a
    far = min(np.linalg.norm(d), .985 * (la + lb))
    d = _unit(d)
    b = a + d * far
    x = (la * la - lb * lb + far * far) / (2 * far)
    n = pole - (pole @ d) * d
    return a + d * x + _unit(n) * math.sqrt(max(la * la - x * x, 0)), b


def skeleton(reach=0.0, crouch=0.0):
    """Each bone's (start, end, a side to it): 11 x 3 x 3."""
    r = float(ramp(0, 1, np.array(reach)))
    t = TILT * (1 - .8 * r)
    f, u = np.array([0, math.sin(t), -math.cos(t)]), np.array([0, math.cos(t), math.sin(t)])
    mid = np.array([0, .055 - .09 * crouch, .0])
    out = [np.array([mid + f * .5, mid - f * .5, u])]
    for sd in (-1.0, 1.0):
        x = np.array([sd, 0, 0])
        hip = mid - f * .36 + x * .085 - u * .02
        ankle = np.array([sd * .20, -GROUND + .035, .37]) * (1 - r) + (hip + _unit(np.array([sd * .20, -.10, 1.0])) * .72) * r
        knee, ankle = _bend(hip, ankle, THIGH, SHANK, np.array([sd * .75, .42, -1.0]) * (1 - r) + np.array([sd, .3, 0]) * r)
        toe = ankle + _unit(np.array([sd * .42, -.045, -1.0]) * (1 - r) + np.array([sd * .10, -.25, 1.0]) * r) * FOOT
        sh = mid + f * .15 + x * .125 - u * .075
        wrist = np.array([sd * .235, -GROUND + .025, -.20]) * (1 - r) + (sh + _unit(np.array([sd * .55, -.75, -.25])) * .33) * r
        elbow, wrist = _bend(sh, wrist, UPPER, FORE, np.array([sd * .8, -.1, 1.0]))
        out += [np.array([hip, knee, x]), np.array([knee, ankle, x]), np.array([ankle, toe, x]), np.array([sh, elbow, x]), np.array([elbow, wrist, x])]
    return np.array(out)


def _made():
    """The pose it is cut in: legs half out to the sides, nothing near anything else."""
    out = [np.array([[0, 0, -.5], [0, 0, .5], [0, 1, 0]], float)]
    y = np.array([0, 1.0, 0])
    for sd in (-1.0, 1.0):
        go = lambda a, d, n: a + _unit(np.array([sd * d[0], d[1], d[2]])) * n      # noqa: E731
        hip = np.array([sd * .085, -.02, .36])
        knee = go(hip, (1, 0, -.30), THIGH)
        ankle = go(knee, (1, 0, .75), SHANK)
        toe = go(ankle, (1, 0, -.35), FOOT)
        sh = np.array([sd * .125, -.075, -.15])
        elbow = go(sh, (1, 0, .10), UPPER)
        out += [np.array([hip, knee, y]), np.array([knee, ankle, y]), np.array([ankle, toe, y]), np.array([sh, elbow, y]), np.array([elbow, go(elbow, (1, 0, -.55), FORE), y])]
    return np.array(out)


def _frames(B):
    """Bones to (origin, axes): along, side, up. The side is kept level with the hint, so a foot's sole stays below."""
    a = B[:, 1] - B[:, 0]
    a = a / np.linalg.norm(a, axis=1, keepdims=True)
    return a


def _toes(sd, hand):
    """The toes as (from, to) from the bone's own start: along, across, share of the length."""
    if hand:
        return [((0, 0), (.13, -.075)), ((.01, 0), (.17, -.028)), ((.01, 0), (.18, .026)), ((0, 0), (.125, .078))]
    return [((.10, 0), (.20, -.075)), ((.14, 0), (.27, -.046)), ((.15, 0), (.34, -.004)), ((.14, 0), (.28, .040)), ((.10, 0), (.21, .068))]


def _prims():
    """Capsules with two thicknesses: (a, b, ra, rb, bone)."""
    B = _made()
    out = []
    for k in range(2):
        sd = (-1.0, 1.0)[k]
        hip, knee, ankle, toe, sh, elbow, wrist = B[1 + 5 * k, 0], B[1 + 5 * k, 1], B[2 + 5 * k, 1], B[3 + 5 * k, 1], B[4 + 5 * k, 0], B[4 + 5 * k, 1], B[5 + 5 * k, 1]
        m = .45 * hip + .55 * knee
        out += [(hip, m, .070, .066, 1 + 5 * k), (m, knee, .066, .040, 1 + 5 * k)]
        m = .60 * knee + .40 * ankle
        out += [(knee, m, .040, .047, 2 + 5 * k), (m, ankle, .047, .025, 2 + 5 * k)]
        m = .5 * sh + .5 * elbow
        out += [(sh, m, .050, .043, 4 + 5 * k), (m, elbow, .043, .031, 4 + 5 * k), (elbow, .5 * (elbow + wrist), .032, .035, 5 + 5 * k), (.5 * (elbow + wrist), wrist, .035, .022, 5 + 5 * k)]
        for start, end, hand, bone in ((ankle, toe, False, 3 + 5 * k), (wrist, None, True, 5 + 5 * k)):
            d = _unit((toe - ankle) if not hand else np.array([sd * .55, 0, -1.0]))
            c = np.cross((0, 1.0, 0), d) * sd
            if not hand:
                out.append((start, start + d * .15, .025, .024, bone))
            for (a0, a1), (b0, b1) in _toes(sd, hand):
                a, b = start + d * a0 + c * a1, start + d * b0 + c * b1
                out += [(a, b, .0165, .0125, bone), (b, b + _unit(b - a) * .010, .0205, .0205, bone)]
    return out


def _smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def _along(P, a, b):
    d = b - a
    t = np.clip(((P - a) @ d) / (d @ d), 0, 1)
    return t, np.linalg.norm(P - a - t[..., None] * d, axis=-1)


def _flesh(P):
    s = P[..., 2] + .5
    w, h = np.interp(s, _S, _W), np.interp(s, _S, _H)
    low = 1 + .18 * np.clip(-P[..., 1] / np.maximum(h, .02), 0, 1) * ramp(.35, .6, s)            # the belly fuller than the back
    q = np.sqrt((P[..., 0] / np.maximum(w, .004)) ** 2 + (P[..., 1] / np.maximum(h * low, .004)) ** 2)
    end = np.maximum(np.maximum(-.005 - s, s - 1.02), 0)
    return (q - 1) * np.minimum(np.maximum(w, .004), np.maximum(h, .004)) * .9 + end


EYE = ((.096, .060, -.330), .054)                               # its middle (right, up, tail from the body's middle) and how big


def _nets(D, lo):
    """The surface where D is 0 (surface nets): points at the cells the surface crosses, four-sided faces between them."""
    n = np.array(D.shape)
    neg = D < 0
    c = np.zeros(n - 1, np.int8)
    for i in range(8):
        o = (i & 1, i >> 1 & 1, i >> 2 & 1)
        c += neg[o[0]:n[0] - 1 + o[0], o[1]:n[1] - 1 + o[1], o[2]:n[2] - 1 + o[2]]
    cell = np.argwhere((c > 0) & (c < 8))
    ident = np.full(n - 1, -1)
    ident[tuple(cell.T)] = np.arange(len(cell))
    total, count = np.zeros((len(cell), 3)), np.zeros(len(cell))
    for i in range(8):
        a = np.array((i & 1, i >> 1 & 1, i >> 2 & 1))
        for ax in range(3):
            if a[ax]:
                continue
            b = a.copy()
            b[ax] = 1
            va, vb = D[tuple((cell + a).T)], D[tuple((cell + b).T)]
            k = np.flatnonzero((va < 0) != (vb < 0))
            t = va[k] / (va[k] - vb[k])
            total[k] += a + t[:, None] * (b - a)
            count[k] += 1
    P = lo + (cell + total / count[:, None]) * STEP
    F = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        sl = [slice(1, -1)] * 3
        sl[ax] = slice(0, -1)
        up = [slice(1, -1)] * 3
        up[ax] = slice(1, None)
        a, b = neg[tuple(sl)], neg[tuple(up)]
        e = np.argwhere(a != b)
        off = np.ones(3, int)
        off[ax] = 0
        e = e + off
        eu, ev = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
        q = np.stack([ident[tuple((e - eu - ev).T)], ident[tuple((e - ev).T)], ident[tuple(e.T)], ident[tuple((e - eu).T)]], 1)
        out = neg[tuple(e.T)]                                   # inside at the near end: the face looks along the axis
        q = np.where(out[:, None], q, q[:, ::-1])
        F += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return P, np.concatenate(F)


@functools.lru_cache(1)
def build():
    lo, hi = np.array([-1.16, -.24, -.66]), np.array([1.16, .24, .64])
    n = np.ceil((hi - lo) / STEP).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * STEP for i in range(3)]
    D = np.full(n, 1.0, np.float32)
    boxed = lambda a, b, r: tuple(slice(max(int((min(a[i], b[i]) - r - lo[i]) / STEP) - 1, 0), min(int((max(a[i], b[i]) + r - lo[i]) / STEP) + 3, n[i])) for i in range(3))      # noqa: E731
    at = lambda q: np.stack(np.meshgrid(*(ax[i][q[i]] for i in range(3)), indexing="ij"), -1)      # noqa: E731
    q = boxed((-.2, -.2, -.52), (.2, .2, .54), .03)
    D[q] = _flesh(at(q))
    for sd in (-1, 1):                                          # the bulge round each eye
        c = np.array(EYE[0]) * (sd, 1, 1)
        q = boxed(c, c, .13)
        D[q] = _smin(D[q], np.linalg.norm(at(q) - c, axis=-1) - EYE[1] * 1.13, .030)
        hole = np.linalg.norm(at(q) - c - np.array([sd * .046, .006, -.004]), axis=-1) - EYE[1] * .97
        D[q] = np.maximum(D[q], -hole)
    for a, b, ra, rb, bone in _prims():
        q = boxed(a, b, .10)
        t, d = _along(at(q), a, b)
        thin = max(ra, rb) < .026
        D[q] = _smin(D[q], d - ra - (rb - ra) * t, .010 if thin else .045 if min(abs(a[0]), abs(b[0])) < .13 else .020)
    P, F = _nets(D, lo)
    # each point's two bones
    B = _made()
    best, own = np.full(len(P), 9.0), np.zeros(len(P), int)
    near = np.zeros((len(P), 11))
    for k in range(1, 11):
        a, b = B[k, 0], B[k, 1]
        if k % 5 == 0:                                         # the hand goes with the forearm
            b = a + (b - a) * 1.9
        t, d = _along(P, a, b)
        near[:, k] = d
        own = np.where((d < best) & (np.sign(P[:, 0]) == np.sign(B[k, 1, 0])), k, own)
        best = np.minimum(best, np.where(np.sign(P[:, 0]) == np.sign(B[k, 1, 0]), d, 9))
    inside = (_flesh(P) < .012) & (np.abs(P[:, 0]) < .20) | (P[:, 2] < -.24) & (np.abs(P[:, 0]) < .19)      # the head, and the skin round the eyes, go with the body
    own = np.where(inside, 0, own)
    bone, share = np.stack([own, own], 1), np.zeros(len(P))
    for k in range(1, 11):
        i = np.flatnonzero(own == k)
        s = np.einsum("ij,j->i", P[i] - B[k, 0], _unit(B[k, 1] - B[k, 0]))
        long = np.linalg.norm(B[k, 1] - B[k, 0])
        root = (k - 1) % 5 in (0, 3)
        first = 0 if root else k - 1
        w = .11 if root else .055                               # over this much of the limb the two share it
        early = ramp(w, -w if not root else -.02, s) * (.5 if not root else .85)
        bone[i, 1], share[i] = first, early
        if (k - 1) % 5 in (0, 1, 3):                             # and its other end with the next
            late = ramp(long - .055, long + .055, s) * .5
            j = late > early
            bone[i[j], 1], share[i[j]] = k + 1, late[j]
    soft = np.flatnonzero(own == 0)                             # the body's own skin beside a limb's root gives with it
    for k in (1, 4, 6, 9):
        d = np.linalg.norm(P[soft] - B[k, 0] - .10 * _unit(B[k, 1] - B[k, 0]), axis=1)
        s = .5 * ramp(.13, .02, d) * (np.sign(P[soft, 0]) == np.sign(B[k, 1, 0]))
        j = s > share[soft]
        bone[soft[j], 1], share[soft[j]] = k, s[j]
    # the eyes: balls of their own
    eye = np.zeros(len(P))
    pts, fcs, n0 = [P], [F], len(P)
    for sd in (-1, 1):
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 25), np.linspace(0, np.pi, 16))
        c = np.array(EYE[0]) * (sd, 1, 1)
        q = c + EYE[1] * np.stack([np.cos(b) * sd, np.sin(b) * np.cos(a), np.sin(b) * np.sin(a)], -1)
        i = np.arange(15)[:, None] * 25 + np.arange(24)
        g = np.concatenate([np.stack([i, i + 1, i + 26], -1).reshape(-1, 3), np.stack([i, i + 26, i + 25], -1).reshape(-1, 3)])
        fcs.append((g if sd > 0 else g[:, ::-1]) + n0)
        pts.append(q.reshape(-1, 3))
        n0 += q.size // 3
    P, F = np.concatenate(pts), np.concatenate(fcs)
    extra = len(P) - len(eye)
    return {"p": P, "faces": F, "bone": np.concatenate([bone, np.zeros((extra, 2), int)]), "share": np.r_[share, np.zeros(extra)], "eye": np.r_[eye, np.ones(extra)]}


def _axes(B, made=False):
    """Bones' axes: along, and two across; a limb's `up` is the way its joint does not bend."""
    a = B[:, 1] - B[:, 0]
    a = a / np.linalg.norm(a, axis=1, keepdims=True)
    up = np.empty_like(a)
    up[0] = B[0, 2]
    for k in range(2):
        sd = (-1.0, 1.0)[k]
        i = 1 + 5 * k
        for p, q in ((i, i + 1), (i + 3, i + 4)):               # knee and elbow: square to the plane of their two bones
            n = np.cross(a[p], a[q])
            n = n * (-sd if (p == i) else sd)
            if np.linalg.norm(n) < 1e-3:
                n = np.array([0, 1.0, 0])
            up[p] = up[q] = n
        up[i + 2] = (0, 1, 0)
    up = up - (up * a).sum(1, keepdims=True) * a
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    return np.stack([a, up, np.cross(a, up)], 2)                # columns


def pose(m, reach=0.0, crouch=0.0):
    A, B = _made(), skeleton(reach, crouch)
    if reach == 0:
        for k in (5, 10):
            pass
    M = np.einsum("nij,nkj->nik", _axes(B), _axes(A))           # each bone's turn, from as made to now
    P, b, s = m["p"], m["bone"], m["share"][:, None]
    go = lambda j: np.einsum("nij,nj->ni", M[j], P - A[j, 0]) + B[j, 0]      # noqa: E731
    out = go(b[:, 0]) * (1 - s) + go(b[:, 1]) * s
    # hands and feet lie on what it sits on: whatever would be below it is laid flat on it
    flat = (1 - ramp(0, .3, np.array(reach)))
    y = out[:, 1]
    out[:, 1] = np.where(y < -GROUND, y + (-GROUND + .15 * (y + GROUND) - y) * flat, y)
    return out


def colours(m, look=0):
    """(n x 3 linear, n rough), from each point's place as it was made."""
    from aquarium.tools import noise as N
    P = m["p"]
    x, y, s = np.abs(P[:, 0]), P[:, 1], P[:, 2] + .5
    n = lambda k, seed: N.perlin(P * k, seed)      # noqa: E731
    limb = np.where(m["bone"][:, 0] > 0, 1.0, 0.0)
    h = np.interp(s, _S, _H)
    up = y / np.maximum(h, .03)
    black, yellow, blue, pale = (np.array(c) for c in ((.008, .008, .010), (.85, .47, .005), (.015, .075, .52), (.10, .36, .78)))
    # nets of dark spots with a coloured lace between them
    q = P * 21 + .5 * np.stack([n(9, 3), n(9, 4), n(9, 5)], 1)
    cell = np.floor(q)
    d1 = d2 = np.full(len(P), 9.0)
    for o in np.ndindex(3, 3, 3):
        c = cell + np.array(o) - 1
        d = np.linalg.norm(q - c - .5 - .42 * (N._cellhash(c.astype(np.int64), 8)[:, :3] * 2 - 1), axis=1)
        d1, d2 = np.where(d < d1, d, d1), np.where(d < d1, d1, np.minimum(d2, d))
    lace = ramp(.22, .08, d2 - d1)
    c = np.tile(black, (len(P), 1))
    if look == 0:
        line_ = np.abs(x - (.075 + .045 * ramp(.10, .35, s) - .055 * ramp(.6, .95, s)) - .012 * n(14, 6))
        stripe = ramp(.030, .018, line_ - .010 * n(9, 7)) * ramp(.25, .45, up) * ramp(.96, .86, s) * (1 - limb)
        nose = ramp(.075, .045, s + .3 * np.maximum(.03 - y, 0) + .01 * n(20, 8)) * ramp(-.2, .1, up)
        low = np.clip(ramp(.0, -.35, up + .3 * n(7, 9)) * (1 - limb) + limb, 0, 1)
        tips = limb * np.clip(ramp(.45, 1.0, np.abs(P[:, 0])), 0, 1)
        c = mix(c, mix(blue, pale, .5 * ramp(-.2, .5, n(12, 10)))[...], np.clip(low * np.maximum(lace, .75 * tips), 0, 1))
        c = mix(c, yellow, np.clip(np.maximum(stripe, nose), 0, 1))
    else:
        saddle = ramp(.012, -.012, np.abs(y - .25 * h + .02) - .60 * h - .02 * n(8, 6)) * ramp(.12, .17, s) * ramp(.95, .85, s) * ramp(.30, .55, x / np.maximum(np.interp(s, _S, _W), .03))
        top = ramp(.022, .010, x - .012 * n(10, 7)) * ramp(.35, .42, s) * ramp(.92, .85, s) * (up > 0)
        spots = ramp(.05, .25, n(9, 9) - .22) * limb
        dark = np.clip(np.maximum(np.maximum(saddle, top) * (1 - limb), spots), 0, 1)
        c = mix(mix(yellow, np.array([.88, .27, .004]), ramp(.30, .10, s) * (1 - limb)), black, dark)
    c = c * (1 + .12 * n(40, 11))[:, None]
    lips = np.exp(-((y + .014 + .13 * s) / .006) ** 2) * ramp(.19, .16, s) * (1 - limb)
    c = c * (1 - .7 * lips)[:, None]
    hole = np.exp(-(np.hypot(np.hypot(s - .035, y - .012), x - .045) / .010) ** 2)
    c = c * (1 - .9 * hole)[:, None]
    e = m["eye"] > 0
    c[e] = (.006, .005, .005)
    return np.clip(c, 0, 1), np.where(e, .05, .24 + .05 * n(25, 12))


def thing(L=.045, at=(0, 0, 0), R=np.eye(3), look=0, reach=0.0, crouch=0.0):
    from aquarium.tools import terrarium_draw as D
    m = build()
    c, r = colours(m, look)
    flat = {"color": np.ones((8, 8, 3)), "relief": np.zeros((8, 8)), "rough": np.ones((8, 8))}
    return D.Thing(pose(m, reach, crouch) * L @ np.asarray(R).T + np.asarray(at), m["faces"], np.tile([.5, .5], (len(m["p"]), 1)) + 1e-4 * m["p"][:, :2], flat, paint=np.column_stack([c, r]))


def sheet(out):
    from aquarium.tools import terrarium_draw as D
    from aquarium.tools.common import workspace
    ph = workspace() / "assets" / "terrarium" / "references" / "photos" / "frog"
    g = np.array([[-.2, 0, .2], [.2, 0, .2], [.2, 0, -.2], [-.2, 0, -.2]]) + (0, -GROUND * .045, 0)
    floor = D.Thing(g, np.array([[0, 1, 2], [0, 2, 3]]), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]), {"color": np.full((8, 8, 3), (.16, .10, .05)), "relief": np.zeros((8, 8)), "rough": np.full((8, 8), .6)})
    lit = D.Light(lamp=(-.35, .85, .5))
    see = lambda f, look, size=(760, 560), wide=.062, **kw: D.draw([thing(look=look, **kw)] + ([floor] if not kw.get("reach") else []), D.look((0, .001, 0), f, wide, size), size, light=lit)      # noqa: E731
    print(D.beside([[see((-.5, .10, -.12), 0), (ph / "023.jpg", (.15, .3, .85, 1))], [see((-.5, .12, -.10), 1), (ph / "009.jpg", (.15, .25, .85, .95))],
                    [see((-.18, .30, -.40), 0), see((0, .12, -.5), 1), see((-.5, .1, .1), 0, wide=.10, reach=1.0), (ph / "007.jpg", (.1, .2, .95, .95))]],
                   out, [520, 520, 420], ["side, a photograph", "the second look, a photograph", "from above, in front, in the air, a photograph"]))


def outward(P, F):
    """Faces of every closed piece wound so that it faces out (the eyeballs were made wound inside out: scene_glb's check, 25 Dec)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    F = np.array(F, np.int64)
    at, same = np.unique(np.round(P, 6), axis=0, return_inverse=True)
    G_ = same.ravel()[F]
    a, b = G_.ravel(), np.roll(G_, -1, 1).ravel()
    _, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(at), len(at))), directed=False)
    k = part[G_[:, 0]]
    mid = np.stack([np.bincount(k, at[G_].mean(1)[:, d], k.max() + 1) for d in range(3)], 1) / np.maximum(np.bincount(k), 1)[:, None]
    p0, p1, p2 = (at[G_[:, c]] - mid[k] for c in range(3))
    vol = np.bincount(k, np.einsum("ij,ij->i", p0, np.cross(p1, p2)), k.max() + 1)
    flip = vol[k] < 0
    F[flip] = F[flip][:, ::-1]
    return F, int(flip.sum())


def export():
    from aquarium.tools import scene_glb as G
    m = dict(build())
    P = pose(m)
    m["faces"], n = outward(P, m["faces"])
    print("faces turned to face out:", n)
    a, b = colours(m, 0), colours(m, 1)
    from aquarium.tools.assets_gltf import linear_to_srgb
    for k, (c, r) in enumerate((a, b)):
        name = "SM_Terrarium_Frog" + ("" if k == 0 else "_v1")
        f = G.folder("terrarium") / f"{name}.glb"
        G.glb(f, name, P, m["faces"], G.smooth(P, m["faces"]), [np.stack([m["bone"][:, 0], m["bone"][:, 1]], 1).astype(float), np.stack([m["share"], m["eye"]], 1), m["p"][:, :2], np.stack([m["p"][:, 2], r], 1)],
              np.column_stack([linear_to_srgb(c), np.ones(len(P))]))
        print(G.check(f))


if __name__ == "__main__":
    import sys
    export() if sys.argv[1:] == ["export"] else sheet(sys.argv[1])

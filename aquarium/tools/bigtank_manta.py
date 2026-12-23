"""The big tank's manta: its shape from curves, and its stroke as a closed form that a vertex shader can repeat.

Lengths are in body lengths (BL, snout to tail root); nose -Z, back +Y, right wing +X. Stroke numbers: Fish et al. 2016,
https://www.mdpi.com/2226-4310/3/3/20 (span 1.89 BL, tip travel 0.82 BL peak to peak at any speed, downstroke 0.43 of the beat, tip
twist 30 degrees at 3/4 span, f = 0.189 + 0.223 U). What the paper does not give is marked GUESS.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

HALF = 0.945                                  # half span
ROOT = 0.12                                   # of the half span: inside this the body is rigid
LAG = 0.25                                    # turns, root to tip, of the wing's angle. By eye: the paper's model has 0.355 of its height,
                                              # and an angle that gives that (0.58) ripples like a sheet
TRAVEL = 0.824
UP_SHARE = 0.62                               # of the travel that is above the body (GUESS: the paper says only "higher")
TWIST = np.radians(30)
SKEW = (np.pi - 2 * np.pi * .43) / (1 - np.cos(2 * np.pi * .43))      # makes the downstroke 0.43 of the beat

LEAD = PchipInterpolator([0, .08, .15, .19, .24, .32, .45, .60, .75, .87, HALF], [.0, .003, .02, .075, .125, .165, .225, .305, .405, .520, .655])
TRAIL = PchipInterpolator([0, .05, .10, .16, .24, .35, .50, .65, .78, .88, HALF], [1.0, .985, .945, .880, .800, .720, .655, .625, .620, .632, .660])
THICK = PchipInterpolator([0, .06, .13, .20, .30, .45, .65, .85, HALF], [.105, .100, .080, .056, .034, .019, .010, .005, .001])
CENTRE = 0.42                                 # the origin, aft of the snout


def beat_hz(speed_bl: float) -> float:
    return 0.189 + 0.223 * speed_bl


# ------------------------------------------------------------------------------------------------------------ stroke

def _swing(turns):
    """The stroke's position (1 top, -1 bottom) and its downward pace, at a phase in turns; 0 is the top."""
    a = 2 * np.pi * turns
    a = a + SKEW * (1 - np.cos(a))
    return np.cos(a), np.sin(a)


def _bend(r):
    """How the bending is spread along the wing: little at the root, most in the outer half (GUESS, after the paper's figure 17)."""
    q = np.clip((r - ROOT) / (1 - ROOT), 0, 1)
    return q ** .8 * (1 - .25 * q ** 4)


R = np.linspace(0, 1, 97)


def _line(theta):
    """The wing's line across the span from its angle at each R: length is kept, so a raised wing is not a stretched one."""
    d = R[1] * HALF
    x = np.concatenate([[0], np.cumsum(np.cos((theta[1:] + theta[:-1]) / 2))]) * d
    y = np.concatenate([[0], np.cumsum(np.sin((theta[1:] + theta[:-1]) / 2))]) * d
    return x, y


def _theta(phase, amp, held, k):
    w, _ = _swing(phase - LAG * R)
    glide = np.radians(16) * _bend(R) * (1 - .55 * R ** 3)        # wings held in a shallow V, tips easing down (GUESS)
    beat = k[0] * _bend(R) * w + k[1] * _bend(R)
    return beat * amp * (1 - held) + glide * held


def _fit():
    """The two angles that give the measured travel, and its share above the body."""
    k = np.array([.6, .1])
    for _ in range(25):
        y = np.array([_line(_theta(p, 1, 0, k))[1][-1] for p in np.linspace(0, 1, 64, False)])
        k[0] *= TRAVEL / np.ptp(y)
        k[1] += .8 * (UP_SHARE * TRAVEL - y.max())
    return k


K = _fit()


def stroke(P, phase, left=1.0, right=1.0, held=0.0, bank_trim=0.0):
    """Rest points -> points now. `left`, `right`: each wing's share of the full stroke; `held`: 0 beating .. 1 gliding."""
    out = P.copy()
    s = np.abs(P[:, 0])
    r = s / HALF
    axis = (LEAD(np.minimum(s, HALF)) * .65 + TRAIL(np.minimum(s, HALF)) * .35) - CENTRE
    for side, amp in ((-1, left), (1, right)):
        m = (P[:, 0] * side > 0) & (r <= 1.0001)
        th = _theta(phase, amp, held, K) + side * bank_trim * _bend(R)
        X, Y = _line(th)
        _, down = _swing(phase - LAG * R)
        q = np.clip((R - ROOT) / (1 - ROOT), 0, 1)
        tau = TWIST * np.minimum(q / .72, 1.25) ** 1.3 * down * amp * (1 - held)
        fore = -.05 * q ** 2 * down * amp * (1 - held)           # the outer wing reaches forward going down, back coming up
        rm = r[m]
        x, y, t, u, f = (np.interp(rm, R, c) for c in (X, Y, th, tau, fore))
        dz = P[m, 2] - axis[m]
        y2, z2 = P[m, 1] * np.cos(u) + dz * np.sin(u), dz * np.cos(u) - P[m, 1] * np.sin(u)
        out[m, 0] = side * (x - np.sin(t) * y2)
        out[m, 1] = y + np.cos(t) * y2
        out[m, 2] = axis[m] + z2 + f
    return out


# ------------------------------------------------------------------------------------------------------------- shape

def _grid(nu, nv, flip):
    i = np.arange((nu - 1) * nv).reshape(nu - 1, nv)[:, :-1].ravel()
    f = np.concatenate([np.stack([i, i + nv, i + 1], 1), np.stack([i + 1, i + nv, i + nv + 1], 1)])
    return f[:, ::-1] if flip else f


def _step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _tube(line, rx, ry, n=20):
    """A round-ended tube along a line of points: half widths rx (sideways) and ry (upwards) at each."""
    a = np.linspace(0, 2 * np.pi, n)
    P = np.asarray(line)[:, None] + np.stack([np.outer(rx, np.cos(a)), np.outer(ry, np.sin(a)), np.zeros((len(rx), n))], -1)
    return P.reshape(-1, 3), _grid(len(rx), n, False)


def shape(nu=361, nv=110):
    """(points, faces, colours 0..1 linear). Preview quality: colours sit on the points."""
    parts = []
    x = HALF * np.sin(np.linspace(-1, 1, nu) * np.pi / 2 * .999)
    v = (1 - np.cos(np.linspace(0, np.pi, nv))) / 2
    s = np.abs(x)[:, None]
    z = LEAD(s) + (TRAIL(s) - LEAD(s)) * v
    foil = (np.maximum(v, 0) ** .5 * np.maximum(1 - v, 0) ** .95) / .447
    rng = np.random.default_rng(5)
    blot = sum(np.sin(z * a + s * b * np.sign(x)[:, None] + c) for a, b, c in rng.uniform(-22, 22, (9, 3))) / 9
    X = np.broadcast_to(x[:, None], z.shape)
    # above: charcoal, two pale shoulder bars that hook back, a paler rim
    ridge = .018 * np.exp(-(s / .06) ** 2) * _step(.05, .3, z) * _step(1, .7, z)
    top = np.stack([X, THICK(s) * foil * .62 + ridge, z - CENTRE], -1)
    c = np.full(z.shape, .030) * (1 + .35 * blot)
    bar = np.exp(-((z - (.19 + .55 * np.maximum(s - .14, 0))) / .038) ** 2) * _step(.07, .13, s) * _step(.46, .28, s)
    c = c + .26 * bar * (.8 + .5 * blot)
    c = c + .05 * _step(.93, 1, v) * _step(.3, .8, s)
    parts.append((top.reshape(-1, 3), _grid(nu, nv, True), (c[..., None] * [.92, .98, 1.08]).reshape(-1, 3)))
    # below: white, a grey hem on the trailing edge and the tips, five gill slits a side, a few dark spots
    low = np.stack([X, -THICK(s) * foil * .55, z - CENTRE], -1)
    c = np.full(z.shape, .62) * (1 + .10 * blot)
    hem = np.maximum(_step(.80, .97, v + .06 * blot) * _step(.12, .4, s), _step(.70, .92, s))
    c = c * (1 - .86 * hem)
    for k in range(5):
        at = .235 + .052 * k
        slit = np.exp(-((z - at - .25 * (s - .09)) / .0055) ** 2) * _step(.045, .06, s) * _step(.150 - .008 * k, .130 - .008 * k, s)
        c = c * (1 - .85 * slit)
    for a, b, q in zip(rng.uniform(-.26, .26, 13), rng.uniform(.50, .84, 13), rng.uniform(.007, .02, 13)):
        c = c * (1 - .9 * _step(1.2, .7, np.hypot(X - a, z - b) / q))
    c = c * (1 - .9 * np.exp(-((z - .018) / .012) ** 2) * _step(.15, .12, s))
    parts.append((low.reshape(-1, 3), _grid(nu, nv, False), (c[..., None] * [1, .99, .95]).reshape(-1, 3)))
    # the head fins, rolled into horns as a cruising manta carries them; the eyes outside them; tail and small back fin
    t = np.linspace(0, 1, 26)
    for side in (-1, 1):
        L = np.stack([side * (.150 - .045 * t ** 1.3), .006 - .045 * t, .10 - .185 * t - CENTRE], 1)
        w = np.sqrt(np.maximum(1 - t ** 3, 0)) * (1 - .45 * t)
        p, f = _tube(L, .021 * w, .034 * w)
        parts.append((p, f[:, ::-1], np.full((len(p), 3), .035)))
        L = np.stack([side * (.166 + .012 * np.sin(t * np.pi)), np.full(26, .004), .085 + .036 * t - CENTRE], 1)
        p, f = _tube(L, .013 * np.sin(t * np.pi) ** .5, .015 * np.sin(t * np.pi) ** .5)
        parts.append((p, f[:, ::-1], np.full((len(p), 3), .008)))
    t = np.linspace(0, 1, 60)
    p, f = _tube(np.stack([0 * t, .012 - .03 * t ** 2, .95 + .95 * t - CENTRE], 1), .013 * (1 - t) ** .8 + .0012, .013 * (1 - t) ** .8 + .0012, 12)
    parts.append((p, f, np.full((len(p), 3), .025)))
    h, w = np.meshgrid(np.linspace(0, 1, 16), np.linspace(0, 1, 16), indexing="ij")
    for side in (-1, 1):
        fin = np.stack([side * .006 * np.sqrt(np.maximum(w * (1 - w), 0)) * (1 - h), .015 + .075 * h, .88 + .06 * h + (.10 - .055 * h) * w - CENTRE], -1)
        parts.append((fin.reshape(-1, 3), _grid(16, 16, side > 0), np.full((256, 3), .03)))
    P, F, C, n = [], [], [], 0
    for p, f, c in parts:
        P.append(p); F.append(f + n); C.append(c); n += len(p)
    return np.concatenate(P), np.concatenate(F).astype(np.int32), np.clip(np.concatenate(C), 0, 1)

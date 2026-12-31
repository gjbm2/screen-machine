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
FEATHER = 2.67                                # a shallower stroke keeps its twist: at three quarters of the full stroke the wings turn as far as 1.25 times it
                                              # would (or a slow, shallow beat stalls them: checks/lag.py of the swimming manta). The move shader has the same number
SKEW = (np.pi - 2 * np.pi * .43) / (1 - np.cos(2 * np.pi * .43))      # makes the downstroke 0.43 of the beat

LEAD = PchipInterpolator([0, .08, .15, .19, .24, .32, .45, .60, .75, .87, HALF], [.0, .003, .02, .075, .125, .165, .225, .305, .405, .520, .655])
TRAIL = PchipInterpolator([0, .05, .10, .16, .24, .35, .50, .65, .78, .88, HALF], [1.0, .985, .945, .880, .800, .720, .655, .625, .620, .632, .660])
THICK = PchipInterpolator([0, .06, .13, .20, .30, .45, .65, .85, HALF], [.105, .100, .080, .056, .034, .019, .010, .005, .001])
CENTRE = 0.42                                 # the origin, aft of the snout
TAIL_Z = 0.53                                 # where the tail leaves the body, behind the origin
TAIL_LEN = 1.05                               # the tail, root to tip
TAIL_K = 8.0                                  # the tail's curvature, rad a body length, that fills the wire record's number
TAIL_SEGS = 6                                 # the arcs it is drawn as, root to tip (bigtank_tail.py)
TAIL_FAR = 1.30                               # the furthest a point of it is ever from its place at rest (measured in the climb over backwards: 1.26)
TAIL_MOST = 2.4                               # rad: the furthest its tip is ever turned round from straight behind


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


CORNER = .1                                   # (bigtank_manta_swim.py reads it; the move shader has its square, 0.01)


def _round(x):
    """max(x, 0) with its corner rounded: as a manta's wider wing shrank through the whole stroke into a glide, the corner changed its twist's pace in one step."""
    return .5 * (x + np.sqrt(x * x + CORNER ** 2))


def stroke(P, phase, left=1.0, right=1.0, held=0.0, bank_trim=0.0, pitch_trim=0.0, roll_trim=0.0):
    """Rest points -> points now. `left`, `right`: each wing's share of the full stroke; `held`: 0 beating .. 1 gliding. `pitch_trim`,
    `roll_trim`: radians of steady twist at three quarters of the span, beating or gliding: both trailing edges up (the nose then rises), and the
    right one up with the left one down (it then rolls to its right). They are how the animal steers itself (bigtank_manta_swim.py)."""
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
        beat = amp * (1 - held)
        tau = np.minimum(q / .72, 1.25) ** 1.3 * (TWIST * down * beat * (1 + FEATHER * _round(1 - beat)) + pitch_trim + side * roll_trim)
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


MOUTH = 0.132                                 # half its width


def shape(nu=301, nv=100, kind="reef"):
    """{points, faces, colours of the plain parts, flat: where on the skin maps (x, z from the snout), skin: 0 belly, 1 back, -1 plain}."""
    from aquarium.tools.bigtank_manta_skin import barrel
    parts = []
    x = HALF * np.sin(np.linspace(-1, 1, nu) * np.pi / 2 * .999)
    v = (1 - np.cos(np.linspace(0, np.pi, nv))) / 2
    s = np.abs(x)[:, None]
    z = LEAD(s) + (TRAIL(s) - LEAD(s)) * v
    foil = (np.maximum(v, 0) ** .5 * np.maximum(1 - v, 0) ** .95) / .447
    X = np.broadcast_to(x[:, None], z.shape)
    gape = _step(MOUTH + .035, MOUTH - .03, s)                     # the jaws stand apart in front: a wide slot, not an edge
    front = np.exp(-(v / .10) ** 1.5) * gape
    # The body is not a plate (24 Dec, round four): head and shoulders stand up as one broad hump, a third of the way back and half a metre
    # wide on a 3 m animal, and the back falls away from it to the wings and to the tail; behind the shoulders the spine stays as a ridge
    # with a hollow each side. Underneath the body is full and round between thin wings. At its deepest it is 0.25 of a body length,
    # 13 % of the span (it was 9 %); the wings beyond a third of the half span are as they were.
    edge = np.clip(v / .05, 0, 1) ** .5 * np.clip((1 - v) / .10, 0, 1) ** .7           # both faces still meet at the rim
    hump = .052 * np.exp(-(s / .185) ** 2.6) * _step(-.02, .24, z) * (1 - .80 * _step(.36, .92, z)) * edge
    dip = .010 * np.exp(-((s - .085) / .040) ** 2) * _step(.36, .50, z) * _step(.92, .70, z)
    ridge = .016 * np.exp(-(s / .045) ** 2) * _step(.05, .3, z) * _step(1, .7, z)
    top = np.stack([X, np.maximum(THICK(s) * foil * .62 + hump + ridge - dip, .030 * front), z - CENTRE], -1)
    parts.append((top, _grid(nu, nv, True), None, np.stack([X, z], -1), 1))
    under = .040 * np.exp(-(s / .19) ** 2.4) * _step(.0, .22, z) * (1 - .85 * _step(.50, .95, z)) * edge
    low = -THICK(s) * foil * .42 - .034 * barrel(s, z) - under
    # the lower jaw: level back from a soft round lip until the body is deeper than it. (Falling away as the upper one does, it rose behind
    # the lip and the mouth's dark inside showed through the skin there: a dark oval on the chin, round four's first stills.)
    jaw = (.038 * _step(.15, .05, v) + .004 * np.exp(-(v / .02) ** 2)) * gape
    low = np.stack([X, np.minimum(low, -jaw), z + .016 * front - CENTRE], -1)
    parts.append((low, _grid(nu, nv, False), None, np.stack([X, z], -1), 0))
    # inside the mouth: from lip to lip, and back into the dark
    m = np.abs(x) < MOUTH + .02
    i = np.flatnonzero(m)
    ring = np.linspace(0, 1, 14)[:, None]
    up, dn = top[i, 0], low[i, 0]
    hollow = up[None] + (dn - up)[None] * ring[..., None]
    hollow = hollow + np.array([0, 0, .10]) * np.sin(np.pi * ring)[..., None] * _step(MOUTH + .02, MOUTH - .05, np.abs(x[i]))[None, :, None]
    shade = .30 - .285 * np.sin(np.pi * ring) ** .5 * np.ones((1, len(i)))
    rib = .5 + .5 * np.cos(2 * np.pi * x[i] / .030)[None]                  # the gill plates, seen through the mouth: pale bars into the dark
    shade = shade + .16 * rib ** 3 * np.sin(np.pi * ring) ** 2
    if kind == "oceanic":
        shade = shade * .15 + .10 * rib ** 3 * np.sin(np.pi * ring) ** 2
    shade = shade + (.34 if kind == "reef" else .16) * np.exp(-((1 - ring) / .075) ** 2) + .06 * np.exp(-(ring / .05) ** 2)      # a pale lower lip, a hint on the upper
    parts.append((hollow, _grid(14, len(i), False), np.repeat(shade[..., None], 3, -1), None, -1))
    # The head fins. Photographs (24 Dec set: from above ref2/028 and 051, from the side 006, from below 017): each is a flat paddle that
    # stands on edge at the corner of the head, in front of the eye, and points forward: from above a narrow horn, pale toward its tip,
    # the two closing a little on each other; from the side a deep blunt lobe, half as deep as long, drooping a little; loosely curled, its
    # hollow side towards the mouth, more tightly toward the tip. (Until 24 Dec they were solid tubes: sausages in the picture.) A reef
    # manta's are dark outside at the root and pale beyond and inside; an oceanic one's are black outside and white inside.
    t = np.linspace(0, 1, 40)
    blunt = np.maximum(1 - t ** 8, 0) ** .5
    deep = (.092 + .016 * _step(0, .30, t) - .040 * _step(.55, 1, t)) * blunt           # the paddle's breadth, edge to edge round its curl
    curl = 2.3 + 1.3 * t                                                                 # rad: how far round it is curled
    thick = .017 - .006 * t                                                              # a soft thick flap (round four; a blade before)
    u = np.linspace(0, 1, 28)
    wd = np.where(u <= .5, 2 * u, 2 * (1 - u))                                           # across the paddle: 0 its lower edge, 1 its upper
    face = np.where(u <= .5, 1.0, -1.0)                                                  # the outer face, then back along the inner
    for side in (-1, 1):
        turn = .15 + 1.0 * t ** 1.5                                                      # rad: unrolled, it bends in towards the mouth, more at the tip
        run = np.r_[0, np.cumsum(.5 * (np.sin(turn[1:]) + np.sin(turn[:-1])) * np.diff(t))], np.r_[0, np.cumsum(.5 * (np.cos(turn[1:]) + np.cos(turn[:-1])) * np.diff(t))]
        L = np.stack([side * (.158 - .165 * run[0]), -.008 * t - .032 * t ** 2, .045 - .165 * run[1] - CENTRE], 1)
        psi = curl[:, None] * (wd[None] - .55)
        R = (deep / curl)[:, None]
        n = np.stack([side * np.cos(psi), np.sin(psi), np.zeros_like(psi)], -1)
        mid = L[:, None] + np.stack([-side * R * (1 - np.cos(psi)), R * np.sin(psi), np.zeros_like(psi)], -1)
        half = (thick * blunt)[:, None] * .5 * np.maximum(4 * wd * (1 - wd), 0)[None] ** .3
        p = mid + n * (face[None] * half)[..., None]
        o = p - L[:, None]                                                               # each section turns with the fin's line, so the paddle cups
        p = L[:, None] + np.stack([o[..., 0] * np.cos(turn)[:, None], o[..., 1], -side * o[..., 0] * np.sin(turn)[:, None]], -1)
        tt = np.repeat(t[:, None], 28, 1)
        outer = np.repeat((face > 0)[None], 40, 0)
        if kind == "reef":
            c = np.where(outer, .040 + .42 * _step(.62, .96, tt), .70 - .08 * tt)
            c = np.stack([c, c, c * .96], -1)
        else:
            c = np.where(outer, .026 + .08 * _step(.75, 1, tt), .55)
            c = np.stack([c, c, c], -1)
        parts.append((p.reshape(-1, 3), _grid(40, 28, False), c.reshape(-1, 3), None, -1))
        # the eye, on the side of the head behind the fin's root: a low lid on the edge with the dark ball barely standing out of it
        q = np.linspace(0, 1, 18)
        for rx, ry, rz, c, out_ in ((.0100, .0090, .0130, .30 if kind == "reef" else .05, 0), (.0058, .0058, .0058, .004, .0065)):
            L = np.stack([side * (.187 + out_ + .003 * np.sin(q * np.pi)), np.full(18, .003), .083 + 2 * rz * (q - .5) - CENTRE], 1)
            p, f = _tube(L, rx * np.sin(q * np.pi) ** .5, ry * np.sin(q * np.pi) ** .5)
            c = np.full(len(p), c) if out_ else .04 + (c - .04) * _step(-.2, .6, -(p[:, 1] - .003) / ry)      # the lid is dark above, as the back is
            parts.append((p, f, np.repeat(c[:, None], 3, 1), None, -1))
    t = np.linspace(0, 1, 60)
    p, f = _tube(np.stack([0 * t, .010 - .03 * t ** 2, .95 + 1.05 * t - CENTRE], 1), .0042 * (1 - t) ** .9 + .0005 + .007 * np.exp(-t / .035), .0042 * (1 - t) ** .9 + .0005 + .007 * np.exp(-t / .035), 12)
    parts.append((p, f, np.full((len(p), 3), .030), None, -1))
    h, w = np.meshgrid(np.linspace(0, 1, 16), np.linspace(0, 1, 16), indexing="ij")
    for side in (-1, 1):                                               # the small back fin
        fin = np.stack([side * .006 * np.sqrt(np.maximum(w * (1 - w), 0)) * (1 - h), .026 + .075 * h, .88 + .06 * h + (.10 - .055 * h) * w - CENTRE], -1)
        parts.append((fin, _grid(16, 16, side > 0), np.full((256, 3), .03), None, -1))
    out = {k: [] for k in ("points", "faces", "colours", "flat", "skin")}
    n = 0
    for p, f, c, flat, skin in parts:
        p = p.reshape(-1, 3)
        out["points"].append(p)
        out["faces"].append(f + n)
        out["colours"].append(np.zeros((len(p), 3)) if c is None else np.clip(c.reshape(-1, 3), 0, 1))
        out["flat"].append(np.zeros((len(p), 2)) if flat is None else flat.reshape(-1, 2))
        out["skin"].append(np.full(len(p), skin))
        n += len(p)
    out = {k: np.concatenate(v) for k, v in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


def tail(Q, P, k):
    """The towed tail as TAIL_SEGS equal arcs, one after the other from its root, each going on in the frame the last one ended in. P: rest points, Q: the
    same points now (changed and returned); k (TAIL_SEGS, 2): each arc's curvature to its right and upwards, 1 = TAIL_K a body length; or two
    numbers, the same for all: one arc. aquarium/unreal/Shaders/bigtank_manta_move.hlsl does the same (bigtank_move_check.py compares them)."""
    k = np.broadcast_to(np.asarray(k, float), (TAIL_SEGS, 2)) * TAIL_K
    far = (P[:, 2] > TAIL_Z) & (np.abs(P[:, 0]) < .03)
    if not k.any() or not far.any():
        return Q
    s, h = P[far, 2] - TAIL_Z, TAIL_LEN / TAIL_SEGS
    at = np.tile([0.0, 0.0, TAIL_Z], (len(s), 1))                               # where each point's section is, and its right, up and along
    U, V, T = (np.tile(e, (len(s), 1)) for e in np.eye(3))
    for j, (kx, ky) in enumerate(k):
        run = np.clip(s - j * h, 0, h if j < TAIL_SEGS - 1 else None)[:, None]
        c = float(np.hypot(kx, ky))
        if c < 1e-5:
            at = at + T * run
            continue
        ex, ey, sn, up = kx / c, ky / c, np.sin(c * run), 2 * np.sin(.5 * c * run) ** 2
        D = U * ex + V * ey                                                     # the side it bends to
        at = at + (D * up + T * sn) / c
        turn = -D * up - T * sn
        U, V, T = U + turn * ex, V + turn * ey, T * (1 - up) + D * sn
    Q[far] = at + U * Q[far, :1] + V * Q[far, 1:2]
    return Q

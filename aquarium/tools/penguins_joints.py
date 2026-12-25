"""One skin: how the penguin's wings and legs grow out of its body (penguins_bird.py's mesh). The owner, 24 Dec: "yes, though prob needs soft skin".

No limb is stuck on. Where a wing or a leg leaves the body a piece of the body's mesh is taken out, and the skin goes on from the edge of that hole, over a
shoulder or a thigh, into the limb's own rings: the same points, so no seam and no gap. How far each point goes with the limb (`1 - hold`) rises
smoothly from the flank to a quarter of the way out along the wing, and the flesh round the joint goes a little way with it as well: a raised wing
lifts its shoulder, a kicking leg pulls its thigh.

Everything is worked out for the right side, in a flat map of the skin round the joint: z metres toward the tail from the joint, q metres round the body
(up, for the shoulder; outward, for the thigh). The left side is its mirror image.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from scipy.spatial import Delaunay

from aquarium.tools import penguins_motion as M

unit = M._unit


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# hole: the edge of the skin that belongs to the limb (z from, to; q below, above). starts: where the limb's own rings take over (share of the span; metres along
# the leg). begins, free: from where to where it comes to go with the limb. pull: how much of the limb's movement the flesh at the joint's middle makes, and how far round it reaches (z, q)
SHOULDER = SimpleNamespace(z=(-.030, .040), q=(-.024, .021), begins=0.0, starts=.115, free=.26, pull=.34, reach=(.060, .044))
THIGH = SimpleNamespace(z=(-.058, -.008), q=(-.021, .023), begins=-.030, starts=.006, free=.026, pull=.30, reach=(.046, .034), x=.031)


def held(J, x):
    """How far a point so far along the limb stays with the body (1) and not with the limb (0)."""
    return 1 - ss(J.begins, J.free, x)


class Map:
    """The skin round one joint of the right side, laid flat: (z, q) to a point on the body and back."""

    def __init__(self, B, joint, middle):
        """middle(x, y): which way round the body the joint lies: a number that is 0 there."""
        self.B, self.joint = B, np.asarray(joint, float)
        z = np.linspace(-.13, .13, 105)
        s = np.clip((self.joint[2] + z) / B.LEN + B.PIVOT, 0, B.END)
        a = np.linspace(.02, np.pi - .02, 500)
        x, y = B.ring(np.repeat(s, 500), np.tile(a, len(s)))
        x, y = x.reshape(-1, 500), y.reshape(-1, 500)
        at = np.argmin(np.abs(middle(x, y, a)), 1)
        self.z, self.a = z, np.convolve(np.pad(a[at], 6, "edge"), np.ones(13) / 13, "valid")
        speed = np.hypot(np.gradient(x, axis=1), np.gradient(y, axis=1)) / np.gradient(a)
        self.r = np.convolve(np.pad(speed[np.arange(len(z)), at], 6, "edge"), np.ones(13) / 13, "valid")

    def flat(self, s, a):
        z = (np.asarray(s) - self.B.PIVOT) * self.B.LEN - self.joint[2]
        return z, (np.asarray(a) - np.interp(z, self.z, self.a)) * np.interp(z, self.z, self.r)

    def skin(self, z, q):
        """(s, the angle round the body, the point)."""
        s = (self.joint[2] + z) / self.B.LEN + self.B.PIVOT
        a = np.interp(z, self.z, self.a) + q / np.interp(z, self.z, self.r)
        x, y = self.B.ring(s, a)
        return s, a, np.stack([x, y, (s - self.B.PIVOT) * self.B.LEN], -1)

    def out(self, z, q, d=.0015):
        """The way out of the skin there."""
        along, round_ = self.skin(z + d, q)[2] - self.skin(z - d, q)[2], self.skin(z, q + d)[2] - self.skin(z, q - d)[2]
        n = unit(np.cross(round_, along))
        mid = self.skin(z, q)[2] * [1, 1, 0]
        return n * np.sign((n * mid).sum(-1, keepdims=True))


def within(J, z, q, wider=0.0):
    """How far inside the hole's edge (widened by so much) a place is, metres, near enough; negative outside."""
    mz, mq = np.mean(J.z), np.mean(J.q)
    a, b = (J.z[1] - J.z[0]) / 2 + wider, (J.q[1] - J.q[0]) / 2 + wider
    r = np.hypot((z - mz) / a, (q - mq) / b)
    return (1 - r) * np.minimum(a, b)


def flesh(J, z, q):
    """How far the flesh there goes with the limb: `pull` at the joint, nothing at the end of its reach."""
    mz, mq = np.mean(J.z), np.mean(J.q)
    d = np.hypot((z - mz) / J.reach[0], (q - mq) / J.reach[1])
    return J.pull * ss(1, 0, d)


def edge(J, turn):
    """The hole's edge, once round: 0 its front, pi/2 the upper (outer) side, pi its rear: (z, q)."""
    z = np.mean(J.z) - (J.z[1] - J.z[0]) / 2 * np.cos(turn)
    s = np.sin(turn)
    return z, np.where(s > 0, J.q[1] * s, -J.q[0] * s)


def loft(m: Map, J, turn, ring, along, steps, bulge=.010):
    """The skin between the hole's edge and the limb's first ring (`ring`, `turn` and `along`, the way it leads there): rows of points from the edge out, each with its place on the
    flat map for its colours. Leaves the body along the body's own skin and meets the limb along the limb."""
    z, q = edge(J, turn)
    F, n = m.skin(z, q)[2], m.out(z, q)
    to = ring - F
    far = np.linalg.norm(to, axis=1, keepdims=True)
    mid = m.skin(np.mean(J.z), np.mean(J.q))[2]
    flat = lambda v: v - n * (v * n).sum(1, keepdims=True)
    lead = flat(to) * .9 + unit(flat(mid - F)) * np.minimum(bulge, .6 * far)
    end = along * far * 1.05
    rows, places = [], []
    for t in np.linspace(0, 1, steps + 1):
        h = (2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2)
        rows.append(F * h[0] + lead * h[1] + ring * h[2] + end * h[3])
        k = .82 * t
        places.append(np.stack([z + (np.mean(J.z) - z) * k, q + (np.mean(J.q) - q) * k], 1))
    return np.array(rows), np.array(places), np.linspace(0, 1, steps + 1)


def _inside(p, loop):
    """Which points lie inside a closed line (n, 2)."""
    a, b = loop, np.roll(loop, -1, 0)
    x, y = p[:, None, 0], p[:, None, 1]
    cross = (a[None, :, 1] > y) != (b[None, :, 1] > y)
    d = np.where(np.abs(b[:, 1] - a[:, 1]) < 1e-12, 1e-12, b[:, 1] - a[:, 1])
    return (cross & (x < (b[:, 0] - a[:, 0]) * (y - a[None, :, 1]) / d + a[:, 0])).sum(1) % 2 == 1


def stitch(faces, flat, loop_ids, loop, sign, margin=1.12):
    """Take out of `faces` what the hole covers and sew the rest to its edge. flat (n, 2): each body point on the flat map (nan where it is not near); loop_ids, loop: the hole's edge.
    Returns the new faces."""
    mid = loop.mean(0)
    near = np.isfinite(flat).all(1)
    wide = mid + (loop - mid) * margin
    p = np.where(near[:, None], flat, 9.0)
    covered = _inside(p, wide)
    gone = covered[faces].any(1)
    kept, cut = faces[~gone], faces[gone]
    if not len(cut):
        raise ValueError("the hole fell between the points")
    e = np.concatenate([cut[:, [0, 1]], cut[:, [1, 2]], cut[:, [2, 0]]])
    have = {(int(a), int(b)) for a, b in e}
    rim = [(a, b) for a, b in have if (b, a) not in have]
    after = dict(rim)
    walk, k = [], rim[0][0]
    for _ in range(len(rim)):
        walk.append(k)
        k = after[k]
    if k != walk[0] or len(set(walk)) != len(rim):
        raise ValueError("the hole's rim is not one ring")
    ids = np.concatenate([walk, loop_ids])
    pts = np.concatenate([flat[walk], loop])
    tri = Delaunay(pts).simplices
    c = pts[tri].mean(1)
    tri = tri[_inside(c, flat[walk]) & ~_inside(c, loop)]
    a, b, d = pts[tri[:, 0]], pts[tri[:, 1]], pts[tri[:, 2]]
    turn = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0])
    tri = tri[np.abs(turn) > 1e-12]
    turn = turn[np.abs(turn) > 1e-12]
    q = flat[faces]                                                            # wound as the body's own faces are on this map
    own = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])
    own = np.sign(np.nanmedian(own[np.isfinite(own)]))
    tri = np.where((np.sign(turn) == own)[:, None], tri, tri[:, ::-1])
    return np.concatenate([kept, ids[tri]])

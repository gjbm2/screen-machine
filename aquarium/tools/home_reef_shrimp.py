"""home-reef: the skunk cleaner shrimp (Lysmata amboinensis) as a shape and a skin, standing on its legs.

    from aquarium.tools import home_reef_shrimp as SP
    shrimp = SP.Shrimp()                                                  # built once and kept in ~/.cache/sm-aquarium-film
    P = shrimp.posed(metres, phase=0, amp=0, rock=0, feel=(0, 0), rock_most=.2)      # the body frame: right, up, back; metres
    skin = shrimp.skin()                                                  # for aquarium/tools/scene_film.py

Body lengths, from the tip of the rostrum (z -.45) to the end of the tail fan (+.55); the frame is the world's ("shrimp" in home_reef.RECORDS): x its
right, y up, z back; the ground is FOOT below the origin. A shrimp is a jointed shell: its plates are one skin here, each plate's rear edge standing out
over the next. What moves: the walking legs (the gait), the feet that stay where they stand while the body rocks over them, the feelers (each side
sweeps, a whip that lags toward its tip), the swimming legs under the tail (a slow beat of their own).
Measured on the photographs in <workspace>/assets/home-reef/references/shrimp/ (shapes.md).
"""
from __future__ import annotations

import numpy as np

from aquarium.tools import noise as N

FOOT = .30                                       # the world stands it this far above its ground (home_reef._gather)
PARTS = ("shell", "eye", "walking leg", "long feeler", "short feeler", "cleaning arm", "swimming leg", "tail fan", "mouth leg")

# the shell's middle line, from the rostrum to the tail's root: z, up; and how wide (half), how high above the line, how deep below it
FORM = np.array([
    (-.415, .104, .0015, .0020, .0020), (-.385, .099, .0060, .0070, .0080), (-.350, .090, .0140, .0150, .0170), (-.310, .076, .0290, .0300, .0330), (-.260, .068, .0410, .0420, .0500),
    (-.180, .064, .0520, .0540, .0640), (-.090, .066, .0560, .0590, .0680), (-.030, .074, .0540, .0560, .0640), (.030, .086, .0510, .0540, .0560), (.090, .096, .0490, .0540, .0520),
    (.150, .098, .0460, .0540, .0480), (.205, .085, .0420, .0510, .0430), (.255, .058, .0360, .0440, .0370), (.300, .026, .0300, .0360, .0310), (.340, -.006, .0250, .0290, .0260),
    (.385, -.040, .0190, .0210, .0200), (.410, -.056, .0120, .0120, .0120)])
FORM[4:, 2] *= np.interp(FORM[4:, 0], [-.26, -.1, .1, .3, .41], [1.35, 1.50, 1.38, 1.15, 1.1])      # photographs 15 and 16: 0.18 of its length across
FORM[4:, 3] *= 1.30                            # 19 and 2: 0.22 of it deep
FORM[4:, 4] *= np.interp(FORM[4:, 0], [-.26, 0, .2, .41], [1.30, 1.55, 1.40, 1.1])
PLATES = (-.022, .045, .105, .185, .240, .290, .385)      # the rear edges of the carapace and of the six rings of the tail (z on that line)


def _lin(*c):
    c = np.array(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


RED, DEEP, WHITE, CREAM, STRAW, BLACK = _lin(206, 24, 20), _lin(138, 12, 14), _lin(246, 244, 238), _lin(242, 196, 78), _lin(226, 142, 22), _lin(12, 10, 10)


def _mix(c, d, k):
    return c + (d - c) * np.clip(k, 0, 1)[..., None]


def _sheet(nu, nv, flip=False):
    i = np.arange(nu * nv).reshape(nu, nv)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    f = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    return f[:, ::-1] if flip else f


def _curve(points, n):
    """A smooth line through a few points (Catmull-Rom), n of them evenly along it, and how far along each is, 0..1."""
    p = np.asarray(points, float)
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    t = np.linspace(0, len(p) - 1 - 1e-9, 40 * len(p))
    i, f = t.astype(int), (t % 1)[:, None]
    a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    x = .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))])
    s /= s[-1]
    g = np.linspace(0, 1, n)
    return np.stack([np.interp(g, s, x[:, k]) for k in range(3)], 1), g


def _tube(line, radius, sides=8, flat=1.0, joints=()):
    """A closed tube along a line: points (n, sides + 1, 3), swollen a little at its joints."""
    t = np.gradient(line, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    side = np.cross(t, [0, 0, 1.0])
    side = np.where(np.linalg.norm(side, axis=1, keepdims=True) < .15, np.cross(t, [0, 1.0, 0]), side)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(side, t)
    g = np.linspace(0, 1, len(line))
    r = np.array(np.broadcast_to(radius, g.shape), float)
    for at in joints:
        r = r * (1 + .45 * np.exp(-((g - at) / .022) ** 2) - .16 * np.exp(-((g - at - .035) / .02) ** 2))
    r[0] *= .02
    r[-1] *= .02
    a = np.linspace(0, 2 * np.pi, sides + 1)
    return line[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * side[:, None] + flat * np.sin(a)[None, :, None] * up[:, None])


def _shell(fine=1.0):
    nz, na = int(230 * fine), int(64 * fine)
    knots = np.arange(len(FORM))
    g = np.linspace(0, len(FORM) - 1, nz)
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(knots, FORM)(g)
    a = np.linspace(0, 2 * np.pi, na + 1)                                 # 0 at the back's middle, + to its right
    z, up, wide, high, deep = (f[:, k][:, None] for k in range(5))
    c, s = np.cos(a)[None], np.sin(a)[None]
    tall = np.where(c > 0, high, deep)
    q = np.interp(z, [-.45, -.3, 0, .3], [2.0, 2.2, 2.3, 2.2])
    r = 1 / (np.abs(s / wide) ** q + np.abs(c / tall) ** q) ** (1 / q)
    for k, e in enumerate(PLATES):                                        # each plate's rear edge stands out over the next, and dips where it begins
        before = 40.0 if k == 0 else 26.0
        lean = z - (e + .020 * np.maximum(-c, 0) + (-.012 if k else .012) * np.abs(s))                # the edges curve round the sides
        r = r * (1 + .085 * np.exp(-np.maximum(-lean, 0) * before) * (lean < 0) * (1 if k else .8) - .055 * np.exp(-np.maximum(lean, 0) * 55) * (lean >= 0))
    r = r * (1 + .035 * np.exp(-((np.abs(s) - .75) / .18) ** 2) * (c < .2) * (z < 0) * (z > -.3))      # the gill chambers' swell
    low = np.exp(-((z + .10) / .10) ** 2) * (c < -.6)
    r = r * (1 - .10 * low)
    t = np.gradient(np.concatenate([z, up], 1), axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.stack([-t[:, 1], t[:, 0]], 1)                                  # out of the line, toward the back: (z, up)
    P = np.stack([r * s, up + r * c * n[:, 1:2], z + r * c * n[:, :1]], -1)
    teeth = np.maximum(np.sin((z + .415) * 2 * np.pi / .042), 0) ** 3 * (z < -.24) * np.exp(-(a[None] / .35) ** 2) + np.maximum(np.sin((z + .415) * 2 * np.pi / .042), 0) ** 3 * (z < -.24) * np.exp(-((a[None] - 2 * np.pi) / .35) ** 2)
    P[..., 1] += .009 * teeth                                             # the rostrum's saw
    # its paint: a scarlet back with one white line down its middle; the sides pale straw and half clear
    d = np.minimum(a, 2 * np.pi - a)[None] * wide                         # how far from the back's middle line, round the shell
    q = P / .030
    wob = N.fbm(q, 2, 3)
    half = np.interp(z, [-.45, -.36, -.28, -.1, .1, .3, .41], [.006, .011, .034, .056, .056, .048, .030])
    line = np.interp(z, [-.45, -.34, -.25, .2, .41], [.0016, .0040, .0095, .0115, .0070])
    col = np.broadcast_to(CREAM, P.shape) * (1 + .10 * N.fbm(P / .006, 2, 4))[..., None]
    col = _mix(col, STRAW, .55 * N.smoothstep(-.1, .5, wob) + .30 * (c < -.3))
    col = _mix(col, WHITE, .30 * N.smoothstep(.2, .5, N.fbm(P / .010, 2, 8)))
    col = _mix(col, _mix(np.broadcast_to(RED, P.shape), DEEP, .55 * N.smoothstep(-.2, .5, N.fbm(P / .016, 2, 5))), N.smoothstep(half + .004, half - .002, d + .002 * wob))
    col = _mix(col, WHITE, N.smoothstep(line + .0022, line - .0008, d + .0012 * wob))
    for e in PLATES[1:]:
        col = _mix(col, DEEP, .35 * np.exp(-((z - e - .004) / .0035) ** 2) * (d > line))
    return P, col, _sheet(nz, na + 1)


def _build(fine=1.0):
    pieces = []

    def put(P, col, faces, part, side=0, along=None, limb=0, solid=1.0):
        P = np.asarray(P, float)
        m = P.shape[:2]
        pieces.append(dict(P=P.reshape(-1, 3), colour=np.broadcast_to(col, P.shape).reshape(-1, 3), faces=faces, part=np.full(m, part).ravel(), side=np.full(m, side).ravel(),
                           along=np.broadcast_to(np.zeros(m) if along is None else np.asarray(along)[:, None], m).ravel(), limb=np.full(m, limb).ravel(), solid=np.broadcast_to(solid, m).ravel(),
                           uv=np.stack(np.meshgrid(np.linspace(0, 1, m[0]), np.linspace(0, 1, m[1]), indexing="ij"), -1).reshape(-1, 2)))

    def limb(points, radius, col, part, side, k, n=40, sides=8, joints=(), flat=1.0):
        line, g = _curve(points, n)
        r = np.interp(g, np.linspace(0, 1, len(np.atleast_1d(radius))), np.atleast_1d(radius))
        put(_tube(line, r, sides, flat, joints), col(g)[:, None], _sheet(n, sides + 1), part, side, g, k)
    P, col, faces = _shell(fine)
    put(P, col, faces, 0)
    pale = lambda g: _mix(np.broadcast_to(WHITE, (len(g), 3)), CREAM, .45 + 0 * g)      # noqa: E731
    leg = lambda g: _mix(np.broadcast_to(CREAM, (len(g), 3)), STRAW, .55 + .35 * np.sin(9 * g))      # noqa: E731
    white = lambda g: np.broadcast_to(WHITE, (len(g), 3))      # noqa: E731
    pink = lambda g: _mix(np.broadcast_to(RED, (len(g), 3)), WHITE, N.smoothstep(.09, .22, g))      # noqa: E731
    for s in (-1, 1):
        # the eyes on their stalks
        limb([(s * .012, .098, -.312), (s * .026, .105, -.324), (s * .036, .109, -.331)], (.008, .010, .012), white, 1, s, 0, 8, 10)
        v, w = np.meshgrid(np.linspace(0, np.pi, 13), np.linspace(0, 2 * np.pi, 21), indexing="ij")
        ball = np.array([s * .046, .112, -.338]) + .0185 * np.stack([np.sin(v) * np.cos(w), np.cos(v), np.sin(v) * np.sin(w)], -1)
        put(ball, BLACK, _sheet(13, 21), 1, s)
        # five pairs of legs: the first two end in small hands (and do the cleaning), three walk. Hip under the carapace, knee out and up, foot on the ground
        for k, (hip, out, foot) in enumerate(((-.150, .215, -.215), (-.085, .245, -.080), (-.025, .235, .075))):
            limb([(s * .034, -.030, hip), (s * .095, -.045, hip - .010), (s * .205, .045, .45 * hip + .55 * foot), (s * (out + .045), -.090, foot + .010), (s * (out + .105), -FOOT + .004, foot + .030)],
                 (.0095, .0082, .0060, .0046, .0024), leg, 2, s, k, 60, 9, (.20, .50, .80))
        limb([(s * .024, .008, -.200), (s * .070, -.040, -.225), (s * .090, .010, -.300), (s * .060, -.045, -.375), (s * .052, -.060, -.400)], (.0070, .0058, .0042, .0038, .0052), pale, 5, s, 0, 46, 8, (.30, .62, .86))
        limb([(s * .027, .010, -.175), (s * .105, -.020, -.190), (s * .150, .040, -.265), (s * .125, -.050, -.350), (s * .118, -.075, -.372)], (.0066, .0054, .0034, .0030, .0044), pale, 5, s, 1, 46, 8, (.28, .55, .70, .80))
        limb([(s * .016, .004, -.235), (s * .040, -.055, -.270), (s * .030, -.075, -.350), (s * .034, -.030, -.425)], (.0095, .0090, .0075, .0035), white, 8, s, 0, 36, 8, (.35, .66))
        # the feelers: on each side one very long and two shorter, white
        limb([(s * .026, .060, -.325), (s * .050, .066, -.380), (s * .20, .16, -.62), (s * .52, .24, -.86), (s * .92, .20, -.94), (s * 1.28, .06, -.86)], (.0070, .0050, .0034, .0027, .0021, .0012), pink, 3, s, 0, 90, 6)
        limb([(s * .014, .078, -.330), (s * .024, .092, -.390), (s * .09, .26, -.60), (s * .22, .47, -.74), (s * .40, .62, -.76)], (.0062, .0045, .0028, .0021, .0012), pink, 4, s, 0, 70, 6)
        limb([(s * .017, .074, -.330), (s * .030, .080, -.392), (s * .16, .17, -.64), (s * .36, .27, -.84), (s * .60, .30, -.94)], (.0062, .0042, .0027, .0020, .0012), pink, 4, s, 1, 70, 6)
        # the scale beside each long feeler: a thin blade
        t = np.linspace(0, 1, 14)
        blade = np.array([s * .030, .062, -.325]) + t[:, None] * np.array([s * .035, .004, -.105])
        wide = .020 * np.sin(np.pi * np.clip(.18 + .82 * t, 0, 1)) ** .7
        for f in (1, -1):
            Q = blade[:, None] + np.linspace(-1, 1, 5)[None, :, None] * wide[:, None, None] * np.array([.85, -.25 * s, .35]) + f * np.array([0, .0010, 0])
            put(Q, _mix(np.broadcast_to(CREAM, Q.shape), RED, .5 * np.abs(np.linspace(-1, 1, 5))[None] ** 3 + 0 * Q[..., 0]), _sheet(14, 5, (f > 0) == (s > 0)), 0, s, solid=.55)
        # five pairs of swimming legs under the tail's rings
        for k, z in enumerate((.010, .070, .130, .195, .250)):
            up = float(np.interp(z, FORM[:, 0], FORM[:, 1] - FORM[:, 4]))
            t = np.linspace(0, 1, 12)
            line = np.array([s * .026, up + .006, z]) + t[:, None] * np.array([s * .020, -.085 + .010 * k, .040]) + (t ** 2)[:, None] * np.array([0, .010, .020])
            wide = .0135 * np.sin(np.pi * np.clip(.15 + .80 * t, 0, 1)) ** .6
            for f in (1, -1):
                Q = line[:, None] + np.linspace(-1, 1, 5)[None, :, None] * wide[:, None, None] * np.array([.55 * s, 0, .85]) + f * np.array([.0011 * s, 0, 0])
                put(Q, _mix(np.broadcast_to(RED, Q.shape), WHITE, N.smoothstep(.62, .80, t)[:, None] + 0 * Q[..., 0]), _sheet(12, 5, (f > 0) != (s > 0)), 6, s, t, k, .8)
    # the tail fan: a middle blade and two on each side, scarlet with white edges and white spots
    root, back, high = np.array([0, -.050, .395]), np.array([0, -.55, .835]), np.array([0, .835, .55])
    for k, (yaw, long_, wide, lift) in enumerate(((0, .125, .016, .006), (.34, .150, .028, .002), (-.34, .150, .028, .002), (.80, .140, .031, -.003), (-.80, .140, .031, -.003))):
        t, v = np.linspace(0, 1, 26), np.linspace(-1, 1, 13)
        way = np.cos(yaw) * back + np.sin(yaw) * np.array([1.0, 0, 0])
        across = np.cos(yaw) * np.array([1.0, 0, 0]) - np.sin(yaw) * back
        shape = wide * np.interp(t, [0, .12, .45, .80, .93, 1], [.35, .55, .95, 1.0, .78, .30]) if k else wide * np.interp(t, [0, .3, 1], [1.0, .8, .35])
        mid = root + (t * long_)[:, None] * way + lift * high
        for f in (1, -1):
            Q = mid[:, None] + (v[None] * shape[:, None])[..., None] * across + ((.0030 - .006 * v[None] ** 2) * np.sin(np.pi * t[:, None]) + f * .0010)[..., None] * high
            edge = np.maximum(np.abs(v)[None] ** 2 + 0 * t[:, None], ((t[:, None] - .5) / .5) ** 6 + 0 * v[None])
            col = _mix(np.broadcast_to(RED, Q.shape), DEEP, .4 * (np.abs(v)[None] < .10) + 0 * edge)
            col = _mix(col, WHITE, .8 * N.smoothstep(.93, .985, edge))
            if k:
                col = _mix(col, WHITE, N.smoothstep(.017, .014, np.hypot((t[:, None] - .86) * long_, (v[None] - .75 * np.sign(yaw) * (1 if k > 2 else -1)) * shape[:, None])))      # white corners (photograph 15)
                col = _mix(col, WHITE, .9 * N.smoothstep(.007, .005, np.hypot((t[:, None] - .30) * long_, v[None] * shape[:, None])))
            else:
                col = _mix(col, WHITE, N.smoothstep(.45, .25, np.abs(v)[None] + 0 * edge))
            put(Q, col, _sheet(26, 13, f > 0), 7, np.sign(yaw), t, k, .9)
    out, n = {k: [] for k in ("P", "colour", "faces", "part", "side", "along", "limb", "solid", "uv")}, 0
    for p in pieces:
        for k in out:
            out[k].append(p[k] + n if k == "faces" else p[k])
        n += len(p["P"])
    return {k: np.concatenate(v) for k, v in out.items()}


class Shrimp:
    def __init__(self, fine=1.0):
        from aquarium.tools import scene_film as F
        self.__dict__.update(F.kept(f"home_reef_shrimp_{fine}", lambda: _build(fine), __file__))

    def posed(self, metres, phase=0.0, amp=0.0, rock=0.0, feel=(0.0, 0.0), rock_most=.2, beat=0.0):
        """Its points now in the body frame, metres. `rock`: the record's k[0]; its axes have rolled by rock * rock_most already, so the feet are rolled back
        about the ground under it and stay where they stand. `beat`: turns of the swimming legs' own slow beat."""
        P, a = self.P.copy(), self.along
        m = self.part == 2
        turn = 2 * np.pi * (phase + self.limb[m] / 3 + .5 * (self.side[m] > 0))          # each leg a third of a turn after the one before, the sides half a turn apart
        w = np.clip((a[m] - .10) / .90, 0, 1)
        P[m, 2] += .075 * amp * np.cos(turn) * w                          # back while it stands and pushes, forward through the water
        P[m, 1] += .045 * amp * np.maximum(-np.sin(turn), 0) * w ** 2
        for s in (-1, 1):
            f = feel[0 if s < 0 else 1]
            for part, much in ((3, .75), (4, .50)):                       # -1: swept back beside the body; 1: forward and out toward what is there
                m = (self.part == part) & (self.side == s)
                root = np.array([s * .026, .066, -.35])
                ang = -s * much * f * (.45 + .55 * a[m]) + (0 if part == 3 else -s * .15 * f)
                nod = .22 * f * a[m] * (1 if part == 3 else -1)
                q = P[m] - root
                c, si = np.cos(ang), np.sin(ang)
                x, z = q[:, 0] * c + q[:, 2] * si, q[:, 2] * c - q[:, 0] * si
                y = q[:, 1] * np.cos(nod) + z * np.sin(nod)
                P[m] = root + np.stack([x, y, z], 1)
        m = self.part == 6
        P[m, 2] += .018 * np.sin(2 * np.pi * (beat - self.limb[m] / 5)) * a[m] ** 1.3
        if rock:
            r = -rock * rock_most
            m = np.isin(self.part, (2,))
            w = (a[m] ** 1.5)[:, None]
            q = P[m]
            back = np.stack([q[:, 0] * np.cos(r) - q[:, 1] * np.sin(r), q[:, 1] * np.cos(r) + q[:, 0] * np.sin(r), q[:, 2]], 1)
            P[m] = q + (back - q) * w
        return P * metres

    def skin(self):
        from aquarium.tools import scene_film as F
        return F.Plain(self.P, self.faces, self.colour)

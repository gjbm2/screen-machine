"""home-reef: the lined seahorse (Hippocampus erectus) as ONE soft skin that bends and folds: no pieces, no seams.

    from aquarium.tools import home_reef_seahorse as SH
    horse = SH.Horse()                                                    # built once and kept in ~/.cache/sm-aquarium-film; Horse(look=1): other paint
    P = horse.posed(metres, curl=1, bow=0, head=0, snap=0, phase=0, amp=0, pect=0, pamp=0, turn=0, lift=0)      # the body frame: right, up, back; metres
    skin = horse.skin()                                                   # for aquarium/tools/scene_film.py

The skin is a tube round a middle line that runs from the lips, back through the head, over the nape and down the neck and trunk to the tail's
tip: `u`, 0 to END body lengths (a body length: the animal's height, coronet to the tail's tip hanging). Round it `a`: 0 at the back (at the head: its
top), half a turn at the front (the throat, the belly). The nape is only a tight bend of that line, so head, neck and trunk are the same skin.
What moves is the line's bend: the tail's curl, the neck's bow, the head's turn (a twist of the neck), the head thrown up at a snap. The fins and the
eyes stand on that skin and go with it.

Its frame is the world's (aquarium/service/world/home_reef.py, "seahorse"): x its right, y up, z back; the snout to -z; the origin in the trunk's middle;
at curl 1 the tail is wound round what it holds at (0, -reach_bl, -.03).
Measured on the photographs in <workspace>/assets/home-reef/references/seahorse/ (13 side on; 18, 12, 19, 21, 23 for the skin).
"""
from __future__ import annotations

import numpy as np

from aquarium.tools import noise as N

PARTS = ("skin", "eye", "back fin", "side fin", "anal fin")
END = 1.12                                       # the middle line's length, body lengths
FIXED = .42                                      # where on it the body's frame is held: the trunk's middle
AT = (.123, -.044)                               # and where that lies: up, back
TWIST = (.222, .285)                             # the neck: the head's turn is spread along it
RINGS = np.concatenate([np.linspace(.285, .520, 11, endpoint=False), .520 + .600 * (1 - (1 - np.linspace(0, .985, 36)) ** 1.22)])      # 11 rings on the trunk, 36 on the tail
TURN_HEAD, BOW, LIFT = .8, .30, .5               # radians at 1: the head turned, the neck bowed, the head thrown up at a snap

# along the line: half as wide as; from the line to the back; from the line to the front
FORM = np.array([
    (0.000, .0100, .0105, .0110), (.006, .0118, .0125, .0130), (.020, .0098, .0105, .0115), (.050, .0092, .0100, .0110), (.075, .0110, .0125, .0145), (.092, .0165, .0190, .0200),
    (.112, .0235, .0260, .0260), (.135, .0300, .0300, .0330), (.160, .0310, .0350, .0370), (.182, .0265, .0390, .0265), (.205, .0225, .0340, .0215), (.230, .0225, .0295, .0265),
    (.265, .0270, .0320, .0360), (.300, .0350, .0390, .0530), (.350, .0440, .0460, .0720), (.400, .0465, .0480, .0790), (.445, .0430, .0460, .0730), (.490, .0350, .0410, .0520),
    (.520, .0290, .0340, .0370), (.560, .0235, .0265, .0270), (.640, .0190, .0205, .0205), (.760, .0145, .0150, .0150), (.900, .0100, .0102, .0102), (1.02, .0064, .0066, .0066),
    (1.09, .0040, .0040, .0040), (END, .0012, .0012, .0012)])

# the line's bend, radians a body length, as (from, to, radians in all): down the neck and trunk; a minus turns it toward the front
REST = ((.150, .222, -1.50), (.222, .30, -.42), (.30, .40, -.12), (.40, .53, .52), (.53, .70, -.42), (.72, 1.04, -1.7), (1.0, END, -1.7))
COIL = (.735, .800, 30.0)                        # added at curl 1: from here on it winds round its hold, this tightly (radians a body length)
SPREAD = .028                                    # the coils lie side by side: how far each turn moves to one side


_V, _U = (0, .25, .52, END), (0, .305, .575, END)      # the numbers above were set down for a smaller head: photograph 13 has head and neck 1.2 times as long
_BIG = ((0, .24, .32, .50, .60, END), (1.42, 1.36, 1.24, 1.20, 1.14, 1.1))      # and everything thicker


def plan(u):
    """Where on the plan above a place of the line is."""
    return np.interp(u, _U, _V)


def line(v):
    """And the other way."""
    return np.interp(v, _V, _U)


def _hump(u, a, b):
    """A smooth bump between a and b, whose sum over the length is 1."""
    q = np.clip((u - a) / (b - a), 0, 1)
    return 30 * q ** 2 * (1 - q) ** 2 / (b - a)


def _ease(q):
    q = np.clip(q, 0, 1)
    return q * q * (3 - 2 * q)


class Line:
    """The middle line now: at(u) -> place, and the axes across (right), out (toward the back) and along (toward the tail), each (n, 3)."""
    M = 449

    def __init__(self, curl=1.0, bow=0.0, head=0.0, snap=0.0):
        u = self.u = np.linspace(0, END, self.M)
        v, per = plan(u), np.gradient(plan(u), u)
        k = per * sum(_hump(v, a, b) * t for a, b, t in REST) - curl * COIL[2] * (1 + .35 * (u - COIL[1])) * _ease((u - COIL[0]) / (COIL[1] - COIL[0]))
        k = k + (LIFT * snap - BOW * bow) * per * _hump(v, .160, .275)          # a bow bends the nape further, nose down; a snap throws the head up
        du = u[1] - u[0]
        mid = int(np.argmin(np.abs(u - FIXED)))
        run = lambda f: np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2) * du])      # noqa: E731
        h = run(k)
        h = h - h[mid] - 1.62                                             # its heading: 0 straight back, -pi/2 straight down
        up, back = run(np.sin(h)), run(np.cos(h))
        self.up, self.back, self.h = up - up[mid] + AT[0], back - back[mid] + AT[1], h
        wound = run(np.abs(k) * (u > .70)) / (2 * np.pi)
        self.side = SPREAD * _ease(curl) * np.maximum(wound - .55, 0)
        self.head, self.mid = TURN_HEAD * head, mid

    def at(self, u):
        g = lambda f: np.interp(u, self.u, f)      # noqa: E731
        h = g(self.h)
        P = np.stack([g(self.side), g(self.up), g(self.back)], 1)
        along = np.stack([0 * h, np.sin(h), np.cos(h)], 1)
        out = np.stack([0 * h, np.cos(h), -np.sin(h)], 1)
        across = np.tile([1.0, 0, 0], (len(u), 1))
        if self.head:                                                      # the head turns on the neck: all of the skin above it, about the neck's own line
            lo, hi = line(TWIST[0]), line(TWIST[1])
            j = int(np.argmin(np.abs(self.u - hi)))
            root, axis = np.array([self.side[j], self.up[j], self.back[j]]), np.array([0.0, 1.0, .12])
            axis /= np.linalg.norm(axis)
            t = -self.head * (1 - _ease((u - lo) / (hi - lo)))
            c, s = np.cos(t)[:, None], np.sin(t)[:, None]
            turn = lambda v: v * c + np.cross(np.broadcast_to(axis, v.shape), v) * s + axis * (v @ axis)[:, None] * (1 - c)      # noqa: E731
            P, across, out, along = root + turn(P - root), turn(across), turn(out), turn(along)
        return P, across, out, along


def _near(u, at, wide):
    return np.exp(-((u - at) / wide) ** 2)


def _round(a, at, wide):
    d = np.angle(np.exp(1j * (a - at)))
    return np.exp(-(d / wide) ** 2)


def _rings(u):
    """How near a ring's raised edge, 0..1, and each place's own ring."""
    j = np.clip(np.searchsorted(RINGS, u), 1, len(RINGS) - 1)
    lo, hi = RINGS[j - 1], RINGS[j]
    q = np.clip((u - lo) / (hi - lo), 0, 1)
    return np.abs(2 * q - 1) ** 2.2 * (u > RINGS[0] - .012) * (u < RINGS[-1]), j - (q < .5), hi - lo


def relief(u, a):
    """The skin's height over the smooth form, body lengths: the bony rings with their ridges and points, the head's crown and spines, the gill cover."""
    ring, which, pitch = _rings(u)
    trunk = _ease((u - .27) / .03) * (1 - _ease((u - .49) / .05))
    tail = _ease((u - .49) / .05) * (1 - _ease((u - 1.03) / .07))
    size = np.interp(u, FORM[:, 0], FORM[:, 1])
    h = 0.0
    big = np.where(which % 4 == 0, 1.45, 1.0)
    for at, w in ((.62, .16), (1.62, .15), (2.50, .16), (np.pi, .20)):    # the ridges that run down the trunk
        for side in ((1,) if at == np.pi else (1, -1)):
            r = _round(a, side * at, w)
            h = h + trunk * r * (.0016 + .0040 * ring * big)
            h = h + trunk * _round(a, side * at, .115) * ring ** 4 * (.0085 if at < 3 else .0060) * np.where(which % 2 == 0, 1.0, .45)      # a blunt thorn where ridge and ring cross
    for at in (.80, 2.34):                                                # the tail is square: four ridges
        for side in (1, -1):
            r = _round(a, side * at, .26)
            h = h + tail * r * size * (.13 + .22 * ring * big) + tail * _round(a, side * at, .16) * ring ** 4 * np.where(which % 4 == 0, .0042, .0010) * np.clip(size / .02, 0, 1)
    h = h + (trunk * .0011 + tail * .05 * size) * (ring - .35)
    # the head: the coronet of five points on a short stalk, a spine over each eye and one on each cheek, the gill cover's swell and its rays
    stalk = _near(u, .190, .0125) * _round(a, 0, .50)
    h = h + .020 * stalk
    for k, (du, da) in enumerate(((-.0085, .0), (-.002, .42), (-.002, -.42), (.0085, .27), (.0085, -.27))):
        h = h + .0125 * _near(u, .190 + du, .0030) * _round(a, da, .12)
    for side in (1, -1):
        h = h + .0105 * _near(u, .1190, .0040) * _round(a, side * .80, .13)
        h = h + .0085 * _near(u, .1500, .0040) * _round(a, side * 2.45, .13)
        h = h + .0045 * _near(u, .1475, .0150) * _round(a, side * 1.75, .55)
        h = h - .0030 * _near(u, .1715 + .008 * np.cos(a - side * 1.7), .0030) * _round(a, side * 1.65, .75)      # the gill cover's rear edge
        h = h + .0050 * _near(u, .1120, .0125) * _round(a, side * 1.32, .42)                                       # the eye's socket stands out
    h = h + .0050 * _near(u, .092, .006) * _round(a, 0, .5)               # a low spine on the nose
    h = h + .0080 * (_near(u, .246, .0045) + .8 * _near(u, .268, .0040)) * _round(a, 0, .20)      # the nape's
    h = h - .0060 * _near(u, .0, .0035) * (_round(a, 0, .9) + _round(a, np.pi, .9)) * .4
    return h


def form(u, a):
    """The skin's place about the line: (across, out), body lengths, relief and all. `u` on the plan."""
    w, back, front = (np.interp(u, FORM[:, 0], FORM[:, k]) for k in (1, 2, 3))
    c, s = np.cos(a), np.sin(a)
    deep = np.where(c > 0, back, front)
    q = np.interp(u, [0, .27, .33, .47, .56, 1.1], [2.0, 2.0, 2.25, 2.25, 2.9, 2.6])                              # round at the head, squarer down the tail
    r = 1 / (np.abs(s / w) ** q + np.abs(c / deep) ** q) ** (1 / q)
    r = (r + relief(u, a)) * np.interp(u, *_BIG)
    return r * s, r * c


# ---------------------------------------------------------------------------------------------------------------- its paint

LOOKS = (   # ground, dark, pale, warm; how strongly the dark lies on it, and how white its ridges are
    dict(ground=(214, 148, 30), dark=(120, 66, 18), pale=(250, 226, 150), warm=(226, 112, 20), blotch=.38, ridge=.30),      # yellow (photographs 12 and 18)
    dict(ground=(150, 118, 62), dark=(48, 36, 24), pale=(232, 222, 186), warm=(150, 92, 40), blotch=.85, ridge=.50),        # olive brown (6, 13 and 23)
    dict(ground=(212, 82, 34), dark=(104, 26, 18), pale=(246, 200, 164), warm=(226, 60, 24), blotch=.34, ridge=.30))        # orange red (21)


def _lin(c):
    c = np.array(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def paint(u, a, look=0):
    """Its colour at (u, a), linear: the fine pale lines that give it its name run along the neck and round the trunk; dark saddles, pale points."""
    K = {k: _lin(v) if isinstance(v, tuple) else v for k, v in LOOKS[look].items()}
    w = np.interp(u, FORM[:, 0], FORM[:, 1]) + .004
    q = np.stack([u, w * np.sin(a), w * np.cos(a)], -1) + 3.7 * (look + 1)
    ring, which, _ = _rings(u)
    fine, soft, big = N.fbm(q / .0042, 2, 5), N.fbm(q / .020, 3, 6), N.fbm(q / .075, 2, 7)
    mix = lambda c, d, k: c + (d - c) * np.clip(k, 0, 1)[..., None]      # noqa: E731
    c = np.broadcast_to(K["ground"], u.shape + (3,)) * (1 + .16 * fine + .22 * soft)[..., None]
    c = mix(c, K["warm"], .40 * N.smoothstep(-.1, .5, soft + .3 * big))
    saddle = N.smoothstep(.05, .42, big + .30 * np.cos(a) + .12 * soft)                                             # darker over the back, in saddles
    c = mix(c, K["dark"], K["blotch"] * saddle)
    lines = N.smoothstep(.55, .85, np.sin(2 * np.pi * (a * w * 1.0 / .0115 + .9 * soft + 6 * np.sin(1.0) * u)))      # pale lines along the neck and trunk, wandering
    along = _ease((u - .10) / .05) * (1 - _ease((u - .50) / .06))
    c = mix(c, K["pale"], .34 * lines * along * N.smoothstep(-.35, .35, soft + .5 * fine))
    dots = N.smoothstep(.26, .12, N.worley(q.reshape(-1, 3) / .0095, 9)[0].reshape(u.shape)) * N.smoothstep(-.1, .35, N.fbm(q / .03, 2, 10))
    c = mix(c, K["pale"], .70 * dots)                                                                               # fine pale dots, in drifts (photograph 23)
    c = mix(c, K["dark"], .45 * N.smoothstep(.22, .5, N.fbm(q / .011, 3, 12)))
    c = mix(c, K["pale"], K["ridge"] * ring * (.4 + .6 * np.abs(np.sin(2 * a))) * _ease((u - .28) / .03))                  # the ridges' points are pale
    c = mix(c, K["dark"], .34 * (1 - ring) * _ease((u - .28) / .03) * N.smoothstep(-.3, .5, soft))
    band = N.smoothstep(.35, .75, np.sin(2 * np.pi * u / .085 + 1.2 + 1.5 * big)) * _ease((u - .56) / .06)           # the tail is banded
    c = mix(c, K["dark"], .55 * band)
    c = mix(c, K["dark"], .55 * (_near(u, .036, .008) + _near(u, .066, .007)))                                       # and the snout
    ex = np.angle(np.exp(1j * (np.abs(a) - 1.32))) * .026
    ray = np.arctan2(u - .112, ex)
    around = np.hypot(u - .112, ex)
    c = mix(c, K["pale"], .75 * N.smoothstep(.2, .7, np.cos(9 * ray)) * _near(around, .024, .008))                   # pale rays round the eye
    c = mix(c, K["dark"], .85 * _near(u, .0, .0022))                                                                # the lips' inside
    return np.clip(c, 0, 1)


# ---------------------------------------------------------------------------------------------------------------- the mesh

def _sheet(nu, nv, first, flip=False):
    i = np.arange(nu * nv).reshape(nu, nv) + first
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    f = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    return f[:, ::-1] if flip else f


def _fan(base, tips, rays, bow=0.0, rows=9, each=4):
    """A fin: `base` two points and `tips` a curve, in (across, out, u): a grid of points, how far out each is, and which ray it is nearest."""
    n = rays * each + 1
    v = np.linspace(0, 1, n)
    k = np.linspace(0, 1, len(tips))
    edge = np.stack([np.interp(v, k, np.asarray(tips)[:, q]) for q in range(3)], 1)
    ray = np.abs(np.cos(np.pi * v * rays))
    b = np.asarray(base[0]) + v[:, None] * (np.asarray(base[1]) - np.asarray(base[0]))
    t = np.linspace(0, 1, rows)
    P = b[:, None] + (edge * [1, 1, 1] + (ray[:, None] - 1) * .06 * (edge - b) - b)[:, None] * t[None, :, None]
    return P, np.broadcast_to(t[None], (n, rows)), np.broadcast_to(ray[:, None], (n, rows)), np.broadcast_to(v[:, None], (n, rows))


def _build(look=0, fine=1.0):
    nu, na = int(620 * fine), int(176 * fine)
    # more rows where the head is, and a point on every ring's edge is near enough
    g = np.linspace(0, 1, nu)
    u = np.interp(g, [0, .02, .36, .72, 1], [0, .006, .285, .62, END])
    a = np.linspace(0, 2 * np.pi, na + 1)
    U, A_ = np.meshgrid(u, a, indexing="ij")
    X, O = form(U, A_)
    pieces = [dict(x=X, o=O, u=U, t=0 * U, part=0, free=0 * U, colour=paint(U, A_, look), uv=np.stack([A_ / (2 * np.pi), U / END], -1), faces=_sheet(nu, na + 1, 0), solid=0 * U + 1)]
    for end, sign in ((0, 1), (nu - 1, -1)):                              # the lips, drawn in to a dark mouth; and the tail's tip
        r = np.linspace(1, 0, 6)[:, None]
        dip = (.010 * (1 - r) ** .6) if end == 0 else -.001 * (1 - r)
        Q = lambda f: r * f[end][None]      # noqa: E731,B023
        c = pieces[0]["colour"][end][None] * (.12 + .88 * r[..., None] ** 3 if end == 0 else 1.0) + 0 * r[..., None]
        pieces.append(dict(x=Q(X), o=Q(O), u=np.broadcast_to(u[end], Q(X).shape) + 0.0, t=dip + 0 * Q(X), part=0, free=0 * Q(X), colour=c,
                           uv=np.stack([np.broadcast_to(a / (2 * np.pi), Q(X).shape), np.full(Q(X).shape, u[end] / END)], -1), faces=_sheet(6, na + 1, 0, end == 0), solid=0 * Q(X) + 1))
    # the eyes: balls in their sockets, which look about by themselves
    v, w = np.meshgrid(np.linspace(0, np.pi, 17), np.linspace(0, 2 * np.pi, 29), indexing="ij")
    for side in (1, -1):
        r, at = .0112 * 1.36, 1.32
        cx, co = form(np.array([.112]), np.array([side * at]))
        n = np.array([np.sin(at) * side, np.cos(at), 0.0])
        centre = np.array([cx[0], co[0], 0]) - n * r * .42
        e1, e2 = np.array([0.0, 0, 1]), np.cross(n, [0.0, 0, 1])
        p = centre + r * (np.cos(v)[..., None] * n + np.sin(v)[..., None] * (np.cos(w)[..., None] * e1 + np.sin(w)[..., None] * e2))
        ang = np.degrees(v)
        black, dark = _lin((10, 9, 9)), _lin(LOOKS[look]["dark"]) * .8
        gold = .55 * _lin(LOOKS[look]["ground"]) + .25 * _lin(LOOKS[look]["warm"])
        streak = .5 + .5 * np.sin(11 * w) * np.sin(7 * w + 1)
        c = dark + (gold - dark) * (N.smoothstep(31, 38, ang) * (1 - .55 * streak * N.smoothstep(36, 60, ang)))[..., None]
        c = c + (black - c) * (1 - N.smoothstep(28, 32, ang))[..., None]
        c = c + (black - c) * (.55 * N.smoothstep(62, 76, ang))[..., None]
        pieces.append(dict(x=p[..., 0], o=p[..., 1], u=np.full(v.shape, .112), t=p[..., 2], part=1, free=0 * v, colour=c, uv=np.stack([w / 6.2832, v / np.pi], -1), faces=_sheet(17, 29, 0, True), solid=0 * v + 1))
    # the fins: two faces each, so that they have a front and a back
    K = LOOKS[look]
    top = lambda q: float(form(np.array([q]), np.array([0.0]))[1][0])      # noqa: E731
    fins = [("back fin", [(0, top(.462) - .004, .462), (0, top(.548) - .003, .548)],
             [(0, top(.462) + .022, .455), (0, top(.47) + .050, .462), (0, top(.49) + .060, .490), (0, top(.52) + .061, .525), (0, top(.55) + .054, .565), (0, top(.56) + .036, .588), (0, top(.56) + .016, .585)], 18, 2)]
    for side in (1, -1):
        x0, o0 = (float(q[0]) for q in form(np.array([.196]), np.array([side * 1.35])))
        x1, o1 = (float(q[0]) for q in form(np.array([.200]), np.array([side * 2.05])))
        s = side
        fins.append(("side fin", [(x0 - .003 * s, o0, .196), (x1 - .003 * s, o1, .200)],
                     [(x0 + .013 * s, o0 + .012, .214), (x0 + .021 * s, o0 + .008, .232), (x0 + .025 * s, (o0 + o1) / 2, .240), (x1 + .021 * s, o1 - .006, .234), (x1 + .013 * s, o1 - .010, .218)], 14, 3))
    low = lambda q: float(form(np.array([q]), np.array([np.pi]))[1][0])      # noqa: E731
    fins.append(("anal fin", [(0, low(.516) + .003, .516), (0, low(.528) + .003, .528)], [(0, low(.516) - .012, .522), (0, low(.52) - .015, .532), (0, low(.528) - .010, .540)], 4, 4))
    for name, base, tips, rays, part in fins:
        P, t, ray, v_ = _fan(base, tips, rays)
        c = np.broadcast_to(_lin(K["pale"]), t.shape + (3,)) * .85
        c = c + (_lin(K["ground"]) - c) * (.55 * ray + .3 * (1 - t))[..., None]
        if name == "back fin":
            c = c + (_lin(K["dark"]) - c) * (.75 * N.smoothstep(.62, .74, t) * (1 - N.smoothstep(.86, .93, t)))[..., None]
        for face in (1, -1):
            thick = .0006 * (1 - .7 * t) * (.45 + .55 * ray)
            off = np.array([1.0, 0, 0]) if part != 3 else np.array([.35 * np.sign(base[0][0]), 0, -.94])
            Q = P + face * thick[..., None] * off
            pieces.append(dict(x=Q[..., 0], o=Q[..., 1], u=np.full(t.shape, 0.0) + Q[..., 2], t=0 * t, part=part, free=t, colour=c, uv=np.stack([v_, t], -1),
                               faces=_sheet(*t.shape, 0, face > 0), solid=.25 + .65 * ray ** 4))
    out = {k: [] for k in ("x", "o", "u", "t", "free", "solid", "part", "uv", "colour", "faces")}
    n = 0
    for p in pieces:
        p["u"] = line(np.asarray(p["u"], float))                             # from the plan to the line
        m = p["x"].size
        for k in ("x", "o", "u", "t", "free", "solid"):
            out[k].append(np.asarray(p[k], float).ravel())
        out["part"].append(np.full(m, p["part"])), out["uv"].append(p["uv"].reshape(-1, 2)), out["colour"].append(np.asarray(p["colour"], float).reshape(-1, 3)), out["faces"].append(p["faces"] + n)
        n += m
    return {k: np.concatenate(v) for k, v in out.items()}


class Horse:
    def __init__(self, look=0, fine=1.0):
        from aquarium.tools import scene_film as F
        self.look = look
        self.__dict__.update(F.kept(f"home_reef_seahorse_{look}_{fine}", lambda: _build(look, fine), __file__))

    def posed(self, metres, curl=1.0, bow=0.0, head=0.0, snap=0.0, phase=0.0, amp=0.0, pect=0.0, pamp=0.0, turn=0.0, lift=0.0):
        """The skin's points now in the body frame (right, up, back), metres: the record's own numbers (home_reef.RECORDS, "seahorse")."""
        P, across, out, along = Line(curl, bow, head, snap).at(self.u)
        x, o, t = self.x.copy(), self.o.copy(), self.t.copy()
        m = self.part == 2                                                # the back fin: a wave runs down it, wider toward its edge
        x[m] += .0085 * amp * self.free[m] * np.sin(2 * np.pi * (phase - (self.u[m] - .462) / .045))
        m = self.part == 3
        x[m] += .006 * pamp * self.free[m] * np.sin(2 * np.pi * (pect - (self.o[m] / .03))) * np.sign(self.x[m])
        return (P + x[:, None] * across + o[:, None] * out + t[:, None] * along) * metres

    def skin(self):
        from aquarium.tools import scene_film as F
        return F.Plain(self.posed(1.0), self.faces, self.colour)


def reach(curl=1.0):
    """Where the tail holds: the middle of its coils (up, back), body lengths, for the scene file's reach_bl."""
    L = Line(curl)
    m = L.u > .80
    return float(L.up[m].mean()), float(L.back[m].mean())

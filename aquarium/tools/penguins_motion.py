"""One penguin beside the film: the body of aquarium/service/world/penguins_body.py (a Humboldt that swims only by its own wings, feet, neck and trunk),
drawn grey and checked by itself. The whole pool is aquarium/service/world/penguins.py; its films are aquarium/tools/penguins_film.py.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion check                    # the numbers: floats, dives, glides, turns
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion chatter                  # no reflex answers its own last step
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion judge OUT.jpg            # twelve moments as the film's camera would see them
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion strip dive|pass|turn|hull OUT.jpg

- `Pond`: a bird or some in still water with no urges of their own: for checks and for the bubbles' film. Its wishes are written by hand.
- Drawing: a plain grey bird (dark back, pale belly, wings and feet separate) from its pose, or from the numbers that are sent to Unreal (`sent`);
  `Windows`: through each TV's dome by the sketch's own rays, with its double in the surface; `Camera`: through a flat pane beside the bird, as the
  film's camera stood, for judging against the film.

Metres, seconds, radians. A bird's axes are swim.py's: columns right, up, tail; the bill points to -z of the body.
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np

from aquarium.service.world import penguins_body as BODY
from aquarium.service.world import penguins_set as PS
from aquarium.service.world import swim as W
from aquarium.service.world.penguins_body import AT, BUOY, HINGE, HIP, KEEL, LAG, LAID, LEN, MASS, PER, PIVOT, REACH, SAG, SPAN, STEEP, Reflex, blade      # noqa: F401
from aquarium.tools import penguins_sketch as K

RHO, G = W.RHO, W.G
GAINS = BODY.Gains(**{k: v for k, v in K.SCENE["species"][0]["body"].items() if not k.startswith("why")})      # how the scene's birds move


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def middle(s, side, up, curl, arch, gains=None):
    """The body's middle line at `s` (m,), for n birds: (place (n, m, 3), toward the tail, to the right, up)."""
    each = [BODY.middle(s, *(float(q) for q in one), gains or GAINS) for one in zip(*(np.atleast_1d(q) for q in (side, up, curl, arch)))]
    return tuple(np.stack([e[k] for e in each]) for k in range(4))


class Birds(BODY.Birds):
    def __init__(self, n=1, gains=None):
        super().__init__(n, gains or GAINS)

    def wings(self, lag=AT / SPAN):
        """Each wing's flap, sweep and twist at shares of its span: (n, 2, len(lag)), as the physics has them. `self` may be anything with a pose's names."""
        n = len(self.phase)
        b = BODY.Pose(**{k: np.ascontiguousarray(getattr(self, k, np.zeros(n)), float) for k in BODY.Pose._fields})
        return tuple(np.array([[[BODY._wing(i, s, float(e), b)[k] for e in lag] for s in (0, 1)] for i in range(n)]) for k in range(3))


class Pond:
    """Birds in still water under a flat surface, stepped together; what they want is written from outside (`reflex.turn`, `.speed`, `.climb`, `.afloat`).
    The surface and the floor are forces on the pieces that meet them: what stands out of the water has no lift from it and no drag, and has its weight."""

    DT = 1 / 120

    def __init__(self, n=1, seed=0, pool=None, mind=False, at=None, yaw=None, gains=None):
        assert not mind, "birds with urges live in aquarium/service/world/penguins.py"
        self.pool = pool or SimpleNamespace(top=0.0, floor=lambda x, z: np.full(np.shape(x), -1.6))
        self.n, self.t = n, 0.0
        self.b = Birds(n, gains or GAINS)
        self.p = BODY.pieces(n)
        self.who = np.arange(n)
        X = np.zeros((n, 3)) if at is None else np.broadcast_to(np.asarray(at, float), (n, 3)).copy()
        yaw = np.random.default_rng(seed).uniform(-np.pi, np.pi, n) if yaw is None else np.broadcast_to(np.asarray(yaw, float), (n,))
        R = np.stack([np.stack([np.cos(yaw), 0 * yaw, np.sin(yaw)], 1), np.tile([0.0, 1.0, 0.0], (n, 1)), np.stack([-np.sin(yaw), 0 * yaw, np.cos(yaw)], 1)], 2)
        self.b.shape(self.p, self.who)
        self.swim = W.Swim(self.p, X, R, sink=np.full(n, -BUOY), righting=np.full(n, BODY.RIGHTING))
        self.reflex = Reflex(self.b)
        self.half, self.volume, self.wet = np.tile(BODY.HIGH, n), self.p.mu / RHO, np.ones(n * PER)

    def push(self):
        """Newtons on each piece from the air and the floor; and how wet each piece is."""
        sw, p = self.swim, self.p
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3] + np.cross(sw.xi[o, 3:], at - sw.X[o])
        push = np.zeros_like(at)
        out = np.clip((at[:, 1] + self.half - self.pool.top) / (2 * self.half), 0, 1)
        push[:, 1] -= RHO * G * self.volume * out                             # no water there to hold it up
        self.wet = 1 - out
        share = MASS * G / 4
        deep = self.pool.floor(at[:, 0], at[:, 2]) - (at[:, 1] - self.half)
        on = deep > 0
        push[on, 1] += np.maximum(share * deep[on] / .02 - 25.0 * v[on, 1], 0)
        push[on, 0] -= 8.0 * v[on, 0]
        push[on, 2] -= 8.0 * v[on, 2]
        return push

    def step(self):
        dt, m = self.DT, self.reflex
        m.sense(self.swim, self.who, dt)
        m.act(self.swim, self.who, dt)
        self.b.shape(self.p, self.who, self.swim, dt, self.wet)
        self.swim.step(dt, push=self.push())
        self.t += dt

    def state(self):
        return {"X": self.swim.X.copy(), "R": self.swim.R.copy(), **self.b.pose()}


# ------------------------------------------------------------------------------------------------------------- the grey bird

# the drawn outline, from the film's side-on frames (0:49 to 0:51 and 0:56.5): along (0 bill tip .. 1 tail tip), height, width, middle's height, in lengths.
# A stout bill a little hooked, a round crown, a nape, then the shoulders; the physics' OUTLINE is the same bird with its neck and bill smoothed over.
DRAWN = np.array([
    (.000, .006, .006, -.016), (.012, .024, .015, -.012), (.035, .034, .022, -.007), (.065, .042, .030, -.004), (.078, .050, .036, -.003), (.088, .074, .054, .000),
    (.105, .100, .078, .003), (.130, .120, .094, .005), (.155, .124, .098, .005), (.180, .116, .096, .003), (.205, .110, .098, .000), (.235, .120, .112, -.002),
    (.270, .148, .138, -.003), (.310, .184, .168, -.004), (.360, .220, .200, .000), (.420, .250, .226, .000), (.490, .272, .244, .000), (.570, .282, .250, .000),
    (.650, .275, .243, .000), (.730, .253, .226, .000), (.800, .222, .198, .002), (.860, .180, .160, .008), (.905, .132, .124, .016), (.940, .086, .092, .024),
    (.965, .054, .068, .030), (.985, .024, .056, .034)])


def _smooth(x, y, at):
    """A curve through the points with no overshoot (monotone cubic)."""
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.concatenate([[d[0]], np.where(d[1:] * d[:-1] > 0, 2 * d[1:] * d[:-1] / np.where(d[1:] + d[:-1] == 0, 1, d[1:] + d[:-1]), 0), [d[-1]]])
    i = np.clip(np.searchsorted(x, at) - 1, 0, len(h) - 1)
    t = (at - x[i]) / h[i]
    return (1 + 2 * t) * (1 - t) ** 2 * y[i] + t * (1 - t) ** 2 * h[i] * m[i] + t * t * (3 - 2 * t) * y[i + 1] + t * t * (t - 1) * h[i] * m[i + 1]


RINGS = np.unique(np.concatenate([np.linspace(0, .10, 9), np.linspace(.10, .36, 27), np.linspace(.36, .985, 26)]))
AROUND = 36
TALLS, WIDES, MIDS = (_smooth(DRAWN[:, 0], DRAWN[:, k], RINGS) for k in (1, 2, 3))
EDGE = np.array([0, .08, .2, .35, .5, .65, .78, .88, .95, .985, 1.0])        # along the blade, of the span
LEAD = np.array([.010, .021, .026, .026, .024, .020, .012, .002, -.009, -.017, -.023])       # its leading edge ahead of the line it twists about, metres
TRAIL = np.array([.012, .030, .041, .044, .043, .041, .038, .035, .032, .029, .025])         # and its trailing edge behind it: the tip is swept and round
THICK = np.array([.022, .017, .011, .009, .008, .007, .006, .005, .004, .003, .002])
ACROSS = np.array([0, .12, .35, .7, 1.0])                                    # from the leading edge to the trailing
LENS = np.array([0, .75, 1.0, .6, 0])
DARK, PALE, WING, UNDER, FOOT = (.040, .040, .045), (.62, .62, .60), (.035, .035, .040), (.17, .17, .17), (.075, .07, .07)
FAN = np.array([-.030, -.019, -.010, .010, .019, .030]), np.array([.055, .062, .074, .074, .062, .055])      # the tail's stiff feathers: across, and how far back


def _markings(s, e):
    """A Humboldt's plain pattern, dark or pale, at `s` along and `e` up its side (-1 the belly's middle, 1 the back's): a dark head with a pale stripe
    from over the eye round the cheek to the throat; a pale neck front; one dark band over the breast and down each flank; the back dark."""
    face = np.abs(s - np.where(e > 0, .182 - .26 * e ** 2, .182 - .07 * e ** 2)) < .011
    head = (s < .200) & ~(face & (e < .62))
    neck = (s >= .200) & (s < .36) & (e > .34)
    back = (s >= .30) & (e > .42 - .06 * np.clip((s - .30) / .15, 0, 1))
    breast = np.abs(s - (.300 + .035 * np.clip(e + .4, 0, 1))) < .017
    flank = (s > .30) & (s < .84) & (np.abs(e - .02) < .11)
    return head | neck | back | breast | flank | ((s > .90) & (e > -.1))


def _topology():
    nr, na = len(RINGS), AROUND
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(na), indexing="ij")
    a, b, c, d = i * na + j, i * na + (j + 1) % na, (i + 1) * na + j, (i + 1) * na + (j + 1) % na
    faces = [np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)]
    u = 2 * np.pi * np.arange(na) / na
    jog = [(a, b) for a in np.linspace(-.5, .5, 5) for b in np.linspace(-.5, .5, 5)]        # each point the mean of its own patch: soft edges, not steps
    dark = np.mean([_markings(np.repeat(np.clip(RINGS + a * .011, 0, 1), na), np.tile(np.sin(u + b * u[1]), nr)) for a, b in jog], 0)[:, None]
    col = [dark * DARK + (1 - dark) * PALE]
    first = nr * na
    ne, nc = len(EDGE), len(ACROSS)
    for side in (0, 1):                                                       # a blade: its upper face, then its lower one
        for face in (0, 1):
            i, j = (q.ravel() for q in np.meshgrid(np.arange(ne - 1), np.arange(nc - 1), indexing="ij"))
            a, b, c, d = first + i * nc + j, first + i * nc + j + 1, first + (i + 1) * nc + j, first + (i + 1) * nc + j + 1
            faces.append(np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]))
            mid = np.tile((ACROSS > .2) & (ACROSS < .9), ne) & np.repeat(EDGE < .9, nc)
            col.append(np.where(mid[:, None], UNDER, WING) if face else np.tile(WING, (ne * nc, 1)))
            first += ne * nc
    for side in (0, 1):                                                       # a foot: a shank with four sides, then the web: ankle, three toes, two notches
        k = first + np.arange(8)
        faces.append(np.array([[k[q], k[(q + 1) % 4], k[4 + (q + 1) % 4]] for q in range(4)] + [[k[q], k[4 + (q + 1) % 4], k[4 + q]] for q in range(4)]))
        w = first + 8 + np.arange(7)
        faces.append(np.array([[w[0], w[1], w[2]], [w[0], w[2], w[3]], [w[0], w[3], w[4]], [w[0], w[4], w[5]], [w[6], w[1], w[2]], [w[6], w[2], w[3]],
                               [w[6], w[3], w[4]], [w[6], w[4], w[5]]]))
        col.append(np.tile(FOOT, (15, 1)))
        first += 15
    m = len(FAN[0])
    k = np.arange(m - 1)
    faces.append(np.concatenate([np.stack([first + k, first + k + 1, first + m + k + 1], -1), np.stack([first + k, first + m + k + 1, first + m + k], -1)]))
    col.append(np.tile(DARK, (2 * m, 1)))
    return np.concatenate(faces), np.concatenate(col)


FACES, COLOURS = _topology()


def angles(pose: dict, i=0) -> dict:
    """A pose's own angles: every place along each blade, by the functions the physics uses."""
    one = {k: np.asarray(pose[k], float)[i:i + 1] for k in Birds.POSE if k in pose}
    one.setdefault("droop", np.zeros(1))
    b = BODY.Pose(**{k: np.ascontiguousarray(one[k]) for k in BODY.Pose._fields})
    w = np.array([[BODY._wing(0, s, float(e), b) for e in EDGE] for s in (0, 1)])
    return {"side": b.look[0, 0], "up": b.look[0, 1], "curl": b.curl[0], "arch": b.arch[0], "wing": w, "leg": b.leg[0], "web": b.web[0]}


def sent(bend, k, x) -> dict:
    """The same from what Unreal is sent: each blade by its angles at the shoulder and the tip, as its shader has them."""
    a = BODY.from_record(bend, k, x)
    far = np.clip(EDGE / .7, 0, 1.15)
    a["wing"] = np.array([np.stack([a["flap"][s, 0] + (a["flap"][s, 1] - a["flap"][s, 0]) * EDGE, np.full(len(EDGE), a["sweep"][s]),
                                    a["twist"][s, 0] + (a["twist"][s, 1] - a["twist"][s, 0]) * far], 1) for s in (0, 1)])
    return a


def points(pose: dict, i=0, gains=None):
    """The grey bird's points in its own axes: from a pose (Birds.pose(); `i`: which bird), or from `angles` or `sent`."""
    q, g = pose if "wing" in pose else angles(pose, i), gains or GAINS
    P, T, N, B = BODY.middle(RINGS, q["side"], q["up"], q["curl"], q["arch"], g)
    u = 2 * np.pi * np.arange(AROUND) / AROUND
    up = (TALLS[:, None] * LEN / 2 * np.sin(u)[None]) + (SAG(TALLS) + MIDS * LEN)[:, None]
    out = [(P[:, None] + N[:, None] * (WIDES[:, None] * LEN / 2 * np.cos(u)[None])[..., None] + B[:, None] * up[..., None]).reshape(-1, 3)]
    for side, sign in ((0, -1.0), (1, 1.0)):
        span, chord, nor = blade(sign, *q["wing"][side].T)
        step = np.diff(EDGE, prepend=0.0)[:, None] * (SPAN + .012)            # a blade whose tip hangs or lags is one line, root to tip
        line = HINGE * [sign, 1, 1] + np.cumsum((span + np.concatenate([span[:1], span[:-1]])) / 2 * step, 0)
        for face in (1.0, -1.0):
            along = -LEAD[:, None] + (LEAD + TRAIL)[:, None] * ACROSS[None]
            out.append((line[:, None] + chord[:, None] * along[..., None] + nor[:, None] * (face * .5 * THICK[:, None] * LENS[None])[..., None]).reshape(-1, 3))
    for side, sign in ((0, -1.0), (1, 1.0)):
        a, web = float(q["leg"][side]), float(q["web"][side])
        d, x, y = np.array([0, -np.sin(a), np.cos(a)]), np.array([1.0, 0, 0]), np.array([0, np.cos(a), np.sin(a)])
        hip = HIP * [sign, 1, 1] - .035 * d
        ankle = hip + .062 * d
        square = np.array([[-1, 0], [0, 1], [1, 0], [0, -1]])
        shank = [c + v[0] * r * x + v[1] * r * y for c, r in ((hip, .020), (ankle, .010)) for v in square]
        wide = .012 + .030 * web
        toes = [ankle + v * d + h * x for v, h in ((.066, -wide), (.060, -wide * .5), (.088, 0.0), (.060, wide * .5), (.066, wide))]
        out.append(np.array(shank + [ankle - .016 * d + .010 * y] + toes + [ankle - .016 * d - .010 * y]))
    P, T, N, B = (a[0] for a in BODY.middle([.945], q["side"], q["up"], q["curl"], q["arch"], g))
    root = P + B * (.024 * LEN + .010)
    out.append(np.concatenate([root + N * (FAN[0] * .7)[:, None], root + N * (FAN[0] * 1.15)[:, None] + T * FAN[1][:, None] - B * .006]))
    return np.concatenate(out)


# ------------------------------------------------------------------------------------------------------------- through the glass

def backdrop(name, pane, a):
    """The sketch's picture of one window with no bird (linear light), which of its points are wall or rim, and how far off its water ends. Kept: it takes a minute."""
    from aquarium.service.world import base
    from aquarium.tools import scene_film as F

    def make():
        img, kind, info = K.window(pane, a)
        return {"img": img, "kind": kind, "far": info["far"]}
    return F.kept(f"penguins-window-{name}-{a.width}", make, K.__file__, PS.__file__, base.SCENES / "penguins.json")


class Windows:
    """Both TVs: draws birds through each porthole."""

    def __init__(self, width=960):
        from aquarium.tools import scene_film as F
        self.F, self.size = F, (width, width * 9 // 16)
        self.tvs = {n: p for n, p in K.panes()[0].items() if n in ("south-screen", "north-screen")}
        a = SimpleNamespace(width=width, ring=K.RING, glass=K.GLASS, bulge=K.BULGE, deep=K.RIM_DEEP, marker=False)
        self.glass = {n: PS.Glass(p, K.SCENE["window"]) for n, p in self.tvs.items()}
        self.top = self.glass["south-screen"].gc[1] + K.SCENE["set"]["level"]
        self.back = {n: backdrop(n, p, a) for n, p in self.tvs.items()}
        self.water = F.Water(np.array([.80, .97, 1.0]), K.VEIL, K.LOSS)
        self.skin = F.Plain(points(Birds(1).pose()), FACES, COLOURS)

    def things(self, name, birds):
        """What scene_film draws for one window: each bird in sight (its middle, its axes, its points in its own axes) and its double in the surface, as
        the dome shows them."""
        g, top, out = self.glass[name], self.top, []
        for X, R, P in birds:
            if not g.seen(X + np.array([[0.0], [-.3], [.3]]) * R[:, 2])[1].any():
                continue
            P = (P() if callable(P) else P) @ R.T + X
            P[:, 1] = np.minimum(P[:, 1], top - .002)                         # what stands out of the water is not seen from below
            for Q in (P, P * [1, -1, 1] + [0, 2 * top, 0]):
                V, ok = g.body(Q)
                if ok.any():
                    out.append((self.skin, V, R))
        return out

    def picture(self, name, birds, t, over=None):
        """over(picture): draws more on it (bubbles) before the wall and the rim cover it."""
        back = self.back[name]
        wall = np.isin(back["kind"], (K.ROCKWALL, K.RIM))
        veil = np.broadcast_to(K.VEIL, back["img"].shape)
        pic = self.F.picture(self.things(name, birds), self.tvs[name], t, lambda size, t, pane: (back["img"], veil), self.water, self.size).copy()
        if over is not None:
            pic = over(name, pic)
        srgb = self.F.CURVE[(np.clip(back["img"], 0, 1) ** .5 * 4095).astype(int)].astype(np.uint8)
        pic[wall] = srgb[wall]
        return pic


# ------------------------------------------------------------------------------------------------------------- as the film's camera stood

class Camera:
    """A flat pane beside the bird: the film was taken through a flat panel by somebody who followed the bird with the camera. It stands still
    and turns to follow. The pool here is a flat pale floor and the surface from below, enough to read the bird's motion against."""

    def __init__(self, at, size=(640, 208), field=np.radians(44), floor=-1.5, top=0.0, below=0.0):
        from aquarium.tools import scene_film as F
        self.F, self.at, self.size, self.field, self.floor, self.top = F, np.asarray(at, float), size, field, floor, top
        self.below = np.array([0.0, -below, 0.0])                             # it frames the bird this far above the picture's middle
        self.aim = None
        self.water = F.Water(np.array([.80, .97, 1.0]), K.VEIL, K.LOSS)
        self.skin = F.Plain(points(Birds(1).pose()), FACES, COLOURS)

    def pane(self, target):
        target = target + self.below
        self.aim = target.copy() if self.aim is None else self.aim + (target - self.aim) * .35
        f = _unit(self.aim - self.at)
        right = _unit(np.cross(f, [0, 1.0, 0]))
        up = np.cross(right, f)
        w = 2 * np.tan(self.field / 2)
        h = w * self.size[1] / self.size[0]
        ll = self.at + f - right * w / 2 - up * h / 2
        return {"eye": self.at, "ll": ll, "lr": ll + right * w, "ul": ll + up * h}

    def background(self, size, t, pane):
        eye, ll, right, up, out, width, height, glass = self.F.frame(pane)
        u, v = np.meshgrid((np.arange(size[0]) + .5) / size[0], 1 - (np.arange(size[1]) + .5) / size[1])
        d = _unit(ll + right * (u * width)[..., None] + up * (v * height)[..., None] - eye)
        dy = d[..., 1]
        far = np.where(dy > 1e-4, (self.top - eye[1]) / np.maximum(dy, 1e-4), np.where(dy < -1e-4, (self.floor - eye[1]) / np.minimum(dy, -1e-4), 1e3))
        hit = eye + d * far[..., None]
        x, z = hit[..., 0], hit[..., 2]
        net = 1 - np.abs(np.sin(11 * x + 1.6 * np.sin(7.3 * z + 1.9 * t) + .8 * np.sin(4.1 * x - 1.1 * t)) * np.sin(9.4 * z + 1.5 * np.sin(8.1 * x - 1.6 * t) + .9 * np.sin(3.7 * z + t)))
        net = .55 + (net - .55) * np.exp(-far / 5.0)                          # a hand's breadth between the bright lines, as on the film's floor; far off they run together
        own = np.where(dy > 0, .55 + .3 * net ** 4, .62 + .25 * net ** 5)
        keep = np.exp(-K.LOSS * np.minimum(far, 60.0)[..., None])
        veil = np.broadcast_to(K.VEIL, keep.shape)
        return own[..., None] * keep + veil * (1 - keep), veil

    def picture(self, state, t, who=0):
        X = state["X"][who]
        pane = self.pane(X)
        things = []
        for i in range(len(state["X"])):
            P = (state["P"][i] if "P" in state else points(state, i)) @ state["R"][i].T + state["X"][i]
            P[:, 1] = np.minimum(P[:, 1], self.top - .002)
            things += [(self.skin, P, state["R"][i]), (self.skin, P * [1, -1, 1] + [0, 2 * self.top, 0], state["R"][i])]
        return self.F.picture(things, pane, t, self.background, self.water, self.size)


# ------------------------------------------------------------------------------------------------------------- one bird, for the checks and the judging

def alone(what, seconds, seed=1, tweak=None):
    """One bird in open water 1.6 m deep, with one urge fired by hand at second 1 (the pond's birds fire their own): the states at 60 a second.
    `what`: "dive" (afloat, then under to .45 m at 1.3 m/s, up again at 2.4), "pass" (under, gliding; it stops wanting speed at 3 and comes up),
    "turn" (under at 1.2 m/s, then turns back on itself at 4), "hull" (afloat, paddling)."""
    pool = SimpleNamespace(top=0.0, deep=0.0, floor=lambda x, z: np.full(np.shape(x), -1.6))
    w = Pond(1, seed, pool, at=[0, -.04, -50.0], yaw=np.pi / 2)
    m, out = w.reflex, []
    m.speed[:] = .30
    m.keel[0, 1] = LAID                                                       # the wing on the camera's side laid back, the other hanging (0:49 to 0:51)
    if tweak:
        tweak(w)
    for k in range(int(seconds * 120)):
        t = k / 120
        if what == "dive":
            m.afloat[:] = not (1.0 <= t < 2.4)
            if 1.0 <= t < 2.4:
                m.speed[:], m.climb[:] = 1.3, float(np.clip(1.9 * (-.45 - w.swim.X[0, 1]), -STEEP, .45))
            elif t >= 2.4:
                m.afloat[:] = w.swim.X[0, 1] > -.14
                m.speed[:], m.climb[:] = (.30, 0.0) if m.afloat[0] else (0.0, .22)
        elif what in ("pass", "turn"):
            m.afloat[:] = t < 1.0
            if t >= 1.0:
                m.speed[:], m.climb[:] = 1.25, float(np.clip(1.3 * (-.8 - w.swim.X[0, 1]), -.5, .45))
            if what == "pass" and t >= 3.4:
                m.speed[:], m.climb[:] = 0.0, .22
                m.afloat[:] = w.swim.X[0, 1] > -.14
            if what == "turn" and t >= 4.0:
                yaw = float(np.arctan2(m.fwd[0, 0], -m.fwd[0, 2]))
                first = yaw if t < 4.001 else first
                err = (first - yaw + 1.0) % (2 * np.pi) - 1.0 - 2.9                    # to its left, away from the camera, as the film's bird
                m.turn[:] = float(np.clip(2.6 * err, -4.5, 4.5))
                m.speed[:] = 1.25 * (.6 if abs(err) > 1.2 else 1.0)
        w.step()
        if k % 2 == 1:
            s = w.state()
            s.update(t=w.t, u=float(m.now[0]), pitch=float(m.pitch[0]), beating=bool(m.beating[0]), roll=float(m.roll[0]), xi=w.swim.xi[0].copy())
            out.append(s)
    return out


def check():
    np.set_printoptions(precision=3, suppress=True)
    print(f"mass moved {MASS:.2f} kg; lighter than water by {BUOY} N; pivot {PIVOT:.3f}")
    for what, seconds in (("hull", 8), ("dive", 6), ("pass", 7), ("turn", 7)):
        s = alone(what, seconds)
        print("---", what)
        for a in s[29::30]:
            X, f = a["X"][0], -a["R"][0][:, 2]
            print(f"t {a['t']:4.1f}  x {X[0]:6.2f} y {X[1]:6.3f} z {X[2] + 50:6.2f}  u {a['u']:5.2f}  pitch {np.degrees(a['pitch']):6.1f}  roll {np.degrees(a['roll']):6.1f}"
                  f"  yaw {np.degrees(np.arctan2(f[0], -f[2])):7.1f}  beat {int(a['beating'])} ph {a['phase'][0]:5.2f}  curl {a['curl'][0]:5.2f}  look {a['look'][0]}")


def chatter(seconds=20.0):
    """The plan's check (docs/AQUARIUM_DAY.md, "Using swim.py"): over a steady 20 s, the share of steps in which the step-to-step change of each
    control, and of the body's turning rates, reverses sign. Over 10 to 20 % is chatter: a reflex answering its own last step. Two steady
    states: under water at 1.25 m/s holding a depth (it beats and glides), and afloat paddling. Controls that only ever go one way in a beat
    (the phase) are left out; a control is counted only on steps in which it moved."""
    pool = SimpleNamespace(top=0.0, deep=0.0, floor=lambda x, z: np.full(np.shape(x), -1.6))
    worst = 0.0
    for what in ("under water", "afloat"):
        w = Pond(1, 1, pool, at=[0, -.04, -50.0], yaw=np.pi / 2)
        m, b = w.reflex, w.b
        names = ("twist", "reach", "look", "feather", "leg", "web", "arch", "curl", "held", "mix", "power", "big")
        log = {k: [] for k in names + ("turning rates",)}
        for k in range(int((seconds + 6) * 120)):
            if what == "under water":
                m.afloat[:] = k < 120
                m.speed[:], m.climb[:] = (1.25, float(np.clip(1.3 * (-.8 - w.swim.X[0, 1]), -.5, .45))) if k >= 120 else (.3, 0.0)
            else:
                m.afloat[:], m.speed[:], m.climb[:] = True, .30, 0.0
            w.step()
            if k >= 6 * 120:
                for n in names:
                    log[n].append(np.ravel(getattr(b, n)).copy())
                log["turning rates"].append(w.swim.xi[0, 3:6].copy())
        print(f"--- {what}: share of steps on which each control turned back on itself (of the steps on which it moved)")
        for n, v in log.items():
            d = np.diff(np.array(v), axis=0)
            moving = (np.abs(d[1:]) > 1e-9) & (np.abs(d[:-1]) > 1e-9)
            rev = ((d[1:] * d[:-1]) < 0) & moving
            share = rev.sum(0) / np.maximum(moving.sum(0), 1)
            share = np.where(moving.mean(0) > .02, share, 0.0)
            worst = max(worst, float(share.max()))
            print(f"  {n:14s} {np.round(share, 3)}   moving on {np.round(moving.mean(0), 2)} of steps")
    print(f"worst {worst:.1%}: " + ("CHATTER" if worst > .10 else "no chatter (under 10 %)"))
    return worst


MOMENTS = (("dive", .5, "floating at the surface"), ("dive", 1.2, "tips head down"), ("dive", 1.5, "going under"), ("dive", 1.72, "wings thrown out"),
           ("dive", 1.95, "next beat"), ("dive", 2.75, "up again gliding"), ("tv", 0, "the empty window"), ("hull", 4.0, "a hull paddling past"),
           ("pass", 3.9, "close pass, rising"), ("pass", 4.3, "wings folded back gliding"), ("turn", 4.12, "over the floor, starts to turn"), ("turn", 4.62, "curls to turn"))


def _camera_for(what, states):
    k = {"dive": 1.5, "hull": 4.0, "pass": 4.1, "turn": 4.3}[what]
    X = states[min(int(k * 60), len(states) - 1)]["X"][0]
    high = {"dive": -.20, "hull": -.20, "pass": X[1] - .12, "turn": X[1] + .60}[what]      # the film's camera: under the surface, or by the bird
    return Camera(np.array([X[0], high, X[2] + 1.5]), below=.12 if what == "hull" else .04 if what == "dive" else 0.0)


def _label(img, text):
    from PIL import Image, ImageDraw
    im = Image.fromarray(img)
    out = Image.new("RGB", (im.width, im.height + 22), (14, 14, 14))
    out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((4, im.height + 5), text, fill=(225, 225, 225))
    return out


def sheet(tiles, cols, path, title=None, above=None):
    from PIL import Image, ImageDraw
    w, h = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    head = 26 if title else 0
    out = Image.new("RGB", (cols * (w + 4), head + rows * (h + 4)), (14, 14, 14))
    if title:
        ImageDraw.Draw(out).text((6, 7), title, fill=(235, 235, 235))
    for k, im in enumerate(tiles):
        out.paste(im, ((k % cols) * (w + 4), head + (k // cols) * (h + 4)))
    if above is not None:
        top = Image.open(above).convert("RGB")
        top = top.resize((out.width, round(top.height * out.width / top.width)))
        both = Image.new("RGB", (out.width, top.height + out.height), (14, 14, 14))
        both.paste(top, (0, 0))
        both.paste(out, (0, top.height))
        out = both
    out.save(path, quality=90)
    print(path)


def judge(path, above=None):
    """Twelve moments of ours, laid out as the film's sheet is: the same order and the same gaps in time."""
    runs, cams, tiles = {}, {}, []
    for what, at, text in MOMENTS:
        if what == "tv":
            win = Windows(640)
            pic = win.picture("south-screen", [], 0.0)[30:238]
        else:
            if what not in runs:
                runs[what] = alone(what, {"dive": 4, "hull": 5, "pass": 5.5, "turn": 5.5}[what])
                cams[what] = _camera_for(what, runs[what])
            s = runs[what]
            for k in range(max(int(at * 60) - 6, 0), int(at * 60) + 1):        # let the camera settle on the bird
                cams[what].pane(s[k]["X"][0])
            pic = cams[what].picture(s[int(at * 60)], at)
        tiles.append(_label(pic, f"{what} {at:.1f} s  {text}"))
    sheet(tiles, 4, path, "Ours: one grey bird, the same moments (the urge fired by hand at second 1; the camera stands 1.5 m off and turns to follow)", above)


def strip(what, path, rate=None, start=None, count=12):
    """A strip of one event as the film's strips were cut: the dive and the hull at 5 a second, the pass and the turn at 8."""
    rate = rate or {"dive": 5, "hull": 5, "pass": 8, "turn": 8}[what]
    start = {"dive": .5, "hull": 2.0, "pass": 3.2, "turn": 3.6}[what] if start is None else start
    s = alone(what, start + count / rate + .2)
    cam = _camera_for(what, s)
    tiles = []
    for j in range(count):
        t = start + j / rate
        for k in range(max(int(t * 60) - 6, 0), int(t * 60) + 1):
            cam.pane(s[k]["X"][0])
        tiles.append(_label(cam.picture(s[int(t * 60)], t), f"{what} {t:.2f} s"))
    sheet(tiles, 4, path, f"Ours: {what}, {rate} frames a second")


def compare(path, *pictures):
    """The film's sheets and ours one under the other, all as wide as the first."""
    from PIL import Image
    ims = [Image.open(q).convert("RGB") for q in pictures]
    w = min(2560, ims[0].width)
    ims = [im.resize((w, round(im.height * w / im.width))) for im in ims]
    out = Image.new("RGB", (w, sum(im.height + 8 for im in ims)), (14, 14, 14))
    y = 0
    for im in ims:
        out.paste(im, (0, y))
        y += im.height + 8
    out.save(path, quality=88)
    print(path)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "check":
        check()
    elif a[0] == "chatter":
        chatter()
    elif a[0] == "judge":
        judge(a[1], a[2] if len(a) > 2 else None)
    elif a[0] == "strip":
        strip(a[1], a[2], *(float(x) for x in a[3:5]))
    elif a[0] == "compare":                                                   # compare OUT.jpg the film's sheet, ours, the film's strip, ours ...
        compare(a[1], *a[2:])
    else:
        raise SystemExit(__doc__)

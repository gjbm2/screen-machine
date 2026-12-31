"""The four kinds of aquarium/service/tests/fins_kinds.py, tried and looked at: numbers, strips beside the film's, a plain film.

    aquarium/tools/builder_cpu.sh python aquarium/handover/wip/platform/fins_show.py gait                    # what the tail gives at a beat and a swing
    ...                                                                              trial [kind]            # stations, turns, backing, rising, a dart, a tip
    ...                                                                              strip KIND SHOW OUT.jpg [film.jpg]     # one of SHOWS, the film's strip above it
    ...                                                                              film OUT.mp4 [seconds]  # the four in one box

Everything drawn is drawn from the record (`Bodies.state`) and the blade's law, as the shader draws it: what is not in the record is not seen here either."""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.tests import fins_kinds as FK
from aquarium.service.world import fins as FN
from aquarium.service.world import solids as SO

DT = 1 / 120
KINDS = ("clown", "mbuna", "discus", "ryukin")


def one(kind, n=1, seed=0):
    return FK.school(**{k: (n if k == kind else 0) for k in KINDS}, seed=seed)


def angles(b, i=0):
    f = -b.R[i, :, 2]
    return np.degrees([np.arctan2(f[0], -f[2]), np.arcsin(np.clip(f[1], -1, 1)), np.arcsin(np.clip(b.R[i, 1, 0], -1, 1))])


# ------------------------------------------------------------------------------------------------------------------ numbers

def gait(kinds=KINDS[:3]):
    for kind in kinds:
        for amp in (.3, .6, 1.0):
            out = []
            for hz in (2.0, 4.0, 8.0):
                b = one(kind)
                b.fresh = False
                N = b.now
                for q in range(int(3 / DT)):
                    N.phase[:] += hz * DT
                    N.amp[:], N.work[:], N.cmd[:] = amp, 0.0, 0.0
                    b._shape(DT)
                    b.swim.step(DT)
                    if q == int(2 / DT):
                        x0 = b.X[0].copy()
                v = np.linalg.norm(b.X[0] - x0) / (1 - DT) / b.L[0]
                out.append(f"{hz:.0f} Hz {v:.2f} L/s ({v / hz:.2f} a beat)")
            print(kind, "swing", amp, "|", ", ".join(out))


def trial(kinds=KINDS, seconds=6.0):
    """Every case is a fish of its own, all in one run."""
    places = {"ahead": (0, 0, -1), "right": (1, 0, 0), "behind": (0, 0, .7), "above": (0, .8, 0), "below": (0, -.8, 0), "up and right": (.7, .6, -.3), "far": (3, .5, -4)}
    turns = ((30, 0), (90, 0), (180, 0), (150, 1))
    m, a, t = len(places), len(places), len(turns)
    n = m + t + 3                                                                       # and a tip, a dart, a swim
    b = FK.school(**{k: (n if k in kinds else 0) for k in KINDS})
    who = [np.arange(g.first, g.first + g.m) for g in b.groups if g.m]
    X0, L, to = b.X.copy(), b.L, np.zeros((b.n, 3))
    for w in who:
        to[w[:m]] = X0[w[:m]] + np.array(list(places.values()), float) * L[w[:m], None]
        b.stay[w[m:m + t + 1]] = True
        b.face[w[m:m + t]] = np.radians([d for d, _ in turns])
        b.urgent[w[m:m + t]] = [u for _, u in turns]
        b.tip[w[m + t]] = np.radians(-35)
    at = np.concatenate([w[:m] for w in who])
    tip, dart, swim = (np.array([w[m + t + q] for w in who]) for q in range(3))
    K = b.K[b.kind]
    b.want[dart, 2], b.urgent[dart] = -K[dart, FN.COL["fastest"]] * L[dart], 1.0
    X, Q, V, U = [], [], [], []
    for q in range(int(seconds / DT)):
        if q % 6 == 0:
            b.go_to(to[at], who=at)
        s = q * DT
        b.want[swim] = np.stack([.5 * K[swim, 0] * np.sin(.5 * s), .3 * np.sin(.31 * s) + 0 * L[swim], -.8 * K[swim, 1] * (.6 + .4 * np.sin(.2 * s))], 1) * L[swim, None]
        b.step(DT)
        f = -b.R[:, :, 2]
        X.append((b.X - X0) / L[:, None]), V.append(np.linalg.norm(b.xi[:, :3], axis=1) / L)
        Q.append(np.stack([np.arctan2(f[:, 0], -f[:, 2]), np.arcsin(np.clip(f[:, 1], -1, 1)), np.arcsin(np.clip(b.R[:, 1, 0], -1, 1))], 1)), U.append(b.controls())
    X, V, Q, U = np.array(X), np.array(V), np.degrees(np.unwrap(np.array(Q), axis=0)), np.array(U)
    late = slice(int(-2 / DT), None)
    first = lambda ok: round(float(np.argmax(ok)) * DT, 2) if ok.any() else None        # noqa: E731
    for w in who:
        print("==", b.groups[b.kind[w[0]]].row["name"])
        for i, name in zip(w, places):
            off = np.linalg.norm(X[:, i] - (to[i] - X0[i]) / L[i], axis=1)
            print(f"  {name:13s} there after {first(off < .3)} s; then {off[late].mean():.2f} L off at {V[late, i].mean():.2f} L/s, nose {np.abs(Q[late, i, 1]).mean():.0f}, "
                  f"roll {np.abs(Q[late, i, 2]).mean():.0f} (most {np.abs(Q[:, i, 2]).max():.0f}) deg; heading {Q[-1, i, 0]:.0f}; chatter {FN.chatter(U[late, i]).max():.2f}")
        for i, (d, u) in zip(w[m:], turns):
            print(f"  turn {d:3d} urgent {u}: within 12 deg after {first(np.abs(np.abs(Q[:, i, 0]) - d) < 12)} s, goes to {np.abs(Q[:, i, 0]).max():.0f}, ends {abs(Q[-1, i, 0]):.0f}; "
                  f"drifted {np.linalg.norm(X[:, i], axis=1).max():.2f} L; roll at most {np.abs(Q[:, i, 2]).max():.0f}, nose {np.abs(Q[:, i, 1]).max():.0f}")
        i, j, k = w[m + t:]
        print(f"  tip -35: nose {Q[late, i, 1].mean():.0f}, roll {np.abs(Q[late, i, 2]).mean():.0f}, moved {np.linalg.norm(X[-1, i]):.2f} L")
        print(f"  dart: {-X[int(.2 / DT), j, 2]:.2f} L in 0.2 s, {-X[int(.5 / DT), j, 2]:.2f} L in 0.5 s, {V[int(.5 / DT), j]:.1f} L/s")
        print(f"  swim: {V[late, k].mean():.2f} L/s; chatter", np.round(FN.chatter(U[int(2 / DT):, k]), 2))


# ------------------------------------------------------------------------------------------------------------------ drawing

def _grid(r, c, wrap=False):
    i, j = np.meshgrid(np.arange(r - 1), np.arange(c if wrap else c - 1), indexing="ij")
    a, b, d, e = i * c + j, i * c + (j + 1) % c, (i + 1) * c + j, (i + 1) * c + (j + 1) % c
    return np.concatenate([np.stack([a, b, e], -1), np.stack([a, e, d], -1)]).reshape(-1, 3)


class Mesh:
    """A plain fish from a kind's outline: body, fins, eyes; the side fins from the blade's law."""

    def __init__(self, row, fan=False):
        self.row, body = row, row["body"]
        o = np.asarray(body["outline"], float)
        at = lambda c, s: np.interp(s, o[:, 0], o[:, c])                               # noqa: E731
        ends = body.get("tail_from", .78)
        parts, faces, col, n = [], [], [], 0

        def add(P, F, c):
            nonlocal n
            parts.append(P), faces.append(F + n), col.append(np.broadcast_to(np.asarray(c, float), (len(P), 3)))
            n += len(P)
        s = np.linspace(0, min(ends + .04, 1.0), 26) ** 1.0
        u = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        y = np.where(np.sin(u) > 0, at(1, s)[:, None], at(2, s)[:, None]) * np.sin(u)
        x = at(3, s)[:, None] / 2 * np.cos(u)[None]
        shade = {"clownfish": .28, "mbuna": .32, "discus": .30, "ryukin": .30}[row["name"]]
        c = np.full((26, 14), shade)
        if row["name"] == "clownfish":
            c[((s > .17) & (s < .25)) | ((s > .43) & (s < .53)) | ((s > .72) & (s < .79))] = .8
        if row["name"] in ("mbuna", "discus"):
            c[(np.floor(s * 18) % 2 == 0)] *= .55
        add(np.stack([x, y, np.broadcast_to(s[:, None], x.shape)], -1).reshape(-1, 3), _grid(26, 14, True), np.repeat(c.reshape(-1, 1), 3, 1))
        for sg in (-1, 1):                                                              # eyes
            v = np.linspace(0, 2 * np.pi, 8, endpoint=False)
            e = np.stack([np.full(8, sg * (at(3, .11) / 2 * 1.02)), .25 * at(1, .11) + .02 * np.sin(v), .11 + .02 * np.cos(v)], -1)
            add(e, np.array([[0, k, k + 1] for k in range(1, 7)]), .02)
        z = np.linspace(.25, min(ends, .98) - .02, 12)
        for sg, edge in ((1, 1), (-1, 2)):                                              # the soft fins, above and below
            h0, h1 = sg * at(edge, z) * .95, sg * (at(edge, z) + at(4, z) * .5 + .004)
            g = np.linspace(0, 1, 3)
            add(np.stack([np.zeros((12, 3)), h0[:, None] + (h1 - h0)[:, None] * g, np.broadcast_to(z[:, None], (12, 3))], -1).reshape(-1, 3), _grid(12, 3), .22)
        if not fan:
            z = np.linspace(ends, 1.0, 6)
            h = .5 * (at(1, z) + at(2, z) + at(4, z))
            g = np.linspace(-1, 1, 5)
            add(np.stack([np.zeros((6, 5)), h[:, None] * g[None], np.broadcast_to(z[:, None], (6, 5))], -1).reshape(-1, 3), _grid(6, 5), .20)
        self.rest, self.n = np.concatenate(parts), n
        self.fan = fan
        leaf = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
        f = [np.concatenate(faces), leaf + n, leaf + n + 6]
        c = [np.concatenate(col), np.full((12, 3), .62)]
        if fan:
            f += [_grid(4, 5) + n + 12, _grid(4, 5) + n + 32]
            c.append(np.full((40, 3), .24))
        self.faces, self.colours = np.concatenate(f), np.concatenate(c)

    def points(self, b, i):
        g = next(g for g in b.groups if g.who.start <= i < g.who.stop)
        k, st = b.kind[i], b.state(slice(i, i + 1))
        body, side, L = self.row["body"], self.row["body"]["side"], b.L[i]
        S, d = np.linspace(0, 1, 65), 1 / 64
        a0, a1, a2 = body["swing"]
        amp, bend = st["amp"][0] * b.K[k, FN.COL["amp_most"]], st["bend"][0] * b.K[k, FN.COL["bend_most"]]
        a, ph = a0 + a1 * S + a2 * S * S, 2 * np.pi * (st["phase"][0] - S / body["wave"])
        ang = np.arctan(amp * ((a1 + 2 * a2 * S) * np.sin(ph) - a * 2 * np.pi / body["wave"] * np.cos(ph))) + bend * (S - body["pivot"])
        run = lambda q: np.concatenate([[0], np.cumsum((q[1:] + q[:-1]) / 2)]) * d      # noqa: E731
        x, z = run(np.sin(ang)), run(np.cos(ang))
        x += amp * np.interp(body["pivot"], S, a * np.sin(ph)) - np.interp(body["pivot"], S, x)
        z -= np.interp(body["pivot"], S, z)
        s = self.rest[:, 2]
        A, X, Z = (np.interp(s, S, q) for q in (ang, x, z))
        P = [np.stack([X + self.rest[:, 0] * np.cos(A), self.rest[:, 1], Z - self.rest[:, 0] * np.sin(A)], 1)]
        root_s = side["at"]
        A, X, Z = (float(np.interp(root_s, S, q)) for q in (ang, x, z))
        M = np.array([[np.cos(A), 0, np.sin(A)], [0, 1, 0], [-np.sin(A), 0, np.cos(A)]])
        out = float(np.interp(root_s, [r[0] for r in body["outline"]], [r[3] for r in body["outline"]])) / 2
        kk, xx = st["k"][0], st["x"][0]
        for sd in (0, 1):
            a_, d_, f_ = FN.blade(st["pect"][0], sd, kk[sd], kk[2] + (xx[0] if sd == 0 else -xx[0]), st["pamp"][0], xx[1], *b.B[k])
            ax = np.array(FN.blade_axes(sd, a_, d_, f_))
            e, c = ax[:3], np.cross(ax[3:], ax[:3])
            r = np.array([(-1 if sd == 0 else 1) * out, side["up"], 0])
            wide = side["area"] / side["long"]
            fan = np.array([[0, 0], [.75, -.62], [.95, -.35], [1.0, 0], [.95, .35], [.75, .62]])
            P.append((r + fan[:, :1] * side["long"] * e + fan[:, 1:] * wide * 1.3 * c) @ M.T + [X, 0, Z])
        P = np.concatenate(P) * L
        if self.fan:
            q, ex = b.p, g.extra[i - g.first]
            op = g.mem["tail"][i - g.first, FK.OPEN]
            for sd in (0, 1):
                root = np.array([0, .02, .38]) * L
                rows = [root + np.linspace(-1, 1, 5)[:, None] * np.array([0, .035, 0]) * L]
                for j in range(3):
                    e = ex[2 * j + sd]
                    h = (FK.ALONG[j] + 1 / 6) * FK.LONG * L * np.sin(op * FK.FAN)
                    rows.append(q.r[e] + q.t[e] * FK.LONG * L / 6 + np.linspace(-1, 1, 5)[:, None] * h * q.b[e])
                P = np.concatenate([P, np.concatenate(rows)])
        return P @ b.R[i].T + b.X[i]


class Shot:
    """A camera in the water: `at` its middle, `wide` metres across there, from the side `yaw`, `up` degrees above."""

    def __init__(self, at, wide, yaw=0.0, up=8.0, size=(480, 270), away=6.0):
        y, u = np.radians([yaw, up])
        back = np.array([np.sin(y) * np.cos(u), np.sin(u), np.cos(y) * np.cos(u)])
        right = np.array([np.cos(y), 0, -np.sin(y)])
        top = np.cross(back, right)
        at, w, h = np.asarray(at, float), wide, wide * size[1] / size[0]
        ll = at - right * w / 2 - top * h / 2
        self.pane, self.size = {"eye": at + back * away * wide, "ll": ll, "lr": ll + right * w, "ul": ll + top * h}, size

    def picture(self, things, ss=2):
        from aquarium.tools import scene_film as F
        g = np.linspace(1.3, .7, self.size[1] * ss)[:, None, None] * np.array([.05, .09, .14])

        def back(size, t, pane):
            img = np.ascontiguousarray(np.broadcast_to(np.linspace(1.3, .7, size[1])[:, None, None] * np.array([.05, .09, .14]), (size[1], size[0], 3)))
            return img, img
        return F.picture(things, self.pane, 0.0, back, F.Water(np.array([1.0, 1.0, 1.0]), np.array([.05, .09, .14]), np.array([.05] * 3)), self.size, ss)


class Drawn:
    def __init__(self, b):
        from aquarium.tools import scene_film as F
        self.b = b
        self.mesh = [Mesh(g.row, g.row["name"] == "ryukin") for g in b.groups]
        self.skins = [F.Plain(np.zeros((len(self.mesh[k].colours), 3)), self.mesh[k].faces, self.mesh[k].colours) for k in b.kind]

    def things(self):
        b = self.b
        return [(self.skins[i], self.mesh[b.kind[i]].points(b, i), b.R[i]) for i in range(b.n)]


def turn_to(deg, urgent=0.0, tip=0.0, at=0.0):
    def f(b, t):
        b.stay[:], b.want[:] = True, 0.0
        b.face[:], b.urgent[:], b.tip[:] = (np.radians(deg), urgent, np.radians(tip)) if t > at else (b.face[0], 0.0, 0.0)
    return f


def path(*places, pace=1.0, face=None):
    """Places in lengths, each with the second it is thought of: ((t, (x, y, z)), ...)."""
    def f(b, t):
        p = [q for w, q in places if t >= w][-1]
        b.go_to(np.array([p], float) * b.L[0], face=face, pace=pace)
    return f


# name: (heading it begins with, degrees; what it wants; the first second drawn; seconds between frames; frames; yaw and height of the camera; lengths across)
SHOWS = {
    "turn": (-90, turn_to(90, urgent=.6, at=1.0), 1.0, .1, 16, 0, 10, 2.4),
    "around": (0, turn_to(-90, at=1.0), 1.0, .2, 16, 0, 8, 2.2),
    "swim": (-90, path((0, (0, 0, 0)), (1, (3, -.4, 0))), 1.0, .27, 16, 0, 8, 5.0),
    "waddle": (90, path((0, (0, 0, 0)), (1, (.5, .6, .2)), (2.0, (.9, -.3, -.4))), 0.9, .1, 24, 20, 14, 2.6),
    "browse": (-150, lambda b, t: turn_to(-90, tip=-28 if t > 1.0 else 0)(b, t), .8, .2, 16, 0, 8, 2.2),
    "off": (90, path((0, (0, 0, 0)), (1, (-1.2, .3, -3))), .9, .2, 16, 0, 10, 3.6),
    "dart": (90, lambda b, t: (path((0, (0, 0, 0)), (1, (3.5, -.8, 0)))(b, t), b.urgent.__setitem__(slice(None), 1.0 if 1 < t < 1.35 else 0.0),
                               b.want.__setitem__(slice(None), b.want * (6.0 if 1 < t < 1.3 else 1.0))), 1.0, .067, 16, 0, 8, 4.2),
}


def strip(kind, show, out, film=None, size=(320, 180), cols=8):
    from PIL import Image
    yaw, does, begin, gap, frames, cam, up, wide = SHOWS[show]
    b = one(kind)
    b.swim.R[:] = SO.axes(yaw)
    b.R[:] = b.swim.R
    b.face[:] = np.radians(yaw)
    d = Drawn(b)
    pics, nxt = [], begin
    shot = None
    for q in range(int((begin + gap * frames) / DT) + 1):
        t = q * DT
        if q % 6 == 0:
            does(b, t)
        b.step(DT)
        if t >= nxt - 1e-6 and len(pics) < frames:
            if shot is None:
                shot = Shot(b.X[0] + (np.array([{"swim": 1.6, "dart": 1.6, "waddle": .5}.get(show, 0), 0, 0]) * b.L[0]), wide * b.L[0], cam, up, size)
            pics.append(shot.picture(d.things()))
            nxt += gap
    pics += [np.zeros_like(pics[0])] * (-len(pics) % cols)
    sheet = np.concatenate([np.concatenate(pics[i:i + cols], 1) for i in range(0, len(pics), cols)])
    im = Image.fromarray(sheet)
    if film:
        top = Image.open(film).convert("RGB")
        top = top.resize((im.width, round(top.height * im.width / top.width)))
        both = Image.new("RGB", (im.width, im.height + top.height + 8), (200, 60, 60))
        both.paste(top, (0, 0)), both.paste(im, (0, top.height + 8))
        im = both
    im.save(out, quality=88)
    print(out, im.size)


def film(out, seconds=10, size=(640, 360), fps=30):
    """All four kinds in one box with two stones, each going to places of its own choosing: about its height, now near, now far, hanging there a while."""
    from aquarium.tools import scene_film as F
    b = FK.school(clown=3, mbuna=2, discus=2, ryukin=1)
    rng = np.random.default_rng(4)
    stones = [((.25, -.18, -.2), (.13, .09, .10)), ((-.3, -.2, -.25), (.10, .07, .09))]
    S = SO.make([{"box": (-.55, .55, -.27, .30, -.45, .1)}], [{"form": "ellipsoid", "at": c, "half": h} for c, h in stones])
    b.X[:] = np.stack([np.linspace(-.45, .45, b.n), rng.uniform(-.05, .2, b.n), rng.uniform(-.3, 0, b.n)], 1)
    b.swim.X[:] = b.X
    T = SO.Touch(b.p, 0, b.half, b.tall)
    to, face, until = b.X.copy(), np.full(b.n, np.nan), rng.uniform(.2, 2, b.n)
    d, shot = Drawn(b), Shot((0, 0, -.15), 1.12, 0, 5, size)
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 24, endpoint=False), np.linspace(0, np.pi, 14))
    ball = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], -1).reshape(-1, 3)
    rocks = [(F.Plain(np.zeros((len(ball), 3)), _grid(14, 24, True)[:, ::-1], np.full((len(ball), 3), .16)), ball * h + np.array(c), np.eye(3)) for c, h in stones]
    movie, nxt = F.Film(out, size, fps), 0.0
    for q in range(int((seconds + 2) / DT)):
        t = q * DT
        if q % 12 == 0:
            for i in np.nonzero(until < t)[0]:
                new = np.append(b.X[i] + rng.normal(0, 1, 3) * [2.2 * b.L[i], .8 * b.L[i], 1.2 * b.L[i]], 0)[:3]
                to[i] = np.clip(new, [-.45, -.06, -.36], [.45, .22, 0])
                if SO.nearest_many(to[i:i + 1], np.zeros(1, int), S)[0][0] < .6 * b.L[i]:
                    to[i, 1] += .5 * b.L[i]
                face[i], until[i] = rng.choice([-1, 1]) * np.pi / 2 + rng.normal(0, .4), t + rng.uniform(1.5, 5)
            b.go_to(to, face=face)
        b.step(DT, push=T.press(b.swim, S, DT))
        if t >= 2 + nxt - 1e-6:
            movie.add(shot.picture(rocks + d.things(), F.SS))
            nxt += 1 / fps
    movie.close()
    print(out, "touches", T.counts.tolist())


if __name__ == "__main__":
    what, *a = sys.argv[1:]
    if what == "gait":
        gait()
    elif what == "trial":
        trial([q for q in a if q in KINDS] or KINDS, *[float(q) for q in a if q not in KINDS])
    elif what == "strip":
        strip(*a)
    elif what == "film":
        film(a[0], *[float(q) for q in a[1:]])

"""Swimming from the body's own movement (owner, 24 Dec: "sharks do not 'translate' -- they ONLY propel from body movements / sail effects and
currents"). Nothing here sets a position or a speed. An animal is a rigid frame that carries a shape which changes by itself (the same shape the
shader draws: a travelling wave down a spine, a flapping wing, a flipper's stroke). The shape is cut into pieces; each piece pushes on the water by
how it moves through it; the sum moves and turns the frame. Speed, the head's swing against the tail, glides that die away, a turn that follows a
bent body, a climb that needs a pitched body or a lifting fin, being carried by a current: all of it is the result, none of it is written.

The model (aquarium/handover/big-tank-propulsion.md has the sources):
- Each piece has the animal's own mass (`mu`) and the water it must move with it sideways (`mn` along its normal `n`, `mb` along its other cross
  direction `b`): Lighthill's slender-body added mass, a quarter of rho pi depth squared per metre. Along its own length `t` it carries none.
- The animal's and that water's momentum is the state (`Pi`: linear, and angular about the frame's origin). Each step the frame's velocity is the
  one that momentum demands for the shape as it now is and as it is now changing: so a tail thrown left swings the head right (recoil) with no
  extra rule, and no acceleration is ever needed.
- What changes that momentum: (1) wherever the body gets shallower or narrower toward the tail, and at the tail's end (`sn`, `sb`: the added mass
  per metre that is lost there), the water the body slides off keeps its sideways momentum, which pushes back; at the tail's sharp edge (`qn`)
  the kinetic term pulls forward as well: Lighthill's large-amplitude result, the source of a tail's thrust. The same shedding along the
  tapering rear body is what steadies a real fish in pitch and yaw (an ideal slender body with a pointed tail has no such steadiness);
  (2) cross-flow drag (`kn`, `kb`) and skin friction (`kt`); (3) attached-flow lift on fins and wings (`ln`, `lb`: half rho S times the lift
  slope), a force along the piece's normal in proportion to its speed along itself times its speed across; (4) weight less buoyancy and the
  righting moment; (5) whatever the caller adds (a wall's push).
- Velocities are taken through the water: a current (`water(x) -> velocity`) carries and turns an animal with no further code.

Frames: world x, y up, z; a body's axes are the columns of R (right, up, tail), the nose toward -z of the body. Everything is arrays over all pieces
of all animals at once, so fifty small fish cost little more than one big one.
"""
from __future__ import annotations

import numpy as np

RHO = 1025.0
G = 9.81
_EYE = np.eye(3)


def skew(r):
    z = np.zeros(len(r))
    return np.stack([np.stack([z, -r[:, 2], r[:, 1]], 1), np.stack([r[:, 2], z, -r[:, 0]], 1), np.stack([-r[:, 1], r[:, 0], z], 1)], 1)


def rodrigues(w):
    """Rotation matrices for rotation vectors (B, 3)."""
    a = np.linalg.norm(w, axis=1)
    k = skew(w / np.maximum(a, 1e-12)[:, None])
    s, c = np.sin(a)[:, None, None], np.cos(a)[:, None, None]
    return _EYE + s * k + (1 - c) * (k @ k)


class Pieces:
    """All pieces of all bodies, in their BODY frames. A species' adapter owns a slice and rewrites `r`, `t`, `n`, `b` each step."""

    FIELDS = ("mu", "mn", "mb", "kn", "kb", "kt", "ln", "lb", "sn", "sb", "qn", "iroll", "kroll", "lean")

    def __init__(self, owner):
        self.owner = np.asarray(owner, int)
        e = len(self.owner)
        assert (np.diff(self.owner) >= 0).all() and (np.unique(self.owner) == np.arange(self.owner.max() + 1)).all(), "pieces go body by body, none without"
        self.first = np.flatnonzero(np.diff(self.owner, prepend=-1))                  # where each body's pieces start
        self.r, self.was = np.zeros((e, 3)), None
        self.t, self.n, self.b = (np.tile(v, (e, 1)).astype(float) for v in ((0, 0, 1), (1, 0, 0), (0, 1, 0)))
        for f in self.FIELDS:
            setattr(self, f, np.zeros(e))


class Swim:
    """B bodies. `X` (B, 3) and `R` (B, 3, 3): where each frame is; `xi` (B, 6): its velocity and turning rate, world axes."""

    def __init__(self, pieces: Pieces, X, R, sink=None, righting=None):
        self.p, self.X, self.R = pieces, np.array(X, float), np.array(R, float)
        b = len(self.X)
        self.xi, self.Pi = np.zeros((b, 6)), None
        self.sink = np.zeros(b) if sink is None else np.asarray(sink, float)             # newtons: weight less buoyancy
        self.righting = np.zeros(b) if righting is None else np.asarray(righting, float)   # newton metres per radian of lean
        self.thrust = np.zeros(b)                 # for the checks: the trailing edges' pull along each body's nose, last step

    def start(self, velocity):
        """Give every body a velocity (world), before the first step."""
        self.xi[:, :3] = velocity
        self.Pi = None

    def step(self, dt, water=None, push=None):
        """`water(points (E, 3)) -> (E, 3)`: the current there. `push`: (E, 3) newtons on pieces, world (walls)."""
        p, o, b = self.p, self.p.owner, len(self.X)
        Ro = self.R[o]
        rot = lambda v: np.einsum("eij,ej->ei", Ro, v)
        r, t, n, bb = rot(p.r), rot(p.t), rot(p.n), rot(p.b)
        own = np.zeros_like(r) if p.was is None else rot((p.r - p.was) / dt)       # how the shape itself moves each piece
        p.was = p.r.copy()
        flow = np.zeros_like(r) if water is None else water(self.X[o] + r)
        J = np.concatenate([np.broadcast_to(_EYE, (len(r), 3, 3)), -skew(r)], 2)      # a piece's velocity = J xi + own
        v = np.einsum("eij,ej->ei", J, self.xi[o]) + own - flow                        # through the water, from the last step's velocity
        if p.lean.any():                                                               # a blade that leans over as it sweeps (a shark's tail fin): its
            e = p.lean * np.tanh(np.einsum("ei,ei->e", v, n) / .05)                     # face turns a little down, or up, on both strokes alike
            c, sn_ = np.cos(e)[:, None], np.sin(e)[:, None]
            n, bb = c * n + sn_ * bb, c * bb - sn_ * n
        nn, bt, tt = (np.einsum("ei,ej->eij", a, a) for a in (n, bb, t))
        A = p.mn[:, None, None] * nn + p.mb[:, None, None] * bt                       # the water's share
        D = p.mu[:, None, None] * _EYE + A
        vt, vn, vb = (np.einsum("ei,ei->e", v, a) for a in (t, n, bb))
        # what resists in proportion to the velocity: cross-flow drag, friction, fin lift, and the momentum left behind at a trailing edge
        slide = np.maximum(-vt, 0.0)                                                   # how fast the water leaves off the tail's end
        C = ((p.kn * np.abs(vn) + p.ln * np.abs(vt) + p.sn * slide)[:, None, None] * nn
             + (p.kb * np.abs(vb) + p.lb * np.abs(vt) + p.sb * slide)[:, None, None] * bt + (p.kt * np.linalg.norm(v, axis=1))[:, None, None] * tt)
        pull = -.5 * (p.qn * vn ** 2)[:, None] * t                                     # the kinetic term at a sharp trailing edge: toward the head
        f = pull if push is None else pull + push

        gather = lambda x: np.add.reduceat(x, p.first, 0)                              # sums over each body's pieces

        JT = J.transpose(0, 2, 1)
        M = gather(JT @ D @ J)
        s = gather(np.einsum("eji,ej->ei", J, p.mu[:, None] * own + np.einsum("eij,ej->ei", A, own - flow)))
        Dm = gather(JT @ C @ J)
        fd = gather(np.einsum("eji,ej->ei", J, np.einsum("eij,ej->ei", C, own - flow)))
        F = gather(np.einsum("eji,ej->ei", J, f))
        # roll about a piece's own length: its inertia and the fins' resistance to it
        M[:, 3:, 3:] += gather(p.iroll[:, None, None] * tt)
        Dm[:, 3:, 3:] += gather(p.kroll[:, None, None] * tt)
        F[:, 1] -= self.sink
        up = self.R[:, :, 1]
        F[:, 3:] += self.righting[:, None] * np.cross(up, [0.0, 1.0, 0.0])
        if self.Pi is None:
            self.Pi = np.einsum("bij,bj->bi", M, self.xi) + s
        F[:, 3:] -= np.cross(self.xi[:, :3], self.Pi[:, :3])                           # the origin moves: the angular momentum about it changes
        self.xi = np.linalg.solve(M + dt * Dm, (self.Pi - s + dt * (F - fd))[..., None])[..., 0]
        self.Pi = np.einsum("bij,bj->bi", M, self.xi) + s
        self.thrust = -gather(np.einsum("ei,ei->e", pull, Ro[:, :, 2]))
        self.X += self.xi[:, :3] * dt
        self.R = rodrigues(self.xi[:, 3:] * dt) @ self.R


# ------------------------------------------------------------------------------------------------------------------ a spine

class Spine:
    """Fish that swim by a wave down the body: sharks, jacks, most reef fish. The middle line is the shader's own (bigtank_shark.swim): half
    travel `amp` (a0 + a1 s + a2 s^2) sin(2 pi (phase - s / wave)), a steady `bend` about `pivot`, the line's length kept. `arch` is the same
    steady curve in the other plane (both ends up): as a bent body follows its curve round a turn, an arched one follows it upward. `lean` is
    the tail fin's lean as it sweeps, which presses the tail down or lifts it: with the arch it is how the fish pitches. Its paired fins sit too
    near its balance point to tip it; they are its wings (a pitched body with fins climbs) and its hold on roll.

    `depth`, `width`: (N,) the whole silhouette's height (fins and tail included) and the body's width at `stations` s in 0..1, in body lengths;
    `tall`: the body's own height there (no fins). `drag`: skin friction coefficient on the wetted area when swimming. `cross`: cross-flow drag
    coefficient. `fins`: [(s, out, up, area, slope)] paired fins as lifting plates, one each side, in body lengths (area in lengths squared).
    """

    GRID = np.linspace(0, 1, 65)

    def __init__(self, pieces: Pieces, at: slice, n_fish, metres, envelope, pivot, wave, stations, depth, width, tall, density=1.0, drag=.012, cross=1.0,
                 fins=(), tail_from=.78, span=None, edge=1.0):
        self.p, self.at, self.f, self.L = pieces, at, n_fish, np.broadcast_to(np.asarray(metres, float), (n_fish,)).copy()
        self.env, self.pivot, self.wave = envelope, pivot, wave
        self.sta = np.asarray(stations, float)
        self.ix = np.rint(self.sta * (len(self.GRID) - 1)).astype(int)
        self.fins = list(fins)
        ns, nf = len(self.sta), len(self.fins)
        self.per = ns + 2 * nf
        L = self.L[:, None]
        ds = np.gradient(self.sta)[None] * L                                           # metres of body each station stands for
        # the tail's depth as the water feels it: the whole height its wake leaves from (`span`: a swept tail fin's tips are far apart though
        # no one slice of it is tall), never less toward the end
        shed = np.maximum.accumulate(np.where(self.sta >= tail_from, np.asarray(depth if span is None else span, float), 0.0))[None] * L
        depth, width, tall = (np.asarray(a, float)[None] * L for a in (depth, width, tall))
        deep = np.where(self.sta[None] >= tail_from, shed, depth)
        z = np.zeros((n_fish, 2 * nf))
        cat = lambda a: np.concatenate([a, z], 1).ravel()
        body = RHO * density * np.pi / 4 * tall * width * ds
        p = pieces
        p.mu[at] = cat(body)
        p.mn[at] = cat(RHO * np.pi / 4 * deep ** 2 * ds)
        p.mb[at] = cat(RHO * np.pi / 4 * width ** 2 * ds)
        p.kn[at] = cat(.5 * RHO * cross * depth * ds)
        p.kb[at] = cat(.5 * RHO * cross * width * ds)
        wet = np.pi * np.sqrt((tall ** 2 + width ** 2) / 2) * ds + 2 * np.maximum(depth - tall, 0) * ds      # the skin, and both faces of the fins
        p.kt[at] = cat(.5 * RHO * drag * wet)
        p.iroll[at] = cat(body * (tall ** 2 + width ** 2) / 16 + RHO * np.pi / 128 * deep ** 4 * ds)
        p.kroll[at] = cat(.5 * RHO * cross * deep ** 4 / 32 * ds)                      # times the roll rate, roughly: fins sweeping the water
        def lost(per_metre):                                                             # what each station sheds: the drop to the next, and all at the end
            return np.concatenate([np.maximum(per_metre[:, :-1] - per_metre[:, 1:], 0), per_metre[:, -1:]], 1)
        p.sn[at] = cat(lost(RHO * np.pi / 4 * deep ** 2))
        p.sb[at] = cat(lost(RHO * np.pi / 4 * width ** 2))
        pull = np.zeros((n_fish, ns))
        pull[:, -1] = edge * RHO * np.pi / 4 * shed[:, -1] ** 2                         # `edge`: the theory overstates the pull at the tail's edge (0.6 to 1)
        p.qn[at] = cat(pull)
        for k, (s, out, up, area, slope) in enumerate(self.fins):
            for side in (0, 1):
                col = ns + 2 * k + side
                idx = np.arange(n_fish) * self.per + col + at.start
                p.ln[idx] = .5 * RHO * slope * area * self.L ** 2
                p.kn[idx] = .5 * RHO * 1.1 * area * self.L ** 2
                p.kt[idx] = .5 * RHO * .01 * 2 * area * self.L ** 2
        self.mass = body.sum(1)
        self.phase = np.zeros(n_fish)
        self.amp = np.ones(n_fish)
        self.bend = np.zeros(n_fish)
        self.arch = np.zeros(n_fish)
        self.lean = np.zeros(n_fish)                                                    # the tail fin's lean: positive presses the tail down (nose up)
        self.tail = np.concatenate([self.sta >= tail_from, np.zeros(2 * nf, bool)])
        self.fin = np.zeros((n_fish, max(nf, 1), 2))                                    # radians: each paired fin's leading edge up, left and right
        self.shape()

    def line(self):
        """The middle line now, on GRID: x (to the right), y (up), z (toward the tail), its angle to the right and its angle upward, each (F, 65);
        lengths in body lengths."""
        S, (a0, a1, a2) = self.GRID, self.env
        a = a0 + a1 * S + a2 * S ** 2
        k = 2 * np.pi * (self.phase[:, None] - S / self.wave)
        amp = self.amp[:, None]
        angle = np.arctan(amp * ((a1 + 2 * a2 * S) * np.sin(k) - a * 2 * np.pi / self.wave * np.cos(k))) + self.bend[:, None] * (S - self.pivot)
        rise = self.arch[:, None] * (S - self.pivot)
        d = S[1]
        zero = np.zeros((len(angle), 1))
        run = lambda q: np.concatenate([zero, np.cumsum((q[:, 1:] + q[:, :-1]) / 2, 1)], 1) * d
        x, y, z = run(np.sin(angle) * np.cos(rise)), run(np.sin(rise)), run(np.cos(angle) * np.cos(rise))
        i = min(int(self.pivot / d), len(S) - 2)
        w = self.pivot / d - i
        at = lambda q: q[:, i] * (1 - w) + q[:, i + 1] * w
        x += (amp[:, 0] * at(a * np.sin(k)) - at(x))[:, None]
        y -= at(y)[:, None]
        z -= at(z)[:, None]
        return x, y, z, angle, rise

    def shape(self):
        """Write this step's pieces from phase, amp, bend and the fins' angles."""
        x, y, z, angle, rise = self.line()
        L, ix = self.L[:, None], self.ix
        x, y, z, a, e = x[:, ix] * L, y[:, ix] * L, z[:, ix] * L, angle[:, ix], rise[:, ix]
        zero = np.zeros_like(a)
        r = [np.stack([x, y, z], 2)]
        t = [np.stack([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)], 2)]
        n = [np.stack([np.cos(a), zero, -np.sin(a)], 2)]
        b = [np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], 2)]
        for k, (s, out, up, area, slope) in enumerate(self.fins):
            j = int(np.argmin(np.abs(self.sta - s)))
            for side, sign in ((0, -1.0), (1, 1.0)):
                d = self.fin[:, k, side]
                c, sn = np.cos(a[:, j]), np.sin(a[:, j])
                r.append((np.stack([x[:, j] + sign * out * self.L * c, y[:, j] + up * self.L, z[:, j] - sign * out * self.L * sn], 1))[:, None])
                tx, tz = np.sin(a[:, j]) * np.cos(d), np.cos(a[:, j]) * np.cos(d)       # the plate's chord: along the body there, leading edge up by d
                t.append(np.stack([tx, -np.sin(d), tz], 1)[:, None])
                n.append(np.stack([np.sin(a[:, j]) * np.sin(d), np.cos(d), np.cos(a[:, j]) * np.sin(d)], 1)[:, None])
                b.append(np.stack([c, np.zeros(self.f), -sn], 1)[:, None])
        p, at = self.p, self.at
        p.lean[at] = (self.lean[:, None] * self.tail[None]).ravel()
        for name, parts in (("r", r), ("t", t), ("n", n), ("b", b)):
            getattr(p, name)[at] = np.concatenate(parts, 1).reshape(-1, 3)

    def beat(self, hertz, dt):
        self.phase += np.asarray(hertz) * dt
        self.shape()


class Motor:
    """What a spine fish does with its body to get what it wants. In: `turn` (radians a second, positive to the right), `speed` (m/s), `climb`
    (radians: the slope of its path, up positive). Out: the beat's rate and strength, the spine's bend and the paired fins' angles. It keeps its
    balance as a fish does, by reflex through the first paired fins: nothing else in a fish holds pitch or roll (Webb 2002). It does not hold the
    body level: it holds the PATH, and finds the nose-up angle its weight in water needs (a heavy shark swims tilted when slow: Wilga and Lauder
    2000).

    `hertz`, `cruise`: the beat rate at the cruising speed. `gain`: the turning a radian of bend gives, in body lengths of path; a first guess
    only, the fish corrects by what it feels.
    """

    def __init__(self, spine: Spine, hertz, cruise, gain=1.2, bend_most=1.3, bend_rate=1.2, fin_most=.45, arch_most=.15, lean_most=.4):
        self.s, self.hz0, self.u0, self.gain, self.bend_most, self.bend_rate, self.fin_most = spine, hertz, cruise, gain, bend_most, bend_rate, fin_most
        self.arch_most, self.lean_most = arch_most, lean_most
        self.k_pitch, self.k_rate, self.k_path, self.k_trim, self.k_pelvic, self.trim = 5.0, 2.0, 1.0, .1, 0.0, (-.15, .4)
        self.least = 0.0                           # the share of its cruising speed it never swims slower than (a heavy shark that stops, sinks)
        f = spine.f
        self.turn, self.speed, self.climb = np.zeros(f), np.full(f, float(cruise)), np.zeros(f)
        self.hz = np.full(f, float(hertz))
        self.u = np.zeros(f)                       # speed, path, heading, pitch and roll as the fish feels them: evened out over a beat
        self.fwd = self.vel = None
        self.aoa, self.more, self.yawing = np.zeros(f), np.zeros(f), np.zeros(f)

    def sense(self, swim: "Swim", who, dt):
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        k = np.clip(dt * self.hz, 0, 1)[:, None]                                         # about one beat
        if self.fwd is None:
            self.fwd, self.vel, self.nose, self.rise = fwd.copy(), xi[:, :3].copy(), fwd[:, 1].copy(), xi[:, 1].copy()
        self.fwd += (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        self.vel += (xi[:, :3] - self.vel) * k
        self.u = np.einsum("fi,fi->f", self.vel, self.fwd)
        # up and down it feels at once (the beat swings it side to side, hardly up and down): a quarter of a second, not a beat
        q = min(dt / .25, 1.0)
        self.nose += (fwd[:, 1] - self.nose) * q
        self.rise += (xi[:, 1] - self.rise) * q
        self.pitch = np.arcsin(np.clip(self.nose, -1, 1))
        self.path = np.arctan2(self.rise, np.maximum(np.hypot(self.vel[:, 0], self.vel[:, 2]), .05 * self.u0))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))                                # how far the right side is raised
        self.rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                               # turning about the body's own axes: nose up, to the left, right side up
        self.yawing += (-xi[:, 4] - self.yawing) * k[:, 0]                               # to the right

    def act(self, dt):
        s = self.s
        # speed: beat faster or slower; let the tail go quiet when going too fast
        want = np.maximum(self.speed, self.least * self.u0)
        self.hz += (self.hz0 * np.clip(want / self.u0 + .8 * (want - self.u) / self.u0, .35, 2.4) - self.hz) * np.clip(dt / 1.0, 0, 1)
        gliding = self.u > 1.18 * want
        s.amp += np.clip(np.where(gliding, 0.0, 1.0) - s.amp, -dt * self.hz * 1.5, dt * self.hz * 1.5)
        # turn: bend the spine and the body follows its own curve; bend more if that is not yet the turn asked for
        per = s.L / np.maximum(self.u, .15 * self.u0)
        self.more = np.clip(self.more + .5 * (self.turn - self.yawing) * per / self.gain * dt, -.5, .5) * (np.abs(self.turn) > 1e-3)
        bend = np.clip(self.turn * per / self.gain + self.more, -self.bend_most, self.bend_most)
        s.bend += np.clip(bend - s.bend, -self.bend_rate * dt, self.bend_rate * dt)
        # balance: hold the path by pitching the body, with the tail fin's lean and a little arch; the paired fins are fixed wings that keep the back up
        err = self.climb - self.path
        self.aoa = np.clip(self.aoa + self.k_trim * err * dt, *self.trim)
        tip = self.k_pitch * (self.climb + self.k_path * err + self.aoa - self.pitch) - self.k_rate * self.rates[:, 0]
        if s.fin.shape[1] > 1:                                                           # the second pair sits well behind the balance point: a trim tab
            s.fin[:, 1, :] = np.clip(-self.k_pelvic * tip, -self.fin_most, self.fin_most)[:, None]
        s.lean += np.clip(np.clip(tip, -self.lean_most, self.lean_most) - s.lean, -3.0 * dt, 3.0 * dt)
        s.arch += np.clip(np.clip(.5 * tip, -self.arch_most, self.arch_most) - s.arch, -.6 * dt, .6 * dt)
        both = 0.0
        tilt = 1.6 * self.roll + .5 * self.rates[:, 2]
        s.fin[:, 0, 0] = np.clip(both + tilt, -self.fin_most, self.fin_most)
        s.fin[:, 0, 1] = np.clip(both - tilt, -self.fin_most, self.fin_most)
        s.beat(self.hz, dt)

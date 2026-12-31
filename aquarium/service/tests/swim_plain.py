"""The swim core's step and the spine's shape as they were first written, in numpy: the reference the compiled loops in
aquarium/service/world/swim.py must match (test_swim.py). Not used by any world."""
import numpy as np

from aquarium.service.world.swim import _EYE, LAG, skew, rodrigues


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


def sense(self, swim, who, dt):
    R, xi = swim.R[who], swim.xi[who]
    fwd = -R[:, :, 2]
    k = np.clip(dt * self.hz, 0, 1)[:, None]                                         # about one beat
    first = self.fwd is None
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
    raw = np.einsum("fji,fj->fi", R, xi[:, 3:])
    self.rates = raw if getattr(self, "rates", None) is None or first else self.rates + (raw - self.rates) * min(dt / LAG, 1.0)
    self.yawing += (-xi[:, 4] - self.yawing) * k[:, 0]                               # to the right


def act(self, dt):
    s = self.s
    # speed: beat faster or slower; let the tail go quiet when going too fast
    want = np.maximum(self.speed, self.least * self.u0)
    if self.coast > 0:                                                               # beat and coast
        self.gliding[:] = np.where(self.gliding, self.u >= self.coast * want, self.u > (self.burst - .03) * want)
        go = self.burst * want
    else:
        self.gliding[:] = self.u > 1.18 * want
        go = want
    gliding = self.gliding
    self.hz += (self.hz0 * np.clip(go / self.u0 + .8 * (go - self.u) / self.u0, .35, 2.4) - self.hz) * np.clip(dt / 1.0, 0, 1)
    s.amp += np.clip(np.where(gliding, 0.0, 1.0) - s.amp, -dt * self.hz * 1.5, dt * self.hz * 1.5)
    # turn: bend the spine and the body follows its own curve; bend more if that is not yet the turn asked for
    per = s.L / np.maximum(self.u, .15 * self.u0)
    self.more = np.clip(self.more + .5 * (self.turn - self.yawing) * per / self.gain * dt, -.5, .5) * (np.abs(self.turn) > 1e-3)
    bend = np.clip(self.turn * per / self.gain + self.more, -self.bend_most, self.bend_most)
    s.bend += np.clip(bend - s.bend, -self.bend_rate * dt, self.bend_rate * dt)
    # balance: hold the path by pitching the body, with the tail fin's lean and a little arch; the paired fins are fixed wings that keep the back up
    c = self.climb - np.where(gliding & (self.coast > 0), self.dip, 0.0)            # a heavy fish glides a little downhill
    err = c - self.path
    self.aoa = np.clip(self.aoa + self.k_trim * err * dt, *self.trim)
    tip = self.k_pitch * (c + self.k_path * err + self.aoa - self.pitch) - self.k_rate * self.rates[:, 0]
    if s.fin.shape[1] > 1:                                                           # the second pair sits well behind the balance point: a trim tab
        s.fin[:, 1, :] = np.clip(-self.k_pelvic * tip, -self.fin_most, self.fin_most)[:, None]
    s.lean += np.clip(np.clip(tip, -self.lean_most, self.lean_most) - s.lean, -3.0 * dt, 3.0 * dt)
    s.arch += np.clip(np.clip(.5 * tip, -self.arch_most, self.arch_most) - s.arch, -.6 * dt, .6 * dt)
    both = 0.0
    tilt = 1.6 * self.roll + .5 * self.rates[:, 2]
    s.fin[:, 0, 0] = np.clip(both + tilt, -self.fin_most, self.fin_most)
    s.fin[:, 0, 1] = np.clip(both - tilt, -self.fin_most, self.fin_most)
    s.beat(self.hz, dt)

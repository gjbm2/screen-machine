"""The turtle's pieces, reflex and walls as they were first written, in numpy: the reference the compiled loops in
aquarium/tools/bigtank_turtle_swim.py must match (test_swim.py). Not used by any world. A change to what the turtle does is made in both."""
import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_turtle as T
from aquarium.tools import bigtank_turtle_swim as TS
from aquarium.tools.bigtank_turtle_swim import PER, SHELL, STRIPS, STALL, STEER, SLIP, STRIDE, LUNGS, LUNGS_AHEAD, EASE, HURRY, SOFT, SOFT_AT, START, DAMP, BREATH, LAID, HOLD, ACROSS, NEUTRAL, SWELL, KEEN, BANK, BANKED, ROLL, ROLL_DAMP, PULL, INNER, RUDDER, NOSE, FIRST, UPRIGHT, PLUNGE, PLUNGE_FROM, DOWNS, FRONT_DOWN, LEAD, QUICKEN, SWING, LOOKS, STILL, _cross, _unit, _I, _F, _CHORD_MID, _MIDDLE, _TALL, _WIDE, _REACHES


class Turtle(TS.Turtle):
    def shape(self, swim: W.Swim = None, who=None, dt=None):
        """Write this step's pieces. With `swim`: also stall the plates by how they met the water in the step just gone."""
        mid = _MIDDLE
        r, t, n, b = (np.zeros((self.n, PER, 3)) for _ in range(4))
        ns, h = len(SHELL), len(SHELL)
        for i in range(self.n):
            L = self.L[i]
            pose = T.posed(self.record(i))
            r[i, :ns] = np.stack([0 * SHELL, mid, SHELL - T.FRONT], 1) * L
            t[i, :ns], n[i, :ns], b[i, :ns] = (0, 0, 1), (1, 0, 0), (0, 1, 0)
            Q = T.stroke(self.rest, self.phase[i], **pose)
            Q = Q.reshape(-1, 3, 3)                                           # a place, a step along and a step across, for each
            tt = _unit(Q[:, 1] - Q[:, 0])
            nn = _unit(_cross(Q[:, 2] - Q[:, 0], tt))
            r[i, h], t[i, h], b[i, h] = Q[0, 0] * L, tt[0], nn[0] * np.sign(nn[0, 1] or 1)      # the head: its length toward the tail, its top
            n[i, h] = _cross(b[i, h], tt[0])
            for side, (sign, amp, fold) in enumerate(((-1, pose["left"], pose["fold"][0]), (1, pose["right"], pose["fold"][1]))):
                line, C, N = T._flipper(self.phase[i], amp, fold, pose["trim"][side], True)
                at = lambda q: q[_I] + (q[_I + 1] - q[_I]) * _F[:, None]
                line, C, N = at(line), _unit(at(C)), _unit(at(N))
                f = slice(h + 1 + side * STRIPS, h + 1 + (side + 1) * STRIPS)
                flip = np.array([sign, 1, 1])
                r[i, f] = (line + C * _CHORD_MID[:, None]) * flip * L
                t[i, f], n[i, f] = C * flip, N * flip
                b[i, f] = _cross(t[i, f], n[i, f])
            g = h + 1 + 2 * STRIPS
            r[i, g:], t[i, g:], n[i, g:] = Q[1:, 0] * L, tt[1:], nn[1:]
            b[i, g:] = _cross(tt[1:], nn[1:])
        p, at = self.p, self.at
        r, t, n, b = (a.reshape(-1, 3) for a in (r, t, n, b))
        if swim is not None and self._placed:
            R, xi = swim.R[who], swim.xi[who]
            vel = np.einsum("fji,fj->fi", R, xi[:, :3])[:, None] + _cross(np.einsum("fji,fj->fi", R, xi[:, 3:])[:, None], self.was.reshape(self.n, PER, 3))
            v = vel.reshape(-1, 3) + (r - self.was) / dt
            vt, vn = np.einsum("ei,ei->e", v, p.t[at]), np.einsum("ei,ei->e", v, p.n[at])
            sc = np.abs(vt * vn) / np.maximum(vt ** 2 + vn ** 2, 1e-9)        # sin x cos of the angle of attack
            self.attack = np.arctan2(vn, np.abs(vt))
            want = self.cn_slope() * sc
            p.ln[at] = self.ln0.ravel() * np.where(want > STALL, STALL / np.maximum(want, 1e-9), 1.0)
        self.was, self._placed = r.copy(), True
        p.r[at], p.t[at], p.n[at], p.b[at] = r, t, n, b


def walls(body, swim: W.Swim, who=0, floor=None, surface=None, i=0, glass=None):
    """The sand's and the air's push on one turtle's pieces, newtons, world, for Swim.step(push=): a firm bed with grip under whatever touches it,
    and the weight of whatever is lifted out of the water (it has no buoyancy there). Nothing is moved: these are forces."""
    p = body.p
    at = np.arange(len(p.owner))[body.at].reshape(body.n, PER)[i]            # the i-th turtle's pieces; `who`: its body in the swim
    R, X, xi = swim.R[who], swim.X[who], swim.xi[who]
    r = p.r[at] @ R.T
    y = X[1] + r[:, 1]
    v = xi[:3] + np.cross(xi[3:], r)
    t, b = p.t[at] @ R.T, p.b[at] @ R.T                                     # a blade reaches as far down, and towards the glass, as its edges do as it lies
    half = (.005 + _REACHES[0] * np.abs(t[:, 1]) + _REACHES[1] * np.abs(b[:, 1])) * body.L[i]
    wide = (.005 + _REACHES[0] * np.abs(t[:, 2]) + _REACHES[1] * np.abs(b[:, 2])) * body.L[i]
    half[:len(SHELL)], wide[:len(SHELL)] = _TALL * body.L[i] / 2, _WIDE * body.L[i] / 2
    half[len(SHELL)] = wide[len(SHELL)] = .06 * body.L[i]
    push = np.zeros((PER, 3))
    share = body.mass[i] * W.G / len(SHELL)
    if floor is not None:
        deep = np.clip(floor - (y - half), 0, None)
        on = deep > 0
        push[on, 1] += share * (deep[on] / .01) - 60.0 * v[on, 1]                 # a centimetre of give carries its share of the weight
        push[on, 0] -= 40.0 * v[on, 0]
        push[on, 2] -= 40.0 * v[on, 2]
    if surface is not None:
        out = np.clip((y + half - surface) / (2 * half), 0, 1)
        push[:, 1] -= p.mu[at] * W.G * out
    if glass is not None:                                                    # z: the glass stands at `glass`, the water behind it (z below)
        deep = np.clip(X[2] + r[:, 2] + wide - glass, 0, None)
        on = deep > 0
        push[on, 2] -= np.maximum(share * (deep[on] / .02) + 60.0 * v[on, 2], 0)       # it gives two centimetres under a share of the weight; it never pulls
    full = np.zeros((len(p.owner), 3))
    full[at] = push
    return full


def _come(state, going, goal, ease, dt):
    going += ((goal - state) / ease - 2 * going) * dt / ease
    state += going * dt


class Reflex(TS.Reflex):
    def sense(self, swim: W.Swim, who, dt):
        who = TS._who(who, self.b.n)
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        k = min(dt / .6, 1.0)                                                # the turtle's own feel of where it points: evened over half a second
        self.fwd = fwd.copy() if self.fresh else self.fwd + (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        self.now = np.einsum("fi,fi->f", xi[:, :3], fwd)
        self.u += (self.now - self.u) * min(dt / 1.5, 1.0)
        self.pitch = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))
        rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                        # about its own right, up and tail axes
        late = min(dt / W.LAG, 1.0)                                          # felt a little late: a reflex answering the very last step's rate would chatter
        self.rates = rates if self.fresh else self.rates + (rates - self.rates) * late
        self.rise = xi[:, 1].copy()
        self.path = self.path + (np.arctan2(self.rise, np.maximum(self.u, .12)) - self.path) * min(dt / 3.0, 1.0)   # the slope it is really going along, over a beat
        side = np.einsum("fi,fi->f", xi[:, :3], R[:, :, 0])                  # how fast it is sliding to its right
        self.side = side if self.fresh else self.side + (side - self.side) * min(dt / .5, 1.0)
        self.swim, self.who, self.fresh = swim, who, False

    def act(self, dt):
        b = self.b
        still = self.hang | self.settle | self.breathe
        want = np.where(still, 0.0, np.maximum(self.speed, 0))
        tilt, nose = np.sin(self.roll), np.sin(self.pitch)
        right = -(tilt * self.rates[:, 0] + np.sqrt(np.maximum(1 - tilt * tilt - nose * nose, 0)) * self.rates[:, 1] - nose * self.rates[:, 2])                                               # how fast it is turning to the right now
        slip = self.side / np.maximum(np.abs(self.u), .15)                      # sliding sideways, it turns its nose the way it is really going
        short = self.turn - right                                               # how much of the turn it means to make is still missing
        p_err = np.where(self.breathe, BREATH, np.where(still, 0.0, self.climb)) - self.pitch
        self.nod = np.clip(self.nod + .5 * np.where(still, p_err, self.climb - self.path) * dt, -.15, .15)     # a beat sinks it a little: it holds its nose up by what that takes
        up = NOSE * p_err + self.nod
        over, flat = np.where(still, 0.0, -tilt), np.where(still, 1.0, np.sqrt(1 - tilt * tilt))    # its lean to the right: the sine, and the cosine
        lean = np.clip((self.turn / STEER + KEEN * short) * flat + SLIP * slip - ACROSS * up * over, -1, 1)
        hard = np.copysign(np.maximum(np.abs(lean) - INNER, 0) / (1 - INNER), lean)     # the part of it that takes a one-sided stroke
        hard = np.where(self.plunge, 0.0, hard)
        brisk = np.clip(want / (.8 * self.u0 * b.L), .35, 1)                     # going slowly it strokes less often and smaller
        # beats and glides: it stops after a whole beat, and the beat's rate and size fade together, out of a stroke and into one
        before = np.floor(b.phase - T.GLIDE_AT)
        rate = self.burst * want / (STRIDE * b.L) * np.where(self.climb > .25, 1.12, 1.0)         # beats a second that would carry it a little faster than it wants
        rate = np.clip(rate, self.slow * self.hz0, self.quick * self.hz0) * (1 + HURRY * hard * hard)    # and quicker, hard over in a turn
        rate = np.where(self.plunge, PLUNGE / b.L, rate)
        _come(self.hz, self.moves[0][:, 0], rate, np.where(self.plunge, .12, np.where(self.hz > 1.3 * rate, .2, QUICKEN)), dt)
        b.phase += np.maximum(self.hz, 0) * (1 - b.held) * dt
        done = self.beating & (np.floor(b.phase - T.GLIDE_AT) > before)
        off = hard != 0                                                          # hard over it needs strokes; any easier turn it makes in the glide
        self.beating &= ~(done & ~self.plunge & (((self.u > 1.04 * want) & ~off) | still))
        self.beating &= ~self.breathe                                            # its head is out: the flippers stop where they are and settle
        begin = ~self.beating & ((self.now < (.50 + .30 * brisk) * want) | off | self.plunge) & ~still
        self.beating |= begin
        b.phase[:] = np.where(begin & (b.held > STILL), np.floor(b.phase) + np.where(self.plunge, PLUNGE_FROM, START), b.phase)     # from a full glide the beat may begin anywhere
        self.ease += (HOLD * HOLD * (np.where(self.beating, 0.0, 1.0) - b.held) - 2 * HOLD * self.ease) * dt
        b.held[:] = np.clip(b.held + self.ease * dt, 0, 1)
        # the turn
        gone = np.maximum(np.clip(self.u / (SOFT_AT * self.u0 * b.L), 0, 1), np.abs(hard))    # 0 from rest .. 1 under way; a hard turn takes full strokes
        soft = (SOFT + (1 - SOFT) * gone) * np.maximum(.5 + .5 * brisk, np.abs(hard)) * self.room                          # and small where there is no room for a full stroke
        less = np.where((want > .05) & (hard == 0), np.clip(1 - 2 * (self.u / np.maximum(want, .05) - np.where(self.plunge, .9, 1.2)), .3, 1), 1.0)
        soft = soft * less
        f = b.phase + LEAD
        f = f - np.floor(f)
        soft = np.where(self.plunge, less * self.room * (DOWNS + (1 - DOWNS) * (.5 + .5 * np.cos(2 * np.pi * (f - .70)))), soft)
        effort = np.stack([soft * (1 + np.minimum(hard, 0) * EASE), soft * (1 - np.maximum(hard, 0) * EASE)], 1) * (1 - .9 * self.fold)
        grow = SWELL * np.where(self.plunge, 4.0, 1.0)[:, None]
        self.swell += (grow * grow * (effort - b.effort) - 2 * grow * self.swell) * dt
        b.effort[:] = np.maximum(b.effort + self.swell * dt, 0)
        _come(b.fold, self.moves[1], np.where(self.settle[:, None], LAID, self.fold), .4, dt)
        _come(b.rudder, self.moves[2][:, 0], RUDDER * lean * (1 - np.maximum(b.fold.min(1), 0) ** 1.5), SWING, dt)
        # the head: into the turn, and up or down for the climb; the hind flippers follow its look up
        most = BANKED - UPRIGHT * hard * hard
        bank = np.where(still, 0.0, np.clip(BANK * (self.turn + .7 * short), -most, most))     # it leans into the turn, and looks up into it
        bank = np.where(self.plunge, 0.0, bank)
        aside = ROLL * (bank + tilt) + ROLL_DAMP * self.rates[:, 2]
        aside = np.where(self.plunge, np.clip(aside, -.2, .2), aside)
        rise = up * flat + PULL * (self.turn + short) * over - DAMP * (self.rates[:, 0] - self.turn * over) + np.where(self.breathe, .45, 0.0)
        way = np.clip(self.u / (SOFT_AT * self.u0 * b.L), 0, 1)
        rise = rise - np.where(still, 0.0, self.room * FIRST * (1 - way) * (1 - b.held))     # with no way on, front edges down before the stroke
        rise = np.where(self.plunge, FRONT_DOWN * (self.climb - .15 - self.pitch), rise)
        ahead = np.stack([np.clip(aside, -.55, .55), np.clip(rise, -.5, .5)], 1)
        ahead = np.where(self.calm[:, None], self.gaze, ahead)
        _come(b.look, self.moves[3], ahead, np.where(self.plunge, .15, np.where(self.calm, .5, LOOKS))[:, None], dt)
        # the lungs
        heavy = np.where(self.settle, .35, np.where(self.breathe, -.6, np.where(self.hang, np.clip(2.5 * self.rise, -1, 1), np.clip(4 * self.u * (self.path - self.climb), -NEUTRAL, NEUTRAL) - self.lift)))  # swimming, it is trimmed level: it climbs by its flippers
        self.air += np.clip(heavy - self.air, -dt / 3, dt / 3)
        self.swim.sink[self.who] = self.air * LUNGS * b.mass * W.G
        b.shape(self.swim, self.who, dt)

    def push(self, floor=None, surface=None, glass=None):
        b, w = self.b, self.swim
        full = np.zeros((len(b.p.owner), 3))
        idx = np.arange(len(b.p.owner))[b.at].reshape(b.n, PER)
        level = np.sqrt(np.clip(1 - w.R[self.who][:, 1, 2] ** 2, .09, 1))                               # how far from upright its length lies
        arm = (b.p.r[idx[:, len(SHELL) - 1]] - b.p.r[idx[:, 0]])[:, 2] * level                          # from the first shell piece to the last, metres across
        f = -self.air * LUNGS * b.mass * W.G * LUNGS_AHEAD * b.L * level / arm                          # light: up in front, down behind
        full[idx[:, 0], 1] += f
        full[idx[:, len(SHELL) - 1], 1] -= f
        if floor is not None or surface is not None or glass is not None:
            for i in range(b.n):
                full += walls(b, w, self.who[i], floor, surface, i, glass)
        Rw, y, head = w.R[self.who], w.X[self.who][:, 1], idx[:, len(SHELL)]
        h = b.p.r[head] + (.03 * b.p.b[head] - .12 * b.p.t[head]) * b.L[:, None]             # the nostrils
        self.nose = y + np.einsum("fj,fj->f", Rw[:, 1], h)
        t, bb = np.einsum("fj,fsj->fs", Rw[:, 1], b.p.t[idx]), np.einsum("fj,fsj->fs", Rw[:, 1], b.p.b[idx])
        half = (.005 + _REACHES[0] * np.abs(t) + _REACHES[1] * np.abs(bb)) * b.L[:, None]
        half[:, :len(SHELL)], half[:, len(SHELL)] = _TALL[None] * b.L[:, None] / 2, .06 * b.L
        self.low = (y[:, None] + np.einsum("fj,fsj->fs", Rw[:, 1], b.p.r[idx]) - half).min(1)
        self.pressed = float(np.abs(full).max())
        return full

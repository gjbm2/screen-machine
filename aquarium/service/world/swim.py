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

Frames: world x, y up, z; a body's axes are the columns of R (right, up, tail), the nose toward -z of the body. One Pieces and one Swim hold all the
pieces of all the animals of a world; the step and the spine's shape are compiled loops (numba, kept in __pycache__ beside this file: the first run
after a change to this file waits some seconds for them, so run a check before a live start).
"""
from __future__ import annotations

import numpy as np
from numba import njit

RHO = 1025.0
LAG = .1                                   # seconds: a fish's reflex to its own turning (roll, pitch); Motor's fins and tail answer this late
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


_NONE = np.zeros((0, 3))


@njit(cache=True)
def _step(dt, owner, R, X, xi, Pi, fresh, pr, was, moved, pt, pn, pb, mu, mn, mb, kn, kb, kt, ln, lb, sn, sb, qn, iroll, kroll, lean, flow, push,
          sink, righting, thrust):
    """One step of every body: each piece's share of its body's inertia, of what resists it and of what pushes it, summed about the body's origin;
    then the velocity that the momentum demands. Plain loops over the pieces (compiled; aquarium/service/tests/swim_plain.py is the same in numpy)."""
    nb, ne = X.shape[0], owner.shape[0]
    M, Dm = np.zeros((nb, 6, 6)), np.zeros((nb, 6, 6))
    s, fd, F = np.zeros((nb, 6)), np.zeros((nb, 6)), np.zeros((nb, 6))
    J, KJ, D, C = np.zeros((3, 6)), np.zeros((3, 6)), np.zeros((3, 3)), np.zeros((3, 3))
    J[0, 0] = J[1, 1] = J[2, 2] = 1.0
    r, t, n, b, own, v, u, q = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)
    for i in range(nb):
        thrust[i] = 0.0
    for e in range(ne):
        o = owner[e]
        Ro, w = R[o], xi[o]
        for i in range(3):
            r[i] = Ro[i, 0] * pr[e, 0] + Ro[i, 1] * pr[e, 1] + Ro[i, 2] * pr[e, 2]
            t[i] = Ro[i, 0] * pt[e, 0] + Ro[i, 1] * pt[e, 1] + Ro[i, 2] * pt[e, 2]
            n[i] = Ro[i, 0] * pn[e, 0] + Ro[i, 1] * pn[e, 1] + Ro[i, 2] * pn[e, 2]
            b[i] = Ro[i, 0] * pb[e, 0] + Ro[i, 1] * pb[e, 1] + Ro[i, 2] * pb[e, 2]
            own[i] = 0.0                                                               # how the shape itself moves the piece
            if moved:
                own[i] = (Ro[i, 0] * (pr[e, 0] - was[e, 0]) + Ro[i, 1] * (pr[e, 1] - was[e, 1]) + Ro[i, 2] * (pr[e, 2] - was[e, 2])) / dt
            u[i] = own[i] - (flow[e, i] if flow.shape[0] else 0.0)                     # that, through the water
        J[0, 4], J[0, 5], J[1, 3], J[1, 5], J[2, 3], J[2, 4] = r[2], -r[1], -r[2], r[0], r[1], -r[0]      # a piece's velocity = J xi + own
        v[0] = w[0] + w[4] * r[2] - w[5] * r[1] + u[0]                                 # through the water, from the last step's velocity
        v[1] = w[1] + w[5] * r[0] - w[3] * r[2] + u[1]
        v[2] = w[2] + w[3] * r[1] - w[4] * r[0] + u[2]
        if lean[e] != 0.0:                                                             # a blade that leans over as it sweeps (a shark's tail fin): its
            a = lean[e] * np.tanh((v[0] * n[0] + v[1] * n[1] + v[2] * n[2]) / .05)     # face turns a little down, or up, on both strokes alike
            c, sa = np.cos(a), np.sin(a)
            for i in range(3):
                n[i], b[i] = c * n[i] + sa * b[i], c * b[i] - sa * n[i]
        vt = v[0] * t[0] + v[1] * t[1] + v[2] * t[2]
        vn = v[0] * n[0] + v[1] * n[1] + v[2] * n[2]
        vb = v[0] * b[0] + v[1] * b[1] + v[2] * b[2]
        # what resists in proportion to the velocity: cross-flow drag, friction, fin lift, and the momentum left behind at a trailing edge
        slide = max(-vt, 0.0)                                                          # how fast the water leaves off the tail's end
        cn = kn[e] * abs(vn) + ln[e] * abs(vt) + sn[e] * slide
        cb = kb[e] * abs(vb) + lb[e] * abs(vt) + sb[e] * slide
        ct = kt[e] * np.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
        for i in range(3):
            for j in range(3):
                D[i, j] = mn[e] * n[i] * n[j] + mb[e] * b[i] * b[j]                    # the water's share; the body's own is added below
                C[i, j] = cn * n[i] * n[j] + cb * b[i] * b[j] + ct * t[i] * t[j]
        un, ub, ut = u[0] * n[0] + u[1] * n[1] + u[2] * n[2], u[0] * b[0] + u[1] * b[1] + u[2] * b[2], u[0] * t[0] + u[1] * t[1] + u[2] * t[2]
        half = -.5 * qn[e] * vn * vn                                                   # the kinetic term at a sharp trailing edge: toward the head
        for i in range(3):
            q[i] = mu[e] * own[i] + mn[e] * n[i] * un + mb[e] * b[i] * ub              # the momentum the shape's own movement holds
            v[i] = cn * n[i] * un + cb * b[i] * ub + ct * t[i] * ut                     # (v is free now) what it meets for moving so
            D[i, i] += mu[e]
            own[i] = half * t[i] + (push[e, i] if push.shape[0] else 0.0)              # (own is free now) the forces on the piece
            thrust[o] -= half * t[i] * Ro[i, 2]
        for k in range(2):
            K, to = (D, M[o]) if k == 0 else (C, Dm[o])
            for i in range(3):
                for c2 in range(6):
                    KJ[i, c2] = K[i, 0] * J[0, c2] + K[i, 1] * J[1, c2] + K[i, 2] * J[2, c2]
            for a2 in range(6):
                for c2 in range(6):
                    to[a2, c2] += J[0, a2] * KJ[0, c2] + J[1, a2] * KJ[1, c2] + J[2, a2] * KJ[2, c2]
        for a2 in range(6):
            s[o, a2] += J[0, a2] * q[0] + J[1, a2] * q[1] + J[2, a2] * q[2]
            fd[o, a2] += J[0, a2] * v[0] + J[1, a2] * v[1] + J[2, a2] * v[2]
            F[o, a2] += J[0, a2] * own[0] + J[1, a2] * own[1] + J[2, a2] * own[2]
        for i in range(3):                                                             # roll about a piece's own length: its inertia, the fins' resistance
            for j in range(3):
                M[o, 3 + i, 3 + j] += iroll[e] * t[i] * t[j]
                Dm[o, 3 + i, 3 + j] += kroll[e] * t[i] * t[j]
    rhs, k3, kk, turn = np.zeros(6), np.zeros((3, 3)), np.zeros((3, 3)), np.zeros((3, 3))
    for o in range(nb):
        F[o, 1] -= sink[o]
        F[o, 3] += righting[o] * -R[o, 2, 1]                                           # the righting moment: up (the body's) cross up (the world's)
        F[o, 5] += righting[o] * R[o, 0, 1]
        if fresh:
            for i in range(6):
                Pi[o, i] = s[o, i]
                for j in range(6):
                    Pi[o, i] += M[o, i, j] * xi[o, j]
        F[o, 3] -= xi[o, 1] * Pi[o, 2] - xi[o, 2] * Pi[o, 1]                           # the origin moves: the angular momentum about it changes
        F[o, 4] -= xi[o, 2] * Pi[o, 0] - xi[o, 0] * Pi[o, 2]
        F[o, 5] -= xi[o, 0] * Pi[o, 1] - xi[o, 1] * Pi[o, 0]
        for i in range(6):
            rhs[i] = Pi[o, i] - s[o, i] + dt * (F[o, i] - fd[o, i])
        new = np.linalg.solve(M[o] + dt * Dm[o], rhs)
        for i in range(6):
            xi[o, i] = new[i]
            Pi[o, i] = s[o, i]
            for j in range(6):
                Pi[o, i] += M[o, i, j] * new[j]
        for i in range(3):
            X[o, i] += new[i] * dt
        wx, wy, wz = new[3] * dt, new[4] * dt, new[5] * dt                             # turn the frame by what it turned in the step (Rodrigues)
        a = np.sqrt(wx * wx + wy * wy + wz * wz)
        d = max(a, 1e-12)
        wx, wy, wz = wx / d, wy / d, wz / d
        k3[0, 0], k3[0, 1], k3[0, 2] = 0.0, -wz, wy
        k3[1, 0], k3[1, 1], k3[1, 2] = wz, 0.0, -wx
        k3[2, 0], k3[2, 1], k3[2, 2] = -wy, wx, 0.0
        sa, c = np.sin(a), 1.0 - np.cos(a)
        for i in range(3):
            for j in range(3):
                kk[i, j] = k3[i, 0] * k3[0, j] + k3[i, 1] * k3[1, j] + k3[i, 2] * k3[2, j]
        for i in range(3):
            for j in range(3):
                turn[i, j] = (1.0 if i == j else 0.0) + sa * k3[i, j] + c * kk[i, j]
        for i in range(3):
            for j in range(3):
                kk[i, j] = turn[i, 0] * R[o, 0, j] + turn[i, 1] * R[o, 1, j] + turn[i, 2] * R[o, 2, j]
        for i in range(3):
            for j in range(3):
                R[o, i, j] = kk[i, j]


@njit(cache=True)
def _spine(S, ix, a0, a1, a2, pivot, wave, phase, amp, bend, arch, L, fin, fin_at, fin_out, fin_up, lean, tail, start, per, pr, pt, pn, pb, plean):
    """A spine fish's pieces from its middle line now (Spine.line is the same line in numpy), fish by fish."""
    g, ns, nf, d = S.shape[0], ix.shape[0], fin_at.shape[0], S[1]
    x, y, z, ang, ris, sway = np.zeros(g), np.zeros(g), np.zeros(g), np.zeros(g), np.zeros(g), np.zeros(g)
    i0 = min(int(pivot / d), g - 2)
    w = pivot / d - i0
    two_pi = 2 * np.pi
    for f in range(phase.shape[0]):
        for i in range(g):
            a = a0 + a1 * S[i] + a2 * S[i] * S[i]
            ph = two_pi * (phase[f] - S[i] / wave)
            sway[i] = a * np.sin(ph)
            ang[i] = np.arctan(amp[f] * ((a1 + 2 * a2 * S[i]) * np.sin(ph) - a * two_pi / wave * np.cos(ph))) + bend[f] * (S[i] - pivot)
            ris[i] = arch[f] * (S[i] - pivot)
        x[0] = y[0] = z[0] = 0.0
        qx, qy, qz = np.sin(ang[0]) * np.cos(ris[0]), np.sin(ris[0]), np.cos(ang[0]) * np.cos(ris[0])
        for i in range(1, g):                                                          # the line's length is kept: it is walked, not stretched
            nx, ny, nz = np.sin(ang[i]) * np.cos(ris[i]), np.sin(ris[i]), np.cos(ang[i]) * np.cos(ris[i])
            x[i], y[i], z[i] = x[i - 1] + (nx + qx) / 2 * d, y[i - 1] + (ny + qy) / 2 * d, z[i - 1] + (nz + qz) / 2 * d
            qx, qy, qz = nx, ny, nz
        ox = amp[f] * (sway[i0] * (1 - w) + sway[i0 + 1] * w) - (x[i0] * (1 - w) + x[i0 + 1] * w)
        oy, oz = -(y[i0] * (1 - w) + y[i0 + 1] * w), -(z[i0] * (1 - w) + z[i0 + 1] * w)
        m, e = L[f], start + f * per
        for j in range(ns):
            i = ix[j]
            sa, ca, se, ce = np.sin(ang[i]), np.cos(ang[i]), np.sin(ris[i]), np.cos(ris[i])
            pr[e, 0], pr[e, 1], pr[e, 2] = (x[i] + ox) * m, (y[i] + oy) * m, (z[i] + oz) * m
            pt[e, 0], pt[e, 1], pt[e, 2] = sa * ce, se, ca * ce
            pn[e, 0], pn[e, 1], pn[e, 2] = ca, 0.0, -sa
            pb[e, 0], pb[e, 1], pb[e, 2] = -sa * se, ce, -ca * se
            plean[e] = lean[f] * tail[j]
            e += 1
        for k in range(nf):
            i = ix[fin_at[k]]
            sa, ca = np.sin(ang[i]), np.cos(ang[i])
            for side in range(2):
                sign = -1.0 if side == 0 else 1.0
                sd, cd = np.sin(fin[f, k, side]), np.cos(fin[f, k, side])
                pr[e, 0] = (x[i] + ox) * m + sign * fin_out[k] * m * ca
                pr[e, 1] = (y[i] + oy) * m + fin_up[k] * m
                pr[e, 2] = (z[i] + oz) * m - sign * fin_out[k] * m * sa
                pt[e, 0], pt[e, 1], pt[e, 2] = sa * cd, -sd, ca * cd                     # the plate's chord: along the body there, leading edge up
                pn[e, 0], pn[e, 1], pn[e, 2] = sa * sd, cd, ca * sd
                pb[e, 0], pb[e, 1], pb[e, 2] = ca, 0.0, -sa
                plean[e] = 0.0
                e += 1


@njit(cache=True)
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@njit(cache=True)
def _sense(dt, who, R, xi, hz, u0, first, fwd, vel, nose, rise, u, pitch, path, roll, rates, yawing):
    """What each fish feels of its own movement (Motor.sense)."""
    q = min(dt / .25, 1.0)                 # up and down it feels at once (the beat swings it side to side, hardly up and down): a quarter second
    late = min(dt / LAG, 1.0)              # its turning it feels a little late: a reflex that answered the very last step's rate would chatter
    for f in range(who.shape[0]):
        b = who[f]
        k = _clip(dt * hz[f], 0.0, 1.0)                                                # about one beat
        if first:
            for i in range(3):
                fwd[f, i], vel[f, i] = -R[b, i, 2], xi[b, i]
            nose[f], rise[f] = -R[b, 1, 2], xi[b, 1]
        n = 0.0
        for i in range(3):
            fwd[f, i] += (-R[b, i, 2] - fwd[f, i]) * k
            n += fwd[f, i] * fwd[f, i]
        n = np.sqrt(n)
        u[f] = 0.0
        for i in range(3):
            fwd[f, i] /= n
            vel[f, i] += (xi[b, i] - vel[f, i]) * k
            u[f] += vel[f, i] * fwd[f, i]
            raw = R[b, 0, i] * xi[b, 3] + R[b, 1, i] * xi[b, 4] + R[b, 2, i] * xi[b, 5]             # about its own axes: nose up, to the left, right side up
            rates[f, i] = raw if first else rates[f, i] + (raw - rates[f, i]) * late
        nose[f] += (-R[b, 1, 2] - nose[f]) * q
        rise[f] += (xi[b, 1] - rise[f]) * q
        pitch[f] = np.arcsin(_clip(nose[f], -1.0, 1.0))
        path[f] = np.arctan2(rise[f], max(np.sqrt(vel[f, 0] * vel[f, 0] + vel[f, 2] * vel[f, 2]), .05 * u0[f]))
        roll[f] = np.arcsin(_clip(R[b, 1, 0], -1.0, 1.0))                                # how far the right side is raised
        yawing[f] += (-xi[b, 4] - yawing[f]) * k                                       # to the right


@njit(cache=True)
def _act(dt, hz, hz0, u0, speed, least, u, turn, yawing, gain, L, more, bend_most, bend_rate, climb, path, aoa, k_trim, trim0, trim1, k_pitch, k_path,
         pitch, k_rate, rates, k_pelvic, fin_most, fin, lean_most, lean, arch_most, arch, roll, amp, bend, phase, ease, aim, swing, due,
         burst, coast, dip, gliding):
    """What each fish does with its body to get what it wants (Motor.act)."""
    for f in range(hz.shape[0]):
        # speed: beat faster or slower; let the tail go quiet when going too fast
        want = max(speed[f], least * u0[f])
        if coast > 0:                                                                  # beat and coast: a run of beats to a little over the speed it
            if gliding[f] and u[f] < coast * want:                                     # wants, then the tail still while it slows, then beat again
                gliding[f] = False
            elif not gliding[f] and u[f] > (burst - .03) * want:
                gliding[f] = True
            go = burst * want
        else:
            gliding[f] = u[f] > 1.18 * want
            go = want
        hz[f] += (hz0[f] * _clip(go / u0[f] + .8 * (go - u[f]) / u0[f], .35, 2.4) - hz[f]) * _clip(dt / 1.0, 0.0, 1.0)
        lim = dt * hz[f] * 1.5
        amp[f] += _clip((0.0 if gliding[f] else 1.0) - amp[f], -lim, lim)
        # turn: bend the spine and the body follows its own curve; bend more if that is not yet the turn asked for
        per = L[f] / max(u[f], .15 * u0[f])
        lim = bend_rate * dt
        if ease[f] > 0:                                                                # a body has mass and muscles take time: the bend is moved by an
            due[f] += (turn[f] - due[f]) * min(dt / (3 * ease[f] + .5), 1.0)           # acceleration that itself comes and goes smoothly. (`due`: the turn it
            more[f] = _clip(more[f] + .5 * (due[f] - yawing[f]) * per / gain * dt, -.5, .5)      # can have by now: it does not press for more while it is still coming)
            aim[f] += (_clip(turn[f] * per / gain + more[f], -bend_most, bend_most) - aim[f]) * min(dt / ease[f], 1.0)
            swing[f] += ((aim[f] - bend[f]) / (ease[f] * ease[f]) - 2 * swing[f] / ease[f]) * dt
            swing[f] = _clip(swing[f], -bend_rate, bend_rate)
            bend[f] += swing[f] * dt
        else:
            more[f] = _clip(more[f] + .5 * (turn[f] - yawing[f]) * per / gain * dt, -.5, .5) if abs(turn[f]) > 1e-3 else 0.0
            bend[f] += _clip(_clip(turn[f] * per / gain + more[f], -bend_most, bend_most) - bend[f], -lim, lim)
        # balance: hold the path by pitching the body, with the tail fin's lean and a little arch; the paired fins are fixed wings that keep the back up
        c = climb[f] - (dip if gliding[f] and coast > 0 else 0.0)                     # a heavy fish glides a little downhill and climbs back beating
        err = c - path[f]
        aoa[f] = _clip(aoa[f] + k_trim * err * dt, trim0, trim1)
        tip = k_pitch * (c + k_path * err + aoa[f] - pitch[f]) - k_rate * rates[f, 0]
        if fin.shape[1] > 1:                                                           # the second pair sits well behind the balance point: a trim tab
            fin[f, 1, 0] = fin[f, 1, 1] = _clip(-k_pelvic * tip, -fin_most, fin_most)
        lean[f] += _clip(_clip(tip, -lean_most, lean_most) - lean[f], -3.0 * dt, 3.0 * dt)
        arch[f] += _clip(_clip(.5 * tip, -arch_most, arch_most) - arch[f], -.6 * dt, .6 * dt)
        tilt = 1.6 * roll[f] + .5 * rates[f, 2]
        fin[f, 0, 0] = _clip(tilt, -fin_most, fin_most)
        fin[f, 0, 1] = _clip(-tilt, -fin_most, fin_most)
        phase[f] += hz[f] * dt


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
        self.sink = np.zeros(b) if sink is None else np.ascontiguousarray(sink, float).reshape(b)             # newtons: weight less buoyancy
        self.righting = np.zeros(b) if righting is None else np.ascontiguousarray(righting, float).reshape(b)   # newton metres per radian of lean
        self.thrust = np.zeros(b)                 # for the checks: the trailing edges' pull along each body's nose, last step

    def start(self, velocity):
        """Give every body a velocity (world), before the first step."""
        self.xi[:, :3] = velocity
        self.Pi = None

    def step(self, dt, water=None, push=None):
        """`water(points (E, 3)) -> (E, 3)`: the current there. `push`: (E, 3) newtons on pieces, world (walls)."""
        p, o = self.p, self.p.owner
        flow = _NONE if water is None else np.ascontiguousarray(water(self.X[o] + np.einsum("eij,ej->ei", self.R[o], p.r)), float)
        fresh = self.Pi is None
        if fresh:
            self.Pi = np.zeros((len(self.X), 6))
        _step(dt, o, self.R, self.X, self.xi, self.Pi, fresh, p.r, p.r if p.was is None else p.was, p.was is not None, p.t, p.n, p.b,
              p.mu, p.mn, p.mb, p.kn, p.kb, p.kt, p.ln, p.lb, p.sn, p.sb, p.qn, p.iroll, p.kroll, p.lean,
              flow, _NONE if push is None else np.ascontiguousarray(push, float), self.sink, self.righting, self.thrust)
        p.was = p.r.copy()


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
        self.fin_at = np.array([int(np.argmin(np.abs(self.sta - f[0]))) for f in self.fins], np.int64)       # the station each pair sits at
        self.fin_out, self.fin_up = (np.array([float(f[k]) for f in self.fins]) for k in (1, 2))
        self.start, stop, step = at.indices(len(pieces.owner))
        assert step == 1 and stop - self.start == n_fish * self.per, "a spine's pieces are one run, fish by fish"
        self.env = tuple(float(v) for v in self.env)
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
        p = self.p
        _spine(self.GRID, self.ix, self.env[0], self.env[1], self.env[2], self.pivot, self.wave, self.phase, self.amp, self.bend, self.arch, self.L,
               self.fin, self.fin_at, self.fin_out, self.fin_up, self.lean, self.tail, self.start, self.per, p.r, p.t, p.n, p.b, p.lean)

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
    only, the fish corrects by what it feels. `ease` (seconds, one a fish; 0: none): the bend's own inertia. Without it the spine starts and stops
    bending at full speed from one step to the next (owner, 24 Dec: abrupt); a turn is about three times `ease` in coming.
    """

    def __init__(self, spine: Spine, hertz, cruise, gain=1.2, bend_most=1.3, bend_rate=1.2, fin_most=.45, arch_most=.15, lean_most=.4):
        self.s, self.hz0, self.u0, self.gain, self.bend_most, self.bend_rate, self.fin_most = spine, hertz, cruise, gain, bend_most, bend_rate, fin_most
        self.arch_most, self.lean_most = arch_most, lean_most
        self.k_pitch, self.k_rate, self.k_path, self.k_trim, self.k_pelvic, self.trim = 5.0, 2.0, 1.0, .1, 0.0, (-.15, .4)
        self.least = 0.0                           # the share of its cruising speed it never swims slower than (a heavy shark that stops, sinks)
        self.burst, self.coast, self.dip = 1.0, 0.0, 0.0          # beat and coast (0: off): beat to `burst` x the speed it wants, glide down to `coast` x (owner, 28 Dec:
                                                   # no animal swims with constant high effort; sometimes they coast); `dip`, radians: the
                                                   # downhill slope it glides on (a heavy fish glides down and climbs back: Weihs 1973)
        f = spine.f
        self.turn, self.speed, self.climb = np.zeros(f), np.full(f, float(cruise)), np.zeros(f)
        self.hz = np.full(f, float(hertz))
        self.u = np.zeros(f)                       # speed, path, heading, pitch and roll as the fish feels them: evened out over a beat
        self.fwd = self.vel = self.who = None
        self.aoa, self.more, self.yawing = np.zeros(f), np.zeros(f), np.zeros(f)
        self.ease, self.aim, self.swing, self.due = np.zeros(f), np.zeros(f), np.zeros(f), np.zeros(f)       # the bend's inertia, where it is going, how fast it moves
        self.gliding = np.zeros(f, np.bool_)

    def sense(self, swim: "Swim", who, dt):
        f = self.s.f
        first = self.fwd is None
        if first:
            self.fwd, self.vel, self.nose, self.rise, self.rates = np.zeros((f, 3)), np.zeros((f, 3)), np.zeros(f), np.zeros(f), np.zeros((f, 3))
            self.pitch, self.path, self.roll = np.zeros(f), np.zeros(f), np.zeros(f)
        if self.who is None or self.who[0] is not who:                                   # the bodies' numbers, once for each list given
            self.who = who, np.ascontiguousarray(np.arange(len(swim.X))[who], np.int64)
        _sense(dt, self.who[1], swim.R, swim.xi, self.hz, np.full(f, self.u0, float), first, self.fwd, self.vel, self.nose, self.rise, self.u,
               self.pitch, self.path, self.roll, self.rates, self.yawing)

    def act(self, dt):
        s, f = self.s, self.s.f
        _act(dt, self.hz, np.full(f, self.hz0, float), np.full(f, self.u0, float), self.speed, float(self.least), self.u, self.turn, self.yawing,
             float(self.gain), s.L, self.more, float(self.bend_most), float(self.bend_rate), self.climb, self.path, self.aoa, float(self.k_trim),
             float(self.trim[0]), float(self.trim[1]), float(self.k_pitch), float(self.k_path), self.pitch, float(self.k_rate), self.rates,
             float(self.k_pelvic), float(self.fin_most), s.fin, float(self.lean_most), s.lean, float(self.arch_most), s.arch, self.roll, s.amp, s.bend,
             s.phase, self.ease, self.aim, self.swing, self.due, float(self.burst), float(self.coast), float(self.dip), self.gliding)
        s.shape()

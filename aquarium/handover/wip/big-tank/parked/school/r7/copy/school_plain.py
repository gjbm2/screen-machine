"""The school's step-by-step arithmetic as it was first written, in numpy: the reference that the compiled loops in
aquarium/service/world/bigtank_school.py (`_advance`, `_steer`, `_felt`, `_record`) and aquarium/tools/bigtank_jack_swim.py (`_act`) must match
(test_bigtank_school_swim.py). Not used by any world. `plain(school)` puts a school on these."""
import types

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world import bigtank_school as SC


def round_to(by, turning):
    """bigtank_school._round_to."""
    by = (by + np.pi) % (2 * np.pi) - np.pi
    return np.where((np.abs(by) > 1.8) & (by * turning < 0) & (np.abs(turning) > .3), by - np.copysign(2 * np.pi, by), by)


def advance(s, dt):
    """bigtank_school.advance: a fish moved along its path, only ever where its nose points."""
    row, L = s.row, s._L
    err = round_to(s.want_yaw - s.yaw, s._turning())
    most = row["turn"] * (1 + np.maximum(s.alarm, s.hurry))
    s.turn += (np.clip(row["quick"] * (1 + s.hurry) * err, -most, most) - s.turn) * (dt / (.12 - .05 * s.hurry))
    s.yaw += s.turn * dt
    steep = s.slope()
    s.pitch += (np.clip(.9 * (s.want_depth - s.pos[:, 1]), -steep, steep) - s.pitch) * (dt / .4)
    bank = row.get("bank", .12)
    s.roll += (np.clip(.18 * s.turn, -bank, bank) - s.roll) * (dt / .25)
    s.speed += (s.want_speed - s.speed) * (dt / .5)
    s.phase += (s.beat[0] + np.maximum(s.speed - s.beat[1], 0) * s.beat[2]) * dt
    s.bend += (np.clip(1.25 * s.turn * s.len / np.maximum(s.speed, .1), -1.3, 1.3) - s.bend) * (dt / .2)
    f, go = s.fwd(), s.speed * dt
    with np.errstate(divide="ignore", invalid="ignore"):
        glass = np.maximum((-L[0] - s.fore * f[:, 2] - s.pos[:, 2]) / f[:, 2], 0)
        sand = np.maximum((s.pos[:, 1] + s.fore * f[:, 1] - L[4] - .2 * s.len) / -f[:, 1], 0)
        top = np.maximum((L[5] - .2 * s.len - s.pos[:, 1] - s.fore * f[:, 1]) / f[:, 1], 0)
    go = np.where(f[:, 2] > 1e-3, np.minimum(go, glass), go)
    go = np.where(f[:, 1] < -1e-3, np.minimum(go, sand), np.where(f[:, 1] > 1e-3, np.minimum(go, top), go))
    s.pos += f * go[:, None]


def act(m, dt):
    """bigtank_jack_swim.Motor.act: what a trevally does with its body."""
    from aquarium.tools import bigtank_jack_swim as JS
    s = m.s
    want = np.maximum(m.speed, m.least * m.u0)
    m.hz += (m.hz0 * np.clip(want / m.u0 + .8 * (want - m.u) / m.u0, .35, JS.FASTEST) - m.hz) * min(dt / JS.QUICK, 1.0)
    gliding = m.u > 1.18 * want
    if m.fixed is not None:
        m.hz[:], gliding = m.fixed, False
    full = m.calm + (1 - m.calm) * np.clip(np.maximum(m.urgent, (want / m.u0 - 1.1) / .3), 0, 1)
    s.amp += np.clip(np.where(gliding, 0.0, full) - s.amp, -dt * m.hz * 1.5, dt * m.hz * 1.5)
    per = s.L / np.maximum(m.u, .15 * m.u0)
    rate = JS.BEND_CALM + (m.bend_rate - JS.BEND_CALM) * np.clip(m.urgent, 0, 1)
    if m.easing > 0:
        soft = np.maximum(m.easing * (1 - .8 * np.clip(m.urgent, 0, 1)), 2 * dt)
        m.due += (m.turn - m.due) * np.minimum(dt / (3 * soft + .1), 1.0)
        m.more[:] = np.clip(m.more + .5 * (m.due - m.yawing) * per / m.gain * dt, -.5, .5)
        m.aim += (np.clip(m.turn * per / m.gain + m.more, -m.bend_most, m.bend_most) - m.aim) * np.minimum(dt / soft, 1.0)
        m.swing[:] = np.clip(m.swing + ((m.aim - s.bend) / soft ** 2 - 2 * m.swing / soft) * dt, -rate, rate)
        s.bend += m.swing * dt
    else:
        m.due[:] = m.turn
        m.more[:] = np.clip(m.more + .5 * (m.turn - m.yawing) * per / m.gain * dt, -.5, .5) * (np.abs(m.turn) > 1e-3)
        s.bend += np.clip(np.clip(m.turn * per / m.gain + m.more, -m.bend_most, m.bend_most) - s.bend, -rate * dt, rate * dt)
    err = m.climb - m.path
    m.aoa[:] = np.clip(m.aoa + m.k_trim * err * dt, *m.trim)
    tip = m.k_pitch * (m.climb + m.k_path * err + m.aoa - m.pitch) - m.k_rate * m.rates[:, 0]
    s.lean += np.clip(np.clip(tip, -m.lean_most, m.lean_most) - s.lean, -3.0 * dt, 3.0 * dt)
    s.arch += np.clip(np.clip(.5 * tip, -m.arch_most, m.arch_most) - s.arch, -1.5 * dt, 1.5 * dt)
    both = np.clip(m.k_fin * err, -m.fin_most, m.fin_most)
    m.lying += (np.clip(-m.bank * m.due, -m.bank_most, m.bank_most) + m.sway - m.lying) * min(dt / .2, 1.0)
    tilt = 1.6 * (m.roll - m.lying) + .5 * m.rates[:, 2]
    s.fin[:, 0, 0] = np.clip(both + tilt, -m.fin_most, m.fin_most)
    s.fin[:, 0, 1] = np.clip(both - tilt, -m.fin_most, m.fin_most)
    s.phase += m.hz * dt
    if m.reynolds > 0:
        c = np.clip((np.maximum(m.u, .2 * m.u0) * s.L / JS.RE0) ** -m.reynolds, .4, 2.5)
        c = c * (1 + m.brake * np.clip((m.u - 1.05 * want) / (.3 * m.u0), 0, 1))
        at = s.start + (np.arange(s.f) * s.per)[:, None] + np.arange(len(s.sta))[None, :]
        s.p.kt[at] = m.kt0[at] * c[:, None]
    s.shape()


def body_step(b, s, dt):
    """bigtank_school.Bodies.step: a fish moved only by its body."""
    m, sw, row = b.motor, b.swim, s.row
    m.sense(sw, b.who, dt)
    going = np.where((np.hypot(m.vel[:, 0], m.vel[:, 2]) > .1)[:, None], m.vel, m.fwd)
    yaw = np.arctan2(going[:, 0], -going[:, 2])
    urgent = np.clip(np.maximum(s.alarm, s.hurry), 0, 1)
    most = row["turn"] * (b.CALM + (1 - b.CALM) * urgent) * (1 + s.alarm)
    most = np.minimum(most, np.maximum(m.u, .1) / ((1 - .4 * urgent) * s.len))
    wish = np.clip(row["quick"] * (.5 + .5 * urgent) * round_to(s.want_yaw - yaw, b.turn if s.row["berth"].get("comes_s") else np.zeros(s.n)), -most, most)
    b.turn += (wish - b.turn) * np.minimum(dt / (b.SETTLE * (1 - .7 * urgent)), 1.0)
    m.turn[:], m.urgent[:] = b.turn, urgent
    if b.lies or b.rolls:
        b.roll += -b.roll * dt / .7 + b.rolls * np.sqrt(2 * dt / .7) * b.rng.standard_normal(s.n)
        m.sway[:] = b.set + b.roll
    m.speed[:] = s.want_speed
    steep = s.slope()
    over = np.maximum(np.abs(m.pitch) - steep, 0.0)
    m.climb[:] = np.clip(.9 * (s.want_depth - sw.X[:, 1]), -steep, steep) * np.maximum(1 - over / .25, 0.0)
    act(m, dt)
    SC._press(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.len, b.spine.mass, s._L, b.STIFF, b.push, b.per, b.tail_at)      # (compiled from the start: the same loop)
    sw.step(dt, push=b.push)
    R = sw.R
    s.yaw[:], s.pitch[:], s.roll[:], s.turn[:] = yaw, m.pitch, -m.roll, m.yawing
    s.speed[:], s.amp[:] = np.maximum(m.u, .02), b.spine.amp
    s.att[0], s.att[1], s.att[2] = np.arctan2(-R[:, 0, 2], R[:, 2, 2]), np.arcsin(np.clip(-R[:, 1, 2], -1, 1)), np.arctan2(-R[:, 1, 0], R[:, 1, 1])


def write(s, rec, teleported):
    """bigtank_school.School.write: its fish into the state message."""
    q = P.unreal_quat(s.yaw, s.pitch, s.roll) if s.att is None else P.unreal_quat(*s.att)
    q = np.where(q[:, 3:] < 0, -q, q)
    rec["p"] = P.unreal_pos(s.pos)
    rec["q"] = np.rint(q * 32767)
    rec["phase"] = (s.phase % 1.0 * 65536).astype(np.int64) & 0xFFFF
    rec["amp"] = np.rint(np.clip(s.amp, 0, 1) * 255)
    rec["bend"] = np.rint(np.clip(s.bend / 1.3, -1, 1) * 127)
    rec["flags"] = np.where(teleported, P.TELEPORT, 0)


def step(s, dt, animals=(), tick=0, skin=None):
    """bigtank_school.School.step, on the loops above."""
    s.t += dt
    s.skin = skin or (lambda j: animals[j].hull()[:, :3])
    s._walls()
    if s.placed < 1 and animals:
        s._place(animals)
    if tick % SC.THINK == s.look:
        s.wants(animals, SC.THINK * dt)
        s.looked = s.t
    s.look_ahead((tick - s.look) % SC.THINK)
    if s.body is not None:
        body_step(s.body, s, dt)
    else:
        advance(s, dt)
    if tick % SC.THINK == (s.look + 1) % SC.THINK:
        s.count()


def plain(school):
    """Put a school on the numpy loops."""
    school.step, school.write = types.MethodType(step, school), types.MethodType(write, school)
    return school

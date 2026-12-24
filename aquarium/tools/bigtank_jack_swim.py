"""The big tank's trevally as bodies that swim by their own movement (aquarium/service/world/swim.py): the pieces a trevally is cut into, from the
same outline and the same middle line as its mesh and its shader (bigtank_jack.py), and the reflexes of a small quick fish (Motor).

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_jack_swim            the gait in open water, beside the measured one
    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_jack_swim flick      a burst and a sharp turn

What is measured (Hunter and Zweifel 1971, the jack mackerel; bigtank_jack.py has the reference): the tail's sweep is 0.21 to 0.23 of the length
peak to peak at every speed, and the beat alone sets the speed: bigtank_jack.hertz(speed, metres). A trevally has a swim bladder: it weighs
nothing in water.

What came out and what it took (24 Dec; `python -m aquarium.tools.bigtank_jack_swim` prints it):
- Speed: at the measured beat for 0.50 m/s (1.89 Hz at 0.55 m) it swims 0.50 m/s, stride 0.48 lengths, with DRAG 0.05 on the drawn swing. That is
  a high skin drag (a shark's here is 0.008 to 0.010), and it is what the measured line says of a slow jack: a stride under half a length.
- The model's stride is the same at every speed (0.47 to 0.48); the measured one grows with speed (0.38 at 0.3 m/s, 0.59 at 0.9). So beating at
  the measured rate for 0.9 m/s gives 0.72 m/s: to make 0.9 it beats 3.4 times a second where a jack beats 2.8. A drag that falls with speed
  would give the measured line; not done.
- The tail's sweep through the water comes out 0.15 of the length, not the measured 0.21 to 0.23: in the fish's own frame the tail travels the
  drawn 0.21, and the frame swings 5.6 degrees against it (recoil). The record's amp cannot go above the drawn swing, so reaching 0.21 needs
  the drawn travel raised by about 1.4 (bigtank_jack.AMP and a re-export): SWING stays 1.
- Pitch: a symmetric tail neither holds nor upsets it. With every reflex off the fish drifted 5 degrees in 10 s; with only an arch of the
  spine it held at a low drag and nosed over 3 to 14 degrees at the drag above, and could climb 7 degrees of 20 asked; with both pectorals
  turned as elevators (they sit at the balance point, so they lift and do not tip) it dived: the lift moved it across its own length and the
  body turned away from the path. A small lean of the tail fin (LEAN, 0.15 rad; a shark's is 0.4) holds the path to a twentieth of a
  degree and takes a 20 degree climb in a second. A real homocercal tail is worked unevenly by the fin's own muscles and does make such
  lift (Gibb, Dickson and Lauder 1999 on the chub mackerel; Lauder 2000: cited from memory, not re-read). The pectorals keep the back up.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_jack as J

STATIONS = W.Spine.GRID[::4]
SWING = 1.0                 # the tail's swing as a share of the drawn one (bigtank_jack.AMP): what the measured sweep needs. Sent in the record's amp
DRAG = .05                  # skin friction on the wetted area
EDGE = 1.0                  # the share of the theory's pull at the tail's edge
FIN_SHARE = .6              # how much of a dorsal or anal fin's height counts as body depth to the water (a thin lobe, mostly swept back)
METACENTRE = .003           # body lengths the buoyancy sits above the weight: next to nothing, as in a fish (it balances by fin)
BEND_MOST = 1.3             # radians between snout and tail tip: all the record can draw (bigtank_export_jack.BEND)
BEND_RATE = 9.0             # radians a second: a startled small fish is bent double inside a tail beat (a shark: 1.2)
BEND_CALM = 2.0             # ... and unhurried, it bends as far in two thirds of a second
QUICK = .25                 # seconds for the beat's rate to follow the wish (a shark: 1)
FASTEST = 3.2               # the beat's ceiling as a share of the cruising beat: a startled fish's few hard beats (6 Hz for a 0.55 m fish)
LEAN = .15                  # radians: the most the tail fin leans to press the tail down or lift it (a shark: 0.4). See Motor
GAIN = 1.2                  # body lengths of path a radian of bend turns it through: a first guess the motor corrects


def outline(kind="bigeye"):
    """At STATIONS, in body lengths: the silhouette's depth as the water feels it, the body's width, the body's own height, and the tail's wake
    height (the forked tail fin sheds from tip to tip, though the fork between is open water)."""
    sil, form, sta = J.silhouette(201, kind), J.Form(kind), STATIONS
    at = lambda a: np.interp(np.minimum(sta, .992), sil["s"], a)        # noqa: E731  (the tips' own height is at 0.993: beyond it the table is empty)
    top, low, btop, blow, gap = at(sil["top"]), at(sil["bottom"]), at(sil["body_top"]), at(sil["body_bottom"]), at(sil["gap"])
    stalk = np.interp(sta, [J.END, 1.0], [J.DRAWN["tail"]["stalk"], .004])
    tall = np.where(sta <= J.END, np.maximum(btop - blow, .004), stalk)
    wide = np.maximum(2 * form.wide(np.minimum(sta, 1.0)), .002)
    tail = sta >= J.DRAWN["tail"]["from"]
    depth = np.where(tail, top - low - gap, tall + FIN_SHARE * np.maximum(top - low - tall, 0))      # the fork's open water resists nothing
    span = depth.copy()
    span[tail] = np.maximum.accumulate(top[tail]) - np.minimum.accumulate(low[tail])
    return depth, wide, tall, span


def paired(kind="bigeye"):
    """The pectoral and pelvic fins as lifting plates: (along, out from the middle, up, area, lift slope), body lengths. The mesh draws them
    laid back along the body; what counts here is each fin's own area and length."""
    form, out = J.Form(kind), []
    for name, (lead, trail, (at, up, _), _) in J.PAIRED.items():
        lead, trail = np.array(lead), np.array(trail)
        chord = np.abs(lead[:, 1] - trail[:, 1]) + np.abs(lead[:, 0] - trail[:, 0]) * .25          # across the fin's own length
        long = float(np.hypot(*lead[-1]))
        area = float(np.trapezoid(chord, np.linspace(0, long, len(chord))))
        ar = long ** 2 / area
        s = at + .35 * float(lead[-1, 0])
        out.append((s, float(form.wide(s)) + .4 * long, float(form.mid(at) + up * form.high(at)), area, 2 * np.pi * ar / (ar + 2)))
    return out


def per(kind="bigeye"):
    return len(STATIONS) + 2 * len(paired(kind))


def body(pieces, at, n=1, metres=None, kind="bigeye", swing=None, drag=None, edge=None):
    """A Spine for n trevally of one body (the bigeye's and the golden's are the same body) in `pieces[at]`. metres: one length, or one each."""
    k = J.KINDS[kind]
    metres = k.metres if metres is None else metres
    depth, wide, tall, span = outline(kind)
    one = W.Spine(W.Pieces(np.zeros(per(kind), int)), slice(0, per(kind)), 1, 1.0, J.AMP, J.PIVOT, k.wave, STATIONS, depth, wide, tall, fins=paired(kind), span=span,
                  tail_from=J.DRAWN["tail"]["from"])
    dense = J.mass(k.metres) / (float(one.mass[0]) * k.metres ** 3)     # the body here is an ellipse at each station: give it the fish's own weight
    return W.Spine(pieces, at, n, metres, tuple((SWING if swing is None else swing) * a for a in J.AMP), J.PIVOT, k.wave, STATIONS, depth, wide, tall, density=dense,
                   drag=DRAG if drag is None else drag, fins=paired(kind), span=span, tail_from=J.DRAWN["tail"]["from"], edge=EDGE if edge is None else edge)


class Motor(W.Motor):
    """A trevally's reflexes: the core's Motor (turn, speed and climb in; beat, bend and fins out) with a small fish's quickness and a symmetric
    tail. `hz0` and `u0` are one each (fish of different lengths beat at different rates). What differs from a shark:
    - the beat's rate follows the wish in a quarter of a second, and may go to FASTEST times the cruising beat: a startled fish is not given
      a speed, it beats harder and faster for a few beats;
    - startled (`urgent` 1) it bends as far as the record can draw in a seventh of a second; calm, in two thirds of a second;
    - the tail fin leans only a little (LEAN: the tail is symmetric and the fin's own muscles tilt it), with a little arch of the spine. Both
      pectorals as elevators (k_fin) are off: the module's note says why."""

    def __init__(self, spine, hertz, cruise):
        super().__init__(spine, 1.0, 1.0, gain=GAIN, bend_most=BEND_MOST, bend_rate=BEND_RATE, arch_most=.12, lean_most=LEAN)
        f = spine.f
        self.hz0, self.u0 = np.broadcast_to(np.asarray(hertz, float), (f,)).copy(), np.broadcast_to(np.asarray(cruise, float), (f,)).copy()
        self.speed, self.hz = self.u0.copy(), self.hz0.copy()
        self.k_path, self.trim = .25, (-.05, .05)  # it weighs nothing: its nose points along its path (a shark's is tipped above it for lift)
        self.k_fin = 0.0                           # both pectorals as elevators: off. Tried at 1.2 radians a radian of path error, it dived (see the note)
        self.fixed = None                          # for the checks: a beat rate held whatever the speed, the tail never quiet
        self.urgent = np.zeros(f)                  # 0 calm .. 1 startled: how fast it bends (BEND_CALM .. BEND_RATE)

    def act(self, dt):
        s = self.s
        want = np.maximum(self.speed, self.least * self.u0)
        self.hz += (self.hz0 * np.clip(want / self.u0 + .8 * (want - self.u) / self.u0, .35, FASTEST) - self.hz) * min(dt / QUICK, 1.0)
        gliding = self.u > 1.18 * want
        if self.fixed is not None:
            self.hz[:], gliding = self.fixed, False
        s.amp += np.clip(np.where(gliding, 0.0, 1.0) - s.amp, -dt * self.hz * 1.5, dt * self.hz * 1.5)
        per = s.L / np.maximum(self.u, .15 * self.u0)
        self.more = np.clip(self.more + .5 * (self.turn - self.yawing) * per / self.gain * dt, -.5, .5) * (np.abs(self.turn) > 1e-3)
        bend = np.clip(self.turn * per / self.gain + self.more, -self.bend_most, self.bend_most)
        rate = (BEND_CALM + (self.bend_rate - BEND_CALM) * np.clip(self.urgent, 0, 1)) * dt
        s.bend += np.clip(bend - s.bend, -rate, rate)
        err = self.climb - self.path
        self.aoa = np.clip(self.aoa + self.k_trim * err * dt, *self.trim)
        tip = self.k_pitch * (self.climb + self.k_path * err + self.aoa - self.pitch) - self.k_rate * self.rates[:, 0]
        s.lean += np.clip(np.clip(tip, -self.lean_most, self.lean_most) - s.lean, -3.0 * dt, 3.0 * dt)
        s.arch += np.clip(np.clip(.5 * tip, -self.arch_most, self.arch_most) - s.arch, -1.5 * dt, 1.5 * dt)
        both = np.clip(self.k_fin * err, -self.fin_most, self.fin_most)
        tilt = 1.6 * self.roll + .5 * self.rates[:, 2]
        s.fin[:, 0, 0] = np.clip(both + tilt, -self.fin_most, self.fin_most)
        s.fin[:, 0, 1] = np.clip(both - tilt, -self.fin_most, self.fin_most)
        s.beat(self.hz, dt)


def alone(metres=None, speed=None, **kw):
    """One trevally by itself in open water, for the checks: (pieces, spine, swim, motor)."""
    k = J.KINDS["bigeye"]
    metres, speed = k.metres if metres is None else metres, k.speed if speed is None else speed
    p = W.Pieces(np.zeros(per(), int))
    sp = body(p, slice(0, per()), 1, metres, **kw)
    w = W.Swim(p, [[0, 0, 0]], [np.eye(3)], righting=sp.mass * W.G * METACENTRE * metres)
    return p, sp, w, Motor(sp, J.hertz(speed, metres), speed)


# ------------------------------------------------------------------------------------------------------------- the checks

DT = 1 / 60


def gait(speed=None, metres=None, seconds=24.0, hold=True, set=None, **kw):
    """Beat at the measured rate for a speed and see what comes out. hold: False = the beat's rate fixed at the measured one (no reflex on speed).
    -> {speed, stride (lengths a beat), sweep (the tail tip's travel across its path, lengths peak to peak), nose (the snout's), strouhal, pitch
    (degrees, mean and drift), rise (metres)}."""
    k = J.KINDS["bigeye"]
    metres, speed = k.metres if metres is None else metres, k.speed if speed is None else speed
    p, sp, w, m = alone(metres, speed, **kw)
    hz = J.hertz(speed, metres)
    if not hold:
        m.fixed = hz
    for name, v in (set or {}).items():
        setattr(m, name, v)
    log, who = [], np.array([0])
    n = int(seconds / DT)
    for i in range(n):
        m.sense(w, who, DT)
        m.act(DT)
        w.step(DT)
        R, X = w.R[0], w.X[0]
        fwd = -R[:, 2]
        log.append((*X, *(X + R @ p.r[len(STATIONS) - 1]), *(X + R @ p.r[0]), np.arcsin(fwd[1]), m.hz[0], w.xi[0, :3] @ fwd, p.r[len(STATIONS) - 1][0],
                    np.arctan2(fwd[0], -fwd[2])))
    a = np.array(log)[n // 2:]
    t = np.arange(len(a)) * DT
    path = a[-1, :3] - a[0, :3]
    u = float(np.linalg.norm(path) / t[-1])
    ahead = path / np.linalg.norm(path)
    side = np.cross(ahead, [0, 1.0, 0])
    side /= np.linalg.norm(side)
    f = float(a[:, 10].mean())

    def sweep(q):                                                        # across the path, the slow drift taken off, peak to peak over the beats
        x = (q - a[0, :3]) @ side
        x = x - np.polyval(np.polyfit(t, x, 2), t)
        beats = max(int(t[-1] * f), 1)
        return float(np.mean([np.ptp(c) for c in np.array_split(x, beats)]))
    tail, nose = sweep(a[:, 3:6]) / metres, sweep(a[:, 6:9]) / metres
    beats = max(int(t[-1] * f), 1)
    drawn = float(np.mean([np.ptp(c) for c in np.array_split(a[:, 12], beats)])) / metres
    yaw = np.unwrap(a[:, 13])
    swing = float(np.degrees(np.mean([np.ptp(c) for c in np.array_split(yaw - np.polyval(np.polyfit(t, yaw, 2), t), beats)])))
    return {"speed": u, "hertz": f, "stride": u / f / metres, "sweep": tail, "nose": nose, "strouhal": f * tail * metres / u,
            "pitch": (float(np.degrees(a[:, 9]).mean()), float(np.degrees(a[-60:, 9].mean() - a[:60, 9].mean()))), "rise": float(a[-1, 1] - a[0, 1]),
            "mass": float(sp.mass[0]), "drawn": drawn, "yaw": swing}


def script(wants, seconds, metres=None, speed=None, fps=12):
    """One trevally through a list of wishes: wants(t, motor) sets motor.turn, .speed, .climb. -> the log, a row a step: t, X (3), heading,
    pitch, speed along the nose, beat rate, amp, bend, turning rate, then what its reflexes move (a pectoral fin, the tail's lean, the arch, its
    roll rate); and the frames for a drawing (t, X, R, the middle line), `fps` a second."""
    p, sp, w, m = alone(metres, speed)
    who, log, frames = np.array([0]), [], []
    for i in range(int(seconds / DT)):
        t = i * DT
        wants(t, m)
        m.sense(w, who, DT)
        m.act(DT)
        w.step(DT)
        fwd = -w.R[0][:, 2]
        log.append((t, *w.X[0], np.arctan2(fwd[0], -fwd[2]), np.arcsin(np.clip(fwd[1], -1, 1)), w.xi[0, :3] @ fwd, m.hz[0], sp.amp[0], sp.bend[0], -w.xi[0, 4],
                    sp.fin[0, 0, 0], sp.lean[0], sp.arch[0], w.xi[0, 3]))
        if int(i * fps * DT) > int((i - 1) * fps * DT) or i == 0:
            x, y, z, _, _ = sp.line()
            frames.append((t, w.X[0].copy(), w.R[0].copy(), np.stack([x[0], y[0], z[0]], 1) * sp.L[0]))
    return np.array(log), frames, sp.L[0]


def chatter(log, a=0, b=None):
    """How often each reflex reverses from one step to the next, as shares of the steps: a pectoral fin, the tail's lean, the arch, the roll rate.
    A reflex that answers the very last step's reading reverses on most steps (aquarium/service/tests/test_swim.py has the sharks' measure)."""
    out = {}
    for name, col in (("fin", 11), ("lean", 12), ("arch", 13), ("roll rate", 14)):
        d = np.diff(log[a:b, col])
        d = d[np.abs(d) > 1e-9]
        out[name] = round(float((d[1:] * d[:-1] < 0).mean()), 3) if len(d) > 2 else 0.0
    return out


def flick():
    """A startled burst and a sharp turn, as numbers."""
    k = J.KINDS["bigeye"]
    log, _, _ = script(lambda t, m: None, 20)
    print(f"steady cruise, its reflexes' reversals from step to step (under a tenth is calm): {chatter(log, int(8 / DT))}")

    def burst(t, m):
        m.speed[:] = 1.8 * k.speed if 8 <= t < 9.5 else k.speed
        m.urgent[:] = 1.0 if 8 <= t < 9.5 else 0.0
    log, frames, L = script(burst, 14)
    at = lambda t: int(t / DT)                                           # noqa: E731
    u, hz = log[:, 6], log[:, 7]
    smooth = np.convolve(u, np.ones(31) / 31, "same")                    # over about a beat
    print(f"burst (it wants 1.8 times its cruise for 1.5 s): the beat goes from {hz[at(7.9)]:.2f} to {hz[at(8):at(9.5)].max():.2f} Hz within "
          f"{(np.argmax(hz[at(8):at(9.5)] > .9 * hz[at(8):at(9.5)].max())) * DT:.2f} s; speed {smooth[at(7.9)]:.2f} -> {smooth[at(8.5)]:.2f} m/s after half a second, "
          f"{smooth[at(9.0)]:.2f} after one, {smooth[at(9.5)]:.2f} at its end ({smooth[at(8):at(10)].max() / L:.1f} lengths a second at most); "
          f"then it glides and is back at {smooth[at(12)]:.2f} m/s 2.5 s later. Hardest pull {np.diff(smooth)[at(8):at(9)].max() / DT:.2f} m/s2")

    def turn(t, m):
        m.turn[:] = 2.2 if 8 <= t < 9.2 else 0.0
        m.urgent[:] = 1.0 if 8 <= t < 9.2 else 0.0
    log, frames, L = script(turn, 14)
    head = np.degrees(np.unwrap(log[:, 4]))
    sm = np.convolve(head, np.ones(31) / 31, "same")
    rate = np.gradient(sm, DT)
    path = log[at(8):at(9.2), 1:4]
    arc = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
    turned = np.radians(sm[at(9.2)] - sm[at(8)])
    print(f"sharp turn (it wants 126 degrees a second for 1.2 s): turns {sm[at(9.2)] - sm[at(8)]:.0f} degrees in the 1.2 s and {sm[at(10.5)] - sm[at(8)]:.0f} in all, "
          f"{rate[at(8):at(9.5)].max():.0f} degrees a second at most, the spine bent to {np.abs(log[at(8):at(9.3), 9]).max():.2f} rad within "
          f"{np.argmax(np.abs(log[at(8):at(9.3), 9]) > .9 * np.abs(log[at(8):at(9.3), 9]).max()) * DT:.2f} s; its path's radius {arc / max(turned, 1e-6) / L:.2f} lengths; "
          f"speed {log[at(7.5):at(8), 6].mean():.2f} -> {log[at(9.0):at(9.4), 6].mean():.2f} m/s through it")

    def climb(t, m):
        m.climb[:] = .35 if 8 <= t < 11 else 0.0
    log, _, _ = script(climb, 15)
    slope = np.degrees(np.arctan2(np.gradient(log[:, 2], DT), np.maximum(log[:, 6], .05)))
    sl = np.convolve(slope, np.ones(31) / 31, "same")
    print(f"climb (it wants a 20 degree slope for 3 s): on {sl[at(9)]:.0f} degrees after 1 s, {sl[at(10.5)]:.0f} after 2.5 s; rose {log[at(11), 2] - log[at(8), 2]:.2f} m "
          f"(a 20 degree slope at that speed for 3 s: {np.sin(.35) * log[at(8):at(11), 6].mean() * 3:.2f} m); level again within "
          f"{(np.argmax(np.abs(sl[at(11):]) < 3)) * DT:.1f} s, its height then drifting {log[-1, 2] - log[at(13), 2]:+.3f} m in the last 2 s; nose {np.degrees(log[at(10.5), 5]):.0f} degrees up")
    return frames, L


def draw(frames, L, path, every=1, cell=(240, 150), cols=8, scale=260.0):
    """A strip of top views (the reference strips' form): each frame the fish from above, the cell's middle on the fish, the water's axes fixed
    (so its heading is what turns)."""
    from PIL import Image, ImageDraw
    form = J.Form()
    S = W.Spine.GRID
    half = np.maximum(form.wide(np.minimum(S, 1.0)), .004) * L
    frames = frames[::every]
    rows = -(-len(frames) // cols)
    img = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (12, 52, 62))
    for n, (t, X, R, line) in enumerate(frames):
        one = Image.new("RGB", cell, (12, 52, 62) if (n + n // cols) % 2 else (16, 60, 70))
        d, ox, oy, mid = ImageDraw.Draw(one), 0, 0, X
        pts = X + line @ R.T                                             # the middle line in the water
        tan = np.gradient(pts[:, [0, 2]], axis=0)
        tan /= np.linalg.norm(tan, axis=1)[:, None]
        nor = np.stack([tan[:, 1], -tan[:, 0]], 1)
        side = lambda sgn: (pts[:, [0, 2]] + sgn * nor * half[:, None] - mid[[0, 2]]) * scale + (cell[0] / 2, cell[1] / 2)      # noqa: E731
        poly = np.concatenate([side(1), side(-1)[::-1]])
        d.polygon([(ox + float(x), oy + float(y)) for x, y in poly], fill=(150, 190, 185))
        d.text((ox + 4, oy + 3), f"{t:.2f}", fill=(240, 230, 60))
        img.paste(one, ((n % cols) * cell[0], (n // cols) * cell[1]))
    img.save(path, quality=90)


def plain_film(path, size=(960, 540), scale=300.0):
    """One trevally from above (top half) and from its side (bottom half) through: cruise, a startled burst, a sharp turn to the right, a
    climb, cruise. The picture follows the fish; the marks stand still in the water, a quarter of a metre apart."""
    from PIL import Image, ImageDraw
    from aquarium.tools import bigtank_film as FM
    k, form, sil = J.KINDS["bigeye"], J.Form(), J.silhouette(201)
    S = W.Spine.GRID
    half = np.maximum(form.wide(np.minimum(S, 1.0)), .004)
    top, low = (np.interp(np.minimum(S, .992), sil["s"], sil[n]) for n in ("top", "bottom"))
    plan = ((0, 4, "cruising: it wants 0.5 m/s"), (4, 5.5, "startled: it wants 0.9 m/s for 1.5 s"), (5.5, 9, "cruising"), (9, 10.2, "a sharp turn: it wants 126 degrees a second to its right"),
            (10.2, 13, "cruising"), (13, 16, "it wants a 20 degree climb"), (16, 17, "cruising"), (17, 19, "an unhurried turn: it wants 29 degrees a second"))

    def wants(t, m):
        m.speed[:] = 1.8 * k.speed if 4 <= t - 4 < 5.5 else k.speed
        m.turn[:] = 2.2 if 9 <= t - 4 < 10.2 else .5 if 17 <= t - 4 < 19 else 0.0
        m.urgent[:] = 1.0 if 4 <= t - 4 < 5.5 or 9 <= t - 4 < 10.2 else 0.0
        m.climb[:] = .35 if 13 <= t - 4 < 16 else 0.0
    log, frames, L = script(wants, 23, fps=FM.FPS)
    frames = [f for f in frames if f[0] >= 4]                             # the first seconds it is still finding its pace
    film = FM.Film(path, size)
    Wd, Ht = size
    cam = frames[0][1].copy()
    for t, X, R, line in frames:
        cam += (X - cam) * .25
        i = min(int(t / DT), len(log) - 1)
        img = Image.new("RGB", size, (12, 52, 62))
        d = ImageDraw.Draw(img)
        d.line([(0, Ht // 2), (Wd, Ht // 2)], fill=(30, 80, 92))
        pts = X + line @ R.T
        # from above: the water's x across, z down the picture
        c = np.array([Wd / 2, Ht / 4])
        for gx in np.arange(np.floor((cam[0] - 2) * 4) / 4, cam[0] + 2, .25):
            for gz in np.arange(np.floor((cam[2] - 1) * 4) / 4, cam[2] + 1, .25):
                q = (np.array([gx, gz]) - cam[[0, 2]]) * scale + c
                if 0 <= q[1] < Ht / 2 - 2:
                    d.rectangle([float(q[0]) - 1, float(q[1]) - 1, float(q[0]) + 1, float(q[1]) + 1], fill=(60, 120, 132))
        tan = np.gradient(pts[:, [0, 2]], axis=0)
        tan /= np.maximum(np.linalg.norm(tan, axis=1), 1e-9)[:, None]
        nor = np.stack([tan[:, 1], -tan[:, 0]], 1)
        side = lambda sgn: (pts[:, [0, 2]] + sgn * nor * (half * L)[:, None] - cam[[0, 2]]) * scale + c      # noqa: E731
        d.polygon([(float(x), float(min(y, Ht / 2 - 1))) for x, y in np.concatenate([side(1), side(-1)[::-1]])], fill=(150, 190, 185))
        # from its right side: along where it is heading across, height up
        hx = log[max(i - 30, 0):i + 1, 4].mean()
        h = np.array([np.sin(hx), 0, -np.cos(hx)])
        c = np.array([Wd / 2, 3 * Ht / 4])
        along0 = cam @ h
        for ga in np.arange(np.floor((along0 - 2) * 4) / 4, along0 + 2, .25):
            for gy in np.arange(np.floor((cam[1] - 1) * 4) / 4, cam[1] + 1, .25):
                q = np.array([(ga - along0), -(gy - cam[1])]) * scale + c
                if Ht / 2 + 2 <= q[1] < Ht:
                    d.rectangle([float(q[0]) - 1, float(q[1]) - 1, float(q[0]) + 1, float(q[1]) + 1], fill=(60, 120, 132))
        edge = lambda a: np.stack([(pts + R[:, 1] * (a * L)[:, None] - cam) @ h, -(pts + R[:, 1] * (a * L)[:, None] - cam)[:, 1]], 1) * scale + c      # noqa: E731
        d.polygon([(float(x), float(max(y, Ht / 2 + 1))) for x, y in np.concatenate([edge(top), edge(low)[::-1]])], fill=(150, 190, 185))
        what = next((w for a, b, w in plan if a <= t - 4 < b), "")
        d.text((10, 8), f"from above   {t - 4:5.2f} s   {what}", fill=(240, 230, 60))
        d.text((10, Ht // 2 + 8), f"from its side   {log[i, 6]:.2f} m/s   tail {log[i, 7]:.2f} beats a second   marks 0.25 m apart, still in the water", fill=(240, 230, 60))
        film.add(np.asarray(img))
    film.close()


if __name__ == "__main__":
    import sys
    if "film" in sys.argv[1:]:
        plain_film(sys.argv[2])
        raise SystemExit
    if "flick" in sys.argv[1:]:
        frames, L = flick()
        out = next((a for a in sys.argv[2:] if a.endswith(".jpg")), None)
        if out:
            draw([f for f in frames if 7.75 <= f[0] < 10.4], L, out, cols=8)       # 12 a second
        raise SystemExit
    kw = {k: float(v) for k, v in (a.split("=") for a in sys.argv[1:] if "=" in a)}
    k = J.KINDS["bigeye"]
    print(f"trevally {k.metres} m, {J.mass(k.metres):.2f} kg; swing {kw.get('swing', SWING)} of the drawn, skin drag {kw.get('drag', DRAG)}, edge {kw.get('edge', EDGE)}")
    for metres in (k.metres, .46):
        for speed in (.3, .5, .7, .9):
            g = gait(speed, metres, hold=False, **kw)
            print(f"  {metres} m beating {g['hertz']:.2f} Hz (measured for {speed:.2f} m/s): swims {g['speed']:.3f} m/s, stride {g['stride']:.2f} lengths "
                  f"(measured {speed / g['hertz'] / metres:.2f}), tail sweep {g['sweep']:.3f} (0.21 to 0.23; in its own frame {g['drawn']:.3f}), snout {g['nose']:.3f}, "
                  f"frame swings {g['yaw']:.1f} deg, Strouhal {g['strouhal']:.2f}, "
                  f"pitch {g['pitch'][0]:+.1f} deg drifting {g['pitch'][1]:+.2f}, rose {g['rise']:+.3f} m", flush=True)

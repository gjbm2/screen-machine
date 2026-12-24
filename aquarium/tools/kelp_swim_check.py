"""The kelp forest's animals on the bench: one of each kind alone in open water, asked for one thing at a time, so that what its body
gives can be read as numbers (aquarium/service/world/kelp_body.py: rowing side fins and a tail on aquarium/service/world/swim.py).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_swim_check [kind ...]

For each kind: its pace when it wants its easy pace (rowing) and its cruise (tail); how long a quarter turn on the spot takes; how fast it
rises; how far it strays from the water it is in when it wants nothing and a swell passes; what a fright gives; and how often each of its
controls reverses from one tick to the next (over 10 to 20 % is chatter: docs/AQUARIUM_DAY.md).
"""
from __future__ import annotations

import copy
import sys

import numpy as np

from aquarium.service.world import kelp as K
from aquarium.service.world import kelp_body as KB

DT = 1 / 60
OPEN = {"ledge": np.array([-90.0, 0.0, 900.0, 0.0]), "balls": np.zeros((0, 5)), "cols": np.zeros((0, 6)), "table": np.array([[0.0, 0.0], [1.0, 1.0]]),
        "stem": 0.1, "late_s": 0.3}


def bench(rows, water, swell=False, seed=0):
    """One animal of each row, 6 m apart, with nothing round it: in still water 80 m deep, or (swell) in the scene's own water."""
    rows = copy.deepcopy(rows)
    for r in rows:
        r["count"] = 1
    w = dict(water)                                                               # the scene's own depth: the swell is the scene's at mid water
    if not swell:
        w = dict(w, bed=-40.0, surface=40.0, swell=[[0.0, 7.2, 53.0, 14.0, 0.0]], tide=[0.0, 0.0], eddies=dict(w["eddies"], speed=0.0))
    L = np.array([np.mean(r["length"]) for r in rows])
    X = np.stack([np.arange(len(rows)) * 6.0, np.full(len(rows), -1.0 if swell else 0.0), np.full(len(rows), -20.0)], 1)
    return KB.Bodies(rows, L, X, np.zeros(len(rows)), w, OPEN, seed)


def run(b, seconds, wants, t0=0.0):
    """Step the bench; wants(t, b) sets b.want, b.urgent, b.face. -> a log, a row a tick: X, heading, speed through the water along the
    nose, controls, turning rates."""
    log = []
    for i in range(int(seconds / DT)):
        t = t0 + i * DT
        wants(i * DT, b)
        b.step(DT, t)
        rel = b.xi[:, :3] - b.vel
        log.append(np.concatenate([b.X, np.arctan2(b.fwd[:, 0], -b.fwd[:, 2])[:, None], np.einsum("ij,ij->i", rel, -b.R[:, :, 2])[:, None], b.controls(),
                                   b.xi[:, 3:6], b.state()["amp"][:, None], b.state()["pamp"][:, None]], 1))
    return np.array(log)                                                         # (ticks, bodies, 3 + 1 + 1 + 8 + 3 + 2)


def reversals(a):
    """The share of ticks on which a control's change reverses. A beat of h strokes a second reverses it 2 h times in 60 (or twice that where
    both strokes count): 0.2 for a small fish rowing at 5 to 6. Changes under 0.0005 a tick
    (0.03 degrees) are too small to be seen on any fish here and count as none."""
    d = np.diff(a, axis=0)
    out = []
    for c in range(d.shape[1]):
        x = np.where(np.abs(d[:, c]) > 5e-4, d[:, c], 0.0)
        out.append(float((x[1:] * x[:-1] < 0).mean()))
    return np.array(out)


def main():
    scene = K.load()
    rows = [r for r in sorted(scene["species"], key=lambda s: s["id"]) if not sys.argv[1:] or r["name"] in sys.argv[1:]]
    names = [r["name"] for r in rows]
    L = np.array([np.mean(r["length"]) for r in rows])
    n = len(rows)
    ahead = np.array([0.0, 0.0, -1.0])

    def ask(speed_bl, urgent=0.0):
        def wants(t, b):
            b.want[:] = ahead * (np.array(speed_bl) * L)[:, None]
            b.urgent[:] = urgent
        return wants

    easy = [r["habit"].get("go_bl", r["swim"]["cruise_bl"]) for r in rows]
    cruise = [r["swim"]["cruise_bl"] for r in rows]
    print("kind        length  asked easy -> made (lengths/s), side fins' effort, tail | asked cruise -> made, tail's strength, beats/s | chatter (worst control, worst turning rate)")
    b = bench(rows, scene["water"])
    a = run(b, 24, ask(easy))
    c = run(bench(rows, scene["water"]), 24, ask(cruise))
    for k in range(n):
        s, e = a[600:, k], c[600:, k]
        rev = max(reversals(s[:, 5:13]).max(), reversals(e[:, 5:13]).max())
        spin = max(reversals(s[:, 13:16]).max(), reversals(e[:, 13:16]).max())
        print(f"{names[k]:<10}  {L[k]:.2f} m   {easy[k]:.2f} -> {s[:, 4].mean() / L[k]:.2f}, effort {s[:, 17].mean():.2f}, tail {s[:, 16].mean():.2f}   | "
              f"{cruise[k]:.2f} -> {e[:, 4].mean() / L[k]:.2f}, tail {e[:, 16].mean():.2f}, drift off line {np.ptp(e[:, 0]):.2f} m, rise {e[-1, 1] - e[0, 1]:+.2f} m | "
              f"{rev:.0%}, {spin:.0%}")

    def turn(t, b):
        b.want[:] = 0.0
        b.face[:] = np.pi / 2 if t > 2 else 0.0
    a = run(bench(rows, scene["water"]), 14, turn)
    print("\na quarter turn on the spot (it wants to go nowhere and to face its right): seconds to 80 degrees, how far it moved meanwhile, overshoot")
    for k in range(n):
        yaw = np.degrees(np.unwrap(a[:, k, 3]))
        hit = np.flatnonzero(yaw[120:] > 80)
        moved = np.linalg.norm(a[-1, k, :3] - a[120, k, :3])
        print(f"{names[k]:<10}  {('%.1f s' % (hit[0] * DT)) if len(hit) else 'never (%.0f deg in 12 s)' % yaw[-1]}, moved {moved:.2f} m, most {yaw.max():.0f} deg, ends {yaw[-1]:.0f}")

    def bend(t, b):
        b.want[:] = (np.array([1.0, 0.0, 0.0]) if t > 6 else ahead) * (np.array(cruise) * L)[:, None]
    a = run(bench(rows, scene["water"]), 16, bend)
    print("\na quarter turn at its cruise (it wants to go to its right): seconds to 80 degrees, the room it took (m, in lengths), the most its spine bent (radians)")
    for k in range(n):
        yaw = np.degrees(np.unwrap(a[:, k, 3]))
        hit = np.flatnonzero(yaw[360:] > 80)
        room = a[360:, k, 2].max() - a[360:, k, 2].min()
        print(f"{names[k]:<10}  {('%.1f s' % (hit[0] * DT)) if len(hit) else 'never (%.0f deg in 10 s)' % yaw[-1]}, room {room:.2f} m ({room / L[k]:.1f}), bend {np.abs(a[360:, k, 12]).max():.2f}, "
              f"most {yaw.max():.0f} deg, ends {yaw[-1]:.0f}")

    def rise(t, b):
        b.want[:] = 0.0
        b.want[:, 1] = np.where(t > 2, .5 * np.array(easy) * L, 0.0)
    a = run(bench(rows, scene["water"]), 10, rise)
    print("\nasked to rise at half its easy pace, staying level: what it rises at (lengths/s), how far it went forward")
    for k in range(n):
        print(f"{names[k]:<10}  asked {.5 * easy[k]:.2f} -> {(a[-1, k, 1] - a[300, k, 1]) / 5 / L[k]:.2f}, forward {a[300, k, 2] - a[-1, k, 2]:+.2f} m")

    b = bench(rows, scene["water"], swell=True)
    start = b.X.copy()

    def nothing(t, bb):
        bb.want[:] = 0.0
    wx = []
    a = run(b, 30, lambda t, bb: (nothing(t, bb), wx.append(bb.disp[:, 0].copy())))
    wx = np.array(wx)
    print("\nwanting nothing in the swell for 30 s: its travel to and fro (m), the water's own beside it, how far it ended from where it began, side fins' effort")
    for k in range(n):
        x = a[:, k, 0]
        wt = np.ptp(wx[:, k])
        print(f"{names[k]:<10}  travel {np.ptp(x - np.polyval(np.polyfit(np.arange(len(x)), x, 1), np.arange(len(x)))):.2f} (the water beside it: {wt:.2f}), "
              f"ended {np.linalg.norm(a[-1, k, :3] - start[k]):.2f} m off, effort {a[:, k, 17].mean():.2f}, sank or rose {a[-1, k, 1] - start[k, 1]:+.2f} m")

    def fright(t, bb):
        bb.want[:] = ahead * (np.where(t > 3, np.array([r["swim"]["burst_bl"] for r in rows]), 0.0) * L)[:, None]
        bb.urgent[:] = 1.0 if t > 3 else 0.0
    a = run(bench(rows, scene["water"]), 6, fright)
    print("\na fright from rest (it wants its fastest): lengths a second after 0.5 s, 1 s, 2 s; metres covered in the first second")
    for k in range(n):
        at = lambda s: a[int((3 + s) / DT) - 6:int((3 + s) / DT) + 6, k, 4].mean() / L[k]          # noqa: E731
        print(f"{names[k]:<10}  {at(.5):.2f}, {at(1):.2f}, {at(2):.2f} (asked {rows[k]['swim']['burst_bl']:.1f}); {np.linalg.norm(a[int(4 / DT), k, :3] - a[int(3 / DT), k, :3]):.2f} m")


if __name__ == "__main__":
    main()

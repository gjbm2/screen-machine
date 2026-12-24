"""Does an animal circle its own place once it is there (asked by fins.md, 24 Dec, 13:19)? Every hang made long; from 15 to 25 s after it came to rest: how far it strays, how far it turns.
python circles.py cast[:seed] ..."""
import sys
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np
import real
from aquarium.service.world import life as LF, solids as SO


def change(rows):
    for r in rows:
        for u in r["urges"].values():
            if u.get("do", "hang") == "hang" and "for_s" in u:
                u.update(for_s=[40, 40], stays=0)
        for k in list(r["urges"]):
            if k not in ("hang", "flee", "yields", "yield"):
                del r["urges"][k]


if "old" in sys.argv:                          # as it was before 24 Dec, 15:10: it goes back to its spot, always; and one fish followed, second by second
    def go(self, life, i, u, dt, now=LF.Hang.go):
        return life.t < life.mem[i]["until"] if "until" in life.mem[i] else now(self, life, i, u, dt)
    LF.Hang.go = go

for a in [q for q in sys.argv[1:] if ":" in q]:
    cast, seed = (a.split(":") + ["1"])[:2]
    w = real.World(cast, int(seed), change=change)
    l, b, came, track, out = w.life, w.b, {}, {}, []
    for k in range(60 * 90):
        w.step()
        if "old" in sys.argv and k % 60 == 0 and 50 < w.t < 71:
            i, f, X = 3, b.fwd[3], b.X[3]
            ends = [X + f * l.pivot[i] * w.L[i], X, X - f * .85 * (1 - l.pivot[i]) * w.L[i], l.spot[i]]
            print(f"    {w.t:4.0f} {l.on[i]} there {int(l.hang[i])} off {np.linalg.norm(X - l.spot[i]) / w.L[i]:.2f} L, nearest thing from snout, middle, tail, spot (L):", np.round(l.room_at(i, np.array(ends)) / w.L[i], 2), "wants", np.round(l.want[i] / w.L[i], 2), "goes", np.round(b.vel[i] / w.L[i], 2), "yaw", round(l.yaw(i), 1))
        for i in range(l.n):
            if l.on[i] != "hang" or "until" not in l.mem[i]:
                came.pop(i, None); track.pop(i, None); continue
            t = w.t - came.setdefault(i, w.t)
            if t > 15 and k % 6 == 0:
                track.setdefault(i, []).append([*b.X[i], l.yaw(i), l.hang[i], l.gap[i], l.senior[i], np.linalg.norm(l.want[i]), l.head[i], np.linalg.norm(b.X[i] - l.spot[i])])
            if t > 25 and i in track:
                T = np.array(track.pop(i)); came[i] = 1e9
                turn = np.abs(np.diff(np.unwrap(T[:, 3]))).sum()
                if np.linalg.norm(T[:, :3] - T[:, :3].mean(0), axis=1).max() > .2 * w.L[i]:
                    print(f"  t {w.t:.0f} fish {i}: net turn {np.unwrap(T[:, 3])[-1] - T[0, 3]:+.1f}, at its place {T[:, 4].mean():.2f} of the time, least gap {T[:, 5].min() / w.L[i]:.2f} L, a senior near {(T[:, 6] >= 0).mean():.2f},"
                          f" wants {T[:, 7].mean() / w.L[i]:.2f} L/s, heading asked moved {np.ptp(np.unwrap(T[:, 8])):.1f}, off its spot {(T[:, 9] / w.L[i]).min():.2f}..{(T[:, 9] / w.L[i]).max():.2f} L")
                out.append((np.linalg.norm(T[:, :3] - T[:, :3].mean(0), axis=1).max() / w.L[i], np.linalg.norm(np.diff(T[:, :3], axis=0), axis=1).sum() / w.L[i] / 10, turn, l.name[i]))
    o = np.array([q[:3] for q in out]) if out else np.zeros((1, 3))
    print(cast, seed, "hangs", len(out), "| stray more than .2 L:", int((o[:, 0] > .2).sum()), "| turn more than half round in 10 s:", int((o[:, 2] > np.pi).sum()),
          "| stray median, worst L:", np.round([np.median(o[:, 0]), o[:, 0].max()], 2), "| L/s median, worst:", np.round([np.median(o[:, 1]), o[:, 1].max()], 3), "| turned rad median, worst:", np.round([np.median(o[:, 2]), o[:, 2].max()], 2), flush=True)

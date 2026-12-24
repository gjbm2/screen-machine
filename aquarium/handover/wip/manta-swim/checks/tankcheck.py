"""The whole tank on one seed for some minutes, every animal: what leaves the tank, what the walls had to press, the nearest any two skins came,
how the mantas kept their levels and speeds, their sweeps past the windows, and what a step costs.
Usage: tankcheck.py seed minutes [propel] [event@second,...]     (propel as the scene's: shark,manta; "path" for none; default shark,manta)"""
import os, sys, time, json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank
seed, mins = int(sys.argv[1]), float(sys.argv[2])
propel = sys.argv[3] if len(sys.argv) > 3 else "shark,manta"
events = sorted((float(e.split("@")[1]), e.split("@")[0]) for e in (sys.argv[4].split(",") if len(sys.argv) > 4 else []))
if os.environ.get('GAINS'):
    from aquarium.tools import bigtank_manta_swim as MS_
    import json as J_; MS_._GAINS.update(J_.load(open(os.environ['GAINS'])))
w = bigtank.World(None, seed, propel=None if propel == "path" else propel, **({'scene': Path(os.environ['SCENE'])} if os.environ.get('SCENE') else {}))
A = w.animals; names = ["%s%d" % (s["name"], i) for i, s in enumerate(w.kind)]
ma = [i for i, s in enumerate(w.kind) if s["make"] == "manta"]
water = next((x for x in w.waters if hasattr(x, "wings")), None)
floor, top = w.tank["floor"], w.tank["surface"]
n = int(mins * 3600); cost = np.zeros(n)
ROCKS = np.array(w.tank.get('rocks', ()), float).reshape(-1, 6); rock = {}; stuck = np.zeros(len(ma)); head = np.zeros((n, len(ma))); leg = np.zeros((n, len(ma)), int)
near = {}; out = {i: [0, 0.0, 0.0] for i in range(len(A))}      # steps with a part out; furthest through the glass; furthest under the sand
slide = np.zeros((n, len(A))); phase = np.zeros((n, len(ma))); reach = np.full((n, len(ma)), -99.0)
log = np.zeros((n, len(ma), 8)); does = [[] for _ in ma]; press = np.zeros((n, len(ma)))
sweeps = []; cur = {}; wx = np.zeros((n, len(ma))); walled = np.zeros((n, len(ma)))
if os.environ.get('SIZE') == 'large':
    for a in A: a.room = (-16., 16., -19.)
for i in range(n):
    while events and i / 60 >= events[0][0]:
        w.event(events.pop(0)[1])
    c = time.process_time(); w.step(); cost[i] = time.process_time() - c
    slide[i] = [getattr(a, 'slide', 0.0) for a in A]
    for k, j in enumerate(ma):
        m = A[j]; walled[i, k] = getattr(m, 'walled', 0.0); wx[i, k] = m.pos[0]; phase[i, k] = m.phase
        log[i, k] = (m.speed, m.pos[1] - m.level, np.degrees(m.bank), np.degrees(m.pitch), m.held, m.do == "lap", abs(np.degrees(m.bank)) > 25, m.pos[2])
        if water: press[i, k] = water.press[k]
        stuck[k] += getattr(m, 'off', 0) > 0; head[i, k] = m.yaw; leg[i, k] = getattr(m, 'leg', 0) if m.do == 'sweep' else 0
        if not does[k] or does[k][-1][1] != m.do: does[k].append((i / 60, m.do))
        if m.do == "sweep":                                           # a sweep: at each window, the steepest bank while its middle was in front of it
            s = cur.setdefault(k, {"from": i / 60, "win": {}})
            belly = m.pos - m.A[:, 1] * .08 * m.bl
            for x0 in (-1.99, 1.99):                                  # the two TVs of the room
                if abs(m.pos[0] - x0) < .83:
                    b, d = abs(np.degrees(m.bank)), -belly[2]
                    best = s["win"].get(x0)
                    if best is None or (b > 50 and d < 1.0) > (best[0] > 50 and best[1] < 1.0) or ((b > 50 and d < 1.0) == (best[0] > 50 and best[1] < 1.0) and b - 40 * d > best[0] - 40 * best[1]):
                        s["win"][x0] = (b, d, m.pos[1])
        elif k in cur:
            sweeps.append((k, cur.pop(k)))
    if os.environ.get('TRACE') and i % 60 == 0:
        k = int(os.environ['TRACE']); m = A[ma[k]]; q = m.ahead.kept[id(m)] if m.ahead is not None else [0] * 7
        print("%3d %-5s at %+5.1f %+5.2f %+5.1f head %+4.0f u %.2f pitch %+3.0f bank %+4.0f w %+.2f slip %+.2f | mind %+.2f ahead %+.2f %+.2f near %.1f walled %.1f | asks turn %+.2f climb %+.2f roll %+.2f room %.2f off %.0f press %.0f" % (
            i / 60, m.do, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.speed, np.degrees(m.pitch), np.degrees(m.bank), m.w, m.slide, m.way, q[1], q[2], q[5], m.walled, m.want[0], m.want[2], m.want[3], m.want[5], m.off, press[i, k]), end=' ')
        g = water.motor; print('| held %.2f hz %.2f size %.2f lean %+.2f twist %+.2f pull %+.2f bend %+.2f lay %+.0f hand %+.2f push %+.2f sink %+.2f' % (m.held, g.S['hz'][k], g.S['size'][k], g.S['lean'][k], m.roll_trim, m.pitch_trim, g.S['bend'][k], np.degrees(g.S['banked'][k]), g.S['hand'][k], g.S['push'][k], water.swim.xi[k, 1]))
    if i % 6 == 0:
        hull = {}
        for a in range(len(A)):
            H = A[a].hull()[:, :3]; hull[a] = H
            if a in ma and len(ROCKS):
                d = H[:, None] - np.clip(H[:, None], ROCKS[None, :, ::2], ROCKS[None, :, 1::2]); d = np.sqrt((d ** 2).sum(-1)); q = np.unravel_index(d.argmin(), d.shape)
                if d[q] < rock.get(a, (9,))[0]: rock[a] = (float(d[q]), i / 60, int(q[1]))
            if a in ma: reach[i : i + 6, ma.index(a)] = H[:, 2].max()
            z, y = H[:, 2].max(), H[:, 1].min()
            if z > 0 or y < floor:
                out[a][0] += 1; out[a][1] = max(out[a][1], z); out[a][2] = max(out[a][2], floor - y)
        for a in range(len(A)):
            for b in range(a + 1, len(A)):
                if np.linalg.norm(A[a].pos - A[b].pos) > .6 * (A[a].span + A[b].span) + 1.0: continue
                d = cKDTree(hull[b]).query(hull[a])[0].min()
                if d < near.get((a, b), (9, 0))[0]: near[(a, b)] = (d, i / 60)
cost *= 1e3
print("seed %d, %s, %.0f min. A step of the whole world: median %.2f ms, 95%% %.2f, 99%% %.2f, worst %.2f (at %.0f s); over 10 ms: %d steps" % (seed, propel, mins, np.median(cost), np.percentile(cost, 95), np.percentile(cost, 99), cost.max(), cost.argmax() / 60, (cost > 10).sum()))
bad = {names[a]: v for a, v in out.items() if v[0]}
print("out of the tank (looked at every 6th step; steps, cm through the glass, cm under the sand):", {k: (v[0], round(100 * v[1], 1), round(100 * v[2], 1)) for k, v in bad.items()} or "nothing")
print("slip (sideways over 0.10 m/s, share of the time; most):", ", ".join("%s %.1f%% %.2f" % (names[j], 100 * (np.abs(slide[600:, j]) > .10).mean(), np.abs(slide[600:, j]).max()) for j in ma))
print("nearest skins:", ", ".join("%s-%s %.0f cm at %.0f s" % (names[a], names[b], 100 * d, t) for (a, b), (d, t) in sorted(near.items(), key=lambda kv: kv[1][0])[:8]) or "none within reach")
for k, j in enumerate(ma):
    L = log[600:, k]; lap = L[:, 5] > 0; P = press[600:, k]
    calm = lap & (L[:, 4] < .5) & (L[:, 6] == 0)
    print("manta %d (%.1f m): speed %.2f (%.2f to %.2f) | pitch %.0f to %.0f | off its level, lapping: %.2f m (beating level %.2f, gliding %.2f, banked over 25 deg %.2f; shares %.0f %.0f %.0f%%); in all %.2f | glides %.0f%% | nearest the glass its middle came %.2f m" % (
        k, A[j].span, L[:, 0].mean(), L[:, 0].min(), L[:, 0].max(), L[:, 3].min(), L[:, 3].max(), np.abs(L[lap, 1]).mean(), np.abs(L[calm, 1]).mean() if calm.any() else 0,
        np.abs(L[lap & (L[:, 4] >= .5), 1]).mean() if (lap & (L[:, 4] >= .5)).any() else 0, np.abs(L[lap & (L[:, 6] > 0), 1]).mean() if (lap & (L[:, 6] > 0)).any() else 0,
        100 * calm.mean(), 100 * (lap & (L[:, 4] >= .5)).mean(), 100 * (lap & (L[:, 6] > 0)).mean(), np.abs(L[:, 1]).mean(), 100 * (L[:, 4] > .5).mean(), -L[:, 7].max()))
    print("   walls: pressed at all in %.2f%% of steps, over 100 N in %.2f%%; hardest %.0f N at %.0f s | did: %s" % (100 * (P > 1).mean(), 100 * (P > 100).mean(), P.max(), (P.argmax() + 600) / 60,
          " ".join("%s@%.0f" % (d, t) for t, d in does[k][:30])))
X = np.stack([wx[:, k] for k in range(len(ma))], 1)
Z = log[:, :, 7]; seen = np.zeros(X.shape, bool)
for x0 in (-1.99, 1.99): seen |= np.abs(X - x0) < .83 * (1.5 - Z) / 1.5
def spell(v):
    e = np.flatnonzero(np.r_[True, ~np.asarray(v), True]); return (np.diff(e).max() - 1) / 60
for k, j in enumerate(ma):
    P, U = press[600:, k], log[600:, k, 0]; near_by = reach[:, k] > -1.0; e = np.diff(np.r_[False, near_by, False].astype(int)); a, b = np.flatnonzero(e == 1), np.flatnonzero(e == -1); long = [(x, y) for x, y in zip(a, b) if abs(wx[y - 1, k] - wx[x, k]) > 2.0]
    print("manta %d: pressed %.2f%% of steps, longest %.1f s, most %.0f N | slide p95 %.2f most %.2f | slower than .3 m/s for at most %.1f s | along the glass (some part within 1 m of it, for over 2 m): %d times, %.0f s in all, nearest skin %.2f m" % (k, 100 * (P > 1).mean(), spell(P > 1), P.max(),
          np.percentile(np.abs(slide[600:, j]), 95), np.abs(slide[600:, j]).max(), spell(U < .3), len(long), sum(y - x for x, y in long) / 60, -reach[:, k].max()))
if len(ma) > 1:
    g = (phase[600:, 0] - phase[600:, 1]) % 1; g = np.minimum(g, 1 - g); print("in step: within a tenth of a stroke of each other %.0f%% of the time (by chance 20%%), longest %.0f s" % (100 * (g < .1).mean(), spell(g < .1)))
either = seen.any(1); e = np.flatnonzero(np.r_[True, either, True]); close = seen & (Z > -3)
print("tank %s: a manta in a window %.0f%% of the time, longest gap %.0f s, close passes %.1f in ten minutes" % (A[ma[0]].room if hasattr(A[ma[0]], "room") else "", 100 * either.mean(), np.diff(e).max() / 60, (np.diff(close.astype(int), axis=0) == 1).sum() * 10 / mins))
sweeps += list(cur.items())
good = 0
for k, s in sweeps:
    ok = any(b > 50 and d < 1.0 for b, d, _ in s["win"].values()); good += ok
    print("   sweep by manta %d from %.0f s: %s%s" % (k, s["from"], "; ".join("window at %+.1f: bank %.0f, belly %.2f m off the glass, height %+.2f" % (x0, *v) for x0, v in sorted(s["win"].items())) or "passed no window", "   <- counts" if ok else ""))
print("sweeps: %d, of which %d passed a window banked over 50 degrees with the belly within 1 m" % (len(sweeps), good))
if stuck.any(): print("!! A MANTA HAD TO GET OFF A WALL:", " ".join("manta %d %.0f s" % (k, v / 60) for k, v in enumerate(stuck)))
for k in range(len(ma)):
    y = np.unwrap(head[:, k]); r = np.convolve(np.diff(y) * 60, np.ones(180) / 180, "same"); side = np.sign(r[np.abs(r) > .04])
    print("way of manta %d: changes of side %.1f, net rounds one way %.1f in ten minutes; near straight (under .04 rad/s) %.0f%%" % (k, (np.diff(side) != 0).sum() * 10 / mins, abs(y[-1] - y[0]) / 2 / np.pi * 10 / mins, 100 * (np.abs(r) < .04).mean()))
    e = np.diff(np.r_[0, (leg[:, k] > 0).astype(int), 0]); 
    for a, b in zip(np.flatnonzero(e == 1), np.flatnonzero(e == -1)):
        c = a + int(reach[a:b, k].argmax()); print("   sweep of manta %d at %.0f to %.0f s: %s; nearest skin %.2f m at %.0f s (x %+.1f, bank %+.0f); furthest over %.0f deg" % (k, a / 60, b / 60, "lay over" if (leg[a:b, k] > 0).any() else "let go", -reach[c, k], c / 60, wx[c, k], log[c, k, 2], np.abs(log[a:b, k, 2]).max()))
print("rocks: nearest skin", "; ".join("manta %d %.0f cm at %.0f s (rock %d)" % (ma.index(a), 100 * v[0], v[1], v[2]) for a, v in rock.items()) or "none", "| getting off a wall:", " ".join("%.0f s" % (v / 60) for v in stuck))
print("history:", str(w.history)[:500])

B_ = np.abs(log[600:, :, 2]); print("wall rule acting %.1f%% of the time; banked over 25 deg %.0f%%; resting %.0f%%" % (100 * (walled[600:] > .02).mean(), 100 * (B_ > 25).mean(), 100 * (log[600:, :, 4] > .5).mean()))

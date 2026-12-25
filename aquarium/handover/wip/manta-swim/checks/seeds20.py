"""The coordinator's proof: the whole tank for some minutes on each seed, mantas on their own wings, the events asked from the first minute on as parked/glass.py does.
A fault: a manta slower than .25 m/s, or a part of it within 5 cm of a wall for more than 5 s, or anything of any animal past the glass, or two skins touching where one is a
manta's. It stops at the first. Usage: seeds20.py minutes seed,seed,... [scene.json]   (propel: PROPEL, default shark,trevally,manta)"""
import os, sys, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
from aquarium.tools import bigtank_manta_swim as MS
mins, seeds = float(sys.argv[1]), [int(s) for s in sys.argv[2].split(",")]; bad = 0
for seed in seeds:
    w = B.World(None, seed, VIEWS, scene=Path(sys.argv[3]) if len(sys.argv) > 3 else B.SCENE, propel=os.environ.get("PROPEL", "shark,trevally,manta"))
    A = w.animals; names = [s["name"] + str(i) for i, s in enumerate(w.kind)]; ma = [i for i, s in enumerate(w.kind) if s["make"] == "manta"]
    ROCKS = np.array(w.tank.get("rocks", ()), float).reshape(-1, 6); rock = (9.0,)
    could = {}; ask = list(w.events); slow, at, least, glass, close, lean, walled, sweep, was, trail, fault = {i: 0.0 for i in ma}, {i: 0.0 for i in ma}, {i: 9.0 for i in ma}, {}, (9.0,), 0, 0, [], {}, {i: [] for i in ma}, None
    # what becomes of each wish: [manta, what, when told, how it ended, when; seconds of it within 6 m of the glass, along it there, and there with another in the way]
    wish, refused, stops = {i: None for i in ma}, {}, {}; fates = []; wc = w._way_clear
    def clear_(i, do, wc=wc):
        r = wc(i, do)
        if i in ma and not r: refused[do] = refused.get(do, 0) + 1
        return r
    w._way_clear = clear_
    for n in range(int(mins * 3600)):
        w.step()
        for i in ma:
            m = A[i]; q = wish[i]
            if q is None and m.plan: wish[i] = q = [i, m.plan[0][1], w.t, "", 0, 0, 0, 0]
            if q is None: continue
            if n % 6 == 0:
                s_, in_ = (1 if np.sin(m.yaw) >= 0 else -1), MS._inward(m.yaw); near6 = m.pos[2] > -6; al = near6 and abs(in_) < .6
                q[5] += near6 / 10; q[6] += al / 10; q[7] += (al and any(o is not m and o.pos[2] > -3.5 and -1.5 < s_ * (o.pos[0] - m.pos[0]) < 7.0 for o in A)) / 10
            if n % 6 == 0 and m.plan and near6 and q[1] in ("sweep", "climb"):      # what keeps it from beginning, there
                will = in_ + s_ * m.w * MS.UNDOES; left = (m.room[1] - m.pos[0]) if s_ > 0 else (m.pos[0] - m.room[0])
                for name, c in (("not along %.1f" % .6, abs(in_) >= .6), ("not yet 4.8 m", m.pos[2] <= -4.8), ("slow", m.speed <= .7 * m.base), ("nose", abs(m.pitch) >= .35), ("will head out", will <= -.05), ("will head in", will >= .30),
                                ("wing not near", -m.pos[2] >= MS.NEAR_GLASS + .5 * m.span), ("wall ahead", left <= 5), ("too low", m.pos[1] - m.low <= .4 * m.span + .3), ("somebody", any(o is not m and o.pos[2] > -3.5 and -1.5 < s_ * (o.pos[0] - m.pos[0]) < 7.0 for o in A))):
                    if al or name[:9] == "not along": stops[name] = stops.get(name, 0) + c / 10
            if not m.plan: q[3], q[4] = ("begun" if m.do == q[1] else "given up"), w.t; fates.append(q); wish[i] = None
        if n > 3600 and n % 60 == 0:
            if not os.environ.get('NATURAL'): w.next = {k: 1e9 for k in w.next}
            ask = [e for e in ask if not w.event(e)] if not os.environ.get('NATURAL') else []
        for i in ma:
            m = A[i]; lean += abs(m.bank) > np.radians(25); walled += getattr(m, "walled", 0) > .02
            if n % 6 == 0 and hasattr(m, "low"):
                s_, y_ = (1 if np.sin(m.yaw) >= 0 else -1), m.pos[1]; in_ = float(-np.cos(m.yaw)); near_ = -m.pos[2] < MS.NEAR_GLASS + .5 * m.span; along_ = abs(np.arcsin(np.clip(in_, -1, 1))) < .6
                for name, c in (("near", near_), ("along", near_ and along_), ("slow", near_ and along_ and m.speed <= .7 * m.base), ("low", near_ and along_ and y_ - m.low <= .4 * m.span + .3),
                                ("walled", near_ and along_ and getattr(m,"walled",0) > .02), ("urge", bool(m.plan))): could[name] = could.get(name, 0) + bool(c) / 10
            if m.do == "sweep" and was.get(i) != "sweep": sweep.append([i, round(w.t), 9.0])
            was[i] = m.do
        if n % 6: continue
        H = [a.hull()[:, :3] for a in A]
        for i, h in enumerate(H):
            z = float(h[:, 2].max())
            if z > glass.get(names[i], (-9,))[0]: glass[names[i]] = (round(z, 3), round(w.t, 1))
            if z > 0 and not fault: fault = "%s %.1f cm past the glass" % (names[i], 100 * z)
        for i in ma:
            m, h = A[i], H[i]; x0, x1, back = m.room; gap = min(-h[:, 2].max(), h[:, 2].min() - back, h[:, 0].min() - x0, x1 - h[:, 0].max())
            if m.do == "sweep" and sweep: sweep[-1][2] = min(sweep[-1][2], round(float(-h[:, 2].max()), 2)) if sweep[-1][0] == i else sweep[-1][2]
            slow[i] = slow[i] + .1 if m.speed < .25 else 0.0; at[i] = at[i] + .1 if gap < .05 else 0.0; least[i] = min(least[i], gap)
            if slow[i] > .05 and not fault: fault = "%s slower than .25 m/s" % names[i]
            if at[i] > 5 and not fault: fault = "%s at a wall for 5 s" % names[i]
            if len(ROCKS):
                d = h[:, None] - np.clip(h[:, None], ROCKS[None, :, ::2], ROCKS[None, :, 1::2]); d = np.sqrt((d ** 2).sum(-1)); q = np.unravel_index(d.argmin(), d.shape)
                if d[q] < rock[0]: rock = (round(float(d[q]), 3), names[i], m.do, "ledge %d" % q[1], round(w.t, 1))
            if n % 60 == 0: trail[i].append("%4d s %-6s at %+5.1f %+.1f %5.1f head %+4.0f u %.2f pitch %+3.0f bank %+3.0f gap %+.2f asks %+.2f %+.2f walled %.1f" % (w.t, m.do, *m.pos, np.degrees(np.arctan2(np.sin(m.yaw), np.cos(m.yaw))), m.speed, np.degrees(m.pitch), np.degrees(m.bank), gap, getattr(m,'want',(0,0,0))[0], getattr(m,'want',(0,0,0))[2], getattr(m,'walled',0)))
            for j in range(len(A)):
                if j != i and np.linalg.norm(A[j].pos - m.pos) < 4.5:
                    d = float(cKDTree(H[j]).query(h)[0].min())
                    if d < close[0]: close = (round(d, 3), names[i], m.do, names[j], A[j].do, round(w.t, 1))
        if close[0] < .01 and not fault: fault = "touching: %s" % (close,)
        if rock[0] < .005 and not fault: fault = "in a ledge: %s" % (rock,)
        if fault: break
    N = max(len(ma) * (n + 1), 1)
    print("seed %d, %.0f s: %s | nearest wall %s | past the glass at most %.3f | nearest skins %s | nearest ledge %s | wall rule %.1f %%, lean over 25 %.0f %% | sweeps (manta, s, m) %s | never begun %s" % (seed, w.t, "FAULT " + fault if fault else "clean", " ".join("%.2f" % least[i] for i in ma), max(v[0] for v in glass.values()), close, rock, 100 * walled / N, 100 * lean / N, sweep, ask), flush=True)
    print('  seconds (both mantas):', {k: round(v) for k, v in could.items()})
    print('  stops near the glass, seconds:', {k: round(v, 1) for k, v in stops.items()})
    print('  wishes: refused by the world %s |' % refused, ' | '.join('manta%d %s %.0f-%.0f s %s (within 6 m %.0f s, along %.0f, another there %.0f)' % (q[0], q[1], q[2], q[4], q[3], q[5], q[6], q[7]) for q in fates))
    if fault:
        bad = 1
        for i in ma: print(" ", names[i], "\n    " + "\n    ".join(trail[i][-22:]))
        break
sys.exit(bad)

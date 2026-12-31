"""look.py FOLDER MINUTES SEEDS key=value ... : form while cruising, test_bigtank.py's own school limits, touches and what each came of. FOLDER "live": the tree"""
import sys, time, numpy as np
from scipy.spatial import cKDTree
from collections import deque
from load import load, scene, VIEWS
folder, minutes, seeds, keys = sys.argv[1], float(sys.argv[2]), [int(x) for x in sys.argv[3].split(",")], sys.argv[4:]
load(folder)
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_jack as J
K_ = J.KINDS["bigeye"]; ST = np.linspace(0, 1, 25); HW = np.interp(ST, K_.at, K_.wide); HU = np.interp(ST, K_.at, K_.up); HD = np.interp(ST, K_.at, K_.down)
def skins(s, i, j):
    """water between two fish's skins, m: their own half width and height at 25 places along straight bodies (below 0: they are in each other)"""
    f = s.fwd(); side = np.stack([-f[:, 2], 0 * f[:, 0], f[:, 0]], 1); side /= np.linalg.norm(side, axis=1)[:, None]; up = np.cross(side, f)
    def at(k):
        L = s.len[k][:, None]
        return s.pos[k][:, None] + (s.fore[k][:, None] - ST[None] * L)[..., None] * f[k][:, None] + ((HU - HD)[None] / 2 * L)[..., None] * up[k][:, None]
    a, b = at(i), at(j); d = a[:, :, None] - b[:, None]; r = np.linalg.norm(d, axis=-1) + 1e-9
    def rad(k, ax): 
        w, h = (HW * s.len[k][:, None]), ((HU + HD) / 2 * s.len[k][:, None]); w, h = (w[:, :, None], h[:, :, None]) if ax else (w[:, None], h[:, None])
        return 1 / np.sqrt((np.einsum("nabc,nc->nab", d, side[k]) / r / np.maximum(w, 1e-3)) ** 2 + (np.einsum("nabc,nc->nab", d, up[k]) / r / np.maximum(h, 1e-3)) ** 2 + (np.einsum("nabc,nc->nab", d, f[k]) / r / np.maximum(w, 1e-2)) ** 2)
    return (r - rad(i, 1) - rad(j, 0)).min((1, 2))
med = lambda v: float(np.median(v)) if len(v) else float("nan")
def groups(D, link):
    n = len(D); lab = -np.ones(n, int); g = 0
    for i in range(n):
        if lab[i] < 0:
            q = [i]; lab[i] = g
            while q:
                x = q.pop()
                for y in np.nonzero((D[x] < link) & (lab < 0))[0]: lab[y] = g; q.append(y)
            g += 1
    return lab
P = scene(keys); print("##", folder, *keys, flush=True)
for seed in seeds:
    w = B.World(None, seed, VIEWS, scene=P); T = {}
    for _, s in w.schools: T[s.row["name"]] = dict(s=s, alone=[], spread=[], body=9., near=9., glass_=-9., low=9., high=-9., skin=(9.,'',0,-1), close=[], b3=0, bw=0, sk=0, s2=0, skp=0, looks=0, quiet=0., calm=0, half=0, form=[], ev=[], held={}, past=deque(maxlen=7), split=None, spells=[], glass=-9.)
    t0 = time.time(); trail = deque(maxlen=60)
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 4 == 0:
            for name, t in T.items():
                s = t["s"]; a, b = s.ends(); pts = np.concatenate([a, s.pos, b]); t["glass_"] = max(t["glass_"], pts[:, 2].max()); t["low"] = min(t["low"], pts[:, 1].min()); t["high"] = max(t["high"], pts[:, 1].max())
                for an, kind in zip(w.animals, w.kind):
                    near = np.linalg.norm(pts - an.pos, axis=1) < .7 * an.span + 1
                    if near.any():
                        d = cKDTree(an.hull()[:, :3]).query(pts[near])[0]; k = int(np.nonzero(near)[0][d.argmin()]); d = float(d.min())
                        if d < t["skin"][0]: t["skin"] = (round(d, 3), kind["name"] + " " + str(an.do), round(w.t, 1), k)
                        if d < .10 and (not t["close"] or w.t - t["close"][-1][1] > 1): t["close"].append([round(d, 3), round(w.t, 1), kind["name"], str(an.do), k % s.n, "nose mid tail".split()[k // s.n]])
        for name, t in T.items():
            s = t["s"]; q = ~s.pilot
            if n % 6 == 0:
                D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); np.fill_diagonal(D, 9e9); e = s.along(9); t["looks"] += 1; t["glass"] = max(t["glass"], e[..., 2].max())
                t["past"].append((s.pos.copy(), s.fwd().copy(), s.alarm.copy(), s.speed.copy(), s.turn.copy()))
                i, j = np.nonzero(np.triu(D < 1.4 * s.len.max()))
                if len(i):
                    d = np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min((1, 2)); t["near"] = min(t["near"], d.min()); t["b3"] += d.min() < .03; t["bw"] += d.min() < s.wide_m.mean(); q_ = skins(s, i, j); t["sk"] += q_.min() < 0; t["s2"] += q_.min() < -.015; t["skp"] += int((q_ < 0).sum())
                    for x in np.nonzero(d < .75 * s.wide_m.mean())[0]:
                        u, v = pr = (int(i[x]), int(j[x]))
                        if n - t["held"].get(pr, -999) > 60:
                            A = t["past"][0]; Z = t["past"][-1]; K = s._K; r = Z[0][v] - Z[0][u]; r = r / np.linalg.norm(r)
                            wall = max(max(1 - (Z[0][k, 0] - K[13]) / K[12], 1 - (K[14] - Z[0][k, 0]) / K[12], 1 - (Z[0][k, 2] - K[15]) / K[12], 1 - (K[16] - Z[0][k, 2]) / K[12]) for k in pr)
                            ang = lambda M: float(np.degrees(np.arccos(np.clip(M[1][u] @ M[1][v], -1, 1))))
                            t["ev"].append(dict(t=round(w.t, 1), pilot=bool(s.pilot[list(pr)].any()), alarm=round(float(max(A[2][[u, v]].max(), Z[2][[u, v]].max())), 1), wall=round(float(wall), 1), was=round(ang(A)), now=round(ang(Z)), ahead=round(float(abs(Z[1][u] @ r)), 1), up=round(float(abs(r[1])), 1),
                                                turn=[round(float(x), 1) for x in Z[4][[u, v]]], v=[round(float(x), 2) for x in Z[3][[u, v]]], apart=round(float(np.linalg.norm(A[0][u] - A[0][v])), 2), kin=int((D[u] < 1).sum())))
                        t["held"][pr] = n
            if n % 60 == 0:
                D = np.linalg.norm(s.pos[:, None] - s.pos[None], axis=-1); np.fill_diagonal(D, 9e9); t["spread"].append(np.linalg.norm(s.pos - s.pos.mean(0), axis=1).mean()); t["alone"].append(D.min(1)[q].max())
                i, j = np.nonzero(np.triu(D < .8))
                if len(i): e = s.along(5); t["body"] = min(t["body"], float(np.linalg.norm(e[i][:, :, None] - e[j][:, None], axis=-1).min()))
            if n % 30 == 0 and n > 900:
                t["quiet"] = t["quiet"] + .5 if (s.alarm[q] > .3).mean() < .05 else 0; t["half"] += 1
                p, f = s.pos[q], s.fwd()[q]; Dq = np.linalg.norm(p[:, None] - p[None], axis=-1); np.fill_diagonal(Dq, 9e9); lab = groups(Dq, 2.5 * s.len.mean()); big = lab == np.bincount(lab).argmax()
                if big.mean() < .8 and t["split"] is None: t["split"] = n
                if big.mean() > .9 and t["split"] is not None: t["spells"].append((n - t["split"]) / 60); t["split"] = None
                if t["quiet"] >= 4:
                    t["calm"] += 1; g = p[big]; m = f[big].mean(0); u = m * (1, 0, 1); u /= max(np.linalg.norm(u), 1e-9); v = np.array([u[2], 0, -u[0]]); span = lambda ax: float(np.ptp(np.percentile(g @ ax, [5, 95])))
                    j = Dq.argmin(1); gap = Dq.min(1) / s.len[q]
                    t["form"].append((np.linalg.norm(m), med(gap), np.percentile(gap, 25), np.percentile(gap, 75), big.mean(), span(u), span(v), span(np.array([0, 1., 0])), s.speed[q].mean(), np.mean(np.broadcast_to(s.amp, s.n)[q]), med(Dq[big][:, big].min(1) / s.len[q][big]) if big.sum() > 1 else np.nan))
    for name, t in T.items():
        s = t["s"]; F = np.array(t["form"] or [[np.nan] * 11]); a = np.array(t["alone"]); sp = t["spells"] + ([(n - t["split"]) / 60] if t["split"] is not None else []); m = np.nanmedian(F, 0)
        per = s.report()["stopped per fish-minute"]; tk = w.tank
        bad = [k for k, x in (("animal", t["skin"][0] <= .05), ("glass", t["glass_"] >= -.02), ("water", t["low"] <= tk["floor"] + .01 or t["high"] >= tk["surface"] - .01), ("stopped", per["outline"] >= .2 or max(per[q] for q in ("glass", "sand", "surface", "walls")) >= .05), ("alone", (a > 4).mean() >= .10 or a.max() >= 8), ("spread", max(t["spread"]) >= 6 or np.median(t["spread"]) <= 1), ("pair", t["body"] <= .03)) if x]
        print(f"seed {seed} {name}: TEST {'fails ' + ','.join(bad) if bad else 'ok'} (over 4 m {100*(a>4).mean():.1f}%, most {a.max():.1f}; spread {np.median(t['spread']):.1f} most {max(t['spread']):.1f}; pair {t['body']:.3f}; animal {t['skin'][0]} {t['skin'][1]} at {t['skin'][2]}, under 10 cm {len(t['close'])}x; {time.time()-t0:.0f} s) | SKINS meet {100*t['sk']/t['looks']:.2f}%, by over 1.5 cm {100*t['s2']/t['looks']:.2f}%, pairs {100*t['skp']/t['looks']:.2f} | touching {100*t['bw']/t['looks']:.2f}%, under 3 cm {100*t['b3']/t['looks']:.2f}%, nearest {t['near']:.3f} | calm {100*t['calm']/max(t['half'],1):.0f}%: polarisation {m[0]:.2f} (tenth under {np.nanpercentile(F[:,0],10):.2f}), nearest {m[1]:.2f} [{m[2]:.2f} {m[3]:.2f}] lengths, one body {100*np.nanmean(F[:,4]):.0f}%, {m[5]:.1f} x {m[6]:.1f} x {m[7]:.1f} m, {m[8]:.2f} m/s, amp {m[9]:.2f} | apart {len(sp)}x, longest {max(sp, default=0):.0f} s | {({k: v for k, v in s.report()['stopped per fish-minute'].items() if v})} glass {t['glass']:.2f}", flush=True)
        [print("     ", *(f"{k} {v}" for k, v in x.items())) for x in t["ev"][:30]]
        print("      CLOSE", t["close"][:14], flush=True)

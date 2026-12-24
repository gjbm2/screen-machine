"""Why does it not get its mouth there? What each try at a peck came to. python peck.py cast SECONDS [name]"""
import sys
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np, real
w = real.World(sys.argv[1], 1)
l, want = w.life, sys.argv[3] if len(sys.argv) > 3 else None
rows, best = [], {}
for k in range(int(float(sys.argv[2]) * 60)):
    w.step()
    for i in range(l.n):
        m = l.mem[i]
        if m.get("stage") == "tip" and l.pitch[i] == l.pitch[i] and l.face[i] == l.face[i] and (want is None or l.name[i] == want):
            P = l.places[l.does[i].u["at"]]
            at = P.at[m["k"]]
            g = np.linalg.norm(at - l.snout(i)) / l.L[i]
            q = (g, np.degrees(np.arcsin(l.fwd[i, 1])), np.degrees(l.pitch[i]), np.degrees((l.yaw(i) - l.face[i] + np.pi) % (2 * np.pi) - np.pi), np.linalg.norm(l.X[i] - l.spot[i]) / l.L[i], np.linalg.norm(l.want[i]) / l.L[i], np.linalg.norm(l.vel[i]) / l.L[i], l.t)
            key = (i, m["until"])
            if key not in best or g < best[key][0]:
                best[key] = q
for key, q in list(best.items())[:40]:
    print(key[0], l.name[key[0]], "closest %.3f L; nose %.0f of %.0f; heading off %.0f; place off %.3f L; want %.2f; speed %.2f; %.1f s before the end" % (*q[:7], key[1] - q[7]))
B = np.array([q[:7] for q in best.values()])
print(len(B), "tries; median closest, p25, p75", np.percentile(B[:, 0], [50, 25, 75]).round(3), "pecks", sum(v for (a, b), v in l.counts.items() if b == "peck"))

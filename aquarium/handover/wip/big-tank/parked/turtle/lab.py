"""Free-water trials of the reflex with a few numbers changed: lab.py name=value ... then what to run: rest, turn, table"""
import sys, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT = 1 / 60
def make(**rx):
    TS._K[3][8] = .45
    p, body, w, m = TS.alone()
    names = dict(hz0=0, slow=1, quick=2, burst=3, stride=4, steer=5, slip=6, lungs=7, ahead=9, ease=10, soft=11, soft_at=12, breath=14, hurry=15, start=16, damp=17)
    for k, v in rx.items():
        if k == 'trima': TS._K[3][8] = v
        else: m.rx[names[k]] = v
    return p, body, w, m
def run(m, w, secs, out=None, every=1):
    for k in range(int(secs / DT)):
        m.sense(w, [0], DT); m.act(DT); w.step(DT, push=m.push())
        if out is not None and k % every == 0:
            R = w.R[0]; v = w.xi[0, :3]; f = -R[:, 2]
            out.append((np.degrees(np.arcsin(np.clip(f[1], -1, 1))), float(v @ f), float(v @ R[:, 0]), np.degrees(w.xi[0, 4]), np.degrees(np.arcsin(np.clip(R[1, 0], -1, 1))), w.X[0].copy(), np.arctan2(f[0], -f[2]), float(np.hypot(v[0], v[2]))))
def rest(**rx):
    p, body, w, m = make(**rx)
    m.speed[:] = 0; m.hang[:] = True; run(m, w, 3)
    m.hang[:] = False; m.speed[:] = .36; o = []; run(m, w, 14, o)
    pit = np.array([x[0] for x in o]); u = np.array([x[1] for x in o]); t = np.arange(len(o)) * DT
    reach = t[np.argmax(u > .30)] if (u > .30).any() else np.nan
    return "from rest: nod %+.1f .. %+.1f deg in the first 9 s (first 4.5 s %+.1f .. %+.1f); .30 m/s after %.1f s; at 5 s %.2f, 9 s %.2f m/s; went %.2f m in 9 s" % (
        pit[:540].min(), pit[:540].max(), pit[:270].min(), pit[:270].max(), reach, u[300], u[540], np.linalg.norm(o[540][5] - o[0][5]))
def turn(ask=-35.0, **rx):
    p, body, w, m = make(**rx)
    run(m, w, 25)
    m.turn[:] = np.radians(ask); o = []; run(m, w, 20, o)
    a = np.array([[x[0], x[1], x[2], x[3], x[4], x[7]] for x in o]); late = a[600:]
    pos = np.array([x[5] for x in o]); yaw = np.unwrap([x[6] for x in o])
    # the path's own turning: the direction of travel over the ground
    d = np.diff(pos[600::30], axis=0); course = np.unwrap(np.arctan2(d[:, 0], -d[:, 2])); crate = np.degrees(np.polyfit(np.arange(len(course)) * .5, course, 1)[0])
    skid = np.degrees(np.arctan2(late[:, 2], np.maximum(late[:, 1], 1e-3)))
    t90 = np.argmax(np.abs(yaw - yaw[0]) > np.pi / 2) * DT
    return "turn asked %+.0f: heading %+.1f deg/s (first 5 s %+.1f), path %+.1f deg/s, speed along itself %.2f (over the ground %.2f), skid %+.0f deg (worst %+.0f), bank %+.0f deg, pitch %+.0f; 90 deg in %.1f s" % (
        ask, -late[:, 3].mean(), -a[:300, 3].mean(), -crate, late[:, 1].mean(), late[:, 5].mean(), skid.mean(), skid[np.argmax(np.abs(skid))], late[:, 4].mean(), late[:, 0].mean(), t90)
def turnstop(ask=-35.0, **rx):
    p, body, w, m = make(**rx)
    run(m, w, 25)
    m.turn[:] = np.radians(ask); o = []; run(m, w, 4, o)
    m.turn[:] = 0; run(m, w, 16, o)
    yaw = np.degrees(np.unwrap([x[6] for x in o])); yaw -= yaw[0]; u = np.array([x[1] for x in o]); bank = np.array([x[4] for x in o])
    end = yaw[-300:].mean(); rate = np.abs(np.gradient(yaw, DT)); calm = 4 + np.argmax([rate[k:k + 120].max() < 3 for k in range(240, len(rate) - 120)]) * DT
    return "turn asked %+.0f for 4 s then straight: turned %+.0f deg by the stop, %+.0f in the end (over by %+.0f), swings +-%.1f deg in the last 5 s, steady %.1f s after the stop; slowest %.2f m/s, back to .30 after %.1f s; bank %+.0f .. %+.0f" % (
        ask, yaw[240], end, end - yaw[240], (yaw[-300:].max() - yaw[-300:].min()) / 2, calm - 4, u[240:].min(), (240 + np.argmax(u[240:] > .30)) * DT - 4, bank.min(), bank.max())
def climb(ask=20.0, **rx):
    p, body, w, m = make(**rx)
    run(m, w, 25); m.climb[:] = np.radians(ask); o = []; run(m, w, 25, o)
    a = np.array([[x[0], x[1]] for x in o[600:]]); y = np.array([x[5][1] for x in o[600:]])
    return "climb asked %+.0f deg: nose %+.1f deg, rising %+.3f m/s, speed %.2f" % (ask, a[:, 0].mean(), (y[-1] - y[0]) / (len(y) * DT), a[:, 1].mean())
def cruise(**rx):
    p, body, w, m = make(**rx)
    run(m, w, 40); o = []; run(m, w, 30, o)
    a = np.array([[x[0], x[1]] for x in o])
    return "cruise: %.3f m/s (%.2f .. %.2f), pitch %+.1f .. %+.1f" % (a[:, 1].mean(), a[:, 1].min(), a[:, 1].max(), a[:, 0].min(), a[:, 0].max())
if __name__ == "__main__":
    for line in sys.stdin:
        line = line.strip()
        if not line or line[0] == "#": continue
        what, *kv = line.split()
        rx = {k: float(v) for k, v in (x.split("=") for x in kv)}
        print("%-42s %s" % (" ".join(kv) or "(as is)", globals()[what](**rx)), flush=True)

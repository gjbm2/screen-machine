"""One turtle and its water, no world: it is told to breathe (or rest, or pass the glass); what its head did at the surface. breath.py [name=value ...]"""
import sys, time, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT = 1 / 60
names = dict(hz0=0, slow=1, quick=2, burst=3, stride=4, steer=5, slip=6, lungs=7, ahead=9, ease=10, soft=11, soft_at=12, breath=14, soft_rate=15, hurry=16, start=17, damp=18)
def trial(do="breathe", secs=70, quiet=False, rise=None, hold=None, **rx):
    tank = {"floor": -1.665, "surface": 3.35}
    t = TS.SwimTurtle([0.0, .1, -5.0], np.radians(90), 1.0, 1, .1, tank["floor"], tank["surface"], seed=3)
    if rise is not None: t.RISE = rise
    if hold is not None: t.BREATH_S = hold
    wa = TS.Water([t], tank); m = wa.reflex
    for k, v in rx.items(): m.rx[names[k]] = v
    out, rows, last, c = [], [], None, time.perf_counter()
    for i in range(int(secs / DT)):
        if i == 300: t.tell(do)
        t.step(DT); wa.step(DT)
        top = TS._TALL.max() / 2 + TS._MIDDLE.max()
        rows.append((i * DT, t.do, t.stage, t.pos[1], t.nose - tank["surface"], np.degrees(t.pitch), t.speed, t.look[1], m.air[0], not t.gliding, float(wa.swim.xi[0, 1])))
        st = (t.do, t.stage, t.out)
        if st != last and not quiet:
            print("   %5.1f s %s %d out=%s y %.2f nose %+.3f pitch %+.0f speed %.2f" % (i * DT, t.do, t.stage, t.out, t.pos[1], t.nose - tank["surface"], np.degrees(t.pitch), t.speed)); last = st
    ms = (time.perf_counter() - c) / len(rows) * 1e3
    a = np.array([(r[0], r[4], r[5], r[3], r[6], r[10]) for r in rows])
    outs = a[:, 1] > .0
    if outs.any():
        k0 = np.argmax(outs); k1 = len(outs) - np.argmax(outs[::-1])
        seg = a[k0:k1]
        txt = "nostrils out %.1f s in all (first at %.1f s, last at %.1f s), highest %+.3f m; pitch while out %+.0f .. %+.0f deg; came up at %.2f m/s, pitch %+.0f; the back's highest %.2f m under the surface" % (
            outs.sum() * DT, a[k0, 0], a[k1 - 1, 0], a[:, 1].max(), seg[:, 2].min(), seg[:, 2].max(), a[max(k0 - 30, 0), 4], a[k0, 2], tank["surface"] - (a[:, 3].max() + .21))
    else:
        txt = "nostrils never out: nearest %+.3f m" % a[:, 1].max()
    return txt + "; %.3f ms a step for the turtle and its water" % ms, rows
if __name__ == "__main__":
    for line in sys.stdin:
        line = line.strip()
        if not line or line[0] == "#": continue
        kv = line.split(); q = "quiet" in kv; kv = [x for x in kv if x != "quiet"]
        txt, rows = trial(quiet=q, **{k: float(v) for k, v in (x.split("=") for x in kv)})
        print("%-34s %s" % (" ".join(kv) or "(as is)", txt), flush=True)
        if not q:
            for r in rows[::30]:
                if r[1] == "breathe": print("     %5.1f s stage %d y %.2f nose %+.3f pitch %+5.1f speed %.2f look up %+.2f air %+.2f beating %d rise %+.2f" % (r[0], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10]))

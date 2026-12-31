"""The whole tank from the scratch scene (propel shark,turtle), four minutes: who left the tank, the nearest two skins came, what the turtle did, what a step cost."""
import sys, time, json, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
SC = Path("/tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json")
VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
secs, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 240, int(sys.argv[2]) if len(sys.argv) > 2 else 5
ASTEST = "astest" in sys.argv                      # as test_bigtank's fixture runs it: a minute by itself, then every event asked for once
w = B.World(None, seed, VIEWS, scene=B.SCENE if "live" in sys.argv else SC)
events = list(B.EVENTS)
tank = w.tank; floor, surface = tank["floor"], tank["surface"]
print("propel:", tank.get("propel"), "| waters:", [type(x).__name__ + "/" + type(x).__module__.split(".")[-1] for x in w.waters], "| animals:", [(s["name"], type(a).__name__) for a, s in zip(w.animals, w.kind)], flush=True)
t = [a for a in w.animals if getattr(a, "kind", "") == "turtle"][0]
asks = ["turtle_glass", "turtle_rest", "turtle_breathe"]; who_out = {}
out = {"glass": 0, "sand": 0, "air": 0}; touch = (9.0, None); cost = []; did = {}; last = None; nose_out = 0; down = 0; nearz = -9; turtle_touch = (9.0, None); log = []
for n in range(int(secs * 60)):
    if ASTEST:
        if n > 3600 and n % 60 == 0:
            w.next = {k: 1e9 for k in w.next}
            events = [e for e in events if not w.event(e)]
            if not [e for e in events if not e.startswith("grouper")] and not any(a.busy() for a in w.animals):
                print("  every event asked and done by %.0f s; never begun: %s" % (n / 60, events)); break
    elif n % 60 == 0 and n > 1800 and asks and not t.busy():
        if w.event(asks[0]): print("  %5.0f s asked %s" % (n / 60, asks.pop(0)), flush=True)
    c = time.perf_counter(); w.step(); cost.append(time.perf_counter() - c)
    assert all(np.isfinite(a.pos).all() for a in w.animals)
    st = (t.do, t.stage)
    if st != last:
        if last is None or st[0] != last[0]: did[t.do] = did.get(t.do, 0) + 1
        log.append("  %6.1f s turtle %s %d at (%.2f, %.2f, %.2f) speed %.2f" % (w.t, *st, *t.pos, t.speed)); last = st
    nose_out += getattr(t, "nose", -9) > surface; down += bool(t.down)
    if t.do == "glass": nearz = max(nearz, t.pos[2])
    if n % 15 == 0:
        hulls = [a.hull()[:, :3] for a in w.animals]
        for a, s, h in zip(w.animals, w.kind, hulls):
            out["glass"] += h[:, 2].max() > -.02
            if h[:, 1].min() < floor - .01:
                out["sand"] += 1; k = int(h[:, 1].argmin()); key = "SAND " + s["name"] + " " + getattr(a, "do", "")
                if key not in who_out or who_out[key][1] > float(h[k, 1] - floor): who_out[key] = (round(w.t, 1), round(float(h[k, 1] - floor), 3), "outline point %d of %d, in its own axes %s; pitch %+.1f bank %+.1f deg" % (k, len(h), np.round((h[k] - a.pos) @ a.A, 3), np.degrees(getattr(a, "pitch", 0)), np.degrees(getattr(a, "bank", 0))))
            if not (a is t and t.do == "breathe") and h[:, 1].max() > surface + .01:
                out["air"] += 1; who_out[s["name"] + " " + getattr(a, "do", "")] = (round(w.t, 1), round(float(h[:, 1].max() - surface), 3))
        for i in range(len(hulls)):
            for j in range(i + 1, len(hulls)):
                if np.linalg.norm(w.animals[i].pos - w.animals[j].pos) < 4.5:
                    d = cKDTree(hulls[i]).query(hulls[j])[0].min()
                    if d < touch[0]: touch = (d, (w.kind[i]["name"], w.kind[j]["name"], round(w.t, 1)))
                    if (w.animals[i] is t or w.animals[j] is t) and d < turtle_touch[0]: turtle_touch = (d, (w.kind[i]["name"], w.kind[j]["name"], round(w.t, 1)))
print("\n".join(log[-40:]))
cost = np.array(cost) * 1e3
print("%d s, seed %d: outlines checked 4 times a second: past the glass %d, into the sand %d, out of the water %d (the turtle's breath apart)" % (secs, seed, out["glass"], out["sand"], out["air"]))
print("out of the water:", who_out)
print("nearest two skins: %.3f m %s; nearest to the turtle: %.3f m %s" % (*touch, *turtle_touch))
print("turtle: began %s; nostrils out %.1f s; on the sand %.1f s; nearest the glass on its pass z %.2f; ends %s %d at y %.2f" % (did, nose_out / 60, down / 60, nearz, t.do, t.stage, t.pos[1]))
print("a world step: median %.2f ms, 99th centile %.2f ms, worst %.2f ms (on a shared, niced core)" % (np.median(cost), np.percentile(cost, 99), cost.max()))

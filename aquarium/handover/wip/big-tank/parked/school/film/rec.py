"""rec.py OUT.pkl SEED UPTO key=value...: runs the tank, finds the 20 s with the trevally 2 to 5 m from the glass in the left TV and the 10 s for the view from above, and keeps every pose of them."""
import sys, os, pickle, importlib.util, numpy as np
R3 = "/tmp/claude-1000/s/509632751876/scratchpad/school/r4"; sys.path.insert(0, R3); import mk
if not os.environ.get("TREE"):
    spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", R3 + "/new/bigtank_school.py"); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    import aquarium.service.world as pkg; pkg.bigtank_school = mod
    import aquarium.tools as tk; sp = importlib.util.spec_from_file_location('aquarium.tools.bigtank_jack_swim', R3 + '/new/bigtank_jack_swim.py'); js = importlib.util.module_from_spec(sp); sys.modules[sp.name] = js; sp.loader.exec_module(js); tk.bigtank_jack_swim = js
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_film as FM, bigtank_tank as T
out, seed, upto = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
panes, floor = T.panes(); pane = panes["south-screen"]; eye, mid, width = pane["eye"], pane["mid"], pane["width"]
def inview(pos, half, margin=1.0):
    k = eye[2] / (eye[2] - pos[:, 2]); x, y = eye[0] + (pos[:, 0] - eye[0]) * k, eye[1] + (pos[:, 1] - eye[1]) * k
    return (np.abs(x - mid[0]) < width / 2 + margin * half * k) & (np.abs(y - mid[1]) < width * FM.H / FM.W / 2 + margin * half * k)
path = mk.scene(sys.argv[4:])
def fresh():
    w = B.World(None, seed, FM.views(panes), scene=path); return w, w.schools[0][1]
w, s = fresh(); score = []; close = []
while w.t < upto:
    w.step()
    if w.tick % 60 == 0:
        v = inview(s.pos, s.len, .4); d = -s.pos[:, 2]
        score.append(int((v & (d > 1.5) & (d < 5)).sum()) + .2 * int((v & (d >= 5)).sum())); close.append(np.linalg.norm(s.pos - np.median(s.pos, 0), axis=1).mean())
c = np.convolve(np.minimum(score, 14), np.ones(20), "valid"); c[:4] = 0; first = int(np.argmax(c)) + 1
print("trevally 1.5 to 5 m off in the left TV, each second:", [round(x) for x in score], "\nfilming", first, "to", first + 20, "s", flush=True)
w, s = fresh(); mesh = {}; F = []; top = []
for i in range(int((first + 20) * FM.FPS) + 1):
    while w.t < i / FM.FPS: w.step()
    if i < first * FM.FPS: continue
    fr = dict(t=i / FM.FPS, animals=[], pos=s.pos.astype("f4"), R=(s.body.swim.R if s.body else np.stack([s.axes(n) for n in range(s.n)])).astype("f4"), phase=s.phase.copy(), amp=np.array(s.amp, float) * np.ones(s.n), bend=s.bend.copy(),
              yaw=s.yaw.copy(), alarm=s.alarm.copy(), hurry=s.hurry.copy(), speed=s.speed.copy())
    for a, k in zip(w.animals, w.kind):
        if a.kind not in mesh: mesh[a.kind] = (k["make"], FM.skin_for(k["make"], a.kind))
        if inview(a.pos[None], a.span)[0] or True:
            fr["animals"].append((a.kind, k["make"], a.body(mesh[a.kind][1].mesh["points"]).astype("f4"), a.A.copy(), a.pos.copy()))
    if len(w.schools) > 1: o = w.schools[1][1]; fr["small"] = (o.pos.astype("f4"), o.fwd().astype("f4"), o.len)
    F.append(fr)
pickle.dump(dict(frames=F, variant=s.variant, len=s.len, row=s.row, fps=FM.FPS, pane=pane, floor=floor), open(out, "wb"), protocol=4)
print("kept", len(F), "frames", os.path.getsize(out) // 2**20, "MB")

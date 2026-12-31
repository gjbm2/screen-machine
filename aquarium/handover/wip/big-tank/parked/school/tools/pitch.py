"""pitch.py MINUTES SEED key=value...: a trevally on its own body is pitched over 20 degrees: who, when, and what it was asked."""
import sys, os, importlib.util, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); import mk
if not os.environ.get("TREE"):
    spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", here + "/new/bigtank_school.py"); mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    import aquarium.service.world as pkg; pkg.bigtank_school = mod
jp = os.environ.get("JACK")
if jp:
    spec = importlib.util.spec_from_file_location("aquarium.tools.bigtank_jack_swim", jp); jm = importlib.util.module_from_spec(spec); sys.modules[spec.name] = jm; spec.loader.exec_module(jm)
    import aquarium.tools as tp; tp.bigtank_jack_swim = jm
from aquarium.service.world import bigtank as B
for seed in [int(x) for x in sys.argv[2].split(",")]:
    w = B.World(None, seed, None, scene=mk.scene(sys.argv[3:])); s = w.schools[0][1]; b = s.body; m, sw, sp = b.motor, b.swim, b.spine
    R = []; ev = []; held = np.zeros(s.n, int)
    y0, y1 = s._L[4], s._L[5]
    for n in range(int(float(sys.argv[1]) * 3600)):
        w.step()
        if n < 180: continue
        true = s.att[1]
        X = sw.xi[:, :] if False else None
        v = (sw.X - was) * 60 if n > 180 else np.zeros((s.n, 3)); was = sw.X.copy()
        path = np.arctan2(v[:, 1], np.hypot(v[:, 0], v[:, 2]))
        right = sw.R[:, :, 0]; slip = np.abs((v * right).sum(1))
        if n % 3 == 0:
            R.append(np.stack([np.degrees(true), np.degrees(path), np.linalg.norm(v, axis=1), s.alarm, s.hurry, s.pilot.astype(float), np.degrees(m.roll), np.degrees(m.climb), sp.bend, sp.amp, s.pos[:, 1], slip, np.degrees(s.pitch), np.abs(b.turn), s.want_speed], 1))
        hot = np.abs(np.degrees(true)) > 30
        for i in np.nonzero(hot & (held == 0))[0]:
            if len(ev) < 14: ev.append(f"    {w.t:6.1f} s fish {i:2d}{' pilot' if s.pilot[i] else ''}: pitch {np.degrees(true[i]):+.0f}, going {np.degrees(path[i]):+.0f}, asked {np.degrees(m.climb[i]):+.0f}, roll {np.degrees(m.roll[i]):+.0f}, bend {sp.bend[i]:+.2f}, speed {np.linalg.norm(v[i]):.2f}, alarm {s.alarm[i]:.1f}, flick {s.hurry[i]:.1f}, turn asked {b.turn[i]:+.1f}, height {s.pos[i,1]:.1f} of {y0:.1f}..{y1:.1f}, lean {sp.lean[i]:+.2f} arch {sp.arch[i]:+.2f}")
        held = np.where(hot, 60, np.maximum(held - 1, 0))
    R = np.array(R); steps, fish, _ = R.shape; r = R.reshape(-1, R.shape[2]); hot = np.abs(r[:, 0]) > 20
    print(f"seed {seed} {' '.join(sys.argv[3:])}: over 20 deg {100*hot.mean():.2f}% of fish-time (over 30: {100*(np.abs(r[:,0])>30).mean():.2f}%, most {np.abs(r[:,0]).max():.0f}); going steeper than 20 itself: {100*(np.abs(r[:,1])>20).mean():.2f}%; rolled over 25: {100*(np.abs(r[:,6])>25).mean():.2f}%", flush=True)
    f = lambda name, c: print(f"    {name:34s} {100*c.mean():5.1f}% of all time, {100*(c&hot).sum()/max(hot.sum(),1):5.1f}% of the pitched time; pitched {100*(hot&c).sum()/max(c.sum(),1):.1f}% of it")
    f("startled (alarm > .3)", r[:, 3] > .3); f("flicking", r[:, 4] > .2); f("a pilot", r[:, 5] > 0); f("slow (< .3 m/s)", r[:, 2] < .3); f("rolled over 25", np.abs(r[:, 6]) > 25)
    f("bent over 0.8", np.abs(r[:, 8]) > .8); f("turn asked over 1 a second", r[:, 13] > 1); f("calm, hardly bent, not rolled", (r[:, 3] < .1) & (np.abs(r[:, 8]) < .5) & (np.abs(r[:, 6]) < 15)); f("within .6 m of the surface or sand", (r[:, 10] > y1 - .6) | (r[:, 10] < y0 + .6)); f("gliding", r[:, 9] < .5)
    q = hot; print(f"    while pitched, middle values: pitch {np.median(np.abs(r[q,0])):.0f}, path {np.median(np.abs(r[q,1])):.0f}, asked {np.median(np.abs(r[q,7])):.0f}, roll {np.median(np.abs(r[q,6])):.0f}, bend {np.median(np.abs(r[q,8])):.2f}, speed {np.median(r[q,2]):.2f}; nose off its path {np.median(np.abs(r[q,0]-r[q,1])):.0f}")
    sp_ = (r[:, 9] > .5) & (r[:, 2] < .15); g = lambda c: f"{100*(c & sp_).sum()/max(sp_.sum(),1):.0f}%"
    print(f"    on the spot: pilots {g(r[:,5]>0)}, startled {g(r[:,3]>.3)}, flicking {g(r[:,4]>.2)}, bent over .8 {g(np.abs(r[:,8])>.8)}, calm and straight {g((r[:,3]<.1)&(np.abs(r[:,8])<.5))}; fish {np.unique(np.tile(np.arange(fish),steps)[sp_], return_counts=True)}, seconds {np.unique((np.repeat(np.arange(steps),fish)[sp_]*3/60+3).round(0))[:20]}; wished speed {np.median(r[sp_,14]) if sp_.any() else 0:.2f}")
    c = r[:, 3] < .1; print(f"    skid: speed across its own body over 5 cm/s {100*(r[:,11]>.05).mean():.0f}% (calm {100*(r[c,11]>.05).mean():.0f}%, calm and hardly bent {100*(r[c&(np.abs(r[:,8])<.3),11]>.05).mean():.0f}%); middle {np.median(r[:,11]):.3f}; on the spot (tail going, under .15 m/s) {100*((r[:,9]>.5)&(r[:,2]<.15)).mean():.2f}%")
    print("\n".join(ev), flush=True)

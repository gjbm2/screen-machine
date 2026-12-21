"""Burn the fire down fast and watch the pile: does anything hang, where do logs end up, when do new ones go on."""
import argparse, json, sys, time, os, logging
logging.basicConfig(level=logging.INFO, format="   %(message)s")
import numpy as np
from PIL import Image
ap = argparse.ArgumentParser()
ap.add_argument("--size", default="1280x720"); ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--secs", type=float, default=120); ap.add_argument("--every", type=float, default=10)
ap.add_argument("--t", default=""); ap.add_argument("--preset", default='{"burn_speed": 120}')
ap.add_argument("--out", default="/tmp/log_fire_dev/out/pb")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from stream_service.gpu import RenderContext
import importlib.util as _u
_sp = _u.spec_from_file_location("log_fire_copy", os.environ["LF_SRC"]); lf = _u.module_from_spec(_sp)
sys.modules["log_fire_copy"] = lf; _sp.loader.exec_module(lf)
w, h = (int(v) for v in a.size.split("x"))
ctx = RenderContext(0, w, h, a.fps, prealloc_buffers=0)
cp = ctx.cp
with ctx.device, ctx.stream:
    q0 = time.perf_counter()
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate(json.loads(a.preset)))
    print("setup %.2f s; pile top %.3f, gaps mm %s" % (time.perf_counter() - q0, s.pile.top(), np.round(s.pile.gaps()[s.pile.alive] * 1000, 2)))
    out = ctx.new_frame(); dt = 1.0 / a.fps
    T = {"pile": [], "retrace": [], "tick": [], "asleep": []}
    def timed(obj, name, key):
        f = getattr(obj, name)
        def g(*aa, **kk):
            q = time.perf_counter(); r = f(*aa, **kk); T[key].append(time.perf_counter() - q); return r
        setattr(obj, name, g)
    timed(s.pile, "step", "pile"); timed(s, "_retrace_step", "retrace"); timed(s, "_fuel_tick", "tick")
    stills = sorted(float(x) for x in a.t.split(",") if x)
    n = int(a.secs * a.fps) + 1; ev = max(int(a.every * a.fps), 1)
    awake = 0; hang = 0.0; sunk = 0.0; lag = 0.0; why = ""; pt = []; worst_out = 0.0
    for i in range(n):
        t = i * dt
        want = any(abs(t - st) < dt / 2 for st in stills)
        aw = s.pile.awake
        q1 = time.perf_counter()
        if want or i == 0:
            s.render(t, dt if i else 0.0, out)
            if want: Image.fromarray(cp.asnumpy(out)[..., :3]).save(f"{a.out}/still_{t:g}.png")
        else:
            p = s.step_params(dt); s._advance(p, dt, draw=False)
        if aw: pt.append(time.perf_counter() - q1)
        elif i: T['asleep'].append(time.perf_counter() - q1)
        awake += aw
        P = s.pile
        if P.alive.any():
            g = P.gaps()[P.alive & ~P.held]
            if g.size and not P.awake: hang = max(hang, float(g.max())); sunk = min(sunk, float(g.min()))
            e = P._ends()[P.alive]
            worst_out = max(worst_out, float(np.abs(e[..., 0]).max()), float(e[..., 2].max()))
        if s.why_add != why:
            why = s.why_add; print(f"   t{t:6.1f} fuel {s.fuel_t / 60:6.1f} min: a log goes on ({why})")
        if i % ev == 0:
            G = s.tgt; live = G[:, 7] > 0
            print(f"t{t:6.1f} fuel {s.fuel_t / 60:6.1f} min  logs {int(live.sum())}  wood {getattr(s, 'wood_left', 0):.2f}  flames {s.flame_level:.2f} (gas {s.flame_now * 1e3:.2f})  top {P.top():.3f}"
                  f"  r mm {np.round(G[live, 7] * 1000).astype(int).tolist()}  at rest: hang {hang * 1000:.2f} sunk {sunk * 1000:.2f} mm  awake {awake}/{i + 1}  furthest out {worst_out:.2f} m", flush=True)
    print("frames with the pile awake %d of %d; an awake frame's advance: mean %.2f ms p95 %.2f" % (awake, n, 1000 * np.mean(pt) if pt else 0, 1000 * np.percentile(pt, 95) if pt else 0))
    for k, v in T.items():
        v = np.array(v) * 1000
        if v.size: print("  %-8s n %5d  mean %.2f  p95 %.2f  max %.2f ms" % (k, v.size, v.mean(), np.percentile(v, 95), v.max()))

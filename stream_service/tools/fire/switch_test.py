"""Change the style on a running scene, put a log on in each, and burn each fast for a while; stills at the end."""
import sys, os, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from PIL import Image
from stream_service.gpu import RenderContext
import importlib.util as _u
_sp = _u.spec_from_file_location("log_fire_copy", os.environ["LF_SRC"]); lf = _u.module_from_spec(_sp)
sys.modules["log_fire_copy"] = lf; _sp.loader.exec_module(lf)
if os.environ.get("DOG_TOP"): lf.FIREPLACES["great_hall"]["dogs"]["top"] = float(os.environ["DOG_TOP"])
if os.environ.get("LF_PATCH"): exec(os.environ["LF_PATCH"])
out_dir = sys.argv[1]; os.makedirs(out_dir, exist_ok=True)
styles = sys.argv[2].split(",")
burn = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
frames = int(sys.argv[4]) if len(sys.argv) > 4 else 60
ctx = RenderContext(0, 1280, 720, 30, prealloc_buffers=0); cp = ctx.cp
with ctx.device, ctx.stream:
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate({"style": styles[0]}))
    out = ctx.new_frame(); dt = 1 / 30; t = 0.0
    for name in styles:
        base = {"style": name, "burn_speed": burn or 1.0}
        t0 = time.time()
        s.update(lf.LogFire.validate(base))
        for i in range(frames):
            if i == 10: s.update(lf.LogFire.validate({**base, "add_log": True}))
            if i == 30: s.update(lf.LogFire.validate({**base, "add_log": False}))
            s.render(t, dt, out); t += dt
        ctx.stream.synchronize()
        G = s.pile.poses(); live = G[:, 7] > 0
        print(f"{name}: ok, style now {s.fp['name']}, {int(live.sum())} logs, top {s.pile.top():.3f}, gaps mm {np.round(1000 * s.pile.gaps()[live], 1)}, "
              f"awake {s.pile.awake}, fuel_t {s.fuel_t:.0f} s, flame level {s.flame_level:.2f}, wood left {getattr(s, 'wood_left', 1):.2f}, {time.time() - t0:.1f} s wall")
        Image.fromarray(cp.asnumpy(out)[..., :3]).save(f"{out_dir}/{name}.png")

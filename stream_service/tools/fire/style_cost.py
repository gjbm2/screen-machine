"""Per style: how often the pile is awake, the live trace draws and the background trace runs, over 40 s."""
import sys, os, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from stream_service.gpu import RenderContext
import importlib.util as _u
_sp = _u.spec_from_file_location("log_fire_copy", os.environ["LF_SRC"]); lf = _u.module_from_spec(_sp)
sys.modules["log_fire_copy"] = lf; _sp.loader.exec_module(lf)
ctx = RenderContext(0, 1280, 720, 60, prealloc_buffers=0); cp = ctx.cp
for name in sys.argv[1:]:
    with ctx.device, ctx.stream:
        s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate({"style": name}))
        out = ctx.new_frame(); dt = 1 / 60
        c = {"awake": 0, "live": 0, "rt": 0}; lt = s._live_trace
        def lt2():
            r = lt(); c["live"] += bool(r); return r
        s._live_trace = lt2
        N = 2400; far = []
        for i in range(N):
            s.render(i * dt, dt, out)
            c["awake"] += bool(s.pile.awake); c["rt"] += s.rt is not None
            if i % 300 == 299:
                d = np.abs(s.tgt[:, :3] - s.cur[:, :3]).max()
                far.append(round(float(d) * 1000, 2))
        ctx.stream.synchronize(); t0 = time.perf_counter()
        for i in range(240): s.render((N + i) * dt, dt, out)
        ctx.stream.synchronize(); ms = (time.perf_counter() - t0) / 240 * 1000
        print(f"{name:11s} of {N} frames: pile awake {c['awake']}, live trace drew {c['live']}, background trace running {c['rt']}; pose off shown (mm) {far}; {ms:.2f} ms/frame at 720p (shared GPU)")
        s.close()

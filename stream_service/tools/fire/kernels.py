"""Per-kernel GPU time of one log_fire frame at 4K60 (each launch synchronised)."""
import sys, os, time, json, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from stream_service.gpu import RenderContext
import importlib.util as u
sp = u.spec_from_file_location("log_fire_copy", os.environ["LF_SRC"]); lf = u.module_from_spec(sp)
sys.modules["log_fire_copy"] = lf; sp.loader.exec_module(lf)
ctx = RenderContext(0, 3840, 2160, 60, prealloc_buffers=0)
cp = ctx.cp
acc = collections.defaultdict(float); cnt = collections.Counter(); on = [False]
with ctx.device, ctx.stream:
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate({}))
    out = ctx.new_frame()
    for i in range(240): s.render(i / 60, 1 / 60, out)
    def wrap(n, kern):
        def timed(*args, **kw):
            ctx.stream.synchronize(); t0 = time.perf_counter()
            kern(*args, **kw)
            ctx.stream.synchronize(); acc[n] += time.perf_counter() - t0; cnt[n] += 1
        return timed
    for n in list(s.k): s.k[n] = wrap(n, s.k[n])
    N = 120
    ctx.stream.synchronize(); t0 = time.perf_counter()
    for i in range(N): s.render(4 + i / 60, 1 / 60, out)
    ctx.stream.synchronize(); tot = (time.perf_counter() - t0) / N * 1000
    for n in list(s.k): s.k[n] = s.k[n].__closure__[2].cell_contents if False else s.k[n]
print("NL", lf.NL, "total ms/frame (synchronised)", round(tot, 2), "in kernels", round(sum(acc.values()) / N * 1000, 2))
for n, v in sorted(acc.items(), key=lambda kv: -kv[1]):
    print(f"  {n:12s} {v / N * 1000:6.2f} ms/frame  x{cnt[n] / N:.1f}")

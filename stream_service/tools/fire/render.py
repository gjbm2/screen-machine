"""Dev renders of log_fire: big stills, a strip of consecutive frames, the raw fields, a video, a bench."""
import argparse, json, os, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--fps", type=int, default=60)
ap.add_argument("--t", default="2,4,6,8")           # stills at these times
ap.add_argument("--strip", type=float, default=0)    # a strip of 6 consecutive frames starting here
ap.add_argument("--fields", type=float, default=0)   # dump F/O/T/S of each slice at this time
ap.add_argument("--video", type=float, default=0)
ap.add_argument("--bench", action="store_true")
ap.add_argument("--preset", default="{}")
ap.add_argument("--set", nargs="*", default=[])
ap.add_argument("--mod", nargs="*", default=[])
ap.add_argument("--out", default="/tmp/log_fire_dev/out")
a = ap.parse_args()
import os; os.makedirs(a.out, exist_ok=True)
from stream_service.gpu import RenderContext
import importlib
import os as _os
if _os.environ.get("LF_SRC"):                        # a private copy of the scene file
    import importlib.util as _u
    _sp = _u.spec_from_file_location("log_fire_copy", _os.environ["LF_SRC"]); lf = _u.module_from_spec(_sp)
    sys.modules["log_fire_copy"] = lf; _sp.loader.exec_module(lf)
else:
    lf = importlib.import_module("stream_service.plugins.sources.log_fire")
for kv in a.set:
    k, v = kv.split("="); lf.TUNE[k] = float(v)
for kv in a.mod:
    k, v = kv.split("="); setattr(lf, k, type(getattr(lf, k))(float(v)))
w, h = (int(v) for v in a.size.split("x"))
ctx = RenderContext(0, w, h, a.fps, prealloc_buffers=0)
cp = ctx.cp
with ctx.device, ctx.stream:
    s = lf.LogFire()
    t0 = time.time()
    s.setup(ctx, lf.LogFire.validate(json.loads(a.preset)))
    cp.cuda.Stream.null.synchronize(); ctx.stream.synchronize()
    print("setup s", round(time.time() - t0, 2))
    out = ctx.new_frame()
    dt = 1.0 / a.fps
    stills = sorted(float(x) for x in a.t.split(",") if x)
    T = max(stills + [a.strip + 0.2, a.fields, a.video])
    n = int(T * a.fps) + 1
    ff = None
    if a.video:
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}",
                               "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                               f"{a.out}/video.mp4"], stdin=subprocess.PIPE)
    strip = []
    lum = []
    for i in range(n):
        t = i * dt
        s.render(t, dt if i else 0.0, out)
        fr = None
        def get():
            global fr
            if fr is None: fr = cp.asnumpy(out)[..., :3]
            return fr
        lum.append(float(out[::8, ::8, :3].mean()))
        for st in stills:
            if abs(t - st) < dt / 2:
                Image.fromarray(get()).save(f"{a.out}/still_{st:g}.png")
        if a.strip and a.strip <= t < a.strip + 6 * dt * 3 - 1e-6 and (i - int(round(a.strip * a.fps))) % 3 == 0:
            strip.append(get().copy())
        if a.fields and abs(t - a.fields) < dt / 2:
            f = cp.asnumpy(s.s[0]).reshape(lf.NL, lf.GH, lf.GW, 4)
            q = cp.asnumpy(s.q).reshape(lf.NL, lf.GH, lf.GW, 2)[..., 0]
            v = cp.asnumpy(s.va).reshape(lf.NL, lf.VH, lf.VW, 2)
            rows = []
            for l in range(lf.NL):
                sp = np.hypot(v[l, ..., 0], v[l, ..., 1]) * lf.CELL / 4.0
                sp = np.kron(sp, np.ones((2, 2)))
                tiles = [f[l, ..., 0], f[l, ..., 1], f[l, ..., 2], f[l, ..., 3], np.clip(q[l] / 60, 0, 1), np.clip(sp, 0, 1)]
                rows.append(np.concatenate(tiles, 1))
            img = (np.clip(np.concatenate(rows, 0), 0, 1) * 255).astype(np.uint8)
            Image.fromarray(img).resize((img.shape[1] // 2, img.shape[0] // 2)).save(f"{a.out}/fields.png")
            print("fields max F O T S", f[..., 0].max(), f[..., 1].min(), f[..., 2].max(), f[..., 3].max(), "vmax m/s", np.abs(v).max() * lf.CELL)
        if ff: ff.stdin.write(cp.asnumpy(out).tobytes())
    if ff: ff.stdin.close(); ff.wait()
    if strip:
        Image.fromarray(np.concatenate([x[::2, ::2] for x in strip], 1)).save(f"{a.out}/strip.png")
    lum = np.array(lum[int(a.fps):])
    if len(lum) > 8:
        print("mean level", lum.mean().round(2), "flicker sd", lum.std().round(2))
    if a.bench:
        ctx.stream.synchronize()
        for _ in range(30): s.render(0, dt, out)
        ctx.stream.synchronize(); t0 = time.time()
        N = 240
        for _ in range(N): s.render(0, dt, out)
        th = time.time() - t0
        ctx.stream.synchronize(); tt = time.time() - t0
        print(f"bench {w}x{h}: {tt / N * 1000:.2f} ms/frame (host {th / N * 1000:.2f} ms)")

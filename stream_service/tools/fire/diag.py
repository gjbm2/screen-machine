import sys
"""Measure the fire's faults over a run: ribs (a ladder across the flow), detached tips, flame height and its rhythm.

  --set K=V ...   TUNE constants        --mod NAME=V ...  module constants (JACOBI, SUB_HZ, MAX_SUB)
  --save N        save crops of the N most ribbed moments (emission luminance, and the velocity's odd-even part)
"""
import argparse, json, sys, time, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from PIL import Image
ap = argparse.ArgumentParser()
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--secs", type=float, default=40)
ap.add_argument("--set", nargs="*", default=[])
ap.add_argument("--mod", nargs="*", default=[])
ap.add_argument("--preset", default="{}")
ap.add_argument("--save", type=int, default=0)
ap.add_argument("--tag", default="base")
ap.add_argument("--out", default="/tmp/log_fire_dev/diag")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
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
ctx = RenderContext(0, 1280, 720, a.fps, prealloc_buffers=0)
cp = ctx.cp
NL, EH, EW, VH, VW = lf.NL, lf.EH, lf.EW, lf.VH, lf.VW

def lum_of(E):
    E = E.reshape(NL, EH, EW, 4)
    return 0.3 * E[..., 0] + 0.6 * E[..., 1] + 0.1 * E[..., 2]

def box(x, r, axis):
    c = cp.cumsum(x, axis=axis)
    n = x.shape[axis]
    idx_hi = cp.clip(cp.arange(n) + r, 0, n - 1); idx_lo = cp.clip(cp.arange(n) - r - 1, 0, n - 1)
    return (cp.take(c, idx_hi, axis=axis) - cp.take(c, idx_lo, axis=axis)) / (2 * r + 1)

WIN, STR = 64, 8
_han = None
def ladder(L):
    """Ladders along y: in each 64 px column window, a narrow peak in the spectrum at a period of 5-16 px, standing
    well clear of its neighbours (an edge has no peak), as a depth of modulation against the window's mean.
    Returns the map (NL, nwin, EW) of depth where it is a peak, and the period bin."""
    global _han
    if _han is None: _han = cp.hanning(WIN).astype(cp.float32)
    w = cp.lib.stride_tricks.sliding_window_view(L, WIN, axis=1)[:, ::STR]          # (NL, nwin, EW, WIN)
    X = cp.abs(cp.fft.rfft(w * _han, axis=-1))
    dc = X[..., 0] + 1e-3
    ks = cp.arange(4, 13)
    pk = X[..., 4:13]
    nb = 0.5 * (X[..., 2:11] + X[..., 6:15])
    prom = pk / (nb + 0.02 * dc[..., None])
    depth = 2.0 * pk / dc[..., None]
    ok = (prom > 3.0) & (depth > 0.04) & (dc[..., None] > 0.25 * WIN * 0.5)
    sc = cp.where(ok, depth, 0.0)
    return sc.max(-1), ks[sc.argmax(-1)]

def main():
    with ctx.device, ctx.stream:
        s = lf.LogFire()
        s.setup(ctx, lf.LogFire.validate(json.loads(a.preset)))
        out = ctx.new_frame()
        dt = 1.0 / a.fps
        n = int(a.secs * a.fps)
        lags = (2, 3, 4, 6, 8)
        rib = np.zeros((n, len(lags)))
        top = np.zeros(n); det = np.zeros(n); thin = np.zeros(n); oe = np.zeros(n); vmax = np.zeros(n); air = np.zeros(n); drift = np.zeros(n); hotx = np.zeros(n)
        keep = []
        hist = np.zeros(13)
        yy = cp.arange(EH, dtype=cp.float32)[None, :, None]
        for i in range(n):
            s.render(i * dt, dt, out)
            L = lum_of(s.E)
            m, kk = ladder(L)
            rib[i, 0] = float(m.sum())
            rib[i, 1] = float((m > 0).sum())
            if rib[i, 1] > 0:
                hist += cp.asnumpy(cp.bincount(kk[m > 0].ravel(), minlength=13))[:13]
            # the flame body: bright, joined to the bottom half; what is bright and not joined has come away
            M = (L[:, ::4, ::4] > 0.35)
            R = M & (cp.arange(M.shape[1])[None, :, None] > M.shape[1] * 0.55)
            for _ in range(60):
                G = R.copy()
                G[:, 1:] |= R[:, :-1]; G[:, :-1] |= R[:, 1:]; G[:, :, 1:] |= R[:, :, :-1]; G[:, :, :-1] |= R[:, :, 1:]
                G &= M
                if int((G ^ R).sum()) == 0: break
                R = G
            rows = cp.where(R.any(axis=2), cp.arange(M.shape[1])[None, :], M.shape[1]).min(axis=1)   # top row per slice
            top[i] = float((M.shape[1] - rows.min()) * 4 / EH * lf.DOM_H)
            det[i] = float((M & ~R).sum()) / (float(M.sum()) + 1.0)
            # thin tops: in the upper third of the body, how wide the bright runs are (in emission px)
            mid = int(rows.min()); hi = M[:, mid: mid + max(4, (M.shape[1] - mid) // 3)]
            runs = float(hi.sum()) / (float((hi[:, :, 1:] & ~hi[:, :, :-1]).sum()) + 1.0)
            thin[i] = runs * 4
            v = s.va.reshape(NL, VH, VW, 2)
            T = s.s[0].reshape(NL, lf.GH, lf.GW, 4)[:, ::2, ::2, 2]
            hot = (T > 0.3)[:, 1:-1]
            d = v[:, 1:-1] - 0.5 * (v[:, :-2] + v[:, 2:])
            oe[i] = float(cp.sqrt(((d * d).sum(-1) * hot).sum() / (((v[:, 1:-1] ** 2).sum(-1) * hot).sum() + 1e-6)))
            vmax[i] = float(cp.sqrt((v * v).sum(-1)).max()) * lf.CELL
            cold = (T < 0.03); cold[:, :, :26] = False; cold[:, :, -26:] = False; cold[:, :20] = False   # room air, clear of the sponge
            nc = float(cold.sum()) + 1.0
            air[i] = float(cp.sqrt(((v * v).sum(-1) * cold).sum() / nc)) * lf.CELL
            drift[i] = float((v[..., 0] * cold).sum() / nc) * lf.CELL
            hh = (T > 0.3); hotx[i] = float((v[..., 0] * hh).sum() / (float(hh.sum()) + 1.0)) * lf.CELL
            if a.save:
                keep.append((rib[i, 0], i, cp.asnumpy(L), cp.asnumpy(v)))
                keep.sort(key=lambda k: -k[0]); keep = keep[: a.save * 6]
        skip = a.fps * 2
        res = {"tag": a.tag}
        res["ladder_mean"] = round(float(rib[skip:, 0].mean()), 2)
        res["ladder_p95"] = round(float(np.percentile(rib[skip:, 0], 95)), 2)
        res["ladder_frames_%"] = round(100 * float((rib[skip:, 0] > 5).mean()), 1)
        res["period_px_hist"] = {round(64 / k, 1): int(hist[k]) for k in range(4, 13) if hist[k]}
        res["top_m"] = [round(float(np.percentile(top[skip:], q)), 3) for q in (10, 50, 90)]
        res["detached_frac"] = round(float(det[skip:].mean()), 4)
        res["frames_with_detached_%"] = round(100 * float((det[skip:] > 0.01).mean()), 1)
        res["top_run_px"] = round(float(np.median(thin[skip:])), 1)
        res["vel_oddeven"] = round(float(oe[skip:].mean()), 4)
        res["air_ms"] = round(float(air[skip:].mean()), 3)                  # room air's speed, rms
        res["drift_ms"] = round(float(drift[skip:].std()), 3)               # the room air moving sideways as one
        res["flame_side_ms"] = round(float(hotx[skip:].std()), 3)           # the flames leaning together
        res["vmax_ms"] = round(float(np.percentile(vmax[skip:], 95)), 2)
        h = top[skip:] - top[skip:].mean()
        sp = np.abs(np.fft.rfft(h * np.hanning(len(h)))) ** 2
        fr = np.fft.rfftfreq(len(h), dt)
        band = (fr > 0.5) & (fr < 8)
        res["height_peak_hz"] = round(float(fr[band][np.argmax(sp[band])]), 2)
        res["height_sd_m"] = round(float(top[skip:].std()), 3)
        print(json.dumps(res))
        # crops of the worst moments (spaced out in time)
        done = []
        for sc, i, L, v in keep:
            if any(abs(i - j) < a.fps for j in done) or len(done) >= a.save: continue
            done.append(i)
            m, _ = ladder(cp.asarray(L))
            mm = cp.asnumpy(box(box(m, 2, 1), 12, 2))
            l, y, x = np.unravel_index(np.argmax(mm), mm.shape)
            y = y * STR + WIN // 2
            y0, x0 = max(0, min(EH - 256, y - 128)), max(0, min(EW - 256, x - 128))
            crop = np.clip(L[l, y0:y0 + 256, x0:x0 + 256] / 1.6, 0, 1) ** 0.6
            vy = v[l, ..., 1]
            d = np.zeros_like(vy); d[1:-1] = vy[1:-1] - 0.5 * (vy[:-2] + vy[2:])
            dc = np.kron(d[y0 // 4: y0 // 4 + 64, x0 // 4: x0 // 4 + 64], np.ones((4, 4)))
            dc = np.clip(0.5 + dc / (np.abs(vy).max() * 0.1 + 1e-6), 0, 1)
            img = (np.concatenate([crop, dc], 1) * 255).astype(np.uint8)
            Image.fromarray(img).resize((1024, 512), Image.NEAREST).save(f"{a.out}/{a.tag}_rib_{len(done)}_f{i}_s{sc:.0f}.png")
main()

"""The same measurements on any fire video (the real reference, or a render of ours).

Frames are read as 480x270 grey at the file's own rate.  The flame region is the pixels that flicker: bright at some
time and much darker at another (the ember bed and the lit wall hold steady, so they drop out).
  corr1, corr2, corr5   how alike the flame picture is 1, 2, 5 frames apart (after taking each pixel's mean away)
  hf_frac               share of the flame pixels' temporal power above 5 Hz
  top_cv                the flame top's height: standard deviation over mean (in the flame region's rows)
  top_step              mean absolute change of the flame top between consecutive frames, as a share of mean height
  pieces                bright connected pieces per frame (median), and the share of frames with a piece that has come away above
  fill                  share of the flame region lit at any one time (mean)
"""
import subprocess, sys, json
import numpy as np
from scipy import ndimage

def read(path, w=480, h=270, t0=0.5):
    fps = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split("/")
    fps = float(fps[0]) / float(fps[1] if len(fps) > 1 and fps[1] else 1)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-i", path, "-vf", f"scale={w}:{h}", "-pix_fmt", "gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32) / 255.0, fps

def measure(path, fps_to=None):
    v, fps = read(path)
    if fps_to and abs(fps - fps_to) > 1:                 # compare at the same frame spacing
        step = int(round(fps / fps_to)); v = v[::step]; fps = fps / step
    mx, mn, mean = v.max(0), np.percentile(v, 10, axis=0), v.mean(0)
    flame = (mx > 0.45) & (mn < 0.5 * mx)
    flame = ndimage.binary_opening(flame, iterations=1)
    n = int(flame.sum())
    d = (v - mean)[:, flame]
    nrm = np.linalg.norm(d, axis=1) + 1e-6
    res = {"file": path.split("/")[-1], "fps": round(fps, 1), "frames": len(v), "flame_px": n}
    for lag in (1, 2, 5):
        res[f"corr{lag}"] = round(float(np.mean((d[:-lag] * d[lag:]).sum(1) / (nrm[:-lag] * nrm[lag:]))), 3)
    sp = np.abs(np.fft.rfft(d * np.hanning(len(d))[:, None], axis=0)) ** 2
    fr = np.fft.rfftfreq(len(d), 1 / fps)
    res["hf_frac"] = round(float(sp[fr > 5].sum() / sp[fr > 0.3].sum()), 3)
    rows = np.where(flame.any(1))[0]
    y0, y1 = rows.min(), rows.max()
    lit = (v > 0.5) & flame[None]
    tops = np.array([(y1 - np.where(f.any(1))[0].min()) if f.any() else 0 for f in lit], np.float32)
    res["top_cv"] = round(float(tops.std() / (tops.mean() + 1e-6)), 3)
    res["top_step"] = round(float(np.abs(np.diff(tops)).mean() / (tops.mean() + 1e-6)), 3)
    pcs, away = [], 0
    for f in lit:
        lab, k = ndimage.label(f)
        if k == 0: pcs.append(0); continue
        sizes = ndimage.sum(f, lab, range(1, k + 1))
        big = [i + 1 for i, s in enumerate(sizes) if s >= 6]
        pcs.append(len(big))
        if len(big) > 1:
            main = big[int(np.argmax([sizes[i - 1] for i in big]))]
            top_main = np.where((lab == main).any(1))[0].min()
            away += any(np.where((lab == i).any(1))[0].max() < top_main + 2 for i in big if i != main)
    res["pieces"] = [float(np.median(pcs)), round(away / len(lit), 3)]
    res["fill"] = round(float(lit.sum() / (len(v) * n + 1e-6)), 3)
    res["flame_lum"] = round(float(v[lit].mean()) if lit.any() else 0.0, 3)
    # sway: the flame's sideways centre in two bands of its height (as a share of the flame region's width)
    cols = np.where(flame.any(0))[0]; wid = max(cols.max() - cols.min(), 1)
    hgt = y1 - y0; xs = np.arange(v.shape[2], dtype=np.float32)
    def cen(a0, a1):
        band = (v * flame[None])[:, int(y1 - a1 * hgt):int(y1 - a0 * hgt)].sum(1)
        m = band.sum(1)
        c = (band * xs).sum(1) / (m + 1e-6) / wid
        return np.where(m > 0.02 * m.max(), c, np.nan)
    lo, hi = cen(0.15, 0.4), cen(0.4, 0.75)
    ok = ~np.isnan(lo) & ~np.isnan(hi)
    lo, hi = lo[ok] - lo[ok].mean(), hi[ok] - hi[ok].mean()
    res["sway_rms"] = [round(float(lo.std()), 3), round(float(hi.std()), 3)]
    res["sway_speed"] = round(float(np.abs(np.diff(hi)).mean() * fps), 3)          # widths a second
    k1 = max(int(fps), 2); sm = np.convolve(hi, np.ones(k1) / k1, "same")           # the part slower than 1 Hz
    res["sway_slow"] = round(float(sm.std() / (hi.std() + 1e-6)), 3)
    best = max(float(np.corrcoef(lo[:len(lo) - g], hi[g:])[0, 1]) for g in range(0, max(int(fps * 0.4), 2)))
    res["sway_wave"] = round(best, 3)                                               # foot and top moving as one wave
    return res

if __name__ == "__main__":
    fps_to = None
    args = sys.argv[1:]
    if args and args[0].startswith("--fps="): fps_to = float(args[0][6:]); args = args[1:]
    for p in args:
        print(json.dumps(measure(p, fps_to)))

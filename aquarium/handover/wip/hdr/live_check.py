"""Measures what private_engine.py recorded: an HDR view and an SDR one drawn in the same frames by the plug-in.

    aquarium/tools/builder_cpu.sh python .../live_check.py <folder> [--hdr hdr --sdr sdr --at 60,300,540 --until 11] [--png]

The words of the HDR stream (ffprobe), then for some pictures, by their number: nits, how much is over SDR white, and the mid-tones beside the SDR view's.
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("folder", type=Path)
ap.add_argument("--hdr", default="hdr")
ap.add_argument("--sdr", default="sdr")
ap.add_argument("--at", default="60,240,420,600")
ap.add_argument("--white", type=float, default=203.0)
ap.add_argument("--png", action="store_true")
o = ap.parse_args()


def picture(name, i, w, h, deep):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "2", "-i", str(o.folder / f"{name}.h265"), "-vf", f"select=eq(n\\,{i})", "-frames:v", "1", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "yuv420p10le" if deep else "yuv420p", "-"], capture_output=True, check=True).stdout
    one, (kr, kb) = (4.0, (.2627, .0593)) if deep else (1.0, (.2126, .0722))
    a = np.frombuffer(raw, "<u2" if deep else "u1").astype(np.float32) / one
    y = ((a[:w * h].reshape(h, w) - 16) / 219).reshape(h // 2, 2, w // 2, 2).mean((1, 3))
    u, v = ((a[w * h:] - 128) / 224).reshape(2, h // 2, w // 2)
    r, b = y + 2 * (1 - kr) * v, y + 2 * (1 - kb) * u
    return np.clip(np.stack([r, (y - kr * r - kb * b) / (1 - kr - kb), b], -1), 0, 1)


def pq(e):
    p = e.astype(np.float64) ** (32 / 2523)
    return 10000 * (np.maximum(p - 3424 / 4096, 0) / (2413 / 128 - 2392 / 128 * p)) ** (16384 / 2610)


def srgb(e):
    return np.where(e <= .04045, e / 12.92, ((e + .055) / 1.055) ** 2.4) * o.white


out = subprocess.run(["ffprobe", "-v", "error", "-read_intervals", "%+#1", "-show_streams", "-show_frames", "-of", "json", str(o.folder / f"{o.hdr}.h265")], capture_output=True, text=True).stdout
d = json.loads(out)
s = d["streams"][0]
print({k: s.get(k) for k in "codec_name profile pix_fmt level color_range color_space color_transfer color_primaries width height".split()})
print("light:", [{k: v for k, v in x.items() if k != "side_data_type"} | {"": x["side_data_type"]} for x in d["frames"][0].get("side_data_list", [])])
said = {n: json.loads((o.folder / f"{n}.json").read_text()) for n in (o.hdr, o.sdr)}
number = {n: [p[0] for p in said[n]["pictures"]] for n in said}
w, h = said[o.hdr]["hello"]["w"], said[o.hdr]["hello"]["h"]
note = (o.folder / f"{o.hdr}.h265").read_bytes().count(b"SMAquarium.gain1")
print("pictures:", {n: len(v) for n, v in number.items()}, "in both:", len(set(number[o.hdr]) & set(number[o.sdr])), "| with a brightness note:", note)
for i in map(int, o.at.split(",")):
    if i >= len(number[o.hdr]) or number[o.hdr][i] not in number[o.sdr]:
        continue
    a = picture(o.hdr, i, w, h, True)
    b = picture(o.sdr, number[o.sdr].index(number[o.hdr][i]), w, h, False)
    H, S = pq(a), srgb(b)
    yh, ys = H @ [.2627, .6780, .0593], S @ [.2126, .7152, .0722]
    mid = (ys > .02 * o.white) & (ys < .5 * o.white)
    r = (yh / np.maximum(ys, 1e-6))[mid]
    print(f"picture {i}: hdr peak {H.max():.0f} average {yh.mean():.1f}, over white {100 * (H.max(-1) > 1.01 * o.white).mean():.2f}% | sdr average {ys.mean():.1f} | "
          f"mid-tones hdr/sdr mean {yh[mid].mean() / ys[mid].mean():.4f} median {np.median(r):.4f}, 90% within {np.percentile(abs(r - 1), 90):.3f}", flush=True)
    if o.png:
        from PIL import Image
        half = np.clip(H @ np.array([[1.660491, -.124550, -.018151], [-.587641, 1.132900, -.100579], [-.072850, -.008349, 1.118730]]) / 2 / o.white, 0, 1)      # a stop darker, so that what is over white shows
        dark = np.where(half <= .0031308, 12.92 * half, 1.055 * half ** (1 / 2.4) - .055)
        sdr = S / 2 / o.white
        sdr = np.where(sdr <= .0031308, 12.92 * sdr, 1.055 * sdr ** (1 / 2.4) - .055)
        Image.fromarray((np.concatenate([dark, sdr]) * 255 + .5).astype(np.uint8)).save(o.folder / f"beside_{i}.png")

"""Measures a finished pair of MP4s: decodes both and turns the code values into nits with its own arithmetic (nothing of grade.py's).

    aquarium/tools/builder_cpu.sh python .../check.py <hdr.mp4> <sdr.mp4> [--white 203] [--every 60]
"""
import argparse
import json
import subprocess

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("hdr")
ap.add_argument("sdr")
ap.add_argument("--white", type=float, default=203.0)
ap.add_argument("--every", type=int, default=60)
o = ap.parse_args()


def probe(f):
    s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_streams", "-of", "json", f], capture_output=True, text=True).stdout)["streams"][0]
    keys = "codec_name profile codec_tag_string pix_fmt color_range color_space color_transfer color_primaries width height r_frame_rate nb_frames duration bit_rate".split()
    d = open(f, "rb").read()
    print(f, {k: s.get(k) for k in keys}, "boxes:", {b: d.count(b.encode()) for b in ("hvcC", "colr", "mdcv", "clli")}, flush=True)
    return s["width"], s["height"]


def pictures(f, w, h, bits):
    """R'G'B' at half size: chroma as it is, luma averaged over 2 x 2 (an average of codes: near enough for flat parts); and full-size luma."""
    n = w * h * 3 // 2 * (2 if bits == 10 else 1)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "1", "-i", f, "-vf", f"select=not(mod(n\\,{o.every}))", "-fps_mode", "passthrough", "-f", "rawvideo",
                          "-pix_fmt", "yuv420p10le" if bits == 10 else "yuv420p", "-"], stdout=subprocess.PIPE)
    kr, kb = (.2627, .0593) if bits == 10 else (.2126, .0722)
    one = 4.0 if bits == 10 else 1.0
    while len(raw := p.stdout.read(n)) == n:
        a = np.frombuffer(raw, "<u2" if bits == 10 else "u1").astype(np.float32) / one
        y = (a[:w * h].reshape(h, w) - 16) / 219
        y = y.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
        u, v = ((a[w * h:] - 128) / 224).reshape(2, h // 2, w // 2)
        r, b = y + 2 * (1 - kr) * v, y + 2 * (1 - kb) * u
        yield np.clip(np.stack([r, (y - kr * r - kb * b) / (1 - kr - kb), b], -1), 0, 1)


def pq(e):
    m1, m2, c1, c2, c3 = 2610 / 16384, 2523 / 32, 3424 / 4096, 2413 / 128, 2392 / 128
    p = e.astype(np.float64) ** (1 / m2)
    return 10000 * (np.maximum(p - c1, 0) / (c2 - c3 * p)) ** (1 / m1)


def srgb(e):
    return np.where(e <= .04045, e / 12.92, ((e + .055) / 1.055) ** 2.4) * o.white


size = probe(o.hdr)
probe(o.sdr)
got = []
for k, (a, b) in enumerate(zip(pictures(o.hdr, *size, 10), pictures(o.sdr, *size, 8))):
    H, S = pq(a), srgb(b)
    yh, ys = H @ [.2627, .6780, .0593], S @ [.2126, .7152, .0722]
    mid = (ys > .02 * o.white) & (ys < .5 * o.white)
    r = (yh / np.maximum(ys, 1e-6))[mid]
    got.append((H.max(), yh.mean(), 100 * (H.max(-1) > o.white * 1.01).mean(), S.max(), ys.mean(), np.median(r), np.percentile(abs(r - 1), 90), yh[mid].mean() / ys[mid].mean()))
    print(k * o.every, "hdr peak %.0f avg %.1f over %.2f%% | sdr peak %.0f avg %.1f | mid-tones hdr/sdr median %.4f, 90%% within %.3f, mean %.4f" % got[-1], flush=True)
g = np.array(got)
print("ALL hdr peak %.0f avg %.1f over-white %.2f%% (most %.2f%%) | sdr peak %.0f avg %.1f | mid-tones median %.4f, 90%% within %.3f, mean %.4f" %
      (g[:, 0].max(), g[:, 1].mean(), g[:, 2].mean(), g[:, 2].max(), g[:, 3].max(), g[:, 4].mean(), g[:, 5].mean(), g[:, 6].max(), g[:, 7].mean()))

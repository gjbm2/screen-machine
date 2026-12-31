"""Scene-linear frames from Unreal (hdr_unreal.film) -> the same frames as today's SDR and as HDR10, in one pass.

    aquarium/tools/builder_cpu.sh python .../grade.py <folder of EXR> <out prefix> [--from 0 --to 840] [--white 203 --peak 1000 --knee .6] [--png 0,300]

SDR is the engine's own filmic tonemapper, copied from the engine's shaders (TonemapCommon.ush FilmToneMap, with this project's settings: blue correction 0,
expand gamut 0): the picture that goes to the screens today. HDR is the same tonemapper with the same toe and middle, and another end: where the SDR curve
passes `knee` (in display light, 1 = SDR white) it leaves it smoothly and follows the scene's own light, then rolls off to `peak`. Below the knee the two are the
same numbers. What the HDR curve decides is the light only: the colour is the SDR picture's own, raised by the ratio of the two luminances. Display light 1.0 is put at `white` nits; the SDR code values are read as sRGB, as the stream is tagged.

Writes <prefix>.sdr.yuv (8 bit BT.709 limited 4:2:0, chroma left), <prefix>.hdr.yuv (10 bit PQ BT.2020nc limited), <prefix>.json (numbers per frame).
"""
import argparse
import json
import math
import subprocess
from pathlib import Path

import numba as nb
import numpy as np

M = np.array
XYZ_AP1 = M([[1.6410233797, -.3248032942, -.2364246952], [-.6636628587, 1.6153315917, .0167563477], [.0117218943, -.0082844420, .9883948585]])
XYZ_AP0 = M([[1.0498110175, 0, -.0000974845], [-.4959030231, 1.3733130458, .0982400361], [0, 0, .9912520182]])
D65_D60 = M([[1.01303, .00610531, -.014971], [.00769823, .998165, -.00503203], [-.00284131, .00468516, .924507]])
RGB_XYZ = M([[.4123907993, .3575843394, .1804807884], [.2126390059, .7151686788, .0721923154], [.0193308187, .1191947798, .9505321522]])
IN = XYZ_AP1 @ D65_D60 @ RGB_XYZ                      # linear sRGB -> AP1
OUT = np.linalg.inv(IN)
AP1_AP0 = XYZ_AP0 @ np.linalg.inv(XYZ_AP1)
AP0_AP1 = np.linalg.inv(AP1_AP0)
R709_2020 = M([[.627403896, .329283039, .043313066], [.069097289, .919540395, .011362316], [.016391439, .088013308, .895595253]])
Y1 = M([.2722287168, .6740817658, .0536895174])
SLOPE, TOE, SHOULDER, WHITE_CLIP = .88, .55, .26, .04      # the engine's defaults, which the scene does not change

TS, SS = 1 - TOE, 1 + WHITE_CLIP - SHOULDER
_bt = .18 / TS - 1
TOE_AT = math.log10(.18) - .5 * math.log((1 + _bt) / (1 - _bt)) * (TS / SLOPE)
STRAIGHT = (1 - TOE) / SLOPE - TOE_AT
SHOULDER_AT = SHOULDER / SLOPE - STRAIGHT


def filmic(lx):
    """The engine's curve: log10 of a channel -> display light."""
    s = SLOPE * (lx + STRAIGHT)
    toe = np.where(lx < TOE_AT, 2 * TS / (1 + np.exp(-2 * SLOPE / TS * (lx - TOE_AT))), s)
    sh = np.where(lx > SHOULDER_AT, 1 + WHITE_CLIP - 2 * SS / (1 + np.exp(2 * SLOPE / SS * (lx - SHOULDER_AT))), s)
    t = np.clip((lx - TOE_AT) / (SHOULDER_AT - TOE_AT), 0, 1)
    if SHOULDER_AT < TOE_AT:
        t = 1 - t
    t = (3 - 2 * t) * t * t
    return toe + (sh - toe) * t


LO, HI, N = -6.0, 4.0, 40001                           # the curves as tables over log10 of the light


def curves(knee, peak, power, over):
    """(SDR, HDR). peak in display light. Past the knee the HDR curve's steepness (d log out / d log in) goes from the SDR curve's own to `power` within
    `over` decades, and is then taken back as it nears the peak."""
    lx = np.linspace(LO, HI, N)
    sdr = filmic(lx)
    k = int(np.searchsorted(sdr, knee))
    ly = np.log(np.maximum(sdr, 1e-9))
    first = (ly[k] - ly[k - 1]) / (lx[1] - lx[0]) / math.log(10)
    hdr, top, y = sdr.copy(), math.log(peak), ly[k]
    span = top - y
    for i in range(k + 1, N):
        u = min((lx[i] - lx[k]) / over, 1)
        steep = first + (power - first) * u * u * (3 - 2 * u)
        left = max((top - y) / span, 0)
        y += steep * (1 - (1 - left) ** 2.5) * (lx[1] - lx[0]) * math.log(10)
        hdr[i] = math.exp(y)
    return np.clip(sdr, 0, None).astype(np.float32), hdr.astype(np.float32)


def pq(nits):
    y = (np.clip(nits, 0, 10000) / 10000) ** .1593017578125
    return ((.8359375 + 18.8515625 * y) / (1 + 18.6875 * y)) ** 78.84375


def unpq(v):
    e = np.asarray(v, np.float64) ** (1 / 78.84375)
    return 10000 * (np.maximum(e - .8359375, 0) / (18.8515625 - 18.6875 * e)) ** (1 / .1593017578125)


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - .055)


def unsrgb(v):
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


ROOT4 = 8192                                           # tables of the two encodings over the fourth root of the light, 0 .. 50 times SDR white


def tables(white):
    x = (np.arange(ROOT4 + 1) / ROOT4 * 50 ** .25) ** 4
    return srgb(x).astype(np.float32), pq(x * white).astype(np.float32)


@nb.njit(fastmath=True, cache=True)
def look(tab, v):
    f = math.sqrt(math.sqrt(max(v, 0.0) / 50.0)) * 8192
    i = min(int(f), 8191)
    f = min(f - i, 1.0)
    return tab[i] * (1 - f) + tab[i + 1] * f


@nb.njit(fastmath=True, cache=True)
def curve(tab, v):
    f = (math.log10(max(v, 1e-6)) + 6.0) * 4000.0
    i = min(max(int(f), 0), 39999)
    return tab[i] + (tab[i + 1] - tab[i]) * min(f - i, 1.0)


@nb.njit(fastmath=True, cache=True)
def rows(src, sdr, hdr, A, B, C, D, csdr, chdr, tsdr, tpq, y1, nits, peak):
    """src: G B R planes. sdr, hdr: encoded R'G'B' out (floats 0..1); nits: the HDR picture's MaxRGB in display light."""
    h, w = src.shape[1:]
    p, q = np.zeros(3), np.zeros(3)
    for y in range(h):
        for x in range(w):
            r, g, b = src[2, y, x], src[0, y, x], src[1, y, x]
            for i in range(3):
                p[i] = A[i, 0] * r + A[i, 1] * g + A[i, 2] * b                       # -> AP0
            hi, lo = max(p[0], p[1], p[2]), min(p[0], p[1], p[2])
            sat = (max(hi, 1e-10) - max(lo, 1e-10)) / max(hi, 1e-2)
            cr = math.sqrt(max(p[2] * (p[2] - p[1]) + p[1] * (p[1] - p[0]) + p[0] * (p[0] - p[2]), 0.0))
            yc = (p[2] + p[1] + p[0] + 1.75 * cr) / 3.0
            s = (sat - .4) / .2
            t = max(1.0 - abs(s / 2.0), 0.0)
            s = (1.0 + (1.0 if s > 0 else -1.0 if s < 0 else 0.0) * (1.0 - t * t)) / 2.0
            gain = .05 * s
            glow = gain if yc <= 2.0 / 3.0 * .08 else 0.0 if yc >= .16 else gain * (.08 / yc - .5)
            for i in range(3):
                p[i] *= 1.0 + glow
            if p[0] == p[1] and p[1] == p[2]:
                hue = 0.0
            else:
                hue = math.degrees(math.atan2(math.sqrt(3.0) * (p[1] - p[2]), 2.0 * p[0] - p[1] - p[2]))
            m = max(1.0 - abs(2.0 * hue / 135.0), 0.0)
            m = m * m * (3.0 - 2.0 * m)
            p[0] += m * m * sat * (.03 - p[0]) * .18
            for i in range(3):
                q[i] = max(B[i, 0] * p[0] + B[i, 1] * p[1] + B[i, 2] * p[2], 0.0)     # -> AP1
            l = y1[0] * q[0] + y1[1] * q[1] + y1[2] * q[2]
            for i in range(3):
                q[i] = l + (q[i] - l) * .96
            a0, a1, a2 = curve(csdr, q[0]), curve(csdr, q[1]), curve(csdr, q[2])
            l = y1[0] * a0 + y1[1] * a1 + y1[2] * a2
            a0, a1, a2 = l + (a0 - l) * .93, l + (a1 - l) * .93, l + (a2 - l) * .93
            s0 = min(max(C[0, 0] * a0 + C[0, 1] * a1 + C[0, 2] * a2, 0.0), 1.0)
            s1 = min(max(C[1, 0] * a0 + C[1, 1] * a1 + C[1, 2] * a2, 0.0), 1.0)
            s2 = min(max(C[2, 0] * a0 + C[2, 1] * a1 + C[2, 2] * a2, 0.0), 1.0)
            sdr[y, x, 0], sdr[y, x, 1], sdr[y, x, 2] = look(tsdr, s0), look(tsdr, s1), look(tsdr, s2)
            a0, a1, a2 = curve(chdr, q[0]), curve(chdr, q[1]), curve(chdr, q[2])
            l = y1[0] * a0 + y1[1] * a1 + y1[2] * a2
            a0, a1, a2 = l + (a0 - l) * .93, l + (a1 - l) * .93, l + (a2 - l) * .93
            light = .2126 * (C[0, 0] * a0 + C[0, 1] * a1 + C[0, 2] * a2) + .7152 * (C[1, 0] * a0 + C[1, 1] * a1 + C[1, 2] * a2) + .0722 * (C[2, 0] * a0 + C[2, 1] * a1 + C[2, 2] * a2)
            up = max(light / max(.2126 * s0 + .7152 * s1 + .0722 * s2, 1e-6), 1.0)    # HDR is the SDR colour with more light: channel by channel, white patches turned aqua
            up = min(up, peak / max(s0, s1, s2, 1e-6))
            r, g, b = s0 * up, s1 * up, s2 * up                                         # inside BT.709, as everything the scene is made of; then named in BT.2020
            big = 0.0
            for i in range(3):
                v = D[i, 0] * r + D[i, 1] * g + D[i, 2] * b
                big = max(big, v)
                hdr[y, x, i] = look(tpq, v)
            nits[y, x] = big


@nb.njit(fastmath=True, cache=True)
def yuv(rgb, Y, C, kr, kb, bits, seed):
    """R'G'B' -> limited 4:2:0, chroma on the left column of each pair and between its rows, with half a code of moving noise (the plug-in's)."""
    h, w = rgb.shape[:2]
    kg, one = 1 - kr - kb, 1 << (bits - 8)

    def noise(x, y, shift):
        px, py = x + 5.588238 * seed + shift, y + 5.588238 * seed + shift
        f = .06711056 * px + .00583715 * py
        f = 52.9829189 * (f - math.floor(f))
        return f - math.floor(f)
    for y in range(h):
        for x in range(w):
            v = kr * rgb[y, x, 0] + kg * rgb[y, x, 1] + kb * rgb[y, x, 2]
            Y[y, x] = int((16 + 219 * v) * one + noise(x, y, 0.0))
    for y in range(h // 2):
        for x in range(w // 2):
            r = g = b = 0.0
            for j in range(2):
                for i, k in ((-1, .125), (0, .25), (1, .125)):
                    c = rgb[2 * y + j, max(2 * x + i, 0)]
                    r += k * c[0]
                    g += k * c[1]
                    b += k * c[2]
            l = kr * r + kg * g + kb * b
            C[0, y, x] = int((128 + 224 * (b - l) / (2 * (1 - kb))) * one + noise(x, y, 17.0))
            C[1, y, x] = int((128 + 224 * (r - l) / (2 * (1 - kr))) * one + noise(x, y, 41.0))


def frames(folder, first, last, size):
    """EXR by ffmpeg's own reader, as G B R planes of floats. In the file's own format, with alpha: any conversion by ffmpeg goes through 16 bit whole numbers and cuts at 1.0."""
    w, h = size
    names = sorted(Path(folder).glob("*.exr"))
    start = int(names[0].stem)
    digits = len(names[0].stem)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2", "-start_number", str(start + first), "-i", f"{folder}/%0{digits}d.exr", "-frames:v", str(last - first),
                          "-f", "rawvideo", "-pix_fmt", "gbrapf32le", "-"], stdout=subprocess.PIPE)
    for _ in range(last - first):
        raw = p.stdout.read(w * h * 16)
        if len(raw) < w * h * 16:
            break
        yield np.frombuffer(raw, np.float32).reshape(4, h, w)[:3]
    p.stdout.close()
    p.wait()


def size_of(folder):
    f = sorted(Path(folder).glob("*.exr"))[0]
    s = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout
    return tuple(int(v) for v in s.strip().split(",")[:2])


class Grade:
    def __init__(self, white=203.0, peak=1000.0, knee=.6, power=1.0, over=.45):
        self.white, self.peak = white, peak
        self.sdr, self.hdr = curves(knee, peak / white, power, over)
        self.tables = tables(white)

    def __call__(self, src):
        h, w = src.shape[1:]
        s, d, n = np.empty((h, w, 3), np.float32), np.empty((h, w, 3), np.float32), np.empty((h, w), np.float32)
        rows(src, s, d, AP1_AP0 @ IN, AP0_AP1, OUT, R709_2020, self.sdr, self.hdr, *self.tables, Y1, n, self.peak / self.white)
        return s, d, n * self.white


def numbers(s, d, n, white):
    """What is asked of the clip, from one frame: MaxRGB peak and its average (as MaxCLL, MaxFALL count), and how the middle tones of the two agree."""
    a = d[::4, ::4]
    y2 = unpq(a) @ M([.2627, .6780, .0593])
    y1 = unsrgb(s[::4, ::4].astype(np.float64)) @ M([.2126, .7152, .0722]) * white
    mid = (y1 > .02 * white) & (y1 < .5 * white)
    f = np.abs(y2 / np.maximum(y1, 1e-6) - 1)[mid]
    return {"peak": float(n.max()), "fall": float(n.mean()), "over": float((n > white * 1.001).mean()), "nits_average": float(y2.mean()), "sdr_nits_average": float(y1.mean()),
            "p99": float(np.percentile(n[::4, ::4], 99)), "p999": float(np.percentile(n[::4, ::4], 99.9)),
            "mid_share": float(mid.mean()), "mid_off_median": float(np.median(f)), "mid_off_p99": float(np.percentile(f, 99))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("prefix")
    ap.add_argument("--from", dest="first", type=int, default=0)
    ap.add_argument("--to", type=int, default=0)
    for k, v in (("white", 203.0), ("peak", 1000.0), ("knee", .6), ("power", 1.0), ("over", .45)):
        ap.add_argument("--" + k, type=float, default=v)
    ap.add_argument("--png", default="", help="these frames also as pictures: today's SDR, and the HDR one two stops down (so that a plain screen shows the highlights)")
    ap.add_argument("--no-yuv", action="store_true")
    a = ap.parse_args()
    size = size_of(a.folder)
    last = a.to or len(list(Path(a.folder).glob("*.exr")))
    G = Grade(a.white, a.peak, a.knee, a.power, a.over)
    wanted = {int(v) for v in a.png.split(",") if v}
    out, files = [], None if a.no_yuv else [open(f"{a.prefix}.{k}.yuv", "wb") for k in ("sdr", "hdr")]
    w, h = size
    Y, C = np.empty((h, w), np.uint16), np.empty((2, h // 2, w // 2), np.uint16)
    for i, src in enumerate(frames(a.folder, a.first, last, size), a.first):
        s, d, n = G(src)
        out.append({"frame": i, "scene_max": float(src.max()), **numbers(s, d, n, a.white)})
        if files:
            yuv(s, Y, C, .2126, .0722, 8, i & 63)
            files[0].write(Y.astype(np.uint8).tobytes() + C.astype(np.uint8).tobytes())
            yuv(d, Y, C, .2627, .0593, 10, i & 63)
            files[1].write(Y.tobytes() + C.tobytes())
        if i in wanted:
            from PIL import Image
            Image.fromarray((s * 255 + .5).astype(np.uint8)).save(f"{a.prefix}.{i:04d}.sdr.png")
            down = np.clip(unpq(d) @ np.linalg.inv(R709_2020).T / a.white / 4, 0, 1)
            Image.fromarray((srgb(down) * 255 + .5).astype(np.uint8)).save(f"{a.prefix}.{i:04d}.hdr-2stops.png")
        if i % 20 == 0:
            print(i, {k: round(v, 3) for k, v in out[-1].items()}, flush=True)
    Path(f"{a.prefix}.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()

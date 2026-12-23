"""Measure a still or a clip against the art direction's numbers (research_notes/Aquarium build/art-direction.md, section 9,
items 1, 2, 3, 7 and 8). A number inside its range is not proof of a good picture; one far outside is a fault to look at.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.look_check STILL.png [--water X0,X1] 
    ... look_check --frames FOLDER [--fps 60] --patch X,Y,W,H [--patch ...]       # caustics: patches of sand and of crest

Positions are fractions of the picture. --water is a strip of open water, from the top edge to the reef line.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

LUMA = np.array([0.2126, 0.7152, 0.0722])


def linear(path: Path, width: int = 960) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    im = im.resize((width, round(width * im.height / im.width)), Image.BOX)
    a = np.asarray(im, np.float32) / 255
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def line(item: str, value: float, lo: float, hi: float, what: str) -> bool:
    ok = lo <= value <= hi
    print(f"  {'ok  ' if ok else 'OUT '} {item:<28} {value:7.3f}   wants {lo} to {hi}   {what}")
    return ok


def still(path: Path, water: tuple[float, float] | None) -> None:
    a = linear(path)
    h, w, _ = a.shape
    y = a @ LUMA
    srgb = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - 0.055)
    r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
    warm = (r > 1.02 * g) & (r > 1.15 * b)
    reef = r > 0.75 * b                                            # nearer than the blue takes over: coral, rock, sand
    print(path)
    lit = reef & (y > np.percentile(y[reef], 50)) & (y < 0.40) if reef.any() else reef
    if lit.any():
        line("1 lit reef, mean Y", float(y[lit].mean()), 0.08, 0.20, "")
        hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b))[lit]
        line("1 brown to olive share", float(((hue > 5) & (hue < 95)).mean()), 0.6, 1.0, "of the lit reef")
    line("2 warm pixels", float(warm.mean()), 0.10, 0.30, "of the frame")
    line("3 darkest 1%, Y", float(np.percentile(y, 1)), 0.001, 0.02, "")
    if reef.any():
        line("3 reef spread / mean", float(y[reef].std() / y[reef].mean()), 0.8, 1.5, "")
    line("  brightest 1%, Y", float(np.percentile(y, 99)), 0.35, 0.80, "")
    line("  clipped pixels", float((srgb.max(-1) >= 0.998).mean()), 0.0, 0.001, "")
    if water:
        x0, x1 = (int(v * w) for v in water)
        strip = a[:, x0:x1]
        is_water = (srgb[:, x0:x1, 2] > 1.5 * srgb[:, x0:x1, 0]).mean(1) > 0.8
        rows = np.flatnonzero(is_water)
        cut = np.flatnonzero(np.diff(rows) > 3)
        rows = rows[: cut[0] + 1] if len(cut) else rows
        n = max(len(rows) // 12, 1)
        col = np.median(strip[rows], 1)
        top, mid, low = col[:n].mean(0), col[len(col) // 2 - n // 2: len(col) // 2 + n // 2 + 1].mean(0), col[-n:].mean(0)
        line("7 water, top / reef line", float(top @ LUMA / (low @ LUMA)), 2.0, 3.0, "")
        line("7 water green / blue", float(mid[1] / mid[2]), 0.25, 0.50, "a cyan or green cast is above")
        for n_, c in (("top", top), ("middle", mid), ("reef line", low)):
            print(f"       {n_:<9} linear {c[0]:.3f} {c[1]:.3f} {c[2]:.3f}")


def clip(folder: Path, fps: float, patches: list[tuple[float, ...]]) -> None:
    files = sorted(folder.glob("*.png"))
    step = max(1, round(fps / 15))
    files = files[::step]
    rate = fps / step
    for x, y, w, h in patches:
        frames = []
        for f in files:
            im = Image.open(f).convert("RGB")
            W, H = im.size
            c = im.crop((int(x * W), int(y * H), int((x + w) * W), int((y + h) * H))).resize((64, max(8, round(64 * h * H / (w * W)))), Image.BOX)
            s = np.asarray(c, np.float32) / 255
            frames.append(np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4) @ LUMA)
        v = np.stack(frames)
        d = v / v.mean(0) - 1                                       # each point against its own mean: the ground drops out
        print(f"{folder.name} patch {x},{y},{w},{h}: {len(files)} frames at {rate:.0f} a second")
        line("8 caustic contrast", float(d.std()), 0.10, 0.28, "standard deviation / mean over time")
        power = (np.abs(np.fft.rfft(d - d.mean(0), axis=0)) ** 2).mean((1, 2))
        freq = np.fft.rfftfreq(len(d), 1 / rate)
        smooth = np.convolve(power, np.ones(3) / 3, "same")[1:]
        line("8 flicker peak, Hz", float(freq[1:][smooth.argmax()]), 0.6, 1.2, "")
        # sliding: does some shift of the picture explain the next half second far better than standing still?
        k = max(1, round(rate / 2))
        best = []
        for i in range(0, len(d) - k, k):
            p, q = d[i] - d[i].mean(), d[i + k] - d[i + k].mean()
            c = np.fft.ifft2(np.fft.fft2(q) * np.conj(np.fft.fft2(p))).real / (np.sqrt((p ** 2).sum() * (q ** 2).sum()) + 1e-9)
            best.append(c.max())
        line("8 sliding", float(np.median(best)), 0.0, 0.6, "1 = the same pattern, moved")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("still", nargs="?", type=Path)
    ap.add_argument("--water")
    ap.add_argument("--frames", type=Path)
    ap.add_argument("--fps", type=float, default=60)
    ap.add_argument("--patch", action="append", default=[])
    a = ap.parse_args()
    if a.still:
        still(a.still, tuple(float(v) for v in a.water.split(",")) if a.water else None)
    if a.frames:
        clip(a.frames, a.fps, [tuple(float(v) for v in p.split(",")) for p in a.patch])


if __name__ == "__main__":
    main()

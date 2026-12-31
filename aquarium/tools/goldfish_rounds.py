"""The goldfish's engine rounds: our Unreal stills beside the film and beside the live scenes, and the platform's light-and-tone figures for each.

    P="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_rounds"
    $P sheet OUT.jpg goldfish_r1_empty_south goldfish_r1_empty_north --film 5:03.0,6:40 --live reef,bigtank_l
    $P measure goldfish_r1_empty_south goldfish_r1_empty_north          # look_contrast --check and the brightness from top to bottom, each still
    $P bands goldfish_r1_empty_south                                    # the same five bands as the tank shell's rounds (surface .. bed), sRGB
    $P choppy                                                           # the tape the engine plays (goldfish_engine.py tape): steps, turns, pops, beats

A still is a folder name under <workspace>/renders/unreal/ (its 0000.png), or a path to a png. The film's frames are cut once into the scratch folder
(--cache) from <workspace>/assets/goldfish/references/film/; the live scenes' stills are the platform's baselines (look_base_<name>/0000.png).
Every picture is laid out at the same width, ours on top, then the film's, then the live scenes'; at most 2560 pixels wide. Nothing goes into the repo.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.tools import look_contrast as LC
from aquarium.tools.common import renders, workspace

FILM = workspace() / "assets" / "goldfish" / "references" / "film" / "ryukin_on_gravel_9TdfY9ys5a0.mp4"
WHOLE = workspace() / "assets" / "goldfish" / "references" / "film" / "whole_tank_7qRpcTUwYHM.mp4"
CACHE = Path("/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/engine/film")


def still(name: str) -> Path:
    p = Path(name)
    if p.suffix in (".png", ".jpg") and p.is_file():
        return p
    d = renders() / "unreal" / name
    found = sorted(d.glob("*.png"))
    if not found:
        raise SystemExit(f"no png in {d}")
    return found[0]


def film(at: str) -> Path:
    """A frame of the film at m:ss.s ('w' before it: the whole-tank film), cut once."""
    src, t = (WHOLE, at[1:]) if at.startswith("w") else (FILM, at)
    m, s = t.split(":") if ":" in t else ("0", t)
    sec = 60 * float(m) + float(s)
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{src.stem[:12]}_{sec:.1f}.png"
    if not out.is_file():
        subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{sec:.2f}", "-i", str(src), "-frames:v", "1", "-y", str(out)], check=True)
    return out


def tile(path: Path, w: int, label: str) -> Image.Image:
    im = Image.open(path).convert("RGB")
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("DejaVuSans.ttf", max(12, w // 45))
    except OSError:
        f = ImageFont.load_default()
    d.rectangle((0, 0, w, max(16, w // 32)), fill=(0, 0, 0))
    d.text((6, 1), label, fill=(255, 220, 120), font=f)
    return im


def sheet(out: str, ours: list[str], films: list[str], live: list[str], cols: int) -> None:
    items = [(still(n), "ours: " + Path(n).name) for n in ours] + [(film(a), "film " + a) for a in films] + \
            [(still(f"look_base_{n}"), "live: " + n) for n in live]
    cols = cols or min(len(items), 3)
    w = min(2560 // cols, 960)
    tiles = [tile(p, w, lab) for p, lab in items]
    hgt = max(t.height for t in tiles)
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w, rows * hgt), (20, 20, 20))
    for i, t in enumerate(tiles):
        canvas.paste(t, ((i % cols) * w, (i // cols) * hgt))
    canvas.save(out, quality=90)
    print(out, canvas.size)


def bands(path: Path) -> list[list[int]]:
    """Median sRGB of five bands from top to bottom: surface (0-10 %), high wall (15-30), wall (35-55), low wall (60-75), bed (85-100)."""
    a = np.asarray(Image.open(path).convert("RGB"))
    h = a.shape[0]
    return [[int(v) for v in np.median(a[int(y0 * h):int(y1 * h)].reshape(-1, 3), axis=0)]
            for y0, y1 in ((0, .10), (.15, .30), (.35, .55), (.60, .75), (.85, 1.0))]


def measure(names: list[str]) -> None:
    for n in names:
        p = still(n)
        m = LC.measure(str(p))
        ok = LC.check(m)
        print(f"{Path(n).name:34s} 1-99 {m['range_1_99']:.2f}  local {m['local_rms']:.2f}  p1 {m['p1']:.4f}  middle {m['middle_srgb']}  "
              f"{'meets' if all(ok.values()) else 'FAILS ' + ','.join(k for k, v in ok.items() if not v)}  bands {bands(p)}", flush=True)


def choppy() -> None:
    """What a viewer could see as choppy, from the tape the engine plays (goldfish_engine.py tape): each fish's move and turn a frame, a "pop" where a frame's
    step is over four times the median of its eight neighbours (and over 0.05 cm or 0.5 degrees), the tail's and side fins' beats a second, and how the
    fish's own numbers (x, signed bytes) step: the share of frames where one jumps by more than two steps of 1/127."""
    head = json.loads((workspace() / "assets" / "goldfish" / "tape.json").read_text())
    d = np.fromfile(workspace() / "assets" / "goldfish" / "tape.bin", "<f4").reshape(head["frames"], len(head["who"]), head["wide"])
    d = d[head["warm"]:]
    for i in range(d.shape[1]):
        p, q = d[:, i, :3].astype(float), d[:, i, 3:7].astype(float)
        step = np.linalg.norm(np.diff(p, axis=0), axis=1)
        dot = np.abs(np.sum(q[1:] * q[:-1], axis=1)).clip(0, 1)
        turn = np.degrees(2 * np.arccos(dot))
        def pops(a, floor):
            from scipy.ndimage import median_filter
            m = median_filter(a, size=9, mode="nearest")
            return int(np.sum((a > 4 * m) & (a > floor)))
        ph, pe = d[:, i, 7].astype(float), d[:, i, 10].astype(float)
        beat = lambda a: np.sum(np.abs(np.diff(np.unwrap(a * 2 * np.pi)))) / (2 * np.pi) / (len(a) / 60)       # noqa: E731
        x = d[:, i, 15:].astype(float)
        jump = np.abs(np.diff(x, axis=0)) > 2.5 / 127
        print(f"fish {i} ({head['who'][i]['mesh'].rsplit('/', 1)[-1]}): move cm/frame middle {np.median(step):.3f} worst {step.max():.3f}, pops {pops(step, .05)}; "
              f"turn deg/frame middle {np.median(turn):.2f} worst {turn.max():.2f}, pops {pops(turn, .5)}; tail {beat(ph):.2f}/s, side fins {beat(pe):.2f}/s; "
              f"own numbers jumping >2 steps: {100 * jump.mean():.2f} % of frames x numbers, worst number {100 * jump.mean(0).max():.1f} %", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("sheet", "measure", "bands", "choppy"))
    ap.add_argument("args", nargs="*")
    ap.add_argument("--film", default="")
    ap.add_argument("--live", default="")
    ap.add_argument("--cols", type=int, default=0)
    a = ap.parse_args()
    if a.do == "sheet":
        sheet(a.args[0], a.args[1:], [f for f in a.film.split(",") if f], [n for n in a.live.split(",") if n], a.cols)
    elif a.do == "choppy":
        choppy()
    elif a.do == "measure":
        measure(a.args)
    else:
        for n in a.args:
            print(n, json.dumps(bands(still(n))))


if __name__ == "__main__":
    main()

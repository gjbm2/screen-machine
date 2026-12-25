"""The kelp forest's engine stills beside the film and beside a live scene, for the engine stage's rounds (aquarium/handover/wip/kelp/engine.md):

    python -m aquarium.tools.kelp_engine_look OUT.jpg FILM.png STILL[::label] ... [--live look_base_ocean_l] [--crop x0,y0,x1,y1]

One row: the film's frame, each still, then a live scene's still (<workspace>/renders/unreal/<name>/0000.png), each 640 x 360 with its label and
look_contrast's figures (1-99 stops / local rms / darkest 1%). --crop (fractions of the picture) adds a second row of the same crop of each, at twice
the size: the near column, a fish. A STILL may be a folder (its 0000.png) or a picture.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from aquarium.tools import look_contrast as lc
from aquarium.tools.common import renders

W, H = 640, 360


def _open(p: str) -> Image.Image:
    f = Path(p)
    if f.is_dir():
        f = f / "0000.png"
    return Image.open(f).convert("RGB")


def _figures(im: Image.Image) -> str:
    m = lc.measure_array(np.asarray(im, float))
    return f"{m['range_1_99']:.2f} / {m['local_rms']:.2f} / {m['p1']:.4f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("film")
    ap.add_argument("stills", nargs="+")
    ap.add_argument("--live", default="look_base_ocean_l")
    ap.add_argument("--crop", default="")
    a = ap.parse_args()
    items = [(a.film, "film 33:21")] + [tuple(s.split("::", 1)) if "::" in s else (s, Path(s).name) for s in a.stills]
    if a.live:
        items.append((str(renders() / "unreal" / a.live), a.live))
    pics = [(_open(p), lab) for p, lab in items]
    rows = 2 if a.crop else 1
    sheet = Image.new("RGB", (W * len(pics), (H + 22) * rows), (16, 16, 16))
    d = ImageDraw.Draw(sheet)
    for i, (im, lab) in enumerate(pics):
        sheet.paste(im.resize((W, H), Image.LANCZOS), (i * W, 0))
        d.text((i * W + 6, H + 4), f"{lab}   {_figures(im)}", fill=(235, 235, 235))
        if a.crop:
            x0, y0, x1, y1 = (float(v) for v in a.crop.split(","))
            c = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
            sheet.paste(c.resize((W, H), Image.LANCZOS), (i * W, H + 22))
    sheet.save(a.out, quality=90)
    print(a.out)


if __name__ == "__main__":
    main()

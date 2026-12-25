"""The terrarium's engine rounds: our stills laid beside the film's frames and the live scenes' stills, and the light-and-tone figures of each.

    P="aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_rounds"
    $P sheet OUT.jpg NAME[::crop] ... [--row]        # pictures in rows of three (or one row with --row), each labelled with its name; crop x0,y0,x1,y1 (fractions)
    $P measure NAME ...                              # look_contrast --check on <renders>/unreal/NAME/0000.png, and five bands from top to bottom

A NAME is a folder of <workspace>/renders/unreal/ (its 0000.png), or a path to a picture. "film" is the film's twelve frames' sheet, "film:k" its k-th frame
(0..11, in the sheet's order). Pictures and sheets stay outside the repo.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.tools.common import workspace

W = workspace()
FILM = W / "assets" / "terrarium" / "references" / "film-12-frames.jpg"
LIVE = {"reef": "look_base_reef", "jellies": "look_base_jellies_l", "ocean": "look_base_ocean_l", "bigtank": "look_base_bigtank_l"}


def film_frame(k: int) -> Image.Image:
    """The k-th of the film's twelve frames (4 across, 3 down, under a title band), cropped to the picture."""
    im = Image.open(FILM).convert("RGB")
    wd, ht = im.size
    cw, top = wd / 4, 52
    ch = (ht - top) / 3
    c, r = k % 4, k // 4
    return im.crop((int(c * cw + 4), int(top + r * ch + 2), int((c + 1) * cw - 4), int(top + r * ch + ch * 0.80)))


def picture(name: str) -> Image.Image:
    crop = None
    if "::" in name:
        name, c = name.split("::")
        crop = [float(v) for v in c.split(",")]
    if name.startswith("film:"):
        im = film_frame(int(name[5:]))
    elif name in LIVE:
        im = Image.open(W / "renders" / "unreal" / LIVE[name] / "0000.png").convert("RGB")
    elif Path(name).is_file():
        im = Image.open(name).convert("RGB")
    else:
        im = Image.open(W / "renders" / "unreal" / name / "0000.png").convert("RGB")
    if crop:
        wd, ht = im.size
        im = im.crop((int(crop[0] * wd), int(crop[1] * ht), int(crop[2] * wd), int(crop[3] * ht)))
    return im


def sheet(out: str, names: list[str], across: int = 3, cell: int = 860) -> None:
    font = ImageFont.load_default(size=22) if hasattr(ImageFont, "load_default") else None
    ims = []
    for n in names:
        im = picture(n)
        im = im.resize((cell, max(1, int(im.size[1] * cell / im.size[0]))), Image.LANCZOS)
        ims.append((n, im))
    rows = [ims[i:i + across] for i in range(0, len(ims), across)]
    hs = [max(im.size[1] for _, im in r) + 30 for r in rows]
    out_im = Image.new("RGB", (across * (cell + 6), sum(hs)), (16, 16, 16))
    y = 0
    for r, h in zip(rows, hs):
        for i, (n, im) in enumerate(r):
            out_im.paste(im, (i * (cell + 6), y + 30))
            ImageDraw.Draw(out_im).text((i * (cell + 6) + 6, y + 4), n, fill=(240, 240, 200), font=font)
        y += h
    out_im.save(out, quality=90)
    print(out, out_im.size)


def bands(name: str) -> list[float]:
    a = np.asarray(picture(name), float) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    y = lin @ np.array([0.2126, 0.7152, 0.0722])
    return [round(float(np.median(b)), 4) for b in np.array_split(y, 5, axis=0)]


def measure(names: list[str]) -> None:
    for n in names:
        p = n if Path(n).is_file() else str(W / "renders" / "unreal" / n / "0000.png")
        r = subprocess.run([sys.executable, "-m", "aquarium.tools.look_contrast", p, "--json", "--check"], capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
            j = j[0] if isinstance(j, list) else j
            keep = {k: j[k] for k in ("range_1_99", "local_rms", "p1", "p50", "p99", "middle_srgb", "warm_share") if k in j}
        except (json.JSONDecodeError, KeyError, IndexError):
            keep = {"out": r.stdout.strip()[-400:], "err": r.stderr.strip()[-400:]}
        print(n, "check", "PASS" if r.returncode == 0 else "FAIL", json.dumps(keep), "bands", bands(p))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("sheet", "measure"))
    ap.add_argument("args", nargs="+")
    ap.add_argument("--across", type=int, default=3)
    a = ap.parse_args()
    if a.do == "sheet":
        sheet(a.args[0], a.args[1:], a.across)
    else:
        measure(a.args)


if __name__ == "__main__":
    main()

"""The engine stage's sheets for the home reef: our stills from Unreal beside the film's frames and the live scenes' stills, in one picture.

    python -m aquarium.tools.home_reef_rounds OUT.jpg STILL [STILL ...] [--crop x0,y0,x1,y1] [--live reef,bigtank_l] [--film]

STILL is a folder name under <workspace>/renders/unreal/ (its 0000.png), or a path to a picture. --crop (0..1 of the picture) adds the same crop of each
still, enlarged, under it (the film is shot from 30 cm: its frames are compared with the anemone's crop). --film adds the film's sheet's first row's
three frames; --live the named live scenes' look_base_<name>/0000.png. Only reads pictures; nothing for the processor's gate (a few seconds).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

from aquarium.tools.common import workspace

W = 1280


def _pic(name: str) -> Image.Image:
    p = Path(name)
    if not p.is_file():
        p = workspace() / "renders" / "unreal" / name / "0000.png"
    return Image.open(p).convert("RGB")


def _row(ims, width):
    h = max(int(width / len(ims) * im.height / im.width) for im in ims)
    row = Image.new("RGB", (width, h), (12, 12, 12))
    x = 0
    for im in ims:
        w = width // len(ims)
        im = im.resize((w, int(w * im.height / im.width)), Image.LANCZOS)
        row.paste(im, (x, 0))
        x += w
    return row


def _label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 8 * len(text) + 10, 18), fill=(0, 0, 0))
    d.text((5, 3), text, fill=(255, 220, 160))
    return im


def sheet(out, stills, crop=None, live=(), film=False, width=2 * W):
    rows = [_row([_label(_pic(s), s) for s in stills], width)]
    if crop:
        x0, y0, x1, y1 = crop
        rows.append(_row([_label(_pic(s).crop((int(x0 * _pic(s).width), int(y0 * _pic(s).height), int(x1 * _pic(s).width), int(y1 * _pic(s).height))),
                                 s + " crop") for s in stills], width))
    if film:
        f = Image.open(workspace() / "assets" / "home-reef" / "references" / "film-sheet.jpg").convert("RGB")
        k = f.width / 2037.0                                            # the sheet's frames, as laid out (home-reef.md section 2)
        boxes = [(7, 83, 677, 459), (684, 83, 1353, 459), (1361, 83, 2030, 459), (7, 1407, 677, 1783)]
        rows.append(_row([_label(f.crop(tuple(int(v * k) for v in b)), "film") for b in boxes], width))
    if live:
        rows.append(_row([_label(_pic("look_base_" + n), "live " + n) for n in live], width))
    out_im = Image.new("RGB", (width, sum(r.height for r in rows) + 6 * len(rows)), (0, 0, 0))
    y = 0
    for r in rows:
        out_im.paste(r, (0, y))
        y += r.height + 6
    out_im.save(out, quality=90)
    print(out, out_im.size)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("stills", nargs="+")
    a.add_argument("--crop", default=None)
    a.add_argument("--live", default="")
    a.add_argument("--film", action="store_true")
    a.add_argument("--width", type=int, default=2 * W)
    o = a.parse_args()
    sheet(o.out, o.stills, tuple(float(v) for v in o.crop.split(",")) if o.crop else None, [n for n in o.live.split(",") if n], o.film, o.width)


if __name__ == "__main__":
    main()

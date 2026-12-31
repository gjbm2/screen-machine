"""The planted tanks' engine stills beside the film and beside a live scene, one picture to look at (aquarium/handover/wip/planted/engine.md).

    python -m aquarium.tools.planted_engine_sheet OUT.jpg ROW [ROW ...] [--w=840]
    python -m aquarium.tools.planted_engine_sheet round TAG SOUTH.png NORTH.png    # one round: copy, look_contrast --check, the sheet

``round`` copies both TVs' stills to <workspace>/assets/planted/engine/TAG/, runs look_contrast --check on each (figures to TAG/contrast.txt) and draws
TAG/sheet.jpg: the south TV beside the film's 1:12 and the live reef, the north beside Green Aqua's 1:05 and the live big tank (both film frames in engine/ref/).

A ROW is pictures joined by '+', each optionally 'path@label' and '::x0,y0,x1,y1' (fractions 0..1) for a crop. Each row is scaled to one height so
that every picture in it is --w wide at most; rows stack. Nothing is drawn on the pictures but a small label in the corner.
"""
from __future__ import annotations

import sys

from PIL import Image, ImageDraw


def _one(spec: str):
    label = ""
    if "@" in spec:
        spec, label = spec.split("@", 1)
    crop = None
    if "::" in spec:
        spec, c = spec.split("::", 1)
        crop = [float(v) for v in c.split(",")]
    im = Image.open(spec).convert("RGB")
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    return im, label


def sheet(out: str, rows: list[str], width: int = 840) -> None:
    made = []
    for row in rows:
        ims = [_one(s) for s in row.split("+")]
        h = min(int(width * im.size[1] / im.size[0]) for im, _ in ims)
        tiles = []
        for im, label in ims:
            w = int(im.size[0] * h / im.size[1])
            t = im.resize((w, h), Image.LANCZOS)
            if label:
                d = ImageDraw.Draw(t)
                d.rectangle((0, 0, 8 + 7 * len(label), 16), fill=(0, 0, 0))
                d.text((4, 2), label, fill=(255, 255, 255))
            tiles.append(t)
        r = Image.new("RGB", (sum(t.size[0] for t in tiles) + 6 * (len(tiles) - 1), h), (40, 40, 40))
        x = 0
        for t in tiles:
            r.paste(t, (x, 0))
            x += t.size[0] + 6
        made.append(r)
    W = max(r.size[0] for r in made)
    out_im = Image.new("RGB", (W, sum(r.size[1] for r in made) + 6 * (len(made) - 1)), (40, 40, 40))
    y = 0
    for r in made:
        out_im.paste(r, (0, y))
        y += r.size[1] + 6
    if out_im.size[0] > 2560:
        out_im = out_im.resize((2560, int(out_im.size[1] * 2560 / out_im.size[0])), Image.LANCZOS)
    out_im.save(out, quality=90)
    print(out, out_im.size)


def round_(tag: str, south: str, north: str) -> None:
    import shutil
    import subprocess
    from aquarium.tools.common import workspace
    W = workspace()
    d = W / "assets" / "planted" / "engine" / tag
    d.mkdir(parents=True, exist_ok=True)
    s, n = d / "south.png", d / "north.png"
    shutil.copy(south, s)
    shutil.copy(north, n)
    r = subprocess.run([sys.executable, "-m", "aquarium.tools.look_contrast", str(s), str(n), "--check"], capture_output=True, text=True)
    (d / "contrast.txt").write_text(r.stdout + r.stderr)
    print(r.stdout + r.stderr)
    ref, live = W / "assets" / "planted" / "engine" / "ref", W / "renders" / "unreal"
    sheet(str(d / "sheet.jpg"), [f"{s}@ours south+{ref / 'discus_1m12.jpg'}@film 1:12+{live / 'look_base_reef' / '0000.png'}@live reef",
                                 f"{n}@ours north+{ref / 'green_1m05.jpg'}@Green Aqua 1:05+{live / 'look_base_bigtank_l' / '0000.png'}@live big tank"], 900)


if __name__ == "__main__":
    if sys.argv[1:2] == ["round"]:
        round_(*sys.argv[2:5])
        sys.exit()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    w = next((int(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--w=")), 840)
    sheet(args[0], args[1:], w)

"""The engine stage's sheet for a round of looking: Unreal's stills of the penguins' windows above the film's frames and stills of the live scenes,
and the platform's light-and-tone figures for each (aquarium/tools/look_contrast.py), whole and inside the glass.

    python -m aquarium.tools.penguins_rounds OUT.jpg STILL [STILL ...] [--film 07,09] [--live ocean_l,reef] [--width 2560]

STILL is a render's name under <workspace>/renders/unreal/ (its 0000.png) or a path. The film's frames are the view's twelve
(<workspace>/assets/penguins/references/film/frames/, by their number); the live stills are look_base_<name>. Reference frames stay out of the repo:
the sheet is written where OUT says (a scratch folder).

The glass's square: the largest square inside the round glass as the standing eye sees it (scene file: eye, window), so the figures of the
water are not the dark wall's.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from aquarium.tools import look_contrast as LC
from aquarium.tools.common import workspace

REPO = Path(__file__).resolve().parents[2]
TV = (1.65, 1.65 * 9 / 16)


def glass_box(w: int, h: int) -> tuple[int, int, int, int]:
    """The largest square inside the glass's circle, in pixels of a w x h picture of one TV."""
    f = json.loads((REPO / "aquarium/scene/penguins.json").read_text())
    eye, win = f["eye"], f["window"]
    k = eye["back"] / (eye["back"] + win["rim_deep"])                       # the glass seen on the TV's plane
    below = win["ring_top"] + win["ring"] / 2 - TV[1] / 2                    # the opening's middle below the TV's
    cy = TV[1] / 2 + eye["drop"] + (below - eye["drop"]) * k                 # from the TV's top, m
    r = win["glass"] / 2 * k / 2 ** .5
    px = h / TV[1]
    return int(w / 2 - r * px), int((cy - r) * px), int(w / 2 + r * px), int(min(TV[1], cy + r) * px)


def picture(name: str) -> Path:
    p = Path(name)
    return p if p.suffix else workspace() / "renders" / "unreal" / name / "0000.png"


def figures(path: Path, box=None) -> str:
    m = LC.measure(str(path), box)
    ok = all(LC.check(m).values())
    return "%.2f st  local %.2f  p1 %.4f  mid %s %s" % (m["range_1_99"], m["local_rms"], m["p1"], ",".join(str(int(v)) for v in m["middle_srgb"]), "ok" if ok else "FAILS")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("stills", nargs="+")
    ap.add_argument("--film", default="07")
    ap.add_argument("--live", default="ocean_l,reef")
    ap.add_argument("--width", type=int, default=2560)
    a = ap.parse_args(argv)
    frames = workspace() / "assets/penguins/references/film/frames"
    rows = [[(picture(s), s, True) for s in a.stills]]
    rows.append([(next(frames.glob(n + "_*.jpg")), "film " + n, False) for n in a.film.split(",") if n] +
                [(picture("look_base_" + n), "live " + n, False) for n in a.live.split(",") if n])
    cols = max(len(r) for r in rows)
    cw = a.width // cols
    chh = cw * 9 // 16
    font = ImageFont.load_default(size=max(14, cw // 45))
    sheet = Image.new("RGB", (cw * cols, (chh + 50) * len(rows)), (16, 16, 16))
    d = ImageDraw.Draw(sheet)
    for j, row in enumerate(rows):
        for i, (p, label, ours) in enumerate(row):
            im = Image.open(p).convert("RGB")
            text = "%s   whole: %s" % (label, figures(p))
            if ours:
                text += "\nglass: " + figures(p, glass_box(*im.size))
                print(label, "glass box", glass_box(*im.size))
            print(text.replace("\n", "   "))
            sheet.paste(im.resize((cw, chh)), (i * cw, j * (chh + 50)))
            d.multiline_text((i * cw + 6, j * (chh + 50) + chh + 4), text, fill=(230, 230, 230), font=font)
    sheet.save(a.out, quality=90)
    print(a.out)


if __name__ == "__main__":
    main()

"""A round's sheet for the tank shell in the engine: Unreal's still, whole and in crops, under the real photograph and the film's frame that it should match.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_rounds --tag r1 tank=tank_shell_south spots=tank_shell_north air=tank_shell_terr_south

A pair is setting=folder under <workspace>/renders/unreal/. The sheet: <workspace>/renders/tank_shell/rounds/engine_<setting>_<tag>.jpg. It also prints how
bright each part of ours is beside the same part of the photograph (0..255, what the eye sees), which is what the lamps' strength is set by.
"""
from __future__ import annotations

import argparse

import numpy as np

from aquarium.tools import tank_shell_motion as M
from aquarium.tools.common import renders, workspace

PHOTOS = {"tank": ("B1", "the surface from below"), "spots": ("B12", "small lamps, dark back"), "air": ("C1", "air over water")}
FILM = {"tank": ("tank", 0), "spots": ("tank", 1), "air": ("terrarium", 0)}
# the telling parts, as shares of our picture: a title and x0, y0, x1, y1
PARTS = {"tank": [("the mirror under the surface", (0.25, 0.0, 0.75, 0.25)), ("an end and its corner", (0.72, 0.0, 1.0, 0.45)), ("the bed at the glass", (0.0, 0.75, 0.5, 1.0))],
         "spots": [("the mirror under the surface", (0.25, 0.0, 0.75, 0.25)), ("an end and its corner", (0.72, 0.0, 1.0, 0.45)), ("the light on the bed", (0.4, 0.75, 0.9, 1.0))],
         "air": [("the pool's top", (0.2, 0.55, 0.7, 0.80)), ("an end and its corner", (0.75, 0.5, 1.0, 1.0)), ("under the line", (0.0, 0.62, 0.5, 1.0))]}


def photo(which: str, width: int):
    """The photograph, cut to the inside of its glass (`photo_boxes` in the references' cut.json, as shares)."""
    import json
    from PIL import Image
    d = workspace() / "assets" / "tank-shell" / "references"
    row = json.loads((d / "cut.json").read_text())[PHOTOS[which][0]]
    im = Image.open(d / "photos" / row["file"]).convert("RGB")
    return M.cut(im, row["box"], width)


def ours(name: str):
    from PIL import Image
    made = sorted((renders() / "unreal" / name).glob("*.png"))
    if not made:
        raise SystemExit(f"no picture in {renders() / 'unreal' / name}")
    return Image.open(made[0]).convert("RGB")


def bright(im) -> str:
    a = np.asarray(im.convert("L"), float)
    h, w = a.shape
    rows = [a[int(y0 * h):int(y1 * h), int(.15 * w):int(.85 * w)].mean() for y0, y1 in ((0, .12), (.15, .3), (.4, .55), (.65, .78), (.88, .97))]
    return " ".join(f"{v:4.0f}" for v in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pairs", nargs="+", metavar="SETTING=FOLDER")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    for pair in a.pairs:
        which, name = pair.split("=", 1)
        mine, real = ours(name), photo(which, 960)
        kind, i = FILM[which]
        film = M.grab(kind, i, 1, 1.0, 960)[0]
        whole = M.cut(mine, (0, 0, 1, 1), 960)
        rows = [[M.label(real, f"PHOTOGRAPH {PHOTOS[which][0]}: {PHOTOS[which][1]}"), M.label(film, f"FILM: {M.FILMS[kind][i][3]}")],
                [M.label(whole, f"OURS, Unreal: {name}")]]
        parts = [M.label(M.cut(mine, box, 640), title) for title, box in PARTS[which]]
        rows[1].append(parts[0])
        rows.append(parts[1:])
        d = M.out_dir() / "rounds"
        d.mkdir(parents=True, exist_ok=True)
        M.stack(rows, d / f"engine_{which}_{a.tag or name}.jpg")
        print("brightness from top to bottom (surface, high wall, wall, low wall, bed): photograph", bright(real), "| film", bright(film), "| ours", bright(mine))


if __name__ == "__main__":
    main()

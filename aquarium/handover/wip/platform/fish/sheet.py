"""The proof fish beside their photographs, each at the photograph's own scale: aquarium/tools/builder_cpu.sh python aquarium/handover/wip/platform/fish/sheet.py OUT.jpg [kind ...]
The pictures go to the scratch folder or the workspace, never into the repo."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[5]))
from aquarium.tools import scene_fish as F                                     # noqa: E402
from aquarium.tools.common import workspace                                    # noqa: E402

# file, snout and tail tip (pixels), the credit
PHOTOS = {"lab": ("cichlid/references/photos/318_yellow-lab.jpg", (150, 255), (772, 366), False, "Mike Peel, CC BY-SA 4.0"),
          "cardinal": ("planted/references/photos/raw/tetra_038.jpg", (48, 378), (885, 394), False, "CHUCAO, CC BY-SA 3.0"),
          "goldfish": ("goldfish/references/photos/fantail_005.jpg", (282, 427), (935, 20), False, "fantail_005"),
          "clownfish": ("home-reef/references/photos/clownfish_20.jpg", (238, 185), (992, 590), False, "ditchingit, CC BY-SA")}
FLOATING = (.1, .35, 0, .25, .35, (.25, .25, 0), (0, 0))
TURNING = (.6, .5, .8, .10, .9, (1, -1, .2), (.2, 0))


def straight(name, w, h):
    """The photograph turned and scaled so that the snout and the tail's tip lie where the drawing has them."""
    f, a, b, flip, _ = PHOTOS[name]
    im = np.asarray(Image.open(workspace() / "assets" / f).convert("RGB"), float)
    a, d = np.array(a, float), np.array(b, float) - np.array(a, float)
    up = np.array([d[1], -d[0]]) * (-1 if flip else 1)
    X, Y = np.meshgrid(np.linspace(-.05, 1.05, w), np.linspace(.55, -.55, h) * h / w)
    P = a + X[..., None] * d + Y[..., None] * up * (1.1 / 1.1)
    return np.stack([map_coordinates(im[..., k], [P[..., 1], P[..., 0]], order=1, cval=0) for k in range(3)], -1).astype(np.uint8)


def row(name, w=560, h=400):
    kind = getattr(__import__("kinds"), name)
    fish, L = F.build(kind), kind.length * 100
    mid = (-(.5 - fish.numbers["Body"][0]) * L, 0, 0)
    side = F.picture(fish, (w, h), state=FLOATING, view=(90, 0), fill=(1.1 * L,), centre=mid)
    cells = [straight(name, w, h) if PHOTOS.get(name) else np.zeros((h, w, 3), np.uint8), side]
    cells += [F.picture(fish, (w, h), state=s, view=v) for s, v in ((FLOATING, (35, 6)), (FLOATING, (3, 3)), (TURNING, (75, 60)), (TURNING, (140, -20)))]
    n = int(L * 1.15 / .043)                                                   # and in the photograph's corner as a TV shows it: 0.43 mm a pixel
    m = n * 5 // 8
    cells[0][h - m:, :n] = F.picture(fish, (n, m), state=FLOATING, view=(90, 0), fill=(1.15 * L,), centre=mid, ss=4)
    r = Image.fromarray(np.concatenate([np.concatenate(cells[:3], 1), np.concatenate(cells[3:], 1)]))
    d = ImageDraw.Draw(r)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    credit = PHOTOS[name][4] if PHOTOS.get(name) else ""
    for i, t in enumerate((f"photograph: {credit}", f"{name}, drawn, {L:.1f} cm", "three-quarter", "head on", "turning, from above", "turning, from behind")):
        d.text((8 + (i % 3) * w, 6 + (i // 3) * h), t, fill=(255, 255, 160), font=font)
    return np.asarray(r)


def silver(name, w=420, h=260, rolls=(-40, -20, 0, 20, 40)):
    """The same fish rolled under the lamp: what is silver in it should go from the tank's dimness to a flash; what is paint should hardly change."""
    fish = F.build(getattr(__import__("kinds"), name))
    return np.concatenate([F.picture(fish, (w, h), state=FLOATING, roll=r) for r in rolls], 1)


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parent))
    if sys.argv[2:3] == ["silver"]:
        Image.fromarray(np.concatenate([silver(n) for n in sys.argv[3:]])).save(sys.argv[1], quality=90)
        sys.exit()
    for n in sys.argv[2:] or list(PHOTOS):
        out = Path(sys.argv[1]).with_name(f"{Path(sys.argv[1]).stem}_{n}.jpg")
        Image.fromarray(row(n)).save(out, quality=90)
        print("wrote", out, flush=True)

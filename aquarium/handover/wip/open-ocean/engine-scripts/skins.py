"""The real moments under other skins: how patchy is the school? tries.jpg, and a number for each: the scatter between places 40 cm wide against that inside them."""
import sys, numpy as np
from PIL import Image, ImageDraw
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as O, open_ocean_engine as E, scene_glb as G
OUT = "/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"
kept, w, h, tiles = E.kept(), 640, 360, []
for tag, skin in [("as is", {}), ("curve .5", {"OF_CURVE": .5}), ("curve .3", {"OF_CURVE": .3}), ("curve .3 tilt .1", {"OF_CURVE": .3, "OF_TILT": .1}), ("curve .15 tilt .1", {"OF_CURVE": .15, "OF_TILT": .1})]:
    old = dict(O.SKIN); O.SKIN.update(skin); sea = O.Sea("open-ocean")
    for m, scr in (("b", "south-screen"), ("c", "north-screen"), ("d", "south-screen")):
        f = panes.panes(**G.eye(G.scene_file(E.VIEW)))[scr]; eye, gl = f["eye"], f["eye"][2] - f["mid"][2]
        r = np.array([a["row"] for a in kept[m] if "Sardine" in a["mesh"]])
        p, ax = np.stack([r[:, 1], r[:, 2], -r[:, 0]], 1) / 100, O.axes(*np.radians([r[:, 4], r[:, 3], r[:, 5]]))
        pic = O.picture(p, ax, r[:, 6] * .18, eye, (w, h), tan_half=f["width"] / 2 / gl, shift=((f["mid"][0] - eye[0]) / gl, (f["mid"][1] - eye[1]) / gl), phase=r[:, 7], amp=r[:, 9], bend=r[:, 11], seed=r[:, 17], shade=r[:, 15], light=sea, glass=gl)
        l = pic @ [.2126, .7152, .0722]; q = l[:h//24*24, :w//20*20].reshape(h//24, 24, w//20, 20)
        im = Image.fromarray(O.srgb(pic)); ImageDraw.Draw(im).text((8, 8), f"{m} {tag}  between {q.mean((1,3)).std():.3f} inside {q.std((1,3)).mean():.3f}", fill="white")
        tiles.append(im)
    O.SKIN.clear(); O.SKIN.update(old)
s = Image.new("RGB", (3*w, len(tiles)//3*h))
for k, i in enumerate(tiles): s.paste(i, (k%3*w, k//3*h))
s.save(OUT + "tries.jpg", quality=93)

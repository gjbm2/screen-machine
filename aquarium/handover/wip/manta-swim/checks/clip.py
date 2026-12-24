"""One run of the whole tank filmed twice over the same seconds: from above (the whole room, to scale, with where each manta has been) and through a TV.
Usage: clip.py seed from to out_above.mp4 out_tv.mp4 [pane=south-screen]      SCENE=path of a scene; GAINS as the others."""
import json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from aquarium.service.world import bigtank
from aquarium.tools import bigtank_film as F, bigtank_manta_swim as MS, bigtank_tank as T
if os.environ.get("GAINS"): MS._GAINS.update(json.load(open(os.environ["GAINS"])))
seed, first, last, above, tv = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
panes, floor = T.panes(); name = sys.argv[6] if len(sys.argv) > 6 else "south-screen"; pane = panes[name]
w = bigtank.World(None, seed, F.views(panes), propel="shark,manta", **({"scene": Path(os.environ["SCENE"])} if os.environ.get("SCENE") else {}))
water = next(x for x in w.waters if hasattr(x, "wings")); 
x0, x1, back = water.mantas[0].room
size = (960, 960); px = 900 / max(x1 - x0, -back); FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
at = lambda q: [(size[0] / 2 + (u - (x0 + x1) / 2) * px, 925 + v * px) for u, v in np.asarray(q)[:, [0, 2]]]
fa, ft = F.Film(above, size), F.Film(tv); skins, trail = {}, [[] for _ in water.mantas]
COL = ((250, 190, 90), (120, 215, 250))
for i in range(int(last * F.FPS) + 1):
    while w.t < i / F.FPS: w.step()
    for k, m in enumerate(water.mantas): trail[k].append((m.pos[0], 0, m.pos[2]))
    if i < first * F.FPS: continue
    im = Image.new("RGB", size, (8, 40, 74)); d = ImageDraw.Draw(im)
    d.rectangle([at([(x0, 0, back)])[0], at([(x1, 0, 0)])[0]], fill=(13, 56, 96), outline=(90, 130, 160))
    for p in panes.values():
        d.line(at([(p["mid"][0] - p["width"] / 2, 0, .12), (p["mid"][0] + p["width"] / 2, 0, .12)]), fill=(255, 255, 255), width=6)
    things = []
    for a, k in zip(w.animals, w.kind):
        if a.kind not in skins: skins[a.kind] = F.skin_for(k["make"], a.kind)
        things.append((skins[a.kind], a.body(skins[a.kind].mesh["points"]), a.A))
    for k, m in enumerate(water.mantas):
        d.line(at(trail[k][-int(25 * F.FPS):]), fill=tuple(c // 2 for c in COL[k % 2]), width=2)
        d.text((14, 8 + 22 * k), "%.1f m manta: %.2f m/s, leaning %2.0f, %s" % (m.span, m.speed, abs(np.degrees(m.bank)), "resting" if m.held > .5 else "beating"), fill=COL[k % 2], font=FONT)
    d.text((size[0] - 330, 8), "from above: %.1f by %.1f m, %3.0f s" % (x1 - x0, -back, i / F.FPS - first), fill=(220, 230, 235), font=FONT)
    im = np.array(im)
    for n in np.argsort([a.pos[1] for a in w.animals]):                      # each animal as its own skin's points, the higher over the lower
        a, P = w.animals[n], things[n][1]
        col = np.array(COL[water.mantas.index(a) % 2] if a in water.mantas else (95, 135, 160)); o = np.argsort(P[:, 1])
        u, v = (size[0] / 2 + (P[o, 0] - (x0 + x1) / 2) * px).astype(int), (925 + P[o, 2] * px).astype(int); ok = (u >= 0) & (u < size[0]) & (v >= 0) & (v < size[1])
        lit = .55 + .45 * np.clip((P[o, 1] - a.pos[1]) / .5 + .5, 0, 1)
        im[v[ok], u[ok]] = (col * lit[ok, None]).astype(np.uint8)
    fa.add(im)
    pic = F.picture(things, pane, i / F.FPS, floor); ft.add(pic)
    if i % 120 == 0: print("%.0f s" % (i / F.FPS), flush=True)
fa.close(); ft.close()

"""One animal close by, a picture every so often: does it fuss? python close.py cast[:seed] FROM ANIMAL [every s] [lengths across] [do]   -> <workspace>/platform/life/close_*.png
With `do`, it waits for the first animal after FROM that takes up that habit (ANIMAL -1: any)."""
import sys
sys.path[:0] = ["aquarium/handover/wip/platform/life", "aquarium/handover/wip/platform"]
import numpy as np
from PIL import Image, ImageDraw
import real, film, fins_show as FS
from aquarium.tools import scene_film as F, common
cast, seed = (sys.argv[1].split(":") + ["1"])[:2]
start, i, every, wide = float(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else .25, float(sys.argv[5]) if len(sys.argv) > 5 else 4.0
do = sys.argv[6] if len(sys.argv) > 6 else None
w = real.World(cast, int(seed))
b, l = w.b, w.life
while w.t < start:
    w.step()
if do:
    was = list(l.on)
    while w.t < start + 200:
        w.step()
        new = [k for k in range(l.n) if l.on[k] == do and was[k] != do and (i < 0 or k == i)]
        was = list(l.on)
        if new:
            i = new[0]
            break
mesh = [FS.Mesh({**g.row, "name": real.BODY[g.row["name"]]}, real.BODY[g.row["name"]] == "ryukin") for g in b.groups]
skins = [F.Plain(np.zeros((len(mesh[k].colours), 3)), mesh[k].faces, mesh[k].colours / .3 * .6 * np.array(film.HUE[b.groups[k].row["name"]])) for k in b.kind]
best, still = None, film.set_things(w.S)
from aquarium.service.world import life_core as C
for yaw in np.radians([0, 30, -30, 60, -60, 90, -90]):                          # a camera that nothing hides: from the front if it can be
    for up in (.2, .6):
        way = np.array([np.sin(yaw) * np.cos(up), np.sin(up), np.cos(yaw) * np.cos(up)])
        if C.clear_way(b.X[i] + way * .12, (b.X[i] + way * .9)[None], .02, 0, w.S)[0] or best is None:
            best = best if best and best[2] else (np.degrees(yaw), np.degrees(up), C.clear_way(b.X[i] + way * .12, (b.X[i] + way * .5)[None], .02, 0, w.S)[0])
shot = FS.Shot(b.X[i].copy(), wide * w.L[i], best[0], best[1], size=(480, 270), away=2.5)
sheet = Image.new("RGB", (4 * 480, 5 * 270))
for k in range(20):
    p = Image.fromarray(shot.picture(still + [(skins[j], mesh[b.kind[j]].points(b, j), b.R[j]) for j in range(b.n)], 1))
    ImageDraw.Draw(p).text((6, 4), f"{w.t - start:.2f} s  {i} {l.name[i]} {l.on[i]} {l.mem[i].get('stage', '')} nose {np.degrees(np.arcsin(l.fwd[i, 1])):.0f}", fill=(255, 255, 255))
    sheet.paste(p, (k % 4 * 480, k // 4 * 270))
    for _ in range(int(every * 60)):
        w.step()
out = common.workspace() / "platform" / "life" / f"close_{cast}_{seed}_{start:.0f}_{i}{'_' + do if do else ''}.png"
sheet.save(out)
print(out)

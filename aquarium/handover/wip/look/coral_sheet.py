"""Every coral alone and close, in the reef's own water and light: contact sheets with names.

    SM_DEPLOYMENT=<id> PYTHONPATH=. OMP_NUM_THREADS=1 taskset -c 14-19 nice -n 19 flock /tmp/aquarium-unreal.lock ~/.venvs/sm-aquarium/bin/python \
        aquarium/handover/wip/look/coral_sheet.py <name> [kind or mesh, ...] [--px-per-m 1050]

It builds a second level (/Game/Aquarium/Look/Reef) with the materials as they stand, renders sheets of 2560 x 1440 into
<workspace>/renders/unreal/<name>_<n>/ (labelled copies: <name>_<n>.jpg beside them), and opens the reef's level again. Each coral has its
own size and a tint the layout gives its kind. 1050 pixels a metre is how a 4K screen shows a coral half a metre behind the glass.
"""
import argparse
import json
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import assets, renders, win
from aquarium.tools.layout import glb_bounds

W, H, AT = 2560, 1440, 1.5                       # the sheet, and how far behind the glass the corals stand

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("which", nargs="*")
ap.add_argument("--px-per-m", type=float, default=1050)
ap.add_argument("--percent", type=float, default=100)
ap.add_argument("--turn", type=float, default=0)
a = ap.parse_args()

sc = ur.prepare()
reef = json.loads((ur.workspace() / ur.draft("scene") / "reef.json").read_text())["objects"]
tints, kinds, files = {}, {}, {}
for o in reef:
    if o["role"] in ("coral", "recruit", "rubble"):
        n = o["asset"].rsplit("/", 1)[1][:-4]
        kinds[n], files[n] = o["kind"], o["asset"]
        tints.setdefault(n, []).append((*o["tint"], *o["accent"], o.get("dead", .03)))
names = [n for n in files if not a.which or n in a.which or kinds[n] in a.which]
box = {n: glb_bounds(assets() / files[n]) for n in names}
names.sort(key=lambda n: (kinds[n] != "table", -(box[n][1] - box[n][0])[1] // .12, kinds[n], n))

w, h = W / a.px_per_m, H / a.px_per_m            # what the sheet covers at the corals' distance
sheets, x, y, row = [[]], 0.0, 0.0, 0.0
for n in names:
    lo, hi = box[n]
    bw, bh = max((hi - lo)[0], (hi - lo)[2]) + .03, (hi - lo)[1] + .05
    if x + bw > w and x > 0:
        x, y, row = 0.0, y + row, 0.0
    if y + bh > h and y > 0:
        sheets.append([])
        x = y = row = 0.0
    sheets[-1].append((n, x + bw / 2 - w / 2, h / 2 - y - bh + .02 - lo[1]))
    x, row = x + bw, max(row, bh)

eye = 2.9
k = eye / (eye + AT)
view = {"eye": [0, .45, eye], "ll": [-w / 2 * k, 0, 0], "lr": [w / 2 * k, 0, 0], "ul": [-w / 2 * k, 0, 0]}
top, low = .45 + (h / 2 - .45) * k, .45 + (-h / 2 - .45) * k
view["ll"][1] = view["lr"][1] = low
view["ul"][1] = top
cam = ur.camera(view)
ok = True
for i, sheet in enumerate(sheets):
    out = renders() / "unreal" / f"{a.name}_{i}"
    out.mkdir(parents=True, exist_ok=True)
    for f in [*out.glob("*.png"), out / "done.txt"]:
        f.unlink(missing_ok=True)
    rows = {n: [AT * 100, x * 100, y * 100, 0, a.turn, 0, 1, *tints[n][len(tints[n]) // 2]] for n, x, y in sheet}
    body = f"""
import unreal, aq_level, aq_render
L = '/Game/Aquarium/Look/Reef'
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level(L) if aq_lib.eal.does_asset_exist(L) else les.new_level(L)
assert unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith(L)
st = aq_level.Stage()
st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
rows = {rows!r}
for n, r in rows.items():
    m = sc['meshes'][n]
    st.instanced(n, aq_lib.eal.load_asset('%s/%s/%s' % (aq_lib.ROOT, m['folder'], n)), [r], 7)
aq_level.water(st); aq_level.light(st, sc['sun']); aq_level.post(st); aq_level.camera(st, {cam!r})
les.save_current_level()
aq_render.LEVEL = L
aq_render.render(r'{win(out)}', {W}, {H}, 1, 60, 60, {a.percent}, 'beauty', None, False)"""
    with ur.gpu_lock():
        t0 = time.time()
        ok = us.session(body) and ok
        while ok and not (out / "done.txt").exists() and time.time() - t0 < 1200:
            time.sleep(.5)
    f = next(iter(out.glob("*.png")), None)
    if not f:
        ok = False
        break
    im = Image.open(f).convert("RGB")
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    for n, x, y in sheet:
        d.text(((x + w / 2) * a.px_per_m, (h / 2 - y - box[n][0][1]) * a.px_per_m + 4), n, fill=(255, 255, 255), font=font, anchor="ma")
    im.save(out.parent / f"{a.name}_{i}.jpg", quality=92)
    print(out.parent / f"{a.name}_{i}.jpg", ", ".join(n for n, *_ in sheet), f"{time.time() - t0:.0f}s", flush=True)
time.sleep(1)
us.session("import unreal\nunreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/Aquarium/Reef')")
sys.exit(0 if ok else 1)

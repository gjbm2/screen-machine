"""The scene's script without Unreal, with a small made-up recording and moment. `--compile`: every shader through dxc."""
import json, sys
from aquarium.tools import unreal_dry as D
u, rec = D.stand_in()
ed = u.get_editor_subsystem.return_value
ed.get_num_uv_channels.return_value = 2
m = D.load("aq_open_ocean", rec)
from types import SimpleNamespace as N
sizes=[]; ed.set_lod_screen_sizes.side_effect=lambda sm,x: (sizes.__setitem__(slice(None),x),True)[1]; ed.get_lod_screen_sizes.side_effect=lambda sm: list(sizes)
_load=m.eal.load_asset.side_effect or (lambda p: m.eal.load_asset.return_value)
def _with(p):
    a=_load(p)
    try: a.get_bounds.return_value=N(box_extent=N(x=73.,y=65.,z=66.))
    except AttributeError: pass
    return a
m.eal.load_asset.side_effect=_with
import aq_scene
real = aq_scene.FROM_HERE
def read(view, file):
    if file == "open-ocean.json":
        d = real(view, file)
        d["numbers"]["tape"] = d["numbers"].get("tape") or dict(wide=4096, rows=7, frames=240, rate=30, reach_cm=500.0, fish=[[0, 0, 0, i, 1.0, .5] for i in range(5)], sharks=[[0, 0, 0, 10, 2.3, .5]])
        d["textures"].setdefault("T_OpenOcean_Tape", {"stamp": "x", "file": "x", "kind": "hdr"})
        return d
    if file == "moment.json":
        try: return real(view, file)
        except RuntimeError: return {"animals": [{"mesh": "/Game/Aquarium/OpenOcean/SM_OpenOcean_Whaler", "row": [0.0]*25}]}
    return real(view, file)
aq_scene.FROM_HERE = read
D.load("aq_materials", rec).collection({"colour": [1, .97, .92], "to_sun": [0, 0, 1]})
m.bring()
for call in open("/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/calls.txt"):          # exactly as the queue will be given them: from outside the module
    c = call.strip().replace("{out}", repr(str(rec.tmp))).replace("{w}", "1920").replace("{h}", "1080"); exec("m." + c, {"m": m}); print("called", c[:60])
assert all(x.rsplit('/',1)[-1]==m.S.name for x in (m.LIVE,m.TRIAL)),'a level whose name is not the scene\'s: the still driver cannot open it'
m.leave()
wrong = D.report(rec) + (D.compile_nodes(rec) if "--compile" in sys.argv else 0)
print("dry:", "clean" if not wrong else wrong); print("\n".join(rec.logs[-25:]))

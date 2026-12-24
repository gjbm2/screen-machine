"""The scene's script without Unreal, with a small made-up recording and moment. `--compile`: every shader through dxc."""
import json, sys
from aquarium.tools import unreal_dry as D
u, rec = D.stand_in()
ed = u.get_editor_subsystem.return_value
ed.get_num_uv_channels.return_value = 2
m = D.load("aq_open_ocean", rec)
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
m.bring(); m.materials(); m.materials(["sardine_tape", "whaler_tape"])
m.level("south-screen", "moment", look={"OF_CURVE": .4}); m.still(str(rec.tmp)); m.level("north-screen", "tape"); m.clip(str(rec.tmp), frames=5); m.leave()
wrong = D.report(rec) + (D.compile_nodes(rec) if "--compile" in sys.argv else 0)
print("dry:", "clean" if not wrong else wrong); print("\n".join(rec.logs[-25:]))

"""What Unreal is to bring in for the penguins: checks every mesh and map that penguins_bird.py and penguins_window.py have written, and writes
<workspace>/assets/penguins/penguins.json for the scene's script (platform/scene-script.md).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_spec
"""
from __future__ import annotations

from aquarium.service.world import base
from aquarium.tools import scene_glb as G

ROCKS = ("StackA", "StackB", "BoulderA", "BoulderB", "HumpA", "HumpB")
SET_MAPS = ("WallLeft", "WallRight", "Rim", "Stone", "Floor")


def write():
    sc = base.read("penguins")
    # a bird's four looks are its four skins; the levels: a bird 1 m behind the glass is a third of the TV high
    meshes = {"SM_Penguins_Humboldt": dict(material="Bird_A", uv_sets=3, looks={1: "Bird_B", 2: "Bird_C", 3: "Bird_Young"},
                                           lods=[("SM_Penguins_Humboldt_L1.glb", .20), ("SM_Penguins_Humboldt_L2.glb", .06)]),
              "SM_Penguins_Wall_Left": dict(material="Wall_Left"), "SM_Penguins_Wall_Right": dict(material="Wall_Right"), "SM_Penguins_Rim": dict(material="Rim"),
              "SM_Penguins_Floor": dict(material="Floor"), "SM_Penguins_Grille": dict(material="Iron"), "SM_Penguins_Inlet": dict(material="Iron"), "SM_Penguins_Leaf": dict(material="Leaf")}
    meshes |= {f"SM_Penguins_Rock_{r}": dict(material="Stone", lods=[(f"SM_Penguins_Rock_{r}_L1.glb", .12)]) for r in ROCKS}
    maps = {f"T_Penguins_Body_{k}_C": (f"T_Penguins_Body_{k}_C.png", "color") for k in ("A", "B", "C", "Young")}
    maps |= {"T_Penguins_Limbs_C": ("T_Penguins_Limbs_C.png", "color")}
    maps |= {f"T_Penguins_{k}_N": (f"T_Penguins_{k}_N.png", "normal") for k in ("Body", "Limbs")} | {f"T_Penguins_{k}_M": (f"T_Penguins_{k}_M.png", "mask") for k in ("Body", "Limbs")}
    for k in SET_MAPS:
        edge = ("clamp",) if k.startswith("Wall") else ()
        maps |= {f"T_Penguins_{k}_{c}": (f"T_Penguins_{k}_{c}.png", kind, *edge) for c, kind in (("C", "color"), ("N", "normal"), ("M", "mask"))}
    first = [G.pose("SM_Penguins_Humboldt", at=(-1.6, 1.5, -1.6), length=1.0, yaw=80, k=(0, .1, 0), x=(-.25, -.35, .5, 0, 0, -.25, -.35, .5, 0, 0, .1, .1, .4, .4, .5)),
             G.pose("SM_Penguins_Humboldt", at=(1.7, 1.45, -1.9), length=1.0, yaw=-70, k=(0, .1, 0), x=(-.5, -.6, .8, 0, 0, -.5, -.6, .8, 0, 0, .1, .1, .3, .3, .2), variant=1)]
    return G.write_spec("penguins", meshes, maps, numbers={"window": sc["window"], "set": sc["set"]}, poses={"first": first})


if __name__ == "__main__":
    write()

"""What Unreal is to bring in for the penguins: checks every mesh and map that penguins_bird.py and penguins_window.py have written, and writes
<workspace>/assets/penguins/penguins.json for the scene's script (platform/scene-script.md).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_spec
"""
from __future__ import annotations

from aquarium.service.world import base
from aquarium.tools import scene_glb as G

SET_MAPS = ("Stone", "Floor")


def placed() -> dict:
    """Where each piece of the set stands (the room's metres: x right, y up, z toward the viewer; each mesh at its own origin): {mesh: [[x, y, z(, size, yaw)], ...]}.
    The scene's script reads it from the spec and never works a place out for itself."""
    import numpy as np
    from aquarium.tools import penguins_sketch as K
    from aquarium.tools import penguins_window as W
    pool, out = W.the_pool(), {}
    for name in ("south-screen", "north-screen"):
        mid = K.panes()[0][name]["mid"]
        out.setdefault("SM_Penguins_Leaf", []).append([float(mid[0]) + .35, float(pool.top) - .012, -(pool.deep + 1.6)])       # one before each window
    out["SM_Penguins_Floor"] = [[0.0, 0.0, 0.0]]
    for r, (at, _) in zip(K.SCENE["set"]["rocks"], pool.rocks):
        out.setdefault(f"SM_Penguins_Rock_{r['shape']}", []).append([float(at[0]), float(pool.floor(at[:1], at[2:])[0]), float(at[2]), float(r.get("size", 1.0)), float(r.get("yaw", 0.0))])
    x, z = (K.GRILLE[0] + K.GRILLE[1]) / 2, -(pool.deep + (K.GRILLE[2] + K.GRILLE[3]) / 2)
    out["SM_Penguins_Grille"] = [[float(x), float(pool.floor(np.array([x]), np.array([z]))[0]) + .034, float(z)]]
    at = pool.pipe[0]
    out["SM_Penguins_Inlet"] = [[float(v) for v in at]]
    return out


def tvs() -> list:
    """Each TV for the panel (aq_penguins.lens): its middle's x and y, its width and height (room metres)."""
    from aquarium.tools import penguins_sketch as K
    p = K.panes()[0]
    return [[float(p[n]["mid"][0]), float(p[n]["mid"][1]), float(p[n]["width"]), float(p[n]["width"] * 9 / 16)] for n in ("south-screen", "north-screen")]


def eyes() -> list:
    """Each TV's standing viewer (room metres): the camera, and the eye the panel bends the pool for."""
    from aquarium.tools import penguins_sketch as K
    p = K.panes()[0]
    return [[float(v) for v in p[n]["eye"]] for n in ("south-screen", "north-screen")]


def write():
    sc = base.read("penguins")
    # a bird's four looks are its four skins; the levels: a bird 1 m behind the glass is a third of the TV high
    meshes = {"SM_Penguins_Humboldt": dict(material="Bird_A", uv_sets=3, looks={1: "Bird_B", 2: "Bird_C", 3: "Bird_Young"},
                                           lods=[("SM_Penguins_Humboldt_L1.glb", .20), ("SM_Penguins_Humboldt_L2.glb", .06)]),
              "SM_Penguins_Floor": dict(material="Floor"), "SM_Penguins_Grille": dict(material="Iron"), "SM_Penguins_Inlet": dict(material="Iron"), "SM_Penguins_Leaf": dict(material="Leaf"),
              "SM_Penguins_Grid": dict(material="Grid")}                                     # the test board (aq_penguins.grid)
    meshes |= {f"SM_Penguins_Rock_{r}": dict(material="Stone", lods=[(f"SM_Penguins_Rock_{r}_L1.glb", .12)]) for r in sc["set"]["shapes"]}
    maps = {f"T_Penguins_Body_{k}_C": (f"T_Penguins_Body_{k}_C.png", "color") for k in ("A", "B", "C", "Young")}
    maps |= {"T_Penguins_Limbs_C": ("T_Penguins_Limbs_C.png", "color")}
    maps |= {f"T_Penguins_{k}_N": (f"T_Penguins_{k}_N.png", "normal") for k in ("Body", "Limbs")} | {f"T_Penguins_{k}_M": (f"T_Penguins_{k}_M.png", "mask") for k in ("Body", "Limbs")}
    for k in SET_MAPS:
        maps |= {f"T_Penguins_{k}_{c}": (f"T_Penguins_{k}_{c}.png", kind) for c, kind in (("C", "color"), ("N", "normal"), ("M", "mask"))}
    # the pool's own daylight from all round, from the water's numbers (aquarium/tools/open_water.py); made afresh each time, as the sun is in those numbers.
    # Without it the reef's blue daylight stands in (the engine stage's first jobs ran so).
    from aquarium.tools.open_water import ambient
    ambient("penguins")
    maps |= {"T_Penguins_Ambient": ("ambient.hdr", "hdr")}
    # where each point is seen through the panel (penguins_lens.py): made again only when the window changed
    from aquarium.tools import penguins_lens
    penguins_lens.make()
    maps |= {"T_Penguins_Lens": ("lens.exr", "hdr", "clamp")}
    # the hero: a bird about a metre beyond each panel's front (0.5 m out from the TV), mid-stroke, crossing; room metres
    hero = [G.pose("SM_Penguins_Humboldt", at=(-1.90, -0.25, -1.55), length=1.0, yaw=95, k=(0, .1, 0), x=(-.25, -.35, .5, 0, 0, -.25, -.35, .5, 0, 0, .1, .1, .4, .4, .5)),
            G.pose("SM_Penguins_Humboldt", at=(1.95, -0.15, -1.85), length=1.0, yaw=-85, k=(0, .1, 0), x=(-.5, -.6, .8, 0, 0, -.5, -.6, .8, 0, 0, .1, .1, .3, .3, .2), variant=1)]
    from aquarium.tools.penguins_move_check import numbers as move
    row = sc["species"][0]
    numbers = {"window": sc["window"], "set": sc["set"], "placed": placed(), "tvs": tvs(), "eyes": eyes(), "move": move(), "lens": penguins_lens.numbers(), "bands": [[c / 255 for c in b] for b in row["bands"]], "wpo_cm": row["wpo_cm"]}
    return G.write_spec("penguins", meshes, maps, numbers=numbers, poses={"hero": hero})


if __name__ == "__main__":
    write()

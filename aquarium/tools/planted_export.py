"""The planted view's meshes and maps into <workspace>/assets/planted/, and shapes.json there: what each is, for whoever writes the view's engine script.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_export

shapes.json is {"meshes", "maps", "numbers"} as scene_glb.write_spec takes them:

    import json; from aquarium.tools import scene_glb as G
    s = json.loads((G.folder("planted") / "shapes.json").read_text())
    G.write_spec("planted", s["meshes"], s["maps"], s["numbers"])       # a look's keys are text in JSON: write_spec takes them so
"""
from __future__ import annotations

import json

from PIL import Image

from aquarium.tools import planted_discus as D
from aquarium.tools import planted_set as P
from aquarium.tools import planted_shapes as S
from aquarium.tools import planted_tetra as T
from aquarium.tools import scene_fish as F
from aquarium.tools import scene_glb as G


SET = {0: "Set_Wood", 1: "Set_Leaf", 2: "Set_Sand", 3: "Set_Plant", 4: "Set_Stone"}     # planted_set.hlsl's Kind -> the material


def export() -> None:
    out, spec, table = G.folder("planted"), {"meshes": {}, "maps": {}, "numbers": {"fish": {}}}, []
    for mesh, looks in (("Discus", D.LOOKS), ("Cardinal", {"cardinal": T.cardinal, "duller": T.duller}), ("Neon", {"neon": T.neon, "neon_pale": T.neon_pale})):
        names = list(looks)
        fish = [(D if mesh == "Discus" else T).build(n) for n in names]
        r = F.write("Planted", mesh, fish[0], looks=dict(enumerate(fish[1:], 1)), material="DiscusFish" if mesh == "Discus" else "TetraFish")
        for i, n in enumerate(names):                              # the vectors of its own pieces of shader
            q = r["numbers"]["fish"][mesh + (f"_v{i}" if i else "")]
            q["vectors"] = {**q["vectors"], **(D if mesh == "Discus" else T).own_numbers(n), "Room": S.ROOMS["green" if mesh == "Neon" else "discus"]}     # what its silver mirrors, its tank's
        spec["meshes"] |= r["meshes"]
        spec["maps"] |= r["maps"]
        spec["numbers"]["fish"] |= r["numbers"]["fish"]
        L = looks[names[0]].length
        table.append((f"SM_Planted_{mesh}", [len(m["faces"]) for m in fish[0].level], f"one length long; {L} m", f"wpo {fish[0].wpo_cm(1.1 * L):.2f} cm"))
    maps_ = P.maps()
    for n, a in maps_.items():
        kind, sort = n.split("_")
        name = f"T_Planted_{kind.capitalize()}_{sort}"
        Image.fromarray(a).save(out / f"{name}.png")
        spec["maps"][name] = (f"{name}.png", {"BC": "color", "N": "normal", "ORM": "linear"}[sort])
    for n, m in P.meshes().items():
        name, m = f"SM_Planted_{n.capitalize()}", P.sound(m)
        G.glb(out / f"{name}.glb", name, m.points, m.faces, m.normals, [m.uv0, m.uv1], m.colours, quiet=True)
        bad, c = G.mesh_faults(name, out / f"{name}.glb", 2)
        if bad:
            raise ValueError(bad)
        spec["meshes"][name] = {"material": {"wood": "Set_Wood", "twigs": "Set_Wood", "leaves": "Set_Leaf", "sand": "Set_Sand"}[n], "nanite": True, "uv_sets": 2}
        table.append((name, len(m.faces), (m.points.max(0) - m.points.min(0)).round(3).tolist(), f"winding {c['winding_agrees']}, no size {c['flat_faces']}"))
    from aquarium.tools import planted_green as GR
    made = [(f"SM_Planted_{key.capitalize()}{n.capitalize()}", m, GR.KIND[n]) for key in GR.NAMES for n, m in GR.meshes(key).items()]
    made.append(("SM_Planted_FallingLeaf", GR.falling(), 1))
    for name, m, kind in made:                                       # the living plants and the stones (planted_green.py), and the leaf that falls
        m = P.sound(m)
        G.glb(out / f"{name}.glb", name, m.points, m.faces, m.normals, [m.uv0, m.uv1], m.colours, quiet=True)
        bad, c = G.mesh_faults(name, out / f"{name}.glb", 2)
        if bad:
            raise ValueError(bad)
        fall = name == "SM_Planted_FallingLeaf"                     # an animal of the world: its own material, which takes the tank's squash
        spec["meshes"][name] = {"material": "FallingLeaf" if fall else SET[kind], "nanite": not fall, "uv_sets": 2}
        table.append((name, len(m.faces), (m.points.max(0) - m.points.min(0)).round(3).tolist(), f"winding {c['winding_agrees']}, no size {c['flat_faces']}"))
    (out / "shapes.json").write_text(json.dumps(spec, indent=1, default=float))
    for t in table:
        print(*t, sep=" | ", flush=True)
    print("wrote", out / "shapes.json", flush=True)


if __name__ == "__main__":
    export()

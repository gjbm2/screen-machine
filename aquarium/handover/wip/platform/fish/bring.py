"""The proof fish as files for the importer (<workspace>/assets/fish-proof), by the same calls a scene makes: aquarium/tools/builder_cpu.sh python <this file> [map size]"""
import sys
from dataclasses import replace
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[5]), str(Path(__file__).resolve().parent)]
import kinds as K                                                              # noqa: E402
from aquarium.tools import scene_fish as F, scene_glb as G                     # noqa: E402

size = int(sys.argv[1]) if sys.argv[1:] else 1024
rows = {"meshes": {}, "maps": {}, "fish": {}}
for name, material, looks in (("Clownfish", "Fish", {}), ("Lab", "FishClear", {}), ("Cardinal", "FishClear", {}), ("Goldfish", "FishClear", {1: "clownfish"})):
    fish = F.build(replace(getattr(K, name.lower()), size=size))
    looks = {v: F.build(replace(getattr(K, k), size=size)) for v, k in looks.items()} if name == "Lab" else {}
    r = F.write("FishProof", name, fish, looks=looks, nanite=name != "Cardinal", material=material)
    rows["meshes"].update(r["meshes"]), rows["maps"].update(r["maps"]), rows["fish"].update(r["numbers"]["fish"])
    print(name, "wpo_cm at", fish.kind.length, "m:", fish.wpo_cm(fish.kind.length), "side fin measures", fish.side() if fish.row is not None else "-")
G.write_spec("fish-proof", rows["meshes"], rows["maps"], {"fish": rows["fish"]}, scene={"species": []})

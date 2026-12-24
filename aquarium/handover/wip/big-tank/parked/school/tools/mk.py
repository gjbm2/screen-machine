"""A scratch scene: today's scene file with `propel`, counts and row numbers changed, and the fusilier row if asked. Arguments as key=value:
propel=shark,school  trevally=80 (count)  fusilier=120 (adds the helper's row)  trevally.berth.fusilier=0.45 (any row number)  tank.x=..."""
import json, os, tempfile
from pathlib import Path

def scene(args):
    kv = dict(a.split("=", 1) for a in args if "=" in a)
    sc = json.loads(Path("aquarium/handover/wip/big-tank/publish/big-tank.json" if kv.pop("coming", None) else "aquarium/scene/big-tank.json").read_text())
    have = {s["name"] for s in sc["species"]}
    test = json.loads(Path("aquarium/service/tests/bigtank_school_row.json").read_text())
    for s in sc["species"]:
        if s["name"] == "trevally":
            s.update({k: v for k, v in test.items() if k != "id"})
    if "fusilier" in kv and "fusilier" not in have:
        row = json.loads(Path("aquarium/handover/wip/fusilier/row.json").read_text()); row.pop("about", None)
        sc["species"].append(row)
    f = Path("aquarium/handover/wip/sardine/row.json")
    if "sardine" in kv and "sardine" not in have:
        if f.exists():
            row = json.loads(f.read_text()); row.pop("about", None)
        else:                                                    # stand-in: a fusilier row at a sardine's size
            row = json.loads(Path("aquarium/handover/wip/fusilier/row.json").read_text()); row.pop("about", None)
            row.update(id=6, name="sardine", length=[.12, .16], neighbours=7, reach=1.2, ring=[1.0, -6.0, 4.0, 2.6], level=[.6, 2.2])
        sc["species"].append(row)
    rows = {s["name"]: s for s in sc["species"]}
    if "allrows" in kv:                                          # every school with a berth for the bigger ones
        for a, b, be, fe in (("trevally", "fusilier", .5, 0.), ("fusilier", "trevally", 1., .3), ("trevally", "sardine", .5, 0.), ("sardine", "trevally", 1.2, .4),
                             ("fusilier", "sardine", .4, 0.), ("sardine", "fusilier", .5, 0.)):
            if a in rows and b in rows:
                rows[a]["berth"][b], rows[a]["fear"][b] = be, fe
    kv.pop("allrows", None)
    for k, v in kv.items():
        if k == "propel":
            sc["tank"]["propel"] = v
        elif k in rows:
            rows[k]["count"] = int(v); rows[k]["capacity"] = max(rows[k]["capacity"], int(v))
        elif "." in k:
            *path, last = k.split(".")
            o = rows[path[0]] if path[0] in rows else sc[path[0]]
            for q in path[1:]:
                o = o.setdefault(q, {})
            o[last] = json.loads(v)
    sc["species"] = [s for s in sc["species"] if s["count"] > 0]
    d = Path(tempfile.mkdtemp(prefix="sc", dir=os.path.dirname(os.path.abspath(__file__))))
    (d / "big-tank.json").write_text(json.dumps(sc))
    return d / "big-tank.json"

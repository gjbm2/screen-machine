"""home-reef: the anemone tank's finest stones drawn again off a coarser grid, so that Unreal brings each in minutes.

Run 5's bring took eight hours over these nine stones (63k to 465k triangles each) with Unreal starved of processor: the whole queue of every
scene waited behind it. The export draws the anemones' shoulders off a 2.5 mm grid and the near right-hand stones off 3 mm (home_reef_shapes.rocks,
other_rocks); the rest are 4.5 mm and look as craggy at 1:1 on the 4K TV. Here the finer ones are drawn off STEP instead, from the same solid
(home_reef_rock.Rock, same centre, radii, seed and sockets), so shape, colour (from the solid, not averaged) and winding are the export's own kind.
Tried first (25 Dec, evening): cutting the full meshes by quadric edge collapse. At 120k triangles a square metre the pits and crust went soft
at 1:1 on the TV, and at 200k 5 to 6 % of the faces folded against their normals (scene_glb.mesh_faults refuses that), with a small inside-out bubble.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_stones remake [STEP|each] # write the finer stones again at STEP metres (default 0.004); each: EACH's steps
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_stones look OUT.png [STEP] # the stones through the standing eye at 4K pixels: export's over STEP's

`remake` writes where the export puts the stones, which is what aq_home_reef's bring reads, and the new stamps and triangle counts into the spec
(<workspace>/assets/home-reef/home-reef.json). Running home_reef_shapes export again writes the fine stones there again: run `remake` after it.
"""
from __future__ import annotations

import json
import sys

import numpy as np

STEP = 0.004                # metres: 4.5 mm is the export's own step for most stones; 4 mm for the finer ones (look, 25 Dec)
# Run 7 (25 Dec, 21:00): each stone at most about 40k triangles (a stone on a 1.65 m TV needs no more; Nanite keeps what is needed), so each bring is
# minutes. The step for each from its count at run 6's steps (triangles go as 1/step^2): `remake each`.
EACH = {"A": .008, "B": .007, "C": .012, "D": .006, "E": .0085, "F": .010, "G": .0075, "H": .004, "I": .0052}


def stones(step=None):
    """[(name, Rock)] in the export's order (A.. = rocks() + other_rocks()), the finer ones made at `step` when given."""
    from aquarium.tools import home_reef_rock as K
    from aquarium.tools import home_reef_shapes as SH
    from aquarium.service.world import home_reef_crown as HC
    if step is None:
        return list(zip("ABCDEFGHIJKL", SH.rocks() + SH.other_rocks()))
    if isinstance(step, dict):          # a step of its own for each stone (EACH)
        left = [K.Rock(c, r, 2 + n, sockets=[f for f, m in zip(feet_(SH, HC), _on(SH, HC)) if m == n], step=step["ABCDEFGHIJKL"[n]]) for n, (c, r) in enumerate(SH.ROCKS)]
        right = [K.Rock(c, r, 20 + n, step=step["ABCDEFGHIJKL"[len(SH.ROCKS) + n]]) for n, (c, r) in enumerate(SH.RIGHT)]
        return list(zip("ABCDEFGHIJKL", left + right))
    feet = [(np.array(a["at"], float), a["disc"], HC.frame(a["tilt"])) for a in SH.ANEMONES]
    on = [min(range(len(SH.ROCKS)), key=lambda n: np.linalg.norm((at - Q[:, 1] * disc - SH.ROCKS[n][0]) / SH.ROCKS[n][1])) for at, disc, Q in feet]
    left = [K.Rock(c, r, 2 + n, sockets=[f for f, m in zip(feet, on) if m == n], step=max(step, .0025) if n in on else .0045) for n, (c, r) in enumerate(SH.ROCKS)]
    right = [K.Rock(c, r, 20 + n, step=max(step, .003) if c[2] > -.3 else .0045) for n, (c, r) in enumerate(SH.RIGHT)]
    return list(zip("ABCDEFGHIJKL", left + right))


def feet_(SH, HC):
    return [(np.array(a["at"], float), a["disc"], HC.frame(a["tilt"])) for a in SH.ANEMONES]


def _on(SH, HC):
    return [min(range(len(SH.ROCKS)), key=lambda n: np.linalg.norm((at - Q[:, 1] * disc - SH.ROCKS[n][0]) / SH.ROCKS[n][1])) for at, disc, Q in feet_(SH, HC)]


def _faces(r):
    from aquarium.tools import home_reef_shapes as SH
    F = SH._outward(r.points, r.faces)
    return F[np.linalg.norm(np.cross(r.points[F[:, 1]] - r.points[F[:, 0]], r.points[F[:, 2]] - r.points[F[:, 0]]), axis=1) > 1e-10]      # as the export


def remake(step=STEP):
    from aquarium.tools import scene_glb as G
    from aquarium.tools.assets_gltf import linear_to_srgb
    from aquarium.tools.unreal_run import stamp
    out = G.folder("home-reef")
    spec = out / "home-reef.json"
    d = json.loads(spec.read_text())
    for name, r in stones(step):
        title = f"SM_HomeReef_Rock{name}"
        F = _faces(r)
        if G.check(out / f"{title}.glb")["faces"] == len(F):
            print(title, len(F), "triangles: as it is", flush=True)
            continue
        G.glb(out / f"{title}.glb", title, r.points, F, G.smooth(r.points, F), [r.points[:, [0, 1]], r.points[:, [2, 1]]],
              np.concatenate([linear_to_srgb(r.colours), r.open[:, None]], 1))
        wrong, c = G.mesh_faults(title, out / f"{title}.glb", 2)
        d["meshes"][title].update(stamp=stamp(out / f"{title}.glb"), triangles=int(c["faces"]))
        print(title, c["faces"], "triangles, winding agrees", c["winding_agrees"], "faults:", wrong or "none", flush=True)
    spec.write_text(json.dumps(d, indent=1))
    print("spec stamps and triangles written:", spec)


def look(path, step=STEP):
    """The export's stones over STEP's: the anemone tank's stones through the standing eye (TS.panes), drawn at 4K pixels, so one pixel is the TV's."""
    from PIL import Image
    from aquarium.service.world import tank_shell as TS
    from aquarium.tools import home_reef_engine as EN
    from aquarium.tools import scene_film as FL
    tv = EN.tv_of()[0]
    pane = TS.panes()[tv]
    origin, shell = TS.place(pane), TS.fit(EN.shells()[tv], pane)
    pics = []
    for s in (None, step):
        got = stones(s)
        things = [(r.skin(), TS.squash(r.points, shell) + origin, np.eye(3)) for _, r in got]
        pics.append(FL.picture(things, pane, 0.0, size=(3840, 2160), ss=1))
        print({n: len(r.faces) for n, r in got}, "drawn", flush=True)
    Image.fromarray(np.concatenate([pics[0], np.full((8, 3840, 3), 255, np.uint8), pics[1]], 0)).save(path)
    print("wrote", path)


if __name__ == "__main__":
    cmd, arg = sys.argv[1], sys.argv[2:]
    if cmd == "remake":
        remake(EACH if arg[:1] == ["each"] else float(arg[0]) if arg else STEP)
    elif cmd == "look":
        look(arg[0], EACH if arg[1:2] == ["each"] else float(arg[1]) if len(arg) > 1 else STEP)
    else:
        raise SystemExit(__doc__)

"""The green tank's wood as Green Aqua's film has it (about 1:05): two old trees of root wood, one on each mound, thick and gnarled, arching up and
across towards the middle and the corners, roots running into the bed, side branches and twigs; the moss (planted_green.coat) then lies on their tops.
Run 4 had six straight limbs from two points, which read as two V's of sticks (engine.md, 25 Dec).

    python -m aquarium.tools.planted_green_wood show            # the limbs it would write, and their count
    python -m aquarium.tools.planted_green_wood write           # into aquarium/scene/planted.json: the north tank's "wood" limbs replaced, nothing else
    python -m aquarium.tools.planted_green_wood pillows         # the north tank's moss balls on wood replaced by pillows on the trunks' level tops
    python -m aquarium.tools.planted_green_wood back            # stands of stems across the middle of the back, after the last column (once)
    python -m aquarium.tools.planted_green_wood export          # only the green tank's meshes into <workspace>/assets/planted/ (planted_export.py's way)

Deterministic (one seed). The tank's frame: x across (-0.825 .. 0.825), y up from the picture's foot, z from the glass (0) to the back (-0.6). The world
reads the same limbs as solids, so the tetras meet the wood the picture shows.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from aquarium.tools.common import AQ

SCENE = AQ / "scene" / "planted.json"
SEED = 11
X, Z, TOP = (-.79, .79), (-.56, -.07), .87


def _kinked(rng, a, way, long, n, wander=.35, lift=0.0):
    """A path of n points from a, about `long` long, along `way`, turning a little at each point (root wood: elbows, not arcs)."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    p, out = np.asarray(a, float), [tuple(np.round(a, 4))]
    for _ in range(n - 1):
        way = way + rng.normal(0, wander, 3) * (1, .6, .7) + (0, lift, 0)
        way /= np.linalg.norm(way)
        p = p + way * long / (n - 1) * rng.uniform(.75, 1.25)
        p = np.array([np.clip(p[0], *X), np.clip(p[1], .05, TOP), np.clip(p[2], *Z)])
        out.append(tuple(np.round(p, 4)))
    return out


def _branches(rng, limbs, path, r, depth, side_r):
    """Side branches from inner points of a path: shorter, thinner, kinked, off to a side and mostly up; twigs off those."""
    P = np.asarray(path)
    for k in range(1, len(P) - 1):
        if rng.uniform() > (.75 if depth == 0 else .45):
            continue
        along = P[min(k + 1, len(P) - 1)] - P[k - 1]
        along /= np.linalg.norm(along)
        side = np.cross(along, rng.normal(0, 1, 3))
        side /= np.linalg.norm(side)
        way = .55 * along + .8 * side + (0, rng.uniform(.1, .7), 0)
        long = rng.uniform(.08, .20) if depth == 0 else rng.uniform(.04, .09)
        rr = (side_r if depth == 0 else side_r * .55) * rng.uniform(.8, 1.15)
        sub = _kinked(rng, P[k], way, long, 4 if depth == 0 else 3, .45, .1)
        limbs.append({"what": "wood", "r": [round(rr, 4), round(rr * .35, 4)], "at": [list(q) for q in sub]})
        if depth == 0:
            _branches(rng, limbs, sub, rr, 1, rr * .8)


# The trunks as the film's frame has them (x across, y up, z from the glass; metres), each a path and its radius at the base and the tip. Round 2 of the
# engine stage: a random walk from each mound went mostly up and stayed short; the film's wood arches ACROSS the upper half from both sides.
TRUNKS = [
    ([(-.60, .26, -.42), (-.66, .40, -.40), (-.64, .56, -.36), (-.57, .70, -.33), (-.50, .80, -.30)], .052, .020),                  # left: up the left side
    ([(-.64, .50, -.38), (-.52, .58, -.34), (-.38, .64, -.31), (-.24, .69, -.29), (-.10, .74, -.28), (.00, .79, -.30)], .040, .014),  # left: across to the middle
    ([(-.58, .72, -.33), (-.46, .82, -.35), (-.32, .86, -.38), (-.18, .84, -.40)], .030, .011),                                     # left: along under the surface
    ([(-.62, .42, -.40), (-.48, .40, -.30), (-.36, .34, -.22), (-.26, .26, -.16)], .030, .012),                                     # left: down across the middle
    ([(.33, .38, -.40), (.26, .50, -.37), (.17, .62, -.33), (.09, .72, -.30), (.04, .80, -.30)], .046, .016),                        # right: up and over to the middle
    ([(.36, .38, -.41), (.44, .52, -.42), (.50, .66, -.39), (.55, .78, -.35), (.52, .86, -.33)], .040, .014),                        # right: up to the right
    ([(.40, .42, -.40), (.54, .48, -.36), (.66, .56, -.33), (.76, .60, -.30)], .034, .012),                                         # right: out to the right end
    ([(.30, .36, -.36), (.38, .30, -.25), (.47, .24, -.16), (.55, .19, -.11)], .026, .010),                                         # right: a spur forward, down
    ([(-.30, .13, -.16), (-.20, .12, -.14), (-.08, .15, -.11)], .024, .012),                                                        # a log on the carpet, front left
]


def grow() -> list[dict]:
    rng = np.random.default_rng(SEED)
    limbs: list[dict] = []
    for path, r0, r1 in TRUNKS:
        P = np.asarray(path, float)
        P[1:-1] += rng.normal(0, .012, (len(P) - 2, 3))                     # elbows, not arcs
        path = [tuple(np.round(q, 4)) for q in P]
        limbs.append({"what": "wood", "r": [r0, r1], "at": [list(q) for q in path]})
        _branches(rng, limbs, path, r0, 0, .45 * r0)
    for base in ((-.60, .26, -.42), (.33, .38, -.40)):                      # roots: short, thick, down into the bed round each tree
        for turn in rng.uniform(0, 2 * np.pi, 4):
            way = (np.cos(turn), -.55, .6 * np.sin(turn))
            path = _kinked(rng, base, way, rng.uniform(.10, .17), 3, .3)
            limbs.append({"what": "wood", "r": [round(rng.uniform(.018, .026), 4), round(rng.uniform(.007, .011), 4)], "at": [list(q) for q in path]})
    return limbs


def write() -> None:
    """The file's own layout kept (a limb a line): only the north tank's wood lines are replaced, in place."""
    text = SCENE.read_text()
    s = json.loads(text)
    t = next(t for t in s["tanks"] if t["screen"] == "north-screen")
    old = [l for l in t["set"]["limbs"] if l["what"] == "wood"]
    lines = text.split("\n")
    first = text[:text.index('"screen": "north-screen"')].count("\n")          # the north tank's part of the file starts there
    at = [i for i, ln in enumerate(lines) if i > first and '"what": "wood"' in ln]
    if len(at) != len(old) or at != list(range(at[0], at[0] + len(at))):
        raise SystemExit(f"the north tank's wood is not {len(old)} lines together; nothing written")
    pad = lines[at[0]][:len(lines[at[0]]) - len(lines[at[0]].lstrip())]
    comma = lines[at[-1]].rstrip().endswith(",")
    new = grow()
    rows = [pad + json.dumps({"what": "wood", "r": [float(v) for v in l["r"]], "at": [[float(v) for v in p] for p in l["at"]]}) + "," for l in new]
    if not comma:
        rows[-1] = rows[-1][:-1]
    lines[at[0]:at[-1] + 1] = rows
    out = "\n".join(lines)
    json.loads(out)
    SCENE.write_text(out)
    print(f"{SCENE}: north tank wood {len(new)} limbs (was {len(old)})")


def pillows(scene: dict, most=9) -> list[dict]:
    """Moss pillows on the wood, as Green Aqua's 1:05 has them: rounded humps on the tops of the thicker, more level segments, lying along them. Run 5's
    moss balls stayed where run 4's six limbs had been and hung 8 to 13 cm off the new wood, sparse clouds in open water (engine.md, run 6). A pillow is a
    ball of the scene: planted_green.bush draws it, and the world meets it as a solid."""
    t = next(t for t in scene["tanks"] if t["screen"] == "north-screen")
    sites = []
    for l in t["set"]["limbs"]:
        if l["what"] != "wood":
            continue
        P = np.asarray(l["at"], float)
        R = np.linspace(l["r"][0], l["r"][1], len(P))
        for a, b, ra, rb in zip(P[:-1], P[1:], R[:-1], R[1:]):
            d, r = b - a, (ra + rb) / 2
            L, flat = np.linalg.norm(d), np.linalg.norm(d[[0, 2]])
            mid = (a + b) / 2
            if r < .02 or flat < .45 * L or not .43 < mid[1] < TOP - .07:
                continue
            sites.append((L * r, mid, d, r, flat))
    sites.sort(key=lambda x: -x[0])
    out: list[dict] = []
    for _, mid, d, r, flat in sites:
        if any(np.linalg.norm(mid - np.asarray(o["_mid"])) < .14 for o in out):
            continue
        yaw = math.degrees(math.atan2(-d[2], d[0]))
        out.append({"what": "plant", "at": [round(float(v), 4) for v in mid + (0, .55 * r, 0)],
                    "half": [round(min(.5 * flat, .085) + .01, 4), round(.75 * r + .012, 4), round(r + .012, 4)], "yaw": round(yaw, 1), "_mid": mid.tolist()})
        if len(out) == most:
            break
    for o in out:
        del o["_mid"]
    return out


def write_pillows() -> None:
    """Only the north tank's moss-on-wood balls (planted_green's rule: a plant ball above 0.45 m that is not a tall column) are replaced, in place."""
    text = SCENE.read_text()
    s = json.loads(text)
    lines = text.split("\n")
    first = text[:text.index('"screen": "north-screen"')].count("\n")
    def moss(ln):
        if '"what": "plant"' not in ln or '"half"' not in ln:
            return False
        b = json.loads(ln.strip().rstrip(","))
        return b["at"][1] > .45 and not b["half"][1] > 1.8 * b["half"][0]
    at = [i for i, ln in enumerate(lines) if i > first and moss(ln)]
    if not at or at != list(range(at[0], at[0] + len(at))) or not lines[at[-1]].rstrip().endswith(","):
        raise SystemExit("the north tank's moss balls are not lines together, followed by more; nothing written")
    pad = lines[at[0]][:len(lines[at[0]]) - len(lines[at[0]].lstrip())]
    new = pillows(s)
    lines[at[0]:at[-1] + 1] = [pad + json.dumps(b) + "," for b in new]
    out = "\n".join(lines)
    json.loads(out)
    SCENE.write_text(out)
    print(f"{SCENE}: north tank moss {len(new)} pillows on the wood (was {len(at)} balls)")


BACK = [(-.27, -.52, .76), (-.21, -.555, .80), (-.15, -.53, .70), (-.09, -.555, .78), (-.03, -.52, .68), (.03, -.55, .74)]    # x, z, top (the others' .70-.79)


def write_back() -> None:
    """Run 6: the middle of the green tank's back was bare wall (columns stopped at x -0.31 and began again at 0.085); Green Aqua's 1:05 has red Rotala and
    stems there behind the wood. Six columns, as planted_green draws a column (a plant ball more than 1.8 times as tall as wide), put after the last one."""
    text = SCENE.read_text()
    s = json.loads(text)
    t = next(t for t in s["tanks"] if t["screen"] == "north-screen")
    if any(b["what"] == "plant" and -.3 < b["at"][0] < .06 and b["half"][1] > 1.8 * b["half"][0] for b in t["set"]["balls"]):
        raise SystemExit("the back's middle has columns already; nothing written")
    lines = text.split("\n")
    first = text[:text.index('"screen": "north-screen"')].count("\n")
    col = [i for i, ln in enumerate(lines) if i > first and '"what": "plant"' in ln and '"half"' in ln
           and (lambda b: b["half"][1] > 1.8 * b["half"][0])(json.loads(ln.strip().rstrip(",")))]
    last = col[-1]
    pad = lines[last][:len(lines[last]) - len(lines[last].lstrip())]
    comma = lines[last].rstrip().endswith(",")
    rows = []
    from aquarium.tools import planted_green as GR
    for x, z, top in BACK:
        y0 = float(GR.floor("green", x, z))
        h = round((top - y0) / 2, 4)
        rows.append(pad + json.dumps({"what": "plant", "at": [x, round(y0 + h, 4), z], "half": [.034, h, .034]}) + ",")
    if not lines[last].rstrip().endswith(","):
        lines[last] += ","
    if not comma:
        rows[-1] = rows[-1][:-1]
    lines[last + 1:last + 1] = rows
    out = "\n".join(lines)
    json.loads(out)
    SCENE.write_text(out)
    print(f"{SCENE}: {len(rows)} columns of stems across the middle of the north tank's back")


def export() -> None:
    """Only the green tank's meshes, as planted_export.py writes them; shapes.json's rows for them are unchanged (same names, materials)."""
    from aquarium.tools import planted_green as GR
    from aquarium.tools import planted_set as PS
    from aquarium.tools import scene_glb as G
    out = G.folder("planted")
    for n, m in GR.meshes("green").items():
        name, m = f"SM_Planted_Green{n.capitalize()}", PS.sound(m)
        G.glb(out / f"{name}.glb", name, m.points, m.faces, m.normals, [m.uv0, m.uv1], m.colours, quiet=True)
        bad, c = G.mesh_faults(name, out / f"{name}.glb", 2)
        if bad:
            raise ValueError(bad)
        print(name, len(m.faces), "faces", (m.points.max(0) - m.points.min(0)).round(3).tolist(), flush=True)


if __name__ == "__main__":
    do = (sys.argv[1:] or ["show"])[0]
    if do == "show":
        g = grow()
        print(len(g), "limbs")
        for l in g:
            print(l["r"], l["at"][0], "->", l["at"][-1])
    elif do == "write":
        write()
    elif do == "back":
        write_back()
    elif do == "pillows":
        write_pillows()
    elif do == "export":
        export()
    else:
        raise SystemExit(__doc__)

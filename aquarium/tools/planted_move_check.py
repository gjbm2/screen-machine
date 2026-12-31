"""Does each planted animal move in Unreal as it does in the world? No Unreal, no graphics card: the shaders' own text, compiled here as C++
(aquarium/tools/shader_run.py), beside the Python that moves the same vertex.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_move_check [body] [own] [leaf]        all three when none is named

  body   fins_move.hlsl on every discus look and both tetras, beside swim.Spine's own line, fins.py's own blade and scene_fish.posed()
         (scene_fish.check, the shared proof); and the tetras' drawn stroke beside the numbers their world body (fins.Coarse) swims by.
  own    the discus's own piece (planted_discus_move.hlsl: the long fins laid back or raised, their soft rear edges rippling) beside the same rule in
         numpy (`ripple` below), on every vertex, over a whole beat, laid back to raised, pressed either way: with the body straight, so what is left is
         the piece alone (the body's turning of it is fins_move's, proven by `body`). And that it moves nothing but those two fins.
  leaf   the falling leaf has no movement of its own in a shader: the plug-in places it from the world's record. The check: every vertex of
         SM_Planted_FallingLeaf where the record puts it (base.write_bodies -> SMSchool's row -> Unreal's transform) beside where the world has it
         (X + R p L), for many turns.

Every shader is also put through dxc as the engine builds it: aquarium/tools/unreal_dry.py aq_planted ... --compile (aquarium/handover/wip/planted/together.md).
Previous positions: fins_move.hlsl reads each record number now and before (aq_scene's `pair`, through a PreviousFrameSwitch), and the discus's own piece
reads x[3], x[4] by `g.extra`, which is the same pair; the leaf and the set move by nothing but the shell's squash, which takes the last frame too.
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import planted_discus as D
from aquarium.tools import planted_tetra as T
from aquarium.tools import scene_fish as F


def body() -> bool:
    # by file: scene_fish.find's `import importlib.util` in one branch leaves `importlib` unbound in the other (run 5; a module name fails)
    good = F.check([f"aquarium/tools/planted_discus.py:{n}" for n in D.LOOKS] + ["aquarium/tools/planted_tetra.py:cardinal", "aquarium/tools/planted_tetra.py:neon"])
    from aquarium.tools.planted_green import DATA
    for s in DATA["species"]:
        if "kick" not in s:
            continue
        b, n = s["body"], F.build(getattr(T, s["name"])).numbers
        want = (*b["swing"], b["wave"]), (b["pivot"], b["bend_most"], b["amp_most"])
        has = tuple(n["Stroke"][:4]), tuple(n["Body"][:3])
        ok = np.allclose(want[0], has[0], atol=1e-6) and np.allclose(want[1], has[1], atol=1e-6)
        good &= ok
        print(f"{s['name']}: drawn stroke {np.round(has[0], 4).tolist()}, body {np.round(has[1], 4).tolist()}; its world body swims by {np.round(want[0], 4).tolist()}, "
              f"{np.round(want[1], 4).tolist()} -> {'the same' if ok else 'NOT the same'}")
    return good


def ripple(P, part, phase, raised, press, numbers, back, belly):
    """planted_discus_move.hlsl in numpy: each point of the long fins (body frame, lengths) where the piece puts it."""
    p = P.copy()
    fin = (part > 1.5) & (part < 3.5)
    above = part < 2.5
    O = np.where(above[:, None], np.asarray(back)[None], np.asarray(belly)[None])
    at = p[:, 2] + numbers["Body"][0]
    z = np.clip(at, .2, .82)
    way = np.where(above, 1.0, -1.0)
    h = np.maximum((p[:, 1] - (O[:, 0] + z * (O[:, 1] + z * (O[:, 2] + z * O[:, 3])))) * way, 0)
    down = 1 - np.clip(raised, 0, 1)
    y = p[:, 1] - way * h * .20 * down
    zz = p[:, 2] + h * .22 * down
    push = np.clip(press * -way, -1, 1)
    tailward = (.45 + .55 * np.maximum(push, 0)) * (1 - np.maximum(-push, 0))
    forward = .55 * np.maximum(-push, 0)
    turn = 2 * np.pi * (phase * 2 + np.where(above, 0, .37))
    k = 2 * np.pi * (at - .46) / .34
    grow, far = .0895 * np.maximum(at - .46, 0), np.minimum(h / .10, 1.4) ** 1.3
    x = p[:, 0] + grow * far * (tailward * np.sin(turn - k) + forward * np.sin(turn + k))
    p[fin] = np.stack([x, y, zz], 1)[fin]
    return p


def own() -> bool:
    from aquarium.tools.shader_run import compiled, text
    good = True
    with_own = compiled(text("fins_move", OWN=text("planted_discus_move")), {**F.MOVE_IN, "VC": 3, "Raised": 1, "Press": 1, "Back": 4, "Belly": 4}, {"Turned": 4})
    plain = F.mover()
    v = D.own_numbers("green")
    for name in D.LOOKS:
        fish = D.build(name)
        m, n, L = fish.level[0], fish.numbers, fish.kind.length
        part = m["uv1"][:, 1]
        fin = (part > 1.5) & (part < 3.5)
        worst, still_, most = 0.0, 0.0, 0.0
        for phase in np.linspace(0, 1, 24, False):
            for raised in (0.0, .5, 1.0):
                for press in (-1.0, -.4, 0.0, .4, 1.0):
                    state = (phase, 0.0, 0.0, .3, .0, (0, 0, 0), (0, 0))
                    run = lambda **k: with_own(**k, VC=(0, 0, 0), Raised=raised, Press=press, Back=v["Back"], Belly=v["Belly"])      # noqa: E731
                    got, _, _ = F._moved(run, m, n, np.eye(3), L, state)
                    bare, _, _ = F._moved(plain, m, n, np.eye(3), L, state)
                    want = bare + ripple(m["points"], part, phase, raised, press, n, v["Back"], v["Belly"]) - m["points"]
                    worst = max(worst, float(np.linalg.norm(got - want, axis=1).max()) * L * 1000)
                    still_ = max(still_, float(np.linalg.norm(got - bare, axis=1)[~fin].max()) * L * 1000)
                    most = max(most, float(np.linalg.norm(got - bare, axis=1)[fin].max()) * L * 1000)
        ok = worst < .05 and still_ < 1e-3
        good &= ok
        print(f"discus {name}: {fin.sum()} of {len(part)} points are the long fins; over a beat, laid back to raised, pressed both ways, the piece moves them up to "
              f"{most:.1f} mm; the shader from the numpy rule at worst {worst:.4f} mm; anything else moved {still_:.4f} mm -> {'ok' if ok else 'NOT ok'}")
    return good


def leaf() -> bool:
    from aquarium.service import protocol as P
    from aquarium.service.world import base
    from aquarium.tools import scene_glb as G
    from aquarium.tools.planted_green import falling
    from aquarium.tools.tank_shell_export import C, _axes
    m, rng = falling(), np.random.default_rng(3)
    n, L = 64, .062
    turn, _ = np.linalg.qr(rng.normal(size=(n, 3, 3)))
    R = turn * np.sign(np.linalg.det(turn))[:, None, None]
    X = rng.uniform(-1, 1, (n, 3))
    rec = np.zeros(n, P.REC)
    base.write_bodies(rec, X, R)
    worst = 0.0
    for i in range(n):
        row = G._drawn("SM_Planted_FallingLeaf", rec[i], L, .5, 0)["row"]
        A = _axes(row[3:6])                                                     # the instance's axes in Unreal, as columns
        local = m.points @ F._UE.T * 100                                        # the mesh as imported: Unreal's (nose, right, up), cm
        drawn = np.asarray(row[:3]) + (local * L) @ A.T
        true = (X[i] + (m.points * L) @ R[i].T) @ C.T * 100
        worst = max(worst, float(np.linalg.norm(drawn - true, axis=1).max()) * 10)
    ok = worst < .5
    print(f"falling leaf: {len(m.points)} points, {n} turns; where the record puts each point beside where the world has it: at worst {worst:.3f} mm "
          f"(the record's place is to the 0.1 mm, its turn to a 32767th) -> {'ok' if ok else 'NOT ok'}")
    return ok


def main() -> int:
    a = sys.argv[1:] or ["body", "own", "leaf"]
    good = True
    for w in a:
        good &= {"body": body, "own": own, "leaf": leaf}[w]()
    print("ALL GOOD" if good else "SOMETHING IS WRONG")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())

"""The kelp forest's movement shaders beside the Python they draw, offline, in millimetres.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_move_check            # plants and animals
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_move_check plants     # only the plants
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_move_check animals    # only the animals

Plants: Shaders/kelp_plant_move.hlsl, with open_water.hlsl in front of it filled in from kelp.json exactly as aq_open_water.Water.code fills it for the engine,
run by aquarium/tools/shader_run.py on EVERY vertex of the three plant meshes (kelp_engine.py export) at 24 moments over one swell period, beside
kelp_engine.move: the world's own Stems rule (kelp.py), with the water of flow.Flow. Twice: against the world's water with its swell alone (what the shader
draws), and against the world's water as the world steps it (with the eddies, which the shader leaves out; their share is the difference).
A vertex's trail S is kept to the millimetre in the mesh, so the Python asks the water once for each trail and plant: exact on every vertex.
The frame before: the material gives the shader the clock of the frame before in the pass that asks where things were (aq_open_water.Water.clock); the same
text, so the same answer.

Animals: scene_fish.check (fins_move.hlsl beside swim.Spine, fins.py's blade and posed()) for each kind as kelp_fish.py builds it, and the seal (kelp_seal.py).
"""
from __future__ import annotations

import json
import re
import struct
import sys

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import flow
from aquarium.tools import kelp_engine as E
from aquarium.tools import kelp_fish as KF
from aquarium.tools import kelp_seal
from aquarium.tools import scene_fish as F

SAMPLES = 24


def read_glb(path):
    """POSITION and TEXCOORD_0.. of one mesh written by scene_glb.glb."""
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    doc = json.loads(b[20:20 + n])
    blob = b[20 + n + 8:]
    at = doc["meshes"][0]["primitives"][0]["attributes"]
    out = {}
    for k, i in at.items():
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        if a["componentType"] != 5126:
            continue
        w = {"VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        out[k] = np.frombuffer(blob, "<f4", a["count"] * w, v["byteOffset"]).reshape(-1, w).astype(float)
    return out


def _ow_text(scene: dict) -> str:
    """The shader as the engine gets it: aq_open_water.Water(S).code("kelp_plant_move", ...), with a stand-in scene that has kelp.json for its file."""
    from aquarium.tools import open_water
    ow = open_water._aq()

    class Scene:
        file = scene
        name = "Kelp"
    W = ow.Water(Scene())
    return W.code("kelp_plant_move", **E.numbers(scene))


def plants() -> bool:
    from aquarium.tools import scene_glb as G
    from aquarium.tools.shader_run import compiled
    sc = base.read("kelp")
    text = re.sub(r"\)\.xxx\b", ") * float3(1)", _ow_text(sc))        # shader_run's C++ has no swizzle of a scalar; open_water.py check does the same
    run = compiled(text, {"CP": 3, "Own": 4, "S": 1, "T": 1, "Sun": 4, "Sky": 4, "Clock": 1}, {})
    period = float(sc["water"]["swell"][0][1])
    still = {**sc["water"], "tide": [0, 0], "eddies": {"count": 0, "speed": 0}}
    waters = {"the swell alone": flow.Flow(still, 1), "the world's water, eddies and all": flow.Flow(sc["water"], 1)}
    good = True
    for name in (E.NEAR_BLADES, E.NEAR_STEMS, E.FAR):
        m = read_glb(G.folder("kelp") / f"{name}.glb")
        P, S, own = m["POSITION"], m["TEXCOORD_1"][:, 0], np.concatenate([m["TEXCOORD_2"], m["TEXCOORD_3"]], 1)
        S = np.round(S, 3)
        CP = E.to_unreal(P) * 100
        moving = own[:, 0] < 50
        tops, ti = np.unique(np.round(own[:, 2:4], 4), axis=0, return_inverse=True)
        ss, si = np.unique(S, return_inverse=True)
        ti, si = ti.ravel(), si.ravel()
        worst = {k: 0.0 for k in waters}
        typical = {k: [] for k in waters}
        col = sc["set"]["column"]
        tb = np.asarray(col["sway"], float)
        f = np.clip((CP[:, 2] / 100 - own[:, 0]) / np.maximum(own[:, 1] - own[:, 0], 1e-3), 0, 1)
        g = np.interp(f, tb[:, 0], tb[:, 1])
        for t0 in 1234.5 + np.arange(SAMPLES) * period / SAMPLES:
            got = run(CP=CP, Own=own, S=S, T=t0, Sun=(0, 0, 1, 1), Sky=(1, 1, 1, 1), Clock=t0)["return"]
            for k, water in waters.items():
                py = _python(water, col, CP, own, S, ss, si, tops, ti, g, t0)
                d = np.linalg.norm(got - py, axis=1) * 10                   # cm to mm
                worst[k] = max(worst[k], float(d.max()))
                if moving.any():
                    typical[k].append(float(np.median(d[moving])))
        reach = float(np.abs(got).max())
        for k in waters:
            print(f"{name}: {len(P)} vertices ({int(moving.sum())} that move), {SAMPLES} moments over {period:.3f} s; against {k}: worst {worst[k]:.4f} mm, "
                  f"typical {np.median(typical[k]) if typical[k] else 0:.4f} mm; a point goes up to {reach:.1f} cm", flush=True)
        good &= worst["the swell alone"] < 0.5
    return good


def _python(water, col, CP, own, S, ss, si, tops, ti, g, t):
    """kelp_engine.move, asked once a trail and a plant: the plants' tops at the surface's own height, as Stems has them; gathered for every point at once."""
    top_world = E.from_unreal(np.stack([tops[:, 0], tops[:, 1], np.zeros(len(tops))], 1))
    height = np.zeros(len(tops))
    height[ti] = own[:, 1]
    top_world[:, 1] = height
    M = np.stack([water.full(top_world, t - col["late_s"] - col["trail_s"] * s)[2] for s in ss])      # (trails, plants, 3)
    mv = M[si, ti] * [1.0, 0.0, 1.0]
    return E.to_unreal(mv) * 100 * g[:, None]


# ---------------------------------------------------------------------------------------------------------------- animals

def _kind(name):
    row = next(s for s in base.read("kelp")["species"] if s["name"] == name)
    by = F.from_row(row["body"])
    return F.Kind(KF.RECIPES[name], stroke=by["stroke"], row=None if name == "shark" else by["row"], clear=KF.CLEAR.get(name, {}), sheen=KF.SHEEN[name],
                  length=float(np.mean(row["length_range"])))


BLACKSMITH, PERCH, SENORITA, ROCKFISH, GARIBALDI, GOPHER, SHARK = (_kind(n) for n in KF.RECIPES)
_SEAL = kelp_seal.build(512)
SEAL = _SEAL.kind               # kelp_seal.build's own Kind
HERE = "aquarium/tools/kelp_move_check.py"      # scene_fish.find by file: its other branch fails (`importlib` is made local by the import in the first)


def animals() -> bool:
    names = [f"{HERE}:{n.upper()}" for n in KF.RECIPES if n != "shark"]          # the shark: shark() below
    good = F.check(names)
    # the seal is no recipe of scene_fish's: its Fish comes from kelp_seal.build, and the same check is run on it
    built = F.build
    F.build = lambda k, *a, **kw: _SEAL if getattr(k, "recipe", None) is kelp_seal.build else built(k, *a, **kw)
    try:
        good &= F.check([f"{HERE}:SEAL"])
    finally:
        F.build = built
    good &= shark()
    return good


def shark() -> bool:
    """The shark has no rowing fins (no row), and the world sends it with pect, pamp, k and x at 0 (kelp.py write: a ranging kind). scene_fish.check builds it as
    scene_fish.build does, its side fins marked as a rower's (the shader then swings them 27 cm off; posed() keeps them with the body), and tries rowing states that
    never reach it. kelp_fish.build marks them as body, as it writes them: here that, the shader beside posed() over a stroke at the states it is sent."""
    fish = KF.build("shark", 256)                    # kelp_fish.build: as it is written, its side fins marked as body (uv2 0)
    m, n, L = fish.level[0], fish.numbers, fish.kind.length
    rng = np.random.default_rng(1)
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    turn = turn * np.sign(np.linalg.det(turn))
    run, worst = F.mover(), 0.0
    for t in np.linspace(0, 1, 12, False) + .017:
        for amp, bend in ((1, 0), (.5, .3), (0, 1), (.3, .8), (.8, -.5), (0, 0)):
            state = (t, amp, bend, 0.0, 0.0, (0.0, 0.0, 0.0), (0.0, 0.0))
            got, _, _ = F._moved(run, m, n, turn, L, state)
            worst = max(worst, float(np.linalg.norm(got - fish.posed(1.0, *state), axis=1).max()))
    ok = worst * L * 1000 < .3
    print(f"SHARK at the states the world sends (pect, pamp, k, x all 0): 72 poses x {len(m['points'])} points, worst from posed() {worst * L * 1000:.3f} mm -> {'ok' if ok else 'NOT ok'}")
    return ok


def main():
    what = sys.argv[1:] or ["plants", "animals"]
    good = True
    if "plants" in what:
        good &= plants()
    if "animals" in what:
        good &= animals()
    print("ALL WITHIN" if good else "NOT ALL WITHIN")
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()

"""The manta Unreal draws is the manta the water moves. Its record is packed by the world's own message(), unpacked as the plug-in does (SMSchool.cpp)
and as the material does (the two twists by the very lines of aq_bigtank.manta()), and given to bigtank_manta_move.hlsl itself, compiled here; then
every point is put beside SwimManta.body(). (24 Dec: the record held half a radian of twist, the motor used up to .8, and a hard roll was drawn the
other way round, a wing's end 32 cm off.)"""
import ctypes
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import bigtank
from aquarium.tools import bigtank_export as X, bigtank_manta as M, bigtank_move_check as C

AQ = Path(__file__).resolve().parents[2]
HARDEST = .8                                                                # radians of either twist: the most the motor uses


def _scene() -> Path:
    """The scene file under test (BIGTANK_SCENE, or the live one), its mantas with the towed tail's numbers: a scene from before the tail has no
    room for them on the wire."""
    d = json.loads(Path(os.environ.get("BIGTANK_SCENE") or bigtank.SCENE).read_text())
    for row in d["species"]:
        if row["make"] == "manta":
            row.setdefault("extra", 24)
    out = Path(tempfile.mkdtemp(prefix="bigtank-")) / "big-tank.json"
    out.write_text(json.dumps(d))
    return out


def twists(folder):
    """The material's own two lines, compiled."""
    s = (AQ / "unreal" / "Python" / "aq_bigtank.py").read_text()
    body = [re.search(rf'g\.custom\("{n} twist", "([^"]+)"', s).group(1) for n in ("pitch", "roll")]
    (folder / "t.cpp").write_text('#include <cmath>\nstatic float frac(float x) { return x - floorf(x); }\n'
                                  'extern "C" float pitch(float K) { %s }\nextern "C" float roll(float P) { %s }\n' % tuple(body))
    subprocess.run(["g++", "-shared", "-fPIC", str(folder / "t.cpp"), "-o", str(folder / "t.so")], check=True)
    lib = ctypes.CDLL(str(folder / "t.so"))
    for f in (lib.pitch, lib.roll):
        f.argtypes, f.restype = [ctypes.c_float], ctypes.c_float
    return lib


@pytest.fixture(scope="module")
def tank(tmp_path_factory):
    folder = tmp_path_factory.mktemp("wire")
    w = bigtank.World(None, 5, propel="shark,manta", scene=_scene())
    mantas = [i for i, s in enumerate(w.kind) if s["make"] == "manta"]
    assert mantas and all(type(w.animals[i]).__name__ == "SwimManta" for i in mantas)
    return w, mantas, C.library(folder), twists(folder)


def apart(tank):
    """The furthest any point of a manta is drawn from where its body is, millimetres."""
    w, mantas, run, lib = tank
    h = w.message(1, w.t)
    _, groups = P.unpack_state(P.unpack_header(h[:P.HEADER_BYTES]), h[P.HEADER_BYTES:])
    rec = {first + j: r[j] for _, first, r in groups for j in range(len(r))}
    Q = M.shape(121, 40)["points"]
    a = np.minimum(np.abs(Q[:, 0]), M.HALF)
    line = np.stack([M.LEAD(a) * .65 + M.TRAIL(a) * .35 - M.CENTRE, M.LEAD(a, 1) * .65 + M.TRAIL(a, 1) * .35], -1)
    f32 = lambda q: np.ascontiguousarray(q, np.float32)                      # noqa: E731
    ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))         # noqa: E731
    LP, up, line, worst = f32(Q @ P.C.T * 100 / (2 * M.HALF)), f32(np.tile([0., 0, 1], (len(Q), 1))), f32(line), 0.0
    for i in mantas:
        m, r = w.animals[i], rec[i]
        q = r["q"].astype(float)
        x, y, z, s = q / np.linalg.norm(q)
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * s), 2 * (x * z + y * s)], [2 * (x * y + z * s), 1 - 2 * (x * x + z * z), 2 * (y * z - x * s)],
                      [2 * (x * z - y * s), 2 * (y * z + x * s), 1 - 2 * (x * x + y * y)]])
        k = r["k"] / 127
        floats = f32([r["phase"] / 65536, r["amp"] / 255 * X.FULL, r["bend"] / 127, r["pamp"] / 255, lib.pitch(k[2]), lib.roll(r["pect"] / 65536), *(r["x"][:12] / 127 + r["x"][12:] / 16129)])
        out = np.empty((len(Q), 12), np.float32)
        run(len(Q), ptr(LP), ptr(up), ptr(line), ptr(f32((R * m.span).T)), ptr(floats), ptr(out))
        drawn = r["p"] + LP * m.span @ R.T + out[:, :3]
        worst = max(worst, float(np.linalg.norm(drawn - m.body(Q) @ P.C.T * 100, axis=1).max()) * 10)
    return worst


def test_drawn_as_it_swims(tank):
    w, worst = tank[0], []
    for n in range(30 * 60):
        w.step()
        if n % 30 == 0:
            worst.append(apart(tank))
    print(f"a run of 30 s: worst point {max(worst):.1f} mm, median pose {np.median(worst):.1f}")
    assert max(worst) < 5


def test_drawn_with_its_hardest_twists(tank):
    w, mantas, *_ = tank
    rng, worst = np.random.default_rng(3), []
    ends = [(a, b) for a in (-HARDEST, -.5, 0, .5, HARDEST) for b in (-HARDEST, -.5, 0, .5, HARDEST)]
    for pitch, roll in ends:
        for i in mantas:
            m = w.animals[i]
            m.pitch_trim, m.roll_trim, m.phase, m.held = pitch, roll, float(rng.uniform()), float(rng.choice([0, 1, rng.uniform()]))
            m.left, m.right = rng.uniform(.7, 1.0, 2)
        worst.append(apart(tank))
    print(f"hard twists: worst point {max(worst):.1f} mm, median pose {np.median(worst):.1f}")
    assert max(worst) < 5

"""Can the visitors get through a reef? For each kind: how many drawn routes are clear, from the left and from the right, and
what blocks the others.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.reef_ways <folder with reef.json and reef_sdf.npz> [--draws 100] [--surface 2.0]

The world draws 12 a visit: from about 25% it always finds one. ``highest`` is the top the middle of that kind may swim at;
rock wants to lie ``needs`` below that along a way right across, outside the picture too (x -10 to 10), somewhere between the
depths given."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from aquarium.service.world.cast import Cast
from aquarium.service.world.streams import KINDS, plan
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.window import Windows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", type=Path)
    ap.add_argument("--draws", type=int, default=100)
    ap.add_argument("--surface", type=float, help="metres; without it, the scene's own")
    a = ap.parse_args()
    if not all((a.scene / f).is_file() for f in ("reef.json", "reef_sdf.npz")):
        raise SystemExit(f"no reef.json and reef_sdf.npz in {a.scene}")
    reef, windows, cast = Terrain.load(a.scene), Windows(None), Cast(1)
    reef.surface_y = a.surface or reef.surface_y
    print(f"surface at {reef.surface_y:.2f} m")
    for kind, k in KINDS.items():
        size, rng = float(cast.length[cast.slots(k["species"])].max()), np.random.default_rng(5)
        drawn, clear = {-1: 0, 1: 0}, {-1: 0, 1: 0}
        for _ in range(a.draws):
            mood = k["pause"][0] if "pause" in k and rng.random() < k["pause"][1] else None
            side = int(_peek(rng))
            drawn[side] += 1
            clear[side] += plan(rng, kind, reef, windows, size, mood) is not None
        top = reef.surface_y - 0.45 - 0.3 * size - k["tube"][1]
        print(f"{kind:12s} from the left {clear[-1]:3d} of {drawn[-1]:3d}, from the right {clear[1]:3d} of {drawn[1]:3d}"
              f"   highest {top:.2f}, needs {0.75 * k['clear']:.2f} and likes {k['clear'] + k['tube'][1]:.2f}, depths {k['depth']}")


def _peek(rng) -> float:
    """The side that ``plan`` is about to draw, without drawing it."""
    state = rng.bit_generator.state
    side = rng.choice([-1.0, 1.0])
    rng.bit_generator.state = state
    return side


if __name__ == "__main__":
    main()

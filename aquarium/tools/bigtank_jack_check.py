"""Does the trevally swim in Unreal as bigtank_jack.swim() says, and is what it draws what bigtank_jack.DRAWN tells the world? The trevally is
moved and skinned by the sharks' two shaders, filled in with its own numbers, so this is bigtank_shark_check.py run on the trevally's modules
(`move`: the shader compiled here beside swim(); `compile`: both shaders through Microsoft's HLSL compiler; `seam`: the exported sheets where the
skin's bands join, after bigtank_export_jack), and one check of its own:

  wave     the record's three numbers do what the world is told they do: `amp` scales the drawn sideways travel from nothing (a glide: the body
           straight but for the bend) to envelope(s) at 1; `bend` is a curve of the spine that is the same at every moment of the beat; and the
           snout is not held (it swings as the envelope says).

    aquarium/tools/bigtank_cpu.sh --sim python -m aquarium.tools.bigtank_jack_check [wave] [move] [compile] [seam]      (nothing named: wave move compile)
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import bigtank_export_jack as X
from aquarium.tools import bigtank_jack as J
from aquarium.tools import bigtank_shark_check as K


def wave() -> bool:
    P = np.stack([np.zeros(101), np.zeros(101), np.linspace(0, 1, 101) - J.PIVOT], 1)          # the middle line
    phases, w, ok = np.linspace(0, 1, 48, False), J.DRAWN["wave"], True
    still = float(np.abs(J.swim(P, .3, 0, 0, w) - P).max())
    print(f"amp 0, no bend: the line moves {still:.1e} body lengths (straight)")
    ok &= still < 1e-9
    for amp in (.25, .5, .75, 1.0):
        x = np.array([J.swim(P, q, amp, 0, w)[:, 0] for q in phases])
        half = (x.max(0) - x.min(0)) / 2
        share = half / (amp * J.envelope(P[:, 2] + J.PIVOT))
        print(f"amp {amp:g}: half the sideways travel, of amp x envelope: snout {share[0]:.3f}, a quarter along {share[25]:.3f}, half way {share[50]:.3f}, "
              f"three quarters {share[75]:.3f}, tail tip {share[100]:.3f}  (snout {half[0]:.4f}, tail tip {half[100]:.4f} body lengths)")
        # the line keeps its length, which costs the tail's tip up to a tenth of its sweep at the full beat (bigtank_jack.DRAWN says so)
        ok &= bool(np.all(np.abs(share[[0, 25, 50, 75]] - 1) < .03)) and .88 < share[100] <= 1.0
    rad = .8
    alone = J.swim(P, 0, 0, rad, w)
    arc = np.degrees(np.arctan2(*(alone[100] - alone[99])[[0, 2]]) - np.arctan2(*(alone[1] - alone[0])[[0, 2]]))
    spread = 0.0
    for q in phases:                                                                            # the beat's own slope taken off: what is left is the bend
        a, b = J.swim(P, q, 1, rad, w), J.swim(P, q, 1, 0, w)
        turn = lambda v: np.arctan2(np.diff(v[:, 0]), np.diff(v[:, 2]))                         # noqa: E731
        spread = max(spread, float(np.abs((turn(a) - turn(b)) - turn(alone)).max()))
    print(f"bend {rad} rad at amp 0: the line turns {arc:.1f} degrees from snout to tail tip ({np.degrees(rad):.1f} asked); during the full beat the "
          f"bend's part of the line's angle differs from that by at most {np.degrees(spread):.3f} degrees at any place and moment")
    ok &= abs(arc - np.degrees(rad)) < 1.5 and np.degrees(spread) < .05
    print("  ->", "ok" if ok else "NOT ok")
    return ok


def _as_trevally(check):
    """One of the sharks' checks, with the trevally's modules where it reads the sharks'."""
    def run() -> bool:
        old = K.S, K.X
        K.S, K.X = J, X
        try:
            return check()
        finally:
            K.S, K.X = old
    return run


if __name__ == "__main__":
    todo = sys.argv[1:] or ["wave", "move", "compile"]
    checks = (("wave", wave), ("move", _as_trevally(K.move)), ("compile", _as_trevally(K.compile_all)), ("seam", _as_trevally(K.seam)))
    sys.exit(0 if all([f() for n, f in checks if n in todo]) else 1)

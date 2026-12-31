"""Does the trevally swim in Unreal as bigtank_jack.swim() says, and is what it draws what bigtank_jack.DRAWN tells the world? The trevally is
moved by the sharks' shader, filled in with its own numbers, so this is bigtank_shark_check.py run on the trevally's modules (`move`: the shader
compiled here beside swim(); `compile`: that shader and the trevally's own skin, bigtank_jack_skin.hlsl, through Microsoft's HLSL compiler;
`seam`: the exported sheets where the skin's bands join, after bigtank_export_jack), and two checks of its own:

  joint    the tail fin never parts from the body: at every moment of the full beat, straight and at the hardest bend either way, its root lies
           inside the stalk and the two overlap along the body
  wave     the record's three numbers do what the world is told they do: `amp` scales the drawn sideways travel from nothing (a glide: the body
           straight but for the bend) to envelope(s) at 1; `bend` is a curve of the spine that is the same at every moment of the beat; and the
           snout is not held (it swings as the envelope says).

    aquarium/tools/bigtank_cpu.sh --sim python -m aquarium.tools.bigtank_jack_check [wave] [joint] [move] [compile] [seam]      (nothing named: wave joint move compile)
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


def joint() -> bool:
    """The tail's root row and the body's last whole slice, moved together."""
    s = J.shape()
    P, skin, flat = s["points"], s["skin"], s["flat"]
    along = P[:, 2] + J.PIVOT
    body = skin >= 0
    fin = (skin < 0) & (along > J.TAIL[0][0][0] - 1e-6) & (along < 1.01) & (np.abs(P[:, 0]) < .004) & (flat[:, 0] < 1 + 1e-6) & (np.abs(P[:, 1]) <= J.TAIL[0][0][1] + 1e-3)
    fin &= along < J.TAIL[0][0][0] + 1e-3                                                      # the root row, both lobes, both faces
    ring = body & (np.abs(along - along[body][np.abs(along[body] - J.END).argmin()]) < 1e-4)   # the slice where the body, as the water has it, ends
    least, form = 1e9, J.Form()
    root = J.TAIL[0][0][0]
    inside = float(form.up(root)) - J.TAIL[0][0][1]
    for q in np.linspace(0, 1, 48, False):
        for b in (-X.BEND, 0, X.BEND):
            m = J.swim(P, q, 1.0, b, J.DRAWN["wave"])
            a, c = m[fin].mean(0), m[ring].mean(0)
            least = min(least, float(np.linalg.norm(c - a)) if (c - a)[2] > 0 or abs(b) > 0 else -1.0)
    ok = least > .03 and inside > 0 and int(fin.sum()) > 0 and int(ring.sum()) > 0
    print(f"the tail's root ({int(fin.sum())} points) lies {inside:.4f} body lengths under the stalk's skin and at least {least:.4f} in front of the "
          f"body's end ({int(ring.sum())} points) at every moment and bend")
    print("  ->", "ok" if ok else "NOT ok")
    return ok


NODES = {"bigtank_shark_move": K.NODES["bigtank_shark_move"],
         "bigtank_jack_skin": (("bigtank", "bigtank_jack_skin"),
                               f"{K.C.PLACE}, float Pix, float2 UV, float2 Kind, float4 VC, {K.C.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, "
                               "float3 V2, float4 Skin, float3 LP, float3 Up, float4 Wet, float4 Sheen, float4 Mirror, float4 Fin, float4 Eye",
                               "float3 Nrm, float Rough, float Spec, float Ao, float Metal, float3 Glow, float3 Sss")}


def _as_trevally(check):
    """One of the sharks' checks, with the trevally's modules where it reads the sharks'."""
    def run() -> bool:
        old = K.S, K.X, K.NODES
        K.S, K.X, K.NODES = J, X, NODES
        try:
            return check()
        finally:
            K.S, K.X, K.NODES = old
    return run


if __name__ == "__main__":
    todo = sys.argv[1:] or ["wave", "joint", "move", "compile"]
    checks = (("wave", wave), ("joint", joint), ("move", _as_trevally(K.move)), ("compile", _as_trevally(K.compile_all)), ("seam", _as_trevally(K.seam)))
    sys.exit(0 if all([f() for n, f in checks if n in todo]) else 1)

"""Does the fusilier swim in Unreal as bigtank_fusilier.swim() says, and do its shaders compile? It is moved by the sharks' vertex shader filled
in with its own numbers, so this is bigtank_shark_check.py run on the fusilier's modules, as bigtank_jack_check.py is for the trevally
(`wave`: the record's three numbers do what the world is told they do; `move`: the shader compiled here beside swim(); `compile`: the move
shader and the fusilier's own skin through Microsoft's HLSL compiler; `seam`: the exported sheets where the skin's bands join, after
bigtank_export_fusilier).

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_fusilier_check [wave] [move] [compile] [seam]      (nothing named: wave move compile)
"""
from __future__ import annotations

import sys

from aquarium.tools import bigtank_export_fusilier as X
from aquarium.tools import bigtank_fusilier as F
from aquarium.tools import bigtank_jack_check as JC
from aquarium.tools import bigtank_move_check as C
from aquarium.tools import bigtank_shark_check as K

NODES = {
    "bigtank_shark_move": K.NODES["bigtank_shark_move"],
    "bigtank_fusilier_skin": (("bigtank", "bigtank_fusilier_skin"),
                              f"{C.PLACE}, float2 UV, float2 Kind, float4 VC, {C.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, float3 V2, "
                              "float4 Skin, float3 LP, float4 Wet, float4 Sheen, float4 Fin, float3 Up",
                              "float3 Nrm, float Rough, float Spec, float Ao, float Metal, float3 Sss, float3 Glow"),
}


def _as_fusilier(check):
    """One of the sharks' or the trevally's checks, with the fusilier's modules where it reads theirs."""
    def run() -> bool:
        old = K.S, K.X, K.NODES, JC.J
        K.S, K.X, K.NODES, JC.J = F, X, NODES, F
        try:
            return check()
        finally:
            K.S, K.X, K.NODES, JC.J = old
    return run


def main(asked) -> int:
    todo = asked or ["wave", "move", "compile"]
    checks = (("wave", JC.wave), ("move", K.move), ("compile", K.compile_all), ("seam", K.seam))
    return 0 if all([_as_fusilier(f)() for n, f in checks if n in todo]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

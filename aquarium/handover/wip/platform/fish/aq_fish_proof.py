"""The fish material in a scene script, for the dry run only (unreal_dry.py --python <this folder>): a tank's, a clear one, and one in the reef's sea with a scene's
own movement and paint. Never sent to Unreal."""
import aq_scene
import aq_scene_fish as A
import aq_tank_shell

S = aq_scene.Scene("FishProof", tank=True, vectors={"SunDir": (.3, .2, .9, 1), "SkyColor": (1, 1, 1, 1)})
O = aq_scene.Scene("FishProof", vectors={"SunDir": (.3, .2, .9, 1), "SkyColor": (1, 1, 1, 1)})

RIPPLE = """float edge = smoothstep(0.05, 0.16, abs(p.y)) * VC.g;                 // a discus rows with a wave along the edge of its long fins
p.x += Much * 0.02 * edge * sin(6.2831853 * (Pect - 2.0 * s));
bz.x += Much * 0.02 * edge * 6.2831853 * -2.0 * cos(6.2831853 * (Pect - 2.0 * s));"""
BARS = "base *= 1.0 - Dark * 0.6 * smoothstep(0.2, 0.6, sin(LP.x * 0.6)) * (1.0 - VC.g);"
SEA = """struct AQ { float4 sun, sky; float3 to_sun() { return normalize(sun.xyz); } float3 veil(float3 d) { return float3(0.02, 0.10, 0.18) * exp(d.z); }
float water_path(float3 a, float3 b, float3 c, float n) { return length(a - b) * 0.01; } float3 tint(float p) { return exp(-float3(0.3, 0.05, 0.02) * p); }
float hash(float2 p) { float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
float3 lum3(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)).xxx; } };
AQ aq; aq.sun = SunDir; aq.sky = SkyColor;"""


def tank():
    aq_tank_shell.collection()
    S.collection()
    A.fish(S)
    A.fish(S, "FishClear", clear=True)
    A.instances(S)


def sea():
    A.fish(O, "FishSea", water=lambda g: {"code": SEA, "inputs": {"SunDir": g.mpc("SunDir"), "SkyColor": g.mpc("SkyColor")}},
           own_move=lambda g: {"code": RIPPLE, "inputs": {"Much": A.extra(g, 1)}}, own_skin=lambda g: {"code": BARS, "inputs": {"Dark": g.vertex(A.extra(g, 0))}})


def open_water():
    import aq_open_water
    W = aq_open_water._Shown(aq_scene.Scene("OpenWater"))
    A.fish(W.S, "Fish", water=W.fish)


bring, materials, level, still, live, leave = S.steps(lambda st, screen: S.shells(st), {"tank": tank, "sea": sea, "open": open_water})

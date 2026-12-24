"""The example scene's meshes, maps and import rows (aquarium/handover/platform/scene-script.md): one small fish, one stone, one tank. Plain shapes: it shows the way
from numbers to Unreal, not how a fish should look (that is scene_fish.py).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.platform_example           # everything into <workspace>/assets/platform/; a few seconds
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.platform_example check     # the movement shader's own text beside posed(), in millimetres
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import scene_glb as G

SCENE = G.scene_file("platform")
FISH, TANK = SCENE["species"][0], SCENE["tanks"][0]


def fish(rows=72, round_=28):
    """One length long, nose -Z, back +Y, its right +X, the origin at `pivot` of the length: a flat-sided body that runs out into an upright tail."""
    s = np.linspace(0, 1, rows)
    high = np.interp(s, [0, .04, .15, .38, .62, .76, .80, .88, 1], [.012, .055, .115, .165, .125, .062, .060, .115, .150])
    wide = np.interp(s, [0, .04, .15, .38, .62, .76, .84, 1], [.010, .035, .058, .066, .042, .018, .006, .002])
    a = np.linspace(0, 2 * np.pi, round_ + 1)                                 # one more than it needs: the map's seam, along the belly
    x, y = wide[:, None] * np.sin(a), -high[:, None] * np.cos(a)
    x = x * (1 - .35 * np.abs(np.cos(a)) ** 3)
    z = s[:, None] - FISH["pivot"] - .05 * np.clip((s[:, None] - .8) / .2, 0, 1) * (1 - np.abs(np.cos(a)))       # the tail's edge a little hollow
    P = np.stack([x, y, np.broadcast_to(z, x.shape)], -1).reshape(-1, 3)
    i, j = (q.ravel() for q in np.meshgrid(np.arange(rows - 1), np.arange(round_), indexing="ij"))
    w = round_ + 1
    F = np.concatenate([np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j], 1), np.stack([i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], 1)])
    uv = np.stack([np.repeat(s, w), np.tile(a / (2 * np.pi), rows)], 1)
    return P, _outward(P, F), uv, np.stack([np.repeat(s, w), np.zeros(rows * w)], 1)


def stone(rows=60, round_=96):
    """About 1 m across: a ball pushed about by a few broad waves and many fine ones, flat where it stands."""
    rng = np.random.default_rng(3)
    v, u = np.meshgrid(np.linspace(1e-3, np.pi - 1e-3, rows), np.linspace(0, 2 * np.pi, round_ + 1), indexing="ij")
    D = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    r = np.full(len(D), .46)
    for size, tall, n in ((2.2, .05, 6), (6, .018, 10), (17, .006, 14)):
        for k in rng.normal(size=(n, 3)):
            r += tall * np.abs(np.sin(D @ (k * size) + rng.uniform(0, 7))) / np.sqrt(n) * 1.6 - tall / np.sqrt(n)
    P = D * r[:, None] * [1, .62, .8]
    P[:, 1] = np.maximum(P[:, 1], -.16)
    w = round_ + 1
    i, j = (q.ravel() for q in np.meshgrid(np.arange(rows - 1), np.arange(round_), indexing="ij"))
    F = np.concatenate([np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j], 1), np.stack([i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], 1)])
    return P, _outward(P, F), np.stack([u.ravel() / np.pi, v.ravel() / np.pi], 1)


def _outward(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    F = F[np.linalg.norm(n, axis=1) > 1e-12]
    return F if (np.einsum("ij,ij->i", P[F[:, 0]], np.cross(P[F[:, 1]], P[F[:, 2]]))).sum() > 0 else F[:, ::-1]


def posed(P, phase, amp, bend):
    """The rule of platform_fish_move.hlsl, in the body's own frame and lengths."""
    a0, a1, a2 = FISH["swing"]
    wave, pivot = FISH["wave"], FISH["pivot"]

    def angle(s):
        k = 2 * np.pi * (phase - s / wave)
        return np.arctan(amp * ((a1 + 2 * a2 * s) * np.sin(k) - (a0 + a1 * s + a2 * s * s) * 2 * np.pi / wave * np.cos(k))) + bend * FISH["bend_full"] * (s - pivot)
    s = np.clip(P[:, 2] + pivot, 0, 1)
    fine = (np.arange(400) + .5) / 400                                        # the middle line, added up finely: the shader takes eight steps
    a = angle(pivot + (s - pivot)[:, None] * fine)
    cx = (s - pivot) * np.sin(a).mean(1) + amp * (a0 + a1 * pivot + a2 * pivot ** 2) * np.sin(2 * np.pi * (phase - pivot / wave))
    cz, t = (s - pivot) * np.cos(a).mean(1), angle(s)
    return np.stack([cx + np.cos(t) * P[:, 0], P[:, 1], cz - np.sin(t) * P[:, 0] + (P[:, 2] + pivot - s) * np.cos(t)], 1)


def check() -> bool:
    from aquarium.tools.shader_run import compiled, far, text
    a = FISH["swing"]
    f = compiled(text("platform_fish_move", A0=a[0], A1=a[1], A2=a[2], WAVE=FISH["wave"], PIVOT=FISH["pivot"], BEND=FISH["bend_full"]),
                 {"LP": 3, "Nl": 3, "Ex": 3, "Ey": 3, "Ez": 3, "Phase": 1, "Amp": 1, "Bend": 1}, {"Nrm": 3})
    P = fish()[0]
    ue = np.stack([-P[:, 2], P[:, 0], P[:, 1]], 1) * 100                       # as the importer turns it
    size, worst, reach = FISH["length"], 0.0, 0.0
    for phase in np.linspace(0, 1, 8, False):
        for amp, bend in ((1, 0), (.6, .8), (.3, -1), (0, .5)):
            o = f(LP=ue, Nl=(0, 0, 1), Ex=(size, 0, 0), Ey=(0, size, 0), Ez=(0, 0, size), Phase=phase, Amp=amp, Bend=bend)["return"]
            now = posed(P, phase, amp, bend)
            d = far((ue * size + o)[:, [1, 2, 0]] * [1, 1, -1] / 100, now * size, 1000)
            worst, reach = max(worst, d["worst"]), max(reach, float(np.linalg.norm(o, axis=1).max()))
    print(f"the shader beside the Python: {worst:.3f} mm apart at worst on a fish of {size:g} m; its own movement reaches {reach:.2f} cm (the row says {FISH['wpo_cm']})")
    return worst < .3 and reach <= FISH["wpo_cm"]


def maps(out) -> None:
    from PIL import Image
    rng = np.random.default_rng(5)
    h, w = 512, 1024
    s, a = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    back = .5 - .5 * np.cos(2 * np.pi * a)                                     # 0 the belly, 1 the back
    bars = sum(np.exp(-((s - c) / .022) ** 2) for c in (.26, .38, .50, .62, .73))
    eye = np.hypot((s - .085) * 1.0, (np.abs(a - .5) - .21) * .55)              # one on each side
    for name, body, dark in (("T_Platform_Fish_C", (236, 178, 38), (60, 44, 26)), ("T_Platform_Fish_v1_C", (70, 128, 206), (18, 26, 62))):
        c = np.array(body, float) * (.72 + .28 * (1 - back))[..., None]
        m = np.clip(.75 * bars * (.35 + .65 * back) + np.clip((back - .93) * 9, 0, .8), 0, 1)[..., None]
        c = c * (1 - m) + np.array(dark) * m
        c = np.where((eye < .034)[..., None], (232, 226, 200), c)
        c = np.where((eye < .021)[..., None], (8, 8, 10), c)
        Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(out / f"{name}.png")
    g = np.zeros((512, 512))
    for k in (4, 8, 16, 32, 64, 128):
        r = Image.fromarray(np.tile(rng.uniform(size=(k, k)), (3, 3)).astype(np.float32), "F").resize((1536, 1536), Image.Resampling.BICUBIC)
        g += np.asarray(r)[512:1024, 512:1024] / k ** .55
    g = (g - g.min()) / np.ptp(g)
    Image.fromarray(np.clip(np.array((108, 98, 86)) * (.35 + 1.1 * g[..., None]), 0, 255).astype(np.uint8)).save(out / "T_Platform_Stone_C.png")


def export() -> None:
    from aquarium.service.world import tank_shell as TS
    from aquarium.tools import tank_shell_export as TE
    out = G.folder("platform")
    P, F, uv, line = fish()
    G.glb(out / "SM_Platform_Fish.glb", "SM_Platform_Fish", P, F, G.smooth(P, F), [uv, line], np.ones((len(P), 4)))
    P, F, uv, line = fish(24, 12)                                              # the same body in fewer pieces, for when it is small in the picture
    G.glb(out / "fish_far.glb", "fish_far", P, F, G.smooth(P, F), [uv, line], np.ones((len(P), 4)))
    P, F, uv = stone()
    G.glb(out / "SM_Platform_Stone.glb", "SM_Platform_Stone", P, F, G.smooth(P, F), [uv], np.ones((len(P), 4)))
    maps(out)
    TE.write("platform", "Platform", {TANK["screen"]: TS.read(TANK["shell"])})
    o = TS.place(TS.panes()[TANK["screen"]])
    one = lambda mesh, at, **k: G.pose(mesh, o + at, FISH["length"], **k)      # noqa: E731
    G.write_spec("platform",
                 meshes={"SM_Platform_Fish": dict(material="Fish_Gold", uv_sets=2, looks={1: "Fish_Blue"}, lods=[("fish_far.glb", .03)]), "SM_Platform_Stone": dict(material="Stone", nanite=True)},
                 maps={n: (f"{n}.png", "color") for n in ("T_Platform_Fish_C", "T_Platform_Fish_v1_C", "T_Platform_Stone_C")},
                 poses={"first": [one("SM_Platform_Fish", (-.22, .46, -.22), yaw=78, phase=.2, amp=.8, bend=.15), one("SM_Platform_Fish_v1", (-.02, .60, -.40), yaw=-65, phase=.6, amp=.5, bend=-.6)]})


if __name__ == "__main__":
    sys.exit(0 if (check() if "check" in sys.argv[1:] else export() is None) else 1)

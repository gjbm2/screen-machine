"""What the engine needs to draw bubbles (aquarium/unreal/Python/aq_bubbles.py): the shared mesh of quads, and for the bubbles' own test level a recording of the
film tool's dives, so that a still or a clip of the engine shows the very moment that bubbles_film.py draws. No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.bubbles_engine                   # everything into <workspace>/assets/bubbles/
    ... python -m aquarium.tools.bubbles_engine mesh | tape | spec                          # one of them; `spec` last, always
    ... python -m aquarium.tools.bubbles_engine film OUT.jpg 120 [width]                    # the processor's picture of the recording's frame 120

Then, as a job of the queue: scene_still --module aq_bubbles --name bubbles_1 --steps bring,materials,level,still --size 1920x1080
--call "level=level(moment=120)". moment -1 and frames=240: the recording runs.
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import bubbles as B
from aquarium.tools import bubbles_film as F
from aquarium.tools import scene_glb as G

FIRST, SECONDS, RATE, BIRD_RATE = 2.0, 8.0, 30, 20                # the recording: from this second of the shot, so long, moments a second
POINTS = 128
NEAR = 10.0                                                       # cm: the engine's near plane, and the film's
OUT = G.folder("bubbles")
SHOT = "sea"


def mesh(quads: int, haze=False) -> None:
    """points x quads quads, numbered 0 to quads - 1 a point: the first LINES of them the haze's, in a mesh of their own (haze), the rest the bubbles'.
    Every one is a scrap somewhere in a box of 2 m (its instance is as large as the scene, so that it is never culled); the shader puts it in its place."""
    slot, k = (q.ravel() for q in np.meshgrid(np.arange(POINTS), np.arange(quads), indexing="ij"))
    keep = (k < F.LINES) == haze
    slot, k = slot[keep], k[keep]
    n = len(slot)
    corner = np.array([[0, 0], [1, 0], [0, 1], [1, 1]], float)
    at = np.random.default_rng(0).uniform(-1, 1, (n, 3))
    at[:8] = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
    P = np.repeat(at, 4, 0)
    P[:, :2] += np.tile(corner * .002, (n, 1))
    uv1 = np.stack([slot + (k + .5) / quads, np.zeros(n)], 1)
    faces = (np.arange(n)[:, None, None] * 4 + np.array([[0, 1, 2], [2, 1, 3]])[None]).reshape(-1, 3)
    name = "SM_Bubbles_Haze" if haze else f"SM_Bubbles_Q{quads}"
    G.glb(OUT / f"{name}.glb", name, P, faces, np.tile([0, 0, 1.0], (4 * n, 1)), [np.tile(corner, (n, 1)), np.repeat(uv1, 4, 0)], np.ones((4 * n, 4)))


def packed(N) -> np.ndarray:
    """A direction as one whole number (2 x 11 bits on the eight faces of a double pyramid): the shader's `way` undoes it."""
    N = N / np.maximum(np.abs(N).sum(1, keepdims=True), 1e-9)
    e = np.where(N[:, 2:] < 0, (1 - np.abs(N[:, 1::-1])) * np.where(N[:, :2] >= 0, 1.0, -1.0), N[:, :2])
    q = np.rint((e + 1) * 1023.5)
    return q[:, 0] + 2048 * q[:, 1]


def bird() -> None:
    from aquarium.tools import penguins_motion as M
    n = len(M.COLOURS)
    rest = M.points({q: np.zeros((1, *np.shape(F.tape()[0][q])[1:])) for q in M.Birds.POSE})
    uv = np.stack([np.arange(n) + .5, np.zeros(n)], 1)
    G.glb(OUT / "SM_Bubbles_Bird.glb", "SM_Bubbles_Bird", rest * (1.0 / np.abs(rest).max()), M.FACES, G.smooth(rest, M.FACES), [uv, uv], np.ones((n, 4)))


def shot(size=(320, 180)):
    return F.Shot(SHOT, size)


def tape() -> None:
    """T_Bubbles_Tape: rows x moments of the SHAPE rows, as they are sent. T_Bubbles_Birds: every point of every bird."""
    from aquarium.tools.jellies_still import exr
    s = shot()
    frames, rows = int(SECONDS * RATE), s.air.n
    out = np.zeros((frames * rows, 2 * POINTS, 4), np.float32)
    M, n, many = s.M, len(s.rest), len(s.cast)
    birds = np.zeros((2 + int(SECONDS * BIRD_RATE) * many, n + 1, 4), np.float32)
    birds[0, :n, :3], birds[1, :n, :3], birds[1, :n, 3] = s.M.COLOURS, s.rest, packed(s.restn)
    todo = {round((FIRST + i / RATE) * 60): ("air", i) for i in range(frames)}
    flock = {round((FIRST + i / BIRD_RATE) * 60): i for i in range(int(SECONDS * BIRD_RATE))}
    for tick in sorted({*todo, *flock}):
        s.to(tick / 60)
        if tick in todo:
            which, tex = s.air.points()
            out[todo[tick][1] * rows + which] = tex
        if tick in flock:
            X, R, _, _, on = s.now()
            for j, k in enumerate(on):
                row = birds[2 + flock[tick] * many + j]
                if k >= 0:
                    tp = s.tapes[s.cast[j][0]]
                    U = F.UE(M.points({q: tp[q][k:k + 1] for q in M.Birds.POSE}) @ R[j].T + X[j])
                    row[:n, :3], row[:n, 3] = U, packed(s._normals(U))
                row[n] = (s.birds.coat[j], k >= 0, 0, 0)
    exr(OUT / "tape.exr", out)
    exr(OUT / "birds.exr", birds)
    np.savez(OUT / "tape.npz", tape=out, birds=birds, rows=rows, many=many)
    print("recorded", out.shape, birds.shape, s.air.report())


def camera() -> dict:
    """The shot's camera as aq_level.camera takes it."""
    s = F.SHOTS[SHOT]
    eye, look = F.UE(np.array(s["eye"], float)), F.UE(np.array(s["look"], float))
    d = (look - eye) / np.linalg.norm(look - eye)
    return {"loc": eye.tolist(), "rot": [float(np.degrees(np.arcsin(d[2]))), float(np.degrees(np.arctan2(d[1], d[0]))), 0.0], "near": NEAR, "sensor": [36.0, 36.0 * 9 / 16],
            "focal": float(18.0 / np.tan(s["field"] / 2)), "shift": [0.0, 0.0]}


def spec() -> None:
    d = np.load(OUT / "tape.npz")
    a, b, rows, many = d["tape"].shape, d["birds"].shape, int(d["rows"]), int(d["many"])
    G.write_spec("bubbles", meshes={**{f"SM_Bubbles_Q{q}": dict(material="Bubbles", uv_sets=2) for q in (256, 128, 64)}, "SM_Bubbles_Haze": dict(material="BubblesHaze", uv_sets=2),
                         "SM_Bubbles_Bird": dict(material="Bird", uv_sets=2)},
                 maps={"T_Bubbles_Tape": ("tape.exr", "hdr", "clamp"), "T_Bubbles_Birds": ("birds.exr", "hdr", "clamp")},
                 numbers={"rows": rows, "first_row": 0, "points": POINTS, "frames": int(SECONDS * RATE), "rate": RATE, "birds": many, "bird_points": b[1] - 1, "bird_rate": BIRD_RATE,
                          "camera": camera(), "tapes": [["T_Bubbles_Tape", a[1], a[0]], ["T_Bubbles_Birds", b[1], b[0]]]})


def picture(moment: int, width=1920, look=F.LOOK, birds=True, **more):
    """The processor's picture of that moment of the recording, as the engine is given it."""
    d = np.load(OUT / "tape.npz")
    s = shot((width, width * 9 // 16 // 2 * 2))
    s.s = {**s.s, "bubbles": look, "near": NEAR, **more}
    s.k = round((FIRST + moment / RATE) * 60)
    rows, tex = int(d["rows"]), d["tape"]
    tex = tex[moment * rows:(moment + 1) * rows]
    tex = tex[tex[:, 1::2, 1].max(1) > 0]
    row = d["birds"][2 + moment * BIRD_RATE // RATE * int(d["many"]):][:int(d["many"]), -1]
    s.birds.ml = row[:, 0].astype(float) * s.birds.cap
    if not birds:
        s.cast = []
    s.air.points = lambda: (None, tex)
    return s.picture(), s


if __name__ == "__main__":
    a = sys.argv[1:] or ["mesh", "tape", "spec"]
    if a[0] == "film":
        from PIL import Image
        im, s = picture(int(a[2]), int(a[3]) if len(a) > 3 else 1920)
        Image.fromarray(im).save(a[1], quality=93)
        print("painted", round(s.painted / im.shape[0] / im.shape[1], 2), "times the picture")
    else:
        for w in a:
            if w == "mesh":
                for q in (256, 128, 64):
                    mesh(q)
                mesh(F.LINES, True)
                bird()
            else:
                {"tape": tape, "spec": spec}[w]()

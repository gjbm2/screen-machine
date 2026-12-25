"""The planted world filmed with its real shapes and skins through both TVs, on the processor: what the engine will draw, before the engine.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_together"
    $PY tape TAPE.npz 10 [--seed=5] [--after=40]                 # the world's own bodies and record numbers, fifteen a second
    SCENE_FILM_SS=1 $PY film OUT.mp4 TAPE.npz [--tv=left|right] [--px=640] [--from=0] [--to=10] [--window=x0,x1,y0,y1]
    $PY stills OUT.jpg TAPE.npz T1,T2,... [--tv=left] [--px=640] [--window=x0,x1,y0,y1]     # a strip of frames; a window of the glass to look close

The set is drawn once (planted_shapes.furnish, the scene's meshes through planted_set.hlsl), with its lamp shadows; each frame only the animals are drawn
over it: every discus, tetra and falling leaf at the world's place and turn, moved by the real vertex shaders (fins_move.hlsl with this view's own pieces)
with the numbers the world writes into its record, and painted by fish_skin.hlsl with this view's pieces. The animals cast no shadow on the set here.
The water is planted_shapes' plain tank (the shell's part in the engine).
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from aquarium.tools import planted_discus as D
from aquarium.tools import planted_shapes as PS
from aquarium.tools import planted_tetra as T
from aquarium.tools import scene_fish as F
from aquarium.tools.scene_film import SS

FPS = 15
SCREENS = {"left": "south-screen", "right": "north-screen"}


# ------------------------------------------------------------------------------------------------------------- the tape

def tape(path, seconds, seed=5, after=40.0):
    from aquarium.service import panes
    from aquarium.service.world import planted as W
    from aquarium.tools.scene_glb import eye, scene_file
    w = W.World(None, seed, panes.as_views(panes.panes(**eye(scene_file("planted")))))
    for _ in range(int(after * 60)):
        w.step()
    c, ros = w.cast, w.cast.roster()
    d, t_ = c.slots("discus"), w.t_
    frames = []
    for k in range(int(seconds * 60)):
        if k % (60 // FPS) == 0:
            st = w.b.state()
            x = np.column_stack([st["x"], w.bars, w.fins_up, w.b.now.couple])
            ts = w.tetras.state()
            frames.append({"dX": w.b.X - w.origin[w.tank[d]], "dR": w.b.R.copy(), "dph": np.column_stack([st[q] for q in ("phase", "amp", "bend", "pect", "pamp")]), "dk": st["k"], "dx": x,
                           "tX": w.tetras.X - w.origin[w.tank[t_]], "tR": w.tetras.R.copy(), "tph": np.column_stack([ts[q] * np.ones(len(w.tetras.X)) for q in ("phase", "amp", "bend", "pect", "pamp")]),
                           "lX": w.leaves.X - w.origin[w.leaves.room] if w.leaves else np.zeros((0, 3)), "lR": w.leaves.R.copy() if w.leaves else np.zeros((0, 3, 3))})
        w.step()
    out = {k: np.stack([f[k] for f in frames]).astype(np.float32) for k in frames[0]}
    names = {s["id"]: s["name"] for s in c.species}
    np.savez_compressed(path, dtank=w.tank[d], ttank=w.tank[t_], dL=c.length[d], tL=c.length[t_], dvar=ros["variant"][d], tvar=ros["variant"][t_],
                        tname=np.array([names[int(s)] for s in ros["species"][t_]]), lL=c.length[c.slots("leaf")] if w.leaves else np.zeros(0), **out)
    print(f"{seconds:g} s from {after:g} s of seed {seed}: {path}")


# ------------------------------------------------------------------------------------------------------------- the drawing

class Runs:
    """Each look's compiled shaders, once; run with a fish's own numbers each frame."""

    def __init__(self):
        from aquarium.tools.shader_run import compiled, text
        own = lambda n: text(f"planted_discus_{n}")      # noqa: E731
        self.dmove = compiled(text("fins_move", OWN=own("move")), {**F.MOVE_IN, "VC": 3, "Raised": 1, "Press": 1, "Back": 4, "Belly": 4}, {"Turned": 4})
        code = text("fins_tank_water", "fish_skin")
        for a, b in (("max(fwidth(LP.x), fwidth(LP.z))", "Wide"), ("Parameters.TangentToWorld", "TBN"), ("Parameters.TwoSidedSign", "1.0"), ("float3 orm = ", own("skin") + "\nfloat3 orm = ")):
            code = code.replace(a, b, 1)
        self.dskin = compiled(code, {**F.SKIN_IN, "Bars": 1, "Flat": 3, "Lines0": 4, "Lines1": 4, "Much0": 4, "Much1": 4}, F.SKIN_OUT, ["BaseTex", "NormalTex", "OrmTex"])
        self.tetra = T.shaders()
        self.looks = list(D.LOOKS)
        self.fish = {n: D.build(n) for n in self.looks}
        self.tfish = {"cardinal": [T.build("cardinal"), T.build("duller")], "neon": [T.build("neon"), T.build("neon_pale")]}

    def discus(self, v, x):
        name = self.looks[int(v)]
        q, scale = D.own_numbers(name), self.fish[name].numbers["Scales"][0]
        raised, press, dark = float(x[3]), float(x[4]), float(x[2])
        return self.fish[name], {"move": lambda **k: self.dmove(**k, VC=(0, 0, 0), Raised=raised, Press=press, Back=q["Back"], Belly=q["Belly"]),
                                 "skin": lambda **k: self.dskin(**k, Bars=dark, Flat=np.asarray(k["LP"]) / scale, **{n: q[n] for n in ("Lines0", "Lines1", "Much0", "Much1")})}


def placed(view, fish, runs, L, X, R, state, level=1):
    """planted_shapes.swim with the body's own axes (right, up, tail as columns, the tank's frame) in place of yaw, pitch and roll."""
    m = fish.level[level]
    turn = PS.UE @ np.stack([-R[:, 2], R[:, 0], R[:, 1]], 1)
    P, _, got = F._moved(runs["move"], m, fish.numbers, turn, L, state)
    W_ = (P @ F._UE.T) @ turn.T * L @ PS.UE + X
    solid = fish.maps["base"][..., 3].astype(np.float32) / 255
    nor, tan, bit = (q @ F._UE.T @ turn.T for q in F._tangents(m))
    maps_ = _maps(fish)
    scale, seed = fish.numbers["Scales"][0], (X[0] * 7.3 + X[1] * 3.1) % 1

    def shade(at_, eye, sun):
        Q = at_(W_)
        lamp = (-PS.LAMP["z"] * 100, np.mean(PS.LAMP["x"]) * 100, PS.LAMP["y"] * 100, np.ptp(PS.LAMP["x"]) * 50)
        s = runs["skin"](TBN=np.stack([PS.UNIT(at_(tan)), PS.UNIT(at_(bit)), PS.UNIT(at_(nor))], 1).reshape(-1, 9), Wide=.01, WP=Q @ PS.UE.T * 100, Cam=PS.UE @ eye.eye * 100, Fwd=(1.0, 0, 0),
                         Near=0.0, UV=at_(m["uv0"]), VC=at_(m["colours"][:, :3]), BaseTex=maps_["base"], NormalTex=maps_["normal"], OrmTex=maps_["orm"], UpTurn=at_(got["Turned"]),
                         LP=at_(m["points"] @ F._UE.T * 100) * scale, Seed=seed, Sheen=fish.numbers["Sheen"], LampA=lamp, LampB=lamp, Room=PS.ROOM, Warm=(*PS.WARM, 1.0))
        v = PS.UNIT(eye.eye - Q)
        n = s["Nrm"] @ PS.UE
        n = np.where((n * v).sum(1, keepdims=True) < -.05, -n, n)
        light = sun.light(Q + .006 * n) if sun else 1.0
        return PS.lit(s["return"], n, v, Q, s["Rough"][:, 0], s["Spec"][:, 0], 1.0, light, s["Glow"], s["Sss"])
    view.add(W_, m["faces"], shade, m["uv0"], solid, casts=False)


_MAPS = {}


def _maps(fish):
    from aquarium.tools.assets_gltf import srgb_to_linear
    if id(fish) not in _MAPS:
        m = {k: np.concatenate([a.astype(np.float32) / 255, np.ones((*a.shape[:2], 4 - a.shape[2]), np.float32)], 2) for k, a in fish.maps.items()}
        m["base"][..., :3] = srgb_to_linear(m["base"][..., :3])
        m["normal"][..., 1] = 1 - m["normal"][..., 1]
        _MAPS[id(fish)] = m
    return _MAPS[id(fish)]


def leaf(view, m, L, X, R):
    """The falling leaf: the litter's own paint (planted_set.hlsl, Kind 1), at its place and turn."""
    run, maps_ = PS._set_skin()
    pts = (m.points * L) @ R.T + X
    nrm = m.normals @ R.T
    Tn, B = (q @ R.T for q in F._tangents({"points": m.points, "faces": m.faces, "uv0": m.uv0, "normals": m.normals})[1:])

    def shade(at, eye, sun):
        Q, nn = at(pts), PS.UNIT(at(nrm))
        v = PS.UNIT(eye.eye - Q)
        back = (nn * v).sum(1, keepdims=True) < 0
        s = run(Kind=1, UV=at(m.uv0), Id=at(m.uv1), VC=at(m.colours), TBN=np.stack([PS.UNIT(at(Tn)), PS.UNIT(at(B)), nn], 1).reshape(-1, 9), **dict(zip(("BaseTex", "NormalTex", "OrmTex"), maps_["leaf"])))
        nor = np.where(back, -s["Nrm"], s["Nrm"])
        light = sun.light(Q + .004 * nor) if sun else 1.0
        return PS.lit(s["return"], nor, v, Q, s["Rough"][:, 0], s["Spec"][:, 0], s["Ao"][:, 0], light, 0.0, s["Sss"])
    view.add(pts, m.faces, shade, casts=False)


class Painter:
    def __init__(self, tp, tv="left", px=640, window=None):
        from aquarium.tools import planted_green as G
        self.tp, self.screen, self.px, self.window = tp, SCREENS[tv], px, window
        self.k = 0 if tv == "left" else 1
        v = PS.View(px, window, SS, self.screen)
        if v.key == "green":
            PS.furnish(v, (), 1.0, green=G.NAMES["green"])
        else:
            PS.furnish(v, ("wood", "leaves", "twigs", "sand"), 1.0, green=G.NAMES["discus"])
        self.zb, self.ids, self.bary = v.zb.copy(), v.ids.copy(), v.bary.copy()
        self.sun = PS.Shade(v.casts)
        self.base = self._linear(v, self.sun)
        self.runs = Runs()
        self.leafm = G.falling()

    def _linear(self, v, sun, back=None):
        """planted_shapes.View.picture, in linear light and at full size, with the lamp's shadow map given."""
        PS.use(v.key)
        loss, veil = np.array(v.tank["shell"]["loss"]), np.array(v.tank["shell"]["veil"])
        out = v.water() if back is None else back.copy()
        for i, (F_, shade, Q, dim) in enumerate(v.things):
            y, x = np.nonzero(v.ids == i)
            if not len(y):
                continue
            b = v.bary[y, x]
            w = np.stack([b[:, 0], b[:, 1], 1 - b[:, 0] - b[:, 1]], 1)
            f = F_[b[:, 2].astype(np.int64)]
            at = lambda a: (np.asarray(a)[f] * w[..., None]).sum(1)      # noqa: E731, B023
            c = shade(at, v, sun)
            P = at(Q)
            t = (v.eye[2] / (v.eye[2] - P[:, 2] / PS.K))[:, None]
            far = np.linalg.norm(P - (v.eye + (P / (1, 1, PS.K) - v.eye) * t), axis=1)[:, None]
            out[y, x] = c * dim * np.exp(-far * loss) + veil * (1 - np.exp(-far * 1.2))
        return out

    def frame(self, j) -> Image.Image:
        tp, k = self.tp, self.k
        v = PS.View(self.px, self.window, SS, self.screen)
        v.zb[:], v.ids[:] = self.zb, -1                                      # the set's depths stand; its pixels are drawn already
        for i in np.flatnonzero(tp["dtank"] == k):
            f, runs = self.runs.discus(tp["dvar"][i], tp["dx"][j, i])
            st = (*tp["dph"][j, i], tuple(tp["dk"][j, i]), tuple(tp["dx"][j, i, :2]))
            placed(v, f, runs, float(tp["dL"][i]), tp["dX"][j, i], tp["dR"][j, i], st, 0 if self.px > 900 or self.window else 1)
        for i in np.flatnonzero(tp["ttank"] == k):
            f = self.runs.tfish[str(tp["tname"][i])][min(int(tp["tvar"][i]), 1)]
            st = (*tp["tph"][j, i], (0.0, 0.0, 0.0), (0.0, 0.0))
            placed(v, f, self.runs.tetra, float(tp["tL"][i]), tp["tX"][j, i], tp["tR"][j, i], st, 1)
        if k == 0:
            for i in range(len(tp["lL"])):
                leaf(v, self.leafm, float(tp["lL"][i]), tp["lX"][j, i], tp["lR"][j, i])
        out = self._linear(v, self.sun, self.base)
        pic = out.reshape(v.h // v.ss, v.ss, v.w // v.ss, v.ss, 3).mean((1, 3))
        pic = pic * (1 + pic / 9) / (1 + pic)
        return Image.fromarray((np.clip(np.where(pic <= .0031308, pic * 12.92, 1.055 * np.maximum(pic, 1e-9) ** (1 / 2.4) - .055), 0, 1) * 255).astype(np.uint8))


def film(path, tp, tv="left", px=640, first=0.0, last=None, window=None):
    import subprocess
    import time
    pt = Painter(tp, tv, px, window)
    n = len(tp["dX"])
    a, b = int(round(first * FPS)), min(int(round((last if last is not None else n / FPS) * FPS)), n)
    t0 = time.process_time()
    pics = [pt.frame(j) for j in range(a, b)]
    w, h = pics[0].size
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                          "-crf", "20", "-threads", "1", str(path)], stdin=subprocess.PIPE)
    for q in pics:
        p.stdin.write(np.asarray(q).tobytes())
    p.stdin.close()
    p.wait()
    print(f"{path}: {b - a} frames, {(time.process_time() - t0) / max(b - a, 1):.1f} s of processor a frame")


def stills(path, tp, times, tv="left", px=640, window=None, across=4):
    pt = Painter(tp, tv, px, window)
    cells = [pt.frame(min(int(round(t * FPS)), len(tp["dX"]) - 1)) for t in times]
    w, h = cells[0].size
    page = Image.new("RGB", (across * w, -(-len(cells) // across) * h))
    for j, c in enumerate(cells):
        page.paste(c, (j % across * w, j // across * h))
    page.save(path, quality=88)
    print(path)


def main() -> None:
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a[:1] == ["tape"]:
        return tape(a[1], float(a[2]), int(o.get("seed", 5)), float(o.get("after", 40)))
    tp = dict(np.load(a[2], allow_pickle=False))
    win = tuple(float(q) for q in o["window"].split(",")) if "window" in o else None
    if a[0] == "film":
        return film(a[1], tp, o.get("tv", "left"), int(o.get("px", 640)), float(o.get("from", 0)), float(o["to"]) if "to" in o else None, win)
    if a[0] == "stills":
        return stills(a[1], tp, [float(t) for t in a[3].split(",")], o.get("tv", "left"), int(o.get("px", 640)), win)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()

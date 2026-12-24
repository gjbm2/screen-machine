"""Kept worlds and recordings, so that a film or a sheet of second 200 does not live the first 199 again (aquarium/handover/platform/base.md).

    from aquarium.tools import kept
    w = kept.world_at(World, 200.0, seed=1)              # the world at that second, from the nearest one kept before it
    tp = kept.tape(w, 10.0, fps=30)                      # the next ten seconds as it sent them
    tp["mbuna"].X[f], .R[f], .phase[f], .amp[f], ...     # frame f: metres, axes as columns (right, up, tail), the record's numbers in their own units
    tp.save("a.npz"); tp = kept.Tape.load("a.npz")

Worlds are kept every 10 s of their time in ~/.cache/sm-aquarium-film/. One is used again only while every file that made it is as it was: the
aquarium modules that were loaded, and the scene's numbers. A world made while one of those files was being edited is not kept at all.
For films: the live service keeps nothing, and after a fall begins again from its seed.
"""
from __future__ import annotations

import hashlib
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P
from aquarium.service import shapes

CACHE = Path.home() / ".cache" / "sm-aquarium-film"
TOOLS = ("kept", "scene_film", "encounters")             # they draw or count a world, and change nothing in it
TRY = 5                                                  # ticks that a kept world is tried for beside the one it was made from
_BEGAN = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME) + float(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]) / 100     # this process


def _made_of(World, more) -> dict[str, str]:
    """The files that a world hangs on -> what is in them."""
    files = {Path(p).resolve() for p in more}
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if f and (name == World.__module__ or name.startswith("aquarium.") and name.rsplit(".", 1)[-1] not in TOOLS):
            files.add(Path(f).resolve())
    return {str(f): _hash(f) for f in sorted(files)}


def _hash(f) -> str:
    try:
        return hashlib.sha1(Path(f).read_bytes()).hexdigest()[:16]
    except OSError:
        return "gone"


def world_at(World, t: float, seed: int = 1, every: float = 10.0, sources=(), **kw):
    """The World (a class: World(None, seed, **kw)) at second `t` of its own clock. `sources`: files that it reads and that are neither code
    nor its scene file (the scene file it finds by itself for a base.World; for another, name it here)."""
    who = hashlib.sha1(repr((World.__module__, World.__qualname__, seed, sorted(kw.items()))).encode()).hexdigest()[:10]
    box = CACHE / f"{World.__module__.rsplit('.', 1)[-1]}-{who}"
    kept, w = {}, None
    try:
        note = json.loads((box / "made_of.json").read_text())
        if all(_hash(f) == h for f, h in note.items()):
            kept = {int(f.stem) / 1000: f for f in box.glob("*.pkl")}
    except (OSError, ValueError):
        pass
    if best := max((k for k in kept if k <= t + 1e-6), default=None):
        w = pickle.loads(kept[best].read_bytes())
    fresh = w is None
    if fresh:
        w = World(None, seed, **kw)
    if t < w.t - 1e-6:
        raise ValueError(f"this world begins at {w.t:.2f} s, once it has settled")
    if not kept:                                         # a new one, or its files have changed: what was kept is of another world
        view = getattr(getattr(w, "cast", None), "view", "")
        from aquarium.service.world.base import SCENES
        made = _made_of(World, [*sources, *([SCENES / f"{view}.json"] if view and (SCENES / f"{view}.json").is_file() else [])])
        young = [f for f in made if Path(f).stat().st_mtime > _BEGAN]
        if young:
            print(f"kept: not kept, {', '.join(Path(f).name for f in young)} changed since this began", file=sys.stderr)
            every = float("inf")
        else:
            box.mkdir(parents=True, exist_ok=True)
            for f in box.glob("*.pkl"):
                f.unlink()
            (box / "made_of.json").write_text(json.dumps(made, indent=1))
    tried = not fresh
    while w.t < t - 1e-6:
        w.step()
        mark = round(w.t / every) * every if every < 1e9 else 0
        if mark and abs(w.t - mark) < 1e-6 and mark not in kept:
            f = box / f"{round(mark * 1000):09d}.pkl"
            blob = pickle.dumps(w)
            if not tried:
                _try(w, blob)
                tried = True
                w = pickle.loads(blob)
            tmp = f.with_suffix(f".{id(w)}.tmp")
            tmp.write_bytes(blob)
            tmp.replace(f)
    return w


def _try(w, blob) -> None:
    """Does the kept one go on as this one does? An array that is a view of another (V = xi[:, :3]) comes back as a copy, and then it does not."""
    again = pickle.loads(blob)
    for n in range(TRY):
        w.step(), again.step()
        if w.message(n, 0.0) != again.message(n, 0.0):
            raise RuntimeError(f"{type(w).__name__} cannot be kept: brought back, it goes on differently after {n + 1} ticks. Some array of it is a view of "
                               "another: give it a __setstate__ that makes those views again (aquarium/service/world/home_reef.py has one)")


# ---------------------------------------------------------------------------------------------------------------- what it sent

class Part:
    """One species over the frames. X (f, n, 3) metres, R (f, n, 3, 3) axes as columns; phase, pect turns; amp, pamp 0..1; bend, k (f, n, 3) and
    x (f, n, extra) -1..1; there, placed (f, n) bool: not hidden; dealt a new place in this frame."""

    def __init__(self, rec):
        self.rec = rec
        self.X = np.stack([rec["p"][..., 1], rec["p"][..., 2], -rec["p"][..., 0]], -1).astype(float) / 100
        self.R = axes(rec["q"] / 32767.0)
        self.phase, self.pect = rec["phase"] / 65536.0, rec["pect"] / 65536.0
        self.amp, self.pamp, self.bend, self.k = rec["amp"] / 255.0, rec["pamp"] / 255.0, rec["bend"] / 127.0, rec["k"] / 127.0
        self.x = rec["x"] / 127.0 if "x" in rec.dtype.names else np.zeros((*rec.shape, 0))
        self.there, self.placed = (rec["flags"] & P.HIDDEN) == 0, (rec["flags"] & P.TELEPORT) != 0


def axes(q) -> np.ndarray:
    """The wire's turns (..., 4) -> a body's axes in the world, as columns: right, up, tail."""
    x, y, z, w = np.moveaxis(np.asarray(q, float) / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-9), -1, 0)
    m = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                  np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                  np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)      # Unreal's forward, right, up as columns
    a = np.einsum("ij,...jk->...ik", P.C.T, m)
    return np.stack([a[..., 1], a[..., 2], -a[..., 0]], -1)


class Tape:
    def __init__(self, t, records: dict, rows: dict, surge):
        self.t, self.records, self.rows, self.surge = np.asarray(t), records, rows, np.asarray(surge)      # rows: SHAPE rows, row -> (f, width, 4) cm in Unreal's axes
        self._parts: dict = {}

    def __getitem__(self, name: str) -> Part:
        if name not in self._parts:
            self._parts[name] = Part(self.records[name])
        return self._parts[name]

    def at(self, t: float) -> int:
        """The frame nearest to second t."""
        return int(np.argmin(np.abs(self.t - t)))

    def save(self, path) -> None:
        np.savez_compressed(path, t=self.t, surge=self.surge, **{f"rec {k}": v for k, v in self.records.items()}, **{f"row {k}": v for k, v in self.rows.items()})

    @classmethod
    def load(cls, path) -> "Tape":
        with np.load(path) as f:
            return cls(f["t"], {k[4:]: f[k] for k in f if k.startswith("rec ")}, {int(k[4:]): f[k] for k in f if k.startswith("row ")}, f["surge"])


def tape(w, seconds: float, fps: int = 30) -> Tape:
    """Live on for so many seconds and keep what it sends: any world that speaks the runner's interface. fps: 60, 30, 20, 15..."""
    every = 60 // fps
    if 60 % fps:
        raise ValueError(f"{fps} pictures a second: the world has 60 ticks, so 60, 30, 20, 15, 12 or 10")
    names, t, recs, rows, surge = {s["id"]: s["name"] for s in w.cast.control_list()}, [], {}, {}, []
    for n in range(int(round(seconds * fps))):
        got = shapes.split(w.message(n, w.t))
        swell, groups = P.unpack_state(*got[0])
        t.append(w.t), surge.append(swell)
        for species, _, rec in groups:
            recs.setdefault(names[species], []).append(rec)
        for row, _, _, a in shapes.unpack_shapes(*got[1]) if len(got) > 1 else ():
            rows.setdefault(row, []).append(a)
        for _ in range(every):
            w.step()
    return Tape(t, {k: np.stack(v) for k, v in recs.items()}, {k: np.stack(v) for k, v in rows.items()}, surge)

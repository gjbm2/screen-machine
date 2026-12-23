"""The reef's layout: corals, rubble and recruits planted on the framework, and the places its animals live at.

    nice -n 19 taskset -c 0-2 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.layout

Reads aquarium/scene/reef.yaml, <workspace>/assets/framework/ (reef_mesh.py) and whatever <workspace>/assets/corals/index.json has;
writes <workspace>/scene/reef.json and reef_sdf.npz. Run it again when either changes. The same seed gives the same reef.

Space: metres, y up, the view along -z (docs/AQUARIUM.md section 2). Each object also carries its transform in Unreal's frame
(centimetres; X = -z, Y = x, Z = y), so the engine scripts only read numbers.
"""
from __future__ import annotations

import colorsys
import json
import math
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from aquarium.tools.common import assets, workspace
from aquarium.tools.reef_mesh import SOLID, SOLID_LO, Distance
from aquarium.tools.reef_shape import Sand, load_spec, sun_dir

# glTF -> Unreal: X_u = -Z_g, Y_u = X_g, Z_u = Y_g (a handedness flip), metres -> centimetres.
C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], dtype=np.float64)

# What stands in for a kind the library has not got.
ALIKE = {"table": ["plate"], "staghorn": ["bushy", "finger"], "bushy": ["pocillopora", "staghorn"], "pocillopora": ["bushy"],
         "massive": ["brain"], "finger": ["staghorn", "bushy"], "brain": ["massive"], "plate": ["encrusting", "table"],
         "encrusting": ["plate", "brain"], "fire": ["finger", "bushy"], "goniopora": ["brain", "massive"], "mushroom": ["brain"],
         "leather": ["softtree"], "softtree": ["leather"], "fan": ["softtree"], "sponge": ["massive"], "featherstar": ["anemone"],
         "clam": [], "anemone": ["goniopora", "leather"]}
FOOT = {"table": 0.15, "massive": 0.8, "brain": 0.8, "encrusting": 0.85, "plate": 0.5, "fan": 0.1, "goniopora": 0.7}   # base / radius


def unreal_xf(M: np.ndarray) -> dict:
    """A 4x4 glTF-frame transform (uniform scale) as Unreal location (cm), rotator (deg) and scale."""
    R = M[:3, :3]
    s = float(np.cbrt(abs(np.linalg.det(R))))
    Ru = C @ (R / s) @ C.T
    t = C @ M[:3, 3] * 100.0
    # Unreal's rotator from a rotation matrix whose columns are the X, Y, Z axes (FRotationMatrix convention)
    fx, fy, fz = Ru[:, 0], Ru[:, 1], Ru[:, 2]
    pitch = math.degrees(math.atan2(fx[2], math.hypot(fx[0], fx[1])))
    yaw = math.degrees(math.atan2(fx[1], fx[0]))
    # roll: the angle of the Y axis about X after yaw and pitch
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    sy_axis = np.array([-sy, cy, 0.0])
    sz_axis = np.array([-sp * cy, -sp * sy, cp])
    roll = math.degrees(math.atan2(np.dot(fz, sy_axis), np.dot(fz, sz_axis)))
    return {"location_cm": [round(float(v), 3) for v in t], "rotator_deg": {"roll": round(roll, 4),
            "pitch": round(pitch, 4), "yaw": round(yaw, 4)}, "scale": round(s, 5)}


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def standing(pos, axis, turn: float, scale: float) -> np.ndarray:
    """A transform that stands a mesh's +y along axis, turned about it."""
    y = unit(axis)
    x = unit(np.cross(y, [0, 0, 1.0]) if abs(y[2]) < 0.95 else np.cross(y, [1.0, 0, 0]))
    z = np.cross(x, y)
    c, s = math.cos(turn), math.sin(turn)
    M = np.eye(4)
    M[:3, :3] = np.stack([c * x - s * z, y, s * x + c * z], 1) * scale
    M[:3, 3] = pos
    return M


def glb_bounds(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with open(path, "rb") as f:
        size = struct.unpack("<12xI4x", f.read(20))[0]
        js = json.loads(f.read(size))
    pos = [js["accessors"][p["attributes"]["POSITION"]] for m in js["meshes"] for p in m["primitives"]]
    return np.min([a["min"] for a in pos], 0), np.max([a["max"] for a in pos], 0)


class Library:
    """The corals there are, by kind."""
    INDEX = "corals/index.json"

    def __init__(self):
        self.kinds: dict[str, list[dict]] = {}
        for name, e in json.loads((assets() / self.INDEX).read_text()).items():
            lo, hi = glb_bounds(assets() / e["file"])
            self.kinds.setdefault(e["kind"], []).append(
                {"name": name, "file": e["file"], "kind": e["kind"], "radius": e["radius_m"], "height": e["height_m"],
                 "soft": bool(e.get("soft")), "thin_x": hi[0] - lo[0] < hi[2] - lo[2]})

    def of(self, kind: str) -> list[dict]:
        for k in [kind, *ALIKE.get(kind, [])]:
            if k in self.kinds:
                return self.kinds[k]
        return []


class Reef:
    def __init__(self):
        self.spec = load_spec()
        self.rng = np.random.default_rng(self.spec["seed"] + 1)
        self.sun = sun_dir(self.spec)
        with np.load(assets() / "framework" / "surface.npz") as z:
            p = z["plant"].astype(float)
            self.dist = Distance(z["distance"])
        p = p[(p[:, 8] > 0.10) & (p[:, 9] > 0.01) & (p[:, 2] < -0.25)]
        self.pos, self.normal, self.area, self.light, self.open, self.above = p[:, :3], p[:, 3:6], p[:, 6], p[:, 7], p[:, 8], p[:, 9]
        self.tree = cKDTree(self.pos)
        self.sand = Sand(self.spec, self.dist)
        self.lib = Library()
        self.objects: list[dict] = []
        self.balls = np.zeros((0, 4))                          # what the colonies fill: centre and radius
        self.colonies: list[dict] = []

    # ---- colonies

    def shape(self, kind: str, asset: dict, p, axis, r: float) -> np.ndarray:
        """The spheres a colony of radius r fills."""
        h = asset["height"] * r / asset["radius"]
        if kind in ("table", "plate") and h > 0.25 * r:
            u = unit(np.cross(axis, [1.0, 0.2, 0]))
            w = np.cross(axis, u)
            rim = [p + axis * 0.8 * h + 0.62 * r * (math.cos(a) * u + math.sin(a) * w) for a in np.arange(0, 6.2, math.pi / 4)]
            return np.array([[*(p + axis * 0.3 * h), 0.18 * r], [*(p + axis * 0.8 * h), 0.22 * r]] + [[*q, 0.20 * r] for q in rim])
        if h > 1.5 * r:
            return np.array([[*(p + axis * h * t), 0.55 * min(r, h / 3)] for t in (0.15, 0.45, 0.75)])
        return np.array([[*(p + axis * 0.35 * h), 0.78 * max(min(r, 1.3 * h), 0.45 * r)]])

    def crowding(self, balls: np.ndarray) -> float:
        """How deep these spheres sit in those already there, over their own size."""
        there = self.balls[np.abs(self.balls[:, :3] - balls[0, :3]).max(1) < 2.0]
        if not len(there):
            return 0.0
        gap = np.linalg.norm(balls[:, None, :3] - there[None, :, :3], axis=-1) - balls[:, None, 3] - there[None, :, 3]
        return float((-gap / np.minimum(balls[:, None, 3], there[None, :, 3])).max())

    def pick(self, kind: str, r: float, p) -> dict | None:
        """A shape near the wanted size that its neighbours do not have."""
        have = self.lib.of(kind)
        if not have:
            return None
        same = [c for c in self.colonies if c["kind"] == kind] if len(have) > 1 else []
        fits = [a for a in have if r <= self.spec["largest"].get(a["name"], 9)] or have
        used = [c["asset"] for c in sorted(same, key=lambda c: ((c["pos"] - p) ** 2).sum())[:3]]
        cost = [abs(math.log(r / a["radius"])) + 1.5 * used.count(a["file"]) + self.rng.uniform(0, 0.5) for a in fits]
        return fits[int(np.argmin(cost))]

    def grow(self, kind: str, asset: dict, i: int, r: float, k: dict, axis=None, turn=None) -> dict:
        n, p = self.normal[i], self.pos[i]
        if axis is None:
            towards = unit([0.25 * self.sun[0], 1.0, 0.25 * self.sun[2]])
            axis = unit(k["up"] * towards + (1 - k["up"]) * n + self.rng.normal(0, 0.07, 3))
        foot = FOOT.get(kind, 0.35) * r
        u = unit(np.cross(axis, [1.0, 0.2, 0.1]))
        w = np.cross(axis, u)
        ring = np.array([p + foot * (math.cos(a) * u + math.sin(a) * w) for a in np.arange(0, 6.2, math.pi / 3)])
        gap = float(np.clip(self.dist(ring), 0, None).mean())      # how far the rock falls away under its edge
        h = asset["height"] * r / asset["radius"]
        sink = max(k["sink"] * r, k.get("bury", 0) * h) + min(gap, 0.35 * r)
        base = p - axis * sink
        if kind == "fan" or asset["kind"] == "fan":
            turn = (turn if turn is not None else self.rng.uniform(-0.9, 0.9)) + (math.pi / 2 if asset["thin_x"] else 0)
        elif turn is None:
            turn = self.rng.uniform(0, 2 * math.pi)
        return {"kind": kind, "asset": asset["file"], "soft": asset["soft"], "pos": base, "radius": r, "axis": axis, "gap": gap / r,
                "height": h, "M": standing(base, axis, turn, r / asset["radius"]),
                "balls": self.shape(kind, asset, base, axis, r)}

    def keep(self, c: dict) -> None:
        self.balls = np.concatenate([self.balls, c["balls"]])
        self.colonies.append(c)
        extra = {}
        if c["radius"] > 0.28 and not c["soft"]:
            extra["dead"] = round(float(self.rng.uniform(0.02, 0.06) if c["kind"] == "table" else self.rng.uniform(0.10, 0.25)), 3)
        self.put(c["asset"], c["M"], "coral", c["kind"], soft=c["soft"], tint=self.tint(c["kind"]), **extra)

    def tint(self, kind: str) -> list[float]:
        rows = np.array(self.spec["morphs"].get(kind, [[1, 1, 1, 1]]), float)
        base = rows[self.rng.choice(len(rows), p=rows[:, 0] / rows[:, 0].sum()), 1:]
        t = self.spec["tint"]
        turn = colorsys.hsv_to_rgb((self.rng.uniform(-1, 1) * t["hue_deg"] / 360 + 0.08) % 1, 0.6, 1)
        mid = colorsys.hsv_to_rgb(0.08, 0.6, 1)
        return [round(float(b * a / m * v), 3) for b, a, m, v in zip(base, turn, mid, [1 + self.rng.uniform(-1, 1) * t["value"]] * 3)]

    def put(self, asset: str, M: np.ndarray, role: str, kind: str, soft=False, tint=(1.0, 1.0, 1.0), **extra) -> None:
        self.objects.append({"asset": asset, "unreal": unreal_xf(M), "role": role, "kind": kind, "soft": soft, "tint": list(tint),
                             "seed": int(self.rng.integers(1 << 16)), **extra})

    def nearest(self, at, flat: bool) -> int:
        d = np.linalg.norm(self.pos - np.asarray(at, float), axis=1) + (np.where(self.normal[:, 1] > 0.55, 0, 0.5) if flat else 0)
        return int(np.argmin(d + 0.4 * (1 - self.open)))

    def accents(self) -> None:
        for a in self.spec["accents"]:
            kind, r = a["kind"], a["radius"]
            i = self.nearest(a["at"], kind != "fan")
            asset = self.pick(kind, r, self.pos[i])
            if asset is None:
                continue
            k = self.spec["kinds"].get(kind, {"up": 0.7, "sink": 0.08})
            axis = turn = None
            if "tilt_deg" in a:
                t, lean = math.radians(a["tilt_deg"]), math.radians(a["lean_deg"])      # lean: 0 away from the viewer, 90 to the right
                axis = unit([math.sin(t) * math.sin(lean), math.cos(t), -math.sin(t) * math.cos(lean)])
            if "face_deg" in a:
                turn = math.radians(a["face_deg"])
                axis = unit([0.12, 1.0, 0.10])
            self.keep(self.grow(kind, asset, i, r, k, axis, turn))

    def thickets(self) -> None:
        for t in self.spec["thickets"]:
            k = self.spec["kinds"][t["kind"]]
            near = np.array(self.tree.query_ball_point(t["at"], t["radius"]))
            near = near[(self.normal[near, 1] > 0.1) & (self.open[near] > 0.3)] if len(near) else near
            done = tries = 0
            while len(near) and done < t["count"] and tries < 40 * t["count"]:
                tries += 1
                i = int(self.rng.choice(near, p=self.area[near] / self.area[near].sum()))
                m = t.get("size", 0.21)
                r = float(np.clip(self.rng.lognormal(math.log(m), 0.3), 0.6 * m, 1.7 * m))
                asset = self.pick(t["kind"], r, self.pos[i])
                if asset is None:
                    break
                c = self.grow(t["kind"], asset, i, r, k)
                if self.crowding(c["balls"]) < 0.55:                  # a thicket's branches interlock
                    self.keep(c); done += 1

    def pack(self) -> None:
        s, kinds = self.spec["packing"], self.spec["kinds"]
        depth, out = -self.pos[:, 2], np.abs(self.pos[:, 0])
        eye = np.array(self.spec["eye"])
        aim = eye + np.stack([np.clip(self.pos[:, 0], -4, 4), 0 * depth, 0 * depth], -1) - self.pos    # from the nearest window's eye
        faces = (aim * self.normal).sum(1) / np.linalg.norm(aim, axis=1)
        weight = self.area * np.where(depth < s["range_m"], 1.0, 0.15) * np.where(out < 6.2 + 0.62 * depth, 1.0, 0.5) * np.clip(0.75 + faces, 0.15, 1)
        n = int(weight.sum() * s["per_m2"])
        sizes = np.exp(self.rng.normal(math.log(s["median_cm"]), s["sigma"], 3 * n)) / 200
        sizes = np.sort(sizes[(sizes > s["cut_cm"][0] / 200) & (sizes < s["cut_cm"][1] / 200)][:n])[::-1]
        names = [k for k in kinds if self.lib.of(k)]
        share = np.array([kinds[k]["share"] for k in names], float)
        lo, hi = np.array([kinds[k]["size"] for k in names]).T
        p = weight / weight.sum()
        shade = np.ones(len(self.pos))                                # the tables darken what is under them
        for c in self.colonies:
            if c["kind"] == "table":
                q = c["pos"] + c["axis"] * c["height"] * 0.8 - self.pos
                t = q[:, 1] / self.sun[1]
                off = np.hypot(q[:, 0] - t * self.sun[0], q[:, 2] - t * self.sun[2])
                shade[(t > 0.03) & (off < 0.85 * c["radius"])] = 0.15
        light = self.light * shade
        mouth = np.full(len(self.pos), 9.0)                           # the caves stay open and dark
        for c in self.spec["caves"]:
            mouth = np.minimum(mouth, np.linalg.norm((self.pos - c["at"]) / [1.3 * c["r"][0], 1.6 * c["r"][1], c["r"][2] + 0.25], axis=1))
        placed = 0
        for r in sizes:
            fit = share * ((r >= lo * 0.9) & (r <= hi * 1.1))
            if not fit.sum():
                continue
            kind = names[self.rng.choice(len(names), p=fit / fit.sum())]
            k = kinds[kind]
            at = self.rng.choice(len(self.pos), 90, p=p)
            at = at[((depth[at] < s["range_m"]) | (r > 0.14)) & ((depth[at] > 1.5) | (r < s["near_cm"] / 200))
                    & ((mouth[at] > 1) | (r < 0.05)) & (self.pos[at, 1] > k.get("above", -9)) & (self.pos[at, 1] < k.get("below", 9))]
            at = at[self.dist(self.pos[at] + self.normal[at] * 0.8 * r) > 0.42 * r]      # room to grow
            if "near" in k and len(at):
                at = at[(np.linalg.norm(self.pos[at] - k["near"][:3], axis=1) < k["near"][3]) | (self.rng.random(len(at)) < 0.15)]
            if "apart" in k and len(at):
                for c in self.colonies:
                    if c["kind"] == kind:
                        at = at[np.linalg.norm(self.pos[at] - c["pos"], axis=1) > k["apart"]]
            if not len(at):
                continue
            up = self.normal[at, 1]
            score = 1.3 * np.abs(np.clip(light[at] * 1.2, 0, 1) - k["light"]) + 0.9 * np.abs(np.clip(up, 0, 1) - k["slope"]) + self.rng.uniform(0, 0.5, len(at))
            score += 0.8 * np.clip(-up, 0, 1) * (k["light"] > 0.2) + 1.5 * np.clip(0.35 - self.open[at], 0, 1)
            for i in at[np.argsort(score)[:14]]:
                asset = self.pick(kind, r, self.pos[i])
                c = self.grow(kind, asset, int(i), float(r), k)
                if c["gap"] < k.get("fit", 0.5) and self.crowding(c["balls"]) < 0.30:
                    self.keep(c); placed += 1
                    break
        seen = (depth < 8) & (out < 1.6 + 0.55 * depth) & (faces > 0.1)
        d, j = cKDTree(self.balls[:, :3]).query(self.pos[seen], k=8)
        cover = (self.area[seen] * (d < 1.12 * self.balls[j, 3] + 0.01).any(1)).sum() / self.area[seen].sum()
        print(f"{len(self.colonies)} colonies ({placed} of {len(sizes)} packed); they cover {cover:.0%} of the rock seen within 8 m")

    # ---- the sand and the small things

    def on_sand(self, n: int, x, z):
        px, pz = self.rng.uniform(*x, n), self.rng.uniform(*z, n)
        h, gap, _ = self.sand.height(px, pz)
        p = np.stack([px, h, pz], -1)
        free = self.dist(p + [0, 0.04, 0]) > 0.02
        return p[free], gap[free]

    def sand_life(self) -> None:
        for kind, s in self.spec["sand_kinds"].items():
            p, gap = self.on_sand(4000, (-5, 5), (-8, -0.6))
            p = p[(gap > 0.12) & (gap < (0.7 if kind == "mushroom" else 0.45))]
            for q in p[: s["count"]]:
                r = float(self.rng.uniform(*s["size"]))
                asset = self.pick(kind, r, q)
                if asset is None:
                    break
                axis = unit([self.rng.normal(0, 0.12), 1, self.rng.normal(0, 0.12)])
                base = q - axis * 0.12 * r
                c = {"kind": kind, "asset": asset["file"], "soft": asset["soft"], "pos": base, "radius": r, "axis": axis,
                     "height": asset["height"] * r / asset["radius"],
                     "M": standing(base, axis, self.rng.uniform(0, 6.28), r / asset["radius"]), "balls": self.shape(kind, asset, base, axis, r)}
                if self.crowding(c["balls"]) < 0.1:
                    self.keep(c)

    def scatter(self) -> None:
        s = self.spec["packing"]
        index = json.loads((assets() / "framework" / "index.json").read_text())
        for name, e in index.items():
            if e["role"] in ("rock", "sand"):
                self.put(e["file"], np.eye(4), e["role"], e["role"])
        rubble = [(e["file"], e["radius_m"]) for e in index.values() if e["role"] == "rubble"]
        big = [(a["file"], a["radius"]) for a in self.lib.kinds.get("rubble", [])]
        x, z = (-7.5, 7.5), (-10.0, -0.1)
        p, gap = self.on_sand(int(s["rubble_per_m2"] * (x[1] - x[0]) * (z[1] - z[0])), x, z)
        chance = np.where(gap < s["rubble_band_m"], 1.0, 0.45 * np.exp(-(gap - s["rubble_band_m"]) / 0.28) + 0.012)
        chance *= np.clip(1.5 + p[:, 2] / 9, 0.35, 1) * np.clip(-0.6 * p[:, 2], 0.25, 1)      # thinner far off, and at the glass
        for q in p[self.rng.random(len(p)) < chance]:
            f, r0 = rubble[self.rng.integers(len(rubble))]
            scale = float(np.clip(self.rng.lognormal(-0.25, 0.4), 0.4, 2.0))
            if big and self.rng.random() < 0.05:
                f, r0 = big[self.rng.integers(len(big))]
                scale = float(self.rng.uniform(0.04, 0.10)) / r0
            v = 1 + self.rng.uniform(-0.25, 0.2)
            self.put(f, standing(q, [self.rng.normal(0, 0.22), 1, self.rng.normal(0, 0.22)], self.rng.uniform(0, 6.28), scale), "rubble", "rubble",
                     tint=[round(v, 3)] * 3)
        recruits = [e["file"] for e in index.values() if e["role"] == "recruit"]
        w = self.area * (self.open > 0.35) * (self.pos[:, 2] > -7) * (np.abs(self.pos[:, 0]) < 6)
        at = self.rng.choice(len(w), int(w.sum() * s["recruits_per_m2"]), p=w / w.sum())
        balls = cKDTree(self.balls[:, :3])
        d, j = balls.query(self.pos[at], k=6)
        for i in at[(d > 0.9 * self.balls[j, 3]).all(1)]:
            axis = unit(self.normal[i] + [0, 0.3, 0])
            self.put(recruits[self.rng.integers(len(recruits))], standing(self.pos[i] - 0.002 * axis, axis, self.rng.uniform(0, 6.28), float(self.rng.uniform(0.5, 1.9))),
                     "recruit", "recruit", tint=self.tint(self.rng.choice(["bushy", "brain", "encrusting", "pocillopora"])))

    # ---- what the others read

    def features(self) -> list[dict]:
        out = [dict(f) for f in self.spec["features"]]
        for s in self.spec["spurs"]:
            if "sill" in s["id"]:
                continue
            for x, y, z, w in s["line"]:
                near = np.hypot(self.pos[:, 0] - x, self.pos[:, 2] - z) < 0.6 * w
                if near.any():
                    top = float(np.quantile(self.pos[near, 1], 0.95))
                    out.append({"kind": "bommie" if s["id"] in ("hero", "right") else "crest", "pos": [x, round(top, 2), z], "radius": round(1.1 * w, 2)})
        out += [{"kind": "crest", "pos": f["pos"], "radius": f["radius"]} for f in out if f["kind"] == "bommie" and f["pos"][1] > 0.4]
        out += [{"kind": "staghorn", "pos": t["at"], "radius": t["radius"]} for t in self.spec["thickets"] if t["kind"] == "staghorn"]
        for c in self.colonies:
            pos = [round(float(v), 3) for v in c["pos"] + c["axis"] * c["height"] * (0.45 if c["kind"] == "table" else 1.0)]
            if c["kind"] == "table" and c["radius"] > 0.55 and c["pos"][2] > -9:
                out.append({"kind": "ledge", "pos": pos, "radius": round(0.8 * c["radius"], 2)})
            elif c["kind"] == "anemone":
                out.append({"kind": "anemone", "pos": pos, "radius": round(c["radius"], 2)})
        for f in out:                                                    # clear of the rock and of what grew there
            f["pos"] = [round(float(v), 3) for v in self.clear_of_rock(f["pos"], 0.15)]
        return out

    def clear_of_rock(self, p, room: float) -> np.ndarray:
        g, cell = self.grid["dist"], 2 * SOLID
        i = np.round((np.asarray(p, float) - SOLID_LO) / cell).astype(int)
        lo = np.clip(i - 6, 0, np.array(g.shape) - 13)
        at = np.argwhere(g[tuple(slice(a, a + 13) for a in lo)] > room) + lo
        if g[tuple(np.clip(i, 0, np.array(g.shape) - 1))] > room or not len(at):
            return np.asarray(p, float)
        return SOLID_LO + cell * at[np.argmin(((at - i) ** 2).sum(1))]

    def distance_grid(self) -> dict:
        """Metres to rock, sand or coral on the 0.125 m grid the animals steer by."""
        d = self.dist.d[::2, ::2, ::2].copy()
        cell = 2 * SOLID
        ax = [SOLID_LO[k] + cell * np.arange(d.shape[k]) for k in range(3)]
        X, Z = np.meshgrid(ax[0], ax[2], indexing="ij")
        h = self.sand.height(X.ravel(), Z.ravel())[0].reshape(X.shape)
        d = np.minimum(d, ax[1][None, :, None] - h[:, None, :])
        p = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        close = np.flatnonzero(d.ravel() < 2.0)
        flat = d.ravel()
        for part in (self.balls[self.balls[:, 3] > 0.15], self.balls[self.balls[:, 3] <= 0.15]):
            if len(part) > 10:
                q, i = cKDTree(part[:, :3]).query(p[close], k=10)
                flat[close] = np.minimum(flat[close], (q - part[i, 3]).min(1))
        return {"dist": flat.reshape(d.shape).astype(np.float32), "origin": SOLID_LO.astype(np.float32), "cell": np.float32(cell)}

    def scene(self) -> dict:
        s = self.spec
        sun = [round(float(v), 5) for v in self.sun]
        return {
            "about": "aquarium/tools/layout.py writes this from aquarium/scene/reef.yaml; do not edit",
            "space": "metres, y up, the view along -z; 'unreal' blocks are in Unreal's frame (cm)",
            "eye": s["eye"], "surface_y": s["surface_y"], "sand_y": s["sand"]["y"],
            "sun": {"to_sun": sun, "unreal_to_sun": [round(float(v), 5) for v in C @ self.sun], "colour": s["sun"]["colour"]},
            "ambient": s["ambient"], "water": s["water"], "features": self.features(),
            "objects": sorted(self.objects, key=lambda o: ({"rock": 0, "sand": 1, "coral": 2, "recruit": 3, "rubble": 4}[o["role"]], o["asset"]))}


def main() -> None:
    reef = Reef()
    reef.accents()
    reef.thickets()
    reef.pack()
    reef.sand_life()
    reef.scatter()
    out = workspace() / "scene"
    out.mkdir(parents=True, exist_ok=True)
    reef.grid = reef.distance_grid()
    np.savez_compressed(out / "reef_sdf.npz", **reef.grid)
    scene = reef.scene()
    tmp = out / "reef.json.tmp"
    tmp.write_text(json.dumps(scene, separators=(",", ":")))
    tmp.replace(out / "reef.json")
    count: dict[str, int] = {}
    for o in scene["objects"]:
        k = o["kind"] if o["role"] == "coral" else o["role"]
        count[k] = count.get(k, 0) + 1
    print(f"{out / 'reef.json'}: {len(scene['objects'])} objects, {len({o['asset'] for o in scene['objects']})} assets, {len(scene['features'])} features")
    print(", ".join(f"{k} {n}" for k, n in sorted(count.items(), key=lambda t: -t[1])))


if __name__ == "__main__":
    main()

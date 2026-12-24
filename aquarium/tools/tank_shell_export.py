"""The tank shell for Unreal, worked out here and written down as plain rows: aquarium/unreal/Python/aq_tank_shell.py only reads them.

    RUN="aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_export"
    $RUN                          # the shell's own record: <workspace>/assets/tank-shell/tank-shell.json (the brief tank twice, one under a bar, one under spots)
    $RUN --which terrarium        # tank-shell-terrarium.json: the variant with air above the water
    $RUN --check                  # and draw the rows through the exported cameras over the processor's own picture: tank_shell_export_check.jpg

A view writes its own record from its own settings, one enclosure for each TV (they may differ):

    from aquarium.tools import tank_shell_export as X
    X.write("cichlid", "Cichlid", {"south-screen": shell_a, "north-screen": shell_b})       # -> <workspace>/assets/cichlid/tank_shell.json

**What a record holds** for each TV: the camera; the enclosure's numbers for the shaders (`params`); its solid pieces as instanced cubes and
cylinders (`solids`: place, turn, size in Unreal's cm, then colour and kind); its mirrors, waterline strips and sheet of water as instanced
planes; its lamps as rect lights; the grey stand-ins for a still of the shell alone; and `squash`, what a view's own materials need.

Everything under the waterline is written where it is DRAWN: nearer the front glass by 1 / K (tank_shell.K). A piece that crosses the
waterline is written as two.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS

C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)        # the world's frame -> Unreal's (docs/AQUARIUM.md); the shell's frame is the world's, moved
DRY, GLOW, LIT, WET, EDGE = 0.0, 1.0, 2.0, 3.0, 4.0                 # tank_shell_solid.hlsl
GREEN, EDGE_LIT, BLACK, BODY, SEAM, PANE = (0.22, 0.46, 0.36), (0.5, 0.9, 0.72), (0.05,) * 3, (0.07,) * 3, (0.03,) * 3, (0.20, 0.27, 0.24)
GAIN = 4.0                                                       # the lamps' light functions are carried at a quarter
CANDELA = math.pi * 0.30                                         # a lamp of power 1: what gives the processor's picture its light (a white card a metre below reads 0.30)


def _rotator(R: np.ndarray) -> list[float]:
    """Pitch, yaw, roll (degrees) of a rotation whose columns are its X, Y, Z axes in Unreal's frame (as aquarium/tools/unreal_run.py's)."""
    fx, fz = R[:, 0], R[:, 2]
    pitch = math.degrees(math.atan2(fx[2], math.hypot(fx[0], fx[1])))
    yaw = math.degrees(math.atan2(fx[1], fx[0]))
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    roll = math.degrees(math.atan2(float(np.dot(fz, [-sy, cy, 0.0])), float(np.dot(fz, [-sp * cy, -sp * sy, cp]))))
    return [round(pitch, 4), round(yaw, 4), round(roll, 4)]


def camera(pane: dict) -> dict:
    """The off-axis window as a cine camera (as unreal_run.camera): position cm, rotation, sensor and focal length mm, shift in half screens."""
    e, ll, lr, ul = (C @ np.asarray(pane[k], float) for k in ("eye", "ll", "lr", "ul"))
    y, z = lr - ll, ul - ll
    w, h = np.linalg.norm(y), np.linalg.norm(z)
    y, z = y / w, z / h
    x = np.cross(y, z)
    d = float((ll - e) @ x)
    l, r, b, t = (ll - e) @ y, (lr - e) @ y, (ll - e) @ z, (ul - e) @ z
    return {"loc": [float(v) * 100 for v in e], "rot": _rotator(np.stack([x, y, z], 1)), "near": d * 100,
            "sensor": [36.0, 36.0 * h / w], "focal": 36.0 * d / w, "shift": [float((r + l) / w), float((t + b) / h)]}


class Parts:
    """One enclosure's pieces in the shell's frame, as drawn, turned into Unreal's rows on the way out."""

    def __init__(self, s: TS.Shell, origin: np.ndarray):
        self.s, self.origin = s, np.asarray(origin, float)
        self.solids, self.rounds, self.mirrors, self.lines, self.standins = [], [], [], [], []

    def _row(self, centre, axes, size):
        """Place (cm), turn, size: the engine's cube and plane are a metre across, so a size in metres is the scale."""
        X, Y = C @ np.asarray(axes[0], float), C @ np.asarray(axes[1], float)
        R = np.stack([X, Y, np.cross(X, Y)], 1)                     # a box and a two-sided plane look the same with their last axis either way
        return [round(float(v) * 100, 3) for v in C @ (self.origin + np.asarray(centre, float))] + _rotator(R) + [round(float(v), 5) for v in size]

    def box(self, lo, hi, colour, kind, to=None, as_is=False):
        """A box by its corners. Under the waterline and inside the tank it is drawn nearer the glass; one that crosses the line is two.
        ``as_is``: written where it is given (a piece seen from outside, or one already placed as drawn)."""
        lo, hi, s = np.array(lo, float), np.array(hi, float), self.s
        to = self.solids if to is None else to
        inside = hi[2] <= 1e-9 and lo[2] >= -s.depth - s.glass - 1e-9 and lo[0] >= -s.width / 2 - s.glass - 1e-9 and hi[0] <= s.width / 2 + s.glass + 1e-9
        if inside and not as_is and lo[1] < s.water - 1e-9 and kind in (LIT, WET, DRY):
            if hi[1] > s.water + 1e-9:
                self.box([lo[0], s.water, lo[2]], hi, colour, DRY if kind == WET else kind, to)
                hi = np.array([hi[0], s.water, hi[2]])
            lo, hi = lo * [1, 1, 1 / TS.K], hi * [1, 1, 1 / TS.K]
            kind = WET if kind == DRY else kind
        size = hi - lo
        if (size <= 1e-6).any():
            return
        # the engine's cube: its X is Unreal's x (the shell's -z, depth), Y is Unreal's y (the shell's x), Z up
        to.append(self._row((lo + hi) / 2, ([0, 0, -1], [1, 0, 0]), (size[2], size[0], size[1])) + [*map(float, colour), kind])

    def round(self, centre, radius, height, colour, kind):
        self.rounds.append(self._row(centre, ([0, 0, -1], [1, 0, 0]), (2 * radius, 2 * radius, height)) + [*map(float, colour), kind])

    def plane(self, to, centre, across, along, size, number):
        """A plane by its middle, the two directions it spans and its size along each; ``number`` is its one own number for its material."""
        to.append(self._row(centre, (across, along), (size[0], size[1], 1.0)) + [float(number)])

    # ------------------------------------------------------------ the shell
    def shell(self, pane: dict):
        s = self.s
        W, H, D, t, e, w = s.width / 2, s.height, s.depth, s.glass, 0.004, s.water
        Dk = D / TS.K
        eye = np.asarray(pane["eye"], float) - self.origin
        ll, lr, ul = (np.asarray(pane[k], float) - self.origin for k in ("ll", "lr", "ul"))
        wall_z = -D - t - s.wall_gap
        far = 0.75                                                  # how far beside the pane the stand and the wall go: the eye is off to one side
        x0, x1 = ll[0] - far, lr[0] + far
        hooded = any(lamp.kind == "hood" for lamp in s.lamps)
        # the stand and the room's wall
        self.box([x0, ll[1] - 0.6, wall_z], [x1, -t, ll[2]], (TS.STAND,) * 3, DRY)             # a dark cabinet; its top in front of the glass is lit by the tank (ts.spill)
        self.box([x0, ll[1] - 0.6, wall_z - 0.02], [x1, ul[1] + 0.8, wall_z], (s.wall,) * 3, DRY)
        if s.back == "glass":                                       # seen through the water, the wall behind looks nearer
            self.box([-W, 0, -Dk - t - s.wall_gap - 0.004], [W, w, -Dk - t - s.wall_gap], (s.wall,) * 3, DRY)
        # glass: the cut edges that show, and the end panes from outside. An edge carries the lamps' light (kind EDGE: bright under a lamp,
        # fading along the rim and down the corners); the floor pane's lies under the bed and is nearly lost
        low = tuple(v * TS.floor_edge(s) for v in TS.EDGE)
        for side in (-1, 1):
            a, b = sorted((side * W, side * (W + t)))
            self.box([a, -t, 0], [b, H, t], TS.EDGE, EDGE)          # where an end pane stands behind the front one: glass looked through lengthwise
            if s.ends[(side + 1) // 2] in ("glass", "mirror"):
                self.box([a, -t, -D - t], [b, H, 0], PANE, DRY, as_is=True)     # the pane itself: at these angles a dark greenish sheet from outside
                if s.rim != "trim" and not hooded:
                    self.box([a, H - 0.003, -D], [b, H, 0], TS.EDGE, EDGE)
        self.box([-W - t, -t, 0], [W + t, 0, t], low, EDGE)                    # the floor pane's edge
        if s.rim != "trim" and not hooded:
            self.box([-W - t, H - 0.003, 0], [W + t, H, t], TS.EDGE, EDGE)                        # the cut top of the front glass catches the lamp
            if s.back in ("glass", "mirror"):
                self.box([-W - t, H - 0.003, -D - t], [W + t, H, -D], TS.EDGE, EDGE)
        if s.rim == "trim":
            for y0, y1 in ((-t, -t + s.rim_bottom), (H - s.rim_top, H + 0.005)):
                self.box([-W - t - e, y0, 0.0005], [W + t + e, y1, t + e], BLACK, DRY)
                self.box([-W - t - e, y0, -D - t - e], [W + t + e, y1, -D - 0.0005], BLACK, DRY)
                for side in (-1, 1):
                    a, b = sorted((side * (W + 0.0005), side * (W + t + e)))
                    self.box([a, y0, -D - t - e], [b, y1, t + e], BLACK, DRY)
            self.box([-W, H - 0.003, -D], [W, H + 0.005, -D + 0.018], BLACK, DRY)
        if s.rim == "brace":
            y0, y1 = H - 0.015 - t, H - 0.015
            for lo, hi in (((-W, y0, -0.07), (W, y1, 0)), ((-W, y0, -D), (W, y1, -D + 0.07)), ((-0.06, y0, -D), (0.06, y1, 0))):
                self.box(lo, hi, GREEN, DRY)
        # the walls from inside. Glass ends are mirrors under the water and clear above it; a glass back shows the room's wall
        for name, kind in (("back", s.back), ("left", s.ends[0]), ("right", s.ends[1])):
            side = {"left": -1, "right": 1}.get(name, 0)
            if kind in ("black", "painted", "lit"):
                colour, k = {"black": ((0.03,) * 3, DRY), "painted": (s.paint, DRY), "lit": ((0.85,) * 3, GLOW)}[kind]
                for y0, y1, depth in ((0, w, Dk), (w, H, D)):       # glow is not split by `box`, so the two halves are written here
                    if name == "back":
                        self.box([-W, y0, -depth - 0.004], [W, y1, -depth], colour, WET if (k == DRY and y1 <= w) else k, as_is=True)
                    else:
                        a, b = sorted((side * W, side * (W + 0.004)))
                        self.box([a, y0, -depth], [b, y1, 0], colour, WET if (k == DRY and y1 <= w) else k, as_is=True)
            elif name == "back":
                if kind == "mirror":
                    self.plane(self.mirrors, [0, w / 2, -Dk], [1, 0, 0], [0, 1, 0], (2 * W, w), 0)
            else:
                self.plane(self.mirrors, [side * W, w / 2, -Dk / 2], [0, 0, 1], [0, 1, 0], (Dk, w), 0)
        # the silicone in the corners: a line each, pale in a rimless tank and black in a framed one
        bead, light = TS.seam(s)
        for side in (-1, 1):
            a, b = sorted((side * (W - bead), side * W))
            self.box([a, 0, -D], [b, H, -D + bead], (light,) * 3, DRY)
            self.box([a, 0, -bead], [b, H, 0], (light,) * 3, DRY)
        # the bed of substrate, with its section against the front glass; or the bare floor
        s0, s1 = s.substrate
        if max(s0, s1) > 0:
            L, T = math.hypot(Dk, s1 - s0), 0.14
            n, u = np.array([0, Dk, s1 - s0]) / L, np.array([0, s1 - s0, -Dk]) / L
            centre = np.array([0, (s0 + s1) / 2, -Dk / 2]) - n * T / 2
            self.solids.append(self._row(centre, (-u, [1, 0, 0]), (L, 2 * W, T)) + [0.62, 0.62, 0.62, LIT])
        else:
            self.box([-W, -0.004, -D], [W, 0, 0], (0.40,) * 3, DRY)
        # the lamps: a dark body, a glowing underside, what holds them; and the hood, the mist pipe
        from aquarium.tools.tank_shell_sketch import _lamp_box
        for lamp in s.lamps:
            lo, hi = _lamp_box(s, lamp)
            if lamp.kind == "hood":
                self.box(lo, hi, BLACK, DRY)
                continue
            glow = tuple(2.4 * v for v in lamp.colour)
            if lamp.kind == "dome":
                c = (lo + hi) / 2
                self.round(c + [0, 0.004, 0], 0.09, hi[1] - lo[1] - 0.008, BODY, DRY)
                self.round([c[0], lo[1] + 0.002, c[2]], 0.078, 0.004, glow, GLOW)
                self.box([c[0] - 0.002, hi[1], c[2] - 0.002], [c[0] + 0.002, ul[1] + 0.6, c[2] + 0.002], BODY, DRY)
                continue
            self.box([lo[0], lo[1] + 0.003, lo[2]], hi, BODY, DRY)
            self.box([lo[0] + 0.006, lo[1], lo[2] + 0.006], [hi[0] - 0.006, lo[1] + 0.003, hi[2] - 0.006], glow, GLOW)
            if lamp.kind == "bar":
                for side in (-1, 1):
                    a, b = sorted((side * (hi[0] - lamp.x) + lamp.x, side * (W + t)))
                    self.box([a, lo[1] + 0.006, lo[2] + 0.03], [b, lo[1] + 0.016, hi[2] - 0.03], BODY, DRY)
                    a, b = sorted((side * W, side * (W + t + 0.004)))
                    self.box([a, H, lo[2] + 0.03], [b, lo[1] + 0.016, hi[2] - 0.03], BODY, DRY)
            else:
                for dx in (-0.35, 0.35):
                    x, z = (lo[0] + hi[0]) / 2 + dx * (hi[0] - lo[0]), (lo[2] + hi[2]) / 2
                    self.box([x - 0.002, hi[1], z - 0.002], [x + 0.002, ul[1] + 0.6, z + 0.002], BODY, DRY)
        if s.mist:
            mx, mz = s.mist
            self.box([-W, H - 0.10, mz - 0.011], [W, H - 0.078, mz + 0.011], (0.10,) * 3, DRY)
            self.box([mx - 0.012, H - 0.135, mz - 0.012], [mx + 0.012, H - 0.10, mz + 0.012], (0.10,) * 3, DRY)
        # the water's surface: from below a mirror, drawn squashed with the rest; from above (the eye over the water) a half mirror, drawn where it is
        if eye[1] < w:
            self.plane(self.mirrors, [0, w, -Dk / 2], [0, 0, 1], [1, 0, 0], (Dk, 2 * W), 1)
        else:
            self.plane(self.mirrors, [0, w, -D / 2], [0, 0, 1], [1, 0, 0], (D, 2 * W), 2)
        # the waterline: on the front glass, and on glass ends
        lo, hi = w - 0.004, w + s.meniscus + s.stain + 0.003
        self.plane(self.lines, [0, (lo + hi) / 2, -0.0004], [1, 0, 0], [0, 1, 0], (2 * W, hi - lo), 0)
        for side, kind in ((-1, s.ends[0]), (1, s.ends[1])):
            if kind in ("glass", "mirror"):
                self.plane(self.lines, [side * (W - 0.0004), (w + hi) / 2, -D / 2], [0, 0, 1], [0, 1, 0], (D, hi - w), 1)
        self.sheet = self._row([0, w / 2, -0.001], ([1, 0, 0], [0, 1, 0]), (2 * W, w, 1.0))
        # grey stand-ins for a still of the shell alone (the sketch's own blocks)
        from aquarium.tools import tank_shell_sketch as SK
        for lo, hi, kind, a in SK._boxes(s, float(ll[2])):
            if kind == SK.INSIDE:
                self.box(lo, hi, tuple(a), LIT, self.standins)
        return self

    # ------------------------------------------------------------ numbers and lamps
    def params(self) -> dict:
        s, rip = self.s, TS.Ripple(self.s)
        o = C @ self.origin * 100
        p = {"Org": [*o, 0.0], "Box": [s.width, s.height, s.depth, s.water], "Bed": [s.substrate[0], s.substrate[1], s.ruffle, s.flow],
             "Wet": [*s.loss, 0.0], "Veil": [*s.veil, s.drip if (s.mist and s.drip > 0) else 0.0],
             "Room": [s.wall, s.room, 0.0, 0.085 * sum(lamp.power for lamp in s.lamps)],
             "Mist": [*(s.mist or (0.0, 0.0)), rip.drop_height, 0.0], "Mark": [s.stain, s.meniscus, s.glass, 0.0]}
        for j in range(4):
            lamp = s.lamps[j] if j < len(s.lamps) else None
            if lamp is None:
                p.update({f"Lamp{j}": [0.0] * 4, f"Src{j}": [0.0] * 4, f"Col{j}": [0.0] * 4})
                continue
            at, src = TS.lamp_at(lamp, s), TS.source(lamp, s)
            L = lamp.length if lamp.length is not None else 0.8 * s.width
            net = float(rip.fade(lamp, 0.3 * s.water).max()) > 0.02
            p.update({f"Lamp{j}": [*at, lamp.power], f"Src{j}": [*src, 0.0 if lamp.kind == "dome" else L / 2, 1.0 if net else 0.0], f"Col{j}": [*lamp.colour, 0.0]})
        return {k: [round(float(v), 6) for v in vals] for k, vals in p.items()}

    def lights(self) -> list[dict]:
        """Each lamp as a rect light where the lamp is, shining down; and the same again in front of the glass, for its light thrown back
        by the front pane (it lights the fronts of things, casts no shadow and does not ripple). Under the water its light function puts
        in the true fall-off; so the strength here is the dry one."""
        s, out = self.s, []
        if len(s.lamps) > 4:
            raise SystemExit("the shell carries four lamps at most")
        for j, lamp in enumerate(s.lamps):
            at = TS.lamp_at(lamp, s)
            L = lamp.length if lamp.length is not None else 0.8 * s.width
            long_, wide = (0.12, 0.12) if lamp.kind == "dome" else (L, lamp.width)
            for own in (1, 0):
                p = at * [1, 1, 1 if own else -1]
                out.append({"label": f"lamp {j}" + ("" if own else " off the front glass"), "which": [j, own, 0, 0],
                            "loc": [round(float(v) * 100, 3) for v in C @ (self.origin + p)], "rot": [-90.0, 0.0, 0.0],
                            "width": round(long_ * 100, 2), "height": round(wide * 100, 2), "candela": round(CANDELA * lamp.power * GAIN * (1.0 if own else 0.6), 4),
                            "colour": list(map(float, lamp.colour)), "shadows": bool(own), "radius": 400.0})
        return out

    def squash(self) -> list[float]:
        """For a view's own materials (tank_shell_squash.hlsl): the inside of the front glass x, the water level z, the middle y, half the width with its glass: cm."""
        o = C @ self.origin * 100
        return [round(float(v), 3) for v in (o[0], o[2] + self.s.water * 100, o[1], (self.s.width / 2 + self.s.glass) * 100)]


def record(name: str, folder: str, shells: dict, panes: dict | None = None) -> dict:
    """The whole record of a view's shells: ``shells`` is {TV: Shell}; ``panes`` the view's own windows (default: the room's eye)."""
    panes = panes or TS.panes()
    rip = TS.Ripple(next(iter(shells.values())))
    out = {"name": name, "folder": folder, "k": TS.K, "n": TS.N_WATER, "gain": GAIN, "edge": [TS.EDGE_FLOOR, TS.EDGE_GAIN], "spill": TS.SPILL, **rip.numbers(), "screens": {}, "cameras": {}, "stands_in": {}}
    for sc, s in shells.items():
        origin = TS.place(s, panes[sc])
        parts = Parts(s, origin).shell(panes[sc])
        out["screens"][sc] = {"params": parts.params(), "solids": parts.solids, "rounds": parts.rounds, "mirrors": parts.mirrors, "lines": parts.lines,
                              "sheet": parts.sheet, "lights": parts.lights(), "standins": parts.standins, "squash": parts.squash(),
                              "origin": [round(float(v), 5) for v in origin]}
    for sc, p in panes.items():
        out["cameras"][sc] = camera(p)
        if sc not in shells:                                        # a screen that stands in for a TV looks into that TV's enclosure
            same = [k for k in shells if np.allclose(panes[k]["ll"], p["ll"]) and np.allclose(panes[k]["lr"], p["lr"])]
            if same:
                out["stands_in"][sc] = same[0]
    return out


def where(name: str) -> Path:
    from aquarium.tools.common import workspace
    d = workspace() / "assets" / ("tank-shell" if name.startswith("tank-shell") else name)
    d.mkdir(parents=True, exist_ok=True)
    return d / (f"{name}.json" if name.startswith("tank-shell") else "tank_shell.json")


def write(name: str, folder: str, shells: dict, panes: dict | None = None) -> Path:
    rec = record(name, folder, shells, panes)
    path = where(name)
    path.write_text(json.dumps(rec, indent=1))
    return path


def counts(rec: dict) -> str:
    return "; ".join(f"{sc}: {len(e['solids'])} cubes, {len(e['rounds'])} cylinders, {len(e['mirrors'])} mirrors, {len(e['lines'])} line strips, "
                     f"{len(e['lights'])} lights, {len(e['standins'])} stand-ins" for sc, e in rec["screens"].items())


# ---------------------------------------------------------------- the check: the rows, drawn through the exported camera

def _corners(row, flat=False):
    """A row's eight corners (a plane's four) in Unreal's world, cm, from its place, turn and size as the engine would make them."""
    loc, (pitch, yaw, roll), size = np.array(row[:3]), np.radians(row[3:6]), np.array(row[6:9]) * 100
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll)
    R = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T      # Unreal's FRotationMatrix, axes as columns
    zs = (0.0,) if flat else (-0.5, 0.5)
    return np.array([loc + R @ (np.array([a, b, c]) * size) for a in (-0.5, 0.5) for b in (-0.5, 0.5) for c in zs])


def _project(cam: dict, pts: np.ndarray, size) -> np.ndarray:
    """Unreal world cm -> pixels, through the cine camera as written (sensor, focal length, shift), which is how the engine will see them."""
    pitch, yaw, roll = np.radians(cam["rot"])
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll)
    R = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    v = (pts - np.array(cam["loc"])) @ R                            # forward, right, up
    sw, sh = cam["sensor"]
    u = (v[:, 1] / v[:, 0] * cam["focal"] - cam["shift"][0] * sw / 2) / sw + 0.5
    w = 0.5 - (v[:, 2] / v[:, 0] * cam["focal"] - cam["shift"][1] * sh / 2) / sh
    return np.stack([u * size[0], w * size[1]], 1)


def check(rec: dict, shells: dict, panes: dict, path: Path, size=(960, 540)) -> float:
    """The exported rows as outlines, through the exported cameras, over the processor's own picture of the same shells: the two were worked
    out apart (rows here, rays there), so where the outlines sit on the picture's edges the export, the squash and the camera are right.
    Gives back the worst distance, in pixels, between the tank's four inside front corners as rows and as the tracer's pane has them."""
    from PIL import Image, ImageDraw
    from aquarium.tools.tank_shell_motion import Tracer
    ims, worst = [], 0.0
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]
    for sc, s in shells.items():
        e, cam = rec["screens"][sc], rec["cameras"][sc]
        im = Image.fromarray(Tracer(s, panes[sc], size, 1).frame(1.0))
        dr = ImageDraw.Draw(im)
        for rows, colour, flat in ((e["solids"], (255, 160, 0), False), (e["standins"], (0, 255, 120), False), (e["mirrors"], (255, 0, 255), True), (e["lines"], (0, 200, 255), True)):
            for row in rows:
                c = _project(cam, _corners(row, flat), size)
                for a, b in ([(0, 1), (1, 3), (3, 2), (2, 0)] if flat else edges):
                    dr.line([tuple(c[a]), tuple(c[b])], fill=colour, width=1)
        # the inside front corners: by the shell's own numbers through the pane, and by the rows' frame through the camera
        origin = np.array(e["origin"])
        ll, lr, ul, eye = (np.asarray(panes[sc][k], float) for k in ("ll", "lr", "ul", "eye"))
        for x in (-s.width / 2, s.width / 2):
            for y in (0.0, s.height):
                p = origin + [x, y, 0.0]
                hit = eye + (p - eye) * ((ll[2] - eye[2]) / (p[2] - eye[2]))
                a = np.array([(hit[0] - ll[0]) / (lr[0] - ll[0]) * size[0], (1 - (hit[1] - ll[1]) / (ul[1] - ll[1])) * size[1]])
                b = _project(cam, (C @ p * 100)[None], size)[0]
                worst = max(worst, float(np.linalg.norm(a - b)))
        ims.append(im)
    out = Image.new("RGB", (size[0] * len(ims), size[1]))
    for i, im in enumerate(ims):
        out.paste(im, (i * size[0], 0))
    out.save(path, quality=92)
    return worst


def main():
    from aquarium.tools.tank_shell_motion import tanks
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--which", default="tank", choices=("tank", "terrarium"))
    ap.add_argument("--check", action="store_true", help="also draw the rows over the processor's picture")
    a = ap.parse_args()
    shells, panes = tanks()[a.which]
    name = "tank-shell" if a.which == "tank" else "tank-shell-terrarium"
    path = write(name, "TankShell", shells, panes)
    rec = json.loads(path.read_text())
    print(path)
    print(counts(rec))
    if a.check:
        from aquarium.tools.common import workspace
        pic = workspace() / "renders" / "tank_shell" / f"export_check_{a.which}.jpg"
        worst = check(rec, shells, panes, pic)
        print(pic)
        print(f"the tank's inside front corners, rows through the camera against the shell through the pane: {worst:.3f} px apart at worst")
        if worst > 0.5:
            raise SystemExit("the exported camera and the pane disagree")


if __name__ == "__main__":
    main()

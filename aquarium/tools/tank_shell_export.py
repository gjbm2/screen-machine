"""The tank shell for Unreal, worked out here and written down as plain rows: aquarium/unreal/Python/aq_tank_shell.py only reads them.

    RUN="aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_export"
    $RUN                          # the shell's own record: <workspace>/assets/tank-shell/tank-shell.json (a tank under a bar, a tank under spots)
    $RUN --which terrarium        # tank-shell-terrarium.json: the variant with air above the water
    $RUN --check                  # and draw the rows through the exported cameras over the processor's own picture: export_check_*.jpg

A view writes its own record from its own settings, one enclosure for each TV (they may differ):

    from aquarium.tools import tank_shell_export as X
    X.write("cichlid", "Cichlid", {"south-screen": shell_a, "north-screen": shell_b})       # -> <workspace>/assets/cichlid/tank_shell.json

**What a record holds** for each TV: the camera; the enclosure's numbers for the shaders (`params`); its solid pieces as instanced cubes
(`solids`: place, turn, size in Unreal's cm, then colour and kind); its mirrors, and the strip and sheets just inside the front glass, as
planes; its lamps as rect lights; grey stand-ins for a still of the shell alone; and `squash`, what a view's own materials need.

The front glass is the TV's pane, corner to corner: every enclosure is made to its pane (tank_shell.fit), and nothing stands in front of the
glass or beside it. Everything under the water is written where it is DRAWN: nearer the front glass by 1 / K (tank_shell.K).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_motion as M

C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)        # the world's frame -> Unreal's (docs/AQUARIUM.md); the shell's frame is the world's, moved
PLAIN, GLOWS, GRAINS, STANDIN = 0.0, 1.0, 2.0, 3.0               # tank_shell_solid.hlsl
GAIN = 4.0                                                       # the lamps' light functions are carried at a quarter
CANDELA = math.pi * M.CARD                                       # a lamp of power 1: a white card a metre below reads CARD
FILL = 0.5                                                       # how much of the light with no direction the shell's own pieces are given; Lumen brings the rest
THICK = 0.02                                                     # m, of a wall: never seen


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

    def __init__(self, s: TS.Shell, pane: dict):
        self.s, self.pane, self.origin = s, pane, TS.place(pane)
        self.solids, self.mirrors, self.boxes, self.balls = [], [], [], []
        self._shell()

    def _row(self, centre, axes, size):
        """Place (cm), turn, size: the engine's cube, ball and plane are a metre across, so a size in metres is the scale."""
        X, Y = C @ np.asarray(axes[0], float), C @ np.asarray(axes[1], float)
        R = np.stack([X, Y, np.cross(X, Y)], 1)                     # a box and a two-sided plane look the same with their last axis either way
        return [round(float(v) * 100, 3) for v in C @ (self.origin + np.asarray(centre, float))] + _rotator(R) + [round(float(v), 5) for v in size]

    def box(self, lo, hi, colour, kind=PLAIN, to=None):
        """A box by its corners, written where it is given: as drawn."""
        lo, hi = np.array(lo, float), np.array(hi, float)
        size = hi - lo
        if (size <= 1e-6).any():
            return
        # the engine's cube: its X is Unreal's x (the shell's -z, depth), Y is Unreal's y (the shell's x), Z up
        (self.solids if to is None else to).append(self._row((lo + hi) / 2, ([0, 0, -1], [1, 0, 0]), (size[2], size[0], size[1])) + [*map(float, colour), kind])

    def plane(self, centre, across, along, size, *number):
        """A plane by its middle, the two directions it spans and its size along each; and its own number for its material."""
        return self._row(centre, (across, along), (size[0], size[1], 1.0)) + [float(v) for v in number]

    def _shell(self):
        s = self.s
        W, D, w, top = s.width / 2, s.depth, s.level, s.wall_top
        Dk = D / TS.K                                               # the back wall under the water, as drawn
        line = 0.004                                                # the dark line where the water climbs a wall
        paint = {"painted": (s.paint, PLAIN), "black": ((0.02, 0.02, 0.022), PLAIN), "lit": ((0.8,) * 3, GLOWS)}
        dim = lambda c: tuple(0.4 * v for v in c)                   # noqa: E731
        # the back wall: under the water, and (where there is air) above it
        if s.back != "none":
            c, k = paint[s.back]
            self.box([-W - THICK, -0.05, -Dk - THICK], [W + THICK, w - line, -Dk], c, k)
            self.box([-W - THICK, w - line, -Dk - THICK], [W + THICK, w, -Dk], dim(c))
            if s.air:
                self.box([-W - THICK, w, -D - THICK], [W + THICK, w + line, -D], dim(c))
                self.box([-W - THICK, w + line, -D - THICK], [W + THICK, top, -D], c, k)
        # the end walls: a mirror each where they are glass, and a thin dark line along the water
        for side, kind in ((-1, s.ends[0]), (1, s.ends[1])):
            x = lambda a, b: sorted((side * (W + a), side * (W + b)))                 # noqa: E731, B023
            if kind == "glass":
                self.mirrors.append(self.plane([side * W, w / 2, -Dk / 2], [0, 0, 1], [0, 1, 0], (Dk, w), 0))
                a, b = x(-0.001, 0.0)
                self.box([a, w - 0.003, -Dk], [b, w, 0], (0.03,) * 3)
                a, b = x(-s.seam[0], 0.0)                           # the silicone in the back corner
                self.box([a, 0, -Dk], [b, w, -Dk + s.seam[0] / 2], (0.92 * s.seam[1], s.seam[1], 1.04 * s.seam[1]))
            elif kind != "none":
                c, k = paint[kind]
                a, b = x(0.0, THICK)
                self.box([a, -0.05, -Dk], [b, w - line, 0], c, k)
                self.box([a, w - line, -Dk], [b, w, 0], dim(c))
                if s.air:
                    self.box([a, w, -D], [b, w + line, 0], dim(c))
                    self.box([a, w + line, -D], [b, top, 0], c, k)
        # the bed, meeting the front glass; or the bare floor
        s0, s1 = s.substrate
        L, T = math.hypot(Dk, s1 - s0), 0.10
        n, u = np.array([0, Dk, s1 - s0]) / L, np.array([0, s1 - s0, -Dk]) / L
        centre = np.array([0, (s0 + s1) / 2, -Dk / 2 - 5e-4]) - n * T / 2
        self.solids.append(self._row(centre, (-u, [1, 0, 0]), (L, 2 * W + THICK, T)) + ([0.54, 0.52, 0.48, GRAINS] if max(s0, s1) > 0 else [0.30, 0.30, 0.30, PLAIN]))
        # the water's surface: from below a mirror, drawn squashed with the rest; from above (the eye over the water) a half mirror, drawn where it is
        eye = np.asarray(self.pane["eye"], float) - self.origin
        if eye[1] < w:
            self.mirrors.append(self.plane([0, w, -Dk / 2], [0, 0, 1], [1, 0, 0], (Dk, 2 * W), 1))
        else:
            self.mirrors.append(self.plane([0, w, -D / 2], [0, 0, 1], [1, 0, 0], (D, 2 * W), 2))
        # just inside the front glass: the waterline's strip, and the sheets of water and of haze
        lo, hi = w - 0.012, min(w + s.meniscus + s.stain + 0.006, s.height)
        self.line = self.plane([0, (lo + hi) / 2, -6e-4], [1, 0, 0], [0, 1, 0], (2 * W, hi - lo))
        self.sheet = self.plane([0, w / 2, -1.2e-3], [1, 0, 0], [0, 1, 0], (2 * W, w))
        self.haze = self.plane([0, w / 2, -9e-4], [1, 0, 0], [0, 1, 0], (2 * W, w))
        # grey stand-ins for a still of the shell alone, at their TRUE places: their material squashes them, as a view's does its things
        for kind, c, r, a in M.standins(s):
            c, r = np.array(c, float), np.array(r, float)
            if kind == "ball":
                self.balls.append(self._row(c, ([0, 0, -1], [1, 0, 0]), (2 * r[2], 2 * r[0], 2 * r[1])) + [a, a, a, STANDIN])
                continue
            lo, hi = c - r, c + r
            if lo[1] < w < hi[1]:                                   # a cube has corners only: one that crosses the water is two, so that the break shows
                self.box(lo, [hi[0], w - 1e-4, hi[2]], (a,) * 3, STANDIN, self.boxes)
                lo[1] = w
            self.box(lo, hi, (a,) * 3, STANDIN, self.boxes)

    # ------------------------------------------------------------ numbers and lamps
    def params(self) -> dict:
        s, rip = self.s, TS.Ripple(self.s)
        air, water = TS.flux(s)
        p = {"Org": [*(C @ self.origin * 100), 0.0], "Box": [s.width, s.height, s.depth, s.level], "Bed": [*s.substrate, s.ruffle, s.flow],
             "Wet": [*s.loss, rip.tilt], "Veil": [*s.veil, s.drip if rip.nozzle else 0.0],
             "Ends": [float(s.ends[0] == "glass"), float(s.ends[1] == "glass"), float(s.air), water],
             "Mist": [*(rip.nozzle or (0.0, 0.0)), TS.DROP_HEIGHT, air], "Mark": [s.stain, s.meniscus, 0.0, 0.0]}
        for j in range(4):
            lamp = s.lamps[j] if j < len(s.lamps) else None
            if lamp is None:
                p.update({f"Lamp{j}": [0.0] * 4, f"Src{j}": [0.0] * 4, f"Col{j}": [0.0] * 4})
                continue
            at, (along, across) = TS.lamp_at(lamp, s), TS.glows(lamp, s)
            p.update({f"Lamp{j}": [at[0], lamp.above, at[2], lamp.power], f"Src{j}": [along, across, along / 2, float(rip.makes_net(lamp))],
                      f"Col{j}": [*lamp.colour, math.sin(math.radians(lamp.cone))]})
        return {k: [round(float(v), 6) for v in vals] for k, vals in p.items()}

    def lights(self) -> list[dict]:
        """Each lamp as rect lights that shine straight down (tank_shell_lamp.hlsl says which does what): for what is under water it stands where
        it is seen from down there, 1.333 times as high and drawn nearer the glass; the same again mirrored in the front glass; and, where the
        picture has air in it, one more where the lamp is, for what is dry. The light function puts in the rest."""
        s, out = self.s, []
        if len(s.lamps) > 4:
            raise SystemExit("the shell carries four lamps at most")
        for j, lamp in enumerate(s.lamps):
            at, (along, across) = TS.lamp_at(lamp, s), TS.glows(lamp, s)
            under = np.array([at[0], s.level + TS.N_WATER * lamp.above, at[2] / TS.K])
            ways = [(1, "under water", under, 1.0), (2, "off the front glass", under * [1, 1, -1], M.FRONT)] + ([(0, "in the air", at, 1.0)] if s.air else [])
            for which, name, p, share in ways:
                out.append({"label": f"lamp {j} {name}", "which": [j, which, 0, 0], "loc": [round(float(v) * 100, 3) for v in C @ (self.origin + p)], "rot": [-90.0, 0.0, 0.0],
                            "width": round(max(along, 0.01) * 100, 2), "height": round(max(across, 0.01) * 100 / (TS.K if which else 1.0), 2),
                            "candela": round(CANDELA * lamp.power * GAIN * share, 4), "colour": list(map(float, lamp.colour)), "shadows": which != 2,
                            "radius": round(100 * (2.5 + TS.N_WATER * lamp.above), 1)})
        return out

    def squash(self) -> list[float]:
        """For a view's own materials (tank_shell_squash.hlsl): the front glass x, the water's level z, the middle y, half the width: cm."""
        o = C @ self.origin * 100
        return [round(float(v), 3) for v in (o[0], o[2] + self.s.level * 100, o[1], self.s.width / 2 * 100 + 5.0)]


def record(name: str, folder: str, shells: dict, panes: dict | None = None) -> dict:
    """The whole record of a view's shells: ``shells`` is {TV: Shell}. The panes are every tank view's own (tank_shell.panes)."""
    panes = panes or TS.panes()
    out = {"name": name, "folder": folder, "k": TS.K, "n": TS.N_WATER, "gain": GAIN, "card": M.CARD, "glow": M.GLOW, "room": M.ROOM, "soft": M.SOFT, "fill": FILL, "end": list(TS.END_TINT),
           **TS.Ripple(next(iter(shells.values()))).numbers(), "screens": {}, "cameras": {}, "stands_in": {}}
    for sc, s in shells.items():
        s = TS.fit(s, panes[sc])
        e = Parts(s, panes[sc])
        out["screens"][sc] = {"params": e.params(), "solids": e.solids, "mirrors": e.mirrors, "line": e.line, "sheet": e.sheet, "haze": e.haze, "lights": e.lights(),
                              "boxes": e.boxes, "balls": e.balls, "squash": e.squash(), "origin": [round(float(v), 5) for v in e.origin]}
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
    path = where(name)
    path.write_text(json.dumps(record(name, folder, shells, panes), indent=1))
    return path


def counts(rec: dict) -> str:
    return "; ".join(f"{sc}: {len(e['solids'])} cubes, {len(e['mirrors'])} mirrors, 1 line, 2 sheets, {len(e['lights'])} lights, {len(e['boxes']) + len(e['balls'])} stand-ins"
                     for sc, e in rec["screens"].items())


# ---------------------------------------------------------------- the check: the rows, drawn through the exported camera

def _axes(rot) -> np.ndarray:
    """Unreal's FRotationMatrix, axes as columns."""
    pitch, yaw, roll = np.radians(rot)
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll)
    return np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T


def _corners(row, flat=False):
    """A row's eight corners (a plane's four) in Unreal's world, cm, from its place, turn and size as the engine would make them."""
    loc, R, size = np.array(row[:3]), _axes(row[3:6]), np.array(row[6:9]) * 100
    zs = (0.0,) if flat else (-0.5, 0.5)
    return np.array([loc + R @ (np.array([a, b, c]) * size) for a in (-0.5, 0.5) for b in (-0.5, 0.5) for c in zs])


def _squashed(pts, t):
    """What tank_shell_squash.hlsl does to a view's points."""
    wet = (pts[:, 2] < t[1]) & (pts[:, 0] > t[0])
    return np.where(wet[:, None], np.c_[t[0] + (pts[:, 0] - t[0]) / TS.K, pts[:, 1:]], pts)


def _project(cam: dict, pts: np.ndarray, size) -> np.ndarray:
    """Unreal world cm -> pixels, through the cine camera as written (sensor, focal length, shift), which is how the engine will see them."""
    v = (pts - np.array(cam["loc"])) @ _axes(cam["rot"])            # forward, right, up
    sw, sh = cam["sensor"]
    u = (v[:, 1] / v[:, 0] * cam["focal"] - cam["shift"][0] * sw / 2) / sw + 0.5
    w = 0.5 - (v[:, 2] / v[:, 0] * cam["focal"] - cam["shift"][1] * sh / 2) / sh
    return np.stack([u * size[0], w * size[1]], 1)


def check(rec: dict, shells: dict, panes: dict, path: Path, size=(960, 540)) -> float:
    """The exported rows as outlines, through the exported cameras, over the processor's own picture of the same shells: the two were worked
    out apart (rows here, bent rays there), so where the outlines sit on the picture's edges the export, the squash and the camera are right.
    Gives back how far the front glass's corners are from the picture's, in pixels: the rule that the screen is the glass."""
    from PIL import Image, ImageDraw
    ims, worst = [], 0.0
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]
    for sc, s in shells.items():
        e, cam = rec["screens"][sc], rec["cameras"][sc]
        im = Image.fromarray(M.Tracer(s, panes[sc], size, 1).frame(1.0))
        dr = ImageDraw.Draw(im)
        for rows, colour, flat in ((e["solids"], (255, 160, 0), False), (e["boxes"], (0, 255, 120), False), (e["mirrors"], (255, 0, 255), True), ([e["line"]], (0, 200, 255), True)):
            for row in rows:
                pts = _corners(row, flat)
                c = _project(cam, _squashed(pts, e["squash"]) if rows is e["boxes"] else pts, size)
                for a, b in ([(0, 1), (1, 3), (3, 2), (2, 0)] if flat else edges):
                    dr.line([tuple(c[a]), tuple(c[b])], fill=colour, width=1)
        a, b = np.meshgrid(np.linspace(0, math.pi, 25), np.linspace(0, 2 * math.pi, 49))
        unit = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], -1).reshape(-1, 3) / 2
        for row in e["balls"]:
            pts = np.array(row[:3]) + (unit * np.array(row[6:9]) * 100) @ _axes(row[3:6]).T
            for x, y in _project(cam, _squashed(pts, e["squash"]), size):
                dr.point((x, y), fill=(0, 255, 120))
        o, W = np.array(e["origin"]), s.width / 2
        got = _project(cam, np.array([C @ (o + p) * 100 for p in ([-W, 0, 0], [W, 0, 0], [-W, s.height, 0], [W, s.height, 0])]), size)
        worst = max(worst, float(np.abs(got - np.array([[0, size[1]], [size[0], size[1]], [0, 0], [size[0], 0]])).max()))
        ims.append(im)
    out = Image.new("RGB", (size[0] * len(ims), size[1]))
    for i, im in enumerate(ims):
        out.paste(im, (i * size[0], 0))
    out.save(path, quality=92)
    return worst


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--which", default="tank", choices=("tank", "terrarium"))
    ap.add_argument("--check", action="store_true", help="also draw the rows over the processor's picture")
    a = ap.parse_args()
    shells, panes = M.tanks(a.which)
    path = write("tank-shell" if a.which == "tank" else "tank-shell-terrarium", "TankShell", shells, panes)
    rec = json.loads(path.read_text())
    print(path)
    print(counts(rec))
    if a.check:
        pic = M.out_dir() / f"export_check_{a.which}.jpg"
        worst = check(rec, shells, panes, pic)
        print(pic)
        print(f"the front glass's corners against the picture's: {worst:.4f} px apart at worst")
        if worst > 0.05:
            raise SystemExit("the front glass is not the picture")


if __name__ == "__main__":
    main()

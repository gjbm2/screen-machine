"""The tank shell for Unreal, worked out here and written down as plain rows: aquarium/unreal/Python/aq_tank_shell.py only reads them.

    RUN="aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_export"
    $RUN                          # the shell's own record: <workspace>/assets/tank-shell/tank_shell.json (a tank under a bar, a tank under spots)
    $RUN --which terrarium        # tank_shell_terrarium.json: the variant with air above the water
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
from dataclasses import replace
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_motion as M

C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)        # the world's frame -> Unreal's (docs/AQUARIUM.md); the shell's frame is the world's, moved
PLAIN, GLOWS, GRAINS, STANDIN, STONE, WOOD, POLE = 0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0              # tank_shell_solid.hlsl
GAIN = 4.0                                                       # the lamps' light functions are carried at a quarter
BRIGHT = 0.62                                                    # measured on the first stills (24 Dec): the engine's own bounced light comes on top, and gave 1.75 times the processor's picture
CANDELA = math.pi * M.CARD * BRIGHT                              # a lamp of power 1: with the bounce, a white card a metre below reads CARD
PIECE = 0.45                                                     # m: a longer lamp is several lights, for the engine casts a light's shadow from its middle
FILL = 0.32                                                      # how much of the light with no direction the shell's own pieces are given; Lumen brings the rest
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


# river stones to dress the shell's own picture with (nobody's layout): middle (x, height over the bed, z), half sizes, turn, colour
STONES = [((-0.40, 0.10, -0.40), (0.20, 0.17, 0.13), 0.3, (0.30, 0.29, 0.27)), ((-0.17, 0.055, -0.34), (0.12, 0.09, 0.09), -0.5, (0.36, 0.33, 0.28)), ((-0.60, 0.05, -0.30), (0.09, 0.075, 0.08), 0.8, (0.26, 0.27, 0.27)),
          ((-0.30, 0.03, -0.20), (0.07, 0.045, 0.05), 0.2, (0.40, 0.36, 0.30)), ((-0.02, 0.022, -0.24), (0.045, 0.032, 0.035), 1.1, (0.30, 0.30, 0.30)), ((0.50, 0.075, -0.42), (0.14, 0.12, 0.10), -0.2, (0.33, 0.30, 0.26)),
          ((0.33, 0.03, -0.36), (0.065, 0.05, 0.05), 0.9, (0.27, 0.27, 0.26)), ((0.64, 0.03, -0.28), (0.06, 0.045, 0.055), 0.0, (0.38, 0.35, 0.31)), ((0.17, 0.012, -0.17), (0.026, 0.019, 0.022), 0.4, (0.34, 0.31, 0.27)),
          ((-0.52, 0.014, -0.15), (0.03, 0.022, 0.024), 0.7, (0.31, 0.30, 0.29)), ((0.45, 0.012, -0.20), (0.028, 0.019, 0.024), -0.7, (0.29, 0.29, 0.28)), ((0.12, 0.02, -0.50), (0.05, 0.035, 0.04), 0.5, (0.33, 0.31, 0.28))]

# and, in a tank with a black back, wood that reaches up under the surface, or its mirror has nothing to show: from, to, thickest (m), colour
BRANCHES = [((0.62, 0.06, -0.40), (-0.12, 0.72, -0.50), 0.036, (0.150, 0.095, 0.055)), ((0.36, 0.22, -0.44), (0.60, 0.91, -0.50), 0.024, (0.135, 0.085, 0.050)), ((0.14, 0.46, -0.46), (-0.58, 0.60, -0.36), 0.020, (0.160, 0.105, 0.060)),
            ((0.60, 0.10, -0.38), (0.08, 0.07, -0.24), 0.028, (0.140, 0.090, 0.050)), ((-0.02, 0.60, -0.49), (-0.36, 0.91, -0.44), 0.015, (0.150, 0.100, 0.060)), ((0.47, 0.52, -0.47), (0.76, 0.70, -0.34), 0.014, (0.150, 0.100, 0.060))]

# the same with air above: middle (x, height over the water, z)
BANK = [((-0.52, -0.13, -0.70), (0.34, 0.22, 0.15), 0.15, (0.20, 0.17, 0.12)), ((-0.12, -0.15, -0.72), (0.26, 0.20, 0.13), -0.2, (0.24, 0.21, 0.16)), ((0.60, -0.12, -0.70), (0.32, 0.20, 0.15), 0.1, (0.21, 0.18, 0.13)),
        ((-0.66, -0.06, -0.50), (0.13, 0.10, 0.10), 0.6, (0.30, 0.29, 0.27)), ((0.30, -0.02, -0.56), (0.10, 0.075, 0.08), -0.4, (0.33, 0.30, 0.26)), ((0.74, -0.03, -0.50), (0.09, 0.07, 0.08), 0.3, (0.28, 0.28, 0.27)),
        ((-0.28, -0.012, -0.34), (0.30, 0.042, 0.046), 0.12, (0.17, 0.115, 0.07)), ((-0.02, -0.23, -0.22), (0.10, 0.055, 0.07), 0.4, (0.32, 0.30, 0.26)), ((0.18, -0.25, -0.30), (0.055, 0.035, 0.045), -0.5, (0.27, 0.27, 0.26)),
        ((-0.40, -0.25, -0.20), (0.06, 0.035, 0.045), 0.9, (0.30, 0.28, 0.24)), ((0.62, -0.24, -0.26), (0.08, 0.05, 0.06), 0.2, (0.29, 0.28, 0.26))]


class Parts:
    """One enclosure's pieces in the shell's frame, as drawn, turned into Unreal's rows on the way out."""

    def __init__(self, s: TS.Shell, pane: dict, dress=False):
        self.s, self.pane, self.origin = s, pane, TS.place(pane)
        self.solids, self.mirrors, self.boxes, self.balls, self.tubes, self.bed = [], [], [], [], [], []
        self._shell(dress)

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

    def _shell(self, dress):
        s = self.s
        W, D, w, top = s.width / 2, s.depth, s.drawn, s.wall_top             # drawn: a full tank's water stands over the picture's top edge (TS.OVER)
        Dk = D / TS.K                                               # the back wall under the water, as drawn
        line = 0.004                                                # the dark line where the water climbs a wall
        aged = PLAIN + 0.45 * min(max(s.patina, 0.0), 1.0)              # a plain wall with patina: tank_shell_solid.hlsl reads kind / 0.45 of it
        paint = {"painted": (s.paint, aged), "black": ((0.02, 0.02, 0.022), aged), "lit": ((0.8,) * 3, GLOWS)}
        dim = lambda c: tuple(0.4 * v for v in c)                   # noqa: E731
        # the back wall: under the water, and (where there is air) above it
        if s.back != "none":
            c, k = paint[s.back]
            over = 0.02                                             # a full tank's wall goes on a little, for the ripples' crests to climb
            self.box([-W - THICK, -0.05, -Dk - THICK], [W + THICK, w - line if s.air else w + over, -Dk], c, k)
            if s.air:
                self.box([-W - THICK, w - line, -Dk - THICK], [W + THICK, w, -Dk], dim(c))
                self.box([-W - THICK, w, -D - THICK], [W + THICK, w + line, -D], dim(c))
                self.box([-W - THICK, w + line, -D - THICK], [W + THICK, top, -D], c, k)
        # the end walls: a mirror each where they are glass, and a thin dark line along the water
        for side, kind in ((-1, s.ends[0]), (1, s.ends[1])):
            x = lambda a, b: sorted((side * (W + a), side * (W + b)))                 # noqa: E731, B023
            if kind == "glass":
                self.mirrors.append(self.plane([side * W, w / 2, -Dk / 2], [0, 0, 1], [0, 1, 0], (Dk, w), 0))
                a, b = x(-s.seam[0], 0.0)                           # the silicone in the back corner
                self.box([a, 0, -Dk], [b, w if s.air else w + 0.02, -Dk + s.seam[0] / 2], (0.92 * s.seam[1], s.seam[1], 1.04 * s.seam[1]))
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
        self.solids.append(self._row(centre, (-u, [1, 0, 0]), (L, 2 * W + THICK, T)) + ([*s.sand, GRAINS] if max(s0, s1) > 0 else [0.30, 0.30, 0.30, PLAIN]))
        # the same bed with its top in heaps (TS.heap), for the bed's own material (tank_shell_bed.hlsl): a box whose top stands the highest heap over the plane,
        # in which the shader finds where each line of sight meets the heaps. Its kind is GRAINS + 0.25 x heaps. aq_tank_shell draws it in the flat one's place
        # once the bed's material is built; a record without it, or a project without the material, draws the flat bed above
        if max(s0, s1) > 0 and s.heaps > 0:
            H = TS.HEAP * min(s.heaps, 1.0) + 0.001
            cut = H * n[2] / -u[2]                                  # raised along its tilted face its top's front edge would stand in front of the glass: that much shorter there
            self.bed.append(self._row(centre + n * H / 2 + u * cut / 2, (-u, [1, 0, 0]), (L - cut, 2 * W + THICK, T + H)) + [*s.sand, GRAINS + 0.25 * min(s.heaps, 1.0)])
        # the water's surface: from below a mirror, drawn squashed with the rest; from above (the eye over the water) a half mirror, drawn where it is
        eye = np.asarray(self.pane["eye"], float) - self.origin
        if eye[1] < w:                                              # in a full tank the plane leans down to the back, under every trough: the shader finds the water over it
            dip = 0.0 if s.air else TS.DIP
            L = math.hypot(Dk, dip)
            self.mirrors.append(self.plane([0, w - dip / 2, -Dk / 2], [0, dip / L, Dk / L], [1, 0, 0], (L, 2 * W), 1))
        else:
            self.mirrors.append(self.plane([0, w, -D / 2], [0, 0, 1], [1, 0, 0], (D, 2 * W), 2))
        # just inside the front glass: the waterline's strip, and the sheets of water and of haze
        seen = min(w, s.height)                                     # a full tank's water stands over the picture's top edge (TS.TOP); what lies on the glass stops at the picture
        lo, hi = seen - 0.012, min(w + s.meniscus + s.stain + 0.006, s.height)
        self.line = self.plane([0, (lo + hi) / 2, -6e-4], [1, 0, 0], [0, 1, 0], (2 * W, hi - lo))
        self.sheet = self.plane([0, seen / 2, -1.2e-3], [1, 0, 0], [0, 1, 0], (2 * W, seen))
        self.haze = self.plane([0, seen / 2, -9e-4], [1, 0, 0], [0, 1, 0], (2 * W, seen))
        # grey stand-ins for a still of the shell alone, at their TRUE places: their material squashes them, as a view's does its things
        for c, r, turn, colour in STONES if dress and not s.air else ():
            self.balls.append(self._row([c[0], TS.bed(s, c[2]) + c[1], c[2]], ([math.sin(turn), 0, -math.cos(turn)], [math.cos(turn), 0, math.sin(turn)]), (2 * r[2], 2 * r[0], 2 * r[1])) + [*colour, STONE])
        if dress and not s.air:                                     # the filter's pipe in a back corner, coming down through the water
            x, z = 0.80 * W * s.flow, -D + 0.03
            self.tubes.append(self._row([x, (w + 0.27) / 2 - 1e-3, z], ([0, 0, -1], [1, 0, 0]), (0.022, 0.022, w - 0.27)) + [0.025, 0.028, 0.030, STANDIN])
            self.tubes.append(self._row([x, 0.265, z], ([0, 0, -1], [1, 0, 0]), (0.034, 0.034, 0.09)) + [0.018, 0.020, 0.022, STANDIN])
        for a, b, r, colour in BRANCHES if dress and s.back == "black" and not s.air else ():
            a, b = np.array(a), np.array(b)
            u = (b - a) / np.linalg.norm(b - a)
            v = np.cross(u, [0.0, 0.0, 1.0])
            self.balls.append(self._row((a + b) / 2, (u, v / np.linalg.norm(v)), (np.linalg.norm(b - a), 2 * r, 2 * r)) + [*colour, WOOD])
        if dress and s.air:                                         # a bank of stones at the back, a log and an upright branch through the waterline
            for c, r, turn, colour in BANK:
                self.balls.append(self._row([c[0], w + c[1], c[2]], ([math.sin(turn), 0, -math.cos(turn)], [math.cos(turn), 0, math.sin(turn)]), (2 * r[2], 2 * r[0], 2 * r[1])) + [*colour, STONE])
            for lo, hi in ((0.03, w - 1e-4), (w, 0.80)):            # in two, so that the break at the water shows
                self.tubes.append(self._row([0.50, (lo + hi) / 2, -0.45], ([0, 0, -1], [1, 0, 0]), (0.045, 0.045, hi - lo)) + [0.150, 0.100, 0.060, POLE])
        for kind, c, r, a in M.standins(s) if not dress else ():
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
        p = {"Org": [*(C @ self.origin * 100), 0.0], "Box": [s.width, s.height, s.depth, s.drawn], "Bed": [*s.substrate, s.ruffle, s.flow],
             "Wet": [*s.loss, rip.tilt], "Veil": [*s.veil, s.drip if rip.nozzle else 0.0],
             "Ends": [float(s.ends[0] == "glass"), float(s.ends[1] == "glass"), float(s.air), water],
             "Mist": [*(rip.nozzle or (0.0, 0.0)), TS.DROP_HEIGHT, air], "Mark": [s.stain, s.meniscus, float(s.steps), float(s.pebbles)]}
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
            under = np.array([at[0], s.drawn + TS.N_WATER * lamp.above, at[2] / TS.K])
            ways = [(1, "under water", under, 1.0), (2, "off the front glass", under * [1, 1, -1], M.FRONT)] + ([(0, "in the air", at, 1.0)] if s.air else [])
            for which, name, p, share in ways:
                n = max(1, round(along / PIECE)) if which != 2 else 1    # the light off the glass casts no shadow: one will do
                dxs = [along * ((i + 0.5) / n - 0.5) for i in range(n)]
                if which == 1 and n > 1:                              # a bar goes on in the mirror of each end pane, or the corners would be dark: its nearest piece, over there
                    dxs += [side * s.width - 2 * at[0] - (dxs[-1] if side > 0 else dxs[0]) for side, end in ((-1, s.ends[0]), (1, s.ends[1])) if end == "glass"]
                for i, dx in enumerate(dxs):
                    out.append({"label": f"lamp {j} {name}" + (f" {i}" if n > 1 else ""), "which": [j, which, round(dx, 5), round(along / 2 / n, 5)],
                            "loc": [round(float(v) * 100, 3) for v in C @ (self.origin + p + [dx, 0, 0])], "rot": [-90.0, 0.0, 0.0],
                            "width": round(max(along / n, 0.01) * 100, 2), "height": round(max(across, 0.01) * 100 / (TS.K if which else 1.0), 2),
                            "candela": round(CANDELA * lamp.power * GAIN * share / n, 4), "colour": list(map(float, lamp.colour)), "shadows": which != 2 and i < n,
                            "radius": round(100 * (2.5 + TS.N_WATER * lamp.above), 1)})
        return out

    def squash(self) -> list[float]:
        """For a view's own materials (tank_shell_squash.hlsl): the front glass x, the water's level z, the middle y, half the width: cm."""
        o = C @ self.origin * 100
        return [round(float(v), 3) for v in (o[0], o[2] + self.s.drawn * 100, o[1], self.s.width / 2 * 100 + 5.0)]


def record(name: str, folder: str, shells: dict, panes: dict | None = None, dress=False) -> dict:
    """The whole record of a view's shells: ``shells`` is {TV: Shell}. The panes are every tank view's own (tank_shell.panes)."""
    panes = panes or TS.panes()
    out = {"name": name, "folder": folder, "k": TS.K, "n": TS.N_WATER, "gain": GAIN, "card": M.CARD, "glow": M.GLOW, "room": M.ROOM, "soft": M.SOFT, "fill": FILL, "end": list(TS.END_TINT), "dip": TS.DIP,
           **TS.Ripple(next(iter(shells.values()))).numbers(), "screens": {}, "cameras": {}, "stands_in": {}}
    for sc, s in shells.items():
        s = TS.fit(s, panes[sc])
        e = Parts(s, panes[sc], dress)
        out["screens"][sc] = {"params": e.params(), "solids": e.solids, "bed": e.bed, "mirrors": e.mirrors, "line": e.line, "sheet": e.sheet, "haze": e.haze, "lights": e.lights(),
                              "boxes": e.boxes, "balls": e.balls, "tubes": e.tubes, "squash": e.squash(), "origin": [round(float(v), 5) for v in e.origin]}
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
    return d / (name.replace("-", "_") + ".json" if name.startswith("tank-shell-") else "tank_shell.json")        # never <view>.json: the import spec's name


def write(name: str, folder: str, shells: dict, panes: dict | None = None, dress=False) -> Path:
    path = where(name)
    path.write_text(json.dumps(record(name, folder, shells, panes, dress), indent=1))
    return path


def counts(rec: dict) -> str:
    return "; ".join(f"{sc}: {len(e['solids'])} cubes, {len(e['mirrors'])} mirrors, 1 line, 2 sheets, {len(e['lights'])} lights, {len(e['boxes']) + len(e['balls']) + len(e['tubes'])} stand-ins"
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
    ap.add_argument("--dress", action="store_true", help="river stones and a filter's pipe in place of the grey solids: written as <the record>_dressed")
    ap.add_argument("--swap", action="store_true", help="each TV gets the other's tank: written as <the record>-swapped")
    ap.add_argument("--check", action="store_true", help="also draw the rows over the processor's picture")
    ap.add_argument("--steps", type=int, help="every enclosure's mirrors follow this many steps: written as <the record>-s<N> (to time the mirror)")
    a = ap.parse_args()
    shells, panes = M.tanks(a.which)
    if a.steps:
        shells = {sc: replace(s, steps=a.steps) for sc, s in shells.items()}
    if a.swap:                                                      # only which end the filter is at stays with the TV
        shells = {sc: replace(o, flow=s.flow) for (sc, s), o in zip(shells.items(), list(shells.values())[::-1])}
    path = write(("tank-shell" if a.which == "tank" else "tank-shell-terrarium") + ("-swapped" if a.swap else "") + ("-dressed" if a.dress else "") + (f"-s{a.steps}" if a.steps else ""), "TankShell", shells, panes, a.dress)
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

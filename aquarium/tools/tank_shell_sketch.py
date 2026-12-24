"""The tank shell, grey: a real glass tank standing behind each TV, drawn at life size through both real windows from the room's eye
(docs/AQUARIUM_DAY.md, "the tank shell"; the contract is aquarium/handover/tank-shell.md).

    PYTHONPATH=. ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.tank_shell_sketch            # the three sizes, the choices, the shares
    ... -m aquarium.tools.tank_shell_sketch --only brief --size 480x270 --ss 1                  # one quick look

**The shell's frame** (metres, life size): the origin is the middle of the inside of the front glass, on the tank's inside floor. x to the viewer's
right, y up, z towards the viewer; the inside is x -width/2 .. width/2, y 0 .. height, z -depth .. 0. Water fills it from the floor to ``water``.
A view places its own things in that box and nowhere else.

**In the world** an enclosure stands behind its own screen: ``place(shell, pane)`` puts the origin under the pane from ``views.windows()``. Two screens
are metres apart on the wall, so two enclosures of one view stand well apart by themselves.

This is a small ray tracer, not the engine: light bends at the glass and the water (Snell, 1.333), the end panes and the underside of the surface
are the mirrors they are in a real tank, and the rest is grey with the lamp's light. It prints, for each window, how much of the picture each part has.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from aquarium.service import views

N_WATER = 1.333
SCREENS = ("south-screen", "north-screen")              # the left TV, the right TV
WALL, STAND, RIM, EDGE, LAMP, AIR, SURFACE, END, BACK, SUBSTRATE, INSIDE, LINE = range(12)
NAMES = ["the room's wall", "the stand", "rim", "glass edges and seams", "lamp", "air strip above the water", "the water's surface",
         "end walls", "back wall through water", "substrate", "the view's own things", "waterline"]
# The six shares the day's plan asks for, from the twelve above.
GROUPS = {"water": (BACK, SURFACE, INSIDE, LINE, AIR), "rim": (RIM, EDGE), "lamp": (LAMP,), "walls": (END,), "substrate": (SUBSTRATE,),
          "outside the tank": (WALL, STAND)}


@dataclass(frozen=True)
class Lamp:
    kind: str = "bar"                   # bar: on brackets across the rim. pendant: hung on wires. hood: hidden in a closed lid. dome: a reptile lamp hung inside
    x: float = 0.0                      # its middle, from the tank's middle
    z: float | None = None              # behind the inside of the front glass (a negative number); None: half way back
    above: float = 0.12                 # its underside above the water
    length: float | None = None         # along the tank; None: 0.8 of the inside width
    width: float = 0.12
    colour: tuple = (1.0, 1.0, 1.0)
    power: float = 1.0


@dataclass(frozen=True)
class Shell:
    """What a view gives the shell. Lengths in metres."""
    width: float = 1.536                # the inside, side to side
    height: float = 0.708               # the inside, floor to the top of the glass
    depth: float = 0.55                 # the inside, front to back
    glass: float = 0.012                # thickness of every pane
    rim: str = "none"                   # none: rimless, the glass's own edge. trim: a black frame top and bottom. brace: glass strips inside the top
    rim_top: float = 0.035
    rim_bottom: float = 0.030
    water: float = 0.683                # the level above the inside floor
    ruffle: float = 0.035               # the surface's slope, radians: 0 is a perfect mirror
    stain: float = 0.008                # the mineral band on the glass above the waterline
    meniscus: float = 0.003             # the bright line where the water climbs the glass
    lamps: tuple = (Lamp(),)
    back: str = "painted"               # glass (the room's wall shows through) | black | painted | lit | mirror
    ends: tuple = ("glass", "glass")    # left, right: glass is a mirror from inside, as in a real tank; or black | painted | lit | mirror
    paint: tuple = (0.17, 0.21, 0.26)   # of a painted wall
    substrate: tuple = (0.04, 0.09)     # its depth at the front glass and at the back; (0, 0) is a bare floor
    sill: float = 0.04                  # the stand's top above the bottom edge of the TV's pane
    set_back: float = 0.03              # the front glass behind the TV's plane
    offset: float = 0.0                 # the tank's middle to the right of the pane's middle
    wall_gap: float = 0.08              # from the back glass to the room's wall
    wall: float = 0.60                  # how light the room's wall is, 0 to 1
    room: float = 0.035                 # the room's own light on everything, beside the lamp's
    mist: tuple | None = None           # the terrarium: a pipe under the ceiling with a nozzle at (x, z)

    @classmethod
    def outside(cls, width: float, height: float, depth: float, glass: float = 0.012, **kw) -> "Shell":
        """A tank given by its outside, as a shop lists it. The water stands 25 mm under the top unless said."""
        kw.setdefault("water", height - glass - 0.025)
        return cls(width=width - 2 * glass, height=height - glass, depth=depth - 2 * glass, glass=glass, **kw)


def terrarium(**kw) -> Shell:
    """The terrarium's variant: an enclosure bigger than the pane, plain walls, a pool over the bottom third, air above it, a lamp rim and a mist nozzle."""
    base = dict(width=2.0, height=1.30, depth=0.80, glass=0.015, rim="none", water=0.36, ruffle=0.02, ends=("painted", "painted"), back="painted",
                substrate=(0.03, 0.30), sill=-0.06, set_back=0.0, wall_gap=0.3, lamps=(Lamp(kind="dome", x=0.35, z=-0.35, above=0.62, power=0.9),
                                                                                      Lamp(kind="dome", x=-0.45, z=-0.5, above=0.70, power=0.5)),
                mist=(-0.1, -0.25))
    base.update(kw)
    return Shell(**base)


def panes(strength: float = 0.5) -> dict[str, dict]:
    """Each TV at life size: its glass (``ll``, ``lr``, ``ul``) and the eye that looks through it, in the wall's frame (z = 0 is the TV's plane).

    All of it from ``views.windows()``: the room's own viewpoint gives the eye's distance and height, and ``strength`` says how far the eye stands
    from the TV's own middle towards that viewpoint sideways (0.5 is what the aquarium uses; 0 is straight in front of each TV)."""
    room, own = views.windows(scale=1.0, strength=1.0), views.windows(scale=1.0, strength=strength)
    out = {}
    for s in SCREENS:
        w = {k: np.array(v, float) for k, v in own[s].items()}
        w["eye"] = np.array([w["eye"][0], room[s]["eye"][1], room[s]["eye"][2]])
        out[s] = w
    return out


def place(s: Shell, pane: dict) -> np.ndarray:
    """Where the shell's origin stands in the wall's frame, behind this pane."""
    return np.array([(pane["ll"][0] + pane["lr"][0]) / 2 + s.offset, pane["ll"][1] + s.sill + s.glass, -(s.set_back + s.glass)])


def _sub(s: Shell, z):
    return s.substrate[0] + (s.substrate[1] - s.substrate[0]) * np.clip(-z / s.depth, 0, 1)


def _lamp_box(s: Shell, lamp: Lamp):
    L = lamp.length if lamp.length is not None else 0.8 * s.width
    z = -s.depth / 2 if lamp.z is None else lamp.z
    y = s.water + lamp.above
    if lamp.kind == "hood":
        e = s.glass + 0.004
        return np.array([-s.width / 2 - e, s.height - 0.012, -s.depth - e]), np.array([s.width / 2 + e, s.height + 0.09, e])
    if lamp.kind == "dome":
        return np.array([lamp.x - 0.09, y, z - 0.09]), np.array([lamp.x + 0.09, y + 0.14, z + 0.09])
    thick = 0.045 if lamp.kind == "pendant" else 0.025
    return np.array([lamp.x - L / 2, y, z - lamp.width / 2]), np.array([lamp.x + L / 2, y + thick, z + lamp.width / 2])


def _lamp_points(s: Shell, lamp: Lamp) -> np.ndarray:
    lo, hi = _lamp_box(s, lamp)
    k = 1 if lamp.kind == "dome" else 7
    x = np.linspace(lo[0], hi[0], 2 * k + 1)[1::2]
    return np.stack([x, np.full(k, lo[1] if lamp.kind != "hood" else s.height + 0.02), np.full(k, (lo[2] + hi[2]) / 2)], 1)


def _boxes(s: Shell, plane_z: float) -> list[tuple]:
    """Every solid thing as (low corner, high corner, kind, how light it is): the stand, rim, glass edges, lamps, and grey stand-ins for a view's rocks."""
    W, H, D, t, e = s.width / 2, s.height, s.depth, s.glass, 0.004
    green = (0.22, 0.46, 0.36)
    b = [((-50, -9, -D - t - s.wall_gap), (50, -t, plane_z + 1), STAND, 0.34)]
    for side in (-1, 1):                                                              # the end panes' edges, seen through the front glass
        b.append(((min(side * W, side * (W + t)), -t, -0.0005), (max(side * W, side * (W + t)), H, 0.0005), EDGE, green))
    b.append(((-W - t, -t, -0.0005), (W + t, 0, t), EDGE, green))                     # the floor pane's edge
    if s.rim != "trim" and not any(lamp.kind == "hood" for lamp in s.lamps):
        b.append(((-W - t, H - 0.003, 0), (W + t, H, t), EDGE, (0.5, 0.9, 0.72)))     # the cut top of the front glass catches the lamp
    if s.rim == "trim":
        for y0, y1 in ((-t, -t + s.rim_bottom), (H - s.rim_top, H + 0.005)):
            b.append(((-W - t - e, y0, 0.0005), (W + t + e, y1, t + e), RIM, 0.05))
            b.append(((-W - t - e, y0, -D - t - e), (W + t + e, y1, -D - 0.0005), RIM, 0.05))
            for side in (-1, 1):
                b.append(((min(side * (W + 0.0005), side * (W + t + e)), y0, -D - t - e), (max(side * (W + 0.0005), side * (W + t + e)), y1, t + e), RIM, 0.05))
        b.append(((-W, H - 0.003, -D), (W, H + 0.005, -D + 0.018), RIM, 0.05))        # the frame's inner lip at the back, seen from below
    if s.rim == "brace":
        y0, y1 = H - 0.015 - t, H - 0.015
        b += [((-W, y0, -0.07), (W, y1, 0), RIM, green), ((-W, y0, -D), (W, y1, -D + 0.07), RIM, green), ((-0.06, y0, -D), (0.06, y1, 0), RIM, green)]
    for lamp in s.lamps:
        lo, hi = _lamp_box(s, lamp)
        b.append((lo, hi, LAMP, 0.07))
        if lamp.kind == "bar":                                                        # brackets out to the end panes, and down onto them
            for side in (-1, 1):
                x0, x1 = sorted((side * (hi[0] - lamp.x) + lamp.x, side * (W + t)))
                b.append(((x0, lo[1] + 0.006, lo[2] + 0.03), (x1, lo[1] + 0.016, hi[2] - 0.03), LAMP, 0.07))
                x0, x1 = sorted((side * W, side * (W + t + 0.004)))
                b.append(((x0, H, lo[2] + 0.03), (x1, lo[1] + 0.016, hi[2] - 0.03), LAMP, 0.07))
        elif lamp.kind in ("pendant", "dome"):
            for dx in ((-0.35, 0.35) if lamp.kind == "pendant" else (0.0,)):
                x = (lo[0] + hi[0]) / 2 + dx * (hi[0] - lo[0])
                z = (lo[2] + hi[2]) / 2
                b.append(((x - 0.002, hi[1], z - 0.002), (x + 0.002, hi[1] + 4, z + 0.002), LAMP, 0.07))
    if s.mist:
        mx, mz = s.mist
        b += [((-W, H - 0.10, mz - 0.011), (W, H - 0.078, mz + 0.011), RIM, 0.10), ((mx - 0.012, H - 0.135, mz - 0.012), (mx + 0.012, H - 0.10, mz + 0.012), RIM, 0.10)]
    # Grey stand-ins for what a view places: a pile near each end (so the end mirrors have something to repeat) and a low one in the middle.
    f = _sub(s, -D * 0.6)
    if s.water < 0.6 * H:                                                             # a pool with land above it: a bank at the back and a log through the waterline
        b += [((-W, 0, -D), (W, s.water + 0.10, -D * 0.62), INSIDE, 0.42), ((-W * 0.55, s.water - 0.16, -D * 0.70), (W * 0.2, s.water + 0.09, -D * 0.25), INSIDE, 0.5),
              ((W * 0.45, 0, -D * 0.75), (W * 0.75, s.water + 0.42, -D * 0.5), INSIDE, 0.46)]
    else:
        b += [((-W + 0.04, 0, -D + 0.06), (-W + 0.24, f + 0.20, -D * 0.50), INSIDE, 0.66), ((-0.10, 0, -D * 0.72), (0.14, f + 0.10, -D * 0.40), INSIDE, 0.62),
              ((W - 0.30, 0, -D + 0.07), (W - 0.07, f + 0.26, -D * 0.45), INSIDE, 0.66), ((W - 0.46, 0, -D * 0.55), (W - 0.30, f + 0.09, -D * 0.25), INSIDE, 0.58)]
    return [(np.array(lo, float), np.array(hi, float), kind, np.broadcast_to(np.array(a, float), (3,))) for lo, hi, kind, a in b]


def _inside(s: Shell, p):
    return (np.abs(p[:, 0]) < s.width / 2) & (p[:, 1] > 0) & (p[:, 1] < s.height) & (p[:, 2] > -s.depth) & (p[:, 2] < 0)


def _light(s: Shell, p, n):
    """Grey light at points ``p`` facing ``n``: each lamp as a row of points shining down, as it reaches things under water (a lamp looks 1.333
    times higher from below and 1.78 times as strong along its axis), a little thrown back up off the water, and the room's own."""
    wet = _inside(s, p) & (p[:, 1] < s.water)
    e = np.full((len(p), 3), s.room) + np.where(wet, 0.085 * sum(lamp.power for lamp in s.lamps), 0.0)[:, None]      # water full of light
    for lamp in s.lamps:
        q = _lamp_points(s, lamp)
        col = np.array(lamp.colour, float) * lamp.power * 0.30
        for qi in q:
            qy = np.where(wet, s.water + N_WATER * (qi[1] - s.water), qi[1])
            L = np.stack([qi[0] - p[:, 0], qy - p[:, 1], qi[2] - p[:, 2]], 1)
            r2 = (L * L).sum(1)
            l = L / np.sqrt(r2)[:, None]
            lobe = 0.90 * np.clip(l[:, 1], 0, 1) + 0.10
            e += col * (np.where(wet, N_WATER ** 2, 1.0) * lobe * np.clip((n * l).sum(1), 0, 1) / np.maximum(r2, 0.02) / len(q))[:, None]
        for x in np.linspace(-0.4, 0.4, 5) * s.width:                                 # the lit water, as a dim lamp shining up
            L = np.array([x, s.water, -s.depth / 2]) - p
            r2 = (L * L).sum(1)
            l = L / np.sqrt(r2)[:, None]
            e += col * (np.where(wet, 0, 0.45) * np.clip(-l[:, 1], 0, 1) * np.clip((n * l).sum(1), 0, 1) / np.maximum(r2, 0.02) / 5)[:, None]
    return e


def _grid(a, b, step=0.1, line=0.004):
    """Faint lines every 10 cm, so that bending and mirrors can be read."""
    return np.where((np.abs((a / step + 0.5) % 1 - 0.5) < line / step) | (np.abs((b / step + 0.5) % 1 - 0.5) < line / step), 0.72, 1.0)


def _box_hit(o, d, lo, hi):
    inv = 1.0 / d
    t0, t1 = (lo - o) * inv, (hi - o) * inv
    near, far = np.minimum(t0, t1), np.maximum(t0, t1)
    tn, tf = near.max(1), far.min(1)
    ok = (tn <= tf) & (tf > 1e-6)
    return np.where(ok, np.maximum(tn, 0.0), np.inf), np.where(tn <= 0, 2, near.argmax(1))      # a ray that starts inside sees the face towards the room


def draw(s: Shell, pane: dict, size=(800, 450), ss: int = 2, bounces: int = 9) -> tuple[np.ndarray, dict]:
    """(the picture, 0..255; each part's share of it)."""
    origin = place(s, pane)
    eye, ll, lr, ul = (pane[k] - origin for k in ("eye", "ll", "lr", "ul"))
    w, h = size[0] * ss, size[1] * ss
    u, v = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h
    o = (ll + (lr - ll) * u[None, :, None] + (ul - ll) * (1 - v)[:, None, None]).reshape(-1, 3)
    d = o - eye
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    W, H, D = s.width / 2, s.height, s.depth
    wall_z = -D - s.glass - s.wall_gap
    boxes = _boxes(s, float(ll[2]))
    colour, kind_of, mark = np.zeros((len(o), 3)), np.full(len(o), -1), np.zeros(len(o))
    pix, wet_path, crossings = np.arange(len(o)), np.zeros(len(o)), np.zeros(len(o))
    k_sub = (s.substrate[1] - s.substrate[0]) / D
    n_sub = np.array([0.0, 1.0, k_sub]) / np.hypot(1.0, k_sub)
    walls = {"black": 0.03, "painted": np.array(s.paint), "lit": None, "mirror": None, "glass": None}
    nb = len(boxes)
    PXM, PXP, PBACK, PFRONT, PFLOOR, PSURF, PSUB, PWALL = range(nb, nb + 8)

    def finish(sel, p, n, albedo, kind, glow=None):
        """These rays end here."""
        facing = np.where(((n * d[sel]).sum(1) > 0)[:, None], -n, n)
        if glow is None:
            c = _light(s, p - d[sel] * 3e-5, facing) * albedo                         # lit on the side it is seen from
        else:
            c = np.broadcast_to(glow, (len(p), 3)).astype(float)
        keep = np.exp(-wet_path[sel][:, None] * np.array([0.30, 0.10, 0.16]))
        c = c * keep + np.array([0.05, 0.09, 0.08]) * (1 - keep)
        c = c * np.array([0.97, 0.99, 0.975]) ** crossings[sel][:, None]
        colour[pix[sel]] = c
        first = kind_of[pix[sel]] < 0
        kind_of[pix[sel][first]] = np.broadcast_to(kind, (len(p),))[first]

    for _ in range(bounces):
        if not len(o):
            break
        best, what = np.full(len(o), np.inf), np.full(len(o), -1)
        axis = np.zeros(len(o), int)
        for i, (lo, hi, _, _) in enumerate(boxes):
            t, a = _box_hit(o, d, lo, hi)
            m = t < best
            best[m], what[m], axis[m] = t[m], i, a[m]
        for name, ax, c in ((PXM, 0, -W), (PXP, 0, W), (PBACK, 2, -D), (PFRONT, 2, 0.0), (PFLOOR, 1, 0.0), (PSURF, 1, s.water), (PWALL, 2, wall_z)):
            t = (c - o[:, ax]) / d[:, ax]
            p = o + t[:, None] * d
            ok = (t > 1e-6) & (t < best)
            if name != PWALL:
                e = 1e-7
                ok &= (np.abs(p[:, 0]) <= W + e) & (p[:, 2] >= -D - e) & (p[:, 2] <= e) & (p[:, 1] >= -e) & (p[:, 1] <= H + e)
            best[ok], what[ok], axis[ok] = t[ok], name, ax
        t = (s.substrate[0] - o[:, 1] - k_sub * o[:, 2]) / (d[:, 1] + k_sub * d[:, 2])     # the substrate's sloping top
        p = o + t[:, None] * d
        ok = (t > 1e-6) & (t < best) & (np.abs(p[:, 0]) <= W) & (p[:, 2] >= -D) & (p[:, 2] <= 0) & (max(s.substrate) > 0)
        best[ok], what[ok] = t[ok], PSUB

        p = o + np.where(np.isfinite(best), best, 0.0)[:, None] * d
        wet_path += np.where(_inside(s, o + d * 1e-4) & ((o + d * 1e-4)[:, 1] < s.water) & np.isfinite(best), best, 0.0)
        n = np.zeros_like(o)
        n[np.arange(len(o)), axis] = 1.0
        go = np.zeros(len(o), bool)                                                   # rays that carry on
        new_d = d.copy()

        sel = what < 0                                                                # nothing: out into the room in front
        if sel.any():
            finish(sel, o[sel], -d[sel], 0.0, WALL, glow=(0.10,) * 3)               # the viewer's own room: the sketch does not know it
        for i, (_, _, kind, albedo) in enumerate(boxes):
            sel = what == i
            if not sel.any():
                continue
            glow = None
            if kind == LAMP:
                down = (axis[sel] == 1) & (d[sel][:, 1] > 0)                          # a lamp's underside, seen from below, is the light itself
                if down.any():
                    idx = np.flatnonzero(sel)[down]
                    one = np.zeros(len(o), bool)
                    one[idx] = True
                    finish(one, p[one], n[one], 0.0, LAMP, glow=(2.4, 2.4, 2.3))
                    sel = sel & ~one
            a = albedo
            if kind == STAND:
                a = albedo * _grid(p[sel][:, 0], p[sel][:, 2] * (axis[sel] == 1) + p[sel][:, 1] * (axis[sel] != 1), 0.3, 0.003)[:, None]
            if sel.any():
                finish(sel, p[sel], n[sel], a, kind, glow)
        sel = what == PWALL
        if sel.any():
            finish(sel, p[sel], n[sel], s.wall, WALL)
        sel = (what == PSUB) | (what == PFLOOR)
        if sel.any():
            nn = np.where((what[sel] == PSUB)[:, None], n_sub, np.array([0.0, 1.0, 0.0]))
            finish(sel, p[sel], nn, 0.62 * _grid(p[sel][:, 0], p[sel][:, 2])[:, None], SUBSTRATE)

        for name, wall_kind in ((PXM, s.ends[0]), (PXP, s.ends[1]), (PBACK, s.back), (PFRONT, "glass")):
            sel = what == name
            if not sel.any():
                continue
            q, dd, nn = p[sel], d[sel], n[sel]
            n_out = nn * (-1 if name in (PXM, PBACK) else 1)
            leaving = (dd * n_out).sum(1) > 0
            wet = q[:, 1] < s.water
            buried = q[:, 1] < _sub(s, q[:, 2])
            near = np.abs(q[:, 1] - s.water)
            corner = ((q[:, 2] > -0.006) | (q[:, 2] < -D + 0.006)) if name in (PXM, PXP) else (np.abs(q[:, 0]) > W - 0.006)
            seam = corner & leaving & (name != PFRONT)                                # the silicone bead in each inside corner
            kind = np.where(buried, SUBSTRATE, np.where(name == PFRONT, -1, np.where(~leaving, END, np.where(wet, END if name != PBACK else BACK, AIR))))
            idx = np.flatnonzero(sel)
            line = (near < s.meniscus) & ~buried & (name in (PFRONT, PBACK) or wall_kind == "glass")
            band = (q[:, 1] > s.water) & (q[:, 1] < s.water + s.stain) & ~buried
            if name == PFRONT:
                front = line & ~leaving
                mark[pix[idx[front]]] = 1.0
                mark[pix[idx[band & ~leaving & ~line]]] = np.maximum(mark[pix[idx[band & ~leaving & ~line]]], 0.3)
            else:                                                                     # on the other panes it is a faint line, also in the mirrors
                mark[pix[idx[line]]] = np.maximum(mark[pix[idx[line]]], 0.3)
            if name == PFRONT:
                first = (kind_of[pix[idx]] < 0) & line & ~leaving
                kind_of[pix[idx[first]]] = LINE
            stop = buried | seam
            if wall_kind in ("black", "painted", "lit"):
                stop = np.ones(len(q), bool)
            elif wall_kind == "mirror":
                stop = stop | ~leaving
            if stop.any():
                one = np.zeros(len(o), bool)
                one[idx[stop]] = True
                qs = q[stop]
                if wall_kind == "lit":
                    albedo, glow = 0.0, np.where((buried | seam)[stop][:, None], 0.03, 0.85) * np.ones(3)
                    glow = glow * (0.86 + 0.14 * _grid(qs[:, 0] if name == PBACK else qs[:, 2], qs[:, 1])[:, None])
                else:
                    paint = walls[wall_kind] if wall_kind in ("black", "painted") else 0.03
                    grid = _grid(qs[:, 0] if name in (PBACK, PFRONT) else qs[:, 2], qs[:, 1])[:, None]
                    albedo = np.where(buried[stop][:, None], 0.40, np.where(seam[stop][:, None], 0.03, paint * grid if wall_kind == "painted" else paint))
                    glow = None
                finish(one, qs, nn[stop], albedo, kind[stop], glow)
            more = ~stop
            if more.any():
                j = idx[more]
                first = (kind_of[pix[j]] < 0) & (kind[more] >= 0)
                kind_of[pix[j[first]]] = kind[more][first]
                inner = np.where(wet[more], N_WATER, 1.0)
                n1, n2 = np.where(leaving[more], inner, 1.0), np.where(leaving[more], 1.0, inner)
                always = wall_kind == "mirror"
                new_d[j] = _bend(dd[more], np.where(leaving[more][:, None], -n_out[more], n_out[more]), n1, n2,
                                 never=(name == PFRONT) & ~leaving[more], always=always)
                crossings[j] += 1
                go[j] = True

        sel = what == PSURF
        if sel.any():
            idx = np.flatnonzero(sel)
            q, dd = p[sel], d[sel]
            up = dd[:, 1] > 0
            sx = s.ruffle * (np.sin(41 * q[:, 0] + 13 * q[:, 2]) + 0.6 * np.sin(73 * q[:, 0] - 31 * q[:, 2] + 1.3))
            sz = s.ruffle * (np.cos(35 * q[:, 2] - 17 * q[:, 0]) + 0.6 * np.sin(61 * q[:, 2] + 47 * q[:, 0] + 0.7))
            nn = np.stack([-sx, np.ones(len(q)), -sz], 1)
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            first = kind_of[pix[idx]] < 0
            kind_of[pix[idx[first]]] = SURFACE
            new_d[idx] = _bend(dd, np.where(up[:, None], -nn, nn), np.where(up, N_WATER, 1.0), np.where(up, 1.0, N_WATER))
            go[idx] = True

        o = (p + new_d * 1e-5)[go]
        d = np.where(np.abs(new_d[go]) < 1e-9, 1e-9, new_d[go])
        pix, wet_path, crossings = pix[go], wet_path[go], crossings[go]
    kind_of[kind_of < 0] = WALL
    bright, band = (mark >= 1.0)[:, None], ((mark > 0) & (mark < 1.0))[:, None]       # the meniscus; the stain above it
    colour = np.where(bright, colour * 0.25 + np.array([0.70, 0.76, 0.73]), np.where(band, colour * 0.80 + np.array([0.10, 0.11, 0.105]), colour))
    img = (1 - np.exp(-1.25 * colour)) ** (1 / 2.2)
    img = img.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
    share = {NAMES[k]: float((kind_of == k).mean()) for k in range(12)}
    return (img * 255 + 0.5).astype(np.uint8), share


def _bend(d, n, n1, n2, never=False, always=False):
    """A ray meeting glass or the water's surface, ``n`` facing it: through, bent (Snell), or thrown back. Past the critical angle all of it is thrown
    back; short of it a real surface splits the light (Fresnel), and the sketch follows the larger half."""
    cosi = -(d * n).sum(1)
    eta = n1 / n2
    k = 1 - eta * eta * (1 - cosi * cosi)
    cost = np.sqrt(np.maximum(k, 0))
    rs = ((n1 * cosi - n2 * cost) / (n1 * cosi + n2 * cost + 1e-12)) ** 2
    rp = ((n1 * cost - n2 * cosi) / (n1 * cost + n2 * cosi + 1e-12)) ** 2
    back = np.where(k < 0, 1.0, (rs + rp) / 2)
    mirror = ((back > 0.5) & ~np.asarray(never)) | (k < 0) | always
    through = eta[:, None] * d + (eta * cosi - cost)[:, None] * n
    return np.where(mirror[:, None], d + 2 * cosi[:, None] * n, through)


def grouped(share: dict) -> dict:
    return {g: sum(share[NAMES[k]] for k in ks) for g, ks in GROUPS.items()}


# The three sizes of the day's plan, each by its outside; and the choices that are the owner's, each one setting changed on the first.
SIZES = {
    "brief": ("1.56 x 0.72 m, the brief's", Shell.outside(1.56, 0.72, 0.574)),
    "small": ("1.20 x 0.60 m, a shop's four-foot tank", Shell.outside(1.20, 0.60, 0.50, sill=0.10)),
    "full": ("1.80 x 1.10 m, fills the pane", Shell.outside(1.80, 1.10, 0.624, glass=0.015, sill=-0.09, set_back=0.0, water=1.03)),
}
CHOICES = {
    "back-painted": ("back wall: painted (as in the sizes)", {}),
    "back-glass": ("back wall: clear glass, wall behind", {"back": "glass"}),
    "back-black": ("back wall: black", {"back": "black"}),
    "back-lit": ("back wall: a lit panel", {"back": "lit"}),
    "back-mirror": ("back wall: mirrored", {"back": "mirror"}),
    "rim-trim": ("black frame, lamp in a closed hood", {"rim": "trim", "lamps": (Lamp(kind="hood"),)}),
    "rim-brace": ("glass braces, a pendant lamp on wires", {"rim": "brace", "lamps": (Lamp(kind="pendant", above=0.17, length=0.9),)}),
    "ends-black": ("end walls black: no mirrors", {"ends": ("black", "black")}),
}


def _label(img: np.ndarray, text: str, sub: str = ""):
    from PIL import Image, ImageDraw, ImageFont
    bar = 26 + (20 if sub else 0)
    im = Image.new("RGB", (img.shape[1], img.shape[0] + bar), (0, 0, 0))
    im.paste(Image.fromarray(img), (0, bar))
    try:
        f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
        f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    dr = ImageDraw.Draw(im)
    dr.text((8, 3), text, fill=(255, 255, 255), font=f1)
    if sub:
        dr.text((8, 26), sub, fill=(215, 215, 215), font=f2)
    return im


def sheet(rows: list[list], path: Path, gap: int = 6):
    from PIL import Image
    w, h = rows[0][0].size
    out = Image.new("RGB", (len(rows[0]) * (w + gap) + gap, len(rows) * (h + gap) + gap), (16, 16, 16))
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            out.paste(im, (gap + c * (w + gap), gap + r * (h + gap)))
    out.save(path, quality=90)


def _line(share: dict) -> str:
    g = grouped(share)
    return "  ".join(f"{k} {100 * v:.0f}%" for k, v in g.items())


def main():
    from aquarium.tools.common import workspace
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=None, help="where the pictures go (default: the workspace's renders/tank_shell)")
    ap.add_argument("--size", default="800x450")
    ap.add_argument("--ss", type=int, default=2, help="rays across each pixel")
    ap.add_argument("--only", default="", help="sizes, choices, eye, terrarium: a comma list (default: all)")
    a = ap.parse_args()
    out = a.out or workspace() / "renders" / "tank_shell"
    out.mkdir(parents=True, exist_ok=True)
    size = tuple(int(x) for x in a.size.split("x"))
    only = set(filter(None, a.only.split(",")))
    room, own = panes(0.5), panes(0.0)
    shares = {}

    def one(key, title, shell, pane_set, screen):
        img, share = draw(shell, pane_set[screen], size, a.ss)
        shares[f"{key}/{screen}"] = {"settings": title, "shares": share, "grouped": grouped(share)}
        print(f"{key:14s} {screen:13s} {_line(share)}")
        for k, v in share.items():
            if v > 0.0005:
                print(f"{'':30s}{k}: {100 * v:.1f}%")
        return _label(img, f"{title}   |   {'left TV' if screen == SCREENS[0] else 'right TV'}", _line(share))

    if not only or "sizes" in only:
        sheet([[one(k, t, s, room, sc) for sc in SCREENS] for k, (t, s) in SIZES.items()], out / "layout.jpg")
    if not only or "eye" in only:
        t, s = SIZES["brief"]
        sheet([[one("eye-room", "seen from the room's middle (as the reef is)", s, room, sc) for sc in SCREENS],
               [one("eye-own", "seen from straight in front of each TV", s, own, sc) for sc in SCREENS]], out / "eye.jpg")
    if not only or "choices" in only:
        t, s = SIZES["brief"]
        ims = [one(k, text, replace(s, **kw), room, SCREENS[0]) for k, (text, kw) in CHOICES.items()]
        sheet([ims[i:i + 2] for i in range(0, len(ims), 2)], out / "choices.jpg")
    if not only or "terrarium" in only:
        s = terrarium()
        low = replace(s, sill=-0.30, height=1.50)                                     # the same enclosure standing 24 cm lower behind the pane
        sheet([[one("terrarium", "terrarium: 2.0 m inside, waterline a third up", s, room, sc) for sc in SCREENS],
               [one("terrarium-low", "terrarium: the same, waterline 7 cm up", low, room, sc) for sc in SCREENS]], out / "terrarium.jpg")
    (out / f"shares{'_' + '_'.join(sorted(only)) if only else ''}.json").write_text(json.dumps(shares, indent=1))
    print("pictures in", out)


if __name__ == "__main__":
    main()

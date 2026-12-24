"""The tank shell's water, moving, on the processor: the underside of the surface as a shivering mirror of what is in the tank, the bright
waterline and meniscus at the front glass, the lamp's light rippling on the substrate and the back wall, and the terrarium's pool seen from
above with a dripper's rings. One small ripple field for each enclosure drives all of it (aquarium/service/world/tank_shell.py, Ripple).

    RUN="aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_motion"
    $RUN still --which tank --size 480x270 --ss 1 --t 1.0            # one quick look, both TVs side by side
    $RUN sheet --which tank                                           # twelve panels laid out as the film's sheet: whole, crops, and a strip in time
    $RUN film --which tank --seconds 15                               # <workspace>/renders/tank_shell/motion_tank.mp4, 1920 x 540, 30 a second
    $RUN film --which terrarium --seconds 15

It is the grey sketch's ray tracer (tank_shell_sketch.py) made to move, and it is not the engine. What stands still is traced once for each
TV; for each frame only three things are worked out again: the rays that meet the water's surface (they are followed on with the surface
as it leans at that moment), the lamp's net on everything under water, and the line at the glass.

What it adds to the sketch's light: the front glass and glass ends throw the lamp's light back into the water (they are mirrors for light
as for sight), so the fronts of things are lit; and where the eye is above the water the surface splits each ray by Fresnel's rule in two.
"""
from __future__ import annotations

import argparse
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_sketch as SK

N = TS.N_WATER
F32 = np.float32


def tanks() -> dict:
    """What the clips show. The left TV: the brief's tank under a long bar (even light, as the film's). The right TV: the same tank under two
    small LED spots hung 20 cm over a brisker surface, whose light makes a net on the sand (a lamp close to the water, or a long one, makes none). The terrarium: the variant with air above the water, from its builder's raised eye."""
    brief = TS.Shell.outside(1.56, 0.72, 0.574)
    spots = replace(brief, flow=1.0, ruffle=0.07, lamps=(TS.Lamp(kind="pendant", x=-0.30, above=0.20, length=0.16, width=0.10, source=(0.006, 0.006), power=0.5),
                                                         TS.Lamp(kind="pendant", x=0.34, above=0.20, length=0.16, width=0.10, source=(0.006, 0.006), power=0.5)))
    return {"tank": ({"south-screen": brief, "north-screen": spots}, TS.panes()),
            # the nozzle over open water between the stand-in log and the block (the sketch's own place for it is over the log: no rings)
            "terrarium": ({"south-screen": TS.terrarium(mist=(0.32, -0.13)), "north-screen": TS.terrarium(mist=(0.32, -0.13), flow=1.0)}, TS.panes(rise=0.20))}


def _split(d, n, n1, n2):
    """A ray meeting the water's surface, ``n`` facing it: (thrown back, through, the share thrown back). Past the critical angle all of it."""
    cosi = -(d * n).sum(1)
    eta = n1 / n2
    k = 1 - eta * eta * (1 - cosi * cosi)
    cost = np.sqrt(np.maximum(k, 0))
    rs = ((n1 * cosi - n2 * cost) / (n1 * cosi + n2 * cost + 1e-12)) ** 2
    rp = ((n1 * cost - n2 * cosi) / (n1 * cost + n2 * cosi + 1e-12)) ** 2
    back = np.where(k < 0, 1.0, (rs + rp) / 2)
    return d + 2 * cosi[:, None] * n, eta[:, None] * d + (eta * cosi - cost)[:, None] * n, back


class Tracer:
    """One enclosure through one pane. ``frame(t)`` is the picture at time t, 0..255."""

    def __init__(self, s: TS.Shell, pane: dict, size=(960, 540), ss=2, bounces: int = 9):
        ss = (ss, ss) if isinstance(ss, int) else tuple(ss)        # rays across a pixel and down it
        self.s, self.rip, self.size, self.ss, self.bounces = s, TS.Ripple(s), size, ss, bounces
        origin = TS.place(s, pane)
        eye, ll, lr, ul = (np.asarray(pane[k], float) - origin for k in ("eye", "ll", "lr", "ul"))
        w, h = size[0] * ss[0], size[1] * ss[1]
        u, v = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h
        o = (ll + (lr - ll) * u[None, :, None] + (ul - ll) * (1 - v)[:, None, None]).reshape(-1, 3)
        d = o - eye
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        self.n = len(o)
        self.boxes = SK._boxes(s, float(ll[2]))
        W, D = s.width / 2, s.depth
        self.k_sub = (s.substrate[1] - s.substrate[0]) / D
        self.n_sub = np.array([0.0, 1.0, self.k_sub]) / np.hypot(1.0, self.k_sub)
        # the lamps, and their light thrown back by the glass: (points, colour, only under water, the lamp itself or None, the lamp whose net
        # this light carries or None, where that net is read). The light off the front glass came through the same surface: it carries the
        # lamp's net too, mirrored
        self.lights = []
        for lamp in s.lamps:
            q, col = SK._lamp_points(s, lamp), np.array(lamp.colour, float) * lamp.power * 0.30
            self.lights.append((q, col, False, lamp, lamp, np.ones(3)))
            self.lights.append((q * [1, 1, -1], col * 0.6, True, None, lamp, np.array([1.0, 1.0, -1.0])))   # off the front glass
            if s.back in ("glass", "mirror"):
                self.lights.append((q * [1, 1, -1] + [0, 0, -2 * D], col * 0.6, True, None, None, None))
            for side, kind in ((-1, s.ends[0]), (1, s.ends[1])):
                if kind in ("glass", "mirror"):
                    self.lights.append((q * [-1, 1, 1] + [2 * side * W, 0, 0], col * 0.6, True, None, None, None))
        self.shimmer = [i for i, light in enumerate(self.lights)
                        if light[4] is not None and (float(self.rip.fade(light[4], 0.3 * s.water).max()) > 0.02 or self.rip.nozzle)]
        self.solid = [(lo, hi) for lo, hi, kind, _ in self.boxes if kind == SK.INSIDE]                  # what casts a shadow in the lamp's own light
        # the first pass: everything that stands still, and the rays that wait at the water's surface
        self.kind_of = np.full(self.n, -1)
        self.front = np.full((self.n, 2), np.nan, F32)             # where each ray crosses the front glass: x, and its height over the still water
        self.mark = np.zeros(self.n, F32)                          # the faint line on the other panes
        T, self.parked = self._trace(o, d, np.arange(self.n), np.ones(self.n), np.zeros(self.n), np.zeros(self.n), None, True)
        base, gains = self._lit(T, None)
        self.base = np.zeros((self.n, 3), F32)
        np.add.at(self.base, T["pix"], base.astype(F32))
        self.static = [(i, T["pix"][m], g[m].astype(F32), T["p"][m].astype(F32)) for i, g in gains.items() if (m := g.any(1)).any()]
        self.once = all(len(np.unique(pix)) == len(pix) for _, pix, _, _ in self.static)      # a standing ray ends once: its pixel can be added to directly
        self.kind_of[self.kind_of < 0] = SK.WALL
        reach = 0.012 + s.meniscus + s.stain                       # the rays that can ever meet the line at the front glass: only these are worked each frame
        self.line = np.flatnonzero(np.isfinite(self.front[:, 0]) & (np.abs(self.front[:, 1]) < reach))
        self.share = {SK.NAMES[k]: float((self.kind_of == k).mean()) for k in range(12)}

    # ---------------------------------------------------------------- light
    def _light(self, p, n, shadows=True):
        """(the light that does not ripple, {light's number: its light}) at points p facing n: as the sketch's, with the glass's mirrors."""
        s = self.s
        wet = SK._inside(s, p) & (p[:, 1] < s.water)
        amb = np.full((len(p), 3), s.room) + np.where(wet, 0.085 * sum(lamp.power for lamp in s.lamps), 0.0)[:, None]
        if "painted" in (s.back, *s.ends):                           # painted walls throw the lamps' light about the air inside: no face in there is black
            dry = SK._inside(s, p) & ~wet
            amb = amb + np.where(dry, 0.16 * sum(lamp.power for lamp in s.lamps), 0.0)[:, None] * np.asarray(s.paint, float)
        front = ~wet & (p[:, 2] > 0) & (p[:, 1] < s.water)             # in front of the glass, under the waterline: the lamp's own light does not get out
        amb = amb + TS.spill(s, p, n)[:, None]                         # there; what does is the lit tank's own glow (the stand's top)
        per = {}
        for i, (q, col, under, lamp, _, _) in enumerate(self.lights):
            e = np.zeros(len(p))
            for qi in q:
                qy = np.where(wet, s.water + N * (qi[1] - s.water), qi[1])
                L = np.stack([qi[0] - p[:, 0], qy - p[:, 1], qi[2] - p[:, 2]], 1)
                r2 = (L * L).sum(1)
                l = L / np.sqrt(r2)[:, None]
                lobe = 0.90 * np.clip(l[:, 1], 0, 1) + 0.10
                got = np.where(wet, N ** 2, 0.0 if under else 1.0) * lobe * np.clip((n * l).sum(1), 0, 1) / np.maximum(r2, 0.02) / len(q)
                got = np.where(front, 0.0, got)
                if lamp is not None and shadows:                                      # the lamp's own light is stopped by what stands in it
                    m = np.flatnonzero(got > 0)
                    if len(m):
                        o, ll_ = p[m] + n[m] * 2e-4, np.where(np.abs(l[m]) < 1e-9, 1e-9, l[m])
                        far = np.sqrt(r2[m])
                        dark = np.zeros(len(m), bool)
                        for lo, hi in self.solid:
                            dark |= SK._box_hit(o, ll_, lo, hi)[0] < far
                        got[m[dark]] = 0.0
                e += got
            e = e[:, None] * col
            if lamp is not None:                                                      # the lit water, as a dim lamp shining up at what is dry
                up = np.zeros(len(p))
                for x in np.linspace(-0.4, 0.4, 5) * s.width:
                    L = np.array([x, s.water, -s.depth / 2]) - p
                    r2 = (L * L).sum(1)
                    l = L / np.sqrt(r2)[:, None]
                    up += np.where(wet, 0, 0.45) * np.clip(-l[:, 1], 0, 1) * np.clip((n * l).sum(1), 0, 1) / np.maximum(r2, 0.02) / 5
                amb += up[:, None] * col
            if i in self.shimmer:
                per[i] = np.where(wet[:, None], e, 0.0)
                amb += np.where(wet[:, None], 0.0, e)
            else:
                amb += e
        return amb, per

    def _lit(self, T, t, nets=None):
        """What ended rays bring to their pixels: (colour, {light: its rippling part}). With a time, the net is worked out and added in."""
        if not len(T["pix"]):
            return np.zeros((0, 3)), {}
        through = (T["keep"] * (np.array([0.97, 0.99, 0.975]) ** T["cross"][:, None]) * T["wgt"][:, None])
        veil = np.array(self.s.veil) * (1 - T["keep"]) * (np.array([0.97, 0.99, 0.975]) ** T["cross"][:, None]) * T["wgt"][:, None]
        amb, per = self._light(T["p"] - T["d"] * 3e-5, T["n"], shadows=t is None)       # in the moving mirror the shadows are left out: too small to see, and dear
        glow = T["glow"]
        lit = ~np.isfinite(glow[:, 0])
        base = np.where(lit[:, None], amb * T["alb"], np.nan_to_num(glow)) * through + veil
        gains = {i: np.where(lit[:, None], e * T["alb"], 0.0) * through for i, e in per.items()}
        if t is not None:
            for i, g in gains.items():
                if nets is not None:                                                 # this frame's tables, as the standing rays read them
                    base = base + g * self._read(nets[i], T["p"])[:, None]
                    continue
                p = T["p"] * self.lights[i][5]
                base = base + g * self.rip.caustic(self.lights[i][4], p[:, 0], p[:, 1], p[:, 2], t)[:, None]
        return base, gains

    # ---------------------------------------------------------------- the rays
    def _trace(self, o, d, pix, wgt, wet_path, cross, t, park):
        """Follow rays to their ends. ``park``: those that meet the water's surface stop there and are given back (they move). Else the
        surface leans as the ripples have it at time t."""
        s, boxes = self.s, self.boxes
        W, H, D = s.width / 2, s.height, s.depth
        wall_z = -D - s.glass - s.wall_gap
        nb = len(boxes)
        PXM, PXP, PBACK, PFRONT, PFLOOR, PSURF, PSUB, PWALL = range(nb, nb + 8)
        walls = {"black": 0.03, "painted": np.array(s.paint), "lit": None, "mirror": None, "glass": None}
        loss = np.array(s.loss)
        out = {k: [] for k in ("pix", "wgt", "p", "d", "n", "alb", "glow", "keep", "cross")}
        parked = {k: [] for k in ("pix", "wgt", "p", "d", "wet", "cross")}
        split = np.zeros(len(o), bool)                                                # a ray is split in two once, at its first meeting with the surface
        d = np.where(np.abs(d) < 1e-9, 1e-9, d)

        def finish(sel, p, n, albedo, kind, glow=None):
            idx = np.flatnonzero(sel) if sel.dtype == bool else sel
            dd = d[idx]
            facing = np.where(((n * dd).sum(1) > 0)[:, None], -n, n)
            out["pix"].append(pix[idx]); out["wgt"].append(wgt[idx]); out["p"].append(p); out["d"].append(dd); out["n"].append(facing)
            out["alb"].append(np.broadcast_to(np.asarray(albedo, float), (len(idx), 3)) if np.ndim(albedo) < 2 else albedo)
            out["glow"].append(np.full((len(idx), 3), np.nan) if glow is None else np.broadcast_to(np.asarray(glow, float), (len(idx), 3)))
            out["keep"].append(np.exp(-wet_path[idx][:, None] * loss)); out["cross"].append(cross[idx])
            if park:
                first = self.kind_of[pix[idx]] < 0
                self.kind_of[pix[idx][first]] = np.broadcast_to(kind, (len(idx),))[first]

        for _ in range(self.bounces):
            if not len(o):
                break
            best, what = np.full(len(o), np.inf), np.full(len(o), -1)
            axis = np.zeros(len(o), int)
            for i, (lo, hi, _, _) in enumerate(boxes):
                tt, a = SK._box_hit(o, d, lo, hi)
                m = tt < best
                best[m], what[m], axis[m] = tt[m], i, a[m]
            for name, ax, c in ((PXM, 0, -W), (PXP, 0, W), (PBACK, 2, -D), (PFRONT, 2, 0.0), (PFLOOR, 1, 0.0), (PSURF, 1, s.water), (PWALL, 2, wall_z)):
                tt = (c - o[:, ax]) / d[:, ax]
                p = o + tt[:, None] * d
                ok = (tt > 1e-6) & (tt < best)
                if name != PWALL:
                    e = 1e-7
                    ok &= (np.abs(p[:, 0]) <= W + e) & (p[:, 2] >= -D - e) & (p[:, 2] <= e) & (p[:, 1] >= -e) & (p[:, 1] <= H + e)
                best[ok], what[ok], axis[ok] = tt[ok], name, ax
            tt = (s.substrate[0] - o[:, 1] - self.k_sub * o[:, 2]) / (d[:, 1] + self.k_sub * d[:, 2])
            p = o + tt[:, None] * d
            ok = (tt > 1e-6) & (tt < best) & (np.abs(p[:, 0]) <= W) & (p[:, 2] >= -D) & (p[:, 2] <= 0) & (max(s.substrate) > 0)
            best[ok], what[ok] = tt[ok], PSUB

            p = o + np.where(np.isfinite(best), best, 0.0)[:, None] * d
            start = o + d * 1e-4
            wet_path = wet_path + np.where(SK._inside(s, start) & (start[:, 1] < s.water) & np.isfinite(best), best, 0.0)
            n = np.zeros_like(o)
            n[np.arange(len(o)), axis] = 1.0
            go = np.zeros(len(o), bool)
            new_d = d.copy()
            more_o, more_d, more_i, more_w = [], [], [], []                           # the second halves of rays split at the surface

            sel = what < 0
            if sel.any():
                finish(sel, o[sel], -d[sel], 0.0, SK.WALL, glow=(0.10,) * 3)
            for i, (_, _, kind, albedo) in enumerate(boxes):
                sel = what == i
                if not sel.any():
                    continue
                if kind == SK.LAMP:
                    down = (axis[sel] == 1) & (d[sel][:, 1] > 0)                      # a lamp's underside, seen from below, is the light itself
                    if down.any():
                        idx = np.flatnonzero(sel)[down]
                        finish(idx, p[idx], n[idx], 0.0, SK.LAMP, glow=(2.4, 2.4, 2.3))
                        sel = sel.copy()
                        sel[idx] = False
                a, glow = albedo, None
                if kind == SK.STAND:                                                  # a dark cabinet, as the film's
                    a = np.full(3, TS.STAND)
                if kind == SK.EDGE and sel.any():                                     # a cut edge carries the lamps' light; the floor pane's lies under the bed
                    under = TS.floor_edge(s) if boxes[i][1][1] <= 1e-9 else 1.0
                    glow = np.asarray(TS.EDGE) * (under * TS.edge_light(s, p[sel]))[:, None]
                if sel.any():
                    finish(sel, p[sel], n[sel], a, kind, glow)
            sel = what == PWALL
            if sel.any():
                finish(sel, p[sel], n[sel], s.wall, SK.WALL)
            sel = (what == PSUB) | (what == PFLOOR)
            if sel.any():
                nn = np.where((what[sel] == PSUB)[:, None], self.n_sub, np.array([0.0, 1.0, 0.0]))
                finish(sel, p[sel], nn, 0.62 * SK._grid(p[sel][:, 0], p[sel][:, 2])[:, None] * np.ones(3), SK.SUBSTRATE)

            bead, bead_light = TS.seam(s)
            for name, wall_kind in ((PXM, s.ends[0]), (PXP, s.ends[1]), (PBACK, s.back), (PFRONT, "glass")):
                sel = what == name
                if not sel.any():
                    continue
                q, dd, nn = p[sel], d[sel], n[sel]
                n_out = nn * (-1 if name in (PXM, PBACK) else 1)
                leaving = (dd * n_out).sum(1) > 0
                wet = q[:, 1] < s.water
                buried = q[:, 1] < SK._sub(s, q[:, 2])
                near = np.abs(q[:, 1] - s.water)
                corner = ((q[:, 2] > -bead) | (q[:, 2] < -D + bead)) if name in (PXM, PXP) else (np.abs(q[:, 0]) > W - bead)
                seam = corner & leaving & (name != PFRONT)                            # the silicone bead in each inside corner
                kind = np.where(buried, SK.SUBSTRATE, np.where(name == PFRONT, -1, np.where(~leaving, SK.END, np.where(wet, SK.END if name != PBACK else SK.BACK, SK.AIR))))
                idx = np.flatnonzero(sel)
                if name == PFRONT:
                    if park:                                                          # the line at the front glass is drawn afresh in every frame
                        j = idx[~leaving & ~buried]
                        self.front[pix[j], 0], self.front[pix[j], 1] = p[j, 0], p[j, 1] - s.water
                elif park:                                                            # on the other panes a faint line, also in the mirrors
                    line = (near < s.meniscus) & ~buried & (name == PBACK or wall_kind == "glass")
                    self.mark[pix[idx[line]]] = np.maximum(self.mark[pix[idx[line]]], 0.3)
                stop = buried | seam
                if wall_kind in ("black", "painted", "lit"):
                    stop = np.ones(len(q), bool)
                elif wall_kind == "mirror":
                    stop = stop | ~leaving
                if stop.any():
                    qs = q[stop]
                    if wall_kind == "lit":
                        albedo, glow = 0.0, np.where(buried[stop][:, None], 0.03, np.where(seam[stop][:, None], bead_light, 0.85)) * np.ones(3)
                        glow = glow * (0.86 + 0.14 * SK._grid(qs[:, 0] if name == PBACK else qs[:, 2], qs[:, 1])[:, None])
                    else:
                        paint = walls[wall_kind] if wall_kind in ("black", "painted") else 0.03
                        grid = SK._grid(qs[:, 0] if name in (PBACK, PFRONT) else qs[:, 2], qs[:, 1])[:, None]
                        albedo = np.where(buried[stop][:, None], 0.40, np.where(seam[stop][:, None], bead_light, paint * grid if wall_kind == "painted" else paint)) * np.ones(3)
                        glow = None
                    if name == PFRONT:                                                # the bed in section, seen through the glass: its grains stand in the water
                        qs = qs - np.array([0.0, 0.0, 2e-3])
                        albedo = np.where(buried[stop][:, None], 0.55, albedo)
                    finish(idx[stop], qs, nn[stop], albedo, kind[stop], glow)
                more = ~stop
                if more.any():
                    j = idx[more]
                    if park:
                        first = (self.kind_of[pix[j]] < 0) & (kind[more] >= 0)
                        self.kind_of[pix[j[first]]] = kind[more][first]
                    inner = np.where(wet[more], N, 1.0)
                    n1, n2 = np.where(leaving[more], inner, 1.0), np.where(leaving[more], 1.0, inner)
                    new_d[j] = SK._bend(dd[more], np.where(leaving[more][:, None], -n_out[more], n_out[more]), n1, n2,
                                        never=(name == PFRONT) & ~leaving[more], always=wall_kind == "mirror")
                    cross[j] += 1
                    go[j] = True

            sel = what == PSURF
            if sel.any():
                idx = np.flatnonzero(sel)
                if park:
                    first = self.kind_of[pix[idx]] < 0
                    self.kind_of[pix[idx[first]]] = SK.SURFACE
                    for k, v in (("pix", pix[idx]), ("wgt", wgt[idx]), ("p", p[idx]), ("d", d[idx]), ("wet", wet_path[idx]), ("cross", cross[idx])):
                        parked[k].append(v)
                else:
                    q, dd = p[idx], d[idx]
                    up = dd[:, 1] > 0
                    sx, sz = self.rip.slope(q[:, 0], q[:, 2], t)
                    nn = np.stack([-sx, np.ones(len(q)), -sz], 1)
                    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
                    back, through, share = _split(dd, np.where(up[:, None], -nn, nn), np.where(up, N, 1.0), np.where(up, 1.0, N))
                    both = (share > 0.03) & (share < 0.97) & ~split[idx]
                    mirror = share >= 0.5
                    new_d[idx] = np.where(mirror[:, None], back, through)
                    # a thrown-back ray must leave on the side it came from, however the surface leans
                    wrong = mirror & (np.sign(new_d[idx][:, 1]) == np.sign(dd[:, 1]))
                    new_d[idx[wrong], 1] *= -1
                    w0 = wgt[idx].copy()
                    wgt[idx] = np.where(both, w0 * np.where(mirror, share, 1 - share), w0)
                    go[idx] = True
                    split[idx] = True
                    if both.any():
                        b = idx[both]
                        od = np.where(mirror[both][:, None], through[both], back[both])
                        more_o.append(p[b] + od * 1e-5); more_d.append(od); more_i.append(b)
                        more_w.append(w0[both] * np.where(mirror[both], 1 - share[both], share[both]))

            keep = np.flatnonzero(go)
            o2, d2 = (p + new_d * 1e-5)[keep], new_d[keep]
            pix2, wgt2, wet2, cross2, split2 = pix[keep], wgt[keep], wet_path[keep], cross[keep], split[keep]
            if more_o:
                b = np.concatenate(more_i)
                o2, d2 = np.concatenate([o2, *more_o]), np.concatenate([d2, *more_d])
                pix2, wgt2 = np.concatenate([pix2, pix[b]]), np.concatenate([wgt2, *more_w])
                wet2, cross2, split2 = np.concatenate([wet2, wet_path[b]]), np.concatenate([cross2, cross[b]]), np.concatenate([split2, np.ones(len(b), bool)])
            o, d = o2, np.where(np.abs(d2) < 1e-9, 1e-9, d2)
            pix, wgt, wet_path, cross, split = pix2, wgt2, wet2, cross2, split2
        width = {"pix": 0, "wgt": 0, "cross": 0, "wet": 0}
        cat = lambda rec: {k: (np.concatenate(v) if v else np.zeros((0,) if k in width else (0, 3), int if k == "pix" else float)) for k, v in rec.items()}     # noqa: E731
        return cat(out), cat(parked)

    # ---------------------------------------------------------------- a frame
    def _net(self, lamp, t, flip):
        """The lamp's net at time t as a table over the tank (x, depth under the water, z), read between its entries for the standing rays."""
        s = self.s
        nx, ny, nz = int(s.width / 0.0125) + 1, int(np.clip(round(s.water / 0.07) + 1, 4, 9)), int(s.depth / 0.0125) + 1
        x, y, z = np.linspace(-s.width / 2, s.width / 2, nx), np.linspace(0.0, s.water, ny), np.linspace(-s.depth, 0.0, nz)
        X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
        return (x, y, z), self.rip.caustic(lamp, X * flip[0], Y, Z * flip[2], t).astype(F32)

    @staticmethod
    def _read(table, p):
        (x, y, z), c = table
        out, f = 0.0, []
        for k, g in enumerate((x, y, z)):
            a = np.clip((p[:, k] - g[0]) / (g[1] - g[0]), 0, len(g) - 1.001)
            i = a.astype(int)
            f.append((i, (a - i).astype(F32)))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    wt = (f[0][1] if dx else 1 - f[0][1]) * (f[1][1] if dy else 1 - f[1][1]) * (f[2][1] if dz else 1 - f[2][1])
                    out = out + wt * c[f[0][0] + dx, f[1][0] + dy, f[2][0] + dz]
        return out

    def frame(self, t: float) -> np.ndarray:
        s = self.s
        acc = self.base.copy()
        nets = {i: self._net(self.lights[i][4], t, self.lights[i][5]) for i in self.shimmer}
        for i, pix, g, p in self.static:
            more = g * self._read(nets[i], p)[:, None]
            if self.once:
                acc[pix] += more
            else:
                np.add.at(acc, pix, more)
        P = self.parked
        if len(P["pix"]):
            T, _ = self._trace(P["p"] - P["d"] * 1e-4, P["d"], P["pix"], P["wgt"].copy(), P["wet"].copy(), P["cross"].copy(), t, False)
            c, _ = self._lit(T, t, nets)
            for k in range(3):                                                        # split rays: several ends to a pixel
                acc[:, k] += np.bincount(T["pix"], c[:, k], self.n).astype(F32)
        # the line at the front glass: the water climbs the glass by ``meniscus``; it rides the ripples, and it glints where a ripple tips it
        on = self.line
        fx, fy = self.front[:, 0], self.front[:, 1]
        if len(on):
            x = fx[on].astype(float)
            h = self.rip.height(x, 0.0, t)
            tip = self.rip.slope(x, np.zeros_like(x), t)[1] / max(s.ruffle, 1e-4)
            y = fy[on] - h
            line = (y > -0.3 * s.meniscus) & (y < s.meniscus)
            band = (y >= s.meniscus) & (y < s.meniscus + s.stain)
            glint = np.clip(0.75 + 0.35 * tip, 0.35, 1.7)
            lamp = min(sum(l.power for l in s.lamps), 1.5)
            a = acc[on]
            a = np.where(line[:, None], a * 0.25 + np.array([0.70, 0.76, 0.73]) * (glint * lamp)[:, None], np.where(band[:, None], a * 0.88 + np.array([0.06, 0.066, 0.063]) * lamp, a))
            acc[on] = a
        faint = self.mark > 0
        acc[faint] = acc[faint] * 0.90 + np.array([0.05, 0.055, 0.052], F32)
        img = (1 - np.exp(-1.25 * np.maximum(acc, 0))) ** (1 / 2.2)
        img = img.reshape(self.size[1], self.ss[1], self.size[0], self.ss[0], 3).mean((1, 3))
        return (img * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- pictures and films

def tracers(which: str, size, ss, tv: str = "both") -> list[Tracer]:
    shells, panes = tanks()[which]
    return [Tracer(shells[sc], panes[sc], size, ss) for sc in TS.SCREENS if tv in ("both", sc.split("-")[0])]


def out_dir() -> Path:
    from aquarium.tools.common import workspace
    d = workspace() / "renders" / "tank_shell"
    d.mkdir(parents=True, exist_ok=True)
    return d


def still(a):
    import time
    from PIL import Image
    began = time.time()
    tr = tracers(a.which, a.size, a.ss)
    print(f"set up in {time.time() - began:.1f} s")
    for t in a.t:
        began = time.time()
        img = np.concatenate([x.frame(t) for x in tr], 1)
        print(f"both TVs' frame in {time.time() - began:.1f} s")
        path = (a.out or out_dir()) / f"motion_{a.which}_{t:05.2f}.jpg"
        Image.fromarray(img).save(path, quality=92)
        print(path)
    for sc, x in zip(TS.SCREENS, tr):
        print(sc, "  ".join(f"{k} {100 * v:.1f}%" for k, v in x.share.items() if v > 0.0005))


def crops(which: str) -> list[tuple]:
    """(title, TV 0 or 1, the crop as shares of the picture x0 y0 x1 y1): the telling parts, as the film's close frames show them."""
    if which == "terrarium":
        return [("the pool from above", 0, (0.18, 0.52, 0.68, 0.80)), ("where the drops fall", 1, (0.30, 0.52, 0.80, 0.80)),
                ("the line at the glass", 0, (0.55, 0.60, 0.95, 0.82))]
    return [("the mirror under the surface, the far end", 0, (0.00, 0.10, 0.36, 0.30)), ("the line at the glass, under the spots", 1, (0.60, 0.10, 0.96, 0.30)),
            ("the lamp's net on the sand", 1, (0.20, 0.62, 0.70, 0.90))]


def sheet(a):
    """Twelve panels, four across, as the film's sheet is laid out: both TVs whole at two moments a second apart; three close crops; and one crop
    at five moments a thirtieth of a second apart (what the film cannot be stopped to show), then both whole again four seconds on."""
    from PIL import Image
    tr = tracers(a.which, a.size, a.ss)
    W, H = a.size
    cr = crops(a.which)
    times = sorted({a.t0, a.t0 + 1.0, a.t0 + 4.0, *(a.t0 + k / 30 for k in range(5))})
    F = {t: [x.frame(t) for x in tr] for t in times}

    def cut(t, tv, box):
        x0, y0, x1, y1 = box
        im = Image.fromarray(F[t][tv][int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)])
        k = min(W / im.width, H / im.height)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        bg = Image.new("RGB", (W, H), (0, 0, 0))
        bg.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
        return np.asarray(bg)

    whole = lambda t, tv: F[t][tv]                                                    # noqa: E731
    panels = [(f"left TV, {a.t0:.2f} s", whole(a.t0, 0)), (f"right TV, {a.t0:.2f} s", whole(a.t0, 1)),
              (f"left TV, {a.t0 + 1:.2f} s", whole(a.t0 + 1.0, 0)), (f"right TV, {a.t0 + 1:.2f} s", whole(a.t0 + 1.0, 1))]
    panels += [(f"{title}, {a.t0:.2f} s", cut(a.t0, tv, box)) for title, tv, box in cr]
    title, tv, box = cr[0] if a.which == "tank" else cr[1]
    panels += [(f"{title}: +{k}/30 s", cut(a.t0 + k / 30, tv, box)) for k in range(1, 4)]
    panels += [(f"left TV, {a.t0 + 4:.2f} s", whole(a.t0 + 4.0, 0)), (f"right TV, {a.t0 + 4:.2f} s", whole(a.t0 + 4.0, 1))]
    ims = [SK._label(img, text) for text, img in panels[:12]]
    path = (a.out or out_dir()) / f"motion_{a.which}_sheet.jpg"
    SK.sheet([ims[i:i + 4] for i in range(0, 12, 4)], path)
    print(path)


def film(a):
    """Both TVs side by side; or one TV (--tv south | north: half the memory), and `join` puts the two films side by side."""
    import time
    tr = tracers(a.which, a.size, a.ss, a.tv)
    W, H = a.size
    W = W * len(tr) // 2
    path = (a.out or out_dir()) / (f"motion_{a.which}.mp4" if a.tv == "both" else f"motion_{a.which}_{a.tv}.mp4")
    began = time.time()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{2 * W}x{H}", "-r", str(a.fps), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-threads", "1", str(path)], stdin=subprocess.PIPE)
    n = int(round(a.seconds * a.fps))
    for k in range(n):
        ff.stdin.write(np.concatenate([x.frame(a.t0 + k / a.fps) for x in tr], 1).tobytes())
        if k % 30 == 0:
            print(f"frame {k} of {n}, {time.time() - began:.0f} s", flush=True)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print(path)


def join(a):
    d = a.out or out_dir()
    path = d / f"motion_{a.which}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(d / f"motion_{a.which}_south.mp4"), "-i", str(d / f"motion_{a.which}_north.mp4"),
                    "-filter_complex", "hstack=inputs=2", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "1", str(path)], check=True)
    print(path)


def filmsheet(a):
    """A round's sheet cut from the finished film: six whole frames (both TVs) across its length, then each close crop at four frames in a row,
    and how much each crop's pixels change from one frame to the next (0..255, mean): the motion a still cannot show."""
    from PIL import Image
    d = a.out or out_dir()
    W, H = a.size
    n = int(round(a.seconds * a.fps))
    whole = [int(round(k * (n - 1) / 5)) for k in range(6)]
    boxes = [(title, slice(int(y0 * H), int(y1 * H)), slice(tv * W + int(x0 * W), tv * W + int(x1 * W))) for title, tv, (x0, y0, x1, y1) in crops(a.which)]
    kept, cuts = {}, [[] for _ in boxes]
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(d / f"motion_{a.which}.mp4"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"], stdout=subprocess.PIPE)
    for k in range(n):                                                                # a frame at a time: the whole film at once is 1.4 GB
        buf = ff.stdout.read(H * 2 * W * 3)
        if len(buf) < H * 2 * W * 3:
            n = k
            break
        f = np.frombuffer(buf, np.uint8).reshape(H, 2 * W, 3)
        if k in whole:
            kept[k] = f.copy()
        for c, (_, ys, xs) in zip(cuts, boxes):
            c.append(f[ys, xs].copy())
    ff.stdout.close()
    ff.wait()
    rows = []
    half = lambda im: np.asarray(Image.fromarray(im).resize((W, H // 2), Image.LANCZOS))          # noqa: E731
    order = sorted(kept)
    for i in range(0, len(order), 2):
        rows.append([SK._label(half(kept[k]), f"both TVs, {k / a.fps:.2f} s") for k in order[i:i + 2]])
    k0 = n // 3
    for (title, _, _), c in zip(boxes, cuts):
        cut = np.stack(c).astype(np.int16)
        change = float(np.abs(np.diff(cut, axis=0)).mean())
        ims = []
        for j in range(4):
            im = Image.fromarray(cut[k0 + j].astype(np.uint8))
            im = im.resize((W // 2, int(im.height * (W // 2) / im.width)), Image.LANCZOS)
            bg = Image.new("RGB", (W // 2, H // 2), (0, 0, 0))
            bg.paste(im, (0, (H // 2 - im.height) // 2))
            ims.append(SK._label(np.asarray(bg), f"{title}: frame {k0 + j}" if j else f"{title} (a frame changes it by {change:.2f})"))
        print(f"{title}: a frame changes its pixels by {change:.2f} of 255 on average")
        rows.append(ims)
    # rows of unequal panels: paste each row at its own width
    gap = 6
    width = max(sum(im.width + gap for im in r) + gap for r in rows)
    out = Image.new("RGB", (width, sum(r[0].height + gap for r in rows) + gap), (16, 16, 16))
    y = gap
    for r in rows:
        x = gap
        for im in r:
            out.paste(im, (x, y))
            x += im.width + gap
        y += r[0].height + gap
    path = d / f"motion_{a.which}_sheet.jpg"
    out.save(path, quality=90)
    print(path)


def beside(a):
    """The film's sheet over ours in one picture, the same width: what a round of looking reads."""
    from PIL import Image
    from aquarium.tools.common import workspace
    ref = workspace() / "assets" / "tank-shell" / "references"
    ours = Image.open((a.out or out_dir()) / f"motion_{a.which}_sheet.jpg")
    rows = [Image.open(ref / ("enclosures.jpg" if a.which == "terrarium" else "film.jpg")), ours]
    w = min(2560, max(im.width for im in rows))
    rows = [im.resize((w, int(im.height * w / im.width)), Image.LANCZOS) for im in rows]
    out = Image.new("RGB", (w, sum(im.height for im in rows) + 8), (0, 0, 0))
    y = 0
    for im in rows:
        out.paste(im, (0, y))
        y += im.height + 8
    path = (a.out or out_dir()) / f"motion_{a.which}_beside{a.tag}.jpg"
    out.save(path, quality=88)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("still", "sheet", "film", "join", "filmsheet", "beside"))
    ap.add_argument("--tv", default="both", choices=("both", "south", "north"), help="film: one TV only")
    ap.add_argument("--tag", default="", help="beside: a word for the round, in the picture's name")
    ap.add_argument("--which", default="tank", choices=tuple(tanks()))
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--ss", default="2", help="rays across each pixel and down it: 2, or 1x2 (half the work: every edge of a tank seen square on is level or upright)")
    ap.add_argument("--t", type=float, nargs="*", default=[1.0], help="still: the moments")
    ap.add_argument("--t0", type=float, default=2.0, help="sheet, film: the first moment")
    ap.add_argument("--seconds", type=float, default=15.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    a.size = tuple(int(x) for x in a.size.split("x"))
    a.ss = int(a.ss) if a.ss.isdigit() else tuple(int(x) for x in a.ss.split("x"))
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
    {"still": still, "sheet": sheet, "film": film, "join": join, "filmsheet": filmsheet, "beside": beside}[a.what](a)


if __name__ == "__main__":
    main()

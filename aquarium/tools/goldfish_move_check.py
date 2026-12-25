"""Does the ryukin move in Unreal as it does in the world? aquarium/unreal/Shaders/goldfish_move.hlsl (inside fins_move.hlsl, as the material has it) is run here
as its own text (shader_run) on every point of the mesh, from the WIRE: the record and the thirty extra numbers as the plug-in gets them, bytes and all. Beside it,
the same movement written out in numpy (`posed`, below) from the world's own numbers before they were packed (goldfish_body.now, the mouth). The worst distance
between the two over a stroke, in millimetres on the hero, is the answer. The side fins are fins_move.hlsl's shared rowing, checked by scene_fish.py's own check;
here they are left out. No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_move_check [--seed 1] [--at 30] [--seconds 4] [--level 0]

The previous frame: every input of the movement in the material is a pair of this frame's and the last frame's numbers (aq_scene's g.extra, g.record), so the
engine works out where each point was from the same text; nothing in it reads a clock.
"""
from __future__ import annotations

import argparse

import numpy as np

from aquarium.service import panes
from aquarium.service import protocol as P
from aquarium.service.world import goldfish as GW
from aquarium.service.world import goldfish_body as GB
from aquarium.tools import goldfish_fish as GF
from aquarium.tools import scene_glb as G

PARTS = {0: "body (stalk, mouth)", 2: "top fin", 3: "small pair under the tail", 4: "the two fans", 6: "belly fins"}


def _through(a, b, c, d, f):
    p1, p2, p3 = .5 * (c - a), .5 * (2 * a - 5 * b + 4 * c - d), .5 * (3 * (b - c) + d - a)
    return b + f * (p1 + f * (p2 + f * p3)), p1 + f * (2 * p2 + f * 3 * p3)


def posed(P0, part, ux, vc_r, q, body_x):
    """goldfish_move.hlsl in numpy: P0 (n, 3) the straight fish, body lengths (x right, y up, z tailward from the pivot); part, ux: UV1's y and x; vc_r: the colour's R.
    q: mouth, swing, trail, open, sail, wave, cloth (23,). The rest of the fish (fins_move) leaves these points where this puts them: the goldfish's spine does not bend."""
    stalk_at, stalk, fan, half = GF.STALK, 1.0 - GF.STALK, GF.TAIL_LEN, float(GF.FAN)
    root_y, up = 0.0, float(GF.TAIL_UP)
    out_k, flare = GB.HANG_OUT, GB.FLARE_OUT
    mouth, swing, trail, open_, sail, wave = (float(q[k]) for k in ("mouth", "swing", "trail", "open", "sail", "wave"))
    cloth = np.asarray(q["cloth"], float)
    al, be = swing + .6 * trail, .4 * trail
    beat = 2 * np.pi * wave

    def turned(a):
        return al * np.clip(a / stalk, 0, 1) + be * np.maximum(a - stalk, 0) / fan

    def arc(t, g, k):
        h = .5 * k
        qq = np.where(np.abs(h) > 1e-3, np.sin(h) / np.where(np.abs(h) > 1e-3, h, 1), 1 - h * h / 6)
        return t * qq * np.sin(g + h), t * qq * np.cos(g + h)

    def along(a):
        t, u = np.minimum(a, stalk), np.maximum(a - stalk, 0)
        x1, z1 = arc(t, 0 * t, al * t / stalk)
        x2, z2 = arc(u, al + 0 * u, be * u / fan)
        return np.where(a <= 0, 0, x1 + x2), np.where(a <= 0, a, z1 + z2)

    p = P0.copy()
    at = P0[:, 2] + body_x
    # the fans
    f = (part > 3.5) & (part < 4.5)
    if f.any():
        x, y, z = P0[f].T
        sd = np.where(x > 0, 1.0, -1.0)
        st, ct = np.sin(up), np.cos(up)
        dy, dz = y - root_y, at[f] - stalk_at
        zr, yr = dy * st + dz * ct - stalk, dy * ct - dz * st
        r = np.hypot(zr, yr)
        xr = np.clip(np.arctan2(yr, zr) / half, -1, 1)
        low = .5 * (1 - xr)
        skin = x - sd * r * (.06 + .88 * low ** 1.2)
        th = xr * open_ * half
        a, u, k_ = r * np.cos(th), r * np.sin(th), .35 + .65 * open_
        hang = .06 + out_k * low ** 1.2
        wide = (r * hang + a * flare * low) * k_
        out = r / fan
        wide = wide + .020 * out * out * np.sin(beat - 3.2 * xr + sd) * sd + out * (.040 * (1 - 2.4 * xr * xr) + .013 * np.sin(8 * xr + 1.3 * sd))
        t_ = np.clip(2 - 2 * xr, 0, 3.9999)
        c1 = t_.astype(int)
        c0, c2, c3 = np.maximum(c1 - 1, 0), c1 + 1, np.minimum(c1 + 2, 4)
        h0 = np.where(sd > 0, 10, 0)
        e0 = h0 + 5
        s_ = cloth[:20]
        ha, _ = _through(s_[h0 + c0], s_[h0 + c1], s_[h0 + c2], s_[h0 + c3], t_ - c1)
        en, _ = _through(s_[e0 + c0], s_[e0 + c1], s_[e0 + c2], s_[e0 + c3], t_ - c1)
        q2 = out * out
        soft = (8 * ha - en) * q2 + (2 * en - 8 * ha) * q2 * out
        short = r / np.sqrt(r * r + soft * soft + 1e-6)
        a = a * short
        u = u * short + sd * .469 * soft
        wide = wide * short + sd * .883 * soft
        lx, lz = along(stalk + a)
        g = turned(stalk + a)
        w = sd * wide + skin
        x_, z_ = lx + np.cos(g) * w, lz - np.sin(g) * w
        p[f] = np.stack([x_, root_y + z_ * st + u * ct, stalk_at - body_x + z_ * ct - u * st], 1)
    # the stalk
    s = (part < .5) & (at > stalk_at)
    if s.any():
        a = at[s] - stalk_at
        g = turned(a)
        lx, lz = along(a)
        p[s] = np.stack([lx + np.cos(g) * P0[s, 0], P0[s, 1], stalk_at - body_x + lz - np.sin(g) * P0[s, 0]], 1)
    # the top fin
    t = (part > 1.5) & (part < 2.5)
    if t.any():
        h = np.clip(ux[t], 0, 1)
        a = np.clip((at[t] - .5) / .5, 0, 1)
        top = cloth[20:23]
        d = top[0] * (1 - a) * (1 - 2 * a) + top[1] * 4 * a * (1 - a) + top[2] * a * (2 * a - 1) + .018 * np.sin(beat - 4.5 * a) * (.3 + a)
        p[t, 0] += d * h ** 1.7
        p[t, 1] -= 1.6 * d * d * h * h
    # the small pair under the tail
    m = (part > 2.5) & (part < 3.5)
    if m.any():
        h = np.clip(ux[m], 0, 1)
        p[m, 0] += .10 * h * np.sin(.35 * al * h) * 2 + .012 * h * h * np.sin(beat - 1.4)
    # the belly fins
    b = part > 5.5
    if b.any():
        h = np.clip(ux[b], 0, 1)
        sd = np.where(P0[b, 0] > 0, 1.0, -1.0)
        p[b, 0] += h * h * (.030 * np.sin(beat * .5 + 1.2 * sd) + .05 * np.sin(sail))
        p[b, 2] += .020 * h * h * np.sin(beat * .5 + 2 + sd)
    # the mouth
    o = (part < .5) & (at < .10) & ~((part < .5) & (at > stalk_at))
    if o.any():
        shut = 1 - np.clip(mouth, 0, 1)
        dy = P0[o, 1] + .045
        qq = np.sqrt(P0[o, 0] ** 2 / .0082 + dy * dy / .0040)
        near = 1 - np.clip((qq - .80) / 1.10, 0, 1) ** 2 * (3 - 2 * np.clip((qq - .80) / 1.10, 0, 1))
        near = np.where(vc_r[o] > .5, 1.0, near)
        p[o, 1] = -.045 + dy * (1 - .84 * shut * near)
        p[o, 0] *= 1 - .10 * shut * near
        p[o, 2] += .030 * shut * near
    return p


def stroke(seed: int, at: float, seconds: float):
    """The fish that turns most in that stretch: for each tick, its wire record and the world's own numbers."""
    w = GW.World(None, seed, panes.as_views(panes.panes(**G.eye(G.scene_file("goldfish")))))
    while w.t < at:
        w.step()
    ticks = []
    for _ in range(int(seconds / w.dt)):
        w.step()
        raw = bytes(w.message(1, w.t, 1))
        h = P.unpack_header(raw[:P.HEADER_BYTES])
        recs = np.concatenate([rec for _, _, rec in P.unpack_state(h, raw[P.HEADER_BYTES:P.HEADER_BYTES + h.size])[1]])
        tail = GB.now(w.b)
        ticks.append((recs.copy(), {k: v.copy() for k, v in tail.items()}, w.mouth.copy()))
    swing = np.array([t[1]["swing"] for t in ticks])
    return ticks, int(np.argmax(swing.max(0) - swing.min(0))), w


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--at", type=float, default=30)
    ap.add_argument("--seconds", type=float, default=4)
    ap.add_argument("--level", type=int, default=0)
    ap.add_argument("--every", type=int, default=4)
    a = ap.parse_args()
    ticks, i, w = stroke(a.seed, a.at, a.seconds)
    look = int(w.cast.variant[i])
    fish, mv = GF.fish(look), GF.Mover()
    m = fish.level[a.level]
    part, ux, vc = m["uv1"][:, 1], m["uv1"][:, 0], m["colours"][:, 0]
    keep = np.abs(m["uv2"][:, 1]) < .5                                        # not on a side fin
    body_x = float(fish.numbers["Body"][0])
    L = GF.L * 1000
    worst, by_part, frames = 0.0, {}, 0
    for n, (recs, tail, mouth) in enumerate(ticks):
        if n % a.every:
            continue
        r = recs[i]
        x = np.asarray(r["x"], float) / 127
        wire = {"mouth": x[2], "swing": x[3] * GW.SWING, "trail": x[4] * GW.TRAIL, "open": x[5], "sail": x[6] * GW.SAIL, "wave": r["phase"] / 65536,
                "cloth": x[7:30] * GW.CLOTH, "pect": r["pect"] / 65536, "pamp": r["pamp"] / 255, "k": np.asarray(r["k"], float) / 127, "x": x[:2]}
        own = {"mouth": mouth[i], "swing": tail["swing"][i], "trail": tail["trail"][i], "open": tail["open"][i], "sail": tail["sail"][i], "wave": tail["wave"][i] % 1.0,
               "cloth": tail["cloth"][i]}
        got, _ = mv.points(fish, 1.0, wire, a.level)
        want = posed(m["points"], part, ux, vc, own, body_x)
        d = np.linalg.norm(got - want, axis=1) * L
        frames += 1
        for k in PARTS:
            q = keep & (np.abs(part - k) < .5)
            if q.any():
                by_part[k] = max(by_part.get(k, 0.0), float(d[q].max()))
        worst = max(worst, float(d[keep].max()))
    swing = np.array([t[1]["swing"][i] for t in ticks])
    print(f"fish {i} (paint {look}), {a.seconds:.0f} s from {a.at:.0f} s of seed {a.seed}: its swing {swing.min():+.2f} .. {swing.max():+.2f} rad; {frames} frames, "
          f"{int(keep.sum())} points of level {a.level}")
    for k, v in by_part.items():
        print(f"  {PARTS[k]:28s} worst {v:6.3f} mm")
    print(f"the shader from the wire beside the world's own numbers: worst {worst:.3f} mm on a {GF.L * 100:.1f} cm fish -> {'ok' if worst < 1.0 else 'NOT ok'}")


if __name__ == "__main__":
    main()

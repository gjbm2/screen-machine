"""Is the log fire the same fire at every physics rate?  (Owner, 22 Dec: "fire ... burning too low now (both this one
and bonfire). there is adequate fuel ... the issue is calibration / physics config. engineer a proper eval and
resolve".)  The look was approved at 240 physics steps a second; a card that cannot afford that runs the scene at
fewer (_fit_hz, the live cap, down to 60), and at 60 the flames over the logs were half of 240's.  This says, off
screen, whether the fire at a lower rate is the fire at 240.

Layer 1, open loop, the fuel frozen (--layer 1, 2-5 min a fireplace on the laptop's card beside the live fire).  The fire is burnt at 240 to fuel-minute 30
(--fuel-min), then the fuel stops (burn_speed 0, no new logs, the pile held still): the wood, its heat and the bed no
longer change, so the gas at each rate is fed the same.  (What was under way at the freeze, a spent piece crumbling
on the frame clock, runs out first: until a second of frames gives the fuel gas of the second before.)  Windows of 3 s settling and 20 s of samples (one every 4
frames) run one after another, each at a rate forced through _fit_hz (the live cap; the physics_hz knob is left at
240): 240 first and last (the noise floor), and between them --rates (240, 180, 120, 60 a frame, and 60h: held to
every second frame, a render covering 2/60 s, as the renderer does to a scene that runs late).  Each window restarts
the scene clock at the freeze, so the sources' flicker is the same in every window.  Against the mean of the two 240
windows:
  fcx, fcy     the gas heat and the soot glow the wood sees (fC.x, fC.y, weighted by its bark, live patches)  8 %
  qnear        heat released within 1 cm of the wood (sum q where 0 <= geo.y < 5)                              10 %
  flame        the share of the picture bright above the logs (long_burn's rule)                                15 %
  over_gas     the flames over the logs as the governor reads them (lit gas top less the pile's top)            15 %
  luma         the picture's mean brightness                                                                     8 %
each widened to twice the 240-240 spread when the flicker is bigger than that (marked "noisy").  Known answer: the
fuel gas the sources give (sum geo) must be the same at the same scene time in every window, or the fuel was not
frozen and nothing else here means anything.

Layer 2, closed loop (--layer 2, about a minute a fireplace, rate and seed).  long_burn's own fire, samplers and
windows: one fuel-hour at 60x (--hours, --speed), --settle 20 --window 10 fuel-minutes, at each of --l2-rates (60h:
held, as the renderer holds a scene) forced against 240, once for each of --l2-seeds (three: one hour-long run is not
the same fire as the next, a log falls one way or the other).  Each rate's mean over its seeds against 240's:
  fuel let out (settled mean) within 20 %; the median of the flames over the logs within 20 % and 2 cm; flame share
  within 25 %; the flames' level (gas %) within 10 points; flames stand in as many runs as at 240, one fewer
  allowed; the governor (its settled mean, and the level it learnt, gov_ref) within 15 %.  Each widened, where 240's
  own seeds spread wider, to twice the sd of a difference of two such means (marked *).

Known answers, before the eval is trusted:
  --layer golden --ref OLD.py   --src at 240 is bit-identical to OLD.py at 240 (in one process, from one snapshot,
                                the fuel frozen: the scene is not bit-reproducible run to run, float atomics in the
                                fuel's sums; the re-trace by the count, not by the card's timings), the gas and the
                                picture apart (a picture that differs is taken again, up to three times)
  --layer 1 --src <unfixed>     fails at 60 (the eval sees the fault)
  --layer 1 --rates 240,240 --seed 2   passes (the tolerances sit above the flicker)
  --layer 2 --l2-rates 240      240 against 240 (other seeds) passes: the tolerances sit above the closed loop's spread
  --layer plan                  the step count on the CPU (log_fire.step_plan; no card): steady, jittery (200 ns),
                                vsync-read (0.25 ms) and 2 % fast clocks, held renders, a short one (plan())
  --layer steps                 the same through the scene's own host code, counted at its launches: with jitter
                                4 at 240 and 1 at 60 every frame; with a clock 2 % fast, one more now and then, the
                                steps over the run the clock's time x the rate

  python -m stream_service.tools.fire.rate_check [--layer 1,2,golden,steps,plan] [--src COPY.py] [--ref OLD.py]
        [--styles hearth,bonfire,victorian] [--rates 240,180,120,60,60h] [--l2-rates 60,60h] [--l2-seeds 1,2,3]
        [--seed 1] [--json out.json]
--src (or LF_SRC) runs a copy of log_fire.py; CUDA_VISIBLE_DEVICES picks the card.  Exit 0 when all asked passes.
"""
import argparse, copy, hashlib, importlib.util, json, os, statistics, sys, time

import numpy as np

from stream_service.tools.fire import long_burn

L1_TOL = {"fcx": 0.08, "fcy": 0.08, "qnear": 0.10, "flame": 0.15, "over_gas": 0.15, "luma": 0.08}
L1_INFO = ("qtot", "fcz", "over_pic", "Tmean")
L2_STYLES = "hearth,bonfire,victorian"


def load(path, name="lf_rate_check"):
    """The scene's module: a copy at `path`, else LF_SRC, else the repo's own."""
    path = path or os.environ.get("LF_SRC")
    if not path:
        from stream_service.plugins.sources import log_fire
        return log_fire
    sp = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(sp); sys.modules[name] = m; sp.loader.exec_module(m)
    return m


class StubPile:
    """The pile (another process) held still: its logs where they are."""
    def __init__(self, P): self._P = P.copy(); self.awake = False
    def poses(self): return self._P.copy()
    def __getattr__(self, n): return lambda *x, **k: None


def hold_pile(s):
    poses = s.pile.poses()
    try:
        s.pile.close()
    except Exception:
        pass
    s.pile = StubPile(poses)
    return poses


def pile_top(s):
    """The logs' top, by bulk (long_burn's and the governor's rule)."""
    G = s.tgt
    on = [j for j in range(s.nslot) if s.lx_h[j, 1] > 0 and G[j, 7] > 0]
    bk = [float(G[j, 7]) ** 2 * float(G[j, 6]) for j in on]
    return sum(b * (float(G[j, 1] + 0.5 * G[j, 6] * G[j, 4]) + float(G[j, 7])) for b, j in zip(bk, on)) / max(sum(bk), 1e-9)


def kernels(m, fp):
    mod = m.raw_module(m._src_for(*m._build_of(fp)), m._CC_OPTS)
    k = {n: mod.get_function(n) for n in m._KERNELS}
    if fp["kind"]:
        k["lf_gbuf"] = mod.get_function("lf_gbuf_fp"); k["lf_gbuf_r"] = mod.get_function("lf_gbuf_fp_r")
    return k


def window_spec(lab):
    """'60h' -> (60.0, True): the rate, and whether the render is held to every second frame."""
    held = lab.endswith("h")
    return float(lab[:-1] if held else lab), held


# ------------------------------------------------------------------ layer 1
def layer1(lf, ctx, style, seed, rates, fuel_min=30.0, settle_s=3.0, secs=20.0, every=4):
    cp = ctx.cp
    t0 = time.monotonic()
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate({"style": style, "seed": seed, "burn_speed": 60.0}))
    o = ctx.new_frame(); Hh, W = o.shape[0], o.shape[1]
    view_h, floor_at = float(s.fp["view_h"]), float(s.fp["floor_at"])
    lum_w = cp.asarray([0.2126, 0.7152, 0.0722], cp.float32)
    NL, GH, GW = lf.NL, lf.GH, lf.GW
    box_h = float(s.box[1])
    clock = [0.0]

    def frame(dt):
        s.render(clock[0], dt, o); clock[0] += dt

    s._fit_hz = lambda hz, held, dt, *k: 240.0                    # (the approved look, to the freeze)
    n = 0
    while s.fuel_t < fuel_min * 60.0 and n < 100000:
        frame(1.0 / 60.0); n += 1
    ctx.stream.synchronize()
    if s.fs_ev is not None:
        s.fs_ev.synchronize()
    pre = {"frames": n, "fuel_min": s.fuel_t / 60.0, "gov": float(s.gov or 1.0),
           "gov_ref": None if s.gov_ref is None else float(s.gov_ref)}
    # freeze: no fuel clock, no new logs, the pile held still
    hold_pile(s)
    spar = s.step_params
    s.step_params = lambda dt: dict(spar(dt), burn_speed=0.0)
    s._put_log = lambda *x, **k: None
    t_freeze = s.t
    # ... and still: what was under way at the freeze (a spent piece crumbling into the bed, on the frame clock; a
    # re-trace) runs out at 240 first, until a second of frames gives the same fuel gas as the second before it
    prev, still = None, 0
    while still < 30:
        s.t = t_freeze; g = []
        for _ in range(60):
            frame(1.0 / 60.0); g.append(s.geo[..., 0].astype(cp.float64).sum())
        g = cp.asnumpy(cp.stack(g)).tolist(); still += 1
        if g == prev:
            break
        prev = g
    pre["still_after_s"] = still
    ptop = pile_top(s)
    pile_row = min(max(int(round((1.0 - (ptop + floor_at) / view_h) * Hh)), 0), Hh)

    def sample():
        g, q = s.geo, s.q
        near = (g[..., 1] >= 0) & (g[..., 1] < 5)
        fb = s.fB[:, 0]; m = (fb > 0.1).astype(cp.float32) * fb; mw = max(float(m.sum()), 1e-9)
        rgb = o[..., :3]
        per_row = (rgb.max(axis=2) > 200).sum(axis=1)
        st = s.s[0].reshape(NL, GH, GW, 4)
        lit = cp.nonzero(((st[..., 2] > 0.55) & (st[..., 3] > 0.03)).sum(axis=(0, 2)) >= 3)[0]
        ftop = (1.0 - (float(lit[0]) + 0.5) / GH) * box_h if lit.size else 0.0
        has = cp.nonzero(per_row > max(4, W // 200))[0]
        top_row = int(has[0]) if has.size else Hh
        top = max((1.0 - top_row / Hh) * view_h - floor_at, 0.0)
        return {"qnear": float(cp.where(near, q[..., 0], 0).sum()), "qtot": float(q[..., 0].sum()),
                "fcx": float((m * s.fC[:, 0]).sum()) / mw, "fcy": float((m * s.fC[:, 1]).sum()) / mw,
                "fcz": float((m * s.fC[:, 2]).sum()) / mw,
                "flame": float(per_row[:pile_row].sum()) / (Hh * W),
                "luma": float((rgb * lum_w).sum(axis=2).mean()) / 255.0,
                "over_gas": max(ftop - ptop, 0.0), "over_pic": max(top - ptop, 0.0),
                "Tmean": float(st[..., 2].mean())}

    labels = ["240"] + list(rates) + ["240"]
    wins = []
    for wi, lab in enumerate(labels):
        R, held = window_spec(lab)
        s._fit_hz = lambda hz, h_, dt, *k, R=R: R
        s.t = t_freeze
        dt = (2.0 if held else 1.0) / 60.0
        ev = max(1, every // 2) if held else every               # (as many samples a second either way)
        tw = time.monotonic()
        for _ in range(int(round(settle_s / dt))):
            frame(dt)
        rows, gk, gv = [], [], []
        for k in range(int(round(secs / dt))):
            gk.append(int(round((s.t - t_freeze) * 60.0)))          # (the scene time the sources are drawn at)
            frame(dt)
            gv.append(s.geo[..., 0].astype(cp.float64).sum())    # (read at the end: no wait a frame)
            if k % ev == ev - 1:
                rows.append(sample())
        geo = dict(zip(gk, cp.asnumpy(cp.stack(gv)).tolist()))
        mean = {kk: statistics.fmean(r[kk] for r in rows) for kk in rows[0]}
        wins.append({"label": lab, "ref": wi in (0, len(labels) - 1), "mean": mean, "geo": geo,
                     "nref": float(s.nref), "secs": time.monotonic() - tw})
    s.close()
    # the known answer: the same fuel gas at the same scene time in every window
    g0 = wins[0]["geo"]; geo_bad = []
    for w in wins[1:]:
        common = [k for k in w["geo"] if k in g0]
        diff = [k for k in common if w["geo"][k] != g0[k]]
        if not common or diff:
            geo_bad.append(f"{w['label']}: {len(diff)}/{len(common)} frames differ")
    ref = [w for w in wins if w["ref"]]
    base = {k: statistics.fmean(w["mean"][k] for w in ref) for k in ref[0]["mean"]}
    spread = {k: abs(ref[0]["mean"][k] - ref[1]["mean"][k]) / max(abs(base[k]), 1e-12) for k in base}
    tol = {k: max(t, 2.0 * spread[k]) for k, t in L1_TOL.items()}
    tests = []
    for w in wins:
        if w["ref"]:
            continue
        ratio = {k: w["mean"][k] / max(abs(base[k]), 1e-12) for k in base}
        bad = [k for k in L1_TOL if abs(ratio[k] - 1.0) > tol[k]]
        raw = [k for k in L1_TOL if abs(ratio[k] - 1.0) > L1_TOL[k]]       # (against the tolerances as set)
        tests.append({"label": w["label"], "ratio": ratio, "bad": bad, "raw_bad": raw, "nref": w["nref"]})
    ok = not geo_bad and all(not t["bad"] for t in tests)
    return {"style": style, "seed": seed, "pre": pre, "windows": [{k: v for k, v in w.items() if k != "geo"} for w in wins],
            "base": base, "spread": spread, "tol": tol, "tests": tests, "geo_ok": not geo_bad, "geo_bad": geo_bad,
            "ok": ok, "secs": time.monotonic() - t0}


def report1(r):
    print(f"\n{r['style']} (seed {r['seed']}): frozen at fuel-minute {r['pre']['fuel_min']:.1f} after {r['pre']['frames']} "
          f"frames at 240 (still after {r['pre']['still_after_s']} s); gov {r['pre']['gov']:.2f}, gov_ref {r['pre']['gov_ref']}")
    keys = list(L1_TOL) + list(L1_INFO)
    print("   absolute, each window:")
    print(f"   {'':>6s} " + " ".join(f"{k:>9s}" for k in keys) + "   nref    s")
    for w in r["windows"]:
        m = w["mean"]
        print(f"   {w['label']:>6s} " + " ".join(f"{m[k]:9.4g}" for k in keys) + f"   {w['nref']:4.2f} {w['secs']:4.0f}")
    print("   against the mean of the two 240 windows:")
    print(f"   {'':>6s} " + " ".join(f"{k:>9s}" for k in keys))
    print(f"   {'240-240':>6s} " + " ".join(f"{100 * r['spread'][k]:8.1f}%" for k in keys) + "   (the spread: noise floor)")
    print(f"   {'tol':>6s} " + " ".join((f"{100 * r['tol'][k]:7.1f}%{'*' if r['tol'][k] > L1_TOL[k] + 1e-12 else ' '}"
                                         if k in L1_TOL else f"{'(info)':>9s}") for k in keys) + "   (* noisy: 2x the spread)")
    for t in r["tests"]:
        print(f"   {t['label']:>6s} " + " ".join(f"{t['ratio'][k]:8.3f}{'!' if k in t['bad'] else ' '}" for k in keys)
              + f"   {'PASS' if not t['bad'] else 'FAIL ' + ','.join(t['bad'])}"
              + (f" (on the tolerances as set: FAIL {','.join(t['raw_bad'])})" if t["raw_bad"] != t["bad"] else ""))
    print(f"   {'PASS' if r['geo_ok'] else 'FAIL'}  known answer: the sources' fuel gas the same at the same scene time "
          f"in every window" + ("" if r["geo_ok"] else ": " + "; ".join(r["geo_bad"])))
    print(f"   {'PASS' if r['ok'] else 'FAIL'}  layer 1, {r['style']} ({r['secs']:.0f} s)")


# ------------------------------------------------------------------ layer 2
class _Mod:
    """The scene's module with its LogFire swapped (for long_burn.burn, which makes its own)."""
    def __init__(self, lf, cls): self._lf, self.LogFire = lf, cls
    def __getattr__(self, n): return getattr(self._lf, n)


def forced(lf, R, rec, inst, held=False):
    class Forced(lf.LogFire):
        def _fit_hz(self, hz, held_, dt, *k):
            return float(R)

        def render(self, t_local, dt, out):
            if held:                                     # (the renderer's hold: every second frame, covering two)
                self._rc_acc = getattr(self, "_rc_acc", 0.0) + dt
                self._rc_k = getattr(self, "_rc_k", 0) + 1
                if self._rc_k % 2:
                    return                               # (the last picture again)
                dt, self._rc_acc = self._rc_acc, 0.0
            super().render(t_local, dt, out)
            self._rc_n = getattr(self, "_rc_n", 0) + 1
            if self._rc_n == 1:
                inst.append(self)
            if self._rc_n % 60 == 0:
                rec.append((self.fuel_t / 60.0, float(self.gov or 1.0), None if self.gov_ref is None else float(self.gov_ref)))
    return Forced


L2_TOL = {"gas": 0.20, "over_med": 0.20, "flame": 0.25, "gov": 0.15, "gov_ref": 0.15}
L2_ABS = {"over_med": 0.02, "flames": 0.10}               # (and: within 2 cm; gas % within 10 points)


def layer2(lf, ctx, style, seeds, rates, hours=1.0, speed=60.0, settle=20.0, window=10.0):
    """Each rate run once a seed (`seeds`, three or more); 240 the reference.  The fire's own course is not the same
    run to run (a log falls one way or the other; the Victorian has died down in one hour-long run and not in the
    next, 22 Dec), so one run a rate cannot tell a rate's fault from that: each rate's mean over its seeds is set
    against 240's, within the tolerance as set or, where 240's own seeds are further apart than that allows for,
    within twice what that spread gives a difference of two such means (sd x sqrt(2/k)), marked "noisy"."""
    out = {}
    for lab in ["240"] + [x if x != "240" else "240 again" for x in rates]:
        R, held = window_spec(lab.split()[0])
        runs = []
        for sd in seeds:
            sd_ = sd + (100 if lab == "240 again" else 0)    # (240 again: other seeds)
            rec, inst = [], []
            t0 = time.monotonic()
            print(f"\n---- {style} at {lab} steps a second (forced through _fit_hz{', held' if held else ''}), seed {sd_}", flush=True)
            run = long_burn.burn(_Mod(lf, forced(lf, R, rec, inst, held)), ctx, style, hours, speed, {}, seed=sd_,
                                 window=window, settle=settle)
            ok, ws, res = long_burn.report(run, window, settle)
            g = [x[1] for x in rec if x[0] >= settle]
            gr = inst[0].gov_ref if inst else None
            runs.append({"seed": sd_, "long_burn_ok": ok, "checks": {n: p for n, p, f in res},
                         "gas": statistics.fmean(w["gas"] for w in ws) if ws else 0.0,
                         "over_med": statistics.median(w["over"] for w in ws) if ws else 0.0,
                         "flame": statistics.fmean(w["flame"] for w in ws) if ws else 0.0,
                         "flames": statistics.fmean(w["flames"] for w in ws) if ws else 0.0,
                         "luma": statistics.fmean(w["luma"] for w in ws) if ws else 0.0,
                         "stand": min((w["stand"] for w in ws), default=0.0),
                         "gov": statistics.fmean(g) if g else 1.0, "gov_ref": None if gr is None else float(gr),
                         "secs": time.monotonic() - t0})
        mean = {k: statistics.fmean(r[k] for r in runs if r[k] is not None) if any(r[k] is not None for r in runs) else None
                for k in ("gas", "over_med", "flame", "flames", "luma", "gov", "gov_ref")}
        out[lab] = {"rate": R, "held": held, "runs": runs, "mean": mean,
                    "stands": sum(1 for r in runs if r["checks"].get("flames stand", False)),
                    "secs": sum(r["secs"] for r in runs)}
    ref = out["240"]; k = len(seeds)
    rel = lambda a, b: (a - b) / max(abs(b), 1e-12)
    sdv = lambda key: statistics.stdev([r[key] for r in ref["runs"] if r[key] is not None]) if k > 1 else 0.0
    tol = {}
    for key, t in L2_TOL.items():
        m = ref["mean"][key]
        tol[key] = max(t, 2.0 * sdv(key) * (2.0 / k) ** 0.5 / max(abs(m or 0.0), 1e-12))
    tol_abs = {key: max(t, 2.0 * sdv(key) * (2.0 / k) ** 0.5) for key, t in L2_ABS.items()}
    comps = []
    for lab, r in out.items():
        if lab == "240":
            continue
        a, b = r["mean"], ref["mean"]
        nz = lambda key: "*" if tol[key] > L2_TOL[key] + 1e-12 else ""
        c = [("fuel let out", abs(rel(a["gas"], b["gas"])) <= tol["gas"],
              f"{a['gas']:.0f} vs {b['gas']:.0f} ({100 * rel(a['gas'], b['gas']):+.0f} %, {100 * tol['gas']:.0f} %{nz('gas')})"),
             ("flames over the logs, median", abs(rel(a["over_med"], b["over_med"])) <= tol["over_med"]
              and abs(a["over_med"] - b["over_med"]) <= tol_abs["over_med"],
              f"{a['over_med']:.3f} vs {b['over_med']:.3f} m ({100 * rel(a['over_med'], b['over_med']):+.0f} %, "
              f"{100 * (a['over_med'] - b['over_med']):+.1f} cm; {100 * tol['over_med']:.0f} %{nz('over_med')} and {100 * tol_abs['over_med']:.1f} cm)"),
             ("flame share", abs(rel(a["flame"], b["flame"])) <= tol["flame"],
              f"{100 * a['flame']:.2f} vs {100 * b['flame']:.2f} % ({100 * rel(a['flame'], b['flame']):+.0f} %, {100 * tol['flame']:.0f} %{nz('flame')})"),
             ("gas %", abs(a["flames"] - b["flames"]) <= tol_abs["flames"],
              f"{100 * a['flames']:.0f} vs {100 * b['flames']:.0f} ({100 * (a['flames'] - b['flames']):+.0f} points, {100 * tol_abs['flames']:.0f})"),
             ("flames stand", r["stands"] >= ref["stands"] - (1 if k >= 3 else 0),
              f"in {r['stands']} of {k} runs at {lab}, {ref['stands']} of {k} at 240 (one fewer allowed)"),
             ("governor", abs(rel(a["gov"], b["gov"])) <= tol["gov"],
              f"{a['gov']:.2f} vs {b['gov']:.2f} ({100 * rel(a['gov'], b['gov']):+.0f} %, {100 * tol['gov']:.0f} %{nz('gov')})"),
             ("governor's level (gov_ref)", a["gov_ref"] is not None and b["gov_ref"] is not None
              and abs(rel(a["gov_ref"], b["gov_ref"])) <= tol["gov_ref"],
              f"{a['gov_ref'] or 0:.3f} vs {b['gov_ref'] or 0:.3f} m" + (f" ({100 * rel(a['gov_ref'], b['gov_ref']):+.0f} %, {100 * tol['gov_ref']:.0f} %{nz('gov_ref')})"
                                                                         if a["gov_ref"] and b["gov_ref"] else ""))]
        comps.append({"rate": lab, "checks": [{"name": n, "ok": p, "found": f} for n, p, f in c], "ok": all(p for _, p, _ in c)})
    ok = all(c["ok"] for c in comps)
    return {"style": style, "seeds": list(seeds), "runs": out, "comps": comps, "tol": tol, "tol_abs": tol_abs, "ok": ok}


def report2(r):
    print(f"\n{r['style']} (seeds {','.join(map(str, r['seeds']))}), closed loop; each rate's runs, then their mean:")
    print("        rate  seed  fuel let out  over median m  flame %  gas %   luma   stand %   gov  gov_ref  long_burn   s")
    for k, x in r["runs"].items():
        for u in x["runs"]:
            print(f"   {k:>9s}  {u['seed']:4d}  {u['gas']:11.0f}  {u['over_med']:13.3f}  {100 * u['flame']:7.2f}  {100 * u['flames']:5.0f}  "
                  f"{u['luma']:.4f}  {100 * u['stand']:7.0f}  {u['gov']:4.2f}  {u['gov_ref'] or 0:7.3f}  {'pass' if u['long_burn_ok'] else 'FAIL':>9s} {u['secs']:4.0f}")
        m = x["mean"]
        print(f"   {k:>9s}  mean  {m['gas']:11.0f}  {m['over_med']:13.3f}  {100 * m['flame']:7.2f}  {100 * m['flames']:5.0f}  "
              f"{m['luma']:.4f}  {x['stands']:3d}/{len(x['runs'])}  {m['gov']:4.2f}  {m['gov_ref'] or 0:7.3f}")
    print("   tolerances (* widened by 240's own spread): " + ", ".join(f"{k} {100 * v:.0f} %" for k, v in r["tol"].items())
          + ", " + ", ".join(f"{k} {v:.3f}" for k, v in r["tol_abs"].items()))
    for c in r["comps"]:
        print(f"   at {c['rate']} against 240:")
        for ch in c["checks"]:
            print(f"     {'PASS' if ch['ok'] else 'FAIL'}  {ch['name']}: {ch['found']}")
    print(f"   {'PASS' if r['ok'] else 'FAIL'}  layer 2, {r['style']}")


# ------------------------------------------------------------------ known answers
def golden(lf, ref, ctx, style, pre=1800, frames=16):
    """--src at 240 against `ref` at 240, from one snapshot in this process: the gas (s[0], va, q) and the picture,
    hashed after every frame.  The reference against itself again first: the test is deterministic."""
    cp = ctx.cp
    t0 = time.monotonic()
    s = ref.LogFire(); s.setup(ctx, ref.LogFire.validate({"style": style, "seed": 1, "burn_speed": 60.0}))
    o = ctx.new_frame()
    for n in range(pre):
        s.render(n / 60.0, 1.0 / 60.0, o)
    ctx.stream.synchronize()
    if s.fs_ev is not None:
        s.fs_ev.synchronize()
    poses = hold_pile(s)
    skip = {"ctx", "k", "fs_ev", "pile", "rt_ev", "fr_ev"}

    def grab(v):
        if isinstance(v, (np.ndarray, cp.ndarray)):
            return v.copy()
        if isinstance(v, list) and v and all(isinstance(x, (np.ndarray, cp.ndarray)) for x in v):
            return [x.copy() for x in v]
        return copy.deepcopy(v, {id(ctx): ctx})

    def put(kk, v):
        cur = s.__dict__.get(kk)
        if isinstance(v, (np.ndarray, cp.ndarray)) and type(cur) is type(v) and cur.shape == v.shape and cur.dtype == v.dtype:
            cur[...] = v; return
        if isinstance(v, list) and v and isinstance(v[0], (np.ndarray, cp.ndarray)) and isinstance(cur, list) and len(cur) == len(v):
            for c, x in zip(cur, v):
                c[...] = x
            return
        s.__dict__[kk] = grab(v)

    snap = {kk: grab(v) for kk, v in s.__dict__.items() if kk not in skip}
    o0 = o.copy()

    def three():
      res = {}
      for lab, m in (("ref", ref), ("ref again", ref), ("src", lf)):
        for kk in [kk for kk in s.__dict__ if kk not in snap and kk not in skip]:
            del s.__dict__[kk]                           # (what a pass made that the snapshot has not: step_owe)
        for kk, v in snap.items():
            put(kk, v)
        s.fs_ev = None; s.pile = StubPile(poses); s.__class__ = m.LogFire; s.k = kernels(m, s.fp)
        s._fit_hz = lambda hz, held, dt, *k: 240.0
        s.rt_timed = False                               # (the re-trace by the count, not by this card's timings now)
        spar = m.LogFire.step_params.__get__(s)          # (the fuel frozen: its bins sum with float atomics)
        s.step_params = lambda dt, spar=spar: dict(spar(dt), burn_speed=0.0)
        s._put_log = lambda *x, **k: None
        o[...] = o0
        hs = []
        for n in range(frames):
            s.render((pre + n) / 60.0, 1.0 / 60.0, o)
            ctx.stream.synchronize()
            h = hashlib.sha256()
            for x in (s.s[0], s.va, s.q):
                h.update(cp.asnumpy(x).tobytes())
            hs.append((h.hexdigest()[:16], hashlib.sha256(cp.asnumpy(o).tobytes()).hexdigest()[:16]))
        res[lab] = hs
      return res

    # The gas and the picture apart.  The gas (s[0], va, q) is the solver's alone and has always been the same to the
    # bit, run to run.  The picture has once differed from itself on a busy card (the reference against itself 13/16,
    # 22 Dec; 16/16 again on a re-run): so a picture that differs is taken again, up to `tries` in all, and passes
    # on the first try where the reference agrees with itself and --src with it.
    print(f"\n{style}: golden at 240, {frames} frames after {pre}")
    gas_ok = pic_ok = False; tries = 3; rows = []
    for k in range(tries):
        res = three()
        same = lambda a, b, i: sum(x[i] == y[i] for x, y in zip(res[a], res[b]))
        g_det, g_m = same("ref", "ref again", 0), same("ref", "src", 0)
        p_det, p_m = same("ref", "ref again", 1), same("ref", "src", 1)
        rows.append({"gas_det": g_det, "gas_match": g_m, "pic_det": p_det, "pic_match": p_m})
        print(f"   try {k + 1}: gas (hash after the last {res['ref'][-1][0]}): the reference against itself {g_det}/{frames}, "
              f"--src against it {g_m}/{frames}; picture ({res['ref'][-1][1]}): {p_det}/{frames}, {p_m}/{frames}")
        if k == 0:
            gas_ok = g_det == frames and g_m == frames
        pic_ok = p_det == frames and p_m == frames
        if pic_ok or not gas_ok:
            break
    s.close()
    print(f"   {'PASS' if gas_ok else 'FAIL'}  gas: --src at 240 the reference to the bit")
    print(f"   {'PASS' if pic_ok else 'FAIL'}  picture: --src at 240 the reference to the bit"
          + (f" (on try {len(rows)})" if pic_ok and len(rows) > 1 else "") + f"  ({time.monotonic() - t0:.0f} s)")
    return {"style": style, "gas_ok": gas_ok, "pic_ok": pic_ok, "tries": rows, "ok": gas_ok and pic_ok, "gas": res["src"][-1][0]}


def plan(lf, frames=20000, seed=1):
    """The step count by itself, on the CPU (log_fire.step_plan): what the renderer's clock does to it.  Want, at 240
    and 60 steps a second:
      steady      1/60 s every frame: 4 (1) every frame, each step 1/hz, and at 240 the step the same to the bit as
                  the one the approved look was made with ((1/60)/4)
      jitter      1/60 s + N(0, 200 ns) a frame (independent): 4 (1) every frame
      vsync       frames on a steady 60 Hz, each read off a clock with N(0, 0.25 ms) of noise (so one frame long is the
                  next one short): 4 (1) every frame
      fast        a clock 2 % fast (1.02/60 a frame): 4 or 5 (1 or 2), and the steps over the run the run's time x hz
                  to the step (the gas keeps the clock's time: it is not held to 4)
      all         over every unheld run the gas time (steps x step + what is owed) is the clock's time to 1 us
      held        a render covering 2/60 s capped at one frame's steps: 4 at 240 covering it all (frac 1); 1 at 60,
                  1/50 s long, the wood slowed to 0.6 (the gas's share of the time)
      short       a render of 1/240 s at 60: one step of its own length, the owed time kept"""
    rng = np.random.default_rng(seed)
    out = []

    def run(hz, dts, cap=8):
        owe, ns, gas = 0.0, [], 0.0
        for d in dts:
            n, hs, owe, fr = lf.step_plan(owe, float(d), hz, cap)
            ns.append(n); gas += n * hs
        return ns, gas + owe

    vs = 1.0 / 60.0 * np.arange(frames + 1) + rng.normal(0.0, 0.25e-3, frames + 1)
    clocks = {"steady": np.full(frames, 1.0 / 60.0), "jitter": 1.0 / 60.0 + rng.normal(0.0, 200e-9, frames),
              "vsync": np.diff(vs), "fast": np.full(frames, 1.02 / 60.0)}
    for hz, want in ((240.0, 4), (60.0, 1)):
        for clk, dts in clocks.items():
            ns, gas = run(hz, dts)
            vals = {v: ns.count(v) for v in sorted(set(ns))}
            track = abs(gas - float(np.sum(dts))) < 1e-6
            if clk == "fast":
                ok = set(ns) <= {want, want + 1} and abs(sum(ns) - float(np.sum(dts)) * hz) <= 1.0
            else:
                ok = all(n == want for n in ns)
            out.append({"case": f"{hz:g} {clk}", "ok": ok and track,
                        "found": ", ".join(f"{v} in {c}" for v, c in vals.items()) + f" of {frames}; {sum(ns)} steps for "
                                 f"{float(np.sum(dts)) * hz:.2f} owed; gas time off the clock's by {1e6 * (gas - float(np.sum(dts))):.3f} us"})
    n, hs, owe, fr = lf.step_plan(0.0, 1.0 / 60.0, 240.0, 8)
    out.append({"case": "240 steady, the step to the bit", "ok": n == 4 and hs == (1.0 / 60.0) / 4 and owe == 0.0,
                "found": f"{n} of {hs!r} against {(1.0 / 60.0) / 4!r}, owed {owe!r}"})
    for hz, cap, wn, whs, wfr in ((240.0, 4, 4, 1.0 / 120.0, 1.0), (60.0, 1, 1, 1.0 / 50.0, 0.6)):
        n, hs, owe, fr = lf.step_plan(0.0, 2.0 / 60.0, hz, cap)
        out.append({"case": f"{hz:g} held", "ok": n == wn and abs(hs - whs) < 1e-12 and abs(fr - wfr) < 1e-9 and owe == 0.0,
                    "found": f"{n} of {hs:.6f} s, frac {fr:.3f}, owed {owe}"})
    n, hs, owe, fr = lf.step_plan(0.2 / 60.0, 1.0 / 240.0, 60.0, 8)
    out.append({"case": "60 short", "ok": n == 1 and hs == 1.0 / 240.0 and owe == 0.2 / 60.0 and fr == 1.0,
                "found": f"{n} of {hs:.6f} s, owed {owe:.6f}"})
    print("\nthe step count, on the CPU (step_plan):")
    for r in out:
        print(f"   {'PASS' if r['ok'] else 'FAIL'}  {r['case']}: {r['found']}")
    return {"style": "cpu", "cases": out, "ok": all(r["ok"] for r in out)}


def steps(lf, ctx, style="hearth", frames=240, seed=1):
    """Physics steps a frame against the renderer's clock: 1/60 s with jitter (sd 200 ns): 4 at 240 and 1 at 60 every
    frame; and a monotonic clock running 2 % fast: 4 or 5 (1 or 2), the steps over the run the clock's time x the
    rate to the step.  Counted at the scene's own gas launches (lf_vel), with its own host code."""
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate({"style": style, "seed": seed, "burn_speed": 60.0}))
    o = ctx.new_frame()
    n = [0]
    kv = s.k["lf_vel"]

    def counted(*a, **k):
        n[0] += 1
        return kv(*a, **k)

    s.k["lf_vel"] = counted
    rng = np.random.default_rng(seed)
    t, out = 0.0, []
    for _ in range(30):
        s.render(t, 1.0 / 60.0, o); t += 1.0 / 60.0
    for R, want in ((None, 4), (60.0, 1)):
        if R is None:
            s.__dict__.pop("_fit_hz", None)                    # (its own: 240 asked, nothing held)
        else:
            s._fit_hz = lambda hz, held, dt, *k, R=R: R
        for clk, dts in (("jitter", 1.0 / 60.0 + rng.normal(0.0, 200e-9, frames)), ("2 % fast", np.full(frames, 1.02 / 60.0))):
            got = []
            for dt in dts:
                n[0] = 0
                s.render(t, float(dt), o); t += float(dt)
                got.append(n[0])
            vals = {v: got.count(v) for v in sorted(set(got))}
            owed = float(np.sum(dts)) * (R or 240.0)
            if clk == "jitter":
                ok = all(g == want for g in got)
            else:                                              # (the gas keeps the fast clock's time: plan())
                ok = set(got) <= {want, want + 1} and abs(sum(got) - owed) <= 1.0
            out.append({"rate": R or 240.0, "clock": clk, "want": want, "got": vals, "ok": ok, "steps": sum(got), "owed": owed})
    s.close()
    print(f"\nphysics steps a frame against the renderer's clock ({style}):")
    for r in out:
        print(f"   {'PASS' if r['ok'] else 'FAIL'}  {r['rate']:g} a second, clock {r['clock']}: want "
              + (f"{r['want']} every frame" if r["clock"] == "jitter" else f"{r['want']} or {r['want'] + 1}, the clock's time to the step")
              + ", got " + ", ".join(f"{v} in {c}" for v, c in r["got"].items()) + f" of {frames} frames ({r['steps']} steps for {r['owed']:.2f} owed)")
    return {"style": style, "cases": out, "ok": all(r["ok"] for r in out)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--layer", default="1", help="1, 2, golden, steps, plan (the step count on the CPU), comma-separated")
    ap.add_argument("--src", default="", help="a copy of log_fire.py (else LF_SRC, else the repo's)")
    ap.add_argument("--ref", default="", help="golden: the file whose 240 the --src must equal bit for bit")
    ap.add_argument("--styles", default="", help=f"fireplaces (default: hearth for 1, golden and steps; {L2_STYLES} for 2)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rates", default="240,180,120,60,60h", help="layer 1's windows between the two 240s (60h: held)")
    ap.add_argument("--fuel-min", type=float, default=30.0, help="layer 1: fuel-minute of the freeze")
    ap.add_argument("--settle-s", type=float, default=3.0, help="layer 1: seconds of frames settling each window")
    ap.add_argument("--secs", type=float, default=20.0, help="layer 1: seconds of frames sampled each window")
    ap.add_argument("--l2-rates", default="60", help="layer 2: rates against 240 (60h: held to every second frame)")
    ap.add_argument("--l2-seeds", default="1,2,3", help="layer 2: a run of each rate for each (three or more)")
    ap.add_argument("--hours", type=float, default=1.0, help="layer 2: fuel-hours")
    ap.add_argument("--speed", type=float, default=60.0, help="layer 2: fuel speed-up")
    ap.add_argument("--settle", type=float, default=20.0, help="layer 2: fuel-minutes left out")
    ap.add_argument("--window", type=float, default=10.0, help="layer 2: fuel-minutes a window")
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    layers = [x.strip() for x in a.layer.split(",") if x.strip()]
    lf = load(a.src)
    print(f"log_fire: {getattr(lf, '__file__', '?')}", flush=True)
    out, all_ok = {}, True
    if "plan" in layers:                                 # (on the CPU: no card)
        r = plan(lf, seed=a.seed); all_ok &= r["ok"]
        print(f"\n== layer plan: {'PASS' if r['ok'] else 'FAIL'}\n", flush=True)
        out["plan"] = {"ok": r["ok"], "results": [r]}
        layers = [x for x in layers if x != "plan"]
    if not layers:
        if a.json:
            json.dump(out, open(a.json, "w"), indent=1, default=float)
        print("ALL PASS" if all_ok else "SOME FAIL")
        sys.exit(0 if all_ok else 1)
    from stream_service.gpu import RenderContext
    W, H = map(int, a.size.split("x"))
    ctx = RenderContext(0, W, H, 60, prealloc_buffers=0)
    with ctx.device, ctx.stream:
        for layer in layers:
            styles = a.styles.split(",") if a.styles else (L2_STYLES.split(",") if layer == "2" else ["hearth"])
            t0 = time.monotonic(); res = []
            for st in styles:
                if st not in lf.FIREPLACES:
                    raise SystemExit(f"no fireplace {st!r}: {', '.join(lf.FIREPLACES)}")
                if layer == "1":
                    r = layer1(lf, ctx, st, a.seed, [x for x in a.rates.split(",") if x], a.fuel_min, a.settle_s, a.secs)
                    report1(r)
                elif layer == "2":
                    r = layer2(lf, ctx, st, [int(x) for x in a.l2_seeds.split(",") if x], [x for x in a.l2_rates.split(",") if x],
                               a.hours, a.speed, a.settle, a.window)
                    report2(r)
                elif layer == "golden":
                    if not a.ref:
                        raise SystemExit("golden needs --ref")
                    r = golden(lf, load(a.ref, "lf_rate_check_ref"), ctx, st)
                elif layer == "steps":
                    r = steps(lf, ctx, st, seed=a.seed)
                else:
                    raise SystemExit(f"no layer {layer!r}")
                res.append(r); all_ok &= r["ok"]
            took = time.monotonic() - t0
            ok = all(r["ok"] for r in res)
            print(f"\n== layer {layer}: {'PASS' if ok else 'FAIL'} ({', '.join(r['style'] + (' pass' if r['ok'] else ' FAIL') for r in res)}; "
                  f"{took:.0f} s)\n", flush=True)
            out[layer] = {"ok": ok, "secs": took, "results": res}
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1, default=float)
    print("ALL PASS" if all_ok else "SOME FAIL")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()

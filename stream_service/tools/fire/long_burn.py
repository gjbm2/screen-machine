"""Does a fire stay the same size over hours?  (Owner, 21 Dec: "you need evals basically that check that over
several hours or so the fires remain stably sized. (not precisely even, but broadly similar over time)"; "reason
through how to run that logic without actually having to render for hours".)

How it is hours without hours.  What decides a fire's size over an evening is slow: wood charring, logs breaking and
falling to the bed, the bed burning, and the rule that puts a new log on.  All of that runs on the fuel's own clock,
which the scene's burn_speed scales.  What is fast is the gas: a flame answers a change in its fuel in well under a
second.  So at burn_speed 60 an hour of fuel is a minute of frames, and the flames at each moment are the flames
that fuel would have at real speed, as long as the fuel changes little in the second a flame takes to follow it: at
60x a second is one fuel-minute, against the half hour a log lasts.  The whole scene runs as it does live (its own
render(), so the pile, the hand, the breaks and the new-log rule are the real ones), at a small picture so drawing
costs little; the picture is what the fire's size is read from.

What the fast clock must not change, and did until 22 Dec (the scene keeps it so: log_fire's _tick_every and
_burn_speed).  The fuel's slow decisions were made every 32 frames, whatever the speed: at 1x every half second of
fuel, at 60x every 32 seconds, so the tending's "full fire" (the most of its first two minutes) and its half-minute
mean of the flames were a reading or two, and at 60x the fire was tended at another level than at 1x (hearth, seed 1:
the first log on at 23.5 fuel-minutes at 60x, 19.1 at 15x, 18.0 at 4x, 17.4 at 1x).  They are now made about every
half second of fuel at any speed.  The hand putting a log on, and a spent piece sinking into the bed, take seconds
of frames: at 60x that was minutes of fuel with the new log held over the fire; the fuel's clock now runs at 1x
while either is under way.  And what the tending reads of the flames moved with their spots, which wander in real
time (15 % in half a second): read at 60x over half a minute of fuel, that was half a second of them; it now reads
the sheets' gas let out evenly.  What is left, and cannot be helped: the fuel is heated by flames that follow it a
second late, which at 60x is a minute of fuel.  Measured against 1x (hearth, the first half hour, seed 1, 5-minute
windows), the wood's gas at 60x is within 2-7 % below.

That the speed-up does not change the answer is checked, not assumed, three ways.  --real-check 30,90,150 stops the
fast clock at those fuel-minutes: it reads the fire for five seconds of frames at speed, drops burn_speed to 1 for
--real-secs of frames (real time: the fuel barely moves), back to speed for five seconds more, and compares the flames
at speed (both sides, so the same fuel on average) with the last two thirds of those at real speed.  That checks what
the fuel does moment to moment, not what it does over the hours.  --against 1 does that: the same fire (the same
seed) burns again at that speed for --against-hours, and the two are compared over the same fuel time: when the logs
went on, and what is seen and the sheets' gas, window by window.  --check-speed runs the same fire at two speeds over
the same fuel time and compares what they found.

What is read, once a second of frames:
  top     the top of the flames, metres above the fire's floor at the fire's plane (the highest row with flame in it)
  over    how far that is above the logs' tops (their mean, by bulk: one log leaning high is not the pile's top):
          the flames a person sees standing over the fire.  A bed glowing on the floor under dark logs has none
          (it passed as flame while only `top` was read)
  flame   the share of the picture that is bright above the logs' top; glow, the share that is bright below it
          (the bed, glowing wood, flames among the logs)
  luma    the whole picture's mean brightness (0..1): what "the screen ends up almost black" is
  logs    logs on the fire, and their bulk (what is drawn of them: radius^2 x length) against the fire as laid
  wood    the unburnt wood in them against the fire as laid, and the flames' level, as the new-log rule has them
  bed     the bed's char and glow (the fuel model's own means over the hearth floor)
  fuel    the fuel gas the sources let out (their sum over the sheets), and the share of it that comes off the logs
          (the rest is the bed's own): where the flames start from
and every log that goes on, with the rule's own reason.  --stills DIR keeps the picture at the end of every window
and a sheet of them all, so a person can look.

What it says, over windows of --window fuel-minutes after the first --settle (the size is `over`):
  never out      no window's flames over the logs under 0.4 of the run's median, and that median at least 5 cm
  never a blaze  none over 1.8 of it
  no drift       the last third's mean within 30 % of the first third's
  flames stand   in every window, flames stand over the logs in at least 80 % of the samples
  never black    no window's picture under 0.4 of the run's median brightness
  not stuffed    logs' bulk never over 1.4 of the fire as laid (window mean)
  not starved    never under 0.2 of it
  not crowded    never more than two pieces over the number it was laid with (window mean)
and, on what a person sees minute by minute (owner, 22 Dec: "fire still dying down a bit over time..."; the windows
above passed a hearth whose flames sagged to two fifths of a full fire's before a log went on, because a ten-minute
mean over a floor of 0.4 of the median hides a sawtooth):
  no sag         the picture is read every few frames, averaged over each fuel-minute, and those over a rolling
                 --sag-window fuel-minutes (by default twenty seconds of frames: at 60x, twenty fuel-minutes).  Why
                 that long: at 60x a fuel-minute is one second of flames, where a person watching a real fire for a
                 minute sees a minute's mean, and the flames' own flicker moves the lit area's mean, with the fuel
                 held still (measured 22 Dec, cv of the means): over a second, hearth 20 %; over ten seconds, hearth
                 13 %, bonfire 23 %; over twenty, hearth 7 %, Victorian 8 %, bonfire 14 % (whose twenty-second means
                 still span 1.8 by themselves: its flame % is at the edge of what this can tell).  Twenty seconds
                 keeps the flicker under the thresholds and still sees a sag of the kind the owner saw, which lasts
                 a quarter of an hour or more (the fire as it was on 22 Dec fails it in every fireplace).  Over
                 the settled run, for each of what is seen, flame % (lit above the logs), luma (the whole picture)
                 and flames over the logs (m): no window under 0.65 of the run's median, and the brightest no more
                 than 1.8 x the dimmest.  Why those: a tended fire has a log put on as one burns through, before
                 the fire sags, and footage of one varies its flame area by about +-25-30 % over minutes
                 (1.3 / 0.7 = 1.86); a fall to 0.65 of its usual is a fire a person would get up and tend.

  python -m stream_service.tools.fire.long_burn [--styles hearth,victorian] [--hours 4] [--speed 60]
        [--preset '{"fire_size": 0.3}'] [--tune '{"F_COG": 0.1}'] [--real-check 30,90,150] [--check-speed]
        [--stills DIR] [--json out.json]
  LF_SRC=<a copy of log_fire.py> to run a copy; CUDA_VISIBLE_DEVICES picks the card.
"""
import argparse, importlib.util, json, os, statistics, sys, time

import numpy as np


def load():
    src = os.environ.get("LF_SRC")
    if not src:
        from stream_service.plugins.sources import log_fire
        return log_fire
    sp = importlib.util.spec_from_file_location("lf_long_burn", src)
    m = importlib.util.module_from_spec(sp); sys.modules["lf_long_burn"] = m; sp.loader.exec_module(m)
    return m


def burn(lf, ctx, style, hours, speed, preset, seed=1, quiet=False, stills=None, window=20.0, settle=30.0,
         real_at=(), real_secs=30.0):
    """One fire, `hours` of fuel at `speed`: the samples (one a second of frames), the logs that went on, and at each
    of `real_at` fuel-minutes the fire at speed against the same fire at real speed."""
    cp = ctx.cp
    params = dict(preset or {}); params.update(style=style, seed=seed, burn_speed=float(speed))
    s = lf.LogFire(); s.setup(ctx, lf.LogFire.validate(params)); o = ctx.new_frame()
    H, W = o.shape[0], o.shape[1]
    view_h, floor_at = float(s.fp["view_h"]), float(s.fp["floor_at"])     # metres seen at the fire; of them, below its floor
    lum_w = cp.asarray([0.2126, 0.7152, 0.0722], cp.float32)

    def logs_on():
        G = s.tgt
        on = [j for j in range(s.nslot) if s.lx_h[j, 1] > 0 and G[j, 7] > 0]
        bk = [float(G[j, 7]) ** 2 * float(G[j, 6]) for j in on]
        tops = [float(G[j, 1] + 0.5 * G[j, 6] * G[j, 4]) + float(G[j, 7]) for j in on]      # each log's top at its middle
        top = sum(b * t for b, t in zip(bk, tops)) / max(sum(bk), 1e-9) if on else 0.0
        return len(on), sum(bk), top

    laid_n, laid_bulk, _ = logs_on()
    adds = []; put = s._put_log

    def put_log(*a, **k):
        n, b, _t = logs_on()
        adds.append({"fuel_min": s.fuel_t / 60.0, "why": getattr(s, "why_add", ""), "logs": n, "bulk": b / laid_bulk})
        return put(*a, **k)

    s._put_log = put_log
    nf = [0]

    def frame():
        s.render(nf[0] / 60.0, 1.0 / 60.0, o); nf[0] += 1

    g2 = m2 = None
    fine = []; every = max(1, min(10, int(round(600.0 / max(speed, 1e-9)))))    # (several a fuel-minute: the sag check)

    def off_logs():
        """The share of the flames' fuel that comes off the logs (the rest is the bed's): the sources as they are
        against the sources with no bed."""
        nonlocal g2, m2
        try:
            if g2 is None:
                g2, m2 = cp.zeros_like(s.geo), cp.zeros_like(s.gsm)
            lf.launch_2d(s.k["lf_src"], lf.GW, lf.GH * lf.NL, (g2, m2, s.logs, s.fA, s.fB, s.fC, cp.zeros_like(s.bed), s.P))
            return float(g2[..., 0].sum()), float(s.geo[..., 0].sum())
        except Exception:                                            # (a scene whose sources are called otherwise)
            return 0.0, 0.0

    def glance():
        """What is seen, cheaply (the sag check's): the lit area above the logs, the brightness, the flames' height over
        them.  None while a log is being brought in: that takes seconds of frames, which at 60x are minutes of fuel,
        and a log in the hand (high over the fire, where the pile's top is read from) is not the fire sagging."""
        if any(getattr(s, "pending", ())):
            return None
        rgb = o[..., :3]
        per_row = (rgb.max(axis=2) > 200).sum(axis=1)
        has = cp.nonzero(per_row > max(4, W // 200))[0]
        top_row = int(has[0]) if has.size else H
        _n, _b, ptop = logs_on()
        pile_row = min(max(int(round((1.0 - (ptop + floor_at) / view_h) * H)), 0), H)
        top = max((1.0 - top_row / H) * view_h - floor_at, 0.0)
        return (s.fuel_t / 60.0, float(per_row[:pile_row].sum()) / (H * W),
                float((rgb * lum_w).sum(axis=2).mean()) / 255.0, max(top - ptop, 0.0))

    def sample():
        rgb = o[..., :3]
        bright = rgb.max(axis=2) > 200                              # flame, or the bed glowing
        per_row = bright.sum(axis=1)
        has = cp.nonzero(per_row > max(4, W // 200))[0]              # (a spark or two is not a flame)
        top_row = int(has[0]) if has.size else H
        n, b, ptop = logs_on()
        pile_row = min(max(int(round((1.0 - (ptop + floor_at) / view_h) * H)), 0), H)
        top = max((1.0 - top_row / H) * view_h - floor_at, 0.0)
        luma = float((rgb * lum_w).sum(axis=2).mean()) / 255.0
        S = getattr(s, "fsum_h", None)
        lg, ag = off_logs()
        q = getattr(s, "gq_pin", None)                               # (the sheets' gas as the tending reads it: even)
        return {"fuel_min": s.fuel_t / 60.0, "gas": ag, "loggas": lg, "sheets": float(q[0]) if q is not None else ag, "top": top, "over": max(top - ptop, 0.0),
                "flame": float(per_row[:pile_row].sum()) / (H * W), "glow": float(per_row[pile_row:].sum()) / (H * W),
                "luma": luma, "logs": n, "bulk": b / laid_bulk, "pile": ptop,
                "wood": float(s.wood_left), "flames": float(s.flame_level),
                "bed": float(S[s.nslot, 1]) if S is not None else 0.0,
                "bedglow": float(S[s.nslot, 3]) if S is not None else 0.0}

    def set_speed(v):
        s.update({"burn_speed": float(v)}); s.easer.current["burn_speed"] = float(v)      # (at once: no easing between)

    def read(secs, every=6):
        r = []
        for k in range(int(secs * 60)):
            frame()
            if k % every == every - 1:
                r.append(sample())
        return r

    MEAS = ("over", "top", "flame", "glow", "luma", "sheets")
    rows = []; kept = []; reals = []; real_at = sorted(real_at); t0 = time.monotonic()
    next_still = settle; next_row = 0.0
    while s.fuel_t < hours * 3600.0:
        frame()
        if nf[0] % every == every // 2:
            g = glance()
            if g is not None:
                fine.append(g)
        if s.fuel_t >= next_row:                                     # (a second of frames at speed: by the fuel's
            rows.append(sample())                                    # clock, which the scene slows at times)
            next_row = s.fuel_t + speed
            if stills and s.fuel_t / 60.0 >= next_still:
                kept.append((next_still, cp.asnumpy(o[..., :3]).copy())); next_still += window
        if real_at and s.fuel_t / 60.0 >= real_at[0]:
            at = real_at.pop(0)
            fast = read(5.0)                                         # five seconds of frames at speed ...
            set_speed(1.0)
            slow = read(real_secs)                                   # ... then the same fuel at real speed ...
            set_speed(speed)
            fast += read(5.0)                                        # ... and at speed again (the same fuel, on average)
            tail = slow[len(slow) // 3:]                              # (from a third on: the flames have settled)
            rec = {"at": at, "fast": {k: statistics.fmean(x[k] for x in fast) for k in MEAS},
                   "real": {k: statistics.fmean(x[k] for x in tail) for k in MEAS},
                   "course": [statistics.fmean(x["over"] for x in slow[i:i + 50]) for i in range(0, len(slow), 50)]}
            reals.append(rec); rows.extend(fast)
    took = time.monotonic() - t0
    frames = nf[0]
    s.close()
    if stills and kept:
        from PIL import Image, ImageDraw
        os.makedirs(stills, exist_ok=True)
        tw, th = 480, 270; cols = min(len(kept), 6); nr = (len(kept) + cols - 1) // cols
        sheet = Image.new("RGB", (tw * cols, th * nr))
        for k, (at, f) in enumerate(kept):
            im = Image.fromarray(f); im.save(os.path.join(stills, f"{style}_{int(at):04d}min.jpg"), quality=88)
            im = im.resize((tw, th)); ImageDraw.Draw(im).text((6, 4), f"{style} {int(at)} min", fill=(255, 255, 255))
            sheet.paste(im, ((k % cols) * tw, (k // cols) * th))
        sheet.save(os.path.join(stills, f"{style}_sheet.jpg"), quality=88)
    if not quiet:
        print(f"  ({frames} frames in {took:.0f} s: {hours * 3600 / max(took, 1e-9):.0f} x real time)", flush=True)
    return {"style": style, "speed": speed, "hours": hours, "laid_logs": laid_n, "rows": rows, "adds": adds, "reals": reals,
            "fine": fine}


def report_real(run, tol=0.30, gas_tol=0.10):
    """The fire at speed against the same fuel at real speed, at each checkpoint: (all within tol, the lines).  The
    sheets' gas (the fuel's, with no flicker in it) within gas_tol; what is seen within tol, which is loose because
    ten seconds of flames against twenty differ by 15 % with the fuel held still (the flicker: see the sag check)."""
    ok = True
    print(f"   at speed ({run['speed']:g}x) against real speed (1x), the same fuel:")
    print("     at min   sheets' gas          flames over logs m     top m          flame %         glow %          luma        over, each 5 s at 1x")
    for r in run["reals"]:
        f, q = r["fast"], r["real"]
        d = {k: (f[k] - q[k]) / max(abs(q[k]), 1e-9) for k in f}
        # a fire with no flames at either speed agrees; the size, the lit area and the brightness are what must
        bad = [k for k in ("over", "flame", "luma") if abs(d[k]) > tol and max(f[k], q[k]) > (0.02 if k == "over" else 0.0005)]
        bad += ["sheets"] if abs(d.get("sheets", 0.0)) > gas_tol else []
        ok &= not bad
        print(f"     {r['at']:5.0f}    {f.get('sheets', 0):6.0f} / {q.get('sheets', 0):6.0f} ({100 * d.get('sheets', 0):+4.0f} %)   "
              f"{f['over']:4.2f} / {q['over']:4.2f} ({100 * d['over']:+4.0f} %)   {f['top']:4.2f} / {q['top']:4.2f}   "
              f"{100 * f['flame']:5.2f} / {100 * q['flame']:5.2f} ({100 * d['flame']:+4.0f} %)   {100 * f['glow']:4.2f} / {100 * q['glow']:4.2f}   "
              f"{f['luma']:.4f} / {q['luma']:.4f} ({100 * d['luma']:+4.0f} %)   " + " ".join(f"{x:.2f}" for x in r["course"]))
    print(f"   {'PASS' if ok else 'FAIL'}  the fire at speed is the fire at real speed, moment to moment (the sheets' gas within "
          f"{100 * gas_tol:.0f} %; size, lit area, brightness within {100 * tol:.0f} %)")
    return ok


AGAINST_WIN, AGAINST_TOL, AGAINST_WTOL, AGAINST_ADD = 10.0, 0.15, 0.45, 4.0


def against(fast, ref, settle=5.0, win=AGAINST_WIN):
    """The same fire at two speeds over the same fuel time (ref: the slower, --against): (passed, lines).  What is
    seen (the fine readings: flame %, luma, flames over logs) and the sheets' gas, over `win`-minute windows from
    `settle` to the end of ref, and over all of it; and when the logs went on.  Passes when every measure's mean over
    the whole span is within AGAINST_TOL of ref's, no window is more than AGAINST_WTOL off, and the first log went
    on within AGAINST_ADD fuel-minutes of ref's.  (Why loose per window: once a log has gone on at a different
    minute the two fires are two fires, as two evenings are; their windows differ, their means should not.)"""
    end = ref["rows"][-1]["fuel_min"] if ref["rows"] else 0.0
    out, ok = [], True

    def series(run):
        m = {x[0]: x[1:] for x in minutes(run, settle) if x[0] < end}
        g = {}
        for r in run["rows"]:
            if settle <= r["fuel_min"] < end:
                g.setdefault(int(r["fuel_min"]), []).append(r["sheets"])
        return m, {k: statistics.fmean(v) for k, v in g.items()}

    (mf, gf), (mr, gr) = series(fast), series(ref)
    names = ("flame %", "luma", "over m", "sheets' gas")

    def val(m, g, mins, i):
        v = [m[k][i] for k in mins if k in m] if i < 3 else [g[k] for k in mins if k in g]
        return statistics.fmean(v) if v else None

    out.append(f"   {fast['speed']:g}x against {ref['speed']:g}x, the same fire over the same fuel ({settle:g} to {end:.0f} fuel-minutes):")
    out.append("     from min   " + "   ".join(f"{n:>22s}" for n in names))
    t = settle; worst = 0.0
    while t + win <= end + 1e-6:
        mins = range(int(t), int(t + win))
        cells = []
        for i in range(4):
            a, b = val(mf, gf, mins, i), val(mr, gr, mins, i)
            if a is None or b is None:
                cells.append(f"{'-':>22s}"); continue
            d = (a - b) / max(abs(b), 1e-9); worst = max(worst, abs(d))
            cells.append(f"{a:8.4g} / {b:8.4g} ({100 * d:+4.0f}%)")
        out.append(f"     {t:7.0f}    " + "   ".join(cells))
        t += win
    allm = range(int(settle), int(end))
    cells, span = [], []
    for i in range(4):
        a, b = val(mf, gf, allm, i), val(mr, gr, allm, i)
        d = (a - b) / max(abs(b), 1e-9) if a is not None and b is not None else 0.0
        span.append(abs(d)); cells.append(f"{(a or 0):8.4g} / {(b or 0):8.4g} ({100 * d:+4.0f}%)")
    out.append(f"     all        " + "   ".join(cells))
    fa = [a["fuel_min"] for a in fast["adds"] if a["fuel_min"] < end]; ra = [a["fuel_min"] for a in ref["adds"]]
    out.append(f"     logs on at {', '.join(f'{x:.1f}' for x in fa) or 'none'} against {', '.join(f'{x:.1f}' for x in ra) or 'none'} fuel-minutes")
    first = abs(fa[0] - ra[0]) <= AGAINST_ADD if fa and ra else (not fa and not ra)
    ok = max(span) <= AGAINST_TOL and worst <= AGAINST_WTOL and first
    out.append(f"   {'PASS' if ok else 'FAIL'}  the fire at {fast['speed']:g}x is the fire at {ref['speed']:g}x (means within "
               f"{100 * AGAINST_TOL:.0f} %: worst {100 * max(span):.0f} %; windows within {100 * AGAINST_WTOL:.0f} %: worst "
               f"{100 * worst:.0f} %; the first log within {AGAINST_ADD:g} min)")
    return ok, out


KEYS = ("top", "over", "flame", "glow", "luma", "logs", "bulk", "wood", "flames", "bed", "bedglow", "gas", "loggas")


def windows(run, window, settle):
    out = []; t = settle
    end = run["rows"][-1]["fuel_min"] if run["rows"] else 0.0
    while t + window <= end + 1e-6:
        r = [x for x in run["rows"] if t <= x["fuel_min"] < t + window]
        if r:
            w = {k: statistics.fmean(x[k] for x in r) for k in KEYS}
            w.update(at=t, over_min=min(x["over"] for x in r), over_max=max(x["over"] for x in r),
                     stand=sum(1 for x in r if x["over"] > 0.03) / len(r),
                     adds=sum(1 for a in run["adds"] if t <= a["fuel_min"] < t + window))
            out.append(w)
        t += window
    return out


def judge(ws, laid):
    """The checks, each (name, passed, what was found)."""
    if len(ws) < 3:
        return [("enough to judge", False, f"{len(ws)} windows")]
    ov = [w["over"] for w in ws]; med = statistics.median(ov); k = max(len(ws) // 3, 1)
    first, last = statistics.fmean(ov[:k]), statistics.fmean(ov[-k:])
    lo, hi = min(ws, key=lambda w: w["over"]), max(ws, key=lambda w: w["over"])
    stuffed, starved = max(ws, key=lambda w: w["bulk"]), min(ws, key=lambda w: w["bulk"])
    crowd = max(ws, key=lambda w: w["logs"]); st = min(ws, key=lambda w: w["stand"])
    lm = statistics.median(w["luma"] for w in ws); dark = min(ws, key=lambda w: w["luma"])
    return [
        ("never out", med >= 0.05 and lo["over"] >= 0.4 * med, f"lowest window {lo['over']:.2f} m over the logs at {lo['at']:.0f} min (median {med:.2f} m)"),
        ("never a blaze", hi["over"] <= 1.8 * med, f"highest window {hi['over']:.2f} m at {hi['at']:.0f} min"),
        ("no drift", abs(last - first) <= 0.3 * max(first, 1e-6), f"first third {first:.2f} m, last third {last:.2f} m"),
        ("flames stand", st["stand"] >= 0.8, f"least: flames over the logs in {100 * st['stand']:.0f} % of samples, at {st['at']:.0f} min"),
        ("never black", dark["luma"] >= 0.4 * lm, f"darkest window {dark['luma']:.4f} at {dark['at']:.0f} min (median {lm:.4f})"),
        ("not stuffed", stuffed["bulk"] <= 1.4, f"most logs' bulk {100 * stuffed['bulk']:.0f} % of the fire as laid, at {stuffed['at']:.0f} min"),
        ("not starved", starved["bulk"] >= 0.2, f"least {100 * starved['bulk']:.0f} %, at {starved['at']:.0f} min"),
        ("not crowded", crowd["logs"] <= laid + 2, f"most pieces {crowd['logs']:.1f} at {crowd['at']:.0f} min (laid with {laid})"),
    ]


SAG_FLOOR, SAG_SPAN = 0.65, 1.8


def minutes(run, settle):
    """The fine readings averaged over each whole fuel-minute after `settle`: [(minute, flame, luma, over)]."""
    b = {}
    for t, fl, lu, ov in run.get("fine", ()):
        if t >= settle:
            b.setdefault(int(t), []).append((fl, lu, ov))
    end = max(b) if b else 0
    return [(m, *(statistics.fmean(x[i] for x in b[m]) for i in range(3))) for m in sorted(b) if m < end]


def rolled(mins, w):
    """Each fuel-minute's readings over the `w` minutes from it: [(minute, flame, luma, over)]."""
    w = max(int(round(w)), 1)
    return [(mins[k][0], *(statistics.fmean(m[1 + i] for m in mins[k:k + w]) for i in range(3)))
            for k in range(len(mins) - w + 1)]


def judge_sag(mins, w=1):
    """The sag check over `w`-minute rolling means: (name, passed, what was found) per measure, and the minutes
    under the floor."""
    mins = rolled(mins, w)
    if len(mins) < 10:
        return [("no sag", False, f"{len(mins)} fuel-minutes")], []
    out, low = [], set()
    for i, (name, unit, f) in enumerate((("flame %", "%", 100.0), ("luma", "", 1.0), ("flames over logs", " m", 1.0))):
        v = [m[1 + i] for m in mins]; med = statistics.median(v)
        lo, hi = min(range(len(v)), key=v.__getitem__), max(range(len(v)), key=v.__getitem__)
        under = [mins[k][0] for k in range(len(v)) if v[k] < SAG_FLOOR * med]; low.update(under)
        span = v[hi] / max(v[lo], 1e-9)
        ok = med > 0 and v[lo] >= SAG_FLOOR * med and span <= SAG_SPAN
        q = sorted(v); p10, p90 = q[len(q) // 10], q[(9 * len(q)) // 10]
        out.append((f"no sag ({name}, {max(int(round(w)), 1)} min)", ok,
                    f"median {f * med:.3g}{unit}; lowest window {f * v[lo]:.3g}{unit} ({v[lo] / max(med, 1e-9):.2f} of it) at "
                    f"{mins[lo][0]} min, highest {f * v[hi]:.3g}{unit} at {mins[hi][0]} min, max/min {span:.2f}; "
                    f"10-90 % {p10 / max(med, 1e-9):.2f}-{p90 / max(med, 1e-9):.2f}; {len(under)} of {len(v)} windows under "
                    f"{SAG_FLOOR:g}"))
    return out, sorted(low)


def strip(mins, adds, settle):
    """Flame % by the fuel-minute against its median, a character a minute: ' .:-=+*#%@' for 0..1.8 x, '|' where a log went on."""
    if not mins:
        return ""
    med = statistics.median(m[1] for m in mins) or 1e-9; on = {int(a["fuel_min"]) for a in adds}
    ch = " .:-=+*#%@"
    return "".join("|" if m[0] in on else ch[min(int(m[1] / med / 1.8 * (len(ch) - 1) + 0.5), len(ch) - 1)] for m in mins)


def report(run, window, settle, sag_window=None):
    ws = windows(run, window, settle)
    sw = sag_window if sag_window else 20.0 * run["speed"] / 60.0          # (twenty seconds of frames)
    print(f"\n{run['style']}: {run['hours']:g} h of fuel at {run['speed']:g}x; laid with {run['laid_logs']} logs; "
          f"{len(run['adds'])} went on ({len(run['adds']) / max(run['hours'], 1e-9):.1f} an hour)")
    print("   from min  flames over logs m (min-max)  top m  flame %  glow %   luma   logs  bulk %  wood %  gas %  bed char/glow  on  fuel let out, off logs %")
    for w in ws:
        print(f"   {w['at']:7.0f}    {w['over']:5.2f} ({w['over_min']:4.2f}-{w['over_max']:4.2f})         {w['top']:5.2f}   {100 * w['flame']:5.2f}   "
              f"{100 * w['glow']:5.2f}  {w['luma']:6.4f}  {w['logs']:4.1f}   {100 * w['bulk']:5.0f}   {100 * w['wood']:5.0f}  {100 * w['flames']:5.0f}   "
              f"{w['bed']:5.2f}/{w['bedglow']:4.2f}   {w['adds']:3d}   {w['gas']:7.0f}  {100 * w['loggas'] / max(w['gas'], 1e-9):3.0f}")
    res = judge(ws, run["laid_logs"])
    mins = minutes(run, settle); sres, _low = judge_sag(mins, sw); res = res + sres; ok = all(r[1] for r in res)
    if mins:
        s = strip(rolled(mins, sw), run["adds"], settle)
        print(f"   flame % over {max(int(round(sw)), 1)} fuel-minutes from each minute, against its median"
              f" (' .:-=+*#%@' = 0 to 1.8 x; | a log on):")
        for k in range(0, len(s), 90):
            print(f"     {mins[0][0] + k:5d}  {s[k:k + 90]}")
    for name, passed, found in res:
        print(f"   {'PASS' if passed else 'FAIL'}  {name}: {found}")
    return ok, ws, res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--styles", default="all")
    ap.add_argument("--hours", type=float, default=4.0)
    ap.add_argument("--speed", type=float, default=60.0)
    ap.add_argument("--window", type=float, default=20.0, help="fuel-minutes")
    ap.add_argument("--settle", type=float, default=30.0, help="fuel-minutes left out at the start")
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--preset", default="{}")
    ap.add_argument("--check-speed", action="store_true", help="the same fire at --speed and at half of it, compared")
    ap.add_argument("--real-check", default="", help="fuel-minutes, e.g. 30,90,150: there, the fire at speed against 1x")
    ap.add_argument("--real-secs", type=float, default=30.0, help="seconds of frames at 1x at each --real-check")
    ap.add_argument("--against", type=float, default=0.0,
                    help="a slower speed (1: real time): the same fire burns again at it for --against-hours, compared")
    ap.add_argument("--against-hours", type=float, default=0.75)
    ap.add_argument("--stills", default="", help="a folder: the picture at the end of every window, and a sheet")
    ap.add_argument("--sag-window", type=float, default=0.0,
                    help="fuel-minutes the sag check averages over (default: twenty seconds of frames, 20 x speed / 60)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--tune", default="{}", help="the scene's own constants (its TUNE) for this run, as JSON: for trying one")
    ap.add_argument("--json", default="")
    ap.add_argument("--src", default="", help="copies of log_fire.py to run one after another, label=path,... (for LF_SRC)")
    a = ap.parse_args()
    if a.src:                                                        # each copy in turn, in this one process
        import subprocess
        codes = []
        for item in a.src.split(","):
            label, path = item.split("=", 1) if "=" in item else (os.path.basename(item), item)
            print(f"\n######## {label}: {path}", flush=True)
            argv = [x for i, x in enumerate(sys.argv) if x != "--src" and (i == 0 or sys.argv[i - 1] != "--src")]
            if a.stills:
                k = argv.index("--stills"); argv[k + 1] = os.path.join(a.stills, label)
            if a.json:
                k = argv.index("--json"); argv[k + 1] = a.json.replace(".json", f"_{label}.json")
            codes.append(subprocess.call([sys.executable, "-m", "stream_service.tools.fire.long_burn"] + argv[1:],
                                         env=dict(os.environ, LF_SRC=path)))
        sys.exit(max(codes))
    lf = load()
    for k, v in json.loads(a.tune).items():
        assert k in lf.TUNE, k
        lf.TUNE[k] = type(lf.TUNE[k])(v)
    from stream_service.gpu import RenderContext
    W, H = map(int, a.size.split("x"))
    ctx = RenderContext(0, W, H, 60, prealloc_buffers=0)
    styles = list(lf.FIREPLACES) if a.styles == "all" else a.styles.split(",")
    preset = json.loads(a.preset); out = []; all_ok = True
    with ctx.device, ctx.stream:
        for st in styles:
            run = burn(lf, ctx, st, a.hours, a.speed, preset, seed=a.seed, stills=a.stills or None, window=a.window,
                       settle=a.settle, real_at=[float(x) for x in a.real_check.split(",") if x], real_secs=a.real_secs)
            ok, ws, res = report(run, a.window, a.settle, a.sag_window); all_ok &= ok
            real_ok = report_real(run) if run["reals"] else None
            if real_ok is not None:
                all_ok &= real_ok
            rec = {"style": st, "speed": a.speed, "hours": a.hours, "ok": ok, "windows": ws,
                   "minutes": minutes(run, a.settle),
                   "checks": [{"name": n, "ok": p, "found": f} for n, p, f in res], "adds": run["adds"],
                   "real_check": {"ok": real_ok, "at": run["reals"]}}
            if a.against:
                ref = burn(lf, ctx, st, min(a.against_hours, a.hours), a.against, preset, seed=a.seed)
                aok, lines = against(run, ref)
                print("\n".join(lines)); all_ok &= aok
                rec["against"] = {"ok": aok, "speed": a.against, "lines": lines, "minutes": minutes(ref, 0.0),
                                  "adds": ref["adds"]}
            if a.check_speed:
                slow = burn(lf, ctx, st, a.hours, a.speed / 2.0, preset, seed=a.seed)
                ws2 = windows(slow, a.window, a.settle)
                m1 = {k: statistics.fmean(w[k] for w in ws) for k in ("top", "over", "luma", "logs", "bulk")} if ws else {}
                m2 = {k: statistics.fmean(w[k] for w in ws2) for k in ("top", "over", "luma", "logs", "bulk")} if ws2 else {}
                print(f"   speed check, {a.speed:g}x against {a.speed / 2:g}x over the same fuel time:")
                same = True
                for k in m1:
                    d = abs(m1[k] - m2[k]) / max(abs(m2[k]), 1e-9); same &= d <= 0.25
                    print(f"     {k:5s} {m1[k]:7.3f} against {m2[k]:7.3f}  ({100 * d:.0f} % apart)")
                print(f"     logs on: {len(run['adds'])} against {len(slow['adds'])}")
                print(f"   {'PASS' if same else 'FAIL'}  the speed-up does not change the answer (within 25 %)")
                rec["speed_check"] = {"fast": m1, "slow": m2, "ok": same}; all_ok &= same
            out.append(rec)
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)
    print("\n" + ("ALL PASS" if all_ok else "SOME FAIL"))
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()

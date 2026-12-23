#!/usr/bin/env python3
"""Smart plug → light-sensor latency calibration (run from WSL with the repo's .venv), nightly at ~03:00.

Owner, 3 Dec: "prob. worth adding calibration cycles for tapo smart plug attached to xmas lights. that allows you to
turn it off at chorus or at verse or whatever as a proper lighting layer and still hit the beat. the light sensor will
see it when the room is otherwise unused -- you can run the calibration cycle at ~3am".

Measures how long a plug switched through room_service takes to show as light at the room's sensor, on and off
separately (a relay closing and an LED driver starting is not the same time as a relay opening and its capacitors
draining). The art director sends the plug's switches that much early, so they land on the bar line (show.yaml
lights.appliances.<id>.relay; show_service/appliances.py RelayTimer). It reuses calibrate.py (Box, RelayCapture,
parse_samples, analyse) and hue_cal.py (the UDP clock sync, the room helpers), as hue_cal does for the Hue lamps.

The path, the show's own:
  this script ──PUT /api/v1/room/targets {plug.<id>: on|off}──▶ room_service ──plug driver (Tapo: KLAP, local)──▶
     relay ──▶ the lights ──light──▶ Yocto-Light-V5 on the kiosk box (timed on the box's clock)
Time zero is the moment the PUT leaves WSL (`zero: "PUT room targets sent (WSL)"`); the director's PUT leaves at
the same point of the same path.

What one run does:
  1. Guards, reads only (``guard``): local time inside the window (default 02:00-05:30); the room in its default mode,
     no switch running, and no mode change for --idle-min; no screen live; no show session recording; no karaoke song;
     the plug known, confirmed on or off, no mode setting it (its desired is null) and nobody switching it for
     --idle-min; no other room target sent for --idle-min (nobody has touched the room). Any of those: it logs why
     and stops, touching nothing.
  2. Clock: the WSL↔box offset by UDP echo (hue_cal.udp_clock_sync), before and after.
  3. Sensor: the light relay's capture (calibrate.RelayCapture, no sudo; the relay holds its output meanwhile).
  4. Flips: --cycles off/on pairs (from the state it is in, so it ends where it started), --interval s apart (± jitter
     to randomise the phase against the sensor's 100 ms measurements), each by PUT. Between flips the room is read
     again; a mode change, a screen going live, a switch, a recording or a mode setting the plug ends the run.
     After --early-check flips, a run the sensor sees nothing of ends early.
  5. Cleanup on every exit path (exception, Ctrl-C, SIGTERM): the plug back to exactly what the room believed before
     (unless a mode has taken it meanwhile), the capture ended.
  6. Analysis: calibrate.analyse() per flip (10/50/90 % crossings, the sensor's integration bias removed); each run's
     per-flip times are kept in the state dir's history.jsonl, and the latency is the robust pool of the last
     --pool-runs runs within --pool-days (median, outliers past 3.5 robust z left out), so each night switches the
     relay only a few times. latency.json ``outputs.plug:<id>.power`` is written when it is new or has moved by
     --write-threshold-ms or more (a nightly run otherwise leaves the deployment file alone).

Usage:
  .venv/bin/python tools/room/latency_cal/plug_cal.py --dry-run          # guards, clock, a 3 s sensor read; no switch
  .venv/bin/python tools/room/latency_cal/plug_cal.py --yes              # a real run (still guarded, 02:00-05:30)
  .venv/bin/python tools/room/latency_cal/plug_cal.py --reanalyse <run dir> [--update-latest]
  scripts/plug-cal-nightly [--install | --dry-run]                       # what cron runs at 02:45
Runs and history: ~/.local/state/screen-machine/latency_cal/plug/ (never in git).
"""
import argparse
import datetime as dt
import json
import os
import random
import signal
import statistics
import sys
import time
import urllib.error

import calibrate as cal
import hue_cal

log = cal.log
smconfig = cal.smconfig
ROOM_API = cal.ROOM_API
SESSION_URL = smconfig.url("room") + "/show/api/v1/session"       # the show's session recorder, through room's door
KARAOKE_URL = smconfig.url("flask") + "/api/karaoke/now"
STATE_DIR = str(smconfig.state("latency_cal", "plug"))
HISTORY = os.path.join(STATE_DIR, "history.jsonl")
DEFAULT_PLUG = "smart-plug-a-xmas-lights"
ZERO = "PUT room targets sent (WSL)"
METHOD = ("plug: PUT /api/v1/room/targets {plug.<id>: on|off} (source latency-cal) -> room_service -> plug driver -> "
          "relay -> lights; zero = the PUT sent (WSL time.time_ns); box-clock photon timing; Yocto timed reports; "
          "WSL<->box offset by UDP echo (min RTT); robust pool of recent nightly runs")
ATTR = "power"                       # latency.json outputs.<key>.<attr>
ON, OFF = "on", "off"
TAIL_S = 3.0                         # after the last flip: its post window (analyse: 2 s) must stay clean
OUTLIER_Z = 3.5                      # robust z (|x - median| / (1.4826 MAD)) past which a flip's time is left out
IGNORE_SUBSYSTEMS = ("diag", "page")  # room members whose sends are the room's own housekeeping, not a person


def latency_key(plug):
    return f"plug:{plug}"


def target(plug):
    return f"plug.{plug}"


# ---------------------------------------------------------------- statistics (pure)

def robust_stats(xs, z=OUTLIER_Z):
    """Median, a robust spread (1.4826 x MAD, the sd of a normal), p10/p90 and n of ``xs`` after leaving out values
    past ``z`` robust z of the median (a flip the sensor caught late, a plug that retried). None for no values."""
    xs = sorted(float(x) for x in xs if x is not None)
    if not xs:
        return None
    med = statistics.median(xs)
    mad = statistics.median(abs(x - med) for x in xs) * 1.4826
    kept = [x for x in xs if mad <= 1e-9 or abs(x - med) / mad <= z] if len(xs) >= 4 else xs
    med = statistics.median(kept)
    sd = statistics.median(abs(x - med) for x in kept) * 1.4826
    q = lambda p: kept[min(len(kept) - 1, max(0, round(p * (len(kept) - 1))))]
    return {"n": len(kept), "rejected": len(xs) - len(kept), "median": round(med, 1), "jitter": round(sd, 1),
            "p10": round(q(0.1), 1), "p90": round(q(0.9), 1)}


def edges_from_rows(rows):
    """analyse() rows -> {"rise": {"t10": [...], "t50": [...], "t90": [...]}, "fall": {...}} of the detected flips."""
    out = {d: {f"t{f}": [] for f in (10, 50, 90)} for d in ("rise", "fall")}
    for r in rows:
        if not r.get("detected"):
            continue
        for f in (10, 50, 90):
            v = r.get(f"t{f}_ms")
            if v is not None:
                out[r["dir"]][f"t{f}"].append(round(float(v), 2))
    return out


def pool(history, plug, now=None, days=14.0, max_runs=7):
    """The last ``max_runs`` runs of this plug within ``days`` (history.jsonl lines, oldest first), their flips put
    together: {"rise": {t10: [...], ...}, "fall": {...}, "runs": [run ids], "latest": the newest line}."""
    now = now or dt.datetime.now(dt.timezone.utc)
    ok = []
    for h in history:
        if h.get("plug") != plug or not h.get("edges"):
            continue
        try:
            at = dt.datetime.fromisoformat(h["measured_at"])
        except (KeyError, ValueError):
            continue
        if (now - at).total_seconds() <= days * 86400:
            ok.append((at, h))
    ok.sort(key=lambda x: x[0])
    ok = [h for _, h in ok[-max_runs:]]
    out = {d: {f"t{f}": [] for f in (10, 50, 90)} for d in ("rise", "fall")}
    for h in ok:
        for d in ("rise", "fall"):
            for f in (10, 50, 90):
                out[d][f"t{f}"] += list(((h["edges"].get(d) or {}).get(f"t{f}")) or [])
    out["runs"] = [h["run"] for h in ok]
    out["latest"] = ok[-1] if ok else None
    return out


def output_entry(pooled, plug, trim_ms=0.0, min_n=3):
    """latency.json ``outputs.plug:<id>.power`` from a pool: per edge (rise = on, fall = off) the medians of t10/t50/t90
    and n, plus on_ms / off_ms (the t50 medians: what the director leads by) and their jitter. None while either edge
    has fewer than ``min_n`` flips."""
    edges, jit, spread = {}, {}, {}
    for d in ("rise", "fall"):
        s50 = robust_stats(pooled[d]["t50"])
        if s50 is None or s50["n"] < min_n:
            return None
        edges[d] = {"t50": s50["median"], "n": s50["n"]}
        for f in (10, 90):
            s = robust_stats(pooled[d][f"t{f}"])
            if s is not None:
                edges[d][f"t{f}"] = s["median"]
        jit[d], spread[d] = s50["jitter"], [s50["p10"], s50["p90"]]
    latest = pooled.get("latest") or {}
    return {"rise": edges["rise"], "fall": edges["fall"],
            "on_ms": edges["rise"]["t50"], "off_ms": edges["fall"]["t50"],
            "jitter_ms": {"on": jit["rise"], "off": jit["fall"]},
            "p10_p90_ms": {"on": spread["rise"], "off": spread["fall"]},
            "trim_ms": trim_ms, "zero": ZERO, "method": METHOD, "target": target(plug),
            "measured_at": latest.get("measured_at"), "runs": len(pooled.get("runs") or []),
            "run_dir": latest.get("run_dir")}


def should_write(old, new, threshold_ms=10.0):
    """Write latency.json when there is no entry yet, or on_ms / off_ms moved by threshold_ms or more."""
    if new is None:
        return False
    if not isinstance(old, dict) or old.get("on_ms") is None or old.get("off_ms") is None:
        return True
    return (abs(new["on_ms"] - old["on_ms"]) >= threshold_ms or abs(new["off_ms"] - old["off_ms"]) >= threshold_ms)


def update_latency_json(plug, entry, path=cal.LATENCY_JSON):
    """Change only outputs.plug:<id>.power; everything else kept. Atomic replace."""
    latest = {}
    if os.path.exists(path):
        with open(path) as f:
            latest = json.load(f)
    latest.setdefault("outputs", {}).setdefault(latency_key(plug), {})[ATTR] = entry
    latest.setdefault("sources", {})
    latest["version"] = 2
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(latest, f, indent=1)
    os.replace(tmp, path)
    return f"outputs.{latency_key(plug)}.{ATTR}"


def old_entry(plug, path=cal.LATENCY_JSON):
    try:
        with open(path) as f:
            return ((json.load(f).get("outputs") or {}).get(latency_key(plug)) or {}).get(ATTR)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- guards (pure)

def in_window(now_local, window):
    """window "HH:MM-HH:MM" (local; may wrap past midnight)."""
    a, b = [dt.time.fromisoformat(x.strip()) for x in window.split("-")]
    t = now_local.time()
    return a <= t <= b if a <= b else (t >= a or t <= b)


def plug_member(status, plug):
    return ((((status or {}).get("subsystems") or {}).get("plug") or {}).get("members") or {}).get(plug)


def recent_sends(status, idle_s, ignore=IGNORE_SUBSYSTEMS):
    """Room targets sent to within idle_s (``sub.member``: age s), the room's own housekeeping left out."""
    out = {}
    for sub, s in ((status or {}).get("subsystems") or {}).items():
        if sub in ignore:
            continue
        for m, v in ((s or {}).get("members") or {}).items():
            age = v.get("sent_age_s") if isinstance(v, dict) else None
            if isinstance(age, (int, float)) and age < idle_s:
                out[f"{sub}.{m}"] = round(age)
    return out


def guard(status, session, karaoke, plug, idle_s, now_local, window, any_time=False):
    """Why a calibration must not run now ([] = it may). ``session`` / ``karaoke``: their JSON, or an Exception when
    unreadable (the show's session unreadable: skip; the karaoke player unreadable: Flask is down, so nothing sings)."""
    why = []
    if not any_time and not in_window(now_local, window):
        why.append(f"outside the window {window} (local {now_local:%H:%M})")
    if not isinstance(status, dict):
        return why + [f"room_service unreadable ({status!r})"]
    mode = status.get("mode") or {}
    if mode.get("current") != mode.get("default"):
        why.append(f"the room is in {mode.get('current')!r}, not its default {mode.get('default')!r}")
    if mode.get("target") or mode.get("transition"):
        why.append("the room is changing mode")
    age = mode.get("since_age_s")
    if not isinstance(age, (int, float)) or age < idle_s:
        why.append(f"the mode changed {age if age is None else round(age)} s ago (need {idle_s:.0f} s)")
    live = hue_cal.live_screens(status)
    if live:
        why.append(f"screen(s) live: {', '.join(live)}")
    if isinstance(session, Exception) or not isinstance(session, dict):
        why.append(f"the show's session can't be read ({session!r})")
    elif session.get("recording"):
        why.append(f"the show is recording a session ({session.get('id')})")
    if isinstance(karaoke, dict):
        pl = karaoke.get("player") or {}
        if pl.get("song_id") or pl.get("state") not in (None, "stopped", "idle"):
            why.append(f"karaoke is {pl.get('state')} (song {pl.get('song_id')})")
    m = plug_member(status, plug)
    if not isinstance(m, dict):
        why.append(f"room has no plug {plug!r}")
    else:
        if m.get("believed") not in (ON, OFF) or m.get("confidence") != "confirmed":
            why.append(f"the plug reads {m.get('believed')!r} ({m.get('confidence')}): can't be put back exactly")
        if m.get("desired") is not None:
            why.append(f"a mode sets the plug ({m.get('desired')!r}, policy {m.get('policy')}): it wants it that way")
        if m.get("inflight"):
            why.append("the plug is being switched")
    sends = recent_sends(status, idle_s)
    if sends:
        why.append(f"the room was touched within {idle_s / 60:.0f} min: "
                   + ", ".join(f"{k} {v} s ago" for k, v in sorted(sends.items(), key=lambda kv: kv[1])[:6]))
    return why


def plan_flips(start, cycles, interval, jitter, rng=random):
    """[(gap after the previous change in s, value)]: 2 x cycles flips alternating from the opposite of ``start``, so
    the last puts it back where it was. Gaps never under calibrate.MIN_INTERVAL_S."""
    other = OFF if start == ON else ON
    return [(max(cal.MIN_INTERVAL_S, interval + rng.uniform(-jitter, jitter)), other if i % 2 == 0 else start)
            for i in range(2 * cycles)]


# ---------------------------------------------------------------- room I/O

def http_or_exc(url):
    try:
        return cal.http_json("GET", url)
    except Exception as exc:                                  # noqa: BLE001
        return exc


def read_room():
    return http_or_exc(f"{ROOM_API}/status"), http_or_exc(SESSION_URL), http_or_exc(KARAOKE_URL)


def abort_reason(plug, mode_at_start):
    """Between flips: anything that means the room is wanted now."""
    status, session, _ = read_room()
    if isinstance(status, Exception):
        return f"room_service unreachable ({status})"
    mode = status.get("mode") or {}
    if mode.get("current") != mode_at_start or mode.get("target") or mode.get("transition"):
        return f"the mode changed ({mode_at_start} -> {mode.get('target') or mode.get('current')})"
    live = hue_cal.live_screens(status)
    if live:
        return f"screen(s) went live: {', '.join(live)}"
    if isinstance(session, dict) and session.get("recording"):
        return "the show started recording a session"
    m = plug_member(status, plug) or {}
    if m.get("desired") is not None:
        return f"a mode now sets the plug ({m.get('desired')!r})"
    return None


def put(plug, value):
    try:
        hue_cal.put_target(target(plug), value)
    except urllib.error.URLError as exc:
        raise hue_cal.RoomRefused(f"room unreachable for {target(plug)} = {value!r} ({exc})") from None


def restore(plug, before, sent):
    """The plug back to what the room believed before the run, unless a mode has taken it since."""
    try:
        m = plug_member(cal.http_json("GET", f"{ROOM_API}/status"), plug) or {}
    except Exception as exc:                                  # noqa: BLE001
        m = {}
        log(f"  restore: can't read the room ({exc!r}); putting back anyway")
    if m.get("desired") is not None:
        return f"left to the mode (desired {m.get('desired')!r})"
    if sent == before and m.get("believed") == before:
        return "already back"
    put(plug, before)
    ok = hue_cal.wait_for(lambda: (plug_member(cal.http_json("GET", f"{ROOM_API}/status"), plug) or {})
                          .get("believed") == before, 20, step=1.0)
    return "restored" if ok else "sent, not confirmed yet"


# ---------------------------------------------------------------- the run

def run(args):
    status, session, karaoke = read_room()
    now_local = dt.datetime.now()
    why = guard(status, session, karaoke, args.plug, args.idle_min * 60, now_local, args.window, args.any_time)
    if why:
        log("skipped, nothing touched: " + "; ".join(why))
        return None
    m = plug_member(status, args.plug)
    before, mode0 = m["believed"], (status.get("mode") or {}).get("current")
    plan = plan_flips(before, args.cycles, args.interval, args.jitter)
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-plug-{args.plug}"
    run_dir = os.path.join(STATE_DIR, "runs", run_id)
    box = cal.Box(args.host)
    box_log = f"{cal.BOX_DIR}/{run_id}.jsonl"
    run_s = args.preroll + sum(g for g, _ in plan) + TAIL_S
    meta = {"run": run_id, "plug": args.plug, "target": target(args.plug), "before": before, "mode": mode0,
            "host": args.host, "args": vars(args), "zero": ZERO}
    log(f"guards passed (mode {mode0}, plug {before}); {len(plan)} flips over about {run_s:.0f} s")
    sensor = cal.RelayCapture(box, box_log, int(run_s + 90), args.freq)
    sensor_on, pulses, sent, t_last = False, [], before, None
    try:
        meta["clock_before"] = hue_cal.udp_clock_sync(box)
        c = meta["clock_before"]
        log(f"clock: box − WSL {c['offset_box_minus_wsl_ms']} ± {c['offset_uncertainty_ms']} ms")
        sensor_on = True
        meta["sensor_header"] = sensor.start()
        log(f"sensor: capture started ({meta['sensor_header'].get('applied')})")
        t_prev = time.monotonic() + args.preroll
        hue_cal.sleep_until(t_prev)
        for i, (gap, value) in enumerate(plan):
            hue_cal.sleep_until(t_prev + gap)
            t_cmd = time.time_ns()
            put(args.plug, value)
            t_back = time.time_ns()
            t_prev = t_last = time.monotonic()
            sent = value
            pulses.append({"i": i, "c": hue_cal.WHITE if value == ON else hue_cal.BLACK, "value": value,
                           "at_ns": t_cmd, "t_cmd_ms": t_cmd / 1e6, "put_ms": round((t_back - t_cmd) / 1e6, 1)})
            if args.early_check and i + 1 == args.early_check:
                samples = cal.parse_samples(box.run(f"cat {box_log}", check=False).stdout.splitlines())
                rows, _ = cal.analyse(samples, pulses, meta["clock_before"])
                seen = sum(r["detected"] for r in rows[:-1])
                log(f"  early check: {seen}/{len(rows) - 1} flips visible")
                if seen == 0:
                    raise RuntimeError("the sensor doesn't see the plug's lights: aborting early")
            why = abort_reason(args.plug, mode0)
            if why:
                raise RuntimeError(f"the room is wanted: {why}")
        hue_cal.sleep_until(time.monotonic() + TAIL_S)
    finally:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, lambda *_: log("signal ignored during cleanup"))
        if t_last is not None:
            time.sleep(max(0.0, cal.MIN_INTERVAL_S - (time.monotonic() - t_last)))     # photosafe
            try:
                meta["restore"] = restore(args.plug, before, sent)
            except BaseException as exc:                      # noqa: BLE001
                meta["restore"] = f"failed: {exc!r}"
            line = f"cleanup: {target(args.plug)} -> {before!r}: {meta['restore']}"
            log(line if not str(meta["restore"]).startswith("failed") else
                f"!! {line}; by hand: curl -X PUT {ROOM_API}/room/targets -H 'Content-Type: application/json' "
                f"-d '{json.dumps({'values': {target(args.plug): before}, 'source': hue_cal.SOURCE})}'")
        if sensor_on:
            try:
                log(f"cleanup: sensor capture ended: {sensor.stop()[:200]}")
            except BaseException as exc:                      # noqa: BLE001
                log(f"!! sensor cleanup failed: {exc!r}")
        if pulses:
            try:                                              # keep what was measured even when the run was cut short
                save_run(box, box_log, run_dir, meta, pulses)
            except Exception as exc:                          # noqa: BLE001
                log(f"!! saving the run failed: {exc!r}")
    return report(run_dir, update_latest=True, threshold=args.write_threshold_ms, days=args.pool_days,
                  max_runs=args.pool_runs)


def save_run(box, box_log, run_dir, meta, pulses):
    try:
        meta["clock_after"] = hue_cal.udp_clock_sync(box)
    except Exception as exc:                                  # noqa: BLE001
        log(f"clock after the run failed ({exc!r}); using the one from before")
        meta["clock_after"] = None
    meta["clock"] = hue_cal.combine_clock(meta["clock_before"], meta["clock_after"])
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, "samples.jsonl"), "w") as f:
        f.write(box.run(f"cat {box_log}").stdout)
    box.run(f"rm -f {box_log}", check=False)
    for name, obj in (("pulses.json", pulses), ("meta.json", meta)):
        with open(os.path.join(run_dir, name), "w") as f:
            json.dump(obj, f, indent=1 if name == "meta.json" else None, default=str)


def read_history(path=HISTORY):
    out = []
    try:
        with open(path) as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def report(run_dir, update_latest, threshold=10.0, days=14.0, max_runs=7):
    with open(os.path.join(run_dir, "meta.json")) as f:
        meta = json.load(f)
    with open(os.path.join(run_dir, "pulses.json")) as f:
        pulses = json.load(f)
    with open(os.path.join(run_dir, "samples.jsonl")) as f:
        samples = cal.parse_samples(f.read().splitlines())
    clock = meta.get("clock") or meta["clock_before"]
    rows, summary = cal.analyse(samples, pulses, clock)
    edges = edges_from_rows(rows)
    measured_at = dt.datetime.strptime(meta["run"][:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).isoformat()
    line = {"run": meta["run"], "plug": meta["plug"], "measured_at": measured_at, "run_dir": run_dir,
            "flips": len(rows), "detected": summary["detected"], "lux_step": summary["lux_step"],
            "snr": summary["snr"], "put_ms": cal.quantiles([p.get("put_ms") for p in pulses]), "edges": edges,
            "restore": meta.get("restore")}
    with open(os.path.join(run_dir, "result.json"), "w") as f:
        json.dump({**line, "summary": summary, "clock": clock, "pulses": rows}, f, indent=1, default=str)
    usable = all(len(edges[d]["t50"]) >= 2 for d in ("rise", "fall"))
    hist = [h for h in read_history() if h.get("run") != meta["run"]]
    if update_latest and usable:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(HISTORY, "a") as f:
            f.write(json.dumps(line) + "\n")
        hist.append(line)
    pooled = pool(hist if update_latest else hist + ([line] if usable else []), meta["plug"], days=days,
                  max_runs=max_runs)
    old = old_entry(meta["plug"])
    entry = output_entry(pooled, meta["plug"], trim_ms=(old or {}).get("trim_ms", 0.0))
    wrote = None
    if update_latest and should_write(old, entry, threshold):
        wrote = update_latency_json(meta["plug"], entry)
    this = {d: robust_stats(edges[d]["t50"]) for d in ("rise", "fall")}
    print(f"\n=== plug latency calibration: {meta['target']} {measured_at}")
    print(f"flips {len(rows)}, detected {summary['detected']}; lux step {summary['lux_step']}; snr {summary['snr']}; "
          f"PUT round trip {line['put_ms']}")
    print("this run, t50: " + "; ".join(f"{'on' if d == 'rise' else 'off'} {this[d]}" for d in this))
    if entry:
        print(f"pooled over {entry['runs']} run(s): on {entry['on_ms']} ms (jitter {entry['jitter_ms']['on']}, "
              f"n {entry['rise']['n']}), off {entry['off_ms']} ms (jitter {entry['jitter_ms']['off']}, "
              f"n {entry['fall']['n']})")
    else:
        print("not enough flips seen yet for a latency (3 per edge)")
    print(f"latency.json: {wrote or 'unchanged'}")
    print(f"SUMMARY plug {meta['plug']}: detected {summary['detected']}/{len(rows)}; "
          + (f"on {entry['on_ms']} ms, off {entry['off_ms']} ms" if entry else "no latency yet"))
    return {"line": line, "entry": entry, "wrote": wrote}


def dry_run(args):
    """Guards, the plan, the clock and a short sensor read. The plug is never switched."""
    status, session, karaoke = read_room()
    why = guard(status, session, karaoke, args.plug, args.idle_min * 60, dt.datetime.now(), args.window,
                args.any_time)
    m = plug_member(status, args.plug) if isinstance(status, dict) else None
    print(f"plug {target(args.plug)}: {json.dumps(m) if m else 'unknown'}")
    print("a real run now would " + ("skip: " + "; ".join(why) if why else "run"))
    plan = plan_flips((m or {}).get("believed") or ON, args.cycles, args.interval, args.jitter)
    print(f"plan: {len(plan)} flips ({' '.join(v for _, v in plan)}) over about "
          f"{args.preroll + sum(g for g, _ in plan) + TAIL_S:.0f} s")
    print(f"latency.json now: {json.dumps(old_entry(args.plug))}")
    box = cal.Box(args.host)
    before = hue_cal.udp_clock_sync(box)
    print(f"clock: box − WSL {before['offset_box_minus_wsl_ms']} ± {before['offset_uncertainty_ms']} ms; "
          f"rtt {before['rtt_ms']}")
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-plug-dry"
    box_log = f"{cal.BOX_DIR}/{run_id}.jsonl"
    sensor = cal.RelayCapture(box, box_log, int(args.dry_seconds + 15), args.freq)
    started = False
    try:
        header = sensor.start()
        started = True
        print(f"sensor: capture started ({header.get('applied')}; held lux {header.get('held_lux')})")
        time.sleep(args.dry_seconds)
    finally:
        if started:
            sensor.stop()
    samples = cal.parse_samples(box.run(f"cat {box_log}", check=False).stdout.splitlines())
    box.run(f"rm -f {box_log}", check=False)
    vals = [v for _, v, _, _ in samples]
    print(f"sensor: {len(samples)} reports in {args.dry_seconds:.0f} s ({cal.report_rate(samples)} Hz); lux median "
          f"{round(statistics.median(vals), 3) if vals else None}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plug", default=DEFAULT_PLUG, help="the plug's id in plugs.json (target plug.<id>)")
    ap.add_argument("--host", default=cal.DEFAULT_HOST)
    ap.add_argument("--cycles", type=int, default=8, help="off/on pairs (each night; runs are pooled)")
    ap.add_argument("--interval", type=float, default=5.0, help="seconds between flips")
    ap.add_argument("--jitter", type=float, default=0.5, help="± random seconds on each interval")
    ap.add_argument("--preroll", type=float, default=3.0, help="seconds of sensor before the first flip")
    ap.add_argument("--freq", default="100/s", help="Yocto timed-report frequency")
    ap.add_argument("--early-check", type=int, default=4, help="after this many flips, stop if the sensor saw none "
                                                               "(0 = off)")
    ap.add_argument("--idle-min", type=float, default=60.0, help="nobody may have touched the room for this long")
    ap.add_argument("--window", default="02:00-05:30", help="local time a real run may start in")
    ap.add_argument("--any-time", action="store_true", help="ignore --window (the other guards still apply)")
    ap.add_argument("--pool-days", type=float, default=14.0)
    ap.add_argument("--pool-runs", type=int, default=7)
    ap.add_argument("--write-threshold-ms", type=float, default=10.0)
    ap.add_argument("--dry-run", action="store_true", help="guards, clock and a short sensor read; never switches")
    ap.add_argument("--dry-seconds", type=float, default=3.0)
    ap.add_argument("--yes", action="store_true", help="a real run: the plug is switched (if the guards pass)")
    ap.add_argument("--reanalyse", metavar="RUN_DIR")
    ap.add_argument("--update-latest", action="store_true", help="with --reanalyse: add it to the history and write "
                                                                 "latency.json")
    args = ap.parse_args()
    if args.reanalyse:
        report(args.reanalyse, update_latest=args.update_latest, threshold=args.write_threshold_ms,
               days=args.pool_days, max_runs=args.pool_runs)
        return
    if args.cycles < 1 or args.interval - args.jitter < max(cal.MIN_INTERVAL_S, 2.5):
        sys.exit("need --cycles >= 1 and interval - jitter >= 2.5 s (the relay, and analyse's windows)")

    def on_term(*_):
        raise KeyboardInterrupt
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, on_term)
    if args.dry_run:
        dry_run(args)
        return
    if not args.yes:
        sys.exit(f"This switches {target(args.plug)} {2 * args.cycles} times, {args.interval:.0f} s apart, if the room "
                 f"is unused. Re-run with --yes (or --dry-run to see what it would do).")
    run(args)


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("plug_cal")          # it measures a real plug (smconfig/devices.py)
    main()

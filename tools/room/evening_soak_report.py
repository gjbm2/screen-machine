"""The evening soak's numbers, per step, as text: tools/room/evening_soak.py's <out>/samples.jsonl and events.jsonl.

    .venv/bin/python -m tools.room.evening_soak_report <out> [--json]

Written to <out>/summary.txt (and summary.json): one block per step (heat, clocks, each TV, services, mic), then the
switches, Auto's timings, the alarms and the verdicts against the pass marks in the plan.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

THERMAL_BITS = {0x8: "power cap", 0x20: "hardware slowdown", 0x40: "thermal slowdown (hardware)",
                0x80: "thermal slowdown (software)"}
ORDER = ["baseline", "event", "set-1", "interval-1", "set-2", "interval-2", "set-3", "party", "karaoke", "disco",
         "guest", "party-2", "wind-down"]
LIVE = {"set-1", "set-2", "set-3", "party", "karaoke", "disco", "party-2"}


def load(p: Path) -> list[dict]:
    out = []
    if p.exists():
        for ln in p.read_text().splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def pct(xs: list[float], q: float) -> Optional[float]:
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def r1(x: Any) -> Any:
    return round(x, 1) if isinstance(x, float) else x


def stat(xs: list, nd: int = 1) -> Optional[dict]:
    xs = [x for x in xs if isinstance(x, (int, float))]
    if not xs:
        return None
    return {"min": round(min(xs), nd), "avg": round(statistics.fmean(xs), nd), "p95": round(pct(xs, 0.95), nd),
            "max": round(max(xs), nd)}


def screen_stats(slow: list[dict], screen: str) -> dict:
    """One TV over a step: per renderer session, the deltas of its counters (they restart with each session)."""
    frames = late = pres = drop = stalls = 0
    secs = 0.0
    sessions, levels, live_n, n = [], [], 0, 0
    prev: Optional[dict] = None
    falls = 0
    was_live = None
    for s in slow:
        n += 1
        live = (s.get("phases") or {}).get(screen) == "live"
        live_n += live
        if was_live and not live:
            falls += 1
        was_live = live
        r = (s.get("render") or {}).get(screen)
        if not r:
            prev = None
            continue
        if r.get("id") not in sessions:
            sessions.append(r.get("id"))
        if isinstance(r.get("degrade"), (int, float)):
            levels.append(r["degrade"])
        tv = next((c for c in r.get("tv") or [] if c.get("role") == "kiosk"), None) or next(iter(r.get("tv") or []), {})
        cur = {"id": r.get("id"), "t": s["t"], "frames": r.get("frames"), "late": r.get("late"),
               "pres": tv.get("presented"), "drop": tv.get("dropped"), "stalls": tv.get("stalls")}
        if prev and prev["id"] == cur["id"]:
            def d(k: str) -> int:
                a, b = prev.get(k), cur.get(k)
                return max(0, b - a) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else 0
            frames += d("frames"); late += d("late"); pres += d("pres"); drop += d("drop"); stalls += d("stalls")
            secs += cur["t"] - prev["t"]
        prev = cur
    return {"live_share_pct": round(100 * live_n / n, 1) if n else None, "left_live": falls, "sessions": len(sessions),
            "render_fps": round(frames / secs, 1) if secs > 5 else None,
            "late_pct": round(100 * late / frames, 2) if frames else None,
            "tv_fps": round(pres / secs, 1) if secs > 5 else None,
            "tv_dropped": drop, "tv_dropped_pct": round(100 * drop / (pres + drop), 2) if pres + drop else None,
            "tv_stalls": stalls, "degrade_max": max(levels) if levels else None,
            "degraded_share_pct": round(100 * sum(1 for x in levels if x >= 1) / len(levels), 1) if levels else None,
            "measured_s": round(secs)}


def phase_block(name: str, sm: list[dict], ev: list[dict]) -> dict:
    by = defaultdict(list)
    for s in sm:
        by[s["k"]].append(s)
    out: dict[str, Any] = {"phase": name}
    slow = by["slow"]
    if slow:
        out["from"], out["to"] = (time.strftime("%H:%M", time.localtime(slow[0]["t"])),
                                  time.strftime("%H:%M", time.localtime(slow[-1]["t"])))
        out["minutes"] = round((slow[-1]["t"] - slow[0]["t"]) / 60, 1)
        out["modes"] = sorted({s.get("mode") for s in slow if s.get("mode")})
        out["room_ms"], out["renderer_ms"], out["app_ms"] = (stat([s.get(k) for s in slow]) for k in (
            "room_ms", "stream_ms", "flask_ms"))
        out["not_answering"] = {k: sum(1 for s in slow if s.get(f"{k}_code") != 200) for k in ("room", "stream", "flask")}
        out["load"] = stat([s.get("load") for s in slow])
        out["screens"] = {k: screen_stats(slow, k) for k in ("north-screen", "south-screen")}
        u0, u1 = slow[0].get("udp") or {}, slow[-1].get("udp") or {}
        out["udp_dropped"] = (u1.get("RcvbufErrors", 0) - u0.get("RcvbufErrors", 0)) if u0 and u1 else None
        out["volume_max"] = max((s.get("vol") for s in slow if isinstance(s.get("vol"), (int, float))), default=None)
        out["music_playing_pct"] = round(100 * sum(1 for s in slow if s.get("sonos") == "playing") / len(slow))
    g: dict[str, dict] = {}
    for i, label in (("0", "gpu0_4060"), ("1", "gpu1_p4000")):
        rows = [s["g"].get(i) or {} for s in by["gpu"]]
        if not rows:
            continue
        bits = 0
        for r in rows:
            try:
                bits |= int(str(r.get("reasons") or "0"), 16)
            except ValueError:
                pass
        g[label] = {"temp": stat([r.get("temp") for r in rows], 0), "fan_pct": stat([r.get("fan") for r in rows], 0),
                    "busy_pct": stat([r.get("util") for r in rows], 0), "clock_mhz": stat([r.get("mhz") for r in rows], 0),
                    "watts": stat([r.get("w") for r in rows], 0),
                    "throttled": [v for b, v in THERMAL_BITS.items() if bits & b]}
    out["gpu"] = g
    w = by["win"]
    if w:
        out["cpu"] = {"clock_pct_of_nominal": stat([x.get("perf") for x in w]), "busy_pct": stat([x.get("util") for x in w]),
                      "temp": stat([x.get("cpu_temp") for x in w], 0), "watts": stat([x.get("cpu_w") for x in w], 0),
                      "fan_rpm": stat([x.get("cpu_fan") for x in w], 0)}
    sh = by["show"]
    if sh:
        mic0 = ((sh[0].get("streams") or {}).get("room-mic") or {}).get("net") or {}
        mic1 = ((sh[-1].get("streams") or {}).get("room-mic") or {}).get("net") or {}
        pk = (mic1.get("packets") or 0) - (mic0.get("packets") or 0)
        lost = (mic1.get("lost") or 0) - (mic0.get("lost") or 0)
        out["mic"] = {"packets": pk, "lost": lost, "loss_pct": round(100 * lost / (pk + lost), 3) if pk + lost > 0 else None,
                      "kernel_drops": (sh[-1].get("kernel_drops") or 0) - (sh[0].get("kernel_drops") or 0)}
        out["show"] = {"tick_ms_p95": stat([(s.get("dsp") or {}).get("tick_ms_p95") for s in sh], 2),
                       "rx_on_audio_max_ms": max(((s.get("rx_ms") or {}).get("on_audio") or {}).get("max") or 0 for s in sh),
                       "restarted": any((b.get("uptime_s") or 0) < (a.get("uptime_s") or 0) for a, b in zip(sh, sh[1:])),
                       "ml_restarts": ((sh[-1].get("ml") or {}).get("restarts") or 0) - ((sh[0].get("ml") or {}).get("restarts") or 0)}
        lp0, lp1 = (sh[0].get("diag") or {}).get("loop") or {}, (sh[-1].get("diag") or {}).get("loop") or {}
        out["renderer_loop_blocks"] = (lp1.get("blocks") or 0) - (lp0.get("blocks") or 0)
        out["renderer_plugin_errors"] = max((s.get("diag") or {}).get("plugin_errors") or 0 for s in sh)
    k = by["kiosk"]
    if k:
        out["tv_box"] = {"temp": stat([x.get("temp") for x in k], 0),
                         "ping_loss_pct_max": max((float(x["ping_loss"]) for x in k if x.get("ping_loss")), default=None)}
    end = next((e for e in ev if e["kind"] == "phase.end" and e["phase"] == name), None)
    if end:
        out.setdefault("tv_box", {}).update({kk: (end.get("kiosk") or {}).get(kk) for kk in (
            "cpu_busy_pct", "flip_fail_per_min", "watchdog")})
    return out


def text(blocks: list[dict], ev: list[dict], alarms: list[dict]) -> str:
    L: list[str] = []
    def f(d: Optional[dict], unit: str = "") -> str:
        return "n/a" if not d else f"avg {d['avg']}{unit}, max {d['max']}{unit}"
    for b in blocks:
        L.append(f"== {b['phase']}  {b.get('from', '?')}-{b.get('to', '?')}  ({b.get('minutes', '?')} min; modes: "
                 f"{', '.join(b.get('modes') or [])}; music playing {b.get('music_playing_pct')}% of it; volume max {b.get('volume_max')})")
        for label, g in (b.get("gpu") or {}).items():
            L.append(f"   {label:11s} temp {f(g['temp'], ' C')}; fan {f(g['fan_pct'], '%')}; busy {f(g['busy_pct'], '%')}; "
                     f"clock min {g['clock_mhz']['min'] if g['clock_mhz'] else 'n/a'} MHz; "
                     f"{'THROTTLED: ' + ', '.join(g['throttled']) if g['throttled'] else 'not throttled'}")
        c = b.get("cpu")
        if c:
            L.append(f"   CPU         clock {('min %s%%, avg %s%% of nominal' % (c['clock_pct_of_nominal']['min'], c['clock_pct_of_nominal']['avg'])) if c['clock_pct_of_nominal'] else 'n/a'}; "
                     f"busy {f(c['busy_pct'], '%')}; temp {f(c['temp'], ' C')}; {f(c['watts'], ' W')}")
        for name, s in (b.get("screens") or {}).items():
            if s.get("render_fps") is None and not s.get("live_share_pct"):
                L.append(f"   {name:12s} on art")
                continue
            L.append(f"   {name:12s} live {s['live_share_pct']}% of the step (left live {s['left_live']}x, {s['sessions']} "
                     f"session(s)); renderer {s['render_fps']} fps, late {s['late_pct']}%; TV showed {s['tv_fps']} fps, "
                     f"dropped {s['tv_dropped']} ({s['tv_dropped_pct']}%), stalls {s['tv_stalls']}; degrade max "
                     f"{s['degrade_max']} (degraded {s['degraded_share_pct']}% of the time)")
        tb = b.get("tv_box") or {}
        L.append(f"   TV box      temp {f(tb.get('temp'), ' C')}; CPU busy {tb.get('cpu_busy_pct')}%; failed page flips/min "
                 f"{tb.get('flip_fail_per_min')}; watchdog {tb.get('watchdog') or 'quiet'}; ping loss max {tb.get('ping_loss_pct_max')}%")
        m, sh = b.get("mic") or {}, b.get("show") or {}
        L.append(f"   services    room {f(b.get('room_ms'), ' ms')}; renderer {f(b.get('renderer_ms'), ' ms')}; app "
                 f"{f(b.get('app_ms'), ' ms')}; unanswered {b.get('not_answering')}; WSL load {f(b.get('load'))}")
        L.append(f"   mic + show  mic lost {m.get('lost')} of {m.get('packets')} packets ({m.get('loss_pct')}%), kernel drops "
                 f"{m.get('kernel_drops')}; show tick p95 {f(sh.get('tick_ms_p95'), ' ms')}; show restarted: "
                 f"{sh.get('restarted')}; renderer loop blocks {b.get('renderer_loop_blocks')}, plug-in errors "
                 f"{b.get('renderer_plugin_errors')}")
        L.append("")
    L.append("== mode switches")
    for e in ev:
        if e["kind"] == "mode":
            L.append(f"   {e['at']} -> {e.get('to'):12s} {'landed' if e.get('ok') else 'DID NOT LAND'} in {e.get('took_s')} s"
                     f" ({e.get('status')}{': ' + e['detail'] if e.get('detail') else ''})")
        elif e["kind"] == "auto":
            L.append(f"   {e['at']} Auto -> {e.get('to'):7s} after {e.get('took_s')} s ({e.get('what')}; {e.get('status')}"
                     f"{': ' + e['detail'] if e.get('detail') else ''})")
        elif e["kind"] == "check":
            L.append(f"   {e['at']} check: {e.get('what')}: {'ok' if e.get('ok') else 'NO'} (Sonos {e.get('sonos')}"
                     f"{', volume ' + str(e['vol']) if e.get('vol') is not None else ''})")
        elif e["kind"] in ("music", "music.failed", "music.stopped", "volume.guard", "phase.skipped", "hold", "CRASH",
                           "interrupted", "record", "record.fetch", "after", "hazer.off", "forget", "forget.skipped",
                           "forget.error", "player.playing", "press", "watch.error", "each.error", "sonos.fine"):
            L.append(f"   {e['at']} {e['kind']}: " + json.dumps({k: v for k, v in e.items() if k not in (
                "t", "at", "kind", "phase")}, default=str)[:900 if e["kind"] == "sonos.fine" else 260])
    L.append("")
    L.append(f"== alarms ({len(alarms)})")
    for a in alarms:
        L.append(f"   {a['at']} [{a['phase']}] {a['key']}: {a['text']}")
    return "\n".join(L) + "\n"


def main() -> int:
    out = Path(sys.argv[1])
    sm, ev, alarms = load(out / "samples.jsonl"), load(out / "events.jsonl"), load(out / "alarms.jsonl")
    phases: dict[str, list[dict]] = defaultdict(list)
    for s in sm:
        phases[s.get("phase") or "?"].append(s)
    names = [p for p in ORDER if p in phases] + [p for p in phases if p not in ORDER and len(phases[p]) > 30]
    blocks = [phase_block(n, phases[n], ev) for n in names]
    blocks.append(phase_block("WHOLE RUN", sm, []))
    t = text(blocks, ev, alarms)
    (out / "summary.txt").write_text(t)
    (out / "summary.json").write_text(json.dumps({"blocks": blocks, "alarms": alarms}, indent=1, default=str))
    print(t)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""How well do the TVs play the live picture? One measured condition at a time, on the real screens (owner, 1 Dec:
"I've soak tested in the past, and it's been fine for hours ... proper deep serious systematic" measurement, not a
guess). It ACTS ON THE ROOM'S SCREENS: with --live it puts the screens live (the art director picking scenes, no
sound, the room's mode untouched) for --secs and puts them back to art; without it, it only watches what is on.

    .venv/bin/python -m tools.room.tv_probe --live --secs 180 --label plain-live [--screens north-screen] [--json f]

Per screen it reports, over the window:
  renderer   frames made per second against the profile's, late frames, the degrade controller's level
  TV page    frames presented per second, dropped (count, %, per second), stalls, edge jumps, buffered ms
             (the page's own counters: getVideoPlaybackQuality, sent to the renderer as media stats), and the worst
             10 s for drops (steady or bursts?)
  kiosk      CPU busy % over the window (/proc/stat), "Atomic commit failed" lines per minute per output (sway's
             journal), the output watchdog's power-cycles, its hottest processes at mid-window
  link       ping to the kiosk's wired address during the window (median, p99, lost)
kiosk_before()/kiosk_after() are used by the karaoke soak too (the same counters over a song).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import smconfig  # noqa: E402
from tools.karaoke.evals.room_e2e import ROOM, Run, http, room_status  # noqa: E402

LIVE = {"live": {"auto": True}}
WIRED = "192.168.1.10"          # the kiosk's powerline address (deployment.yaml's comment); the stream goes this way


def kiosk_ssh(cmd: str, timeout: float = 25.0) -> str:
    k = smconfig.deployment().kiosk
    host, user = k.get("host"), k.get("user")
    if not host:
        return ""
    try:
        return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", f"{user}@{host}",
                               f"nice -n 19 sh -c '{cmd}'"], capture_output=True, text=True, timeout=timeout).stdout
    except Exception:  # noqa: BLE001
        return ""


def _cpu(line: str) -> Optional[tuple[int, int]]:
    p = line.split()
    if len(p) < 6 or p[0] != "cpu":
        return None
    v = [int(x) for x in p[1:9]]
    return sum(v), v[3] + v[4]                       # total, idle + iowait


def kiosk_before() -> dict:
    out = kiosk_ssh("head -1 /proc/stat; date +%s.%N")
    lines = out.strip().splitlines()
    return {"cpu": _cpu(lines[0]) if lines else None, "t": time.time(),
            "kiosk_t": float(lines[1]) if len(lines) > 1 else None}


def kiosk_after(before: dict) -> dict:
    """The kiosk over the window since ``before``: CPU busy %, sway's failed page flips per output, watchdog acts."""
    since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime((before.get("kiosk_t") or before["t"])))
    out = kiosk_ssh(f'head -1 /proc/stat; journalctl --user --since "{since}" 2>/dev/null | grep "Atomic commit failed" '
                    f'| grep -o "HDMI-A-[0-9]" | sort | uniq -c; echo ---; journalctl --since "{since}" 2>/dev/null '
                    f'| grep "watchdog:" | cut -c1-160', timeout=40)
    lines = out.strip().splitlines()
    cpu1 = _cpu(lines[0]) if lines else None
    mins = max(1e-6, (time.time() - before["t"]) / 60)
    busy = None
    if cpu1 and before.get("cpu"):
        dt, di = cpu1[0] - before["cpu"][0], cpu1[1] - before["cpu"][1]
        busy = round(100 * (1 - di / dt), 1) if dt > 0 else None
    flips, wd, part = {}, [], 0
    for ln in lines[1:]:
        if ln.strip() == "---":
            part = 1
        elif part == 0 and "HDMI" in ln:
            n, name = ln.split()
            flips[name] = round(int(n) / mins, 1)
        elif part == 1 and ln.strip():
            wd.append(ln.strip())
    return {"cpu_busy_pct": busy, "flip_fail_per_min": flips, "watchdog": wd, "minutes": round(mins, 2)}


def kiosk_top() -> list[str]:
    out = kiosk_ssh("top -bn1 -w 160 | sed -n 7,13p | cut -c1-110; cat /sys/class/thermal/thermal_zone0/temp; "
                    "cat /sys/class/drm/card*/gt_cur_freq_mhz 2>/dev/null | head -1")
    return [x for x in out.splitlines() if x.strip()]


class Ping(threading.Thread):
    def __init__(self, ip: str, secs: float) -> None:
        super().__init__(daemon=True)
        self.ip, self.secs, self.res = ip, secs, {}

    def run(self) -> None:
        n = int(self.secs / 0.5)
        try:
            out = subprocess.run(["ping", "-c", str(n), "-i", "0.5", "-W", "1", self.ip], capture_output=True, text=True,
                                 timeout=self.secs + 20).stdout
        except Exception:  # noqa: BLE001
            return
        t = sorted(float(x.split("time=")[1].split()[0]) for x in out.splitlines() if "time=" in x)
        if t:
            self.res = {"n": n, "lost": n - len(t), "p50": t[len(t) // 2], "p99": t[min(len(t) - 1, int(0.99 * len(t)))],
                        "max": t[-1]}


def tv_rows(slow: list[dict], screens: list[str]) -> dict:
    """Each screen's numbers over the Watch's slow samples (soak_e2e.Watch): pair by pair, so a counter that starts
    again (a new session or page) counts from its new value."""
    from tools.karaoke.evals.soak_e2e import grown, pct
    out: dict[str, Any] = {}
    for scr in screens:
        ss = [(z["t"], z["render"].get(scr)) for z in slow if z["render"].get(scr)]
        if len(ss) < 3:
            out[scr] = None
            continue
        span = ss[-1][0] - ss[0][0]
        rr = [r for _, r in ss]
        frames, late = grown(rr, lambda z: z["frames"]), grown(rr, lambda z: z["late"])

        def tv(k: str, rr=rr) -> int:
            return grown(rr, lambda z: sum((c.get(k) or 0) for c in z["tv"] if (c.get("role") or "page") == "kiosk"))
        presented, dropped = tv("presented"), tv("dropped")
        worst, i = 0.0, 0                              # the worst 10 s for drops (% of frames due)
        for j in range(len(ss)):
            while ss[j][0] - ss[i][0] > 10:
                i += 1
            if ss[j][0] - ss[i][0] >= 6:
                w = [r for _, r in ss[i:j + 1]]
                d = grown(w, lambda z: sum((c.get("dropped") or 0) for c in z["tv"] if (c.get("role") or "page") == "kiosk"))
                p = grown(w, lambda z: sum((c.get("presented") or 0) for c in z["tv"] if (c.get("role") or "page") == "kiosk"))
                if p + d > 0:
                    worst = max(worst, 100 * d / (p + d))
        buf = [c.get("buffered_ms") for r in rr for c in r["tv"] if (c.get("role") or "page") == "kiosk"
               and isinstance(c.get("buffered_ms"), (int, float))]
        out[scr] = {"secs": round(span), "target_fps": rr[-1].get("fps"), "render_fps": round(frames / span, 1),
                    "late": late, "late_pct": round(100 * late / frames, 2) if frames else None,
                    "degrade_max": max((r.get("degrade") or 0 for r in rr if isinstance(r.get("degrade"), (int, float))),
                                       default=0),
                    "tv_fps": round(presented / span, 1), "dropped": dropped,
                    "dropped_pct": round(100 * dropped / (presented + dropped), 2) if presented + dropped else None,
                    "drops_per_s": round(dropped / span, 2), "worst_10s_drop_pct": round(worst, 1),
                    "stalls": tv("stalls"), "edge_jumps": tv("edge_jumps"),
                    "buffered_ms_p50": pct(buf, 50), "buffered_ms_max": pct(buf, 100),
                    "scenes": sorted({str(r.get("scene")) for r in rr})[:12]}
    return out


def show(label: str, rows: dict, kiosk: dict, ping: dict, top: list[str]) -> None:
    print(f"\n== {label}")
    for scr, r in rows.items():
        if r is None:
            print(f"  {scr}: no live session seen")
            continue
        print(f"  {scr}: renderer {r['render_fps']}/{r['target_fps']} fps, {r['late']} late ({r['late_pct']}%), degrade max "
              f"{r['degrade_max']} | TV {r['tv_fps']} fps shown, {r['dropped']} dropped = {r['dropped_pct']}% "
              f"({r['drops_per_s']}/s; worst 10 s {r['worst_10s_drop_pct']}%), {r['stalls']} stalls, {r['edge_jumps']} "
              f"edge jumps, buffer p50 {r['buffered_ms_p50']} ms max {r['buffered_ms_max']} ms over {r['secs']} s")
    print(f"  kiosk: CPU busy {kiosk.get('cpu_busy_pct')}%, failed page flips/min {kiosk.get('flip_fail_per_min') or 0}, "
          f"watchdog {kiosk.get('watchdog') or 'quiet'}")
    if ping:
        print(f"  link ({WIRED}): ping p50 {ping['p50']} ms, p99 {ping['p99']} ms, max {ping['max']} ms, "
              f"{ping['lost']}/{ping['n']} lost")
    for ln in top:
        print(f"    {ln}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--live", action="store_true", help="put the screens live for the window, then back to art")
    ap.add_argument("--screens", nargs="*", help="default: the default room's screens")
    ap.add_argument("--secs", type=float, default=180.0)
    ap.add_argument("--settle", type=float, default=12.0, help="seconds after going live before the window starts")
    ap.add_argument("--label", default="tv")
    ap.add_argument("--json")
    a = ap.parse_args()
    from tools.karaoke.evals.soak_e2e import Watch
    dep = smconfig.deployment()
    screens = a.screens or list((smconfig.rooms(dep).get(smconfig.default_room(dep)) or {}).get("screens") or [])
    r = Run()
    was = {}
    try:
        if a.live:
            st = room_status().get("screens") or {}
            for s in screens:
                was[s] = (st.get(s) or {}).get("desired")
                code, body = http("PUT", f"{ROOM}/api/v1/screens/{s}", {"desired": LIVE})
                r.check("live", f"{s} asked live", code in (200, 202), f"HTTP {code} {str(body)[:80]}")
            ok, took = r.until(lambda: all((((room_status().get("screens") or {}).get(s) or {}).get("observed") or {})
                                           .get("phase") == "live" for s in screens), 90, 2)
            r.check("live", "screens live", bool(ok), f"{took} s")
            time.sleep(a.settle)
        w = Watch(screens).start()
        kb = kiosk_before()
        pg = Ping(WIRED, a.secs)
        pg.start()
        time.sleep(a.secs / 2)
        top = kiosk_top()
        time.sleep(a.secs / 2)
        w.stop.set()
        ka = kiosk_after(kb)
        pg.join(timeout=25)
    finally:
        if a.live:
            for s in screens:
                http("PUT", f"{ROOM}/api/v1/screens/{s}", {"desired": "art"})
    rows = tv_rows(w.slow, screens)
    show(a.label, rows, ka, pg.res, top)
    if a.json:
        Path(a.json).write_text(json.dumps({"label": a.label, "screens": rows, "kiosk": ka, "ping": pg.res, "top": top,
                                            "samples": w.slow}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("tv_probe")          # it asks the kiosk and the TVs (smconfig/devices.py)
    sys.exit(main())

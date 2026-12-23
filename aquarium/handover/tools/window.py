"""The renderer's own view of its live screens, every 3 s: python window.py [samples]"""
import json, sys, time, urllib.request

import smconfig

for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 10):
    for s in json.load(urllib.request.urlopen(smconfig.url("stream", "http") + "/api/diag", timeout=5))["sessions"]:
        w, c = s["window"], s.get("client") or {}
        print(time.strftime("%H:%M:%S"), s["screen"], w["out_fps"], "fps, new pictures", w["content_fps"], "| to the encoder ms p50", w["write_ms"]["p50"],
              "p95", w["write_ms"]["p95"], "waiting", w["encode_queue"], "| late %", w["late_pct"], "repeats", w["repeats"], "| page: in hand ms",
              c.get("buffered_ms"), "stalls", c.get("stalls"), flush=True)
    time.sleep(3)

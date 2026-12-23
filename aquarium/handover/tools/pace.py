"""Where a live aquarium loses frames, hop by hop, over about 20 s (any Python 3): python pace.py <screen>
Each line is 2 s: Unreal's frames and misses, the renderer's frames, late slots and jumps, the page's frames, drops and stalls."""
import json, sys, time, urllib.request

import smconfig

screen = sys.argv[1]
stream, reef = smconfig.url("stream", "http"), smconfig.url("aquarium", "http")


def get(url):
    return json.load(urllib.request.urlopen(url, timeout=4))


sid = [s for s in get(f"{stream}/api/sessions")["sessions"] if s["state"] == "live" and s["screen"] == screen][-1]["session"]
last = None
for _ in range(9):
    s, a = get(f"{stream}/api/sessions/{sid}"), get(f"{reef}/api/v1/status")
    scene, page = s["scene_state"], (s.get("client_stats") or [{}])[0].get("stats") or {}
    engine, view = a["engine"].get("stats") or {}, a["views"].get(screen) or {}
    now = dict(unreal=view.get("frames", 0), missed=view.get("missed", 0), sent=s["frames"], late=s["late_frames"],
               jumps=scene.get("jumps", 0), skips=scene.get("skips", 0), repeats=scene.get("repeats", 0),
               shown=page.get("presented", 0), dropped=page.get("dropped", 0), stalls=page.get("stalls", 0))
    if last:
        print(" ".join(f"{k}+{v - last[k]}" for k, v in now.items()), "| in hand: scene", scene.get("depth"), "frames, page",
              page.get("buffered_ms"), "ms | Unreal", engine.get("fps"), "fps", engine.get("gpu_ms"), "ms | world p99", a["world"].get("p99_ms"), "ms",
              flush=True)
    last = now
    time.sleep(2)

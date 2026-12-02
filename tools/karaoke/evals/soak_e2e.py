"""Karaoke under load, end to end in the real room (owner, 1 Dec: "test overall performance of e.g. a karaoke session
where songs are being downloaded, prepped and played (in north- and south- screens) simultaneously ... at lowish
volume ... enough for you to hear using the mic"). Written after the CPU throttling of 29 Nov was fixed: does the box
now carry a whole session?

It ACTS ON THE ROOM: it opens a karaoke session of its own (the owner's sessions and queues are left alone and the one
that was on is switched back to), puts the room in its karaoke mode, holds the Sonos at --volume (raised in steps,
to --max-volume at most, only if the room mic can't hear the song), plays a library song and asks for --new songs
the library doesn't have (downloaded, lyrics, vocal removed) while it plays, and plays each new one as it is ready
(--play-s each, then Next; the last to its end). Then it stops, puts the room's mode, the Sonos volume and the karaoke
session back. ~15-25 minutes. The new songs stay in the library.

    .venv/bin/python -m tools.karaoke.evals.soak_e2e [--volume 15] [--new 4] [--play-s 100] [--json out.json]

What is watched, every few seconds, all the way through:
  renderer   each live screen's session (stream_service): frames made, late frames, render ms, encode queue, the
             degrade controller's level, errors; and what each TV's page says it got (presented, dropped, stalls)
  room       room_service status: the mode, each screen's phase (live?), its answer time
  flask      /api/karaoke/now's answer time (the player, every page polls it)
  player     state, song, position (moves at real time? held? jumps nobody asked for?)
  prep       each new song's status over time (fetching, lyrics, separating, ready / failed) and how long it took
  mic        the room mic's own samples (show_service ?pcm=1): the room's level before the song and during each
             one; the share of samples lost before show_service (the kernel's drops when show-rx is starved)
  cpu        Windows' "% Processor Performance" (the CPU clock as a share of nominal: the throttling was this) and
             utility, every 15 s; WSL's load; the kernel's UDP receive-buffer drops
  gpu        utils.gpu_watch's samples over the run (logs/gpu_watch.jsonl): busy %, clocks, throttle reasons
Every check is printed PASS/FAIL with its numbers; --json writes the checks, the summary and every sample.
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

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import smconfig  # noqa: E402
from tools.karaoke.evals.room_e2e import (FLASK, ROOM, SHOW, STREAM, Run, _karaoke_mode, hold_volume, http,  # noqa: E402
                                          ping_ms, room_status, songs_of)
from tools.karaoke.evals.sonos_e2e import MicTape, Sonos  # noqa: E402

#: Songs to fetch, in order of preference: the first --new the library doesn't have yet (clean, well-known party
#: songs, so they are worth keeping for a real night).
CANDIDATES = [("ABBA", "Dancing Queen"), ("Queen", "Don't Stop Me Now"), ("The Killers", "Mr. Brightside"),
              ("Neil Diamond", "Sweet Caroline"), ("Whitney Houston", "I Wanna Dance with Somebody"),
              ("Bon Jovi", "Livin' on a Prayer"), ("Spice Girls", "Wannabe"),
              ("Kylie Minogue", "Can't Get You Out of My Head"), ("Earth, Wind & Fire", "September"),
              ("Cyndi Lauper", "Girls Just Want to Have Fun")]
HEARD_DB = 6.0                  # a song is heard when the room is this much louder than before it
PREP_LIMIT_S = 900              # a new song not ready this long after it was asked for: failed
RUN_LIMIT_S = 45 * 60


def pct(xs: list[float], p: float) -> Optional[float]:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return round(xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))], 1)


def timed(method: str, url: str, body: Any = None, timeout: float = 20.0) -> tuple[int, Any, float]:
    t = time.time()
    code, out = http(method, url, body, timeout=timeout)
    return code, out, round((time.time() - t) * 1000, 1)


def udp_counters() -> dict:
    try:
        lines = [x.split() for x in Path("/proc/net/snmp").read_text().splitlines() if x.startswith("Udp:")]
        return {k: int(v) for k, v in zip(lines[0][1:], lines[1][1:])}
    except Exception:  # noqa: BLE001
        return {}


def win_cpu() -> Optional[dict]:
    """Windows' CPU counters (one powershell call, ~1-2 s): perf = clock as a % of nominal (100 = nominal, more
    with boost; the throttle showed as far under), util, time."""
    ps = ("$c = Get-Counter '\\Processor Information(_Total)\\% Processor Performance',"
          "'\\Processor Information(_Total)\\% Processor Utility','\\Processor Information(_Total)\\% Processor Time';"
          "($c.CounterSamples | ForEach-Object { [math]::Round($_.CookedValue,1) }) -join ','")
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             timeout=20).stdout.strip().splitlines()[-1]
        perf, util, tm = (float(x) for x in out.split(","))
        return {"t": round(time.time(), 1), "perf": perf, "util": util, "time": tm}
    except Exception:  # noqa: BLE001
        return None


class Watch:
    """Samples everything in the module docstring on its own threads until stopped."""

    def __init__(self, screens: list[str]) -> None:
        self.screens = screens
        self.stop = threading.Event()
        self.fast: list[dict] = []        # every ~1 s: flask /now
        self.slow: list[dict] = []        # every ~3 s: room, renderer, udp, load
        self.songs: list[dict] = []       # every ~5 s: song statuses
        self.cpu: list[dict] = []         # every ~15 s: Windows counters
        self.lock = threading.Lock()

    def start(self) -> "Watch":
        for fn in (self._fast, self._slow, self._songs, self._cpu):
            threading.Thread(target=fn, daemon=True).start()
        return self

    def _every(self, s: float, fn) -> None:
        while not self.stop.is_set():
            t = time.time()
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                print(f"  (watch: {type(e).__name__}: {e})", flush=True)
            self.stop.wait(max(0.0, s - (time.time() - t)))

    def _fast(self) -> None:
        def one():
            code, n, ms = timed("GET", f"{FLASK}/api/karaoke/now", timeout=10)
            p = (n or {}).get("player") or {}
            t = time.time()
            pos = None                                   # the song's position now, as every page works it out
            if isinstance(p.get("pos_s"), (int, float)) and isinstance(p.get("at"), (int, float)):
                pos = float(p["pos_s"]) + (max(0.0, t - float(p["at"])) if p.get("state") == "playing"
                                            and not p.get("held") else 0.0)
            with self.lock:
                self.fast.append({"t": round(t, 2), "code": code, "ms": ms, "state": p.get("state"),
                                  "song": p.get("song_id"), "pos": pos, "rev": p.get("rev"),
                                  "held": p.get("held")})
        self._every(1.0, one)

    def _slow(self) -> None:
        def one():
            code, st, ms = timed("GET", f"{ROOM}/api/v1/status", timeout=20)
            sc = (st or {}).get("screens") or {}
            phases = {k: ((sc.get(k) or {}).get("observed") or {}).get("phase") for k in self.screens}
            scode, ss, sms = timed("GET", f"{STREAM}/api/sessions", timeout=10)
            rend = {}
            for s in (ss or {}).get("sessions") or []:
                if s.get("screen") not in self.screens or s.get("state") == "ended":
                    continue
                cl = [c.get("stats") or {} for c in s.get("client_stats") or []]
                dg = s.get("degrade") or {}
                rend[s["screen"]] = {
                    "state": s.get("state"), "frames": s.get("frames"), "late": s.get("late_frames"),
                    "render_ms": s.get("render_ms"), "encode_queue": s.get("encode_queue"), "fps": s.get("fps"),
                    "error": s.get("error"), "degrade": dg.get("level") if isinstance(dg, dict) else dg,
                    "degrade_text": dg.get("text") if isinstance(dg, dict) else None,
                    "plugin_errors": s.get("plugin_errors"), "slow_trips": s.get("slow_trips"),
                    "scene": s.get("current_scene"),
                    "tv": [{k: c.get(k) for k in ("presented", "dropped", "stalls", "edge_jumps", "buffered_ms", "role")}
                           for c in cl]}
            try:
                load = float(Path("/proc/loadavg").read_text().split()[0])
            except Exception:  # noqa: BLE001
                load = None
            with self.lock:
                self.slow.append({"t": round(time.time(), 2), "room_code": code, "room_ms": ms,
                                  "mode": ((st or {}).get("mode") or {}).get("current"), "phases": phases,
                                  "stream_code": scode, "stream_ms": sms, "render": rend, "udp": udp_counters(),
                                  "load": load})
        self._every(3.0, one)

    def _songs(self) -> None:
        def one():
            code, ks = http("GET", f"{FLASK}/api/karaoke/state", timeout=15)
            s = songs_of(ks or {})
            with self.lock:
                self.songs.append({"t": round(time.time(), 2),
                                   "s": {i: [x.get("status"), x.get("detail"), x.get("error")] for i, x in s.items()}})
        self._every(5.0, one)

    def _cpu(self) -> None:
        def one():
            c = win_cpu()
            if c:
                with self.lock:
                    self.cpu.append(c)
        self._every(15.0, one)


def gpu_samples(t1: float, t2: float) -> list[dict]:
    f = smconfig.REPO_ROOT / "logs" / "gpu_watch.jsonl"
    out = []
    try:
        with f.open() as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if t1 <= (o.get("t") or 0) <= t2:
                    out.append(o)
    except OSError:
        pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--volume", type=int, default=15, help="the Sonos volume to start at (owner, 1 Dec: ~15)")
    ap.add_argument("--max-volume", type=int, default=25, help="raised in steps of 4 to this at most, only if the "
                                                                "room mic can't hear the song")
    ap.add_argument("--new", type=int, default=4, help="songs to download and prepare while singing")
    ap.add_argument("--play-s", type=float, default=100.0, help="each song plays this long, then Next (the last: "
                                                                 "to its end)")
    ap.add_argument("--pool", help="a JSON file of [artist, title] pairs to ask for (default: CANDIDATES)")
    ap.add_argument("--json")
    a = ap.parse_args()
    r = Run()
    from smsound.outputs import room_mic, room_of, sonos_zones
    dep = smconfig.deployment()
    t_start = time.time()
    summary: dict[str, Any] = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}

    # 0. ready -------------------------------------------------------------------------------------------------------
    print("0. ready", flush=True)
    for name, url in (("flask", f"{FLASK}/api/health"), ("room", f"{ROOM}/healthz"), ("stream", f"{STREAM}/healthz"),
                      ("show", f"{SHOW}/healthz")):
        code, _ = http("GET", url, timeout=10)
        r.check("ready", f"{name} answers", code == 200, f"HTTP {code}")
    code, ks = http("GET", f"{FLASK}/api/karaoke/state", timeout=20)
    ks = ks or {}
    out = (ks.get("settings") or {}).get("output") or ""
    if not r.check("ready", "the karaoke output is a Sonos", out.startswith("sonos:"), out):
        return finish(r, a, summary, None)
    zone = out.split(":", 1)[1]
    room_id = room_of(out) or smconfig.default_room(dep)
    screens = list((smconfig.rooms(dep).get(room_id) or {}).get("screens") or [])
    ip = (sonos_zones().get(zone) or {}).get("ip")
    rtt, lost = ping_ms(ip) if ip else (None, 5)
    r.check("ready", "Sonos reachable", rtt is not None and lost <= 1, f"{ip}: {rtt} ms, {lost}/5 lost")
    sonos = Sonos(ip) if ip else None
    session_before = (ks.get("session") or {}).get("id")
    st = room_status()
    mode_before = (st.get("mode") or {}).get("current")
    vol_before = ((((st.get("subsystems") or {}).get("sonos") or {}).get("believed") or {}).get(f"{zone}.volume"))
    r.check("ready", "room mode known", bool(mode_before), f"{mode_before}; screens {', '.join(screens)}")
    summary.update(room=room_id, screens=screens, zone=zone, mode_before=mode_before, volume_before=vol_before)
    lib = songs_of(ks)
    have = {(str(s.get("artist") or "").lower(), str(s.get("title") or "").lower()) for s in lib.values()}
    first = max((s for s in lib.values() if s.get("status") == "ready" and not s.get("test_clicks")), key=lambda s: s.get("audio_s") or 0,
                default=None)
    if not r.check("ready", "a ready library song to start on", first is not None,
                   f"{(first or {}).get('artist')} - {(first or {}).get('title')}"):
        return finish(r, a, summary, None)

    mic = room_mic(room_id)
    tape = MicTape(mic).start()
    cpu0 = [c for c in (win_cpu(), win_cpu()) if c]
    summary["cpu_idle"] = cpu0
    w = Watch(screens).start()
    session_id = None
    played: list[dict] = []
    new_ids: dict[str, dict] = {}
    volume = a.volume
    t_load = t_unload = time.time()
    quiet: Optional[float] = None
    try:
        # 1. a session of its own, the room in karaoke, the volume held --------------------------------------------
        print("1. session, mode, volume", flush=True)
        if (ks.get("player") or {}).get("state") in ("playing", "paused"):
            http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
            time.sleep(3)
        code, body = http("POST", f"{FLASK}/api/karaoke/session",
                          {"op": "new", "name": f"Overnight test {time.strftime('%d %b %H:%M')}"})
        session_id = ((body or {}).get("session") or {}).get("id")
        r.check("session", "a test session of its own", code == 200 and bool(session_id), f"HTTP {code} {session_id}")
        pre = tape.level_db(time.time() - 5, time.time() - 0.5)   # the room before the mode (no background music)
        mode = _karaoke_mode()
        if mode_before != mode:
            code, _ = http("PUT", f"{ROOM}/api/v1/mode", {"mode": mode, "source": "e2e:soak"}, timeout=20)
        m, took = r.until(lambda: (lambda x: x if x.get("current") == mode and not x.get("transition") else None)(
            room_status().get("mode") or {}), 150, 2)
        r.check("mode", f"room switched into {mode}", bool(m), f"{took} s", seconds=took)
        if not hold_volume(r, zone, volume, "mode", "e2e:soak"):
            raise RuntimeError(f"the Sonos isn't at volume {volume}: not playing")
        time.sleep(2)
        quiet = tape.level_db(time.time() - 6, time.time() - 0.5)
        if pre is not None and (quiet is None or pre < quiet):
            quiet = pre                                # the mode's background music may be on by now (by design)
        r.check("mode", "room mic sending", quiet is not None,
                f"room before the song {quiet} dB (mic {mic}; {tape.error or 'connected'})", quiet_db=quiet)
        summary["quiet_db"] = quiet

        # 2. sing one, ask for the new ones at once ----------------------------------------------------------------
        print("2. play a library song, ask for new ones", flush=True)
        t_load = time.time()
        code, body = http("POST", f"{FLASK}/api/karaoke/requests",
                          {"artist": first["artist"], "title": first["title"], "duration": first.get("duration"),
                           "queue": "now"})
        r.check("play", f"play {first['title']}", code == 200, f"HTTP {code} {str(body)[:100]}")
        pool = CANDIDATES
        if a.pool:                                       # [[artist, title], ...]: songs not in the library yet
            pool = [tuple(x) for x in json.loads(Path(a.pool).expanduser().read_text())]
        for artist, title in pool:
            if len(new_ids) >= a.new:
                break
            if (artist.lower(), title.lower()) in have:
                continue
            code, res, ms = timed("GET", f"{FLASK}/api/karaoke/search?q={urlq(artist + ' ' + title)}&limit=5")
            # the act itself, not a cover or a duet re-record that names it (1 Dec: "Calum Scott & Whitney Houston")
            row = next((x for x in (res or {}).get("results") or []
                        if str(x.get("artist") or "").lower().strip() == artist.lower()
                        and str(x.get("title") or "").lower().startswith(title.lower()[:12])
                        and not x.get("have")), None)
            if row is None:
                print(f"  (search: {artist} - {title}: nothing new, HTTP {code})", flush=True)
                continue
            code, body = http("POST", f"{FLASK}/api/karaoke/requests", {**row, "queue": True})
            sid = (body or {}).get("song_id")
            if code == 200 and sid and not (body or {}).get("existing"):
                new_ids[sid] = {"artist": row.get("artist"), "title": row.get("title"), "asked": time.time(),
                                "search_ms": ms}
                print(f"  asked for {row.get('artist')} - {row.get('title')} ({sid}); search {ms:.0f} ms", flush=True)
        r.check("prep", f"{a.new} new songs asked for", len(new_ids) == a.new,
                ", ".join(f"{v['artist']} - {v['title']}" for v in new_ids.values()))

        # 3. sing through: each song --play-s, then Next once the next is ready -------------------------------------
        print("3. sing through while the new songs are prepared", flush=True)
        cur, cur_t, raised = None, 0.0, False
        while time.time() - t_load < RUN_LIMIT_S:
            p = (http("GET", f"{FLASK}/api/karaoke/now")[1] or {}).get("player") or {}
            sid, state = p.get("song_id"), p.get("state")
            lib = songs_of(http("GET", f"{FLASK}/api/karaoke/state", timeout=15)[1] or {})
            for i, v in new_ids.items():
                s = lib.get(i) or {}
                if "done" not in v and s.get("status") in ("ready", "failed"):
                    v.update(done=time.time(), status=s.get("status"), error=s.get("error"),
                             prep_s=round(time.time() - v["asked"]))
                    print(f"  {v['title']}: {s.get('status')} after {v['prep_s']} s {s.get('error') or ''}",
                          flush=True)
            if state == "playing" and sid != cur:
                if cur is not None:
                    end_song(played[-1], tape)
                cur, cur_t = sid, time.time()
                played.append({"id": sid, "title": (lib.get(sid) or {}).get("title"), "start": cur_t, "volume": volume,
                               "while_preparing": sorted(v["title"] for v in new_ids.values() if "done" not in v)})
                print(f"  on: {played[-1]['title']} (being prepared meanwhile: "
                      f"{', '.join(played[-1]['while_preparing']) or 'nothing'})", flush=True)
            # the room hears it? (once, 15 s into the first song: raise the volume in steps if it doesn't)
            if cur and not raised and time.time() - cur_t > 15:
                lv = tape.level_db(time.time() - 10, time.time() - 0.5)
                while (lv is None or quiet is None or lv - quiet < HEARD_DB) and volume + 4 <= a.max_volume:
                    volume += 4
                    print(f"  the mic hears {lv} dB over {quiet} dB before: volume up to {volume}", flush=True)
                    hold_volume(r, zone, volume, "play", "e2e:soak")
                    time.sleep(8)
                    lv = tape.level_db(time.time() - 6, time.time() - 0.5)
                raised = True
                summary["volume"] = volume
                played[-1]["volume"] = volume
            ready_next = any((lib.get(i) or {}).get("status") == "ready" and not any(x["id"] == i for x in played)
                             for i in new_ids)
            all_done = all("done" in v for v in new_ids.values())
            if cur and state == "playing" and time.time() - cur_t >= a.play_s and ready_next:
                http("POST", f"{FLASK}/api/karaoke/player", {"action": "next"})
                time.sleep(2)
                continue
            if all_done and not ready_next and state != "playing" and played:
                break                                    # everything prepared has been sung to its end
            if all_done and not ready_next and cur and state == "playing" and \
                    time.time() - cur_t >= max(a.play_s, 150):
                break                                    # the last song: long enough
            time.sleep(2)
        if played and "end" not in played[-1]:
            end_song(played[-1], tape)
        t_unload = time.time()
    except RuntimeError as e:
        print(f"  stopped: {e}", flush=True)
        t_unload = time.time()
    finally:
        # 4. stop and put everything back ------------------------------------------------------------------------
        print("4. stop, put the room back", flush=True)
        http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
        time.sleep(3)
        w.stop.set()
        tape.stop.set()
        if mode_before and mode_before != _karaoke_mode():
            http("PUT", f"{ROOM}/api/v1/mode", {"mode": mode_before, "source": "e2e:soak"}, timeout=20)
            m, took = r.until(lambda: (lambda x: x if x.get("current") == mode_before and not x.get("transition")
                                       else None)(room_status().get("mode") or {}), 150, 2)
            r.check("leave", f"back to {mode_before}", bool(m), f"{took} s")
        if isinstance(vol_before, (int, float)):
            http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {f"sonos.{zone}.volume": int(vol_before)},
                                                        "source": "e2e:soak"})
        if session_before:
            code, _ = http("POST", f"{FLASK}/api/karaoke/session", {"op": "switch", "id": session_before})
            r.check("leave", "the karaoke session that was on is back", code == 200, f"HTTP {code}")
        if session_id:
            http("POST", f"{FLASK}/api/karaoke/session", {"op": "delete", "id": session_id})

    # 5. judge ---------------------------------------------------------------------------------------------------------
    print("5. judge", flush=True)
    judge(r, a, w, tape, played, new_ids, summary, t_load, t_unload, screens, quiet, cpu0)
    summary["sonos_read"] = sonos.read() if sonos else None
    return finish(r, a, summary, w)


def end_song(x: dict, tape: MicTape) -> None:
    """A song's end: its window, and the room mic's level over it now (the tape keeps only its newest minutes)."""
    x["end"] = time.time()
    a1, a2 = x["start"] + 8, x["end"] - 2
    if a2 - a1 >= 10:
        x["mic_db"], x["mic_cover"] = tape.level_db(a1, a2), tape.coverage(a1, a2)


def grown(samples: list, key) -> int:
    """A counter's growth over samples, pair by pair (a counter that starts again counts from its new value)."""
    vals = [key(z) for z in samples]
    return sum(delta(b, a) for a, b in zip(vals, vals[1:]))


def delta(new: Any, old: Any) -> int:
    """A counter's growth; a counter that went down started again (a new session or page): its own value."""
    n, o = int(new or 0), int(old or 0)
    return n - o if n >= o else n


def urlq(s: str) -> str:
    import urllib.parse
    return urllib.parse.quote(s)


def judge(r: Run, a: Any, w: Watch, tape: MicTape, played: list, new_ids: dict, summary: dict, t1: float, t2: float,
          screens: list[str], quiet: Optional[float], cpu0: list) -> None:
    # prep
    for i, v in new_ids.items():
        r.check("prep", f"{v['title']} prepared", v.get("status") == "ready" and v.get("prep_s", 1e9) <= PREP_LIMIT_S,
                f"{v.get('status') or 'not finished'} after {v.get('prep_s', round(time.time() - v['asked']))} s "
                f"{v.get('error') or ''}".strip(), seconds=v.get("prep_s"))
    summary["prep"] = [{k: v.get(k) for k in ("artist", "title", "status", "prep_s", "error")} for v in new_ids.values()]
    stages: dict[str, dict] = {}
    for snap in w.songs:                                  # first time each new song was seen in each status
        for i, (status, _detail, _err) in snap["s"].items():
            if i in new_ids:
                stages.setdefault(i, {}).setdefault(status, round(snap["t"] - new_ids[i]["asked"]))
    for i, v in new_ids.items():
        v["stages"] = stages.get(i, {})
    summary["prep_stages"] = {new_ids[i]["title"]: s for i, s in stages.items()}
    played_new = [x for x in played if x["id"] in new_ids]
    r.check("play", "new songs sung as they became ready", len(played_new) >= min(2, len(new_ids)),
            f"{len(played_new)} of {len(new_ids)}: " + ", ".join(x["title"] or "?" for x in played_new))
    sung_while = [x for x in played if x["while_preparing"]]
    r.check("load", "songs sung while others were being prepared", bool(sung_while),
            f"{len(sung_while)} songs: " + "; ".join(f"{x['title']} over {', '.join(x['while_preparing'])}"
                                                    for x in sung_while)[:300])

    # each song: the player, the room mic, both screens live, the renderer, the TVs
    rows = []
    for x in played:
        a1, a2 = x["start"] + 8, x["end"] - 2
        if a2 - a1 < 10:
            continue
        lv = x.get("mic_db") if "mic_db" in x else tape.level_db(a1, a2)
        cover = x.get("mic_cover") if "mic_cover" in x else tape.coverage(a1, a2)
        cover = cover or 0.0
        fast = [f for f in w.fast if a1 <= f["t"] <= a2]
        slow = [s for s in w.slow if a1 <= s["t"] <= a2]
        pos = [(f["t"], f["pos"]) for f in fast if f["state"] == "playing" and f["song"] == x["id"]
               and f["pos"] is not None]
        rate = ((pos[-1][1] - pos[0][1]) / (pos[-1][0] - pos[0][0])) if len(pos) > 5 and pos[-1][0] > pos[0][0] else None
        jumps = sum(1 for (ta, pa), (tb, pb) in zip(pos, pos[1:]) if abs((pb - pa) - (tb - ta)) > 0.5)
        revs = len({f["rev"] for f in fast if f["song"] == x["id"]})
        live = {s: (sum(1 for z in slow if z["phases"].get(s) == "live") / len(slow)) if slow else 0 for s in screens}
        row = {"title": x["title"], "volume": x["volume"], "secs": round(a2 - a1), "mic_db": lv,
               "mic_cover": round(cover, 3), "rate": None if rate is None else round(rate, 3), "jumps": jumps,
               "revs": revs, "live": {k: round(v, 2) for k, v in live.items()}, "render": {}}
        for scr in screens:
            ss = [z["render"].get(scr) for z in slow if z["render"].get(scr)]
            if len(ss) < 2:
                row["render"][scr] = None
                continue
            f1 = ss[-1]
            # pair by pair (a session or page that starts again mid-song counts from its new value)
            frames = grown(ss, lambda z: z["frames"])
            late = grown(ss, lambda z: z["late"])
            span = slow[-1]["t"] - slow[0]["t"]
            roles = sorted({c.get("role") or "page" for z in ss for c in z["tv"]})
            tv = [{"role": role, **{k: grown(ss, lambda z, k=k, role=role: sum(
                      (c.get(k) or 0) for c in z["tv"] if (c.get("role") or "page") == role))
                  for k in ("presented", "dropped", "stalls", "edge_jumps")}} for role in roles]
            row["render"][scr] = {
                "fps": round(frames / span, 1) if span > 0 else None, "target_fps": f1.get("fps"),
                "late": late, "late_pct": round(100 * late / frames, 2) if frames > 0 else None,
                "render_ms_p95": pct([z.get("render_ms") for z in ss if isinstance(z.get("render_ms"), (int, float))], 95),
                "encode_queue_max": max((z.get("encode_queue") or 0 for z in ss), default=None),
                "degrade_max": max((z.get("degrade") or 0 for z in ss if isinstance(z.get("degrade"), (int, float))),
                                   default=None),
                "errors": sorted({str(z.get("error")) for z in ss if z.get("error")}),
                "plugin_errors": grown(ss, lambda z: z.get("plugin_errors")),
                "tv": tv}
        rows.append(row)
        heard = lv is not None and quiet is not None and lv - quiet >= HEARD_DB
        r.check("song", f"{x['title']}: the room mic hears it", heard,
                f"{lv} dB vs {quiet} dB before (volume {x['volume']}; mic covers {cover:.0%})")
        r.check("song", f"{x['title']}: the player's clock runs true", rate is not None and abs(rate - 1) <= 0.02
                and jumps == 0, f"rate {row['rate']}, {jumps} jumps, {revs} player revs")
        r.check("song", f"{x['title']}: both screens live", all(v >= 0.95 for v in live.values()),
                ", ".join(f"{k} {v:.0%}" for k, v in live.items()))
        for scr, rd in row["render"].items():
            if rd is None:
                r.check("song", f"{x['title']}: {scr} renders", False, "no live session seen")
                continue
            tgt = rd["target_fps"] or 0
            ok = (rd["fps"] or 0) >= 0.95 * tgt and (rd["late_pct"] or 0) <= 1.0 and not rd["errors"]
            r.check("song", f"{x['title']}: {scr} renders on time", ok,
                    f"{rd['fps']}/{tgt} fps, {rd['late']} late ({rd['late_pct']}%), render p95 {rd['render_ms_p95']} ms,"
                    f" encode queue max {rd['encode_queue_max']}, degrade max {rd['degrade_max']}"
                    + (f", errors {rd['errors']}" if rd["errors"] else ""))
            kiosk = [c for c in rd["tv"] if c.get("role") in ("page", "kiosk")]
            presented = sum(c["presented"] for c in kiosk)
            dropped = sum(c["dropped"] for c in kiosk)
            stalls = sum(c["stalls"] for c in kiosk)
            r.check("song", f"{x['title']}: {scr} TV plays it smoothly", bool(kiosk) and presented > 0 and
                    dropped <= 0.01 * max(1, presented) and stalls == 0,
                    f"{len(kiosk)} TV page(s): {presented} frames shown, {dropped} dropped, {stalls} stalls, "
                    f"{sum(c['edge_jumps'] for c in kiosk)} edge jumps")
    summary["songs"] = rows

    # the whole run: responsiveness, the mic's losses, the CPU, the GPU
    fast = [f for f in w.fast if t1 <= f["t"] <= t2]
    slow = [s for s in w.slow if t1 <= s["t"] <= t2]
    fl = [f["ms"] for f in fast if f["code"] == 200]
    rl = [s["room_ms"] for s in slow if s["room_code"] == 200]
    fail_f = sum(1 for f in fast if f["code"] != 200)
    fail_r = sum(1 for s in slow if s["room_code"] != 200)
    summary["flask_now_ms"] = {"p50": pct(fl, 50), "p95": pct(fl, 95), "max": pct(fl, 100), "n": len(fl), "failed": fail_f}
    summary["room_status_ms"] = {"p50": pct(rl, 50), "p95": pct(rl, 95), "max": pct(rl, 100), "n": len(rl),
                                 "failed": fail_r}
    r.check("load", "Flask answers the player quickly", bool(fl) and pct(fl, 95) <= 500 and pct(fl, 100) <= 3000
            and fail_f == 0, json.dumps(summary["flask_now_ms"]))
    r.check("load", "room_service answers quickly", bool(rl) and pct(rl, 95) <= 1500 and pct(rl, 100) <= 6000
            and fail_r == 0, json.dumps(summary["room_status_ms"]))
    if len(slow) >= 2 and slow[0]["udp"] and slow[-1]["udp"]:
        d = {k: slow[-1]["udp"].get(k, 0) - slow[0]["udp"].get(k, 0) for k in ("InDatagrams", "RcvbufErrors",
                                                                                 "InErrors")}
        summary["udp"] = d
        share = d["RcvbufErrors"] / max(1, d["InDatagrams"] + d["RcvbufErrors"])
        r.check("load", "kernel drops few UDP packets (the mic, the show bus)", share <= 0.01,
                f"{d['RcvbufErrors']} dropped of {d['InDatagrams'] + d['RcvbufErrors']} ({share:.2%})")
    lost = tape.lost_n / max(1, tape.sr) if tape.sr else None
    span = max(1.0, t2 - t1)
    summary["mic_lost_s"] = round(lost, 1) if lost is not None else None
    r.check("load", "room mic samples arrive", lost is not None and lost / span <= 0.02,
            f"{lost:.1f} s of {span:.0f} s lost before show_service ({lost / span:.1%}), {tape.gaps} feed gaps")
    loads = [s["load"] for s in slow if s["load"] is not None]
    summary["wsl_load"] = {"p50": pct(loads, 50), "max": pct(loads, 100)}
    cpu = [c for c in w.cpu if t1 <= c["t"] <= t2]
    perf = [c["perf"] for c in cpu]
    summary["win_cpu"] = {"perf_min": pct(perf, 0), "perf_p50": pct(perf, 50), "perf_max": pct(perf, 100),
                          "util_p50": pct([c["util"] for c in cpu], 50), "util_max": pct([c["util"] for c in cpu], 100),
                          "n": len(cpu), "idle_before": cpu0}
    r.check("load", "CPU not throttled (Windows % Processor Performance)", bool(perf) and min(perf) >= 60,
            f"min {pct(perf, 0)}%, median {pct(perf, 50)}%, max {pct(perf, 100)}% of nominal over {len(perf)} reads; "
            f"utility median {summary['win_cpu']['util_p50']}%, max {summary['win_cpu']['util_max']}%")
    g = gpu_samples(t1, t2)
    if g:
        util = [x["gpu"]["util"] for x in g if (x.get("gpu") or {}).get("util") is not None]
        thr = sorted({t for x in g for t in (x.get("gpu") or {}).get("thr") or []})
        temp = [x["gpu"]["temp"] for x in g if (x.get("gpu") or {}).get("temp") is not None]
        rend = [sum((v or {}).get("pct") or 0 for v in (x.get("render") or {}).values()) for x in g]
        jobs: dict[str, list] = {}
        for x in g:
            for j in x.get("jobs") or []:
                jobs.setdefault(j["l"], []).append(j.get("cpu") or 0)
        summary["gpu"] = {"util_p50": pct(util, 50), "util_p95": pct(util, 95), "temp_max": pct(temp, 100),
                          "throttle_reasons": thr, "renderer_pct_p95": pct(rend, 95), "samples": len(g),
                          "cpu_by_job_p95": {k: pct(v, 95) for k, v in sorted(jobs.items(), key=lambda kv: -max(kv[1]))[:10]}}
        print(f"  gpu (desktop card): busy median {pct(util, 50)}%, p95 {pct(util, 95)}%, max temp {pct(temp, 100)} C, "
              f"throttle reasons {thr or 'none'}", flush=True)


def finish(r: Run, a: Any, summary: dict, w: Optional[Watch]) -> int:
    bad = [c for c in r.checks if not c["ok"]]
    print(f"\n{len(r.checks) - len(bad)}/{len(r.checks)} checks passed in {round(time.time() - r.t0)} s", flush=True)
    for c in bad:
        print(f"  FAIL {c['step']}: {c['check']}: {c['detail']}")
    if a.json:
        doc = {"checks": r.checks, "summary": summary}
        if w is not None:
            doc["samples"] = {"fast": w.fast, "slow": w.slow, "songs": w.songs, "cpu": w.cpu}
        Path(a.json).write_text(json.dumps(doc, indent=1, default=str))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

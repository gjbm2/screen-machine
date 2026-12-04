"""evening_soak: a whole evening in the drawing room, compressed, with everything measured (owner, 3 Dec: "design and
run a soak test for overnight tonight in the room with music low (e.g. sonos no higher than 10) which steps through
each part of a complex evening of use ... when it's well-loaded (midi decoding, live rendering)").

It ACTS ON THE ROOM: modes, both TVs, the Sonos (never above --volume), the Music player (piano pieces as the
pianist), a karaoke session with new songs prepared while one plays, Record session all the way through.

    .venv/bin/python -m tools.room.evening_soak [--volume 10] [--quick] [--no-karaoke] [--out DIR]

The evening (minutes; --quick: about 1.5 each, no karaoke):
  baseline     Normal, nothing live                                                       4
  event        Event, dinner music on the Sonos, lights at the dinner feel, Auto on      20
  set-1        the player plays Chopin, MIDI only: Auto goes to Piano, the dinner music   22
               pauses; the player stops: Auto goes back to Event, the music carries on
  interval-1   Event                                                                      8
  set-2        the player plays jazz on the Sonos (the mic hears a piano): Auto to Piano  22
  interval-2   Event, dinner music started again                                          8
  set-3        Party piano by hand, the player plays the Virtuoso list on the Sonos      25
  party        Party, pop on the Sonos, both TVs live at the party feel                  35
  karaoke      tools.karaoke.evals.soak_e2e: a song plays, 3 new ones are prepared      ~25
  disco        Disco                                                                     20
  guest        mode tiles pressed in quick succession (8 switches, 15 s apart)            3
  party-2      Party again                                                               15
  wind-down    Event, then Normal; Record session stopped and fetched                    10

Sampled all the way through into <out>/samples.jsonl (one JSON line each, flushed):
  slow 5 s    room (answer time, mode, each screen's phase, the Sonos), renderer sessions (frames, late, degrade,
              what each TV's page presented / dropped / stalled), UDP drops, load
  gpu 10 s    both GPUs: temperature, fan, power, clock, busy %, throttle reasons (nvidia-smi)
  win 30 s    Windows: % Processor Performance (the clock as a share of nominal: throttling shows here), frequency
  show 15 s   show_service: mic stream loss, DSP times, errors, Auto, the player, the recording; the renderer's diag
  kiosk 120 s the TV box: temperature, its busiest processes; and per phase its CPU, failed page flips, watchdog acts
<out>/events.jsonl holds every phase, switch and alarm; <out>/alarms.jsonl the alarms alone (the watcher reads it).
Control files in <out>: "hold" pauses between phases (at most 30 min), "skip" ends the current phase now.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.karaoke.evals.room_e2e import FLASK, ROOM, SHOW, STREAM, http  # noqa: E402
import smconfig  # noqa: E402
from tools.room.tv_probe import WIRED, kiosk_after, kiosk_before, kiosk_top  # noqa: E402

SRC = "evening-soak"
ZONE = "drawing-room"
SCREENS = ["north-screen", "south-screen"]
VOL = f"sonos.{ZONE}.volume"
PLAY = f"sonos.{ZONE}.playback"
HAZER = "plug.smart-plug-hazer"
SKIP = [VOL, HAZER]            # the volume stays where the test holds it; no haze at night
# Streamed playlists only: "Polite Dinner (Romantic Piano)" is 82 files on another PC's share (not reachable at night:
# the Sonos skipped through them for 18 s and played the one streamed track, rehearsal 4 Dec)
DINNER = [{"sonos_playlist": "Easy"}, {"sonos_playlist": "Soundscape"}]
PARTY = [{"spotify_link": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"}, {"sonos_playlist": "Steel guitar"}]
GPU_Q = ("index,temperature.gpu,fan.speed,utilization.gpu,power.draw,clocks.sm,pstate,clocks_event_reasons.active,"
         "memory.used,utilization.encoder,utilization.decoder")


def fine_findings(rows: list[dict], quiet_db: float = -70.0) -> dict:
    """What the close look saw: volume and state changes, the position falling behind the clock while PLAYING, the
    mic going quiet for 3 s or more while the Sonos says PLAYING, and slow answers."""
    if not rows:
        return {"samples": 0}
    t0 = rows[0]["t"]
    rel = lambda r: round(r["t"] - t0, 1)
    vols, states, lags, quiets = [], [], [], []
    last_v = last_s = None
    anchor = q0 = None
    playing_since = None
    for r in rows:
        if "error" in r:
            continue
        if r["vol"] != last_v:
            vols.append([rel(r), r["vol"]])
            last_v = r["vol"]
        key = (r["state"], r["uri"])
        if key != last_s:
            states.append([rel(r), r["state"], r["uri"][-14:]])
            last_s, anchor = key, None
            playing_since = r["t"] if r["state"] == "PLAYING" else None
        if r["state"] == "PLAYING" and r.get("pos") is not None:
            if anchor is None:
                anchor = (r["t"], r["pos"])
            else:
                lag = (r["t"] - anchor[0]) - (r["pos"] - anchor[1])
                if lag > 2.5:
                    lags.append([rel(r), round(lag, 1)])
                    anchor = (r["t"], r["pos"])
        if "mic" in r and r["mic"] is not None:
            silent = (r["state"] == "PLAYING" and playing_since is not None and r["t"] - playing_since > 6
                      and r["mic"] <= quiet_db and r["vol"] > 0)
            if silent and q0 is None:
                q0 = r["t"]
            elif not silent and q0 is not None:
                if r["t"] - q0 >= 3.0:
                    quiets.append([round(q0 - t0, 1), round(r["t"] - q0, 1)])
                q0 = None
    ms = sorted(r["ms"] for r in rows)
    mic = sorted(r["mic"] for r in rows if r.get("mic") is not None and r.get("state") == "PLAYING")
    return {"samples": len(rows), "seconds": round(rows[-1]["t"] - t0), "volume_changes": vols[:40],
            "state_changes": states[:60], "position_fell_behind": lags[:20], "quiet_while_playing": quiets[:20],
            "answer_ms": {"p50": ms[len(ms) // 2], "p95": ms[int(len(ms) * 0.95)], "max": ms[-1]},
            "slow_answers_over_2s": sum(1 for x in ms if x >= 2000), "errors": sum(1 for r in rows if "error" in r),
            "mic_db_while_playing": ({"p10": mic[len(mic) // 10], "p50": mic[len(mic) // 2]} if mic else None)}


class Soak:
    def __init__(self, out: Path, volume: int, quick: bool) -> None:
        self.out, self.volume, self.quick = out, volume, quick
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.f_samples = open(out / "samples.jsonl", "a", buffering=1)
        self.f_events = open(out / "events.jsonl", "a", buffering=1)
        self.f_alarms = open(out / "alarms.jsonl", "a", buffering=1)
        self.phase = "start"
        self.expect_live: Optional[bool] = None     # the TVs should be live (True), on art (False), either (None)
        self.expect_since = time.time()
        self.alarmed: dict[str, float] = {}
        self.bad_since: dict[str, float] = {}
        self.vol_over = 0
        self.vol_over_s = 0.0
        self.vol_peak = 0
        self.guard_off = False                       # only while the clean-up puts a mode's own volume back, paused
        self.guard_told = 0.0
        self.last: dict[str, Any] = {}
        self._sonos_lock = threading.Lock()
        self._sonos_dev = None
        self._sonos_at, self._sonos_last = 0.0, {}

    # -- writing ---------------------------------------------------------------------------------------------------
    def sample(self, kind: str, **kw: Any) -> None:
        with self.lock:
            self.f_samples.write(json.dumps({"t": round(time.time(), 2), "k": kind, "phase": self.phase, **kw},
                                            default=str) + "\n")

    def ev(self, kind: str, **kw: Any) -> None:
        line = {"t": round(time.time(), 2), "at": time.strftime("%H:%M:%S"), "kind": kind, "phase": self.phase, **kw}
        with self.lock:
            self.f_events.write(json.dumps(line, default=str) + "\n")
        print(f"{line['at']} [{self.phase}] {kind} " + " ".join(f"{k}={json.dumps(v, default=str)[:300]}"
                                                               for k, v in kw.items()), flush=True)

    def alarm(self, key: str, text: str, every_s: float = 300.0, **kw: Any) -> None:
        now = time.time()
        if now - self.alarmed.get(key, 0.0) < every_s:
            return
        self.alarmed[key] = now
        with self.lock:
            self.f_alarms.write(json.dumps({"t": round(now, 2), "at": time.strftime("%H:%M:%S"), "phase": self.phase,
                                            "key": key, "text": text, **kw}, default=str) + "\n")
        self.ev("ALARM", key=key, text=text, **kw)

    def lasting(self, key: str, bad: bool, for_s: float) -> bool:
        """True once ``bad`` has held for ``for_s`` without a break."""
        now = time.time()
        if not bad:
            self.bad_since.pop(key, None)
            return False
        return now - self.bad_since.setdefault(key, now) >= for_s

    # -- the Sonos itself ------------------------------------------------------------------------------------------
    def sonos(self, max_age_s: float = 1.0) -> dict:
        """Volume, state and title read from the player itself. The room's own view is not used for the checks: it
        stands still while a change is on its way (rehearsal, 4 Dec: it read "paused at 25" for 90 s while the music
        played). {} when the player doesn't answer."""
        with self._sonos_lock:
            if time.time() - self._sonos_at <= max_age_s and self._sonos_last:
                return dict(self._sonos_last)
            try:
                if self._sonos_dev is None:
                    import soco
                    zones = json.loads(Path(smconfig.path("room", "sonos.json")).read_text())["zones"]
                    self._sonos_dev = soco.SoCo(zones[ZONE]["ip"])
                d = self._sonos_dev
                co = d.group.coordinator if d.group else d
                tr = co.get_current_track_info() or {}
                out = {"vol": int(d.volume),
                       "state": co.get_current_transport_info()["current_transport_state"].lower(),
                       "title": tr.get("title") or "", "artist": tr.get("artist") or "",
                       "position": tr.get("position"), "track": tr.get("playlist_position"), "uri": tr.get("uri")}
            except Exception as e:  # noqa: BLE001
                self._sonos_dev = None
                return {"error": f"{type(e).__name__}: {e}"[:200]}
            self._sonos_at, self._sonos_last = time.time(), out
            return dict(out)

    def sonos_volume(self) -> Optional[int]:
        """Just the volume (one call to the player: the guard asks every second)."""
        with self._sonos_lock:
            try:
                if self._sonos_dev is None:
                    return None                       # sonos() makes it; the slow sampler calls that every 5 s
                return int(self._sonos_dev.volume)
            except Exception:  # noqa: BLE001
                return None

    def sonos_set_volume(self, v: int) -> None:
        with self._sonos_lock:
            if self._sonos_dev is not None:
                self._sonos_dev.volume = int(v)
                self._sonos_at = 0.0

    # -- a close look at the Sonos (the karaoke step) ---------------------------------------------------------------
    def fine_start(self, name: str) -> dict:
        """Three times a second, from its own connection: the Sonos's state, position, volume and how long it took to
        answer, and the room mic's level (what is actually heard). Owner, 3 Dec: karaoke on, the music "stopped for
        5s then started again"."""
        pr = {"stop": threading.Event(), "rows": [], "name": name}

        def secs(x: Any) -> Optional[int]:
            try:
                h, m, sec = str(x).split(":")
                return int(h) * 3600 + int(m) * 60 + int(sec)
            except Exception:  # noqa: BLE001
                return None

        def loop() -> None:
            import soco
            zones = json.loads(Path(smconfig.path("room", "sonos.json")).read_text())["zones"]
            z = soco.SoCo(zones[ZONE]["ip"])
            f = open(self.out / "sonos_fine.jsonl", "a", buffering=1)
            i = 0
            while not pr["stop"].is_set() and not self.stop.is_set():
                t = time.time()
                row: dict[str, Any] = {"t": round(t, 2), "probe": name}
                try:
                    co = z.group.coordinator if z.group else z
                    ti = co.get_current_track_info() or {}
                    row.update(state=co.get_current_transport_info()["current_transport_state"],
                               pos=secs(ti.get("position")), uri=(ti.get("uri") or "")[-30:], vol=int(z.volume))
                except Exception as e:  # noqa: BLE001
                    row["error"] = f"{type(e).__name__}: {e}"[:120]
                row["ms"] = round((time.time() - t) * 1000)
                if i % 2 == 0:
                    code, st = http("GET", f"{SHOW}/api/v1/state", timeout=4)
                    if code == 200 and isinstance(st, dict):
                        row["mic"] = ((((st.get("streams") or {}).get("room-mic") or {}).get("audio") or {})
                                      .get("rms_dbfs"))
                i += 1
                pr["rows"].append(row)
                f.write(json.dumps(row) + "\n")
                self.stop.wait(max(0.05, 0.33 - (time.time() - t)))
            f.close()
        pr["thread"] = threading.Thread(target=loop, daemon=True, name="fine")
        pr["thread"].start()
        return pr

    def fine_stop(self, pr: dict) -> dict:
        pr["stop"].set()
        pr["thread"].join(timeout=10)
        out = fine_findings(pr["rows"])
        self.ev("sonos.fine", probe=pr["name"], **out)
        return out

    # -- samplers --------------------------------------------------------------------------------------------------
    def _every(self, s: float, fn) -> None:
        while not self.stop.is_set():
            t = time.time()
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                self.ev("watch.error", fn=fn.__name__, error=f"{type(e).__name__}: {e}")
            self.stop.wait(max(0.2, s - (time.time() - t)))

    def _slow(self) -> None:
        t0 = time.time()
        code, st = http("GET", f"{ROOM}/api/v1/status", timeout=15)
        room_ms = round((time.time() - t0) * 1000, 1)
        st = st if isinstance(st, dict) else {}
        sc = st.get("screens") or {}
        phases = {k: ((sc.get(k) or {}).get("observed") or {}).get("phase") for k in SCREENS}
        layers = {k: ((sc.get(k) or {}).get("observed") or {}).get("layer") for k in SCREENS}
        so = ((st.get("subsystems") or {}).get("sonos") or {}).get("believed") or {}
        np = so.get(f"{ZONE}.now_playing") or {}
        mode = st.get("mode") or {}
        t0 = time.time()
        scode, ss = http("GET", f"{STREAM}/api/sessions", timeout=10)
        stream_ms = round((time.time() - t0) * 1000, 1)
        rend = {}
        for s in (ss or {}).get("sessions") or [] if isinstance(ss, dict) else []:
            if s.get("screen") not in SCREENS or s.get("state") == "ended":
                continue
            cl = [c.get("stats") or {} for c in s.get("client_stats") or []]
            dg = s.get("degrade") or {}
            rend[s["screen"]] = {
                "id": s.get("id"), "state": s.get("state"), "frames": s.get("frames"), "late": s.get("late_frames"),
                "render_ms": s.get("render_ms"), "encode_queue": s.get("encode_queue"), "fps": s.get("fps"),
                "error": s.get("error"), "degrade": dg.get("level") if isinstance(dg, dict) else dg,
                "degrade_text": dg.get("text") if isinstance(dg, dict) else None, "gpu": s.get("gpu"),
                "plugin_errors": s.get("plugin_errors"), "slow_trips": s.get("slow_trips"),
                "scene": s.get("current_scene"),
                "tv": [{k: c.get(k) for k in ("presented", "dropped", "stalls", "edge_jumps", "buffered_ms", "role")}
                       for c in cl]}
        t0 = time.time()
        fcode, _ = http("GET", f"{FLASK}/api/karaoke/now", timeout=10)
        flask_ms = round((time.time() - t0) * 1000, 1)
        try:
            lines = [x.split() for x in Path("/proc/net/snmp").read_text().splitlines() if x.startswith("Udp:")]
            udp = {k: int(v) for k, v in zip(lines[0][1:], lines[1][1:]) if k in ("InDatagrams", "RcvbufErrors",
                                                                                 "InErrors")}
        except Exception:  # noqa: BLE001
            udp = {}
        load = float(Path("/proc/loadavg").read_text().split()[0])
        mem = next((int(x.split()[1]) // 1024 for x in Path("/proc/meminfo").read_text().splitlines()
                    if x.startswith("MemAvailable")), None)
        t0 = time.time()
        sn = self.sonos(4.0)
        sonos_ms = round((time.time() - t0) * 1000, 1)
        self.sample("slow", room_code=code, room_ms=room_ms, mode=mode.get("current"),
                    transition=bool(mode.get("transition")), phases=phases, layers=layers, stream_code=scode,
                    stream_ms=stream_ms, flask_code=fcode, flask_ms=flask_ms, render=rend, udp=udp, load=load,
                    mem_mb=mem, vol=sn.get("vol"), sonos=sn.get("state"), title=sn.get("title"),
                    track=sn.get("track"), position=sn.get("position"), sonos_ms=sonos_ms, sonos_error=sn.get("error"),
                    room_vol=so.get(f"{ZONE}.volume"), room_sonos=np.get("state"))
        self.last.update(mode=mode.get("current"), phases=phases, vol=sn.get("vol"), sonos=sn.get("state"),
                         title=sn.get("title"), room_code=code)
        # No haze at night: Auto's own switches (the returns to Event) turn the hazer's plug on, and they can't be
        # asked to skip it (rehearsal, 4 Dec: on from 00:17 until seen). Off again by hand, at once.
        plug = (((st.get("subsystems") or {}).get("plug") or {}).get("believed") or {}).get(HAZER.split(".", 1)[1])
        if plug == "on" and not mode.get("transition") and time.time() - self.last.get("hazer_off_at", 0) > 10:
            self.last["hazer_off_at"] = time.time()
            self.last["hazer_offs"] = self.last.get("hazer_offs", 0) + 1
            c, _ = http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {HAZER: "off"}, "source": SRC}, timeout=10)
            self.ev("hazer.off", mode=mode.get("current"), code=c)
        if self.lasting("sonos.silent", bool(sn.get("error")), 60):
            self.alarm("sonos.reach", f"the Sonos has not answered for 60 s: {sn.get('error')}", every_s=600)
        stale = (sn.get("state") in ("playing", "paused_playback", "stopped") and np.get("state") in (
            "playing", "paused_playback", "stopped") and sn["state"] != np.get("state")) or (
            isinstance(sn.get("vol"), int) and isinstance(so.get(f"{ZONE}.volume"), (int, float))
            and abs(sn["vol"] - so[f"{ZONE}.volume"]) > 2)
        if self.lasting("room.stale", bool(stale), 45):
            self.alarm("room.stale", f"the room's view of the Sonos has been wrong for 45 s: it says "
                       f"{np.get('state')} at {so.get(f'{ZONE}.volume')}, the player is {sn.get('state')} at "
                       f"{sn.get('vol')}", every_s=900)
        for name, c in (("room", code), ("stream", scode), ("flask", fcode)):
            if self.lasting(f"down.{name}", c != 200, 20):
                self.alarm(f"down.{name}", f"{name} has not answered for 20 s (HTTP {c})")
        if room_ms > 2000:
            self.alarm("slow.room", f"room_service took {room_ms:.0f} ms to answer", every_s=600)
        if self.expect_live is not None and time.time() - self.expect_since > 90 and code == 200:
            for k in SCREENS:
                live = phases.get(k) == "live"
                if self.lasting(f"screen.{k}", live != self.expect_live, 45):
                    self.alarm(f"screen.{k}", f"{k} is {phases.get(k)} for 45 s; expected "
                               f"{'live' if self.expect_live else 'art'}")
        for k, r in rend.items():
            if r.get("error"):
                self.alarm(f"render.error.{k}", f"{k} session error: {r['error']}")
            if self.lasting(f"degrade.{k}", isinstance(r.get("degrade"), (int, float)) and r["degrade"] >= 3, 120):
                self.alarm(f"degrade.{k}", f"{k} degraded to level {r['degrade']} for 2 min: {r.get('degrade_text')}")

    def _guard(self) -> None:
        """The Sonos never above --volume while the test runs. Read from the player and put back on the player, at
        once; the room is told once (that stops a ramp of its own that is still climbing), never again and again: in
        the rehearsal a put-back through the room every 4 s kept the room's own view of the Sonos from updating and
        cut short the music changes it met."""
        if self.guard_off:
            return
        v = self.sonos_volume()
        if not isinstance(v, int) or v <= self.volume:
            return
        self.sonos_set_volume(self.volume)
        sn = self.sonos(0.0)
        self.vol_over += 1
        self.vol_over_s += 1.0
        self.vol_peak = max(self.vol_peak, v)
        told = False
        if time.time() - self.guard_told > 12:
            self.guard_told, told = time.time(), True
            http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {VOL: self.volume}, "source": SRC})
        self.ev("volume.guard", read=v, playing=sn.get("state"), told_room=told)

    def _gpu(self) -> None:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={GPU_Q}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=15).stdout
        g = {}
        for ln in out.strip().splitlines():
            p = [x.strip() for x in ln.split(",")]
            def num(x: str) -> Optional[float]:
                try:
                    return float(x)
                except ValueError:
                    return None
            g[p[0]] = {"temp": num(p[1]), "fan": num(p[2]), "util": num(p[3]), "w": num(p[4]), "mhz": num(p[5]),
                       "pstate": p[6], "reasons": p[7], "mem": num(p[8]), "enc": num(p[9]), "dec": num(p[10])}
        self.sample("gpu", g=g)
        for i, lim in (("0", 86), ("1", 88)):
            t = (g.get(i) or {}).get("temp")
            if self.lasting(f"gpu.hot.{i}", t is not None and t >= lim, 60):
                self.alarm(f"gpu.hot.{i}", f"GPU {i} at {t:.0f} C for a minute (limit {lim})", every_s=900)

    def _win(self) -> None:
        """Windows' counters, and LibreHardwareMonitor's sensors when its web server is up (CPU temperature, watts,
        fans): one powershell call."""
        ps = ("$v=@{}; try { $d = Invoke-RestMethod http://127.0.0.1:8085/data.json -TimeoutSec 3; "
              "$s=New-Object System.Collections.Stack; $s.Push($d); while($s.Count){$n=$s.Pop(); "
              "if($n.SensorId){$v[$n.SensorId]=($n.Value -replace '[^0-9.\\-]','')}; "
              "foreach($c in $n.Children){$s.Push($c)}} } catch {}; "
              "$c = Get-Counter '\\Processor Information(_Total)\\% Processor Performance',"
              "'\\Processor Information(_Total)\\% Processor Utility',"
              "'\\Processor Information(_Total)\\Processor Frequency','\\Memory\\Available MBytes'; "
              "$o = @($c.CounterSamples | ForEach-Object { [math]::Round($_.CookedValue,1) }); "
              "$o += @($v['/intelcpu/0/temperature/12'], $v['/intelcpu/0/power/0'], $v['/lpc/ipmi/0/fan/0'], "
              "$v['/lpc/ipmi/0/fan/3'], $v['/lpc/ipmi/0/fan/4'], $v['/lpc/ipmi/0/fan/5'], "
              "$v['/gpu-nvidia/1/fan/1']); $o -join ','")
        out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             timeout=25, cwd="/tmp").stdout.strip().splitlines()
        p = out[-1].split(",")

        def num(i: int) -> Optional[float]:
            try:
                return float(p[i])
            except (ValueError, IndexError):
                return None
        perf = num(0)
        self.sample("win", perf=perf, util=num(1), mhz=num(2), mem_mb=num(3), cpu_temp=num(4), cpu_w=num(5),
                    cpu_fan=num(6), aio_pump=num(7), front_fan=num(8), rear_fan=num(9), p4000_fan_rpm=num(10))
        if self.lasting("cpu.throttle", perf is not None and perf < 60 and (num(1) or 0) > 40, 90):
            self.alarm("cpu.throttle", f"Windows CPU clock at {perf:.0f}% of nominal for 90 s while {num(1):.0f}% busy "
                       "(throttled)", every_s=900)
        if self.lasting("cpu.hot", num(4) is not None and num(4) >= 95, 60):
            self.alarm("cpu.hot", f"CPU at {num(4):.0f} C for a minute", every_s=900)

    def _show(self) -> None:
        code, d = http("GET", f"{SHOW}/api/v1/state", timeout=10)
        d = d if isinstance(d, dict) else {}
        streams = {}
        for name, s in (d.get("streams") or {}).items():
            streams[name] = {"state": s.get("state"), "net": {k: (s.get("net") or {}).get(k) for k in (
                "packets", "loss_pct", "lost", "gaps", "late", "jitter_ms", "segments", "sender_steps")},
                "xruns": (s.get("sender") or {}).get("xruns"), "rms": (s.get("audio") or {}).get("rms_dbfs")}
        fs, so = d.get("features_stats") or {}, d.get("socket") or {}
        _, ap = http("GET", f"{SHOW}/api/v1/autopilot", timeout=8)
        _, pl = http("GET", f"{SHOW}/api/v1/player", timeout=8)
        _, se = http("GET", f"{SHOW}/api/v1/session", timeout=8)
        _, dg = http("GET", f"{STREAM}/api/diag", timeout=8)
        ap, pl, se, dg = (x if isinstance(x, dict) else {} for x in (ap, pl, se, dg))
        sit = {k: v.get("value") for k, v in ((((d.get("brain") or {}).get("components") or {}).get("situations") or {})
                                            .get("readings") or {}).items()}
        self.sample("show", code=code, uptime_s=d.get("uptime_s"), streams=streams, errors=d.get("errors"),
                    rx_ms=d.get("rx_ms"), kernel_drops=so.get("kernel_drops"), queue_ms=so.get("queue_ms"),
                    dsp={k: fs.get(k) for k in ("hop_ms_p95", "block_ms_p95", "tick_ms_p95", "gaps", "batch_fallbacks")},
                    ml={k: (d.get("ml") or {}).get(k) for k in ("state", "restarts", "failures_in_row")},
                    auto={k: ap.get(k) for k in ("on", "state", "line", "hold")}, situations=sit,
                    player={k: pl.get(k) for k in ("state", "error", "elapsed_s", "output")}
                    | {"piece": (pl.get("current") or {}).get("title")},
                    session={"recording": se.get("recording"), "journal": se.get("journal"), "box": se.get("box"),
                             "synced": se.get("synced")},
                    diag={"verdict": dg.get("verdict"), "plugin_errors": len(dg.get("plugin_errors") or []),
                          "slow": dg.get("slow"), "loop": {k: (dg.get("loop") or {}).get(k) for k in ("blocks", "worst_ms")}})
        self.last.update(player=pl.get("state"), player_error=pl.get("error"), auto=ap.get("line"), situations=sit)
        if self.lasting("down.show", code != 200, 20):
            self.alarm("down.show", f"show_service has not answered for 20 s (HTTP {code})")
        if code == 200 and d.get("errors"):
            self.alarm("show.errors", f"show_service errors: {json.dumps(d['errors'])[:300]}", every_s=1800)
        rec = se.get("recording")
        if self.last.get("want_recording") and code == 200:
            j, box = se.get("journal") or {}, se.get("box") or {}
            if self.lasting("rec.off", not rec, 30):
                self.alarm("rec.off", "Record session is no longer recording")
            if rec and self.lasting("rec.journal", not j.get("running"), 60):
                self.alarm("rec.journal", "the session journal is not running")
            if rec and box.get("err"):
                self.alarm("rec.box", f"the box says: {box['err']}")
            if rec and (se.get("synced") or {}).get("error"):
                self.alarm("rec.sync", f"sync from the box failed: {se['synced']['error']}")
        mic = streams.get("room-mic") or {}
        if (mic.get("net") or {}).get("loss_pct") is not None and mic["net"]["loss_pct"] > 2:
            self.alarm("mic.loss", f"room mic losing {mic['net']['loss_pct']}% of its packets", every_s=900)
        if (dg.get("verdict") or {}).get("level") not in (None, "ok"):
            self.alarm("renderer.verdict", f"renderer says: {json.dumps(dg.get('verdict'))[:200]}", every_s=900)

    def _kiosk(self) -> None:
        top = kiosk_top()
        temp = next((int(x) / 1000 for x in top if x.strip().isdigit() and len(x.strip()) >= 5), None)
        p = subprocess.run(["ping", "-c", "10", "-i", "0.2", "-q", WIRED], capture_output=True, text=True, timeout=20).stdout
        loss = next((x.split("%")[0].split()[-1] for x in p.splitlines() if "packet loss" in x), None)
        rtt = next((x.split("=")[1].strip() for x in p.splitlines() if x.startswith("rtt")), None)
        self.sample("kiosk", temp=temp, top=top[:6], ping_loss=loss, ping_rtt=rtt)
        if temp is not None and temp >= 90:
            self.alarm("kiosk.hot", f"the TV box is at {temp:.0f} C", every_s=900)

    def start_watch(self) -> None:
        for s, fn in ((5, self._slow), (1.0, self._guard), (10, self._gpu), (30, self._win), (15, self._show),
                      (120, self._kiosk)):
            threading.Thread(target=self._every, args=(s, fn), daemon=True, name=fn.__name__).start()

    # -- acting ----------------------------------------------------------------------------------------------------
    def status(self) -> dict:
        code, st = http("GET", f"{ROOM}/api/v1/status", timeout=15)
        return st if code == 200 and isinstance(st, dict) else {}

    def targets(self, values: dict, why: str = "") -> bool:
        code, body = http("PUT", f"{ROOM}/api/v1/room/targets", {"values": values, "source": SRC}, timeout=20)
        self.ev("targets", values=values, code=code, why=why, **({} if code in (200, 202) else {"body": body}))
        return code in (200, 202)

    def mode(self, name: str, skip: Optional[list] = SKIP, live: Optional[bool] = None) -> bool:
        """Switch by hand and wait for it to land. Logs how long it took and how it ended."""
        self.expect_live, self.expect_since = None, time.time()
        t0 = time.time()
        body = {"mode": name, "source": SRC, "reason": "evening soak test"}
        if skip:
            body["skip"] = skip
        code, resp = http("PUT", f"{ROOM}/api/v1/mode", body, timeout=20)
        ok, lt = False, {}
        if code in (200, 202):
            while time.time() - t0 < 150:
                m = self.status().get("mode") or {}
                if m.get("current") == name and not m.get("transition"):
                    ok, lt = True, m.get("last_transition") or {}
                    break
                time.sleep(1)
        took = round(time.time() - t0, 1)
        self.ev("mode", to=name, ok=ok, code=code, took_s=took, status=lt.get("status"),
                detail=str(lt.get("detail") or "")[:300], **({} if code in (200, 202) else {"body": resp}))
        if not ok:
            self.alarm(f"mode.{name}", f"the switch to {name} did not land in 150 s (HTTP {code})", every_s=60)
        elif lt.get("status") not in ("ok", None):
            self.ev("mode.partial", to=name, status=lt.get("status"), detail=str(lt.get("detail") or "")[:500])
        self.expect_live, self.expect_since = live, time.time()
        return ok

    def wait_mode(self, name: str, timeout: float, what: str) -> Optional[float]:
        """Wait for Auto to put the room in ``name``. Seconds it took, or None (alarmed)."""
        t0 = time.time()
        while time.time() - t0 < timeout and not self.stop.is_set():
            m = self.status().get("mode") or {}
            if m.get("current") == name and not m.get("transition"):
                took = round(time.time() - t0, 1)
                lt = m.get("last_transition") or {}
                self.ev("auto", to=name, took_s=took, what=what, status=lt.get("status"), source=lt.get("source"),
                        detail=str(lt.get("detail") or "")[:300])
                return took
            time.sleep(1)
        _, ap = http("GET", f"{SHOW}/api/v1/autopilot", timeout=8)
        self.alarm(f"auto.{name}", f"Auto did not go to {name} within {timeout:.0f} s ({what})", every_s=60,
                   autopilot={k: (ap or {}).get(k) for k in ("on", "state", "line", "hold", "candidates")})
        return None

    def music(self, choices: list[dict], why: str) -> bool:
        """Start music on the Sonos at the test's volume; the first choice that is playing within 30 s."""
        for pb in choices:
            self.targets({VOL: self.volume, PLAY: {**pb, "volume": self.volume}}, why)
            t0 = time.time()
            while time.time() - t0 < 30:
                np = self.sonos()
                if np.get("state") == "playing" and time.time() - t0 > 3:
                    self.ev("music", playing=np.get("title"), artist=np.get("artist"), track=np.get("track"),
                            after_s=round(time.time() - t0, 1), asked=pb)
                    return True
                time.sleep(1)
            self.ev("music.failed", asked=pb)
        self.alarm("music", f"no music started on the Sonos ({why})", every_s=60)
        return False

    def sonos_state(self) -> Optional[str]:
        return self.sonos().get("state")

    def player(self, body: dict) -> dict:
        code, v = http("POST", f"{SHOW}/api/v1/player", body, timeout=30)
        v = v if isinstance(v, dict) else {}
        self.ev("player", asked=body, code=code, state=v.get("state"), piece=(v.get("current") or {}).get("title"),
                error=v.get("error") or (v.get("detail") if code != 200 else None))
        return v if code == 200 else {}

    def player_playing(self, timeout: float = 90.0) -> Optional[float]:
        """Wait until the player is past its preparing (the sound loading) and playing; seconds it took."""
        t0 = time.time()
        while time.time() - t0 < timeout:
            code, pl = http("GET", f"{SHOW}/api/v1/player", timeout=8)
            if code == 200 and isinstance(pl, dict) and pl.get("state") == "playing":
                took = round(time.time() - t0, 1)
                self.ev("player.playing", after_s=took, piece=(pl.get("current") or {}).get("title"))
                return took
            time.sleep(0.5)
        self.alarm("player.start", f"the player was not playing {timeout:.0f} s after Play", every_s=60)
        return None

    def mark(self, note: str) -> None:
        http("POST", f"{SHOW}/api/v1/session/mark", {"note": note, "source": SRC}, timeout=8)

    def dwell(self, name: str, minutes: float, live: Optional[bool] = None, each=None) -> None:
        """Stay in the phase: per-phase kiosk counters around it; ``each`` runs every 10 s (keeps things going)."""
        self.phase = name
        if live is not None:
            self.expect_live, self.expect_since = live, time.time()
        secs = minutes * 60
        kb = kiosk_before()
        self.ev("phase.start", minutes=minutes, expect_live=self.expect_live, **{k: self.last.get(k) for k in (
            "mode", "phases", "vol", "sonos", "title")})
        self.mark(f"soak: {name}")
        t0 = time.time()
        while time.time() - t0 < secs and not self.stop.is_set():
            if (self.out / "skip").exists():
                (self.out / "skip").unlink(missing_ok=True)
                self.ev("phase.skipped")
                break
            if each is not None:
                try:
                    each()
                except Exception as e:  # noqa: BLE001
                    self.ev("each.error", error=f"{type(e).__name__}: {e}")
            self.stop.wait(10)
        try:
            ka = kiosk_after(kb)
        except Exception as e:  # noqa: BLE001
            ka = {"error": str(e)}
        if ka.get("watchdog"):
            self.alarm(f"kiosk.watchdog.{name}", f"the TV box's watchdog acted in {name}: {ka['watchdog'][:4]}",
                       every_s=30)
        self.ev("phase.end", seconds=round(time.time() - t0), kiosk=ka,
                **{k: self.last.get(k) for k in ("mode", "phases", "vol", "sonos", "title", "player", "auto")})
        hold_t0 = time.time()
        while (self.out / "hold").exists() and time.time() - hold_t0 < 1800 and not self.stop.is_set():
            if time.time() - hold_t0 < 11:
                self.ev("hold")
            self.stop.wait(10)

    def keep_player(self) -> None:
        """A playlist plays on by itself; if the player has stopped or failed mid-set, say so and start the next."""
        code, pl = http("GET", f"{SHOW}/api/v1/player", timeout=8)
        if code != 200 or not isinstance(pl, dict):
            return
        if pl.get("state") in ("stopped", "error") or pl.get("error"):
            if self.lasting("player.stopped", True, 20):
                self.alarm("player", f"the player is {pl.get('state')} mid-set: {pl.get('error')}", every_s=120)
                self.bad_since.pop("player.stopped", None)
                self.player({"action": "next"})
                time.sleep(2)
                self.player({"action": "play"})
        else:
            self.bad_since.pop("player.stopped", None)

    def keep_music(self, choices: list[dict]):
        def each() -> None:
            if self.lasting("music.stopped", self.sonos_state() not in ("playing", "transitioning"), 40):
                self.bad_since.pop("music.stopped", None)
                self.ev("music.stopped", state=self.sonos_state())
                self.music(choices, "the music had stopped")
        return each


def run(s: Soak, a: argparse.Namespace) -> None:
    q = s.quick
    m = (lambda full, quick=1.5: quick if q else full)
    st = s.status()
    so = ((st.get("subsystems") or {}).get("sonos") or {}).get("believed") or {}
    _, pl0 = http("GET", f"{SHOW}/api/v1/player", timeout=10)
    _, ap0 = http("GET", f"{SHOW}/api/v1/autopilot", timeout=10)
    _, se0 = http("GET", f"{SHOW}/api/v1/session", timeout=10)
    pl0, ap0, se0 = (x if isinstance(x, dict) else {} for x in (pl0, ap0, se0))
    before = {"mode": (st.get("mode") or {}).get("current"), "vol": so.get(f"{ZONE}.volume"),
              "playback": so.get(f"{ZONE}.playback"), "auto_on": ap0.get("on"),
              "player": {"playlist": ((pl0.get("queue") or {}).get("playlist") or {}).get("id"),
                         "index": (pl0.get("queue") or {}).get("index"), "output": pl0.get("output"),
                         "repeat": pl0.get("repeat"), "shuffle": pl0.get("shuffle"), "state": pl0.get("state")},
              "recording": se0.get("recording"), "remembered": remembered()}
    (s.out / "before.json").write_text(json.dumps(before, indent=1))
    s.ev("before", **before)
    _, pls = http("GET", f"{SHOW}/api/v1/playlists", timeout=10)
    lists = {p["name"]: p["id"] for p in (pls or {}).get("playlists") or []}
    rid = None
    try:
        # -- baseline ------------------------------------------------------------------------------------------------
        if before["mode"] != "gallery":
            s.mode("gallery", live=False)
        s.targets({PLAY: "paused"}, "quiet before the start")
        time.sleep(6)
        s.targets({VOL: s.volume}, "the test's volume")
        if not before["recording"]:
            code, r = http("POST", f"{SHOW}/api/v1/session", {"on": True}, timeout=20)
            rid = (r or {}).get("id")
            s.ev("record", on=True, code=code, id=rid)
        s.last["want_recording"] = True
        if not ap0.get("on"):
            http("PUT", f"{SHOW}/api/v1/autopilot", {"on": True}, timeout=10)
        s.dwell("baseline", m(4, 1), live=False)

        # -- event ---------------------------------------------------------------------------------------------------
        s.phase = "event"
        # Event sets its own volume (25) here, silently: the Sonos is paused. The test's volume is then a person's
        # change in Event, which the room remembers for Auto's returns from Piano (with the volume skipped, as in the
        # rehearsal, there was nothing to remember and Auto's return played at 25).
        quiet = s.sonos().get("state") in ("paused_playback", "stopped")
        s.guard_off = quiet
        try:
            s.mode("event", live=False, skip=[x for x in SKIP if x != VOL] if quiet else SKIP)
            s.targets({VOL: s.volume}, "a person's change in Event: remembered for the returns from Piano")
            time.sleep(6)
        finally:
            s.guard_off = False
        s.last["event_volume_remembered"] = quiet
        s.music(DINNER, "Event's dinner music")
        s.dwell("event", m(20), each=s.keep_music(DINNER))

        # -- set 1: MIDI only, as the pianist (Auto does the switching) -----------------------------------------------
        s.phase = "set-1"
        s.expect_live = None
        s.player({"action": "set", "output": "none", "repeat": "all", "shuffle": False})
        s.player({"action": "play", "playlist": lists.get("Chopin"), "index": 0})
        s.player_playing()
        s.wait_mode("piano", 90, "from the piano's first notes (MIDI only)")
        s.expect_live, s.expect_since = True, time.time()
        time.sleep(8)
        s.ev("check", what="dinner music paused in Piano", sonos=s.sonos_state(), ok=s.sonos_state() != "playing")
        s.dwell("set-1", m(22, 2), each=s.keep_player)
        s.phase = "set-1-end"
        s.expect_live = None
        s.player({"action": "stop"})
        s.wait_mode("event", 240, "the piano stopped: back to Event after 2 min")
        time.sleep(15)
        sn = s.sonos()
        ok = sn.get("state") == "playing"
        s.ev("check", what="dinner music back after the set", sonos=sn.get("state"), vol=sn.get("vol"),
             track=sn.get("track"), position=sn.get("position"), guard_acted=s.vol_over, ok=ok)
        if not ok:
            s.alarm("putback.set-1", "the dinner music did not come back after set 1", every_s=60)
            s.music(DINNER, "the dinner music had not come back")
        s.dwell("interval-1", m(8), live=False, each=s.keep_music(DINNER))

        # -- set 2: the piano through the Sonos (the mic hears it) -----------------------------------------------------
        s.phase = "set-2"
        s.expect_live = None
        s.player({"action": "set", "output": f"sonos:{ZONE}"})
        s.player({"action": "play", "playlist": lists.get("Late-night jazz piano"), "index": 0})
        s.player_playing()
        s.wait_mode("piano", 120, "from the piano's first notes (through the Sonos)")
        s.expect_live, s.expect_since = True, time.time()
        s.dwell("set-2", m(22, 2), each=s.keep_player)
        s.phase = "set-2-end"
        s.expect_live = None
        s.player({"action": "stop"})
        s.wait_mode("event", 240, "the piano stopped: back to Event after 2 min")
        s.music(DINNER, "Event's dinner music again (the player had the Sonos)")
        s.dwell("interval-2", m(8), live=False, each=s.keep_music(DINNER))

        # -- set 3: Party piano, picked by hand ------------------------------------------------------------------------
        s.phase = "set-3"
        s.mode("party-piano", live=True)
        s.player({"action": "play", "playlist": lists.get("Virtuoso"), "index": 0})
        s.player_playing()
        s.dwell("set-3", m(25, 2), each=s.keep_player)
        s.player({"action": "stop"})
        time.sleep(5)

        # -- party -----------------------------------------------------------------------------------------------------
        s.phase = "party"
        s.mode("party", live=True)
        s.music(PARTY, "party music")
        s.dwell("party", m(35, 2), each=s.keep_music(PARTY))

        # -- karaoke -----------------------------------------------------------------------------------------------------
        if not a.no_karaoke and not q:
            # the owner's own steps first (3 Dec: karaoke on then off, the music "stopped for 5s then started
            # again"): the Sonos quiet, Karaoke on for 75 s (its music between songs starts), off for 25 s
            s.phase = "karaoke-onoff"
            s.targets({PLAY: "paused"}, "quiet before Karaoke, as it was for the owner")
            time.sleep(10)
            pr = s.fine_start("on-off")
            time.sleep(3)
            s.mode("karaoke", live=True)
            time.sleep(75)
            s.mode("gallery", live=False)
            time.sleep(25)
            f1 = s.fine_stop(pr)
            if f1.get("quiet_while_playing") or f1.get("position_fell_behind"):
                s.alarm("karaoke.gap", f"Karaoke's music between songs went quiet or stalled: quiet "
                        f"{f1.get('quiet_while_playing')}, behind {f1.get('position_fell_behind')}", every_s=30)
            s.phase = "karaoke"
            pr = s.fine_start("karaoke")
            s.mode("karaoke", live=True)
            kb = kiosk_before()
            s.ev("phase.start", minutes=None, note="tools.karaoke.evals.soak_e2e")
            s.mark("soak: karaoke")
            cmd = [str(ROOT / ".venv/bin/python"), "-m", "tools.karaoke.evals.soak_e2e", "--volume", str(s.volume),
                   "--max-volume", str(s.volume), "--new", "3", "--play-s", "100", "--json", str(s.out / "karaoke.json")]
            pool = Path.home() / ".cache/sm-overnight/soak_pool.json"
            if pool.exists():
                cmd += ["--pool", str(pool)]
            try:
                with open(s.out / "karaoke.log", "w") as f:
                    rc = subprocess.run(cmd, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT, timeout=45 * 60).returncode
            except subprocess.TimeoutExpired:
                rc = -1
                http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
            tail = (s.out / "karaoke.log").read_text().splitlines()[-25:]
            fails = [x.strip() for x in (s.out / "karaoke.log").read_text().splitlines() if "FAIL" in x][:20]
            s.ev("phase.end", kiosk=kiosk_after(kb), rc=rc, fails=fails, tail=tail[-3:])
            if rc != 0:
                s.alarm("karaoke", f"the karaoke soak ended {rc}: {fails[:5]}", every_s=30)
            s.fine_stop(pr)

        # -- disco -----------------------------------------------------------------------------------------------------
        s.phase = "disco"
        s.mode("disco", live=True)
        s.music(PARTY, "disco music")
        s.dwell("disco", m(20, 2), each=s.keep_music(PARTY))

        # -- the impatient guest: tiles pressed one after another -------------------------------------------------------
        s.phase = "guest"
        s.expect_live = None
        kb = kiosk_before()
        s.ev("phase.start", minutes=3)
        for name in ("party", "disco", "event", "party", "party-piano", "disco", "event", "party"):
            t0 = time.time()
            code, _ = http("PUT", f"{ROOM}/api/v1/mode", {"mode": name, "source": SRC, "reason": "soak: quick presses",
                                                           "skip": SKIP}, timeout=20)
            s.ev("press", to=name, code=code)
            time.sleep(max(0.0, 15 - (time.time() - t0)))
        t0 = time.time()
        landed = None
        while time.time() - t0 < 150:
            mo = s.status().get("mode") or {}
            if mo.get("current") == "party" and not mo.get("transition"):
                landed = round(time.time() - t0, 1)
                break
            time.sleep(1)
        s.ev("phase.end", kiosk=kiosk_after(kb), landed_in_party_after_s=landed)
        if landed is None:
            s.alarm("guest", "after 8 quick presses the room did not settle in Party within 150 s", every_s=30)
            s.mode("party", live=True)

        # -- party again -------------------------------------------------------------------------------------------------
        s.phase = "party-2"
        s.expect_live, s.expect_since = True, time.time()
        if s.sonos_state() != "playing":
            s.music(PARTY, "party music")
        s.dwell("party-2", m(15, 1.5), each=s.keep_music(PARTY))

        # -- wind down ---------------------------------------------------------------------------------------------------
        s.phase = "wind-down"
        s.mode("event", live=False)
        s.dwell("wind-down", m(7, 1), each=s.keep_music(PARTY))
    finally:
        cleanup(s, before, rid)


def remembered() -> dict:
    """What the room remembers of people's changes per mode (read from its state file; never written here)."""
    try:
        return json.loads((Path.home() / ".local/state/screen-machine/room/state.json").read_text()).get(
            "remembered") or {}
    except Exception:  # noqa: BLE001
        return {}


def forget_event_volume(s: Soak) -> None:
    """Event's own volume back for its next time: the test's volume was remembered as a person's change (8 h).
    Event again, its volume put to the mode's own by hand, then left: the room forgets. Only with the Sonos quiet."""
    if s.sonos().get("state") not in ("paused_playback", "stopped"):
        s.ev("forget.skipped", why="the Sonos is not quiet", remembered=remembered())
        return
    try:
        own = json.loads(Path(smconfig.path("room", "modes.json")).read_text())["modes"]["event"]["state"][VOL]["set"]
    except Exception as e:  # noqa: BLE001
        s.ev("forget.skipped", why=f"Event's own volume not read ({type(e).__name__}: {e})")
        return
    if not isinstance(own, int):
        s.ev("forget.skipped", why=f"Event's own volume reads {own!r}")
        return
    s.guard_off = True
    try:
        s.mode("event", live=False, skip=[x for x in SKIP if x != VOL])
        s.targets({VOL: own}, "Event's own volume, so the room forgets the test's")
        time.sleep(8)
        s.mode("gallery", live=False)
        s.targets({VOL: s.volume}, "back down")
        time.sleep(5)
    finally:
        s.guard_off = False
    left = {k: v for k, v in remembered().items() if k.startswith("event|")}
    s.ev("forget", own=own, still_remembered=left, ok=f"event|{VOL}" not in left)


def cleanup(s: Soak, before: dict, rid: Optional[str]) -> None:
    s.phase = "cleanup"
    s.expect_live = None
    s.ev("cleanup.start")
    http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
    s.player({"action": "stop"})
    s.targets({PLAY: "paused"}, "the end")
    time.sleep(8)
    if s.last.get("event_volume_remembered"):
        try:
            forget_event_volume(s)
        except Exception as e:  # noqa: BLE001
            s.ev("forget.error", error=f"{type(e).__name__}: {e}")
    s.mode("gallery", live=False)
    time.sleep(20)
    s.last["want_recording"] = False
    if rid:
        code, _ = http("POST", f"{SHOW}/api/v1/session", {"on": False}, timeout=30)
        s.ev("record", on=False, code=code)
        f: dict = {}
        t0 = time.time()
        while time.time() - t0 < 1500:
            _, se = http("GET", f"{SHOW}/api/v1/session", timeout=10)
            f = (se or {}).get("fetch") or {}
            if f.get("state") in ("done", "failed") and f.get("id") == rid:
                break
            time.sleep(5)
        s.ev("record.fetch", id=rid, waited_s=round(time.time() - t0), fetch=f)
        if f.get("state") != "done":
            s.alarm("rec.fetch", f"the session's fetch ended {f.get('state')}: {json.dumps(f)[:300]}", every_s=30)
    # the player as the owner had it
    p = before.get("player") or {}
    s.player({"action": "set", "output": p.get("output"), "repeat": p.get("repeat"), "shuffle": p.get("shuffle")})
    if p.get("playlist"):
        s.player({"action": "play", "playlist": p["playlist"], "index": p.get("index") or 0})
        s.player({"action": "stop"})
    if before.get("auto_on") is False:
        http("PUT", f"{SHOW}/api/v1/autopilot", {"on": False}, timeout=10)
    time.sleep(3)
    s.targets({PLAY: "paused"}, "quiet")
    time.sleep(6)
    if isinstance(before.get("vol"), (int, float)):
        s.targets({VOL: int(min(before["vol"], s.volume))}, "the volume as it was")
    time.sleep(8)
    st = s.status()
    s.ev("after", mode=(st.get("mode") or {}).get("current"), **{k: s.last.get(k) for k in ("vol", "sonos", "phases")},
         volume_guard_acted=s.vol_over, volume_over_s=round(s.vol_over_s, 1), volume_peak=s.vol_peak,
         remembered=remembered(), remembered_before=before.get("remembered"))
    s.stop.set()
    (s.out / "done").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--volume", type=int, default=10)
    ap.add_argument("--quick", action="store_true", help="a few minutes: every step once, briefly, no karaoke")
    ap.add_argument("--no-karaoke", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = Path(a.out) if a.out else Path.home() / ".cache/sm-overnight" / f"soak-{time.strftime('%Y%m%d-%H%M')}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "pid").write_text(str(os.getpid()))
    s = Soak(out, a.volume, a.quick)

    def term(*_: Any) -> None:
        s.ev("SIGTERM")
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, term)
    s.ev("start", out=str(out), volume=a.volume, quick=a.quick,
         head=subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True).stdout.strip())
    s.start_watch()
    time.sleep(6)
    try:
        run(s, a)
    except KeyboardInterrupt:
        s.ev("interrupted")
        return 2
    except Exception as e:  # noqa: BLE001
        import traceback
        s.ev("CRASH", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
        (out / "done").write_text("crashed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

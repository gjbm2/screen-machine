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
from tools.room.tv_probe import WIRED, kiosk_after, kiosk_before, kiosk_top  # noqa: E402

SRC = "evening-soak"
ZONE = "drawing-room"
SCREENS = ["north-screen", "south-screen"]
VOL = f"sonos.{ZONE}.volume"
PLAY = f"sonos.{ZONE}.playback"
SKIP = [VOL, "plug.smart-plug-hazer"]            # the volume stays where the test holds it; no haze at night
DINNER = {"sonos_playlist": "Polite Dinner (Romantic Piano)"}
PARTY = [{"spotify_link": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"}, {"sonos_playlist": "Easy"}]
GPU_Q = ("index,temperature.gpu,fan.speed,utilization.gpu,power.draw,clocks.sm,pstate,clocks_event_reasons.active,"
         "memory.used,utilization.encoder,utilization.decoder")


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
        self.last: dict[str, Any] = {}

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
        self.sample("slow", room_code=code, room_ms=room_ms, mode=mode.get("current"),
                    transition=bool(mode.get("transition")), phases=phases, layers=layers, stream_code=scode,
                    stream_ms=stream_ms, flask_code=fcode, flask_ms=flask_ms, render=rend, udp=udp, load=load,
                    mem_mb=mem, vol=so.get(f"{ZONE}.volume"), sonos=np.get("state"), title=np.get("title"))
        self.last.update(mode=mode.get("current"), phases=phases, vol=so.get(f"{ZONE}.volume"), sonos=np.get("state"),
                         title=np.get("title"), room_code=code)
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
        """The Sonos never above --volume while the test runs: put back at once and counted."""
        code, st = http("GET", f"{ROOM}/api/v1/status", timeout=8)
        so = (((st or {}).get("subsystems") or {}).get("sonos") or {}).get("believed") or {} if code == 200 else {}
        v = so.get(f"{ZONE}.volume")
        if isinstance(v, (int, float)) and v > self.volume:
            self.vol_over += 1
            http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {VOL: self.volume}, "source": SRC})
            self.ev("volume.guard", read=v, playing=(so.get(f"{ZONE}.now_playing") or {}).get("state"))
            time.sleep(4)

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
        ps = ("$c = Get-Counter '\\Processor Information(_Total)\\% Processor Performance',"
              "'\\Processor Information(_Total)\\% Processor Utility','\\Processor Information(_Total)\\Processor Frequency',"
              "'\\Memory\\Available MBytes';"
              "($c.CounterSamples | ForEach-Object { [math]::Round($_.CookedValue,1) }) -join ','")
        out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             timeout=25, cwd="/tmp").stdout.strip().splitlines()
        perf, util, mhz, mem = (float(x) for x in out[-1].split(","))
        self.sample("win", perf=perf, util=util, mhz=mhz, mem_mb=mem)
        if self.lasting("cpu.throttle", perf < 60, 90):
            self.alarm("cpu.throttle", f"Windows CPU clock at {perf:.0f}% of nominal for 90 s (throttled)", every_s=900)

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
        for s, fn in ((5, self._slow), (1.5, self._guard), (10, self._gpu), (30, self._win), (15, self._show),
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
                np = (((self.status().get("subsystems") or {}).get("sonos") or {}).get("believed") or {}).get(
                    f"{ZONE}.now_playing") or {}
                if np.get("state") == "playing":
                    self.ev("music", playing=np.get("title"), artist=np.get("artist"), after_s=round(time.time() - t0, 1),
                            asked=pb)
                    return True
                time.sleep(1)
            self.ev("music.failed", asked=pb)
        self.alarm("music", f"no music started on the Sonos ({why})", every_s=60)
        return False

    def sonos_state(self) -> Optional[str]:
        return ((((self.status().get("subsystems") or {}).get("sonos") or {}).get("believed") or {}).get(
            f"{ZONE}.now_playing") or {}).get("state")

    def player(self, body: dict) -> dict:
        code, v = http("POST", f"{SHOW}/api/v1/player", body, timeout=30)
        v = v if isinstance(v, dict) else {}
        self.ev("player", asked=body, code=code, state=v.get("state"), piece=(v.get("current") or {}).get("title"),
                error=v.get("error") or (v.get("detail") if code != 200 else None))
        return v if code == 200 else {}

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
              "recording": se0.get("recording")}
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
        s.mode("event", live=False)
        s.targets({VOL: s.volume}, "a person's change in Event: remembered for the returns from Piano")
        s.music([DINNER], "Event's dinner music")
        s.dwell("event", m(20), each=s.keep_music([DINNER]))

        # -- set 1: MIDI only, as the pianist (Auto does the switching) -----------------------------------------------
        s.phase = "set-1"
        s.expect_live = None
        s.player({"action": "set", "output": "none", "repeat": "all", "shuffle": False})
        s.player({"action": "play", "playlist": lists.get("Chopin"), "index": 0})
        s.wait_mode("piano", 90, "the piano started (MIDI only)")
        s.expect_live, s.expect_since = True, time.time()
        time.sleep(8)
        s.ev("check", what="dinner music paused in Piano", sonos=s.sonos_state(), ok=s.sonos_state() != "playing")
        s.dwell("set-1", m(22, 2), each=s.keep_player)
        s.phase = "set-1-end"
        s.expect_live = None
        s.player({"action": "stop"})
        s.wait_mode("event", 240, "the piano stopped: back to Event after 2 min")
        time.sleep(15)
        ok = s.sonos_state() == "playing"
        s.ev("check", what="dinner music back after the set", sonos=s.sonos_state(), vol=s.last.get("vol"), ok=ok)
        if not ok:
            s.alarm("putback.set-1", "the dinner music did not come back after set 1", every_s=60)
            s.music([DINNER], "the dinner music had not come back")
        s.dwell("interval-1", m(8), live=False, each=s.keep_music([DINNER]))

        # -- set 2: the piano through the Sonos (the mic hears it) -----------------------------------------------------
        s.phase = "set-2"
        s.expect_live = None
        s.player({"action": "set", "output": f"sonos:{ZONE}"})
        s.player({"action": "play", "playlist": lists.get("Late-night jazz piano"), "index": 0})
        s.wait_mode("piano", 120, "the piano started (through the Sonos)")
        s.expect_live, s.expect_since = True, time.time()
        s.dwell("set-2", m(22, 2), each=s.keep_player)
        s.phase = "set-2-end"
        s.expect_live = None
        s.player({"action": "stop"})
        s.wait_mode("event", 240, "the piano stopped: back to Event after 2 min")
        s.music([DINNER], "Event's dinner music again (the player had the Sonos)")
        s.dwell("interval-2", m(8), live=False, each=s.keep_music([DINNER]))

        # -- set 3: Party piano, picked by hand ------------------------------------------------------------------------
        s.phase = "set-3"
        s.mode("party-piano", live=True)
        s.player({"action": "play", "playlist": lists.get("Virtuoso"), "index": 0})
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
            s.phase = "karaoke"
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


def cleanup(s: Soak, before: dict, rid: Optional[str]) -> None:
    s.phase = "cleanup"
    s.expect_live = None
    s.ev("cleanup.start")
    http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
    s.player({"action": "stop"})
    s.targets({PLAY: "paused"}, "the end")
    time.sleep(8)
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
         volume_guard_acted=s.vol_over)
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

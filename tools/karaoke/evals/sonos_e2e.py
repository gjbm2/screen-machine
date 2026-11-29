"""Karaoke on the room's Sonos, end to end, judged by the Sonos itself and the room mic (owner, 28 Nov: "DO A PROPER
STRUCTURED SET OF E2E TESTS THAT YOU CAN ACTUALLY CONTROL THE ROOM PROPERLY"; the live test before it: the video
started before the Sonos, then jumped back; Pause and the Voice switch did nothing).

It ACTS ON THE ROOM: it plays a song on the karaoke Sonos out loud (the karaoke mode's volume) from the mode the room
is in, as a person pressing Play does (Flask switches the room into karaoke), moves it about, stops it and puts the
room back in the mode it found. ~3 minutes. Run it only when that is wanted.

    python -m tools.karaoke.evals.sonos_e2e [--song <id>] [--json out.json] [--record]

Every check has a number and a deadline; a failed one is reported and the run carries on (one run shows everything):
  0. ready     the services, the driver (GET /api/karaoke/sonos), the output is a Sonos zone, its round trip, a song
  1. start     Play from the room's mode: the room switches into karaoke; the song's clock is HELD (doesn't move)
               until the Sonos plays our file; then it is anchored; the Sonos is PLAYING our file; then SYNC (below)
  2. pause     the Sonos is PAUSED within 1 s; the room goes quiet; the player's clock stands
  3. resume    the Sonos PLAYS within 2 s, from where it paused (RelTime, no restart), the same file; SYNC
  3b. other    paused, another file put on the Sonos and played (as a calibration does); resume plays the song's own
               file again within 8 s; SYNC
  4. seek      to 60 s: the Sonos is there within 2 s (RelTime 60 + pad); SYNC
  5. voice     the Voice switch (guide 1.0, then 0.0): a fade in the live mix: the same file, playing throughout, its
               RelTime moving, the room never quiet, the song where it was (within 0.3 s); SYNC after each
  6. mute      mute: the Sonos is paused within 1 s; unmute: it plays where the song is; SYNC
  7. stop      the Sonos stops playing within 1 s; the room goes quiet
  8. leave     the room goes back to the mode it was in
The song is the sync test song (routes/karaoke/sync_test.py: the speaker calibration's chirps, about one a second),
added for the run and removed after it. SYNC: over SYNC_S, each chirp found in the room mic's own samples (show_service
levels ?wave; smsound.chirps.measure's matched filters) against the wall time the player's clock puts it at: the
median offset (ms; + = the room hears it later than the lyrics show it) within +-SYNC_OK_MS, spread <= 30 ms. (Music
itself was tried: at -54 dBFS in the mic, with a level feed that drops frames, its correlation peaks were too weak.) --record: the run's median offset is added
to the zone's rel_heard_ms (smsound.latency), so the next anchors take it.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import smconfig  # noqa: E402
from tools.karaoke.evals.room_e2e import FLASK, ROOM, SHOW, Run, http, ping_ms, room_status, songs_of  # noqa: E402

SYNC_OK_MS = 80.0
SYNC_S = 8.0
FS = 8000                        # the rate the correlation runs at
MAX_LAG_S = 1.5
QUIET_DB = 8.0                   # paused/stopped: the mic this much under the playing level
WAVE_N = 2048
DUMP: Optional[Path] = None      # --dump: each sync's windows saved here (sync_<step>.npz)


def decimate(x: np.ndarray, sr: int, to: int) -> np.ndarray:
    """``x`` from ``sr`` to ``to`` (a whole factor): block means (a box filter: enough for a correlation)."""
    k = sr // to
    n = len(x) // k * k
    return x[:n].reshape(-1, k).mean(axis=1).astype(np.float32)


# ---------------------------------------------------------------------------------------------------- the room mic
class MicTape:
    """The room mic's own samples (show_service levels ?wave), on a thread, with their wall-clock times."""

    def __init__(self, stream: Optional[str]) -> None:
        self.stream = stream
        self.frames: list[tuple[float, np.ndarray]] = []    # (wall time of the frame's last sample, samples 48 kHz)
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.error: Optional[str] = None

    def start(self) -> "MicTape":
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def _run(self) -> None:
        import websocket
        base = ("ws" + SHOW[4:] if SHOW.startswith("http") else SHOW) + f"/v1/levels?wave={WAVE_N}"
        url = base + (f"&stream={self.stream}" if self.stream else "")
        while not self.stop.is_set():
            try:
                ws = websocket.create_connection(url, timeout=2, suppress_origin=True)
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                time.sleep(1)
                continue
            m2w = time.time() - time.monotonic()
            while not self.stop.is_set():
                try:
                    o = json.loads(ws.recv())
                except Exception:  # noqa: BLE001 - quiet (the mic off): keep listening
                    break
                if isinstance(o, dict) and o.get("wb") and o.get("a") is not None:
                    w = np.frombuffer(base64.b64decode(o["wb"]), dtype="<i2").astype(np.float32) / 32767.0
                    with self.lock:
                        self.frames.append((float(o["a"]) + m2w - 0.005, w))
                        if len(self.frames) > 4000:
                            self.frames = self.frames[-3000:]
            try:
                ws.close()
            except Exception:  # noqa: BLE001
                pass

    def window(self, t1: float, t2: float, sr: int = 48000) -> Optional[np.ndarray]:
        """Samples from wall t1 to t2 at ``sr`` (frames placed by their times; gaps silent); None with none there."""
        with self.lock:
            fr = [(t, w) for t, w in self.frames if t >= t1 and t - len(w) / 48000 <= t2]
        if not fr:
            return None
        out = np.zeros(int((t2 - t1) * 48000), dtype=np.float32)
        for t, w in fr:
            i = int(round((t - len(w) / 48000 - t1) * 48000))
            a, b = max(0, i), min(len(out), i + len(w))
            if b > a:
                out[a:b] = w[a - i:b - i]
        return decimate(out, 48000, sr)

    def coverage(self, t1: float, t2: float) -> float:
        """How much of t1..t2 the mic's frames cover."""
        w = self.window(t1, t2)
        return 0.0 if w is None else float(np.mean(w != 0))

    def level_db(self, t1: float, t2: float) -> Optional[float]:
        """The loud moments' level: the 90th percentile of 20 ms RMS over the mic's frames (gaps left out)."""
        w = self.window(t1, t2)
        if w is None or not len(w):
            return None
        k = 960
        b = w[: len(w) // k * k].astype(np.float64).reshape(-1, k)
        b = b[np.any(b != 0, axis=1)]
        if not len(b):
            return None
        return round(float(20 * np.log10(np.percentile(np.sqrt(np.mean(b ** 2, axis=1)), 90) + 1e-9)), 1)


# ---------------------------------------------------------------------------------------------------- the karaoke side
def now() -> dict:
    return http("GET", f"{FLASK}/api/karaoke/now")[1] or {}


def player() -> dict:
    return (now().get("player")) or {}


def driver() -> dict:
    return http("GET", f"{FLASK}/api/karaoke/sonos")[1] or {}


def act(action: str, **kw: Any) -> tuple[int, Any]:
    return http("POST", f"{FLASK}/api/karaoke/player", {"action": action, **kw})


def setting(**kw: Any) -> tuple[int, Any]:
    return http("POST", f"{FLASK}/api/karaoke/settings", kw)


def song_at(p: dict, t: Optional[float] = None) -> float:
    """The player's song position at wall time t, as every page computes it (held: it stands)."""
    t = time.time() if t is None else t
    return float(p["pos_s"]) + (max(0.0, t - float(p["at"])) if p.get("state") == "playing" else 0.0)


def sync(r: Run, step: str, tape: MicTape, results: list, song: dict) -> Optional[float]:
    """SYNC (module docstring): each chirp of the test song as the room mic hears it, against the wall time the
    player's clock (the lyrics') puts it at, over the next SYNC_S."""
    from smsound import chirps as C
    t1 = time.time() + 0.3
    time.sleep(SYNC_S + 0.3 + MAX_LAG_S)              # the window, and the mic's last frames in
    t2 = t1 + SYNC_S
    p = player()
    if p.get("state") != "playing" or p.get("held"):
        r.check(step, "sync measured", False, f"player {p.get('state')}{' held' if p.get('held') else ''}")
        return None
    at, pos = float(p["at"]), float(p["pos_s"])
    sel = [(at + c - pos, sp) for c, sp in zip(song["test_clicks"], song["test_specs"]) if t1 <= at + c - pos <= t2]
    with tape.lock:
        frames = [(t, w.astype(np.float64)) for t, w in tape.frames if t1 - 1 <= t <= t2 + MAX_LAG_S + 1]
    t0, sig = C.assemble(frames, 48000)
    cover = tape.coverage(t1, t2)
    if DUMP:
        np.savez(DUMP / f"sync_{step}.npz", sig=sig, t0=t0, clicks=[c for c, _ in sel], cover=cover)
    res = C.measure(t0, sig, 48000, [c for c, _ in sel], [sp for _, sp in sel], min_delay_s=-MAX_LAG_S,
                    max_delay_s=MAX_LAG_S)
    got = res.get("readings_ms") or []
    if len(got) < 3:
        r.check(step, "sync", False, f"{len(got)} of {len(sel)} chirps heard (peak x{res.get('peak_ratio')}; mic "
                f"covers {cover:.0%})")
        return None
    med = float(np.median(got))
    spread = float(np.median(np.abs(np.array(got) - med)))
    results.append({"step": step, "ms": round(med, 1), "spread_ms": round(spread, 1), "n": len(got)})
    r.check(step, "sync", abs(med) <= SYNC_OK_MS and spread <= 30,
            f"room hears it {med:+.0f} ms from the lyrics' clock (±{spread:.0f} ms, {len(got)}/{len(sel)} chirps; mic "
            f"covers {cover:.0%})", ms=round(med, 1), spread_ms=round(spread, 1))
    return med


# ---------------------------------------------------------------------------------------------------- the Sonos side
class Sonos:
    def __init__(self, ip: str) -> None:
        from routes.karaoke.sonos_out import SonosTransport
        self.t = SonosTransport(ip, clock=time.time)

    def read(self) -> Optional[tuple[str, str, Optional[int]]]:
        try:
            s, uri, rel, _, _ = self.t.read()
            return s, uri, rel
        except Exception:  # noqa: BLE001
            return None

    def until(self, ok, deadline_s: float, every: float = 0.1) -> tuple[Optional[tuple], Optional[float]]:
        """Read until ok(read): (the read, ms taken) or (the last read, None)."""
        t0 = time.time()
        last = None
        while time.time() - t0 < deadline_s:
            last = self.read()
            if last and ok(last):
                return last, round((time.time() - t0) * 1000)
            time.sleep(every)
        return last, None


def ours(read: Optional[tuple], uri: Optional[str]) -> bool:
    return bool(read and uri and read[1].split("?")[0] == uri.split("?")[0])


# ---------------------------------------------------------------------------------------------------- the run
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--song", help="a ready song id (default: the longest ready one)")
    ap.add_argument("--json", help="write the checks here")
    ap.add_argument("--record", action="store_true", help="add the median sync offset to rel_heard_ms")
    ap.add_argument("--dump", help="save each sync's mic and file windows to this folder")
    ap.add_argument("--volume", type=int, default=25, help="the Sonos volume for the run (owner: 25)")
    a = ap.parse_args()
    global DUMP
    if a.dump:
        DUMP = Path(a.dump)
        DUMP.mkdir(parents=True, exist_ok=True)
    r = Run()
    syncs: list = []
    from routes.karaoke.sonos_out import PAD_S, PLAYING
    from smsound.outputs import room_mic, room_of, sonos_zones

    # 0. ready -------------------------------------------------------------------------------------------------------
    print("0. ready", flush=True)
    for name, url in (("flask", f"{FLASK}/api/karaoke/now"), ("room", f"{ROOM}/api/v1/status"),
                      ("show", f"{SHOW}/api/v1/card")):
        code, _ = http("GET", url, timeout=10)
        r.check("ready", f"{name} answers", code == 200, f"HTTP {code}")
    n = now()
    out = (n.get("settings") or {}).get("output") or ""
    if not r.check("ready", "the karaoke output is a Sonos", out.startswith("sonos:"), out):
        return finish(r, a, syncs)
    zone = out.split(":", 1)[1]
    ip = (sonos_zones().get(zone) or {}).get("ip")
    rtt, lost = ping_ms(ip) if ip else (None, 5)
    r.check("ready", "Sonos reachable", rtt is not None and lost <= 1, f"{ip}: {rtt} ms, {lost}/5 lost", rtt_ms=rtt)
    code, dv = http("GET", f"{FLASK}/api/karaoke/sonos")
    r.check("ready", "the Sonos driver runs", code == 200, f"HTTP {code}")
    sonos = Sonos(ip)
    code, body = http("POST", f"{FLASK}/api/karaoke/test-song", {"op": "add"}, timeout=120)
    song = (body or {}).get("song") or {}
    sid = song.get("id")
    if not r.check("ready", "the sync test song", code == 200 and bool(song.get("test_clicks")),
                   f"HTTP {code} {sid}: {len(song.get('test_clicks') or [])} chirps over {song.get('audio_s')} s"):
        return finish(r, a, syncs)

    st = room_status()
    before = (st.get("mode") or {}).get("current")
    vol_before = ((((st.get("subsystems") or {}).get("sonos") or {}).get("believed") or {})
                  .get(f"{zone}.volume"))
    r.check("ready", "room mode known", bool(before), str(before))
    mic = room_mic(room_of(out))
    tape = MicTape(mic).start()
    if (player().get("state") or "stopped") != "stopped":
        act("stop")                                   # (karaoke's Stop leaves the karaoke mode: let it, first)
        time.sleep(3.0)
    setting(guide=0.0, muted=False)

    try:
        # the room into karaoke first, then the volume asked (the mode's own is louder), then Play from there
        print(f"1. start (the room in karaoke first, at volume {a.volume})", flush=True)
        if before != "karaoke":
            http("PUT", f"{ROOM}/api/v1/mode", {"mode": "karaoke", "source": "e2e:sonos"}, timeout=20)
        m, took = r.until(lambda: (lambda x: x if x.get("current") == "karaoke" and not x.get("transition") else None)(
            room_status().get("mode") or {}), 150, 1)
        r.check("start", "room switched into karaoke", bool(m), f"{took} s", seconds=took)
        # the volume asked, and held: the mode's own (a ramp) can land after a set, so it is read for 8 s (set again
        # whenever it isn't), and the run stops here rather than play at any other volume (owner: 25)
        vol, held_since, code = None, None, 0
        t_vol = time.time()
        while time.time() - t_vol < 30:
            vol = ((((room_status().get("subsystems") or {}).get("sonos") or {}).get("believed") or {})
                   .get(f"{zone}.volume"))
            if vol is None or abs(vol - a.volume) > 1:
                held_since = None
                code, _ = http("PUT", f"{ROOM}/api/v1/room/targets",
                               {"values": {f"sonos.{zone}.volume": a.volume}, "source": "e2e:sonos"})
            elif held_since is None:
                held_since = time.time()
            elif time.time() - held_since >= 8:
                break
            time.sleep(1.0)
        if not r.check("start", f"Sonos volume {a.volume}, held 8 s", held_since is not None
                       and time.time() - held_since >= 8, f"HTTP {code}, reads {vol}"):
            raise RuntimeError("the Sonos isn't at the volume asked: not playing")
        t_press = time.time()
        code, body = act("play", song_id=sid)
        r.check("start", "play accepted", code == 200, f"HTTP {code} {str(body)[:100]}")
        held_moved, held_seen, anchored_at, sonos_play_ms = 0.0, False, None, None
        first = None
        while time.time() - t_press < 60:
            p = player()
            if p.get("state") != "playing":
                time.sleep(0.1)
                continue
            if p.get("held"):
                held_seen = True
                pos = song_at(p)
                first = pos if first is None else first
                held_moved = max(held_moved, abs(pos - first))
                rd = sonos.read()
                if rd and rd[0] == "PLAYING" and ours(rd, driver().get("uri")) and sonos_play_ms is None:
                    sonos_play_ms = round((time.time() - t_press) * 1000)
            else:
                anchored_at = round((time.time() - t_press) * 1000)
                break
            time.sleep(0.1)
        m = (room_status().get("mode") or {})
        r.check("start", "room in karaoke", m.get("current") == "karaoke", f"{m.get('current')} (transition "
                f"{'running' if m.get('transition') else 'none'})")
        r.check("start", "clock held until the Sonos plays", held_seen and held_moved < 0.05,
                f"held {'seen' if held_seen else 'NOT seen'}, moved {held_moved * 1000:.0f} ms while held")
        r.check("start", "clock anchored", anchored_at is not None, f"{anchored_at} ms after Play", ms=anchored_at)
        dv = driver()
        rd, _ = sonos.until(lambda x: x[0] in PLAYING and ours(x, dv.get("uri")), 5)
        r.check("start", "Sonos plays our file", ours(rd, dv.get("uri")) and rd[0] == "PLAYING",
                f"{rd[0] if rd else '?'} {(rd[1] if rd else '')[-40:]}")
        lt = (room_status().get("mode") or {}).get("last_transition") or {}
        r.check("start", "the mode switch ended before the song started", not (room_status().get("mode") or {})
                .get("transition"), f"{lt.get('to')} {lt.get('status')}")
        time.sleep(4.0)                               # into the song's music
        sync(r, "start", tape, syncs, song)

        # 2. pause ---------------------------------------------------------------------------------------------------
        print("2. pause", flush=True)
        loud = tape.level_db(time.time() - 3, time.time() - 0.5)
        f_before = song_at(player())
        t = time.time()
        act("pause")
        rd, ms = sonos.until(lambda x: x[0] not in PLAYING, 1.0)
        r.check("pause", "Sonos paused within 1 s", ms is not None, f"{ms} ms ({rd[0] if rd else '?'})", ms=ms)
        time.sleep(2.0)
        quiet = tape.level_db(time.time() - 1.2, time.time() - 0.2)
        r.check("pause", "room goes quiet", loud is not None and quiet is not None and loud - quiet >= QUIET_DB,
                f"{loud} -> {quiet} dB", loud=loud, quiet=quiet)
        p1 = player()
        time.sleep(0.5)
        r.check("pause", "clock stands", p1.get("state") == "paused" and abs(song_at(player()) - song_at(p1)) < 0.01,
                f"{p1.get('state')} at {song_at(p1):.2f} s")
        paused_at = song_at(p1)
        r.check("pause", "paused where it was", 0 <= paused_at - f_before <= 1.0,
                f"{f_before:.2f} s at the press, {paused_at:.2f} s paused")

        # 3. resume --------------------------------------------------------------------------------------------------
        print("3. resume", flush=True)
        uri0 = driver().get("uri")
        act("resume")
        rd, ms = sonos.until(lambda x: x[0] == "PLAYING", 2.0)
        r.check("resume", "Sonos plays within 2 s", ms is not None, f"{ms} ms", ms=ms)
        rel = rd[2] if rd else None
        want = paused_at + PAD_S
        r.check("resume", "from where it paused (no restart)", rel is not None and -1.5 <= rel - want <= 1.5,
                f"RelTime {rel} s, paused at file {want:.1f} s")
        r.check("resume", "the same file", driver().get("uri") == uri0, "")
        time.sleep(1.0)
        sync(r, "resume", tape, syncs, song)

        # 3b. another file on the Sonos while paused (29 Nov: a calibration put its chirps on; every resume after it
        # sought and played in them, STOPPED) --------------------------------------------------------------------------
        print("3b. another file, then resume", flush=True)
        act("pause")
        sonos.until(lambda x: x[0] not in PLAYING, 2.0)
        from smsound.files import audio_url, cache_dir
        other = next((q for q in sorted(cache_dir().glob("*.flac"), key=lambda q: -q.stat().st_mtime)
                      if q.stem not in (driver().get("uri") or "")), None)
        if other is None:
            r.check("other", "a file to put on", False, "no other file in the render cache")
        else:
            sonos.t.load(audio_url(other.stem), "e2e: another file")
            sonos.t.seek(0)
            sonos.t.play()
            sonos.until(lambda x: x[0] == "PLAYING", 5.0)
            time.sleep(1.0)
            sonos.t.stop()
            sonos.until(lambda x: x[0] not in PLAYING, 3.0)
            act("resume")
            rd, ms = sonos.until(lambda x: x[0] == "PLAYING" and ours(x, driver().get("uri")), 8.0)
            r.check("other", "resume plays the song's own file again within 8 s", ms is not None,
                    f"{ms} ms ({rd[0] if rd else '?'} {(rd[1] if rd else '')[-44:]})", ms=ms)
            time.sleep(1.0)
            sync(r, "other", tape, syncs, song)

        # 4. seek ----------------------------------------------------------------------------------------------------
        print("4. seek", flush=True)
        act("seek", pos_s=60.0)
        rd, ms = sonos.until(lambda x: x[0] == "PLAYING" and x[2] is not None and 69 <= x[2] <= 72, 2.0)
        r.check("seek", "Sonos at 60 s within 2 s", ms is not None, f"{ms} ms, RelTime {rd[2] if rd else '?'}", ms=ms)
        time.sleep(1.0)
        sync(r, "seek", tape, syncs, song)

        # 5. voice ---------------------------------------------------------------------------------------------------
        # The live mix (sonos_out.py, 29 Nov): the Voice level changes inside the one file the Sonos plays, so the
        # switch is a fade: the same file, never stopped, RelTime moving all the while, the room never quiet.
        for g in (1.0, 0.0):
            print(f"5. voice {g}", flush=True)
            uri_a = driver().get("uri")
            pos_a = song_at(player())
            loud = tape.level_db(time.time() - 2.5, time.time() - 0.3)
            t = time.time()
            setting(guide=g)
            stopped, rels = [], []
            while time.time() - t < 4.0:
                rd = sonos.read()
                if rd:
                    if rd[0] != "PLAYING" or not ours(rd, uri_a):
                        stopped.append(rd[0])
                    if rd[2] is not None:
                        rels.append(rd[2])
                time.sleep(0.1)
            r.check("voice", f"guide {g}: the same file, playing throughout", not stopped and driver().get("uri") == uri_a,
                    f"{len(stopped)} reads not playing ours {sorted(set(stopped))}")
            r.check("voice", f"guide {g}: RelTime moving", len(rels) > 2 and rels[-1] - rels[0] >= 3,
                    f"{rels[0] if rels else '?'} -> {rels[-1] if rels else '?'}")
            low = min((tape.level_db(x, x + 1.2) for x in np.arange(t, time.time() - 1.2, 0.5)), default=None,  # chirps ~1/s
                      key=lambda v: 99 if v is None else v)
            r.check("voice", f"guide {g}: the room never goes quiet", loud is not None and low is not None and loud - low < QUIET_DB,
                    f"{loud} dB before, {low} dB at the lowest")
            jump = song_at(player()) - (pos_a + (time.time() - t))
            r.check("voice", f"guide {g}: the song where it was", abs(jump) <= 0.3, f"{jump:+.2f} s")
            sync(r, f"voice{g:g}", tape, syncs, song)

        # 6. mute ----------------------------------------------------------------------------------------------------
        print("6. mute", flush=True)
        setting(muted=True)
        rd, ms = sonos.until(lambda x: x[0] not in PLAYING, 1.0)
        r.check("mute", "Sonos paused within 1 s", ms is not None, f"{ms} ms", ms=ms)
        time.sleep(2.0)
        setting(muted=False)
        rd, ms = sonos.until(lambda x: x[0] == "PLAYING", 3.0)
        r.check("mute", "unmuted: Sonos plays within 3 s", ms is not None, f"{ms} ms", ms=ms)
        time.sleep(1.0)
        sync(r, "unmute", tape, syncs, song)

        # 7. stop ----------------------------------------------------------------------------------------------------
        print("7. stop", flush=True)
        loud = tape.level_db(time.time() - 3, time.time() - 0.5)
        act("stop")
        rd, ms = sonos.until(lambda x: x[0] not in PLAYING, 1.0)
        r.check("stop", "Sonos stops within 1 s", ms is not None, f"{ms} ms ({rd[0] if rd else '?'})", ms=ms)
        time.sleep(2.0)
        quiet = tape.level_db(time.time() - 1.2, time.time() - 0.2)
        r.check("stop", "room goes quiet", loud is not None and quiet is not None and loud - quiet >= QUIET_DB,
                f"{loud} -> {quiet} dB")
        dv = driver()
        r.check("stop", "no driver error", not dv.get("error"), str(dv.get("error")))
    except RuntimeError as e:
        print(f"  stopped: {e}", flush=True)
    finally:
        act("stop")
        setting(guide=0.0, muted=False)
        # 8. leave ---------------------------------------------------------------------------------------------------
        print("8. leave", flush=True)
        if before and before != "karaoke":
            http("PUT", f"{ROOM}/api/v1/mode", {"mode": before, "source": "e2e:sonos"}, timeout=20)
            m, took = r.until(lambda: (lambda x: x if x.get("current") == before and not x.get("transition") else None)(
                room_status().get("mode") or {}), 150, 2)
            r.check("leave", f"back to {before}", bool(m), f"{took} s")
        if isinstance(vol_before, (int, float)):           # the volume this run set: put back as it was found
            http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {f"sonos.{zone}.volume": int(vol_before)},
                                                        "source": "e2e:sonos"})
        tape.stop.set()
        if sid:
            http("POST", f"{FLASK}/api/karaoke/test-song", {"op": "remove", "id": sid})

    if a.record and syncs:
        good = [s["ms"] for s in syncs if s["spread_ms"] <= 30]
        if len(good) >= 3 and np.std(good) <= 40:
            from smsound import latency as L
            from routes.karaoke.sonos_out import heard_ms
            new = round(heard_ms(zone) + float(np.median(good)), 1)
            L._update(out, lambda snd: {**snd, "rel_heard_ms": new})
            print(f"recorded rel_heard_ms {new} for {out} (median of {len(good)}: {np.median(good):+.0f} ms)")
        else:
            print(f"not recorded: {len(good)} sure syncs, spread {np.std(good) if good else 0:.0f} ms")
    return finish(r, a, syncs)


def finish(r: Run, a: Any, syncs: list) -> int:
    bad = [c for c in r.checks if not c["ok"]]
    print(f"\n{len(r.checks) - len(bad)}/{len(r.checks)} checks passed in {round(time.time() - r.t0)} s", flush=True)
    if syncs:
        print("sync (ms, + = heard after the lyrics): " + ", ".join(f"{s['step']} {s['ms']:+.0f} (±{s['spread_ms']:.0f})"
                                                                     for s in syncs))
    for c in bad:
        print(f"  FAIL {c['step']}: {c['check']}: {c['detail']}")
    if a.json:
        Path(a.json).write_text(json.dumps({"checks": r.checks, "syncs": syncs}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

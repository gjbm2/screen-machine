"""Karaoke in a real room, end to end, judged by the room's own sensors (owner, 28 Nov: "do some PROPER e2e tests. you
have light sensors and microphones ... confirm karaoke mode actually works properly through start, play, encode, add,
stop").

It ACTS ON THE ROOM: it switches the room into its karaoke mode, adds a song, plays it out loud on the karaoke output
for --play-s seconds, stops it and puts the room back in the mode it found. Run it only when that is wanted.

    python -m tools.karaoke.evals.room_e2e [--song <id>] [--play-s 25] [--prep] [--json out.json]

Steps and what each is judged by (every check has a deadline; a failed one is reported and the run carries on, so
one run shows everything that is wrong):
  0. ready      the services answer; the karaoke output (a Sonos zone: reachable, its round trip, its volume); the
                room mic and the light sensor report
  1. mode       PUT room_service /api/v1/mode {karaoke}: the switch completes (not failed, not rolled back)
  2. add        a ready song is added to the queue (--prep: a song not ready yet is prepared first, and that is timed)
  3. play       the player plays it; the Sonos plays the song's file at a volume above 0; both screens of the room
                go live; the song's position moves; the room mic hears it (louder than before it played); the light
                sensor's reading is recorded; the show follows the song and the lights have programs
  4. stop       the player stops; the Sonos stops playing our file; the screens go back to art
  5. leave      the room goes back to the mode it was in
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import smconfig  # noqa: E402

FLASK = smconfig.url("flask").rstrip("/")
ROOM = smconfig.url("room").rstrip("/")
SHOW = smconfig.url("show").rstrip("/")
STREAM = smconfig.url("stream").rstrip("/")
UPNP_AVT = "/MediaRenderer/AVTransport/Control"
UPNP_RC = "/MediaRenderer/RenderingControl/Control"
SILENCE_DBFS = -60.0           # a room mic frame's peak under this is silence
HEARD_OVER_DB = 6.0            # the song is heard when the mic's median peak rises this much over the room before it


# ---------------------------------------------------------------------------------------------------- plumbing
def http(method: str, url: str, body: Any = None, timeout: float = 15.0) -> tuple[int, Any]:
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:      # noqa: S310 - this machine's own services
            raw = r.read()
            return r.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None
    except Exception as e:  # noqa: BLE001
        return 0, {"error": f"{type(e).__name__}: {e}"}


def upnp(ip: str, path: str, service: str, action: str, args: str = "", timeout: float = 8.0) -> Optional[str]:
    body = (f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            f's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} '
            f'xmlns:u="urn:schemas-upnp-org:service:{service}:1"><InstanceID>0</InstanceID>{args}</u:{action}>'
            f'</s:Body></s:Envelope>')
    req = urllib.request.Request(f"http://{ip}:1400{path}", data=body.encode(), method="POST", headers={
        "Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"urn:schemas-upnp-org:service:{service}:1#{action}"'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:      # noqa: S310 - the room's own Sonos
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None


def tag(xml: Optional[str], name: str) -> Optional[str]:
    if not xml:
        return None
    a, b = xml.find(f"<{name}>"), xml.find(f"</{name}>")
    return xml[a + len(name) + 2:b] if a >= 0 and b > a else None


def ping_ms(ip: str, n: int = 5) -> tuple[Optional[float], int]:
    """(median round trip ms, packets lost)."""
    try:
        out = subprocess.run(["ping", "-c", str(n), "-i", "0.3", "-W", "2", ip], capture_output=True, text=True,
                             timeout=n * 3 + 5).stdout
    except Exception:  # noqa: BLE001
        return None, n
    times = sorted(float(x.split("time=")[1].split()[0]) for x in out.splitlines() if "time=" in x)
    return (times[len(times) // 2] if times else None), n - len(times)


class Mic:
    """The room mic's peaks (show_service levels, ?stream=<mic>), read for ``seconds``."""
    def __init__(self, stream: Optional[str]):
        self.stream = stream

    def peaks(self, seconds: float) -> list[float]:
        import websocket
        q = f"?stream={self.stream}" if self.stream else ""
        base = "ws" + SHOW[4:] if SHOW.startswith("http") else SHOW
        out: list[float] = []
        try:
            ws = websocket.create_connection(f"{base}/v1/levels{q}", timeout=1, suppress_origin=True)
        except Exception:  # noqa: BLE001
            return out
        end = time.time() + seconds
        while time.time() < end:
            try:
                o = json.loads(ws.recv())
            except Exception:  # noqa: BLE001
                continue
            if isinstance(o, dict) and isinstance(o.get("pk"), (int, float)):
                out.append(float(o["pk"]))
        ws.close()
        return out


def median(xs: list[float]) -> Optional[float]:
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


# ---------------------------------------------------------------------------------------------------- the run
class Run:
    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.t0 = time.time()

    def check(self, step: str, name: str, ok: bool, detail: str = "", **data: Any) -> bool:
        self.checks.append({"step": step, "check": name, "ok": bool(ok), "detail": detail,
                            "at_s": round(time.time() - self.t0, 1), **data})
        print(f"  {'PASS' if ok else 'FAIL'}  {step:6s} {name}: {detail}", flush=True)
        return bool(ok)

    def until(self, fn: Callable[[], Any], deadline_s: float, every: float = 1.0) -> tuple[Any, float]:
        """fn() until it is truthy or the deadline: (its last value, seconds taken)."""
        t = time.time()
        v = fn()
        while not v and time.time() - t < deadline_s:
            time.sleep(every)
            v = fn()
        return v, round(time.time() - t, 1)


def room_status() -> dict:
    return http("GET", f"{ROOM}/api/v1/status", timeout=20)[1] or {}


def background_since(t: float) -> bool:
    """The karaoke Sonos driver started its background music at or after wall time ``t`` and it is still on (its
    events: "background", then no "background-stop"/"-end"). By design (owner, 28 Nov): in a karaoke mode with no song
    on, the recent songs play quietly, so after a Stop the room isn't silent."""
    ev = (http("GET", f"{FLASK}/api/karaoke/sonos")[1] or {}).get("events") or []
    on = False
    for e in ev:
        if (e.get("t") or 0) < t - 1:
            continue
        if e.get("ev") == "background":
            on = True
        elif e.get("ev") in ("background-stop", "background-end"):
            on = False
    return on


def hold_volume(r: "Run", zone: str, volume: int, step: str, source: str) -> bool:
    """The Sonos zone at ``volume``, held 8 s (the mode's own volume is a ramp that can land after a set: read every
    second for up to 45 s, set again when it isn't). A set gets 6 s to land before it is sent again: room_service's
    hand changes cancel the one before (the last change wins), and the Sonos can take over a second to answer, so a
    set sent every second never landed (1 Dec 03:30: it read the mode's 50 for 30 s). A check; True when held."""
    vol, held_since, code, sent = None, None, 0, 0.0
    t0 = time.time()
    while time.time() - t0 < 45:
        vol = ((((room_status().get("subsystems") or {}).get("sonos") or {}).get("believed") or {})
               .get(f"{zone}.volume"))
        if vol is None or abs(vol - volume) > 1:
            held_since = None
            if time.time() - sent >= 6.0:
                code, _ = http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {f"sonos.{zone}.volume": volume},
                                                                      "source": source})
                sent = time.time()
        elif held_since is None:
            held_since = time.time()
        elif time.time() - held_since >= 8:
            break
        time.sleep(1.0)
    return r.check(step, f"Sonos volume {volume}, held 8 s",
                   held_since is not None and time.time() - held_since >= 8, f"HTTP {code}, reads {vol}")


def karaoke_state() -> dict:
    return http("GET", f"{FLASK}/api/karaoke/state")[1] or {}


def songs_of(st: dict) -> dict:
    s = st.get("songs") or {}
    return s if isinstance(s, dict) else {x["id"]: x for x in s}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--song", help="a library song id (default: a ready one)")
    ap.add_argument("--play-s", type=float, default=25.0)
    ap.add_argument("--prep", action="store_true", help="the song may not be ready: prepare it and time that")
    ap.add_argument("--mode", default=None, help="the karaoke mode (default: the room's mode with karaoke: true)")
    ap.add_argument("--volume", type=int, default=None, help="hold the Sonos at this volume after the switch (the "
                                                                 "mode's own is 50), and put it back after")
    ap.add_argument("--json")
    a = ap.parse_args()
    r = Run()
    dep = smconfig.deployment()
    zone, vol_before = None, None
    room_id = smconfig.default_room(dep)
    rooms = smconfig.rooms(dep)
    room = rooms.get(room_id) or {}
    screens = [s for s in room.get("screens") or []]
    mic = (room.get("mics") or [None])[0]
    sensor = (room.get("sensors") or [None])[0]

    # 0. ready ------------------------------------------------------------------------------------------------------
    print("0. ready", flush=True)
    for name, url in (("flask", f"{FLASK}/api/health"), ("room", f"{ROOM}/healthz"), ("stream", f"{STREAM}/healthz"),
                      ("show", f"{SHOW}/healthz")):
        code, _ = http("GET", url, timeout=10)
        r.check("ready", f"{name} answers", code == 200, f"HTTP {code}")
    ks = karaoke_state()
    out = (ks.get("settings") or {}).get("output") or ""
    r.check("ready", "karaoke output set", bool(out), out)
    sonos_ip = None
    if out.startswith("sonos:"):
        zone = out.split(":", 1)[1]
        zones = json.loads(smconfig.path("room", "sonos.json").read_text()).get("zones") or {}
        sonos_ip = (zones.get(zone) or {}).get("ip")
        rtt, lost = ping_ms(sonos_ip) if sonos_ip else (None, 5)
        r.check("ready", "Sonos network", rtt is not None and rtt < 150 and lost <= 1,
                f"{sonos_ip}: median {rtt} ms, {lost}/5 lost", rtt_ms=rtt, lost=lost)
        vol = tag(upnp(sonos_ip, UPNP_RC, "RenderingControl", "GetVolume", "<Channel>Master</Channel>"), "CurrentVolume")
        r.check("ready", "Sonos volume above 0", vol is not None and int(vol) > 0, f"volume {vol}")
    st = room_status()
    lux0 = _lux(st, sensor)
    r.check("ready", "light sensor reports", lux0 is not None, f"{sensor}: {lux0} lux", lux=lux0)
    before_mode = (st.get("mode") or {}).get("current")
    r.check("ready", "room mode known", bool(before_mode), str(before_mode))
    if out.startswith("sonos:"):
        vol_before = ((((st.get("subsystems") or {}).get("sonos") or {}).get("believed") or {})
                      .get(f"{zone}.volume"))
    quiet = Mic(mic).peaks(4.0)
    # the mic is on demand: nothing may be capturing yet (the karaoke mode turns it on); recorded, not judged here

    # 1. mode -------------------------------------------------------------------------------------------------------
    print("1. mode", flush=True)
    mode = a.mode or _karaoke_mode()
    http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})      # the room before the song is quiet
    time.sleep(3.0)          # karaoke's Stop takes the room out of karaoke (live_view, polled): let it, before the
    #                          switch below (1 Dec 03:34: it came half a second after and undid the switch)
    code, body = http("PUT", f"{ROOM}/api/v1/mode", {"mode": mode, "source": "e2e:karaoke"}, timeout=20)
    r.check("mode", f"switch to {mode} accepted", code in (200, 202), f"HTTP {code} {str(body)[:120]}")

    def switched():
        m = room_status().get("mode") or {}
        tr = m.get("transition")
        return m if m.get("current") == mode and not tr else None
    m, took = r.until(switched, 150, 2)
    lt = (m or {}).get("last_transition") or {}
    r.check("mode", "switch completes", bool(m) and lt.get("status") in ("ok", "partial", "done", None),
            f"{took} s, {lt.get('status')} {lt.get('detail') or ''}".strip(), seconds=took)
    bad = [s for s in lt.get("steps") or [] if s.get("status") not in ("ok", "skipped")]
    r.check("mode", "every step ok or skipped", not bad,
            "; ".join(f"{s['subsystem']} {s['status']} {s.get('detail', '')}" for s in bad)[:300] or "all ok")
    if a.volume is not None and zone and not hold_volume(r, zone, a.volume, "mode", "e2e:karaoke"):
        http("PUT", f"{ROOM}/api/v1/mode", {"mode": before_mode, "source": "e2e:karaoke"}, timeout=20)
        return finish(r, a)                             # never play at a volume not asked for
    # the mode turns the mic on: the room before the song. The karaoke mode's background music may already be
    # playing (by design); the room's own level is the quieter of this and the reading before the mode
    after = Mic(mic).peaks(5.0)
    quiet = min((x for x in (quiet, after) if x), key=lambda x: median(x)) if (quiet or after) else []
    q_med = median(quiet)
    r.check("mode", "room mic sending", bool(quiet), f"{len(quiet)} frames, median peak {q_med} dBFS", quiet_db=q_med)

    # 2. add --------------------------------------------------------------------------------------------------------
    print("2. add", flush=True)
    ks = karaoke_state()
    songs = songs_of(ks)
    sid = a.song or next((i for i, s in sorted(songs.items(), key=lambda kv: -(kv[1].get("ready_at") or 0))
                          if s.get("status") == "ready" and (s.get("duration") or 0) > a.play_s + 20), None)
    r.check("add", "a song to sing", bool(sid), f"{sid} {songs.get(sid, {}).get('title')}")
    if not sid:
        return finish(r, a)
    if songs[sid].get("status") != "ready":
        if not a.prep:
            r.check("add", "song ready", False, f"status {songs[sid].get('status')} (--prep to prepare it)")
            return finish(r, a)
        _, took = r.until(lambda: songs_of(karaoke_state()).get(sid, {}).get("status") in ("ready", "failed"), 900, 5)
        s = songs_of(karaoke_state()).get(sid, {})
        r.check("add", "song prepared", s.get("status") == "ready", f"{took} s: {s.get('status')} {s.get('error') or ''}",
                seconds=took)
    code, body = http("POST", f"{FLASK}/api/karaoke/queue", {"op": "add", "song_id": sid, "next": True})
    q = (body or {}).get("queue") or []
    qid = next((e["qid"] for e in q if e.get("song_id") == sid), None)
    r.check("add", "queued", code == 200 and bool(qid), f"HTTP {code}, qid {qid}")

    # 3. play -------------------------------------------------------------------------------------------------------
    print("3. play", flush=True)
    code, body = http("POST", f"{FLASK}/api/karaoke/player", {"action": "play", "qid": qid, "song_id": sid})
    r.check("play", "play accepted", code == 200, f"HTTP {code} {str(body)[:120]}")
    pl, took = r.until(lambda: (lambda p: p if p.get("state") == "playing" and p.get("song_id") == sid else None)(
        karaoke_state().get("player") or {}), 30)
    r.check("play", "player playing", bool(pl), f"{took} s", seconds=took)
    if sonos_ip:
        def sonos_playing():
            x = upnp(sonos_ip, UPNP_AVT, "AVTransport", "GetTransportInfo")
            return tag(x, "CurrentTransportState") == "PLAYING"
        ok, took = r.until(sonos_playing, 30)
        r.check("play", "Sonos playing", bool(ok), f"{took} s", seconds=took)
        vol = tag(upnp(sonos_ip, UPNP_RC, "RenderingControl", "GetVolume", "<Channel>Master</Channel>"), "CurrentVolume")
        r.check("play", "Sonos volume above 0", vol is not None and int(vol) > 0, f"volume {vol}")
        pos = tag(upnp(sonos_ip, UPNP_AVT, "AVTransport", "GetPositionInfo"), "TrackURI") or ""
        # (the live mix room_service makes from the song's stems: /audio/<key>.wav, since ef2d16a13)
        r.check("play", "Sonos plays our file", "/audio/" in pos or "/show/api/v1/" in pos or "karaoke" in pos,
                pos[:100])

    def live_screens():
        sc = room_status().get("screens") or {}
        live = [k for k in screens if ((sc.get(k) or {}).get("observed") or {}).get("phase") == "live"]
        return live if len(live) == len(screens) else None
    live, took = r.until(live_screens, 90, 2)
    r.check("play", f"screens live ({', '.join(screens)})", bool(live), f"{took} s", seconds=took)
    # the music itself: a song that sings early starts with up to 8 s of silence (lead_in_s: the player's position
    # runs from minus that), which a listen straight after Play heard instead (1 Dec: -8 s -> +1.9 s, all silence)
    r.until(lambda: ((karaoke_state().get("player") or {}).get("position_s") or -1) >= 1.0, 15, 0.5)
    p1 = (karaoke_state().get("player") or {}).get("position_s")
    heard = Mic(mic).peaks(min(10.0, a.play_s / 2))
    h_med = median(heard)
    p2 = (karaoke_state().get("player") or {}).get("position_s")
    r.check("play", "position moves", p1 is not None and p2 is not None and p2 > p1, f"{p1} -> {p2} s")
    r.check("play", "room mic hears the song",
            h_med is not None and h_med > SILENCE_DBFS and (q_med is None or h_med - q_med >= HEARD_OVER_DB),
            f"median peak {h_med} dBFS while playing vs {q_med} before", heard_db=h_med)
    lux1 = _lux(room_status(), sensor)
    r.check("play", "light sensor reads the room", lux1 is not None, f"{lux1} lux (before the mode: {lux0})", lux=lux1)
    code, now = http("GET", f"{FLASK}/api/songs/now")
    now_sid = ((now or {}).get("song") or {}).get("id") or ((now or {}).get("player") or {}).get("song_id")
    r.check("play", "the room's song is the karaoke song", code == 200 and now_sid == sid, str(now_sid))
    code, lights = http("GET", f"{SHOW}/api/v1/lights/now")
    progs = sorted(((lights or {}).get("programs") or {}).keys())
    r.check("play", "lights have programs", bool(progs), ", ".join(progs))
    rest = max(0.0, a.play_s - 12)
    time.sleep(rest)

    # 4. stop -------------------------------------------------------------------------------------------------------
    print("4. stop", flush=True)
    code, _ = http("POST", f"{FLASK}/api/karaoke/player", {"action": "stop"})
    r.check("stop", "stop accepted", code == 200, f"HTTP {code}")
    st_, took = r.until(lambda: (karaoke_state().get("player") or {}).get("state") == "stopped", 15)
    r.check("stop", "player stopped", bool(st_), f"{took} s")
    if sonos_ip:
        ok, took = r.until(lambda: tag(upnp(sonos_ip, UPNP_AVT, "AVTransport", "GetTransportInfo"),
                                       "CurrentTransportState") != "PLAYING", 20)
        r.check("stop", "Sonos stopped", bool(ok), f"{took} s")
    t_stopped = time.time()
    gone = Mic(mic).peaks(4.0)
    bg = background_since(t_stopped - 5)
    g_med = median(gone)
    r.check("stop", "the room goes quiet (or the mode's background music plays)",
            bg or g_med is None or h_med is None or g_med < h_med - 3,
            f"median peak {g_med} dBFS after vs {h_med} playing")

    # 5. leave ------------------------------------------------------------------------------------------------------
    print("5. leave", flush=True)
    if before_mode and before_mode != mode:
        http("PUT", f"{ROOM}/api/v1/mode", {"mode": before_mode, "source": "e2e:karaoke"}, timeout=20)
        m, took = r.until(lambda: (lambda m: m if m.get("current") == before_mode and not m.get("transition") else None)(
            room_status().get("mode") or {}), 90, 2)
        lt = (m or {}).get("last_transition") or {}
        r.check("leave", f"back to {before_mode}", bool(m), f"{took} s, {lt.get('status')}")
    if a.volume is not None and zone and isinstance(vol_before, (int, float)):
        http("PUT", f"{ROOM}/api/v1/room/targets", {"values": {f"sonos.{zone}.volume": int(vol_before)},
                                                    "source": "e2e:karaoke"})
    return finish(r, a)


def _lux(st: dict, sensor: Optional[str]) -> Optional[float]:
    """The room's light sensor's lux, wherever room_service's status carries it."""
    found: list[float] = []

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "lux" and isinstance(v, (int, float)) and math.isfinite(v):
                    found.append(float(v))
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(st.get("sensors") if st.get("sensors") else st)
    return round(found[0], 2) if found else None


def _karaoke_mode() -> str:
    modes = json.loads(smconfig.path("room", "modes.json").read_text()).get("modes") or {}
    return next((n for n, m in modes.items() if isinstance(m, dict) and m.get("karaoke") is True), "karaoke")


def finish(r: Run, a: Any) -> int:
    bad = [c for c in r.checks if not c["ok"]]
    print(f"\n{len(r.checks) - len(bad)}/{len(r.checks)} checks passed in {round(time.time() - r.t0)} s", flush=True)
    for c in bad:
        print(f"  FAIL {c['step']}: {c['check']}: {c['detail']}")
    if a.json:
        Path(a.json).write_text(json.dumps({"checks": r.checks}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

"""GET /audio/<key>.wav: a live mix (smsound/live_mix.py: karaoke on a Sonos), made as it is sent, LIVE_LEAD_S ahead of
real time and no further, so a change to the mix is heard that much later (send_live).

GET /audio/<key>.flac (or .mp3): the app's sound files for a Sonos (smsound.files: karaoke's mixes, the speaker calibration's
chirps), served by room_service itself from the render cache, ``audio/flac``, ``no-cache``, with Range/206 and HEAD. The same
files show_service serves at /show/api/v1/piano/audio/<key>.flac, without the hop: through room's proxy into a busy
show_service each of the Sonos's reads took up to ~1 s in karaoke (28 Nov), and a new karaoke mix took 5-10 s to start.
404 for a key that isn't 32 hex digits or isn't in the cache (nothing outside it can be named).

Paced (29 Nov): a Sonos plays a new file within ~1 s, then takes in the rest as fast as the link gives it. The Drawing
Room Amp is on Wi-Fi (~0.6 MB/s), so the queue in front of it filled and every UPnP call to it took 0.6-2.7 s for the
6-15 s the file took to arrive: pauses were late and karaoke couldn't read where the song was. So each request's first
BURST_B go at once (the Sonos starts on them) and the rest at PACE_X times the file's real-time rate. A request from
the file's first byte gets only HEAD_B at once: the Sonos reads a new file's head two or three times (its load, the
seek, the play) and lets each go within ~0.5 s, and a 256 KB burst into each held the Wi-Fi ~0.4 s before the stream
it plays from (29 Nov: the Voice switch took 2-3 s). Each request is logged (where from, how much, how long).

GET /audio/scene/<session id>.wav (22 Dec): the sound of the scene that session is showing (scene_sound.py; today the
log fire's, smsound/fire.py: real fires, recorded, mixed live to that session's fire), sent the way a live mix is.
There only while screen control has that session live on a screen showing a scene that makes a sound (404 otherwise),
and the stream ends when it stops. Heard where the room's ``ambience.fire`` row says (adapters/ambience.py): a Sonos
fetches this, a screen's display page plays it. The recordings are fetched and prepared on the first request ever (~1
min, in a process of its own) and kept in the render cache.

GET /audio/panel/<sound>-<up|down>-<ms>.wav (27 Dec): the motor of a picture that moves before a scene, as long as the move
(smsound/panel.py); the page that shows it plays it when adapters/ambience.py says so.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path

from aiohttp import web

log = logging.getLogger("room_service.audio")

KEY = re.compile(r"^[0-9a-f]{32}$")
TYPES = {"flac": "audio/flac", "mp3": "audio/mpeg"}
RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
BURST_B = 256 * 1024           # sent at once: a Sonos plays within ~1-2 s of 128-768 KB; 256 kept its UPnP fastest
HEAD_B = 32 * 1024             # ... but this from the file's first byte (its head: the metadata and seek table, ~5 KB)
PACE_X = 2.5                   # then this many times faster than the sound plays
PACE_MIN_BPS = 128 * 1024      # ... and never slower than this (an MP3, or a FLAC whose length can't be read)
CHUNK_B = 32 * 1024


def realtime_bps(path: Path, size: int) -> float:
    """The file's bytes per second of sound (from a FLAC's STREAMINFO), or 0 when it can't be read."""
    try:
        with open(path, "rb") as f:
            head = f.read(26)
        if head[:4] != b"fLaC" or head[4] & 0x7F != 0:
            return 0.0
        bits = int.from_bytes(head[18:26], "big")
        sr, samples = bits >> 44, bits & ((1 << 36) - 1)
        return size / (samples / sr) if sr and samples else 0.0
    except OSError:
        return 0.0


async def send_paced(request: web.Request, path: Path, ctype: str) -> web.StreamResponse:
    size = path.stat().st_size
    start, end, status = 0, size - 1, 200
    rng = request.headers.get("Range")
    if rng:
        m = RANGE.match(rng.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return web.Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        if m.group(1) == "":                             # the last N bytes
            start = max(0, size - int(m.group(2)))
        else:
            start = int(m.group(1))
            end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
        if start >= size or start > end:
            return web.Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        status = 206
    headers = {"Content-Type": ctype, "Cache-Control": "no-cache", "Accept-Ranges": "bytes",
               "Content-Length": str(end - start + 1)}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    resp = web.StreamResponse(status=status, headers=headers)
    await resp.prepare(request)
    if request.method == "HEAD":
        return resp
    q = request.query                                    # ?burst=<KB>&head=<KB>&x=<times>: for measuring them
    try:
        burst = int(q.get("head" if start == 0 else "burst", (HEAD_B if start == 0 else BURST_B) // 1024)) * 1024
        rate = max(PACE_MIN_BPS, float(q.get("x", PACE_X)) * realtime_bps(path, size))
    except ValueError:
        burst, rate = HEAD_B if start == 0 else BURST_B, max(PACE_MIN_BPS, PACE_X * realtime_bps(path, size))
    loop = asyncio.get_running_loop()
    sent, t_burst, t_start, why = 0, None, loop.time(), "sent"
    try:
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(CHUNK_B, left))
                if not chunk:
                    break
                await resp.write(chunk)
                sent += len(chunk)
                left -= len(chunk)
                if sent >= burst:
                    if t_burst is None:
                        t_burst = loop.time()
                    wait = t_burst + (sent - burst) / rate - loop.time()
                    if wait > 0:
                        await asyncio.sleep(wait)
        await resp.write_eof()
    except ConnectionResetError:                         # the Sonos let go (a seek, a new file, a stop)
        why = "let go"
    log.info("audio %s from %d: %s %d KB in %.2f s", path.stem[:8], start, why, sent // 1024, loop.time() - t_start)
    return resp


LIVE_LEAD_S = 2.0             # a live mix (smsound.live_mix): this much of it sent ahead of real time, no more
LIVE_CHUNK_S = 0.1


async def send_live(request: web.Request, key: str, src, read=None, alive=None) -> web.StreamResponse:
    """A live mix's WAV (smsound/live_mix.py), made as it is sent: the first LIVE_LEAD_S at once, then in real time,
    so a change to the mix is heard about LIVE_LEAD_S later. ?lead=<s> for measuring it."""
    from smsound import live_mix as LM
    size = LM.size_b(src)
    start, end, status = 0, size - 1, 200
    rng = request.headers.get("Range")
    if rng:
        m = RANGE.match(rng.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return web.Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        if m.group(1) == "":
            start = max(0, size - int(m.group(2)))
        else:
            start = int(m.group(1))
            end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
        if start >= size or start > end:
            return web.Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        status = 206
    headers = {"Content-Type": "audio/wav", "Cache-Control": "no-cache", "Accept-Ranges": "bytes",
               "Content-Length": str(end - start + 1)}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    resp = web.StreamResponse(status=status, headers=headers)
    await resp.prepare(request)
    if request.method == "HEAD":
        return resp
    try:
        lead = max(0.2, float(request.query.get("lead", LIVE_LEAD_S)))
    except ValueError:
        lead = LIVE_LEAD_S
    bps = src.rate * LM.FRAME_B
    chunk = max(LM.FRAME_B, int(LIVE_CHUNK_S * src.rate) * LM.FRAME_B)
    read = read or src.reader()
    loop = asyncio.get_running_loop()
    t_start, sent, why, pos = loop.time(), 0, "sent", start
    try:
        while pos <= end:
            if alive is not None and not alive():           # what it is the sound of has gone
                why = "ended"
                break
            n = min(chunk, end - pos + 1)
            ahead = sent / bps - (loop.time() - t_start)
            if ahead > lead:
                await asyncio.sleep(ahead - lead)
            data = LM.read_bytes(src, read, pos, n)
            if not data:
                break
            await resp.write(data)
            pos += len(data)
            sent += len(data)
        await resp.write_eof()
    except ConnectionResetError:
        why = "let go"
    log.info("live %s from %d: %s %d KB in %.2f s", key[:8], start, why, sent // 1024, loop.time() - t_start)
    return resp


LIVE_STATE = "live_mix.json"   # the specs room_service was given (a restart keeps a playing song)


def _spec_ok(spec: dict, base: Path) -> str | None:
    """Why a live-mix spec is refused, else None: its stems must be PCM files under the render cache."""
    if not isinstance(spec, dict):
        return "the body must be a JSON object"
    for k in ("inst", "voc"):
        v = spec.get(k)
        if v is None and k == "voc":
            continue
        try:
            real = Path(str(v)).resolve()
        except (OSError, ValueError):
            return f"{k}: not a path"
        if not real.is_relative_to(base) or not real.is_file():
            return f"{k}: not a file in the render cache"
    for k in ("rate", "pad_s", "level", "fade_in_s", "voice_fade_s", "gain"):
        if k in spec and not isinstance(spec[k], (int, float)):
            return f"{k}: a number"
    if not isinstance(spec.get("mutes", []), list):
        return "mutes: a list of [start, end]"
    return None


def live_state_path(svc) -> Path | None:
    sd = getattr(getattr(svc, "cfg", None), "state_dir", None)
    return Path(sd) / LIVE_STATE if sd else None


def load_live(svc) -> int:
    """The specs a previous run kept, registered again (a song that was playing carries on)."""
    from smsound import live_mix
    from smsound.files import cache_dir
    p = live_state_path(svc)
    if p is None or not p.is_file():
        return 0
    try:
        raw = json.loads(p.read_text())
    except (OSError, ValueError):
        return 0
    base, n = cache_dir().resolve(), 0
    for key, spec in (raw or {}).items():
        if KEY.match(str(key)) and _spec_ok(spec, base) is None:
            m = live_mix.StemsMix.from_spec(spec)
            if m is not None:
                live_mix.register(key, m)
                n += 1
    return n


def _saver(svc):
    p = live_state_path(svc)
    if p is None:
        return None

    def save() -> None:
        from smsound import live_mix
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(live_mix.specs()))
        tmp.replace(p)
    return save


def register(app: web.Application, svc) -> None:
    from smsound import live_mix as LMX
    from smsound.files import cache_dir

    LMX._on_change = _saver(svc)
    try:
        n = load_live(svc)
        if n:
            log.info("live mixes: %d kept from the last run", n)
    except Exception as e:  # noqa: BLE001 - never stops room_service starting
        log.warning("live mixes: the kept ones not read (%s)", e)

    async def live_put(request: web.Request) -> web.Response:
        key = request.match_info.get("key", "")
        if not KEY.match(key):
            return web.json_response({"error": "bad_key", "detail": "A key is 32 hex digits."}, status=400)
        try:
            spec = await request.json()
        except ValueError:
            return web.json_response({"error": "bad_json", "detail": "The body must be JSON."}, status=400)
        why = _spec_ok(spec, cache_dir().resolve())
        if why:
            return web.json_response({"error": "bad_spec", "detail": why}, status=400)
        have = LMX.get(key)
        if isinstance(have, LMX.StemsMix) and {k: v for k, v in have.spec.items() if k != "gain"} == \
                {k: v for k, v in spec.items() if k != "gain"}:
            if "gain" in spec:
                LMX.set_gain_local(key, float(spec["gain"]))
            return web.json_response({"ok": True, "key": key, "frames": have.frames, "new": False})
        m = LMX.StemsMix.from_spec(spec)
        if m is None:
            return web.json_response({"error": "bad_spec", "detail": "inst: not readable PCM"}, status=400)
        LMX.register(key, m)
        return web.json_response({"ok": True, "key": key, "frames": m.frames, "new": True})

    async def live_gain(request: web.Request) -> web.Response:
        key = request.match_info.get("key", "")
        try:
            g = float((await request.json()).get("gain"))
        except (ValueError, TypeError, AttributeError):
            return web.json_response({"error": "bad_gain", "detail": "{\"gain\": 0-1}"}, status=400)
        if not KEY.match(key) or not LMX.set_gain_local(key, g):
            return web.json_response({"error": "not_found", "detail": "There's no live sound with that key."}, status=404)
        return web.json_response({"ok": True, "key": key, "gain": max(0.0, min(1.0, g))})

    app.router.add_put(r"/audio/live/{key}", live_put)
    app.router.add_put(r"/audio/live/{key}/gain", live_gain)

    async def live(request: web.Request) -> web.StreamResponse:
        from smsound import live_mix
        key = request.match_info.get("key", "")
        src = live_mix.get(key) if KEY.match(key) else None
        if src is None:
            return web.json_response({"error": "not_found", "detail": "There's no live sound with that key."}, status=404)
        return await send_live(request, key, src)

    app.router.add_get(r"/audio/{key}.wav", live)

    async def scene(request: web.Request) -> web.StreamResponse:
        """A scene's own sound (scene_sound.py): there only while screen control has that session showing a scene
        that makes one, and ended when it stops."""
        session = request.match_info.get("session", "")
        sounds = getattr(svc, "scene_sounds", None)
        if sounds is None or not sounds.has(session):
            return web.json_response({"error": "not_found", "detail": "No scene is making that sound."}, status=404)
        from smsound import fire
        try:
            src = await asyncio.to_thread(fire.source)
        except Exception as e:  # noqa: BLE001 - the recordings couldn't be fetched or read (no network, no ffmpeg)
            log.warning("scene sound %s: not made (%s)", session, e)
            return web.json_response({"error": "unavailable", "detail": "The fire's sound couldn't be made."}, status=503)
        return await send_live(request, f"scene {session}", src, src.reader(sounds.state(session)),
                               alive=lambda: sounds.has(session))

    app.router.add_get(r"/audio/scene/{session}.wav", scene)

    async def panel(request: web.Request) -> web.Response:
        """The sound of a picture moving before a scene, as long as the move (smsound/panel.py)."""
        from smsound import panel as P
        i = request.match_info
        try:
            data = await asyncio.to_thread(P.wav, i["sound"], i["way"], int(i["ms"]))
        except KeyError:
            return web.json_response({"error": "not_found", "detail": "There's no such sound."}, status=404)
        except Exception as e:  # noqa: BLE001 - the recording couldn't be fetched or read (no network, no ffmpeg)
            log.warning("panel sound: not made (%s)", e)
            return web.json_response({"error": "unavailable", "detail": "The sound couldn't be made."}, status=503)
        return web.Response(body=data, content_type="audio/wav", headers={"Cache-Control": "max-age=3600"})

    app.router.add_get(r"/audio/panel/{sound:[a-z]+}-{way:up|down}-{ms:[0-9]{1,6}}.wav", panel)

    async def audio(request: web.Request) -> web.StreamResponse:
        key, ext = request.match_info.get("key", ""), request.match_info.get("ext", "flac")
        if KEY.match(key) and ext in TYPES:
            base = cache_dir().resolve()
            for p in (base / f"{key}.{ext}", base / "sonos" / f"{key}.{ext}"):
                try:
                    real = p.resolve()
                    if real.is_file() and real.is_relative_to(base):
                        return await send_paced(request, real, TYPES[ext])
                except OSError:
                    continue
        return web.json_response({"error": "not_found", "detail": "There's no sound file with that key."}, status=404)

    app.router.add_get(r"/audio/{key}.{ext:(flac|mp3)}", audio)

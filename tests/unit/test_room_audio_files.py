"""room_service's /audio/<key>.flac (room_service/audio_files.py): ranges, HEAD, and the paced send a Sonos on Wi-Fi needs."""
import asyncio
import time

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from room_service import audio_files

KEY = "ab" * 16


def _flac(path, seconds, size):
    """A file with a FLAC STREAMINFO saying ``seconds`` at 48 kHz, padded to ``size`` bytes."""
    bits = (48000 << 44) | (1 << 41) | (15 << 36) | (48000 * seconds)
    head = b"fLaC" + bytes([0x80, 0, 0, 34]) + bytes(10) + bits.to_bytes(8, "big") + bytes(16)
    path.write_bytes(head + bytes(size - len(head)))


def _run(tmp_path, monkeypatch, fn):
    monkeypatch.setattr("smsound.files.cache_dir", lambda: tmp_path)

    async def go():
        app = web.Application()
        audio_files.register(app, None)
        async with TestClient(TestServer(app)) as c:
            return await fn(c)
    return asyncio.run(go())


def test_ranges_head_and_unknown_keys(tmp_path, monkeypatch):
    _flac(tmp_path / f"{KEY}.flac", 100, 4000)

    async def fn(c):
        r = await c.get(f"/audio/{KEY}.flac")
        assert r.status == 200 and len(await r.read()) == 4000 and r.headers["Accept-Ranges"] == "bytes"
        r = await c.get(f"/audio/{KEY}.flac", headers={"Range": "bytes=1000-"})
        assert r.status == 206 and r.headers["Content-Range"] == "bytes 1000-3999/4000" and len(await r.read()) == 3000
        r = await c.get(f"/audio/{KEY}.flac", headers={"Range": "bytes=10-19"})
        assert r.status == 206 and len(await r.read()) == 10
        r = await c.get(f"/audio/{KEY}.flac", headers={"Range": "bytes=4000-"})
        assert r.status == 416 and r.headers["Content-Range"] == "bytes */4000"
        r = await c.head(f"/audio/{KEY}.flac")
        assert r.status == 200 and r.headers["Content-Length"] == "4000"
        assert (await c.get(f"/audio/{'cd' * 16}.flac")).status == 404
        assert (await c.get("/audio/../../etc.flac")).status == 404
    _run(tmp_path, monkeypatch, fn)


def test_after_the_burst_it_is_sent_at_a_multiple_of_real_time(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "HEAD_B", 64 * 1024)
    monkeypatch.setattr(audio_files, "PACE_MIN_BPS", 1)
    # 10 s of sound in 1 MB: 100 KB/s real time, 250 KB/s paced; 64 KB at once, the other 960 KB in ~3.8 s
    _flac(tmp_path / f"{KEY}.flac", 10, 1024 * 1024)
    assert abs(audio_files.realtime_bps(tmp_path / f"{KEY}.flac", 1024 * 1024) - 1024 * 1024 / 10) < 1

    async def fn(c):
        t = time.monotonic()
        r = await c.get(f"/audio/{KEY}.flac")
        assert len(await r.read()) == 1024 * 1024
        return time.monotonic() - t
    took = _run(tmp_path, monkeypatch, fn)
    assert 3.3 < took < 5.0


def test_a_seek_gets_the_burst_and_the_first_byte_only_the_head(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_files, "PACE_MIN_BPS", 1)
    _flac(tmp_path / f"{KEY}.flac", 10, 1024 * 1024)       # 250 KB/s paced

    async def first_256k(c, headers):
        t = time.monotonic()
        r = await c.get(f"/audio/{KEY}.flac", headers=headers)
        await r.content.readexactly(256 * 1024)
        r.close()
        return time.monotonic() - t

    async def fn(c):
        return await first_256k(c, {}), await first_256k(c, {"Range": "bytes=4096-"})
    head, seek = _run(tmp_path, monkeypatch, fn)
    assert head > 0.7 and seek < 0.3                       # (256 - 32) KB at 250 KB/s; the seek's 256 KB at once


def test_a_live_mix_is_served_as_wav_with_exact_ranges_lead_s_ahead_then_in_real_time(tmp_path, monkeypatch):
    import numpy as np

    from smsound import live_mix as LM

    class Src:                                       # 4 s at 8 kHz: frame i is (i, -i) (mod 2^15)
        rate, frames = 8000, 32000

        def reader(self):
            return lambda f0, n: np.stack([np.arange(f0, f0 + n) % 32000, -(np.arange(f0, f0 + n) % 32000)], 1).astype("<i2")

    src = Src()
    LM.register(KEY, src)
    whole = LM.read_bytes(src, src.reader(), 0, LM.size_b(src))

    async def fn(c):
        r = await c.head(f"/audio/{KEY}.wav")
        assert r.status == 200 and r.headers["Content-Type"] == "audio/wav" and int(r.headers["Content-Length"]) == len(whole)
        r = await c.get(f"/audio/{KEY}.wav", headers={"Range": "bytes=1002-1101"})
        assert r.status == 206 and await r.read() == whole[1002:1102]
        t = time.monotonic()
        r = await c.get(f"/audio/{KEY}.wav?lead=1")      # 4 s of sound, 1 s of it at once: ~3 s
        assert await r.read() == whole
        assert 2.6 < time.monotonic() - t < 3.6
        assert (await c.get(f"/audio/{'cd' * 16}.wav")).status == 404
    _run(tmp_path, monkeypatch, fn)


def _pcm_file(path, frames, value):
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    np.full((frames, 2), value, dtype="<i2").tofile(path)
    return path


def _run_svc(tmp_path, monkeypatch, fn, state):
    """As _run, with a room_service whose state dir is ``state`` (the live mixes it keeps)."""
    from types import SimpleNamespace
    monkeypatch.setattr("smsound.files.cache_dir", lambda: tmp_path)

    async def go():
        app = web.Application()
        audio_files.register(app, SimpleNamespace(cfg=SimpleNamespace(state_dir=state)))
        async with TestClient(TestServer(app)) as c:
            return await fn(c)
    return asyncio.run(go())


def test_a_live_mix_is_published_as_a_spec_its_gain_set_and_it_survives_a_restart(tmp_path, monkeypatch):
    """29 Nov: room_service runs in its own process; karaoke (in Flask) describes the mix and room_service makes it."""
    import numpy as np

    from smsound import live_mix as LM
    monkeypatch.setattr(LM, "_sources", {})
    inst = _pcm_file(tmp_path / "karaoke-pcm" / "k-1.instrumental.s16", 2000, 1000)
    voc = _pcm_file(tmp_path / "karaoke-pcm" / "k-1.vocals.s16", 2000, 3000)
    spec = {"inst": str(inst), "voc": str(voc), "rate": 1000, "pad_s": 1.0, "mutes": [], "level": 1.0,
            "fade_in_s": 0.0, "voice_fade_s": 0.1, "gain": 0.0}
    state = tmp_path / "state"
    state.mkdir()

    def frame(raw: bytes, i: int) -> int:                        # the left sample of frame i
        return int(np.frombuffer(raw[44 + 4 * i:44 + 4 * i + 2], dtype="<i2")[0])

    async def fn(c):
        r = await c.put(f"/audio/live/{KEY}", json=spec)
        assert r.status == 200 and (await r.json())["new"] is True
        r = await c.put(f"/audio/live/{KEY}", json={**spec, "gain": 0.0})     # the same again: kept, not rebuilt
        assert (await r.json())["new"] is False
        raw = await (await c.get(f"/audio/{KEY}.wav?lead=60")).read()
        assert len(raw) == 44 + 3000 * 4 and frame(raw, 500) == 0 and frame(raw, 1500) == 1000   # pad, then no vocal
        r = await c.put(f"/audio/live/{KEY}/gain", json={"gain": 1.0})
        assert r.status == 200
        raw = await (await c.get(f"/audio/{KEY}.wav?lead=60")).read()
        assert frame(raw, 1500) == 4000                          # backing + the vocal at 1.0
        assert (await c.put(f"/audio/live/{'cd' * 16}/gain", json={"gain": 1.0})).status == 404
        outside = _pcm_file(tmp_path.parent / f"{tmp_path.name}-x.s16", 10, 1)
        r = await c.put(f"/audio/live/{'ef' * 16}", json={**spec, "inst": str(outside)})
        assert r.status == 400 and "render cache" in (await r.json())["detail"]
        r = await c.put(f"/audio/live/{'ef' * 16}", json={**spec, "gain": "loud"})
        assert r.status == 400
        assert (await c.put("/audio/live/nothex/gain", json={"gain": 1})).status == 404
    _run_svc(tmp_path, monkeypatch, fn, state)
    kept = __import__("json").loads((state / audio_files.LIVE_STATE).read_text())
    assert kept[KEY]["gain"] == 1.0

    monkeypatch.setattr(LM, "_sources", {})                      # room_service restarts: the mix is back

    async def again(c):
        raw = await (await c.get(f"/audio/{KEY}.wav?lead=60")).read()
        assert frame(raw, 1500) == 4000
    _run_svc(tmp_path, monkeypatch, again, state)


# ---- /audio/scene/<session>.wav (smsound/fire.py; room_service/scene_sound.py)

def _fire_bed(play_s=20.0):
    """A FireBed over made-up layers: noise with a click every 100 ms (the crackle's stems) and low noise (the roar)."""
    import numpy as np
    from smsound import fire
    rng = np.random.default_rng(1)
    n = 30 * fire.RATE
    body = (rng.standard_normal(n) * 0.02).astype(np.float32)
    crack = np.zeros(n, np.float32)
    crack[::4410] = 0.5
    roar = (rng.standard_normal(n) * 0.03).astype(np.float32)
    cuts = np.arange(2205, n - fire.RATE, 4410)                         # between the clicks
    low = (rng.standard_normal(n) * 0.02).astype(np.float32)
    return fire, fire.FireBed({"crackle": (np.stack([low, body, crack], 1), cuts), "roar": (roar[:, None], cuts)},
                              play_s=play_s)


def test_fire_passages_join_between_crackles_and_never_run_past_the_recording():
    import numpy as np
    fire, bed = _fire_bed(120.0)
    for L in bed.layers.values():
        assert L.O[0] == 0 and np.all(np.diff(L.O) == L.L[:-1])          # one after another, no gap
        assert np.all(L.S + L.L + int(fire.XFADE_S * fire.RATE) < len(L.x))
        assert np.all((L.S - 2205) % 4410 == 0) and np.all((L.S + L.L - 2205) % 4410 == 0)   # both ends at cut points
        assert np.all(L.L >= int(fire.SEG_S[0] * fire.RATE))


def test_fire_follows_the_fire_on_the_screen():
    import numpy as np
    fire, bed = _fire_bed()

    def level(**kw):
        read = bed.reader(lambda: fire.FireState(**kw))
        y = np.concatenate([read(f, 4410) for f in range(0, 10 * fire.RATE, 4410)]).astype(np.float64)
        return float(np.sqrt(np.mean(y[3 * fire.RATE:] ** 2)))
    small, mid, big = level(size=0.1), level(size=0.5), level(size=1.0)
    assert small < mid < big
    assert 20 * np.log10(big / small) > 12                              # a small fire is much smaller
    assert level(style="victorian") < level(style="hearth") < level(style="great_hall")   # the fireplaces' own fuel
    assert level(size=0.5, flare=1.0) > mid                              # a log going on
    hall, bonfire = level(style="great_hall"), level(style="bonfire")
    assert hall > bonfire                                                # the hall's tail; the bonfire dry
    g = fire.mix_gains(fire.FireState(size=0.2))
    assert 0 < g["roar"] < fire.mix_gains(fire.FireState(size=1.0))["roar"]   # a gentle roar always, growing
    vic, hearth = fire.mix_gains(fire.FireState(style="victorian")), fire.mix_gains(fire.FireState())
    assert vic["roar"] < hearth["roar"] and vic["low"] < hearth["low"] and vic["all"] < hearth["all"]
    assert hearth["pop2"] < hearth["pop"] / 10                               # most pops held well down
    assert fire.mix_gains(fire.FireState(style="bonfire"))["roar"] > hearth["roar"]


def test_fire_reader_streams_in_order_fades_and_stays_in_range():
    import numpy as np
    from smsound import live_mix
    fire, bed = _fire_bed()
    read = bed.reader()
    assert bed.frames == 20 * fire.RATE and live_mix.size_b(bed) == 44 + bed.frames * 4
    first = read(0, 4)
    assert first.shape == (4, 2) and first.dtype == np.dtype("<i2") and np.all(first == 0)     # fading in
    a = read(4, 3000)
    assert a.shape == (3000, 2) and not np.array_equal(a[:, 0], a[:, 1])   # the hearth's room: a stereo tail
    dry = bed.reader(lambda: fire.FireState(style="bonfire"))
    dry(0, 4)
    b = dry(4, 3000)
    assert np.array_equal(b[:, 0], b[:, 1])                              # the bonfire outdoors: the dry fire, centred
    tail = bed.reader()(bed.frames - 10, 50)                             # never past the end; a seek starts afresh
    assert len(tail) == 10 and np.all(tail[-1] == 0)
    data = live_mix.read_bytes(bed, bed.reader(), 0, 44 + 8)
    assert data[:4] == b"RIFF" and len(data) == 52


def test_a_scenes_sound_is_there_only_while_its_scene_is(tmp_path, monkeypatch):
    """22 Dec: the sound is its session's own: no session showing a fire, no sound; it ends when the fire goes."""
    from types import SimpleNamespace
    from room_service.scene_sound import SceneSounds
    from smsound import fire
    _, src = _fire_bed(0.5)
    monkeypatch.setattr(fire, "source", lambda: src)
    monkeypatch.setattr("smsound.files.cache_dir", lambda: tmp_path)
    sounds = SceneSounds({}, None, None)
    sounds.live = {"s-1": {"screen": "devtest", "sound": "fire", "state": fire.FireState()}}

    async def go():
        app = web.Application()
        audio_files.register(app, SimpleNamespace(cfg=SimpleNamespace(state_dir=tmp_path / "state"),
                                                  scene_sounds=sounds))
        async with TestClient(TestServer(app)) as c:
            r = await c.get("/audio/scene/s-1.wav")
            body = await r.read()
            assert r.status == 200 and r.headers["Content-Type"] == "audio/wav" and len(body) == 44 + src.frames * 4
            r = await c.get("/audio/scene/s-1.wav", headers={"Range": "bytes=44-143"})
            assert r.status == 206 and len(await r.read()) == 100
            assert (await c.get("/audio/scene/s-2.wav")).status == 404          # no such fire
            sounds.live = {}                                                     # the fire has gone
            assert (await c.get("/audio/scene/s-1.wav")).status == 404
    asyncio.run(go())


def test_a_scenes_sound_stream_ends_when_the_scene_goes(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from room_service.scene_sound import SceneSounds
    from smsound import fire
    _, src = _fire_bed(30.0)
    monkeypatch.setattr(fire, "source", lambda: src)
    monkeypatch.setattr("smsound.files.cache_dir", lambda: tmp_path)
    sounds = SceneSounds({}, None, None)
    sounds.live = {"s-1": {"screen": "devtest", "sound": "fire", "state": fire.FireState()}}

    async def go():
        app = web.Application()
        audio_files.register(app, SimpleNamespace(cfg=SimpleNamespace(state_dir=tmp_path / "state"),
                                                  scene_sounds=sounds))
        async with TestClient(TestServer(app)) as c:
            r = await c.get("/audio/scene/s-1.wav")
            await r.content.readexactly(1000)
            sounds.live = {}
            try:
                rest = await asyncio.wait_for(r.content.read(), 5)
            except Exception:                                   # the server let go before the length it promised
                rest = b""
            assert len(rest) < 44 + src.frames * 4 - 1000
    asyncio.run(go())

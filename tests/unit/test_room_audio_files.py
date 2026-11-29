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

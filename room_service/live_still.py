"""A small picture of what a live screen is showing now, for its card on the Room page (owner, 23 Dec: "a (small, perhaps
not perfectly fluent) snapshot of the current screen on each of these live panels").

  GET /api/v1/screens/{id}/still.jpg      409 not_live with no session on the glass

room_service joins the session's stream as one more viewer, takes the first whole frame (the renderer makes one at once
for a player that joins) and leaves. OpenCV shrinks it to a JPEG in this process, in about 0.2 s of one core (ffmpeg
where OpenCV isn't installed: 1.4 s, nearly all of it starting up). Nothing is asked of the graphics card or the TV. Only a
page that is looking asks, one picture serves everyone for MIN_AGE_S, and one is made at a time.
"""

from __future__ import annotations

import asyncio
import tempfile
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

import aiohttp

WIDTH = 480
MIN_AGE_S = 3.0          # a picture younger than this is given again
JOIN_S = 4.0             # joining the stream to its first whole frame
SHRINK_S = 6.0
INIT, FRAME = 0x01, 0x02  # stream_service/media.py's messages: [1][init], [2][key][frame id, 4 bytes][moof+mdat]


class NoStill(Exception):
    pass


async def first_frame(http: aiohttp.ClientSession, url: str) -> bytes:
    """The stream's header and its first whole frame, as one small MP4."""
    init = b""
    async with http.ws_connect(url, max_msg_size=0, compress=0) as ws:
        async for m in ws:
            if m.type != aiohttp.WSMsgType.BINARY or not m.data:
                continue
            if m.data[0] == INIT:
                init = m.data[1:]
            elif m.data[0] == FRAME and m.data[1] and init:
                return init + m.data[6:]
    raise NoStill("the stream ended")


def _from_hdr(small: Any) -> Any:
    """A small picture of an HDR stream (PQ, BT.2020, white at 203 nits) as an SDR one: past white it is cut off, as the pages do (sdrCanvas.ts)."""
    import numpy as np
    e = np.maximum(small[..., ::-1].astype(np.float32) / 255.0, 0.0) ** (1 / 78.84375)
    light = 10000 / 203 * (np.maximum(e - 0.8359375, 0) / (18.8515625 - 18.6875 * e)) ** (1 / 0.1593017578125)
    rgb = np.clip(light @ np.array([[1.660491, -0.124550, -0.018151], [-0.587641, 1.132900, -0.100579], [-0.072850, -0.008349, 1.118730]], np.float32), 0, 1)
    return (255 * np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055) + 0.5).astype(np.uint8)[..., ::-1]


def _shrink_here(mp4: bytes) -> bytes:
    import cv2
    shm = Path("/dev/shm")
    with tempfile.NamedTemporaryFile(suffix=".mp4", dir=shm if shm.is_dir() else None) as f:
        f.write(mp4)
        f.flush()
        cap = cv2.VideoCapture(f.name, cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
        try:
            ok, frame = cap.read()
        finally:
            cap.release()
    if not ok:
        raise NoStill("the frame couldn't be read")
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (WIDTH, max(1, round(h * WIDTH / w))), interpolation=cv2.INTER_AREA)
    if b"mdcv" in mp4[:4096]:                    # (stream_service/encode/hdr.py's box)
        small = _from_hdr(small)
    return cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 78])[1].tobytes()


async def shrink(mp4: bytes, ffmpeg: str = "ffmpeg") -> bytes:
    try:
        return await asyncio.to_thread(_shrink_here, mp4)
    except ImportError:
        return await _shrink_ffmpeg(mp4, ffmpeg)


async def _shrink_ffmpeg(mp4: bytes, ffmpeg: str) -> bytes:
    p = await asyncio.create_subprocess_exec(
        "nice", "-n", "15", ffmpeg, "-v", "error", "-threads", "1", "-i", "pipe:0", "-frames:v", "1",
        "-vf", ("zscale=t=linear:npl=203:p=bt709,format=gbrpf32le,zscale=t=iec61966-2-1:m=bt709,format=yuv420p," if b"mdcv" in mp4[:4096] else "")
        + f"scale={WIDTH}:-2:flags=area", "-q:v", "5", "-f", "mjpeg", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(p.communicate(mp4), SHRINK_S)
    except BaseException:
        if p.returncode is None:
            p.kill()
            await p.wait()
        raise
    if p.returncode or not out:
        raise NoStill(err.decode("utf-8", "replace").strip()[:160] or "no picture")
    return out


class Stills:
    """The last picture of each session. `base`: where the renderer is from here (the session's own address is the one
    the TVs use)."""

    def __init__(self, http: Callable[[], aiohttp.ClientSession], base: Callable[[], str], ffmpeg: str = "ffmpeg") -> None:
        self.http, self.base, self.ffmpeg = http, base, ffmpeg
        self.kept: dict[str, tuple[float, str, bytes]] = {}       # screen -> (when, session, JPEG)
        self.one = asyncio.Lock()

    def _fresh(self, screen: str, sid: str) -> bytes | None:
        at, was, jpg = self.kept.get(screen, (0.0, "", b""))
        return jpg if was == sid and time.monotonic() - at < MIN_AGE_S else None

    async def get(self, screen: str, session: dict[str, Any]) -> bytes:
        sid = str(session["id"])
        jpg = self._fresh(screen, sid)
        if jpg is None:
            async with self.one:
                jpg = self._fresh(screen, sid)                    # made while this one waited
                if jpg is None:
                    url = urlsplit(str((session.get("attach") or {}).get("url") or ""))
                    if not url.path:
                        raise NoStill("the stream's address isn't known")
                    at = self.base().rstrip("/").replace("http", "ws", 1) + url.path + (f"?{url.query}" if url.query else "")
                    mp4 = await asyncio.wait_for(first_frame(self.http(), at), JOIN_S)
                    jpg = await shrink(mp4, self.ffmpeg)
                    self.kept[screen] = (time.monotonic(), sid, jpg)
        return jpg

"""GET /audio/<key>.flac (or .mp3): the app's sound files for a Sonos (smsound.files: karaoke's mixes, the speaker calibration's
chirps), served by room_service itself from the render cache with sendfile, Range/206 and conditional requests
(aiohttp's FileResponse), ``audio/flac``, ``no-cache``. The same files show_service serves at
/show/api/v1/piano/audio/<key>.flac, without the hop: through room's proxy into a busy show_service each of the Sonos's
reads took up to ~1 s in karaoke (28 Nov), and a new karaoke mix took 5-10 s to start. 404 for a key that isn't 32
hex digits or isn't in the cache (nothing outside it can be named).
"""
from __future__ import annotations

import re

from aiohttp import web

KEY = re.compile(r"^[0-9a-f]{32}$")
TYPES = {"flac": "audio/flac", "mp3": "audio/mpeg"}


def register(app: web.Application, svc) -> None:
    from smsound.files import cache_dir

    async def audio(request: web.Request) -> web.StreamResponse:
        key, ext = request.match_info.get("key", ""), request.match_info.get("ext", "flac")
        if KEY.match(key) and ext in TYPES:
            base = cache_dir().resolve()
            for p in (base / f"{key}.{ext}", base / "sonos" / f"{key}.{ext}"):
                try:
                    real = p.resolve()
                    if real.is_file() and real.is_relative_to(base):
                        return web.FileResponse(real, headers={"Content-Type": TYPES[ext], "Cache-Control": "no-cache"})
                except OSError:
                    continue
        return web.json_response({"error": "not_found", "detail": "There's no sound file with that key."}, status=404)

    app.router.add_get(r"/audio/{key}.{ext:(flac|mp3)}", audio)

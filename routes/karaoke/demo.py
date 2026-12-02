"""karaoke.demo: a silent rehearsal of a changeover, for watching the screens' overlays (owner, 2 Dec: "run a live test
on devtest or something so I can watch it happening").

GET /api/karaoke/now?demo=1 answers with a made-up /now on a loop, built from the real library (two ready songs with
synced lyrics) and the real singers (their photos and riffs), and nothing else changes: no player, no queue, no sound
(no output), no room. A display page asks for it with ?karaoke=demo (KaraokeLayer); every other caller is untouched.

The loop (CYCLE_S):
  0-40 s    song A's last 40 s, sung by singer 1: the full up-next card for singer 2 (last 30 s), the outro, and
            singer 2's face flying to the middle (the handover)
  40-112 s  song B from its start, sung by singer 2: the intro card, then the small reminder for singers 3 & 1
  112-120 s nothing playing: the bottom "Up next" line for singers 3 & 1
"""
from __future__ import annotations

import time
from typing import Any, Optional

#: Screens switched to the rehearsal (POST /api/karaoke/demo {screen, on}): their pages get it without ?karaoke=demo.
#: Until Flask restarts.
_screens: set = set()


def on_for(screen: Optional[str]) -> bool:
    return bool(screen) and screen in _screens


def switch(screen: str, on: bool) -> list:
    (_screens.add if on else _screens.discard)(screen)
    return sorted(_screens)


A_TAIL_S = 40.0
GAP_S = 8.0
B_HEAD_S = 72.0
CYCLE_S = A_TAIL_S + GAP_S + B_HEAD_S


def _songs(st) -> list[dict]:
    from .store import public_song
    with st.lock:
        rows = [s for s in st.s["songs"].values()
                if s.get("status") == "ready" and s.get("audio_s") and (s.get("lyrics") or {}).get("kind") == "synced"
                and float(s.get("audio_s") or 0) > A_TAIL_S + B_HEAD_S]
    rows.sort(key=lambda s: s.get("ready_at") or 0, reverse=True)
    return [public_song(s) for s in rows[:2]]


def now(st, view: Optional[dict] = None) -> Optional[dict]:
    """The rehearsal's /now at this moment, or None when the library or the singers can't stage one."""
    from . import singer_photos
    songs = _songs(st)
    names = list(singer_photos.photos().keys())[:3]
    if len(songs) < 2 or len(names) < 2:
        return None
    a, b = songs
    s1, s2 = names[0], names[1]
    s3 = names[2] if len(names) > 2 else names[0]
    t = time.time()
    x = t % CYCLE_S
    settings = {**(view or st.settings_view()), "output": None, "autoplay": True}
    base: dict[str, Any] = {"settings": settings, "calibration": None, "background": [], "queued_after": 1, "now": t,
                            "join": {"url": None, "room_karaoke": True}, "intro_picture": None, "demo": True,
                            # the look under trial (fx.ts): the old soft band behind the lyrics (owner, 2 Dec)
                            "fx": {"back": "band"}}

    def entry(song: dict, singers: list[str]) -> dict:
        return {"id": song["id"], "title": song.get("title"), "artist": song.get("artist"), "singers": singers,
                "photos": singer_photos.photos_of(singers, key=f"demo:{song['id']}")}

    def playing(song: dict, pos: float, rev: int) -> dict:
        return {"rev": rev, "state": "playing", "song_id": song["id"], "qid": f"demo-{song['id']}", "pos_s": pos, "at": t}

    if x < A_TAIL_S:                                          # song A's end, singer 2 next
        on, nxt = [s1], entry(b, [s2])
        n = {**base, "player": playing(a, float(a["audio_s"]) - A_TAIL_S + x, 1), "song": a, "singers": on,
             "up_next": nxt}
        key = f"demo:{a['id']}"
    elif x < A_TAIL_S + B_HEAD_S:                             # song B from its lead-in, singers 3 & 1 next
        lead = float(b.get("lead_in_s") or 0)
        on, nxt = [s2], entry(a, [s3, s1] if s3 != s1 else [s1])
        n = {**base, "player": playing(b, -lead + (x - A_TAIL_S), 2), "song": b, "singers": on, "up_next": nxt}
        key = f"demo:{b['id']}"
    else:                                                     # between songs
        on, nxt = [], entry(a, [s3, s1] if s3 != s1 else [s1])
        n = {**base, "player": {"rev": 3, "state": "stopped", "song_id": None, "qid": None, "pos_s": 0.0, "at": t},
             "song": None, "singers": on, "up_next": nxt}
        key = ""
    n["singer_photos"] = singer_photos.photos_of(on, key=key) if key else {}
    n["photo_crops"] = singer_photos.crops([*n["singer_photos"].values(), *nxt["photos"].values()])
    return n


from .api import karaoke_api  # noqa: E402 - the route joins the karaoke API


@karaoke_api.post("/karaoke/demo")
def api_demo():
    from flask import jsonify, request
    b = request.get_json(silent=True) or {}
    screen = str(b.get("screen") or "").strip()
    if not screen:
        return jsonify({"error": "screen is needed"}), 400
    return jsonify({"screens": switch(screen, bool(b.get("on", True)))})

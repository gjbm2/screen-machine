"""karaoke.api: /api/karaoke/* (docs/KARAOKE.md). Only while the deployment's ``karaoke`` capability is on.

  GET    /karaoke/state                    the library, the queue, the player and the player page's last report
  GET    /karaoke/now                      what the display page needs (polled every second), + join {url, room_karaoke}
  GET    /karaoke/search?q=&limit=              LRCLIB songs matching the text: [{artist, title, duration, synced}]
  POST   /karaoke/requests                 {q} | {url} | {artist, title, duration}: a song into the library
                                           (+ queue: true also puts it at the end of the queue; + singers;
                                            + tags: [names]: its own tags, joined to the ones a song there has)
  POST   /karaoke/songs/<id>/tags          {add?: [names], remove?: [names]}: the song's own tags (a song set's:
                                           config/karaoke/sets/), shown and filtered by with its genre and decade
  POST   /karaoke/songs/<id>/retry         a failed song again
  POST   /karaoke/songs/<id>/refine          {note?, bulk?}: lyrics off: the careful pass over them (in the background,
                                           after songs being prepared; bulk: one of many, behind songs referred
                                           by themselves) | {undo: true}: the first pass's lyrics back
                                           | {cancel: true}: not waiting any more
  POST   /karaoke/songs/<id>/duet            {duet: true | false | null}: a person's word on whether it is a duet
                                           (null: as karaoke/duet.py found it); the Duets tag follows it
  PATCH  /karaoke/songs/<id>               {user_offset_ms}: nudge this song's lyrics
  DELETE /karaoke/songs/<id>               forget it (files too)
  GET    /karaoke/songs/<id>/lyrics        {kind, lines: [{start, end, text}], ...}
  GET    /karaoke/songs/<id>/<stem>.m4a    instrumental | vocals
  POST   /karaoke/test-song                {op: add} | {op: remove, id}: the e2e eval's sync test song (sync_test.py)
  GET    /karaoke/sonos                    the Sonos driver: error, play, held, mixer, recent moves (sonos_out.py)
  POST   /karaoke/heard                    {rev, song_id, pos_s}: the playing page's sound position (re-anchors the clock)
  POST   /karaoke/singers                  {add?: [names], remove?: [names]}: tonight's names before anyone sings
  GET    /karaoke/sessions                 {session, sessions}: saved sessions (each its own queue and names)
  POST   /karaoke/session                  {op: new, name?} | {op: switch, id} | {op: rename, id, name} | {op: delete, id}
  POST   /karaoke/queue                    {op: add, song_id, index?, singers?} | {op: remove, qid} | {op: move, qid, index}
                                           | {op: singers, qid, singers} | {op: clear} | {op: add_wrap|add_break, index?, next?}
                                           | {op: set_song, qid, song_id}: entries; the same song can be
                                           queued more than once. singers: who sing it, [names] (optional; the names
                                           of the session on are /state's singers)
  POST   /karaoke/player                   {action: play [qid | song_id]|pause|resume|restart|stop|next|prev|seek [pos_s]|skip_bg}
                                           (play song_id: a new entry right after the current one, played now)
  POST   /karaoke/settings                 {guide 0..1, autoplay, audio_delay_ms, highlight words|dot|both, child_mode,
                                            muted (the sound silent, the song runs on),
                                            lights_follow room|song (what the lights hear while a song plays: the
                                            room mic, or the song itself: show_service/song_loop.py),
                                            screen (a screen's id, null: the deployment's own), output screen|none}
"""
from __future__ import annotations

import json
import re
from typing import Any

from flask import Blueprint, jsonify, request, send_file

import smconfig
from utils.logger import error

from . import sources as src
from .store import FACTS, Store, public_song, song_dir, song_key

karaoke_api = Blueprint("karaoke_api", __name__)
_store: Store | None = None


def store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store


def _err(code: int, message: str):
    return jsonify({"error": message}), code


def _body() -> dict[str, Any]:
    b = request.get_json(silent=True)
    return b if isinstance(b, dict) else {}


@karaoke_api.before_request
def _only_when_on():
    if not smconfig.enabled("karaoke"):
        return _err(404, "Karaoke is off on this installation (capability karaoke).")
    return None


@karaoke_api.get("/karaoke/state")
def state():
    from . import sonos_driver
    d = sonos_driver()
    from . import singer_photos, wrap
    return jsonify({**store().snapshot(), "calibration": calibration_view(),
                    "sonos_error": d.error if d is not None else None, "singer_photos": singer_photos.photos(),
                    "singer_riffs": singer_photos.riffs(), "wrap": wrap.state()})


@karaoke_api.get("/karaoke/sonos")
def sonos_view():
    """The Sonos driver's view (sonos_out.py): its error, the play it is on, whether the clock is held, the mixer, and
    its recent moves (the e2e eval reads it); 404 without one."""
    from . import sonos_driver
    d = sonos_driver()
    if d is None:
        return _err(404, "No Sonos driver here.")
    return jsonify(d.view())


@karaoke_api.post("/karaoke/test-song")
def test_song():
    """{op: add} -> {song}: the sync test song (sync_test.py) for the e2e eval; {op: remove, id} -> {ok}."""
    from . import sync_test
    b = _body()
    if b.get("op") == "add":
        song = sync_test.add(store())
        from . import sonos_driver
        if sonos_driver() is not None:                  # its mixes made now, as a queued song's are ahead
            sonos_driver().premix(song["id"])
        return jsonify({"song": song})
    if b.get("op") == "remove":
        return jsonify({"ok": sync_test.remove(store(), str(b.get("id") or ""))})
    return _err(400, "op: add or remove.")


@karaoke_api.get("/karaoke/now")
def now():
    from . import room_in_karaoke
    from .join import join_url
    # join: the panel's address for a phone and whether the room is in a karaoke mode (the screens' QR code at rest)
    from . import singer_photos, song_intros
    from . import demo
    if request.args.get("demo") or demo.on_for(request.args.get("screen")):   # the silent rehearsal (karaoke/demo.py)
        d = demo.now(store())
        if d is not None:
            return jsonify(d)
    c = calibration_view()
    n = store().now_playing()
    cur = store().current_entry()
    n["intro_picture"] = song_intros.picture(cur["qid"]) if cur else None   # the song's own picture, once made
    on = n.get("singers") or []
    nxt = n.get("up_next")
    if nxt:                                             # the next singers' pictures, picked for that song
        nxt["photos"] = singer_photos.photos_of(nxt.get("singers") or [], key=str(nxt.get("id") or ""))
        # its intro's own picture, once made: the handover's face flies with it, onto its place in it (FlyingFaces)
        with store().lock:
            ne = store()._next_up()
        ne = ne if ne and ne.get("song_id") else None
        nxt["intro_picture"] = song_intros.picture(ne["qid"]) if ne else None
    if n.get("wrap"):                                   # End show: its picture once made (karaoke/wrap.py)
        from . import wrap
        n["wrap"].update(wrap.state())
        if n["wrap"]["at"]:                             # stopped at it: everyone tonight, as before the show
            with store().lock:
                n["lineup"] = store()._lineup()
    lineup_photos = singer_photos.photos_of(n.get("lineup") or [])
    # the singers' own photos: the overlays' (on now and next), and the photo scenes' (on now: stream_service lyric_feed)
    return jsonify({**n, "lineup_photos": lineup_photos, "calibration": c if (c or {}).get("state") == "running" else None,
                    "join": {"url": join_url(), "room_karaoke": room_in_karaoke()},
                    "singer_photos": (now_photos := singer_photos.photos_of(on, key=str((n.get("song") or {}).get("id") or ""))),
                    # each picture's face round (the overlays' rounds show the face, not the whole scene)
                    "photo_crops": singer_photos.crops([*now_photos.values(), *((nxt or {}).get("photos") or {}).values(),
                                                        *lineup_photos.values(),
                                                        *([nxt["intro_picture"]] if (nxt or {}).get("intro_picture") else [])]),
                    "singer_pictures": singer_photos.pictures_of(on),
                    "demo_screens": demo.screens()})                # the rehearsal's screens (the renderer's feed)


@karaoke_api.get("/karaoke/search")
def search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"results": []})
    try:
        limit = max(1, min(40, int(request.args.get("limit") or 8)))
    except ValueError:
        limit = 8
    try:
        rows = src.catalog_search(q, limit)
    except Exception as e:  # noqa: BLE001
        return _err(502, f"The song search didn't answer: {e}")
    for r in rows:
        dup = store().find_existing(key=song_key(r["artist"], r["title"]))
        r["have"] = dup["id"] if dup else None
    return jsonify({"results": rows})


@karaoke_api.get("/karaoke/artist")
def artist():
    """An artist's songs, most popular first (sources.artist_top), each marked if the library has it."""
    name = (request.args.get("name") or "").strip()
    if not name:
        return _err(400, "Say which artist: ?name=")
    try:
        o = src.artist_top(name)
    except Exception as e:  # noqa: BLE001
        return _err(502, f"The song search didn't answer: {e}")
    for r in o["results"]:
        dup = store().find_existing(key=song_key(r["artist"], r["title"]))
        r["have"] = dup["id"] if dup else None
    return jsonify(o)


@karaoke_api.get("/karaoke/playlist")
def playlist():
    """A Spotify playlist or album, read (sources.spotify_list), each song marked if the library has it."""
    url = (request.args.get("url") or "").strip()
    try:
        o = src.spotify_list(url)
    except src.SourceError as e:
        return _err(400, str(e))
    for t in o["tracks"]:
        dup = store().find_existing(key=song_key(t["artist"], t["title"]))
        t["have"] = dup["id"] if dup else None
    return jsonify(o)


@karaoke_api.post("/karaoke/import")
def import_list():
    """Every song of a Spotify playlist or album into the library to be prepared (owner, 26 Nov), skipping the ones
    it has; with {queue: true}, each into the queue too (at the end, in the list's order)."""
    b = _body()
    try:
        o = src.spotify_list(str(b.get("url") or ""))
    except src.SourceError as e:
        return _err(400, str(e))
    st, added, had = store(), 0, 0
    for t in o["tracks"]:
        dup = st.find_existing(key=song_key(t["artist"], t["title"]))
        song = dup or st.add_song({"kind": "lrclib", "artist": t["artist"], "title": t["title"],
                                   "duration": t["duration"]})
        if dup:
            had += 1
        else:
            added += 1
        if b.get("queue"):
            st.queue_add(song["id"])
    return jsonify({"name": o["name"], "added": added, "had": had, "total": len(o["tracks"])})


@karaoke_api.post("/karaoke/requests")
def add_request():
    b = _body()
    st = store()
    if b.get("url"):
        url = str(b["url"]).strip()
        if not src.is_url(url):
            return _err(400, "That isn't a link.")
        kind = src.classify_url(url)
        req = {"kind": kind, "url": url}
        vid = _youtube_id(url) if kind == "youtube" else None
        dup = st.find_existing(video_id=vid) if vid else None
    elif b.get("title"):
        req = {"kind": "lrclib", "artist": str(b.get("artist") or ""), "title": str(b["title"]),
               "duration": b.get("duration"),
               **{k: b[k] for k in FACTS if b.get(k) is not None}}         # the search's facts: genre, year, rank...
        dup = st.find_existing(key=song_key(req["artist"], req["title"]))
    elif b.get("q"):
        q = str(b["q"]).strip()
        if src.is_url(q):
            return _err(400, "Send a link as {url}.")
        req, dup = {"kind": "text", "q": q}, None
    else:
        return _err(400, "Say which song: {q}, {url} or {artist, title, duration}.")
    song = dup or st.add_song(req)
    if b.get("tags"):                                    # its own tags (a song set's), joined to the ones it has
        st.tag_song(song["id"], add=b["tags"])
    if b.get("queue") == "now":                          # on now (as soon as it is ready: store.play)
        try:
            st.play(song["id"])
        except LookupError as e:
            return _err(409, str(e))
    elif b.get("queue"):                                 # true or "end": the end; "next": up next
        st.queue_add(song["id"], next=b.get("queue") == "next", singers=_singers(b))
    return jsonify({"song_id": song["id"], "existing": bool(dup)})


def _youtube_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


@karaoke_api.post("/karaoke/songs/<sid>/retry")
def retry(sid: str):
    """Prepare the song again from nothing: a failed one, or one stuck preparing (its running step ends)."""
    from . import song_worker
    w = song_worker()
    if w is not None:
        return jsonify({"ok": True}) if w.restart(sid) else _err(404, "No such song.")
    s = store().update_song(sid, status="queued", error=None, detail="")
    return jsonify(s) if s else _err(404, "No such song.")


@karaoke_api.post("/karaoke/songs/<sid>/refine")
def refine(sid: str):
    """Refer a song whose lyrics were off for the careful pass (worker.refine, tools/karaoke/refine.py: every voice
    out, heard, the whole lyrics timed at once): song.refine says how it is going. Or undo it, or cancel the wait."""
    import time as _time
    from . import song_worker
    b, st = _body(), store()
    with st.lock:
        song = st.s["songs"].get(sid)
        r = dict((song or {}).get("refine") or {})
    if song is None:
        return _err(404, "No such song.")
    if b.get("undo"):
        w = song_worker()
        if w is None or not w.undo_refine(sid):
            return _err(409, "There's nothing to undo.")
        return jsonify({"ok": True})
    if b.get("cancel"):
        if r.get("state") != "waiting":
            return _err(409, "It isn't waiting.")
        st.update_song(sid, refine={**r, "state": "cancelled", "detail": ""})
        return jsonify({"ok": True})
    if song.get("status") != "ready":
        return _err(409, "The song isn't ready yet.")
    if r.get("state") in ("waiting", "working"):
        if r.get("state") == "waiting" and "bulk" in b and bool(b["bulk"]) != bool(r.get("bulk")):
            r = {**r, "bulk": bool(b["bulk"])}        # one of many after all (or not): its place in the line
            st.update_song(sid, refine=r)
        return jsonify({"ok": True, "refine": r})
    r = {"state": "waiting", "detail": "", "error": None, "asked_at": _time.time(),
         "note": str(b.get("note") or "")[:300] or None, "times": int(r.get("times") or 0) + 1,
         "bulk": bool(b.get("bulk"))}                 # bulk: one of many, behind songs referred by themselves
    st.update_song(sid, refine=r)
    return jsonify({"ok": True, "refine": r})


@karaoke_api.post("/karaoke/songs/<sid>/tags")
def song_tags_set(sid: str):
    """{add?: [names], remove?: [names]}: the song's own tags (store.song_tags: a song set's tag, beside its genre
    and decade) -> {song}."""
    b = _body()
    if not any(isinstance(b.get(k), (list, str)) for k in ("add", "remove")):
        return _err(400, "Send {add: [names]} or {remove: [names]}.")
    song = store().tag_song(sid, add=b.get("add"), remove=b.get("remove"))
    if song is None:
        return _err(404, "No such song.")
    return jsonify({"song": public_song(song)})


@karaoke_api.patch("/karaoke/songs/<sid>")
def patch_song(sid: str):
    b = _body()
    if "user_offset_ms" not in b:
        return _err(400, "Send {user_offset_ms}.")
    ms = int(max(-10000, min(10000, int(b["user_offset_ms"]))))
    if store().update_song(sid, user_offset_ms=ms) is None:
        return _err(404, "No such song.")
    return jsonify({"id": sid, "user_offset_ms": ms})


@karaoke_api.delete("/karaoke/songs/<sid>")
def delete_song(sid: str):
    return jsonify({"ok": True}) if store().remove_song(sid) else _err(404, "No such song.")


@karaoke_api.get("/karaoke/songs/<sid>/lyrics")
def song_lyrics(sid: str):
    with store().lock:
        song = store().s["songs"].get(sid)
        lyr = dict(song.get("lyrics") or {}) if song else None
    if song is None:
        return _err(404, "No such song.")
    doc = lyr or {"kind": "none", "lines": []}
    if song.get("duet_set") is not False and (song.get("duet") or {}).get("found"):   # a duet's parts (duet.py)
        from . import duet as duet_mod
        doc = duet_mod.apply(doc, duet_mod.load(song_dir(sid)))
    if store().s["settings"].get("child_mode"):        # child mode: swear words as dashes, and when to mute them
        from .profanity import censor
        sung = None
        try:                                            # what Whisper heard: [{w, t0, t1}] (or {"words": [...]})
            raw = json.loads((song_dir(sid) / "sung.json").read_text())
            sung = raw.get("words") if isinstance(raw, dict) else raw
        except (OSError, ValueError):
            pass
        try:
            doc = censor(doc, sung if isinstance(sung, list) else None)
        except Exception as e:  # noqa: BLE001 - never lose the lyrics to child mode: at least the words masked
            error(f"karaoke child mode ({sid}): {e}")
            doc = censor(doc, None)
    return jsonify(doc)


@karaoke_api.post("/karaoke/songs/<sid>/duet")
def song_duet(sid: str):
    """{duet: true | false | null}: a person's word on whether the song is a duet (null: as found, karaoke/duet.py).
    The library's Duets tag follows it; false also shows a found duet as one voice."""
    b = request.get_json(silent=True) or {}
    if "duet" not in b or b["duet"] not in (True, False, None):
        return _err(400, "Send {duet: true, false or null}.")
    if store().update_song(sid, duet_set=b["duet"]) is None:
        return _err(404, "No such song.")
    with store().lock:
        song = dict(store().s["songs"][sid])
        rev = int(song.get("lyrics_rev") or 0) + 1
    store().update_song(sid, lyrics_rev=rev)            # the screens fetch its lyrics again (parts on or off)
    return jsonify({"song": public_song({**song, "lyrics_rev": rev})})


@karaoke_api.get("/karaoke/songs/<sid>/<stem>.m4a")
def song_audio(sid: str, stem: str):
    if stem not in ("instrumental", "vocals") or not re.fullmatch(r"k[0-9a-f]{10}", sid):
        return _err(404, "No such file.")
    f = song_dir(sid) / f"{stem}.m4a"
    if not f.is_file():
        return _err(404, "Not ready yet.")
    return send_file(f, mimetype="audio/mp4", conditional=True, max_age=3600)


def _singers(b: dict) -> Any:
    """The body's singers: [names], or the first version's one {singer}."""
    return b.get("singers") if b.get("singers") is not None else b.get("singer")


@karaoke_api.post("/karaoke/queue")
def queue():
    b = _body()
    op, st = str(b.get("op") or ""), store()
    idx = b.get("index")
    try:
        if op == "add":
            st.queue_add(str(b.get("song_id")), None if idx is None else int(idx), next=bool(b.get("next")),
                         singers=_singers(b))
        elif op in ("singers", "singer"):
            st.queue_singers(str(b.get("qid")), _singers(b))
        elif op == "remove":
            st.queue_remove(str(b.get("qid")))
        elif op == "move":
            st.queue_move(str(b.get("qid")), int(idx))
        elif op == "clear":
            st.queue_clear()
        elif op == "add_wrap":
            st.queue_add_wrap(None if idx is None else int(idx), next=bool(b.get("next")))
        elif op == "add_break":
            st.queue_add_break(None if idx is None else int(idx), next=bool(b.get("next")))
        elif op == "set_song":
            st.queue_set_song(str(b.get("qid")), str(b.get("song_id")))
        else:
            return _err(400, "op is add, remove, move, singers, clear, add_wrap, add_break or set_song.")
    except KeyError:
        return _err(404, "No such song or queue entry.")
    except LookupError:
        return _err(409, "That entry or song can't take this.")
    except (TypeError, ValueError):
        return _err(400, "index is a number.")
    snap = st.snapshot()
    return jsonify({"queue": snap["queue"], "sung": snap["sung"]})


@karaoke_api.post("/karaoke/heard")
def heard():
    """{rev, song_id, pos_s}: where the page playing the sound has it now (store.heard) -> {ok}."""
    b = _body()
    try:
        ok = store().heard(int(b.get("rev")), str(b.get("song_id")), float(b.get("pos_s")))
    except (TypeError, ValueError):
        return _err(400, "rev, song_id and pos_s.")
    return jsonify({"ok": ok})


@karaoke_api.post("/karaoke/singers")
def singers():
    """{add?: [names], remove?: [names]}: tonight's names, set before anyone sings -> {singers}."""
    from . import singer_photos
    b, st = _body(), store()
    out = st.roster(add=b.get("add"), remove=b.get("remove"))
    if isinstance(b.get("remove"), list):
        singer_photos.drop(st.unused(b["remove"]))      # a name's photo goes with it, unless another session has it
    return jsonify({"singers": out})


@karaoke_api.get("/karaoke/sessions")
def sessions_list():
    """-> {session, sessions}: the one on, and all of them (the one on first)."""
    st = store()
    return jsonify({"session": st.snapshot()["session"], "sessions": st.sessions()})


@karaoke_api.post("/karaoke/session")
def session():
    """{op: new, name?} | {op: switch, id} | {op: rename, id, name} | {op: delete, id} (store's sessions)
    -> {session, sessions, queue, singers}."""
    from . import singer_photos
    b, st = _body(), store()
    op = b.get("op")
    try:
        if op == "new":
            st.new_session(b.get("name"))
        elif op == "switch":
            st.switch_session(str(b.get("id") or ""))
        elif op == "rename":
            st.rename_session(str(b.get("id") or ""), b.get("name"))
        elif op == "delete":
            singer_photos.drop(st.delete_session(str(b.get("id") or "")))   # photos no session has any more
        else:
            return _err(400, "op is new, switch, rename or delete.")
    except KeyError:
        return _err(404, "No such session.")
    except ValueError as e:
        return _err(400, str(e))
    snap = st.snapshot()
    return jsonify({"session": snap["session"], "sessions": snap["sessions"], "queue": snap["queue"],
                    "singers": snap["singers"]})


@karaoke_api.post("/karaoke/player")
def player():
    b = _body()
    action = str(b.get("action") or "")
    try:
        if action == "play":
            p = store().play(b.get("song_id"), b.get("qid"))
        elif action in ("pause", "resume", "restart", "stop", "next", "prev", "seek", "skip_bg"):
            p = store().control(action, b.get("pos_s"))
        else:
            return _err(400, "action is play, pause, resume, restart, stop, next, prev, seek or skip_bg.")
    except KeyError:
        return _err(404, "No such song.")
    except LookupError as e:
        return _err(409, str(e))
    return jsonify({"player": p})


def calibration_view() -> dict | None:
    """The app's speaker calibration (routes/sound/calibrate.py), as /now and /state carry it: the panel shows its
    progress, show_service's karaoke feed keeps the mic on while it runs. None when there has been none."""
    from routes.sound import calibrator
    c = calibrator().state()
    return None if c.get("state") in (None, "idle") else c


@karaoke_api.post("/karaoke/calibrate")
def calibrate():
    """Measure the karaoke output's delay with a mic (``{mic?}``: a show input stream; unset: the output's room's own):
    the app's calibration (POST /api/sound/calibrate) of the output the karaoke plays on; its progress is in /state's
    calibration."""
    from routes.sound import calibrator
    mic = _body().get("mic")
    try:
        return jsonify({"calibration": calibrator().start(store().output(), mic=mic if isinstance(mic, str) and mic else None)})
    except ValueError as e:
        return _err(409, str(e))


@karaoke_api.get("/karaoke/outputs")
def outputs():
    """Where the karaoke sound can play: the app's sound outputs (GET /api/sound/outputs?for=karaoke), each with
    its delay; the ones karaoke can't play to are marked."""
    from routes.sound.api import output_rows
    return jsonify({"outputs": output_rows("karaoke")})


@karaoke_api.post("/karaoke/settings")
def settings():
    b = _body()
    o = b.get("output")
    if isinstance(o, str) and o != "screen":
        from smsound import outputs as O
        if not O.known(o):
            return _err(400, "That isn't one of this deployment's sound outputs.")
    try:
        return jsonify({"settings": store().settings(**{k: b[k] for k in ("guide", "autoplay", "audio_delay_ms", "highlight", "child_mode", "muted", "screen", "output", "lights_follow") if k in b})})
    except (TypeError, ValueError):
        return _err(400, "guide is 0..1, autoplay true/false, audio_delay_ms a number, highlight words | dot | both, "
                         "lights_follow room | song, "
                         "screen a screen's id (or null), output a sound output karaoke can play to (screen:<id> | device:<id> | sonos:<zone> | none, "
                         "null: the karaoke screen's page).")

"""karaoke.song_intros: a picture made for each song its singer sings (owner, 28 Nov: "if we have the singer in
advance we could commission the intro art afresh for each song ... 'this person' singing 'this song' ... if we sent the
instruction at least 60s ahead of the end of prior song it could work"; "'add this girl into this picture of the
Beatles' could also work as a theme").

A queue entry whose singers have photos, once it is on or among the next AHEAD, gets one picture, ahead of every
other riff (it has a deadline: about a song's length). Two themes, picked at random per song:

  * ``world``: the song's world. One LLM pass (the pictures' vetting task) turns the title, artist and year into a
    scene and a pose; the singer is put in it with the riffs' likeness words (singer_riffs.LEAD / LIKENESS). Two
    singers with photos: both, together (the combine workflow).
  * ``band``: one singer into the best performing or band picture of the song's artist (routes/karaoke/pictures.py:
    the photo scenes' library, already vetted for children), performing with them (the combine workflow).

The picture introduces the song on the screens (the intro card: /karaoke/now ``intro_picture``) and joins each of
its singers' riffs, named after the song, so it is in their gallery and the photo scenes. Not made in time: the
intro uses one of their riffs. Child mode: as the riffs (the prompt asks for a children's picture, the result is
vetted). State: ``<karaoke state>/singers/intros.json`` {qid: {song_id, names, theme, state, files?, at}}.
"""
from __future__ import annotations

import json
import random
import shutil
import time
from pathlib import Path
from typing import Any, Optional

from utils.logger import error, info

AHEAD = 3                 # the song on and the next two
KEEP_S = 24 * 3600        # an intro's record is forgotten after this (its pictures stay among the riffs)
BAND_APPEAL = 0.6         # a band picture at least this engaging
BAND_SHARE = 0.5          # the share of songs (with such a picture) that put the singer in with the band
COMBINE = "qwen21-combine"

SCENE_TOOL = {"name": "song_scene", "description": "The picture for a singer performing a song at a karaoke party.",
              "parameters": {"type": "object", "properties": {
                  "picture": {"type": "string", "description": "One or two sentences, at most 45 words: where they "
                              "are, what they wear and their pose, as an instruction to an image model."}},
                  "required": ["picture"]}}
SCENE_SYSTEM = ("You design one fun, striking picture for a family karaoke party's big screen: the singer performing "
                "a song, placed in that song's world. Use what you know of the song and its artist: the story, "
                "setting, mood and era, the artist's style and stage look. Name no real people, no text or logos, "
                "family friendly. Start with the pose (e.g. 'Singing into a microphone ...').")
BAND_PROMPT = ("Add the person from the first image into the second image, performing alongside the band as one of "
               "them, singing into a microphone at the front. Same face, hair and age as in the first image, "
               "recognisably them; dressed to match the band's look and era; lit like the second image. One of each "
               "person, natural anatomy. Photorealistic, joyful, family friendly, no text.")
DUET_LEAD = "Show the two people from these two photos together in a completely new scene: "
DUET_LIKENESS = (" Take only each person's face, hair and age from their photo, recognisably them; ignore the photos' "
                 "poses, settings and clothes. Two people, natural full-body poses, natural anatomy. Photorealistic, "
                 "joyful, family friendly, no text.")


def _path() -> Path:
    from . import singer_photos as sp
    return sp.folder() / "intros.json"


def load() -> dict:
    try:
        d = json.loads(_path().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d: dict) -> None:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(p)


def plan() -> list[str]:
    """Queue an intro for each entry on or soon whose singers have photos; forget old ones. -> the qids to make, in
    queue order."""
    from . import api, singer_photos as sp
    st = api.store()
    with st.lock:
        q, n = st.s["queue"], st.s["sung"]
        soon = [dict(e) for e in q[n:n + AHEAD]]
        live = {e["qid"] for e in q}
    with sp._lock:
        idx = sp._index()
        d = load()
        changed = False
        for e in soon:
            names = [x for x in e.get("singers") or [] if str(x).lower() in idx]
            if not names or not e.get("song_id"):
                continue
            if e["qid"] in d and d[e["qid"]].get("song_id") == e["song_id"]:
                continue                                    # made (or making) for this song; Change song makes anew
            d[e["qid"]] = {"song_id": e["song_id"], "names": names[:2], "state": "queued", "at": time.time()}
            changed = True
        for k in [k for k, v in d.items() if k not in live and time.time() - (v.get("at") or 0) > KEEP_S]:
            del d[k]
            changed = True
        if changed:
            _save(d)
    order = [e["qid"] for e in soon]
    return [k for k in order if d.get(k, {}).get("state") == "queued"]


def step(backend) -> bool:
    """Make the next intro, if any is waiting. -> one was tried."""
    todo = plan()
    if not todo or backend is None:
        return False
    qid = todo[0]
    from . import api, singer_photos as sp, singer_riffs as sr
    with sp._lock:
        d = load()
        job = d.get(qid)
        if not job or job.get("state") != "queued":
            return False
        job["state"] = "making"
        _save(d)
    t0 = time.time()
    files: list[str] = []
    try:
        with api.store().lock:
            song = dict(api.store().s["songs"].get(job["song_id"]) or {})
        idx = sp._index()
        rows = [idx[n.lower()] for n in job["names"] if n.lower() in idx]
        photos = [sp.folder() / r["file"] for r in rows]
        child = sr.child_mode()
        theme, images, prompt, workflow = _recipe(song, photos, child)
        data = backend(images, prompt, sr.new_seed(), "none", workflow)
        files = _keep(sp, sr, rows, qid, song, data, child)
    except Exception as e:                              # noqa: BLE001 - the intro falls back to a riff
        error(f"karaoke song intro: {qid}: {e}")
        theme = None
    with sp._lock:
        d = load()
        if qid in d and d[qid].get("song_id") == job["song_id"]:    # not if its song was changed meanwhile
            d[qid].update(state="done" if files else "failed", files=files, theme=theme)
            _save(d)
    if files:
        info(f"karaoke song intro: {qid} {song.get('title')!r} ({theme}) in {time.time() - t0:.0f} s")
    return True


def _recipe(song: dict, photos: list[Path], child: bool) -> tuple[str, list[Path], str, Optional[str]]:
    """(theme, images, prompt, workflow or None for the deployment's own) for a song and its singers' photos."""
    from . import singer_riffs as sr
    tail = sr.CHILD if child else ""
    band = _band_picture(song) if len(photos) == 1 else None
    if band and random.random() < BAND_SHARE:
        return "band", [photos[0], band], BAND_PROMPT + tail, COMBINE
    scene = _scene(song, len(photos))
    if len(photos) > 1:
        return "world", photos[:2], DUET_LEAD + scene + DUET_LIKENESS + tail, COMBINE
    return "world", photos[:1], sr.LEAD + scene + sr.LIKENESS + tail, None


def _band_picture(song: dict) -> Optional[Path]:
    """The song's artist's most engaging performing or band picture (the photo scenes' library), if there is one."""
    try:
        from . import pictures
        rows = pictures.song_pictures(song.get("id") or "").get("pictures") or []
    except Exception:                                   # noqa: BLE001
        return None
    good = [p for p in rows if p.get("kind") in ("live", "group") and (p.get("appeal") or 0) >= BAND_APPEAL
            and Path(p["path"]).is_file()]
    return Path(max(good, key=lambda p: p.get("appeal") or 0)["path"]) if good else None


def _scene(song: dict, singers: int) -> str:
    """The song's world as a scene and pose (one LLM pass); without the AI, a stage in the song's mood."""
    title, artist, year = song.get("title") or "a song", song.get("artist") or "", song.get("year")
    fallback = f"Singing into a microphone on a stage that captures the mood of the song '{title}'."
    try:
        from . import pictures
        if not pictures.ai_ready():
            return fallback
        import utils.llm as llm
        who = "one singer" if singers == 1 else "two singers, a duet"
        res = llm.call_json(pictures.TASK, system=SCENE_SYSTEM, tool=SCENE_TOOL, lenient=True,
                            user=f"Song: {title}" + (f" by {artist}" if artist else "") + (f" ({year})" if year else "")
                            + f". Performed by {who}.")
        pic = str((res.data or {}).get("picture") or "").strip() if res.ok and isinstance(res.data, dict) else ""
        return pic.rstrip(".") + "." if pic else fallback
    except Exception as e:                              # noqa: BLE001
        error(f"karaoke song intro: the scene for {title!r}: {e}")
        return fallback


def _keep(sp, sr, rows: list[dict], qid: str, song: dict, data: bytes, child: bool) -> list[str]:
    """Save the picture once per singer (each keeps their own copy among their riffs), after child mode's look."""
    if not data or not rows:
        return []
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((sp.SAVE_PX, sp.SAVE_PX))
    first = sp.folder() / f"{rows[0]['file'][:-4]}-song{qid[1:9]}.jpg"
    im.save(first, "JPEG", quality=88)
    if child and not sr.picture_ok(first):
        first.unlink(missing_ok=True)
        info(f"karaoke song intro: {qid}: not for children, thrown away")
        return []
    files = [first.name]
    for r in rows[1:]:
        f = sp.folder() / f"{r['file'][:-4]}-song{qid[1:9]}.jpg"
        shutil.copyfile(first, f)
        files.append(f.name)
    title = song.get("title") or "Their song"
    with sp._lock:
        idx = sp._index()
        for r, f in zip(rows, files):
            row = idx.get(r["name"].lower())
            if row and row["file"] == r["file"]:
                row.setdefault("riffs", []).append({"scene": f"song{qid[1:9]}", "own": title, "song": True,
                                                    "state": "done", "v": sr.RIFF_V, "file": f, "w": im.width,
                                                    "h": im.height})
        sp._write(idx)
    return files


def picture(qid: Optional[str]) -> Optional[str]:
    """The intro picture's URL for a queue entry, once made."""
    if not qid:
        return None
    from . import singer_photos as sp
    j = load().get(qid) or {}
    f = (j.get("files") or [None])[0]
    return f"/api/karaoke/singers/photo/{f}" if f and (sp.folder() / f).is_file() else None

"""karaoke.singer_photos: a singer's own photo (owner, 28 Nov: "possible optionally for singers to upload photo (e.g.
from phone camera), exposed in the singer creation flow by e.g. clicking their lozenge. then we can show those on the
on-screen 'up next' etc. overlays, and also inject the current singer into the photostream for the vj machinery on
photo scenes").

One photo per name (tonight's names: store.singers), kept in ``<karaoke state>/singers/``: the JPEG (upright, longest
side SAVE_PX, the file name carrying a version so a changed photo is a new URL) and ``index.json`` {lower name: {name,
file, w, h, at, faces}}. ``faces`` are found after the upload by the pictures' vetting AI (when it can be asked), so
the photo scenes frame the singer's face as they do an artist's; until then the scenes frame the middle.

A photo goes with its name: removing the name (POST /karaoke/singers remove) or deleting its session drops it, unless
another saved session still has that name.
Never in git, never a screen's bucket.

  POST   /api/karaoke/singers/photo           multipart {name, photo}: set (or replace) that name's photo -> {photos}
  DELETE /api/karaoke/singers/photo?name=..   drop it -> {photos}
  GET    /api/karaoke/singers/photo/<file>    the JPEG
  POST   /api/karaoke/singers/riff            {name, scene, op: delete | remake} | {name, op: new, prompt} -> {riffs}
"""
from __future__ import annotations

import io
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from flask import abort, jsonify, request, send_file
from utils.logger import error, info

from . import api, singer_riffs
from .api import _err, karaoke_api
from .store import clean_singer, root

SAVE_PX = 1600            # the photo's longest side as kept
MAX_UPLOAD = 15 * 1024 * 1024
_lock = threading.Lock()


def folder() -> Path:
    return root() / "singers"


_memo: dict = {}


def _index() -> dict:
    """index.json, parsed; read again when it changes (29 Nov: /now read and parsed it several times a poll, each TV
    polling every second: ~3 % of the Flask process's GIL, with room_service inside it). A copy: callers may change it."""
    p = folder() / "index.json"
    try:
        st = p.stat()
        sig = (str(p), st.st_mtime_ns, st.st_size)
        if _memo.get("sig") != sig:
            d = json.loads(p.read_text())
            _memo.update(sig=sig, d=d if isinstance(d, dict) else {})
        return json.loads(json.dumps(_memo["d"]))
    except (OSError, ValueError):
        return {}


def _write(idx: dict) -> None:
    f = folder()
    f.mkdir(parents=True, exist_ok=True)
    tmp = f / "index.json.tmp"
    tmp.write_text(json.dumps(idx, indent=1))
    tmp.replace(f / "index.json")


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "singer"


def url(row: dict) -> str:
    return f"/api/karaoke/singers/photo/{row['file']}"


def photos() -> dict[str, str]:
    """Every name with a photo -> its URL (the panel's chips)."""
    return {r["name"]: url(r) for r in _index().values() if (folder() / r["file"]).is_file()}


def riffs() -> dict[str, list[dict]]:
    """Every name with riffs planned -> [{scene, label, state, url (made ones)}] (the chip's gallery)."""
    out = {}
    for r in _index().values():
        rows = []
        for x in r.get("riffs") or []:
            made = x.get("state") == "done" and (folder() / x["file"]).is_file()
            rows.append({"scene": x["scene"], "label": x.get("own") or singer_riffs.LABELS.get(x["scene"], x["scene"]),
                         "state": "done" if made else x.get("state"),
                         **({"url": f"/api/karaoke/singers/photo/{x['file']}"} if made else {})})
        if rows:
            out[r["name"]] = rows
    return out


def photos_of(names: Iterable[Any], key: str = "") -> dict[str, str]:
    """The pictures that introduce these names on the screens' overlays: {name: url}, names without one left out.
    With ``key`` (the song), one of each name's made riffs, picked at random but the same all through that song
    (owner, 28 Nov: "use a random riff image to introduce each of the singers ... for each song"); no riffs, or no
    key: the photo."""
    import hashlib
    idx = _index()
    out = {}
    for n in names or []:
        r = idx.get(str(n).lower())
        if not r or not (folder() / r["file"]).is_file():
            continue
        made = [x["file"] for x in r.get("riffs") or [] if x.get("state") == "done" and (folder() / x["file"]).is_file()]
        if key and made:
            h = int(hashlib.sha1(f"{key}:{r['file']}".encode()).hexdigest()[:8], 16)
            out[str(n)] = f"/api/karaoke/singers/photo/{made[h % len(made)]}"
        else:
            out[str(n)] = url(r)
    return out


FACE_SPAN = 1.7          # a face round shows this many face-heights across (a headshot)
_face_asked: dict = {}  # riff file -> when its faces were last asked for (once per 10 min at most)


def crops(urls: Iterable[str]) -> dict[str, dict]:
    """The screens' face rounds (owner, 2 Dec: the up-next pictures should read as faces, not a small figure in a
    scene): {url: {l, t, sw, sh}}, the square to show as fractions of the picture's width and height (left, top, side).
    Centred on the biggest face; a picture whose faces aren't known yet is cropped high in the middle, and a riff's
    faces are asked for once (the vetting AI, as a photo's are on upload) for the next poll."""
    by_file = {}
    for r in _index().values():
        by_file[r["file"]] = (r, None)
        for i, x in enumerate(r.get("riffs") or []):
            if x.get("file"):
                by_file[x["file"]] = (r, i)
    out = {}
    for u in urls or []:
        file = str(u).rsplit("/", 1)[-1]
        hit = by_file.get(file)
        if not hit:
            continue
        r, i = hit
        row = r if i is None else r["riffs"][i]
        w, h = row.get("w") or r.get("w"), row.get("h") or r.get("h")
        if not w or not h:
            continue
        faces = row.get("faces")
        if faces is None and i is not None and time.time() - _face_asked.get(file, 0) > 600:
            _face_asked[file] = time.time()
            threading.Thread(target=_find_riff_faces, args=(r["name"].lower(), file), name="karaoke-riff-faces",
                             daemon=True).start()
        f = max(faces or [], key=lambda f: f["w"] * f["h"], default=None)
        if f:
            side = min(w, h, max(f["h"] * h, f["w"] * w) * FACE_SPAN)
            cx, cy = (f["x"] + f["w"] / 2) * w, (f["y"] + f["h"] / 2) * h + side * 0.08   # a little below: shoulders
        else:
            side = min(w, h)
            cx, cy = w / 2, side / 2 + (h - side) * 0.25                                   # as the rounds were
        x0 = min(max(cx - side / 2, 0), w - side)
        y0 = min(max(cy - side / 2, 0), h - side)
        out[str(u)] = {"l": round(x0 / w, 4), "t": round(y0 / h, 4), "sw": round(side / w, 4), "sh": round(side / h, 4)}
    return out


def _find_riff_faces(key: str, file: str) -> None:
    """A riff's faces, found once (the vetting AI); none found is kept as [] so it isn't asked again."""
    from . import pictures
    try:
        if not pictures.ai_ready():
            return
        v = pictures.vet(folder() / file, "a guest at the party (not a famous artist)", {"source": "an AI picture"})
        if not v:
            return
        with _lock:
            idx = _index()
            for x in (idx.get(key) or {}).get("riffs") or []:
                if x.get("file") == file:
                    x["faces"] = v.get("faces") or []
            _write(idx)
        info(f"karaoke singer riff: {file}: {len(v.get('faces') or [])} faces")
    except Exception as e:                              # noqa: BLE001 - a riff without faces is still a riff
        error(f"karaoke singer riff: finding faces: {e}")


def pictures_of(names: Iterable[Any]) -> list[dict]:
    """The renderer's rows for the singers on now (stream_service lyric_feed: put first among the song's pictures)."""
    idx = _index()
    out = []
    for n in names or []:
        r = idx.get(str(n).lower())
        path = folder() / r["file"] if r else None
        if r and path.is_file():
            out.append({"id": f"singer/{r['file']}", "path": str(path), "w": r["w"], "h": r["h"], "kind": "singer",
                        "quality": 0.9, "appeal": 1.0, "faces": r.get("faces") or [], "name": r["name"]})
            for x in r.get("riffs") or []:                  # the AI's riffs on it (singer_riffs), as they are made
                if x.get("state") == "done" and (folder() / x["file"]).is_file():
                    out.append({"id": f"singer/{x['file']}", "path": str(folder() / x["file"]), "w": x["w"],
                                "h": x["h"], "kind": "singer", "quality": 0.9, "appeal": 0.95, "faces": [],
                                "name": r["name"], "riff": x["scene"]})
    return out


def _files(row: dict) -> list[str]:
    """A row's photo and its made riffs."""
    return [row["file"], *(x["file"] for x in row.get("riffs") or [] if x.get("file"))]


def put(name: str, data: bytes) -> dict:
    """Keep ``data`` (any image the phone sends) as ``name``'s photo, upright and at most SAVE_PX. -> the row."""
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(data))
    im = ImageOps.exif_transpose(im).convert("RGB")      # a phone's photo is often stored on its side
    im.thumbnail((SAVE_PX, SAVE_PX))
    f = folder()
    f.mkdir(parents=True, exist_ok=True)
    file = f"{_slug(name)}-{int(time.time() * 1000)}.jpg"
    im.save(f / file, "JPEG", quality=88)
    with _lock:
        idx = _index()
        old = idx.get(name.lower())
        row = {"name": name, "file": file, "w": im.width, "h": im.height, "at": time.time(), "faces": [],
               "riffs": singer_riffs.plan()}
        idx[name.lower()] = row
        _write(idx)
    for x in _files(old) if old else []:
        (f / x).unlink(missing_ok=True)
    singer_riffs.poke()
    threading.Thread(target=_find_faces, args=(name.lower(), file), name="karaoke-singer-faces", daemon=True).start()
    return row


def drop(names: Iterable[Any]) -> None:
    """Forget these names' photos (files and all)."""
    gone = []
    with _lock:
        idx = _index()
        for n in names or []:
            r = idx.pop(str(n).lower(), None)
            if r:
                gone += _files(r)
        if gone:
            _write(idx)
    for file in gone:
        (folder() / file).unlink(missing_ok=True)


def clear() -> None:
    """A new session: every photo goes."""
    with _lock:
        idx = _index()
        if idx:
            _write({})
    for r in idx.values():
        for x in _files(r):
            (folder() / x).unlink(missing_ok=True)


def _find_faces(key: str, file: str) -> None:
    """Ask the pictures' vetting AI where the faces are (it reports them for every picture it looks at)."""
    from . import pictures
    if not pictures.ai_ready():
        return
    try:
        v = pictures.vet(folder() / file, "a guest at the party (not a famous artist)", {"source": "a guest's phone"})
    except Exception as e:                              # noqa: BLE001 - a photo without faces is still a photo
        error(f"karaoke singer photo: finding faces: {e}")
        return
    if not v:
        return
    with _lock:
        idx = _index()
        r = idx.get(key)
        if r and r["file"] == file:
            r["faces"] = v.get("faces") or []
            _write(idx)
    info(f"karaoke singer photo: {file}: {len(v.get('faces') or [])} faces")


@karaoke_api.post("/karaoke/singers/photo")
def api_put_photo():
    name = clean_singer(request.form.get("name"))
    f = request.files.get("photo")
    if not name or f is None:
        return _err(400, "name and photo are needed.")
    data = f.read(MAX_UPLOAD + 1)
    if not data or len(data) > MAX_UPLOAD:
        return _err(400, "That photo is too big.")
    try:
        row = put(name, data)
    except Exception as e:                              # noqa: BLE001 - not an image PIL can read
        return _err(400, f"That isn't a photo this can read ({type(e).__name__}).")
    api.store().roster(add=[row["name"]])                   # a photo puts the name among tonight's
    return jsonify({"photos": photos()})


@karaoke_api.delete("/karaoke/singers/photo")
def api_drop_photo():
    drop([request.args.get("name") or ""])
    return jsonify({"photos": photos()})


@karaoke_api.post("/karaoke/singers/riff")
def api_riff():
    """{name, scene, op: delete | remake} | {name, op: new, prompt}: one riff gone, made again, or a new one of
    someone's own words -> {riffs}."""
    b = request.get_json(silent=True) or {}
    if b.get("op") == "new":
        if not str(b.get("prompt") or "").strip():
            return _err(400, "Say what to make.")
        if singer_riffs.child_mode() and not singer_riffs.words_ok(str(b.get("prompt"))):
            return _err(422, "Let's try something else.")
        if not singer_riffs.add_own(str(b.get("name") or ""), str(b.get("prompt"))):
            return _err(404, "That name has no photo.")
        return jsonify({"riffs": riffs()})
    if b.get("op") not in ("delete", "remake"):
        return _err(400, "op is new, delete or remake.")
    if not singer_riffs.act(str(b.get("name") or ""), str(b.get("scene") or ""), b["op"]):
        return _err(404, "No such riff.")
    return jsonify({"riffs": riffs()})


@karaoke_api.get("/karaoke/singers/photo/<file>")
def api_photo(file: str):
    if not re.fullmatch(r"[a-z0-9-]+-\d+(-[a-z0-9]+)?\.jpg", file) or not (folder() / file).is_file():
        abort(404)
    return send_file(folder() / file, mimetype="image/jpeg", max_age=86400 * 30)

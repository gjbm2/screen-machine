"""karaoke.wrap: the End show picture (owner, 6 Dec: an "End show" entry in the queue "which then shows a 'wrap'
photo on screen of all the singers as pop-stars (doesn't have to be kids themed unless child mode is on)"; "we have
time to commission etc. the end photo when the 'session ending' is 2 songs away or whatever").

Made as the 11-girl thank-you picture was (5-6 Dec), because the edit model holds no more than about 4 faces:

  1. each singer with a photo, alone, full length at their curtain call on flat chroma green (the deployment's edit
     workflow, one at a time; cached per photo and child mode, so a second show costs nothing for the same singers);
  2. an empty stage at the end of a show (text-to-image, 16:9; cached per child mode);
  3. put together here: the green keyed out, everyone scaled by head-to-feet height in one or two rows, contact
     shadows, the stage's crowd silhouettes back over their feet;
  4. one "keep everything, only relight" pass of the edit model, so it reads as one photograph;
  5. each face put back from its portrait (the pass drifts small faces), found in the relit picture first
     (cv2.matchTemplate: the pass moves the scene a few pixels, and pasting at the old place doubled every face).

Commissioned when the End show is about as far off as the making takes (BASE_S + PER_SINGER_S for each portrait not
made yet), or at once when it is reached without one. Until it is made the screens show the singers' faces in a ring
(/karaoke/now lineup). State: ``<karaoke state>/wrap/wrap.json`` {key, state, done, total, file?, at, salt}.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from typing import Optional

from flask import abort, jsonify, send_file
from utils.logger import error, info

from .api import _body, karaoke_api, store

BASE_S = 150.0            # the stage, the relight pass and putting it together
PER_SINGER_S = 45.0       # one curtain-call portrait
MARGIN_S = 60.0           # started this much before the estimate says it must
RETRY_S = 300.0           # a failed one is tried again after this
W, H = 3840, 2160
STAGE_WORKFLOW = "krea2-turbo"

POSES = ["both arms raised high in triumph", "one hand on the heart, the other waving", "holding a microphone up "
         "high, cheering", "making a heart shape with both hands", "arms spread wide open", "waving with one hand, "
         "the other on the hip", "blowing a kiss to the crowd", "both arms up, cheering with joy", "giving two thumbs "
         "up", "taking a little bow", "holding a microphone, waving with the other hand", "pointing at the crowd with "
         "a big grin"]
OUTFITS = ["a silver sequinned outfit", "a gold sparkly jumpsuit", "a hot-pink sequinned outfit", "a purple glitter "
           "outfit", "a turquoise sequinned jumpsuit", "a rainbow sequinned outfit", "a lilac sparkly outfit", "a red "
           "sequinned jumpsuit", "a blue glitter outfit", "a pink and silver sparkly jumpsuit", "a white and gold "
           "stage outfit", "an emerald sequinned outfit"]
PORTRAIT = ("Show the same person from this photo as a {who} at the curtain call at the end of their show: full "
            "length, standing facing the camera, head to toe with the feet visible, {pose}, a big smile, wearing "
            "{outfit}{kid}, and sparkly shoes. Plain flat bright chroma-key green background (#00FF00) filling the "
            "whole frame, no floor, no props, no shadows on the background, even soft studio lighting. Keep their "
            "face exactly as in the photo: the same face shape, eyes, eyebrows, nose, mouth, teeth, hair colour and "
            "hairline, their real age and natural proportions (not a cartoon, not a bigger head); ignore the photo's "
            "pose, setting and clothes. One person only, photorealistic, family friendly, no text.")
STAGE = ("A wide photograph of an empty concert stage at the very end of a pop show, seen from the audience: a big "
         "glossy dark stage floor across the lower half of the picture, nobody on the stage, a shower of colourful "
         "confetti and streamers falling, sweeping pink, purple and gold spotlights and beams from a lighting rig "
         "overhead, haze, a glittering sequin curtain backdrop, the dark silhouettes of the cheering audience's heads "
         "and raised hands along the very bottom edge. Joyful, celebratory, photorealistic, no people on stage, no "
         "text, no logos.")
RELIGHT = ("Keep this photograph exactly as it is: the same {n} people, each with exactly the same face, hair, pose, "
           "outfit, size and place on the stage, the same stage, lights, confetti and crowd. Only make it look like "
           "one real photo taken at the end of the show: the coloured stage lights falling on them, matching light "
           "and colour on their skin and outfits, rim light from behind, soft shadows on the stage floor, the same "
           "depth of field. {n} people, all faces clearly visible, no text.")

_lock = threading.Lock()
_wake = threading.Event()
_thread: Optional[threading.Thread] = None


def folder() -> Path:
    from .store import root
    return root() / "wrap"


def load() -> dict:
    try:
        d = json.loads((folder() / "wrap.json").read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d: dict) -> None:
    p = folder() / "wrap.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(p)


def _update(**kw) -> dict:
    with _lock:
        d = load()
        d.update(kw)
        _save(d)
        return d


def _cast() -> tuple[list[dict], bool]:
    """The session's singers with photos, in the order they came ([{name, file}]), and child mode."""
    from . import singer_photos as sp
    st = store()
    with st.lock:
        names = st._lineup()
        child = bool(st.s["settings"].get("child_mode"))
    idx = sp._index()
    rows = []
    for n in names:
        r = idx.get(str(n).lower())
        if r and (sp.folder() / r["file"]).is_file():
            rows.append({"name": n, "file": r["file"]})
    return rows, child


def _key(rows: list[dict], child: bool, salt: int) -> str:
    return hashlib.sha1(json.dumps([[r["name"], r["file"]] for r in rows] + [child, salt]).encode()).hexdigest()[:12]


def _pick(name: str, salt: int, opts: list[str], k: int) -> str:
    h = int(hashlib.sha1(f"{name.lower()}:{salt}:{k}".encode()).hexdigest()[:8], 16)
    return opts[h % len(opts)]


def _portrait_path(file: str, child: bool, salt: int) -> Path:
    return folder() / "portraits" / f"{Path(file).stem}-{'k' if child else 'a'}{salt}.png"


def state() -> dict:
    """/karaoke/now's wrap facts: {picture (made for tonight's singers as they are), making: [done, total] while it
    is being made}."""
    d = load()
    rows, child = _cast()
    cur = d.get("key") == _key(rows, child, int(d.get("salt") or 0))
    f = d.get("file")
    pic = f"/api/karaoke/wrap/{f}" if cur and d.get("state") == "done" and f and (folder() / f).is_file() else None
    return {"picture": pic, "making": [d.get("done", 0), d.get("total", 0)] if d.get("state") == "making" else None}


# ---- the making ------------------------------------------------------------------------------------------------

def _portrait(backend, row: dict, child: bool, salt: int) -> Optional[Path]:
    from . import singer_photos as sp, singer_riffs as sr
    out = _portrait_path(row["file"], child, salt)
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    p = PORTRAIT.format(who="child pop star" if child else "pop star", pose=_pick(row["name"], salt, POSES, 0),
                        outfit=_pick(row["name"], salt, OUTFITS, 1),
                        kid=" with glitter, a child's age-appropriate stage costume" if child else " with glitter")
    for seed in (7 + salt, 17 + salt):
        try:
            data = backend(sp.folder() / row["file"], p + (sr.CHILD if child else ""), seed)
        except Exception as e:                          # noqa: BLE001 - another seed, then without them
            error(f"karaoke wrap: {row['name']}: {e}")
            continue
        out.write_bytes(data)
        if child and not sr.picture_ok(out):
            out.unlink(missing_ok=True)
            continue
        return out
    return None


def _stage(backend, child: bool) -> Optional[Path]:
    out = folder() / f"stage-{'k' if child else 'a'}.jpg"
    if out.is_file():
        return out
    try:
        data = backend(None, STAGE, 55, "none", STAGE_WORKFLOW, {"width": "2048", "height": "1152"})
    except Exception as e:                              # noqa: BLE001
        error(f"karaoke wrap: the stage: {e}")
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def _cutout(path: Path):
    """A portrait with its green keyed out, cropped: (RGBA image, the body's column, the head's top row)."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = g - np.maximum(r, b)
    alpha = np.clip(1 - (m - 25) / 60, 0, 1)
    a[..., 1] = np.where(m > 0, np.maximum(r, b), g)          # no green fringe
    im = Image.fromarray(np.dstack([a, alpha * 255]).astype(np.uint8), "RGBA")
    al = im.getchannel("A").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    im.putalpha(al)
    box = al.point(lambda v: 255 if v > 60 else 0).getbbox()
    if box:
        im = im.crop(box)
    A = np.asarray(im.getchannel("A")) > 128
    hh = A.shape[0]
    cols = np.where(A[int(hh * 0.75):].any(axis=0))[0]          # the legs' middle
    cx = int(np.median(cols)) if len(cols) else A.shape[1] // 2
    band = A[:, max(0, cx - int(hh * 0.05)): cx + int(hh * 0.05)]
    rows = np.where(band.any(axis=1))[0]
    return im, cx, int(rows[0]) if len(rows) else 0


def _rows(n: int) -> list[tuple[int, float, float, float]]:
    """(count, feet y, head-to-feet height, spacing) for each row, back first."""
    if n <= 6:
        sp = min(W * 0.15, W * 0.86 / max(n, 1))
        return [(n, H * 0.84, min(H * 0.46, sp * 3.0), sp)]
    back = n // 2 + 1
    front = n - back
    sb, sf = min(W * 0.128, W * 0.88 / back), min(W * 0.142, W * 0.90 / front)
    return [(back, H * 0.775, min(H * 0.355, sb * 2.8), sb), (front, H * 0.86, min(H * 0.40, sf * 2.8), sf)]


def compose(portraits: list[Path], stage: Path):
    """The singers stood on the stage. -> (picture, [(face centre x, y, face width, height)] per singer)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
    bg = Image.open(stage).convert("RGB").resize((W, H), Image.LANCZOS)
    canvas = bg.copy()
    faces = []
    spots, i = [], 0
    for k, (cnt, feet, body, spread) in enumerate(_rows(len(portraits))):
        for j in range(cnt):
            spots.append((portraits[i], W / 2 + (j - (cnt - 1) / 2) * spread, feet, body, 0.9 if k == 0 and cnt < len(
                portraits) else 1.0))
            i += 1
    for path, x, fy, body, bright in spots:
        im, cx, head = _cutout(path)
        s = body / max(1, im.height - head)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        cx, head = int(cx * s), int(head * s)
        rgb = Image.merge("RGB", im.split()[:3])
        rgb = ImageEnhance.Brightness(rgb).enhance(bright)
        rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (255, 140, 210)), 0.07)       # the stage's pink light
        im = Image.merge("RGBA", (*rgb.split(), im.getchannel("A")))
        pad = 40
        sh = Image.new("L", (int(body * 0.42) + 2 * pad, int(body * 0.07) + 2 * pad), 0)
        ImageDraw.Draw(sh).ellipse((pad, pad, sh.width - 1 - pad, sh.height - 1 - pad), fill=170)
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        canvas.paste((0, 0, 0), (int(x - sh.width / 2), int(fy - sh.height / 2)), sh)
        top = int(fy - im.height)
        canvas.paste(im, (int(x - cx), top), im)
        faces.append((x, top + head + body * 0.075, body * 0.105, body * 0.14))
    S = np.asarray(bg).astype(np.float32)
    lum = S.mean(axis=2)
    crowd = np.zeros((H, W), np.float32)
    y0 = int(H * 0.86)
    crowd[y0:] = np.clip((60 - lum[y0:]) / 40, 0, 1)
    crowd[y0:y0 + 30] *= np.linspace(0, 1, 30)[:, None]
    cm = Image.fromarray((crowd * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    canvas.paste(bg, (0, 0), cm)
    return canvas, faces


def faces_back(blend, comp, faces):
    """Each face from the put-together picture back into the relit one: found there first (the pass moves the scene
    a few pixels), colour-matched, pasted through a feathered ellipse."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    B = np.asarray(blend).astype(np.float32)
    C = np.asarray(comp).astype(np.float32)
    out = blend.copy()
    gB = cv2.cvtColor(B.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    for (fx, fy, fw, fh) in faces:
        x0, y0, x1, y1 = int(fx - fw / 2), int(fy - fh / 2), int(fx + fw / 2), int(fy + fh / 2)
        if x0 < 0 or y0 < 0 or x1 > W or y1 > H or x1 - x0 < 8:
            continue
        patch = C[y0:y1, x0:x1]
        tpl = cv2.cvtColor(patch.astype(np.uint8), cv2.COLOR_RGB2GRAY)
        best = (-1.0, x0, y0, 1.0)
        r = int(max(24, fw * 0.4))
        sx0, sy0 = max(0, x0 - r), max(0, y0 - r)
        win = gB[sy0:min(H, y1 + r), sx0:min(W, x1 + r)]
        for sc in (0.9, 0.95, 1.0, 1.05, 1.1):
            t = cv2.resize(tpl, None, fx=sc, fy=sc)
            if t.shape[0] >= win.shape[0] or t.shape[1] >= win.shape[1]:
                continue
            res = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
            _mn, mx, _ml, loc = cv2.minMaxLoc(res)
            if mx > best[0]:
                best = (mx, sx0 + loc[0], sy0 + loc[1], sc)
        score, bx, by, sc = best
        if score < 0.35:                                # not found: leave the relit face
            continue
        p = cv2.resize(patch, None, fx=sc, fy=sc)
        ph, pw = p.shape[:2]
        if by + ph > H or bx + pw > W:
            continue
        tgt = B[by:by + ph, bx:bx + pw]
        p = (p - p.mean(axis=(0, 1))) / (p.std(axis=(0, 1)) + 1e-3) * tgt.std(axis=(0, 1)) + tgt.mean(axis=(0, 1))
        m = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(m).ellipse((pw * 0.12, ph * 0.08, pw * 0.88, ph * 0.92), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(max(2, pw * 0.08)))
        out.paste(Image.fromarray(np.clip(p, 0, 255).astype(np.uint8)), (bx, by), m)
    return out


def build(rows: list[dict], child: bool, salt: int, key: str) -> None:
    from PIL import Image
    from . import singer_riffs as sr
    backend = sr.backend
    if backend is None:
        return
    t0 = time.time()
    total = len(rows) + 2
    _update(key=key, state="making", done=0, total=total, at=t0)
    ports = []
    for i, r in enumerate(rows):
        p = _portrait(backend, r, child, salt)
        if p:
            ports.append(p)
        _update(done=i + 1)
    stage = _stage(backend, child)
    _update(done=len(rows) + 1)
    if not ports or not stage:
        _update(state="failed", at=time.time())
        return
    comp, faces = compose(ports, stage)
    d = folder()
    cj = d / "composite.jpg"
    comp.save(cj, quality=95)
    pic = comp
    try:
        data = backend(cj, RELIGHT.format(n=len(ports)), 3 + salt)
        import io
        blend = Image.open(io.BytesIO(data)).convert("RGB")
        if abs(blend.width / blend.height - W / H) < 0.03:
            pic = faces_back(blend.resize((W, H), Image.LANCZOS), comp, faces)
    except Exception as e:                              # noqa: BLE001 - the put-together picture, unrelit
        error(f"karaoke wrap: the relight pass: {e}")
    name = f"wrap-{key}.jpg"
    pic.save(d / name, quality=92)
    for old in d.glob("wrap-*.jpg"):
        if old.name != name:
            old.unlink(missing_ok=True)
    _update(state="done", done=total, file=name, at=time.time())
    info(f"karaoke wrap: {len(ports)} singers in {time.time() - t0:.0f} s")


def _due() -> Optional[tuple[list[dict], bool, int, str]]:
    """What to make now, if anything: the End show is near (or reached) and tonight's picture isn't made."""
    st = store()
    with st.lock:
        due = st.wrap_due_in()
    if due is None:
        return None
    rows, child = _cast()
    if not rows:
        return None
    d = load()
    salt = int(d.get("salt") or 0)
    key = _key(rows, child, salt)
    if d.get("key") == key and (d.get("state") == "done" or
                                (d.get("state") == "failed" and time.time() - (d.get("at") or 0) < RETRY_S)):
        return None
    missing = sum(1 for r in rows if not _portrait_path(r["file"], child, salt).is_file())
    if due > BASE_S + PER_SINGER_S * missing + MARGIN_S:
        return None
    return rows, child, salt, key


def _run() -> None:
    while True:
        _wake.wait(10)
        _wake.clear()
        try:
            job = _due()
            if job:
                build(*job)
        except Exception as e:                          # noqa: BLE001 - tried again on the next turn
            error(f"karaoke wrap: {e}")
            _update(state="failed", at=time.time())
            time.sleep(30)


def start() -> None:
    global _thread
    if _thread is None:
        _thread = threading.Thread(target=_run, name="karaoke-wrap", daemon=True)
        _thread.start()
    _wake.set()


@karaoke_api.post("/karaoke/wrap")
def api_wrap():
    """{op: remake}: a new picture (new poses and outfits, new portraits), made at once if the End show is near."""
    if str(_body().get("op") or "") != "remake":
        return jsonify({"error": "op: remake"}), 400
    d = load()
    _update(salt=int(d.get("salt") or 0) + 1, state="idle")
    start()
    return jsonify(state())


@karaoke_api.get("/karaoke/wrap/<file>")
def api_wrap_file(file: str):
    import re
    if not re.fullmatch(r"wrap-[0-9a-f]{12}\.jpg", file) or not (folder() / file).is_file():
        abort(404)
    return send_file(folder() / file, mimetype="image/jpeg", max_age=86400 * 30)

"""karaoke.singer_riffs: a few AI pictures made from each singer's own photo (owner, 28 Nov: "if singer photos are
uploaded, we should commission a few ai photo gen riffs of each singer (queued sensibly, etc. dropped in when
complete). e.g. 'this person on stage at Wembley', 'this person singing at ronnie scotts', 'this person dressed as a
popstar' etc. and make those available in same way ... spirit is fun").

Each photo gets PER_SINGER scenes picked at random from SCENES, listed in the singer's row of singer_photos' index
(``riffs``: [{scene, state, file?, w?, h?}], state queued | making | done | failed). One worker makes them one at a
time, round the singers (everyone's first before anyone's second), the earliest photo first. A new photo starts its
riffs again; the name's riffs go with its photo (singer_photos.drop / clear).

Made pictures join the singer's own photo in the photo scenes (singer_photos.pictures_of). The making itself is
``backend``: None until a generator is set (set_backend); until then the riffs wait, queued, and start when it is.
"""
from __future__ import annotations

import random
import re
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from utils.logger import error, info

PER_SINGER = 4
# The scene first, then the likeness (28 Nov, on PC22's qwen21-edit: "keep this person exactly" first, with the photo
# extended to 16:9, kept the photo untouched and only painted round it; this way it put her on the Wembley stage).
LEAD = "Show the same person from this photo in a completely new scene: "
LIKENESS = (" Take only their face, hair and age from the photo, recognisably them; ignore the photo's pose, "
            "setting and clothes. One person, a natural full-body pose, natural anatomy. Photorealistic, joyful, "
            "family friendly, no text.")
RIFF_V = 3               # riffs made under an older recipe are made again
# Each scene gives a pose (28 Nov: without one, the edit kept the photo's crouch and drew extra legs).
SCENES = {
    "wembley": "Singing into a microphone, standing on the main stage at Wembley Stadium, a huge crowd with phone "
               "lights, big stage lights and confetti.",
    "ronnie": "Standing at a vintage microphone, singing at Ronnie Scott's jazz club in London: an intimate room, warm "
              "low light, a jazz trio behind them.",
    "popstar": "Striking a confident pop-star pose in a sequinned stage outfit, a glamorous photo shoot with coloured "
               "studio lights.",
    "glasto": "Standing centre stage with a microphone, headlining the Pyramid Stage at Glastonbury at sunset, flags "
              "waving in the crowd.",
    "rock": "Standing and playing an electric guitar like a rock star, smoke and spotlights on a concert stage.",
    "disco": "Standing and dancing with both arms up on a lit 1970s disco dance floor under a mirror ball, in a "
             "sparkly disco outfit.",
    "westend": "Standing centre stage with arms open wide, starring in a West End musical: a big theatre stage, "
               "bright costumes, the chorus behind them.",
    "unplugged": "Sitting on a stool with an acoustic guitar, singing on a cosy stage with fairy lights.",
}

LABELS = {"wembley": "Wembley", "ronnie": "Ronnie Scott's", "popstar": "Pop star", "glasto": "Glastonbury",
          "rock": "Rock star", "disco": "Disco", "westend": "West End", "unplugged": "Unplugged"}

Backend = Callable[..., bytes]   # (the singer's photo, the prompt, a seed, a refiner or None) -> the made picture
refiner_own = "none"             # someone's own words' refiner (generation_api.yaml own_refiner)
backend: Optional[Backend] = None
_wake = threading.Event()
_thread: Optional[threading.Thread] = None


def set_backend(fn: Optional[Backend]) -> None:
    """The generator riffs are made with (None: they wait); photos kept before there was one get theirs; starts the
    worker."""
    global backend
    backend = fn
    if fn is not None:
        from . import singer_photos as sp
        with sp._lock:
            idx = sp._index()
            old = [r for r in idx.values() if "riffs" not in r]
            for r in old:
                r["riffs"] = plan()
            if old:
                sp._write(idx)
    start()


def plan() -> list[dict]:
    """A new photo's riffs: PER_SINGER scenes, queued."""
    return [{"scene": k, "state": "queued", "v": RIFF_V, "seed": new_seed()}
            for k in random.sample(list(SCENES), PER_SINGER)]


def new_seed() -> int:
    return random.randrange(1, 2**31)


MINE_MAX = 300          # a typed riff's words
CHILD = " Suitable for young children: fully clothed, nothing scary, violent or grown-up."


def prompt(scene: str, own: str | None = None, child: bool = False) -> str:
    """A scene's prompt; ``own``: the words someone typed (Make your own), in place of a scene's; ``child``: the
    karaoke's child mode."""
    what = own.strip().rstrip(".") + ", in a setting that suits it." if own else SCENES[scene]
    return LEAD + what + LIKENESS + (CHILD if child else "")


def child_mode() -> bool:
    from . import api
    return bool(api.store().s["settings"].get("child_mode"))


# ---- child mode (owner, 28 Nov: "ensure it doesn't accidentally do anything risque if child mode is turned on"):
# typed words are checked before anything is made (a word list, then the vetting AI), the prompt asks for a picture
# for young children, and every riff made is looked at by the pictures' vetting AI and thrown away if not child-safe.
NOT_FOR_KIDS = re.compile(
    r"\b(nude|nudes|naked|nudity|topless|bare|breasts?|boobs?|nipples?|genitals?|penis|vagina|bum|butt|buttocks|"
    r"erotic|sexy|sexual|sex|seductive|lingerie|underwear|bikini|thong|stripper|"
    r"blood|bloody|gore|gory|wounds?|corpses?|dead|death|kill\w*|murder\w*|gun|guns|rifle|knife|knives|weapons?|"
    r"bomb|terroris\w*|nazi|hitler|torture\w*|suicide|"
    r"drunk|beer|wine|vodka|alcohol|cigarettes?|smoking|vape|drugs?|cocaine|weed|"
    r"fuck\w*|shit|bitch|dick)\b", re.I)
WORDS_TOOL = {"name": "judge_words", "description": "Judge a picture request for a young children's party.",
              "parameters": {"type": "object", "properties": {
                  "ok": {"type": "boolean", "description": "true only if the picture asked for is clearly fine for "
                                                           "young children: no nudity or skimpy clothes, nothing "
                                                           "sexual, violent, gory, frightening, drink, drugs or rude."}},
                  "required": ["ok"]}}


def words_ok(words: str) -> bool:
    """Child mode: may a picture of these words be made? A word list, then the vetting AI when it can be asked (no
    AI: the word list alone)."""
    if NOT_FOR_KIDS.search(words):
        return False
    from . import pictures
    if not pictures.ai_ready():
        return True
    import utils.llm as llm
    res = llm.call_json(pictures.TASK, system="You check picture requests typed by children at a birthday party.",
                        user=f"Picture request: {words}", tool=WORDS_TOOL, lenient=True)
    return bool(res.ok and isinstance(res.data, dict) and res.data.get("ok") is True)


def picture_ok(path: Path) -> bool:
    """Child mode: the vetting AI's look at a made riff (no AI to ask: kept, the prompt asked for a child-safe one)."""
    from . import pictures
    if not pictures.ai_ready():
        return True
    v = pictures.vet(path, "a child at a karaoke party, in a made-up scene", {"source": "an AI picture"})
    return v is None or v.get("child_safe") is True


def start() -> None:
    global _thread
    if _thread is None:
        _thread = threading.Thread(target=_run, name="karaoke-singer-riffs", daemon=True)
        _thread.start()
    _wake.set()


def poke() -> None:
    """Something was queued."""
    _wake.set()


def next_job(idx: dict) -> Optional[tuple[str, int]]:
    """(name key, riff index) to make next: the fewest done first (round the singers), the earliest photo first."""
    best = None
    for key, row in idx.items():
        riffs = row.get("riffs") or []
        if any(r.get("state") == "making" for r in riffs):
            continue
        queued = [i for i, r in enumerate(riffs) if r.get("state") == "queued"]
        q = next((i for i in queued if riffs[i].get("own")), queued[0] if queued else None)
        if q is None:
            continue
        # someone's own riff first (they are waiting for it), then round the singers
        rank = (0 if riffs[q].get("own") else 1, sum(r.get("state") == "done" for r in riffs), row.get("at") or 0)
        if best is None or rank < best[0]:
            best = (rank, key, q)
    return (best[1], best[2]) if best else None


def _run() -> None:
    from . import singer_photos as sp
    with sp._lock:                                      # one being made when the app last stopped: again
        idx = sp._index()
        stuck = [x for r in idx.values() for x in r.get("riffs") or []
                 if x.get("state") == "making" or x.get("v") != RIFF_V]
        for x in stuck:
            if x.get("file"):
                (sp.folder() / x["file"]).unlink(missing_ok=True)
            for k in ("file", "w", "h"):
                x.pop(k, None)
            x.update(state="queued", v=RIFF_V)
        if stuck:
            sp._write(idx)
    from . import song_intros
    while True:
        _wake.wait(15)                                  # often enough to start a song's intro in good time
        _wake.clear()
        if _thread is not threading.current_thread():   # replaced, or let go (a test's): this one ends
            return
        if backend is None:
            try:
                configure()                             # the key may have been put there since
            except Exception as e:                      # noqa: BLE001
                error(f"karaoke singer riffs: {e}")
        while backend is not None:
            try:
                if song_intros.step(backend):           # a song's intro first: it has a deadline
                    continue
            except Exception as e:                      # noqa: BLE001
                error(f"karaoke song intro: {e}")
            with sp._lock:
                idx = sp._index()
                job = next_job(idx)
                if job is None:
                    break
                key, i = job
                row = idx[key]
                r = row["riffs"][i]
                r["state"] = "making"
                photo_file = row["file"]
                sp._write(idx)
            fn = backend
            ok, out = False, None
            t0 = time.time()
            try:
                child = child_mode()
                data = (fn(sp.folder() / photo_file, prompt(r["scene"], r.get("own"), child),
                           int(r.get("seed") or 0), refiner_own if r.get("own") else None)
                        if fn else None)
                out = _save(sp, photo_file, r["scene"], data) if data else None
                if out and child and not picture_ok(sp.folder() / out["file"]):
                    (sp.folder() / out["file"]).unlink(missing_ok=True)
                    info(f"karaoke singer riff: {key} {r['scene']}: not for children, thrown away")
                    out = None
                ok = out is not None
            except Exception as e:                      # noqa: BLE001 - one riff failing never stops the rest
                error(f"karaoke singer riff: {key} {r['scene']}: {e}")
            with sp._lock:
                idx = sp._index()
                row = idx.get(key)
                if row and row["file"] == photo_file and i < len(row.get("riffs") or []):
                    keep = {"scene": r["scene"], "v": RIFF_V, "seed": r.get("seed"),
                            **({"own": r["own"]} if r.get("own") else {})}
                    row["riffs"][i] = ({**keep, "state": "done", **out} if ok else {**keep, "state": "failed"})
                    sp._write(idx)
                elif out:                               # the photo changed or went meanwhile: not wanted now
                    (sp.folder() / out["file"]).unlink(missing_ok=True)
            if ok:
                info(f"karaoke singer riff: {key} {r['scene']} in {time.time() - t0:.0f} s")


def _save(sp, photo_file: str, scene: str, data: bytes) -> Optional[dict]:
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((sp.SAVE_PX, sp.SAVE_PX))
    file = f"{photo_file[:-4]}-{scene}.jpg"
    im.save(sp.folder() / file, "JPEG", quality=88)
    return {"file": file, "w": im.width, "h": im.height}


# ---- the generator: a deployment's generation API (docs/API.md), as deployments/<id>/generation_api.yaml says
POLL_S = 60                # each long poll (the API's most)
GIVE_UP_S = 20 * 60        # a riff not made by then is failed


_said_waiting = False


def configure() -> None:
    """Set the backend from the deployment's generation_api.yaml (karaoke start, then each minute while there is
    none): its API with this machine's key, or this machine's own app with none. No file, or no key for a remote one:
    riffs stay queued until the key is there."""
    global _said_waiting
    import smconfig
    import yaml
    try:
        cfg = yaml.safe_load(smconfig.path("generation_api.yaml").read_text()) or {}
    except (OSError, ValueError):
        return
    base = str(cfg.get("base") or "")
    try:
        key = smconfig.secret("generation_api.key").read_text().strip() or None
    except OSError:
        key = None
    if base == "local":
        # this machine's own API: the key when there is one (its jobs and limits are that key's), else keyless
        base = smconfig.url("flask") + "/api/v1"
    else:
        if not base or not key:
            if not _said_waiting:
                info("karaoke singer riffs: no generation API key (~/.config/screen-machine/generation_api.key): "
                     "waiting for one")
                _said_waiting = True
            start()
            return
    params = cfg.get("params") if isinstance(cfg.get("params"), dict) else {}
    global refiner_own
    refiner_own = str(cfg.get("own_refiner") or "none")
    set_backend(api_backend(base.rstrip("/"), key, str(cfg.get("workflow") or "auto"),
                            str(cfg.get("refiner") or "none"), params))
    info(f"karaoke singer riffs: made by {base}")


def api_backend(base: str, key: Optional[str], workflow: str, refiner: str, params: Optional[dict] = None) -> Backend:
    import base64
    import hashlib
    import json
    import urllib.error
    import urllib.request

    def call(method: str, url: str, body: Optional[dict] = None, extra: Optional[dict] = None, raw: bool = False):
        h = {"Accept": "application/json", **(extra or {})}
        if key:
            h["Authorization"] = f"Bearer {key}"
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        while True:
            req = urllib.request.Request(url, data=data, headers=h, method=method)
            try:
                with urllib.request.urlopen(req, timeout=POLL_S + 30) as r:
                    b = r.read()
                    return b if raw else json.loads(b)
            except urllib.error.HTTPError as e:
                if e.code == 429:                       # too many at once / the day's limit: as long as it says
                    time.sleep(min(600, float(e.headers.get("Retry-After") or 30)))
                    continue
                msg = e.read()[:300].decode("utf-8", "replace")
                raise RuntimeError(f"{e.code} {msg}") from None

    def make(photo, prompt: str, seed: int = 0, use_refiner: Optional[str] = None,
             use_workflow: Optional[str] = None, use_params: Optional[dict] = None) -> bytes:
        """``photo``: one image or a list (the combine workflow's two), or None (a text-to-image workflow);
        ``use_workflow``: other than the deployment's; ``use_params``: in place of its params."""
        imgs = [p.read_bytes() for p in (photo if isinstance(photo, list) else [photo] if photo else [])]
        p = {**((params or {}) if use_params is None else use_params), **({"seed": seed} if seed else {})}
        body = {"prompt": prompt, "workflow": use_workflow or workflow, "refiner": use_refiner or refiner, "n": 1,
                "wait": POLL_S,
                **({"params": p} if p else {}),
                **({"images": [{"data": "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii")}
                                for b in imgs]} if imgs else {})}
        idem = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:40]   # a retry: the same one
        g = call("POST", f"{base}/generations", body, {"Idempotency-Key": idem})
        t0 = time.time()
        while g.get("status") in ("queued", "running"):
            if time.time() - t0 > GIVE_UP_S:
                call("DELETE", f"{base}/generations/{g['id']}")
                raise RuntimeError("took too long")
            g = call("GET", f"{base}/generations/{g['id']}?wait={POLL_S}")
        if g.get("status") != "succeeded" or not g.get("outputs"):
            raise RuntimeError(f"{g.get('status')}: {(g.get('error') or {}).get('message', '')}")
        out = g["outputs"][0]
        return call("GET", out.get("download_url") or f"{base}/generations/{g['id']}/outputs/0", raw=True,
                    extra={"Accept": "*/*"})

    return make


def act(name: str, scene: str, op: str) -> bool:
    """One riff of ``name``'s: "delete" it (the scene goes), or "remake" it (a new seed, queued). -> found."""
    from . import singer_photos as sp
    gone = None
    with sp._lock:
        idx = sp._index()
        row = idx.get(name.lower())
        riffs = (row or {}).get("riffs") or []
        i = next((k for k, x in enumerate(riffs) if x.get("scene") == scene), None)
        if i is None:
            return False
        gone = riffs[i].get("file")
        if op == "delete":
            riffs.pop(i)
        else:
            riffs[i] = {"scene": scene, "state": "queued", "v": RIFF_V, "seed": new_seed(),
                        **({"own": riffs[i]["own"]} if riffs[i].get("own") else {})}
        sp._write(idx)
    if gone:
        (sp.folder() / gone).unlink(missing_ok=True)
    poke()
    return True


def add_own(name: str, words: str) -> bool:
    """A riff of someone's own words (owner, 28 Nov: "a 'create new' panel under riffs with a prompt text ... kids
    will enjoy dressing themselves up"): queued first. -> the name has a photo."""
    from . import singer_photos as sp
    words = " ".join(str(words or "").split())[:MINE_MAX]
    if not words:
        return False
    with sp._lock:
        idx = sp._index()
        row = idx.get(name.lower())
        if not row:
            return False
        riffs = row.setdefault("riffs", [])
        n = 1 + max((int(x["scene"][4:]) for x in riffs if str(x.get("scene", "")).startswith("mine")
                     and x["scene"][4:].isdigit()), default=0)
        riffs.append({"scene": f"mine{n}", "own": words, "state": "queued", "v": RIFF_V, "seed": new_seed()})
        sp._write(idx)
    poke()
    return True


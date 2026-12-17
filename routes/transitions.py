"""A screen's transition from one picture to the next (owner, 24 Nov): instead of a plain cross-fade, a short video
carries the picture on the screen (A) into the new one (B), contextualised to the pair in an appropriate creative way
("the viewer should be mildly entertained by the effect, and pleased to have seen it").

A scheduler `generate` with "transition": true (a param for the scheduler; pictures published by hand just cross-fade)
makes B, then here, before B goes up:
  1. the writer (routes/data/refiner-transition.txt, a vision prompt on both pictures and what they were made from)
     writes the video prompt;
  2. h3-fl2v draws ~4 s from A to B at its native size (both pictures at the drawn size; routes/generate.at_size),
     AI-upscaled x2 and RIFE x3 on the worker;
  3. the ease (routes/clip_ease.py, on the renderer's GPU when it can) slows it to PLAY_S, rising from stillness on A
     and coming to rest on B.
A day's pictures (the cloud's set, routes/scheduler/cloud.json) have theirs made ahead instead (commission, from a
scheduler `animate` with `to`): each is a cached object kept with B and listed on both pictures, and a publish that
asks for a transition (routes/publisher.py: the screen knows what it shows, A, and what it is putting up, B) plays the
one for that pair if there is one (cached), else cross-fades. A picture is known by its origin ("bucket/name", kept
on its copies), so a copy on a screen finds the transitions made for the original.

At publish time, the file goes in the screen's bucket under transitions/ (never an item of the bucket, never in a picture's clips that
play on other occasions) and is named in B's metadata (`transition`), which the TV page reads from the screen's
sidecar when B lands: it plays the transition once over A, swaps to B under it and fades it away. Both pictures'
sidecars list it (`transitions`), and B's publish history entry carries it, so a day can be replayed with its
transitions. Anything failing or taking longer than DEADLINE_S: B goes up with the plain cross-fade."""
import base64
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from utils.logger import info, warning

WORKFLOW = "h3-fl2v.json"
DRAW_S = 4.0                # drawn; H3 draws 17k + 5 frames, so 90 (3.75 s)
PLAY_S, RAMP_S = 15.0, 3.5  # on screen: eased in from A and out onto B
FADE_S = 8.0                # a change without one: the TV page's cross-fade (ClipCycle CROSSFADE_DURATION)
OUT_S = 1.8                 # the TV page's fade off a transition once its clip has ended (TransitionLayer OUT_MS)
DEADLINE_S = 540            # the new picture waits no longer than this for its transition (a cold GPU included)
AHEAD_S = 900               # a transition made ahead (commission) is given up after this, if it isn't drawn by then
EASE_AHEAD_S = 2400         # its ease, once drawn: it waits its turn in the renderer's batch queue (one at a time,
                            # 2-3.5 min each), and a night's clips and transitions queue together
FOLDER = "transitions"
WRITER = "refiner-transition.txt"
SCHEMA_FILE = "refiner-transition.schema.json"   # the answer's fields, next to the brief: both read on every call


def schema() -> dict:
    from routes.utils import findfile
    return json.loads(Path(findfile(SCHEMA_FILE)).read_text("utf-8"))


# What the video model does with a vague prompt: paint or light bursting out of the centre (owner, 24 Nov: "a bit much
# 'expanding paint star'"). A prompt with these words goes back to the writer once.
BURST = re.compile(r"\b(burst|explod|radiat|star ?burst|rays?\b|bloom|splash|shatter)", re.I)


def _frames(seconds):
    return 17 * max(1, round((24 * seconds - 5) / 17)) + 5


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _about(meta: dict) -> dict:
    return {"prompt": str(meta.get("prompt") or "")[:600], "tags": meta.get("tags") or []}


def _sidecar(path: Path) -> dict:
    try:
        return json.loads(path.with_suffix(path.suffix + ".json").read_text("utf-8"))
    except Exception:
        return {}


def write(a: bytes, b: bytes, meta_a: dict, meta_b: dict) -> dict:
    """The writer's answer (FIELDS) for a transition from picture a to picture b (JPEG/PNG bytes). A prompt that
    still reads like a burst goes back once with a note."""
    import routes.openai
    ask = {"A": _about(meta_a), "B": _about(meta_b), "pictures": "Two pictures are attached: A first, then B."}
    images = [{"name": "A.jpg", "image": _b64(a)}, {"name": "B.jpg", "image": _b64(b)}]
    out = {}
    for _ in range(2):
        out = routes.openai.openai_prompt(user_prompt=json.dumps(ask), system_prompt=WRITER, schema=schema(),
                                          images=images, verbose=False) or {}
        hit = BURST.search(out.get("full_prompt") or "")
        if not hit:
            break
        info(f"[transition] the writer's prompt has {hit.group(0)!r}: asking again")
        ask["note"] = (f"Your last full_prompt said {hit.group(0)!r}, which the video model turns into a burst from the "
                       f"centre. Write it again as directional movement, without that word: {out.get('full_prompt')}")
    return out


def draw(a: bytes, b: bytes, prompt: str, job_id: str, deadline: float, upscale: bool = True) -> tuple[str, float | None]:
    """The worker's from-to video (a local file) and its bill in USD (None when unknown)."""
    from routes.generate import at_size, worker_output
    from routes.jobs import runpod_api
    from routes.utils import _load_json_once
    entry = next(w for w in _load_json_once("workflow", "workflows.json") if w["id"] == WORKFLOW)
    from routes.utils import findfile
    graph = json.loads(Path(findfile(WORKFLOW)).read_text())
    node = next(n for n in graph.values() if {"width", "height", "length"} <= set(n.get("inputs", {})))
    node["inputs"]["prompt"] = prompt
    node["inputs"]["length"] = _frames(DRAW_S)
    for n in graph.values():
        if "noise_seed" in n.get("inputs", {}):
            n["inputs"]["noise_seed"] = int(time.time()) % 100_000_000
        # RIFE x3 at 24 fps (the graph's own is real speed, 48 fps): the in-betweens the ease slows to PLAY_S
        if n.get("class_type") == "FrameInterpolate":
            n["inputs"]["multiplier"] = 3
        if n.get("class_type") == "CreateVideo":
            n["inputs"]["fps"] = 24
    if upscale:          # finished at the new picture's size (as it is shown, at most 4K), as a screen clip is
        from argparse import Namespace
        from routes.generate import image_size, video_finish
        w, h = image_size({"image": _b64(b)}) or (3840, 2160)
        k = min(1.0, 3840 / max(w, h))
        video_finish(graph, Namespace(width=None, height=None, images=[{"image": _b64(b)}]), (round(w * k), round(h * k)))
    if not upscale:      # {{UPSCALE_FLAG}} nodes out, the in-betweens from the decoded frames
        ups = [k for k, n in graph.items() if "{{UPSCALE_FLAG}}" in n.get("_meta", {}).get("title", "")]
        decode = next(k for k, n in graph.items() if n.get("class_type") == "VAEDecode")
        for k in ups:
            del graph[k]
        for n in graph.values():
            for key, v in n.get("inputs", {}).items():
                if isinstance(v, list) and len(v) == 2 and v[0] in ups:
                    n["inputs"][key] = [decode, 0]
    size = (int(node["inputs"]["width"]), int(node["inputs"]["height"]))
    images = [at_size({"name": "input.png", "image": _b64(a)}, size),
              at_size({"name": "input2.png", "image": _b64(b)}, size)]
    endpoint = entry["runpod_id"]
    submitted = time.time()
    job = runpod_api.submit(endpoint, {"input": {"workflow": graph, "images": images}})
    info(f"[transition] drawing on {endpoint} ({job}): {prompt}")
    while True:
        if time.time() > deadline:
            runpod_api.cancel(endpoint, job, timeout=10)
            raise TimeoutError("the transition took too long to draw")
        time.sleep(3)
        try:
            state = runpod_api.status(endpoint, job)
        except Exception:
            continue
        if state.get("status") == "COMPLETED":
            out = worker_output(state.get("output"), job_id)
            if out.get("status") != "success":
                raise RuntimeError(out.get("message"))
            usd = None
            try:
                usd = (runpod_api.billing(endpoint, state, submitted) or {}).get("usd")
            except Exception:
                pass
            return out["message"], usd
        if state.get("status") in ("FAILED", "TIMED_OUT", "CANCELLED"):
            raise RuntimeError(f"the transition's job {state.get('status')}: {str(state.get('error'))[:200]}")


def ease(source: str, dst: Path, deadline: float, timeout: float | None = None) -> None:
    """The drawn transition slowed to PLAY_S, eased in and out, into dst (in its own process, as a clip's ease), its
    brightness levelled: the light it gives out runs straight from its first frame's to its last's (owner, 11 Dec:
    "why is s screen fluctuating brightness now?"; routes/clip_ease.py level_gains). Given
    up at the deadline (300 s at least), or after `timeout` when given (a commission: nothing waits on it)."""
    from routes.result_source import read_bytes
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.mp4")
        Path(src).write_bytes(read_bytes(source))
        part = str(dst) + ".part.mp4"
        subprocess.run(["nice", "-n", "10", sys.executable, "-m", "routes.clip_ease", src, part, str(PLAY_S),
                        str(RAMP_S), "0", "level"], check=True, capture_output=True, text=True,
                       # an ease under way gets its time (25 Nov: the deadline killed one at 04:01:00 that the GPU
                       # finished at 04:01:35); the deadline is for a drawing that never comes
                       timeout=timeout or max(300, deadline - time.time()), cwd=Path(__file__).resolve().parent.parent)
        tag = {"clip": {"eased": True, "transition": True, "play_s": PLAY_S, "returns": False, "levelled": True}}
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", part, "-c", "copy", "-metadata",
                        "comment=" + json.dumps(tag), "-movflags", "+faststart", str(dst)], check=True, timeout=120)
        os.remove(part)


def _note(path: Path, entry: dict) -> None:
    """List a transition on a picture's sidecar (`transitions`), keeping the rest."""
    sc = path.with_suffix(path.suffix + ".json")
    try:
        meta = json.loads(sc.read_text("utf-8")) if sc.exists() else {}
        meta["transitions"] = [t for t in meta.get("transitions") or [] if t.get("file") != entry["file"]] + [entry]
        sc.write_text(json.dumps(meta, indent=2, ensure_ascii=False), "utf-8")
    except Exception as e:
        warning(f"[transition] could not note it on {path.name}: {e}")


def note_published(screen: str, to_name: str, transition: dict) -> None:
    """After B is filed: both pictures' sidecars list the transition (B under its name in the bucket)."""
    from routes.bucketer import bucket_path
    folder = bucket_path(screen)
    entry = {**transition, "to": to_name}
    for name in (transition.get("from"), to_name):
        if name and (folder / name).exists():
            _note(folder / name, entry)
    # its own record, for the review page (records): the writer's working, cost and time, and later its score
    try:
        (folder / (transition["file"] + ".json")).write_text(json.dumps({**entry, "screen": screen}, indent=2), "utf-8")
    except Exception as e:
        warning(f"[transition] could not write its record: {e}")


def origin(path: Path, meta: dict | None = None) -> str:
    """What a picture is known by: the origin its sidecar carries (a copy's original), else "bucket/name"."""
    path = Path(path)
    got = (meta if meta is not None else _sidecar(path)).get("origin")
    return got if isinstance(got, str) and got else f"{path.parent.name}/{path.name}"


def _origin_file(o: str) -> Path:
    from routes.bucketer import bucket_path
    bucket, _, name = o.partition("/")
    return bucket_path(bucket) / name


def _made(o_from: str, o_to: str) -> dict | None:
    """The transition already made from one picture to the other (by origin), its file still there."""
    to = _origin_file(o_to)
    for t in _sidecar(to).get("transitions") or []:
        if t.get("from") == o_from and t.get("to") == o_to and (to.parent / str(t.get("file"))).exists():
            return t
    return None


def cached(screen: str, b_path: Path, meta_b: dict) -> dict | None:
    """The transition to play as `screen` changes from what it shows to the picture b_path (its metadata meta_b), as
    B's `transition` for the TV page (stamped with the publish time), or None: the plain cross-fade."""
    from routes.bucketer import bucket_path
    from routes.clips import published_still
    showing = published_still(screen)
    if not showing:
        return None
    t = _made(origin(bucket_path(screen) / showing), origin(b_path, meta_b))
    return {**t, "at": round(time.time(), 1)} if t else None


_LENGTHS: dict[str, float] = {}


def clip_seconds(t: dict) -> float | None:
    """A transition clip's own length (ffprobe, kept per file): the TV page plays it to its end."""
    try:
        from routes.bucketer import bucket_path
        parts = str(t.get("url") or "").split("/")             # /output/<bucket>/transitions/<name>.mp4
        f = Path(bucket_path(parts[2])) / str(t["file"]) if len(parts) > 3 and t.get("file") else None
        if not f or not f.exists():
            return None
        if str(f) not in _LENGTHS:
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                 capture_output=True, text=True, timeout=10).stdout.strip()
            _LENGTHS[str(f)] = float(out)
        return _LENGTHS[str(f)]
    except Exception as e:
        warning(f"[transition] no length for {t.get('file')}: {e}")
        return None


def change_seconds(t: dict | None) -> float:
    """How long a change plays on the TV: its transition (the clip's own length, else its play_s) and the fade off it;
    without one, the cross-fade."""
    if not t:
        return FADE_S
    return round((clip_seconds(t) or float(t.get("play_s") or PLAY_S)) + OUT_S, 1)


def commission(a: str | Path, b: str | Path) -> dict | None:
    """Make the transition from picture a to picture b (files in buckets) ahead of time and keep it with b
    (transitions/ in b's bucket), listed on both pictures' sidecars: a publish from a to b plays it (cached). The one
    already made for the pair if there is one; None if it couldn't be made (logged for the review page)."""
    import uuid
    a, b = Path(a), Path(b)
    oa, ob = origin(a), origin(b)
    if (t := _made(oa, ob)):
        info(f"[transition] {oa} -> {ob} already made")
        return t
    t0 = time.time()
    deadline = t0 + AHEAD_S
    job_id = f"transition-{uuid.uuid4().hex[:8]}"
    try:
        meta_a, meta_b = _sidecar(a), _sidecar(b)
        words = write(a.read_bytes(), b.read_bytes(), meta_a, meta_b)
        prompt = (words.get("full_prompt") or "").strip()
        if not prompt:
            raise RuntimeError("the writer gave no prompt")
        drawn, usd = draw(a.read_bytes(), b.read_bytes(), prompt, job_id, deadline)
        folder = b.parent / FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        name = time.strftime("%Y%m%d-%H%M%S") + f"-{job_id[-8:]}.mp4"
        # the deadline is for the drawing: once drawn (and paid for) the ease gets its time, queue and all (28 Nov: two
        # of the night's nine were killed at 300 s while still waiting in the renderer's queue, and cross-faded)
        ease(drawn, folder / name, deadline, timeout=EASE_AHEAD_S)
        entry = {"file": f"{FOLDER}/{name}", "url": f"/output/{b.parent.name}/{FOLDER}/{name}", "from": oa, "to": ob,
                 "connection": words.get("connection"), "device": words.get("device"), "idea": words.get("idea"),
                 "prompt": prompt, "writer": {k: words.get(k) for k in ("link_a", "link_b", "motion", "rest")},
                 "at": round(time.time(), 1), "play_s": PLAY_S, "cost_usd": usd, "made_s": round(time.time() - t0, 1)}
        for path in (a, b):
            _note(path, entry)
        (folder / (name + ".json")).write_text(json.dumps({**entry, "screen": b.parent.name}, indent=2), "utf-8")
        info(f"[transition] {oa} -> {ob} made in {entry['made_s']} s: {entry['idea']}")
        return entry
    except Exception as e:
        warning(f"[transition] {oa} -> {ob}: not made ({e}); that change cross-fades")
        _failed(b.parent.name, {"at": round(time.time(), 1), "error": str(e)[:300], "made_s": round(time.time() - t0, 1),
                                "from": oa, "to": ob})
        return None


_AT_ONCE = threading.BoundedSemaphore(2)   # transitions drawn at once (the video endpoint has 3 workers)
_PENDING_LOCK = threading.Lock()
PENDING = "pending.json"                   # in B's transitions/: commissioned, not yet made
TRIES = 3                                  # a commission cut short by restarts is made again up to this many times


def _edit_pending(b: Path, change) -> None:
    f = b.parent / FOLDER / PENDING
    with _PENDING_LOCK:
        try:
            rows = json.loads(f.read_text("utf-8")) if f.exists() else []
        except Exception:
            rows = []
        rows = change(rows)
        try:
            if rows:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(rows, indent=2), "utf-8")
            elif f.exists():
                f.unlink()
        except Exception as e:
            warning(f"[transition] could not keep {f}: {e}")


def commission_later(a: str | Path, b: str | Path, tries: int = 0) -> None:
    """commission in the background, two at a time (made in line, each held the schedule's loop for minutes). It is
    kept in B's transitions/pending.json until it has run, so one cut short by a Flask restart (its thread goes with
    the process) is made again when Flask starts (resume_pending). 27 Nov: a restart at 07:57 dropped 7 of the day's 9
    and the evening's replay cross-faded."""
    a, b = str(a), str(b)
    same = lambda r: (r.get("a"), r.get("b")) == (a, b)
    _edit_pending(Path(b), lambda rows: [r for r in rows if not same(r)]
                  + [{"a": a, "b": b, "at": round(time.time(), 1), "tries": tries + 1}])

    def run():
        try:
            with _AT_ONCE:
                made = commission(a, b)
            info(f"[animate] transition {os.path.basename(a)} -> {os.path.basename(b)}: "
                 + ((made.get("idea") or "made") if made else "not made (that change cross-fades)"))
        finally:
            _edit_pending(Path(b), lambda rows: [r for r in rows if not same(r)])
    threading.Thread(target=run, name=f"transition-{Path(b).name[:16]}", daemon=True).start()


def resume_pending() -> int:
    """At Flask's start: each transition commissioned and not made when the last process stopped, made again (up to
    TRIES times in all; one already made is found and kept). Returns how many were resumed."""
    from routes.bucketer import BASE_OUTPUT
    n = 0
    for f in sorted(Path(BASE_OUTPUT).glob(f"*/{FOLDER}/{PENDING}")):
        try:
            rows = json.loads(f.read_text("utf-8"))
        except Exception:
            rows = []
        f.unlink(missing_ok=True)
        for r in rows:
            a, b, tries = r.get("a"), r.get("b"), int(r.get("tries") or 0)
            if not a or not b or not Path(a).exists() or not Path(b).exists():
                continue
            if tries >= TRIES:
                warning(f"[transition] {origin(Path(a))} -> {origin(Path(b))}: given up after {tries} tries")
                _failed(Path(b).parent.name, {"at": round(time.time(), 1), "error": f"cut short {tries} times",
                                              "from": origin(Path(a)), "to": origin(Path(b))})
                continue
            commission_later(a, b, tries)
            n += 1
    if n:
        info(f"[transition] {n} commissioned before the restart and not made: making them now")
    return n


def records(screen: str) -> dict:
    """The screen's transitions for the review page, newest first (each with its pictures' URLs), and the ones that
    weren't made."""
    from routes.bucketer import bucket_path
    folder = bucket_path(screen) / FOLDER
    out = []
    for sc in sorted(folder.glob("*.mp4.json"), reverse=True):
        try:
            r = json.loads(sc.read_text("utf-8"))
        except Exception:
            continue
        for end in ("from", "to"):
            name = r.get(end)
            if name:     # a name in this bucket, or an origin ("bucket/name") for one made ahead
                bucket, _, file = name.rpartition("/")
                bucket = bucket or screen
                r[end + "_url"] = f"/output/{bucket}/{file}"
                r[end + "_thumb"] = f"/output/{bucket}/thumbnails/{file}.jpg"
        out.append({**r, "name": sc.name[:-len(".json")], "screen": screen})
    failed = []
    try:
        failed = [json.loads(l) for l in (folder / "failed.jsonl").read_text("utf-8").splitlines() if l.strip()]
    except Exception:
        pass
    return {"transitions": out, "failed": failed[::-1]}


def set_score(screen: str, name: str, score: int | None, note: str | None) -> dict:
    """The review page's score (1-5, or None to clear) and note on one transition."""
    from routes.bucketer import bucket_path
    if "/" in name or not name.endswith(".mp4"):
        raise FileNotFoundError(name)
    sc = bucket_path(screen) / FOLDER / (name + ".json")
    r = json.loads(sc.read_text("utf-8"))
    if score is not None and not (1 <= int(score) <= 5):
        raise ValueError("a score is 1 to 5")
    r["score"] = int(score) if score is not None else None
    if note is not None:
        r["note"] = note.strip()[:2000]
    r["scored_at"] = round(time.time(), 1)
    sc.write_text(json.dumps(r, indent=2), "utf-8")
    return r


def before_publish(screen: str, source: str, job_id: str, tracker=None, meta_b: dict | None = None,
                   upscale: bool = True) -> dict | None:
    """Make the transition from what `screen` shows to the new picture `source` (a path or URL): its metadata for B
    ({file, url, from, idea, prompt, at, cost_usd, play_s}), or None (nothing on the screen, or it failed: B
    cross-fades as before). Never raises."""
    from routes.bucketer import bucket_path
    from routes.clips import published_still
    from routes.result_source import read_bytes
    t0 = time.time()
    deadline = t0 + DEADLINE_S
    try:
        showing = published_still(screen)
        a_path = Path("output") / f"{screen}.jpg"           # the picture as fitted to the screen, as it is shown
        if not showing or not a_path.exists():
            info(f"[transition] {screen} shows no picture to start from: none")
            return None
        if tracker:
            stages = [*((tracker.get(job_id) or {}).get("stages") or []), "Transition"]
            tracker.update(job_id, message="Making the transition", stages=stages, stage_index=len(stages) - 1)
        a, b = a_path.read_bytes(), read_bytes(source)
        meta_a = _sidecar(bucket_path(screen) / showing)
        words = write(a, b, meta_a, meta_b or {})
        prompt = (words.get("full_prompt") or "").strip()
        if not prompt:
            raise RuntimeError("the writer gave no prompt")
        drawn, usd = draw(a, b, prompt, job_id, deadline, upscale)
        folder = bucket_path(screen) / FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        name = time.strftime("%Y%m%d-%H%M%S") + f"-{job_id[-8:]}.mp4"
        ease(drawn, folder / name, deadline)
        out = {"file": f"{FOLDER}/{name}", "url": f"/output/{screen}/{FOLDER}/{name}", "from": showing,
               "connection": words.get("connection"), "device": words.get("device"), "idea": words.get("idea"), "prompt": prompt,
               "writer": {k: words.get(k) for k in ("link_a", "link_b", "motion", "rest")}, "at": round(time.time(), 1), "play_s": PLAY_S,
               "cost_usd": usd, "made_s": round(time.time() - t0, 1)}
        info(f"[transition] {screen}: {showing} -> new picture in {out['made_s']} s: {out['idea']}")
        return out
    except Exception as e:
        warning(f"[transition] {screen}: none this time ({e}); the new picture cross-fades")
        _failed(screen, {"at": round(time.time(), 1), "error": str(e)[:300], "made_s": round(time.time() - t0, 1)})
        return None


def _failed(screen: str, row: dict) -> None:
    """A transition that wasn't made, for the review page (transitions/failed.jsonl)."""
    try:
        from routes.bucketer import bucket_path
        folder = bucket_path(screen) / FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "failed.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except Exception:
        pass


def next_instruction(screen: str) -> dict | None:
    """The `display` a screen's own Next event runs (its live top schedule, templated against its context as the
    scheduler would), or None when it has no Next."""
    from routes.scheduler_utils import get_current_context, process_instruction_jinja
    from routes.scheduler import scheduler_schedule_stacks
    stack = scheduler_schedule_stacks.get(screen) or []
    top = stack[-1] if stack else {}
    for t in top.get("triggers") or []:
        if t.get("type") == "event" and t.get("value") == "Next":
            for ins in (t.get("trigger_actions") or {}).get("instructions_block") or []:
                if ins.get("action") == "display":
                    return process_instruction_jinja(dict(ins), get_current_context(screen) or {"vars": {}}, screen)
    return None


def replay_walk(screen: str, display: dict, current: str | None, limit: int = 200) -> list:
    """The pictures a screen's Next walks from `current` until it is back there, or round once from the first when
    `current` isn't among them: the same chooser the scheduler's display runs (routes/publisher.choose_from_bucket),
    in a sandbox that shows nothing. [(bucket, filename), ...], starting and ending on the start. A walk with cards
    in the clock's rhythm (also_every) carries its own place and its own airtime record, so the screen's aren't
    touched; it goes round until it is back at the start, at the same place in the rhythm."""
    from routes.publisher import choose_from_bucket
    from routes import bucket_select
    kw = {k: display.get(k) for k in ("bucket", "tag", "day", "also_tag", "also_every")}
    rhythm = bool(kw.get("also_tag") and kw.get("also_every"))
    state = ({**bucket_select.walk_state(screen), "shares": dict(bucket_select._read("shares.json").get(screen) or {})}
             if rhythm else None)
    if rhythm:
        nxt = choose_from_bucket(screen, "Next", current=current or "", walk=state, **kw)
        if not nxt.get("filename"):
            return []
        # one lap of the set, its cards in their places: until the first of the set it showed comes round again
        walk, state, at = [(nxt["bucket"], nxt["filename"])], nxt["walk"], nxt["filename"]
        first = at if state.get("since") else None
        for _ in range(limit):
            step = choose_from_bucket(screen, "Next", current=at, walk=state, **kw)
            if not step.get("filename"):
                break
            walk.append((step["bucket"], step["filename"]))
            state, at = step["walk"], step["filename"]
            if state.get("since"):                 # one of the set, not a card
                if first is None:
                    first = at
                elif at == first:
                    break
        return walk
    nxt = choose_from_bucket(screen, "Next", current=current or "", **kw)
    if not nxt.get("filename"):
        return []
    back = choose_from_bucket(screen, "Previous", current=nxt["filename"], **kw)
    start = (back["bucket"], current) if current and back.get("filename") == current else (nxt["bucket"], nxt["filename"])
    walk, at = [start], start[1]
    for _ in range(limit):
        step = choose_from_bucket(screen, "Next", current=at, **kw)
        if not step.get("filename"):
            break
        walk.append((step["bucket"], step["filename"]))
        if step["filename"] == start[1]:
            break
        at = step["filename"]
    return walk


def day_replay(screen: str, day: str | None = None) -> dict:
    """A day's pictures on `screen` as the in-app replay plays them (owner, 30 Nov: "a view of the screen ... like
    Loope ... then replay today", not the TVs; 1 Dec: "the same replaying logic ... on the same scheduler code in a
    sandbox"): the screen's own Next (its schedule's `display`), walked with the scheduler's chooser without showing
    anything, from the picture it shows round and back; another day (`day`) is the same Next scoped to that day.
    Each step carries the transition made for that pair, if any. `days` lists the days it can replay, newest first."""
    from datetime import date
    from routes.bucketer import bucket_path
    from routes.bucket_select import pool_days, resolve_day, _facts
    from routes.clips import published_still
    display = next_instruction(screen)
    if not display:
        return {"screen": screen, "day": day, "days": [], "theme": None, "steps": [],
                "error": "this screen's schedule has no Next"}
    buckets = display.get("bucket") or [screen]
    buckets = [buckets] if isinstance(buckets, str) else list(buckets)
    tag = display.get("tag")
    shown_day = resolve_day(display.get("day") or "latest")
    if shown_day == "latest":
        shown_day = max((pool_days(b, tag=tag) or "" for b in buckets), default="") or None
    day = resolve_day(day) or shown_day
    scoped = {**display, "day": day}
    current = published_still(screen) if day == shown_day else None
    walk = replay_walk(screen, scoped, current)
    steps, prev = [], None
    for b, name in walk:
        p = bucket_path(b) / name
        t = _made(origin(prev), origin(p)) if prev else None
        steps.append({
            "name": name,
            "bucket": b,
            "url": f"/output/{b}/{name}",
            "thumb": f"/output/{b}/thumbnails/{name}.jpg",
            "transition": {"url": t.get("url"), "seconds": clip_seconds(t), "idea": t.get("idea")} if t else None,
        })
        prev = p
    days = set()
    for b in buckets:
        from routes.bucketer import ALLOWED_EXT
        for f in bucket_path(b).iterdir():
            if f.is_file() and f.suffix.lower() in ALLOWED_EXT:
                tags, _, _, made = _facts(f)
                if made and (not tag or tag in tags):
                    days.add(made)
    # The day's theme from the studio's own copy (the shared `day_themes`, live in its owner's context): the screen's
    # copy is only refreshed when its Replay_day trigger runs, so today's was never there (owner, 17 Dec).
    from routes.scheduler_utils import get_current_context, get_exported_variables_with_values
    theme = None
    for themes in (((get_exported_variables_with_values(screen) or {}).get("day_themes") or {}).get("value"),
                   ((get_current_context(screen) or {}).get("vars") or {}).get("day_themes")):
        if isinstance(themes, dict) and day and isinstance(themes.get(day), str) and themes[day].strip():
            theme = themes[day]
            break
    return {"screen": screen, "day": day, "days": sorted(days, reverse=True)[:30],
            "theme": theme if isinstance(theme, str) else None, "steps": steps}

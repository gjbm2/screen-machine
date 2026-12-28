"""aiohttp app: REST API, events WebSocket, media WebSockets and the dev page (LIVE_V1 §1).

No password (owner, 14 Oct).  With --local-control, /api/* and /dev* answer only this machine (the app's /renderer/
pass-through); /healthz, /media/* and /static/* stay open.  A media socket takes its session's ``?k=<key>`` (wrong
key -> close 4403).

Additive (LIVE_V1 1.1): POST /api/sessions/{id}/cue, GET /api/sessions/{id}/inputs, the catalog's api / vocab /
palettes / signals / errors blocks, the show-bus client task (--show-bus) and, dev only, GET /dev/art/{screen}.png:
the screen's current artwork (Flask's output/<screen>.jpg, read-only) letterboxed to a profile's size.
"""
from __future__ import annotations

import asyncio
import hmac
import io
import json
import logging
import pathlib
import time
from typing import Any, Optional, Sequence

from aiohttp import web

import smconfig

from . import __version__, binding, fx_interplay, mappings as mappings_mod, palettes
from .batch import Batch, known_kind
from .bodies import parse_body
from .director import MUSIC_WORD_LABELS, MUSIC_WORD_MODES
from .events import EventHub
from .library import Library
from .plugins import Registry
from .plugins.base import STAGES, ParamError
from .presets import Presets
from .preview import PreviewError, Previews
from .ratings import Ratings
from .profiles import PROFILES
from .inputs import ShowInputs, signal_catalog
from .sessions import SessionError, SessionManager

log = logging.getLogger("stream_service.server")

STATIC = pathlib.Path(__file__).resolve().parent / "static"
MAX_BODY = 64 << 20

MANAGER = web.AppKey("manager", SessionManager)
EVENTS = web.AppKey("events", EventHub)
PRESETS = web.AppKey("presets", Presets)
REGISTRY = web.AppKey("registry", Registry)
TASKS = web.AppKey("tasks", list)
ART_DIR = web.AppKey("art_dir", object)
SHOW_BUS = web.AppKey("show_bus", object)
LIBRARY = web.AppKey("library", Library)
PREVIEWS = web.AppKey("previews", Previews)
RATINGS = web.AppKey("ratings", Ratings)
BATCH = web.AppKey("batch", Batch)
RESCAN_S = 20.0                     # live plug-in discovery: new / changed / removed plug-in modules
DEV_ART_SCREENS: Optional[tuple] = None   # None: the deployment's live screens (smconfig.live_screens()), per request


def dev_art_screens() -> tuple:
    """The screens /dev/art/<screen> serves: DEV_ART_SCREENS when set, else the deployment's live screens."""
    if DEV_ART_SCREENS is not None:
        return tuple(DEV_ART_SCREENS)
    try:
        return tuple(smconfig.live_screens())
    except (OSError, ValueError, smconfig.DeploymentError) as e:
        log.warning("dev art: the deployment's screens are unreadable (%s)", e)
        return ()


FEATURES = ("cue", "auto", "direction", "palette", "inputs", "bindings", "effects", "fx_bus", "fx_auto",
            "plugin_errors", "gpu_guard", "music_direction", "rooms", "mappings", "look_scope", "fx_controls",
            "upnext", "song_ends", "hud")
HTTP_ERROR_CODES = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 413: "too_large"}


def err(status: int, code: str, detail: str = "") -> web.Response:
    return web.json_response({"error": code, "detail": detail}, status=status)


def _guarded(path: str) -> bool:
    """Routes with JSON errors: the API and the dev actions."""
    return path.startswith("/api/") or path in ("/dev/rescan", "/dev/lab/rescan", "/dev/preview", "/dev/rate")


LOCAL_CONTROL = web.AppKey("local_control", bool)
APP_URL = web.AppKey("app_url", str)      # --app-url: where the renderer's console lives in the app (deploy/sm-stream.env)
_LOOPBACK = ("127.0.0.1", "::1")


def _control_path(path: str) -> bool:
    """Control routes (/api/*, /dev*). /healthz, /media/* (the TVs' and previews' video) and /static/* stay open."""
    return path.startswith("/api/") or path == "/dev" or path.startswith("/dev/")


@web.middleware
async def auth_and_errors(request: web.Request, handler):
    path = request.path
    # The console page itself always opens through the app (it needs room's API on its own origin), even from this
    # machine, e.g. http://localhost:8702/dev in a browser on the PC.  The app's pass-through marks its requests.
    app_url = request.app.get(APP_URL, "")
    if app_url and path in ("/dev", "/dev/") and request.method in ("GET", "HEAD") \
            and "X-Forwarded-Prefix" not in request.headers:
        raise web.HTTPFound(app_url + "/dev" + (f"?{request.query_string}" if request.query_string else ""))
    # --local-control: control only from this machine (the Screen Machine app's /renderer/* pass-through on the
    # LAN door :8700); people never address the renderer directly.  No password either way.
    if request.app.get(LOCAL_CONTROL) and _control_path(path) and request.remote not in _LOOPBACK:
        if app_url and request.method in ("GET", "HEAD") and not path.startswith("/api/"):
            raise web.HTTPFound(app_url + path)      # a browser on :8702/dev lands on the app's console (HEAD: curl -I)
        return err(403, "local_only", "open the renderer through the Screen Machine app"
                                      + (f": {app_url}/dev" if app_url else "'s /renderer/dev"))
    # No password (owner, 14 Oct): a test rig in a private house. A bearer token from older clients is ignored.
    try:
        resp = await handler(request)
    except binding.MappingError as e:
        return web.json_response({"error": e.code, "detail": e.detail, "problems": e.problems}, status=400)
    except ParamError as e:
        return err(400, e.code, e.detail)
    except SessionError as e:
        return err(e.status, e.code, e.detail)
    except web.HTTPException as e:
        # aiohttp's own errors (unknown route 404, 405, body over 64 MB 413, a plain GET on a WS route 400)
        # are plain text; LIVE_V1 §0 says API errors are JSON {"error", "detail"}
        if _guarded(path) and e.status >= 400:
            resp = err(e.status, HTTP_ERROR_CODES.get(e.status, "http_error"), e.text or e.reason)
            if "Allow" in e.headers:
                resp.headers["Allow"] = e.headers["Allow"]
            resp.headers["Cache-Control"] = "no-store"
            return resp
        raise
    except Exception as e:  # never leak a traceback to the client; log it
        log.exception("unhandled error in %s %s", request.method, path)
        return err(500, "internal", f"{type(e).__name__}")
    if _guarded(path) or path in ("/dev", "/healthz"):
        resp.headers["Cache-Control"] = "no-store"
    elif path.startswith("/static/"):
        resp.headers.setdefault("Cache-Control", "no-cache")   # dev JS/CSS change often: always revalidate (304)
    return resp


async def read_json(request: web.Request, *, allow_empty: bool = True) -> Any:
    if not request.can_read_body:
        if allow_empty:
            return {}
        raise ParamError("bad_request", "a JSON body is required")
    raw = await request.read()   # over client_max_size: HTTPRequestEntityTooLarge -> 413 (JSON, middleware)
    try:
        # in a worker thread, and without long GIL holds for big base64 PNGs (see bodies.py)
        body = await asyncio.get_running_loop().run_in_executor(None, parse_body, raw)
    except ValueError:
        raise ParamError("bad_json", "the body is not valid JSON") from None
    if body is None and allow_empty:
        return {}
    return body


# -- per-item music mappings (mappings.py, binding.py) ---------------------------------------------------
_MAP_KIND = {"scene": "source", "effect": "effect", "transition": "transition"}


def _map_item(request: web.Request) -> tuple[str, str, type, dict]:
    kind, name = request.match_info["kind"], request.match_info["name"]
    if kind not in _MAP_KIND:
        raise SessionError(404, "unknown_item", f"kind must be one of {sorted(_MAP_KIND)}")
    try:
        cls = request.app[REGISTRY].table(_MAP_KIND[kind])[name]
    except KeyError:
        raise SessionError(404, "unknown_item", f"no {kind} plug-in {name!r}") from None
    return kind, name, cls, cls.param_props()


def _effective(kind: str, layered: tuple) -> dict:
    follow, gen, user = layered
    if not follow:
        return {}
    out = {k: v for k, v in gen.items() if v is not None}
    for k, v in user.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    return out


def _mapping_index(app: web.Application, query: Any) -> dict:
    presets = app[PRESETS]
    maps = presets.maps
    reg = app[REGISTRY]
    kinds = [query["kind"]] if query.get("kind") in _MAP_KIND else list(_MAP_KIND)
    q = (query.get("q") or "").lower()
    items: dict = {}
    for kind in kinds:
        for name, cls in sorted(reg.table(_MAP_KIND[kind]).items()):
            if getattr(cls, "internal", False) or (q and q not in name.lower()):
                continue
            key = f"{kind}/{name}"
            gen, user = maps.records(key)
            if query.get("edited") == "1" and not user:
                continue
            flags = (gen.get("review") or {}).get("flags") or []
            if query.get("flagged") == "1" and not flags:
                continue
            props = cls.param_props()
            eff = _effective(kind, maps.layers(kind, name, None, props))
            modes = {"live": 0, "section": 0, "cue": 0}
            sigs: set = set()
            colour = None
            for b in eff.values():
                if "colour" in b:
                    colour = b.get("mix")
                    continue
                modes[b.get("at", "live")] = modes.get(b.get("at", "live"), 0) + 1
                sigs.update(t["sig"] for t in b.get("in") or ())
            items[key] = {"src": "user" if user else "llm" if (gen.get("review") or {}).get("by") == "llm"
                          else "rule" if gen else "class", "edited": bool(user),
                          "follow": user.get("follow", gen.get("follow", True)) is not False, **modes,
                          "colour": colour, "signals": sorted(sigs), "flags": flags,
                          "confidence": (gen.get("review") or {}).get("confidence")}
    return {"rev": maps.rev, "gen": maps.gen.get("gen") or {}, "signals": signal_catalog(),
            "canon_states": list(mappings_mod.CANON), "errors": maps.errors, "items": items}


async def mappings_index(request: web.Request) -> web.Response:
    request.app[PRESETS].reload_if_changed()
    out = await asyncio.get_running_loop().run_in_executor(None, _mapping_index, request.app, dict(request.query))
    return web.json_response(out)


def _mapping_record(app: web.Application, kind: str, name: str, cls: type, props: dict, preset: Optional[str],
                    extra: Optional[dict] = None) -> dict:
    presets = app[PRESETS]
    maps = presets.maps
    key = f"{kind}/{name}"
    table = {"scene": presets.scenes, "effect": presets.effects, "transition": presets.transitions}[kind]
    kkey = _MAP_KIND[kind]
    plist = [{"name": n, "tags": e.get("tags") or {}, "params": e.get("params") or {}}
             for n, e in sorted(table.items()) if e.get(kkey) == name]
    pick = preset or (plist[0]["name"] if plist else None)
    gen, user = maps.records(key)
    spec_in = {"preset": pick} if pick else {kkey: name}
    if kind == "scene":
        spec = presets.resolve_scene(spec_in)
    elif kind == "effect":
        spec = presets.resolve_effect(spec_in)
    else:
        spec = presets.resolve_transition(spec_in)
    eff = dict(spec.bindings)
    if extra:
        eff.update({k: v for k, v in extra.items() if v is not None})
        for k in [k for k, v in extra.items() if v is None]:
            eff.pop(k, None)
    params = {}
    gen_b = gen.get("bindings") or {}
    for p, prop in props.items():
        params[p] = {"schema": prop, "tier": prop.get("x-tier"), "modes": mappings_mod.modes_for(p, prop, kind),
                     **({"fam": gen_b[p].get("fam")} if isinstance(gen_b.get(p), dict) and gen_b[p].get("fam") else {})}
    prev = mappings_mod.preview(props, eff, spec.params, key)
    return {"key": key, "rev": user.get("rev", 0), "schema_hash": mappings_mod.schema_hash(props),
            "preset": pick, "presets": plist, "params": params,
            "generated": {k: gen.get(k) for k in ("bindings", "presets", "review", "follow", "hero", "schema_hash")
                          if k in gen},
            "user": user or None,
            "effective": {p: {"binding": b, "base": spec.params.get(p), "preview": prev.get(p)} for p, b in eff.items()},
            "problems": maps.problems(kind, name, props),
            "stale": (gen.get("schema_hash") not in (None, mappings_mod.schema_hash(props)))}


async def mapping_get(request: web.Request) -> web.Response:
    request.app[PRESETS].reload_if_changed()
    kind, name, cls, props = _map_item(request)
    return web.json_response(_mapping_record(request.app, kind, name, cls, props, request.query.get("preset")))


async def mapping_put(request: web.Request) -> web.Response:
    kind, name, cls, props = _map_item(request)
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict):
        raise ParamError("bad_request", "body must be a JSON object")
    maps = request.app[PRESETS].maps
    merge = request.method == "PATCH"
    preset = body.get("preset") if merge else None
    drop = [p for p, b in (body.get("bindings") or {}).items() if b == "default"] if merge else []
    if drop:
        body = {**body, "bindings": {p: b for p, b in body["bindings"].items() if b != "default"}}
    rec = maps.validate_record(kind, props, body)
    key = f"{kind}/{name}"
    maps.put_user(key, rec, body.get("base_rev"), merge=merge, preset=preset)
    if drop:
        maps.drop_default(key, preset, drop)
    request.app[EVENTS].emit({"type": "mappings.changed", "key": key, "rev": maps.rev})
    return web.json_response(_mapping_record(request.app, kind, name, cls, props, preset))


async def mapping_delete(request: web.Request) -> web.Response:
    kind, name, cls, props = _map_item(request)
    maps = request.app[PRESETS].maps
    key = f"{kind}/{name}"
    maps.delete_user(key, request.query.get("param"), request.query.get("preset"))
    request.app[EVENTS].emit({"type": "mappings.changed", "key": key, "rev": maps.rev})
    return web.json_response(_mapping_record(request.app, kind, name, cls, props, request.query.get("preset")))


async def mapping_eval(request: web.Request) -> web.Response:
    """{key, preset?, bindings?} -> the record with those bindings tried over the effective ones (writes nothing)."""
    body = await read_json(request, allow_empty=False)
    key = body.get("key") if isinstance(body, dict) else None
    if not isinstance(key, str) or "/" not in key:
        raise ParamError("bad_request", "key must be like scene/<plug-in>")
    kind, name = key.split("/", 1)
    if kind not in _MAP_KIND or name not in request.app[REGISTRY].table(_MAP_KIND[kind]):
        raise SessionError(404, "unknown_item", f"no {key}")
    cls = request.app[REGISTRY].table(_MAP_KIND[kind])[name]
    props = cls.param_props()
    extra = None
    if body.get("bindings") is not None:
        extra = request.app[PRESETS].maps.validate_record(kind, props, {"bindings": body["bindings"]})["bindings"]
    return web.json_response(_mapping_record(request.app, kind, name, cls, props, body.get("preset"), extra))


# -- handlers -------------------------------------------------------------------
async def healthz(request: web.Request) -> web.Response:
    return web.json_response({"ok": True, "version": __version__})


async def dev_page(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC / "dev.html")


def with_owner_sets(cat: dict, ratings: dict) -> dict:
    """The owner's Library tags put scenes in sets (owner, 16 Oct): a scene tagged "piano" in the Library joins its
    presets to ``tags.modes`` beside the presets' own, so it is in every mode whose screens take scene_tags
    ["piano"] (room resolves those against this catalog), and a new tag becomes a set the Room page's mode editor
    offers.  Tags are matched lower-case ("Piano" is the piano set).  The presets themselves are not changed."""
    scenes = cat.get("scenes")
    extra = {k[len("scene/"):]: [str(t).strip().lower() for t in v["tags"]]
             for k, v in ratings.items() if k.startswith("scene/") and v.get("tags")}
    if not isinstance(scenes, dict) or not extra:
        return cat
    out = dict(scenes)
    for name, e in scenes.items():
        add = extra.get(e.get("source")) or extra.get(name)
        if not add:
            continue
        tags = dict(e.get("tags") or {"energy": [0.0, 1.0], "weight": 1.0})
        have = tags.get("modes")
        have = [have] if isinstance(have, str) else list(have or [])
        tags["modes"] = have + [t for t in add if t not in have]
        out[name] = {**e, "tags": tags}
    return {**cat, "scenes": out}


SCENE_TAG_SKIP = {"energy", "weight", "auto", "heavy", "status", "origin", "licence", "license_class"}


def scene_tag_index(presets: dict) -> list[dict]:
    """Every tag word on the scene presets, by facet, with how many presets carry it: the generic vocabulary a
    mode's ``scene_tags`` chooses from (owner, 16 Oct: modes select by tags as config, nothing hard-coded).
    ``modes`` holds the presets' set words plus the owner's Library tags (with_owner_sets)."""
    counts: dict[tuple[str, str], int] = {}
    for p in ((presets.get("scenes") or {}).values()):
        for facet, v in (p.get("tags") or {}).items():
            if facet in SCENE_TAG_SKIP:
                continue
            words = [v] if isinstance(v, str) else v if isinstance(v, list) else []
            for w in {str(x).strip().lower() for x in words if isinstance(x, str) and x.strip()}:
                counts[(facet, w)] = counts.get((facet, w), 0) + 1
    return [{"tag": w, "facet": f, "count": n} for (f, w), n in sorted(counts.items(), key=lambda kv: (kv[0][0], -kv[1], kv[0][1]))]


_catalog_cache: dict = {"key": None, "body": None}
# The music bus hello's want (d4's G4): everything but music.hit (transients land a full lead late, SHOW_ENGINE
# §5.4), plus music.rhythm and room.gesture (the ensemble's moments, docs/ENSEMBLE.md §8.1; gestures.py), which are
# sent only to who names them.
MUSIC_BUS_WANT = ["music", "music.rhythm", "room", "room.why", "room.gesture", "show"]   # room.why: the details panel


async def catalog(request: web.Request) -> web.Response:
    """2.5 MB built from every plug-in's schema (~0.5 s of Python): built on a worker thread and kept until something
    it is made of changes, so the loop (and every session's media sender) never stalls on it."""
    presets, reg, ratings = request.app[PRESETS], request.app[REGISTRY], request.app[RATINGS]
    presets.reload_if_changed()
    with ratings.lock:
        ratings._load()
        r_mtime = ratings.mtime
    slow = request.app[MANAGER].slow_list()
    ip = fx_interplay.shared(presets.dir)
    ip.reload_if_changed()                     # effect_roles.generated.json: each effect's draws
    key = (id(request.app), reg.rev, presets.rev, presets.maps.rev, r_mtime, repr(slow), repr(sorted(ip._mt.items())))
    if _catalog_cache["key"] != key:
        body = await asyncio.get_running_loop().run_in_executor(None, _catalog_body, request.app, slow)
        _catalog_cache.update(key=key, body=body)
    resp = web.Response(body=_catalog_cache["body"], content_type="application/json")
    resp.enable_compression()
    return resp


def _catalog_body(app: web.Application, slow: list) -> bytes:
    """Worker thread: the catalog's JSON (the tables it reads are swapped whole on reload, never edited in place)."""
    presets = app[PRESETS]
    out = app[REGISTRY].catalog()
    out["profiles"] = {name: p.describe() for name, p in PROFILES.items()}
    out["presets"] = with_owner_sets(presets.catalog(), app[RATINGS].all())
    # what each effect draws from the sound ("notes": the piano's MIDI, "fft" / "scope": the room's music), as the FX
    # director reads it (fx_interplay.py): the Room page's "Plays to" filter (owner, 29 Oct)
    ip = fx_interplay.shared(presets.dir)
    for e in out["effects"]:
        d = ip.draws(e.get("name"))
        if d:
            e["draws"] = list(d)
    out["scene_tags"] = scene_tag_index(out["presets"])
    # additive (LIVE_V1 1.1): feature discovery, vocabulary, palettes, bindable signals, tag problems
    out["api"] = {"contract": "LIVE_V1", "rev": "1.1", "features": list(FEATURES)}
    out["vocab"] = {**presets.vocab.words, "music": list(MUSIC_WORD_MODES)}     # + the music-words control
    out["vocab_labels"] = {"music": dict(MUSIC_WORD_LABELS)}
    out["palettes"] = palettes.catalog()
    out["signals"] = signal_catalog()
    out["errors"] = presets.catalog_errors()
    # effects layer (EFFECTS_LAYER_DESIGN D.5) and live plug-in discovery
    out["stages"] = list(STAGES)
    reg = app[REGISTRY]
    out["errors"] += [f"plug-in {b['module']} broken: {b['error']}" for b in out["broken"]]
    out["plugins"] = {"rev": reg.rev, "rescanned_at": reg.rescanned_at, "rescan_s": RESCAN_S,
                      "counts": {"sources": len(out["sources"]), "transitions": len(out["transitions"]),
                                 "effects": len(out["effects"]), "broken": len(out["broken"])}}
    # GPU frame-time guard: plug-ins tripped at runtime (process-wide) and calibration entries that are not ok;
    # the directors never pick these on their own
    out["slow"] = slow
    return json.dumps(out).encode()


# -- dev library: every plug-in with thumbnails, live rescans --------------------------------------------------
async def dev_library(request: web.Request) -> web.Response:
    request.app[PRESETS].reload_if_changed()
    data = await asyncio.get_running_loop().run_in_executor(None, request.app[LIBRARY].index)
    resp = web.json_response(data, headers={"Cache-Control": "no-store"})
    resp.enable_compression()        # ~1000 items: gzip keeps the 20 s refresh light
    return resp


async def dev_thumb(request: web.Request) -> web.Response:
    name = request.match_info["name"]
    data = await asyncio.get_running_loop().run_in_executor(None, request.app[LIBRARY].thumb, name)
    if data is None:
        raise web.HTTPNotFound()
    return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "max-age=60"})


async def dev_preview(request: web.Request) -> web.StreamResponse:
    path = Library.preview_path(request.match_info["name"])
    if path is None:
        raise web.HTTPNotFound()
    return web.FileResponse(path, headers={"Cache-Control": "max-age=60"})


# -- dev live preview: a Library card click plays the item live in one reusable 720p session per tab (preview.py)
async def dev_live_preview(request: web.Request) -> web.Response:
    body = await read_json(request, allow_empty=False)
    pv = request.app[PREVIEWS]
    try:
        if isinstance(body, dict) and body.get("keepalive"):
            return web.json_response(pv.keepalive(body))
        request.app[PRESETS].reload_if_changed()
        return web.json_response(await pv.show(body, request.host))
    except PreviewError as e:
        return err(e.status, e.code, e.detail)


async def dev_live_preview_stop(request: web.Request) -> web.Response:
    return web.json_response(await request.app[PREVIEWS].stop(request.query.get("client", "")))


# -- dev ratings: the owner's stars / reject / tags per Library item (ratings.py, config/live/ratings.json)
async def dev_ratings(request: web.Request) -> web.Response:
    return web.json_response({"ratings": request.app[RATINGS].all()}, headers={"Cache-Control": "no-store"})


async def dev_late(request: web.Request) -> web.Response:
    """Scenes measured running late on each GPU (late.py): their scores now (the director's weight is
    0.5 ** (score / 3), at least 0.05)."""
    lt = getattr(request.app[MANAGER], "late", None)
    return web.json_response({"scenes": lt.snapshot() if lt is not None else {}})


async def dev_taste(request: web.Request) -> web.Response:
    """The room's taste (taste.py): each plug-in's scores and multipliers, the signal counts, the last signals."""
    t = request.app[MANAGER].taste
    return web.json_response(t.view() if t is not None else {"plugins": {}}, headers={"Cache-Control": "no-store"})


async def dev_rate(request: web.Request) -> web.Response:
    body = await read_json(request, allow_empty=False)
    return web.json_response(await asyncio.get_running_loop().run_in_executor(None, request.app[RATINGS].set, body))


async def rescan_now(app: web.Application, reason: str) -> dict:
    """Rescan the plug-in packages (worker thread; a no-op when nothing in their directories moved, a manual one
    always looks), re-read the plug-in presets files after a full pass, tell the consoles if anything moved."""
    reg, presets = app[REGISTRY], app[PRESETS]
    rev0, prev0, scans0 = reg.rev, presets.rev, reg.scans
    loop = asyncio.get_running_loop()
    res = await loop.run_in_executor(None, lambda: reg.rescan(force=reason == "manual"))
    if reg.scans != scans0:      # else no presets.yaml moved either (same directories); presets_watch does the rest
        await loop.run_in_executor(None, lambda: presets.reload_if_changed(plugin_files=True, wait=True))
    if reg.rev != rev0 or presets.rev != prev0:
        app[EVENTS].emit({"type": "catalog.changed", "reason": reason, "rev": reg.rev,
                          "added": res["added"], "reloaded": res["reloaded"], "removed": res["removed"],
                          "broken": res["broken"]})
    return res


async def dev_rescan(request: web.Request) -> web.Response:
    return web.json_response(await rescan_now(request.app, "manual"))


async def dev_plugin_status(request: web.Request) -> web.Response:
    reg = request.app[REGISTRY]
    errs = request.app[MANAGER].plugin_errors
    plugins = []
    for mod, info in sorted(reg.modules.items()):
        for kind, name in info.get("names", []):
            rt = errs.get((kind, name)) or {}
            plugins.append({"kind": kind, "name": name, "module": mod, "load": "stale" if mod in reg.broken else "ok",
                            "error": (reg.broken.get(mod) or {}).get("error"),
                            "runtime_errors": {"count": rt.get("count", 0), "last_detail": rt.get("last_detail")}})
    for mod, b in sorted(reg.broken.items()):
        if mod not in reg.modules:
            plugins.append({"kind": b["kind"], "name": b["name"], "module": mod, "load": "error", "error": b["error"]})
    return web.json_response({"rev": reg.rev, "rescanned_at": _iso_ts(reg.rescanned_at), "rescan_s": RESCAN_S,
                              "last_scan": reg.last_scan, "plugins": plugins,
                              "preset_problems": request.app[PRESETS].catalog_errors()})


def _iso_ts(ts: Optional[float]) -> Optional[str]:
    if ts is None:
        return None
    import datetime as _dt

    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


async def plugins_watch(app: web.Application) -> None:
    while True:
        await asyncio.sleep(RESCAN_S)
        try:
            await rescan_now(app, "rescan")
        except Exception:
            log.exception("plug-in rescan failed")


async def create_session(request: web.Request) -> web.Response:
    mgr = request.app[MANAGER]
    request.app[PRESETS].reload_if_changed()
    body = await read_json(request, allow_empty=False)
    s, created = await mgr.create(body, request.host)
    return web.json_response({"session": s.id, "state": s.state, "attach": s.attach}, status=201)


async def list_sessions(request: web.Request) -> web.Response:
    mgr = request.app[MANAGER]
    return web.json_response({"sessions": [s.summary() for s in mgr.sessions.values()]})


def _session(request: web.Request):
    s = request.app[MANAGER].get(request.match_info["sid"])
    s.renew()
    return s


async def get_session(request: web.Request) -> web.Response:
    s = _session(request)
    return web.json_response({**s.summary(), "attach": s.attach})   # so a console can watch room's session


async def patch_session(request: web.Request) -> web.Response:
    s = _session(request)
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict):
        raise ParamError("bad_request", "body must be a JSON object")
    request.app[PRESETS].reload_if_changed()
    await s.patch(body)
    return web.json_response(s.summary())


async def go(request: web.Request) -> web.Response:
    s = _session(request)
    res = await s.go()
    return web.json_response({"session": s.id, "state": s.state, **res})


async def exit_(request: web.Request) -> web.Response:
    s = _session(request)
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict):
        raise ParamError("bad_request", "body must be a JSON object")
    request.app[PRESETS].reload_if_changed()
    res = await s.exit(body)
    return web.json_response({"session": s.id, "state": s.state, **res}, status=202)


async def cue(request: web.Request) -> web.Response:
    s = _session(request)
    body = await read_json(request, allow_empty=False)
    request.app[PRESETS].reload_if_changed()
    return web.json_response(await s.cue(body), status=202)


async def session_inputs(request: web.Request) -> web.Response:
    return web.json_response(_session(request).inputs())


async def get_fx(request: web.Request) -> web.Response:
    return web.json_response(_session(request).fx.get())


async def put_fx(request: web.Request) -> web.Response:
    s = _session(request)
    body = await read_json(request, allow_empty=False)
    request.app[PRESETS].reload_if_changed()
    return web.json_response(await s.fx.put(body))


async def dev_art(request: web.Request) -> web.Response:
    """Dev only: the screen's current artwork, letterboxed to ?w=&h= (default 1280x720) as PNG."""
    screen = request.match_info["screen"]
    if screen not in dev_art_screens():
        raise web.HTTPNotFound()
    try:
        w = min(3840, max(16, int(request.query.get("w", "1280"))))
        h = min(2160, max(16, int(request.query.get("h", "720"))))
    except ValueError:
        raise web.HTTPBadRequest() from None
    art_dir = request.app[ART_DIR]
    path = art_dir / f"{screen}.jpg" if art_dir is not None else None
    if path is None or not path.is_file():
        raise web.HTTPNotFound()

    def render() -> bytes:
        from PIL import Image, ImageOps

        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            s = min(w / img.width, h / img.height)
            nw, nh = max(1, round(img.width * s)), max(1, round(img.height * s))
            canvas = Image.new("RGB", (w, h), (0, 0, 0))
            canvas.paste(img.resize((nw, nh), Image.Resampling.LANCZOS), ((w - nw) // 2, (h - nh) // 2))
        buf = io.BytesIO()
        canvas.save(buf, "PNG", compress_level=1)
        return buf.getvalue()

    data = await asyncio.get_running_loop().run_in_executor(None, render)
    return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "no-store"})


async def sound_test(request: web.Request) -> web.Response:
    """POST /api/sound/test {"on": bool, "piece"?: an id from GET, "phrase"?: "medley", "path"?: a .mid file}: a test piano feeding every session's sound view
    (sound.py) until the real MIDI is in.  409 while sound_view.py is not installed."""
    from . import sound as sound_mod
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict) or not isinstance(body.get("on"), bool):
        raise ParamError("bad_request", 'body must be {"on": true|false, "path"?: "file.mid"}')
    if not sound_mod.available():
        return err(409, "no_sound_view", "stream_service/sound_view.py is not installed yet")
    path, phrase, piece = body.get("path"), body.get("phrase"), body.get("piece")
    if any(v is not None and not isinstance(v, str) for v in (path, phrase, piece)):
        raise ParamError("bad_request", "path, phrase and piece must be strings (piece: an id from GET "
                                        "/api/sound/test; phrase: sweep, scale, arpeggios, chords, repeats, "
                                        "sostenuto, medley)")
    try:
        return web.json_response(request.app[MANAGER].test_piano(body["on"], path, phrase, piece))
    except ValueError as e:
        raise ParamError("bad_request", str(e))


async def sound_test_status(request: web.Request) -> web.Response:
    """GET /api/sound/test: {available, running, piece, playing_s, pieces: [{id, label, kind}]} (the Room page's
    Test music card; .mid files dropped in config/live/test-piano/ appear as pieces)."""
    from . import sound as sound_mod
    if not sound_mod.available():
        return web.json_response({"available": False, "running": False, "piece": None, "pieces": []})
    return web.json_response(request.app[MANAGER].test_piano_status())


async def fx_next(request: web.Request) -> web.Response:
    """POST /api/sessions/{sid}/fx/next: change the effect now (swap the oldest auto effect, or add one)."""
    s = _session(request)
    body = await read_json(request) if request.can_read_body else None
    return web.json_response(await s.fx_next(body))


async def good(request: web.Request) -> web.Response:
    """POST /api/sessions/{sid}/good: "This is good" (taste.py): what is on screen now comes up more often; or
    {"scene", "effects"}: what the person was looking at; {"undo": true}: taken back."""
    body = await read_json(request) if request.can_read_body else None
    return web.json_response(_session(request).good(body if isinstance(body, dict) else None))


async def fx_clear(request: web.Request) -> web.Response:
    """POST /api/sessions/{sid}/fx/clear: take effects off the room's screens (all, or {"effect": preset | slot})."""
    s = _session(request)
    body = await read_json(request) if request.can_read_body else None
    return web.json_response(await s.fx_clear(body))


async def hud_get(request: web.Request) -> web.Response:
    """GET /api/sessions/{sid}/hud: the details panel's lines, on or off (docs/LIVE_DIAGNOSTICS.md)."""
    return web.json_response(_session(request).hud_view())


async def upnext_get(request: web.Request) -> web.Response:
    """GET /api/sessions/{sid}/upnext: the director's forward plan (upnext.py); a follower shows its leader's."""
    return web.json_response(_session(request).upnext_view())


async def upnext_post(request: web.Request) -> web.Response:
    """POST /api/sessions/{sid}/upnext: edit the plan ({op: add|set|remove|move|keep|reroll|play, ...})."""
    s = _session(request)
    body = await read_json(request, allow_empty=False)
    request.app[PRESETS].reload_if_changed()
    return web.json_response(await s.upnext_op(body))


async def renew(request: web.Request) -> web.Response:
    s = _session(request)
    return web.json_response({"session": s.id, "state": s.state,
                              "expires_in_s": s.summary()["expires_in_s"]})


async def delete_session(request: web.Request) -> web.Response:
    mgr = request.app[MANAGER]
    await mgr.delete(request.match_info["sid"])
    return web.Response(status=204)


async def session_frames(request: web.Request) -> web.Response:
    """Debug (additive): per-frame timing records, for the performance tools."""
    s = _session(request)
    try:
        since = int(request.query.get("since", "-1"))
    except ValueError:
        raise ParamError("bad_request", "since must be an integer") from None
    # off the loop: a worker that is making another session answers late, and every screen's pictures go through the loop (28 Dec: 0.4 s halts
    # in the very openings that were being measured)
    frames = await asyncio.get_running_loop().run_in_executor(None, s.engine.frame_records, since)
    return web.json_response({"session": s.id, "fps": s.profile.fps, "frames": frames})


async def state(request: web.Request) -> web.Response:
    mgr = request.app[MANAGER]
    gpus = await asyncio.get_running_loop().run_in_executor(None, mgr.gpu_state)
    pool = getattr(mgr, "workers", None)
    return web.json_response({"sessions": [s.summary() for s in mgr.active()], "gpus": gpus,
                              "workers": pool.describe() if pool is not None else None})


async def throttle_get(request: web.Request) -> web.Response:
    """GET /api/throttle: the Room page's Throttle GPU switch (throttle.py) and what it turns down."""
    mgr = request.app[MANAGER]
    view = await asyncio.get_running_loop().run_in_executor(None, mgr.throttle_view)
    return web.json_response(view, headers={"Cache-Control": "no-store"})


async def throttle_put(request: web.Request) -> web.Response:
    """PUT /api/throttle {"on": bool}: flip it.  It changes the directors' next picks; what is on screen stays."""
    mgr = request.app[MANAGER]
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict) or not isinstance(body.get("on"), bool) or set(body) - {"on"}:
        raise ParamError("bad_request", "body must be {\"on\": true or false}")
    if mgr.throttle is None:
        raise SessionError(503, "no_throttle", "the Throttle GPU switch is not set up in this process")
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, mgr.throttle.set, body["on"])
    return web.json_response(await loop.run_in_executor(None, mgr.throttle_view), headers={"Cache-Control": "no-store"})


def _batch(request: web.Request) -> Batch:
    batch = request.app[BATCH]
    if not batch.gpus:
        raise SessionError(503, "no_batch_gpu", "this deployment lists no GPU for batch work (--batch-gpus)")
    return batch


async def batch_submit(request: web.Request) -> web.Response:
    """POST /api/batch {kind, args}: queue a batch GPU job (batch.py).  It runs when its GPU has no session."""
    batch = _batch(request)
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict) or not isinstance(body.get("args", {}), dict):
        raise ParamError("bad_request", "body must be {\"kind\": name, \"args\": {...}}")
    if not known_kind(body.get("kind")):
        raise ParamError("unknown_kind", f"no batch job called {body.get('kind')!r}")
    job = batch.submit(body["kind"], body.get("args", {}))
    batch.tick()                                   # a free GPU takes it now, not at the next tick
    return web.json_response(job.describe(), status=202)


async def batch_list(request: web.Request) -> web.Response:
    return web.json_response(request.app[BATCH].describe(), headers={"Cache-Control": "no-store"})


async def batch_get(request: web.Request) -> web.Response:
    job = request.app[BATCH].jobs.get(request.match_info["jid"])
    if job is None:
        raise SessionError(404, "not_found", "no such batch job (finished long ago, or from before a restart)")
    return web.json_response(job.describe(), headers={"Cache-Control": "no-store"})


async def batch_cancel(request: web.Request) -> web.Response:
    job = request.app[BATCH].cancel(request.match_info["jid"])
    if job is None:
        raise SessionError(404, "not_found", "no such batch job")
    return web.json_response(job.describe())


async def workers_warm(request: web.Request) -> web.Response:
    """POST /api/workers/warm {screen, gpu?}: spawn a render worker ahead of that screen's next session (plan change 3,
    additive: room may send it at the start of an entry).  A screen on inproc: nothing to do.
    With ``scene`` (and the session's profile, width, height): that scene begins to load too, and the answer says how far it
    is (SessionManager.load_ahead)."""
    mgr = request.app[MANAGER]
    body = await read_json(request, allow_empty=False)
    if not isinstance(body, dict) or not isinstance(body.get("screen"), str):
        raise ParamError("bad_request", "body must be {\"screen\": id, \"gpu\"?: index}")
    gpu = body.get("gpu")
    if gpu is not None and (isinstance(gpu, bool) or not isinstance(gpu, int) or gpu < 0):
        raise ParamError("bad_request", "gpu must be a GPU index")
    pool = getattr(mgr, "workers", None)
    if pool is None:
        return web.json_response({"screen": body["screen"], "workers": "inproc", "spawned": False,
                                  "why": "no render workers in this process"})
    if mgr.no_gpu():
        return web.json_response({"screen": body["screen"], "spawned": False, "why": "no CUDA GPU on this machine"})
    if "scene" in body:
        return web.json_response(await mgr.load_ahead(body, gpu))
    return web.json_response(pool.hint(body["screen"], gpu))


async def diag(request: web.Request) -> web.Response:
    """Dev diagnostics (additive): host load, GPU / NVENC use, per-session timing over the last 2 s, a verdict."""
    from . import diag as dg

    mgr = request.app[MANAGER]
    loop = asyncio.get_running_loop()
    gpu_list = await loop.run_in_executor(None, dg.gpus, mgr.gpu_names())
    now = time.monotonic()
    out = []
    for s in mgr.active():
        win = s.engine.window_stats(2.0) if hasattr(s.engine, "window_stats") else None
        guard = s.engine.guard_stats() if hasattr(s.engine, "guard_stats") else None
        out.append({"session": s.id, "screen": s.screen, "state": s.state, "gpu": s.gpu, "profile": s.profile.name,
                    "fps": s.profile.fps, "scene": s.current_name, "window": win, "client": dg.client_stats(s, now),
                    "slow_trips": s.slow_trips, "gpu_guard": guard})
    want = request.query.get("session")          # the console's session first: its verdict wins
    out.sort(key=lambda x: x["session"] != want)
    h = dg.host()
    return web.json_response({"host": h, "gpus": gpu_list, "sessions": out, "verdict": dg.verdict(h, gpu_list, out),
                              "plugin_errors": mgr.plugin_error_list(),
                              "slow": {"trips": mgr.slow_trips, "plugins": mgr.slow_runtime_list()},
                              "loop": lw.stats() if (lw := getattr(mgr, "loopwatch", None)) is not None else None,
                              "scope_feed": mgr.scope_feed.stats() if getattr(mgr, "scope_feed", None) else None})


async def events_ws(request: web.Request) -> web.StreamResponse:
    mgr = request.app[MANAGER]
    return await request.app[EVENTS].serve(request, mgr.snapshot_events)


async def media_ws(request: web.Request) -> web.StreamResponse:
    mgr = request.app[MANAGER]
    s = mgr.sessions.get(request.match_info["sid"])
    k = request.query.get("k")
    if s is None or k is None or not hmac.compare_digest(k.encode(), s.key.encode()):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.close(code=4403 if s is not None else 4404, message=b"forbidden")
        return ws
    return await s.media.serve(request)


async def presets_watch(app: web.Application) -> None:
    presets = app[PRESETS]
    while True:
        await asyncio.sleep(1.0)
        try:
            presets.reload_if_changed()
        except Exception:
            log.exception("preset reload failed")


# -- app ------------------------------------------------------------------------
def make_app(*, config_dir: pathlib.Path, public_base: Optional[str] = None,
             max_sessions: int = 4, registry: Optional[Registry] = None, show_bus: Optional[str] = None,
             music_bus: Sequence[str] = (), show_bus_token_file: Optional[str] = None, latency_file: Optional[pathlib.Path] = None,
             art_dir: Optional[pathlib.Path] = None, local_control: bool = False,
             app_url: str = "", warm: bool = False, workers: bool = False,
             switches_file: Optional[pathlib.Path] = None, batch_gpus: Sequence[int] = ()) -> web.Application:
    from .plugins import default_registry

    registry = registry or default_registry()
    presets = Presets(config_dir, registry)
    events = EventHub()
    inputs = ShowInputs(show_bus) if show_bus else None
    mgr = SessionManager(registry=registry, presets=presets, events=events, max_sessions=max_sessions,
                         public_base=public_base, inputs=inputs, latency_file=latency_file,
                         switches_file=switches_file)
    from .scope_feed import ScopeFeed

    mgr.scope_feed = ScopeFeed.from_music_bus(music_bus)   # the fast scope / fft feed (None: no music bus)
    from . import workers as _workers

    _workers.MUSIC_BUS_URL = next(iter(music_bus), None)   # proc workers' live-score room process subscribes to it
    if mgr.scope_feed is not None:
        mgr.scope_feed.wanted = mgr.wants_scope            # connected only while something on screen listens
    pool = None
    if workers:                                            # plan change 3: screens on "proc" render in worker processes
        from .workers import WorkerPool

        pool = mgr.workers = WorkerPool(mgr, config_dir=config_dir, show_bus=show_bus)
        if inputs is not None:
            inputs.taps.append(pool.on_show)               # the control's one subscription, forwarded to the workers
        if mgr.scope_feed is not None:
            mgr.scope_feed.taps.append(pool.on_scope)
    app = web.Application(middlewares=[auth_and_errors], client_max_size=MAX_BODY)
    app[REGISTRY] = registry
    app[PRESETS] = presets
    app[EVENTS] = events
    app[MANAGER] = mgr
    app[ART_DIR] = pathlib.Path(art_dir) if art_dir else None
    app[SHOW_BUS] = inputs
    app[LIBRARY] = mgr.library = Library(registry, presets, mgr)
    app[PREVIEWS] = Previews(mgr, presets)

    def batch_live(gpu: int) -> dict:
        """The sessions on this GPU (a TV, a preview in the console): their frames so far and how many started late."""
        out = {}
        for s in mgr.sessions.values():
            if s.gpu == gpu and s.state not in ("ended", "failed"):
                e = s.engine.summary()
                out[s.id] = (int(e["frames"] or 0), int(e["late_frames"] or 0))
        return out

    def batch_free_mb(gpu: int) -> Optional[int]:
        from .diag import _nvml_mod
        nv = _nvml_mod()
        return nv.nvmlDeviceGetMemoryInfo(nv.nvmlDeviceGetHandleByIndex(gpu)).free >> 20 if nv else None

    app[BATCH] = Batch(batch_gpus, batch_live, free_mb=batch_free_mb)
    from .switches import deployment_override
    app[RATINGS] = mgr.ratings = Ratings(pathlib.Path(config_dir) / "ratings.json",       # + this machine's overrides
                                         deployment_override(config_dir, "ratings.json"))
    from . import taste as _taste

    mgr.taste = _taste.default_store()                     # the room's Next / by-hand / Keep (state dir, not git)
    from . import late as _late

    mgr.late = _late.default_store()                       # scenes measured running late, per GPU (state dir)
    from . import throttle as _throttle

    mgr.throttle = _throttle.default_store(config_dir)     # the Room page's Throttle GPU switch (state dir)
    app[LOCAL_CONTROL] = local_control
    app[APP_URL] = app_url.rstrip("/")
    r = app.router
    r.add_get("/healthz", healthz)
    r.add_get("/dev", dev_page)
    r.add_get("/dev/art/{screen}.png", dev_art)
    r.add_get("/dev/library", dev_library)
    r.add_get("/dev/thumb/{name}.png", dev_thumb)
    r.add_get("/dev/preview/{name}.mp4", dev_preview)
    r.add_post("/dev/preview", dev_live_preview)
    r.add_delete("/dev/preview", dev_live_preview_stop)
    r.add_get("/dev/ratings", dev_ratings)
    r.add_get("/dev/taste", dev_taste)
    r.add_get("/dev/late", dev_late)
    r.add_post("/dev/rate", dev_rate)
    r.add_get("/dev/plugins", dev_plugin_status)
    r.add_post("/dev/rescan", dev_rescan)
    r.add_get("/dev/lab/status", dev_plugin_status)      # the console's Plug-ins section (static/console/hood/plugins.js)
    r.add_post("/dev/lab/rescan", dev_rescan)
    r.add_get("/api/catalog", catalog)
    r.add_get("/api/mappings", mappings_index)
    r.add_post("/api/mappings/eval", mapping_eval)
    r.add_get("/api/mappings/{kind}/{name}", mapping_get)
    r.add_put("/api/mappings/{kind}/{name}", mapping_put)
    r.add_patch("/api/mappings/{kind}/{name}", mapping_put)
    r.add_delete("/api/mappings/{kind}/{name}", mapping_delete)
    r.add_post("/api/sessions", create_session)
    r.add_post("/api/sound/test", sound_test)
    r.add_get("/api/sound/test", sound_test_status)
    r.add_get("/api/sessions", list_sessions)
    r.add_get("/api/sessions/{sid}", get_session)
    r.add_patch("/api/sessions/{sid}", patch_session)
    r.add_delete("/api/sessions/{sid}", delete_session)
    r.add_post("/api/sessions/{sid}/go", go)
    r.add_post("/api/sessions/{sid}/exit", exit_)
    r.add_post("/api/sessions/{sid}/renew", renew)
    r.add_post("/api/sessions/{sid}/cue", cue)
    r.add_get("/api/sessions/{sid}/inputs", session_inputs)
    r.add_get("/api/sessions/{sid}/fx", get_fx)
    r.add_put("/api/sessions/{sid}/fx", put_fx)
    r.add_post("/api/sessions/{sid}/fx/next", fx_next)
    r.add_post("/api/sessions/{sid}/fx/clear", fx_clear)
    r.add_post("/api/sessions/{sid}/good", good)
    r.add_get("/api/sessions/{sid}/upnext", upnext_get)
    r.add_get("/api/sessions/{sid}/hud", hud_get)
    r.add_post("/api/sessions/{sid}/upnext", upnext_post)
    r.add_get("/api/sessions/{sid}/frames", session_frames)
    r.add_get("/api/state", state)
    r.add_get("/api/throttle", throttle_get)
    r.add_put("/api/throttle", throttle_put)
    r.add_post("/api/workers/warm", workers_warm)
    r.add_post("/api/batch", batch_submit)
    r.add_get("/api/batch", batch_list)
    r.add_get("/api/batch/{jid}", batch_get)
    r.add_delete("/api/batch/{jid}", batch_cancel)
    r.add_get("/api/diag", diag)
    r.add_get("/api/events", events_ws)
    r.add_get("/media/{sid}", media_ws)
    r.add_static("/static/", STATIC, show_index=False)

    async def on_startup(app: web.Application) -> None:
        mgr.loop = asyncio.get_running_loop()
        from .loopwatch import LoopWatch

        mgr.loopwatch = LoopWatch(mgr.loop).start()   # logs where the loop was when held (it relays the TVs' media)
        app[TASKS] = [asyncio.create_task(mgr.reaper()), asyncio.create_task(presets_watch(app)),
                      asyncio.create_task(mgr.ticker()), asyncio.create_task(plugins_watch(app))]
        from .library import vetting

        mgr.loop.run_in_executor(None, vetting)    # the vetted pool's sheet / cost scan, off the loop
        if warm:                                   # --warm: the first live session on a GPU starts fast
            app[TASKS].append(asyncio.create_task(mgr.warm_all()))
        if inputs is not None:
            from . import showbus

            # room's bus: its music.* only (its show.state carries fixtures, no global.music: nothing for the views)
            app[TASKS].append(asyncio.create_task(showbus.run(
                show_bus, inputs, show_bus_token_file,
                sound_sink=lambda m: None if m.get("type") == "show.state" else mgr.broadcast_sound(m))))
        for url in music_bus:                      # --music-bus: sound only (show_service), never the fixtures
            from . import showbus

            app[TASKS].append(asyncio.create_task(showbus.run(url, None, sound_sink=mgr.broadcast_sound,
                                                               name="music bus", room_sink=mgr.on_room_message,
                                                               want=MUSIC_BUS_WANT)))
        if getattr(mgr, "scope_feed", None) is not None:   # show_service's /v1/levels?wave=1024 (scope_feed.py)
            app[TASKS].append(asyncio.create_task(mgr.scope_feed.run()))
        if pool is not None:
            app[TASKS].append(asyncio.create_task(pool.run()))
        app[TASKS].append(asyncio.create_task(app[BATCH].run()))

    async def on_shutdown(app: web.Application) -> None:
        for task in app[TASKS]:
            task.cancel()
        if getattr(mgr, "loopwatch", None) is not None:
            mgr.loopwatch.stop()
        await app[PREVIEWS].close()
        await app[BATCH].close()
        await mgr.shutdown()      # session.ended events go out first ...
        if pool is not None:
            await pool.close()    # (the workers' sessions ended: each exits, else is killed)
        await asyncio.sleep(0)
        events.close()            # ... then the events sockets close (else shutdown waits shutdown_timeout)

    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)
    return app

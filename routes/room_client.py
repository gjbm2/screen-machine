"""room_service and show_service from the Flask side: the scheduler's room actions (set_mode, set_auto, room_state),
the Alexa room intents and the room events bridge (routes/room_events_bridge.py) all go through here.

room_service runs as its own service (scripts/ctl room, 29 Nov; or inside this process, room_in_app.py), so this talks to its LAN door
over HTTP (smconfig.url("room"), 127.0.0.1:8700 on finsbury; ROOM_SERVICE_URL overrides) like any other client: the
room keeps its own rules (a mode request can be refused, Auto's minimum stay, holds), nothing here writes room state directly. Every call is bounded and never raises:
it returns (ok, detail) so a schedule or a voice reply can say what happened.

Rooms with their own modes (rooms.json "own_modes": true) are room_service's mode zones (status "zones"): set_mode,
modes and voice_modes take an optional room, and zones() / zone_of_screen() / resolve_voice_mode() say where a request
goes. With no zones (every deployment until a room opts in) no call sends a room, so every request is as before.

With the deployment's "room" capability off (smconfig.enabled("room") false) nothing here touches the network: reads
return their usual "room is down" shape (None / {}) and writes return (False, ROOM_OFF), logged.
"""
from __future__ import annotations

import os
from typing import Any, Optional, Union
from urllib.parse import quote

import requests

import smconfig
from utils.logger import warning

ROOM_URL = (os.environ.get("ROOM_SERVICE_URL") or smconfig.url("room")).rstrip("/")
TIMEOUT_S = 5.0
ROOM_OFF = "room is off in this deployment"


def room_on() -> bool:
    """The deployment runs room_service (the "room" capability); off: every call here is refused without a request."""
    return smconfig.enabled("room")


def _refused(method: str, path: str) -> None:
    warning(f"[room_client] {method} {path} refused: {ROOM_OFF}")


def _get(path: str, timeout: float = TIMEOUT_S) -> Optional[Any]:
    if not room_on():
        _refused("GET", path)
        return None
    try:
        r = requests.get(f"{ROOM_URL}{path}", timeout=timeout)
        return r.json() if r.ok else None
    except (requests.RequestException, ValueError):
        return None


def _send(method: str, path: str, body: dict, timeout: float = TIMEOUT_S) -> tuple[bool, str]:
    if not room_on():
        _refused(method, path)
        return False, ROOM_OFF
    try:
        r = requests.request(method, f"{ROOM_URL}{path}", json=body, timeout=timeout)
    except requests.RequestException as e:
        return False, f"room unreachable ({type(e).__name__})"
    if r.ok:
        return True, "ok"
    try:
        d = r.json()
        why = d.get("detail") or d.get("error") or r.text
    except ValueError:
        why = r.text
    return False, f"{r.status_code}: {str(why)[:200]}"


def status() -> Optional[dict]:
    """room_service's full status (mode, screens, subsystems), or None."""
    return _get("/api/v1/status")


def modes(room: Optional[str] = None) -> dict[str, str]:
    """{mode key: label} from room_service (modes.json, hot-reloaded); {} if the room is down. ``room``: a mode
    zone's modes (an own_modes room, room/modes.<room>.json); None, or a room without its own modes, the site's."""
    return {k: v["label"] for k, v in _modes_full(room).items()}


def _modes_full(room: Optional[str] = None) -> dict[str, dict]:
    """{mode key: {label, voice}} from room_service; voice is the mode's short name for Alexa ("" = none).
    ``room``: as modes(); ?room= is sent only when it is set."""
    d = _get("/api/v1/modes" + (f"?room={quote(room, safe='')}" if room else "")) or {}
    ms = d.get("modes") if isinstance(d, dict) else None
    if not isinstance(ms, dict):
        return {}
    return {k: {"label": v.get("label") or k, "voice": str(v.get("voice") or "").strip()} for k, v in ms.items()}


def voice_modes(room: Optional[str] = None) -> dict[str, str]:
    """{voice name: mode key} for the modes that have one (owner 18 Oct: only these are reachable by voice).
    ``room``: a mode zone's (as modes()); None: the site's."""
    full = _zone_modes_cached(room) if room else _modes_cached()
    return {v["voice"].lower(): k for k, v in full.items() if v["voice"]}


def resolve_mode(name: str, known: Optional[dict[str, str]] = None, room: Optional[str] = None) -> Optional[str]:
    """A mode key from its key or its Room page label, case- and space-insensitive ("Normal" -> "gallery",
    "live test" -> "live-test"); None if nothing matches. ``room``: a mode zone's modes (as modes()); None: the site's."""
    known = modes(room) if known is None else known
    want = " ".join(str(name or "").lower().replace("-", " ").replace("_", " ").split())
    if not want:
        return None
    for k, label in known.items():
        if want == " ".join(k.lower().replace("-", " ").replace("_", " ").split()):
            return k
    for k, label in known.items():
        lab = " ".join(str(label).lower().replace("-", " ").split())
        if want == lab or want == lab.split(" (")[0]:
            return k
    if want.endswith(" mode"):
        want = want[:-5].strip()
    return voice_modes(room).get(want)                    # its voice name ("normal", "lights only")


def set_mode(name: str, source: str, reason: Optional[str] = None,
             room: Optional[str] = None) -> tuple[bool, str]:
    """Ask room_service for a mode (PUT /api/v1/mode); the room may refuse (its rules decide). ``room``: a mode zone
    (an own_modes room) switches alone, its name resolved in its own modes; None: the site, and the body has no
    "room" key (as before zones existed)."""
    if not room_on():
        _refused("PUT", "/api/v1/mode")
        return False, ROOM_OFF
    key = resolve_mode(name, room=room)
    if key is None:
        return False, f"unknown mode {name!r}" + (f" in {room}" if room else "")
    body: dict = {"mode": key, "source": source}
    if room:
        body["room"] = room
    if reason:
        body["reason"] = str(reason)[:200]
    ok, detail = _send("PUT", "/api/v1/mode", body)
    return ok, (key if ok else detail)


# -- mode zones (rooms.json "own_modes": true; room_service status "zones") ---------------------------------------
# Every deployment has none until a room opts in: then zones() is [] and every call above goes to the site unchanged.
ZONES_TTL_S = 30.0
_zones_cache: dict = {"t": -1e9, "zones": []}
_zone_modes: dict[str, dict] = {}            # room -> {"t", "full"}


def _zones_in(st: Optional[dict]) -> list[dict]:
    zs = (st or {}).get("zones") if isinstance(st, dict) else None
    return [z for z in zs if isinstance(z, dict) and isinstance(z.get("room"), str)] if isinstance(zs, list) else []


_local_zones: dict = {"key": None, "has": False}


def _has_zone_rooms() -> bool:
    """Whether this deployment's rooms.json has a room with its own modes (smconfig.own_mode_rooms), re-read only when
    the file changes. False: room_service has no zones either (it reads the same file), so zones() answers [] without
    a status read and every caller makes exactly the requests it made before zones existed. With ROOM_SERVICE_URL
    pointing elsewhere the local file says nothing about that room_service: True (ask it)."""
    if os.environ.get("ROOM_SERVICE_URL"):
        return True
    try:
        p = smconfig.deployment().path("rooms.json")
        f = p.stat()
        key = (str(p), f.st_mtime_ns, f.st_size)
    except Exception:                         # no rooms.json: no rooms, so no zones
        return False
    if key != _local_zones["key"]:
        try:
            has = bool(smconfig.own_mode_rooms())
        except Exception:                     # unreadable: room_service builds no zones from it either
            has = False
        _local_zones.update(key=key, has=has)
    return _local_zones["has"]


def zones(st: Optional[dict] = None, ttl_s: float = ZONES_TTL_S) -> list[dict]:
    """room_service's mode zones (status "zones": [{room, name, screens, mode, ...}]), from ``st`` or a status read
    cached ``ttl_s``; [] when no room has its own modes or the room is down. With no own_modes room in rooms.json it
    is [] at once, with no status read (so a slow room_service never delays Alexa or the scheduler more than before)."""
    if st is not None:
        return _zones_in(st)
    if not room_on() or not _has_zone_rooms():   # no room_service here, or no zones: nothing is asked
        return []
    now = _time.monotonic()
    if now - _zones_cache["t"] > ttl_s:
        got = status()                        # the room down: the last known zones, asked again after ttl_s
        _zones_cache.update(t=now, zones=_zones_in(got) if got is not None else _zones_cache["zones"])
    return list(_zones_cache["zones"])


def zone_of(room: Optional[str], st: Optional[dict] = None) -> Optional[dict]:
    """The zone entry of ``room`` when it is a mode zone, else None (a room sharing the site's modes, or no room)."""
    if not room:
        return None
    return next((z for z in zones(st) if z["room"] == room), None)


def zone_of_screen(screen: Optional[str], st: Optional[dict] = None) -> Optional[str]:
    """The mode zone (room id) whose screens hold ``screen``, else None (the screen follows the site's modes)."""
    if not screen:
        return None
    return next((z["room"] for z in zones(st) if screen in (z.get("screens") or [])), None)


def _zone_modes_cached(room: str, ttl_s: float = 60.0) -> dict[str, dict]:
    now = _time.monotonic()
    c = _zone_modes.get(room)
    if c is None or not c["full"] or now - c["t"] > ttl_s:
        full = _modes_full(room)
        if full or c is None:
            c = _zone_modes[room] = {"t": now, "full": full}
    return c["full"]


def zone_modes(st: Optional[dict] = None) -> dict[str, dict[str, str]]:
    """{zone room: {mode key: label}} for every mode zone (GET /api/v1/modes?room=, cached); {} with no zones."""
    return {z["room"]: {k: v["label"] for k, v in _zone_modes_cached(z["room"]).items()} for z in zones(st)}


def voice_names() -> list[str]:
    """Every mode voice name Alexa can use: the site's, then each zone's not already named (no zones: the site's)."""
    out = list(voice_modes())
    for z in zones():
        out += [v for v in voice_modes(z["room"]) if v not in out]
    return out


def resolve_voice_mode(name: str, near: Union[str, list, None] = None,
                       st: Optional[dict] = None) -> tuple[Optional[str], Optional[str]]:
    """Where a spoken mode goes -> (mode key, zone room or None for the site); (None, None) if nothing has it.
    In order: the asker's zone (``near``: the asker's closest screen, or a list such as the alexadefault screens),
    then the site, then the one other zone that has that name ("Alexa, live test" after the Lab owns Live test).
    With no zones it is resolve_mode(name) and the site."""
    zs = zones(st)
    if not zs:
        return resolve_mode(name), None
    here: Optional[str] = None
    for s in ([near] if isinstance(near, str) or near is None else near):
        here = zone_of_screen(s, st) if isinstance(s, str) else None
        if here:
            break
    if here and (key := resolve_mode(name, room=here)):
        return key, here
    if key := resolve_mode(name):
        return key, None
    others = [(k, z["room"]) for z in zs if z["room"] != here for k in [resolve_mode(name, room=z["room"])] if k]
    return others[0] if len(others) == 1 else (None, None)


def auto() -> Optional[bool]:
    """Auto (show_service's autopilot) on / off, None if unknown."""
    d = _get("/show/api/v1/autopilot")
    return d.get("on") if isinstance(d, dict) and isinstance(d.get("on"), bool) else None


def listening_state() -> dict:
    """What the room listens with now, for the 'Computer, use AI' overlay (owner, 27 Oct): {auto: bool|None,
    mic: {"on": bool|None, "allowed": bool|None, "why": str|None}, ai: bool|None}. Unknown parts are None."""
    mic = _get("/show/api/v1/mic") or {}
    lis = _get("/show/api/v1/listening") or {}
    return {
        "auto": auto(),
        "mic": {"on": mic.get("on") if isinstance(mic.get("on"), bool) else None,
                "allowed": (not mic["muted"]) if isinstance(mic.get("muted"), bool) else None,
                "why": mic.get("why") if isinstance(mic.get("why"), str) else None},
        "ai": lis.get("on") if isinstance(lis.get("on"), bool) else None,
    }


def set_listening(on: bool) -> tuple[bool, str]:
    """Turn AI listening on or off, as the Room page's AI switch does (show_service, through room's /show proxy)."""
    return _send("PUT", "/show/api/v1/listening", {"on": bool(on)}, timeout=15.0)


def set_auto(on: bool) -> tuple[bool, str]:
    """Turn Auto on or off, the same way the Room page does (show_service, through room's /show proxy)."""
    return _send("PUT", "/show/api/v1/autopilot", {"on": bool(on)}, timeout=15.0)


def room_facts(st: Optional[dict] = None) -> dict:
    """The facts the scheduler and the bridge use, from one status: {mode, mode_source, auto,
    screens: {id: {layer, desired, phase}}}, plus, only when a room has its own modes, zones: {room: {mode,
    mode_source, screens}} (``mode`` is then the site's). Missing parts are None, never invented."""
    st = st if st is not None else (status() or {})
    m = st.get("mode") or {}
    believed = ((st.get("subsystems") or {}).get("autopilot") or {}).get("believed")
    av = believed.get("main") if isinstance(believed, dict) else believed
    screens = {}
    for sid, s in (st.get("screens") or {}).items():
        ob = s.get("observed") or {}
        d = s.get("desired")
        screens[sid] = {"layer": ob.get("layer"), "phase": ob.get("phase"),
                        "desired": "art" if d == "art" else ("live" if isinstance(d, dict) else d)}
    out = {"mode": m.get("current"), "mode_source": _source_of(m), "auto": True if av == "on" else False if av == "off"
           else None, "screens": screens}
    zs = _zones_in(st)
    if zs:                                    # only with mode zones: each zone's own mode and the screens it covers
        out["zones"] = {z["room"]: {"mode": (z.get("mode") or {}).get("current"), "mode_source": _source_of(z.get("mode")),
                                    "screens": [s for s in z.get("screens") or [] if isinstance(s, str)]} for z in zs}
    return out


def screen_mode(screen: Optional[str], facts: Optional[dict] = None) -> Optional[str]:
    """The mode ``screen`` is in (room_facts): its zone's when it is in a mode zone, else the site's."""
    facts = facts if facts is not None else room_facts()
    for z in (facts.get("zones") or {}).values():
        if screen in z.get("screens", []):
            return z.get("mode")
    return facts.get("mode")


def _source_of(m: Any) -> Optional[str]:
    """Who made the current mode (its last transition's source, when that transition led to it)."""
    m = m if isinstance(m, dict) else {}
    last = m.get("last_transition") or {}
    return last.get("source") if last.get("to") == m.get("current") else None


# -- scenes and effects by voice (Alexa) ---------------------------------------------------------------------------
import math as _math
import re as _re
import time as _time

LIBRARY_TTL_S = 600.0
_lib_cache: dict = {"t": -1e9, "lib": None, "rt": -1e9, "ratings": {}}
STOP_WORDS = {"a", "an", "the", "to", "scene", "scenes", "effect", "effects", "something", "please", "some", "one",
              "with", "of", "on", "in", "and", "change", "switch", "show", "me", "put", "play", "use", "add", "set"}
STAR_WEIGHT = {0: 0.35, 1: 0.05, 2: 0.3, 3: 1.5, 4: 4.0, 5: 8.0}   # tie-breaks only (config/live/rating_weights.json)


def library() -> dict:
    """room_service's library (scenes, effects, vocab), cached LIBRARY_TTL_S; {} if the room is down."""
    now = _time.monotonic()
    if _lib_cache["lib"] is None or now - _lib_cache["t"] > LIBRARY_TTL_S:
        lib = _get("/api/v1/library", timeout=10.0)
        if isinstance(lib, dict):
            _lib_cache.update(t=now, lib=lib)
    return _lib_cache["lib"] or {}


def _ratings() -> dict:
    now = _time.monotonic()
    if now - _lib_cache["rt"] > LIBRARY_TTL_S:
        d = _get("/renderer/dev/ratings") or {}
        _lib_cache.update(rt=now, ratings=d.get("ratings") or {})
    return _lib_cache["ratings"]


def _toks(s: Any) -> list[str]:
    out = []
    for t in _re.split(r"[^a-z0-9]+", str(s or "").lower()):
        if t and t not in STOP_WORDS:
            out.append(t[:-1] if len(t) > 3 and t.endswith("s") else t)   # fractals ~ fractal
    return out


def _score(query: list[str], phrase: str, item: dict, key: str) -> float:
    tags = item.get("tags") or {}
    fields = ((3.0, _toks(item.get("label")) + _toks(item.get("name")) + _toks(item.get(key))),
              (2.0, _toks(tags.get("family"))), (1.5, [t for m in (tags.get("moods") or []) for t in _toks(m)]))
    s = 0.0
    for q in query:
        exact = max((w for w, ts in fields if q in ts), default=0.0)
        stem = max((0.7 * w for w, ts in fields for t in ts                     # oceanic ~ ocean, cosmos ~ cosmic
                    if len(q) >= 4 and len(t) >= 4 and (q.startswith(t[:4]) and t.startswith(q[:4]))), default=0.0)
        s += max(exact, stem)
    if phrase and phrase in str(item.get("label", "")).lower():
        s += 4.0
    return s


def find(kind: str, query: str) -> Optional[dict]:
    """The best scene ("scenes") or effect ("effects") preset for a spoken query: words matched against labels, names,
    families and moods; the owner's stars break ties (rejects never win). None when nothing matches."""
    items = library().get(kind) or []
    q = _toks(query)
    if not q:
        return None
    phrase = " ".join(str(query).lower().split())
    key = "source" if kind == "scenes" else "effect"
    rk = "scene" if kind == "scenes" else "effect"
    rt = _ratings()
    best, best_s = None, 0.0
    for it in items:
        s = _score(q, phrase, it, key)
        if s <= 0.0:
            continue
        r = rt.get(f"{rk}/{it.get(key)}") or {}
        if r.get("reject"):
            continue
        s *= 1.0 + 0.1 * _math.log(STAR_WEIGHT.get(int(r.get("stars") or 0), 0.35) / 0.35 + 1e-9 + 1.0)
        if s > best_s:
            best, best_s = it, s
    return best


def room_screens(screen: Optional[str], st: Optional[dict] = None) -> list[str]:
    """The screens in ``screen``'s room (room_service's rooms), else just [screen]."""
    st = st if st is not None else (status() or {})
    for r in st.get("rooms") or []:
        if screen in (r.get("screens") or []):
            return list(r["screens"])
    return [screen] if screen else []


def live_targets(screen: Union[str, list, None]) -> list[str]:
    """The live screens a voice command should act on: the live screens of the asker's room (``screen``: the asker's
    closest screen, or a list such as the alexadefault screens), else the deployment's default room's live screens,
    else every live screen (only when neither has one live)."""
    st = status() or {}
    live = [sid for sid, s in (st.get("screens") or {}).items() if (s.get("observed") or {}).get("layer") == "live"]
    near: list[str] = []
    for one in ([screen] if isinstance(screen, str) or screen is None else screen):
        near += [s for s in room_screens(one, st) if s in live and s not in near]
    if near:
        return near
    try:
        home = (smconfig.rooms().get(smconfig.default_room() or "") or {}).get("screens") or []
    except (OSError, ValueError):
        home = []
    return [s for s in live if s in home] or live


def rooms_of(screens: list[str], st: Optional[dict] = None) -> list[list[str]]:
    """``screens`` grouped by room_service's rooms, each group in the given order (a screen in no room is a group of
    its own), the groups in order of their first screen."""
    st = st if st is not None else (status() or {})
    groups: dict[str, list[str]] = {}
    for sid in screens:
        rid = next((str(r.get("id") or i) for i, r in enumerate(st.get("rooms") or [])
                    if isinstance(r, dict) and sid in (r.get("screens") or [])), f"screen:{sid}")
        groups.setdefault(rid, []).append(sid)
    return list(groups.values())


def cue_scene(screen: str, to: str) -> tuple[bool, str]:
    """Cue a scene preset (or "auto": the director's next pick) on a live screen."""
    return _send("POST", f"/api/v1/screens/{screen}/cue", {"to": to})


def effects(screen: str) -> list:
    d = _get(f"/api/v1/screens/{screen}/fx") or {}
    return [x for x in (d.get("stack") or []) if isinstance(x, dict)]


def set_effects(screen: str, stack: list) -> tuple[bool, str]:
    """Replace a live screen's effect stack (preset names or the GET entries echoed back)."""
    return _send("PUT", f"/api/v1/screens/{screen}/fx", {"stack": stack})


_modes_cache: dict = {"t": -1e9, "modes": {}, "full": {}}


def _modes_cached(ttl_s: float = 60.0) -> dict[str, dict]:
    now = _time.monotonic()
    if not _modes_cache["full"] or now - _modes_cache["t"] > ttl_s:
        full = _modes_full()
        if full:
            _modes_cache.update(t=now, full=full, modes={k: v["label"] for k, v in full.items()})
    return _modes_cache["full"]


def modes_cached(ttl_s: float = 60.0) -> dict[str, str]:
    """modes(), cached for ``ttl_s`` (voice replies have an 8 s budget)."""
    _modes_cached(ttl_s)
    return _modes_cache["modes"]


# -- scenes by voice name (config/live/voice_names.yaml) -----------------------------------------------------------
VOICE_NAMES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "live",
                                "voice_names.yaml")
_voice_file: dict = {"mtime": None, "scenes": {}}
_paused: dict[str, Optional[str]] = {}       # screen -> the room's mode when a voice pick paused its scene changes


def voice_scenes() -> dict[str, str]:
    """{voice name: scene preset}: the few scenes Alexa can ask for by name (owner 18 Oct: by exception)."""
    try:
        mt = os.path.getmtime(VOICE_NAMES_FILE)
    except OSError:
        return {}
    if mt != _voice_file["mtime"]:
        import yaml
        try:
            with open(VOICE_NAMES_FILE, encoding="utf-8") as f:
                d = yaml.safe_load(f) or {}
            sc = d.get("scenes") or {}
            _voice_file.update(mtime=mt, scenes={" ".join(str(k).lower().split()): str(v) for k, v in sc.items() if v})
        except Exception:
            _voice_file.update(mtime=mt, scenes={})
    return dict(_voice_file["scenes"])


def resolve_voice_scene(words: str) -> Optional[str]:
    """The scene preset a voice name names ("the piano score scene" -> live-score-paper), else None."""
    want = " ".join(w for w in _re.split(r"[^a-z0-9']+", str(words or "").lower()) if w and w not in ("the", "a", "scene"))
    return voice_scenes().get(want) if want else None


def pick_scene(screen: str, preset: str) -> tuple[bool, str]:
    """A scene asked for by name: cue it, then pause the director's own scene changes on that screen (owner 18 Oct)
    until "change the scene" or a mode change (a mode re-applies its own auto block)."""
    ok, detail = cue_scene(screen, preset)
    if not ok:
        return ok, detail
    ok, detail = _send("PATCH", f"/api/v1/screens/{screen}/look", {"auto": False, "source": "voice"})
    if ok:
        _paused[screen] = screen_mode(screen)
    return True, "" if ok else f"the scene changed, but its auto changes didn't pause: {detail}"


def _resume(screen: str) -> None:
    """Scene changes resume on ``screen`` if a voice pick paused them in this same mode."""
    if screen in _paused:
        if _paused.pop(screen) == screen_mode(screen):
            _send("PATCH", f"/api/v1/screens/{screen}/look", {"auto": True, "source": "voice"})


def next_scene(screen: str) -> tuple[bool, str]:
    """The director's next pick; scene changes resume if a voice pick paused them in this same mode."""
    ok, detail = cue_scene(screen, "auto")
    if ok:
        _resume(screen)
    return ok, "" if ok else detail


def next_scene_rooms(screens: list[str]) -> list[str]:
    """"Change the scene" on these live screens: ONE next cue per room, on its first screen given (stream_service
    forwards a follower's manual next to the room's leader, so a cue per screen moved the room once per screen), then
    a voice pause lifted on every screen of that room. -> the failures' details ([] when all went)."""
    fails = []
    for group in rooms_of(screens):
        ok, detail = cue_scene(group[0], "auto")
        if not ok:
            fails.append(detail)
            continue
        for sid in group:
            _resume(sid)
    return fails

"""Sessions: the API-facing state machine (asyncio loop thread) around a render Engine (LIVE_V1 §1.2).

  starting --first IDR muxed--> holding --go--> entering --in done--> live
  live --PATCH scene--> live ; entering|live|exiting(|held) --exit--> exiting --out done--> held
  any --error--> failed ; any --DELETE/TTL--> ended

State changes happen only on the loop thread.  API calls validate the current state, change it at once
(go -> entering, exit -> exiting) and queue a command; the render thread applies it at the next frame
boundary and reports transition pts back, which drive entering -> live and exiting -> held.

LIVE_V1 1.1 (additive; the proposal as amended by the review, R1-R22):
  * cue {to: scene | "auto", via?, at: now|beat}: a scene change in entering/live only (409 elsewhere; go
    leaves holding, exit is the route to a still).  At most 2 in/scene transitions run at once; one more cue
    waits in a single pending slot (a newer manual cue replaces it; an auto cue never replaces a manual
    one).  PATCH scene is a cue too (cause "patch").  go, exit and cue carry cue_id / duration_s.
  * Accepting exit cancels the pending cue and any in-flight prepare and disarms the director for good;
    scene sources are prepared outside the session lock, so an exit never waits behind one (R5).
  * The director (director.py) is armed only in live; the manager ticks it at 10 Hz on this loop.
  * direction -> derived masters (speed = scene clock, depth = binding swing); palette -> the session palette;
    both reach only scene sources, never the anchor or exit targets (R1).
  * Inputs: each session samples its fixture (inputs.py) on the render thread, with a lead (R17) recomputed
    here at 1 Hz.  Events: session.cue, session.director, session.inputs (<= 1 / 2 s), session.palette
    (<= 1 Hz), session.warning.

Effects layer (EFFECTS_LAYER_DESIGN C-D): scene specs carry ``effects`` (prepared with the scene, attached as
its ``fx_chain``); the master FX bus is ``self.fx`` (fx_state.py: GET / PUT /fx, session.fx) and the FX director
(fx_director.py) is ticked here like the scene director.  A plug-in that fails in render emits
``session.plugin_error``; a failed bus slot is dropped from the stack, a failed current scene triggers a recovery
cue (the director's pick, else the entry scene) and is quarantined.  Prepare failures are 500 prepare_failed.

GPU frame-time guard (guard.py, renderer.py): no gates (owner, 18 Oct): a slow plug-in keeps playing, degraded; the
one stop is a hang (a call 3 s on the GPU), which arrives as a plug-in error with ``reason: "slow"``; it is recorded
process-wide (``SessionManager.slow``: the catalog's ``slow`` list, /api/diag, the library), never benched.  A
stopped current scene is recovered to the previous scene, else a core scene.  Vetted pool (``auto_ok``): the
directors only pick plug-ins that are not broken or blacklisted and that are core or have rendered at least once
(a harness sheet); a calibration entry for the session's GPU (library.Calibration) decides instead when there is one
(only a hang or an error is out: no cost test, 21 Oct), and its
``fit_scale`` becomes a scene's ``render_scale`` unless the cue sets one.  Manual cues may pick anything.
"""
from __future__ import annotations

import asyncio
import collections
import base64
import binascii
import copy
import dataclasses
import datetime as dt
import hashlib
import json
import logging
import math
import re
import secrets
import time
from typing import Any, Callable, Optional

import smconfig

from . import binding, ensemble, fx_interplay, lyric_feed, palettes, rooms
from .bodies import PngData
from .director import AUTO_DEFAULTS, AUTO_FX_DEFAULTS, AUTO_FX_MAX, DIRECTION_DEFAULTS, FX_DIRECTION_DEFAULTS, \
    Director, steer, validate_auto, validate_direction, weighted_pick, why_extra
from .tags import scene_weight, tag_words
from .taste import FX_MULT_MAX, KEEP_S, SKIP_S, context_of, fx_key, pair_key, scene_key
from .effects import MAX_BUS_SLOTS, EffectChain, EffectSlot
from .fx_director import FX_EVENT_P, FxDirector, FxMove
from .fx_state import GESTURE, SessionFx
from .gpu import out_of_memory
from .guard import trip_budget_ms
from .layers import COVER_DOWN, COVER_UP, DIP_OUT_S, DIP_SETTLE_S, DIP_UP_S
from .inputs import BEAT_FOLLOW, BIND_SIGNALS, Sampler, ShowInputs, default_fixture, load_photon
from .library import Calibration, origin_of, vetting
from .media import MediaHub
from .sound import new_sound
from .modulation import Modulation, SessionRuntime, speed_for, split_bindings
from .music_feed import MusicFeed, beat_at, clock_signals, blend as feed_blend, music_signals
from .upnext import EFFECTS_AHEAD, KINDS as UPNEXT_KINDS, SCENES_AHEAD, UpNext, why_words
from .music_direction import BANDS, ROOM_STALE_S, MusicDirection, art_wish, effective_direction, music_fields, pick_key
from .piano import PIANO_LEVELS, PianoSignals, envelopes as piano_envelopes
from .plugins import Registry
from .plugins.base import ParamError, is_button, release_buttons, repaints_colour, validate_params
from .plugins.sources.image import ImageSource, load_png
from .presets import Presets, SceneSpec, TransitionSpec
from .profiles import PROFILES, Profile, at_fps
from .renderer import Dip, Engine, EngineListener, Retire, StartTransition, UpdateParams
from .switches import StreamSwitches

log = logging.getLogger("stream_service.sessions")
HUD_FPS: dict = {}                               # screen -> the FPS badge was asked for (hud "fps")

TTL_DEFAULT_S = 120.0
TTL_MIN_S, TTL_MAX_S = 5.0, 3600.0
ENDED_KEEP_S = 600.0          # ended sessions stay visible to GET /api/sessions/{id} (and idempotency) this long
SCREEN_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
LIVE_STATES = ("entering", "live")
SEGMENT_HOLD_S = 20.0         # a screen counts in the room's segment this long after its session left: a TV re-entering
                              # after a fallback is live again in ~15 s (21 Oct), so a gap doesn't re-lay both twice
LOOK_FIELDS = ("direction", "palette", "palette_transition_s", "auto", "beat_follow", "direction_ease_s", "level")
LOOK_SCOPES = ("room", "screen")    # owner 17 Oct: a control acts where it sits (a screen card: that screen only)
MAX_SCENE_TRANSITIONS = 2     # in / scene transitions running at once; one more cue waits (R6)
BEAT_MARGIN_S = 0.05          # a beat-snapped cue starts at least this far ahead of now
HOT_SECTION_ENERGY = 0.75     # a section change this energetic (room.direction) may cut, as a drop does
EVENT_MARGIN_S = 0.25         # a room.event's own time is used when it is at least this far past lead (G9)
CUT_EVENTS = ("section_change", "drop", "track_change")      # show_service's room.events that cue a scene change
# One controlling logic (owner, 26 Nov: "the a.d. has to have dominion"): while show_service's room.direction says
# ``cues: director``, the art director's own look_change is the ONLY scene cue. It carries ``land`` (0..1: where its
# line falls in the transition: 1 = the new scene is fully there on the line) and the transition it asked for.
# Structure's raw section_change and drop still reach the FX director and the chorus recall, and cut nothing.
AD_CUE = "look_change"
AD_CUES = "director"            # room.direction ``cues``
TRACK_EVENTS = ("track_end_armed", "track_end", "track_change")   # its song ends (c8, SHOW_ENGINE §8.5 "Song ends")
DARK_SCENE = "black"          # fade-dark's dark: the scene preset shown across the gap between songs
# A small change at a new song ("a variant for the next song": another preset of the plug-in on screen) may keep one
# plug-in on screen for at most this many songs running; the next small change is a fresh pick (29 Oct: polyhedra-
# morph variants ran three songs in a row in Disco).  Starting point (screen-machine-63).
VARIANT_CHAIN_MAX = 2
NOT_PEOPLE = ("mode", "director")   # cue sources that are not a person (taste.py counts only people's presses)
FRESH_S = 20.0                # a track_change this soon after fading up from the dark: that song is dressed already
DARK_MAX_S = 8.0              # never stay dark longer than this (or the event's dark_max_s)
FX_BAR_MAX_S = 4.0            # an auto effect move waits for the next downbeat when one is this close
CUE_SOURCES = ("panel", "director", "mode")
INPUTS_EVENT_MIN_S = 2.0
PALETTE_S_DEFAULT = 4.0
FIXTURE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
GPU_REPROBE_S = 5.0           # an empty CUDA device probe is retried this often (Manager.gpu_names)
PALETTE_PICKED_SOURCES = ("human", "describe")   # room.look palette.source: a person chose it (C6) ...
PALETTE_NOT_PICKED = ("art", "neutral")          # ... except From the art / no palette
ROOM_LOOK_STALE_S = 15.0      # room.look comes on change and every 5 s: older than this, the pick is not known
ENERGY_REPICK = 0.3           # an Energy step this big (Calm -> Lively ...) arms the next scene pick at once (C5)
ROOM_NEXT_DEDUPE_S = 1.0      # a manual "next" for another screen of the room this soon after one moved it: the same move


def event_via(kind: str, rd: Optional[dict]) -> Optional[list]:
    """The way in for structure's own events (no art director): a drop cuts; a section change at high energy draws
    among a cut and the wild transitions; else None (the director's own draw).  27 Nov: 139 of 144 changes were
    crossfades, and nothing in the automatic draw could ever cut."""
    if kind == "drop":
        return ["cut"]
    try:
        e = float((rd or {}).get("energy"))
    except (TypeError, ValueError):
        return None
    return ["cut", "wild"] if kind == "section_change" and e >= HOT_SECTION_ENERGY else None


class SessionError(Exception):
    def __init__(self, status: int, code: str, detail: str):
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail
        self.oom = False


def _prepare_failed(name: str, exc: BaseException) -> SessionError:
    """500 prepare_failed; ``oom``: the GPU was full (the plug-in is not at fault)."""
    err = SessionError(500, "prepare_failed", f"{name}: {type(exc).__name__}")
    err.oom = out_of_memory(exc)
    return err


def _iso(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def lenient_direction(body: dict, vocab: Optional[dict]) -> tuple[dict, list[str]]:
    """validate_direction for show_service's room.direction: a bad field (a transition_style outside the vocab, an
    unknown fx key) takes its default instead of losing the whole direction; returns (direction, dropped fields)."""
    try:
        return validate_direction(body, vocab), []
    except ParamError:
        pass
    dropped = []
    for k in list(body):
        try:
            validate_direction({k: body[k]}, vocab)      # a missing field defaults, so each field checks alone
        except ParamError:
            dropped.append(k)
    return validate_direction({k: v for k, v in body.items() if k not in dropped}, vocab), dropped


def decode_still(spec: Any, field: str) -> tuple[Optional[bytes], Optional[tuple[int, int, int]]]:
    """Validate an anchor / exit target: {"png_b64": ...} | {"rgb": [r, g, b]} -> (png bytes, rgb)."""
    if not isinstance(spec, dict) or len(spec) != 1 or not ({"png_b64", "rgb"} & set(spec)):
        raise ParamError("bad_still", f"{field} must be {{\"png_b64\": ...}} or {{\"rgb\": [r, g, b]}}")
    if "rgb" in spec:
        v = spec["rgb"]
        if not (isinstance(v, list) and len(v) == 3 and all(isinstance(c, int) and not isinstance(c, bool)
                                                              and 0 <= c <= 255 for c in v)):
            raise ParamError("bad_still", f"{field}.rgb must be [r, g, b] integers 0-255")
        return None, (v[0], v[1], v[2])
    b64 = spec["png_b64"]
    if isinstance(b64, PngData):          # already decoded by bodies.parse_body (chunked, off the loop)
        data = b64
    else:
        if not isinstance(b64, str):
            raise ParamError("bad_still", f"{field}.png_b64 must be a base64 string")
        try:
            data = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError):
            raise ParamError("bad_still", f"{field}.png_b64 is not valid base64") from None
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ParamError("bad_image", f"{field}.png_b64 is not a PNG")
    return data, None



def _canon_bytes(o: Any) -> str:
    """json.dumps default for an idempotency canon: bodies.parse_body turns big png_b64 values into bytes."""
    if isinstance(o, bytes):
        return "sha256:" + hashlib.sha256(o).hexdigest()
    raise TypeError(f"{type(o).__name__} is not JSON serializable")


def sets_render_scale(spec: Any) -> bool:
    """Does a scene spec given in a request set render_scale itself (then calibration does not)?"""
    return isinstance(spec, dict) and isinstance(spec.get("params"), dict) and "render_scale" in spec["params"]


def spec_body(spec: SceneSpec, drop_effects: Any = ()) -> dict:
    """A scene spec as a request body that resolves back to it (params with bindings inline)."""
    params = {**{k: v for k, v in spec.params.items() if k not in spec.bindings}, **spec.bindings}
    body: dict = {"preset": spec.preset} if spec.preset else {"source": spec.source}
    body["params"] = params
    body["effects"] = [e.as_spec() for e in spec.effects if e.effect not in drop_effects]
    return body


def parse_palette(v: Any) -> Optional[str]:
    if v is not None and v not in palettes.PALETTES:
        raise ParamError("unknown_palette", f"unknown palette {v!r} (known: {palettes.NAMES})")
    return v


def parse_level(v: Any) -> float:
    """A picture brightness, 0-1 (1 = as rendered): a gain on the output's code values."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ParamError("bad_request", "level must be a number 0-1")
    return min(1.0, max(0.0, float(v)))


def parse_seconds(v: Any, field: str, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ParamError("bad_request", f"{field} must be a number of seconds")
    return min(hi, max(lo, float(v)))


def _pick_pair(d: Any, presets: Any, current: Optional[str], now: float, ahead: tuple, prev_t: Optional[str],
               with_transition: bool = True) -> tuple:
    """A scene pick and its way in, as the refill makes them (an executor thread: _fill_bg, _replan_head_bg)."""
    got = d.pick_scene(presets.scenes, current, now, ahead)
    if got is None:
        return None, None
    return got, (d.pick_transition(presets.transitions, prev=prev_t) if with_transition else None)


class Session(EngineListener):
    def __init__(self, mgr: "SessionManager", *, sid: str, screen: str, gpu: int, profile: Profile,
                 scene: SceneSpec, t_in: TransitionSpec, t_out: TransitionSpec, ttl_s: float,
                 idempotency_key: Optional[str], auto: Optional[dict] = None, direction: Optional[dict] = None,
                 palette: Optional[str] = None, palette_s: float = PALETTE_S_DEFAULT, fixture: Optional[str] = None,
                 beat_follow: str = "extrapolate", direction_ease_s: float = 8.0, level: float = 1.0):
        self.mgr = mgr
        self.id = sid
        self.key = secrets.token_urlsafe(18)
        self.screen = screen
        self.gpu = gpu
        self.profile = profile
        self.scene_spec = scene
        self.t_in, self.t_out = t_in, t_out
        self.ttl_s = ttl_s
        self.idempotency_key = idempotency_key
        self.created_at = time.time()
        self.expires_at = time.monotonic() + ttl_s
        self.ended_at: Optional[float] = None
        self.state = "starting"
        self.hold_pts: Optional[float] = None
        self.error: Optional[str] = None
        self.end_reason: Optional[str] = None
        self.media = MediaHub(sid, profile.fps)
        sw = getattr(mgr, "switches", None)     # stream_switches.json, read now: this screen's encoder (plan change 2)
        pool = getattr(mgr, "workers", None)     # ... and where it renders (plan change 3): "proc" = a worker process
        if pool is not None and sw is not None and sw.workers(screen) == "proc":
            self.engine = pool.engine(profile=profile, gpu=gpu, post=mgr.post, listener=self, name=sid)
        else:
            self.engine = Engine(profile=profile, gpu=gpu, post=mgr.post, listener=self, name=sid)
        self.engine.encoder = sw.encoder(screen) if sw is not None else "ffmpeg"
        self.engine.degrade_mode = sw.degrade(screen) if sw is not None else "on"   # change 5: degrade.py
        self.degrade: Optional[dict] = None         # its last state (on_degrade): the panel, the summary's fallback
        self.media.want_key = getattr(self.engine, "request_keyframe", None)   # a joining player gets an IDR at once
        self.hdr = False                            # the screen's live block says "hdr": true (create)
        self.media.on_caps = self._hdr_sync
        self.lock = asyncio.Lock()
        self.pending_scene: Any = None      # set up, shown on go
        self.current_scene: Any = None      # the scene source that is (or is becoming) visible
        self.current_name: str = scene.name
        self._tid = 0
        self.in_tid: Optional[int] = None
        self.exit_tid: Optional[int] = None
        self.ready = False
        self.attach: dict = {}
        self._room_next_last: Optional[dict] = None    # the room's last manual "next" while this leads (_room_next)
        # -- LIVE_V1 1.1: direction, masters, palette, inputs (modulation.py, inputs.py) --
        self.direction = direction or dict(DIRECTION_DEFAULTS, moods=[], fx=dict(FX_DIRECTION_DEFAULTS))
        self.direction_ease_s = direction_ease_s
        self.fixture = fixture or default_fixture(screen)    # None: no fixture (inputs.default_fixture)
        self.beat_follow = beat_follow
        self.photon_ms, self.photon_source = load_photon(mgr.latency_file, screen, self.fixture)
        self.lead_parts: dict = {}
        self.lead_ms: Optional[float] = None
        self._lead_t = 0.0
        self._buffered_ema: Optional[float] = None
        self._edge_jumps = 0
        self.sampler = Sampler(mgr.inputs, self.fixture, self._initial_lead() / 1000.0, beat_follow)
        self.runtime = SessionRuntime(self.sampler, speed=speed_for(self.direction["pace"]),
                                      depth=self.direction["intensity"], ease_s=direction_ease_s)
        self.runtime.feed = mgr.music_feed        # the room's sound and beat clock (music_feed.py)
        self.show = True                          # in the show; SessionManager.create sets False for a screen of a
                                                  # room with "show": false (no music feed, direction, events, hold)
        self.palette = palette
        self.palette_s = palette_s
        self.runtime.palette, self.runtime.palette_s = palette, palette_s
        self.level = self.runtime.level = self.runtime.level_target = level   # brightness 0-1 (no fade at start)
        self.runtime.energy = self.runtime.energy_target = self._panel_energy()   # Energy on the scene (C5)
        # -- what scenes can hear (sound.py): the piano and the room mic, one view per session --
        self.sound = new_sound(feed=getattr(mgr, "scope_feed", None), screen=self.screen)   # + the fast scope / fft feed
        self.engine.sound = self.sound
        self.engine.frame_hook = self._frame_hook
        if getattr(self.engine, "bus", None) is not None:
            self.engine.bus.runtime = self.runtime        # master bus bindings
        # -- cues and the director (director.py) --
        self.director = Director(auto, self.direction)
        self._cue_n = 0
        self.cue_info: dict[int, dict] = {}       # tid -> fields added to that transition's events
        self.inflight: dict[int, dict] = {}       # in / scene transitions submitted and not done
        self.pending: Optional[dict] = None       # the single pending-cue slot (R6)
        self.cue_keys: dict[str, tuple[str, dict]] = {}
        self.last_cue: Optional[dict] = None
        self._epoch = 0                           # bumped by exit: in-flight prepares are cancelled (R5)
        self.exited = False
        self._auto_task: Optional[asyncio.Task] = None
        self._pick_task: Optional[asyncio.Task] = None
        self.prepared_pick: Optional[dict] = None
        self.upnext = UpNext()                    # the director's forward plan, editable (upnext.py)
        self._upnext_sent = -1
        self._cost_next = 0.0                                # _cost_tick: the next GPU cost sample
        self._cost_scene: tuple = (None, 0.0)                # ... the scene sampled, since
        self._fill_task: Optional[asyncio.Task] = None       # up next's refill off the loop thread (_fill_bg)
        self._fill_bg_broken = False
        self._track_task: Optional[asyncio.Task] = None      # _track_head's pick for the next song (_track_pick_bg)
        self._head_task: Optional[asyncio.Task] = None       # ... and the music's head re-pick (_replan_head_bg)
        self._fill_retry = {"scene": 0.0, "effect": 0.0}   # a queue that could not be filled waits this long
        self._event_hint: Optional[float] = None   # a room.event's glass time for the next cut (G9)
        self._event_land = 0.0                      # an a.d. change's ``land``: where its line falls in the transition
        self._event_via: Optional[list] = None      # an a.d. move's screen part: the transitions it asks for
        # A karaoke song's sections from its lyrics (show_service structure, room.event section_change detail
        # "lyrics"; owner, 26 Nov): each letter's first scene in this song, so every chorus comes back to the chorus's
        self._letter_scene: dict = {}                # (track_n, letter) -> scene preset
        self._lyric_letter: Optional[tuple] = None   # (track_n, letter) of the lyric section the next cut is for
        self._building = False                     # a build is on: the next scene is the peak one, prepared (G10)
        self._dark: Optional[dict] = None          # fade-dark between songs: {since, in_s, prev, task}
        self.hud_wanted = False                    # the details panel on this screen's stream (hud.py)
        self._hud_t = -1e9
        self._hud_period = 0.5
        self._hud_lines: tuple[float, list, list] = (-1e9, [], [])
        self.own: set[str] = set()                 # look parts this screen set for itself (scope "screen"): never
                                                   # mirrored from the room; a room-scope change of the part clears it
        self._track_arm: Optional[dict] = None     # track_end_armed: {id, at, transition}
        self._fresh_at: Optional[float] = None     # when _dark_up dressed the next song (its track_change skips)
        self._inputs_state: Optional[tuple] = None
        self._inputs_t = -1e9
        self._palette_sent: Any = None
        self._masked_sent: tuple = ()              # palette_masked_by as last sent on session.palette
        self._palette_t = -1e9
        # -- effects layer (EFFECTS_LAYER_DESIGN C-D) --
        self.entry_spec = scene                   # the recovery scene when there is no auto block
        self.fx = SessionFx(self)
        self.fx_director = FxDirector(self.director.seed)
        self.fx_director.configure((auto or {}).get("fx"), self.direction)
        # -- the music proposes direction (music_direction.py): the directors use the panel's, trimmed by it --
        self.music = MusicDirection(self.director.auto.get("music") if self.director.auto else None)
        self.piano = PianoSignals()               # the piano's bind signals (piano.py) from self.sound
        self.direction_effective = self.direction
        self._dir_key = pick_key(self.direction)
        self._dir_gen = 0                         # bumped when a prepared pick no longer fits the direction
        self._dir_drop_t = -1e9
        self._energy_at = self.runtime.energy_target    # the Energy the last pick was armed for (ENERGY_REPICK)
        self._energy_due: Optional[tuple[str, str]] = None   # an Energy step's next pick, taken on the next tick
        self._fx_task: Optional[asyncio.Task] = None
        self._scene_fx_n = 0
        self.plugin_error_count = 0
        self._recovering = False
        self._retried: list[float] = []            # when a held scene was cued again after failing
        # -- GPU frame-time guard and the vetted pool --
        self.slow_trips = 0
        self.current_spec: Optional[SceneSpec] = None     # the scene on screen (or becoming so)
        self.prev_spec: Optional[SceneSpec] = None        # the one before it: a slow scene's recovery target
        self.director.vet = self.fx_director.vet = self.room_ok
        self.director.rate = self.fx_director.rate = self.rate_weight   # the owner's stars; the Throttle GPU switch
        self.director.listens = self._source_listens      # a notes scene with no MIDI: nearly never picked
        self.director.notes_age = self._notes_age
        from .lyric_feed import clips_playing, pictures_playing
        self.director.pictures_n = pictures_playing        # the photo scenes: only with the song's pictures
        self.director.clips_n = clips_playing              # the video scenes: only with its clips of the artist live
        self.director.section = lambda: self.fx_director.section_kind   # the karaoke section (scenes' sections tag)
        self.director.cost = self.cost_weight               # a transition too heavy for the room's GPUs: rarely
        self.director.taste = getattr(self.mgr, "taste_weight", None)   # the room's Next / by-hand / Keep (taste.py)
        self.fx_director.taste = lambda preset: self.mgr.fx_taste_weight(preset, self.current_name,
                                                                         self.direction_effective)
        self._shown: Optional[dict] = None          # the scene on screen, for taste.py: {scene, plugin, cause, t, ...}
        self._variant_chain: Optional[dict] = None  # {plugin, songs, track}: songs running on one plug-in
        self.fx_director.clock = self._fx_clock     # FX cadence in phrases, fades in beats, while the clock is sure
        self.fx_director.looks = fx_interplay.shared(self.mgr.presets.dir)   # scenes and effects together
        self.fx_director.scene = lambda: (self.current_name, self.mgr.presets.scenes.get(self.current_name or ""))
        self.fx_director.heard = self._heard_now    # an effect drawn from the sound: weighted by what there is
        self.fx_director.palette_locked = self.palette_picked   # a picked palette wins over repainting effects (C6)
        # -- room-level direction (rooms.py): set by the manager on create --
        self.room: Optional[str] = None
        self.scene_cause: Optional[str] = None    # what put the current scene up: go | auto | manual | patch
        self.follow_pick: Optional[dict] = None   # the leader's next pick, prepared here
        self._follow_prep: Optional[asyncio.Task] = None
        self._follow_want: Optional[tuple] = None
        self._follow_gen = 0
        self._room_synced: Optional[str] = None   # the leader this follower last caught up with
        self._fx_want: Optional[tuple] = None     # (leader's auto presets, fade_s, why, their levels) to mirror
        self._fx_check_t = 0.0
        self._following = False
        # -- the room ensemble (ensemble.py; docs/ENSEMBLE.md §8): this screen's part of show_service's form --
        self._ens_glide = ensemble.LeverGlide()     # its levers on the loop (FX director, mirrors); the frames glide
        self._ens_lv: Optional[dict] = None         # their own copy (SessionRuntime.lever)
        self._ens_fx_key: Any = None                # the levers the FX director was last configured with
        self._event_sweep = False                   # the hinted room.event carries sweep_beats: cut unstaggered
        # -- one picture by design (rooms.py; docs/ENSEMBLE.md §8.9) --
        self.scene_t0: Optional[float] = None       # the current scene's room moment (photon time, monotonic s):
                                                    # its scene clock's 0 on every screen; None: not a room cut
        self._room_dg_sent: tuple = ((), None)      # the room's degrade floor last handed to the engine

    # -- helpers -----------------------------------------------------------------
    def emit(self, type_: str, **data) -> None:
        self.mgr.events.emit({"type": type_, "session": self.id, "screen": self.screen, **data})

    def set_state(self, state: str) -> None:
        if state == self.state:
            return
        self.state = state
        self.emit("session.state", state=state)

    def renew(self) -> None:
        if self.state != "ended":
            self.expires_at = time.monotonic() + self.ttl_s

    def next_tid(self) -> int:
        self._tid += 1
        return self._tid

    def next_cue_id(self) -> str:
        self._cue_n += 1
        return f"c-{self._cue_n:04d}"

    def _transition(self, spec: TransitionSpec):
        return self.mgr.registry.transition(spec.transition)(spec.params)

    def _cue_signals(self) -> dict:
        """The signals now, as the render thread would see them (bus + music features), for cue-mode mappings."""
        now = time.monotonic()
        sig = dict(self.sampler.peek(now))
        if not getattr(self, "show", True):       # outside the show ("show": false): no room music, as the frames
            self.runtime.pivots.apply(sig)
            ensemble.apply_signals(sig, self._ens_lv)
            return sig
        feed = self.mgr.music_feed
        c = feed.clock(now)
        wf = feed.liveness(now)
        feed_blend(sig, feed.snapshot(), wf, clock_signals(c, now + self.sampler.lead) if c else {},
                   feed.levels(now), feed.onset_pulse(now))
        ex = self.runtime.extra or {}
        w = ex.get("music_w")
        fast = None if w is None else feed.energy_now(now)
        wfe = wf
        if fast is not None:                      # a karaoke song: its measured energy at photon time, as the frames
            fast, wfe = lyric_feed.karaoke_energy(fast, wf, now + self.sampler.lead)
        music_signals(sig, ex, self.sampler.w if w is None else w, fast, wfe)
        self.runtime.pivots.apply(sig)            # each level centred on its own norm, as the frames see it
        ensemble.apply_signals(sig, self._ens_lv)   # this screen's part: its energy bias, its pulse (as the frames)
        return sig

    def _sample_transition(self, spec: TransitionSpec) -> TransitionSpec:
        """A transition's cue-mode mappings sampled now: a spec with plain values (the room's followers get this
        one, so every screen runs the same transition)."""
        if not spec.bindings:
            return spec
        cls = self.mgr.registry.transition(spec.transition)
        now = time.monotonic()
        grid = self._beat_grid(now)
        clk = self.mgr.music_feed.clock(now) if grid is not None and self._music_grid(now) is not None else None
        bpb = int(clk.get("beats_per_bar") or 0) if isinstance(clk, dict) and clk.get("gate") == "beat" else 0
        vals = binding.sample_cue(cls.param_props(), spec.bindings, spec.params, self._cue_signals(), None,
                                  self.runtime.depth, f"transition/{spec.transition}", grid[1] if grid else None,
                                  beats_per_bar=bpb)
        if not vals:
            return dataclasses.replace(spec, bindings={})
        try:
            params = cls.validate({**spec.params, **vals})
        except ParamError:
            params = spec.params
        return dataclasses.replace(spec, params=params, bindings={})

    def _beat_grid(self, now: float) -> Optional[tuple[float, float]]:
        """(anchor, period) of the beat in host monotonic seconds (acoustic): show_service's music.clock while it
        is sure (SessionManager.music_grid), else the lighting desk's pulse follower; None when not following."""
        if self.sampler.follow != "extrapolate":
            return None
        r = self.mgr.room_direction_now(now, self)
        if r is not None and r["vibe"] is not None and r.get("beat_lock") is False:   # the vibe wants no beat lock
            return None
        return self._music_grid(now) or self.sampler.beat_grid(now)

    def _in_show(self) -> bool:
        """This screen is in the show (SessionManager.in_show: False only for a room with "show": false)."""
        fn = getattr(self.mgr, "in_show", None)
        return True if fn is None else fn(self)

    def _music_grid(self, now: float) -> Optional[tuple[float, float]]:
        """show_service's beat clock (SessionManager.music_grid) while this screen is in the show, else None."""
        return self.mgr.music_grid(now) if self._in_show() else None

    def _fx_clock(self, now: float) -> Optional[tuple[float, int]]:
        """(beat s, beats per bar) while the beat grid is sure (the FX director's phrases and beats), else None."""
        g = self._beat_grid(now)
        if g is None:
            return None
        c = self.mgr.music_feed.clock(now) or {}
        try:
            bpb = max(1, int(c.get("beats_per_bar") or 4))
        except (TypeError, ValueError):
            bpb = 4
        return g[1], bpb

    def _source_listens(self, source: Optional[str]) -> tuple:
        return self.mgr.source_listens(source) if getattr(self.mgr, "registry", None) else ()

    def _notes_age(self) -> Optional[float]:
        """Seconds since this session's view last saw a note struck (piano.py), None if never."""
        t = self.piano.played_t
        return None if t is None else max(0.0, time.monotonic() - t)

    def _heard_now(self) -> dict:
        """{listens kind: 0..1} what there is to hear now (fx_interplay's listens): the piano's notes, and the
        room's music for spectrum / scope / fft.  Not sound.scope_live: the fast feed connects only once such an
        effect is on screen (c6f43e9b), and fft follows spectrum32 until then.  Unknown kinds are left out."""
        out: dict = {}
        snd = self.sound
        if snd is not None:
            out["notes"] = out["chroma"] = 1.0 if snd.present else 0.0
            lyr = getattr(snd, "lyrics", None)       # the karaoke song's words (lyric_feed.py): 0 = never picked
            out["lyrics"] = 1.0 if lyr is not None and lyr.present else 0.0
        music = self.mgr.music_feed.presence(time.monotonic())
        if music is not None:
            out["spectrum"] = out["scope"] = out["fft"] = music
        return out

    def _next_downbeat(self, now: float, margin: float = BEAT_MARGIN_S) -> Optional[float]:
        """The photon time (monotonic s, acoustic) of the next downbeat that can still land on glass, from
        show_service's clock while it is sure (bars only come from there); None otherwise."""
        if self._beat_grid(now) is None or self._music_grid(now) is None:
            return None
        c = self.mgr.music_feed.clock(now)
        if c is None:
            return None
        try:
            period = 60.0 / float(c["bpm"])
            bpb = max(1, int(c.get("beats_per_bar") or 4))
            bar0 = float(c.get("bar_anchor_beat") or 0)
            b = beat_at(c, now + self.sampler.lead + margin)
            k = math.ceil((b - bar0) / bpb)
            beat_n = bar0 + k * bpb
            return float(c["anchor_ms"]) / 1000.0 + (beat_n - float(c.get("beat_at_anchor") or 0)) * period
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None

    async def _transition_ready(self, spec: TransitionSpec, mapped: bool = True):
        """A transition instance, set up on a worker thread when the engine supports it (R20).  ``mapped``: sample
        its cue-mode music mappings (never for go / exit: art <-> live stays as authored)."""
        spec = self._sample_transition(spec) if mapped else spec
        if mapped and self.room_leader() is not None:   # a room's transition: a "random" seed drawn once, here, so
            cls = self.mgr.registry.transition(spec.transition)    # the followers (frozen_spec) play the same one
            params = rooms.fix_seeds(cls.param_props(), spec.params, secrets.randbits(31))
            if params is not spec.params:
                spec = dataclasses.replace(spec, params=params)
        t = self._transition(spec)
        t.frozen_spec = spec
        if hasattr(self.engine, "prepare_transition") and getattr(self.engine, "ctx", None) is not None:
            try:
                await self._run(self.engine.prepare_transition, t)
            except ParamError:
                raise
            except Exception as e:
                self.note_prepare_failure("transition", spec.transition, spec.preset, e)
                raise _prepare_failed(spec.name, e) from None
        return t

    def _require(self, *states: str) -> None:
        if self.state not in states:
            raise SessionError(409, "bad_state", f"session is {self.state}; this needs {'/'.join(states)}")

    async def _run(self, fn: Callable, *args):
        return await asyncio.get_running_loop().run_in_executor(None, fn, *args)

    async def decode(self, png: Optional[bytes], rgb: Optional[tuple[int, int, int]]) -> ImageSource:
        """PNG bytes (decoded + letterboxed in a worker thread) or a colour -> an ImageSource, not yet set up."""
        if png is not None:
            p = self.profile
            return ImageSource(pixels=await self._run(load_png, png, p.w, p.h))
        return ImageSource(rgb=rgb)

    async def _prepare(self, src: Any, params: Optional[dict] = None):
        return await self._run(self.engine.prepare, src, params or {})

    async def _make_scene(self, spec: SceneSpec):
        cls = self.mgr.registry.source(spec.source)
        src = cls()
        # scene sources (never the internal image source: R1) get the session's modulation
        props = cls.param_props()
        params, live = self._cue_split(props, spec.bindings, spec.params, f"scene/{spec.source}")
        src.modulation = Modulation(self.runtime, props, live, key=f"scene/{spec.source}")
        try:
            src = await self._run(self.engine.prepare, src, params)
        except ParamError:
            raise
        except Exception as e:         # C.3: a plug-in that fails to set up / prime
            self.note_prepare_failure("source", spec.source, spec.preset, e)
            if not out_of_memory(e):                  # a full GPU is not the preset's fault
                self.director.quarantine_preset(spec.name, time.monotonic(), session=True)   # never auto-picked again
            raise _prepare_failed(spec.name, e) from None
        if spec.effects:
            self._scene_fx_n += 1
            slots: list[EffectSlot] = []
            for i, es in enumerate(spec.effects):
                ecls = self.mgr.registry.effect(es.effect)
                eparams, elive = self._cue_split(ecls.param_props(), es.bindings, es.params, f"effect/{es.effect}")
                try:
                    eff = await self.prepare_effect(ecls(), eparams)
                except Exception as e:
                    self.note_prepare_failure("effect", es.effect, es.preset, e)
                    for sl in slots:
                        self.retire(sl.effect)
                    self.retire(src)
                    raise _prepare_failed(es.name, e) from None
                slots.append(EffectSlot(f"s{self._scene_fx_n}-{i}", eff, name=ecls.name, preset=es.preset,
                                        stage=getattr(ecls, "stage", "stylise"),
                                        modulation=Modulation(self.runtime, ecls.param_props(), elive,
                                                              key=f"effect/{es.effect}"),
                                        mix=getattr(ecls, "amount_mode", "native") == "mix", level=1.0, target=1.0,
                                        where="scene", label=es.label))
            src.fx_chain = EffectChain(slots)
            src.fx_specs = spec.effects
        return src

    # -- from one heavy scene to another: through black, never both at once (layers.DarkSwitchLayer) -------
    HEAVY_FRAME = 0.5       # a scene that takes more of a frame than this on this GPU is heavy
    _dip_open = False       # the screen was sent to black for a scene that has not started yet
    _undipping = False
    _asked_n = 0            # scenes asked for by name so far: of two being built, the later one is shown

    def _heavy(self, spec: Optional[SceneSpec]) -> bool:
        if spec is None:
            return False
        try:
            if getattr(self.mgr.registry.source(spec.source), "heavy", False):
                return True
            e = self.mgr.calibration.entry(spec.source, self.gpu) or {}
            p50, rc = e.get("p50"), e.get("render_scale") or 1.0
            r = spec.params.get("render_scale")
            r = rc if isinstance(r, bool) or not isinstance(r, (int, float)) else r
            return p50 is not None and float(p50) * (float(r) / float(rc)) ** 2 * self.pixels_ratio() \
                > self.HEAVY_FRAME * 1000.0 / self.profile.fps
        except Exception:                                    # noqa: BLE001 - not known: a plain transition
            return False

    def _dips(self, spec: SceneSpec) -> bool:
        return self._heavy(self.current_spec) and self._heavy(spec)

    def _loading_words(self, spec: SceneSpec) -> Optional[str]:
        return self.mgr.registry.source(spec.source).loading_words(spec.params)

    async def _cover_for(self, spec: SceneSpec, via: Optional[TransitionSpec]) -> Optional[tuple]:
        """What comes down between two heavy scenes: the screen's art, on the way in asked for or the new scene's own, if that
        is one that covers.  -> (its picture, its transition), set up; None: black."""
        reg, pic = self.mgr.registry, None
        try:
            own = getattr(reg.source(spec.source), "entrance", None)
            for t in (via, self.mgr.presets.resolve_transition(own) if own else None):
                if t is not None and getattr(reg.transition(t.transition), "covers", False):
                    pic = await self._make_scene(self.mgr.presets.resolve_scene({"source": "live_art"}))
                    return pic, await self._transition_ready(t, mapped=False)
        except Exception as e:                               # noqa: BLE001 - degrade: black
            log.warning("[%s] no cover for the change to %s, black instead: %s", self.id, spec.name, e)
            if pic is not None:
                self._retire(pic)
        return None

    async def _go_dark(self, spec: SceneSpec, via: Optional[TransitionSpec]) -> Optional[tuple]:
        """Before a change between two heavy scenes, whoever asks for it (a cue, a PATCH): the screen goes dark, or behind its
        cover, and only then is the next one built, so that neither slows the other.  -> what the cue says of the cover."""
        if self._dip_open:
            return None
        self._dip_open = True
        cover, down, cover_as = await self._cover_for(spec, via), DIP_OUT_S, None
        if cover is not None:
            whole = cover[1].duration_s
            down, cover_as = COVER_DOWN * whole, (cover[1].frozen_spec.name, COVER_DOWN * whole, COVER_UP * whole)
        self.engine.submit(Dip(DIP_OUT_S, *(cover or ())))
        if self._loading_words(spec) is None:        # (one that loads elsewhere is asked for as the cover comes down)
            await asyncio.sleep(down + 0.1)
        return cover_as

    async def _undip(self, asked: int, why: str) -> None:
        """The scene the screen went dark for could not be built: the one before it again."""
        if not self._dip_open or self._undipping or asked != self._asked_n or self.state not in LIVE_STATES:
            return
        self._undipping = True
        try:
            await self.cue({"to": spec_body(self.current_spec), "at": "now"}, cause="auto", reason="plugin_error",
                           detail=f"{why}; back to {self.current_name}")
        except Exception as e:                               # noqa: BLE001
            log.warning("[%s] bringing the scene back after a failed switch failed: %s", self.id, e)
            if self._dip_open and self.state in LIVE_STATES:
                self.emit("session.warning", detail=f"{why}, and {self.current_name} could not be brought back: "
                                                    f"showing black until the next cue")
        finally:
            self._undipping = False

    def _cue_split(self, props: dict, bindings: dict, params: dict, key: str) -> tuple[dict, dict]:
        """-> (params with the cue-mode mappings sampled in, the bindings left for the render thread)."""
        if not any(binding.is_v2(b) and b.get("at") == "cue" and "colour" not in b for b in bindings.values()):
            return params, bindings
        vals = binding.sample_cue(props, bindings, params, self._cue_signals(), None, self.runtime.depth, key)
        live = {k: b for k, b in bindings.items() if k not in vals}
        return {**params, **vals}, live

    async def prepare_effect(self, eff: Any, params: dict) -> Any:
        """Set an effect up (and prime it) on a worker thread."""
        if hasattr(self.engine, "prepare_effect"):
            return await self._run(self.engine.prepare_effect, eff, params)
        return eff

    def note_prepare_failure(self, kind: str, name: str, preset: Optional[str], exc: BaseException,
                             slot: Optional[str] = None) -> None:
        detail = f"{type(exc).__name__}: {exc}"[:300]
        log.error("[%s] %s %s failed to prepare: %s", self.id, kind, name, detail)
        count = self.mgr.note_plugin_error(kind, name, detail, self.id)
        self.plugin_error_count += 1
        self.emit("session.plugin_error", kind=kind, name=name, preset=preset, phase="prepare", action="rejected",
                  detail=detail, count=count, **({"slot": slot} if slot else {}))

    def _retire(self, *objs: Any) -> None:
        for obj in objs:
            if obj is not None:
                self.engine.submit(Retire(obj))

    def retire(self, obj: Any) -> None:
        self._retire(obj)

    def pts_now(self) -> float:
        return self._pts_now()

    def pixels_ratio(self) -> float:
        """This session's pixels over 4K's (bench costs are 4K ms)."""
        return (self.profile.w * self.profile.h) / (3840 * 2160)

    def trip_budget_4k(self) -> float:
        """The GPU guard's per-plug-in budget for this session, in 4K-equivalent ms (harness costs are 4K)."""
        return trip_budget_ms(self.profile.fps) / max(1e-6, self.pixels_ratio())

    def auto_ok(self, kind: str, plugin: Optional[str]) -> bool:
        """May the directors pick this plug-in on their own?  (the vetted pool; manual cues may pick anything)  The
        gallery only where this screen's bucket has pictures (none: it draws black)."""
        if kind == "source" and plugin == "gallery":
            try:
                from .plugins.sources.gallery import has_pictures
                if not has_pictures(self.screen):
                    return False
            except Exception:                            # noqa: BLE001 - can't tell: as before
                pass
        return self.mgr.auto_ok(kind, plugin, self.gpu, self.trip_budget_4k())

    # -- room-level direction (rooms.py): one director per room, the room's other screens follow it ----------
    def room_leader(self) -> Optional["Session"]:
        """The session whose director decides for this one's room (itself when it leads); None: not in a room."""
        if not self.room or self.director.auto is None or self.exited:
            return None
        return self.mgr.room_leader(self.room)

    def following(self) -> Optional["Session"]:
        ld = self.room_leader()
        return ld if ld is not None and ld is not self else None

    def room_peers(self) -> list["Session"]:
        if not self.room or self.director.auto is None or self.exited:
            return []
        return [s for s in rooms.members(self.mgr.sessions.values(), self.room) if s is not self]

    def followers(self) -> list["Session"]:
        return self.room_peers() if self.room_leader() is self else []

    ROOM_OK_S = 5.0

    def rate_weight(self, kind: str, plugin: Optional[str]) -> float:
        """The directors' rating weight for a plug-in: the owner's stars (ratings.py), times the Throttle GPU switch's
        weight for one that is heavy on any GPU of this screen's room (throttle.py; 1.0 while the switch is off).
        The room's GPUs are kept ROOM_OK_S (a pick asks this for every candidate)."""
        w = self.mgr.rating_weight(kind, plugin)
        th = getattr(self.mgr, "throttle", None)
        if th is None or not th.on or not plugin or w == 0.0:
            return w
        now = time.monotonic()
        memo = getattr(self, "_room_gpus", None)
        if memo is None or now - memo[0] >= self.ROOM_OK_S:
            memo = self._room_gpus = (now, frozenset(g for g in [self.gpu] + [p.gpu for p in self.room_peers()]
                                                      if g is not None))
        return w * self.mgr.throttle_weight(kind, plugin, memo[1], self.pixels_ratio())

    def cost_weight(self, kind: str, plugin: Optional[str]) -> float:
        """The director's weight for a plug-in's measured cost on every GPU of this screen's room (the worst):
        SessionManager.cost_weight.  Kept ROOM_OK_S per plug-in (a pick asks it for every transition)."""
        if kind not in ("transition", "scene") or not plugin:
            return 1.0
        now = time.monotonic()
        memo = getattr(self, "_cost_memo", None)
        if memo is None or now - memo[0] >= self.ROOM_OK_S:
            memo = self._cost_memo = (now, {})
        w = memo[1].get((kind, plugin))
        if w is None:
            gpus = {g for g in [self.gpu] + [p.gpu for p in self.room_peers()] if g is not None}
            if kind == "scene":                          # plugin: the scene preset's name
                w = min([self.mgr.scene_weight_on(plugin, g, self.pixels_ratio()) for g in gpus] or [1.0])
            else:
                w = min([self.mgr.cost_weight(kind, plugin, g, self.pixels_ratio()) for g in gpus] or [1.0])
            memo[1][(kind, plugin)] = w
        return w

    def room_ok(self, kind: str, plugin: Optional[str]) -> bool:
        """The directors' vetted pool: what every screen in the room may show.  Kept ROOM_OK_S per plug-in (a pick
        asks it for each of ~660 presets, and each answer reads every peer's vetting and calibration: 1 Dec, the
        control loop held 90-120 ms at a refill while it relays the TVs' media)."""
        now = time.monotonic()
        memo = getattr(self, "_room_ok_memo", None)
        if memo is None or now - memo[0] >= self.ROOM_OK_S:
            memo = self._room_ok_memo = (now, {})
        k = (kind, plugin)
        ok = memo[1].get(k)
        if ok is None:
            ok = memo[1][k] = self.auto_ok(kind, plugin) and all(p.auto_ok(kind, plugin) for p in self.room_peers())
        return ok

    def room_status(self) -> Optional[dict]:
        if not self.room:
            return None
        ld = self.room_leader()
        return {"id": self.room, "role": "solo" if ld is None else "leader" if ld is self else "follower",
                "leader": None if ld is None else ld.screen,
                "screens": [s.screen for s in rooms.members(self.mgr.sessions.values(), self.room)]}

    def _room_prepare(self, pk: dict) -> None:
        """Leader: the next pick is prepared here, so prepare it on the followers too."""
        for f in self.followers():
            f.follow_prepare(pk["spec"], getattr(pk["trans"], "frozen_spec", None) or pk["trans_spec"])

    async def _room_ready(self) -> None:
        """Leader: wait (at most READY_S) for the followers' copies of the pick, so the screens cut together."""
        tasks = [f._follow_prep for f in self.followers() if f._follow_prep is not None]
        if tasks:
            await asyncio.wait(tasks, timeout=rooms.READY_S)

    def _room_go(self, cue: dict) -> None:
        """Leader: an auto cue just started here; the followers cut to the same scene.  With the ensemble, at the
        room's moment (the leader's base photon time, before its own stagger) + each follower's own stagger.  A
        follower held on its scene (its director off) stays on it, unless a person pressed Next for the room."""
        for f in self.followers():
            if not f.director.enabled and cue.get("reason") != "next":
                continue
            f.follow_cue(cue["spec"], getattr(cue["trans"], "frozen_spec", None) or cue["trans_spec"], cue["at"],
                         f"{self.screen}: {cue.get('detail') or cue['scene']}",
                         cue.get("photon_base", cue.get("photon_at")), stagger=self._stagger_ok(cue),
                         room_t0=cue.get("room_t0"))

    def _stagger_ok(self, cue: dict) -> bool:
        """An auto cue the ensemble may stagger across the room (rooms.UNSTAGGERED and person-made cues never are;
        a room follow only when the leader's was)."""
        if cue["cause"] != "auto" or cue.get("stagger") is False:
            return False
        if cue.get("reason") == "room":
            return cue.get("stagger") is True
        return cue.get("reason") not in rooms.UNSTAGGERED

    def _ens_now(self, now: float) -> Optional[dict]:
        """show_service's room.direction.ensemble while the direction is fresh, else None (unison)."""
        e = (self.mgr.room_direction_now(now, self) or {}).get("ensemble")
        return e if isinstance(e, dict) else None

    def _cue_stagger(self, cue: dict, now: float, ref_photon: float) -> float:
        """This screen's stagger (s) for a cue whose room moment is at ``ref_photon``; 0: today's path."""
        if not self._stagger_ok(cue):
            return 0.0
        ens = self._ens_now(now)
        if ens is None:
            return 0.0
        g = self.mgr.music_grid(now)
        return rooms.stagger_s(ens, self.screen, g[1] if g is not None else None, ref_photon)

    async def _prepare_like(self, spec: SceneSpec, trans_spec: TransitionSpec) -> dict:
        """The leader's scene and transition, prepared on this session's GPU (with its own fit)."""
        ld = self.following()                      # (a held leader's scene comes as it is set there)
        held = ld is not None and not ld.director.enabled
        mine = self._fit(self.mgr.presets.resolve_scene(rooms.room_body(spec, self.mgr.presets if held else None)), False)
        src = await self._make_scene(mine)
        try:
            trans = await self._transition_ready(trans_spec)
        except Exception:
            try:
                trans_spec, trans = self.t_in, await self._transition_ready(self.t_in)
            except Exception:
                self._retire(src)
                raise
        return {"want": (spec.name, trans_spec.name), "spec": mine, "src": src, "trans_spec": trans_spec,
                "trans": trans}

    def follow_prepare(self, spec: SceneSpec, trans_spec: TransitionSpec) -> None:
        if self.exited or self.state not in LIVE_STATES:
            return
        want = (spec.name, trans_spec.name)
        if self._follow_want == want and (self._follow_prep is not None or self.follow_pick is not None):
            return
        self._follow_gen += 1
        self._follow_want = want
        self._follow_prep = asyncio.create_task(self._follow_prepare(self._follow_gen, spec, trans_spec))

    async def _follow_prepare(self, gen: int, spec: SceneSpec, trans_spec: TransitionSpec) -> None:
        epoch = self._epoch
        try:
            pk = await self._prepare_like(spec, trans_spec)
            pk["want"] = (spec.name, trans_spec.name)
        except Exception as e:
            log.warning("[%s] room: preparing the leader's pick %s failed: %s", self.id, spec.name,
                        getattr(e, "detail", None) or f"{type(e).__name__}: {e}")
            return
        finally:
            if gen == self._follow_gen:
                self._follow_prep = None
        if gen != self._follow_gen or self._epoch != epoch or self.state not in LIVE_STATES:
            self._retire(pk["src"], pk["trans"])
            return
        old, self.follow_pick = self.follow_pick, pk
        if old is not None:
            self._retire(old["src"], old["trans"])

    def _drop_follow(self) -> None:
        self._follow_gen += 1
        self._follow_want = None
        if self.follow_pick is not None:
            pk, self.follow_pick = self.follow_pick, None
            self._retire(pk["src"], pk["trans"])

    def follow_cue(self, spec: SceneSpec, trans_spec: TransitionSpec, at: str, detail: str,
                   photon_at: Optional[float] = None, stagger: bool = False,
                   room_t0: Optional[float] = None) -> None:
        """``photon_at``: the leader's glass time for the cut, so every screen lands on the same beat (its own
        lead subtracted here), not each on its own next beat.  ``stagger``: the ensemble's stagger for this screen
        applies (the leader's cue was a staggered kind; ``photon_at`` is then the room's moment, before any).
        ``room_t0``: the room's moment the scene's clock runs from (the leader's; docs/ENSEMBLE.md §8.9)."""
        if self.exited or self.state not in LIVE_STATES:
            return
        asyncio.create_task(self._follow_cue(spec, trans_spec, at, detail, photon_at, stagger, room_t0))

    async def _follow_cue(self, spec: SceneSpec, trans_spec: TransitionSpec, at: str, detail: str,
                          photon_at: Optional[float] = None, stagger: bool = False,
                          room_t0: Optional[float] = None) -> None:
        want = (spec.name, trans_spec.name)
        epoch = self._epoch
        try:
            if self._follow_prep is not None and self._follow_want == want:
                await asyncio.wait([self._follow_prep], timeout=rooms.READY_S * 2)
            pk, self.follow_pick = self.follow_pick, None
            if pk is not None and pk["want"] != want:
                self._retire(pk["src"], pk["trans"])
                pk = None
            self._follow_gen += 1                       # a copy still being prepared is dropped when it lands
            self._follow_want = None
            if pk is None:
                pk = await self._prepare_like(spec, trans_spec)
            async with self.lock:
                if self._epoch != epoch or self.state not in LIVE_STATES or self.following() is None:
                    self._retire(pk["src"], pk["trans"])
                    return
                cue = self._new_cue("auto", pk["spec"], pk["trans_spec"], pk["src"], pk["trans"], at, "room", detail,
                                    photon_at=photon_at)
                cue["stagger"] = stagger
                cue["room_t0"] = room_t0
                if self._dispatch(cue) != "skipped":
                    self.scene_spec = pk["spec"]
        except Exception as e:
            log.warning("[%s] room: following %s failed: %s", self.id, spec.name,
                        getattr(e, "detail", None) or f"{type(e).__name__}: {e}")

    def _room_direction(self, cause: str) -> None:
        """Leader: its effective direction just changed; the followers take it."""
        for f in self.followers():
            f._apply_direction(cause)

    def fx_source(self) -> Optional["Session"]:
        """The session whose auto effects this one mirrors, or None when it directs its own: a screen that set its
        effects for itself (``own`` fx) does; the room's effects come from the leader, or, when the leader set its
        own, from the first other screen that didn't.  With the ensemble, a screen whose part has role ``lead`` is
        the room's source (rooms.fx_source)."""
        if "fx" in self.own or not self.room or self.director.auto is None or self.exited:
            return None
        ld = self.room_leader()
        if ld is None:
            return None
        leads = self._ens_leads()
        if not leads and "fx" not in ld.own:
            return None if ld is self else ld
        return rooms.fx_source(self, ld, rooms.members(self.mgr.sessions.values(), self.room), leads)

    def _ens_leads(self) -> list:
        """The screens the ensemble names ``lead`` at this screen's photon time ([] without an ensemble)."""
        now = time.monotonic()
        ens = self._ens_now(now)
        return [] if ens is None else ensemble.lead_screens(ens, (now + self.sampler.lead) * 1000.0)

    def _fx_mirror(self, want: list) -> list:
        """This screen's share of its source's auto effects: the first round(n x fx_density) (ensemble.fx_trim)."""
        lv = self._ens_lv
        return want if lv is None else ensemble.fx_trim(want, lv["fx_density"])

    def _room_fx(self) -> None:
        """This screen's auto FX just moved: the screens mirroring it follow."""
        want = [p for _, p in rooms.auto_fx(self.fx.stack)]
        levels = rooms.auto_fx_levels(self.fx.stack)
        for f in self.room_peers():
            if f.fx_source() is self:
                f.follow_fx(f._fx_mirror(want), self.fx_director.fade_s(), "room", levels)

    def follow_fx(self, want: list, fade_s: float, why: str, levels: Optional[dict] = None) -> None:
        # levels: the source's level per preset, so a mirrored effect plays as strong as the leader's (23 Oct: the
        # follower took every effect at 1.0 while the leader's director had set 0.35, so north looked far wilder)
        self._fx_want = (list(want), fade_s, why, dict(levels or {}))
        if self._fx_task is None and self.state == "live" and not self.exited:
            self._fx_task = asyncio.create_task(self._follow_fx())

    async def _follow_fx(self) -> None:
        """Move this screen's auto effects to the leader's, one add / remove / swap at a time."""
        try:
            for _ in range(8):
                if self._fx_want is None:
                    break
                want, fade_s, why, levels = self._fx_want
                add, remove = rooms.fx_step(rooms.auto_fx(self.fx.stack), want)
                if add is None and remove is None:
                    self._fx_want = None
                    if rooms.fx_level_drift(self.fx.stack, levels):
                        await self.fx.auto_levels(levels, fade_s, f"{why}: levels")
                    break
                op = "swap" if add and remove else "add" if add else "remove"
                res = await self.fx.auto_move(FxMove(op, add, remove, f"{why}: {op} {add or remove}",
                                                     level=levels.get(add, 1.0) if add else 1.0), fade_s)
                if res is None:
                    break
                if add and res.get("rejected"):          # cannot run here: leave it out on this screen
                    want.remove(add)
        except Exception:
            log.exception("[%s] room: mirroring the leader's effects failed", self.id)
        finally:
            self._fx_task = None

    def _follow_tick(self, now: float, ld: "Session") -> None:
        """Follower: catch up with a (new) leader's scene once, and keep the auto effects equal to its."""
        if self.state != "live" or self.exited:
            return
        if self._room_synced != ld.id and not self.inflight and self.pending is None:
            self._room_synced = ld.id
            if self.director.enabled and ld.current_spec is not None and ld.current_name != self.current_name \
                    and ld.scene_cause in ("go", "auto") and ld.state == "live":
                self.follow_cue(ld.current_spec, self.t_in, "now", f"joined {ld.screen}", room_t0=ld.scene_t0)
        self._fx_follow(now)

    def _fx_follow(self, now: float) -> None:
        """Direct this screen's effects, or keep them equal to its source's (fx_source: the leader's, or the
        ensemble's lead screen's, trimmed to this screen's fx_density)."""
        src = self.fx_source()
        if src is None:                             # its own effects (or the room's, from here): direct them
            self._fx_tick(now)
            return
        self.fx_director.arm(False, now)            # mirroring: its own director rests (and re-arms when it leads)
        if now - self._fx_check_t >= rooms.FX_SYNC_S and self._fx_task is None and src._fx_task is None:
            self._fx_check_t = now
            want = self._fx_mirror([p for _, p in rooms.auto_fx(src.fx.stack)])
            levels = rooms.auto_fx_levels(src.fx.stack)
            if rooms.fx_step(rooms.auto_fx(self.fx.stack), want) != (None, None) \
                    or rooms.fx_level_drift(self.fx.stack, levels):
                self.follow_fx(want, src.fx_director.fade_s(), "room", levels)

    def _fit(self, spec: SceneSpec, explicit: bool) -> SceneSpec:
        return self.mgr.fit_scene(spec, self.gpu, self.pixels_ratio(), explicit)

    def fx_auto_status(self) -> dict:
        return (self.fx_source() or self).fx_director.status(time.monotonic())    # the director choosing them

    def _pts_now(self) -> float:
        return getattr(self.engine, "frames", 0) / self.profile.fps

    def _pts_at(self, t_mono: Optional[float]) -> float:
        dt_s = 0.0 if t_mono is None else max(0.0, t_mono - time.monotonic())
        return round(self._pts_now() + dt_s, 3)

    # -- lifecycle -----------------------------------------------------------------
    def _frame_hook(self, now: float) -> None:
        """Render thread, once per rendered frame: the modulation clock, then the sound view at photon time."""
        self.runtime.begin_frame(now)
        if self.sound is not None:
            self.sound.update(now + self.sampler.lead)

    def _alloc_sound(self) -> None:
        ctx = getattr(self.engine, "ctx", None)
        if self.sound is not None and ctx is not None and not getattr(self.engine, "remote", False):   # a worker: its own
            with ctx.device:
                self.sound.alloc(ctx.cp)

    async def start(self, anchor: ImageSource) -> None:
        await self._run(self.engine.create_context)
        await self._run(self._alloc_sound)
        if getattr(self.engine, "ctx", None) is not None: self.engine.ctx.screen = self.screen  # for live_art
        if hasattr(self.engine, "warm"):    # compile/load the usual transitions once per GPU (R20); usually done at start
            await self.mgr.ensure_warm(self.gpu, lambda: self._run(self.engine.warm, self.mgr.warm_plugins))
        anchor = await self._prepare(anchor)
        self.pending_scene = await self._make_scene(self.scene_spec)
        await self._run(self.engine.start, anchor)

    async def go(self) -> dict:
        async with self.lock:
            self._require("holding")
            trans = await self._transition_ready(self.t_in, mapped=False)
            if self.state != "holding":
                self._retire(trans)
                self._require("holding")
            tid = self.next_tid()
            self.in_tid = tid
            src, self.pending_scene = self.pending_scene, None
            self.current_scene = src
            self.current_name = self.scene_spec.name
            self.current_spec = self.scene_spec
            cue_id = self.next_cue_id()
            self.cue_info[tid] = {"cue_id": cue_id, "cause": "go", "scene": self.scene_spec.name,
                                  "transition": self.t_in.name}
            self.inflight[tid] = {"cue_id": cue_id, "cause": "go"}
            self.set_state("entering")
            self.engine.submit(StartTransition("in", tid, src, trans, clock=self._go_clock()))
            self.director.note_cue(self.scene_spec.name, self.t_in.name, self.sampler.snapshot())
            self.scene_cause = "go"
            return {"cue_id": cue_id, "duration_s": trans.duration_s}

    def _go_clock(self) -> Optional[float]:
        """go in a room: the first scene's clock (docs/ENSEMBLE.md §8.9) runs from the room's moment for it: the
        leader's while it shows this scene already (a screen joining the room's scene), else this go's own glass
        time.  None outside a room (stream time, as before)."""
        ld = self.room_leader()
        if ld is None:
            self.scene_t0 = None
            return None
        lead = self.sampler.lead
        rt0 = ld.scene_t0 if ld is not self and ld.current_name == self.scene_spec.name else None
        self.scene_t0 = rt0 = time.monotonic() + lead if rt0 is None else rt0
        return rt0 - lead

    def _patched_spec(self, body: dict) -> SceneSpec:
        """The scene spec a PATCH asks for, from the current one (raises ParamError)."""
        spec = self.scene_spec
        if body.get("scene") is not None:
            spec = self.mgr.presets.resolve_scene(body["scene"])
            spec = self._fit(spec, sets_render_scale(body["scene"]) or sets_render_scale(body))
        if body.get("params") is not None:
            props = self._scene_props(spec)
            plain, bindings = split_bindings(props, body["params"], spec.bindings,
                                             self.mgr.presets.scene_restore(spec))
            params = release_buttons(props, validate_params(props, plain, base=spec.params))
            spec = SceneSpec(spec.source, params, spec.preset, spec.label, bindings)
        return spec

    def _scene_props(self, spec: SceneSpec) -> dict:
        """The params this scene takes: its plug-in's and its preset's own settings."""
        return self.mgr.presets.scene_props(spec.preset, self.mgr.registry.source(spec.source))

    def _presses(self, spec: SceneSpec, params: dict) -> dict:
        """The buttons a PATCH's params press ({name: True}): sent to the scene once, never kept in a spec."""
        props = self._scene_props(spec)
        return {k: True for k, v in params.items() if v is True and is_button(props.get(k) or {})}

    async def patch(self, body: dict) -> None:
        if "hud" in body:                          # the details panel: its own branch, this screen only
            v = body["hud"]
            if not isinstance(v, bool) and v != "fps":
                raise ParamError("bad_request", "hud must be true, false or \"fps\"")
            if self.state in ("ended", "failed"):
                raise SessionError(409, "bad_state", f"session is {self.state}")
            self.hud_wanted = v
            HUD_FPS[self.screen] = v == "fps"          # the FPS badge stays on for this screen's next sessions
            self._hud_t = -1e9
            self._hud_sync(time.monotonic())
            body = {k: x for k, x in body.items() if k != "hud"}
            if not body:
                return
        unknown = set(body) - {"scene", "params", "transition", "scope", *LOOK_FIELDS}
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        scope = body.get("scope", "room")
        if scope not in LOOK_SCOPES:
            raise ParamError("bad_scope", f"scope must be one of {list(LOOK_SCOPES)}")
        body = {k: v for k, v in body.items() if k != "scope"}
        look = self._parse_look(body)             # validated before anything changes (400)
        if not {"scene", "params", "transition"} & set(body):
            # direction / palette / auto / beat_follow only: every non-terminal state (R12)
            if self.state in ("ended", "failed"):
                raise SessionError(409, "bad_state", f"session is {self.state}")
            self._apply_look(look, scope)
            return
        self._require("holding", *LIVE_STATES)
        spec = self._patched_spec(body)           # validated before anything changes (400)
        trans_spec = self.mgr.presets.resolve_transition(body["transition"]) if body.get("transition") \
            else self.t_in
        new_scene = body.get("scene") is not None
        # In holding the scene is not on screen yet, so new params rebuild it: a live edit would only start
        # easing (from the old values) after go, e.g. morphing a fractal's c through other Julia sets
        # during the in transition.
        if self.state == "holding" and (new_scene or body.get("params") is not None):
            # Decided and prepared under the session lock (R5 does not apply: exit is a 409 in holding), so a
            # go that arrives meanwhile waits and starts the rebuilt scene, and PATCHes apply one on another.
            async with self.lock:
                if self.state == "holding":
                    spec = self._patched_spec(body)            # on top of any PATCH that ran while we waited
                    src = await self._make_scene(spec)
                    if self.state != "holding":                # e.g. failed while preparing
                        self._retire(src)
                        raise SessionError(409, "bad_state", f"session is {self.state}")
                    old, self.pending_scene = self.pending_scene, src
                    self._retire(old)
                    self.scene_spec = spec
                    self._apply_look(look)
                    return
            # a go won the lock while this PATCH waited: it is an entering/live PATCH from here on
            self._require(*LIVE_STATES)
            spec = self._patched_spec(body)
        if new_scene:
            # entering/live: prepared outside the session lock, so an exit never waits behind it (R5)
            epoch = self._epoch
            self._asked_n += 1
            asked, dip, cover_as = self._asked_n, self._dips(spec), None
            try:
                if dip:
                    cover_as = await self._go_dark(spec, trans_spec if body.get("transition") else None)
                src = await self._make_scene(spec)
                trans = await self._transition_ready(trans_spec)
            except BaseException as e:
                if self._dip_open and asked == self._asked_n and not self._undipping:
                    asyncio.create_task(self._undip(asked, f"{spec.name} could not be shown ({type(e).__name__})"))
                raise
            async with self.lock:
                if self._epoch != epoch or self.state not in LIVE_STATES:   # e.g. exited or failed
                    self._retire(src, trans)
                    raise SessionError(409, "bad_state", f"session is {self.state}")
                cue = self._new_cue("patch", spec, trans_spec, src, trans, "now")
                cue["dip"], cue["cover"] = dip, cover_as
                if dip and asked != self._asked_n:      # another was asked for while this one was being built
                    self._retire(src, trans)
                    self._cue_event("skipped", cue, why="another scene was asked for since")
                    return
                self.scene_spec = spec
                self._dispatch(cue)
        else:
            if body.get("params") is not None and self.current_scene is not None:
                self.engine.submit(UpdateParams(self.current_scene, {**spec.params, **self._presses(spec, body["params"])},
                                                bindings=spec.bindings))
                cur = self.current_spec              # what _recover brings back: this scene, as it is set now (not
                if cur is not None and (cur.name, cur.source) == (spec.name, spec.source):  # while a cue waits for another)
                    self.current_spec = dataclasses.replace(cur, params=spec.params, bindings=spec.bindings)
            self.scene_spec = spec
        self._apply_look(look)

    async def exit(self, body: dict) -> dict:
        unknown = set(body) - {"target", "transition"}
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        if "target" not in body:
            raise ParamError("bad_request", "exit needs a target")
        png, rgb = decode_still(body["target"], "target")
        trans_spec = self.mgr.presets.resolve_transition(body["transition"]) if body.get("transition") \
            else self.t_out
        exit_states = ("entering", "live", "exiting", "held")
        # 'held' is accepted too (additive): a new target from the hold re-runs the out transition
        self._require(*exit_states)
        target = await self.decode(png, rgb)   # a bad PNG is a 400 before anything changes
        self._require(*exit_states)
        self._cancel_for_exit()                # accepted: pending cues and the director stop here (R5)
        async with self.lock:
            self._require(*exit_states)
            target = await self._prepare(target)
            trans = await self._transition_ready(trans_spec, mapped=False)
            if self.state not in exit_states:
                self._retire(target, trans)
                raise SessionError(409, "bad_state", f"session is {self.state}")
            tid = self.next_tid()
            self.exit_tid = tid
            self.hold_pts = None
            cue_id = self.next_cue_id()
            self.cue_info[tid] = {"cue_id": cue_id, "cause": "exit", "transition": trans_spec.name}
            self.set_state("exiting")
            self.engine.submit(StartTransition("out", tid, target, trans))
            return {"cue_id": cue_id, "duration_s": trans.duration_s}

    def _cancel_for_exit(self) -> None:
        self._epoch += 1
        self.exited = True
        self.fx.cancel_for_exit()
        self.fx_director.arm(False, time.monotonic())
        if self.director.arm(False):
            self._emit_director()
        if self.pending is not None:
            p, self.pending = self.pending, None
            self._retire(p["src"], p["trans"])
            self._cue_event("cancelled", p, reason="exit")
        if self.prepared_pick is not None:
            pk, self.prepared_pick = self.prepared_pick, None
            self._retire(pk["src"], pk["trans"])
        self._drop_follow()

    async def end(self, reason: str, detail: Optional[str] = None) -> None:
        if self.state == "ended":
            return
        self.end_reason = reason
        self.ended_at = time.monotonic()
        self._epoch += 1
        self.set_state("ended")
        self.emit("session.ended", reason=reason, **({"detail": detail} if detail else {}))
        self.media.end()
        pending, self.pending_scene = self.pending_scene, None
        leftovers = []
        if self.pending is not None:
            leftovers += [self.pending["src"], self.pending["trans"]]
            self.pending = None
        if self.prepared_pick is not None:
            leftovers += [self.prepared_pick["src"], self.prepared_pick["trans"]]
            self.prepared_pick = None
        if self.follow_pick is not None:
            leftovers += [self.follow_pick["src"], self.follow_pick["trans"]]
            self.follow_pick = None
        self._follow_gen += 1
        await self._run(self.engine.stop)
        for obj in [pending, *leftovers]:
            if obj is not None:
                try:
                    obj.close()
                except Exception:
                    pass

    # -- cue (LIVE_V1 1.1 §1.6; review R3-R10) ---------------------------------------
    def _new_cue(self, cause: str, spec: SceneSpec, trans_spec: TransitionSpec, src: Any, trans: Any, at: str,
                 reason: Optional[str] = None, detail: Optional[str] = None, source: Optional[str] = None,
                 photon_at: Optional[float] = None) -> dict:
        """``photon_at``: when the change should reach the glass (monotonic s, acoustic): the leader's, so a room's
        screens cut on the same beat, or a room.event's time (G9)."""
        return {"cue_id": self.next_cue_id(), "cause": cause, "reason": reason, "detail": detail,
                "source": source, "scene": spec.name, "transition": trans_spec.name, "spec": spec, "src": src,
                "trans": trans, "trans_spec": trans_spec, "at": at, "fallback": None, "at_pts": None,
                "duration_s": trans.duration_s, "photon_at": photon_at}

    def _cue_event(self, phase: str, cue: dict, **extra) -> None:
        fields = {k: cue[k] for k in ("cause", "reason", "source", "scene", "transition", "at", "fallback",
                                      "at_pts", "detail") if cue.get(k) is not None}
        self.emit("session.cue", cue_id=cue["cue_id"], phase=phase, **{**fields, **extra})

    def _dispatch(self, cue: dict) -> str:
        """Start a scene cue now (or on its beat), or park it in the pending slot (R6).  Loop thread, no awaits.
        -> "scheduled" | "pending" | "skipped"."""
        if len(self.inflight) >= MAX_SCENE_TRANSITIONS:
            if self.pending is not None:
                if cue["cause"] == "auto" and self.pending["cause"] != "auto":   # never replaces a manual one
                    self._retire(cue["src"], cue["trans"])
                    self._cue_event("skipped", cue, why="a manual cue is pending")
                    return "skipped"
                old, self.pending = self.pending, None
                self._retire(old["src"], old["trans"])
                self._cue_event("cancelled", old, reason="replaced")
            ends = sorted(i.get("end_pts") or self._pts_now() for i in self.inflight.values())
            cue["at_pts"] = round(ends[0], 3) if ends else None
            self.pending = cue
            self._cue_event("scheduled", cue, pending=True)
            return "pending"
        self._submit(cue)
        return "scheduled"

    def _submit(self, cue: dict) -> None:
        now = time.monotonic()
        at_mono = None
        lead = self.sampler.lead
        pa = cue.get("photon_at")
        if pa is not None and pa - lead > now + BEAT_MARGIN_S:   # the leader's beat / the event's time, if still ahead
            at_mono = pa - lead
        elif cue["at"] == "bar":
            t = self._next_downbeat(now)
            if t is not None:
                at_mono = t - lead
            else:
                cue["at"], cue["fallback"] = "beat", "no_bar"
        if at_mono is None and cue["at"] == "beat":
            grid = self._beat_grid(now)
            if grid is None:
                cue["at"], cue["fallback"] = "now", "no_beat"
            else:                 # the next predicted beat that can still land on glass on time
                anchor, period = grid
                lead = self.sampler.lead
                k = math.ceil((now + lead + BEAT_MARGIN_S - anchor) / period)
                at_mono = anchor + k * period - lead
        st = self._cue_stagger(cue, now, pa if pa is not None else (now if at_mono is None else at_mono) + lead)
        if st > 0.0:              # the ensemble (docs/ENSEMBLE.md §8.4): the room's moment + this screen's stagger
            base = pa if pa is not None and pa + st - lead > now + BEAT_MARGIN_S else \
                None if at_mono is None else at_mono + lead
            cue["photon_base"], cue["stagger_s"] = base, round(st, 3)
            at_mono = (now if base is None else base - lead) + st
        cue["photon_at"] = None if at_mono is None else at_mono + lead
        # one picture by design (docs/ENSEMBLE.md §8.9): a room cut's scene runs its clock from the room's moment (the
        # leader's base photon time, before any stagger, or its glass time for an immediate cut; a follower takes the
        # leader's), so every screen draws the same scene time at the same photon time
        rt0 = cue.get("room_t0")
        if rt0 is None and cue["cause"] == "auto" and self.room_leader() is not None:
            rt0 = cue.get("photon_base") if st > 0.0 else cue["photon_at"]
            rt0 = cue["room_t0"] = now + lead if rt0 is None else rt0
        self.scene_t0 = rt0
        tid = self.next_tid()
        cue["tid"] = tid
        cue["at_pts"] = self._pts_at(at_mono)
        dip = bool(cue.get("dip")) or self._dips(cue["spec"])
        if dip:
            name, down, up = cue.get("cover") or ("through-black", DIP_OUT_S, DIP_UP_S)
            cue["transition"], cue["duration_s"] = name, down + DIP_SETTLE_S[0] + up
        cue["end_pts"] = cue["at_pts"] + cue["duration_s"]
        self.cue_info[tid] = {k: cue[k] for k in ("cue_id", "cause", "reason", "source", "scene", "transition",
                                                    "detail") if cue.get(k) is not None}
        self.inflight[tid] = cue
        self._dip_open = False
        if self.current_spec is not None and self.current_spec.name != cue["scene"]:
            self.prev_spec = self.current_spec
        self.current_spec = cue["spec"]
        self.current_scene = cue["src"]
        self.current_name = cue["scene"]
        self.engine.submit(StartTransition("scene", tid, cue["src"], cue["trans"], at_mono=at_mono,
                                           clock=None if rt0 is None else rt0 - lead, dip=dip))
        self._cue_event("scheduled", cue)
        self.director.note_cue(cue["scene"], cue["transition"], self.sampler.snapshot())
        if cue["cause"] != "auto" and self.director.dwell_start is not None:
            self.director.scene_done(now)     # a hand-picked scene gets a full dwell (again from its transition's done)
        self.last_cue = {k: cue.get(k) for k in ("cue_id", "cause", "reason", "detail", "scene", "transition", "at",
                                                 "fallback", "at_pts", "duration_s")}
        self.director.last = self.last_cue if cue["cause"] == "auto" else self.director.last
        self.scene_cause = cue["cause"]
        self._note_shown(cue, now if at_mono is None else max(now, at_mono))
        if cue["cause"] == "auto" and cue.get("reason") != "room" and self.room_leader() is self:
            self._room_go(cue)

    def _note_shown(self, cue: dict, t: float) -> None:
        """The scene now going up, for the room's taste (taste.py: a quick Next is a skip, Keep this look a keep) and
        the variant chain (VARIANT_CHAIN_MAX): songs running on one plug-in, counted when a scene the director put up
        lands in a new song (mgr.track_n); a scene from another plug-in, or one a person or a mode put up, starts it
        again.  fade-dark's black between songs is neither."""
        if cue["scene"] == DARK_SCENE:
            return
        src = cue["spec"].source
        self._shown = {"scene": cue["scene"], "plugin": src, "cause": cue["cause"], "t": t, "held_s": 0.0,
                       "kept": False, "tick": None}
        tn = getattr(self.mgr, "track_n", 0)
        ch = self._variant_chain
        if cue["cause"] == "auto" and ch is not None and ch["plugin"] == src:
            if tn != ch["track"]:
                ch["songs"], ch["track"] = ch["songs"] + 1, tn
        else:
            self._variant_chain = {"plugin": src, "songs": 1, "track": tn}

    def _taste_tick(self, now: float) -> None:
        """Keep this look (the room's hold) on a scene the director picked, KEEP_S in all on this showing: a keep."""
        sh = self._shown
        if sh is None or sh["cause"] != "auto" or sh["kept"]:
            return
        last, sh["tick"] = sh["tick"], now
        if last is None or now < sh["t"] or not self.mgr.room_hold(now):
            return
        sh["held_s"] += min(1.0, max(0.0, now - last))
        if sh["held_s"] >= KEEP_S:
            sh["kept"] = True
            self.mgr.taste_signal("keep", sh["plugin"], self.direction_effective, sh["scene"])

    def good(self, body: Optional[dict] = None) -> dict:
        """POST /good, a person's "This is good" (taste.py; owner, 29 Oct): the scene on screen (its plug-in and its
        preset), each effect on the bus and each scene + effect pair come up more often.  Nothing changes on screen.
        ``body``: {"scene": a scene spec, "effects": [effect presets]} names what the person was looking at, so a
        press lands on that even when the screen has moved on since (owner, 27 Nov: "you advance the scene before you
        get to the score ... and end up rating the wrong thing"); {"undo": true} takes the press back."""
        body = body or {}
        signal = "ungood" if body.get("undo") else "good"
        d, sig = self.direction_effective, self.mgr.taste_signal
        if body.get("scene"):
            spec = self.mgr.presets.resolve_scene(body["scene"])            # 400 when unknown
            effects = [str(x) for x in (body.get("effects") or []) if x][:8]
        else:
            self._require("live")
            spec = self.scene_spec
            if spec is None or spec.name == DARK_SCENE:
                raise SessionError(409, "nothing_on_screen", "no scene on screen just now")
            effects = [st.spec.name for st in self.fx.stack if not st.bypass and st.origin != GESTURE]
        sig(signal, spec.source, d, spec.name)
        sig(signal, scene_key(spec.name), d, spec.name)
        for fx in effects:
            sig(signal, fx_key(fx), d, spec.name)
            sig(signal, pair_key(spec.name, fx), d, spec.name)
        return {"session": self.id, "scene": spec.name, "effects": effects, "undo": signal == "ungood"}

    def _taste_skip(self, source: Optional[str]) -> None:
        """A person's Next on a scene the director picked, under SKIP_S on screen: a skip for its plug-in."""
        sh = self._shown
        if source in NOT_PEOPLE or sh is None or sh["cause"] != "auto":
            return
        if time.monotonic() - sh["t"] < SKIP_S:
            self.mgr.taste_signal("skip", sh["plugin"], self.direction_effective, sh["scene"])

    def _release_pending(self) -> None:
        if self.pending is None or len(self.inflight) >= MAX_SCENE_TRANSITIONS:
            return
        cue, self.pending = self.pending, None
        if self.state not in LIVE_STATES or self.exited:
            self._retire(cue["src"], cue["trans"])
            self._cue_event("cancelled", cue, reason="exit")
            return
        self._submit(cue)

    def _take_prepared(self) -> Optional[dict]:
        pk, self.prepared_pick = self.prepared_pick, None
        if pk is not None and (pk["scene"] == self.current_name          # stale: the screen moved on by hand
                               or not self._is_head(pk)                  # Up next was edited meanwhile
                               or (pk.get("origin") != "you" and not self.auto_ok("source", pk["spec"].source))
                               or not self.auto_ok("transition", pk["trans_spec"].transition)):
            self._retire(pk["src"], pk["trans"])
            return None
        return pk

    PICK_TRIES = 4

    async def _pick_and_prepare(self, via: Optional[TransitionSpec] = None) -> dict:
        """Up next's head (the director's pick, or the owner's), prepared off the lock.  A scene that fails to
        prepare (a shader that does not compile, a plug-in that raises in setup) is blacklisted for the session,
        leaves the queue and the next one is tried (up to PICK_TRIES); a failing transition falls back to the
        session's in transition.  A full GPU blames no preset: the pick stops there and the picture stays (29 Oct: one
        out-of-memory moment on GPU 0 failed and banned 25 presets in a second).  Raises SessionError."""
        presets = self.mgr.presets
        src = spec = e = None
        for t in (self._track_task, self._head_task):      # a head pick on its way (the next song's, the music's
            if t is not None:                              # re-pick): this prepares the head it makes
                try:
                    await asyncio.wait_for(asyncio.shield(t), 1.0)
                except Exception:                          # noqa: BLE001 - too slow or failed: the head as it is
                    pass
        for _ in range(self.PICK_TRIES):
            await self._head_off_loop()                    # an empty queue: the one it plays, picked off the loop
            now = time.monotonic()
            self._upnext_fill(now, need=1, bg=True)        # (else here, as before); the rest off the loop
            e = self.upnext.head("scene")
            if e is None:
                self.emit("session.warning", detail="auto: the scene pool is empty")
                raise SessionError(409, "auto_unavailable", "the auto pool has no scenes")
            if e["scene"] == self.current_name and e.get("origin") != "you":
                self.upnext.remove(e["id"])                 # it came up by hand meanwhile
                continue
            try:
                spec = self._fit(presets.resolve_scene(e.get("spec") or e["scene"]), False)
                src = await self._make_scene(spec)
                break
            except Exception as ex:
                if getattr(ex, "oom", False):
                    raise
                self.director.quarantine_preset(e["scene"], now, session=True)
                self.upnext.remove(e["id"])
                log.warning("[%s] auto: preset %s failed to prepare (%s); skipped for this session", self.id,
                            e["scene"], getattr(ex, "detail", None) or f"{type(ex).__name__}: {ex}")
                self.emit("session.warning", detail=f"auto: preset {e['scene']} failed to prepare "
                                                    f"({type(ex).__name__}); skipped for this session")
        if src is None:
            raise SessionError(500, "prepare_failed", f"auto: {self.PICK_TRIES} picks failed to prepare")
        why_scene = e.get("why") or f"{e['scene']} (up next, yours)"
        if via is None:
            tname = e.get("transition")
            if tname is None or tname not in presets.transitions:
                t = self.director.pick_transition(presets.transitions)
                tname, why_trans = (t[0], t[1]) if t else (None, None)
            else:
                why_trans = f"{tname} (up next)"
            trans_spec = presets.resolve_transition(tname) if tname else self.t_in
            why_trans = why_trans or f"{self.t_in.name} (session in: empty transition pool)"
        else:
            trans_spec, why_trans = via, f"{via.name} (given)"
        try:
            trans = await self._transition_ready(trans_spec)
        except Exception as ex:
            if via is not None or trans_spec is self.t_in:
                self._retire(src)
                raise
            if not getattr(ex, "oom", False):
                self.director.blacklist_transition(trans_spec.name)
            self.emit("session.warning", detail=f"auto: transition {trans_spec.name} failed to prepare "
                                                f"({type(ex).__name__}); skipped for this session")
            try:
                trans_spec, why_trans = self.t_in, f"{self.t_in.name} (fallback: {trans_spec.name} failed)"
                trans = await self._transition_ready(trans_spec)
            except Exception:
                self._retire(src)
                raise
            if e.get("transition") is not None:
                e["transition"] = self.t_in.name             # the queue says what will really play
                self.upnext.changed()
        return {"scene": e["scene"], "spec": spec, "src": src, "trans_spec": trans_spec, "trans": trans,
                "why": f"{why_scene} via {why_trans}", "qid": e["id"], "origin": e.get("origin")}

    # -- Up next (upnext.py): the director's forward plan, which the owner can edit ------------------------
    def _is_head(self, pk: dict) -> bool:
        e = self.upnext.head("scene")
        return e is not None and pk.get("qid") == e["id"] and pk["scene"] == e["scene"] and \
            (e.get("transition") is None or pk["trans_spec"].name == e["transition"])

    FILL_RETRY_S = 5.0
    FILL_BUDGET_S = 0.012   # the tick's refill: stop after the pick that passes this, the rest on the next ticks

    def _replan(self) -> None:
        """The direction or the pool moved: the director picks its own entries again (the owner's stay)."""
        self.upnext.drop_auto("scene")
        self.upnext.drop_auto("effect")
        self._fill_retry = {"scene": 0.0, "effect": 0.0}

    def _replan_head(self) -> None:
        """The music moved the direction (live-F7, 21 Oct): only the head of each queue is picked again, in place, and
        only when it is the director's own (auto, not held); the rest of the plan stays, so it no longer churns.
        Off the loop thread when it can be (_replan_head_bg: 1 Dec, 122 ms on the loop at a song change)."""
        if not self._fill_bg_broken:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None:
                if self._head_task is None:
                    self._head_task = loop.create_task(self._replan_head_bg())
                return
        q, d, fd, presets, now = self.upnext, self.director, self.fx_director, self.mgr.presets, time.monotonic()
        e = q.head("scene")
        if e is not None and d.enabled and e.get("origin") == "auto" and not e.get("hold"):
            got = d.pick_scene(presets.scenes, self.current_name, now)
            nxt = q.scenes[1]["scene"] if len(q.scenes) > 1 else None
            if got is not None and got[0] != nxt:
                t = e.get("transition"), e.get("transition_origin")
                if t[1] == "auto" or t[0] is None:
                    p = d.pick_transition(presets.transitions,
                                          prev=d.recent_transitions[-1] if d.recent_transitions else None)
                    t = (p[0], "auto") if p else (None, None)
                q.remove(e["id"])
                q.add("scene", {"scene": got[0], "transition": t[0], "origin": "auto", "transition_origin": t[1],
                                "why": got[1], "why_words": self._why("scene", got[0])}, at=0)
        e = q.head("effect")
        if e is not None and fd.enabled and e.get("origin") == "auto" and not e.get("hold"):
            got = fd.ahead(now, self.fx.stack, presets.effects, lambda n: self.mgr.cost_ms("effect", n),
                           self.pixels_ratio(), tuple(x["effect"] for x in q.effects[1:]))
            if got is not None:
                q.remove(e["id"])
                q.add("effect", {"effect": got[0], "origin": "auto", "why": got[1],
                                 "why_words": self._why("effect", got[0])}, at=0)

    async def _head_off_loop(self) -> None:
        """A cue that finds up next empty: the one scene it plays now, picked in an executor thread (1 Dec 01:52:35:
        that pick held the control loop 65 ms, and it relays the TVs' media).  Nothing found, or a failure: the
        caller's own pick on the loop, as before."""
        q, d, presets = self.upnext, self.director, self.mgr.presets
        if q.head("scene") is not None or d.auto is None or self._fill_bg_broken or self.exited:
            return
        prev_t = d.recent_transitions[-1] if d.recent_transitions else None
        cur, now = self.current_name, time.monotonic()
        try:
            got, t = await asyncio.get_running_loop().run_in_executor(None, _pick_pair, d, presets, cur, now, (),
                                                                      prev_t)
        except Exception:                                # noqa: BLE001 - the loop's own pick follows
            log.exception("[%s] up next: the cue's pick off the loop failed; picked on the loop", self.id)
            return
        if got is None or self.exited or q is not self.upnext or q.head("scene") is not None:
            return
        q.add("scene", {"scene": got[0], "transition": t[0] if t else None, "origin": "auto",
                        "transition_origin": "auto" if t else None, "why": got[1],
                        "why_words": self._why("scene", got[0])})

    def _spawn_fill(self) -> None:
        if self._fill_task is None and not self._fill_bg_broken:
            try:
                self._fill_task = asyncio.get_running_loop().create_task(self._fill_bg())
            except RuntimeError:                         # no running loop (a test calling in directly)
                pass

    async def _fill_bg(self) -> None:
        """Up next's refill with the director's picks made off the loop thread (an executor thread: the loop keeps
        relaying the TVs' media between its GIL turns), each applied back on the loop only if the queue is where
        it was when the pick began (else picked again).  A failure here: the refill is the tick's again, on the
        loop, for the rest of the session."""
        loop = asyncio.get_running_loop()
        try:
            for _ in range(2 * (SCENES_AHEAD + EFFECTS_AHEAD)):
                q, d, fd, presets = self.upnext, self.director, self.fx_director, self.mgr.presets
                if self.exited or self.state != "live" or d.auto is None:
                    return
                now = time.monotonic()
                if d.enabled and len(q.scenes) < SCENES_AHEAD and now >= self._fill_retry["scene"]:
                    ahead = tuple(e["scene"] for e in q.scenes)
                    prev_t = d.recent_transitions[-1] if d.recent_transitions else None
                    for e in q.scenes:
                        prev_t = e.get("transition") or prev_t
                    cur = self.current_name
                    got, t = await loop.run_in_executor(None, _pick_pair, d, presets, cur, now, ahead, prev_t)
                    if self.exited or self.upnext is not q or not d.enabled:
                        return
                    if got is None:
                        self._fill_retry["scene"] = now + self.FILL_RETRY_S
                        continue
                    if tuple(e["scene"] for e in q.scenes) != ahead or cur != self.current_name:
                        continue                         # the queue moved meanwhile: again from where it is
                    q.add("scene", {"scene": got[0], "transition": t[0] if t else None, "origin": "auto",
                                    "transition_origin": "auto" if t else None, "why": got[1],
                                    "why_words": self._why("scene", got[0])})
                    continue
                if fd.enabled and len(q.effects) < EFFECTS_AHEAD and now >= self._fill_retry["effect"]:
                    stack, ahead = list(self.fx.stack), tuple(e["effect"] for e in q.effects)
                    ratio, cost = self.pixels_ratio(), (lambda n: self.mgr.cost_ms("effect", n))
                    got = await loop.run_in_executor(None, lambda: fd.ahead(now, stack, presets.effects, cost, ratio,
                                                                             ahead))
                    if self.exited or self.upnext is not q or not fd.enabled:
                        return
                    if got is None:                      # nothing else fits the bus now: look again later
                        self._fill_retry["effect"] = now + self.FILL_RETRY_S
                        continue
                    if tuple(e["effect"] for e in q.effects) != ahead:
                        continue
                    q.add("effect", {"effect": got[0], "origin": "auto", "why": got[1],
                                     "why_words": self._why("effect", got[0])})
                    continue
                return
        except Exception:                                # noqa: BLE001 - never the stream: the tick refills
            self._fill_bg_broken = True
            log.exception("[%s] up next: the refill off the loop failed; the tick refills on the loop", self.id)
        finally:
            self._fill_task = None

    def _upnext_fill(self, now: float, need: int = 0, budget_s: Optional[float] = None, bg: bool = False) -> None:
        """Top the queue up with the director's picks (``need``: at least that many scenes even with scene
        picking off, for Next).  Loop thread, no awaits.  ``budget_s`` (the tick): stop after the pick that passes
        it and go on at the next tick, so the loop (which relays the TVs' media) is never held for a whole refill
        (1 Dec: 4 scene + 3 effect picks in one go held it 90-124 ms and both TVs stalled).  ``bg``: the picks
        beyond ``need`` are made off the loop thread (_fill_bg); a single pick still held it ~100-130 ms."""
        q, d, fd, presets = self.upnext, self.director, self.fx_director, self.mgr.presets
        t0 = time.perf_counter()
        bg = bg and not self._fill_bg_broken

        def spent() -> bool:
            return budget_s is not None and time.perf_counter() - t0 >= budget_s

        if d.auto is None:
            q.clear()
            return
        if d.enabled or need:
            prev_t = d.recent_transitions[-1] if d.recent_transitions else None
            for e in q.scenes:                            # the owner's entries: the director picks the way in
                if e.get("transition") is None and d.enabled:
                    t = d.pick_transition(presets.transitions, prev=prev_t)
                    if t is not None:
                        e["transition"], e["transition_origin"] = t[0], "auto"
                        q.changed()
                prev_t = e.get("transition") or prev_t
            want = SCENES_AHEAD if d.enabled else need
            while len(q.scenes) < want and (need or now >= self._fill_retry["scene"]):
                if bg and len(q.scenes) >= need:
                    self._spawn_fill()               # the rest off the loop thread
                    break
                got = d.pick_scene(presets.scenes, self.current_name, now, tuple(e["scene"] for e in q.scenes))
                if got is None:
                    self._fill_retry["scene"] = now + self.FILL_RETRY_S
                    break
                t = d.pick_transition(presets.transitions, prev=prev_t)
                q.add("scene", {"scene": got[0], "transition": t[0] if t else None, "origin": "auto",
                                "transition_origin": "auto" if t else None, "why": got[1],
                                "why_words": self._why("scene", got[0])})
                prev_t = t[0] if t else prev_t
                if spent():
                    return
        else:
            q.drop_auto("scene")
        if fd.enabled and bg:
            if len(q.effects) < EFFECTS_AHEAD and now >= self._fill_retry["effect"]:
                self._spawn_fill()
        elif fd.enabled:
            while len(q.effects) < EFFECTS_AHEAD and now >= self._fill_retry["effect"] and not spent():
                got = fd.ahead(now, self.fx.stack, presets.effects, lambda n: self.mgr.cost_ms("effect", n),
                               self.pixels_ratio(), tuple(e["effect"] for e in q.effects))
                if got is None:         # nothing else fits the bus now: look again later, not every tick
                    self._fill_retry["effect"] = now + self.FILL_RETRY_S
                    break
                q.add("effect", {"effect": got[0], "origin": "auto", "why": got[1],
                                 "why_words": self._why("effect", got[0])})
        else:
            q.drop_auto("effect")

    def _why(self, kind: str, name: str) -> str:
        """The plain-words why for one of the director's entries (upnext.why_words)."""
        presets = self.mgr.presets
        p = (presets.scenes if kind == "scene" else presets.effects).get(name) or {}
        plugin = p.get("source") if kind == "scene" else p.get("effect")
        return why_words(kind, p.get("tags") or {}, self.director.direction,
                         self.mgr.rating_weight("source" if kind == "scene" else "effect", plugin), p.get("stage"))

    def _upnext_edited(self) -> None:
        """After an edit: a prepared pick that is no longer the head is dropped (the new head is prepared)."""
        if self.prepared_pick is not None and not self._is_head(self.prepared_pick):
            self._drop_prepared()

    def upnext_view(self, now: Optional[float] = None) -> dict:
        """Up next for GET and session.upnext; a room's followers show their leader's."""
        ld = self.following()
        if ld is not None:
            return ld.upnext_view(now)
        now = time.monotonic() if now is None else now
        d, fd = self.director, self.fx_director
        nx = d.next_eligible(now)
        lo, hi, _ = d.window()
        scene_eta = (nx["eligible_in_s"], nx["max_in_s"]) \
            if d.armed and d.enabled and nx["eligible_in_s"] is not None else None
        fx_in = None if fd.next_at is None or not (fd.enabled and fd.armed) else max(0.0, fd.next_at - now)
        return {**self.upnext.view(scene_eta, (lo, hi), fx_in, fd.interval()), "planned_by": self.screen}

    def _upnext_emit(self) -> None:
        if self.upnext.rev == self._upnext_sent:
            return
        self._upnext_sent = self.upnext.rev
        v = self.upnext_view()
        self.emit("session.upnext", **v)
        for f in self.followers():
            f.emit("session.upnext", **v)

    def _upnext_entry(self, kind: str, body: dict, partial: bool = False) -> dict:
        """The owner's entry from a request body (validated: 400 on an unknown scene, transition or effect)."""
        presets, out = self.mgr.presets, {}
        if kind == "scene":
            if "scene" in body or not partial:
                sp = body.get("scene")
                if sp is None:
                    raise ParamError("bad_request", "scene is required")
                presets.resolve_scene(sp)                   # 400 when unknown
                name = sp if isinstance(sp, str) else (sp.get("preset") or sp.get("source"))
                out.update(scene=name, spec=None if isinstance(sp, str) else sp)
            if "transition" in body:
                t = body["transition"]
                if t is not None:
                    if not isinstance(t, str) or t not in presets.transitions:
                        raise ParamError("unknown_preset", f"unknown transition preset {t!r}")
                out.update(transition=t, transition_origin="you" if t else None)
        else:
            ef = body.get("effect")
            if not isinstance(ef, str) or ef not in presets.effects:
                raise ParamError("unknown_preset", f"unknown effect preset {ef!r}")
            out["effect"] = ef
        return out

    async def upnext_op(self, body: Any) -> dict:
        """POST /api/sessions/{sid}/upnext: the owner edits the plan.  {op: add|set|remove|move|keep|reroll|play,
        kind?: scene|effect, id?, scene?, transition?, effect?, at?, to?}.  In a room the leader's plan."""
        ld = self.following()
        if ld is not None:
            return await ld.upnext_op(body)
        if not isinstance(body, dict):
            raise ParamError("bad_request", "body must be a JSON object")
        if self.director.auto is None:
            raise SessionError(409, "auto_unavailable", "the session has no auto block")
        if self.state in ("ended", "failed"):
            raise SessionError(409, "bad_state", f"session is {self.state}")
        op, q, now = body.get("op"), self.upnext, time.monotonic()
        qid = body.get("id")
        kind = q.find(qid)[0] if qid is not None else body.get("kind", "scene")
        if kind not in UPNEXT_KINDS:
            raise ParamError("bad_request", f"kind must be one of {list(UPNEXT_KINDS)}" if qid is None
                             else f"nothing up next has id {qid!r}")
        if op in ("set", "remove", "move", "keep", "play") and qid is None:
            raise ParamError("bad_request", f"{op} needs the entry's id")
        at = body.get("at", body.get("to"))
        if at is not None and (isinstance(at, bool) or not isinstance(at, int)):
            raise ParamError("bad_request", "at / to must be a position (0 = next)")
        result: dict = {}
        if op == "add":
            e = q.add(kind, {**self._upnext_entry(kind, body), "origin": "you", "why": None,
                             "why_words": "You queued it"}, 0 if at is None else at)
            result["id"] = e["id"]
        elif op == "set":
            i = q.find(qid)[1]
            q.items(kind)[i].update(self._upnext_entry(kind, body, partial=True), origin="you",
                                    why_words="You chose it")
            q.changed()
        elif op == "remove":
            q.remove(qid)
        elif op == "move":
            q.move(qid, 0 if at is None else at)
        elif op == "keep":
            e = q.items(kind)[q.find(qid)[1]]
            e["origin"], e["why_words"] = "you", "You kept it"
            if e.get("transition_origin") == "auto":
                e["transition_origin"] = "you"
            q.changed()
        elif op == "reroll":
            if qid is None:
                q.drop_auto(kind)
            else:
                items = q.items(kind)
                i = q.find(qid)[1]
                old = items[i]
                if kind == "scene":
                    prior = tuple(x["scene"] for x in items[:i]) + (old["scene"],)
                    got = self.director.pick_scene(self.mgr.presets.scenes, self.current_name, now, prior)
                    t = self.director.pick_transition(self.mgr.presets.transitions,
                                                      prev=items[i - 1].get("transition") if i else None)
                    if got is not None:
                        items[i] = {"id": old["id"], "scene": got[0], "transition": t[0] if t else None,
                                    "origin": "auto", "transition_origin": "auto" if t else None, "why": got[1],
                                    "why_words": self._why("scene", got[0])}
                else:
                    got = self.fx_director.ahead(now, self.fx.stack, self.mgr.presets.effects,
                                                 lambda n: self.mgr.cost_ms("effect", n), self.pixels_ratio(),
                                                 tuple(x["effect"] for x in items))
                    if got is not None:
                        items[i] = {"id": old["id"], "effect": got[0], "origin": "auto", "why": got[1],
                                    "why_words": self._why("effect", got[0])}
                q.changed()
        elif op == "play":
            q.move(qid, 0)
            self._upnext_edited()
            if kind == "scene":
                result["cue"] = await self.cue({"to": "auto", "at": body.get("when") or "now"}, room_dedupe=False)
            else:                                       # the effect the owner pressed Play on, not a fresh pick
                result["fx"] = await self.fx_next({"effect": q.effects[0]["effect"]})
        else:
            raise ParamError("bad_request", "op must be add, set, remove, move, keep, reroll or play")
        self._upnext_edited()
        self._upnext_fill(time.monotonic())
        self._upnext_emit()
        return {**result, "upnext": self.upnext_view()}

    async def _room_next(self, body: dict, origin: str, reason: Optional[str], detail: Optional[str]) -> dict:
        """Leader: a manual "next" for the room.  One request sent to several of the room's screens (Alexa's
        "change the scene" with two live) moves the room once: a next for ANOTHER screen of the room while one is
        in flight, or within ROOM_NEXT_DEDUPE_S of it, is that same move (audit stream_flask:F7).  The same screen
        twice is two presses."""
        rn = self._room_next_last
        if rn is not None and origin not in rn["origins"] and (
                rn["done"] is None or time.monotonic() - rn["done"] <= ROOM_NEXT_DEDUPE_S):
            rn["origins"].add(origin)
            try:
                return dict(await asyncio.shield(rn["fut"]), deduped=True)
            except Exception:
                pass                                     # that move failed: this one tries for itself
        rn = self._room_next_last = {"origins": {origin}, "done": None,
                                     "fut": asyncio.get_running_loop().create_future()}
        try:
            resp = await self.cue(body, reason=reason, detail=detail, room_dedupe=False)
        except BaseException as e:
            rn["done"] = time.monotonic()
            rn["fut"].set_exception(e if isinstance(e, Exception) else RuntimeError("cancelled"))
            rn["fut"].exception()                        # retrieved: no "exception was never retrieved" warning
            raise
        rn["done"] = time.monotonic()
        rn["fut"].set_result(resp)
        return resp

    async def cue(self, body: Any, *, cause: str = "manual", reason: Optional[str] = None,
                  detail: Optional[str] = None, photon_at: Optional[float] = None, stagger: bool = True,
                  origin: Optional[str] = None, room_dedupe: bool = True) -> dict:
        """``stagger`` False: the ensemble never staggers this cue across the room (a sweep's room.event).
        ``origin``: the screen a forwarded manual "next" was sent to (a follower's; default this one).
        ``room_dedupe`` False: a manual "next" that is never taken for another screen's (_room_next)."""
        if not isinstance(body, dict):
            raise ParamError("bad_request", "body must be a JSON object")
        unknown = set(body) - {"to", "via", "at", "idempotency_key", "source"}
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        key = body.get("idempotency_key")
        canon = None
        if key is not None:
            if not isinstance(key, str) or not 0 < len(key) <= 200:
                raise ParamError("bad_request", "idempotency_key must be a non-empty string")
            canon = json.dumps({k: v for k, v in body.items() if k != "idempotency_key"}, sort_keys=True,
                               default=_canon_bytes)
            if key in self.cue_keys:
                seen, resp = self.cue_keys[key]
                if seen != canon:
                    raise SessionError(409, "idempotency_conflict", "this idempotency_key was used for another cue")
                return resp
        at = body.get("at", "now")
        if at not in ("now", "beat", "bar"):
            raise ParamError("bad_at", "at must be \"now\", \"beat\" or \"bar\"")
        source = body.get("source")
        if source is not None and source not in CUE_SOURCES:
            raise ParamError("bad_request", f"source must be one of {list(CUE_SOURCES)}")
        to = body.get("to")
        if to is None or (isinstance(to, dict) and "still" in to):
            raise ParamError("bad_to", "to must be a scene spec or \"auto\" (exit is the route to a still)")
        if self.state in ("starting", "holding"):
            raise SessionError(409, "bad_state", f"session is {self.state}; use go")
        self._require(*LIVE_STATES)
        via = self.mgr.presets.resolve_transition(body["via"]) if body.get("via") is not None else None
        epoch = self._epoch
        dip, asked, cover_as = False, 0, None
        if to == "auto":
            if self.director.auto is None:
                raise SessionError(409, "auto_unavailable", "the session has no auto block")
            ld = self.following()
            if ld is not None and cause == "manual":    # "next" on any screen in a room moves the room
                return await ld.cue(body, cause=cause, reason=reason, detail=detail, origin=self.screen,
                                    room_dedupe=room_dedupe)
            if cause == "manual" and key is None and room_dedupe and self.room_leader() is self:
                return await self._room_next(body, origin or self.screen, reason, detail)
            if cause == "manual":
                self._taste_skip(source)                 # a person's quick Next: the room's taste (taste.py)
                cause, reason = "auto", "next"
            pk = self._take_prepared()
            if pk is not None and via is not None:      # the warmed scene, with the given way in
                try:
                    trans = await self._transition_ready(via)
                    self._retire(pk["trans"])
                    pk = {**pk, "trans_spec": via, "trans": trans, "why": f"{pk['why'].split(' via ')[0]} via {via.name}"}
                except Exception:
                    pass                                 # its own transition stays (degrade, never refuse)
            if pk is None:
                pk = await self._pick_and_prepare(via)
                self._room_prepare(pk)
            if self.upnext.remove(pk.get("qid")) is not None:   # it plays: off the queue
                self._upnext_fill(time.monotonic(), bg=True)     # (its successor picked off the loop thread)
            await self._room_ready()                     # the room's other screens cut with this one
            spec, trans_spec, src, trans = pk["spec"], pk["trans_spec"], pk["src"], pk["trans"]
            detail = f"{detail}; {pk['why']}" if detail else pk["why"]
        else:
            spec = self._fit(self.mgr.presets.resolve_scene(to), sets_render_scale(to))
            self._asked_n += 1
            asked, dip = self._asked_n, self._dips(spec)
            if via is not None:
                trans_spec = via
            elif self.director.enabled and not dip:
                t = self.director.pick_transition(self.mgr.presets.transitions)
                trans_spec = self.mgr.presets.resolve_transition(t[0]) if t else self.t_in
            else:
                trans_spec = self.t_in
            try:
                if dip:
                    cover_as = await self._go_dark(spec, via)
                src = await self._make_scene(spec)          # outside the lock (R5)
                try:
                    trans = await self._transition_ready(trans_spec)
                except Exception as e:
                    if via is not None or trans_spec is self.t_in:
                        self._retire(src)
                        raise
                    if not getattr(e, "oom", False):
                        self.director.blacklist_transition(trans_spec.name)     # the director's pick: fall back
                    self.emit("session.warning", detail=f"transition {trans_spec.name} failed to prepare "
                                                        f"({type(e).__name__}); skipped for this session")
                    trans_spec = self.t_in
                    try:
                        trans = await self._transition_ready(trans_spec)
                    except Exception:
                        self._retire(src)
                        raise
            except BaseException as e:
                if self._dip_open and asked == self._asked_n and not self._undipping:
                    asyncio.create_task(self._undip(asked, f"{spec.name} could not be shown ({type(e).__name__})"))
                raise
        async with self.lock:
            if self._epoch != epoch or self.state not in LIVE_STATES:
                self._retire(src, trans)
                c = self._new_cue(cause, spec, trans_spec, None, trans, at, reason, detail, source)
                self._cue_event("cancelled", c, reason="exit" if self.exited else self.state)
                raise SessionError(409, "bad_state", f"session is {self.state}")
            cue = self._new_cue(cause, spec, trans_spec, src, trans, at, reason, detail, source, photon_at)
            cue["stagger"] = stagger
            cue["dip"], cue["cover"] = dip, cover_as
            if dip and asked != self._asked_n:      # another was asked for while this one was being built
                self._retire(src, trans)
                self._cue_event("skipped", cue, why="another scene was asked for since")
                outcome = "skipped"
            else:
                outcome = self._dispatch(cue)
            if outcome != "skipped":
                self.scene_spec = spec
                self._energy_due = None     # a new scene, picked after the Energy step: that answers it (C5)
        if to != "auto" and cause == "manual" and source not in NOT_PEOPLE and outcome != "skipped" \
                and spec.name != DARK_SCENE:            # a person chose this scene by hand: the room's taste
            self.mgr.taste_signal("like", spec.source, self.direction_effective, spec.name)
        resp = {"session": self.id, "state": self.state, "cue_id": cue["cue_id"], "at_pts": cue["at_pts"],
                "duration_s": cue["duration_s"], "scene": spec.name}
        if outcome == "skipped":
            resp["skipped"] = True
        if key is not None:
            self.cue_keys[key] = (canon, resp)
        return resp

    # -- direction, palette, auto, beat_follow (R11-R14) -----------------------------------
    def _parse_look(self, body: dict) -> dict:
        out: dict = {}
        if "direction" in body:
            out["direction"] = validate_direction(body["direction"], self.mgr.presets.vocab.words)
        if "auto" in body:
            a = body["auto"]
            out["auto"] = None if a is None else validate_auto(a, self.director.auto or AUTO_DEFAULTS)
            if isinstance(a, dict):
                out["auto_given"] = sorted(a)            # which parts the body set (scope: is it the effects?)
        if "palette" in body:
            out["palette"] = parse_palette(body["palette"])
        if "palette_transition_s" in body:
            out["palette_transition_s"] = parse_seconds(body["palette_transition_s"], "palette_transition_s", 0, 60)
        if "beat_follow" in body:
            if body["beat_follow"] not in BEAT_FOLLOW:
                raise ParamError("bad_request", f"beat_follow must be one of {list(BEAT_FOLLOW)}")
            out["beat_follow"] = body["beat_follow"]
        if "direction_ease_s" in body:
            out["direction_ease_s"] = parse_seconds(body["direction_ease_s"], "direction_ease_s", 0, 120)
        if "level" in body:
            out["level"] = parse_level(body["level"])
        return out

    def _apply_look(self, look: dict, scope: str = "room") -> None:
        """A look is the room's (rooms.py): it applies to this session and to the room's other screens, and the
        parts it sets are the room's again everywhere.  ``scope`` "screen" (a screen card's control, owner 17 Oct):
        this session only, and those parts become its own (never mirrored from the room)."""
        parts = self._look_parts(look)
        if scope == "screen":
            self.own |= parts
            self._apply_look_here(look)
            if "direction" in parts or "fx" in parts:
                self._apply_direction("panel")
            return
        peers = self.room_peers() if look else []
        for x in (self, *peers):
            x.own -= parts
        self._apply_look_here(look)
        for p in peers:
            p._apply_look_here(copy.deepcopy(look))

    @staticmethod
    def _look_parts(look: dict) -> set:
        parts = set()
        if "direction" in look or "direction_ease_s" in look:
            parts.add("direction")
        if "palette" in look or "palette_transition_s" in look:
            parts.add("palette")
        if "beat_follow" in look:
            parts.add("beat_follow")
        if "level" in look:
            parts.add("level")
        if look.get("auto") is not None and "fx" in look.get("auto_given", ()):
            parts.add("fx")
        return parts

    def _apply_look_here(self, look: dict) -> None:
        if "direction_ease_s" in look:
            self.direction_ease_s = self.runtime.ease_s = look["direction_ease_s"]
        if "direction" in look:
            self.direction = look["direction"]
        fx_only = False
        if "auto" in look:
            old = self.director.auto
            strip = lambda a: {k: v for k, v in (a or {}).items() if k != "fx"}       # noqa: E731
            fx_only = "direction" not in look and old is not None and look["auto"] is not None \
                and strip(old) == strip(look["auto"])
            self.director.set_auto(look["auto"])
            self.music.configure(self.director.auto.get("music") if self.director.auto else None)
        if fx_only:                                      # effects only: the scene plan and the prepared pick stay
            self.fx_director.configure((self.director.auto or {}).get("fx"), self.direction_effective)
            self.upnext.drop_auto("effect")
            self._fill_retry["effect"] = 0.0
        elif look.keys() & {"direction", "auto"}:
            self._apply_direction("panel" if "direction" in look else "auto")
            if "auto" in look:
                self._energy_due = None     # a mode change (its own direction and pool): room_service cues it (C5)
        if "palette_transition_s" in look:
            self.palette_s = self.runtime.palette_s = look["palette_transition_s"]
        if "palette" in look and look["palette"] != self.palette:
            if self.palette is None and look["palette"] is not None:
                log.info("[%s] session palette %s set: scene palette params are ignored from now on", self.id,
                         look["palette"])
            self.palette = self.runtime.palette = look["palette"]
        if "beat_follow" in look:
            self.beat_follow = self.sampler.follow = look["beat_follow"]
        if "level" in look:                              # eased on the render side (modulation.LEVEL_EASE_S)
            self.level = self.runtime.level_target = look["level"]

    # The one place a direction takes effect: the panel's (self.direction), trimmed by the music's proposal.
    # A prepared pick is dropped when the pick-relevant part changes (energy decile, moods, style, genre,
    # palette family): always for a panel / auto change, at most once per DIR_DROP_MIN_S for the music's own moves.
    async def _replan_head_bg(self) -> None:
        """_replan_head with its picks made in an executor thread, applied on the loop only if the head is still the
        same entry, still the director's own and not held."""
        loop = asyncio.get_running_loop()
        try:
            q, d, fd, presets, now = self.upnext, self.director, self.fx_director, self.mgr.presets, time.monotonic()
            e = q.head("scene")
            if e is not None and d.enabled and e.get("origin") == "auto" and not e.get("hold"):
                t_auto = e.get("transition_origin") == "auto" or e.get("transition") is None
                prev = d.recent_transitions[-1] if d.recent_transitions else None
                got, p = await loop.run_in_executor(None, _pick_pair, d, presets, self.current_name, now, (), prev,
                                                    t_auto)
                cur = q.head("scene")
                if not self.exited and cur is e and not e.get("hold") and got is not None:
                    nxt = q.scenes[1]["scene"] if len(q.scenes) > 1 else None
                    if got[0] != nxt:
                        t = ((p[0], "auto") if p else (None, None)) if t_auto else \
                            (e.get("transition"), e.get("transition_origin"))
                        q.remove(e["id"])
                        q.add("scene", {"scene": got[0], "transition": t[0], "origin": "auto",
                                        "transition_origin": t[1], "why": got[1],
                                        "why_words": self._why("scene", got[0])}, at=0)
                        self._upnext_edited()            # a pick prepared for the old head: dropped now, not at the cue
            e = q.head("effect")
            if not self.exited and e is not None and fd.enabled and e.get("origin") == "auto" and not e.get("hold"):
                stack, ahead = list(self.fx.stack), tuple(x["effect"] for x in q.effects[1:])
                ratio, cost = self.pixels_ratio(), (lambda n: self.mgr.cost_ms("effect", n))
                got = await loop.run_in_executor(None, lambda: fd.ahead(now, stack, presets.effects, cost, ratio, ahead))
                if not self.exited and got is not None and q.head("effect") is e and not e.get("hold"):
                    q.remove(e["id"])
                    q.add("effect", {"effect": got[0], "origin": "auto", "why": got[1],
                                     "why_words": self._why("effect", got[0])}, at=0)
        except Exception:                                # noqa: BLE001 - never the stream
            self._fill_bg_broken = True
            log.exception("[%s] up next: the head re-pick off the loop failed; back on the loop", self.id)
        finally:
            self._head_task = None

    DIR_DROP_MIN_S = 30.0

    def _apply_direction(self, cause: str) -> None:
        now = time.monotonic()
        ld = self.following()
        eff = ld.direction_effective if ld is not None and "direction" not in self.own else \
            effective_direction(self.direction, self.music.proposal, self.music.m)
        self.direction_effective = eff
        key = pick_key(eff)
        head_only = False
        if key != self._dir_key and (cause in ("panel", "auto") or now - self._dir_drop_t >= self.DIR_DROP_MIN_S):
            self._dir_key, self._dir_gen, self._dir_drop_t = key, self._dir_gen + 1, now
            self._drop_prepared()                       # it was picked for the old direction
            if cause == "music":
                head_only = True                        # the music's own moves: the next scene and effect only
            else:
                self._replan()
        elif cause == "auto":
            self._drop_prepared()                       # a new pool / transitions / dwell
            self._replan()
        self.director.direction = eff
        self.runtime.speed_target = speed_for(eff["pace"])     # eased over direction_ease_s
        self.runtime.depth_target = eff["intensity"]
        self._energy_now(cause, ld)
        fd = self.fx_director
        fd.configure((self.director.auto or {}).get("fx"), ensemble.direction(eff, self._ens_lv))   # its part's
        if head_only:                                   # (picked for the new direction: after it is set)
            self._replan_head()
        if fd.next_at is not None:                      # a busier direction may bring the next move earlier, never later
            fd.next_at = min(fd.next_at, now + fd.interval())
        if cause != "music":                            # the music's numeric drift is visible through GET only
            self._emit_director(cause)
        if ld is None:
            self._room_direction(cause)

    def _panel_energy(self) -> float:
        e = (self.direction or {}).get("energy", 0.5)
        return float(e) if isinstance(e, (int, float)) and not isinstance(e, bool) else 0.5

    def _energy_now(self, cause: str, ld: Optional["Session"]) -> None:
        """Energy acts now (owner, contract C5): the Room page's Energy (the panel's direction.energy, not the music's
        trim of it) leans the playing scene's own intensity at once (modulation.energy_lean, eased over 2 s), and a
        step of ENERGY_REPICK or more arms the next scene pick, as Next scene would (the director's pick and
        transition, so the transition style is honoured).  The room's leader (or a lone screen) picks; its followers
        cut with it.  Only the Room page's own change arms the pick (the direction's ``source`` "panel"): a mode's
        direction (room_service's mode switch, no source) leans the scene but cuts only as it always did."""
        e = self._panel_energy()
        self.runtime.energy_target = e
        if cause != "panel" or ld is not None:
            return
        if (self.direction or {}).get("source") == "panel" and abs(e - self._energy_at) >= ENERGY_REPICK \
                and self.director.armed and self.director.enabled:
            self._energy_due = ("energy", f"energy {self._energy_at:.2f}→{e:.2f}")
        self._energy_at = e

    def _drop_prepared(self) -> None:
        if self.prepared_pick is not None:
            pk, self.prepared_pick = self.prepared_pick, None
            self._retire(pk["src"], pk["trans"])

    def _emit_director(self, cause: Optional[str] = None) -> None:
        now = time.monotonic()
        nx = self.director.next_eligible(now)
        eff = self.direction_effective
        self.emit("session.director", armed=self.director.armed, enabled=self.director.enabled,
                  dwell_s=nx["dwell_s"], dwell_from=nx["dwell_from"],
                  eligible_at_pts=self._in_pts(nx["eligible_in_s"]), max_at_pts=self._in_pts(nx["max_in_s"]),
                  **({"cause": cause} if cause else {}),
                  direction_effective={k: eff.get(k) for k in ("energy", "change_rate", "transition_style", "moods")},
                  music={"band": self.music.band, "m": self.music.m})

    def _in_pts(self, in_s: Optional[float]) -> Optional[float]:
        return None if in_s is None else round(self._pts_now() + in_s, 3)

    # -- the director and inputs, ticked by the manager (loop thread, ~10 Hz) ----------------
    COST_EVERY_S = 2.0
    COST_SETTLE_S = 8.0     # a scene's first seconds (its set-up, a crossfade) say nothing about the GPU's speed
    COST_MIN_MS = 1.0       # an expected cost this small can't be measured against

    def _cost_tick(self, now: float) -> None:
        """How much slower this GPU is now than at calibration (the manager's gpu_slowdown, fit_scene): the scene's
        own measured cost (the render's cost_ema: its CPU or its real GPU span) over the calibration's p50 at the
        scene's render_scale and this session's pixels, every COST_EVERY_S once the scene has run COST_SETTLE_S."""
        if now < self._cost_next:
            return
        self._cost_next = now + self.COST_EVERY_S
        spec = self.current_spec
        if spec is None or self.state != "live" or self.exited or self.gpu is None:
            return
        if self._cost_scene[0] != spec.name:
            self._cost_scene = (spec.name, now)
            return
        if now - self._cost_scene[1] < self.COST_SETTLE_S:
            return
        lt = self.mgr.late
        if lt is not None and not self.inflight and hasattr(self.engine, "window_stats"):
            from .late import late_window
            late = late_window(self.engine.window_stats(2.0))      # (the worker's, cached: never a call to it)
            if late is not None:
                lt.note(self.gpu, spec.name, late)
                if lt.save_due():
                    try:
                        asyncio.get_running_loop().run_in_executor(None, lt.save)
                    except RuntimeError:                 # no running loop (a test ticking by hand)
                        lt.save()
        from .hud import _first_source_layer
        lay = _first_source_layer(getattr(self.engine, "root", None))
        cost = getattr(lay, "cost_ema", None)
        r = spec.params.get("render_scale")
        e = self.mgr.calibration.entry(spec.source, self.gpu)
        if not isinstance(cost, (int, float)) or not isinstance(r, (int, float)) or isinstance(r, bool) or e is None \
                or e.get("status") != "ok":
            return
        p50, rc = e.get("p50"), e.get("render_scale") or 1.0
        if not isinstance(p50, (int, float)) or not isinstance(rc, (int, float)) or rc <= 0:
            return
        expected = float(p50) * (float(r) / float(rc)) ** 2 * self.pixels_ratio()
        if expected < self.COST_MIN_MS:
            return
        self.mgr.note_gpu_cost(self.gpu, float(cost) / expected, spec.name)

    def tick(self, now: float) -> None:
        if self.state in ("starting", "ended", "failed"):   # nothing is ticked or emitted before session.ready
            return
        self._room_degrade_tick()
        try:
            self._cost_tick(now)
        except Exception:                                    # noqa: BLE001 - a measurement: never the tick
            log.exception("[%s] GPU cost sample failed", self.id)
        d = self.director
        snap = self.sampler.snapshot()
        fresh = self.sampler.freshness(now, snap) is None
        armed = self.state == "live" and not self.exited and d.enabled
        if d.arm(armed):
            if armed and d.dwell_start is None:
                d.scene_done(now)
            self._emit_director()
        d.observe(snap, fresh, follow_desk=self.mgr.music_feed.fresh(now) is None)
        feed = self.mgr.music_feed
        # the mappings' music and piano signals (binding.py; piano.py reads the notes this session's view has seen)
        pn = self.piano.step(now, self.sound.view.tap() if self.sound is not None else None)
        cause = self.music.update(now, snap, fresh, (d.auto or AUTO_DEFAULTS).get("follow_dmx"), armed,
                                  room=self.mgr.room_direction_now(now, self), feed=feed.fresh(now),
                                  piano=pn)   # the piano's own levels (before the room harmony fills its gaps)
        hm = feed.harmony(now)
        if hm is not None:                  # no piano playing: the room's harmony (show_service, from the audio)
            for k in ("tension", "register", "spread"):
                if pn.get(k) is None:
                    pn[k] = round(hm[k], 4) if hm[k] is not None else None
            if hm["chord_change_t"] is not None and (pn.get("chord_change_t") is None
                                                     or hm["chord_change_t"] > pn["chord_change_t"]):
                pn["chord_change_t"] = hm["chord_change_t"]
        # the music signals' weight: show_service's liveness while its features arrive and while it fades out after
        # they stop (the fast energy fades with it, no jump to idle), handing over to the desk's (None) at the end
        lw = feed.liveness(now)
        mw = lw if self.music.feeding else max(lw, self.sampler.w) if lw > 0.0 else None
        ld = self.following()
        # the music's genre, moods and feel (the effective direction, the leader's for a follower) for the plug-ins
        # that pick by them: the gallery's art tags (owner, 27 Oct: Ambient's art fits the music heard)
        eff = (ld or self).direction_effective or {}
        gs = eff.get("genres") if isinstance(eff.get("genres"), dict) else {}
        md = {"genres": {w: round(p, 2) for w, p in gs.items() if isinstance(p, (int, float))},
              "genre": eff.get("genre"), "moods": list(eff.get("moods") or ()),
              "music_moods": list(eff.get("music_moods") or ()),
              **{k: eff.get(k) for k in ("valence", "organic", "density", "energy")},
              "track": getattr(self.mgr, "track_n", 0)}
        if isinstance(eff.get("art"), dict):    # the art director's wish (absent: as before); the gallery's pictures
            md["art"] = eff["art"]              # and its set held per song (track: owner, 28 Oct)
        self.runtime.extra = {**self.music.signals(now), "music_w": mw, **pn, **self._ens_tick(now), "music_dir": md}
        if ld is not None:          # the room's leader directs this screen: its music, picks and effects
            self.upnext.clear()     # the leader's plan is the room's
            self._following = True
            self._follow_tick(now, ld)
            self._inputs_tick(now)
            self._hud_sync(now)     # a follower's panel too (18 Oct: north's froze on its first text)
            return
        if self._following:         # promoted (the leader left): direct from here on
            self._following, self._room_synced = False, None
            cause = cause or "room"
        if cause is not None:
            self._apply_direction(cause)
        self._hud_sync(now)
        if self.state == "live" and not self.exited:
            self._build_tick(now)
            self._upnext_fill(now, budget_s=self.FILL_BUDGET_S, bg=True)
            self._upnext_emit()
            self._taste_tick(now)
        if armed and self._auto_task is None and not self.inflight and self.pending is None:
            if self.prepared_pick is None and self._pick_task is None and d.prepare_due(now) \
                    and self._head_task is None and self._track_task is None:   # (not the head being re-picked)
                self._pick_task = asyncio.create_task(self._prepare_next())
            held = self._dark is not None or self.mgr.room_hold(now, self)
            rd = self.mgr.room_direction_now(now, self)      # the art director owns the scene changes while its
            d.ad_until = now + 2.0 if rd and rd.get("cues") == AD_CUES else 0.0   # direction is fresh and says so
            due, self._energy_due = (None if held else self._energy_due), None   # an Energy step: now (C5)
            if due is None:
                due = None if self.music.settling(now) or held else d.due(now)   # a section change:
            # pick for the new direction (between songs, the next song's own cue brings the scene in)
            if due is not None:
                self._auto_task = asyncio.create_task(self._auto_cue(*due))
        self._fx_follow(now)        # its own effects (or, when the ensemble names another screen lead, that one's)
        self._inputs_tick(now)

    def _room_degrade_tick(self) -> None:
        """One degrade decision per room (docs/ENSEMBLE.md §8.9): this screen's engine takes at least the steps its
        room's other screens took by their own measurement (rooms.degrade_floor), so one screen never drops frame rate
        or scene rate alone.  Not in a room: nothing is ever sent (the engine's floor stays empty, as before).  A room
        with ``"screens_slow_together": false`` (rooms.json, read live): an empty floor, each screen for itself."""
        fn = getattr(self.engine, "set_room_degrade", None)
        if fn is None:
            return
        rm = getattr(self.mgr, "rooms", None)       # rooms.json "screens_slow_together": false: each for itself
        apart = rm is not None and hasattr(rm, "slow_together") and not rm.slow_together(self.screen)
        floor = ((), None) if apart else rooms.degrade_floor(self.room_peers())
        if floor != self._room_dg_sent:
            self._room_dg_sent = floor
            fn(list(floor[0]), floor[1])

    def _ens_tick(self, now: float) -> dict:
        """Loop thread, each tick: this screen's part of the room ensemble (docs/ENSEMBLE.md §8.3, §8.5, §8.6) for
        the runtime's ``extra`` (the frames glide it at photon time: depth, pulse, motion, energy, palette, register),
        and, glided here too, its FX director's fx_density and energy_bias; and its segment (ensemble.segment: its
        (k, n) place across the room's screens, with or without a part).  {} without either: unison."""
        ens = self._ens_now(now)
        g = self.mgr.music_grid(now) if ens is not None else None
        w = ensemble.wire(ens, self.screen, g[1] if g is not None else None)
        try:
            lv = self._ens_glide.at(w, (now + self.sampler.lead) * 1000.0)
        except Exception:
            lv = None
        self._ens_lv = lv
        key = None if lv is None else (round(lv["fx_density"], 3), round(lv["energy_bias"], 3))
        if key != self._ens_fx_key:
            self._ens_fx_key = key
            self.fx_director.configure((self.director.auto or {}).get("fx"),
                                       ensemble.direction(self.direction_effective, lv))
        out = {} if w is None else {"ensemble": w}
        # F3: the segment spans this session's own room (its live screens), never another room's TVs; a screen in
        # no room is alone (no segment)
        seg = ensemble.segment(ens, self.screen, self.mgr.room_live_screens(now, self.room) if self.room
                               else frozenset({self.screen}))
        if seg is not None:
            out["segment"] = seg
        return out

    def _fx_tick(self, now: float) -> None:
        fd = self.fx_director
        armed = self.state == "live" and not self.exited and self.fx.open and fd.enabled
        fd.arm(armed, now)
        if not armed or not fd.due(now) or self._fx_task is not None or self.fx.lock.locked():
            return
        if self.mgr.room_hold(now, self):                # Keep this look: the effects stay too
            fd.done(now, None)
            return
        if self.inflight or self.pending is not None:     # never during a scene transition
            return
        if self._dark is not None:                        # nothing new in the dark between songs (_fx_flush)
            return
        self._fx_task = asyncio.create_task(self._fx_auto(now))

    async def _fx_auto(self, now: float) -> None:
        fd = self.fx_director
        move = None
        try:
            presets = self.mgr.presets.effects
            move = fd.plan(now, self.fx.stack, presets, lambda n: self.mgr.cost_ms("effect", n),
                           self.pixels_ratio(), prefer=tuple(e["effect"] for e in self.upnext.effects))
            if move is not None:
                t = self._next_downbeat(time.monotonic())
                if t is not None:                   # effects come in on the bar (G9)
                    delay = t - self.sampler.lead - time.monotonic()
                    if 0.0 < delay < FX_BAR_MAX_S:
                        await asyncio.sleep(delay)
                res = await self.fx.auto_move(move, fd.fade_s())
                if res is not None:
                    fd.last = {"op": move.op, "preset": move.add, "removed": move.remove, "why": move.why,
                               "at_pts": round(self._pts_now(), 3)}
                    self._upnext_took(move.add)
                    if move.add and res.get("rejected"):      # failed to prepare: never again this session
                        fd.quarantine(move.add, now, session=True)
                    self._room_fx()
        except SessionError as e:
            log.warning("[%s] auto fx move failed: %s", self.id, e.detail)
        except ParamError as e:
            log.warning("[%s] auto fx move rejected: %s", self.id, e.detail)
            if move is not None and move.add:
                fd.quarantine(move.add, now)
        except Exception:
            log.exception("[%s] auto fx move failed", self.id)
            if move is not None and move.add:
                fd.quarantine(move.add, now)
        finally:
            fd.done(time.monotonic(), move)
            self._fx_task = None

    def room_event(self, kind: str, at_s: Optional[float], detail: str, data: Optional[dict] = None) -> None:
        """show_service's room.event (loop thread): a section change, a drop or a new track is a cue to change
        scene, on its own time when that is still ahead, else on the next bar (once min dwell is reached).  The
        song-end events with a ``transition`` are handled by _track_event (no min dwell: a song's end is the
        moment)."""
        if self.state != "live" or self.exited:
            return
        # the bus follows the song too (fx_director.py), on the screen that directs it: a follower does while the
        # ensemble makes it the lead (29 Oct: north led deaf to the song and its effects stayed; a mirroring
        # screen's director is disarmed, so it ignores the event)
        data = data or {}
        now = time.monotonic()
        rd = self.mgr.room_direction_now(now, self)
        ad = bool(rd and rd.get("cues") == AD_CUES)      # the art director owns the scene changes
        if kind == AD_CUE:
            if not ad or self.following() is not None:
                return
            if self.director.hint(f"the art director's change ({detail or 'a new look'})", forced=True) \
                    or self.director.forced:             # (a re-announced change: its line moved)
                self._event_hint = at_s
                self._event_land = max(0.0, min(1.0, float(data["land"]))) \
                    if isinstance(data.get("land"), (int, float)) else 0.0
                via = (data.get("transition") or {}).get("via") if isinstance(data.get("transition"), dict) else None
                self._event_via = [x for x in via if isinstance(x, str)][:16] if isinstance(via, list) else None
                self._event_sweep = False
                self.fx_director.hold_for_cut(at_s, now)   # one layer at a time: the bus waits for the cut
            return
        self.fx_director.on_event(kind, now,
                                  data.get("section_kind") if data.get("detail") == "lyrics" else None)
        if self.following() is not None:
            return
        if kind in TRACK_EVENTS and (data.get("transition") is not None or data.get("held")
                                     or kind != "track_change" or detail in ("disarmed", "sound_back")):
            self._track_event(kind, at_s, detail, data)
            return
        if kind not in CUT_EVENTS or self.mgr.room_hold(time.monotonic(), self):
            return
        recall = self._lyric_section(data) if kind == "section_change" and detail == "lyrics" else False
        if ad:
            return                                   # the art director's look_change cuts, not structure's events
        if self.director.hint(f"{kind.replace('_', ' ')} (the room's music{': ' + detail if detail else ''})",
                              urgent=kind == "drop" or recall):
            self._event_hint = at_s
            self._event_sweep = bool(data.get("sweep_beats"))   # a sweep's change: never staggered (rooms.py)
            self._event_via = event_via(kind, rd)

    def _lyric_section(self, data: dict) -> bool:
        """A karaoke section from the lyrics (verse A / chorus B / break C): a CHORUS's scene in this song goes to the
        head of up next (unless a person's pick is there), so the chorus returns to the chorus's scene.  Verses and
        breaks pick afresh (26 Nov: recalling every letter alternated two scenes for a whole song, and nothing new,
        the photo scenes included, ever got a turn).  -> True when it recalls one (the cut is then urgent: a repeat
        should land on its line)."""
        letter = data.get("letter") if isinstance(data.get("letter"), str) else None
        tn = getattr(self.mgr, "track_n", 0)   # the manager counts songs (room.event track_change)
        if len(self._letter_scene) > 64 or any(k[0] != tn for k in self._letter_scene):
            self._letter_scene = {k: v for k, v in self._letter_scene.items() if k[0] == tn}
        self._lyric_letter = (tn, letter) if letter else None
        want = self._letter_scene.get((tn, letter)) if letter and data.get("section_kind") == "chorus" else None
        if not want or want == self.current_name or want not in self.mgr.presets.scenes \
                or want in self.director.quarantine:
            return False
        head = self.upnext.head("scene")
        if head is not None and head.get("origin") == "you":
            return False                             # a person's pick comes first
        for e in list(self.upnext.items("scene")):
            if e["scene"] == want:
                self.upnext.remove(e["id"])
        kind = data.get("section_kind") or "section"
        self.upnext.add("scene", {"scene": want, "transition": None, "origin": "auto", "transition_origin": None,
                                  "why": f"{want} (the {kind} again: its scene, from the lyrics)",
                                  "why_words": f"The {kind} again"}, at=0)
        pk = self.prepared_pick
        if pk is not None and pk.get("scene") != want:
            self._drop_prepared()                    # it prepares the recalled scene instead
        return True

    # -- song ends (c8's room.events; SHOW_ENGINE §8.5 "Song ends") ------------------------------------------------
    def _track_event(self, kind: str, at_s: Optional[float], detail: str, data: dict) -> None:
        d = self.director
        if data.get("held") or not (d.armed and d.enabled):
            return                                   # Keep this look (or a person's pending change): leave it be
        tr = data.get("transition") if isinstance(data.get("transition"), dict) else {}
        now = time.monotonic()
        if kind == "track_end_armed":
            if detail == "disarmed":
                self._track_arm = None
                return
            self._track_arm = {"id": data.get("id"), "at": at_s, "transition": tr}
            self._track_head(tr.get("change"))        # provisional (big): the director's next pick, ready in time
            if self._pick_task is None and self.prepared_pick is None:
                self._pick_task = asyncio.create_task(self._prepare_next())
            return
        if kind == "track_end":
            if detail == "sound_back":                # the music came back: up out of the dark, on the next song's look
                dk = self._dark                      # (the show names the new song seconds later: track_change)
                if dk is not None:
                    self._dark_up(dk["in_s"], "the music came back")
                return
            if tr.get("style") == "fade-dark" and self._dark is None:
                out_s = self._secs(tr.get("out_s"), 2.5)
                cap = min(DARK_MAX_S, self._secs(tr.get("dark_max_s"), DARK_MAX_S))
                self._dark = {"since": now, "in_s": self._secs(tr.get("in_s"), 2.0), "prev": self.current_name,
                              "task": None}
                self._spawn_track_cue(DARK_SCENE, self._xfade(out_s), None, "now", "the song ended: fading out")
                self._spawn_fx_flush(out_s, "the song ended")
                self._dark["task"] = asyncio.create_task(self._dark_timeout(out_s + cap))
                self._track_head(tr.get("change") or "big")    # the next song's scene, prepared while dark
                if self._pick_task is None and self.prepared_pick is None:
                    self._pick_task = asyncio.create_task(self._prepare_next())
            return
        # track_change: the new song.  Its own transition, landing on its first beat; change big = a fresh pick,
        # small = a variant of what is on (the owner's queued scenes stay first either way)
        self._track_arm = None
        if self._dark is not None:                   # still dark: up now, on the new song's look
            if self.upnext.head("scene") is None:    # (else the pick made at the song's end, ready by now)
                self._track_head("big")
            self._dark_up(self._secs(tr.get("in_s"), self._dark["in_s"]), "a new song" +
                          (f" ({tr.get('change')} change)" if tr.get("change") else ""))
            return
        if self._fresh_at is not None and now - self._fresh_at < FRESH_S:
            self._fresh_at = None                    # the song this fade-up already dressed: leave it be
            self.fx_director.done(now, None)
            return
        self._track_head(tr.get("change"))
        style = tr.get("style")
        if style == "cut":
            via = "cut"
        elif style == "crossfade" or style == "fade-dark":
            via = self._xfade(self._secs(tr.get("seconds"), 2.0))
        else:
            via = None
        if tr.get("change") == "big":                # a different song straight in: its own effects too
            self._spawn_fx_flush(self._secs(tr.get("seconds"), 2.0) if via != "cut" else 0.5, "a new song")
        on_beat = tr.get("on", "downbeat") == "downbeat"
        ahead = at_s is not None and at_s >= now + self.sampler.lead + EVENT_MARGIN_S
        self._spawn_track_cue("auto", via, at_s if ahead and on_beat else None, "bar" if on_beat else "now",
                              "a new song" + (f" ({tr.get('change')} change)" if tr.get("change") else ""))

    @staticmethod
    def _secs(v: Any, default: float) -> float:
        try:
            f = float(v)
        except (TypeError, ValueError):
            return default
        return max(0.0, min(30.0, f)) if math.isfinite(f) else default

    @staticmethod
    def _xfade(seconds: float) -> Any:
        return {"preset": "crossfade-1s", "params": {"duration_s": round(max(0.2, seconds), 2)}}

    def _track_head(self, change: Optional[str]) -> None:
        """Up next's head for the new song: big = a fresh pick for it, small = another preset of the scene on screen
        (a variant).  The owner's entries stay first."""
        head = self.upnext.head("scene")
        if head is not None and (head.get("origin") == "you" or (change and head.get("for_song") == change)):
            return                                   # the owner's, or already picked (and warmed) for this song
        now = time.monotonic()
        name, asked = None, change                   # asked: the song's own word (a re-send finds its pick made)
        cur = self.mgr.presets.scenes.get(self.current_name or "") or {}
        src, d = cur.get("source"), self.director
        if change == "small" and src and d._heard(src) <= 0.0:
            change = "big"                           # a notes scene with no MIDI: no variant of it, a fresh pick
        ch = self._variant_chain
        songs = ch["songs"] if ch is not None and ch["plugin"] == src else 1
        chained = change == "small" and songs >= VARIANT_CHAIN_MAX
        if chained:
            change = "big"                           # this plug-in has had its songs running: a fresh pick
        if change == "small":
            scenes = self.mgr.presets.scenes
            sib = sorted(n for n, p in scenes.items()
                         if src and p.get("source") == src and n != self.current_name and n != DARK_SCENE
                         and (p.get("tags") or {}).get("auto", True) is not False and self.room_ok("source", src))
            shun, notes = d.treatment()[1], []       # the art director's avoid holds for a variant too (soft)

            def adjust(cands: list, w: list) -> list:
                w, ns = steer(w, [tag_words(scenes[c].get("tags") or {}) for c in cands], None, shun)
                notes.extend(ns)
                return w

            tw = d.tasted(src)
            got = weighted_pick(sib, lambda n: scene_weight(scenes[n].get("tags") or {}, d.direction)
                                * self.mgr.rating_weight("source", src) * tw, d.rng_scene,
                                adjust=adjust if shun else None) if sib else None
            if got is not None:
                name = got[0]
                why = f"{name} (a variant for the next song{why_extra(notes, tw)})"
                words = "A variant: the next song is close to this one"
        elif change == "big":
            if not self._fill_bg_broken and self._spawn_track_pick(asked, chained, songs, src):
                return                               # picked off the loop thread (_track_pick_bg)
            got = self.director.pick_scene(self.mgr.presets.scenes, self.current_name, now)
            if got is not None:
                name, why, words = got[0], f"{got[1]} for the next song", "For the next song"
                if chained:
                    why += f" ({songs} songs on {src} already)"
        if name is None:
            return
        if head is not None:
            self.upnext.remove(head["id"])
        self.upnext.add("scene", {"scene": name, "transition": None, "origin": "auto", "transition_origin": None,
                                  "why": why, "why_words": words, "for_song": asked, "hold": True}, at=0)
        self._upnext_edited()

    def _spawn_track_pick(self, asked: Optional[str], chained: bool, songs: int, src: Optional[str]) -> bool:
        """_track_head's fresh pick for the next song in an executor thread (1 Dec: a pick held the control loop
        60-130 ms, at the song change).  -> False with no running loop (the caller picks here)."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return False
        if self._track_task is None:
            self._track_task = loop.create_task(self._track_pick_bg(asked, chained, songs, src))
        return True

    async def _track_pick_bg(self, asked: Optional[str], chained: bool, songs: int, src: Optional[str]) -> None:
        try:
            d, now = self.director, time.monotonic()
            got = await asyncio.get_running_loop().run_in_executor(None, d.pick_scene, self.mgr.presets.scenes,
                                                                   self.current_name, now)
            if got is None or self.exited:
                return
            head = self.upnext.head("scene")
            if head is not None and (head.get("origin") == "you" or (asked and head.get("for_song") == asked)):
                return                               # the owner's, or picked for this song meanwhile
            why = f"{got[1]} for the next song" + (f" ({songs} songs on {src} already)" if chained else "")
            if head is not None:
                self.upnext.remove(head["id"])
            self.upnext.add("scene", {"scene": got[0], "transition": None, "origin": "auto",
                                      "transition_origin": None, "why": why, "why_words": "For the next song",
                                      "for_song": asked, "hold": True}, at=0)
            self._upnext_edited()
        except Exception:                            # noqa: BLE001 - never the stream: picked on the loop next time
            self._fill_bg_broken = True
            log.exception("[%s] up next: the next song's pick off the loop failed; back on the loop", self.id)
        finally:
            self._track_task = None

    def _end_dark(self) -> None:
        dk, self._dark = self._dark, None
        if dk is not None and dk.get("task") is not None:
            dk["task"].cancel()

    async def _dark_timeout(self, after_s: float) -> None:
        """Never dark longer than dark_max_s: then the next scene comes in anyway."""
        try:
            await asyncio.sleep(after_s)
        except asyncio.CancelledError:
            return
        dk = self._dark
        if dk is None or self.state != "live":
            return
        self._dark = None
        self._dark_up(dk["in_s"], "dark long enough")

    def _dark_up(self, in_s: float, why: str) -> None:
        """Out of fade-dark's black (owner, 30 Oct: the change "needs to happen while we're in black, so the fade
        up has new scenes & effects ready"): the scene prepared while dark (Up next's head, _track_head at the
        song's end) and a fresh set of auto effects come up together over ``in_s``.  The music's return
        (sound_back), the new song (track_change) or dark_max_s, whichever is first; a track_change soon after
        (FRESH_S) finds the song already dressed and changes nothing."""
        self._end_dark()
        self._fresh_at = time.monotonic()
        self._spawn_track_cue("auto", self._xfade(in_s), None, "now", why)
        asyncio.create_task(self._fx_fresh(in_s, why))

    async def _fx_fresh(self, fade_s: float, why: str) -> None:
        """The new song's auto effects, as many as the director runs now, fading in over ``fade_s`` with the scene
        (_dark_up).  Then a full interval before its own next move."""
        fd = self.fx_director
        if not fd.enabled or self.state != "live" or self.exited:
            return
        try:
            if self._fx_task is not None:
                await asyncio.shield(self._fx_task)
            fd.event, move, now = "track_change", None, time.monotonic()
            for _ in range(AUTO_FX_MAX):
                m = fd.plan(now, self.fx.stack, self.mgr.presets.effects, lambda n: self.mgr.cost_ms("effect", n),
                            self.pixels_ratio(), prefer=tuple(e["effect"] for e in self.upnext.effects))
                if m is None or m.op != "add":
                    break
                res = await self.fx.auto_move(m, max(0.2, fade_s))
                if res is None:
                    break
                move = m
                self._upnext_took(m.add)
                if res.get("rejected"):
                    fd.quarantine(m.add, now, session=True)
            if move is not None:
                fd.last = {"op": "add", "preset": move.add, "removed": None, "why": f"{move.why} ({why})",
                           "at_pts": round(self._pts_now(), 3)}
                self._room_fx()
            fd.done(time.monotonic(), move)
        except (SessionError, ParamError) as e:
            log.warning("[%s] the new song's effects failed: %s", self.id, e.detail)
        except Exception:
            log.exception("[%s] the new song's effects failed", self.id)

    def _spawn_fx_flush(self, fade_s: float, why: str) -> None:
        asyncio.create_task(self._fx_flush(fade_s, why))

    async def _fx_flush(self, fade_s: float, why: str) -> None:
        """Between songs the auto effects go with the old song (owner, 29 Oct: "effect continuity is good within a
        song, but across tracks (through a proper fade to black etc.) it's a bit clingy"): every auto effect on the
        bus now fades out with the song's fade (fade-dark) or the new song's transition (a big change; a small one,
        a variant, keeps them).  The owner's own effects stay.  Nothing new comes in while dark (_fx_tick); the new
        song's track_change makes the director's next move due at once, so it starts with an effect of its own.
        The screens mirroring this one follow (_room_fx)."""
        try:
            if self._fx_task is not None:            # the director is mid-move: let it land first
                await asyncio.shield(self._fx_task)
            old = {st.id for st in self.fx.stack if getattr(st, "origin", "manual") == "auto"}
            if not old:
                return
            res = await self.fx.remove(lambda st: st.id not in old, max(0.2, fade_s), why)
            if res is None:
                return
            self.upnext.drop_auto("effect")          # picked for the old song
            self.fx_director.last = {"op": "flush", "preset": None, "removed": sorted(old), "why": why,
                                     "at_pts": round(self._pts_now(), 3)}
            self._room_fx()
        except SessionError as e:
            log.warning("[%s] song-end effects flush failed: %s", self.id, e.detail)
        except Exception:
            log.exception("[%s] song-end effects flush failed", self.id)

    def _spawn_track_cue(self, to: Any, via: Any, photon_at: Optional[float], at: str, why: str) -> None:
        asyncio.create_task(self._track_cue(to, via, photon_at, at, why))

    async def _track_cue(self, to: Any, via: Any, photon_at: Optional[float], at: str, why: str) -> None:
        try:
            if self._auto_task is not None:            # the director is mid-cut: let it land first
                await asyncio.shield(self._auto_task)
            body = {"to": to, "at": at, **({"via": via} if via is not None else {})}
            await self.cue(body, cause="auto", reason="track", detail=why, photon_at=photon_at)
        except SessionError as e:
            log.warning("[%s] song-end cue failed: %s", self.id, e.detail)
        except Exception:
            log.exception("[%s] song-end cue failed", self.id)

    # -- the details panel (hud.py; docs/LIVE_DIAGNOSTICS.md) -------------------------------------------------------
    def _hud_sync(self, now: float) -> None:
        """Loop thread (the tick, ~10 Hz): the panel on / off, and its text at 2 Hz (1 Hz when a build is slow)."""
        h = getattr(self.engine, "hud", None)
        if h is None:
            return
        if h.lamp is None:
            h.lamp = lambda: (self.runtime.signals or {}).get("beat", 0.0)
        h.on = bool(self.hud_wanted) and self.state not in ("ended", "failed")
        if not h.on or now - self._hud_t < self._hud_period:      # (as it fades out it keeps what it says)
            return
        self._hud_t = now
        from .hud import badge_line, encode
        if self.hud_wanted == "fps":
            h.set(*encode([badge_line(self)], [], big=True))
            return
        lines, warn = self.hud_lines(now)
        h.set(*encode(lines, warn))

    def hud_lines(self, now: Optional[float] = None, max_age: float = 0.0) -> tuple[list, list]:
        """The panel's lines (built now, or the last ones when younger than ``max_age``)."""
        now = time.monotonic() if now is None else now
        t, lines, warn = self._hud_lines
        if max_age > 0.0 and now - t < max_age:
            return lines, warn
        from .hud import BUILD_SLOW_MS, build_lines
        h = getattr(self.engine, "hud", None)
        t0 = time.perf_counter()
        try:
            lines, warn = build_lines(self, now, getattr(h, "ema_ms", None))
        except Exception as e:                       # the panel never takes anything down
            log.warning("[%s] details lines failed: %s", self.id, e)
            lines, warn = [f"{self.screen}: details unavailable ({type(e).__name__})"], [0]
        ms = (time.perf_counter() - t0) * 1000.0
        self._hud_period = 1.0 if ms > BUILD_SLOW_MS else 0.5
        self._hud_lines = (now, lines, warn)
        return lines, warn

    def hud_view(self) -> dict:
        """GET /api/sessions/{sid}/hud: the same lines, panel on or off (built at most once a second when off)."""
        h = getattr(self.engine, "hud", None)
        on = bool(h is not None and h.on)
        lines, warn = self.hud_lines(max_age=0.5 if on else 1.0)
        return {"on": on, "failed": getattr(h, "failed", None), "at": _iso(time.time()), "lines": lines,
                "warn": warn}

    def hud_summary(self) -> dict:
        h = getattr(self.engine, "hud", None)
        return {"on": bool(h is not None and h.on), "fps": self.hud_wanted == "fps", "failed": getattr(h, "failed", None),
                "rate_hz": round(1.0 / self._hud_period, 1) if h is not None and h.on else 0.0}

    BUILD_ON, BUILD_OFF = 0.5, 0.15

    def _build_tick(self, now: float) -> None:
        """A build in the music (music.context build_progress >= BUILD_ON): the head of Up next becomes a peak pick
        (the director's own pick for high energy), prepared now so the drop can cut to it at once (d4's G10)."""
        d = self.director
        b = self.mgr.music_feed.building(now)
        if self._building and b < self.BUILD_OFF:
            self._building = False
            return
        if self._building or b < self.BUILD_ON or not (d.armed and d.enabled):
            return
        self._building = True
        head = self.upnext.head("scene")
        if head is not None and head.get("origin") == "you":
            return                                   # the owner's next scene stays next
        # the peak in this mode's own words (the music's where the mode sets none), not fixed EDM ones (2b's audit)
        mood = list(d.direction.get("moods") or d.direction.get("music_moods") or BANDS["peak"][0])
        style = "wild" if (d.direction.get("transition_style") or "wild") != "gentle" else "gentle"
        peak = {**d.direction, "energy": max(0.85, float(d.direction.get("energy", 0.5))), "moods": mood,
                "transition_style": style}
        keep, d.direction = d.direction, peak
        try:
            got = d.pick_scene(self.mgr.presets.scenes, self.current_name, now)
            t = d.pick_transition(self.mgr.presets.transitions)
        finally:
            d.direction = keep
        if got is None:
            return
        self.upnext.add("scene", {"scene": got[0], "transition": t[0] if t else None, "origin": "auto",
                                  "transition_origin": "auto" if t else None, "why": f"{got[1]} for the drop",
                                  "why_words": "For the drop: the music is building", "hold": True}, at=0)
        self._upnext_edited()
        if self._pick_task is None and self.prepared_pick is None and self.state == "live":
            self._pick_task = asyncio.create_task(self._prepare_next())

    def _upnext_took(self, effect: Optional[str]) -> None:
        """An effect move added ``effect``: its queue entry (the first with that preset) is done."""
        for e in self.upnext.effects:
            if e["effect"] == effect:
                self.upnext.remove(e["id"])
                break

    async def fx_next(self, body: Optional[dict] = None) -> dict:
        """POST /api/sessions/{sid}/fx/next: change the effect now (the owner's Next for effects).  In a room the
        leader moves and the followers mirror it, like Next for scenes.  Body, all optional (owner 17 Oct, the Room
        page's effect controls): ``effect`` a preset to bring in (else the director's pick), ``replace`` the slot id
        to swap out ("none": add; else the oldest auto one), ``only`` true: every other auto effect goes too."""
        body = dict(body) if isinstance(body, dict) else {}
        scope = body.pop("scope", "room")
        if scope not in LOOK_SCOPES:
            raise ParamError("bad_scope", f"scope must be one of {list(LOOK_SCOPES)}")
        if scope == "screen":                        # a screen card's Next: this screen's effects are its own now
            self.own.add("fx")
        else:
            head = self.fx_source()
            if head is not None:
                return await head.fx_next(body)
        unknown = set(body) - {"effect", "replace", "only"}
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        eff, rep, only = body.get("effect"), body.get("replace"), bool(body.get("only"))
        if eff is not None and (not isinstance(eff, str) or eff not in self.mgr.presets.effects):
            raise ParamError("unknown_preset", f"unknown effect preset {eff!r}")
        ids = {st.id for st in self.fx.stack}
        if rep is not None and rep != "none" and rep not in ids:
            raise ParamError("bad_request", f"replace: no slot {rep!r} on the bus (have {sorted(ids)})")
        self._require("live")
        if self._fx_task is not None:                    # the director is mid-move: let it land first
            await asyncio.shield(self._fx_task)
        fd, now = self.fx_director, time.monotonic()
        autos = [st for st in self.fx.stack if getattr(st, "origin", "manual") == "auto"]
        if eff is None:
            move = fd.next_move(now, self.fx.stack, self.mgr.presets.effects, lambda n: self.mgr.cost_ms("effect", n),
                                self.pixels_ratio(), prefer=tuple(e["effect"] for e in self.upnext.effects))
            if move is None:                             # (next_move relaxes the stage rules before giving up)
                if not autos and len(self.fx.stack) >= MAX_BUS_SLOTS:
                    raise SessionError(409, "too_many_effects", f"at most {MAX_BUS_SLOTS} effects on the bus")
                raise SessionError(409, "no_effect", "no effect in the pool fits here right now")
            if rep is not None:
                move = FxMove("add" if rep == "none" else "swap", move.add, None if rep == "none" else rep, move.why,
                              level=move.level)
        else:
            old = None if rep == "none" else rep if rep is not None else (autos[0].id if autos else None)
            move = FxMove("swap" if old else "add", eff, old, f"chosen: {eff}")
        res = await self.fx.auto_move(move, fd.fade_s())
        if res is None:
            raise SessionError(409, "bad_state", f"session is {self.state}")
        if only:                                         # the one just added stays; every other auto effect goes
            keep_id = next((st.id for st in reversed(self.fx.stack)
                            if getattr(st, "origin", "manual") == "auto" and st.spec.preset == move.add), None)
            await self.fx.remove(lambda st: getattr(st, "origin", "manual") != "auto" or st.id == keep_id,
                                 fd.fade_s(), "only this effect")
        fd.last = {"op": move.op, "preset": move.add, "removed": move.remove, "why": move.why,
                   "at_pts": round(self._pts_now(), 3)}
        fd.done(time.monotonic(), move)                  # a full interval before the director's own next move
        self._upnext_took(move.add)
        self._room_fx()
        return {"op": move.op, "preset": move.add, "removed": move.remove, "why": move.why, "only": only}

    async def fx_clear(self, body: Optional[dict] = None) -> dict:
        """POST /api/sessions/{sid}/fx/clear: take effects off every screen in the room (owner 17 Oct): all of them,
        or ``effect`` (a preset name or a slot id).  The director leaves a cleared preset alone for 10 min and
        waits a full interval before its next move, so nothing comes straight back (the followers' mirror is
        cleared with it)."""
        body = dict(body) if isinstance(body, dict) else {}
        scope = body.pop("scope", "room")
        if scope not in LOOK_SCOPES:
            raise ParamError("bad_scope", f"scope must be one of {list(LOOK_SCOPES)}")
        if scope == "screen":
            self.own.add("fx")
        else:
            head = self.fx_source()
            if head is not None:
                return await head.fx_clear(body)
        unknown = set(body) - {"effect"}
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        eff = body.get("effect")
        self._require("live")
        if self._fx_task is not None:
            await asyncio.shield(self._fx_task)
        fd, now = self.fx_director, time.monotonic()
        hit = lambda st: eff is None or st.id == eff or st.spec.preset == eff or st.spec.effect == eff   # noqa: E731
        gone = sorted({st.spec.preset for st in self.fx.stack if hit(st) and st.spec.preset})
        mirrors = [] if "fx" in self.own else [f for f in self.room_peers() if f.fx_source() is self]
        for s in [self, *mirrors]:
            await s.fx.remove(lambda st: not hit(st), fd.fade_s(), "cleared")
        for p in gone:
            fd.quarantine(p, now)                        # out of its own picks for QUARANTINE_S (10 min)
        if eff is None:
            self.upnext.drop_auto("effect")
        fd.done(now, None)
        return {"cleared": gone, "stack": self.fx.summary().get("stack")}

    async def _prepare_next(self) -> None:
        epoch, gen = self._epoch, self._dir_gen
        try:
            pk = await self._pick_and_prepare()
            if (self._epoch != epoch or self._dir_gen != gen or self.state != "live"
                    or self.prepared_pick is not None or not self._is_head(pk)):
                self._retire(pk["src"], pk["trans"])
            else:
                self.prepared_pick = pk
                self._room_prepare(pk)
        except SessionError:
            pass
        except Exception:
            log.exception("[%s] auto: preparing the next pick failed", self.id)
        finally:
            self._pick_task = None

    async def _auto_cue(self, reason: str, detail: str) -> None:
        try:
            if self._pick_task is not None:             # a pre-prepare is in flight: use it
                await asyncio.shield(self._pick_task)
            at, photon_at, stagger = (self.director.auto or AUTO_DEFAULTS)["snap"], None, True
            via = None
            if reason == "room_event":              # show_service's section / drop / track: on its time, or the bar
                at, hint, self._event_hint = "bar", self._event_hint, None
                land, self._event_land = self._event_land, 0.0
                want, self._event_via = self._event_via, None
                stagger, self._event_sweep = not self._event_sweep, False
                earliest = time.monotonic() + self.sampler.lead + EVENT_MARGIN_S
                via_dur = None
                if want:                              # the a.d.'s move asks for a way in: one of its, by our weights
                    try:
                        room = (hint - earliest) / land if hint is not None and land > 0.0 else None
                        got = self.director.pick_transition(self.mgr.presets.transitions, want=want,
                                                            max_s=max(0.5, room) if room is not None else None)
                        if got is not None:
                            via = got[0]
                            d = (self.mgr.presets.transitions[via].get("params") or {}).get("duration_s")
                            via_dur = float(d) if isinstance(d, (int, float)) else None
                            pk = self.prepared_pick
                            if pk is not None:        # make it ready now, on the warmed scene: its REAL length (its
                                spec = self.mgr.presets.resolve_transition(via)   # music mappings move it) times
                                trans = await self._transition_ready(spec)        # the landing on the line
                                if self.prepared_pick is pk:
                                    self._retire(pk["trans"])
                                    pk.update(trans_spec=spec, trans=trans,
                                              why=f"{pk['why'].split(' via ')[0]} via {spec.name} (the move's)")
                                    via_dur, via = float(trans.duration_s), None
                                else:
                                    self._retire(trans)
                    except Exception:                 # (degrade, never refuse: its own transition stays)
                        log.debug("[%s] a move's transition could not be drawn", self.id, exc_info=True)
                        via = None
                if hint is not None and land > 0.0:   # the a.d.'s change: its line falls ``land`` of the way through
                    pk = self.prepared_pick           # the transition, so the new scene ARRIVES on the line
                    dur = via_dur if via_dur is not None else \
                        float(getattr((pk or {}).get("trans"), "duration_s", 0.0) or 0.0)
                    if hint >= earliest:
                        photon_at = max(earliest, hint - land * dur)
                elif hint is not None and hint >= earliest:
                    photon_at = hint
                if hint is not None and photon_at is None:
                    at = "beat"                       # its line can't be met on glass: the next beat, not a bar late
            res = await self.cue({"to": "auto", "at": at, **({"via": via} if via else {})}, cause="auto",
                                 reason=reason, detail=detail, photon_at=photon_at, stagger=stagger)
            ll, self._lyric_letter = self._lyric_letter, None
            if reason == "room_event" and ll is not None and ll[0] == getattr(self.mgr, "track_n", 0):
                got = res.get("scene") if isinstance(res, dict) and not res.get("skipped") else None
                if isinstance(got, str):
                    self._letter_scene.setdefault(ll, got)   # the letter's first scene in this song stays its own
        except SessionError as e:
            if self.state == "live":
                log.warning("[%s] auto cue failed: %s", self.id, e.detail)
                self.director.scene_done(time.monotonic())   # back off a full dwell
        except Exception:
            log.exception("[%s] auto cue failed", self.id)
            self.director.scene_done(time.monotonic())
        finally:
            self._auto_task = None

    def _initial_lead(self) -> float:
        p = self.profile
        frame = 1000.0 / p.fps
        self.lead_parts = {"server_ms": round(3 * frame, 1), "buffered_ms": float(p.target_buffer_ms),
                           "frame_ms": round(frame, 1), "photon_ms": self.photon_ms, "maestro_ms": 0.0,
                           "trim_ms": 0.0, "photon_source": self.photon_source, "measured": False}
        self.lead_ms = sum(v for k, v in self.lead_parts.items() if k.endswith("_ms"))
        return self.lead_ms

    def _update_lead(self, now: float) -> None:
        """R17 (approximate): server + the glass client's buffer (EMA) + 1 frame + photon + maestro + trim,
        recomputed at 1 Hz and slewed <= 20 ms/s except after an edge jump."""
        dt_s = min(5.0, now - self._lead_t) if self._lead_t else 1.0
        self._lead_t = now
        ring = getattr(self.engine, "server_ms", None)
        server = ring.summary()["p50"] if ring is not None else None
        stats = [c.stats for c in self.media.clients.values() if c.stats]
        bufs = [s["buffered_ms"] for s in stats if isinstance(s.get("buffered_ms"), (int, float))]
        jumps = sum(int(s.get("edge_jumps") or 0) for s in stats)
        jumped = jumps > self._edge_jumps
        self._edge_jumps = jumps
        if bufs:
            b = max(bufs)
            self._buffered_ema = b if self._buffered_ema is None or jumped else \
                self._buffered_ema + 0.3 * (b - self._buffered_ema)
        parts = self.lead_parts
        if server is not None:
            parts["server_ms"] = round(server, 1)
        if self._buffered_ema is not None:
            parts["buffered_ms"] = round(self._buffered_ema, 1)
        parts["measured"] = server is not None and self._buffered_ema is not None
        target = sum(v for k, v in parts.items() if k.endswith("_ms"))
        if jumped or self.lead_ms is None:
            self.lead_ms = target
        else:
            step = 20.0 * dt_s
            self.lead_ms += max(-step, min(step, target - self.lead_ms))
        self.sampler.lead = self.lead_ms / 1000.0

    def _inputs_tick(self, now: float) -> None:
        if now - self._lead_t >= 1.0:
            self._update_lead(now)
        online = self.sampler.freshness(now, self.sampler.snapshot()) is None
        locked = self._beat_grid(now) is not None
        state = (online, locked)
        if state != self._inputs_state and now - self._inputs_t >= INPUTS_EVENT_MIN_S:
            self._inputs_state, self._inputs_t = state, now
            self.emit("session.inputs", online=online, beat_locked=locked, stale=self.sampler.stale)
        masked = tuple(self.palette_masked_by())
        if (self.palette != self._palette_sent or masked != self._masked_sent) and now - self._palette_t >= 1.0:
            self._palette_sent, self._masked_sent, self._palette_t = self.palette, masked, now
            self.emit("session.palette", palette=self.palette, cause="set",
                      swatch=palettes.swatch(self.palette) if self.palette else None, palette_masked_by=list(masked))

    def palette_picked(self) -> bool:
        """A person PICKED the room's palette (show_service's room.look: source human or describe, not auto / "Let
        it choose", not From the art) and this session wears one.  Contract C6: then the palette wins over effects
        that repaint colour.  No fresh room.look (show_service quiet): not picked, so nothing changes."""
        return self.palette is not None and self.mgr.palette_picked(time.monotonic())

    def palette_masked_by(self) -> list[str]:
        """The effects on top that repaint colour (plugins.base.REPAINTS_COLOUR) while the palette is picked: the
        bus's (not bypassed) and the scene's own, by label.  [] while the palette is on auto (as before)."""
        if not self.palette_picked():
            return []
        reg = self.mgr.registry.effects
        out = [st.label for st in self.fx.stack if not st.bypass and repaints_colour(reg.get(st.spec.effect))]
        for e in getattr(self.current_scene, "fx_specs", None) or ():
            if repaints_colour(reg.get(e.effect)):
                ent = self.mgr.presets.effects.get(e.preset or "") or {}
                out.append(str(ent.get("label") or getattr(reg.get(e.effect), "label", "") or e.effect))
        return list(dict.fromkeys(out))

    def inputs(self) -> dict:
        """GET /api/sessions/{id}/inputs (LIVE_V1 1.1 §1.9 monitor)."""
        now = time.monotonic()
        snap = self.sampler.snapshot()
        sig = self.sampler.peek(now)
        feed = self.mgr.music_feed                 # the room's sound and clock, as the frames see them
        fsnap, fw, clk = feed.snapshot(), feed.liveness(now), feed.clock(now)
        csig = clock_signals(clk, now + self.sampler.lead) if clk else {}
        beat_src = feed_blend(sig, fsnap, fw, csig, feed.levels(now), feed.onset_pulse(now))
        tb = feed.tempo_bpm(now)
        r3 = lambda v: None if v is None else round(v, 4)  # noqa: E731
        out: dict = {"online": self.sampler.freshness(now, snap) is None, "stale": self.sampler.stale,
                     "liveness": round(self.sampler.w, 3), "fixture": self.fixture,
                     "age_ms": None if snap is None else round((now - snap.arrival) * 1000, 1),
                     "bus": self.mgr.inputs.status() if self.mgr.inputs is not None else {"configured": False}}
        if snap is not None:
            raw = dict(snap.raw)
            raw["rgb"] = [round(c, 4) for c in raw["rgb"]]
            out["values"] = raw
            slow = snap.slow
            out["derived"] = {"activity_slow": r3(slow["activity_slow"]), "level_slow": r3(slow["level_slow"]),
                              "rgb_slow": [round(c, 4) for c in slow["rgb_slow"]]}
            out["follower"] = {**snap.follower,
                               "period_ms": None if snap.period is None else round(snap.period * 1000, 1),
                               "last_edge_age_ms": None if snap.last_edge is None
                               else round((now - snap.last_edge) * 1000, 1)}
        else:
            out["values"], out["derived"], out["follower"] = None, {}, {}
        out["derived"].update(bpm=r3(sig["bpm"]), beat_confidence=r3(sig["beat_confidence"]),
                              beat_phase=r3(sig["beat_phase"]), beat=r3(sig["beat"]),
                              beat_locked=sig["beat_locked"], beat_follow=self.beat_follow,
                              beat_source=beat_src or ("desk" if self.sampler.w > 0.0 else None),
                              bpm_source="desk" if sig["bpm"] is not None else None)
        out["feed"] = None if fsnap is None else {
            "live": round(fw, 3), "age_ms": round((now - fsnap.t) * 1000, 1), "energy": r3(fsnap.energy),
            "energy_fast": r3(feed.energy_now(now)), "activity": r3(fsnap.activity),
            "activity_slow": r3(fsnap.activity_slow), "drive": r3(fsnap.drive), "punch": r3(fsnap.punch),
            "onset": r3(fsnap.onset_last), "onset_mean": r3(fsnap.onset_mean), "onset_n": fsnap.onset_n,
            "onset_age_ms": None if fsnap.onset_t is None else round((now - fsnap.onset_t) * 1000, 1),
            "section": fsnap.section_id, "tempo_bpm": r3(tb),
            "clock": None if clk is None else {k: clk.get(k) for k in ("bpm", "conf", "gate", "state", "epoch")}}
        if csig:                                   # the clock's beat, not the desk follower's
            out["derived"].update(beat_phase=r3(csig.get("beat_phase")), beat=r3(csig.get("beat", sig.get("beat"))),
                                  beat_confidence=r3(csig.get("beat_confidence")))
            if clk.get("gate") == "beat":
                out["derived"].update(bpm=r3(float(clk["bpm"])), beat_locked=True)
        sure = (clk or {}).get("gate") == "beat"
        if tb is not None and (sure or not sig["beat_locked"]):   # the mappings' tempo (a locked desk's stays shown)
            out["derived"].update(bpm=r3(tb), bpm_source="clock" if sure else "clock_tentative")
        mg = self._music_grid(now)
        out["cuts_on"] = None if self._beat_grid(now) is None else "show_service clock" if mg is not None \
            else "lighting desk pulse"
        out["clock"] = None if mg is None else {"bpm": round(60.0 / mg[1], 2)}
        ex = self.runtime.extra or {}
        mw = ex.get("music_w")
        music_signals(sig, ex, self.sampler.w if mw is None else mw, None if mw is None else feed.energy_now(now), fw)
        sig.update({k: ex.get(k) for k in PIANO_LEVELS}, **piano_envelopes(ex, now))
        out["signals"] = {k: r3(sig.get(k)) for k in BIND_SIGNALS}
        out["section_follow"] = round(self.runtime.follow, 3)      # how far section mappings follow live now
        out["music_response"] = feed.response.describe()          # config/live/music_response.json, as loaded
        out["avail"] = {k: round(v, 3) for k, v in self.runtime.avail.items()}
        out["epoch"] = list(self.runtime.epoch)
        out["colour"] = {"maestro": sig.get("colour"), "amount": round(self.runtime.colour_avail, 3),
                         "scene": round(getattr(getattr(self.current_scene, "modulation", None), "colour_amount",
                                                lambda: 0.0)(), 3)}
        mod = getattr(self.current_scene, "modulation", None)
        out["bindings"] = mod.describe() if mod is not None else []
        out["fx_bindings"] = self.fx.bindings()
        out["masters"] = self.runtime.masters()
        self.runtime.inputs_view(out, now)        # the beat ladder's rung (derived.beat_source) and the pivots
        out["lead"] = {"total_ms": None if self.lead_ms is None else round(self.lead_ms, 1), **self.lead_parts}
        ds = self.following() or self                  # who directs this screen (the room's leader, else itself)
        nx = ds.director.next_eligible(now)
        out["auto"] = {**nx, "armed": self.director.armed, "enabled": self.director.enabled,
                       "pending_change": ds.director.latched, "last_decision": ds.director.last}
        out["music"] = ds._music_status(now)
        out["room"] = self.room_status()
        return out

    def _music_status(self, now: float) -> dict:
        st = self.music.status(now)
        lc = st.get("last_change")
        if lc:
            st["last_change"] = {"cause": lc["cause"], "at_pts": self._in_pts(lc["at"] - now)}
        return st

    # -- engine callbacks (loop thread) ----------------------------------------------
    def _hdr_sync(self) -> None:
        """Who watches has changed. The stream of a screen whose live block says HDR is HDR for everyone (media.takes_hdr)."""
        if self.hdr:
            log.info("[%s] HDR: %s", self.id, "an HDR screen is watching" if self.media.takes_hdr() else "no HDR screen is watching: the pages convert it")

    def on_encoder_config(self, cfg, config_msg: dict, init_msg: bytes) -> None:
        if self.state == "ended":
            return
        self.media.set_config(config_msg, init_msg)
        for note in cfg.notes:
            log.info("[%s] %s", self.id, note)

    def on_media(self, frame_id: int, key: bool, msg: bytes) -> None:
        if self.state == "ended":
            return
        if key and not self.ready:
            self.ready = True
            if self.state == "starting":
                self.set_state("holding")
            self.emit("session.ready")
        self.media.on_frame(frame_id, key, msg)

    def on_panel(self, way: str, pts: float, seconds: float, sound: Optional[str]) -> None:
        """The picture that covers the scene moves "up" or "down" from ``pts`` for ``seconds``, with that ``sound`` (or none)."""
        if self.state not in ("ended", "failed"):
            self.emit("session.panel", way=way, pts=round(pts, 6), seconds=round(seconds, 3), sound=sound)

    def on_transition(self, kind: str, phase: str, pts: float, tid: int, superseded: bool) -> None:
        if self.state in ("ended", "failed"):
            return
        extra = {"superseded": True} if superseded else {}
        self.emit("session.transition", kind=kind, phase=phase, pts=round(pts, 6), **extra,
                  **self.cue_info.get(tid, {}))
        if phase != "done":
            return
        self.cue_info.pop(tid, None)
        if self.inflight.pop(tid, None) is not None:
            self.director.scene_done(time.monotonic())        # dwell runs from the previous done (R11)
            if self.director.armed:
                self._emit_director()
            self._release_pending()
        if kind == "in" and tid == self.in_tid and self.state == "entering":
            self.set_state("live")
        elif kind == "out" and tid == self.exit_tid and self.state == "exiting" and not superseded:
            self.hold_pts = round(pts, 6)
            self.set_state("held")
            self.emit("session.held", hold_pts=self.hold_pts)

    def on_degrade(self, info: dict) -> None:
        """The degradation controller stepped (degrade.py, in the engine): session.degrade, the panel's line; its fps
        step reaches the media hub's backlog.  The effects are never trimmed (owner, 21 Oct: "degrade, never refuse")."""
        if self.state in ("ended", "failed"):
            return
        self.degrade = dict(info)
        if info.get("out_fps"):
            self.media.fps = info["out_fps"]
        self.emit("session.degrade", **{k: info.get(k) for k in ("level", "step", "steps", "why", "since", "text",
                                                                  "out_fps", "floor", "load")})

    def on_fx(self, info: dict) -> None:
        if self.state in ("ended", "failed"):
            return
        if "bus" in info:
            self.fx.on_bus(info["bus"] == "open")
        if info.get("retired"):
            self.fx.on_retired(info["retired"])

    def on_plugin_error(self, info: dict) -> None:
        """A plug-in failed in render and was substituted (C.2)."""
        if self.state in ("ended", "failed"):
            return
        kind, name = info.get("kind"), info.get("name")
        count = self.mgr.note_plugin_error(kind, name, info.get("detail"), self.id)
        self.plugin_error_count += 1
        slow = info.get("reason") == "slow"
        extra: dict = {}
        if slow:                                   # the GPU guard stopped it (a hang): recorded for the whole process
            self.slow_trips += 1
            self.mgr.note_slow(info, self.id)
            extra = {k: info.get(k) for k in ("reason", "gpu_ms", "budget_ms", "why")}
        slot = info.get("slot")
        if kind == "effect" and info.get("where") == "bus" and slot:
            st = self.fx.by_engine_id(slot)
            if st is not None and st.origin == "auto" and st.spec.preset:
                self.fx_director.quarantine(st.spec.preset, time.monotonic(), session=True)
            slot = self.fx.on_slot_failed(slot, info.get("detail") or "") or (st.id if st else slot)
        self.emit("session.plugin_error", kind=kind, name=name, preset=info.get("preset"),
                  **({"slot": slot} if slot else {}), phase=info.get("phase", "render"), action=info.get("action"),
                  detail=info.get("detail"), count=count, **extra)
        if kind == "source" and info.get("obj_id") == id(self.current_scene) and self.state in LIVE_STATES \
                and not self.exited and not self._recovering:
            asyncio.get_running_loop().create_task(self._recover(info))

    def _safe_scene(self, failed: str, source: Optional[str]) -> Optional[dict]:
        """Where a scene over its GPU budget recovers to: the previous scene, else a core scene (the entry scene,
        else the director's pick among core presets, config/live first).  None: nothing safe."""
        mgr = self.mgr

        def usable(spec: Optional[SceneSpec]) -> bool:
            return spec is not None and spec.name != failed and spec.source != source

        slow_fx: set = set()
        if usable(self.prev_spec):
            return spec_body(self.prev_spec, slow_fx)
        if usable(self.entry_spec) and origin_of(self.entry_spec.source) == "core":
            return spec_body(self.entry_spec, slow_fx)
        scenes = mgr.presets.scenes
        core = {n: p for n, p in scenes.items() if n != failed and p.get("source") != source
                and origin_of(str(p.get("source"))) == "core" and self.auto_ok("source", p.get("source"))}
        curated = {n: p for n, p in core.items() if n in mgr.presets._file.get("scene", {})} or core
        got = self.director.pick_scene(curated, self.current_name, time.monotonic()) if curated else None
        if got is not None:
            return {"preset": got[0]}
        return {"preset": sorted(curated)[0]} if curated else None

    async def _recover(self, info: dict) -> None:
        """The scene on screen failed: cue the director's pick (else the entry scene) over a 1 s crossfade.  A scene
        over its GPU budget goes back to the previous scene, else a core scene."""
        self._recovering = True
        failed = self.current_name
        try:
            self.director.quarantine_preset(failed, time.monotonic())
            via = {"transition": "crossfade", "params": {"duration_s": 1.0}}
            held = self.director.auto is not None and not self.director.enabled and self.current_spec is not None
            if info.get("reason") == "slow" and not held:
                to = self._safe_scene(failed, info.get("name"))
                if to is None:
                    self.emit("session.warning", detail=f"{failed} is over its GPU budget and no safe scene is "
                                                        f"known: showing black until the next cue")
                    return
                await self.cue({"to": to, "via": via, "at": "now"}, cause="auto", reason="plugin_error",
                               detail=f"{failed} over its GPU budget: {info.get('detail')}")
                return
            if held:
                # The director is off: the session is held on one scene (Fireside's fire), and a failure (or a
                # frame over its GPU budget) must not put some other scene on the screen (owner, 21 Dec: "should
                # never happen").  The scene itself is
                # cued again, built afresh: a failure after its file was reloaded under it clears this way.  At
                # most three times a minute; after that it is left as the engine has it until the next cue.
                now = time.monotonic()
                self._retried = [t for t in self._retried if now - t < 60.0] + [now]
                if len(self._retried) > 3:
                    self.emit("session.warning", detail=f"{failed} keeps failing in render and the director is "
                                                        f"off: left until the next cue")
                    return
                spec = self.current_spec
                tries = [spec_body(spec)] + ([{"preset": spec.preset}] if spec.preset else [])
                for i, body in enumerate(tries):             # its settings as they were; else the preset's own
                    try:
                        await self.cue({"to": body, "via": via, "at": "now"}, cause="auto", reason="plugin_error",
                                       detail=f"{failed} failed: {info.get('detail')}; the director is off, so "
                                              f"the same scene again")
                        return
                    except Exception:
                        if i == len(tries) - 1:
                            raise
                return
            if self.director.auto is not None:
                to: Any = "auto"
            else:
                e = self.entry_spec
                if e.name == failed:
                    self.emit("session.warning", detail=f"{failed} failed in render and is the entry scene: "
                                                        f"showing black until the next cue")
                    return
                to = {"preset": e.preset} if e.preset else {"source": e.source, "params": e.params}
            await self.cue({"to": to, "via": via, "at": "now"}, cause="auto", reason="plugin_error",
                           detail=f"{failed} failed: {info.get('detail')}")
        except Exception as e:
            log.warning("[%s] recovery cue after a plug-in error failed: %s", self.id, e)
        finally:
            self._recovering = False

    def on_failed(self, detail: str) -> None:
        if self.state in ("ended", "failed"):
            return
        log.error("[%s] failed: %s", self.id, detail)
        self.error = detail
        self.emit("session.error", detail=detail)
        self.set_state("failed")
        self.media.end()
        asyncio.get_running_loop().run_in_executor(None, self.engine.stop)

    # -- reporting ---------------------------------------------------------------
    def summary(self) -> dict:
        e = self.engine.summary()
        ds = self.following() or self                  # who directs this screen (the room's leader, else itself)
        nx = ds.director.next_eligible(time.monotonic())
        return {
            # "profile" as asked (room matches it when it adopts a session); "profile_live" what runs, after the
            # screen's fps switch (change 5: hevc-2160p30 asked, hevc-2160p60 live on a 60 fps screen)
            "session": self.id, "screen": self.screen, "state": self.state,
            "profile": getattr(self, "profile_asked", None) or self.profile.name, "profile_live": self.profile.name,
            "created_at": _iso(self.created_at), "scene": self.scene_spec.name,
            "clients": len(self.media.clients), "frames": e["frames"], "late_frames": e["late_frames"],
            "render_ms": e["render_ms"], "encode_queue": e["encode_queue"],
            # additive fields
            "gpu": self.gpu, "codec": self.profile.codec, "w": self.profile.w, "h": self.profile.h,
            "fps": self.profile.fps, "color_trc": self.profile.color_trc,
            "scene_params": self.scene_spec.params,
            "scene_state": e.get("scene_state"),        # the scene's own live_state (log_fire: power, flare, logs)
            "transitions": {"in": self.t_in.name, "out": self.t_out.name},
            "hold_pts": self.hold_pts, "error": self.error, "end_reason": self.end_reason,
            "encoder": e.get("encoder"), "encoder_fallback": e.get("encoder_fallback"),     # nvenc | ffmpeg (change 2)
            "worker": getattr(self.engine, "worker", None),        # change 3: {mode proc|inproc, pid, fallback} or None
            "expires_in_s": None if self.state == "ended" else round(self.expires_at - time.monotonic(), 1),
            "stats": {**{k: e[k] for k in ("rendered", "repeats", "resyncs", "frames_encoded", "write_ms", "slip_ms",
                                           "host_ms", "encode_ms", "bitrate_mbps")},
                      **{k: e.get(k) for k in ("cpu_ms", "runq_ms", "blocked_ms", "content_fps", "content_frames",
                                               "held_frames", "probe_frames")},     # W0.2, W1.7
                      **{k: e.get(k) for k in ("encode_cpu_ms", "slot_to_packet_ms", "forced_idrs")},   # change 2
                      "gc_ms": e.get("gc_ms")},                                   # paced GC in a render worker
            "client_stats": self.media.summary(),
            "hdr": None if not self.hdr else {"players": self.media.takes_hdr(), **(e.get("hdr") or {})},
            # LIVE_V1 1.1 (R22)
            "current_scene": self.current_name, "scene_bindings": self.scene_spec.bindings,
            "cue": {"pending": None if self.pending is None else {
                        k: self.pending.get(k) for k in ("cue_id", "cause", "scene", "transition", "at_pts")},
                    "last": self.last_cue, "in_flight": len(self.inflight)},
            "auto": None if self.director.auto is None else {
                **self.director.auto, "armed": self.director.armed, "seed": self.director.seed,
                "fx": {**(self.director.auto.get("fx") or AUTO_FX_DEFAULTS), "armed": ds.fx_director.armed},
                "eligible_at_pts": self._in_pts(nx["eligible_in_s"]),
                "dwell_s_effective": nx["dwell_s"], "dwell_from": nx["dwell_from"],
                "taste": self._taste_status(ds)},
            "upnext": self.upnext_view(), "own": sorted(self.own), "hud": self.hud_summary(),
            "direction": self.direction, "palette": self.palette, "palette_transition_s": self.palette_s,
            "direction_effective": self.direction_effective, "music": ds._music_status(time.monotonic()),
            "music_fields": music_fields(ds.direction, ds.music.proposal, ds.music.m),
            "room": self.room_status(),
            "palette_masked_by": self.palette_masked_by(),     # contract C6: effects on top repainting the picked palette
            "masters": self.runtime.masters(), "fixture": self.fixture, "beat_follow": self.beat_follow,
            "level": self.level,
            "lead_ms": None if self.lead_ms is None else round(self.lead_ms, 1),
            # effects layer (EFFECTS_LAYER_DESIGN D.2)
            "fx": self.fx.summary(),
            "current_scene_effects": [{"effect": e.effect, "preset": e.preset,
                                       "stage": getattr(self.mgr.registry.effects.get(e.effect), "stage", None)}
                                      for e in (getattr(self.current_scene, "fx_specs", None) or ())],
            "plugin_errors": self.plugin_error_count,
            # GPU frame-time guard
            "slow_trips": self.slow_trips, "gpu_guard": e.get("gpu_guard"),
            # change 5: the degradation controller {level, step, why, since, text, out_fps, ...} (degrade.py)
            "degrade": e.get("degrade") or self.degrade,
            # the room ensemble: this screen's (k, n) across the live screens (ensemble.segment), else None
            "segment": list(self.runtime.extra["segment"]) if isinstance((self.runtime.extra or {}).get("segment"),
                                                                         (list, tuple)) else None,
        }

    def _taste_status(self, ds: "Session") -> dict:
        """GET session auto.taste: the context the room's taste is read in, the scene on screen's multiplier, the
        songs its plug-in has run (VARIANT_CHAIN_MAX) and the store's signal counts (GET /dev/taste: all of it)."""
        t = getattr(self.mgr, "taste", None)
        ctx = context_of(ds.direction_effective)
        src = (self.mgr.presets.scenes.get(self.current_name or "") or {}).get("source")
        ch = ds._variant_chain
        return {"context": ctx, "scene": round(self.mgr.taste_weight(src, ds.direction_effective), 3) if src else None,
                "songs_on_plugin": ch["songs"] if ch is not None and ch["plugin"] == src else None,
                "counts": None if t is None else t.summary()["counts"]}

    def snapshot_events(self) -> list[dict]:
        base = {"session": self.id, "screen": self.screen}
        out = [{"type": "session.state", **base, "state": self.state}]
        if self.state == "held" and self.hold_pts is not None:
            out.append({"type": "session.held", **base, "hold_pts": self.hold_pts})
        return out


class SessionManager:
    def __init__(self, *, registry: Registry, presets: Presets, events, max_sessions: int = 4,
                 public_base: Optional[str] = None, inputs: Optional[ShowInputs] = None,
                 latency_file: Optional[Any] = None, switches_file: Optional[Any] = None):
        self.registry = registry
        self.presets = presets
        self.events = events
        self.max_sessions = max_sessions
        self.public_base = public_base.rstrip("/") if public_base else None
        self.sessions: dict[str, Session] = {}
        self._screen_seen: dict[str, float] = {}     # screen -> last tick it had a session live here
        self._screen_room: dict[str, Optional[str]] = {}   # screen -> the room of its last live session (F3)
        self.idempotency: dict[str, str] = {}
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self._gpu_cache: tuple[float, list[dict]] = (0.0, [])
        self._creating: dict[Any, asyncio.Future] = {}   # slot (idempotency key or a token) -> done future
        self._creating_ids: dict[Any, str] = {}          # slot -> the session id being created
        self.inputs = inputs                             # the show bus (None: no --show-bus)
        self.latency_file = latency_file
        self.warmed: set[int] = set()                    # GPUs whose plug-in kernels are loaded
        self.warming: dict[int, asyncio.Future] = {}     # a warm in progress per GPU (server start or a session)
        self.plugin_errors: dict[tuple[str, str], dict] = {}   # (kind, name) -> {count, sessions, last_*}
        self.library: Any = None                         # library.Library (dev: costs, thumbnails)
        self.slow: dict[tuple[str, str], dict] = {}      # (kind, plug-in) -> the GPU guard's trip (process-wide)
        self.slow_trips = 0
        self.calibration = Calibration()                 # tools/calibrate.py's per-GPU costs (re-read on change)
        self._gpu_cost: dict = {}                        # gpu -> deque of (measured / calibrated) scene costs
        self._gpu_slow_logged: dict = {}
        self.ratings: Any = None                         # the owner's Library ratings (ratings.Ratings; make_app)
        self.taste: Any = None                           # the room's Next / by-hand / Keep (taste.Taste; make_app)
        self.late: Any = None                            # scenes measured running late per GPU (late.LateStore)
        self.throttle: Any = None                        # the Room page's Throttle GPU switch (throttle.Throttle)
        self.rooms = rooms.RoomMap()                     # screen -> room (rooms.json): one director per room
        self.switches = (StreamSwitches(switches_file) if switches_file is not None    # stream_switches.json
                         else StreamSwitches.in_dir(getattr(presets, "dir", None)))  # (change 2; switches.py)
        self.room_direction: Optional[dict] = None       # show_service's last room.direction (on_room_message)
        self.music_feed = MusicFeed(getattr(presets, "music_response", None))   # show_service's music.* (+ config)
        self.room_events_ring: collections.deque = collections.deque(maxlen=8)   # (wall s, kind, detail)
        self.track_n = 0                                 # +1 per new song (room.event track_change): the gallery's
        self._track_last: Any = None                     # picture set holds until the song changes (music_dir.track)
        self.room_why: Optional[tuple[dict, float]] = None    # show_service's room.why (data, arrival)
        self.room_look: Optional[dict] = None             # show_service's last room.look palette: {picked, name, t}
        self.room_leaders: dict[str, str] = {}           # room -> its leader's session id (kept while it is live)
        self.workers: Any = None                         # workers.WorkerPool (make_app); None: every screen in-process
        self._broken_names: tuple = (None, frozenset())

    def note_plugin_error(self, kind: Optional[str], name: Optional[str], detail: Optional[str], sid: str) -> int:
        rec = self.plugin_errors.setdefault((str(kind), str(name)), {"count": 0, "sessions": []})
        rec["count"] += 1
        if sid not in rec["sessions"]:
            rec["sessions"] = (rec["sessions"] + [sid])[-8:]
        rec["last_detail"] = detail
        rec["last_at"] = _iso(time.time())
        return rec["count"]

    def plugin_error_list(self) -> list[dict]:
        return [{"kind": k, "name": n, **v} for (k, n), v in sorted(self.plugin_errors.items())]

    # -- GPU frame-time guard and the vetted pool ----------------------------------------
    def note_slow(self, info: dict, sid: str) -> dict:
        """The GPU guard stopped a plug-in (a hang, any session): recorded for the catalog and the diagnostics,
        never benched (owner, 18 Oct: no gates; the directors may pick it again)."""
        key = (str(info.get("kind")), str(info.get("name")))
        wall = time.time()
        rec = self.slow.setdefault(key, {"count": 0, "first_at": _iso(wall)})
        rec.update(count=rec["count"] + 1, ms=info.get("gpu_ms"), budget_ms=info.get("budget_ms"),
                   why=info.get("why"), profile=info.get("profile"), session=sid, at=_iso(wall))
        self.slow_trips += 1
        return rec

    def slow_runtime_list(self) -> list[dict]:
        return [{"kind": k, "name": n, "source": "runtime", "status": "slow", **v}
                for (k, n), v in sorted(self.slow.items())]

    def slow_list(self) -> list[dict]:
        """The catalog's ``slow`` list: GPU guard trips, then calibration entries that are not ok."""
        return self.slow_runtime_list() + self.calibration.problems()

    def slow_for(self, kind: str, name: str) -> Optional[dict]:
        """One plug-in's slow mark for the library (a trip, else a calibration entry that is not ok)."""
        rec = self.slow.get((kind, name))
        if rec is not None:
            return {"source": "runtime", "status": "slow", **rec}
        p = self.calibration.plugins().get(name)
        if isinstance(p, dict):
            for k, e in sorted(p.items()):
                if k.startswith("gpu") and isinstance(e, dict) and not Calibration.ok(e):
                    st = e.get("status")
                    return {"source": "calibration", "gpu": k[3:], "calibration": st,
                            "status": "broken" if st in ("hung", "error") else "slow",
                            "ms": e.get("fit_p95") if e.get("fit_scale") else e.get("p95"),
                            "budget_ms": e.get("budget_ms")}
        return None

    def broken_names(self) -> frozenset:
        reg = self.registry
        key = (reg.rev, len(reg.broken))
        if self._broken_names[0] != key:
            self._broken_names = (key, frozenset(str(b.get("name")) for b in reg.broken.values()))
        return self._broken_names[1]

    def rating_weight(self, kind: str, plugin: Optional[str]) -> float:
        """How much the auto-directors favour a plug-in by its Library rating (ratings.STAR_WEIGHT); 1.0 unrated."""
        return 1.0 if self.ratings is None else self.ratings.weight(kind, plugin)

    def calibrated_cost(self, plugin: Optional[str], gpus: Any, pixels_ratio: float = 1.0) -> float:
        """A plug-in's calibrated cost on the slowest of these GPUs for it: the calibration's p95 (4K ms) scaled to
        the pixels; 0.0 where it was never measured (or hung or failed there: the vetted pool's business)."""
        cost = 0.0
        for g in gpus or ():
            e = self.calibration.entry(plugin, g) if plugin else None
            p95 = e.get("p95") if e is not None and e.get("status") not in ("hung", "error") else None
            if isinstance(p95, (int, float)) and not isinstance(p95, bool) and p95 > 0:
                cost = max(cost, float(p95) * max(1e-6, pixels_ratio))
        return cost

    def throttle_weight(self, kind: str, plugin: Optional[str], gpus: Any, pixels_ratio: float = 1.0) -> float:
        """x a scene source's or an effect's auto-pick weight while the Throttle GPU switch is on (throttle.py): far
        less for one that is heavy on any of these GPUs, unless the owner rated it well; 1.0 otherwise.  Never 0."""
        th = self.throttle
        if th is None or not th.on or not plugin or kind not in ("source", "scene", "effect"):
            return 1.0
        stars = self.ratings.stars(kind, plugin) if self.ratings is not None else 0
        return th.weight(kind, self.calibrated_cost(plugin, gpus, pixels_ratio), stars)

    def throttle_view(self) -> dict:
        """GET /api/throttle: the switch, its numbers, and how many plug-ins it turns down at 4K on this machine's
        calibrated GPUs (the heavy ones the owner has not rated well) and how many heavy ones his stars spare."""
        th = self.throttle
        if th is None:
            return {"on": False, "available": False}
        t = th.table()
        gpus = sorted({k[3:] for p in self.calibration.plugins().values() if isinstance(p, dict)
                       for k in p if k.startswith("gpu")})
        down, spared = {"effect": 0, "scene": 0}, {"effect": 0, "scene": 0}
        for name, p in self.calibration.plugins().items():
            kind = p.get("kind") if isinstance(p, dict) else None
            k = "scene" if kind == "source" else kind
            if k not in down or not th.heavy(k, self.calibrated_cost(name, gpus)):
                continue
            if self.rating_weight(kind, name) == 0.0:
                continue                                 # rejected in the Library: never auto-picked anyway
            stars = self.ratings.stars(kind, name) if self.ratings is not None else 0
            (spared if stars >= t["spare_stars"] else down)[k] += 1
        return {"on": th.on, "available": True, "at": th.at, **t,
                "turned_down": {"effects": down["effect"], "scenes": down["scene"]},
                "spared": {"effects": spared["effect"], "scenes": spared["scene"]}}

    def taste_weight(self, plugin: Optional[str], direction: Optional[dict]) -> float:
        """How much the scene director favours a plug-in by what people did with it (taste.py), in the direction's
        context (its genre word); 1.0 with no signals."""
        t = getattr(self, "taste", None)
        return 1.0 if t is None else t.multiplier(plugin, context_of(direction))

    def fx_taste_weight(self, preset: str, scene: Optional[str], direction: Optional[dict]) -> float:
        """How much the FX director favours an effect preset by the room's "This is good": its own and its pair's
        with the scene on screen (taste.py), at most FX_MULT_MAX; 1.0 with no signals."""
        t = getattr(self, "taste", None)
        if t is None or not preset:
            return 1.0
        ctx = context_of(direction)
        m = t.multiplier(fx_key(preset), ctx)
        if scene:
            m *= t.multiplier(pair_key(scene, preset), ctx)
        return min(FX_MULT_MAX, m)

    def taste_signal(self, signal: str, plugin: Optional[str], direction: Optional[dict],
                     scene: Optional[str] = None) -> None:
        """A person's skip / like / keep for the room's taste (one store for every session; never raises)."""
        t = getattr(self, "taste", None)
        if t is None or not plugin:
            return
        try:
            t.record(signal, plugin, context_of(direction), scene=scene)
        except Exception:
            log.exception("taste: %s %s not recorded", signal, plugin)

    def auto_ok(self, kind: str, plugin: Optional[str], gpu: Optional[int] = None,
                budget_4k: Optional[float] = None) -> bool:
        """The vetted pool: may a director pick this plug-in on its own?  Not rejected in the Library and not
        broken; then the calibration entry for this GPU, when there is one, excludes only a hang or an error; otherwise
        core, or imported with a harness sheet (it rendered at least once).  No cost test (owner, 21 Oct: "degrade,
        never refuse": a slow plug-in plays and the stream degrades); ``budget_4k`` is no longer read."""
        if not plugin:
            return True
        if self.rating_weight(kind, plugin) == 0.0:      # rejected in the Library
            return False
        if plugin in self.broken_names():
            return False
        if gpu is not None:
            e = self.calibration.entry(plugin, gpu)
            if e is not None:
                return e.get("status") not in ("hung", "error")
        sheets, _ = vetting()
        return not (origin_of(plugin) == "imported" and plugin not in sheets)

    def source_listens(self, source: Optional[str]) -> tuple:
        cls = self.registry.sources.get(source or "")
        return tuple(getattr(cls, "listens", ()) or ())

    def notes_age(self) -> Optional[float]:
        """Seconds since any session's view last saw a note struck, None if none has (a fresh process: none)."""
        ts = [s.piano.played_t for s in list(self.sessions.values()) if s.piano.played_t is not None]
        return None if not ts else max(0.0, time.monotonic() - max(ts))

    def first_scene(self, p: dict, look: dict, leader: Optional[Session]) -> SceneSpec:
        """A session created with scene "auto": the room leader's scene when joining a room (the screens start
        together), else the director's weighted pick from the auto pool for this direction (vetted pool, ratings),
        falling back to the whole vetted pool when the auto pool has nothing that fits."""
        pixels = p["profile"].w * p["profile"].h / (3840 * 2160)
        name, body = None, None
        if leader is not None and leader.screen != p["screen"]:
            spec = leader.current_spec or leader.scene_spec
            name = spec.name
            if not leader.director.enabled and spec.preset:            # held on it: as it is set there
                body = rooms.room_body(spec, self.presets)
        if name is None or name not in self.presets.scenes:
            body = None
            budget = trip_budget_ms(p["profile"].fps) / max(1e-6, pixels)
            for auto in (look.get("auto"), None):
                d = Director(auto, look.get("direction") or dict(DIRECTION_DEFAULTS, moods=[]))
                d.vet = lambda kind, plugin: self.auto_ok(kind, plugin, p["gpu"], budget)
                d.rate = lambda kind, plugin: (self.rating_weight(kind, plugin)        # stars; Throttle GPU
                                               * self.throttle_weight(kind, plugin, (p["gpu"],), pixels))
                d.listens = self.source_listens      # no MIDI heard: notes scenes nearly never (d1543b06)
                d.notes_age = self.notes_age
                from .lyric_feed import clips_playing, pictures_playing
                d.pictures_n = pictures_playing
                d.clips_n = clips_playing
                d.taste = self.taste_weight          # the room's taste (taste.py)
                got = d.pick_scene(self.presets.scenes, None, time.monotonic())
                if got is not None:
                    name = got[0]
                    break
        if name is None:
            raise ParamError("empty_pool", "scene \"auto\": no scene in the pool can run here")
        log.info("first scene (auto) for %s: %s", p["screen"], name)
        return self.fit_scene(self.presets.resolve_scene(body or name), p["gpu"], pixels)

    SLOW_N = 60             # samples kept per GPU (two minutes of one live screen)
    SLOW_MIN_N = 10
    SLOW_MAX = 1.8          # at most this much slower than calibrated (a GPU shared with a busy job reads more)

    COST_POWER = 1.5
    COST_FLOOR = 1e-3

    def cost_weight(self, kind: str, plugin: Optional[str], gpu: Any, pixels_ratio: float = 1.0) -> float:
        """x a plug-in's auto-pick weight on this GPU for its measured cost: the calibration's p95 there (at 4K,
        scaled to the session's pixels) times the GPU's live slowdown, against the calibration's budget for its
        kind: 1.0 within it, (budget / cost) ** COST_POWER over it, never under COST_FLOOR (degrade, never refuse:
        a person may still pick it, and the director rarely).  1 Dec: glt_cross_zoom, calibrated 80 ms a frame on
        the P4000 (19.7 on the 4060), played at 85-91 ms a frame for 3.5 s and north's page stalled 47-59 times."""
        e = self.calibration.entry(plugin, gpu) if plugin else None
        if e is None or e.get("status") in ("hung", "error"):
            return 1.0
        p95, budget = e.get("p95"), e.get("budget_ms")
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in (p95, budget)):
            return 1.0
        cost = float(p95) * max(1e-6, pixels_ratio) * self.gpu_slowdown(gpu)
        if cost <= float(budget):
            return 1.0
        return max(self.COST_FLOOR, (float(budget) / cost) ** self.COST_POWER)

    FX_CACHE_S = 30.0

    def _scene_fx_plugins(self, scene: str) -> tuple:
        """The effect plug-ins a scene preset brings, as prepare sees them: resolve_scene is heavy pure Python, and a
        pick weighs every candidate, so it is kept 30 s (presets reload in place; a stale list only skews a weight).
        2 Dec: resolving every candidate on every pick held the GIL from an executor thread and the control loop sat
        70-190 ms in its media socket writes (46 holds in 9 min, from 3), and both TVs stalled together."""
        cache = self.__dict__.setdefault("_fx_cache", {})
        now = time.monotonic()
        hit = cache.get(scene)
        if hit is not None and now - hit[0] < self.FX_CACHE_S:
            return hit[1]
        try:
            fx = self.presets.resolve_scene(scene).effects       # as prepare sees them (each with its plug-in)
        except Exception:                                         # noqa: BLE001 - unknown: its own weight only
            fx = ()
        plugs = tuple(p for p in (getattr(es, "effect", None) for es in fx or ()) if p)
        cache[scene] = (now, plugs)
        return plugs

    def scene_weight_on(self, scene: str, gpu: Any, pixels_ratio: float = 1.0) -> float:
        """x a scene preset's auto-pick weight on this GPU: measured running late there (late.py), times the
        calibrated cost of the effects the scene brings with it (cost_weight; 2 Dec: song-photos-cube-wall's
        cube_grid, calibrated 17.9 ms on the P4000 against an effect's 2, ran at ~23 ms a frame).  Never 0."""
        w = self.late.weight(gpu, scene) if self.late is not None else 1.0
        for plug in self._scene_fx_plugins(scene):
            w *= self.cost_weight("effect", plug, gpu, pixels_ratio)
        return max(self.COST_FLOOR, w)

    def note_gpu_cost(self, gpu: int, ratio: float, scene: str = "") -> None:
        """A live scene's measured cost over its calibrated cost on this GPU (Session._cost_tick)."""
        if not math.isfinite(ratio) or ratio <= 0:
            return
        dq = self._gpu_cost.setdefault(gpu, collections.deque(maxlen=self.SLOW_N))
        dq.append(min(5.0, ratio))
        f = self.gpu_slowdown(gpu)
        last = self._gpu_slow_logged.get(gpu)
        if len(dq) >= self.SLOW_MIN_N and (last is None or abs(f - last) >= 0.1):
            self._gpu_slow_logged[gpu] = f
            log.info("calibration: GPU %s runs scenes x%.2f their calibrated cost now (median of %d; last %s x%.2f)",
                     gpu, f, len(dq), scene, ratio)

    def gpu_slowdown(self, gpu: Any) -> float:
        """How much slower this GPU renders scenes now than at calibration: the median of the live samples, 1.0
        until there are SLOW_MIN_N; never under 1 (fit_scene only ever lowers a scale with it), at most SLOW_MAX.
        1 Dec: the P4000 at 83 C ran 1202 MHz, calibrated (15 Oct) at ~1550."""
        dq = self._gpu_cost.get(gpu)
        if not dq or len(dq) < self.SLOW_MIN_N:
            return 1.0
        v = sorted(dq)
        med = v[len(v) // 2] if len(v) % 2 else 0.5 * (v[len(v) // 2 - 1] + v[len(v) // 2])
        return max(1.0, min(self.SLOW_MAX, med))

    def fit_scene(self, spec: SceneSpec, gpu: int, pixels_ratio: float = 1.0, explicit: bool = False) -> SceneSpec:
        """The calibration's ``fit_scale`` (measured at 4K on this GPU) as the scene's render_scale, scaled to the
        session's pixels; never raised above the spec's own value, and not when the cue sets render_scale."""
        if explicit or "render_scale" in spec.bindings or "render_scale" not in spec.params:
            return spec
        e = self.calibration.entry(spec.source, gpu)
        if e is None:
            return spec
        cls = self.registry.sources.get(spec.source)
        prop = cls.param_props().get("render_scale") if cls is not None else None
        if prop is None:
            return spec
        if getattr(cls, "fits_itself", False):
            # a scene that measures its own cost and fits itself to the card (log_fire: its physics steps) keeps
            # the picture size it asks for: shrinking it as well was the same budget taken twice (owner, 23 Dec:
            # "1920 ... is what we should be drawing at"; the P4000 drew the fire at 1420 from an old entry)
            return spec
        lo, hi = float(prop.get("minimum", 0.0)), float(prop.get("maximum", 1.0))
        r0 = float(spec.params["render_scale"])
        scale, why = r0, None
        fit = e.get("fit_scale")
        if not isinstance(fit, bool) and isinstance(fit, (int, float)) and fit > 0:
            s1 = max(lo, min(hi, min(1.0, float(fit) / math.sqrt(max(1e-6, pixels_ratio)))))   # cost ~ pixels
            if s1 < scale:
                scale, why = s1, f"fit_scale {float(fit):.2f}"
        # the GPU slower now than when it was calibrated (measured live, gpu_slowdown): its p95 at this scale, times
        # that, within the calibration's budget; only ever lower (never worse than the calibration alone)
        f = self.gpu_slowdown(gpu)
        p95, rc, budget = e.get("p95"), e.get("render_scale") or 1.0, e.get("budget_ms")
        if f > 1.0 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in (p95, rc, budget)):
            cost = float(p95) * (scale / float(rc)) ** 2 * max(1e-6, pixels_ratio) * f
            if cost > float(budget):
                s2 = max(lo, scale * math.sqrt(float(budget) / cost))
                if s2 < scale:
                    scale, why = s2, f"{why + ', ' if why else ''}GPU x{f:.2f} slower than calibrated"
        if why is None or scale >= r0:
            return spec
        log.info("calibration: %s on GPU %s at render_scale %.2f (%s)", spec.name, gpu, scale, why)
        return dataclasses.replace(spec, params={**spec.params, "render_scale": round(scale, 3)})

    def cost_ms(self, kind: str, name: str) -> Optional[float]:
        """4K bench ms of a preset / plug-in (lab harness or conformance), or None."""
        lib = self.library
        if lib is None:
            return None
        try:
            return lib.cost_ms(kind, name)
        except Exception:
            return None

    WARM_TRANSITIONS = ("cut", "crossfade")

    def warm_plugins(self, ctx) -> None:
        """Worker thread, first session on a GPU: set up the transitions config/live presets use (plus cut and
        crossfade, which recovery may start unprepared), so the usual ones are compiled before the render thread
        needs them.  Every other plug-in (hundreds) is set up and primed on demand when a cue prepares it (R20)."""
        names = sorted(set(self.WARM_TRANSITIONS) | self.presets.file_plugins("transition"))
        for name in names:
            cls = self.registry.transitions.get(name)
            if cls is None:
                continue
            try:
                t = cls(cls.validate({}))
                t.setup(ctx)
                t.close()
            except Exception:
                log.exception("warming transition %s failed", name)
        ctx.cp.cuda.get_current_stream().synchronize()

    async def ensure_warm(self, gpu: int, run: Callable[[], Any]) -> None:
        """Warm `gpu` once.  A caller arriving while a warm runs (e.g. the server-start one) waits on that warm;
        if it failed, the caller runs its own.  A failed warm is logged, never raised: plug-ins then compile on
        demand when a cue prepares them."""
        while gpu not in self.warmed:
            task = self.warming.get(gpu)
            if task is None:
                task = self.warming[gpu] = asyncio.ensure_future(self._warm(gpu, run))
                await asyncio.shield(task)
                return
            await asyncio.shield(task)

    async def _warm(self, gpu: int, run: Callable[[], Any]) -> None:
        t0 = time.monotonic()
        try:
            await run()
            self.warmed.add(gpu)
            log.info("GPU %d warm in %.1f s", gpu, time.monotonic() - t0)
        except Exception:
            log.exception("warming GPU %d failed", gpu)
        finally:
            self.warming.pop(gpu, None)

    def warm_gpu(self, gpu: int) -> None:
        """Worker thread, server start: a small throwaway context on `gpu`, then warm_plugins, so the first live
        session on that GPU never pays the CUDA start-up and the transition compiles (kernels are cached per
        device for the whole process)."""
        from .gpu import RenderContext

        ctx = RenderContext(gpu, 1280, 720, 30, prealloc_buffers=0)
        with ctx.device:
            self.warm_plugins(ctx)
            try:    # live_art's pinned upload buffers (process-wide, idempotent): its first set-up never stalls
                from .plugins.sources import live_art
                live_art.reserve_pinned(ctx.cp, 3840, 2160)
            except Exception:
                log.exception("reserving live_art's pinned buffers failed")

    async def warm_all(self) -> None:
        """Server start (--warm): warm every GPU in the background, one after another."""
        loop = asyncio.get_running_loop()
        for gpu in range(len(self.gpu_names())):
            await self.ensure_warm(gpu, lambda gpu=gpu: loop.run_in_executor(None, self.warm_gpu, gpu))

    def post(self, fn: Callable, *args) -> None:
        """Run fn(*args) on the loop thread (from any thread)."""
        try:
            self.loop.call_soon_threadsafe(fn, *args)
        except RuntimeError:  # the loop has closed (service shutdown): engine threads are finishing
            pass

    def active(self) -> list[Session]:
        return [s for s in self.sessions.values() if s.state != "ended"]

    # -- sound (sound.py): every music.* / show.state message to each session's view; a test piano -------------
    def on_room_message(self, msg: dict) -> None:
        """Loop thread (the music bus): show_service's room.direction, validated, for MusicDirection (§8.7), and
        its room.events (cue hints, G9).  room.look (the palette) goes through room_service, the one palette writer."""
        if msg.get("type") in ("room.gesture", "room.direction") and isinstance(msg.get("data"), dict):
            from . import gestures                   # the gesture layer (docs/ENSEMBLE.md §8.2): who plays, the parts
            gestures.on_room(self, msg["type"], msg["data"])
            if msg["type"] == "room.gesture":
                return
        if msg.get("type") == "room.event" and isinstance(msg.get("data"), dict):
            self._room_event(msg["data"])
            return
        if msg.get("type") == "room.look" and isinstance(msg.get("data"), dict):
            pal = msg["data"].get("palette")             # only whether a person picked it (C6); the palette itself
            if isinstance(pal, dict):                    # still reaches the sessions through room_service
                self.room_look = {"picked": pal.get("source") in PALETTE_PICKED_SOURCES
                                  and pal.get("name") not in PALETTE_NOT_PICKED,
                                  "name": pal.get("name"), "t": time.monotonic()}
            return
        if msg.get("type") == "room.why" and isinstance(msg.get("data"), dict):
            self.room_why = (msg["data"], time.monotonic())      # show_service's reasons, for the details panel
            return
        if msg.get("type") != "room.direction" or not isinstance(msg.get("data"), dict):
            return
        data = msg["data"]
        d, dropped = lenient_direction(data, self.presets.vocab.words)
        art = art_wish(data.get("art"))
        if art is not None:
            d["art"] = art                           # the art director's wish: plain data on to the gallery
        warned = self.__dict__.setdefault("_room_dir_warned", set())
        if set(dropped) - warned:
            log.warning("room.direction: bad field(s) %s took their defaults", sorted(set(dropped) - warned))
            warned.update(dropped)
        groove = data.get("groove")
        t = time.monotonic()
        self.music_feed.on_room_direction(data, t)
        w = getattr(self, "workers", None)           # the render workers' copies of the feed
        if w is not None:
            w.on_room_direction(data, t)
        self.room_direction = {"direction": d, "vibe": data.get("vibe") or None, "section": data.get("section"),
                               "groove": float(groove) if isinstance(groove, (int, float)) else None,
                               "beat_lock": data.get("beat_lock"), "hold": data.get("hold") is True,
                               "cues": data.get("cues") if isinstance(data.get("cues"), str) else None,
                               "seq": data.get("seq"), "t": time.monotonic(),
                               "ensemble": data.get("ensemble") if isinstance(data.get("ensemble"), dict) else None}

    def _room_event(self, data: dict) -> None:
        kind = data.get("kind")
        if kind not in CUT_EVENTS and kind not in FX_EVENT_P and kind not in TRACK_EVENTS and kind != AD_CUE:
            return                                   # (breakdown: FX only)
        if kind == "section_change" and data.get("detail") == "track":
            return                                   # the same junction as the track_change: one cut, not two
        try:
            at_s = float(data["at_ms"]) / 1000.0
        except (KeyError, TypeError, ValueError):
            at_s = None
        # a stable id (re-sends and updates of one event share it; detail / time tell the updates apart), else
        # (an older show_service, two publishers with separate seqs) the kind and time
        key = (data.get("id") or kind, data.get("detail"), None if at_s is None else round(at_s * 4))
        seen = getattr(self, "_room_events_seen", None)
        if seen is None:
            seen = self._room_events_seen = collections.deque(maxlen=32)
        if key in seen:
            return
        seen.append(key)
        if kind == "track_change":                   # a new song (an update of one shares its track_id)
            tid = data.get("track_id")
            if tid is None or tid != getattr(self, "_track_last", None):
                self.track_n = getattr(self, "track_n", 0) + 1
            self._track_last = tid
        detail = str(data.get("detail") or "")[:80]
        self.room_events_ring.append((time.time(), kind, detail))
        for s in list(self.sessions.values()):
            if self.in_show(s):                      # a room with "show": false hears none of the show's events
                s.room_event(kind, at_s, detail, data)

    def palette_picked(self, now: float) -> bool:
        """show_service's fresh room.look says a person picked the palette (contract C6)."""
        r = getattr(self, "room_look", None)
        return bool(r and r["picked"] and now - r["t"] <= ROOM_LOOK_STALE_S)

    def room_hold(self, now: float, s: Any = None) -> bool:
        """A person holds the look (show_service's room.direction ``hold``: Keep this look, or their own pick still
        pending): neither director changes anything, scenes or effects (owner 17 Oct).  A person's own Next still
        works.  ``s``: the asking session; never held for one outside the show."""
        r = self.room_direction_now(now, s)
        return bool(r and r.get("hold"))

    def room_direction_now(self, now: float, s: Any = None) -> Optional[dict]:
        """The room director's direction while it is fresh, else None (show_service's features, then the desk's,
        propose).  With no vibe it still follows the music (show_service's director: band moods, energy, pace), so
        it fills the slot then too (d4's G3, owner 17 Oct).  ``s``: the asking session (or screen); None for one
        outside the show (in_show)."""
        r = self.room_direction
        if r is None or now - r["t"] > ROOM_STALE_S:
            return None
        if s is not None and not self.in_show(s):
            return None
        return r

    def in_show(self, s: Any) -> bool:
        """A session (or a screen id) is in show_service's show: False only for a screen of a room with ``"show":
        false`` in rooms.json (rooms.RoomMap.in_show, re-read when the file changes).  Outside the show a session
        gets no room.direction, hold, room.event, ensemble, beat grid, gestures or music feed.  None: True."""
        if s is None:
            return True
        screen = s if isinstance(s, str) else getattr(s, "screen", None)
        rm = getattr(self, "rooms", None)
        if not isinstance(screen, str) or rm is None:
            return True
        return rm.in_show(screen)

    def live_screens(self, now: float) -> frozenset:
        """Screens with a session entering or live here, or that had one within SEGMENT_HOLD_S (ensemble.segment
        counts only these: 7c, 22 Oct: with one TV live, the score's tape must not leave half of itself on a dark TV)."""
        seen = self._screen_seen
        for s in list(self.sessions.values()):
            if not s.exited and s.state in LIVE_STATES:
                seen[s.screen] = now
        for k in [k for k, t in seen.items() if now - t > SEGMENT_HOLD_S]:
            del seen[k]
        return frozenset(seen)

    def room_live_screens(self, now: float, room: Optional[str]) -> frozenset:
        """live_screens narrowed to one room: the screens whose last live session here was in ``room`` (F3: a
        session's ensemble segment spans its own room only).  A screen keeps its room through live_screens' brief
        hold, so a TV that just dropped out keeps its slot in its own room as before.  Empty for no room."""
        live = self.live_screens(now)
        if not room:
            return frozenset()
        rm = self.__dict__.setdefault("_screen_room", {})
        for s in list(self.sessions.values()):
            if not s.exited and s.state in LIVE_STATES:
                rm[s.screen] = getattr(s, "room", None)
        return frozenset(scr for scr in live if rm.get(scr) == room)

    CLOCK_FRESH_S = 1.5        # music.clock comes at 10 Hz and on every re-anchor

    def music_grid(self, now: float) -> Optional[tuple[float, float]]:
        """show_service's beat clock as (anchor, period) seconds on CLOCK_MONOTONIC (time.monotonic's clock), while
        it is fresh, has a tempo and its gate is "beat" (conf >= 0.70 to lock, 0.60 to let go, there); else None."""
        d = self.music_feed.clock(now)
        if d is None:
            return None
        try:
            bpm, anchor = float(d["bpm"]), float(d["anchor_ms"]) / 1000.0
        except (KeyError, TypeError, ValueError):
            return None
        if bpm <= 0.0 or d.get("gate") != "beat" or d.get("state") not in ("locked", "holding"):
            return None
        return anchor, 60.0 / bpm

    SCOPE_LISTENS = frozenset(("scope", "fft"))

    def wants_scope(self) -> bool:
        """A live session shows a plug-in that reads the fast feed (listens "scope" / "fft": its scene, the scene's
        effects or the bus): scope_feed.ScopeFeed connects only then (3a, 18 Oct: the meter costs show_service ~25 %
        of its bus loop while a client is on).  Loop thread; loop-owned state only."""
        reg = self.registry

        def hears(table: dict, name: Any) -> bool:
            return bool(self.SCOPE_LISTENS.intersection(getattr(table.get(name or ""), "listens", ()) or ()))

        for s in list(self.sessions.values()):
            if s.state in ("ended", "failed"):
                continue
            sp = s.current_spec
            if sp is not None and (hears(reg.sources, sp.source) or any(hears(reg.effects, e.effect)
                                                                       for e in sp.effects)):
                return True
            if any(hears(reg.effects, st.spec.effect) for st in list(s.fx.stack)):
                return True
        return False

    def broadcast_sound(self, msg: dict) -> None:
        """Any thread (the bus loop): append-only on each view."""
        t = time.monotonic()
        if str(msg.get("type") or "").startswith("music."):
            self.music_feed.on_message(msg, t)
        w = getattr(self, "workers", None)           # the render workers' copies (their feed and their session's view)
        if w is not None:
            w.on_sound(msg, t)
        for s in list(self.sessions.values()):
            if s.sound is not None and s.state not in ("ended", "failed"):
                s.sound.on_message(msg)

    def test_piano(self, on: bool, path: Optional[str] = None, phrase: Optional[str] = None,
                   piece: Optional[str] = None) -> dict:
        """Loop thread: start / stop a generated (or .mid) piano feeding every session, until the real MIDI is in.
        ``piece`` is an id from piano_replay.library() (a phrase, or file:<name> in config/live/test-piano/)."""
        from .piano_replay import TestPiano, resolve
        t = getattr(self, "_piano_task", None)
        if t is not None:
            t.cancel()
            self._piano_task = None
        self._piano_piece = None
        if on:
            if piece:
                piano = resolve(piece)
            else:
                piano = TestPiano.from_file(path, loop=True) if path else TestPiano(phrase or "medley", loop=True)
                piece = f"file:{path.replace(chr(92), '/').rsplit('/', 1)[-1]}" if path else (phrase or "medley")

            async def run() -> None:
                while True:
                    for m in piano.poll(time.monotonic() * 1000.0):
                        self.broadcast_sound(m)
                    await asyncio.sleep(0.02)

            self._piano_task = asyncio.ensure_future(run())
            self._piano_piece, self._piano_since = piece, time.monotonic()
        return {"test_piano": on, **self.test_piano_status()}

    def test_piano_status(self) -> dict:
        """What the test piano is playing and what it could play (GET /api/sound/test, the Room page's Test music)."""
        from .piano_replay import library
        piece = getattr(self, "_piano_piece", None)
        running = piece is not None and getattr(self, "_piano_task", None) is not None
        return {"available": True, "running": running, "piece": piece if running else None,
                "playing_s": round(time.monotonic() - self._piano_since, 1) if running else None,
                "pieces": library()}

    def room_leader(self, room: str) -> Optional[Session]:
        """The session that directs a room (rooms.py): kept while it stays live, else the oldest live member."""
        ld = rooms.pick_leader(rooms.members(self.sessions.values(), room), self.room_leaders.get(room))
        if ld is None:
            self.room_leaders.pop(room, None)
        elif self.room_leaders.get(room) != ld.id:
            self.room_leaders[room] = ld.id
            log.info("[%s] room %s: %s leads", ld.id, room, ld.screen)
        return ld

    def get(self, sid: str) -> Session:
        s = self.sessions.get(sid)
        if s is None:
            raise SessionError(404, "not_found", f"no session {sid!r}")
        return s

    # -- create ------------------------------------------------------------------
    def _profile(self, body: dict, screen: str) -> tuple:
        """(the profile's name, the profile at this screen's rate and the size asked for)."""
        pname = body.get("profile", "hevc-2160p60")
        if pname not in PROFILES:
            raise ParamError("unknown_profile", f"unknown profile {pname!r} (known: {sorted(PROFILES)})")
        sw = getattr(self, "switches", None)     # change 5: the screen's frame rate (stream_switches.json "fps")
        try:
            profile = at_fps(PROFILES[pname], sw.fps(screen)) if sw is not None else PROFILES[pname]
            profile = profile.with_trc(body.get("color_trc"))
        except ValueError as e:
            raise ParamError("bad_request", str(e)) from None
        if "width" in body or "height" in body:
            # The display's own size (e.g. a portrait TV: 2160 x 3840), up to the profile's pixel count.
            w, h = body.get("width"), body.get("height")
            if not all(isinstance(v, int) and not isinstance(v, bool) and 64 <= v <= 4096 for v in (w, h)):
                raise ParamError("bad_request", "width and height must both be integers 64..4096")
            if w * h > profile.w * profile.h:
                raise ParamError("bad_request", f"width x height is over the profile's {profile.w}x{profile.h} "
                                                "pixels: pick a smaller size or a bigger profile")
            profile = dataclasses.replace(profile, w=w - w % 2, h=h - h % 2)    # 4:2:0 needs even sizes
        return pname, profile

    @staticmethod
    def _beside(profile: Any, cls: type, screen: str) -> Any:
        """The profile for a scene that is this class's: small and quick where its engine's own stream goes through the same encoder."""
        from .workers import screen_live
        return profile.beside(screen_live(screen).get("beside_size")) if profile.hdr and cls.sends_own else profile

    def _parse(self, body: Any) -> dict:
        if not isinstance(body, dict):
            raise ParamError("bad_request", "body must be a JSON object")
        known = {"hdr", "screen", "gpu", "profile", "anchor", "scene", "transitions", "ttl_s", "idempotency_key",
                 "color_trc", "fixture", "width", "height", "room", "hud", *LOOK_FIELDS}
        unknown = set(body) - known
        if unknown:
            raise ParamError("bad_request", f"unknown fields {sorted(unknown)}")
        screen = body.get("screen")
        if not isinstance(screen, str) or not SCREEN_RE.match(screen):
            raise ParamError("bad_request", "screen must be an id like 'devtest'")
        if not smconfig.enabled("live"):
            log.warning("create refused: the deployment %s has live off", smconfig.deployment_id())
            raise ParamError("live_off", "live sessions are switched off for this deployment (capability 'live')")
        gpu = body.get("gpu", 0)
        n_gpus = len(self.gpu_names())
        if isinstance(gpu, bool) or not isinstance(gpu, int) or gpu < 0 or (n_gpus and gpu >= n_gpus):
            raise ParamError("bad_request", f"gpu must be an index 0..{max(0, n_gpus - 1)}")
        pname, profile = self._profile(body, screen)
        if profile.codec == "av1":
            from .gpu import supports_av1_encode
            if supports_av1_encode(gpu) is False:
                raise ParamError("unsupported_profile", f"GPU {gpu} has no AV1 encoder (needs an Ada GPU)")
        if "scene" not in body:
            raise ParamError("bad_request", "scene is required (a preset, a spec, or \"auto\": the director picks it)")
        # "auto" / {"auto": true} (owner, 15 Oct: modes carry tags and direction, never scenes): the first scene is the
        # director's pick from the session's auto pool and direction, or the room leader's scene (create()).
        scene = None if body["scene"] == "auto" or body["scene"] == {"auto": True} else \
            self.fit_scene(self.presets.resolve_scene(body["scene"]), gpu, profile.w * profile.h / (3840 * 2160),
                           sets_render_scale(body["scene"]))
        trans = body.get("transitions") or {}
        if not isinstance(trans, dict) or set(trans) - {"in", "out"}:
            raise ParamError("bad_request", "transitions must be {\"in\": spec, \"out\": spec}")
        t_in = self.presets.resolve_transition(trans.get("in", "crossfade-3s"))
        t_out = self.presets.resolve_transition(trans.get("out", "crossfade-3s"))
        ttl = body.get("ttl_s", TTL_DEFAULT_S)
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)):
            raise ParamError("bad_request", "ttl_s must be a number")
        ttl = min(TTL_MAX_S, max(TTL_MIN_S, float(ttl)))
        key = body.get("idempotency_key")
        if key is not None and (not isinstance(key, str) or not 0 < len(key) <= 200):
            raise ParamError("bad_request", "idempotency_key must be a non-empty string")
        if "anchor" not in body:
            raise ParamError("bad_request", "anchor is required")
        png, rgb = decode_still(body["anchor"], "anchor")
        # LIVE_V1 1.1: direction applies at once on create (R12); an absent auto block means no auto (R11)
        look = dict(auto=None, direction=None, palette=None, palette_s=PALETTE_S_DEFAULT, fixture=None,
                    beat_follow="extrapolate", direction_ease_s=8.0, level=1.0)
        if body.get("level") is not None:
            look["level"] = parse_level(body["level"])
        if body.get("direction") is not None:
            look["direction"] = validate_direction(body["direction"], self.presets.vocab.words)
        if body.get("auto") is not None:
            look["auto"] = validate_auto(body["auto"])
        look["palette"] = parse_palette(body.get("palette"))
        if body.get("palette_transition_s") is not None:
            look["palette_s"] = parse_seconds(body["palette_transition_s"], "palette_transition_s", 0, 60)
        if body.get("direction_ease_s") is not None:
            look["direction_ease_s"] = parse_seconds(body["direction_ease_s"], "direction_ease_s", 0, 120)
        if body.get("beat_follow") is not None:
            if body["beat_follow"] not in BEAT_FOLLOW:
                raise ParamError("bad_request", f"beat_follow must be one of {list(BEAT_FOLLOW)}")
            look["beat_follow"] = body["beat_follow"]
        if body.get("fixture") is not None:
            if not isinstance(body["fixture"], str) or not FIXTURE_RE.match(body["fixture"]):
                raise ParamError("bad_request", "fixture must be an id like 'screen.north'")
            look["fixture"] = body["fixture"]
        room = body.get("room")
        if room is not None and (not isinstance(room, str) or not rooms.ROOM_RE.match(room)):
            raise ParamError("bad_request", "room must be an id like 'drawing-room'")
        look_room = room or self.rooms.room_of(screen)
        hud = body.get("hud", False)
        if not isinstance(hud, bool) and hud != "fps":
            raise ParamError("bad_request", "hud must be true, false or \"fps\"")
        if not isinstance(body.get("hdr", False), bool):
            raise ParamError("bad_request", "hdr must be true or false")
        if body.get("hdr"):                      # from its first frame, whatever the scene (hdr_out.py)
            profile = profile.in_hdr()
            if scene is not None:
                profile = self._beside(profile, self.registry.source(scene.source), screen)
        return dict(hdr=profile.hdr, screen=screen, gpu=gpu, profile=profile, scene=scene, t_in=t_in, t_out=t_out, ttl_s=ttl,
                    idempotency_key=key, png=png, rgb=rgb, look=look, room=look_room, hud=hud, profile_asked=pname)

    async def load_ahead(self, body: dict, gpu: Optional[int]) -> dict:
        """The scene of a screen's next session, named before the session is asked for: whether it has to load first, how far
        it is, and what the screen says meanwhile (``Source.loading_words / load``)."""
        screen, no = body["screen"], {"screen": body["screen"], "loads": False}
        if body["scene"] in ("auto", None) or not smconfig.enabled("live"):
            return no
        spec = self.presets.resolve_scene(body["scene"])
        cls = self.registry.source(spec.source)
        label = cls.loading_words(spec.params)
        if label is None or getattr(self, "workers", None) is None:
            return no
        from .workers import cls_ref, screen_live
        _, p = self._profile(body, screen)
        if screen_live(screen).get("hdr") is True:
            p = self._beside(p.in_hdr(), cls, screen)
        got = await self.workers.load_ahead(screen, gpu, {
            "cls": cls_ref(cls, self.registry), "screen": screen, "width": p.w, "height": p.h, "fps": p.fps, "params": spec.params,
            "hdr": screen_live(screen).get("hdr") is True}, p)
        return {"loads": True, "ready": False, "label": label, **got}

    def attach_for(self, s: Session, host: str) -> dict:
        base = self.public_base or f"ws://{host}"
        return {"url": f"{base}/media/{s.id}?k={s.key}", "codec": s.profile.codec, "w": s.profile.w,
                "h": s.profile.h, "fps": s.profile.fps, "target_buffer_ms": s.profile.target_buffer_ms}

    async def create(self, body: Any, host: str) -> tuple[Session, bool]:
        """-> (session, created).  An idempotency_key that names a known session returns that session."""
        p = self._parse(body)
        if self.no_gpu():                        # a valid request, but nothing to render it on (not a CUDA crash)
            log.warning("create refused: no CUDA GPU on this machine (screen %s)", p["screen"])
            raise ParamError("no_gpu", "this machine has no CUDA GPU the renderer can use (CuPy sees none), so it "
                                       "can't start a live session")
        key = p["idempotency_key"]
        if key is not None:
            while key in self._creating:         # the same request is being served right now: wait for it
                await asyncio.shield(self._creating[key])
            sid = self.idempotency.get(key)
            if sid is not None and sid in self.sessions:
                s = self.sessions[sid]
                s.renew()
                return s, False
        # sessions being created count too; once one is in self.sessions, active() already counts it
        starting = sum(1 for sid in self._creating_ids.values() if sid not in self.sessions)
        if len(self.active()) + starting >= self.max_sessions:
            raise SessionError(503, "too_many_sessions", f"at most {self.max_sessions} sessions at once")
        fut: asyncio.Future = self.loop.create_future()
        slot = key if key is not None else object()
        sid = "s-" + secrets.token_hex(4)
        self._creating[slot] = fut
        self._creating_ids[slot] = sid
        try:
            look = p["look"]
            ld = self.room_leader(p["room"]) if p["room"] and look["auto"] is not None else None
            if ld is not None and ld.screen != p["screen"]:
                look = {**look, **rooms.look_of(ld)}      # joining a room: the room's look, not the body's
            if p["scene"] is None:
                p["scene"] = self.first_scene(p, look, ld)
            s = Session(self, sid=sid, screen=p["screen"], gpu=p["gpu"], profile=p["profile"], scene=p["scene"],
                        t_in=p["t_in"], t_out=p["t_out"], ttl_s=p["ttl_s"], idempotency_key=key, **look)
            s.hdr = p["hdr"]
            s.room = p["room"]
            if not self.in_show(p["screen"]):       # a room with "show": false: no music feed (frames and cues)
                s.show, s.runtime.feed = False, None
            s.hud_wanted = p["hud"] or ("fps" if HUD_FPS.get(p["screen"]) else False)
            s.profile_asked = p.get("profile_asked")
            s.attach = self.attach_for(s, host)
            anchor = await s.decode(p["png"], p["rgb"])   # ParamError (400) before the session exists
            self.sessions[sid] = s
            remote = getattr(s.engine, "remote", False)
            try:
                s.emit("session.state", state="starting")
                if remote:          # a render worker (plan change 3): 201 at starting, its cold start counts against
                    s._start_task = asyncio.create_task(self._start_remote(s, anchor))   # room's session_ready_s
                else:
                    await s.start(anchor)
            except Exception as e:
                log.exception("[%s] start failed", sid)
                await self._discard(s, "error", f"{type(e).__name__}: {e}")
                raise SessionError(500, "start_failed", f"{type(e).__name__}: {e}") from None
            if key is not None:
                self.idempotency[key] = sid
        finally:
            self._creating.pop(slot, None)
            self._creating_ids.pop(slot, None)
            fut.set_result(None)
        log.info("[%s] created: screen=%s gpu=%d profile=%s scene=%s", sid, s.screen, s.gpu, s.profile.name,
                 s.scene_spec.name)
        return s, True

    async def _start_remote(self, s: Session, anchor: Any) -> None:
        """A worker session's start, after its 201: a failure ends it (session.error, then ended), as a failed create
        would have."""
        try:
            await s.start(anchor)
        except Exception as e:
            if s.state == "ended":
                log.info("[%s] start abandoned (the session ended first): %s: %s", s.id, type(e).__name__, e)
                return
            log.exception("[%s] start failed", s.id)
            detail = f"start failed: {type(e).__name__}: {e}"
            s.error = detail
            s.emit("session.error", detail=detail)
            await self._discard(s, "error", detail)

    async def _discard(self, s: Session, reason: str, detail: Optional[str] = None) -> None:
        try:
            await s.end(reason, detail)
        finally:
            self.sessions.pop(s.id, None)

    async def delete(self, sid: str) -> None:
        s = self.get(sid)
        await s.end("deleted")

    # -- housekeeping --------------------------------------------------------------
    async def reaper(self) -> None:
        while True:
            await asyncio.sleep(1.0)
            now = time.monotonic()
            for s in list(self.sessions.values()):
                if s.state != "ended" and now > s.expires_at:
                    log.info("[%s] TTL expired", s.id)
                    asyncio.create_task(s.end("ttl"))
                elif s.state == "ended" and s.ended_at is not None and now - s.ended_at > ENDED_KEEP_S:
                    self.sessions.pop(s.id, None)
                    if s.idempotency_key and self.idempotency.get(s.idempotency_key) == s.id:
                        self.idempotency.pop(s.idempotency_key, None)

    async def ticker(self) -> None:
        """The directors and inputs of every session, at 10 Hz on the loop thread."""
        while True:
            await asyncio.sleep(0.1)
            now = time.monotonic()
            for s in list(self.sessions.values()):
                try:
                    s.tick(now)
                except Exception:
                    log.exception("[%s] tick failed", s.id)
            from . import gestures
            gestures.sync_slots(self, now)           # the room's gesture slot on each live screen's bus (never raises)

    async def shutdown(self) -> None:
        await asyncio.gather(*(s.end("deleted", "service shutdown") for s in self.active()),
                             return_exceptions=True)

    def snapshot_events(self) -> list[dict]:
        return [ev for s in self.active() for ev in s.snapshot_events()]

    # -- GPUs ----------------------------------------------------------------------
    def gpu_names(self) -> list[dict]:
        """CUDA devices (gpu.device_names), cached. An empty probe is not kept: it is retried at most every
        GPU_REPROBE_S, so a CUDA / CuPy that wasn't ready at startup (--warm probes early) doesn't refuse every create
        until a restart."""
        from . import gpu as _gpu

        devs = getattr(self, "_devices", None)
        now = time.monotonic()
        if devs is None or (not devs and now - getattr(self, "_devices_t", -1e9) >= GPU_REPROBE_S):
            devs = self._devices = _gpu.device_names()
            self._devices_t = now
            if not devs and not getattr(self, "_no_gpu_logged", False):
                self._no_gpu_logged = True
                log.warning("GPUs: CuPy sees no CUDA device (%s); retrying every %.0f s",
                            _gpu.LAST_PROBE_ERROR or "device count 0", GPU_REPROBE_S)
            elif devs and getattr(self, "_no_gpu_logged", False):
                self._no_gpu_logged = False
                log.info("GPUs: CuPy now sees %d CUDA device(s)", len(devs))
        return devs

    def no_gpu(self) -> bool:
        """True when sessions need a CUDA GPU (renderer.Engine.needs_gpu) and this machine has none: a create is
        refused (no_gpu) instead of failing inside CUDA; the service itself runs on (/healthz, the catalog)."""
        return bool(getattr(Engine, "needs_gpu", False)) and not self.gpu_names()

    def gpu_state(self) -> list[dict]:
        """[{index, name, mem_used_mb}] via NVML (diag.py: no fork; nvidia-smi only without NVML), cached for 2 s."""
        t, cached = self._gpu_cache
        if time.monotonic() - t < 2.0:
            return cached
        from .diag import _query_gpus

        by_bus: dict[int, int] = {}
        try:
            for g in _query_gpus():
                if g.get("mem_used_mb") is not None:
                    by_bus[g["pci_bus"]] = int(g["mem_used_mb"])
        except Exception:
            pass
        res = [{"index": d["index"], "name": d["name"], "mem_used_mb": by_bus.get(d["pci_bus"])}
               for d in self.gpu_names()]
        self._gpu_cache = (time.monotonic(), res)
        return res

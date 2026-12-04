"""director: the art director (docs/SHOW_ENGINE.md §8.2-§8.8; README "Stage 3 > director.py").

One component, ``director``, ticked at 10 Hz on show-brain. Each tick composites the layers of §8.2, lowest first:

  L0 vibe       the mode's target -> ``vibes.effective`` -> bounds and policies (every behaviour is a field)
  L1 music      the vibe's ``follow`` inputs (energy, onsets, dynamics, register, harmony) -> numbers, and show.yaml
                ``director.bands`` -> words; liveness holds 10 s after the features go stale, then fades over 20 s
  L2 listener   confident beliefs (the listener only changes a word on two agreeing reads): words first; a small
                trajectory bias on energy, slewed at most 0.1 a second; its style of approach (README S5.22):
                approach.intensity is the band base's genre term (slewed), approach.transitions and .change set
                transition_style and change_rate under a person's or the feel's own and over the band row's
  L3 people     Calmer/Wilder steps, a palette pick, Keep this look, House lights, Lights low (and Describe it)
  L4 momentary  Next look, on the next bar (at most ``next_max_wait_s``)
  L5 caps       strobe only when the vibe allows it

  energy = clamp_to_vibe(centre + follow_amount * conf * liveness * (music - 0.5) + llm_bias + steps * step_size)

and allocates one look per output:
  * **lamps** (every patch.yaml device that carries r/g/b and isn't a screen): placement -> show.yaml ``lamps`` role ->
    that role's fields (palette_role, follow_screen, white_k, chroma_max, avoid_hues, motion; a string value names a
    vibe field). Then x level (with the floor), or Lights low, or House lights;
  * **screens** (patch.yaml ``kind: screen``, room_service/dmx/patch.py's vocabulary): the emphasised palette role at
    full value, NEVER scaled by level, floor, Lights low, House lights or a dip (the screens rule, §8.3).

Nothing here knows a mode, vibe, lamp or screen by name. Looks change by the vibe's ``change_looks`` (§8.5):
  * ``phrase``  on the clock's phrase lines (gate beat|dmx, bar_conf >= 0.5), at least min_bars apart
                (32 / 16 / 8 at change_rate 0 / 0.5 / 1); the clock unsure: as ``time``;
  * ``time``    after dwell_s[0] at an energy-novelty point, and at dwell_s[1] regardless;
  * ``between_pieces``  once per pause: no strike for >= 2 s, no key down, damper < 0.1 (PianoView), after
                dwell_s[0]; without any notes yet: as ``time``. While the playing sounds like practice
                (PianoView.practice) the pause must be longer, toward structure.track.practice_rest_s (90 s; owner,
                1 Nov: practice's stops and restarts read as new pieces).
Practice (PianoView.practice, 0..1; owner, 1 Nov: "it's a piano practice session, so lots of stopping and starting"):
it also raises the screens' dwell min on room.direction toward the feel's own (Notes: 15 -> 120 s), so the
renderer doesn't take each restart as a new section, and says so on the Room page once on and once off.
Quiet or talking (with ``relax_on_talk``), and no audio at all (liveness run down after the 10 s hold and the 20 s
fade, nobody playing): relax to the base look once, then no changes until the sound comes back (§8.5). The behaviour
thresholds are show.yaml ``director`` keys (DIRECTOR_FALLBACK: the starting points).
Each change is announced (``room.event`` look_change, at_ms >= 350 ms ahead where it can be); at at_ms the new
``room.look``, ``ctx.section_change()`` (GOBO +1, the screens' scene change) and the crossfade. The director's own
changes keep the palette and move the lamps' roles on (a new allocation); a song change (sound again after >= 8 s of
silence) or a tap (Next look, a palette pick) moves through the vibe's ranked palettes.

**Sections, builds and drops** (Stage 4, §8.5; README S4.8), from structure's ``ctx.music_context()`` and its events
(``on_music_event``). Without structure, everything above carries on unchanged.
  * ``phrase`` vibes: a predicted section_change (a known repeat) lands a look at its at_ms, with that letter's
    remembered look; a confirmed one lands at its at_ms unless that is more than ``director.sections.max_late_bars``
    after the boundary, when the section shows inside the look instead (level, accent density and spread move by
    ``express_gain`` x the energy step from the last section, within the vibe's ranges, over one beat). min_bars
    doesn't apply. ``time`` and ``between_pieces`` vibes: a section only shows inside the look.
  * Section memory: per track, letter -> {palette, variation, look_id}; cleared on track_change (which also lets the
    palette move on unless its transition's change is small, and replaces the silence test as the song-change signal
    while structure runs).
  * GOBO: while a vibe plays the director owns it: every look that lands steps it once, whatever caused it
    (section, repeat, drop, track, its own), and nothing the vibe holds back does (change_looks time or
    between_pieces, Keep this look, relaxing, a late section, no token). structure steps it only while we are neutral.
  * Peak tokens: the vibe's ``peak_tokens_per_hour``, a sliding 60-minute budget; only a drop within
    ``director.peaks.after_build_s`` of a build spends one. A line structure calls off (drop_armed with eta_beats
    None) releases a reservation ("disarmed") or refunds the token its line spent ("missed": no drop came).
  * Genre on room.direction: the listener's (confident, fresh or holding: README S5.22, owner 18 Oct), then
    music.context's (the local ML's, fresh, at genre_min_conf), then the vibe's (``words_from`` in the snapshot).
  * The build -> drop grammar (only with a vibe, beat_lock and the clock's gate ``beat``), lamps and DMX ONLY: during
    a build the accent subdivision steps 1/2 -> 1/4 -> 1/8, saturation rises toward the vibe's top and the lamps
    narrow toward the accent colour; an armed drop with a token dips the lamps for the last ``dip_bars``, then cuts
    to a new look with a unison hit on the lamps at the line; an unarmed drop with a token hits at once and cuts at
    the first bar line structure.events.min_lead_s ahead (the screens' lead, §5.4); without a token the drop shows
    inside the look; a breakdown lifts the floor and slows and
    desaturates the lamps. Screens are never dipped or hit (the hit only carries lamps). The hit is LookData.hit
    (with ``predicted`` and show.yaml ``director.build.hit_swell_ms``), never palette_fn: each rig output takes it by
    its caps (looks.py), and ``maestro_palette_fn`` lays it over the virtual Maestro's lamps as Hue takes it (a
    predicted line's hit at the line, an unforeseen drop's as a slow swell, §5.4). LookData.dip says the pre-drop dip
    is on (no music.hit flashes over it).
  * Song ends (README S5.17; owner 17 Oct): structure hands every track_end_armed, track_end and track_change to
    ``track_transition`` while it builds it, and the choice goes on that room.event (``transition``), so the renderer
    runs it for that change: through dark across a gap (fade-dark: out_s as the old song ends, in_s with the new
    one), else a cut on the new song's first downbeat (the clock at segue.cut_gate) or a crossfade, biased by the
    feel's transition_style (show.yaml director.track_transitions.styles; no feel: "default"), and ``change`` big
    (a new scene family and palette) or small (the same) from the two songs' genre, key, tempo, energy and artist.
    A person's hold (Keep this look, their change pending) puts ``held: true`` on the event instead, and no look of
    ours fires. Our own look lands at the same junction: a fade-dark track_end dips the lamps to the vibe's floor
    over out_s (never off; released by the new look, a sound_back, or dark_max_s), and the track_change's look lands
    on the first bar line the screens' lead allows at or after its at_ms, crossing over as the event says. This
    holds for every change_looks (a song change is the junction), not only phrase vibes.
  * Screens' palette (agreed with 2f and 04, 16 Oct): when the look's palette changes to a renderer catalog name, it
    goes to every live screen through the room (PATCH /api/v1/screens/{id}/look {palette, palette_transition_s});
    an art palette has no renderer name, so the screens keep their own (the snapshot says so).

**Light scenes** (README S5.24; light_scenes.py, the scenes builder's, 18 Oct). While a palette resolves (a feel, or
director.no_feel), the director picks the lamps' light scene from config/live/light_scenes.yaml: a weighted random
draw (seeded) by how well each scene's tags fit room.direction (stream_service/tags.py's rule), never the one showing
now. It picks when a feel is set, at each look that lands (a song change's and a person's Next look's among them),
with no feel at a song change that lands no look (held, or people talking), and when none is set yet; once each
(09's audit F5, 21 Oct: a no-feel song change and Next look picked at once and again as their look landed); never
while Keep this look holds (a person's own Next look still picks). The pick and its why go in room.look
(``light_scene``, ``light_scene_why``) and the snapshot's ``light_scene``; no scenes: null, and the look engine runs
show.yaml's looks.layers. Every drop the director hears (structure's drop, a cue's forecast drop at its at_ms) goes
to the look engine as LookData ``light_scene_drop`` (one a beat), whatever the peak tokens say, so a scene with drop
hits flashes at the line.

**Light programs and the flow** (docs/LIGHTS.md §4, §7; the catalogue builder's, 18 Oct). The lights are split into
groups (show.yaml ``lights.groups``, light_scenes.group_members: first match wins, the rest in "*"), and each group
runs one program {scene, effects, transition, flow}, published as LookData ``light_programs``; ``light_scene`` stays,
the scene of ``lights.scene_group``'s program. Scenes are picked per group wherever a light scene was (Catalogue.pick_for:
the tags, the group's capabilities, the flow); a ``follows`` group copies its leader's program. A look change picks its
programs when it is announced, so they go out ahead with the look_change's at_ms and every output switches at its own
photon time (lockstep with the screens); a change that never lands takes them back. The transition is the screens'
own decision (a look's cut -> cut or dark_move, a crossfade -> crossfade or sweep, a song through dark -> fade_dark);
the look_change carries ``flow_id`` and, for a sweep, ``sweep_beats``. Effects (light_effects.yaml) fire per group on
structure's events (at their lines), on the phase entering peak or outro, and on every_bars, with each effect's
chance, at most lights.programs.effects_max at once and effect_gap_bars apart (a drop always may); never while
neutral, House, Low or Keep. The flow (flow.FlowDecider, on show-brain) votes from the section phase, the pitch
contour, the listener's trajectory and the moods, with dwell and hysteresis, events bypassing them; FlowData goes on
room.direction (published at once on a new flow.id) and room.look, with each screen's view from space.py when the room
is placed. While a flow turns (cw/ccw) and the glitterball is already spinning, its motor follows at most once per
min_gap_s on a bar line (it never powers it); the blinds follow a big song change only when switched on.

**The ensemble** (docs/ENSEMBLE.md; ensemble.py, pure; README S5.31). Every screen, each light group per side and the
glitterball are players; at a look change (and when the piano starts or stops) the director draws an interplay form
(config/live/interplays.yaml: echo, call and answer, a round, one side leading, ...) and routes each musical moment
(the clock's lines, a look's pop, the drop, a build, a breakdown, piano bursts) player by player on show's clock, as
``room.gesture``. The form's roles and staggers ride on room.look and room.direction (``ensemble``); the lamps take
their side's level and palette role here, and ``maestro_palette_fn`` lays the gestures over the virtual Maestro's
lamps. No ``ensemble:`` block in show.yaml: the room plays as before.

**The screens' hand-pick hold** (Stage 5, README S5.8; agreed with 2f, 16 Oct). Our look PATCHes carry
``source: "show_service"`` unless this room boot refused it (the probe: a 2xx with it, or any ``screen.look`` event
carrying a ``source``, is ``yes``; a 400 ``bad_request`` is the old room: ``no``, and the PATCH goes again at once
without it; a new ``ctx.room_boot()`` probes again). Room's ``screen.look`` events come in through ``on_room_event``.
One with a ``palette`` that isn't ours (ours: source ``show_service``, or the palette we last sent that screen within
``director.screens.own_echo_s``) is a person's pick: while ``hold_hand_picks`` is on, the director stops sending the
screens' palette (to every screen), shows the chip ``screen_pick`` ("Colours: <label> (picked on a screen)"), and
counts as engaged. It ends at the next mode change, Back to auto, or the chip's ×; then what was sent is forgotten,
so the director's palette goes back to every live screen at once. The lamps never change for it. Persisted with the
other nudges.

**Neutral.** No target, or a vibe that isn't in vibes.yaml: ``palette_fn`` returns None (artnet_out keeps its fixed
colour), ``set_look_out`` and ``set_gate_ref`` are left alone (put back to their defaults once, if we had moved them),
and room.direction / room.look are still published with ``vibe: null``.

``palette_fn(t)`` (the rig's look engine, any thread) returns the dict built on show-brain, swapped by reference;
only a crossfade's OKLab lerp runs in the call. ``maestro_palette_fn(t)`` (show-artnet) is the same plus the drop's
hit as Hue takes it (README S5.14).

**set_look_out** (artnet_out's and the rig's): ``hue_depth`` (the accent depth, 0 unless the clock's gate is beat),
``beat_lock`` (the vibe's own) and ``beat_depth`` (the accent depth before the gate, for DMX at middle confidence,
§5.4; artnet_out never gets it). A key role's white (``white_k``) is tinted toward the palette at most ``chroma_max``
from that white (``white_tint``), so the key light stays near key_cct (§8.8).

**Composition and balance** (README S5.18; SHOW_ENGINE §8.10; compose.py, pure). Every tick, before the look is
composed: the composer's inputs (features.gate and lufs_s, liveness, the piano's velocity, talking, a fade cue from
structure's outro or an armed song end, tension, build_progress) go through ``compose.step`` (the director owns its
State), the NEW enabled-set reader (``compose.enabled``: live screens, room members exactly ``dmx``) picks the
appliances, and ``compose.plan_one`` gives each one its plan per dimension, by the feel's limits (vibes.yaml
``compose``; no feel or no block: show.yaml director.compose.defaults) and its role weight (a lamp role's ``dynamics``,
else director.compose.weights). show.yaml director.compose.mode (hot-reloaded):
  * ``observe`` (the default): the plan goes out on room.look as ``compose`` (LookData.compose) and NOTHING else
    changes: room.direction, palette_fn, set_look_out and the publish cadence are exactly as before;
  * ``drive``: room.direction's ``intensity`` is the screens' music depth (``depth``; observe: 1.0), it gains
    ``pulse_depth`` (``pulse``) and ``peak`` (the build/drop words: the feel's energy top, its moods and transition
    style, else the top band's), and intensity and pulse_depth join the publish-on-change fields; pace's tempo is
    folded by octaves with stream_service's ONE range (config/live/music_response.json tempo.fold_min / fold_max,
    director.compose.response_file; missing: [70, 180) and a listed problem), so a half-time lock no longer reads
    slow; artnet_out's lamps take ``set_look_out(plan=...)``: the accent depth before the gate on their own ladder
    (beat; else the clock's dmx beats at show.yaml looks.middle_depth; else none) times each lamp's ``pulse``, and
    with no beat the swell follows each lamp's ``level`` instead of the raw energy. Back to observe clears it.
Steps 3-5 (the screens' picture on INTENSITY, the APL headroom, figure and ground) are later: ``apl`` is None today
and the cut guard is the room's cut phase.
"""

from __future__ import annotations

import asyncio
import collections
import json
import logging
import math
import os
import pathlib
import random
import statistics
import time
import urllib.parse
from typing import Any, Callable, Optional, Mapping

import numpy as np

from . import compose as comp
from . import contract
from . import appliances as appmod
from . import atmosphere as atmod
from . import picture as picmod
from . import moves as movesmod
from . import flow as flowmod
from . import light_scenes as lscenes
from . import roomlight
from .karaoke_feed import is_karaoke, is_song   # a known song (karaoke or Sonos) vs one being sung
from . import palette as pal
from . import treatment as treatmod
from . import idiom as idiommod
from . import moments as momentsmod
from . import phrasing
from .structure import STRUCTURE_FALLBACK, piano_rest, practice_of
from .vibes import Vibes

try:                                                  # docs/ENSEMBLE.md: without it the director runs as before
    from . import ensemble as ensmod
except Exception:                                     # noqa: BLE001  a broken ensemble.py never stops the director
    ensmod = None

log = logging.getLogger("show_service.director")

# -- fixed vocabulary and timing ---------------------------------------------------------------------------------------
SCREEN_KIND = "screen"              # patch.yaml device kind (room_service/dmx/patch.py KINDS): the renderer's fixtures;
                                    # also a fixtures.yaml type's kind (contract.FIXTURE_KINDS)
LAMP_KIND = "lamp"                  # contract.FIXTURE_KINDS: a fixtures.yaml type's kind for a lamp (Stage 5)
COLOUR_ATTR = "colour"              # contract TypeInfo.attrs: a type the engine can colour
RGB_FIELDS = ("r", "g", "b")
RENDERER_SESSIONS_PATH = "/renderer/api/sessions"    # what each screen shows now and next (picture.py), the same door
PICTURE_POLL_S = 1.0                # how often, while the show drives (pal_on); PICTURE_IDLE_POLL_S otherwise
PICTURE_IDLE_POLL_S = 10.0
PICTURE_STALE_S = 15.0              # a picture not heard of for this long says nothing
RENDERER_CATALOG_PATH = "/renderer/api/catalog"      # stream_service's catalog through room's one front door
ART_PATHS = ("/api/v1/screens/{id}/art",                 # the live art feed: the TV's art now, as on the glass
             "/api/v1/screens/{id}/snapshots/anchor.png")  # else the still room took at the last cut
# The art palette's sources, first that gives colours wins (show.yaml director.art.sources): the UNMASKED art first
# (75 / owner, 17 Oct: the light mask is display dimming, not the art's colour, so the glass reads near-black at
# night). An http(s) template is fetched as is; a path goes to room (ctx.room_get).
ART_SOURCES = (f"{contract.FLASK_URL}/output/{{id}}.jpg",) + ART_PATHS   # Flask over loopback (ports.flask)
HOUSE_FOLLOWING = ("dmx", "taken_over")                 # room hue values that are not a stored house light state
GATE_REF_DEFAULT_LUFS = -30.0       # dsp.Features.gate_ref_lufs's own default: put back when a vibe stops setting it
STALE_S = 2.0                       # features older than this are stale (they come at 25 Hz)
CLOCK_STALE_S = 3.0                 # music.clock comes at 10 Hz
HARMONY_STALE_S = 3.0
HOLD_S, FADE_S = 10.0, 20.0         # §8.5 no audio: hold, then drift to the base look
RECOVER_S = 5.0                     # fresh again (not from cold): liveness ramps back over this
TAU_E_S, TAU_ONSET_S, TAU_TENSION_S, TAU_CHORD_S = 2.0, 2.0, 2.0, 1.0
TAU_NOVELTY_FAST_S, TAU_NOVELTY_SLOW_S = 3.0, 30.0
NOVELTY = 0.12                      # starting point (show.yaml director.novelty): |fast - slow| energy, a change point
RELAX_TAU_S = 3.0
LLM_CONF = 0.6                      # a listener word counts at this confidence (§8.2)
#: room.why's look line: why the last look changed, in words (the reasons _announce is called with)
LOOK_REASON_WORDS = {"phrase": "a new phrase", "section": "a new section", "repeat": "a section came back",
                     "drop": "the drop", "track": "a new song", "dwell": "time for a change",
                     "novelty": "the music changed", "relax": "the room went quiet", "between_pieces": "between pieces",
                     "next": "someone pressed Next look", "palette": "someone picked a palette"}
#: room.look's light_scene_why: the light scene's own reasons, beside LOOK_REASON_WORDS (README S5.24)
LIGHT_REASON_WORDS = {"feel": "a new feel", "first": "the first light scene", "scenes": "the light scenes changed",
                      "room": "the mode changed what the lights may do", "moment": "the moment changed"}
GROOVE_SONG_MIN_S = 20.0            # a song's own groove is kept once this much of it has sounded
GROOVE_TAU_S = 15.0                 # the groove the lights' draw reads: the direction's, averaged over this long
MOMENT_TRIGGERS = ("lead_in", "waiting", "lull", "song_end")   # the effect triggers a moment fires (never gapped)
MOMENTS_FALLBACK = {"lull_after_s": 180.0, "energy": {}}   # show.yaml lights.moments (energy: {moment: 0..1})
LIGHT_SCENE_SEED = 0                # the light-scene draw's seed (a fixed seed, as palette.from_image's k-means)
LIGHT_FX_SEED = 1                   # the effects' and transitions' draws (their own, so effects never shift the scenes')
ENSEMBLE_SEED = 2                   # the interplay forms' draw (docs/ENSEMBLE.md §4.2: its own, beside the lights')
ENSEMBLE_LOG_S = 60.0               # the gestures' counts go to director.jsonl at most this often (never one each)
LIGHT_FX_LOG = 10                   # effects fired, kept for the snapshot
ROOM_TARGETS_PATH = "/api/v1/room/targets"   # room's PUT {values: {target: value}, source}: the glitterball, the blinds
ROOM_TARGETS_SOURCE = "show"        # the source on those PUTs (docs/LIGHTS.md §4.4)
ROOM_DIRECTOR = "director"          # room's rows over the lights: director.<appliance> (bool), director.light_scenes
ROOM_LIGHT_SCENES = "light_scenes"
#: a look's transition style -> the light transition kinds it may pick among (docs/LIGHTS.md §7.3); a song change's
#: style (contract.TRANSITION_STYLES) maps the same way, fade-dark to fade_dark
LIGHT_KINDS_FOR = {"cut": ("cut", "dark_move"), "crossfade": ("crossfade", "sweep"), "fade-dark": ("fade_dark",)}
LIFT_KINDS = ("dark_move", "cut")   # into a lift: the heads placed in the dark and lit on the line, else a cut
BAND_BASE_TERMS = ("genre", "rate", "clarity", "moods")   # director.bands.base.weights' keys (README S5.21)
GENRE_MIN_CONF = 0.4                # the local ML's genre word counts at this confidence (director.genre_min_conf;
                                    # structure's style rule: a leader's share, 0.5-0.95 on clear tracks, ~0.3 mixed)
LLM_SLEW_PER_S = 0.1                # §8.2: numbers slewed <= 0.1 per update
# Starting points, overridable in show.yaml (director.listener_bias): the energy nudge per listener trajectory word
# (contract.TRAJECTORY_STATES), x its confidence.
LLM_TRAJECTORY_BIAS = {"building": 0.05, "peak": 0.1, "sustaining": 0.0, "steady": 0.0, "releasing": -0.05,
                       "winding_down": -0.1}
# README S5.22 (owner, 18 Oct): the listener's approach.change word -> room.direction's change_rate while no feel sets
# it (show.yaml director.listener_change; starting points, the band rows' own values: still 0.15 .. peak 0.75)
LLM_CHANGE_RATE = {"slow": 0.15, "medium": 0.45, "fast": 0.75}
EMPHASIS_EDGES = (0.4, 0.75)        # starting point (director.emphasis_edges): arousal base | accent | highlight
EMPHASIS_HYST = 0.05
LOOK_MIN_LEAD_S = 0.35              # an announced change lands at least this far ahead (>= 250 ms, plus a tick)
ANNOUNCE_HORIZON_S = 4.0            # a phrase line is decided when it is this close (or one bar)
GRID_CONF = 0.5                     # bar_conf needed to use the clock's bars and phrases
ENTRY_FADE_S = 8.0                  # starting point (director.entry_fade_s): lamps fade in from house (§8.6)
GLIDE_S = 0.12                      # a tick's small change glides over about one tick
HOUSE_GLIDE_S = 0.3                 # House lights: "instant"
ROLE_GLIDE_S = 3.0                  # new art, or a palette that vanished: the lamps glide over this
TIME_FADE_S = 3.0                   # §8.5: changes by time crossfade over 2-4 s
VARIATION_BARS = 64                 # starting point (director.variation_bars): a variation while Keep holds (§8.5)
PAUSE_S, DAMPER_UP = 2.0, 0.1       # starting points (director.between_pieces pause_s, damper_up; §8.1)
SILENCE_SONG_S = 8.0                # starting point (director.new_song_after_s): sound after this silence = a new song
SILENT_GATE = 0.05
CATALOG_POLL_S = 300.0
COLOUR_CACHE = 512                  # lamp colours by their quantised inputs (the tick's budget is 1 ms p95)
QUANT = 0.005                       # saturation and drift depth are quantised to this for the cache
LOG_MEM = 500
LOG_MAX_BYTES = 32 << 20
KARAOKE_LAMP_AHEAD_S = 0.25        # a karaoke song's file energy is read this far ahead for the lamps (a tick + their latency)
KARAOKE_FILE_W = 0.8               # ... and weighs this much against the mic's onsets (starting point)
REST_IGNORES = ("section_change", "build", "drop", "drop_armed", "breakdown")   # music events a resting room ignores
FX_PER_MOMENT = 2                  # light effects: groups one moment may light (lights.programs.effects_per_moment)
FX_BIG_PER_MOMENT = 3              # ... for a big moment (a drop, the last chorus: GAP_FREE_TRIGGERS)
FX_ROOM_MAX = 3                    # ... running in the whole room at once (lights.programs.effects_room_max)
TRACK_LEVEL_AHEAD_S = 4.0         # a karaoke song's line-up at its start: its file energy this far in (starting point)
# Starting points, overridable in show.yaml (director.transitions): how a look change crosses over for each vocab.yaml
# transition_style word. A style with no entry, or no style, crossfades over TIME_FADE_S.
TRANSITIONS = {"gentle": {"style": "crossfade", "beats": 4.0, "seconds": 4.0},
               "lively": {"style": "crossfade", "beats": 1.0, "seconds": 1.0},
               "wild": {"style": "cut", "beats": None, "seconds": 0.05}}
NEUTRAL_TRANSITION = {"style": "crossfade", "beats": None, "seconds": 3.0}
SLOW_TRANSITION = {"style": "crossfade", "beats": None, "seconds": 4.0}     # relaxing to the base look
DROP_CUT = {"style": "cut", "beats": None, "seconds": 0.05}                  # §8.5: a drop is a hard look cut
# Stage 4 (README S4.8)
CONTEXT_STALE_S = 3.0               # music.context comes at 1 Hz
RHYTHM_STALE_S = 1.0                # README S4.6: a music.rhythm frame over 1 s old is stale
E_HIST_N = 6000                     # energy samples kept for section energies (10 min at 10 Hz)
SUBDIVISIONS = (0.5, 0.25, 0.125)   # §8.5: a build steps the accent subdivision 1/2 -> 1/4 -> 1/8
GAP_FREE_TRIGGERS = ("drop", "final_chorus", "climax") + MOMENT_TRIGGERS   # big moments: never held back by lights.programs.effect_gap_bars
STROBE_MOMENT_S = 4.0               # strobes within this of a spent token are the same big moment (one token)
TOKEN_WINDOW_S = 3600.0             # peak_tokens_per_hour: at most that many spends in any 60 minutes
STRUCTURE_REASONS = ("section", "repeat", "drop", "track")   # look changes structure's events caused
EVENTS_LEAD_S = 1.1                 # show.yaml structure.events.min_lead_s (starting point, §5.4): a drop's or a new
                                    # song's look (with its GOBO step) lands on a bar at least this far ahead
SCREEN_LOOK_PATH = "/api/v1/screens/{id}/look"               # room's live look route (PATCH: palette)
SCREENS_RETRY_S = 15.0              # a screen whose PATCH failed is tried again after this
PICK_CUSTOM = "custom colours"      # the hold chip's words for a pick that has no name (README S5.8)
PICK_SCENE = "the scene's own"      # ... for palette null: the Room page's own words for "The scene's own colours"
SOURCE_REFUSED = (400, "bad_request")   # the old room's answer to a look PATCH with a key it doesn't know (S5.8)
MUSIC_EVENTS_MAX = 64
NEUTRAL_ROLE = {"palette_role": "base", "follow_screen": False, "chroma_max": "chroma_max", "motion": False}
# Song ends (README S5.17; SHOW_ENGINE §8.5 "Song ends", owner 17 Oct). Starting points, overridable in show.yaml
# (director.track_transitions): how the screens cross a song change. ``styles`` is keyed by vocab.yaml's
# transition_style words, with "default" for no feel or a word with no entry; ``cut``: "never" (a crossfade instead),
# "beat" (a cut on the first downbeat while the clock is at segue.cut_gate or better, else a crossfade), "always"
# (a cut; on the downbeat when the clock allows, else now); ``scale`` multiplies every length.
TRACK_TRANSITIONS = {
    "gap": {"out_s": 2.5, "in_s": 2.0, "min_s": 1.5, "max_s": 4.0, "dark_max_s": 8.0, "skip_out_s": 1.6,
            "lights_floor": 0.15},
    "segue": {"cut_gate": "beat", "crossfade_s": 2.0},
    "styles": {"gentle": {"cut": "never", "scale": 1.5}, "lively": {"cut": "beat", "scale": 1.0},
               "wild": {"cut": "always", "scale": 0.6}, "default": {"cut": "beat", "scale": 1.0}},
    "change": {"genre": True, "key_fifths": 2.0, "tempo_ratio": 0.08, "energy": 0.25, "artist": True,
               "big_share": 0.5, "unknown": "big"}}
DEFAULT_STYLE = "default"
CUT_RULES = ("never", "beat", "always")
GATE_RANK = {"none": 0, "dmx": 1, "beat": 2}        # clock gates, weakest first (contract.ClockData.gate)
TRACK_CUT = {"style": "cut", "beats": None, "seconds": 0.05}   # the director's own look at a song's cut
# Composition and balance (README S5.18)
END_FADE_S = 10.0                   # an armed song end cues the composer's fade until this long after its at_ms
# The song's treatment (README S5.33) and the Room page's reasoning (owner, 29 Oct: "surface more of the art
# director's reasoning within the rooms page during live modes too, so that it's possible to inspect whether it's
# behaving sensibly or not")
RATINGS_PATH = "/renderer/dev/ratings"          # the owner's stars per plug-in, through room's one front door
TREAT_TICK_S = 1.0
TREAT_MODE_WAIT_S = 2.0             # a mode's feel lands a moment after the mode: plan once it has
WHY_LOG_N = 12                      # the reasoning's recent decisions kept for the card
SCREENS_DWELL_MIN_S = 15.0          # while a feel changes the looks, the renderer's own dwell window starts here (its
                                    # own fastest minimum, stream_service DWELL_AT_1) and ends at the feel's dwell max:
                                    # the show decides when, the renderer's timer is only the fallback
# A karaoke song's sections from its lyrics (structure's lyric plan, music.context section.kind / .plan; owner,
# 26 Nov: "verse / chorus etc. triggers ... to help it control pacing", "song context ... should be doing more
# work"). While it runs: the screens change on the song's sections (dwell [KARAOKE_DWELL_MIN_S, 1.5 x its typical
# section, within KARAOKE_DWELL_MAX_S]), the energy is shaped by the section (SECTION_ENERGY: verses calmer,
# choruses lifted), and the song's catalogue genre (Deezer's, SONG_GENRES -> the vocabulary) leads the room's guess.
KARAOKE_DWELL_MIN_S = 8.0
# The song's own loudness (owner, 26 Nov: the a.d. "isn't using the live audio feed data smartly enough"): while a
# karaoke song plays, the band energy's swing is the room's short-term loudness (features.lufs_s) against THIS song's
# own median, in units of its spread (dB), not the absolute 0..1 energy (a quiet mic read 0.015 through a whole song
# and the swing never moved). REL_* are starting points.
REL_MIN_N = 15             # seconds of sound before the song's own level is known
REL_FLOOR_LUFS = -65.0     # quieter than this is silence, not the song
REL_MIN_SPREAD_DB = 2.0    # a flat song's spread is at least this
REL_SWING = 0.2            # rel 1 (a spread and a half over its median) lifts the band energy this much...
REL_SWING_DOWN = 0.15      # ...and rel -1 lowers it at most this much
REL_TAU_S = 1.5
# Track-relative intensity (owner, 26 Nov: "a.d. really failed to 'feel' the swell and then climax of 'My Way'";
# "as much of this live based on audio feed as poss because then our work also benefits live set vj work"):
# where the music is now within ITS OWN range so far (a track: the karaoke song, else structure's track, else the
# last INT_WINDOW_S), from the live features: short-term loudness (dB, any mic gain) INT_LOUD_W and busyness (the
# drive and onset lanes) the rest, each placed between its track's INT_LO_PCT and INT_HI_PCT percentiles (before
# INT_LEARN_S of it, a prior round its median).  The band energy is then the base (genre / the song's character)
# +- INT_SPAN by that position: a ballad's whisper and its climax span the screen's range, not +-0.2.
# tools/room/shape_eval scores it against each karaoke song's measured shape (utils/song_shape.py).
INT_LOUD_W = 0.75
INT_LO_PCT, INT_HI_PCT = 10, 95
INT_MIN_SPREAD_DB = 4.0
INT_PRIOR_DB = (-6.0, 3.0)     # before the track's range is learned: its median -6 dB .. +3 dB
INT_LEARN_S = 20
INT_HEAD_DB = 8.0              # early in a track, room above what has sounded so far (the swell to come), fading
INT_HEAD_S = 150.0             # ... over this many seconds of it (a quiet opening reads quiet, not "average")
INT_FOOT_DB = 4.0              # and the bottom of the range at least this far under its median
INT_WINDOW_S = 240.0           # no track known: the last four minutes are the range
INT_TAU_S = 1.2
INT_SPAN = 0.34                # the band energy: base -INT_SPAN .. base +INT_SPAN_UP (more room up: the climax)
INT_SPAN_UP = 0.45
KARAOKE_DWELL_MAX_S = (30.0, 90.0)
SECTION_ENERGY = {"verse": -0.08, "chorus": 0.15, "instrumental": 0.05, "outro": -0.15}
# A karaoke song laid out ahead (songplan.py; owner, 27 Nov: "informed by song structure and shape metadata"). The
# director's own starting points for lights.programs' optional keys (light_scenes.PROGRAMS_OPTIONAL has the words).
RECALL_WEIGHT = 1000.0
GROW_STEP = 0.12
SECTION_FIT, SECTION_AGAINST = 2.5, 0.35
CARRIER_OTHERS = 0.25
DRIVE_LEVEL = 0.75
BIG_SECTIONS = ("final_chorus", "climax")      # the song's one biggest section: scenes written for a chorus fit it
from .song_character import SONG_GENRES  # noqa: E402  (Deezer's genres -> the vocabulary; shared with the feed)
from . import song_character as songc  # noqa: E402
# Practice (PianoView.practice 0..1; owner, 1 Nov). The Room page says "Sounds like practice" from PRACTICE_ON until it
# falls to PRACTICE_OFF. The screens' dwell min follows it in PRACTICE_STEP steps, moving to a new step only once
# practice is PRACTICE_HYST of a step away from the one it holds, so room.direction isn't republished for a wobble.
PRACTICE_ON, PRACTICE_OFF = 0.6, 0.35
PRACTICE_STEP, PRACTICE_HYST = 0.25, 0.6
VIA_WORDS = {"sonos": "Sonos said so", "player": "the Music page", "dsp": "heard in the sound",
             "cues": "heard it stop or fade", "sound": "heard in the sound"}
TRANSITION_WORDS = {"cut": "a cut", "crossfade": "a crossfade", "fade-dark": "through dark"}
CHANGE_LOOKS_WORDS = {"phrase": "on phrase lines", "time": "after a while, when the music changes",
                      "between_pieces": "between pieces"}
MIDDLE_DEPTH = 0.5                  # show.yaml looks.middle_depth's starting point (looks.py DEFAULT_MIDDLE_DEPTH)

#: show.yaml ``director`` keys the code falls back to when the file leaves one out: the design's own numbers (§8.4,
#: §8.5; starting points, as the module constants above they come from) or the neutral (no swell, no band words). The
#: file's values win.
DIRECTOR_FALLBACK = {
    "steps": {"size_from": "step_size", "max_from": "max_steps"}, "keep_s": 900.0,
    # One controlling logic (owner, 26 Nov: "the a.d. has to have dominion"): "director" = while a feel plays, every
    # scene change on every layer is this director's look_change (room.direction ``cues``: the renderer then cuts on
    # nothing else, and never on its own dwell); "structure" = as before (the screens cut on structure's events).
    "cues": "director", "land": {"default": 1.0, "human": 0.0}, "motion_groove": 0.0,
    "low": {"level": 0.10, "fade_s": 2.0}, "house": {"white_k": 2700.0, "level": 0.8}, "next_max_wait_s": 4.0,
    "art": {"poll_s": 60.0, "colours": 5, "sources": list(ART_SOURCES), "min_chroma": 0.03, "min_lightness": 0.3},
    "republish_s": 5.0, "accent_depth": {}, "bands": None, "genre_min_conf": GENRE_MIN_CONF,
    "transitions": TRANSITIONS, "listener_bias": LLM_TRAJECTORY_BIAS, "listener_change": LLM_CHANGE_RATE,
    "between_pieces": {"pause_s": PAUSE_S, "damper_up": DAMPER_UP}, "new_song_after_s": SILENCE_SONG_S,
    "novelty": NOVELTY, "variation_bars": float(VARIATION_BARS), "entry_fade_s": ENTRY_FADE_S,
    "emphasis_edges": list(EMPHASIS_EDGES),
    # Stage 4 (§8.5; show.yaml director.sections/peaks/build/breakdown, starting points, the same numbers)
    "sections": {"max_late_bars": 1.0, "express_gain": 0.5, "phase_hint_s": 1.5},
    "peaks": {"after_build_s": 30.0},
    "build": {"step_bars": 4.0, "step_bars_late": 2.0, "narrow": 0.6, "dip_level": 0.25, "dip_bars": 1.0,
              "hit_beats": 1.0, "hit_swell_ms": 300.0},
    "breakdown": {"floor_add": 0.1, "motion_scale": 0.5, "saturation_scale": 0.8},
    # the screens' palette (agreed with 2f and 04, 16 Oct): palette_transition_s is a starting point (the renderer's
    # own default, LIVE_V1 §1.11); send_palette false turns it off (hot-reloaded). Stage 5 (README S5.8): a person's
    # pick on a screen holds (hold_hand_picks, hot-reloaded); own_echo_s is agreed with 2f (16 Oct)
    "screens": {"send_palette": True, "palette_transition_s": 4.0, "hold_hand_picks": True, "own_echo_s": 3.0},
    # with no feel set (owner, 17 Oct: the director always resolves a palette): the palettes it picks from, as a
    # vibe's list (art = the screens' own stills). [] keeps the old neutral (artnet_out's fixed colour). Only the
    # colours: every other behaviour stays neutral until a feel is set.
    "no_feel": {"palettes": []},
    # design: restraint and coherence within a song (docs/LIGHT_DESIGN_NOTES.md; owner, 27 Nov: "a system that feels
    # the music and expresses it well", not one that "flashes like a school disco"). song_palette: a karaoke song
    # keeps the palette its first look landed with (its sections re-allocate the roles; a later plan's palette waits
    # for the next song). A flourish is a move whose lights carry a gesture (every head flies up, a pump, a sweep
    # through): after one, the next flourish_gap section changes go across plainly, and a karaoke song has at most
    # flourish_per_song of them, the last kept for its big moment (a big move is never held back). Starting points.
    "design": {"song_palette": True, "flourish_per_song": 3.0, "flourish_gap": 2.0},
    # a karaoke song's brief (brief.py): on = the director is held to its idiom, palette and section map; wind_bars /
    # settle_bars: how long before a lift the lights pull in, and how long a landing takes to settle (phrasing.py);
    # lift_min: a section this much bigger than the one before is a lift
    # heard_min: with no brief (music nobody laid out ahead), a section predicted while the music builds is a lift
    # once structure's build_progress has reached this
    "brief": {"enabled": True, "wind_bars": 2.0, "settle_bars": 1.0, "lift_min": 0.12, "heard_min": 0.3},
    # song ends (README S5.17)
    "track_transitions": TRACK_TRANSITIONS,
    # composition and balance (README S5.18; compose.py): observe | drive, the loudness, range, headroom and limits
    "compose": comp.COMPOSE_FALLBACK}
#: Stage 4's show.yaml director keys: section -> key -> (lowest, highest) allowed, or bool
STAGE4_KEYS: dict[str, dict[str, Any]] = {
    "sections": {"max_late_bars": (0.0, 64.0), "express_gain": (0.0, 2.0), "phase_hint_s": (0.0, 10.0)},
    "peaks": {"after_build_s": (0.0, 600.0)},
    "build": {"step_bars": (0.25, 64.0), "step_bars_late": (0.25, 64.0), "narrow": (0.0, 1.0), "dip_level": (0.0, 1.0),
              "dip_bars": (0.0, 16.0), "hit_beats": (0.0, 16.0), "hit_swell_ms": (300.0, 10000.0)},
    "breakdown": {"floor_add": (0.0, 1.0), "motion_scale": (0.0, 1.0), "saturation_scale": (0.0, 1.0)},
    "screens": {"send_palette": bool, "palette_transition_s": (0.0, 60.0), "hold_hand_picks": bool,
                "own_echo_s": (0.0, 60.0)},
    "design": {"song_palette": bool, "flourish_per_song": (0.0, 50.0), "flourish_gap": (0.0, 16.0)},
    "brief": {"enabled": bool, "wind_bars": (0.0, 16.0), "settle_bars": (0.0, 8.0), "lift_min": (0.0, 1.0),
              "heard_min": (0.0, 1.0)}}


#: The look changes whose moves the design's flourish pacing governs (a new song, a drop and a person's Next are
#: their own occasions)
#: A scene outside the song's idiom: its weight x this (never drawn while one inside it fits the group).
IDIOM_OUT = 1e-9
FLOURISH_REASONS = ("section", "repeat", "dwell")
#: A heard track_end more than this before a known song's own ending is a quiet bar in it, not its end (29 Nov).
HEARD_END_EARLY_S = 2.0


def ending_holds(held: bool, by: str, reason: str) -> bool:
    """A look landing after a karaoke song has ended (its ending ``held`` dark) leaves it dark when it is the
    director's own change (novelty, dwell, feel) in the silence after the song (29 Nov: Happy's last hit at 4:03, a
    novelty look at 4:04 brought the lamps back up, so the song never ended dark). The next song, a person's Next, a
    change the music's structure causes, or dark_max_s end it."""
    return held and by == "director" and reason not in STRUCTURE_REASONS


def flourish_held(reason: str, n: int, since: int, per_song: float, gap: float, in_song: bool) -> bool:
    """Whether a change of ``reason`` goes across plainly (show.yaml director.design): within ``gap`` changes of the
    last flourish, or once a karaoke song (``in_song``) has had all but the one kept for its big moment. ``n``:
    flourishes this song; ``since``: changes since the last one."""
    if reason not in FLOURISH_REASONS:
        return False
    return since < int(gap) or (in_song and n >= max(0, int(per_song) - 1))


def _c01(x: float) -> float:
    return 0.0 if not x > 0.0 else 1.0 if x > 1.0 else x


def _num(v: Any, default: Optional[float] = None) -> Optional[float]:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return float(v)
    return default


def _r3(v: Any) -> Optional[float]:
    """A 0..1 number rounded for room.direction, or None when there is none."""
    x = _num(v)
    return None if x is None else round(_c01(x), 3)


def _dur_words(s: float) -> str:
    """Seconds in the Room page's words: "45 s" under 90 s, else whole minutes ("2 min")."""
    return f"{int(round(s))} s" if s < 90 else f"{int(round(s / 60.0))} min"


def _ema(prev: Optional[float], x: float, dt: float, tau: float) -> float:
    if prev is None:
        return x
    return prev + (x - prev) * (1.0 - math.exp(-dt / tau)) if dt > 0 else prev


def _lerp(rng: Any, u: float) -> float:
    lo, hi = float(rng[0]), float(rng[1])
    return lo + (hi - lo) * _c01(u)


def room_screens() -> Optional[tuple[str, ...]]:
    """The renderer screen ids of the director's room, in rooms.json order: the deployment's default room's
    ``screens`` (smconfig). None when there is no rooms.json, no default room or no screens list (every screen room
    reports is then the room's). The art the director samples and the ensemble's unplaced screens use it (audit
    SHOW-2, E6), so another room's screen (finsbury's lab) never colours this room's palette."""
    try:
        import smconfig
        rid = smconfig.default_room()
        scr = smconfig.rooms().get(rid, {}).get("screens") if rid else None
    except Exception:                                    # noqa: BLE001 - no rooms.json: no scope
        return None
    return tuple(x for x in scr if isinstance(x, str)) if isinstance(scr, list) else None


def other_room_screens() -> frozenset:
    """The screens of every rooms.json room other than the director's (the deployment's default room). The one
    ensemble is the primary room's (audit E9): another room's screen fixture is never a player. Empty when there is
    no rooms.json or no default room."""
    try:
        import smconfig
        rid = smconfig.default_room()
        if not rid:
            return frozenset()
        return frozenset(s for r, spec in smconfig.rooms().items() if r != rid
                         for s in (spec.get("screens") if isinstance(spec.get("screens"), list) else [])
                         if isinstance(s, str))
    except Exception:                                    # noqa: BLE001 - no rooms.json: no scope
        return frozenset()


def _call(fn: Optional[Callable], *a: Any, **kw: Any) -> Any:
    """An input slot: None when missing or when it raises (degrade, never fail a tick)."""
    if fn is None:
        return None
    try:
        return fn(*a, **kw)
    except Exception:
        return None


# -- the clock grid (the Link formula, as clock.py's consumer helpers; no import of another module) -----------------------
class Grid:
    """Bars and phrases from a music.clock body. ``ok``: usable for bar/phrase timing (gate beat|dmx, bar_conf >= 0.5)."""

    def __init__(self, body: Optional[dict], now_s: float) -> None:
        self.body = body
        b = body or {}
        self.bpm = _num(b.get("bpm"), 0.0) or 0.0
        self.gate = b.get("gate") if isinstance(b.get("gate"), str) else "none"
        self.conf = _num(b.get("conf"), 0.0) or 0.0
        self.bar_conf = _num(b.get("bar_conf"), 0.0) or 0.0
        self.bpb = max(1, int(_num(b.get("beats_per_bar"), 4) or 4))
        self.pb = max(1, int(_num(b.get("phrase_bars"), 8) or 8))
        self.bar_anchor = int(_num(b.get("bar_anchor_beat"), 0) or 0)
        self.anchor_s = (_num(b.get("anchor_ms"), 0.0) or 0.0) / 1000.0
        self.beat_anchor = int(_num(b.get("beat_at_anchor"), 0) or 0)
        self.has_grid = self.bpm > 0.0
        self.ok = self.has_grid and self.gate in ("beat", "dmx") and self.bar_conf >= GRID_CONF
        self.beat_s = 60.0 / self.bpm if self.has_grid else None
        self.bar_s = self.beat_s * self.bpb if self.beat_s else None
        self.phrase_s = self.bar_s * self.pb if self.bar_s else None

    def beat_at(self, t_s: float) -> float:
        return self.beat_anchor + (t_s - self.anchor_s) * self.bpm / 60.0 if self.has_grid else math.nan

    def t_of_beat(self, k: float) -> float:
        return self.anchor_s + (k - self.beat_anchor) * 60.0 / self.bpm

    def bar_at(self, t_s: float) -> int:
        return math.floor((self.beat_at(t_s) - self.bar_anchor) / self.bpb + 1e-9)

    def next_line(self, after_s: float, bars: int = 1) -> tuple[float, int]:
        """(time, bar index) of the first bar line that is a multiple of ``bars`` bars at or after ``after_s``."""
        rel = (self.beat_at(after_s) - self.bar_anchor) / (self.bpb * bars)
        n = math.ceil(rel - 1e-9)
        bar = n * bars
        return self.t_of_beat(self.bar_anchor + bar * self.bpb), bar


# -- patch.yaml (read-only: devices -> lamps and screens) ---------------------------------------------------------------
def parse_patch(raw: Any) -> tuple[dict[str, dict], dict[str, dict]]:
    """(lamps, screens): ``{device id: {"kind", "screen", "placement", "label"}}`` for every device whose profile
    carries r/g/b. A device's kind is its ``kind:`` or its id's prefix (the patch format's own rule)."""
    if not isinstance(raw, dict):
        raise ValueError("patch: not a mapping")
    profiles = raw.get("profiles") or {}
    devices = raw.get("devices") or {}
    if not isinstance(profiles, dict) or not isinstance(devices, dict):
        raise ValueError("patch: profiles and devices must be mappings")
    lamps: dict[str, dict] = {}
    screens: dict[str, dict] = {}
    for did, d in devices.items():
        if not isinstance(d, dict):
            continue
        prof = profiles.get(d.get("profile"))
        chans = prof.get("channels") if isinstance(prof, dict) else None
        fields = {c.get("field") for c in chans if isinstance(c, dict)} if isinstance(chans, list) else set()
        if not set(RGB_FIELDS) <= fields:
            continue
        kind = str(d.get("kind") or str(did).split(".", 1)[0])
        info = {"kind": kind, "screen": d.get("screen") if isinstance(d.get("screen"), str) else None,
                "placement": d.get("placement") if isinstance(d.get("placement"), str) else None,
                "label": str(d.get("label") or did)}
        (screens if kind == SCREEN_KIND else lamps)[str(did)] = info
    return lamps, screens


def layout_from_rig(view: Any) -> Optional[tuple[dict[str, dict], dict[str, dict]]]:
    """(lamps, screens) from the fixture registry (README S5.8, Stage 5): the ``lamp`` fixtures whose type has
    ``colour`` in its attrs, and the ``screen`` fixtures, each ``{"kind", "screen", "placement", "label", "role",
    "house"}`` (a fixture's own ``role`` wins over its placement; ``house`` is fixtures.yaml's, what House lights and
    an entry fade start from when room has no stored state for it). None without a view that has fixtures (no rig,
    or an error with no last good registry): the caller keeps patch.yaml's layout."""
    fixtures = view.get("fixtures") if isinstance(view, dict) else None
    if not isinstance(fixtures, dict) or not fixtures:
        return None
    types = view.get("types") if isinstance(view.get("types"), dict) else {}
    lamps: dict[str, dict] = {}
    screens: dict[str, dict] = {}
    for fid, f in fixtures.items():
        if not isinstance(f, dict):
            continue
        t = types.get(f.get("type")) if isinstance(types.get(f.get("type")), dict) else {}
        kind = t.get("kind") or f.get("kind")
        info = {"kind": kind, "screen": f.get("screen") if isinstance(f.get("screen"), str) else None,
                "placement": f.get("placement") if isinstance(f.get("placement"), str) else None,
                "label": str(f.get("label") or fid), "role": f.get("role") if isinstance(f.get("role"), str) else None,
                "house": f.get("house") if isinstance(f.get("house"), dict) else None}
        if kind == SCREEN_KIND:
            screens[str(fid)] = info
        elif kind == LAMP_KIND and COLOUR_ATTR in (t.get("attrs") or ()):
            lamps[str(fid)] = info
    return lamps, screens


def white_tint(white: pal.Rgb, colour: pal.Rgb, amount: float, cap: Optional[float]) -> pal.Rgb:
    """A role with a white (``white_k``): that white, tinted toward ``colour`` by ``amount`` (the look's saturation),
    with the tint's OKLab (a, b) distance from the white at most ``cap`` (the role's ``chroma_max``; README S5.14).
    A colour's neutral axis is re-anchored on the white in proportion to how achromatic it is, so a grey or white
    palette leaves the white exactly as it is (the key light stays at key_cct, §8.8), and a fully coloured one moves
    toward the colour itself, as far as the cap lets it (no cap: the old mix, the colour at amount 1)."""
    Lw, aw, bw = pal.to_oklab(white)
    Lc, ac, bc = pal.to_oklab(colour)
    Cw, Cc = math.hypot(aw, bw), math.hypot(ac, bc)
    s = min(1.0, Cc / Cw) if Cw > 1e-9 else 1.0
    u = _c01(amount)
    da, db, dL = u * (ac - s * aw), u * (bc - s * bw), u * s * (Lc - Lw)
    d = math.hypot(da, db)
    k = 1.0 if cap is None or d <= cap else max(0.0, cap) / d
    return pal.from_oklab((Lw + dL * k, aw + da * k, bw + db * k))


# -- song ends: the transition (README S5.17) ------------------------------------------------------------------------------
def key_fifths(a: Optional[str], a_mode: Optional[str], b: Optional[str], b_mode: Optional[str]) -> Optional[int]:
    """Steps between two keys on the circle of fifths, 0..6: the same, parallel (C / C minor) and relative (C / A
    minor) keys are 0 (structure's own rule for a key jump); others compare their relative majors. None: unknown."""
    if a not in contract.KEY_NAMES or b not in contract.KEY_NAMES:
        return None
    pa, pb = contract.KEY_NAMES.index(a), contract.KEY_NAMES.index(b)
    if pa == pb:
        return 0
    ma = (pa + 3) % 12 if a_mode == "minor" else pa
    mb = (pb + 3) % 12 if b_mode == "minor" else pb
    d = ((mb - ma) * 7) % 12
    return min(d, 12 - d)


def tempo_off(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """|b / a - 1| with the ratio folded by octaves into [1/sqrt 2, sqrt 2] (x2 and x0.5 are the same tempo)."""
    if not a or not b or a <= 0 or b <= 0:
        return None
    r = b / a
    while r > math.sqrt(2.0):
        r /= 2.0
    while r < 1.0 / math.sqrt(2.0):
        r *= 2.0
    return abs(r - 1.0)


def change_size(old: Optional[dict], new: Optional[dict], rules: dict) -> tuple[str, dict[str, bool]]:
    """("big" | "small", {term: differs}) between two contract.TrackProfile: each term known on both sides votes
    (rules: genre words differ; keys >= key_fifths apart; tempo off by > tempo_ratio; mean energy >= energy apart;
    Sonos's artist differs; a rule set to null/false is off). big when at least big_share of the votes differ;
    ``unknown`` when nothing is known on both sides (a Sonos change at once: the new song isn't heard yet)."""
    terms: dict[str, bool] = {}
    o, n = old if isinstance(old, dict) else {}, new if isinstance(new, dict) else {}
    if rules.get("genre") and isinstance(o.get("genre"), str) and isinstance(n.get("genre"), str):
        terms["genre"] = o["genre"] != n["genre"]
    kf = _num(rules.get("key_fifths"))
    d = key_fifths(o.get("key"), o.get("mode"), n.get("key"), n.get("mode"))
    if kf is not None and d is not None:
        terms["key"] = d >= kf - 1e-9
    tr = _num(rules.get("tempo_ratio"))
    off = tempo_off(_num(o.get("bpm")), _num(n.get("bpm")))
    if tr is not None and off is not None:
        terms["tempo"] = off > tr + 1e-9
    en = _num(rules.get("energy"))
    eo, ew = _num(o.get("energy")), _num(n.get("energy"))
    if en is not None and eo is not None and ew is not None:
        terms["energy"] = abs(ew - eo) >= en - 1e-9
    if rules.get("artist") and isinstance(o.get("artist"), str) and isinstance(n.get("artist"), str) \
            and o["artist"] and n["artist"]:
        terms["artist"] = o["artist"].casefold() != n["artist"].casefold()
    if not terms:
        return str(rules.get("unknown") or "big"), terms
    share = sum(1 for v in terms.values() if v) / len(terms)
    return ("big" if share >= float(rules.get("big_share", 0.5)) - 1e-9 else "small"), terms


def choose_track_transition(cfg: dict, kind: str, ev: dict, facts: dict, style_word: Optional[str], *,
                            dark: bool, last: Optional[dict] = None) -> dict:
    """The transition for one track event (contract.TrackTransition), from show.yaml director.track_transitions
    (``cfg``). A gap (track_end via dsp; at a Sonos end, or armed ahead of it: the room silent or the song in its
    outro) fades through dark; a track_change fades in from dark only while the screens are dark (``dark``: this
    junction's track_end chose fade-dark and no sound_back came); anything else is a segue: by the feel's cut rule,
    a cut on the new song's first downbeat with the clock at segue.cut_gate or better, else a crossfade. A sound_back
    repeats ``last`` (the track_end's choice), whose in_s brings the screens back. The feel's ``scale`` lengthens or
    shortens every length (fade halves within gap.min_s..max_s). ``change``: the old and new songs' distance on a
    track_change, ``change.unknown`` before the new song is known."""
    styles = cfg["styles"]
    st = styles.get(style_word or "") or styles.get(DEFAULT_STYLE) or TRACK_TRANSITIONS["styles"][DEFAULT_STYLE]
    scale = float(st.get("scale", 1.0))
    if kind == "track_change":
        change, _terms = change_size(facts.get("old"), facts.get("new"), cfg["change"])
    else:
        change = str(cfg["change"].get("unknown") or "big")
    if kind == "track_end" and ev.get("detail") == "sound_back" and isinstance(last, dict):
        return dict(last)
    gap = cfg["gap"]
    if kind == "track_end" and ev.get("detail") == "skip":     # a person skipped: down with the player's fade, up
        return {"style": "fade-dark", "out_s": round(float(gap.get("skip_out_s", 1.6)), 3),   # with the new song
                "in_s": round(max(float(gap["min_s"]), min(float(gap["max_s"]), float(gap["in_s"]) * scale)), 3),
                "seconds": None, "on": "now", "change": change, "dark_max_s": round(float(gap["dark_max_s"]), 3)}
    if kind == "track_change":
        through_dark = dark and not facts.get("back")
    elif kind == "track_end" and ev.get("via") == "dsp":
        through_dark = True                               # the end in the sound: a gap, by definition
    else:
        through_dark = bool(facts.get("silent")) or facts.get("phase") == "outro"

    def bound(x: float) -> float:
        return round(max(float(gap["min_s"]), min(float(gap["max_s"]), x * scale)), 3)
    if through_dark:
        return {"style": "fade-dark", "out_s": bound(float(gap["out_s"])), "in_s": bound(float(gap["in_s"])),
                "seconds": None, "on": "now", "change": change, "dark_max_s": round(float(gap["dark_max_s"]), 3)}
    seg = cfg["segue"]
    locked = GATE_RANK.get(str(facts.get("gate")), 0) >= GATE_RANK.get(str(seg["cut_gate"]), 2)
    rule = st.get("cut", "beat")
    if rule == "always" or (rule == "beat" and locked):
        return {"style": "cut", "out_s": None, "in_s": None, "seconds": 0.0, "on": "downbeat" if locked else "now",
                "change": change, "dark_max_s": None}
    return {"style": "crossfade", "out_s": None, "in_s": None, "seconds": round(float(seg["crossfade_s"]) * scale, 3),
            "on": "now", "change": change, "dark_max_s": None}


def parse_track_transitions(raw: Any, probs: list[str]) -> dict:
    """show.yaml director.track_transitions -> the resolved table (TRACK_TRANSITIONS fills what is missing; a bad
    value takes its starting point and is listed)."""
    out = json.loads(json.dumps(TRACK_TRANSITIONS))
    if raw is None:
        return out
    if not isinstance(raw, dict):
        probs.append("director.track_transitions: not a mapping: the starting points used")
        return out
    p = "director.track_transitions"
    for sec, keys in (("gap", ("out_s", "in_s", "min_s", "max_s", "dark_max_s", "lights_floor")),
                      ("segue", ("crossfade_s",))):
        got = raw.get(sec)
        if got is None:
            continue
        if not isinstance(got, dict):
            probs.append(f"{p}.{sec}: not a mapping")
            continue
        for k in keys:
            if k in got:
                v = _num(got[k])
                if v is not None and 0.0 <= v <= 60.0:
                    out[sec][k] = v
                else:
                    probs.append(f"{p}.{sec}.{k}: {got[k]!r} is not a number in 0..60")
        if sec == "segue" and "cut_gate" in got:
            if got["cut_gate"] in ("dmx", "beat"):
                out["segue"]["cut_gate"] = got["cut_gate"]
            else:
                probs.append(f"{p}.segue.cut_gate: {got['cut_gate']!r} is not dmx|beat")
    g = out["gap"]
    if g["min_s"] > g["max_s"]:
        probs.append(f"{p}.gap: min_s over max_s: the starting points used")
        g["min_s"], g["max_s"] = TRACK_TRANSITIONS["gap"]["min_s"], TRACK_TRANSITIONS["gap"]["max_s"]
    styles = raw.get("styles")
    if styles is not None:
        if isinstance(styles, dict):
            ok: dict[str, dict] = {}
            for word, v in styles.items():
                sc = _num(v.get("scale", 1.0)) if isinstance(v, dict) else None
                if isinstance(v, dict) and v.get("cut", "beat") in CUT_RULES and sc is not None and 0.0 < sc <= 10.0:
                    ok[str(word)] = {"cut": v.get("cut", "beat"), "scale": sc}
                else:
                    probs.append(f"{p}.styles.{word}: needs cut never|beat|always and scale in 0..10")
            ok.setdefault(DEFAULT_STYLE, dict(TRACK_TRANSITIONS["styles"][DEFAULT_STYLE]))
            out["styles"] = ok
        else:
            probs.append(f"{p}.styles: not a mapping")
    ch = raw.get("change")
    if ch is not None:
        if not isinstance(ch, dict):
            probs.append(f"{p}.change: not a mapping")
        else:
            for k in ("genre", "artist"):
                if k in ch:
                    if isinstance(ch[k], bool) or ch[k] is None:
                        out["change"][k] = bool(ch[k])
                    else:
                        probs.append(f"{p}.change.{k}: {ch[k]!r} is not true/false")
            for k, hi in (("key_fifths", 6.0), ("tempo_ratio", 1.0), ("energy", 1.0), ("big_share", 1.0)):
                if k in ch:
                    v = ch[k]
                    if v is None and k != "big_share":
                        out["change"][k] = None                # that term off
                    elif _num(v) is not None and 0.0 <= v <= hi:
                        out["change"][k] = float(v)
                    else:
                        probs.append(f"{p}.change.{k}: {v!r} is not a number in 0..{hi:g}")
            if "unknown" in ch:
                if ch["unknown"] in contract.CHANGE_SIZES:
                    out["change"]["unknown"] = ch["unknown"]
                else:
                    probs.append(f"{p}.change.unknown: {ch['unknown']!r} is not big|small")
    return out


class Director:
    """Component ``director`` (contract.Component). Everything runs on show-brain except ``palette_fn``,
    ``snapshot`` and the ``provides`` readers, which read references swapped there."""

    name = "director"
    tick_hz = contract.BRAIN_TICK_HZ

    def __init__(self, ctx: contract.BrainContext, *, vibes: Optional[Vibes] = None,
                 catalog: Optional[pal.Catalog] = None, patch_path: pathlib.Path = contract.PATCH_FILE,
                 log_path: Optional[pathlib.Path] = contract.DIRECTOR_LOG,
                 wall: Callable[[], float] = time.time, mono: Callable[[], float] = time.monotonic,
                 vibes_path: Optional[pathlib.Path] = None, light_scenes: Optional[lscenes.Catalogue] = None,
                 rng: Optional[random.Random] = None, art_tags_path: pathlib.Path = contract.ART_TAGS_FILE,
                 taste_path: Optional[pathlib.Path] = None) -> None:
        self.ctx = ctx
        self._taste_path = taste_path                    # treatment.Taste's file (None: kept in memory only)
        self._mono = mono
        # owner, 28 Oct: room.direction's art wish: the listener's (confident) else art_tags.yaml music_art by genre
        self.art_tags = contract.ArtTags(art_tags_path)
        self._art_llm: Optional[dict] = None
        # light scenes (README S5.24): the process's catalogue (the rig's look engine reads the same one)
        self.light_scenes = light_scenes if light_scenes is not None else lscenes.shared()
        self._ls_rng = rng if rng is not None else random.Random(LIGHT_SCENE_SEED)
        self.light_scene: Optional[str] = None
        self.light_scene_why: Optional[str] = None
        self._ls_at: Optional[float] = None               # when it was picked (monotonic s)
        self._ls_reason = "first"                         # why the next automatic pick happens (none set yet)
        self._ls_drop: Optional[contract.LightSceneDrop] = None   # LookData.light_scene_drop: the last drop line
        self._ls_n = 0
        self._ls_stats = {"picks": 0, "drops": 0}
        # light programs and the flow (docs/LIGHTS.md §4, §7), all on show-brain
        self.lights_cfg: dict = lscenes.parse_lights(None, [])
        self._lights_gen = 0                              # +1 per configure: the groups' cache key
        self._fx_rng = random.Random(LIGHT_FX_SEED)
        self._groups: dict[str, contract.GroupInfo] = {}  # light_scenes.group_members, cached
        self._groups_key: Optional[tuple] = None
        self._groups_rig: Any = None                      # the registry view the groups were read from
        self._groups_problems: list[str] = []
        self._lp_tried: Optional[tuple] = None            # the last (catalogue, groups, look) a scene-less group tried
        # the room's say over the lights (its director.* rows, read from its status each tick): the appliances the
        # director may use, and the light scene tags a mode narrows the scenes to (appliances.py; owner, 28 Oct)
        self._apps_on: frozenset = frozenset()
        self._light_tags: tuple = ()
        self._apx = appmod.Executor()
        self._apx_st: dict[str, Any] = {"busy": False, "error": None, "sends": 0}
        # appliances on a mains relay (appliances.RelayTimer; owner, 3 Dec: the Christmas lights' plug): each one's
        # timer, their sends, and latency.json as last read (when checked, its mtime, the document)
        self._relays: dict[str, appmod.RelayTimer] = {}
        self._relay_st: dict[str, Any] = {"busy": False, "error": None, "sends": 0}
        self._lat_cache: tuple = (-1e9, None, None)
        self._lp: dict[str, dict] = {}                    # group -> its program (scene, why, transition, since, at)
        # the light in the room (roomlight.py; docs/LIGHTS.md §7.5): each light type's output, the level each group
        # is brought down to while it plays with a featured low-power light, and the sums behind it (the snapshot)
        self._photo: dict = roomlight.load()
        self._group_level: dict[str, float] = {}
        self._room_light_view: dict = {}
        self._room_light_logged: Optional[tuple] = None
        self._lp_next: Optional[dict] = None              # an announced look's programs, until it lands
        self._lp_rev = 0                                  # +1 per change a reader must see (room.look goes at once)
        self._lp_rev_pub = 0
        self._fx: dict[str, list] = {}                    # leading group -> its running LightEffectRuns
        self._fx_meta: dict[str, dict] = {}               # run id -> {"phase", "out_s"} (never published)
        self._fx_last: dict[str, float] = {}              # leading group -> when its last effect fired (its line, s)
        self._fx_seen: dict[str, float] = {}              # trigger -> its last line (one a beat: a forecast and
                                                          # structure's own drop are one)
        self._fx_n = 0
        self._fx_log: collections.deque = collections.deque(maxlen=LIGHT_FX_LOG)
        self._fx_phase: Optional[str] = None
        self._fx_bar: Optional[int] = None
        self._flow_dec = flowmod.FlowDecider(self.lights_cfg["flow"])
        self._flow_dec.listener_min_conf = LLM_CONF
        self._flow_key: Optional[tuple] = None            # (dir, at, symmetry): a change bumps flow.id
        self._flow_anchor: Optional[tuple] = None         # (at_s, anchor_beat, period key)
        self._flow_n: Optional[tuple[str, int]] = None    # ("beats" | "s", the period's halvings): flow.period's
                                                          # hysteresis
        self._flow_scr: tuple[Any, dict] = (None, {})     # (key, FlowData.screens)
        self._flow_ev: collections.deque = collections.deque(maxlen=32)   # event ids the flow has heard
        self._space: Any = None                           # space.py's module once it is there (False: not there)
        self._flow: contract.FlowData = self._flow_still(0.0)
        self._mb: dict[str, Any] = {"sent": None, "sent_s": None, "due_s": None, "sends": 0, "error": None,
                                    "busy": False}        # the glitterball's motor (docs/LIGHTS.md §4.4)
        self._blinds: dict[str, Any] = {"sent": None, "sends": 0, "error": None}
        # the ensemble (docs/ENSEMBLE.md): players, interplay forms and gestures, all on show-brain
        self.ensemble = (ensmod.Ensemble(catalogue=ensmod.Catalogue(scorer=self.light_scenes),
                                         rng=random.Random(ENSEMBLE_SEED)) if ensmod is not None else None)
        self._ens_note_t: Optional[float] = None          # the newest piano note-on handed over
        self._ens_piano = False
        self._ens_players_key: Optional[tuple] = None
        self._ens_lamps: tuple = ()                       # lamp_parts with each colour resolved (maestro_palette_fn)
        self._ens_rev_pub: Optional[int] = None
        self._ens_log_s: Optional[float] = None
        self._ens_logged: dict = {}
        self.palettes = catalog if catalog is not None else pal.Catalog()
        self.vibes = vibes if vibes is not None else Vibes(pathlib.Path(vibes_path) if vibes_path is not None
                                                           else contract.VIBES_FILE, palette_names=self.palettes.names)
        self.patch_path = pathlib.Path(patch_path)
        self.log_path = pathlib.Path(log_path) if log_path is not None else None
        self._wall = wall
        # settings (show.yaml)
        self.cfg: dict = json.loads(json.dumps(DIRECTOR_FALLBACK))
        self.lamps_cfg: dict = {"placement_roles": {}, "default_role": None, "roles": {}}
        self.settings_problems: list[str] = []
        # patch (and, Stage 5, the fixture registry: ctx.rig)
        self.lamps: dict[str, dict] = {}
        self.screens: dict[str, dict] = {}
        self.patch_error: Optional[str] = None
        self._patch_layout: tuple[dict, dict] = ({}, {})   # patch.yaml's (lamps, screens), the fallback
        self._rig_seen: Any = None                         # the registry view the layout was last read from
        self._rig_layout: Optional[tuple[dict, dict]] = None
        self.lamps_from = "patch.yaml"                     # "fixtures.yaml" while the registry gives the layout
        self._patch_sig: Optional[tuple] = None
        # the target (L0) and nudges (L3), persisted
        self.target: Optional[contract.VibeTarget] = None
        self.target_source = "none"
        self.target_set_at: Optional[float] = None       # wall epoch
        self.restored = False
        self.mode: Optional[str] = None
        self.steps = 0
        self.palette_pick = contract.PALETTE_AUTO
        self.moods: Optional[list[str]] = None
        self.keep_until: Optional[float] = None          # monotonic
        self.house = False
        self.low = False
        # look state
        self.vs: contract.VibeSettings = self.vibes.effective(None)[0]
        self.known = False
        self.pal_on = False                         # colours resolve (a feel, or director.no_feel.palettes)
        self.vp: dict = {}
        self._vibe_name: Optional[str] = None            # the vibe entered (None: neutral)
        self.entered_s: Optional[float] = None
        self.look_n = 0
        self.look_started_s: Optional[float] = None
        self.look_bar: Optional[int] = None
        self.variation = 0
        self._var_mark_bar: Optional[int] = None
        self._var_mark_s: Optional[float] = None
        self.pal_idx = 0
        self.palette_name: Optional[str] = None          # what the look uses: catalog name | "art" | None (neutral)
        self.pending: Optional[dict] = None              # an announced change: {"at_s", "reason", "by", "advance"}
        self.next_pending = False
        self._pause_used = False
        self._phrase_passed = False
        self._relaxed = False
        self._relax = 0.0
        self._relax_done = False
        self._silent_since: Optional[float] = None
        self._song_change = False
        self._song_first_look = False                    # a new song's first look hasn't landed yet
        self._song_pal_locked = False                    # design.song_palette: this song has its palette
        self._fl_n, self._fl_since = 0, 99               # design: flourishes this song, changes since the last one
        self._idioms: dict = idiommod.load()             # config/live/idioms.yaml (read again at each new song)
        self._smom_cfg: dict = momentsmod.load()         # config/live/moments.yaml: the song's moments (each new song)
        self._mom_song: Optional[str] = None             # the karaoke song (its key) whose moments are chosen ...
        self._mom_chosen: list[dict] = []                # ... which they are (moments.choose)
        self._mom_done: set[str] = set()                 # ... and which were handed on (logged, hit, flashed)
        self._mom_env: list[dict] = []                   # the envelopes in the look now (LookData.moments)
        self._junction_env: list[dict] = []              # the song junction's envelopes now (_junction_envs)
        self._idiom_out: dict[str, frozenset] = {}       # idiom -> the scenes outside it
        self._scene_traits: dict[str, dict] = {}         # scene -> idiom.traits (read again at each new song)
        self._sec_brief: Optional[dict] = None           # the brief's word on the section being landed
        self._sec_size: Optional[float] = None           # ... and the size of the one before it
        self._arrival: Optional[dict] = None             # the lift being wound up to or settled from (phrasing.py)
        self._brief_said: Optional[str] = None
        self._bpal: tuple[Optional[str], Optional[str]] = (None, None)   # (song, the brief palette settled for it)
        self._prev_song_pal: Optional[str] = None        # the palette the song before this one played in
        self._emphasis = 0
        self._band: Optional[int] = None
        self._split_hi = False
        self._swing_hist: collections.deque = collections.deque(maxlen=600)   # (t, heard music) at 1 Hz
        self._band_base: Optional[float] = None   # the last absolute base (README S5.21), for the readback
        # README S5.22: what the listener's confident beliefs say for the style of approach (_llm_guide), and the
        # band base's genre term while the listener sets it (slewed <= LLM_SLEW_PER_S from what it was)
        self._guide: dict = {"genre": None, "intensity": None, "change": None, "transitions": None}
        self._gterm: Optional[float] = None
        self._gterm_t: Optional[float] = None
        self._gterm_from: Optional[str] = None
        self._look_why: Optional[dict] = None     # {"why": words, "t"}: room.why's look line
        self._band_idx: Optional[int] = None      # the band words' row now (held director.bands.dwell_s)...
        self._band_cand: Optional[int] = None     # ...and the row waiting to take over, since
        self._band_since: Optional[float] = None
        # music state
        self._t_prev: Optional[float] = None
        self.lv = 0.0
        self._cold = True
        self._stale_since: Optional[float] = None
        self._e: Optional[float] = None
        self._onset: Optional[float] = None
        self._tension: Optional[float] = None
        self._chord: Optional[float] = None
        self._register: Optional[float] = None
        self._nov_fast: Optional[float] = None
        self._nov_slow: Optional[float] = None
        self._llm_bias = 0.0
        self.music: dict = {}
        # art stills and the catalog API
        self.art: dict[str, dict] = {}                   # screen -> {"colours": [Rgb], "roles", "at_s"}
        self._room_screens = room_screens()              # this room's screens (rooms.json; None: every one)
        self._other_screens = other_room_screens()       # other rooms' screens: never ensemble players (E9)
        self._art_sids: tuple[str, ...] = ()             # the screens whose art can be sampled (_art_ids)
        self._art_next = 0.0
        self._art_busy = False
        self._art_error: Optional[str] = None
        self._cat_next = 0.0
        self._cat_busy = False
        # the picture on the screens (picture.py; owner, 26 Nov): what shows now and what is queued next
        self.pic_facts = picmod.Facts()
        self._pic: Optional[dict] = None                 # {"at": mono s, "screen", "now", "next", "fx": [names]}
        self._pic_next = 0.0
        self._pic_busy = False
        self._tasks: set = set()
        self._reload_next = 0.0
        # outputs
        self._pal: Optional[tuple] = None                # (t0, t1, frm, to, frm_lab, to_lab), swapped by reference
        self._last_direction: Optional[dict] = None
        self._last_look: Optional[dict] = None
        self._dir_pub_s = -1e9
        self._look_pub_s = -1e9
        self._dir_seq = 0
        self._look_seq = 0
        self._ev_seq = 0
        self._look_out: Optional[tuple] = None
        self._gate_ref: Optional[float] = None
        self.direction: Optional[contract.DirectionData] = None
        self.look: Optional[contract.LookData] = None
        self._roles_key: Optional[tuple] = None
        self._screen_roles: dict[str, contract.PaletteRoles] = {}
        # stats and log
        self._tick_ms: collections.deque = collections.deque(maxlen=600)
        self.looks = 0
        self.events = 0
        self.published = 0
        self._log: collections.deque = collections.deque(maxlen=LOG_MEM)
        self._log_error: Optional[str] = None
        self._snap: dict = {}
        self._vs_pub: Optional[contract.VibeSettings] = None
        self._now_s: Optional[float] = None
        self._restore_check = False                      # the first RoomView after a restore decides (restore())
        self._eff_key: Optional[tuple] = None
        self._eff: tuple = (self.vs, False)
        self._eff_problems: list[str] = []
        self._entry_fade = False
        self._fade_s: Optional[float] = None             # a landed look change: crossfade over this
        self._house_toggled: Optional[float] = None      # House / Low toggled: glide over this
        self._force_look = False
        self._look_transition: Optional[dict] = None
        self._words_now: dict = {}
        self._colour_cache: collections.OrderedDict = collections.OrderedDict()
        self._p95: Optional[float] = None
        self._p95_next = 0.0
        self._pview_key: Optional[tuple] = None
        self._pview: dict = {}
        self._pal_chosen: Optional[str] = None
        # Stage 4: sections, builds, drops and peak tokens (README S4.8), all on show-brain
        self._mev: collections.deque = collections.deque(maxlen=MUSIC_EVENTS_MAX)   # structure's events, not yet read
        self._mc: Optional[dict] = None                  # music.context while fresh
        self._phase_ctx = contract.SECTION_PHASES[0]     # its section.phase
        self._phase_hint: Optional[tuple[str, float]] = None   # (phase, since): an event's phase, until the context
        self._track_id: Optional[int] = None
        self._ctx_track: Optional[tuple] = None          # (id, via, at_s): a new track id seen in the context
        self._sec_mem: dict[str, dict] = {}              # letter -> {"palette", "variation", "look_id"} (this track)
        # moves (moves.py; owner, 26 Nov): a change of scene composed across the layers
        self.moves = movesmod.Moves()
        # the line-up (light_scenes.pick_lineup; show.yaml lights.lineups): which light groups play, which rest
        self._lineup: Optional[str] = None               # the one playing (its name)
        self._lineup_next: Optional[tuple] = None        # ((look id, reason, by), name): drawn for a pending change
        self._lineup_apply: Optional[str] = None         # set while that change's programs are picked
        self._move: Optional[dict] = None                # the pending look change's: {"key", "name", "why", "move"}
        self._move_apply: Optional[dict] = None          # set while that change's programs are picked
        self._sec_kind: Optional[str] = None             # the section playing, by a lyric plan (moves.SECTION_KINDS)
        self._sec_kinds: tuple[Optional[str], Optional[str]] = (None, None)   # the last boundary: (from, into)
        self._sec_level: Optional[float] = None          # the section coming: the song's level over it (songplan.py)
        self._sec_letter: Optional[str] = None           # ... and its letter (a chorus is one letter all song)
        self._light_mem: dict[str, dict] = {}            # letter -> {"lineup", "level", "scenes": {group: scene},
                                                         # "carrier"}: the lights' look for it (this track)
        self._carrier: Optional[str] = None              # the light group that carries the beat in this look
        self._lineup_how: Optional[str] = None           # how the last line-up was chosen: drawn | recalled | grown
        self._last_boundary_s: Optional[float] = None
        self._e_hist: collections.deque = collections.deque(maxlen=E_HIST_N)   # (t_s, smoothed energy)
        self._x = (0.0, 0.0, 0.0, 0.0)                   # the section's expression: (from, to, t0, t1), in u units
        self._tokens: collections.deque = collections.deque()   # peak-token spends (monotonic s), the last hour
        self._armed: Optional[dict] = None               # a reserved token at a drop line: {"at_s", "section_id"}
        self._strobe_paid: Optional[float] = None        # the line of the last big moment a strobe was paid for
        self._groove = 0.0                               # the direction's groove, averaged (GROOVE_TAU_S)
        self._groove_t: Optional[float] = None
        # each song's own groove, remembered (state dir groove.json): a song's first scenes are drawn before its
        # groove can be heard, so a song played before starts from what it measured then (sync_eval, 26 Nov: Dancing
        # Queen drew its first scene on the last song's groove)
        self._groove_path = self.log_path.parent / "groove.json" if self.log_path is not None else None
        self._groove_songs: dict[str, float] = {}
        self._groove_key: Optional[str] = None
        self._groove_acc = [0.0, 0]                      # this song's sum and count while it sounds
        self._groove_saved = 0.0
        try:
            if self._groove_path is not None and self._groove_path.exists():
                got = json.loads(self._groove_path.read_text())
                self._groove_songs = {str(k): float(v) for k, v in got.items() if _num(v) is not None}
        except (OSError, ValueError):
            pass
        self._moment = contract.MOMENTS[0]               # the room's moment (contract.MOMENTS): what the lights' scenes
        self._moment_since = 0.0                         # and effects are commissioned for, besides the music
        self._moments_cfg = {**MOMENTS_FALLBACK, "energy": {}}
        self._picture_fit: dict[str, float] = dict(picmod.FIT)   # show.yaml lights.picture
        self._air = atmod.Air()                          # the room's haze (atmosphere.py)
        self.haze_pick: Optional[str] = None             # a person's haze level (set_haze), until the mode changes
        self.haze_hand: Optional[float] = None           # a person's hazer output, 0..1 (set_haze_hand): kept across
                                                         # mode changes and restarts until let go (owner, 4 Dec)
        self._air_next = 0.0
        self._air_drive: Optional[float] = None          # the music's drive held over minutes (haze_follows)
        self._air_drive_at: Optional[float] = None
        self._air_follow = "off"                         # the level the held drive asks for now (atmosphere.follow_level)
        self._air_hazers: tuple[Any, list] = (None, [])  # (the rig view they came from, [(fixture id, type)])
        self._air_path = self.log_path.parent / "atmosphere.json" if self.log_path is not None else None
        self._air_saved = 0.0                            # when the estimate was last written (monotonic s)
        self._air_load()
        # the room's measured haze (owner, 3 Dec: "a calibration logic for hazer levels"): the state dir, never the repo
        self._air_cal_path = self.log_path.parent / "haze_calibration.json" if self.log_path is not None else None
        self._air_cal_load()
        self._last_line_s: Optional[float] = None        # the last armed line that spent its token
        self._hit: Optional[tuple] = None                # (t0, t1, {lamp: rgb}, predicted): the unison hit, in
                                                         # LookData.hit and maestro_palette_fn (README S5.14)
        self._hit_want: Optional[tuple[float, float]] = None   # an unarmed drop's hit, coloured at the next compose
        self._build: Optional[dict] = None               # {"start_bar", "idx", "step_bar"}: the subdivision steps
        self._build_last_s: Optional[float] = None       # the last moment a build was heard
        self._drop_inside_s: Optional[float] = None      # a drop with no token: it shows inside the look
        self._cut_mark: Optional[tuple[float, str]] = None   # (at_s, reason) of the last drop/track look: a section
                                                         # boundary within 2 bars of it is the same boundary
        self._ev_lead = EVENTS_LEAD_S                    # show.yaml structure.events.min_lead_s
        self.gobo_steps = 0                              # GOBO steps (ctx.section_change): one per look that lands
        self.sec_stats: dict[str, Any] = {"events": {k: 0 for k in contract.MUSIC_EVENT_KINDS}, "looks": 0,
                                          "recalled": 0, "kept": 0, "expressed": 0, "tokens_spent": 0,
                                          "tokens_refused": 0, "tokens_refunded": 0}
        self._scr: dict[str, Any] = {"palette": None, "sent": {}, "sent_at": {}, "retry": {}, "busy": False,
                                     "why": "no feel is set", "error": None, "live": [], "sends": 0, "picks": 0,
                                     "own_echoes": 0}
        # Stage 5: the screens' hand-pick hold (README S5.8), all on show-brain
        self.screen_pick: Optional[contract.ScreenPick] = None   # persisted as nudges.screen_pick
        self._look_source = contract.LOOK_SOURCE_STATES[0]       # "unknown": does this room boot take {source}?
        self._look_boot: Optional[str] = None            # the room boot (ctx.room_boot) that _look_source is about
        self._echo: dict[str, tuple[Any, float]] = {}    # screen -> (palette we last PATCHed there, monotonic s)
        # song ends (README S5.17), all on show-brain
        self._junction: Optional[dict] = None            # the song now ending: {"track_id", "dark", "transition",
                                                         # "kind", "held"}, until its track_change
        self._dip_in: Optional[dict] = None              # ... and its way back in: {"t0", "in_s", "floor"}
        self._mom_hold: Optional[dict] = None            # a karaoke song's ending, held dark past the song: {"env", "until"}
        self._song_dip: Optional[dict] = None            # fade-dark's outgoing half on the lamps: {"t0", "out_s",
                                                         # "in_s", "until", "track_id"} (to the vibe's floor, never off)
        self.ends_stats: dict[str, Any] = {"chosen": {}, "held": 0, "dips": 0, "dip_released": 0}
        # composition and balance (README S5.18), all on show-brain
        self._cstate = comp.State()                      # the composer's memory (compose.step changes only this)
        self._cfg_gen = 0                                # +1 per configure: the limits cache's key
        self._ctab_key: Optional[tuple] = None
        self._ctab: dict = comp.table(None)
        self._csrc = "defaults"                          # "feel" | "defaults": whose limits are in use
        self._cval: list[str] = []                       # the validator's lines for the limits in use
        self._cblock: Optional[dict] = None              # LookData.compose, built before the look
        self._cnom: Optional[dict] = None                # {class: values}: the nominal plans (direction, unplanned lamps)
        self._clamps: Optional[dict] = None              # {member id | "*": (level, pulse)}: artnet_out's lamps (drive)
        self._plan_sent: Optional[dict] = None           # what set_look_out(plan=) last sent (drive)
        self._feat_now: Optional[dict] = None            # this tick's features while fresh
        self._end_armed: Optional[float] = None          # an armed song end's at (s): a fade cue
        self._fold: tuple[float, float] = comp.FOLD_DEFAULT
        self._resp_sig: Optional[tuple] = None
        self._resp_problem: Optional[str] = None
        self._middle_depth = MIDDLE_DEPTH
        # the song's treatment (treatment.py, README S5.33; owner, 29 Oct): one plan per song, chosen together
        self.treat = treatmod.Treatments(log_event=self._log_event, taste=treatmod.Taste(self._taste_path, wall),
                                         mono=mono, wall=wall)
        self._treat_rev = 0                              # the plan revision the director last applied
        self._treat_next_s = 0.0                         # the next once-a-second treatment tick
        self._treat_due: Optional[tuple[float, str]] = None   # (at, why): a plan to make (a mode or feel entered)
        self._treat_pal: Optional[str] = None            # a later plan's palette, for the next look that lands
        self._treat_n = 0                                # songs planned without a track id (a mode, a stretch)
        self._np_target: Optional[str] = None            # show.yaml situations.sonos.now_playing (the room member)
        self._ev_last: dict = {}                         # the last Evidence (the card's "what it goes on")
        self._why_log: collections.deque = collections.deque(maxlen=WHY_LOG_N)   # (wall s, words): the Room page
        self.practice = 0.0                              # PianoView.practice now (0: no piano)
        self._practice_on = False                        # the Room page's "Sounds like practice" (hysteresis)
        self._practice_q = 0.0                           # practice, stepped, for the screens' dwell min
        self._practice_rest_s = float(STRUCTURE_FALLBACK["track"]["practice_rest_s"])
        self._build_snapshot(mono())

    # ================================================================================================================
    # Component
    # ================================================================================================================
    def provides(self) -> dict:
        return {"vibe": self._vibe_now, "target": self._target_now, "engaged": self._engaged_now,
                "on_mode_change": self.on_mode_change, "on_music_event": self.on_music_event,
                "on_room_event": self.on_room_event, "track_transition": self.track_transition, "held": self._held}

    def on_music_event(self, ev: dict) -> None:
        """structure's room.event (contract.MusicEventData), on show-brain: queued for this tick (structure ticks
        first in the same 10 Hz beat)."""
        if isinstance(ev, dict) and ev.get("kind") in contract.MUSIC_EVENT_KINDS:
            self._mev.append(ev)

    def _held(self) -> bool:
        """A person holds the look: Keep this look, or their change (Next look, a palette pick) still pending."""
        return self.keep_until is not None or (self.pending is not None and self.pending.get("by") == "human")

    def track_transition(self, ev: dict, facts: dict) -> Optional[dict]:
        """ctx.track_transition (README S5.17): structure calls it on show-brain, synchronously, while it builds a
        track_end_armed, track_end or track_change; what it returns goes on that event. {"held": True} while a person
        holds the look (no transition: the renderer leaves the change alone, and our own look change doesn't fire);
        else {"transition": choose_track_transition(...)}, by the feel's transition_style (none: the "default" rule:
        the screens follow songs without a feel too). Remembers this junction, so the track_change knows whether the
        screens went dark."""
        if not isinstance(ev, dict) or ev.get("kind") not in contract.TRACK_EVENT_KINDS:
            return None
        facts = facts if isinstance(facts, dict) else {}
        kind = ev["kind"]
        tid = ev.get("track_id")
        prev = ev.get("prev_track_id") if kind == "track_change" else tid
        j = self._junction if (self._junction is not None and self._junction.get("track_id") == prev) else None
        if self._held():
            self.ends_stats["held"] += 1
            if kind == "track_change":
                self._junction = None
            else:
                self._junction = {"track_id": tid, "dark": False, "transition": None, "kind": kind, "held": True}
            return {"held": True}
        early = self._heard_end_early(ev) if kind == "track_end" else None
        if early is not None:
            # a known song whose ending is known: a heard end before it is a quiet bar in the song, not its end (29
            # Nov: Happy's a cappella bar at 3:50, 13 s before its last hit, dipped the room dark on every draw)
            self._junction = {"track_id": tid, "dark": False, "transition": None, "kind": kind, "held": True}
            self._log_event("song_end", {"ignored": "heard before the song's own ending", "via": ev.get("via"),
                                         "song_s": round(early[0], 1), "ending_s": round(early[1], 1)})
            return {"held": True}
        style = self._words(self.vs)["transition_style"] if (self.known and self._vibe_name is not None) else None
        tr = choose_track_transition(self.cfg["track_transitions"], kind, ev, facts, style,
                                     dark=bool(j and j.get("dark")), last=(j or {}).get("transition"))
        self.ends_stats["chosen"][tr["style"]] = self.ends_stats["chosen"].get(tr["style"], 0) + 1
        if kind == "track_change":
            self._junction = None
            self._plan_now(ev, tr)                        # README S5.33: the plan reaches the renderer first
        elif kind == "track_end":
            back = ev.get("detail") == "sound_back"
            self._junction = {"track_id": tid, "dark": tr["style"] == "fade-dark" and not back,
                              "transition": tr, "kind": kind, "held": False}
        else:
            self._junction = {"track_id": tid, "dark": bool(j and j.get("dark")), "transition": tr, "kind": kind,
                              "held": False}
        self._log_event("transition", {"event": {k: ev.get(k) for k in ("kind", "id", "via", "track_id",
                                                                          "prev_track_id", "detail", "at_ms")},
                                       "style": style, "transition": tr, "facts": {
                                           k: facts.get(k) for k in ("silent", "phase", "gate", "back")},
                                       "old": facts.get("old"), "new": facts.get("new")})
        return {"transition": tr, **self._flow_track_event(ev)}       # docs/LIGHTS.md §7.2: flow_id, sweep_beats

    def _heard_end_early(self, ev: Mapping[str, Any]) -> Optional[tuple[float, float]]:
        """(where in the song, its ending's start) when a track_end the room heard (not the player's) comes more
        than HEARD_END_EARLY_S before the playing known song's own ending (its moments' end: a fade's start, a
        cold or ringing last hit); else None. A fade's heard end, inside the fade, is the end."""
        if ev.get("via") == "player" or ev.get("detail") == "sound_back":
            return None
        np_ = self._karaoke_np()
        pos = _num((np_ or {}).get("pos_s"))
        end = next((m for m in self._mom_chosen or () if m.get("kind") == "end"), None)
        if pos is None or end is None or self._mom_song != str(np_.get("key")) or _num(end.get("t")) is None:
            return None
        at = _num(ev.get("at_ms"))
        t = pos + ((at / 1000.0 - self._now_s) if at is not None and self._now_s is not None else 0.0)
        return (t, float(end["t"])) if t < float(end["t"]) - HEARD_END_EARLY_S else None

    def on_room_event(self, type_: str, data: dict) -> None:
        """A room WS event (autopilot.RoomLink, on show-brain). Only ``screen.look`` matters here (README S5.8): one
        that carries a ``source`` says this room boot takes ours; one with a ``palette`` that isn't ours is a person's
        pick on a screen, which holds the screens' palette while ``hold_hand_picks`` is on."""
        if type_ != contract.ROOM_SCREEN_LOOK or not isinstance(data, dict):
            return
        source = data.get("source")
        if "source" in data:
            self._set_look_source(contract.LOOK_SOURCE_STATES[1], self._look_boot, "event")
        if "palette" not in data:
            return                                       # not a palette change (direction, auto, ...)
        sc = self._scr
        screen = data.get("screen") if isinstance(data.get("screen"), str) else ""
        if screen and screen in (_call(getattr(self.ctx, "room_excluded", None)) or ()):
            return                                       # a room outside the show ("show": false): never a hold
        palette = data["palette"]
        echo = self._echo.get(screen)
        own_s = float(self.cfg["screens"]["own_echo_s"])
        if source == contract.SHOW_SOURCE or (echo is not None and echo[0] == palette
                                              and self._mono() - echo[1] <= own_s):
            sc["own_echoes"] += 1
            return
        sc["picks"] += 1
        scfg = self.cfg["screens"]
        # a hold only means something while the director is sending the screens' palette: a vibe plays and
        # send_palette is on (README S5.14); otherwise (and with hold_hand_picks off) the pick is only logged
        why = None
        if not scfg["hold_hand_picks"]:
            why = "director.screens.hold_hand_picks is off"
        elif not self.pal_on:
            why = "no palette is playing"
        elif not scfg["send_palette"]:
            why = "director.screens.send_palette is off"
        self._log_event("screen_pick", {"what": "picked", "event": dict(data), "held": why is None,
                                        **({"why": why} if why else {})})
        if why is not None:
            return
        self.screen_pick = {"palette": palette, "label": self._pick_label(palette), "screen": screen,
                            "at": round(self._wall(), 3), "source": source if isinstance(source, str) else None}
        self._changed()

    def _pick_label(self, palette: Any) -> str:
        """The chip's words for a pick: the catalog's label for a name, else the name; null (the screen card's "The
        scene's own colours") reads as the scene's own; anything else "custom colours"."""
        if isinstance(palette, str) and palette:
            return self.palettes.label(palette)          # the name itself when the catalog doesn't know it
        if palette is None:
            return PICK_SCENE
        return PICK_CUSTOM

    def _set_look_source(self, state: str, boot: Optional[str], via: str) -> None:
        """The probe's answer for ``boot`` (dropped when the room has restarted since); logged once per change."""
        if boot != self._look_boot or state == self._look_source:
            return
        self._look_source = state
        self._log_event("look_source", {"state": state, "boot": boot, "via": via})

    def _end_pick(self, why: str) -> None:
        """End the hold: forget what was sent, so the director's palette goes back to every live screen at once."""
        pick, self.screen_pick = self.screen_pick, None
        sc = self._scr
        sc["sent"].clear()
        sc["sent_at"].clear()
        sc["retry"].clear()
        self._log_event("screen_pick", {"what": "cleared", "why": why, "pick": pick})

    def _vibe_now(self) -> Optional[contract.VibeSettings]:
        return self._vs_pub

    def _target_now(self) -> Optional[contract.VibeTarget]:
        return self.target

    def _engaged_now(self) -> bool:
        return bool(self._snap.get("engaged"))

    def configure(self, settings: dict) -> None:
        """show.yaml's ``director`` and ``lamps`` sections. A bad value falls back (DIRECTOR_FALLBACK) and is listed."""
        probs: list[str] = []
        s = settings if isinstance(settings, dict) else {}
        d = s.get("director") if isinstance(s.get("director"), dict) else {}
        cfg = json.loads(json.dumps(DIRECTOR_FALLBACK))
        for key in ("keep_s", "next_max_wait_s", "republish_s", "new_song_after_s", "novelty", "variation_bars",
                    "entry_fade_s", "genre_min_conf"):
            if key in d:
                v = _num(d[key])
                if v is not None and v > 0:
                    cfg[key] = v
                else:
                    probs.append(f"director.{key}: {d[key]!r} is not a positive number")
        if "motion_groove" in d:
            v = _num(d["motion_groove"])
            if v is not None and 0.0 <= v <= 1.0:
                cfg["motion_groove"] = v
            else:
                probs.append(f"director.motion_groove: {d['motion_groove']!r} isn't 0..1: 0")
        if "cues" in d:
            if d["cues"] in contract.CUES_OWNERS:
                cfg["cues"] = d["cues"]
            else:
                probs.append(f"director.cues: {d['cues']!r} isn't {' or '.join(contract.CUES_OWNERS)}: director")
        if isinstance(d.get("land"), dict):
            for k, v in d["land"].items():
                if k in cfg["land"] and _num(v) is not None and 0.0 <= v <= 1.0:
                    cfg["land"][k] = float(v)
                else:
                    probs.append(f"director.land.{k}: {v!r} isn't default | human: 0..1")
        ad = d.get("art") if isinstance(d.get("art"), dict) else {}
        if "sources" in ad:
            src = ad["sources"]
            if isinstance(src, list) and src and all(isinstance(x, str) and "{id}" in x for x in src):
                cfg["art"]["sources"] = list(src)
            else:
                probs.append(f"director.art.sources: {src!r} is not a list of templates with {{id}}")
        for key in ("min_chroma", "min_lightness"):
            if key in ad:
                v = _num(ad[key])
                if v is not None and v >= 0:
                    cfg["art"][key] = v
                else:
                    probs.append(f"director.art.{key}: {ad[key]!r} is not a number >= 0")
        nf = d.get("no_feel")
        if nf is not None:
            pl = nf.get("palettes") if isinstance(nf, dict) else None
            if isinstance(pl, list) and all(isinstance(x, str) and x for x in pl):
                cfg["no_feel"]["palettes"] = list(pl)
            else:
                probs.append(f"director.no_feel: {nf!r} is not {{palettes: [names]}}")
        ee = d.get("emphasis_edges")
        if ee is not None:
            if (isinstance(ee, list) and len(ee) == 2 and all(_num(x) is not None for x in ee)
                    and 0.0 <= ee[0] <= ee[1] <= 1.0):
                cfg["emphasis_edges"] = [float(ee[0]), float(ee[1])]
            else:
                probs.append(f"director.emphasis_edges: {ee!r} is not [low, high] in 0..1")
        for key, sub in (("steps", ("size_from", "max_from")), ("low", ("level", "fade_s")),
                         ("house", ("white_k", "level")), ("art", ("poll_s", "colours")),
                         ("between_pieces", ("pause_s", "damper_up"))):
            got = d.get(key)
            if got is None:
                continue
            if not isinstance(got, dict):
                probs.append(f"director.{key}: not a mapping")
                continue
            for k2 in sub:
                if k2 in got:
                    v = got[k2]
                    if key == "steps":
                        if isinstance(v, str) or _num(v) is not None:
                            cfg[key][k2] = v
                        else:
                            probs.append(f"director.{key}.{k2}: {v!r}")
                    elif _num(v) is not None and v >= 0:
                        cfg[key][k2] = float(v)
                    else:
                        probs.append(f"director.{key}.{k2}: {v!r} is not a number")
        ad = d.get("accent_depth")
        if isinstance(ad, dict):
            cfg["accent_depth"] = {k: _c01(float(v)) for k, v in ad.items() if _num(v) is not None}
        elif ad is not None:
            probs.append("director.accent_depth: not a mapping")
        bands = d.get("bands")
        if bands is not None:
            b = self._check_bands(bands, probs)
            cfg["bands"] = b
        tr = d.get("transitions")
        if tr is not None:
            if isinstance(tr, dict):
                ok = {}
                for style, v in tr.items():
                    if (isinstance(v, dict) and v.get("style") in ("cut", "crossfade")
                            and all(v.get(k) is None or (_num(v.get(k)) is not None and v[k] >= 0)
                                    for k in ("beats", "seconds"))):
                        ok[str(style)] = {"style": v["style"], "beats": _num(v.get("beats")),
                                          "seconds": _num(v.get("seconds"))}
                    else:
                        probs.append(f"director.transitions.{style}: needs style cut|crossfade, beats, seconds")
                cfg["transitions"] = ok
            else:
                probs.append("director.transitions: not a mapping")
        lb = d.get("listener_bias")
        if lb is not None:
            if isinstance(lb, dict):
                cfg["listener_bias"] = {str(k): max(-0.5, min(0.5, float(v))) for k, v in lb.items()
                                        if _num(v) is not None}
            else:
                probs.append("director.listener_bias: not a mapping")
        lc = d.get("listener_change")
        if lc is not None:
            if isinstance(lc, dict):
                cfg["listener_change"] = {str(k): _c01(float(v)) for k, v in lc.items() if _num(v) is not None}
            else:
                probs.append("director.listener_change: not a mapping")
        for key, spec in STAGE4_KEYS.items():
            got = d.get(key)
            if got is None:
                continue
            if not isinstance(got, dict):
                probs.append(f"director.{key}: not a mapping")
                continue
            for k2, lim in spec.items():
                if k2 not in got:
                    continue
                v = got[k2]
                if lim is bool:
                    if isinstance(v, bool):
                        cfg[key][k2] = v
                    else:
                        probs.append(f"director.{key}.{k2}: {v!r} is not true/false")
                elif _num(v) is not None and lim[0] <= v <= lim[1]:
                    cfg[key][k2] = float(v)
                else:
                    probs.append(f"director.{key}.{k2}: {v!r} is not a number in {lim[0]:g}..{lim[1]:g}")
        cfg["track_transitions"] = parse_track_transitions(d.get("track_transitions"), probs)
        cfg["compose"] = comp.parse_settings(d.get("compose"), probs)          # README S5.18
        self.cfg = cfg
        lk = s.get("looks") if isinstance(s.get("looks"), dict) else {}
        md = _num(lk.get("middle_depth"))                  # the look engine's own key (it lists a bad one)
        self._middle_depth = md if md is not None and 0.0 <= md <= 1.0 else MIDDLE_DEPTH
        stc = s.get("structure") if isinstance(s.get("structure"), dict) else {}
        evc = stc.get("events") if isinstance(stc.get("events"), dict) else {}
        lead = _num(evc.get("min_lead_s"))
        self._ev_lead = lead if lead is not None and lead > 0 else EVENTS_LEAD_S
        trc = stc.get("track") if isinstance(stc.get("track"), dict) else {}
        prs = _num(trc.get("practice_rest_s"))           # structure's key (it lists a bad one): between_pieces' pause
        self._practice_rest_s = prs if prs is not None and prs >= 0 else float(
            STRUCTURE_FALLBACK["track"]["practice_rest_s"])
        lam = s.get("lamps") if isinstance(s.get("lamps"), dict) else {}
        pr = lam.get("placement_roles") if isinstance(lam.get("placement_roles"), dict) else {}
        roles = lam.get("roles") if isinstance(lam.get("roles"), dict) else {}
        clean_roles: dict[str, dict] = {}
        for rname, r in roles.items():
            if not isinstance(r, dict):
                probs.append(f"lamps.roles.{rname}: not a mapping")
                continue
            rr = dict(NEUTRAL_ROLE)
            rr.update(r)
            if rr.get("palette_role") not in contract.PALETTE_ROLES:
                probs.append(f"lamps.roles.{rname}.palette_role: {rr.get('palette_role')!r}: base used")
                rr["palette_role"] = "base"
            ah = rr.get("avoid_hues")
            if ah is not None and not (isinstance(ah, list) and all(
                    isinstance(x, list) and len(x) == 2 and all(_num(y) is not None for y in x) for x in ah)):
                probs.append(f"lamps.roles.{rname}.avoid_hues: not a list of [lo, hi] degrees: ignored")
                rr["avoid_hues"] = None
            dy = rr.get("dynamics")                        # README S5.18: the role's weight W in the composer
            if dy is not None and not (_num(dy) is not None and 0.0 <= dy <= 2.0):
                probs.append(f"lamps.roles.{rname}.dynamics: {dy!r} is not a number in 0..2: "
                             f"director.compose.weights used")
                rr["dynamics"] = None
            clean_roles[str(rname)] = rr
        for pl, rn in pr.items():
            if rn not in clean_roles:
                probs.append(f"lamps.placement_roles.{pl}: {rn!r} is not a role")
        dr = lam.get("default_role")
        if dr is not None and dr not in clean_roles:
            probs.append(f"lamps.default_role: {dr!r} is not a role")
        self.lamps_cfg = {"placement_roles": {str(k): v for k, v in pr.items() if v in clean_roles},
                          "default_role": dr if dr in clean_roles else None, "roles": clean_roles}
        self.lights_cfg = lscenes.parse_lights(s.get("lights"), probs)     # docs/LIGHTS.md §12
        self._photo = roomlight.load(problems=probs)                       # config/room/photometry.yaml
        self._air.configure(atmod.parse((s.get("lights") or {}).get("atmosphere")
                                        if isinstance(s.get("lights"), dict) else None, probs))   # the hazers
        self._picture_fit = picmod.parse_fit((s.get("lights") or {}).get("picture")
                                             if isinstance(s.get("lights"), dict) else None, probs)
        mo = (s.get("lights") or {}).get("moments") if isinstance(s.get("lights"), dict) else None
        self._moments_cfg = {**MOMENTS_FALLBACK, "energy": {}}
        if isinstance(mo, dict):
            la = _num(mo.get("lull_after_s"))
            if la is not None and la > 0:
                self._moments_cfg["lull_after_s"] = la
            elif mo.get("lull_after_s") is not None:
                probs.append(f"lights.moments.lull_after_s: {mo.get('lull_after_s')!r} isn't seconds: "
                             f"{MOMENTS_FALLBACK['lull_after_s']:g}")
            ss = _num(mo.get("screen_share"))             # the screens' scenes tagged for the moment: their share
            if ss is not None and 0.0 <= ss <= 1.0:
                self._moments_cfg["screen_share"] = ss
            elif mo.get("screen_share") is not None:
                probs.append("lights.moments.screen_share: needs 0..1: none")
            en = mo.get("energy")                         # the most energy the director directs in each moment
            if isinstance(en, dict):
                self._moments_cfg["energy"] = {k: _c01(float(v)) for k, v in en.items()
                                               if k in contract.MOMENTS and _num(v) is not None}
            elif en is not None:
                probs.append("lights.moments.energy: needs {lead_in | waiting | lull: 0..1}: none")
        if self.ensemble is not None:                     # docs/ENSEMBLE.md §10
            ens_probs: list[str] = []
            self.ensemble.configure(ensmod.parse_settings(s.get("ensemble"), ens_probs), ens_probs)
            probs += ens_probs
        self._flow_dec.configure(self.lights_cfg["flow"])
        self._lights_gen += 1
        self.treat.configure(s.get("treatment"), probs)   # README S5.33
        sit = s.get("situations") if isinstance(s.get("situations"), dict) else {}
        so = sit.get("sonos") if isinstance(sit.get("sonos"), dict) else {}
        self._np_target = so.get("now_playing") if isinstance(so.get("now_playing"), str) else None
        self.settings_problems = probs
        self._roles_key = None
        self._cfg_gen += 1
        self._ctab_key = None
        self._check_response(force=True)

    @staticmethod
    def _check_bands(b: Any, probs: list[str]) -> Optional[dict]:
        if not isinstance(b, dict):
            probs.append("director.bands: not a mapping")
            return None
        edges = b.get("edges")
        words = b.get("words")
        if (not isinstance(edges, list) or not edges or not all(_num(e) is not None for e in edges)
                or sorted(edges) != edges):
            probs.append("director.bands.edges: an ascending list of numbers")
            return None
        if not isinstance(words, dict) or not words:
            probs.append("director.bands.words: a mapping of band -> words")
            return None
        names = list(words)
        n_bands = len(edges) + 1
        split = b.get("split") if isinstance(b.get("split"), dict) else None
        split_band = None
        if split is not None:
            split_band = int(_num(split.get("band"), 1) or 0)    # default: the second band, as music_direction.py
            if not (0 <= split_band < n_bands and isinstance(split.get("by"), str)
                    and _num(split.get("up")) is not None and _num(split.get("down")) is not None):
                probs.append("director.bands.split: needs by, up, down (and band in range)")
                split, split_band = None, None
        want = n_bands + (1 if split is not None else 0)
        if len(names) != want:
            probs.append(f"director.bands.words: {len(names)} bands named, {want} expected: band words off")
            return None
        table = []
        for n in names:
            w = words[n] if isinstance(words[n], dict) else {}
            table.append({"name": n, "moods": [x for x in w.get("moods") or [] if isinstance(x, str)],
                          "fx_moods": [x for x in w.get("fx_moods") or [] if isinstance(x, str)],
                          "transition_style": w.get("transition_style")
                          if isinstance(w.get("transition_style"), str) else None,
                          "change_rate": _c01(w["change_rate"]) if _num(w.get("change_rate")) is not None else None})
        dwell = _num(b.get("dwell_s"), 0.0) or 0.0
        if dwell < 0:
            probs.append(f"director.bands.dwell_s: {b.get('dwell_s')!r} is not >= 0: 0 used")
            dwell = 0.0
        return {"edges": [float(e) for e in edges], "hysteresis": _num(b.get("hysteresis"), 0.0) or 0.0,
                "split": split, "split_band": split_band, "table": table, "dwell_s": dwell,
                "base": Director._check_band_base(b.get("base"), probs)}

    @staticmethod
    def _check_band_base(raw: Any, probs: list[str]) -> Optional[dict]:
        """director.bands.base: how energetic the music is, absolutely (genre_energy per vocab genre word, the onset
        rate that reads 1, the terms' weights), and how far the normalised energy swings it (swing round its running
        median over swing_window_s). None: the band words read the heard energy alone."""
        if raw is None:
            return None
        if not isinstance(raw, dict):
            probs.append("director.bands.base: not a mapping: off")
            return None
        ge = raw.get("genre_energy") if isinstance(raw.get("genre_energy"), dict) else {}
        w = raw.get("weights") if isinstance(raw.get("weights"), dict) else {}
        out = {"genre_energy": {str(k): _c01(float(v)) for k, v in ge.items() if _num(v) is not None},
               "rate_full": _num(raw.get("rate_full"), 0.0) or 0.0,
               "weights": {k: max(0.0, _num(w.get(k), 0.0) or 0.0) for k in BAND_BASE_TERMS},
               "swing": max(0.0, _num(raw.get("swing"), 0.0) or 0.0),
               "swing_max": max(0.0, _num(raw.get("swing_max"), 1.0) or 0.0),
               "swing_max_down": max(0.0, _num(raw.get("swing_max_down"), _num(raw.get("swing_max"), 1.0)) or 0.0),
               "swing_window_s": max(1.0, _num(raw.get("swing_window_s"), 60.0) or 60.0),
               "phase_lift": {str(k): float(v) for k, v in (raw.get("phase_lift") or {}).items()
                              if _num(v) is not None} if isinstance(raw.get("phase_lift"), dict) else {}}
        if out["rate_full"] <= 0 or not any(out["weights"].values()):
            probs.append("director.bands.base: needs rate_full > 0 and a weight: off")
            return None
        return out

    def restore(self, saved: dict) -> None:
        """state.json's ``director``: the target and nudges. A passed Keep is dropped; the first mode that differs
        from the saved one clears every nudge."""
        if not isinstance(saved, dict) or not saved:
            return
        t = saved.get("target")
        if isinstance(t, dict) and isinstance(t.get("vibe"), str):
            tgt: contract.VibeTarget = {"vibe": t["vibe"], "listening": bool(t.get("listening", False))}
            if isinstance(t.get("overrides"), dict) and t["overrides"]:
                tgt["overrides"] = dict(t["overrides"])
            self.target = tgt
            self.target_source = saved.get("target_source") if saved.get("target_source") in ("mode", "api") \
                else "mode"
            self.target_set_at = _num(saved.get("target_set_at"))
            self.restored = True
        self.mode = saved.get("mode") if isinstance(saved.get("mode"), str) else None
        n = saved.get("nudges") if isinstance(saved.get("nudges"), dict) else {}
        self.steps = int(_num(n.get("steps"), 0) or 0)
        p = n.get("palette")
        self.palette_pick = p if isinstance(p, str) and p else contract.PALETTE_AUTO
        m = n.get("moods")
        self.moods = ([x for x in m if isinstance(x, str)] or None) if isinstance(m, list) else None
        ku = _num(n.get("keep_until"))
        now_w = self._wall()
        self.keep_until = self._mono() + (ku - now_w) if ku is not None and ku > now_w else None
        self._restore_check = self.mode is not None
        self.house = bool(n.get("house", False))
        self.low = bool(n.get("low", False)) and not self.house
        sp = n.get(contract.SCREEN_PICK)
        if isinstance(sp, dict) and "palette" in sp:     # the hold (S5.8); a junk record is dropped
            src = sp.get("source")
            self.screen_pick = {"palette": sp["palette"],
                                "label": sp["label"] if isinstance(sp.get("label"), str) and sp["label"]
                                else self._pick_label(sp["palette"]),
                                "screen": sp["screen"] if isinstance(sp.get("screen"), str) else "",
                                "at": _num(sp.get("at"), self._wall()), "source": src if isinstance(src, str) else None}

    def persist(self) -> Optional[dict]:
        k = self._keep_in()
        ku = round(self._wall() + k, 3) if k is not None else None
        return {"target": dict(self.target) if self.target else None,
                "target_source": self.target_source if self.target_source in ("mode", "api") else "mode",
                "target_set_at": self.target_set_at, "mode": self.mode,
                "nudges": {"steps": self.steps, "palette": self.palette_pick, "moods": list(self.moods)
                           if self.moods else None, "keep_until": ku, "house": self.house, "low": self.low,
                           contract.SCREEN_PICK: dict(self.screen_pick) if self.screen_pick else None}}

    def start(self) -> None:
        self.palettes.poll()
        self.vibes.poll(force=True)
        self._check_patch(force=True)
        self._poll_light_scenes()

    def stop(self) -> None:
        for t in list(self._tasks):
            t.cancel()
        self._tasks.clear()

    def snapshot(self) -> dict:
        return self._snap

    # ================================================================================================================
    # the tick (show-brain, 10 Hz)
    # ================================================================================================================
    def tick(self, now_s: float) -> None:
        t0 = time.perf_counter()
        self._now_s = now_s
        dt = 0.0 if self._t_prev is None else min(1.0, max(0.0, now_s - self._t_prev))
        self._t_prev = now_s
        if now_s >= self._reload_next:
            self._reload_next = now_s + contract.RELOAD_S
            self.art_tags.poll(now_s)
            self.palettes.poll()
            self.vibes.poll()
            self._check_patch()
            self._check_response()
            self._poll_light_scenes()
            self._poll_space()
            self._poll_interplays()
            try:
                self.pic_facts.poll()
                self.moves.poll()
            except Exception:                             # a broken facts or moves file never fails the tick
                log.debug("picture / moves: poll failed", exc_info=True)
        self._check_rig()
        self._groove_seed(now_s)                          # a new song: its own remembered groove, before any pick
        self._fetches(now_s)

        vs, known = self._effective()
        self.vs, self.known = vs, known
        nf = self.cfg["no_feel"]["palettes"]
        self.pal_on = known or bool(nf)                   # colours resolve: a feel, or no_feel's palettes
        self.vp = vs if known else {**vs, "palettes": list(nf)}
        name = self.target["vibe"] if (known and self.target) else None
        if name != self._vibe_name:
            self._enter(name, now_s)
        if not known:
            self._vs_pub = None
        elif self._vs_pub is None or self._vs_pub != vs:
            self._vs_pub = vs
        steps_max = self._steps_max(vs)
        if abs(self.steps) > steps_max:
            self.steps = max(-steps_max, min(steps_max, self.steps))

        room = _call(self.ctx.room)
        if self._restore_check and isinstance(room, dict) and isinstance(room.get("current"), str):
            self._restore_check = False
            if room["current"] != self.mode:
                self.on_mode_change(self.mode, room["current"])
        if self.keep_until is not None and now_s >= self.keep_until:
            self.keep_until = None
            self._log_event("nudge", {"nudge": "keep", "expired": True})
            self._notify()
            self._dirty()

        grid = self._grid(now_s)
        self._read_context(now_s, vs, grid)
        self._music(now_s, dt, vs, grid)
        cutting = self._cutting(room)
        self._music_events(now_s, vs, grid)
        self._treat_tick(now_s, room)                     # README S5.33: the song's treatment
        self._armed_tick(now_s, vs, grid)
        self._changes(now_s, vs, grid, cutting)
        self._phase_tick(now_s, vs, grid)
        self._lights_tick(now_s, grid, room)              # docs/LIGHTS.md: groups, programs, effects, the flow
        self._ensemble_tick(now_s, vs, grid, room)        # docs/ENSEMBLE.md: players, forms, gestures
        self._compose_plan(now_s, dt, room)
        self._compose(now_s, vs, known, grid, room)
        self._outputs(now_s, vs, known, grid)
        self._screens_palette(now_s, room)
        self._tick_ms.append((time.perf_counter() - t0) * 1000.0)
        self._build_snapshot(now_s)

    # -- inputs -------------------------------------------------------------------------------------------------------
    def _grid(self, now_s: float) -> Grid:
        body = _call(self.ctx.clock)
        if isinstance(body, dict):
            t = _num(body.get("t_ms"))
            if t is not None and now_s - t / 1000.0 > CLOCK_STALE_S:
                body = None
        else:
            body = None
        return Grid(body, now_s)

    def _cutting(self, room: Any) -> bool:
        if not isinstance(room, dict):
            return False
        return any(isinstance(s, dict) and s.get("cutting") for s in (room.get("screens") or {}).values())

    def _situation(self, sid: str) -> Optional[bool]:
        r = _call(self.ctx.situations)
        if not isinstance(r, dict):
            return None
        v = (r.get(sid) or {}).get("value") if isinstance(r.get(sid), dict) else None
        return v if isinstance(v, bool) else None

    def _music(self, now_s: float, dt: float, vs: dict, grid: Grid) -> None:
        """L1 + L2: smoothed inputs, liveness, the composited energy and the other direction numbers."""
        f = _call(self.ctx.features)
        ft = _num(f.get("t_ms")) if isinstance(f, dict) else None
        fresh = ft is not None and now_s - ft / 1000.0 <= STALE_S
        self._feat_now = f if fresh else None              # the composer's gate and lufs_s (README S5.18)
        if fresh:
            self._stale_since = None
            if self._cold:
                self.lv, self._cold = 1.0, False
            else:
                self.lv = min(1.0, self.lv + dt / RECOVER_S)
            e = _c01(_num(f.get("energy"), 0.0))
            self._e = _ema(self._e, e, dt, TAU_E_S)
            self._e_hist.append((now_s, self._e))
            self._onset = _ema(self._onset, _c01(_num(f.get("onset"), 0.0)), dt, TAU_ONSET_S)
            self._nov_fast = _ema(self._nov_fast, e, dt, TAU_NOVELTY_FAST_S)
            self._nov_slow = _ema(self._nov_slow, e, dt, TAU_NOVELTY_SLOW_S)
            gate = _c01(_num(f.get("gate"), 0.0))
            drive = _c01(_num(f.get("drive"), 0.0))
        else:
            if self._stale_since is None:
                self._stale_since = now_s
            if now_s - self._stale_since >= HOLD_S:
                self.lv = max(0.0, self.lv - dt / FADE_S)
                if self.lv <= 0.0:
                    self._cold = True
            gate, drive = 0.0, 0.0
        # a karaoke song playing IS live music, however little of it the room mic hears (26 Nov: on the laptop the
        # mic barely hears the screen's speakers, so the director read the room as quiet, relaxed and held every
        # song at the feel's centre energy, 0.5; the song's own character and loudness then never reached the looks)
        karaoke_on = self._karaoke_np() is not None
        if karaoke_on:
            self.lv = min(1.0, self.lv + dt / RECOVER_S) if not self._cold else 1.0
            self._cold = False
        # silence -> a new song when the sound comes back
        if not fresh or gate < SILENT_GATE:
            if self._silent_since is None:
                self._silent_since = now_s
        else:
            if self._silent_since is not None and now_s - self._silent_since >= float(self.cfg["new_song_after_s"]) \
                    and self._mc is None:                # with structure, its track_change says it (README S4.8)
                self._song_change = True
            self._silent_since = None
        h = _call(self.ctx.harmony)
        ht = _num(h.get("t_ms")) if isinstance(h, dict) else None
        h_fresh = ht is not None and now_s - ht / 1000.0 <= HARMONY_STALE_S
        h_conf = _c01(_num(h.get("conf"), 0.0)) if h_fresh else 0.0
        if h_fresh:
            self._tension = _ema(self._tension, _c01(_num(h.get("tension"), 0.0)), dt, TAU_TENSION_S)
            self._chord = _ema(self._chord, _c01(_num(h.get("chord_change"), 0.0)), dt, TAU_CHORD_S)
            self._register = _ema(self._register, _c01(_num(h.get("register"), 0.5)), dt, TAU_TENSION_S)
        p = _call(self.ctx.piano)
        playing = (isinstance(p, dict) and _num(p.get("last_note_age_s")) is not None
                   and p["last_note_age_s"] <= 4.0)
        self._practice_tick(p)
        energy_in = self._e if self._e is not None else 0.5
        onsets_in = _c01(0.6 * drive + 0.4 * (self._onset or 0.0)) if fresh else None
        inputs: dict[str, tuple[float, float]] = {}       # follow input -> (value, conf)
        for name in vs["follow"]:
            if name == "energy" and self._e is not None:
                inputs[name] = (energy_in, gate if fresh else 0.5)
            elif name == "onsets" and onsets_in is not None:
                inputs[name] = (onsets_in, gate)
            elif name == "dynamics":
                if playing:
                    inputs[name] = (_c01(_num(p.get("velocity"), 0.5)), 1.0)
                elif self._e is not None:
                    inputs[name] = (energy_in, gate if fresh else 0.5)
            elif name == "register" and h_fresh and self._register is not None:
                inputs[name] = (self._register, h_conf)
            elif name == "harmony" and h_fresh and self._tension is not None:
                inputs[name] = (_c01(0.7 * self._tension + 0.3 * (self._chord or 0.0)), h_conf)
        if inputs:
            music = sum(v for v, _ in inputs.values()) / len(inputs)
            conf = sum(c for _, c in inputs.values()) / len(inputs)
        else:
            music, conf = 0.5, 0.0
        # a karaoke song's own measured energy where the lamps will show it (the file is known ahead: no mic lag, no
        # 2 s smoothing, and the room mic's chatter and singers don't move it). The mic's onsets keep a share, so a
        # crowd going for it still lifts the room; harmony's dissonance doesn't brighten a song we have measured.
        ke = self._karaoke_energy(KARAOKE_LAMP_AHEAD_S) if karaoke_on else None
        if ke is not None:
            other = [v for k, (v, _) in inputs.items() if k in ("onsets", "dynamics")]
            music = KARAOKE_FILE_W * ke + (1.0 - KARAOKE_FILE_W) * (sum(other) / len(other) if other else ke)
            conf = 1.0
        # relax (§8.5): quiet or talking, unless the vibe says otherwise; and no audio at all (liveness run down after
        # the hold and the fade, nobody playing): drift to the base look and stop changing, whatever the vibe says
        no_audio = not fresh and self.lv <= 0.0 and not playing
        # a known song plays (karaoke_on): never "quiet" (the file says it plays, whatever the mic hears); a Sonos
        # song talked over relaxes as the feel says; a karaoke song never does (the voices are singing)
        if self._resting():                               # no song chosen: what the mic hears is background music
            relax_want = 1.0
        elif karaoke_on:
            relax_want = 1.0 if (not self._singing() and vs["relax_on_talk"] and self._situation("talking")) else 0.0
        else:
            relax_want = 1.0 if (no_audio or (vs["relax_on_talk"] and (self._situation("quiet")
                                                                       or self._situation("talking")))) else 0.0
        self._relax = _ema(self._relax, relax_want, dt, RELAX_TAU_S)
        was = self._relaxed
        self._relaxed = self._relax > 0.5
        if self._relaxed and not was:
            self._relax_done = False
        # L2: the listener's trajectory, slewed; and its style of approach (README S5.22)
        b = _call(self.ctx.beliefs)
        self._guide = self._llm_guide(b)
        self._art_llm = self._llm_art(b)
        bias_want = 0.0
        if isinstance(b, dict) and b.get("state") in ("fresh", "holding"):
            tr = b.get("trajectory") if isinstance(b.get("trajectory"), dict) else {}
            if (_num(tr.get("conf"), 0.0) or 0.0) >= LLM_CONF:
                bias_want = (_num(self.cfg["listener_bias"].get(tr.get("state")), 0.0) or 0.0) \
                    * _c01(_num(tr.get("conf"), 0.0))
        step = LLM_SLEW_PER_S * dt
        self._llm_bias += max(-step, min(step, bias_want - self._llm_bias))
        lo, hi = vs["energy"]
        centre = vs["energy_centre"]
        live = self.lv * (1.0 - self._relax)
        tb = _num((self.treat.plan or {}).get("bias"), 0.0) or 0.0    # taste: Calmer / Wilder before (S5.33)
        e_out = centre + vs["follow_amount"] * conf * live * (music - 0.5) + (self._llm_bias + tb) * live \
            + self.steps * self._step_size(vs)
        e_out = min(hi, max(lo, e_out))
        # the band words' energy: the music as heard (full follow round the middle), within the feel's range; the
        # feel's centre while nothing is live (2b's audit, 17 Oct: with e_out, no feel never reached the peak band and
        # Party read mellow jazz as euphoric)
        heard_e = self._band_heard(music, conf, now_s)
        heard = centre + live * (heard_e - centre) + (self._llm_bias + tb) * live + self.steps * self._step_size(vs)
        band_e = min(hi, max(lo, heard))
        u = (e_out - lo) / (hi - lo) if hi > lo else 0.5
        bpm = grid.bpm
        if self.cfg["compose"]["mode"] == comp.DRIVE and grid.has_grid:
            bpm = comp.fold_bpm(bpm, *self._fold)          # README S5.18: 75's one fold, so half-time isn't slow
        tempo = _c01((bpm - 60.0) / 90.0) if grid.has_grid and grid.gate in ("beat", "dmx") else None
        pace_in = 0.7 * e_out + 0.3 * tempo if tempo is not None else e_out
        onsets_now = onsets_in if onsets_in is not None and live > 0 else e_out
        arousal = _c01(0.6 * e_out + 0.4 * onsets_now)
        self.music = {"fresh": fresh, "gate": round(gate, 3), "energy_in": round(energy_in, 3), "music": round(music, 3),
                      "conf": round(conf, 3), "inputs": {k: round(v, 3) for k, (v, _) in inputs.items()},
                      "liveness": round(self.lv, 3), "relax": round(self._relax, 3), "llm_bias": round(self._llm_bias, 3),
                      "energy": e_out, "band_energy": band_e, "band_base": self._band_base, "u": u, "pace": 0.1 + 0.8 * pace_in, "arousal": arousal,
                      "onsets": onsets_now, "drive": drive, "tension": self._tension or 0.0,
                      "novelty": abs((self._nov_fast or 0.0) - (self._nov_slow or 0.0)) if fresh else 0.0,
                      "playing": playing, "no_audio": no_audio, "pv": p if isinstance(p, dict) else None, "beliefs": b
                      if isinstance(b, dict) else None, "bpm": grid.bpm, "clock_gate": grid.gate}

    # -- the vibe entered / left ----------------------------------------------------------------------------------------
    def _enter(self, name: Optional[str], now_s: float) -> None:
        old = self._vibe_name
        self._vibe_name = name
        if name is None:
            if self.cfg["no_feel"]["palettes"]:
                self._entry_fade = True                   # no feel: cross over to no_feel's colours from what shows
            else:
                self._pal = None                          # neutral: artnet_out keeps its fixed colour
            self.pending = None
            self.next_pending = False
            self._stage4_reset()
            if self._look_out is not None:
                _call(self.ctx.set_look_out, reset=True)
                self._look_out = None
                self._plan_sent = None                    # reset cleared artnet_out's plan too: drive sends it again
            if self._gate_ref is not None and self._gate_ref != GATE_REF_DEFAULT_LUFS:
                _call(self.ctx.set_gate_ref, GATE_REF_DEFAULT_LUFS)
            self._gate_ref = None
            self._log_event("vibe", {"from": old, "to": None})
            return
        self.entered_s = now_s
        self._phrase_passed = False
        self.look_n += 1
        self.looks += 1
        self.look_started_s = now_s
        self.look_bar = None
        self.variation = 0
        self._var_mark_bar, self._var_mark_s = None, now_s
        self.pal_idx = 0
        self._pause_used = False
        self.pending = None
        self.next_pending = False
        self.palette_name = None
        self._look_transition = None
        self._entry_fade = True
        self._art_next = 0.0                               # the first look may come from the art: fetch now
        self._stage4_reset()
        self._log_event("vibe", {"from": old, "to": name})
        self._pick_light_scene("feel", now_s)              # a new feel is a new look: the lamps' scene too (S5.24)
        self._treat_due = (now_s + TREAT_MODE_WAIT_S, "a new feel")   # README S5.33

    # -- when looks change (§8.5) ----------------------------------------------------------------------------------------
    def _min_bars(self, vs: dict) -> float:
        return 32.0 / (4.0 ** _c01(vs["change_rate"]))

    def _changes(self, now_s: float, vs: dict, grid: Grid, cutting: bool) -> None:
        if self._vibe_name is None:
            # no feel: nothing changes looks on a cadence, but a change already announced (a person's Next look, a
            # song change) lands with no_feel's palettes, or is dropped when no colours resolve. Left pending, it
            # never landed and _held() read true for ever (every track event held, room.direction.hold stuck)
            pd = self.pending
            if pd is not None and now_s >= pd["at_s"] - 1e-6 and not cutting:
                if self.pal_on:
                    self._land(pd, now_s, self.vp, grid)
                else:
                    self.pending, self.next_pending = None, False
            return
        if not self._phrase_passed and self.entered_s is not None and grid.phrase_s and grid.gate in ("beat", "dmx") \
                and now_s - self.entered_s >= grid.phrase_s:     # §8.6: locked (DMX's from middle confidence, §5.4)
            self._phrase_passed = True
        if grid.ok and self.look_bar is None:
            self.look_bar = grid.bar_at(now_s)
        # a karaoke pause: a section's look announced before it was paused doesn't land in the pause (structure
        # announces it again on resume)
        if self.pending is not None and self.pending.get("structure") and self.pending["by"] == "director" and \
                self.pending.get("reason") not in ("track",) and self._karaoke_paused():
            self._log_event("look_skipped", {"why": "the song is paused", "reason": self.pending["reason"]})
            self.pending = None
            return
        # land a change that is due
        if self.pending is not None and now_s >= self.pending["at_s"] - 1e-6:
            pd = self.pending
            if cutting and pd["by"] == "director":
                self.pending = None                        # §8.6: no look changes around a screen cut
                self._log_event("look_skipped", {"why": "screen cut", "reason": pd["reason"]})
            elif not cutting:
                self._land(pd, now_s, vs, grid)
            return
        if self.pending is not None:
            return
        keep = self.keep_until is not None
        if self._relaxed:
            if not self._relax_done:
                self._relax_done = True
                base = self._base_palette(vs)
                if base is not None and base != self.palette_name and not keep and not cutting:
                    self._announce(now_s, "relax", "director", grid, at_s=now_s + LOOK_MIN_LEAD_S,
                                   transition=dict(SLOW_TRANSITION), palette=base)
            return
        if cutting:
            return
        mode = vs["change_looks"]
        p = self.music.get("pv")
        if mode == "between_pieces" and not (isinstance(p, dict) and _num(p.get("last_note_age_s")) is not None):
            mode = "time"                                  # no notes yet: there are no pieces to wait for
        if mode == "phrase" and not grid.ok:
            mode = "time"                                  # the clock is unsure: by time (§8.5)
        age = now_s - (self.look_started_s or now_s)
        dmin, dmax = vs["dwell_s"]
        if mode == "phrase":
            t_line, bar = grid.next_line(now_s + LOOK_MIN_LEAD_S, grid.pb)
            ahead = t_line - now_s
            if ahead > min(ANNOUNCE_HORIZON_S, grid.bar_s or ANNOUNCE_HORIZON_S):
                return
            bars_since = bar - (self.look_bar if self.look_bar is not None else bar)
            if keep:
                if self._var_mark_bar is None:
                    self._var_mark_bar = self.look_bar if self.look_bar is not None else bar
                if bar - self._var_mark_bar >= float(self.cfg["variation_bars"]):
                    self._var_mark_bar = bar
                    self._variation(now_s, "64 bars kept")
                return
            if bars_since >= self._min_bars(vs) - 1e-9:
                self._announce(now_s, "phrase", "director", grid, at_s=t_line, bar=bar)
            return
        if mode == "between_pieces":
            last = _num(p.get("last_note_age_s"))
            bp = self.cfg["between_pieces"]
            # practice: a stop is a rest inside the piece until it outlasts practice's longer rest (structure's)
            pause_s = piano_rest(bp["pause_s"], self.practice, self._practice_rest_s)
            in_pause = (last is not None and last >= pause_s and int(_num(p.get("keys_down"), 0) or 0) == 0
                        and (_num(p.get("damper"), 0.0) or 0.0) < bp["damper_up"])
            if not in_pause:
                self._pause_used = False
                return
            if self._pause_used or age < dmin:
                return
            self._pause_used = True
            if keep:
                self._variation(now_s, "between pieces, kept")
                return
            self._announce(now_s, "between_pieces", "director", grid, at_s=now_s + LOOK_MIN_LEAD_S,
                           transition=self._transition(vs))
            return
        # time
        if keep:
            if now_s - (self._var_mark_s or now_s) >= dmax:
                self._var_mark_s = now_s
                self._variation(now_s, "dwell, kept")
            return
        novel = self.music.get("novelty", 0.0) >= float(self.cfg["novelty"]) and self.lv >= 0.5
        if age >= dmax or (age >= dmin and novel):
            self._announce(now_s, "dwell" if age >= dmax else "novelty", "director", grid,
                           at_s=now_s + LOOK_MIN_LEAD_S,
                           transition={"style": "crossfade", "beats": None, "seconds": TIME_FADE_S})

    def _announce(self, now_s: float, reason: str, by: str, grid: Grid, *, at_s: float,
                  bar: Optional[int] = None, transition: Optional[dict] = None, advance: bool = False,
                  palette: Optional[str] = None, recall: Optional[dict] = None,
                  section: Optional[dict] = None) -> None:
        """Announce a look change at ``at_s`` (room.event look_change) and hold it as ``pending``. ``recall``: a
        remembered look (palette, variation) to bring back; ``section``: the structure event that caused it (its
        reason is then one of STRUCTURE_REASONS). Whatever the cause, the landing steps GOBO."""
        self.pending = {"at_s": at_s, "reason": reason, "by": by, "advance": advance, "transition": transition,
                        "palette": palette, "bar": bar, "recall": dict(recall) if recall else None,
                        "section": dict(section) if section else None,
                        "structure": reason in STRUCTURE_REASONS and section is not None}
        if self.pending["structure"] and reason in ("drop", "track"):
            b = _num((section or {}).get("boundary_ms")) or _num((section or {}).get("at_ms"))
            self._cut_mark = ((b / 1000.0) if b is not None else at_s, reason)
        look_id = f"L{self.look_n + 1}"                   # re-announcing a pending change keeps its id (04, 17 Oct)
        ev: contract.EventData = {"kind": "look_change", "id": f"look_change:{look_id}",
                                  "at_ms": round(at_s * 1000.0, 1), "t_ms": round(now_s * 1000.0, 1),
                                  "seq": self._next_ev(), "look_id": look_id, "detail": reason,
                                  # the one cue every layer changes on: by whom, via what, and where its line falls
                                  # in a layer's transition (1: the new scene is fully there on the line)
                                  "by": by, "transition": dict(transition or self._transition(self.vs)),
                                  "land": float(self.cfg["land"]["human" if by == "human" else "default"])}
        if section and section.get("section_kind"):
            ev["section_kind"] = section["section_kind"]
        mv = self._move_for(look_id, reason, by, now_s, at_s)     # the change, composed across the layers (moves.py)
        if mv is not None:
            ev["move"] = mv["name"]
            scr = mv["move"]["screen"]
            if scr:
                ev["transition"] = {**ev["transition"], "via": list(scr["via"])}
            if mv["move"]["land"] is not None and by != "human":
                ev["land"] = mv["move"]["land"]
        self._move_apply = mv
        self._lineup_apply = self._lineup_for(look_id, reason, by, now_s)
        if grid.has_grid:
            ev["beat"] = round(grid.beat_at(at_s), 3)
            ev["bar"] = grid.bar_at(at_s + 1e-6)
            ev["phrase"] = math.floor(ev["bar"] / grid.pb)
        if self._lineup_apply is not None:
            ev["lineup"] = self._lineup_apply
        self._announce_programs(ev, now_s, reason, by, at_s, transition, section)   # docs/LIGHTS.md §7.3
        self._move_apply = None
        self._lineup_apply = None
        self._ensemble_announce(ev, now_s, reason, by, at_s, grid)                  # docs/ENSEMBLE.md §5.2
        self._publish(contract.ROOM_EVENT, ev)
        self.events += 1

    def _next_ev(self) -> int:
        self._ev_seq += 1
        return self._ev_seq

    def _variation(self, now_s: float, why: str) -> None:
        self.variation += 1
        self._log_event("variation", {"why": why, "variation": self.variation})

    def _land(self, pd: dict, now_s: float, vs: dict, grid: Grid) -> None:
        if self._lineup_next is not None and self._lineup_next[0][0] == f"L{self.look_n + 1}":
            self._lineup = self._lineup_next[1] or self._lineup     # the change's line-up plays from here
        self.pending = None
        self.next_pending = False
        self.look_n += 1
        self.looks += 1
        self.look_started_s = now_s
        self.look_bar = grid.bar_at(now_s + 1e-6) if grid.ok else None
        self._var_mark_bar, self._var_mark_s = self.look_bar, now_s
        rec = pd.get("recall")
        bf = self._brief()
        bpal = self._brief_palette(bf, vs) if bf is not None else None
        if bpal is not None and pd["by"] == "director" and self.palette_pick == contract.PALETTE_AUTO:
            pd["palette"] = bpal                          # the song's one palette is its brief's
        if not pd.get("palette") and rec is None and self._treat_pal and pd["by"] == "director" \
                and self.palette_pick == contract.PALETTE_AUTO and self._treat_pal in self._candidates(vs):
            pd["palette"] = self._treat_pal              # a later plan's palette (README S5.33)
        self._treat_pal = None if pd.get("palette") else self._treat_pal
        if pd.get("palette"):
            self.palette_name = pd["palette"]
        elif rec is not None and rec.get("palette") in self._candidates(vs):
            self.palette_name = rec["palette"]           # a returning section gets its look back (§8.5)
        elif pd["advance"] or self._song_change:
            self._advance_palette(vs)
        self._song_change = False
        if self._song_first_look:                        # the song's first look: it keeps this palette (design)
            self._song_first_look, self._song_pal_locked = False, True
        if rec is not None:
            self.variation = int(_num(rec.get("variation"), self.variation) or 0)
        elif not pd.get("palette") and not pd["advance"]:
            self.variation += 1                          # the director's own change: a new allocation of roles
        tr = pd.get("transition") or self._transition(vs)
        self._look_transition = tr
        if not ending_holds(self._mom_hold is not None, pd["by"], pd["reason"]):
            self._dip_back(now_s, "the new look landed")  # a new look ends a song's outgoing half (S5.17): back in
        # GOBO +1, the screens' scene change: while a vibe plays the director owns it (structure steps it only while
        # we are neutral), so it comes with every look that actually lands, and with nothing the vibe holds back
        _call(self.ctx.section_change)
        self.gobo_steps += 1
        self._fade_s = self._transition_s(tr, grid)
        self._force_look = True
        self._express_set(0.0, now_s, 0.0)              # a new look starts without the last section's expression
        detail = {"look_id": f"L{self.look_n}", "reason": pd["reason"], "by": pd["by"], "palette": self.palette_name,
                  "transition": tr, "gobo": True}
        if pd.get("section"):
            detail["section"] = pd["section"]
            detail["recalled"] = rec is not None
            detail["context"] = self._ctx_brief()
            self.sec_stats["looks"] += 1
            self.sec_stats["recalled"] += 1 if rec is not None else 0
        self._log_event("look_change", detail)
        self._look_why = {"why": LOOK_REASON_WORDS.get(pd["reason"], str(pd["reason"]).replace("_", " ")),
                          "t": now_s}
        self._land_programs(pd, now_s)                    # README S5.24; docs/LIGHTS.md §7.3: picked when announced

    def _transition(self, vs: dict) -> dict:
        style = self._words(vs)["transition_style"]
        return dict(self.cfg["transitions"].get(style or "", NEUTRAL_TRANSITION))

    @staticmethod
    def _transition_s(tr: dict, grid: Grid) -> float:
        if tr.get("style") == "cut":
            return float(tr.get("seconds") or 0.05)
        if tr.get("beats") and grid.ok and grid.beat_s:
            return float(tr["beats"]) * grid.beat_s
        return float(tr.get("seconds") or TIME_FADE_S)

    # -- Stage 4: sections, builds, drops and peak tokens (§8.5; README S4.8) ---------------------------------------
    def _stage4_reset(self) -> None:
        """A vibe entered or left: the section memory, the expression, a reserved token, a build's steps, the
        screens' palette record all start again (spent tokens stay spent: the budget is per hour, not per vibe)."""
        if self._armed is not None and self.pending is not None and self.pending.get("reason") == "drop":
            self.pending = None
        self._armed = None
        self._hit = None
        self._hit_want = None
        self._build = None
        self._drop_inside_s = None
        self._sec_mem.clear()
        self._sec_kind, self._sec_kinds = None, (None, None)
        self._sec_level, self._sec_letter = None, None
        self._light_mem.clear()
        self._x = (0.0, 0.0, 0.0, 0.0)
        self._cut_mark = None
        self._song_dip = self._dip_in = self._mom_hold = None
        self._scr["sent"].clear()
        self._scr["retry"].clear()

    def _read_context(self, now_s: float, vs: dict, grid: Grid) -> None:
        """structure's music.context: fresh (or None), its phase, a new track id, and the section memory's fill."""
        mc = _call(getattr(self.ctx, "music_context", None))
        t = _num(mc.get("t_ms")) if isinstance(mc, dict) else None
        if t is None or now_s - t / 1000.0 > CONTEXT_STALE_S:
            self._mc = None
            return
        self._mc = mc
        sec = mc.get("section") if isinstance(mc.get("section"), dict) else {}
        ph = sec.get("phase")
        self._phase_ctx = ph if ph in contract.SECTION_PHASES else contract.SECTION_PHASES[0]
        if self._phase_ctx == "build":
            self._build_last_s = now_s
        tr = mc.get("track") if isinstance(mc.get("track"), dict) else {}
        tid = tr.get("id")
        if isinstance(tid, int) and not isinstance(tid, bool):
            if self._track_id is None:
                self._track_id = tid
            elif tid != self._track_id:                   # handled after this tick's events (theirs is exact)
                age = _num(tr.get("age_s"))
                self._ctx_track = (tid, tr.get("via"), now_s - age if age is not None else now_s)
        # memory: a section, once structure has named it, keeps the look that landed in it (first time through)
        letter, started = sec.get("letter"), _num(sec.get("started_ms"))
        if (self._vibe_name is not None and isinstance(letter, str) and letter and letter not in self._sec_mem
                and started is not None and self.look_started_s is not None
                and self.look_started_s >= started / 1000.0 - 0.5):
            self._sec_mem[letter] = {"palette": self.palette_name, "variation": self.variation,
                                     "look_id": f"L{self.look_n}"}
            self._log_event("section_memory", {"letter": letter, **self._sec_mem[letter],
                                               "context": self._ctx_brief()})

    def _ctx_brief(self) -> Optional[dict]:
        mc = self._mc
        if mc is None:
            return None
        sec = mc.get("section") if isinstance(mc.get("section"), dict) else {}
        tr = mc.get("track") if isinstance(mc.get("track"), dict) else {}
        g = mc.get("genre") if isinstance(mc.get("genre"), dict) else {}
        return {"section": sec.get("id"), "letter": sec.get("letter"), "phase": sec.get("phase"),
                "build_progress": sec.get("build_progress"), "bars": sec.get("bars_in_section"),
                "track": tr.get("id"), "genre": g.get("word"), "source": mc.get("source")}

    def _phase_eff(self, now_s: float) -> str:
        """The music's phase now: an event's (until music.context, at 1 Hz, has caught up), else the context's."""
        h = self._phase_hint
        if h is not None and now_s - h[1] < float(self.cfg["sections"]["phase_hint_s"]):
            return h[0]
        return self._phase_ctx if self._mc is not None else contract.SECTION_PHASES[0]

    def _grammar(self, vs: dict, grid: Grid) -> bool:
        """The build -> drop grammar plays only with a vibe, beat_lock and the clock's gate at beat (README S4.8)."""
        return self._vibe_name is not None and bool(vs["beat_lock"]) and grid.has_grid and grid.gate == "beat"

    def _music_events(self, now_s: float, vs: dict, grid: Grid) -> None:
        while self._mev:
            ev = self._mev.popleft()
            try:
                self._on_event(ev, now_s, vs, grid)
            except Exception:                                # a bad event never fails the tick
                log.debug("music event %r failed", ev.get("kind"), exc_info=True)
        ct, self._ctx_track = self._ctx_track, None
        if ct is not None and ct[0] != self._track_id:      # a new track id with no event for it (a missed one)
            self._on_track(ct[0], ct[1], now_s, vs, grid, at_s=ct[2])

    def _on_event(self, ev: dict, now_s: float, vs: dict, grid: Grid) -> None:
        kind = ev.get("kind")
        at_ms = _num(ev.get("at_ms"))
        if at_ms is None:
            return
        self.sec_stats["events"][kind] = self.sec_stats["events"].get(kind, 0) + 1
        if kind in REST_IGNORES and self._resting():
            self.sec_stats["events"]["rest_ignored"] = self.sec_stats["events"].get("rest_ignored", 0) + 1
            return                                        # the background music's sections, builds, drops: not a show
        self._light_event(kind, ev, at_ms / 1000.0, now_s, grid)   # docs/LIGHTS.md: the flow's events, light effects
        self._ensemble_event(kind, ev, at_ms / 1000.0, now_s, grid)   # docs/ENSEMBLE.md: hits, swells, breakdowns
        if kind == "track_end_armed":                     # the composer's fade cue (README S5.18); a call-off ends it
            self._end_armed = None if ("eta_s" in ev and ev["eta_s"] is None) else at_ms / 1000.0
        elif kind == "track_change":
            self._end_armed = None
            self._on_track(ev.get("track_id"), ev.get("via"), now_s, vs, grid, at_s=at_ms / 1000.0, ev=ev)
        elif kind == "track_end":
            self._on_track_end(ev, now_s, vs)
        elif kind == "section_change":
            self._on_section(ev, at_ms / 1000.0, now_s, vs, grid)
        elif kind == "build":
            self._phase_hint = ("build", now_s)
            self._build_last_s = now_s
            if self._build is None and grid.has_grid:
                self._build_begin(at_ms / 1000.0, grid)
        elif kind == "breakdown":
            self._phase_hint = ("breakdown", now_s)
        elif kind == "drop_armed":
            self._on_drop_armed(ev, at_ms / 1000.0, now_s, vs, grid)
        elif kind == "drop":
            self._phase_hint = ("drop", now_s)
            self._light_drop(ev, at_ms / 1000.0, now_s, grid)   # the light scene's drop hits (S5.24), token or not
            self._on_drop(ev, at_ms / 1000.0, now_s, vs, grid)

    def _section_info(self, ev: dict) -> dict:
        return {k: ev.get(k) for k in ("kind", "section_id", "letter", "repeat_of", "predicted", "at_ms", "boundary_ms",
                                       "eta_beats", "track_id", "via", "prev_track_id", "section_kind", "final")
                if k in ev}

    def _on_track_end(self, ev: dict, now_s: float, vs: dict) -> None:
        """README S5.17: a track_end that fades through dark starts the outgoing half on the lamps (down to the
        vibe's floor over out_s, never off; the screens fade themselves); its "sound_back" brings them back over
        in_s. Nothing while a person holds the look, or without a vibe."""
        tr = ev.get("transition") if isinstance(ev.get("transition"), dict) else None
        if ev.get("detail") == "sound_back":
            self._release_dip(now_s, "the sound is back")
            return
        if not self.pal_on or ev.get("held") or self._held() or tr is None or tr.get("style") != "fade-dark":
            return
        early = self._heard_end_early(ev)
        if early is not None:                             # a quiet bar in a known song (the cues' own end, which
            self._log_event("song_end", {"ignored": "heard before the song's own ending", "via": ev.get("via"),
                                         "song_s": round(early[0], 1), "ending_s": round(early[1], 1)})
            return                                        # comes here without track_transition)
        out_s = _num(tr.get("out_s"), 2.0) or 2.0
        in_s = _num(tr.get("in_s"), 2.0) or 2.0
        dark_max = _num(tr.get("dark_max_s"), out_s + in_s) or (out_s + in_s)
        self._song_dip = {"t0": now_s, "out_s": max(0.05, out_s), "in_s": in_s, "until": now_s + max(out_s, dark_max),
                          "track_id": ev.get("track_id")}
        self.ends_stats["dips"] += 1
        self._log_event("song_end", {"event": self._section_info(ev), "dip": dict(self._song_dip),
                                     "context": self._ctx_brief()})

    def _release_dip(self, now_s: float, why: str) -> None:
        d = self._song_dip
        if d is None:
            return
        self._dip_back(now_s, why)
        self._fade_s = float(d["in_s"])                  # the lamps' colours come back over in_s too
        self.ends_stats["dip_released"] += 1
        self._log_event("song_end", {"released": why, "track_id": d["track_id"]})

    def _dip_back(self, now_s: float, why: str) -> None:
        """The junction's way back (owner, 27 Nov: "screens fade but lights don't typically. I thought we had
        consolidated the logic across both?"): the lights come back in over the transition's in_s from wherever the
        song's end took them, as the screens do. Ends the outgoing half and a karaoke ending's hold."""
        d, h = self._song_dip, self._mom_hold
        if d is None and h is None:
            return
        gap = self.cfg["track_transitions"]["gap"]
        in_s = float(d["in_s"]) if d is not None else float(gap["in_s"])
        floor = float(gap["lights_floor"]) if d is not None else float((h or {}).get("env", {}).get("floor") or 0.0)
        self._song_dip, self._mom_hold = None, None
        self._dip_in = {"t0": now_s, "in_s": max(0.05, in_s), "floor": floor}
        self._log_event("song_end", {"back_in": why, "in_s": round(in_s, 3), "from": floor})

    def _junction_envs(self, now_s: float) -> list[dict]:
        """The song junction as envelopes (phrasing.py), the one rule every light output reads: lamps and the rig
        alike, timed as the screens' transition is. Out to gap.lights_floor (a share of the look's level) over out_s;
        a karaoke song's ending held dark through the gap; back in over in_s once the next look lands, the sound
        comes back, or dark_max_s passes."""
        out: list[dict] = []
        sd = self._song_dip
        if sd is not None:
            out.append({"kind": phrasing.OUT, "at_ms": round((sd["t0"] + sd["out_s"]) * 1000.0, 1),
                        "fade_ms": round(sd["out_s"] * 1000.0, 1),
                        "floor": float(self.cfg["track_transitions"]["gap"]["lights_floor"]), "key": "junction"})
        h = self._mom_hold
        if h is not None:
            if now_s >= h["until"]:
                self._dip_back(now_s, "dark_max_s passed")
            else:
                out.append(h["env"])
        di = self._dip_in
        if di is not None:
            if now_s >= di["t0"] + di["in_s"]:
                self._dip_in = None
            else:
                out.append({"kind": "in", "at_ms": round(di["t0"] * 1000.0, 1),
                            "fade_ms": round(di["in_s"] * 1000.0, 1), "floor": di["floor"], "key": "junction-in"})
        return out

    # -- the song's treatment (treatment.py, README S5.33; owner, 29 Oct) -------------------------------------------
    def _song_words(self, room: Any) -> tuple[Optional[str], list[str]]:
        """What names the song now (the Music page's piece, else Sonos's title and artist while it plays), and the
        sources the plan goes on, in plain words: whatever the room offers, none of them assumed."""
        based: list[str] = []
        song = None
        np_ = _call(getattr(self.ctx, "now_playing", None))
        if isinstance(np_, dict) and np_.get("key") and np_.get("state") == "playing":
            song = str(np_.get("title") or np_["key"])[:80]
            src = str(np_.get("source") or "")
            based.append(f"{'Karaoke' if is_karaoke(np_) else 'Sonos' if src.startswith('sonos') else 'the Music page'}"
                         f": {song}")
        sp = self._situation("sonos_playing")
        if song is None and sp and isinstance(room, dict) and self._np_target:
            m = (room.get("members") or {}).get(self._np_target)
            b = m.get("believed") if isinstance(m, dict) else None
            t = b.get("title") if isinstance(b, dict) else None
            if isinstance(t, str) and t.strip():
                a = b.get("artist") if isinstance(b.get("artist"), str) and b.get("artist") else None
                song = t.strip()[:60] + (f" — {a[:40]}" if a else "")
                based.append(f"Sonos: {song}")
            else:
                based.append("Sonos (no title)")
        m = self.music or {}
        if m.get("playing"):
            based.append("the piano's MIDI")
        if m.get("fresh"):
            based.append("the room mic")
        b = m.get("beliefs")
        if isinstance(b, dict) and b.get("state") in ("fresh", "holding"):
            based.append("AI listening")
        mg = (self._mc or {}).get("genre") if isinstance((self._mc or {}).get("genre"), dict) else {}
        if mg.get("via") in ("ml", "ml+listener"):
            based.append("the local music model")
        return song, based

    def _evidence(self, now_s: float, room: Any = None, change: Optional[str] = None) -> dict:
        """treatment.py's Evidence: what the room offers now (the module docstring lists it)."""
        if room is None:
            room = _call(self.ctx.room)
        song, based = self._song_words(room)
        d = self.direction or {}
        vs = self.vs or {}
        m = self.music or {}
        b = m.get("beliefs")
        ai_on = isinstance(b, dict) and b.get("state") in ("fresh", "holding")
        pools: dict[str, list[str]] = {}
        for gid, g in self._groups.items():
            if g.get("follows") or not self._group_live(gid):
                continue
            try:
                pools[gid] = list(self.light_scenes.pool_for(g, self._light_tags, self._moment))
            except Exception:                             # noqa: BLE001 - a broken catalogue: no light options
                continue
        forms: list[str] = []
        if self.ensemble is not None:
            try:
                forms = sorted(self.ensemble.catalogue.entries)
            except Exception:                             # noqa: BLE001
                forms = []
        live, members = comp.enabled(room)
        apps = live + members + sorted(self._apps_on)
        known = self.known and self._vibe_name is not None
        ev = {"mode": self.mode, "mode_label": self.mode, "feel": self._vibe_name if known else None,
              "feel_label": (vs.get("label") or self._vibe_name) if known else None,
              "persona": vs.get("persona") if known else None,
              "direction": {k: d.get(k) for k in ("genre", "genres", "moods", "energy", "valence", "organic",
                                                    "density", "pace", "transition_style")},
              "palettes": self._candidates(getattr(self, "vp", vs)) if getattr(self, "pal_on", False) else [],
              "palette_now": self.palette_name, "palette_pick": self.palette_pick != contract.PALETTE_AUTO,
              "change": change, "light_pools": pools, "forms": forms, "appliances": apps, "song_words": song,
              "song_facts": self._song_facts(),
              "based_on": based, "ai_on": bool(ai_on),
              "character": b.get("character") if ai_on and isinstance(b.get("character"), str) else None,
              "piano_playing": bool(m.get("playing")),
              "notes_recent": (isinstance(m.get("pv"), dict) and _num(m["pv"].get("last_note_age_s")) is not None
                               and float(m["pv"]["last_note_age_s"]) <= treatmod.NOTES_RECENT_S),
              "bpm": round(float(m["bpm"])) if m.get("clock_gate") in ("beat", "dmx") and _num(m.get("bpm")) else None}
        self._ev_last = ev
        return ev

    def _plan_song(self, now_s: float, why: str, *, change: Optional[str] = None, room: Any = None,
                   key: Optional[str] = None) -> Optional[dict]:
        """A new song's treatment (the director's own, at once): applied now except its palette, which the caller
        hands to the look it lands (or keeps for the next one)."""
        if key is None:
            self._treat_n += 1
            key = f"{why}:{self._treat_n}"
        plan = self.treat.song(now_s, key, why, self._evidence(now_s, room, change))
        self._treat_rev = self.treat.rev
        self._treat_pal = None
        self._apply_plan(plan, now_s, landed=False)
        return plan

    def _plan_now(self, ev: dict, tr: dict) -> None:
        """A track change being built (structure calls track_transition before it publishes): the new song's plan
        now, and room.direction with its scene favour at once, so the renderer's pick for the song (it picks on the
        event) already has it (stream_service's note, 29 Oct). _on_track then takes this plan rather than making
        another."""
        tid = ev.get("track_id")
        if not isinstance(tid, int) or isinstance(tid, bool) or tid == self._track_id:
            return
        now_s = self._now()
        plan = self._plan_song(now_s, "a new song", change=tr.get("change"), key=f"track:{tid}")
        d = self.direction
        if plan is None or not isinstance(d, dict):
            return
        d = {**d, "scene_favour": plan.get("favour"), "scene_avoid": plan.get("avoid")}
        self._dir_seq += 1
        d["seq"] = self._dir_seq
        self.direction = d
        self._publish(contract.ROOM_DIRECTION, d)
        self._last_direction = d
        self._dir_pub_s = now_s

    def _apply_plan(self, plan: Optional[dict], now_s: float, *, landed: bool) -> None:
        """The parts of a plan that apply at once: the ensemble's preferred form (its next pick). The words, the
        renderer's favour and the light scenes' preference read the plan where they are made; the palette lands with
        a look (``landed``: a later plan's palette waits for the next one, or joins a look still pending)."""
        if self.ensemble is not None and hasattr(self.ensemble, "prefer"):
            self.ensemble.prefer = (plan or {}).get("form")
            self.ensemble.prefer_k = float(self.treat.cfg["form_prefer"])
        if not landed or plan is None or not plan.get("palette") or self.palette_pick != contract.PALETTE_AUTO:
            return
        if self._song_pal_locked and self.cfg["design"]["song_palette"] and self._karaoke_np() is not None:
            return                                        # one palette a song: its sections re-allocate the roles
        pd = self.pending
        if pd is not None and pd["by"] == "director" and not pd.get("palette") and not pd.get("recall"):
            pd["palette"] = plan["palette"]               # the song's look hasn't landed yet: it takes the plan's
        elif plan["palette"] != self.palette_name:
            self._treat_pal = plan["palette"]

    def _treat_tick(self, now_s: float, room: Any) -> None:
        """Once a second: a mode's plan once its feel has landed, the AI's call when due, and a plan that changed
        (the AI's answer, a long stretch) applied."""
        if now_s < self._treat_next_s:
            return
        self._treat_next_s = now_s + TREAT_TICK_S
        due = self._treat_due
        m = self.music or {}
        sounding = bool(m.get("fresh") and (m.get("gate") or 0.0) >= SILENT_GATE) or bool(m.get("playing"))
        if due is not None and now_s >= due[0]:
            self._treat_due = None
            if sounding:
                self._plan_song(now_s, due[1], room=room)
            return
        if self.treat.plan is None:
            if sounding and self.treat.cfg["enabled"]:
                self._plan_song(now_s, "the music started", room=room)   # no song change has come yet
            return
        ev = self._evidence(now_s, room)
        loop = self.ctx.loop
        spawn = (lambda coro: self._spawn(loop, coro, busy="treatment")) if loop is not None else None
        self.treat.tick(now_s, ev, spawn)
        if self.treat.rev != self._treat_rev:
            self._treat_rev = self.treat.rev
            p = self.treat.plan
            self._apply_plan(p, now_s, landed=True)

    def _why_words(self, kind: str, d: dict) -> Optional[str]:
        """A logged decision in the Room page's words (owner, 29 Oct: inspect whether it behaves sensibly), or None
        for the ones that would only be noise there."""
        if kind == "look_change":
            words = LOOK_REASON_WORDS.get(d.get("reason"), str(d.get("reason") or "").replace("_", " "))
            pal = d.get("palette")
            tr = (d.get("transition") or {}).get("style") if isinstance(d.get("transition"), dict) else None
            return "New look: " + " · ".join(x for x in (words, f"{self._pick_label(pal)} colours" if pal else None,
                                                          TRANSITION_WORDS.get(tr)) if x)
        if kind == "track":
            if d.get("held"):
                return "A new song: the look is held (someone is keeping it)"
            tr = d.get("transition") if isinstance(d.get("transition"), dict) else {}
            ch = {"big": "a big change", "small": "a small change"}.get(tr.get("change"))
            return "A new song (" + VIA_WORDS.get(d.get("via"), "heard") + ")" + (f": {ch}" if ch else "")
        if kind == "song_end":
            if "dip" in d:
                ev = d.get("event") if isinstance(d.get("event"), dict) else {}
                return f"The song is ending ({VIA_WORDS.get(ev.get('via'), 'heard')}): the lamps sink, the screens fade"
            if d.get("released"):
                return f"Lights back up: {d['released']}"
            return None
        if kind == "token":
            dec = d.get("decision")
            if dec == "spent":
                return "A drop after a build: a hard cut and a hit on the lamps"
            if dec == "reserved":
                return "A drop is coming: the lamps dip before it"
            if dec == "refused":
                return f"A drop, shown inside the look: {d.get('why')}"
            return None
        if kind == "section_kept":
            return f"A new section, shown inside the look: {d.get('why')}" if d.get("why") else None
        if kind == "light_program":
            for gid, g in (d.get("groups") or {}).items():
                if isinstance(g, dict) and g.get("scene"):
                    lab = self.light_scenes.label(g["scene"]) or g["scene"]
                    return f"Lights ({gid}): {lab}" + (f", {g['why']}" if g.get("why") else "")
            return None
        if kind == "nudge":
            n = d.get("nudge")
            if n == "keep":
                return "You held the look" if d.get("keep_in_s") else "You stopped holding the look"
            if n == "steps":
                return f"You made it {'wilder' if d.get('dir') == contract.STEP_DIRS[1] else 'calmer'}"
            if n == "palette":
                return f"You picked {self._pick_label(d.get('palette'))} colours"
            return "You pressed Next look" if n == "next" else None
        if kind == "mode":
            return f"Mode: {d.get('to')}"
        if kind == "vibe":
            if not d.get("to"):
                return "No feel: the director picks the colours only"
            vs = self.vs or {}
            return (f"Feel: {vs.get('label') or d['to']}; looks change "
                    f"{CHANGE_LOOKS_WORDS.get(vs.get('change_looks'), 'as the feel says')}")
        if kind == "treatment":
            pl = d.get("plan") if isinstance(d.get("plan"), dict) else {}
            who = "The AI" if pl.get("by") == treatmod.BY_AI else "The director"
            return f"{who} planned {pl.get('song_words') or 'this song'}: {pl.get('why')}"
        if kind == "treatment_ai" and not d.get("ok"):
            return f"The AI's plan didn't come ({d.get('error') or 'no answer'}): the director's stays"
        if kind == "taste":
            return f"Noted for next time: {d.get('words')}"
        if kind == "practice":
            if d.get("on"):
                held = d.get("dwell_min_s")
                return ("Sounds like practice (stops and repeats): one piece, so no fades to dark at the stops"
                        + (f", and the screens change no more than every {_dur_words(held)}" if held else ""))
            return ("Sounds like playing straight through again: a long pause ends the piece"
                    + (", and the screens change as the feel says" if d.get("dwell_min_s") else ""))
        return None

    def _practice_tick(self, p: Any) -> None:
        """PianoView.practice (0..1, practice.py; 0 without a piano), for between_pieces and the screens' dwell min
        (stepped, _practice_q). The reasoning says it once when it comes on (>= PRACTICE_ON) and once when it goes off
        (<= PRACTICE_OFF), with the dwell min the screens get from it then (None: no feel changes the looks)."""
        pr = round(practice_of(p) if isinstance(p, dict) and p.get("stream") else 0.0, 3)
        self.practice = pr
        if abs(pr - self._practice_q) >= PRACTICE_HYST * PRACTICE_STEP - 1e-9:
            self._practice_q = round(pr / PRACTICE_STEP) * PRACTICE_STEP
        flip = (True if not self._practice_on and pr >= PRACTICE_ON else
                False if self._practice_on and pr <= PRACTICE_OFF else None)
        if flip is None:
            return
        self._practice_on = flip
        vs = self.vs if self.known and self._vibe_name is not None else None
        dmin = self._screens_dwell(vs, 1.0 if flip else 0.0)[0] if vs else None
        self._log_event("practice", {"on": flip, "practice": round(pr, 2), "dwell_min_s": dmin})

    @staticmethod
    def _karaoke_dwell(plan: dict) -> list[float]:
        """room.direction dwell_s while a karaoke song's lyric plan runs: short enough that each section's boundary
        can change the scene, long enough not to change inside one (1.5 x the song's typical section)."""
        med = _num(plan.get("median_s"))
        hi = KARAOKE_DWELL_MAX_S[1] if med is None else max(KARAOKE_DWELL_MAX_S[0],
                                                            min(KARAOKE_DWELL_MAX_S[1], 1.5 * med))
        return [KARAOKE_DWELL_MIN_S, round(hi, 1)]

    def _karaoke_np(self) -> Optional[dict]:
        """The known song playing (owner, 28 Nov: the karaoke machinery for any song, "it shouldn't be specific to
        karaoke mode"): a karaoke song or a Sonos track that is a library song, with its brief, sections, grid and
        shape. Being SUNG is _singing()."""
        np_ = _call(getattr(self.ctx, "now_playing", None))
        if is_song(np_) and np_.get("state") == "playing":
            return np_
        return None

    def _resting(self) -> bool:
        """No song chosen in a karaoke mode (ctx.room_rest; owner, 28 Nov: the pre-state "should just be in a gentle
        holding pattern"): the quiet music between songs is background, not a song to perform."""
        fn = getattr(self.ctx, "room_rest", None)
        try:
            return bool(fn()) if fn is not None else False
        except Exception:                                 # noqa: BLE001
            return False

    def _singing(self) -> bool:
        """A karaoke song plays: people sing, so the mic's voices aren't talk."""
        np_ = self._karaoke_np()
        return np_ is not None and is_karaoke(np_)

    def _brief(self) -> Optional[dict]:
        """The playing karaoke song's brief (brief.py, with the feed's now_playing) and its idiom's ``entry``
        (config/live/idioms.yaml); None with no song, no brief, an idiom the file doesn't have, or
        director.brief.enabled off. The strategy the director performs (owner, 27 Nov: "the a.d.'s job is then to
        execute that strategy properly")."""
        if not self.cfg["brief"]["enabled"]:
            return None
        np_ = self._karaoke_np()
        b = np_.get("brief") if np_ else None
        if not isinstance(b, dict):
            return None
        e = (self._idioms.get("idioms") or {}).get(b.get("idiom"))
        if e is None:
            return None
        key = f"{np_.get('key')}:{b.get('idiom')}"
        if self._brief_said != key:
            self._brief_said = key
            self._log_event("brief", {"song": np_.get("title"), **b})
            self._why(f"The brief ({b.get('by')}): {e.get('label')}, {b.get('palette') or 'no palette'}. "
                      f"{b.get('tone') or b.get('why') or ''}")
        return {**b, "entry": e}

    def _brief_palette(self, bf: Mapping[str, Any], vs: dict) -> Optional[str]:
        """The brief's palette for this song, settled once: its first choice, or its second when the song before
        played in the first (two songs running in one palette look like one); None when the feel has neither."""
        np_ = self._karaoke_np()
        key = str((np_ or {}).get("key"))
        if self._bpal[0] != key:
            cands = self._candidates(vs)
            first, alt = bf.get("palette"), bf.get("palette_alt")
            pick = first if first in cands else alt if alt in cands else None
            if pick is not None and pick == self._prev_song_pal and alt in cands and alt != pick:
                pick = alt
            self._bpal = (key, pick)
        return self._bpal[1]

    def _sec_class(self) -> Optional[str]:
        """The section being landed, for idiom.plays: verse | chorus | peak; None when the brief says nothing."""
        sb = self._sec_brief
        if not sb:
            return None
        if sb.get("peak"):
            return "peak"
        return "chorus" if sb.get("brief_kind") == "chorus" or (sb.get("size") or 0.0) >= 0.7 else "verse"

    def _idiom_rests(self, gid: str) -> bool:
        """The song's idiom holds this group of lights back in the section being landed (a ballad's strobe zones
        until its peak; a hushed song's derbies always)."""
        b = self._brief()
        if b is None:
            return False
        names = {gid, self._root(gid), *((self._groups.get(gid) or {}).get("scenes_for") or ())}
        lv = self._sec_class()
        return any(not idiommod.plays(b["entry"], n, lv) for n in names)

    def _idiom_scenes_out(self, b: Mapping[str, Any]) -> frozenset:
        """The light scenes outside the brief's idiom (too much movement, too hard a pulse)."""
        name = str(b.get("idiom"))
        out = self._idiom_out.get(name)
        if out is None:
            out = self._idiom_out[name] = frozenset(
                n for n, sc in self.light_scenes.scenes.items() if not idiommod.allows(b["entry"], sc))
        return out

    def _song_char(self) -> Optional[dict]:
        """The karaoke song's character (song_character.py: genre, era, the lyrics' words -> moods, valence,
        arousal, organic), once per song (and again once its lyrics or its brief arrive); None with no karaoke
        song. A brief's mood words replace the ones counted from the lyrics: it read the song itself."""
        np_ = self._karaoke_np()
        if np_ is None:
            return None
        text = str(np_.get("lyrics_text") or "")
        b = np_.get("brief") if self.cfg["brief"]["enabled"] and isinstance(np_.get("brief"), dict) else None
        words = tuple(b.get("moods") or ()) if b else ()
        key = (str(np_["key"]), bool(text), words)
        if getattr(self, "_songc_key", None) == key:
            return self._songc
        try:
            mm, moods = songc.vocab_moods(self.vibes.vocab_path)
            c = songc.character(self._song_genre(), np_.get("year"), text, mm, moods)
            if c is not None and words:
                c = {**c, "moods": list(words)[:3], "why": f"the brief: {b.get('tone') or b.get('idiom')}"}
        except Exception:                                 # noqa: BLE001 - no character: the usual chain
            log.debug("song character failed", exc_info=True)
            c = None
        self._songc_key, self._songc = key, c
        if c is not None:
            self._log_event("song_character", {"song": np_.get("title"), **c})
            self._why(f"The song: {', '.join(c['moods']) or 'no moods'} ({c['why'] or 'no facts'})")
        return c

    def _song_facts(self) -> Optional[dict]:
        """The treatment's song facts while a karaoke song plays (treatment.py: its AI then needs no AI listening):
        title, artist, catalogue genre, year, the character read here, its sections and a lyrics excerpt."""
        np_ = self._karaoke_np()
        if np_ is None:
            return None
        c = self._song_char() or {}
        secs = np_.get("sections") if isinstance(np_.get("sections"), list) else []
        pos = _num(np_.get("pos_s"), 0.0) or 0.0
        return {"title": np_.get("title"), "artist": np_.get("artist"), "genre": np_.get("genre"),
                "year": np_.get("year"), "character": {k: c.get(k) for k in ("words", "theme", "valence", "arousal")},
                "sections": ", ".join(f"{x.get('kind')} {int(_num(x.get('pos_s'), 0.0) or 0) // 60}:"
                                      f"{int(_num(x.get('pos_s'), 0.0) or 0) % 60:02d}" for x in secs[:16]),
                "position_s": round(pos), "lyrics": str(np_.get("lyrics_excerpt") or "")[:1200] or None}

    def _section_lift(self) -> float:
        """The karaoke section's energy offset: the song's own curve when its treatment gave one (plan
        ``sections``: verse / chorus / instrumental / outro 0..1, offset from their mean), else SECTION_ENERGY."""
        sec = (self._mc or {}).get("section") if isinstance((self._mc or {}).get("section"), dict) else None
        kind = sec.get("kind") if sec is not None and isinstance(sec.get("plan"), dict) else None
        if not isinstance(kind, str):
            return 0.0
        curve = (self.treat.plan or {}).get("sections")
        if isinstance(curve, dict) and _num(curve.get(kind)) is not None:
            vals = [float(v) for v in curve.values() if _num(v) is not None]
            return max(-0.25, min(0.25, 0.5 * (float(curve[kind]) - sum(vals) / len(vals))))
        return SECTION_ENERGY.get(kind, 0.0)

    @staticmethod
    def _int_swing(inten: float) -> float:
        """The band energy's offset from its base for an intensity 0..1: -INT_SPAN .. +INT_SPAN_UP."""
        x = 2.0 * inten - 1.0
        return x * (INT_SPAN_UP if x > 0 else INT_SPAN)

    def _track_key(self) -> Optional[str]:
        np_ = self._karaoke_np()
        if np_ is not None:
            return str(np_["key"])
        tr = (self._mc or {}).get("track") if isinstance((self._mc or {}).get("track"), dict) else None
        return f"track:{tr.get('id')}" if tr is not None and tr.get("id") is not None else None

    def _intensity(self, now_s: float) -> Optional[float]:
        """Where the music is now within its track's own range so far, 0..1 (INT_* above); None until there is
        sound, or while the features are stale. A karaoke song with a measured shape: the file's own, where the
        screens will show it (their lead ahead)."""
        if self._karaoke_np() is not None:
            ke = self._karaoke_energy(self._lead_s())
            if ke is not None:
                return ke
        key = self._track_key()
        if key != getattr(self, "_int_key", None) or not hasattr(self, "_int_hist"):
            self._int_key, self._int_hist, self._int_ema, self._int_t = key, collections.deque(), None, None
            self._int_l = None
        f = getattr(self, "_feat_now", None)
        lv = _num(f.get("lufs_s")) if isinstance(f, dict) else None
        if lv is None or lv <= REL_FLOOR_LUFS:
            return self._int_ema
        dt = 0.0 if self._int_t is None else max(0.0, min(1.0, now_s - self._int_t))
        self._int_t = now_s
        self._int_l = lv if self._int_l is None else _ema(self._int_l, lv, dt, 2.0)
        busy = _c01(0.5 * _c01(_num(f.get("drive"), 0.0)) + 0.5 * (self._onset or 0.0))
        h = self._int_hist
        if not h or now_s - h[-1][0] >= 1.0:
            h.append((now_s, self._int_l, busy))
        while h and (len(h) > 1200 or (key is None and now_s - h[0][0] > INT_WINDOW_S)):
            h.popleft()
        ls = np.fromiter((x[1] for x in h), float, len(h))
        bs = np.fromiter((x[2] for x in h), float, len(h))
        if len(h) < INT_LEARN_S:
            med = float(np.median(ls))
            lo, hi = med + INT_PRIOR_DB[0], med + max(INT_PRIOR_DB[1], INT_HEAD_DB)
            blo, bhi = 0.0, 1.0
        else:
            lo, hi = float(np.percentile(ls, INT_LO_PCT)), float(np.percentile(ls, INT_HI_PCT))
            med = float(np.median(ls))
            hi = max(hi, med + INT_HEAD_DB * max(0.0, 1.0 - len(h) / INT_HEAD_S))
            lo = min(lo, med - INT_FOOT_DB)
            if hi - lo < INT_MIN_SPREAD_DB:
                mid = 0.5 * (hi + lo)
                lo, hi = mid - INT_MIN_SPREAD_DB / 2, mid + INT_MIN_SPREAD_DB / 2
            blo, bhi = float(np.percentile(bs, INT_LO_PCT)), float(np.percentile(bs, INT_HI_PCT))
            if bhi - blo < 0.1:
                blo, bhi = 0.5 * (blo + bhi) - 0.05, 0.5 * (blo + bhi) + 0.05
        loud = _c01((self._int_l - lo) / (hi - lo))
        bz = _c01((busy - blo) / (bhi - blo))
        x = INT_LOUD_W * loud + (1.0 - INT_LOUD_W) * bz
        self._int_ema = x if self._int_ema is None else _ema(self._int_ema, x, dt, INT_TAU_S)
        return self._int_ema

    def _karaoke_energy(self, ahead_s: float) -> Optional[float]:
        """The playing karaoke song's measured intensity (0..1 in its own range) where the room will be in
        ``ahead_s``; None with no song or no shape (karaoke_feed.energy_ahead via ctx.karaoke_energy)."""
        fn = getattr(self.ctx, "karaoke_energy", None)
        if fn is None:
            return None
        try:
            v = fn(max(0.0, float(ahead_s)))
        except Exception:                                 # noqa: BLE001 - the song's shape never stops the show
            return None
        return _c01(v) if isinstance(v, (int, float)) else None

    def _karaoke_paused(self) -> bool:
        np_ = _call(getattr(self.ctx, "now_playing", None))
        return is_song(np_) and np_.get("state") == "paused"

    def _song_genre(self) -> Optional[str]:
        """The karaoke song's catalogue genre as a vocabulary word (SONG_GENRES), while it plays; else None."""
        np_ = _call(getattr(self.ctx, "now_playing", None))
        if not is_song(np_) or np_.get("state") != "playing":
            return None
        b = np_.get("brief") if self.cfg["brief"]["enabled"] else None
        if isinstance(b, dict) and b.get("genre"):       # its brief read the song itself (brief.py)
            return str(b["genre"])
        g = np_.get("genre")
        return SONG_GENRES.get(g.strip().lower()) if isinstance(g, str) else None

    def _screens_dwell(self, vs: dict, q: Optional[float] = None) -> list[float]:
        """room.direction dwell_s while a feel changes the looks: [min, max] seconds. The min starts at
        SCREENS_DWELL_MIN_S (the renderer's own fastest) and rises with practice (``q``: _practice_q unless given)
        toward the feel's own dwell min, in whole seconds (owner, 1 Nov: practice's restarts read as new sections and
        the scene changed every 15 s; Notes: 15 -> 120 s). The max is the feel's (never under the min)."""
        q = self._practice_q if q is None else q
        fmin, fmax = float(vs["dwell_s"][0]), float(vs["dwell_s"][1])
        lo = float(round(SCREENS_DWELL_MIN_S + _c01(q) * max(0.0, fmin - SCREENS_DWELL_MIN_S)))
        return [lo, max(lo, SCREENS_DWELL_MIN_S, fmax)]

    def _why(self, words: str) -> None:
        """One line for the Room page's reasoning (newest first there)."""
        self._why_log.append((round(self._wall(), 1), str(words)[:200]))

    @staticmethod
    def _look_transition_for(tr: Optional[dict]) -> Optional[dict]:
        """The director's own look transition for a song change's transition (contract.TrackTransition): a cut, a
        crossfade over its seconds, or fade-dark's in-half (in_s) from the dipped lamps."""
        if not isinstance(tr, dict):
            return None
        if tr.get("style") == "cut":
            return dict(TRACK_CUT)
        secs = _num(tr.get("in_s")) if tr.get("style") == "fade-dark" else _num(tr.get("seconds"))
        return {"style": "crossfade", "beats": None, "seconds": secs if secs is not None else TIME_FADE_S}

    def _on_track(self, tid: Any, via: Any, now_s: float, vs: dict, grid: Grid, *, at_s: float,
                  ev: Optional[dict] = None) -> None:
        """A song change (structure's track_change, or a new track id in the context): the section memory clears; a
        vibe's look changes at the junction (README S5.17): the first bar line at or after the new song's at_ms that
        the screens' lead allows (no grid: then), with the event's transition (a cut, a crossfade, or fade-dark's
        in-half). The palette moves on for a big change only (big: a new palette; small: the same). Nothing while a
        person holds the look (the event's ``held``, Keep this look, their change pending) or while the feel is
        relaxed because people talk (relaxed by the gap's own quiet, the new song is the sound coming back)."""
        if isinstance(tid, int) and not isinstance(tid, bool):
            if tid == self._track_id:
                return
            self._track_id = tid
        ev = ev if isinstance(ev, dict) else {}
        tr = ev.get("transition") if isinstance(ev.get("transition"), dict) else None
        n = len(self._sec_mem)
        self._sec_mem.clear()
        self._sec_kind, self._sec_kinds = None, (None, None)
        self._sec_level, self._sec_letter = None, None
        self._light_mem.clear()
        self._song_change = (tr or {}).get("change") != "small"
        self._song_first_look, self._song_pal_locked = True, False
        self._fl_n, self._fl_since = 0, int(self.cfg["design"]["flourish_gap"]) - 1   # its first change: plainly
        self._idioms, self._idiom_out, self._scene_traits = idiommod.load(), {}, {}
        self._smom_cfg = momentsmod.load()                # config/live/moments.yaml, again at each new song
        self._prev_song_pal = self.palette_name
        self._sec_brief, self._sec_size, self._arrival = None, None, None
        tp = self.treat.plan
        plan = tp if (tp is not None and tid is not None and tp.get("song") == f"track:{tid}") else \
            self._plan_song(now_s, "a new song", change=(tr or {}).get("change"),
                            key=f"track:{tid}" if tid is not None else None)   # README S5.33 (or track_transition's)
        plan_pal = (plan or {}).get("palette") if self.palette_pick == contract.PALETTE_AUTO else None
        info = {"kind": "track_change", "track_id": tid, "via": via, "at_ms": round(at_s * 1000.0, 1),
                "prev_track_id": ev.get("prev_track_id"), "transition": tr}
        self._log_event("track", {"track_id": tid, "via": via, "memory_cleared": n, "transition": tr,
                                  "held": bool(ev.get("held")), "context": self._ctx_brief()})
        # relaxed by the gap itself (quiet, no audio): the new song is the sound coming back, so its look lands;
        # relaxed because people talk over the music: it holds (§8.5)
        talk_hold = self._relaxed and bool(vs["relax_on_talk"]) and self._situation("talking") is True
        if not self.pal_on or talk_hold or self.keep_until is not None or ev.get("held"):
            if self._vibe_name is None:                   # no feel and no look lands: the lamps' light scene changes
                self._pick_light_scene("track", now_s)    # with the song here (README S5.24); a look that lands picks
            self._release_dip(now_s, "the new song, with no look change")    # its own (09's audit F5: not twice)
            if plan_pal:
                self._treat_pal = plan_pal                # the plan's palette waits for the next look
            return                                        # the palette moves on at the next look change
        pd = self.pending
        if pd is not None and pd.get("recall"):
            pd["recall"] = None                           # the last track's look doesn't come back in this one
        if pd is not None and (pd["by"] == "human" or pd.get("structure")):
            self._release_dip(now_s, "a pending change lands instead")
            if plan_pal and pd["by"] != "human" and not pd.get("palette"):
                pd["palette"] = plan_pal
            return                                        # a pending change takes the song change's palette
        t0 = max(at_s, now_s + max(LOOK_MIN_LEAD_S, self._ev_lead))   # the screens' lead (§5.4)
        at, bar = grid.next_line(t0, 1) if grid.ok else (t0, None)
        self._announce(now_s, "track", "director", grid, at_s=at, bar=bar, section=info,
                       transition=self._look_transition_for(tr), palette=plan_pal)

    @staticmethod
    def _into_kind(ev: Mapping[str, Any]) -> Optional[str]:
        """The kind of section a lyric-plan section_change goes into (verse | chorus | instrumental | outro), with the
        song's one big section named: ``final_chorus`` for its last chorus, unless the song's measured shape puts its
        climax elsewhere (``peak`` False: then it is a chorus like the others); ``climax`` for the section that holds
        that climax when it isn't the last chorus (songplan.py). None: not a lyric plan's event."""
        sk = ev.get("section_kind")
        if not (isinstance(sk, str) and sk):
            return None
        peak = ev.get("peak")
        if sk == "chorus" and ev.get("final") and peak is not False:
            return "final_chorus"
        return "climax" if peak is True else sk

    def _on_section(self, ev: dict, at_s: float, now_s: float, vs: dict, grid: Grid) -> None:
        """§8.5: a predicted section (a known repeat) lands on its line with that letter's look; a confirmed one lands
        at its at_ms unless that is more than max_late_bars into the section: then it shows inside the look."""
        info = self._section_info(ev)
        into = self._into_kind(ev)                        # a lyric plan's kind, with the song's big section named
        if into is not None:
            self._sec_kinds, self._sec_kind = (self._sec_kind, into), into
            self._sec_level = _num(ev.get("level"))
            was = (self._sec_brief or {}).get("size", self._sec_size)
            self._sec_size = was
            self._sec_brief = {"size": _num(ev.get("size")), "arrive": ev.get("arrive"), "peak": bool(ev.get("peak")),
                               "brief_kind": ev.get("brief_kind")} if _num(ev.get("size")) is not None else None
            self._arrive(at_s, grid)
            self._sec_letter = ev.get("letter") if isinstance(ev.get("letter"), str) and ev.get("letter") else None
        else:
            self._sec_kinds = (None, None)
            self._sec_level, self._sec_letter = None, None
            self._sec_brief = None
            self._arrive_heard(ev, at_s, now_s, grid)
        predicted = bool(ev.get("predicted"))
        boundary_s = (_num(ev.get("boundary_ms"), at_s * 1000.0) or at_s * 1000.0) / 1000.0
        prev_b = self._last_boundary_s
        self._last_boundary_s = boundary_s
        if self._vibe_name is None:
            return
        letter = ev.get("letter") if isinstance(ev.get("letter"), str) and ev.get("letter") else None
        mode = vs["change_looks"]
        lyrics = ev.get("detail") == "lyrics"             # a karaoke song's own sections: exact, whatever the clock
        if mode == "phrase" and not grid.ok and not lyrics:
            mode = "time"                                 # the clock unsure: as time (§8.5)
        pd = self.pending
        cm = self._cut_mark
        if not predicted and cm is not None and abs(boundary_s - cm[0]) <= 2.0 * (grid.bar_s or 2.0):
            # the drop's (or the new song's) own boundary: its look already shows it. A pending track look moves to
            # this section's line (the bar structure announced to the screens), and its GOBO step with it.
            if pd is not None and pd.get("structure") and pd["reason"] == "track" and at_s > pd["at_s"] \
                    and at_s - pd["at_s"] <= 2.0 * (grid.bar_s or 2.0):
                self._announce(now_s, "track", "director", grid, at_s=at_s, bar=pd.get("bar"),
                               section=pd.get("section"), transition=pd.get("transition"))
            self.sec_stats["kept"] += 1
            self._log_event("section_kept", {"section": info, "why": f"the same boundary as the {cm[1]} look",
                                             "express": None, "context": self._ctx_brief()})
            return
        why = None
        if self._relaxed:
            why = "relaxed (quiet, talking or no sound)"
        elif mode != "phrase":
            why = f"the feel changes looks by {mode}: the section shows inside the look"
        elif self.keep_until is not None:
            why = "Keep this look holds"
        elif pd is not None and pd["by"] == "human":
            why = "a person's change is pending"
        elif pd is not None and pd.get("structure") and pd["reason"] in ("drop", "track"):
            why = f"a {pd['reason']} change is pending"
        elif not predicted and grid.bar_s and \
                at_s - boundary_s > float(self.cfg["sections"]["max_late_bars"]) * grid.bar_s + 1e-6:
            why = "late: more than max_late_bars into the section"
        if why is not None:
            x = None if self._relaxed else self._express_section(now_s, boundary_s, prev_b, grid)
            self.sec_stats["kept"] += 1
            self.sec_stats["expressed"] += 1 if x is not None else 0
            self._log_event("section_kept", {"section": info, "why": why, "express": x,
                                             "late_bars": round((at_s - boundary_s) / grid.bar_s, 2)
                                             if grid.bar_s else None, "context": self._ctx_brief()})
            return
        recall = self._sec_mem.get(letter) if letter else None
        at = at_s
        if at < now_s + 0.25:                             # too close to announce: the next bar line
            at = grid.next_line(now_s + LOOK_MIN_LEAD_S, 1)[0] if grid.ok else now_s + LOOK_MIN_LEAD_S
        self._announce(now_s, "repeat" if predicted else "section", "director", grid, at_s=at,
                       bar=grid.bar_at(at + 1e-6) if grid.ok else None, recall=recall, section=info)
        self._log_event("section_look", {"section": info, "at_ms": round(at * 1000.0, 1), "recall": recall,
                                         "context": self._ctx_brief()})

    def _mean_e(self, t0: float, t1: float) -> Optional[float]:
        vals = [e for t, e in self._e_hist if t0 <= t < t1]
        return sum(vals) / len(vals) if vals else None

    def _express_section(self, now_s: float, boundary_s: float, prev_b: Optional[float], grid: Grid) -> Optional[float]:
        """§8.5: the section shows inside the look: level, accent density and spread move by express_gain x (this
        section's energy - the last one's), over one beat. Returns the new offset (u units), or None (no energy)."""
        cur = self._mean_e(boundary_s, now_s + 1e-6)
        start = prev_b if prev_b is not None and prev_b < boundary_s else boundary_s - 30.0
        last = self._mean_e(start, boundary_s)
        if cur is None or last is None:
            return None
        x = max(-1.0, min(1.0, float(self.cfg["sections"]["express_gain"]) * (cur - last)))
        self._express_set(x, now_s, grid.beat_s if grid.has_grid and grid.beat_s else 0.5)
        return round(x, 3)

    def _express_set(self, to: float, now_s: float, dur: float) -> None:
        self._x = (self._express_now(now_s), float(to), now_s, now_s + max(0.0, dur))

    def _express_now(self, now_s: float) -> float:
        frm, to, t0, t1 = self._x
        if now_s >= t1 or t1 <= t0:
            return to
        return frm + (to - frm) * (now_s - t0) / (t1 - t0)

    # peak tokens
    def _tokens_left(self, vs: dict, now_s: float) -> tuple[int, int]:
        """(the vibe's peak_tokens_per_hour, how many may still be spent in the 60 minutes ending now)."""
        n = max(0, int(_num(vs.get("peak_tokens_per_hour"), 0) or 0))
        while self._tokens and now_s - self._tokens[0] >= TOKEN_WINDOW_S:
            self._tokens.popleft()
        used = len(self._tokens) + (1 if self._armed is not None else 0)
        return n, max(0, n - used)

    def _token_refused(self, why: str, info: dict) -> None:
        self.sec_stats["tokens_refused"] += 1
        self._log_event("token", {"decision": "refused", "why": why, "event": info, "context": self._ctx_brief()})

    def _no_token_why(self, n: int) -> str:
        return "the feel has no peak tokens (peak_tokens_per_hour unset)" if n == 0 else "no token left this hour"

    def _on_drop_armed(self, ev: dict, at_s: float, now_s: float, vs: dict, grid: Grid) -> None:
        """A predicted drop line: with a token, reserve it, dip the lamps before the line, then at the line a hard cut
        to a new look and a unison hit on the lamps; the token is spent at the line. ``eta_beats`` None: structure
        called the line off (``_line_off``)."""
        info = self._section_info(ev)
        if "eta_beats" in ev and ev["eta_beats"] is None:
            self._line_off(ev, at_s, info)
            return
        if not self._grammar(vs, grid):
            return
        if self._armed is not None:                       # the line moved (a clock epoch): the reservation follows
            self._armed.update(at_s=at_s, section_id=ev.get("section_id"))
            if self.pending is not None and self.pending.get("reason") == "drop":
                self._announce(now_s, "drop", "director", grid, at_s=at_s, bar=grid.bar_at(at_s + 1e-6),
                               transition=dict(DROP_CUT), section=info)
            self._log_event("token", {"decision": "moved", "event": info})
            return
        n, left = self._tokens_left(vs, now_s)
        if self.keep_until is not None:
            self._token_refused("Keep this look holds", info)
            return
        if left <= 0:
            self._token_refused(self._no_token_why(n), info)
            return
        self._armed = {"at_s": at_s, "section_id": ev.get("section_id"), "since_s": now_s}
        if self.pending is None or self.pending["by"] != "human":
            self._announce(now_s, "drop", "director", grid, at_s=at_s, bar=grid.bar_at(at_s + 1e-6),
                           transition=dict(DROP_CUT), section=info)
        self._log_event("token", {"decision": "reserved", "event": info, "left": left - 1, "per_hour": n,
                                  "context": self._ctx_brief()})

    def _line_off(self, ev: dict, at_s: float, info: dict) -> None:
        """structure called an armed line off (§8.5: only a drop that follows a build spends a token). "disarmed"
        (the build ended well before it): a reservation is released, with its dip, hit and cut. "missed" (the line
        passed with no drop): the look already landed on the line (the predictive landing, §5.4), but the token it
        spent comes back."""
        why = ev.get("detail") if ev.get("detail") in ("disarmed", "missed") else "disarmed"
        a = self._armed
        if a is not None and abs(a["at_s"] - at_s) <= 0.01:
            self._armed = None
            self._hit = None
            if self.pending is not None and self.pending.get("reason") == "drop":
                self.pending = None
            self._log_event("token", {"decision": "released", "why": "the build ended before its line"
                                      if why == "disarmed" else "no drop came at its line", "event": info,
                                      "context": self._ctx_brief()})
            return
        if why == "missed" and self._last_line_s is not None and abs(self._last_line_s - at_s) <= 0.01:
            spent = self._last_line_s
            self._last_line_s = None
            for t in list(self._tokens):
                if abs(t - spent) <= 1e-6:
                    self._tokens.remove(t)
                    self.sec_stats["tokens_refunded"] += 1
                    self._log_event("token", {"decision": "refunded", "why": "no drop came at the armed line",
                                              "event": info, "context": self._ctx_brief()})
                    break

    def _armed_tick(self, now_s: float, vs: dict, grid: Grid) -> None:
        a = self._armed
        if a is None:
            return
        if not self._grammar(vs, grid):                   # the beat is gone: no dip, no hit, no cut
            self._armed = None
            self._hit = None
            if self.pending is not None and self.pending.get("reason") == "drop":
                self.pending = None
            self._log_event("token", {"decision": "released", "why": "the clock lost the beat"})
            return
        if now_s >= a["at_s"] - 1e-6:
            self._tokens.append(a["at_s"])
            self._last_line_s = a["at_s"]
            self._armed = None
            self.sec_stats["tokens_spent"] += 1
            self._log_event("token", {"decision": "spent", "at": "the armed line", "section_id": a["section_id"],
                                      "context": self._ctx_brief()})

    def _on_drop(self, ev: dict, at_s: float, now_s: float, vs: dict, grid: Grid) -> None:
        """A drop heard: at an armed line, nothing more; else with a token (and a build just before) the lamps hit
        at once and the look cuts at the next bar; without one it shows inside the look."""
        info = self._section_info(ev)
        beat = grid.beat_s if grid.has_grid and grid.beat_s else 0.5
        if (self._last_line_s is not None and abs(at_s - self._last_line_s) <= beat + 0.05) or \
                (self._armed is not None and at_s >= self._armed["at_s"] - beat):
            self._log_event("drop", {"at": "the armed line", "event": info})
            return
        if not self._grammar(vs, grid):
            return
        if self._armed is not None:                       # it came before its predicted line: the reservation is
            self._armed = None                            # released, and this drop may spend the token now
            self._hit = None
            if self.pending is not None and self.pending.get("reason") == "drop":
                self.pending = None
            self._log_event("token", {"decision": "released", "why": "the drop came before its line", "event": info})
        after = float(self.cfg["peaks"]["after_build_s"])
        n, left = self._tokens_left(vs, now_s)
        why = None
        if self._build_last_s is None or now_s - self._build_last_s > after:
            why = "no build just before it"
        elif self.keep_until is not None:
            why = "Keep this look holds"
        elif left <= 0:
            why = self._no_token_why(n)
        if why is not None:
            self._drop_inside_s = now_s                    # accent density and saturation up, inside the look
            self._token_refused(why, info)
            return
        self._tokens.append(now_s)
        self.sec_stats["tokens_spent"] += 1
        hb = float(self.cfg["build"]["hit_beats"]) * beat
        self._hit_want = (now_s, now_s + hb) if hb > 0 else None
        if self.pending is None or self.pending["by"] != "human":
            at, bar = grid.next_line(now_s + max(LOOK_MIN_LEAD_S, self._ev_lead), 1)   # the screens' lead (§5.4)
            self._announce(now_s, "drop", "director", grid, at_s=at, bar=bar, transition=dict(DROP_CUT),
                           section=info)
        self._log_event("token", {"decision": "spent", "at": "an unarmed drop", "event": info, "left": left - 1,
                                  "per_hour": n, "context": self._ctx_brief()})

    # -- light scenes (README S5.24) and light programs (docs/LIGHTS.md §7) -------------------------------------------
    def _poll_light_scenes(self) -> None:
        """Re-read the light files (scenes, effects, transitions) when they changed (the look engine hears it as a
        subscriber, on this thread). A scene that left the catalogue is dropped from every program; the next tick
        picks again."""
        try:
            self.light_scenes.poll()
        except Exception:                                 # a broken catalogue never fails the tick
            log.exception("light scenes: poll failed")
        scenes = self.light_scenes.scenes
        for progs in (self._lp, (self._lp_next or {}).get("programs") or {}):
            for p in progs.values():
                if p.get("scene") is not None and p["scene"] not in scenes:
                    p["scene"] = p["scene_why"] = None
                    p["why"] = LIGHT_REASON_WORDS["scenes"]
                    self._lp_rev += 1
        if self.light_scene is not None and self.light_scene not in scenes:
            self._log_event("light_scene", {"scene": None, "was": self.light_scene,
                                            "why": "it left config/live/light_scenes.yaml"})
            self.light_scene, self.light_scene_why, self._ls_reason = None, None, "scenes"

    def _pick_light_scene(self, reason: str, now_s: float, *, human: bool = False) -> None:
        """The light groups' scenes now, with no look change to wait for (``reason``: a LOOK_REASON_WORDS or
        LIGHT_REASON_WORDS key): ``_pick_programs``, committed at once (``light_scene`` follows the scene group's).
        Not while no palette resolves (neutral: hands off), nor for a group showing a scene while Keep this look holds
        unless it is a person's own change."""
        got = self._pick_programs(reason, now_s, human=human)
        if got is not None:
            self._commit_programs(got, now_s)

    def _pick_programs(self, reason: str, now_s: float, *, human: bool = False, at_s: Optional[float] = None,
                       transition: Optional[dict] = None, track: Optional[dict] = None,
                       only: Optional[set] = None) -> Optional[tuple[dict, list[str]]]:
        """Every live group's program (docs/LIGHTS.md §7.3): a weighted draw per leading group (Catalogue.pick_for:
        the tags against room.direction, the group's capabilities, the flow), never the scene it shows while another
        fits; a ``follows`` group copies its leader's. The transition is the screens' decision (``transition``: the
        look's; ``track``: a song change's TrackTransition). ``at_s``: when it lands (a look change's at_ms), else the
        next bar line the screens' lead allows. ``only``: re-pick just these groups. (programs, the groups picked), or
        None when nothing is picked (neutral, held by Keep, no groups)."""
        if not self.pal_on:
            return None
        self._groups_refresh()
        held = self.keep_until is not None and not human
        at = at_s if at_s is not None else self._next_line_s(now_s)
        at_ms = round(at * 1000.0, 1)
        words = LIGHT_REASON_WORDS.get(reason) or LOOK_REASON_WORDS.get(reason) or str(reason).replace("_", " ")
        tr = self._light_transition(transition if transition is not None else self._transition(self.vs), at, track)
        cur = self._lp
        new: dict[str, dict] = {}
        picked: list[str] = []
        sec = reason in ("section", "repeat")
        into = self._sec_kinds[1] if sec else None
        mem = self._light_mem.get(self._mem_key(into)) if sec and self._sec_letter else None
        if mem is None and sec and self._sec_letter and into in BIG_SECTIONS:
            # the last chorus is the chorus, biggest: its scenes come back, and what it adds is drawn (eval 27 Nov:
            # a last chorus of all-new scenes read as another song, not the chorus at its height)
            mem = self._light_mem.get(f"{self._sec_letter}:chorus")
        if mem is not None and self._sec_level is not None and mem.get("level") is not None \
                and mem["level"] - self._sec_level >= self._prog("grow_step", GROW_STEP):
            mem = None                                    # it has dropped back: its scenes are drawn afresh too
        # One light group carries the beat in a look (owner, 27 Nov: "reason extensively about the way that the
        # layers interact"): every part pulsing on the beat at once is mush. Drawn among the groups that play and may
        # carry it (lights.groups.<g>.carries_beat), the same one when the section comes round again; the others'
        # beat scenes draw at carrier_others.
        cands = {gid: float(g["carries_beat"]) for gid, g in self._groups.items()
                 if g.get("carries_beat") and not g.get("follows") and self._group_live(gid)
                 and self._rests(gid) is not True}
        carrier = None
        if cands and reason not in ("first", "scenes", "room"):
            carrier = mem.get("carrier") if mem is not None and mem.get("carrier") in cands else None
            if carrier is None:
                x = self._ls_rng.random() * sum(cands.values())
                for carrier, wgt in cands.items():
                    x -= wgt
                    if x <= 0:
                        break
            self._carrier = carrier
        elif cands and self._carrier in cands:
            carrier = self._carrier
        fit, against = self._prog("section_fit", SECTION_FIT), self._prog("section_against", SECTION_AGAINST)
        # a change the music's structure causes (a new song, a section) lands IN the song, whatever the moment is
        # while it is announced (trace, 27 Nov: a new song's lasers kept the lead-in's scene)
        mom = "song" if reason in STRUCTURE_REASONS else self._moment
        for gid, g in self._groups.items():
            if g.get("follows") or not self._group_live(gid):
                continue
            old = cur.get(gid)
            if (only is not None and gid not in only) or (held and old is not None and old.get("scene")):
                if old is not None:
                    new[gid] = old
                continue
            try:
                want = ((self.treat.plan or {}).get("lights") or {}).get(gid)   # README S5.33: the plan's
                pic = self._picture("next")                # the picture this look shows (picture.py)
                prefer = picmod.prefer(self.light_scenes.scenes, pic, self._picture_fit)
                pwhy = {n: f"fits the picture ({pic['name']})" for n, f in prefer.items() if f > 1.0}
                if want:
                    prefer[want] = prefer.get(want, 1.0) * float(self.treat.cfg["light_prefer"])
                    pwhy[want] = "the plan's pick"
                bf = self._brief()
                if bf is not None:                        # the song's idiom (idiom.py): outside it, not drawn;
                    out, lv = self._idiom_scenes_out(bf), self._sec_class()   # inside it, by how close to the look
                    for n, sc in self.light_scenes.scenes.items():            # it wants for this size of section
                        if n in out:
                            prefer[n] = prefer.get(n, 1.0) * IDIOM_OUT
                        elif not ((sc.get("tags") or {}).get("rest") or (sc.get("tags") or {}).get("moments")):
                            traits = self._scene_traits.get(n)
                            if traits is None:
                                traits = self._scene_traits[n] = idiommod.traits(sc)
                            k = idiommod.closeness(bf["entry"], traits, lv)
                            if k != 1.0:
                                prefer[n] = prefer.get(n, 1.0) * k
                if into is not None:                      # scenes written for this kind of section (tags.sections)
                    kinds = {into, "chorus"} if into in BIG_SECTIONS else {into}
                    for n in self.light_scenes.scenes:
                        ss = self.light_scenes.sections_of(n)
                        if ss:
                            prefer[n] = prefer.get(n, 1.0) * (fit if kinds & set(ss) else against)
                            if kinds & set(ss):
                                pwhy.setdefault(n, f"made for {lscenes.TRIGGER_WHY.get(into, into)}")
                back = (mem.get("scenes") or {}).get(gid) if mem is not None else None
                if back is not None:                      # the section comes round again: its scene comes back
                    prefer[back] = prefer.get(back, 1.0) * self._prog("recall_weight", RECALL_WEIGHT)
                    pwhy[back] = "this section's scene, back again"
                # a featured low-power light (the line-up's features; docs/LIGHTS.md §7.5): the other groups' scenes
                # that land on the surface it lands on (a head's pool on the laser's ceiling) draw less often
                feats = self._features(applying=True)
                if feats and gid not in feats:
                    on = {x for f in feats for x in (self.lights_cfg["groups"].get(f) or {}).get("lands_on", ())}
                    clear = float((self.lights_cfg.get("room_light") or {}).get(
                        "clear_of_feature", roomlight.ROOM_LIGHT_FALLBACK["clear_of_feature"]))
                    for n, sc in self.light_scenes.scenes.items():
                        if on & lscenes.lands_of(sc):
                            prefer[n] = prefer.get(n, 1.0) * clear
                af = self._accent_fit()
                if carrier is not None and gid in cands and gid != carrier:
                    oth = self._prog("carrier_others", CARRIER_OTHERS)
                    for n, sc in self.light_scenes.scenes.items():    # another group has the beat: this one's
                        if lscenes.carries_beat(sc):                  # pulsing scenes draw less often
                            prefer[n] = prefer.get(n, 1.0) * oth
                got = self.light_scenes.pick_for(g, self._direction_now(mom), self._flow, self._ls_rng,
                                                 avoid=None if back is not None else old.get("scene") if old else None,
                                                 tags=self._light_tags,
                                                 hard_avoid=human, prefer=prefer or None, prefer_why=pwhy,
                                                 # a change the music's structure causes (a new song, a section)
                                                 # lands IN the song, whatever the moment is while it is announced
                                                 # (trace, 27 Nov: a new song's lasers kept the lead-in's scene)
                                                 moment=mom,
                                                 rest=self._rests(gid),
                                                 alone=self._alone(gid),
                                                 accent_fit=af)
            except Exception:                             # a broken catalogue never fails the tick
                log.exception("light scenes: pick failed")
                got = None
            name, why, ws = got if got is not None else (None, None, {})
            new[gid] = {"group": gid, "scene": name, "scene_why": why,
                        "why": f"{words}: {why}" if name else "no light scene fits these lights", "reason": reason,
                        "weights": {k: round(v, 4) for k, v in ws.items()}, "transition": dict(tr),
                        "since_ms": round(now_s * 1000.0, 1), "at_ms": at_ms}
            picked.append(gid)
        if not picked:
            return None
        if sec and self._sec_letter and only is None and not held and into not in BIG_SECTIONS:
            # the lights' look for this section, for next time (the song's big section is its own look: a verse that
            # holds the climax doesn't make every verse after it the climax)
            name = self._lineup_apply if self._lineup_apply is not None else self._lineup
            was = self._light_mem.get(self._mem_key(into))
            kept = was is not None and getattr(self, "_lineup_how", None) == "recalled" and was.get("lineup") == name
            self._light_mem[self._mem_key(into)] = {
                # the level the line-up was chosen at: a section that creeps up over several returns still grows
                "lineup": name, "level": was.get("level") if kept else self._sec_level, "carrier": carrier,
                "scenes": {gid: new[gid]["scene"] for gid in picked if new[gid].get("scene")}}
        if reason not in ("first", "scenes", "room"):     # a change of scene: the transition's own gesture across it
            self._transition_gesture(tr, picked, at, now_s)
            self._move_accents(picked, at, now_s)         # and the move's accents around the line
        for gid in self._groups:                          # a follower runs its leader's program
            lead = self._root(gid)
            if lead != gid and lead in new and self._groups[gid]["members"]:
                new[gid] = {**new[lead], "group": gid}
                if lead in picked:
                    picked.append(gid)
        return new, picked

    def _groove_song(self, now_s: float, gv: Optional[float]) -> None:
        """A new song (the players' key: its source and id or title) starts from the groove it measured last time; a
        song that sounds adds to its own average, kept after GROOVE_SONG_MIN_S of it and saved now and then."""
        key = self._groove_seed(now_s)
        if key is None or gv is None or self._moment != "song" or self._relaxed:
            return
        acc = self._groove_acc
        acc[0] += gv
        acc[1] += 1
        if acc[1] >= GROOVE_SONG_MIN_S * contract.BRAIN_TICK_HZ and acc[1] % 50 == 0:
            self._groove_songs[key] = round(acc[0] / acc[1], 3)
            if self._groove_path is not None and now_s - self._groove_saved >= 30.0:
                self._groove_saved = now_s
                try:
                    tmp = self._groove_path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(self._groove_songs))
                    os.replace(tmp, self._groove_path)
                except OSError:
                    log.debug("groove: save failed", exc_info=True)

    def _groove_seed(self, now_s: float) -> Optional[str]:
        """The players' song key; a new one starts the groove from what that song measured before. Called first in
        the tick, so a new song's first scenes are already drawn on its own groove."""
        np_ = _call(getattr(self.ctx, "now_playing", None))
        key = None
        if isinstance(np_, dict) and np_.get("key"):
            key = ":".join(str(np_["key"]).split(":")[:2])    # "karaoke:<song>" (the queue entry left off)
        if key != self._groove_key:
            self._groove_key, self._groove_acc = key, [0.0, 0]
            if key is not None and key in self._groove_songs:
                self._groove, self._groove_t = self._groove_songs[key], now_s
        return key

    def _accent_fit(self) -> Optional[dict[str, float]]:
        """lights.programs.accent_fit for the feel's accents style, read at the music's groove (``_groove``: the
        direction's groove, the DSP's rhythmic drive x how sure the beat clock is, averaged over GROOVE_TAU_S): a song
        that drives hard draws beat scenes; one that doesn't, the scenes that move on bars and phrases."""
        af = (self.lights_cfg["programs"].get("accent_fit") or {}).get(self.vs.get("accents"))
        if not af:
            return None
        g0, g1 = self.lights_cfg["programs"].get("accent_groove") or (0.0, 1.0)
        g = _c01((self._groove - g0) / (g1 - g0))         # the groove read as none .. as full (accent_groove)
        return {k: lo + (hi - lo) * g for k, (lo, hi) in af.items()}

    def _transition_gesture(self, tr: Mapping[str, Any], gids: list[str], at_s: float, now_s: float) -> None:
        """The drawn light transition's ``gesture`` (light_transitions.yaml: every head flies up, a strobe, a sweep),
        started on each changing group it fits, from its before_beats ahead of the line ``at_s`` to its after_beats
        past it."""
        t = self.light_scenes.transitions.get(tr.get("name")) if isinstance(tr, Mapping) else None
        g = t.get("gesture") if isinstance(t, dict) else None
        if not g:
            return
        beat = self._beat_s(now_s)
        self._fx_play(lscenes.gesture_name(tr["name"]), gids, at_s - g["before_beats"] * beat,
                      at_s + g["after_beats"] * beat, now_s, at_s, "the change of scene")

    def _beat_s(self, now_s: float) -> float:
        grid = self._grid(now_s)
        return grid.beat_s if grid.has_grid and grid.beat_s else 0.5

    def _move_accents(self, gids: list[str], at_s: float, now_s: float) -> None:
        """The pending move's accents (moves.yaml lights.accents): each effect at its at_beats from the line, for
        its own length, on each changing group it fits."""
        mv = self._move_apply
        li = (mv["move"].get("lights") or {}) if mv else {}
        beat = self._beat_s(now_s)
        for a in li.get("accents") or ():
            fx = self.light_scenes.effects.get(a["effect"])
            if fx is None or fx["length"] == lscenes.LENGTH_WHILE:
                continue
            (k, n), = fx["length"].items()
            dur = float(n) * (self._grid(now_s).bar_s or 4 * beat if k == "bars" else beat if k == "beats" else 1.0)
            start = at_s + a["at_beats"] * beat
            self._fx_play(a["effect"], gids, start, start + dur, now_s, at_s, f"the move ({mv['name']})")

    def _fx_play(self, name: str, gids: list[str], start_s: float, until_s: float, now_s: float, line_s: float,
                 why: str) -> None:
        """Commission the effect ``name`` on each of ``gids`` it fits, from ``start_s`` (never before now) to
        ``until_s``: a transition's gesture, a move's accent. Never under House, Low or Keep; a strobing one only
        where strobes may fire at ``line_s`` (``_strobe_ok``; it shares that moment's token). An effect already
        commissioned on a group (a re-announced change) moves with the line."""
        fx = self.light_scenes.effects.get(name)
        if fx is None or self.house or self.low or self.keep_until is not None:
            return
        if name in self._strobe_fx():
            if not self._strobe_ok(now_s, line_s):
                return
            self._strobe_spend(now_s, line_s, "transition")
        beat = self._beat_s(now_s)
        start = max(now_s, start_s)
        for gid in gids:
            grp = self._groups.get(gid)
            if grp is None or grp.get("follows") or not self.light_scenes.plays_on(fx, grp):
                continue
            runs = self._fx.setdefault(gid, [])
            old = next((r for r in runs if r["name"] == name and r["until_ms"] is not None
                        and r["until_ms"] > now_s * 1000.0), None)
            if old is not None:
                old["at_ms"], old["until_ms"] = round(start * 1000.0, 1), round(until_s * 1000.0, 1)
                self._lp_rev += 1
                continue
            self._fx_n += 1
            run: contract.LightEffectRun = {
                "id": f"fx:{self._fx_n}", "name": name, "label": fx["label"], "at_ms": round(start * 1000.0, 1),
                "until_ms": round(until_s * 1000.0, 1), "strength": 1.0, "why": why}
            self._fx_meta[run["id"]] = {"phase": None, "moment": None, "out_s": float(fx["fade"]["out_beats"]) * beat}
            runs.append(run)
            self._fx_log.append({"group": gid, **run})
            self._lp_rev += 1
            self._log_event("light_effect", {"group": gid, "run": dict(run), "trigger": "transition", "bar": None})

    # -- line-ups: which parts play (owner, 27 Nov; docs/GIGBAR_RIG.md §1.4) ----------------------------------------
    def _drive(self) -> float:
        """The music's drive for a line-up, 0..1: its directed energy and its groove (read between the accent_groove
        marks) in equal parts. A karaoke song's energy is its own range; the groove tells one song from another."""
        return self._drive_at(None)

    def _drive_at(self, level: Optional[float]) -> float:
        """``_drive`` for a section whose level in the song is known ahead (songplan.py): that level stands in for the
        energy being directed now, which describes the section that is ending."""
        d = self.direction or {}
        g0, g1 = self.lights_cfg["programs"].get("accent_groove") or (0.0, 1.0)
        g = _c01((self._groove - g0) / (g1 - g0))
        # the feel's least (vibes.yaml drive_floor; owner, 4 Dec: "party piano should be a real party": a piano has
        # no drum groove, so its drive stopped at 0.5 and the derbies, strobes and haze never came)
        vs = self.vs if isinstance(self.vs, dict) else {}
        least = _c01(_num(vs.get("drive_floor"), 0.0) or 0.0)
        if level is None:
            return max(least, 0.5 * _c01(_num(d.get("energy"), 0.5) or 0.5) + 0.5 * g)
        k = _c01(self._prog("drive_level", DRIVE_LEVEL))  # the song's own arc sizes its line-ups; the groove adds
        return max(least, k * _c01(level) + (1.0 - k) * g)

    def _mem_key(self, into: Optional[str]) -> Optional[str]:
        """The lights' memory of a section: by its letter and its kind (an instrumental break and the outro share a
        letter and are not the same look)."""
        return f"{self._sec_letter}:{into}" if self._sec_letter else None

    def _prog(self, key: str, default: float) -> float:
        """One of lights.programs' optional numbers (light_scenes.PROGRAMS_OPTIONAL), else the director's own."""
        v = _num(self.lights_cfg["programs"].get(key))
        return float(v) if v is not None else default

    def _lineup_for(self, look_id: str, reason: str, by: str, now_s: float) -> Optional[str]:
        """The line-up a look change brings (light_scenes.pick_lineup), drawn once per change: by the section it goes
        into (a lyric plan's kind) and the music's drive, never the one playing while another fits. A change that
        isn't the music's own or a person's Next (a moment, the room) keeps the one playing."""
        lus = lscenes.present_lineups(self.lights_cfg.get("lineups") or {}, getattr(self, "_groups", None) or {})
        if lus and not (isinstance(self.vs, dict) and self.vs.get("strobe")):
            # a group that needs_strobe (the bars' strobe LEDs: owner, 4 Dec, "for proper party effects") rests in
            # a feel with strobe off
            lus = lscenes.lineups_without(lus, [g for g, e in (self.lights_cfg.get("groups") or {}).items()
                                                if isinstance(e, dict) and e.get("needs_strobe")])
        if lus and self._brief() is not None:
            # the song's idiom holds some kinds of light back (idioms.yaml groups): a line-up that plays only those
            # would leave the section with nobody playing (a hushed chorus smaller than its verse), and one that
            # plays any of them isn't this song's. Those that play only what the idiom lets play; else all of them
            ok = {n: e for n, e in lus.items() if not any(self._idiom_rests(g) for g in e["plays"])}
            lus = ok or lus
        if not lus:
            return None
        key = (look_id, reason, by)
        if self._lineup_next is not None and self._lineup_next[0] == key:
            return self._lineup_next[1]
        if reason not in STRUCTURE_REASONS and reason not in ("dwell", "next", "feel"):
            return self._lineup
        if reason == "dwell" and self._sec_kind is not None and self._lineup is not None:
            return self._lineup                           # a song laid out ahead: its sections change the line-up,
                                                          # a timed change inside one keeps it (the arc holds)
        sec = reason in ("section", "repeat")
        into = self._sec_kinds[1] if sec else None
        draw_into = into
        if into == "instrumental" and self._sec_class() in ("chorus", "peak"):
            draw_into = "chorus"                          # a solo as big as a chorus plays like one (eval 27 Nov: a
                                                          # guitar solo at 0.9 got the derbies and laser alone)
        level = self._sec_level if sec else None
        if reason == "track" and level is None and self._karaoke_np() is not None:
            level = self._karaoke_energy(TRACK_LEVEL_AHEAD_S)   # the new song's own opening, not the energy left
                                                                # over from the last one (27 Nov: 0.09 -> spots alone)
        drive = self._drive_at(level)
        # A section that comes round again (its letter: every chorus is one) brings its line-up back, so the chorus
        # looks like the chorus; once the song's level for it has risen by grow_step it takes a bigger one that keeps
        # every part it had. The song's big section draws its own (everything).
        mem = self._light_mem.get(self._mem_key(into)) if sec and self._sec_letter else None
        how, name = "drawn", None
        try:
            step = self._prog("grow_step", GROW_STEP)
            fallen = mem is not None and level is not None and mem.get("level") is not None \
                and mem["level"] - level >= step          # it has dropped back since: drawn afresh for what it is now
            if mem is not None and mem.get("lineup") in lus and into not in BIG_SECTIONS and not fallen:
                grown = level is not None and mem.get("level") is not None and level - mem["level"] >= step
                if grown:
                    name = lscenes.pick_lineup(lus, draw_into, drive, self._fx_rng,
                                               over=set(lus[mem["lineup"]]["plays"]))
                    how = "grown" if name is not None else how
                if name is None:
                    name, how = mem["lineup"], "recalled"
            if name is None:
                name = lscenes.pick_lineup(lus, draw_into, drive, self._fx_rng, avoid=self._lineup,
                                           fullest=draw_into in BIG_SECTIONS)   # the high point: the full rig it may
        except Exception:                                 # a broken catalogue never fails the tick
            log.exception("line-ups: pick failed")
            name = None
        self._lineup_next = (key, name)
        self._lineup_how = how                            # recalled: the section's memory keeps the level it was set at
        if name is not None:
            self._log_event("lineup", {"lineup": name, "plays": list(lus[name]["plays"]), "into": into,
                                       "drive": round(drive, 3), "level": level, "letter": self._sec_letter if sec
                                       else None, "how": how, "reason": reason})
        return name

    def _arrive(self, at_s: float, grid: Grid) -> None:
        """A section that is a lift (the brief: bigger than the one before, and the music arrives at it) gets its
        wind-up and landing (phrasing.py), published in the look as ``arrival`` for the look engine. Every real lift
        gets one, sized by how much bigger the section is: it is the song's phrasing, not a flourish."""
        sb, b = self._sec_brief, self._brief()
        if not sb or b is None or sb.get("size") is None:
            return
        bc = self.cfg["brief"]
        rise = float(sb["size"]) - float(self._sec_size if self._sec_size is not None else sb["size"])
        kind = sb.get("arrive") if sb.get("arrive") in idiommod.ARRIVE else "none"
        if rise <= 0.0:
            return                                        # down, or level: a change, not a lift
        if kind != "none":
            amount = _c01(0.6 + rise)                     # the brief named it: a real arrival, bigger with the rise
        elif rise >= float(bc["lift_min"]):
            kind = b["entry"]["arrive"]                   # a lift the brief didn't name: the idiom's way,
            amount = _c01(rise / 0.5)                     # by its size (half the song's range is a full one)
        else:
            return
        self._arrival_set(at_s, kind, b["entry"], amount, grid, rise=round(rise, 3), into=sb.get("brief_kind"))

    def _arrival_set(self, at_s: float, kind: str, entry: Mapping[str, Any], amount: float, grid: Grid,
                     wind_s: Optional[float] = None, **said: Any) -> None:
        bc = self.cfg["brief"]
        bar = grid.bar_s or 2.0
        self._arrival = {"at_s": at_s, "kind": kind, "wind": round(float(entry["wind"]) * amount, 3),
                         "lift": round(float(entry["lift"]) * amount, 3),
                         "wind_s": round(float(bc["wind_bars"]) * bar if wind_s is None else wind_s, 3),
                         "settle_s": round(float(bc["settle_bars"]) * bar, 3), "beat_s": grid.beat_s or bar / 4.0}
        self._log_event("arrival", {**self._arrival, **said})

    def _arrive_heard(self, ev: Mapping[str, Any], at_s: float, now_s: float, grid: Grid) -> None:
        """With no brief (music nobody laid out ahead: the room mic, a stream) a narrative can't be planned, so a
        lift is only what is heard coming (owner, 27 Nov: "the a.d. needs to degrade gracefully to emergent audio
        cues"): a section predicted while the music builds (structure's build phase) gets the same wind-up and
        landing, sized by how far the build has got and as long as the warning allows. An armed drop keeps the
        build grammar's own dip and hit."""
        bc = self.cfg["brief"]
        if not bc["enabled"] or self._armed is not None or not ev.get("predicted") or at_s - now_s < 1.0:
            return
        if self._phase_eff(now_s) != "build":
            return
        bp = self._build_progress()
        if bp < float(bc["heard_min"]):
            return
        self._arrival_set(at_s, idiommod.OPEN["arrive"], idiommod.OPEN, _c01(0.4 + 0.6 * bp), grid,
                          wind_s=min(float(bc["wind_bars"]) * (grid.bar_s or 2.0), at_s - now_s),
                          heard=True, build_progress=round(bp, 3))

    def _moments_tick(self, now_s: float, grid: Grid) -> None:
        """The karaoke song's moments (moments.py; config/live/moments.yaml): chosen once a song by its idiom, then
        each handed to the look engine lead_s ahead, as an envelope (LookData.moments), a unison hit known ahead and
        the running scene's drop flash, as its kind's recipe says. Nothing under House lights or Lights low, or with
        no karaoke song."""
        np_ = self._karaoke_np()
        if np_ is None and self._mom_song is not None:
            # the song has gone (ended, or the player stopped): an ending that has started stays down through the
            # gap with the screens, until the next look lands (_dip_back), never past dark_max_s
            ended = [e for e in self._mom_env or () if e.get("kind") == phrasing.OUT
                     and float(e["at_ms"]) / 1000.0 - float(e.get("fade_ms") or 0.0) / 1000.0 <= now_s]
            if ended and self._mom_hold is None:
                dm = float(self.cfg["track_transitions"]["gap"]["dark_max_s"])
                self._mom_hold = {"env": dict(ended[0], at_ms=round(now_s * 1000.0, 1), fade_ms=0.0, key="ending"),
                                  "until": now_s + dm}
                self._log_event("song_end", {"held": "the song's ending", "until_s": round(dm, 1)})
        if np_ is None or self.house or self.low or not self.pal_on:
            self._mom_env = []
            if np_ is None:
                self._mom_song = None
            return
        key = str(np_.get("key"))
        bf = self._brief()
        idiom = bf.get("idiom") if bf else None
        beat = _num(np_.get("moments_beat_s")) or (grid.beat_s if grid.has_grid and grid.beat_s else 0.5)
        if key != self._mom_song and self._mom_hold is not None:
            self._dip_back(now_s, "the next song")
        if key != self._mom_song:
            ms = np_.get("moments")
            if not ms:
                self._mom_env = []
                return                                    # not read yet: chosen once they are
            self._mom_song, self._mom_done = key, set()
            self._mom_chosen = momentsmod.choose(ms, idiom, beat, self._smom_cfg)
            self._log_event("song_moments", {"song": np_.get("title"), "idiom": idiom, "found": len(ms),
                                             "chosen": [{k: m.get(k) for k in ("t", "end", "kind", "style", "salience")}
                                                        for m in self._mom_chosen]})
        pos = _num(np_.get("pos_s"))
        if pos is None or not self._mom_chosen:
            self._mom_env = []
            return
        got = momentsmod.perform(self._mom_chosen, pos, now_s, beat, self._smom_cfg, idiom)
        self._mom_env = got["envelopes"]
        for e in got["envelopes"]:
            k = str(e.get("key"))
            if k in self._mom_done:
                continue
            self._mom_done.add(k)
            m = next((x for x in self._mom_chosen if f"{x.get('kind')}:{x.get('n')}" == k), {})
            self._log_event("song_moment", {"key": k, "kind": m.get("kind"), "style": m.get("style"),
                                            "salience": m.get("salience"), "envelope": e.get("kind"),
                                            "at_s": round(float(e["at_ms"]) / 1000.0, 3),
                                            "ahead_s": round(float(e["at_ms"]) / 1000.0 - now_s, 3), "why": m.get("why")})
            for t0, t1 in got["hits"]:
                if self._hit is None and self._hit_want is None and abs(t0 - float(e["at_ms"]) / 1000.0) < 0.05:
                    self._hit_want = (t0, t1, True)
            for fk, at in got["flashes"]:
                if fk == k:
                    self._ls_n += 1
                    self._ls_drop = {"id": f"moment:{self._ls_n}", "at_ms": round(at * 1000.0, 1), "strength": 1.0}

    def _arrival_view(self, now_s: float) -> Optional[dict]:
        a = self._arrival
        if a is None:
            return None
        if now_s > a["at_s"] + a["settle_s"] + 0.5:
            self._arrival = None
            return None
        return {"at_ms": round(a["at_s"] * 1000.0, 1), "kind": a["kind"], "wind": a["wind"], "lift": a["lift"],
                "wind_ms": round(a["wind_s"] * 1000.0, 1), "settle_ms": round(a["settle_s"] * 1000.0, 1),
                "beat_ms": round(a["beat_s"] * 1000.0, 1)}

    def _rests(self, gid: str) -> Optional[bool]:
        """Whether a light group rests under the line-up being applied (or playing): True / False for a group some
        line-up names, None for one no line-up governs (it always plays)."""
        if self._idiom_rests(gid):                        # the song's idiom holds it back (idioms.yaml groups)
            return True
        lus = lscenes.present_lineups(self.lights_cfg.get("lineups") or {}, getattr(self, "_groups", None) or {})
        name = self._lineup_apply if self._lineup_apply is not None else self._lineup
        if not lus or name not in lus or not any(gid in e["plays"] for e in lus.values()):
            return None
        return gid not in lus[name]["plays"]

    def _alone(self, gid: str) -> Optional[bool]:
        """Whether the line-up being applied (or playing) plays this light group and no other (a scene tagged
        ``alone``, written for a dark room, is drawn only then); None when no line-up governs it."""
        lus = lscenes.present_lineups(self.lights_cfg.get("lineups") or {}, getattr(self, "_groups", None) or {})
        name = self._lineup_apply if self._lineup_apply is not None else self._lineup
        if not lus or name not in lus:
            return None
        plays = {self._root(g) for g in lus[name]["plays"]}
        return plays == {self._root(gid)}

    def _move_for(self, look_id: str, reason: str, by: str, now_s: float, at_s: float) -> Optional[dict]:
        """The move for a look change (moves.Moves.pick), drawn once per change (a re-announced one keeps it): by the
        look's reason, the section boundary it crosses (a lyric plan's kinds), and the music (the transitions' own
        tag rule). A big move needs a big moment left (peak_tokens_per_hour) and spends it; a move whose lights part
        names something this catalogue doesn't have, or a strobe where none may fire, is left out."""
        key = (look_id, reason, by)
        if self._move is not None and self._move["key"] == key:
            return self._move
        self._move = None
        if not self.moves.moves or not self.pal_on:
            return None
        frm, into = self._sec_kinds if reason in ("section", "repeat") else (None, None)
        strobes = self._strobe_fx()
        strobe_ok = self._strobe_ok(now_s, at_s)
        dz = self.cfg["design"]
        paced = reason in FLOURISH_REASONS
        # held back: a move with a gesture is left out of this draw (a big move goes through whatever the count)
        bf = self._brief()
        per_song = float(bf["entry"]["flourishes"]) + 1.0 if bf is not None else dz["flourish_per_song"]
        tight = flourish_held(reason, self._fl_n, self._fl_since, per_song, dz["flourish_gap"],
                              self._karaoke_np() is not None)

        def flourish(m: dict) -> bool:
            tr = (m.get("lights") or {}).get("transition")
            return tr is not None and bool((self.light_scenes.transitions.get(tr) or {}).get("gesture"))

        def usable(m: dict) -> bool:
            if tight and m["size"] != "big" and flourish(m):
                return False
            li = m.get("lights") or {}
            names = [a["effect"] for a in li.get("accents") or ()]
            tr = li.get("transition")
            if bf is not None and not idiommod.transition_ok(bf["entry"], tr):
                return False                              # not this song's way across (idioms.yaml transitions)
            if bf is not None and int(bf["entry"]["flourishes"]) == 0 and m["size"] != "big" and flourish(m):
                return False
            if tr is not None:
                if tr not in self.light_scenes.transitions:
                    return False
                if self.light_scenes.transitions[tr].get("gesture"):
                    names.append(lscenes.gesture_name(tr))
            if any(n not in self.light_scenes.effects for n in names):
                return False
            return strobe_ok or not any(n in strobes for n in names)

        try:
            got = self.moves.pick(reason, into, frm, self._fx_rng, big_ok=self._tokens_left(self.vs, now_s)[1] > 0,
                                  weight=lambda t: self.light_scenes._tag_weight(dict(t), self.direction,
                                                                                 transition=True),
                                  usable=usable)
        except Exception:                                 # a broken catalogue never fails the tick
            log.exception("moves: pick failed")
            got = None
        if got is None:
            if paced:
                self._fl_since += 1
            return None
        name, why = got
        m = self.moves.moves[name]
        if paced:
            if flourish(m):
                self._fl_n, self._fl_since = self._fl_n + 1, 0
            else:
                self._fl_since += 1
        if m["size"] == "big" and not self._moment_paid(at_s):
            self._tokens.append(now_s)
            self._strobe_paid = at_s                      # its own strobes are part of this one moment
            n, left = self._tokens_left(self.vs, now_s)
            self._log_event("token", {"decision": "spent", "on": "move", "move": name, "left": left, "per_hour": n})
        self._move = {"key": key, "name": name, "why": why, "move": m}
        self._log_event("move", {"move": name, "why": why, "reason": reason, "from": frm, "into": into,
                                 "size": m["size"], "at_ms": round(at_s * 1000.0, 1)})
        return self._move

    def _commit_programs(self, got: tuple[dict, list[str]], now_s: float) -> None:
        """The programs show from now on (their at_ms); ``light_scene`` (compat) is the scene group's."""
        progs, picked = got
        self._lp = progs
        self._lp_rev += 1
        sg = self._scene_group()
        p = progs.get(sg)
        if sg in picked and p is not None:
            was = self.light_scene
            if p["scene"] is None:                        # no scenes: show.yaml's looks.layers
                if was is not None:
                    self._log_event("light_scene", {"scene": None, "was": was, "why": "no light scenes"})
                self.light_scene, self.light_scene_why = None, None
            else:
                self.light_scene, self.light_scene_why, self._ls_at = p["scene"], p["why"], now_s
                self._ls_reason = "first"
                self._ls_stats["picks"] += 1
                d = self.direction or {}
                self._log_event("light_scene", {"scene": p["scene"], "was": was, "why": p["why"],
                                                "reason": p["reason"], "weights": dict(p["weights"]),
                                                "direction": {k: d.get(k) for k in ("energy", "moods", "genre",
                                                                                    "valence", "organic", "density")}})
        self._log_event("light_program", {
            "groups": {gid: {"scene": progs[gid]["scene"], "why": progs[gid]["why"],
                             "transition": progs[gid]["transition"]["name"], "at_ms": progs[gid]["at_ms"]}
                       for gid in picked if gid in progs},
            "flow": {k: self._flow.get(k) for k in ("id", "dir", "source")}})

    def _announce_programs(self, ev: dict, now_s: float, reason: str, by: str, at_s: float,
                           transition: Optional[dict], section: Optional[dict]) -> None:
        """A look change is announced: its programs are picked now and published ahead (LookData.light_programs, at
        its at_ms), so every output switches with the screens at its own photon time (docs/LIGHTS.md §7.3). A
        re-announced change keeps its picks and moves their at_ms. The event gets ``flow_id`` and, for a sweep,
        ``sweep_beats``."""
        look_id = ev.get("look_id")
        nxt = self._lp_next
        if self.pal_on:
            at_ms = round(at_s * 1000.0, 1)
            if nxt is not None and (nxt["look_id"], nxt["reason"], nxt["by"]) == (look_id, reason, by):
                for p in nxt["programs"].values():
                    tr = {**p["transition"], "at_ms": at_ms}
                    if tr["params"].get("in_at_ms") is not None:
                        tr["params"] = {**tr["params"], "in_at_ms": at_ms}
                    p["at_ms"], p["transition"] = at_ms, tr
            else:
                track = (section or {}).get("transition") if reason == "track" else None
                got = self._pick_programs(reason, now_s, human=by == "human", at_s=at_s, transition=transition,
                                          track=track if isinstance(track, dict) else None)
                self._lp_next = {"look_id": look_id, "reason": reason, "by": by, "programs": got[0],
                                 "picked": got[1]} if got is not None else None
            self._lp_rev += 1
        ev["flow_id"] = int(self._flow["id"])
        progs = (self._lp_next or {}).get("programs") or {}
        sw = next((p["transition"]["params"].get("wave_beats") for p in progs.values()
                   if p["transition"]["kind"] == "sweep"), None)
        if sw:
            ev["sweep_beats"] = float(sw)

    def _land_programs(self, pd: dict, now_s: float) -> None:
        """The look change lands: the programs announced with it show; none announced (nothing fitted then): a pick
        now, as before."""
        nxt, self._lp_next = self._lp_next, None
        if nxt is not None and nxt["look_id"] == f"L{self.look_n}":
            self._commit_programs((nxt["programs"], nxt["picked"]), now_s)
        else:
            self._pick_light_scene(pd["reason"], now_s, human=pd["by"] == "human")

    def _light_transition(self, look_tr: Any, at_s: float, track: Optional[dict] = None
                          ) -> contract.LightTransitionRun:
        """The groups' transition for a change at ``at_s``: the screens' own decision mapped to light kinds (a look's
        cut -> cut | dark_move, a crossfade -> crossfade | sweep; a song change's fade-dark -> fade_dark), picked among
        them by the feel's transition_style and the flow; a crossfade or sweep takes the look's beats and seconds.
        No transition of those kinds in the catalogue: the first kind, with the look's numbers."""
        lt = look_tr if isinstance(look_tr, dict) else {}
        src = track if isinstance(track, dict) else lt
        kinds = LIGHT_KINDS_FOR.get(src.get("style")) or LIGHT_KINDS_FOR["crossfade"]
        mv = self._move_apply                             # the move's own way across for the lights (moves.py)
        name = ((mv["move"].get("lights") or {}).get("transition") if mv else None) if track is None else None
        if name is not None and name not in self.light_scenes.transitions:
            name = None
        if name is None:
            try:
                # the lights' own way across is a plain one while there are moves: a gesture is a move's to give,
                # and the design paces those (a "plain" move, or one held back, must not draw one here instead)
                name = self.light_scenes.pick_transition(kinds, (self.direction or {}).get("transition_style"),
                                                         self.direction, self._flow, self._fx_rng,
                                                         gestures=not self.moves.moves)
            except Exception:                             # a broken catalogue never fails the tick
                log.exception("light transitions: pick failed")
                name = None
        bf = self._brief() if track is None else None
        if bf is not None and (name is None or not idiommod.transition_ok(bf["entry"], name)):
            # the song's own ways across (idioms.yaml), the plain ones: into a lift a cut (the wind-up and the
            # landing are phrasing.py's), else the first that is a kind this change can be
            ok = [n for n in bf["entry"]["transitions"] or () if n in self.light_scenes.transitions
                  and not self.light_scenes.transitions[n].get("gesture")]
            lift = self._arrival is not None and abs(self._arrival["at_s"] - at_s) < 0.5 \
                and self._arrival["kind"] in idiommod.LANDS
            want = LIFT_KINDS if lift else kinds
            first = sorted((n for n in ok if self.light_scenes.transitions[n]["kind"] in want),
                           key=lambda n: want.index(self.light_scenes.transitions[n]["kind"]))
            name = (first or ok or [name])[0]
        e = self.light_scenes.transitions.get(name) if name else None
        kind = e["kind"] if e else kinds[0]
        at_ms = round(at_s * 1000.0, 1)
        params: dict[str, Any] = {k: (e or {}).get(k) for k in ("beats", "seconds", "out_s", "in_s", "wave_beats")}
        params["dark_move"] = bool((e or {}).get("dark_move", False))
        if kind in LIGHT_KINDS_FOR["crossfade"] and (src.get("beats") is not None or src.get("seconds") is not None):
            params["beats"] = _num(src.get("beats"))
            params["seconds"] = _num(src.get("seconds"))
        for k in ("out_s", "in_s"):
            if _num(src.get(k)) is not None:
                params[k] = float(src[k])
        params["in_at_ms"] = at_ms if kind == "fade_dark" else None
        return {"name": name or kind, "kind": kind, "params": params, "at_ms": at_ms}

    # -- light groups --------------------------------------------------------------------------------------------------
    def _groups_refresh(self) -> None:
        """light_scenes.group_members against the registry (ctx.rig) and the room's space, when either or show.yaml's
        lights changed (cached: the same membership the look engine computes)."""
        rig = self._rig_seen if isinstance(self._rig_seen, dict) else None
        sp, view = self._space_now()
        key = (id(rig), (rig or {}).get("revision"), self._lights_gen, (view or {}).get("revision"))
        if key == self._groups_key:
            return
        self._groups_key = key
        self._groups_rig = rig                            # held, so its id names it while it is the key
        spatial = None
        if sp is not None and view is not None:
            try:
                spatial = sp.spatial_fn(view)
            except Exception:                             # the space's own bug: no sides or heights
                log.debug("light groups: space.spatial_fn failed", exc_info=True)
        probs: list[str] = []
        try:
            groups = lscenes.group_members(self.lights_cfg["groups"], rig, lamps=self.lamps_cfg, spatial=spatial,
                                           problems=probs, appliances=self.lights_cfg.get("appliances"))
        except Exception as e:                            # never fail the tick: every light in "*"
            log.exception("light groups: group_members failed")
            probs.append(f"light groups: {type(e).__name__}: {e}")
            groups = lscenes.group_members({}, rig, lamps=self.lamps_cfg)
        before = {g: i["members"] for g, i in self._groups.items()}
        self._groups, self._groups_problems = groups, probs
        if before != {g: i["members"] for g, i in groups.items()}:
            self._lp_rev += 1
            self._log_event("light_groups", {"groups": {g: list(i["members"]) for g, i in groups.items()},
                                             "problems": probs})

    def _scene_group(self) -> str:
        sg = self.lights_cfg["scene_group"]
        return sg if sg in self._groups else lscenes.OTHER_GROUP

    def _root(self, gid: str) -> str:
        """The group whose program ``gid`` runs (its ``follows`` chain; parse_lights broke any loop)."""
        seen = {gid}
        while True:
            fo = (self._groups.get(gid) or {}).get("follows")
            if not fo or fo in seen or fo not in self._groups:
                return gid
            seen.add(fo)
            gid = fo

    def _group_live(self, gid: str) -> bool:
        """A group gets a program when it has lights (or a follower of it has), and the scene group always does."""
        g = self._groups.get(gid)
        if g is None:
            return False
        if self._has_lights(g) or gid == self._scene_group():
            return True
        return any(self._has_lights(o) and o.get("follows") and self._root(o["id"]) == gid
                   for o in self._groups.values())

    def _has_lights(self, g: dict) -> bool:
        """Lamps, or an appliance the room lets the director use now."""
        return bool(g["members"]) or any(a in self._apps_on for a in g.get("appliances") or ())

    def _lead_s(self) -> float:
        return max(LOOK_MIN_LEAD_S, self._ev_lead)

    def _next_line_s(self, now_s: float, grid: Optional[Grid] = None) -> float:
        """The first bar line the screens' lead allows (no grid: now + the lead): where an unannounced change lands."""
        grid = grid if grid is not None else self._grid(now_s)
        t0 = now_s + self._lead_s()
        return grid.next_line(t0, 1)[0] if grid.ok else t0

    # -- the lights' tick ------------------------------------------------------------------------------------------------
    def _lights_tick(self, now_s: float, grid: Grid, room: Any) -> None:
        """docs/LIGHTS.md §4, §7: the groups, a look change that never landed (its programs go), a group with no scene
        yet (picked), the effects, the flow and the glitterball; the room's say over the lights (its director.* rows:
        a change re-picks the groups it touches) and the appliances' sends."""
        self._groups_refresh()
        self._room_lights(now_s, room)
        nxt = self._lp_next
        if nxt is not None and (self.pending is None or nxt["look_id"] != f"L{self.look_n + 1}"):
            self._lp_next = None
            self._lp_rev += 1
            self._log_event("light_program", {"cancelled": nxt["look_id"], "why": "the look change didn't land"})
        if not self.pal_on:                               # neutral: hands off (the engine's compat path)
            if self._lp or self._fx:
                self._lp, self._fx = {}, {}
                self._fx_meta.clear()
                self._lp_rev += 1
            self._flow_dec.reset(now_s)
        else:
            if self.light_scenes.scenes:                  # none set yet, or it left the catalogue
                missing = {gid for gid, g in self._groups.items() if not g.get("follows") and self._group_live(gid)
                           and not (self._lp.get(gid) or {}).get("scene")}
                key = (self.light_scenes.revision, self._groups_key, self.look_n, self._ls_reason)
                if missing and key != self._lp_tried:
                    self._lp_tried = key
                    got = self._pick_programs(self._ls_reason, now_s, only=missing)
                    if got is not None:
                        self._commit_programs(got, now_s)
            gv = _num((self.direction or {}).get("groove"))
            self._groove_song(now_s, gv if grid.gate != "none" else None)   # (only while the beat clock hears one)
            if gv is not None:
                dt = 0.0 if self._groove_t is None else min(1.0, max(0.0, now_s - self._groove_t))
                self._groove = gv if self._groove_t is None else _ema(self._groove, gv, dt, GROOVE_TAU_S)
                self._groove_t = now_s
            self._moment_tick(now_s, grid)
            self._fx_tick(now_s, grid)
            self._flow_tick(now_s, grid)
            self._appliances_tick(now_s, room)
        self._flow_build(now_s, grid)
        self._atmos_tick(now_s, room)
        self._mirror_ball(now_s, grid, room)
        if self._lp_rev != self._lp_rev_pub:
            self._lp_rev_pub = self._lp_rev
            self._force_look = True                       # room.look goes at once with a new program or effect

    # -- light effects (docs/LIGHTS.md §6.3, §7.3) ----------------------------------------------------------------------
    def _light_event(self, kind: str, ev: dict, at_s: float, now_s: float, grid: Grid) -> None:
        """One of structure's events: the flow's (lights.flow.events), an effect trigger, and the blinds."""
        if not self.pal_on:
            return
        if kind in self.lights_cfg["flow"]["events"] and self._flow_heard(ev):
            self._flow_dec.event(kind, at_s, grid.bar_s if grid.has_grid else None)
        sk = ev.get("section_kind") if kind == "section_change" else None      # a karaoke song's lyric plan: first,
        if sk in ("chorus", "verse", "instrumental"):                          # so it wins the line
            self._fx_trigger(self._into_kind(ev) or sk, at_s, now_s, grid)
        if kind in contract.LIGHT_EFFECT_TRIGGERS:
            self._fx_trigger(kind, at_s, now_s, grid, strength=_num(ev.get("strength")))
        if kind in contract.TRACK_EVENT_KINDS:
            self._blinds_follow(ev)

    def _fx_trigger(self, trigger: str, at_s: float, now_s: float, grid: Grid, *, strength: Optional[float] = None,
                    bar: Optional[int] = None) -> None:
        """Fire an effect on each live leading group for ``trigger`` at its line ``at_s`` (Catalogue.pick_effect: its
        chance, its fit), at most lights.programs.effects_max at once and effect_gap_bars apart per group (a drop
        or the last chorus always may). Never while neutral, House, Low or Keep (owner, 17 Oct). One trigger a beat."""
        if not self.pal_on or self.house or self.low or self.keep_until is not None or not self.light_scenes.effects:
            return
        beat = grid.beat_s if grid.has_grid and grid.beat_s else 0.5
        bar_s = grid.bar_s if grid.has_grid and grid.bar_s else flowmod.NO_GRID_BAR_S
        if bar is None:
            last = self._fx_seen.get(trigger)
            if last is not None and abs(last - at_s) <= beat + 0.05:
                return
            self._fx_seen[trigger] = at_s
        pc = self.lights_cfg["programs"]
        now_ms = now_s * 1000.0
        strobes = self._strobe_fx()
        no_strobe = sorted(strobes) if strobes and not self._strobe_ok(now_s, at_s) else []
        # restraint across the room (27 Nov, at a peak: every group took "Fast chase" at once, on top of its scene:
        # "feels the music ... not a school disco"): one moment lights at most a couple of groups, each a different
        # effect, and only so many run in the room at once; the groups take turns being the one that gets it
        big = trigger in GAP_FREE_TRIGGERS
        per_moment = int(self._prog("effects_per_moment", FX_BIG_PER_MOMENT if big else FX_PER_MOMENT))
        room_max = int(self._prog("effects_room_max", FX_ROOM_MAX))
        room_now = sum(1 for rs in self._fx.values() for r in rs if r["until_ms"] is None or r["until_ms"] > now_ms)
        fired: list[str] = []
        order = list(self._groups.items())
        self._fx_rng.shuffle(order)
        for gid, g in order:
            if len(fired) >= per_moment or room_now + len(fired) >= room_max:
                break
            if g.get("follows") or not self._group_live(gid):
                continue
            if self._rests(gid) and trigger not in GAP_FREE_TRIGGERS:   # a resting part wakes only for a big moment
                continue
            runs = self._fx.setdefault(gid, [])
            active = [r for r in runs if r["until_ms"] is None or r["until_ms"] > now_ms]
            if len(active) >= int(pc["effects_max"]):
                continue
            last = self._fx_last.get(gid)
            if trigger not in GAP_FREE_TRIGGERS and last is not None and \
                    at_s - last < float(pc["effect_gap_bars"]) * bar_s - 1e-6:
                continue
            try:
                got = self.light_scenes.pick_effect(g, trigger, self.direction, self._flow, self._fx_rng,
                                                    running=[r["name"] for r in active] + no_strobe + fired, bar=bar)
            except Exception:                             # a broken catalogue never fails the tick
                log.exception("light effects: pick failed")
                got = None
            if got is None:
                continue
            name, why = got
            fx = self.light_scenes.effects[name]
            if name in strobes:
                self._strobe_spend(now_s, at_s, trigger)
            until = None
            if fx["length"] != lscenes.LENGTH_WHILE:
                (k, n), = fx["length"].items()
                until = at_s + float(n) * (bar_s if k == "bars" else beat if k == "beats" else 1.0)
            self._fx_n += 1
            run: contract.LightEffectRun = {
                "id": f"fx:{self._fx_n}", "name": name, "label": fx["label"], "at_ms": round(at_s * 1000.0, 1),
                "until_ms": round(until * 1000.0, 1) if until is not None else None,
                "strength": round(_c01(strength if strength is not None else 1.0), 3), "why": why}
            self._fx_meta[run["id"]] = {"phase": trigger if trigger in contract.SECTION_PHASES
                                        else self._phase_eff(now_s),
                                        "moment": self._moment if trigger in MOMENT_TRIGGERS else None,
                                        "out_s": float(fx["fade"]["out_beats"]) * beat}
            runs.append(run)
            fired.append(name)
            self._fx_last[gid] = at_s
            self._fx_log.append({"group": gid, **run})
            self._lp_rev += 1
            self._log_event("light_effect", {"group": gid, "run": dict(run), "trigger": trigger, "bar": bar})

    # -- the room's moment (contract.MOMENTS; owner, 26 Nov) ------------------------------------------------------------
    def _moment_now(self, now_s: float) -> str:
        """What is happening besides the music's shape, from what the room's players say (ctx.now_playing: karaoke,
        the Music page, Sonos) and, with none, whether the room has relaxed into silence."""
        np_ = _call(getattr(self.ctx, "now_playing", None))
        if isinstance(np_, dict) and np_.get("state") == "playing":
            pos = _num(np_.get("pos_s"))
            return "lead_in" if pos is not None and pos < 0.0 else "song"
        if isinstance(np_, dict) or self._relaxed or self._resting():   # paused, nothing sounding, or no song chosen
            waited = now_s - self._moment_since if self._moment in ("waiting", "lull") else 0.0
            return "lull" if waited >= float(self._moments_cfg["lull_after_s"]) or self._moment == "lull" \
                else "waiting"
        return "song"

    def _moment_energy(self, e: float, moment: Optional[str] = None) -> float:
        """``e`` held to the moment's own energy (show.yaml lights.moments.energy) while nothing plays. The pre-state
        is general (owner, 27 Nov: "it's not just for karaoke ... a selection among low-energy scenes [for screens
        and lighting] that the a.d. is choosing from"): the director directs a low energy, and every layer draws
        from its own catalogue against it; a mode's own scenes for the moment come first (Catalogue.pool_for)."""
        cap = _num((self._moments_cfg.get("energy") or {}).get(moment or self._moment))
        return min(e, cap) if cap is not None else e

    def _moment_favour(self) -> Optional[dict]:
        """The screens' side of a mode's own pre-state: while nothing plays, the renderer's scenes tagged for the
        moment (a scene's tags ``moments: [waiting]``, within the mode's own pool) take ``lights.moments.screen_share``
        of its draw (room.direction scene_favour). None in a song, with no share set, or with no feel: with no scene
        tagged so the renderer just draws at the moment's low energy."""
        share = _num(self._moments_cfg.get("screen_share"))
        if self._moment == "song" or not share or self._vibe_name is None:
            return None
        return {"tags": [f"moments:{self._moment}"], "share": _c01(share)}

    def _direction_now(self, moment: Optional[str] = None) -> Optional[dict]:
        """room.direction as the lights' draws read it: with the moment's energy already in (a moment's first pick
        comes before the direction is next published)."""
        d = self.direction
        if not isinstance(d, dict):
            return d
        e = _num(d.get("energy"))
        return d if e is None else {**d, "energy": self._moment_energy(e, moment)}

    def _moment_tick(self, now_s: float, grid: Grid) -> None:
        """A new moment: its effect trigger fires (``song_end`` too, as a song gives way to waiting), and every group
        whose scene isn't in the moment's pool gets one that is (light_scenes.Catalogue.pool_for)."""
        new = self._moment_now(now_s)
        old = self._moment
        if new == old:
            return
        if not (old == "waiting" and new == "lull"):         # the lull's wait counts from when the waiting began
            self._moment_since = now_s
        self._moment = new
        self._log_event("moment", {"from": old, "to": new})
        at = now_s + self._lead_s()
        if old == "song" and new == "waiting":
            self._fx_trigger("song_end", at, now_s, grid)
        if new in MOMENT_TRIGGERS:
            self._fx_trigger(new, at, now_s, grid)
        if not self.light_scenes.scenes:
            return
        if new in ("waiting", "lull") and old == "song" and self._vibe_name is not None and self.pending is None \
                and self.keep_until is None:
            # Nothing plays any more: one look change for every layer, at the moment's low energy, so the screens
            # go to their pre-state with the lights (their reason: the room went quiet). A change already pending
            # (the room relaxed on this tick) is that change.
            self._announce(now_s, "relax", "director", grid, at_s=at)
            return
        stale = {gid for gid, g in self._groups.items() if not g.get("follows") and self._group_live(gid)
                 and (self._lp.get(gid) or {}).get("scene") not in self.light_scenes.pool_for(g, self._light_tags, new)}
        if stale and self.keep_until is None:
            got = self._pick_programs("moment", now_s, only=stale)
            if got is not None:
                self._commit_programs(got, now_s)

    # -- the haze (atmosphere.py; owner, 26 Nov) ------------------------------------------------------------------------
    def _hazers(self) -> list[tuple[str, str]]:
        """[(fixture id, type)] of the fixtures lights.atmosphere.select takes (cached per rig view)."""
        rig = self._rig_seen if isinstance(self._rig_seen, dict) else None
        if self._air_hazers[0] is rig and rig is not None:
            return self._air_hazers[1]
        out: list[tuple[str, str]] = []
        if rig is not None:
            try:
                g = lscenes.group_members({"haze": {"select": self._air.cfg["select"]}}, rig)
                fx = rig.get("fixtures") or {}
                out = [(fid, str((fx.get(fid) or {}).get("type"))) for fid in g.get("haze", {}).get("members", [])]
            except Exception:                             # a bad selector never fails the tick: no hazers
                log.debug("atmosphere: hazers failed", exc_info=True)
        self._air_hazers = (rig, out)
        return out

    def haze_want(self) -> str:
        """A person's pick, else the feel's: its haze, or with haze_follows the level the music's held drive asks for,
        up to its haze (atmosphere.py, Following the music)."""
        if self.haze_pick is not None:
            return self.haze_pick
        vs = self.vs if isinstance(self.vs, dict) else {}
        w = vs.get("haze")
        w = w if w in contract.HAZE_LEVELS else "off"
        if vs.get("haze_follows") and w != "off":
            self._air_follow = atmod.follow_level(self._air_drive, w, self._air.cfg, self._air_follow)
            return self._air_follow
        return w

    def _hold_drive(self, now_s: float) -> None:
        """The music's drive (``_drive``) into its average over lights.atmosphere.follow_tau_s, once a tick."""
        try:
            d = float(self._drive())
        except Exception:                                 # no direction yet: nothing to hold
            return
        if self._air_drive is None or self._air_drive_at is None:
            self._air_drive, self._air_drive_at = d, now_s
            return
        dt = min(max(0.0, now_s - self._air_drive_at), 60.0)
        self._air_drive_at = now_s
        k = 1.0 - math.exp(-dt / max(1.0, float(self._air.cfg.get("follow_tau_s") or 120.0)))
        self._air_drive += (d - self._air_drive) * k

    def set_haze(self, level: Optional[str]) -> dict:
        """PUT /api/v1/haze: a person's level (contract.HAZE_LEVELS) until the mode changes; None: the feel's."""
        if level is not None and level not in contract.HAZE_LEVELS:
            raise ValueError(f"bad_request: level must be one of {', '.join(contract.HAZE_LEVELS)} or null")
        self.haze_pick = level
        had, self.haze_hand = self.haze_hand, None        # the newest choice wins: a level lets the by-hand output go
        self._air_next = 0.0                              # at the next tick
        if had is not None:
            self._air_save(force=True)
        self._log_event("nudge", {"nudge": "haze", "level": level})
        return self.haze_view()

    def set_haze_hand(self, output: Any) -> dict:
        """PUT /api/v1/haze {"output"}: the hazers' output by hand, 0..1 (0: clear air), whatever the mode asks, until
        it is let go (None) or a level is picked. Kept across mode changes and restarts (owner, 4 Dec: "in practice
        I'll set a global override")."""
        v = None if output is None else _num(output)
        if output is not None and (v is None or not 0.0 <= v <= 1.0):
            raise ValueError("bad_request: output is a number from 0 to 1, or null")
        self.haze_hand = v
        self._air_next = 0.0
        self._air_save(force=True)
        self._log_event("nudge", {"nudge": "haze_hand", "output": v})
        return self.haze_view()

    def set_haze_now(self, *, level: Any = None, ml_m3: Any = None, warm: Any = None) -> dict:
        """PUT /api/v1/haze/now: a person says what the room IS (the model's current haze, never the target: owner,
        26 Nov): ``level`` a contract.HAZE_LEVELS word or ``ml_m3``; ``warm`` false: the hazer was just switched on
        (nothing counted for lights.atmosphere.warmup_s), true: it is warm."""
        if level is None and ml_m3 is None and warm is None:
            raise ValueError("bad_request: say level, ml_m3 or warm")
        if level is not None or ml_m3 is not None:
            den = self._air.level_density(level) if level is not None else _num(ml_m3)
            if den is None or den < 0:
                raise ValueError("bad_request: level is off, light, medium or thick; ml_m3 a number from 0")
            self._air.set_now(den)
        if warm is not None:
            if not isinstance(warm, bool):
                raise ValueError("bad_request: warm is true or false")
            self._air.set_warming(0.0 if warm else float(self._air.cfg["warmup_s"]))
        self._air_next = 0.0
        self._air_save(force=True)
        self._log_event("nudge", {"nudge": "haze_now", "level": level, "ml_m3": ml_m3, "warm": warm})
        return self.haze_view()

    def set_haze_calibration(self, body: Any) -> dict:
        """PUT /api/v1/haze/calibration (the Light set-up page): {"light_ml_m3": x | "now" | null, "half_life_s": s |
        null}; only the keys sent change. ``"now"``: the current estimate is light (a person said "this looks right");
        null: back to the starting guess. Kept in the state dir (haze_calibration.json)."""
        if not isinstance(body, dict) or not body or any(k not in atmod.CAL_RANGES for k in body):
            raise ValueError('bad_request: say light_ml_m3 (a number, "now" or null) and/or half_life_s (seconds or '
                             'null)')
        cal = dict(self._air.cal)
        for k, v in body.items():
            if k == "light_ml_m3" and v == "now":
                v = round(self._air.density, 6)
                if v < atmod.CAL_RANGES[k][0]:
                    raise ValueError("bad_request: there's no haze in the room's estimate yet: let the hazer fill first")
            if v is not None:
                probs: list[str] = []
                got = atmod.parse_calibration({k: v}, probs)[k]
                if got is None:
                    lo, hi = atmod.CAL_RANGES[k]
                    raise ValueError(f"bad_request: {k} must be {lo:g}..{hi:g} or null")
                v = got
            cal[k] = v
        self._air.calibrate(cal)
        self._air_next = 0.0
        self._air_cal_save()
        self._log_event("nudge", {"nudge": "haze_calibration", **cal})
        return self.haze_view()

    def _air_cal_load(self) -> None:
        if self._air_cal_path is None:
            return
        try:
            got = json.loads(self._air_cal_path.read_text())
        except (OSError, ValueError):
            return
        probs: list[str] = []
        self._air.calibrate(atmod.parse_calibration(got, probs))
        for p in probs:
            log.warning("atmosphere: %s", p)

    def _air_cal_save(self) -> None:
        if self._air_cal_path is None:
            return
        cal = {k: v for k, v in self._air.cal.items() if v is not None}
        try:
            if not cal:
                self._air_cal_path.unlink(missing_ok=True)
                return
            self._air_cal_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            tmp = self._air_cal_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(cal))
            os.replace(tmp, self._air_cal_path)
        except OSError:
            log.warning("atmosphere: the calibration wasn't saved", exc_info=True)

    def _air_load(self) -> None:
        if self._air_path is None:
            return
        try:
            got = json.loads(self._air_path.read_text())
        except (OSError, ValueError):
            return
        if self._air.load(got, time.time()):
            log.info("atmosphere: the haze estimate from before the restart: %.4f ml/m3", self._air.density)
        hand = _num(got.get("by_hand")) if isinstance(got, dict) else None
        if hand is not None and 0.0 <= hand <= 1.0:
            self.haze_hand = hand
            log.info("atmosphere: the hazer is by hand at %.0f%% (set before the restart)", hand * 100.0)

    def _air_save(self, force: bool = False) -> None:
        """The estimate to atmosphere.json every 10 s while there is any haze (and once as it reaches 0)."""
        now = self._mono()
        if self._air_path is None or (not force and now - self._air_saved < 10.0):
            return
        self._air_saved = now
        try:
            self._air_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            tmp = self._air_path.with_suffix(".tmp")
            tmp.write_text(json.dumps({**self._air.dump(time.time()), "by_hand": self.haze_hand}))
            os.replace(tmp, self._air_path)
        except OSError:
            log.debug("atmosphere: save failed", exc_info=True)

    def haze_view(self) -> dict:
        vs = self.vs if isinstance(self.vs, dict) else {}
        return {**self._air.view(), "by_hand": self.haze_hand, "pick": self.haze_pick, "feel": vs.get("haze") or "off",
                "hazers": [fid for fid, _ in self._hazers()],    # their fixture ids (the Lights page's Hazer tile)
                "follows": bool(vs.get("haze_follows")),
                "drive_held": None if self._air_drive is None else round(self._air_drive, 3),
                "follow_drive": dict(self._air.cfg.get("follow_drive") or {})}

    def _atmos_tick(self, now_s: float, room: Any = None) -> None:
        if now_s < self._air_next:
            return
        self._air_next = now_s + 1.0
        self._hold_drive(now_s)
        _, view = self._space_now()
        sock = self._air.cfg.get("power")
        m = ((room.get("members") or {}).get(sock) if isinstance(room, dict) and sock else None)
        b = m.get("believed") if isinstance(m, dict) else None
        live = self._air.set_power(None if not sock or b not in ("on", "off") else b == "on")
        try:
            # socket off: as if there were no hazer (nothing counted, nothing sent: the fixture's pin holds Haze 0)
            self._air.step(now_s, self.haze_want(), self._hazers() if live else [], (view or {}).get("room"),
                           by_hand=self.haze_hand)
            if not live:
                self._air.why = f"the hazer's socket is off ({sock}): its mode switches it on"
        except Exception:                                 # the model's own bug: the hazers go to 0
            log.exception("atmosphere: step failed")
            self._air.channels = {}
        fn = getattr(self.ctx, "set_atmosphere", None)
        if callable(fn):
            fn(dict(self._air.channels))
        self._air_save()

    # -- strobes: allowed by the feel, paid from its big moments (owner, 26 Nov) ---------------------------------------
    def _strobe_fx(self) -> set[str]:
        """The catalogue's effects that strobe: a shutter layer, or an appliance's shutter set to strobe."""
        out = set()
        for n, fx in (self.light_scenes.effects or {}).items():
            lays = fx.get("layers") or []
            apps = fx.get("appliances") if isinstance(fx.get("appliances"), dict) else {}
            if any(isinstance(l, dict) and "shutter" in (l.get("kind"), l.get("attr")) for l in lays) \
                    or apps.get("shutter") == "strobe":
                out.add(n)
        return out

    def _moment_paid(self, at_s: float) -> bool:
        """A token is already spent (or reserved, at a drop line) for the moment at ``at_s``."""
        a = self._armed
        return any(x is not None and abs(at_s - x) <= STROBE_MOMENT_S
                   for x in (self._strobe_paid, self._tokens[-1] if self._tokens else None,
                             a.get("at_s") if isinstance(a, dict) else None))

    def _strobe_ok(self, now_s: float, at_s: float) -> bool:
        """A strobe may fire at ``at_s`` while the feel allows strobes (``strobe``) and, when the feel has a budget
        (peak_tokens_per_hour), it is a big moment: one just paid for (a token spent within STROBE_MOMENT_S: the
        drop's own, or another group's strobe on the same line), or one a token is left for."""
        vs = self.vs
        if not isinstance(vs, dict) or not vs.get("strobe"):
            return False
        n, left = self._tokens_left(vs, now_s)
        return n == 0 or self._moment_paid(at_s) or left > 0        # no budget set: the effect gaps alone limit it

    def _strobe_spend(self, now_s: float, at_s: float, trigger: str) -> None:
        if self._tokens_left(self.vs, now_s)[0] == 0:
            return
        if self._moment_paid(at_s):                       # the drop's token, or this line's first strobe
            self._strobe_paid = at_s
            return
        self._tokens.append(now_s)
        self._strobe_paid = at_s
        n, left = self._tokens_left(self.vs, now_s)
        self._log_event("token", {"decision": "spent", "on": "strobe", "trigger": trigger, "left": left,
                                  "per_hour": n})

    def _fx_tick(self, now_s: float, grid: Grid) -> None:
        """``while`` effects end when the phase that fired them leaves (then fade out); finished ones go; the phase
        entering a trigger word no event announces (peak, outro) fires; every_bars counts the clock's bars."""
        now_ms = now_s * 1000.0
        phase = self._phase_eff(now_s)
        for gid, runs in list(self._fx.items()):
            keep = []
            for r in runs:
                meta = self._fx_meta.get(r["id"]) or {}
                over = (self._moment != meta["moment"]) if meta.get("moment") else (phase != meta.get("phase"))
                if r["until_ms"] is None and now_ms >= r["at_ms"] and over:   # a while effect: its moment, or phase
                    r["until_ms"] = round(now_ms, 1)
                    self._lp_rev += 1
                if r["until_ms"] is not None and now_ms > r["until_ms"] + 1000.0 * float(meta.get("out_s", 0.0)):
                    self._fx_meta.pop(r["id"], None)
                    self._lp_rev += 1
                    continue
                keep.append(r)
            self._fx[gid] = keep
        if phase != self._fx_phase:
            prev, self._fx_phase = self._fx_phase, phase
            if prev is not None and phase in contract.LIGHT_EFFECT_TRIGGERS and phase not in contract.MUSIC_EVENT_KINDS:
                self._fx_trigger(phase, self._next_line_s(now_s, grid), now_s, grid)
        if grid.ok:
            t_line, bar = grid.next_line(now_s + self._lead_s(), 1)
            if self._fx_bar is not None and bar != self._fx_bar:
                self._fx_trigger("every_bars", t_line, now_s, grid, bar=bar)
            self._fx_bar = bar
        else:
            self._fx_bar = None

    # -- the flow (docs/LIGHTS.md §4) -----------------------------------------------------------------------------------
    def _flow_still(self, t_s: float) -> contract.FlowData:
        fb = flowmod.FLOW_FALLBACK
        return {"id": 0, "dir": flowmod.STILL, "at": None, "at_xyz": None, "speed": 0.0, "spread": 0.0,
                "coherence": float(fb["coherence"]["floor"]), "symmetry": fb["symmetry"], "period_beats": None,
                "period_s": float(fb["cross_s"][0]), "anchor_beat": None, "at_ms": round(t_s * 1000.0, 1),
                "source": "none", "why": "nothing leads yet", "screens": {}}

    def _flow_heard(self, ev: dict) -> bool:
        """True the first time the flow hears this event (track_transition and on_music_event both see a song change)."""
        key = ev.get("id") or f"{ev.get('kind')}@{ev.get('at_ms')}"
        if key in self._flow_ev:
            return False
        self._flow_ev.append(key)
        return True

    def _flow_tick(self, now_s: float, grid: Grid) -> None:
        """This tick's votes (the phase, harmony's register while it is fresh and the sound is on, the listener's
        trajectory, room.direction's moods) and the decision."""
        m = self.music
        reg = None
        h = _call(self.ctx.harmony)
        if isinstance(h, dict):
            ht, r = _num(h.get("t_ms")), _num(h.get("register"))
            sounding = (_num(m.get("gate"), 0.0) or 0.0) >= SILENT_GATE or bool(m.get("playing"))
            if ht is not None and r is not None and now_s - ht / 1000.0 <= HARMONY_STALE_S and sounding:
                reg = (now_s, _c01(r), _c01(_num(h.get("conf"), 0.0) or 0.0))
        b = m.get("beliefs")
        traj = b.get("trajectory") if isinstance(b, dict) and b.get("state") in ("fresh", "holding") else None
        d = self.direction or {}
        e = _num(d.get("energy"), _num(m.get("energy")))
        pic = self._picture("now")
        votes = self._flow_dec.votes(phase=self._phase_eff(now_s), register=reg,
                                     trajectory=traj if isinstance(traj, dict) else None,
                                     moods=list(d.get("moods") or []), energy=e if e is not None else 0.5,
                                     screen=(pic["dir"], pic["sure"], pic["name"]) if pic and pic.get("dir") else None)
        self._flow_dec.step(now_s, votes)

    def _look_value(self, word: Any, energy: float) -> Optional[float]:
        """A LOOK_INPUTS word read from the last room.look (lights.flow.spread: look.spread)."""
        lk = self.look or {}
        if word == "energy":
            return energy
        if word == "look.spread":
            return _num(lk.get("spread"))
        if isinstance(word, str) and "." in word:
            a, b = word.split(".", 1)
            v = lk.get(a)
            return _num(v.get(b)) if isinstance(v, dict) else None
        return None

    def _flow_build(self, now_s: float, grid: Grid) -> None:
        """FlowData from the decision (contract.FlowData): a new id on a change of dir, at or symmetry, landing at the
        event's line or the next bar line the screens' lead allows (anchor_beat there); speed from the pace and the
        energy; the period from cross_beats (a grid) or cross_s, a power of two, re-anchored when it moves; at_xyz and
        each screen's view from space.py once the room is placed."""
        fc = self.lights_cfg["flow"]
        dec = self._flow_dec
        m = self.music
        d = self.direction or {}
        e = _c01(_num(d.get("energy"), _num(m.get("energy"), 0.0)) or 0.0)
        pace = _c01(_num(m.get("pace"), 0.0) or 0.0)
        speed = _c01(float(fc["speed"]["pace"]) * pace + float(fc["speed"]["energy"]) * e)
        sp = fc["spread"]
        spread = _c01(float(sp) if _num(sp) is not None else (self._look_value(sp, e) or 0.0))
        kind = "beats" if grid.ok and grid.beat_s else "s"
        n_prev = self._flow_n[1] if self._flow_n is not None and self._flow_n[0] == kind else None
        p, n = flowmod.period(fc["cross_beats"] if kind == "beats" else fc["cross_s"], speed, n_prev)
        self._flow_n = (kind, n)
        period_beats = p if kind == "beats" else None
        period_s = p * grid.beat_s if kind == "beats" else p
        key = (dec.dir, fc["centre"], fc["symmetry"])
        moved = key != self._flow_key
        fid = int(self._flow["id"])
        anc = self._flow_anchor
        if moved or anc is None or anc[2] != (kind, n):
            at_s = dec.change_at_s if moved and dec.change_at_s is not None else self._next_line_s(now_s, grid)
            anc = self._flow_anchor = (at_s, round(grid.beat_at(at_s), 3) if grid.ok else None, (kind, n))
            if moved:
                if self._flow_key is not None:
                    fid += 1
                    self._log_event("flow", {"id": fid, "dir": dec.dir, "was": self._flow_key[0],
                                             "source": dec.source, "why": dec.why, "at_ms": round(at_s * 1000.0, 1),
                                             "votes": {k: round(v, 3) for k, v in dec.last_votes.items()}})
                self._flow_key = key
        at_xyz, screens = self._flow_space(dec.dir, fc["centre"])
        self._flow = {"id": fid, "dir": dec.dir, "at": fc["centre"], "at_xyz": at_xyz, "speed": round(speed, 3),
                      "spread": round(spread, 3), "coherence": round(float(dec.coherence), 3),
                      "symmetry": fc["symmetry"], "period_beats": period_beats, "period_s": round(period_s, 4),
                      "anchor_beat": anc[1], "at_ms": round(anc[0] * 1000.0, 1), "source": dec.source, "why": dec.why,
                      "screens": screens}

    def _flow_space(self, d: str, at_name: Optional[str]) -> tuple[Optional[list[float]], dict]:
        """(at_xyz, FlowData.screens) from space.py, cached by the dir, the centre's name, the space's revision and
        the screens; (None, {}) until the room is placed (or space.py is there)."""
        sp, view = self._space_now()
        if sp is None or view is None:
            return None, {}
        key = (d, at_name, view.get("revision"), tuple(sorted(self.screens)))
        if key == self._flow_scr[0]:
            return self._flow_scr[1]
        at_xyz, screens = None, {}
        try:
            p = sp.resolve(view, at_name) if at_name else (view.get("room") or {}).get("centre")
            at_xyz = [round(float(x), 3) for x in p] if p is not None else None
            centre = tuple(at_xyz) if at_xyz else None
            for fid, dev in sorted(self.screens.items()):
                sf = sp.screen_flow(view, fid, d, centre)
                if sf is not None:
                    screens[dev.get("screen") or fid] = sf
        except Exception:                                 # the space's own bug: no positions
            log.debug("flow: space failed", exc_info=True)
        self._flow_scr = (key, (at_xyz, screens))
        return at_xyz, screens

    def _flow_track_event(self, ev: dict) -> dict:
        """What a track event carries for the lights (docs/LIGHTS.md §7.2): ``flow_id``, and for a song change with
        lights.flow.events.<kind> its ``sweep_beats``; the voted flow lands at its line (no dwell)."""
        kind = ev.get("kind")
        out: dict[str, Any] = {}
        spec = self.lights_cfg["flow"]["events"].get(kind) if self.pal_on else None
        if spec is not None:
            now = self._now()
            grid = self._grid(now)
            if self._flow_heard(ev):
                self._flow_dec.event(kind, (_num(ev.get("at_ms")) or now * 1000.0) / 1000.0,
                                     grid.bar_s if grid.has_grid else None)
                self._flow_dec.step(now, self._flow_dec.last_votes)
                self._flow_build(now, grid)
            if spec.get("sweep_beats"):
                out["sweep_beats"] = float(spec["sweep_beats"])
        out["flow_id"] = int(self._flow["id"])
        return out

    @staticmethod
    def _flow_moved(a: Optional[dict], b: dict) -> bool:
        """room.direction / room.look go at once on a new flow (its id) or a new anchor."""
        fa = a.get("flow") if isinstance(a, dict) else None
        fb = b.get("flow")
        if not isinstance(fa, dict) or not isinstance(fb, dict):
            return False
        return fa.get("id") != fb.get("id") or fa.get("at_ms") != fb.get("at_ms")

    def _program_flow(self, scene: Optional[str]) -> contract.FlowData:
        """A program's flow: the room's, or for a scene tagged for other flows that doesn't honour it, its first
        tagged dir with the room's speed, spread and timing (no screens: it is the lights')."""
        f = self._flow
        sc = self.light_scenes.scenes.get(scene) if scene else None
        ft = ((sc or {}).get("tags") or {}).get("flow")
        if not ft or ft.get("honours") or not ft.get("dirs") or f["dir"] in ft["dirs"]:
            return f
        return {**f, "dir": ft["dirs"][0], "screens": {}}

    def _programs_view(self) -> dict[str, contract.LightProgram]:
        """LookData.light_programs: the announced look's programs until it lands, else the ones showing."""
        src = self._lp_next["programs"] if self._lp_next is not None else self._lp
        out: dict[str, contract.LightProgram] = {}
        for gid, p in src.items():
            g = self._groups.get(gid)
            if g is None:
                continue
            out[gid] = {"group": gid, "label": g["label"], "members": list(g["members"]), "caps": list(g["caps"]),
                        "scene": p["scene"], "scene_label": self.light_scenes.label(p["scene"]),
                        "scene_why": p["scene_why"], "effects": [dict(r) for r in self._fx.get(self._root(gid), ())],
                        "transition": p["transition"], "flow": self._program_flow(p["scene"]),
                        "since_ms": p["since_ms"], "at_ms": p["at_ms"], "why": p["why"],
                        "level": self._group_level.get(self._root(gid), 1.0)}
        return out

    # -- the light in the room (roomlight.py; docs/LIGHTS.md §7.5; owner, 27 Nov) ---------------------------------------
    def _features(self, applying: bool = False) -> list[str]:
        """The low-power groups the line-up playing (``applying``: the one being drawn for) features: the groups it
        names under ``features`` that say what room light they read under."""
        lus = lscenes.present_lineups(self.lights_cfg.get("lineups") or {}, getattr(self, "_groups", None) or {})
        name = self._lineup_apply if applying and self._lineup_apply is not None else self._lineup
        gcfg = self.lights_cfg.get("groups") or {}
        return [g for g in (lus.get(name) or {}).get("features", ())
                if isinstance((gcfg.get(g) or {}).get("reads_under_lux"), float)]

    def _room_light(self, lamps: Mapping[str, Any]) -> None:
        """How much light each group now puts in the room (its lights' real output in the colours and level they
        show, by its scene's average), and from that the level of each group playing WITH a featured low-power light:
        down far enough that the room stays under what the featured light needs. Nothing is featured (most line-ups,
        House lights, Lights low, no feel): every level is 1."""
        cfg = {**roomlight.ROOM_LIGHT_FALLBACK, **{k: v for k, v in (self.lights_cfg.get("room_light") or {}).items()
                                                   if isinstance(v, (int, float)) and not isinstance(v, bool)}}
        photo = self._photo
        rig = self._rig_seen if isinstance(self._rig_seen, dict) else {}
        fixtures = rig.get("fixtures") if isinstance(rig.get("fixtures"), dict) else {}
        types = rig.get("types") if isinstance(rig.get("types"), dict) else {}
        _sp, view = self._space_now()
        size = ((view or {}).get("room") or {}).get("size")
        if not (isinstance(size, (list, tuple)) and len(size) == 3 and all(isinstance(x, (int, float)) and x > 0
                                                                           for x in size)):
            size = photo["size"]
        reflect = roomlight.reflect_of((self.lights_cfg.get("room_light") or {}).get("reflect"), photo["reflect"])
        per_lm = roomlight.lux_per_lumen(size, reflect)
        by: dict[str, float] = {}
        for gid, g in self._groups.items():
            p = self._lp.get(self._root(gid)) or {}
            sc = self.light_scenes.scenes.get(p.get("scene")) if p.get("scene") else None
            share = roomlight.scene_share((sc or {}).get("layers")) if sc is not None else 1.0
            lm = 0.0
            for fid in g["members"]:
                la = lamps.get(fid)
                if not isinstance(la, Mapping) or not isinstance(la.get("rgb"), (list, tuple)):
                    continue
                t = types.get((fixtures.get(fid) or {}).get("type")) or {}
                entry = photo["types"].get(t.get("file")) or photo["types"].get((fixtures.get(fid) or {}).get("type"))
                lm += roomlight.lumens(entry, [255.0 * float(x) for x in la["rgb"][:3]])
            by[gid] = lm * share * per_lm
        feats = self._features() if (self._vibe_name is not None and not self.house and not self.low) else []
        gcfg = self.lights_cfg.get("groups") or {}
        levels: dict[str, float] = {}
        target = level = None
        if feats:
            target = min(gcfg[g]["reads_under_lux"] for g in feats)
            others = [g for g in by if g not in feats and by[g] > 1e-6]
            level = roomlight.headroom(target, float(cfg["other_lux"]), sum(by.get(g, 0.0) for g in feats),
                                       sum(by[g] for g in others), float(cfg["min_level"]))
            if level < 0.999:
                levels = {self._root(g): round(level, 3) for g in others}
        self._group_level = levels
        lux = float(cfg["other_lux"]) + sum(v * levels.get(self._root(g), 1.0) for g, v in by.items())
        self._room_light_view = {"lux": round(lux, 1), "by_group": {g: round(v, 2) for g, v in by.items()},
                                 "other_lux": float(cfg["other_lux"]), "features": feats,
                                 "target_lux": target, "level": round(level, 3) if level is not None else None,
                                 "levels": dict(levels), "lumens_per_lux": round(1.0 / per_lm, 1)}
        key = (tuple(feats), round(level, 1) if level is not None else None)
        if key != self._room_light_logged:               # a new feature, or its level moved by a tenth
            self._room_light_logged = key
            self._log_event("room_light", dict(self._room_light_view))

    # -- the room's space (space.py: the space builder's) ---------------------------------------------------------------
    def _space_mod(self) -> Any:
        if self._space is None:
            try:
                from . import space as spmod
                self._space = spmod if hasattr(spmod, "shared") else False
            except Exception:                             # not there yet: no positions (docs/LIGHTS.md §1)
                self._space = False
        return self._space or None

    def _poll_space(self) -> None:
        sp = self._space_mod()
        if sp is None:
            return
        try:
            sp.shared().poll()
        except Exception:                                 # a broken space never fails the tick
            log.exception("space: poll failed")

    def _space_now(self) -> tuple[Any, Optional[dict]]:
        sp = self._space_mod()
        if sp is None:
            return None, None
        try:
            view = sp.shared().view()
        except Exception:
            log.debug("space: view failed", exc_info=True)
            return None, None
        return (sp, view) if isinstance(view, dict) else (None, None)

    # -- the glitterball and the blinds (docs/LIGHTS.md §4.4) ------------------------------------------------------------
    def _mirror_ball(self, now_s: float, grid: Grid, room: Any) -> None:
        """While the flow turns (a dir lights.flow.mirror_ball.directions names) and the room believes the ball is
        already on (power_member reads power_on), its motor follows: direction and speed word, on a bar line, at most
        once per min_gap_s. It never powers it; other dirs leave it as it is; a failed PUT waits for the next change."""
        mb = self.lights_cfg["flow"]["mirror_ball"]
        st = self._mb
        member = (room.get("members") or {}).get(mb["power_member"]) if isinstance(room, dict) else None
        word = mb["directions"].get(self._flow["dir"])
        if not mb["enabled"] or not self.pal_on or word is None or not isinstance(member, dict) \
                or member.get("believed") != mb["power_on"]:
            st["due_s"] = None
            return
        want: dict[str, Any] = {}
        if mb["direction_target"]:
            want[mb["direction_target"]] = word
        sw = flowmod.speed_word(mb["speeds"], float(self._flow["speed"]))
        sw = self._ens_ball_speed(mb, sw, now_s)          # docs/ENSEMBLE.md §5.7: a leading ball turns a step faster
        if mb["speed_target"] and sw is not None:
            want[mb["speed_target"]] = sw
        if not want or want == st["sent"] or st["busy"]:
            st["due_s"] = None
            return
        if st["sent_s"] is not None and now_s - st["sent_s"] < float(mb["min_gap_s"]):
            return
        if st["due_s"] is None:
            st["due_s"] = grid.next_line(now_s, 1)[0] if grid.ok else now_s
        if now_s < st["due_s"] - 1e-6:
            return
        st["due_s"] = None
        if self._put_targets(want, st):
            st["sent"], st["sent_s"] = want, now_s
            st["sends"] += 1
            self._log_event("mirror_ball", {"values": want, "flow": self._flow["dir"], "speed": self._flow["speed"]})

    def _room_lights(self, now_s: float, room: Any) -> None:
        """The room's director.<appliance> rows (true: the director may use it) and director.light_scenes
        ({scene_tags: [...]}: a mode's narrowing of the light scenes). A change re-picks every group whose scene
        isn't in its new pool (and an appliance group that just came on picks as a scene-less group)."""
        members = (room.get("members") or {}) if isinstance(room, dict) else {}

        def believed(t: str) -> Any:
            m = members.get(t)
            return m.get("believed") if isinstance(m, dict) else None
        apps = self.lights_cfg.get("appliances") or {}
        on = frozenset(a for a in apps if believed(f"{ROOM_DIRECTOR}.{a}") is True)
        ls = believed(f"{ROOM_DIRECTOR}.{ROOM_LIGHT_SCENES}")
        tags = tuple(t for t in (ls.get("scene_tags") or ()) if isinstance(t, str) and t) if isinstance(ls, dict) else ()
        if on == self._apps_on and tags == self._light_tags:
            return
        gone = self._apps_on - on
        self._apps_on, self._light_tags = on, tags
        if gone:
            self._apx.forget()                            # hands off: a later "on" sends afresh
        self._log_event("room_lights", {"appliances": sorted(on), "scene_tags": list(tags)})
        if not self.pal_on or not self.light_scenes.scenes:
            return
        stale = set()
        for gid, g in self._groups.items():
            if g.get("follows") or not self._group_live(gid):
                continue
            p = self._lp.get(gid)
            if p is None or not p.get("scene") or p["scene"] not in self.light_scenes.pool_for(g, tags, self._moment):
                stale.add(gid)                            # a group that just came on, or one out of its new pool
        if stale:
            got = self._pick_programs("room", now_s, only=stale)
            if got is not None:
                self._commit_programs(got, now_s)

    def _appliances_tick(self, now_s: float, room: Any) -> None:
        """What each appliance the room lets the director use should be doing now: its group's scene, with the
        group's running effects over it (the latest wins), sent through room's targets (appliances.Executor). An
        appliance on a mains relay goes its own way (``_relays_tick``)."""
        self._relays_tick(now_s, room)
        if not self._apps_on:
            return
        apps = self.lights_cfg.get("appliances") or {}
        now_ms = now_s * 1000.0
        wants: dict[str, tuple[dict, dict]] = {}
        for gid, g in self._groups.items():
            ids = [a for a in g.get("appliances") or () if a in self._apps_on and a in apps and not apps[a].get("relay")]
            if not ids:
                continue
            p = self._lp.get(self._root(gid)) or {}
            sc = self.light_scenes.scenes.get(p.get("scene")) if p.get("scene") else None
            state: dict[str, Any] = {**appmod.NEUTRAL, **((sc or {}).get("appliances") or {})}
            for r in self._fx.get(self._root(gid), ()):
                if r["at_ms"] <= now_ms and (r["until_ms"] is None or r["until_ms"] > now_ms):
                    fx = self.light_scenes.effects.get(r["name"])
                    state.update((fx or {}).get("appliances") or {})
            if sc is None:
                continue                                  # no scene yet: left as it is
            for a in ids:
                wants[a] = (apps[a], {k: v for k, v in state.items() if k in apps[a]["caps"]})
        try:
            due = self._apx.step(now_s, wants, self._flow.get("dir"), room, self._apx_st["busy"])
        except Exception:                                 # a bad appliance never fails the tick
            log.exception("appliances: step failed")
            return
        if due and self._put_targets(due, self._apx_st):
            self._apx_st["sends"] += 1
            self._log_event("appliances", {"values": due, "flow": self._flow.get("dir")})

    def _relays_tick(self, now_s: float, room: Any) -> None:
        """The appliances on a mains relay (appliances.RelayTimer; owner, 3 Dec: the Christmas lights' plug "off at
        chorus or at verse or whatever as a proper lighting layer and still hit the beat"): each follows its group's
        scene, the announced look's while one is pending (never the effects), switches only at a section-level change,
        and is sent early by its measured latency (latency.json) to land on the line."""
        apps = self.lights_cfg.get("appliances") or {}
        ids = {a for a in self._apps_on if (apps.get(a) or {}).get("relay")}
        for a, t in self._relays.items():
            if a not in ids and (t.key is not None or t.value is not None):
                t.forget()                                # hands off; its switch count stays, for the relay
        if not ids:
            return
        grid = self._grid(now_s)
        nxt = (self._lp_next or {}).get("programs") or {}
        changing = isinstance(room, dict) and room.get("transition") is not None
        members = (room.get("members") or {}) if isinstance(room, dict) else {}
        lat = self._latency_doc(now_s)

        def line(t: float) -> float:
            return grid.next_line(t, 1)[0] if grid.ok else t
        due: dict[str, Any] = {}
        for gid, g in self._groups.items():
            root = self._root(gid)
            for a in g.get("appliances") or ():
                if a not in ids:
                    continue
                p = nxt.get(root) or self._lp.get(root)
                sc = self.light_scenes.scenes.get(p.get("scene")) if p and p.get("scene") else None
                prog = None if sc is None else {
                    "key": (root, p["scene"], p.get("at_ms"), p.get("since_ms")),
                    "state": sc.get("appliances") or {}, "reason": p.get("reason"),
                    "at_s": p["at_ms"] / 1000.0 if _num(p.get("at_ms")) is not None else None}
                m = members.get(apps[a]["controls"]["intensity"]["power"]["target"])
                try:
                    due.update(self._relays.setdefault(a, appmod.RelayTimer()).step(
                        now_s, apps[a], prog, m.get("believed") if isinstance(m, dict) else None,
                        appmod.relay_leads(lat, apps[a]["relay"]["latency"]), line, self._relay_st["busy"], changing))
                except Exception:                         # a bad relay never fails the tick
                    log.exception("relays: step failed")
        if due and self._put_targets(due, self._relay_st):
            self._relay_st["sends"] += 1
            self._log_event("relay", {"values": due, "why": {a: self._relays[a].why for a in ids if a in self._relays}})

    def _latency_doc(self, now_s: float) -> Any:
        """latency.json (contract.LATENCY_FILE) for the relays' leads, re-read when it changes (checked every 5 s)."""
        at, mt, doc = self._lat_cache
        if now_s - at >= 5.0:
            try:
                new_mt = contract.LATENCY_FILE.stat().st_mtime
            except OSError:
                new_mt, doc = None, None
            if new_mt is not None and new_mt != mt:
                try:
                    doc = json.loads(contract.LATENCY_FILE.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    doc = None
            self._lat_cache = (now_s, new_mt, doc)
        return self._lat_cache[2]

    def _blinds_follow(self, ev: dict) -> None:
        """lights.flow.blinds (off by default): a big song change with the flow up or down moves them."""
        bc = self.lights_cfg["flow"]["blinds"]
        tr = ev.get("transition") if isinstance(ev.get("transition"), dict) else {}
        if not bc["enabled"] or ev.get("kind") != "track_change" or ev.get("held") or tr.get("change") != "big":
            return
        d = self._flow["dir"]
        want = {t: v[d] for t, v in bc["targets"].items() if d in v}
        if want and self._put_targets(want, self._blinds):
            self._blinds["sent"] = want
            self._blinds["sends"] += 1
            self._log_event("blinds", {"values": want, "flow": d})

    def _put_targets(self, values: dict, st: dict) -> bool:
        """PUT room's targets on show-brain's loop (a task); False when there is no room link."""
        loop, put = self.ctx.loop, getattr(self.ctx, "room_put", None)
        if loop is None or put is None:
            return False
        coro = self._put_targets_async(dict(values), st)
        try:
            task = loop.create_task(coro)
        except Exception:
            coro.close()
            return False
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return True

    async def _put_targets_async(self, values: dict, st: dict) -> None:
        st["busy"] = True
        try:
            code, body = await self.ctx.room_put(ROOM_TARGETS_PATH, {"values": values, "source": ROOM_TARGETS_SOURCE})
            if isinstance(code, int) and 200 <= code < 300:
                st["error"] = None
            else:
                err = body.get("error") if isinstance(body, dict) else None
                st["error"] = f"PUT {ROOM_TARGETS_PATH}: {code or 'no answer'}" + (f" {err}" if err else "")
                self._log_event("room_targets", {"values": values, "error": st["error"]})
        except asyncio.CancelledError:
            raise
        except Exception as e:                            # logged; the next change tries again (no retry storm)
            st["error"] = f"{type(e).__name__}: {e}"
            self._log_event("room_targets", {"values": values, "error": st["error"]})
        finally:
            st["busy"] = False

    # -- the ensemble (docs/ENSEMBLE.md; the show builder's, 22 Oct) ------------------------------------------------------
    def _poll_interplays(self) -> None:
        if self.ensemble is None:
            return
        try:
            self.ensemble.catalogue.poll()
        except Exception:                                 # a broken catalogue never fails the tick
            log.exception("interplays: poll failed")

    def _ensemble_players(self, now_s: float, room: Any) -> None:
        """The room's players, rebuilt when the registry, the light groups, the space, the live screens, the
        glitterball's config or show.yaml moved (ensemble.players: pure, no names)."""
        rig = self._rig_seen if isinstance(self._rig_seen, dict) else None
        sp, view = self._space_now()
        live = comp.enabled(room)[0] if isinstance(room, dict) and isinstance(room.get("screens"), dict) else None
        mb = self.lights_cfg["flow"]["mirror_ball"]
        sub = str(mb.get("power_member") or "").split(".", 1)[0] if mb.get("enabled") else ""
        # outside the ensemble: another room's screens (E9) and the screens of rooms with "show": false
        excl = self._other_screens | (_call(getattr(self.ctx, "room_excluded", None)) or frozenset())
        key = (id(rig), (rig or {}).get("revision"), self._groups_key, (view or {}).get("revision"),
               tuple(live) if live is not None else None, sub, self._cfg_gen, tuple(sorted(excl)))
        if key == self._ens_players_key:
            return
        self._ens_players_key = key
        devices = []
        if sub:                                           # its place: the Room map point that names it
            pt = next((p for p in ((view or {}).get("points") or {}).values()
                       if isinstance(p, dict) and p.get("device") == sub), None) or {}
            devices.append({"id": sub, "label": pt.get("label"), "at": pt.get("at")})
        players = ensmod.players(rig, self._groups, cfg=self.ensemble.cfg, space_mod=sp, view=view,
                                 live_screens=live, devices=devices, screen_order=self._room_screens,
                                 exclude_screens=excl)
        if self.ensemble.set_players(players, now_s, space_mod=sp, view=view):
            self._log_event("ensemble", {"change": "players", "players": [
                {k: p[k] for k in ("id", "side", "via", "on")} for p in players]})

    def _ensemble_tick(self, now_s: float, vs: dict, grid: Grid, room: Any) -> None:
        """docs/ENSEMBLE.md §5.2: the players, the piano's notes, the tick (each gesture out on room.gesture as
        decided), the lamps' parts with their colours (maestro_palette_fn), and room.look at once on a new rev."""
        ens = self.ensemble
        if ens is None:
            return
        try:
            self._ensemble_players(now_s, room)
            pv = _call(self.ctx.piano)
            present = bool(pv.get("present")) if isinstance(pv, dict) else False
            if present != self._ens_piano:
                self._ens_piano = present
                ens.on_piano(present, now_s, grid, self.direction, self._flow)
                self._ens_note_t = None
            notes = getattr(self.ctx, "notes", None)
            if present and notes is not None:
                got = notes.raw_since(self._ens_note_t if self._ens_note_t is not None else now_s - 1.0)
                if got:
                    ens.on_notes(got, now_s)
                    self._ens_note_t = float(got[-1][0]) + 1e-6
            nl = ens.next_look()                          # a look change that won't land: its decision goes too
            if nl is not None and nl != f"L{self.look_n}" and (self.pending is None or nl != f"L{self.look_n + 1}"):
                ens.cancel_look(nl, now_s)
            out = ens.tick(now_s, grid, active=self.pal_on and not self.house and not self.low and not self._resting(),
                           accents=vs["accents"], beat_lock=bool(vs["beat_lock"]),
                           energy=float(self.music.get("energy") or 0.0), direction=self.direction, flow=self._flow,
                           lead_s=self._lead_s(), held=self.keep_until is not None)
            for g in out:
                self._publish(contract.ROOM_GESTURE, g)
            for entry in ens.drain_log():
                self._log_event("ensemble", entry)
            if out and (self._ens_log_s is None or now_s - self._ens_log_s >= ENSEMBLE_LOG_S):
                self._ens_log_s = now_s
                self._log_event("ensemble_gestures", {"form": ens.block().get("form"), "counts": {
                    k: dict(v) if isinstance(v, dict) else v for k, v in ens.counts.items()}})
            roles = ((self.look or {}).get("palette") or {}).get("roles") or {}
            rgb: dict[str, Any] = {}
            lamps = []
            for at, s, shape, pred, role, dur, members in ens.lamp_parts():
                if role is not None and role not in rgb:
                    rgb[role] = pal.full(pal.rgb_of(roles[role]["hex"])) if isinstance(roles.get(role), dict) else None
                lamps.append((at, s, shape, pred, rgb.get(role) if role is not None else None, dur, members))
            self._ens_lamps = tuple(lamps)
            rev = ens.block().get("rev")
            if rev != self._ens_rev_pub:
                self._ens_rev_pub = rev
                self._force_look = True                   # room.look goes at once with a new form, role or moment
        except Exception:                                 # the band's bug never stops the director
            log.exception("ensemble: tick failed")

    def _ensemble_event(self, kind: str, ev: dict, at_s: float, now_s: float, grid: Grid) -> None:
        """structure's drop_armed, drop, build (with the context's drop eta) and breakdown, while colours resolve."""
        if self.ensemble is None or not self.pal_on or kind not in ("drop_armed", "drop", "build", "breakdown"):
            return
        if kind == "build" and "drop_eta_beats" not in ev:
            sec = (self._mc or {}).get("section")
            if isinstance(sec, dict) and _num(sec.get("drop_eta_beats")) is not None:
                ev = {**ev, "drop_eta_beats": sec["drop_eta_beats"]}
        try:
            self.ensemble.on_event(kind, ev, at_s, now_s, grid)
        except Exception:
            log.exception("ensemble: event %s failed", kind)

    def _ensemble_announce(self, ev: dict, now_s: float, reason: str, by: str, at_s: float, grid: Grid) -> None:
        """A look change announced: the ensemble may pick a form for it (held while Keep this look holds and it isn't a
        person's own Next look), and its section or phrase gesture lands with each player's own cut."""
        if self.ensemble is None:
            return
        pv = _call(self.ctx.piano)
        try:
            self.ensemble.on_look(now_s, at_s, look_id=str(ev.get("look_id")), reason=reason, by=by,
                                  direction=self.direction, flow=self._flow, grid=grid,
                                  held=self.keep_until is not None and by != "human",
                                  piano=bool(pv.get("present")) if isinstance(pv, dict) else False)
        except Exception:
            log.exception("ensemble: a look change failed")

    def _ens_scale(self, member: str, key: str, t_s: float) -> float:
        """A lamp's role scale (ensemble.scale: glided from a change's moment); 1.0 without the ensemble."""
        if self.ensemble is None:
            return 1.0
        try:
            return float(self.ensemble.scale(member, key, t_s))
        except Exception:
            return 1.0

    def _ens_palette_role(self, member: str, t_s: float) -> Optional[str]:
        """contrast: the palette role a lamp's side leans to; None otherwise."""
        if self.ensemble is None:
            return None
        part = self.ensemble.part_of(member, t_s)
        pr = part.get("palette_role") if part else None
        return pr if pr in contract.PALETTE_ROLES else None

    def _ens_lights_pulse(self, t_s: float) -> float:
        """The lights players' mean ``pulse`` scale: artnet_out takes one accent depth for every lamp."""
        if self.ensemble is None:
            return 1.0
        ps = [pid for pid, p in (self.ensemble.block().get("players") or {}).items() if p.get("kind") == "lights"]
        return sum(self._ens_scale(pid, "pulse", t_s) for pid in ps) / len(ps) if ps else 1.0

    def _ens_ball_speed(self, mb: dict, sw: Optional[str], now_s: float) -> Optional[str]:
        """A glitterball leading the band turns one speed word faster (mirror_ball.speeds' next), if there is one."""
        if self.ensemble is None or sw is None:
            return sw
        sub = str(mb.get("power_member") or "").split(".", 1)[0]
        part = self.ensemble.part_of(f"device:{sub}", now_s)
        if not part or part.get("role") != "lead":
            return sw
        words = [w for _, w in mb["speeds"]]
        i = words.index(sw) if sw in words else -1
        return words[i + 1] if 0 <= i < len(words) - 1 else sw

    @staticmethod
    def _ens_moved(a: Optional[dict], b: dict) -> bool:
        """room.direction goes at once on a new ensemble (its id or rev)."""
        eb = b.get("ensemble")
        if not isinstance(eb, dict):
            return False
        ea = a.get("ensemble") if isinstance(a, dict) else None
        return not isinstance(ea, dict) or (ea.get("id"), ea.get("rev")) != (eb.get("id"), eb.get("rev"))

    def _lights_view(self, now_s: float) -> dict:
        """The snapshot's ``lights``: the groups, each program in words, the announced look's scenes, the flow and its
        votes, the last effects fired, the glitterball."""
        mb, st = self.lights_cfg["flow"]["mirror_ball"], self._mb
        gap = float(mb["min_gap_s"])
        return {"groups": {g: {"label": i["label"], "members": list(i["members"]), "caps": list(i["caps"]),
                               "follows": i.get("follows")} for g, i in self._groups.items()},
                "scene_group": self._scene_group(), "problems": list(self._groups_problems),
                "programs": {g: {"scene": p["scene"], "scene_label": self.light_scenes.label(p["scene"]),
                                 "why": p["why"], "transition": p["transition"]["name"], "at_ms": p["at_ms"],
                                 "effects": [r["label"] for r in self._fx.get(self._root(g), ())]}
                             for g, p in self._lp.items()},
                "next": ({"look_id": self._lp_next["look_id"],
                          "scenes": {g: p["scene"] for g, p in self._lp_next["programs"].items()}}
                         if self._lp_next else None),
                "flow": {k: v for k, v in self._flow.items() if k != "screens"},
                "flow_screens": sorted(self._flow["screens"]), "votes": self._flow_dec.view(),
                "effects": list(self._fx_log),
                "mirror_ball": {"enabled": mb["enabled"], "sent": st["sent"], "sends": st["sends"],
                                "error": st["error"],
                                "next_allowed_in_s": (round(max(0.0, st["sent_s"] + gap - now_s), 1)
                                                      if st["sent_s"] is not None else 0.0)},
                "blinds": {"enabled": self.lights_cfg["flow"]["blinds"]["enabled"], **self._blinds},
                "appliances": {"allowed": sorted(self._apps_on), "scene_tags": list(self._light_tags),
                               "wanted": self._apx.wanted, "sends": self._apx_st["sends"],
                               "error": self._apx_st["error"],
                               "relays": {a: {**t.view(now_s, appmod.relay_leads(
                                   self._latency_doc(now_s),
                                   ((self.lights_cfg.get("appliances") or {}).get(a) or {}).get("relay", {}).get("latency"))),
                                              "error": self._relay_st["error"]} for a, t in self._relays.items()}}}

    def _light_drop(self, ev: dict, at_s: float, now_s: float, grid: Grid) -> None:
        """Every drop the director hears (structure's, or a cue's forecast at its at_ms) goes to the look engine as
        LookData.light_scene_drop, whatever the peak tokens say: the running light scene's drop hits flash at the line.
        One a beat: a forecast and structure's own drop at the same line are one drop. Nothing while neutral."""
        if not self.pal_on:
            return
        beat = grid.beat_s if grid.has_grid and grid.beat_s else 0.5
        last = self._ls_drop
        if last is not None and abs(last["at_ms"] / 1000.0 - at_s) <= beat + 0.05:
            return
        self._ls_n += 1
        self._ls_drop = {"id": f"drop:{self._ls_n}", "at_ms": round(at_s * 1000.0, 1), "strength": 1.0}
        self._ls_stats["drops"] += 1
        self._log_event("light_drop", {"drop": dict(self._ls_drop), "scene": self.light_scene,
                                       "event": {**self._section_info(ev), "id": ev.get("id"),
                                                 "detail": ev.get("detail")},
                                       "ahead_s": round(at_s - now_s, 3)})

    def _build_begin(self, start_s: float, grid: Grid) -> None:
        bar = grid.bar_at(start_s)
        self._build = {"start_bar": bar, "idx": 0, "step_bar": float(bar)}

    def _build_progress(self) -> float:
        sec = (self._mc or {}).get("section") if isinstance((self._mc or {}).get("section"), dict) else {}
        return _c01(_num(sec.get("build_progress"), 0.0) or 0.0)

    def _phase_tick(self, now_s: float, vs: dict, grid: Grid) -> None:
        """The build's subdivision steps (every step_bars, step_bars_late from half way); a drop shown inside the look
        lasts while the phase is drop."""
        phase = self._phase_eff(now_s)
        if phase == "build" and self._grammar(vs, grid):
            if self._build is None:
                self._build_begin(now_s, grid)
            b = self._build
            bar = grid.bar_at(now_s)
            bc = self.cfg["build"]
            need = bc["step_bars_late"] if self._build_progress() >= 0.5 else bc["step_bars"]
            while b["idx"] < len(SUBDIVISIONS) - 1 and bar >= b["step_bar"] + need:
                b["idx"] += 1
                b["step_bar"] += need
        elif self._armed is None:
            self._build = None
        if self._drop_inside_s is not None and phase != "drop":
            self._drop_inside_s = None
        h = self._hit
        if h is not None and now_s >= h[1] + (0.0 if h[3] else float(self.cfg["build"]["hit_swell_ms"]) / 1000.0):
            self._hit = None                             # an unforeseen drop's swell falls back over swell_ms first

    def _hit_colours(self, look_pal: dict, vs: dict, now_s: float) -> dict[str, tuple]:
        """The unison hit: every lamp in the look's accent at full value, through its own role's limits (a key lamp's
        white and chroma cap still hold). Lamps only: never a screen."""
        out: dict[str, tuple] = {}
        hi_sat = float(vs["saturation"][1])
        for i, (did, dev) in enumerate(sorted(self.lamps.items())):
            _rn, rc = self._lamp_role(dev)
            rc2 = dict(rc, palette_role="accent", follow_screen=False, motion=False)
            out[did] = tuple(self._lamp_colour(dev, rc2, look_pal, {}, vs, hi_sat, 0.0, 0.0, i, now_s))
        return out

    # -- the screens' palette (agreed with 2f and 04, 16 Oct) ----------------------------------------------------------
    def _screens_palette(self, now_s: float, room: Any) -> None:
        """A renderer catalog palette goes to every live screen once per change (PATCH /api/v1/screens/{id}/look,
        idempotent); an art palette has no renderer name, so the screens keep their own. A screen that leaves live is
        forgotten, so it gets the palette again when it comes back. Stage 5 (S5.8): a person's pick on a screen holds
        every screen's palette (nothing is sent) until the hold ends."""
        sc = self._scr
        cfg = self.cfg["screens"]
        boot = _call(getattr(self.ctx, "room_boot", None))
        if isinstance(boot, str) and boot != self._look_boot:
            if self._look_boot is not None and self._look_source != contract.LOOK_SOURCE_STATES[0]:
                self._look_source = contract.LOOK_SOURCE_STATES[0]     # room restarted: probe again
                self._log_event("look_source", {"state": self._look_source, "boot": boot, "via": "room_boot"})
            self._look_boot = boot
        if self.screen_pick is not None and not (cfg["hold_hand_picks"] and cfg["send_palette"]):
            self._end_pick("show.yaml director.screens." + ("hold_hand_picks" if not cfg["hold_hand_picks"]
                                                            else "send_palette") + " is off")   # hot-reloaded off
            self._dirty()
            self._notify()
        if isinstance(room, dict) and room.get("reachable") is False:
            sc["why"] = "the room isn't answering"         # keep what was sent: a blip is not a screen leaving live
            return
        screens = room.get("screens") if isinstance(room, dict) and isinstance(room.get("screens"), dict) else {}
        live = sorted(sid for sid, x in screens.items() if isinstance(x, dict) and x.get("layer") == "live")
        for sid in [x for x in sc["sent"] if x not in live]:
            del sc["sent"][sid]
            sc["sent_at"].pop(sid, None)
        sc["live"] = live
        name = ((self.look or {}).get("palette") or {}).get("name") if getattr(self, "pal_on", self.known) else None
        if self._pal_chosen == contract.PALETTE_ART:      # art not on hand yet: the lamps' stand-in stays theirs
            name = contract.PALETTE_ART
        sc["palette"] = name
        if not cfg["send_palette"]:
            sc["why"] = "off (show.yaml director.screens.send_palette)"
            return
        if self.screen_pick is not None:
            sc["why"] = f"held: {self.screen_pick['label']} was picked on a screen"
            return
        if not getattr(self, "pal_on", self.known) or not name:
            sc["why"] = "no feel is set"
            return
        if name == contract.PALETTE_ART:
            sc["why"] = "an art palette has no renderer name: the screens keep their own"
            return
        if not self.palettes.has(name):
            sc["why"] = "no renderer palette in this look"
            return
        patch = getattr(self.ctx, "room_patch", None)
        if patch is None or self.ctx.loop is None:
            sc["why"] = "no room PATCH route here (BrainContext.room_patch)"
            return
        sc["why"] = None if live else "no screen is live"
        if sc["busy"]:
            return
        todo = [sid for sid in live if sc["sent"].get(sid) != name and not screens[sid].get("cutting")
                and now_s >= sc["retry"].get(sid, -math.inf)]
        if todo:
            sc["busy"] = True
            self._spawn(self.ctx.loop, self._patch_screens(todo, name, float(cfg["palette_transition_s"])),
                        busy="screens")

    async def _patch_screens(self, sids: list[str], name: str, tr_s: float) -> None:
        sc = self._scr
        try:
            for sid in sids:
                if self.screen_pick is not None and self.cfg["screens"]["hold_hand_picks"]:
                    break                                # a person picked on a screen meanwhile: hold
                path = SCREEN_LOOK_PATH.format(id=urllib.parse.quote(sid, safe=""))
                req = {"palette": name, "palette_transition_s": tr_s}
                boot = self._look_boot
                if self._look_source != contract.LOOK_SOURCE_STATES[2]:
                    req["source"] = contract.SHOW_SOURCE
                self._echo[sid] = (name, self._mono())   # before the PATCH: room's event can beat its answer
                st, body = await self.ctx.room_patch(path, req)
                if "source" in req:
                    if isinstance(st, int) and 200 <= st < 300:
                        self._set_look_source(contract.LOOK_SOURCE_STATES[1], boot, "patch")
                    elif (st, body.get("error") if isinstance(body, dict) else None) == SOURCE_REFUSED:
                        self._set_look_source(contract.LOOK_SOURCE_STATES[2], boot, "patch")   # the old room
                        del req["source"]
                        self._echo[sid] = (name, self._mono())
                        st, body = await self.ctx.room_patch(path, req)
                if isinstance(st, int) and 200 <= st < 300:
                    sc["sent"][sid] = name
                    sc["sent_at"][sid] = round(self._wall(), 3)
                    sc["retry"].pop(sid, None)
                    sc["error"] = None
                    sc["sends"] += 1
                    self._log_event("screens_palette", {"screen": sid, "palette": name, "transition_s": tr_s,
                                                        "source": "source" in req})
                else:
                    sc["retry"][sid] = self._mono() + SCREENS_RETRY_S
                    err = body.get("error") if isinstance(body, dict) else None
                    sc["error"] = f"PATCH {path}: {st or 'no answer'}" + (f" {err}" if err else "")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            sc["error"] = f"{type(e).__name__}: {e}"
        finally:
            sc["busy"] = False

    # -- palettes -------------------------------------------------------------------------------------------------------
    def _art_ready(self) -> bool:
        return any(a.get("colours") for a in self.art.values())

    def _art_ok(self) -> bool:
        """The art qualifies as a palette (75, 17 Oct: a rule, not a special case): its lightest colour clears
        director.art.min_lightness (OKLab L) and its most colourful clears min_chroma (OKLab chroma); else the next
        palette in the list takes over (a near-black or grey still has no colour to give)."""
        cols = [c for a in self.art.values() for c in (a.get("colours") or [])]
        if not cols:
            return False
        labs = [pal.to_oklab(c) for c in cols]
        return (max(L for L, _, _ in labs) >= float(self.cfg["art"]["min_lightness"])
                and max(math.hypot(a, b) for _, a, b in labs) >= float(self.cfg["art"]["min_chroma"]))

    def _art_ids(self, room: Any) -> tuple[str, ...]:
        """The screens whose art the director can sample (audit SHOW-2): the fixture and lamp screens, and the
        screens room_service reports that are in this room (rooms.json; ``room_screens``), so a live screen with no
        fixture (a laptop's VJ screen) is sampled too. Until room_service's view first arrives, this room's
        rooms.json screens stand in for it, so a site whose only art screen has no fixture still gets its first look
        from the art (§8.6) rather than a catalog palette picked in the boot ticks."""
        sids = ({d["screen"] for d in self.screens.values() if d.get("screen")}
                | {d["screen"] for d in self.lamps.values() if d.get("screen")})
        scr = room.get("screens") if isinstance(room, dict) else None
        scope = self._room_screens
        if isinstance(scr, dict):
            sids |= {sid for sid in scr if isinstance(sid, str) and (scope is None or sid in scope)}
        elif scope is not None:
            sids |= set(scope)
        return tuple(sorted(sids))

    def _art_possible(self) -> bool:
        """Some screen has art to sample (not whether colours came yet: the choice is there from boot)."""
        return bool(self._art_sids)

    def _candidates(self, vs: dict) -> list[str]:
        art = self._art_possible()
        return [p for p in vs["palettes"] if (p == contract.PALETTE_ART and art) or self.palettes.has(p)]

    def _base_palette(self, vs: dict) -> Optional[str]:
        c = self._candidates(vs)
        return c[0] if c else None

    def _advance_palette(self, vs: dict) -> None:
        c = self._candidates(vs)
        if not c:
            self.palette_name = None
            return
        cur = self.palette_name if self.palette_name in c else None
        self.pal_idx = (c.index(cur) + 1) % len(c) if cur is not None else 0
        self.palette_name = c[self.pal_idx]

    def _resolve_palette(self, vs: dict) -> tuple[Optional[str], str]:
        """(name in use, source) for this tick: the pick, else the look's choice from the vibe's list (validated:
        a palette that has vanished is replaced by the vibe's first)."""
        pick = self.palette_pick
        if pick == contract.PALETTE_ART:
            return contract.PALETTE_ART, "human"
        if pick != contract.PALETTE_AUTO and self.palettes.has(pick):
            return pick, "human"
        c = self._candidates(vs)
        if self.palette_name not in c:
            if self.palette_name is None and contract.PALETTE_ART in vs["palettes"] and self._art_possible():
                self.palette_name = contract.PALETTE_ART      # §8.6: the first look from the art where allowed
            else:
                self.palette_name = c[0] if c else None
        return self.palette_name, "vibe"

    def _roles_for(self, name: Optional[str], source: str, vs: dict) -> tuple[contract.LookPalette,
                                                                              dict[str, contract.PaletteRoles]]:
        """The look's palette (with roles) and per-screen roles (the art's, where a screen has its own still)."""
        screen_roles: dict[str, contract.PaletteRoles] = {}
        if name == contract.PALETTE_ART:
            if self._art_possible() and self._art_ready() and self._art_ok():
                cols: list = []
                for sid, a in self.art.items():
                    if a.get("colours"):
                        screen_roles[sid] = a["roles"]
                        cols += a["colours"]
                roles = pal.roles_from(cols)
                return {"name": contract.PALETTE_ART, "source": "art" if source == "vibe" else source,
                        "roles": roles, "emphasis": "base"}, screen_roles
            # no still yet, or one with no colour to give: the vibe's next catalog palette stands in. Its source is
            # "art" even when a person chose From the art: it is not their pick of that palette (stream_service's
            # palette-wins rule, C6, must not hold it against colour-repainting effects).
            alt = next((p for p in self._candidates(vs) if p != contract.PALETTE_ART), None)
            if alt is None:
                name = None
            else:
                return {"name": alt, "source": "art" if source == "human" else source,
                        "roles": self.palettes.roles(alt), "emphasis": "base"}, {}
        if name is not None and self.palettes.has(name):
            return {"name": name, "source": source, "roles": self.palettes.roles(name), "emphasis": "base"}, {}
        w = pal.role(pal.white(vs["key_cct"]))
        return {"name": "neutral", "source": "neutral",
                "roles": {"base": w, "accent": dict(w), "highlight": dict(w)}, "emphasis": "base"}, {}

    # -- words (§8.2: human, listener, bands, vibe) ------------------------------------------------------------------------
    def _band_heard(self, music: float, conf: float, now_s: float) -> float:
        """The band words' energy as heard (2b's audit, 17 Oct: normalised loudness has no absolute level, so mastered
        dance and pop read peak throughout and an ambient pad read lively). With director.bands.base: an absolute base
        (the weighted genre_energy of music.context's genre words, the medium lane's onset rate / rate_full, its pulse
        clarity, music.context's mood_energy: the terms present, their weights renormalised) plus swing x (music -
        its median over swing_window_s), at most swing_max up and swing_max_down down, plus phase_lift for structure's phase (a drop
        or a peak lands where the song drops: mastered house barely moves in normalised loudness). Without a base, or with none of
        its terms: 0.5 + conf x (music - 0.5)."""
        heard = 0.5 + conf * (music - 0.5)
        bc = (self.cfg.get("bands") or {}).get("base")
        inten = self._intensity(now_s)                   # the track against itself, 0..1 (None: not known yet)
        if not bc:
            if inten is not None:
                return _c01(0.5 + self._int_swing(inten))
            return _c01(heard + self._section_lift())
        h = self._swing_hist
        if not h or now_s - h[-1][0] >= 1.0:
            h.append((now_s, music))
        while h and now_s - h[0][0] > bc["swing_window_s"]:
            h.popleft()
        terms: dict[str, float] = {}
        mg = (self._mc or {}).get("genre") if isinstance((self._mc or {}).get("genre"), dict) else {}
        words = mg.get("words") if isinstance(mg.get("words"), dict) else {}
        ge = bc["genre_energy"]
        known = {w: _num(p, 0.0) or 0.0 for w, p in words.items() if w in ge}
        tot = sum(known.values())
        if tot > 0:
            terms["genre"] = sum(ge[w] * p for w, p in known.items()) / tot
        # README S5.22: the listener's confident approach.intensity is the genre term (the style's base wildness),
        # else its confident genre word's genre_energy; slewed from what the term was. The ML's words are the fallback
        gd = self._guide
        tpi = _num((self.treat.plan or {}).get("intensity"))
        sg = self._song_genre()
        want, src = ((tpi, "plan") if tpi is not None
                     else (ge[sg], "the song's genre") if sg in ge
                     else (gd["intensity"], "listener approach") if gd.get("intensity") is not None
                     else (ge[gd["genre"]], "listener genre") if gd.get("genre") in ge else (None, None))
        if want is not None:
            was = self._gterm if self._gterm is not None else terms.get("genre", want)
            dt = max(0.0, min(1.0, now_s - self._gterm_t)) if self._gterm_t is not None else 0.0
            step = LLM_SLEW_PER_S * dt
            self._gterm = was + max(-step, min(step, want - was))
            terms["genre"] = self._gterm
            self._gterm_from = src
        else:
            self._gterm = None
            self._gterm_from = "ml" if "genre" in terms else None
        self._gterm_t = now_s
        r = _call(getattr(self.ctx, "rhythm", None))
        if isinstance(r, dict) and _num(r.get("t_ms")) is not None and now_s - r["t_ms"] / 1000.0 <= RHYTHM_STALE_S:
            if _num(r.get("onset_rate")) is not None:
                terms["rate"] = _c01(r["onset_rate"] / bc["rate_full"])
            if _num(r.get("pulse_clarity")) is not None:
                terms["clarity"] = _c01(r["pulse_clarity"])
        sc = self._song_char()
        if sc is not None and _num(sc.get("arousal")) is not None:
            terms["moods"] = _c01(sc["arousal"])          # the song's character, not the mic model's mood energy
        elif _num((self._mc or {}).get("mood_energy")) is not None:
            terms["moods"] = _c01(self._mc["mood_energy"])
        wsum = sum(bc["weights"][k] for k in terms)
        if wsum <= 0:
            self._band_base = None
            return heard
        base = sum(bc["weights"][k] * v for k, v in terms.items()) / wsum
        self._band_base = round(base, 3)
        med = statistics.median(m for _, m in h) if h else music
        sw = max(-bc["swing_max_down"], min(bc["swing_max"], bc["swing"] * conf * (music - med)))
        sec = (self._mc or {}).get("section") if isinstance((self._mc or {}).get("section"), dict) else {}
        lift = bc["phase_lift"].get(sec.get("phase"), 0.0) if isinstance(sec.get("phase"), str) else 0.0
        if inten is not None:                            # the track against itself: base +- INT_SPAN (any mic gain)
            return _c01(base + self._int_swing(inten) + lift)
        return _c01(base + sw + lift + self._section_lift())

    def _band_words(self, e: float) -> Optional[dict]:
        b = self.cfg.get("bands")
        if not b or self.lv < 0.5:
            return None
        edges, hy = b["edges"], b["hysteresis"]
        i = self._band
        if i is None:
            i = sum(e >= x for x in edges)
        while i < len(edges) and e >= edges[i] + hy:
            i += 1
        while i > 0 and e < edges[i - 1] - hy:
            i -= 1
        self._band = i
        idx = i
        sp = b.get("split")
        if sp is not None:
            sb = b["split_band"]
            if i == sb:
                v = _num((self._latest_features() or {}).get(sp["by"]), None)
                if v is not None:
                    if v >= sp["up"]:
                        self._split_hi = True
                    elif v < sp["down"]:
                        self._split_hi = False
                idx = i + (1 if self._split_hi else 0)
            elif i > sb:
                idx = i + 1
        # a new row lands only once it has held dwell_s (2b's audit, 17 Oct: the words flapped up to 4 times a minute)
        now = self._now_s if self._now_s is not None else 0.0
        if self._band_idx is None or b["dwell_s"] <= 0:
            self._band_idx, self._band_cand, self._band_since = idx, None, None
        elif idx == self._band_idx:
            self._band_cand, self._band_since = None, None
        elif idx != self._band_cand:
            self._band_cand, self._band_since = idx, now
        elif now - (self._band_since if self._band_since is not None else now) >= b["dwell_s"]:
            self._band_idx, self._band_cand, self._band_since = idx, None, None
        return b["table"][self._band_idx]

    def _latest_features(self) -> Optional[dict]:
        f = _call(self.ctx.features)
        return f if isinstance(f, dict) else None

    def _llm_guide(self, b: Any) -> dict:
        """README S5.22 (owner, 18 Oct: the AI "can characterise 'this is soft jazz', which otherwise the system
        generally won't know"): what the listener's beliefs say for the style of approach, while they are fresh or
        holding and each part is confident (LLM_CONF): {"genre": its word, "intensity": approach.intensity,
        "change": approach.change (a director.listener_change word), "transitions": approach.transitions}; None
        where it isn't sure."""
        out: dict = {"genre": None, "intensity": None, "change": None, "transitions": None}
        if not isinstance(b, dict) or b.get("state") not in ("fresh", "holding"):
            return out
        g = b.get("genre") if isinstance(b.get("genre"), dict) else {}
        if isinstance(g.get("word"), str) and g["word"] and g["word"] != "unknown" \
                and (_num(g.get("conf"), 0.0) or 0.0) >= LLM_CONF:
            out["genre"] = g["word"]
        ap = b.get("approach") if isinstance(b.get("approach"), dict) else {}
        if _num(ap.get("intensity")) is not None and (_num(ap.get("intensity_conf"), 0.0) or 0.0) >= LLM_CONF:
            out["intensity"] = _c01(ap["intensity"])
        if ap.get("change") in self.cfg["listener_change"] and (_num(ap.get("change_conf"), 0.0) or 0.0) >= LLM_CONF:
            out["change"] = ap["change"]
        if isinstance(ap.get("transitions"), str) and ap["transitions"] \
                and (_num(ap.get("transitions_conf"), 0.0) or 0.0) >= LLM_CONF:
            out["transitions"] = ap["transitions"]
        return out

    def _llm_art(self, b: Any) -> Optional[dict]:
        """Owner, 28 Oct: the listener's art wish (contract.ArtWish) while its beliefs are fresh or holding and it is
        confident (LLM_CONF), as the genre in _llm_guide; else None."""
        if not isinstance(b, dict) or b.get("state") not in ("fresh", "holding"):
            return None
        a = b.get("art")
        if not isinstance(a, dict) or (_num(a.get("conf"), 0.0) or 0.0) < LLM_CONF:
            return None
        return {k: a.get(k) for k in contract.ArtWish.__annotations__}

    def _words(self, vs: dict) -> dict:
        b = self.music.get("beliefs")
        llm_moods: list[str] = []
        if isinstance(b, dict) and b.get("state") in ("fresh", "holding"):
            llm_moods = [m["word"] for m in b.get("moods") or []
                         if isinstance(m, dict) and isinstance(m.get("word"), str)
                         and (_num(m.get("conf"), 0.0) or 0.0) >= LLM_CONF]
        gd = self._guide
        llm_genre = gd.get("genre")
        # the genre (README S5.22, owner 18 Oct): the listener's when it is confident (it characterises the music,
        # which the local ML generally can't), then the local ML's (music.context, fresh, confident), then the
        # vibe's. No one picks a genre by hand on the card.
        ml_genre = None
        mg = (self._mc or {}).get("genre") if isinstance((self._mc or {}).get("genre"), dict) else None
        ml_on = mg is not None and mg.get("via") in ("ml", "ml+listener")
        if (ml_on and isinstance(mg.get("word"), str)
                and mg["word"] and (_num(mg.get("conf"), 0.0) or 0.0) >= float(self.cfg["genre_min_conf"])):
            ml_genre = mg["word"]
        song_genre = self._song_genre()
        genre, genre_from = ((song_genre, "song") if song_genre else (llm_genre, "listener") if llm_genre
                             else (ml_genre, "ml") if ml_genre
                             else (vs["genre"], "vibe") if vs["genre"] else (None, None))
        # room.direction's genres (soft: word -> share): the listener's word while it leads, else the local ML's
        # while it reads one (even a mixed one, under genre_min_conf), else the chosen word's
        mw = mg.get("words") if ml_on and isinstance(mg.get("words"), dict) else None
        genres = ({song_genre: 1.0} if song_genre else {llm_genre: 1.0} if llm_genre
                  else {str(w): round(_c01(_num(p, 0.0) or 0.0), 3) for w, p in mw.items()} if mw
                  else {genre: 1.0} if genre else {})
        # the art wish beside the genre (owner, 28 Oct): the listener's when confident, else music_art for the
        # effective genre's group (art_tags.yaml), else None (no music known, or no row: nothing invented)
        art = self._art_llm or self.art_tags.for_group(contract.art_group(genre, genres))
        band = self._band_words(self.music.get("band_energy", self.music.get("energy", vs["energy_centre"]))) \
            if self.music else None
        tp = self.treat.plan or {}
        bf = self._brief()
        if self.moods:
            moods, src = list(self.moods), "human"
        elif bf is not None and bf.get("moods"):
            moods, src = list(bf["moods"])[:3], "brief"    # the karaoke song's own brief (brief.py) leads
        elif tp.get("moods"):
            moods, src = list(tp["moods"]), "plan"         # the song's treatment (README S5.33)
        elif (self._song_char() or {}).get("moods"):
            moods, src = list(self._song_char()["moods"]), "song"   # a karaoke song's genre, era and lyrics
        elif llm_moods:
            moods, src = llm_moods, "listener"
        elif band and band["moods"]:
            moods, src = list(band["moods"]), "bands"
        else:
            moods, src = list(vs["moods"]), "vibe"
        # transition_style and change_rate (README S5.22): a person's or the feel's own (vs), then the listener's
        # confident approach, then the band row's. room.direction's change_rate takes these only with no feel (a
        # feel's own change_rate always wins there)
        if vs["transition_style"]:
            style, style_from = vs["transition_style"], "feel"
        elif bf is not None and bf["entry"].get("screen_style"):
            style, style_from = bf["entry"]["screen_style"], "brief"   # the song's idiom (idioms.yaml)
        elif tp.get("transition_style"):
            style, style_from = tp["transition_style"], "plan"
        elif gd.get("transitions"):
            style, style_from = gd["transitions"], "listener"
        elif (band or {}).get("transition_style"):
            style, style_from = band["transition_style"], "bands"
        else:
            style, style_from = None, None
        lcr = self.cfg["listener_change"].get(gd["change"]) if gd.get("change") else None
        cr, cr_from = ((lcr, "listener") if lcr is not None
                       else ((band or {}).get("change_rate"), "bands") if (band or {}).get("change_rate") is not None
                       else (None, None))
        return {"moods": moods, "moods_from": src, "genre": genre, "genre_from": genre_from, "genres": genres,
                "art": art,
                "change_rate": cr, "change_from": cr_from, "transition_style": style, "style_from": style_from,
                "fx_moods": list(band["fx_moods"]) if band and band["fx_moods"] else None,
                "band": band["name"] if band else None}

    # -- composing the look ------------------------------------------------------------------------------------------------
    def _steps_max(self, vs: dict) -> int:
        v = self._from_vibe(self.cfg["steps"].get("max_from"), vs, "max_steps")
        return max(0, int(v))

    def _step_size(self, vs: dict) -> float:
        return float(self._from_vibe(self.cfg["steps"].get("size_from"), vs, "step_size"))

    @staticmethod
    def _from_vibe(spec: Any, vs: dict, fallback_field: str) -> Any:
        if isinstance(spec, str) and spec in vs:
            v = vs[spec]
            return v if _num(v) is not None else vs[fallback_field]
        v = _num(spec)
        return v if v is not None else vs[fallback_field]

    def _role_value(self, spec: Any, vs: dict) -> Optional[float]:
        """A role field: a number, or the name of a vibe field to take it from."""
        if isinstance(spec, str):
            return _num(vs.get(spec)) if spec in vs else None
        return _num(spec)

    def _emphasis_of(self, arousal: float) -> str:
        i = self._emphasis
        edges = self.cfg["emphasis_edges"]
        while i < 2 and arousal >= edges[i] + EMPHASIS_HYST:
            i += 1
        while i > 0 and arousal < edges[i - 1] - EMPHASIS_HYST:
            i -= 1
        self._emphasis = i
        return contract.PALETTE_ROLES[i]

    def _lamp_role(self, dev: dict) -> tuple[str, dict]:
        lc = self.lamps_cfg
        rn = dev.get("role") if dev.get("role") in lc["roles"] else None      # a fixture's own role wins (Stage 5)
        if rn is None:
            rn = lc["placement_roles"].get(dev.get("placement") or "", None) if dev.get("placement") else None
        rn = rn or lc["default_role"]
        if rn is None or rn not in lc["roles"]:
            return "neutral", NEUTRAL_ROLE
        return rn, lc["roles"][rn]

    def _house_rgb(self, did: str, room: Any) -> pal.Rgb:
        """A lamp's house light: room's stored state for it, else its fixtures.yaml ``house`` (hex x intensity; a DMX
        fixture room knows nothing about, README S5.14), else show.yaml director.house (§8.4: warm white at 80 %)."""
        h = self.cfg["house"]
        fallback = self._fixture_house(did)
        if fallback is None:
            fallback = pal.scale_level(pal.white(h["white_k"]), h["level"])
        st = (room or {}).get("stored_restore") if isinstance(room, dict) else None
        v = st.get(did) if isinstance(st, dict) else None
        if isinstance(v, dict) and "value" in v and "on" not in v:
            v = v["value"]
        if isinstance(v, dict):
            if not v.get("on"):
                return (0.0, 0.0, 0.0)
            bri = _c01((_num(v.get("bri"), 100.0) or 0.0) / 100.0)
            if isinstance(v.get("xy"), (list, tuple)) and len(v["xy"]) == 2:
                c = pal.from_xy(*v["xy"])
            elif _num(v.get("mirek")):
                c = pal.white(1e6 / max(1.0, float(v["mirek"])))
            else:
                c = pal.white(h["white_k"])
            return pal.scale_level(c, bri)
        if isinstance(v, str) and v not in HOUSE_FOLLOWING:
            return (0.0, 0.0, 0.0)                         # the room's stored state is the lamp switched off
        return fallback

    def _fixture_house(self, did: str) -> Optional[pal.Rgb]:
        """fixtures.yaml's ``house`` for a registry lamp, as the look engine reads it (hex x intensity, intensity
        default 1.0); None when it has none, or it doesn't read."""
        hv = (self.lamps.get(did) or {}).get("house")
        if not isinstance(hv, dict):
            return None
        try:
            c = pal.rgb_of(str(hv.get("hex", "")))
        except ValueError:
            return None
        k = _num(hv.get("intensity", 1.0))
        if k is None:
            return None
        k = _c01(k)
        return (c[0] * k, c[1] * k, c[2] * k)

    def _compose(self, now_s: float, vs: dict, known: bool, grid: Grid, room: Any) -> None:
        m = self.music
        e, u, arousal = m["energy"], m["u"], m["arousal"]
        words = self._words(vs)
        pal_on = getattr(self, "pal_on", known)
        vp = getattr(self, "vp", vs) if pal_on else vs
        name, source = self._resolve_palette(vp) if pal_on else (None, "neutral")
        self._pal_chosen = name                           # the screens' palette follows the choice, not a stand-in
        look_pal, screen_roles = self._roles_for(name, source, vp)
        if name == contract.PALETTE_ART and ((self._art_ready() and not self._art_ok()) or not self._art_possible()):
            self._pal_chosen = look_pal.get("name")       # the art has no colour to give, or no screen has art to
                                                          # sample: the stand-in is the choice (the screens get it)
        emphasis = self._emphasis_of(arousal)
        look_pal["emphasis"] = emphasis
        xpr = self._express_now(now_s) if known else 0.0    # a section shown inside the look (§8.5)
        ux = _c01(u + xpr)
        sat = _lerp(vs["saturation"], 0.5 * u + 0.5 * arousal)
        contrast = _lerp(vs["contrast"], u)
        level = _lerp(vs["level"], ux)
        floor = vs["floor"]
        # how much the lights move follows the song's groove too (owner, 26 Nov: Dancing Queen against My Way; their
        # arousal and energy read alike, their groove doesn't): director.motion_groove of it, the rest as before
        mg = float(self.cfg["motion_groove"])
        g0, g1 = self.lights_cfg["programs"].get("accent_groove") or (0.0, 1.0)
        gr = _c01((self._groove - g0) / (g1 - g0))
        speed = _lerp(vs["motion"], (1.0 - mg) * arousal + mg * gr)
        amount = _lerp(vs["motion"], (1.0 - mg) * u + mg * gr)
        bf = self._brief()
        if bf is not None:                                # the song's idiom caps its movement (idioms.yaml motion_cap):
            cap = float(bf["entry"]["motion_cap"])        # a hushed song's patterns stay slow however loud it gets
            speed, amount = min(speed, cap), min(amount, cap)
        density = ux
        spread = _c01(amount + xpr)
        beat_lock = bool(vs["beat_lock"]) and grid.gate == "beat"
        # the build -> drop grammar (§8.5): lamps and DMX only; the screens below never read any of it
        sub, narrow, dip = 1.0, 0.0, None
        gram = known and self._grammar(vs, grid)
        mphase = self._phase_eff(now_s) if gram else contract.SECTION_PHASES[0]
        if gram:
            if mphase == "build" and self._build is not None:
                bp = self._build_progress()
                sat += (float(vs["saturation"][1]) - sat) * bp
                narrow = _c01(bp * float(self.cfg["build"]["narrow"]))
                sub = SUBDIVISIONS[self._build["idx"]]
            elif mphase == "drop" and self._drop_inside_s is not None:
                sat, density = float(vs["saturation"][1]), 1.0
            elif mphase == "breakdown":
                bd = self.cfg["breakdown"]
                floor = min(1.0, floor + bd["floor_add"])
                speed *= bd["motion_scale"]
                amount *= bd["motion_scale"]
                spread = _c01(amount + xpr)
                sat *= bd["saturation_scale"]
            a = self._armed
            if a is not None and grid.bar_s and now_s >= a["at_s"] - float(self.cfg["build"]["dip_bars"]) * grid.bar_s:
                dip = float(self.cfg["build"]["dip_level"])
        song_dip = None
        sd = self._song_dip
        if sd is not None and now_s >= sd["until"]:
            self._release_dip(now_s, "dark_max_s passed")    # never dark for long: back over in_s
            sd = None
        if sd is not None and pal_on:
            song_dip = _c01((now_s - sd["t0"]) / sd["out_s"])
        self._junction_env = self._junction_envs(now_s) if pal_on else []   # the one envelope lamps and rig read
        roles_key = (look_pal["name"], emphasis, tuple(r["hex"] for r in look_pal["roles"].values()),
                     tuple((sid, tuple(r["hex"] for r in sr.values())) for sid, sr in sorted(screen_roles.items())))
        roles_changed = self._roles_key is not None and roles_key != self._roles_key
        self._roles_key = roles_key
        self._screen_roles = screen_roles
        lamps: dict[str, contract.LampOut] = {}
        screens: dict[str, contract.ScreenOut] = {}
        colours: dict[str, pal.Rgb] = {}
        if pal_on:                                       # a palette resolves (a feel, or no_feel's): the devices' colours
            lamp_level = max(floor, level)
            if dip is not None:
                lamp_level = min(lamp_level, dip)        # pre-drop: the lamps dip (screens never do)
            # the song's junction and its moments (S5.17; moments.py): the same envelopes the rig's look engine reads,
            # so the lamps fade with the screens and the rig, and black out with them at a cold ending
            jf, _sz = phrasing.envelopes(now_s, None, list(self._junction_env) + list(self._mom_env or ()))
            lamp_level = _c01(lamp_level * jf)
            for i, (did, dev) in enumerate(sorted(self.lamps.items())):
                rname, rc = self._lamp_role(dev)
                if self.house:
                    rgb, lv_out = self._house_rgb(did, room), None
                else:
                    pr = self._ens_palette_role(did, now_s)  # docs/ENSEMBLE.md §5.4: contrast's side leans to a role
                    if pr is not None:
                        rc = {**rc, "palette_role": pr}
                    c = self._lamp_colour(dev, rc, look_pal, screen_roles, vs, sat, speed, amount, i, now_s, narrow)
                    lv_out = self.cfg["low"]["level"] if self.low else lamp_level
                    ks = self._ens_scale(did, "level", now_s) if not self.low and lv_out > floor else 1.0
                    if ks != 1.0:                            # an accompanying side sits dimmer, never under the floor
                        lv_out = floor + (lv_out - floor) * ks
                    rgb = pal.scale_level(c, lv_out)
                lv_rep = lv_out if lv_out is not None else max(rgb)
                colours[did] = rgb
                lamps[did] = {"role": rname, "screen": dev.get("screen"), "hex": pal.hex_of(rgb),
                              "rgb": [round(x, 4) for x in rgb], "level": round(lv_rep, 3)}
            for did, dev in sorted(self.screens.items()):
                roles = screen_roles.get(dev.get("screen") or "", look_pal["roles"])
                c = pal.full(pal.rgb_of(roles[emphasis]["hex"]))          # the screens rule: never scaled
                colours[did] = c
                screens[did] = {"hex": pal.hex_of(c), "rgb": [round(x, 4) for x in c]}
            self._moments_tick(now_s, grid)               # the song's stabs, stops and ending (moments.py)
            # the unison hit: an armed line's (from the line: predicted), or an unarmed drop's (now: nobody predicted
            # it); lamps only, never under House lights or Lights low. It goes out in LookData.hit, never in
            # palette_fn: each output takes it from its driver's caps (§5.4: Hue swells for an unforeseen drop)
            if self.house or self.low or not gram:
                self._hit = self._hit_want = None
            elif self._armed is not None:
                hb = float(self.cfg["build"]["hit_beats"]) * (grid.beat_s or 0.5)
                a_s = self._armed["at_s"]
                if now_s >= a_s - max(1.0, float(self.cfg["build"]["dip_bars"]) * (grid.bar_s or 2.0)):
                    # coloured from the dip on (it starts exactly at the line)
                    self._hit = (a_s, a_s + hb, self._hit_colours(look_pal, vs, now_s), True) if hb > 0 else None
            elif self._hit_want is not None:              # a moment's is known ahead (predicted: a step on its line)
                self._hit = (self._hit_want[0], self._hit_want[1], self._hit_colours(look_pal, vs, now_s),
                             bool(self._hit_want[2]) if len(self._hit_want) > 2 else False)
                self._hit_want = None
        accents = {"style": vs["accents"], "density": round(_c01(density), 3), "subdivision": sub,
                   "strobe": bool(vs["strobe"]), "beat_lock": beat_lock}
        if not pal_on and self.light_scene is not None:   # neutral: hands off, the lamps run show.yaml's looks.layers
            self.light_scene, self.light_scene_why, self._ls_reason = None, None, "first"
        try:
            self._room_light(lamps)                      # the groups' levels, for _programs_view below (§7.5)
        except Exception:                                # never fail the tick: nothing is brought down
            log.exception("room light: failed")
            self._group_level = {}
        tr = self._look_transition or self._transition(vs)
        self.look = {"t_ms": round(now_s * 1000.0, 1), "seq": self._look_seq, "look_id": f"L{self.look_n}",
                     "vibe": self._vibe_name, "mode": self.mode, "palette": look_pal, "level": round(level, 3),
                     "floor": round(floor, 3), "house": self.house, "low": self.low, "key_cct": vs["key_cct"],
                     "chroma_max": vs["chroma_max"], "lamp_chroma_max": vs["lamp_chroma_max"],
                     "saturation": round(sat, 3), "contrast": round(contrast, 3),
                     "motion": {"speed": round(speed, 3), "amount": round(amount, 3),
                                "idle": vs["idle_motion"]}, "accents": accents,   # idle: with no live beat
                     "spread": round(spread, 3), "change_rate": vs["change_rate"], "transition": tr,
                     "lamps": lamps, "screens": screens,
                     "dip": bool(pal_on and (dip is not None or song_dip is not None) and not self.house
                                 and not self.low),
                     "hit": self._hit_view(), "compose": self._cblock,
                     "arrival": self._arrival_view(now_s),      # a lift's wind-up and landing (phrasing.py)
                     # the song's stabs, stops and ending (moments.py), and the song junction (S5.17), as envelopes
                     "moments": (list(self._mom_env or ()) + list(self._junction_env or ())) or None,
                     "light_scene": self.light_scene, "light_scene_why": self.light_scene_why,
                     "light_scene_drop": dict(self._ls_drop) if self._ls_drop else None,
                     "flow": self._flow, "light_programs": self._programs_view()}      # docs/LIGHTS.md §7.2
        if self.ensemble is not None:                     # docs/ENSEMBLE.md §5.4: the look engine's (never on the bus)
            self.look["ensemble"] = self.ensemble.block()
            self.look["gestures"] = self.ensemble.recent(now_s)
        bars = 0
        if grid.ok and self.look_bar is not None:
            bars = max(0, grid.bar_at(now_s) - self.look_bar)
        phase = 0.0
        if self.look_started_s is not None:
            phase = _c01(bars / self._min_bars(vs)) if grid.ok else _c01((now_s - self.look_started_s)
                                                                          / max(1.0, vs["dwell_s"][1]))
        b = m.get("beliefs")
        sec_label = None
        if isinstance(b, dict) and isinstance(b.get("section"), dict) and \
                (_num(b["section"].get("conf"), 0) or 0) >= LLM_CONF and isinstance(b["section"].get("label"), str):
            sec_label = b["section"]["label"]
        section_ref = {"id": self.look_n, "label": sec_label, "phase": round(phase, 3), "bars_in_section": int(bars)}
        msec = (self._mc or {}).get("section") if isinstance((self._mc or {}).get("section"), dict) else None
        if msec is not None and isinstance(msec.get("id"), int):      # structure's section (README S4.8)
            bis, exp = _num(msec.get("bars_in_section")), _num(msec.get("expected_bars"))
            section_ref = {"id": int(msec["id"]),
                           "label": msec.get("label") if isinstance(msec.get("label"), str) else None,
                           "phase": round(_c01(bis / exp), 3) if bis is not None and exp else 0.0,
                           "bars_in_section": int(bis or 0)}
        dens = _c01(m["onsets"])
        r = _call(getattr(self.ctx, "rhythm", None))
        if isinstance(r, dict) and _num(r.get("t_ms")) is not None and _num(r.get("density")) is not None \
                and now_s - r["t_ms"] / 1000.0 <= RHYTHM_STALE_S:
            dens = _c01(r["density"])                    # the medium lane's onset density while it is fresh
        fam = vs["palette_family"] or (self.palettes.family(look_pal["name"]) if look_pal["name"] else None)
        # the renderer's energy and change_rate: a feel's own (its range, centre and follow amount compose them);
        # with no feel, the music's (2b's audit, 17 Oct: the neutral follow squeezed the energy to 0.25-0.75 and
        # change_rate sat at 0.5): the band energy (absolute base + swing) and the band row's change_rate (show.yaml
        # director.bands.words.*.change_rate). The lamps keep e.
        feel_on = self.known and self._vibe_name is not None
        e_dir = e if feel_on else _c01(_num(m.get("band_energy"), e) or 0.0)
        lplan = msec.get("plan") if msec is not None and isinstance(msec.get("plan"), dict) else None
        lkind = msec.get("kind") if lplan is not None and isinstance(msec.get("kind"), str) else None
        if lkind is not None and feel_on and getattr(self, "_int_ema", None) is None:
            e_dir = _c01(e_dir + self._section_lift())   # the karaoke section's shape, until the music's own is known
        e_dir = self._moment_energy(e_dir)               # nothing playing: the moment's own, low energy
        sc = self._song_char()
        if section_ref is not None and lkind is not None:
            section_ref["kind"] = lkind
        cr = vs["change_rate"] if feel_on or words.get("change_rate") is None else words["change_rate"]
        self.direction = {"t_ms": round(now_s * 1000.0, 1), "seq": self._dir_seq, "source": "show_service",
                          "note": f"show_service · {self._vibe_name}" if self._vibe_name else None,
                          "vibe": self._vibe_name, "moment": self._moment,
                          "energy": round(e_dir, 3), "pace": round(_c01(m["pace"]), 3),
                          "intensity": 1.0, "change_rate": round(cr, 3), "moods": words["moods"],
                          "genre": words["genre"], "genres": words.get("genres") or {},
                          "transition_style": words["transition_style"],
                          "palette_family": fam,
                          "fx": {"density": round(_c01(0.1 + 0.8 * e_dir), 3),
                                 "rate": round(_c01(0.05 + 0.85 * e_dir), 3),
                                 "stages": None, "moods": words["fx_moods"]},
                          "arousal": round(arousal, 3), "tension": round(_c01(m["tension"]), 3),
                          "section": section_ref,
                          "density": round(dens, 3),
                          "hold": self._held(),
                          "valence": _r3((sc or {}).get("valence", (self._mc or {}).get("valence"))),
                          "organic": _r3((sc or {}).get("organic", (self._mc or {}).get("acoustic"))),
                          "art": words.get("art"),
                          "groove": round(_c01(m["drive"] * (grid.conf if grid.gate != "none" else 0.0)), 3),
                          "beat_lock": beat_lock, "loose": bool(vs["beat_lock"]) and m["fresh"] and grid.gate != "beat",
                          "flow": self._flow,                    # docs/LIGHTS.md §4.1
                          # the song's treatment (README S5.33): the renderer's favoured and rested scene families,
                          # and, while a feel changes the looks, its dwell window (the show decides when)
                          # (while nothing plays: the screens' own scenes for the moment, when any is tagged so)
                          "scene_favour": self._moment_favour() or (self.treat.plan or {}).get("favour"),
                          "scene_avoid": (self.treat.plan or {}).get("avoid"),
                          "dwell_s": (self._karaoke_dwell(lplan) if lplan is not None
                                      else self._screens_dwell(vs) if feel_on else None),
                          # who cues the scene changes: this director's look_change, on every layer (contract.CUES)
                          "cues": "director" if feel_on and self.cfg["cues"] == "director" else None}
        if self.ensemble is not None:
            self.direction["ensemble"] = self.ensemble.block()   # docs/ENSEMBLE.md §8: roles, staggers per screen
        if self.cfg["compose"]["mode"] == comp.DRIVE:
            self._drive_direction(self.direction, vs)     # README S5.18: drive only
        self._words_now = words
        if not pal_on:
            return
        if not known and self._pal is None:
            self._entry_fade = True                       # no feel, first colours: fade in from the house light
        # palette_fn: glide to the new colours
        if self._entry_fade:
            self._entry_fade = False
            start = None                                    # another vibe was on: cross over from what shows now
            if self._pal is None:                           # from neutral: the lamps were at their house state
                start = {did: self._house_rgb(did, room) for did in self.lamps}
                start.update({did: colours[did] for did in self.screens if did in colours})
            self._set_colours(colours, now_s, float(self.cfg["entry_fade_s"]), start=start)
        elif self._fade_s is not None:
            d = self._fade_s
            self._fade_s = None
            self._set_colours(colours, now_s, d)
        elif self._house_toggled is not None:
            d = self._house_toggled
            self._house_toggled = None
            self._set_colours(colours, now_s, d)
        else:
            self._set_colours(colours, now_s, ROLE_GLIDE_S if roles_changed else GLIDE_S)

    def _lamp_colour(self, dev: dict, rc: dict, look_pal: dict, screen_roles: dict, vs: dict, sat: float,
                     speed: float, amount: float, idx: int, now_s: float, narrow: float = 0.0) -> pal.Rgb:
        """One lamp at full value from its role's fields (no role is known by name): the palette role (moved on by the
        look's variation when the role moves), a slow drift toward the next role, a build's narrowing toward the
        accent (``narrow``, §8.5), x saturation, white first where the role has a white (its chroma cap then limits
        the tint's distance from that white: ``white_tint``), else the chroma cap, then the hues to avoid."""
        pr = rc.get("palette_role") if rc.get("palette_role") in contract.PALETTE_ROLES else "base"
        moving = bool(rc.get("motion"))
        if moving and self.variation:
            pr = contract.PALETTE_ROLES[(contract.PALETTE_ROLES.index(pr) + self.variation) % 3]
        roles = look_pal["roles"]
        if rc.get("follow_screen") and dev.get("screen") in screen_roles:
            roles = screen_roles[dev["screen"]]
        nb = contract.PALETTE_ROLES[(contract.PALETTE_ROLES.index(pr) + 1) % 3]
        depth = 0.0
        if moving and amount > 0.0:
            period = 120.0 + (15.0 - 120.0) * _c01(speed)          # one slow drift: 120 s .. 15 s a cycle
            ph = (now_s / period + idx * 0.5 * _c01(amount)) % 1.0
            depth = 0.5 * _c01(amount) * (0.5 - 0.5 * math.cos(2.0 * math.pi * ph))
        wk = self._role_value(rc.get("white_k"), vs)
        cm = self._role_value(rc.get("chroma_max"), vs)
        ah = rc.get("avoid_hues")
        nq = round(_c01(narrow) / QUANT)
        key = (roles[pr]["hex"], roles[nb]["hex"] if depth else None, round(depth / QUANT),
               round(sat / QUANT), wk, cm, tuple(tuple(x) for x in ah) if ah else None,
               (roles["accent"]["hex"], nq) if nq else None)
        hit = self._colour_cache.get(key)
        if hit is not None:
            self._colour_cache.move_to_end(key)
            return hit
        q_sat, q_depth = key[3] * QUANT, key[2] * QUANT
        c = pal.full(pal.rgb_of(roles[pr]["hex"]))
        if q_depth > 0.0:
            c = pal.full(pal.mix(c, pal.full(pal.rgb_of(roles[nb]["hex"])), q_depth))
        if nq:
            c = pal.full(pal.mix(c, pal.full(pal.rgb_of(roles["accent"]["hex"])), nq * QUANT))
        c = pal.scale_saturation(c, q_sat)
        if wk is not None:                                          # white first, tinted toward the colour, the
            c = white_tint(pal.white(wk), c, q_sat, cm)             # tint at most cm from the white (S5.14)
        elif cm is not None:
            c = pal.limit_chroma(c, cm)
        if ah:
            c = pal.avoid_hues(c, ah)
        c = pal.full(c)
        self._colour_cache[key] = c
        if len(self._colour_cache) > COLOUR_CACHE:
            self._colour_cache.popitem(last=False)
        return c

    # -- composition and balance (README S5.18; compose.py) ------------------------------------------------------------------
    def _check_response(self, force: bool = False) -> None:
        """stream_service's config/live/music_response.json (75's file; show.yaml director.compose.response_file):
        its tempo.fold_min / fold_max, the ONE tempo fold, read again when it changes (mtime; never a second range
        here). Missing or bad: compose.FOLD_DEFAULT [70, 180), and the compose view says why."""
        rf = str(self.cfg["compose"]["response_file"])
        lo0, hi0 = comp.FOLD_DEFAULT
        path = pathlib.Path(rf).expanduser()
        if not path.is_absolute():
            path = contract.REPO_ROOT / path
        try:
            st = path.stat()
            sig: tuple = (str(path), st.st_mtime_ns, st.st_size)
        except OSError as e:
            sig = (str(path), None, None)
            if force or sig != self._resp_sig:
                self._resp_sig, self._fold = sig, comp.FOLD_DEFAULT
                self._resp_problem = f"{rf}: {e.strerror or e}: the tempo folds into [{lo0:g}, {hi0:g})"
            return
        if not force and sig == self._resp_sig:
            return
        self._resp_sig = sig
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            t = data.get("tempo") if isinstance(data, dict) else None
            lo = _num(t.get("fold_min")) if isinstance(t, dict) else None
            hi = _num(t.get("fold_max")) if isinstance(t, dict) else None
            if lo is None or hi is None or not 0.0 < lo < hi:
                raise ValueError(f"tempo.fold_min / fold_max {lo!r} / {hi!r} are not 0 < min < max")
            self._fold, self._resp_problem = (lo, hi), None
        except Exception as e:                           # noqa: BLE001  degrade, never refuse
            self._fold = comp.FOLD_DEFAULT
            self._resp_problem = f"{rf}: {type(e).__name__}: {e}: the tempo folds into [{lo0:g}, {hi0:g})"

    def _limits(self) -> dict:
        """The limits table in use (compose.table): the feel's compose block, else show.yaml director.compose.defaults
        (no feel, or a feel without one). Cached per (vibes load, feel, settings); its validator lines go to the
        snapshot's compose view."""
        cm = self.cfg["compose"]
        name = self._vibe_name if self.known else None
        key = (getattr(self.vibes, "generation", 0), name, self._cfg_gen)
        if key != self._ctab_key:
            self._ctab_key = key
            get = getattr(self.vibes, "compose_limits", None)
            lim = get(name) if (get is not None and name is not None) else None
            self._csrc = "feel" if lim is not None else "defaults"
            self._ctab = comp.table(lim if lim is not None else cm["defaults"])
            w = dict(cm["weights"])                        # the validator's W: the largest a class can take
            dyn = [float(r["dynamics"]) for r in self.lamps_cfg["roles"].values()
                   if _num(r.get("dynamics")) is not None]
            if dyn:
                w[comp.LAMPS] = max([float(w.get(comp.LAMPS, 1.0))] + dyn)
            self._cval = comp.validate(self._ctab, w, f"vibes.{name}.compose" if lim is not None
                                       else "director.compose.defaults")
        return self._ctab

    def _weight(self, cls: str, rc: Optional[dict]) -> float:
        """W: a lamp role's own ``dynamics`` (show.yaml lamps.roles), else director.compose.weights.<class>."""
        w = _num((rc or {}).get("dynamics"))
        return w if w is not None else float(self.cfg["compose"]["weights"].get(cls, 1.0))

    def _compose_plan(self, now_s: float, dt: float, room: Any) -> None:
        """The composer's plan for this tick (README S5.18), before the look is composed: compose.step on this tick's
        inputs, the enabled set (compose.enabled: live screens, members exactly dmx), each enabled appliance's plan
        and the classes' nominal plans (room.direction and the lamps without a plan of their own take those). Only
        reads: what it builds goes out as LookData.compose, and in drive mode through ``_drive_direction`` and
        ``_plan_out``."""
        cm = self.cfg["compose"]
        m = self.music
        f = self._feat_now
        pv = m.get("pv")
        piano = _c01(_num(pv.get("velocity"), 0.5) or 0.0) if m.get("playing") and isinstance(pv, dict) else None
        phase = self._phase_eff(now_s)
        if self._end_armed is not None and now_s > self._end_armed + END_FADE_S:
            self._end_armed = None
        inp = comp.Inputs(now_s=now_s, dt=dt, fresh=bool(m.get("fresh")),
                          gate=_num(f.get("gate")) if f else None, lufs_s=_num(f.get("lufs_s")) if f else None,
                          liveness=self.lv, piano=piano, talking=self._situation("talking") is True,
                          fade=phase == "outro" or self._end_armed is not None, tension=self._tension or 0.0,
                          build=self._build_progress() if phase == "build" else 0.0)
        terms = comp.step(self._cstate, inp, cm)
        tab = self._limits()
        scr_on, mem_on = comp.enabled(room)
        scr_view = room.get("screens") if isinstance(room, dict) and isinstance(room.get("screens"), dict) else {}
        hold_lamps = bool(self.house or self.low)
        w_scr = self._weight(comp.SCREENS, None)
        apps: dict[str, dict] = {}
        for sid in scr_on:
            cut = bool((scr_view.get(sid) or {}).get("cutting"))     # the cut guard (step 3: the MasterBus's own)
            apps[sid] = comp.plan_one(terms, tab, cm, comp.SCREENS, weight=w_scr, hold=cut)[0]
        lamps: dict[str, tuple[float, float]] = {}
        for mid in mem_on:
            _rn, rc = self._lamp_role(self.lamps.get(mid) or {})
            v = comp.plan_one(terms, tab, cm, comp.LAMPS, weight=self._weight(comp.LAMPS, rc), hold=hold_lamps)[0]
            apps[mid] = v
            lamps[mid] = (v[comp.LEVEL], v[comp.PULSE])
        sv, ss, sq, sh = comp.plan_one(terms, tab, cm, comp.SCREENS, weight=w_scr)
        _rn, rc0 = self._lamp_role({})                     # the default role's weight
        lv = comp.plan_one(terms, tab, cm, comp.LAMPS, weight=self._weight(comp.LAMPS, rc0), hold=hold_lamps)[0]
        lamps["*"] = (lv[comp.LEVEL], lv[comp.PULSE])
        self._cnom = {comp.SCREENS: sv, comp.LAMPS: lv}
        self._clamps = lamps
        loud, rlu = terms["loud"], terms["range_lu"]
        self._cblock = {"mode": cm["mode"], "limits": self._csrc,
                        "appliances": {k: comp.rounded(v) for k, v in apps.items()},
                        "nominal": {k: comp.rounded(v) for k, v in self._cnom.items()},
                        "balance": {"loud": round(loud, 3) if loud is not None else None,
                                    "range": round(terms["range"], 3), "range_lu": round(rlu, 2) if rlu is not None
                                    else None, "lift": comp.rounded(terms["lift"]), "s": comp.rounded(ss),
                                    "quiet": comp.rounded(sq), "h": comp.rounded(sh),
                                    "liveness": round(terms["liveness"], 3), "fade": terms["fade"]},
                        "enabled": scr_on + mem_on}

    def _drive_direction(self, d: dict, vs: dict) -> None:
        """Drive mode only (README S5.18): room.direction's intensity is the screens' music depth, and it gains
        pulse_depth and peak. Observe never calls this, so the message stays exactly as it was."""
        sv = (self._cnom or {}).get(comp.SCREENS)
        if sv is None:
            return
        d["intensity"] = round(_c01(sv[comp.DEPTH]), 3)
        d["pulse_depth"] = round(max(0.0, sv[comp.PULSE]), 3)
        d["peak"] = self._peak(vs)

    def _peak(self, vs: dict) -> dict:
        """room.direction.peak, the build/drop words (the renderer's build pick, from step 3): the feel's energy top,
        its own moods and transition style when it sets them, else the top energy band's (show.yaml director.bands),
        else the vibe's neutral."""
        b = self.cfg.get("bands")
        top = (b["table"][-1] if b and b.get("table") else None) or {}
        feel = self._vibe_name is not None and self.known
        moods = list(vs["moods"]) if feel and vs["moods"] else list(top.get("moods") or vs["moods"])
        style = (vs["transition_style"] if feel else None) or top.get("transition_style") or vs["transition_style"]
        return {"energy": round(float(vs["energy"][1]), 3), "moods": moods, "transition_style": style}

    def _plan_out(self, depth: Optional[float]) -> None:
        """Drive mode (README S5.18): artnet_out's lamps take ``set_look_out(plan=...)``: ``depth`` (the accent depth
        before the clock's gate; None with no feel: artnet_out keeps its own), ``middle_depth`` (show.yaml
        looks.middle_depth: the clock's dmx rung) and each lamp's (level, pulse), "*" for one without its own plan.
        Sent when it moves by director.compose.smooth.deadband or more. Observe: nothing, and a plan sent before is
        cleared once (``plan={}``), so artnet_out is exactly as before."""
        cm = self.cfg["compose"]
        if cm["mode"] != comp.DRIVE or self._clamps is None:
            if self._plan_sent is not None:
                self._plan_sent = None
                _call(self.ctx.set_look_out, plan={})
            return
        plan = {"depth": None if depth is None else round(float(depth), 3), "middle_depth": self._middle_depth,
                "lamps": {k: (round(lv, 3), round(pu, 3)) for k, (lv, pu) in self._clamps.items()}}
        last = self._plan_sent
        db = float(cm["smooth"]["deadband"])
        moved = (last is None or last["depth"] != plan["depth"] or last["middle_depth"] != plan["middle_depth"]
                 or last["lamps"].keys() != plan["lamps"].keys()
                 or any(abs(a - b) >= db - 1e-9 for k, v in plan["lamps"].items()
                        for a, b in zip(v, last["lamps"][k])))
        if moved:
            self._plan_sent = plan
            _call(self.ctx.set_look_out, plan=plan)

    # -- look_fn (Stage 5: the rig's look engine, any thread) ----------------------------------------------------------------
    def look_fn(self) -> Optional[contract.LookData]:
        """The latest LookData, swapped by reference each compose (README S5.8): the look engine's ``look_fn``."""
        return self.look

    def _hit_view(self) -> Optional[contract.LookHit]:
        """LookData.hit: the drop's unison hit while it lasts (README S5.14), or None."""
        h = self._hit
        if h is None:
            return None
        return {"t0_ms": round(h[0] * 1000.0, 1), "t1_ms": round(h[1] * 1000.0, 1), "predicted": bool(h[3]),
                "swell_ms": float(self.cfg["build"]["hit_swell_ms"]),
                "lamps": {k: [round(x, 4) for x in v] for k, v in h[2].items()}}

    # -- palette_fn (the rig's look engine, and show-artnet; any thread) ------------------------------------------------------
    def palette_fn(self, t_s: float) -> Optional[dict[str, tuple[float, float, float]]]:
        """The director's colours at ``t_s`` (crossfades, House, Low, dips). The drop's unison hit is not in it: it
        is LookData.hit, which each output takes by its caps (looks.py), and ``maestro_palette_fn`` for the virtual
        Maestro (README S5.14). A quiet room with no feel keeps its colours too (09's audit F3, 21 Oct: the director
        always resolves a palette; artnet_out holds them steady), never artnet_out's P0 idle."""
        p = self._pal
        if p is None:
            return None
        t0, t1, frm, to, frm_lab, to_lab = p
        if t_s >= t1:
            return to
        if t_s <= t0:
            return frm
        x = (t_s - t0) / (t1 - t0)
        out = dict(to)
        for k, la in frm_lab.items():                       # only the devices that move
            out[k] = pal.mix_lab(la, to_lab[k], x)
        return out

    def maestro_palette_fn(self, t_s: float) -> Optional[dict[str, tuple[float, float, float]]]:
        """artnet_out's palette_fn (show-artnet, any thread): ``palette_fn`` with the drop's hit laid over the lamps
        as an output without hits takes it, since the virtual Maestro's lamp channels are what room streams to Hue
        (P0-P4): a predicted drop line's hit exactly at the line, an unforeseen drop's as a slow swell (§5.4;
        contract.hit_weight, the look engine's own rule). Screens never carry it. Then the ensemble's gestures on
        their lamps (docs/ENSEMBLE.md §7.1)."""
        out = self.palette_fn(t_s)
        h = self._hit
        if out is None or h is None:
            return self._ens_gestures(out, t_s)
        w = contract.hit_weight(t_s, h[0], h[1], bool(h[3]), float(self.cfg["build"]["hit_swell_ms"]) / 1000.0)
        if w <= 0.0:
            return self._ens_gestures(out, t_s)
        out = dict(out)
        for k, c in h[2].items():
            out[k] = tuple(c) if w >= 1.0 else pal.mix(out.get(k) or (0.0, 0.0, 0.0), c, w)   # OKLab, as looks.py
        return self._ens_gestures(out, t_s)

    def _ens_gestures(self, out: Optional[dict], t_s: float) -> Optional[dict]:
        """docs/ENSEMBLE.md §7.1: each lights part brightens its lamps toward full value and its colour by
        contract.gesture_weight at ``t_s`` (the lamps' photon time), as Hue takes it: a predicted part rises over the
        virtual lamps' min attack to peak at its moment, a reactive one swells; HTP-like, in OKLab. Guarded: any
        error leaves the colours as they were."""
        ep = self._ens_lamps
        if out is None or not ep or self.ensemble is None:
            return out
        try:
            vl = self.ensemble.cfg["gestures"]["virtual_lamps"]
            got = None
            for at, s, shape, pred, rgb, dur, lamps in ep:
                w = contract.gesture_weight(t_s, at, shape, step=pred, min_attack_s=vl["min_attack_ms"] / 1000.0,
                                            swell_s=vl["swell_ms"] / 1000.0, dur_s=dur) * s * float(shape["depth"])
                if w <= 0.0:
                    continue
                if got is None:
                    got = dict(out)
                for k in lamps & got.keys():
                    own = pal.full(got[k])
                    tgt = own if rgb is None else pal.full(pal.mix(own, rgb, float(shape["colour_depth"])))
                    got[k] = pal.mix(got[k], tgt, min(1.0, w))   # toward full value and the part's colour
            return got if got is not None else out
        except Exception:                                 # noqa: BLE001  never fails a frame
            log.debug("ensemble: maestro gestures failed", exc_info=True)
            return out

    def _set_colours(self, new: dict[str, pal.Rgb], now_s: float, dur: float,
                     start: Optional[dict[str, pal.Rgb]] = None) -> None:
        p = self._pal
        if start is None and p is not None:
            to = p[3]
            if to.keys() == new.keys() and all(max(abs(a - b) for a, b in zip(to[k], new[k])) < 1e-4 for k in new):
                return
            start = self.palette_fn(now_s) or {}
            t1_prev = p[1]
        else:
            t1_prev = now_s
        start = start or {}
        frm = {k: tuple(start.get(k, v)) for k, v in new.items()}
        t1 = max(now_s + max(0.0, dur), t1_prev)
        to = {k: tuple(v) for k, v in new.items()}
        moving = [k for k in to if frm[k] != to[k]]
        self._pal = (now_s, t1, frm, to, {k: pal.to_oklab(frm[k]) for k in moving},
                     {k: pal.to_oklab(to[k]) for k in moving})

    # -- outputs ---------------------------------------------------------------------------------------------------------------
    def _publish(self, type_: str, data: dict) -> None:
        try:
            self.ctx.publish({"type": type_, "data": data})
            self.published += 1
        except Exception:
            pass

    @staticmethod
    def _differs(a: Optional[dict], b: dict, numeric: tuple[str, ...], words: tuple[str, ...]) -> bool:
        if a is None:
            return True
        for k in numeric:
            x, y = a, b
            for part in k.split("."):
                x = x.get(part) if isinstance(x, dict) else None
                y = y.get(part) if isinstance(y, dict) else None
            if (x is None) != (y is None) or (x is not None and abs(float(x) - float(y)) >= 0.02):
                return True
        for k in words:
            if a.get(k) != b.get(k):
                return True
        return False

    def _outputs(self, now_s: float, vs: dict, known: bool, grid: Grid) -> None:
        rep = self.cfg["republish_s"]
        d = self.direction
        if d is not None:
            sec_a = (self._last_direction or {}).get("section") or {}
            # intensity is 1.0 and pulse_depth / peak absent in observe (README S5.18), so the cadence is as before
            changed = self._differs(self._last_direction, d,
                                    ("energy", "pace", "intensity", "pulse_depth", "change_rate", "arousal", "tension",
                                     "density", "groove", "fx.density", "fx.rate"),
                                    ("vibe", "moods", "genre", "transition_style", "palette_family", "beat_lock",
                                     "loose", "peak", "scene_favour", "scene_avoid", "dwell_s")) or \
                sec_a.get("id") != d["section"]["id"] or sec_a.get("label") != d["section"]["label"] or \
                (self._last_direction or {}).get("fx", {}).get("moods") != d["fx"]["moods"] or \
                self._flow_moved(self._last_direction, d) or \
                self._ens_moved(self._last_direction, d)             # docs/ENSEMBLE.md §5.5: a new form at once
            if changed or now_s - self._dir_pub_s >= rep:
                self._dir_seq += 1
                d["seq"] = self._dir_seq
                self._publish(contract.ROOM_DIRECTION, d)
                self._last_direction = d
                self._dir_pub_s = now_s
        lk = self.look
        if lk is not None:
            a = self._last_look
            changed = self._force_look or self._differs(
                a, lk, ("level", "floor", "saturation", "contrast", "motion.speed", "motion.amount",
                        "accents.density", "spread"), ("look_id", "vibe", "house", "low", "palette",
                                                       "light_scene")) or (
                a is not None and (a.get("accents", {}).get("beat_lock") != lk["accents"]["beat_lock"]
                                   or self._lamps_moved(a, lk))) or self._flow_moved(a, lk)
            self._force_look = False
            if changed or now_s - self._look_pub_s >= rep:
                self._look_seq += 1
                lk["seq"] = self._look_seq
                self._publish(contract.ROOM_LOOK, {k: v for k, v in lk.items() if k != "gestures"} if "gestures" in lk
                              else lk)                    # docs/ENSEMBLE.md §5.5: gestures go as room.gesture
                self._last_look = lk
                self._look_pub_s = now_s
        if not known:
            self._plan_out(None)                          # drive: the lamps' plan, artnet_out keeping its own depth
            return
        # The accent depth (§8.5), and how each reader takes it (README S5.14): ``hue_depth`` is 0 unless the clock's
        # gate is beat (the virtual Maestro's Hue swell, and the look engine's Hue parity); ``beat_depth`` is the same
        # depth before the gate, so DMX stays beat-locked at the clock's middle confidence (§5.4: the engine reads
        # the gate itself); ``beat_lock`` is the vibe's own (artnet_out's clock is gated at beat by itself).
        vibe_lock = bool(vs["beat_lock"])
        depth = 0.0
        if vibe_lock and self._phrase_passed and not self.house and not self.low:
            depth = self.cfg["accent_depth"].get(vs["accents"], 0.0)
            lvl = self.look["level"] if self.look else 1.0
            if lvl > 0:
                depth = min(depth, max(0.0, 1.0 - vs["floor"] / lvl))
            depth *= self._ens_lights_pulse(now_s)        # docs/ENSEMBLE.md §5.4: the form's pattern reads
        out = (round(depth if grid.gate == "beat" else 0.0, 3), vibe_lock, round(depth, 3))
        if out != self._look_out:
            self._look_out = out
            _call(self.ctx.set_look_out, hue_depth=out[0], beat_lock=out[1], beat_depth=out[2])
        self._plan_out(depth)                             # drive only (README S5.18): the depth before the gate
        ref = vs["loudness_ref_lufs"]
        if ref is not None and ref != self._gate_ref:
            self._gate_ref = ref
            _call(self.ctx.set_gate_ref, float(ref))
        elif ref is None and self._gate_ref is not None:
            if self._gate_ref != GATE_REF_DEFAULT_LUFS:
                _call(self.ctx.set_gate_ref, GATE_REF_DEFAULT_LUFS)
            self._gate_ref = None

    @staticmethod
    def _lamps_moved(a: dict, b: dict) -> bool:
        for key in ("lamps", "screens"):
            la, lb = a.get(key) or {}, b.get(key) or {}
            if la.keys() != lb.keys():
                return True
            for k in lb:
                if max(abs(x - y) for x, y in zip(la[k]["rgb"], lb[k]["rgb"])) >= 0.05:
                    return True
        return False

    # -- reloads and fetches ---------------------------------------------------------------------------------------------------
    def _check_patch(self, force: bool = False) -> None:
        try:
            st = self.patch_path.stat()
            sig = (st.st_mtime_ns, st.st_size)
        except OSError as e:
            self.patch_error = f"{self.patch_path.name}: {e.strerror or e}"
            return
        if not force and sig == self._patch_sig:
            return
        self._patch_sig = sig
        try:
            import yaml
            with open(self.patch_path, encoding="utf-8") as f:
                lamps, screens = parse_patch(yaml.safe_load(f))
        except Exception as e:
            self.patch_error = f"{self.patch_path.name}: {type(e).__name__}: {e} (the last good layout stays)"
            return
        self.patch_error = None
        self._patch_layout = (lamps, screens)
        self._apply_layout()

    def _check_rig(self) -> None:
        """Stage 5 (README S5.8): the lamps and screens from the fixture registry (ctx.rig, read by reference each
        tick), so a fixture added to fixtures.yaml gets the director's colours; patch.yaml's without one. The ids are
        the same for the six existing devices, so nothing changes for them."""
        view = _call(getattr(self.ctx, "rig", None))
        if view is self._rig_seen:
            return
        self._rig_seen = view
        try:
            self._rig_layout = layout_from_rig(view)
        except Exception:                                # noqa: BLE001  a malformed view: patch.yaml's layout
            log.exception("director: the registry's layout couldn't be read; patch.yaml's stays")
            self._rig_layout = None
        self._apply_layout()

    def _apply_layout(self) -> None:
        if self._rig_layout is not None:
            self.lamps, self.screens = self._rig_layout
            self.lamps_from = "fixtures.yaml"
        else:
            self.lamps, self.screens = self._patch_layout
            self.lamps_from = "patch.yaml"

    def _art_in_play(self) -> bool:
        if not getattr(self, "pal_on", self.known):
            return False
        return (self.palette_pick == contract.PALETTE_ART or self.palette_name == contract.PALETTE_ART
                or contract.PALETTE_ART in getattr(self, "vp", self.vs)["palettes"])

    def _fetches(self, now_s: float) -> None:
        self._art_sids = self._art_ids(_call(self.ctx.room))
        loop, get = self.ctx.loop, self.ctx.room_get
        if loop is None or get is None:
            return
        if not self._pic_busy and now_s >= self._pic_next:
            self._pic_next = now_s + (PICTURE_POLL_S if self.pal_on else PICTURE_IDLE_POLL_S)
            self._pic_busy = True
            self._spawn(loop, self._fetch_picture())
        if not self._cat_busy and now_s >= self._cat_next:
            self._cat_next = now_s + CATALOG_POLL_S
            self._cat_busy = True
            self._spawn(loop, self._fetch_catalog())
        if not self._art_busy and now_s >= self._art_next and self._art_in_play():
            self._art_next = now_s + max(1.0, float(self.cfg["art"]["poll_s"]))
            sids = list(self._art_sids)
            if sids:
                self._art_busy = True
                self._spawn(loop, self._fetch_art(sids))

    def _spawn(self, loop: Any, coro: Any, busy: Optional[str] = None) -> None:
        try:
            task = loop.create_task(coro)
        except Exception:
            coro.close()
            if busy == "screens":
                self._scr["busy"] = False
            elif busy == "treatment":
                self.treat._ai_busy = False
            else:
                self._cat_busy = self._art_busy = False
            return
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _fetch_picture(self) -> None:
        """What the first live screen shows and has queued next (the renderer's GET /api/sessions, through room)."""
        try:
            st, body = await self.ctx.room_get(RENDERER_SESSIONS_PATH)
            if st != 200 or not body:
                return
            got = json.loads(body)
            ss = got.get("sessions") if isinstance(got, dict) else got
            live = sorted((x for x in ss or [] if isinstance(x, dict) and x.get("state") in ("live", "entering")),
                          key=lambda x: str(x.get("screen")))
            if not live:
                self._pic = None
                return
            x = live[0]
            up = x.get("upnext") if isinstance(x.get("upnext"), dict) else {}
            nxt = next((u.get("scene") for u in up.get("scenes") or [] if isinstance(u, dict) and u.get("scene")),
                       None)
            fx = x.get("fx") if isinstance(x.get("fx"), dict) else {}
            names = [str(e.get("effect") or e.get("name") or e.get("preset")) for e in fx.get("stack") or []
                     if isinstance(e, dict)]
            self._pic = {"at": self._mono(), "screen": x.get("screen"), "now": x.get("scene"), "next": nxt,
                         "fx": names}
        except asyncio.CancelledError:
            raise
        except Exception:                                 # noqa: BLE001 - no picture: the lights go by the music
            log.debug("picture: fetch failed", exc_info=True)
        finally:
            self._pic_busy = False

    def _picture(self, which: str = "now") -> Optional[dict]:
        """The facts (picture.Facts.of) of the scene the screens show ``now`` or have queued ``next`` (``next`` falls
        back to now); None with no fresh picture."""
        p = self._pic
        if p is None or self._mono() - p["at"] > PICTURE_STALE_S:
            return None
        f = self.pic_facts.of(p.get(which) or p.get("now"))
        if which != "now" and f is not None and all(f.get(k) is None for k in ("dir", "pace", "busy")):
            f = self.pic_facts.of(p.get("now")) or f      # nothing known of the queued scene: the one showing
        return f

    def _picture_view(self) -> Optional[dict]:
        p = self._pic
        if p is None:
            return None
        return {"screen": p.get("screen"), "now": self.pic_facts.of(p.get("now")),
                "next": self.pic_facts.of(p.get("next")), "fx": list(p.get("fx") or ()),
                "age_s": round(self._mono() - p["at"], 1), "facts_error": self.pic_facts.error}

    async def _fetch_catalog(self) -> None:
        try:
            st, body = await self.ctx.room_get(RENDERER_CATALOG_PATH)
            if st != 200 or not body:
                self.palettes.api_failed(f"GET {RENDERER_CATALOG_PATH}: {st or 'unreachable'}")
                return
            loop = asyncio.get_running_loop()
            block = await loop.run_in_executor(None, pal.block_from_catalog, body)
            try:                                          # the treatment's scene families (README S5.33)
                self.treat.index.ingest(await loop.run_in_executor(None, json.loads, body))
                rst, rbody = await self.ctx.room_get(RATINGS_PATH)
                if rst == 200 and rbody:
                    self.treat.index.ingest_ratings(json.loads(rbody))
            except asyncio.CancelledError:
                raise
            except Exception as e:                        # noqa: BLE001 - the palettes still load
                self.treat.index.error = f"{type(e).__name__}: {e}"
            if block is None:
                self.palettes.api_failed("the renderer's catalog had no palettes block")
                return
            self.palettes.ingest(block)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.palettes.api_failed(f"{type(e).__name__}: {e}")
        finally:
            self._cat_busy = False

    async def _http_get(self, url: str) -> tuple[int, bytes]:
        """An art source outside room (director.art.sources): (status, body); (0, b"") on any failure."""
        try:
            import aiohttp
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5.0)) as s:
                async with s.get(url) as r:
                    return r.status, (await r.read() if r.status == 200 else b"")
        except asyncio.CancelledError:
            raise
        except Exception:                                # noqa: BLE001
            return 0, b""

    async def _fetch_art(self, sids: list[str]) -> None:
        try:
            loop = asyncio.get_running_loop()
            k = max(1, int(self.cfg["art"]["colours"]))
            errors = []
            for sid in sids:
                got = None
                for tmpl in self.cfg["art"]["sources"]:
                    path = tmpl.format(id=urllib.parse.quote(sid, safe=""))
                    if path.startswith(("http://", "https://")):
                        st, body = await self._http_get(path)
                    else:
                        st, body = await self.ctx.room_get(path)
                    if st == 200 and body:
                        got = await loop.run_in_executor(None, pal.from_image, body, k)
                        if got:
                            break
                if got:
                    self.art[sid] = {"colours": got, "roles": pal.roles_from(got), "at_s": self._mono()}
                else:
                    errors.append(sid)
            self._art_error = f"no still for {', '.join(errors)}" if errors else None
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self._art_error = f"{type(e).__name__}: {e}"
        finally:
            self._art_busy = False

    # ================================================================================================================
    # nudges and the API (show-brain, through brain.call)
    # ================================================================================================================
    def set_target(self, body: Any, source: str = "api") -> contract.VibeReadback:
        """PUT /api/v1/vibe (and DELETE: ``None``). Degrade, never refuse: the target is kept as asked (an unknown vibe
        plays neutral, a bad override is dropped; the read-back's ``problems`` say so); ``{"vibe": null}`` or None
        is neutral, so the room's put-back of "no feel" lands. ValueError only for a body that isn't a target."""
        tgt = self.vibes.check_target(body)
        if tgt != self.target:
            self._log_event("target", {"from": self.target, "to": tgt, "source": source,
                                       "problems": self.vibes.target_problems(tgt)})
        self.target = tgt
        self.target_source = (source if source in ("mode", "api") else "api") if tgt else "none"
        self.target_set_at = self._wall()
        self.restored = False
        self._changed()                                  # persist, notify, and the snapshot now (the card reads it)
        return self.readback()

    def _effective(self) -> tuple[contract.VibeSettings, bool]:
        """vibes.effective(target), cached by (vibes revision, palette catalog, target): one copy per change, shared
        by the tick, the readback and ctx.vibe (readers never mutate it). The target's problems are cached with it."""
        key = (self.vibes.generation, id(self.target))       # targets are replaced, never mutated
        if key != self._eff_key:
            self._eff_key = key
            self._eff = self.vibes.effective(self.target)
            self._eff_problems = self.vibes.target_problems(self.target)
        return self._eff

    def readback(self) -> contract.VibeReadback:
        t = self.target
        vs, known = self._effective()
        listening = bool(t["listening"]) if t else False    # as the mode asked: kept for readers, no longer a gate
        why = None                                           # the AI listening switch alone decides (09's audit ai-F6):
                                                             # api fills listening_effective/_why from the listener
        out: contract.VibeReadback = {
            "vibe": t["vibe"] if t else None, "listening": listening,
            "source": "restored" if (t and self.restored) else (self.target_source if t else "none"),
            "set_age_s": round(self._wall() - self.target_set_at, 1) if self.target_set_at is not None else None,
            "known": known, "label": (vs["label"] or (t["vibe"] if t else "")) if t else "",
            "effective": vs, "listening_effective": why is None, "listening_why": why,
            "problems": list(self._eff_problems)}
        if t and t.get("overrides"):
            out["overrides"] = dict(t["overrides"])
        return out

    def catalog_choices(self) -> list[contract.PaletteChoice]:
        return self.palettes.choices() + ([self._art_choice()] if self._art_possible() else [])

    def catalog(self) -> contract.VibesCatalog:
        """GET /api/v1/vibes: the vibes, their field schemas, and the palettes (the catalog, then the art)."""
        return self.vibes.catalog(self.catalog_choices())

    def _art_choice(self) -> contract.PaletteChoice:
        cols: list = []
        for a in self.art.values():
            cols += a.get("colours") or []
        return {"name": contract.PALETTE_ART, "label": "From the art", "family": None,
                "swatch": [pal.hex_of(c) for c in cols[:5]]}

    def _steps_view(self) -> contract.StepsView:
        mx = self._steps_max(self.vs)
        return {"value": self.steps, "min": -mx, "max": mx, "at_limit": abs(self.steps) >= mx}

    def step(self, direction: str) -> dict:
        if direction not in contract.STEP_DIRS:
            raise ValueError(f"bad_request: dir must be one of {', '.join(contract.STEP_DIRS)}")
        mx = self._steps_max(self.vs)
        want = self.steps + (-1 if direction == contract.STEP_DIRS[0] else 1)
        moved = -mx <= want <= mx
        if moved:
            self.steps = want
            self._log_event("nudge", {"nudge": "steps", "dir": direction, "steps": self.steps})
            self.treat.feedback("steps", steps=-1 if direction == contract.STEP_DIRS[0] else 1)   # S5.33: taste
            self._changed()
        view = self._steps_view()
        if not moved:
            view["at_limit"] = True
        return {"steps": view, "chips": self.chips(), "done": moved}

    def set_palette(self, name: str) -> dict:
        if not isinstance(name, str) or not (name in (contract.PALETTE_AUTO, contract.PALETTE_ART)
                                             or self.palettes.has(name)):
            raise ValueError(f"unknown_palette: {name}")
        if name != self.palette_pick:
            self.palette_pick = name
            if name == contract.PALETTE_AUTO:
                self.palette_name = None
            self._log_event("nudge", {"nudge": "palette", "palette": name})
            if name != contract.PALETTE_AUTO:
                self.treat.feedback("palette", palette=name)   # README S5.33: taste
            self._human_change("palette")
            self._changed()
        return {"palette": {"pick": self.palette_pick, "current": self._current_palette_name()},
                "chips": self.chips(), "done": True}

    def _current_palette_name(self) -> Optional[str]:
        return (self.look or {}).get("palette", {}).get("name") if self.look else None

    def action(self, do: str, on: Optional[bool] = None) -> dict:
        """A card tap (POST /api/v1/action). ``on`` (house, low): the state the page asks for, so a stale card or a
        second phone can't flip it the wrong way; None toggles (09's audit F6). Keep this look toggles: a second
        tap stops keeping (F13). Next look lands a look, and the look that lands picks the light scene (F5)."""
        if do not in contract.DIRECTOR_ACTIONS:
            raise ValueError(f"unknown_action: {do}")
        now = self._now()
        if do == "next":
            self.treat.feedback("next")                   # README S5.33: taste (before the look moves on)
            self._human_change("next", advance=self.palette_pick == contract.PALETTE_AUTO)
        elif do == "keep":
            self.keep_until = None if self.keep_until is not None else now + float(self.cfg["keep_s"])
            if self.keep_until is not None:
                self.treat.feedback("keep")
        elif do == "house":
            self.house = (not self.house) if on is None else bool(on)
            if self.house:
                self.low = False
            self._house_toggled = HOUSE_GLIDE_S
        elif do == "low":
            self.low = (not self.low) if on is None else bool(on)
            if self.low:
                self.house = False
            self._house_toggled = float(self.cfg["low"]["fade_s"])
        self._log_event("nudge", {"nudge": do, "house": self.house, "low": self.low,
                                  "keep_in_s": self._keep_in(now)})
        self._changed()
        return {"done": True, "chips": self.chips(),
                "look": {"id": f"L{self.look_n}", "next_pending": self.next_pending}}

    def _human_change(self, reason: str, advance: bool = False) -> None:
        """Next look (or a palette pick): on the next bar, at most next_max_wait_s away; "Changing…" at once."""
        if not self.pal_on:
            return
        now = self._now()
        grid = self._grid(now)
        at = now + LOOK_MIN_LEAD_S
        if grid.ok:
            t_bar, _bar = grid.next_line(now + LOOK_MIN_LEAD_S, 1)
            if t_bar - now <= float(self.cfg["next_max_wait_s"]):
                at = t_bar
        self.next_pending = True
        self._announce(now, reason, "human", grid, at_s=at, advance=advance)

    def _now(self) -> float:
        return self._now_s if self._now_s is not None else self._mono()

    def _keep_in(self, now: Optional[float] = None) -> Optional[float]:
        if self.keep_until is None:
            return None
        return max(0.0, self.keep_until - (now if now is not None else self._now()))

    def clear(self, nudge_id: str, why: Optional[str] = None) -> list[str]:
        """DELETE /api/v1/nudge/{id} ("all" = Back to auto), and every nudge at a mode change. ``why`` is only for
        the log (the screens' hold says what ended it)."""
        active = [c["id"] for c in self.chips()]
        ids = active if nudge_id == "all" else [nudge_id] if nudge_id in active else []
        for i in ids:
            if i == "steps":
                self.steps = 0
            elif i == "palette":
                self.palette_pick = contract.PALETTE_AUTO
                self.palette_name = None
            elif i == "moods":
                self.moods = None
            elif i == "keep":
                self.keep_until = None
            elif i == "house":
                self.house = False
                self._house_toggled = HOUSE_GLIDE_S
            elif i == "low":
                self.low = False
                self._house_toggled = float(self.cfg["low"]["fade_s"])
            elif i == contract.SCREEN_PICK:
                self._end_pick(why or ("back to auto" if nudge_id == "all" else "the chip's ×"))
        if ids:
            self._log_event("nudge", {"nudge": "clear", "ids": ids})
            self._changed()
        return ids

    def apply_describe(self, intent: contract.DescribeIntent) -> list[contract.ChipData]:
        """Describe it: only what the card can set, within the mode (§7.4). Returns the chips it set."""
        if not isinstance(intent, dict):
            return []
        touched: list[str] = []
        st = int(_num(intent.get("steps"), 0) or 0)
        if st:
            mx = self._steps_max(self.vs)
            new = max(-mx, min(mx, self.steps + st))
            if new != self.steps:
                self.steps = new
                touched.append("steps")
        p = intent.get("palette")
        if isinstance(p, str) and (p == contract.PALETTE_ART or self.palettes.has(p)) and p != self.palette_pick:
            self.palette_pick = p
            self._human_change("palette")
            touched.append("palette")
        moods = intent.get("moods")
        if isinstance(moods, list):
            vocab = (self.vibes.vocab or {}).get("moods")
            ok = [m for m in moods if isinstance(m, str) and (vocab is None or m in vocab)][:3]
            if ok:
                self.moods = ok
                touched.append("moods")
        if intent.get("keep"):
            now = self._now()
            self.keep_until = now + float(self.cfg["keep_s"])
            touched.append("keep")
        if touched:
            self._log_event("nudge", {"nudge": "describe", "set": touched, "reply": intent.get("reply")})
            self._changed()
        return [c for c in self.chips() if c["id"] in touched]

    def release_hue(self) -> dict:
        return {"released": True, "via": "room"}

    def on_mode_change(self, old: Optional[str], new: str) -> None:
        """Every nudge clears when the room's mode changes (§8.4); the same mode coming back (a restart) keeps them."""
        if new == self.mode:
            return
        cleared = self.clear("all", why="the mode changed")
        self.haze_pick = None                             # the haze goes back to the new mode's feel
        self._log_event("mode", {"from": old, "to": new, "cleared": cleared})
        self.mode = new
        if self.ensemble is not None:                     # docs/ENSEMBLE.md §5.2: a new mode starts all at once
            self.ensemble.reset(self._now(), "a new mode")
        self._treat_due = (self._now() + TREAT_MODE_WAIT_S, "a new mode")   # README S5.33: once its feel lands
        self._dirty()

    def chips(self) -> list[contract.ChipData]:
        out: list[contract.ChipData] = []
        if self.steps:
            word = "Calmer" if self.steps < 0 else "Wilder"
            out.append({"id": "steps", "kind": "steps", "label": f"{word} ×{abs(self.steps)}", "value": self.steps,
                        "expires_in_s": None})
        if self.palette_pick != contract.PALETTE_AUTO:
            lbl = "From the art" if self.palette_pick == contract.PALETTE_ART else self.palettes.label(self.palette_pick)
            out.append({"id": "palette", "kind": "palette", "label": f"Palette: {lbl}", "value": self.palette_pick,
                        "expires_in_s": None})
        if self.moods:
            out.append({"id": "moods", "kind": "moods", "label": "Mood: " + ", ".join(self.moods),
                        "value": list(self.moods), "expires_in_s": None})
        k = self._keep_in()
        if k is not None:
            out.append({"id": "keep", "kind": "keep", "label": f"Keep this look · {max(1, math.ceil(k / 60))} min",
                        "value": True, "expires_in_s": round(k, 1)})
        if self.house:
            out.append({"id": "house", "kind": "house", "label": "House lights", "value": True, "expires_in_s": None})
        if self.low:
            out.append({"id": "low", "kind": "low", "label": "Lights low", "value": True, "expires_in_s": None})
        if self.screen_pick is not None:
            out.append({"id": contract.SCREEN_PICK, "kind": contract.SCREEN_PICK,
                        "label": f"Colours: {self.screen_pick['label']} (picked on a screen)",
                        "value": dict(self.screen_pick), "expires_in_s": None})
        return out

    def log(self, n: int = 50) -> list[dict]:
        n = max(0, int(n))
        return list(self._log)[-n:] if n else []

    # -- housekeeping --------------------------------------------------------------------------------------------------------
    def _changed(self) -> None:
        self._dirty()
        self._notify()
        self._build_snapshot(self._now())

    def _dirty(self) -> None:
        _call(self.ctx.persist)

    def _notify(self) -> None:
        _call(self.ctx.notify, "card", None)

    def _log_event(self, kind: str, detail: dict) -> None:
        m = self.music
        entry = {"t": round(self._wall(), 3), "kind": kind, **detail, "vibe": self._vibe_name, "mode": self.mode,
                 "music": {k: (round(m[k], 3) if isinstance(m.get(k), float) else m.get(k))
                           for k in ("energy", "arousal", "gate", "liveness", "bpm", "clock_gate", "relax")} if m
                 else None}
        song = self._log_song()
        if song is not None:
            entry["song"] = song
        self._log.append(entry)
        try:
            w = self._why_words(kind, detail)
        except Exception:                                 # noqa: BLE001 - the words never stop the log
            w = None
        if w:
            self._why(w)
        if self.log_path is None:
            return
        try:
            line = json.dumps(entry, default=str) + "\n"
            self.log_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            try:
                if self.log_path.stat().st_size > LOG_MAX_BYTES:
                    os.replace(self.log_path, self.log_path.with_suffix(self.log_path.suffix + ".1"))
            except FileNotFoundError:
                pass
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line)
            self._log_error = None
        except Exception as e:                          # a full disk never stops the show
            self._log_error = f"{type(e).__name__}: {e}"

    def _log_song(self) -> Optional[dict]:
        """The karaoke song and where the room is in it, on every log line: tools/room/ad_review places each decision
        in the song by this (song seconds as heard)."""
        try:
            np_ = _call(getattr(self.ctx, "now_playing", None))
        except Exception:                                 # noqa: BLE001 - the log never stops the show
            return None
        if not is_song(np_):
            return None
        parts = str(np_["key"]).split(":")
        pos = _num(np_.get("pos_s"))
        return {"id": parts[1] if len(parts) > 1 else None, "pos_s": round(pos, 3) if pos is not None else None,
                "state": np_.get("state"), "title": np_.get("title")}

    def _palette_view(self) -> dict:
        key = (id(self.vs), self.known, self._roles_key, self.palette_pick, len(self.palettes.names()),
               tuple((s, a.get("at_s")) for s, a in self.art.items()), self._art_possible())
        if key == self._pview_key:
            return self._pview
        self._pview_key = key
        self._pview = self._palette_view_build()
        return self._pview

    def _palette_view_build(self) -> dict:
        vs = self.vs
        names = [p for p in vs["palettes"] if p != contract.PALETTE_ART and self.palettes.has(p)] if self.known else []
        if not names:
            names = self.palettes.names()
        choices: list[contract.PaletteChoice] = [          # only the room's own Auto is called "Auto" (09's audit F10)
            {"name": contract.PALETTE_AUTO, "label": "Let it choose", "family": None,
             "swatch": [r["hex"] for r in ((self.look or {}).get("palette") or {}).get("roles", {}).values()]}]
        if self._art_possible():                          # only where some screen has art to sample (SHOW-2)
            choices.append(self._art_choice())
        choices += [self.palettes.choice(n) for n in names[:5]]
        return {"pick": self.palette_pick, "current": self._current_palette_name(), "choices": choices}

    def _sections_view(self, now_s: float) -> dict:
        n, left = self._tokens_left(self.vs, now_s)
        return {"structure": self._mc is not None, "context": self._ctx_brief(), "phase": self._phase_eff(now_s),
                "track": self._track_id, "memory": {k: dict(v) for k, v in self._sec_mem.items()},
                "express": round(self._express_now(now_s), 3),
                "build": ({"subdivision": SUBDIVISIONS[self._build["idx"]], "start_bar": self._build["start_bar"],
                           "last_step_bar": self._build["step_bar"]} if self._build else None),
                "drop_inside": self._drop_inside_s is not None,
                "armed": ({"in_s": round(self._armed["at_s"] - now_s, 2), "section_id": self._armed["section_id"]}
                          if self._armed else None),
                "tokens": {"per_hour": n, "left": left, "spent_last_hour": len(self._tokens)},
                "stats": {**self.sec_stats, "events": dict(self.sec_stats["events"])},
                "song_end": {"junction": dict(self._junction) if self._junction else None,
                             "dip": ({"progress": round(_c01((now_s - self._song_dip["t0"]) / self._song_dip["out_s"]),
                                                        3), "until_s": round(self._song_dip["until"] - now_s, 1),
                                      "track_id": self._song_dip["track_id"]} if self._song_dip else None),
                             "stats": {**self.ends_stats, "chosen": dict(self.ends_stats["chosen"])}}}

    def _build_snapshot(self, now_s: float) -> None:
        if self._tick_ms and (now_s >= self._p95_next or self._p95 is None):
            self._p95_next = now_s + 1.0
            ticks = sorted(self._tick_ms)
            self._p95 = round(ticks[min(len(ticks) - 1, int(0.95 * len(ticks)))], 3)
        p95 = self._p95
        engaged = bool(self.steps or self.palette_pick != contract.PALETTE_AUTO or self.moods
                       or self.keep_until is not None or self.house or self.low or self.screen_pick is not None)
        art_age = None
        if self.art:
            art_age = round(self._mono() - max(a["at_s"] for a in self.art.values()), 1)
        self._snap = {
            "target": dict(self.target) if self.target else None, "readback": self.readback(),
            "direction": self.direction, "look": self.look, "steps": self._steps_view(),
            "palette": self._palette_view(), "chips": self.chips(), "house": self.house, "low": self.low,
            "next_pending": self.next_pending, "keep_in_s": self._keep_in(now_s), "engaged": engaged,
            "vibes": {"revision": self.vibes.revision, "error": self.vibes.error, "problems": list(self.vibes.problems)},
            "art": {"age_s": art_age, "error": self._art_error,
                    "screens": {s: [pal.hex_of(c) for c in a.get("colours") or []] for s, a in self.art.items()}},
            "catalog": {"source": self.palettes.source, "error": self.palettes.error,
                        "api_error": self.palettes.api_error, "palettes": len(self.palettes.names())},
            "patch": {"error": self.patch_error, "lamps": {d: self._lamp_role(v)[0] for d, v in self.lamps.items()},
                      "screens": sorted(self.screens), "from": self.lamps_from},
            "settings_problems": list(self.settings_problems),
            "music": {k: v for k, v in self.music.items() if k not in ("pv", "beliefs")},
            "band": self._words_now.get("band"),
            "words_from": {"moods": self._words_now.get("moods_from"), "genre": self._words_now.get("genre_from"),
                           "transition_style": self._words_now.get("style_from"),
                           "change_rate": self._words_now.get("change_from"), "band_genre": self._gterm_from},
            "guide": dict(self._guide),
            "relaxed": self._relaxed, "pending": dict(self.pending) if self.pending else None,
            "neutral": not self.known,
            "last_look": ({"why": self._look_why["why"], "age_s": int(max(0.0, now_s - self._look_why["t"]))}
                          if self._look_why else None),
            "sections": self._sections_view(now_s),
            "screens_palette": {**{k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
                                   for k, v in self._scr.items() if k != "retry"},
                                "hold": dict(self.screen_pick) if self.screen_pick else None,
                                "look_source": self._look_source, "boot": self._look_boot},
            "stats": {"tick_ms_p95": p95, "looks": self.looks, "events": self.events, "published": self.published,
                      "gobo_steps": self.gobo_steps, "log_error": self._log_error},
            "compose": self._compose_view(),
            "room_light": dict(self._room_light_view),   # docs/LIGHTS.md §7.5: the light in the room, and who makes room
            "light_scene": {"name": self.light_scene, "label": self.light_scenes.label(self.light_scene),
                            "why": self.light_scene_why,
                            "age_s": int(max(0.0, now_s - self._ls_at)) if self._ls_at is not None else None,
                            "drop": dict(self._ls_drop) if self._ls_drop else None, **self._ls_stats,
                            "catalogue": self.light_scenes.view()},
            "lights": self._lights_view(now_s),                  # docs/LIGHTS.md §7.3
            "atmosphere": self.haze_view(),                     # the haze (atmosphere.py)
            "picture": self._picture_view(),                    # what the screens show, for the lights (picture.py)
            "moment": {"now": self._moment, "for_s": round(now_s - self._moment_since, 1)},   # contract.MOMENTS
            "groove": round(self._groove, 3),                   # what the lights' draw reads (accent_fit)
            "lineup": {"now": self._lineup, "plays": list(((lscenes.present_lineups(self.lights_cfg.get("lineups") or {}, getattr(self, "_groups", None) or {})).get(self._lineup)
                                                          or {}).get("plays") or [])},
            "move": {"last": {k: self._move[k] for k in ("name", "why")} if self._move else None,
                     "catalogue": self.moves.view()},           # moves.py: the changes, composed across the layers
            "ensemble": self.ensemble.view(now_s) if self.ensemble is not None else None,   # docs/ENSEMBLE.md §5.6
            "treatment": self.treat.view(now_s),                 # README S5.33
            "reasoning": self._reasoning(now_s)}                 # the Room page's "How it's deciding"

    def _reasoning(self, now_s: float) -> dict:
        """The Room page's "How it's deciding" (owner, 29 Oct: "surface more of the art director's reasoning ... so
        that it's possible to inspect whether it's behaving sensibly or not"): the song's plan, what it goes on, what
        it hears, the feel and how its looks change, the lights' scene and why, and the latest decisions, in words."""
        p = self.treat.plan
        ev = self._ev_last or {}
        w = self._words_now or {}
        d = self.direction or {}
        plan = None
        if p is not None:
            pu = p.get("palette_used")
            plan = {"why": p.get("why"), "by": "the AI" if p.get("by") == treatmod.BY_AI else "the director",
                    "song": p.get("song_words"), "at": p.get("at_wall"),
                    "favour": list(p.get("families") or []), "rest": list(p.get("avoid_families") or []),
                    "palette": self._pick_label(pu) if pu else None,
                    "lights": {g: self.light_scenes.label(n) or n for g, n in (p.get("lights") or {}).items()},
                    "together": p.get("form"),
                    "wildness": None if p.get("intensity") is None else round(float(p["intensity"]), 2),
                    "taste": p.get("bias") or 0.0}
        feel = None
        if self.known and self._vibe_name is not None:
            vs = self.vs or {}
            n, left = self._tokens_left(vs, now_s)
            feel = {"label": vs.get("label") or self._vibe_name,
                    "changes": CHANGE_LOOKS_WORDS.get(vs.get("change_looks"), vs.get("change_looks")),
                    "peaks": f"{left} of {n} peaks left this hour" if n else None,
                    "beat": ("locked to the beat" if d.get("beat_lock") else
                             "following the beat loosely" if d.get("loose") else "not on the beat")}
        mc = self._mc or {}
        sec = mc.get("section") if isinstance(mc.get("section"), dict) else {}
        heard = {"genre": w.get("genre"), "genre_from": w.get("genre_from"), "moods": list(w.get("moods") or []),
                 "moods_from": w.get("moods_from"), "band": w.get("band"),
                 "energy": round(float(_num(d.get("energy"), 0.0) or 0.0), 2),
                 "phase": sec.get("phase") if isinstance(sec.get("phase"), str) else None,
                 "tempo": ev.get("bpm"), "character": ev.get("character")}
        return {"plan": plan, "sources": list(ev.get("based_on") or []), "heard": heard, "feel": feel,
                "lights": {"scene": self.light_scenes.label(self.light_scene) if self.light_scene else None,
                           "why": self.light_scene_why},
                "ai_error": self.treat.ai_state.get("error"),
                "practice": round(self.practice, 2),             # PianoView.practice: 0..1 (owner, 1 Nov)
                "recent": [{"t": t, "text": x} for t, x in reversed(self._why_log)]}

    def _compose_view(self) -> dict:
        """The snapshot's composer (README S5.18): the mode, whose limits, the problems (the limits' validator, the
        response file), the tempo fold, the dmx rung's depth and, in drive, what artnet_out was last sent."""
        cm = self.cfg["compose"]
        probs = list(self._cval) + ([self._resp_problem] if self._resp_problem else [])
        return {"mode": cm["mode"], "limits": self._csrc, "problems": probs, "fold": list(self._fold),
                "response_file": cm["response_file"], "middle_depth": self._middle_depth,
                "plan_sent": ({"depth": self._plan_sent["depth"], "middle_depth": self._plan_sent["middle_depth"],
                               "lamps": {k: list(v) for k, v in self._plan_sent["lamps"].items()}}
                              if self._plan_sent else None)}


def attach(ctx: contract.BrainContext, **kw: Any) -> Director:
    """The brain's ``director``. Keyword args go to Director (__main__ passes ``patch_path`` (artnet_out's),
    ``vibes_path`` and ``log_path`` from its options)."""
    return Director(ctx, **kw)
